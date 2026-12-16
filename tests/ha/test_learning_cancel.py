"""async_cancel_run: a user cancel returns the integration cleanly to idle (Phase 20, D-11).

The cancel matrix (D-11): during an LLM round, during the shadow pass, while a start
is pending, a double cancel, every other slot holder, the unload path and the D-37
armed-cancel-over-a-still-pending-start. A cancel ends the run as ``cancelled`` with
status ``idle``, frees the slot before it answers, starts no follow-up and never
touches ``_stopped``.
"""

import asyncio
import json
import os
import re
from typing import Any

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.powerguesser.const import CONF_VALIDATE_AFTER_LEARNING
from custom_components.powerguesser.learning import LearningSupervisor
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
    proposal_responder,
)
from tests.fixtures.learning.fake_llm import (
    chat_completion,
    kettle_proposal,
    proposal_for,
)
from tests.fixtures.learning.synth import SynthSpec

_CLUSTER_RE = re.compile(
    r"id=(?P<id>c\d+)\s+kind=(?P<kind>\w+)\s+n=(?P<n>\d+)\s+"
    r"rise=(?P<r10>-?[\d.]+)/(?P<r50>-?[\d.]+)/(?P<r90>-?[\d.]+)\s+"
    r"fall=(?P<f50>-?[\d.]+)\s+dur_min=(?P<d10>[\d.]+)-(?P<d90>[\d.]+)"
)


def _digest_from_request(request_data: Any) -> dict[str, Any]:
    """Rebuild a digest-shaped dict from the rendered digest in an LLM request."""
    if isinstance(request_data, (bytes, bytearray)):
        request_data = request_data.decode("utf-8")
    req = json.loads(request_data) if isinstance(request_data, str) else request_data
    clusters: list[dict[str, Any]] = []
    for m in req.get("messages", []):
        content = m.get("content", "")
        if not isinstance(content, str):
            continue
        for cm in _CLUSTER_RE.finditer(content):
            d10 = float(cm.group("d10"))
            d90 = float(cm.group("d90"))
            clusters.append(
                {
                    "id": cm.group("id"),
                    "kind": cm.group("kind"),
                    "n": int(cm.group("n")),
                    "rise_w": {
                        "p10": float(cm.group("r10")),
                        "p50": float(cm.group("r50")),
                        "p90": float(cm.group("r90")),
                    },
                    "fall_w": {"p50": float(cm.group("f50"))},
                    "dur_min": {"p10": d10, "p50": (d10 + d90) / 2.0, "p90": d90},
                }
            )
    return {"clusters": clusters}


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup_ready(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    *,
    days: int = 22,
) -> Any:
    energy_manager.data = std_prefs  # type: ignore[attr-defined]
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=days, oven=True))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _setup_kettle(
    hass: HomeAssistant,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    *,
    days: int = 35,
) -> Any:
    energy_manager.data = kettle_plug_prefs  # type: ignore[attr-defined]
    _set_std_powers(hass)
    async_set_power(hass, "sensor.kettle_power", 0)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(
        hass, entry, spec=SynthSpec(days=days, oven=True, kettle_plug=True)
    )
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _wait_pending(supervisor: LearningSupervisor, timeout: float = 3.0) -> None:
    """Wait until a start is in flight (``_start_pending``, ``run_task`` still None)."""
    for _ in range(int(timeout / 0.01)):
        if supervisor._start_pending and supervisor.run_task is None:
            return
        await asyncio.sleep(0.01)
    raise AssertionError("start never became pending")


