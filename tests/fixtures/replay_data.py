"""Invented data directory for the replay tool (Phase 25, plan 25-02).

Builds what ``scripts/replay_score.py`` reads: a synthetic sample buffer and
the four Home Assistant stores it consumes (``devices``, ``captures``,
``review``, ``profile``). Everything here is invented — the entity ids come
from ``tests/fixtures/learning/synth.py`` lines 20-30, and the rhythm, the
runs and the records are generated — so no name, date or value of the owner's
home reaches the source tree (D-19, T-25-06).

The store key strings are assembled at run time: the leak scan of plan 25-04
treats a literal store wrapper (a JSON object whose ``key`` names a
``powerguesser.*`` store) as leaked content, so the fixture never writes the
literal.

The rhythm is one sample every ``GRID_S`` seconds on the epoch grid, so an
invented run at grid index ``i`` is the detector's pre-edge sample and the
expectations stay hand-computable. ``jitter_s`` adds a small deterministic
jitter for callers that want an irregular rhythm.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_METERED,
    KIND_PHASE,
    ROLE_METERED,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
)
from tests.fixtures.detect_traces import switched_artefact

# Invented entity ids (tests/fixtures/learning/synth.py lines 20-30).
ENTITY_GRID = "sensor.grid_power"
ENTITY_SOLAR = "sensor.solar_power"
ENTITY_BATTERY = "sensor.battery_power"
ENTITY_WASHER = "sensor.washer_power"
ENTITY_L1 = "sensor.l1_power"
ENTITY_L2 = "sensor.l2_power"
ENTITY_L3 = "sensor.l3_power"

# An invented instant, far outside the period the owner's buffer covers.
START_MS = 1_780_272_000_000  # 2026-06-01T00:00:00Z
GRID_S = 32
STEP_MS = GRID_S * 1000
BUFFER_FILE = "buffer.sqlite"

_STORE_ROOT = "power" + "guesser"
STORE_DEVICES = _STORE_ROOT + ".devices"
STORE_CAPTURES = _STORE_ROOT + ".captures"
STORE_REVIEW = _STORE_ROOT + ".review"
STORE_PROFILE = _STORE_ROOT + ".profile"
STORE_KEYS: tuple[str, ...] = (
    STORE_DEVICES,
    STORE_CAPTURES,
    STORE_REVIEW,
    STORE_PROFILE,
)

DEVICE_UUID = "0d1e2f30-4455-6677-8899-aabbccddeeff"
OTHER_UUID = "ffeeddcc-bbaa-9988-7766-5544332211f0"
DEVICE_NAME = "Washer"
GRID_DEVICE_UUID = "12345678-90ab-cdef-1234-567890abcdef"
PROGRAM_UUID = "aaaabbbb-cccc-dddd-eeee-ffff00001111"
UNCONFIRMED_UUID = "99998888-7777-6666-5555-444433332222"

# A small deterministic jitter pattern, in ms (only used when jitter_s > 0).
_JITTER_PATTERN_MS = (0, 200, -150, 120, -60, 80)


@dataclass(frozen=True, slots=True)
class Run:
    """One rectangular residual run: samples ``start_i + 1 .. start_i + n``."""

    start_i: int
    samples: int
    w: float

    def first_high_i(self) -> int:
        return self.start_i + 1

    def last_high_i(self) -> int:
        return self.start_i + self.samples


@dataclass(frozen=True, slots=True)
class ReplayData:
    """What one invented data directory holds, so tests can name its runs."""

    path: Path
    start_ms: int
    step_ms: int
    grid_s: int
    n_samples: int
    runs: tuple[Run, ...]
    device_uuid: str
    capture_ids: tuple[str, ...]
    profile_median_s: float | None

    def grid_ms(self, index: int) -> int:
        """The epoch ms of grid point ``index``."""
        return self.start_ms + index * self.step_ms


# --- store payloads ---------------------------------------------------------


def store_payload(key: str, data: Mapping) -> dict:
    """One Home Assistant ``Store`` payload around ``data``."""
    return {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": dict(data),
    }


def write_store(directory: str | Path, key: str, data: Mapping) -> Path:
    """Write one store file (``<dir>/<key>``) and return its path."""
    target = Path(directory) / key
    target.write_text(
        json.dumps(store_payload(key, data), sort_keys=True), encoding="utf-8"
    )
    return target


# --- records ----------------------------------------------------------------


def device_record(
    uuid: str,
    name: str,
    *,
    artefact: Mapping | None = None,
    status: str = "confirmed",
    active_v: int = 1,
    trained_at: str = "2026-05-01T00:00:00Z",
    accepted_at: str = "2026-05-01T00:00:00Z",
    preview: bool = False,
    retired_into: str | None = None,
) -> dict:
    """One device record in the shape the live store writes (devices.py)."""
    art = dict(artefact) if artefact is not None else washed_artefact()
    return {
        "name": name,
        "signature_id": str(art.get("signature_id") or ""),
        "aliases": [],
        "kind": str(art.get("kind") or "switched"),
        "preview": bool(preview),
        "status": status,
        "retired_into": retired_into,
        "subentry_id": None,
        "versions": [
            {
                "v": int(active_v),
                "artefact": art,
                "trained_at": trained_at,
                "accepted_at": accepted_at,
                "scores": {},
                "source": "confirm",
                "merge": None,
            }
        ],
        "active_v": int(active_v),
        "pending_proposal": None,
        "created_at": accepted_at,
        "alias_artefacts": {},
        "pending_refit": False,
        "last_refit": None,
        "validation": {},
        "pending_merge": {},
        "category_override": {},
    }


def washed_artefact(*, grid_s: int = GRID_S) -> dict:
    """The invented switched artefact: a 2000 W / 60-300 s load on ``grid_s``."""
    return switched_artefact(
        "sig-washer",
        rise=(1900.0, 2000.0, 2100.0),
        fall=(-2100.0, -2000.0, -1900.0),
        dur=(60.0, 120.0, 300.0),
        plateau=(1900.0, 2000.0, 2100.0),
        grid_s=int(grid_s),
        threshold_w=120.0,
    )


def capture_record(
    capture_id: str,
    *,
    label: str,
    target_kind: str,
    target_id: str,
    rise_ms: int,
    fall_ms: int,
    verdict: str | None = "clean",
    state: str = "done",
    grid_s: int = GRID_S,
) -> dict:
    """One capture record, shaped as capture.py writes it (D-01 resolution)."""
    result: dict | None = None
    if verdict is not None:
        result = {
            "verdict": str(verdict),
            "rise_ms": int(rise_ms),
            "fall_ms": int(fall_ms),
            "step_w": 2000.0,
            "fall_w": -2000.0,
            "plateau_w": 2000.0,
            "dur_s": 180.0,
            "energy_wh": 100.0,
            "grid_s": int(grid_s),
        }
    return {
        "capture_id": str(capture_id),
        "mode": "window",
        "state": str(state),
        "target_kind": str(target_kind),
        "target_id": str(target_id),
        "new_device_name": None,
        "label": str(label),
        "press_start_ts": None,
        "press_stop_ts": None,
        "window_start_ms": int(rise_ms),
        "window_end_ms": int(fall_ms),
        "created_at": "2026-05-30T00:00:00+00:00",
        "resolved_at": "2026-05-30T00:05:00+00:00",
        "reassigned_at": None,
        "reason_code": None,
        "gap_flagged": False,
        "result": result,
        "features": None,
        "trace": None,
        "holdout_excluded": True,
        "holdout_window_ms": [int(rise_ms), int(fall_ms) + int(grid_s) * 1000],
        "replay": None,
        "earlier_runs": None,
    }


def runs_captures(
    runs: Sequence[Run],
    *,
    start_ms: int = START_MS,
    step_ms: int = STEP_MS,
    device_uuid: str = DEVICE_UUID,
    prefix: str = "cap",
) -> list[dict]:
    """One clean, device-target capture per run (rise = pre-edge grid time)."""
    out: list[dict] = []
    for i, run in enumerate(runs):
        out.append(
            capture_record(
                f"{prefix}-{i}",
                label=f"run {i}",
                target_kind="device",
                target_id=device_uuid,
                rise_ms=start_ms + run.start_i * step_ms,
                fall_ms=start_ms + run.last_high_i() * step_ms,
            )
        )
    return out


# --- the buffer -------------------------------------------------------------


def _offsets(n_samples: int, jitter_s: float, step_ms: int) -> list[int]:
    """Per-sample timestamps on the epoch grid, plus the optional jitter."""
    out: list[int] = []
    peak = int(round(float(jitter_s) * 1000.0))
    for i in range(n_samples):
        delta = 0
        if peak:
            delta = int(_JITTER_PATTERN_MS[i % len(_JITTER_PATTERN_MS)] * peak / 200.0)
        out.append(i * step_ms + delta)
    return out


def build_data_dir(
    path: str | Path,
    *,
    runs: Sequence[Run] = (),
    captures: Sequence[Mapping] = (),
    devices: Mapping[str, Mapping] | None = None,
    decisions: Mapping[str, Mapping] | None = None,
    n_samples: int = 400,
    start_ms: int = START_MS,
    grid_s: int = GRID_S,
    base_w: float = 250.0,
    jitter_s: float = 0.0,
    plug_w: float | None = 0.0,
    phases: bool = True,
    phase_invert: bool = False,
    gaps: Sequence[tuple[int, int]] = (),
    profile_median_s: float | None = None,
    store_profile: bool = True,
    write_buffer: bool = True,
) -> ReplayData:
    """Write an invented data directory and describe what it holds.

    ``runs`` are rectangular additions to the grid channel; a run
    ``Run(start_i, n, w)`` lifts samples ``start_i + 1 .. start_i + n``.
    ``devices`` defaults to one confirmed switched device (``DEVICE_UUID``);
    pass ``{}`` for a store with no device at all.
    """
    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    step_ms = int(grid_s) * 1000

    if write_buffer:
        offsets = _offsets(int(n_samples), float(jitter_s), step_ms)
        grid_w: list[float] = [float(base_w)] * int(n_samples)
        for run in runs:
            lo = run.first_high_i()
            hi = min(int(n_samples), run.last_high_i() + 1)
            for i in range(lo, hi):
                grid_w[i] += float(run.w)

        db = BufferDB(str(directory / BUFFER_FILE))
        db.open()
        specs = [
            ChannelSpec(ENTITY_GRID, "grid", KIND_GROSS),
            ChannelSpec(ENTITY_SOLAR, "solar", KIND_GROSS),
            ChannelSpec(ENTITY_BATTERY, "battery", KIND_GROSS),
        ]
        layout = [
            GrossLayoutEntry("grid", "direct", (ENTITY_GRID,)),
            GrossLayoutEntry("solar", "direct", (ENTITY_SOLAR,)),
            GrossLayoutEntry("battery", "direct", (ENTITY_BATTERY,)),
        ]
        if plug_w is not None:
            specs.append(ChannelSpec(ENTITY_WASHER, ROLE_METERED, KIND_METERED))
        if phases:
            specs.append(ChannelSpec(ENTITY_L1, "l1", KIND_PHASE))
            specs.append(ChannelSpec(ENTITY_L2, "l2", KIND_PHASE))
            specs.append(ChannelSpec(ENTITY_L3, "l3", KIND_PHASE))
        id_map = db.ensure_channels(specs, layout, phase_invert=bool(phase_invert))

        rows: list[tuple[int, int, int | None]] = []
        grid_ch = id_map[(ENTITY_GRID, "grid")]
        solar_ch = id_map[(ENTITY_SOLAR, "solar")]
        battery_ch = id_map[(ENTITY_BATTERY, "battery")]
        phase_ch = {
            "l1": id_map.get((ENTITY_L1, "l1")),
            "l2": id_map.get((ENTITY_L2, "l2")),
            "l3": id_map.get((ENTITY_L3, "l3")),
        }
        plug_ch = id_map.get((ENTITY_WASHER, ROLE_METERED))
        blank: set[int] = set()
        for start_i, count in gaps:
            blank.update(range(int(start_i), int(start_i) + int(count)))
        for i in range(int(n_samples)):
            ts = int(start_ms) + offsets[i]
            if i in blank:
                rows.append((ts, grid_ch, None))
                rows.append((ts, solar_ch, None))
                rows.append((ts, battery_ch, None))
            else:
                rows.append((ts, grid_ch, int(round(grid_w[i]))))
                rows.append((ts, solar_ch, 0))
                rows.append((ts, battery_ch, 0))
            if plug_ch is not None:
                rows.append((ts, plug_ch, int(round(float(plug_w)))))
            for name, ch in phase_ch.items():
                if ch is None:
                    continue
                share = grid_w[i] if name == "l1" else 0.0
                rows.append((ts, ch, int(round(share))))
        rows.sort(key=lambda row: (row[0], row[1]))
        chunk = 20_000
        for i in range(0, len(rows), chunk):
            db.write_batch(rows[i : i + chunk])
        db.close_clean()

    device_map: dict[str, Mapping]
    if devices is None:
        device_map = {DEVICE_UUID: device_record(DEVICE_UUID, DEVICE_NAME)}
    else:
        device_map = dict(devices)
    write_store(directory, STORE_DEVICES, {"devices": dict(device_map)})
    write_store(
        directory,
        STORE_CAPTURES,
        {"captures": [dict(rec) for rec in captures]},
    )
    write_store(directory, STORE_REVIEW, {"decisions": dict(decisions or {})})

    median = float(grid_s) if profile_median_s is None else float(profile_median_s)
    if store_profile:
        write_store(
            directory,
            STORE_PROFILE,
            {
                "sources": {
                    ENTITY_GRID: {"median_s": median, "p90_s": median, "mode": "on_change"},
                    ENTITY_SOLAR: {"median_s": median, "p90_s": median, "mode": "on_change"},
                    ENTITY_BATTERY: {"median_s": median, "p90_s": median, "mode": "on_change"},
                }
            },
        )

    return ReplayData(
        path=directory,
        start_ms=int(start_ms),
        step_ms=step_ms,
        grid_s=int(grid_s),
        n_samples=int(n_samples),
        runs=tuple(runs),
        device_uuid=DEVICE_UUID,
        capture_ids=tuple(str(rec.get("capture_id")) for rec in captures),
        profile_median_s=median if store_profile else None,
    )


# The three runs the default directory and its tests use.
HIT_RUN = Run(20, 8, 2000.0)
MISS_RUN = Run(60, 8, 800.0)
UNVERIFIED_RUN = Run(120, 11, 2000.0)


def build_default(path: str | Path, **kwargs) -> ReplayData:
    """The default directory: one confirmed device, one hit run, one missed run."""
    runs = (HIT_RUN, MISS_RUN)
    captures = runs_captures(runs)
    if kwargs.get("devices") is None:
        kwargs["devices"] = {DEVICE_UUID: device_record(DEVICE_UUID, DEVICE_NAME)}
    return build_data_dir(
        path,
        runs=runs,
        captures=captures,
        n_samples=200,
        **kwargs,
    )


# --- the notes directory ----------------------------------------------------

SETTINGS_FILE = "settings.json"
KNOWN_RUNS_FILE = "known-runs.csv"
KNOWN_PERIODS_FILE = "known-periods.csv"
KNOWN_RUNS_HEADER = "status,device,start,end,group,source"
KNOWN_PERIODS_HEADER = "device,start,end,kind"


def notes_dir(data_dir: str | Path) -> Path:
    """The notes of a run live in a sibling, so the data directory is untouched."""
    return Path(str(data_dir) + "-notes")


def iso(ms: int, offset_minutes: int = 0) -> str:
    """An ISO time with a UTC offset, as the notes files require."""
    from datetime import datetime, timedelta, timezone

    zone = timezone(timedelta(minutes=int(offset_minutes)))
    return datetime.fromtimestamp(int(ms) / 1000, tz=zone).isoformat()


def write_notes(
    data_dir: str | Path,
    *,
    score_from: str | None = None,
    exclude: Mapping[str, str] | None = None,
    runs: Sequence[Mapping[str, Any]] = (),
    periods: Sequence[Mapping[str, Any]] = (),
    settings_text: str | None = None,
    runs_text: str | None = None,
    periods_text: str | None = None,
    write_settings: bool = True,
    write_runs: bool = True,
    write_periods: bool = True,
) -> Path:
    """Write the ``<data-dir>-notes`` directory and return it.

    ``runs`` entries carry ``status``/``device``/``start``/``end``/``group``/
    ``source`` (defaults: confirmed, no group, owner) and ``periods`` entries
    carry ``device``/``start``/``end``/``kind``. The ``*_text`` arguments write
    the raw text instead, for the refusal cases.
    """
    directory = notes_dir(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    if write_settings:
        payload = settings_text
        if payload is None:
            payload = json.dumps(
                {"score_from": score_from, "exclude": dict(exclude or {})}
            )
        (directory / SETTINGS_FILE).write_text(payload, encoding="utf-8")
    if write_runs:
        text = runs_text
        if text is None:
            lines = [KNOWN_RUNS_HEADER]
            for entry in runs:
                lines.append(
                    ",".join(
                        [
                            str(entry.get("status", "confirmed")),
                            str(entry["device"]),
                            str(entry.get("start", "")),
                            str(entry.get("end", "")),
                            str(entry.get("group", "")),
                            str(entry.get("source", "owner")),
                        ]
                    )
                )
            text = "\n".join(lines) + "\n"
        (directory / KNOWN_RUNS_FILE).write_text(text, encoding="utf-8")
    if write_periods:
        text = periods_text
        if text is None:
            lines = [KNOWN_PERIODS_HEADER]
            for entry in periods:
                lines.append(
                    ",".join(
                        [
                            str(entry["device"]),
                            str(entry["start"]),
                            str(entry["end"]),
                            str(entry["kind"]),
                        ]
                    )
                )
            text = "\n".join(lines) + "\n"
        (directory / KNOWN_PERIODS_FILE).write_text(text, encoding="utf-8")
    return directory


def program_device_record(
    uuid: str,
    name: str,
    stages: Sequence[tuple[float, int]],
    *,
    grid_s: int = GRID_S,
    status: str = "confirmed",
    trained_at: str = "2026-05-01T00:00:00Z",
    preview: bool = False,
) -> dict:
    """A confirmed program record (no captures), for the not-scored accounting."""
    from tests.fixtures.programs import program_artefact

    artefact = program_artefact(f"sig-{uuid[:4]}", stages, grid_s=grid_s)
    return device_record(
        uuid,
        name,
        artefact=artefact,
        status=status,
        trained_at=trained_at,
        accepted_at=trained_at,
        preview=preview,
    )


def other_grid_device_record(
    uuid: str, name: str, *, grid_s: int = GRID_S + 1
) -> dict:
    """A confirmed record whose artefact was made on another grid (D-26)."""
    return device_record(
        uuid, name, artefact=washed_artefact(grid_s=grid_s), status="confirmed"
    )
