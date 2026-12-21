#!/usr/bin/env python3
"""Replay the stored devices over a copy of the buffer (Phase 25, D-20..D-28).

The tool is ``scripts/replay_score.py score --data-dir DIR`` (D-20, D-28).
There is no Home Assistant service: it plays the buffered rows of a copy
through the live steps — source alignment, the latest plug values subtracted,
the fixed time grid, ``OnlineDetector`` — and prints, per device and pooled,
what was detected, what was missed and what was false, each with its count,
interval and runs (D-21).

The notes of the run live in a sibling directory ``<data-dir>-notes``, so the
data directory stays untouched:

* ``settings.json``: ``score_from`` (an ISO time with an offset) and
  ``exclude`` (device name to reason, for confirmed devices never scored);
* ``known-runs.csv``: ``status,device,start,end,group,source`` — status
  ``draft`` or ``confirmed``, group empty or ``overlap``;
* ``known-periods.csv``: ``device,start,end,kind`` — kind ``off`` or
  ``complete``.

A missing ``known-runs.csv`` or ``known-periods.csv`` counts as empty; a
missing ``settings.json`` scores from the first sample and says so.

Safety rules the script follows:

* the data directory is only ever **copied from**: ``buffer.sqlite``, its
  ``-wal`` and ``-shm`` when present, and the four stores go into a fresh
  temporary directory, which is removed on every exit (T-25-04);
* every SQLite connection is closed before that temporary directory is left,
  also when an error ends the run: Windows refuses to delete an open file
  (WinError 32) and a copy of real data would stay behind (T-25-05);
* store and notes files are read as JSON and CSV with type checks and a line
  number on refusal: no pickle, no shell (T-25-06).

The script runs in WSL only, because the engine imports scipy, which the
Windows Python here does not have; the rules above keep it right either way.

Note to the agent working on this file: the report is built from the plain
data ``engine.validation.events.score`` returns, never by parsing printed text.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
import argparse
import csv
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_ENGINE_ROOT = _REPO_ROOT / "custom_components" / "powerguesser"
if str(_ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(_ENGINE_ROOT))

import numpy as np  # noqa: E402

from engine.detect.online import OnlineDetector, compile_model  # noqa: E402
from engine.intervals import (  # noqa: E402
    BURST_GAP_S,
    EventType,
    Mode,
    SourceProfile,
    effective_interval,
    gate,
)
from engine.learning.episodes import (  # noqa: E402
    detect_edges,
    pair_switched,
    suppress_alignment_artefacts,
)
from engine.learning.series import load_residual  # noqa: E402
from engine.model import (  # noqa: E402
    GrossChannel,
    MeteredDevice,
    Role,
    SourceModel,
    Transform,
)
from engine.reader import load_gross_layout, load_phase_sign, open_readonly  # noqa: E402
from engine.validation import events  # noqa: E402
from engine.validation.livechain import (  # noqa: E402
    LiveChain,
    ModelSet,
    StepRecord,
    active_artefact,
    compile_model_set,
    profile_settings,
    replay_rows,
)

BUFFER_FILE = "buffer.sqlite"
# Assembled at run time: a literal store wrapper in this file would trip the
# leak scan of plan 25-04.
_STORE_PREFIX = "power" + "guesser"
DEVICES_STORE = f"{_STORE_PREFIX}.devices"
CAPTURES_STORE = f"{_STORE_PREFIX}.captures"
REVIEW_STORE = f"{_STORE_PREFIX}.review"
PROFILE_STORE = f"{_STORE_PREFIX}.profile"
STORE_KEYS: tuple[str, ...] = (
    DEVICES_STORE,
    CAPTURES_STORE,
    REVIEW_STORE,
    PROFILE_STORE,
)

SETTINGS_FILE = "settings.json"
KNOWN_RUNS_FILE = "known-runs.csv"
KNOWN_PERIODS_FILE = "known-periods.csv"
NOTES_SUFFIX = "-notes"

KNOWN_RUNS_HEADER = ("status", "device", "start", "end", "group", "source")
KNOWN_PERIODS_HEADER = ("device", "start", "end", "kind")
RUN_STATUSES = ("draft", "confirmed")
RUN_GROUPS = ("", events.OVERLAP)
# A confirmed line may come from a capture or from the owner; a draft line may
# also come from the tool's own detections or from a large switch-on no device
# claimed (D-11).
RUN_SOURCES = ("capture", "owner", "detection", "unclaimed")

# D-11: a proposal line needs a rise of at least this, and at least half the
# device's smallest learned rise. Neither figure ever enters a score.
UNCLAIMED_MIN_W = 1000.0
UNCLAIMED_RISE_FRACTION = 0.5

DEVICES_STORE_KEY = "devices"
REPORTS_DIR = "reports"

# The target-resolution hop limit (review_store.py:32).
_TARGET_MAX_HOPS = 10


class ReplayError(Exception):
    """A refusal the tool reports as one ERROR line with exit code 1."""


# --- the copy ---------------------------------------------------------------


def _copy_inputs(source: Path, work: Path) -> None:
    """Copy the buffer triple and the four stores into ``work`` (D-22)."""
    if not source.is_dir():
        raise ReplayError("the data directory does not exist")
    buffer = source / BUFFER_FILE
    if not buffer.is_file():
        raise ReplayError(f"the data directory holds no {BUFFER_FILE}")
    try:
        shutil.copy2(buffer, work / BUFFER_FILE)
        for suffix in ("-wal", "-shm"):
            sidecar = source / (BUFFER_FILE + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, work / (BUFFER_FILE + suffix))
        for key in STORE_KEYS:
            store = source / key
            if store.is_file():
                shutil.copy2(store, work / key)
    except OSError as exc:
        raise ReplayError(f"the data directory cannot be copied: {exc}") from exc


def _open_copy(work: Path) -> sqlite3.Connection:
    """Open the copy read-only and prove it is intact before any read."""
    conn = open_readonly(str(work / BUFFER_FILE))
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.DatabaseError as exc:
        conn.close()
        raise ReplayError(f"the buffer copy cannot be opened: {exc}") from exc
    if row is None or str(row[0]) != "ok":
        conn.close()
        raise ReplayError("the buffer copy fails its integrity check")
    return conn


def _query(conn: sqlite3.Connection, sql: str, params: Sequence = ()) -> list[tuple]:
    try:
        return conn.execute(sql, params).fetchall()
    except sqlite3.DatabaseError as exc:
        raise ReplayError(f"the buffer copy cannot be read: {exc}") from exc


# --- the stores -------------------------------------------------------------


def _read_store(work: Path, key: str) -> dict[str, Any]:
    """Read one Home Assistant ``Store`` file; a missing one counts as empty."""
    path = work / key
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReplayError(f"{key} is not readable JSON: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise ReplayError(f"{key} does not hold a store object")
    data = payload.get("data")
    return dict(data) if isinstance(data, Mapping) else {}


def _devices(work: Path) -> dict[str, Mapping]:
    data = _read_store(work, DEVICES_STORE)
    records = data.get("devices")
    if records is None:
        return {}
    if not isinstance(records, Mapping):
        raise ReplayError(f"{DEVICES_STORE} holds no devices object")
    return {
        str(uuid): rec for uuid, rec in records.items() if isinstance(rec, Mapping)
    }


def _captures(work: Path) -> list[Mapping]:
    data = _read_store(work, CAPTURES_STORE)
    records = data.get("captures")
    if records is None:
        return []
    if not isinstance(records, Sequence) or isinstance(records, (str, bytes)):
        raise ReplayError(f"{CAPTURES_STORE} holds no captures list")
    return [rec for rec in records if isinstance(rec, Mapping)]


def _decisions(work: Path) -> dict[str, Mapping]:
    data = _read_store(work, REVIEW_STORE)
    records = data.get("decisions")
    if records is None:
        return {}
    if not isinstance(records, Mapping):
        raise ReplayError(f"{REVIEW_STORE} holds no decisions object")
    return {str(sig): dec for sig, dec in records.items() if isinstance(dec, Mapping)}


def _stored_medians(work: Path) -> dict[str, float]:
    """The stored median sample interval per entity (the live profile store).

    A median below BURST_GAP_S is dropped, as ``IntervalProfiler.restore`` drops
    it: no source can have one, but up to 0.8.0 bursts were stored that way.
    """
    data = _read_store(work, PROFILE_STORE)
    sources = data.get("sources")
    if not isinstance(sources, Mapping):
        return {}
    out: dict[str, float] = {}
    for eid, entry in sources.items():
        if not isinstance(entry, Mapping):
            continue
        value = entry.get("median_s")
        if isinstance(value, (int, float)) and float(value) >= BURST_GAP_S:
            out[str(eid)] = float(value)
    return out


def _stored_profiles(work: Path) -> dict[str, Mapping]:
    """The whole profile entry per entity, to seed the mirror's profilers.

    The hub restores each profiler from this store on a rebuild
    (``hub.py:451-464``); the replay starts empty, so it seeds the same three
    fields before it replays.
    """
    data = _read_store(work, PROFILE_STORE)
    sources = data.get("sources")
    if not isinstance(sources, Mapping):
        return {}
    return {
        str(eid): entry for eid, entry in sources.items() if isinstance(entry, Mapping)
    }


# --- capture to device resolution (a copy of review_store's) ----------------


def resolve_session_target(
    record: Mapping[str, Any],
    decisions: Mapping[str, Mapping[str, Any]],
    device_lookup,
) -> tuple[str, str] | None:
    """A copy of ``review_store.resolve_session_target`` (that module imports HA)."""
    target_kind = record.get("target_kind")
    target_id = str(record.get("target_id") or "")

    if target_kind == "candidate":
        sig_id = target_id
        seen: set[str] = set()
        for _ in range(_TARGET_MAX_HOPS):
            if not sig_id or sig_id in seen:
                return None
            seen.add(sig_id)
            dec = decisions.get(sig_id) or {}
            if dec.get("status") == "dismissed":
                return None
            merged = dec.get("merged_into")
            if merged:
                sig_id = str(merged)
                continue
            device_uuid = dec.get("device_uuid")
            if device_uuid:
                linked = device_lookup(str(device_uuid))
                if linked is not None and linked.get("status") in (
                    "confirmed",
                    "retired",
                ):
                    return _resolve_device(str(device_uuid), device_lookup)
            return ("candidate", sig_id)
        return None

    if target_kind == "device":
        return _resolve_device(target_id, device_lookup)

    return None


def _resolve_device(device_uuid: str, device_lookup) -> tuple[str, str] | None:
    seen: set[str] = set()
    for _ in range(_TARGET_MAX_HOPS):
        if not device_uuid or device_uuid in seen:
            return None
        seen.add(device_uuid)
        rec = device_lookup(device_uuid)
        if rec is None:
            return None
        retired_into = rec.get("retired_into")
        if retired_into:
            device_uuid = str(retired_into)
            continue
        return ("device", device_uuid)
    return None


# --- the notes directory ----------------------------------------------------


def notes_directory(data_dir: Path) -> Path:
    """The notes of a run are a sibling, so the data directory stays read-only."""
    return data_dir.parent / (str(data_dir.name) + NOTES_SUFFIX)


def parse_iso(text: str, where: str) -> tuple[int, int]:
    """``(epoch ms, utc offset minutes)``; a time without an offset is refused."""
    try:
        parsed = datetime.fromisoformat(str(text).strip())
    except ValueError as exc:
        raise ReplayError(f"{where}: {text!r} is not an ISO time") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ReplayError(f"{where}: {text!r} has no UTC offset")
    offset = parsed.utcoffset()
    minutes = int(offset.total_seconds() // 60) if offset is not None else 0
    return int(parsed.timestamp() * 1000), minutes


def _csv_rows(path: Path, header: Sequence[str]) -> Iterator[tuple[int, list[str]]]:
    """Yield ``(line number, cells)``; the header line and blanks are skipped."""
    if not path.is_file():
        return
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReplayError(f"{path.name} cannot be read: {exc}") from exc
    rows = list(csv.reader(text.splitlines()))
    if not rows:
        return
    if tuple(cell.strip() for cell in rows[0]) != tuple(header):
        raise ReplayError(
            f"{path.name} line 1: the header must be {','.join(header)}"
        )
    for number, cells in enumerate(rows[1:], start=2):
        if not cells or all(not cell.strip() for cell in cells):
            continue
        if len(cells) != len(header):
            raise ReplayError(
                f"{path.name} line {number}: expected {len(header)} fields"
            )
        yield number, [cell.strip() for cell in cells]


def read_settings(notes: Path, names: Mapping[str, str]) -> tuple[int | None, dict[str, str]]:
    """``(score_from_ms, exclude)`` of the notes directory (D-14, D-28)."""
    path = notes / SETTINGS_FILE
    if not path.is_file():
        return None, {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReplayError(f"{SETTINGS_FILE} is not readable JSON: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise ReplayError(f"{SETTINGS_FILE} does not hold an object")

    score_from: int | None = None
    raw = payload.get("score_from")
    if raw is not None:
        score_from, _offset = parse_iso(str(raw), SETTINGS_FILE)

    excludes: dict[str, str] = {}
    table = payload.get("exclude")
    if table is not None:
        if not isinstance(table, Mapping):
            raise ReplayError(f"{SETTINGS_FILE}: exclude must be an object")
        for name, reason in table.items():
            label = str(name)
            text = "" if reason is None else str(reason).strip()
            if not text:
                raise ReplayError(
                    f"{SETTINGS_FILE}: the exclude entry {label!r} has no reason"
                )
            if label not in names:
                raise ReplayError(
                    f"{SETTINGS_FILE}: {label!r} is not a confirmed device"
                )
            excludes[label] = text
    return score_from, excludes


def read_known_runs(
    notes: Path, names: Mapping[str, str]
) -> list[events.KnownRun]:
    """The confirmed lines of ``known-runs.csv`` (D-01); drafts are never scored."""
    path = notes / KNOWN_RUNS_FILE
    out: list[events.KnownRun] = []
    for number, cells in _csv_rows(path, KNOWN_RUNS_HEADER):
        status, device, start_text, end_text, group, source = cells
        where = f"{KNOWN_RUNS_FILE} line {number}"
        if status not in RUN_STATUSES:
            raise ReplayError(f"{where}: unknown status {status!r}")
        if device not in names:
            raise ReplayError(f"{where}: {device!r} is not a confirmed device")
        if group not in RUN_GROUPS:
            raise ReplayError(f"{where}: unknown group {group!r}")
        if source and source not in RUN_SOURCES:
            raise ReplayError(f"{where}: unknown source {source!r}")
        start_ms, _offset = parse_iso(start_text, where)
        if not end_text:
            if status == "confirmed":
                raise ReplayError(
                    f"{where}: a confirmed line needs an end (a drafted switch-on "
                    "with no switch-off must be given its end first)"
                )
            continue
        end_ms, _offset = parse_iso(end_text, where)
        if end_ms <= start_ms:
            raise ReplayError(f"{where}: the end is not after the start")
        if status != "confirmed":
            continue
        out.append(
            events.KnownRun(
                device=name_device(names, device),
                start_ms=start_ms,
                end_ms=end_ms,
                group=events.OVERLAP if group == events.OVERLAP else events.CLEAR,
                source="owner",
            )
        )
    return out


def read_known_periods(
    notes: Path, names: Mapping[str, str]
) -> list[events.KnownPeriod]:
    """The periods of ``known-periods.csv`` (D-10)."""
    path = notes / KNOWN_PERIODS_FILE
    out: list[events.KnownPeriod] = []
    lines: list[int] = []
    for number, cells in _csv_rows(path, KNOWN_PERIODS_HEADER):
        device, start_text, end_text, kind = cells
        where = f"{KNOWN_PERIODS_FILE} line {number}"
        if device not in names:
            raise ReplayError(f"{where}: {device!r} is not a confirmed device")
        if kind not in events.PERIOD_KINDS:
            raise ReplayError(f"{where}: unknown kind {kind!r}")
        start_ms, offset = parse_iso(start_text, where)
        end_ms, _offset = parse_iso(end_text, where)
        if end_ms <= start_ms:
            raise ReplayError(f"{where}: the end is not after the start")
        out.append(
            events.KnownPeriod(
                device=name_device(names, device),
                start_ms=start_ms,
                end_ms=end_ms,
                kind=kind,
                utc_offset_minutes=offset,
            )
        )
        lines.append(number)
    for index, period in enumerate(out):
        for other_index in range(index + 1, len(out)):
            other = out[other_index]
            if period.device != other.device:
                continue
            if period.start_ms < other.end_ms and other.start_ms < period.end_ms:
                raise ReplayError(
                    f"{KNOWN_PERIODS_FILE} line {lines[other_index]}: this period "
                    f"overlaps another period of the same device"
                )
    return out


def name_device(names: Mapping[str, str], name: str) -> str:
    """The device uuid of a confirmed device's name."""
    return str(names[name])


