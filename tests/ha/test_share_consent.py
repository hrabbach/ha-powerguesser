"""The power-window consent: one persisted option, one backend (Phase 16, Plan 16-08).

``share_power_window`` is a default-off consent of its own (D-14): written by the
panel command ``powerguesser/share/set_consent`` and by the options-flow step
``share`` through ``review_actions`` and never by any other option. Writing it
never reloads the entry (UI-SPEC S33) and never touches learning.
"""

from __future__ import annotations

import itertools
import re
from typing import Any

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import (
    CONF_SCHEDULE_TIME,
    CONF_SHARE_NAMES,
    CONF_SHARE_WINDOW,
    DOMAIN,
    ISSUE_LEARNING_CAPPED,
)
from custom_components.powerguesser.engine.export.schema import validate_bundle
from custom_components.powerguesser.learning import LearningSupervisor
from tests.conftest import async_set_power, async_setup_via_flow
from tests.ha.share_helpers import async_build_bundle, async_setup_share

_IDS = itertools.count(1)


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _state(ws: Any) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


async def _set_consent(ws: Any, value: Any) -> dict[str, Any]:
    return await _send(ws, {"type": "powerguesser/share/set_consent", "window": value})


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup(
    hass: HomeAssistant, energy_manager: Any, std_prefs: dict[str, Any]
) -> Any:
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


def _suggested(result: dict[str, Any]) -> dict[str, Any]:
    """The suggested values of a form's schema keys."""
    return {
        key.schema: key.description.get("suggested_value")
        for key in result["data_schema"].schema
        if isinstance(getattr(key, "description", None), dict)
    }


# ---------------------------------------------------------------------------
# Task 1: one backend for the panel toggle and the options-flow mirror
# ---------------------------------------------------------------------------


def test_share_window_options_merges_and_rejects_non_bool() -> None:
    """Only a real bool is written; other option keys are preserved."""
    assert review_actions.share_window_options({}, True) == {"share_power_window": True}
    merged = review_actions.share_window_options({CONF_SHARE_NAMES: True, "x": 1}, False)
    assert merged == {CONF_SHARE_NAMES: True, "x": 1, CONF_SHARE_WINDOW: False}
    for bad in ("true", "yes", 1, 0, None, [], {}):
        with pytest.raises(ValueError):
            review_actions.share_window_options({}, bad)


