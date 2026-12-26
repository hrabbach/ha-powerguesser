"""Engine tests for the capture snap oracle and the live/retro search ranges.

Plan 08-03 Task 2. The oracle test proves the snap met the roadmap bar on
synthetic kettle runs (rise/fall within one grid step of truth for >= 98 % of
runs at the default margin); the non-default test proves the D-09 tuning path is
live (a 60 s margin misses a run the 120 s default snaps).
"""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_PHASE,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
)
from custom_components.powerguesser.engine.capture import snap
from custom_components.powerguesser.engine.capture.config import CaptureConfig
from custom_components.powerguesser.engine.learning import episodes
from custom_components.powerguesser.engine.learning.series import load_residual
from tests.fixtures.learning.synth import (
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_L1,
    ENTITY_L2,
    ENTITY_L3,
    ENTITY_SOLAR,
    SynthSpec,
    build_buffer,
)

END_MS = 1_700_000_000_000
GRID_S = 30
TOL_MS = GRID_S * 1000 + 3000


def _context(buffer_path: str, grid_s: int = GRID_S) -> dict:
    return {
        "buffer_path": buffer_path,
        "grid_s": grid_s,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
        "metered_channels": [],
        "phase_channels": {},
        "session_windows": [],
        "tz_name": "UTC",
    }


def test_snap_oracle_on_synthetic_kettle_runs(tmp_path: Path) -> None:
    """Jittered user windows snap rise and fall within one grid step for >= 98 % of runs."""
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=10, interval_s=(30.0, 30.0)), END_MS)
    context = _context(path)
    rng = np.random.default_rng(8)

    snapped = 0
    none_count = 0
    total = 0
    misses: list[str] = []
    for on_ms, off_ms in data.kettle_runs:
        start_ms = int(on_ms + rng.uniform(-60, 60) * 1000)
        end_ms = int(off_ms + rng.uniform(-60, 60) * 1000)
        rise_range, fall_range = snap.retro_ranges(start_ms, end_ms)
        out = snap.snap_run(
            context,
            rise_range_ms=rise_range,
            fall_range_ms=fall_range,
            ref_start_ms=start_ms,
            ref_end_ms=end_ms,
        )
        res = out["result"]
        total += 1
        if res["verdict"] == "none":
            none_count += 1
            misses.append(f"none on={on_ms} off={off_ms}")
            continue
        if (
            abs(res["rise_ms"] - on_ms) <= TOL_MS
            and abs(res["fall_ms"] - off_ms) <= TOL_MS
        ):
            snapped += 1
        else:
            misses.append(
                f"off-by rise={res['rise_ms'] - on_ms} fall={res['fall_ms'] - off_ms} "
                f"verdict={res['verdict']} on={on_ms}"
            )

    fraction = snapped / total if total else 0.0
    assert fraction >= 0.98, (
        f"snapped fraction {fraction:.3f} ({snapped}/{total}); misses={misses}"
    )
    assert none_count == 0, f"{none_count} of {total} windows returned none: {misses}"


def test_non_default_config_changes_outcome(tmp_path: Path) -> None:
    """A 60 s margin misses a run the 120 s default snaps (the tuning path is live).

    The window starts 90 s after the run's snapped rise: the rise is searched
    from start - margin on (GitHub #5, owner decision B), so the 120 s default
    still reaches it and a 60 s margin does not.
    """
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=6, interval_s=(30.0, 30.0)), END_MS)
    context = _context(path)
    on_ms, off_ms = data.kettle_runs[-2]

    probe = _snap_window(path, on_ms, off_ms)["result"]
    assert probe["verdict"] != "none", probe
    snapped_rise_ms = probe["rise_ms"]
    start_ms = snapped_rise_ms + 90_000
    end_ms = off_ms + 30_000

    rise_range, fall_range = snap.retro_ranges(start_ms, end_ms)
    default_out = snap.snap_run(
        context,
        rise_range_ms=rise_range,
        fall_range_ms=fall_range,
        ref_start_ms=start_ms,
        ref_end_ms=end_ms,
    )
    assert default_out["result"]["verdict"] != "none"
    assert default_out["result"]["rise_ms"] == snapped_rise_ms
    assert abs(default_out["result"]["rise_ms"] - on_ms) <= TOL_MS

    tight = CaptureConfig(snap_margin_s=60)
    tight_rise, tight_fall = snap.retro_ranges(start_ms, end_ms, tight)
    tight_out = snap.snap_run(
        context,
        rise_range_ms=tight_rise,
        fall_range_ms=tight_fall,
        ref_start_ms=start_ms,
        ref_end_ms=end_ms,
        config=tight,
    )
    assert tight_out["result"]["verdict"] == "none"


