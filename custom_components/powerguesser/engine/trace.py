"""HA-free power-trace bucketing and run windows for the panel's traces (D-11).

The panel's Power traces card shows the residual the learner scored, per stored
occurrence, downsampled with **min/max buckets in time order** so a one-sample
spike survives (never a stride, D-11); an all-missing bucket is a null pair and
a break in the data is counted. The residual is read through the learner's own
:func:`_load_job_residual`, so a tile equals the series the learner scored.

numpy + stdlib only: no ``homeassistant`` import (``tests/engine/test_no_ha_imports.py``).
References: PANEL-02; D-11; RESEARCH Pattern 3, Pitfall 4.
"""

from collections.abc import Mapping
import math
from typing import Any
import warnings

import numpy as np

from .learning.worker import _load_job_residual

# Buckets per tile and per overlay/compare/residual read. Both sit inside the
# Chart Contract's visual bands (tile 68..269, overlay/compare 172..685) and cap
# the payload a single request can carry (threat T-11-03).
TILE_BUCKETS = 160
TRACE_BUCKETS = 400
# The residual chart's bucket cap (UI-SPEC Chart Contract: the residual read is
# 600 min/max buckets). A 7 d read at the learner grid is chunked by day and each
# chunk reduced before concatenation, so the payload never exceeds 2 * this
# (threat T-11-24).
RESIDUAL_BUCKETS = 600

# One day in milliseconds: the residual read's chunk ceiling (T-11-24), so a fast
# meter's 7 d read is reduced chunk by chunk instead of materialising at once.
_DAY_MS = 86_400_000


