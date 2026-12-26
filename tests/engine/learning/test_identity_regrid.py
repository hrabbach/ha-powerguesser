"""Engine proofs of the DET-13 regrid pass in match_identities (plan 26-16).

D-31 / D-39 / D-40: after the effective interval changes from an assumed 30 s
grid to a measured 10 s grid, a still-unmatched new artefact can inherit the
signature id of a still-unmatched regrid prior of a confirmed device whose
grid differs, when the two are compatible across the grid change and the pair
is unique on both sides (refuse when ambiguous). Everything else stays exactly
as today (D-38 gate, D-40 confirmed devices only).

All data is synthetic (RPL-04, D-20): tests/fixtures/learning/regrid_traces.py
simulates loads A..E plus one synthetic program.
"""

from __future__ import annotations

import copy
import dataclasses
import random
from functools import lru_cache
from typing import Any

import numpy as np
import pytest

from custom_components.powerguesser.engine.learning.artefact import (
    Box,
    SignatureArtefact,
    State,
)
from custom_components.powerguesser.engine.learning.identity import (
    REGRID_PROGRAM_DUR_FRAC,
    REGRID_PROGRAM_DUR_GRID_STEPS,
    REGRID_PROGRAM_ENERGY_FRAC,
    match_identities,
)
from custom_components.powerguesser.engine.learning.score import gate_proposal, replay
from tests.engine.learning.test_identity import (
    _make_test_artefact,
    _make_test_table,
    _range_artefact,
)
from tests.fixtures.learning.regrid_traces import (
    COARSE_STEP_S,
    METER_STEP_S,
    fit_program_artefact,
    fit_switched_artefact,
    simulate_pair,
    simulate_program,
    simulate_switched,
)

LOAD_NAMES = ("A", "B", "C", "D", "E")
# The smallest rise p50 difference (W) at which two same-duration loads each
# still match their own regrid prior; closer loads are refused as twins.
# Recorded in 26-16-SUMMARY.md for Phase 28's field data.
MIN_TWIN_SEPARATION_W = 104.0


@lru_cache(maxsize=1)
def _switched():
    """10 s and 30 s traces plus the fitted new/old artefacts for A..E."""
    traces_10, traces_30 = simulate_switched()
    new = {
        name: fit_switched_artefact(traces_10, name, f"new_{name}")
        for name in LOAD_NAMES
    }
    old = {
        name: fit_switched_artefact(traces_30, name, f"old_{name}")
        for name in LOAD_NAMES
    }
    return traces_10, traces_30, new, old


def _regrid_priors(names: tuple[str, ...] = LOAD_NAMES) -> list[str]:
    return [f"old_{name}" for name in names]


# --- matches_across_grid ---------------------------------------------------


def test_matches_across_grid_short_load_inherits_the_prior() -> None:
    """B (short load) matches its 10 s refit through the regrid pass and
    inherits the prior id with identity.regrid; C (long load) still matches
    through the Jaccard pass without the regrid key."""
    traces_10, _traces_30, new, old = _switched()
    # The 30 s prior claims none of the 10 s rows: only the regrid pass can match.
    assert replay([old["B"]], traces_10.table, block=0).claims["old_B"] == set()

    res = match_identities(
        [new["B"]], [old["B"]], {}, traces_10.table, regrid_priors=["old_B"]
    )
    assert res[0]["signature_id"] == "old_B"
    assert res[0]["identity"] == {
        "status": "matched",
        "matched": "old_B",
        "merged_into": None,
        "twin_of": None,
        "regrid": True,
    }
    # Without regrid_priors it stays a new candidate (today's behaviour).
    plain = match_identities([new["B"]], [old["B"]], {}, traces_10.table)
    assert plain[0]["signature_id"] == "new_B"
    assert plain[0]["identity"]["status"] == "new"

    # C (80 s) matches through the Jaccard pass: no regrid key.
    res_c = match_identities(
        [new["C"]], [old["C"]], {}, traces_10.table, regrid_priors=["old_C"]
    )
    assert res_c[0]["signature_id"] == "old_C"
    assert res_c[0]["identity"]["status"] == "matched"
    assert "regrid" not in res_c[0]["identity"]


