"""Options-flow merge, undo and rollback steps and their copy (Plan 14-04).

Task 3 pins the S31 copy and the device-merge step id: the device merge form is
its own step (``device_merge``) carrying the S31 merge copy, the
candidate-to-candidate form (``merge``) keeps only its candidate sentences, the
device menu offers ``undo_merge`` only while the merge is undoable, the rollback
step excludes a rolled-back merge version, the ``{merge_pending}`` line renders
with a leading blank line, a merge proposal's ``{proposal}`` block starts with
the S31 merge-preview line, and ``strings.json`` equals ``translations/en.json``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.powerguesser import review_actions
from tests.conftest import (
    async_open_options_step,
    make_switched_candidate,
)
from tests.ha.test_merge_outcomes import _install_refit
from tests.ha.test_merge_undo import (
    _accept_a_merge,
    _gated_verdict,
    _setup_confirmed_kettle,
    _start_marker_merge,
)

_REPO = Path(__file__).resolve().parents[2]


def _plain(text: Any) -> str:
    """Strip the backslash markdown escaping for a readable assertion."""
    return str(text).replace("\\", "")


async def _open_device_menu(hass: HomeAssistant, entry: Any, uuid: str) -> dict[str, Any]:
    res_review = await async_open_options_step(hass, entry, "review")
    assert res_review["type"] is FlowResultType.FORM
    return await hass.config_entries.options.async_configure(
        res_review["flow_id"], {"candidate": f"device_{uuid}"}
    )


async def _propose_a_merge(
    hass: HomeAssistant,
    entry: Any,
    monkeypatch: pytest.MonkeyPatch,
    source_sigs: list[str],
    *,
    target_sig: str = "sig-kettle-2k",
) -> str:
    """Start a marker merge and run the gated refit so a merge PROPOSAL is pending."""
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature(target_sig)
    assert uuid is not None
    await _start_marker_merge(sup, uuid, target_sig, source_sigs, monkeypatch)
    _install_refit(monkeypatch, _gated_verdict())
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    assert devices.record(uuid)["pending_proposal"] is not None
    return uuid


# --- menu gating ------------------------------------------------------------


async def test_menu_offers_undo_merge_only_when_available(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The device menu offers undo_merge only while the merge is undoable."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")

    menu = await _open_device_menu(hass, entry, uuid)
    assert menu["type"] is FlowResultType.MENU
    assert "undo_merge" not in menu["menu_options"]
    assert "rollback" not in menu["menu_options"]  # one version only

    await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    menu = await _open_device_menu(hass, entry, uuid)
    assert "undo_merge" in menu["menu_options"]
    assert "rollback" in menu["menu_options"]


async def test_rollback_not_offered_after_an_undo_leaves_no_selectable_version(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Review L423@3fab1ca: no rollback entry once the only other version is a rolled-back merge."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    assert len(devices.record(uuid)["versions"]) == merge_v  # two versions

    await sup.async_undo_merge(uuid)
    await hass.async_block_till_done()

    menu = await _open_device_menu(hass, entry, uuid)
    # Two stored versions, but the only non-active one is the rolled-back merge.
    assert len(devices.record(uuid)["versions"]) == 2
    assert "rollback" not in menu["menu_options"]
    assert "undo_merge" not in menu["menu_options"]


# --- undo step --------------------------------------------------------------


async def test_undo_merge_step_undoes_and_returns_to_review(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The undo_merge step names the merged candidates and undoes on submit."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    res_dev = await _open_device_menu(hass, entry, uuid)
    form = await hass.config_entries.options.async_configure(
        res_dev["flow_id"], {"next_step_id": "undo_merge"}
    )
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"] == "undo_merge"
    assert _plain(form["description_placeholders"]["merged"]) == "Cand A"

    after = await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert after["type"] is FlowResultType.FORM
    assert after["step_id"] == "review"
    assert devices.record(uuid)["active_v"] == merge_v - 1
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"


async def test_undo_merge_step_maps_blocked_and_stale(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A blocked undo shows merge_undo_blocked; a stale one shows merge_stale."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    res_dev = await _open_device_menu(hass, entry, uuid)
    form = await hass.config_entries.options.async_configure(
        res_dev["flow_id"], {"next_step_id": "undo_merge"}
    )
    assert form["step_id"] == "undo_merge"

    monkeypatch.setattr(
        review_actions,
        "async_undo_merge",
        AsyncMock(side_effect=review_actions.MergeUndoBlocked()),
    )
    blocked = await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert blocked["type"] is FlowResultType.FORM
    assert blocked["errors"]["base"] == "merge_undo_blocked"

    monkeypatch.setattr(
        review_actions,
        "async_undo_merge",
        AsyncMock(side_effect=review_actions.ProposalStale("x")),
    )
    stale = await hass.config_entries.options.async_configure(form["flow_id"], {})
    assert stale["errors"]["base"] == "merge_stale"


# --- rollback step ----------------------------------------------------------


async def test_rollback_excludes_rolled_back_merge_version_and_undoes_implicitly(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rollback past an un-rolled merge undoes it; a rolled-back merge is not selectable."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    # A newer, non-merge version on top of the merge.
    devices.record(uuid)["pending_proposal"] = {
        "artefact": make_switched_candidate("sig-kettle-2k", "Kettle"),
        "run_id": "run-2",
        "proposed_at": "2026-12-02T00:00:00+00:00",
        "trained_at": "2026-12-02T00:00:00+00:00",
        "scores": {},
    }
    top_v = await devices.async_accept_proposal(uuid)
    await hass.async_block_till_done()

    res_dev = await _open_device_menu(hass, entry, uuid)
    form = await hass.config_entries.options.async_configure(
        res_dev["flow_id"], {"next_step_id": "rollback"}
    )
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"] == "rollback"
    values = [
        o["value"] for o in form["data_schema"].schema["version"].config["options"]
    ]
    assert str(merge_v) in values  # the un-rolled merge version is selectable
    assert _plain(form["description_placeholders"]["merge_note"]).startswith(
        "\n\nRestoring the version from before an accepted merge"
    )

    after = await hass.config_entries.options.async_configure(
        form["flow_id"], {"version": "1"}
    )
    assert after["type"] is FlowResultType.FORM
    assert after["step_id"] == "review"
    rec = devices.record(uuid)
    assert rec["active_v"] == 1
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"
    version = next(v for v in rec["versions"] if v["v"] == merge_v)
    assert version["merge"]["rolled_back_at"] is not None

    # The rolled-back merge version is excluded from a later rollback step.
    menu = await _open_device_menu(hass, entry, uuid)
    form2 = await hass.config_entries.options.async_configure(
        menu["flow_id"], {"next_step_id": "rollback"}
    )
    values2 = [
        o["value"] for o in form2["data_schema"].schema["version"].config["options"]
    ]
    assert str(merge_v) not in values2
    assert str(top_v) in values2
    assert _plain(form2["description_placeholders"]["merge_note"]) == ""


# --- step ids and copy ------------------------------------------------------


async def test_device_merge_form_is_its_own_step_with_s31_text(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The device merge form has its own step id; the change lives in strings.json."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")

    res_dev = await _open_device_menu(hass, entry, uuid)
    form = await hass.config_entries.options.async_configure(
        res_dev["flow_id"], {"next_step_id": "merge"}
    )
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"] == "device_merge"

    strings = json.loads(
        (_REPO / "custom_components/powerguesser/strings.json").read_text("utf-8")
    )
    dev_desc = strings["options"]["step"]["device_merge"]["description"]
    assert dev_desc.startswith("Pick candidates or other confirmed devices to merge into {candidate}.")
    assert strings["options"]["step"]["device_merge"]["title"] == "Merge candidates"
    assert "at least as good" not in dev_desc


async def test_candidate_merge_form_keeps_three_sentences(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The candidate merge form keeps step id merge and its candidate-only sentences."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [
            make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0),
            make_switched_candidate("sig-cand-b", "Cand B", rise_w=2200.0),
        ],
    )
    res_review = await async_open_options_step(hass, entry, "review")
    res_cand = await hass.config_entries.options.async_configure(
        res_review["flow_id"], {"candidate": "sig-cand-a"}
    )
    assert res_cand["type"] is FlowResultType.MENU
    form = await hass.config_entries.options.async_configure(
        res_cand["flow_id"], {"next_step_id": "merge"}
    )
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"] == "merge"

    strings = json.loads(
        (_REPO / "custom_components/powerguesser/strings.json").read_text("utf-8")
    )
    cand_desc = strings["options"]["step"]["merge"]["description"]
    assert cand_desc == (
        "The selected candidates are combined into {candidate}. They will no "
        "longer be listed, and later learning runs map them to this candidate. "
        "The shares and scores shown update at the next learning run."
    )
    assert "at least as good" not in cand_desc
    assert "confirmed device is retired" not in cand_desc


async def test_merge_pending_line_renders_and_disappears_with_a_proposal(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S31 {merge_pending}: shown with a leading blank line while a marker exists and no proposal."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")

    # A marker with no proposal pending: the line is shown.
    await _start_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    menu = await _open_device_menu(hass, entry, uuid)
    merge_pending = menu["description_placeholders"]["merge_pending"]
    assert merge_pending.startswith("\n\n")
    assert _plain(merge_pending) == (
        "\n\nMerge pending: Cand A. A refit is running; the result appears as a "
        "proposed update."
    )

    # Once the refit produces a merge proposal, the line disappears.
    _install_refit(monkeypatch, _gated_verdict())
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    menu = await _open_device_menu(hass, entry, uuid)
    assert menu["description_placeholders"]["merge_pending"] == ""


async def test_merge_proposal_block_starts_with_merge_preview(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S31 {proposal}: a merge proposal's block starts with the merge-preview line."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    uuid = await _propose_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    menu = await _open_device_menu(hass, entry, uuid)
    proposal = menu["description_placeholders"]["proposal"]
    assert proposal.startswith("\n\n")
    plain = _plain(proposal)
    assert plain.startswith("\n\nMerge preview: 1 run added")
    assert "already counted" in plain
    assert "current runs" in plain
    assert "from a learning run" not in plain
    assert "Validation-day score" in plain


def test_strings_json_equals_en_translations() -> None:
    """strings.json and translations/en.json stay byte-identical (S31 contract)."""
    strings = (_REPO / "custom_components/powerguesser/strings.json").read_bytes()
    en = (_REPO / "custom_components/powerguesser/translations/en.json").read_bytes()
    assert strings == en
