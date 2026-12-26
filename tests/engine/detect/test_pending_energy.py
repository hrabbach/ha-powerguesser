"""DET-09 / D-13 / D-21: switched energy is held until dur.lo or a verified fall.

The pending bucket accrues every tick the 0.8.0 detector credited directly and
is committed only once the run reaches the reference state's ``dur.lo`` or
ends at a verified matching fall (D-21). A run that ends before either adds
nothing; energy is never subtracted (D-13). The bucket is not persisted: a
device restored mid-run credits directly from the restore.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.online import (
    GAP_HOLD_STEPS,
    DeviceModel,
    OnlineDetector,
)
from tests.fixtures.detect_traces import (
    add_run,
    grid_trace,
    oven_like_artefact,
    switched_artefact,
    switched_state,
)

GRID_S = 30
THRESHOLD = 120.0
BASE = 250.0
DT_H = GRID_S / 3600.0


def _detector(model: DeviceModel, *, grid_s: int = GRID_S) -> OnlineDetector:
    return OnlineDetector([model], grid_s=grid_s, threshold_w=THRESHOLD)


def _two_state_model(sig: str, states: list[dict], **kwargs) -> DeviceModel:
    arte = switched_artefact(sig, **kwargs)
    arte["states"] = states
    return DeviceModel.from_artefact(sig, arte)


def _drive(det: OnlineDetector, r: np.ndarray, *, grid_s: int = GRID_S):
    return [det.step(float(i) * grid_s, float(r[i])) for i in range(len(r))]


# -- behaviour 1: too-short run adds nothing, long run adds the full total ----


def test_oven_like_128s_run_adds_nothing() -> None:
    """DET-09 / D-13: a 128 s run far below the learned duration adds 0 Wh."""
    # 32 s grid: four samples on is 128 s, far below dur.lo 2399.
    grid_s = 32
    model = DeviceModel.from_artefact("oven", oven_like_artefact())
    r = np.full(40, 430.0)
    add_run(r, 5, 4, 1991.0)
    det = _detector(model, grid_s=grid_s)
    results = _drive(det, r, grid_s=grid_s)
    assert det.energy_wh["oven"] == 0.0
    assert all(res.energy_wh_delta["oven"] == 0.0 for res in results)


def test_oven_like_run_reaching_dur_lo_adds_the_full_total() -> None:
    """DET-09 / D-13: a run that reaches dur.lo is credited in full, as 0.8.0 did."""
    model = DeviceModel.from_artefact("oven", oven_like_artefact())
    r = np.full(200, 430.0)
    n_on = 85  # 85 * 30 s = 2550 s >= dur.lo 2399 s and <= dur.hi 9516 s
    add_run(r, 5, n_on, 1991.0)
    det = _detector(model)
    _drive(det, r)
    expected = 1991.0 * n_on * DT_H
    assert det.energy_wh["oven"] == pytest.approx(expected, rel=1e-12)
    episodes = det.drain_episodes()["oven"]
    assert len(episodes) == 1
    assert episodes[0].energy_wh == pytest.approx(expected, rel=1e-12)


# -- behaviour 2 + 8: the dur.lo boundary and the back-dating boundary --------


def test_boundary_elapsed_equal_dur_lo_commits_one_step_earlier_holds() -> None:
    """DET-09 boundary: elapsed == dur.lo commits (>=); one grid step earlier holds."""
    model = DeviceModel.from_artefact(
        "k",
        switched_artefact("k", dur=(90.0, 300.0, 600.0)),
    )
    r = grid_trace(40, noise_w=0.0)
    add_run(r, 5, 6, 2000.0)  # six samples on, pre-edge sample 5
    det = _detector(model)
    results = _drive(det, r)
    edge_ts = 5 * GRID_S
    attribution_step = 7  # edge detects two steps after the pre-edge sample
    assert attribution_step * GRID_S - edge_ts == 60.0  # one step less than dur.lo
    assert results[attribution_step].energy_wh_delta["k"] == 0.0
    commit_step = 8
    assert commit_step * GRID_S - edge_ts == 90.0  # exactly dur.lo
    # two back-dated intervals held + this tick's one interval, committed at once
    assert results[commit_step].energy_wh_delta["k"] == pytest.approx(
        2000.0 * DT_H * 3.0, rel=1e-12
    )
    total = sum(res.energy_wh_delta["k"] for res in results)
    assert total == pytest.approx(2000.0 * 6 * DT_H, rel=1e-12)


def test_back_dating_boundary_dur_lo_two_grid_steps_commits_on_first_tick() -> None:
    """DET-09 back-dating boundary: dur.lo == 2 grid steps commits on the first tick.

    The attribution tick is already two grid steps after the pre-edge sample, so
    elapsed == dur.lo (>=) holds on that very first tick. The committed delta
    carries the two back-dated intervals exactly once; the total equals 0.8.0's.
    """
    model = DeviceModel.from_artefact(
        "k",
        switched_artefact("k", dur=(60.0, 300.0, 600.0)),
    )
    r = grid_trace(40, noise_w=0.0)
    n_on = 6
    add_run(r, 5, n_on, 2000.0)
    det = _detector(model)
    results = _drive(det, r)
    first_tick = 7  # pre-edge sample 5 -> edge attributed at sample 7
    assert first_tick * GRID_S - 5 * GRID_S == 60.0  # == dur.lo, not one less
    assert results[first_tick].energy_wh_delta["k"] == pytest.approx(
        2000.0 * DT_H * 2.0, rel=1e-12
    )
    # one interval per following high tick, no double count and no gap
    assert results[first_tick + 1].energy_wh_delta["k"] == pytest.approx(
        2000.0 * DT_H, rel=1e-12
    )
    assert results[first_tick + 2].energy_wh_delta["k"] == pytest.approx(
        2000.0 * DT_H, rel=1e-12
    )
    total = sum(res.energy_wh_delta["k"] for res in results)
    assert total == pytest.approx(2000.0 * n_on * DT_H, rel=1e-12)
    episodes = det.drain_episodes()["k"]
    assert len(episodes) == 1
    assert episodes[0].energy_wh == pytest.approx(2000.0 * n_on * DT_H, rel=1e-12)


# -- behaviour 3: verified fall before dur.lo commits the bucket first --------


def test_verified_fall_before_dur_lo_commits_bucket_before_episode_energy() -> None:
    """D-21: a verified matching fall commits the held bucket before episode energy."""
    states = [
        switched_state(
            "long",
            rise=(1950.0, 2000.0, 2050.0),
            fall=(-2050.0, -2000.0, -1950.0),
            dur=(2399.0, 5000.0, 9516.0),
            plateau=(1950.0, 2000.0, 2050.0),
        ),
        switched_state(
            "short",
            rise=(1950.0, 2050.0, 2150.0),
            fall=(-2150.0, -2050.0, -1950.0),
            dur=(60.0, 120.0, 300.0),
            plateau=(1950.0, 2050.0, 2150.0),
        ),
    ]
    model = _two_state_model("dev", states)
    n_on = 6  # 180 s: below the reference state's dur.lo 2399, covered by "short"
    r = grid_trace(40, noise_w=0.0)
    add_run(r, 5, n_on, 2000.0)
    det = _detector(model)
    results = _drive(det, r)

    # nothing is committed before the verified fall: with the reference state
    # "long" the held bucket is not released at "short"'s dur.lo 60 s
    assert all(
        res.energy_wh_delta["dev"] == 0.0
        for res in results
        if res.on and "dev" in res.on
    )
    episodes = det.drain_episodes()["dev"]
    assert len(episodes) == 1
    expected = 2000.0 * n_on * DT_H  # 0.8.0's episode energy
    assert episodes[0].energy_wh == pytest.approx(expected, rel=1e-12)
    assert det.energy_wh["dev"] == pytest.approx(expected, rel=1e-12)
    # the full bucket lands in the verified fall step's delta
    fall_step = next(
        i for i, res in enumerate(results) if res.energy_wh_delta["dev"] > 0.0
    )
    assert results[fall_step].energy_wh_delta["dev"] == pytest.approx(
        expected, rel=1e-12
    )
    assert "dev" not in results[fall_step].on


# -- behaviour 7: state switch holds until the verified fall (D-21) -----------


def test_state_switch_is_held_until_the_verified_fall() -> None:
    """D-21 across states: intended hold until the verified fall.

    A run attributed at the rise to state A (long dur.lo 2399 s) that verifies
    at the fall as state B (dur.lo 120 s) after about 200 s is held until that
    verified fall and then committed in full. This is intended under D-21: the
    commit rule is the reference state's dur.lo or a verified fall, whichever
    comes first.
    """
    states = [
        switched_state(
            "A-long",
            rise=(1950.0, 2000.0, 2050.0),
            fall=(-2050.0, -2000.0, -1950.0),
            dur=(2399.0, 5000.0, 9516.0),
            plateau=(1950.0, 2000.0, 2050.0),
        ),
        switched_state(
            "B-short",
            rise=(1950.0, 2050.0, 2150.0),
            fall=(-2150.0, -2050.0, -1950.0),
            dur=(120.0, 200.0, 600.0),
            plateau=(1950.0, 2050.0, 2150.0),
        ),
    ]
    model = _two_state_model("switch", states)
    n_on = 7  # 210 s: past B's dur.lo 120 s, far below A's dur.lo 2399 s
    r = grid_trace(40, noise_w=0.0)
    add_run(r, 5, n_on, 2000.0)
    det = _detector(model)
    results = _drive(det, r)

    # held through B's dur.lo (120 s): no delta while the run is ON
    assert all(
        res.energy_wh_delta["switch"] == 0.0 for res in results if "switch" in res.on
    )
    episodes = det.drain_episodes()["switch"]
    assert len(episodes) == 1
    expected = 2000.0 * n_on * DT_H
    assert episodes[0].energy_wh == pytest.approx(expected, rel=1e-12)
    assert det.energy_wh["switch"] == pytest.approx(expected, rel=1e-12)


# -- behaviour 4: every other exit drops the bucket ---------------------------


def test_gap_unknown_entry_drops_the_pending_bucket() -> None:
    """A NaN gap into unknown clears the run and drops the held energy."""
    model = DeviceModel.from_artefact(
        "k", switched_artefact("k", dur=(3000.0, 4000.0, 5000.0))
    )
    r = grid_trace(40, noise_w=0.0)
    add_run(r, 5, 20, 2000.0)
    r[13 : 13 + GAP_HOLD_STEPS + 1] = np.nan  # 3 NaNs: enters unknown at the third
    det = _detector(model)
    # stop while the plateau still holds (before the fall ends the unknown state)
    results = _drive(det, r[:20])
    assert "k" in det.unknown
    assert det.energy_wh["k"] == 0.0
    assert all(res.energy_wh_delta["k"] == 0.0 for res in results)


def test_forced_low_residual_off_drops_the_pending_bucket() -> None:
    """D-29b forced low-residual OFF (no fall edge) drops the held energy."""
    model = DeviceModel.from_artefact(
        "k", switched_artefact("k", dur=(3000.0, 4000.0, 5000.0))
    )
    det = _detector(model)
    t = 0
    for t in range(5):
        det.step(float(t) * GRID_S, BASE)
    for _ in range(5):
        t += 1
        det.step(float(t) * GRID_S, BASE + 2000.0)
    # decline in -100 W drops with a hold between them (below the 120 W edge
    # threshold, never two consecutive drops: no fall edge is formed)
    v = BASE + 2000.0
    while v - 100.0 >= 950.0:  # stop at 950 W, below 0.5 * on_w (1000 W)
        v -= 100.0
        t += 1
        res = det.step(float(t) * GRID_S, v)  # drop -100
        t += 1
        res = det.step(float(t) * GRID_S, v)  # hold
    # four consecutive finite low samples trigger the forced OFF
    for _ in range(4):
        t += 1
        res = det.step(float(t) * GRID_S, v)
    assert res.forced_off == 1
    assert "k" not in res.on
    assert "k" not in res.unknown
    assert det.energy_wh["k"] == 0.0


def test_unverified_close_drops_the_pending_bucket() -> None:
    """A matched fall that fails verification (dur below dur.lo) adds nothing."""
    model = DeviceModel.from_artefact(
        "k", switched_artefact("k", dur=(900.0, 1200.0, 1500.0))
    )
    r = grid_trace(40, noise_w=0.0)
    add_run(r, 5, 4, 2000.0)  # 120 s < dur.lo 900 s
    det = _detector(model)
    results = _drive(det, r)
    assert results[-1].unverified_episodes["k"] == 1
    assert det.energy_wh["k"] == 0.0
    assert all(res.energy_wh_delta["k"] == 0.0 for res in results)


def test_stuck_guard_drops_the_pending_bucket_before_dur_lo() -> None:
    """The stuck-ON duration guard enters unknown and drops the held energy."""
    # dur.lo 30000 s is above the MAX_PAIR_S cap on max_on_s (21600 s), so the
    # stuck guard fires while the bucket is still held.
    model = DeviceModel.from_artefact(
        "k", switched_artefact("k", dur=(30000.0, 40000.0, 1e9))
    )
    r = np.full(760, BASE)
    add_run(r, 4, 750, 2000.0)
    det = _detector(model)
    # stop while the plateau holds (before the trailing fall ends unknown)
    results = _drive(det, r[:750])
    assert "k" in det.unknown
    assert det.energy_wh["k"] == 0.0
    assert any(res.forced_off >= 1 for res in results)


# -- behaviour 5: restore mid-run resumes crediting, never decreases ----------


def test_restore_mid_run_resumes_crediting_without_a_persisted_bucket() -> None:
    """D-13: a restored ON device credits directly from the restore; total only rises."""
    model = DeviceModel.from_artefact(
        "k", switched_artefact("k", dur=(3000.0, 4000.0, 5000.0))
    )
    r = grid_trace(60, noise_w=0.0)
    add_run(r, 5, 40, 2000.0)

    det1 = _detector(model)
    steps_before_restore = 10
    for i in range(steps_before_restore):
        det1.step(float(i) * GRID_S, float(r[i]))
    assert "k" in det1._runtimes
    assert det1._runtimes["k"].on
    assert det1.energy_wh["k"] == 0.0  # still held, no commit at dur.lo
    state = json.loads(json.dumps(det1.state()))
    assert "pending" not in json.dumps(state)  # the bucket is not persisted
    assert "pending_wh" not in json.dumps(state)

    det2 = _detector(model)
    det2.restore(state, float(steps_before_restore) * GRID_S)
    assert "k" in det2._runtimes
    assert det2._runtimes["k"].on
    energies = [det2.energy_wh["k"]]
    for i in range(steps_before_restore, 18):
        res = det2.step(float(i) * GRID_S, float(r[i]))
        energies.append(res.energy_wh_delta["k"] + det2.energy_wh["k"])
    # resumes crediting from the restore (direct, no held bucket)
    assert det2.energy_wh["k"] > 0.0
    # never decreases at any step
    assert all(b >= a for a, b in zip(energies, energies[1:]))
    # the unverified close after a restore keeps the committed energy
    after_restore = det2.energy_wh["k"]
    for i in range(18, 20):
        det2.step(float(i) * GRID_S, BASE)
    assert det2.energy_wh["k"] >= after_restore
