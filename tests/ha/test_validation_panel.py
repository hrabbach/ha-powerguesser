"""Panel validation runs and the shared slot lease (Plan 20-07; TRAIN-08, D-25, D-26).

An admin starts a validation run from the panel (``powerguesser/validation/run``).
The run claims the shared job slot lease synchronously and keeps it for its whole
duration, so it cannot be pre-empted between its executor hops or between its two
stages; it shows as the slot holder (``running_job`` ``validation``), and its
in-memory ``last_failure`` is readable through ``learning/state``. The lease is
released on every exit, so a later learn Start works.
"""

from __future__ import annotations

import asyncio
import contextlib
import gc
import itertools
import json
import warnings
from pathlib import Path
from typing import Any

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.powerguesser.const import (
    DOMAIN,
    RUN_HISTORY_STORE_KEY,
    SERVICE_LEARN,
)
from custom_components.powerguesser.learning import LearningStageError, LearningSupervisor
from custom_components.powerguesser.panel_views import (
    learning_history_view,
    learning_state_view,
)
from custom_components.powerguesser.validation import ValidationManager
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_seed_shadow_set,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
    proposal_responder,
)

_IDS = itertools.count(100)

_FAKE_SESSION = {"session_id": "s1", "device_uuid": "dev-1"}


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.kettle_power", 0)


def _kettle_artefact() -> dict:
    from tests.fixtures.detect_traces import switched_artefact

    return switched_artefact(
        "sig-shadow-kettle",
        rise=(1800, 2000, 2200),
        fall=(-2200, -2000, -1800),
        dur=(120, 180, 300),
        plateau=(1800, 2000, 2200),
    )


def _kettle_link() -> dict:
    return {
        "entity_id": "sensor.kettle_power",
        "signature_id": "sig-shadow-kettle",
        "kind": "switched",
        "overlap": 0.8,
    }


async def _seed_kettle_shadow(hass: HomeAssistant, entry: Any) -> dict:
    return await async_seed_shadow_set(
        hass, entry, [_kettle_artefact()], [_kettle_link()]
    )


