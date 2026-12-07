"""HA-free same-run predicate and one-to-one occurrence matching (D-07, DISM-03).

The single predicate that decides whether a stored or captured run and a
dismissal tombstone are the *same physical run*. Both sides of occurrence
dismissal share it: the read side filters a target's stored occurrences and
captured runs with it, and (Plan 05) the learning worker excludes dismissed rows
with it. Keeping it here, free of any ``homeassistant`` import, means the worker
subprocess can import it too (tests/engine/test_no_ha_imports.py).

A tombstone is keyed by the run's physical time ``{start_ms, dur_s, step_ms}``,
never by a candidate id, a list index or a token (D-04). The predicate is
deliberately conservative: a run whose duration is wildly different from the
tombstone's is a different physical run and must not match (the ratio guard), so
a dismissal never silently moves to a neighbouring run.

References: D-07, D-08; DISM-03.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import math
import numbers
from typing import Any

import numpy as np

# The duration ratio guard (D-07): a run matches a tombstone only when its
# duration is between these factors of the tombstone's. A split run (a fraction
# of the tombstone's duration) therefore does not match. Both bounds are Claude's
# discretion (the owner left the exact values open); Plan 05's worker fixture may
# tune them, but both sides of the code path read them from here so they cannot
# drift apart.
DUR_RATIO_LO = 0.5
DUR_RATIO_HI = 2.0


def d07_tolerance_ms(
    tomb_step_ms: Any, current_step_ms: Any
) -> int:
    """The D-07 start tolerance: the larger of the tombstone's step and the current step.

    A tombstone's ``start_ms`` is copied from a stored occurrence of the shared
    episode table, but the table's grid can have changed between the dismissal and
    a later worker run (another evidence window or a coarser grid). Matching at the
    coarser step admits the same physical run across grids; the caller passes the
    relevant steps and gets the max. A missing step reads as 0 so the other one
    still bounds the tolerance.
    """
    return max(int_or_zero(tomb_step_ms), int_or_zero(current_step_ms))


def same_run(
    row_start_ms: Any,
    row_dur_s: Any,
    tomb_start_ms: Any,
    tomb_dur_s: Any,
    *,
    tol_ms: int,
) -> bool:
    """True when a run and a tombstone are the same physical run (D-07).

    The start must be within ``tol_ms`` (inclusive) and, when both durations are
    present and positive, the duration ratio must lie within
    ``[DUR_RATIO_LO, DUR_RATIO_HI]``. A missing duration on either side skips the
    ratio guard rather than reading as 0 (which would never be a match); a
    non-positive duration is treated as missing for the same reason.

    With ``tol_ms == 0`` this is the exact-start match the read side uses: only
    the identical start qualifies. The predicate never invents a match.
    """
    if row_start_ms is None or tomb_start_ms is None:
        return False
    if abs(int_or_zero(row_start_ms) - int_or_zero(tomb_start_ms)) > int(tol_ms):
        return False
    return _ratio_ok(row_dur_s, tomb_dur_s)


def match_occurrences(
    occurrences: Sequence[Mapping[str, Any]],
    tombstones: Sequence[Mapping[str, Any]],
    *,
    step_ms: int,
    exact: bool = False,
) -> dict[int, int]:
    """Match occurrences to tombstones one-to-one, by nearest start (D-07).

    Returns ``{occurrence_index: tombstone_index}``. Every occurrence/tombstone
    pair that passes :func:`same_run` (with the exact-start tolerance when
    ``exact`` is true, else :func:`d07_tolerance_ms` of the two steps) becomes a
    candidate; the pairs are then assigned greedily in the order
    ``(distance, tombstone index, occurrence index)``, so a run claimed by two
    tombstones goes to the nearest, ties broken to the lower tombstone index, and
    a tombstone can claim at most one occurrence. An entry whose ``start_ms`` is
    missing is skipped, never matched.
    """
    pairs: list[tuple[int, int, int]] = []
    for occ_index, occurrence in enumerate(occurrences):
        occ_start = occurrence.get("start_ms")
        if occ_start is None:
            continue
        for tomb_index, tombstone in enumerate(tombstones):
            tomb_start = tombstone.get("start_ms")
            if tomb_start is None:
                continue
            tol = (
                0
                if exact
                else d07_tolerance_ms(tombstone.get("step_ms"), step_ms)
            )
            if same_run(
                occ_start,
                occurrence.get("dur_s"),
                tomb_start,
                tombstone.get("dur_s"),
                tol_ms=tol,
            ):
                distance = abs(int_or_zero(occ_start) - int_or_zero(tomb_start))
                pairs.append((distance, tomb_index, occ_index))

    pairs.sort()
    matched: dict[int, int] = {}
    used_tombstones: set[int] = set()
    for _distance, tomb_index, occ_index in pairs:
        if occ_index in matched or tomb_index in used_tombstones:
            continue
        matched[occ_index] = tomb_index
        used_tombstones.add(tomb_index)
    return matched


def _ratio_ok(row_dur_s: Any, tomb_dur_s: Any) -> bool:
    """The D-07 duration ratio guard, skipped when either duration is unusable."""
    row = float_or_none(row_dur_s)
    tomb = float_or_none(tomb_dur_s)
    if row is None or tomb is None or row <= 0.0 or tomb <= 0.0:
        return True
    return DUR_RATIO_LO <= (row / tomb) <= DUR_RATIO_HI


def float_or_none(value: Any) -> float | None:
    """A finite float, or None for a missing/unusable value (shared tolerant coercion).

    A NaN or infinite duration is unusable: it must skip the ratio guard rather
    than fail it. A NaN comparison is always False, so a NaN ``dur_s`` would
    otherwise be refused by the ratio test and a matching run silently lost
    (review round 2, #3). Callers outside this module (``capture._active_records``)
    reuse it so a hand-edited store cannot raise (review round 3, #1).
    """
    if value is None:
        return None
    try:
        as_float = float(value)
    except (TypeError, ValueError):
        return None
    return as_float if math.isfinite(as_float) else None


def int_or_zero(value: Any) -> int:
    """An int, or 0 for a missing/unusable value (start times stay comparable).

    The shared tolerant coercion: a hand-edited store's non-numeric ``start_ms``
    or ``grid_s`` must read as 0 rather than raise (review round 3, #1)."""
    if value is None:
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


# ---------------------------------------------------------------------------
# Row-side matching (Plan 05, DISM-02/03; D-06, D-07, D-08)
# ---------------------------------------------------------------------------


def match_rows(
    row_start_ms: Any,
    row_dur_s: Any,
    row_kind: Any,
    tombstones: Sequence[Mapping[str, Any]],
    *,
    step_ms: int,
) -> np.ndarray:
    """Match each tombstone to an episode row one-to-one by physical time (D-07, D-08).

    Returns an int64 array with one entry per tombstone: the index of the row it
    matched, or ``-1`` when it matches none. Rows are indexed in input order, so
    the caller inverts the result into a ``{row: tombstone}`` map.

    The rows are sorted once with :func:`numpy.argsort`; each tombstone's
    candidates are the rows whose start lies in ``[start - tol, start + tol]``
    (``tol = d07_tolerance_ms(tombstone step_ms, step_ms)``) found with
    :func:`numpy.searchsorted`, so the cost is ``O((T + N) log N)`` and a
    ``len(tombstones) * len(rows)`` array is never built (T-13-15). A candidate
    must pass :func:`same_run` (start tolerance plus the duration ratio guard).
    Pairs are then assigned greedily in ``(distance, tombstone index, row index)``
    order, one-to-one across every row kind: a tombstone and a row are each
    claimed at most once, so one physical run's switched row and session row are
    never both taken by a single tombstone (DISM-03, D-08). ``row_kind`` carries
    the real encoding for callers and future kind-aware rules; a dismissal is
    keyed by time, so it does not change the assignment.

    A tombstone whose ``start_ms`` is missing or not an int is skipped, never
    matched (T-13-18); a missing duration skips the ratio guard rather than
    reading as 0.
    """
    n_rows = len(row_start_ms)
    result = np.full(len(tombstones), -1, dtype=np.int64)
    if n_rows == 0 or len(tombstones) == 0:
        return result

    starts = np.asarray(row_start_ms, dtype=np.int64)
    durs = np.asarray(row_dur_s, dtype=np.float64)
    kinds = np.asarray(row_kind) if row_kind is not None else np.empty(0, dtype=np.int64)
    order = np.argsort(starts, kind="stable")
    sorted_starts = starts[order]

    candidates: list[tuple[int, int, int]] = []
    for tomb_index, tombstone in enumerate(tombstones):
        start = tombstone.get("start_ms") if isinstance(tombstone, Mapping) else None
        if isinstance(start, bool) or not isinstance(start, numbers.Integral):
            continue
        start = int(start)
        tol = d07_tolerance_ms(tombstone.get("step_ms"), step_ms)
        lo = int(np.searchsorted(sorted_starts, start - tol, side="left"))
        hi = int(np.searchsorted(sorted_starts, start + tol, side="right"))
        for pos in range(lo, hi):
            row = int(order[pos])
            if same_run(
                starts[row],
                durs[row] if row < len(durs) else None,
                start,
                tombstone.get("dur_s"),
                tol_ms=tol,
            ):
                candidates.append((abs(int(starts[row]) - start), tomb_index, row))

    candidates.sort()
    used_tombstones: set[int] = set()
    used_rows: set[int] = set()
    for _distance, tomb_index, row in candidates:
        if tomb_index in used_tombstones or row in used_rows:
            continue
        used_tombstones.add(tomb_index)
        used_rows.add(row)
        result[tomb_index] = row

    # kinds is read only so a caller's kind array is validated as present and
    # indexable; the assignment above is deliberately kind-agnostic (time key).
    _ = len(kinds)
    return result


def apply_tombstones(
    table: dict[str, np.ndarray],
    *,
    start_ms: int,
    step_ms: int,
    tombstones: Sequence[Mapping[str, Any]] | None,
) -> int:
    """Demote a table's dismissed training rows and stamp the provenance columns (D-05, D-06).

    With no tombstone the table is left untouched — no ``block_raw``, no
    ``dismissed``, no ``dismissed_id`` key — so a tombstone-free job stays
    byte-identical (golden-safe). Otherwise the current ``block`` column is
    copied to ``block_raw`` (the pre-exclusion block the D-06 identity pass
    reads), a ``dismissed`` int8 mask and a fixed-width ``dismissed_id`` unicode
    column (``<U64``, which saves and loads with ``allow_pickle=False``) are
    written, and every matched row whose block is 0 (train) is set to ``-1``.
    Blocks 1 (validation) and 2 (holdout) are never changed, so a dismissal can
    never move a validation figure (D-05, DISM-06).

    Returns the number of distinct matched rows.
    """
    if not tombstones:
        return 0
    tomb_list = list(tombstones)

    row_starts = int(start_ms) + np.asarray(table["start_i"], dtype=np.int64) * int(step_ms)
    matched = match_rows(
        row_starts,
        table["dur_s"],
        table["kind"],
        tomb_list,
        step_ms=step_ms,
    )

    n_rows = len(table["start_i"])
    block = np.asarray(table["block"]).copy()
    table["block_raw"] = np.asarray(table["block"]).copy()
    dismissed = np.zeros(n_rows, dtype=np.int8)
    dismissed_id = np.full(n_rows, "", dtype="<U64")
    matched_rows: set[int] = set()
    for tomb_index, row in enumerate(matched):
        if row < 0:
            continue
        matched_rows.add(int(row))
        dismissed[int(row)] = 1
        dismissed_id[int(row)] = str(tomb_list[tomb_index].get("id") or "")
    table["dismissed"] = dismissed
    table["dismissed_id"] = dismissed_id

    demote = (dismissed == 1) & (block == 0)
    block[demote] = -1
    table["block"] = block
    return len(matched_rows)


def exclude_dismissed(
    claims: Mapping[str, Sequence[int]],
    dismissed_rows: Sequence[int],
) -> dict[str, set[int]]:
    """A new claims dict with the dismissed row indices removed (D-05 amended (b)).

    Returns a fresh ``{signature_id: set}``; the input mapping and its sets are
    never mutated, so the full replay claim sets that feed the gate, round
    acceptance and the scorecard can be filtered into a separate evidence copy
    without side effects (DISM-06).
    """
    drop = {int(r) for r in dismissed_rows}
    return {
        str(sig): {int(r) for r in rows if int(r) not in drop}
        for sig, rows in claims.items()
    }


def attributed_ids(
    claims: Mapping[str, Sequence[int]],
    row_ids: Sequence[Any],
) -> dict[str, list[str]]:
    """Per signature, the sorted unique non-empty ids of the rows it claims (DISM-06).

    ``row_ids`` is the per-row id array (``episodes["dismissed_id"]``): a row
    that is not dismissed carries ``""`` and is dropped, so each signature lists
    exactly the tombstones whose matched rows it claimed before the exclusion.
    Every input signature gets a (possibly empty) list.
    """
    ids = np.asarray(row_ids)
    n_ids = len(ids)
    result: dict[str, list[str]] = {}
    for sig, rows in claims.items():
        found: set[str] = set()
        for row in rows:
            index = int(row)
            if 0 <= index < n_ids:
                row_id = str(ids[index])
                if row_id:
                    found.add(row_id)
        result[str(sig)] = sorted(found)
    return result