# --- ambiguous -------------------------------------------------------------


def test_ambiguous_twins_are_refused() -> None:
    """A and E (twin loads, boxes overlap) are both compatible with both
    priors: both are refused and stay new candidates, exactly as today."""
    traces_10, traces_30, new, old = _switched()
    priors = [old["A"], old["E"]]
    news = [new["A"], new["E"]]
    res = match_identities(
        news, priors, {}, traces_10.table, regrid_priors=["old_A", "old_E"]
    )
    assert [r["signature_id"] for r in res] == ["new_A", "new_E"]
    for r in res:
        assert r["identity"]["status"] == "new"
        assert r["identity"]["matched"] is None
        assert "regrid" not in r["identity"]
    # The same call without regrid priors gives the same output: the refused
    # twin is never split, it is simply today's new candidate.
    plain = match_identities(news, priors, {}, traces_10.table)
    assert plain == res


# --- never -----------------------------------------------------------------


def test_never_regrid_matches_other_priors() -> None:
    """D-40: same-grid devices, alias ids, retired devices, decision-reconstructed
    priors, dismissed/unconfirmed candidates and a kind mismatch never regrid-match."""
    traces_10, _traces_30, new, old = _switched()

    # (a) A prior on the run's own grid never matches, even when its id is listed.
    same_grid = dataclasses.replace(
        old["B"], extraction={**old["B"].extraction, "grid_s": METER_STEP_S}
    )
    res = match_identities(
        [new["B"]], [same_grid], {}, traces_10.table, regrid_priors=["old_B"]
    )
    assert res[0]["identity"]["status"] == "new"
    assert "regrid" not in res[0]["identity"]

    # (b) An alias id is not a regrid prior: the worker lists the device's own id.
    alias_prior = dataclasses.replace(old["B"], signature_id="alias_B")
    res = match_identities(
        [new["B"]], [alias_prior], {}, traces_10.table, regrid_priors=["old_B"]
    )
    assert res[0]["identity"]["status"] == "new"

    # (c) A retired device's artefact is not in actives: never listed, never matched.
    retired_prior = dataclasses.replace(old["B"], signature_id="retired_B")
    res = match_identities(
        [new["B"]], [retired_prior], {}, traces_10.table, regrid_priors=["old_B"]
    )
    assert res[0]["signature_id"] == "new_B"
    assert res[0]["identity"]["status"] == "new"

    # (d) A decision-reconstructed prior (fake grid_s 30) is never regrid-matched,
    # even when its id is passed: only explicit prior artefacts take part.
    decisions = {
        "dec_B": {
            "status": "named",
            "name": None,
            "merged_into": None,
            "fingerprint": old["B"].fingerprint(),
        }
    }
    res = match_identities(
        [new["B"]], [], decisions, traces_10.table, regrid_priors=["dec_B"]
    )
    assert res[0]["identity"]["status"] == "new"
    assert "regrid" not in res[0]["identity"]

    # (e) Dismissed and unconfirmed candidates are not in actives (not listed).
    dismissed_prior = dataclasses.replace(old["B"], signature_id="dismissed_B")
    dismissed_decisions = {
        "dismissed_B": {"status": "dismissed", "name": None, "merged_into": None}
    }
    res = match_identities(
        [new["B"]],
        [dismissed_prior],
        dismissed_decisions,
        traces_10.table,
        regrid_priors=[],
    )
    assert res[0]["identity"]["status"] == "new"
    unconfirmed_prior = dataclasses.replace(old["B"], signature_id="unconfirmed_B")
    res = match_identities(
        [new["B"]], [unconfirmed_prior], {}, traces_10.table, regrid_priors=[]
    )
    assert res[0]["signature_id"] == "new_B"
    assert res[0]["identity"]["status"] == "new"

    # (f) A kind mismatch never matches, whichever side is the program.
    program_10, program_30 = simulate_program()
    program_old = fit_program_artefact(program_30, "old_prog")
    res = match_identities(
        [new["B"]],
        [program_old],
        {},
        traces_10.table,
        regrid_priors=["old_prog"],
    )
    assert res[0]["identity"]["status"] == "new"
    program_new = fit_program_artefact(program_10, "new_prog")
    res = match_identities(
        [program_new],
        [old["B"]],
        {},
        program_10.table,
        regrid_priors=["old_B"],
    )
    assert res[0]["identity"]["status"] == "new"


