"""Options-flow proposal accept/discard and occurrence dismissal (D-03, D-13; PROP-01, DISM-01/04/05).

Plan 13-06 Task 1: the options-flow device menu accepts and discards a pending
update through ``review_actions`` with the ``proposed_at`` stale guard, so the
options flow and the panel share one implementation and can never disagree.

Plan 13-06 Task 2: the candidate and device menus dismiss or restore single
runs through ``review_actions``, with the plug-labelled confirmation (D-22) and
the D-23 capture-preview exception; a vanished run is refused with ``run_gone``
and a vanished target with ``candidate_gone``.
"""

from __future__ import annotations

import copy
from typing import Any

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from tests.conftest import (
    async_confirm_candidate,
    async_open_options_step,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)


def _now_ms() -> int:
    """The current wall-clock in epoch milliseconds (tombstones are age-pruned)."""
    return int(dt_util.utcnow().timestamp() * 1000)


def _ready_evidence(starts: list[int], *, dur_s: float = 600.0) -> dict[str, Any]:
    """A current-version (ready) evidence dict with the given occurrence starts."""
    ordered = sorted(starts, reverse=True)
    return {
        "v": EVIDENCE_VERSION,
        "n_runs": len(ordered),
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": min(ordered) if ordered else 0,
        "last_ms": max(ordered) if ordered else 0,
        "window": {"observed_days": 3, "n_days": 3},
        "occurrences": [
            {
                "start_ms": start,
                "dur_s": dur_s,
                "step_w": 2000.0,
                "energy_wh": 60.0,
            }
            for start in ordered
        ],
        "rhythm": None,
        "profile": None,
        "hints": [],
    }


def _capture_record(
    capture_id: str, kind: str, ident: str, rise_ms: int, *, dur_s: float = 600.0
) -> dict[str, Any]:
    """A done capture record resolving to a target, with a snapped pair."""
    return {
        "capture_id": capture_id,
        "mode": "window",
        "state": "done",
        "target_kind": kind,
        "target_id": ident,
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
            "verdict": "clean",
            "rise_ms": rise_ms,
            "fall_ms": rise_ms + int(dur_s * 1000),
            "step_w": 2000.0,
            "dur_s": dur_s,
            "energy_wh": 60.0,
            "grid_s": 30,
        },
        "features": None,
        "trace": None,
        "holdout_excluded": False,
        "holdout_window_ms": [rise_ms, rise_ms + 600_000],
        "replay": None,
    }


def _session_spans(
    kind: str, ident: str, start_ms: int, end_ms: int | None, *, session_id: str = "sess-1"
) -> dict[str, Any]:
    """A plug-session record covering an explicit span, for a target."""
    return {
        "session_id": session_id,
        "plug_entity_id": "sensor.plug_power",
        "target_kind": kind,
        "target_id": ident,
        "start_ts": dt_util.utc_from_timestamp(start_ms / 1000).isoformat(),
        "end_ts": (
            dt_util.utc_from_timestamp(end_ms / 1000).isoformat()
            if end_ms is not None
            else None
        ),
        "planned_end_ts": None,
        "end_reason": None,
    }


