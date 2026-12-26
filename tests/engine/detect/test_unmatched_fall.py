"""DET-10 / D-18: an unmatched switch-off turns the ON device off at once.

A fall that matches no box, but matches exactly one ON switched device's
``on_w`` within the pairing tolerance (and no other candidate explains it),
closes that device as unverified on the fall step: 0 W from then on, no base
load collected, no energy (the DET-09 pending bucket is dropped by the same
unverified branch).  Two ON devices within tolerance stay refused and counted;
with no ON device the unattributed counter is the only change.
"""

from __future__ import annotations

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.online import (
    DeviceModel,
    OnlineDetector,
)
from tests.fixtures.detect_traces import switched_artefact

GRID_S = 30
THRESHOLD = 120.0
BASE = 430.0


def _detector(*models: DeviceModel, grid_s: int = GRID_S) -> OnlineDetector:
    return OnlineDetector(
        list(models), grid_s=grid_s, threshold_w=THRESHOLD, suppress_alignment=True
    )


def _drive(det: OnlineDetector, r: np.ndarray, grid_s: int = GRID_S):
    return [det.step(float(i) * grid_s, float(r[i])) for i in range(len(r))]


def _oven_probe_artefact() -> dict:
    """A state with a long minimum duration (D-18, synthetic).

    Rise 1820-2256 W, fall box -1878..-1466 W, dur 2399-9516 s, no phase
    share: a -1991 W fall misses the learned fall box (its magnitude is above
    1878) but matches the run's ``on_w`` 1991 W within the pairing tolerance.
    """
    return switched_artefact(
        "oven",
        rise=(1820.0, 2038.0, 2256.0),
        fall=(-1878.0, -1672.0, -1466.0),
        dur=(2399.0, 5000.0, 9516.0),
        plateau=(1820.0, 2038.0, 2256.0),
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )


# -- D-18: the one test that settles whether the Oven collected energy ------


def test_oven_probe_goes_off_on_the_unmatched_fall_with_no_base_load_or_energy() -> None:
    """D-18 probe: the Oven turns off on its unmatched -1991 W fall.

    Oven-like state, base load 430 W, a +1991 W run of 4 samples at 30 s
    (samples 6..9), then -1991 W.  The fall misses the fall box but matches
    ``on_w`` within tolerance, so the device is off on the fall step, reports
    0 W from then on and collects no base load and no energy: the 4-sample
    (120 s) run is held below ``dur.lo`` 2399 s by DET-09 and dropped by the
    unverified close.
    """
    model = DeviceModel.from_artefact("oven", _oven_probe_artefact())
    r = np.full(30, BASE)
    r[6:10] = BASE + 1991.0  # pre-edge sample 5, four samples on, fall at 10
    det = _detector(model)
    results = _drive(det, r)

    fall_step = 11  # the -1991 W edge is confirmed two samples after pre-edge 9
    assert "oven" in results[7].on  # rise attributed (pre-edge 5 + 2)
    assert results[7].device_w["oven"] == 1991.0
    assert "oven" in results[fall_step - 1].on  # still ON before the edge lands

    for res in results[fall_step:]:
        assert "oven" not in res.on
        assert "oven" not in res.unknown
        assert res.device_w["oven"] == 0.0  # no base load collected
        assert res.energy_wh_delta["oven"] == 0.0
    assert det.energy_wh["oven"] == 0.0
    assert results[-1].unverified_episodes["oven"] == 1
    assert det.drain_episodes().get("oven", []) == []


def test_a_second_load_after_the_unmatched_fall_is_not_credited_to_the_device() -> None:
    """A load starting two samples after the unmatched fall is not the Oven's."""
    model = DeviceModel.from_artefact("oven", _oven_probe_artefact())
    r = np.full(40, BASE)
    r[6:10] = BASE + 1991.0  # oven run: samples 6..9, fall at sample 10
    r[12:20] = BASE + 700.0  # a second load starts two samples after the fall
    det = _detector(model)
    results = _drive(det, r)

    fall_step = 11
    for res in results[fall_step:]:
        assert "oven" not in res.on
        assert res.device_w["oven"] == 0.0
        assert res.energy_wh_delta["oven"] == 0.0
    assert det.energy_wh["oven"] == 0.0
    assert results[-1].unverified_episodes["oven"] == 1