# --- program (D-39) --------------------------------------------------------


def test_program_matches_across_grid_by_session_bounds() -> None:
    """D-39: a synthetic program learned on 30 s matches its 10 s relearn by
    session.energy_wh p50 within 10 % and session.dur_s p50 within 5 % plus two
    coarse grid steps; n_segments and the stage count are not compared. One
    outside either bound does not match."""
    program_10, program_30 = simulate_program()
    old = fit_program_artefact(program_30, "old_prog")
    new = fit_program_artefact(program_10, "new_prog")

    # The segment count changed with the grid and the 30 s prior's n_segments
    # box claims none of the 10 s rows: only the regrid pass can match.
    assert replay([old], program_10.table, block=0).claims["old_prog"] == set()

    res = match_identities(
        [new], [old], {}, program_10.table, regrid_priors=["old_prog"]
    )
    assert res[0]["signature_id"] == "old_prog"
    assert res[0]["identity"]["status"] == "matched"
    assert res[0]["identity"]["regrid"] is True

    old_e = old.session["energy_wh"]["p50"]
    new_e = new.session["energy_wh"]["p50"]
    old_d = old.session["dur_s"]["p50"]
    new_d = new.session["dur_s"]["p50"]
    assert abs(new_e - old_e) <= REGRID_PROGRAM_ENERGY_FRAC * abs(old_e)
    coarse = float(max(COARSE_STEP_S, METER_STEP_S))
    dur_tol = (
        REGRID_PROGRAM_DUR_FRAC * abs(old_d)
        + REGRID_PROGRAM_DUR_GRID_STEPS * coarse
    )
    assert abs(new_d - old_d) <= dur_tol
    assert old.session["n_segments"] != new.session["n_segments"]

    def _variant(
        art: SignatureArtefact,
        *,
        energy_p50: float | None = None,
        dur_p50: float | None = None,
    ) -> SignatureArtefact:
        session = copy.deepcopy(art.session)
        if energy_p50 is not None:
            session["energy_wh"]["p50"] = energy_p50
        if dur_p50 is not None:
            session["dur_s"]["p50"] = dur_p50
        return dataclasses.replace(art, session=session)

    # One outside the energy bound does not match.
    out_energy = _variant(
        new, energy_p50=old_e * (1.0 + REGRID_PROGRAM_ENERGY_FRAC + 0.02)
    )
    res_e = match_identities(
        [out_energy], [old], {}, program_10.table, regrid_priors=["old_prog"]
    )
    assert res_e[0]["signature_id"] == "new_prog"
    assert res_e[0]["identity"]["status"] == "new"

    # One outside the duration bound does not match.
    out_dur = _variant(new, dur_p50=old_d + dur_tol + 1.0)
    res_d = match_identities(
        [out_dur], [old], {}, program_10.table, regrid_priors=["old_prog"]
    )
    assert res_d[0]["signature_id"] == "new_prog"
    assert res_d[0]["identity"]["status"] == "new"

    # Inside both bounds it does match (the rule, not something else, decides).
    inside = _variant(
        new,
        energy_p50=old_e * (1.0 + REGRID_PROGRAM_ENERGY_FRAC * 0.9),
        dur_p50=old_d + dur_tol * 0.9,
    )
    res_in = match_identities(
        [inside], [old], {}, program_10.table, regrid_priors=["old_prog"]
    )
    assert res_in[0]["signature_id"] == "old_prog"
    assert res_in[0]["identity"]["regrid"] is True


