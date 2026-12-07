"""Read-model contract for the Phase 14 merge surfaces (Plan 14-05; MRG-01/04/05/07).

The device and review payloads carry every merge state the panel renders: the S28
preview on a merge proposal (D-11, Phase 13 D-25), the pending and undo states and
the entry lists on the device (D-09, D-15), and the outcome, targets and hidden
count on Review (D-02). This module pins the field names against
``frontend/src/lib/api.ts`` (the client half of the contract Plan 14-06 wrote), the
value shapes for each state and the bounded, NaN-safe candidate list; the import
direction (panel_api imports panel_views, never the reverse) is a regression guard
for the circular-import finding (review L453@3fab1ca).
"""

from collections.abc import Mapping
import copy
from datetime import datetime
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_views, review_actions
from tests.conftest import (
    async_confirm_candidate,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)

PROPOSED_AT = "2026-11-19T00:00:00+00:00"
TRAINED_AT = "2026-11-18T00:00:00+00:00"
MERGE_ACCEPTED_AT = "2026-11-20T00:00:00+00:00"

# DeviceProposal: the Phase 13 fields plus the Phase 14 merge preview fields (D-11).
PROPOSAL_KEYS = {
    "source",
    "proposed_at",
    "proposed_at_ms",
    "trained_at_ms",
    "active_S",
    "proposed_S",
    "basis",
    "capture_ids_n",
    "added_first_ms",
    "added_last_ms",
    "n_already_counted",
    "kept_x",
    "kept_y",
    "fit_cutoff_ms",
    "holdout_days",
    "plug_link_at_risk",
    "multimodal",
    "merged_names",
    "n_added_runs",
}
MERGE_PROPOSAL_KEYS = {
    "added_first_ms",
    "added_last_ms",
    "n_already_counted",
    "kept_x",
    "kept_y",
    "fit_cutoff_ms",
    "holdout_days",
    "plug_link_at_risk",
    "multimodal",
    "merged_names",
    "n_added_runs",
}

ADED_FIRST_MS = 1_700_000_000_000
ADDED_LAST_MS = 1_700_100_000_000
FIT_CUTOFF_MS = 1_699_000_000_000


def _next_id() -> Any:
    i = 0
    while True:
        i += 1
        yield i


# The websocket client requires strictly increasing ids per connection.
_IDS = _next_id()


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


def _ms(iso: str) -> int:
    return int(round(datetime.fromisoformat(iso).timestamp() * 1000))


async def _setup_confirmed(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    candidates: list[dict[str, Any]],
    confirm: list[str] | None = None,
) -> Any:
    """Seed candidates, set up the entry and confirm the named ones."""
    seed_candidates(hass_storage, candidates)
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    await hass.async_block_till_done()
    names = confirm if confirm is not None else [str(c["signature_id"]) for c in candidates]
    for cand in candidates:
        if str(cand["signature_id"]) in names:
            await async_confirm_candidate(
                hass, entry, str(cand["signature_id"]), str(cand["label"])
            )
    await hass.async_block_till_done()
    return entry


def _merge_payload(**over: Any) -> dict[str, Any]:
    """A merge payload in the shape ``_async_run_refit`` stores on the proposal."""
    payload: dict[str, Any] = {
        "merge_id": "m1",
        "base_v": 1,
        "sources": ["sig-other"],
        "names": ["Other"],
        "fit_runs": [],
        "step_ms": 30_000,
        "n_added": 12,
        "n_already_counted": 3,
        "added_first_ms": ADED_FIRST_MS,
        "added_last_ms": ADDED_LAST_MS,
        "fit_cutoff_ms": FIT_CUTOFF_MS,
        "holdout_days": 7,
        "ab": {
            "current_S": 0.81,
            "new_S": 0.8178,
            "current_conflict_wh": 0.0,
            "new_conflict_wh": 0.0,
        },
        "kept_x": 40,
        "kept_y": 50,
        "multimodal": True,
        "plug_link_at_risk": False,
    }
    payload.update(over)
    return payload


