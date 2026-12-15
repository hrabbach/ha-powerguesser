"""HA tests for the learning run's progress words in coordinator memory (Plan 20-02; TRAIN-03, D-09, D-17).

A running learning run publishes one of five stage codes into coordinator memory at
the existing stage boundaries. The whole shadow pass reads ``final`` throughout, the
progress is cleared on every exit path, and it is neither persisted in the learning
Store nor exposed as a sensor attribute.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import CONF_MONTH_INPUT_TOKENS
from custom_components.powerguesser.learning import LearningStageError
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
    proposal_responder,
    switched_cluster_ids,
)
from tests.fixtures.learning.fake_llm import chat_completion


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


def _make_proposal(devices: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "analysis": "Test proposal.",
        "schema_version": 1,
        "devices": devices,
        "rejected_clusters": [],
        "merge_suggestions": [],
    }


def _make_device(ref: str, cluster: str) -> dict[str, Any]:
    return {
        "ref": ref,
        "label": f"Device {ref}",
        "category": "unknown",
        "tracker_kind": "switched",
        "member_clusters": [cluster],
        "states": [{"name": "on", "cluster_ref": cluster, "role": "main"}],
        "phase_hint": "single",
        "confidence": "medium",
        "rationale": f"Device for {cluster}.",
        "ambiguous_with": [],
        "reference_plug": "",
    }


async def _setup_ready_supervisor(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
) -> Any:
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


def _record_progress(supervisor: Any) -> tuple[list[tuple[str | None, int | None]], Any]:
    """Register a coordinator listener that records each distinct (stage, round)."""
    seen: list[tuple[str | None, int | None]] = []

    def _cb() -> None:
        rp = (supervisor.coordinator.data or {}).get("run_progress")
        key = (
            (rp.get("stage"), rp.get("round")) if isinstance(rp, dict) else None
        )
        if not seen or seen[-1] != key:
            seen.append(key)

    unsub = supervisor.coordinator.async_add_listener(_cb)
    return seen, unsub


def _stages(seq: list[tuple[str | None, int | None]]) -> list[tuple[str, int | None]]:
    """Consecutive-deduplicated, None-filtered progress sequence."""
    out: list[tuple[str, int | None]] = []
    for item in seq:
        if item is None or item[0] is None:
            continue
        if not out or out[-1] != item:
            out.append(item)
    return out


async def test_stage_sequence_with_refinement(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A run with two LLM rounds and a shadow pass records prepare, ask1, check, ask2, check, save, final."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 1)
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    call_count = 0

    def _responder(request_data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        sw = switched_cluster_ids(request_data) or ["c01", "c02"]
        if call_count == 2 and len(sw) >= 2:
            prop = _make_proposal(
                [_make_device("d1", sw[0]), _make_device("d2", sw[1])]
            )
        else:
            prop = _make_proposal([_make_device("d1", sw[0])])
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    seen, unsub = _record_progress(supervisor)
    await supervisor.async_request_run("service")
    await supervisor.run_task
    unsub()

    seq = _stages(seen)
    expected_prefix: list[tuple[str, int | None]] = [
        ("prepare", None),
        ("ask", 1),
        ("check", None),
        ("ask", 2),
        ("check", None),
        ("save", None),
        ("final", None),
    ]
    assert seq[: len(expected_prefix)] == expected_prefix, seq
    # Every value after the first final is final.
    first_final = seq.index(("final", None))
    assert all(item == ("final", None) for item in seq[first_final:])


async def test_repair_turn_does_not_republish(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A repair turn inside one round adds no new progress entry for that round."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    call_count = 0

    def _responder(request_data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            prop = _make_proposal([_make_device("d1", "c99")])
        else:
            prop = _make_proposal([_make_device("d1", "c01")])
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    seen, unsub = _record_progress(supervisor)
    await supervisor.async_request_run("service")
    await supervisor.run_task
    unsub()

    seq = _stages(seen)
    assert seq.count(("ask", 1)) == 1, seq


async def test_progress_cleared_on_every_exit(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """run_progress is None after success, a connect failure, a worker error, a capped run and a raw cancel."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    inner_stage = supervisor._async_run_stage
    fail_stage = {"on": False}

    async def _stage(stage: str, job_path: Any) -> dict[str, Any]:
        if fail_stage["on"]:
            raise LearningStageError("boom")
        return await inner_stage(stage, job_path)

    monkeypatch.setattr(supervisor, "_async_run_stage", _stage)

    # 1. success
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    await supervisor.async_request_run("service")
    await supervisor.run_task
    assert supervisor.coordinator.data.get("run_progress") is None

    # 2. connect failure
    aioclient_mock.clear_requests()
    mock_llm(aioclient_mock, "http://llm.test/v1", lambda _r: {"exc": "connect"})
    await supervisor.async_request_run("service")
    await supervisor.run_task
    assert supervisor.coordinator.data.get("run_progress") is None

    # 3. worker stage error
    aioclient_mock.clear_requests()
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    fail_stage["on"] = True
    await supervisor.async_request_run("service")
    await supervisor.run_task
    fail_stage["on"] = False
    assert supervisor.coordinator.data.get("run_progress") is None

    # 4. capped (a month input cap one token above the month's current usage, so the
    # pre-flight passes but the first ask's estimate breaches it)
    month_used = supervisor._usage_snapshot().month_input
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_MONTH_INPUT_TOKENS: month_used + 1}
    )
    await hass.async_block_till_done()
    aioclient_mock.clear_requests()
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    await supervisor.async_request_run("service")
    await supervisor.run_task
    assert supervisor.coordinator.data["status"] == "capped"
    assert supervisor.coordinator.data.get("run_progress") is None
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_MONTH_INPUT_TOKENS: 2_000_000}
    )
    await hass.async_block_till_done()

    # 5. raw cancel
    aioclient_mock.clear_requests()
    entered = asyncio.Event()

    async def _hang(_data: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _hang)
    await supervisor.async_request_run("service")
    await asyncio.wait_for(entered.wait(), timeout=10)
    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()
    assert supervisor.coordinator.data.get("run_progress") is None