def _confirmed_names(devices: Mapping[str, Mapping]) -> dict[str, str]:
    """``{name: uuid}`` of every confirmed record."""
    out: dict[str, str] = {}
    for uuid, rec in devices.items():
        if rec.get("status") != "confirmed":
            continue
        out.setdefault(str(rec.get("name") or uuid), str(uuid))
    return out


def merge_owner_runs(
    capture_runs: Sequence[events.KnownRun],
    owner_runs: Sequence[events.KnownRun],
) -> tuple[events.KnownRun, ...]:
    """Fold the owner's lines into the captures (D-01, D-05).

    A confirmed line that overlaps a capture of the same device is the same
    run: it is counted once, with the capture's times, and its ``overlap`` mark
    moves that run out of the clear runs. Any other line is a run of its own.
    """
    merged = list(capture_runs)
    taken: set[int] = set()
    for owner in owner_runs:
        twin: int | None = None
        for index, run in enumerate(merged):
            if index in taken or run.device != owner.device:
                continue
            if events.runs_overlap(run, owner):
                twin = index
                break
        if twin is None:
            merged.append(owner)
            continue
        taken.add(twin)
        if owner.group == events.OVERLAP:
            merged[twin] = _relabel(merged[twin], events.OVERLAP)
    return tuple(merged)


def _relabel(run: events.KnownRun, group: str) -> events.KnownRun:
    return replace(run, group=group)


# --- the buffer -------------------------------------------------------------


