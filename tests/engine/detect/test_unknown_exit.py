"""DET-11 / D-25 / D-32: the unknown-entry tally and the sub-threshold refusal.

Task 1 of plan 26-13: every entry into the detector's unknown state is counted
per device and per path (the replay totals read these counts), and a stored
rise below the effective edge threshold is refused as a model error at all
three compile sites (live, mirror, replay).

Task 3 (owner pick B1 + B2, D-29 Z2): an unknown device leaves unknown when
the residual is back at the rolling low percentile of the recent residual (the
household base level, the 430 W base-load case), and an unknown program
re-arms on an unambiguous stage-1 entry rise.  Every test of the base-load
case also carries a switched device whose base load exceeds 0.5 x min_step.
"""

import math

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.online import (
    GAP_HOLD_STEPS,
    LOW_RESIDUAL_FRACTION,
    LOW_RESIDUAL_STEPS,
    DeviceModel,
    OnlineDetector,
    compile_model,
)
from custom_components.powerguesser.engine.detect.replay import replay_online
from custom_components.powerguesser.engine.learning.episodes import MIN_EDGE_W
from custom_components.powerguesser.engine.validation.livechain import (
    compile_model_set,
)
from tests.fixtures.detect_traces import (
    add_run,
    base_load_switched_artefact,
    grid_trace,
    switched_artefact,
)
from tests.fixtures.programs import (
    dishwasher_stages,
    low_step_program_artefact,
    program_artefact,
    program_into_unknown_trace,
    program_run,
)

GRID_S = 30
THRESHOLD = 120.0


def _switched_detector(key: str = "k", **kwargs):
    artefact = switched_artefact(key, **kwargs)
    model = DeviceModel.from_artefact(key, artefact)
    return OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD), model


def _program_detector(**kwargs):
    artefact = program_artefact("dishwasher", dishwasher_stages(), **kwargs)
    model = compile_model("dishwasher", artefact)
    return OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD), model


def _drive(det: OnlineDetector, r: np.ndarray, *, stop: int | None = None, ts0: float = 0.0):
    end = len(r) if stop is None else min(stop, len(r))
    return [det.step(ts0 + float(i) * GRID_S, float(r[i])) for i in range(end)]


def _device(artefact: dict) -> dict:
    return {
        "status": "confirmed",
        "active_v": 1,
        "versions": [{"v": 1, "artefact": artefact}],
    }


# ---------------------------------------------------------------------------
# The unknown-entry tally, one reason per path
# ---------------------------------------------------------------------------


def test_stuck_guard_counts_stuck_and_the_tally_is_not_persisted() -> None:
    """The stuck-ON guard passes "stuck"; the tally stays in memory only."""
    det, _ = _switched_detector("k", dur=(60.0, 120.0, 180.0))  # max_on_s = 270 s
    r = grid_trace(40, noise_w=0.0)
    add_run(r, 2, 37, 2000.0)
    _drive(det, r)

    assert det.unknown_entries["k"]["stuck"] == 1
    assert det.unknown_entries == {"k": {"stuck": 1}}

    state = det.state()
    assert "unknown_entries" not in state
    assert "unknown_entries" not in state["devices"]["k"]
    fresh, _ = _switched_detector("k", dur=(60.0, 120.0, 180.0))
    fresh.restore(state, float(state["last_grid_ts"]) + GRID_S)
    assert "k" in fresh.unknown
    assert fresh.unknown_entries == {}


def test_gap_counts_gap_for_a_switched_device() -> None:
    """A NaN run longer than GAP_HOLD_STEPS puts the ON device into "gap"."""
    det, _ = _switched_detector()
    r = grid_trace(30, noise_w=0.0)
    add_run(r, 2, 27, 2000.0)  # still ON past the gap
    r[10:14] = np.nan
    _drive(det, r)

    assert det.unknown_entries == {"k": {"gap": 1}}


def test_post_gap_check_counts_post_gap() -> None:
    """The D-31 one-shot check puts an OFF device into "post_gap"."""
    det, _ = _switched_detector()
    for i in range(GAP_HOLD_STEPS + 1):
        det.step(float(i) * GRID_S, math.nan)
    det.step(float(GAP_HOLD_STEPS + 1) * GRID_S, 250.0 + 2000.0)
    assert det.unknown_entries == {"k": {"post_gap": 1}}


