"""The shared consent grant and the consent block (Phase 22 Plan 22-08; SET-06, D-01, D-16).

The panel's LLM card grants through ``powerguesser/settings/consent/grant`` and the
Repairs consent flow's confirm step grants through its own step, but both call the
one shared function ``settings_actions.async_grant_consent``: the echoed endpoint
origin and names flag are compared with the live saved settings under
``review_actions._review_lock`` and a drift refuses ``endpoint_changed`` after
re-running ``supervisor._async_check_consent(immediate=True)``, so the notice is
prepared again for the settings the admin actually has.

Task 1 (the tracer): the read model's consent block, the echo-bound grant and the
shared function. Task 2 adds the drift, encoding, review-lock and no-implicit-grant
proofs; Task 3 the read-only preview.
"""

from __future__ import annotations

import asyncio
import itertools
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

import custom_components.powerguesser.panel_views as panel_views
from custom_components.powerguesser import panel_api, review_actions, settings_actions
from custom_components.powerguesser.consent import consent_valid
from custom_components.powerguesser.const import (
    CONF_LLM_BASE_URL,
    CONF_SHARE_NAMES,
    DOMAIN,
    ISSUE_LEARNING_CONSENT,
)
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
    proposal_responder,
)

_IDS = itertools.count(1)

# The origin the panel shows for the default seeded endpoint (http, no port -> 80).
_SEED_ORIGIN = "http://llm.test:80"


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    **seed: Any,
) -> Any:
    """One loaded entry with a seeded LLM endpoint (and nothing granted)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_seed_llm(hass, entry, **seed)
    return entry


async def _ready_entry(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    """A ready entry: a 22-day synth buffer with a washer plug, an endpoint, no consent."""
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry)
    return entry


async def _llm_state(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/settings/llm/state"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _grant(ws: Any, endpoint: str, names: Any) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/consent/grant",
            "endpoint": endpoint,
            "names": names,
        }
    )
    return await ws.receive_json()


async def _start(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/start"})
    return await ws.receive_json()


async def _settings_state(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/settings/learning/state"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _drain_prepare(supervisor: Any) -> None:
    """Let a scheduled prepare job finish without letting its outcome fail the test.

    The prepare job's own task is not awaited by ``async_block_till_done`` (it is
    created with ``entry.async_create_background_task``), and the tests that hold the
    review lock must never call ``async_block_till_done`` while they hold it.
    """
    task = getattr(supervisor, "_prepare_task", None)
    if task is None:
        return
    try:
        await asyncio.wait_for(asyncio.shield(task), timeout=10)
    except Exception:  # noqa: BLE001 - the refusal is what is under test
        pass


def _spy_check_consent(supervisor: Any, hub: Any) -> list[dict[str, Any]]:
    """Wrap ``_async_check_consent`` so a refusal's prepare call is observable.

    Each call records ``immediate`` and whether the review lock was held at that
    instant, which is how the plans prove the prepare job runs OUTSIDE the lock.
    """
    calls: list[dict[str, Any]] = []
    inner = supervisor._async_check_consent

    async def wrapper(*, immediate: bool = False, is_startup: bool = False) -> None:
        calls.append(
            {
                "immediate": immediate,
                "is_startup": is_startup,
                "locked": review_actions._review_lock(hub).locked(),
            }
        )
        return await inner(immediate=immediate, is_startup=is_startup)

    supervisor._async_check_consent = wrapper
    return calls


def _ws_handlers() -> list[Any]:
    """Every ``admin_command``-decorated handler declared in ``panel_api``."""
    return [
        value
        for value in vars(panel_api).values()
        if callable(value) and getattr(value, "_ws_command", None)
    ]


def _schema_field_names(handler: Any) -> set[str]:
    """The field names of one handler's websocket schema (``id``/``type`` included).

    Home Assistant stores ``False`` when the schema carries no field besides
    ``type`` (the decorator's "empty schema" case), so that answers an empty set.
    """
    schema = getattr(handler, "_ws_schema", None)
    if schema is False or schema is None:
        return set()
    raw = getattr(schema, "schema", {})
    return {getattr(key, "schema", key) for key in raw}


# ---------------------------------------------------------------------------
# Task 1 (the tracer): the consent block, the echo-bound grant
# ---------------------------------------------------------------------------


async def test_the_consent_block_is_needed_for_the_saved_endpoint(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With an endpoint saved and no consent, the block is ``needed`` for the saved origin."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _llm_state(ws)
    assert "consent" in state
    assert set(state["consent"]) == set(panel_views.CONSENT_VIEW_KEYS)
    block = state["consent"]
    assert block["state"] == "needed"
    assert block["endpoint"] == _SEED_ORIGIN
    assert block["location"] == "remote"
    assert block["transport"] == "http"
    assert block["model"] == "m1"
    assert block["names"] is False
    assert block["estimate"] is None


async def test_the_consent_block_is_no_endpoint_without_a_base_url(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A fresh entry (no endpoint) shows the block's ``no_endpoint`` state (E2 empty)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    block = (await _llm_state(ws))["consent"]
    assert block["state"] == "no_endpoint"
    assert block["endpoint"] is None
    assert block["names"] is None
    assert block["estimate"] is None


async def test_the_grant_stores_consent_for_exactly_what_was_shown(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The grant echoes the displayed origin and names and stores exactly that record."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    shown = (await _llm_state(ws))["consent"]
    assert shown["endpoint"] == _SEED_ORIGIN
    assert supervisor.consent.record is None

    answer = await _grant(ws, shown["endpoint"], shown["names"])
    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    assert answer["result"]["state"]["consent"]["state"] == "granted"

    record = supervisor.consent.record
    assert record is not None
    assert (record["scheme"], record["host"], record["port"]) == ("http", "llm.test", 80)
    assert record["entity_names_flag"] is False
    assert consent_valid(record, "http://llm.test/v1", False)


async def test_the_panel_grant_opens_the_learning_gate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
) -> None:
    """Before the grant Start is refused ``no_consent``; after it the run passes the gate."""
    entry = await _ready_entry(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    assert supervisor._evaluate_endpoint_and_consent() == "no_consent"

    ws = await hass_ws_client(hass)
    refused = await _start(ws)
    assert refused["success"], refused
    assert refused["result"]["ok"] is False
    assert refused["result"]["refused"]["code"] == "no_consent"

    shown = (await _llm_state(ws))["consent"]
    assert shown["state"] == "needed"
    granted = await _grant(ws, shown["endpoint"], shown["names"])
    assert granted["result"]["ok"] is True
    assert supervisor._evaluate_endpoint_and_consent() is None
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEARNING_CONSENT) is None

    # The gate the Start command consults no longer refuses: the run starts.
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    started = await _start(ws)
    assert started["success"], started
    assert started["result"]["ok"] is True
    assert supervisor.run_task is not None
    await supervisor.run_task
    await hass.async_block_till_done()


async def test_the_read_model_pin_carries_the_consent_block(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The consent block is part of the read model's allow-list, not a widened answer."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    state = await _llm_state(ws)
    assert "consent" in panel_views.LLM_SETTINGS_VIEW_KEYS
    assert set(state) == set(panel_views.LLM_SETTINGS_VIEW_KEYS)
    assert set(state["consent"]) == set(panel_views.CONSENT_VIEW_KEYS)


# ---------------------------------------------------------------------------
# Task 2: drift, encoding, the review lock and no-implicit-grant proofs
# ---------------------------------------------------------------------------


async def test_the_grant_refuses_a_different_endpoint_and_rechecks_consent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A grant for another origin answers endpoint_changed, grants nothing, re-checks."""
    entry = await _ready_entry(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    calls = _spy_check_consent(supervisor, entry.runtime_data)
    ws = await hass_ws_client(hass)

    answer = await _grant(ws, "http://other.test:80", False)
    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "endpoint_changed", "field": None},
    }
    assert supervisor.consent.record is None
    assert calls == [{"immediate": True, "is_startup": False, "locked": False}]
    await _drain_prepare(supervisor)


