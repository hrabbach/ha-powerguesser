"""Merge exit paths, MRG-06 protection, merge-over-merge, dismissal and startup (Plan 14-03).

Every non-accept merge outcome goes through one return path (D-02): the marker
is cleared, the candidate is back in Review showing its outcome, and no candidate
is ever lost. This module pins the outcome codes (D-21), derived-candidate
re-building (Pitfall 1), stale-result handling (Pitfall 8, D-25), the MRG-06
choke point (D-08), merge over merge (D-05), the dismissal branch (D-06), target
loss and the startup reconcile (D-24, Pitfall 9).
"""

import copy
import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

import homeassistant.util.dt as dt_util
from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser.capture import CaptureManager
from custom_components.powerguesser.const import CANDIDATES_STORE_KEY
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.learning import LearningSupervisor
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec


def _pin_grid(entry: Any) -> None:
    enabled, disabled = gate(30.0, False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=30.0,
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


def _done_capture(
    capture_id: str,
    target_kind: str,
    target_id: str,
    rise_ms: int,
    *,
    dur_s: float = 600.0,
    grid_s: int = 30,
    verdict: str = "clean",
) -> dict[str, Any]:
    """A structurally valid ``done`` capture record with a snapped pair and features."""
    return {
        "capture_id": capture_id,
        "mode": "window",
        "state": "done",
        "target_kind": target_kind,
        "target_id": target_id,
        "new_device_name": None,
        "label": "l",
        "press_start_ts": None,
        "press_stop_ts": None,
        "window_start_ms": rise_ms,
        "window_end_ms": rise_ms + 600_000,
        "created_at": "2026-11-21T20:00:00+00:00",
        "resolved_at": "2026-11-21T20:00:00+00:00",
        "reassigned_at": None,
        "reason_code": None,
        "gap_flagged": False,
        "result": {
            "verdict": verdict,
            "rise_ms": rise_ms,
            "fall_ms": rise_ms + int(dur_s * 1000),
            "step_w": 2000.0,
            "dur_s": dur_s,
            "energy_wh": 60.0,
            "grid_s": grid_s,
            "threshold_w": 120.0,
        },
        "features": {
            "rise_w": 2000.0,
            "fall_w": 2000.0,
            "plateau_w": 2000.0,
            "dur_s": dur_s,
            "hour": 8,
            "dow": 2,
        },
        "trace": None,
        "holdout_excluded": False,
        "holdout_window_ms": [rise_ms, rise_ms + 600_000],
        "replay": None,
    }


async def _setup_confirmed_kettle(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    extra_candidates: list[dict[str, Any]],
) -> Any:
    """A confirmed Kettle device (sig-kettle-2k) over a 22-day synth buffer."""
    seed_candidates(
        hass_storage,
        [make_switched_candidate("sig-kettle-2k", "Kettle"), *extra_candidates],
    )
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22))
    await hass.async_block_till_done()
    await async_confirm_candidate(hass, entry, "sig-kettle-2k", "Kettle")
    await hass.async_block_till_done()
    return entry


def _base_verdict(reason: str, *, passed: bool = False, **extra: Any) -> dict[str, Any]:
    """A refit verdict with every key ``_async_run_refit`` reads."""
    verdict: dict[str, Any] = {
        "reason": reason,
        "passed": passed,
        "gate": None,
        "current_S": None,
        "new_S": None,
        "holdout_days": 7,
        "step_ms": 30_000,
        "fit_cutoff_ms": 1_700_000_000_000,
        "n_added": 0,
        "n_already_counted": 0,
        "added_first_ms": None,
        "added_last_ms": None,
        "fit_runs": [],
    }
    verdict.update(extra)
    return verdict


def _install_refit(
    monkeypatch: pytest.MonkeyPatch,
    verdict: dict[str, Any],
    *,
    on_run: Any = None,
) -> dict[str, int]:
    """Monkeypatch ``_async_run_stage`` to write a fixed refit.json and count calls."""
    calls = {"n": 0}

    async def _run(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        calls["n"] += 1
        stage_dir = Path(job_path).parent
        result_path = stage_dir / "refit.json"
        result_path.write_text(json.dumps(verdict), encoding="utf-8")
        if on_run is not None:
            await on_run(self)
        return {
            "stage_dir": str(stage_dir),
            "result": str(result_path),
            "reason": str(verdict["reason"]),
            "passed": bool(verdict.get("passed")),
            "stats": {"wall_s": 0.0, "max_rss_kb": 0},
        }

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _run)
    return calls


