"""HA tests for the settings websocket commands (Plan 22-04; SET-03, SET-07).

Task 1 (the tracer): the Learning options card's slice of the read model is
answered by ``powerguesser/settings/learning/state`` and written by
``powerguesser/settings/options/save`` through the shared guarded write
(``settings_actions._async_guarded_write``). The ``expect`` token is the section
token of the *effective* option values, so an options-flow save of identical
values does not move it, and the closed refusal vocabulary
``panel_api.SETTINGS_CODES`` is pinned equal to the panel's ``api.ts
KNOWN_SETTINGS_CODES`` (D-08, RESEARCH Pattern 4).

Strict booleans: the save schema is a plain ``bool`` (never ``cv.boolean``,
which coerces ``"true"`` and ``1``), so a string or an int answers Home
Assistant's own ``invalid_format`` before any action runs and nothing is
written.
"""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_api, review_actions, settings
from custom_components.powerguesser.const import (
    CONF_MAX_TOKENS,
    CONF_MONTH_COST_LIMIT,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SHARE_NAMES,
    CONF_TRUNCATION_GUARD,
    CONF_VALIDATE_AFTER_LEARNING,
    DEFAULT_VALIDATE_AFTER_LEARNING,
)
from tests.conftest import async_set_power, async_setup_via_flow

_IDS = itertools.count(1)

_API_TS_PATH = (
    Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "api.ts"
)

# The three Learning options keys this plan's card writes, with their defaults.
OPTIONS_DEFAULTS: dict[str, bool] = {
    CONF_SHARE_NAMES: False,
    CONF_TRUNCATION_GUARD: True,
    CONF_VALIDATE_AFTER_LEARNING: DEFAULT_VALIDATE_AFTER_LEARNING,
}

# The budget and schedule sections' keys (Plan 22-05): the read model answers the
# three sections over one flat values mapping and one token each.
BUDGET_KEYS: tuple[str, ...] = (
    CONF_MAX_TOKENS,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_MONTH_COST_LIMIT,
)
SCHEDULE_KEYS: tuple[str, ...] = (
    CONF_SCHEDULE,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SCHEDULE_TIME,
)
SECTION_NAMES: frozenset[str] = frozenset({"options", "budget", "schedule"})


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    """One loaded entry through the config flow (no LLM, no consent needed)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


async def _state(ws: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/learning/state"}
    )
    return await ws.receive_json()


async def _save(ws: Any, **fields: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/options/save", **fields}
    )
    return await ws.receive_json()


async def test_state_answers_the_options_slice_with_defaults(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A fresh entry reads the three options defaults and a 16-character token."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    answer = await _state(ws)
    assert answer["success"], answer
    state = answer["result"]["state"]
    for key, value in OPTIONS_DEFAULTS.items():
        assert state["values"][key] == value, key
    token = state["expect"]["options"]
    assert isinstance(token, str)
    assert len(token) == settings.SECTION_TOKEN_LEN
    assert re.fullmatch(r"[0-9a-f]+", token)


async def test_save_options_round_trip_rebases_the_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Saving through the state's token writes the option and answers the new state."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = (await _state(ws))["result"]["state"]
    old_token = before["expect"]["options"]

    answer = await _save(
        ws,
        share_entity_names=True,
        truncation_guard=True,
        validate_after_learning=False,
        expect=old_token,
    )
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    state = answer["result"]["state"]
    for key, value in {
        CONF_SHARE_NAMES: True,
        CONF_TRUNCATION_GUARD: True,
        CONF_VALIDATE_AFTER_LEARNING: False,
    }.items():
        assert state["values"][key] == value, key
    # The token moved, and it is exactly what a fresh read now answers (P5).
    assert state["expect"]["options"] != old_token
    fresh = (await _state(ws))["result"]["state"]
    assert fresh["expect"]["options"] == state["expect"]["options"]
    for key in OPTIONS_DEFAULTS:
        assert fresh["values"][key] == state["values"][key], key
    # The value the options flow reads is the value the panel wrote.
    assert entry.options[CONF_SHARE_NAMES] is True


async def test_strict_booleans_refuse_a_string_and_an_int(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """``"true"`` and ``1`` answer invalid_format and write nothing."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    token = (await _state(ws))["result"]["state"]["expect"]["options"]
    before = dict(entry.options)

    for bad in ("true", 1):
        answer = await _save(
            ws,
            share_entity_names=bad,
            truncation_guard=True,
            validate_after_learning=False,
            expect=token,
        )
        await hass.async_block_till_done()
        assert answer["success"] is False, answer
        assert answer["error"]["code"] == "invalid_format"
        assert dict(entry.options) == before


async def test_stale_expect_is_refused_with_a_closed_code(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An expect that no longer matches answers conflict, field null, and writes nothing."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    token = (await _state(ws))["result"]["state"]["expect"]["options"]
    before = dict(entry.options)

    answer = await _save(
        ws,
        share_entity_names=True,
        truncation_guard=True,
        validate_after_learning=False,
        expect="0" * review_actions.TOKEN_LEN,
    )
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "conflict", "field": None},
    }
    assert dict(entry.options) == before
    # The real token still works (nothing latched).
    retry = await _save(
        ws,
        share_entity_names=True,
        truncation_guard=True,
        validate_after_learning=False,
        expect=token,
    )
    assert retry["result"]["ok"] is True


