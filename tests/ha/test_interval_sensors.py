"""Integration tests for interval profiling and diagnostic sensors."""

import copy
from datetime import timedelta
import logging
from typing import Any

from homeassistant.components.energy.data import EnergyManager
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.powerguesser.const import (
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    DOMAIN,
    PROFILE_STORE_KEY,
    PROFILE_STORE_VERSION,
)
from tests.conftest import (
    async_flush_buffer,
    async_read_buffer,
    async_set_power,
    async_settle,
    async_setup_via_flow,
)


async def test_sample_interval_sensor_shows_median(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """Tracer: 21 unchanged re-reports of gross sources 30 s apart -> grid sensor reads 30, mode re_reporting, reports."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)

    grid_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.grid_power"
    )
    assert grid_sensor_id is not None
    grid_reg_entry = ent_reg.async_get(grid_sensor_id)
    assert grid_reg_entry is not None
    assert grid_reg_entry.entity_category == EntityCategory.DIAGNOSTIC
    assert not grid_reg_entry.disabled

    washer_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.washer_power"
    )
    assert washer_sensor_id is not None
    washer_reg_entry = ent_reg.async_get(washer_sensor_id)
    assert washer_reg_entry is not None
    assert not washer_reg_entry.disabled

    # Initially before 20 deltas exist, value is None (state unknown)
    state = hass.states.get(grid_sensor_id)
    assert state is not None
    assert state.state == "unknown"
    assert state.attributes.get("mode") == "on_change"
    assert state.attributes.get("measured_from") is None

    # 21 unchanged re-reports of every gross entity 30 s apart
    for _ in range(21):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500)
        async_set_power(hass, "sensor.solar_power", 1200)
        async_set_power(hass, "sensor.battery_power", -300)
        await hass.async_block_till_done()

    state = hass.states.get(grid_sensor_id)
    assert state is not None
    assert state.state == "30"
    assert state.attributes.get("mode") == "re_reporting"
    assert state.attributes.get("measured_from") == "reports"
    assert state.attributes.get("restored") is False


async def test_measured_interval_d15_staleness_and_null_row(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-15: Grid re-reporting every 10s for 21 samples goes stale after 26s of silence, writing NULL at last_ts + 25s."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)

    # 21 re-reports of grid every 10s
    last_report_dt = None
    for _ in range(21):
        freezer.tick(timedelta(seconds=10))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500)
        await hass.async_block_till_done()
        last_report_dt = dt_util.utcnow()

    grid_profiler = entry.runtime_data.profilers["sensor.grid_power"]
    assert grid_profiler.median_s == 10.0
    assert grid_profiler.stale_after_s() == 25.0
    assert grid_profiler.mode == "re_reporting"

    # Advance time by 24s -> not stale yet
    freezer.tick(timedelta(seconds=24))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.powerguesser_gross_power").state != "unavailable"

    # Advance by 2s more (total 26s since last report) -> gross is unavailable
    freezer.tick(timedelta(seconds=2))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.powerguesser_gross_power").state == "unavailable"

    # Flush buffer and check for NULL row at last_ts + 25 000 ms in that silence
    await async_flush_buffer(hass, entry)
    data, _ = await async_read_buffer(hass)
    grid_samples = data[("sensor.grid_power", "grid")]
    assert last_report_dt is not None
    last_report_ms = round(last_report_dt.timestamp() * 1000)
    silence_null_rows = [row for row in grid_samples if row[1] is None and row[0] > last_report_ms]
    assert len(silence_null_rows) == 1
    expected_null_ts = last_report_ms + 25_000
    assert silence_null_rows[0][0] == expected_null_ts


async def test_stray_report_keeps_on_change_cadence(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-24: Grid on-change at 31s for 21 changes, then 1 stray re-report -> stays on_change, gross available after 300s, no NULL row."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)

    # 21 value changes on grid every 31s
    for i in range(21):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500 + i + 1)
        await hass.async_block_till_done()

    # 1 unchanged state_reported
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    async_set_power(hass, "sensor.grid_power", 500 + 21)
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    grid_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.grid_power"
    )
    assert grid_sensor_id is not None
    state = hass.states.get(grid_sensor_id)
    assert state is not None
    assert state.state == "31"
    assert state.attributes.get("mode") == "on_change"
    assert state.attributes.get("measured_from") == "changes"

    last_report_ms = round(dt_util.utcnow().timestamp() * 1000)

    # 300s of silence
    freezer.tick(timedelta(seconds=300))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    assert hass.states.get("sensor.powerguesser_gross_power").state != "unavailable"

    await async_flush_buffer(hass, entry)
    data, _ = await async_read_buffer(hass)
    grid_samples = data[("sensor.grid_power", "grid")]
    silence_null_rows = [row for row in grid_samples if row[1] is None and row[0] > last_report_ms]
    assert len(silence_null_rows) == 0


async def test_effective_sample_interval_sensor(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """Effective interval sensor shows 30 s assumed when empty, and tracks max published median."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)
    eff_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_effective_sample_interval"
    )
    assert eff_sensor_id is not None
    eff_entry = ent_reg.async_get(eff_sensor_id)
    assert eff_entry is not None
    assert eff_entry.entity_category == EntityCategory.DIAGNOSTIC

    # Initially, with no published medians among gross sources -> 30 and assumed True
    eff_state = hass.states.get(eff_sensor_id)
    assert eff_state is not None
    assert eff_state.state == "30"
    assert eff_state.attributes.get("interval_assumed") is True
    assert eff_state.attributes.get("enabled_event_types") == [
        "step",
        "cycle_shape",
        "continuous",
    ]
    assert "short_event" in eff_state.attributes.get("disabled_event_types")

    # Drive 21 re-reports on grid 31s apart
    for _ in range(21):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500)
        await hass.async_block_till_done()

    eff_state = hass.states.get(eff_sensor_id)
    assert eff_state is not None
    assert eff_state.state == "31"
    assert eff_state.attributes.get("interval_assumed") is False
    assert eff_state.attributes.get("enabled_event_types") == [
        "step",
        "cycle_shape",
        "continuous",
    ]
    assert (
        eff_state.attributes.get("disabled_event_types")["short_event"]
        == "short_event disabled: needs ≤5 s interval, effective is 31 s"
    )


