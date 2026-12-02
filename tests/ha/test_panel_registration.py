"""HA tests for PowerGuesser panel registration and the static bundle.

Plan 10-01 Task 1 tracer: the admin's sidebar lists PowerGuesser, the panel loads
from a content-hashed committed bundle, the static route serves exactly those
bytes and the admin ``powerguesser/info`` command answers with the same hash and
API version (PANEL-01, PANEL-06; D-03, D-04, D-09).

Plan 10-01 Task 2 lifecycle: reload x3 leaves one panel and one static route,
unload removes and a later setup re-adds the panel, a failing registration or an
unreadable bundle cannot break setup, and the D-03 manifest split is pinned.

Per D-04 (amended 2026-11-28) every test runs the REAL registration; only
``test_failing_registration_does_not_break_setup`` patches the registration call.
"""

import copy
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any
from unittest.mock import patch

from homeassistant.components import frontend
from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_api
from tests.conftest import async_set_power, async_setup_via_flow

MODULE_URL_RE = re.compile(
    r"^/powerguesser_static/powerguesser-panel\.js\?v=([0-9a-f]{12})$"
)
REPO_ROOT = Path(__file__).resolve().parents[2]


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def test_panel_registered_with_module_url_and_bundle_hash(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The panel registers with a ?v=<hash> module_url served from the committed bundle."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    await async_setup_via_flow(hass)

    panels = hass.data[frontend.DATA_PANELS]
    panel = panels[panel_api.PANEL_URL_PATH]
    assert isinstance(panel, frontend.Panel)
    assert panel.component_name == "custom"
    assert panel.require_admin is True
    assert panel.sidebar_icon == panel_api.SIDEBAR_ICON

    custom = panel.config["_panel_custom"]
    assert custom["name"] == panel_api.WEBCOMPONENT
    match = MODULE_URL_RE.match(custom["module_url"])
    assert match is not None, custom["module_url"]
    hash12 = match.group(1)

    # The committed bundle bytes hash to that exact ?v= value.
    bundle_bytes = await hass.async_add_executor_job(
        panel_api.BUNDLE_PATH.read_bytes
    )
    assert hashlib.sha256(bundle_bytes).hexdigest()[: panel_api.HASH_LEN] == hash12

    # The static route serves exactly the committed bytes.
    client = await hass_client()
    resp = await client.get(panel_api.STATIC_URL)
    assert resp.status == 200
    assert await resp.read() == bundle_bytes

    # The admin websocket command answers with the same hash and API version.
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/info"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    assert answer["result"]["api_version"] == panel_api.API_VERSION
    assert answer["result"]["bundle_hash"] == hash12


async def test_reload_three_times_leaves_one_panel(
    recorder_mock: Any,
    hass: HomeAssistant,
    caplog: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Three reloads leave exactly one powerguesser panel and one static route."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)

    resources_after_first = len(hass.http.app.router.resources())

    caplog.set_level(logging.WARNING)
    for _ in range(3):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    panels = hass.data[frontend.DATA_PANELS]
    assert [k for k in panels if k == panel_api.PANEL_URL_PATH] == [
        panel_api.PANEL_URL_PATH
    ]
    # The static route is registered once per process and not duplicated.
    assert len(hass.http.app.router.resources()) == resources_after_first
    assert "Overwriting" not in caplog.text
    assert "Removing unknown" not in caplog.text


async def test_unload_removes_panel_and_setup_readds_it(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """async_unload removes the panel; a following setup re-adds it unchanged."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    module_url = hass.data[frontend.DATA_PANELS][panel_api.PANEL_URL_PATH].config[
        "_panel_custom"
    ]["module_url"]

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert panel_api.PANEL_URL_PATH not in hass.data[frontend.DATA_PANELS]

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert (
        hass.data[frontend.DATA_PANELS][panel_api.PANEL_URL_PATH].config[
            "_panel_custom"
        ]["module_url"]
        == module_url
    )


async def test_failing_registration_does_not_break_setup(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    caplog: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A registration that raises logs one warning and the integration still loads."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)

    caplog.set_level(logging.WARNING)
    with patch(
        "custom_components.powerguesser.panel_api.panel_custom.async_register_panel",
        side_effect=ValueError("duplicate panel path"),
    ):
        entry = await async_setup_via_flow(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert "PowerGuesser panel not registered" in caplog.text

    # The websocket commands are still registered and answer an admin.
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/info"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    assert answer["result"]["api_version"] == panel_api.API_VERSION


async def test_unreadable_bundle_hash_does_not_break_setup(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    caplog: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unreadable bundle leaves the entry loaded, no panel, and a null hash."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    assert panel_api.PANEL_URL_PATH in hass.data[frontend.DATA_PANELS]

    caplog.set_level(logging.WARNING)
    with patch(
        "custom_components.powerguesser.panel_api.bundle_hash",
        side_effect=OSError("bundle unreadable"),
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert "PowerGuesser panel not registered" in caplog.text
    assert panel_api.PANEL_URL_PATH not in hass.data[frontend.DATA_PANELS]

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/info"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    assert answer["result"]["api_version"] == panel_api.API_VERSION
    # Never the hash of an earlier setup (D-09).
    assert answer["result"]["bundle_hash"] is None


def test_manifest_dependency_split() -> None:
    """The D-03 manifest split is pinned exactly."""
    manifest = json.loads(
        (
            REPO_ROOT
            / "custom_components"
            / "powerguesser"
            / "manifest.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest["dependencies"] == ["energy", "http", "recorder", "websocket_api"]
    assert manifest["after_dependencies"] == ["frontend", "panel_custom"]
