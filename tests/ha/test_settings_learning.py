"""The lifted learning validator and the budget/schedule settings sections
(Plan 22-05; SET-03, SET-07).

The plan lifts the options flow's own learning validation and merge out of
``config_flow.py`` into :mod:`settings_actions` so the options flow and the panel
share one rule set (D-10): ``learning_errors`` reproduces the flow's cross-field
precedence exactly, ``merge_learning`` reproduces its storage (int caps, float
prices/limit, a blank price or limit pops its key), and ``learning_range_error``
adds the server-side range, type and finiteness guard the panel needs (T-22-14).

Task 1 (the tracer) covers the Token and cost limits card's save path: the
boundaries, the empty rules, the precision parity, the non-finite guard, the
range-before-cross-field order and the panel-versus-flow parity. Task 2 covers
the Schedule card and the two-tab concurrency invariants.
"""

from __future__ import annotations

import itertools
from datetime import datetime
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import learning, settings, settings_actions
from custom_components.powerguesser.const import (
    CONF_INVERT_PHASES,
    CONF_MAX_TOKENS,
    CONF_MONTH_COST_LIMIT,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PHASE_L1,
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
    LEARNING_LIMITS,
)
from tests.conftest import (
    async_set_power,
    async_setup_via_flow,
)

_IDS = itertools.count(1)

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

# The eight numeric option keys the read model sends as ``limits``.
LIMIT_KEYS: tuple[str, ...] = (
    CONF_MAX_TOKENS,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_MONTH_COST_LIMIT,
)

# The fourteen effective learning values the read model answers (C1 / A-2: three
# sections over one flat values mapping).
ALL_VALUE_KEYS: frozenset[str] = frozenset(
    (
        CONF_SHARE_NAMES,
        CONF_TRUNCATION_GUARD,
        CONF_VALIDATE_AFTER_LEARNING,
        *BUDGET_KEYS,
        *SCHEDULE_KEYS,
    )
)

# A valid budget payload whose caps never trip the cross-field rule: max_tokens
# sits at its minimum, so every run output cap (and each boundary value) is safe.
_BASE_BUDGET: dict[str, Any] = {
    CONF_MAX_TOKENS: 256,
    CONF_RUN_INPUT_TOKENS: 1000,
    CONF_RUN_OUTPUT_TOKENS: 1_000_000_000,
    CONF_MONTH_INPUT_TOKENS: 1000,
    CONF_MONTH_OUTPUT_TOKENS: 1000,
    CONF_PRICE_INPUT: 3.0,
    CONF_PRICE_OUTPUT: 15.0,
    CONF_MONTH_COST_LIMIT: 25.0,
}

# The eight budget values both surfaces must store identically (int caps, float
# prices and limit).
_PARITY_INPUT: dict[str, Any] = {
    CONF_MAX_TOKENS: 40_000,
    CONF_RUN_INPUT_TOKENS: 300_000,
    CONF_RUN_OUTPUT_TOKENS: 300_000,
    CONF_MONTH_INPUT_TOKENS: 2_000_000,
    CONF_MONTH_OUTPUT_TOKENS: 600_000,
    CONF_PRICE_INPUT: 3.0,
    CONF_PRICE_OUTPUT: 15.0,
    CONF_MONTH_COST_LIMIT: 25.0,
}

_PARITY_STORED: dict[str, Any] = {
    CONF_MAX_TOKENS: 40_000,
    CONF_RUN_INPUT_TOKENS: 300_000,
    CONF_RUN_OUTPUT_TOKENS: 300_000,
    CONF_MONTH_INPUT_TOKENS: 2_000_000,
    CONF_MONTH_OUTPUT_TOKENS: 600_000,
    CONF_PRICE_INPUT: 3.0,
    CONF_PRICE_OUTPUT: 15.0,
    CONF_MONTH_COST_LIMIT: 25.0,
}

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
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


async def _state(ws: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/learning/state"}
    )
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _save_budget(ws: Any, **fields: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/budget/save", **fields}
    )
    return await ws.receive_json()


async def _expect_budget(ws: Any) -> str:
    return (await _state(ws))["expect"]["budget"]


def _token(entry: Any, section: str) -> str:
    return settings.section_token(entry, section)


# ---------------------------------------------------------------------------
# Task 1: the range guard, the lifted validators and the read model
# ---------------------------------------------------------------------------