def minmax_buckets(
    values: Any, max_buckets: int
) -> tuple[int, list[int | None]]:
    """Return ``(samples_per_bucket, interleaved min/max ints in time order)``.

    ``n <= max_buckets`` short series are sent raw (``k`` 1, one rounded int or
    ``None`` per sample). Otherwise the series is padded to a multiple of the
    bucket size ``k = ceil(n / max_buckets)`` with NaN and reduced per bucket
    with ``np.fmin`` / ``np.fmax`` (NaN-ignoring): an all-NaN bucket gives two
    ``None``, and each bucket's pair is ordered by which extreme came first, so a
    bucket whose minimum follows its maximum emits max then min. ``len(w)`` is at
    most ``2 * max_buckets``.
    """
    arr = np.asarray(values, dtype=np.float64)
    n = int(arr.size)
    if n <= int(max_buckets):
        return 1, [
            None if not np.isfinite(v) else int(round(float(v))) for v in arr
        ]

    k = -(-n // int(max_buckets))  # ceil division: samples per bucket
    pad = (-n) % k
    grid = np.concatenate([arr, np.full(pad, np.nan, dtype=np.float64)]).reshape(
        -1, k
    )
    lo = np.fmin.reduce(grid, axis=1)  # NaN-ignoring; an all-NaN column -> NaN
    hi = np.fmax.reduce(grid, axis=1)
    first_is_min = np.where(np.isnan(grid), np.inf, grid).argmin(axis=1) <= np.where(
        np.isnan(grid), -np.inf, grid
    ).argmax(axis=1)
    out: list[int | None] = []
    for bucket_lo, bucket_hi, lo_first in zip(lo, hi, first_is_min):
        if np.isnan(bucket_lo):
            out += [None, None]
        else:
            first, second = (
                (bucket_lo, bucket_hi) if lo_first else (bucket_hi, bucket_lo)
            )
            out += [int(round(float(first))), int(round(float(second)))]
    return k, out


def gap_count(values: Any) -> int:
    """Return the number of maximal runs of non-finite samples (data gaps)."""
    arr = np.asarray(values, dtype=np.float64)
    missing = ~np.isfinite(arr)
    if not missing.any():
        return 0
    starts = missing & np.concatenate([[True], ~missing[:-1]])
    return int(np.count_nonzero(starts))


def run_window(
    start_ms: int, dur_s: float | None, step_ms: int, now_ms: int | None
) -> tuple[int, int]:
    """Return ``(start_ms, end_ms)`` for one run's trace read.

    The window is the run's own duration plus a tail of ``max(2 grid steps,
    10 % of the run)`` after its end, aligned up to the grid counted from
    ``start_ms``. A missing ``dur_s`` uses 10 grid steps. The end never exceeds
    ``now_ms`` (a run whose tail would reach the future is clipped).
    """
    step = int(step_ms)
    if dur_s is None:
        dur_ms = 10 * step
    else:
        dur_ms = int(round(float(dur_s) * 1000.0))
    tail_ms = max(2 * step, int(round(0.1 * dur_ms)))
    start = int(start_ms)
    end = start + dur_ms + tail_ms
    delta = end - start
    end = start + -(-delta // step) * step
    if now_ms is not None and end > int(now_ms):
        end = int(now_ms)
    return start, end


def read_trace(
    context: Mapping[str, Any],
    start_ms: int,
    end_ms: int,
    max_buckets: int = TILE_BUCKETS,
) -> dict[str, Any]:
    """Read one run's residual and return its Trace dict.

    Builds the learner's own residual for ``[start_ms, end_ms]`` through
    :func:`_load_job_residual`, so a tile shows exactly the series the learner
    scored. Blocking: executor only.
    """
    ctx = dict(context)
    grid_s = int(ctx.get("grid_s", 30) or 30)
    step_ms = grid_s * 1000
    job = {**ctx, "day_bounds_ms": [int(start_ms), int(end_ms)]}
    series, _window_by_key = _load_job_residual(job)
    values = series.residual
    k, w = minmax_buckets(values, int(max_buckets))
    finite = values[np.isfinite(values)]
    min_w = int(round(float(np.min(finite)))) if finite.size else None
    max_w = int(round(float(np.max(finite)))) if finite.size else None
    return {
        "start_ms": int(start_ms),
        "step_ms": int(step_ms),
        "k": int(k),
        "w": w,
        "gaps": gap_count(values),
        "min_w": min_w,
        "max_w": max_w,
    }


def read_residual(
    context: Mapping[str, Any],
    start_ms: int,
    end_ms: int,
    max_buckets: int = RESIDUAL_BUCKETS,
) -> dict[str, Any]:
    """Read the unexplained power over ``[start_ms, end_ms)`` as min/max buckets.

    Same reader as :func:`read_trace` (the learner's own residual), but over an
    arbitrary range up to the 90-day buffer. A 7 d read at the learner grid can be
    hundreds of thousands of samples, so the span is loaded in chunks of at most
    one day, each a whole number of ``k`` grid steps, and every chunk is reduced
    before it is concatenated — the payload is at most ``2 * max_buckets`` values.

    Because every full chunk is a multiple of ``k`` and the last chunk pads to
    ``k`` exactly as one whole read would, the chunked result equals
    :func:`minmax_buckets` over a single unchunked read (a gap run that crosses a
    chunk border is carried, so it is counted once). Blocking: executor only.
    """
    ctx = dict(context)
    grid_s = int(ctx.get("grid_s", 30) or 30)
    step_ms = max(1, grid_s * 1000)
    start = int(start_ms)
    end = int(end_ms)
    if end <= start:
        return _empty_trace(start, step_ms)

    span = end - start
    n = span // step_ms if span % step_ms == 0 else span // step_ms + 1
    if n <= 0:
        return _empty_trace(start, step_ms)
    k = 1 if n <= int(max_buckets) else -(-n // int(max_buckets))

    # Chunks are multiples of ``k`` grid steps and at most one day long, so every
    # chunk boundary is also a bucket boundary; the last chunk pads to ``k`` at its
    # end exactly as the one whole read would.
    per_day = max(k, (_DAY_MS // step_ms) or 1)
    chunk_samples = max(k, (per_day // k) * k)

    w: list[int | None] = []
    gaps = 0
    min_w: int | None = None
    max_w: int | None = None
    prev_missing = False
    pos = start
    while pos < end:
        remaining = end - pos
        take = remaining // step_ms if remaining % step_ms == 0 else remaining // step_ms + 1
        chunk_end = pos + min(chunk_samples, take) * step_ms
        if chunk_end > end:
            chunk_end = end
        series, _window_by_key = _load_job_residual(
            {**ctx, "day_bounds_ms": [int(pos), int(chunk_end)]}
        )
        values = np.asarray(series.residual, dtype=np.float64)
        missing = ~np.isfinite(values)
        if missing.any():
            # A run that continues from the previous chunk is not a new gap.
            run_start = missing & np.concatenate([[not prev_missing], ~missing[:-1]])
            gaps += int(np.count_nonzero(run_start))
        if missing.size:
            prev_missing = bool(missing[-1])
        finite = values[np.isfinite(values)]
        if finite.size:
            lo = int(round(float(np.min(finite))))
            hi = int(round(float(np.max(finite))))
            min_w = lo if min_w is None else min(min_w, lo)
            max_w = hi if max_w is None else max(max_w, hi)
        pairs, _empty = _reduce_pairs(values, k)
        w += pairs
        pos = chunk_end
    return {
        "start_ms": start,
        "step_ms": int(step_ms),
        "k": int(k),
        "w": w,
        "gaps": int(gaps),
        "min_w": min_w,
        "max_w": max_w,
    }


def _empty_trace(start_ms: int, step_ms: int) -> dict[str, Any]:
    """The empty-range residual payload: no buckets and null extremes."""
    return {
        "start_ms": int(start_ms),
        "step_ms": int(step_ms),
        "k": 1,
        "w": [],
        "gaps": 0,
        "min_w": None,
        "max_w": None,
    }


def read_run(context: Mapping[str, Any], start_ms: int, end_ms: int) -> np.ndarray:
    """The raw residual array of one run's window, aligned at ``start_ms`` (D-13).

    Same reader as :func:`read_trace` (the learner's own residual), but the
    unbucketed values, so :func:`align_stats` can take per-sample percentiles
    across runs. Blocking: executor only.
    """
    job = {**dict(context), "day_bounds_ms": [int(start_ms), int(end_ms)]}
    series, _window_by_key = _load_job_residual(job)
    return np.asarray(series.residual, dtype=np.float64)


def _round_or_none(value: float) -> int | None:
    """A finite float rounded to an int, or None (never a coerced 0)."""
    return None if not np.isfinite(value) else int(round(float(value)))


def align_stats(
    runs: list[np.ndarray], max_buckets: int
) -> dict[str, Any] | None:
    """Per-sample median, p10 and p90 across rise-aligned runs (D-13).

    The runs are stacked into an ``(n, L)`` NaN-padded matrix (index 0 is the
    rise, so every run is aligned at its switch-on step); ``n`` counts only the
    runs that carry a finite sample. For every aligned sample the median, the
    10th and the 90th percentile are taken *across the runs*. The median draws
    only while at least ``ceil(n / 2)`` runs cover the sample; the band needs at
    least 3 runs, so below that ``p10`` and ``p90`` are ``None`` while the median
    is still returned. Only afterwards are the three finished series reduced for
    display (the payload cap): the median goes through
    :func:`minmax_buckets` (interleaved min/max pairs), ``p10`` keeps the lowest
    of its per-sample values in a bucket and ``p90`` the highest (one value per
    bucket, so the drawn band never hides part of the per-sample band). No
    statistic is computed over the samples of a bucket. Returns ``None`` only when
    no run has a finite sample.
    """
    arrays = [
        np.asarray(run, dtype=np.float64)
        for run in runs
        if np.asarray(run).size and bool(np.isfinite(np.asarray(run)).any())
    ]
    n = len(arrays)
    if n == 0:
        return None
    length = max(int(arr.size) for arr in arrays)
    matrix = np.full((n, length), np.nan, dtype=np.float64)
    for i, arr in enumerate(arrays):
        matrix[i, : arr.size] = arr

    cover = np.isfinite(matrix).sum(axis=0)
    need = math.ceil(n / 2)
    with warnings.catch_warnings():
        # np.nanmedian warns on an all-NaN column (a sample no run covers), which
        # is expected here: the value is then discarded by the support rule below.
        warnings.simplefilter("ignore", RuntimeWarning)
        median = np.nanmedian(matrix, axis=0)
        median = np.where(cover >= need, median, np.nan)
        p10 = np.nanpercentile(matrix, 10.0, axis=0) if n >= 3 else None
        p90 = np.nanpercentile(matrix, 90.0, axis=0) if n >= 3 else None

    k = 1 if length <= int(max_buckets) else -(-length // int(max_buckets))
    median_w, empty = _reduce_pairs(median, k)
    if p10 is None or p90 is None:
        return {"n": n, "k": k, "median": median_w, "p10": None, "p90": None}
    return {
        "n": n,
        "k": k,
        "median": median_w,
        "p10": _reduce_single(p10, k, empty, keep_min=True),
        "p90": _reduce_single(p90, k, empty, keep_min=False),
    }


def _reduce_pairs(series: np.ndarray, k: int) -> tuple[list[int | None], np.ndarray]:
    """The interleaved min/max pairs of ``series`` in ``k``-sized buckets.

    Returns the pairs (as :func:`minmax_buckets` does, a short series raw) and the
    per-bucket all-NaN mask, so p10/p90 can be nulled wherever the median is.
    """
    if k <= 1:
        out = [_round_or_none(v) for v in series]
        empty = ~np.isfinite(series)
        return out, empty
    pad = (-series.size) % k
    grid = np.concatenate([series, np.full(pad, np.nan, dtype=np.float64)]).reshape(
        -1, k
    )
    with np.errstate(all="ignore"):
        lo = np.fmin.reduce(grid, axis=1)
        hi = np.fmax.reduce(grid, axis=1)
    empty = np.isnan(lo)
    first_is_min = np.where(np.isnan(grid), np.inf, grid).argmin(axis=1) <= np.where(
        np.isnan(grid), -np.inf, grid
    ).argmax(axis=1)
    out: list[int | None] = []
    for bucket_lo, bucket_hi, lo_first in zip(lo, hi, first_is_min):
        if np.isnan(bucket_lo):
            out += [None, None]
        else:
            first, second = (
                (bucket_lo, bucket_hi) if lo_first else (bucket_hi, bucket_lo)
            )
            out += [_round_or_none(first), _round_or_none(second)]
    return out, empty


def _reduce_single(
    series: np.ndarray, k: int, empty: np.ndarray, *, keep_min: bool
) -> list[int | None]:
    """One value per ``k``-sized bucket: the lowest (p10) or highest (p90) sample.

    An entry is null wherever the bucket's median is null (``empty``), so the band
    is drawn only where the median draws.
    """
    if k <= 1:
        return [None if empty[i] else _round_or_none(v) for i, v in enumerate(series)]
    pad = (-series.size) % k
    grid = np.concatenate([series, np.full(pad, np.nan, dtype=np.float64)]).reshape(
        -1, k
    )
    with np.errstate(all="ignore"):
        reduced = np.fmin.reduce(grid, axis=1) if keep_min else np.fmax.reduce(grid, axis=1)
    return [
        None if empty[i] or not np.isfinite(v) else _round_or_none(v)
        for i, v in enumerate(reduced)
    ]
