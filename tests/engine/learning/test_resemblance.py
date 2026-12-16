"""Tests for the HA-free resemblance hint engine (MRG-08; D-01, D-02, D-10, D-12, D-18).

Hand-built inputs only, no ``hass``: the tests exercise the pure transform half
of the read-time hint. The module itself imports no numpy, but importing it pulls
numpy and scipy in through its ``digest``/``evidence`` imports.
"""

import math
import time

from custom_components.powerguesser.engine.learning import resemblance as res


def _device(
    uuid: str,
    states: tuple[tuple[float, float], ...],
    name: str = "Kettle",
    rhythm: dict | None = None,
) -> res.HintDevice:
    """One HintDevice with the given state pairs."""
    return res.HintDevice(uuid=uuid, name=name, states=states, rhythm=rhythm)


def _rhythm(
    center_min: float = 400,
    concentration: float = 0.8,
    gap_median_s: float | None = None,
    runs_per_week: float | None = None,
) -> dict:
    """A stored rhythm dict with an explicit time-of-day centre (D-10 input)."""
    return {
        "runs_per_week": runs_per_week,
        "tod": {
            "center_min": center_min,
            "lo_min": center_min,
            "hi_min": center_min,
            "concentration": concentration,
        },
        "gap_median_s": gap_median_s,
    }


def _step_ratio(distance: float) -> float:
    """The step-power ratio whose log-space distance is ``distance`` (durations equal)."""
    return math.exp(distance * res.RISE_SCALE)


# --- Task 1: distance and the payload shape ---------------------------------


def test_equal_single_state_sets_are_distance_zero() -> None:
    """Two identical single-state pairs give distance 0.0 and a non-None hint."""
    device = _device("dev-1", ((2000.0, 120.0),))
    result = res.resembling_device([(2000.0, 120.0)], None, (device,))
    assert result is not None
    assert result["uuid"] == "dev-1"

    distance = res.set_distance([(2000.0, 120.0)], [(2000.0, 120.0)])
    assert distance is not None
    d, this_pair, other_pair = distance
    assert d == 0.0
    assert this_pair == (2000.0, 120.0)
    assert other_pair == (2000.0, 120.0)


def test_duration_ratio_above_hint_eps_yields_none() -> None:
    """A pair whose duration ratio sits above HINT_EPS is not a match."""
    device = _device("dev-1", ((2000.0, 12_000.0),))
    assert res.resembling_device([(2000.0, 120.0)], None, (device,)) is None


# --- Task 2: inclusive boundary ---------------------------------------------


def test_boundary_is_inclusive_with_monkeypatched_eps(monkeypatch) -> None:
    """A pair at exactly HINT_EPS hints; one representable step above does not."""
    cand = [(2000.0, 120.0)]
    dev_states = ((2100.0, 120.0),)
    distance = res.set_distance(cand, list(dev_states))
    assert distance is not None
    d = distance[0]
    assert 0.0 < d < 1.0

    monkeypatch.setattr(res, "HINT_EPS", d)
    assert res.resembling_device(cand, None, (_device("dev-1", dev_states),)) is not None

    monkeypatch.setattr(res, "HINT_EPS", math.nextafter(d, 0.0))
    assert res.resembling_device(cand, None, (_device("dev-1", dev_states),)) is None


def test_default_threshold_one_step_either_side() -> None:
    """At the default constant a pair just below 1.0 hints and just above does not."""
    cand = [(2000.0, 120.0)]
    inside = ((2000.0 * _step_ratio(0.999), 120.0),)
    outside = ((2000.0 * _step_ratio(1.001), 120.0),)
    assert res.set_distance(cand, list(inside))[0] < res.HINT_EPS
    assert res.set_distance(cand, list(outside))[0] > res.HINT_EPS
    assert res.resembling_device(cand, None, (_device("d-in", inside),)) is not None
    assert res.resembling_device(cand, None, (_device("d-out", outside),)) is None


# --- Task 2: one-directional (subset) state-set rule ------------------------


def test_every_candidate_state_needs_a_counterpart() -> None:
    """A two-state candidate's second state with no counterpart makes no match."""
    cand = [(2000.0, 120.0), (500.0, 60.0)]
    device = _device("dev-1", ((2000.0, 120.0),))
    assert res.resembling_device(cand, None, (device,)) is None


def test_lone_device_state_does_not_block_the_hint() -> None:
    """A device state with no candidate counterpart no longer blocks (0.7.0b3).

    A single-state candidate that reproduces one state of a two-state device
    still resembles it -- the shape the 0.7.0b2 beta showed hidden.
    """
    cand = [(2000.0, 120.0)]
    dev_pairs = [(2000.0, 120.0), (2000.0, 12000.0)]
    device = _device("dev-1", tuple(dev_pairs))
    result = res.resembling_device(cand, None, (device,))
    assert result is not None
    assert result["uuid"] == "dev-1"
    assert result["this"] == {"step_w": 2000.0, "dur_s": 120.0}
    assert result["other"] == {"step_w": 2000.0, "dur_s": 120.0}
    distance = res.set_distance(cand, dev_pairs)
    assert distance is not None
    assert distance[0] == 0.0


