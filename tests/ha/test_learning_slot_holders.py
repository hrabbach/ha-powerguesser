"""Slot-holder naming: every job that holds the shared slot is named (Phase 20, D-18).

The exclusive-stage helpers (back-fill, share bundle) and the validation stages
(validate, validate_sessions) set ``running_job`` while they run, so the panel can
tell a learning run from any other holder and Cancel can refuse non-learning
holders. The value is cleared with ``run_task`` and never touches ``status``.
"""

import asyncio
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.powerguesser.learning import LearningSupervisor
from custom_components.powerguesser.panel_views import learning_state_view
from tests.conftest import async_set_power, async_setup_via_flow


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup_supervisor(
    hass: HomeAssistant, energy_manager: object, std_prefs: dict[str, Any]
) -> tuple[Any, LearningSupervisor]:
    energy_manager.data = std_prefs  # type: ignore[attr-defined]
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    return entry, entry.runtime_data.learning


def _blocked_stage(
    entered: asyncio.Event, release: asyncio.Event, outputs: dict[str, Any]
):
    async def _stage(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        entered.set()
        await release.wait()
        return outputs

    return _stage


async def test_backfill_stage_sets_running_job(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A held back-fill stage reads running_job 'backfill'; status is unchanged."""
    _entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()
    status_before = supervisor.coordinator.data["status"]

    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _blocked_stage(entered, release, {"preview": {}, "row_count": 0}),
    )

    task = await supervisor.async_start_exclusive_stage("backfill", "job_backfill.json")
    await entered.wait()

    assert supervisor.coordinator.data["running_job"] == "backfill"
    assert supervisor.coordinator.data["status"] == status_before

    release.set()
    await task
    assert supervisor.coordinator.data["running_job"] is None


async def test_bundle_stage_sets_running_job(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A held share-bundle stage reads running_job 'bundle'."""
    _entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()
    status_before = supervisor.coordinator.data["status"]

    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _blocked_stage(
            entered, release, {"sha256": "", "total_bytes": 0, "sections": []}
        ),
    )

    task = await supervisor.async_start_exclusive_stage("bundle", "job_bundle.json")
    await entered.wait()

    assert supervisor.coordinator.data["running_job"] == "bundle"
    assert supervisor.coordinator.data["status"] == status_before

    release.set()
    await task
    assert supervisor.coordinator.data["running_job"] is None


async def test_validate_stages_set_validation(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both validate and validate_sessions read running_job 'validation' while held."""
    _entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)

    for stage in ("validate", "validate_sessions"):
        entered = asyncio.Event()
        release = asyncio.Event()
        monkeypatch.setattr(
            LearningSupervisor,
            "_async_run_stage",
            _blocked_stage(entered, release, {}),
        )

        task = asyncio.ensure_future(
            supervisor.async_run_exclusive_stage(stage, "job_validate.json")
        )
        await entered.wait()

        assert supervisor.coordinator.data["running_job"] == "validation"

        release.set()
        await task
        assert supervisor.coordinator.data["running_job"] is None


async def test_cancelled_stage_clears_running_job(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cancelling a held back-fill stage clears running_job."""
    _entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()

    async def _forever(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        entered.set()
        await asyncio.Event().wait()
        return {}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _forever)

    task = await supervisor.async_start_exclusive_stage("backfill", "job_backfill.json")
    await entered.wait()
    assert supervisor.coordinator.data["running_job"] == "backfill"

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["running_job"] is None


async def test_followup_refit_sets_its_own(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The stage's running_job is cleared before the queued refit runs its own write."""
    _entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()
    seen_at_refit: list[Any] = []

    async def _fake_refit(self: LearningSupervisor) -> None:
        # The ordering truth: the stage value is already cleared.
        seen_at_refit.append(self.coordinator.data["running_job"])
        # Mirror _async_run_refit's own running_job write (learning.py:4386).
        c_data = dict(self.coordinator.data)
        c_data["running_job"] = "refit"
        self.coordinator.async_set_updated_data(c_data)

    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _blocked_stage(entered, release, {"preview": {}, "row_count": 0}),
    )
    monkeypatch.setattr(LearningSupervisor, "_async_maybe_refit", _fake_refit)

    task = await supervisor.async_start_exclusive_stage("backfill", "job_backfill.json")
    await entered.wait()
    assert supervisor.coordinator.data["running_job"] == "backfill"

    release.set()
    await task

    assert seen_at_refit == [None]
    assert supervisor.coordinator.data["running_job"] == "refit"


async def test_sensor_shows_new_values(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The learning status sensor exposes running_job 'backfill' while the stage is held."""
    _entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)
    entered = asyncio.Event()
    release = asyncio.Event()

    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _blocked_stage(entered, release, {"preview": {}, "row_count": 0}),
    )

    task = await supervisor.async_start_exclusive_stage("backfill", "job_backfill.json")
    await entered.wait()
    await hass.async_block_till_done()

    state = hass.states.get("sensor.powerguesser_learning_status")
    assert state is not None
    assert state.attributes.get("running_job") == "backfill"

    release.set()
    await task
    await hass.async_block_till_done()
    state = hass.states.get("sensor.powerguesser_learning_status")
    assert state is not None
    assert state.attributes.get("running_job") is None


async def test_sync_stage_leaves_slot_clean(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stage that finishes inside its eager start leaves the slot clean, no stale value."""
    entry, supervisor = await _setup_supervisor(hass, energy_manager, std_prefs)

    async def _instant(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        return {"preview": {}, "row_count": 0}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _instant)

    task = await supervisor.async_start_exclusive_stage("backfill", "job_backfill.json")
    await task
    await hass.async_block_till_done()

    assert supervisor.coordinator.data["running_job"] is None
    assert supervisor._job_active() is False
    assert learning_state_view(entry.runtime_data)["running_job"] is None
