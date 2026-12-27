"""Tests for SettleAligner, temporal alignment, and staleness gating."""

from collections.abc import Sequence
from itertools import permutations

import pytest

from custom_components.powerguesser.engine.model import Role
from custom_components.powerguesser.engine.settle import (
    ON_CHANGE_AFTER_S,
    REREPORT_MIN_COUNT,
    REREPORT_WINDOW_S,
    STALE_AFTER_S,
    AlignStatus,
    EntityState,
    ReReportDetector,
    SettleAligner,
)


def test_constants() -> None:
    """Verify bootstrap constants match specification."""
    assert STALE_AFTER_S == 90.0
    assert ON_CHANGE_AFTER_S == 45.0
    assert REREPORT_MIN_COUNT == 3
    assert REREPORT_WINDOW_S == 600.0


def test_rereport_detector_window_and_stickiness() -> None:
    """ReReportDetector flips after 3 reports within window and stays re-reporting."""
    detector = ReReportDetector()
    assert detector.re_reporting is False
    assert detector.observe_report(0.0) is False
    assert detector.observe_report(30.0) is False
    assert detector.re_reporting is False
    assert detector.observe_report(60.0) is True
    assert detector.re_reporting is True
    # Later reports return False, stickiness
    assert detector.observe_report(90.0) is False
    assert detector.re_reporting is True


def test_rereport_detector_window_span_and_boundary() -> None:
    """Reports outside 600s window don't flip until recent 3 are within 600s; inclusive boundary."""
    detector = ReReportDetector()
    # Reports at 0, 400, 700 do not flip (700 - 0 = 700 > 600)
    assert detector.observe_report(0.0) is False
    assert detector.observe_report(400.0) is False
    assert detector.observe_report(700.0) is False
    assert detector.re_reporting is False
    # Fourth report at 800 flips (800 - 400 = 400 <= 600)
    assert detector.observe_report(800.0) is True
    assert detector.re_reporting is True

    # Inclusive boundary test: 0, 300, 600 flip (600 - 0 = 600 <= 600)
    boundary_detector = ReReportDetector()
    assert boundary_detector.observe_report(0.0) is False
    assert boundary_detector.observe_report(300.0) is False
    assert boundary_detector.observe_report(600.0) is True
    assert boundary_detector.re_reporting is True


def test_rereport_detector_idempotent_timestamps() -> None:
    """A report whose ts is not later than the last counted report is ignored."""
    detector = ReReportDetector()
    assert detector.observe_report(10.0) is False
    assert detector.observe_report(10.0) is False
    assert detector.observe_report(10.0) is False
    assert detector.re_reporting is False


def test_rereport_detector_mark_re_reporting() -> None:
    """mark_re_reporting sets the flag without counting."""
    detector = ReReportDetector()
    assert detector.re_reporting is False
    detector.mark_re_reporting()
    assert detector.re_reporting is True
    assert detector.observe_report(100.0) is False


def test_phantom_spike_sequence() -> None:
    """SRC-04 / D-05: Grid and battery update at different moments; no single-sample phantom spike is emitted."""
    aligner = SettleAligner({
        "sensor.grid": Role.GRID,
        "sensor.battery": Role.BATTERY,
    })

    # Initial settled state: grid=1500 W, battery=-500 W (gross = 1000 W)
    assert aligner.on_sample("sensor.grid", 1500.0, 100.0) is False
    assert aligner.on_sample("sensor.battery", -500.0, 100.0) is True
    assert aligner.values["sensor.grid"] == 1500.0
    assert aligner.values["sensor.battery"] == -500.0

    # Step change: battery updates to 0 W first (due to load change), grid hasn't updated yet
    # If this emitted, gross would be 1500 + 0 = 1500 W (phantom spike!).
    emitted = aligner.on_sample("sensor.battery", 0.0, 101.0)
    assert emitted is False  # Must NOT emit yet!

    # Grid then updates to 1000 W
    emitted = aligner.on_sample("sensor.grid", 1000.0, 101.5)
    assert emitted is True  # Both fresh -> emits settled state
    assert aligner.values["sensor.grid"] == 1000.0
    assert aligner.values["sensor.battery"] == 0.0
    assert aligner.emit_ts == 101.5


def test_staleness_and_hysteresis() -> None:
    """D-06: A re-reporting entity goes stale after 90s without an update, clears on next sample."""
    aligner = SettleAligner({"sensor.grid": Role.GRID})

    # Entity reports 3 times within 600s with reported=True (state_reported)
    assert aligner.on_sample("sensor.grid", 500.0, 40.0, reported=True) is True
    assert aligner.on_sample("sensor.grid", 500.0, 70.0, reported=True) is True
    assert aligner.on_sample("sensor.grid", 500.0, 100.0, reported=True) is True

    # At 89s after last sample (t=189.0), tick should NOT mark it stale
    assert aligner.on_tick(189.0) is False
    st = aligner.status(189.0)
    assert "sensor.grid" not in st.stale_sources
    assert "sensor.grid" not in st.blocking

    # At 91s after last sample (t=191.0), tick marks it stale
    aligner.on_tick(191.0)
    st = aligner.status(191.0)
    assert "sensor.grid" in st.stale_sources
    assert "sensor.grid" in st.blocking

    # Next sample arrives -> stale is cleared immediately (hysteresis)
    assert aligner.on_sample("sensor.grid", 520.0, 195.0, reported=True) is True
    st = aligner.status(195.0)
    assert "sensor.grid" not in st.stale_sources
    assert "sensor.grid" not in st.blocking


def test_never_reporting_channel_not_stale_by_time() -> None:
    """D-19: A gross entity without reported_seen is never timed out by on_tick."""
    aligner = SettleAligner({"sensor.grid_template": Role.GRID})

    # Initial state without reported=True (e.g. template sensor)
    assert aligner.on_sample("sensor.grid_template", 300.0, 100.0, reported=False) is True

    # Idle for 10 minutes (600s)
    aligner.on_tick(700.0)
    st = aligner.status(700.0)
    assert "sensor.grid_template" not in st.stale_sources
    assert "sensor.grid_template" not in st.blocking


def test_on_change_classification_option_b() -> None:
    """Option (b): Never-reporting entity idle for > 45s becomes on_change, stops gating until update."""
    aligner = SettleAligner({
        "sensor.grid": Role.GRID,
        "sensor.battery_template": Role.BATTERY,
    })

    # Initial settle: grid reports 3 times up to t=10.0 to become re-reporting
    assert aligner.on_sample("sensor.grid", 1000.0, 0.0, reported=True) is False
    assert aligner.on_sample("sensor.grid", 1000.0, 5.0, reported=True) is False
    assert aligner.on_sample("sensor.grid", 1000.0, 10.0, reported=True) is False
    assert aligner.on_sample("sensor.battery_template", 0.0, 10.0, reported=False) is True

    # At t=56.0 (idle 46s > 45s), tick marks battery_template as on_change
    aligner.on_tick(56.0)
    st = aligner.status(56.0)
    assert "sensor.battery_template" in st.on_change_sources
    assert "sensor.battery_template" not in st.stale_sources
    assert len(st.blocking) == 0

    # Grid updates at t=57.0; since battery is on_change (idle), grid does not wait for it
    emitted = aligner.on_sample("sensor.grid", 1200.0, 57.0, reported=True)
    assert emitted is True

    # Battery template updates later -> on_change is cleared and it re-arms gating
    aligner.on_sample("sensor.battery_template", 500.0, 100.0, reported=False)
    st = aligner.status(100.0)
    assert "sensor.battery_template" not in st.on_change_sources


def test_on_tick_releases_pending_settle() -> None:
    """on_tick returns True when an on_change classification releases a pending settle."""
    aligner = SettleAligner({
        "sensor.grid": Role.GRID,
        "sensor.battery_template": Role.BATTERY,
    })

    # Initial settle at t=0
    aligner.on_sample("sensor.grid", 500.0, 0.0, reported=True)
    aligner.on_sample("sensor.battery_template", 0.0, 0.0, reported=False)

    # Grid updates at t=40s (fresh=True), waiting for battery
    assert aligner.on_sample("sensor.grid", 700.0, 40.0, reported=True) is False

    # At t=46s (battery idle > 45s), on_tick classifies battery as on_change and releases grid settle
    assert aligner.on_tick(46.0) is True
    assert aligner.values["sensor.grid"] == 700.0
    assert aligner.values["sensor.battery_template"] == 0.0


def test_solar_unavailable_treated_as_zero_d20() -> None:
    """D-20: Solar entity None/unavailable is treated as 0 W, listed in solar_unavailable, does NOT block."""
    aligner = SettleAligner({
        "sensor.grid": Role.GRID,
        "sensor.solar": Role.SOLAR,
    })

    aligner.on_sample("sensor.grid", 500.0, 10.0, reported=True)
    aligner.on_sample("sensor.solar", None, 10.0, reported=False)

    st = aligner.status(10.0)
    assert "sensor.solar" in st.solar_unavailable
    assert "sensor.solar" not in st.blocking
    assert st.values["sensor.solar"] == 0.0


def test_non_solar_unavailable_blocks() -> None:
    """D-06: Grid or battery None/unavailable blocks gross availability."""
    aligner = SettleAligner({
        "sensor.grid": Role.GRID,
        "sensor.battery": Role.BATTERY,
    })

    aligner.on_sample("sensor.grid", 500.0, 10.0, reported=True)
    aligner.on_sample("sensor.battery", None, 10.0, reported=True)

    st = aligner.status(10.0)
    assert "sensor.battery" in st.blocking


def test_source_age_s_calculation() -> None:
    """source_age_s maps each entity to elapsed time rounded to 0.1s."""
    aligner = SettleAligner({"sensor.grid": Role.GRID})
    aligner.on_sample("sensor.grid", 500.0, 100.0, reported=True)

    st = aligner.status(112.345)
    assert st.source_age_s["sensor.grid"] == 12.3


def test_single_report_not_stale_and_held_as_on_change() -> None:
    """An entity with a single reported=True sample at t=100 is not stale at t=400, is listed in on_change_sources and never blocks."""
    aligner = SettleAligner({"sensor.grid": Role.GRID})
    aligner.on_sample("sensor.grid", 500.0, 100.0, reported=True)

    # At t=400 (idle 300s > 45s, but only 1 report so far -> on_change, not stale)
    aligner.on_tick(400.0)
    st = aligner.status(400.0)
    assert "sensor.grid" in st.on_change_sources
    assert "sensor.grid" not in st.stale_sources
    assert "sensor.grid" not in st.blocking


def test_shared_detectors_survive_rebuild() -> None:
    """Two aligners built over the same detector mapping share the classification."""
    modes = {"sensor.battery": ReReportDetector()}
    aligner1 = SettleAligner({"sensor.battery": Role.BATTERY}, detectors=modes)

    # 3 reports flip detector
    aligner1.on_sample("sensor.battery", 100.0, 0.0, reported=True)
    aligner1.on_sample("sensor.battery", 100.0, 30.0, reported=True)
    aligner1.on_sample("sensor.battery", 100.0, 60.0, reported=True)
    assert modes["sensor.battery"].re_reporting is True

    # Rebuild aligner with same modes
    aligner2 = SettleAligner({"sensor.battery": Role.BATTERY}, detectors=modes)
    aligner2.on_sample("sensor.battery", 100.0, 60.0, reported=False)
    # At 91s after last sample (t=151.0), it goes stale because detector is re-reporting
    aligner2.on_tick(151.0)
    st = aligner2.status(151.0)
    assert "sensor.battery" in st.stale_sources


def test_settle_aligner_custom_stale_after() -> None:
    """SettleAligner with stale_after returning 25.0 marks re-reporting entity stale after 25s (D-15)."""
    detector = ReReportDetector()
    detector.mark_re_reporting()
    aligner = SettleAligner(
        {"sensor.grid": Role.GRID},
        detectors={"sensor.grid": detector},
        stale_after=lambda eid: 25.0,
    )
    aligner.on_sample("sensor.grid", 500.0, 100.0, reported=True)
    # At t=124.0 (idle 24s < 25s) -> not stale
    aligner.on_tick(124.0)
    assert "sensor.grid" not in aligner.status(124.0).stale_sources

    # At t=126.0 (idle 26s > 25s) -> newly stale
    released = aligner.on_tick(126.0)
    assert released is True
    assert "sensor.grid" in aligner.status(126.0).stale_sources

    # Without stale_after, default 90.0 is used
    aligner_default = SettleAligner(
        {"sensor.grid": Role.GRID},
        detectors={"sensor.grid": detector},
    )
    aligner_default.on_sample("sensor.grid", 500.0, 100.0, reported=True)
    aligner_default.on_tick(126.0)
    assert "sensor.grid" not in aligner_default.status(126.0).stale_sources
    aligner_default.on_tick(191.0)
    assert "sensor.grid" in aligner_default.status(191.0).stale_sources

    # An entity not re_reporting is never stale, even with custom stale_after
    detector_on_change = ReReportDetector()
    aligner_on_change = SettleAligner(
        {"sensor.solar": Role.SOLAR},
        detectors={"sensor.solar": detector_on_change},
        stale_after=lambda eid: 25.0,
    )
    aligner_on_change.on_sample("sensor.solar", 100.0, 100.0, reported=False)
    aligner_on_change.on_tick(200.0)
    assert "sensor.solar" not in aligner_on_change.status(200.0).stale_sources


