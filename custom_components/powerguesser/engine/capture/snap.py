"""HA-free capture snap: extract pairing on a window, pair selection, result block.

The snap reuses the learner's own residual construction and pairing so a
captured episode equals the row the extract stage would have produced for that
run (Pattern 1). The one exception is a lone stale marker inside the capture's
scan, which only the snap holds (H1, GitHub issue #5; see
``_hold_lone_markers``). numpy only, no Home Assistant import.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from math import ceil
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from ..learning import episodes
from ..learning.worker import _load_job_residual
from ..reader import (
    gross_on_read,
    load_gross_layout,
    open_readonly,
    read_range,
    resample_zoh,
)
from .config import DEFAULT_CONFIG, CaptureConfig
from .grid import align_down, align_up


def retro_ranges(
    start_ms: int, end_ms: int, config: CaptureConfig = DEFAULT_CONFIG
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return the rise and fall search ranges for a retroactive window.

    The snap searches the whole window (GitHub #5): the rise in
    [start - margin, end] and the fall in [start, end + margin] (inclusive), so
    a run whose steps lie well inside a loosely drawn window is still a
    candidate; the margin only lets a bound drawn slightly late (start) or
    early (end) still reach the step. The pair score (distance of the rise to
    the start plus the fall to the end) and the ambiguity rule are unchanged,
    so two comparable runs inside one window are ambiguous.
    """
    margin = config.snap_margin_s * 1000
    return ((start_ms - margin, end_ms), (start_ms, end_ms + margin))