async def test_default_off(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A fresh entry has no share_power_window key and consent.window is False."""
    entry = await _setup(hass, energy_manager, std_prefs)
    assert CONF_SHARE_WINDOW not in entry.options
    ws = await hass_ws_client(hass)
    assert (await _state(ws))["consent"] == {"window": False}


async def test_set_consent_panel(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The panel command writes the option, answers null and never reloads the entry."""
    entry = await _setup(hass, energy_manager, std_prefs)
    share_before = entry.runtime_data.share
    ws = await hass_ws_client(hass)

    answer = await _set_consent(ws, True)
    assert answer["success"] is True and answer["result"] is None, answer
    assert entry.options[CONF_SHARE_WINDOW] is True
    assert (await _state(ws))["consent"] == {"window": True}
    assert entry.state.value == "loaded"
    assert entry.runtime_data.share is share_before

    answer = await _set_consent(ws, False)
    assert answer["success"] is True and answer["result"] is None, answer
    assert entry.options[CONF_SHARE_WINDOW] is False
    assert (await _state(ws))["consent"] == {"window": False}
    assert entry.state.value == "loaded"
    assert entry.runtime_data.share is share_before


async def test_set_consent_rejects_non_bool(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A non-bool value is refused by the schema and the option stays unchanged."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    for bad in ("yes", "true", 1, None):
        answer = await _set_consent(ws, bad)
        assert answer["success"] is False, answer
        assert answer["error"]["code"] == "invalid_format", answer
    assert CONF_SHARE_WINDOW not in entry.options


async def test_set_consent_not_loaded(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """With the entry unloaded the command answers not_loaded."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    answer = await _set_consent(ws, True)
    assert answer["success"] is False
    assert answer["error"]["code"] == "not_loaded", answer


async def test_options_flow_share_step(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The init menu lists share last; the step suggests the current value and writes it."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"][-1] == "share"

    shown = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "share"}
    )
    assert shown["type"] is FlowResultType.FORM and shown["step_id"] == "share"
    assert _suggested(shown) == {CONF_SHARE_WINDOW: False}

    saved = await hass.config_entries.options.async_configure(
        shown["flow_id"], {CONF_SHARE_WINDOW: False}
    )
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_SHARE_WINDOW] is False
    assert (await _state(ws))["consent"] == {"window": False}

    again = await hass.config_entries.options.async_init(entry.entry_id)
    shown = await hass.config_entries.options.async_configure(
        again["flow_id"], {"next_step_id": "share"}
    )
    saved = await hass.config_entries.options.async_configure(
        shown["flow_id"], {CONF_SHARE_WINDOW: True}
    )
    assert saved["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_SHARE_WINDOW] is True
    assert (await _state(ws))["consent"] == {"window": True}
    assert entry.state.value == "loaded"


async def test_options_flow_share_keeps_other_options(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Finishing the share step keeps every other stored option."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry, options={CONF_SHARE_NAMES: True, CONF_SCHEDULE_TIME: "04:00:00"}
    )
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    shown = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "share"}
    )
    await hass.config_entries.options.async_configure(
        shown["flow_id"], {CONF_SHARE_WINDOW: True}
    )
    assert dict(entry.options) == {
        CONF_SHARE_NAMES: True,
        CONF_SCHEDULE_TIME: "04:00:00",
        CONF_SHARE_WINDOW: True,
    }


async def test_same_value_both_surfaces(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A panel write shows in the options step and an options write shows in share/state."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    assert (await _set_consent(ws, True))["success"] is True
    result = await hass.config_entries.options.async_init(entry.entry_id)
    shown = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "share"}
    )
    assert _suggested(shown) == {CONF_SHARE_WINDOW: True}
    await hass.config_entries.options.async_configure(
        shown["flow_id"], {CONF_SHARE_WINDOW: False}
    )
    assert (await _state(ws))["consent"] == {"window": False}


# ---------------------------------------------------------------------------
# Task 2: the window ships only under its own consent, read at build start
# ---------------------------------------------------------------------------

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_EPOCH_MS = re.compile(r"\d{13}")


async def test_window_absent_by_default(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """With the default option a build has window null and no window section (SC3)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    assert CONF_SHARE_WINDOW not in entry.options
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    assert built["bundle"]["window"] is None
    assert validate_bundle(built["bundle"]) == []
    manifest = entry.runtime_data.share.latest_manifest()
    assert manifest is not None
    assert [s["id"] for s in manifest["sections"]] == ["signatures", "traces", "validation"]
    assert manifest["inputs"]["consent"] is False
    assert manifest["window"] is None


async def test_window_present_when_consented(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """After the admin turns the consent on, the next build carries the relative window (SC3)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    assert (await _set_consent(ws, True))["success"] is True

    built = await async_build_bundle(hass, entry, client)
    bundle = built["bundle"]
    window = bundle["window"]
    assert window is not None
    assert window["step_s"] >= 300
    assert len(window["gross_w"]) == len(window["residual_w"]) > 0
    assert set(window) == {"step_s", "gross_w", "residual_w"}
    assert validate_bundle(bundle) == []
    # Relative offsets only: no absolute time or date anywhere in the bytes.
    assert _ISO_DATE.search(built["text"]) is None
    assert _EPOCH_MS.search(built["text"]) is None

    manifest = entry.runtime_data.share.latest_manifest()
    assert manifest is not None
    assert manifest["inputs"]["consent"] is True
    section = next(s for s in manifest["sections"] if s["id"] == "window")
    assert section["n"] == len(window["gross_w"])
    assert manifest["window"] == {"n": len(window["gross_w"])}
    state = (await _send(ws, {"type": "powerguesser/share/state"}))["result"]["state"]
    assert state["stale"] is None
    assert [s["id"] for s in state["build"]["sections"]][-1] == "window"


async def test_names_opt_in_does_not_enable_window(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """share_entity_names on, share_power_window absent: the bundle has no window (D-10, D-14)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SHARE_NAMES: True}
    )
    await hass.async_block_till_done()
    assert CONF_SHARE_WINDOW not in entry.options
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    assert built["bundle"]["window"] is None
    manifest = entry.runtime_data.share.latest_manifest()
    assert manifest is not None and manifest["inputs"]["consent"] is False


# ---------------------------------------------------------------------------
# Task 2: the share toggle's isolation from learning
# ---------------------------------------------------------------------------


async def test_share_toggle_keeps_learning_cap(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A share-window toggle leaves a per-run cap and its Repairs issue alone (D-14, T-16-45)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    calls = {"n": 0}
    original = LearningSupervisor.async_settings_changed

    async def counting(self: LearningSupervisor) -> None:
        calls["n"] += 1
        await original(self)

    monkeypatch.setattr(LearningSupervisor, "async_settings_changed", counting)

    data = dict(supervisor.coordinator.data)
    data["status"] = "capped"
    data["last_error"] = "cap_reached: run_input"
    supervisor.coordinator.data = data
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_LEARNING_CAPPED,
        is_fixable=False,
        is_persistent=False,
        config_entry_id=entry.entry_id,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_LEARNING_CAPPED,
        translation_placeholders={"cap": "run_input", "limit": "1000"},
    )
    issues = ir.async_get(hass)

    for value in (True, False, True):
        assert (await _set_consent(ws, value))["success"] is True
        await hass.async_block_till_done()
        assert supervisor.coordinator.data["status"] == "capped"
        assert supervisor.coordinator.data["last_error"] == "cap_reached: run_input"
        assert issues.async_get_issue(DOMAIN, ISSUE_LEARNING_CAPPED) is not None
        assert calls["n"] == 0
    # The options-flow mirror goes through the same listener.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    shown = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "share"}
    )
    await hass.config_entries.options.async_configure(
        shown["flow_id"], {CONF_SHARE_WINDOW: False}
    )
    await hass.async_block_till_done()
    assert supervisor.coordinator.data["status"] == "capped"
    assert issues.async_get_issue(DOMAIN, ISSUE_LEARNING_CAPPED) is not None
    assert calls["n"] == 0

    # Control: any other option change still re-evaluates learning and clears the cap.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SCHEDULE_TIME: "04:00:00"}
    )
    await hass.async_block_till_done()
    assert calls["n"] == 1
    assert supervisor.coordinator.data["status"] != "capped"
    assert issues.async_get_issue(DOMAIN, ISSUE_LEARNING_CAPPED) is None