async def test_budget_save_round_trip_stores_int_caps_and_float_prices(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A save answers ok, stores int caps and float prices, and re-bases the token."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    token = await _expect_budget(ws)

    answer = await _save_budget(ws, **{**_BASE_BUDGET, "expect": token})
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    for key in (
        CONF_MAX_TOKENS,
        CONF_RUN_INPUT_TOKENS,
        CONF_RUN_OUTPUT_TOKENS,
        CONF_MONTH_INPUT_TOKENS,
        CONF_MONTH_OUTPUT_TOKENS,
    ):
        assert isinstance(entry.options[key], int), key
    assert entry.options[CONF_MAX_TOKENS] == 256
    assert isinstance(entry.options[CONF_PRICE_INPUT], float)
    assert entry.options[CONF_PRICE_INPUT] == 3.0
    assert entry.options[CONF_MONTH_COST_LIMIT] == 25.0

    state = answer["result"]["state"]
    assert state["values"][CONF_MAX_TOKENS] == 256
    assert state["values"][CONF_PRICE_INPUT] == 3.0
    assert state["expect"]["budget"] != token
    assert (await _state(ws))["expect"]["budget"] == state["expect"]["budget"]


async def test_the_stored_budget_keeps_its_shape(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The eight stored budget values are a literal: int caps, float prices (FLOW-03)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    token = await _expect_budget(ws)
    answer = await _save_budget(ws, **{**_PARITY_INPUT, "expect": token})
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer

    stored = {key: entry.options[key] for key in BUDGET_KEYS}
    assert stored == _PARITY_STORED
    assert stored == {
        "max_tokens_per_call": 40000,
        "run_input_tokens": 300000,
        "run_output_tokens": 300000,
        "month_input_tokens": 2000000,
        "month_output_tokens": 600000,
        "price_input_per_1m": 3.0,
        "price_output_per_1m": 15.0,
        "month_cost_limit": 25.0,
    }
    assert [type(stored[key]) for key in BUDGET_KEYS] == [int] * 5 + [float] * 3


@pytest.mark.parametrize(
    ("field", "lo", "hi", "step"),
    [
        (CONF_MAX_TOKENS, 256, 1_000_000, 1),
        (CONF_RUN_INPUT_TOKENS, 1000, 1_000_000_000, 1),
        (CONF_RUN_OUTPUT_TOKENS, 1000, 1_000_000_000, 1),
        (CONF_MONTH_INPUT_TOKENS, 1000, 1_000_000_000, 1),
        (CONF_MONTH_OUTPUT_TOKENS, 1000, 1_000_000_000, 1),
        (CONF_PRICE_INPUT, 0, 1000, 0.001),
        (CONF_PRICE_OUTPUT, 0, 1000, 0.001),
        (CONF_MONTH_COST_LIMIT, 0.01, 100_000, 0.01),
    ],
    ids=[
        "max_tokens",
        "run_in",
        "run_out",
        "month_in",
        "month_out",
        "price_in",
        "price_out",
        "cost_limit",
    ],
)
async def test_each_numeric_field_is_accepted_at_its_bounds_and_refused_one_step_outside(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    field: str,
    lo: float,
    hi: float,
    step: float,
) -> None:
    """The min and max are accepted; one step outside is refused on that field."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    for good in (lo, hi):
        token = await _expect_budget(ws)
        answer = await _save_budget(
            ws, **{**_BASE_BUDGET, field: good, "expect": token}
        )
        await hass.async_block_till_done()
        assert answer["result"]["ok"] is True, (field, good, answer)

    for bad in (lo - step, hi + step):
        token = await _expect_budget(ws)
        answer = await _save_budget(
            ws, **{**_BASE_BUDGET, field: bad, "expect": token}
        )
        await hass.async_block_till_done()
        assert answer["result"] == {
            "ok": False,
            "refused": {"code": "value_out_of_range", "field": field},
        }, (field, bad, answer)


async def test_max_tokens_equal_to_the_run_cap_is_accepted_and_one_above_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Equal caps pass; one more is refused max_tokens_above_run_cap."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    equal = {
        **_BASE_BUDGET,
        CONF_MAX_TOKENS: 10_000,
        CONF_RUN_OUTPUT_TOKENS: 10_000,
    }
    token = await _expect_budget(ws)
    answer = await _save_budget(ws, **{**equal, "expect": token})
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer

    above = {**equal, CONF_MAX_TOKENS: 10_001}
    token = await _expect_budget(ws)
    answer = await _save_budget(ws, **{**above, "expect": token})
    await hass.async_block_till_done()
    assert answer["result"] == {
        "ok": False,
        "refused": {
            "code": "max_tokens_above_run_cap",
            "field": CONF_MAX_TOKENS,
        },
    }, answer


async def test_cost_limit_needs_both_prices_even_when_the_cap_rule_also_applies(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """cost_limit_needs_prices wins over max_tokens_above_run_cap (flow precedence)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)

    payload = {
        **_BASE_BUDGET,
        CONF_MAX_TOKENS: 200_000,
        CONF_RUN_OUTPUT_TOKENS: 10_000,
        CONF_PRICE_OUTPUT: None,
        CONF_MONTH_COST_LIMIT: 25.0,
    }
    token = await _expect_budget(ws)
    answer = await _save_budget(ws, **{**payload, "expect": token})
    await hass.async_block_till_done()

    assert answer["result"] == {
        "ok": False,
        "refused": {
            "code": "cost_limit_needs_prices",
            "field": CONF_MONTH_COST_LIMIT,
        },
    }, answer
    assert dict(entry.options) == before


async def test_the_range_check_runs_before_the_cross_field_rules(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """async_save_budget calls learning_range_error before learning_errors."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    before = dict(entry.options)

    order: list[str] = []
    real_range = settings_actions.learning_range_error
    real_errors = settings_actions.learning_errors

    def spy_range(values: Any) -> Any:
        order.append("range")
        return real_range(values)

    def spy_errors(values: Any) -> Any:
        order.append("errors")
        return real_errors(values)

    monkeypatch.setattr(settings_actions, "learning_range_error", spy_range)
    monkeypatch.setattr(settings_actions, "learning_errors", spy_errors)

    values = {
        **_BASE_BUDGET,
        CONF_MAX_TOKENS: 200_000,
        CONF_RUN_OUTPUT_TOKENS: 10_000,
        CONF_PRICE_OUTPUT: None,
        CONF_MONTH_COST_LIMIT: 25.0,
    }
    with pytest.raises(settings_actions.SettingsRefusal) as exc:
        await settings_actions.async_save_budget(
            hub, values, expect=_token(entry, "budget")
        )

    assert order == ["range", "errors"]
    assert exc.value.code == "cost_limit_needs_prices"
    assert exc.value.field == CONF_MONTH_COST_LIMIT
    assert dict(entry.options) == before


async def test_a_null_price_or_limit_pops_its_key_and_a_null_cap_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A blank price or limit clears the key; a blank required cap is refused."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    # First store all three optional keys.
    token = await _expect_budget(ws)
    first = await _save_budget(ws, **{**_BASE_BUDGET, "expect": token})
    await hass.async_block_till_done()
    assert first["result"]["ok"] is True, first
    assert entry.options[CONF_PRICE_INPUT] == 3.0

    # A null price pops exactly that key and leaves the others.
    token = await _expect_budget(ws)
    second = await _save_budget(
        ws,
        **{
            **_BASE_BUDGET,
            CONF_PRICE_INPUT: None,
            CONF_PRICE_OUTPUT: None,
            CONF_MONTH_COST_LIMIT: None,
            "expect": token,
        },
    )
    await hass.async_block_till_done()
    assert second["result"]["ok"] is True, second
    for key in (CONF_PRICE_INPUT, CONF_PRICE_OUTPUT, CONF_MONTH_COST_LIMIT):
        assert key not in entry.options, key

    # A blank required cap is refused value_out_of_range, never stored as 0.
    token = await _expect_budget(ws)
    before = dict(entry.options)
    third = await _save_budget(
        ws, **{**_BASE_BUDGET, CONF_MAX_TOKENS: None, "expect": token}
    )
    await hass.async_block_till_done()
    assert third["result"] == {
        "ok": False,
        "refused": {"code": "value_out_of_range", "field": CONF_MAX_TOKENS},
    }, third
    assert dict(entry.options) == before


async def test_a_boolean_in_a_number_field_is_refused_invalid_request(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A JSON boolean is not a number: invalid_request, field null, nothing written."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)

    token = await _expect_budget(ws)
    answer = await _save_budget(
        ws, **{**_BASE_BUDGET, CONF_MAX_TOKENS: True, "expect": token}
    )
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "invalid_request", "field": None},
    }
    assert dict(entry.options) == before


async def test_a_fractional_cap_is_stored_truncated_to_an_int(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A cap of 1000.9 stores the int 1000, exactly as the options flow does."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    token = await _expect_budget(ws)
    answer = await _save_budget(
        ws, **{**_BASE_BUDGET, CONF_RUN_INPUT_TOKENS: 1000.9, "expect": token}
    )
    await hass.async_block_till_done()

    assert answer["result"]["ok"] is True, answer
    assert entry.options[CONF_RUN_INPUT_TOKENS] == 1000
    assert isinstance(entry.options[CONF_RUN_INPUT_TOKENS], int)


@pytest.mark.parametrize("field", [CONF_MAX_TOKENS, CONF_PRICE_INPUT, CONF_MONTH_COST_LIMIT])
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
async def test_a_non_finite_number_is_refused_without_any_coercion(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    field: str,
    bad: float,
) -> None:
    """NaN and the infinities are refused value_out_of_range, never int(nan).

    The websocket JSON cannot carry a non-finite number, so this guard is proven
    straight through ``async_save_budget`` (review L692@8bd6713e).
    """
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    before = dict(entry.options)

    with pytest.raises(settings_actions.SettingsRefusal) as exc:
        await settings_actions.async_save_budget(
            hub, {**_BASE_BUDGET, field: bad}, expect=_token(entry, "budget")
        )

    assert exc.value.code == "value_out_of_range"
    assert exc.value.field == field
    assert dict(entry.options) == before


async def test_state_carries_the_fourteen_values_the_limits_and_the_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The read model carries every learning value, the eight limits and the tokens."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _state(ws)
    assert set(state["values"]) == ALL_VALUE_KEYS
    assert set(state["limits"]) == set(LIMIT_KEYS)
    for key in LIMIT_KEYS:
        assert state["limits"][key] == LEARNING_LIMITS[key], key
    assert set(state["expect"]) >= {"options", "budget"}
    # Every limit key is also a value key: the card reads a range it can edit.
    assert set(state["limits"]) <= set(state["values"])


def test_learning_limits_is_the_single_source_of_the_eight_ranges() -> None:
    """LEARNING_LIMITS holds exactly the eight numeric keys with min/max/step."""
    assert set(LEARNING_LIMITS) == set(LIMIT_KEYS)
    for key, lim in LEARNING_LIMITS.items():
        assert set(lim) == {"min", "max", "step"}, key
        assert lim["min"] <= lim["max"], key


def test_learning_errors_reproduces_the_flow_precedence() -> None:
    """learning_errors returns the flow's {"base": code} mapping and precedence."""
    assert settings_actions.learning_errors(
        {**_BASE_BUDGET, CONF_MAX_TOKENS: 200_000, CONF_RUN_OUTPUT_TOKENS: 10_000}
    ) == {"base": "max_tokens_above_run_cap"}
    assert settings_actions.learning_errors(
        {
            **_BASE_BUDGET,
            CONF_MAX_TOKENS: 200_000,
            CONF_RUN_OUTPUT_TOKENS: 10_000,
            CONF_PRICE_OUTPUT: None,
            CONF_MONTH_COST_LIMIT: 25.0,
        }
    ) == {"base": "cost_limit_needs_prices"}
    assert settings_actions.learning_errors(dict(_BASE_BUDGET)) == {}


def test_merge_learning_writes_only_the_keys_it_is_given() -> None:
    """A section subset writes its own keys and keeps every unrelated option."""
    merged = settings_actions.merge_learning(
        {"unrelated": 7, CONF_PRICE_INPUT: 1.0},
        {CONF_MAX_TOKENS: 1000, CONF_PRICE_INPUT: None},
    )
    assert merged["unrelated"] == 7
    assert merged[CONF_MAX_TOKENS] == 1000
    assert CONF_PRICE_INPUT not in merged
    # No schedule key was given, so none is invented.
    assert CONF_SCHEDULE not in merged


def test_learning_range_error_reports_the_first_field_in_a_fixed_order() -> None:
    """Two out-of-range fields answer the earlier one (LEARNING_LIMITS order)."""
    err = settings_actions.learning_range_error(
        {CONF_RUN_OUTPUT_TOKENS: 5, CONF_MAX_TOKENS: 5}
    )
    assert err == (CONF_MAX_TOKENS, "value_out_of_range")
    assert settings_actions.learning_range_error(dict(_BASE_BUDGET)) is None
    # A blank optional price is legal (it means unset), a blank cap is not.
    assert (
        settings_actions.learning_range_error(
            {**_BASE_BUDGET, CONF_PRICE_INPUT: None}
        )
        is None
    )
    assert settings_actions.learning_range_error({CONF_MAX_TOKENS: None}) == (
        CONF_MAX_TOKENS,
        "value_out_of_range",
    )
    # A foreign type is out of range, never a coercion.
    assert settings_actions.learning_range_error({CONF_MAX_TOKENS: "1000"}) == (
        CONF_MAX_TOKENS,
        "value_out_of_range",
    )


# ---------------------------------------------------------------------------
# Task 2: the Schedule card, the live re-arm and the two-tab concurrency
# ---------------------------------------------------------------------------


async def _save_schedule(ws: Any, **fields: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/schedule/save", **fields}
    )
    return await ws.receive_json()


async def _expect_schedule(ws: Any) -> str:
    return (await _state(ws))["expect"]["schedule"]


async def _send_options(ws: Any, *, share: bool, expect: str) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/options/save",
            "share_entity_names": share,
            "truncation_guard": True,
            "validate_after_learning": False,
            "expect": expect,
        }
    )
    return await ws.receive_json()