def live_ranges(
    press_start_ms: int,
    press_stop_ms: int,
    now_ms: int,
    config: CaptureConfig = DEFAULT_CONFIG,
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return the live rise/fall search ranges for a started/stopped capture.

    The rise is searched asymmetrically around the start press
    (``live_rise_before_s`` / ``live_rise_after_s``); the fall runs from
    ``live_fall_before_s`` before the stop press up to the newest sample
    (``now_ms``).
    """
    rise_range = (
        press_start_ms - config.live_rise_before_s * 1000,
        press_start_ms + config.live_rise_after_s * 1000,
    )
    fall_range = (press_stop_ms - config.live_fall_before_s * 1000, now_ms)
    return rise_range, fall_range


def _pairs_in_ranges(
    r: np.ndarray,
    *,
    start_ms: int,
    step_ms: int,
    threshold_w: float,
    rise_range_ms: tuple[int, int],
    fall_range_ms: tuple[int, int],
    ref_start_ms: int,
    ref_end_ms: int,
    enabled_event_types: Sequence[str],
) -> tuple[list[tuple[float, int, int]], dict[str, np.ndarray]]:
    """Return the candidate pairs (score, rise_t, index) inside both ranges.

    Uses the learner's own ``detect_edges_spanned`` ->
    ``suppress_alignment_artefacts_spanned`` -> ``pair_switched`` so a captured
    episode equals the extract row (Pattern 1), rise edge span included (D-27).
    """
    idx, delta, span = episodes.detect_edges_spanned(r, threshold_w)
    idx, delta, span = episodes.suppress_alignment_artefacts_spanned(
        idx, delta, span, enabled_event_types=enabled_event_types
    )
    table = episodes.pair_switched(r, idx, delta, step_ms / 1000.0, spans=span)
    rise_lo, rise_hi = rise_range_ms
    fall_lo, fall_hi = fall_range_ms
    scored: list[tuple[float, int, int]] = []
    for k in range(len(table["start_i"])):
        rise_t = start_ms + int(table["start_i"][k]) * step_ms
        fall_t = start_ms + int(table["end_i"][k]) * step_ms
        if not (rise_lo <= rise_t <= rise_hi):
            continue
        if not (fall_lo <= fall_t <= fall_hi):
            continue
        score = abs(rise_t - ref_start_ms) + abs(fall_t - ref_end_ms)
        scored.append((score, rise_t, k))
    return scored, table


def _pre_level(r: np.ndarray, edge_i: int, n: int) -> float | None:
    """Median of the last ``n`` finite samples ending at the rise edge sample."""
    lo = max(0, edge_i - n + 1)
    window = r[lo : edge_i + 1]
    finite = window[np.isfinite(window)]
    if len(finite) == 0:
        return None
    return float(np.median(finite))


def _none_outcome(
    r: np.ndarray,
    *,
    start_ms: int,
    step_ms: int,
    threshold_w: float,
    rise_range_ms: tuple[int, int],
    fall_range_ms: tuple[int, int],
    ref_start_ms: int,
    ref_end_ms: int,
    idx: np.ndarray,
    delta: np.ndarray,
    gross: np.ndarray | None,
    enabled_event_types: Sequence[str],
    config: CaptureConfig,
) -> dict[str, Any]:
    """Build the ``none`` result, choosing no_off_edge / metered_or_flat / no_edge_pair."""
    rise_lo, rise_hi = rise_range_ms
    rise_edges = [
        (int(i), float(d))
        for i, d in zip(idx, delta)
        if d > 0 and d >= threshold_w and rise_lo <= start_ms + int(i) * step_ms <= rise_hi
    ]
    reason = "no_edge_pair"
    flags: list[str] = []
    if rise_edges:
        reason = "no_off_edge"
        edge_i, rise_delta = rise_edges[0]
        pre = _pre_level(r, edge_i, config.pre_level_samples)
        finite_idx = np.flatnonzero(np.isfinite(r))
        if pre is not None and len(finite_idx):
            last = float(r[int(finite_idx[-1])])
            if last >= pre + config.live_still_on_frac * rise_delta:
                flags.append("still_on")
    elif gross is not None:
        gross_scored, _gross_table = _pairs_in_ranges(
            gross,
            start_ms=start_ms,
            step_ms=step_ms,
            threshold_w=threshold_w,
            rise_range_ms=rise_range_ms,
            fall_range_ms=fall_range_ms,
            ref_start_ms=ref_start_ms,
            ref_end_ms=ref_end_ms,
            enabled_event_types=enabled_event_types,
        )
        if gross_scored:
            reason = "metered_or_flat"
    return {
        "verdict": "none",
        "reason_code": reason,
        "row": None,
        "candidates": [],
        "edges_inside": [],
        "quality_flags": flags,
    }


def select_and_judge(
    r: np.ndarray,
    *,
    start_ms: int,
    step_ms: int,
    threshold_w: float,
    rise_range_ms: tuple[int, int],
    fall_range_ms: tuple[int, int],
    ref_start_ms: int,
    ref_end_ms: int,
    enabled_event_types: Sequence[str],
    config: CaptureConfig = DEFAULT_CONFIG,
    gross: np.ndarray | None = None,
    native_gap_s: float | None = None,
) -> dict[str, Any]:
    """Select the best rise/fall pair in the ranges and judge the verdict (CAP-04).

    Returns ``{"verdict", "reason_code", "row", "candidates", "edges_inside",
    "quality_flags"}``. ``ambiguous`` when a runner-up pair scores within
    ``config.ambiguity_ratio`` of the best (candidates best first, ties by the
    earlier rise). ``contaminated`` when the best pair carries an inside edge of at
    least ``max(threshold_w, config.inside_edge_rel x rise)``, a fall that differs
    from the rise by more than ``PAIR_TOL x rise``, or a missing native sample
    (NaN inside the run, or ``native_gap_s >= 1.5 x grid``). ``clean`` otherwise.
    With no pair the verdict is ``none``: ``no_off_edge`` (a rise in the rise range
    with no fall; flag ``still_on`` when the residual is still up), ``metered_or_flat``
    (only the gross series shows the pair) or ``no_edge_pair``.
    """
    step_s = step_ms / 1000.0
    idx, delta = episodes.detect_edges(r, threshold_w)
    idx, delta = episodes.suppress_alignment_artefacts(
        idx, delta, enabled_event_types=enabled_event_types
    )
    scored, table = _pairs_in_ranges(
        r,
        start_ms=start_ms,
        step_ms=step_ms,
        threshold_w=threshold_w,
        rise_range_ms=rise_range_ms,
        fall_range_ms=fall_range_ms,
        ref_start_ms=ref_start_ms,
        ref_end_ms=ref_end_ms,
        enabled_event_types=enabled_event_types,
    )

    if not scored:
        return _none_outcome(
            r,
            start_ms=start_ms,
            step_ms=step_ms,
            threshold_w=threshold_w,
            rise_range_ms=rise_range_ms,
            fall_range_ms=fall_range_ms,
            ref_start_ms=ref_start_ms,
            ref_end_ms=ref_end_ms,
            idx=idx,
            delta=delta,
            gross=gross,
            enabled_event_types=enabled_event_types,
            config=config,
        )

    # Best = lowest score, ties by earlier rise.
    scored.sort(key=lambda item: (item[0], item[1]))
    best_k = scored[0][2]

    candidates = [
        {
            "rise_ms": start_ms + int(table["start_i"][k]) * step_ms,
            "fall_ms": start_ms + int(table["end_i"][k]) * step_ms,
            "step_w": float(table["rise_w"][k]),
        }
        for _score, _rise_t, k in scored
    ]

    row = {
        "start_i": int(table["start_i"][best_k]),
        "end_i": int(table["end_i"][best_k]),
        "rise_w": float(table["rise_w"][best_k]),
        "fall_w": float(table["fall_w"][best_k]),
        "dur_s": float(table["dur_s"][best_k]),
        "plateau_w": float(table["plateau_w"][best_k]),
        "energy_wh": float(table["energy_wh"][best_k]),
        "rise_span": int(table["rise_span"][best_k]),
    }

    edges_inside: list[dict[str, Any]] = []
    quality_flags: list[str] = []
    ambiguous = len(scored) >= 2 and scored[1][0] <= config.ambiguity_ratio * max(
        scored[0][0], step_ms
    )
    if ambiguous:
        verdict = "ambiguous"
    else:
        start_i = row["start_i"]
        end_i = row["end_i"]
        rise = abs(row["rise_w"])
        inside_floor = max(threshold_w, config.inside_edge_rel * rise)
        for e_idx, e_delta in zip(idx, delta):
            e_i = int(e_idx)
            if start_i < e_i < end_i and abs(e_delta) >= inside_floor:
                edges_inside.append(
                    {"t_ms": start_ms + e_i * step_ms, "delta_w": float(e_delta)}
                )
        if edges_inside:
            edges_inside.sort(key=lambda item: item["t_ms"])
            quality_flags.append("inside_edges")
        if abs(abs(row["fall_w"]) - rise) > episodes.PAIR_TOL * rise:
            quality_flags.append("magnitude_mismatch")
        segment = r[max(0, start_i - 1) : end_i + 2]
        timing_bad = bool(np.isnan(segment).any())
        if native_gap_s is not None and native_gap_s >= 1.5 * step_s:
            timing_bad = True
        if timing_bad:
            quality_flags.append("timing_pm_1_sample")
        verdict = "contaminated" if quality_flags else "clean"

    return {
        "verdict": verdict,
        "reason_code": None,
        "row": row,
        "candidates": candidates,
        "edges_inside": edges_inside,
        "quality_flags": quality_flags,
    }


def _native_max_gap_s(
    buffer_path: str, rise_ms: int, fall_ms: int, grid_ms: int
) -> float | None:
    """Largest spacing (s) from the run's edges to their nearest native rows.

    Scans the non-solar gross channels (falling back to solar when every gross
    channel is solar), like the window rules and engine/coverage.py. Only the two
    edges are measured: the last native row before the run's leading bound to the
    first row inside it, and the last row inside it to the trailing bound. The
    interior is deliberately not measured — the buffer holds one row per state
    change, so a constant-load run is two rows far apart and ordinary
    zero-order-hold data, not a missing sample (a real outage carries a NULL row,
    which the window rules refuse before a run is ever resolved). Returns None
    when no channel holds a measurable pair.
    """
    conn = open_readonly(buffer_path)
    try:
        layout = load_gross_layout(conn)
        roles: dict[int, str] = {}
        for role, _transform, channels in layout:
            for ch in channels:
                roles[ch] = role
        gross_channels = list(roles)
        all_solar = gross_channels and all(
            roles[ch] == "solar" for ch in gross_channels
        )
        chosen = (
            gross_channels
            if all_solar
            else [ch for ch in gross_channels if roles[ch] != "solar"]
        )
        lo = rise_ms - grid_ms
        hi = fall_ms + grid_ms
        max_gap_ms = 0
        for ch in chosen:
            # read_range also returns the last native row before ``lo`` (the
            # seed); it is the only witness of a hole at the leading edge, and
            # the trailing edge from the last row to ``hi`` is measured too, so a
            # missing boundary sample flags the run, not slips through.
            rows = read_range(conn, [ch], lo, hi + 1).get(ch, [])
            inside = [r[0] for r in rows if r[0] >= lo]
            seed = [r[0] for r in rows if r[0] < lo]
            if inside and seed:
                max_gap_ms = max(max_gap_ms, inside[0] - seed[-1])
            if inside:
                max_gap_ms = max(max_gap_ms, hi - inside[-1])
        return max_gap_ms / 1000.0 if max_gap_ms > 0 else None
    finally:
        conn.close()


def _held_markers(
    rows: Sequence[tuple[int, int | None]],
    lo_ms: int,
    hi_ms: int,
    tolerance_ms: int,
) -> set[int]:
    """Return the timestamps of the NULL rows the capture snap holds (H1, GitHub #5).

    ``rows`` are one channel's rows in time order. A run of consecutive NULL rows
    is held when a real (non-NULL) reading comes before it, its span [first NULL
    row, next real reading or hi_ms) overlaps the scan [lo_ms, hi_ms), and the
    silence counted inside the scan (from the last real reading or lo_ms, to the
    next real reading or hi_ms) is at most ``tolerance_ms`` (the C1 window rule's
    GAP_TOLERANCE_S, inclusive). The silence is clipped exactly as the window rule
    clips it, and the scan equals the window, so every window C1 accepts has its
    markers held (MR !89 review). A run with no real reading before it is never
    held: there is no value to hold.
    """
    held: set[int] = set()
    last_real: int | None = None
    i = 0
    n = len(rows)
    while i < n:
        ts, w = rows[i]
        if w is not None:
            last_real = ts
            i += 1
            continue
        j = i + 1
        while j < n and rows[j][1] is None:
            j += 1
        if last_real is not None:
            span_end = rows[j][0] if j < n else hi_ms
            silence = min(span_end, hi_ms) - max(last_real, lo_ms)
            if silence <= tolerance_ms and ts < hi_ms and span_end > lo_ms:
                held.update(row[0] for row in rows[i:j])
        i = j
    return held


def _hold_lone_markers(
    series: Any,
    buffer_path: str,
    ctx_start: int,
    ctx_end: int,
    step_ms: int,
    scan_lo_ms: int,
    scan_hi_ms: int,
    tolerance_ms: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Return the snap's (residual, gross) with lone stale markers held (H1, GitHub #5).

    The C1 window rule accepts a window whose grid or battery sensor left a lone
    stale marker (a NULL row) between real readings at most GAP_TOLERANCE_S
    apart. The shared residual loader holds a reading only until the next row of
    any kind, so a grid point inside such a marker's span is NaN and
    pair_switched never pairs across it: the run would snap none / no_off_edge.
    For the capture snap only, such a marker is held: the gross channels are
    resampled again with the held NULL rows left out (the last real reading
    carries over, as if the marker had never been written) and the residual is
    rebuilt from that gross minus the loader's own plug and session series, in
    the loader's order.

    Only the markers ``_held_markers`` picks for a non-solar gross channel inside
    the capture's scan [scan_lo_ms, scan_hi_ms) are held (a NULL solar row already
    counts as 0 W, D-20), and only points where the loader's gross is NaN are
    replaced, so every other point, the 24 h context included, keeps the loader's
    value byte for byte. The shared loader, the learner, export, trace and the
    replays are unchanged (holding there is H2, planned for 0.9.0), so a run
    snapped across a held marker maps to no extract row (anchors_unmapped,
    accepted for 0.8.2). Returns the loader's own arrays when nothing is held.
    """
    conn = open_readonly(buffer_path)
    try:
        layout = load_gross_layout(conn)
        roles: dict[int, str] = {}
        for role, _transform, channels in layout:
            for ch in channels:
                roles[ch] = role
        held_by_ch: dict[int, set[int]] = {}
        for ch, role in roles.items():
            if role == "solar":
                continue
            rows = read_range(
                conn, [ch], scan_lo_ms - tolerance_ms, scan_hi_ms + tolerance_ms
            ).get(ch, [])
            held = _held_markers(rows, scan_lo_ms, scan_hi_ms, tolerance_ms)
            if held:
                held_by_ch[ch] = held
        if not held_by_ch:
            return series.residual, series.gross
        channel_series: dict[int, np.ndarray] = {}
        for ch in roles:
            # One tolerance early, so a held NULL seed still finds its real reading;
            # the resample over [ctx_start, ctx_end) is unchanged by the extra rows.
            rows = read_range(conn, [ch], ctx_start - tolerance_ms, ctx_end).get(ch, [])
            held = held_by_ch.get(ch)
            if held:
                rows = [row for row in rows if not (row[1] is None and row[0] in held)]
            channel_series[ch] = resample_zoh(rows, ctx_start, ctx_end, step_ms)
        gross_held = gross_on_read(channel_series, layout)
    finally:
        conn.close()

    fill = np.isnan(series.gross) & np.isfinite(gross_held)
    if not fill.any():
        return series.residual, series.gross
    value = gross_held
    for plug in series.plugs.values():
        value = value - np.where(np.isnan(plug), 0.0, plug)
    for session in series.sessions.values():
        value = value - np.where(np.isnan(session), 0.0, session)
    residual = np.where(fill, value, series.residual)
    gross = np.where(fill, gross_held, series.gross)
    return residual, gross


def _day_bounds_ms(ctx_start_ms: int, ctx_end_ms: int, tz_name: str) -> tuple[list[int], int]:
    """Local-midnight day bounds covering the context, and the first weekday."""
    tz = ZoneInfo(tz_name)
    start_local = datetime.fromtimestamp(ctx_start_ms / 1000.0, tz=tz)
    first_midnight = start_local.replace(hour=0, minute=0, second=0, microsecond=0)
    bounds: list[int] = []
    cur = first_midnight
    while True:
        bounds.append(int(round(cur.timestamp() * 1000)))
        if cur.timestamp() * 1000 > ctx_end_ms:
            break
        # Advance one CALENDAR day, not 86400 s: on an autumn fall-back day
        # (25 h) a +86400 s step lands back inside the same local day / at a
        # repeated local midnight, which would emit a spurious, duplicate
        # midnight and shift every later day_index, so hour/dow come out wrong
        # for any capture crossing the transition (CAP-01 DST-safe).
        next_day = cur.date() + timedelta(days=1)
        cur = datetime(next_day.year, next_day.month, next_day.day, tzinfo=tz)
        if len(bounds) > 400:  # guard against a pathological tz loop
            break
    return bounds, first_midnight.weekday()


def _trace(
    r: np.ndarray, start_ms: int, step_ms: int, run_start_i: int, run_end_i: int,
    config: CaptureConfig,
) -> dict[str, Any]:
    """Return the decimated trace of the residual around the snapped run."""
    pad_samples = int(round(config.trace_pad_s * 1000 / step_ms))
    lo = max(0, run_start_i - pad_samples)
    hi = min(len(r), run_end_i + pad_samples + 1)
    seg = r[lo:hi]
    n = len(seg)
    stride = max(1, ceil(n / config.trace_max_points))
    decimated = seg[::stride]
    w: list[int | None] = [
        None if not np.isfinite(v) else int(round(float(v))) for v in decimated
    ]
    return {
        "start_ms": start_ms + lo * step_ms,
        "step_ms": int(step_ms * stride),
        "w": w,
    }


def snap_run(
    context: Mapping[str, Any],
    *,
    rise_range_ms: tuple[int, int],
    fall_range_ms: tuple[int, int],
    ref_start_ms: int,
    ref_end_ms: int,
    config: CaptureConfig = DEFAULT_CONFIG,
) -> dict[str, Any]:
    """Run the snap for one capture window and return the result/features/trace.

    Builds the residual through the learner's own ``_load_job_residual`` over a
    context window ([min rise - context_before, max fall + context_after]
    aligned to the grid), holds a lone stale marker inside the scan [min rise,
    max fall) (``_hold_lone_markers``, H1), then selects the pair and computes
    features and trace.
    """
    grid_s = int(context.get("grid_s", 30))
    step_ms = grid_s * 1000

    raw_start = min(rise_range_ms) - config.context_before_s * 1000
    raw_end = max(fall_range_ms) + config.context_after_s * 1000
    ctx_start = align_down(raw_start, step_ms)
    ctx_end = align_up(raw_end, step_ms)

    job = {**dict(context), "day_bounds_ms": [ctx_start, ctx_end]}
    series, _window_by_key = _load_job_residual(job)
    r, gross = _hold_lone_markers(
        series,
        str(context.get("buffer_path") or ""),
        ctx_start,
        ctx_end,
        step_ms,
        min(rise_range_ms),
        max(fall_range_ms),
        config.gap_tolerance_s * 1000,
    )
    phases = series.phases

    finite_d = np.diff(r[np.isfinite(r)])
    threshold_w = episodes.edge_threshold(finite_d)

    enabled_event_types = context.get("enabled_event_types", []) or []

    outcome = select_and_judge(
        r,
        start_ms=ctx_start,
        step_ms=step_ms,
        threshold_w=threshold_w,
        rise_range_ms=rise_range_ms,
        fall_range_ms=fall_range_ms,
        ref_start_ms=ref_start_ms,
        ref_end_ms=ref_end_ms,
        enabled_event_types=enabled_event_types,
        config=config,
        gross=gross,
    )

    # The native sample spacing can only be measured once a pair is known
    # (only when a pair exists): re-judge with it so a missing native sample
    # inside the run is reported as contamination (timing_pm_1_sample).
    if outcome["row"] is not None:
        pair_start_i = outcome["row"]["start_i"]
        pair_end_i = outcome["row"]["end_i"]
        pair_rise_ms = ctx_start + pair_start_i * step_ms
        pair_fall_ms = ctx_start + pair_end_i * step_ms
        native_gap_s = _native_max_gap_s(
            str(context.get("buffer_path") or ""), pair_rise_ms, pair_fall_ms, step_ms
        )
        if native_gap_s is not None:
            outcome = select_and_judge(
                r,
                start_ms=ctx_start,
                step_ms=step_ms,
                threshold_w=threshold_w,
                rise_range_ms=rise_range_ms,
                fall_range_ms=fall_range_ms,
                ref_start_ms=ref_start_ms,
                ref_end_ms=ref_end_ms,
                enabled_event_types=enabled_event_types,
                config=config,
                gross=gross,
                native_gap_s=native_gap_s,
            )

    row = outcome["row"]
    if row is None:
        result: dict[str, Any] = {
            "rise_ms": None,
            "fall_ms": None,
            "step_w": None,
            "fall_w": None,
            "dur_s": None,
            "plateau_w": None,
            "energy_wh": None,
            "phase_share": None,
            "grid_s": grid_s,
            "threshold_w": round(float(threshold_w), 1),
            "verdict": outcome["verdict"],
            "reason_code": outcome["reason_code"],
            "candidates": outcome["candidates"],
            "edges_inside": outcome["edges_inside"],
            "press_to_rise_s": None,
            "press_to_fall_s": None,
            "quality_flags": outcome["quality_flags"],
            "similar_dismissed": None,
        }
        return {"result": result, "features": None, "trace": None}

    start_i = row["start_i"]
    end_i = row["end_i"]
    rise_ms = ctx_start + start_i * step_ms
    fall_ms = ctx_start + end_i * step_ms

    # Features via the extract pipeline's compute_features on a one-row table.
    tz_name = str(context.get("tz_name") or "UTC")
    day_bounds, first_weekday = _day_bounds_ms(ctx_start, ctx_end, tz_name)
    one_row = {
        "start_i": np.array([start_i], dtype=np.int64),
        "end_i": np.array([end_i], dtype=np.int64),
        "rise_w": np.array([row["rise_w"]], dtype=np.float64),
        "fall_w": np.array([row["fall_w"]], dtype=np.float64),
        "dur_s": np.array([row["dur_s"]], dtype=np.float64),
        "plateau_w": np.array([row["plateau_w"]], dtype=np.float64),
        "energy_wh": np.array([row["energy_wh"]], dtype=np.float64),
        "rise_span": np.array([row["rise_span"]], dtype=np.int64),
        "kind": np.array([0], dtype=np.int32),
    }
    feat_table = episodes.compute_features(
        one_row, ctx_start, step_ms, day_bounds, first_weekday, phases
    )

    def _f(arr: np.ndarray) -> float | None:
        val = float(arr[0])
        return val if np.isfinite(val) else None

    features = {
        "rise_w": row["rise_w"],
        "fall_w": row["fall_w"],
        "dur_s": row["dur_s"],
        "plateau_w": row["plateau_w"],
        "energy_wh": row["energy_wh"],
        "hour": int(feat_table["hour"][0]),
        "dow": int(feat_table["dow"][0]),
        "l1_share": _f(feat_table["l1_share"]),
        "l2_share": _f(feat_table["l2_share"]),
        "l3_share": _f(feat_table["l3_share"]),
        # D-27: captures snapped from 0.9.0 on read over the whole step, and
        # their stored features say so so a refit routes them by basis.
        "share_basis": "whole",
    }

    has_phases = bool(phases) and all(
        features[k] is not None for k in ("l1_share", "l2_share", "l3_share")
    )
    phase_share = (
        {
            "l1": features["l1_share"],
            "l2": features["l2_share"],
            "l3": features["l3_share"],
        }
        if has_phases
        else None
    )

    result = {
        "rise_ms": rise_ms,
        "fall_ms": fall_ms,
        "step_w": row["rise_w"],
        "fall_w": row["fall_w"],
        "dur_s": row["dur_s"],
        "plateau_w": row["plateau_w"],
        "energy_wh": row["energy_wh"],
        "phase_share": phase_share,
        "grid_s": grid_s,
        "threshold_w": round(float(threshold_w), 1),
        "verdict": outcome["verdict"],
        "reason_code": outcome["reason_code"],
        "candidates": outcome["candidates"],
        "edges_inside": outcome["edges_inside"],
        "press_to_rise_s": None,
        "press_to_fall_s": None,
        "quality_flags": outcome["quality_flags"],
        "similar_dismissed": None,
    }
    trace = _trace(r, ctx_start, step_ms, start_i, end_i, config)
    return {"result": result, "features": features, "trace": trace}
