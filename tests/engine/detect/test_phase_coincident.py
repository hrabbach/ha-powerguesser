"""D-16 scan: single-phase loads starting together never fire a three-phase state.

Synthetic only, generic powers.  A three-phase state whose phase ranges sit
about one third each is driven over traces where single-phase loads start on
the same reading (L1 only, L2 only, L3 only), one reading apart (staggered)
and as a merged edge with the third phase one reading later.  No legacy
reading ("first", "either") and no whole-step read attributes any of them.
On the same traces with ``phases=None`` the gated model gives exactly the
output of the same model without a phase range (the phase check is skipped).
"""

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.online import (
    DeviceModel,
    OnlineDetector,
)
from custom_components.powerguesser.engine.learning.artefact import State
from custom_components.powerguesser.engine.learning.compile import fit_state_boxes
from custom_components.powerguesser.engine.learning.worker import refit_device_ranges
from tests.fixtures.detect_traces import (
    add_run,
    single_phase_load_trace,
    staggered_single_phase_trace,
    staggered_third_phase_trace,
    switched_artefact,
)

GRID_S = 30
THRESHOLD = 120.0

# About one third each, as a widened three-phase range would sit.
THREE_PHASE_SHARES = {
    "l1": (0.28, 0.40),
    "l2": (0.28, 0.40),
    "l3": (0.28, 0.40),
}

# One box wide enough for the 2000 W single-phase steps, the 1400 W merged
# staggered edge and the 700 W next edge, so only the phase gate can refuse.
RISE = (600.0, 1300.0, 2100.0)
FALL = (-2100.0, -1300.0, -600.0)
DUR = (60.0, 120.0, 900.0)
PLATEAU = (600.0, 1300.0, 2100.0)


def _three_phase_model(*, share_basis: str | None = None) -> DeviceModel:
    arte = switched_artefact(
        "three",
        rise=RISE,
        fall=FALL,
        dur=DUR,
        plateau=PLATEAU,
        phase_share=THREE_PHASE_SHARES,
    )
    if share_basis is not None:
        arte["states"][0]["share_basis"] = share_basis
    return DeviceModel.from_artefact("three", arte)


def _no_phase_model() -> DeviceModel:
    return DeviceModel.from_artefact(
        "three",
        switched_artefact(
            "three",
            rise=RISE,
            fall=FALL,
            dur=DUR,
            plateau=PLATEAU,
        ),
    )


def _traces() -> dict[str, tuple[np.ndarray, dict[str, np.ndarray]]]:
    traces = {
        f"{phase}_only": single_phase_load_trace(phase)
        for phase in ("l1", "l2", "l3")
    }
    traces["staggered"] = staggered_single_phase_trace()
    traces["staggered_third"] = staggered_third_phase_trace()
    return traces


TRACES = _traces()

# (label, share_basis, legacy_phase_read): the three readings of D-16.
READINGS = [
    pytest.param(None, "first", id="first"),
    pytest.param(None, "either", id="either"),
    pytest.param("whole", "first", id="whole"),
]


def _drive(
    model: DeviceModel,
    r: np.ndarray,
    phases: dict[str, np.ndarray] | None,
    *,
    legacy_phase_read: str = "first",
):
    det = OnlineDetector(
        [model],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
        legacy_phase_read=legacy_phase_read,
    )
    results = []
    for i in range(len(r)):
        ph = None
        if phases is not None:
            ph = (
                float(phases["l1"][i]),
                float(phases["l2"][i]),
                float(phases["l3"][i]),
            )
        results.append(det.step(float(i) * GRID_S, float(r[i]), ph))
    det.flush()
    return det, results


def _projection(results) -> list[tuple]:
    """Per-step figures that must match between two runs."""
    return [
        (
            round(res.grid_ts, 3),
            sorted((k, round(v, 3)) for k, v in res.device_w.items()),
            sorted(res.on),
            sorted(res.unknown),
            sorted((k, round(v, 6)) for k, v in res.energy_wh_delta.items()),
            res.unattributed_total,
            res.forced_off,
            res.overlap_refused,
            res.joint_attributed,
            sum(res.unverified_episodes.values()),
            round(res.estimated_w, 3),
        )
        for res in results
    ]


