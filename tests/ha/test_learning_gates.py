"""Tests for learning gates: endpoint, consent, data sufficiency, and preview/validated modes."""

import asyncio
from datetime import timedelta
import logging
from unittest.mock import patch
import pytest

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
import homeassistant.util.dt as dt_util

from custom_components.powerguesser.const import (
    CONF_LLM_BASE_URL,
    CONF_LLM_MODEL,
    CONF_MONTH_COST_LIMIT,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SHARE_NAMES,
    DOMAIN,
    ISSUE_LEARNING_CAPPED,
    SERVICE_LEARN,
)
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.engine.learning.budget import month_key
from custom_components.powerguesser.panel_views import learning_state_view
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
    proposal_responder,
)
from tests.fixtures.learning.synth import SynthSpec


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def test_no_endpoint_blocks_learning(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
) -> None:
    """Test missing endpoint configuration blocks learning and makes zero HTTP requests."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    supervisor = entry.runtime_data.learning

    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)

    assert exc_info.value.translation_key == "no_endpoint"
    assert supervisor.coordinator.data["status"] == "blocked"
    assert supervisor.coordinator.data["blocked_reason"] == "no_endpoint"
    assert len(aioclient_mock.mock_calls) == 0


async def test_no_consent_blocks_learning(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
) -> None:
    """Test missing or mismatched consent blocks learning and makes zero HTTP requests."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    supervisor = entry.runtime_data.learning

    # Case 1: No consent record
    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc_info.value.translation_key == "no_consent"
    assert supervisor.coordinator.data["status"] == "blocked"
    assert supervisor.coordinator.data["blocked_reason"] == "no_consent"
    assert len(aioclient_mock.mock_calls) == 0

    # Case 2: Consent record for different host
    await supervisor.consent_store.async_grant("http://other.host/v1", False)
    with pytest.raises(ServiceValidationError) as exc_info2:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc_info2.value.translation_key == "no_consent"
    assert len(aioclient_mock.mock_calls) == 0

    # Case 3: Consent flag mismatch (options has share_entity_names=True, consent granted with False)
    await supervisor.consent_store.async_grant("http://llm.test/v1", False)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SHARE_NAMES: True}
    )
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError) as exc_info3:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc_info3.value.translation_key == "no_consent"
    assert len(aioclient_mock.mock_calls) == 0


async def test_insufficient_data_blocks_learning(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test 6.99 usable days raises insufficient_data with days_remaining 1."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    await async_seed_consent(hass, host="llm.test", names=False)
    supervisor = entry.runtime_data.learning

    # Mock usable days to 6.99
    supervisor.invalidate_usable_days_cache()
    monkeypatch.setattr(
        supervisor, "_async_compute_usable_days", lambda: asyncio.sleep(0, result=6.99)
    )

    with pytest.raises(ServiceValidationError) as exc_info:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)

    assert exc_info.value.translation_key == "insufficient_data"
    assert exc_info.value.translation_placeholders == {"days_remaining": "1"}
    assert supervisor.coordinator.data["status"] == "blocked"
    assert supervisor.coordinator.data["blocked_reason"] == "insufficient_data"
    assert len(aioclient_mock.mock_calls) == 0


