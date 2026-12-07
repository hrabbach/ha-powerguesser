"""Tests for the HA-free same-run predicate and occurrence matching (D-07, D-08).

The predicate is the single rule both sides of occurrence dismissal share:
:func:`same_run` decides whether a run and a tombstone are the same physical run,
and :func:`match_occurrences` assigns stored/captured runs to tombstones
one-to-one. Both modes are pinned here: the D-07 tolerance mode the worker and
the capture lookup use, and the exact-start mode the read side uses.
"""

from __future__ import annotations

import numpy as np

from custom_components.powerguesser.engine.learning.tombstones import (
    DUR_RATIO_HI,
    DUR_RATIO_LO,
    apply_tombstones,
    attributed_ids,
    d07_tolerance_ms,
    exclude_dismissed,
    match_occurrences,
    match_rows,
    same_run,
)
from custom_components.powerguesser.engine.learning.identity import (
    JACCARD_MIN,
    match_identities,
)
from tests.engine.learning.test_identity import _make_test_artefact, _make_test_table

TOMB_START = 1_000_000
TOMB_DUR = 600.0


def _tombstone(*, start: int = TOMB_START, dur: float | None = TOMB_DUR, step_ms: int = 30_000) -> dict:
    return {"start_ms": start, "dur_s": dur, "step_ms": step_ms}


def _occurrence(*, start: int, dur: float | None = 600.0) -> dict:
    return {"start_ms": start, "dur_s": dur, "step_w": 2000.0, "energy_wh": 60.0}


# ---------------------------------------------------------------------------
# d07_tolerance_ms
# ---------------------------------------------------------------------------


def test_d07_tolerance_is_the_larger_step() -> None:
    assert d07_tolerance_ms(30_000, 30_000) == 30_000
    assert d07_tolerance_ms(30_000, 60_000) == 60_000
    assert d07_tolerance_ms(60_000, 30_000) == 60_000


def test_d07_tolerance_treats_a_missing_step_as_zero() -> None:
    assert d07_tolerance_ms(None, 30_000) == 30_000
    assert d07_tolerance_ms(30_000, None) == 30_000
    assert d07_tolerance_ms(None, None) == 0


# ---------------------------------------------------------------------------
# same_run (D-07 mode)
# ---------------------------------------------------------------------------


def test_same_run_matches_same_start_and_one_step_away() -> None:
    tol = d07_tolerance_ms(30_000, 30_000)
    assert same_run(TOMB_START, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=tol)
    assert same_run(TOMB_START + 30_000, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=tol)


def test_same_run_does_not_match_two_steps_away() -> None:
    tol = d07_tolerance_ms(30_000, 30_000)
    assert not same_run(TOMB_START + 60_000, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=tol)


def test_same_run_duration_guard_rejects_a_split_run() -> None:
    tol = d07_tolerance_ms(30_000, 30_000)
    # A split run at the same start: 240 / 600 = 0.4, below DUR_RATIO_LO.
    assert not same_run(TOMB_START, 240.0, TOMB_START, TOMB_DUR, tol_ms=tol)
    # The rest of the split, one grid step later: the start is within tolerance
    # but the duration ratio 330 / 600 = 0.55 passes while the start does not
    # reach two steps later; pin the start guard on its own.
    assert not same_run(TOMB_START + 270_000, 330.0, TOMB_START, TOMB_DUR, tol_ms=tol)


def test_same_run_duration_ratio_bounds_are_inclusive() -> None:
    tol = 0
    assert same_run(TOMB_START, TOMB_DUR * DUR_RATIO_LO, TOMB_START, TOMB_DUR, tol_ms=tol)
    assert same_run(TOMB_START, TOMB_DUR * DUR_RATIO_HI, TOMB_START, TOMB_DUR, tol_ms=tol)
    assert not same_run(TOMB_START, TOMB_DUR * DUR_RATIO_LO - 1.0, TOMB_START, TOMB_DUR, tol_ms=tol)
    assert not same_run(TOMB_START, TOMB_DUR * DUR_RATIO_HI + 1.0, TOMB_START, TOMB_DUR, tol_ms=tol)


