"""Tests for the candidate review actions: dismiss, rename, merge and the guards around them.

The actions run on the shared backend (``review_actions``) the panel's websocket
commands call; what the panel reads (order, offered actions, names) comes from
``powerguesser/review/list`` or from ``candidate_label``.
"""

import asyncio
import itertools
import json
from typing import Any
from unittest.mock import patch
import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.learning import CandidateGone
from custom_components.powerguesser.const import (
    CANDIDATES_STORE_KEY,
    DOMAIN,
    LEARNING_STORES_VERSION,
    REVIEW_STORE_KEY,
    SERVICE_BACKFILL_DEVICE,
    SERVICE_CAPTURE_CANCEL,
    SERVICE_CAPTURE_DELETE,
    SERVICE_CAPTURE_LIST,
    SERVICE_CAPTURE_REASSIGN,
    SERVICE_CAPTURE_START,
    SERVICE_CAPTURE_STOP,
    SERVICE_CAPTURE_WINDOW,
    SERVICE_RUN_VALIDATION,
)
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
)
from tests.fixtures.learning.fake_llm import chat_completion
from tests.fixtures.learning.synth import SynthSpec


_IDS = itertools.count(1)


async def _list(ws: Any) -> dict[str, Any]:
    """The panel's candidate list: rows in server order plus total and orphan_count."""
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/review/list"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


def _make_candidate(
    sig_id: str,
    label: str,
    train_share: float,
    val_share: float | None = None,
    validated: bool = True,
    fp_lo: int = 1000,
) -> dict[str, Any]:
    box = {"lo": fp_lo, "p50": fp_lo + 200, "hi": fp_lo + 400}
    dur_box = {"lo": 60, "p50": 120, "hi": 300}
    state = {
        "name": "on",
        "rise_w": box,
        "fall_w": box,
        "dur_s": dur_box,
        "plateau_w": box,
        "phase_share": None,
    }
    return {
        "schema_version": 1,
        "signature_id": sig_id,
        "kind": "switched",
        "label": label,
        "category": "appliance",
        "extraction": {"grid_s": 30, "edge_threshold_w": 120.0, "merge_samples": 2, "pair_tol": 0.25},
        "states": [state],
        "session": None,
        "time_prior": {"hour": [1 / 24] * 24, "dow": [1 / 7] * 7},
        "constraints": {"max_concurrent": 1},
        "provenance": {},
        "scores": {
            "train": {"share": train_share, "n": 20},
            "val": {"share": val_share, "n": 10} if val_share is not None else None,
            "validated": validated,
            "conflicts": 0,
        },
        "fingerprint": {
            "kind": "switched",
            "states": [state],
        },
    }


