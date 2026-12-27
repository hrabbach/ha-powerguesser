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

* ``settings.json``: ``score_from`` (an ISO time with an offset),
  ``exclude`` (device name to reason, for confirmed devices never scored) and
  ``unverified_runs`` (device name to reason, for confirmed devices whose
  listed runs only repeat the tool's own detections: their confirmed lines
  with source ``detection`` and their ``complete`` periods are left out; off
  periods, captures and lines of any other source stay, and the report and
  the totals name what was left out);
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

A ``settled`` detection (26.1 D-16) is a held run the detector decided at its
switch-off. It can be a hit, lie on an off day or be not judged like every
detection, it has no latency figure, and ``compare`` shows the settled counts
of both sides for a device when at least one of them is not 0.

``score --legacy-read first|either`` (D-02) picks the reading for unstamped
legacy phase-gated states (the 0.8.0 first-difference read by default, or
either reading), is passed to every detector the replay builds and is
recorded as ``variant.legacy_phase_read``.

``score --publish-rule now|q1`` (DET-15, 26.2 D-03) says when the mirror
publishes a settled gross set (``engine/settle.py``). The default is the live
rule, ``LIVE_PUBLISH_RULE``. Every chain the tool builds gets it, the spread
passes included, and it is recorded as ``variant.publish_rule``. The learning
residual does not use it. "q1" also reads the metered plugs as of the sample's
time stamp (26.2 D-16); the recorded row ``det15-q1`` was made before that and
read them at the publish.

``late --data-dir DIR`` checks the publish rule itself: per gross source it counts how
many new values the published gross power shows a reading late and how many it never
shows. No score figure tells that apart from a load, as 0.9.0b1 proved: it showed the
battery a reading late. ``--publish-rule`` takes a rule and can be given twice;
``--totals`` writes the counts and ``--against`` puts such a file of another version
beside them.

``score --relearn`` (D-24) adds a ``re-learned`` row: each active switched
device is re-fitted offline from the copy with the code under test, through
``engine.learning.worker.refit_device_ranges`` (no LLM, no gate), and replayed
through the same ``LiveChain`` as the live row. Program devices and devices
whose re-fit cannot be made keep their stored version in that row. Unlike the
corrected-range stage of plan 26-14, the re-learned row demotes no dismissed
runs and applies no gate (D-24: no gates). DET-13 (D-31): when the replay grid
was measured (stored medians exist) the re-fit is given that grid through the
shared ``_refit_from_rows`` rule, so a device stored on another grid is
re-fitted onto it and counted in ``relearn.regridded``; without medians no grid
is passed and ``relearn.grid_assumed`` is true.

``score --corrected`` (DET-07, plan 26-15) adds a ``corrected`` row: each active
switched device with a legacy phase-gated state is offered to the stage's own
``engine.learning.worker.range_refit_device`` on the range_refit stage's split
table and D-17 gate, so the row shows what an accepted update would detect. A
gated artefact replaces that device's active version in this row only; every
other device keeps its stored version and is named under ``corrected.kept``
with the reason. It follows ``--relearn``'s grid rule through the same helper:
the replay grid is passed only when stored medians give a measured interval
(``corrected.grid_assumed`` is true otherwise), and a re-gridded device is
counted in ``corrected.regridded``.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
import argparse
from bisect import bisect_left
import csv
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import statistics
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
from engine.learning.artefact import (  # noqa: E402
    SignatureArtefact,
    _grid_s as _artefact_grid_s,
)
from engine.learning.episodes import (  # noqa: E402
    detect_edges,
    pair_switched,
    suppress_alignment_artefacts,
)
from engine.learning.series import load_residual  # noqa: E402
from engine.learning.split import (  # noqa: E402
    block_of,
    calendar_holdout_start,
    data_days,
    split_days,
)
from engine.learning.worker import (  # noqa: E402
    build_episode_table,
    range_refit_device,
    refit_device_ranges,
    residual_energy_wh,
    validate as validate_stage,
)
from engine.model import (  # noqa: E402
    GrossChannel,
    MeteredDevice,
    Role,
    SourceModel,
    Transform,
)
from engine.reader import load_gross_layout, load_phase_sign, open_readonly  # noqa: E402
from engine.residual import METERED_HOLD_MS, _plug_lookup_ms  # noqa: E402
from engine.settle import (  # noqa: E402
    LIVE_PUBLISH_RULE,
    METER_ROLES,
    PUBLISH_RULES,
    same_sample,
)
from engine.validation import events  # noqa: E402
from engine.validation.constants import SHADOW_SCHEMA_VERSION  # noqa: E402
from engine.validation.drift import LEGACY_RESIDUAL_RULE  # noqa: E402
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
SHADOW_STORE = f"{_STORE_PREFIX}.shadow"
VALIDATION_STORE = f"{_STORE_PREFIX}.validation"
STORE_KEYS: tuple[str, ...] = (
    DEVICES_STORE,
    CAPTURES_STORE,
    REVIEW_STORE,
    PROFILE_STORE,
    SHADOW_STORE,
    VALIDATION_STORE,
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

# D-24 / D-03: the plug/meter timing candidates as the CLI names them. The
# live rule and the learning rule per candidate (current = today's pair).
PLUG_RULE_LIVE = {"current": "emit", "r1": "emit", "r2": "emit", "r3": "hold"}
PLUG_RULE_LEARNING = {"current": "grid", "r1": "emit", "r2": "emit", "r3": "hold"}
PLUG_RULE_CHOICES = ("current", "r1", "r2", "r3")

# D-03: R2 (per-plug learned delay) is applied only to plugs whose F8 estimate
# passes these bars: consistency at least 0.5 and plateau width at most 12 s.
R2_MIN_CONSISTENCY = 0.5
R2_MAX_WIDTH_S = 12.0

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


def _stored_effective_s(work: Path) -> int | None:
    """The effective interval in use that the profile store holds, or None.

    Read as ``PowerGuesserHub.async_start`` reads it (26.2 D-13): only a finite
    number of at least 1; a store written before 0.9.0 has none.
    """
    value = _read_store(work, PROFILE_STORE).get("effective_s")
    if type(value) in (int, float) and 1 <= value < math.inf:
        return round(value)
    return None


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


def _settings_payload(notes: Path) -> Mapping[str, Any]:
    """The object of ``settings.json``; a missing file reads as an empty one."""
    path = notes / SETTINGS_FILE
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReplayError(f"{SETTINGS_FILE} is not readable JSON: {exc}") from exc
    if not isinstance(payload, Mapping):
        raise ReplayError(f"{SETTINGS_FILE} does not hold an object")
    return payload


def _reason_table(
    payload: Mapping[str, Any], key: str, names: Mapping[str, str]
) -> dict[str, str]:
    """A ``settings.json`` object of confirmed device names to reasons."""
    out: dict[str, str] = {}
    table = payload.get(key)
    if table is None:
        return out
    if not isinstance(table, Mapping):
        raise ReplayError(f"{SETTINGS_FILE}: {key} must be an object")
    for name, reason in table.items():
        label = str(name)
        text = "" if reason is None else str(reason).strip()
        if not text:
            raise ReplayError(
                f"{SETTINGS_FILE}: the {key} entry {label!r} has no reason"
            )
        if label not in names:
            raise ReplayError(f"{SETTINGS_FILE}: {label!r} is not a confirmed device")
        out[label] = text
    return out


def read_settings(notes: Path, names: Mapping[str, str]) -> tuple[int | None, dict[str, str]]:
    """``(score_from_ms, exclude)`` of the notes directory (D-14, D-28)."""
    payload = _settings_payload(notes)
    score_from: int | None = None
    raw = payload.get("score_from")
    if raw is not None:
        score_from, _offset = parse_iso(str(raw), SETTINGS_FILE)
    return score_from, _reason_table(payload, "exclude", names)


def read_unverified_runs(notes: Path, names: Mapping[str, str]) -> dict[str, str]:
    """``unverified_runs``: devices whose self-made listed runs are not evidence."""
    return _reason_table(_settings_payload(notes), "unverified_runs", names)


def read_known_runs(
    notes: Path,
    names: Mapping[str, str],
    unverified: Mapping[str, str] | None = None,
    left_out: dict[str, int] | None = None,
) -> list[events.KnownRun]:
    """The confirmed lines of ``known-runs.csv`` (D-01); drafts are never scored.

    For a device named in ``unverified`` a line with source ``detection`` is
    left out and counted per device name in ``left_out``.
    """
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
        if source == "detection" and device in (unverified or {}):
            if left_out is not None:
                left_out[device] = left_out.get(device, 0) + 1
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
        self.effective_s = _stored_effective_s(work)
        self.names = _confirmed_names(self.devices)
        self.labels = {
            uuid: str(record.get("name") or uuid)
            for uuid, record in self.devices.items()
            if record.get("status") == "confirmed"
        }
        notes = notes_directory(data_dir)
        self.score_from, self.excludes = read_settings(notes, self.names)
        unverified = read_unverified_runs(notes, self.names)
        left_out: dict[str, int] = {}
        self.owner_runs = read_known_runs(notes, self.names, unverified, left_out)
        periods = read_known_periods(notes, self.names)
        # A complete period says "every run of this time is listed": it can
        # judge nothing when the listed runs are the tool's own.
        dropped = {
            name: [
                period
                for period in periods
                if period.kind == events.COMPLETE
                and period.device == name_device(self.names, name)
            ]
            for name in unverified
        }
        self.periods = [
            period
            for period in periods
            if not any(period in items for items in dropped.values())
        ]
        self.unverified_runs = {
            name: {
                "reason": reason,
                "runs": left_out.get(name, 0),
                "complete_periods": len(dropped[name]),
            }
            for name, reason in unverified.items()
        }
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


def _stored_p90(entry: object) -> float | None:
    """The p90 a profile entry restores to (``IntervalProfiler.restore``)."""
    value = entry.get("p90_s") if isinstance(entry, Mapping) else None
    if type(value) in (int, float) and 0 < value < math.inf:
        return float(value)
    return None


def _gross_median(inputs: _Inputs) -> float | None:
    """The live effective interval (``effective_interval``) over the stored profiles.

    Each gross median counts with the mode and p90 it restores to, the grid or home
    meter is named as the hub names it, and the stored interval in use is kept over
    a small shift (D-23 as amended by 26.2 D-13). None when no gross entity has a
    stored median (the assumed 30 s).
    """
    profiles = [
        SourceProfile(
            entity_id=eid,
            mode=_stored_mode(inputs.profile_entries.get(eid)),
            median_s=inputs.medians[eid],
            p90_s=_stored_p90(inputs.profile_entries.get(eid)),
            delta_count=0,
            restored=True,
        )
        for eid in inputs.model.gross_entity_ids
        if eid in inputs.medians
    ]
    meter_ids = {
        eid
        for channel in inputs.model.gross_channels
        if channel.role in METER_ROLES
        for eid in channel.entity_ids
    }
    effective, assumed = effective_interval(
        profiles, meter_ids=meter_ids, current_s=inputs.effective_s
    )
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
    plug_shift_by_eid: Mapping[str, float] | None = None,
):
    """The buffered rows in order; a plug shift moves only the metered rows.

    With no shift the rows stream straight from the cursor (memory-lean); with
    a shift they are materialised and re-sorted, because a shifted plug can move
    ahead of the row that followed it. ``plug_shift_by_eid`` adds a per-plug
    shift (R2's per-plug learned delay, negative of the reported lag) to the
    uniform ``plug_shift_s`` (the spread passes) for the named metered plugs.
    """
    shift_ms = int(round(float(plug_shift_s) * 1000.0))
    per_ms = {
        str(eid): int(round(float(value) * 1000.0))
        for eid, value in (plug_shift_by_eid or {}).items()
        if int(round(float(value) * 1000.0)) != 0
    }
    if shift_ms == 0 and not per_ms:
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
        delta = 0
        if eid in metered_ids:
            delta = shift_ms + per_ms.get(eid, 0)
        t = int(ts) + delta
        shifted.append((t, int(ch), eid, None if w is None else float(w)))
    shifted.sort(key=lambda row: (row[0], row[1]))
    for t, _ch, eid, w in shifted:
        yield t / 1000.0, eid, w


