"""DET-14: an unclear switch-on is held and decided at its switch-off (26.1).

A switch-on that fits two confirmed switched devices is not dropped any more
(D-01). Nothing is attributed while the run lasts (D-17); at the switch-off the
one device whose widened box the run still passes gets it, if it also passes
its real box (D-03, D-04). Otherwise it stays refused and counted (D-13).

The synthetic case of GitHub #7: a base load of 250 W, a 30 s grid and a step
of 898 W. Device A runs 570 s, device B 120 s. In case (a) both rise boxes hold
the step, in case (b) only A's does and B is a near miss.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.online import (
    DeviceModel,
    OnlineDetector,
    compile_model,
)
from custom_components.powerguesser.engine.detect.replay import replay_online
from custom_components.powerguesser.engine.detect.stream import Edge, StreamEdges
from tests.fixtures.detect_traces import add_run, switched_artefact, switched_state
from tests.fixtures.programs import low_step_program_stages, program_artefact

GRID_S = 30
THRESHOLD = 120.0
BASE = 250.0
STEP_W = 898.0
# 19 samples of 30 s at 898 W, the 570 s run of GitHub #7.
WH_570 = STEP_W * 19 * GRID_S / 3600.0

A_RISE = {"a": (820.0, 870.0, 920.0), "b": (830.0, 856.0, 900.0)}
B_RISE = {"a": (880.0, 1050.0, 1220.0), "b": (901.0, 1050.0, 1201.0)}
A_DUR = (540.0, 570.0, 600.0)
B_DUR = (114.0, 120.0, 126.0)
# A duration whose widened box still holds 570 s although the real one may not.
CLOSE_DUR = (450.0, 480.0, 510.0)
ON_L1 = (0.9, 1.0)

# Per case: (overlap_refused, refused edges of A, refused edges of B). Case (b)
# is a refusal as today: only the containing device is counted (D-13).
REFUSED = {"a": (1, 1, 1), "b": (0, 1, 0)}


def _model(
    key: str,
    rise: tuple[float, float, float],
    dur: tuple[float, float, float],
    *,
    fall: tuple[float, float, float] | None = None,
    phase: dict[str, tuple[float, float]] | None = None,
) -> DeviceModel:
    lo, p50, hi = rise
    return DeviceModel.from_artefact(
        key,
        switched_artefact(
            key,
            rise=rise,
            fall=(-hi, -p50, -lo) if fall is None else fall,
            dur=dur,
            plateau=rise,
            phase_share=phase,
        ),
    )


def _a(case: str = "a", *, dur=A_DUR, **kwargs) -> DeviceModel:
    return _model("a", A_RISE[case], dur, **kwargs)


def _b(case: str = "a", *, dur=B_DUR, **kwargs) -> DeviceModel:
    return _model("b", B_RISE[case], dur, **kwargs)


def _det(*models, threshold: float = THRESHOLD, unknown=()) -> OnlineDetector:
    return OnlineDetector(
        list(models), grid_s=GRID_S, threshold_w=threshold, unknown=unknown
    )


def _trace(
    *runs: tuple[int, int, float], n: int = 45, base: float = BASE
) -> np.ndarray:
    """A noise-free trace; a run is (pre-edge sample, samples on, watts)."""
    r = np.full(n, base)
    for start_i, samples, watts in runs or ((10, 19, STEP_W),):
        add_run(r, start_i, samples, watts)
    return r


def _phases(r: np.ndarray, shares, base: float = BASE) -> np.ndarray:
    """Three phase readings of 100 W each plus the load split in ``shares``."""
    return 100.0 + np.outer(r - base, shares)


def _drive(det: OnlineDetector, r: np.ndarray, phases: np.ndarray | None = None):
    return [
        det.step(
            float(i) * GRID_S,
            float(r[i]),
            None if phases is None else tuple(float(v) for v in phases[i]),
        )
        for i in range(len(r))
    ]


def _settled(results) -> list:
    return [(i, run) for i, res in enumerate(results) for run in res.settled]


def _assert_only_rises(results) -> None:
    """D-18: no step ever takes energy away."""
    for res in results:
        assert all(wh >= 0.0 for wh in res.energy_wh_delta.values())


def _assert_settled_to(det, results, key: str, wh: float) -> int:
    """One settlement of ``key``, its energy in that one step, nothing before."""
    _assert_only_rises(results)
    found = _settled(results)
    assert [run.key for _i, run in found] == [key]
    index, run = found[0]
    assert run.energy_wh == pytest.approx(wh, rel=1e-9)
    for i, res in enumerate(results):
        assert key not in res.on
        assert res.device_w[key] == 0.0
        assert res.energy_wh_delta[key] == (run.energy_wh if i == index else 0.0)
    assert det.energy_wh[key] == pytest.approx(wh, rel=1e-9)
    assert all(v == 0.0 for k, v in det.energy_wh.items() if k != key)
    last = results[-1]
    assert last.overlap_refused == 0
    assert last.unattributed_total == 0
    assert all(count == 0 for count in last.unattributed_edges.values())
    return index


def _assert_refused(det, results, case: str) -> None:
    """Refused at the switch-off, counted once, no energy (D-13)."""
    _assert_only_rises(results)
    overlap, count_a, count_b = REFUSED[case]
    assert _settled(results) == []
    assert all(not res.on for res in results)
    assert all(v == 0.0 for v in det.energy_wh.values())
    assert results[30].overlap_refused == 0
    assert results[30].unattributed_total == 0
    last = results[-1]
    assert last.overlap_refused == overlap
    assert last.unattributed_edges["a"] == count_a
    assert last.unattributed_edges["b"] == count_b
    # the refused switch-on and the switch-off no device claims, as today
    assert last.unattributed_total == 2


# -- settling ----------------------------------------------------------------


@pytest.mark.parametrize("case", ["a", "b"])
def test_the_long_run_goes_to_the_one_device_left(case: str) -> None:
    """GitHub #7: 570 s at 898 W is A, with the whole energy at the end (D-17)."""
    det = _det(_a(case), _b(case))

    results = _drive(det, _trace())

    index = _assert_settled_to(det, results, "a", WH_570)
    assert index == 31  # the step that reports the switch-off
    assert results[index].settled[0].start_ts == 10 * GRID_S
    episodes = det.drain_episodes()["a"]
    assert [ep.energy_wh for ep in episodes] == [pytest.approx(WH_570)]
    assert det.drain_closed() == []  # D-15: no live drift evidence


