"""Read operations, resampling, and gross reconstruction for the buffer."""

from collections.abc import Mapping, Sequence
import json
import math
import pathlib
import sqlite3

import numpy as np


def open_readonly(path: str) -> sqlite3.Connection:
    """Open a SQLite database in read-only mode."""
    uri = pathlib.Path(path).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def read_range(
    conn: sqlite3.Connection,
    channels: Sequence[int],
    start_ms: int,
    end_ms: int,
) -> dict[int, list[tuple[int, int | None]]]:
    """Read samples for each channel in [start_ms, end_ms) plus the last sample before start_ms."""
    result: dict[int, list[tuple[int, int | None]]] = {}
    for ch in channels:
        seed_cursor = conn.execute(
            "SELECT ts, w FROM samples WHERE ch = ? AND ts < ? ORDER BY ts DESC LIMIT 1",
            (ch, start_ms),
        )
        seed = seed_cursor.fetchone()
        range_cursor = conn.execute(
            "SELECT ts, w FROM samples WHERE ch = ? AND ts >= ? AND ts < ? ORDER BY ts ASC",
            (ch, start_ms, end_ms),
        )
        range_rows = range_cursor.fetchall()
        rows: list[tuple[int, int | None]] = []
        if seed is not None:
            rows.append((seed[0], seed[1]))
        rows.extend(range_rows)
        result[ch] = rows
    return result


def grid_len(start_ms: int, end_ms: int, step_ms: int) -> int:
    """The one sample-count rule for every grid built over a window (D-21).

    ``ceil``, never round-half-to-even: a window of 94612.5 steps at a 32 s grid
    holds 94613 samples, and every array, mask and index over that window is
    sized from this same count. An empty or inverted window holds no sample,
    matching ``resample_zoh``'s early return.
    """
    if end_ms <= start_ms:
        return 0
    return math.ceil((end_ms - start_ms) / step_ms)


def resample_zoh(
    rows: Sequence[tuple[int, int | None]],
    start_ms: int,
    end_ms: int,
    step_ms: int,
) -> np.ndarray:
    """Resample samples to a regular grid using zero-order hold.

    Holding stops at the next row of any kind. NaN, never 0, marks missing data or gaps.
    """
    if end_ms <= start_ms:
        return np.empty(0, dtype=np.float64)
    num_points = grid_len(start_ms, end_ms, step_ms)
    if not rows:
        return np.full(num_points, np.nan, dtype=np.float64)

    grid = start_ms + np.arange(num_points, dtype=np.int64) * step_ms
    row_ts = np.array([r[0] for r in rows], dtype=np.int64)
    row_w = np.array([np.nan if r[1] is None else float(r[1]) for r in rows], dtype=np.float64)

    idx = np.searchsorted(row_ts, grid, side="right") - 1
    result = np.full(num_points, np.nan, dtype=np.float64)
    valid = idx >= 0
    result[valid] = row_w[idx[valid]]
    return result


def load_gross_layout(
    conn: sqlite3.Connection,
) -> list[tuple[str, str, tuple[int, ...]]]:
    """Load and parse the gross layout from meta table."""
    cursor = conn.execute("SELECT value FROM meta WHERE key = ?", ("gross_layout",))
    row = cursor.fetchone()
    if row is None or not row[0]:
        return []
    raw_data = json.loads(row[0])
    return [
        (item["role"], item["transform"], tuple(item["channels"]))
        for item in raw_data
    ]


def gross_bounds(conn: sqlite3.Connection) -> tuple[int, int] | None:
    """Return ``(first_ms, last_ms)`` over the buffer's gross channels, or None.

    The gross channels are the layout's non-solar channels; when every gross
    channel is solar (a solar-only install) the solar ones are used instead
    (engine/reader.py and engine/coverage.py both treat a NULL solar row as 0 W,
    so solar is the last resort, never mixed in). None for an empty layout or an
    empty buffer. Used by the capture window rules and by the panel's aged-trace
    check, so a run that ends before the first gross sample reads as aged (D-11).
    """
    layout = load_gross_layout(conn)
    roles: dict[int, str] = {}
    for role, _transform, channels in layout:
        for ch in channels:
            roles[ch] = role
    if not roles:
        return None
    gross_channels = list(roles)
    all_solar = all(roles[ch] == "solar" for ch in gross_channels)
    chosen = gross_channels if all_solar else [
        ch for ch in gross_channels if roles[ch] != "solar"
    ]
    first_ms: int | None = None
    last_ms: int | None = None
    for ch in chosen:
        row = conn.execute(
            "SELECT MIN(ts), MAX(ts) FROM samples WHERE ch = ?", (ch,)
        ).fetchone()
        if row and row[0] is not None:
            first_ms = row[0] if first_ms is None else min(first_ms, row[0])
            last_ms = row[1] if last_ms is None else max(last_ms, row[1])
    if first_ms is None or last_ms is None:
        return None
    return first_ms, last_ms


def gross_on_read(
    series: Mapping[int, np.ndarray],
    layout: Sequence[tuple[str, str, tuple[int, ...]]],
) -> np.ndarray:
    """Reconstruct gross power from resampled channel series according to layout.

    A NULL solar row counts as 0 W whatever its cause (D-04 stores no gap reason),
    mirroring P1 D-20. This differs from the live aligner for a stale re-reporting solar
    where gross is made unavailable. A NULL grid, battery, or home row makes gross NaN.
    """
    if not layout:
        return np.empty(0, dtype=np.float64)

    first_ch = layout[0][2][0]
    length = len(series[first_ch])
    total = np.zeros(length, dtype=np.float64)

    for role, transform, ch_tuple in layout:
        if transform == "direct":
            val = series[ch_tuple[0]].copy()
        elif transform == "inverted":
            val = -series[ch_tuple[0]]
        elif transform == "from_minus_to":
            val = series[ch_tuple[0]] - series[ch_tuple[1]]
        else:
            raise ValueError(f"Unknown transform: {transform}")

        if role == "solar":
            val = np.where(np.isnan(val), 0.0, val)
            val = np.maximum(val, 0.0)

        total += val

    return total


def load_phase_sign(conn: sqlite3.Connection) -> int:
    """Return phase power multiplier (-1 if inverted, else 1) from meta table."""
    cursor = conn.execute("SELECT value FROM meta WHERE key = ?", ("phase_invert",))
    row = cursor.fetchone()
    if row is not None and row[0] == "1":
        return -1
    return 1