# -- DET-10 edges ------------------------------------------------------------


def _w2000_artefact() -> dict:
    # dur.lo 2400 s: the 4-sample run is far below it, so the DET-09 pending
    # bucket is still held when the unverified close drops it.
    return switched_artefact(
        "dev",
        rise=(1900.0, 2000.0, 2100.0),
        fall=(-2100.0, -2000.0, -1900.0),
        dur=(2400.0, 3000.0, 3600.0),
        plateau=(1900.0, 2000.0, 2100.0),
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )


def test_exactly_at_tolerance_closes_and_just_above_stays_unattributed() -> None:
    """DET-10 edge: |fall_abs - on_w| == tolerance closes; 0.5 W above stays."""
    model = DeviceModel.from_artefact("dev", _w2000_artefact())
    # tolerance = max(PAIR_TOL * on_w, PAIR_ABS_W) = max(0.25 * 2000, 150) = 500 W
    assert 2000.0 * 0.25 == 500.0
    fall_step = 11

    r = np.full(30, 1000.0)
    r[6:10] = 3000.0  # +2000 W rise, on_w 2000 (pre-edge sample 5)
    r[10:] = 500.0  # -2500 W fall: |2500 - 2000| == 500, outside fall box 2100
    det = _detector(model)
    results = _drive(det, r)
    assert "dev" in results[7].on
    assert "dev" not in results[fall_step].on
    assert results[fall_step].device_w["dev"] == 0.0
    assert results[-1].unverified_episodes["dev"] == 1
    assert results[-1].unattributed_total == 0
    assert det.energy_wh["dev"] == 0.0

    # 0.5 W past the tolerance: the fall stays unattributed and the device ON
    r2 = np.full(30, 1000.0)
    r2[6:10] = 3000.0
    r2[10:] = 499.5  # -2500.5 W fall
    det2 = _detector(model)
    results2 = _drive(det2, r2)
    assert "dev" in results2[fall_step].on
    assert results2[fall_step].unattributed_total == 1
    assert results2[-1].unverified_episodes["dev"] == 0


def _two_1000_models() -> tuple[DeviceModel, DeviceModel]:
    """Two ON devices with on_w about 1000 W and tight fall boxes (a, b)."""
    # b's box is wide enough for the first rise (+960 W) and a's narrow box
    # does not contain it; once b is ON, a's +1000 W rise is unambiguous.
    a = DeviceModel.from_artefact(
        "a",
        switched_artefact(
            "a",
            rise=(990.0, 1000.0, 1010.0),
            fall=(-1030.0, -1000.0, -970.0),
            dur=(60.0, 120.0, 3000.0),
            plateau=(990.0, 1000.0, 1010.0),
            grid_s=GRID_S,
            threshold_w=THRESHOLD,
        ),
    )
    b = DeviceModel.from_artefact(
        "b",
        switched_artefact(
            "b",
            rise=(900.0, 1000.0, 1100.0),
            fall=(-1000.0, -960.0, -920.0),
            dur=(60.0, 120.0, 3000.0),
            plateau=(900.0, 1000.0, 1100.0),
            grid_s=GRID_S,
            threshold_w=THRESHOLD,
        ),
    )
    return a, b