async def _learning_state(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/state"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def test_schedule_save_normalises_the_time_and_round_trips(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """HH:MM becomes HH:MM:SS; an HH:MM:SS value is accepted unchanged."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    token = await _expect_schedule(ws)
    answer = await _save_schedule(
        ws,
        schedule="weekly",
        schedule_weekday="mon",
        schedule_time="04:30",
        expect=token,
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer
    assert entry.options[CONF_SCHEDULE] == "weekly"
    assert entry.options[CONF_SCHEDULE_WEEKDAY] == "mon"
    assert entry.options[CONF_SCHEDULE_TIME] == "04:30:00"
    state = answer["result"]["state"]
    assert state["values"][CONF_SCHEDULE_TIME] == "04:30:00"
    assert state["expect"]["schedule"] != token

    token = await _expect_schedule(ws)
    second = await _save_schedule(
        ws,
        schedule="weekly",
        schedule_weekday="tue",
        schedule_time="04:30:00",
        expect=token,
    )
    await hass.async_block_till_done()
    assert second["result"]["ok"] is True, second
    assert entry.options[CONF_SCHEDULE_WEEKDAY] == "tue"
    assert entry.options[CONF_SCHEDULE_TIME] == "04:30:00"


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        (CONF_SCHEDULE_TIME, "25:00"),
        (CONF_SCHEDULE_TIME, "4:30pm"),
        (CONF_SCHEDULE_TIME, ""),
        (CONF_SCHEDULE_TIME, " "),
        (CONF_SCHEDULE_TIME, "03:61:00"),
        (CONF_SCHEDULE_WEEKDAY, "Mon"),
        (CONF_SCHEDULE_WEEKDAY, "monday"),
        (CONF_SCHEDULE, "daily"),
    ],
)
async def test_an_invalid_schedule_value_is_refused_on_its_field(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    field: str,
    bad: str,
) -> None:
    """An unparseable time, an out-of-set weekday or mode answers value_out_of_range."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = dict(entry.options)

    payload = {
        CONF_SCHEDULE: "weekly",
        CONF_SCHEDULE_WEEKDAY: "mon",
        CONF_SCHEDULE_TIME: "04:30",
        field: bad,
    }
    token = await _expect_schedule(ws)
    answer = await _save_schedule(ws, **{**payload, "expect": token})
    await hass.async_block_till_done()

    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "value_out_of_range", "field": field},
    }, (field, bad, answer)
    assert dict(entry.options) == before


async def test_fractional_seconds_are_refused_by_the_schema_and_by_the_save(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A 9-character time fails the socket schema and value_out_of_range directly."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    before = dict(entry.options)

    token = await _expect_schedule(ws)
    answer = await _save_schedule(
        ws,
        schedule="weekly",
        schedule_weekday="mon",
        schedule_time="04:30:00.5",
        expect=token,
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_format"
    assert dict(entry.options) == before

    with pytest.raises(settings_actions.SettingsRefusal) as exc:
        await settings_actions.async_save_schedule(
            hub,
            {
                CONF_SCHEDULE: "weekly",
                CONF_SCHEDULE_WEEKDAY: "mon",
                CONF_SCHEDULE_TIME: "04:30:00.5",
            },
            expect=_token(entry, "schedule"),
        )
    assert exc.value.code == "value_out_of_range"
    assert exc.value.field == CONF_SCHEDULE_TIME
    assert dict(entry.options) == before


async def test_a_weekly_schedule_save_re_arms_the_schedule_live(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """After a weekly save learning/state reports the new next run; off reports none."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    # A frozen Monday noon UTC: the next Monday 04:30 is deterministic.
    freezer.move_to(datetime(2026, 6, 1, 12, 0, tzinfo=dt_util.UTC))

    token = await _expect_schedule(ws)
    answer = await _save_schedule(
        ws,
        schedule="weekly",
        schedule_weekday="mon",
        schedule_time="04:30",
        expect=token,
    )
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer

    assert hub.learning._unsub_schedule is not None
    expected = learning.next_scheduled_run_ms(
        dict(entry.options), dt_util.utcnow()
    )
    assert expected is not None
    state = await _learning_state(ws)
    assert state["schedule"]["on"] is True
    assert state["schedule"]["next_ms"] == expected

    # Switching the schedule off clears the next run and disarms the timer.
    token = await _expect_schedule(ws)
    off = await _save_schedule(
        ws,
        schedule="off",
        schedule_weekday="mon",
        schedule_time="04:30",
        expect=token,
    )
    await hass.async_block_till_done()
    assert off["result"]["ok"] is True, off
    assert hub.learning._unsub_schedule is None
    state = await _learning_state(ws)
    assert state["schedule"]["on"] is False
    assert state["schedule"]["next_ms"] is None