# --- the retro snap searches the whole window (GitHub #5, owner decision B) ----


def _isolated_run(
    runs: list[tuple[int, int]], first_ms: int, clearance_ms: int
) -> tuple[int, int]:
    """The latest kettle run after ``first_ms`` with no other run within ``clearance_ms``."""
    for k in range(len(runs) - 2, 0, -1):
        on_ms, off_ms = runs[k]
        if on_ms < first_ms:
            break
        if on_ms - runs[k - 1][1] >= clearance_ms and runs[k + 1][0] - off_ms >= clearance_ms:
            return on_ms, off_ms
    raise AssertionError("no isolated kettle run in the synthetic buffer")


def _add_grid_load(path: str, ch: int, lo_ms: int, hi_ms: int, watts: int) -> None:
    """Add ``watts`` to every real grid reading in [lo_ms, hi_ms) (an extra load)."""
    conn = sqlite3.connect(path)
    conn.execute(
        "UPDATE samples SET w = w + ? WHERE ch = ? AND ts >= ? AND ts < ? AND w IS NOT NULL",
        (watts, ch, lo_ms, hi_ms),
    )
    conn.commit()
    conn.close()


def _snap_range_window(
    path: str,
    start_ms: int,
    end_ms: int,
    ranges: tuple[tuple[int, int], tuple[int, int]] | None = None,
) -> dict:
    """Snap the retro window [start_ms, end_ms] through retro_ranges (or given ranges)."""
    rise_range, fall_range = ranges or snap.retro_ranges(start_ms, end_ms)
    return snap.snap_run(
        _context(path),
        rise_range_ms=rise_range,
        fall_range_ms=fall_range,
        ref_start_ms=start_ms,
        ref_end_ms=end_ms,
    )


def test_retro_ranges_span_the_whole_window() -> None:
    """The rise is searched in [start - margin, end], the fall in [start, end + margin]."""
    start_ms, end_ms = 1_000_000, 2_000_000
    assert snap.retro_ranges(start_ms, end_ms) == (
        (start_ms - 120_000, end_ms),
        (start_ms, end_ms + 120_000),
    )
    tight = CaptureConfig(snap_margin_s=60)
    assert snap.retro_ranges(start_ms, end_ms, tight) == (
        (start_ms - 60_000, end_ms),
        (start_ms, end_ms + 60_000),
    )


def test_wide_window_with_the_steps_well_inside_snaps_clean(tmp_path: Path) -> None:
    """GitHub #5, the reporter's dishwasher: a window drawn loosely around a run snaps it.

    Window 18:42:30-18:58:00, the 2 kW heating step at 18:45:11 (161 s after the
    start) and its switch-off at 18:53:48 (252 s before the end); the programme
    itself (+300 W here) starts at the window start and runs on past the end.
    With the rise searched only within 2 min of the start and the fall within
    2 min of the end, the heating pair was never a candidate and the programme's
    own rise made it none / no_off_edge with no trace.
    """
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(
        path, SynthSpec(days=3, interval_s=(30.0, 30.0), kettle_s=517), END_MS
    )
    grid_ch = data.channel_ids[ENTITY_GRID]
    on_ms, off_ms = _isolated_run(
        data.kettle_runs, END_MS - 2 * 86_400_000 + 3_600_000, 45 * 60_000
    )
    start_ms, end_ms = on_ms - 161_000, off_ms + 252_000
    _add_grid_load(path, grid_ch, start_ms, off_ms + 30 * 60_000, 300)

    out = _snap_range_window(path, start_ms, end_ms)
    res = out["result"]
    assert res["verdict"] == "clean", (res["verdict"], res["reason_code"], res["quality_flags"])
    assert res["reason_code"] is None
    assert abs(res["rise_ms"] - on_ms) <= TOL_MS, res
    assert abs(res["fall_ms"] - off_ms) <= TOL_MS, res
    assert abs(res["step_w"] - 2000.0) <= 0.1 * 2000.0, res
    assert out["trace"] is not None and out["features"] is not None