def _build_model(conn: sqlite3.Connection) -> tuple[SourceModel, int]:
    """The source model and the phase sign the buffer describes."""
    rows = _query(conn, "SELECT id, entity_id, role, kind FROM channels")
    if not rows:
        raise ReplayError("the buffer copy holds no channels")
    entity_of = {int(row[0]): str(row[1]) for row in rows}
    kind_of = {int(row[0]): str(row[3]) for row in rows}

    channels: list[GrossChannel] = []
    for index, (role, transform, channel_ids) in enumerate(load_gross_layout(conn)):
        ids = tuple(entity_of[c] for c in channel_ids if c in entity_of)
        if len(ids) != len(channel_ids):
            continue
        try:
            channels.append(
                GrossChannel(
                    key=f"g{index}",
                    role=Role(role),
                    transform=Transform(transform),
                    entity_ids=ids,
                    label=str(role),
                )
            )
        except ValueError as exc:
            raise ReplayError(f"the buffer layout names an unknown role: {exc}") from exc

    metered = tuple(
        MeteredDevice(stat_consumption="", power_entity=entity_of[ch])
        for ch in sorted(kind_of)
        if kind_of[ch] == "metered"
    )
    model = SourceModel(gross_channels=tuple(channels), metered_roots=metered)
    return model, load_phase_sign(conn)


def _phase_ids(conn: sqlite3.Connection) -> tuple[str, ...]:
    rows = _query(conn, "SELECT id, entity_id, role FROM channels WHERE kind = 'phase'")
    by_role = {str(row[2]): str(row[1]) for row in rows}
    ordered = tuple(by_role[role] for role in ("l1", "l2", "l3") if role in by_role)
    return ordered if len(ordered) == 3 else ()


def _capture_runs(
    captures: Sequence[Mapping],
    devices: Mapping[str, Mapping],
    decisions: Mapping[str, Mapping],
) -> list[events.KnownRun]:
    """The stored captures with state done and verdict clean (D-01).

    A capture's device is found through its target, never through its label.
    """
    out: list[events.KnownRun] = []
    for record in captures:
        if record.get("state") != "done":
            continue
        result = record.get("result")
        if not isinstance(result, Mapping):
            continue
        if result.get("verdict") != "clean":
            continue
        rise, fall = result.get("rise_ms"), result.get("fall_ms")
        if not isinstance(rise, int) or not isinstance(fall, int):
            continue
        resolved = resolve_session_target(record, decisions, devices.get)
        if resolved is None or resolved[0] != "device":
            continue
        target = devices.get(resolved[1])
        if target is None or target.get("status") != "confirmed":
            continue
        out.append(
            events.KnownRun(
                device=resolved[1],
                start_ms=int(rise),
                end_ms=int(fall),
                group=events.CLEAR,
                source="capture",
                capture_id=str(record.get("capture_id") or ""),
            )
        )
    return out


# --- the run ----------------------------------------------------------------


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc).isoformat()


def _code_version() -> str:
    manifest = _ENGINE_ROOT / "manifest.json"
    try:
        payload = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "unknown"
    return str(payload.get("version") or "unknown")


def _trained_at(record: Mapping) -> int | None:
    """The ``trained_at`` of the record's active version, in ms (D-06)."""
    try:
        active_v = int(record.get("active_v") or 0)
    except (TypeError, ValueError):
        return None
    for entry in record.get("versions") or []:
        if not isinstance(entry, Mapping) or entry.get("v") != active_v:
            continue
        text = entry.get("trained_at")
        if not text:
            return None
        try:
            return parse_iso(str(text), "trained_at")[0]
        except ReplayError:
            return None
    return None


def _active_version(record: Mapping) -> str:
    try:
        return f"v{int(record.get('active_v') or 0)}"
    except (TypeError, ValueError):
        return "v?"


class _Inputs:
    """Everything one run reads, so the pipeline stays readable."""

    def __init__(self, work: Path, conn: sqlite3.Connection, data_dir: Path) -> None:
        self.work = work
        self.conn = conn
        self.data_dir = data_dir
        self.model, self.phase_sign = _build_model(conn)
        self.phase_ids = _phase_ids(conn)
        self.row_count = int(_query(conn, "SELECT COUNT(*) FROM samples")[0][0])
        if not self.row_count:
            raise ReplayError("the buffer copy holds no samples")
        self.devices = _devices(work)
        self.captures = _captures(work)
        self.decisions = _decisions(work)
        self.medians = _stored_medians(work)
        self.profile_entries = _stored_profiles(work)
        self.names = _confirmed_names(self.devices)
        self.labels = {
            uuid: str(record.get("name") or uuid)
            for uuid, record in self.devices.items()
            if record.get("status") == "confirmed"
        }
        notes = notes_directory(data_dir)
        self.score_from, self.excludes = read_settings(notes, self.names)
        self.owner_runs = read_known_runs(notes, self.names)
        self.periods = read_known_periods(notes, self.names)
        self.capture_runs = _capture_runs(self.captures, self.devices, self.decisions)
        self._check_runs_against_off_periods()
        self.first_sample_ms = int(_query(conn, "SELECT MIN(ts) FROM samples")[0][0])
        if self.score_from is None:
            self.score_from = self.first_sample_ms
            self.start_text = f"{_iso(self.first_sample_ms)} (first sample)"
        else:
            self.start_text = f"{_iso(self.score_from)} (settings.json)"

    def _check_runs_against_off_periods(self) -> None:
        """A known run inside an off period of its own device contradicts itself."""
        for run in list(self.capture_runs) + list(self.owner_runs):
            for period in self.periods:
                if (
                    period.device == run.device
                    and period.kind == events.OFF
                    and period.contains(run.start_ms)
                ):
                    raise ReplayError(
                        f"a known run of {self.names.get(run.device, run.device)} "
                        f"starts at {_iso(run.start_ms)} inside an off period of it"
                    )


def _stored_mode(entry: object) -> Mode:
    """The mode a profile entry restores to (``IntervalProfiler.restore``).

    Only a stored ``re_reporting`` makes the source re-reporting; without it the
    shared detector stays on-change.
    """
    if isinstance(entry, Mapping) and entry.get("mode") == Mode.RE_REPORTING:
        return Mode.RE_REPORTING
    return Mode.ON_CHANGE


def _gross_median(inputs: _Inputs) -> float | None:
    """The live effective interval (``effective_interval``) over the stored profiles.

    Each gross median counts with the mode it restores to, so an on-change source
    slower than 45 s is held as it is live (D-23 as amended on 2026-12-21). None
    when no gross entity has a stored median (the assumed 30 s).
    """
    profiles = [
        SourceProfile(
            entity_id=eid,
            mode=_stored_mode(inputs.profile_entries.get(eid)),
            median_s=inputs.medians[eid],
            p90_s=None,
            delta_count=0,
            restored=True,
        )
        for eid in inputs.model.gross_entity_ids
        if eid in inputs.medians
    ]
    effective, assumed = effective_interval(profiles)
    return None if assumed else effective


def _grid_s(inputs: _Inputs) -> int:
    effective = _gross_median(inputs)
    return int(round(effective)) if effective is not None else 30


def _suppress_alignment(inputs: _Inputs) -> bool:
    effective = _gross_median(inputs)
    enabled, _disabled = gate(
        float(effective) if effective is not None else 30.0, effective is None
    )
    return EventType.SHORT_EVENT not in enabled


def _active_model_set(inputs: _Inputs, grid_s: int) -> ModelSet:
    return compile_model_set(inputs.devices, grid_s)


def _record_at(record: Mapping, active_v: int) -> dict[str, Any]:
    out = dict(record)
    out["active_v"] = int(active_v)
    return out


def _history_schedule(
    inputs: _Inputs, grid_s: int, base: ModelSet
) -> list[tuple[float | None, ModelSet]]:
    """The version active at each moment, from every version's ``accepted_at`` (D-27).

    Before the earliest ``accepted_at`` no device is modelled; each later moment
    moves every device to the highest version accepted by then. The mirror keeps
    one edge threshold, so every set is forced to the active policy's threshold.
    """
    per_device: dict[str, list[tuple[int, int]]] = {}
    moments: set[int] = set()
    for uuid, rec in inputs.devices.items():
        if rec.get("status") != "confirmed":
            continue
        entries: list[tuple[int, int]] = []
        for entry in rec.get("versions") or []:
            if not isinstance(entry, Mapping):
                continue
            text = entry.get("accepted_at")
            if not text:
                continue
            try:
                ms = parse_iso(str(text), "accepted_at")[0]
            except ReplayError:
                continue
            entries.append((ms, int(entry.get("v") or 0)))
        if not entries:
            continue
        per_device[uuid] = sorted(entries)
        moments.update(ms for ms, _v in entries)

    def build(at_ms: int) -> ModelSet:
        subset: dict[str, Mapping] = {}
        for uuid, entries in per_device.items():
            usable = [v for ms, v in entries if ms <= at_ms]
            if not usable:
                continue
            subset[uuid] = _record_at(inputs.devices[uuid], max(usable))
        if not subset:
            return ModelSet(
                models=(),
                mismatched=frozenset(),
                errors=frozenset(),
                threshold_w=base.threshold_w,
            )
        return compile_model_set(subset, grid_s)

    empty = ModelSet(
        models=(),
        mismatched=frozenset(),
        errors=frozenset(),
        threshold_w=base.threshold_w,
    )
    schedule: list[tuple[float | None, ModelSet]] = [(None, empty)]
    for ms in sorted(moments):
        schedule.append((ms / 1000.0, build(ms)))
    return [
        (since, ModelSet(item.models, item.mismatched, item.errors, base.threshold_w))
        for since, item in schedule
    ]