async def test_gate_ordering_hierarchy(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
) -> None:
    """Test gates fail in strict order: no_endpoint -> no_consent -> insufficient_data."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    supervisor = entry.runtime_data.learning

    # Gate 1 fails
    with pytest.raises(ServiceValidationError) as exc_info1:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc_info1.value.translation_key == "no_endpoint"

    # Add endpoint -> Gate 2 fails
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    with pytest.raises(ServiceValidationError) as exc_info2:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc_info2.value.translation_key == "no_consent"

    # Add consent -> Gate 3 fails
    await async_seed_consent(hass, host="llm.test", names=False)
    with pytest.raises(ServiceValidationError) as exc_info3:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc_info3.value.translation_key == "insufficient_data"


async def test_preview_mode_and_validated_mode(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test 7.0 days runs in preview mode (validated False); 21.0 runs in validated True."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    await async_seed_consent(hass, host="llm.test", names=False)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(2))
    supervisor = entry.runtime_data.learning

    # 1. 7.0 days -> validated False
    supervisor.invalidate_usable_days_cache()
    monkeypatch.setattr(
        supervisor, "_async_compute_usable_days", lambda: asyncio.sleep(0, result=7.0)
    )
    await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    await supervisor.run_task
    assert supervisor.coordinator.data["status"] == "idle"
    assert supervisor.coordinator.data["last_run"]["preview"] is True
    assert all(c.get("scores", {}).get("validated") is False for c in supervisor.candidates)

    # 2. 21.0 days -> validated True
    supervisor.invalidate_usable_days_cache()
    monkeypatch.setattr(
        supervisor, "_async_compute_usable_days", lambda: asyncio.sleep(0, result=21.0)
    )
    await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    await supervisor.run_task
    assert supervisor.coordinator.data["status"] == "idle"
    assert supervisor.coordinator.data["last_run"]["preview"] is False
    assert all(c.get("scores", {}).get("validated") is True for c in supervisor.candidates)


async def test_endpoint_concurrency_snapshot(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """Test changing entry.data while run waits leaves existing run on snapshot endpoint."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry, base_url="http://llm.old/v1", model="old-model")
    await async_seed_consent(hass, host="llm.old", names=False)
    supervisor = entry.runtime_data.learning

    first_req_received = asyncio.Event()
    unblock_first = asyncio.Event()

    resp_fn = proposal_responder(2)

    def _responder_old(data: object) -> dict:
        first_req_received.set()
        # wait before answering
        return resp_fn(data)

    async def _async_responder_old(data: object) -> dict:
        first_req_received.set()
        await unblock_first.wait()
        return resp_fn(data)

    mock_llm(aioclient_mock, "http://llm.old/v1", _async_responder_old)
    mock_llm(aioclient_mock, "http://llm.new/v1", resp_fn)

    # Start first run
    await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    await first_req_received.wait()

    # Now change endpoint while first run is in-flight
    await async_seed_llm(hass, entry, base_url="http://llm.new/v1", model="new-model")
    await async_seed_consent(hass, host="llm.new", names=False)

    # Unblock first run
    unblock_first.set()
    await supervisor.run_task
    assert supervisor.coordinator.data["status"] == "idle"

    # Verify first run called old endpoint
    assert any("llm.old" in str(call[1]) for call in aioclient_mock.mock_calls)

    # Start second run
    aioclient_mock.mock_calls.clear()
    await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    await supervisor.run_task
    assert supervisor.coordinator.data["status"] == "idle"

    # Second run must call new endpoint
    assert any("llm.new" in str(call[1]) for call in aioclient_mock.mock_calls)