@pytest.mark.parametrize(("share_basis", "legacy_phase_read"), READINGS)
@pytest.mark.parametrize("trace_name", sorted(TRACES))
def test_single_phase_starts_never_fire_three_phase_state(
    trace_name: str, share_basis: str | None, legacy_phase_read: str
) -> None:
    """No reading attributes a coincident single-phase start to the three-phase state."""
    r, phases = TRACES[trace_name]
    model = _three_phase_model(share_basis=share_basis)
    det, results = _drive(model, r, phases, legacy_phase_read=legacy_phase_read)

    assert all("three" not in res.on for res in results)
    assert det.drain_episodes().get("three", []) == []


@pytest.mark.parametrize(("share_basis", "legacy_phase_read"), READINGS)
@pytest.mark.parametrize("trace_name", sorted(TRACES))
def test_phases_absent_equals_the_no_phase_model(
    trace_name: str, share_basis: str | None, legacy_phase_read: str
) -> None:
    """With phases=None the phase check is skipped: output equals the no-phase model."""
    r, _phases = TRACES[trace_name]
    gated = _three_phase_model(share_basis=share_basis)
    plain = _no_phase_model()

    _det_gated, gated_results = _drive(
        gated, r, None, legacy_phase_read=legacy_phase_read
    )
    _det_plain, plain_results = _drive(plain, r, None)

    assert _projection(gated_results) == _projection(plain_results)
    # Sanity: with phases absent the residual itself does fire the state, so
    # the equality above compares real detections (D-16 no-phase rule).
    if trace_name in ("l1_only", "l2_only", "l3_only", "staggered_third"):
        assert any("three" in res.on for res in gated_results)


# --- D-16 / D-22: fitted ranges, widened or dropped ---------------------------


def _phase_table(n: int) -> dict[str, np.ndarray]:
    """A synthetic episode table of a three-phase load: one third per phase."""
    one_third = 1.0 / 3.0
    return {
        "start_i": np.arange(n, dtype=np.int64),
        "end_i": np.arange(n, dtype=np.int64) + 4,
        "kind": np.zeros(n, dtype=np.int32),
        "block": np.zeros(n, dtype=np.int32),
        "rise_w": np.full(n, 2000.0, dtype=np.float64),
        "fall_w": np.full(n, -2000.0, dtype=np.float64),
        "dur_s": np.full(n, 240.0, dtype=np.float64),
        "plateau_w": np.full(n, 2000.0, dtype=np.float64),
        "energy_wh": np.full(n, 100.0, dtype=np.float64),
        "hour": np.zeros(n, dtype=np.int32),
        "dow": np.zeros(n, dtype=np.int32),
        "l1_share": np.full(n, one_third, dtype=np.float64),
        "l2_share": np.full(n, one_third, dtype=np.float64),
        "l3_share": np.full(n, one_third, dtype=np.float64),
    }


def _fit_three_phase_state() -> State:
    """A three-phase state fitted by fit_state_boxes from six synthetic runs."""
    return fit_state_boxes(
        _phase_table(6), np.arange(6, dtype=np.int64), THRESHOLD, name="on"
    )


def _model_of(state: State) -> DeviceModel:
    """The live detector model of one fitted three-phase state."""
    arte = switched_artefact("three")
    arte["states"][0] = state.to_dict()
    return DeviceModel.from_artefact("three", arte)


def _fitted_three_phase_model() -> DeviceModel:
    """The fitted three-phase model, its range pinned."""
    state = _fit_three_phase_state()
    # D-11: the fitted range sits around one third (tolerance 0.02 / 0.04,
    # bounds rounded outward to 2 decimals) and is stamped "whole".
    assert state.phase_share == {
        "l1": (0.31, 0.36),
        "l2": (0.31, 0.36),
        "l3": (0.31, 0.36),
    }
    assert state.share_basis == "whole"
    return _model_of(state)