@pytest.mark.parametrize("case", ["a", "b"])
def test_settled_energy_equals_what_a_lone_device_books(case: str) -> None:
    """D-17: switch-on and switch-off in one reading each."""
    held = _det(_a(case), _b(case))
    lone = _det(_a(case))
    r = _trace()

    _assert_only_rises(_drive(held, r))
    _drive(lone, r)

    assert held.energy_wh["a"] == pytest.approx(lone.energy_wh["a"], rel=1e-9)


def test_the_short_run_of_the_same_step_goes_to_the_other_device() -> None:
    """Case (a): a 120 s run with the same step is B's (A's box starts at 378 s)."""
    det = _det(_a(), _b())

    results = _drive(det, _trace((10, 4, STEP_W)))

    _assert_settled_to(det, results, "b", STEP_W * 4 * GRID_S / 3600.0)


def test_a_switch_on_edge_one_sample_late_still_books_the_whole_run() -> None:
    """The first reading of the run is stored too: step times duration."""
    r = _trace()
    r[12] -= 60.0  # keeps the pairing window of the switch-on edge open
    det = _det(_a(), _b())

    results = _drive(det, r)

    _assert_settled_to(det, results, "a", WH_570)


def test_a_switch_on_over_two_readings_books_the_half_way_reading_smaller() -> None:
    """The settled energy never exceeds what the devices already on leave over."""
    r = np.full(45, BASE)
    r[11] = 699.0
    r[12:30] = BASE + STEP_W
    edges = StreamEdges(THRESHOLD, True)
    rises = [e for v in r for e in edges.push(float(v)) if e.delta_w > 0]
    assert rises == [Edge(10, STEP_W, span=2)]
    held = _det(_a(), _b())
    lone = _det(_a())

    results = _drive(held, r)
    _drive(lone, r)

    _assert_settled_to(held, results, "a", (699.0 + 18 * STEP_W) * GRID_S / 3600.0)
    assert held.energy_wh["a"] == pytest.approx(140.525, rel=1e-9)
    assert lone.energy_wh["a"] == pytest.approx(WH_570, rel=1e-9)  # 142.1833 Wh


def test_a_device_off_just_before_the_run_takes_nothing_from_it() -> None:
    """The first readings use the device powers of the step of the hold.

    C switches off one reading before the switch-on and its switch-off is not
    known yet at that reading's own step: its 600 W would cost the run 2.9 Wh.
    """
    other = _model("c", (550.0, 600.0, 650.0), (30.0, 240.0, 3600.0))
    det = _det(_a(), _b(), other)
    unheld = _det(_a(), other)  # no second device, so A is never held
    r = _trace((1, 8, 600.0), (10, 19, STEP_W))

    results = _drive(det, r)
    _drive(unheld, r)

    _assert_only_rises(results)
    # at the first reading of the run C still counts as on
    assert "c" in results[11].on and "c" not in results[12].on
    assert det.energy_wh["c"] == unheld.energy_wh["c"]  # D-06
    assert [run.key for _i, run in _settled(results)] == ["a"]
    assert det.energy_wh["a"] == pytest.approx(STEP_W * 570.0 / 3600.0, rel=1e-9)


def test_a_device_already_on_keeps_its_power_and_limits_the_settled_energy() -> None:
    """D-06, D-17: C stays at 600 W; the run gets only what C leaves over."""
    other = _model("c", (550.0, 600.0, 650.0), (30.0, 1500.0, 3600.0))
    r = _trace((1, 50, 600.0), (10, 19, STEP_W), n=60)
    r[15:20] -= 300.0  # an unmetered load drops out for five readings
    det = _det(_a(), _b(), other)

    results = _drive(det, r)

    _assert_only_rises(results)
    assert all(res.device_w["c"] == 600.0 for res in results[3:52])
    assert [run.key for _i, run in _settled(results)] == ["a"]
    expected = (14 * STEP_W + 5 * (STEP_W - 50.0)) * GRID_S / 3600.0
    assert det.energy_wh["a"] == pytest.approx(expected, rel=1e-9)


def test_a_switch_off_flushed_by_a_missing_reading_still_settles() -> None:
    """The settlement is reported on a step without a reading too."""
    r = _trace()
    r[31] = np.nan
    det = _det(_a(), _b())

    results = _drive(det, r)

    assert _assert_settled_to(det, results, "a", WH_570) == 31


# -- refusing ----------------------------------------------------------------