async def test_on_change_cadence_gates(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-23: Grid on-change every 31 s for 21 changes gates effective interval without re-reports."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)
    grid_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.grid_power"
    )
    eff_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_effective_sample_interval"
    )
    assert grid_sensor_id is not None
    assert eff_sensor_id is not None

    for i in range(21):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500 + i + 1)
        await hass.async_block_till_done()

    grid_state = hass.states.get(grid_sensor_id)
    assert grid_state is not None
    assert grid_state.state == "31"
    assert grid_state.attributes.get("mode") == "on_change"
    assert grid_state.attributes.get("measured_from") == "changes"

    eff_state = hass.states.get(eff_sensor_id)
    assert eff_state is not None
    assert eff_state.state == "31"
    assert eff_state.attributes.get("interval_assumed") is False
    assert eff_state.attributes.get("enabled_event_types") == [
        "step",
        "cycle_shape",
        "continuous",
    ]
    assert "short_event" in eff_state.attributes.get("disabled_event_types")


async def test_on_change_solar_night_excluded(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-23: Solar changing at 30s non-zero, then 0 W followed by 8h silence and 40 W excludes the night delta."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)
    solar_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.solar_power"
    )
    eff_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_effective_sample_interval"
    )
    assert solar_sensor_id is not None
    assert eff_sensor_id is not None

    # Grid changes at 31s
    for i in range(21):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500 + i + 1)
        await hass.async_block_till_done()

    # Solar changes 21 times 30s apart with non-zero values
    for i in range(21):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.solar_power", 1000 + i + 1)
        await hass.async_block_till_done()

    solar_profiler = entry.runtime_data.profilers["sensor.solar_power"]
    assert solar_profiler.delta_count == 20
    assert solar_profiler.median_s == 30.0

    # Solar reports 0 W
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    async_set_power(hass, "sensor.solar_power", 0)
    await hass.async_block_till_done()
    assert solar_profiler.delta_count == 21

    # Stays silent for 8 hours (28800s) and changes to 40 W
    freezer.tick(timedelta(seconds=28800))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    async_set_power(hass, "sensor.solar_power", 40)
    await hass.async_block_till_done()

    # Delta count did NOT grow by the night delta, solar median is still 30
    assert solar_profiler.delta_count == 21
    assert solar_profiler.median_s == 30.0

    solar_state = hass.states.get(solar_sensor_id)
    assert solar_state is not None
    assert solar_state.state == "30"

    eff_state = hass.states.get(eff_sensor_id)
    assert eff_state is not None
    assert eff_state.state == "31"