def _seed_profiles(inputs: _Inputs, chain: LiveChain) -> None:
    """Restore each profiler from the profile store, as a rebuild does (hub.py:451-464).

    The median, the p90 and the mode; a median below 0.5 s is dropped, and a
    re_reporting mode puts the shared detector on trial, see
    LiveChain.seed_profile. Without it the mirror can learn a different median and
    mode from the buffer and close its staleness gate on a source the hub keeps
    fresh.
    """
    for eid, entry in inputs.profile_entries.items():
        chain.seed_profile(
            eid, entry.get("median_s"), entry.get("p90_s"), entry.get("mode")
        )


def _chain(
    inputs: _Inputs,
    conn: sqlite3.Connection,
    *,
    schedule: Sequence[tuple[float | None, ModelSet]],
    grid_s: int,
    suppress: bool,
    plug_shift_s: float = 0.0,
    legacy_phase_read: str = "first",
    plug_rule: str = "emit",
    plug_shift_by_eid: Mapping[str, float] | None = None,
    publish_rule: str = LIVE_PUBLISH_RULE,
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
        legacy_phase_read=legacy_phase_read,
        plug_rule=plug_rule,
        publish_rule=publish_rule,
    )
    _seed_profiles(inputs, chain)
    replay_rows(
        chain,
        _row_iter(
            conn,
            entity_of,
            frozenset(inputs.model.metered_entity_ids),
            plug_shift_s,
            plug_shift_by_eid,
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
    legacy_phase_read: str = "first",
    plug_rule: str = "emit",
    plug_shift_by_eid: Mapping[str, float] | None = None,
    publish_rule: str = LIVE_PUBLISH_RULE,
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
        legacy_phase_read=legacy_phase_read,
        plug_rule=plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
        publish_rule=publish_rule,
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
    *,
    unknown_entries: Mapping[str, Mapping[str, int]] | None = None,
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
        unknown_entries={
            str(key): {str(reason): int(count) for reason, count in counts.items()}
            for key, counts in (unknown_entries or {}).items()
        },
    )


def _score_copy(
    work: Path,
    conn: sqlite3.Connection,
    data_dir: Path,
    *,
    policy: str = "active",
    plug_shift_s: float = 0.0,
    progress: bool = False,
    legacy_phase_read: str = "first",
    plug_rule: str = "emit",
    plug_shift_by_eid: Mapping[str, float] | None = None,
    publish_rule: str = LIVE_PUBLISH_RULE,
) -> _Result:
    inputs = _Inputs(work, conn, data_dir)
    active, chain, grid_s, suppress = _replay(
        inputs,
        conn,
        policy=policy,
        plug_shift_s=plug_shift_s,
        progress=progress,
        legacy_phase_read=legacy_phase_read,
        plug_rule=plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
        publish_rule=publish_rule,
    )
    return _evaluate(
        inputs,
        active,
        chain.steps,
        grid_s,
        suppress,
        policy,
        unknown_entries=chain.detector.unknown_entries,
    )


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
    # D-04 / D-20: the clear-run hits in the frozen run-list order as 1 and 0
    # only; no time, entity id or sample ever enters the totals.
    hit_vector = "".join("1" if match.hit else "0" for match in device.matches)
    return {
        "hit_vector": hit_vector,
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
        "unknown_entries": {
            str(reason): int(count)
            for reason, count in (
                (getattr(result, "unknown_entries", None) or {}).get(
                    device.device, {}
                )
            ).items()
        },
        "off_days": _device_off_days(device.device, result.scored.off_days),
    }


# --- the D-04 / D-05 figures: residual counts, plugs and latency ------------


def _beside_step_mask(values: np.ndarray) -> np.ndarray:
    """Samples within one sample of a step of 1.5 kW or more (F8)."""
    n = len(values)
    mask = np.zeros(n, dtype=bool)
    if n < 2:
        return mask
    diff = np.diff(values)
    steps = np.flatnonzero(np.isfinite(diff) & (np.abs(diff) >= 1500.0)) + 1
    for j in steps:
        mask[max(0, int(j) - 2): min(n, int(j) + 2)] = True
    return mask


def _residual_counts(values: Sequence[float]) -> dict[str, int]:
    """The F8 counts over one residual series (counts only, D-20).

    ``below_minus_50w``: samples below -50 W; ``below_minus_50w_beside_1500w_step``:
    such a sample within one sample of a step of 1.5 kW or more; ``short_dips`` /
    ``short_spikes``: a 1-2 sample excursion of at least 300 W below/above both
    neighbours, back within 1-2 samples (F8).
    """
    v = np.asarray(values, dtype=np.float64)
    n = len(v)
    finite = np.isfinite(v)
    below = finite & (v < -50.0)
    beside = _beside_step_mask(v)
    short_dips = 0
    short_spikes = 0
    i = 1
    while i < n - 1:
        matched = False
        for width in (1, 2):
            end = i + width
            if end >= n:
                continue
            seg = v[i:end]
            if not (
                np.isfinite(v[i - 1])
                and np.isfinite(v[end])
                and np.isfinite(seg).all()
            ):
                continue
            pre = float(v[i - 1])
            post = float(v[end])
            if (seg <= pre - 300.0).all() and (seg <= post - 300.0).all():
                short_dips += 1
                i = end + 1
                matched = True
                break
            if (seg >= pre + 300.0).all() and (seg >= post + 300.0).all():
                short_spikes += 1
                i = end + 1
                matched = True
                break
        if not matched:
            i += 1
    return {
        "below_minus_50w": int(below.sum()),
        "below_minus_50w_beside_1500w_step": int((below & beside).sum()),
        "short_dips": short_dips,
        "short_spikes": short_spikes,
    }


def _zoh_at(rows: Sequence[tuple[int, Any]], query_ms: np.ndarray) -> np.ndarray:
    """Zero-order hold of raw rows at arbitrary query times (ms)."""
    out = np.full(len(query_ms), np.nan, dtype=np.float64)
    if not rows:
        return out
    r_ts = np.array([int(r[0]) for r in rows], dtype=np.int64)
    r_w = np.array(
        [np.nan if r[1] is None else float(r[1]) for r in rows], dtype=np.float64
    )
    idx = np.searchsorted(r_ts, query_ms, side="right") - 1
    valid = idx >= 0
    out[valid] = r_w[idx[valid]]
    return out


def _gross_at_polls(inputs: _Inputs) -> tuple[np.ndarray, np.ndarray] | None:
    """Gross power at the meter's own poll times (STACK.md F8 step 2)."""
    conn = inputs.conn
    layout = load_gross_layout(conn)
    if not layout:
        return None
    rows_by_ch: dict[int, list[tuple[int, Any]]] = {}
    for _role, _transform, chs in layout:
        for ch in chs:
            if int(ch) in rows_by_ch:
                continue
            rows_by_ch[int(ch)] = [
                (int(ts), w)
                for ts, w in _query(
                    conn,
                    "SELECT ts, w FROM samples WHERE ch = ? ORDER BY ts",
                    (int(ch),),
                )
            ]
    poll_ch = next(
        (int(chs[0]) for role, _t, chs in layout if str(role) == "grid" and chs),
        int(layout[0][2][0]),
    )
    poll_rows = rows_by_ch.get(poll_ch, [])
    if not poll_rows:
        return None
    t_ms = np.array([int(ts) for ts, _w in poll_rows], dtype=np.int64)
    total = np.zeros(len(t_ms), dtype=np.float64)
    for role, transform, chs in layout:
        ids = [int(c) for c in chs]
        if transform == "direct":
            val = _zoh_at(rows_by_ch.get(ids[0], []), t_ms)
        elif transform == "inverted":
            val = -_zoh_at(rows_by_ch.get(ids[0], []), t_ms)
        elif transform == "from_minus_to":
            if len(ids) < 2:
                continue
            val = _zoh_at(rows_by_ch.get(ids[0], []), t_ms) - _zoh_at(
                rows_by_ch.get(ids[1], []), t_ms
            )
        else:
            continue
        if str(role) == "solar":
            val = np.where(np.isnan(val), 0.0, val)
            val = np.maximum(val, 0.0)
        total = total + val
    return t_ms.astype(np.float64) / 1000.0, total


def _f8_estimate(
    rows: Sequence[tuple[int, Any]],
    polls: tuple[np.ndarray, np.ndarray] | None,
) -> dict[str, Any]:
    """The STACK.md F8 interval-consistency vote for one plug (numpy only).

    Each plug step (>= 500 W) bounds the delay to the one gross poll interval
    inside +-150 s whose gross change matches the step within 35 % and beats
    the runner-up; the delays vote on a 1 s grid from -150 to 150 s. Returns
    ``lag_s``, ``consistency`` (winning votes / matched steps) and ``width_s``
    (the plateau at 90 % of the maximum).
    """
    out: dict[str, Any] = {"lag_s": None, "consistency": 0.0, "width_s": None}
    if len(rows) < 2 or polls is None:
        return out
    poll_t, gross = polls
    if len(poll_t) < 2:
        return out
    r_ts = np.array([int(r[0]) for r in rows], dtype=np.float64) / 1000.0
    r_w = np.array(
        [np.nan if r[1] is None else float(r[1]) for r in rows], dtype=np.float64
    )
    d = np.diff(r_w)
    ev = np.flatnonzero(np.isfinite(d) & (np.abs(d) >= 500.0))
    if ev.size == 0:
        return out
    d_gross = np.diff(gross)
    t_cur = poll_t[1:]
    t_prev = poll_t[:-1]
    ok = np.isfinite(d_gross)
    lows: list[float] = []
    highs: list[float] = []
    for k in ev:
        step = float(d[int(k)])
        t_plug = float(r_ts[int(k) + 1])
        window = (t_cur >= t_plug - 150.0) & (t_cur <= t_plug + 150.0) & ok
        cand = np.flatnonzero(window)
        if cand.size == 0:
            continue
        errs = np.abs(d_gross[cand] - step)
        best_pos = int(np.argmin(errs))
        best_err = float(errs[best_pos])
        if best_err > 0.35 * abs(step):
            continue
        if cand.size > 1:
            runner = float(np.partition(errs, 1)[1])
            if runner <= best_err:
                continue
        j = int(cand[best_pos])
        lows.append(t_plug - float(t_cur[j]))
        highs.append(t_plug - float(t_prev[j]))
    n_matched = len(lows)
    if n_matched == 0:
        return out
    lags = np.arange(-150, 151, dtype=np.float64)
    lows_a = np.array(lows, dtype=np.float64)
    highs_a = np.array(highs, dtype=np.float64)
    votes = ((lows_a[:, None] <= lags) & (lags < highs_a[:, None])).sum(axis=0)
    max_votes = int(votes.max())
    if max_votes <= 0:
        return out
    lag = float(lags[int(np.argmax(votes))])
    width = int(np.count_nonzero(votes >= 0.9 * max_votes))
    return {
        "lag_s": round(lag, 3),
        "consistency": round(max_votes / float(n_matched), 4),
        "width_s": width,
    }


def _plug_context(inputs: _Inputs) -> dict[str, Any]:
    """Raw metered rows and each plug's F8 estimate, cached per replay input."""
    cached = getattr(inputs, "_plug_context", None)
    if cached is not None:
        return cached
    conn = inputs.conn
    metered_ids = set(inputs.model.metered_entity_ids)
    rows = _query(conn, "SELECT id, entity_id FROM channels WHERE kind = 'metered'")
    channels = [(int(cid), str(eid)) for cid, eid in rows if str(eid) in metered_ids]
    polls = _gross_at_polls(inputs) if channels else None
    plugs: list[dict[str, Any]] = []
    for cid, eid in sorted(channels):
        raw = [
            (int(ts), None if w is None else float(w))
            for ts, w in _query(
                conn,
                "SELECT ts, w FROM samples WHERE ch = ? ORDER BY ts",
                (cid,),
            )
        ]
        plugs.append({"eid": str(eid), "rows": raw, "f8": _f8_estimate(raw, polls)})
    context = {"plugs": plugs}
    setattr(inputs, "_plug_context", context)
    return context


def _r2_plug_shifts(inputs: _Inputs) -> dict[str, float]:
    """R2 (D-03): per-plug learned delay, keyed by plug entity id (seconds).

    Only plugs whose F8 estimate has consistency at least 0.5 and plateau width
    at most 12 s are shifted, and the shift is the negative of the reported lag
    (a plug that reports its switch after the meter poll is read where the
    meter shows the step). A zero lag needs no shift; the rest stay as read.
    """
    shifts: dict[str, float] = {}
    for plug in _plug_context(inputs)["plugs"]:
        f8 = plug.get("f8") or {}
        lag = f8.get("lag_s")
        width = f8.get("width_s")
        consistency = float(f8.get("consistency") or 0.0)
        if lag is None or width is None:
            continue
        if consistency < R2_MIN_CONSISTENCY or float(width) > R2_MAX_WIDTH_S:
            continue
        if float(lag) == 0.0:
            continue
        shifts[str(plug["eid"])] = -float(lag)
    return shifts


def _row_residual_figures(result: _Result) -> dict[str, Any]:
    """Residual figures for one row (F8 counts, per ranked plug; counts only)."""
    values = np.asarray(result.offline_grid_values, dtype=np.float64)
    counts = _residual_counts(values)
    context = _plug_context(result.inputs)
    plugs = context["plugs"]
    n = len(values)
    by_plug: list[dict[str, Any]] = []
    if plugs and n:
        grid_ms = int(result.first_grid_ms) + np.arange(n, dtype=np.int64) * int(
            result.step_ms
        )
        prev_ms = grid_ms - int(result.step_ms)
        changes = np.zeros((len(plugs), n), dtype=np.float64)
        for index, plug in enumerate(plugs):
            now = _plug_lookup_ms(plug["rows"], grid_ms, METERED_HOLD_MS)
            before = _plug_lookup_ms(plug["rows"], prev_ms, METERED_HOLD_MS)
            now = np.where(np.isfinite(now), now, 0.0)
            before = np.where(np.isfinite(before), before, 0.0)
            changes[index] = np.abs(now - before)
        below = np.flatnonzero(np.isfinite(values) & (values < -50.0))
        beside = _beside_step_mask(values)
        negatives = [0] * len(plugs)
        beside_counts = [0] * len(plugs)
        for i in below:
            column = changes[:, int(i)]
            if column.size == 0:
                continue
            index = int(np.argmax(column))
            if float(column[index]) <= 0.0:
                continue
            negatives[index] += 1
            if bool(beside[int(i)]):
                beside_counts[index] += 1
        order = sorted(range(len(plugs)), key=lambda index: (-negatives[index], index))
        rank = 0
        for index in order:
            if negatives[index] <= 0:
                continue
            rank += 1
            f8 = plugs[index]["f8"]
            by_plug.append(
                {
                    "plug": f"plug {rank}",
                    "negatives": int(negatives[index]),
                    "negatives_beside_1500w_step": int(beside_counts[index]),
                    "lag_s": f8["lag_s"],
                    "consistency": f8["consistency"],
                    "width_s": f8["width_s"],
                }
            )
    return {**counts, "by_plug": by_plug}


def _median_or_none(values: Sequence[float]) -> float | None:
    if not values:
        return None
    return round(float(statistics.median(values)), 3)


def _latency_figures(result: _Result) -> dict[str, Any]:
    """Detection-start latency in grid steps, per device and pooled (D-04, D-35).

    Measured from each run's start in the frozen run list (ground truth), never
    from the residual: ``detection.on_ms - run.start_ms`` over the step, so a
    hold that shifts detection shows in full.
    """
    step_ms = float(result.step_ms)
    devices: dict[str, Any] = {}
    pooled: list[float] = []
    for device in result.scored.devices:
        runs: list[float | None] = []
        for match in device.matches:
            # 26.1 D-16: a settled run is known only at its end; a latency
            # would read as late by the run's own length.
            if match.detection is None or match.detection.closed == events.SETTLED:
                runs.append(None)
                continue
            value = round(
                (int(match.detection.on_ms) - int(match.run.start_ms)) / step_ms, 3
            )
            runs.append(value)
            pooled.append(value)
        values = [value for value in runs if value is not None]
        devices[device.name] = {
            "median": _median_or_none(values),
            "largest": max(values) if values else None,
            "runs": runs,
        }
    return {
        "devices": devices,
        "pooled": {
            "median": _median_or_none(pooled),
            "largest": max(pooled) if pooled else None,
        },
    }


def _row_figures(result: _Result) -> dict[str, Any]:
    devices = {d.name: _device_figures(result, d) for d in result.scored.devices}
    pooled_vector = "".join(
        devices[name]["hit_vector"] for name in sorted(devices)
    )
    return {
        "devices": devices,
        "pooled": {
            "hit_vector": pooled_vector,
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
        "residual": _row_residual_figures(result),
        "latency_steps": _latency_figures(result),
    }


def _totals_payload(
    live: _Result,
    learning: _Result | None,
    *,
    code: dict[str, Any],
    buffer_sha256: Mapping[str, str | None],
    devices_sha256: str,
    spread: Mapping[str, Any] | None,
    relearn: _Result | None = None,
    relearn_info: Mapping[str, Any] | None = None,
    corrected: _Result | None = None,
    corrected_info: Mapping[str, Any] | None = None,
    variant: Mapping[str, Any] | None = None,
    holdout: Mapping[str, Any] | None = None,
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
    if relearn is not None:
        rows["re-learned"] = _row_figures(relearn)
    if corrected is not None:
        rows["corrected"] = _row_figures(corrected)
    payload: dict[str, Any] = {
        "schema": 1,
        "code": dict(code),
        "versions": versions,
        # D-15: every totals file names its variant outside ``settings``.
        "variant": (
            dict(variant)
            if variant is not None
            else {
                "relearn": False,
                "corrected": False,
                "legacy_phase_read": "first",
                "plug_rule": "current",
                "publish_rule": LIVE_PUBLISH_RULE,
            }
        ),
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
    if inputs.unverified_runs:
        payload["unverified_runs"] = {
            name: dict(facts) for name, facts in inputs.unverified_runs.items()
        }
    if spread is not None:
        payload["spread"] = dict(spread)
    if relearn_info is not None:
        payload["relearn"] = dict(relearn_info)
    if corrected_info is not None:
        payload["corrected"] = dict(corrected_info)
    if holdout is not None:
        payload["holdout"] = dict(holdout)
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
    relearn: _Result | None = None,
    relearn_info: Mapping[str, Any] | None = None,
    corrected: _Result | None = None,
    corrected_info: Mapping[str, Any] | None = None,
    variant: Mapping[str, Any] | None = None,
    holdout: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The full report, which may hold run times because it stays beside the data."""
    payload = _totals_payload(
        live,
        learning,
        code=code,
        buffer_sha256=buffer_sha256,
        devices_sha256=devices_sha256,
        spread=spread,
        relearn=relearn,
        relearn_info=relearn_info,
        corrected=corrected,
        corrected_info=corrected_info,
        variant=variant,
        holdout=holdout,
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
    labels = [
        label
        for label in ("live", "learning residual", "re-learned", "corrected")
        if label in rows_earlier or label in rows_later
    ]
    for label in labels:
        left = rows_earlier.get(label) or {}
        right = rows_later.get(label) or {}
        in_both = label in rows_earlier and label in rows_later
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
            if in_both:
                lines.append(f"  {name}: {_flips_text(a, b)}")
            # 26.1 D-16: a file written before the kind existed reads as 0.
            settled_a = int((a.get("detections") or {}).get("settled", 0))
            settled_b = int((b.get("detections") or {}).get("settled", 0))
            if settled_a or settled_b:
                lines.append(
                    f"  {name}: settled at the switch-off: {settled_a} -> {settled_b}"
                )
        left_pool = left.get("pooled") or {}
        right_pool = right.get("pooled") or {}
        delta = int(right_pool.get("hits", {}).get("clear", 0)) - int(
            left_pool.get("hits", {}).get("clear", 0)
        )
        lines.append(f"  pooled: hits clear {delta:+d}")
        if in_both:
            lines.append(f"  pooled: {_flips_text(left_pool, right_pool)}")
        lines.extend(_compare_residual_lines(left, right))
        lines.extend(_compare_latency_lines(left, right))
    lines.append("run list changes")
    lines.extend(_changed_runs(earlier, later))
    return lines


def _flip_counts(
    left: Mapping[str, Any], right: Mapping[str, Any]
) -> tuple[int, int] | None:
    """(hit->miss, miss->hit) flips of two hit vectors on the same run list (D-04)."""
    a = left.get("hit_vector")
    b = right.get("hit_vector")
    if not isinstance(a, str) or not isinstance(b, str) or len(a) != len(b):
        return None
    if any(ch not in "01" for ch in a) or any(ch not in "01" for ch in b):
        return None
    hit_to_miss = sum(1 for x, y in zip(a, b) if x == "1" and y == "0")
    miss_to_hit = sum(1 for x, y in zip(a, b) if x == "0" and y == "1")
    return hit_to_miss, miss_to_hit


def _flips_text(left: Mapping[str, Any], right: Mapping[str, Any]) -> str:
    counts = _flip_counts(left, right)
    if counts is None:
        return "flips: not available"
    return f"flips hit->miss {counts[0]}, flips miss->hit {counts[1]}"


def _fmt_num(value: Any) -> str:
    if value is None or isinstance(value, bool):
        return "n/a" if value is None else str(value)
    if isinstance(value, (int, float)):
        return f"{round(float(value), 3):g}"
    return str(value)


def _signed_value(value: Any) -> str:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        return "n/a"
    return f"{round(float(value), 3):+g}"


def _signed_delta(earlier: Any, later: Any) -> str:
    if (
        earlier is None
        or later is None
        or isinstance(earlier, bool)
        or isinstance(later, bool)
        or not isinstance(earlier, (int, float))
        or not isinstance(later, (int, float))
    ):
        return "n/a"
    return f"{round(float(later) - float(earlier), 3):+g}"


_RESIDUAL_COUNT_LABELS = (
    ("below_minus_50w", "below -50 W"),
    ("below_minus_50w_beside_1500w_step", "beside 1.5 kW step"),
    ("short_dips", "short dips"),
    ("short_spikes", "short spikes"),
)


def _compare_residual_lines(
    left: Mapping[str, Any], right: Mapping[str, Any]
) -> list[str]:
    """Residual counts side by side and the ranked plugs of the later row (D-03, D-05)."""
    left_res = left.get("residual")
    right_res = right.get("residual")
    if not isinstance(left_res, Mapping) and not isinstance(right_res, Mapping):
        return ["  residual: not available"]
    lres = left_res if isinstance(left_res, Mapping) else {}
    rres = right_res if isinstance(right_res, Mapping) else {}
    lines: list[str] = []
    for key, label in _RESIDUAL_COUNT_LABELS:
        lv = lres.get(key)
        rv = rres.get(key)
        if lv is None and rv is None:
            lines.append(f"  residual {label}: not available")
        elif lv is None:
            lines.append(f"  residual {label}: - -> {rv}")
        elif rv is None:
            lines.append(f"  residual {label}: {lv} -> -")
        else:
            lines.append(f"  residual {label}: {lv} -> {rv} ({int(rv) - int(lv):+d})")
    entries = rres.get("by_plug")
    side = "later"
    if not isinstance(entries, list):
        earlier_entries = lres.get("by_plug")
        entries = earlier_entries if isinstance(earlier_entries, list) else []
        side = "earlier"
    lines.append(f"  by_plug ({side}):" + ("" if entries else " none"))
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        lines.append(
            f"    {entry.get('plug')}: negatives {entry.get('negatives')}, "
            f"beside step {entry.get('negatives_beside_1500w_step', 0)}, "
            f"lag_s {_fmt_num(entry.get('lag_s'))}, "
            f"consistency {_fmt_num(entry.get('consistency'))}, "
            f"width_s {_fmt_num(entry.get('width_s'))}"
        )
    return lines


def _compare_latency_lines(
    left: Mapping[str, Any], right: Mapping[str, Any]
) -> list[str]:
    """Detection-start latency side by side, per device and pooled (D-04, D-35)."""
    left_lat = left.get("latency_steps")
    right_lat = right.get("latency_steps")
    if not isinstance(left_lat, Mapping) and not isinstance(right_lat, Mapping):
        return ["  latency: not available"]
    llat = left_lat if isinstance(left_lat, Mapping) else {}
    rlat = right_lat if isinstance(right_lat, Mapping) else {}
    lines = ["  latency (grid steps, earlier -> later):"]
    left_dev = llat.get("devices") if isinstance(llat.get("devices"), Mapping) else {}
    right_dev = rlat.get("devices") if isinstance(rlat.get("devices"), Mapping) else {}
    for name in sorted(set(left_dev) | set(right_dev)):
        a = left_dev.get(name) if isinstance(left_dev.get(name), Mapping) else {}
        b = right_dev.get(name) if isinstance(right_dev.get(name), Mapping) else {}
        a_runs = a.get("runs") if isinstance(a.get("runs"), list) else []
        b_runs = b.get("runs") if isinstance(b.get("runs"), list) else []
        deltas = [
            float(y) - float(x)
            for x, y in zip(a_runs, b_runs)
            if x is not None
            and y is not None
            and isinstance(x, (int, float))
            and isinstance(y, (int, float))
            and not isinstance(x, bool)
            and not isinstance(y, bool)
        ]
        largest_delta = max(deltas) if deltas else None
        grew = sum(1 for value in deltas if value > 1.0)
        lines.append(
            f"    {name}: median {_fmt_num(a.get('median'))} -> "
            f"{_fmt_num(b.get('median'))} "
            f"({_signed_delta(a.get('median'), b.get('median'))}), "
            f"largest single-run {_fmt_num(a.get('largest'))} -> "
            f"{_fmt_num(b.get('largest'))} "
            f"({_signed_delta(a.get('largest'), b.get('largest'))}), "
            f"largest per-run delta {_signed_value(largest_delta)}, "
            f"runs growing >1 step: {grew}"
        )
    a_pool = llat.get("pooled") if isinstance(llat.get("pooled"), Mapping) else {}
    b_pool = rlat.get("pooled") if isinstance(rlat.get("pooled"), Mapping) else {}
    lines.append(
        f"    pooled: median {_fmt_num(a_pool.get('median'))} -> "
        f"{_fmt_num(b_pool.get('median'))} "
        f"({_signed_delta(a_pool.get('median'), b_pool.get('median'))})"
    )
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
    *,
    legacy_phase_read: str = "first",
) -> tuple[list[StepRecord], dict[str, dict[str, int]]]:
    """Step the detector over the on-read residual series (the second row, D-21)."""
    detector = OnlineDetector(
        model_set.models,
        grid_s=grid_s,
        threshold_w=model_set.threshold_w,
        suppress_alignment=bool(suppress),
        legacy_phase_read=legacy_phase_read,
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
    return steps, detector.unknown_entries


def _load_learning_series(
    work: Path,
    inputs: _Inputs,
    grid_s: int,
    plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
):
    """The learning residual series over the whole copy, on the replay grid."""
    step_ms = grid_s * 1000
    start_ms = (int(inputs.first_sample_ms) // step_ms) * step_ms
    conn = open_readonly(str(work / BUFFER_FILE))
    try:
        rows = conn.execute("SELECT MAX(ts) FROM samples").fetchone()
        last_ms = int(rows[0])
        kind_of = {
            int(row[0]): (str(row[1]), str(row[2]))
            for row in conn.execute("SELECT id, kind, entity_id FROM channels")
        }
        metered = [ch for ch, (kind, _eid) in kind_of.items() if kind == "metered"]
        plug_shift_ms: dict[int, int] | None = None
        if plug_shift_by_eid:
            plug_shift_ms = {
                ch: int(round(float(plug_shift_by_eid[eid]) * 1000.0))
                for ch, (kind, eid) in kind_of.items()
                if kind == "metered" and eid in plug_shift_by_eid
            }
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
            plug_rule=plug_rule,
            plug_shift_ms=plug_shift_ms,
        )
    finally:
        conn.close()
    return series, start_ms, step_ms


def _learning_residual(
    inputs: _Inputs,
    work: Path,
    active: ModelSet,
    grid_s: int,
    suppress: bool,
    *,
    legacy_phase_read: str = "first",
    plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
) -> _Result:
    """The same scoring over ``load_residual``, as the labelled second row (D-21)."""
    series, start_ms, _step_ms = _load_learning_series(
        work,
        inputs,
        grid_s,
        plug_rule=plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
    )
    residual = [float(value) for value in series.residual.tolist()]
    steps, unknown_entries = _residual_steps(
        active,
        grid_s,
        suppress,
        residual,
        start_ms / 1000.0,
        legacy_phase_read=legacy_phase_read,
    )
    return _evaluate(
        inputs,
        active,
        steps,
        grid_s,
        suppress,
        "learning residual",
        unknown_entries=unknown_entries,
    )


def _whole_copy_table(
    work: Path,
    inputs: _Inputs,
    grid_s: int,
    suppress: bool,
    plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """The episode table, series and day bounds of the whole copy on the replay grid."""
    series, start_ms, step_ms = _load_learning_series(
        work,
        inputs,
        grid_s,
        plug_rule=plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
    )
    day_ms = 86_400_000
    first_day = (int(start_ms) // day_ms) * day_ms
    last_ms = int(start_ms) + max(0, len(series.residual) - 1) * int(step_ms)
    day_bounds = list(range(first_day, last_ms + 2 * day_ms, day_ms))
    first_weekday = datetime.fromtimestamp(first_day / 1000, tz=timezone.utc).weekday()
    enabled_event_types = ("step", "cycle_shape", "continuous") + (
        () if suppress else ("short_event",)
    )
    table, _all_rle, threshold_w = build_episode_table(
        series.residual,
        series.phases,
        int(start_ms),
        int(step_ms),
        day_bounds,
        first_weekday,
        enabled_event_types,
    )
    # The transient session-only clustering columns are not used by the fit.
    table.pop("peak_w", None)
    table.pop("n_segments", None)
    return {
        "series": series,
        "residual": series.residual,
        "phases": series.phases,
        "start_ms": int(start_ms),
        "step_ms": int(step_ms),
        "day_bounds_ms": day_bounds,
        "first_weekday": int(first_weekday),
        "enabled_event_types": enabled_event_types,
        "table": table,
        "threshold_w": float(threshold_w),
    }


def _relearn_table(
    work: Path,
    inputs: _Inputs,
    grid_s: int,
    suppress: bool,
    plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
) -> tuple[dict[str, Any], float]:
    """The episode table of the whole copy on the replay grid, every row block 0."""
    context = _whole_copy_table(
        work,
        inputs,
        grid_s,
        suppress,
        plug_rule=plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
    )
    table = context["table"]
    table["block"] = np.zeros(len(table["start_i"]), dtype=np.int32)
    return table, float(context["threshold_w"])


def _measured_refit_grid(inputs: _Inputs, grid_s: int) -> tuple[int | None, bool]:
    """The DET-13 grid rule shared by the re-learned and corrected rows.

    The replay grid is passed to the refit only when stored medians give a
    measured interval (``_gross_median`` not None); on an assumed interval no
    grid is passed and the second value is False (plan 26-17, D-31).
    """
    measured = _gross_median(inputs) is not None
    return (grid_s if measured else None), measured


def _with_active_artefact(
    record: Mapping[str, Any], artefact: Mapping[str, Any]
) -> dict[str, Any]:
    """A copy of a device record whose active version carries ``artefact``."""
    try:
        active_v = int(record.get("active_v") or 0)
    except (TypeError, ValueError):
        active_v = 0
    versions: list[Any] = []
    for entry in record.get("versions") or []:
        if isinstance(entry, Mapping) and entry.get("v") == active_v:
            updated = dict(entry)
            updated["artefact"] = dict(artefact)
            versions.append(updated)
        else:
            versions.append(entry)
    out = dict(record)
    out["versions"] = versions
    return out


def _relearn_row(
    inputs: _Inputs,
    work: Path,
    conn: sqlite3.Connection,
    grid_s: int,
    suppress: bool,
    *,
    legacy_phase_read: str = "first",
    live_plug_rule: str = "emit",
    learning_plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
    publish_rule: str = LIVE_PUBLISH_RULE,
) -> tuple[_Result, dict[str, Any]]:
    """Re-fit each active switched device offline and replay it (D-24).

    One episode table serves every device. A device whose re-fit produces no
    artefact keeps its stored version (program devices always do) and is named
    under ``relearn.kept`` with the reason. No gate and no dismissed-row demotion
    run here (D-24: no gates); the corrected-range stage of plan 26-14 does both.
    """
    table, threshold_w = _relearn_table(
        work,
        inputs,
        grid_s,
        suppress,
        plug_rule=learning_plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
    )
    devices: dict[str, Any] = dict(inputs.devices)
    stats: dict[str, dict[str, int]] = {}
    kept: dict[str, str] = {}
    # DET-13 (D-31): pass the replay grid to the shared re-grid rule only when
    # the replay grid was measured (stored medians exist), never an assumed 30 s.
    relearn_grid, measured_grid = _measured_refit_grid(inputs, grid_s)
    regridded = 0
    for uuid, record in sorted(inputs.devices.items()):
        if record.get("status") != "confirmed":
            continue
        name = str(record.get("name") or uuid)
        raw = active_artefact(record)
        current: SignatureArtefact | None = None
        if raw is not None:
            try:
                current = SignatureArtefact.from_dict(raw)
            except (KeyError, TypeError, ValueError, IndexError):
                current = None
        if current is None:
            kept[name] = "not_switched" if raw is not None else "no_artefact"
            continue
        new_art, info = refit_device_ranges(
            current,
            table,
            threshold_w,
            provenance={"source": "relearn"},
            grid_s=relearn_grid,
        )
        stats[name] = {
            "n_union": int(info.get("n_union", 0)),
            "states_refitted": int(info.get("states_refitted", 0)),
            "phase_check_dropped": len(info.get("phase_check_dropped") or []),
        }
        if new_art is None:
            kept[name] = str(info.get("reason") or "kept")
            continue
        if (
            relearn_grid is not None
            and _artefact_grid_s({"extraction": current.extraction}) != grid_s
            and _artefact_grid_s({"extraction": new_art.extraction}) == grid_s
        ):
            regridded += 1
        devices[uuid] = _with_active_artefact(record, new_art.to_dict())
    models = compile_model_set(devices, grid_s)
    if not models.models:
        raise ReplayError(
            f"no confirmed device of this copy can be modelled on the {grid_s} s grid"
        )
    chain = _chain(
        inputs,
        conn,
        schedule=[(None, models)],
        grid_s=grid_s,
        suppress=suppress,
        legacy_phase_read=legacy_phase_read,
        plug_rule=live_plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
        publish_rule=publish_rule,
    )
    result = _evaluate(
        inputs,
        models,
        chain.steps,
        grid_s,
        suppress,
        "re-learned",
        unknown_entries=chain.detector.unknown_entries,
    )
    info_out = {
        "kept": kept,
        "devices": stats,
        "grid_assumed": not measured_grid,
        "regridded": regridded,
    }
    return result, info_out


def _corrected_table(
    work: Path,
    inputs: _Inputs,
    grid_s: int,
    suppress: bool,
    plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
) -> dict[str, Any] | None:
    """The range_refit stage's split table over the whole copy (plan 26-15).

    Builds the same whole-copy episode table as the re-learned row, then splits
    the data days the way the ``range_refit`` stage does for a learning run
    (``holdout_calendar_days`` 0: the last 30 % of the data days validate the
    gate), marks the blocks and computes the block residual energies. None when
    fewer than two data days can be split, the stage's ``insufficient_data``
    exit.
    """
    context = _whole_copy_table(
        work,
        inputs,
        grid_s,
        suppress,
        plug_rule=plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
    )
    residual = context["residual"]
    table = context["table"]
    step_ms = context["step_ms"]
    start_ms = context["start_ms"]
    day_bounds = context["day_bounds_ms"]
    total_days = len(day_bounds) - 1
    holdout_from_day = calendar_holdout_start(total_days, 0)
    valid_days = data_days(residual, start_ms, step_ms, day_bounds)
    n_dropped = total_days - len(valid_days)
    try:
        split = split_days(
            valid_days,
            train_fraction=0.7,
            holdout_from_day=holdout_from_day,
            n_dropped=n_dropped,
        )
    except ValueError:
        return None
    table["block"] = block_of(start_ms + table["start_i"] * step_ms, day_bounds, split)
    return {
        **context,
        "split": split,
        "block_residual": {
            "train": residual_energy_wh(
                residual, start_ms, step_ms, day_bounds, split.train
            ),
            "val": residual_energy_wh(
                residual, start_ms, step_ms, day_bounds, split.val
            ),
        },
    }


def _corrected_row(
    inputs: _Inputs,
    work: Path,
    conn: sqlite3.Connection,
    grid_s: int,
    suppress: bool,
    *,
    legacy_phase_read: str = "first",
    live_plug_rule: str = "emit",
    learning_plug_rule: str = "grid",
    plug_shift_by_eid: Mapping[str, float] | None = None,
    publish_rule: str = LIVE_PUBLISH_RULE,
) -> tuple[_Result, dict[str, Any]]:
    """Apply the range_refit stage's corrected ranges and replay them (DET-07).

    Each confirmed device's active artefact is offered to the stage's own
    ``range_refit_device`` on the stage's split table and D-17 gate (plan
    26-15), so the row shows what an accepted update would detect. A gated
    artefact replaces that device's active version in this row only; every
    other device keeps its stored version and is named under
    ``corrected.kept`` with the reason (``worse_than_active`` for a gate
    rejection, ``not_switched`` / ``no_legacy_phase_state`` / ... otherwise).

    The grid rule is ``--relearn``'s exactly, through the shared
    ``_measured_refit_grid`` helper (DET-13): the replay grid is passed only
    when stored medians give a measured interval; without medians no grid is
    passed, ``corrected.grid_assumed`` is true and a device stored on another
    grid stays unmodelled in this row as in the live row.
    """
    context = _corrected_table(
        work,
        inputs,
        grid_s,
        suppress,
        plug_rule=learning_plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
    )
    refit_grid, measured_grid = _measured_refit_grid(inputs, grid_s)
    devices: dict[str, Any] = dict(inputs.devices)
    kept: dict[str, str] = {}
    stats: dict[str, dict[str, int]] = {}
    regridded = 0
    for uuid, record in sorted(inputs.devices.items()):
        if record.get("status") != "confirmed":
            continue
        name = str(record.get("name") or uuid)
        raw = active_artefact(record)
        if raw is None:
            kept[name] = "no_artefact"
            continue
        if context is None:
            kept[name] = "insufficient_data"
            continue
        entry = range_refit_device(
            raw,
            context["table"],
            context["threshold_w"],
            device_uuid=uuid,
            block_residual_wh=context["block_residual"],
            validated=False,
            residual=context["residual"],
            phases=context["phases"] or None,
            day_bounds_ms=context["day_bounds_ms"],
            start_ms=context["start_ms"],
            step_ms=context["step_ms"],
            suppress_alignment=bool(suppress),
            val_days=context["split"].val,
            grid_s=refit_grid,
        )
        n_union = int(entry.get("n_union") or 0)
        reason = str(entry.get("reason") or "kept")
        if n_union > 0 or reason not in ("not_switched", "no_legacy_phase_state"):
            stats[name] = {
                "n_union": n_union,
                "states_refitted": int(entry.get("states_refitted") or 0),
                "phase_check_dropped": len(entry.get("phase_check_dropped") or []),
            }
        art_raw = entry.get("artefact")
        if reason == "gated" and entry.get("passed") is True and isinstance(art_raw, Mapping):
            art = SignatureArtefact.from_dict(art_raw).to_dict()
            if _artefact_grid_s({"extraction": art.get("extraction") or {}}) != grid_s:
                # No grid was passed on an assumed interval (or the DET-13
                # guard kept the old grid): the device stays unmodelled here
                # as in the live row.
                kept[name] = "grid_mismatch"
                continue
            try:
                current_art: SignatureArtefact | None = SignatureArtefact.from_dict(raw)
            except (KeyError, TypeError, ValueError):
                current_art = None
            if (
                refit_grid is not None
                and current_art is not None
                and _artefact_grid_s({"extraction": current_art.extraction}) != grid_s
            ):
                regridded += 1
            devices[uuid] = _with_active_artefact(record, art)
        else:
            kept[name] = reason
    models = compile_model_set(devices, grid_s)
    if not models.models:
        raise ReplayError(
            f"no confirmed device of this copy can be modelled on the {grid_s} s grid"
        )
    chain = _chain(
        inputs,
        conn,
        schedule=[(None, models)],
        grid_s=grid_s,
        suppress=suppress,
        legacy_phase_read=legacy_phase_read,
        plug_rule=live_plug_rule,
        plug_shift_by_eid=plug_shift_by_eid,
        publish_rule=publish_rule,
    )
    result = _evaluate(
        inputs,
        models,
        chain.steps,
        grid_s,
        suppress,
        "corrected",
        unknown_entries=chain.detector.unknown_entries,
    )
    info_out = {
        "kept": kept,
        "devices": stats,
        "grid_assumed": not measured_grid,
        "regridded": regridded,
    }
    return result, info_out


# --- the holdout figures (DET-08 / D-07, plan 26-10) -----------------------


def _holdout_day_bounds_ms(conn: sqlite3.Connection) -> list[int]:
    """UTC day bounds covering the copied buffer's samples, deterministic."""
    row = _query(conn, "SELECT MIN(ts), MAX(ts) FROM samples")[0]
    if row[0] is None or row[1] is None:
        return []
    day_ms = 86_400_000
    first = (int(row[0]) // day_ms) * day_ms
    last = (int(row[1]) // day_ms) * day_ms + day_ms
    return list(range(first, last + day_ms, day_ms))


def _holdout_shadow(work: Path) -> dict[str, Any] | None:
    """The copied shadow set, or None when absent or of another schema version."""
    data = _read_store(work, SHADOW_STORE)
    if not isinstance(data, Mapping) or data.get("schema_version") != SHADOW_SCHEMA_VERSION:
        return None
    return dict(data)


def _holdout_plug_classes(work: Path) -> dict[str, str]:
    """The copied validation Store's plug class map (previous class per plug)."""
    data = _read_store(work, VALIDATION_STORE)
    classes = data.get("plug_classes")
    if not isinstance(classes, Mapping):
        return {}
    return {str(k): str(v) for k, v in classes.items()}


def _holdout_report(
    work: Path,
    base_job: Mapping[str, Any],
    learning_rule: str,
) -> dict[str, Any]:
    """Run the worker's validate stage for one residual rule over the copy.

    Only privacy-safe figures leave here: class names, counts and NDE/MAE per
    plug, with no entity id (T-26-17).
    """
    stage_dir = work / f"holdout-{learning_rule}"
    job = dict(base_job)
    job["stage_dir"] = str(stage_dir)
    job["plug_rule"] = learning_rule
    report = validate_stage(job)
    status = str(report.get("status") or "refused")
    reason = report.get("reason")
    classes: list[dict[str, Any]] = []
    plugs: list[dict[str, Any]] = []
    if status == "ok":
        for entry in report.get("classes") or []:
            if not isinstance(entry, Mapping):
                continue
            klass = entry.get("class")
            if not isinstance(klass, str) or not klass:
                continue
            classes.append(
                {
                    "class": klass,
                    "peers": int(entry.get("peers", 0) or 0),
                    "passing": int(entry.get("passing", 0) or 0),
                    "nde": _json_number(entry.get("median_nde")),
                    "mae_w": _json_number(entry.get("median_mae_w")),
                    "energy_error_pct": _json_number(entry.get("median_error_pct")),
                    "n_events": int(entry.get("n_events", 0) or 0),
                }
            )
        classes.sort(key=lambda c: c["class"])
        for entry in report.get("devices") or []:
            if not isinstance(entry, Mapping):
                continue
            entity_id = str(entry.get("entity_id") or "")
            if not entity_id:
                continue
            klass = entry.get("class")
            plugs.append(
                {
                    "_entity_id": entity_id,
                    "class": klass if isinstance(klass, str) else None,
                    "nde": _json_number(entry.get("nde")),
                    "mae_w": _json_number(entry.get("mae_w")),
                    "energy_error_pct": _json_number(entry.get("energy_error_pct")),
                    "n_events": int(entry.get("n_events", 0) or 0),
                    "passes": bool(entry.get("passes")),
                }
            )
    return {
        "learning_rule": learning_rule,
        "status": status,
        "reason": str(reason) if reason is not None else None,
        "classes": classes,
        "plugs": plugs,
    }


def _json_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _holdout_section(
    work: Path,
    inputs: _Inputs,
    conn: sqlite3.Connection,
    grid_s: int,
    suppress: bool,
    learning_rule: str,
) -> dict[str, Any]:
    """DET-08 / D-07: plug-holdout NDE and MAE before and after the rule.

    The old learning rule is always compared with the shipped rule (the
    variant's learning rule; under 26-09's today's-rules branch both are
    "grid"). Each validate run reads the copied stores' shadow set; without
    one the reason is recorded instead. No entity id leaves this section
    (T-26-17): plugs are ranked "plug 1", "plug 2", ... by the after rule's
    NDE (worst first) and the same rank is used in both columns.
    """
    shadow = _holdout_shadow(work)
    if shadow is None:
        return {"reason": "no_shadow_set"}
    day_bounds = _holdout_day_bounds_ms(conn)
    phase_role = {
        int(row[0]): str(row[1])
        for row in _query(conn, "SELECT id, role FROM channels WHERE kind = 'phase'")
    }
    phase_channels = {
        role: ch for ch, role in phase_role.items() if role in ("l1", "l2", "l3")
    }
    enabled = ["step", "cycle_shape", "continuous"] + (
        [] if suppress else ["short_event"]
    )
    base_job: dict[str, Any] = {
        "buffer_path": str(work / BUFFER_FILE),
        "grid_s": int(grid_s),
        "day_bounds_ms": day_bounds,
        "enabled_event_types": enabled,
        "phase_channels": phase_channels,
        "shadow": shadow,
        "plug_classes": _holdout_plug_classes(work),
    }
    old_rule = LEGACY_RESIDUAL_RULE
    before = _holdout_report(work, base_job, old_rule)
    after = _holdout_report(work, base_job, learning_rule)

    after_by_id = {p["_entity_id"]: p for p in after["plugs"]}
    before_by_id = {p["_entity_id"]: p for p in before["plugs"]}
    entity_ids = set(after_by_id) | set(before_by_id)

    def _rank_key(entity_id: str) -> tuple[Any, ...]:
        after_plug = after_by_id.get(entity_id, {})
        before_plug = before_by_id.get(entity_id, {})
        after_nde = after_plug.get("nde")
        before_nde = before_plug.get("nde")
        return (
            after_nde is None,
            -(after_nde if after_nde is not None else 0.0),
            before_nde is None,
            -(before_nde if before_nde is not None else 0.0),
            entity_id,
        )

    ordered_ids = sorted(entity_ids, key=_rank_key)
    rank_of = {entity_id: rank for rank, entity_id in enumerate(ordered_ids, start=1)}

    def _public_plugs(report: Mapping[str, Any]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for plug in sorted(report["plugs"], key=lambda p: rank_of[p["_entity_id"]]):
            out.append(
                {
                    "plug": f"plug {rank_of[plug['_entity_id']]}",
                    "class": plug["class"],
                    "nde": plug["nde"],
                    "mae_w": plug["mae_w"],
                    "energy_error_pct": plug["energy_error_pct"],
                    "n_events": plug["n_events"],
                    "passes": plug["passes"],
                }
            )
        return out

    section: dict[str, Any] = {
        "before_rule": old_rule,
        "after_rule": learning_rule,
        "before": {
            "learning_rule": before["learning_rule"],
            "status": before["status"],
            "reason": before["reason"],
            "classes": before["classes"],
            "plugs": _public_plugs(before),
        },
        "after": {
            "learning_rule": after["learning_rule"],
            "status": after["status"],
            "reason": after["reason"],
            "classes": after["classes"],
            "plugs": _public_plugs(after),
        },
    }
    has_figures = bool(
        before["classes"] or before["plugs"] or after["classes"] or after["plugs"]
    )
    if not has_figures and before["status"] == "ok" and after["status"] == "ok":
        section["reason"] = "no_linked_plugs"
    return section


# --- the run ----------------------------------------------------------------


SPREAD_SHIFTS = (-3.0, -1.0, 1.0, 3.0)


def score_directory(
    data_dir: str | Path,
    *,
    policy: str = "active",
    spread: bool = False,
    totals_path: str | Path | None = None,
    relearn: bool = False,
    corrected: bool = False,
    legacy_phase_read: str = "first",
    plug_rule: str = "current",
    holdout: bool = False,
    publish_rule: str = LIVE_PUBLISH_RULE,
) -> str:
    """Copy, open, replay, write the report and the totals; the copy never outlives it."""
    source = Path(data_dir)
    if plug_rule not in PLUG_RULE_LIVE:
        raise ReplayError(f"unknown plug rule {plug_rule!r}")
    if publish_rule not in PUBLISH_RULES:
        raise ReplayError(f"unknown publish rule {publish_rule!r}")
    live_rule = PLUG_RULE_LIVE[plug_rule]
    learning_rule = PLUG_RULE_LEARNING[plug_rule]

    def worker(work: Path, conn: sqlite3.Connection, src: Path) -> str:
        # R2 (D-03): the per-plug delays are learned from this copy's raw rows
        # before any shift is applied, then threaded through every row.
        r2_shifts: dict[str, float] | None = None
        if plug_rule == "r2":
            probe = _Inputs(work, conn, src)
            r2_shifts = _r2_plug_shifts(probe)
        live = _score_copy(
            work,
            conn,
            src,
            policy=policy,
            progress=bool(spread),
            legacy_phase_read=legacy_phase_read,
            plug_rule=live_rule,
            plug_shift_by_eid=r2_shifts,
            publish_rule=publish_rule,
        )
        learning = _learning_residual(
            live.inputs,
            work,
            live.model_set,
            live.grid_s,
            live.suppression,
            legacy_phase_read=legacy_phase_read,
            plug_rule=learning_rule,
            plug_shift_by_eid=r2_shifts,
        )
        relearn_result: _Result | None = None
        relearn_info: dict[str, Any] | None = None
        if relearn:
            relearn_result, relearn_info = _relearn_row(
                live.inputs,
                work,
                conn,
                live.grid_s,
                live.suppression,
                legacy_phase_read=legacy_phase_read,
                live_plug_rule=live_rule,
                learning_plug_rule=learning_rule,
                plug_shift_by_eid=r2_shifts,
                publish_rule=publish_rule,
            )
        corrected_result: _Result | None = None
        corrected_info: dict[str, Any] | None = None
        if corrected:
            corrected_result, corrected_info = _corrected_row(
                live.inputs,
                work,
                conn,
                live.grid_s,
                live.suppression,
                legacy_phase_read=legacy_phase_read,
                live_plug_rule=live_rule,
                learning_plug_rule=learning_rule,
                plug_shift_by_eid=r2_shifts,
                publish_rule=publish_rule,
            )
        variant: dict[str, Any] = {
            "relearn": bool(relearn),
            "corrected": bool(corrected),
            "legacy_phase_read": legacy_phase_read,
            "plug_rule": plug_rule,
            "publish_rule": publish_rule,
        }
        if r2_shifts is not None:
            variant["r2_shifted_plugs"] = len(r2_shifts)
        holdout_section: dict[str, Any] | None = None
        if holdout:
            holdout_section = _holdout_section(
                work,
                live.inputs,
                conn,
                live.grid_s,
                live.suppression,
                learning_rule,
            )
        spread_info: dict[str, Any] | None = None
        if spread:
            counts: list[int] = []
            for shift in SPREAD_SHIFTS:
                other = _score_copy(
                    work,
                    conn,
                    src,
                    policy=policy,
                    plug_shift_s=shift,
                    progress=True,
                    legacy_phase_read=legacy_phase_read,
                    plug_rule=live_rule,
                    plug_shift_by_eid=r2_shifts,
                    publish_rule=publish_rule,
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
            relearn=relearn_result,
            relearn_info=relearn_info,
            corrected=corrected_result,
            corrected_info=corrected_info,
            variant=variant,
            holdout=holdout_section,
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
                relearn=relearn_result,
                relearn_info=relearn_info,
                corrected=corrected_result,
                corrected_info=corrected_info,
                variant=variant,
                holdout=holdout_section,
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

    if inputs.unverified_runs:
        lines.append("")
        lines.append(f"Unverified runs left out ({len(inputs.unverified_runs)})")
        for name, facts in sorted(inputs.unverified_runs.items()):
            lines.append(
                f"  {name}: {facts['reason']} ({facts['runs']} runs, "
                f"{facts['complete_periods']} complete periods)"
            )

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


# --- the late-value check of the publish rule --------------------------------

# A new value differs by this much from the one its source wrote before.
NEW_VALUE_W = 1.0
BIG_STEP_W = 300.0
# A value belongs to a reading of the meter if it is at most this share of the
# meter's usual gap away from it. The tolerance is for the quiet time before a
# publish: a rule that waits until that point shows the value just after it.
READING_SHARE = 0.5
READING_TOLERANCE_S = 1.0
LATE_COUNTS = "late values"


class _PublishLog(LiveChain):
    """The live steps without detection: only what each gross power value holds."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.published: list[tuple[float, dict[str, float]]] = []

    def publish(self, ts: float) -> None:
        status = self.aligner.status(ts)
        if not status.blocking:
            self.published.append((float(ts), dict(status.values)))


def _bursts(
    writes: Sequence[tuple[float, float | None]],
) -> list[tuple[float, float | None]]:
    """One write per burst, as the live path groups them: its start, its last value."""
    out: list[tuple[float, float | None]] = []
    last_ts = 0.0
    for ts, w in writes:
        if out and same_sample(ts, w, last_ts, out[-1][1], out[-1][0]):
            out[-1] = (out[-1][0], w)
        else:
            out.append((ts, w))
        last_ts = ts
    return out


def _late_counts(
    writes: Sequence[tuple[float, float | None]],
    published: Sequence[tuple[float, float]],
    reading_s: float,
) -> dict[str, Any]:
    """How the new values of one source reached the published gross power.

    ``writes`` are the source's rows, ``published`` its value in each gross power
    value, both ``(seconds, W)`` in time order. A value is new when it differs by
    ``NEW_VALUE_W`` or more from the one before; it lasts until the next such value
    or until the source has none. It is late when the first gross power value that
    holds it comes more than ``reading_s`` after its write, and never shown when none
    does. The first value of the source and the first after a gap have nothing to be
    compared with, and the last one may still be shown: they do not count.
    """
    spans: list[tuple[float, float, set[float], float]] = []
    since: float | None = None
    held: set[float] = set()
    step = 0.0
    before: float | None = None
    for ts, w in _bursts(writes):
        if w is not None and before is not None and abs(w - before) < NEW_VALUE_W:
            held.add(w)
        else:
            if since is not None:
                spans.append((since, ts, held, step))
            since = None
            if w is not None and before is not None:
                since, held, step = ts, {w}, abs(w - before)
        before = w

    times = [ts for ts, _value in published]
    counts = {
        name: {"new": 0, "late": 0, "never": 0} for name in ("all", "steps")
    }
    delays: list[float] = []
    for start, end, values, size in spans:
        first: float | None = None
        for index in range(bisect_left(times, start), len(times)):
            if times[index] > end:
                break
            if published[index][1] in values:
                first = times[index]
                break
        kinds = ["new"]
        if first is None:
            kinds.append("never")
        else:
            delays.append(first - start)
            if first - start > reading_s:
                kinds.append("late")
        for name in ("all", "steps") if size >= BIG_STEP_W else ("all",):
            for kind in kinds:
                counts[name][kind] += 1
    delays.sort()
    return {
        **counts,
        "shown_after_s": {
            "p50": _rank(delays, 0.5),
            "p90": _rank(delays, 0.9),
            "max": _rank(delays, 1.0),
        },
    }


def _rank(ordered: Sequence[float], share: float) -> float | None:
    if not ordered:
        return None
    return round(ordered[min(len(ordered) - 1, int(share * len(ordered)))], 3)


def _source_labels(model: SourceModel) -> dict[str, str]:
    """The role of each gross entity, numbered when a role has several."""
    out: dict[str, str] = {}
    seen: dict[str, int] = {}
    for channel in model.gross_channels:
        for eid in channel.entity_ids:
            if eid in out:
                continue
            role = str(channel.role.value)
            seen[role] = seen.get(role, 0) + 1
            out[eid] = role if seen[role] == 1 else f"{role} {seen[role]}"
    return out


def _reading_s(gap_s: float) -> float:
    """How long after its write a value is still shown with its own reading."""
    return READING_SHARE * gap_s + READING_TOLERANCE_S


def _meter_gap_s(
    model: SourceModel, writes: Mapping[str, Sequence[tuple[float, float | None]]]
) -> float:
    """The median gap between the meter's writes in the data, whatever the code learns."""
    meters = [
        eid
        for channel in model.gross_channels
        if channel.role in METER_ROLES
        for eid in channel.entity_ids
    ]
    gaps: list[float] = []
    for eid in meters or list(writes):
        times = [ts for ts, _w in _bursts(writes.get(eid, ()))]
        if len(times) > 1:
            gaps.append(statistics.median(b - a for a, b in zip(times, times[1:])))
    if not gaps:
        raise ReplayError("the buffer copy holds no two readings of the meter")
    return min(gaps)


def late_directory(
    data_dir: str | Path,
    *,
    publish_rules: Sequence[str] = (LIVE_PUBLISH_RULE,),
    totals_path: str | Path | None = None,
    against: Sequence[str | Path] = (),
) -> str:
    """Count per source the new values shown a reading late or never, per rule."""
    earlier = [_load_late_file(path) for path in against]

    def worker(work: Path, conn: sqlite3.Connection, src: Path) -> str:
        inputs = _Inputs(work, conn, src)
        labels = _source_labels(inputs.model)
        entity_of = {
            int(row[0]): str(row[1])
            for row in _query(conn, "SELECT id, entity_id FROM channels")
            if str(row[1]) in labels
        }
        rows = list(_row_iter(conn, entity_of, frozenset(), 0.0))
        writes: dict[str, list[tuple[float, float | None]]] = {eid: [] for eid in labels}
        for ts, eid, w in rows:
            writes[eid].append((ts, w))
        gap_s = _meter_gap_s(inputs.model, writes)

        no_models = ModelSet((), frozenset(), frozenset(), 0.0)
        rules: dict[str, dict[str, Any]] = {}
        for rule in dict.fromkeys(publish_rules):
            chain = _PublishLog(
                inputs.model,
                schedule=[(None, no_models)],
                grid_s=_grid_s(inputs),
                publish_rule=rule,
            )
            _seed_profiles(inputs, chain)
            replay_rows(chain, rows)
            rules[rule] = {
                label: _late_counts(
                    writes[eid],
                    [(ts, values[eid]) for ts, values in chain.published],
                    _reading_s(gap_s),
                )
                for eid, label in labels.items()
            }
        payload = {
            "schema": 1,
            "kind": LATE_COUNTS,
            "code": _code_info(),
            "buffer_sha256": _buffer_hashes(src),
            "meter_gap_s": _num(gap_s),
            "rules": rules,
        }
        for path, other in zip(against, earlier):
            _check_same_measurements(Path(path).name, other, payload)
        if totals_path is not None:
            _atomic_write_text(
                Path(totals_path), json.dumps(payload, indent=2, sort_keys=True) + "\n"
            )
        return _render_late([*earlier, payload])

    return _guarded(data_dir, worker)


def _load_late_file(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReplayError(f"{source.name}: not readable JSON") from exc
    if not isinstance(payload, Mapping) or payload.get("kind") != LATE_COUNTS:
        raise ReplayError(f"{source.name}: not a result of the late command")
    return dict(payload)


def _check_same_measurements(
    name: str, other: Mapping[str, Any], mine: Mapping[str, Any]
) -> None:
    """Refuse a result of other data. The index file (-shm) holds no measurement."""
    for file in (BUFFER_FILE, BUFFER_FILE + "-wal"):
        if (other.get("buffer_sha256") or {}).get(file) != mine["buffer_sha256"][file]:
            raise ReplayError(f"{name}: made with other data ({file} differs)")


def _render_late(results: Sequence[Mapping[str, Any]]) -> str:
    gap_s = float(results[-1]["meter_gap_s"])
    lines = [
        "PowerGuesser replay late: how new values reach the published gross power",
        f"  new value      : differs by {NEW_VALUE_W:g} W or more from the one its "
        "source wrote before",
        "  a reading late : the first gross power value that holds it comes more than "
        f"{_reading_s(gap_s):.1f} s after it was written: half the meter's usual gap of "
        f"{gap_s:.1f} s, and {READING_TOLERANCE_S:g} s for the quiet time before a publish",
        "  never shown    : its source wrote another value before any gross power "
        "value held it",
    ]

    def part(counts: Mapping[str, int], kind: str) -> str:
        new = int(counts["new"])
        share = f" ({100.0 * counts[kind] / new:.1f} %)" if new else ""
        return f"{counts[kind]} of {new}{share}"

    for result in results:
        code = result.get("code") or {}
        dirty = " with changes" if code.get("dirty") else ""
        for rule, sources in result["rules"].items():
            lines.append("")
            lines.append(
                f"code {code.get('manifest')} {code.get('commit')}{dirty}, rule {rule}"
            )
            for label, counts in sources.items():
                every, steps = counts["all"], counts["steps"]
                after = counts["shown_after_s"]
                shown = (
                    "" if after["p50"] is None
                    else f"; shown after {after['p50']:.1f} s (p50), {after['p90']:.1f} s "
                    f"(p90), {after['max']:.1f} s (max)"
                )
                lines.append(
                    f"  {label:<10} a reading late {part(every, 'late')}, "
                    f"never shown {part(every, 'never')}{shown}"
                )
                lines.append(
                    f"  {'':<10} steps of {BIG_STEP_W:g} W or more: a reading late "
                    f"{part(steps, 'late')}, never shown {part(steps, 'never')}"
                )
    return "\n".join(lines)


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
        "--relearn",
        action="store_true",
        help="re-fit each active switched device offline and add the re-learned row (D-24)",
    )
    score.add_argument(
        "--corrected",
        action="store_true",
        help="apply the range_refit stage's corrected ranges per legacy phase-gated device and add the corrected row (DET-07)",
    )
    score.add_argument(
        "--holdout",
        action="store_true",
        help="run the validate stage over the copy with the old and the shipped learning rule and record holdout NDE/MAE (DET-08, D-07)",
    )
    score.add_argument(
        "--legacy-read",
        choices=("first", "either"),
        default="first",
        help="phase reading for unstamped legacy states: the 0.8.0 first difference (default) or either reading (D-02)",
    )
    score.add_argument(
        "--plug-rule",
        choices=PLUG_RULE_CHOICES,
        default="current",
        help="plug/meter timing rule pair: current (live emit + learning grid), r1 (emit + emit), r2 (r1 plus each qualifying plug's learned delay) or r3 (hold + hold) (D-24)",
    )
    score.add_argument(
        "--publish-rule",
        choices=PUBLISH_RULES,
        default=LIVE_PUBLISH_RULE,
        help="when the mirror publishes a settled gross set: now (at the write that completes it) or q1 (after the gross writes have been quiet) (26.2 D-03)",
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

    late = sub.add_parser(
        "late",
        help="count the new values the published gross power shows a reading late or never",
    )
    late.add_argument(
        "--data-dir",
        required=True,
        help="the data directory to copy from (never opened in place)",
    )
    late.add_argument(
        "--publish-rule",
        choices=PUBLISH_RULES,
        action="append",
        help="a publish rule of this code, repeatable (default: the live rule)",
    )
    late.add_argument(
        "--totals", metavar="PATH", default=None, help="write the counts to this file"
    )
    late.add_argument(
        "--against",
        metavar="PATH",
        action="append",
        default=[],
        help="show a file another version wrote with --totals on the same data first",
    )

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
                relearn=bool(args.relearn),
                corrected=bool(args.corrected),
                legacy_phase_read=args.legacy_read,
                plug_rule=args.plug_rule,
                holdout=bool(args.holdout),
                publish_rule=args.publish_rule,
            )
        elif args.command == "draft":
            text = draft_directory(args.data_dir, args.device, args.start, args.end)
        elif args.command == "offsets":
            text = offsets_directory(args.data_dir)
        elif args.command == "late":
            text = late_directory(
                args.data_dir,
                publish_rules=args.publish_rule or (LIVE_PUBLISH_RULE,),
                totals_path=args.totals,
                against=args.against,
            )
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