# --- empty -----------------------------------------------------------------


def test_empty_regrid_priors_equals_today() -> None:
    """With regrid_priors empty (or absent) match_identities returns today's
    output: the pass does nothing on empty, and existing shapes are unchanged."""
    traces_10, _traces_30, new, old = _switched()
    news = [new[name] for name in LOAD_NAMES]
    priors = [old[name] for name in LOAD_NAMES]
    today = match_identities(news, priors, {}, traces_10.table)
    assert (
        match_identities(news, priors, {}, traces_10.table, regrid_priors=())
        == today
    )
    assert (
        match_identities(news, priors, {}, traces_10.table, regrid_priors=[])
        == today
    )
    by_label = {art["label"]: art["signature_id"] for art in today}
    assert by_label["B"] == "new_B"
    assert "regrid" not in today[0]["identity"]

    # Shapes from tests/engine/learning/test_identity.py stay byte-identical.
    table = _make_test_table(
        [
            {"rise_w": 2000.0, "fall_w": -2000.0, "dur_s": 120.0},
            {"rise_w": 1500.0, "fall_w": -1500.0, "dur_s": 600.0},
        ]
    )
    scenarios: list[tuple[Any, ...]] = [
        (
            [_make_test_artefact("n1", "N", 1900, 2000, 2100, 90, 120, 150)],
            [_make_test_artefact("p1", "P", 1900, 2000, 2100, 90, 120, 150)],
            {},
            table,
            (),
        ),
        (
            [_range_artefact("n2", 0, 9)],
            [],
            {
                "d1": {
                    "status": "dismissed",
                    "name": None,
                    "merged_into": None,
                    "fingerprint": {
                        "kind": "switched",
                        "states": [
                            {
                                "rise_w": {"lo": 1500.0, "p50": 2000.0, "hi": 2500.0},
                                "fall_w": {"lo": -2500.0, "p50": -2000.0, "hi": -1500.0},
                                "dur_s": {"lo": 5.0, "p50": 50.0, "hi": 105.0},
                                "plateau_w": {"lo": 1500.0, "p50": 2000.0, "hi": 2500.0},
                                "phase_share": None,
                            }
                        ],
                    },
                }
            },
            _make_test_table(
                [
                    {"rise_w": 2000.0, "fall_w": -2000.0, "dur_s": float((i + 1) * 10)}
                    for i in range(50)
                ]
            ),
            (),
        ),
        (
            [_range_artefact("newM", 0, 19), _range_artefact("newN", 0, 11)],
            [_range_artefact("ownedO", 0, 19)],
            {},
            _make_test_table(
                [
                    {"rise_w": 2000.0, "fall_w": -2000.0, "dur_s": float((i + 1) * 10)}
                    for i in range(20)
                ]
            ),
            ("ownedO",),
        ),
    ]
    for new_a, priors_a, dec, tbl, owned in scenarios:
        base = match_identities(new_a, priors_a, dec, tbl, owned=owned)
        with_empty = match_identities(
            new_a, priors_a, dec, tbl, owned=owned, regrid_priors=()
        )
        assert with_empty == base


# --- gate (D-38) -----------------------------------------------------------