def test_two_on_devices_within_tolerance_stay_refused_and_counted() -> None:
    """DET-10 safety (T-26-20): two ON devices within tolerance stay refused.

    Both devices have on_w 1000 W and a tight fall box (-1030..-970 W); the
    -1050 W fall misses both boxes but is within tolerance of both on_w, so
    neither closes and the fall is counted as unattributed.
    """
    # b's box is wide enough for the first rise (+960 W) and a's narrow box
    # does not contain it; once b is ON, a's +1000 W rise is unambiguous.
    a, b = _two_1000_models()
    r = np.full(40, 1000.0)
    r[6:] += 960.0  # device b rises at sample 6 (pre-edge 5), on_w 960
    r[12:] += 1000.0  # device a rises at sample 12 (pre-edge 11), on_w 1000
    r[20:] -= 1050.0  # -1050 W fall: outside both fall boxes, within both tolerances
    det = _detector(a, b)
    results = _drive(det, r)

    fall_step = 21  # pre-edge sample 19 + 2
    assert "b" in results[7].on
    assert "a" in results[13].on
    assert "a" in results[fall_step].on
    assert "b" in results[fall_step].on
    assert results[fall_step].unattributed_total == 1
    assert results[-1].unverified_episodes["a"] == 0
    assert results[-1].unverified_episodes["b"] == 0
    assert results[-1].unattributed_edges.get("a", 0) == 0
    assert results[-1].unattributed_edges.get("b", 0) == 0
    assert det.drain_closed() == []


def test_unmatched_fall_with_no_on_device_only_counts_unattributed() -> None:
    """DET-10 edge: with no ON device an unmatched fall only counts unattributed."""
    model = DeviceModel.from_artefact("dev", _w2000_artefact())
    r = np.full(30, 1000.0)
    r[10:] = 500.0  # -500 W fall, no device ON
    det = _detector(model)
    results = _drive(det, r)
    assert results[-1].unattributed_total == 1
    assert results[-1].unattributed_edges["dev"] == 0
    assert all("dev" not in res.on for res in results)
    assert det.energy_wh.get("dev", 0.0) == 0.0
    assert det.drain_closed() == []


def _close_case(small_key: str, big_key: str):
    """Both devices ON, then a fall within tolerance of the small one only."""
    small = DeviceModel.from_artefact(
        small_key,
        switched_artefact(
            small_key,
            rise=(550.0, 650.0, 750.0),
            fall=(-750.0, -650.0, -550.0),
            dur=(2400.0, 3000.0, 3600.0),
            plateau=(550.0, 650.0, 750.0),
            grid_s=GRID_S,
            threshold_w=THRESHOLD,
        ),
    )
    big = DeviceModel.from_artefact(
        big_key,
        switched_artefact(
            big_key,
            rise=(1900.0, 2000.0, 2100.0),
            fall=(-2100.0, -2000.0, -1900.0),
            dur=(2400.0, 3000.0, 3600.0),
            plateau=(1900.0, 2000.0, 2100.0),
            grid_s=GRID_S,
            threshold_w=THRESHOLD,
        ),
    )
    r = np.full(40, 1000.0)
    r[6:] += 650.0  # small rises at sample 6 (pre-edge 5)
    r[15:] += 2000.0  # big rises at sample 15 (pre-edge 14), small still ON
    r[25:] -= 526.5  # -526.5 W fall: within 650 W tolerance, not big's
    det = _detector(small, big)
    return det, _drive(det, r)


@pytest.mark.parametrize(
    ("small_key", "big_key"),
    [("a-small", "b-big"), ("b-small", "a-big")],
    ids=["small-first-in-key-order", "small-last-in-key-order"],
)
def test_one_device_within_tolerance_closes_regardless_of_key_order(
    small_key: str, big_key: str
) -> None:
    """DET-10 edge: with several ON devices, the one within tolerance closes."""
    det, results = _close_case(small_key, big_key)
    fall_step = 26  # pre-edge sample 24 + 2
    assert small_key in results[7].on
    assert big_key in results[16].on
    # the matched device closes unverified; the other stays ON
    assert small_key not in results[fall_step].on
    assert small_key in results[fall_step - 1].on
    assert results[fall_step].device_w[small_key] == 0.0
    assert big_key in results[fall_step].on
    assert results[-1].unverified_episodes[small_key] == 1
    assert results[-1].unverified_episodes[big_key] == 0
    assert results[-1].unattributed_total == 0
    assert det.energy_wh[small_key] == 0.0


