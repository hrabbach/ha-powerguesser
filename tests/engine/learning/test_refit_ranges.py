"""Unit tests of the shared offline re-fit ``refit_device_ranges`` (plan 26-02, D-24).

The function is HA-free and numpy-only, and both the replay's re-learned row and
the corrected-range stage of plan 26-14 call it. Every case here is synthetic:
a small episode table of hand-written rows and a switched artefact built by
``tests.fixtures.detect_traces.switched_artefact``.
"""

from __future__ import annotations

import numpy as np

from custom_components.powerguesser.engine.learning import worker
from custom_components.powerguesser.engine.learning.artefact import SignatureArtefact
from custom_components.powerguesser.engine.learning.worker import refit_device_ranges
from tests.fixtures.detect_traces import switched_artefact

PROVENANCE = {"source": "test"}
_PHASE_SHARE = {"l1": (0.9, 1.0), "l2": (0.0, 0.05), "l3": (0.0, 0.05)}


def _table(rows, *, shares: bool = True) -> dict[str, np.ndarray]:
    """A synthetic episode table: rows are (rise, fall, dur, plateau, l1, l2, l3)."""
    n = len(rows)
    table: dict[str, np.ndarray] = {
        "start_i": np.arange(n, dtype=np.int64),
        "end_i": np.arange(n, dtype=np.int64) + 4,
        "kind": np.zeros(n, dtype=np.int32),
        "rise_w": np.array([row[0] for row in rows], dtype=np.float64),
        "fall_w": np.array([row[1] for row in rows], dtype=np.float64),
        "dur_s": np.array([row[2] for row in rows], dtype=np.float64),
        "plateau_w": np.array([row[3] for row in rows], dtype=np.float64),
        "energy_wh": np.full(n, 100.0, dtype=np.float64),
        "hour": np.zeros(n, dtype=np.int32),
        "dow": np.zeros(n, dtype=np.int32),
        "block": np.zeros(n, dtype=np.int32),
    }
    if shares:
        for column, index in (("l1_share", 4), ("l2_share", 5), ("l3_share", 6)):
            table[column] = np.array([row[index] for row in rows], dtype=np.float64)
    return table


def _switched(*, phase: bool = True) -> SignatureArtefact:
    return SignatureArtefact.from_dict(
        switched_artefact(
            "sig-main",
            rise=(1900.0, 2000.0, 2100.0),
            fall=(-2100.0, -2000.0, -1900.0),
            dur=(60.0, 120.0, 300.0),
            plateau=(1900.0, 2000.0, 2100.0),
            grid_s=32,
            threshold_w=120.0,
            phase_share=_PHASE_SHARE if phase else None,
        )
    )


# Rows in the rise/fall/dur/plateau boxes whose phase shares are NOT in the legacy
# range (l1 = 0.5, l2 = 0.3, l3 = 0.2): a union chosen with the legacy range would
# reject them, the selection copy accepts them (26-RESEARCH Code Path 9).
_MATCHING_ROWS = [
    (2000.0, -2000.0, 120.0, 2000.0, 0.5, 0.3, 0.2),
    (2010.0, -1990.0, 130.0, 2010.0, 0.5, 0.3, 0.2),
    (1990.0, -2010.0, 110.0, 1990.0, 0.5, 0.3, 0.2),
    (2005.0, -1995.0, 125.0, 2005.0, 0.5, 0.3, 0.2),
    (1995.0, -2005.0, 115.0, 1995.0, 0.5, 0.3, 0.2),
]
_UNMATCHED_ROW = (500.0, -500.0, 120.0, 500.0, 0.5, 0.3, 0.2)


def test_union_ignores_the_legacy_phase_read_and_counts_the_claimed_rows() -> None:
    current = _switched(phase=True)
    table = _table([*_MATCHING_ROWS, _UNMATCHED_ROW])

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )

    assert isinstance(new_art, SignatureArtefact)
    assert record["n_union"] == 5
    assert record["reason"] is None
    assert record["states_refitted"] == 1
    assert record["phase_check_dropped"] == []
    state = new_art.states[0]
    assert state.rise_w.p50 == 2000.0
    assert new_art.provenance == PROVENANCE
    # No grid stamp (DET-13 re-grids later): extraction stays the stored one.
    assert new_art.extraction == current.extraction


def test_the_fit_matches_refit_from_rows_on_the_same_union() -> None:
    current = _switched(phase=True)
    table = _table(_MATCHING_ROWS)

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )
    direct = worker._refit_from_rows(
        current, table, [0, 1, 2, 3, 4], 120.0, provenance=PROVENANCE
    )

    assert new_art is not None
    assert record["n_union"] == 5
    assert new_art.to_dict()["states"] == direct.to_dict()["states"]


def test_phase_check_dropped_names_a_state_that_lost_its_phase_range() -> None:
    current = _switched(phase=True)
    table = _table(_MATCHING_ROWS, shares=False)

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )

    assert new_art is not None
    assert new_art.states[0].phase_share is None
    assert record["phase_check_dropped"] == ["on"]


def _switched_at(grid_s: int) -> SignatureArtefact:
    """A legacy-stamped artefact stored on ``grid_s`` with the full extraction."""
    data = switched_artefact(
        "sig-main",
        rise=(1900.0, 2000.0, 2100.0),
        fall=(-2100.0, -2000.0, -1900.0),
        dur=(60.0, 120.0, 300.0),
        plateau=(1900.0, 2000.0, 2100.0),
        grid_s=grid_s,
        threshold_w=120.0,
        phase_share=_PHASE_SHARE,
    )
    data["extraction"].update({"merge_samples": 2, "pair_tol": 0.25})
    return SignatureArtefact.from_dict(data)