# --- Regression: settle phase lock (debug session implausible-metered-above-gross) ---
#
# Live reference install: one poll chain every ~32 s delivers the inverter (solar) at t,
# battery at t+1.5 s and grid at t+3 s. The settle rule must pair values of the SAME poll
# cycle. A single perturbation (a missed inverter event, or unavailable seeds followed by
# a real sample before the next 10 s tick) used to lock the aligner into emitting on the
# inverter with grid/battery from the previous cycle, permanently.

_INV = "sensor.solar_power"
_BAT = "sensor.battery_power"
_GRID = "sensor.grid_power"
_ROLES = {_GRID: Role.GRID, _INV: Role.SOLAR, _BAT: Role.BATTERY}
_OFFSET = {_INV: 0.0, _BAT: 1.5, _GRID: 3.0}
_PERIOD = 32.0
_TICK = 10.0


def _cycle_value(entity_id: str, k: int) -> float:
    """Encode the poll-cycle index into the sample value (k * 1000 + source tag)."""
    return 1000.0 * k + {_INV: 1.0, _BAT: 2.0, _GRID: 3.0}[entity_id]


def _drive(
    events: list[tuple[float, str, float | None]],
) -> list[tuple[float, dict[str, int]]]:
    """Feed events plus 10 s ticks like the hub; return (time, cycle index per source) per emission."""
    inverter_detector = ReReportDetector()
    inverter_detector.mark_re_reporting()
    aligner = SettleAligner(
        _ROLES,
        detectors={_INV: inverter_detector},
        profiled_interval=lambda _eid: _PERIOD,
    )
    events = sorted(events, key=lambda e: e[0])
    emissions: list[tuple[float, dict[str, int]]] = []

    def _record(ts: float) -> None:
        values = aligner.status(ts).values
        if all(aligner.values[e] is not None for e in _ROLES):
            emissions.append((ts, {e: int(values[e] // 1000) for e in _ROLES}))

    next_tick = _TICK * (int(events[0][0] // _TICK) + 1)
    last_ts = events[-1][0] + 2 * _TICK
    for ts, entity_id, value in events:
        while next_tick < ts:
            if aligner.on_tick(next_tick):
                _record(next_tick)
            next_tick += _TICK
        if aligner.on_sample(entity_id, value, ts):
            _record(ts)
    while next_tick <= last_ts:
        if aligner.on_tick(next_tick):
            _record(next_tick)
        next_tick += _TICK
    return emissions


def _poll_cycles(
    first: int, last: int, *, skip: tuple[tuple[str, int], ...] = ()
) -> list[tuple[float, str, float | None]]:
    """Poll-chain events for cycles first..last, optionally skipping (entity, cycle) pairs."""
    return [
        (_PERIOD * k + _OFFSET[e], e, _cycle_value(e, k))
        for k in range(first, last + 1)
        for e in (_INV, _BAT, _GRID)
        if (e, k) not in skip
    ]


def _assert_same_cycle_after(
    emissions: list[tuple[float, dict[str, int]]], settle_from: float
) -> None:
    late = [(ts, cycles) for ts, cycles in emissions if ts >= settle_from]
    assert len(late) >= 5, f"too few emissions after recovery: {late}"
    for ts, cycles in late:
        assert len(set(cycles.values())) == 1, (
            f"emission at t={ts} pairs values from different poll cycles: {cycles}"
        )


def test_settle_pairs_same_cycle_after_missed_inverter_event() -> None:
    """A single missed inverter event must not lock the settle into cross-cycle pairing."""
    events = _poll_cycles(10, 20, skip=((_INV, 12),))
    emissions = _drive(events)
    # Allow at most one poll cycle to recover after the missed event.
    _assert_same_cycle_after(emissions, settle_from=_PERIOD * 14)


def test_settle_pairs_same_cycle_after_unavailable_seed_before_tick() -> None:
    """Unavailable seeds followed by a real poll before the next tick must still pair same-cycle values."""
    seeds: list[tuple[float, str, float | None]] = [
        (315.0, _INV, None),
        (315.0, _BAT, None),
        (315.0, _GRID, None),
    ]
    events = seeds + _poll_cycles(10, 20)  # cycle 10 starts at 320 s, before the 320 s tick
    emissions = _drive(events)
    _assert_same_cycle_after(emissions, settle_from=_PERIOD * 12)


def test_settle_pairs_same_cycle_in_steady_state() -> None:
    """Baseline: an unperturbed poll chain always pairs same-cycle values."""
    emissions = _drive(_poll_cycles(10, 20))
    _assert_same_cycle_after(emissions, settle_from=_PERIOD * 10)


# --- A1 closer-sample wait (owner decision, debug session implausible-metered-above-gross) ---
#
# When the settle would release, but another gating source's last sample is older than half
# its profiled interval, skip this emission and wait for that source's next sample. Never skip
# twice in a row; no timer. Unknown interval (no profile yet) -> no skip.

_G = "sensor.grid"
_S = "sensor.solar"


def _two_source_aligner(interval: float | None) -> SettleAligner:
    return SettleAligner(
        {_G: Role.GRID, _S: Role.SOLAR},
        profiled_interval=lambda _eid: interval,
    )


def test_settle_skips_and_waits_for_source_older_than_half_interval() -> None:
    """A source 26 s old at a 30 s interval is waited for; its next sample emits the closer pair."""
    aligner = _two_source_aligner(30.0)
    aligner.on_sample(_G, 500.0, 100.0)
    assert aligner.on_sample(_S, 1000.0, 100.0) is True

    assert aligner.on_sample(_G, 600.0, 102.0) is False
    # Solar completes the settle, but grid is 26 s old (> 15 s): skip, wait for grid
    assert aligner.on_sample(_S, 1100.0, 128.0) is False
    assert aligner.on_sample(_G, 700.0, 132.0) is True
    assert aligner.emit_ts == 132.0
    assert aligner.values == {_G: 700.0, _S: 1100.0}


def test_settle_never_skips_twice_in_a_row() -> None:
    """After a skip the next settle emits even if another source is again older than half its interval."""
    aligner = _two_source_aligner(30.0)
    aligner.on_sample(_G, 500.0, 100.0)
    assert aligner.on_sample(_S, 1000.0, 100.0) is True

    aligner.on_sample(_G, 600.0, 102.0)
    assert aligner.on_sample(_S, 1100.0, 128.0) is False  # skip: grid 26 s old
    # Grid arrives late; solar is now 22 s old (> 15 s) but a second skip is not allowed
    assert aligner.on_sample(_G, 700.0, 150.0) is True

    # After an emission the closer-sample wait is armed again
    aligner.on_sample(_G, 800.0, 152.0)
    assert aligner.on_sample(_S, 1200.0, 180.0) is False


def test_settle_without_profiled_interval_does_not_skip() -> None:
    """No profiled interval yet: the settle emits as soon as every gating source is fresh."""
    aligner = _two_source_aligner(None)
    aligner.on_sample(_G, 500.0, 100.0)
    assert aligner.on_sample(_S, 1000.0, 100.0) is True

    aligner.on_sample(_G, 600.0, 102.0)
    assert aligner.on_sample(_S, 1100.0, 128.0) is True


def test_settle_closer_sample_wait_ignores_on_change_sources() -> None:
    """An on-change (non-gating) source is never waited for, however old its last sample."""
    aligner = SettleAligner(
        {_G: Role.GRID, "sensor.battery_template": Role.BATTERY},
        profiled_interval=lambda _eid: 30.0,
    )
    aligner.on_sample(_G, 1000.0, 0.0, reported=True)
    aligner.on_sample(_G, 1000.0, 5.0, reported=True)
    aligner.on_sample(_G, 1000.0, 10.0, reported=True)
    assert aligner.on_sample("sensor.battery_template", 0.0, 10.0) is True

    aligner.on_tick(56.0)  # battery idle 46 s -> on_change
    assert aligner.on_sample(_G, 1200.0, 57.0, reported=True) is True


# --- D-20 as amended on 2026-12-21 (owner, GitHub issue #1 follow-up, debug session
# interval-stale-reporting-srcs): a re-reporting solar source that is silent at 0 W
# past its timeout is held at 0 W like an on-change source until it writes again.
# Grid and battery keep their timeout.

_PV = "sensor.solar"
_BATTERY = "sensor.battery"


def _re_reporting_aligner(roles: dict[str, Role]) -> SettleAligner:
    """Every source re-reports and times out after 25 s, like a 10 s meter."""
    detectors = {eid: ReReportDetector() for eid in roles}
    for detector in detectors.values():
        detector.mark_re_reporting()
    return SettleAligner(roles, detectors=detectors, stale_after=lambda _eid: 25.0)


def test_a_re_reporting_solar_silent_at_zero_watts_is_held_overnight() -> None:
    """The solar of GitHub issue #1 writes nothing while at 0 W, 16 h every night.

    It is held at 0 W once its timeout has passed; gross power follows the grid.
    """
    aligner = _re_reporting_aligner({_G: Role.GRID, _PV: Role.SOLAR})
    aligner.on_sample(_PV, 0.0, 100.0, reported=True)
    assert aligner.on_sample(_G, 300.0, 100.0) is True

    # The grid polls every 10 s; until the solar's timeout has passed it is waited for.
    assert aligner.on_sample(_G, 301.0, 110.0) is False
    assert aligner.on_tick(125.0) is False
    # Silent for 35 s at 0 W: held, which releases the waiting grid sample.
    assert aligner.on_tick(135.0) is True
    assert aligner.values == {_G: 301.0, _PV: 0.0}

    for n in range(1, 16 * 360):
        t = 130.0 + 10.0 * n
        assert aligner.on_sample(_G, 301.0 + n, t) is True, f"no publish at {t}"
        aligner.on_tick(t + 5.0)
        status = aligner.status(t + 5.0)
        assert status.stale_sources == ()
        assert status.blocking == ()
        assert status.on_change_sources == (_PV,)
        assert status.values == {_G: 301.0 + n, _PV: 0.0}


@pytest.mark.parametrize(
    ("value_w", "held"),
    [(0.0, True), (0.5, True), (-0.5, True), (0.6, False), (-0.6, False), (150.0, False)],
)
def test_only_a_solar_silent_at_zero_watts_is_held(value_w: float, held: bool) -> None:
    """At most 0.5 W either way is 0 W (ZERO_W_EPS); a silent solar above it times out."""
    aligner = _re_reporting_aligner({_G: Role.GRID, _PV: Role.SOLAR})
    aligner.on_sample(_PV, value_w, 100.0, reported=True)
    aligner.on_sample(_G, 300.0, 100.0)
    aligner.on_sample(_G, 301.0, 120.0)
    aligner.on_tick(126.0)
    status = aligner.status(126.0)
    assert (_PV in status.on_change_sources) is held
    assert (_PV in status.stale_sources) is not held
    assert (status.blocking == ()) is held


@pytest.mark.parametrize("role", [Role.GRID])
def test_a_grid_silent_at_zero_watts_still_times_out(role: Role) -> None:
    """Solar and battery are held (F2); a grid silent at 0 W still times out."""
    aligner = _re_reporting_aligner({_PV: Role.SOLAR, _BATTERY: role})
    aligner.on_sample(_BATTERY, 0.0, 100.0, reported=True)
    aligner.on_sample(_PV, 1500.0, 100.0, reported=True)
    aligner.on_sample(_PV, 1500.0, 120.0, reported=True)
    assert aligner.on_tick(126.0) is True
    status = aligner.status(126.0)
    assert status.stale_sources == (_BATTERY,)
    assert _BATTERY in status.blocking
    assert _BATTERY not in status.on_change_sources


def test_the_next_write_of_a_held_solar_makes_it_gate_again() -> None:
    """In the morning the solar writes again and the settle waits for it as before."""
    aligner = _re_reporting_aligner({_G: Role.GRID, _PV: Role.SOLAR})
    aligner.on_sample(_PV, 0.0, 100.0, reported=True)
    aligner.on_sample(_G, 300.0, 100.0)
    aligner.on_sample(_G, 301.0, 120.0)
    assert aligner.on_tick(135.0) is True
    assert aligner.on_sample(_G, 302.0, 140.0) is True

    assert aligner.on_sample(_PV, 40.0, 145.0) is False
    assert aligner.status(145.0).on_change_sources == ()
    assert aligner.on_sample(_G, 303.0, 150.0) is True
    assert aligner.values == {_G: 303.0, _PV: 40.0}
    # The solar is waited for again: the grid alone does not publish.
    assert aligner.on_sample(_G, 304.0, 160.0) is False
    assert aligner.on_sample(_PV, 41.0, 161.0) is True

    # Back at 0 W and silent: held again once its timeout has passed.
    aligner.on_sample(_PV, 0.0, 170.0)
    assert aligner.on_sample(_G, 305.0, 170.0) is True
    assert aligner.on_sample(_G, 306.0, 190.0) is False
    assert aligner.on_tick(196.0) is True
    status = aligner.status(196.0)
    assert status.on_change_sources == (_PV,)
    assert status.stale_sources == ()


# --- D-15 as amended by F1 on 2026-12-21 (owner, GitHub issue #1 on 0.8.2b2, debug
# session unmeasured-rereport-stale): a re-reporting source times out only once its
# interval is measured, i.e. once its profiler publishes a median. Until then it is
# held like an on-change source, from ON_CHANGE_AFTER_S on.


def _wired_aligner(
    roles: dict[str, Role], medians: dict[str, float | None]
) -> SettleAligner:
    """The aligner as the hub wires it: each source's timeout and published median.

    A source with a median times out after 2.5 x median (A1 with a regular p90); one
    without keeps the 90 s default value, which the profiler still reports.
    """
    return SettleAligner(
        roles,
        stale_after=lambda eid: (
            STALE_AFTER_S if medians[eid] is None else 2.5 * medians[eid]
        ),
        profiled_interval=lambda eid: medians[eid],
    )


def _startup_burst(aligner: SettleAligner, entity_id: str, value_w: float) -> None:
    """The seed at 100 s, then three unchanged writes 3 s apart: classed at 109 s."""
    aligner.on_sample(entity_id, value_w, 100.0)
    for t in (103.0, 106.0, 109.0):
        aligner.on_sample(entity_id, value_w, t, reported=True)
    assert aligner.detectors[entity_id].re_reporting


@pytest.mark.parametrize(
    ("role", "value_w"),
    [
        pytest.param(Role.BATTERY, 0.0, id="battery-0W"),
        pytest.param(Role.BATTERY, -300.0, id="battery-minus-300W"),
        pytest.param(Role.SOLAR, 150.0, id="solar-150W"),
    ],
)
def test_a_re_reporting_source_with_no_measured_interval_is_held(
    role: Role, value_w: float
) -> None:
    """GitHub issue #1 on 0.8.2b2: a startup burst classes the battery, then it is silent.

    Three unchanged writes a few seconds after a restart class it re_reporting (D-24)
    long before 20 deltas publish a median. It is held like an on-change source from
    ON_CHANGE_AFTER_S on and gross power follows the grid, which re-reports every
    10 s. 0.8.2b2 timed it out after 90 s, so gross power was unavailable all night.
    """
    aligner = _wired_aligner(
        {_G: Role.GRID, _BATTERY: role}, {_G: 10.0, _BATTERY: None}
    )
    aligner.on_sample(_G, 500.0, 100.0)
    _startup_burst(aligner, _BATTERY, value_w)

    for n in range(1, 360):
        t = 100.0 + 10.0 * n
        published = aligner.on_sample(_G, 500.0, t, reported=True)
        aligner.on_tick(t + 5.0)
        status = aligner.status(t + 5.0)
        assert status.stale_sources == (), f"timed out at {t + 5.0}"
        assert status.blocking == ()
        if t + 5.0 - 109.0 > ON_CHANGE_AFTER_S:
            assert status.on_change_sources == (_BATTERY,), f"not held at {t + 5.0}"
            assert status.values == {_G: 500.0, _BATTERY: value_w}
        if t - 109.0 > ON_CHANGE_AFTER_S + 10.0:
            assert published, f"no publish at {t}"


def test_the_timeout_starts_once_the_median_is_published() -> None:
    """Held while unmeasured; once a median is published a silence times it out (A1)."""
    medians: dict[str, float | None] = {_G: 10.0, _BATTERY: None}
    aligner = _wired_aligner({_G: Role.GRID, _BATTERY: Role.BATTERY}, medians)
    aligner.on_sample(_G, 500.0, 100.0)
    _startup_burst(aligner, _BATTERY, -300.0)
    aligner.on_sample(_G, 500.0, 110.0, reported=True)
    aligner.on_tick(205.0)
    status = aligner.status(205.0)
    assert status.stale_sources == ()
    assert _BATTERY in status.on_change_sources

    # 20 deltas publish its 10 s median; it writes again and gates again.
    medians[_BATTERY] = 10.0
    aligner.on_sample(_BATTERY, -300.0, 210.0, reported=True)
    assert _BATTERY not in aligner.status(210.0).on_change_sources
    aligner.on_tick(235.0)
    assert aligner.status(235.0).stale_sources == ()
    assert aligner.on_tick(236.0) is True
    status = aligner.status(236.0)
    assert status.stale_sources == (_BATTERY,)
    assert _BATTERY in status.blocking


def test_a_re_reporting_source_with_a_median_keeps_its_timeout() -> None:
    """A1 unchanged: a source with a published median times out after its timeout."""
    aligner = _wired_aligner(
        {_G: Role.GRID, _BATTERY: Role.BATTERY}, {_G: 10.0, _BATTERY: 10.0}
    )
    aligner.on_sample(_G, 500.0, 100.0)
    _startup_burst(aligner, _BATTERY, -300.0)
    aligner.on_sample(_G, 500.0, 110.0, reported=True)
    aligner.on_sample(_G, 500.0, 120.0, reported=True)
    aligner.on_tick(134.0)
    assert aligner.status(134.0).stale_sources == ()
    assert aligner.on_tick(135.0) is True
    status = aligner.status(135.0)
    assert status.stale_sources == (_BATTERY,)
    assert status.on_change_sources == ()
    assert _BATTERY in status.blocking


@pytest.mark.parametrize(("value_w", "held"), [(0.0, True), (150.0, False)])
def test_a_measured_solar_silent_at_zero_watts_is_held_at_its_timeout(
    value_w: float, held: bool
) -> None:
    """B1 unchanged: with a median the silent solar is held at its 25 s timeout.

    A solar silent above 0.5 W times out there instead.
    """
    aligner = _wired_aligner({_G: Role.GRID, _PV: Role.SOLAR}, {_G: 10.0, _PV: 10.0})
    aligner.on_sample(_G, 500.0, 100.0)
    _startup_burst(aligner, _PV, value_w)
    for t in (110.0, 120.0, 130.0):
        aligner.on_sample(_G, 500.0, t, reported=True)
    aligner.on_tick(134.0)
    status = aligner.status(134.0)
    assert status.on_change_sources == ()
    assert status.stale_sources == ()
    aligner.on_tick(135.0)
    status = aligner.status(135.0)
    assert (_PV in status.on_change_sources) is held
    assert (_PV in status.stale_sources) is not held


# --- D-15 as amended on 2026-12-22 (owner, GitHub issue #5, debug session
# tail-gap-timeout): the settle wait and the stale timeout are split. A late source that
# times out is waited for only up to its settle wait (the p90 of its gaps); after that
# gross power is published with its last value. It counts as failed only at its stale
# timeout. A source without a timeout (unmeasured, on-change) keeps the 45 s hold.

# The meter of GitHub issue #5 (6 s median, p90 9 s, gaps of up to 17 s, timeout
# 1.2 x 17 s) next to a battery re-reporting every 10 s.
_SPLIT_MEDIAN = {_G: 6.0, _BATTERY: 10.0, _PV: 10.0}
_SPLIT_WAIT = {_G: 9.0, _BATTERY: 10.0, _PV: 10.0}
_SPLIT_TIMEOUT = {_G: 20.4, _BATTERY: 25.0, _PV: 25.0}


def _split_aligner(
    roles: dict[str, Role], medians: dict[str, float | None] | None = None
) -> SettleAligner:
    """Every source re-reports; the aligner as the hub wires it, with the settle wait."""
    medians = dict(_SPLIT_MEDIAN) if medians is None else medians
    detectors = {eid: ReReportDetector() for eid in roles}
    for detector in detectors.values():
        detector.mark_re_reporting()
    return SettleAligner(
        roles,
        detectors=detectors,
        stale_after=lambda eid: _SPLIT_TIMEOUT[eid],
        profiled_interval=lambda eid: medians[eid],
        settle_wait=lambda eid: None if medians[eid] is None else _SPLIT_WAIT[eid],
    )


def test_a_late_source_is_held_after_its_settle_wait() -> None:
    """GitHub issue #5: the grid meter's 17 s gap no longer holds gross power back.

    Past its 9 s settle wait the grid is held at its last value and the battery's
    sample is published at the next tick; the grid is not stale and does not block.
    """
    aligner = _split_aligner({_G: Role.GRID, _BATTERY: Role.BATTERY})
    aligner.on_sample(_G, 500.0, 100.0, reported=True)
    assert aligner.on_sample(_BATTERY, -200.0, 100.5, reported=True) is True

    # The battery's next sample waits for the grid while the grid is inside its wait.
    assert aligner.on_tick(105.0) is False
    assert aligner.on_sample(_BATTERY, -210.0, 110.5) is False
    # Silent 15 s, past its 9 s settle wait: held, and the waiting sample is published.
    assert aligner.on_tick(115.0) is True
    status = aligner.status(115.0)
    assert status.values == {_G: 500.0, _BATTERY: -210.0}
    assert status.stale_sources == ()
    assert status.blocking == ()
    assert status.on_change_sources == ()
    # While held, every battery sample publishes at once.
    assert aligner.on_sample(_BATTERY, -220.0, 116.0) is True
    assert aligner.values == {_G: 500.0, _BATTERY: -220.0}


def test_a_held_source_still_fails_at_its_stale_timeout() -> None:
    """The settle wait does not move the stale timeout: past it the grid blocks gross."""
    aligner = _split_aligner({_G: Role.GRID, _BATTERY: Role.BATTERY})
    aligner.on_sample(_G, 500.0, 100.0, reported=True)
    aligner.on_sample(_BATTERY, -200.0, 100.5, reported=True)
    aligner.on_sample(_BATTERY, -210.0, 110.5)
    assert aligner.on_tick(115.0) is True
    assert aligner.on_tick(120.0) is False
    assert aligner.status(120.0).stale_sources == ()

    # 20.5 s silent, past its 20.4 s timeout: stale, and it gates again as before.
    assert aligner.on_tick(120.5) is True
    status = aligner.status(120.5)
    assert status.stale_sources == (_G,)
    assert _G in status.blocking
    assert aligner.on_sample(_BATTERY, -230.0, 121.0) is False
    # Its next sample ends the failure and gross power is published again.
    assert aligner.on_sample(_G, 520.0, 124.0) is True
    assert aligner.status(124.0).blocking == ()


def test_the_next_sample_of_a_held_source_makes_it_gate_again() -> None:
    """Back inside its rhythm the grid is waited for again: the battery alone waits."""
    aligner = _split_aligner({_G: Role.GRID, _BATTERY: Role.BATTERY})
    aligner.on_sample(_G, 500.0, 100.0, reported=True)
    aligner.on_sample(_BATTERY, -200.0, 100.5, reported=True)
    # Both past their settle wait with nothing new: held, nothing to publish.
    assert aligner.on_tick(115.0) is False
    assert aligner.on_sample(_BATTERY, -210.0, 116.0) is True

    assert aligner.on_sample(_G, 510.0, 117.0) is False
    assert aligner.on_sample(_BATTERY, -220.0, 118.0) is True
    assert aligner.on_sample(_BATTERY, -230.0, 126.0) is False
    assert aligner.on_sample(_G, 520.0, 126.5) is True
    assert aligner.values == {_G: 520.0, _BATTERY: -230.0}


@pytest.mark.parametrize("value_w", [0.0, 150.0])
def test_a_silent_solar_is_held_after_its_settle_wait_and_b1_is_unchanged(
    value_w: float,
) -> None:
    """Gross follows the grid from the solar's settle wait on.

    B1 (P1 D-20 as amended on 2026-12-21) is unchanged: at its timeout a solar silent
    at 0 W is listed as held like an on-change source and never fails; above 0.5 W it
    is stale there.
    """
    aligner = _split_aligner({_G: Role.GRID, _PV: Role.SOLAR})
    aligner.on_sample(_PV, value_w, 100.0, reported=True)
    aligner.on_sample(_G, 500.0, 100.5, reported=True)
    aligner.on_sample(_G, 510.0, 106.5)
    assert aligner.on_tick(115.0) is True
    status = aligner.status(115.0)
    assert status.values == {_G: 510.0, _PV: value_w}
    assert status.on_change_sources == ()
    assert status.stale_sources == ()
    assert aligner.on_sample(_G, 520.0, 118.0) is True

    aligner.on_tick(126.0)
    status = aligner.status(126.0)
    at_zero = value_w == 0.0
    assert (status.on_change_sources == (_PV,)) is at_zero
    assert (status.stale_sources == (_PV,)) is not at_zero
    assert (status.blocking == ()) is at_zero


def test_a_source_with_no_measured_interval_keeps_the_on_change_hold() -> None:
    """F1 unchanged: without a median there is no settle wait; it is held at 45 s."""
    aligner = _split_aligner(
        {_G: Role.GRID, _BATTERY: Role.BATTERY}, {_G: 6.0, _BATTERY: None}
    )
    aligner.on_sample(_BATTERY, 0.0, 100.0, reported=True)
    aligner.on_sample(_G, 500.0, 100.5, reported=True)
    for t in (106.5, 112.5, 118.5, 124.5, 130.5, 136.5):
        assert aligner.on_sample(_G, 500.0, t, reported=True) is False
        assert aligner.on_tick(t + 3.0) is False
    assert aligner.status(139.5).on_change_sources == ()
    aligner.on_sample(_G, 500.0, 142.5, reported=True)
    assert aligner.on_tick(146.0) is True
    status = aligner.status(146.0)
    assert status.on_change_sources == (_BATTERY,)
    assert status.stale_sources == ()


def test_an_aligner_without_a_settle_wait_waits_until_the_timeout() -> None:
    """Built on its own (no settle_wait), the aligner keeps the single timeout."""
    detectors = {_G: ReReportDetector(), _BATTERY: ReReportDetector()}
    for detector in detectors.values():
        detector.mark_re_reporting()
    aligner = SettleAligner(
        {_G: Role.GRID, _BATTERY: Role.BATTERY},
        detectors=detectors,
        stale_after=lambda eid: _SPLIT_TIMEOUT[eid],
    )
    aligner.on_sample(_G, 500.0, 100.0, reported=True)
    aligner.on_sample(_BATTERY, -200.0, 100.5, reported=True)
    aligner.on_sample(_BATTERY, -210.0, 110.5)
    assert aligner.on_tick(115.0) is False
    assert aligner.on_tick(120.5) is True
    assert aligner.status(120.5).stale_sources == (_G,)


# --- P1 D-20 as amended on 2026-12-22 (F2, owner decision; GitHub issue #1 on 0.8.2,
# debug session on-change-settle-stall): a re-reporting battery silent at 0 W (within
# 0.5 W) is held at 0 W at its timeout, like a solar, instead of failing. The on-change
# settle hold is unchanged (owner decision K, 2026-12-23).

_CHARGE = "sensor.battery_charge"
_DISCHARGE = "sensor.battery_discharge"


def _hub_wired(
    roles: dict[str, Role],
    medians: dict[str, float | None],
    re_reporting: tuple[str, ...] = (),
    *,
    publish_rule: str = "now",
    p90s: dict[str, float] | None = None,
    meter_waits: dict[str, float | None] | None = None,
    regular_known: bool = True,
) -> SettleAligner:
    """The aligner as the hub wires it, with the settle wait.

    A source in re_reporting is classed so; with a median it has a settle wait of
    its p90 (median + 0.2 s unless p90s says otherwise) and a timeout of
    max(2.5 x median, 1.5 x p90), as the profiler gives a meter. Every other
    source does not time out and has no settle wait. meter_waits gives the wait
    limit of a meter; regular_known=False leaves every source regular.
    """
    detectors = {eid: ReReportDetector() for eid in roles}
    for eid in re_reporting:
        detectors[eid].mark_re_reporting()

    def times_out(eid: str) -> bool:
        return detectors[eid].re_reporting and medians.get(eid) is not None

    def p90(eid: str) -> float | None:
        if p90s is not None and eid in p90s:
            return p90s[eid]
        median = medians.get(eid)
        return None if median is None else median + 0.2

    def regular(eid: str) -> bool:
        from custom_components.powerguesser.engine.intervals import regular_gaps

        return regular_gaps(medians.get(eid), p90(eid))

    return SettleAligner(
        roles,
        detectors=detectors,
        stale_after=lambda eid: (
            max(2.5 * medians[eid], 1.5 * p90(eid))  # type: ignore[operator]
            if times_out(eid)
            else STALE_AFTER_S
        ),
        profiled_interval=lambda eid: medians.get(eid),
        settle_wait=lambda eid: p90(eid) if times_out(eid) else None,
        publish_rule=publish_rule,
        meter_wait=None if meter_waits is None else meter_waits.get,
        regular=regular if regular_known else None,
    )


@pytest.mark.parametrize(
    ("value_w", "held"),
    [
        pytest.param(0.0, True, id="0W"),
        pytest.param(0.5, True, id="0.5W"),
        pytest.param(-0.5, True, id="minus-0.5W"),
        pytest.param(0.6, True, id="0.6W"),
        pytest.param(1.0, True, id="1W-gap1"),
        pytest.param(2.0, True, id="2W"),
        pytest.param(5.0, True, id="5W"),
        pytest.param(-5.0, True, id="minus-5W"),
        pytest.param(5.1, False, id="5.1W"),
        pytest.param(-5.1, False, id="minus-5.1W"),
        pytest.param(-300.0, False, id="minus-300W"),
    ],
)
def test_a_battery_silent_at_zero_watts_is_held_at_its_timeout(
    value_w: float, held: bool
) -> None:
    """F2: the charge channel silent at 0 W while the battery discharges (gaps 2-5).

    It re-reports (a 10 s median, 25 s timeout) and is held at its last value at its
    timeout instead of failing, so gross power stays available. Since 26.2 D-12 the
    battery's band is 5 W either way (an inverter at rest shows a few watts and stops
    writing: GitHub #1, the discharge of gap 1 at 1 W); beyond it it still fails.
    """
    aligner = _hub_wired(
        {_G: Role.GRID, _CHARGE: Role.BATTERY, _DISCHARGE: Role.BATTERY},
        {_G: 10.0, _CHARGE: 10.0, _DISCHARGE: 10.0},
        re_reporting=(_G, _CHARGE, _DISCHARGE),
    )
    aligner.on_sample(_CHARGE, value_w, 100.0, reported=True)
    aligner.on_sample(_G, 500.0, 100.01, reported=True)
    aligner.on_sample(_DISCHARGE, 551.0, 100.02, reported=True)
    for t in (110.0, 120.0):
        aligner.on_sample(_G, 500.0, t + 0.01, reported=True)
        aligner.on_sample(_DISCHARGE, 551.0, t + 0.02, reported=True)
    aligner.on_tick(125.0)
    assert aligner.status(125.0).stale_sources == ()
    assert aligner.on_tick(126.0) is not held
    status = aligner.status(126.0)
    assert (status.on_change_sources == (_CHARGE,)) is held
    assert (status.stale_sources == (_CHARGE,)) is not held
    assert (status.blocking == ()) is held
    if held:
        for n in range(1, 360):
            t = 120.0 + 10.0 * n
            aligner.on_sample(_G, 500.0, t + 0.01, reported=True)
            assert aligner.on_sample(_DISCHARGE, 551.0 + n, t + 0.02) is True
            aligner.on_tick(t + 5.0)
            status = aligner.status(t + 5.0)
            assert status.blocking == ()
            assert status.values[_CHARGE] == value_w


@pytest.mark.parametrize(
    ("role", "value_w", "held"),
    [
        pytest.param(Role.SOLAR, 0.5, True, id="solar-0.5W"),
        pytest.param(Role.SOLAR, 0.6, False, id="solar-0.6W"),
        pytest.param(Role.SOLAR, 2.0, False, id="solar-2W"),
        pytest.param(Role.BATTERY, 2.0, True, id="battery-2W"),
        pytest.param(Role.GRID, 0.0, False, id="grid-0W"),
    ],
)
def test_the_band_in_which_a_silent_source_is_held_depends_on_its_role(
    role: Role, value_w: float, held: bool
) -> None:
    """26.2 D-12: 5 W for a battery, 0.5 W for solar, none for a meter."""
    aligner = _re_reporting_aligner({_PV: Role.SOLAR, _BATTERY: role})
    aligner.on_sample(_BATTERY, value_w, 100.0, reported=True)
    aligner.on_sample(_PV, 1500.0, 100.0, reported=True)
    aligner.on_sample(_PV, 1500.0, 120.0, reported=True)
    aligner.on_tick(126.0)
    status = aligner.status(126.0)
    assert (_BATTERY in status.on_change_sources) is held
    assert (_BATTERY in status.stale_sources) is not held
    assert (status.blocking == ()) is held


def test_a_held_idle_battery_that_becomes_unavailable_blocks_at_once() -> None:
    """26.2 D-12: the hold is for a silent value, not for an unavailable battery; its
    next value makes it waited for again."""
    aligner = _re_reporting_aligner({_G: Role.GRID, _BATTERY: Role.BATTERY})
    aligner.on_sample(_BATTERY, 2.0, 100.0, reported=True)
    aligner.on_sample(_G, 300.0, 100.0)
    aligner.on_sample(_G, 301.0, 120.0)
    assert aligner.on_tick(126.0) is True
    assert aligner.status(126.0).on_change_sources == (_BATTERY,)

    assert aligner.on_sample(_BATTERY, None, 130.0) is True
    assert _BATTERY in aligner.status(130.0).blocking

    aligner.on_sample(_BATTERY, 2.0, 140.0)
    assert aligner.status(140.0).blocking == ()
    assert aligner.status(140.0).on_change_sources == ()
    assert aligner.on_sample(_G, 302.0, 141.0) is True
    assert aligner.on_sample(_G, 303.0, 151.0) is False


def test_the_next_write_of_a_held_battery_makes_it_gate_again() -> None:
    """Held at 0 W like a solar until it writes; then it times out as before."""
    aligner = _hub_wired(
        {_G: Role.GRID, _BATTERY: Role.BATTERY},
        {_G: 10.0, _BATTERY: 10.0},
        re_reporting=(_G, _BATTERY),
    )
    aligner.on_sample(_BATTERY, 0.0, 100.0, reported=True)
    for t in (100.01, 110.01, 120.01):
        aligner.on_sample(_G, 500.0, t, reported=True)
    aligner.on_tick(126.0)
    assert aligner.status(126.0).on_change_sources == (_BATTERY,)

    assert aligner.on_sample(_BATTERY, -400.0, 130.0) is False
    assert aligner.status(130.0).on_change_sources == ()
    assert aligner.on_sample(_G, 500.0, 130.01, reported=True) is True
    for t in (140.01, 150.01):
        aligner.on_sample(_G, 500.0, t, reported=True)
    # Silent at -400 W past its 25 s timeout: stale and blocking.
    assert aligner.on_tick(156.0) is True
    status = aligner.status(156.0)
    assert status.stale_sources == (_BATTERY,)
    assert _BATTERY in status.blocking


# --- DET-15: the publish rules q1 and q2 (26.2 D-03, D-04) ------------------
#
# Under q1 and q2 a settled set is published 0.5 s after the last gross write, at
# most 2 s after it was complete. The hub's timer and the mirror fire that moment;
# _Driver does it here.

_HOME = "sensor.home"
_G2 = "sensor.grid_b_power"
_BAT_A = "sensor.battery_charge"
_BAT_B = "sensor.battery_discharge"
RULES = ["q1"]


class _Driver:
    """Fires release_deadline before each tick and write, as the hub timer does."""

    def __init__(self, aligner: SettleAligner) -> None:
        self.aligner = aligner
        # (moment, sample time stamp, values, blocking sources)
        self.pubs: list[tuple[float, float, dict[str, float], tuple[str, ...]]] = []

    def _record(self, at: float) -> None:
        status = self.aligner.status(at)
        self.pubs.append((at, status.emit_ts, dict(status.values), status.blocking))

    def until(self, t: float) -> None:
        while (deadline := self.aligner.release_deadline) is not None and deadline <= t:
            if self.aligner.on_deadline(deadline):
                self._record(deadline)

    def write(
        self, t: float, entity_id: str, w: float | None, *, reported: bool = False
    ) -> None:
        self.until(t)
        if self.aligner.on_sample(entity_id, w, t, reported=reported):
            self._record(t)

    def tick(self, t: float) -> None:
        self.until(t)
        if self.aligner.on_tick(t):
            self._record(t)

    @property
    def times(self) -> list[float]:
        return [round(pub[0], 6) for pub in self.pubs]

    @property
    def stamps(self) -> list[float]:
        return [round(pub[1], 6) for pub in self.pubs]


def _three_sources(rule: str) -> _Driver:
    """Grid, solar and battery, all re-reporting and regular at 10 s."""
    roles = {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY}
    medians = {eid: 10.0 for eid in roles}
    return _Driver(
        _hub_wired(roles, medians, re_reporting=tuple(roles), publish_rule=rule)
    )


def test_the_publish_rule_is_checked() -> None:
    """The two rules are accepted; anything else is named in the error."""
    for rule in ("now", "q1"):
        SettleAligner({}, publish_rule=rule)
    with pytest.raises(ValueError, match="later"):
        SettleAligner({}, publish_rule="later")


def test_rule_now_never_sets_a_deadline() -> None:
    """Under "now" nothing waits: no write and no tick leaves a deadline."""
    roles = {_G: Role.GRID, _BATTERY: Role.BATTERY}
    aligner = _hub_wired(
        roles, {_G: 10.0, _BATTERY: 10.0}, re_reporting=(_G,), meter_waits={_G: 10.7}
    )
    events = [(100.0, _G, 500.0), (100.0, _BATTERY, -100.0), (110.0, _BATTERY, None)]
    for ts, entity_id, w in events:
        aligner.on_sample(entity_id, w, ts)
        assert aligner.release_deadline is None
        assert aligner.settling is False
    for now in (120.0, 160.0, 220.0):
        aligner.on_tick(now)
        assert aligner.release_deadline is None
    assert aligner.release_pending() is False


@pytest.mark.parametrize("rule", RULES)
def test_a_publish_waits_for_half_a_second_of_quiet(rule: str) -> None:
    """Three writes 5 ms apart: one publish 0.5 s after the last, stamped with it."""
    driver = _three_sources(rule)
    for offset, entity_id in ((0.0, _G), (0.005, _S), (0.01, _BATTERY)):
        driver.write(100.0 + offset, entity_id, 500.0)
    driver.until(100.50)
    assert driver.pubs == []
    driver.until(100.52)
    assert driver.times == [100.51]
    assert driver.stamps == [100.01]


@pytest.mark.parametrize("rule", RULES)
def test_a_further_write_moves_the_publish(rule: str) -> None:
    """A write 0.3 s after the last one moves the publish to 0.5 s after it."""
    driver = _three_sources(rule)
    for entity_id in (_G, _S, _BATTERY):
        driver.write(100.0, entity_id, 500.0)
    driver.write(100.3, _S, 600.0)
    driver.until(120.0)
    assert driver.times == [100.8]
    assert driver.pubs[0][2][_S] == 600.0


@pytest.mark.parametrize("rule", RULES)
def test_a_write_at_the_deadline_comes_after_the_publish(rule: str) -> None:
    """The deadline goes first on a tie, so the write is not in that publish."""
    driver = _three_sources(rule)
    for entity_id in (_G, _S, _BATTERY):
        driver.write(100.0, entity_id, 500.0)
    driver.write(100.5, _S, 600.0)
    assert driver.times == [100.5]
    assert driver.pubs[0][2][_S] == 500.0


@pytest.mark.parametrize("rule", RULES)
def test_a_source_that_never_pauses_is_published_2_s_after_the_set_was_complete(
    rule: str,
) -> None:
    """The cap: writes every 0.3 s without end do not hold gross back."""
    driver = _Driver(
        _hub_wired({_G: Role.GRID}, {_G: 10.0}, re_reporting=(_G,), publish_rule=rule)
    )
    for n in range(15):
        driver.write(100.0 + 0.3 * n, _G, 500.0 + n)
    assert driver.times[:2] == [102.0, 104.1]


def _capped_sample(rule: str) -> _Driver:
    """Grid and battery awaited; a battery sample that runs over the 2 s cap.

    Built without profiled_interval, else the closer-sample wait hides a stale
    fresh flag.
    """
    detectors = {_G: ReReportDetector(), _BATTERY: ReReportDetector()}
    for detector in detectors.values():
        detector.mark_re_reporting()
    driver = _Driver(
        SettleAligner(
            {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY},
            detectors=detectors,
            publish_rule=rule,
        )
    )
    driver.write(100.0, _G, 500.0)
    driver.write(100.0, _BATTERY, 100.0)
    driver.write(100.3, _S, 50.0)
    for n in range(5):
        driver.write(100.6 + 0.3 * n, _BATTERY, 100.0, reported=True)
    return driver


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize("value", [200.0, 100.0], ids=["changed", "unchanged"])
def test_what_a_source_writes_after_the_cap_does_not_count_for_the_next_poll(
    rule: str, value: float
) -> None:
    """D-35: samples, not writes. A changed value is published once more, not lost."""
    driver = _capped_sample(rule)
    driver.write(102.1, _BATTERY, value, reported=value == 100.0)
    driver.write(102.4, _BATTERY, value, reported=True)
    driver.write(110.0, _G, 600.0)
    # Under q2 the next poll has to write inside one group to complete at all.
    second = 110.8 if rule == "q1" else 110.4
    driver.write(second, _BATTERY, 300.0)
    driver.until(120.0)

    follow_up = [102.9] if value == 200.0 else []
    assert driver.times == [102.0, *follow_up, round(second + 0.5, 6)]
    assert driver.stamps == [101.8, *([102.4] if follow_up else []), second]
    if follow_up:
        assert driver.pubs[1][2][_BATTERY] == 200.0
    assert driver.pubs[-1][2][_G] == 600.0
    assert driver.pubs[-1][2][_BATTERY] == 300.0


@pytest.mark.parametrize("rule", RULES)
def test_a_new_sample_does_not_delay_the_follow_up(rule: str) -> None:
    """The grid's new sample and the battery's late value go out together."""
    driver = _capped_sample(rule)
    driver.write(102.1, _BATTERY, 200.0)
    driver.write(102.3, _G, 600.0)
    driver.until(105.0)

    assert driver.times == [102.0, 102.8]
    assert driver.pubs[1][2][_G] == 600.0
    assert driver.pubs[1][2][_BATTERY] == 200.0


def _meter_and_battery(
    rule: str,
    *,
    role: Role = Role.GRID,
    meter: str = _G,
    wait_s: float | None = 10.7,
    median_s: float | None = 10.0,
) -> _Driver:
    """An on-change meter beside a regular battery; both write at 100 s."""
    driver = _Driver(
        _hub_wired(
            {meter: role, _BATTERY: Role.BATTERY},
            {meter: median_s, _BATTERY: 10.0},
            re_reporting=(_BATTERY,),
            publish_rule=rule,
            meter_waits={meter: wait_s},
        )
    )
    driver.write(100.0, meter, 500.0)
    driver.write(100.0, _BATTERY, -100.0)
    driver.until(101.0)
    return driver


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize(
    ("role", "meter"),
    [(Role.GRID, _G), (Role.HOME, _HOME)],
    ids=["grid", "home"],
)
def test_a_silent_on_change_meter_is_waited_for_until_its_limit(
    rule: str, role: Role, meter: str
) -> None:
    """Both meter roles: published at the last write plus p90 + 0.5 s, not before."""
    driver = _meter_and_battery(rule, role=role, meter=meter)
    driver.write(110.0, _BATTERY, -200.0)
    assert driver.aligner.release_deadline == pytest.approx(110.7)
    assert driver.aligner.settling is False
    driver.until(120.0)

    assert driver.times == [100.5, 110.7]
    assert driver.stamps == [100.0, 110.0]


@pytest.mark.parametrize("rule", RULES)
def test_a_meter_write_moves_the_deadline_earlier(rule: str) -> None:
    """The meter writes at +10.1 s: one publish with both new values at +10.6 s."""
    driver = _meter_and_battery(rule)
    driver.write(110.0, _BATTERY, -200.0)
    driver.write(110.1, _G, 600.0)
    assert driver.aligner.release_deadline == pytest.approx(110.6)
    assert driver.aligner.settling is True
    driver.until(120.0)

    assert driver.times == [100.5, 110.6]
    assert driver.pubs[1][2] == {_G: 600.0, _BATTERY: -200.0}


@pytest.mark.parametrize("rule", RULES)
def test_a_meter_without_a_wait_limit_is_not_waited_for(rule: str) -> None:
    """No published median, no limit: the battery is published after the quiet time."""
    driver = _meter_and_battery(rule, wait_s=None, median_s=None)
    driver.write(110.0, _BATTERY, -200.0)
    driver.until(120.0)
    assert driver.times == [100.5, 110.5]


def test_the_wait_for_a_meter_ends_at_its_limit_of_45_s() -> None:
    """A meter with a p90 of 120 s has a limit of 45 s (the profiler's cap)."""
    driver = _meter_and_battery("q1", wait_s=45.0)
    for n in range(1, 4):
        driver.write(100.0 + 10.0 * n, _BATTERY, -100.0 - n)
    driver.until(144.9)
    assert driver.times == [100.5]
    driver.until(145.0)
    assert driver.times == [100.5, 145.0]


@pytest.mark.parametrize("rule", RULES)
def test_two_grid_meters_are_each_waited_for_by_their_own_limit(rule: str) -> None:
    """One meter has written; the other is waited for by its own, longer limit."""
    driver = _Driver(
        _hub_wired(
            {_G: Role.GRID, _G2: Role.GRID, _BATTERY: Role.BATTERY},
            {_G: 10.0, _G2: 20.0, _BATTERY: 10.0},
            re_reporting=(_BATTERY,),
            publish_rule=rule,
            meter_waits={_G: 10.7, _G2: 20.5},
        )
    )
    for entity_id in (_G, _G2, _BATTERY):
        driver.write(100.0, entity_id, 500.0)
    driver.write(110.0, _BATTERY, -200.0)
    assert driver.aligner.release_deadline == pytest.approx(120.5)
    driver.write(110.1, _G, 600.0)
    assert driver.aligner.release_deadline == pytest.approx(120.5)
    driver.until(130.0)
    assert driver.times == [100.5, 120.5]


@pytest.mark.parametrize("rule", RULES)
def test_an_on_change_solar_or_battery_is_waited_for_until_its_limit(rule: str) -> None:
    """Like a meter, until its own limit (D-03 as amended on 2026-12-26)."""
    roles = {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY}
    driver = _Driver(
        _hub_wired(
            roles,
            {eid: 10.0 for eid in roles},
            re_reporting=(_G,),
            publish_rule=rule,
            meter_waits={eid: 10.7 for eid in roles},
        )
    )
    for entity_id in roles:
        driver.write(100.0, entity_id, 500.0)
    driver.write(110.0, _G, 600.0)
    driver.until(120.0)
    assert driver.times == [100.5, 110.7]


_IDLE_ROLES = {
    _G: Role.GRID,
    _S: Role.SOLAR,
    _BAT_A: Role.BATTERY,
    _BAT_B: Role.BATTERY,
}
_IDLE_MEDIANS = {_G: 10.0, _S: 10.0, _BAT_A: 10.5, _BAT_B: 10.0}
_IDLE_P90S = {_G: 10.5, _S: 10.5, _BAT_A: 50.0, _BAT_B: 200.0}


def _idle(rule: str, *, regular_known: bool = True) -> _Driver:
    """Grid and solar regular; two batteries with irregular gaps (invented figures)."""
    return _Driver(
        _hub_wired(
            _IDLE_ROLES,
            _IDLE_MEDIANS,
            re_reporting=tuple(_IDLE_ROLES),
            publish_rule=rule,
            p90s=_IDLE_P90S,
            meter_waits={_G: 11.0},
            regular_known=regular_known,
        )
    )


def _idle_polls(driver: _Driver, polls: int, bat_a_w: float = 0.0) -> None:
    """The batteries write once; grid and solar write at every 10 s poll."""
    for n in range(polls):
        start = 100.0 + 10.0 * n
        driver.write(start, _G, 500.0 + n)
        driver.write(start + 0.003, _S, 800.0 + n)
        if n == 0:
            driver.write(start + 0.005, _BAT_A, bat_a_w, reported=True)
            driver.write(start + 0.007, _BAT_B, 0.0, reported=True)
        driver.tick(start + 4.0)


@pytest.mark.parametrize("rule", RULES)
def test_idling_irregular_batteries_are_not_waited_for(rule: str) -> None:
    """D-03 (2026-12-25): every meter reading is published 0.5 s after solar's write."""
    driver = _idle(rule)
    _idle_polls(driver, 30)
    after_solar = [round(100.0 + 10.0 * n + 0.503, 6) for n in range(1, 30)]
    assert driver.times[1:] == after_solar

    # Were they counted as regular, every reading would wait half a poll for them,
    # until the slower one is held after 200 s.
    control = _idle(rule, regular_known=False)
    _idle_polls(control, 30)
    half_a_poll = [round(100.0 + 10.0 * n + 5.0, 6) for n in range(1, 20)]
    assert control.times[1:20] == half_a_poll


@pytest.mark.parametrize("rule", RULES)
def test_a_write_of_an_irregular_source_goes_into_this_publish_or_the_next(
    rule: str,
) -> None:
    """5 ms after the grid it is in that publish; 3 s after the poll in the next."""
    driver = _idle(rule)
    _idle_polls(driver, 2)
    driver.write(120.0, _G, 700.0)
    driver.write(120.003, _S, 850.0)
    driver.write(120.005, _BAT_A, 5.0)
    driver.write(123.0, _BAT_A, 7.0)
    driver.write(130.0, _G, 800.0)
    driver.write(130.003, _S, 900.0)
    driver.until(135.0)

    assert driver.times[-3:] == [110.503, 120.505, 130.503]
    assert driver.pubs[-2][2][_BAT_A] == 5.0
    assert driver.pubs[-1][2][_BAT_A] == 7.0


@pytest.mark.parametrize("rule", RULES)
def test_an_irregular_source_silent_at_zero_watts_past_its_timeout_is_held(
    rule: str,
) -> None:
    """Held within its band: gross goes on with every poll."""
    driver = _idle(rule)
    _idle_polls(driver, 12)
    assert driver.times[-3:] == [190.503, 200.503, 210.503]
    assert all(not pub[3] for pub in driver.pubs)


@pytest.mark.parametrize("rule", RULES)
def test_an_irregular_source_past_its_timeout_blocks_until_it_writes(rule: str) -> None:
    """At 20 W it is stale at the tick; after its write gross comes back at once."""
    driver = _idle(rule)
    _idle_polls(driver, 12, bat_a_w=20.0)
    # Its 75 s timeout: published unavailable at the tick, then nothing.
    assert driver.pubs[-1][0] == pytest.approx(184.0)
    assert driver.pubs[-1][3] == (_BAT_A,)
    count = len(driver.pubs)
    driver.write(220.0, _G, 600.0)
    driver.write(220.003, _S, 900.0)
    driver.write(220.005, _BAT_A, 20.0, reported=True)
    driver.until(225.0)
    assert len(driver.pubs) == count + 1
    assert driver.pubs[-1][0] == pytest.approx(220.505)
    assert driver.pubs[-1][3] == ()


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize("becomes_regular", [True, False], ids=["regular", "irregular"])
def test_a_change_of_regularity_while_a_publish_is_pending_changes_nothing(
    rule: str, becomes_regular: bool
) -> None:
    """It is asked at every look: the source that writes is fresh either way."""
    regular = {_G: True, _BATTERY: not becomes_regular}
    detectors = {eid: ReReportDetector() for eid in regular}
    for detector in detectors.values():
        detector.mark_re_reporting()
    driver = _Driver(
        SettleAligner(
            {_G: Role.GRID, _BATTERY: Role.BATTERY},
            detectors=detectors,
            publish_rule=rule,
            meter_wait=lambda eid: 10.7,
            regular=regular.__getitem__,
        )
    )
    # The meter writes first, so under either regularity the look after the
    # battery's own write finds both fresh.
    driver.write(100.0, _BATTERY, 100.0)
    regular[_BATTERY] = becomes_regular
    driver.write(100.01, _G, 500.0)
    driver.until(110.0)
    assert driver.times == [100.51]
    assert driver.pubs[0][2] == {_G: 500.0, _BATTERY: 100.0}


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize(
    ("p90_s", "wait_s", "published_at"),
    [(200.0, 45.0, 145.0), (20.0, 20.5, 120.5)],
    ids=["p90-200", "p90-20"],
)
def test_an_irregular_meter_is_waited_for_by_its_limit(
    rule: str, p90_s: float, wait_s: float, published_at: float
) -> None:
    """D-03: a re-reporting meter with irregular gaps is waited for, at most 45 s."""
    driver = _Driver(
        _hub_wired(
            {_G: Role.GRID, _BATTERY: Role.BATTERY},
            {_G: 10.0, _BATTERY: 10.0},
            re_reporting=(_G, _BATTERY),
            publish_rule=rule,
            p90s={_G: p90_s},
            meter_waits={_G: wait_s},
        )
    )
    driver.write(100.0, _G, 500.0)
    driver.write(100.0, _BATTERY, -100.0)
    for n in range(1, int((published_at - 100.0) // 10.0) + 1):
        driver.write(100.0 + 10.0 * n, _BATTERY, -100.0 - n)
    driver.until(published_at + 1.0)
    assert driver.times == [100.5, published_at]


@pytest.mark.parametrize("rule", RULES)
def test_a_tick_past_an_irregular_meters_p90_holds_it(rule: str) -> None:
    """The first tick after 20 s publishes what waits, before the 20.5 s limit."""
    driver = _Driver(
        _hub_wired(
            {_G: Role.GRID, _BATTERY: Role.BATTERY},
            {_G: 10.0, _BATTERY: 10.0},
            re_reporting=(_G, _BATTERY),
            publish_rule=rule,
            p90s={_G: 20.0},
            meter_waits={_G: 20.5},
        )
    )
    driver.write(100.0, _G, 500.0)
    driver.write(100.0, _BATTERY, -100.0)
    driver.write(110.0, _BATTERY, -200.0)
    driver.tick(120.2)
    assert driver.times == [100.5, 120.2]


def _grid_and_battery(rule: str, battery_w: float) -> _Driver:
    """Both re-reporting at 10 s (settle wait 10.2 s, timeout 25 s), written at 100 s."""
    driver = _Driver(
        _hub_wired(
            {_G: Role.GRID, _BATTERY: Role.BATTERY},
            {_G: 10.0, _BATTERY: 10.0},
            re_reporting=(_G, _BATTERY),
            publish_rule=rule,
        )
    )
    driver.write(100.0, _G, 500.0)
    driver.write(100.0, _BATTERY, battery_w)
    driver.until(101.0)
    return driver


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize("battery_w", [0.0, -100.0], ids=["0W", "held"])
def test_a_held_source_is_not_waited_for(rule: str, battery_w: float) -> None:
    """Past its settle wait (and at 0 W past its timeout) the meter goes alone."""
    driver = _grid_and_battery(rule, battery_w)
    driver.tick(112.0)
    driver.write(113.0, _G, 501.0)
    driver.until(120.0)
    assert driver.times == [100.5, 113.5]
    if battery_w == 0.0:
        # Past its 25 s timeout it is held at 0 W.
        driver.tick(132.0)
        driver.write(133.0, _G, 502.0)
        driver.until(140.0)
        assert driver.times[-1] == 133.5
    assert all(not pub[3] for pub in driver.pubs)


@pytest.mark.parametrize("rule", RULES)
def test_a_stale_source_is_waited_for(rule: str) -> None:
    """Newly stale publishes at once; then nothing until the source writes."""
    driver = _grid_and_battery(rule, -100.0)
    driver.write(110.0, _G, 600.0)
    driver.write(120.0, _G, 700.0)
    driver.tick(126.0)
    assert driver.times[-1] == 126.0
    assert driver.pubs[-1][3] == (_BATTERY,)
    assert driver.aligner.release_deadline is None
    count = len(driver.pubs)
    driver.write(130.0, _G, 800.0)
    driver.tick(134.0)
    driver.until(139.0)
    assert len(driver.pubs) == count


@pytest.mark.parametrize("rule", RULES)
def test_an_unavailable_write_publishes_at_once_and_clears_the_deadline(
    rule: str,
) -> None:
    """No later publish is stamped earlier than the unavailable one."""
    driver = _grid_and_battery(rule, -100.0)
    driver.write(110.0, _G, 600.0)
    driver.write(110.0, _BATTERY, -200.0)
    assert driver.aligner.release_deadline == pytest.approx(110.5)
    driver.write(110.2, _BATTERY, None)
    assert driver.times[-1] == 110.2
    assert driver.aligner.release_deadline is None
    assert driver.aligner.settling is False
    # Inside one write group of the unavailable write, so q2 completes too.
    driver.write(110.6, _G, 700.0)
    driver.until(120.0)
    assert driver.times[-1] == 111.1
    assert driver.stamps == sorted(driver.stamps)
    assert driver.stamps[-1] >= 110.2


@pytest.mark.parametrize("rule", RULES)
def test_an_unavailable_solar_followed_only_by_ticks_raises_nothing(rule: str) -> None:
    """The ticks after an unavailable write work on a source that never had a value."""
    driver = _Driver(
        _hub_wired(
            {_G: Role.GRID, _S: Role.SOLAR},
            {_G: 10.0, _S: 10.0},
            re_reporting=(_G,),
            publish_rule=rule,
        )
    )
    driver.write(100.0, _S, None)
    for n in range(1, 10):
        driver.tick(100.0 + 10.0 * n)
    assert driver.pubs[0][0] == 100.0
    assert driver.stamps == sorted(driver.stamps)


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize(
    ("tick_ts", "from_tick"), [(111.0, True), (110.3, False)], ids=["quiet", "early"]
)
def test_a_tick_that_completes_the_set(
    rule: str, tick_ts: float, from_tick: bool
) -> None:
    """It publishes in that tick when the quiet time is over, else sets the deadline."""
    driver = _grid_and_battery(rule, -100.0)
    driver.write(110.0, _G, 600.0)
    # Else the battery is waited for until half a poll after the meter's write.
    assert driver.aligner.release_deadline == pytest.approx(115.0)
    released = driver.aligner.on_tick(tick_ts)
    assert released is from_tick
    expected = None if from_tick else pytest.approx(110.5)
    assert driver.aligner.release_deadline == expected


def test_the_closer_sample_wait_holds_under_q1() -> None:
    """A1: a source older than half its interval is waited for once."""
    driver = _grid_and_battery("q1", -100.0)
    driver.write(103.0, _BATTERY, -150.0)
    driver.write(110.0, _G, 600.0)
    driver.until(112.0)
    assert driver.times == [100.5]
    driver.write(113.0, _BATTERY, -200.0)
    driver.until(120.0)
    assert driver.times == [100.5, 113.5]


@pytest.mark.parametrize("rule", RULES)
def test_release_pending_publishes_a_complete_set_without_waiting(rule: str) -> None:
    """For the seed at a rebuild: a complete set goes out at once, an open one not."""
    driver = _grid_and_battery(rule, -100.0)
    driver.write(110.0, _G, 600.0)
    assert driver.aligner.release_pending() is False
    driver.write(110.0, _BATTERY, -200.0)
    assert driver.aligner.settling is True
    assert driver.aligner.release_pending() is True
    assert driver.aligner.emit_ts == 110.0
    assert driver.aligner.release_deadline is None
    assert driver.aligner.settling is False


@pytest.mark.parametrize("rule", RULES)
def test_time_stamps_below_zero_are_ordinary_time_stamps(rule: str) -> None:
    """A replay can count from a moment in the middle of its data."""
    driver = _Driver(
        _hub_wired(
            {_G: Role.GRID, _BATTERY: Role.BATTERY},
            {_G: 10.0, _BATTERY: 10.0},
            re_reporting=(_G, _BATTERY),
            publish_rule=rule,
        )
    )
    driver.write(-178.85, _BATTERY, -100.0)
    driver.write(-178.83, _G, 500.0)
    driver.until(0.0)
    assert driver.times == [-178.33]
    assert driver.stamps == [-178.83]


@pytest.mark.parametrize("rule", RULES)
def test_an_unavailable_solar_written_again_waits_for_the_poll(rule: str) -> None:
    """The change to unavailable publishes at once; a further write of it does not.

    Else a publish goes out in the middle of the poll, with the new grid value
    beside the old battery value (invented: gross is 900 W before and after).
    """
    driver = _three_sources(rule)
    driver.write(100.0, _G, 1000.0)
    driver.write(100.005, _S, 0.0)
    driver.write(100.01, _BATTERY, -100.0)
    driver.write(105.0, _S, None)
    assert driver.times == [100.51, 105.0]
    driver.write(110.0, _G, 1000.0, reported=True)
    driver.write(110.005, _S, None, reported=True)
    driver.write(110.01, _BATTERY, -100.0, reported=True)
    driver.until(111.0)
    count = len(driver.pubs)
    driver.write(120.0, _G, 3000.0)
    driver.write(120.005, _S, None, reported=True)
    driver.write(120.01, _BATTERY, -2100.0)
    driver.until(125.0)

    assert driver.times[count:] == [120.51]
    assert driver.pubs[-1][2] == {_G: 3000.0, _S: 0.0, _BATTERY: -2100.0}
    assert driver.pubs[-1][3] == ()


@pytest.mark.parametrize("rule", RULES)
@pytest.mark.parametrize("entity_id", [_G, _BATTERY], ids=["grid", "battery"])
def test_an_unavailable_grid_or_battery_written_again_publishes_at_once(
    rule: str, entity_id: str
) -> None:
    """For a source whose loss takes gross away nothing changes."""
    driver = _three_sources(rule)
    for eid in (_G, _S, _BATTERY):
        driver.write(100.0, eid, 500.0)
    driver.write(105.0, entity_id, None)
    driver.write(115.0, entity_id, None, reported=True)
    assert driver.times == [100.5, 105.0, 115.0]


# --- P1 D-20: an unavailable solar source counts as 0 W and takes no gross power
# away, however long it is gone. A grid or battery source that is lost does.


@pytest.mark.parametrize("rule", ["now", "q1"])
def test_an_unavailable_solar_never_times_out(rule: str) -> None:
    """Eight hours without the solar source: one publish per poll, solar at 0 W."""
    driver = _three_sources(rule)
    aligner = driver.aligner
    driver.write(100.0, _G, 1000.0)
    driver.write(100.005, _S, 500.0)
    driver.write(100.01, _BATTERY, -100.0)
    driver.write(105.0, _S, None)
    assert driver.pubs[-1][0] == 105.0
    assert driver.pubs[-1][3] == ()
    for n in range(11, 11 + 2880):
        count = len(driver.pubs)
        grid_w = 1000.0 + n
        driver.write(10.0 * n, _G, grid_w)
        driver.write(10.0 * n + 0.01, _BATTERY, -100.0)
        driver.tick(10.0 * n + 5.0)
        status = aligner.status(10.0 * n + 5.0)
        assert status.blocking == (), f"tick at {10 * n + 5} s"
        assert status.stale_sources == ()
        assert status.solar_unavailable == (_S,)
        if 10 * n + 5 >= 135:
            assert status.on_change_sources == (_S,)
        if 10 * n > 135:
            assert [pub[2] for pub in driver.pubs[count:]] == [
                {_G: grid_w, _S: 0.0, _BATTERY: -100.0}
            ]
    assert all(pub[3] == () for pub in driver.pubs)


def test_a_solar_that_timed_out_and_then_turns_unavailable_no_longer_blocks() -> None:
    """Lost after its timeout: gross is back at once and stays; then as before."""
    driver = _three_sources("q1")
    aligner = driver.aligner
    driver.write(100.0, _G, 1000.0)
    driver.write(100.005, _S, 500.0)
    driver.write(100.01, _BATTERY, -100.0)
    for t in (110.0, 120.0, 130.0):
        driver.write(t, _G, 1000.0 + t)
        driver.write(t + 0.01, _BATTERY, -100.0)
        driver.tick(t + 5.0)
    assert aligner.status(135.0).blocking == (_S,)

    driver.write(137.0, _S, None)
    assert driver.pubs[-1][0] == 137.0
    assert driver.pubs[-1][3] == ()
    for n in range(14, 14 + 360):
        driver.write(10.0 * n, _G, 1000.0 + n)
        driver.write(10.0 * n + 0.01, _BATTERY, -100.0)
        driver.tick(10.0 * n + 5.0)
        status = aligner.status(10.0 * n + 5.0)
        assert status.blocking == (), f"tick at {10 * n + 5} s"
        assert status.stale_sources == ()

    # Back between grid and battery of a poll: it is waited for in that poll.
    back = 3740.0
    count = len(driver.pubs)
    driver.write(back, _G, 800.0)
    driver.write(back + 0.005, _S, 200.0)
    driver.write(back + 0.01, _BATTERY, -100.0)
    driver.until(back + 4.0)
    assert driver.times[count:] == [back + 0.51]
    assert driver.pubs[-1][2] == {_G: 800.0, _S: 200.0, _BATTERY: -100.0}
    driver.tick(back + 5.0)

    # An ordinary source again: a poll without it waits for the next tick.
    count = len(driver.pubs)
    driver.write(back + 10.0, _G, 810.0)
    driver.write(back + 10.01, _BATTERY, -100.0)
    driver.until(back + 14.0)
    assert len(driver.pubs) == count
    driver.tick(back + 15.0)
    assert len(driver.pubs) == count + 1
    assert aligner.status(back + 15.0).blocking == ()

    # Silent at 200 W past its 25 s: stale and blocking.
    for t in (back + 20.0, back + 30.0):
        driver.write(t, _G, 820.0)
        driver.write(t + 0.01, _BATTERY, -100.0)
        driver.tick(t + 5.0)
        assert aligner.status(t + 5.0).blocking == (() if t == back + 20.0 else (_S,))
    assert aligner.status(back + 35.0).stale_sources == (_S,)


def test_only_the_lost_one_of_two_solars_counts_as_zero() -> None:
    """The other solar source keeps its value and its timeout."""
    second = "sensor.solar_power"
    roles = {_G: Role.GRID, _S: Role.SOLAR, second: Role.SOLAR}
    driver = _Driver(
        _hub_wired(
            roles,
            {eid: 10.0 for eid in roles},
            re_reporting=tuple(roles),
            publish_rule="q1",
        )
    )
    aligner = driver.aligner
    driver.write(100.0, _G, 1000.0)
    driver.write(100.005, _S, 500.0)
    driver.write(100.01, second, 300.0)
    driver.write(105.0, _S, None)
    for n in range(11, 21):
        driver.write(10.0 * n, _G, 1000.0 + n)
        driver.write(10.0 * n + 0.01, second, 340.0 + n)
        driver.tick(10.0 * n + 5.0)
        status = aligner.status(10.0 * n + 5.0)
        assert status.blocking == (), f"tick at {10 * n + 5} s"
        assert status.values == {_G: 1000.0 + n, _S: 0.0, second: 340.0 + n}
    assert all(pub[3] == () for pub in driver.pubs)

    # The second one goes silent at 360 W, last written at 200.01 s.
    for n in range(21, 25):
        driver.write(10.0 * n, _G, 1000.0 + n)
        driver.tick(10.0 * n + 5.0)
        status = aligner.status(10.0 * n + 5.0)
        lost = () if 10 * n + 5 < 226 else (second,)
        assert status.blocking == lost, f"tick at {10 * n + 5} s"
        assert status.stale_sources == lost
        assert status.solar_unavailable == (_S,)


@pytest.mark.parametrize("entity_id", [_G, _BATTERY], ids=["grid", "battery"])
def test_an_unavailable_grid_or_battery_blocks_past_its_timeout(entity_id: str) -> None:
    """The hold is for a lost solar source only: the others fail as they did."""
    driver = _three_sources("q1")
    aligner = driver.aligner
    values = {_G: 1000.0, _S: 500.0, _BATTERY: -100.0}
    for offset, (eid, w) in enumerate(values.items()):
        driver.write(100.0 + 0.005 * offset, eid, w)
    driver.write(105.0, entity_id, None)
    for n in range(11, 60):
        for offset, (eid, w) in enumerate(values.items()):
            if eid != entity_id:
                driver.write(10.0 * n + 0.005 * offset, eid, w + n)
        driver.tick(10.0 * n + 5.0)
        status = aligner.status(10.0 * n + 5.0)
        assert status.blocking == (entity_id,), f"tick at {10 * n + 5} s"
        assert entity_id not in status.on_change_sources
        if 10 * n + 5 >= 135:
            assert status.stale_sources == (entity_id,)


def _waiting_aligner(rule: str = "q1", **kwargs: object) -> SettleAligner:
    """Grid (limit 45 s), solar and battery; all three wrote at 100 s and were published."""
    roles = {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY}
    aligner = _hub_wired(
        roles,
        {eid: 10.0 for eid in roles},
        publish_rule=rule,
        meter_waits={_G: 45.0},
        **kwargs,  # type: ignore[arg-type]
    )
    for entity_id in roles:
        aligner.on_sample(entity_id, 500.0, 100.0)
    aligner.on_deadline(100.5)
    return aligner


@pytest.mark.parametrize("rule", RULES)
def test_a_write_beside_a_meter_inside_its_limit_awaits_the_meter(rule: str) -> None:
    """26.2 D-19: said from the write until the publish, at the ticks between too."""
    aligner = _waiting_aligner(rule, re_reporting=(_S, _BATTERY))
    assert aligner.awaits_meter is False
    aligner.on_sample(_S, 510.0, 110.0)
    aligner.on_sample(_BATTERY, 510.0, 110.0)
    assert aligner.awaits_meter is True
    assert aligner.settling is False
    assert aligner.on_tick(115.0) is False
    assert aligner.awaits_meter is True

    assert aligner.on_deadline(145.0) is True
    assert aligner.awaits_meter is False


@pytest.mark.parametrize("rule", RULES)
def test_a_meter_awaited_among_others_counts_too(rule: str) -> None:
    """Solar is still missing as well: the publish can still come from the meter's limit."""
    aligner = _waiting_aligner(rule, re_reporting=(_S, _BATTERY))
    aligner.on_sample(_BATTERY, 510.0, 110.0)
    assert aligner.release_deadline is None
    assert aligner.awaits_meter is True


@pytest.mark.parametrize("rule", RULES)
def test_no_meter_is_awaited_when_none_has_a_limit_to_run(rule: str) -> None:
    """A re-reporting regular meter is awaited like any source; nothing fresh, nothing
    awaited; and rule "now" has no such wait."""
    regular = _waiting_aligner(rule, re_reporting=(_G, _S, _BATTERY))
    regular.on_sample(_BATTERY, 510.0, 110.0)
    assert regular.awaits_meter is False

    idle = _waiting_aligner(rule, re_reporting=(_S, _BATTERY))
    assert idle.on_tick(105.0) is False
    assert idle.awaits_meter is False

    now = _waiting_aligner("now", re_reporting=(_S, _BATTERY))
    now.on_sample(_BATTERY, 510.0, 110.0)
    assert now.awaits_meter is False



# --- D-03 as amended on 2026-12-26 (owner, debug session stale-battery-in-gross-power):
# solar and battery are waited for too, for at most half a poll after the meter's
# write. A value that still comes late is published once more. Invented figures: three
# polling loops of their own beside a steady load of 750 W, so every publish that
# mixes two readings shows something else.

_LOAD_W = 750.0
_LOOP_S = 32.0


def _loops(
    battery: str = "regular", *, solar_on_change: bool = False
) -> _Driver:
    """Grid on change, solar, battery, every 32 s; the battery regular, irregular or
    not yet measured. An on-change source has a limit of its p90 + 0.5 s = 34.7 s."""
    roles = {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY}
    medians: dict[str, float | None] = {eid: _LOOP_S for eid in roles}
    waits: dict[str, float | None] = {eid: 34.7 for eid in roles}
    p90s = {eid: 34.2 for eid in roles}
    if battery == "irregular":
        p90s[_BATTERY] = 50.0
        waits[_BATTERY] = 45.0
    elif battery == "unmeasured":
        medians[_BATTERY] = waits[_BATTERY] = None
        del p90s[_BATTERY]
    return _Driver(
        _hub_wired(
            roles,
            medians,
            re_reporting=() if solar_on_change else (_S,),
            publish_rule="q1",
            p90s=p90s,
            meter_waits=waits,
        )
    )


def _reading(n: int) -> dict[str, float]:
    """The values of reading n: they sum up to the load, and no two are alike."""
    solar_w = 1500.0 + 100.0 * (7 * n % 11)
    grid_w = 10.0 * (n % 5) - 20.0
    return {_G: grid_w, _S: solar_w, _BATTERY: _LOAD_W - solar_w - grid_w}


def _write_reading(
    driver: _Driver, start: float, n: int, order: Sequence[str], gaps: Sequence[float]
) -> float:
    """Write reading n from start on, gaps apart; returns the time of the last write."""
    at = start
    for entity_id, gap in zip(order, (0.0, *gaps)):
        at += gap
        driver.write(round(at, 3), entity_id, _reading(n)[entity_id])
    return round(at, 3)


def _gross_between(driver: _Driver, start: float, end: float) -> list[float]:
    """What the publishes from start up to end showed."""
    return [sum(pub[2].values()) for pub in driver.pubs if start <= pub[0] < end]


_ORDERS = list(permutations((_G, _S, _BATTERY)))
_ORDER_IDS = ["-".join(eid.split(".")[1] for eid in order) for order in _ORDERS]


@pytest.mark.parametrize("solar_on_change", [False, True], ids=["", "solar-on-change"])
@pytest.mark.parametrize("gaps", [(0.8, 1.6), (6.8, 6.1)], ids=["near", "far"])
@pytest.mark.parametrize("order", _ORDERS, ids=_ORDER_IDS)
def test_a_reading_is_published_once_and_whole_in_any_order(
    order: tuple[str, ...], gaps: tuple[float, float], solar_on_change: bool
) -> None:
    """Published 0.5 s after its last write, whichever source that is."""
    driver = _loops(solar_on_change=solar_on_change)
    last: list[float] = []
    for n in range(12):
        last.append(_write_reading(driver, 100.0 + _LOOP_S * n, n, order, gaps))
        driver.tick(116.0 + _LOOP_S * n)
    # The first two readings teach the aligner who is there.
    pubs = [pub for pub in driver.pubs if pub[0] >= 100.0 + 2 * _LOOP_S]
    assert [round(pub[1], 6) for pub in pubs] == last[2:]
    assert [round(pub[0] - pub[1], 6) for pub in pubs] == [0.5] * 10
    assert [sum(pub[2].values()) for pub in pubs] == [_LOAD_W] * 10


def test_a_reading_is_shown_whole_when_the_order_changes_every_time() -> None:
    """The order and the distances change from reading to reading: the right value is
    always shown, at the latest by the publish that puts a late value right."""
    driver = _loops()
    distances = [(0.7, 1.3), (6.9, 1.1), (1.4, 6.6), (3.2, 4.8), (5.5, 0.6)]
    readings = 60
    for n in range(readings):
        start = 100.0 + _LOOP_S * n
        order = _ORDERS[(5 * n + n // 6) % 6]
        _write_reading(driver, start, n, order, distances[n % 5])
        driver.tick(start + 16.0)
    for n in range(2, readings):
        shown = _gross_between(
            driver, 100.0 + _LOOP_S * n, 100.0 + _LOOP_S * (n + 1)
        )
        assert shown[-1] == _LOAD_W, f"reading {n}: {shown}"
        assert _LOAD_W not in shown[:-1], f"reading {n}: {shown}"


@pytest.mark.parametrize("battery", ["irregular", "unmeasured"])
def test_a_battery_that_is_not_waited_for_is_published_once_more(battery: str) -> None:
    """It writes last, 1.5 s after solar: the reading is put right 0.5 s after that,
    with the time stamp of that write, and the next reading waits for its own."""
    driver = _loops(battery)
    for n in range(10):
        _write_reading(
            driver, 100.0 + _LOOP_S * n, n, (_G, _S, _BATTERY), (2.0, 1.5)
        )
    driver.until(100.0 + _LOOP_S * 10)
    for n in range(2, 10):
        start = 100.0 + _LOOP_S * n
        pubs = [pub for pub in driver.pubs if start <= pub[0] < start + _LOOP_S]
        assert [round(pub[0] - start, 6) for pub in pubs] == [2.5, 4.0]
        assert [round(pub[1] - start, 6) for pub in pubs] == [2.0, 3.5]
        assert sum(pubs[0][2].values()) != _LOAD_W
        assert sum(pubs[1][2].values()) == _LOAD_W


def test_a_resting_battery_holds_nothing_up_and_its_first_write_is_shown() -> None:
    """At rest it writes nothing for 20 readings. From the second one on it is no
    longer waited for; its first write after the rest is shown 0.5 s later."""
    driver = _loops()
    order = (_G, _S, _BATTERY)
    for n in range(5):
        _write_reading(driver, 100.0 + _LOOP_S * n, n, order, (2.0, 1.5))
    rest_w = _reading(4)[_BATTERY]
    delays = []
    for n in range(5, 25):
        start = 100.0 + _LOOP_S * n
        solar_w = 1500.0 + n
        driver.write(start, _G, _LOAD_W - solar_w - rest_w)
        driver.write(start + 2.0, _S, solar_w)
        driver.tick(start + 9.0)
        assert _gross_between(driver, start, start + 9.1) == [_LOAD_W], f"reading {n}"
        delays.append(round(driver.pubs[-1][0] - driver.pubs[-1][1], 6))
    # The first one waits until 34.7 s after the battery's last write.
    assert delays[0] == pytest.approx(4.2)
    assert delays[1:] == [0.5] * 19

    start = 100.0 + _LOOP_S * 25
    last = _write_reading(driver, start, 25, order, (2.0, 1.5))
    driver.until(start + 20.0)
    pubs = [pub for pub in driver.pubs if pub[0] >= start]
    assert [round(pub[0] - start, 6) for pub in pubs] == [2.5, 4.0]
    assert (pubs[-1][1], sum(pubs[-1][2].values())) == (last, _LOAD_W)
    # And from then on it is waited for again.
    start += _LOOP_S
    _write_reading(driver, start, 26, order, (2.0, 1.5))
    driver.until(start + 20.0)
    assert _gross_between(driver, start, start + 20.0) == [_LOAD_W]


def test_a_grid_value_that_comes_after_its_limit_is_not_lost() -> None:
    """The on-change grid writes 38 s after its last write, 3.3 s past its limit."""
    driver = _loops()
    order = (_S, _BATTERY, _G)
    for n in range(4):
        _write_reading(driver, 100.0 + _LOOP_S * n, n, order, (1.0, 1.0))
    start = 100.0 + _LOOP_S * 4
    last = _write_reading(driver, start, 4, order, (1.0, 7.0))
    driver.until(start + 20.0)
    pubs = [pub for pub in driver.pubs if pub[0] >= start]
    # The grid's last write was at start - 30: published without it at + 4.7.
    assert [round(pub[0] - start, 6) for pub in pubs] == [4.7, 8.5]
    assert [round(pub[1] - start, 6) for pub in pubs] == [1.0, 8.0]
    assert last == round(start + 8.0, 3)
    assert pubs[0][2][_G] == _reading(3)[_G]
    assert pubs[1][2] == _reading(4)
    # That write is not taken for the grid's write of the next reading.
    start += _LOOP_S
    _write_reading(driver, start, 5, order, (1.0, 1.0))
    driver.until(start + 20.0)
    assert _gross_between(driver, start, start + 20.0) == [_LOAD_W]


@pytest.mark.parametrize(
    ("on_change", "until"), [(True, 110.7), (False, 115.0)], ids=["limit", "half"]
)
def test_a_battery_that_stays_away_is_waited_for_for_a_limited_time(
    on_change: bool, until: float
) -> None:
    """Until its own limit if written on change, else half a poll after the meter's
    write. A tick in between leaves the detector's time stamp alone (D-19)."""
    roles = {_G: Role.GRID, _BATTERY: Role.BATTERY}
    driver = _Driver(
        _hub_wired(
            roles,
            {eid: 10.0 for eid in roles},
            re_reporting=(_G,) if on_change else (_G, _BATTERY),
            publish_rule="q1",
            p90s={_G: 10.2, _BATTERY: 20.0} if not on_change else None,
            meter_waits={eid: 10.7 for eid in roles},
            regular_known=False,
        )
    )
    for entity_id in roles:
        driver.write(100.0, entity_id, 500.0)
    driver.write(110.0, _G, 600.0)
    aligner = driver.aligner
    assert aligner.release_deadline == pytest.approx(until)
    assert (aligner.settling, aligner.awaits_meter) == (False, True)
    driver.tick(110.6)
    assert (aligner.settling, aligner.awaits_meter) == (False, True)
    driver.until(120.0)
    assert driver.times == [100.5, until]
    assert driver.stamps == [100.0, 110.0]
    assert aligner.awaits_meter is False


@pytest.mark.parametrize(
    ("median_s", "published_at"), [(12.5, 110.7), (13.0, 110.5)], ids=["as-often", "slower"]
)
def test_an_on_change_battery_slower_than_the_meter_is_not_waited_for(
    median_s: float, published_at: float
) -> None:
    """Up to 1.25 x the meter's gap it is; else most meter readings had no battery
    write to wait for."""
    roles = {_G: Role.GRID, _BATTERY: Role.BATTERY}
    driver = _Driver(
        _hub_wired(
            roles,
            {_G: 10.0, _BATTERY: median_s},
            re_reporting=(_G,),
            publish_rule="q1",
            meter_waits={eid: 10.7 for eid in roles},
        )
    )
    for entity_id in roles:
        driver.write(100.0, entity_id, 500.0)
    driver.write(110.0, _G, 600.0)
    driver.until(120.0)
    assert driver.times == [100.5, published_at]


def test_a_re_reporting_solar_slower_than_the_meter_is_waited_for_without_a_limit() -> None:
    """As before 2026-12-26: half a poll after the meter's write ends no wait for it."""
    roles = {_G: Role.GRID, _S: Role.SOLAR}
    driver = _Driver(
        _hub_wired(
            roles,
            {_G: 10.0, _S: 13.0},
            re_reporting=(_S,),
            publish_rule="q1",
            meter_waits={_G: 10.7},
        )
    )
    for entity_id in roles:
        driver.write(100.0, entity_id, 500.0)
    driver.write(107.0, _G, 600.0)
    assert driver.aligner.release_deadline is None
    assert driver.aligner.awaits_meter is False
    driver.until(113.0)
    assert driver.times == [100.5]


@pytest.mark.parametrize(
    ("at", "times"),
    [(114.9, [115.4, 120.5]), (115.2, [115.0, 120.5])],
    ids=["this-reading", "next-reading"],
)
def test_a_battery_write_belongs_to_the_reading_it_is_nearer_to(
    at: float, times: list[float]
) -> None:
    """Up to half a poll after the meter's write it is in that reading; later it is in
    the next one, and nothing is published for it alone."""
    driver = _grid_and_battery("q1", -100.0)
    driver.write(110.0, _G, 600.0)
    driver.write(at, _BATTERY, -200.0)
    driver.write(120.0, _G, 700.0)
    if at < 115.0:
        driver.write(120.0, _BATTERY, -300.0)
    driver.until(124.0)
    assert driver.times == [100.5, *times]
    assert driver.pubs[1][2][_BATTERY] == (-200.0 if at < 115.0 else -100.0)
    assert driver.pubs[2][2] == {_G: 700.0, _BATTERY: -300.0 if at < 115.0 else -200.0}


def _unmeasured_beside_a_grid() -> _Driver:
    """A regular grid every 32 s; solar and battery have no measured interval yet."""
    roles = {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY}
    driver = _Driver(
        _hub_wired(
            roles,
            {_G: _LOOP_S, _S: None, _BATTERY: None},
            re_reporting=(_G,),
            publish_rule="q1",
            meter_waits={_G: 34.7},
        )
    )
    for entity_id in roles:
        driver.write(100.0, entity_id, 500.0)
    driver.write(132.0, _G, 600.0)
    driver.until(133.0)
    assert driver.times == [100.5, 132.5]
    return driver


def test_a_late_source_causes_one_more_publish_not_two() -> None:
    """Its second write is one for the next reading. Another late source is put right
    by a publish of its own."""
    driver = _unmeasured_beside_a_grid()
    driver.write(134.0, _BATTERY, 510.0)
    driver.write(136.0, _S, 520.0)
    driver.write(138.0, _BATTERY, 530.0)
    driver.write(140.0, _S, 540.0)
    driver.until(163.0)
    assert driver.times[2:] == [134.5, 136.5]
    assert driver.stamps[2:] == [134.0, 136.0]
    assert driver.pubs[-1][2] == {_G: 600.0, _S: 520.0, _BATTERY: 510.0}
    driver.write(164.0, _G, 700.0)
    driver.until(170.0)
    assert driver.times[4:] == [164.5]
    assert driver.pubs[-1][2] == {_G: 700.0, _S: 540.0, _BATTERY: 530.0}


def test_after_a_write_of_the_next_reading_nothing_is_late() -> None:
    """The battery writes 0.2 s after the next grid value and again 3 s later: the
    first write is in that reading, the second one waits for the reading after it."""
    driver = _unmeasured_beside_a_grid()
    driver.write(146.0, _G, 700.0)
    driver.write(146.2, _BATTERY, 510.0)
    driver.write(149.0, _BATTERY, 520.0)
    driver.until(160.0)
    assert driver.times[2:] == [146.7]
    assert driver.stamps[2:] == [146.2]


def test_a_late_value_that_did_not_change_causes_no_publish() -> None:
    """And the quiet time of one that did is counted from its own write."""
    driver = _unmeasured_beside_a_grid()
    driver.write(134.0, _S, 500.0, reported=True)
    driver.until(138.9)
    assert len(driver.pubs) == 2
    assert driver.aligner.settling is False
    driver.write(139.0, _BATTERY, 510.0)
    driver.until(150.0)
    assert driver.times[2:] == [139.5]


@pytest.mark.parametrize("solar_on_change", [False, True], ids=["", "solar-on-change"])
def test_an_unavailable_solar_holds_no_reading_up_for_long(solar_on_change: bool) -> None:
    """GitHub issue 8: it counts as 0 W and is no longer waited for after its limit or
    timeout. Back again and last, its value is in its own reading."""
    driver = _loops(solar_on_change=solar_on_change)
    order = (_G, _BATTERY, _S)
    for n in range(4):
        _write_reading(driver, 100.0 + _LOOP_S * n, n, order, (1.0, 1.0))
    start = 100.0 + _LOOP_S * 4
    driver.write(start - 20.0, _S, None)
    for n in range(4, 14):
        start = 100.0 + _LOOP_S * n
        driver.write(start, _G, 100.0 + n)
        driver.write(start + 1.0, _BATTERY, _LOAD_W - 100.0 - n)
        for tick in (5.0, 15.0, 25.0):
            driver.tick(start + tick)
        shown = [pub for pub in driver.pubs if pub[0] >= start]
        assert [sum(pub[2].values()) for pub in shown] == [_LOAD_W], f"reading {n}"
        assert shown[0][3] == ()
        # Half a poll after the grid at the latest, then without a wait.
        assert shown[0][0] - start <= (16.0 if n < 7 else 1.5)
    start = 100.0 + _LOOP_S * 14
    _write_reading(driver, start, 14, order, (1.0, 1.5))
    driver.until(start + 20.0)
    assert _gross_between(driver, start, start + 20.0)[-1] == _LOAD_W


def test_a_source_back_after_its_timeout_counts_for_the_next_reading() -> None:
    """Its write is not a late value: solar slower than the meter is waited for until
    it writes, so without it the next reading would have no gross value either."""
    roles = {_G: Role.GRID, _S: Role.SOLAR}
    driver = _Driver(
        _hub_wired(
            roles,
            {_G: _LOOP_S, _S: 45.0},
            re_reporting=(_G, _S),
            publish_rule="q1",
            meter_waits={_G: 34.7},
        )
    )
    # Solar is held after 45.2 s and times out after 112.5 s.
    driver.write(100.0, _S, 300.0)
    for n in range(4):
        driver.write(100.0 + _LOOP_S * n, _G, 500.0 + n)
        for tick in (10.0, 20.0, 30.0):
            driver.tick(100.0 + _LOOP_S * n + tick)
    assert driver.pubs[-1][3] == (_S,)
    count = len(driver.pubs)
    driver.write(216.0, _S, 300.0, reported=True)
    driver.write(228.0, _G, 510.0)
    driver.until(240.0)
    assert driver.times[count:] == [228.5]
    assert driver.pubs[-1][3] == ()


# --- Sources of different pace (review of 0.9.0b3, 2026-12-26): solar writes several
# times per meter reading, between the publish and the battery's write.


def _fast_solar(
    grid_gap: float, solar_gap: float, battery: tuple[float, float] | None
) -> _Driver:
    """Grid on change, solar re-reporting, a battery that is not waited for: its median
    and p90, or None while it is not measured."""
    roles = {_G: Role.GRID, _S: Role.SOLAR, _BATTERY: Role.BATTERY}
    medians = {_G: grid_gap, _S: solar_gap, _BATTERY: battery and battery[0]}
    p90s = {_G: 1.05 * grid_gap, _S: 1.05 * solar_gap}
    if battery is not None:
        p90s[_BATTERY] = battery[1]
    return _Driver(
        _hub_wired(
            roles,
            medians,
            re_reporting=(_S,),
            publish_rule="q1",
            p90s=p90s,
            meter_waits={_G: 1.05 * grid_gap + 0.5},
        )
    )


@pytest.mark.parametrize("battery", [(30.0, 50.0), None], ids=["irregular", "unmeasured"])
@pytest.mark.parametrize(
    ("solar_gap", "solar_at", "battery_at", "first"),
    [(3.0, 1.3, 5.0, 1.8), (10.0, 8.0, 9.0, 0.5)],
    ids=["solar-3s", "solar-10s"],
)
def test_a_late_battery_value_is_shown_beside_a_solar_that_writes_more_often(
    solar_gap: float,
    solar_at: float,
    battery_at: float,
    first: float,
    battery: tuple[float, float] | None,
) -> None:
    """Published once more 0.5 s after the battery's write, in its own reading."""
    driver = _fast_solar(30.0, solar_gap, battery)
    for n in range(8):
        start = 100.0 + 30.0 * n
        writes = [(0.0, _G, 500.0 + n), (battery_at, _BATTERY, -100.0 - n)]
        writes += [
            (solar_at + solar_gap * k, _S, 1000.0) for k in range(round(30 / solar_gap))
        ]
        for at, entity_id, value in sorted(writes):
            driver.write(start + at, entity_id, value)
    for n in range(2, 7):
        start = 100.0 + 30.0 * n
        pubs = [pub for pub in driver.pubs if start <= pub[0] < start + 30.0]
        assert [round(pub[0] - start, 6) for pub in pubs] == [first, battery_at + 0.5]
        assert round(pubs[1][1] - start, 6) == battery_at
        assert pubs[1][2] == {_G: 500.0 + n, _S: 1000.0, _BATTERY: -100.0 - n}


def test_a_battery_value_of_the_next_reading_is_not_late_beside_a_fast_solar() -> None:
    """The battery leaves the reading at 110 out. Its write at 120.2, 0.2 s after the
    next grid value, is within 15 s of that reading but belongs to the one at 120; its
    write at 124 is for the reading after that."""
    driver = _fast_solar(10.0, 3.0, None)
    driver.write(100.0, _BATTERY, -100.0)
    solar = [(101.2 + 3.0 * k, _S, 1000.0) for k in range(9)]
    grid = [(100.0, _G, 500.0), (110.0, _G, 510.0), (120.0, _G, 520.0)]
    battery = [(120.2, _BATTERY, -200.0), (124.0, _BATTERY, -300.0)]
    for at, entity_id, value in sorted([*solar, *grid, *battery]):
        driver.write(at, entity_id, value)
    driver.until(129.0)
    assert driver.times == [101.7, 110.7, 120.7]
    assert driver.stamps[-1] == 120.2
    assert driver.pubs[-1][2] == {_G: 520.0, _S: 1000.0, _BATTERY: -200.0}


def test_a_meter_left_out_of_a_reading_opens_the_next_one_with_the_others() -> None:
    """The grid leaves the reading at 120 out and writes 2 ms after solar at 124: that
    is the next reading, whole, and nothing waits for another write of the grid."""
    driver = _fast_solar(10.0, 10.0, None)
    for start in (100.0, 110.0, 120.0, 124.0):
        driver.write(start, _S, 1000.0 + start)
        driver.write(start + 0.001, _BATTERY, -start)
        if start != 120.0:
            driver.write(start + 0.002, _G, 500.0 + start)
    driver.until(130.0)
    # At 121.002 the limit of the grid ends.
    assert driver.times == [100.502, 110.502, 121.002, 124.502]
    assert driver.pubs[-1][2] == {_G: 624.0, _S: 1124.0, _BATTERY: -124.0}
    assert (driver.aligner.awaits_meter, driver.aligner.release_deadline) == (False, None)
