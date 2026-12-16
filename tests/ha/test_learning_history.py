"""HA tests for the run-outcome seam and the history it writes (Plan 20-01 Task 3; TRAIN-06).

Every outcome of a learning run goes through one ``_finish_attempt`` seam that also
records tokens, cost and candidates. The existing caps, loop and status tests are the
sensor-visible guard and must pass unmodified.
"""

from __future__ import annotations

import asyncio
import copy
import json
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import (
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_RUN_INPUT_TOKENS,
)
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


def _fold(outcome: str | None) -> str | None:
    return "interrupted" if outcome == "stopped" else outcome


async def test_success_record_has_tokens_cost_candidates(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """A successful run records tokens_run, a positive cost_run and the committed count."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_PRICE_INPUT: 2.0, CONF_PRICE_OUTPUT: 4.0},
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    await supervisor.run_task

    tokens_run = supervisor.coordinator.data["tokens_run"]
    cost_run = supervisor.coordinator.data["cost_run"]
    assert cost_run is not None and cost_run > 0

    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["outcome"] == "success"
    assert record["in_tokens"] == tokens_run["input"]
    assert record["out_tokens"] == tokens_run["output"]
    assert record["cost"] == pytest.approx(cost_run)
    assert record["candidates"] == len(supervisor.candidates)
    assert record["candidates"] >= 1
    assert record["estimated"] is False


async def test_cost_null_without_both_prices(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """With only one price set the record's cost is null."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRICE_INPUT: 2.0}
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    await supervisor.run_task

    assert supervisor.coordinator.data["cost_run"] is None
    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["outcome"] == "success"
    assert record["cost"] is None


async def test_failed_branches_record_failed(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A connect error, an HTTP error and a worker error each record outcome failed."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    history = entry.runtime_data.run_history

    cases = [
        {"exc": "connect"},
        {"status": 500, "text": "Internal Server Error"},
    ]
    for spec in cases:
        aioclient_mock.clear_requests()
        mock_llm(aioclient_mock, "http://llm.test/v1", lambda req, s=spec: s)
        await supervisor.async_request_run("service")
        await supervisor.run_task
        record = history.finished_runs()[0]
        assert record["outcome"] == "failed"
        assert record["ended_ms"] is not None
        assert record["candidates"] is None

    async def _failing_worker(stage: str, job_path: Any) -> dict[str, Any]:
        raise LearningStageError("memory limit exceeded in clustering")

    monkeypatch.setattr(supervisor, "_async_run_stage", _failing_worker)
    await supervisor.async_request_run("service")
    await supervisor.run_task
    record = history.finished_runs()[0]
    assert record["outcome"] == "failed"
    assert record["ended_ms"] is not None
    assert record["candidates"] is None


async def test_capped_records_capped(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """A cap hit after a library exists records outcome capped with that candidate count."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    def _responder(request_data: Any) -> dict[str, Any]:
        sw = switched_cluster_ids(request_data)
        prop = _make_proposal([_make_device("d1", sw[0])])
        return {"status": 200, "json": chat_completion(json.dumps(prop), usage=(2500, 200))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    preview = await supervisor.async_preview_payload()
    r1_tokens = preview["estimated_input_tokens"]
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RUN_INPUT_TOKENS: r1_tokens + 200}
    )

    await supervisor.async_request_run("service")
    await supervisor.run_task

    assert supervisor.coordinator.data["status"] == "capped"
    assert len(supervisor.candidates) == 1
    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["outcome"] == "capped"
    assert record["candidates"] == 1
    assert record["ended_ms"] is not None


async def test_raw_cancel_records_interrupted(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """A raw run_task.cancel keeps last_attempt stopped and the record interrupted."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    second_call = asyncio.Event()
    calls = 0

    async def _responder(request_data: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if calls == 1:
            sw = switched_cluster_ids(request_data)
            reply = chat_completion(json.dumps(_make_proposal([_make_device("d1", sw[0])])))
            reply["usage"] = None
            return {"status": 200, "json": reply}
        second_call.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    await asyncio.wait_for(second_call.wait(), timeout=10)
    tokens_seen = supervisor.coordinator.data["tokens_run"]["input"]
    assert tokens_seen > 0

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "stopped"
    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["outcome"] == "interrupted"
    assert record["in_tokens"] == tokens_seen


async def test_cost_run_resets_per_run(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """cost_run resets with each run and excludes the previous run's cost."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    # Without prices, cost_run stays None.
    await supervisor.async_request_run("service")
    await supervisor.run_task
    assert supervisor.coordinator.data["cost_run"] is None

    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_PRICE_INPUT: 2.0, CONF_PRICE_OUTPUT: 4.0},
    )
    await supervisor.async_request_run("service")
    await supervisor.run_task
    first_cost = supervisor.coordinator.data["cost_run"]
    month_after_first = supervisor.coordinator.data["month"]["cost"]
    assert first_cost is not None and first_cost > 0

    await supervisor.async_request_run("service")
    await supervisor.run_task
    second_cost = supervisor.coordinator.data["cost_run"]
    month_after_second = supervisor.coordinator.data["month"]["cost"]
    assert second_cost is not None and second_cost > 0
    # The second run's cost_run is only its own cost (the reset happened at run start).
    assert second_cost == pytest.approx(month_after_second - month_after_first)
    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["cost"] == pytest.approx(second_cost)


async def test_cancel_during_start_save_unwinds(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    inprocess_worker: object,
) -> None:
    """A cancel while the start-time save is in flight ends the run cleanly (review L382)."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    original = supervisor._learning_store.async_save
    counter = {"n": 0}

    async def _blocking_save(data: Any) -> Any:
        counter["n"] += 1
        if counter["n"] == 1:
            await asyncio.Event().wait()
        return await original(data)

    supervisor._learning_store.async_save = _blocking_save  # type: ignore[method-assign]

    await supervisor.async_request_run("service")
    await asyncio.sleep(0)
    task = supervisor.run_task
    assert task is not None
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["running_job"] is None
    assert supervisor.run_task is None
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "stopped"
    records = entry.runtime_data.run_history.finished_runs()
    assert len(records) == 1
    assert records[0]["outcome"] == "interrupted"


async def test_empty_digest_records_zero_candidates(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A run whose extract digest has no clusters and no plugs records 0 candidates."""
    from pathlib import Path

    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    # A buffer with no plug channels, so the shadow pass is a no_plugs skip.
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    supervisor = entry.runtime_data.learning
    inner = supervisor._async_run_stage

    async def _stage(stage: str, job_path: Any) -> dict[str, Any]:
        if stage == "extract":
            # Force the empty-digest success path: no clusters, no plugs.
            stage_dir = Path(str(job_path)).parent
            (stage_dir / "digest.json").write_text(
                json.dumps({"clusters": [], "plugs": []}), encoding="utf-8"
            )
            (stage_dir / "digest_meta.json").write_text(
                json.dumps({"days": {"train": [], "val": [], "dropped": []}}),
                encoding="utf-8",
            )
            return {}
        return await inner(stage, job_path)

    monkeypatch.setattr(supervisor, "_async_run_stage", _stage)

    await supervisor.async_request_run("service")
    await supervisor.run_task

    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["outcome"] == "success", supervisor.coordinator.data.get("last_error")
    assert record["candidates"] == 0


async def test_refinement_error_kept_on_success(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful run whose refinement stopped early keeps its last_error verbatim."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    def _responder(request_data: Any) -> dict[str, Any]:
        sw = switched_cluster_ids(request_data)
        prop = _make_proposal([_make_device("d1", sw[0])])
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    inner = supervisor._async_run_stage

    async def _stage(stage: str, job_path: Any) -> dict[str, Any]:
        if stage == "compile_score" and str(job_path).endswith("job_compile_2.json"):
            raise LearningStageError("compile_score timed out after 900 s")
        return await inner(stage, job_path)

    monkeypatch.setattr(supervisor, "_async_run_stage", _stage)

    await supervisor.async_request_run("service")
    await supervisor.run_task

    assert supervisor.coordinator.data["status"] == "idle"
    assert supervisor.coordinator.data["last_error"].startswith(
        "refinement stopped: worker: compile_score timed out"
    )
    record = entry.runtime_data.run_history.finished_runs()[0]
    assert record["outcome"] == "success"


async def test_capped_finish_keeps_concurrent_writes(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """A coordinator write during the capped commit survives the capped finish."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    def _responder(request_data: Any) -> dict[str, Any]:
        sw = switched_cluster_ids(request_data)
        prop = _make_proposal([_make_device("d1", sw[0])])
        return {"status": 200, "json": chat_completion(json.dumps(prop), usage=(2500, 200))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    preview = await supervisor.async_preview_payload()
    r1_tokens = preview["estimated_input_tokens"]
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RUN_INPUT_TOKENS: r1_tokens + 200}
    )

    commit_reached = asyncio.Event()
    gate = asyncio.Event()
    original = supervisor._candidates_store.async_save

    async def _blocking_save(data: Any) -> Any:
        commit_reached.set()
        await gate.wait()
        return await original(data)

    supervisor._candidates_store.async_save = _blocking_save  # type: ignore[method-assign]

    await supervisor.async_request_run("service")
    await asyncio.wait_for(commit_reached.wait(), timeout=10)

    month_before = copy.deepcopy(supervisor.coordinator.data["month"])
    c_data = dict(supervisor.coordinator.data)
    c_data["usable_days"] = {"value": 123.4, "computed_at": "sentinel"}
    supervisor.coordinator.async_set_updated_data(c_data)

    gate.set()
    await supervisor.run_task

    assert supervisor.coordinator.data["status"] == "capped"
    assert supervisor.coordinator.data["usable_days"]["value"] == 123.4
    assert supervisor.coordinator.data["month"] == month_before


async def test_cancel_after_commit_updates_pending_candidates(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """A cancel during the shadow pass leaves pending_candidates correct for the commit."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    shadow_reached = asyncio.Event()

    async def _slow_shadow(*args: Any, **kwargs: Any) -> Any:
        shadow_reached.set()
        await asyncio.Event().wait()

    supervisor._async_shadow_pass = _slow_shadow  # type: ignore[method-assign]

    await supervisor.async_request_run("service")
    await asyncio.wait_for(shadow_reached.wait(), timeout=10)
    expected = len(supervisor.visible_candidates())
    assert expected >= 1

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["pending_candidates"] == expected
    assert supervisor.coordinator.data["pending_candidates"] == len(
        supervisor.visible_candidates()
    )


async def test_cancel_path_store_error_keeps_cancel(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """With the learning-store save raising on cancel, the task still ends cancelled."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()

    async def _responder(request_data: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    await asyncio.wait_for(entered.wait(), timeout=10)

    async def _boom(data: Any) -> Any:
        raise RuntimeError("store down")

    supervisor._learning_store.async_save = _boom  # type: ignore[method-assign]

    task = supervisor.run_task
    assert task is not None
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()


async def test_history_outcome_matches_last_attempt(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
) -> None:
    """After each outcome the newest record equals last_attempt, stopped -> interrupted."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    history = entry.runtime_data.run_history

    def _invariant() -> None:
        last = supervisor.coordinator.data["last_attempt"]["outcome"]
        assert history.finished_runs()[0]["outcome"] == _fold(last)

    # success
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    await supervisor.async_request_run("service")
    await supervisor.run_task
    _invariant()

    # failure
    aioclient_mock.clear_requests()
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 500, "text": "Internal Server Error"},
    )
    await supervisor.async_request_run("service")
    await supervisor.run_task
    _invariant()

    # capped (run_input cap too small for round 1)
    aioclient_mock.clear_requests()
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RUN_INPUT_TOKENS: 10}
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    await supervisor.async_request_run("service")
    await supervisor.run_task
    _invariant()

    # raw cancel
    aioclient_mock.clear_requests()
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_RUN_INPUT_TOKENS: 300_000}
    )
    entered = asyncio.Event()

    async def _responder(request_data: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    await supervisor.async_request_run("service")
    await asyncio.wait_for(entered.wait(), timeout=10)
    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()
    _invariant()