async def test_two_tabs_save_different_sections_and_neither_drops_the_other(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Independent tokens: a budget save and an options save both land; a replay is stale."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _state(ws)
    budget_token = state["expect"]["budget"]
    options_token = state["expect"]["options"]

    budget = await _save_budget(
        ws, **{**_BASE_BUDGET, "expect": budget_token}
    )
    await hass.async_block_till_done()
    assert budget["result"]["ok"] is True, budget

    options = await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/options/save",
            "share_entity_names": True,
            "truncation_guard": True,
            "validate_after_learning": False,
            "expect": options_token,
        }
    )
    answer = await ws.receive_json()
    await hass.async_block_till_done()
    # The options save used the token read BEFORE the budget save: it lands, which
    # is exactly the proof the budget save did not move the options section.
    assert answer["result"]["ok"] is True, answer

    # Neither save dropped the other's keys.
    assert entry.options[CONF_MAX_TOKENS] == 256
    assert entry.options[CONF_SHARE_NAMES] is True

    # The first budget token is now stale: the budget save moved it.
    replay = await _save_budget(ws, **{**_BASE_BUDGET, "expect": budget_token})
    await hass.async_block_till_done()
    assert replay["result"] == {
        "ok": False,
        "refused": {"code": "conflict", "field": None},
    }

    # The options section still moves on its own: the answer's new token works.
    new_options_token = answer["result"]["state"]["expect"]["options"]
    assert new_options_token != options_token
    retry_answer = await _send_options(
        ws, share=True, expect=new_options_token
    )
    await hass.async_block_till_done()
    assert retry_answer["result"]["ok"] is True, retry_answer
    assert entry.options[CONF_MAX_TOKENS] == 256


