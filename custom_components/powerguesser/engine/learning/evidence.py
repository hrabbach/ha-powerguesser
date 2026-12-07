"""HA-free per-candidate evidence over the episode table and replay claims.

This module is the engine half of Phase 7's candidate evidence (D-09, D-11):
it turns the objects ``compile_score`` and ``rescore`` already hold - the
episode table and the per-signature claim sets returned by ``score.replay()``
- into the dict a candidate carries under ``"evidence"`` and the Review
renders as markdown.

It imports numpy and the standard library only (never ``homeassistant``),
reads no wall-clock time (the caller passes ``now_iso``) and returns plain
JSON-safe Python values.

``rhythm`` is a circular time-of-day summary (suppressed below
``MIN_RHYTHM_RUNS`` runs), ``heat`` a 7 x 24 wall-clock count of the runs'
start hours in the HA time zone (``None`` without a usable zone), ``profile``
the step/duration/energy percentiles and the phase, and ``hints`` a list of
evidence-quality *codes* (never wording). Every unavailable value is ``None``,
never 0 (D-04); hint wording lives in the HA-side formatter (Plan 07-05).
Evidence counts only the signature's own claimed rows: merged aliases are not
pooled (D-20).
"""

from collections.abc import Mapping, Sequence
import copy
from datetime import datetime
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np

# A bump makes every stored evidence dict stale (the evidence stage recomputes).
# v2 adds the ``heat`` block (2026-11-29, D-08): stored v1 evidence reads
# pending and is recomputed once by the existing evidence stage.
EVIDENCE_VERSION = 2

# Stored occurrences are capped while n_runs keeps the true total (EVID-01).
MAX_OCCURRENCES = 25

# EVID-02 / D-02: the rhythm line is suppressed below this many runs; at the
# boundary 4 runs give None and 5 give a rhythm dict.
MIN_RHYTHM_RUNS = 5

# EVID-02 / PITFALLS 17: below this circular concentration the time of day has
# no fixed centre, so the renderer says "no fixed time of day".
TOD_MIN_CONCENTRATION = 0.3

# EVID-07 / D-05: hint thresholds (Claude's discretion per CONTEXT, values from
# RESEARCH). Each is tested one step either side in test_evidence.py.
HINT_FEW_RUNS = 10
HINT_WIDE_SPREAD = 0.25
HINT_SHORT_COVERAGE_DAYS = 14

# D-18a: the figures a target holding more runs than its stored occurrences cannot
# recompute at read time and keeps until the background recompute refreshes them
# (reported to the API in ``figures_pending``).
_PENDING_FIGURES = sorted(
    [
        "profile.step_w",
        "profile.dur_s",
        "profile.wh_per_run",
        "profile.phase",
        "rhythm.tod",
        "rhythm.gap_median_s",
        "rhythm.gap_p90_s",
        "rhythm.active_days",
    ]
)


def _row_phase(table: Mapping[str, np.ndarray], idx: int) -> str | None:
    """Return the phase channel carrying the largest finite share of a row.

    The phase shares are NaN when phase channels are not mapped, so an
    unmapped row yields None (never a fabricated "l1").
    """
    best_share: float | None = None
    best_name: str | None = None
    for key, name in (("l1_share", "l1"), ("l2_share", "l2"), ("l3_share", "l3")):
        column = table.get(key)
        if column is None:
            continue
        value = float(column[idx])
        if not math.isfinite(value):
            continue
        if best_share is None or value > best_share:
            best_share = value
            best_name = name
    return best_name


def _finite_or_none(value: float) -> float | None:
    """Return the float, or None for NaN/inf (an unknown value, never 0)."""
    as_float = float(value)
    return as_float if math.isfinite(as_float) else None


def _percentiles(values: np.ndarray) -> dict[str, float] | None:
    """p10/p50/p90 of the given values, or None when no value is available."""
    if len(values) == 0:
        return None
    p10, p50, p90 = np.percentile(values, [10.0, 50.0, 90.0])
    return {"p10": float(p10), "p50": float(p50), "p90": float(p90)}