@pytest.mark.parametrize("case", ["a", "b"])
def test_two_devices_with_close_durations_stay_refused(case: str) -> None:
    """D-04: B's widened duration still holds the run."""
    det = _det(_a(case), _b(case, dur=CLOSE_DUR))

    results = _drive(det, _trace())

    _assert_refused(det, results, case)
    assert results[31].overlap_refused == REFUSED[case][0]


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_run_that_fits_nobody_stays_refused(case: str) -> None:
    """D-03: 300 s is neither A's nor B's duration."""
    det = _det(_a(case), _b(case))

    results = _drive(det, _trace((10, 10, STEP_W)))

    _assert_only_rises(results)
    assert _settled(results) == []
    assert all(v == 0.0 for v in det.energy_wh.values())
    last = results[-1]
    assert (
        last.overlap_refused,
        last.unattributed_edges["a"],
        last.unattributed_edges["b"],
    ) == REFUSED[case]
    assert last.unattributed_total == 2


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_device_that_passes_only_its_widened_box_blocks(case: str) -> None:
    """D-04: B misses its own duration box by little, so nobody gets the run."""
    det = _det(_a(case), _b(case, dur=(650.0, 660.0, 700.0)))

    results = _drive(det, _trace())

    _assert_refused(det, results, case)


def test_a_small_fall_range_still_blocks_after_widening() -> None:
    """D-04: -90 W + 98 W must not turn the fall box into a positive one."""
    a = _model("a", (180.0, 200.0, 220.0), A_DUR)
    b = _model(
        "b", (150.0, 200.0, 260.0), (650.0, 660.0, 700.0), fall=(-260.0, -200.0, -90.0)
    )
    det = _det(a, b, threshold=196.0)

    results = _drive(det, _trace((10, 19, 200.0)))

    _assert_refused(det, results, "a")


def test_the_first_switch_off_of_about_the_held_size_decides() -> None:
    """D-10: a refusal at the first one; a later one adds nothing."""
    r = _trace((10, 10, STEP_W))
    r[:30] += STEP_W  # an unknown load of the same size, off after 570 s
    det = _det(_a(), _b())

    results = _drive(det, r)

    _assert_only_rises(results)
    assert _settled(results) == []
    assert all(v == 0.0 for v in det.energy_wh.values())
    assert results[-1].overlap_refused == 1
    assert results[-1].unattributed_total == 3


def test_a_run_without_a_stored_reading_is_refused() -> None:
    """Switch-on and switch-off out of one flush: nothing to book."""
    r = np.full(30, BASE)
    r[11] = BASE + STEP_W
    r[12] = r[11] - 1.25 * STEP_W  # the one fall that is not an alignment dip
    r[13] = np.nan
    edges = StreamEdges(THRESHOLD, True)
    out = [edges.push(float(v)) for v in r[:14]]
    assert [e.index for e in out[13]] == [10, 11]
    det = _det(_a(), _b(dur=(30.0, 60.0, 90.0)))

    results = _drive(det, r)

    _assert_only_rises(results)
    assert _settled(results) == []
    assert all(v == 0.0 for v in det.energy_wh.values())
    assert results[-1].overlap_refused == 1


# -- not held (D-02) ----------------------------------------------------------


def _pair(lo: float, p50: float, hi: float) -> tuple[DeviceModel, DeviceModel]:
    """Two small devices whose boxes sum to twice the given one."""
    box = (lo, p50, hi)
    return _model("p", box, A_DUR), _model("q", box, A_DUR)


def _program(entry_lo: float, entry_p50: float, entry_hi: float):
    artefact = program_artefact("prog", low_step_program_stages())
    artefact["session"]["stages"][0]["entry_w"] = {
        "lo": entry_lo,
        "p50": entry_p50,
        "hi": entry_hi,
    }
    return compile_model("prog", artefact)


def _assert_counted_at_the_switch_on(
    det, results, counted: set[str], overlap: int
) -> None:
    _assert_only_rises(results)
    for res in (results[12], results[-1]):
        assert res.overlap_refused == overlap
        assert {k for k, n in res.unattributed_edges.items() if n} == counted
        assert all(n <= 1 for n in res.unattributed_edges.values())
    assert results[12].unattributed_total == 1
    assert _settled(results) == []
    assert all(v == 0.0 for v in det.energy_wh.values())


@pytest.mark.parametrize(
    ("models", "counted", "overlap"),
    [
        pytest.param(
            [
                _model("a", (920.0, 1000.0, 1080.0), A_DUR),
                *_pair(440.0, 465.0, 490.0),
            ],
            {"p", "q"},
            0,
            id="combination-best-single-near-miss",
        ),
        pytest.param(
            [
                _model("a", (860.0, 878.0, 918.0), A_DUR),
                *_pair(440.0, 449.0, 458.0),
            ],
            {"a", "p", "q"},
            1,
            id="single-best-combination-runner-up",
        ),
        pytest.param(
            [_model("a", B_RISE["b"], A_DUR), _program(896.0, 946.0, 996.0)],
            {"prog"},
            0,
            id="program-best-single-near-miss",
        ),
        pytest.param(
            [
                _model("a", (860.0, 878.0, 918.0), A_DUR),
                _program(870.0, 930.0, 990.0),
            ],
            {"a", "prog"},
            1,
            id="single-best-program-runner-up",
        ),
    ],
)
def test_a_competing_combination_or_program_is_not_held(
    models: list, counted: set[str], overlap: int
) -> None:
    """D-02: refused and counted at the switch-on, as today."""
    det = _det(*models)
    r = _trace()

    results = _drive(det, r[:13])
    assert not det.holding  # nothing was held at the switch-on
    results += _later(det, r, 13)

    _assert_counted_at_the_switch_on(det, results, counted, overlap)