async def test_on_change_with_median_never_stale(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """D-23/P1 D-19 hold: After grid has 31s change-cadence median and stays silent 300s, gross stays available, no NULL row."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)

    # 21 changes on grid 31s apart
    for i in range(21):
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500 + i + 1)
        await hass.async_block_till_done()

    grid_profiler = entry.runtime_data.profilers["sensor.grid_power"]
    assert grid_profiler.median_s == 31.0
    assert grid_profiler.mode == "on_change"

    last_change_ms = round(dt_util.utcnow().timestamp() * 1000)

    # Silence for 300 s
    freezer.tick(timedelta(seconds=300))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state is not None
    assert gross_state.state != "unavailable"

    await async_flush_buffer(hass, entry)
    data, _ = await async_read_buffer(hass)
    grid_samples = data[("sensor.grid_power", "grid")]
    silence_null_rows = [row for row in grid_samples if row[1] is None and row[0] > last_change_ms]
    assert len(silence_null_rows) == 0


async def test_store_restore_re_reporting_seeds_d24_and_staleness(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Restored re_reporting mode seeds shared D-24 classification and D-15 staleness applies immediately."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                "sensor.grid_power": {
                    "median_s": 10.0,
                    "p90_s": 11.0,
                    "mode": "re_reporting",
                }
            }
        },
    }
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)
    grid_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.grid_power"
    )
    assert grid_sensor_id is not None
    state = hass.states.get(grid_sensor_id)
    assert state is not None
    assert state.state == "10"
    assert state.attributes.get("mode") == "re_reporting"
    assert state.attributes.get("restored") is True

    # Shared D-24 classification seeded without live re-report
    assert entry.runtime_data.modes["sensor.grid_power"].re_reporting is True

    # Silence of 26s triggers staleness at 2.5 * 10 = 25s
    last_report_dt = dt_util.utcnow()
    last_report_ms = round(last_report_dt.timestamp() * 1000)
    expected_stale_ms = last_report_ms + 25_000

    freezer.tick(timedelta(seconds=26))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state is not None
    assert gross_state.state == "unavailable"

    await async_flush_buffer(hass, entry)
    data, _ = await async_read_buffer(hass)
    grid_samples = data[("sensor.grid_power", "grid")]
    silence_null_rows = [
        row for row in grid_samples if row[1] is None and row[0] > last_report_ms
    ]
    assert len(silence_null_rows) == 1
    assert abs(silence_null_rows[0][0] - expected_stale_ms) <= 1


async def test_store_restore_on_change_never_seeds_staleness(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Restored on_change entry never makes a source re-reporting or stale (D-23, D-24)."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                "sensor.solar_power": {
                    "median_s": 31.0,
                    "p90_s": 33.0,
                    "mode": "on_change",
                }
            }
        },
    }
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)
    solar_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.solar_power"
    )
    assert solar_sensor_id is not None
    state = hass.states.get(solar_sensor_id)
    assert state is not None
    assert state.state == "31"
    assert state.attributes.get("measured_from") == "changes"
    assert state.attributes.get("restored") is True

    # Solar stays on_change
    assert entry.runtime_data.modes["sensor.solar_power"].re_reporting is False

    # Effective sensor counts solar median
    eff_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_effective_sample_interval"
    )
    eff_state = hass.states.get(eff_sensor_id)
    assert eff_state is not None
    assert eff_state.state == "31"

    # Silence of 300s does not cause staleness or NULL row
    last_change_ms = round(dt_util.utcnow().timestamp() * 1000)
    freezer.tick(timedelta(seconds=300))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    gross_state = hass.states.get("sensor.powerguesser_gross_power")
    assert gross_state is not None
    assert gross_state.state != "unavailable"

    await async_flush_buffer(hass, entry)
    data, _ = await async_read_buffer(hass)
    solar_samples = data[("sensor.solar_power", "solar")]
    silence_null_rows = [
        row for row in solar_samples if row[1] is None and row[0] > last_change_ms
    ]
    assert len(silence_null_rows) == 0


async def test_store_restore_malformed_ignored(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Malformed stored entries (non-numeric, negative or zero median, unknown mode) are ignored."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                "sensor.grid_power": {
                    "median_s": "invalid",
                    "p90_s": 10.0,
                    "mode": "re_reporting",
                },
                "sensor.solar_power": {
                    "median_s": -5.0,
                    "p90_s": 10.0,
                    "mode": "re_reporting",
                },
                "sensor.battery_power": {
                    "median_s": 0.0,
                    "p90_s": 0.0,
                    "mode": "re_reporting",
                },
                "sensor.washer_power": {
                    "median_s": 10.0,
                    "p90_s": 10.0,
                    "mode": "not_a_mode",
                },
            }
        },
    }
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)

    for eid in (
        "sensor.grid_power",
        "sensor.solar_power",
        "sensor.battery_power",
        "sensor.washer_power",
    ):
        sensor_id = ent_reg.async_get_entity_id(
            "sensor", DOMAIN, f"powerguesser_sample_interval_{eid}"
        )
        assert sensor_id is not None
        state = hass.states.get(sensor_id)
        assert state is not None
        assert state.state == "unknown"
        assert state.attributes.get("restored") is False
        assert entry.runtime_data.profilers[eid].median_s is None
        assert entry.runtime_data.modes[eid].re_reporting is False


async def test_store_delayed_save(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """After 21 re-reports 30s apart and 600s more, hass_storage holds powerguesser.profile with median_s 30.0."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)
    grid_sensor_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.grid_power"
    )

    # 21 unchanged re-reports 30s apart
    for _ in range(21):
        freezer.tick(timedelta(seconds=30))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        async_set_power(hass, "sensor.grid_power", 500)
        async_set_power(hass, "sensor.solar_power", 1200)
        async_set_power(hass, "sensor.battery_power", -300)
        await hass.async_block_till_done()

    state = hass.states.get(grid_sensor_id)
    assert state is not None
    assert state.state == "30"
    assert state.attributes.get("restored") is False

    # Store not yet written before delay
    assert (
        PROFILE_STORE_KEY not in hass_storage
        or hass_storage[PROFILE_STORE_KEY]["data"]["sources"] == {}
    )

    # Advance freezer by 600s delay
    freezer.tick(timedelta(seconds=600))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()

    assert PROFILE_STORE_KEY in hass_storage
    stored_sources = hass_storage[PROFILE_STORE_KEY]["data"]["sources"]
    assert "sensor.grid_power" in stored_sources
    assert stored_sources["sensor.grid_power"]["median_s"] == 30.0
    assert stored_sources["sensor.grid_power"]["mode"] == "re_reporting"