def test_restore_after_gap_counts_restore() -> None:
    """A stored ON device restored after a gap enters through "restore"."""
    artefact = switched_artefact("k", dur=(60.0, 120.0, 6000.0))
    model = DeviceModel.from_artefact("k", artefact)
    det1 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    r = grid_trace(20, noise_w=0.0)
    add_run(r, 2, 17, 2000.0)  # still ON at the end of the trace
    _drive(det1, r)
    state = det1.state()
    assert state["devices"]["k"]["on"] is True

    det2 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    det2.restore(state, float(len(r)) * GRID_S + (GAP_HOLD_STEPS + 1) * GRID_S)
    assert "k" in det2.unknown
    assert det2.unknown_entries == {"k": {"restore": 1}}


def test_set_models_drop_counts_set_models() -> None:
    """Dropping the model of an ON device parks it unknown through "set_models"."""
    artefact = switched_artefact("k", dur=(60.0, 120.0, 6000.0))
    model = DeviceModel.from_artefact("k", artefact)
    det = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    r = grid_trace(20, noise_w=0.0)
    add_run(r, 2, 17, 2000.0)
    _drive(det, r)
    assert det.state()["devices"]["k"]["on"] is True

    det.set_models([])
    assert det.unknown_entries == {"k": {"set_models": 1}}


def test_program_gap_counts_gap() -> None:
    """A program running across a NaN gap enters through "gap"."""
    det, _ = _program_detector()
    r = grid_trace(400)
    program_run(r, 100, dishwasher_stages())
    r[125:130] = np.nan
    _drive(det, r)

    assert det.unknown_entries == {"dishwasher": {"gap": 1}}


def test_program_diverge_counts_diverge() -> None:
    """An abandoned program run (out of box) enters through "diverge"."""
    det, _ = _program_detector()
    r = grid_trace(400)
    program_run(r, 100, [(2000.0, 20), (150.0, 10)])  # abandoned in stage 2
    _drive(det, r)

    assert det.unknown_entries == {"dishwasher": {"diverge": 1}}


def test_program_overdue_counts_overdue() -> None:
    """A stage held past STUCK_FACTOR x dur_s.hi enters through "overdue"."""
    det, _ = _program_detector()
    r = grid_trace(500)
    program_run(r, 100, [(2000.0, 20), (150.0, 60), (2000.0, 16), (200.0, 20)])
    _drive(det, r, stop=200)

    assert det.unknown_entries == {"dishwasher": {"overdue": 1}}


def test_program_max_run_counts_max_run() -> None:
    """A run longer than max_run_s enters through "max_run"."""
    det, _ = _program_detector(session_dur_s=(300.0, 400.0, 1000.0))
    r = grid_trace(300)
    program_run(r, 100, [(2000.0, 20), (150.0, 30), (2000.0, 20), (200.0, 20)])
    _drive(det, r)

    assert det.unknown_entries == {"dishwasher": {"max_run": 1}}


def test_program_restore_after_gap_counts_restore() -> None:
    """A running program restored after a gap enters through "restore"."""
    det, _ = _program_detector()
    r = grid_trace(190)
    program_run(r, 100, dishwasher_stages())
    _drive(det, r, stop=160)  # snapshot mid-run (stage 3)
    snap = det.state()

    det2, _ = _program_detector()
    last_ts = float(snap["last_grid_ts"])
    det2.restore(snap, last_ts + (GAP_HOLD_STEPS + 2) * GRID_S)
    assert "dishwasher" in det2.unknown
    assert det2.unknown_entries == {"dishwasher": {"restore": 1}}


def test_program_set_models_drop_counts_set_models() -> None:
    """Dropping the model of a running program parks it through "set_models"."""
    det, _ = _program_detector()
    r = grid_trace(190)
    program_run(r, 100, dishwasher_stages())
    _drive(det, r, stop=160)
    assert det.state()["devices"]["dishwasher"]["on"] is True

    det.set_models([])
    assert det.unknown_entries == {"dishwasher": {"set_models": 1}}


# ---------------------------------------------------------------------------
# D-25 / D-32: a rise p50 below the effective threshold is refused
# ---------------------------------------------------------------------------