@pytest.mark.parametrize(
    "others",
    [
        pytest.param(
            [
                _model("p", (452.0, 465.0, 478.0), A_DUR),
                _model("q", (453.0, 465.0, 477.0), A_DUR),
            ],
            id="combination",
        ),
        pytest.param([_program(905.0, 930.0, 955.0)], id="program"),
    ],
)
def test_a_combination_or_program_that_misses_the_step_is_no_candidate(
    others: list,
) -> None:
    """D-01: the two single devices are held, nothing else ever is."""
    det = _det(_a(), _b(), *others)
    r = _trace()

    _drive(det, r[:13])
    assert det._held_run.keys == ("a", "b")

    det = _det(_a(), _b(), *others)
    results = _drive(det, r)

    _assert_settled_to(det, results, "a", WH_570)


# -- phase ranges (D-05, D-25 c) ---------------------------------------------


def test_without_phase_readings_the_case_settles() -> None:
    """D-05, D-22: an install without phase data."""
    det = _det(_a(phase={"l1": ON_L1}), _b(phase={"l2": ON_L1}))

    results = _drive(det, _trace())

    _assert_settled_to(det, results, "a", WH_570)


def test_a_device_on_another_phase_does_not_block() -> None:
    """B has A's boxes and durations, but its range is on another phase."""
    a = _a(phase={"l1": ON_L1})
    b = _model("b", A_RISE["a"], A_DUR, phase={"l2": ON_L1})
    det = _det(a, b)
    r = _trace()

    results = _drive(det, r, _phases(r, (1.0, 0.0, 0.0)))

    _assert_settled_to(det, results, "a", WH_570)


def test_a_device_without_a_phase_range_can_win() -> None:
    """D-05: A has no range; B's range fits but its duration does not."""
    det = _det(_a(), _b(phase={"l1": ON_L1}))
    r = _trace()

    results = _drive(det, r, _phases(r, (1.0, 0.0, 0.0)))

    _assert_settled_to(det, results, "a", WH_570)


@pytest.mark.parametrize(
    ("blocker_phase", "shares"),
    [
        pytest.param(None, (1.0, 0.0, 0.0), id="no-range"),
        pytest.param({"l2": ON_L1}, None, id="no-readings"),
    ],
)
def test_a_device_that_cannot_be_checked_for_phase_blocks(
    blocker_phase, shares
) -> None:
    """D-05: only the duration could rule B out, and it does not."""
    det = _det(_a(phase={"l1": ON_L1}), _b(dur=CLOSE_DUR, phase=blocker_phase))
    r = _trace()

    results = _drive(det, r, None if shares is None else _phases(r, shares))

    _assert_refused(det, results, "a")


@pytest.mark.parametrize(("share", "blocks"), [(0.7, True), (0.8, False)])
def test_a_phase_range_is_widened_by_015_for_the_block_test(
    share: float, blocks: bool
) -> None:
    """D-25 (c): 0.10 outside B's range still blocks, 0.20 outside does not."""
    b = _model("b", A_RISE["a"], A_DUR, phase={"l1": (0.5, 0.6)})
    det = _det(_a(), b)
    r = _trace()

    results = _drive(det, r, _phases(r, (share, 1.0 - share, 0.0)))

    if blocks:
        # B missed the step on phase: a refusal as today, A alone is counted
        _assert_refused(det, results, "b")
    else:
        _assert_settled_to(det, results, "a", WH_570)


# -- unknown devices and small loads -----------------------------------------


def test_a_device_already_unknown_can_be_held_and_win() -> None:
    """D-25 (b): it leaves the unknown state with the settlement."""
    det = _det(_a(), _b(), unknown={"a"})

    results = _drive(det, _trace(base=600.0))

    index = _assert_settled_to(det, results, "a", WH_570)
    assert all("a" in res.unknown for res in results[:index])
    assert "a" not in results[index].unknown


def test_a_90_w_step_settles_on_a_lower_threshold() -> None:
    """D-22: nothing assumes steps of 120 W or more."""
    a = _model("a", (80.0, 90.0, 100.0), A_DUR)
    b = _model("b", (60.0, 100.0, 140.0), B_DUR)
    det = _det(a, b, threshold=50.0)

    results = _drive(det, _trace((10, 19, 90.0)))

    _assert_settled_to(det, results, "a", 90.0 * 570.0 / 3600.0)


# -- every other way a held run ends (D-06 to D-12, D-25) ----------------------


def _switched_w(
    key: str, watts: float, dur=(30.0, 600.0, 3600.0), *, half: float = 50.0
) -> DeviceModel:
    return _model(key, (watts - half, watts, watts + half), dur)


def _counted(res) -> tuple[int, int, int]:
    """(overlap_refused, refused edges of A, refused edges of B) of a step."""
    return (
        res.overlap_refused,
        res.unattributed_edges["a"],
        res.unattributed_edges["b"],
    )


def _stored_counts(det) -> tuple[int, int, int]:
    """The same three counts between two steps."""
    state = det.state()
    return (
        state["overlap_refused_total"],
        state["devices"]["a"]["unattributed"],
        state["devices"]["b"]["unattributed"],
    )


def _assert_no_energy(det, results) -> None:
    _assert_only_rises(results)
    assert _settled(results) == []
    assert det.energy_wh.get("a", 0.0) == 0.0
    assert det.energy_wh.get("b", 0.0) == 0.0