@pytest.mark.parametrize(
    ("lead_s", "trail_s"),
    [(30, 30), (100, 100), (-60, -60)],
    ids=["snug", "100s_loose", "60s_inside"],
)
def test_tight_window_snaps_as_with_the_old_ranges(
    tmp_path: Path, lead_s: int, trail_s: int
) -> None:
    """A window within 2 min of an isolated run's steps snaps exactly as before B
    (rise and fall each searched within +-SNAP_MARGIN_S of the window bound)."""
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=3, interval_s=(30.0, 30.0)), END_MS)
    on_ms, off_ms = _isolated_run(
        data.kettle_runs, END_MS - 2 * 86_400_000 + 3_600_000, 30 * 60_000
    )
    start_ms, end_ms = on_ms - lead_s * 1000, off_ms + trail_s * 1000
    margin = 120_000
    old_ranges = (
        (start_ms - margin, start_ms + margin),
        (end_ms - margin, end_ms + margin),
    )

    new = _snap_range_window(path, start_ms, end_ms)
    old = _snap_range_window(path, start_ms, end_ms, old_ranges)
    assert new["result"]["verdict"] == "clean", new["result"]
    assert abs(new["result"]["rise_ms"] - on_ms) <= TOL_MS
    assert abs(new["result"]["fall_ms"] - off_ms) <= TOL_MS
    assert new == old


def test_wide_window_with_two_equal_runs_is_ambiguous(tmp_path: Path) -> None:
    """A window drawn across two equal runs is ambiguous, not silently one of them.

    Both pairs lie inside the window, each one's rise or fall far from its bound,
    so their scores tie and the verdict is ambiguous with both as candidates (the
    old +-2 min ranges held neither pair: none / no_off_edge).
    """
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=3, interval_s=(30.0, 30.0)), END_MS)
    grid_ch = data.channel_ids[ENTITY_GRID]
    on_ms, off_ms = _isolated_run(
        data.kettle_runs, END_MS - 2 * 86_400_000 + 3_600_000, 45 * 60_000
    )
    second_on, second_off = off_ms + 600_000, off_ms + 780_000
    _add_grid_load(path, grid_ch, second_on, second_off, 2000)
    start_ms, end_ms = on_ms - 30_000, second_off + 30_000

    res = _snap_range_window(path, start_ms, end_ms)["result"]
    assert res["verdict"] == "ambiguous", (res["verdict"], res["reason_code"], res["candidates"])
    rises = sorted(c["rise_ms"] for c in res["candidates"])
    assert len(rises) == 2, res["candidates"]
    assert abs(rises[0] - on_ms) <= TOL_MS and abs(rises[1] - second_on) <= TOL_MS


# --- DST-safe local-day bounds (CAP-01) ------------------------------------


def test_day_bounds_advance_by_calendar_across_dst() -> None:
    """Local midnights step by calendar date: exactly one per day across a DST change.

    The previous +86400 s advance re-snapped into the same local day on the
    autumn fall-back and emitted a duplicate midnight, shifting every later day
    index (wrong weekday/hour features) for any capture crossing the change.
    """
    tz = ZoneInfo("Europe/Berlin")

    def _utc_ms(y: int, m: int, d: int, h: int) -> int:
        return int(datetime(y, m, d, h, tzinfo=timezone.utc).timestamp() * 1000)

    for start, end, dst_hours in (
        ((2026, 10, 21, 12), (2026, 10, 29, 12), 25.0),  # Oct 25 autumn fall-back
        ((2026, 3, 26, 12), (2026, 4, 3, 12), 23.0),  # Mar 29 spring-forward
    ):
        bounds, first_weekday = snap._day_bounds_ms(
            _utc_ms(*start), _utc_ms(*end), "Europe/Berlin"
        )
        assert all(a < b for a, b in zip(bounds, bounds[1:]))  # strictly increasing
        local = [datetime.fromtimestamp(b / 1000, tz=tz) for b in bounds]
        assert all(
            (d.hour, d.minute, d.second, d.microsecond) == (0, 0, 0, 0) for d in local
        )
        dates = [d.date() for d in local]
        # One bound per calendar day: no duplicated and no skipped local day.
        assert all((b - a).days == 1 for a, b in zip(dates, dates[1:])), dates
        assert first_weekday == local[0].weekday()
        gaps_h = [(b - a) / 3_600_000 for a, b in zip(bounds, bounds[1:])]
        assert dst_hours in gaps_h, gaps_h


