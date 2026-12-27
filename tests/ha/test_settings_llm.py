"""The LLM endpoint card's backend (Phase 22 Plan 22-06; SET-01, D-10, D-15, D-25).

The endpoint is saved from the panel only after a passing probe, through the
options flow's own lifted logic (``settings_actions.resolve_llm_proposal``,
``llm_commit_data``, ``llm_clear_data``, ``probe_error_code``) and a single-flight
background job owned by ``settings_actions.SettingsManager``. The job's own task
is awaited deterministically through ``hub.settings.async_wait_idle(timeout=...)``
(Home Assistant's ``async_block_till_done()`` does NOT await a task created with
``entry.async_create_background_task``), never ``async_block_till_done`` alone.

Task 1 (the tracer): the read model, the probe-gated save, the flow/panel parity
and the D-25 blank-URL rule. Task 2 adds the typed failures and Remove endpoint;
Task 3 the job lifecycle and the retargeted no_endpoint action.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import re
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_views, settings
from custom_components.powerguesser.const import (
    CONF_INVERT_PHASES,
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_LLM_MODEL,
    CONF_LLM_PROBE,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    DOMAIN,
    SERVICE_PREVIEW,
)
from custom_components.powerguesser.engine.llm_wire import (
    Strategy,
    build_probe_body,
)
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    load_llm_cassette,
    mock_llm,
    proposal_responder,
)

_IDS = itertools.count(1)

# The six keys a stored probe dict carries (llm_client.probe).
_PROBE_KEYS = {
    "strategy",
    "token_param",
    "send_temperature",
    "model_returned",
    "model_mismatch",
    "probed_at",
}

_SAVE_URL = "http://llm.test:4000/v1"
_SAVE_MODEL = "m1"
_SAVE_KEY = "sk-test-secret"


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
    """One loaded entry with no LLM endpoint (a fresh install)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


async def _llm_state(ws: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/llm/state"}
    )
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _llm_save(ws: Any, **fields: Any) -> dict[str, Any]:
    await ws.send_json(
        {"id": next(_IDS), "type": "powerguesser/settings/llm/save", **fields}
    )
    return await ws.receive_json()


async def _finish_probe(hass: HomeAssistant, entry: Any) -> None:
    """Wait for the probe job through its own task, then let listeners settle."""
    await entry.runtime_data.settings.async_wait_idle(timeout=10)
    await hass.async_block_till_done()


async def test_state_fresh_entry_answers_defaults(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A fresh entry: nulls, no key, no probe, an idle job and a 16-char token."""
    await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _llm_state(ws)
    assert state["base_url"] is None
    assert state["model"] is None
    assert state["llm_api_key_set"] is False
    assert state["probe"] is None
    assert state["job"]["status"] == "idle"
    assert state["job"]["code"] is None
    assert isinstance(state["expect"], str)
    assert len(state["expect"]) == settings.SECTION_TOKEN_LEN
    assert re.fullmatch(r"[0-9a-f]+", state["expect"])


async def test_save_and_test_probes_and_saves_only_on_success(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """Save and test: one write, the job runs, and the values land only when it passes."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    mock_llm(
        aioclient_mock,
        _SAVE_URL,
        lambda data: load_llm_cassette("probe", "json_schema_ok"),
    )

    before = await _llm_state(ws)
    answer = await _llm_save(
        ws,
        base_url=_SAVE_URL + "/",
        model=_SAVE_MODEL,
        token=_SAVE_KEY,
        expect=before["expect"],
    )

    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    # Answered at once with the job running: the save never blocks on the probe.
    assert answer["result"]["state"]["job"]["status"] == "running"

    await _finish_probe(hass, entry)

    after = await _llm_state(ws)
    assert after["job"]["status"] == "ok"
    assert after["job"]["code"] is None
    assert after["base_url"] == _SAVE_URL
    assert after["model"] == _SAVE_MODEL
    assert after["llm_api_key_set"] is True
    assert after["probe"]["probed_at_ms"] is not None
    assert after["probe"]["model_returned"] == "m1-2026"

    assert entry.data[CONF_LLM_BASE_URL] == _SAVE_URL
    assert entry.data[CONF_LLM_MODEL] == _SAVE_MODEL
    assert entry.data[CONF_LLM_API_KEY] == _SAVE_KEY
    assert set(entry.data[CONF_LLM_PROBE]) == _PROBE_KEYS