@pytest.fixture
def seeded_candidates(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    """Seed the candidates store with three candidates (two validated, one preview)."""
    c_oven = _make_candidate("sig-oven", "Oven", 0.085, 0.079, validated=True, fp_lo=1800)
    c_kettle = _make_candidate("sig-kettle", "Kettle", 0.052, 0.048, validated=True, fp_lo=2000)
    c_toaster = _make_candidate("sig-toaster", "Toaster", 0.021, None, validated=False, fp_lo=800)

    hass_storage[CANDIDATES_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": CANDIDATES_STORE_KEY,
        "data": {
            "run_id": "run-test-1",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": 1700000000000,
            "validated": True,
            "candidates": [c_kettle, c_oven, c_toaster],
        },
    }
    return [c_oven, c_kettle, c_toaster]


async def test_dismiss_hides_candidate_without_touching_options(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """Dismissing Kettle removes it from the list, stores the decision in the review Store.

    The options and the hub are left alone: no rebuild is requested and no entity appears.
    """
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    original_options = dict(entry.options)
    ent_reg = er.async_get(hass)
    entity_count_before = len(ent_reg.entities)

    # Ranked by train share descending (Oven 8.5%, Kettle 5.2%, Toaster 2.1%)
    ranked = [c["signature_id"] for c in hub.learning.visible_candidates()]
    assert len(ranked) == 3
    assert ranked == ["sig-oven", "sig-kettle", "sig-toaster"]

    with patch.object(entry.runtime_data, "async_request_rebuild") as mock_rebuild:
        await review_actions.async_dismiss_candidate(hub, "sig-kettle")

        # The list shows the remaining two candidates
        remaining = [c["signature_id"] for c in hub.learning.visible_candidates()]
        assert len(remaining) == 2
        assert remaining == ["sig-oven", "sig-toaster"]

        # Hub rebuild was not requested
        mock_rebuild.assert_not_called()

    # Options remain unchanged
    assert entry.options == original_options

    # Review Store contains dismissed record with fingerprint
    assert REVIEW_STORE_KEY in hass_storage
    decisions = hass_storage[REVIEW_STORE_KEY]["data"]["decisions"]
    assert "sig-kettle" in decisions
    assert decisions["sig-kettle"]["status"] == "dismissed"
    kettle_cand = next(c for c in seeded_candidates if c["signature_id"] == "sig-kettle")
    assert decisions["sig-kettle"]["fingerprint"] == kettle_cand["fingerprint"]

    # Entity registry has no new entities
    assert len(ent_reg.entities) == entity_count_before


async def test_labels_hide_figures_for_preview_and_never_say_accuracy(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """Candidate labels never say accuracy, and preview candidate hides validation/train figures."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    visible = hub.learning.visible_candidates()

    for cand in visible:
        label_lower = hub.learning.candidate_label(cand).lower()
        # The word accuracy is never used anywhere
        assert "accura" not in label_lower

    # Toaster is a preview candidate (validated: False)
    toaster = next(c for c in visible if c["signature_id"] == "sig-toaster")
    toaster_label_lower = hub.learning.candidate_label(toaster).lower()
    # Preview label hides train/validation breakdown
    assert "train" not in toaster_label_lower
    assert "preview, not yet validated" in toaster_label_lower


async def test_no_review_services_registered(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Review services are not registered; exactly learn, preview_learning_payload,
    run_validation and the Phase 8 capture actions exist (D-04)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    await async_setup_via_flow(hass)

    services = hass.services.async_services().get(DOMAIN, {})
    assert set(services.keys()) == {
        "learn",
        "preview_learning_payload",
        SERVICE_BACKFILL_DEVICE,
        SERVICE_RUN_VALIDATION,
        SERVICE_CAPTURE_WINDOW,
        SERVICE_CAPTURE_LIST,
        SERVICE_CAPTURE_START,
        SERVICE_CAPTURE_STOP,
        SERVICE_CAPTURE_CANCEL,
        SERVICE_CAPTURE_DELETE,
        SERVICE_CAPTURE_REASSIGN,
    }


async def test_rename_candidate_valid_and_invalid(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """The user names a candidate; whitespace is collapsed and NFC normalised; invalid names are refused."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)

    # Invalid: empty string, control character, 65 characters. Nothing is written.
    for bad in ("   ", "Kettle\x00", "a" * 65):
        with pytest.raises(review_actions.InvalidName):
            await review_actions.async_rename_candidate(hub, "sig-kettle", bad)
    assert "sig-kettle" not in hub.learning.review.decisions

    # Valid: "  Küche   Wasserkocher ", through the panel's rename command
    row = next(
        r for r in (await _list(ws))["candidates"] if r["signature_id"] == "sig-kettle"
    )
    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": row["expect"],
            "name": "  Küche   Wasserkocher ",
        },
    )
    assert answer["success"], answer

    # Verify decision stored with NFC text
    assert REVIEW_STORE_KEY in hass_storage
    dec = hass_storage[REVIEW_STORE_KEY]["data"]["decisions"]["sig-kettle"]
    assert dec["status"] == "named"
    assert dec["name"] == "Küche Wasserkocher"

    # Verify label now shows the new name
    kettle = next(c for c in hub.learning.visible_candidates() if c["signature_id"] == "sig-kettle")
    assert hub.learning.candidate_label(kettle).startswith("Küche Wasserkocher — ")


async def test_rename_prefill_latest_label_with_first_seen_hint(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """The panel row carries the latest label as name, the first-seen label as history.

    A candidate matched across learning runs keeps first_label as provenance; the
    rename dialog pre-fills the row's name (the current run's label) and shows the
    first-seen label as history, so both theories are visible when naming.
    """
    # The oven candidate was first seen under a different label in an earlier run
    seeded_candidates[0]["first_label"] = "Second oven / grill c11"

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    row = next(
        r for r in (await _list(ws))["candidates"] if r["signature_id"] == "sig-oven"
    )

    # Pre-fill is the current label, not the first-seen one
    assert row["name"] == "Oven"

    # The first-seen label is history on the row
    assert row["first_label"] == "Second oven / grill c11"


async def test_merge_candidates(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """The user merges B and C into A; B and C disappear from the list and the decisions record it."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)

    # Oven offers Confirm and, with other candidates visible, Merge
    listed = await _list(ws)
    oven = next(r for r in listed["candidates"] if r["signature_id"] == "sig-oven")
    assert (oven["confirmable"], listed["total"] > 1) == (True, True)

    # The merge sources on offer are the other visible candidates: Kettle and Toaster
    others = [r["signature_id"] for r in listed["candidates"] if r["signature_id"] != "sig-oven"]
    assert len(others) == 2
    assert set(others) == {"sig-kettle", "sig-toaster"}

    # Merge both into Oven
    await review_actions.async_merge_candidate(hub, "sig-oven", ["sig-kettle", "sig-toaster"])

    # Now only Oven remains visible
    rem_ids = [c["signature_id"] for c in hub.learning.visible_candidates()]
    assert len(rem_ids) == 1
    assert rem_ids[0] == "sig-oven"

    # Check review decisions
    decisions = hass_storage[REVIEW_STORE_KEY]["data"]["decisions"]
    assert decisions["sig-oven"]["status"] == "kept"
    assert decisions["sig-oven"]["aliases"] == ["sig-kettle", "sig-toaster"]
    assert decisions["sig-kettle"]["status"] == "merged"
    assert decisions["sig-kettle"]["merged_into"] == "sig-oven"
    assert decisions["sig-toaster"]["status"] == "merged"
    assert decisions["sig-toaster"]["merged_into"] == "sig-oven"


async def test_merge_target_label_shows_merge_count(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """Merging two sources into a target shows "(+2 merged)" in Review and stores the plain label (D-18)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)

    # Merge Kettle and Toaster into Oven
    await review_actions.async_merge_candidate(hub, "sig-oven", ["sig-kettle", "sig-toaster"])

    # The decision record stores the display name without the merge suffix
    decisions = hass_storage[REVIEW_STORE_KEY]["data"]["decisions"]
    assert decisions["sig-oven"]["aliases"] == ["sig-kettle", "sig-toaster"]
    assert decisions["sig-oven"]["label"] == "Oven"

    # The review list shows the merge info
    remaining = hub.learning.visible_candidates()
    assert len(remaining) == 1
    assert hub.learning.candidate_label(remaining[0]).startswith("Oven (+2 merged) — ")
    row = (await _list(ws))["candidates"][0]
    assert row["aliases_count"] == 2


async def test_rename_keeps_unknown_record_keys(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """A rename keeps unknown record keys (e.g. a future device link) on the review record."""
    hass_storage[REVIEW_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": REVIEW_STORE_KEY,
        "data": {
            "decisions": {
                "sig-kettle": {
                    "status": "named",
                    "name": "Kettle",
                    "merged_into": None,
                    "aliases": [],
                    "decided_at": "2026-11-16T12:00:00Z",
                    "fingerprint": {},
                    "device_uuid": "u1",
                }
            }
        },
    }
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)

    await review_actions.async_rename_candidate(entry.runtime_data, "sig-kettle", "Wasserkocher")

    dec = hass_storage[REVIEW_STORE_KEY]["data"]["decisions"]["sig-kettle"]
    assert dec["name"] == "Wasserkocher"
    assert dec["label"] == "Wasserkocher"
    # Unknown key from a later schema version survives the rewrite
    assert dec["device_uuid"] == "u1"


async def test_candidate_menu_omits_merge_when_single_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """When exactly one visible candidate exists, the panel offers no merge (mergeOffered needs total > 1)."""
    c_single = _make_candidate("sig-single", "SingleDevice", 0.05, 0.04)
    hass_storage[CANDIDATES_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": CANDIDATES_STORE_KEY,
        "data": {
            "run_id": "run-test-single",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": 1700000000000,
            "validated": True,
            "candidates": [c_single],
        },
    }
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    listed = await _list(ws)
    single = listed["candidates"][0]
    # Confirm is offered for a switched candidate, merge is not (single candidate)
    assert (single["confirmable"], listed["total"] > 1) == (True, False)


async def test_ordering_tie_break_by_signature_id(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Equal shares are ordered deterministically by signature id ascending."""
    c_b = _make_candidate("sig-b", "Device B", 0.05, 0.05)
    c_a = _make_candidate("sig-a", "Device A", 0.05, 0.05)
    hass_storage[CANDIDATES_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": CANDIDATES_STORE_KEY,
        "data": {
            "run_id": "run-test-order",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": 1700000000000,
            "validated": True,
            "candidates": [c_b, c_a],
        },
    }
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    await async_setup_via_flow(hass)
    ws = await hass_ws_client(hass)

    opts = (await _list(ws))["candidates"]
    assert [row["signature_id"] for row in opts] == ["sig-a", "sig-b"]


async def test_unconfirmed_merge_sources_exclude_confirmed_devices(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """D-23 (C3): an unconfirmed candidate's merge sources are other visible
    candidates only; a confirmed device never merges in as a candidate source."""
    c_kettle = _make_candidate("sig-kettle", "Kettle", 0.052, 0.048, validated=True, fp_lo=2000)
    c_oven = _make_candidate("sig-oven", "Oven", 0.085, 0.079, validated=True, fp_lo=1800)
    c_toaster = _make_candidate("sig-toaster", "Toaster", 0.021, None, validated=False, fp_lo=800)
    hass_storage[CANDIDATES_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": CANDIDATES_STORE_KEY,
        "data": {
            "run_id": "run-test-merge-c3",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": 1700000000000,
            "validated": True,
            "candidates": [c_kettle, c_oven, c_toaster],
        },
    }
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)

    # Confirm the kettle: it becomes a device and leaves the candidate list.
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]

    # The oven candidate still offers a merge, and its sources never include the confirmed device.
    listed = await _list(ws)
    assert listed["total"] > 1
    values = [r["signature_id"] for r in listed["candidates"] if r["signature_id"] != "sig-oven"]
    assert values == ["sig-toaster"]
    assert f"device_{dev_uuid}" not in values
    assert "sig-kettle" not in values

    # The backend refuses a confirmed device or a confirmed signature as a source and writes nothing.
    for source in (f"device_{dev_uuid}", "sig-kettle"):
        with pytest.raises(CandidateGone):
            await review_actions.async_merge_candidate(hub, "sig-oven", [source])
    assert "sig-oven" not in hub.learning.review.decisions
    assert "sig-kettle" not in hub.learning.review.decisions.get("sig-oven", {}).get("aliases", [])


async def test_stale_candidate_mid_review_gives_candidate_gone(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    seeded_candidates: list[dict[str, Any]],
) -> None:
    """A candidate replaced after it was read is refused: CandidateGone, StaleCandidate with a token."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data

    # The token the panel read before the change
    kettle = next(c for c in hub.learning.visible_candidates() if c["signature_id"] == "sig-kettle")
    token = review_actions.candidate_token(hub, kettle)
    oven = next(c for c in hub.learning.visible_candidates() if c["signature_id"] == "sig-oven")
    oven_token = review_actions.candidate_token(hub, oven)

    # Simulate background replacement of candidates (Kettle is gone, Oven's scores moved)
    moved = dict(seeded_candidates[0])
    moved["scores"] = {**moved["scores"], "train": {"share": 0.0851, "n": 21}}
    entry.runtime_data.learning.candidates = [
        c for c in seeded_candidates if c["signature_id"] not in ("sig-kettle", "sig-oven")
    ] + [moved]

    # Dismiss with and without the token: the vanished candidate is gone either way
    with pytest.raises(CandidateGone):
        await review_actions.async_dismiss_candidate(hub, "sig-kettle")
    with pytest.raises(CandidateGone):
        await review_actions.async_dismiss_candidate(hub, "sig-kettle", expect=token)

    # A changed candidate with the old token is stale
    with pytest.raises(review_actions.StaleCandidate):
        await review_actions.async_dismiss_candidate(hub, "sig-oven", expect=oven_token)

    # Review store has no decision for Kettle or Oven
    decisions = hass_storage.get(REVIEW_STORE_KEY, {}).get("data", {}).get("decisions", {})
    assert "sig-kettle" not in decisions
    assert "sig-oven" not in decisions


async def test_run_finishing_mid_review_gives_candidate_gone(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A real in-flight run finishing after the candidate was read makes the action answer CandidateGone."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)

    # Pre-seed with an old candidate (distinct power level so new run doesn't match it)
    c_old = _make_candidate("sig-old-candidate", "Old Device", 0.05, 0.04, fp_lo=10000)
    hass_storage[CANDIDATES_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": CANDIDATES_STORE_KEY,
        "data": {
            "run_id": "run-initial",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": 1700000000000,
            "validated": True,
            "candidates": [c_old],
        },
    }

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    spec = SynthSpec(days=22, oven=True)
    await async_fill_synth_buffer(hass, entry, spec=spec)
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)

    # 1. The user reads sig-old-candidate and its token
    hub = entry.runtime_data
    old = next(c for c in hub.learning.visible_candidates() if c["signature_id"] == "sig-old-candidate")
    old_token = review_actions.candidate_token(hub, old)

    # 2. Set up responder held on an asyncio.Event for in-flight run
    hold_event = asyncio.Event()

    async def _responder(req_data: Any) -> dict[str, Any]:
        await hold_event.wait()
        # Returns a different simulated proposal
        prop = {
            "analysis": "New proposal.",
            "schema_version": 1,
            "devices": [
                {
                    "ref": "d1",
                    "label": "New Oven",
                    "category": "oven",
                    "tracker_kind": "switched",
                    "member_clusters": ["c01"],
                    "states": [{"name": "on", "cluster_ref": "c01", "role": "main"}],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "Oven",
                    "ambiguous_with": [],
                    "reference_plug": "",
                }
            ],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    # 3. Start learning run while the user holds the candidate
    sup = entry.runtime_data.learning
    await sup.async_request_run("service")
    assert sup.run_task is not None

    # Release the run and await completion
    hold_event.set()
    await sup.run_task

    # Verify run produced new candidates and sig-old-candidate is gone from candidates
    assert sup.candidates
    assert not any(c.get("signature_id") == "sig-old-candidate" for c in sup.candidates)

    # 4. The user dismisses the old candidate, with the token and without
    with pytest.raises(CandidateGone):
        await review_actions.async_dismiss_candidate(hub, "sig-old-candidate", expect=old_token)
    with pytest.raises(CandidateGone):
        await review_actions.async_dismiss_candidate(hub, "sig-old-candidate")

    # 5. The review store has no decision for sig-old-candidate
    decisions = hass_storage.get(REVIEW_STORE_KEY, {}).get("data", {}).get("decisions", {})
    assert "sig-old-candidate" not in decisions
