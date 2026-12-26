"""Integration tests for temporal alignment, phantom-spike avoidance, and staleness."""

from datetime import timedelta
import logging
from typing import Any

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.powerguesser import hub as hub_module
from tests.conftest import (
    async_advance,
    async_set_power,
    async_settle,
    async_setup_via_flow,
    record_publishes,
    seed_profiles,
)

SOURCES = ("sensor.grid_power", "sensor.solar_power", "sensor.battery_power")


async def test_phantom_spike_avoidance_through_events(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """SRC-04 / D-05: Step change on battery does not cause single-sample phantom spike before grid updates.

    The three sources re-report and are measured, so each is awaited from the first
    write on (26.2 D-03), and the publish comes after the quiet time (D-04).
    """
    energy_manager.data = std_prefs
    seed_profiles(hass_storage, {eid: (30.0, 31.0, "re_reporting") for eid in SOURCES})
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", -500)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 1000.0
    publishes = record_publishes(entry.runtime_data)

    published_gross: list[float] = []

    def _state_listener(event: Any) -> None:
        if event.data.get("entity_id") == "sensor.powerguesser_gross_power":
            new_s = event.data.get("new_state")
            if new_s and new_s.state not in ("unavailable", "unknown"):
                published_gross.append(float(new_s.state))

    unsub = hass.bus.async_listen("state_changed", _state_listener)

    # Battery transitions from -500 W to 0 W first (load drop)
    async_set_power(hass, "sensor.battery_power", 0)
    await hass.async_block_till_done()

    # Gross must NOT have published 1500 (phantom spike)
    assert 1500.0 not in published_gross

    # The battery's write alone publishes nothing, also past the quiet time and its cap.
    await async_settle(hass, freezer, 3.0)
    assert publishes == []
    assert 1500.0 not in published_gross

    # Grid then settles to 1000 W; the solar writes its unchanged value.
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.solar_power", 0)
    await hass.async_block_till_done()
    assert publishes == []
    await async_settle(hass, freezer)
    assert [snapshot.gross_w for snapshot in publishes] == [1000.0]

    # Now settled at 1000 W
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 1000.0
    assert 1500.0 not in published_gross
    unsub()


async def test_stale_battery_after_91s_makes_sensors_unavailable_and_recovers(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-06: A re-reporting entity goes stale after its 90 s timeout, making gross & remainder unavailable.

    The battery's interval is measured first: a source with no published median is
    never timed out (D-15 as amended by F1 on 2026-12-21).
    """
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 1400.0

    # 21 unchanged re-reports 36 s apart class the battery re-reporting (D-24) and
    # publish a 36 s median: its timeout is max(2.5 x 36, 1.5 x 36) = 90 s (A1).
    for _ in range(21):
        freezer.tick(timedelta(seconds=36))
        async_set_power(hass, "sensor.battery_power", -300)
        await hass.async_block_till_done()

    profiler = entry.runtime_data.profilers["sensor.battery_power"]
    assert profiler.mode == "re_reporting"
    assert profiler.median_s == pytest.approx(36.0)
    assert profiler.stale_after_s() == pytest.approx(90.0)

    # Advance time by 89s -> not stale yet
    freezer.tick(timedelta(seconds=89))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    remainder_state = hass.states.get("sensor.powerguesser_remainder_power")
    assert gross_state.state == "1400.0"
    assert remainder_state.state == "1200.0"

    # Advance by 2 more seconds (total 91s since last report) -> tick triggers staleness
    freezer.tick(timedelta(seconds=2))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    remainder_state = hass.states.get("sensor.powerguesser_remainder_power")
    assert gross_state.state == "unavailable"
    assert remainder_state.state == "unavailable"

    # Battery reports again -> hysteresis recovers immediately
    async_set_power(hass, "sensor.battery_power", -300)
    await async_settle(hass, freezer)

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    remainder_state = hass.states.get("sensor.powerguesser_remainder_power")
    assert gross_state.state == "1400.0"
    assert remainder_state.state == "1200.0"
    assert gross_state.attributes.get("stale_sources") == []


async def test_single_rereport_keeps_source_held(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A single re-report keeps source held as on-change, does not go stale after silence."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 1400.0

    # One single re-report
    freezer.tick(timedelta(seconds=10))
    async_set_power(hass, "sensor.battery_power", -300)
    await hass.async_block_till_done()

    # 300 s of silence
    freezer.tick(timedelta(seconds=300))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    # The mark shows from the next publish on: the grid writes its unchanged value.
    async_set_power(hass, "sensor.grid_power", 500)
    await async_settle(hass, freezer)

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state.state == "1400.0"
    assert "sensor.battery_power" in gross_state.attributes.get("on_change_sources", [])
    assert "sensor.battery_power" not in gross_state.attributes.get("stale_sources", [])


async def test_rereport_flip_logs_info(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    caplog: Any,
) -> None:
    """One INFO line naming only the entity id is logged when an entity flips to re-reporting, no power value."""
    caplog.set_level(logging.INFO)
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    await async_setup_via_flow(hass)

    caplog.clear()

    # First report
    freezer.tick(timedelta(seconds=10))
    async_set_power(hass, "sensor.battery_power", -300)
    await hass.async_block_till_done()

    # Second report
    freezer.tick(timedelta(seconds=10))
    async_set_power(hass, "sensor.battery_power", -300)
    await hass.async_block_till_done()

    # No flip record yet
    flip_records = [
        r for r in caplog.records
        if "powerguesser" in r.name and "sensor.battery_power" in r.message and r.levelno == logging.INFO
    ]
    assert len(flip_records) == 0

    # Third report flips
    freezer.tick(timedelta(seconds=10))
    async_set_power(hass, "sensor.battery_power", -300)
    await hass.async_block_till_done()

    flip_records = [
        r for r in caplog.records
        if "powerguesser" in r.name and "sensor.battery_power" in r.message and r.levelno == logging.INFO
    ]
    assert len(flip_records) == 1
    msg = flip_records[0].message
    assert "sensor.battery_power" in msg
    # Never log the power value
    assert "-300" not in msg and "300" not in msg

    # Fourth report does not log again (sticky)
    freezer.tick(timedelta(seconds=10))
    async_set_power(hass, "sensor.battery_power", -300)
    await hass.async_block_till_done()

    flip_records = [
        r for r in caplog.records
        if "powerguesser" in r.name and "sensor.battery_power" in r.message and r.levelno == logging.INFO
    ]
    assert len(flip_records) == 1


async def test_rereport_classification_survives_rebuild(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A re-reporting classification in self.modes survives hub rebuilds.

    The battery's interval is measured too (a 36 s median, so a 90 s timeout): a
    source with no published median is never timed out (D-15 as amended by F1).
    """
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)

    # 21 reports 36 s apart flip the battery and publish its median
    for _ in range(21):
        freezer.tick(timedelta(seconds=36))
        async_set_power(hass, "sensor.battery_power", -300)
        await hass.async_block_till_done()
    assert entry.runtime_data.profilers["sensor.battery_power"].median_s == pytest.approx(
        36.0
    )

    # Trigger rebuild via energy_manager.async_update
    await energy_manager.async_update(std_prefs)
    await hass.async_block_till_done()
    assert entry.runtime_data.modes["sensor.battery_power"].re_reporting

    # Now a single battery silence of 91s still makes gross unavailable
    freezer.tick(timedelta(seconds=91))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state.state == "unavailable"


async def test_solar_unavailable_at_night_keeps_gross_available(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """D-20: Solar entity becoming unavailable at night counts as 0 W and lists in solar_unavailable."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 1400.0

    # Solar inverter shuts down for the night
    async_set_power(hass, "sensor.solar_power", "unavailable")
    await hass.async_block_till_done()

    # Gross power should remain available with solar counted as 0 W (500 + 0 - 300 = 200 W)
    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    remainder_state = hass.states.get("sensor.powerguesser_remainder_power")
    assert gross_state.state == "200.0"
    assert remainder_state.state == "0.0"  # 200 - 200 = 0 W
    assert gross_state.attributes.get("solar_unavailable") == ["sensor.solar_power"]


async def test_never_reporting_channel_idle_for_10_minutes_keeps_gross_available(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-19: A never-reporting entity (no state_reported emitted) idle for 10 minutes is not timed out."""
    energy_manager.data = std_prefs
    # Initial states without state_reported
    async_set_power(hass, "sensor.grid_power", 600)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 100)

    await async_setup_via_flow(hass)
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 600.0

    # Advance time by 10 minutes (600s)
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    # Sensors must stay available (not timed out by on_tick)
    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state.state == "600.0"

    # Grid updates to 700 W; since battery is on_change (idle > 45s), grid settles immediately
    async_set_power(hass, "sensor.grid_power", 700)
    await async_settle(hass, freezer)

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state.state == "700.0"
    assert gross_state.attributes.get("stale_sources") == []
    assert "sensor.battery_power" in gross_state.attributes.get("on_change_sources", [])


async def test_a_battery_classed_by_a_startup_burst_keeps_gross_available(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """GitHub issue #1 on 0.8.2b2: no timeout before the interval is measured.

    After a restart the solar and the battery write their unchanged 0 W a few times
    within seconds, which classes them re_reporting (D-24), then write nothing all
    night. With fewer than 20 deltas they have no median, so they are held like
    on-change sources (D-15 as amended by F1 on 2026-12-21) while the grid re-reports
    every 10 s. 0.8.2b2 timed the battery out after 90 s and gross power was
    unavailable all night.
    """
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    assert float(hass.states.get("sensor.powerguesser_gross_power").state) == 500.0

    # The startup burst: three unchanged writes 3 s apart.
    for _ in range(3):
        freezer.tick(timedelta(seconds=3))
        async_set_power(hass, "sensor.solar_power", 0)
        async_set_power(hass, "sensor.battery_power", 0)
        await hass.async_block_till_done()
    for eid in ("sensor.solar_power", "sensor.battery_power"):
        assert hub.modes[eid].re_reporting
        assert hub.profilers[eid].median_s is None

    # Ten minutes of silence; the grid re-reports every 10 s, the tick 5 s later.
    after_poll: list[str] = []
    at_tick: list[str] = []
    for _ in range(60):
        freezer.tick(timedelta(seconds=5))
        async_set_power(hass, "sensor.grid_power", 500)
        await hass.async_block_till_done()
        after_poll.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=5))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        at_tick.append(hass.states.get("sensor.powerguesser_gross_power").state)

    assert "unavailable" not in after_poll + at_tick
    assert set(after_poll + at_tick) == {"500.0"}
    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state.attributes["stale_sources"] == []
    assert gross_state.attributes["on_change_sources"] == [
        "sensor.battery_power",
        "sensor.solar_power",
    ]
    assert hub.modes["sensor.battery_power"].re_reporting