def test_state_pairs_skips_unusable_states() -> None:
    """A state whose p50 is missing, not a number or not positive is skipped."""
    states = [
        {"rise_w": {"p50": None}, "dur_s": {"p50": 120.0}},
        {"rise_w": {"p50": 2000.0}, "dur_s": {"p50": 0.0}},
        {"rise_w": {"p50": -10.0}, "dur_s": {"p50": 120.0}},
        {"rise_w": {"p50": float("nan")}, "dur_s": {"p50": 120.0}},
        {"rise_w": {"p50": 2000.0}, "dur_s": {"p50": 120.0}},
    ]
    assert res.state_pairs(states) == [(2000.0, 120.0)]


def test_empty_side_yields_no_hint() -> None:
    """A side with no usable state yields no hint."""
    assert res.set_distance([], [(2000.0, 120.0)]) is None
    assert res.set_distance([(2000.0, 120.0)], []) is None
    device = _device("dev-1", ((2000.0, 120.0),))
    assert res.resembling_device([], None, (device,)) is None
    assert res.resembling_device([(2000.0, 120.0)], None, ()) is None


def test_figures_are_the_closest_matched_pair() -> None:
    """The displayed figures are the closest matched pair's step and duration."""
    cand = [(2000.0, 120.0)]
    dev = ((2000.0, 120.0), (2010.0, 120.5))
    result = res.resembling_device(cand, None, (_device("dev-1", dev),))
    assert result is not None
    assert result["this"] == {"step_w": 2000.0, "dur_s": 120.0}
    assert result["other"] == {"step_w": 2000.0, "dur_s": 120.0}


def test_rejected_state_is_never_dropped_from_the_max() -> None:
    """A state whose every pair is early-rejected still makes the device no match."""
    cand = [(2000.0, 120.0), (5000.0, 120.0)]
    device = _device("dev-1", ((2000.0, 120.0),))
    assert res.resembling_device(cand, None, (device,)) is None


def test_larger_eps_evaluates_an_early_rejected_pair(monkeypatch) -> None:
    """With HINT_EPS raised, a pair the default early-rejects is evaluated."""
    cand = [(5000.0, 120.0)]
    device = _device("dev-1", ((2000.0, 120.0),))
    assert res.resembling_device(cand, None, (device,)) is None
    monkeypatch.setattr(res, "HINT_EPS", 20.0)
    assert res.resembling_device(cand, None, (device,)) is not None


# --- Task 2: deterministic nearest pick -------------------------------------


def test_nearest_device_wins() -> None:
    """Of three devices within HINT_EPS the smallest distance wins."""
    pool = (
        _device("far", ((2200.0, 140.0),), name="Far"),
        _device("near", ((2000.0, 125.0),), name="Near"),
        _device("mid", ((2100.0, 130.0),), name="Mid"),
    )
    result = res.resembling_device([(2000.0, 120.0)], None, pool)
    assert result is not None
    assert result["uuid"] == "near"


def test_equal_distance_tie_breaks_by_name_then_uuid() -> None:
    """Equal distances resolve by name, then by uuid, deterministically."""
    equal = ((2000.0, 120.0),)
    by_name = (
        _device("z", equal, name="Beta"),
        _device("a", equal, name="Alpha"),
    )
    assert res.resembling_device([(2000.0, 120.0)], None, by_name)["uuid"] == "a"

    by_uuid = (
        _device("b", equal, name="Kettle"),
        _device("a", equal, name="Kettle"),
    )
    assert res.resembling_device([(2000.0, 120.0)], None, by_uuid)["uuid"] == "a"


def test_reordered_pool_gives_the_same_answer() -> None:
    """Repeated calls on a reordered pool return the same single device."""
    pool = (
        _device("far", ((2200.0, 140.0),)),
        _device("near", ((2000.0, 125.0),)),
        _device("mid", ((2100.0, 130.0),)),
    )
    first = res.resembling_device([(2000.0, 120.0)], None, pool)
    second = res.resembling_device([(2000.0, 120.0)], None, tuple(reversed(pool)))
    assert first == second
    assert first is not None and "uuid" in first


# --- Task 2: the veto gate --------------------------------------------------


def test_veto_gate_time_of_day_boundary() -> None:
    """The circular centre gap vetoes only above 360 min, wrapping at midnight."""
    assert res.vetoed(_rhythm(center_min=400), _rhythm(center_min=760)) is False
    assert res.vetoed(_rhythm(center_min=400), _rhythm(center_min=761)) is True
    assert res.vetoed(_rhythm(center_min=400), _rhythm(center_min=759)) is False
    # The midnight wrap: 1380 and 300 are 360 min apart the short way.
    assert res.vetoed(_rhythm(center_min=1380), _rhythm(center_min=300)) is False
    assert res.vetoed(_rhythm(center_min=1380), _rhythm(center_min=340)) is True