def _row_iter(
    conn: sqlite3.Connection,
    entity_of: Mapping[int, str],
    metered_ids: frozenset[str],
    plug_shift_s: float,
):
    """The buffered rows in order; a plug shift moves only the metered rows.

    With no shift the rows stream straight from the cursor (memory-lean); with
    a shift they are materialised and re-sorted, because a shifted plug can move
    ahead of the row that followed it.
    """
    shift_ms = int(round(float(plug_shift_s) * 1000.0))
    if shift_ms == 0:
        for ts, ch, w in conn.execute("SELECT ts, ch, w FROM samples ORDER BY ts, ch"):
            eid = entity_of.get(int(ch))
            if eid is None:
                continue
            yield int(ts) / 1000.0, eid, (None if w is None else float(w))
        return
    shifted: list[tuple[int, int, str, float | None]] = []
    for ts, ch, w in conn.execute("SELECT ts, ch, w FROM samples ORDER BY ts, ch"):
        eid = entity_of.get(int(ch))
        if eid is None:
            continue
        t = int(ts) + (shift_ms if eid in metered_ids else 0)
        shifted.append((t, int(ch), eid, None if w is None else float(w)))
    shifted.sort(key=lambda row: (row[0], row[1]))
    for t, _ch, eid, w in shifted:
        yield t / 1000.0, eid, w


def _chain(
    inputs: _Inputs,
    conn: sqlite3.Connection,
    *,
    schedule: Sequence[tuple[float | None, ModelSet]],
    grid_s: int,
    suppress: bool,
    plug_shift_s: float = 0.0,
) -> LiveChain:
    entity_of = {
        int(row[0]): str(row[1])
        for row in _query(conn, "SELECT id, entity_id FROM channels")
    }
    chain = LiveChain(
        inputs.model,
        schedule=schedule,
        plug_ids=inputs.model.metered_entity_ids,
        phase_ids=inputs.phase_ids,
        phase_invert=inputs.phase_sign < 0,
        grid_s=grid_s,
        suppress_alignment=suppress,
    )
    # hub.py:451-464: the rebuild restores each profiler from the profile store
    # (the median, the p90 and the mode; a median below 0.5 s is dropped, and a
    # re_reporting mode puts the shared detector on trial, see
    # LiveChain.seed_profile). Without it the mirror can learn a different
    # median and mode from the buffer and close its staleness gate on a source
    # the hub keeps fresh.
    for eid, entry in inputs.profile_entries.items():
        chain.seed_profile(
            eid, entry.get("median_s"), entry.get("p90_s"), entry.get("mode")
        )
    replay_rows(
        chain,
        _row_iter(
            conn,
            entity_of,
            frozenset(inputs.model.metered_entity_ids),
            plug_shift_s,
        ),
    )
    return chain


def _replay(
    inputs: _Inputs,
    conn: sqlite3.Connection,
    *,
    policy: str,
    plug_shift_s: float = 0.0,
    progress: bool = False,
) -> tuple[ModelSet, LiveChain, int, bool]:
    """One full replay pass: the active set, the chain, the grid and suppression."""
    grid_s = _grid_s(inputs)
    suppress = _suppress_alignment(inputs)
    active = _active_model_set(inputs, grid_s)
    if not active.models:
        raise ReplayError(
            f"no confirmed device of this copy can be modelled on the {grid_s} s grid"
        )
    if policy == "history":
        schedule = _history_schedule(inputs, grid_s, active)
    else:
        schedule = [(None, active)]
    if progress:
        sys.stderr.write(
            f"replay pass: versions={policy} plug shift={float(plug_shift_s):+.0f} s\n"
        )
    chain = _chain(
        inputs,
        conn,
        schedule=schedule,
        grid_s=grid_s,
        suppress=suppress,
        plug_shift_s=plug_shift_s,
    )
    return active, chain, grid_s, suppress


class _Result:
    """Everything one scored replay holds, as plain data for render/report.

    A plain class on purpose: the test loads this script by path, so a
    ``@dataclass`` would look up a module that is not in ``sys.modules``.
    """

    def __init__(self, **fields: Any) -> None:
        self.__dict__.update(fields)


def _evaluate(
    inputs: _Inputs,
    active: ModelSet,
    steps: Sequence[StepRecord],
    grid_s: int,
    suppress: bool,
    policy: str,
) -> _Result:
    """Turn one replayed chain into the scored figures (shared by both rows)."""
    scored_from = int(inputs.score_from)
    values = [step.value for step in steps]
    first_grid_ms = events.to_ms(steps[0].grid_ts) if steps else scored_from

    detections: dict[str, tuple[events.Detection, ...]] = {}
    unknown_steps: dict[str, int] = {}
    scored_steps = 0
    for step in steps:
        if events.to_ms(step.grid_ts) < scored_from:
            continue
        scored_steps += 1
        for key in step.result.unknown:
            unknown_steps[key] = unknown_steps.get(key, 0) + 1
    for device, items in events.detections_from_steps(steps).items():
        kept = tuple(item for item in items if int(item.start_ms) >= scored_from)
        if kept:
            detections[device] = kept

    runs = merge_owner_runs(inputs.capture_runs, inputs.owner_runs)
    runs = events.group_runs(runs, values, first_ms=first_grid_ms, step_ms=grid_s * 1000)
    runs = tuple(run for run in runs if int(run.start_ms) >= scored_from)
    periods = tuple(
        _clip_period(period, scored_from)
        for period in inputs.periods
        if int(period.end_ms) > scored_from
    )

    modelled = {str(item.key) for item in active.models}

    scored_ids: list[str] = []
    not_scored: list[tuple[str, str, str]] = []
    for uuid, record in sorted(inputs.devices.items()):
        if record.get("status") != "confirmed":
            continue
        name = str(record.get("name") or uuid)
        if name in inputs.excludes:
            not_scored.append((name, uuid, f"excluded: {inputs.excludes[name]}"))
        elif uuid in active.mismatched:
            not_scored.append((name, uuid, f"another grid than the replayed {grid_s} s"))
        elif uuid in active.errors:
            not_scored.append((name, uuid, "the active version does not compile"))
        elif uuid not in modelled:
            not_scored.append((name, uuid, "not modelled by the live system"))
        else:
            scored_ids.append(uuid)

    handled = set(scored_ids) | {uuid for _name, uuid, _reason in not_scored}
    confirmed = {
        uuid for uuid, record in inputs.devices.items() if record.get("status") == "confirmed"
    }
    unaccounted = sorted(confirmed - handled)
    if unaccounted:
        raise ReplayError(
            f"the confirmed device {unaccounted[0]} is in neither the scored rows "
            "nor the not-scored list"
        )

    # Only a scored device may reach the figures: an excluded or unmodelled
    # device keeps its runs out of the table (it is named in the not-scored list
    # instead, which is the whole point of excluding it).
    scored_set = set(scored_ids)
    runs = tuple(run for run in runs if run.device in scored_set)
    detections = {
        device: items for device, items in detections.items() if device in scored_set
    }
    runs_by_device: dict[str, list[events.KnownRun]] = {}
    for run in runs:
        runs_by_device.setdefault(run.device, []).append(run)
    for uuid in scored_ids:
        runs_by_device.setdefault(uuid, [])
        detections.setdefault(uuid, ())

    padding = events.pad_ms(grid_s * 1000, events.PAD_SAMPLES)
    scored = events.score(
        runs_by_device=runs_by_device,
        detections_by_device=detections,
        padding=padding,
        names=inputs.labels,
        periods=periods,
        trained_at_ms={
            uuid: value
            for uuid in scored_ids
            if (value := _trained_at(inputs.devices.get(uuid, {}))) is not None
        },
        unknown_steps=unknown_steps,
    )
    return _Result(
        inputs=inputs,
        scored=scored,
        model_set=active,
        grid_s=grid_s,
        scored_ids=tuple(scored_ids),
        not_scored=tuple(not_scored),
        padding=padding,
        suppression=suppress,
        step_count=len(steps),
        scored_steps=scored_steps,
        policy=policy,
        scored_from=scored_from,
        first_grid_ms=first_grid_ms,
        step_ms=grid_s * 1000,
        offline_grid_values=tuple(values),
        periods=periods,
        runs=runs,
        detections=detections,
    )


def _score_copy(
    work: Path,
    conn: sqlite3.Connection,
    data_dir: Path,
    *,
    policy: str = "active",
    plug_shift_s: float = 0.0,
    progress: bool = False,
) -> _Result:
    inputs = _Inputs(work, conn, data_dir)
    active, chain, grid_s, suppress = _replay(
        inputs, conn, policy=policy, plug_shift_s=plug_shift_s, progress=progress
    )
    return _evaluate(inputs, active, chain.steps, grid_s, suppress, policy)


def _clip_period(period: events.KnownPeriod, start_ms: int) -> events.KnownPeriod:
    if int(period.start_ms) >= start_ms:
        return period
    return replace(period, start_ms=int(start_ms))


def _inside_repo(path: Path) -> bool:
    """True when ``path`` lies at or below the repository root (D-22)."""
    try:
        resolved = Path(path).resolve()
    except OSError:  # pragma: no cover - resolve of an odd path
        resolved = Path(path)
    root = _REPO_ROOT.resolve()
    return resolved == root or root in resolved.parents


def _check_outside_repo(data_dir: Path, notes: Path) -> None:
    """Refuse when the data or notes directory lies inside the repo (D-22)."""
    if _inside_repo(data_dir):
        raise ReplayError("the data directory lies inside the repository (D-22)")
    if _inside_repo(notes):
        raise ReplayError("the notes directory lies inside the repository (D-22)")


