"""Engine edge rules for the history back-fill (Phase 15, Plan 15-07, D-12..D-14).

Pins the HA-free half of ``engine/backfill.py`` at its boundaries: UTC hour bins,
the exact coverage boundary, the D-12 first/last partial-hour edge rule, gaps,
buffer jitter, unscaled partial hours, rounding, the window clip and the local-day
table across DST and +05:30. Plain pytest and numpy, no HA fixtures.
"""

from datetime import datetime, timezone

import numpy as np
import pytest

from custom_components.powerguesser.engine.backfill import (
    HourBin,
    backfill_window,
    covered_mask,
    day_table,
    hour_bins,
    replay_target_energy,
    window_start_ms,
    zero_based_rows,
)
from custom_components.powerguesser.engine.reader import resample_zoh

HOUR_MS = 3_600_000
STEP_MS = 30_000
STEPS_PER_HOUR = 120


def _hour_ms(year: int, month: int, day: int, hour: int = 0) -> int:
    return int(datetime(year, month, day, hour, tzinfo=timezone.utc).timestamp() * 1000)


def _grid(start_ms: int, n: int, step_ms: int = STEP_MS) -> np.ndarray:
    return start_ms + np.arange(n, dtype=np.int64) * step_ms


def _constant_hour_bins(start_ms: int, end_ms: int) -> list[HourBin]:
    """Fully covered grid where every UTC hour carries exactly 1.0 kWh."""
    ts = _grid(start_ms, (end_ms - start_ms) // STEP_MS)
    covered = np.ones(len(ts), dtype=bool)
    energy = np.full(len(ts), 1000.0 / STEPS_PER_HOUR)
    return hour_bins(ts, energy, covered, coverage_min=0.9)


# -- hour bins and coverage boundary --------------------------------------


def test_bin_interior_coverage_boundary() -> None:
    """An interior hour keeps at exactly 108/120 (0.9) and drops at 107/120."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 5 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[120:132] = False  # hour 1: 108 finite
    covered[240:253] = False  # hour 2: 107 finite
    energy = np.where(covered, 10.0, 0.0)
    bins = hour_bins(ts, energy, covered, coverage_min=0.9)

    assert len(bins) == 5
    assert bins[1].expected == 120 and bins[1].finite == 108
    assert bins[1].coverage == pytest.approx(0.9)
    assert bins[1].coverage == 108 / 120  # exact division at the boundary
    assert bins[1].kept is True
    assert bins[2].finite == 107 and bins[2].kept is False
    assert bins[3].kept is True and bins[3].coverage == 1.0


def test_bin_first_hour_expected_count_from_grid() -> None:
    """A first hour starting mid-hour reports its own (grid) expected count."""
    hour0 = _hour_ms(2026, 6, 1)
    start = hour0 + 900_000  # 00:15, a grid point inside hour 0
    ts = _grid(start, 2 * STEPS_PER_HOUR)  # 00:15 .. 02:14:30
    covered = np.ones(len(ts), dtype=bool)
    bins = hour_bins(ts, np.zeros(len(ts)), covered, coverage_min=0.9)

    assert [b.start_ms for b in bins] == [hour0, hour0 + HOUR_MS, hour0 + 2 * HOUR_MS]
    assert bins[0].expected == 90  # 00:15 .. 00:59:30
    assert bins[1].expected == 120
    assert bins[2].expected == 30  # 02:00 .. 02:14:30


def test_edge_bin_first_and_last_dropped_at_119() -> None:
    """D-12 edge rule: first and last bins at 119/120 drop, an interior one keeps."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[0] = False  # hour 0: 119
    covered[120] = False  # hour 1: 119 (interior)
    covered[240] = False  # hour 2: 119
    bins = hour_bins(ts, np.where(covered, 5.0, 0.0), covered, coverage_min=0.9)

    assert bins[0].finite == 119 and bins[0].kept is False
    assert bins[1].finite == 119 and bins[1].kept is True
    assert bins[2].finite == 119 and bins[2].kept is False


def test_edge_bin_fully_covered_first_and_last_kept() -> None:
    """A fully covered first and last bin is kept."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    bins = hour_bins(ts, np.zeros(len(ts)), covered, coverage_min=0.9)

    assert bins[0].kept is True
    assert bins[2].kept is True


def test_edge_bin_independent_of_threshold() -> None:
    """With coverage_min 0.5 the edge rule still drops first/last at 110/120."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[0:10] = False
    covered[120:130] = False
    covered[240:250] = False
    bins = hour_bins(ts, np.where(covered, 5.0, 0.0), covered, coverage_min=0.5)

    assert bins[0].finite == 110 and bins[0].kept is False
    assert bins[1].finite == 110 and bins[1].kept is True
    assert bins[2].finite == 110 and bins[2].kept is False


def test_edge_bin_single_bin_one_nan_gives_no_row() -> None:
    """A single-bin window with one NaN step gets no row (kept false)."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[0] = False
    bins = hour_bins(ts, np.where(covered, 1.0, 0.0), covered, coverage_min=0.9)

    assert len(bins) == 1
    assert bins[0].kept is False
    rows, shift = zero_based_rows(bins)
    assert rows == []
    assert shift == 0.0


def test_bin_jittered_rows_fully_covered() -> None:
    """Buffer rows jittered 30..33 s apart resample to fully covered hours."""
    start = _hour_ms(2026, 6, 1)
    end = start + 3 * HOUR_MS
    cycle = (30000, 31000, 32000, 33000)
    rows = [(start, 500.0)]
    t = start
    k = 0
    while True:
        t += cycle[k % len(cycle)]
        k += 1
        if t >= end:
            break
        rows.append((t, 500.0))

    values = resample_zoh(rows, start, end, STEP_MS)
    covered = np.isfinite(values)
    ts = _grid(start, len(values))
    bins = hour_bins(ts, np.where(covered, values, 0.0), covered, coverage_min=0.9)

    assert len(bins) == 3
    assert all(b.coverage == 1.0 for b in bins)
    assert all(b.kept for b in bins)


def test_bin_keeps_partial_hour_energy_unscaled() -> None:
    """A kept interior hour with 110/120 finite steps keeps its Wh unscaled."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[120:130] = False  # interior hour: 110 finite
    energy = np.where(covered, 10.0, 0.0)  # 10 Wh per finite step
    bins = hour_bins(ts, energy, covered, coverage_min=0.9)

    assert bins[1].finite == 110
    assert bins[1].kwh == round(110 * 10.0 / 1000.0, 6)
    assert bins[1].kwh == 1.1
    assert bins[1].kwh != round(110 * 10.0 / 1000.0 * 120 / 110, 6)


def test_gap_hour_between_kept_hours_omitted() -> None:
    """A dropped hour between two kept hours gets no row (D-14 sum delta rule)."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[120:180] = False  # interior hour: 60 finite -> dropped
    energy = np.zeros(len(ts))
    energy[:120] = 1000.0 / STEPS_PER_HOUR  # hour 0 -> 1.0 kWh
    energy[240:] = 2000.0 / STEPS_PER_HOUR  # hour 2 -> 2.0 kWh
    bins = hour_bins(ts, energy, covered, coverage_min=0.9)
    rows, shift = zero_based_rows(bins)

    assert [r[0] for r in rows] == [start, start + 2 * HOUR_MS]
    assert rows[0][1] == 1.0 and rows[1][1] == 2.0
    assert rows[1][2] - rows[0][2] == rows[1][1]  # D-14
    assert shift == 3.0


def test_bin_zero_energy_kept_hour_gets_row() -> None:
    """A covered hour with 0 Wh (device off) still gets a 0.0 kWh row."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    bins = hour_bins(ts, np.zeros(len(ts)), covered, coverage_min=0.9)

    assert bins[0].kept is True
    rows, shift = zero_based_rows(bins)
    assert rows == [(start, 0.0, 0.0)]
    assert shift == 0.0


def test_round_three_hours_and_shift_exact() -> None:
    """kWh rounds to 6 decimals; sums round after adding; shift equals the last sum."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    energy = np.zeros(len(ts))
    energy[0] = 123.4564  # 0.1234564 kWh
    energy[120] = 0.0005  # 0.0000005 kWh
    energy[240] = 1000.0  # 1.0 kWh
    bins = hour_bins(ts, energy, covered, coverage_min=0.9)
    rows, shift = zero_based_rows(bins)

    assert rows[0][1] == round(123.4564 / 1000.0, 6)
    assert rows[1][1] == round(0.0005 / 1000.0, 6)
    assert rows[2][1] == round(1000.0 / 1000.0, 6)
    s0 = round(rows[0][1], 6)
    s1 = round(s0 + rows[1][1], 6)
    s2 = round(s1 + rows[2][1], 6)
    assert rows[0][2] == s0 and rows[1][2] == s1 and rows[2][2] == s2
    assert shift == rows[2][2]  # exact equality, not approx


def test_zero_based_rows_empty_and_single() -> None:
    """Empty input gives no rows and shift 0.0; a single kept hour sums to itself."""
    assert zero_based_rows([]) == ([], 0.0)
    rows, shift = zero_based_rows([HourBin(_hour_ms(2026, 6, 1), 2.5, 1.0, True)])
    assert rows == [(_hour_ms(2026, 6, 1), 2.5, 2.5)]
    assert shift == 2.5


def test_rows_strictly_ascending_and_unique() -> None:
    """Rows are strictly ascending and unique by start_ms."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    bins = hour_bins(ts, np.full(len(ts), 10.0), covered, coverage_min=0.9)
    rows, _ = zero_based_rows(bins)
    starts = [r[0] for r in rows]
    assert starts == sorted(starts)
    assert len(set(starts)) == len(starts)


# -- window ------------------------------------------------------------------


def test_window_clip_to_buffer_first_sample() -> None:
    """A young install's window starts at the first full buffered UTC hour."""
    now = datetime(2026, 11, 1, 14, 4, 10, tzinfo=timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    buf_first = now_ms - 22 * 86_400_000  # 2026-10-10T14:04:10Z
    expected = _hour_ms(2026, 10, 10, 15)

    start = window_start_ms(now_ms, STEP_MS, 90, buf_first)
    assert start == expected
    assert start != _hour_ms(2026, 8, 3, 15)  # not now - 90 days

    first_live = _hour_ms(2026, 11, 1, 12)
    s2, e2 = backfill_window(now_ms, first_live, STEP_MS, 90, buf_first)
    assert s2 == expected
    assert e2 == first_live

    # the partial 14:00 install hour gets no bin
    ts = _grid(expected, 3 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    bins = hour_bins(ts, np.zeros(len(ts)), covered, coverage_min=0.9)
    assert bins[0].start_ms == expected


def test_window_clip_exact_hour_boundary() -> None:
    """No clip and an exact-hour buffer start both keep the retention start."""
    now = datetime(2026, 11, 1, 14, 4, 10, tzinfo=timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    retention_start = _hour_ms(2026, 8, 3, 15)

    assert window_start_ms(now_ms, STEP_MS, 90, None) == retention_start
    old = now_ms - 200 * 86_400_000  # older than now - 90 days -> ignored
    assert window_start_ms(now_ms, STEP_MS, 90, old) == retention_start

    exact = _hour_ms(2026, 10, 10, 15)
    assert window_start_ms(now_ms, STEP_MS, 90, exact) == exact


def test_window_backfill_window_errors() -> None:
    """An end off the hour and a sub-hour window both raise ValueError."""
    now_ms = int(datetime(2026, 11, 1, 14, 4, 10, tzinfo=timezone.utc).timestamp() * 1000)
    first_live = _hour_ms(2026, 11, 1, 12)

    with pytest.raises(ValueError):
        backfill_window(now_ms, first_live + 123_456, STEP_MS, 90, None)
    with pytest.raises(ValueError):
        backfill_window(now_ms, first_live, STEP_MS, 90, first_live - 1_800_000)


def test_window_boundary_half_open_grid() -> None:
    """The half-open grid gives no bin at end_ms; the hour before keeps a bin."""
    start = _hour_ms(2026, 6, 1)
    end = start + 3 * HOUR_MS
    ts = _grid(start, (end - start) // STEP_MS)
    covered = np.ones(len(ts), dtype=bool)
    bins = hour_bins(ts, np.zeros(len(ts)), covered, coverage_min=0.9)

    assert all(b.start_ms < end for b in bins)
    assert bins[-1].start_ms == end - HOUR_MS
    assert bins[-1].kept is True


def test_bin_step_not_dividing_hour() -> None:
    """On a 7 s grid an hour's expected count is the grid's own count, not 3600/7."""
    start = _hour_ms(2026, 6, 1)
    step = 7000
    n = int(24 * 3600 * 1000 // step)
    ts = start + np.arange(n, dtype=np.int64) * step
    covered = np.ones(n, dtype=bool)
    bins = hour_bins(ts, np.zeros(n), covered, coverage_min=0.9)

    interior = bins[1:-1]
    assert interior
    assert all(b.coverage == 1.0 and b.kept for b in interior)
    expected = {b.expected for b in interior}
    assert expected <= {514, 515}
    assert 515 in expected  # never a fixed 3600 // 7


# -- local-day table ---------------------------------------------------------


def test_day_table_dst_spring_and_fall() -> None:
    """Europe/Berlin's spring-forward day has 23 hours, fall-back 25."""
    spring = _constant_hour_bins(_hour_ms(2026, 3, 28), _hour_ms(2026, 3, 30))
    spring_tbl = {r["date"]: r for r in day_table(spring, "Europe/Berlin")}
    assert spring_tbl["2026-03-29"]["kwh"] == 23.0

    fall = _constant_hour_bins(_hour_ms(2026, 10, 24), _hour_ms(2026, 10, 26))
    fall_tbl = {r["date"]: r for r in day_table(fall, "Europe/Berlin")}
    assert fall_tbl["2026-10-25"]["kwh"] == 25.0


def test_day_table_offset_plus_0530() -> None:
    """In +05:30 the UTC 18:00-19:00 hour lands on the local date of 23:30."""
    evening = _constant_hour_bins(_hour_ms(2026, 11, 1, 18), _hour_ms(2026, 11, 1, 19))
    tbl = day_table(evening, "Asia/Kolkata")
    assert len(tbl) == 1
    assert tbl[0]["date"] == "2026-11-01"  # 18:00Z + 5:30 == 23:30 same day

    later = _constant_hour_bins(_hour_ms(2026, 11, 1, 19), _hour_ms(2026, 11, 1, 20))
    tbl2 = day_table(later, "Asia/Kolkata")
    assert tbl2[0]["date"] == "2026-11-02"  # 19:00Z + 5:30 == 00:30 next day


def test_day_table_gap_and_coverage() -> None:
    """A day's gap flag, null kWh, coverage % and ascending order are honest."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, 48 * STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[36 * STEPS_PER_HOUR : 48 * STEPS_PER_HOUR] = False  # drop 12 day-2 hours
    energy = np.where(covered, 1000.0 / STEPS_PER_HOUR, 0.0)
    bins = hour_bins(ts, energy, covered, coverage_min=0.9)
    tbl = day_table(bins, "UTC")

    assert [r["date"] for r in tbl] == ["2026-06-01", "2026-06-02"]
    day0, day1 = tbl[0], tbl[1]
    assert day0["kwh"] == 24.0
    assert day0["skipped_hours"] == 0 and day0["gap"] is False
    assert day0["coverage_pct"] == 100.0
    assert day1["kwh"] == 12.0
    assert day1["skipped_hours"] == 12 and day1["gap"] is True
    assert day1["coverage_pct"] == 50.0


def test_day_table_no_kept_hour_is_null() -> None:
    """A day with no kept hour reads kwh None and gap true."""
    start = _hour_ms(2026, 6, 1)
    ts = _grid(start, STEPS_PER_HOUR)
    covered = np.ones(len(ts), dtype=bool)
    covered[0] = False  # single bin, one NaN -> dropped
    bins = hour_bins(ts, np.where(covered, 1.0, 0.0), covered, coverage_min=0.9)
    tbl = day_table(bins, "UTC")

    assert len(tbl) == 1
    assert tbl[0]["kwh"] is None
    assert tbl[0]["skipped_hours"] == 1
    assert tbl[0]["gap"] is True


def test_day_table_sum_matches_kept_rows() -> None:
    """Every day's kWh sums (within 1e-9) to the kept rows' kWh."""
    bins = _constant_hour_bins(_hour_ms(2026, 6, 1), _hour_ms(2026, 6, 4))
    tbl = day_table(bins, "UTC")
    rows, _ = zero_based_rows(bins)
    day_sum = sum(r["kwh"] for r in tbl if r["kwh"] is not None)
    row_sum = sum(r[1] for r in rows)
    assert abs(day_sum - row_sum) < 1e-9


# -- covered mask ------------------------------------------------------------


def test_covered_mask_residual_nan() -> None:
    """A NaN residual step is not covered."""
    assert list(covered_mask(np.array([1.0, np.nan, 2.0]), None)) == [True, False, True]


def test_covered_mask_phases() -> None:
    """With phases used a NaN in any of l1/l2/l3 is not covered; absent, only residual."""
    residual = np.array([1.0, 1.0, 1.0])
    phases = {
        "l1": np.array([1.0, np.nan, 1.0]),
        "l2": np.ones(3),
        "l3": np.ones(3),
    }
    assert list(covered_mask(residual, phases)) == [True, False, True]
    # a partial phase set is ignored (replay_online rule)
    assert list(covered_mask(residual, {"l1": np.array([1.0, np.nan, 1.0])})) == [
        True,
        True,
        True,
    ]
    # phases absent: only the residual decides
    assert list(covered_mask(np.array([1.0, np.nan]), None)) == [True, False]