async def test_dynamic_add_and_remove_sample_interval_sensor(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An Energy-prefs update adding dryer adds sample-interval sensor; removing it removes entity from registry and hub."""
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.dryer_power", 1800)

    entry = await async_setup_via_flow(hass)
    ent_reg = er.async_get(hass)

    dryer_unique_id = "powerguesser_sample_interval_sensor.dryer_power"
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, dryer_unique_id) is None
    assert "sensor.dryer_power" not in entry.runtime_data.profilers
    assert "sensor.dryer_power" not in entry.runtime_data.modes

    gross_entity_id = "sensor.powerguesser_gross_power"
    remainder_entity_id = "sensor.powerguesser_remainder_power"
    assert hass.states.get(gross_entity_id) is not None
    assert hass.states.get(remainder_entity_id) is not None

    # Add dryer to device_consumption
    new_prefs = copy.deepcopy(std_prefs)
    new_prefs["device_consumption"].append({"stat_rate": "sensor.dryer_power"})
    await energy_manager.async_update(new_prefs)
    await hass.async_block_till_done()

    # Dryer sensor dynamically added
    dryer_sensor_id = ent_reg.async_get_entity_id("sensor", DOMAIN, dryer_unique_id)
    assert dryer_sensor_id is not None
    assert hass.states.get(dryer_sensor_id) is not None
    assert "sensor.dryer_power" in entry.runtime_data.profilers
    assert "sensor.dryer_power" in entry.runtime_data.modes

    # Gross and remainder untouched
    assert hass.states.get(gross_entity_id) is not None
    assert hass.states.get(remainder_entity_id) is not None

    # Remove dryer from device_consumption
    await energy_manager.async_update(copy.deepcopy(std_prefs))
    await hass.async_block_till_done()

    # Dryer sensor removed from registry
    assert ent_reg.async_get_entity_id("sensor", DOMAIN, dryer_unique_id) is None
    assert "sensor.dryer_power" not in entry.runtime_data.profilers
    assert "sensor.dryer_power" not in entry.runtime_data.modes

    # Gross and remainder still untouched
    assert hass.states.get(gross_entity_id) is not None
    assert hass.states.get(remainder_entity_id) is not None


async def test_remove_entry_removes_profile_store(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Removing the config entry removes powerguesser.profile from hass_storage (D-19)."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                "sensor.grid_power": {
                    "median_s": 10.0,
                    "p90_s": 11.0,
                    "mode": "re_reporting",
                }
            }
        },
    }
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    entry = await async_setup_via_flow(hass)
    assert PROFILE_STORE_KEY in hass_storage

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert PROFILE_STORE_KEY not in hass_storage


async def _write_burst_polls(
    hass: HomeAssistant, freezer: Any, polls: int, battery_every: int | None = None
) -> tuple[list[str], list[str]]:
    """Grid polled every 10 s, each value written 20 times 5 ms apart (GitHub issue #1).

    Returns the gross state 0.6 s after each poll, past its quiet time, and at the
    tick 5 s after the poll.
    """
    after_poll: list[str] = []
    at_tick: list[str] = []
    for n in range(polls):
        if battery_every is not None and n % battery_every == 0:
            async_set_power(hass, "sensor.battery_power", 100.0 + n)
        for _ in range(20):
            async_set_power(hass, "sensor.grid_power", 500.0 + n)
            freezer.tick(timedelta(milliseconds=5))
        await async_settle(hass, freezer, 0.6)
        after_poll.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=4.4))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        at_tick.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=4.9))
    return after_poll, at_tick


@pytest.mark.parametrize("stored", [False, True], ids=["fresh", "stored-by-0.8.0"])
async def test_burst_source_keeps_gross_power_current(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
    caplog: pytest.LogCaptureFixture,
    stored: bool,
) -> None:
    """One source that writes in bursts: gross follows it and the grid is its 10 s poll."""
    if stored:
        hass_storage[PROFILE_STORE_KEY] = {
            "version": PROFILE_STORE_VERSION,
            "minor_version": 1,
            "key": PROFILE_STORE_KEY,
            "data": {
                "sources": {
                    "sensor.grid_power": {
                        "median_s": 0.0055,
                        "p90_s": 0.0095,
                        "mode": "re_reporting",
                    }
                }
            },
        }
    energy_manager.data = {
        "energy_sources": [{"type": "grid", "stat_rate": "sensor.grid_power"}],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.grid_power", 400.0)
    entry = await async_setup_via_flow(hass)

    after_poll, at_tick = await _write_burst_polls(hass, freezer, polls=30)

    divided_by_zero = "ZeroDivisionError" in caplog.text
    assert not divided_by_zero
    assert after_poll == [str(500.0 + n) for n in range(30)]
    assert at_tick == after_poll
    hub = entry.runtime_data
    assert hub.profilers["sensor.grid_power"].median_s == pytest.approx(10.0)
    assert hub.profile_coordinator.data.effective_s == pytest.approx(10.0)
    assert hub.devices._detector_grid_s == 10


async def test_burst_source_next_to_a_slow_source_keeps_gross_available(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """With a second source at 30 s the burst source must not go stale between its polls."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                "sensor.battery_power": {
                    "median_s": 30.0,
                    "p90_s": 31.0,
                    "mode": "re_reporting",
                }
            }
        },
    }
    energy_manager.data = {
        "energy_sources": [
            {"type": "grid", "stat_rate": "sensor.grid_power"},
            {"type": "battery", "stat_rate": "sensor.battery_power"},
        ],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.grid_power", 400.0)
    async_set_power(hass, "sensor.battery_power", 100.0)
    entry = await async_setup_via_flow(hass)

    after_poll, at_tick = await _write_burst_polls(
        hass, freezer, polls=30, battery_every=3
    )

    assert "unavailable" not in after_poll + at_tick
    hub = entry.runtime_data
    assert hub.profilers["sensor.grid_power"].median_s == pytest.approx(10.0)
    assert hub.profile_coordinator.data.effective_s == 30.0


async def test_phase_sensors_written_in_bursts_get_no_gap_markers(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    freezer: Any,
) -> None:
    """Three mapped phase sensors, each value written 20 times 5 ms apart every 10 s.

    The phases of the second report on GitHub issue #1 (waltastic1): 0.8.0 measured
    them at 5 ms, timed them out 12.5 ms after each burst and wrote a gap marker into
    the buffer after every poll. Phase channels are not gross sources, so only the
    buffer and the phase profiles show it.
    """
    phases = ("sensor.l1_power", "sensor.l2_power", "sensor.l3_power")
    energy_manager.data = {
        "energy_sources": [{"type": "grid", "stat_rate": "sensor.grid_power"}],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.grid_power", 400.0)
    for eid in phases:
        async_set_power(hass, eid, 100.0)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={},
        options={
            CONF_PHASE_L1: phases[0],
            CONF_PHASE_L2: phases[1],
            CONF_PHASE_L3: phases[2],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    setup_ms = round(dt_util.utcnow().timestamp() * 1000)

    for n in range(40):
        async_set_power(hass, "sensor.grid_power", 400.0 + n)
        for i, eid in enumerate(phases):
            for _ in range(20):
                async_set_power(hass, eid, 100.0 + 10.0 * i + n)
                freezer.tick(timedelta(milliseconds=5))
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=5))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=4.7))

    await async_flush_buffer(hass, entry)
    rows, _ = await async_read_buffer(hass)
    hub = entry.runtime_data
    for i, eid in enumerate(phases):
        channel_rows = rows[(eid, f"l{i + 1}")]
        gap_rows = [r for r in channel_rows if r[0] > setup_ms and r[1] is None]
        assert gap_rows == [], eid
        assert hub.profilers[eid].median_s == pytest.approx(10.0)
        assert hub.profilers[eid].stale_after_s() >= 25.0


