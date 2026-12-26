"""HA-level proof of the corrected-range update proposal (plan 26-14, DET-07).

A legacy phase-gated device (a state with ``phase_share`` and no
``share_basis``, as learned before 0.9.0) is offered its corrected ranges by
the ``range_refit`` stage inside the existing learning run (D-23). The result
reaches the device only as a pending proposal through
``devices.async_set_proposal(source="phase_range")``; nothing about the device
changes until the admin Accepts (D-14). A device with any pending proposal is
skipped, and a proposal stored while the stage ran is never superseded.
"""

from __future__ import annotations

import copy
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import (
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
)
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.engine.learning import worker as engine_worker
from custom_components.powerguesser.engine.learning.artefact import SignatureArtefact
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    mock_llm,
    seed_candidates,
)
from tests.fixtures.learning.fake_llm import chat_completion
from tests.fixtures.learning.synth import SynthSpec

GRID_S = 30
LEGACY_PHASE_SHARE = {"l1": [0.9, 1.0], "l2": [0.0, 0.05], "l3": [0.0, 0.05]}


def _pin_grid(entry: Any, grid_s: int = GRID_S) -> None:
    enabled, disabled = gate(float(grid_s), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(grid_s),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


def _publish_interval(entry: Any, assumed: bool, effective_s: float = float(GRID_S)) -> None:
    """Publish an effective interval (assumed or measured) on the grid."""
    enabled, disabled = gate(float(effective_s), assumed)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(effective_s),
            assumed=assumed,
            enabled=tuple(enabled),
            disabled=disabled,
        )
    )


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


def _empty_responder() -> Any:
    """An LLM response that proposes no device (the confirmed device stays alone)."""

    def _responder(data: Any) -> dict[str, Any]:
        prop = {
            "analysis": "No new devices in this synthetic digest.",
            "schema_version": 1,
            "devices": [],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    return _responder


async def _setup_phase_entry(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    *,
    days: int = 8,
) -> tuple[Any, str]:
    """Entry with a phase-bearing synth buffer and a legacy phase-gated kettle."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    cand = make_switched_candidate("sig01", "Kettle", rise_w=2000.0)
    cand["states"][0]["phase_share"] = copy.deepcopy(LEGACY_PHASE_SHARE)
    seed_candidates(hass_storage, [cand])
    entry = await async_setup_via_flow(hass)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_PHASE_L1: "sensor.l1_power",
            CONF_PHASE_L2: "sensor.l2_power",
            CONF_PHASE_L3: "sensor.l3_power",
        },
    )
    await hass.async_block_till_done()
    _pin_grid(entry)
    await hass.async_block_till_done()
    await async_fill_synth_buffer(
        hass,
        entry,
        SynthSpec(
            days=days,
            interval_s=(30.0, 30.0),
            phases=True,
            kettle_per_day=(3, 3),
        ),
    )
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    await async_confirm_candidate(hass, entry, "sig01", "Kettle")
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig01")
    assert dev_uuid is not None
    return entry, dev_uuid


async def _run_learning(sup: Any) -> None:
    await sup.async_request_run("service")
    assert sup.run_task is not None
    await sup.run_task


def _phase_range_artefact(current: dict[str, Any]) -> dict[str, Any]:
    art = copy.deepcopy(current)
    art["provenance"] = {"source": "phase_range", "phase_check_dropped": []}
    for state in art.get("states") or []:
        state["share_basis"] = "whole"
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": 0.5,
        "active_S": 0.5,
        "basis": "learning_split_val",
    }
    return art


def _gated_entry(dev_uuid: str, current: dict[str, Any]) -> dict[str, Any]:
    return {
        "device_uuid": dev_uuid,
        "signature_id": "sig01",
        "reason": "gated",
        "passed": True,
        "proposed_S": 0.5,
        "active_S": 0.5,
        "basis": "learning_split_val",
        "artefact": _phase_range_artefact(current),
        "n_union": 5,
        "states_refitted": 1,
        "phase_check_dropped": [],
    }


def _range_refit_stub(devices_result: list[dict[str, Any]], calls: list[int]) -> Any:
    """A range_refit stage stub that writes `devices_result` and counts calls."""

    def _stub(job: dict[str, Any]) -> dict[str, Any]:
        calls.append(1)
        stage_dir = Path(job["stage_dir"])
        path = stage_dir / "range_refit.json"
        path.write_text(json.dumps({"devices": devices_result}), encoding="utf-8")
        return {
            "stage_dir": str(stage_dir),
            "result": str(path),
            "n_devices": len(devices_result),
        }

    return _stub


async def test_learning_run_offers_phase_range_proposal(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
) -> None:
    """After a learning run the device holds a pending phase_range proposal
    trained at the run's created time; its active version is untouched."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1_blob = json.dumps(devices.record(dev_uuid)["versions"][0], sort_keys=True)
    mock_llm(aioclient_mock, "http://llm.test/v1", _empty_responder())
    sup = entry.runtime_data.learning

    await _run_learning(sup)

    created = str(sup._candidates_record["created"])
    rec = devices.record(dev_uuid)
    proposal = rec["pending_proposal"]
    assert proposal is not None, rec
    assert proposal["source"] == "phase_range"
    assert proposal["trained_at"] == created
    # Nothing about the device changed before Accept.
    assert rec["active_v"] == 1
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob
    art = SignatureArtefact.from_dict(proposal["artefact"])
    assert all(state.share_basis == "whole" for state in art.states)
    assert art.provenance["source"] == "phase_range"


async def test_pending_proposal_is_skipped_and_second_run_keeps_one(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A device with a pending proposal is skipped; a second run leaves exactly
    one proposal and writes no supersession record."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker,
        "range_refit",
        _range_refit_stub([_gated_entry(dev_uuid, v1)], calls),
    )
    sup = entry.runtime_data.learning

    await sup._async_range_refit_proposals(
        tmp_path, "run-1", "2026-12-01T00:00:00+00:00", False
    )
    assert calls == [1]
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"]["source"] == "phase_range"
    assert rec["pending_proposal"]["trained_at"] == "2026-12-01T00:00:00+00:00"
    proposal_before = json.dumps(rec["pending_proposal"], sort_keys=True)
    validation_before = json.dumps(rec.get("validation"), sort_keys=True)

    await sup._async_range_refit_proposals(
        tmp_path, "run-2", "2026-12-01T01:00:00+00:00", False
    )

    assert calls == [1]
    rec = devices.record(dev_uuid)
    assert json.dumps(rec["pending_proposal"], sort_keys=True) == proposal_before
    assert json.dumps(rec.get("validation"), sort_keys=True) == validation_before
    assert "last_superseded_proposal" not in rec.get("validation", {})


async def test_earlier_pending_learning_proposal_is_skipped(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A pending learning proposal makes the device ineligible: no job, no stage."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    await devices.async_set_proposal(
        dev_uuid,
        copy.deepcopy(v1),
        run_id="run-llm",
        proposed_at="2026-11-30T00:00:00+00:00",
        trained_at="2026-11-30T00:00:00+00:00",
    )
    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker,
        "range_refit",
        _range_refit_stub([_gated_entry(dev_uuid, v1)], calls),
    )
    sup = entry.runtime_data.learning

    await sup._async_range_refit_proposals(
        tmp_path, "run-late", "2026-12-01T00:00:00+00:00", False
    )

    assert calls == []
    assert not (tmp_path / "range_refit_job.json").exists()
    assert devices.record(dev_uuid)["pending_proposal"]["run_id"] == "run-llm"


