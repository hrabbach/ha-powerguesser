"""HA-level proof of identity across an interval change (plan 26-16, DET-13, D-31).

Success criterion 6: a confirmed device learned on an assumed 30 s grid goes
``grid_mismatch`` when the effective interval is measured at 10 s. The next
learning run on the 10 s grid offers the confirmed device an update instead of
a new candidate (the regrid pass in ``match_identities``), and once the admin
Accepts the update through the existing backend the device detects on 10 s
again with its name, entity ids and both energy totals unchanged (D-41: the
energy missed while it read ``grid_mismatch`` is not back-filled).

D-36: this file's end-to-end test is marked ``interval_gate_enabled`` so the
real ``_learning_interval_assumed`` refuses a run while the 10 s interval is
still assumed; every other test keeps the autouse bypass.
"""

from __future__ import annotations

import copy
import json
import math
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.powerguesser import review_actions
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    mock_llm,
)
from tests.fixtures.learning.synth import SynthSpec
from tests.ha.test_device_proposals import (
    _accept,
    _device_ids,
    _kettle_responder,
    _publish_interval,
    _run_learning,
    _set_std_powers,
)
from tests.ha.test_merge_outcomes import _base_verdict
from tests.ha.test_merge_undo import _setup_confirmed_kettle, _start_marker_merge

# Synthetic values only (RPL-04, D-20): a 10 s meter and a short kettle load of
# 50 s, held for 22 days so a 30 s learning grid still sees at least 3 runs.
# 50 s (not 40 s) keeps the 30 s plateau p50 at full power: a 40 s run reads
# one full and one partial 10 s average on the 30 s grid, so its plateau p50
# sits between the two grids' boxes; 50 s leaves half the surviving runs at
# full power and moves the p50 onto the 10 s level (research A15, adjusted).
SHORT_KETTLE = SynthSpec(days=22, kettle_s=50, interval_s=(10.0, 10.0))


def _aligned_move(freezer: Any, grid_s: int) -> None:
    """Move the freezer to the next epoch multiple of the detector grid."""
    now = dt_util.utcnow().timestamp()
    aligned = math.ceil(now / grid_s) * grid_s
    freezer.move_to(dt_util.utc_from_timestamp(aligned))


async def _tick(hass: HomeAssistant, freezer: Any, seconds: int) -> None:
    """Advance the freezer and fire the time-changed event."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def _setup_short_kettle_env(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> ConfigEntry:
    """Entry with a 22-day synthetic 10 s buffer holding the short kettle."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SHORT_KETTLE)
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _confirm_on_30s_then_offer_on_10s(
    hass: HomeAssistant, entry: ConfigEntry
) -> tuple[str, str, dict[str, Any], str]:
    """Confirm a kettle learned on the 30 s grid, switch to a measured 10 s
    grid and run learning once: return (sig, uuid, ids, v1 blob) with the
    regrid proposal pending. Uses the autouse interval-gate bypass."""
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    _publish_interval(entry, 30.0, assumed=True)
    await hass.async_block_till_done()
    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    ids = _device_ids(hass, entry, dev_uuid)
    v1_blob = json.dumps(devices.record(dev_uuid)["versions"][0], sort_keys=True)

    _publish_interval(entry, 10.0, assumed=False)
    await hass.async_block_till_done()
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is not None
    assert int(rec["pending_proposal"]["artefact"]["extraction"]["grid_s"]) == 10
    return sig_kettle, dev_uuid, ids, v1_blob