async def test_the_stored_endpoint_keeps_its_shape(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """The stored endpoint keys and values are a literal: the 0.6.x/0.7.0 shape (FLOW-03)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    mock_llm(
        aioclient_mock,
        _SAVE_URL,
        lambda data: load_llm_cassette("probe", "json_schema_ok"),
    )

    before = await _llm_state(ws)
    answer = await _llm_save(
        ws,
        base_url=_SAVE_URL,
        model=_SAVE_MODEL,
        token=_SAVE_KEY,
        expect=before["expect"],
    )
    assert answer["result"]["ok"] is True
    await _finish_probe(hass, entry)

    assert entry.data[CONF_LLM_BASE_URL] == "http://llm.test:4000/v1"
    assert entry.data[CONF_LLM_MODEL] == "m1"
    assert entry.data[CONF_LLM_API_KEY] == "sk-test-secret"
    assert set(entry.data[CONF_LLM_PROBE]) == _PROBE_KEYS
    probe = dict(entry.data[CONF_LLM_PROBE])
    stamp = probe.pop("probed_at")
    assert isinstance(stamp, str) and stamp
    assert probe == {
        "strategy": "json_schema",
        "token_param": "max_completion_tokens",
        "send_temperature": False,
        "model_returned": "m1-2026",
        "model_mismatch": False,
    }


async def test_blank_base_url_with_no_endpoint_is_refused_invalid_url(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A blank URL with nothing stored refuses invalid_url on base_url (D-25)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    before = await _llm_state(ws)
    answer = await _llm_save(
        ws, base_url="", model=_SAVE_MODEL, expect=before["expect"]
    )
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "invalid_url", "field": "base_url"},
    }
    assert entry.data.get(CONF_LLM_BASE_URL) is None


# ---------------------------------------------------------------------------
# Task 1 (Plan 22-07): the write-only key (SET-02, D-09)
# ---------------------------------------------------------------------------


async def test_the_typed_key_is_stored_and_reported_only_as_a_boolean(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """A typed key lands in entry.data and only the set boolean ever comes back (SET-02, D-09).

    The save answer and the fresh state answer carry ``llm_api_key_set`` and never
    the sentinel text: no length, no suffix, no unchanged marker.
    """
    sentinel = "SENTINEL-KEY-4f1c"
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    mock_llm(
        aioclient_mock,
        _SAVE_URL,
        lambda data: load_llm_cassette("probe", "json_schema_ok"),
    )

    before = await _llm_state(ws)
    answer = await _llm_save(
        ws,
        base_url=_SAVE_URL,
        model=_SAVE_MODEL,
        token=sentinel,
        expect=before["expect"],
    )
    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    # The answer is read while the probe runs: the key is not stored yet, and the
    # boolean reports the STORED data, never the proposed key (SET-02 concurrency).
    assert answer["result"]["state"]["llm_api_key_set"] is False
    assert sentinel not in json.dumps(answer)

    await _finish_probe(hass, entry)
    assert entry.data[CONF_LLM_API_KEY] == sentinel

    after = await _llm_state(ws)
    assert after["llm_api_key_set"] is True
    assert sentinel not in json.dumps(after)


async def test_the_llm_read_model_is_exactly_the_allow_listed_keys(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The read model is a fixed key list, so no entry key can leak past it (SET-02, D-09).

    The key set is ``panel_views.LLM_SETTINGS_VIEW_KEYS`` by construction, an extra
    stored data key is not spread in, and ``llm_api_key_set`` follows the stored key
    rather than anything else.
    """
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    fresh = await _llm_state(ws)
    assert set(fresh) == set(panel_views.LLM_SETTINGS_VIEW_KEYS)
    assert fresh["llm_api_key_set"] is False
    assert fresh["probe"] is None

    # Plan 22-08: the read model gains the consent block, and the pin stays an exact
    # set equality (never a subset check), so no unlisted entry-data key can ever
    # slip into the view (D-09). The block itself is its own pinned key set.
    assert "consent" in panel_views.LLM_SETTINGS_VIEW_KEYS
    assert "consent" in fresh
    assert set(fresh["consent"]) == set(panel_views.CONSENT_VIEW_KEYS)
    assert fresh["consent"]["state"] == "no_endpoint"

    # A key, a probe and an extra hand-written secret: none of them reaches the answer.
    secret = "SENTINEL-EXTRA-9c2e"
    await async_seed_llm(hass, entry, api_key=secret)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "llm_extra_secret": secret}
    )
    await hass.async_block_till_done()
    seeded = await _llm_state(ws)
    assert set(seeded) == set(panel_views.LLM_SETTINGS_VIEW_KEYS)
    assert seeded["llm_api_key_set"] is True
    assert seeded["probe"]["probed_at_ms"] is not None
    assert seeded["consent"]["state"] == "needed"
    assert set(seeded["consent"]) == set(panel_views.CONSENT_VIEW_KEYS)
    assert secret not in json.dumps(seeded)