def test_regrid_restamps_the_grid_when_every_state_was_refitted() -> None:
    """DET-13 (D-31): a measured new grid re-stamps grid_s when every state has >= 3 rows.

    The stored edge threshold and every other extraction key stay as stored
    (research A16); no provenance regrid key is added on an accepted re-grid.
    """
    current = _switched_at(30)
    table = _table(_MATCHING_ROWS)

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE, grid_s=10
    )

    assert new_art is not None
    assert new_art.extraction == {**current.extraction, "grid_s": 10}
    assert new_art.extraction["edge_threshold_w"] == current.extraction["edge_threshold_w"]
    assert new_art.extraction["merge_samples"] == 2
    assert new_art.extraction["pair_tol"] == 0.25
    assert "regrid" not in new_art.provenance
    assert "regrid_reason" not in new_art.provenance
    assert record["n_union"] == 5
    assert record["states_refitted"] == 1


def test_regrid_keeps_the_old_grid_when_a_state_has_too_few_rows() -> None:
    """DET-13 guard: a state with 2 rows keeps its old boxes and the old stamp.

    Stamping the new grid on old boxes would turn a visible grid_mismatch into a
    silent never-detecting device; provenance records kept_old_grid instead.
    """
    current = _switched_at(30)
    table = _table(_MATCHING_ROWS[:2])

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE, grid_s=10
    )

    assert new_art is not None
    assert new_art.extraction == current.extraction
    assert new_art.states[0] == current.states[0]
    assert new_art.provenance["regrid"] == "kept_old_grid"
    assert new_art.provenance["regrid_reason"] == "state_without_rows"
    assert record["regrid"] == "kept_old_grid"
    assert record["regrid_reason"] == "state_without_rows"


def test_regrid_with_no_new_grid_or_the_same_grid_is_unchanged() -> None:
    """grid_s None or equal to the stored grid gives exactly today's output."""
    current = _switched_at(30)
    table = _table(_MATCHING_ROWS)

    base, base_record = refit_device_ranges(current, table, 120.0, provenance=PROVENANCE)
    same, same_record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE, grid_s=30
    )
    no_grid, _record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE, grid_s=None
    )

    assert base is not None and same is not None and no_grid is not None
    assert same.to_dict() == base.to_dict()
    assert no_grid.to_dict() == base.to_dict()
    assert base.extraction == current.extraction
    assert "regrid" not in base.provenance
    assert "regrid" not in same.provenance
    assert same_record["n_union"] == base_record["n_union"] == 5


def test_current_is_never_mutated_and_the_selection_copy_keeps_the_range() -> None:
    current = _switched(phase=True)
    before = current.to_dict()
    table = _table(_MATCHING_ROWS)

    new_art, _record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )

    assert current.to_dict() == before
    assert current.states[0].phase_share == _PHASE_SHARE
    assert new_art is not None
    # The re-fitted state reads the table's shares (0.5 / 0.3 / 0.2), not the
    # legacy range - proof the union was chosen with the check off. D-11: 5
    # finite rows give a stamped range, widened by the 0.02 / 0.04 tolerance.
    assert new_art.states[0].phase_share is not None
    assert new_art.states[0].phase_share["l1"] == (0.48, 0.52)
    assert new_art.states[0].share_basis == "whole"


def test_d22_refit_from_four_rows_drops_the_legacy_phase_check() -> None:
    """D-22: re-fitting a legacy three-phase state from 4 rows drops its phase check.

    Four rows are below the new MIN_PHASE_RUNS = 5 (D-11), so the re-fitted state
    gets phase_share None and refit_device_ranges lists the state in
    phase_check_dropped. The update proposal carries that list to the owner
    (plan 26-14); the cost of the dropped check is pinned in test_phase_coincident.py.
    """
    current = _switched(phase=True)
    table = _table(_MATCHING_ROWS[:4])

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )

    assert isinstance(new_art, SignatureArtefact)
    assert record["n_union"] == 4
    assert record["states_refitted"] == 1
    assert record["phase_check_dropped"] == ["on"]
    state = new_art.states[0]
    assert state.phase_share is None
    assert state.share_basis is None


def test_a_program_artefact_returns_none_with_not_switched() -> None:
    program = SignatureArtefact.from_dict(
        {
            **switched_artefact("sig-prog", grid_s=32, threshold_w=120.0),
            "kind": "program",
        }
    )
    table = _table(_MATCHING_ROWS)

    new_art, record = refit_device_ranges(
        program, table, 120.0, provenance=PROVENANCE
    )

    assert new_art is None
    assert record["reason"] == "not_switched"
    assert record["n_union"] == 0


def test_an_empty_union_returns_none_with_empty_union() -> None:
    current = _switched(phase=True)
    table = _table([_UNMATCHED_ROW])

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )

    assert new_art is None
    assert record["reason"] == "empty_union"
    assert record["n_union"] == 0
    assert record["phase_check_dropped"] == []


def test_no_artefact_and_no_table_block_never_raise() -> None:
    current = _switched(phase=True)
    empty = _table([])
    empty.pop("block")

    new_art, record = refit_device_ranges(
        current, empty, 120.0, provenance=PROVENANCE
    )

    assert new_art is None
    assert record["reason"] == "empty_union"

    missing, missing_record = refit_device_ranges(
        None, _table(_MATCHING_ROWS), 120.0, provenance=PROVENANCE
    )
    assert missing is None
    assert missing_record["reason"] == "not_switched"


def test_a_table_without_block_treats_every_row_as_block_zero() -> None:
    current = _switched(phase=True)
    table = _table(_MATCHING_ROWS)
    table.pop("block")

    new_art, record = refit_device_ranges(
        current, table, 120.0, provenance=PROVENANCE
    )

    assert new_art is not None
    assert record["n_union"] == 5