async def test_progress_not_persisted_or_exposed(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """run_progress is not a Store key and not a sensor attribute while a run is going."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()

    async def _hang(_data: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _hang)

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    await asyncio.wait_for(entered.wait(), timeout=10)

    assert "run_progress" not in supervisor._build_learning_store_data()
    state = hass.states.get("sensor.powerguesser_learning_status")
    assert state is not None
    assert "run_progress" not in state.attributes

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()


async def test_run_caps_frozen_at_start(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """Changing the run token caps while a run is going leaves _run_caps at the started values (D-12)."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()

    async def _hang(_data: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _hang)

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    await asyncio.wait_for(entered.wait(), timeout=10)

    started_run_input = supervisor._run_caps.run_input
    from custom_components.powerguesser.const import CONF_RUN_INPUT_TOKENS

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RUN_INPUT_TOKENS: started_run_input + 999}
    )
    await hass.async_block_till_done()

    assert supervisor._run_caps.run_input == started_run_input
    assert supervisor._build_caps().run_input == started_run_input + 999

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()


async def test_set_progress_ignored_outside_learning(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
) -> None:
    """_set_progress while running_job is not learning writes nothing."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    before = dict(supervisor.coordinator.data or {})
    supervisor._set_progress("ask", 1)
    after = supervisor.coordinator.data or {}
    assert after.get("run_progress") is None
    assert "run_progress" not in before or before.get("run_progress") is None


async def test_capped_without_library_never_shows_save(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """A run capped in round 1 with no accepted library never publishes stage save."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_MONTH_INPUT_TOKENS: 1}
    )
    await hass.async_block_till_done()
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    supervisor = entry.runtime_data.learning
    seen, unsub = _record_progress(supervisor)
    await supervisor.async_request_run("service")
    await supervisor.run_task
    unsub()

    seq = _stages(seen)
    assert supervisor.coordinator.data["status"] == "capped"
    assert all(item[0] != "save" for item in seq), seq