async def test_the_grant_refuses_a_different_names_flag_and_rechecks_consent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The same origin with another names flag is a mismatch (the flag is part of consent)."""
    entry = await _ready_entry(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    calls = _spy_check_consent(supervisor, entry.runtime_data)
    ws = await hass_ws_client(hass)

    answer = await _grant(ws, _SEED_ORIGIN, True)
    assert answer["result"]["refused"]["code"] == "endpoint_changed"
    assert supervisor.consent.record is None
    assert [c["immediate"] for c in calls] == [True]
    await _drain_prepare(supervisor)


async def test_the_grant_without_a_saved_endpoint_refuses_and_rechecks_consent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no base URL saved the grant answers endpoint_changed the same way."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    supervisor = entry.runtime_data.learning
    calls = _spy_check_consent(supervisor, entry.runtime_data)
    ws = await hass_ws_client(hass)

    answer = await _grant(ws, _SEED_ORIGIN, False)
    assert answer["result"]["refused"]["code"] == "endpoint_changed"
    assert supervisor.consent.record is None
    assert [c["immediate"] for c in calls] == [True]


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [
        # The default port is filled in (https 443).
        ("https://llm.example/v1", "https://llm.example:443"),
        # An explicit default port is the same origin.
        ("https://llm.example:443/v1", "https://llm.example:443"),
        # An IPv6 host is bracketed in the shown string.
        ("http://[::1]:11434/v1", "http://[::1]:11434"),
    ],
)
async def test_the_origin_string_is_exact_and_the_grant_echoes_it(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    base_url: str,
    expected: str,
) -> None:
    """The shown origin is the exact format_origin string and echoing it grants."""
    entry = await _setup(hass, energy_manager, std_prefs, base_url=base_url)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    shown = (await _llm_state(ws))["consent"]
    assert shown["endpoint"] == expected

    answer = await _grant(ws, expected, False)
    assert answer["result"]["ok"] is True, answer
    assert answer["result"]["state"]["consent"]["state"] == "granted"
    assert consent_valid(supervisor.consent.record, base_url, False)


async def test_a_names_value_that_is_not_a_boolean_is_refused_and_grants_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The string "true" is refused by the schema (invalid_format), never coerced."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    answer = await _grant(ws, _SEED_ORIGIN, "true")
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_format"
    assert supervisor.consent.record is None


async def test_no_settings_save_schema_carries_a_consent_field(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Consent is never implicit: no save command accepts a consent or grant field."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert ws is not None

    saves = [
        handler
        for handler in _ws_handlers()
        if str(handler._ws_command).startswith("powerguesser/settings/")
        and str(handler._ws_command).endswith("/save")
    ]
    assert saves, "the settings save commands are declared"
    for handler in saves:
        for name in _schema_field_names(handler):
            lowered = str(name).lower()
            assert "consent" not in lowered, f"{handler._ws_command} accepts {name}"
            assert "grant" not in lowered, f"{handler._ws_command} accepts {name}"

    starts = [
        handler
        for handler in _ws_handlers()
        if handler._ws_command == "powerguesser/learning/start"
    ]
    assert starts, "learning/start is declared"
    assert starts[0]._ws_schema is False, "learning/start's schema carries only its type"


async def test_every_settings_save_leaves_the_consent_record_unchanged(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """A sequence of every settings save never touches the consent record (T-22-29)."""
    entry = await _ready_entry(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    await async_seed_consent(hass, host="llm.test", names=False)
    before = dict(supervisor.consent.record or {})
    assert before, "consent is granted for the sequence"
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    ws = await hass_ws_client(hass)
    expect = (await _settings_state(ws))["expect"]
    for message in [
        {
            "type": "powerguesser/settings/options/save",
            "share_entity_names": False,
            "truncation_guard": True,
            "validate_after_learning": False,
            "expect": expect["options"],
        },
        {
            "type": "powerguesser/settings/budget/save",
            "max_tokens_per_call": 32_000,
            "run_input_tokens": 300_000,
            "run_output_tokens": 256_000,
            "month_input_tokens": 2_000_000,
            "month_output_tokens": 600_000,
            "price_input_per_1m": None,
            "price_output_per_1m": None,
            "month_cost_limit": None,
            "expect": expect["budget"],
        },
        {
            "type": "powerguesser/settings/schedule/save",
            "schedule": "off",
            "schedule_weekday": "sun",
            "schedule_time": "03:00:00",
            "expect": expect["schedule"],
        },
        {
            "type": "powerguesser/settings/llm/save",
            "base_url": "http://llm.test/v1",
            "model": "m1",
            "expect": (await _llm_state(ws))["expect"],
        },
    ]:
        answer = await _send(ws, message)
        assert answer["success"], answer
        assert answer["result"]["ok"] is True, (message["type"], answer)
        if message["type"] == "powerguesser/settings/llm/save":
            await entry.runtime_data.settings.async_wait_idle(timeout=10)

    assert supervisor.consent.record == before


async def test_grant_waits_for_review_lock(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A grant sent while another panel write holds the lock waits for the lock."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    lock = review_actions._review_lock(hub)

    await lock.acquire()
    try:
        task = asyncio.ensure_future(_grant(ws, _SEED_ORIGIN, False))
        for _ in range(10):
            await asyncio.sleep(0)
        assert not task.done(), "the grant waits for the lock"
        assert supervisor.consent.record is None
    finally:
        lock.release()

    answer = await task
    assert answer["result"]["ok"] is True, answer
    assert consent_valid(supervisor.consent.record, "http://llm.test/v1", False)


async def test_grant_after_lock_wait_sees_names_change(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A concurrent panel save inside the hold makes the waiting grant refuse."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    calls = _spy_check_consent(supervisor, hub)
    ws = await hass_ws_client(hass)
    lock = review_actions._review_lock(hub)

    await lock.acquire()
    try:
        task = asyncio.ensure_future(_grant(ws, _SEED_ORIGIN, False))
        for _ in range(10):
            await asyncio.sleep(0)
        assert not task.done()
        # The concurrent panel save (another session) changes the names setting.
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SHARE_NAMES: True}
        )
    finally:
        lock.release()

    answer = await task
    assert answer["result"]["refused"]["code"] == "endpoint_changed"
    assert supervisor.consent.record is None
    immediate_calls = [c for c in calls if c["immediate"]]
    assert immediate_calls, "the refusal re-ran the consent check immediately"
    # The prepare job and the gate re-evaluation run outside the lock (the concurrent
    # save's own non-immediate check may be recorded too).
    assert all(c["locked"] is False for c in immediate_calls)
    await _drain_prepare(supervisor)


async def test_grant_success_calls_settings_changed_with_lock_released(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """On a matching grant the post-grant re-check runs with the lock released."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    locked_seen: list[bool] = []
    inner = supervisor.async_settings_changed

    async def spy() -> None:
        locked_seen.append(review_actions._review_lock(hub).locked())
        return await inner()

    supervisor.async_settings_changed = spy
    ws = await hass_ws_client(hass)

    answer = await _grant(ws, _SEED_ORIGIN, False)
    assert answer["result"]["ok"] is True, answer
    assert locked_seen == [False], "async_settings_changed runs outside the lock"