def test_same_run_missing_duration_skips_the_ratio_guard() -> None:
    tol = 0
    assert same_run(TOMB_START, None, TOMB_START, TOMB_DUR, tol_ms=tol)
    assert same_run(TOMB_START, TOMB_DUR, TOMB_START, None, tol_ms=tol)
    assert not same_run(TOMB_START + 1, None, TOMB_START, None, tol_ms=tol)


def test_same_run_non_finite_duration_skips_the_ratio_guard() -> None:
    """A NaN/inf duration is unusable: it skips the guard, never fails it (review round 2, #3).

    A NaN comparison is always False, so before the fix a NaN ``dur_s`` was
    wrongly refused by the ratio test and the matching run silently lost.
    """
    tol = 0
    assert same_run(TOMB_START, float("nan"), TOMB_START, TOMB_DUR, tol_ms=tol)
    assert same_run(TOMB_START, TOMB_DUR, TOMB_START, float("nan"), tol_ms=tol)
    assert same_run(TOMB_START, float("inf"), TOMB_START, TOMB_DUR, tol_ms=tol)
    assert same_run(TOMB_START, TOMB_DUR, TOMB_START, float("-inf"), tol_ms=tol)


def test_same_run_missing_start_never_matches() -> None:
    assert not same_run(None, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=30_000)
    assert not same_run(TOMB_START, TOMB_DUR, None, TOMB_DUR, tol_ms=30_000)


def test_same_run_current_step_widens_the_tolerance() -> None:
    # Stored step 30 s, current step 60 s: the tolerance is the max (60 s), so a
    # run 45 s away matches where a 30 s tolerance would not.
    tol = d07_tolerance_ms(30_000, 60_000)
    assert same_run(TOMB_START + 45_000, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=tol)


# ---------------------------------------------------------------------------
# same_run (exact mode)
# ---------------------------------------------------------------------------


def test_exact_mode_matches_only_the_identical_start() -> None:
    assert same_run(TOMB_START, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=0)
    assert not same_run(TOMB_START + 30_000, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=0)
    assert not same_run(TOMB_START - 30_000, TOMB_DUR, TOMB_START, TOMB_DUR, tol_ms=0)


# ---------------------------------------------------------------------------
# match_occurrences
# ---------------------------------------------------------------------------


def test_match_occurrences_exact_assigns_identical_starts() -> None:
    occurrences = [
        _occurrence(start=TOMB_START + 30_000),
        _occurrence(start=TOMB_START),
    ]
    tombstones = [_tombstone(start=TOMB_START)]
    matched = match_occurrences(occurrences, tombstones, step_ms=30_000, exact=True)
    assert matched == {1: 0}


def test_match_occurrences_d07_matches_one_step_away() -> None:
    occurrences = [_occurrence(start=TOMB_START + 30_000)]
    tombstones = [_tombstone(start=TOMB_START)]
    matched = match_occurrences(occurrences, tombstones, step_ms=30_000)
    assert matched == {0: 0}


def test_match_occurrences_is_one_to_one_nearest_start() -> None:
    # Two tombstones around one occurrence, at equal distance: the occurrence is
    # claimed by exactly one, the lower tombstone index (ties to the lower id).
    occurrences = [_occurrence(start=TOMB_START)]
    tombstones = [
        _tombstone(start=TOMB_START - 30_000),
        _tombstone(start=TOMB_START + 30_000),
    ]
    matched = match_occurrences(occurrences, tombstones, step_ms=30_000)
    assert matched == {0: 0}
    assert len(matched) == 1


def test_match_occurrences_prefers_the_nearest_tombstone() -> None:
    # One occurrence at the tombstone's own start and a neighbour one step away;
    # the nearer tombstone (exact start) wins over the one a step off.
    occurrences = [_occurrence(start=TOMB_START)]
    tombstones = [
        _tombstone(start=TOMB_START + 30_000),
        _tombstone(start=TOMB_START),
    ]
    matched = match_occurrences(occurrences, tombstones, step_ms=30_000)
    assert matched == {0: 1}


def test_match_occurrences_skips_entries_without_a_start() -> None:
    occurrences = [{"dur_s": 600.0}, _occurrence(start=TOMB_START)]
    tombstones = [{"dur_s": 600.0}, _tombstone(start=TOMB_START)]
    matched = match_occurrences(occurrences, tombstones, step_ms=30_000, exact=True)
    assert matched == {1: 1}