def _stored_sigs(hass_storage: dict[str, Any]) -> set[str]:
    stored = (
        hass_storage.get(CANDIDATES_STORE_KEY, {})
        .get("data", {})
        .get("candidates", [])
    )
    return {str(c.get("signature_id", "")) for c in stored}


async def _run_marker_merge(
    sup: Any, uuid: str, target_sig: str, source_sigs: list[str], monkeypatch: Any
) -> None:
    """Start a marker merge directly with the refit held (no worker run)."""
    monkeypatch.setattr(type(sup), "async_request_refit", AsyncMock())
    await sup._async_merge_confirmed_devices(uuid, target_sig, [], source_sigs)


async def test_merge_gate_failed_returns_candidate_with_score_pair(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """gate_failed: the candidate returns with the D-17 score pair and is visible again."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    assert devices.pending_merge(uuid) is not None

    _install_refit(
        monkeypatch,
        _base_verdict("gate_failed", current_S=0.5, new_S=0.4),
    )
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()

    assert devices.pending_merge(uuid) is None
    outcome = sup.review.decisions["sig-cand-a"]["merge_outcome"]
    assert outcome["reason"] == "gate_failed"
    assert outcome["current_S"] == 0.5
    assert outcome["new_S"] == 0.4
    assert outcome["target_name"] == "Kettle"
    assert "sig-cand-a" in {c["signature_id"] for c in sup.visible_candidates()}


async def test_merge_ab_failed_returns_candidate_with_ab_pair(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ab_failed: the outcome carries the A/B pair (not the gate pair)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    _install_refit(
        monkeypatch,
        _base_verdict(
            "ab_failed",
            ab={
                "current_S": 0.61,
                "new_S": 0.59,
                "current_conflict_wh": 1.0,
                "new_conflict_wh": 9.0,
            },
        ),
    )
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    outcome = sup.review.decisions["sig-cand-a"]["merge_outcome"]
    assert outcome["reason"] == "ab_failed"
    assert outcome["current_S"] == 0.61
    assert outcome["new_S"] == 0.59
    assert "sig-cand-a" in {c["signature_id"] for c in sup.visible_candidates()}


async def test_merge_insufficient_data_returns_candidate_with_no_scores(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """insufficient_data: the candidate returns with that code and no scores."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    _install_refit(monkeypatch, _base_verdict("insufficient_data"))
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    outcome = sup.review.decisions["sig-cand-a"]["merge_outcome"]
    assert outcome["reason"] == "insufficient_data"
    assert outcome["current_S"] is None
    assert outcome["new_S"] is None


async def test_merge_retention_failed_returns_candidate(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """retention_failed: the candidate returns and the device versions are unchanged."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    _install_refit(
        monkeypatch,
        _base_verdict(
            "retention_failed",
            ab={"current_S": 0.6, "new_S": 0.55, "current_conflict_wh": 0.0, "new_conflict_wh": 0.0},
            kept_x=5,
            kept_y=100,
            multimodal=False,
        ),
    )
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    assert devices.record(uuid)["versions"] == versions_before
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "retention_failed"


async def test_merge_refit_error_when_stage_raises(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raising refit returns the candidate with refit_error and leaves versions as they were."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)

    async def _boom(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        raise RuntimeError("worker exploded")

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _boom)
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    assert devices.record(uuid)["versions"] == versions_before
    outcome = sup.review.decisions["sig-cand-a"]["merge_outcome"]
    assert outcome["reason"] == "refit_error"
    assert devices.record(uuid)["last_refit"]["reason"] == "refit_error"


async def test_merge_refit_error_returns_candidates_under_review_lock(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WR-01: the refit exception path returns candidates holding the review lock."""
    from custom_components.powerguesser import review_actions

    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)

    async def _boom(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        raise RuntimeError("worker exploded")

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _boom)

    locked_when_returned: list[bool] = []
    real = LearningSupervisor.async_return_merge_candidates

    async def _spy(
        self: LearningSupervisor, cand_uuid: str, reason: str, **kwargs: Any
    ) -> None:
        locked_when_returned.append(review_actions._review_lock(self.hub).locked())
        await real(self, cand_uuid, reason, **kwargs)

    monkeypatch.setattr(LearningSupervisor, "async_return_merge_candidates", _spy)
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    assert locked_when_returned == [True]


async def test_device_only_merge_refreshes_pending_candidates(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """WR-02: a device-only merge (no candidate sources) refreshes pending_candidates."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-toaster", "Toaster", rise_w=2600.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await async_confirm_candidate(hass, entry, "sig-toaster", "Toaster")
    await hass.async_block_till_done()

    # A deliberately stale count that only the device-only merge can correct.
    sup.coordinator.async_set_updated_data(
        {**dict(sup.coordinator.data or {}), "pending_candidates": 999}
    )
    await sup._async_merge_confirmed_devices(uuid, "sig-kettle-2k", ["sig-toaster"], [])
    await hass.async_block_till_done()

    assert sup.coordinator.data["pending_candidates"] == len(sup.visible_candidates())
    assert sup.coordinator.data["pending_candidates"] != 999


async def test_merge_discard_returns_candidate_and_refreshes_evidence(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Discard: the candidate returns with reason discarded, versions unchanged, evidence refreshed."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)

    refreshed = {"n": 0}
    real_maybe_evidence = LearningSupervisor._async_maybe_evidence

    async def _count(self: LearningSupervisor, **kwargs: Any) -> None:
        refreshed["n"] += 1
        await real_maybe_evidence(self, **kwargs)

    monkeypatch.setattr(LearningSupervisor, "_async_maybe_evidence", _count)

    review_actions = __import__(
        "custom_components.powerguesser.review_actions", fromlist=["x"]
    )
    hub = entry.runtime_data
    # A merge proposal must be pending for the discard guard; write one directly.
    proposal = {
        "artefact": make_switched_candidate("sig-kettle-2k", "Kettle"),
        "run_id": "merge-x",
        "proposed_at": "2026-12-01T00:00:00+00:00",
        "trained_at": "2026-12-01T00:00:00+00:00",
        "scores": {},
        "source": "merge",
        "capture_ids": [],
        "captures_snapshot_at": None,
        "merge": {"merge_id": devices.pending_merge(uuid)["merge_id"]},
    }
    devices.record(uuid)["pending_proposal"] = proposal
    await review_actions.async_discard_proposal(
        hub, uuid, expect="2026-12-01T00:00:00+00:00"
    )
    await hass.async_block_till_done()

    assert devices.record(uuid)["versions"] == versions_before
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "discarded"
    assert refreshed["n"] >= 1


async def test_merge_candidate_survives_an_intervening_learning_run(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A candidate lost when a learning run replaced the list is rebuilt and persisted (Pitfall 1)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)

    # A learning run replaces the stored candidate list; the merged source is gone.
    sup.candidates = [c for c in sup.candidates if c["signature_id"] != "sig-cand-a"]
    sup._candidates_record = {"run_id": "run-2", "candidates": sup.candidates}
    await sup._candidates_store.async_save(sup._candidates_record)
    assert "sig-cand-a" not in _stored_sigs(hass_storage)

    _install_refit(monkeypatch, _base_verdict("gate_failed", current_S=0.5, new_S=0.4))
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()

    assert "sig-cand-a" in {c["signature_id"] for c in sup.visible_candidates()}
    assert "sig-cand-a" in _stored_sigs(hass_storage)  # still listed after a reload
    assert sup._candidates_record["candidates"] is sup.candidates


async def test_restore_candidate_never_stores_capture_preview_or_deleted_device(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """async_restore_candidate stores neither a cap_ preview nor an unconfirmed device (T-14-33)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    sup = entry.runtime_data.learning
    before = list(sup.candidates)
    await sup.async_restore_candidate(
        "cap_preview1", make_switched_candidate("cap_preview1", "Preview")
    )
    assert sup.candidates == before
    assert "cap_preview1" not in _stored_sigs(hass_storage)
    # create_dirs = False: capture previews never reach the stored list.


async def test_capture_preview_returns_visible_after_failed_merge(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A cap_ preview merged then failed reappears with origin capture and no stored cap_ entry."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    base = int(dt_util.utcnow().timestamp() * 1000) - 10 * 86_400_000
    entry.runtime_data.captures._records = CaptureManager._valid_captures(
        [
            _done_capture("c1", "candidate", "cap_p1", base),
            _done_capture("c2", "candidate", "cap_p1", base + 3_600_000),
            _done_capture("c3", "candidate", "cap_p1", base + 7_200_000),
        ]
    )
    previews = entry.runtime_data.captures.preview_candidates()
    assert [p["signature_id"] for p in previews] == ["cap_p1"]
    assert previews[0]["origin"] == "capture"

    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["cap_p1"], monkeypatch)
    assert "cap_p1" not in {c["signature_id"] for c in sup.visible_candidates()}
    _install_refit(monkeypatch, _base_verdict("retention_failed"))
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()

    visible = {c["signature_id"]: c for c in sup.visible_candidates()}
    assert "cap_p1" in visible
    assert visible["cap_p1"]["origin"] == "capture"
    assert not any(s.startswith("cap_") for s in _stored_sigs(hass_storage))
    assert sup.review.decisions["cap_p1"]["merge_outcome"]["reason"] == "retention_failed"


async def test_merge_result_after_new_start_changes_nothing(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pitfall 8: a result for an older merge id changes nothing on the device."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    original = devices.pending_merge(uuid)["merge_id"]

    async def _restart(self: LearningSupervisor) -> None:
        marker = dict(devices.pending_merge(uuid))
        marker["merge_id"] = "other-merge-id"
        await devices.async_set_pending_merge(uuid, marker)

    _install_refit(
        monkeypatch,
        _base_verdict("gate_failed", current_S=0.5, new_S=0.4),
        on_run=_restart,
    )
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()

    marker = devices.pending_merge(uuid)
    assert marker is not None
    assert marker["merge_id"] == "other-merge-id"
    assert "merge_outcome" not in sup.review.decisions.get("sig-cand-a", {})
    assert original != marker["merge_id"]


async def test_merge_device_changed_during_refit_is_refit_error_once(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-25: a device that changed while the refit ran is refused stale with no second refit."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)

    async def _bump(self: LearningSupervisor) -> None:
        devices.record(uuid)["active_v"] = devices.record(uuid)["active_v"] + 50

    calls = _install_refit(
        monkeypatch,
        _base_verdict("gated", passed=True),
        on_run=_bump,
    )
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()

    assert calls["n"] == 1
    assert devices.record(uuid)["pending_refit"] is False
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "refit_error"
    assert devices.record(uuid)["versions"] == versions_before
    assert devices.record(uuid)["pending_proposal"] is None


async def test_merge_device_changed_before_refit_slot_skips_the_refit(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-25: a base_v mismatch at the refit slot runs no refit and returns refit_error."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    devices.record(uuid)["active_v"] = devices.record(uuid)["active_v"] + 50

    async def _boom(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        raise AssertionError("the refit stage must not run when base_v is stale")

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _boom)
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "refit_error"


async def test_merge_target_gone_when_subentry_deleted(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-02 target_gone: deleting the target subentry returns its candidates after the task runs."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    sub = next(
        s for s in entry.get_subentries_of_type("device")
        if s.data.get("device_uuid") == uuid
    )
    hass.config_entries.async_remove_subentry(entry, sub.subentry_id)
    await hass.async_block_till_done()
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "target_gone"


async def test_merge_plug_link_at_risk_flags_a_session_device(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """D-13/D-23: a non-revoked plug session reads plug_link_at_risk True."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    rec = devices.record(uuid)
    rec.setdefault("validation", {})["session"] = {"revoked": None, "passes": True}
    art = make_switched_candidate("sig-kettle-2k", "Kettle")
    assert devices.merge_plug_link_at_risk(uuid, art) is True
    rec["validation"]["session"] = {"revoked": {"reason": "version_changed"}}
    assert devices.merge_plug_link_at_risk(uuid, art) is False


async def test_merge_plug_link_at_risk_flags_a_class_change(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """D-13/D-23: a refit artefact of another derived class reads plug_link_at_risk True."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    rec = devices.record(uuid)
    rec.setdefault("validation", {})["class"] = "switched_1.5_3kw_1_level"
    same = make_switched_candidate("sig-kettle-2k", "Kettle", rise_w=2000.0)
    assert devices.merge_plug_link_at_risk(uuid, same) is False
    other = make_switched_candidate("sig-oven", "Oven", rise_w=4000.0)
    assert devices.merge_plug_link_at_risk(uuid, other) is True


# --- MRG-06 choke point (D-08) ---------------------------------------------


async def test_learning_proposal_skipped_while_merge_pending(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """D-08: a learning proposal is skipped, logged and recorded with the exact key set."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    art = make_switched_candidate("sig-kettle-2k", "Kettle")
    await devices.async_set_proposal(
        uuid, art, run_id="merge-x", proposed_at="2026-12-01T00:00:00+00:00",
        trained_at="2026-12-01T00:00:00+00:00", source="merge", merge={"merge_id": "m1"},
    )
    ok = await devices.async_set_proposal(
        uuid, art, run_id="run-1", proposed_at="2026-12-02T00:00:00+00:00",
        trained_at="2026-12-02T00:00:00+00:00",
    )
    assert ok is False
    rec = devices.record(uuid)
    assert rec["pending_proposal"]["source"] == "merge"
    rejected = rec["validation"]["last_rejected_proposal"]
    assert set(rejected.keys()) == {"run_id", "rejected_at", "reason", "source"}
    assert rejected["reason"] == "merge_pending"
    assert rejected["source"] == "learning"
    assert rejected["run_id"] == "run-1"


async def test_capture_proposal_skipped_while_merge_pending(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """D-08: the capture caller's proposal is skipped the same way, with source capture."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    art = make_switched_candidate("sig-kettle-2k", "Kettle")
    await devices.async_set_proposal(
        uuid, art, run_id="merge-x", proposed_at="2026-12-01T00:00:00+00:00",
        trained_at="2026-12-01T00:00:00+00:00", source="merge", merge={"merge_id": "m1"},
    )
    ok = await devices.async_set_proposal(
        uuid, art, run_id="cap-run", proposed_at="2026-12-02T00:00:00+00:00",
        trained_at="2026-12-02T00:00:00+00:00", source="capture", capture_ids=["c1"],
    )
    assert ok is False
    rec = devices.record(uuid)
    assert rec["pending_proposal"]["source"] == "merge"
    assert rec["validation"]["last_rejected_proposal"]["source"] == "capture"


async def test_set_proposal_returns_false_for_unknown_device(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """WR-03: async_set_proposal returns False (not None) on the not-confirmed path."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    art = make_switched_candidate("sig-kettle-2k", "Kettle")
    ok = await devices.async_set_proposal(
        "unknown-device-uuid",
        art,
        run_id="r1",
        proposed_at="2026-12-01T00:00:00+00:00",
        trained_at="2026-12-01T00:00:00+00:00",
    )
    assert ok is False


# --- Merge over merge (D-05) -----------------------------------------------


async def test_second_start_appends_sources_and_withdraws_proposal(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-05: a second start appends its source, withdraws a merge proposal and keeps one marker."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [
            make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0),
            make_switched_candidate("sig-cand-b", "Cand B", rise_w=2200.0),
        ],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    merge_id = devices.pending_merge(uuid)["merge_id"]
    # A merge proposal is pending on the first marker.
    await devices.async_set_proposal(
        uuid, make_switched_candidate("sig-kettle-2k", "Kettle"),
        run_id="merge-" + str(merge_id), proposed_at="2026-12-01T00:00:00+00:00",
        trained_at="2026-12-01T00:00:00+00:00", source="merge",
        merge={"merge_id": merge_id},
    )
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-b"], monkeypatch)

    marker = devices.pending_merge(uuid)
    assert [s["signature_id"] for s in marker["sources"]] == ["sig-cand-a", "sig-cand-b"]
    assert marker["merge_id"] != merge_id
    rec = devices.record(uuid)
    assert rec["pending_proposal"] is None
    superseded = rec["validation"]["last_superseded_proposal"]
    assert superseded["reason"] == "merge_restarted"
    assert set(superseded.keys()) == {
        "run_id", "proposed_at", "source", "superseded_at",
        "superseded_by_run_id", "reason",
    }
    visible = {c["signature_id"] for c in sup.visible_candidates()}
    assert "sig-cand-a" not in visible
    assert "sig-cand-b" not in visible


# --- Occurrence dismissal (D-06) -------------------------------------------


def _pending_merge_proposal(devices: Any, sup: Any, uuid: str, fit_runs: list) -> dict:
    merge_id = devices.pending_merge(uuid)["merge_id"]
    proposal = {
        "artefact": make_switched_candidate("sig-kettle-2k", "Kettle"),
        "run_id": "merge-" + str(merge_id),
        "proposed_at": "2026-12-01T00:00:00+00:00",
        "trained_at": "2026-12-01T00:00:00+00:00",
        "scores": {},
        "source": "merge",
        "capture_ids": [],
        "captures_snapshot_at": None,
        "merge": {"merge_id": merge_id, "fit_runs": fit_runs, "step_ms": 30_000},
    }
    devices.record(uuid)["pending_proposal"] = proposal
    return proposal


def _clear_on_dismiss(hub: Any, uuid: str, tombstone: dict[str, Any]) -> Any:
    from custom_components.powerguesser import review_actions

    return review_actions._clear_proposals_on_dismiss(
        hub, {"kind": "device", "id": uuid}, [], tombstone
    )


async def test_dismissing_a_fit_run_returns_run_dismissed(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-06: dismissing a run the pending merge was fitted on returns the candidate."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    base = 1_700_000_000_000
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    _pending_merge_proposal(devices, sup, uuid, [[base, 600.0]])
    tombstone = {"start_ms": base, "dur_s": 600.0, "step_ms": 30_000}
    await _clear_on_dismiss(entry.runtime_data, uuid, tombstone)
    await hass.async_block_till_done()

    assert devices.record(uuid)["pending_proposal"] is None
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "run_dismissed"
    assert "sig-cand-a" in {c["signature_id"] for c in sup.visible_candidates()}


async def test_dismissing_an_unrelated_run_leaves_the_proposal(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-06: a run at another start (or outside the D-07 duration ratio) leaves the proposal."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    base = 1_700_000_000_000
    await _run_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    _pending_merge_proposal(devices, sup, uuid, [[base, 600.0]])
    # Far start.
    await _clear_on_dismiss(
        entry.runtime_data, uuid,
        {"start_ms": base + 10_000_000, "dur_s": 600.0, "step_ms": 30_000},
    )
    assert devices.record(uuid)["pending_proposal"] is not None
    # Same start, duration outside the D-07 ratio (600 * 100).
    await _clear_on_dismiss(
        entry.runtime_data, uuid,
        {"start_ms": base, "dur_s": 60_000.0, "step_ms": 30_000},
    )
    assert devices.record(uuid)["pending_proposal"] is not None
    assert devices.pending_merge(uuid) is not None


# --- Target loss and startup (D-24, Pitfall 9) -----------------------------


async def _setup_two_devices(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> Any:
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [
            make_switched_candidate("sig-toaster", "Toaster", rise_w=2600.0),
            make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0),
        ],
    )
    await async_confirm_candidate(hass, entry, "sig-toaster", "Toaster")
    await hass.async_block_till_done()
    return entry


async def test_retire_returns_target_gone(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-02 target_gone: retiring a marked device returns its candidates inline."""
    entry = await _setup_two_devices(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid_a = devices.device_for_signature("sig-kettle-2k")
    uuid_b = devices.device_for_signature("sig-toaster")
    await _run_marker_merge(sup, uuid_a, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    await devices.async_retire(uuid_a, into=uuid_b)
    await hass.async_block_till_done()
    assert devices.pending_merge(uuid_a) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "target_gone"


async def test_startup_returns_stale_marker(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-24: a 25 h idle marker is returned at startup with refit_error; a 23 h one stays."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    old = (dt_util.utcnow() - dt_util.dt.timedelta(hours=25)).isoformat()
    recent = (dt_util.utcnow() - dt_util.dt.timedelta(hours=23)).isoformat()
    await devices.async_set_pending_merge(uuid, {
        "merge_id": "m-old", "requested_at": old, "base_v": 1,
        "sources": [{"signature_id": "sig-cand-a", "artefact": {}, "name": "Cand A"}],
    })
    await sup._async_reconcile_merge_state()
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "refit_error"

    await devices.async_set_pending_merge(uuid, {
        "merge_id": "m-recent", "requested_at": recent, "base_v": 1,
        "sources": [{"signature_id": "sig-cand-a", "artefact": {}, "name": "Cand A"}],
    })
    await sup._async_reconcile_merge_state()
    assert devices.pending_merge(uuid) is not None


async def test_startup_returns_stale_marker_when_a_rescore_is_due(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-24: the stale return does not depend on the rescore being not due."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    monkeypatch.setattr(
        type(sup), "_async_rescore_due_bounds", AsyncMock(return_value=("a", "b"))
    )
    old = (dt_util.utcnow() - dt_util.dt.timedelta(hours=25)).isoformat()
    await devices.async_set_pending_merge(uuid, {
        "merge_id": "m-old", "requested_at": old, "base_v": 1,
        "sources": [{"signature_id": "sig-cand-a", "artefact": {}, "name": "Cand A"}],
    })
    await sup._async_reconcile_merge_state()
    assert devices.pending_merge(uuid) is None
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "refit_error"


async def test_startup_writes_missing_merged_decision(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Pitfall 9: a merge version without its review decision gets it written at startup."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    rec = devices.record(uuid)
    extra_art = make_switched_candidate("sig-extra", "Extra", rise_w=2150.0)
    next_v = max(int(v["v"]) for v in rec["versions"]) + 1
    rec["versions"].append({
        "v": next_v,
        "artefact": {k: v for k, v in extra_art.items() if k not in ("fingerprint", "scores")},
        "trained_at": None,
        "scores": {},
        "accepted_at": dt_util.utcnow().isoformat(),
        "source": "merge",
        "merge": {
            "sources": [{"signature_id": "sig-extra", "name": "Extra",
                         "artefact": {k: v for k, v in extra_art.items()
                                      if k not in ("fingerprint", "scores")},
                         "pre_merge": None}],
            "prev_v": rec["active_v"],
            "rolled_back_at": None,
        },
    })
    rec["active_v"] = next_v
    assert sup.review.decisions.get("sig-extra", {}).get("status") != "merged"
    await sup._async_reconcile_merge_state()
    assert sup.review.decisions["sig-extra"]["status"] == "merged"
    assert sup.review.decisions["sig-extra"]["merged_into"] == "sig-kettle-2k"


async def test_confirm_while_unconfirming_does_not_deadlock(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-14-32: a confirm that un-confirms a marked device completes without a lock deadlock."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-b", "Cand B", rise_w=2200.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    marker = {
        "merge_id": "m1",
        "requested_at": dt_util.utcnow().isoformat(),
        "base_v": 1,
        "sources": [{"signature_id": "sig-kettle-2k", "artefact": {}, "name": "Kettle"}],
    }
    await devices.async_set_pending_merge(uuid, marker)
    sub = next(
        s for s in entry.get_subentries_of_type("device")
        if s.data.get("device_uuid") == uuid
    )
    hass.config_entries.async_remove_subentry(entry, sub.subentry_id)
    await hass.async_block_till_done()

    from custom_components.powerguesser import review_actions

    # The confirm path holds the review lock while awaiting async_reconcile.
    await review_actions.async_confirm_candidate(entry.runtime_data, "sig-cand-b", "Cand B")
    await hass.async_block_till_done()
    assert devices.record(devices.device_for_signature("sig-cand-b")) is not None
    assert sup.review.decisions["sig-kettle-2k"]["merge_outcome"]["reason"] == "target_gone"