def _assert_dropped_at(det, results, step: int, case: str) -> None:
    """The held run ends on ``step``, is counted once and adds no energy."""
    _assert_no_energy(det, results)
    assert _counted(results[step - 1]) == (0, 0, 0)
    assert _counted(results[step]) == REFUSED[case]
    assert _counted(results[-1]) == REFUSED[case]


# at a switch-on


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_switch_on_of_about_the_held_size_drops_it(case: str) -> None:
    """D-08: another device gets it; the held run is counted."""
    det = _det(_a(case), _b(case), _switched_w("c", 750.0))

    results = _drive(det, _trace((10, 19, STEP_W), (15, 5, 750.0)))

    _assert_dropped_at(det, results, 17, case)
    assert "c" in results[17].on  # the new load is attributed as today
    assert det.energy_wh["c"] > 0.0


@pytest.mark.parametrize("case", ["a", "b"])
def test_an_unexplained_switch_on_of_about_the_held_size_drops_it(case: str) -> None:
    """D-08: whoever gets it, also nobody."""
    det = _det(_a(case), _b(case))

    results = _drive(det, _trace((10, 19, STEP_W), (15, 5, 700.0)))

    _assert_dropped_at(det, results, 17, case)


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_held_device_detected_on_its_own_drops_it(case: str) -> None:
    """D-08: B switches on alone in its second state, a clearly other size."""
    lo, p50, hi = B_RISE[case]
    artefact = switched_artefact(
        "b", rise=B_RISE[case], fall=(-hi, -p50, -lo), dur=B_DUR, plateau=B_RISE[case]
    )
    artefact["states"].append(
        switched_state(
            "high",
            (1600.0, 1700.0, 1800.0),
            (-1800.0, -1700.0, -1600.0),
            B_DUR,
            (1600.0, 1700.0, 1800.0),
        )
    )
    det = _det(_a(case), DeviceModel.from_artefact("b", artefact))

    results = _drive(det, _trace((10, 19, STEP_W), (15, 5, 1700.0)))

    _assert_only_rises(results)
    assert _settled(results) == []
    assert det.energy_wh["a"] == 0.0
    assert _counted(results[16]) == (0, 0, 0)
    assert "b" in results[17].on
    assert _counted(results[17]) == REFUSED[case]
    assert _counted(results[-1]) == REFUSED[case]


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_second_unclear_switch_on_of_the_same_size_drops_both(case: str) -> None:
    """D-09: both count as refused and nothing is held afterwards."""
    det = _det(_a(case), _b(case))

    results = _drive(det, _trace((10, 19, STEP_W), (15, 5, STEP_W)))

    _assert_no_energy(det, results)
    overlap, count_a, count_b = REFUSED[case]
    assert _counted(results[16]) == (0, 0, 0)
    assert _counted(results[17]) == (2 * overlap, 2 * count_a, 2 * count_b)
    assert _counted(results[-1]) == (2 * overlap, 2 * count_a, 2 * count_b)


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_second_switch_on_that_would_be_held_drops_both(case: str) -> None:
    """D-09, D-25 (a): also one of another size."""
    det = _det(
        _a(case), _b(case), _switched_w("c", 3000.0), _switched_w("d", 3000.0)
    )

    results = _drive(det, _trace((10, 19, STEP_W), (15, 5, 3000.0)))

    _assert_no_energy(det, results)
    overlap, count_a, count_b = REFUSED[case]
    assert _counted(results[16]) == (0, 0, 0)
    last = results[-1]
    assert _counted(results[17]) == (overlap + 1, count_a, count_b)
    assert _counted(last) == (overlap + 1, count_a, count_b)
    assert (last.unattributed_edges["c"], last.unattributed_edges["d"]) == (1, 1)
    assert det.energy_wh["c"] == 0.0 and det.energy_wh["d"] == 0.0


# at a switch-off


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_switch_off_that_also_fits_a_device_already_on_drops_it(case: str) -> None:
    """D-06: C (750 W, on before the run) takes it, as today."""
    det = _det(_a(case), _b(case), _switched_w("c", 750.0))

    results = _drive(det, _trace((1, 43, 750.0), (10, 19, STEP_W), n=50))

    _assert_dropped_at(det, results, 31, case)
    assert "c" in results[30].on and "c" not in results[31].on
    assert results[31].unverified_episodes["c"] == 1


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_switch_off_that_closes_a_summed_ramp_drops_it(case: str) -> None:
    """D-06: with the 600 W before it, the switch-off adds up to C's 1500 W."""
    det = _det(_a(case), _b(case), _switched_w("c", 1500.0))
    r = _trace((1, 43, 1500.0), (10, 19, STEP_W), n=50)
    r[:28] += 600.0  # an unknown load that switches off during the run

    results = _drive(det, r)

    _assert_dropped_at(det, results, 31, case)
    assert "c" in results[30].on and "c" not in results[31].on


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_switch_off_that_also_fits_an_unknown_device_drops_it(case: str) -> None:
    """D-25 (e): U is unknown, not held, and its fall box holds the step."""
    u = _model(
        "u", (1900.0, 2000.0, 2100.0), B_DUR, fall=(-950.0, -900.0, -850.0)
    )
    det = _det(_a(case), _b(case), u, unknown={"u"})

    results = _drive(det, _trace(base=1100.0))

    _assert_dropped_at(det, results, 31, case)
    assert "u" in results[30].unknown
    assert "u" not in results[31].unknown  # its switch-off ends it, as today


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_switch_off_in_two_steps_drops_it(case: str) -> None:
    """D-08: 450 W and 448 W add up to the held size."""
    r = _trace((10, 15, STEP_W))
    r[26:28] += 448.0  # the second piece follows two readings later
    det = _det(_a(case), _b(case))

    results = _drive(det, r)

    _assert_dropped_at(det, results, 29, case)