def _val_table(rows: list[dict[str, float]]) -> dict[str, np.ndarray]:
    """A validation-block (block 1) switched episode table."""
    n = len(rows)
    return {
        "start_i": np.arange(n, dtype=np.int64),
        "end_i": np.arange(n, dtype=np.int64) + 1,
        "rise_w": np.array([r["rise_w"] for r in rows], dtype=np.float64),
        "fall_w": np.array([r["fall_w"] for r in rows], dtype=np.float64),
        "dur_s": np.array([r["dur_s"] for r in rows], dtype=np.float64),
        "plateau_w": np.array(
            [r.get("plateau_w", r["rise_w"]) for r in rows], dtype=np.float64
        ),
        "energy_wh": np.array(
            [r.get("energy_wh", 20.0) for r in rows], dtype=np.float64
        ),
        "kind": np.zeros(n, dtype=np.int32),
        "block": np.ones(n, dtype=np.int32),
    }


def test_gate_verdict_is_unchanged_for_a_grid_changed_device() -> None:
    """D-38: the D-17 gate (proposed_S >= active_S, zero tolerance) is unchanged
    for a device whose active grid differs from the run grid. When the old 30 s
    boxes over-claim other loads on the run's validation block the gate rejects
    the correct regrid (today's verdict); with no over-claim it passes."""
    _traces_10, _traces_30, new, old = _switched()
    proposed = new["B"]
    active = old["B"]
    b_row = {
        "rise_w": 1300.0,
        "fall_w": -1300.0,
        "dur_s": 40.0,
        "plateau_w": 1300.0,
        "energy_wh": 20.0,
    }
    other_row = {
        "rise_w": 1300.0,
        "fall_w": -1300.0,
        "dur_s": 60.0,
        "plateau_w": 1300.0,
        "energy_wh": 20.0,
    }
    # The old 30 s boxes (dur 57-63) claim the 60 s other-load rows; the new
    # 10 s boxes (dur 28.5-52.5) claim the three 40 s B rows only.
    overclaim = _val_table([b_row, b_row, b_row] + [other_row] * 8)
    rejected = gate_proposal(proposed, active, overclaim, residual_wh=220.0)
    assert rejected == {
        "passed": False,
        "proposed_S": round(60.0 / 220.0, 5),
        "active_S": round(160.0 / 220.0, 5),
        "basis": "learning_split_val",
    }
    assert rejected["proposed_S"] < rejected["active_S"]

    # No over-claim: the old boxes claim nothing, the new boxes claim the B rows.
    clean = _val_table([b_row, b_row, b_row])
    accepted = gate_proposal(proposed, active, clean, residual_wh=60.0)
    assert accepted == {
        "passed": True,
        "proposed_S": 1.0,
        "active_S": 0.0,
        "basis": "learning_split_val",
    }


# --- boundary --------------------------------------------------------------


def _single_state(
    sig_id: str,
    grid_s: int,
    *,
    dur: tuple[float, float, float],
    rise: tuple[float, float, float] = (1800.0, 1900.0, 2000.0),
    fall: tuple[float, float, float] = (-2000.0, -1900.0, -1800.0),
    plateau: tuple[float, float, float] = (1800.0, 1900.0, 2000.0),
) -> SignatureArtefact:
    state = State(
        name="on",
        rise_w=Box(*rise),
        fall_w=Box(*fall),
        dur_s=Box(*dur),
        plateau_w=Box(*plateau),
        phase_share=None,
    )
    return SignatureArtefact(
        schema_version=1,
        signature_id=sig_id,
        kind="switched",
        label=sig_id,
        category="unknown",
        extraction={"grid_s": grid_s, "edge_threshold_w": 120, "merge_samples": 2, "pair_tol": 0.25},
        states=(state,),
        session=None,
        time_prior={"hour": [1 / 24] * 24, "dow": [1 / 7] * 7},
        constraints={"max_concurrent": 1},
        provenance={"run_id": "test", "round": 1},
        scores={"train": None, "val": None, "validated": False, "conflicts": 0},
    )