def test_day_bounds_features_after_fall_back() -> None:
    """compute_features reads the right local hour/weekday on a day after the fall-back."""
    tz = ZoneInfo("Europe/Berlin")
    step_ms = GRID_S * 1000
    ctx_start = int(datetime(2026, 10, 21, 12, tzinfo=timezone.utc).timestamp() * 1000)
    ctx_end = int(datetime(2026, 10, 29, 12, tzinfo=timezone.utc).timestamp() * 1000)
    bounds, first_weekday = snap._day_bounds_ms(ctx_start, ctx_end, "Europe/Berlin")

    event = datetime(2026, 10, 27, 14, 0, tzinfo=tz)  # a normal 24 h day after the change
    event_ms = int(event.timestamp() * 1000)
    assert (event_ms - ctx_start) % step_ms == 0
    start_i = (event_ms - ctx_start) // step_ms
    table = {
        "start_i": np.array([start_i], dtype=np.int64),
        "end_i": np.array([start_i + 4], dtype=np.int64),
    }
    feat = episodes.compute_features(
        table, ctx_start, step_ms, bounds, first_weekday, {}
    )
    assert int(feat["hour"][0]) == 14
    assert int(feat["dow"][0]) == event.weekday()


# --- native max gap measures the run edges (a boundary gap must flag) -------


def _delete_samples(
    path: str, channels: list[int], lo_ms: int, hi_ms: int | None
) -> None:
    """Delete a channel's rows in [lo_ms, hi_ms) (or from lo_ms on when hi is None)."""
    placeholders = ",".join("?" * len(channels))
    conn = sqlite3.connect(path)
    if hi_ms is None:
        conn.execute(
            f"DELETE FROM samples WHERE ch IN ({placeholders}) AND ts >= ?",
            (*channels, lo_ms),
        )
    else:
        conn.execute(
            f"DELETE FROM samples WHERE ch IN ({placeholders}) AND ts >= ? AND ts < ?",
            (*channels, lo_ms, hi_ms),
        )
    conn.commit()
    conn.close()


def test_native_max_gap_measures_leading_edge(tmp_path: Path) -> None:
    """A missing native sample straddling the run's leading edge raises the gap.

    ``read_range``'s seed row (the last sample before the scan's lower bound) is
    the only witness of a hole at the leading edge; dropping it hid the gap.
    """
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=6, interval_s=(30.0, 30.0)), END_MS)
    on_ms, off_ms = data.kettle_runs[-3]
    grid_ms = GRID_S * 1000
    chs = [data.channel_ids[ENTITY_GRID], data.channel_ids[ENTITY_BATTERY]]

    base = snap._native_max_gap_s(path, on_ms, off_ms, grid_ms)
    assert base is not None and base <= grid_ms / 1000.0 + 1e-9

    lo = on_ms - grid_ms
    # Remove the rows just before the scan's lower bound: the seed and the first
    # in-range row are now far apart, which only the seed-seeded check sees.
    _delete_samples(path, chs, lo - 6 * grid_ms, lo)
    lead = snap._native_max_gap_s(path, on_ms, off_ms, grid_ms)
    assert lead is not None and lead >= 1.5 * grid_ms / 1000.0


def test_native_max_gap_measures_trailing_edge(tmp_path: Path) -> None:
    """A missing native sample straddling the run's fall boundary raises the gap.

    The trailing edge from the last in-range row to the scan's upper bound was
    never measured, so a hole running off the fall boundary slipped through.
    """
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=6, interval_s=(30.0, 30.0)), END_MS)
    on_ms, off_ms = data.kettle_runs[-3]
    grid_ms = GRID_S * 1000
    chs = [data.channel_ids[ENTITY_GRID], data.channel_ids[ENTITY_BATTERY]]
    hi = off_ms + grid_ms

    # Remove everything from near the fall boundary on: the last in-range row is
    # now far before hi, which only the trailing-edge check sees.
    _delete_samples(path, chs, hi - 3 * grid_ms, None)
    trail = snap._native_max_gap_s(path, on_ms, off_ms, grid_ms)
    assert trail is not None and trail >= 1.5 * grid_ms / 1000.0