def test_from_artefact_refuses_rise_p50_below_threshold_and_names_the_state() -> None:
    """threshold_w refuses a sub-threshold state by name; without it, today's behaviour."""
    artefact = switched_artefact(
        "low",
        rise=(60.0, 80.0, 100.0),
        fall=(-100.0, -80.0, -60.0),
        plateau=(60.0, 80.0, 100.0),
    )
    artefact["states"][0]["name"] = "sub-threshold"

    model = DeviceModel.from_artefact("low", artefact)
    assert model.min_step_w == 80.0

    with pytest.raises(ValueError, match="sub-threshold"):
        DeviceModel.from_artefact("low", artefact, threshold_w=120.0)

    # exactly at the threshold is not below it
    assert DeviceModel.from_artefact("low", artefact, threshold_w=80.0).min_step_w == 80.0


@pytest.mark.parametrize("stored", [0.0, None])
def test_zero_or_missing_stored_threshold_below_min_edge_is_refused(
    stored: float | None,
) -> None:
    """D-32 case (a): own threshold 0/missing, rise p50 below MIN_EDGE_W is refused."""
    artefact = switched_artefact(
        "low",
        rise=(60.0, 80.0, 100.0),
        fall=(-100.0, -80.0, -60.0),
        plateau=(60.0, 80.0, 100.0),
    )
    if stored is None:
        artefact["extraction"].pop("edge_threshold_w", None)
    else:
        artefact["extraction"]["edge_threshold_w"] = stored

    mirror = compile_model_set({"dev": _device(artefact)}, 30)
    assert mirror.models == ()
    assert mirror.errors == frozenset({"dev"})
    assert mirror.threshold_w == MIN_EDGE_W

    replay = replay_online([artefact], np.zeros(2, dtype=np.float64), 30.0)
    assert replay.model_keys == ()
    assert replay.errors == frozenset({"low"})
    assert replay.threshold_w == MIN_EDGE_W


def test_effective_threshold_is_the_lowest_stored_not_each_own() -> None:
    """D-32 case (b): stored 150 and 300 give T=150; a 200 W rise stays compiled."""
    a = switched_artefact(
        "a",
        rise=(650.0, 700.0, 750.0),
        fall=(-750.0, -700.0, -650.0),
        plateau=(650.0, 700.0, 750.0),
        threshold_w=150.0,
    )
    b = switched_artefact(
        "b",
        rise=(150.0, 200.0, 250.0),
        fall=(-250.0, -200.0, -150.0),
        plateau=(150.0, 200.0, 250.0),
        threshold_w=300.0,
    )

    mirror = compile_model_set({"a": _device(a), "b": _device(b)}, 30)
    assert {model.key for model in mirror.models} == {"a", "b"}
    assert mirror.errors == frozenset()
    assert mirror.threshold_w == 150.0

    replay = replay_online([a, b], np.zeros(2, dtype=np.float64), 30.0)
    assert set(replay.model_keys) == {"a", "b"}
    assert replay.errors == frozenset()
    assert replay.threshold_w == 150.0


def test_threshold_is_not_recomputed_after_a_model_moves_to_errors() -> None:
    """One pass: the failing device's 130 W stored threshold keeps T at 130."""
    good = switched_artefact(
        "good",
        rise=(1800.0, 2000.0, 2200.0),
        fall=(-2200.0, -2000.0, -1800.0),
        plateau=(1800.0, 2000.0, 2200.0),
        threshold_w=150.0,
    )
    low = switched_artefact(
        "low",
        rise=(80.0, 100.0, 120.0),
        fall=(-120.0, -100.0, -80.0),
        plateau=(80.0, 100.0, 120.0),
        threshold_w=130.0,
    )

    mirror = compile_model_set({"good": _device(good), "low": _device(low)}, 30)
    assert [model.key for model in mirror.models] == ["good"]
    assert mirror.errors == frozenset({"low"})
    assert mirror.threshold_w == 130.0

    replay = replay_online([good, low], np.zeros(2, dtype=np.float64), 30.0)
    assert replay.model_keys == ("good",)
    assert replay.errors == frozenset({"low"})
    assert replay.threshold_w == 130.0


# ---------------------------------------------------------------------------
# Task 3 (DET-11, owner pick B1 + B2, D-29 Z2): the base-level unknown exit
# and the stage-1 re-arm
# ---------------------------------------------------------------------------

BASE_W = 430.0
SWITCHED_STEP_W = 600.0


def _low_step_detector():
    model = compile_model("low-step", low_step_program_artefact())
    return OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD), model


