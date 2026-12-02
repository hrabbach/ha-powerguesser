"""Unit tests for the HA-free trace bucketing and run windows (PANEL-02, D-11).

Plan 11-01 Task 1: minmax buckets keep a one-sample spike and turn an all-missing
bucket into a null pair; a bucket whose minimum follows its maximum emits max then
min; gaps count as runs; run windows tail the run and never reach the future.
"""

import math

import numpy as np

from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_METERED,
    ROLE_METERED,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
)
from custom_components.powerguesser.engine.reader import gross_bounds, open_readonly
from custom_components.powerguesser.engine.trace import (
    RESIDUAL_BUCKETS,
    TILE_BUCKETS,
    TRACE_BUCKETS,
    align_stats,
    gap_count,
    minmax_buckets,
    read_residual,
    run_window,
)
from custom_components.powerguesser.engine.learning.worker import _load_job_residual
from tests.fixtures.learning.synth import (
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_SOLAR,
    ENTITY_WASHER,
    SynthSpec,
    build_buffer,
)

BIG_NOW = 10_000_000_000_000
_STEP_MS = 30_000
_DAY_MS = 86_400_000


def test_minmax_short_series_is_raw_samples():
    values = np.array([1.0, np.nan, 3.4, -2.0])
    k, w = minmax_buckets(values, 10)
    assert k == 1
    assert w == [1, None, 3, -2]


def test_minmax_keeps_one_sample_spike():
    values = np.full(2000, 100.0)
    values[1234] = 3000.0
    k, w = minmax_buckets(values, 160)
    assert k > 1
    assert 3000 in w
    assert len(w) <= 2 * 160


def test_minmax_all_nan_bucket_is_null():
    values = np.array([np.nan, np.nan, np.nan, 1.0, 2.0])
    k, w = minmax_buckets(values, 2)
    assert k == 3
    assert w[:2] == [None, None]
    assert w[2:] == [1, 2]


def test_minmax_min_after_max_emits_max_then_min():
    values = np.array([5.0, 1.0, 2.0, 9.0])
    k, w = minmax_buckets(values, 2)
    assert k == 2
    # Bucket 0: max (5) sits before min (1) -> 5 then 1; bucket 1: min then max.
    assert w == [5, 1, 2, 9]


def test_minmax_length_bound():
    values = np.arange(1000, dtype=np.float64)
    for max_buckets in (7, 16, 160, 400):
        _k, w = minmax_buckets(values, max_buckets)
        assert len(w) <= 2 * max_buckets


def test_gap_count_counts_runs_not_samples():
    assert gap_count([1.0, math.nan, math.nan, 2.0, math.nan]) == 2
    assert gap_count([1.0, 2.0, 3.0]) == 0
    assert gap_count([math.nan, math.nan]) == 1


def test_run_window_tails_the_run_and_aligns_up():
    assert run_window(0, 600.0, 30_000, BIG_NOW) == (0, 660_000)


def test_run_window_keeps_at_least_two_steps():
    start, end = run_window(0, 30.0, 30_000, BIG_NOW)
    # 30 s is one grid step; the tail is at least two steps.
    assert end - start >= 30_000 + 2 * 30_000


def test_run_window_never_reaches_the_future():
    _start, end = run_window(0, 600.0, 30_000, 120_000)
    assert end == 120_000


def test_run_window_missing_duration_uses_ten_steps():
    start, end = run_window(1_000_000, None, 30_000, BIG_NOW)
    assert end - start >= 10 * 30_000


def test_tile_bucket_constant_is_the_contract_value():
    assert TILE_BUCKETS == 160


def test_gross_bounds_uses_the_non_solar_gross_channels(tmp_path):
    path = tmp_path / "buffer.sqlite"
    end_ms = 1_700_000_000_000
    data = build_buffer(str(path), SynthSpec(days=1), end_ms)

    conn = open_readonly(str(path))
    try:
        bounds = gross_bounds(conn)
    finally:
        conn.close()

    stamps: list[int] = []
    for entity in ("sensor.grid_power", "sensor.battery_power"):
        stamps.extend(ts for ts, _ in data.rows[entity])
    assert bounds == (min(stamps), max(stamps))


def test_gross_bounds_falls_back_to_solar_only_layouts(tmp_path):
    path = tmp_path / "solar.sqlite"
    db = BufferDB(str(path))
    db.open()
    id_map = db.ensure_channels(
        [ChannelSpec("sensor.solar_power", "solar", KIND_GROSS)],
        [GrossLayoutEntry("solar", "direct", ("sensor.solar_power",))],
    )
    ch = id_map[("sensor.solar_power", "solar")]
    db.write_batch([(1_000, ch, 5), (2_000, ch, 5)])
    db.close_clean()

    conn = open_readonly(str(path))
    try:
        assert gross_bounds(conn) == (1_000, 2_000)
    finally:
        conn.close()