# ---------------------------------------------------------------------------
# Task 2: typed failures, immediate refusals and Remove endpoint
# ---------------------------------------------------------------------------


async def _seeded_entry(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch | None = None,
) -> Any:
    """A loaded entry with an endpoint and a key already stored."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    return entry


def _fail_responder(kind: str) -> Any:
    """A mocked endpoint that fails the probe the given way."""
    if kind == "unauthorized":
        return lambda data: load_llm_cassette("probe", "unauthorized")
    if kind == "connect":
        return lambda data: {"exc": "connect"}
    return lambda data: load_llm_cassette("probe", "schema_ignored")


@pytest.mark.parametrize(
    ("kind", "code"),
    [
        ("unauthorized", "invalid_auth"),
        ("connect", "cannot_connect"),
        ("unusable", "model_unusable"),
    ],
)
async def test_a_failed_probe_ends_the_job_typed_and_writes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    kind: str,
    code: str,
) -> None:
    """401, an unreachable endpoint and an unusable model each end the job finished and store nothing."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)
    mock_llm(aioclient_mock, _SAVE_URL, _fail_responder(kind))

    before = dict(entry.data)
    state = await _llm_state(ws)
    answer = await _llm_save(
        ws,
        base_url=_SAVE_URL,
        model=_SAVE_MODEL,
        token=_SAVE_KEY,
        expect=state["expect"],
    )
    assert answer["result"]["ok"] is True
    await _finish_probe(hass, entry)

    after = await _llm_state(ws)
    assert after["job"]["status"] == "failed"
    assert after["job"]["code"] == code
    assert dict(entry.data) == before


async def test_an_unexpected_probe_error_ends_cannot_connect(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A raised error that is not a typed probe error answers cannot_connect and writes nothing."""
    from custom_components.powerguesser.llm_client import LlmClient

    async def _boom(self: Any, model: str) -> dict[str, Any]:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(LlmClient, "async_probe", _boom)

    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)

    before = dict(entry.data)
    state = await _llm_state(ws)
    answer = await _llm_save(
        ws, base_url=_SAVE_URL, model=_SAVE_MODEL, expect=state["expect"]
    )
    assert answer["result"]["ok"] is True
    await _finish_probe(hass, entry)

    after = await _llm_state(ws)
    assert after["job"]["code"] == "cannot_connect"
    assert dict(entry.data) == before

    # Ensure no 'never retrieved' warning in logs
    assert "never retrieved" not in caplog.text


async def test_immediate_refusals_land_on_their_fields_and_start_no_job(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """invalid_url on base_url, model_required on model; only a valid URL reaches the model check."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    token = (await _llm_state(ws))["expect"]

    cases = [
        ("ftp://bad", _SAVE_MODEL, "invalid_url", "base_url"),
        (_SAVE_URL, "", "model_required", "model"),
        ("ftp://bad", "", "invalid_url", "base_url"),
    ]
    for url, model, code, field in cases:
        answer = await _llm_save(
            ws, base_url=url, model=model, expect=token
        )
        await hass.async_block_till_done()
        assert answer["result"] == {
            "ok": False,
            "refused": {"code": code, "field": field},
        }, (url, model)
        assert (await _llm_state(ws))["job"]["status"] == "idle"
    assert aioclient_mock.mock_calls == [], "no probe was sent"


async def test_a_successful_test_deletes_the_auth_issue_a_failed_one_leaves_it(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """The llm_auth Repairs issue is deleted only on a passing probe (D-15)."""
    from homeassistant.helpers import issue_registry as ir

    from custom_components.powerguesser.const import DOMAIN, ISSUE_LLM_AUTH

    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)

    ir.async_create_issue(
        hass, DOMAIN, ISSUE_LLM_AUTH, is_fixable=True, severity=ir.IssueSeverity.WARNING,
        translation_key="llm_auth",
    )
    mock_llm(aioclient_mock, _SAVE_URL, _fail_responder("unauthorized"))
    state = await _llm_state(ws)
    await _llm_save(ws, base_url=_SAVE_URL, model="m9", expect=state["expect"])
    await _finish_probe(hass, entry)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LLM_AUTH) is not None

    aioclient_mock.clear_requests()
    mock_llm(
        aioclient_mock,
        _SAVE_URL,
        lambda data: load_llm_cassette("probe", "json_schema_ok"),
    )
    state = await _llm_state(ws)
    await _llm_save(ws, base_url=_SAVE_URL, model=_SAVE_MODEL, expect=state["expect"])
    await _finish_probe(hass, entry)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LLM_AUTH) is None