async def _set_merge_proposal(
    devices: Any, uuid: str, **over: Any
) -> None:
    """Store a merge proposal on the device (a proposal_gate + the merge payload)."""
    art = copy.deepcopy(devices.record(uuid)["versions"][0]["artefact"])
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": 0.9,
        "active_S": 0.9,
        "basis": "learning_split_val",
    }
    await devices.async_set_proposal(
        uuid,
        art,
        run_id="run-merge",
        proposed_at=PROPOSED_AT,
        trained_at=TRAINED_AT,
        source="merge",
        merge=_merge_payload(**over),
    )


async def _set_learning_proposal(devices: Any, uuid: str) -> None:
    """Store a learning proposal with a proposal_gate and no merge payload."""
    art = copy.deepcopy(devices.record(uuid)["versions"][0]["artefact"])
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": 0.8178,
        "active_S": 0.81,
        "basis": "learning_split_val",
    }
    await devices.async_set_proposal(
        uuid,
        art,
        run_id="run-1",
        proposed_at=PROPOSED_AT,
        trained_at=TRAINED_AT,
    )


async def _detail(ws: Any, uuid: str) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
    assert answer["success"], answer
    return answer["result"]


async def _device_rows(ws: Any) -> list[dict[str, Any]]:
    answer = await _send(ws, {"type": "powerguesser/devices/list"})
    assert answer["success"], answer
    return answer["result"]["devices"]


async def test_merge_proposal_read_model(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A merge proposal carries every S28 preview figure from the stored merge payload (D-11)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle", train_share=0.05),
            make_switched_candidate("sig-other", "Other", train_share=0.03),
        ],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_merge_proposal(devices, uuid)

    ws = await hass_ws_client(hass)
    proposal = (await _detail(ws, uuid))["proposal"]
    assert set(proposal) == PROPOSAL_KEYS
    assert proposal["source"] == "merge"
    assert proposal["basis"] == "merge_holdout"
    assert proposal["active_S"] == 0.81 and proposal["proposed_S"] == 0.8178
    assert proposal["merged_names"] == ["Other"]
    assert proposal["n_added_runs"] == 12
    assert proposal["added_first_ms"] == ADED_FIRST_MS
    assert proposal["added_last_ms"] == ADDED_LAST_MS
    assert proposal["n_already_counted"] == 3
    assert proposal["kept_x"] == 40 and proposal["kept_y"] == 50
    assert proposal["fit_cutoff_ms"] == FIT_CUTOFF_MS
    assert proposal["holdout_days"] == 7
    assert proposal["plug_link_at_risk"] is False
    assert proposal["multimodal"] is True