def test_unverified_close_leaves_unattributed_counters_and_logs_closed_episode() -> None:
    """DET-10: the close changes no unattributed counter; unverified +1; log entry."""
    model = DeviceModel.from_artefact("dev", _w2000_artefact())
    r = np.full(30, 1000.0)
    r[6:10] = 3000.0
    r[10:] = 500.0  # -2500 W fall exactly at tolerance, outside fall box 2100
    det = _detector(model)
    results = _drive(det, r)

    last = results[-1]
    assert last.unattributed_total == 0
    assert last.unattributed_edges["dev"] == 0
    assert last.unverified_episodes["dev"] == 1
    assert det.energy_wh["dev"] == 0.0

    closed = det.drain_closed()
    assert len(closed) == 1
    ep = closed[0]
    assert ep.key == "dev"
    assert ep.verified is False
    assert ep.unattributed == 0
    assert ep.end_ts == 11 * GRID_S


# -- D-29 Z1: sum consecutive unmatched falls (owner pick z1-sum-falls) ------
# The owner chose z1-sum-falls with window = MERGE_SAMPLES + 1 (3 grid steps)
# on 2026-12-22.  Consecutive unmatched falls inside that window are summed
# while exactly one switched device is ON and nothing else explains them; the
# device closes unverified when the sum is within its pairing tolerance.
# Joint falls stay refused (Pitfall 10), and a rise edge, an explained fall,
# a NaN step or a fall outside the window resets the record; a change below
# the edge threshold is no edge and neither resets nor counts.


def _w650_artefact() -> dict:
    """A 650 W switched device with a tight fall box (tolerance 162.5 W)."""
    return switched_artefact(
        "dev",
        rise=(550.0, 650.0, 750.0),
        fall=(-750.0, -650.0, -550.0),
        dur=(2400.0, 3000.0, 3600.0),
        plateau=(550.0, 650.0, 750.0),
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )


def test_z1_sub_threshold_change_between_falls_neither_resets_nor_counts() -> None:
    """D-29 Z1: a change below the edge threshold neither resets nor counts.

    A -455 W unmatched fall, then a +10 W change (far below the 120 W edge
    threshold: no edge, so it neither resets the record nor enters the sum),
    then a -185 W unmatched fall two grid steps later: the two falls lie
    inside the 3-step window and sum to 640 W, within 10 W of ``on_w`` 650 W
    (tolerance 162.5 W), so the device closes unverified on the second fall.
    """
    model = DeviceModel.from_artefact("dev", _w650_artefact())
    r = np.full(24, BASE)
    r[6:10] = BASE + 650.0  # rise attributed at step 7, on_w 650 W
    r[10] = BASE + 650.0 - 455.0  # -455 W unmatched fall (edge idx 9)
    r[11] = r[10] + 10.0  # +10 W: below the edge threshold, no edge
    r[12:] = r[11] - 185.0  # -185 W unmatched fall (edge idx 11)
    det = _detector(model)
    pending_before_close = None
    results = []
    for i in range(len(r)):
        if i == 13:
            pending_before_close = det._runtimes["dev"].pending_wh
        results.append(det.step(float(i) * GRID_S, float(r[i])))

    assert "dev" in results[7].on
    assert "dev" in results[11].on
    assert results[11].unattributed_total == 1  # first fall counted, not closed
    assert "dev" in results[12].on
    assert "dev" not in results[13].on
    assert results[13].device_w["dev"] == 0.0
    assert "dev" not in results[13].unknown
    for res in results[13:]:
        assert "dev" not in res.on
        assert "dev" not in res.unknown
        assert res.device_w["dev"] == 0.0
        assert res.energy_wh_delta["dev"] == 0.0
    # dropped DET-09 pending bucket: 4 held intervals of 650 W at 30 s
    assert pending_before_close == pytest.approx(650.0 * 4 * (GRID_S / 3600.0))
    assert det._runtimes["dev"].pending_wh == 0.0
    assert det.energy_wh["dev"] == 0.0
    last = results[-1]
    assert last.unattributed_total == 1
    assert last.unverified_episodes["dev"] == 1
    closed = det.drain_closed()
    assert len(closed) == 1
    assert closed[0].verified is False
    assert closed[0].end_ts == 13 * GRID_S
    assert det.drain_episodes() == {}