# A grid sensor that writes only when its value changes, three times each, 5 ms apart.
# Changes come 20 s apart, with one quiet period of 120 s: longer than every timeout.
QUIET_CHANGE_GAPS_S = [20.0] * 5 + [120.0] + [20.0] * 16
CLEARED = "no longer classified as a re-reporting source"
FLIPPED = "now classified as a re-reporting source"


async def _write_change(
    hass: HomeAssistant, freezer: Any, value: float, writes: int = 3
) -> None:
    """One change of the grid sensor, written `writes` times 5 ms apart."""
    for _ in range(writes):
        async_set_power(hass, "sensor.grid_power", value)
        freezer.tick(timedelta(milliseconds=5))
    await hass.async_block_till_done()


async def _quiet(hass: HomeAssistant, freezer: Any, seconds: float) -> list[str]:
    """Let `seconds` pass in 10 s ticks; returns the gross state after each tick."""
    states: list[str] = []
    left = seconds
    while left > 0:
        step = min(10.0, left)
        freezer.tick(timedelta(seconds=step))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        states.append(hass.states.get("sensor.powerguesser_gross_power").state)
        left -= step
    return states


def _class_records(caplog: pytest.LogCaptureFixture, text: str) -> list[logging.LogRecord]:
    return [
        r
        for r in caplog.records
        if r.levelno == logging.INFO
        and r.name == "custom_components.powerguesser.hub"
        and text in r.getMessage()
    ]