def test_native_max_gap_ignores_constant_load_plateau(tmp_path: Path) -> None:
    """A run's far-apart interior rows are not a missing native sample.

    The buffer holds one row per state change, so a run whose load never changes
    has no native row between its edges; only the edges are measured, so such a
    run keeps its edge timing instead of being flagged ``timing_pm_1_sample``.
    """
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, SynthSpec(days=6, interval_s=(30.0, 30.0)), END_MS)
    on_ms, off_ms = data.kettle_runs[-3]
    grid_ms = GRID_S * 1000
    chs = [data.channel_ids[ENTITY_GRID], data.channel_ids[ENTITY_BATTERY]]

    # Drop the run's interior native rows, keeping its rise and its fall.
    _delete_samples(path, chs, on_ms + 1, off_ms)

    gap = snap._native_max_gap_s(path, on_ms, off_ms, grid_ms)
    assert gap is None or gap <= 1.5 * grid_ms / 1000.0


# --- D-27: captures read the whole step and carry their basis ----------------


def _split_rise_trace() -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """A split-step rise whose whole-step phase share differs from the first diff.

    Gross rises +900 W on one sample and +1100 W on the next (a merged span-2
    edge), then falls -2000 W nine samples later.  L1 rises +1000 W on the first
    rising sample and L3 +1000 W on the second, L2 never moves: the first
    difference reads (1, 0, 0), the whole step reads (0.5, 0, 0.5).
    """
    stand = 10
    r = np.full(40, 250.0, dtype=np.float64)
    r[stand + 1] = 1150.0
    r[stand + 2 : stand + 10] = 2250.0
    phases = {
        name: np.full(40, 100.0, dtype=np.float64) for name in ("l1", "l2", "l3")
    }
    phases["l1"][stand + 1 :] += 1000.0
    phases["l3"][stand + 2 :] += 1000.0
    return r, phases


def test_select_and_judge_row_carries_the_judged_edge_span() -> None:
    """D-27: the judged row carries the rise edge's span (1 single, 2 merged)."""
    r, _phases = _split_rise_trace()
    common = {
        "start_ms": 0,
        "step_ms": GRID_S * 1000,
        "threshold_w": 120.0,
        "rise_range_ms": (0, 1_000_000),
        "fall_range_ms": (0, 1_000_000),
        "ref_start_ms": 10 * GRID_S * 1000,
        "ref_end_ms": 19 * GRID_S * 1000,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
    }
    merged = snap.select_and_judge(r, **common)
    assert merged["row"]["rise_span"] == 2

    single = np.full(40, 250.0, dtype=np.float64)
    single[11:20] = 2250.0
    single_out = snap.select_and_judge(single, **common)
    assert single_out["row"]["rise_span"] == 1