def test_z1_falls_further_apart_than_the_window_are_not_summed() -> None:
    """D-29 Z1: unmatched falls more than the 3-step window apart are not summed."""
    model = DeviceModel.from_artefact("dev", _w650_artefact())
    r = np.full(30, BASE)
    r[6:10] = BASE + 650.0
    r[10:16] = BASE + 650.0 - 400.0  # -400 W fall at edge idx 9 (step 11)
    r[16:] = BASE + 650.0 - 400.0 - 250.0  # -250 W fall at edge idx 15 (step 17)
    det = _detector(model)
    results = _drive(det, r)

    # 400 + 250 == 650 W would close the device, but the gap is 6 steps > 3
    assert "dev" in results[-1].on
    assert results[-1].unattributed_total == 2
    assert results[-1].unverified_episodes["dev"] == 0
    assert det.drain_closed() == []
    assert det.energy_wh["dev"] == 0.0


def test_z1_rise_edge_between_falls_resets_the_record() -> None:
    """D-29 Z1: a rise edge (another load) resets the unmatched-fall record."""
    model = DeviceModel.from_artefact("dev", _w650_artefact())
    r = np.full(24, BASE)
    r[6:10] = BASE + 650.0
    r[10] = BASE + 650.0 - 455.0  # -455 W unmatched fall (edge idx 9)
    r[11] = r[10] + 300.0  # another load rises +300 W (rise edge idx 10)
    r[12:] = r[11] - 195.0  # -195 W fall: 455 + 195 == 650 would close
    det = _detector(model)
    results = _drive(det, r)

    assert "dev" in results[-1].on
    assert results[-1].unverified_episodes["dev"] == 0
    assert results[-1].unattributed_total == 3  # fall, rise, fall
    assert det.drain_closed() == []


def test_z1_nan_step_resets_the_record() -> None:
    """D-29 Z1: a NaN step resets the unmatched-fall record."""
    model = DeviceModel.from_artefact("dev", _w650_artefact())
    r = np.full(24, BASE)
    r[6:10] = BASE + 650.0
    r[10] = BASE + 650.0 - 455.0  # -455 W unmatched fall (edge idx 9, flushed at NaN)
    r[11] = np.nan  # NaN step: resets the record
    r[12] = BASE + 650.0 - 455.0
    r[13:] = BASE + 650.0 - 455.0 - 195.0  # -195 W fall 3 steps after edge idx 9
    det = _detector(model)
    results = _drive(det, r)

    # 455 + 195 == 650 W and the edge indices are 3 steps apart (inside the
    # window), but the NaN step cleared the record, so the fall stays unmatched
    assert "dev" in results[-1].on
    assert results[-1].unverified_episodes["dev"] == 0
    assert results[-1].unattributed_total == 2
    assert det.drain_closed() == []


def test_z1_two_on_devices_within_tolerance_of_the_summed_fall_stay_refused() -> None:
    """D-29 Z1 safety (T-26-20): two ON devices within tolerance of the sum stay refused.

    Both devices are ON; the -400 W and -650 W falls are individually outside
    every box and every tolerance (a: 1000 W, tol 250; b: 960 W, tol 240) but
    sum to 1050 W, within tolerance of BOTH on_w values.  Because two switched
    devices are ON, Z1 does not sum or close either; both falls are counted
    unattributed and both devices stay ON.
    """
    a, b = _two_1000_models()
    r = np.full(40, 1000.0)
    r[6:] += 960.0  # b rises at sample 6 (pre-edge 5), on_w 960, tol 240
    r[12:] += 1000.0  # a rises at sample 12 (pre-edge 11), on_w 1000, tol 250
    r[20:] -= 400.0  # -400 W unmatched fall (step 21)
    r[22:] -= 650.0  # -650 W fall two steps later (step 23)
    det = _detector(a, b)
    results = _drive(det, r)

    assert "b" in results[7].on
    assert "a" in results[13].on
    assert "a" in results[-1].on
    assert "b" in results[-1].on
    assert results[-1].unattributed_total == 2
    assert results[-1].unverified_episodes["a"] == 0
    assert results[-1].unverified_episodes["b"] == 0
    assert results[-1].unattributed_edges.get("a", 0) == 0
    assert results[-1].unattributed_edges.get("b", 0) == 0
    assert det.drain_closed() == []