def _base_switched_detector():
    artefact = base_load_switched_artefact("base-dev", step_w=SWITCHED_STEP_W)
    model = DeviceModel.from_artefact("base-dev", artefact)
    return OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD), model


def test_program_at_430w_base_leaves_unknown_once_readings_are_back() -> None:
    """DET-11 (B1): the recorded path (overdue) at a 430 W base load exits unknown.

    The program has all-optional stages and a 200 W stage-1 entry p50, so the
    old absolute exit threshold (0.5 x 200 = 100 W) lies below the 430 W base
    load and could never fire.  The rolling low percentile of the residual
    gives the base level; once the readings are back at it the device leaves
    unknown and reports 0 W again.  The same replay carries a switched device
    whose base load exceeds 0.5 x its min_step (D-29 Z2): it stays unknown
    while the residual is flat at the base (no drop evidence) and leaves
    unknown with a power value once the readings are back at the base.
    """
    prog = compile_model("low-step", low_step_program_artefact())
    sw_artefact = base_load_switched_artefact("base-dev", step_w=SWITCHED_STEP_W)
    switched = DeviceModel.from_artefact("base-dev", sw_artefact)
    assert prog.min_step_w == 200.0
    assert LOW_RESIDUAL_FRACTION * prog.min_step_w < BASE_W
    assert switched.min_step_w == SWITCHED_STEP_W
    assert LOW_RESIDUAL_FRACTION * switched.min_step_w < BASE_W
    det = OnlineDetector(
        [prog, switched],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
        unknown={"base-dev"},
    )
    r = program_into_unknown_trace(base_w=BASE_W)
    results = _drive(det, r)
    key = "low-step"
    assert det.unknown_entries[key] == {"overdue": 1}
    unk = [i for i, res in enumerate(results) if key in res.unknown]
    assert unk, "the overdue program never entered unknown"
    # while the stage-1 level is held (samples 21..100) the device stays unknown
    assert all(key in results[i].unknown for i in range(unk[0], 101))
    # the switched Z2 device stays unknown while the residual is flat/high
    assert all("base-dev" in res.unknown for res in results[:101])
    # once the readings are back at the 430 W base both leave unknown with 0 W
    left = [i for i in range(unk[0], len(results)) if key not in results[i].unknown]
    assert left, "the program stayed pinned in unknown at the 430 W base load"
    assert left[0] > 100
    assert results[left[0]].device_w[key] == 0.0
    assert key not in results[left[0]].on
    assert all(key not in res.unknown for res in results[left[0] :])
    assert det.unknown_entries[key] == {"overdue": 1}  # the exit adds no entry
    sw_left = next(
        i for i in range(unk[0], len(results)) if "base-dev" not in results[i].unknown
    )
    assert sw_left > 100
    assert results[sw_left].device_w["base-dev"] == 0.0
    assert "base-dev" not in results[sw_left].on
    assert all("base-dev" not in res.unknown for res in results[sw_left:])


def test_unknown_program_stays_unknown_while_the_stage_level_is_held() -> None:
    """DET-11 (B1): evidence-based, no timer: a held stage level never exits."""
    det, _ = _low_step_detector()
    r = grid_trace(320, base_w=BASE_W)
    program_run(r, 20, [(200.0, 299)])  # stage-1 level held past overdue to the end
    results = _drive(det, r)
    key = "low-step"
    assert det.unknown_entries[key] == {"overdue": 1}
    unk = [i for i, res in enumerate(results) if key in res.unknown]
    assert unk
    assert all(key in res.unknown for res in results[unk[0] :])


def test_unknown_program_does_not_leave_while_readings_are_missing() -> None:
    """DET-11: NaN readings never advance the exit; finite low evidence does."""
    det, _ = _low_step_detector()
    r = program_into_unknown_trace(base_w=BASE_W)
    _drive(det, r, stop=101)  # through the end of the held stage (sample 100)
    key = "low-step"
    assert det.unknown_entries[key] == {"overdue": 1}
    # readings go missing at the base: no exit while the readings are missing
    for i in range(101, 121):
        res = det.step(float(i) * GRID_S, math.nan)
        assert key in res.unknown
    # readings return at the base: the exit needs consecutive finite low samples
    for k in range(LOW_RESIDUAL_STEPS - 1):
        res = det.step(float(121 + k) * GRID_S, BASE_W)
        assert key in res.unknown
    left = None
    for k in range(LOW_RESIDUAL_STEPS - 1, 30):
        res = det.step(float(121 + k) * GRID_S, BASE_W)
        if key not in res.unknown:
            left = k
            break
    assert left is not None, "the program stayed unknown at the base load"
    assert res.device_w[key] == 0.0
    assert key not in res.on