@pytest.mark.parametrize("stored", [False, True], ids=["fresh", "stored-by-0.8.0"])
async def test_quiet_source_with_several_writes_per_change_stays_available(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
    caplog: pytest.LogCaptureFixture,
    stored: bool,
) -> None:
    """D-24 as amended (GitHub issue #1): three writes per change are one change.

    The quiet source is held, so gross power stays available. A re_reporting class
    that 0.8.0 stored for it is on trial: its first quiet period is longer than the
    timeout, so the next change clears it with an INFO line, and a reload keeps it
    cleared. The stored median is dropped, so the source has no measured interval and
    is held in that quiet period too (D-15 as amended by F1 on 2026-12-21; 0.8.2b2
    timed it out there).
    """
    caplog.set_level(logging.INFO)
    if stored:
        hass_storage[PROFILE_STORE_KEY] = {
            "version": PROFILE_STORE_VERSION,
            "minor_version": 1,
            "key": PROFILE_STORE_KEY,
            "data": {
                "sources": {
                    "sensor.grid_power": {
                        "median_s": 0.0055,
                        "p90_s": 0.0095,
                        "mode": "re_reporting",
                    }
                }
            },
        }
    energy_manager.data = {
        "energy_sources": [{"type": "grid", "stat_rate": "sensor.grid_power"}],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.grid_power", 400.0)
    entry = await async_setup_via_flow(hass)

    segments: list[list[str]] = []
    value = 500.0
    for gap in QUIET_CHANGE_GAPS_S:
        await _write_change(hass, freezer, value)
        segments.append(await _quiet(hass, freezer, gap))
        value += 1.0
    await _write_change(hass, freezer, value)

    unavailable = {
        i: seg.count("unavailable") for i, seg in enumerate(segments) if "unavailable" in seg
    }
    assert unavailable == {}
    if stored:
        cleared = _class_records(caplog, CLEARED)
        assert len(cleared) == 1
        message = cleared[0].getMessage()
        assert "sensor.grid_power" in message
        assert not any(char.isdigit() for char in message), "never log a power value"
    else:
        assert _class_records(caplog, CLEARED) == []
    assert _class_records(caplog, FLIPPED) == []
    hub = entry.runtime_data
    assert hub.modes["sensor.grid_power"].re_reporting is False
    assert hub.profilers["sensor.grid_power"].median_s == pytest.approx(20.0, abs=0.1)

    # The profile store is written after PROFILE_SAVE_DELAY_S; the source stays held.
    assert "unavailable" not in await _quiet(hass, freezer, 610.0)
    saved = hass_storage[PROFILE_STORE_KEY]["data"]["sources"]["sensor.grid_power"]
    assert saved["mode"] == "on_change"

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    after_reload: list[str] = []
    for _ in range(3):
        value += 1.0
        await _write_change(hass, freezer, value)
        after_reload += await _quiet(hass, freezer, 120.0)
    assert "unavailable" not in after_reload
    hub = entry.runtime_data
    assert hub.modes["sensor.grid_power"].re_reporting is False
    assert hub.profilers["sensor.grid_power"].mode == "on_change"


# 0.8.2, GitHub issue #1 follow-up (debug session interval-stale-reporting-srcs).

# Battery write clusters per 10 s poll, seconds after the poll, as (first write, last
# write, writes): the four polls quoted on GitHub issue #1 with at most 5 writes per
# cluster, in the order of the reporter's log, where two in three polls look like the
# first one.
BATTERY_POLLS = (
    # poll A
    ((0.00, 0.00, 1), (8.95, 9.41, 5)),
    # poll B
    ((0.00, 0.00, 1), (3.46, 3.46, 1), (4.00, 4.05, 5), (8.09, 8.59, 2), (9.09, 9.27, 5)),
    # poll C
    ((0.01, 0.01, 1), (3.66, 4.15, 5), (7.42, 7.42, 1)),
    # poll D
    ((0.00, 0.00, 1), (2.35, 2.62, 5), (6.94, 6.94, 1), (9.19, 9.40, 5), (10.00, 10.00, 1)),
)
BATTERY_POLL_ORDER = (0, 1, 0, 0, 2, 0, 0, 3, 0)
BATTERY_PERIOD_S = 10.02
# The hub's 10 s tick, 8.5 s into every poll: inside the battery's longest gap.
TICK_PHASE_S = 8.5


async def test_battery_written_in_clusters_keeps_gross_power_available(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    freezer: Any,
) -> None:
    """D-15 as amended on 2026-12-21: the clustered battery is not timed out between polls.

    0.8.1 timed it out about 6 s after a write, so gross power went unavailable 8.5 s
    into most polls and a gap marker blanked the buffer each time.
    """
    energy_manager.data = {
        "energy_sources": [
            {"type": "grid", "stat_rate": "sensor.grid_power"},
            {"type": "battery", "stat_rate": "sensor.battery_power"},
        ],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.grid_power", 400.0)
    async_set_power(hass, "sensor.battery_power", 0.0)
    entry = await async_setup_via_flow(hass)
    setup_ms = round(dt_util.utcnow().timestamp() * 1000)

    at_tick: list[str] = []
    now = 0.0
    for n in range(60):
        start = BATTERY_PERIOD_S * n
        writes = [(start, "sensor.grid_power", 500.0 + n)]
        for first, last, count in BATTERY_POLLS[BATTERY_POLL_ORDER[n % 9]]:
            step = (last - first) / (count - 1) if count > 1 else 0.0
            writes += [
                (start + first + step * i, "sensor.battery_power", 0.0)
                for i in range(count)
            ]
        # The tick is an event without an entity, between the writes before and after it.
        writes.append((start + TICK_PHASE_S, "", 0.0))
        writes.sort(key=lambda write: write[0])
        for ts, entity_id, value in writes:
            freezer.tick(timedelta(seconds=ts - now))
            now = ts
            if entity_id:
                async_set_power(hass, entity_id, value)
                continue
            await hass.async_block_till_done()
            async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
            await hass.async_block_till_done()
            at_tick.append(hass.states.get("sensor.powerguesser_gross_power").state)
        await hass.async_block_till_done()

    assert "unavailable" not in at_tick
    hub = entry.runtime_data
    battery = hub.profilers["sensor.battery_power"]
    assert battery.mode == "re_reporting"
    assert battery.stale_after_s() > BATTERY_PERIOD_S

    await async_flush_buffer(hass, entry)
    rows, _ = await async_read_buffer(hass)
    battery_rows = rows[("sensor.battery_power", "battery")]
    assert [r for r in battery_rows if r[0] > setup_ms and r[1] is None] == []


async def test_solar_silent_at_zero_watts_overnight_keeps_gross_power_current(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    freezer: Any,
) -> None:
    """D-20 as amended on 2026-12-21: a re-reporting solar silent at 0 W is held.

    The solar of GitHub issue #1 re-reports by day and writes nothing while at 0 W.
    0.8.1 timed it out 25 s after sunset, so gross power was unavailable all night.
    """
    energy_manager.data = {
        "energy_sources": [
            {"type": "grid", "stat_rate": "sensor.grid_power"},
            {"type": "solar", "stat_rate": "sensor.solar_power"},
        ],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.grid_power", 400.0)
    async_set_power(hass, "sensor.solar_power", 900.0)
    entry = await async_setup_via_flow(hass)

    # Day: both polled every 10 s, the solar value changes at every third poll.
    for n in range(30):
        async_set_power(hass, "sensor.solar_power", 1000.0 + n // 3)
        async_set_power(hass, "sensor.grid_power", 500.0 + n)
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=5))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=5))
    hub = entry.runtime_data
    assert hub.modes["sensor.solar_power"].re_reporting is True
    assert hub.profilers["sensor.solar_power"].stale_after_s() == pytest.approx(25.0)

    # Sunset: 0 W once, then the solar writes nothing for an hour.
    async_set_power(hass, "sensor.solar_power", 0.0)
    after_poll: list[str] = []
    at_tick: list[str] = []
    night = range(30, 30 + 360)
    for n in night:
        async_set_power(hass, "sensor.grid_power", 500.0 + n)
        await async_settle(hass, freezer, 0.6)
        after_poll.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=4.4))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        at_tick.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=5))

    assert "unavailable" not in after_poll + at_tick
    # Held from the first tick after its 25 s timeout on: gross follows every grid poll.
    assert after_poll[4:] == [str(500.0 + n) for n in night][4:]
    state = hass.states.get("sensor.powerguesser_gross_power")
    assert state.attributes["stale_sources"] == []
    assert state.attributes["on_change_sources"] == ["sensor.solar_power"]