def _local_day_index(start_ms: int, bounds: Sequence[int]) -> int:
    """The local day containing ``start_ms``, clamped into the bounds range."""
    if len(bounds) < 2:
        return 0
    idx = int(np.searchsorted(np.asarray(bounds, dtype=np.int64), start_ms, side="right")) - 1
    return max(0, min(len(bounds) - 2, idx))


def _minute_of_day(start_ms: int, bounds: Sequence[int], day_index: int) -> float:
    """Minutes since local midnight, measured against the local-midnight day bounds."""
    if not bounds:
        return 0.0
    return (int(start_ms) - int(bounds[day_index])) / 60_000.0


def _circular_tod(minutes: np.ndarray) -> dict:
    """Circular time-of-day summary from minutes since local midnight (EVID-02).

    Factored out of :func:`_build_rhythm` so :func:`subtract_runs` recomputes the
    same values (D-18a); the caller passes the minutes in the order the float
    means must run (``build_evidence`` uses row order). Pure.
    """
    angle = 2.0 * math.pi * minutes / 1440.0
    cos_mean = float(np.mean(np.cos(angle)))
    sin_mean = float(np.mean(np.sin(angle)))
    concentration = float(math.hypot(cos_mean, sin_mean))
    center = (math.degrees(math.atan2(sin_mean, cos_mean)) % 360.0) * 4.0
    offset = ((minutes - center + 720.0) % 1440.0) - 720.0
    lo, hi = np.percentile(offset, [10.0, 90.0])
    return {
        "center_min": int(round(center)) % 1440,
        "lo_min": int(round(center + float(lo))) % 1440,
        "hi_min": int(round(center + float(hi))) % 1440,
        "concentration": concentration,
    }


def _build_rhythm(
    starts_ms: list[int],
    minutes: np.ndarray,
    days: np.ndarray,
    dow: np.ndarray,
    valid_days: Sequence[int],
) -> dict | None:
    """Rhythm summary, or None below MIN_RHYTHM_RUNS (EVID-02, D-02)."""
    n_runs = len(starts_ms)
    if n_runs < MIN_RHYTHM_RUNS:
        return None

    observed_days = int(len(valid_days))
    runs_per_day = float(n_runs) / observed_days if observed_days > 0 else None
    runs_per_week = 7.0 * runs_per_day if runs_per_day is not None else None

    valid_set = {int(d) for d in valid_days}
    active_days = len({int(d) for d in days if int(d) in valid_set})

    sorted_starts = sorted(starts_ms)
    gaps_s = np.array(
        [(b - a) / 1000.0 for a, b in zip(sorted_starts, sorted_starts[1:])],
        dtype=np.float64,
    )

    return {
        "runs_per_day": runs_per_day,
        "runs_per_week": runs_per_week,
        "active_days": active_days,
        "tod": _circular_tod(minutes),
        "dow_counts": [int(np.sum(dow == slot)) for slot in range(7)],
        "gap_median_s": float(np.median(gaps_s)) if len(gaps_s) else None,
        "gap_p90_s": float(np.percentile(gaps_s, 90.0)) if len(gaps_s) else None,
    }


def _heat(starts_ms: Sequence[int], tz_name: str | None) -> dict | None:
    """7 x 24 wall-clock counts of run starts in ``tz_name``, or None.

    Row 0 is Monday and the column is the wall-clock hour, so on a
    spring-forward day the skipped hour holds nothing and on a fall-back day
    the repeated hour's runs add to the one wall-clock cell (D-10). A run
    counts once, in its start hour, so the counts sum to the run count (D-09).
    Without a usable zone the value is None and the panel shows
    ``heat.unavailable``; there is no UTC fallback (owner decision).
    """
    if not tz_name:
        return None
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    counts = [[0] * 24 for _ in range(7)]
    for ms in starts_ms:
        local = datetime.fromtimestamp(int(ms) / 1000.0, tz)
        counts[local.weekday()][local.hour] += 1
    return {"tz": tz_name, "counts": counts}


