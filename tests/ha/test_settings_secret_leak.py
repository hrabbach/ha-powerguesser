"""The LLM API key is write-only: a sentinel proves it never leaves the server.

Phase 22 Plan 22-07, Task 3 (SET-02, D-09; T-22-24).

One fresh per-run sentinel is saved through the panel's own
``powerguesser/settings/llm/save`` command, and then the *whole* outbound surface
is scanned for it:

- every answer to every registered ``powerguesser/*`` command, sent as an admin
  through the same enumeration the non-admin test uses (``SAMPLE_MESSAGES``);
- the config-entry diagnostics dump;
- every Repairs issue's ``data`` and ``translation_placeholders``;
- every entity state's attributes;
- the DEBUG log of every logger, Home Assistant's own
  ``websocket_api`` received-command line included, which redacts the payload
  through ``REDACT_KEYS`` (``token`` among them — the wire name the key travels
  as, RESEARCH Research Flag 1).

The sweep is only evidence while the key is still stored, so immediately after
the sample loop the test asserts ``entry.data[CONF_LLM_API_KEY] == sentinel``: a
sample that wiped the key could otherwise make every later scan pass vacuously.
A schema-invalid ``token`` (a list, a nested list, a nested mapping) is refused
by Home Assistant's own ``invalid_format`` — outside ``SETTINGS_CODES`` — and
must not echo or log the sentinel either.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
from typing import Any, Callable
from uuid import uuid4

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.components.websocket_api.connection import REDACT_KEYS
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.powerguesser import panel_api, settings
from custom_components.powerguesser.const import CONF_LLM_API_KEY
from custom_components.powerguesser.diagnostics import (
    async_get_config_entry_diagnostics,
)
from tests.conftest import (
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    load_llm_cassette,
    mock_llm,
)
from tests.ha.test_panel_api import SAMPLE_MESSAGES

_SAVE_URL = "http://llm.test:4000/v1"
_SAVE_MODEL = "m1"
# A schema-valid section token that matches no real section, so a guarded sample
# refuses `conflict` and writes nothing.
_DUMMY_EXPECT = "0" * settings.SECTION_TOKEN_LEN


def _sentinel() -> str:
    """A fresh per-run sentinel: no literal in the tree can know it."""
    return "SENTINEL-" + uuid4().hex


def _dump(value: Any) -> str:
    """A JSON string of any value, so a scan is one substring test."""
    return json.dumps(value, default=str)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    """One loaded entry from the config flow (the shared test entry point)."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    return await async_setup_via_flow(hass)


def test_home_assistant_still_redacts_the_token_wire_name() -> None:
    """The wire-name contract: a dropped ``token`` key fails this guard (D-09).

    The key travels over the wire ONLY as ``token``, and Home Assistant logs a
    received command through ``async_redact_data(..., REDACT_KEYS)``. If core ever
    removes ``token`` from that set, the DEBUG log would print the key and this
    plan's whole log proof would silently stop holding.
    """
    assert "token" in REDACT_KEYS


