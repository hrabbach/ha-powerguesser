"""D-13: no stored device artefact may carry evidence or origin.

One test per copy site of a candidate dict into a device record: confirm,
proposal (set + accept) and the merge alias. The rule lives in the single
``const.CANDIDATE_DECORATION_KEYS`` tuple.
"""

import asyncio
import copy
import json
from pathlib import Path
from typing import Any

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from custom_components.powerguesser.const import (
    DEVICES_STORE_KEY,
    DEVICES_STORE_VERSION,
)
from custom_components.powerguesser.learning import LearningSupervisor

from tests.conftest import (
    async_confirm_candidate,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> ConfigEntry:
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    seed_candidates(hass_storage, candidates)
    return await async_setup_via_flow(hass)


def _uuid_of(entry: ConfigEntry, title: str) -> str:
    return next(
        s for s in entry.get_subentries_of_type("device") if s.title == title
    ).data["device_uuid"]


async def test_confirm_strips_evidence_and_origin(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Confirming a decorated candidate stores a version artefact with neither key."""
    cand = make_switched_candidate("sig-kettle", "Kettle")
    cand["evidence"] = {"v": 1, "n_runs": 9}
    cand["origin"] = "capture"
    # A capture preview mature enough to confirm without the D-03 override
    # (CONFIRM_MIN_RUNS = 3); the D-13 strip assertion below is what this test
    # exercises, the confirm gate is covered by the capture confirm-gate tests.
    cand["scores"]["n_examples"] = 3
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage, [cand])

    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")

    devices = entry.runtime_data.devices
    uuid = _uuid_of(entry, "Kettle")
    artefact = devices.record(uuid)["versions"][0]["artefact"]
    assert "evidence" not in artefact
    assert "origin" not in artefact

    stored = await Store(
        hass, DEVICES_STORE_VERSION, DEVICES_STORE_KEY
    ).async_load()
    stored_artefact = stored["devices"][uuid]["versions"][0]["artefact"]
    assert "evidence" not in stored_artefact
    assert "origin" not in stored_artefact


async def test_proposal_strips_evidence_and_origin(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A proposal with both keys stores neither, and accepting it keeps them out."""
    cand = make_switched_candidate("sig-kettle", "Kettle")
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage, [cand])
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")

    devices = entry.runtime_data.devices
    uuid = _uuid_of(entry, "Kettle")

    proposal = dict(cand)
    proposal["evidence"] = {"v": 1, "n_runs": 3}
    proposal["origin"] = "capture"
    await devices.async_set_proposal(
        uuid,
        proposal,
        run_id="run-1",
        proposed_at="2026-11-25T00:00:00+00:00",
        trained_at=None,
    )

    rec = devices.record(uuid)
    assert "evidence" not in rec["pending_proposal"]["artefact"]
    assert "origin" not in rec["pending_proposal"]["artefact"]

    await devices.async_accept_proposal(uuid)
    version = rec["versions"][-1]
    assert "evidence" not in version["artefact"]
    assert "origin" not in version["artefact"]


async def test_merge_alias_strips_evidence_and_origin(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    monkeypatch: Any,
) -> None:
    """Merging a decorated candidate stores a clean marker artefact, and no alias
    is written before Accept (D-01): the pending-merge snapshot the refit job was
    built from carries neither evidence nor origin."""
    target = make_switched_candidate("sig-kettle", "Kettle")
    source = make_switched_candidate("sig-oven", "Oven")
    source["evidence"] = {"v": 1, "n_runs": 2}
    source["origin"] = "capture"
    entry = await _setup(
        hass, energy_manager, std_prefs, hass_storage, [target, source]
    )
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")

    devices = entry.runtime_data.devices
    supervisor = entry.runtime_data.learning
    uuid = _uuid_of(entry, "Kettle")

    captured: dict[str, Any] = {}

    async def _fake_refit(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        await asyncio.sleep(0)
        captured["job"] = json.loads(Path(job_path).read_text(encoding="utf-8"))
        captured["marker"] = copy.deepcopy(devices.record(uuid).get("pending_merge"))
        refit_path = Path(job_path).parent / "refit.json"
        refit_path.write_text(
            json.dumps(
                {
                    "reason": "gate_failed",
                    "passed": False,
                    "gate": None,
                    "current_S": None,
                    "new_S": None,
                    "holdout_days": 7,
                    "step_ms": 30_000,
                    "fit_cutoff_ms": None,
                    "n_added": 0,
                    "n_already_counted": 0,
                    "added_first_ms": None,
                    "added_last_ms": None,
                    "fit_runs": [],
                }
            ),
            encoding="utf-8",
        )
        return {
            "stage_dir": str(Path(job_path).parent),
            "result": str(refit_path),
            "reason": "gate_failed",
            "passed": False,
        }

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake_refit)

    # One candidate source (D-01/14-01); a confirmed device is never a source (D-07).
    await supervisor._async_merge_candidates_into_device(uuid, "sig-kettle", ["sig-oven"])
    if supervisor.run_task is not None:
        await supervisor.run_task

    # The refit job's extra artefact and the marker snapshot both carry neither key.
    extra = captured["job"]["extra"]
    assert extra and "evidence" not in extra[0] and "origin" not in extra[0]
    assert extra[0]["signature_id"] == "sig-oven"
    marker_source = captured["marker"]["sources"][0]["artefact"]
    assert "evidence" not in marker_source
    assert "origin" not in marker_source

    # Aliases are written only on Accept: a non-gated verdict writes none.
    rec = devices.record(uuid)
    assert "sig-oven" not in rec["alias_artefacts"]
    assert "sig-oven" not in rec["aliases"]
    assert devices.pending_merge(uuid) is None