# ---------------------------------------------------------------------------
# Quick 261209-emr: only a real True is consent, on every read surface
# ---------------------------------------------------------------------------

_NON_BOOL_STORED = ("true", "false", "on", 1)


async def _store_raw(hass: HomeAssistant, entry: Any, value: Any) -> None:
    """Store ``value`` as the raw option, bypassing the guarded writers."""
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SHARE_WINDOW: value}
    )
    await hass.async_block_till_done()


@pytest.mark.parametrize("stored", _NON_BOOL_STORED)
async def test_non_bool_stored_reads_off(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    stored: Any,
) -> None:
    """A stored string or int is never consent: share/state and the options step read OFF."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await _store_raw(hass, entry, stored)
    ws = await hass_ws_client(hass)
    assert (await _state(ws))["consent"] == {"window": False}

    result = await hass.config_entries.options.async_init(entry.entry_id)
    shown = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "share"}
    )
    assert _suggested(shown) == {CONF_SHARE_WINDOW: False}


@pytest.mark.parametrize(
    ("stored", "written"), [("true", False), ("false", True), ("false", False), (1, False)]
)
async def test_panel_write_heals_non_bool(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    stored: Any,
    written: bool,
) -> None:
    """A panel write over a stored non-bool rewrites it to a real bool."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await _store_raw(hass, entry, stored)
    ws = await hass_ws_client(hass)
    assert (await _set_consent(ws, written))["success"] is True
    assert entry.options[CONF_SHARE_WINDOW] is written


async def test_false_write_on_fresh_entry_is_noop(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Writing the effective False on an absent key keeps the key absent."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert (await _set_consent(ws, False))["success"] is True
    assert CONF_SHARE_WINDOW not in entry.options


async def test_window_absent_when_stored_truthy_string(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A stored "true" ships no window: manifest consent False and window None."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    await _store_raw(hass, entry, "true")
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    assert built["bundle"]["window"] is None
    manifest = entry.runtime_data.share.latest_manifest()
    assert manifest is not None
    assert manifest["inputs"]["consent"] is False
    assert manifest["window"] is None