async def test_the_sentinel_never_leaves_the_server_through_any_surface(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One stored sentinel is absent from every answer, dump, issue, state and log line."""
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.DEBUG, logger="homeassistant.components.websocket_api")
    sentinel = _sentinel()
    entry = await _setup(hass, energy_manager, std_prefs)
    mock_llm(
        aioclient_mock,
        _SAVE_URL,
        lambda data: load_llm_cassette("probe", "json_schema_ok"),
    )
    ws = await hass_ws_client(hass)

    # 1. One panel save stores the sentinel as the API key.
    await ws.send_json({"id": 1, "type": "powerguesser/settings/llm/state"})
    state = (await ws.receive_json())["result"]["state"]
    await ws.send_json(
        {
            "id": 2,
            "type": "powerguesser/settings/llm/save",
            "base_url": _SAVE_URL,
            "model": _SAVE_MODEL,
            "token": sentinel,
            "clear_key": False,
            "expect": state["expect"],
        }
    )
    saved = await ws.receive_json()
    assert saved["result"]["ok"] is True
    assert sentinel not in _dump(saved)
    await entry.runtime_data.settings.async_wait_idle(timeout=10)
    await hass.async_block_till_done()
    assert entry.data[CONF_LLM_API_KEY] == sentinel

    # 2. Every registered command, sent as an admin, answered without the sentinel.
    ids = itertools.count(100)
    for name, message in SAMPLE_MESSAGES.items():
        await ws.send_json({"id": next(ids), **message})
        answer = await asyncio.wait_for(ws.receive_json(), timeout=30)
        assert sentinel not in _dump(answer), name
    await hass.async_block_till_done()

    # 3. The scan above is only evidence while the key is still the sentinel: a
    #    sample that cleared it (or a save that overwrote it) fails HERE.
    assert entry.data[CONF_LLM_API_KEY] == sentinel

    # 4. Restore the endpoint and settle any sample side effect, then scan the
    #    surfaces that are not command answers.
    await async_seed_llm(
        hass, entry, base_url=_SAVE_URL, api_key=sentinel, model=_SAVE_MODEL
    )
    await hass.async_block_till_done()

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    assert diagnostics, "the diagnostics dump is not empty"
    assert sentinel not in _dump(diagnostics)

    registry = ir.async_get(hass)
    issues = list(registry.issues.values())
    for issue in issues:
        assert sentinel not in _dump(getattr(issue, "data", None))
        assert sentinel not in _dump(getattr(issue, "translation_placeholders", None))

    states = hass.states.async_all()
    assert states, "the entry created entities"
    for entity_state in states:
        assert sentinel not in _dump(dict(entity_state.attributes)), entity_state.entity_id

    assert sentinel not in caplog.text

    # Positive evidence, not just absence: Home Assistant logged the received
    # commands at DEBUG (the very line `token` is redacted in) and no line carries
    # the sentinel. A silently disabled `_debug` flag would otherwise make the log
    # half of this proof vacuous.
    received = [record for record in caplog.records if "Received" in record.getMessage()]
    assert received, "HA logs each received command at DEBUG"
    assert all(sentinel not in record.getMessage() for record in received)


_SENTINEL_PAYLOADS: list[Any] = [
    pytest.param(lambda value: [value], id="list"),
    pytest.param(lambda value: [[value]], id="nested-list"),
    pytest.param(lambda value: {"value": [value]}, id="nested-mapping"),
]


@pytest.mark.parametrize("shape", _SENTINEL_PAYLOADS)
async def test_a_malformed_token_is_refused_without_echoing_the_sentinel(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
    shape: Callable[[str], Any],
) -> None:
    """A non-string ``token`` answers HA's own invalid_format, echoing and logging nothing.

    Only answers to schema-VALID messages are ``ok`` or refused from
    ``SETTINGS_CODES``; a malformed message is refused by Home Assistant itself,
    before the command runs, and its error text must not carry the sentinel.
    """
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.DEBUG, logger="homeassistant.components.websocket_api")
    sentinel = _sentinel()
    # The command is registered when the integration is set up.
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    await ws.send_json(
        {
            "id": 1,
            "type": "powerguesser/settings/llm/save",
            "base_url": _SAVE_URL,
            "model": _SAVE_MODEL,
            "token": shape(sentinel),
            "expect": _DUMMY_EXPECT,
        }
    )
    answer = await asyncio.wait_for(ws.receive_json(), timeout=30)

    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_format"
    assert sentinel not in _dump(answer)
    assert sentinel not in caplog.text
    # The malformed payload carries the sentinel in its `token` field: HA's own
    # DEBUG line for it must show the field redacted and never the value.
    received = [record for record in caplog.records if "Received" in record.getMessage()]
    assert received, "HA logs the received (malformed) command at DEBUG"
    assert all(sentinel not in record.getMessage() for record in received)
    assert any("REDACTED" in record.getMessage() for record in received), (
        "the received-command line shows the token field redacted"
    )
    # `invalid_format` is Home Assistant's, never a settings code the panel localises.
    assert "invalid_format" not in panel_api.SETTINGS_CODES