def test_match_occurrences_missing_durations_are_never_read_as_zero() -> None:
    # A tombstone without a duration still matches an occurrence at its start;
    # the ratio guard is skipped, not evaluated against 0.
    occurrences = [_occurrence(start=TOMB_START, dur=None)]
    tombstones = [_tombstone(start=TOMB_START, dur=None)]
    matched = match_occurrences(occurrences, tombstones, step_ms=30_000)
    assert matched == {0: 0}


def test_match_occurrences_empty_inputs_return_empty() -> None:
    assert match_occurrences([], [_tombstone()], step_ms=30_000) == {}
    assert match_occurrences([_occurrence(start=TOMB_START)], [], step_ms=30_000) == {}


# ---------------------------------------------------------------------------
# match_rows / apply_tombstones / exclude_dismissed / attributed_ids (Plan 05)
# ---------------------------------------------------------------------------

# D-08 fixture: two synthetic tables whose origins differ by one day, so the
# same physical run is renumbered by +2880 (86_400_000 / 30_000) grid steps.
D08_STEP = 30_000
D08_O1 = 86_400_000 * 20_000  # a whole-day multiple, so both grids align
D08_O2 = D08_O1 + 86_400_000


def _d08_tomb(
    start_ms: int, dur: float | None = 600.0, *, step_ms: int = D08_STEP, tid: str = "t1"
) -> dict:
    return {"id": tid, "start_ms": start_ms, "dur_s": dur, "step_ms": step_ms}


def _d08_match(rows: list[tuple[int, float, int]], tombstones: list[dict], *, step_ms: int = D08_STEP):
    """Match absolute run-2 rows against tombstones (rows are (start_ms, dur_s, kind))."""
    starts = np.array([r[0] for r in rows], dtype=np.int64)
    durs = np.array([r[1] for r in rows], dtype=np.float64)
    kinds = np.array([r[2] for r in rows], dtype=np.int32)
    return match_rows(starts, durs, kinds, tombstones, step_ms=step_ms)


def test_d08_origins_renumber_start_i_but_not_absolute_starts() -> None:
    """The two tables agree on the absolute start while start_i differs by +2880 (D-08)."""
    absolute = D08_O1 + 100 * D08_STEP
    assert (absolute - D08_O1) // D08_STEP == 100
    assert (absolute - D08_O2) // D08_STEP == 100 - 2880


def test_d08_unchanged_run_is_matched() -> None:
    rows = [(D08_O1 + 100 * D08_STEP, 600.0, 0)]
    assert _d08_match(rows, [_d08_tomb(D08_O1 + 100 * D08_STEP)]).tolist() == [0]


def test_d08_shifted_by_one_step_is_matched() -> None:
    rows = [(D08_O1 + 101 * D08_STEP, 600.0, 0)]
    assert _d08_match(rows, [_d08_tomb(D08_O1 + 100 * D08_STEP)]).tolist() == [0]


def test_d08_two_steps_not_matched() -> None:
    """D-08: a two-step shift is NOT matched (an owner decision, revisit only if real data shows it)."""
    rows = [(D08_O1 + 102 * D08_STEP, 600.0, 0)]
    assert _d08_match(rows, [_d08_tomb(D08_O1 + 100 * D08_STEP)]).tolist() == [-1]


def test_d08_split_run_accepted_cost_d07() -> None:
    """D-07 accepted cost: a split run (240 s + 330 s) loses its dismissal."""
    rows = [
        (D08_O1 + 100 * D08_STEP, 240.0, 0),
        (D08_O1 + 100 * D08_STEP + 270_000, 330.0, 0),
    ]
    assert _d08_match(rows, [_d08_tomb(D08_O1 + 100 * D08_STEP)]).tolist() == [-1]


def test_d08_neighbour_short_runs_are_not_matched() -> None:
    rows = [
        (D08_O1 + 102 * D08_STEP, 30.0, 0),
        (D08_O1 + 103 * D08_STEP, 30.0, 0),
    ]
    assert _d08_match(rows, [_d08_tomb(D08_O1 + 100 * D08_STEP)]).tolist() == [-1]