GRID_AND_SOLAR = {
    "energy_sources": [
        {"type": "grid", "stat_rate": "sensor.grid_power"},
        {"type": "solar", "stat_rate": "sensor.solar_power"},
    ],
    "device_consumption": [],
}


async def _grid_only_polls(
    hass: HomeAssistant, freezer: Any, polls: range
) -> tuple[list[str], list[str]]:
    """10 s polls in which only the grid writes: gross after each poll and each tick."""
    after_poll: list[str] = []
    at_tick: list[str] = []
    for n in polls:
        async_set_power(hass, "sensor.grid_power", 500.0 + n)
        await async_settle(hass, freezer, 0.6)
        after_poll.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=4.4))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        at_tick.append(hass.states.get("sensor.powerguesser_gross_power").state)
        freezer.tick(timedelta(seconds=5))
    return after_poll, at_tick


async def test_solar_unavailable_overnight_keeps_gross_power_current(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """P1 D-20, GitHub issue #8: a solar source that turns unavailable stays at 0 W.

    The inverter of the report goes offline after sunset; 25 s later gross power was
    unavailable until the morning.
    """
    _store_profiles(
        hass_storage,
        {"sensor.grid_power": (10.0, 10.5), "sensor.solar_power": (10.0, 10.5)},
        effective_s=10,
    )
    energy_manager.data = GRID_AND_SOLAR
    async_set_power(hass, "sensor.grid_power", 400.0)
    async_set_power(hass, "sensor.solar_power", 900.0)
    entry = await async_setup_via_flow(hass)

    for n in range(30):
        async_set_power(hass, "sensor.solar_power", 1000.0 + n // 3)
        async_set_power(hass, "sensor.grid_power", 500.0 + n)
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=5))
        async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
        await hass.async_block_till_done()
        freezer.tick(timedelta(seconds=5))
    hub = entry.runtime_data
    assert hub.modes["sensor.solar_power"].re_reporting is True
    assert hub.profilers["sensor.solar_power"].stale_after_s() == pytest.approx(25.0)
    profiles = hub.profile_coordinator.data
    detector = hub.devices._detector
    assert detector is not None

    # The solar source is gone for ten minutes; only the grid writes.
    async_set_power(hass, "sensor.solar_power", "unavailable")
    night = range(30, 30 + 60)
    after_poll, at_tick = await _grid_only_polls(hass, freezer, night)

    assert "unavailable" not in after_poll + at_tick
    assert after_poll[4:] == [str(500.0 + n) for n in night][4:]
    state = hass.states.get("sensor.powerguesser_gross_power")
    assert state.attributes["stale_sources"] == []
    assert state.attributes["solar_unavailable"] == ["sensor.solar_power"]
    assert state.attributes["on_change_sources"] == ["sensor.solar_power"]
    assert hub.profile_coordinator.data is profiles
    assert hub.devices._detector is detector

    # Back: its value is in the publish of that poll.
    async_set_power(hass, "sensor.solar_power", 700.0)
    async_set_power(hass, "sensor.grid_power", 800.0)
    await async_settle(hass, freezer, 0.6)
    assert hass.states.get("sensor.powerguesser_gross_power").state == "1500.0"

    # A lost grid still takes gross away at once.
    freezer.tick(timedelta(seconds=4.4))
    async_fire_time_changed(hass, dt_util.utcnow(), fire_all=True)
    await hass.async_block_till_done()
    freezer.tick(timedelta(seconds=5))
    async_set_power(hass, "sensor.grid_power", "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.powerguesser_gross_power").state == "unavailable"

    # And the solar source, silent at 700 W since, still times out.
    freezer.tick(timedelta(seconds=5))
    at_tick = []
    for _ in range(4):
        _, seen = await _grid_only_polls(hass, freezer, range(400, 401))
        at_tick += seen
    assert at_tick[0] == "1600.0"
    assert at_tick[-1] == "unavailable"
    assert list(hub.coordinator.data.stale_sources) == ["sensor.solar_power"]