async def test_passive_gate_reevaluation(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test settings change or refresh re-evaluates gates when idle or blocked."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    supervisor = entry.runtime_data.learning

    # At start, no endpoint -> blocked
    assert supervisor.coordinator.data["status"] == "blocked"
    assert supervisor.coordinator.data["blocked_reason"] == "no_endpoint"

    # Provide endpoint
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    await supervisor.async_settings_changed()
    assert supervisor.coordinator.data["status"] == "blocked"
    assert supervisor.coordinator.data["blocked_reason"] == "no_consent"

    # Provide consent
    await async_seed_consent(hass, host="llm.test", names=False)
    supervisor.invalidate_usable_days_cache()
    monkeypatch.setattr(
        supervisor, "_async_compute_usable_days", lambda: asyncio.sleep(0, result=10.0)
    )
    await supervisor.async_settings_changed()
    # Now all gates pass -> idle
    assert supervisor.coordinator.data["status"] == "idle"
    assert supervisor.coordinator.data["blocked_reason"] is None


async def test_refused_trigger_keeps_last_result(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test refused trigger changes only status and blocked_reason, keeping last_run and tokens."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    await async_seed_consent(hass, host="llm.test", names=False)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(2))
    supervisor = entry.runtime_data.learning

    # Run 1 succeeds
    await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    await supervisor.run_task
    assert supervisor.coordinator.data["status"] == "idle"
    initial_last_run = supervisor.coordinator.data["last_run"]
    initial_tokens_run = supervisor.coordinator.data["tokens_run"]
    initial_month = supervisor.coordinator.data["month"]
    initial_last_error = supervisor.coordinator.data["last_error"]

    # Revoke consent (simulate invalid host)
    await supervisor.consent_store.async_grant("http://other.host/v1", False)

    with pytest.raises(ServiceValidationError) as exc:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)
    assert exc.value.translation_key == "no_consent"

    c_data = supervisor.coordinator.data
    assert c_data["status"] == "blocked"
    assert c_data["blocked_reason"] == "no_consent"
    assert c_data["last_run"] == initial_last_run
    assert c_data["tokens_run"] == initial_tokens_run
    assert c_data["month"] == initial_month
    assert c_data["last_error"] == initial_last_error


async def _setup_ready_supervisor(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
) -> object:
    """A ready entry: energy prefs, a 22-day synth buffer, an endpoint and consent."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


def _seed_month(supervisor: object, **figures: object) -> None:
    """Seed the current month's figures so _usage_snapshot reads them."""
    c_data = dict(supervisor.coordinator.data)
    c_data["month"] = {
        "key": month_key(dt_util.now()),
        "input": int(figures.get("input", 0)),
        "output": int(figures.get("output", 0)),
        "cost": figures.get("cost"),
    }
    supervisor.coordinator.async_set_updated_data(c_data)


async def test_preflight_refuses_reached_month_cap(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A month input usage at the cap refuses Start before any request, process or status change."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    caps = supervisor._build_caps()
    _seed_month(supervisor, input=caps.month_input)

    status_before = supervisor.coordinator.data["status"]
    blocked_before = supervisor.coordinator.data["blocked_reason"]
    stages: list[str] = []
    inner = supervisor._async_run_stage

    async def _stage(stage: str, job_path: object) -> dict:
        stages.append(stage)
        return await inner(stage, job_path)

    monkeypatch.setattr(supervisor, "_async_run_stage", _stage)

    with pytest.raises(ServiceValidationError) as exc:
        await supervisor.async_request_run("service")

    assert exc.value.translation_key == "cap_reached"
    assert len(aioclient_mock.mock_calls) == 0
    assert supervisor.run_task is None
    assert stages == []
    assert supervisor.coordinator.data["status"] == status_before
    assert supervisor.coordinator.data["blocked_reason"] == blocked_before


async def test_preflight_passes_one_below(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """One token below the month input cap lets the Start through."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    caps = supervisor._build_caps()
    _seed_month(supervisor, input=caps.month_input - 1)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await supervisor.run_task


async def test_preflight_ignores_run_caps(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """A previous run's tokens at the run cap never refuse a Start."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    caps = supervisor._build_caps()
    c_data = dict(supervisor.coordinator.data)
    c_data["tokens_run"] = {"input": caps.run_input, "output": caps.run_output}
    supervisor.coordinator.async_set_updated_data(c_data)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await supervisor.run_task


async def test_preflight_cost_needs_both_prices(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """Month cost at the limit is refused only when both prices are set."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    # One price unset: the month cost is ignored, the Start is accepted.
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_MONTH_COST_LIMIT: 5.0,
            CONF_PRICE_INPUT: 2.0,
        },
    )
    await hass.async_block_till_done()
    _seed_month(supervisor, cost=5.0)
    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await supervisor.run_task

    # Both prices set: month cost at the limit refuses cap_reached.
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_PRICE_OUTPUT: 4.0},
    )
    await hass.async_block_till_done()
    _seed_month(supervisor, cost=5.0)
    with pytest.raises(ServiceValidationError) as exc:
        await supervisor.async_request_run("service")
    assert exc.value.translation_key == "cap_reached"
    assert supervisor.run_task is None


async def test_schedule_skips_on_cap_reached(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The weekly schedule at the configured time logs the skip and starts nothing when the month cap is reached."""
    caplog.set_level(logging.INFO)
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    caps = supervisor._build_caps()
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "idle"
    c_data["blocked_reason"] = None
    c_data["month"] = {
        "key": month_key(dt_util.now()),
        "input": caps.month_input,
        "output": 0,
        "cost": None,
    }
    supervisor.coordinator.async_set_updated_data(c_data)

    calls: list[str] = []
    refusals: list[str | None] = []
    real = supervisor.async_request_run

    async def _spy(trigger: str) -> None:
        calls.append(trigger)
        try:
            await real(trigger)
        except ServiceValidationError as err:
            refusals.append(err.translation_key)
            raise

    monkeypatch.setattr(supervisor, "async_request_run", _spy)

    # Fire the weekly schedule callback at the configured weekday and time.
    now = dt_util.now()
    days_to_tue = (1 - now.weekday()) % 7 or 7
    tue_230 = (now + timedelta(days=days_to_tue)).replace(
        hour=2, minute=30, second=0, microsecond=0
    )
    await supervisor._async_on_schedule(tue_230)

    assert calls == ["schedule"]
    assert refusals == ["cap_reached"]
    assert aioclient_mock.call_count == 0
    assert supervisor.run_task is None
    assert "Scheduled learning run skipped by gate" in caplog.text


async def test_rollover_then_start(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """A first Start of a new month persists the rollover (new key, counters 0, cap cleared) before the pre-flight."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    caps = supervisor._build_caps()
    this_month = month_key(dt_util.now())
    last_key = month_key(dt_util.now().replace(day=1) - timedelta(days=1))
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

    # 1. The read model answers 0 for the new month but leaves the stored key and status.
    view = learning_state_view(entry.runtime_data)
    assert view["month"]["in_tokens"] == 0
    assert view["month"]["out_tokens"] == 0
    assert supervisor.coordinator.data["status"] == "capped"
    assert supervisor.coordinator.data["month"]["key"] == last_key

    # 2. The first Start persists the rollover before the pre-flight and is accepted.
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))
    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    assert supervisor.coordinator.data["month"]["key"] == this_month
    assert supervisor.coordinator.data["month"]["input"] == 0
    assert supervisor.coordinator.data["month"]["output"] == 0
    stored = await supervisor._learning_store.async_load()
    assert stored["month"]["key"] == this_month
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEARNING_CAPPED) is None
    await supervisor.run_task


def _publish_profile(entry: ConfigEntry, *, assumed: bool) -> None:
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
async def test_interval_assumed_refuses_learning(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An assumed interval refuses Start before any request, worker stage, run or status change."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    _publish_profile(entry, assumed=True)

    status_before = supervisor.coordinator.data["status"]
    blocked_before = supervisor.coordinator.data["blocked_reason"]
    issues_before = {
        issue_id
        for (domain, issue_id) in ir.async_get(hass).issues
        if domain == DOMAIN
    }
    stages: list[str] = []
    inner = supervisor._async_run_stage

    async def _stage(stage: str, job_path: object) -> dict:
        stages.append(stage)
        return await inner(stage, job_path)

    monkeypatch.setattr(supervisor, "_async_run_stage", _stage)

    with pytest.raises(ServiceValidationError) as exc:
        await hass.services.async_call(DOMAIN, SERVICE_LEARN, blocking=True)

    assert exc.value.translation_key == "interval_assumed"
    assert len(aioclient_mock.mock_calls) == 0
    assert supervisor.run_task is None
    assert stages == []
    assert supervisor.coordinator.data["status"] == status_before
    assert supervisor.coordinator.data["blocked_reason"] == blocked_before
    issues_after = {
        issue_id
        for (domain, issue_id) in ir.async_get(hass).issues
        if domain == DOMAIN
    }
    assert issues_after == issues_before

    # A missing snapshot counts as assumed (the Learn button path).
    entry.runtime_data.profile_coordinator.async_set_updated_data(None)
    with pytest.raises(ServiceValidationError) as exc2:
        await supervisor.async_request_run("button")
    assert exc2.value.translation_key == "interval_assumed"
    assert supervisor.run_task is None
    assert len(aioclient_mock.mock_calls) == 0


@pytest.mark.interval_gate_enabled
async def test_measured_interval_lets_learning_start(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """A measured interval lets the same Start proceed exactly as before."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    _publish_profile(entry, assumed=False)
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(1))

    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await supervisor.run_task


@pytest.mark.interval_gate_enabled
async def test_schedule_skips_on_interval_assumed(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The weekly schedule logs the skip and starts nothing while the interval is assumed."""
    caplog.set_level(logging.INFO)
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    _publish_profile(entry, assumed=True)

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    calls: list[str] = []
    refusals: list[str | None] = []
    real = supervisor.async_request_run

    async def _spy(trigger: str) -> None:
        calls.append(trigger)
        try:
            await real(trigger)
        except ServiceValidationError as err:
            refusals.append(err.translation_key)
            raise

    monkeypatch.setattr(supervisor, "async_request_run", _spy)

    now = dt_util.now()
    days_to_tue = (1 - now.weekday()) % 7 or 7
    tue_230 = (now + timedelta(days=days_to_tue)).replace(
        hour=2, minute=30, second=0, microsecond=0
    )
    await supervisor._async_on_schedule(tue_230)

    assert calls == ["schedule"]
    assert refusals == ["interval_assumed"]
    assert aioclient_mock.call_count == 0
    assert supervisor.run_task is None
    assert "Scheduled learning run skipped by gate" in caplog.text


@pytest.mark.interval_gate_enabled
async def test_interval_gate_order(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict,
    aioclient_mock: object,
    inprocess_worker: None,
) -> None:
    """interval_assumed comes after the endpoint, consent and data gates and before cap_reached."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, washer=True))
    supervisor = entry.runtime_data.learning
    _publish_profile(entry, assumed=True)

    # No endpoint + assumed: the endpoint gate answers first.
    with pytest.raises(ServiceValidationError) as exc1:
        await supervisor.async_request_run("service")
    assert exc1.value.translation_key == "no_endpoint"

    await async_seed_llm(hass, entry, base_url="http://llm.test/v1")
    await async_seed_consent(hass, host="llm.test", names=False)

    # 6.99 usable days + assumed: insufficient_data answers first.
    supervisor.invalidate_usable_days_cache()
    with patch.object(
        supervisor,
        "_async_compute_usable_days",
        lambda: asyncio.sleep(0, result=6.99),
    ):
        with pytest.raises(ServiceValidationError) as exc2:
            await supervisor.async_request_run("service")
    assert exc2.value.translation_key == "insufficient_data"

    # Enough days, the month cap reached + assumed: interval_assumed answers first.
    supervisor.invalidate_usable_days_cache()
    caps = supervisor._build_caps()
    _seed_month(supervisor, input=caps.month_input)
    with pytest.raises(ServiceValidationError) as exc3:
        await supervisor.async_request_run("service")
    assert exc3.value.translation_key == "interval_assumed"

    # The month cap reached + measured: cap_reached.
    _publish_profile(entry, assumed=False)
    with pytest.raises(ServiceValidationError) as exc4:
        await supervisor.async_request_run("service")
    assert exc4.value.translation_key == "cap_reached"
