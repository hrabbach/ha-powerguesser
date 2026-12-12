"""HA-free back-fill engine: window, day slices, target replay, hour bins, rows.

Phase 15 (D-12, D-13, D-14). Pure numpy + stdlib (``zoneinfo``) plus the existing
online detector; no ``homeassistant`` import (``tests/engine/test_no_ha_imports.py``).
Every numeric definition (coverage, hour binning, zero-based rows, the local-day
table) lives here, never duplicated on the HA side.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
import math
from zoneinfo import ZoneInfo

import numpy as np

from .detect.online import OnlineDetector, compile_model

# The window uses UTC hours; statistics hours are UTC epoch hours (Pitfall 6).
_HOUR_MS = 3_600_000


@dataclass(frozen=True, slots=True)
class HourBin:
    """One UTC hour's replayed energy and coverage.

    ``coverage`` is ``finite / expected`` (an exact division, so 108 / 120 == 0.9);
    ``kept`` is the D-12 decision (coverage >= coverage_min, with the window's
    first and last hour kept only when every step is covered). ``finite`` and
    ``expected`` are carried beside the ratio so the local-day table can aggregate
    a day's coverage honestly.
    """

    start_ms: int
    kwh: float
    coverage: float
    kept: bool
    finite: int = 0
    expected: int = 0


def _ceil_to(value: int, unit: int) -> int:
    """Round ``value`` up to the next multiple of ``unit`` (exact keeps its value)."""
    return -(-int(value) // int(unit)) * int(unit)


def window_start_ms(
    now_ms: int,
    step_ms: int,
    retention_days: int,
    buffer_first_ms: int | None,
) -> int:
    """The replay window start: the later of now - retention and the buffer start.

    ``now_ms - retention_days * 86_400_000`` is clipped to ``buffer_first_ms``
    (the buffer's first gross sample; None means no clip), rounded up to the UTC
    hour and then up to the next multiple of ``step_ms``. Rounding up drops the
    partial first buffered hour, so D-12's first-partial-hour rule holds on a
    young install too and no empty pre-install day is replayed.
    """
    base = int(now_ms) - int(retention_days) * 86_400_000
    if buffer_first_ms is not None:
        base = max(base, int(buffer_first_ms))
    hour_aligned = _ceil_to(base, _HOUR_MS)
    return _ceil_to(hour_aligned, int(step_ms))


def backfill_window(
    now_ms: int,
    first_live_hour_ms: int,
    step_ms: int,
    retention_days: int,
    buffer_first_ms: int | None,
) -> tuple[int, int]:
    """Return ``(start_ms, end_ms)`` for the replay window.

    ``end_ms`` is ``first_live_hour_ms`` and must be a multiple of 3_600_000 (a
    full UTC hour), else ``ValueError``. ``ValueError`` is also raised when the
    window is shorter than one hour (the caller maps it to ``already_covered``:
    live history already reaches back to the start of the buffered data).
    """
    end_ms = int(first_live_hour_ms)
    if end_ms % _HOUR_MS != 0:
        raise ValueError("first_live_hour_ms must be a multiple of 3_600_000")
    start_ms = window_start_ms(now_ms, step_ms, retention_days, buffer_first_ms)
    if end_ms - start_ms < _HOUR_MS:
        raise ValueError("back-fill window shorter than one hour")
    return start_ms, end_ms


def local_day_slices(grid_ts_ms: np.ndarray, tz_name: str) -> list[tuple[int, int]]:
    """Index ranges ``(i0, i1)`` for each local calendar date, ascending.

    Each grid point is bucketed by the local date of its start (the dashboard's
    own rule), so the per-day progress and the day table agree around DST and in
    half-hour zones (Pitfall 6).
    """
    arr = np.asarray(grid_ts_ms, dtype=np.int64)
    tz = ZoneInfo(tz_name)
    slices: list[tuple[int, int]] = []
    start = 0
    prev_date = None
    for i in range(len(arr)):
        date = datetime.fromtimestamp(int(arr[i]) / 1000.0, tz).date()
        if prev_date is None:
            prev_date = date
            start = i
            continue
        if date != prev_date:
            slices.append((start, i))
            start = i
            prev_date = date
    if len(arr):
        slices.append((start, len(arr)))
    return slices


def covered_mask(
    residual: np.ndarray, phases: Mapping[str, np.ndarray] | None
) -> np.ndarray:
    """Boolean array: finite residual, and all three finite phases when used.

    Phases are used only when ``l1``, ``l2`` and ``l3`` are all present (the
    ``replay_online`` rule, D-13). A NULL grid, battery or home value or a
    missing used phase makes the step a coverage gap.
    """
    arr = np.asarray(residual, dtype=np.float64)
    mask = np.isfinite(arr)
    if phases and all(k in phases for k in ("l1", "l2", "l3")):
        for key in ("l1", "l2", "l3"):
            mask &= np.isfinite(np.asarray(phases[key], dtype=np.float64))
    return mask


def replay_target_energy(
    actives: Sequence[tuple[str, Mapping]],
    residual: np.ndarray,
    grid_ts_ms: np.ndarray,
    *,
    target: str,
    grid_s: int,
    threshold_w: float,
    suppress_alignment: bool,
    phases: Mapping[str, np.ndarray] | None,
    day_slices: Sequence[tuple[int, int]],
    on_day: Callable[[int, int], None] | None = None,
) -> np.ndarray:
    """Per-step Wh for ``target`` over the gridded residual, one detector for all.

    One ``OnlineDetector`` is built from ``compile_model(key, artefact)`` for each
    ``(key, artefact)`` in ``actives`` in the given order (live parity: uuid keys,
    the live compile set), and every active competes for edges, so the target's
    slice is what live detection would have counted (D-04 amended, D-20). Only a
    positive ``energy_wh_delta[target]`` is booked (live books positive deltas
    only); NaN steps pass through unchanged (D-13). The detector is never flushed
    — live ``_drain_step`` never flushes, and per-step energy is already collected
    in ``step`` (review: drop the end-of-replay flush). ``on_day(i, n)`` is called
    after each day slice (``i`` 1-based).
    """
    models = [compile_model(str(key), artefact) for key, artefact in actives]
    detector = OnlineDetector(
        models,
        grid_s=int(grid_s),
        threshold_w=float(threshold_w),
        suppress_alignment=bool(suppress_alignment),
    )
    arr = np.asarray(residual, dtype=np.float64)
    ts = np.asarray(grid_ts_ms, dtype=np.int64)
    phase_arr: Mapping[str, np.ndarray] | None = None
    if phases and all(k in phases for k in ("l1", "l2", "l3")):
        phase_arr = phases

    out = np.zeros(len(arr), dtype=np.float64)
    n_days = len(day_slices)
    for day_i, (i0, i1) in enumerate(day_slices, start=1):
        for i in range(int(i0), int(i1)):
            ph = None
            if phase_arr is not None:
                ph = (
                    float(phase_arr["l1"][i]),
                    float(phase_arr["l2"][i]),
                    float(phase_arr["l3"][i]),
                )
            step_result = detector.step(float(ts[i]) / 1000.0, float(arr[i]), ph)
            delta = float(step_result.energy_wh_delta.get(target, 0.0))
            if delta > 0.0:
                out[i] = delta
        if on_day is not None:
            on_day(day_i, n_days)
    return out


def hour_bins(
    grid_ts_ms: np.ndarray,
    step_energy_wh: np.ndarray,
    covered: np.ndarray,
    *,
    coverage_min: float,
) -> list[HourBin]:
    """Bin per-step energy into UTC hours with the D-12 coverage rule.

    One ``HourBin`` per UTC hour present in the grid, ascending. ``expected`` is
    the count of grid points in the hour; ``coverage = finite / expected``;
    ``kept = coverage >= coverage_min``, except that the first and last hour are
    kept only when every one of their steps is covered (D-12: the window's first
    and last partial hours are dropped whatever the threshold). ``kwh`` is the
    summed energy (Wh -> kWh, 6 decimals, unscaled).
    """
    ts = np.asarray(grid_ts_ms, dtype=np.int64)
    energy = np.asarray(step_energy_wh, dtype=np.float64)
    # ``covered`` is the boolean mask from ``covered_mask`` (one flag per grid
    # step): a False step is a coverage gap and must never be counted as finite.
    fin = np.asarray(covered).astype(bool).astype(np.float64)
    if len(ts) == 0:
        return []
    hour_idx = ts // _HOUR_MS
    h0 = int(hour_idx.min())
    h1 = int(hour_idx.max())
    n_hours = h1 - h0 + 1
    offs = hour_idx - h0
    wh = np.bincount(offs, weights=energy, minlength=n_hours)
    finite = np.bincount(offs, weights=fin, minlength=n_hours)
    expected = np.bincount(offs, minlength=n_hours)

    bins: list[HourBin] = []
    for j in range(n_hours):
        exp = int(expected[j])
        fnt = int(finite[j])
        cov = (float(fnt) / float(exp)) if exp > 0 else 0.0
        kept = exp > 0 and cov >= float(coverage_min)
        if j == 0 or j == n_hours - 1:
            kept = exp > 0 and fnt == exp
        bins.append(
            HourBin(
                start_ms=(h0 + j) * _HOUR_MS,
                kwh=round(float(wh[j]) / 1000.0, 6),
                coverage=cov,
                kept=kept,
                finite=fnt,
                expected=exp,
            )
        )
    return bins


def zero_based_rows(
    bins: Sequence[HourBin],
) -> tuple[list[tuple[int, float, float]], float]:
    """Zero-based rows for the kept bins: ``[(start_ms, kwh, sum_kwh), ...]``.

    Ascending; ``sum_kwh`` is the running total from 0.0 (so the first row's sum
    equals its own energy). Returns ``(rows, shift_kwh)`` where ``shift_kwh`` is
    the last running sum (the exact ``+T`` the live chain is shifted by), 0.0
    with no rows.
    """
    rows: list[tuple[int, float, float]] = []
    running = 0.0
    for b in bins:
        if not b.kept:
            continue
        running = round(running + float(b.kwh), 6)
        rows.append((int(b.start_ms), float(b.kwh), running))
    return rows, running


def day_table(bins: Sequence[HourBin], tz_name: str) -> list[dict]:
    """The per-local-day table (kWh, coverage %, skipped hours, gap flag).

    Each hour is bucketed by the local date of its start (Pitfall 6). ``kwh`` is
    the sum of the day's kept hours rounded to 6 decimals, or ``None`` when the
    day has no kept hour; ``coverage_pct`` is the day's finite/expected share
    times 100, rounded to 1 decimal; ``skipped_hours`` counts the day's hours
    that got no row; ``gap`` is ``skipped_hours > 0``. Ascending by date.
    """
    tz = ZoneInfo(tz_name)
    per_day: dict[str, dict] = {}
    order: list[str] = []
    for b in bins:
        if b.expected <= 0:
            continue
        date = datetime.fromtimestamp(int(b.start_ms) / 1000.0, tz).date().isoformat()
        entry = per_day.get(date)
        if entry is None:
            entry = {"kept_kwh": 0.0, "kept_count": 0, "finite": 0, "expected": 0, "hours": 0}
            per_day[date] = entry
            order.append(date)
        entry["finite"] += int(b.finite)
        entry["expected"] += int(b.expected)
        entry["hours"] += 1
        if b.kept:
            entry["kept_kwh"] += float(b.kwh)
            entry["kept_count"] += 1

    table: list[dict] = []
    for date in sorted(order):
        entry = per_day[date]
        exp = int(entry["expected"])
        skipped = int(entry["hours"]) - int(entry["kept_count"])
        kwh = round(float(entry["kept_kwh"]), 6) if entry["kept_count"] else None
        coverage_pct = round(100.0 * float(entry["finite"]) / float(exp), 1) if exp else 0.0
        table.append(
            {
                "date": date,
                "kwh": kwh,
                "coverage_pct": coverage_pct,
                "skipped_hours": skipped,
                "gap": skipped > 0,
            }
        )
    return table