def _round2_blocker(aioclient_mock: Any) -> asyncio.Event:
    """A responder whose first round proposes and whose second round blocks forever."""
    second_call = asyncio.Event()
    calls = 0

    async def _responder(request_data: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if calls == 1:
            proposal = {
                "analysis": "t",
                "schema_version": 1,
                "devices": [
                    {
                        "ref": "d1",
                        "label": "Device d1",
                        "category": "unknown",
                        "tracker_kind": "switched",
                        "member_clusters": ["c01"],
                        "states": [{"name": "on", "cluster_ref": "c01", "role": "main"}],
                        "phase_hint": "single",
                        "confidence": "medium",
                        "rationale": "d1",
                        "ambiguous_with": [],
                        "reference_plug": "",
                    }
                ],
                "rejected_clusters": [],
                "merge_suggestions": [],
            }
            reply = chat_completion(json.dumps(proposal))
            reply["usage"] = None
            return {"status": 200, "json": reply}
        second_call.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    return second_call


async def test_cancel_during_llm_round(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
) -> None:
    """A cancel during an LLM round ends the run as cancelled/idle and frees the slot."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    second_call = _round2_blocker(aioclient_mock)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await second_call.wait()

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert supervisor.run_task is None
    assert data["running_job"] is None
    assert data["status"] == "idle"
    assert data["last_error"] is None
    assert data["last_attempt"]["outcome"] == "cancelled"
    assert supervisor._stopped is False

    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "cancelled"
    assert runs[0]["ended_ms"] is not None

    # A second Start works (the cancel did not latch anything).
    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    assert supervisor.coordinator.data["running_job"] == "learning"
    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()


async def test_cancel_answers_after_slot_free(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
) -> None:
    """At the instant async_cancel_run returns, the job slot is free."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    second_call = _round2_blocker(aioclient_mock)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await second_call.wait()

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    assert supervisor._job_active() is False


async def test_cancel_in_shadow_pass_starts_no_follow_up(
    hass: HomeAssistant,
    energy_manager: object,
    kettle_plug_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel during the shadow pass chains no validation, refit or evidence job (D-02)."""
    entry = await _setup_kettle(hass, energy_manager, kettle_plug_prefs)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_VALIDATE_AFTER_LEARNING: True}
    )
    supervisor = entry.runtime_data.learning

    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda r: {
            "status": 200,
            "json": chat_completion(json.dumps(kettle_proposal(_digest_from_request(r)))),
        },
    )

    # Block the shadow pass's extract (the second extract of the run).
    inprocess = LearningSupervisor._async_run_stage
    counts = {"extract": 0}
    shadow_entered = asyncio.Event()

    async def _wrapped(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        if stage == "extract":
            counts["extract"] += 1
            if counts["extract"] == 2:
                shadow_entered.set()
                await asyncio.Event().wait()
        return await inprocess(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _wrapped)

    validation_calls: list[Any] = []
    refit_calls: list[int] = []
    evidence_calls: list[int] = []

    async def _spy_validation(**kwargs: Any) -> dict[str, Any]:
        validation_calls.append(kwargs)
        return {"status": "refused", "reason": "no_shadow_set"}

    async def _spy_refit() -> None:
        refit_calls.append(1)

    async def _spy_evidence(*args: Any, **kwargs: Any) -> None:
        evidence_calls.append(1)

    monkeypatch.setattr(entry.runtime_data.validation, "async_run_validation", _spy_validation)
    monkeypatch.setattr(supervisor, "_async_maybe_refit", _spy_refit)
    monkeypatch.setattr(supervisor, "_async_maybe_evidence", _spy_evidence)

    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await shadow_entered.wait()

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    assert validation_calls == []
    assert refit_calls == []
    assert evidence_calls == []
    assert entry.runtime_data.validation.latest_report is None
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"


async def test_cancel_during_start_pending(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel waits for a pending start, then cancels the run; a refused start answers nothing."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 200, "json": chat_completion(json.dumps(proposal_for({}, devices=[])))},
    )

    usable = {"value": 22.0}
    release = asyncio.Event()

    async def _slow_usable_days() -> float:
        await release.wait()
        return usable["value"]

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _slow_usable_days)

    # Part A: the start completes; the cancel then cancels that run.
    start_task = asyncio.ensure_future(supervisor.async_request_run("panel"))
    await _wait_pending(supervisor)
    cancel_task = asyncio.ensure_future(supervisor.async_cancel_run())
    await asyncio.sleep(0.05)
    usable["value"] = 22.0
    release.set()
    answer = await cancel_task
    assert answer == "cancelled"
    await start_task
    await hass.async_block_till_done()
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"

    # Part B: the start is refused (not enough usable days); the cancel answers nothing.
    release_b = asyncio.Event()
    usable_b = {"value": 2.0}

    async def _slow_usable_days_b() -> float:
        await release_b.wait()
        return usable_b["value"]

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _slow_usable_days_b)

    start_task_b = asyncio.ensure_future(supervisor.async_request_run("panel"))
    await _wait_pending(supervisor)
    cancel_task_b = asyncio.ensure_future(supervisor.async_cancel_run())
    await asyncio.sleep(0.05)
    release_b.set()
    with pytest.raises(ServiceValidationError) as exc:
        await start_task_b
    assert exc.value.translation_key == "insufficient_data"
    answer_b = await cancel_task_b
    assert answer_b == "nothing"
    assert supervisor._cancel_requested is False


async def test_double_cancel_issues_one_task_cancel(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two concurrent cancels deliver one cancellation; both answer cancelled; a third nothing."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    second_call = _round2_blocker(aioclient_mock)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await second_call.wait()

    cancellations = {"n": 0}
    real_cancel = supervisor.run_task.cancel

    def _counting_cancel(*args: Any, **kwargs: Any) -> bool:
        cancellations["n"] += 1
        return real_cancel(*args, **kwargs)

    monkeypatch.setattr(supervisor.run_task, "cancel", _counting_cancel)

    answers = await asyncio.gather(
        supervisor.async_cancel_run(), supervisor.async_cancel_run()
    )
    assert answers == ["cancelled", "cancelled"]
    assert cancellations["n"] == 1
    await hass.async_block_till_done()

    assert await supervisor.async_cancel_run() == "nothing"


async def test_cancel_when_idle_returns_nothing(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
) -> None:
    """With no run, async_cancel_run answers nothing and changes nothing."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    status_before = supervisor.coordinator.data["status"]

    assert await supervisor.async_cancel_run() == "nothing"
    assert supervisor.coordinator.data["status"] == status_before
    assert supervisor.run_task is None
    assert supervisor._cancel_requested is False


@pytest.mark.parametrize(
    "holder", ["rescore", "refit", "evidence", "backfill", "bundle", "validation"]
)
async def test_cancel_ignores_other_slot_holders(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    holder: str,
) -> None:
    """Cancel refuses every non-learning holder at once and never cancels its task."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    entered = asyncio.Event()
    release = asyncio.Event()
    stage_outputs = {
        "backfill": {"preview": {}, "row_count": 0},
        "bundle": {"sha256": "", "total_bytes": 0, "sections": []},
    }

    async def _held_stage(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        entered.set()
        await release.wait()
        return stage_outputs.get(stage, {})

    async def _held_task() -> None:
        entered.set()
        await release.wait()

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _held_stage)

    if holder in ("backfill", "bundle"):
        task = await supervisor.async_start_exclusive_stage(holder, "job.json")
    elif holder == "validation":
        task = asyncio.ensure_future(
            supervisor.async_run_exclusive_stage("validate", "job.json")
        )
    else:
        # A state-level stand-in for rescore/refit/evidence: their own start publishes
        # running_job <holder> and registers run_task; the cancel must not look further.
        supervisor._publish_running_job(holder)
        task = supervisor.entry.async_create_background_task(
            supervisor.hass, _held_task(), f"powerguesser_{holder}"
        )
        supervisor.run_task = task

    await entered.wait()
    assert supervisor.coordinator.data["running_job"] == holder

    answer = await supervisor.async_cancel_run()
    assert answer == "nothing"
    assert supervisor._stopped is False
    assert not task.cancelled()

    release.set()
    await task
    await hass.async_block_till_done()
    assert not task.cancelled()


async def test_unload_cancel_still_stopped(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
) -> None:
    """A raw run_task.cancel() (unload path) keeps the stopped outcome and records interrupted."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    second_call = _round2_blocker(aioclient_mock)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await second_call.wait()
    status_before = supervisor.coordinator.data["status"]

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "stopped"
    assert supervisor.coordinator.data["status"] == status_before
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "interrupted"


async def test_cancel_during_start_save(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel during the run's start-time Store save ends the run as cancelled/idle."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    real_save = supervisor._learning_store.async_save
    save_entered = asyncio.Event()
    save_release = asyncio.Event()
    first = {"value": True}

    async def _blocking_save(data: Any) -> Any:
        if first["value"]:
            first["value"] = False
            save_entered.set()
            await save_release.wait()
        return await real_save(data)

    monkeypatch.setattr(supervisor._learning_store, "async_save", _blocking_save)

    await supervisor.async_request_run("panel")
    await save_entered.wait()

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["last_attempt"]["outcome"] == "cancelled"
    assert data["status"] == "idle"
    assert data["running_job"] is None
    assert supervisor.run_task is None


async def test_cancel_start_wait_timeout_arms(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel whose bounded wait runs out on a still-pending start stays armed and answers requested."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        "custom_components.powerguesser.learning.CANCEL_START_WAIT_S", 0.05
    )

    seen_stages: list[str] = []

    async def _no_stage(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        seen_stages.append(stage)
        raise AssertionError("no worker stage may run")

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _no_stage)

    release = asyncio.Event()

    async def _slow_usable_days() -> float:
        await release.wait()
        return 22.0

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _slow_usable_days)

    start_task = asyncio.ensure_future(supervisor.async_request_run("panel"))
    await _wait_pending(supervisor)

    answer = await supervisor.async_cancel_run()
    assert answer == "requested"
    assert answer != "nothing"
    assert supervisor._start_pending is True
    assert supervisor._cancel_requested is True

    assert await supervisor.async_cancel_run() == "requested"

    release.set()
    await start_task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"
    assert supervisor.coordinator.data["status"] == "idle"
    # The run ends at once; under the eager task factory run_task may still point at
    # the finished task (the plan accepts this; _job_active() is the slot authority).
    assert supervisor._job_active() is False
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "cancelled"
    assert aioclient_mock.call_count == 0
    assert seen_stages == []


async def test_armed_cancel_cleared_on_refused_start(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An armed cancel never outlives a refused start; a later Start runs normally."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        "custom_components.powerguesser.learning.CANCEL_START_WAIT_S", 0.05
    )

    release = asyncio.Event()

    async def _slow_usable_days() -> float:
        await release.wait()
        return 2.0

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _slow_usable_days)

    start_task = asyncio.ensure_future(supervisor.async_request_run("panel"))
    await _wait_pending(supervisor)
    assert await supervisor.async_cancel_run() == "requested"

    release.set()
    with pytest.raises(ServiceValidationError) as exc:
        await start_task
    assert exc.value.translation_key == "insufficient_data"
    await hass.async_block_till_done()

    assert supervisor._cancel_requested is False
    assert await supervisor.async_cancel_run() == "nothing"

    # A following Start with enough data runs normally and reaches its first LLM request.
    async def _enough_usable_days() -> float:
        return 22.0

    monkeypatch.setattr(supervisor, "_async_get_usable_days", _enough_usable_days)
    reached = asyncio.Event()

    async def _responder(_r: Any) -> dict[str, Any]:
        reached.set()
        await asyncio.Event().wait()
        return {"status": 500}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await reached.wait()
    assert supervisor._cancel_requested is False

    assert await supervisor.async_cancel_run() == "cancelled"


async def test_cancel_during_rescore_start_returns_nothing(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel while a rescore start holds _start_pending answers nothing at once."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    release = asyncio.Event()

    async def _slow_bounds() -> list[int]:
        await release.wait()
        return [0, 1]

    monkeypatch.setattr(supervisor, "_async_rescore_due_bounds", _slow_bounds)

    async def _stage(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        return {"S": 0.12, "conflict_share": 0.0, "per_signature": {}}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _stage)

    rescore_task = asyncio.ensure_future(supervisor._async_maybe_rescore())
    await _wait_pending(supervisor)

    answer = await supervisor.async_cancel_run()
    assert answer == "nothing"
    assert supervisor._cancel_requested is False
    assert supervisor._start_pending is True

    release.set()
    await rescore_task
    if supervisor.run_task is not None:
        await supervisor.run_task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["running_job"] is None


# --- Plan 20-04 Task 1: the in-flight estimate, the shielded commit and the reaper --


def _block_capture_proposals(
    monkeypatch: pytest.MonkeyPatch,
    entered: asyncio.Event,
    release: asyncio.Event,
    *,
    fail_after_release: bool = False,
) -> None:
    """Block the candidates commit inside ``_async_capture_proposals`` (after routing)."""

    async def _blocked(self: LearningSupervisor, *args: Any, **kwargs: Any) -> None:
        entered.set()
        await release.wait()
        if fail_after_release:
            raise OSError("commit boom")

    monkeypatch.setattr(LearningSupervisor, "_async_capture_proposals", _blocked)


def _capped_proposal_responder() -> Any:
    """A responder proposing one switched device for c01 with real usage, so round 2 hits the cap."""
    proposal = {
        "analysis": "Test proposal.",
        "schema_version": 1,
        "devices": [
            {
                "ref": "d1",
                "label": "Device d1",
                "category": "unknown",
                "tracker_kind": "switched",
                "member_clusters": ["c01"],
                "states": [{"name": "on", "cluster_ref": "c01", "role": "main"}],
                "phase_hint": "single",
                "confidence": "medium",
                "rationale": "Device for c01.",
                "ambiguous_with": [],
                "reference_plug": "",
            }
        ],
        "rejected_clusters": [],
        "merge_suggestions": [],
    }

    def _responder(_data: Any) -> dict[str, Any]:
        return {
            "status": 200,
            "json": chat_completion(json.dumps(proposal), usage=(2500, 200)),
        }

    return _responder


async def test_cancel_counts_inflight_estimate_once(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    hass_storage: dict[str, Any],
) -> None:
    """A user cancel of an in-flight request counts it once, flagged, and persists the month counters (D-03)."""
    from pathlib import Path

    from custom_components.powerguesser import learning as learning_mod
    from custom_components.powerguesser.const import (
        BUFFER_DIR,
        CONF_MAX_TOKENS,
        CONF_PRICE_INPUT,
        CONF_PRICE_OUTPUT,
        DEFAULT_MAX_TOKENS,
        LEARNING_DIR,
        LEARNING_STORE_KEY,
    )

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_PRICE_INPUT: 1.0, CONF_PRICE_OUTPUT: 2.0},
    )
    await hass.async_block_till_done()

    second_call = _round2_blocker(aioclient_mock)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await second_call.wait()

    # The figure check_request reserved for the in-flight request is exactly the
    # request the client was given: the written round-2 request file.
    root = Path(hass.config.path(BUFFER_DIR, LEARNING_DIR))
    req_files = list(root.glob("*/request_2_1.json"))
    assert len(req_files) == 1, req_files
    body2 = json.loads(req_files[0].read_text(encoding="utf-8"))
    est_in = learning_mod.estimate_tokens(learning_mod.payload_bytes(body2))
    max_tokens = int(entry.options.get(CONF_MAX_TOKENS, DEFAULT_MAX_TOKENS))

    before = dict(supervisor.coordinator.data)
    month_before = dict(before["month"])
    tokens_before = dict(before["tokens_run"])
    cost_before = float(before.get("cost_run") or 0.0)

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["month"]["input"] - month_before["input"] == est_in
    assert data["month"]["output"] - month_before["output"] == max_tokens
    assert data["tokens_run"]["input"] - tokens_before["input"] == est_in
    assert data["tokens_run"]["output"] - tokens_before["output"] == max_tokens
    expected_cost = (est_in / 1_000_000.0) * 1.0 + (max_tokens / 1_000_000.0) * 2.0
    assert float(data["cost_run"]) - cost_before == pytest.approx(expected_cost)

    stored = hass_storage[LEARNING_STORE_KEY]["data"]["month"]
    assert stored["input"] == data["month"]["input"]
    assert stored["output"] == data["month"]["output"]

    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "cancelled"
    assert runs[0]["estimated"] is True