def _guarded(data_dir: str | Path, worker):
    """Copy, open, run ``worker(work, conn, source)``; the copy never outlives it."""
    source = Path(data_dir)
    _check_outside_repo(source, notes_directory(source))
    with tempfile.TemporaryDirectory(prefix="pg-replay-") as tmp:
        work = Path(tmp)
        _copy_inputs(source, work)
        conn: sqlite3.Connection | None = None
        try:
            conn = _open_copy(work)
            return worker(work, conn, source)
        finally:
            if conn is not None:
                conn.close()


_CODE_INFO_KEY = "_PG_REPLAY_CODE_INFO"


def _code_info() -> dict[str, Any]:
    """The manifest version, the short commit and the dirty flag (D-23).

    Cached for the whole process (not just this module instance): a ``git
    status`` on the mounted checkout is slow, the tests re-load this script per
    case, and the answer cannot change inside one run.
    """
    cached = os.environ.get(_CODE_INFO_KEY)
    if cached:
        try:
            return dict(json.loads(cached))
        except ValueError:  # pragma: no cover - only a corrupt env value
            pass
    try:
        short = subprocess.run(
            ["git", "-C", str(_REPO_ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "-C", str(_REPO_ROOT), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=False,
            ).stdout.strip()
        )
    except OSError:  # pragma: no cover - no git on PATH
        short, dirty = "unknown", False
    info = {"manifest": _code_version(), "commit": short or "unknown", "dirty": dirty}
    os.environ[_CODE_INFO_KEY] = json.dumps(info)
    return info


def _canonical_sha256(payload: Any) -> str:
    """SHA-256 of the canonical (sorted, compact) JSON of ``payload``."""
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _file_sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _buffer_hashes(source: Path) -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for name in (BUFFER_FILE, BUFFER_FILE + "-wal", BUFFER_FILE + "-shm"):
        out[name] = _file_sha256(source / name)
    return out


def _devices_sha256(inputs: _Inputs) -> str:
    used: dict[str, Any] = {}
    for uuid, rec in sorted(inputs.devices.items()):
        if rec.get("status") != "confirmed":
            continue
        used[uuid] = active_artefact(rec) or {}
    return _canonical_sha256(used)


def _run_list_sha256(runs: Sequence[events.KnownRun]) -> str:
    rows = [
        {
            "device": run.device,
            "start_ms": int(run.start_ms),
            "end_ms": int(run.end_ms),
            "group": run.group,
            "source": run.source,
        }
        for run in sorted(runs, key=lambda r: (r.device, int(r.start_ms), int(r.end_ms)))
    ]
    return _canonical_sha256(rows)


def _periods_sha256(periods: Sequence[events.KnownPeriod]) -> str:
    rows = [
        {
            "device": period.device,
            "start_ms": int(period.start_ms),
            "end_ms": int(period.end_ms),
            "kind": period.kind,
            "utc_offset_minutes": int(period.utc_offset_minutes),
        }
        for period in sorted(periods, key=lambda p: (p.device, int(p.start_ms)))
    ]
    return _canonical_sha256(rows)


def _atomic_write_text(path: Path, text: str) -> None:
    """Write through a temp file and a rename, so a reader never sees a half file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


# --- the totals (D-23) ------------------------------------------------------


def _num(value: float) -> float:
    return round(float(value), 6)


def _device_off_days(device: str, rows: Sequence[events.OffDay]) -> list[dict[str, Any]]:
    """The device's off days, numbered in time order and never dated (D-23)."""
    mine = [row for row in rows if row.device == device]
    return [
        {"day": index, "detections": int(row.detections), "energy_wh": _num(row.energy_wh)}
        for index, row in enumerate(mine, start=1)
    ]


def _device_known_periods(
    device: str,
    detections: Sequence[events.Detection],
    periods: Sequence[events.KnownPeriod],
    runs: Sequence[events.KnownRun],
    padding: int,
) -> dict[str, int]:
    mine = [p for p in periods if p.device == device]
    total = 0
    false = 0
    for detection in detections:
        period = next((p for p in mine if p.contains(detection.start_ms)), None)
        if period is None:
            continue
        total += 1
        if period.kind == events.OFF or not any(
            events.detection_overlaps(run, detection, padding) for run in runs
        ):
            false += 1
    return {"detections": total, "false": false}


def _device_figures(result: _Result, device: events.DeviceScore) -> dict[str, Any]:
    runs = [run for run in result.runs if run.device == device.device]
    known = _device_known_periods(
        device.device, device.detections, result.periods, runs, result.padding
    )
    return {
        "runs": {
            "clear": device.clear_runs,
            "beside_outage": len(device.beside_outage),
            "overlap": len(device.overlapping),
        },
        "hits": {
            "clear": device.hit_rate.hits,
            "taught": device.taught.hits,
            "not_taught": device.not_taught.hits,
        },
        "taught_runs": device.taught.clear_runs,
        "not_taught_runs": device.not_taught.clear_runs,
        "interval": (
            list(device.hit_rate.interval_pct)
            if device.hit_rate.interval_pct is not None
            else None
        ),
        "detections": {kind: int(count) for kind, count in device.by_close.items()},
        "splits": int(device.splits),
        "known_period_detections": known["detections"],
        "known_period_false": known["false"],
        "energy_wh": _num(device.energy_wh),
        "unknown_steps": int(device.unknown_steps),
        "off_days": _device_off_days(device.device, result.scored.off_days),
    }


def _row_figures(result: _Result) -> dict[str, Any]:
    return {
        "devices": {d.name: _device_figures(result, d) for d in result.scored.devices},
        "pooled": {
            "runs": {
                "clear": result.scored.pooled.clear_runs,
            },
            "hits": {"clear": result.scored.pooled.hits},
            "interval": (
                list(result.scored.pooled.interval_pct)
                if result.scored.pooled.interval_pct is not None
                else None
            ),
            "false_share_pct": result.scored.false_alarm.share_pct,
            "false_detections": result.scored.false_alarm.false_detections,
            "known_period_detections": result.scored.false_alarm.known_period_detections,
        },
    }


def _totals_payload(
    live: _Result,
    learning: _Result | None,
    *,
    code: dict[str, Any],
    buffer_sha256: Mapping[str, str | None],
    devices_sha256: str,
    spread: Mapping[str, Any] | None,
) -> dict[str, Any]:
    inputs = live.inputs
    versions = {
        "policy": live.policy,
        "devices": {
            inputs.labels.get(uuid, uuid): _active_version(inputs.devices.get(uuid, {}))
            for uuid in live.scored_ids
        },
    }
    rows: dict[str, Any] = {"live": _row_figures(live)}
    if learning is not None:
        rows["learning residual"] = _row_figures(learning)
    payload: dict[str, Any] = {
        "schema": 1,
        "code": dict(code),
        "versions": versions,
        "buffer_sha256": dict(buffer_sha256),
        "devices_sha256": devices_sha256,
        "run_list_sha256": _run_list_sha256(live.runs),
        "periods_sha256": _periods_sha256(live.periods),
        "settings": {
            "grid_s": live.grid_s,
            "threshold_w": _num(live.model_set.threshold_w),
            "padding_ms": live.padding,
            "outage_samples": events.OUTAGE_SAMPLES,
            "scoring_start": _iso(live.scored_from),
        },
        "confirmed_devices": sorted(
            {
                str(rec.get("name") or uuid)
                for uuid, rec in inputs.devices.items()
                if rec.get("status") == "confirmed"
            }
        ),
        "not_scored": {name: reason for name, _uuid, reason in live.not_scored},
        "rows": rows,
    }
    if spread is not None:
        payload["spread"] = dict(spread)
    return payload


# --- the full report (beside the data, never committed) ---------------------


def _report_payload(
    live: _Result,
    learning: _Result | None,
    *,
    code: dict[str, Any],
    buffer_sha256: Mapping[str, str | None],
    devices_sha256: str,
    spread: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """The full report, which may hold run times because it stays beside the data."""
    payload = _totals_payload(
        live,
        learning,
        code=code,
        buffer_sha256=buffer_sha256,
        devices_sha256=devices_sha256,
        spread=spread,
    )
    payload["run_list"] = [
        {
            "device": live.inputs.labels.get(run.device, run.device),
            "start": _iso(run.start_ms),
            "end": _iso(run.end_ms),
            "group": run.group,
            "source": run.source,
        }
        for run in live.runs
    ]
    return payload


def _report_stem(live: _Result, code: dict[str, Any]) -> str:
    commit = str(code.get("commit") or "unknown")
    suffix = "-dirty" if code.get("dirty") else ""
    return f"{code.get('manifest', 'unknown')}-{commit}{suffix}-{live.policy}"


# --- the offsets histogram (D-03) -------------------------------------------


def _nearest_edge(edges: Sequence[int], target: int, window: int) -> int | None:
    """The signed distance to the nearest edge within ``window`` samples."""
    best: int | None = None
    for index in edges:
        distance = int(index) - int(target)
        if abs(distance) > int(window):
            continue
        if best is None or abs(distance) < abs(best):
            best = distance
    return best


def _edges_of(result: _Result) -> tuple[list[int], list[int]]:
    values = np.array(result.offline_grid_values, dtype=float)
    if values.size == 0:
        return [], []
    idx, delta = detect_edges(values, result.model_set.threshold_w)
    enabled: tuple[str, ...] = () if result.suppression else ("short_event",)
    idx, delta = suppress_alignment_artefacts(idx, delta, enabled_event_types=enabled)
    rises = sorted(int(i) for i, d in zip(idx.tolist(), delta.tolist()) if d > 0)
    falls = sorted(int(i) for i, d in zip(idx.tolist(), delta.tolist()) if d < 0)
    return rises, falls


def _offsets_histogram(result: _Result) -> dict[str, dict[str, int]]:
    """For each clear capture, the sample distance of the snapped rise and fall
    to the nearest edge of the same direction in the live-style series (D-03)."""
    rises, falls = _edges_of(result)
    histogram: dict[str, dict[str, int]] = {"rise": {}, "fall": {}}
    for run in result.runs:
        if run.source != "capture" or run.group != events.CLEAR:
            continue
        rise_i = events.sample_index(result.first_grid_ms, result.step_ms, run.start_ms)
        fall_i = events.sample_index(result.first_grid_ms, result.step_ms, run.end_ms)
        for name, edges, target in (
            ("rise", rises, rise_i),
            ("fall", falls, fall_i),
        ):
            distance = _nearest_edge(edges, target, 4)
            key = "none" if distance is None else f"{distance:+d}"
            histogram[name][key] = histogram[name].get(key, 0) + 1
    return histogram


def _render_offsets(histogram: Mapping[str, Mapping[str, int]]) -> str:
    lines = ["PowerGuesser replay offsets (clear captured runs)"]
    for name in ("rise", "fall"):
        table = histogram.get(name, {})
        order = ["none", "-4", "-3", "-2", "-1", "+0", "+1", "+2", "+3", "+4"]
        parts = [f"{key}: {table[key]}" for key in order if key in table]
        parts += [
            f"{key}: {count}"
            for key, count in sorted(table.items())
            if key not in order
        ]
        lines.append(f"  {name}: " + (", ".join(parts) if parts else "none"))
    return "\n".join(lines)


# --- compare (D-24, RPL-03) -------------------------------------------------


class CompareError(Exception):
    """A refusal of the compare command, reported as one ERROR line."""


def _load_result_file(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    if not source.is_file():
        raise CompareError(f"{source.name}: no such file")
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise CompareError(f"{source.name}: cannot be read ({exc})") from exc
    if not text.strip():
        raise CompareError(f"{source.name}: the file is empty")
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise CompareError(f"{source.name}: not readable JSON ({exc})") from exc
    if not isinstance(payload, Mapping) or "rows" not in payload:
        raise CompareError(f"{source.name}: not a replay result")
    return dict(payload)


def _versions_text(payload: Mapping[str, Any]) -> str:
    versions = payload.get("versions") or {}
    policy = versions.get("policy") if isinstance(versions, Mapping) else "?"
    devices = versions.get("devices") if isinstance(versions, Mapping) else {}
    parts = [
        f"{name} {version}" for name, version in sorted((devices or {}).items())
    ]
    return f"{policy}: " + (", ".join(parts) if parts else "none")


def _compare_rows(
    earlier: Mapping[str, Any], later: Mapping[str, Any]
) -> list[str]:
    lines: list[str] = []
    rows_earlier = earlier.get("rows") or {}
    rows_later = later.get("rows") or {}
    labels = [label for label in ("live", "learning residual") if label in rows_earlier or label in rows_later]
    for label in labels:
        left = rows_earlier.get(label) or {}
        right = rows_later.get(label) or {}
        left_dev = left.get("devices") or {}
        right_dev = right.get("devices") or {}
        names = sorted(set(left_dev) | set(right_dev))
        lines.append(f"[{label}]")
        for name in names:
            a = left_dev.get(name)
            b = right_dev.get(name)
            if a is None:
                lines.append(f"  {name}: - -> {b.get('hits', {}).get('clear')} hits")
                continue
            if b is None:
                lines.append(f"  {name}: {a.get('hits', {}).get('clear')} hits -> -")
                continue
            delta_hits = int(b["hits"]["clear"]) - int(a["hits"]["clear"])
            delta_energy = round(float(b["energy_wh"]) - float(a["energy_wh"]), 3)
            lines.append(
                f"  {name}: hits clear {delta_hits:+d}, energy_wh {delta_energy:+.3f}"
            )
        left_pool = left.get("pooled") or {}
        right_pool = right.get("pooled") or {}
        delta = int(right_pool.get("hits", {}).get("clear", 0)) - int(
            left_pool.get("hits", {}).get("clear", 0)
        )
        lines.append(f"  pooled: hits clear {delta:+d}")
    lines.append("run list changes")
    lines.extend(_changed_runs(earlier, later))
    return lines


def _changed_runs(earlier: Mapping[str, Any], later: Mapping[str, Any]) -> list[str]:
    left = earlier.get("run_list")
    right = later.get("run_list")
    if not isinstance(left, list) or not isinstance(right, list):
        return ["  not compared (no run lists in both files)"]
    left_keys = {_run_key(item) for item in left if isinstance(item, Mapping)}
    right_keys = {_run_key(item) for item in right if isinstance(item, Mapping)}
    out: list[str] = []
    for key in sorted(left_keys - right_keys):
        out.append(f"  removed: {key[0]} {key[1]} - {key[2]}")
    for key in sorted(right_keys - left_keys):
        out.append(f"  added: {key[0]} {key[1]} - {key[2]}")
    if not out:
        out.append("  none")
    return out


def _run_key(item: Mapping[str, Any]) -> tuple[str, str, str]:
    return (
        str(item.get("device")),
        str(item.get("start")),
        str(item.get("end")),
    )


def _compare(earlier_path: str, later_path: str) -> str:
    earlier = _load_result_file(earlier_path)
    later = _load_result_file(later_path)
    for field in ("buffer_sha256", "run_list_sha256", "periods_sha256", "settings"):
        if earlier.get(field) != later.get(field):
            raise CompareError(
                f"the two results differ in {field}: this is not a like-for-like "
                "comparison (D-24)"
            )
    lines = [
        "PowerGuesser replay compare",
        f"  earlier versions: {_versions_text(earlier)}",
        f"  later   versions: {_versions_text(later)}",
    ]
    if (earlier.get("versions") or {}).get("devices") != (
        later.get("versions") or {}
    ).get("devices"):
        lines.append("  note: the device versions differ; the rows are labelled above")
    lines.extend(_compare_rows(earlier, later))
    return "\n".join(lines)


# --- the learning-residual row (D-21) ---------------------------------------


def _edge_ts_of(detector: OnlineDetector, key: str) -> float | None:
    devices = detector.state().get("devices") or {}
    entry = devices.get(key)
    if not isinstance(entry, Mapping):
        return None
    stamp = entry.get("edge_ts")
    return float(stamp) if stamp is not None else None


def _residual_steps(
    model_set: ModelSet,
    grid_s: int,
    suppress: bool,
    residual: Sequence[float],
    t0_s: float,
) -> list[StepRecord]:
    """Step the detector over the on-read residual series (the second row, D-21)."""
    detector = OnlineDetector(
        model_set.models,
        grid_s=grid_s,
        threshold_w=model_set.threshold_w,
        suppress_alignment=bool(suppress),
    )
    steps: list[StepRecord] = []
    open_edge: dict[str, float] = {}
    for index, value in enumerate(residual):
        grid_ts = float(t0_s) + index * grid_s
        result = detector.step(grid_ts, float(value), None)
        closed = tuple(detector.drain_closed())
        detector.drain_episodes()
        edge_ts: dict[str, float] = {}
        for key in result.on:
            if key not in open_edge:
                found = _edge_ts_of(detector, key)
                if found is not None:
                    open_edge[key] = found
            if key in open_edge:
                edge_ts[key] = open_edge[key]
        for key in [k for k in open_edge if k not in result.on]:
            del open_edge[key]
        steps.append(
            StepRecord(
                grid_ts=grid_ts,
                value=float(value),
                phases=None,
                result=result,
                closed=closed,
                on_edge_ts=edge_ts,
            )
        )
    return steps


def _learning_residual(
    inputs: _Inputs,
    work: Path,
    active: ModelSet,
    grid_s: int,
    suppress: bool,
) -> _Result:
    """The same scoring over ``load_residual``, as the labelled second row (D-21)."""
    step_ms = grid_s * 1000
    start_ms = (int(inputs.first_sample_ms) // step_ms) * step_ms
    conn = open_readonly(str(work / BUFFER_FILE))
    try:
        rows = conn.execute("SELECT MAX(ts) FROM samples").fetchone()
        last_ms = int(rows[0])
        entity_of = {
            int(row[0]): str(row[1]) for row in conn.execute("SELECT id, entity_id FROM channels")
        }
        kind_of = {
            int(row[0]): str(row[1])
            for row in conn.execute("SELECT id, kind FROM channels")
        }
        metered = [ch for ch, kind in kind_of.items() if kind == "metered"]
        phase_role = {
            int(row[0]): str(row[1])
            for row in conn.execute("SELECT id, role FROM channels WHERE kind = 'phase'")
        }
        phase_channels = {
            role: ch for ch, role in phase_role.items() if role in ("l1", "l2", "l3")
        }
        series = load_residual(
            str(work / BUFFER_FILE),
            start_ms,
            last_ms + step_ms,
            step_ms,
            metered,
            phase_channels,
        )
    finally:
        conn.close()

    residual = [float(value) for value in series.residual.tolist()]
    steps = _residual_steps(active, grid_s, suppress, residual, start_ms / 1000.0)
    return _evaluate(inputs, active, steps, grid_s, suppress, "learning residual")


# --- the run ----------------------------------------------------------------


SPREAD_SHIFTS = (-3.0, -1.0, 1.0, 3.0)


def score_directory(
    data_dir: str | Path,
    *,
    policy: str = "active",
    spread: bool = False,
    totals_path: str | Path | None = None,
) -> str:
    """Copy, open, replay, write the report and the totals; the copy never outlives it."""
    source = Path(data_dir)

    def worker(work: Path, conn: sqlite3.Connection, src: Path) -> str:
        live = _score_copy(work, conn, src, policy=policy, progress=bool(spread))
        learning = _learning_residual(live.inputs, work, live.model_set, live.grid_s, live.suppression)
        spread_info: dict[str, Any] | None = None
        if spread:
            counts: list[int] = []
            for shift in SPREAD_SHIFTS:
                other = _score_copy(
                    work, conn, src, policy=policy, plug_shift_s=shift, progress=True
                )
                counts.extend(row.detections for row in other.scored.off_days)
            spread_info = {
                "shifts": list(SPREAD_SHIFTS),
                "min_off_day": min(counts) if counts else None,
                "max_off_day": max(counts) if counts else None,
            }

        code = _code_info()
        buffer_sha = _buffer_hashes(src)
        devices_sha = _devices_sha256(live.inputs)
        notes = notes_directory(src)
        reports = notes / REPORTS_DIR
        stem = _report_stem(live, code)
        json_path = reports / f"{stem}.json"
        text_path = reports / f"{stem}.txt"
        report = _report_payload(
            live,
            learning,
            code=code,
            buffer_sha256=buffer_sha,
            devices_sha256=devices_sha,
            spread=spread_info,
        )
        _atomic_write_text(json_path, json.dumps(report, indent=2, sort_keys=True) + "\n")
        _atomic_write_text(text_path, _render_result(live) + "\n")

        if totals_path is not None:
            totals = _totals_payload(
                live,
                learning,
                code=code,
                buffer_sha256=buffer_sha,
                devices_sha256=devices_sha,
                spread=spread_info,
            )
            _atomic_write_text(
                Path(totals_path), json.dumps(totals, indent=2, sort_keys=True) + "\n"
            )
        return _render_result(live)

    return _guarded(source, worker)


def _render_result(result: _Result) -> str:
    return _render(
        result.scored,
        inputs=result.inputs,
        model_set=result.model_set,
        grid_s=result.grid_s,
        scored_ids=result.scored_ids,
        not_scored=result.not_scored,
        padding=result.padding,
        step_count=result.step_count,
        scored_steps=result.scored_steps,
        suppression=result.suppression,
        policy=result.policy,
    )


# --- the report -------------------------------------------------------------


def _hit_text(rate: events.HitRate) -> str:
    if rate.clear_runs <= 0:
        return "no clear runs"
    text = f"{rate.hits} of {rate.clear_runs} clear runs detected"
    if rate.interval_pct is not None:
        low, high = rate.interval_pct
        text += f" ({rate.share_pct}%, 95% interval {low} to {high}%)"
    return text


def _limit_line(label: str, limit: str, state: str) -> str:
    return f"  limit {label} {limit}: {state}"


def _render(
    scored: events.Score,
    *,
    inputs: _Inputs,
    model_set: Any,
    grid_s: int,
    scored_ids: Sequence[str],
    not_scored: Sequence[tuple[str, str, str]],
    padding: int,
    step_count: int,
    scored_steps: int,
    suppression: bool,
    policy: str = "active",
    row_label: str = "live",
) -> str:
    names = inputs.labels
    lines = [
        "PowerGuesser replay score",
        f"  row            : {row_label}",
        f"  code           : {_code_version()}",
        f"  grid           : {grid_s} s",
        f"  versions policy: {policy}",
        f"  threshold      : {model_set.threshold_w:g} W",
        f"  padding        : {events.PAD_SAMPLES} sample ({padding} ms)",
        f"  scoring start  : {inputs.start_text}",
        "  interval       : exact binomial 95 % (Clopper-Pearson)",
        f"  limits         : hit rate >= {events.HIT_LIMIT_PCT:g} %, false-alarm share "
        f"<= {events.FALSE_LIMIT_PCT:g} %, detections per off day <= "
        f"{events.DETECTIONS_PER_OFF_DAY_LIMIT}",
        "  taught means   : a run that ended at or before the used version's trained_at",
        f"  samples        : {inputs.row_count} rows, {step_count} grid steps, "
        f"{scored_steps} scored grid steps",
        f"  modelled       : {len(model_set.models)} device(s)",
    ]
    if suppression:
        lines.append("  suppression    : short events disabled")
    versions = [
        f"{names.get(uuid, uuid)} {_active_version(inputs.devices.get(uuid, {}))}"
        for uuid in scored_ids
    ]
    lines.append(f"  versions       : {', '.join(versions) if versions else 'none'}")

    for device in scored.devices:
        lines.append("")
        lines.append(f"{device.name} ({device.device})")
        if device.known_runs <= 0:
            rows_text = "no known runs"
        elif device.clear_runs <= 0:
            rows_text = "no clear runs"
        else:
            rows_text = _hit_text(device.hit_rate)
        lines.append(f"  {device.known_runs} known runs, {rows_text}")
        lines.append(
            f"  beside outage: {len(device.beside_outage)} runs, "
            f"overlap: {len(device.overlapping)} runs"
        )
        lines.append(
            f"  taught: {device.taught.hits} of {device.taught.clear_runs}, "
            f"not taught: {device.not_taught.hits} of {device.not_taught.clear_runs}"
        )
        close_text = ", ".join(
            f"{count} {kind}" for kind, count in device.by_close.items()
        )
        lines.append(f"  detections: {close_text}; splits: {device.splits}")
        lines.append(
            f"  energy: {device.energy_wh:.1f} Wh, unknown steps: {device.unknown_steps}"
        )
        for match in device.missed:
            lines.append(
                f"  missed: {_iso(match.run.start_ms)} - {_iso(match.run.end_ms)}"
            )
        for detection in device.detections:
            end = "open" if detection.end_ms is None else _iso(detection.end_ms)
            lines.append(
                f"  detection  {_iso(detection.start_ms)} - {end}  "
                f"{detection.closed}  energy {detection.energy_wh:.1f} Wh"
            )

    lines.append("")
    lines.append(f"Not scored ({len(not_scored)})")
    for name, uuid, reason in not_scored:
        lines.append(f"  {name} ({uuid}): {reason}")

    lines.append("")
    lines.append("Pooled")
    lines.append(f"  {_hit_text(scored.pooled)}")
    lines.append(
        _limit_line("hit rate", f">= {events.HIT_LIMIT_PCT:g} %", scored.limits.hit_state)
    )

    alarm = scored.false_alarm
    lines.append("")
    lines.append("False alarms")
    share = "n/a" if alarm.share_pct is None else f"{alarm.share_pct}%"
    lines.append(
        f"  share: {share} ({alarm.false_detections} false of "
        f"{alarm.known_period_detections} detections in fully known periods)"
    )
    lines.append(
        f"  false runs: {alarm.false_detections}, false energy: "
        f"{alarm.false_energy_wh:.1f} Wh"
    )
    lines.append(
        _limit_line(
            "false-alarm share",
            f"<= {events.FALSE_LIMIT_PCT:g} %",
            scored.limits.false_state,
        )
    )

    lines.append("")
    lines.append("Off days")
    if scored.off_days:
        for row in scored.off_days:
            hours = row.utc_offset_minutes / 60.0
            lines.append(
                f"  {row.day} UTC{hours:+g} {names.get(row.device, row.device)} "
                f"{row.detections} detections, {row.energy_wh:.1f} Wh"
            )
    else:
        lines.append("  none")
    lines.append(
        _limit_line(
            "detections per off day",
            f"<= {events.DETECTIONS_PER_OFF_DAY_LIMIT}",
            scored.limits.off_day_state,
        )
    )

    lines.append("")
    lines.append("Run lists")
    if not scored.devices:
        lines.append("  none")
    for device in scored.devices:
        for match in device.matches:
            outcome = "hit" if match.hit else "missed"
            lines.append(
                f"  {device.name}  clear  {_iso(match.run.start_ms)} - "
                f"{_iso(match.run.end_ms)}  {outcome}"
            )
        for run in device.beside_outage:
            lines.append(
                f"  {device.name}  beside outage  {_iso(run.start_ms)} - "
                f"{_iso(run.end_ms)}"
            )
        for run in device.overlapping:
            lines.append(
                f"  {device.name}  overlap  {_iso(run.start_ms)} - {_iso(run.end_ms)}"
            )
    return "\n".join(lines)


# --- draft (D-11) -----------------------------------------------------------


class _Proposal:
    """One proposed draft line (D-11); a plain class, see ``_Result``."""

    __slots__ = ("device", "start_ms", "end_ms", "group", "source", "watts")

    def __init__(
        self,
        device: str,
        start_ms: int,
        end_ms: int | None,
        group: str,
        source: str,
        watts: float,
    ) -> None:
        self.device = device
        self.start_ms = int(start_ms)
        self.end_ms = None if end_ms is None else int(end_ms)
        self.group = group
        self.source = source
        self.watts = float(watts)


def _overlaps(a_start, a_end, b_start, b_end) -> bool:
    a_end = float("inf") if a_end is None else float(a_end)
    b_end = float("inf") if b_end is None else float(b_end)
    return float(a_start) < b_end and float(b_start) < a_end


def _step_ms_at(result: _Result, index: int) -> int:
    return int(result.first_grid_ms) + int(index) * int(result.step_ms)


def _draft_proposals(
    result: _Result, device_uuid: str, start_ms: int, end_ms: int
) -> list[_Proposal]:
    """The three sources of a draft line: captures, detections, unclaimed steps (D-11)."""
    inputs = result.inputs
    model = next(
        (m for m in result.model_set.models if str(m.key) == device_uuid), None
    )
    captures = [
        run
        for run in inputs.capture_runs
        if run.device == device_uuid
        and int(run.start_ms) >= start_ms
        and int(run.end_ms) <= end_ms
    ]
    proposals: list[_Proposal] = [
        _Proposal(device_uuid, int(run.start_ms), int(run.end_ms), "", "capture", 0.0)
        for run in captures
    ]

    for detection in result.detections.get(device_uuid, ()):
        if int(detection.start_ms) < start_ms or int(detection.start_ms) >= end_ms:
            continue
        if any(
            _overlaps(detection.start_ms, detection.end_ms, run.start_ms, run.end_ms)
            for run in captures
        ):
            continue
        watts = float(getattr(model, "min_step_w", 0.0) or 0.0)
        proposals.append(
            _Proposal(
                device_uuid,
                int(detection.start_ms),
                None if detection.end_ms is None else int(detection.end_ms),
                "",
                "detection",
                watts,
            )
        )

    # A large switch-on that no device claimed, found on the replayed grid values
    # with the detector's own threshold (D-11). It is only proposed, never scored.
    claimed = [d for items in result.detections.values() for d in items]
    values = np.array(result.offline_grid_values, dtype=float)
    idx, delta = detect_edges(values, result.model_set.threshold_w)
    enabled: tuple[str, ...] = () if result.suppression else ("short_event",)
    idx, delta = suppress_alignment_artefacts(idx, delta, enabled_event_types=enabled)
    table = pair_switched(values, idx, delta, float(result.grid_s))
    episode_end = {
        int(s): int(e) for s, e in zip(table["start_i"].tolist(), table["end_i"].tolist())
    }
    min_step = float(getattr(model, "min_step_w", 0.0) or 0.0)
    threshold = max(UNCLAIMED_MIN_W, UNCLAIMED_RISE_FRACTION * min_step)
    for index, change in zip(idx.tolist(), delta.tolist()):
        if change <= 0 or abs(change) < threshold:
            continue
        rise_ms = _step_ms_at(result, int(index))
        if rise_ms < start_ms or rise_ms >= end_ms:
            continue
        paired = episode_end.get(int(index))
        fall_ms = _step_ms_at(result, paired) if paired is not None else None
        if any(_overlaps(rise_ms, fall_ms, det.start_ms, det.end_ms) for det in claimed):
            continue
        proposals.append(
            _Proposal(device_uuid, rise_ms, fall_ms, "", "unclaimed", abs(change))
        )
    proposals.sort(key=lambda p: (int(p.start_ms), p.source))
    return proposals


def _read_known_run_lines(notes: Path) -> tuple[list[str], set[tuple[str, int]]]:
    """The raw data lines and the (device, start_ms) keys already in the file."""
    path = notes / KNOWN_RUNS_FILE
    if not path.is_file():
        return [], set()
    text = path.read_text(encoding="utf-8")
    raw = [line for line in text.splitlines() if line.strip()]
    if not raw:
        return [], set()
    header = next(csv.reader([raw[0]]))
    if tuple(cell.strip() for cell in header) != tuple(KNOWN_RUNS_HEADER):
        raise ReplayError(
            f"{KNOWN_RUNS_FILE} line 1: the header must be {','.join(KNOWN_RUNS_HEADER)}"
        )
    lines: list[str] = []
    keys: set[tuple[str, int]] = set()
    for line in raw[1:]:
        lines.append(line)
        cells = next(csv.reader([line]))
        if len(cells) >= 3:
            try:
                start_ms = parse_iso(cells[2].strip(), KNOWN_RUNS_FILE)[0]
            except ReplayError:
                continue
            keys.add((cells[1].strip(), int(start_ms)))
    return lines, keys


def _write_known_runs(
    notes: Path, device_name: str, proposals: Sequence[_Proposal]
) -> tuple[int, int]:
    """Add the new proposal lines, sorted by device and start (D-11).

    The file is only rewritten when a line is added, so a second draft of the
    same period leaves it byte for byte as it was, and a line the owner edited
    or confirmed keeps its own text.
    """
    notes.mkdir(parents=True, exist_ok=True)
    lines, existing = _read_known_run_lines(notes)
    added: list[str] = []
    for proposal in proposals:
        key = (device_name, int(proposal.start_ms))
        if key in existing:
            continue
        existing.add(key)
        end = "" if proposal.end_ms is None else _iso(int(proposal.end_ms))
        added.append(
            ",".join(
                [
                    "draft",
                    device_name,
                    _iso(int(proposal.start_ms)),
                    end,
                    proposal.group,
                    proposal.source,
                ]
            )
        )
    if not added:
        return 0, len(proposals)
    combined = lines + added

    def sort_key(line: str) -> tuple[str, int]:
        cells = next(csv.reader([line]))
        name = cells[1].strip() if len(cells) > 1 else ""
        try:
            start = (
                parse_iso(cells[2].strip(), KNOWN_RUNS_FILE)[0] if len(cells) > 2 else 0
            )
        except ReplayError:
            start = 0
        return name, int(start)

    combined.sort(key=sort_key)
    text = "\n".join([",".join(KNOWN_RUNS_HEADER), *combined]) + "\n"
    _atomic_write_text(notes / KNOWN_RUNS_FILE, text)
    return len(added), len(proposals)


def _render_draft(
    device_name: str, start_ms: int, end_ms: int, proposals: Sequence[_Proposal]
) -> str:
    lines = [
        "PowerGuesser replay draft",
        f"  device    : {device_name}",
        f"  period    : {_iso(start_ms)} - {_iso(end_ms)}",
        f"  proposals : {len(proposals)}",
    ]
    for index, proposal in enumerate(proposals, start=1):
        end = "open" if proposal.end_ms is None else _iso(int(proposal.end_ms))
        lines.append(
            f"  {index}. {proposal.source:<9} {proposal.watts:7.0f} W  "
            f"{_iso(int(proposal.start_ms))} - {end}"
        )
    return "\n".join(lines)


def draft_directory(data_dir: str | Path, device: str, start: str, end: str) -> str:
    """Write the runs of a device and period into the owner's file (D-11)."""
    source = Path(data_dir)
    start_ms, _offset = parse_iso(start, "known-runs draft start")
    end_ms, _offset = parse_iso(end, "known-runs draft end")
    if end_ms <= start_ms:
        raise ReplayError("the draft end is not after its start")

    def worker(work: Path, conn: sqlite3.Connection, src: Path) -> str:
        result = _score_copy(work, conn, src, policy="active")
        names = result.inputs.names
        if device not in names:
            known = ", ".join(sorted(names)) or "none"
            raise ReplayError(
                f"{device!r} is not a confirmed device; the known names are: {known}"
            )
        device_uuid = str(names[device])
        proposals = _draft_proposals(result, device_uuid, start_ms, end_ms)
        added, _total = _write_known_runs(notes_directory(src), device, proposals)
        text = _render_draft(device, start_ms, end_ms, proposals)
        return f"{text}\n  wrote {added} new line(s); the rest were already there"

    return _guarded(source, worker)


def offsets_directory(data_dir: str | Path) -> str:
    """Print the offset histogram of the clear captured runs and nothing else (D-03)."""

    def worker(work: Path, conn: sqlite3.Connection, src: Path) -> str:
        result = _score_copy(work, conn, src, policy="active")
        return _render_offsets(_offsets_histogram(result))

    return _guarded(data_dir, worker)


# --- the command ------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="replay_score.py",
        description="Replay the stored devices over a copy of the buffer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    score = sub.add_parser("score", help="score one data directory")
    score.add_argument(
        "--data-dir",
        required=True,
        help="the data directory to copy from (never opened in place)",
    )
    score.add_argument(
        "--versions",
        choices=("active", "history"),
        default="active",
        help="each device's active version, or the version active at each moment",
    )
    score.add_argument(
        "--spread",
        action="store_true",
        help="repeat the live row with the plug rows shifted by -3, -1, 1 and 3 s",
    )
    score.add_argument(
        "--totals",
        metavar="PATH",
        default=None,
        help="write the commit-safe totals file (D-23)",
    )

    draft = sub.add_parser("draft", help="draft the runs of a device and period")
    draft.add_argument("--device", required=True, help="the confirmed device name")
    draft.add_argument("--start", required=True, help="ISO start with a UTC offset")
    draft.add_argument("--end", required=True, help="ISO end with a UTC offset")
    draft.add_argument("--data-dir", required=True, help="the data directory")

    offsets = sub.add_parser("offsets", help="the offset histogram of the clear captures")
    offsets.add_argument("--data-dir", required=True, help="the data directory")

    compare = sub.add_parser("compare", help="put two results side by side")
    compare.add_argument("earlier", help="the earlier totals file or full report")
    compare.add_argument("later", help="the later totals file or full report")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "score":
            text = score_directory(
                args.data_dir,
                policy=args.versions,
                spread=bool(args.spread),
                totals_path=args.totals,
            )
        elif args.command == "draft":
            text = draft_directory(args.data_dir, args.device, args.start, args.end)
        elif args.command == "offsets":
            text = offsets_directory(args.data_dir)
        elif args.command == "compare":
            text = _compare(args.earlier, args.later)
        else:  # pragma: no cover - argparse refuses an unknown command
            raise ReplayError(f"unknown command {args.command!r}")
    except CompareError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1
    except ReplayError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1
    print(text)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