async def test_corrupt_base_url_answers_endpoint_changed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unparsable stored base URL is an origin mismatch, never invalid_request."""
    entry = await _setup(hass, energy_manager, std_prefs, base_url="http://[::1")
    supervisor = entry.runtime_data.learning
    calls = _spy_check_consent(supervisor, entry.runtime_data)
    ws = await hass_ws_client(hass)

    answer = await _grant(ws, _SEED_ORIGIN, False)
    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "endpoint_changed", "field": None},
    }
    assert supervisor.consent.record is None
    assert [c["immediate"] for c in calls] == [True]
    assert calls[0]["locked"] is False, "the lock is released before the prepare job"
    await _drain_prepare(supervisor)


# ---------------------------------------------------------------------------
# Task 3: the read-only consent preview
# ---------------------------------------------------------------------------


async def test_the_preview_answers_only_a_genuinely_different_origin_or_names(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The preview is False for the consented origin and names, True for a change."""
    entry = await _setup(
        hass, energy_manager, std_prefs, base_url="https://llm.example/v1"
    )
    supervisor = entry.runtime_data.learning
    await supervisor.consent.async_grant("https://llm.example/v1", False)

    def preview(base_url: str | None, share_names: bool | None) -> bool:
        return settings_actions.consent_preview(
            hass, entry, base_url=base_url, share_names=share_names
        )

    # The same origin with another path (and the default port spelled out).
    assert preview("https://llm.example:443/other/v1", None) is False
    # Another host, port or scheme asks again.
    assert preview("https://other.example/v1", None) is True
    assert preview("https://llm.example:8443/v1", None) is True
    assert preview("http://llm.example/v1", None) is True
    # The names toggle.
    assert preview(None, True) is True
    assert preview(None, False) is False
    # A blank or unparsable address answers False.
    assert preview("", None) is False
    assert preview("http://[::1", None) is False