def _build_hints(n_runs: int, step_w: dict[str, float] | None, observed_days: int) -> list[str]:
    """Evidence-quality hint codes only, never wording (EVID-07, D-05)."""
    hints: list[str] = []
    if n_runs < HINT_FEW_RUNS:
        hints.append("few_runs")
    if n_runs >= 2 and step_w is not None and step_w["p50"] > 0:
        if (step_w["p90"] - step_w["p10"]) / step_w["p50"] > HINT_WIDE_SPREAD:
            hints.append("wide_step_spread")
    if observed_days < HINT_SHORT_COVERAGE_DAYS:
        hints.append("short_coverage")
    return hints


def build_evidence(
    table: Mapping[str, np.ndarray],
    claims: Mapping[str, set[int]],
    *,
    start_ms: int,
    step_ms: int,
    day_bounds_ms: Sequence[int] | np.ndarray,
    valid_days: Sequence[int],
    now_iso: str | None,
    source: str,
    tz_name: str | None = None,
) -> dict[str, dict]:
    """Build one evidence dict per claimed signature id.

    ``table`` is the ``compute_features`` episode table and ``claims`` maps a
    signature id to the row indices ``score.replay()`` claimed for it. Every
    key of ``claims`` gets an entry, including an empty claim set (n_runs 0,
    no occurrences). ``valid_days`` are the replayed residual's valid days
    (``split.data_days``); ``day_bounds_ms`` are the local midnights of the
    replayed residual, so ``window`` describes the same window whichever
    source (run, stage or rescore) last wrote the evidence. ``tz_name`` is the
    HA time zone the ``heat`` cells are bucketed in; ``None`` (or an unknown
    zone) leaves ``heat`` None.
    """
    bounds = [int(b) for b in day_bounds_ms]
    n_days = max(0, len(bounds) - 1)
    window = {
        "start_ms": bounds[0] if bounds else None,
        "end_ms": bounds[-1] if bounds else None,
        "observed_days": int(len(valid_days)),
        "n_days": int(n_days),
    }
    observed_days = int(len(valid_days))

    result: dict[str, dict] = {}
    for sig_id, raw_rows in claims.items():
        rows = [int(r) for r in raw_rows]
        occurrences: list[dict] = []
        first_ms: int | None = None
        last_ms: int | None = None
        starts_ms: list[int] = []
        minutes: list[float] = []
        day_indices: list[int] = []
        step_values: list[float] = []
        dur_values: list[float] = []
        energy_values: list[float] = []

        for idx in rows:
            run_start_ms = int(start_ms) + int(table["start_i"][idx]) * int(step_ms)
            kind = int(table["kind"][idx])
            step_w = (
                _finite_or_none(table["plateau_w"][idx])
                if kind == 1
                else _finite_or_none(table["rise_w"][idx])
            )
            dur_value = _finite_or_none(table["dur_s"][idx])
            energy_value = _finite_or_none(table["energy_wh"][idx])
            occurrences.append(
                {
                    "start_ms": run_start_ms,
                    "dur_s": dur_value,
                    "step_w": step_w,
                    "energy_wh": energy_value,
                    "phase": _row_phase(table, idx),
                }
            )
            if first_ms is None or run_start_ms < first_ms:
                first_ms = run_start_ms
            if last_ms is None or run_start_ms > last_ms:
                last_ms = run_start_ms
            starts_ms.append(run_start_ms)
            day_index = _local_day_index(run_start_ms, bounds)
            day_indices.append(day_index)
            minutes.append(_minute_of_day(run_start_ms, bounds, day_index))
            if step_w is not None:
                step_values.append(step_w)
            if dur_value is not None:
                dur_values.append(dur_value)
            if energy_value is not None:
                energy_values.append(energy_value)

        occurrences.sort(key=lambda occ: occ["start_ms"], reverse=True)

        # EVID-03 / D-04: unavailable values are None, never 0. step_w uses
        # rise_w for switched rows and plateau_w for session rows.
        step_w_profile = _percentiles(np.array(step_values, dtype=np.float64))
        dur_profile = _percentiles(np.array(dur_values, dtype=np.float64))
        wh_per_run = float(np.median(energy_values)) if energy_values else None
        wh_per_day = (
            float(np.sum(energy_values)) / observed_days
            if (energy_values and observed_days > 0)
            else None
        )

        # Phase only when the phase channels exist (all-NaN shares -> None).
        phase_medians: dict[str, float] = {}
        if rows:
            for key, name in (("l1_share", "l1"), ("l2_share", "l2"), ("l3_share", "l3")):
                column = table.get(key)
                if column is None:
                    continue
                shares = np.array([float(column[i]) for i in rows], dtype=np.float64)
                shares = shares[np.isfinite(shares)]
                if len(shares):
                    phase_medians[name] = float(np.median(shares))
        phase_available = bool(phase_medians)
        phase = max(phase_medians, key=phase_medians.__getitem__) if phase_available else None

        dow_column = table.get("dow")
        dow = (
            np.array([int(dow_column[i]) for i in rows], dtype=np.int64)
            if (rows and dow_column is not None)
            else np.empty(0, dtype=np.int64)
        )
        rhythm = _build_rhythm(
            starts_ms,
            np.array(minutes, dtype=np.float64),
            np.array(day_indices, dtype=np.int64),
            dow,
            valid_days,
        )

        result[str(sig_id)] = {
            "v": EVIDENCE_VERSION,
            "computed_at": now_iso,
            "source": source,
            "window": dict(window),
            "n_runs": len(rows),
            "first_ms": first_ms,
            "last_ms": last_ms,
            "occurrences": occurrences[:MAX_OCCURRENCES],
            "rhythm": rhythm,
            "heat": _heat(starts_ms, tz_name),
            "profile": {
                "step_w": step_w_profile,
                "dur_s": dur_profile,
                "wh_per_run": wh_per_run,
                "wh_per_day": wh_per_day,
                "phase": phase,
                "phase_available": phase_available,
            },
            "hints": _build_hints(len(rows), step_w_profile, observed_days),
        }

    return result