@pytest.mark.parametrize("case", ["a", "b"])
def test_the_first_step_of_a_stepped_switch_off_stays_with_the_device_on(
    case: str,
) -> None:
    """D-06: C (1700 W) goes off in two 850 W steps while A or B is held.

    The first step is about the held size and settles the held run (D-10). It
    still is the first half of C's switch-off, so C closes on the second one as
    it does without the held pair.
    """
    c = _switched_w("c", 1700.0)
    # C on from sample 2, off in halves at samples 30 and 32; 898 W stays on
    r = _trace((1, 28, 850.0), (1, 30, 850.0), (10, 189, STEP_W), n=200)
    held = _det(_a(case), _b(case), c)
    alone = _det(c)

    with_held = _drive(held, r)
    without = _drive(alone, r)

    _assert_only_rises(with_held)
    assert [run.key for _i, run in _settled(with_held)] == ["a"]
    assert "c" not in without[-1].on
    for one, two in zip(with_held, without):
        assert one.device_w["c"] == two.device_w["c"]
        assert ("c" in one.on) == ("c" in two.on)
        assert one.energy_wh_delta["c"] == two.energy_wh_delta["c"]
        assert one.unverified_episodes["c"] == two.unverified_episodes["c"]


# without a switch-off edge


def test_a_held_device_that_becomes_unknown_drops_it() -> None:
    """D-08. Only a call reaches this: a gap drops the run before it can."""
    det = _det(_a(), _b())
    r = _trace()
    _drive(det, r[:20])
    assert _stored_counts(det) == (0, 0, 0)

    det._enter_unknown("b", "stuck")

    assert _stored_counts(det) == REFUSED["a"]
    later = [det.step(float(i) * GRID_S, float(r[i])) for i in range(20, len(r))]
    _assert_no_energy(det, later)
    assert _stored_counts(det) == REFUSED["a"]


def test_a_held_device_unknown_at_the_switch_on_stays_so_and_does_not_drop() -> None:
    """D-25 (b): only becoming unknown later drops the run."""
    det = _det(_a(), _b(), unknown={"a"})
    r = _trace(base=600.0)
    first = _drive(det, r[:20])
    assert all("a" in res.unknown for res in first)

    det._enter_unknown("a", "stuck")

    assert _stored_counts(det) == (0, 0, 0)
    later = [det.step(float(i) * GRID_S, float(r[i])) for i in range(20, len(r))]
    _assert_only_rises(first + later)
    assert [run.key for _i, run in _settled(later)] == ["a"]
    assert det.energy_wh["a"] == pytest.approx(WH_570, rel=1e-9)


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_load_gone_without_a_switch_off_drops_it(case: str) -> None:
    """D-08: four readings below half the held step, no edge to decide."""
    r = _trace((10, 4, STEP_W))
    r[11:15] = BASE + STEP_W
    for k in range(1, 9):  # steps of 110 W stay below the edge threshold
        r[13 + 2 * k : 15 + 2 * k] = BASE + STEP_W - 110.0 * k
    r[31:] = BASE + STEP_W - 880.0
    edges = StreamEdges(THRESHOLD, True)
    assert [e.index for v in r for e in edges.push(float(v))] == [10]
    det = _det(_a(case), _b(case))

    results = _drive(det, r)

    _assert_dropped_at(det, results, 30, case)


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_run_longer_than_every_held_duration_is_dropped(case: str) -> None:
    """D-11, D-25 (d): 600 s plus three readings of edge lateness."""
    det = _det(_a(case), _b(case))

    results = _drive(det, _trace((10, 25, STEP_W)))

    _assert_dropped_at(det, results, 34, case)


def test_the_longest_wait_is_capped_at_the_longest_pairable_run() -> None:
    """D-11: a duration box without end does not keep a run for ever."""
    det = _det(_a(), _b(dur=(114.0, 120.0, 1e9)))
    last = 10 + 21600 // GRID_S + 3  # MAX_PAIR_S plus the edge lag

    results = _drive(det, _trace((10, 760, STEP_W), n=last + 8))

    _assert_dropped_at(det, results, last + 1, "a")


@pytest.mark.parametrize("case", ["a", "b"])
def test_one_missing_reading_drops_it(case: str) -> None:
    """D-12."""
    r = _trace()
    r[20] = np.nan
    det = _det(_a(case), _b(case))

    results = _drive(det, r)

    _assert_dropped_at(det, results, 20, case)


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_changed_model_set_drops_it(case: str) -> None:
    """D-12."""
    det = _det(_a(case), _b(case))
    r = _trace()
    _drive(det, r[:20])
    assert _stored_counts(det) == (0, 0, 0)

    det.set_models([_a(case), _b(case), _switched_w("c", 3000.0)])

    assert _stored_counts(det) == REFUSED[case]
    later = [det.step(float(i) * GRID_S, float(r[i])) for i in range(20, len(r))]
    _assert_no_energy(det, later)
    assert _stored_counts(det) == REFUSED[case]