async def test_the_preview_command_is_read_only_and_accepts_no_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """The preview sends no request to the endpoint and refuses an unknown field."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    before = len(aioclient_mock.mock_calls)

    answer = await _send(
        ws,
        {
            "type": "powerguesser/settings/llm/consent_preview",
            "base_url": "http://other.test/v1",
            "share_names": True,
        },
    )
    assert answer["success"], answer
    assert answer["result"] == {"ok": True, "state": {"needs_consent": True}}
    assert len(aioclient_mock.mock_calls) == before, "the preview probes nothing"

    # No token field is part of the schema (D-09): it is refused before any action.
    bad = await _send(
        ws,
        {
            "type": "powerguesser/settings/llm/consent_preview",
            "base_url": "http://other.test/v1",
            "token": "sk-leak",
        },
    )
    assert bad["success"] is False
    assert bad["error"]["code"] == "invalid_format"


async def test_the_preview_with_no_fields_uses_the_stored_values(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With both fields absent the preview answers for the stored endpoint and names."""
    entry = await _setup(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    not_granted = await _send(
        ws, {"type": "powerguesser/settings/llm/consent_preview"}
    )
    assert not_granted["result"] == {"ok": True, "state": {"needs_consent": True}}

    await supervisor.consent.async_grant("http://llm.test/v1", False)
    granted = await _send(ws, {"type": "powerguesser/settings/llm/consent_preview"})
    assert granted["result"] == {"ok": True, "state": {"needs_consent": False}}