@pytest.mark.parametrize("trace_name", sorted(TRACES))
def test_fitted_widened_phase_range_refuses_single_phase_starts(
    trace_name: str,
) -> None:
    """D-16: a fitted, widened three-phase range still refuses single-phase loads."""
    r, phases = TRACES[trace_name]
    model = _fitted_three_phase_model()

    det, results = _drive(model, r, phases)

    assert all("three" not in res.on for res in results)
    assert det.drain_episodes().get("three", []) == []
    if trace_name in ("l1_only", "l2_only", "l3_only"):
        # Sanity: the fitted power boxes match the trace, so only the phase gate refuses.
        _det_plain, plain_results = _drive(model, r, None)
        assert any("three" in res.on for res in plain_results)


def _split_load_trace(
    shares: tuple[float, float, float],
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """One 2000 W run of eight readings, split over L1, L2 and L3 by ``shares``."""
    n, start_i, on_samples, magnitude_w = 40, 10, 8, 2000.0
    r = np.full(n, 250.0, dtype=np.float64)
    add_run(r, start_i, on_samples, magnitude_w)
    phases = {}
    for name, share in zip(("l1", "l2", "l3"), shares, strict=True):
        phases[name] = np.full(n, 100.0, dtype=np.float64)
        add_run(phases[name], start_i, on_samples, magnitude_w * share)
    return r, phases


def test_fitted_range_detects_a_run_just_outside_the_learned_shares() -> None:
    """DET-06: the live detector takes a run slightly off the learned shares, not a far one."""
    third = 1.0 / 3.0
    model = _model_of(_fit_three_phase_state())

    # The six learned runs are all one third per phase, so p5 = p95 = 1/3. This
    # run is 0.01 off on L1 and L3, half the absolute margin of 0.02.
    near_r, near_phases = _split_load_trace((third + 0.01, third, third - 0.01))
    det, results = _drive(model, near_r, near_phases)
    assert any("three" in res.on for res in results)
    assert det.drain_episodes().get("three", [])

    far_r, far_phases = _split_load_trace((third + 0.05, third, third - 0.05))
    det, results = _drive(model, far_r, far_phases)
    assert all("three" not in res.on for res in results)
    assert det.drain_episodes().get("three", []) == []
    # Only the phase gate refuses it: without phases the same run is detected.
    _det_plain, plain_results = _drive(model, far_r, None)
    assert any("three" in res.on for res in plain_results)


def _d22_refitted_model() -> DeviceModel:
    """D-22: a legacy three-phase state refitted from 4 rows loses its phase check."""
    current = switched_artefact(
        "three",
        rise=RISE,
        fall=FALL,
        dur=DUR,
        plateau=PLATEAU,
        phase_share=THREE_PHASE_SHARES,
    )
    new_art, record = refit_device_ranges(
        current, _phase_table(4), THRESHOLD, provenance={"source": "d22"}
    )
    assert new_art is not None
    assert record["phase_check_dropped"] == ["on"]
    assert new_art.states[0].phase_share is None
    return DeviceModel.from_artefact("three", new_art.to_dict())


def test_d22_dropped_phase_check_lets_coincident_single_phase_loads_fire() -> None:
    """D-22 cost, documented for the owner: without the phase check they fire.

    Re-fitting a legacy three-phase state from four rows drops its phase range
    (below MIN_PHASE_RUNS, D-11/D-22; refit_device_ranges lists the state in
    phase_check_dropped). With the check gone, the single-phase starts that
    the kept ranges refuse are attributed to the state: L1-only, L2-only,
    L3-only and the staggered-third run fire it. The staggered trace does not
    (it stays on with no fall to pair). This pins the observed outcome of
    D-22; the slot is the owner's.
    """
    model = _d22_refitted_model()
    fired: dict[str, bool] = {}
    for trace_name, (r, phases) in sorted(TRACES.items()):
        _det, results = _drive(model, r, phases)
        fired[trace_name] = any("three" in res.on for res in results)

    assert fired == {
        "l1_only": True,
        "l2_only": True,
        "l3_only": True,
        "staggered": False,
        "staggered_third": True,
    }