async def test_merge_proposal_falls_back_to_gate_pair_without_ab(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Without merge.ab the score pair comes from proposal_gate (Phase 13 D-25)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_merge_proposal(devices, uuid)
    # A merge proposal whose stored payload carries no ``ab`` (an older schema or a
    # hand-edited record): the score pair falls back to the proposal_gate pair.
    devices.record(uuid)["pending_proposal"]["merge"].pop("ab")

    ws = await hass_ws_client(hass)
    proposal = (await _detail(ws, uuid))["proposal"]
    assert proposal["basis"] == "merge_holdout"
    assert proposal["active_S"] == 0.9 and proposal["proposed_S"] == 0.9


async def test_learning_proposal_merge_fields_null(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A learning proposal reads exactly as in Phase 13 with every merge field null (MRG-05)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_learning_proposal(devices, uuid)

    ws = await hass_ws_client(hass)
    proposal = (await _detail(ws, uuid))["proposal"]
    assert set(proposal) == PROPOSAL_KEYS
    assert proposal["source"] == "learning"
    assert proposal["basis"] == "learning_split_val"
    assert proposal["active_S"] == 0.81 and proposal["proposed_S"] == 0.8178
    for key in MERGE_PROPOSAL_KEYS:
        assert proposal[key] is None, key


async def test_marker_pending_and_proposal_states(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A marker without a proposal reads merge_pending + pending_merge; with a proposal both drop (D-01/D-07)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle"),
            make_switched_candidate("sig-other", "Other"),
        ],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    marker = {
        "merge_id": "m1",
        "requested_at": PROPOSED_AT,
        "base_v": 1,
        "sources": [
            {"signature_id": "sig-alpha", "name": "Alpha", "artefact": {}, "pre_merge": None},
            {"signature_id": "sig-beta", "name": "Beta", "artefact": {}, "pre_merge": None},
        ],
    }
    await devices.async_set_pending_merge(uuid, marker)

    ws = await hass_ws_client(hass)
    row = next(r for r in await _device_rows(ws) if r["uuid"] == uuid)
    assert row["merge_pending"] is True
    detail = await _detail(ws, uuid)
    assert detail["pending_merge"] == {
        "names": ["Alpha", "Beta"],
        "requested_at_ms": _ms(PROPOSED_AT),
    }
    assert detail["active_v"] == devices.record(uuid)["active_v"]

    # A merge proposal arrives: the chip drops and the pending block clears.
    await _set_merge_proposal(devices, uuid)
    row = next(r for r in await _device_rows(ws) if r["uuid"] == uuid)
    assert row["merge_pending"] is False
    detail = await _detail(ws, uuid)
    assert detail["pending_merge"] is None


async def test_merge_undo_available_and_blocked_newer(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An accepted merge is undoable (expect_v = active_v); a newer version on top blocks it (D-15, S29)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    rec = devices.record(uuid)
    base_v = rec["active_v"]
    base_art = copy.deepcopy(rec["versions"][0]["artefact"])
    merge_v = base_v + 1
    rec["versions"].append(
        {
            "v": merge_v,
            "artefact": base_art,
            "trained_at": TRAINED_AT,
            "scores": {},
            "accepted_at": MERGE_ACCEPTED_AT,
            "source": "merge",
            "merge": {
                "sources": [
                    {
                        "signature_id": "sig-other",
                        "name": "Other",
                        "artefact": {},
                        "pre_merge": None,
                    }
                ],
                "prev_v": base_v,
                "rolled_back_at": None,
            },
        }
    )
    rec["active_v"] = merge_v

    ws = await hass_ws_client(hass)
    detail = await _detail(ws, uuid)
    assert detail["active_v"] == merge_v
    undo = detail["merge_undo"]
    assert undo is not None
    assert set(undo) == {"state", "merged_names", "accepted_at_ms", "expect_v"}
    assert undo["state"] == "available"
    assert undo["merged_names"] == ["Other"]
    assert undo["accepted_at_ms"] == _ms(MERGE_ACCEPTED_AT)
    assert undo["expect_v"] == merge_v

    # A newer version on top of the merge blocks the undo (blocked_newer).
    newer_v = merge_v + 1
    rec["versions"].append(
        {
            "v": newer_v,
            "artefact": base_art,
            "trained_at": TRAINED_AT,
            "scores": {},
            "accepted_at": TRAINED_AT,
            "source": "proposal",
            "merge": None,
        }
    )
    rec["active_v"] = newer_v
    undo = (await _detail(ws, uuid))["merge_undo"]
    assert undo["state"] == "blocked_newer"
    assert undo["merged_names"] == ["Other"]
    assert undo["expect_v"] == newer_v


async def test_program_device_has_no_merge_candidates(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A program device offers no S25 merge candidates (D-40/D-10)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle"),
            make_switched_candidate("sig-other", "Other"),
        ],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    devices.record(uuid)["kind"] = "program"

    ws = await hass_ws_client(hass)
    detail = await _detail(ws, uuid)
    assert detail["merge_candidates"] == []


async def test_corrupt_marker_and_merge_payload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A corrupt marker or merge payload reads null fields and never crashes."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")

    # A non-mapping marker: no chip, no pending block, no undo.
    devices.record(uuid)["pending_merge"] = "garbage"
    ws = await hass_ws_client(hass)
    row = next(r for r in await _device_rows(ws) if r["uuid"] == uuid)
    assert row["merge_pending"] is False
    detail = await _detail(ws, uuid)
    assert detail["pending_merge"] is None

    # A non-mapping merge payload on a merge proposal: preview null, no crash.
    rec = devices.record(uuid)
    art = copy.deepcopy(rec["versions"][0]["artefact"])
    rec["pending_proposal"] = {
        "artefact": art,
        "run_id": "run-x",
        "proposed_at": PROPOSED_AT,
        "trained_at": TRAINED_AT,
        "scores": {},
        "source": "merge",
        "merge": "garbage",
    }
    proposal = (await _detail(ws, uuid))["proposal"]
    assert proposal["source"] == "merge"
    assert proposal["basis"] == "merge_holdout"
    for key in MERGE_PROPOSAL_KEYS:
        assert proposal[key] is None, key


async def test_merge_candidates_capped_before_tokens(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """101 eligible candidates cut to MAX_LIST_ROWS rows and MAX_LIST_ROWS tokens (T-14-34)."""
    candidates = [
        make_switched_candidate(f"sig-{i:03d}", f"Load {i}", train_share=0.05)
        for i in range(102)
    ]
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        candidates,
        confirm=["sig-000"],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-000")
    assert uuid is not None

    calls = {"n": 0}
    real = review_actions.candidate_token

    def _count(hub: Any, cand: Any) -> str:
        calls["n"] += 1
        return real(hub, cand)

    monkeypatch.setattr(review_actions, "candidate_token", _count)

    ws = await hass_ws_client(hass)
    detail = await _detail(ws, uuid)
    assert len(detail["merge_candidates"]) == panel_views.MAX_LIST_ROWS
    assert calls["n"] == panel_views.MAX_LIST_ROWS


async def test_nan_train_share_reads_null_in_both_read_models(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A NaN or infinite train share is null in the review row and in merge_candidates (review L453)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-dev", "Dev", train_share=0.05),
            make_switched_candidate("sig-nan", "Nan", train_share=float("nan")),
            make_switched_candidate("sig-inf", "Inf", train_share=float("inf")),
        ],
        confirm=["sig-dev"],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-dev")

    ws = await hass_ws_client(hass)
    rows = (await _send(ws, {"type": "powerguesser/review/list"}))["result"]["candidates"]
    by_sig = {row["signature_id"]: row for row in rows}
    assert by_sig["sig-nan"]["share_train"] is None
    assert by_sig["sig-inf"]["share_train"] is None

    detail = await _detail(ws, uuid)
    mc = {row["signature_id"]: row for row in detail["merge_candidates"]}
    assert mc["sig-nan"]["share_train"] is None
    assert mc["sig-inf"]["share_train"] is None


def test_panel_views_does_not_import_panel_api() -> None:
    """Importing panel_views in a fresh interpreter must not pull in panel_api (review L453)."""
    root = Path(__file__).resolve().parents[2]
    script = textwrap.dedent(
        """
        import importlib
        import sys
        import types
        from pathlib import Path

        pkg_dir = (Path("custom_components") / "powerguesser").resolve()
        # Pre-register a synthetic parent package so importing the submodule does
        # NOT execute custom_components/powerguesser/__init__.py (which legitimately
        # imports panel_api for setup). Only panel_views' own imports run.
        parent = types.ModuleType("custom_components.powerguesser")
        parent.__path__ = [str(pkg_dir)]
        sys.modules["custom_components.powerguesser"] = parent
        importlib.import_module("custom_components.powerguesser.panel_views")
        assert "custom_components.powerguesser.panel_api" not in sys.modules, (
            "panel_views imported panel_api"
        )
        print("OK")
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout


# --- Task 2: Review read models and the client contract ----------------------

AT = "2026-11-21T10:00:00+00:00"
_API_TS_PATH = (
    Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "api.ts"
)


async def test_candidate_row_merge_outcome(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A returned candidate's row carries its S30 merge_outcome, others null (D-02)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle"),
            make_switched_candidate("sig-other", "Other"),
        ],
        confirm=["sig-kettle"],
    )
    hub = entry.runtime_data
    await hub.learning.review.async_set_merge_outcome(
        "sig-other",
        {
            "reason": "gate_failed",
            "at": AT,
            "current_S": 0.81,
            "new_S": 0.79,
            "target_name": "Kettle",
        },
    )

    ws = await hass_ws_client(hass)
    rows = (await _send(ws, {"type": "powerguesser/review/list"}))["result"]["candidates"]
    by_sig = {row["signature_id"]: row for row in rows}
    outcome = by_sig["sig-other"]["merge_outcome"]
    assert outcome == {
        "reason": "gate_failed",
        "at_ms": _ms(AT),
        "current_S": 0.81,
        "new_S": 0.79,
        "target_name": "Kettle",
    }
    assert by_sig["sig-other"]["share_train"] == 0.05
    # A candidate with no outcome anywhere reads null.
    assert all(
        row["merge_outcome"] is None
        for row in rows
        if row["signature_id"] != "sig-other"
    )


async def test_corrupt_merge_outcome_reads_null(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A merge_outcome that is not a mapping reads null and never crashes."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle"),
            make_switched_candidate("sig-other", "Other"),
        ],
        confirm=["sig-kettle"],
    )
    hub = entry.runtime_data
    # A stored candidate whose review record carries a non-mapping outcome.
    record = hub.learning.review.decisions.setdefault("sig-other", {})
    record["merge_outcome"] = "garbage"

    ws = await hass_ws_client(hass)
    rows = (await _send(ws, {"type": "powerguesser/review/list"}))["result"]["candidates"]
    row = next(r for r in rows if r["signature_id"] == "sig-other")
    assert row["merge_outcome"] is None


async def test_review_list_merge_targets_and_hidden_count(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The review list carries confirmed switched targets (programs absent) and the hidden count."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle"),
            make_switched_candidate("sig-oven", "Oven"),
        ],
    )
    devices = entry.runtime_data.devices
    kettle_uuid = devices.device_for_signature("sig-kettle")
    oven_uuid = devices.device_for_signature("sig-oven")
    # A program device is never a merge target (D-40).
    devices.record(oven_uuid)["kind"] = "program"
    await devices.async_set_pending_merge(
        kettle_uuid,
        {
            "merge_id": "m1",
            "requested_at": PROPOSED_AT,
            "base_v": 1,
            "sources": [
                {"signature_id": "sig-x", "name": "X", "artefact": {}, "pre_merge": None},
                {"signature_id": "sig-y", "name": "Y", "artefact": {}, "pre_merge": None},
            ],
        },
    )

    ws = await hass_ws_client(hass)
    result = (await _send(ws, {"type": "powerguesser/review/list"}))["result"]
    assert set(result) == {
        "candidates",
        "total",
        "truncated",
        "orphan_count",
        "merge_targets",
        "merge_hidden_n",
    }
    targets = {t["uuid"]: t for t in result["merge_targets"]}
    assert set(targets) == {kettle_uuid}
    target = targets[kettle_uuid]
    assert set(target) == {
        "uuid",
        "name",
        "unvalidated",
        "via",
        "merge_pending",
        "expect_v",
    }
    assert target["name"] == "Kettle"
    assert target["merge_pending"] is True
    assert target["expect_v"] == devices.record(kettle_uuid)["active_v"]
    assert result["merge_hidden_n"] == 2


def _strip_comments(text: str) -> str:
    """Remove every ``/* ... */`` (JSDoc included) and ``// ...`` comment (review L456)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def _interface_fields(text: str) -> dict[str, list[str]]:
    """Parse each ``export interface <Name> { ... }`` block's first-level field names.

    Named types only: the block ends at its matching closing brace (counted), and
    only identifiers before ``:``/``?:`` at depth 1 count, so an inline ``gate: { n;
    required }`` contributes ``gate`` alone and a JSDoc brace never ends a block
    (review L456/L479).
    """
    text = _strip_comments(text)
    out: dict[str, list[str]] = {}
    for match in re.finditer(r"export interface (\w+)\s*\{", text):
        name = match.group(1)
        i = match.end()
        depth = 1
        while i < len(text) and depth > 0:
            char = text[i]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            i += 1
        body = text[match.end() : i - 1]
        fields: list[str] = []
        nested = 0
        for line in body.splitlines():
            stripped = line.strip()
            field = re.match(r"(\w+)\??\s*:", stripped)
            if nested == 0 and field:
                fields.append(field.group(1))
            nested += stripped.count("{") - stripped.count("}")
        out[name] = fields
    return out


def test_api_ts_parser_self_check() -> None:
    """The parser ignores a JSDoc brace and a nested inline type (review L456)."""
    sample = textwrap.dedent(
        """
        export interface Sample {
          /** a {b, c} */
          x: { y: number } | null;
          plain: string;
          // a {d} comment
          gate: { n: number; required: number } | null;
        }
        """
    )
    assert _interface_fields(sample)["Sample"] == ["x", "plain", "gate"]


async def test_api_ts_merge_contract_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Every served merge key set equals Plan 14-06's api.ts interface fields (cross-side contract)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle", train_share=0.05),
            make_switched_candidate("sig-other", "Other", train_share=0.03),
        ],
        confirm=["sig-kettle"],
    )
    hub = entry.runtime_data
    devices = hub.devices
    kettle_uuid = devices.device_for_signature("sig-kettle")
    await hub.learning.review.async_set_merge_outcome(
        "sig-other",
        {"reason": "undone", "at": AT, "current_S": None, "new_S": None, "target_name": None},
    )

    ws = await hass_ws_client(hass)

    # PendingMerge: a marker on the kettle with no merge proposal yet.
    await devices.async_set_pending_merge(
        kettle_uuid,
        {
            "merge_id": "m1",
            "requested_at": PROPOSED_AT,
            "base_v": 1,
            "sources": [
                {"signature_id": "sig-x", "name": "X", "artefact": {}, "pre_merge": None}
            ],
        },
    )
    detail_pending = await _detail(ws, kettle_uuid)

    # MergeUndo: seed an accepted (active) merge version.
    rec = devices.record(kettle_uuid)
    base_v = rec["active_v"]
    base_art = copy.deepcopy(rec["versions"][0]["artefact"])
    rec["versions"].append(
        {
            "v": base_v + 1,
            "artefact": base_art,
            "trained_at": TRAINED_AT,
            "scores": {},
            "accepted_at": MERGE_ACCEPTED_AT,
            "source": "merge",
            "merge": {
                "sources": [
                    {"signature_id": "sig-x", "name": "X", "artefact": {}, "pre_merge": None}
                ],
                "prev_v": base_v,
                "rolled_back_at": None,
            },
        }
    )
    rec["active_v"] = base_v + 1
    detail_undo = await _detail(ws, kettle_uuid)

    # DeviceProposal (merge): replace the marker state with a merge proposal.
    rec["pending_merge"] = {}
    await _set_merge_proposal(devices, kettle_uuid)
    detail_merge = await _detail(ws, kettle_uuid)
    list_result = (await _send(ws, {"type": "powerguesser/review/list"}))["result"]

    candidate_row = next(
        row for row in list_result["candidates"] if row["signature_id"] == "sig-other"
    )
    merge_candidate = detail_merge["merge_candidates"][0]
    merge_target = list_result["merge_targets"][0]

    text = _API_TS_PATH.read_text(encoding="utf-8")
    parsed = _interface_fields(text)

    served_only = {
        "MergeCandidate": set(merge_candidate),
        "MergeTarget": set(merge_target),
        "MergeOutcome": set(candidate_row["merge_outcome"]),
        "PendingMerge": set(detail_pending["pending_merge"]),
        "MergeUndo": set(detail_undo["merge_undo"]),
    }
    for name, served in served_only.items():
        assert set(parsed[name]) == served, (name, set(parsed[name]) ^ served)

    served_extended = {
        "DeviceProposal": set(detail_merge["proposal"]),
        "DeviceRow": set(detail_merge["device"]),
        "DeviceDetail": set(detail_merge),
        "CandidateRow": set(candidate_row),
        "CandidateList": set(list_result),
    }
    merge_fields = {
        "DeviceProposal": MERGE_PROPOSAL_KEYS,
        "DeviceRow": {"merge_pending"},
        "DeviceDetail": {"active_v", "pending_merge", "merge_undo", "merge_candidates"},
        "CandidateRow": {"merge_outcome"},
        "CandidateList": {"merge_targets", "merge_hidden_n"},
    }
    for name, fields in merge_fields.items():
        assert fields <= set(parsed[name]), (name, fields - set(parsed[name]))
        assert fields <= served_extended[name], (name, fields - served_extended[name])

    assert "powerguesser/devices/merge/start" in text
    assert "powerguesser/devices/merge/undo" in text

