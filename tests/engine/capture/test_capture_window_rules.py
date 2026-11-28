"""Engine tests for the HA-free capture window rules (CAP-01 refusals, DST).

Plan 08-03 Task 1. ``resolve_window`` validates a retroactive window before any
snap runs: it refuses a window outside the buffer, across a sample gap or too
short for the meter's grid, each with its own stated reason. ``local_to_utc_ms``
resolves a naive local time in a named time zone and refuses a wall time in the
repeated (ambiguous) or skipped (nonexistent) DST hour.
"""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from custom_components.powerguesser.engine.capture import window as cap_window
from custom_components.powerguesser.engine.capture.window import (
    REFUSAL_CODES,
    CaptureRefused,
    local_to_utc_ms,
    resolve_window,
)
from custom_components.powerguesser.engine.coverage import channel_coverage
from custom_components.powerguesser.engine.reader import open_readonly, read_range
from tests.fixtures.learning.synth import (
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_SOLAR,
    SynthSpec,
    build_buffer,
)

TZ = "Europe/Berlin"
END_MS = 1_700_000_000_000
GRID_S = 30
GRID_MS = GRID_S * 1000
HOUR_MS = 3_600_000


def _utc(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def _build(tmp_path: Path, spec: SynthSpec | None = None) -> tuple[str, Any]:
    path = str(tmp_path / "buffer.sqlite")
    data = build_buffer(path, spec or SynthSpec(days=4), END_MS)
    return path, data


def _resolve(path: str, start: int, end: int, *, now_ms: int | None = None,
             enabled: list[str] | None = None, grid_s: int = GRID_S) -> tuple[int, int]:
    return resolve_window(
        _utc(start),
        _utc(end),
        tz_name=TZ,
        now_ms=now_ms if now_ms is not None else END_MS + 10 * HOUR_MS,
        grid_s=grid_s,
        enabled_event_types=enabled if enabled is not None else ["step", "cycle_shape", "continuous"],
        buffer_path=path,
    )


# --- local_to_utc_ms / DST -------------------------------------------------


def test_local_time_dst_rules() -> None:
    """A wall time in a repeated hour is ambiguous, in a skipped hour nonexistent."""
    with pytest.raises(CaptureRefused) as amb:
        local_to_utc_ms(datetime(2026, 10, 25, 2, 30), TZ)
    assert amb.value.code == "ambiguous_local_time"

    with pytest.raises(CaptureRefused) as non:
        local_to_utc_ms(datetime(2026, 3, 29, 2, 30), TZ)
    assert non.value.code == "nonexistent_local_time"

    # 01:30 local on the fall-back day is unambiguous (CEST, +2 -> 23:30Z prior day).
    got = local_to_utc_ms(datetime(2026, 10, 25, 1, 30), TZ)
    assert got == int(
        datetime(2026, 10, 24, 23, 30, tzinfo=timezone.utc).timestamp() * 1000
    )

    # An aware datetime is used as given.
    aware = datetime(2026, 10, 25, 1, 30, tzinfo=timezone.utc)
    assert local_to_utc_ms(aware, TZ) == int(aware.timestamp() * 1000)


def test_refusal_codes_vocabulary() -> None:
    """REFUSAL_CODES holds exactly the nine documented codes."""
    assert set(REFUSAL_CODES) == {
        "invalid_window",
        "future_end",
        "window_too_long",
        "too_short_for_rate",
        "interval_too_coarse",
        "outside_buffer",
        "across_gap",
        "ambiguous_local_time",
        "nonexistent_local_time",
    }
    assert cap_window.MAX_PAIR_S == 21600


# --- resolve_window refusals ----------------------------------------------


def test_window_refusal_order_and_codes(tmp_path: Path) -> None:
    """Each refusal case raises its own code in the documented order."""
    path, data = _build(tmp_path)
    first_ms = min(data.rows[ENTITY_GRID][0][0], data.rows[ENTITY_BATTERY][0][0])
    last_ms = max(data.rows[ENTITY_GRID][-1][0], data.rows[ENTITY_BATTERY][-1][0])
    base = first_ms + 2 * HOUR_MS

    with pytest.raises(CaptureRefused) as e1:
        _resolve(path, base, base)  # end == start
    assert e1.value.code == "invalid_window"

    with pytest.raises(CaptureRefused) as e2:
        _resolve(path, base, base + HOUR_MS, now_ms=base + 60_000)  # future end
    assert e2.value.code == "future_end"

    with pytest.raises(CaptureRefused) as e3:
        _resolve(path, base, base + 6 * HOUR_MS + 1000)  # 6 h + 1 s
    assert e3.value.code == "window_too_long"

    with pytest.raises(CaptureRefused) as e4:
        _resolve(path, base, base + GRID_MS)  # one grid step long
    assert e4.value.code == "too_short_for_rate"

    with pytest.raises(CaptureRefused) as e5:
        _resolve(path, base, base + 5 * 60_000, enabled=["cycle_shape", "continuous"])
    assert e5.value.code == "interval_too_coarse"

    with pytest.raises(CaptureRefused) as e6:
        _resolve(path, first_ms - HOUR_MS, first_ms - HOUR_MS + 5 * 60_000)
    assert e6.value.code == "outside_buffer"

    with pytest.raises(CaptureRefused) as e7:
        end = last_ms + GRID_MS + 1000
        _resolve(path, end - 5 * 60_000, end)
    assert e7.value.code == "outside_buffer"

    # A NULL gross row inside a window -> across_gap: a gap is the NULL marker the
    # writer leaves for an outage, never a spacing between two rows.
    grid_ch = data.channel_ids[ENTITY_GRID]
    slot2 = first_ms + 12 * HOUR_MS
    conn = sqlite3.connect(path)
    conn.execute(
        "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, NULL)",
        (slot2 + 150_000, grid_ch),
    )
    conn.commit()
    conn.close()
    with pytest.raises(CaptureRefused) as e9:
        _resolve(path, slot2 + 10_000, slot2 + 300_000)
    assert e9.value.code == "across_gap"


def test_window_accepts_edge_values(tmp_path: Path) -> None:
    """Boundary values (6 h, 2 grid steps, a 150 s spacing, a NULL solar row) pass."""
    path, data = _build(tmp_path)
    grid_rows = data.rows[ENTITY_GRID]
    first_ms = grid_rows[0][0]
    base = first_ms + 18 * HOUR_MS

    # Exactly 6 h.
    s, e = _resolve(path, base, base + 6 * HOUR_MS)
    assert (s, e) == (base, base + 6 * HOUR_MS)

    # Exactly 2 grid steps.
    s2, e2 = _resolve(path, base, base + 2 * GRID_MS)
    assert e2 - s2 == 2 * GRID_MS

    # A NULL solar row inside a window is accepted (solar NULL reads as 0 W).
    solar_ch = data.channel_ids[ENTITY_SOLAR]
    slot = base + 60 * 60_000
    conn = sqlite3.connect(path)
    conn.execute(
        "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, NULL)",
        (slot + 150_000, solar_ch),
    )
    conn.commit()
    conn.close()
    s3, _ = _resolve(path, slot, slot + 300_000)
    assert s3 == slot

    # A slower source (150 s spacing at grid 30) is accepted: native spacing is
    # not a gap, only a NULL row is.
    slow_path, slow_data = _build(
        tmp_path / "slow", SynthSpec(days=3, interval_s=(150.0, 150.0))
    )
    slow_first = slow_data.rows[ENTITY_GRID][0][0]
    slow_base = slow_first + 2 * HOUR_MS
    s4, e4 = _resolve(slow_path, slow_base, slow_base + 300_000)
    assert e4 - s4 == 300_000


def test_window_refuses_null_marker_at_either_scan_edge(tmp_path: Path) -> None:
    """A NULL marker near the window's leading or trailing scan edge is refused.

    The scan range is [win_lo, win_hi) — the window plus its snap margin — so a
    marker just inside either bound must refuse the window (CAP-01). A marker just
    before win_lo is the ``read_range`` seed and is deliberately tolerated: it may
    legitimately sit in an earlier gap, outside the window.
    """
    path, data = _build(tmp_path)
    grid_ch = data.channel_ids[ENTITY_GRID]
    first_ms = min(data.rows[ENTITY_GRID][0][0], data.rows[ENTITY_BATTERY][0][0])
    margin_ms = 120 * 1000  # DEFAULT_CONFIG.snap_margin_s

    def _insert_null(ts: int) -> None:
        conn = sqlite3.connect(path)
        conn.execute(
            "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, NULL)",
            (ts, grid_ch),
        )
        conn.commit()
        conn.close()

    # Trailing edge: a marker one millisecond inside the scan's upper bound.
    base = first_ms + 14 * HOUR_MS
    win_hi = min(
        max(data.rows[ENTITY_GRID][-1][0], data.rows[ENTITY_BATTERY][-1][0]) + GRID_MS,
        base + 300_000 + margin_ms,
    )
    _insert_null(win_hi - 1)
    with pytest.raises(CaptureRefused) as trail:
        _resolve(path, base, base + 300_000)
    assert trail.value.code == "across_gap"

    # Leading edge: a marker one millisecond inside the scan's lower bound.
    base2 = first_ms + 16 * HOUR_MS
    _insert_null(base2 - margin_ms + 1)
    with pytest.raises(CaptureRefused) as lead:
        _resolve(path, base2, base2 + 300_000)
    assert lead.value.code == "across_gap"

    # A marker just before win_lo is the seed, never a refusal on its own.
    base3 = first_ms + 18 * HOUR_MS
    _insert_null(base3 - margin_ms - 1)
    s3, e3 = _resolve(path, base3, base3 + 300_000)
    assert (s3, e3) == (base3, base3 + 300_000)


def test_window_accepts_constant_load_plateau(tmp_path: Path) -> None:
    """A window over a constant-load run is accepted, not refused as a gap.

    Regression for the reported 0.3.0 refusal ("The window crosses a gap in the
    buffer (08:44:00.553000+00:00 to 09:30:00+00:00)"): the buffer holds one row
    per state change, so a 46-minute run whose load never changes is two rows far
    apart. ``channel_coverage`` reads that stretch as one covered segment
    (``gap_count`` 0), and the window must agree with it.
    """
    path, data = _build(tmp_path)
    grid_ch = data.channel_ids[ENTITY_GRID]
    first_ms = min(data.rows[ENTITY_GRID][0][0], data.rows[ENTITY_BATTERY][0][0])
    base = first_ms + 10 * HOUR_MS
    plateau_ms = 46 * 60_000

    # Keep the rise and the fall, drop every native row between them: what the
    # recorder hands the bootstrap for a run that never changes value.
    conn = sqlite3.connect(path)
    conn.execute(
        "DELETE FROM samples WHERE ch = ? AND ts > ? AND ts < ?",
        (grid_ch, base, base + plateau_ms),
    )
    conn.commit()
    conn.close()

    conn = open_readonly(path)
    try:
        rows = read_range(conn, [grid_ch], base - 120_000, base + plateau_ms)
    finally:
        conn.close()
    cov = channel_coverage(rows[grid_ch], base, base + plateau_ms)
    assert cov.gap_count == 0
    assert cov.days > 0

    s, e = _resolve(path, base, base + plateau_ms)
    assert (s, e) == (base, base + plateau_ms)