def test_z1_sequential_unrelated_offs_within_tolerance_close_the_device() -> None:
    """D-29 Z1 cost (accepted with window = MERGE_SAMPLES + 1): an unrelated off plus a partial fall.

    An unmodelled +480 W load switches off (-480 W, outside the 162.5 W
    tolerance of on_w 650 W), then the ON device's partial fall (-150 W)
    follows two steps later with nothing between them: 480 + 150 = 630 W lies
    within tolerance, so Z1 closes the device unverified on the second fall.
    This is the coincidence cost the owner accepted with the window.
    """
    model = DeviceModel.from_artefact("dev", _w650_artefact())
    r = np.full(24, BASE)
    r[6:10] = BASE + 650.0  # rise attributed at step 7
    r[10:12] = BASE + 650.0 + 480.0  # unmodelled +480 W load ON (rise edge)
    r[12:14] = BASE + 650.0  # unmodelled load off: -480 W unmatched fall
    r[14:] = BASE + 650.0 - 150.0  # the device's partial fall: -150 W
    det = _detector(model)
    pending_before_close = None
    results = []
    for i in range(len(r)):
        if i == 15:
            pending_before_close = det._runtimes["dev"].pending_wh
        results.append(det.step(float(i) * GRID_S, float(r[i])))

    assert "dev" in results[12].on
    assert "dev" in results[13].on
    assert results[13].unattributed_total == 2  # the +480 rise and the -480 fall
    # Z1 sums the unrelated -480 W off and the device's -150 W partial fall
    for res in results[15:]:
        assert "dev" not in res.on
        assert "dev" not in res.unknown
        assert res.device_w["dev"] == 0.0
        assert res.energy_wh_delta["dev"] == 0.0
    # dropped DET-09 pending bucket: 9 held intervals of 650 W at 30 s = 48.75 Wh
    expected_dropped = 650.0 * 9 * (GRID_S / 3600.0)
    assert expected_dropped == 48.75
    assert pending_before_close == pytest.approx(expected_dropped, rel=1e-12)
    assert det._runtimes["dev"].pending_wh == 0.0
    assert det.energy_wh["dev"] == 0.0
    last = results[-1]
    assert last.unattributed_total == 2
    assert last.unverified_episodes["dev"] == 1
    closed = det.drain_closed()
    assert len(closed) == 1
    assert closed[0].verified is False
    assert closed[0].end_ts == 15 * GRID_S


def test_z1_sequential_unrelated_offs_outside_tolerance_never_close_the_device() -> None:
    """D-29 Z1: the same sequential pattern with a sum outside tolerance stays ON.

    The unmodelled -480 W off and the device's -400 W partial fall sum to
    880 W, 230 W away from on_w 650 W (outside the 162.5 W tolerance): the
    device never closes and both falls are counted unattributed.
    """
    model = DeviceModel.from_artefact("dev", _w650_artefact())
    r = np.full(24, BASE)
    r[6:10] = BASE + 650.0
    r[10:12] = BASE + 650.0 + 480.0  # unmodelled +480 W load
    r[12:14] = BASE + 650.0  # unmodelled load off: -480 W unmatched fall
    r[14:] = BASE + 650.0 - 400.0  # the device's partial fall: -400 W
    det = _detector(model)
    results = _drive(det, r)

    assert "dev" in results[-1].on
    assert results[-1].unverified_episodes["dev"] == 0
    assert results[-1].unattributed_total == 3  # +480 rise, -480 fall, -400 fall
    assert det.drain_closed() == []
    assert det.energy_wh["dev"] == 0.0
