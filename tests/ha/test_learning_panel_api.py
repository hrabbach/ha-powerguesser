"""HA tests for the learning Training websocket commands (Plan 20-01; TRAIN-01, TRAIN-06).

Task 1 (the tracer): an admin's ``powerguesser/learning/start`` reaches the shared
``learn`` gate with trigger ``panel`` and runs; the run writes one history record at
its start and finishes it in place, read back through ``powerguesser/learning/history``.
The read models are memory-only: ``learning/state`` never runs an executor job and a
read in a new month never advances the stored month key (review consensus 3).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import itertools
import json
import re
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

import custom_components.powerguesser.panel_views as panel_views
from custom_components.powerguesser import panel_api
from custom_components.powerguesser.const import (
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    DOMAIN,
    ISSUE_LEARNING_CAPPED,
    RUN_HISTORY_STORE_KEY,
    SERVICE_LEARN,
)
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.engine.learning.budget import month_key
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
    proposal_responder,
)
from tests.ha.test_merge_read_models import _API_TS_PATH

_IDS = itertools.count(1)


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup_ready_supervisor(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
) -> Any:
    """A ready entry: energy prefs, a 22-day synth buffer (with a washer plug, so the
    shadow pass has a set), an LLM endpoint and consent."""
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _start(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/start"})
    return await ws.receive_json()


async def _history(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/history"})
    return await ws.receive_json()


async def _state(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/state"})
    return await ws.receive_json()


async def _cancel(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/cancel"})
    return await ws.receive_json()


async def test_panel_start_runs_and_lands_in_history(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """An admin's panel Start runs through the gate and is read back from history."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)
    answer = await _start(ws)
    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    assert "state" in answer["result"]

    assert supervisor.run_task is not None
    await supervisor.run_task
    await hass.async_block_till_done()

    hist = await _history(ws)
    assert hist["success"], hist
    runs = hist["result"]["runs"]
    assert len(runs) == 1, runs
    run = runs[0]
    assert run["trigger"] == "panel"
    assert run["outcome"] == "success"
    assert isinstance(run["started_ms"], int)
    assert isinstance(run["ended_ms"], int)
    assert run["ended_ms"] >= run["started_ms"]
    assert isinstance(run["in_tokens"], int)
    assert isinstance(run["out_tokens"], int)
    assert run["estimated"] is False


async def test_history_excludes_the_running_record(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """While a run is in flight, history answers [] and the Store holds 'running'."""
    import asyncio

    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    entered_llm = asyncio.Event()
    unblock = asyncio.Event()
    base = proposal_responder(1)

    async def _responder(data: object) -> dict[str, Any]:
        entered_llm.set()
        await unblock.wait()
        return base(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)
    answer = await _start(ws)
    assert answer["success"], answer
    await asyncio.wait_for(entered_llm.wait(), timeout=10)

    # The Store already holds the in-flight record.
    stored = hass_storage[RUN_HISTORY_STORE_KEY]["data"]["runs"]
    assert len(stored) == 1, stored
    assert stored[0]["outcome"] == "running"

    # The read model excludes it.
    hist = await _history(ws)
    assert hist["success"], hist
    assert hist["result"]["runs"] == []

    unblock.set()
    await supervisor.run_task


async def test_start_while_running_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """A second Start while a run holds the slot answers already_running."""
    import asyncio

    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    entered_llm = asyncio.Event()
    unblock = asyncio.Event()
    base = proposal_responder(1)

    async def _responder(data: object) -> dict[str, Any]:
        entered_llm.set()
        await unblock.wait()
        return base(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)
    first = await _start(ws)
    assert first["success"], first
    await asyncio.wait_for(entered_llm.wait(), timeout=10)

    second = await _start(ws)
    assert second["success"], second
    assert second["result"] == {
        "ok": False,
        "refused": {"code": "already_running", "details": {}},
    }

    unblock.set()
    await supervisor.run_task


async def test_start_without_endpoint_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no endpoint configured, Start answers no_endpoint and starts nothing."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    supervisor = entry.runtime_data.learning

    ws = await hass_ws_client(hass)
    answer = await _start(ws)
    assert answer["success"], answer
    assert answer["result"]["ok"] is False
    assert answer["result"]["refused"]["code"] == "no_endpoint"
    assert supervisor.run_task is None


def test_learn_code_maps_unknown_keys() -> None:
    """_learn_code maps LEARN_CODES to themselves; _learn_details forwards an int only."""
    for code in panel_api.LEARN_CODES:
        err = ServiceValidationError(translation_domain=DOMAIN, translation_key=code)
        assert panel_api._learn_code(err) == code
    unknown = ServiceValidationError(
        translation_domain=DOMAIN, translation_key="not_a_learn_code"
    )
    assert panel_api._learn_code(unknown) == "invalid_request"
    missing = ServiceValidationError(translation_domain=DOMAIN)
    assert panel_api._learn_code(missing) == "invalid_request"

    def _err(value: Any) -> ServiceValidationError:
        return ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="insufficient_data",
            translation_placeholders={"days_remaining": value},
        )

    assert panel_api._learn_details(_err("3")) == {"days_remaining": 3}
    assert panel_api._learn_details(_err("abc")) == {}
    assert panel_api._learn_details(_err(None)) == {}
    assert panel_api._learn_details(missing) == {}