def _claim_table(dur_s: float, rise_w: float) -> dict[str, np.ndarray]:
    """One train-block switched row the new artefact claims and the old does not."""
    return {
        "start_i": np.array([0], dtype=np.int64),
        "end_i": np.array([1], dtype=np.int64),
        "rise_w": np.array([rise_w], dtype=np.float64),
        "fall_w": np.array([-rise_w], dtype=np.float64),
        "dur_s": np.array([dur_s], dtype=np.float64),
        "plateau_w": np.array([rise_w], dtype=np.float64),
        "energy_wh": np.array([20.0], dtype=np.float64),
        "kind": np.array([0], dtype=np.int32),
        "block": np.array([0], dtype=np.int32),
    }


def test_boundary_duration_inclusive_and_p50_containment() -> None:
    """Edge DET-13 adjacency: a duration difference exactly grid_old + grid_new
    (30 + 10 = 40 s) is compatible (inclusive) and one second more is not; a p50
    exactly on the other artefact's box bound counts as contained."""
    old = _single_state("old", 30, dur=(50.0, 60.0, 70.0))
    at_bound = _single_state("new", 10, dur=(95.0, 100.0, 105.0))
    res = match_identities(
        [at_bound],
        [old],
        {},
        _claim_table(dur_s=100.0, rise_w=1900.0),
        regrid_priors=["old"],
    )
    assert res[0]["signature_id"] == "old"
    assert res[0]["identity"]["regrid"] is True

    over_bound = _single_state("new", 10, dur=(96.0, 101.0, 106.0))
    res_over = match_identities(
        [over_bound],
        [old],
        {},
        _claim_table(dur_s=101.0, rise_w=1900.0),
        regrid_priors=["old"],
    )
    assert res_over[0]["signature_id"] == "new"
    assert res_over[0]["identity"]["status"] == "new"

    # p50 exactly on the other's box bound: old.p50 (1900) == new.lo (1900),
    # new.p50 (2000) == old.hi (2000), so the boxes mutually contain each p50.
    contained_old = _single_state(
        "old",
        30,
        dur=(50.0, 60.0, 70.0),
        rise=(1800.0, 1900.0, 2000.0),
        fall=(-2000.0, -1900.0, -1800.0),
        plateau=(1800.0, 1900.0, 2000.0),
    )
    contained_new = _single_state(
        "new",
        10,
        dur=(95.0, 100.0, 105.0),
        rise=(1900.0, 2000.0, 2100.0),
        fall=(-2100.0, -2000.0, -1900.0),
        plateau=(1900.0, 2000.0, 2100.0),
    )
    res_bound = match_identities(
        [contained_new],
        [contained_old],
        {},
        _claim_table(dur_s=100.0, rise_w=2000.0),
        regrid_priors=["old"],
    )
    assert res_bound[0]["signature_id"] == "old"
    assert res_bound[0]["identity"]["regrid"] is True

    outside_new = _single_state(
        "new",
        10,
        dur=(95.0, 100.0, 105.0),
        rise=(1900.0, 2000.1, 2100.0),
        fall=(-2100.0, -2000.1, -1900.0),
        plateau=(1900.0, 2000.1, 2100.0),
    )
    res_out = match_identities(
        [outside_new],
        [contained_old],
        {},
        _claim_table(dur_s=100.0, rise_w=2000.0),
        regrid_priors=["old"],
    )
    assert res_out[0]["identity"]["status"] == "new"


# --- order -----------------------------------------------------------------


