"""SET-07 upgrade parity: the panel reads back what a released fixture stored.

Plans 22-04 and 22-05 (SET-07, the plan 22-01 fixture). For every recorded
release fixture, ``powerguesser/settings/learning/state`` answers the learning
values the fixture's entry stored, or the option defaults when the fixture
predates them. The panel therefore shows exactly what the options flow reads,
and each section token is the one that fixture's values hash to.
"""

from __future__ import annotations

import itertools
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import settings
from custom_components.powerguesser.const import (
    CONF_INVERT_PHASES,
    CONF_MAX_TOKENS,
    CONF_MONTH_COST_LIMIT,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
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
    DEFAULT_MAX_TOKENS,
    DEFAULT_MONTH_INPUT_TOKENS,
    DEFAULT_MONTH_OUTPUT_TOKENS,
    DEFAULT_RUN_INPUT_TOKENS,
    DEFAULT_RUN_OUTPUT_TOKENS,
    DEFAULT_SCHEDULE,
    DEFAULT_SCHEDULE_TIME,
    DEFAULT_SCHEDULE_WEEKDAY,
    DEFAULT_VALIDATE_AFTER_LEARNING,
)
from tests.ha.test_upgrade_fixtures import TAGS, _load, _setup_fixture

_IDS = itertools.count(1)

# The options section's three booleans, with their defaults (Plan 22-04).
_DEFAULTS: dict[str, bool] = {
    CONF_SHARE_NAMES: False,
    CONF_TRUNCATION_GUARD: True,
    CONF_VALIDATE_AFTER_LEARNING: DEFAULT_VALIDATE_AFTER_LEARNING,
}

# The budget section's five caps defaulted; its three prices/limit stay unset
# until a release records them (0.6.1 and 0.7.0 do, Plan 22-05).
_BUDGET_DEFAULTS: dict[str, Any] = {
    CONF_MAX_TOKENS: DEFAULT_MAX_TOKENS,
    CONF_RUN_INPUT_TOKENS: DEFAULT_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS: DEFAULT_RUN_OUTPUT_TOKENS,
    CONF_MONTH_INPUT_TOKENS: DEFAULT_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS: DEFAULT_MONTH_OUTPUT_TOKENS,
}

_SCHEDULE_DEFAULTS: dict[str, Any] = {
    CONF_SCHEDULE: DEFAULT_SCHEDULE,
    CONF_SCHEDULE_WEEKDAY: DEFAULT_SCHEDULE_WEEKDAY,
    CONF_SCHEDULE_TIME: DEFAULT_SCHEDULE_TIME,
}


def _recorded_options(tag: str) -> dict[str, Any]:
    """The entry options the fixture recorded (empty when the tag predates them)."""
    return dict(_load(tag, "entry.json").get("options") or {})


def _recorded_data(tag: str) -> dict[str, Any]:
    """The entry data the fixture recorded (empty when the tag predates them)."""
    return dict(_load(tag, "entry.json").get("data") or {})


def _expected_values(tag: str) -> dict[str, Any]:
    """The fourteen effective values the fixture's options hash to."""
    recorded = _recorded_options(tag)
    values: dict[str, Any] = {
        key: bool(recorded.get(key, default)) for key, default in _DEFAULTS.items()
    }
    for key, default in _BUDGET_DEFAULTS.items():
        values[key] = int(recorded.get(key, default))
    for key in (CONF_PRICE_INPUT, CONF_PRICE_OUTPUT, CONF_MONTH_COST_LIMIT):
        stored = recorded.get(key)
        values[key] = None if stored is None else float(stored)
    for key, default in _SCHEDULE_DEFAULTS.items():
        values[key] = recorded.get(key, default)
    return values


@pytest.mark.parametrize("tag", TAGS)
async def test_learning_state_reads_back_the_recorded_options(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """Every fixture's values are its recorded ones, or the defaults."""
    # Connect before the clock freezes: a frozen clock earlier than the access
    # token's `iat` makes the JWT look immature and the handshake fail.
    ws = await hass_ws_client(hass)
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    expected = _expected_values(tag)

    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/learning/state",
        }
    )
    answer = await ws.receive_json()
    assert answer["success"], answer

    state = answer["result"]["state"]
    assert state["values"] == expected, tag
    # Each section token is the one these effective values hash to, so a stale
    # save from a tab that read the fixture's own values would be refused.
    for section in ("options", "budget", "schedule"):
        assert state["expect"][section] == settings.section_token(entry, section), (
            tag,
            section,
        )
    assert set(state["limits"]) == {
        CONF_MAX_TOKENS,
        CONF_RUN_INPUT_TOKENS,
        CONF_RUN_OUTPUT_TOKENS,
        CONF_MONTH_INPUT_TOKENS,
        CONF_MONTH_OUTPUT_TOKENS,
        CONF_PRICE_INPUT,
        CONF_PRICE_OUTPUT,
        CONF_MONTH_COST_LIMIT,
    }


@pytest.mark.parametrize("tag", TAGS)
async def test_llm_state_reads_back_the_recorded_data(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """The LLM card reads back the endpoint the fixture's entry stored (SET-01).

    ``base_url``/``model`` are the fixture's recorded ``llm_base_url``/``llm_model``
    (None when the tag predates them) and ``llm_api_key_set`` is whether a key was
    recorded. The section token is the one those non-secret values hash to.
    """
    ws = await hass_ws_client(hass)
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    recorded = _recorded_data(tag)

    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/llm/state",
        }
    )
    answer = await ws.receive_json()
    assert answer["success"], answer

    state = answer["result"]["state"]
    assert state["base_url"] == (recorded.get("llm_base_url") or None), tag
    assert state["model"] == (recorded.get("llm_model") or None), tag
    assert state["llm_api_key_set"] is bool(recorded.get("llm_api_key")), tag
    assert state["expect"] == settings.section_token(entry, settings.LLM_SECTION), tag


@pytest.mark.parametrize("tag", TAGS)
async def test_phases_state_reads_back_the_recorded_ids(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """The Phase power card reads back the ids the fixture's entry stored (SET-04).

    ``l1``/``l2``/``l3`` are the fixture's recorded ``phase_l1``/``phase_l2``/
    ``phase_l3`` (None when the tag predates them, which every release does) and
    ``invert`` its ``invert_phases`` flag. The section token is the one those raw
    values hash to.
    """
    ws = await hass_ws_client(hass)
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    recorded = _recorded_options(tag)

    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/phases/state",
        }
    )
    answer = await ws.receive_json()
    assert answer["success"], answer

    state = answer["result"]["state"]
    assert state["l1"] == (recorded.get(CONF_PHASE_L1) or None), tag
    assert state["l2"] == (recorded.get(CONF_PHASE_L2) or None), tag
    assert state["l3"] == (recorded.get(CONF_PHASE_L3) or None), tag
    assert state["invert"] is bool(recorded.get(CONF_INVERT_PHASES)), tag
    assert state["truncated"] is False, tag
    assert state["expect"] == settings.section_token(entry, settings.PHASE_SECTION), tag