async def test_unload_cancel_adds_no_estimate(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
) -> None:
    """A raw run_task.cancel() adds no estimate; the record reads estimated false (D-32)."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    second_call = _round2_blocker(aioclient_mock)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await second_call.wait()

    before = dict(supervisor.coordinator.data)
    month_before = dict(before["month"])
    tokens_before = dict(before["tokens_run"])

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["month"] == month_before
    assert data["tokens_run"] == tokens_before
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "interrupted"
    assert runs[0]["estimated"] is False


async def test_existing_estimates_not_flagged(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
) -> None:
    """The no-usage local estimate of a normal reply never sets the flag (D-32)."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    base = proposal_responder(1)

    def _responder(data: Any) -> dict[str, Any]:
        res = base(data)
        res["json"]["usage"] = None
        return res

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await supervisor.run_task
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["last_attempt"]["outcome"] == "success"
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "success"
    assert runs[0]["estimated"] is False


async def test_cancel_in_backoff_after_billed_failure_charges_once(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel during the retry back-off after a billed 504 adds no second estimate (T-20-35)."""
    from custom_components.powerguesser import const

    monkeypatch.setattr(const, "RETRY_BACKOFF_S", 30.0)

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    calls = {"n": 0}

    def _responder(_data: Any) -> dict[str, Any]:
        calls["n"] += 1
        return {"status": 504, "text": "gateway timeout"}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None

    for _ in range(500):
        if int((supervisor.coordinator.data.get("month") or {}).get("input", 0)) > 0:
            break
        await asyncio.sleep(0.01)
    else:
        raise AssertionError("the billed 504 was never charged")
    assert calls["n"] == 1

    before = dict(supervisor.coordinator.data)
    month_before = dict(before["month"])
    tokens_before = dict(before["tokens_run"])

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["month"] == month_before
    assert data["tokens_run"] == tokens_before
    assert calls["n"] == 1
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "cancelled"
    assert runs[0]["estimated"] is False


async def test_cancel_in_backoff_after_retryable_status_charges_nothing(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel during the retry back-off after a retryable 503 adds no estimate (T-20-35, round 2 L5901).

    A 503 is retried but never billed, and the on-wire flag is cleared as soon as the
    attempt settles: nothing is on the wire across the back-off, so the cancel charges
    nothing and the history row is not flagged estimated.
    """
    from custom_components.powerguesser import const

    monkeypatch.setattr(const, "RETRY_BACKOFF_S", 60.0)

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    calls = {"n": 0}

    def _responder(_data: Any) -> dict[str, Any]:
        calls["n"] += 1
        return {"status": 503, "text": "service unavailable"}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None

    for _ in range(500):
        if calls["n"] >= 1:
            break
        await asyncio.sleep(0.01)
    else:
        raise AssertionError("the first attempt never ran")
    # Let the mock's 503 settle so the run is genuinely in the back-off, not on the wire.
    await asyncio.sleep(0.2)
    assert supervisor.run_task is not None and not supervisor.run_task.done()

    before = dict(supervisor.coordinator.data)
    month_before = dict(before["month"])
    tokens_before = dict(before["tokens_run"])

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["month"] == month_before
    assert data["tokens_run"] == tokens_before
    assert calls["n"] == 1
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "cancelled"
    assert runs[0]["estimated"] is False


async def test_cancel_in_backoff_after_connect_error_charges_nothing(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cancel during the retry back-off after a connect error adds no estimate (round 2 L5901)."""
    from custom_components.powerguesser import const

    monkeypatch.setattr(const, "RETRY_BACKOFF_S", 60.0)

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    calls = {"n": 0}

    def _responder(_data: Any) -> dict[str, Any]:
        calls["n"] += 1
        return {"exc": "connect"}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None

    for _ in range(500):
        if calls["n"] >= 1:
            break
        await asyncio.sleep(0.01)
    else:
        raise AssertionError("the first attempt never ran")
    await asyncio.sleep(0.2)
    assert supervisor.run_task is not None and not supervisor.run_task.done()

    before = dict(supervisor.coordinator.data)
    month_before = dict(before["month"])
    tokens_before = dict(before["tokens_run"])

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["month"] == month_before
    assert data["tokens_run"] == tokens_before
    runs = supervisor.hub.run_history.finished_runs()
    assert runs[0]["outcome"] == "cancelled"
    assert runs[0]["estimated"] is False


async def test_cancel_inside_commit_completes(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A user cancel inside the shielded commit lets it finish; stores agree and the outcome is cancelled (D-31)."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    entered = asyncio.Event()
    release = asyncio.Event()
    routed: list[str] = []
    cleared = {"n": 0}

    real_route = LearningSupervisor._route_device_matches

    async def _spy_route(self: LearningSupervisor, library: Any, run_id: str, created: str) -> None:
        routed.append(run_id)
        await real_route(self, library, run_id, created)

    monkeypatch.setattr(LearningSupervisor, "_route_device_matches", _spy_route)

    real_clear = supervisor.review.async_clear_merge_outcomes

    async def _spy_clear(*args: Any, **kwargs: Any) -> Any:
        cleared["n"] += 1
        return await real_clear(*args, **kwargs)

    monkeypatch.setattr(supervisor.review, "async_clear_merge_outcomes", _spy_clear)
    _block_capture_proposals(monkeypatch, entered, release)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await asyncio.wait_for(entered.wait(), timeout=20)

    cancel_task = asyncio.ensure_future(supervisor.async_cancel_run())
    await asyncio.sleep(0.05)
    assert cancel_task.done() is False  # the cancel waits for the commit to finish
    release.set()
    answer = await cancel_task
    assert answer == "cancelled"
    await hass.async_block_till_done()

    record = supervisor._candidates_record
    assert record is not None
    committed_run_id = supervisor.hub.run_history.finished_runs()[0]["id"]
    assert record["run_id"] == committed_run_id
    assert routed and routed[-1] == committed_run_id
    assert cleared["n"] >= 1
    assert supervisor.candidates == record["candidates"]
    assert supervisor.coordinator.data["pending_candidates"] == len(
        supervisor.visible_candidates()
    )
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"
    assert supervisor.run_task is None


async def test_second_cancel_during_commit_does_not_abort(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A further cancel delivered while the shielded commit is blocked does not stop it (D-31)."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    entered = asyncio.Event()
    release = asyncio.Event()
    _block_capture_proposals(monkeypatch, entered, release)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await asyncio.wait_for(entered.wait(), timeout=20)
    run_task = supervisor.run_task

    cancel_task = asyncio.ensure_future(supervisor.async_cancel_run())
    await asyncio.sleep(0.05)
    run_task.cancel()  # a second cancellation while the commit is blocked
    await asyncio.sleep(0)
    release.set()
    answer = await cancel_task
    assert answer == "cancelled"
    await hass.async_block_till_done()

    record = supervisor._candidates_record
    assert record is not None
    assert len(record["candidates"]) >= 1
    assert supervisor.candidates == record["candidates"]
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"


async def test_cancel_in_capped_commit_records_cancelled(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A user cancel inside the capped branch's commit records cancelled and commits the capped library (D-31)."""
    from custom_components.powerguesser.const import CONF_RUN_INPUT_TOKENS

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", _capped_proposal_responder())

    preview = await supervisor.async_preview_payload()
    r1_tokens = preview["estimated_input_tokens"]
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_RUN_INPUT_TOKENS: r1_tokens + 200},
    )
    await hass.async_block_till_done()

    entered = asyncio.Event()
    release = asyncio.Event()
    _block_capture_proposals(monkeypatch, entered, release)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await asyncio.wait_for(entered.wait(), timeout=20)

    cancel_task = asyncio.ensure_future(supervisor.async_cancel_run())
    await asyncio.sleep(0.05)
    assert cancel_task.done() is False
    release.set()
    answer = await cancel_task
    assert answer == "cancelled"
    await hass.async_block_till_done()

    record = supervisor._candidates_record
    assert record is not None
    assert len(record["candidates"]) >= 1
    assert supervisor.candidates == record["candidates"]
    assert supervisor.coordinator.data["pending_candidates"] == len(
        supervisor.visible_candidates()
    )
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "cancelled"