def test_section_token_len_is_the_review_actions_token_len() -> None:
    """The section token length is pinned to review_actions.TOKEN_LEN."""
    assert settings.SECTION_TOKEN_LEN == review_actions.TOKEN_LEN


def test_known_settings_codes_match() -> None:
    """api.ts KNOWN_SETTINGS_CODES equals panel_api.SETTINGS_CODES as a set."""
    source = _API_TS_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"export const KNOWN_SETTINGS_CODES: readonly string\[\] = \[(.*?)\];",
        source,
        flags=re.DOTALL,
    )
    assert match, "api.ts must declare KNOWN_SETTINGS_CODES"
    known = re.findall(r'"(\w+)"', match.group(1))
    assert known, "the parsed array must not be empty"
    assert len(known) == len(set(known)), known
    assert set(known) == set(panel_api.SETTINGS_CODES), (
        set(known) ^ set(panel_api.SETTINGS_CODES)
    )


def test_section_token_ignores_an_equivalent_explicit_write() -> None:
    """The token hashes effective values, not raw dict contents (RESEARCH Pattern 2)."""

    class _Entry:
        def __init__(self, options: dict[str, Any]) -> None:
            self.options = options
            self.data: dict[str, Any] = {}

    implicit = _Entry({})
    explicit = _Entry(
        {
            CONF_SHARE_NAMES: False,
            CONF_TRUNCATION_GUARD: True,
            CONF_VALIDATE_AFTER_LEARNING: False,
        }
    )
    assert settings.section_values(implicit, "options") == OPTIONS_DEFAULTS
    assert settings.section_token(implicit, "options") == settings.section_token(
        explicit, "options"
    )


def test_section_token_changes_with_one_boolean() -> None:
    """One moved boolean moves the token."""

    class _Entry:
        def __init__(self, options: dict[str, Any]) -> None:
            self.options = options
            self.data: dict[str, Any] = {}

    a = _Entry({})
    b = _Entry({CONF_SHARE_NAMES: True})
    assert settings.section_token(a, "options") != settings.section_token(b, "options")


def test_section_token_payload_is_canonical_json() -> None:
    """The token is sha256 over the canonical JSON of {section, values} (Pattern 2)."""
    import hashlib

    class _Entry:
        def __init__(self, options: dict[str, Any]) -> None:
            self.options = options
            self.data: dict[str, Any] = {}

    entry = _Entry({CONF_SHARE_NAMES: True})
    payload = json.dumps(
        {"section": "options", "values": settings.section_values(entry, "options")},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    expected = hashlib.sha256(payload.encode("utf-8")).hexdigest()[
        : settings.SECTION_TOKEN_LEN
    ]
    assert settings.section_token(entry, "options") == expected


async def test_settings_state_never_carries_a_secret(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The slice carries the fourteen learning values, the limits and three tokens."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    answer = await _state(ws)
    state = answer["result"]["state"]
    assert set(state["values"]) == (
        set(OPTIONS_DEFAULTS) | set(BUDGET_KEYS) | set(SCHEDULE_KEYS)
    )
    assert set(state["expect"]) == SECTION_NAMES
    assert set(state["limits"]) == set(BUDGET_KEYS)
    assert answer["result"]["ok"] is True
    # No endpoint, model, key or free text can reach the payload.
    assert not any(
        key.startswith("llm_") or key in {"base_url", "model", "api_key"}
        for key in state["values"]
    )


async def test_expect_schema_refuses_a_wrong_length(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An expect that is not exactly TOKEN_LEN characters is refused invalid_format."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    short = "0" * (review_actions.TOKEN_LEN - 1)
    answer = await _save(
        ws,
        share_entity_names=True,
        truncation_guard=True,
        validate_after_learning=False,
        expect=short,
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_format"


def test_each_section_has_its_own_independent_token() -> None:
    """The three sections hash their own keys: one section moves, the others do not."""

    class _Entry:
        def __init__(self, options: dict[str, Any]) -> None:
            self.options = options
            self.data: dict[str, Any] = {}

    entry = _Entry({})
    tokens = {name: settings.section_token(entry, name) for name in SECTION_NAMES}
    assert len(set(tokens.values())) == len(SECTION_NAMES)

    budget_moved = _Entry({CONF_MAX_TOKENS: 99})
    assert settings.section_token(budget_moved, "options") == tokens["options"]
    assert settings.section_token(budget_moved, "schedule") == tokens["schedule"]
    assert settings.section_token(budget_moved, "budget") != tokens["budget"]

    schedule_moved = _Entry({CONF_SCHEDULE_TIME: "04:30:00"})
    assert settings.section_token(schedule_moved, "options") == tokens["options"]
    assert settings.section_token(schedule_moved, "budget") == tokens["budget"]
    assert settings.section_token(schedule_moved, "schedule") != tokens["schedule"]


def test_a_budget_section_values_fills_caps_defaults_and_leaves_prices_unset() -> None:
    """An entry with no budget keys reads the five cap defaults and three nulls."""

    class _Entry:
        def __init__(self, options: dict[str, Any]) -> None:
            self.options = options
            self.data: dict[str, Any] = {}

    values = settings.section_values(_Entry({}), "budget")
    assert set(values) == set(BUDGET_KEYS)
    assert values[CONF_MAX_TOKENS] == 32_000
    assert values[CONF_PRICE_INPUT] is None
    assert values[CONF_MONTH_COST_LIMIT] is None