async def test_same_run_proposal_blocks_the_phase_range_offer(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A learning proposal stored earlier in the same run (_route_device_matches)
    blocks the offer: the device list is built after routing, so no job is written."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    await devices.async_set_proposal(
        dev_uuid,
        copy.deepcopy(v1),
        run_id="run-same",
        proposed_at="2026-12-01T00:00:00+00:00",
        trained_at="2026-12-01T00:00:00+00:00",
    )
    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker,
        "range_refit",
        _range_refit_stub([_gated_entry(dev_uuid, v1)], calls),
    )
    sup = entry.runtime_data.learning

    await sup._async_range_refit_proposals(
        tmp_path, "run-same", "2026-12-01T00:00:00+00:00", False
    )

    assert calls == []
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"]["run_id"] == "run-same"
    assert "last_superseded_proposal" not in rec.get("validation", {})


async def test_same_run_proposal_stored_while_stage_runs_is_not_superseded(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A proposal stored after the device list was built but before
    async_set_proposal is not superseded: the device record is re-read and the
    device is skipped."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    sup = entry.runtime_data.learning

    async def _fake_run_stage(stage: str, job_path: Any) -> dict[str, Any]:
        assert stage == "range_refit"
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        stage_dir = Path(job["stage_dir"])
        result_path = stage_dir / "range_refit.json"
        result_path.write_text(
            json.dumps({"devices": [_gated_entry(dev_uuid, v1)]}),
            encoding="utf-8",
        )
        # Another proposal lands for the device while the stage runs.
        await devices.async_set_proposal(
            dev_uuid,
            copy.deepcopy(v1),
            run_id="run-other",
            proposed_at="2026-12-01T00:00:00+00:00",
            trained_at="2026-12-01T00:00:00+00:00",
            source="capture",
            capture_ids=["cap0"],
            captures_snapshot_at=None,
        )
        return {
            "stage_dir": str(stage_dir),
            "result": str(result_path),
            "n_devices": 1,
        }

    monkeypatch.setattr(sup, "_async_run_stage", _fake_run_stage)

    await sup._async_range_refit_proposals(
        tmp_path, "run-1", "2026-12-01T00:00:00+00:00", False
    )

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"]["run_id"] == "run-other"
    assert rec["pending_proposal"]["source"] == "capture"
    assert "last_superseded_proposal" not in rec.get("validation", {})


async def test_stage_failure_does_not_fail_run(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: Any,
) -> None:
    """A raising range_refit stage logs a warning and never fails the learning run."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )

    def _boom(job: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("range_refit blew up")

    monkeypatch.setattr(engine_worker, "range_refit", _boom)
    mock_llm(aioclient_mock, "http://llm.test/v1", _empty_responder())
    sup = entry.runtime_data.learning

    with caplog.at_level(logging.WARNING):
        await _run_learning(sup)

    assert sup.coordinator.data["status"] == "idle"
    assert sup.coordinator.data["last_error"] is None
    assert "range_refit stage failed" in caplog.text
    assert entry.runtime_data.devices.record(dev_uuid)["pending_proposal"] is None


async def test_trained_at_is_created_and_dismissal_direction(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """trained_at is the run's created time: a run dismissal whose tombstone
    starts before trained_at discards the proposal, one starting after it
    leaves the proposal pending, and the next run offers it again (D-28)."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker,
        "range_refit",
        _range_refit_stub([_gated_entry(dev_uuid, v1)], calls),
    )
    sup = entry.runtime_data.learning
    created = "2026-12-01T12:00:00+00:00"
    trained_ms = int(datetime.fromisoformat(created).timestamp() * 1000)

    await sup._async_range_refit_proposals(tmp_path, "run-1", created, False)
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"]["trained_at"] == created

    owner = {"kind": "device", "id": dev_uuid}
    # A tombstone starting after trained_at leaves the proposal pending.
    await review_actions._clear_proposals_on_dismiss(
        entry.runtime_data,
        owner,
        [],
        {"id": "after", "start_ms": trained_ms + 60_000, "dur_s": 60.0, "step_ms": 30000},
    )
    assert devices.record(dev_uuid)["pending_proposal"] is not None

    # A tombstone starting before trained_at discards it as input_dismissed.
    await review_actions._clear_proposals_on_dismiss(
        entry.runtime_data,
        owner,
        [],
        {"id": "before", "start_ms": trained_ms - 60_000, "dur_s": 60.0, "step_ms": 30000},
    )
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert rec["validation"]["last_discarded_proposal"]["source"] == "phase_range"
    assert rec["validation"]["last_discarded_proposal"]["reason"] == "input_dismissed"

    # After the Discard the next run offers the proposal again (D-28).
    await sup._async_range_refit_proposals(
        tmp_path, "run-2", "2026-12-02T12:00:00+00:00", False
    )
    assert calls == [1, 1]
    assert devices.record(dev_uuid)["pending_proposal"]["source"] == "phase_range"