async def test_remove_endpoint_clears_all_four_keys_and_probes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """A blank base URL with an endpoint saved removes the four keys in one write (D-25)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)

    state = await _llm_state(ws)
    answer = await _llm_save(ws, base_url="", model="", expect=state["expect"])
    await hass.async_block_till_done()

    assert answer["result"]["ok"] is True
    for key in (CONF_LLM_BASE_URL, CONF_LLM_API_KEY, CONF_LLM_MODEL, CONF_LLM_PROBE):
        assert key not in entry.data, key
    assert aioclient_mock.mock_calls == [], "Remove endpoint probes nothing"
    after = await _llm_state(ws)
    assert after["job"]["status"] == "idle"
    assert after["base_url"] is None
    assert after["llm_api_key_set"] is False


async def test_resaving_the_stored_url_and_model_probes_again_and_moves_probed_at(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """Save and test with the stored URL and model probes again (SET-01 adjacency)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    mock_llm(
        aioclient_mock,
        _SAVE_URL,
        lambda data: load_llm_cassette("probe", "json_schema_ok"),
    )

    state = await _llm_state(ws)
    await _llm_save(
        ws, base_url=_SAVE_URL, model=_SAVE_MODEL, token=_SAVE_KEY, expect=state["expect"]
    )
    await _finish_probe(hass, entry)
    first_probed_at = entry.data[CONF_LLM_PROBE]["probed_at"]

    state = await _llm_state(ws)
    await _llm_save(ws, base_url=_SAVE_URL, model=_SAVE_MODEL, expect=state["expect"])
    await _finish_probe(hass, entry)
    assert (await _llm_state(ws))["job"]["status"] == "ok"
    assert entry.data[CONF_LLM_PROBE]["probed_at"] != first_probed_at
    # The stored key was reused (same origin) and still sent.
    assert entry.data[CONF_LLM_API_KEY] == _SAVE_KEY


# ---------------------------------------------------------------------------
# Task 3: the job lifecycle (single flight, commit conflict, unload)
# ---------------------------------------------------------------------------


def _held_probe(
    aioclient_mock: Any, base_url: str = _SAVE_URL
) -> tuple[asyncio.Event, asyncio.Event]:
    """A probe responder that blocks until the returned release event is set."""
    entered = asyncio.Event()
    release = asyncio.Event()

    async def _responder(data: Any) -> dict[str, Any]:
        entered.set()
        await release.wait()
        return load_llm_cassette("probe", "json_schema_ok")

    mock_llm(aioclient_mock, base_url, _responder)
    return entered, release


async def test_a_second_save_while_a_probe_runs_answers_already_running(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """SET-01 idempotency: a Save and test while a test runs answers already_running (D-15)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)
    entered, release = _held_probe(aioclient_mock)

    state = await _llm_state(ws)
    first = await _llm_save(
        ws, base_url=_SAVE_URL, model=_SAVE_MODEL, token=_SAVE_KEY, expect=state["expect"]
    )
    assert first["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=5)

    running = await _llm_state(ws)
    assert running["job"]["status"] == "running"
    second = await _llm_save(
        ws, base_url=_SAVE_URL, model="other", expect=running["expect"]
    )
    assert second["result"] == {
        "ok": False,
        "refused": {"code": "already_running", "field": None},
    }

    release.set()
    await _finish_probe(hass, entry)
    assert (await _llm_state(ws))["job"]["status"] == "ok"


async def test_a_concurrent_change_during_the_probe_ends_the_job_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """SET-01 concurrency: a change during the probe ends it failed conflict, writing nothing (D-25)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)
    entered, release = _held_probe(aioclient_mock)

    state = await _llm_state(ws)
    await _llm_save(
        ws, base_url=_SAVE_URL, model=_SAVE_MODEL, token=_SAVE_KEY, expect=state["expect"]
    )
    await asyncio.wait_for(entered.wait(), timeout=5)

    # Another writer (the options flow or another tab) changes the llm section.
    other = {
        **entry.data,
        CONF_LLM_BASE_URL: "http://other.test:4000/v1",
        CONF_LLM_MODEL: "other-model",
        CONF_LLM_API_KEY: "other-key",
    }
    hass.config_entries.async_update_entry(entry, data=other)
    await hass.async_block_till_done()

    release.set()
    await _finish_probe(hass, entry)

    after = await _llm_state(ws)
    assert after["job"]["status"] == "failed"
    assert after["job"]["code"] == "conflict"
    # The commit wrote nothing: entry.data is exactly what the other writer stored.
    assert dict(entry.data) == other