@pytest.mark.parametrize("lost", ["unavailable", "unknown", "removed"])
async def test_a_restart_with_the_solar_offline_keeps_gross_power_available(
    lost: str,
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """P1 D-20: a restart in the night, the solar source without a value.

    The rebuild writes every gross source once, so the three cases are one.
    """
    _store_profiles(
        hass_storage,
        {"sensor.grid_power": (10.0, 10.5), "sensor.solar_power": (10.0, 10.5)},
        effective_s=10,
    )
    energy_manager.data = GRID_AND_SOLAR
    async_set_power(hass, "sensor.grid_power", 400.0)
    async_set_power(hass, "sensor.solar_power", 900.0)
    entry = await async_setup_via_flow(hass)

    if lost == "removed":
        hass.states.async_remove("sensor.solar_power")
    else:
        async_set_power(hass, "sensor.solar_power", lost)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    hub = entry.runtime_data
    assert hub.modes["sensor.solar_power"].re_reporting is True
    assert hub.profilers["sensor.solar_power"].stale_after_s() == pytest.approx(25.0)

    night = range(60)
    after_poll, at_tick = await _grid_only_polls(hass, freezer, night)

    assert "unavailable" not in after_poll + at_tick
    assert after_poll[4:] == [str(500.0 + n) for n in night][4:]
    state = hass.states.get("sensor.powerguesser_gross_power")
    assert state.attributes["stale_sources"] == []
    assert state.attributes["solar_unavailable"] == ["sensor.solar_power"]


def _store_profiles(
    hass_storage: dict[str, Any],
    sources: dict[str, tuple[float, float]],
    **extra: Any,
) -> None:
    """A stored profile of re-reporting sources, each with (median, p90)."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                eid: {"median_s": median_s, "p90_s": p90_s, "mode": "re_reporting"}
                for eid, (median_s, p90_s) in sources.items()
            },
            **extra,
        },
    }


async def _setup_std_sources(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> MockConfigEntry:
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    return await async_setup_via_flow(hass)


async def test_the_stored_interval_is_kept_over_a_restart(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """26.2 D-13: 10 s in use, a battery stored at 10.6 s: the hub stays on 10 s."""
    _store_profiles(
        hass_storage,
        {
            "sensor.grid_power": (10.0, 10.5),
            "sensor.battery_power": (10.6, 11.0),
        },
        effective_s=10,
    )
    entry = await _setup_std_sources(hass, energy_manager, std_prefs)
    hub = entry.runtime_data

    assert hub.profile_coordinator.data.effective_s == 10.0
    assert hub._profile_store_data()["effective_s"] == 10


@pytest.mark.parametrize(
    "stored",
    [
        pytest.param({}, id="old-store-without-the-key"),
        pytest.param({"effective_s": None}, id="null"),
        pytest.param({"effective_s": "10"}, id="text"),
        pytest.param({"effective_s": True}, id="bool"),
        pytest.param({"effective_s": 0.5}, id="below-1"),
        pytest.param({"effective_s": float("nan")}, id="nan"),
        pytest.param({"effective_s": float("inf")}, id="inf"),
    ],
)
async def test_a_store_without_a_usable_interval_loads_as_before(
    stored: dict[str, Any],
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """26.2 T-26.2-15: the largest counting median, as without an interval in use."""
    _store_profiles(
        hass_storage,
        {
            "sensor.grid_power": (10.0, 10.5),
            "sensor.battery_power": (10.6, 11.0),
        },
        **stored,
    )
    entry = await _setup_std_sources(hass, energy_manager, std_prefs)
    hub = entry.runtime_data

    assert hub.profile_coordinator.data.effective_s == 10.6
    assert hub._profile_store_data()["effective_s"] == 11


async def test_the_hub_names_the_grid_meter_for_the_interval(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """26.2 D-13: an irregular grid meter counts, an irregular battery does not."""
    _store_profiles(
        hass_storage,
        {
            "sensor.grid_power": (20.0, 50.0),
            "sensor.solar_power": (10.0, 10.5),
            "sensor.battery_power": (30.0, 90.0),
        },
    )
    entry = await _setup_std_sources(hass, energy_manager, std_prefs)

    assert entry.runtime_data.profile_coordinator.data.effective_s == 20.0


async def test_a_battery_measured_before_the_meter_does_not_fix_the_interval(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """26.2 D-13: only the battery is measured at first, so its value is neither kept
    nor stored; once the meter is measured the interval is the meter's."""
    _store_profiles(hass_storage, {"sensor.battery_power": (10.675, 50.0)})
    entry = await _setup_std_sources(hass, energy_manager, std_prefs)
    hub = entry.runtime_data

    assert hub.profile_coordinator.data.effective_s == 10.675
    assert "effective_s" not in hub._profile_store_data()

    for poll in range(22):
        freezer.tick(timedelta(seconds=10))
        async_set_power(hass, "sensor.grid_power", 501 + poll)
        await hass.async_block_till_done()

    assert hub.profilers["sensor.grid_power"].median_s == 10.0
    assert hub.profile_coordinator.data.effective_s == 10.0
    assert hub._profile_store_data()["effective_s"] == 10


async def test_a_meter_left_out_for_being_slow_still_lets_the_interval_be_kept(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """26.2 D-13: a measured meter written only on change above 45 s does not set the
    interval, and the value that does is kept and stored as before."""
    _store_profiles(hass_storage, {"sensor.battery_power": (10.6, 11.0)})
    hass_storage[PROFILE_STORE_KEY]["data"]["sources"]["sensor.grid_power"] = {
        "median_s": 60.0,
        "p90_s": 62.0,
        "mode": "on_change",
    }
    entry = await _setup_std_sources(hass, energy_manager, std_prefs)
    hub = entry.runtime_data

    assert hub.profile_coordinator.data.effective_s == 10.6
    assert hub._profile_store_data()["effective_s"] == 11