async def test_unload_cancel_in_capped_commit_records_stopped(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raw (unload) cancel inside the capped branch's commit records stopped, never running (review round 2 L3521)."""
    from custom_components.powerguesser.const import CONF_RUN_INPUT_TOKENS

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", _capped_proposal_responder())

    preview = await supervisor.async_preview_payload()
    r1_tokens = preview["estimated_input_tokens"]
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_RUN_INPUT_TOKENS: r1_tokens + 200},
    )
    await hass.async_block_till_done()

    entered = asyncio.Event()
    release = asyncio.Event()
    _block_capture_proposals(monkeypatch, entered, release)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await asyncio.wait_for(entered.wait(), timeout=20)

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    # No path may leave the attempt ``running``: the raw cancel inside the capped
    # commit's nested handler records it stopped (D-15) before it re-raises.
    assert data["last_attempt"]["outcome"] == "stopped"
    assert data["running_job"] is None
    runs = supervisor.hub.run_history.finished_runs()
    assert runs, "a raw cancel must still finish the history row, not leave it excluded as running"
    assert runs[0]["outcome"] == "interrupted"


async def test_commit_error_during_cancel_records_failed(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A commit that raises while a user cancel is pending ends the run failed; the cancel still frees the slot."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    entered = asyncio.Event()
    release = asyncio.Event()
    _block_capture_proposals(monkeypatch, entered, release, fail_after_release=True)

    followups = {"refit": 0, "evidence": 0}

    async def _spy_refit() -> None:
        followups["refit"] += 1

    async def _spy_evidence(*args: Any, **kwargs: Any) -> None:
        followups["evidence"] += 1

    monkeypatch.setattr(supervisor, "_async_maybe_refit", _spy_refit)
    monkeypatch.setattr(supervisor, "_async_maybe_evidence", _spy_evidence)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await asyncio.wait_for(entered.wait(), timeout=20)

    cancel_task = asyncio.ensure_future(supervisor.async_cancel_run())
    await asyncio.sleep(0.05)
    release.set()
    answer = await cancel_task
    assert answer == "cancelled"
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["last_attempt"]["outcome"] == "failed"
    assert data["status"] == "failed"
    assert str(data["last_error"]).startswith("OSError")
    assert followups == {"refit": 0, "evidence": 0}
    assert supervisor.run_task is None


async def test_clear_failure_before_save_never_commits_candidates(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WR-03: the S30 merge-outcome clear runs BEFORE the candidates save.

    A raise in the clear mid-commit aborts the run with the previous (still
    current) candidate list and no outcome pointing past it — the store must
    never land a new list whose merge outcomes are stale.
    """
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    before_record = supervisor._candidates_record
    before_candidates = list(supervisor.candidates)

    async def _boom(*args: Any, **kwargs: Any) -> None:
        raise OSError("clear boom")

    monkeypatch.setattr(supervisor.review, "async_clear_merge_outcomes", _boom)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await supervisor.run_task  # the commit error never escapes into the caller
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["last_attempt"]["outcome"] == "failed"
    assert data["status"] == "failed"
    assert str(data["last_error"]).startswith("OSError")
    # The clear blew up before the candidates save: no new list landed, so no
    # stored list can carry the stale-outcome state S30 prevents.
    assert supervisor._candidates_record is before_record
    assert list(supervisor.candidates) == before_candidates


async def test_capped_commit_error_records_failed(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The capped branch's commit raising records failed through _finish_attempt and never escapes the run."""
    from custom_components.powerguesser.const import CONF_RUN_INPUT_TOKENS

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", _capped_proposal_responder())

    preview = await supervisor.async_preview_payload()
    r1_tokens = preview["estimated_input_tokens"]
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_RUN_INPUT_TOKENS: r1_tokens + 200},
    )
    await hass.async_block_till_done()

    async def _boom(self: LearningSupervisor, *args: Any, **kwargs: Any) -> None:
        raise OSError("capped commit boom")

    monkeypatch.setattr(LearningSupervisor, "_async_capture_proposals", _boom)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await supervisor.run_task  # must not raise
    await hass.async_block_till_done()

    data = supervisor.coordinator.data
    assert data["last_attempt"]["outcome"] == "failed"
    assert data["status"] == "failed"
    assert data["running_job"] is None
    assert str(data["last_error"]).startswith("OSError")