def test_order_of_inputs_does_not_change_matches() -> None:
    """Edge DET-13 ordering: shuffling the new artefacts and the priors gives
    the same matches; the result depends only on the sorted ids."""
    traces_10, _traces_30, new, old = _switched()
    news = [new[name] for name in LOAD_NAMES]
    priors = [old[name] for name in LOAD_NAMES]
    regrid_ids = _regrid_priors()

    def _mapping(news_in: list[SignatureArtefact], priors_in: list[SignatureArtefact]):
        res = match_identities(
            list(news_in), list(priors_in), {}, traces_10.table, regrid_priors=regrid_ids
        )
        return {src.label: (r["signature_id"], r["identity"]) for src, r in zip(news_in, res)}

    ordered = _mapping(news, priors)
    shuffled_news = list(news)
    random.Random(7).shuffle(shuffled_news)
    shuffled_priors = list(priors)
    random.Random(8).shuffle(shuffled_priors)
    assert _mapping(shuffled_news, shuffled_priors) == ordered

    assert ordered["B"] == (
        "old_B",
        {
            "status": "matched",
            "matched": "old_B",
            "merged_into": None,
            "twin_of": None,
            "regrid": True,
        },
    )
    assert ordered["A"][1]["status"] == "new"
    assert ordered["E"][1]["status"] == "new"
    assert ordered["C"][1]["status"] == "matched"
    assert "regrid" not in ordered["C"][1]
    assert ordered["D"][1]["status"] == "matched"
    assert "regrid" not in ordered["D"][1]


# --- twice -----------------------------------------------------------------


def test_twice_same_output() -> None:
    """Edge DET-13 idempotency: the same match_identities call twice gives equal
    output and leaves the input artefacts untouched."""
    traces_10, _traces_30, new, old = _switched()
    news = [new[name] for name in LOAD_NAMES]
    priors = [old[name] for name in LOAD_NAMES]
    regrid_ids = _regrid_priors()
    first = match_identities(
        news, priors, {}, traces_10.table, regrid_priors=regrid_ids
    )
    second = match_identities(
        news, priors, {}, traces_10.table, regrid_priors=regrid_ids
    )
    assert first == second
    assert [art.signature_id for art in news] == [f"new_{n}" for n in LOAD_NAMES]
    assert [art.signature_id for art in priors] == [f"old_{n}" for n in LOAD_NAMES]


# --- separation ------------------------------------------------------------


def test_separation_sweep_finds_the_minimum_twin_separation() -> None:
    """The smallest rise p50 difference at which two same-duration loads still
    each match their own regrid prior; closer loads are refused as twins. The
    figure (W and fraction of the rise p50) is recorded in the SUMMARY for
    Phase 28's field data."""
    def _both_match(separation_w: float) -> bool:
        traces_10, traces_30 = simulate_pair(float(separation_w))
        old = [
            fit_switched_artefact(traces_30, name, f"old_{name}")
            for name in ("base", "near")
        ]
        new = [
            fit_switched_artefact(traces_10, name, f"new_{name}")
            for name in ("base", "near")
        ]
        res = match_identities(
            new,
            old,
            {},
            traces_10.table,
            regrid_priors=["old_base", "old_near"],
        )
        return [r["signature_id"] for r in res] == ["old_base", "old_near"] and all(
            r["identity"].get("regrid") is True for r in res
        )

    assert _both_match(MIN_TWIN_SEPARATION_W) is True
    assert _both_match(MIN_TWIN_SEPARATION_W - 1.0) is False

    # One watt closer: both loads are ambiguous and stay new candidates.
    traces_10, traces_30 = simulate_pair(MIN_TWIN_SEPARATION_W - 1.0)
    old = [
        fit_switched_artefact(traces_30, name, f"old_{name}")
        for name in ("base", "near")
    ]
    new = [
        fit_switched_artefact(traces_10, name, f"new_{name}")
        for name in ("base", "near")
    ]
    refused = match_identities(
        new, old, {}, traces_10.table, regrid_priors=["old_base", "old_near"]
    )
    for r in refused:
        assert r["identity"]["status"] == "new"
        assert "regrid" not in r["identity"]

    # The fraction of the rise p50 the rule needs.
    traces_10, _traces_30 = simulate_pair(MIN_TWIN_SEPARATION_W)
    rise_p50 = fit_switched_artefact(traces_10, "base", "probe").states[0].rise_w.p50
    ratio = MIN_TWIN_SEPARATION_W / rise_p50
    assert ratio == pytest.approx(0.0793, abs=5e-4)
