"""Configure is one screen that points to the panel and changes nothing (plan 23-04).

FLOW-01, D-04, D-10: the gear stays and opens an abort screen. With the panel
registered it says the settings are in the PowerGuesser panel; without one it says
the panel is not available now and what to do. The text is chosen at the click from
Home Assistant's own panel registry, never from the stored bundle hash. Opening
Configure reads and writes nothing, in any state of the entry.
"""

from __future__ import annotations

import asyncio
import copy
from typing import Any
from unittest.mock import patch

from homeassistant.components import frontend
from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.powerguesser import panel_api
from custom_components.powerguesser.config_flow import PowerGuesserConfigFlow
from custom_components.powerguesser.const import DOMAIN
from tests.conftest import async_set_power, async_setup_via_flow


def _snapshot(entry: Any) -> dict[str, Any]:
    """Everything Configure must leave alone: options, data and the subentries."""
    return {
        "options": copy.deepcopy(dict(entry.options)),
        "data": copy.deepcopy(dict(entry.data)),
        "subentries": {
            sub_id: (sub.subentry_type, sub.title, copy.deepcopy(dict(sub.data)))
            for sub_id, sub in entry.subentries.items()
        },
    }


async def _configure(hass: HomeAssistant, entry: Any) -> dict[str, Any]:
    """Open Configure; it ends at once and leaves no flow open."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert hass.config_entries.options.async_progress() == []
    return result


async def _loaded_entry(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> Any:
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    assert entry.state is ConfigEntryState.LOADED
    return entry


async def test_configure_with_the_panel_registered_points_to_it_and_changes_nothing(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> None:
    """Registered panel: reason panel_available, a static text, nothing stored changes."""
    entry = await _loaded_entry(hass, energy_manager, std_prefs)
    assert frontend.async_panel_exists(hass, panel_api.PANEL_URL_PATH)
    before = _snapshot(entry)

    result = await _configure(hass, entry)

    assert result["reason"] == "panel_available"
    # T-23-13: the text is a static translation, no placeholder carries stored data.
    assert not result.get("description_placeholders")
    assert _snapshot(entry) == before


async def test_configure_twice_gives_two_independent_screens(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> None:
    """Two opens, one after the other and at once, each end alone and leave nothing behind."""
    entry = await _loaded_entry(hass, energy_manager, std_prefs)
    before = _snapshot(entry)

    first = await _configure(hass, entry)
    second = await _configure(hass, entry)
    assert first["flow_id"] != second["flow_id"]
    assert first["reason"] == second["reason"] == "panel_available"

    # Two browser tabs: both opens in flight together.
    both = await asyncio.gather(
        hass.config_entries.options.async_init(entry.entry_id),
        hass.config_entries.options.async_init(entry.entry_id),
    )
    assert [r["type"] for r in both] == [FlowResultType.ABORT, FlowResultType.ABORT]
    assert [r["reason"] for r in both] == ["panel_available", "panel_available"]
    assert both[0]["flow_id"] != both[1]["flow_id"]
    assert hass.config_entries.options.async_progress() == []
    assert _snapshot(entry) == before


async def test_configure_on_an_entry_with_empty_options_and_data(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> None:
    """A fresh install has empty options and data; Configure still works and keeps them empty."""
    entry = await _loaded_entry(hass, energy_manager, std_prefs)
    assert dict(entry.options) == {}
    assert dict(entry.data) == {}

    result = await _configure(hass, entry)

    assert result["reason"] == "panel_available"
    assert dict(entry.options) == {}
    assert dict(entry.data) == {}


async def test_configure_follows_the_panel_registry_across_reloads(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> None:
    """A reload that cannot read the bundle switches to the second text; the next good one back."""
    entry = await _loaded_entry(hass, energy_manager, std_prefs)
    before = _snapshot(entry)
    assert (await _configure(hass, entry))["reason"] == "panel_available"

    with patch(
        "custom_components.powerguesser.panel_api.bundle_hash",
        side_effect=OSError("bundle unreadable"),
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert not frontend.async_panel_exists(hass, panel_api.PANEL_URL_PATH)
    assert (await _configure(hass, entry))["reason"] == "panel_unavailable"

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert frontend.async_panel_exists(hass, panel_api.PANEL_URL_PATH)
    assert (await _configure(hass, entry))["reason"] == "panel_available"
    assert _snapshot(entry) == before


async def test_configure_after_the_entry_is_unloaded_or_disabled(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> None:
    """An unloaded entry and a disabled one have no panel: the second text, nothing changed."""
    entry = await _loaded_entry(hass, energy_manager, std_prefs)
    before = _snapshot(entry)

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert (await _configure(hass, entry))["reason"] == "panel_unavailable"

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (await _configure(hass, entry))["reason"] == "panel_available"

    await hass.config_entries.async_set_disabled_by(
        entry.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert (await _configure(hass, entry))["reason"] == "panel_unavailable"
    assert _snapshot(entry) == before


async def test_configure_on_an_entry_that_is_not_loaded_aborts(
    recorder_mock: Any,
    hass: HomeAssistant,
) -> None:
    """Configure on a config entry that was never loaded ends with panel_unavailable."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={})
    entry.add_to_hass(hass)
    assert entry.state is ConfigEntryState.NOT_LOADED

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "panel_unavailable"


async def test_configure_without_the_frontend_set_up_does_not_raise(
    recorder_mock: Any,
    hass: HomeAssistant,
) -> None:
    """With no panel registry in hass.data at all the second text shows, no exception."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={})
    entry.add_to_hass(hass)
    hass.data.pop(frontend.DATA_PANELS, None)
    assert frontend.DATA_PANELS not in hass.data

    result = await _configure(hass, entry)

    assert result["reason"] == "panel_unavailable"


async def test_a_stale_bundle_hash_with_no_registered_panel_says_unavailable(
    recorder_mock: Any,
    hass: HomeAssistant,
) -> None:
    """The stored bundle hash is set before registration and can outlive the panel: never the test."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={})
    entry.add_to_hass(hass)
    hass.data[panel_api.DATA_BUNDLE_HASH] = "0123456789ab"
    assert not frontend.async_panel_exists(hass, panel_api.PANEL_URL_PATH)

    result = await _configure(hass, entry)

    assert result["reason"] == "panel_unavailable"


async def test_the_gear_stays(
    recorder_mock: Any,
    hass: HomeAssistant,
) -> None:
    """async_get_options_flow stays, so Home Assistant keeps showing the Configure gear (D-04)."""
    entry = MockConfigEntry(domain=DOMAIN, data={}, options={})
    entry.add_to_hass(hass)

    assert PowerGuesserConfigFlow.async_supports_options_flow(entry)