def test_veto_gate_requires_both_concentrations() -> None:
    """A concentration below TOD_MIN_CONCENTRATION abstains on time of day."""
    assert (
        res.vetoed(_rhythm(center_min=0, concentration=0.29), _rhythm(center_min=700))
        is False
    )
    assert (
        res.vetoed(_rhythm(center_min=0), _rhythm(center_min=700, concentration=0.29))
        is False
    )


def test_veto_gate_gap_ratio_boundary() -> None:
    """The gap ratio vetoes only above 5x."""
    assert res.vetoed(_rhythm(gap_median_s=10.0), _rhythm(gap_median_s=50.0)) is False
    assert (
        res.vetoed(
            _rhythm(gap_median_s=10.0),
            _rhythm(gap_median_s=math.nextafter(5.0, math.inf) * 10.0),
        )
        is True
    )
    assert res.vetoed(_rhythm(gap_median_s=10.0), _rhythm(gap_median_s=49.9)) is False


def test_veto_gate_abstains_on_missing_or_malformed_values() -> None:
    """A missing rhythm or a malformed figure abstains instead of raising."""
    good = _rhythm(center_min=400, gap_median_s=None)
    assert res.vetoed(None, good) is False
    assert res.vetoed(good, None) is False
    assert res.vetoed("x", good) is False  # type: ignore[arg-type]

    for center in ("x", float("nan"), float("inf"), True):
        bad = {"tod": {"center_min": center, "concentration": 0.8}, "gap_median_s": None}
        assert res.vetoed(bad, good) is False
    for concentration in ("x", float("nan"), True):
        bad = {"tod": {"center_min": 400, "concentration": concentration}, "gap_median_s": None}
        assert res.vetoed(bad, good) is False
    assert res.vetoed({"tod": "x", "gap_median_s": None}, good) is False
    assert res.vetoed({"tod": 5, "gap_median_s": None}, good) is False

    for bad_gap in (0.0, -1.0, float("nan"), float("inf"), "x"):
        assert res.vetoed({"gap_median_s": bad_gap}, {"gap_median_s": 86400.0}) is False


def test_veto_gate_ignores_the_weekly_rate() -> None:
    """A differing weekly run rate alone never vetoes (D-18)."""
    a = _rhythm(center_min=400, gap_median_s=86400.0, runs_per_week=1.0)
    b = _rhythm(center_min=400, gap_median_s=86400.0, runs_per_week=100.0)
    assert res.vetoed(a, b) is False


def test_nearest_surviving_device_wins() -> None:
    """A vetoed nearer device yields to a farther device inside HINT_EPS."""
    cand_rhythm = _rhythm(center_min=0, concentration=0.9)
    near = _device(
        "near", ((2000.0, 120.0),), name="Near", rhythm=_rhythm(center_min=700)
    )
    far = _device("far", ((2100.0, 120.0),), name="Far", rhythm=_rhythm(center_min=0))
    result = res.resembling_device([(2000.0, 120.0)], cand_rhythm, (near, far))
    assert result is not None
    assert result["uuid"] == "far"


# --- Task 2: pair-count guard -----------------------------------------------


def test_pair_count_guard(monkeypatch) -> None:
    """N single-state candidates x D single-state devices does at most N x D calls."""
    calls = {"n": 0}
    real_dist = res._dist

    def counting(a, b):  # type: ignore[no-untyped-def]
        calls["n"] += 1
        return real_dist(a, b)

    monkeypatch.setattr(res, "_dist", counting)
    pool = tuple(
        _device(f"dev-{i}", ((2000.0, 120.0),)) for i in range(50)
    )
    cands = [[(2000.0, 120.0)] for _ in range(100)]
    start = time.perf_counter()
    for cand in cands:
        res.resembling_device(cand, None, pool)
    elapsed = time.perf_counter() - start
    assert calls["n"] <= 100 * 50
    assert calls["n"] > 0
    assert elapsed < 1.0


def test_early_reject_proves_no_distance_calls(monkeypatch) -> None:
    """An out-of-range log step makes zero _dist calls and yields no hint."""
    calls = {"n": 0}
    real_dist = res._dist

    def counting(a, b):  # type: ignore[no-untyped-def]
        calls["n"] += 1
        return real_dist(a, b)

    monkeypatch.setattr(res, "_dist", counting)
    dev_step = 2000.0 * math.exp(1.5 * res.RISE_SCALE)
    pool = (_device("dev-1", ((dev_step, 120.0),)),)
    assert res.resembling_device([(2000.0, 120.0)], None, pool) is None
    assert calls["n"] == 0