async def test_absorbing_wait_survives_two_cancels(hass: HomeAssistant) -> None:
    """The absorb-and-retry wait survives two cancels and ends the outer task cancelled once (T-20-15)."""
    from custom_components.powerguesser.learning import _await_absorbing_cancel

    release = asyncio.Event()
    started = asyncio.Event()
    holder: list[asyncio.Task[Any]] = []

    async def _inner() -> str:
        started.set()
        await release.wait()
        return "done"

    async def _outer() -> None:
        inner = asyncio.ensure_future(_inner())
        holder.append(inner)
        await _await_absorbing_cancel(inner)

    outer = asyncio.ensure_future(_outer())
    await started.wait()
    outer.cancel()
    await asyncio.sleep(0)
    outer.cancel()
    await asyncio.sleep(0)
    assert outer.done() is False

    release.set()
    with pytest.raises(asyncio.CancelledError):
        await outer

    inner = holder[0]
    assert inner.done() and not inner.cancelled()
    assert inner.result() == "done"


async def test_unload_cancel_cancels_commit(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raw (unload) cancel during the commit cancels it as today; no candidates save from this run."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    entered = asyncio.Event()
    release = asyncio.Event()
    _block_capture_proposals(monkeypatch, entered, release)

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None
    await asyncio.wait_for(entered.wait(), timeout=20)

    supervisor.run_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await supervisor.run_task
    await hass.async_block_till_done()

    assert supervisor.candidates == []
    assert supervisor._run_candidates is None
    assert supervisor.coordinator.data["last_attempt"]["outcome"] == "stopped"


@pytest.mark.slow
async def test_cancel_during_extract_reaps_worker(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A user cancel during the extract stage reaps the real worker (no process survives, T-20-15)."""
    from custom_components.powerguesser import learning as learning_mod

    sleep_script = tmp_path / "sleep_worker.py"
    sleep_script.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    monkeypatch.setattr(learning_mod, "WORKER_ENTRY", sleep_script)

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None

    proc = None
    for _ in range(500):
        proc = supervisor._proc
        if proc is not None:
            break
        await asyncio.sleep(0.02)
    assert proc is not None

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    assert proc.returncode is not None
    with pytest.raises(ProcessLookupError):
        os.kill(proc.pid, 0)


@pytest.mark.slow
async def test_cancel_during_proc_wait_reaps_worker(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A user cancel while the stage waits on the child reaps the real worker (T-20-15)."""
    from custom_components.powerguesser import learning as learning_mod

    sleep_script = tmp_path / "quiet_worker.py"
    sleep_script.write_text(
        "import os, time\nos.close(1)\ntime.sleep(60)\n", encoding="utf-8"
    )
    monkeypatch.setattr(learning_mod, "WORKER_ENTRY", sleep_script)

    entry = await _setup_ready(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    await supervisor.async_request_run("panel")
    assert supervisor.run_task is not None

    proc = None
    for _ in range(500):
        proc = supervisor._proc
        if proc is not None:
            break
        await asyncio.sleep(0.02)
    assert proc is not None
    await asyncio.sleep(0.3)  # let the reader hit EOF and reach proc.wait()

    answer = await supervisor.async_cancel_run()
    assert answer == "cancelled"
    await hass.async_block_till_done()

    assert proc.returncode is not None
    with pytest.raises(ProcessLookupError):
        os.kill(proc.pid, 0)