def test_dropping_a_held_device_from_the_models_drops_the_run() -> None:
    """D-12: the run is decided about the devices that were held."""
    det = _det(_a(), _b())
    r = _trace()
    _drive(det, r[:20])

    det.set_models([_a()])

    assert det.state()["overlap_refused_total"] == 1
    later = [det.step(float(i) * GRID_S, float(r[i])) for i in range(20, len(r))]
    _assert_only_rises(later)
    assert _settled(later) == []
    assert det.energy_wh["a"] == 0.0


@pytest.mark.parametrize("case", ["a", "b"])
def test_the_end_of_the_data_drops_it(case: str) -> None:
    det = _det(_a(case), _b(case))
    results = _drive(det, _trace()[:20])
    assert _stored_counts(det) == (0, 0, 0)

    det.flush()

    _assert_no_energy(det, results)
    assert _stored_counts(det) == REFUSED[case]
    det.flush()
    assert _stored_counts(det) == REFUSED[case]


# what leaves a held run alone


def test_a_clearly_different_load_leaves_the_held_run_alone() -> None:
    """D-07: a 3000 W load on and off, a 600 W load off; A still settles.

    The 600 W leaving takes the reading below what it was before the run plus
    half the step: that is not the held load being gone.
    """
    # 3000 W: more than A and B together, so no combination explains it
    r = _trace((10, 19, STEP_W), (13, 7, 3000.0))
    r[:16] += 600.0
    det = _det(_a(), _b())

    results = _drive(det, r)

    _assert_only_rises(results)
    assert [run.key for _i, run in _settled(results)] == ["a"]
    assert det.energy_wh["a"] == pytest.approx(WH_570, rel=1e-9)
    assert _counted(results[-1]) == (0, 0, 0)


@pytest.mark.parametrize("unknown_load", [True, False])
def test_a_switch_off_an_unknown_device_explains_is_no_part_of_the_run(
    unknown_load: bool,
) -> None:
    """D-08: 450 W is U's; without U, 450 W and 448 W end the held run."""
    base = BASE + 450.0 + 448.0
    r = _trace(base=base)
    r[25:] -= 450.0
    r[27:] -= 448.0
    models = [_a(), _b()]
    if unknown_load:
        models.append(_switched_w("u", 450.0, half=30.0))
    det = _det(*models, unknown={"u"} if unknown_load else ())

    results = _drive(det, r)

    _assert_only_rises(results)
    if unknown_load:
        assert "u" not in results[-1].unknown  # its switch-off ends it, as today
        assert [run.key for _i, run in _settled(results)] == ["a"]
        assert det.energy_wh["a"] == pytest.approx(WH_570, rel=1e-9)
        assert _counted(results[-1]) == (0, 0, 0)
    else:
        _assert_dropped_at(det, results, 28, "a")  # at the second piece


@pytest.mark.parametrize(
    "competitor",
    [
        pytest.param(
            [_switched_w("p", 1500.0, half=10.0), _switched_w("q", 1500.0, half=10.0)],
            id="combination",
        ),
        pytest.param([_program(2900.0, 3000.0, 3100.0)], id="program"),
    ],
)
def test_a_refusal_with_a_combination_or_program_leaves_it_alone(
    competitor: list,
) -> None:
    """D-25 (a): counted as today; the held run of another size goes on."""
    single = _model("c", (2950.0, 2978.0, 3018.0), B_DUR)
    det = _det(_a(), _b(), single, *competitor)

    results = _drive(det, _trace((10, 19, STEP_W), (13, 8, 3000.0)))

    _assert_only_rises(results)
    assert results[15].unattributed_edges["c"] == 1  # refused at its switch-on
    assert [run.key for _i, run in _settled(results)] == ["a"]
    assert det.energy_wh["a"] == pytest.approx(WH_570, rel=1e-9)
    assert det.energy_wh["c"] == 0.0
    assert _counted(results[-1])[1:] == (0, 0)


# limits


def test_a_run_as_long_as_the_longest_duration_settles_with_a_late_edge() -> None:
    """D-25 (d): 600 s, its switch-off reported three readings later."""
    r = _trace((10, 20, STEP_W))
    r[32] += 60.0  # keeps the pairing window of the switch-off edge open
    det = _det(_a(), _b())

    results = _drive(det, r)

    index = _assert_settled_to(det, results, "a", STEP_W * 600.0 / 3600.0)
    assert index == 33


@pytest.mark.parametrize(
    "other_run",
    [
        pytest.param((1, 50, 600.0), id="on-throughout"),
        pytest.param((1, 19, 600.0), id="off-during-the-run"),
    ],
)
def test_a_device_already_on_is_the_same_with_and_without_a_held_run(
    other_run: tuple[int, int, float],
) -> None:
    """D-06: power, on-state and energy of C do not depend on the held run."""
    c = _switched_w("c", 600.0)
    r = _trace(other_run, (10, 19, STEP_W), n=60)
    held = _det(_a(), _b(), c)
    unheld = _det(_a(), c)  # A is attributed at once

    with_held = _drive(held, r)
    without = _drive(unheld, r)

    _assert_only_rises(with_held)
    assert [run.key for _i, run in _settled(with_held)] == ["a"]
    for one, two in zip(with_held, without):
        assert one.device_w["c"] == two.device_w["c"]
        assert ("c" in one.on) == ("c" in two.on)
        assert one.energy_wh_delta["c"] == two.energy_wh_delta["c"]


# -- restart, settled counts and the overlap report (D-12 to D-15) -------------


def _later(det, r: np.ndarray, start: int):
    return [det.step(float(i) * GRID_S, float(r[i])) for i in range(start, len(r))]