def test_program_restart_with_gap_leaves_unknown_at_base_level() -> None:
    """DET-11 (B1): after a restart with a gap, the program exits at the base."""
    model = compile_model("low-step", low_step_program_artefact())
    det1 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    r = grid_trace(100, base_w=BASE_W)
    program_run(r, 20, [(200.0, 60)])  # still running at the snapshot
    _drive(det1, r, stop=42)
    snap = det1.state()
    assert snap["devices"]["low-step"]["on"] is True
    last_ts = float(snap["last_grid_ts"])

    det2 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    det2.restore(snap, last_ts + (GAP_HOLD_STEPS + 2) * GRID_S)
    assert "low-step" in det2.unknown
    assert det2.unknown_entries == {"low-step": {"restore": 1}}

    # readings are back at the 430 W base (the run ended during the restart):
    # the restored rolling base window carries the level -> it exits unknown
    start = last_ts + (GAP_HOLD_STEPS + 3) * GRID_S
    first_left = None
    for k in range(20):
        res = det2.step(start + k * GRID_S, BASE_W)
        if "low-step" not in res.unknown:
            first_left = k
            break
    assert first_left is not None, "the restored program stayed unknown at the base"
    assert first_left >= LOW_RESIDUAL_STEPS - 1
    assert res.device_w["low-step"] == 0.0
    assert "low-step" not in res.on

    # the turned-on-at-the-snapshot run still held after the restart stays unknown
    det3 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    det3.restore(snap, last_ts + (GAP_HOLD_STEPS + 2) * GRID_S)
    for k in range(12):
        res = det3.step(start + k * GRID_S, BASE_W + 200.0)
        assert "low-step" in res.unknown


def test_switched_base_load_restart_with_gap_leaves_unknown_at_base_z2() -> None:
    """D-29 Z2: a switched device whose base exceeds 0.5 x min_step exits unknown.

    min_step is 600 W, so the old absolute exit threshold 300 W lies below the
    430 W base load.  After a restart with a gap the restored device carries
    its rolling base level and has a power value again (0.0 W) once readings
    are back at the base; while the load is still held it stays unknown.
    """
    det1, model = _base_switched_detector()
    assert model.min_step_w == SWITCHED_STEP_W
    assert LOW_RESIDUAL_FRACTION * model.min_step_w < BASE_W
    r = grid_trace(40, base_w=BASE_W)
    add_run(r, 5, 34, SWITCHED_STEP_W)  # ON at the end
    _drive(det1, r)
    state = det1.state()
    assert state["devices"]["base-dev"]["on"] is True
    last_ts = float(state["last_grid_ts"])

    det2 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    det2.restore(state, last_ts + (GAP_HOLD_STEPS + 2) * GRID_S)
    assert "base-dev" in det2.unknown
    assert det2.unknown_entries == {"base-dev": {"restore": 1}}

    start = last_ts + (GAP_HOLD_STEPS + 3) * GRID_S
    first_left = None
    for k in range(20):
        res = det2.step(start + k * GRID_S, BASE_W)
        if "base-dev" not in res.unknown:
            first_left = k
            break
    assert first_left is not None, "the switched device stayed unknown at the base"
    assert first_left >= LOW_RESIDUAL_STEPS - 1
    assert res.device_w["base-dev"] == 0.0
    assert "base-dev" not in res.on

    det3 = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    det3.restore(state, last_ts + (GAP_HOLD_STEPS + 2) * GRID_S)
    for k in range(10):
        res = det3.step(start + k * GRID_S, BASE_W + SWITCHED_STEP_W)
        assert "base-dev" in res.unknown


