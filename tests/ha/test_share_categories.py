"""Category confirm and override of the Share page (Phase 16, Plan 16-09).

D-11 / D-12 / OQ4 / OQ13 / OQ14 / D-15: a user's category for a confirmed device
lives on the device record (``category_override``, outside its versions) and for a
candidate on its review decision, survives refits, rollbacks, merges and learning
runs, follows a candidate into its device at confirm, and is what the Share rows
(and so the bundle and the stale state) report with ``category_source`` ``user``.
"""

from __future__ import annotations

import copy
import itertools
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import DEVICES_STORE_KEY

from tests.conftest import make_switched_candidate, seed_candidates
from tests.ha.share_helpers import (
    NAME_DEVICE,
    NAME_PROGRAM,
    NAME_SWITCHED,
    SIG_DEVICE,
    SIG_PROGRAM,
    SIG_SWITCHED,
    async_build_bundle,
    async_setup_share,
    bundle_refs,
    signature,
)
from tests.ha.test_device_confirm import _setup_entry

USER = "user"


def _candidates() -> list[dict[str, Any]]:
    kettle = make_switched_candidate(
        "sig-kettle", "Kettle", rise_w=2000.0, train_share=0.052, val_share=0.048
    )
    kettle["category"] = "kettle"
    oven = make_switched_candidate(
        "sig-oven", "Oven", rise_w=1800.0, train_share=0.085, val_share=0.079
    )
    oven["category"] = "oven"
    return [kettle, oven]


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> Any:
    seed_candidates(hass_storage, _candidates())
    return await _setup_entry(hass, energy_manager, std_prefs)


def _rows(hub: Any) -> dict[tuple[str, str], dict[str, Any]]:
    rows = review_actions.share_rows(hub, hub.learning.visible_candidates())
    return {(r["kind"], r["id"]): r for r in rows}


async def _confirm(hass: HomeAssistant, hub: Any, sig: str, name: str) -> str:
    await review_actions.async_confirm_candidate(hub, sig, name)
    await hass.async_block_till_done()
    uuid = hub.devices.device_for_signature(sig)
    assert uuid is not None
    return uuid


async def _unconfirm(hass: HomeAssistant, entry: Any, uuid: str) -> None:
    sub = next(
        s
        for s in entry.get_subentries_of_type("device")
        if s.data["device_uuid"] == uuid
    )
    hass.config_entries.async_remove_subentry(entry, sub.subentry_id)
    await hass.async_block_till_done()


# --- the device record key and its setter ------------------------------------