def _held_state(case: str = "a") -> dict:
    """The stored state of a detector that holds a run, as JSON would keep it."""
    det = _det(_a(case), _b(case))
    _drive(det, _trace()[:20])
    # before the restart the run is held and nothing is counted yet
    assert det.holding and _stored_counts(det) == (0, 0, 0)
    return json.loads(json.dumps(det.state()))


@pytest.mark.parametrize("case", ["a", "b"])
def test_a_restart_ends_the_held_run_and_counts_it(case: str) -> None:
    """D-12, D-13: it is never continued; its switch-off adds no energy."""
    state = _held_state(case)
    assert "held" in state
    det = _det(_a(case), _b(case))
    r = _trace()

    det.restore(state, 20.0 * GRID_S)

    assert not det.holding
    assert _stored_counts(det) == REFUSED[case]
    later = _later(det, r, 20)
    _assert_no_energy(det, later)
    assert _stored_counts(det) == REFUSED[case]


def test_the_state_holds_the_record_only_while_a_run_is_held() -> None:
    det = _det(_a(), _b())
    r = _trace()
    assert not det.holding and "held" not in det.state()
    _drive(det, r[:13])
    assert det.holding and "held" in det.state()

    _later(det, r, 13)

    assert not det.holding and "held" not in det.state()


def test_storing_and_restoring_twice_counts_the_held_run_once() -> None:
    state = _held_state()
    second = _det(_a(), _b())
    second.restore(state, 20.0 * GRID_S)
    again = json.loads(json.dumps(second.state()))
    third = _det(_a(), _b())

    third.restore(again, 21.0 * GRID_S)

    assert "held" not in again
    assert _stored_counts(third) == REFUSED["a"]
    assert third.state()["unattributed_total"] == 1


def test_a_restore_onto_another_grid_counts_the_held_run_once() -> None:
    """A rebuild after a grid change passes the old state on (D-12)."""
    det = OnlineDetector([_a(), _b()], grid_s=60, threshold_w=THRESHOLD)

    det.restore(_held_state(), 20.0 * GRID_S)

    assert _stored_counts(det) == REFUSED["a"]


@pytest.mark.parametrize(
    "record",
    [
        "a",
        7,
        None,
        [["a"], ["b"]],
        {},
        {"competing": "ab"},
        {"competing": []},
        {"competing": [[]]},
        {"competing": ["a", "b"]},
        {"competing": [["a"], [3]]},
        {"competing": [["a"], ["ghost"]]},
    ],
)
def test_a_broken_held_record_loads_as_nothing(record) -> None:
    """A hand-edited store never creates a device and never stops the setup."""
    state = _held_state()
    state["held"] = record
    det = _det(_a(), _b())

    det.restore(state, 20.0 * GRID_S)

    assert _stored_counts(det) == (0, 0, 0)
    assert det.state()["unattributed_total"] == 0
    assert sorted(det.state()["devices"]) == ["a", "b"]


def test_the_number_of_settled_runs_is_kept_over_a_restart() -> None:
    """D-14: per device, like the refused ones."""
    det = _det(_a(), _b())
    r = _trace()
    _drive(det, r)
    state = json.loads(json.dumps(det.state()))
    assert state["overlap_resolved_by_device"] == {"a": 1}
    restored = _det(_a(), _b())

    restored.restore(state, float(len(r)) * GRID_S)

    assert restored.state()["overlap_resolved_by_device"] == {"a": 1}


@pytest.mark.parametrize("stored", ["missing", "a", {"a": "x"}, {"a": None}])
def test_an_older_or_broken_state_has_no_settled_runs(stored) -> None:
    det = _det(_a(), _b())
    r = _trace()
    _drive(det, r)
    state = det.state()
    if stored == "missing":
        del state["overlap_resolved_by_device"]
    else:
        state["overlap_resolved_by_device"] = stored
    restored = _det(_a(), _b())

    restored.restore(state, float(len(r)) * GRID_S)

    assert restored.state()["overlap_resolved_by_device"] == {}


def _replay(r: np.ndarray, *, b_dur=CLOSE_DUR):
    """replay_online over A and B of case (a), with the report arrays."""
    artefacts = [
        switched_artefact(
            key,
            rise=rise,
            fall=(-rise[2], -rise[1], -rise[0]),
            dur=dur,
            plateau=rise,
        )
        for key, rise, dur in (
            ("a", A_RISE["a"], A_DUR),
            ("b", B_RISE["a"], b_dur),
        )
    ]
    return replay_online(
        artefacts, r, float(GRID_S), threshold_w=THRESHOLD, collect_power=True
    )


@pytest.mark.parametrize("samples", [45, 20], ids=["at-switch-off", "at-the-end"])
def test_the_report_shows_a_late_refusal_at_the_switch_on(samples: int) -> None:
    """D-13: the overlap report reads as before, at the sample of the switch-on."""
    rep = _replay(_trace()[:samples])

    cum = rep.overlap_refused_cum
    rates = np.diff(np.concatenate(([0], cum)))
    assert rep.overlap_refused == 1
    assert cum[-1] == 1
    assert list(np.flatnonzero(rates)) == [12]  # where the switch-on was processed
    assert rates[12] == 1


def test_the_report_counts_no_refusal_for_a_settled_run() -> None:
    rep = _replay(_trace(), b_dur=B_DUR)

    assert rep.overlap_refused == 0
    assert not rep.overlap_refused_cum.any()
    assert rep.energy_wh["a"] == pytest.approx(WH_570, rel=1e-9)
