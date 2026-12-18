"""Undo of an accepted merge and the rollback/undo guards (Plan 14-04).

Task 1 pins the backend undo with provenance (D-15): undoing an active merge
version re-activates the pre-merge version, removes exactly the merge's sources
from the device aliases and from the target's Review aliases, marks the merge
rolled back and restores each candidate's Review record; aliases added later
(a D-04 retire, another merge) survive; the versions, entity ids and energy
totals are never touched; the provenance survives a reload; and the startup
repair restores the Review half of a crash without un-merging a source that a
later merge absorbed again.
"""

from typing import Any
from unittest.mock import AsyncMock

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from tests.conftest import (
    async_mark_retired,
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec
from tests.ha.test_merge_outcomes import _base_verdict, _install_refit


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


async def _start_marker_merge(
    sup: Any, uuid: str, target_sig: str, source_sigs: list[str], monkeypatch: Any
) -> None:
    monkeypatch.setattr(type(sup), "async_request_refit", AsyncMock())
    await sup._async_merge_candidates_into_device(uuid, target_sig, source_sigs)


def _gated_verdict() -> dict[str, Any]:
    """A ``gated`` refit verdict carrying an artefact and a D-17 gate."""
    return _base_verdict(
        "gated",
        passed=True,
        gate={"proposed_S": 0.6, "active_S": 0.55, "basis": "val"},
        artefact=make_switched_candidate("sig-kettle-2k", "Kettle", rise_w=2000.0),
        fit_runs=[[1_700_000_000_000, 600.0]],
        fit_cutoff_ms=1_700_000_100_000,
        holdout_days=7,
        step_ms=30_000,
        n_added=1,
        n_already_counted=0,
        added_first_ms=1_700_000_000_000,
        added_last_ms=1_700_000_000_000,
        ab={
            "current_S": 0.6,
            "new_S": 0.61,
            "current_conflict_wh": 0.0,
            "new_conflict_wh": 0.0,
        },
        kept_x=10,
        kept_y=10,
        multimodal=False,
    )


async def _accept_a_merge(
    hass: HomeAssistant,
    entry: Any,
    monkeypatch: pytest.MonkeyPatch,
    source_sigs: list[str],
    *,
    target_sig: str = "sig-kettle-2k",
) -> tuple[str, int]:
    """Start a marker merge, refit it gated and Accept it; return (uuid, merge_v)."""
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature(target_sig)
    assert uuid is not None
    await _start_marker_merge(sup, uuid, target_sig, source_sigs, monkeypatch)
    _install_refit(monkeypatch, _gated_verdict())
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    rec = devices.record(uuid)
    proposal = rec["pending_proposal"]
    assert proposal is not None and proposal["source"] == "merge"
    await review_actions.async_accept_proposal(
        entry.runtime_data, uuid, expect=proposal["proposed_at"]
    )
    await hass.async_block_till_done()
    return uuid, int(devices.record(uuid)["active_v"])


# --- Undo of the active merge version --------------------------------------


async def test_undo_restores_prev_version_aliases_and_review(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Undo: prev version active, aliases removed, merge rolled back, candidate restored."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    # A pre-merge decision (kept) that the undo must restore exactly.
    sup.review.decisions["sig-cand-a"] = {
        "status": "kept",
        "name": "Cand A",
        "aliases": [],
        "decided_at": "2026-11-20T00:00:00+00:00",
    }
    prev_v = int(devices.record(uuid)["active_v"])
    energy_before = devices.energy_wh(uuid)

    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    rec = devices.record(uuid)
    assert merge_v == prev_v + 1
    assert rec["active_v"] == merge_v
    assert "sig-cand-a" in rec["aliases"]
    assert devices.merge_undo_state(uuid) == {"state": "available", "version": merge_v}

    versions_before = len(rec["versions"])
    energy_after_accept = devices.energy_wh(uuid)
    assert energy_after_accept == pytest.approx(energy_before, abs=1e-6)

    await sup.async_undo_merge(uuid)
    await hass.async_block_till_done()

    rec = devices.record(uuid)
    assert rec["active_v"] == prev_v
    assert "sig-cand-a" not in rec["aliases"]
    assert "sig-cand-a" not in rec["alias_artefacts"]
    assert len(rec["versions"]) == versions_before  # versions are never removed
    version = next(v for v in rec["versions"] if v["v"] == merge_v)
    assert version["merge"]["rolled_back_at"] is not None
    # Energy, entity ids and the uuid are unchanged by an undo.
    assert devices.energy_wh(uuid) == pytest.approx(energy_after_accept, abs=1e-6)
    outcome = sup.review.decisions["sig-cand-a"]["merge_outcome"]
    assert outcome["reason"] == "undone"
    assert outcome["target_name"] == "Kettle"
    # The decision is restored to its exact pre-merge record.
    assert sup.review.decisions["sig-cand-a"] == {
        "status": "kept",
        "name": "Cand A",
        "aliases": [],
        "decided_at": "2026-11-20T00:00:00+00:00",
        "merge_outcome": outcome,
    }
    assert "sig-cand-a" in {c["signature_id"] for c in sup.visible_candidates()}
    assert devices.merge_undo_state(uuid) is None


async def test_undo_keeps_an_alias_added_after_the_merge(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A device retired into the target after the merge keeps its alias on undo.

    Review consensus L671@3fab1ca: the undo removes only the provenance source
    ids, so an alias a later retire (0.7.0's device-to-device merge) appended
    survives on the device and in the target's Review aliases.
    """
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [
            make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0),
            make_switched_candidate("sig-toaster", "Toaster", rise_w=2600.0),
        ],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    await async_confirm_candidate(hass, entry, "sig-toaster", "Toaster")
    await hass.async_block_till_done()

    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    # A confirmed toaster that 0.7.0 retired into the target after the merge
    # (no new version): its alias is on the device and in the Review decision.
    toaster = devices.device_for_signature("sig-toaster")
    toaster_fp = sup._device_fingerprint(devices.record(toaster))
    target_fp = sup._device_fingerprint(devices.record(uuid))
    await async_mark_retired(entry.runtime_data, toaster, uuid)
    await sup.review.async_merge(
        "sig-kettle-2k",
        target_fp,
        [("sig-toaster", toaster_fp)],
        label=str(devices.record(uuid).get("name")),
    )
    await hass.async_block_till_done()
    assert "sig-toaster" in devices.record(uuid)["aliases"]
    assert "sig-toaster" in sup.review.decisions["sig-kettle-2k"]["aliases"]

    await sup.async_undo_merge(uuid)
    await hass.async_block_till_done()

    rec = devices.record(uuid)
    assert "sig-cand-a" not in rec["aliases"]
    assert "sig-toaster" in rec["aliases"]  # the later alias survives
    target_aliases = sup.review.decisions["sig-kettle-2k"]["aliases"]
    assert "sig-cand-a" not in target_aliases
    assert "sig-toaster" in target_aliases


async def test_merge_undo_state_blocked_newer_after_a_later_version(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-15/D-16: a newer version on top of the merge names it blocked_newer."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    # Accept a later, non-merge learning proposal on top of the merge version.
    rec = devices.record(uuid)
    rec["pending_proposal"] = {
        "artefact": make_switched_candidate("sig-kettle-2k", "Kettle"),
        "run_id": "run-2",
        "proposed_at": "2026-12-02T00:00:00+00:00",
        "trained_at": "2026-12-02T00:00:00+00:00",
        "scores": {},
    }
    new_v = await devices.async_accept_proposal(uuid)
    assert new_v == merge_v + 1
    assert devices.merge_undo_state(uuid) == {"state": "blocked_newer", "version": merge_v}


async def test_merge_undo_state_none_without_a_merge_version(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Edge empty: a device without a merge version has undo state none."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert devices.merge_undo_state(uuid) is None
    assert devices.merge_undo_state("no-such-uuid") is None


async def test_undo_works_after_a_reload(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pitfall 2: the merge provenance survives a reload and undo still works."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    rec = devices.record(uuid)
    assert rec["active_v"] == merge_v
    version = next(v for v in rec["versions"] if v["v"] == merge_v)
    assert version["merge"]["rolled_back_at"] is None
    assert devices.merge_undo_state(uuid) == {"state": "available", "version": merge_v}

    await sup.async_undo_merge(uuid)
    await hass.async_block_till_done()
    rec = devices.record(uuid)
    assert rec["active_v"] == merge_v - 1
    assert "sig-cand-a" not in rec["aliases"]
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"


async def test_startup_repair_restores_review_after_a_crash(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pitfall 9: the devices half saved first; startup restores the Review half."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    assert sup.review.decisions["sig-cand-a"]["status"] == "merged"

    # Simulate the crash after the devices half: the merge is marked rolled back
    # and the alias removed, but the Review records are untouched.
    await devices.async_mark_merge_rolled_back(uuid, merge_v)
    await hass.async_block_till_done()
    assert sup.review.decisions["sig-cand-a"]["status"] == "merged"
    assert "sig-cand-a" not in devices.record(uuid)["aliases"]

    await sup._async_reconcile_merge_state()
    await hass.async_block_till_done()

    dec = sup.review.decisions.get("sig-cand-a", {})
    assert dec.get("status") != "merged"
    assert "sig-cand-a" in {c["signature_id"] for c in sup.visible_candidates()}


async def test_startup_repair_leaves_a_remerged_source_merged(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The rolled-back repair never un-merges a source a later merge absorbed again."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    # Undo merge 1 (its candidate returns to Review).
    await sup.async_undo_merge(uuid)
    await hass.async_block_till_done()
    assert sup.review.decisions["sig-cand-a"].get("status") != "merged"

    # Re-merge the same candidate and accept (merge 2).
    uuid, merge2_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    assert merge2_v > merge_v
    assert sup.review.decisions["sig-cand-a"]["status"] == "merged"
    assert "sig-cand-a" in devices.record(uuid)["aliases"]

    # A restart runs the repair for merge 1; it must leave the re-merged source merged.
    await sup._async_reconcile_merge_state()
    await hass.async_block_till_done()
    assert sup.review.decisions["sig-cand-a"]["status"] == "merged"
    assert "sig-cand-a" in devices.record(uuid)["aliases"]


# --- Task 2: the guarded action, the websocket command and rollback ---------


def _next_id() -> Any:
    i = 0
    while True:
        i += 1
        yield i


_IDS = _next_id()


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _accept_learning_proposal(
    hass: HomeAssistant, entry: Any, *, run_id: str, proposed_at: str
) -> int:
    """Write a plain learning proposal and accept it (a newer non-merge version)."""
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    devices.record(uuid)["pending_proposal"] = {
        "artefact": make_switched_candidate("sig-kettle-2k", "Kettle"),
        "run_id": run_id,
        "proposed_at": proposed_at,
        "trained_at": proposed_at,
        "scores": {},
    }
    new_v = await devices.async_accept_proposal(uuid)
    await hass.async_block_till_done()
    return new_v


async def test_async_undo_merge_action_guards(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The guarded action: available undoes; stale/blocked/missing refuse, nothing written."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    # Stale expect_v writes nothing.
    with pytest.raises(review_actions.ProposalStale):
        await review_actions.async_undo_merge(hub, uuid, expect_v=merge_v + 5)
    assert devices.record(uuid)["active_v"] == merge_v
    # A missing device is stale.
    with pytest.raises(review_actions.ProposalStale):
        await review_actions.async_undo_merge(hub, "no-such-uuid", expect_v=0)

    # A later version on top makes the undo blocked.
    await _accept_learning_proposal(
        hass, entry, run_id="run-2", proposed_at="2026-12-02T00:00:00+00:00"
    )
    with pytest.raises(review_actions.MergeUndoBlocked):
        await review_actions.async_undo_merge(hub, uuid, expect_v=merge_v + 1)
    assert devices.record(uuid)["active_v"] == merge_v + 1


async def test_panel_undo_websocket_succeeds_stale_and_blocked(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The undo command: current expect_v succeeds; an old one conflicts; blocked names the code."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    ws = await hass_ws_client(hass)
    stale = await _send(
        ws,
        {"type": "powerguesser/devices/merge/undo", "uuid": uuid, "expect_v": merge_v + 5},
    )
    assert stale["success"] is False, stale
    assert stale["error"]["code"] == "conflict"
    assert devices.record(uuid)["active_v"] == merge_v

    ok = await _send(
        ws,
        {"type": "powerguesser/devices/merge/undo", "uuid": uuid, "expect_v": merge_v},
    )
    assert ok["success"], ok
    assert devices.record(uuid)["active_v"] == merge_v - 1
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"

    # A blocked device (a newer version on top) answers merge_undo_blocked.
    uuid, merge2_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    await _accept_learning_proposal(
        hass, entry, run_id="run-3", proposed_at="2026-12-03T00:00:00+00:00"
    )
    blocked = await _send(
        ws,
        {"type": "powerguesser/devices/merge/undo", "uuid": uuid, "expect_v": merge2_v + 1},
    )
    assert blocked["success"] is False, blocked
    assert blocked["error"]["code"] == "merge_undo_blocked"


async def test_rollback_version_to_prev_undoes_the_merge(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-16: rolling back out of an active merge version runs the undo."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    hub = entry.runtime_data
    devices = hub.devices
    sup = hub.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    await review_actions.async_rollback_version(
        hub, uuid, merge_v - 1, expect_v=merge_v
    )
    await hass.async_block_till_done()

    rec = devices.record(uuid)
    assert rec["active_v"] == merge_v - 1
    assert "sig-cand-a" not in rec["aliases"]
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"


async def test_rollback_version_refuses_a_rolled_back_merge_version(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T-14-12: a rolled-back merge version can never be selected again."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    await hub.learning.async_undo_merge(uuid)
    await hass.async_block_till_done()

    with pytest.raises(ValueError):
        await review_actions.async_rollback_version(
            hub, uuid, merge_v, expect_v=merge_v - 1
        )
    # The active version, and an unknown one, are refused too.
    with pytest.raises(ValueError):
        await review_actions.async_rollback_version(
            hub, uuid, merge_v - 1, expect_v=merge_v - 1
        )
    with pytest.raises(ValueError):
        await review_actions.async_rollback_version(
            hub, uuid, 999, expect_v=merge_v - 1
        )


async def test_rollback_version_stacked_undoes_merges_newest_first(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-22/stacked: rolling back past two merges undoes them newest first."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [
            make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0),
            make_switched_candidate("sig-cand-b", "Cand B", rise_w=2200.0),
        ],
    )
    hub = entry.runtime_data
    devices = hub.devices
    sup = hub.learning
    uuid, merge_a_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    learn_v = await _accept_learning_proposal(
        hass, entry, run_id="run-2", proposed_at="2026-12-02T00:00:00+00:00"
    )
    uuid, merge_b_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-b"])
    assert merge_a_v < learn_v < merge_b_v

    await review_actions.async_rollback_version(hub, uuid, 1, expect_v=merge_b_v)
    await hass.async_block_till_done()

    rec = devices.record(uuid)
    assert rec["active_v"] == 1
    assert "sig-cand-a" not in rec["aliases"]
    assert "sig-cand-b" not in rec["aliases"]
    target_aliases = sup.review.decisions["sig-kettle-2k"]["aliases"]
    assert "sig-cand-a" not in target_aliases
    assert "sig-cand-b" not in target_aliases
    for sig in ("sig-cand-a", "sig-cand-b"):
        assert sup.review.decisions[sig]["merge_outcome"]["reason"] == "undone"
        assert sig in {c["signature_id"] for c in sup.visible_candidates()}
    version_b = next(v for v in rec["versions"] if v["v"] == merge_b_v)
    version_a = next(v for v in rec["versions"] if v["v"] == merge_a_v)
    # Newest first: B's merge was marked rolled back first.
    assert version_b["merge"]["rolled_back_at"] is not None
    assert version_a["merge"]["rolled_back_at"] is not None
    assert version_b["merge"]["rolled_back_at"] <= version_a["merge"]["rolled_back_at"]