# ---------------------------------------------------------------------------
# Plan 23-02: the learning-step tests that used to open the options flow
# ---------------------------------------------------------------------------


async def _save_options_section(ws: Any, expect: str, **fields: Any) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/options/save",
            "expect": expect,
            **fields,
        }
    )
    return await ws.receive_json()


async def test_a_fresh_entry_reads_the_default_learning_values(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The read model shows the defaults when nothing is stored."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    values = (await _state(ws))["values"]
    assert values[CONF_SHARE_NAMES] is False
    assert values[CONF_MAX_TOKENS] == DEFAULT_MAX_TOKENS
    assert values[CONF_RUN_INPUT_TOKENS] == DEFAULT_RUN_INPUT_TOKENS
    assert values[CONF_RUN_OUTPUT_TOKENS] == DEFAULT_RUN_OUTPUT_TOKENS
    assert values[CONF_MONTH_INPUT_TOKENS] == DEFAULT_MONTH_INPUT_TOKENS
    assert values[CONF_MONTH_OUTPUT_TOKENS] == DEFAULT_MONTH_OUTPUT_TOKENS
    assert values.get(CONF_PRICE_INPUT) is None
    assert values.get(CONF_PRICE_OUTPUT) is None
    assert values.get(CONF_MONTH_COST_LIMIT) is None
    assert values[CONF_SCHEDULE] == DEFAULT_SCHEDULE
    assert values[CONF_SCHEDULE_WEEKDAY] == DEFAULT_SCHEDULE_WEEKDAY
    assert values[CONF_SCHEDULE_TIME] == DEFAULT_SCHEDULE_TIME
    assert values[CONF_TRUNCATION_GUARD] is True
    assert values[CONF_VALIDATE_AFTER_LEARNING] is False


async def test_the_learning_sections_save_and_merge_into_the_options(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Saving merges into entry.options and preserves existing phase keys; clearing optional removes them."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    # Set phase options initially
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_PHASE_L1: "sensor.grid_power",
            CONF_INVERT_PHASES: True,
            CONF_PRICE_INPUT: 1.5,
            CONF_PRICE_OUTPUT: 3.0,
            CONF_MONTH_COST_LIMIT: 25.0,
        },
    )
    await hass.async_block_till_done()

    # The three cards save in turn; the budget card submits without price and cost limit (clearing them)
    state = await _state(ws)
    answer = await _save_options_section(
        ws,
        state["expect"]["options"],
        share_entity_names=True,
        truncation_guard=False,
        validate_after_learning=False,
    )
    assert answer["result"]["ok"] is True, answer
    answer = await _save_budget(
        ws,
        **{
            CONF_MAX_TOKENS: 8000,
            CONF_RUN_INPUT_TOKENS: 200_000,
            CONF_RUN_OUTPUT_TOKENS: 64_000,
            CONF_MONTH_INPUT_TOKENS: 1_000_000,
            CONF_MONTH_OUTPUT_TOKENS: 300_000,
            CONF_PRICE_INPUT: None,
            CONF_PRICE_OUTPUT: None,
            CONF_MONTH_COST_LIMIT: None,
            "expect": await _expect_budget(ws),
        },
    )
    assert answer["result"]["ok"] is True, answer
    answer = await _save_schedule(
        ws,
        schedule="weekly",
        schedule_weekday="tue",
        schedule_time="04:30:00",
        expect=await _expect_schedule(ws),
    )
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()
    options = entry.options

    # Phase keys preserved
    assert options[CONF_PHASE_L1] == "sensor.grid_power"
    assert options[CONF_INVERT_PHASES] is True

    # Learning keys saved
    assert options[CONF_SHARE_NAMES] is True
    assert options[CONF_MAX_TOKENS] == 8000
    assert options[CONF_RUN_INPUT_TOKENS] == 200_000
    assert options[CONF_RUN_OUTPUT_TOKENS] == 64_000
    assert options[CONF_MONTH_INPUT_TOKENS] == 1_000_000
    assert options[CONF_MONTH_OUTPUT_TOKENS] == 300_000
    assert options[CONF_SCHEDULE] == "weekly"
    assert options[CONF_SCHEDULE_WEEKDAY] == "tue"
    assert options[CONF_SCHEDULE_TIME] == "04:30:00"
    assert options[CONF_TRUNCATION_GUARD] is False

    # Cleared keys removed
    assert CONF_PRICE_INPUT not in options
    assert CONF_PRICE_OUTPUT not in options
    assert CONF_MONTH_COST_LIMIT not in options


async def test_validate_after_learning_defaults_off_and_is_saved_as_a_bool(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The Options card carries validate_after_learning, defaulting to off, saved as a bool."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _state(ws)
    values = state["values"]
    assert values[CONF_VALIDATE_AFTER_LEARNING] is DEFAULT_VALIDATE_AFTER_LEARNING

    # The field is part of the card's section and of the read model.
    keys = list(values)
    assert CONF_VALIDATE_AFTER_LEARNING in keys

    answer = await _save_options_section(
        ws,
        state["expect"]["options"],
        share_entity_names=False,
        truncation_guard=True,
        validate_after_learning=True,
    )
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()
    assert entry.options[CONF_VALIDATE_AFTER_LEARNING] is True