async def _setup(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> Any:
    """Seed candidates, set up the entry and return it."""
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    seed_candidates(hass_storage, candidates, True)
    entry = await async_setup_via_flow(hass)
    await hass.async_block_till_done()
    return entry


def _live_candidate(hub: Any, sig: str) -> dict[str, Any]:
    return next(c for c in hub.learning.candidates if c["signature_id"] == sig)


async def _open_candidate_menu(hass: HomeAssistant, entry: Any, sig: str) -> dict[str, Any]:
    """Open Review and pick a candidate entry; returns the candidate menu result."""
    res_review = await async_open_options_step(hass, entry, "review")
    assert res_review["type"] is FlowResultType.FORM, res_review
    return await hass.config_entries.options.async_configure(
        res_review["flow_id"], {"candidate": sig}
    )


async def _open_device_menu(hass: HomeAssistant, entry: Any, uuid: str) -> dict[str, Any]:
    """Open Review and pick the device entry; returns the device menu result."""
    res_review = await async_open_options_step(hass, entry, "review")
    assert res_review["type"] is FlowResultType.FORM, res_review
    return await hass.config_entries.options.async_configure(
        res_review["flow_id"], {"candidate": f"device_{uuid}"}
    )


async def _pick_menu(hass: HomeAssistant, res: dict[str, Any], step_id: str) -> dict[str, Any]:
    return await hass.config_entries.options.async_configure(
        res["flow_id"], {"next_step_id": step_id}
    )


def _run_keys(res: dict[str, Any]) -> list[str]:
    """The option values of a runs form."""
    schema = res["data_schema"].schema
    selector_obj = schema["run"]
    return [option["value"] for option in selector_obj.config["options"]]


# ---------------------------------------------------------------------------
# Task 1: Accept / Discard through the shared backend (PROP-01, D-03)
# ---------------------------------------------------------------------------


async def _confirm_one_device(hass: HomeAssistant, entry: Any, sig: str, name: str) -> str:
    """Confirm a candidate and return the device uuid."""
    await async_confirm_candidate(hass, entry, sig, name)
    return entry.runtime_data.devices.device_for_signature(sig)


async def _set_proposal(entry: Any, uuid: str, proposed_at: str) -> None:
    devices = entry.runtime_data.devices
    rec = devices.record(uuid)
    await devices.async_set_proposal(
        uuid,
        copy.deepcopy(rec["versions"][0]["artefact"]),
        run_id="run-x",
        proposed_at=proposed_at,
        trained_at=proposed_at,
    )


async def test_device_menu_offers_accept_and_discard_only_with_a_proposal(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The device menu lists accept_update and discard_update only while a proposal is pending."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")

    res_dev = await _open_device_menu(hass, entry, uuid)
    assert res_dev["type"] is FlowResultType.MENU, res_dev
    assert "accept_update" not in res_dev["menu_options"]
    assert "discard_update" not in res_dev["menu_options"]

    await _set_proposal(entry, uuid, "2026-11-19T00:00:00Z")
    res_dev = await _open_device_menu(hass, entry, uuid)
    assert "accept_update" in res_dev["menu_options"]
    assert "discard_update" in res_dev["menu_options"]


async def test_accept_update_through_options_flow_returns_to_review(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Accept applies the proposal as version n+1 and returns to the review step."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    await _set_proposal(entry, uuid, "2026-11-19T00:00:00Z")

    res_dev = await _open_device_menu(hass, entry, uuid)
    res_review = await _pick_menu(hass, res_dev, "accept_update")
    assert res_review["type"] is FlowResultType.FORM, res_review
    assert res_review["step_id"] == "review"

    rec = entry.runtime_data.devices.record(uuid)
    assert rec["active_v"] == 2
    assert [v["v"] for v in rec["versions"]] == [1, 2]
    assert rec["pending_proposal"] is None


async def test_discard_update_through_options_flow_keeps_versions(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Discard clears the proposal, keeps every version and returns to the review step."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    await _set_proposal(entry, uuid, "2026-11-19T00:00:00Z")

    res_dev = await _open_device_menu(hass, entry, uuid)
    res_review = await _pick_menu(hass, res_dev, "discard_update")
    assert res_review["type"] is FlowResultType.FORM, res_review
    assert res_review["step_id"] == "review"

    rec = entry.runtime_data.devices.record(uuid)
    assert rec["pending_proposal"] is None
    assert [v["v"] for v in rec["versions"]] == [1]
    assert rec["active_v"] == 1


async def test_accept_update_stale_after_replacement_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A proposal replaced after the menu was shown is refused with proposal_stale (T-13-23)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    await _set_proposal(entry, uuid, "2026-11-19T00:00:00Z")

    res_dev = await _open_device_menu(hass, entry, uuid)
    # A newer proposal replaces the remembered one.
    await _set_proposal(entry, uuid, "2026-11-20T00:00:00Z")
    res_review = await _pick_menu(hass, res_dev, "accept_update")
    assert res_review["type"] is FlowResultType.FORM, res_review
    assert res_review["step_id"] == "review"
    assert res_review["errors"] == {"base": "proposal_stale"}

    rec = entry.runtime_data.devices.record(uuid)
    assert [v["v"] for v in rec["versions"]] == [1]
    assert rec["pending_proposal"] is not None


async def test_discard_update_stale_after_replacement_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Discard refuses a replaced proposal with proposal_stale and applies nothing."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    await _set_proposal(entry, uuid, "2026-11-19T00:00:00Z")

    res_dev = await _open_device_menu(hass, entry, uuid)
    await _set_proposal(entry, uuid, "2026-11-20T00:00:00Z")
    res_review = await _pick_menu(hass, res_dev, "discard_update")
    assert res_review["step_id"] == "review"
    assert res_review["errors"] == {"base": "proposal_stale"}

    rec = entry.runtime_data.devices.record(uuid)
    assert rec["pending_proposal"] is not None


async def test_accept_update_without_remembered_expect_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A flow with no remembered proposed_at passes "" and is refused as stale (no unguarded path)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    await _set_proposal(entry, uuid, "2026-11-19T00:00:00Z")

    res_dev = await _open_device_menu(hass, entry, uuid)
    flow = hass.config_entries.options._progress[res_dev["flow_id"]]
    assert flow._proposal_expect == "2026-11-19T00:00:00Z"
    flow._proposal_expect = None

    res_review = await _pick_menu(hass, res_dev, "accept_update")
    assert res_review["step_id"] == "review"
    assert res_review["errors"] == {"base": "proposal_stale"}
    rec = entry.runtime_data.devices.record(uuid)
    assert [v["v"] for v in rec["versions"]] == [1]


# ---------------------------------------------------------------------------
# Task 2: run selector, Dismiss / Restore, plug-labelled confirm (D-13, D-10)
# ---------------------------------------------------------------------------


async def test_runs_not_offered_without_a_current_or_dismissed_run(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The candidate menu offers runs only for ready evidence with a run (D-13)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data

    # No evidence yet: pending.
    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    assert "runs" not in res_cand["menu_options"]

    # Ready evidence with no run and no dismissal.
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([])
    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    assert "runs" not in res_cand["menu_options"]

    # Ready evidence with a run: offered.
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([_now_ms()])
    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    assert "runs" in res_cand["menu_options"]


async def test_dismiss_and_restore_a_run_through_the_options_flow(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Dismiss removes the run and returns to the runs step; the dismissed row restores it."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([base, other])

    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    assert res_runs["type"] is FlowResultType.FORM, res_runs
    assert res_runs["step_id"] == "runs"
    assert set(_run_keys(res_runs)) == {f"r:{base}", f"r:{other}"}

    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    assert res_action["type"] is FlowResultType.MENU, res_action
    assert res_action["step_id"] == "run_action"
    assert res_action["menu_options"] == ["dismiss_run"]

    res_after = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_after["type"] is FlowResultType.FORM, res_after
    assert res_after["step_id"] == "runs"
    keys = _run_keys(res_after)
    assert f"r:{base}" not in keys
    dismissed_key = next(key for key in keys if key.startswith("d:"))
    assert isinstance(hub.dismissals.records(), list) and len(hub.dismissals.records()) == 1

    # Restore the dismissed row.
    res_action2 = await hass.config_entries.options.async_configure(
        res_after["flow_id"], {"run": dismissed_key}
    )
    assert res_action2["menu_options"] == ["restore_run"]
    res_back = await _pick_menu(hass, res_action2, "restore_run")
    assert res_back["step_id"] == "runs"
    assert set(_run_keys(res_back)) == {f"r:{base}", f"r:{other}"}
    assert hub.dismissals.records() == []


async def test_dismissing_the_last_run_keeps_the_runs_step_for_a_learned_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing the only learned run still shows the runs step with the run restorable."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([base])

    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    res_after = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_after["type"] is FlowResultType.FORM, res_after
    assert res_after["step_id"] == "runs"
    assert any(key.startswith("d:") for key in _run_keys(res_after))


async def test_run_gone_when_evidence_recomputed_between_selection_and_action(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A run no longer in the recomputed evidence is refused with run_gone on the selector."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    live = _live_candidate(hub, "sig-a")
    live["evidence"] = _ready_evidence([base, other])

    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    # The evidence is replaced by a recomputed entry without the picked start.
    live["evidence"] = _ready_evidence([other, other - 3_600_000])

    res_after = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_after["type"] is FlowResultType.FORM, res_after
    assert res_after["step_id"] == "runs"
    assert res_after["errors"] == {"base": "run_gone"}
    assert hub.dismissals.records() == []


async def test_candidate_gone_when_target_dismissed_between_selection_and_action(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A target dismissed as a whole returns to review with candidate_gone (D-13)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([base])

    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    # The candidate is dismissed as a whole.
    await hub.learning.async_record_decision("dismiss", "sig-a")

    res_review = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_review["type"] is FlowResultType.FORM, res_review
    assert res_review["step_id"] == "review"
    assert res_review["errors"] == {"base": "candidate_gone"}
    assert hub.dismissals.records() == []


async def test_plug_labelled_run_needs_the_confirm_step(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A plug-labelled run opens the confirm step; without the flag nothing is stored (DISM-05)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([base])
    hub.captures._records.append(_capture_record("cap-a", "candidate", "sig-a", base))
    hub.learning.review._sessions.append(
        _session_spans("candidate", "sig-a", base - 60_000, base + 700_000)
    )

    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    res_confirm = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_confirm["type"] is FlowResultType.FORM, res_confirm
    assert res_confirm["step_id"] == "dismiss_run_confirm"

    # Unticked: nothing stored, the step is shown again.
    res_again = await hass.config_entries.options.async_configure(
        res_confirm["flow_id"], {"confirm_plug_run": False}
    )
    assert res_again["step_id"] == "dismiss_run_confirm"
    assert hub.dismissals.records() == []

    # Ticked: the run is dismissed.
    res_after = await hass.config_entries.options.async_configure(
        res_again["flow_id"], {"confirm_plug_run": True}
    )
    assert res_after["step_id"] == "runs"
    assert len(hub.dismissals.records()) == 1


async def test_cross_target_plug_labelled_run_needs_the_confirm_step(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A detected run overlapping another target's plug-labelled capture is gated too (D-22)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    _live_candidate(hub, "sig-a")["evidence"] = _ready_evidence([base])
    uuid_b = await _confirm_one_device(hass, entry, "sig-b", "B")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([])
    hub.captures._records.append(_capture_record("cap-b", "device", uuid_b, base))
    hub.learning.review._sessions.append(
        _session_spans("device", uuid_b, base - 60_000, base + 700_000)
    )

    res_cand = await _open_candidate_menu(hass, entry, "sig-a")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    res_confirm = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_confirm["step_id"] == "dismiss_run_confirm"

    res_again = await hass.config_entries.options.async_configure(
        res_confirm["flow_id"], {"confirm_plug_run": False}
    )
    assert res_again["step_id"] == "dismiss_run_confirm"
    assert hub.dismissals.records() == []


async def test_d23_dismissing_the_last_run_of_a_capture_preview_returns_to_review(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing the only run of a capture preview returns to review with no error (D-23).

    The global "leaves the Review list" half is Plan 07's ``_active_records``
    (wave 5); this plan's flow returns to the review step instead of the runs
    step, where an options-flow user has no Undo (the panel's 10 s Undo is the
    only restore path).
    """
    cand = make_switched_candidate("cap-x", "Kettle")
    cand["origin"] = "capture"
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    _live_candidate(hub, "cap-x")["evidence"] = _ready_evidence([base])

    res_cand = await _open_candidate_menu(hass, entry, "cap-x")
    res_runs = await _pick_menu(hass, res_cand, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    res_after = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_after["type"] is FlowResultType.FORM, res_after
    assert res_after["step_id"] == "review"
    assert not res_after.get("errors")
    assert len(hub.dismissals.records()) == 1


async def test_dismiss_and_restore_a_run_of_a_confirmed_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The device menu dismisses and restores a run through the same backend (D-13)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    hub.learning._device_evidence[uuid] = _ready_evidence([base, other])

    res_dev = await _open_device_menu(hass, entry, uuid)
    assert "runs" in res_dev["menu_options"]
    res_runs = await _pick_menu(hass, res_dev, "runs")
    assert set(_run_keys(res_runs)) == {f"r:{base}", f"r:{other}"}

    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )
    res_after = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_after["type"] is FlowResultType.FORM, res_after
    assert res_after["step_id"] == "runs"
    assert f"r:{base}" not in _run_keys(res_after)
    assert len(hub.dismissals.records()) == 1


async def test_device_run_change_with_unready_evidence_returns_to_device_menu(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: Any,
) -> None:
    """IN-01: a device-target run change with unready evidence returns to the device menu.

    The device still exists; only its evidence stopped being ready, so the flow
    must return to the device menu (which re-reads it), never the candidate Review
    list.
    """
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    hub.learning._device_evidence[uuid] = _ready_evidence([base, other])

    res_dev = await _open_device_menu(hass, entry, uuid)
    res_runs = await _pick_menu(hass, res_dev, "runs")
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": f"r:{base}"}
    )

    # The change lands, but the device's evidence is no longer ready when the
    # flow re-resolves it in _after_run_change.
    async def _stale_dismiss(hub_: Any, kind: str, ident: str, start_ms: int, **kwargs: Any) -> dict[str, Any]:
        hub_.learning._device_evidence[uuid] = {}
        return {"id": "x", "below_min": None}

    monkeypatch.setattr(review_actions, "async_dismiss_occurrence", _stale_dismiss)
    res_after = await _pick_menu(hass, res_action, "dismiss_run")
    assert res_after["type"] is FlowResultType.MENU, res_after
    assert res_after["step_id"] == "device"


async def test_device_restore_with_unready_evidence_returns_to_device_menu(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """IN-01: a device-target restore that leaves unready evidence returns to the device menu."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    uuid = await _confirm_one_device(hass, entry, "sig-a", "A")
    hub.learning._device_evidence[uuid] = _ready_evidence([base, other])
    # A dismissed row of this device, so the runs step offers a Restore.
    await hub.dismissals.async_add(
        {
            "start_ms": other,
            "dur_s": 600.0,
            "step_ms": 30_000,
            "capture_ids": [],
            "owner": {"kind": "device", "id": uuid},
        }
    )

    res_dev = await _open_device_menu(hass, entry, uuid)
    res_runs = await _pick_menu(hass, res_dev, "runs")
    dismissed_key = next(
        key for key in _run_keys(res_runs) if key.startswith("d:")
    )
    res_action = await hass.config_entries.options.async_configure(
        res_runs["flow_id"], {"run": dismissed_key}
    )
    assert res_action["menu_options"] == ["restore_run"]

    # The evidence goes pending between the runs list and the restore resolving.
    hub.learning._device_evidence[uuid] = {}
    res_after = await _pick_menu(hass, res_action, "restore_run")
    assert res_after["type"] is FlowResultType.MENU, res_after
    assert res_after["step_id"] == "device"