async def _setup_env(
    hass: HomeAssistant,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    *,
    ready: bool = False,
    washer: bool = False,
) -> Any:
    """A kettle-plug entry with a 35-day buffer and a seeded kettle shadow set."""
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = kettle_plug_prefs  # type: ignore[attr-defined]
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(
        hass, entry, SynthSpec(days=35, kettle_plug=True, washer=washer)
    )
    await _seed_kettle_shadow(hass, entry)
    if ready:
        await async_seed_llm(hass, entry)
        await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _run_ws(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/validation/run"})
    return await ws.receive_json()


async def _start(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/learning/start"})
    return await ws.receive_json()


def _ok_report(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "ok",
        "reason": None,
        "train_cutoff_ms": job["shadow"]["train_cutoff_ms"],
        "holdout": {"start_ms": 0, "end_ms": 0, "days": []},
        "devices": [],
        "classes": [],
    }


def _write_stage_outputs(job_path: Any, *, fail: Any | None = None) -> None:
    job = json.loads(Path(str(job_path)).read_text(encoding="utf-8"))
    stage_dir = Path(job["stage_dir"])
    if fail is not None:
        raise fail
    if "shadow" in job:
        (stage_dir / "report.json").write_text(
            json.dumps(_ok_report(job)), encoding="utf-8"
        )
    else:
        (stage_dir / "sessions.json").write_text("[]", encoding="utf-8")


def _blocking_stage(entered: asyncio.Event, release: asyncio.Event, *, fail: Any | None = None):
    async def _stage(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        entered.set()
        await release.wait()
        _write_stage_outputs(job_path, fail=fail)
        return {"stats": {"wall_s": 0.0, "max_rss_kb": 0}}

    return _stage


def _report_stage(*, fail_sessions: Any | None = None):
    async def _stage(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        _write_stage_outputs(job_path, fail=fail_sessions if stage == "validate_sessions" else None)
        return {"stats": {"wall_s": 0.0, "max_rss_kb": 0}}

    return _stage


# --- The refused and answering paths ----------------------------------------------


async def test_validation_run_refused_while_busy(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
) -> None:
    """With a learning run holding the slot, validation/run refuses already_running."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning

    async def _hang() -> None:
        await asyncio.Event().wait()

    supervisor.run_task = entry.async_create_background_task(hass, _hang(), "hang")
    try:
        ws = await hass_ws_client(hass)
        answer = await _run_ws(ws)
        assert answer["success"], answer
        assert answer["result"] == {
            "ok": False,
            "refused": {"code": "already_running", "details": {}},
        }
        assert entry.runtime_data.validation.is_running() is False
    finally:
        supervisor.run_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await supervisor.run_task
        supervisor.run_task = None


async def test_validation_run_answers_before_worker(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """validation/run answers {ok, state} while the validate stage is still blocked."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()
    monkeypatch.setattr(
        LearningSupervisor, "_async_run_stage", _blocking_stage(entered, release)
    )

    ws = await hass_ws_client(hass)
    answer = await _run_ws(ws)
    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    assert answer["result"]["state"]["running_job"] == "validation"
    assert entry.runtime_data.validation.is_running() is True

    await asyncio.wait_for(entered.wait(), timeout=10)
    # Still the slot holder while the stage is blocked.
    assert learning_state_view(entry.runtime_data)["running_job"] == "validation"

    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    report = entry.runtime_data.validation.latest_report
    assert report is not None and report["trigger"] == "panel"
    assert entry.runtime_data.validation.last_failure is None


async def test_running_job_spans_stage_gap(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In the gap between the two stages the state still reads validation (via the lease)."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        ValidationManager, "_device_target_sessions", lambda self: [_FAKE_SESSION]
    )
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _report_stage())

    entered = asyncio.Event()
    release = asyncio.Event()
    real_add_executor = hass.async_add_executor_job

    async def _gated(fn: Any, *args: Any, **kwargs: Any) -> Any:
        if "_prepare_sessions_job" in getattr(fn, "__qualname__", ""):
            entered.set()
            await release.wait()
        return await real_add_executor(fn, *args, **kwargs)

    monkeypatch.setattr(hass, "async_add_executor_job", _gated)

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    # The validate stage has returned and cleared the coordinator holder; the gap is
    # the validate_sessions prepare hop, held here before the next stage publishes.
    await asyncio.wait_for(entered.wait(), timeout=10)
    assert supervisor.coordinator.data["running_job"] is None
    assert learning_state_view(entry.runtime_data)["running_job"] == "validation"

    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert learning_state_view(entry.runtime_data)["running_job"] is None


async def test_second_run_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A second validation/run while the first is going answers already_running."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()
    monkeypatch.setattr(
        LearningSupervisor, "_async_run_stage", _blocking_stage(entered, release)
    )

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=10)

    second = await _run_ws(ws)
    assert second["result"] == {
        "ok": False,
        "refused": {"code": "already_running", "details": {}},
    }

    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_start_refused_during_prepare_hop(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """While the panel run's prepare hop is blocked, every other start refuses already_running."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _report_stage())

    entered = asyncio.Event()
    release = asyncio.Event()
    real_add_executor = hass.async_add_executor_job

    async def _gated(fn: Any, *args: Any, **kwargs: Any) -> Any:
        if "_prepare_job" in getattr(fn, "__qualname__", ""):
            entered.set()
            await release.wait()
        return await real_add_executor(fn, *args, **kwargs)

    monkeypatch.setattr(hass, "async_add_executor_job", _gated)

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=10)
    assert supervisor._job_active() is True

    with pytest.raises(ServiceValidationError) as svc:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert svc.value.translation_key == "already_running"

    start = await _start(ws)
    assert start["result"] == {
        "ok": False,
        "refused": {"code": "already_running", "details": {}},
    }

    with pytest.raises(ServiceValidationError) as bkf:
        await supervisor.async_start_exclusive_stage("backfill", "job.json")
    assert bkf.value.translation_key == "already_running"

    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.validation.last_failure is None


async def test_gap_is_held_by_the_lease(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A queued refit does not start in the gap; it starts only after the lease is released."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        ValidationManager, "_device_target_sessions", lambda self: [_FAKE_SESSION]
    )
    refit_started: list[str] = []

    async def _fake_refit(self: LearningSupervisor, uuid: str) -> None:
        refit_started.append(uuid)

    monkeypatch.setattr(
        entry.runtime_data.devices, "refit_pending_uuids", lambda: ["dev-1"]
    )
    monkeypatch.setattr(LearningSupervisor, "_async_run_refit", _fake_refit)

    entered = asyncio.Event()
    release = asyncio.Event()

    async def _stage(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        if stage == "validate":
            _write_stage_outputs(job_path)
            return {"stats": {"wall_s": 0.0, "max_rss_kb": 0}}
        entered.set()
        await release.wait()
        _write_stage_outputs(job_path)
        return {"stats": {"wall_s": 0.0, "max_rss_kb": 0}}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _stage)

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=10)

    # The gap between the stages: the lease holds the slot, so the refit waits.
    assert refit_started == []
    assert supervisor._job_active() is True

    release.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert refit_started == ["dev-1"]
    assert entry.runtime_data.validation.last_failure is None


# --- The failure memory and its closed code ---------------------------------------


async def test_failure_kept_in_memory(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed panel run records validation_failed, keeps the report, and clears on success."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning

    # A successful run first, so there is a previous report to keep.
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _report_stage())
    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    previous = entry.runtime_data.validation.latest_report
    assert previous is not None and previous["trigger"] == "panel"

    # A worker failure (StageError -> HomeAssistantError validation_failed).
    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _blocking_stage(asyncio.Event(), _released(), fail=LearningStageError("boom")),
    )
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)

    state = learning_state_view(entry.runtime_data)
    failure = state["validation"]["last_failure"]
    assert failure is not None
    assert failure["code"] == "validation_failed"
    assert isinstance(failure["at_ms"], int)
    assert entry.runtime_data.validation.latest_report == previous

    # The next successful run clears it.
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _report_stage())
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert learning_state_view(entry.runtime_data)["validation"]["last_failure"] is None

    # After a reload it is null again (memory only, D-34).
    await hass.config_entries.async_reload(entry.entry_id)
    reloaded = hass.config_entries.async_entries(DOMAIN)[0]
    assert reloaded.runtime_data.validation.last_failure is None


def _released() -> asyncio.Event:
    ev = asyncio.Event()
    ev.set()
    return ev


async def test_last_failure_code_is_closed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An unexpected ServiceValidationError key and a plain error both record validation_failed."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    ws = await hass_ws_client(hass)

    async def _raise_se(*args: Any, **kwargs: Any) -> None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unexpected_key"
        )

    monkeypatch.setattr(ValidationManager, "async_run_validation", _raise_se)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (
        learning_state_view(entry.runtime_data)["validation"]["last_failure"]["code"]
        == "validation_failed"
    )

    async def _raise_runtime(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(ValidationManager, "async_run_validation", _raise_runtime)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (
        learning_state_view(entry.runtime_data)["validation"]["last_failure"]["code"]
        == "validation_failed"
    )


async def test_last_failure_set_before_state_leaves_validation(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The first read whose running_job is not validation already carries the last_failure."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()

    async def _slow_fail(*args: Any, **kwargs: Any) -> None:
        entered.set()
        await release.wait()
        raise RuntimeError("slow boom")

    monkeypatch.setattr(ValidationManager, "async_run_validation", _slow_fail)

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=10)

    mid = learning_state_view(entry.runtime_data)
    assert mid["running_job"] == "validation"
    assert mid["validation"]["last_failure"] is None

    release.set()
    for _ in range(2000):
        state = learning_state_view(entry.runtime_data)
        if state["running_job"] != "validation":
            break
        await asyncio.sleep(0.001)
    assert state["running_job"] != "validation"
    assert state["validation"]["last_failure"] is not None


# --- The lease is released on every exit -------------------------------------------


async def test_lease_released_after_failure_and_unload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After a failure the lease is free (a learn Start works); an unload releases it too."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs, ready=True, washer=True)
    supervisor = entry.runtime_data.learning
    real_run_validation = ValidationManager.async_run_validation

    async def _boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("panel boom")

    monkeypatch.setattr(ValidationManager, "async_run_validation", _boom)

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert supervisor._slot_lease is None
    assert entry.runtime_data.validation.last_failure["code"] == "validation_failed"

    # A learn Start works after the failure (the lease is not stuck).
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    start = await _start(ws)
    assert start["result"]["ok"] is True, start
    await supervisor.run_task

    # Unloading the entry during a panel run releases the lease and starts no refit.
    monkeypatch.setattr(ValidationManager, "async_run_validation", real_run_validation)
    entered = asyncio.Event()

    async def _forever(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _forever)
    refit_started: list[str] = []

    async def _fake_refit(self: LearningSupervisor, uuid: str) -> None:
        refit_started.append(uuid)

    monkeypatch.setattr(
        entry.runtime_data.devices, "refit_pending_uuids", lambda: ["dev-1"]
    )
    monkeypatch.setattr(LearningSupervisor, "_async_run_refit", _fake_refit)

    assert (await _run_ws(ws))["result"]["ok"] is True
    await asyncio.wait_for(entered.wait(), timeout=10)
    assert supervisor._slot_lease is not None

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert supervisor._slot_lease is None
    assert supervisor.run_task is None
    assert refit_started == []


@pytest.mark.parametrize("error", [LearningStageError, RuntimeError])
async def test_lease_released_when_second_stage_raises(
    error: type[Exception],
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raise inside the validate_sessions stage still records the failure and frees the lease."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        ValidationManager, "_device_target_sessions", lambda self: [_FAKE_SESSION]
    )

    # A previous report from a clean run.
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _report_stage())
    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    previous = entry.runtime_data.validation.latest_report
    assert previous is not None

    # The second stage raises: LearningStageError is wrapped, RuntimeError propagates.
    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _report_stage(fail_sessions=error("second stage boom")),
    )
    refit_started: list[str] = []

    async def _fake_refit(self: LearningSupervisor, uuid: str) -> None:
        refit_started.append(uuid)

    monkeypatch.setattr(
        entry.runtime_data.devices, "refit_pending_uuids", lambda: ["dev-1"]
    )
    monkeypatch.setattr(LearningSupervisor, "_async_run_refit", _fake_refit)

    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.runtime_data.validation.last_failure["code"] == "validation_failed"
    assert entry.runtime_data.validation.latest_report == previous
    assert supervisor._slot_lease is None
    assert entry.runtime_data.validation.is_running() is False
    assert learning_state_view(entry.runtime_data)["running_job"] is None
    assert refit_started == ["dev-1"]

    # A learn Start is not refused already_running (the lease is gone).
    try:
        await supervisor.async_request_run("panel")
    except ServiceValidationError as err:
        assert err.translation_key != "already_running", err


async def test_start_run_releases_lease_when_task_creation_raises(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WR-01: a raising async_create_background_task must not wedge the slot lease.

    The claim and the task creation are one atomic step: if the task creation
    raises (the entry is not LOADED, no running loop), the lease is released and
    ``_panel_running`` stays clear, so a later Start / validation / exclusive
    stage is never refused already_running until a reload.
    """
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning
    manager = entry.runtime_data.validation

    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("no running loop")

    monkeypatch.setattr(entry, "async_create_background_task", _boom)

    with pytest.raises(RuntimeError):
        await manager.async_start_run()

    assert manager.is_running() is False
    assert supervisor._slot_lease is None
    assert supervisor._job_active() is False
    # The slot is genuinely free: a later claim succeeds rather than answering
    # already_running forever.
    lease = supervisor.async_claim_slot_lease()
    await supervisor.async_release_slot_lease(lease)


async def test_start_run_closes_the_coroutine_when_task_creation_raises(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raising async_create_background_task leaves no un-awaited coroutine behind (review OpenCode LOW).

    The manager builds ``_async_panel_run(lease)`` before it hands it to
    ``async_create_background_task``. When that call raises, nothing ever awaits
    the coroutine and Python warns ``coroutine ... was never awaited`` when it is
    collected, so the handler must close it explicitly.
    """
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    manager = entry.runtime_data.validation

    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("no running loop")

    monkeypatch.setattr(entry, "async_create_background_task", _boom)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with pytest.raises(RuntimeError):
            await manager.async_start_run()
        gc.collect()

    unawaited = [
        str(record.message)
        for record in caught
        if "was never awaited" in str(record.message)
    ]
    assert unawaited == [], unawaited


async def test_service_validation_takes_no_lease(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The run_validation service path leaves _slot_lease None while it runs."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    release = asyncio.Event()
    monkeypatch.setattr(
        LearningSupervisor, "_async_run_stage", _blocking_stage(entered, release)
    )

    task = asyncio.ensure_future(
        hass.services.async_call(
            DOMAIN, "run_validation", {}, blocking=True, return_response=True
        )
    )
    await asyncio.wait_for(entered.wait(), timeout=10)
    assert supervisor._slot_lease is None

    release.set()
    res = await task
    assert res["status"] == "ok"
    assert supervisor._slot_lease is None


async def test_validation_never_enters_history(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A panel validation run leaves the learning history (and its Store) untouched."""
    entry = await _setup_env(hass, energy_manager, kettle_plug_prefs)
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _report_stage())

    ws = await hass_ws_client(hass)
    assert (await _run_ws(ws))["result"]["ok"] is True
    await hass.async_block_till_done(wait_background_tasks=True)

    assert learning_history_view(entry.runtime_data) == []
    assert RUN_HISTORY_STORE_KEY not in hass_storage
