"""Unit tests for reader engine, zero-order-hold resampling, and gross power reconstruction."""

import sqlite3
import numpy as np
import pytest

from custom_components.powerguesser.engine.buffer import BufferDB, ChannelSpec, GrossLayoutEntry
from custom_components.powerguesser.engine.reader import (
    grid_len,
    gross_on_read,
    load_phase_sign,
    resample_zoh,
)


def test_grid_len_is_the_one_ceil_sample_count() -> None:
    """grid_len is the one sample-count rule every grid over a window uses (D-21).

    The reference install's shadow pass sized its train-day mask with a
    round-to-nearest expression while the reader sized the series with ``ceil``:
    35 days plus one 25 h DST day at a 32 s grid is 94612.5 steps, so the grid
    holds 94613 samples while banker's rounding gives 94612 — one boolean index
    too short ("boolean index did not match indexed array"). ``ceil`` is the
    rule: never round-half-to-even.
    """
    step_ms = 32_000
    # 35 x 86400 s + 3600 s = 3,027,600 s = 94612.5 steps at a 32 s grid.
    window_ms = 3_027_600_000
    assert grid_len(0, window_ms, step_ms) == 94_613
    assert len(resample_zoh([], 0, window_ms, step_ms)) == 94_613

    # An exact multiple of the step is that many samples ...
    n = 7
    assert grid_len(0, n * step_ms, step_ms) == n
    assert len(resample_zoh([], 0, n * step_ms, step_ms)) == n
    # ... n + 0.1 steps rounds up to n + 1 ...
    assert grid_len(0, int((n + 0.1) * step_ms), step_ms) == n + 1
    # ... and n + 0.5 steps also rounds up (ceil, never round-half-to-even).
    assert grid_len(0, int((n + 0.5) * step_ms), step_ms) == n + 1
    assert grid_len(0, int((n + 0.5) * 10_000), 10_000) == n + 1

    # An empty or inverted window holds no sample, matching resample's early return.
    assert grid_len(10, 10, 30) == 0
    assert grid_len(20, 10, 30) == 0
    assert len(resample_zoh([], 10, 10, 30)) == 0


def test_resample_zoh_basic_and_null_semantics() -> None:
    """resample_zoh propagates values until next row; NULL row produces NaNs until next sample."""
    # [(0, 100), (10_000, 200)] on a 5 s grid gives 100, 100, 200
    rows1 = [(0, 100), (10_000, 200)]
    grid1 = resample_zoh(rows1, start_ms=0, end_ms=15_000, step_ms=5000)
    # Grid points: 0, 5000, 10_000
    np.testing.assert_array_equal(grid1, [100.0, 100.0, 200.0])

    # [(0, 100), (10_000, NULL), (20_000, 300)] never holds 100 past 10_000 (NaN until 20_000)
    rows2 = [(0, 100), (10_000, None), (20_000, 300)]
    grid2 = resample_zoh(rows2, start_ms=0, end_ms=25_000, step_ms=5000)
    # Grid points: 0, 5000, 10_000, 15_000, 20_000
    assert grid2[0] == 100.0
    assert grid2[1] == 100.0
    assert np.isnan(grid2[2])
    assert np.isnan(grid2[3])
    assert grid2[4] == 300.0

    # Grid point before the first row is NaN
    grid3 = resample_zoh(rows1, start_ms=-10_000, end_ms=10_000, step_ms=5000)
    # Grid points: -10_000, -5000, 0, 5000
    assert np.isnan(grid3[0])
    assert np.isnan(grid3[1])
    assert grid3[2] == 100.0
    assert grid3[3] == 100.0

    # No output element is 0 unless a row says 0
    rows_zero = [(0, 0), (5000, None)]
    grid_zero = resample_zoh(rows_zero, start_ms=0, end_ms=10_000, step_ms=5000)
    assert grid_zero[0] == 0.0
    assert np.isnan(grid_zero[1])


def test_gross_on_read_layout_transforms() -> None:
    """direct, inverted, and from_minus_to transforms calculate correctly; NaN grid gives NaN."""
    # Channels 1: grid (direct), 2: battery (inverted), 3: solar (direct)
    layout = [
        ("grid", "direct", (1,)),
        ("battery", "inverted", (2,)),
        ("solar", "direct", (3,)),
    ]
    series = {
        1: np.array([500.0, np.nan]),
        2: np.array([200.0, 200.0]),
        3: np.array([1000.0, 1000.0]),
    }
    gross = gross_on_read(series, layout)
    # Index 0: 500 + (-200) + 1000 = 1300
    assert gross[0] == 1300.0
    # Index 1: NaN grid -> gross is NaN
    assert np.isnan(gross[1])

    # Test from_minus_to transform
    layout_diff = [("grid", "from_minus_to", (1, 2))]
    series_diff = {
        1: np.array([1000.0]),
        2: np.array([300.0]),
    }
    assert gross_on_read(series_diff, layout_diff)[0] == 700.0


def test_gross_on_read_null_solar_counts_zero() -> None:
    """A NULL/NaN solar row counts as 0 W, while a NULL/NaN grid or battery makes gross NaN (pinned contract)."""
    layout = [
        ("grid", "direct", (1,)),
        ("battery", "direct", (2,)),
        ("solar", "direct", (3,)),
    ]
    # Point 0: grid 500, battery -300, solar NaN (from NULL marker) -> gross = 500 - 300 + 0 = 200 W
    # Point 1: grid NaN (NULL row), battery -300, solar 1000 -> gross is NaN
    series = {
        1: np.array([500.0, np.nan]),
        2: np.array([-300.0, -300.0]),
        3: np.array([np.nan, 1000.0]),
    }
    gross = gross_on_read(series, layout)
    assert gross[0] == 200.0
    assert np.isnan(gross[1])


def test_load_phase_sign(tmp_path: pytest.TempPathFactory) -> None:
    """load_phase_sign returns -1 when meta phase_invert is '1', and 1 otherwise."""
    db_file = str(tmp_path / "buffer.sqlite")
    db = BufferDB(db_file)
    db.open()

    # Initially phase_invert is not set
    assert load_phase_sign(db._conn) == 1

    # Setting phase_invert via ensure_channels(..., phase_invert=True)
    db.ensure_channels([], [], phase_invert=True)
    assert load_phase_sign(db._conn) == -1

    # Setting phase_invert via ensure_channels(..., phase_invert=False)
    db.ensure_channels([], [], phase_invert=False)
    assert load_phase_sign(db._conn) == 1

