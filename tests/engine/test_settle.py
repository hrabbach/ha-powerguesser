"""Tests for SettleAligner, temporal alignment, and staleness gating."""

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
) -> SettleAligner:
    """The aligner as the hub wires it, with the settle wait.

    A source in re_reporting is classed so; with a median it has a settle wait of
    median + 0.2 s and a timeout of 2.5 x median, as the profiler gives a regular
    meter. Every other source does not time out and has no settle wait.
    """
    detectors = {eid: ReReportDetector() for eid in roles}
    for eid in re_reporting:
        detectors[eid].mark_re_reporting()

    def times_out(eid: str) -> bool:
        return detectors[eid].re_reporting and medians.get(eid) is not None

    return SettleAligner(
        roles,
        detectors=detectors,
        stale_after=lambda eid: (
            2.5 * medians[eid] if times_out(eid) else STALE_AFTER_S  # type: ignore[operator]
        ),
        profiled_interval=lambda eid: medians.get(eid),
        settle_wait=lambda eid: (
            medians[eid] + 0.2 if times_out(eid) else None  # type: ignore[operator]
        ),
    )


@pytest.mark.parametrize(
    ("value_w", "held"),
    [
        pytest.param(0.0, True, id="0W"),
        pytest.param(0.5, True, id="0.5W"),
        pytest.param(-0.5, True, id="minus-0.5W"),
        pytest.param(0.6, False, id="0.6W"),
        pytest.param(1.0, False, id="1W-gap1"),
        pytest.param(-300.0, False, id="minus-300W"),
    ],
)
def test_a_battery_silent_at_zero_watts_is_held_at_its_timeout(
    value_w: float, held: bool
) -> None:
    """F2: the charge channel silent at 0 W while the battery discharges (gaps 2-5).

    It re-reports (a 10 s median, 25 s timeout) and is held at 0 W at its timeout
    instead of failing, so gross power stays available. Above 0.5 W it still fails
    there (the discharge of gap 1 at 1 W).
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