def test_gross_bounds_is_none_for_an_empty_buffer(tmp_path):
    path = tmp_path / "empty.sqlite"
    db = BufferDB(str(path))
    db.open()
    db.close_clean()

    conn = open_readonly(str(path))
    try:
        assert gross_bounds(conn) is None
    finally:
        conn.close()


# --- Plan 11-04 Task 2: align_stats (D-13) ----------------------------------


def test_align_stats_identical_runs_are_the_median_and_band():
    run = np.array([0.0, 500.0, 1800.0, 2000.0, 1900.0, 100.0, 0.0])
    stats = align_stats([run] * 5, 400)
    assert stats is not None
    assert stats["n"] == 5
    assert stats["k"] == 1
    assert stats["median"] == [0, 500, 1800, 2000, 1900, 100, 0]
    assert stats["p10"] == stats["median"]
    assert stats["p90"] == stats["median"]


def test_align_stats_median_stops_below_half():
    # Two runs of 10 and one of 4: ceil(3/2) = 2 runs cover indices 4..9, so the
    # median draws there; where only one run covers (none here) it would stop.
    a = np.arange(10, dtype=np.float64)
    b = np.arange(10, dtype=np.float64)
    c = np.arange(4, dtype=np.float64)
    stats = align_stats([a, b, c], 400)
    assert stats is not None
    assert stats["n"] == 3
    # Present across the full aligned length (indices 0..9), including 4..9 where
    # only two of three runs cover.
    for i in range(10):
        assert stats["median"][i] is not None, i
    # Only one run covers indices 4..9 below: the median stops there (ceil(2/2)=1
    # still draws; a single run is enough for the line), and both of two runs
    # stopping is required to reach null.
    d = np.arange(10, dtype=np.float64)
    e = np.arange(4, dtype=np.float64)
    f = np.arange(4, dtype=np.float64)
    stopped = align_stats([d, e, f], 400)
    assert stopped is not None
    assert stopped["n"] == 3
    for i in range(4):
        assert stopped["median"][i] is not None
    # 4..9 are covered by one run only; ceil(3/2)=2 needs two, so they are null.
    for i in range(4, 10):
        assert stopped["median"][i] is None, i


def test_align_stats_no_band_below_three():
    run = np.array([0.0, 500.0, 1800.0])
    one = align_stats([run], 400)
    assert one is not None and one["n"] == 1
    assert one["median"] == [0, 500, 1800]
    assert one["p10"] is None and one["p90"] is None

    two = align_stats([run, run], 400)
    assert two is not None and two["n"] == 2
    assert two["median"] is not None
    assert two["p10"] is None and two["p90"] is None

    three = align_stats([run, run, run], 400)
    assert three is not None and three["n"] == 3
    assert three["p10"] is not None and three["p90"] is not None


def test_align_stats_all_empty_is_none():
    assert align_stats([], 400) is None
    assert align_stats([np.full(5, np.nan)], 400) is None


def test_align_stats_band_is_across_runs():
    # 11 runs of 4000 samples, run i = 100*i + (t mod 10): the median across the
    # runs is 500 + (t mod 10), p10 is 100 + (t mod 10), p90 is 900 + (t mod 10).
    # With 10 samples per bucket every bucket's median pair is (500, 509), its p10
    # the lowest per-sample p10 (100) and its p90 the highest (909). The envelope
    # of the raw samples would be (0, 1009), and the median extremes (500, 509) -
    # either wrong reading fails this test.
    runs = [
        np.array([100.0 * i + (t % 10) for t in range(4000)]) for i in range(11)
    ]
    stats = align_stats(runs, 400)
    assert stats is not None
    assert stats["n"] == 11
    assert stats["k"] == 10
    assert len(stats["median"]) == 800
    assert len(stats["p10"]) == 400 and len(stats["p90"]) == 400
    for b in range(400):
        assert stats["median"][2 * b] == 500
        assert stats["median"][2 * b + 1] == 509
        assert stats["p10"][b] == 100
        assert stats["p90"][b] == 909
    # The raw envelope and the median extremes are deliberately NOT what is sent.
    assert 0 not in stats["p10"] and 1009 not in stats["p90"]


def test_align_stats_single_run_spike_leaves_band():
    # A 3000 W sample in one run only is the column's maximum: neither the median
    # nor p10/p90 of that bucket move (the outlier is above the 90th percentile).
    runs = [
        np.array([100.0 * i + (t % 10) for t in range(4000)]) for i in range(11)
    ]
    runs[10][5] = 3000.0
    stats = align_stats(runs, 400)
    assert stats is not None
    # Bucket 0 covers samples 0..9, which includes the spiked sample 5.
    assert stats["median"][0] == 500 and stats["median"][1] == 509
    assert stats["p10"][0] == 100
    assert stats["p90"][0] == 909