async def test_learning_state_is_memory_only(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """learning/state answers the memory read model and runs no executor job."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    calls: list[Any] = []
    original = hass.async_add_executor_job

    def _spy(fn: Any, *args: Any, **kwargs: Any) -> Any:
        calls.append(fn)
        return original(fn, *args, **kwargs)

    monkeypatch.setattr(hass, "async_add_executor_job", _spy)

    answer = await _state(ws)
    assert answer["success"], answer
    state = answer["result"]["state"]
    assert set(state) >= {"running_job", "cancelling", "run", "month"}
    assert state["running_job"] is None
    month = state["month"]
    assert set(month) == {"in_tokens", "out_tokens", "in_cap", "out_cap"}
    for key, value in month.items():
        assert isinstance(value, int), (key, value)
    assert calls == [], "learning/state must not run an executor job"


async def test_state_read_does_not_roll_month(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """A read after a month boundary with a capped status changes nothing (review consensus 3).

    The stored month key is last month's (a month boundary has passed). The read must
    answer 0 for the month figures and leave the stored key, the capped status and the
    capped issue untouched. No clock is frozen: a frozen clock makes the supervisor's
    own 6-hourly refresh fire and roll the month legitimately, which would mask the
    read's behaviour; the stored prior-month key isolates exactly the read.
    """
    from datetime import timedelta

    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    caps = supervisor._build_caps()
    this_month = month_key(dt_util.utcnow())
    last_key = month_key(dt_util.utcnow().replace(day=1) - timedelta(days=1))
    assert this_month != last_key

    c_data = dict(supervisor.coordinator.data)
    c_data["month"] = {
        "key": last_key,
        "input": caps.month_input,
        "output": caps.month_output,
        "cost": None,
    }
    c_data["status"] = "capped"
    c_data["last_error"] = "cap_reached: month_input"
    supervisor.coordinator.async_set_updated_data(c_data)
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_LEARNING_CAPPED,
        is_fixable=False,
        is_persistent=False,
        config_entry_id=entry.entry_id,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_LEARNING_CAPPED,
        translation_placeholders={"cap": "month_input", "limit": "1"},
    )

    ws = await hass_ws_client(hass)
    answer = await _state(ws)
    assert answer["success"], answer
    month = answer["result"]["state"]["month"]
    assert month["in_tokens"] == 0
    assert month["out_tokens"] == 0

    # The read changed nothing: key, status and issue are untouched.
    assert supervisor.coordinator.data["month"]["key"] == last_key
    assert supervisor.coordinator.data["status"] == "capped"
    assert (
        ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEARNING_CAPPED) is not None
    )


async def _gated_llm(aioclient_mock: Any, entered: asyncio.Event, unblock: asyncio.Event) -> None:
    """Register an LLM responder that signals when reached and waits to be released."""
    base = proposal_responder(1)

    async def _responder(data: object) -> dict[str, Any]:
        entered.set()
        await unblock.wait()
        return base(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)


async def _refuse_all_three(hass: HomeAssistant, ws: Any) -> str:
    """Press the learn button, call the learn service and send learning/start; return the shared code."""
    with pytest.raises(ServiceValidationError) as btn:
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": "button.powerguesser_learn_devices"},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError) as svc:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    answer = await _start(ws)
    assert answer["result"]["ok"] is False, answer
    code = answer["result"]["refused"]["code"]
    assert btn.value.translation_key == svc.value.translation_key == code
    return code


async def test_state_run_block_while_running(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """While a run is blocked in its round-1 LLM call, learning/state carries the run block."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)

    ws = await hass_ws_client(hass)
    answer = await _start(ws)
    assert answer["result"]["ok"] is True, answer
    await asyncio.wait_for(entered.wait(), timeout=10)

    state = (await _state(ws))["result"]["state"]
    assert state["running_job"] == "learning"
    run = state["run"]
    assert run is not None
    assert run["stage"] == "ask"
    assert run["round"] == 1
    assert isinstance(run["started_ms"], int)
    assert isinstance(run["elapsed_s"], int) and run["elapsed_s"] >= 0
    assert isinstance(run["in_tokens"], int)
    assert isinstance(run["out_tokens"], int)
    assert run["in_cap"] == supervisor._run_caps.run_input
    assert run["out_cap"] == supervisor._run_caps.run_output

    unblock.set()
    await supervisor.run_task


async def test_state_elapsed_steps_with_time(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Advancing the read clock by 65 s raises elapsed_s by 65 with no other write."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)

    ws = await hass_ws_client(hass)
    await _start(ws)
    await asyncio.wait_for(entered.wait(), timeout=10)

    real_dt = panel_views.dt_util

    class _Clock:
        def __init__(self) -> None:
            self._now = real_dt.utcnow()

        def utcnow(self) -> Any:
            return self._now

        def __getattr__(self, name: str) -> Any:
            return getattr(real_dt, name)

    clock = _Clock()
    monkeypatch.setattr(panel_views, "dt_util", clock)

    state1 = (await _state(ws))["result"]["state"]
    first_elapsed = state1["run"]["elapsed_s"]
    first_started = state1["run"]["started_ms"]

    clock._now = clock._now + timedelta(seconds=65)
    state2 = (await _state(ws))["result"]["state"]
    assert state2["run"]["elapsed_s"] - first_elapsed == 65
    assert state2["run"]["started_ms"] == first_started

    unblock.set()
    await supervisor.run_task


async def test_state_run_null_when_idle_or_other_job(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """run is null when idle and when a non-learning job holds the slot."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    state = (await _state(ws))["result"]["state"]
    assert state["run"] is None

    c_data = dict(supervisor.coordinator.data)
    c_data["running_job"] = "rescore"
    supervisor.coordinator.async_set_updated_data(c_data)
    state2 = (await _state(ws))["result"]["state"]
    assert state2["run"] is None


async def test_state_keys_closed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """The state and run objects carry exactly the documented keys and leak nothing."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)

    ws = await hass_ws_client(hass)
    await _start(ws)
    await asyncio.wait_for(entered.wait(), timeout=10)

    state = (await _state(ws))["result"]["state"]
    assert set(state) == {
        "running_job",
        "cancelling",
        "run",
        "month",
        "schedule",
        "validation",
    }
    assert set(state["run"]) == {
        "stage",
        "round",
        "started_ms",
        "elapsed_s",
        "in_tokens",
        "out_tokens",
        "in_cap",
        "out_cap",
    }
    blob = json.dumps(state)
    for forbidden in ("%", "remaining", "percent", "llm.test", "sk-test-secret"):
        assert forbidden not in blob, forbidden

    unblock.set()
    await supervisor.run_task


async def test_refusal_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The button, the service and the panel refuse with the same closed code for every gate."""
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    # 1. No endpoint.
    assert await _refuse_all_three(hass, ws) == "no_endpoint"

    # 2. Endpoint but no consent.
    await async_seed_llm(hass, entry)
    assert await _refuse_all_three(hass, ws) == "no_consent"

    # 3. Consent but not enough usable days.
    await async_seed_consent(hass, host="llm.test", names=False)
    monkeypatch.setattr(
        supervisor, "_async_get_usable_days", lambda: asyncio.sleep(0, result=6.0)
    )
    assert await _refuse_all_three(hass, ws) == "insufficient_data"

    # 4. Month cap reached.
    monkeypatch.setattr(
        supervisor, "_async_get_usable_days", lambda: asyncio.sleep(0, result=22.0)
    )
    caps = supervisor._build_caps()
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "idle"
    c_data["blocked_reason"] = None
    c_data["month"] = {
        "key": month_key(dt_util.utcnow()),
        "input": caps.month_input,
        "output": 0,
        "cost": None,
    }
    supervisor.coordinator.async_set_updated_data(c_data)
    assert await _refuse_all_three(hass, ws) == "cap_reached"

    # 5. Already running.
    c_data = dict(supervisor.coordinator.data)
    c_data["month"] = {
        "key": month_key(dt_util.utcnow()),
        "input": 0,
        "output": 0,
        "cost": None,
    }
    supervisor.coordinator.async_set_updated_data(c_data)
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)
    await supervisor.async_request_run("service")
    await asyncio.wait_for(entered.wait(), timeout=10)
    assert await _refuse_all_three(hass, ws) == "already_running"
    unblock.set()
    await supervisor.run_task


def _publish_profile(entry: Any, *, assumed: bool) -> None:
    """Publish a profile snapshot with the given assumed flag (the _pin_grid shape)."""
    enabled, disabled = gate(30.0, assumed)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=30.0,
            assumed=assumed,
            enabled=enabled,
            disabled=disabled,
        )
    )


@pytest.mark.interval_gate_enabled
async def test_interval_assumed_refusal_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The button, the service and the panel all answer interval_assumed, then cap_reached once measured."""
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        supervisor, "_async_get_usable_days", lambda: asyncio.sleep(0, result=22.0)
    )
    ws = await hass_ws_client(hass)

    # An assumed interval: all three paths answer interval_assumed.
    _publish_profile(entry, assumed=True)
    assert await _refuse_all_three(hass, ws) == "interval_assumed"

    # A measured interval and the month cap reached: all three answer cap_reached.
    caps = supervisor._build_caps()
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "idle"
    c_data["blocked_reason"] = None
    c_data["month"] = {
        "key": month_key(dt_util.utcnow()),
        "input": caps.month_input,
        "output": 0,
        "cost": None,
    }
    supervisor.coordinator.async_set_updated_data(c_data)
    _publish_profile(entry, assumed=False)
    assert await _refuse_all_three(hass, ws) == "cap_reached"


async def test_insufficient_data_days(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exactly 7.0 usable days starts a run; 6.0 refuses 1 day short and 2.5 refuses 5 short."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    monkeypatch.setattr(
        supervisor, "_async_get_usable_days", lambda: asyncio.sleep(0, result=6.0)
    )
    answer = await _start(ws)
    assert answer["result"]["refused"] == {
        "code": "insufficient_data",
        "details": {"days_remaining": 1},
    }

    monkeypatch.setattr(
        supervisor, "_async_get_usable_days", lambda: asyncio.sleep(0, result=2.5)
    )
    answer = await _start(ws)
    assert answer["result"]["refused"] == {
        "code": "insufficient_data",
        "details": {"days_remaining": 5},
    }

    monkeypatch.setattr(
        supervisor, "_async_get_usable_days", lambda: asyncio.sleep(0, result=7.0)
    )
    answer = await _start(ws)
    assert answer["result"]["ok"] is True, answer
    await supervisor.run_task


async def test_double_start_race(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """Two learning/start messages sent back to back start one run; the other is refused already_running."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/learning/start"})
    await ws.send_json({"id": 2, "type": "powerguesser/learning/start"})
    results = [(await ws.receive_json())["result"], (await ws.receive_json())["result"]]

    ok = [r for r in results if r.get("ok") is True]
    refused = [r for r in results if r.get("ok") is False]
    assert len(ok) == 1, results
    assert refused[0]["refused"]["code"] == "already_running"

    await asyncio.wait_for(entered.wait(), timeout=10)
    unblock.set()
    await supervisor.run_task


async def test_start_answer_shows_running_state(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """The ok answer of learning/start already carries the running state (pins the eager task start)."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)

    ws = await hass_ws_client(hass)
    answer = await _start(ws)
    assert answer["result"]["ok"] is True, answer
    state = answer["result"]["state"]
    assert state["running_job"] == "learning"
    assert state["run"] is not None
    assert state["run"]["stage"] == "prepare"

    unblock.set()
    await supervisor.run_task


async def _wait_pending(supervisor: Any, timeout: float = 3.0) -> None:
    """Wait until a start is in flight (``_start_pending``, settle event still cleared)."""
    for _ in range(int(timeout / 0.01)):
        if supervisor._start_pending and not supervisor._start_settled.is_set():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("start never became pending")


async def test_cancel_command_answers_after_slot_free(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """learning/cancel answers cancelled only after the job slot is free (D-04)."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    unblock = asyncio.Event()
    await _gated_llm(aioclient_mock, entered, unblock)

    ws = await hass_ws_client(hass)
    await _start(ws)
    await asyncio.wait_for(entered.wait(), timeout=10)
    assert supervisor.run_task is not None

    answer = await _cancel(ws)
    assert answer["success"], answer
    result = answer["result"]
    assert result["ok"] is True
    assert result["cancelled"] is True
    assert result["requested"] is False
    assert result["state"]["running_job"] is None
    assert result["state"]["cancelling"] is False
    assert result["state"]["run"] is None
    assert supervisor.run_task is None
    assert supervisor._job_active() is False


async def test_cancel_command_idle(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """On an idle entry learning/cancel answers cancelled and requested false."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    ws = await hass_ws_client(hass)

    answer = await _cancel(ws)
    assert answer["success"], answer
    result = answer["result"]
    assert result["ok"] is True
    assert result["cancelled"] is False
    assert result["requested"] is False
    assert result["state"]["running_job"] is None
    assert supervisor._cancel_requested is False


async def test_cancel_command_other_holder(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """While another job holds the slot learning/cancel answers nothing and leaves it running."""
    from custom_components.powerguesser.learning import LearningSupervisor

    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    release = asyncio.Event()

    async def _held_stage(self: Any, stage: str, job_path: Any) -> Any:
        entered.set()
        await release.wait()
        return {"preview": {}, "row_count": 0}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _held_stage)

    task = await supervisor.async_start_exclusive_stage("backfill", "job.json")
    await entered.wait()
    assert supervisor.coordinator.data["running_job"] == "backfill"

    ws = await hass_ws_client(hass)
    answer = await _cancel(ws)
    assert answer["success"], answer
    result = answer["result"]
    assert result["ok"] is True
    assert result["cancelled"] is False
    assert result["requested"] is False
    assert result["state"]["running_job"] == "backfill"
    assert not task.cancelled()

    release.set()
    await task


async def test_state_reports_cancelling(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """learning/state reads cancelling true while the run winds down, false after (D-14)."""
    from custom_components.powerguesser.learning import LearningSupervisor

    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    entered_commit = asyncio.Event()
    release_commit = asyncio.Event()

    async def _blocked(self: Any, *args: Any, **kwargs: Any) -> None:
        entered_commit.set()
        await release_commit.wait()

    monkeypatch.setattr(LearningSupervisor, "_async_capture_proposals", _blocked)

    ws_cancel = await hass_ws_client(hass)
    ws_state = await hass_ws_client(hass)
    await _start(ws_cancel)
    await asyncio.wait_for(entered_commit.wait(), timeout=20)

    cancel_task = asyncio.ensure_future(_cancel(ws_cancel))
    await asyncio.sleep(0.05)

    state = await _state(ws_state)
    assert state["success"], state
    assert state["result"]["state"]["cancelling"] is True
    assert state["result"]["state"]["running_job"] == "learning"

    assert cancel_task.done() is False  # the answer waits for the shielded commit
    release_commit.set()
    answer = await cancel_task
    assert answer["result"]["cancelled"] is True

    after = await _state(ws_state)
    assert after["result"]["state"]["cancelling"] is False


async def test_cancel_command_requested(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An armed cancel over a still-pending start answers requested, and cancelling covers it (D-37)."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        "custom_components.powerguesser.learning.CANCEL_START_WAIT_S", 0.05
    )

    usable = {"value": 22.0}
    release = asyncio.Event()

    async def _slow_usable_days() -> float:
        await release.wait()
        return usable["value"]

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _slow_usable_days)

    ws = await hass_ws_client(hass)
    start_task = asyncio.ensure_future(supervisor.async_request_run("service"))
    await _wait_pending(supervisor)

    answer = await _cancel(ws)
    assert answer["success"], answer
    result = answer["result"]
    assert result["ok"] is True
    assert result["cancelled"] is False
    assert result["requested"] is True
    assert result["state"]["cancelling"] is True
    assert result["state"]["running_job"] is None

    # The armed cancel ends the start as cancelled before any request.
    release.set()
    await start_task
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 0
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"
    after = await _state(ws)
    assert after["result"]["state"]["cancelling"] is False

    # A blocked start that is instead refused clears the armed cancel.
    usable["value"] = 2.0
    release_b = asyncio.Event()

    async def _slow_b() -> float:
        await release_b.wait()
        return usable["value"]

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _slow_b)
    start_b = asyncio.ensure_future(supervisor.async_request_run("service"))
    await _wait_pending(supervisor)
    assert (await _cancel(ws))["result"]["requested"] is True

    release_b.set()
    with pytest.raises(ServiceValidationError):
        await start_b
    await hass.async_block_till_done()
    after_b = await _state(ws)
    assert after_b["result"]["state"]["cancelling"] is False
    assert supervisor._cancel_requested is False


def test_known_learn_refusal_codes_match() -> None:
    """api.ts KNOWN_LEARN_REFUSAL_CODES equals panel_api.LEARN_CODES as a set."""
    source = _API_TS_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"export const KNOWN_LEARN_REFUSAL_CODES: readonly string\[\] = \[(.*?)\];",
        source,
        flags=re.DOTALL,
    )
    assert match, "api.ts must declare KNOWN_LEARN_REFUSAL_CODES"
    known = re.findall(r'"(\w+)"', match.group(1))
    assert known, "the parsed array must not be empty"
    assert len(known) == len(set(known)), known
    assert set(known) == set(panel_api.LEARN_CODES), set(known) ^ set(panel_api.LEARN_CODES)


# --- TRAIN-07: learning/state carries the schedule read model (Plan 20-07, Task 1) ---

from custom_components.powerguesser import learning as learning_mod  # noqa: E402


async def test_state_schedule_off(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With the schedule off, learning/state answers schedule {on: false, next_ms: null}."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    answer = await _state(ws)
    assert answer["success"], answer
    assert answer["result"]["state"]["schedule"] == {"on": False, "next_ms": None}
    assert entry.runtime_data.learning.next_run_ms(dt_util.utcnow()) is None


async def test_state_schedule_weekly(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the weekly schedule, learning/state answers schedule.on true and the next instant."""
    await hass.config.async_set_time_zone("UTC")
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "sun",
            CONF_SCHEDULE_TIME: "03:00:00",
        },
    )
    await hass.async_block_till_done()

    # A fixed read clock (the file's established pattern) rather than a global freeze,
    # which would expire the websocket auth token.
    now = datetime(2026, 6, 7, 2, 30, tzinfo=dt_util.UTC)  # Sunday 02:30
    real_dt = panel_views.dt_util

    class _Clock:
        def __init__(self) -> None:
            self._now = now

        def utcnow(self) -> Any:
            return self._now

        def __getattr__(self, name: str) -> Any:
            return getattr(real_dt, name)

    monkeypatch.setattr(panel_views, "dt_util", _Clock())

    ws = await hass_ws_client(hass)
    answer = await _state(ws)
    assert answer["success"], answer
    schedule = answer["result"]["state"]["schedule"]
    assert schedule["on"] is True
    assert schedule["next_ms"] == learning_mod.next_scheduled_run_ms(entry.options, now)
    assert schedule["next_ms"] == int(
        datetime(2026, 6, 7, 3, 0, tzinfo=dt_util.UTC).timestamp() * 1000
    )


async def test_state_survives_malformed_schedule(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An out-of-range stored schedule_time answers ok with on true and next_ms null."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    # Seed the malformed time into the options without re-arming the tracker.
    monkeypatch.setattr(supervisor, "_async_arm_schedule", lambda: None)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "sun",
            CONF_SCHEDULE_TIME: "25:00:00",
        },
    )
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)
    answer = await _state(ws)
    assert answer["success"], answer
    schedule = answer["result"]["state"]["schedule"]
    assert schedule["on"] is True
    assert schedule["next_ms"] is None