def test_program_outage_leaves_unknown_once_readings_are_back() -> None:
    """DET-11 (B1): an outage longer than GAP_HOLD_STEPS, then base readings."""
    det, _ = _low_step_detector()
    r = grid_trace(300, base_w=BASE_W)
    program_run(r, 20, [(200.0, 120)])
    r[40:44] = np.nan  # outage longer than GAP_HOLD_STEPS inside the run
    results = _drive(det, r)
    key = "low-step"
    assert det.unknown_entries[key] == {"gap": 1}
    unk = [i for i, res in enumerate(results) if key in res.unknown]
    assert unk
    # after the outage the run's stage level is held through sample 140
    assert all(key in results[i].unknown for i in range(unk[0], 141))
    left = [i for i in range(unk[0], len(results)) if key not in results[i].unknown]
    assert left, "the outage-unknown program stayed immune at the base load"
    assert left[0] > 140
    assert results[left[0]].device_w[key] == 0.0
    assert all(key not in res.unknown for res in results[left[0] :])


def test_switched_outage_leaves_unknown_once_readings_are_back_z2() -> None:
    """D-29 Z2: an outage of a switched device whose base exceeds 0.5 x min_step."""
    det, _ = _base_switched_detector()
    r = grid_trace(80, base_w=BASE_W)
    add_run(r, 5, 24, SWITCHED_STEP_W)  # ON at samples 6..29
    r[30:34] = np.nan  # outage longer than GAP_HOLD_STEPS: the load ends inside it
    r[34:] = BASE_W  # readings are back at the 430 W base, no fall edge
    results = _drive(det, r)
    key = "base-dev"
    assert det.unknown_entries[key] == {"gap": 1}
    unk = [i for i, res in enumerate(results) if key in res.unknown]
    assert unk
    # readings return at sample 34; the base-level exit needs finite low samples
    assert key in results[34].unknown
    assert key in results[36].unknown
    left = [i for i in range(34, len(results)) if key not in results[i].unknown]
    assert left, "the outage-unknown switched device stayed immune at the base"
    assert 37 <= left[0] <= 45
    assert results[left[0]].device_w[key] == 0.0
    assert key not in results[left[0]].on
    assert all(key not in res.unknown for res in results[left[0] :])


def test_unknown_program_rearms_on_unambiguous_stage1_entry_rise() -> None:
    """DET-11 (B2): an unknown program re-arms on a stage-1 entry rise."""
    det, _ = _low_step_detector()
    r = grid_trace(134, base_w=BASE_W)
    r[19:21] = BASE_W
    r[21:101] = BASE_W + 200.0  # long stage-1 hold -> overdue -> unknown at ~57
    r[101:103] = BASE_W  # 2 base samples: fewer than LOW_RESIDUAL_STEPS
    r[103:134] = BASE_W + 200.0  # a new unambiguous stage-1 entry rise (+200 W)
    results = _drive(det, r)
    key = "low-step"
    assert det.unknown_entries[key] == {"overdue": 1}
    # still unknown right before the new rise: the base-level exit did not fire
    assert key in results[102].unknown
    # the rise re-arms the program: unknown is cleared and a pending run starts
    assert key not in results[104].unknown
    assert key not in results[110].unknown
    # once promoted the program is ON again at its stage-1 level (~200 W)
    on = [i for i, res in enumerate(results) if key in res.on]
    assert on, "the re-armed program never promoted"
    assert 160.0 <= results[on[0]].device_w[key] <= 240.0
    assert det.unknown_entries[key] == {"overdue": 1}  # a re-arm is not an entry


def test_unknown_program_stage1_rise_is_refused_when_another_device_fits() -> None:
    """DET-11 (B2): the re-arm needs an unambiguous stage-1 entry rise."""
    prog = compile_model("low-step", low_step_program_artefact())
    other = DeviceModel.from_artefact(
        "other",
        switched_artefact(
            "other",
            rise=(190.0, 200.0, 210.0),
            fall=(-210.0, -200.0, -190.0),
            plateau=(190.0, 200.0, 210.0),
        ),
    )
    det = OnlineDetector([prog, other], grid_s=GRID_S, threshold_w=THRESHOLD)
    r = grid_trace(134, base_w=BASE_W)
    r[19:21] = BASE_W
    r[21:101] = BASE_W + 160.0  # first rise fits only the program stage-1 entry (140..260)
    r[101:103] = BASE_W
    r[103:134] = BASE_W + 200.0  # second rise fits both: refused
    results = _drive(det, r)
    assert det.unknown_entries == {"low-step": {"overdue": 1}}
    assert "low-step" in results[-1].unknown
    assert "other" not in results[-1].on
    assert results[-1].unattributed_total >= 2  # the refused rise (and its fall)