def _write_split_rise_buffer(path: str) -> tuple[int, dict[str, int]]:
    """Write the split-rise gross + staggered phase channels on a 30 s grid.

    The event sits at sample 2920 so the 24 h capture context still finds the
    buffer's first sample.
    """
    step_s = GRID_S
    n = 3200
    stand = 2920
    first_ms = (END_MS // (step_s * 1000)) * step_s * 1000 - n * step_s * 1000
    db = BufferDB(path)
    db.open()
    specs = [
        ChannelSpec(ENTITY_GRID, "grid", KIND_GROSS),
        ChannelSpec(ENTITY_L1, "l1", KIND_PHASE),
        ChannelSpec(ENTITY_L2, "l2", KIND_PHASE),
        ChannelSpec(ENTITY_L3, "l3", KIND_PHASE),
    ]
    id_map = db.ensure_channels(
        specs, [GrossLayoutEntry("grid", "direct", (ENTITY_GRID,))]
    )
    ids = {
        "grid": id_map[(ENTITY_GRID, "grid")],
        "l1": id_map[(ENTITY_L1, "l1")],
        "l2": id_map[(ENTITY_L2, "l2")],
        "l3": id_map[(ENTITY_L3, "l3")],
    }
    gross = np.full(n, 250.0, dtype=np.float64)
    gross[stand + 1] = 1150.0
    gross[stand + 2 : stand + 10] = 2250.0
    l1 = np.full(n, 100.0, dtype=np.float64)
    l1[stand + 1 :] += 1000.0
    l2 = np.full(n, 100.0, dtype=np.float64)
    l3 = np.full(n, 100.0, dtype=np.float64)
    l3[stand + 2 :] += 1000.0
    rows: list[tuple[int, int, int | None]] = []
    for i in range(n):
        ts = first_ms + i * step_s * 1000
        rows.append((ts, ids["grid"], int(gross[i])))
        rows.append((ts, ids["l1"], int(l1[i])))
        rows.append((ts, ids["l2"], int(l2[i])))
        rows.append((ts, ids["l3"], int(l3[i])))
    db.write_batch(rows)
    db.close_clean()
    return first_ms + stand * step_s * 1000, ids


def test_snapped_capture_reads_whole_step_shares_and_records_basis(
    tmp_path: Path,
) -> None:
    """D-27: a capture snapped now carries whole-step shares and share_basis "whole"."""
    path = str(tmp_path / "split.sqlite")
    rise_ms, ids = _write_split_rise_buffer(path)
    fall_ms = rise_ms + 9 * GRID_S * 1000
    context = _context(path)
    context["phase_channels"] = {
        "l1": ids["l1"],
        "l2": ids["l2"],
        "l3": ids["l3"],
    }
    rise_range, fall_range = snap.retro_ranges(rise_ms, fall_ms)

    out = snap.snap_run(
        context,
        rise_range_ms=rise_range,
        fall_range_ms=fall_range,
        ref_start_ms=rise_ms,
        ref_end_ms=fall_ms,
    )

    assert out["result"]["rise_ms"] == rise_ms
    assert out["result"]["fall_ms"] == fall_ms
    features = out["features"]
    assert features is not None
    assert features["share_basis"] == "whole"
    # The whole-step read (0.5, 0, 0.5), not the first difference (1, 0, 0).
    assert features["l1_share"] == pytest.approx(0.5)
    assert features["l2_share"] == pytest.approx(0.0)
    assert features["l3_share"] == pytest.approx(0.5)


def _lone_grid_marker(path: str, ch: int, null_ms: int) -> None:
    conn = sqlite3.connect(path)
    conn.execute("INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, NULL)", (null_ms, ch))
    conn.commit()
    conn.close()


def _snap_window(path: str, on_ms: int, off_ms: int, grid_s: int = GRID_S) -> dict:
    """Snap the retro window [on - 30 s, off + 30 s] and return the whole snap output."""
    start_ms, end_ms = on_ms - 30_000, off_ms + 30_000
    rise_range, fall_range = snap.retro_ranges(start_ms, end_ms)
    return snap.snap_run(
        _context(path, grid_s),
        rise_range_ms=rise_range,
        fall_range_ms=fall_range,
        ref_start_ms=start_ms,
        ref_end_ms=end_ms,
    )


def _loader_residual_at(path: str, grid_s: int, at_ms: int) -> float:
    """The shared residual loader's value at one grid point (H2 is not in 0.8.2)."""
    step_ms = grid_s * 1000
    lo = (at_ms // step_ms) * step_ms
    series = load_residual(path, lo, lo + step_ms, step_ms, [], {})
    return float(series.residual[0])


@pytest.mark.parametrize(
    ("grid_s", "interval_s", "kettle_s", "shift_ms", "span_ms"),
    [
        # 30 s grid, a 30-min run: the marker 1 s before a grid point, the next
        # real reading 20 s after it (a 21 s NULL span over the grid point).
        (30, 30.0, 1800, 0, None),
        # The reported #5 case: a 10 s grid and a 2.9 s marker span (10:54:57.025
        # -> 10:55:00) over a grid point; readings 1.5 s after each grid point.
        (10, 10.0, 180, 1_500, 2_900),
    ],
    ids=["30s_grid_kettle_1800s", "10s_grid_2.9s_span"],
)
def test_lone_marker_in_a_run_snaps_as_if_never_written(
    tmp_path: Path,
    grid_s: int,
    interval_s: float,
    kettle_s: int,
    shift_ms: int,
    span_ms: int | None,
) -> None:
    """H1 (GitHub #5): a lone grid marker whose span covers a grid point inside an
    accepted run snaps clean, exactly as the unmarked run (verdict, rise, fall,
    energy, features and trace).

    The shared residual loader still leaves that grid point NaN (it holds a
    reading only until the next row of any kind, and H2 is planned for 0.9.0), so
    without the capture-only hold pair_switched skips the run and the snap
    answers none / no_off_edge.
    """
    step_ms = grid_s * 1000
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(
        path,
        SynthSpec(days=2, interval_s=(interval_s, interval_s), kettle_s=kettle_s),
        END_MS + shift_ms,
    )
    grid_ch = data.channel_ids[ENTITY_GRID]
    on_ms, off_ms = data.kettle_runs[-2]
    baseline = _snap_window(path, on_ms, off_ms, grid_s)
    assert baseline["result"]["verdict"] == "clean", baseline["result"]
    truth_wh = 2000.0 * kettle_s / 3600.0  # averaged readings smear the edge samples
    assert abs(baseline["result"]["energy_wh"] - truth_wh) <= 0.1 * truth_wh

    inside = [ts for ts, w in data.rows[ENTITY_GRID] if on_ms < ts < off_ms and w is not None]
    mid = inside[len(inside) // 2]
    nxt = next(ts for ts, _w in data.rows[ENTITY_GRID] if ts > mid)
    if span_ms is None:
        grid_point = (mid // step_ms + 1) * step_ms  # context grid points are multiples of step
        null_ms = grid_point - 1000
    else:
        null_ms = nxt - span_ms
        grid_point = (nxt // step_ms) * step_ms
    assert mid < null_ms < grid_point < nxt < off_ms
    assert nxt - mid <= 60_000  # a lone marker: the C1 window rule accepts this window
    _lone_grid_marker(path, grid_ch, null_ms)
    assert np.isnan(_loader_residual_at(path, grid_s, grid_point))

    marked = _snap_window(path, on_ms, off_ms, grid_s)
    assert marked["result"]["verdict"] == "clean", marked["result"]
    assert np.isfinite(marked["result"]["energy_wh"])
    assert marked == baseline


@pytest.mark.parametrize(
    ("deleted_s", "held"),
    [(0, True), (31, True), (61, False)],
    ids=["silence_30s_held", "silence_60s_held", "silence_90s_not_held"],
)
def test_snap_holds_a_marker_only_up_to_the_gap_tolerance(
    tmp_path: Path, deleted_s: int, held: bool
) -> None:
    """The snap holds a marker only while its sensor's silence is <= GAP_TOLERANCE_S.

    Real grid readings every 30 s; deleting the readings within ``deleted_s``
    after the last real reading before the marker stretches the silence (last
    real reading -> next real reading) to 30 / 60 / 90 s. Up to 60 s (the C1
    window rule's tolerance, inclusive) the run snaps exactly as without the
    marker; beyond it the marker is not held: the window rule refuses such a
    window, and the snap called directly keeps the NaN and finds no pair.
    """
    step_ms = GRID_S * 1000
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(
        path, SynthSpec(days=2, interval_s=(30.0, 30.0), kettle_s=1800), END_MS
    )
    grid_ch = data.channel_ids[ENTITY_GRID]
    on_ms, off_ms = data.kettle_runs[-2]
    inside = [ts for ts, w in data.rows[ENTITY_GRID] if on_ms < ts < off_ms and w is not None]
    mid = inside[len(inside) // 2]
    if deleted_s:
        _delete_samples(path, [grid_ch], mid + 1, mid + deleted_s * 1000 + 1)
    baseline = _snap_window(path, on_ms, off_ms)
    assert baseline["result"]["verdict"] == "clean", baseline["result"]

    null_ms = (mid // step_ms + 1) * step_ms - 1000
    assert mid < null_ms
    _lone_grid_marker(path, grid_ch, null_ms)
    marked = _snap_window(path, on_ms, off_ms)
    if held:
        assert marked == baseline
    else:
        assert marked["result"]["verdict"] == "none", marked["result"]
        assert marked["result"]["energy_wh"] is None


def test_held_markers_follow_the_gap_tolerance() -> None:
    """_held_markers: a NULL run is held iff real readings bound it within the
    tolerance (inclusive) and its span [first NULL, next real reading) overlaps
    the scan [lo, hi)."""
    tol = 60_000
    held = snap._held_markers
    assert held([(0, 100), (10_000, None), (60_000, 120)], 0, 100_000, tol) == {10_000}
    assert held([(0, 100), (10_000, None), (60_001, 120)], 0, 100_000, tol) == set()
    # A still-open gap and a run with no real reading before it are never held.
    assert held([(0, 100), (10_000, None)], 0, 100_000, tol) == set()
    assert held([(10_000, None), (20_000, 120)], 0, 100_000, tol) == set()
    # Consecutive NULL rows of one short silence are held together.
    assert held(
        [(0, 100), (10_000, None), (20_000, None), (30_000, 120)], 0, 100_000, tol
    ) == {10_000, 20_000}
    # Only a span overlapping the scan: one ending before lo or starting at hi is not held.
    rows = [(0, 100), (10_000, None), (30_000, 120)]
    assert held(rows, 30_000, 100_000, tol) == set()
    assert held(rows, 25_000, 100_000, tol) == {10_000}
    assert held(rows, 0, 10_000, tol) == set()
    assert held(rows, 0, 10_001, tol) == {10_000}


def test_held_markers_clip_the_silence_to_the_scan_like_the_window_rule() -> None:
    """MR !89 review: the window rule (C1) counts only the part of a silence inside
    the window, so every window it accepts must also have its markers held here;
    the scan equals the window, so the silence is clipped to [lo, hi) the same way."""
    tol = 60_000
    held = snap._held_markers
    # Last real reading 20 s before lo, next real reading 50 s after lo: the full
    # silence is 70 s, the part inside the scan 50 s, so C1 accepts and H1 holds.
    rows = [(80_000, 100), (95_000, None), (150_000, 120)]
    assert held(rows, 100_000, 400_000, tol) == {95_000}
    # Overhanging the scan end: last real reading 50 s before hi, next one 50 s after hi.
    rows = [(350_000, 100), (380_000, None), (450_000, 120)]
    assert held(rows, 0, 400_000, tol) == {380_000}
    # Still open past hi but short inside the scan: held from the last real reading.
    rows = [(370_000, 100), (380_000, None)]
    assert held(rows, 0, 400_000, tol) == {380_000}
    # The clipped part is still longer than the tolerance: not held (C1 refuses it too).
    rows = [(80_000, 100), (95_000, None), (170_001, 120)]
    assert held(rows, 100_000, 400_000, tol) == set()


def test_hold_is_limited_to_the_scan_and_the_non_solar_channels(tmp_path: Path) -> None:
    """The hold patches only the NaN points of lone grid/battery markers inside the
    scan; every other point equals the shared loader's residual byte for byte (a
    marker in the 24 h context stays NaN, a solar NULL stays 0 W, D-20)."""
    step_ms = GRID_S * 1000
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(
        path, SynthSpec(days=2, interval_s=(30.0, 30.0), kettle_s=1800), END_MS
    )
    grid_ch = data.channel_ids[ENTITY_GRID]
    solar_ch = data.channel_ids[ENTITY_SOLAR]
    on_ms, off_ms = data.kettle_runs[-2]
    scan_lo, scan_hi = on_ms - 150_000, off_ms + 150_000
    ctx_start = ((scan_lo - 86_400_000) // step_ms) * step_ms
    ctx_end = -((-(scan_hi + 3_600_000)) // step_ms) * step_ms
    clean = load_residual(path, ctx_start, ctx_end, step_ms, [], {})

    inside = [ts for ts, w in data.rows[ENTITY_GRID] if on_ms < ts < off_ms and w is not None]
    mid = inside[len(inside) // 2]
    in_scan_ms = (mid // step_ms + 1) * step_ms - 1000
    before = [ts for ts, w in data.rows[ENTITY_GRID] if ts < scan_lo - 7_200_000]
    out_ms = (before[-1] // step_ms + 1) * step_ms - 1000
    solar_rows = [ts for ts, _w in data.rows[ENTITY_SOLAR] if on_ms < ts < off_ms]
    solar_null_ms = solar_rows[len(solar_rows) // 3] + 1000
    _lone_grid_marker(path, grid_ch, in_scan_ms)
    _lone_grid_marker(path, grid_ch, out_ms)
    _lone_grid_marker(path, solar_ch, solar_null_ms)
    loaded = load_residual(path, ctx_start, ctx_end, step_ms, [], {})

    residual, gross = snap._hold_lone_markers(
        loaded, path, ctx_start, ctx_end, step_ms, scan_lo, scan_hi, 60_000
    )
    i_in = (in_scan_ms + 1000 - ctx_start) // step_ms
    i_out = (out_ms + 1000 - ctx_start) // step_ms
    assert np.isnan(loaded.residual[i_in]) and np.isnan(loaded.residual[i_out])
    assert residual[i_in] == clean.residual[i_in] and gross[i_in] == clean.gross[i_in]
    assert np.isnan(residual[i_out]) and np.isnan(gross[i_out])
    others = np.ones(len(residual), dtype=bool)
    others[i_in] = False
    np.testing.assert_array_equal(residual[others], loaded.residual[others])
    np.testing.assert_array_equal(gross[others], loaded.gross[others])