def test_d08_two_tombstones_around_one_row_claim_it_once() -> None:
    """One row, two equidistant tombstones: the lower tombstone index wins, the other stays -1."""
    row = D08_O1 + 100 * D08_STEP
    tombstones = [_d08_tomb(row - D08_STEP, tid="lo"), _d08_tomb(row + D08_STEP, tid="hi")]
    assert _d08_match([(row, 600.0, 0)], tombstones).tolist() == [0, -1]


def test_d08_grid_change_widens_the_tolerance() -> None:
    """Stored 30 s tombstone, current 60 s grid, a 45 s shift: matched by the max tolerance."""
    row = D08_O1 + 100 * D08_STEP + 45_000
    matched = _d08_match(
        [(row, 600.0, 0)], [_d08_tomb(D08_O1 + 100 * D08_STEP)], step_ms=60_000
    )
    assert matched.tolist() == [0]


def test_d08_session_and_switched_same_start_each_matched_once() -> None:
    """A switched (kind 0) and a session (kind 1) row at one start: each matched once (DISM-03)."""
    row = D08_O1 + 100 * D08_STEP
    rows = [(row, 600.0, 0), (row, 700.0, 1)]
    tombstones = [_d08_tomb(row, 600.0, tid="tw"), _d08_tomb(row, 700.0, tid="ts")]
    assert _d08_match(rows, tombstones).tolist() == [0, 1]


def test_match_rows_ignores_a_non_int_start() -> None:
    rows = [(D08_O1 + 100 * D08_STEP, 600.0, 0)]
    tombstones = [{"id": "x", "start_ms": "not-an-int", "dur_s": 600.0, "step_ms": D08_STEP}]
    assert _d08_match(rows, tombstones).tolist() == [-1]


def _block_table(blocks, *, starts=None, durs=None, kinds=None) -> dict:
    n = len(blocks)
    return {
        "start_i": np.array(starts if starts is not None else list(range(n)), dtype=np.int64),
        "dur_s": np.array(durs if durs is not None else [600.0] * n, dtype=np.float64),
        "kind": np.array(kinds if kinds is not None else [0] * n, dtype=np.int32),
        "block": np.array(blocks, dtype=np.int32),
    }


def test_apply_tombstones_empty_and_none_are_noops() -> None:
    for empty in ([], None):
        table = _block_table([0, 1, 2])
        before = {k: v.copy() for k, v in table.items()}
        assert apply_tombstones(table, start_ms=0, step_ms=D08_STEP, tombstones=empty) == 0
        assert set(table) == set(before)
        for k, v in before.items():
            assert np.array_equal(table[k], v)


def test_apply_tombstones_demotes_a_train_row_only() -> None:
    table = _block_table([0, 0, 0], starts=[10, 20, 30])
    count = apply_tombstones(
        table, start_ms=0, step_ms=D08_STEP, tombstones=[_d08_tomb(10 * D08_STEP, tid="t1")]
    )
    assert count == 1
    assert table["block_raw"].tolist() == [0, 0, 0]
    assert table["block"].tolist() == [-1, 0, 0]
    assert table["dismissed"].tolist() == [1, 0, 0]
    assert list(table["dismissed_id"]) == ["t1", "", ""]
    assert table["dismissed_id"].dtype.kind == "U"


def test_apply_tombstones_never_demotes_validation_or_holdout() -> None:
    table = _block_table([0, 1, 2], starts=[10, 11, 12])
    tombstones = [
        _d08_tomb(10 * D08_STEP, tid="t0"),
        _d08_tomb(11 * D08_STEP, tid="t1"),
        _d08_tomb(12 * D08_STEP, tid="t2"),
    ]
    apply_tombstones(table, start_ms=0, step_ms=D08_STEP, tombstones=tombstones)
    assert table["block"].tolist() == [-1, 1, 2]  # only the block-0 row demoted (D-05)
    assert table["dismissed"].tolist() == [1, 1, 1]
    assert list(table["dismissed_id"]) == ["t0", "t1", "t2"]


def test_dismissed_id_round_trips_through_npz(tmp_path) -> None:
    table = _block_table([0], starts=[10])
    apply_tombstones(
        table, start_ms=0, step_ms=D08_STEP, tombstones=[_d08_tomb(10 * D08_STEP, tid="t-abc")]
    )
    path = tmp_path / "episodes.npz"
    np.savez(path, **table)
    with np.load(str(path), allow_pickle=False) as data:
        loaded = {k: data[k] for k in data.files}
    assert str(loaded["dismissed_id"][0]) == "t-abc"
    assert loaded["dismissed_id"].dtype.kind == "U"


