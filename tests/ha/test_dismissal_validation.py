"""DISM-06: validation is unchanged by any dismissal (Plan 13-07).

No validation or shadow job may ever carry tombstones, and a dismissal must not
remove a capture's holdout window, so plug-holdout validation never becomes
cherry-pickable. The validate and validate_sessions jobs are proven byte-identical
with and without tombstones in the Store.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import pytest

from custom_components.powerguesser.capture import CaptureManager
from custom_components.powerguesser.learning import LearningStageError, LearningSupervisor
from custom_components.powerguesser.panel_views import device_detail
from tests.conftest import async_confirm_candidate, make_switched_candidate
from tests.ha.test_dismissals import _full_evidence, _now_ms, _setup


# ---------------------------------------------------------------------------
# The shadow pass stays tombstone-free (DISM-06)
# ---------------------------------------------------------------------------


async def test_shadow_extract_job_has_no_tombstones_key(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    tmp_path: Path,
) -> None:
    """The shadow extract job (which trains the validation library) carries no tombstones."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )
    job, cache_key, _ = await hass.async_add_executor_job(
        lambda: supervisor._build_extract_job_data(tmp_path, shadow=True)
    )
    assert "tombstones" not in job and "tombstones_rev" not in job
    assert "tombstones_rev" not in cache_key


# ---------------------------------------------------------------------------
# The validate and validate_sessions jobs are byte-identical
# ---------------------------------------------------------------------------


def _record_and_fail(jobs: list[tuple[str, dict[str, Any]]]) -> Any:
    async def _stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        jobs.append((stage, json.loads(Path(job_path).read_text(encoding="utf-8"))))
        raise LearningStageError(f"{stage} crash")

    return _stage


async def _capture_validate_job(
    hass: HomeAssistant, hub: Any, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    jobs: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _record_and_fail(jobs))
    hub.validation._shadow = {"schema_version": 1}
    with pytest.raises(HomeAssistantError):
        await hub.validation.async_run_validation()
    job = next(job for stage, job in jobs if stage == "validate")
    job.pop("validation_time_ms", None)  # a wall-clock stamp, not a dismissal input
    return job


async def test_validate_job_is_byte_identical_with_and_without_tombstones(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The validate job built from build_window_job is identical with and without tombstones."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data

    without = await _capture_validate_job(hass, hub, monkeypatch)
    assert "tombstones" not in without and "tombstones_rev" not in without

    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )
    with_tombstones = await _capture_validate_job(hass, hub, monkeypatch)
    assert with_tombstones == without


async def test_validate_sessions_job_is_byte_identical_with_and_without_tombstones(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The validate_sessions job is identical with and without tombstones in the Store."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data
    hub.validation._device_target_sessions = lambda: [
        {"device_uuid": "u-1", "entity_id": "sensor.x"}
    ]

    async def _capture() -> dict[str, Any]:
        jobs: list[tuple[str, dict[str, Any]]] = []
        monkeypatch.setattr(
            LearningSupervisor, "_async_run_stage", _record_and_fail(jobs)
        )
        hub.validation._shadow = None
        with pytest.raises(HomeAssistantError):
            await hub.validation.async_run_validation()
        return next(job for stage, job in jobs if stage == "validate_sessions")

    without = await _capture()
    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )
    with_tombstones = await _capture()
    assert with_tombstones == without
    assert "tombstones" not in with_tombstones and "tombstones_rev" not in with_tombstones


# ---------------------------------------------------------------------------
# A dismissed capture still protects its holdout window
# ---------------------------------------------------------------------------


async def test_dismissed_capture_window_still_in_holdout_windows(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A dismissed capture's window is still excluded from validation (DISM-06)."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data
    base = _now_ms()
    hub.captures._records = CaptureManager._valid_captures(
        [
            {
                "capture_id": "cap-hold",
                "mode": "window",
                "state": "done",
                "target_kind": "candidate",
                "target_id": "sig-a",
                "created_at": "2026-11-21T20:00:00+00:00",
                "resolved_at": "2026-11-21T20:00:00+00:00",
                "result": {
                    "verdict": "clean",
                    "rise_ms": base,
                    "fall_ms": base + 600_000,
                    "dur_s": 600.0,
                    "grid_s": 30,
                },
                "holdout_window_ms": [base, base + 600_000],
            }
        ]
    )
    await hub.dismissals.async_add(
        {"start_ms": base, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["cap-hold"]}
    )
    assert [base, base + 600_000] in hub.captures.holdout_windows()


# ---------------------------------------------------------------------------
# device detail figures do not move; only excluded_n does
# ---------------------------------------------------------------------------


async def test_devices_detail_validation_figures_unchanged_but_excluded_n_moves(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A dismissal changes no validation figure; only excluded_n moves 0 -> 1."""
    cand_d = make_switched_candidate("sig-d", "D")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand_d]
    )
    hub = entry.runtime_data
    base = _now_ms()
    starts = [base - i * 86_400_000 for i in range(6)]
    await async_confirm_candidate(hass, entry, "sig-d", "D")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "D")
    uuid = str(sub.data["device_uuid"])
    active_v = hub.devices.record(uuid)["active_v"]
    hub.learning._device_evidence[uuid] = {**_full_evidence(starts), "active_v": active_v}

    before = device_detail(hub, uuid)
    assert before["validation"]["excluded_n"] == 0

    await hub.dismissals.async_add(
        {
            "start_ms": starts[-1],
            "dur_s": 600.0,
            "step_ms": 30_000,
            "owner": {"kind": "device", "id": uuid},
        }
    )
    after = device_detail(hub, uuid)
    assert after["validation"]["excluded_n"] == 1
    changed = {
        key
        for key in before["validation"]
        if before["validation"][key] != after["validation"][key]
    }
    assert changed == {"excluded_n"}