@pytest.mark.interval_gate_enabled
async def test_interval_assumed_refuses_run_and_measured_offers_phase_range(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
) -> None:
    """D-36/D-37: the range_refit stage runs only inside a learning run, so the
    assumed-interval refusal covers it. With an assumed effective interval
    published the run is refused with interval_assumed and the legacy
    phase-gated device gets no phase_range proposal and is unchanged; after a
    measured interval on the same grid is published, the next run offers it.

    Marked interval_gate_enabled, so the real ``_learning_interval_assumed``
    runs (the autouse bypass is off for this test only).
    """
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    v1_blob = json.dumps(devices.record(dev_uuid)["versions"][0], sort_keys=True)
    mock_llm(aioclient_mock, "http://llm.test/v1", _empty_responder())

    _publish_interval(entry, assumed=True)
    await hass.async_block_till_done()
    assert sup._learning_interval_assumed() is True

    with pytest.raises(ServiceValidationError) as exc:
        await sup.async_request_run("service")
    assert exc.value.translation_key == "interval_assumed"
    assert sup.run_task is None
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob

    # A measured interval on the same grid lets the next run offer the update.
    _publish_interval(entry, assumed=False)
    await hass.async_block_till_done()
    assert sup._learning_interval_assumed() is False

    await _run_learning(sup)

    rec = devices.record(dev_uuid)
    proposal = rec["pending_proposal"]
    assert proposal is not None
    assert proposal["source"] == "phase_range"