def _finite_float(value: Any) -> float | None:
    """The value as a finite float, or None (never a NaN/inf, never a coercion)."""
    if value is None:
        return None
    try:
        as_float = float(value)
    except (TypeError, ValueError):
        return None
    return as_float if math.isfinite(as_float) else None


def _zone_of(heat: Any) -> ZoneInfo | None:
    """The heat block's usable time zone, or None (absent or unknown zone)."""
    if not isinstance(heat, Mapping):
        return None
    tz_name = heat.get("tz")
    if not tz_name:
        return None
    try:
        return ZoneInfo(str(tz_name))
    except (ZoneInfoNotFoundError, ValueError):
        return None


def _local_midnight_ms(start_ms: int, tz: ZoneInfo) -> int:
    """Epoch ms of the local midnight of ``start_ms``'s local date in ``tz``.

    The value :func:`_minute_of_day` measures against: elapsed real minutes since
    the run's local midnight, which on a fall-back day differs from the wall-clock
    ``hour * 60 + minute`` after the repeated hour (D-18 precision).
    """
    local = datetime.fromtimestamp(int(start_ms) / 1000.0, tz)
    midnight = datetime(local.year, local.month, local.day, tzinfo=tz)
    return int(midnight.timestamp() * 1000)


def subtract_runs(entry: Mapping[str, Any], removed_starts: Sequence[int]) -> dict[str, Any]:
    """Remove dismissed runs from a stored evidence entry at read time (D-18, D-18a, D-24).

    Pure: a deep copy of ``entry`` is adjusted and returned, so the stored entry
    is never mutated. The occurrences whose ``start_ms`` is in ``removed_starts``
    (exact; unknown starts are ignored) are dropped and the copy is returned
    unchanged when nothing was dropped.

    For every entry ``n_runs`` drops by the removed count, ``last_ms`` is the
    newest remaining stored start, the removed run's heat cell and ``dow_counts``
    slot drop by one (in the heat zone, exactly as :func:`_heat` buckets) and the
    rhythm's ``runs_per_day``/``runs_per_week`` follow the remaining count (the
    rhythm block becomes ``None`` below ``MIN_RHYTHM_RUNS``).

    For a **complete** entry (``n_runs`` equals the stored occurrence count) the
    remaining distribution figures are recomputed exactly with the module's own
    helpers, in ascending start order, so the entry equals what the evidence stage
    would build without the run (D-18, DST included). Its phase follows D-24: the
    unanimous remaining phase is exact; a disagreeing remainder keeps the stored
    phase and names ``["profile.phase"]`` in ``figures_pending``.

    For an **incomplete** entry (more runs than the 25 stored occurrences, D-18a)
    the median/percentile figures cannot be recomputed from the stored runs, so
    they keep their stored values and ``figures_pending`` names them; the
    background recompute refreshes them. Without a usable heat zone the heat,
    ``dow_counts`` and ``tod`` values are kept as stored.
    """
    out = copy.deepcopy(dict(entry))
    removed = {int(start) for start in removed_starts}
    stored = list(out.get("occurrences") or [])
    n_runs_stored = int(out.get("n_runs") or 0)
    complete = n_runs_stored == len(stored)

    kept: list[Any] = []
    dropped: list[Any] = []
    for occurrence in stored:
        start = occurrence.get("start_ms")
        if start is not None and int(start) in removed:
            dropped.append(occurrence)
        else:
            kept.append(occurrence)
    if not dropped:
        return out

    out["occurrences"] = kept
    out["n_runs"] = max(0, n_runs_stored - len(dropped))
    remaining_n = int(out["n_runs"])

    window = out.get("window") or {}
    observed_days = int(window.get("observed_days") or 0)

    def _start(occurrence: Mapping[str, Any]) -> int:
        return int(occurrence.get("start_ms") or 0)

    starts = [int(occ["start_ms"]) for occ in kept if occ.get("start_ms") is not None]
    sorted_starts = sorted(starts)
    out["last_ms"] = max(starts) if starts else None
    if complete:
        out["first_ms"] = min(starts) if starts else None

    heat = out.get("heat")
    tz = _zone_of(heat)
    removed_weekdays: list[int] = []
    if heat is not None and tz is not None:
        counts = [list(row) for row in (heat.get("counts") or [])]
        for occurrence in dropped:
            start = occurrence.get("start_ms")
            if start is None:
                continue
            local = datetime.fromtimestamp(int(start) / 1000.0, tz)
            row, col = local.weekday(), local.hour
            removed_weekdays.append(row)
            if 0 <= row < len(counts) and 0 <= col < len(counts[row]):
                counts[row][col] = max(0, counts[row][col] - 1)
        out["heat"] = {"tz": heat.get("tz"), "counts": counts}

    # --- profile -----------------------------------------------------------------
    stored_profile = out.get("profile")
    new_profile = dict(stored_profile) if isinstance(stored_profile, Mapping) else {}
    figures_pending: list[str] | None = None

    if complete:
        step_values = [
            value
            for value in (_finite_float(occ.get("step_w")) for occ in kept)
            if value is not None
        ]
        dur_values = [
            value
            for value in (_finite_float(occ.get("dur_s")) for occ in kept)
            if value is not None
        ]
        energy_values = [
            value
            for value in (
                _finite_float(occ.get("energy_wh"))
                for occ in sorted(kept, key=_start)
            )
            if value is not None
        ]
        step_profile = _percentiles(np.array(step_values, dtype=np.float64))
        dur_profile = _percentiles(np.array(dur_values, dtype=np.float64))
        wh_per_run = float(np.median(energy_values)) if energy_values else None
        wh_per_day = (
            float(np.sum(energy_values)) / observed_days
            if (energy_values and observed_days > 0)
            else None
        )

        phases = {occ.get("phase") for occ in kept}
        stored_phase = new_profile.get("phase")
        stored_available = bool(new_profile.get("phase_available"))
        if not kept or phases == {None}:
            phase, phase_available = None, False
        elif len(phases) == 1:
            phase, phase_available = next(iter(phases)), stored_available
        else:
            # D-24: the shares are not stored, so the mixed remainder keeps the
            # stored phase until the recompute refreshes it.
            phase, phase_available = stored_phase, stored_available
            figures_pending = ["profile.phase"]

        new_profile = {
            "step_w": step_profile,
            "dur_s": dur_profile,
            "wh_per_run": wh_per_run,
            "wh_per_day": wh_per_day,
            "phase": phase,
            "phase_available": phase_available,
        }
    else:
        removed_energy = 0.0
        for occurrence in dropped:
            value = _finite_float(occurrence.get("energy_wh"))
            if value is not None:
                removed_energy += value
        stored_wh_per_day = new_profile.get("wh_per_day")
        if stored_wh_per_day is None:
            new_profile["wh_per_day"] = None
        else:
            available = _finite_float(stored_wh_per_day)
            if available is None or observed_days <= 0:
                new_profile["wh_per_day"] = stored_wh_per_day
            else:
                new_profile["wh_per_day"] = max(
                    0.0, available - removed_energy / observed_days
                )
        figures_pending = list(_PENDING_FIGURES)

    out["profile"] = new_profile

    # --- rhythm ------------------------------------------------------------------
    stored_rhythm = out.get("rhythm")
    base_rhythm = dict(stored_rhythm) if isinstance(stored_rhythm, Mapping) else None

    if remaining_n < MIN_RHYTHM_RUNS:
        out["rhythm"] = None
    else:
        runs_per_day = float(remaining_n) / observed_days if observed_days > 0 else None
        runs_per_week = 7.0 * runs_per_day if runs_per_day is not None else None
        new_rhythm = dict(base_rhythm) if base_rhythm is not None else {}

        dow = list(new_rhythm.get("dow_counts") or [0] * 7)
        for row in removed_weekdays:
            if 0 <= row < len(dow):
                # Floor at 0 for symmetry with the heat cell above: a stale or
                # hand-edited count must never go negative (review round 3, #3).
                dow[row] = max(0, dow[row] - 1)
        new_rhythm["dow_counts"] = dow
        new_rhythm["runs_per_day"] = runs_per_day
        new_rhythm["runs_per_week"] = runs_per_week

        if complete:
            gaps_s = np.array(
                [(b - a) / 1000.0 for a, b in zip(sorted_starts, sorted_starts[1:])],
                dtype=np.float64,
            )
            new_rhythm["gap_median_s"] = (
                float(np.median(gaps_s)) if len(gaps_s) else None
            )
            new_rhythm["gap_p90_s"] = (
                float(np.percentile(gaps_s, 90.0)) if len(gaps_s) else None
            )
            if tz is not None:
                minutes = np.array(
                    [
                        (start - _local_midnight_ms(start, tz)) / 60_000.0
                        for start in sorted_starts
                    ],
                    dtype=np.float64,
                )
                new_rhythm["tod"] = _circular_tod(minutes)
                pre_dates = {
                    _local_midnight_ms(int(occ["start_ms"]), tz)
                    for occ in stored
                    if occ.get("start_ms") is not None
                }
                stored_active = base_rhythm.get("active_days") if base_rhythm else None
                if stored_active == len(pre_dates):
                    new_rhythm["active_days"] = len(
                        {_local_midnight_ms(start, tz) for start in sorted_starts}
                    )
                else:
                    new_rhythm["active_days"] = None
            else:
                # No usable heat zone (D-18a): the local-time rhythm figures
                # cannot be recomputed exactly here — ``tod`` and ``active_days``
                # need the zone's local midnights and the dropped run's weekday is
                # unknown — so the stored ``tod``, ``active_days`` and
                # ``dow_counts`` are kept *and named*, so a client never shows
                # stale figures as if they still described ``n_runs``. The
                # exactness contract for the heat-zone path above is unchanged.
                figures_pending = sorted(
                    {
                        *(figures_pending or []),
                        "rhythm.tod",
                        "rhythm.active_days",
                        "rhythm.dow_counts",
                    }
                )
        elif tz is None:
            # Incomplete entry without a usable heat zone (D-18a): the dropped
            # run's weekday is unknown here too, so the kept ``dow_counts`` is
            # stale exactly as in the complete path above and must be named
            # pending, not shown as if it still described ``n_runs``
            # (review round 3, #2).
            figures_pending = sorted(
                {*(figures_pending or []), "rhythm.dow_counts"}
            )
        out["rhythm"] = new_rhythm

    # --- hints -------------------------------------------------------------------
    step_for_hints = (
        new_profile.get("step_w") if isinstance(new_profile, Mapping) else None
    )
    out["hints"] = _build_hints(remaining_n, step_for_hints, observed_days)

    if figures_pending:
        out["figures_pending"] = figures_pending
    return out