async def test_device_set_category_override(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """The setter stores {category, source user} for a confirmed device and nothing else."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    rec = hub.devices.record(uuid)
    assert rec["category_override"] == {}
    before = copy.deepcopy({k: v for k, v in rec.items() if k != "category_override"})

    await hub.devices.async_set_category_override(uuid, "heater")

    assert rec["category_override"] == {"category": "heater", "source": USER}
    assert {k: v for k, v in rec.items() if k != "category_override"} == before
    stored = hass_storage[DEVICES_STORE_KEY]["data"]["devices"][uuid]
    assert stored["category_override"] == {"category": "heater", "source": USER}


async def test_device_set_category_override_ignores_unconfirmed_and_unknown(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """An unknown uuid and an unconfirmed record write nothing."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    await _unconfirm(hass, entry, uuid)
    assert hub.devices.record(uuid)["status"] == "unconfirmed"

    await hub.devices.async_set_category_override(uuid, "heater")
    await hub.devices.async_set_category_override("f" * 32, "heater")

    assert hub.devices.record(uuid)["category_override"] == {}
    assert hub.devices.record("f" * 32) is None


async def test_device_set_category_override_refuses_a_foreign_category(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A value outside CATEGORIES raises ValueError and writes nothing (D-11)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    with pytest.raises(ValueError):
        await hub.devices.async_set_category_override(uuid, "toaster")
    assert hub.devices.record(uuid)["category_override"] == {}


async def test_device_override_survives_version_rollback_and_merge(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A device's override is outside its versions: a new version, a rollback and a merge keep it."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    kettle = await _confirm(hass, hub, "sig-kettle", "Kettle")
    await _confirm(hass, hub, "sig-oven", "Oven")
    await hub.devices.async_set_category_override(kettle, "heater")
    expected = {"category": "heater", "source": USER}

    proposal = _candidates()[0]
    proposal["states"][0]["rise_w"] = {"lo": 1800.0, "p50": 2100.0, "hi": 2300.0}
    stored = await hub.devices.async_set_proposal(
        kettle,
        proposal,
        run_id="run-1",
        proposed_at="2026-12-01T00:00:00+00:00",
        trained_at=None,
    )
    assert stored is True
    next_v = await hub.devices.async_accept_proposal(kettle)
    assert next_v == 2
    assert hub.devices.record(kettle)["category_override"] == expected

    await hub.devices.async_activate_version(kettle, 1)
    assert hub.devices.record(kettle)["active_v"] == 1
    assert hub.devices.record(kettle)["category_override"] == expected

    await hub.learning._async_merge_confirmed_devices(kettle, "sig-kettle", ["sig-oven"], None)
    await hass.async_block_till_done()
    assert hub.devices.record(kettle)["category_override"] == expected
    assert hub.devices.record(kettle)["status"] == "confirmed"


# --- the review decision writer ----------------------------------------------


async def test_review_store_set_category_is_key_preserving(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """ReviewStore.async_set_category keeps every other key of the decision and its status."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    review = entry.runtime_data.learning.review
    await review.async_set_name("sig-oven", "My Oven", {"kind": "switched"}, label="Oven")
    before = copy.deepcopy(review.decisions["sig-oven"])

    await review.async_set_category("sig-oven", "oven")

    after = review.decisions["sig-oven"]
    assert after["category_override"] == {"category": "oven", "source": USER}
    assert {k: v for k, v in after.items() if k != "category_override"} == before
    assert after["status"] == "named" and after["name"] == "My Oven"

    # A candidate with no decision yet starts an empty record.
    await review.async_set_category("sig-new", "kettle")
    assert review.decisions["sig-new"] == {
        "category_override": {"category": "kettle", "source": USER}
    }


# --- the effective category of a Share row -----------------------------------


async def test_candidate_override_survives_a_learning_run_that_keeps_identity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A re-seed of the same candidates keeps the decision's override on the row (D-12)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    assert _rows(hub)[("candidate", "sig-oven")]["category"] == "oven"
    assert _rows(hub)[("candidate", "sig-oven")]["category_source"] == "llm"

    await hub.learning.review.async_set_category("sig-oven", "heater")
    row = _rows(hub)[("candidate", "sig-oven")]
    assert (row["category"], row["category_source"]) == ("heater", USER)

    # What a learning run does with a candidate whose identity it keeps: store a
    # fresh candidate list (new artefact category included) and clear merge outcomes.
    fresh = copy.deepcopy(_candidates())
    for cand in fresh:
        cand["category"] = "other"
    hub.learning.candidates = fresh
    await hub.learning.review.async_clear_merge_outcomes()

    row = _rows(hub)[("candidate", "sig-oven")]
    assert (row["category"], row["category_source"]) == ("heater", USER)
    other = _rows(hub)[("candidate", "sig-kettle")]
    assert (other["category"], other["category_source"]) == ("other", "llm")


@pytest.mark.parametrize(
    "malformed",
    [
        "heater",
        {"category": "toaster", "source": USER},
        {"source": USER},
        ["heater"],
        42,
        {"category": ["heater"], "source": USER},
    ],
)
async def test_malformed_override_is_ignored_in_rows(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    malformed: Any,
) -> None:
    """A malformed decision or record override reports the artefact category with source llm."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    kettle = await _confirm(hass, hub, "sig-kettle", "Kettle")
    hub.learning.review.decisions["sig-oven"] = {"category_override": malformed}
    hub.devices.record(kettle)["category_override"] = malformed

    rows = _rows(hub)
    oven = rows[("candidate", "sig-oven")]
    device = rows[("device", kettle)]
    assert (oven["category"], oven["category_source"]) == ("oven", "llm")
    assert (device["category"], device["category_source"]) == ("kettle", "llm")


async def test_rows_report_a_valid_override_with_source_user(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A device or candidate with a valid override reports it with source user."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    kettle = await _confirm(hass, hub, "sig-kettle", "Kettle")
    await hub.devices.async_set_category_override(kettle, "heater")
    await hub.learning.review.async_set_category("sig-oven", "hob")

    rows = _rows(hub)
    assert (rows[("device", kettle)]["category"], rows[("device", kettle)]["category_source"]) == (
        "heater",
        USER,
    )
    assert (
        rows[("candidate", "sig-oven")]["category"],
        rows[("candidate", "sig-oven")]["category_source"],
    ) == ("hob", USER)


# --- the carry at confirm (OQ4) ----------------------------------------------


async def test_confirm_carries_the_decision_override_to_the_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Confirming a candidate with an override gives the new record that override (OQ4)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    await hub.learning.review.async_set_category("sig-kettle", "heater")

    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")

    assert hub.devices.record(uuid)["category_override"] == {"category": "heater", "source": USER}
    row = _rows(hub)[("device", uuid)]
    assert (row["category"], row["category_source"]) == ("heater", USER)


async def test_reconfirm_keeps_or_replaces_the_record_override(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A re-confirm without an override keeps the record's one; with one it replaces it."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    await hub.devices.async_set_category_override(uuid, "heater")
    await _unconfirm(hass, entry, uuid)
    assert hub.learning.review.decisions["sig-kettle"].get("category_override") is None

    again = await _confirm(hass, hub, "sig-kettle", "Kettle")
    assert again == uuid
    assert hub.devices.record(uuid)["category_override"] == {"category": "heater", "source": USER}

    await _unconfirm(hass, entry, uuid)
    await hub.learning.review.async_set_category("sig-kettle", "hob")
    again = await _confirm(hass, hub, "sig-kettle", "Kettle")
    assert again == uuid
    assert hub.devices.record(uuid)["category_override"] == {"category": "hob", "source": USER}


@pytest.mark.parametrize(
    "malformed",
    [
        "kettle",
        {"category": "toaster", "source": USER},
        {"source": USER},
        ["kettle"],
    ],
)
async def test_confirm_with_a_malformed_decision_override_carries_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    malformed: Any,
) -> None:
    """A malformed decision override never raises and is not carried; a re-confirm keeps the old one."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    hub.learning.review.decisions["sig-kettle"] = {"category_override": malformed}

    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    assert hub.devices.record(uuid)["category_override"] == {}

    await hub.devices.async_set_category_override(uuid, "heater")
    await _unconfirm(hass, entry, uuid)
    hub.learning.review.decisions["sig-kettle"]["category_override"] = malformed
    again = await _confirm(hass, hub, "sig-kettle", "Kettle")
    assert again == uuid
    assert hub.devices.record(uuid)["category_override"] == {"category": "heater", "source": USER}


# --- a re-offered device keeps its record's category (OQ13) --------------------


async def test_reoffered_device_keeps_category(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """An un-confirmed device is re-offered as a candidate row showing its record's category (OQ13)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    await hub.devices.async_set_category_override(uuid, "heater")
    await _unconfirm(hass, entry, uuid)
    assert hub.devices.record(uuid)["status"] == "unconfirmed"
    assert ("device", uuid) not in _rows(hub)

    row = _rows(hub)[("candidate", "sig-kettle")]
    assert (row["category"], row["category_source"]) == ("heater", USER)

    # A decision override written on the re-offered row takes precedence.
    await hub.learning.review.async_set_category("sig-kettle", "hob")
    row = _rows(hub)[("candidate", "sig-kettle")]
    assert (row["category"], row["category_source"]) == ("hob", USER)

    # A malformed record override falls back to the artefact category.
    hub.learning.review.decisions["sig-kettle"].pop("category_override")
    hub.devices.record(uuid)["category_override"] = "heater"
    row = _rows(hub)[("candidate", "sig-kettle")]
    assert (row["category"], row["category_source"]) == ("kettle", "llm")



# ===========================================================================
# Task 2: the Share page write through the shared backend (review_actions)
# ===========================================================================


async def _state(hub: Any) -> dict[str, Any]:
    return await hub.share.async_state_view()


def _share_row(state: dict[str, Any], ident: str) -> dict[str, Any]:
    return next(r for r in state["rows"] if r["id"] == ident)


def _share_row_expect(hub: Any, kind: str, ident: str) -> str:
    return _rows(hub)[(kind, ident)]["expect"]


async def test_set_category_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A candidate's category write shows as user and reaches the next bundle (D-12)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    client = await hass_client()

    row = _share_row(await _state(hub), SIG_SWITCHED)
    assert (row["category"], row["category_source"]) == ("unknown", "llm")

    await review_actions.async_set_share_category(
        hub, "candidate", SIG_SWITCHED, "kettle", row["expect"]
    )

    row = _share_row(await _state(hub), SIG_SWITCHED)
    assert (row["category"], row["category_source"]) == ("kettle", USER)
    assert hub.learning.review.decisions[SIG_SWITCHED]["category_override"] == {
        "category": "kettle",
        "source": USER,
    }

    built = await async_build_bundle(hass, entry, client)
    sig = signature(built["bundle"], bundle_refs(hub)[SIG_SWITCHED])
    assert (sig["category"], sig["category_source"]) == ("kettle", USER)


async def test_set_category_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A confirmed device's category write lands on its record and in the bundle (D-12)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    client = await hass_client()

    row = _share_row(await _state(hub), uuid)
    assert row["category_source"] == "llm"
    await review_actions.async_set_share_category(hub, "device", uuid, "heater", row["expect"])

    row = _share_row(await _state(hub), uuid)
    assert (row["category"], row["category_source"]) == ("heater", USER)
    assert hub.devices.record(uuid)["category_override"] == {"category": "heater", "source": USER}

    built = await async_build_bundle(hass, entry, client)
    sig = signature(built["bundle"], bundle_refs(hub)[SIG_DEVICE])
    assert (sig["category"], sig["category_source"]) == ("heater", USER)


async def test_confirm_unchanged_category(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Sending the row's current category flips the source from llm to user, nothing else."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    live = next(c for c in hub.learning.candidates if c["signature_id"] == SIG_SWITCHED)
    live["category"] = "kettle"

    before = _share_row(await _state(hub), SIG_SWITCHED)
    assert (before["category"], before["category_source"]) == ("kettle", "llm")
    await review_actions.async_set_share_category(
        hub, "candidate", SIG_SWITCHED, "kettle", before["expect"]
    )

    after = _share_row(await _state(hub), SIG_SWITCHED)
    assert (after["category"], after["category_source"]) == ("kettle", USER)
    assert {k: v for k, v in after.items() if k != "category_source"} == {
        k: v for k, v in before.items() if k != "category_source"
    }


async def test_invalid_category(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A category outside CATEGORIES, or an unknown kind, raises ValueError and writes nothing (D-11)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    state = await _state(hub)
    cand_expect = _share_row(state, SIG_SWITCHED)["expect"]
    device_expect = _share_row(state, uuid)["expect"]

    with pytest.raises(ValueError):
        await review_actions.async_set_share_category(
            hub, "candidate", SIG_SWITCHED, "toaster", cand_expect
        )
    with pytest.raises(ValueError):
        await review_actions.async_set_share_category(
            hub, "device", uuid, "toaster", device_expect
        )
    with pytest.raises(ValueError):
        await review_actions.async_set_share_category(
            hub, "candidate", SIG_SWITCHED, ["kettle"], cand_expect
        )
    with pytest.raises(ValueError):
        await review_actions.async_set_share_category(
            hub, "plug", SIG_SWITCHED, "kettle", cand_expect
        )

    assert "category_override" not in hub.learning.review.decisions.get(SIG_SWITCHED, {})
    assert hub.devices.record(uuid)["category_override"] == {}


async def test_conflicts(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A vanished, stale or no longer confirmed target conflicts and writes nothing."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    state = await _state(hub)
    wrong = "0" * review_actions.TOKEN_LEN

    # A wrong candidate token and a wrong device token.
    with pytest.raises(review_actions.StaleCandidate):
        await review_actions.async_set_share_category(
            hub, "candidate", SIG_SWITCHED, "kettle", wrong
        )
    with pytest.raises(review_actions.StaleCandidate):
        await review_actions.async_set_share_category(hub, "device", uuid, "heater", wrong)

    # A candidate that is no longer visible (dismissed since the state was read).
    program = _share_row(state, SIG_PROGRAM)
    await review_actions.async_dismiss_candidate(hub, SIG_PROGRAM, expect=program["expect"])
    with pytest.raises(review_actions.CandidateGone):
        await review_actions.async_set_share_category(
            hub, "candidate", SIG_PROGRAM, "washer", program["expect"]
        )

    # A device that is no longer confirmed.
    device_expect = _share_row(state, uuid)["expect"]
    await _unconfirm(hass, entry, uuid)
    with pytest.raises(review_actions.CandidateGone):
        await review_actions.async_set_share_category(
            hub, "device", uuid, "heater", device_expect
        )

    decisions = hub.learning.review.decisions
    for sig in (SIG_SWITCHED, SIG_PROGRAM):
        assert "category_override" not in decisions.get(sig, {})
    assert hub.devices.record(uuid)["category_override"] == {}


async def test_two_writes_no_self_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """The candidate token ignores the category, so tokens read before a write stay valid (D-15)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    state = await _state(hub)
    first = _share_row(state, SIG_SWITCHED)["expect"]
    second = _share_row(state, SIG_PROGRAM)["expect"]

    await review_actions.async_set_share_category(hub, "candidate", SIG_SWITCHED, "kettle", first)
    await review_actions.async_set_share_category(hub, "candidate", SIG_PROGRAM, "washer", second)
    # And the same row again with its old token: its token did not move either.
    await review_actions.async_set_share_category(hub, "candidate", SIG_SWITCHED, "hob", first)

    state = await _state(hub)
    assert _share_row(state, SIG_SWITCHED)["category"] == "hob"
    assert _share_row(state, SIG_PROGRAM)["category"] == "washer"


async def test_stale_category(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A category write after a build makes share state stale category; a rebuild clears it (D-15)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    client = await hass_client()
    await async_build_bundle(hass, entry, client)
    state = await _state(hub)
    assert state["stale"] is None

    row = _share_row(state, SIG_SWITCHED)
    await review_actions.async_set_share_category(
        hub, "candidate", SIG_SWITCHED, "kettle", row["expect"]
    )
    assert (await _state(hub))["stale"] == "category"

    await async_build_bundle(hass, entry, client)
    assert (await _state(hub))["stale"] is None


async def test_rows_unknown_first(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """The Share rows list category unknown first, then by name."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    state = await _state(hub)
    assert [r["name"] for r in state["rows"]] == [NAME_SWITCHED, NAME_PROGRAM, NAME_DEVICE]
    assert {r["category"] for r in state["rows"]} == {"unknown"}

    row = _share_row(state, SIG_SWITCHED)
    await review_actions.async_set_share_category(
        hub, "candidate", SIG_SWITCHED, "kettle", row["expect"]
    )

    state = await _state(hub)
    assert [r["name"] for r in state["rows"]] == [NAME_PROGRAM, NAME_DEVICE, NAME_SWITCHED]
    assert [r["category"] for r in state["rows"]] == ["unknown", "unknown", "kettle"]


async def test_device_change_keeps_the_reoffered_row_current(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A device change after a carried confirm also updates the decision, so un-confirming does not revert it (T-16-27)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    await hub.learning.review.async_set_category("sig-kettle", "kettle")
    uuid = await _confirm(hass, hub, "sig-kettle", "Kettle")
    assert hub.devices.record(uuid)["category_override"]["category"] == "kettle"

    expect = _share_row_expect(hub, "device", uuid)
    await review_actions.async_set_share_category(hub, "device", uuid, "heater", expect)
    assert hub.devices.record(uuid)["category_override"] == {"category": "heater", "source": USER}
    assert hub.learning.review.decisions["sig-kettle"]["category_override"] == {
        "category": "heater",
        "source": USER,
    }

    await _unconfirm(hass, entry, uuid)
    row = _rows(hub)[("candidate", "sig-kettle")]
    assert (row["category"], row["category_source"]) == ("heater", USER)

    # A device with no decision override never gains one from a device write.
    other = await _confirm(hass, hub, "sig-oven", "Oven")
    expect = _share_row_expect(hub, "device", other)
    await review_actions.async_set_share_category(hub, "device", other, "hob", expect)
    assert "category_override" not in hub.learning.review.decisions["sig-oven"]


# ===========================================================================
# The websocket command (powerguesser/share/set_category)
#
# The target key is ``target_id``: ``id`` is the reserved websocket message id,
# so a schema key of that name collides with it (owner decision A, 2026-12-08).
# ===========================================================================

_WS_IDS = itertools.count(1)


async def _ws_set_category(
    ws: Any, kind: str, target_id: str, category: Any, expect: str
) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": next(_WS_IDS),
            "type": "powerguesser/share/set_category",
            "kind": kind,
            "target_id": target_id,
            "category": category,
            "expect": expect,
        }
    )
    return await ws.receive_json()


async def test_ws_set_category_answers_null(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A valid write for a candidate and a device answers null and shows as user (D-12)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    ws = await hass_ws_client(hass)
    state = await _state(hub)

    answer = await _ws_set_category(
        ws, "candidate", SIG_SWITCHED, "kettle", _share_row(state, SIG_SWITCHED)["expect"]
    )
    assert answer["success"] is True and answer["result"] is None, answer
    answer = await _ws_set_category(
        ws, "device", uuid, "heater", _share_row(state, uuid)["expect"]
    )
    assert answer["success"] is True and answer["result"] is None, answer

    state = await _state(hub)
    row = _share_row(state, SIG_SWITCHED)
    assert (row["category"], row["category_source"]) == ("kettle", USER)
    row = _share_row(state, uuid)
    assert (row["category"], row["category_source"]) == ("heater", USER)


async def test_ws_set_category_rejects_foreign_category(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A category outside CATEGORIES (or a non-string) is refused by the schema and writes nothing (D-11)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    expect = _share_row(await _state(hub), SIG_SWITCHED)["expect"]

    for bad in ("toaster", "", 7, None, ["kettle"]):
        answer = await _ws_set_category(ws, "candidate", SIG_SWITCHED, bad, expect)
        assert answer["success"] is False, answer
        assert answer["error"]["code"] == "invalid_format", answer

    answer = await _ws_set_category(ws, "plug", SIG_SWITCHED, "kettle", expect)
    assert answer["success"] is False
    assert answer["error"]["code"] == "invalid_format", answer
    assert "category_override" not in hub.learning.review.decisions.get(SIG_SWITCHED, {})


async def test_ws_set_category_key_is_target_id_not_id(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """The message ``id`` stays the websocket message id; the target travels as ``target_id``."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    expect = _share_row(await _state(hub), SIG_SWITCHED)["expect"]

    msg_id = next(_WS_IDS)
    await ws.send_json(
        {
            "id": msg_id,
            "type": "powerguesser/share/set_category",
            "kind": "candidate",
            "target_id": SIG_SWITCHED,
            "category": "kettle",
            "expect": expect,
        }
    )
    answer = await ws.receive_json()
    assert answer["id"] == msg_id and answer["success"] is True, answer

    # A message without ``target_id`` is refused by the schema and writes nothing.
    await ws.send_json(
        {
            "id": next(_WS_IDS),
            "type": "powerguesser/share/set_category",
            "kind": "candidate",
            "category": "hob",
            "expect": expect,
        }
    )
    answer = await ws.receive_json()
    assert answer["success"] is False
    assert answer["error"]["code"] == "invalid_format", answer
    assert (_share_row(await _state(hub), SIG_SWITCHED))["category"] == "kettle"


async def test_ws_set_category_conflicts(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A stale token, a dismissed candidate and an unconfirmed device answer conflict and write nothing."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    ws = await hass_ws_client(hass)
    state = await _state(hub)
    wrong = "0" * review_actions.TOKEN_LEN

    answer = await _ws_set_category(ws, "candidate", SIG_SWITCHED, "kettle", wrong)
    assert answer["success"] is False and answer["error"]["code"] == "conflict", answer
    answer = await _ws_set_category(ws, "device", uuid, "heater", wrong)
    assert answer["success"] is False and answer["error"]["code"] == "conflict", answer

    program = _share_row(state, SIG_PROGRAM)
    await review_actions.async_dismiss_candidate(hub, SIG_PROGRAM, expect=program["expect"])
    answer = await _ws_set_category(ws, "candidate", SIG_PROGRAM, "washer", program["expect"])
    assert answer["success"] is False and answer["error"]["code"] == "conflict", answer

    device_expect = _share_row(state, uuid)["expect"]
    await _unconfirm(hass, entry, uuid)
    answer = await _ws_set_category(ws, "device", uuid, "heater", device_expect)
    assert answer["success"] is False and answer["error"]["code"] == "conflict", answer

    decisions = hub.learning.review.decisions
    for sig in (SIG_SWITCHED, SIG_PROGRAM):
        assert "category_override" not in decisions.get(sig, {})
    assert hub.devices.record(uuid)["category_override"] == {}


async def test_ws_set_category_refuses_non_admin(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A read-only connection is refused and nothing is written (T-16-25)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    expect = _share_row(await _state(hub), SIG_SWITCHED)["expect"]
    client = await hass_ws_client(hass, hass_read_only_access_token)

    answer = await _ws_set_category(client, "candidate", SIG_SWITCHED, "kettle", expect)
    assert answer["success"] is False
    assert answer["error"]["code"] == "unauthorized", answer
    assert "category_override" not in hub.learning.review.decisions.get(SIG_SWITCHED, {})