async def test_pending_regrid_proposal_blocks_the_phase_range_offer(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """DET-13 / one update per device: a regrid proposal stored by
    ``_route_device_matches`` earlier in the same run is pending when the
    range_refit stage builds its device list, so the device gets no second
    (phase_range) proposal in that run and the regrid proposal is never
    superseded."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    current = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])

    # The regrid match on the run's 10 s grid, routed first (the order
    # _async_commit_candidates uses: _route_device_matches, capture, range_refit).
    regrid = copy.deepcopy(current)
    regrid["extraction"]["grid_s"] = 10
    regrid["identity"] = {
        "status": "matched",
        "matched": "sig01",
        "merged_into": None,
        "twin_of": None,
        "regrid": True,
    }
    regrid["proposal_gate"] = {
        "passed": True,
        "proposed_S": 0.5,
        "active_S": 0.4,
        "basis": "learning_split_val",
    }
    created = "2026-12-01T12:00:00+00:00"
    await sup._route_device_matches([regrid], "run-regrid", created)
    rec = devices.record(dev_uuid)
    pending = rec["pending_proposal"]
    assert pending is not None
    assert pending["run_id"] == "run-regrid"
    assert int(pending["artefact"]["extraction"]["grid_s"]) == 10

    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker,
        "range_refit",
        _range_refit_stub([_gated_entry(dev_uuid, current)], calls),
    )
    assert sup._range_refit_devices() == []
    await sup._async_range_refit_proposals(tmp_path, "run-regrid", created, False)

    rec = devices.record(dev_uuid)
    assert calls == []
    assert not (tmp_path / "range_refit_job.json").exists()
    assert rec["pending_proposal"]["run_id"] == "run-regrid"
    assert rec["pending_proposal"]["artefact"] == pending["artefact"]
    assert "last_superseded_proposal" not in rec.get("validation", {})


_BAD_DEVICE = "bad-device"


def _warnings_naming(caplog: Any, text: str) -> list[logging.LogRecord]:
    """The integration's warning records whose message holds ``text``."""
    return [
        record
        for record in caplog.records
        if record.levelno == logging.WARNING
        and record.name.startswith("custom_components.powerguesser")
        and text in record.getMessage()
    ]


@pytest.mark.parametrize(
    ("broken", "named"),
    [
        (
            {
                "device_uuid": _BAD_DEVICE,
                "reason": "gated",
                "passed": True,
                "artefact": {"schema_version": 1},
            },
            _BAD_DEVICE,
        ),
        ("not-a-mapping", "?"),
    ],
    ids=["rejected_artefact", "entry_not_a_mapping"],
)
async def test_malformed_range_entry_does_not_drop_later_devices(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: Any,
    tmp_path: Path,
    broken: Any,
    named: str,
) -> None:
    """One broken result entry is skipped with a warning; the entry after it
    still becomes its device's proposal (WR-01)."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker,
        "range_refit",
        _range_refit_stub([broken, _gated_entry(dev_uuid, v1)], calls),
    )
    sup = entry.runtime_data.learning

    with caplog.at_level(logging.WARNING):
        await sup._async_range_refit_proposals(
            tmp_path, "run-1", "2026-12-01T00:00:00+00:00", False
        )

    assert calls == [1]
    proposal = devices.record(dev_uuid)["pending_proposal"]
    assert proposal is not None
    assert proposal["source"] == "phase_range"
    assert len(_warnings_naming(caplog, f"device {named} skipped")) == 1
    assert "range_refit stage failed" not in caplog.text


async def test_error_entry_stores_nothing_and_names_the_device(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: Any,
    tmp_path: Path,
) -> None:
    """An entry with reason "error" stores no proposal and no rejection record,
    and the warning names the device and the error (WR-01)."""
    entry, dev_uuid = await _setup_phase_entry(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    validation_before = json.dumps(
        devices.record(dev_uuid).get("validation"), sort_keys=True
    )
    failed = {
        "device_uuid": dev_uuid,
        "signature_id": "sig01",
        "reason": "error",
        "error": "KeyError",
        "passed": False,
        "proposed_S": None,
        "active_S": None,
        "basis": None,
        "artefact": None,
        "n_union": 0,
        "states_refitted": 0,
        "phase_check_dropped": [],
    }
    calls: list[int] = []
    monkeypatch.setattr(
        engine_worker, "range_refit", _range_refit_stub([failed], calls)
    )
    sup = entry.runtime_data.learning

    with caplog.at_level(logging.WARNING):
        await sup._async_range_refit_proposals(
            tmp_path, "run-1", "2026-12-01T00:00:00+00:00", False
        )

    assert calls == [1]
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert json.dumps(rec.get("validation"), sort_keys=True) == validation_before
    warnings = _warnings_naming(caplog, dev_uuid)
    assert len(warnings) == 1
    assert "KeyError" in warnings[0].getMessage()
