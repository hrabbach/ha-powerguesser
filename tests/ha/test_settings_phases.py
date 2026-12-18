"""The Phase power card: mapping, refusals, clear, invert, check, rename (Plan 22-09).

SET-04, D-10, D-14 and owner decision D-24. The panel's phase mapping goes through
:func:`settings_actions.async_save_phases`, which lifts the options flow's own rules
(``phase_mapping_errors``, ``phase_check``, ``merge_phases``) and adds the D-24
power-sensor rule for a typed entity id. These cases prove:

- the read model's shape (the three ids, the invert flag, the server-built sorted
  choice list and its truncation flag, the ``phases`` section token);
- a mapping lands in ``entry.options`` where the options flow reads it, with no
  reload and with one hub rebuild plus one settings-changed pass;
- the flow's refusal codes and precedence (``duplicate_phase`` first, then the
  fixed l1/l2/l3 order) and the D-24 ``not_power_sensor`` rule;
- clearing drops all four keys in one write; the explicit Invert value is what is
  saved and the check never changes it;
- the live check is read-only and answers all four results;
- a stale tab can never undo the ``hub.py`` phase-id rename rewrite (D-14);
- the 300-entry cap plus the typed-id route (D-24).
"""

from __future__ import annotations

import itertools
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from pytest_homeassistant.common import MockConfigEntry

from custom_components.powerguesser import panel_views, settings, settings_actions
from custom_components.powerguesser.const import (
    BUFFER_DIR,
    BUFFER_FILE,
    CONF_INVERT_PHASES,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    DOMAIN,
    SIGNAL_PREFS_UPDATED,
)
from custom_components.powerguesser.engine.reader import load_phase_sign, open_readonly
from tests.conftest import (
    async_flush_buffer,
    async_read_buffer,
    async_set_power,
    async_setup_via_flow,
)

_IDS = itertools.count(1)

PHASES_STATE = "powerguesser/settings/phases/state"
PHASES_SAVE = "powerguesser/settings/phases/save"
PHASES_CHECK = "powerguesser/settings/phases/check"

_PHASE_KEYS = (CONF_PHASE_L1, CONF_PHASE_L2, CONF_PHASE_L3, CONF_INVERT_PHASES)


def _set_std_powers(hass: HomeAssistant) -> None:
    """The standard sources plus three unmetered phase sensors."""
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.l1_power", 500)
    async_set_power(hass, "sensor.l2_power", 500)
    async_set_power(hass, "sensor.l3_power", 500)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


async def _read(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": PHASES_STATE})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _save(ws: Any, fields: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": PHASES_SAVE, **fields})
    return await ws.receive_json()


