"""Shared builders for the Phase 16 bundle tests (plan 16-06).

``make_job`` writes a synthetic buffer and returns a name-free job in the shape
the HA collector writes (``share.ShareManager._async_collect``): a candidate
(switched) and a confirmed device (program), runs with captured ones, a latest
validation report and the buffer context the trace and window reads use.

``CANARY_CLASSES`` seeds one list of canaries per class the Share page's
``share.excluded`` line names (entity IDs, names, location, time zone, dates,
solar/grid/battery series). ``seed_canaries`` plants them in every field the
builder must ignore, so a leak test can grep the bytes for each one.

No canary here has the shape of a token, a home path or a private key header:
this file is exported publicly (ci/export_github.sh).
"""

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_METERED,
    ROLE_METERED,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
)
from tests.fixtures.learning.synth import SynthSpec, build_buffer

DAY_MS = 86_400_000
HOUR_MS = 3_600_000
# 2026-06-08T00:00:00Z (a UTC midnight) is the synth buffer's end.
END_MS = int(datetime(2026, 6, 8, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
CANDIDATE_ORDER = "0123456789abcdef"
DEVICE_ORDER = "fedcba9876543210"

# The classes of the Share page's share.excluded line (UI-SPEC matrix item 67).
# test_excluded_classes_have_canaries fails when this tuple and CANARY_CLASSES
# disagree, so a class added to one and not the other is caught.
EXCLUDED_CLASSES: tuple[str, ...] = (
    "entity_ids",
    "names",
    "location",
    "time_zone",
    "dates",
    "series",
)

_TOKEN_LIKE = "pgcanary" + "abcdefghijklmnopqrstuvwx"  # 24 letters, no vendor prefix

CANARY_CLASSES: dict[str, tuple[str | int, ...]] = {
    "entity_ids": (
        "sensor.canary_kettle_power",
        "sensor.canary_plug_power",
        "switch.canary_washer_relay",
    ),
    "names": (
        "Canary Kettle Name",
        "canary-label-7f3a",
        "Canary Model Label",
        "canary-sig-0001",
        "canarydeviceuuid-3f2b8a1c",
        "canary-state-name",
        _TOKEN_LIKE,
    ),
    "location": (
        "52.5200,13.4050",
        "canary-host.lan",
        "https://canary.example.org/hook",
    ),
    "time_zone": ("Europe/Berlin", "Berlin"),
    "dates": (
        "2026-03-04T05:06:07+00:00",
        "2026-01-02T03:04:05Z",
        "2026-03-04",
        1700000000123,
    ),
    "series": (7340123, 7340124, 7340125),
}

CANARIES: tuple[str | int, ...] = tuple(
    canary for klass in EXCLUDED_CLASSES for canary in CANARY_CLASSES[klass]
)

# The sentinel epoch-ms start planted as an extra occurrence.
CANARY_START_MS = 1700000000123


def box(lo: float, p50: float, hi: float) -> dict[str, float]:
    return {"lo": lo, "p50": p50, "hi": hi}


def state(*, phase_share: Any = None) -> dict[str, Any]:
    """One job state: the four boxes and an optional phase_share."""
    return {
        "rise_w": box(1800.04, 2000.0, 2200.0),
        "fall_w": box(-2200.0, -2000.0, -1800.0),
        "dur_s": box(120.0, 180.0, 300.0),
        "plateau_w": box(1800.0, 2000.0, 2200.0),
        "phase_share": phase_share,
    }


def heat_grid(cells: dict[tuple[int, int], int]) -> list[list[int]]:
    """A 7 x 24 heat grid (row 0 is Monday) with the given (weekday, hour) counts."""
    counts = [[0] * 24 for _ in range(7)]
    for (weekday, hour), n in cells.items():
        counts[weekday][hour] += n
    return counts


def occurrence(
    start_ms: int,
    *,
    captured: bool = False,
    dur_s: float | None = 180.0,
    step_w: float | None = 2000.04,
    energy_wh: float | None = 100.06,
) -> dict[str, Any]:
    return {
        "start_ms": start_ms,
        "dur_s": dur_s,
        "step_w": step_w,
        "energy_wh": energy_wh,
        "captured": captured,
    }


def evidence(
    n_runs: int | None,
    occurrences: list[dict[str, Any]],
    *,
    state_name: str = "ready",
    heat_counts: list[list[int]] | None = None,
    phase: str | None = None,
) -> dict[str, Any]:
    return {
        "state": state_name,
        "n_runs": n_runs,
        "heat_counts": heat_counts,
        "profile": {
            "step_w": {"p10": 1900.04, "p50": 2000.0, "p90": 2100.0},
            "dur_s": {"p10": 120.0, "p50": 180.0, "p90": 240.0},
            "wh_per_run": 100.04,
            "wh_per_day": 250.0,
        },
        "phase": phase,
        "occurrences": occurrences,
    }


def pending_evidence(state_name: str = "pending") -> dict[str, Any]:
    """The evidence block the collector writes for a state other than ready."""
    return {
        "state": state_name,
        "n_runs": None,
        "heat_counts": None,
        "profile": None,
        "phase": None,
        "occurrences": [],
    }


def candidate_target(
    starts: list[int],
    *,
    order: str = CANDIDATE_ORDER,
    captured_starts: tuple[int, ...] = (),
    heat_counts: list[list[int]] | None = None,
) -> dict[str, Any]:
    """A switched candidate whose detected runs start at ``starts``."""
    occurrences = [occurrence(s) for s in starts] + [
        occurrence(s, captured=True) for s in captured_starts
    ]
    if heat_counts is None:
        heat_counts = heat_grid({(0, 7): len(starts) - len(starts) // 2, (1, 18): len(starts) // 2})
    return {
        "kind": "candidate",
        "order": order,
        "detector": "switched",
        "category": "kettle",
        "category_source": "llm",
        "states": [state()],
        "session": None,
        "evidence": evidence(len(starts), occurrences, heat_counts=heat_counts, phase="l1"),
    }


def program_target(
    starts: list[int],
    *,
    order: str = DEVICE_ORDER,
    captured_starts: tuple[int, ...] = (),
) -> dict[str, Any]:
    """A confirmed program device with a two-stage session template."""
    occurrences = [occurrence(s) for s in starts] + [
        occurrence(s, captured=True) for s in captured_starts
    ]
    return {
        "kind": "device",
        "order": order,
        "detector": "program",
        "category": "washer",
        "category_source": "user",
        "states": [
            state(
                phase_share={"l1": [0.5, 0.6], "l2": [0.1234, 0.2], "l3": [0.0, 0.0]},
            )
        ],
        "session": {
            "energy_wh": box(400.0, 500.0, 600.0),
            "dur_s": box(3000.0, 3600.0, 4200.0),
            "n_segments": box(3.0, 4.0, 5.0),
            "stages": [
                {
                    "level_w": box(1900.0, 2000.0, 2100.0),
                    "entry_w": box(1800.0, 2000.0, 2200.0),
                    "dur_s": box(600.0, 900.0, 1200.0),
                    "optional": False,
                },
                {
                    "level_w": box(100.0, 150.0, 200.0),
                    "entry_w": box(-1900.0, -1850.0, -1800.0),
                    "dur_s": box(300.0, 600.0, 900.0),
                    "optional": True,
                },
            ],
            "terminal_fall_w": box(-210.0, -150.0, -100.0),
        },
        "evidence": evidence(
            len(starts),
            occurrences,
            heat_counts=heat_grid({(2, 14): len(starts)}),
            phase="l2",
        ),
    }


def validation_report() -> dict[str, Any]:
    """A latest-validation job block with a device, a class and a refused session."""
    return {
        "status": "ok",
        "reason": None,
        "devices": [
            {
                "target": DEVICE_ORDER,
                "class": "switched_0.5_1.5kw_1_level",
                "n_events": 12,
                "energy_true_wh": 100.04,
                "energy_est_wh": 112.37,
                "energy_error_pct": 12.34,
                "nde": 0.1423,
                "mae_w": 55.55,
                "bias_pct": 3.33,
                "baseline_energy_error_pct": 40.04,
                "baseline_nde": 0.1489,
                "usable_holdout_days": 5,
                "passes": False,
                "reasons": ["error_above_bar"],
            }
        ],
        "classes": [
            {
                "class": "switched_0.5_1.5kw_1_level",
                "peers": 1,
                "passing": 0,
                "n_events": 12,
                "median_error_pct": 12.34,
                "max_error_pct": 12.34,
                "median_nde": 0.1234,
                "median_mae_w": 55.55,
                "median_baseline_nde": 0.2345,
                "passes": False,
            }
        ],
        "sessions": [
            {
                "target": DEVICE_ORDER,
                "status": "refused",
                "reason": "model_error",
                "energy_error_pct": None,
                "nde": 0.0712,
                "mae_w": 40.06,
                "n_events": 3,
                "usable_holdout_days": 2,
                "passes": False,
                "reasons": ["model_error"],
            }
        ],
    }


def make_context(buffer_path: Path, *, grid_s: int = 30) -> dict[str, Any]:
    return {
        "buffer_path": str(buffer_path),
        "grid_s": grid_s,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
        "metered_channels": [],
        "phase_channels": {},
        "session_windows": [],
    }


def make_job(
    tmp_path: Path,
    *,
    window: bool = False,
    canaries: bool = False,
    days: int = 4,
    tz_name: str | None = "UTC",
    limit_bytes: int = 2 * 1024 * 1024,
    with_buffer: bool = True,
    **overrides: Any,
) -> dict[str, Any]:
    """Write a synth buffer under ``tmp_path`` and return the job over it.

    The job holds a switched candidate and a program device, each with detected
    and captured runs inside the buffer, and a latest validation report. With
    ``canaries`` every ignored field is seeded (``seed_canaries``) and the zone
    is the canary zone. ``with_buffer`` false writes no buffer and gives the job
    no context (no trace is read). ``overrides`` replace top-level job keys.

    Call it once per ``tmp_path``: a second job over the same buffer is
    ``{**job, "targets": [...]}``.
    """
    context = None
    if with_buffer:
        buffer_path = tmp_path / "buffer.sqlite"
        build_buffer(buffer_path, SynthSpec(days=days, kettle_plug=True, seed=7), END_MS)
        context = make_context(buffer_path)
    inside = END_MS - 2 * DAY_MS
    job: dict[str, Any] = {
        "stage_dir": str(tmp_path / "export"),
        "context": context,
        "tz_name": tz_name,
        "limit_bytes": limit_bytes,
        "window": {"enabled": window},
        "targets": [
            candidate_target(
                [inside + i * HOUR_MS for i in range(1, 7)],
                captured_starts=(inside + 8 * HOUR_MS,),
            ),
            program_target(
                [inside + (10 + i) * HOUR_MS for i in range(6)],
                captured_starts=(inside + 17 * HOUR_MS,),
            ),
        ],
        "validation": validation_report(),
    }
    job.update(overrides)
    return seed_canaries(job) if canaries else job


def build_flat_buffer(
    path: Path,
    *,
    first_ms: int,
    values: list[int | None],
    grid_s: int = 30,
    plug_w: int | None = None,
) -> dict[str, int]:
    """A buffer whose one gross channel holds ``values[i]`` at ``first_ms + i * grid_s`` seconds.

    A ``None`` value is a NULL row (a gap). With ``plug_w`` a metered plug channel
    holds that wattage at every step. Returns the channel ids by name. No jitter,
    so a window test can say exactly which sample lands in which block.
    """
    db = BufferDB(str(path))
    db.open()
    specs = [ChannelSpec("sensor.flat_grid", "grid", KIND_GROSS)]
    if plug_w is not None:
        specs.append(ChannelSpec("sensor.flat_plug", ROLE_METERED, KIND_METERED))
    id_map = db.ensure_channels(
        specs, [GrossLayoutEntry("grid", "direct", ("sensor.flat_grid",))]
    )
    ids = {"gross": id_map[("sensor.flat_grid", "grid")]}
    if plug_w is not None:
        ids["plug"] = id_map[("sensor.flat_plug", ROLE_METERED)]
    rows: list[tuple[int, int, int | None]] = []
    for index, value in enumerate(values):
        ts = first_ms + index * grid_s * 1000
        rows.append((ts, ids["gross"], value))
        if plug_w is not None:
            rows.append((ts, ids["plug"], plug_w))
    for start in range(0, len(rows), 20_000):
        db.write_batch(rows[start : start + 20_000])
    db.close_clean()
    return ids


def make_window_job(
    tmp_path: Path,
    values: list[int | None],
    *,
    grid_s: int = 30,
    plug_w: int | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    """A job with the window enabled over a flat buffer that ends at ``END_MS``.

    The latest gross sample is at ``END_MS - grid_s`` seconds, so the window's end
    is exactly ``END_MS``. With ``plug_w`` the plug is a metered channel, so the
    residual is the gross minus ``plug_w``.
    """
    first_ms = END_MS - len(values) * grid_s * 1000
    tmp_path.mkdir(parents=True, exist_ok=True)
    buffer_path = tmp_path / "flat.sqlite"
    ids = build_flat_buffer(
        buffer_path, first_ms=first_ms, values=values, grid_s=grid_s, plug_w=plug_w
    )
    context = make_context(buffer_path, grid_s=grid_s)
    if plug_w is not None:
        context["metered_channels"] = [ids["plug"]]
    return make_job(
        tmp_path, with_buffer=False, window=True, context=context, **overrides
    )


def seed_canaries(job: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of ``job`` with a canary in every field the builder must ignore.

    The seeded keys are not part of the job contract: a builder that copied an
    object instead of listing its keys would carry them into the bytes.
    """
    out = deepcopy(job)
    out["tz_name"] = "Europe/Berlin"
    out["zone"] = "Europe/Berlin"
    out["url"] = "https://canary.example.org/hook"
    out["api_key"] = _TOKEN_LIKE
    out["coordinates"] = "52.5200,13.4050"
    out["hostname"] = "canary-host.lan"
    out["solar_w"] = [7340123, 7340124]
    out["grid_w"] = [7340124, 7340125]
    out["battery_w"] = [7340125, 7340123]
    context = out.get("context")
    if isinstance(context, dict):
        context["session_start"] = "2026-03-04T05:06:07+00:00"
        context["session_label"] = "Canary Kettle Name"
        context["location"] = "52.5200,13.4050"
        context["entity_id"] = "sensor.canary_kettle_power"
        context["relay_entity_id"] = "switch.canary_washer_relay"
    for index, target in enumerate(out["targets"]):
        target["label"] = "canary-label-7f3a"
        target["name"] = "Canary Kettle Name"
        target["entity_id"] = "sensor.canary_kettle_power"
        target["signature_id"] = "canary-sig-0001"
        target["device_uuid"] = "canarydeviceuuid-3f2b8a1c"
        target["provenance"] = {"model": "Canary Model Label", "run_id": "canary-sig-0001"}
        target["exemplars"] = [
            {"start": "2026-03-04T05:06:07+00:00", "w": [7340123, 7340124]}
        ]
        target["time_prior"] = {"tod": [7340123.0, 7340124.0], "tz": "Europe/Berlin"}
        for each in target["states"]:
            each["name"] = "canary-state-name"
            each["label"] = "Canary Model Label"
        if isinstance(target.get("session"), dict):
            target["session"]["name"] = "canary-state-name"
            target["session"]["window"] = {
                "start": "2026-03-04T05:06:07+00:00",
                "end": "2026-01-02T03:04:05Z",
            }
            for stage in target["session"].get("stages") or []:
                stage["name"] = "canary-state-name"
                stage["exemplars"] = [{"entity_id": "sensor.canary_plug_power"}]
        ev = target["evidence"]
        ev["window"] = {"start_ms": CANARY_START_MS, "end_ms": CANARY_START_MS + 999_000}
        ev["first_ms"] = CANARY_START_MS
        ev["last_ms"] = CANARY_START_MS + 1
        ev["computed_at"] = "2026-01-02T03:04:05Z"
        ev["heat"] = {"tz": "Europe/Berlin", "counts": ev.get("heat_counts")}
        for occ in ev["occurrences"]:
            occ["label"] = "canary-label-7f3a"
            occ["day"] = "2026-03-04"
            occ["phase"] = "l1"
        if index == 0:
            # a sentinel epoch start before the buffer: its hour is used, its value never shown
            ev["occurrences"].append(occurrence(CANARY_START_MS))
    validation = out.get("validation")
    if isinstance(validation, dict):
        validation["plug_classes"] = {"sensor.canary_plug_power": "canary-label-7f3a"}
        validation["skipped_competitors"] = ["sensor.canary_kettle_power"]
        validation["computed_at"] = "2026-01-02T03:04:05Z"
        validation["holdout_start"] = "2026-03-04"
        for item in validation["devices"] + validation["sessions"]:
            item["entity_id"] = "sensor.canary_plug_power"
            item["name"] = "Canary Kettle Name"
            item["signature_id"] = "canary-sig-0001"
            item["device_uuid"] = "canarydeviceuuid-3f2b8a1c"
    return out