async def test_unloading_the_entry_cancels_the_probe_and_writes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """An unload during a probe cancels the task, writes nothing and leaves no job (T-22-22)."""
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry)
    ws = await hass_ws_client(hass)
    entered, release = _held_probe(aioclient_mock)

    before = dict(entry.data)
    state = await _llm_state(ws)
    await _llm_save(
        ws, base_url=_SAVE_URL, model=_SAVE_MODEL, token=_SAVE_KEY, expect=state["expect"]
    )
    await asyncio.wait_for(entered.wait(), timeout=5)
    manager = entry.runtime_data.settings
    task = manager._task
    assert task is not None

    await asyncio.wait_for(
        hass.config_entries.async_unload(entry.entry_id), timeout=20
    )
    await hass.async_block_till_done()

    assert task.done()
    assert manager.job_state()["status"] != "running"
    assert dict(entry.data) == before
    release.set()


# ---------------------------------------------------------------------------
# Task 2 (Plan 22-07): the key semantics, identical on both surfaces (SET-02, D-10)
# ---------------------------------------------------------------------------

# Every base URL the parity cases probe or store. Registered once per test, so a
# probe always answers from the cassette and no request ever leaves the test.
_KEY_URLS = (
    "http://llm.test/v1",
    "https://h/v1",
    "https://h:443/v1",
    "http://h/v1",
    "https://h2/v1",
    "https://h:444/v1",
)

# `expected is None` means the four LLM keys are gone entirely (the blank-URL
# "Remove endpoint" write); a string is the stored key afterwards ("" = dropped).
_KEY_CASES = [
    ("http://llm.test/v1", "http://llm.test/v1", "", False, "KEEP"),
    ("https://h/v1", "https://h:443/v1", "", False, "KEEP"),
    ("https://h/v1", "http://h/v1", "", False, ""),
    ("https://h/v1", "https://h2/v1", "", False, ""),
    ("https://h/v1", "https://h:444/v1", "", False, ""),
    ("https://h/v1", "https://h/v1", "", True, ""),
    ("https://h/v1", "https://h:444/v1", "NEW-KEY", True, "NEW-KEY"),
    ("https://h/v1", "https://h2/v1", "NEW-KEY", False, "NEW-KEY"),
    ("http://llm.test/v1", "http://llm.test/v1", "   ", False, "KEEP"),
    ("https://h/v1", "", "", False, None),
]


async def _save_key_case(
    hass: HomeAssistant,
    entry: Any,
    ws: Any,
    *,
    base_url: str,
    token: str,
    clear_key: bool,
) -> None:
    """Save one key case through the panel command and its single-flight probe job."""
    state = await _llm_state(ws)
    await _llm_save(
        ws,
        base_url=base_url,
        model="m2",
        token=token,
        clear_key=clear_key,
        expect=state["expect"],
    )
    await _finish_probe(hass, entry)