async def _check(ws: Any, fields: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": PHASES_CHECK, **fields})
    return await ws.receive_json()


def _spy_rebuild(hub: Any, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Count the hub's ``async_request_rebuild`` calls (SET-07, D-07)."""
    calls: list[int] = [0]
    original = hub.async_request_rebuild

    def _spy() -> None:
        calls[0] += 1
        original()

    monkeypatch.setattr(hub, "async_request_rebuild", _spy)
    return calls


def _phase_options(entry: Any) -> dict[str, Any]:
    return {key: entry.options.get(key) for key in _PHASE_KEYS}


async def _map(
    ws: Any,
    l1: str | None = None,
    l2: str | None = None,
    l3: str | None = None,
    invert: bool = False,
) -> dict[str, Any]:
    """Read the section token, then save the three ids and the invert flag."""
    state = await _read(ws)
    answer = await _save(
        ws,
        {"l1": l1, "l2": l2, "l3": l3, "invert": invert, "expect": state["expect"]},
    )
    assert answer["result"]["ok"] is True, answer
    return answer


# ---------------------------------------------------------------------------
# Task 1: the read model, mapping, refusals and the flow/panel parity
# ---------------------------------------------------------------------------


async def test_state_answers_the_saved_ids_choices_and_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """No mapping: null ids, invert false, every power sensor sorted, a token."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _read(ws)

    assert state["l1"] is None
    assert state["l2"] is None
    assert state["l3"] is None
    assert state["invert"] is False
    assert state["truncated"] is False
    # Every power sensor in the state machine, as {id, label} with the friendly
    # name or the id, sorted by the casefolded label then the id (the server's own
    # rule; the label is a plain string, never markup).
    expected = [
        {
            "id": s.entity_id,
            "label": str(s.attributes.get("friendly_name") or s.entity_id),
        }
        for s in hass.states.async_all("sensor")
        if settings_actions.is_power_sensor(hass, s.entity_id)
    ]
    expected.sort(key=lambda row: (row["label"].casefold(), row["id"]))
    assert state["choices"] == expected
    assert len({c["id"] for c in state["choices"]}) == len(state["choices"])
    assert len(state["expect"]) == settings.SECTION_TOKEN_LEN
    assert state["expect"] == settings.section_token(entry, settings.PHASE_SECTION)


# --- The grid-meter line (D-14) ------------------------------------------------

_GRID_KEYS = frozenset(
    {
        "l1",
        "l2",
        "l3",
        "invert",
        "choices",
        "truncated",
        "expect",
        "grid_device_sensors",
    }
)


def _meter_device(hass: HomeAssistant, key: str) -> str:
    """Register a device of another integration and return its id."""
    holder = MockConfigEntry(domain="test_domain", data={})
    holder.add_to_hass(hass)
    return (
        dr.async_get(hass)
        .async_get_or_create(
            config_entry_id=holder.entry_id,
            identifiers={("test_domain", key)},
        )
        .id
    )


def _meter_sensor(
    hass: HomeAssistant,
    device_id: str,
    object_id: str,
    *,
    platform: str = "test_domain",
    disabled: bool = False,
    power: bool = True,
) -> None:
    """A registry sensor on a device, a power sensor unless ``power`` is False."""
    er.async_get(hass).async_get_or_create(
        "sensor",
        platform,
        object_id,
        suggested_object_id=object_id,
        device_id=device_id,
        original_device_class="power" if power else "energy",
        disabled_by=er.RegistryEntryDisabler.USER if disabled else None,
    )


async def test_state_names_the_power_sensors_on_the_grid_meters_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Three meter sensors on the grid device: the rows, sorted by id, not the grid sensor."""
    device = _meter_device(hass, "meter_123")
    for object_id in ("grid_power", "meter_l3", "meter_l1", "meter_l2"):
        _meter_sensor(hass, device, object_id)
    # A friendly name is the label; markup in it stays a plain string (T-23-06).
    hass.states.async_set(
        "sensor.meter_l2", "1", {"friendly_name": "<b>L2</b> & \"co\""}
    )
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _read(ws)

    ids = [row["id"] for row in state["grid_device_sensors"]]
    assert ids == ["sensor.meter_l1", "sensor.meter_l2", "sensor.meter_l3"]
    assert "sensor.grid_power" not in ids
    assert [row["label"] for row in state["grid_device_sensors"]] == [
        "sensor.meter_l1",
        "<b>L2</b> & \"co\"",
        "sensor.meter_l3",
    ]
    assert all(set(row) == {"id", "label"} for row in state["grid_device_sensors"])


async def test_state_searches_the_next_grid_meter_when_the_first_has_no_other_power_sensor(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Two grid sources: the first device holds only its own sensor, the second answers."""
    first = _meter_device(hass, "dev1")
    _meter_sensor(hass, first, "grid_power")
    second = _meter_device(hass, "dev2")
    _meter_sensor(hass, second, "grid_sub")
    _meter_sensor(hass, second, "meter_l1")
    prefs = dict(std_prefs)
    prefs["energy_sources"] = [
        {"type": "grid", "stat_rate": "sensor.grid_power"},
        {"type": "grid", "stat_rate": "sensor.grid_sub"},
        {"type": "solar", "stat_rate": "sensor.solar_power"},
        {"type": "battery", "stat_rate": "sensor.battery_power"},
    ]
    energy_manager.data = prefs
    _set_std_powers(hass)
    async_set_power(hass, "sensor.grid_sub", 200)
    await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    state = await _read(ws)

    assert [row["id"] for row in state["grid_device_sensors"]] == ["sensor.meter_l1"]


async def test_state_answers_an_empty_list_without_a_device_or_another_power_sensor(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """No registry device, or a device with nothing else to name: an empty list."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert (await _read(ws))["grid_device_sensors"] == []

    # The grid sensor now sits on a device that holds only an energy sensor.
    device = _meter_device(hass, "lonely")
    _meter_sensor(hass, device, "grid_power")
    _meter_sensor(hass, device, "meter_energy", power=False)
    assert (await _read(ws))["grid_device_sensors"] == []


async def test_state_leaves_out_powerguesser_sensors_and_disabled_entities(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Our own sensors and disabled entities on the device are not suggestions."""
    device = _meter_device(hass, "meter_9")
    _meter_sensor(hass, device, "grid_power")
    _meter_sensor(hass, device, "meter_l1")
    _meter_sensor(hass, device, "ours_power", platform=DOMAIN)
    _meter_sensor(hass, device, "meter_off", disabled=True)
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _read(ws)

    assert [row["id"] for row in state["grid_device_sensors"]] == ["sensor.meter_l1"]


async def test_the_phases_read_model_has_the_old_keys_plus_the_grid_sensors(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The key set is pinned, also for a hub that has no config entry."""
    from types import SimpleNamespace

    assert panel_views.PHASES_VIEW_KEYS == _GRID_KEYS
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert set(await _read(ws)) == _GRID_KEYS

    bare = panel_views.phases_settings_view(SimpleNamespace(hass=hass, entry=None))
    assert set(bare) == _GRID_KEYS
    assert bare["grid_device_sensors"] == []
    assert panel_views.phases_settings_view(SimpleNamespace())["grid_device_sensors"] == []


async def test_save_maps_a_phase_without_a_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A mapping lands in entry.options, fires one rebuild and one settings pass."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    rebuilds = _spy_rebuild(hub, monkeypatch)
    passes: list[int] = [0]
    original = hub.learning.async_settings_changed

    async def _spy() -> None:
        passes[0] += 1
        await original()

    monkeypatch.setattr(hub.learning, "async_settings_changed", _spy)

    state = await _read(ws)
    answer = await _save(
        ws,
        {"l1": "sensor.l1_power", "l2": None, "l3": None, "invert": False, "expect": state["expect"]},
    )
    await hass.async_block_till_done()

    assert answer["result"]["ok"] is True
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"
    assert CONF_INVERT_PHASES not in entry.options
    # The update listener's phase-subset branch rebuilds once and then ALSO awaits
    # the settings pass (no else/return in __init__.py).
    assert rebuilds[0] == 1
    assert passes[0] == 1


async def test_refusals_keep_the_flow_codes_and_precedence(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """duplicate_phase (base) first, then the fixed l1/l2/l3 order; nothing written."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)
    expect = (await _read(ws))["expect"]

    def _refusal(answer: dict[str, Any]) -> dict[str, Any]:
        assert answer["result"]["ok"] is False, answer
        return answer["result"]["refused"]

    # A duplicate is a card-level refusal (field null).
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": "sensor.l1_power",
            "l3": None,
            "invert": False,
            "expect": expect,
        },
    )
    assert _refusal(answer) == {"code": "duplicate_phase", "field": None}

    # A duplicate wins even when another field also fails.
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": "sensor.l1_power",
            "l3": "sensor.powerguesser_gross_power",
            "invert": False,
            "expect": expect,
        },
    )
    assert _refusal(answer) == {"code": "duplicate_phase", "field": None}

    # A PowerGuesser sensor lands on its own field.
    answer = await _save(
        ws,
        {
            "l1": "sensor.powerguesser_gross_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": expect,
        },
    )
    assert _refusal(answer) == {"code": "phase_self_reference", "field": CONF_PHASE_L1}

    # A source lands on its own field.
    answer = await _save(
        ws,
        {
            "l1": "sensor.grid_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": expect,
        },
    )
    assert _refusal(answer) == {"code": "phase_is_source", "field": CONF_PHASE_L1}

    # A metered device is a source too.
    answer = await _save(
        ws,
        {
            "l1": None,
            "l2": "sensor.washer_power",
            "l3": None,
            "invert": False,
            "expect": expect,
        },
    )
    assert _refusal(answer) == {"code": "phase_is_source", "field": CONF_PHASE_L2}

    # When two fields fail, the earlier of l1/l2/l3 wins.
    answer = await _save(
        ws,
        {
            "l1": None,
            "l2": "sensor.powerguesser_gross_power",
            "l3": "sensor.grid_power",
            "invert": False,
            "expect": expect,
        },
    )
    assert _refusal(answer) == {"code": "phase_self_reference", "field": CONF_PHASE_L2}

    assert dict(entry.options) == before


async def test_the_stored_mapping_keeps_its_shape(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The stored phase keys and values are a literal: the 0.6.x/0.7.0 shape (FLOW-03)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    await _map(ws, l1="sensor.l1_power")
    await hass.async_block_till_done()
    assert _phase_options(entry) == {
        CONF_PHASE_L1: "sensor.l1_power",
        CONF_PHASE_L2: None,
        CONF_PHASE_L3: None,
        CONF_INVERT_PHASES: None,
    }
    assert dict(entry.options) == {"phase_l1": "sensor.l1_power"}

    await _map(
        ws,
        l1="sensor.l1_power",
        l2="sensor.l2_power",
        l3="sensor.l3_power",
        invert=True,
    )
    await hass.async_block_till_done()
    assert dict(entry.options) == {
        "phase_l1": "sensor.l1_power",
        "phase_l2": "sensor.l2_power",
        "phase_l3": "sensor.l3_power",
        "invert_phases": True,
    }


# ---------------------------------------------------------------------------
# Task 2: the live check, clearing, invert, the rename proof and D-24
# ---------------------------------------------------------------------------


async def test_check_answers_every_result_and_never_writes(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """ok / inverted / mismatch / skipped, read-only (S77)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)

    # ok: the mapped phase equals grid power.
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.l1_power", 500)
    answer = await _check(ws, {"l1": "sensor.l1_power", "l2": None, "l3": None})
    assert answer["result"]["state"] == {"result": "ok", "phase_w": 500.0, "grid_w": 500.0}

    # inverted: the phase is the opposite sign of grid power.
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.l1_power", -300)
    async_set_power(hass, "sensor.l2_power", -300)
    async_set_power(hass, "sensor.l3_power", -400)
    answer = await _check(
        ws, {"l1": "sensor.l1_power", "l2": "sensor.l2_power", "l3": "sensor.l3_power"}
    )
    assert answer["result"]["state"] == {
        "result": "inverted",
        "phase_w": -1000.0,
        "grid_w": 1000.0,
    }

    # mismatch: a far-off sum.
    async_set_power(hass, "sensor.l1_power", 100)
    async_set_power(hass, "sensor.l2_power", 100)
    async_set_power(hass, "sensor.l3_power", 100)
    answer = await _check(
        ws, {"l1": "sensor.l1_power", "l2": "sensor.l2_power", "l3": "sensor.l3_power"}
    )
    assert answer["result"]["state"] == {
        "result": "mismatch",
        "phase_w": 300.0,
        "grid_w": 1000.0,
    }

    # skipped: no mapped phase (the grid reading is still reported, but nothing can
    # be compared).
    answer = await _check(ws, {"l1": None, "l2": None, "l3": None})
    assert answer["result"]["state"]["result"] == "skipped"
    assert answer["result"]["state"]["phase_w"] is None

    # skipped: a mapped phase but no grid reading.
    hass.states.async_set("sensor.grid_power", "unavailable", {})
    answer = await _check(ws, {"l1": "sensor.l1_power", "l2": None, "l3": None})
    assert answer["result"]["state"] == {
        "result": "skipped",
        "phase_w": 100.0,
        "grid_w": None,
    }

    assert dict(entry.options) == before


async def test_check_honours_a_cleared_field_over_the_stored_mapping(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A field the card sent as ``null`` is a clear request, not the stored id.

    Regression for WR-01: the live check builds its ``mapped`` dict from the
    message's WIRE keys (``l1``/``l2``/``l3``) but used to test the fallback
    against the OPTION keys (``phase_l1``/...), so ``key not in msg`` was always
    true and the stored id was re-inserted for every field the card sent as
    ``null``. The card always sends all three (``null`` for an unmapped select),
    so clearing one of several phases reported on a mapping the admin was not
    about to save. The pre-existing cases all run with NO stored mapping, which is
    why this slipped.
    """
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    # Store L1 + L2; grid power reads their sum, so the stored mapping checks ok.
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.l1_power", 500)
    async_set_power(hass, "sensor.l2_power", 500)
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": "sensor.l2_power",
            "l3": None,
            "invert": False,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer
    assert entry.options[CONF_PHASE_L2] == "sensor.l2_power"

    # The card now CLEARS L2 and checks only L1. The stored L2 must not be added
    # back, so phase_w is 500 against a 1000 W grid reading -> mismatch.
    answer = await _check(ws, {"l1": "sensor.l1_power", "l2": None, "l3": None})
    assert answer["result"]["state"] == {
        "result": "mismatch",
        "phase_w": 500.0,
        "grid_w": 1000.0,
    }

    # A field the message OMITS entirely still falls back to the stored value
    # (the schema keeps all three optional), so both stored phases are read and
    # the sum matches the grid.
    answer = await _check(ws, {"l1": "sensor.l1_power"})
    assert answer["result"]["state"] == {
        "result": "ok",
        "phase_w": 1000.0,
        "grid_w": 1000.0,
    }

    # The check never wrote.
    assert entry.options[CONF_PHASE_L2] == "sensor.l2_power"


async def test_clearing_drops_all_four_keys(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With a mapping saved, three nulls remove the ids AND invert in one write."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": "sensor.l2_power",
            "l3": None,
            "invert": True,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True
    assert entry.options[CONF_INVERT_PHASES] is True

    state = await _read(ws)
    answer = await _save(
        ws,
        {"l1": None, "l2": None, "l3": None, "invert": False, "expect": state["expect"]},
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True
    assert _phase_options(entry) == {
        CONF_PHASE_L1: None,
        CONF_PHASE_L2: None,
        CONF_PHASE_L3: None,
        CONF_INVERT_PHASES: None,
    }
    assert entry.options == {}


async def test_invert_is_the_explicit_value_and_the_check_never_changes_it(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The explicit checkbox value wins; a check never touches it (A-5, C4)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": True,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True
    assert entry.options[CONF_INVERT_PHASES] is True

    # A check (inverted reading) must not touch the stored invert flag.
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.l1_power", -300)
    await _check(ws, {"l1": "sensor.l1_power", "l2": None, "l3": None})
    await hass.async_block_till_done()
    assert entry.options[CONF_INVERT_PHASES] is True

    # And an explicit False removes it, even though the stored value was True.
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True
    assert CONF_INVERT_PHASES not in entry.options


async def test_a_stale_tab_cannot_undo_the_rename_rewrite(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """After a mapped sensor is renamed, an old token+id save is refused (D-14)."""
    ent_reg = er.async_get(hass)
    ent_reg.async_get_or_create(
        "sensor", "demo", "l1_power", suggested_object_id="l1_power"
    )
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _read(ws)
    stale_token = state["expect"]
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": stale_token,
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True

    # hub.py's rename rewrite moves the stored id in place.
    ent_reg.async_update_entity("sensor.l1_power", new_entity_id="sensor.meter_l1_power")
    await hass.async_block_till_done()
    assert entry.options[CONF_PHASE_L1] == "sensor.meter_l1_power"

    # A stale tab replaying its old token and old id is refused, and the rewrite
    # is intact.
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": stale_token,
        },
    )
    assert answer["result"]["refused"] == {"code": "conflict", "field": None}
    assert entry.options[CONF_PHASE_L1] == "sensor.meter_l1_power"


async def test_the_choice_list_is_capped_and_a_typed_id_reaches_beyond_it(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """301 power sensors: the list holds 300, truncated; a typed id still saves."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    def _count() -> int:
        return sum(
            1
            for s in hass.states.async_all("sensor")
            if settings_actions.is_power_sensor(hass, s.entity_id)
        )

    index = 0
    while _count() <= panel_views.CHOICES_MAX:
        async_set_power(hass, f"sensor.zzps_{index:03d}", 100)
        index += 1
    assert _count() == panel_views.CHOICES_MAX + 1
    # The largest id sorts last, so it is guaranteed to be cut from the list.
    typed_id = f"sensor.zzps_{index - 1:03d}"

    state = await _read(ws)
    assert state["truncated"] is True
    assert len(state["choices"]) == panel_views.CHOICES_MAX
    assert typed_id not in [c["id"] for c in state["choices"]]

    answer = await _save(
        ws,
        {"l1": typed_id, "l2": None, "l3": None, "invert": False, "expect": state["expect"]},
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True
    assert entry.options[CONF_PHASE_L1] == typed_id

    after = await _read(ws)
    assert after["l1"] == typed_id


async def test_a_typed_id_is_validated_like_a_picked_one(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A non-power typed id is refused on its field; a duplicate still wins."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)

    hass.states.async_set(
        "sensor.energy_meter", "5", {"device_class": "energy", "unit_of_measurement": "kWh"}
    )
    hass.states.async_set("light.kitchen", "on", {})

    for bad in ("sensor.energy_meter", "light.kitchen", "sensor.absent", "not-an-entity-id"):
        state = await _read(ws)
        answer = await _save(
            ws,
            {"l1": bad, "l2": None, "l3": None, "invert": False, "expect": state["expect"]},
        )
        assert answer["result"]["refused"] == {
            "code": "not_power_sensor",
            "field": CONF_PHASE_L1,
        }, bad

    # The same non-power id typed into two phases is a duplicate first.
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "light.kitchen",
            "l2": "light.kitchen",
            "l3": None,
            "invert": False,
            "expect": state["expect"],
        },
    )
    assert answer["result"]["refused"] == {"code": "duplicate_phase", "field": None}

    assert dict(entry.options) == before


async def test_only_the_stored_id_is_exempt_from_the_power_sensor_rule(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A vanished stored sensor still saves; a NEW non-power id is refused."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    hass.states.async_set("light.kitchen", "on", {})

    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True

    # The mapped sensor vanishes from the state machine.
    hass.states.async_remove("sensor.l1_power")
    await hass.async_block_till_done()
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": True,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer

    # Changing ANOTHER phase to a non-power id is refused on that field.
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": "light.kitchen",
            "l3": None,
            "invert": True,
            "expect": state["expect"],
        },
    )
    assert answer["result"]["refused"] == {
        "code": "not_power_sensor",
        "field": CONF_PHASE_L2,
    }

    # Replacing the stored id itself with a non-power id is refused too.
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "sensor.grid_power",
            "l2": None,
            "l3": None,
            "invert": True,
            "expect": state["expect"],
        },
    )
    # sensor.grid_power is a source, so the lifted source rule answers first.
    assert answer["result"]["refused"] == {
        "code": "phase_is_source",
        "field": CONF_PHASE_L1,
    }
    state = await _read(ws)
    answer = await _save(
        ws,
        {
            "l1": "light.kitchen",
            "l2": None,
            "l3": None,
            "invert": True,
            "expect": state["expect"],
        },
    )
    assert answer["result"]["refused"] == {
        "code": "not_power_sensor",
        "field": CONF_PHASE_L1,
    }
    # The stored (vanished) id is still what is saved.
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"


async def test_every_listed_choice_passes_the_power_sensor_test(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The list and the save share one test: a listed id is always accepted (D-24)."""
    await _setup(hass, energy_manager, std_prefs)
    choices, _truncated = panel_views.power_sensor_choices(hass)
    assert choices
    for choice in choices:
        assert settings_actions.is_power_sensor(hass, choice["id"]), choice


# --- The lifted rules as pure units (D-10, D-14) -----------------------------


async def test_the_section_token_moves_with_one_id_or_the_invert_flag(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The phases token hashes the raw ids and the invert flag (D-14, T-22-33)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    empty = settings.section_values(entry, settings.PHASE_SECTION)
    assert empty == {
        CONF_PHASE_L1: None,
        CONF_PHASE_L2: None,
        CONF_PHASE_L3: None,
        CONF_INVERT_PHASES: False,
    }
    token = settings.section_token(entry, settings.PHASE_SECTION)

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PHASE_L1: "sensor.l1_power"}
    )
    assert (
        settings.section_token(entry, settings.PHASE_SECTION) != token
    ), "one id moves the token"
    id_token = settings.section_token(entry, settings.PHASE_SECTION)

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_INVERT_PHASES: True}
    )
    assert (
        settings.section_token(entry, settings.PHASE_SECTION) != id_token
    ), "the invert flag moves the token too"


def test_merge_phases_drops_all_four_keys_and_never_stores_a_lone_invert() -> None:
    """merge_phases is the one storage rule the flow and the panel share (D-10)."""
    options = {
        "share_entity_names": True,
        CONF_PHASE_L1: "sensor.old",
        CONF_PHASE_L2: "sensor.old2",
        CONF_PHASE_L3: "sensor.old3",
        CONF_INVERT_PHASES: True,
    }
    # Clearing: all four keys are dropped in one write.
    assert settings_actions.merge_phases(options, {}, False) == {
        "share_entity_names": True
    }
    # A mapping with invert true stores the flag.
    merged = settings_actions.merge_phases(options, {CONF_PHASE_L1: "sensor.new"}, True)
    assert merged[CONF_PHASE_L1] == "sensor.new"
    assert CONF_PHASE_L2 not in merged
    assert merged[CONF_INVERT_PHASES] is True
    # An invert with no mapping is never stored (A-5, C4).
    assert settings_actions.merge_phases(
        options, {}, True
    ) == {"share_entity_names": True}
    # invert false removes a stored flag.
    assert CONF_INVERT_PHASES not in settings_actions.merge_phases(
        options, {CONF_PHASE_L1: "sensor.new"}, False
    )


def test_phase_check_without_a_hub_is_skipped(hass: HomeAssistant) -> None:
    """A missing hub answers skipped, never raises (the read path guard)."""
    result, phase_w, grid_w = settings_actions.phase_check(hass, None, {})
    assert str(result) == "skipped"
    assert phase_w is None
    assert grid_w is None


async def test_phase_mapping_errors_is_empty_for_a_clean_mapping(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A clean mapping produces no errors at all (the unit behind the save)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    assert (
        settings_actions.phase_mapping_errors(
            hass, hub, {CONF_PHASE_L1: "sensor.l1_power"}
        )
        == {}
    )
    # A mapping of nothing is not an error either.
    assert settings_actions.phase_mapping_errors(hass, hub, {}) == {}


async def test_the_save_refuses_a_non_boolean_invert_and_writes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A string or an int invert is refused by the schema, never coerced (S77)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)
    expect = (await _read(ws))["expect"]

    for bad in ("true", 1):
        await ws.send_json(
            {
                "id": next(_IDS),
                "type": PHASES_SAVE,
                "l1": "sensor.l1_power",
                "l2": None,
                "l3": None,
                "invert": bad,
                "expect": expect,
            }
        )
        answer = await ws.receive_json()
        assert answer["success"] is False, answer
        assert answer["error"]["code"] == "invalid_format", answer

    assert dict(entry.options) == before


async def test_the_save_and_the_check_bound_their_ids(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A 256-character id is refused by the schema (T-22-46); the check takes no extra field."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)
    expect = (await _read(ws))["expect"]
    long_id = "sensor." + "x" * 255

    await ws.send_json(
        {
            "id": next(_IDS),
            "type": PHASES_SAVE,
            "l1": long_id,
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": expect,
        }
    )
    answer = await ws.receive_json()
    assert answer["success"] is False and answer["error"]["code"] == "invalid_format"

    # The check's schema accepts no field besides the three ids.
    await ws.send_json(
        {"id": next(_IDS), "type": PHASES_CHECK, "l1": None, "invert": True}
    )
    answer = await ws.receive_json()
    assert answer["success"] is False and answer["error"]["code"] == "invalid_format"

    assert dict(entry.options) == before


async def test_a_save_of_the_stored_values_fires_no_listener_and_keeps_the_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The phases adjacency: an identical save writes nothing and fires nothing (SET-07)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    passes: list[int] = [0]
    original = hub.learning.async_settings_changed

    async def _spy() -> None:
        passes[0] += 1
        await original()

    monkeypatch.setattr(hub.learning, "async_settings_changed", _spy)

    state = await _read(ws)
    first = await _save(
        ws,
        {
            "l1": "sensor.l1_power",
            "l2": None,
            "l3": None,
            "invert": False,
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()
    assert first["result"]["ok"] is True
    assert passes[0] == 1

    state = await _read(ws)
    before_token = state["expect"]
    before_options = dict(entry.options)

    same = await _save(
        ws,
        {
            "l1": state["l1"],
            "l2": state["l2"],
            "l3": state["l3"],
            "invert": state["invert"],
            "expect": state["expect"],
        },
    )
    await hass.async_block_till_done()

    assert same["result"]["ok"] is True
    assert passes[0] == 1, "the identical save fired no listener pass"
    assert dict(entry.options) == before_options
    assert (await _read(ws))["expect"] == before_token


# ---------------------------------------------------------------------------
# Plan 23-02: the phase tests that used to open the options flow
# ---------------------------------------------------------------------------


async def test_map_l1_buffers_phase_channel(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Tracer test: mapping L1 in the panel buffers per-phase rows live without reload."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    # L1 power equals grid power so sum check is OK
    async_set_power(hass, "sensor.l1_power", 500)

    entry = await async_setup_via_flow(hass)
    original_hub = entry.runtime_data
    assert entry.state is ConfigEntryState.LOADED

    ws = await hass_ws_client(hass)
    await _map(ws, l1="sensor.l1_power")
    await hass.async_block_till_done()

    # Assert options saved, entry remains loaded, and hub object was preserved (no reload)
    assert entry.options == {CONF_PHASE_L1: "sensor.l1_power"}
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is original_hub

    # Update sensor.l1_power and flush buffer
    async_set_power(hass, "sensor.l1_power", 380)
    await hass.async_block_till_done()
    await async_flush_buffer(hass, entry)

    # Verify channel kind in SQLite
    def _read_channels() -> list[tuple[str, str, str]]:
        path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
        conn = open_readonly(path)
        try:
            cur = conn.execute("SELECT entity_id, role, kind FROM channels")
            return cur.fetchall()
        finally:
            conn.close()

    channels = await hass.async_add_executor_job(_read_channels)
    assert ("sensor.l1_power", "l1", "phase") in channels

    # Verify buffer row recorded
    samples_by_ch, _ = await async_read_buffer(hass)
    assert ("sensor.l1_power", "l1") in samples_by_ch
    rows = [val for _, val in samples_by_ch[("sensor.l1_power", "l1")]]
    assert 380 in rows

    # Also verify SampleIntervalSensor was dynamically registered
    interval_sensor = hass.states.get("sensor.powerguesser_l1_power_sample_interval")
    assert interval_sensor is not None


async def test_clear_phases_removes_interval_sensors(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Clearing mapped phases removes interval sensors and writes NULL rows."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    async_set_power(hass, "sensor.l1_power", 1000)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    # Map L1
    await _map(ws, l1="sensor.l1_power")
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    interval_eid = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.l1_power"
    )
    assert interval_eid is not None

    # Now save with nothing mapped to clear the phases
    await _map(ws)
    await hass.async_block_till_done()

    # The sample-interval sensor must be removed from the entity registry
    assert ent_reg.async_get_entity_id(
        "sensor", DOMAIN, "powerguesser_sample_interval_sensor.l1_power"
    ) is None

    # Verify channel got a NULL row in buffer
    await async_flush_buffer(hass, entry)
    samples_by_ch, _ = await async_read_buffer(hass)
    l1_samples = samples_by_ch.get(("sensor.l1_power", "l1"), [])
    assert len(l1_samples) > 0
    # Last sample was NULL
    assert l1_samples[-1][1] is None


async def test_phase_rename_updates_options(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Renaming a registered phase entity updates entry.options and keeps buffer channel."""
    ent_reg = er.async_get(hass)
    ent_reg.async_get_or_create(
        "sensor", "demo", "l1_power", suggested_object_id="l1_power"
    )

    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.l1_power", 500)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    await _map(ws, l1="sensor.l1_power")
    await hass.async_block_till_done()
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"

    # Rename sensor.l1_power to sensor.meter_l1_power
    ent_reg.async_update_entity(
        "sensor.l1_power", new_entity_id="sensor.meter_l1_power"
    )
    await hass.async_block_till_done()

    # entry.options should now be updated to sensor.meter_l1_power
    assert entry.options[CONF_PHASE_L1] == "sensor.meter_l1_power"


async def test_phase_rename_after_unload_is_noop(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Rename arriving after hub stopped / unloaded is a no-op."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.l1_power", 500)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    await _map(ws, l1="sensor.l1_power")
    await hass.async_block_till_done()
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"

    hub = entry.runtime_data
    # Unload entry
    await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED

    # Rename arriving after unload
    await hub._async_follow_rename("sensor.l1_power", "sensor.meter_l1_power")

    # Options remain unchanged
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"


async def test_the_saved_invert_flag_reaches_the_buffer_phase_sign(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Phases that sum to the opposite of grid power, saved with Invert on: sign -1 in the buffer."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    async_set_power(hass, "sensor.l1_power", -300)
    async_set_power(hass, "sensor.l2_power", -300)
    async_set_power(hass, "sensor.l3_power", -400)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    phases = {"l1": "sensor.l1_power", "l2": "sensor.l2_power", "l3": "sensor.l3_power"}
    answer = await _check(ws, phases)
    assert answer["result"]["state"] == {
        "result": "inverted",
        "phase_w": -1000.0,
        "grid_w": 1000.0,
    }

    await _map(ws, invert=True, **phases)
    await hass.async_block_till_done()

    assert entry.options[CONF_INVERT_PHASES] is True
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"

    # Check buffer meta phase_invert
    path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    conn = open_readonly(path)
    try:
        assert load_phase_sign(conn) == -1
    finally:
        conn.close()


async def test_a_mismatching_sum_saves_without_a_repairs_issue(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A mismatch is a note, not a refusal: it saves with Invert off and raises no issue."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 1000)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)

    async_set_power(hass, "sensor.l1_power", 100)
    async_set_power(hass, "sensor.l2_power", 100)
    async_set_power(hass, "sensor.l3_power", 100)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    phases = {"l1": "sensor.l1_power", "l2": "sensor.l2_power", "l3": "sensor.l3_power"}
    answer = await _check(ws, phases)
    assert answer["result"]["state"]["result"] == "mismatch"

    await _map(ws, invert=False, **phases)
    await hass.async_block_till_done()

    assert entry.options.get(CONF_INVERT_PHASES, False) is False
    assert entry.options[CONF_PHASE_L3] == "sensor.l3_power"

    # No repairs issue created
    issues = ir.async_get(hass).issues
    assert len(issues) == 0


async def test_energy_prefs_with_only_a_home_source_still_save_a_phase(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
) -> None:
    """Energy prefs with only a home source: the save works and the check has nothing to compare."""
    energy_manager.data = {
        "energy_sources": [
            {
                "type": "home",
                "stat_rate": "sensor.home_power",
            }
        ],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.home_power", 500)
    async_set_power(hass, "sensor.l1_power", 250)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    answer = await _check(ws, {"l1": "sensor.l1_power", "l2": None, "l3": None})
    assert answer["result"]["state"]["result"] == "skipped"

    await _map(ws, l1="sensor.l1_power")
    await hass.async_block_till_done()
    assert entry.options[CONF_PHASE_L1] == "sensor.l1_power"


async def test_a_phase_save_keeps_the_other_options(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A phase save preserves non-phase options across the OK, home-only, empty and mismatch paths."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.l1_power", 500)

    entry = await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={"share_entity_names": True, CONF_INVERT_PHASES: True},
    )

    # 1. OK path (matches grid sum): keeps other keys and the explicit invert flag
    await _map(ws, l1="sensor.l1_power", invert=True)
    await hass.async_block_till_done()
    assert entry.options == {
        "share_entity_names": True,
        CONF_PHASE_L1: "sensor.l1_power",
        CONF_INVERT_PHASES: True,
    }

    # 2. Home-only source: nothing to compare, the save still keeps the other keys
    hass.config_entries.async_update_entry(
        entry,
        options={"share_entity_names": True, CONF_INVERT_PHASES: True},
    )
    energy_manager.data = {
        "energy_sources": [{"type": "home", "stat_rate": "sensor.home_power"}],
        "device_consumption": [],
    }
    async_set_power(hass, "sensor.home_power", 500)
    async_dispatcher_send(hass, SIGNAL_PREFS_UPDATED)
    await hass.async_block_till_done()
    await _map(ws, l1="sensor.l1_power", invert=True)
    await hass.async_block_till_done()
    assert entry.options == {
        "share_entity_names": True,
        CONF_INVERT_PHASES: True,
        CONF_PHASE_L1: "sensor.l1_power",
    }

    # 3. Empty mapping path: clears phases, keeps other keys
    await _map(ws)
    await hass.async_block_till_done()
    assert entry.options == {"share_entity_names": True}

    # 4. Mismatch path: the card sends invert on, the save keeps the other keys
    energy_manager.data = std_prefs
    async_dispatcher_send(hass, SIGNAL_PREFS_UPDATED)
    await hass.async_block_till_done()
    async_set_power(hass, "sensor.l1_power", 100)
    answer = await _check(ws, {"l1": "sensor.l1_power", "l2": None, "l3": None})
    assert answer["result"]["state"]["result"] == "mismatch"
    await _map(ws, l1="sensor.l1_power", invert=True)
    await hass.async_block_till_done()
    assert entry.options == {
        "share_entity_names": True,
        CONF_PHASE_L1: "sensor.l1_power",
        CONF_INVERT_PHASES: True,
    }