# -- 26.2 D-03, D-04: the publish after the quiet time -------------------------

GRID_AND_BATTERY = {
    "energy_sources": [
        {"type": "grid", "stat_rate": "sensor.grid_power"},
        {"type": "battery", "stat_rate": "sensor.battery_power"},
    ],
    "device_consumption": [],
}
GRID_ONLY = {
    "energy_sources": [{"type": "grid", "stat_rate": "sensor.grid_power"}],
    "device_consumption": [],
}
# Waited for until 10.7 s after its last write (p90 + 0.5 s).
ON_CHANGE_GRID = {"sensor.grid_power": (10.0, 10.2, "on_change")}


@pytest.fixture
def settle_timers(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Every settle timer the hub arms: its delay and whether it was cancelled."""
    timers: list[dict[str, Any]] = []
    original = hub_module.async_call_later

    def _call_later(hass: HomeAssistant, delay: float, action: Any) -> Any:
        cancel = original(hass, delay, action)
        if getattr(action, "name", None) != "powerguesser settle":
            return cancel
        timer: dict[str, Any] = {"delay": delay, "cancelled": False}
        timers.append(timer)

        def _cancel() -> None:
            timer["cancelled"] = True
            cancel()

        return _cancel

    monkeypatch.setattr(hub_module, "async_call_later", _call_later)
    return timers


async def _setup_grid_and_battery(
    hass: HomeAssistant, energy_manager: EnergyManager, hass_storage: dict[str, Any]
) -> Any:
    """An on-change grid with a measured interval and an unmeasured battery."""
    energy_manager.data = GRID_AND_BATTERY
    seed_profiles(hass_storage, ON_CHANGE_GRID)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.battery_power", 100)
    return await async_setup_via_flow(hass)


async def test_an_on_change_meter_is_waited_for_its_own_gap(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """The battery's write waits for the grid, and for no longer than p90 + 0.5 s."""
    entry = await _setup_grid_and_battery(hass, energy_manager, hass_storage)
    publishes = record_publishes(entry.runtime_data)

    await async_advance(hass, freezer, 10.0)
    async_set_power(hass, "sensor.battery_power", 200)
    await hass.async_block_till_done()
    assert publishes == []

    freezer.tick(timedelta(milliseconds=5))
    async_set_power(hass, "sensor.grid_power", 300)
    await hass.async_block_till_done()
    assert publishes == []
    await async_advance(hass, freezer, 0.6)
    assert [snapshot.gross_w for snapshot in publishes] == [500.0]

    # The grid stays silent: 10 s after its write the battery writes again.
    await async_advance(hass, freezer, 9.4)
    async_set_power(hass, "sensor.battery_power", 250)
    await async_advance(hass, freezer, 0.65)
    assert len(publishes) == 1
    await async_advance(hass, freezer, 0.1)
    assert [snapshot.gross_w for snapshot in publishes] == [500.0, 550.0]


async def test_irregular_re_reporting_batteries_are_not_waited_for(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Two idle batteries with irregular gaps: every poll is published 0.5 s later."""
    batteries = ("sensor.battery_discharge_power", "sensor.battery_charge_power")
    energy_manager.data = {
        "energy_sources": [
            {"type": "grid", "stat_rate": "sensor.grid_power"},
            {"type": "solar", "stat_rate": "sensor.solar_power"},
            *({"type": "battery", "stat_rate": eid} for eid in batteries),
        ],
        "device_consumption": [],
    }
    seed_profiles(
        hass_storage,
        {
            "sensor.grid_power": (10.0, 10.5, "re_reporting"),
            "sensor.solar_power": (10.0, 10.5, "re_reporting"),
            **{eid: (10.5, 50.0, "re_reporting") for eid in batteries},
        },
    )
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1000)
    for eid in batteries:
        async_set_power(hass, eid, 0)
    entry = await async_setup_via_flow(hass)
    publishes = record_publishes(entry.runtime_data)

    for poll in range(1, 7):
        await async_advance(hass, freezer, 10.0)
        before = len(publishes)
        async_set_power(hass, "sensor.grid_power", 500 + poll)
        freezer.tick(timedelta(milliseconds=5))
        async_set_power(hass, "sensor.solar_power", 1000 + poll)
        await async_advance(hass, freezer, 0.45)
        assert len(publishes) == before, f"poll {poll} did not wait for the quiet time"
        await async_advance(hass, freezer, 0.1)
        assert [snapshot.gross_w for snapshot in publishes[before:]] == [
            1500.0 + 2 * poll
        ], f"poll {poll}"


async def test_many_writes_arm_one_timer(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    freezer: Any,
    settle_timers: list[dict[str, Any]],
) -> None:
    """A source writing in bursts does not create a timer per write."""
    energy_manager.data = GRID_ONLY
    async_set_power(hass, "sensor.grid_power", 500)
    entry = await async_setup_via_flow(hass)
    publishes = record_publishes(entry.runtime_data)

    for n in range(1, 21):
        freezer.tick(timedelta(milliseconds=100))
        async_set_power(hass, "sensor.grid_power", 500 + n)
    assert len(settle_timers) == 1

    await async_advance(hass, freezer, 0.15)
    assert [snapshot.gross_w for snapshot in publishes] == [520.0]
    assert len(settle_timers) == 1


async def test_a_deadline_that_moves_earlier_is_met_on_time(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
    settle_timers: list[dict[str, Any]],
) -> None:
    """The meter writes while it is awaited: the later timer is replaced."""
    entry = await _setup_grid_and_battery(hass, energy_manager, hass_storage)
    publishes = record_publishes(entry.runtime_data)

    await async_advance(hass, freezer, 3.0)
    async_set_power(hass, "sensor.battery_power", 200)
    assert [timer["delay"] for timer in settle_timers] == [pytest.approx(7.7)]

    freezer.tick(timedelta(milliseconds=5))
    async_set_power(hass, "sensor.grid_power", 300)
    assert [timer["cancelled"] for timer in settle_timers] == [True, False]
    assert settle_timers[1]["delay"] == pytest.approx(0.5)

    await async_advance(hass, freezer, 0.45)
    assert publishes == []
    await async_advance(hass, freezer, 0.1)
    assert [snapshot.gross_w for snapshot in publishes] == [500.0]


async def test_a_prefs_change_and_an_unload_leave_no_timer(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
    settle_timers: list[dict[str, Any]],
) -> None:
    """A pending publish dies with its aligner; a rebuild publishes at once."""
    entry = await _setup_grid_and_battery(hass, energy_manager, hass_storage)
    hub = entry.runtime_data
    publishes = record_publishes(hub)

    await async_advance(hass, freezer, 3.0)
    async_set_power(hass, "sensor.battery_power", 200)
    assert [timer["cancelled"] for timer in settle_timers] == [False]

    await energy_manager.async_update(GRID_AND_BATTERY)
    await hass.async_block_till_done()
    assert settle_timers[0]["cancelled"]
    assert hass.states.get("sensor.powerguesser_gross_power").state == "700.0"
    publishes.clear()
    await async_advance(hass, freezer, 11.0)
    assert publishes == []

    async_set_power(hass, "sensor.battery_power", 250)
    assert not settle_timers[-1]["cancelled"]
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert settle_timers[-1]["cancelled"]
    publishes.clear()
    await async_advance(hass, freezer, 11.0)
    assert publishes == []


async def test_a_write_after_a_deadline_does_not_get_into_the_due_publish(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    freezer: Any,
) -> None:
    """The event loop is late: the due publish goes out before the write is taken."""
    energy_manager.data = GRID_ONLY
    async_set_power(hass, "sensor.grid_power", 500)
    entry = await async_setup_via_flow(hass)
    publishes = record_publishes(entry.runtime_data)

    async_set_power(hass, "sensor.grid_power", 600)
    assert publishes == []
    # The deadline passes and the loop has not run the timer yet.
    freezer.tick(timedelta(seconds=0.7))
    async_set_power(hass, "sensor.grid_power", 700)
    assert [snapshot.gross_w for snapshot in publishes] == [600.0]

    await async_advance(hass, freezer, 0.6)
    assert [snapshot.gross_w for snapshot in publishes] == [600.0, 700.0]


async def test_a_write_reaches_the_aligner_inside_the_write_call(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A write is with the aligner when the write call returns, before the loop runs.

    The hub relies on it: a write older than a deadline cannot arrive after the
    timer. A write made inside another listener is queued by Home Assistant and
    delivered before the outer write call returns, not inside its own call. This
    fails if Home Assistant ever leaves listeners to the event loop.
    """
    energy_manager.data = std_prefs
    for eid in SOURCES:
        async_set_power(hass, eid, 500)
    entry = await async_setup_via_flow(hass)
    aligner = entry.runtime_data.aligner

    def held(value: float) -> bool:
        status = aligner.status(dt_util.utcnow().timestamp())
        return (
            aligner.values["sensor.grid_power"] == value
            and status.source_age_s["sensor.grid_power"] == 0.0
        )

    freezer.tick(timedelta(seconds=5))
    async_set_power(hass, "sensor.grid_power", 600)
    assert held(600.0), "a changed value"

    freezer.tick(timedelta(seconds=5))
    async_set_power(hass, "sensor.grid_power", 600)
    assert held(600.0), "a repeated value"

    @callback
    def _write_inside(_event: Any) -> None:
        async_set_power(hass, "sensor.grid_power", 700)

    unsub = async_track_state_change_event(hass, ["sensor.other_power"], _write_inside)
    freezer.tick(timedelta(seconds=5))
    hass.states.async_set("sensor.other_power", "on")
    assert held(700.0), "a write made inside another state listener"
    unsub()