@pytest.mark.parametrize(
    ("stored_url", "save_url", "token", "clear_key", "expected"),
    _KEY_CASES,
    ids=[
        "same-origin-keeps",
        "default-port-fill-keeps",
        "scheme-change-drops",
        "host-change-drops",
        "port-change-drops",
        "clear-removes",
        "clear-with-typed-key-uses-typed",
        "typed-key-on-new-origin-stores",
        "blank-token-is-no-typed-key",
        "blank-url-removes-all-four",
    ],
)
async def test_key_semantics_on_the_panel(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    stored_url: str,
    save_url: str,
    token: str,
    clear_key: bool,
    expected: str | None,
) -> None:
    """Same-origin reuse, clear-key and the blank URL, with literal expected keys (D-10).

    Scheme, host and port are compared after the default port is filled in, so
    ``https://h/v1`` and ``https://h:443/v1`` are one origin while http and https on
    one host are two; a typed key always wins, also over ``clear_key``; a blank base
    URL with an endpoint saved removes all four LLM keys. The key the probe request
    carried is the key that was stored: a dropped key is never sent.
    """
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry, base_url=stored_url, api_key="KEEP")
    ws = await hass_ws_client(hass)
    for url in _KEY_URLS:
        mock_llm(
            aioclient_mock, url, lambda data: load_llm_cassette("probe", "json_schema_ok")
        )

    await _save_key_case(
        hass, entry, ws, base_url=save_url, token=token, clear_key=clear_key
    )

    if expected is None:
        for key in (CONF_LLM_BASE_URL, CONF_LLM_API_KEY, CONF_LLM_MODEL, CONF_LLM_PROBE):
            assert key not in entry.data, key
        return
    assert entry.data[CONF_LLM_API_KEY] == expected
    # The endpoint really landed: a kept or typed key was stored with it.
    assert entry.data[CONF_LLM_BASE_URL] not in (None, "")
    assert aioclient_mock.mock_calls
    sent = aioclient_mock.mock_calls[-1][3].get("Authorization")
    assert sent == (f"Bearer {expected}" if expected else None)