def test_align_stats_spike_survives():
    # A one-sample spike present in EVERY run survives bucketing in the median and
    # the p90 series (it is a real, shared peak, not a single-run outlier).
    runs = []
    for _ in range(5):
        arr = np.full(1000, 100.0)
        arr[37] = 3000.0
        runs.append(arr)
    stats = align_stats(runs, 100)
    assert stats is not None
    assert 3000 in stats["median"]
    assert 3000 in stats["p90"]
    assert len(stats["median"]) <= 2 * 100
    assert len(stats["p10"]) <= 100


# --- Plan 11-06 Task 1: read_residual (D-07, T-11-24) ------------------------


def _gap_buffer(path: Any, start_ms: int, days: int, gap: tuple[int, int] | None):
    """A dense 30 s grid + solar + battery + a metered washer, with a NULL gap.

    Solar, battery and the metered washer stay dense; the grid channel's rows
    inside the half-open ``gap`` window are omitted and one NULL grid row is
    written at its start, so the residual is NaN across the whole gap (a plain
    zero-order hold would otherwise carry the previous finite value).
    """
    db = BufferDB(str(path))
    db.open()
    id_map = db.ensure_channels(
        [
            ChannelSpec(ENTITY_GRID, "grid", KIND_GROSS),
            ChannelSpec(ENTITY_SOLAR, "solar", KIND_GROSS),
            ChannelSpec(ENTITY_BATTERY, "battery", KIND_GROSS),
            ChannelSpec(ENTITY_WASHER, ROLE_METERED, KIND_METERED),
        ],
        [
            GrossLayoutEntry("grid", "direct", (ENTITY_GRID,)),
            GrossLayoutEntry("solar", "direct", (ENTITY_SOLAR,)),
            GrossLayoutEntry("battery", "direct", (ENTITY_BATTERY,)),
        ],
    )
    grid_ch = id_map[(ENTITY_GRID, "grid")]
    solar_ch = id_map[(ENTITY_SOLAR, "solar")]
    battery_ch = id_map[(ENTITY_BATTERY, "battery")]
    washer_ch = id_map[(ENTITY_WASHER, ROLE_METERED)]
    end_ms = start_ms + days * _DAY_MS
    rows: list[tuple[int, int, int | None]] = []
    for ts in range(start_ms, end_ms, _STEP_MS):
        if gap is None or not (gap[0] <= ts < gap[1]):
            rows.append((ts, grid_ch, 500))
        rows.append((ts, solar_ch, 0))
        rows.append((ts, battery_ch, 0))
        rows.append((ts, washer_ch, 200))
    if gap is not None:
        # The NULL marker at the gap's start keeps the residual NaN until the
        # first real grid row after the gap.
        rows.append((gap[0], grid_ch, None))
    rows.sort(key=lambda row: row[0])
    db.write_batch(rows)
    db.close_clean()
    return {
        "buffer_path": str(path),
        "grid_s": 30,
        "metered_channels": [washer_ch],
        "phase_channels": {},
        "session_windows": [],
    }


def test_read_residual_chunked_equals_whole(tmp_path):
    # Two days at 30 s: n 5760 -> k 10, one-day chunks, so the chunk border sits
    # at day 1. The gap straddles that border (it ends exactly at the first real
    # grid row after it), so the gap run crosses a chunk border and must be
    # counted once. A metered channel is subtracted inside the residual.
    end_ms = 1_700_006_400_000  # a whole day
    start_ms = end_ms - 2 * _DAY_MS
    border = start_ms + _DAY_MS
    gap = (border - 1_800_000, border + 1_800_000)
    path = tmp_path / "gap.sqlite"
    context = _gap_buffer(path, start_ms, 2, gap)

    got = read_residual(context, start_ms, end_ms)
    whole, _w = _load_job_residual({**context, "day_bounds_ms": [start_ms, end_ms]})
    values = whole.residual
    k, w = minmax_buckets(values, RESIDUAL_BUCKETS)

    assert got["k"] == k > 1
    assert got["w"] == w
    assert got["gaps"] == gap_count(values) == 1
    assert len(got["w"]) <= 2 * RESIDUAL_BUCKETS


def test_read_residual_bucket_cap(tmp_path):
    # 7 d at 30 s is 20160 samples: k 34, at most 1200 min/max values (T-11-24).
    end_ms = 1_700_006_400_000
    start_ms = end_ms - 7 * _DAY_MS
    path = tmp_path / "week.sqlite"
    build_buffer(str(path), SynthSpec(days=7, interval_s=(30.0, 30.0)), end_ms)
    context = {
        "buffer_path": str(path),
        "grid_s": 30,
        "metered_channels": [],
        "phase_channels": {},
        "session_windows": [],
    }
    got = read_residual(context, start_ms, end_ms)
    assert got["k"] == 34
    assert len(got["w"]) <= 2 * RESIDUAL_BUCKETS


def test_read_residual_empty_range_is_empty():
    context = {"buffer_path": "unused", "grid_s": 30}
    got = read_residual(context, 5_000, 1_000)
    assert got["w"] == []
    assert got["gaps"] == 0
    assert got["min_w"] is None and got["max_w"] is None