def test_exclude_dismissed_returns_a_filtered_copy() -> None:
    claims = {"a": {1, 2, 3}, "b": {4}}
    out = exclude_dismissed(claims, {2})
    assert out == {"a": {1, 3}, "b": {4}}
    assert claims == {"a": {1, 2, 3}, "b": {4}}  # input unchanged
    assert out is not claims
    assert exclude_dismissed(claims, set()) == {"a": {1, 2, 3}, "b": {4}}


def test_attributed_ids_lists_sorted_unique_non_empty_ids() -> None:
    row_ids = np.array(["", "tB", "tA", "tA", ""], dtype="<U64")
    out = attributed_ids({"s1": {0, 1, 2, 3}, "s2": {0, 4}}, row_ids)
    assert out == {"s1": ["tA", "tB"], "s2": []}


def test_match_rows_scales_without_a_t_by_n_array() -> None:
    """T-13-15: 50 000 rows x 2 000 tombstones stay small (searchsorted windows, never a T*N array)."""
    import tracemalloc

    rng = np.random.default_rng(0)
    n_rows = 50_000
    n_tombs = 2_000
    starts = np.sort(rng.integers(0, 5_000_000_000, n_rows)).astype(np.int64)
    durs = np.full(n_rows, 600.0)
    kinds = np.zeros(n_rows, dtype=np.int32)
    tombstones = [
        {
            "id": f"t{i}",
            "start_ms": int(starts[int(rng.integers(0, n_rows))]),
            "dur_s": 600.0,
            "step_ms": D08_STEP,
        }
        for i in range(n_tombs)
    ]
    tracemalloc.start()
    result = match_rows(starts, durs, kinds, tombstones, step_ms=D08_STEP)
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert result.shape == (n_tombs,)
    # A naive len(tombstones) x len(rows) float64 broadcast would need ~800 MB;
    # the searchsorted windows keep the peak far below that.
    assert peak < 64 * 1024 * 1024


# ---------------------------------------------------------------------------
# D-06 pin: identity on the pre-exclusion block_raw table discriminates
# ---------------------------------------------------------------------------


def test_d06_block_raw_preserves_identity_while_the_demoted_table_does_not() -> None:
    """D-06: 30 % of a candidate's train rows dismissed keeps identity on block_raw.

    A new artefact claims 20 train rows; a prior claims the first 12 (Jaccard
    12/20 = 0.6, matched). Dismissing 6 of the candidate's rows (30 %) all inside
    the prior's overlap drops the demoted table's Jaccard to 6/14 < JACCARD_MIN,
    so the negative control proves the block_raw pass discriminates.
    """
    rows = [
        {"rise_w": 1000.0 + i, "fall_w": -1009.5, "dur_s": 120.0, "plateau_w": 1009.5}
        for i in range(20)
    ]
    new = _make_test_artefact("new1", "Kettle", 999.5, 1009.5, 1019.5, 60, 120, 300)
    prior = _make_test_artefact("prior1", "Kettle", 999.5, 1005.5, 1011.5, 60, 120, 300)

    original = _make_test_table(rows)  # block all 0, the pre-exclusion table
    block_raw = dict(original)
    block_raw["block"] = np.zeros(20, dtype=np.int32)

    demoted = dict(original)
    dem_block = np.zeros(20, dtype=np.int32)
    dem_block[6:12] = -1  # 30 % of the candidate's train rows
    demoted["block"] = dem_block

    res_raw = match_identities([new], [prior], {}, block_raw)
    res_demoted = match_identities([new], [prior], {}, demoted)

    assert res_raw[0]["identity"]["status"] == "matched"
    assert res_raw[0]["identity"]["matched"] == "prior1"
    assert res_raw[0]["identity"] == match_identities([new], [prior], {}, original)[0]["identity"]
    assert res_demoted[0]["identity"]["status"] == "new"
    # The negative control really is below the threshold (proves the pin discriminates).
    assert 6 / 14 < JACCARD_MIN