@pytest.mark.interval_gate_enabled
async def test_relearn_across_an_interval_change_updates_the_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
    freezer: Any,
) -> None:
    """DET-13 / success criterion 6 (D-31, D-38, D-41, D-22, D-36).

    Step 1 simulates an install from before 0.8.2b2, which learned on an
    assumed interval: the published 30 s snapshot is assumed, so the real
    learning gate would refuse the run; ``_learning_interval_assumed`` is
    patched to False for that one run only (``raising=True`` inside a
    ``monkeypatch.context()``) and the published snapshot is asserted to read
    assumed. Steps 2 to 5 then use the real gate: refused while the 10 s
    interval is assumed, offered once measured, and back on 10 s on Accept.

    Marked ``interval_gate_enabled``, so the autouse bypass is off for this
    test only (D-36).
    """
    entry = await _setup_short_kettle_env(
        hass, energy_manager, std_prefs, monkeypatch
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    # --- Step 1: the device as an install from before 0.8.2b2 learned it:
    # a 30 s assumed interval, with the gate bypassed for this run only.
    _publish_interval(entry, 30.0, assumed=True)
    await hass.async_block_till_done()
    snapshot = entry.runtime_data.profile_coordinator.data
    assert snapshot is not None
    assert snapshot.assumed is True
    assert int(round(snapshot.effective_s)) == 30
    with monkeypatch.context() as ctx:
        ctx.setattr(
            "custom_components.powerguesser.learning.LearningSupervisor._learning_interval_assumed",
            lambda self: False,
            raising=True,
        )
        await _run_learning(sup)

    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    ids = _device_ids(hass, entry, dev_uuid)
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 1
    v1_artefact = copy.deepcopy(rec["versions"][0]["artefact"])
    v1_blob = json.dumps(rec["versions"][0], sort_keys=True)
    assert rec["name"] == "Kettle"

    # The stored artefact was really learned on the 30 s grid: its duration
    # box is quantised to 30 s steps and sits above the true 40 s run.
    assert int(v1_artefact["extraction"]["grid_s"]) == 30
    old_state = v1_artefact["states"][0]
    assert old_state["dur_s"]["p50"] % 30 == 0
    assert old_state["dur_s"]["p50"] > 50.0

    # --- Step 2: 10 s assumed -> the real gate refuses the run, nothing changes.
    _publish_interval(entry, 10.0, assumed=True)
    await hass.async_block_till_done()
    assert sup._learning_interval_assumed() is True
    with pytest.raises(ServiceValidationError) as exc:
        await sup.async_request_run("service")
    assert exc.value.translation_key == "interval_assumed"
    assert sup.run_task is None
    assert json.dumps(devices.record(dev_uuid)["versions"][0], sort_keys=True) == v1_blob
    assert devices.record(dev_uuid)["pending_proposal"] is None

    # --- Step 3: 10 s measured -> the device reads grid_mismatch.
    _publish_interval(entry, 10.0, assumed=False)
    await hass.async_block_till_done()
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"
    assert hass.states.get(ids["power_eid"]).state == "unavailable"
    energy_total_before = devices.energy_wh(dev_uuid)
    detector_energy_before = devices._detector.state()["energy_wh"][dev_uuid]
    assert energy_total_before == 0.0
    assert detector_energy_before == 0.0

    # --- Step 4: the next learning run offers an update, not a new candidate.
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    proposal = rec["pending_proposal"]
    assert proposal is not None, "the regrid pass must offer the confirmed device"
    art = proposal["artefact"]
    assert int(art["extraction"]["grid_s"]) == 10

    # The matched library candidate carries identity.regrid/status matched and
    # the inherited signature id; the stored proposal artefact is the same
    # artefact with the candidate decorations stripped (D-13), as every
    # proposal is stored.
    matched_cands = [
        c for c in sup.candidates if (c.get("identity") or {}).get("regrid") is True
    ]
    assert len(matched_cands) == 1
    matched = matched_cands[0]
    assert matched["signature_id"] == sig_kettle
    assert matched["identity"]["status"] == "matched"
    assert matched["identity"]["matched"] == sig_kettle
    assert int(matched["extraction"]["grid_s"]) == 10
    assert "identity" not in art
    assert art["states"] == matched["states"]

    # D-22 visibility: no phase channels -> phase_share None and no
    # phase_check_dropped key (only range_refit records that, Phase 27 owns it).
    assert all(state["phase_share"] is None for state in art["states"])
    assert "phase_check_dropped" not in (art.get("provenance") or {})

    # No new candidate for the kettle, still exactly one confirmed device.
    assert sup.visible_candidates() == []
    assert len(devices.confirmed_entries()) == 1

    # Nothing about the device changed before Accept: still grid_mismatch,
    # version 1 only and byte-identical.
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"
    assert rec["active_v"] == 1
    assert [v["v"] for v in rec["versions"]] == [1]
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob

    # --- Step 5: Accept through the existing backend brings it back on 10 s.
    new_v = await _accept(hass, entry, dev_uuid)
    assert new_v == 2
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 2
    assert [v["v"] for v in rec["versions"]] == [1, 2]
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob
    assert devices.unavailable_reason(dev_uuid) is None
    assert hass.states.get(ids["power_eid"]).state != "unavailable"
    assert rec["name"] == "Kettle"
    assert _device_ids(hass, entry, dev_uuid) == ids
    # D-41: no back-fill of the energy missed while grid_mismatch.
    assert devices.energy_wh(dev_uuid) == pytest.approx(energy_total_before, abs=1e-9)
    assert devices._detector.state()["energy_wh"][dev_uuid] == pytest.approx(
        detector_energy_before, abs=1e-9
    )

    # A later 10 s kettle run is detected on the new grid.
    _aligned_move(freezer, 10)
    _publish_interval(entry, 10.0, assumed=False)
    await hass.async_block_till_done()
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    async_set_power(hass, "sensor.grid_power", 500)
    await hass.async_block_till_done()
    for _ in range(3):
        await _tick(hass, freezer, 10)
    async_set_power(hass, "sensor.grid_power", 2500)
    await hass.async_block_till_done()
    for _ in range(6):
        await _tick(hass, freezer, 10)
    assert hass.states.get(ids["power_eid"]).state == "2000.0"


@pytest.mark.interval_gate_enabled
async def test_refit_job_records_whether_the_grid_was_measured(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """DET-13 (D-31) safety: the merge refit job carries grid_measured from the snapshot.

    With an assumed snapshot the refit job says False; with a measured snapshot
    it says True. The extract job and its prepare cache key stay unchanged (no
    grid_measured key), so an assumed grid can never be stamped by the worker.

    Marked interval_gate_enabled so the real ``_learning_interval_assumed`` runs.
    """
    from custom_components.powerguesser.learning import LearningSupervisor

    entry = await _setup_confirmed_kettle(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None

    job_extract, cache_key = await hass.async_add_executor_job(
        lambda: sup._build_extract_job_data(tmp_path)[:2]
    )
    assert "grid_measured" not in job_extract
    assert "grid_measured" not in cache_key

    captured: dict[str, Any] = {}

    async def _fake_stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        assert stage == "refit"
        captured["job"] = json.loads(Path(job_path).read_text(encoding="utf-8"))
        stage_dir = Path(job_path).parent
        result_path = stage_dir / "refit.json"
        result_path.write_text(
            json.dumps(_base_verdict("gate_failed", current_S=0.5, new_S=0.4)),
            encoding="utf-8",
        )
        return {
            "stage_dir": str(stage_dir),
            "result": str(result_path),
            "reason": "gate_failed",
            "passed": False,
        }

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake_stage)

    # Assumed snapshot: the written job says the grid was not measured.
    _publish_interval(entry, 30.0, assumed=True)
    await hass.async_block_till_done()
    await _start_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    await sup._async_run_refit(uuid)
    assert captured["job"]["grid_measured"] is False

    # Measured snapshot: the written job says the grid was measured.
    _publish_interval(entry, 30.0, assumed=False)
    await hass.async_block_till_done()
    await _start_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    await sup._async_run_refit(uuid)
    assert captured["job"]["grid_measured"] is True


@pytest.mark.interval_gate_enabled
async def test_capture_and_range_refit_jobs_record_whether_the_grid_was_measured(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """DET-13 (D-31): the capture_refit and range_refit jobs carry grid_measured.

    Measured snapshot -> True; assumed snapshot -> False; absent counts as false
    in the worker. Marked interval_gate_enabled so the real predicate runs.
    """
    from custom_components.powerguesser.learning import LearningSupervisor

    entry = await _setup_confirmed_kettle(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    dev_uuid = devices.device_for_signature("sig-kettle-2k")
    assert dev_uuid is not None
    current = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    captured: dict[str, dict[str, Any]] = {}

    async def _fake_stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        captured[stage] = json.loads(Path(job_path).read_text(encoding="utf-8"))
        stage_dir = Path(job_path).parent
        result_path = stage_dir / f"{stage}.json"
        result_path.write_text(json.dumps({"devices": []}), encoding="utf-8")
        return {
            "stage_dir": str(stage_dir),
            "result": str(result_path),
            "n_devices": 0,
        }

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake_stage)
    monkeypatch.setattr(
        sup,
        "_capture_refit_devices",
        lambda: (
            [
                {
                    "device_uuid": "dev-1",
                    "signature_id": "sig-kettle-2k",
                    "current": current,
                    "captures": [],
                }
            ],
            "2026-12-01T00:00:00+00:00",
        ),
    )
    monkeypatch.setattr(
        sup,
        "_range_refit_devices",
        lambda: [
            {
                "device_uuid": "dev-1",
                "signature_id": "sig-kettle-2k",
                "current": current,
            }
        ],
    )

    for label, assumed in (("assumed", True), ("measured", False)):
        _publish_interval(entry, 30.0, assumed=assumed)
        await hass.async_block_till_done()
        cap_dir = tmp_path / f"cap-{label}"
        cap_dir.mkdir()
        await sup._async_capture_proposals(
            cap_dir, "run-1", "2026-12-01T00:00:00+00:00", False
        )
        range_dir = tmp_path / f"range-{label}"
        range_dir.mkdir()
        await sup._async_range_refit_proposals(
            range_dir, "run-1", "2026-12-01T00:00:00+00:00", False
        )
        assert captured["capture_refit"]["grid_measured"] is (not assumed)
        assert captured["range_refit"]["grid_measured"] is (not assumed)


async def test_discard_of_the_regrid_proposal_is_reoffered_next_run(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-28: Discard of the regrid proposal leaves the device on grid_mismatch
    with every version, name, entity ids and both energy totals unchanged, and
    the next learning run offers it again."""
    entry = await _setup_short_kettle_env(
        hass, energy_manager, std_prefs, monkeypatch
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    sig_kettle, dev_uuid, ids, v1_blob = await _confirm_on_30s_then_offer_on_10s(
        hass, entry
    )
    rec = devices.record(dev_uuid)
    proposed_at = rec["pending_proposal"]["proposed_at"]
    energy_before = devices.energy_wh(dev_uuid)
    detector_energy_before = devices._detector.state()["energy_wh"][dev_uuid]

    await review_actions.async_discard_proposal(
        entry.runtime_data, dev_uuid, expect=proposed_at
    )
    await hass.async_block_till_done()

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert rec["active_v"] == 1
    assert [v["v"] for v in rec["versions"]] == [1]
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"
    assert hass.states.get(ids["power_eid"]).state == "unavailable"
    assert rec["name"] == "Kettle"
    assert _device_ids(hass, entry, dev_uuid) == ids
    assert devices.energy_wh(dev_uuid) == pytest.approx(energy_before, abs=1e-9)
    assert devices._detector.state()["energy_wh"][dev_uuid] == pytest.approx(
        detector_energy_before, abs=1e-9
    )
    assert rec["validation"]["last_discarded_proposal"]["reason"] == "user"

    # The next learning run offers the regrid update again (D-28).
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    again = rec["pending_proposal"]
    assert again is not None
    assert int(again["artefact"]["extraction"]["grid_s"]) == 10
    matched = [
        c for c in sup.candidates if (c.get("identity") or {}).get("regrid") is True
    ]
    assert len(matched) == 1
    assert matched[0]["signature_id"] == sig_kettle
    assert sup.visible_candidates() == []
    assert len(devices.confirmed_entries()) == 1
    assert rec["active_v"] == 1


async def test_two_learning_runs_leave_one_device_and_one_regrid_proposal(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Edge DET-13 idempotency: two learning runs in a row leave exactly one
    confirmed device and one pending proposal for it; the newer regrid
    proposal replaces the older one through the existing supersession, never
    a second candidate."""
    entry = await _setup_short_kettle_env(
        hass, energy_manager, std_prefs, monkeypatch
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    _sig_kettle, dev_uuid, _ids, v1_blob = await _confirm_on_30s_then_offer_on_10s(
        hass, entry
    )
    first = devices.record(dev_uuid)["pending_proposal"]
    first_run = first["run_id"]

    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    second = rec["pending_proposal"]
    assert second is not None
    assert int(second["artefact"]["extraction"]["grid_s"]) == 10
    assert second["run_id"] != first_run
    assert rec["validation"]["last_superseded_proposal"]["run_id"] == first_run
    assert rec["validation"]["last_superseded_proposal"]["superseded_by_run_id"] == second["run_id"]
    assert len(devices.confirmed_entries()) == 1
    assert sup.visible_candidates() == []
    assert rec["active_v"] == 1
    assert [v["v"] for v in rec["versions"]] == [1]
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"
