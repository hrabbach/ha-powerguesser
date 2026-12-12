"""Stage contract and live parity for the back-fill (Phase 15, Plan 15-07).

Pins the worker stage "backfill" (Plan 15-01's contract): its output keys and
preview.json shape, one progress line per local day of the window, determinism
and chunk invariance, and that the replayed energy equals a live-style detector
run (including an open candidate-target session, D-20). Engine-level and
in-process; no HA is needed to run a stage.
"""

from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pytest

from custom_components.powerguesser.engine.backfill import (
    covered_mask,
    hour_bins,
    replay_target_energy,
    zero_based_rows,
)
from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_SESSION,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
)
from custom_components.powerguesser.engine.detect.online import OnlineDetector, compile_model
from custom_components.powerguesser.engine.detect.stream import GridResampler
from custom_components.powerguesser.engine.learning import worker
from custom_components.powerguesser.engine.learning.series import load_residual
from tests.fixtures.detect_traces import add_run, grid_trace, switched_artefact
from tests.fixtures.learning.synth import SynthSpec, build_buffer, utc_day_bounds

DAY_MS = 86_400_000
HOUR_MS = 3_600_000
STEP_MS = 30_000
STEPS_PER_HOUR = 120
KETTLE_UUID = "kettle"
# 2026-06-08T00:00:00Z (a UTC midnight) is the synth buffer's end.
END_MS = int(datetime(2026, 6, 8, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)


def _kettle_artefact() -> dict:
    return switched_artefact(
        KETTLE_UUID,
        rise=(1800.0, 2000.0, 2200.0),
        fall=(-2200.0, -2000.0, -1800.0),
        plateau=(1800.0, 2000.0, 2200.0),
        dur=(120.0, 180.0, 300.0),
    )


def _build_buffer(tmp_path: Path, *, days: int = 4):
    buffer_path = tmp_path / "buffer.sqlite"
    build_buffer(buffer_path, SynthSpec(days=days, kettle_plug=True, seed=7), END_MS)
    return buffer_path, utc_day_bounds(END_MS, days)


def _job(
    buffer_path: Path,
    bounds: list[int],
    tmp_path: Path,
    *,
    window_end_index: int = 3,
    tz_name: str = "UTC",
    session_windows: list[dict] | None = None,
    stage_name: str = "stage",
) -> dict:
    return {
        "buffer_path": str(buffer_path),
        "stage_dir": str(tmp_path / stage_name),
        "grid_s": 30,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
        "metered_channels": [],
        "phase_channels": {},
        "session_windows": session_windows or [],
        "target": KETTLE_UUID,
        "actives": [{"key": KETTLE_UUID, "artefact": _kettle_artefact()}],
        "threshold_w": 120.0,
        "start_ms": bounds[0],
        "end_ms": bounds[window_end_index],
        "tz_name": tz_name,
    }


def _progress_lines(out: str) -> list[dict]:
    events = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("event") == "progress" and ev.get("step") == "day":
            events.append(ev)
    return events


# -- stage contract ----------------------------------------------------------


def test_stage_contract(tmp_path: Path) -> None:
    """STAGES, stage_outputs, required outputs and the preview.json key set."""
    # Phase 16 appends bundle after backfill; tests/engine/export/test_bundle_stage.py
    # pins the tail of STAGES.
    assert "backfill" in worker.STAGES
    out = worker.stage_outputs(
        "backfill", {"stage_dir": "d", "preview": "p", "row_count": 3, "extra": 1}
    )
    assert set(out) == {"stage_dir", "preview", "row_count"}
    assert out["row_count"] == 3

    from custom_components.powerguesser import learning

    assert learning._REQUIRED_STAGE_OUTPUTS["backfill"] == ("preview", "row_count")

    buffer_path, bounds = _build_buffer(tmp_path)
    job = _job(buffer_path, bounds, tmp_path)
    result = worker.backfill(job)
    assert set(result) == {"stage_dir", "preview", "row_count"}

    preview = json.loads(Path(result["preview"]).read_text())
    assert set(preview) == {
        "target",
        "start_ms",
        "end_ms",
        "grid_s",
        "threshold_w",
        "coverage_min",
        "rows",
        "shift_kwh",
        "row_count",
        "skipped_hours",
        "days",
    }
    assert preview["target"] == KETTLE_UUID
    assert all(row[0] < preview["end_ms"] for row in preview["rows"])
    assert preview["row_count"] == len(preview["rows"])
    if preview["rows"]:
        assert preview["shift_kwh"] == preview["rows"][-1][2]
    else:
        assert preview["shift_kwh"] == 0.0


def test_stage_progress_per_local_day(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """One progress line per local day of the window; load_residual runs once."""
    buffer_path, bounds = _build_buffer(tmp_path)

    calls: list[int] = []
    real = worker.load_residual

    def spy(*args, **kwargs):  # type: ignore[no-untyped-def]
        calls.append(1)
        return real(*args, **kwargs)

    # the spy patches worker.load_residual, the name the stage imported directly
    monkeypatch.setattr(worker, "load_residual", spy)

    utc_job = _job(buffer_path, bounds, tmp_path, window_end_index=3, tz_name="UTC")
    worker.backfill(utc_job)
    utc_prog = _progress_lines(capsys.readouterr().out)
    assert len(utc_prog) == 3
    assert [p["i"] for p in utc_prog] == [1, 2, 3]
    assert all(p["n"] == 3 for p in utc_prog)
    assert len(calls) == 1

    calls.clear()
    berlin_job = _job(
        buffer_path, bounds, tmp_path, window_end_index=3, tz_name="Europe/Berlin"
    )
    worker.backfill(berlin_job)
    berlin_prog = _progress_lines(capsys.readouterr().out)
    assert len(berlin_prog) == 4
    assert [p["i"] for p in berlin_prog] == [1, 2, 3, 4]
    assert all(p["n"] == 4 for p in berlin_prog)
    assert len(calls) == 1


def test_stage_deterministic(tmp_path: Path) -> None:
    """Two runs of a job are byte-identical; a tombstones key changes nothing."""
    buffer_path, bounds = _build_buffer(tmp_path)
    job = _job(buffer_path, bounds, tmp_path)
    preview_path = tmp_path / "stage" / "preview.json"

    worker.backfill(job)
    first = preview_path.read_bytes()
    worker.backfill(job)
    assert preview_path.read_bytes() == first

    job_with_tombstones = {**job, "tombstones": {"dev-x": [1, 2, 3]}}
    worker.backfill(job_with_tombstones)
    assert preview_path.read_bytes() == first


def test_chunk_invariance() -> None:
    """Day slices replay to the same per-step energy as one slice; on_day per slice."""
    n = 4 * STEPS_PER_HOUR
    residual = grid_trace(n, base_w=250.0, noise_w=5.0, seed=3)
    add_run(residual, 10, 60, 900.0)
    ts = np.arange(n, dtype=np.int64) * STEP_MS
    actives = [
        ("dev-a", switched_artefact("dev-a", rise=(800.0, 900.0, 1000.0), plateau=(800.0, 900.0, 1000.0)))
    ]
    day_slices = [(0, n // 4), (n // 4, n // 2), (n // 2, 3 * n // 4), (3 * n // 4, n)]
    seen: list[tuple[int, int]] = []

    chunked = replay_target_energy(
        actives,
        residual,
        ts,
        target="dev-a",
        grid_s=30,
        threshold_w=120.0,
        suppress_alignment=False,
        phases=None,
        day_slices=day_slices,
        on_day=lambda i, nn: seen.append((i, nn)),
    )
    single = replay_target_energy(
        actives,
        residual,
        ts,
        target="dev-a",
        grid_s=30,
        threshold_w=120.0,
        suppress_alignment=False,
        phases=None,
        day_slices=[(0, n)],
        on_day=None,
    )
    assert np.array_equal(chunked, single)
    assert seen == [(1, 4), (2, 4), (3, 4), (4, 4)]


# -- live parity -------------------------------------------------------------


def _hour_ms(year: int, month: int, day: int, hour: int = 0) -> int:
    return int(datetime(year, month, day, hour, tzinfo=timezone.utc).timestamp() * 1000)


def _write_channels(path: Path, channels, layout, rows) -> dict:
    """Write a minimal buffer from raw rows (ts, entity_id, value | None)."""
    db = BufferDB(str(path))
    db.open()
    specs = [ChannelSpec(e, r, k) for (e, r, k) in channels]
    lay = [GrossLayoutEntry(role, transform, tuple(ents)) for (role, transform, ents) in layout]
    id_map = db.ensure_channels(specs, lay)
    role_of = {e: r for (e, r, _) in channels}
    db_rows = [
        (int(ts), id_map[(e, role_of[e])], None if w is None else int(round(w)))
        for (ts, e, w) in rows
    ]
    db_rows.sort(key=lambda r: r[0])
    for i in range(0, len(db_rows), 20_000):
        db.write_batch(db_rows[i : i + 20_000])
    db.close_clean()
    return id_map


def _live_style_hourly(
    actives,
    residual: np.ndarray,
    start_ms: int,
    *,
    target: str,
    threshold_w: float,
    suppress_alignment: bool = True,
    phases=None,
) -> dict[int, float]:
    """Sum the target's positive energy_wh_delta per UTC hour via GridResampler + OnlineDetector.

    This is the live path: every grid sample is pushed at its epoch-second
    timestamp, drained, and stepped into one detector built from
    compile_model(key, artefact) in the given order (the detector re-sorts by
    key), with the live threshold passed explicitly and no final flush.
    """
    grid_s = 30
    resampler = GridResampler(grid_s)
    n = len(residual)
    for i in range(n):
        ph = None
        if phases is not None:
            ph = tuple(float(phases[k][i]) for k in ("l1", "l2", "l3"))
        resampler.push((start_ms + i * STEP_MS) / 1000.0, float(residual[i]), ph)
    last_s = (start_ms + (n - 1) * STEP_MS) / 1000.0
    models = [compile_model(str(k), a) for k, a in actives]
    detector = OnlineDetector(
        models, grid_s=grid_s, threshold_w=threshold_w, suppress_alignment=suppress_alignment
    )
    per_hour: dict[int, float] = {}
    for gp in resampler.drain(last_s):
        result = detector.step(gp.grid_ts, gp.value, gp.phases)
        energy = float(result.energy_wh_delta.get(target, 0.0))
        if energy > 0.0:
            hour = int(round(gp.grid_ts * 1000)) // HOUR_MS
            per_hour[hour] = per_hour.get(hour, 0.0) + energy
    return per_hour


def _stage_hourly(step_energy: np.ndarray, ts: np.ndarray) -> dict[int, float]:
    per_hour: dict[int, float] = {}
    for i, energy in enumerate(step_energy):
        if energy > 0.0:
            hour = int(ts[i]) // HOUR_MS
            per_hour[hour] = per_hour.get(hour, 0.0) + float(energy)
    return per_hour


def test_parity_live_style_reference() -> None:
    """Replayed target energy equals a live-style detector; the other never leaks in."""
    n = 4 * STEPS_PER_HOUR
    residual = grid_trace(n, base_w=250.0, noise_w=8.0, seed=5)
    add_run(residual, 10, 40, 800.0)  # dev-a run
    add_run(residual, 25, 40, 1500.0)  # dev-b run, overlapping dev-a
    start_ms = _hour_ms(2026, 6, 1)
    ts = np.arange(n, dtype=np.int64) * STEP_MS + start_ms
    actives = [
        ("dev-a", switched_artefact("dev-a", rise=(700.0, 800.0, 900.0), plateau=(700.0, 800.0, 900.0), dur=(600.0, 1500.0, 4000.0))),
        ("dev-b", switched_artefact("dev-b", rise=(1400.0, 1500.0, 1600.0), plateau=(1400.0, 1500.0, 1600.0), dur=(600.0, 1500.0, 4000.0))),
    ]
    step_energy = replay_target_energy(
        actives,
        residual,
        ts,
        target="dev-a",
        grid_s=30,
        threshold_w=120.0,
        suppress_alignment=True,
        phases=None,
        day_slices=[(0, n)],
        on_day=None,
    )
    stage = _stage_hourly(step_energy, ts)
    reference = _live_style_hourly(actives, residual, start_ms, target="dev-a", threshold_w=120.0)

    assert set(stage) == set(reference)
    for hour in stage:
        assert stage[hour] == pytest.approx(reference[hour], abs=1e-9)

    # D-04: the other device's energy never lands in the target's hours.
    other = _live_style_hourly(actives, residual, start_ms, target="dev-b", threshold_w=120.0)
    assert any(
        abs(stage.get(h, 0.0) - other.get(h, 0.0)) > 1e-9
        for h in set(stage) | set(other)
    )


def test_parity_threshold_rule(tmp_path: Path) -> None:
    """A missing edge_threshold_w makes the live threshold 120.0, not replay_online's."""
    start_ms = _hour_ms(2026, 6, 1)
    n = 3 * STEPS_PER_HOUR
    grid = np.full(n, 100.0)
    grid[130:140] += 160.0  # a 160 W run in hour 1
    rows = [(start_ms + i * STEP_MS, "sensor.grid_power", grid[i]) for i in range(n)]
    rows.append((start_ms, "sensor.solar_power", 0.0))
    rows.append((start_ms, "sensor.battery_power", 0.0))
    _write_channels(
        tmp_path / "buffer.sqlite",
        [
            ("sensor.grid_power", "grid", KIND_GROSS),
            ("sensor.solar_power", "solar", KIND_GROSS),
            ("sensor.battery_power", "battery", KIND_GROSS),
        ],
        [
            ("grid", "direct", ("sensor.grid_power",)),
            ("solar", "direct", ("sensor.solar_power",)),
            ("battery", "direct", ("sensor.battery_power",)),
        ],
        rows,
    )
    art_target = switched_artefact(
        "target",
        rise=(130.0, 160.0, 190.0),
        fall=(-190.0, -160.0, -130.0),
        plateau=(130.0, 160.0, 190.0),
        dur=(60.0, 180.0, 600.0),
        threshold_w=200.0,
    )
    art_other = switched_artefact(
        "other", rise=(4800.0, 5000.0, 5200.0), plateau=(4800.0, 5000.0, 5200.0)
    )
    art_other["extraction"].pop("edge_threshold_w", None)

    from custom_components.powerguesser.engine.learning.episodes import MIN_EDGE_W

    live_threshold = max(MIN_EDGE_W, min([200.0, 0.0]))  # missing counts as 0.0
    replay_threshold = max(MIN_EDGE_W, min([200.0]))  # replay_online drops it
    assert live_threshold == 120.0
    assert replay_threshold == 200.0

    def _run(threshold: float) -> dict:
        job = {
            "buffer_path": str(tmp_path / "buffer.sqlite"),
            "stage_dir": str(tmp_path / f"stage-{threshold}"),
            "grid_s": 30,
            "enabled_event_types": ["step", "cycle_shape", "continuous"],
            "metered_channels": [],
            "phase_channels": {},
            "session_windows": [],
            "target": "target",
            "actives": [
                {"key": "other", "artefact": art_other},
                {"key": "target", "artefact": art_target},
            ],
            "threshold_w": threshold,
            "start_ms": start_ms,
            "end_ms": start_ms + 3 * HOUR_MS,
            "tz_name": "UTC",
        }
        return json.loads(Path(worker.backfill(job)["preview"]).read_text())

    live = _run(live_threshold)
    assert live["threshold_w"] == 120.0
    alt = _run(replay_threshold)
    assert live["shift_kwh"] != alt["shift_kwh"]
    assert alt["shift_kwh"] == 0.0


def test_parity_open_candidate_session(tmp_path: Path) -> None:
    """D-20: an open candidate-target session window is subtracted as live did (SC4)."""
    start = _hour_ms(2026, 6, 1)
    end = start + 6 * HOUR_MS
    n = 6 * STEPS_PER_HOUR
    grid_ms = start + np.arange(n, dtype=np.int64) * STEP_MS
    runs = [
        (start + HOUR_MS + 10 * 60_000, start + HOUR_MS + 13 * 60_000),  # 01:10
        (start + 3 * HOUR_MS + 20 * 60_000, start + 3 * HOUR_MS + 23 * 60_000),  # 03:20
        (start + 4 * HOUR_MS + 40 * 60_000, start + 4 * HOUR_MS + 43 * 60_000),  # 04:40
    ]
    kettle = np.zeros(n)
    for run_start, run_end in runs:
        kettle[(grid_ms >= run_start) & (grid_ms < run_end)] = 2000.0
    grid = 100.0 + kettle

    rows = [(int(grid_ms[i]), "sensor.grid_power", grid[i]) for i in range(n)]
    rows += [(int(grid_ms[i]), "sensor.kettle_session_power", kettle[i]) for i in range(n)]
    rows.append((start, "sensor.solar_power", 0.0))
    rows.append((start, "sensor.battery_power", 0.0))
    buffer_path = tmp_path / "buffer.sqlite"
    id_map = _write_channels(
        buffer_path,
        [
            ("sensor.grid_power", "grid", KIND_GROSS),
            ("sensor.solar_power", "solar", KIND_GROSS),
            ("sensor.battery_power", "battery", KIND_GROSS),
            ("sensor.kettle_session_power", "session", KIND_SESSION),
        ],
        [
            ("grid", "direct", ("sensor.grid_power",)),
            ("solar", "direct", ("sensor.solar_power",)),
            ("battery", "direct", ("sensor.battery_power",)),
        ],
        rows,
    )
    session_id = id_map[("sensor.kettle_session_power", "session")]

    h = start + 3 * HOUR_MS  # 03:00 UTC, no kettle run in [02:00, 03:00)
    artefact = _kettle_artefact()
    actives = [{"key": KETTLE_UUID, "artefact": artefact}]

    def _job(session_windows: list[dict]) -> dict:
        return {
            "buffer_path": str(buffer_path),
            "stage_dir": str(tmp_path / f"stage-{len(session_windows)}"),
            "grid_s": 30,
            "enabled_event_types": ["step", "cycle_shape", "continuous"],
            "metered_channels": [],
            "phase_channels": {},
            "session_windows": session_windows,
            "target": KETTLE_UUID,
            "actives": actives,
            "threshold_w": 120.0,
            "start_ms": start,
            "end_ms": end,
            "tz_name": "UTC",
        }

    windowed = [{"channel": session_id, "start_ms": h, "end_ms": end}]
    with_window = json.loads(
        Path(worker.backfill(_job(windowed))["preview"]).read_text()
    )
    without_window = json.loads(
        Path(worker.backfill(_job([]))["preview"]).read_text()
    )

    # Reference = the residual live saw: the full residual minus the session plug
    # inside the window only (NaN counted as 0 W), as _publish_current_state merged
    # the candidate-target plug into the metered values (D-25).
    full = load_residual(str(buffer_path), start, end, STEP_MS, [], {})
    session_plug = np.full(n, np.nan)
    in_window = (grid_ms >= h) & (grid_ms < end)
    session_plug[in_window] = kettle[in_window]
    reference_residual = full.residual - np.where(np.isnan(session_plug), 0.0, session_plug)
    covered = covered_mask(reference_residual, None)
    step_energy = replay_target_energy(
        [(KETTLE_UUID, artefact)],
        reference_residual,
        grid_ms,
        target=KETTLE_UUID,
        grid_s=30,
        threshold_w=120.0,
        suppress_alignment=True,
        phases=None,
        day_slices=[(0, n)],
        on_day=None,
    )
    reference_rows, _ = zero_based_rows(
        hour_bins(grid_ms, step_energy, covered, coverage_min=0.9)
    )
    assert with_window["rows"] == [list(r) for r in reference_rows]

    # The same job without the window differs inside it and matches before it.
    win_kwh = {r[0]: r[1] for r in with_window["rows"]}
    no_kwh = {r[0]: r[1] for r in without_window["rows"]}
    before = {s: k for s, k in win_kwh.items() if s + HOUR_MS <= h}
    before_no = {s: k for s, k in no_kwh.items() if s + HOUR_MS <= h}
    assert before == before_no
    assert any(
        win_kwh.get(s) != no_kwh.get(s) for s in set(win_kwh) | set(no_kwh) if s >= h
    )


# -- NaN and NULL handling ---------------------------------------------------


def test_nan_steps_book_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """NaN steps book no energy and the detector is never rebuilt (D-13)."""
    import custom_components.powerguesser.engine.backfill as backfill_module

    n = 3 * STEPS_PER_HOUR
    residual = grid_trace(n, base_w=250.0, noise_w=5.0, seed=9)
    add_run(residual, 5, 200, 1000.0)
    residual[100:110] = np.nan  # a NaN run inside the ON period
    ts = np.arange(n, dtype=np.int64) * STEP_MS
    actives = [
        ("d", switched_artefact("d", rise=(900.0, 1000.0, 1100.0), plateau=(900.0, 1000.0, 1100.0), dur=(600.0, 6000.0, 9000.0)))
    ]

    made: list[int] = []
    real = backfill_module.OnlineDetector

    class _Counting(real):  # type: ignore[misc, valid-type]
        def __init__(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            made.append(1)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(backfill_module, "OnlineDetector", _Counting)
    energy = backfill_module.replay_target_energy(
        actives,
        residual,
        ts,
        target="d",
        grid_s=30,
        threshold_w=120.0,
        suppress_alignment=True,
        phases=None,
        day_slices=[(0, n)],
        on_day=None,
    )
    assert len(made) == 1  # one detector for the whole run, no reset
    assert np.all(energy[100:110] == 0.0)


def test_solar_null_not_a_gap(tmp_path: Path) -> None:
    """A NULL solar row maps to 0 W, so those hours are fully covered, not gaps."""
    start = _hour_ms(2026, 6, 1)
    n = 3 * STEPS_PER_HOUR
    grid_ms = start + np.arange(n, dtype=np.int64) * STEP_MS
    rows = [(int(grid_ms[i]), "sensor.grid_power", 100.0) for i in range(n)]
    # a NULL solar run covering most of hour 1
    rows += [(int(grid_ms[i]), "sensor.solar_power", None if 130 <= i < 150 else 0.0) for i in range(n)]
    rows.append((start, "sensor.battery_power", 0.0))
    buffer_path = tmp_path / "buffer.sqlite"
    _write_channels(
        buffer_path,
        [
            ("sensor.grid_power", "grid", KIND_GROSS),
            ("sensor.solar_power", "solar", KIND_GROSS),
            ("sensor.battery_power", "battery", KIND_GROSS),
        ],
        [
            ("grid", "direct", ("sensor.grid_power",)),
            ("solar", "direct", ("sensor.solar_power",)),
            ("battery", "direct", ("sensor.battery_power",)),
        ],
        rows,
    )
    series = load_residual(str(buffer_path), start, start + n * STEP_MS, STEP_MS, [], {})
    covered = covered_mask(series.residual, None)
    assert covered.all()  # a solar NULL is 0 W, never a gap
    bins = hour_bins(grid_ms, np.zeros(n), covered, coverage_min=0.9)
    assert all(b.kept for b in bins)


def test_grid_null_is_a_gap(tmp_path: Path) -> None:
    """A NULL grid run makes those steps a gap, so the hour is skipped."""
    start = _hour_ms(2026, 6, 1)
    n = 3 * STEPS_PER_HOUR
    grid_ms = start + np.arange(n, dtype=np.int64) * STEP_MS
    rows = [
        (int(grid_ms[i]), "sensor.grid_power", None if 130 <= i < 150 else 100.0)
        for i in range(n)
    ]
    rows.append((start, "sensor.solar_power", 0.0))
    rows.append((start, "sensor.battery_power", 0.0))
    buffer_path = tmp_path / "buffer.sqlite"
    _write_channels(
        buffer_path,
        [
            ("sensor.grid_power", "grid", KIND_GROSS),
            ("sensor.solar_power", "solar", KIND_GROSS),
            ("sensor.battery_power", "battery", KIND_GROSS),
        ],
        [
            ("grid", "direct", ("sensor.grid_power",)),
            ("solar", "direct", ("sensor.solar_power",)),
            ("battery", "direct", ("sensor.battery_power",)),
        ],
        rows,
    )
    series = load_residual(str(buffer_path), start, start + n * STEP_MS, STEP_MS, [], {})
    covered = covered_mask(series.residual, None)
    assert not covered[135]  # inside the NULL grid run
    assert covered[0]
    bins = hour_bins(grid_ms, np.zeros(n), covered, coverage_min=0.9)
    interior = bins[1]  # hour 1 holds the NULL run
    assert interior.finite < interior.expected
    assert interior.kept is False