@pytest.mark.parametrize(("stored_key", "expected_set"), [("stored-key", True), ("", False)])
async def test_a_running_probe_reports_only_the_stored_key_state(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    stored_key: str,
    expected_set: bool,
) -> None:
    """While a probe runs, the key-set flag is the STORED data, never the proposed key.

    The proposed key lives only in the probe job's coroutine: it is absent from the
    answer's text and does not move ``llm_api_key_set`` (there is no stored key in the
    second case, so nothing may report one).
    """
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_seed_llm(hass, entry, api_key=stored_key)
    ws = await hass_ws_client(hass)
    entered, release = _held_probe(aioclient_mock)
    proposed = "PROPOSED-SENTINEL-7a3d"

    state = await _llm_state(ws)
    answer = await _llm_save(
        ws, base_url=_SAVE_URL, model=_SAVE_MODEL, token=proposed, expect=state["expect"]
    )
    assert answer["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=5)

    running = await _llm_state(ws)
    assert running["job"]["status"] == "running"
    assert running["llm_api_key_set"] is expected_set
    assert proposed not in json.dumps(running)

    release.set()
    await _finish_probe(hass, entry)
    assert (await _llm_state(ws))["job"]["status"] == "ok"
    assert entry.data[CONF_LLM_API_KEY] == proposed


# ---------------------------------------------------------------------------
# Plan 23-02: the probe tests that used to open the options flow
# ---------------------------------------------------------------------------


async def _save_and_test(
    hass: HomeAssistant,
    entry: Any,
    ws: Any,
    *,
    base_url: str,
    model: str,
    token: str | None = None,
) -> dict[str, Any]:
    """Save and test through the panel command, then wait for the probe job."""
    state = await _llm_state(ws)
    fields: dict[str, Any] = {
        "base_url": base_url,
        "model": model,
        "expect": state["expect"],
    }
    if token is not None:
        fields["token"] = token
    answer = await _llm_save(ws, **fields)
    assert answer["result"]["ok"] is True, answer
    await _finish_probe(hass, entry)
    return answer


async def test_save_and_test_probes_and_stores_strategy(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """Tracer test: save passes the probe on json_schema and stores the probe profile in entry.data."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    initial_options = dict(entry.options)

    base_url = "http://llm.test:4000/v1"
    cassette = load_llm_cassette("probe", "json_schema_ok")
    mock_llm(aioclient_mock, base_url, lambda data: cassette)

    # Submit URL with trailing slash, key, and model
    await _save_and_test(
        hass,
        entry,
        ws,
        base_url="http://llm.test:4000/v1/",
        model="m1",
        token="sk-test-secret",
    )

    # Entry data updated with normalised URL, key, model, and probe
    assert entry.data[CONF_LLM_BASE_URL] == "http://llm.test:4000/v1"
    assert entry.data[CONF_LLM_API_KEY] == "sk-test-secret"
    assert entry.data[CONF_LLM_MODEL] == "m1"
    assert entry.data[CONF_LLM_PROBE]["strategy"] == "json_schema"
    assert entry.data[CONF_LLM_PROBE]["model_returned"] == "m1-2026"
    assert entry.data[CONF_LLM_PROBE]["token_param"] == "max_completion_tokens"
    # Temperature is not sent by default (03-09 A2: LiteLLM router fallback)
    assert entry.data[CONF_LLM_PROBE]["send_temperature"] is False
    # m1 -> m1-2026 is a dated suffix, not a mismatch
    assert entry.data[CONF_LLM_PROBE]["model_mismatch"] is False

    # Options remain unchanged
    assert entry.options == initial_options

    # Verify outgoing request body and headers
    assert len(aioclient_mock.mock_calls) == 1
    method, url, body, headers = aioclient_mock.mock_calls[0]
    expected_body = build_probe_body(
        "m1",
        Strategy.JSON_SCHEMA,
        {"token_param": "max_completion_tokens", "send_temperature": False},
    )
    assert body == expected_body
    assert "temperature" not in body
    assert headers is not None
    assert headers.get("Authorization") == "Bearer sk-test-secret"


async def test_save_and_test_ladder_falls_through_to_tool_call(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """When json_schema is silently dropped, probe falls through to tool_call."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    base_url = "http://llm.test:4000/v1"
    calls = []

    def _responder(data: dict[str, Any]) -> dict[str, Any]:
        calls.append(data)
        # First call is json_schema -> return plain text (schema ignored)
        if "response_format" in data and data["response_format"].get("type") == "json_schema":
            return load_llm_cassette("probe", "schema_ignored")
        # Second call is tool_call -> return tool_call_ok
        if "tools" in data:
            return load_llm_cassette("probe", "tool_call_ok")
        return {"status": 500, "text": "error"}

    mock_llm(aioclient_mock, base_url, _responder)

    await _save_and_test(hass, entry, ws, base_url=base_url, model="m1")

    assert entry.data[CONF_LLM_PROBE]["strategy"] == "tool_call"
    assert entry.data[CONF_LLM_PROBE]["model_returned"] == "m1-tool"
    assert len(calls) == 2


async def test_save_and_test_ladder_falls_through_to_json_object_and_fenced(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """Probe reaches json_object or fenced when earlier rungs are unsupported."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    base_url = "http://llm.test:4000/v1"

    # Test json_object rung
    def _responder_json_object(data: dict[str, Any]) -> dict[str, Any]:
        if "response_format" in data and data["response_format"].get("type") == "json_schema":
            return load_llm_cassette("probe", "unsupported_response_format")
        if "tools" in data:
            return load_llm_cassette("probe", "unsupported_response_format")
        if "response_format" in data and data["response_format"].get("type") == "json_object":
            return load_llm_cassette("probe", "json_object_ok")
        return {"status": 500, "text": "error"}

    mock_llm(aioclient_mock, base_url, _responder_json_object)

    await _save_and_test(hass, entry, ws, base_url=base_url, model="m1")
    assert entry.data[CONF_LLM_PROBE]["strategy"] == "json_object"

    # Test fenced rung
    aioclient_mock.clear_requests()

    def _responder_fenced(data: dict[str, Any]) -> dict[str, Any]:
        if "response_format" in data or "tools" in data:
            return load_llm_cassette("probe", "unsupported_response_format")
        # No response_format -> fenced rung
        return load_llm_cassette("probe", "fenced_ok")

    mock_llm(aioclient_mock, base_url, _responder_fenced)

    await _save_and_test(hass, entry, ws, base_url=base_url, model="m1")
    assert entry.data[CONF_LLM_PROBE]["strategy"] == "fenced"


async def test_save_and_test_param_profile_retries(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """400 naming max_completion_tokens retries with max_tokens; temperature is never sent."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    base_url = "http://llm.test:4000/v1"

    req_count = 0

    def _responder(data: dict[str, Any]) -> dict[str, Any]:
        nonlocal req_count
        req_count += 1
        if "max_completion_tokens" in data:
            return load_llm_cassette("probe", "bad_param_max_completion_tokens")
        if "temperature" in data:
            return load_llm_cassette("probe", "bad_param_temperature")
        return load_llm_cassette("probe", "json_schema_ok")

    mock_llm(aioclient_mock, base_url, _responder)

    await _save_and_test(hass, entry, ws, base_url=base_url, model="m1")

    assert entry.data[CONF_LLM_PROBE]["token_param"] == "max_tokens"
    assert entry.data[CONF_LLM_PROBE]["send_temperature"] is False
    # Only the token parameter needs a retry: the default profile sends no temperature
    assert req_count == 2


async def test_save_and_test_flags_a_model_mismatch(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A router fallback to another model is stored as model_mismatch and logged, not failed."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    base_url = "http://llm.test:4000/v1"

    def _responder(data: dict[str, Any]) -> dict[str, Any]:
        cassette = load_llm_cassette("probe", "json_schema_ok")
        cassette["json"]["model"] = "xiaomi/mimo-v2.6-flash"
        return cassette

    mock_llm(aioclient_mock, base_url, _responder)

    with caplog.at_level(logging.WARNING, logger="custom_components.powerguesser"):
        await _save_and_test(
            hass,
            entry,
            ws,
            base_url=base_url,
            model="kimi-for-coding",
            token="sk-mismatch-secret",
        )

    assert (await _llm_state(ws))["job"]["status"] == "ok"
    probe = entry.data[CONF_LLM_PROBE]
    assert probe["strategy"] == "json_schema"
    assert probe["model_returned"] == "xiaomi/mimo-v2.6-flash"
    assert probe["model_mismatch"] is True
    warnings = [
        r for r in caplog.records
        if r.levelno == logging.WARNING and "kimi-for-coding" in r.getMessage()
    ]
    assert warnings, caplog.text
    assert "xiaomi/mimo-v2.6-flash" in warnings[0].getMessage()
    assert "sk-mismatch-secret" not in caplog.text


async def test_save_and_test_and_remove_keep_every_other_option(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """Saving or removing the endpoint preserves every existing option including invert_phases."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_PHASE_L1: "sensor.l1",
            CONF_PHASE_L2: "sensor.l2",
            CONF_PHASE_L3: "sensor.l3",
            CONF_INVERT_PHASES: True,
        },
    )
    expected_options = dict(entry.options)

    base_url = "http://llm.test:4000/v1"
    cassette = load_llm_cassette("probe", "json_schema_ok")
    mock_llm(aioclient_mock, base_url, lambda data: cassette)

    # Save LLM endpoint (probe success)
    await _save_and_test(hass, entry, ws, base_url=base_url, model="m1", token="secret")
    await hass.async_block_till_done()
    assert entry.options == expected_options

    # Clear LLM endpoint (empty URL)
    state = await _llm_state(ws)
    answer = await _llm_save(ws, base_url="", model="", expect=state["expect"])
    assert answer["result"]["ok"] is True
    await hass.async_block_till_done()
    assert entry.options == expected_options


async def test_a_versioned_address_is_requested_as_the_provider_documents_it(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
) -> None:
    """Test, preview and learning run all use the URL Google documents, and no other."""
    base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
    documented = f"{base_url}/chat/completions"
    entry = await _setup(hass, energy_manager, std_prefs)
    await async_fill_synth_buffer(hass, entry)
    ws = await hass_ws_client(hass)

    propose = proposal_responder(2)
    answered = itertools.count()

    def _responder(data: Any) -> dict[str, Any]:
        if next(answered) == 0:
            return load_llm_cassette("probe", "json_schema_ok")
        return propose(data)

    mock_llm(aioclient_mock, base_url, _responder)

    await _save_and_test(
        hass, entry, ws, base_url=base_url + "/", model=_SAVE_MODEL, token=_SAVE_KEY
    )
    await hass.async_block_till_done()

    after = await _llm_state(ws)
    assert after["job"]["status"] == "ok", after["job"]
    assert after["base_url"] == base_url
    assert entry.data[CONF_LLM_BASE_URL] == base_url

    preview = await hass.services.async_call(
        DOMAIN, SERVICE_PREVIEW, blocking=True, return_response=True
    )
    assert preview["url"] == documented

    shown = (await _llm_state(ws))["consent"]
    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/settings/consent/grant",
            "endpoint": shown["endpoint"],
            "names": shown["names"],
        }
    )
    granted = await ws.receive_json()
    assert granted["success"], granted
    assert granted["result"]["ok"] is True

    await hass.services.async_call(DOMAIN, "learn", blocking=True)
    supervisor = entry.runtime_data.learning
    assert supervisor.run_task is not None
    await supervisor.run_task
    await hass.async_block_till_done()

    requested = [str(call[1]) for call in aioclient_mock.mock_calls]
    assert len(requested) >= 2
    assert set(requested) == {documented}
