"""End-to-end tracer test for the merge-into-confirmed-device path (Plan 14-01).

Task 1 (the phase's tracer slice): a user starts a merge of one visible switched
candidate into a confirmed switched device over the new admin websocket command
``powerguesser/devices/merge/start``. The device records a pending-merge marker
and nothing else (D-01); the niced worker refits on pre-holdout data only
(MRG-03, D-14) and returns a verdict; a gated verdict becomes the device's
pending ``source: "merge"`` proposal; Accept writes the merge version, the
aliases and the Review decision (MRG-05). The silent auto-apply is gone (D-03).

The two smaller pinned behaviours are the interim second-start marker
replacement (review L48@3fab1ca; Plan 14-03 Task 2 rewrites it to the D-05
append) and the D-07 evidence-target exclusion.
"""

import copy
from typing import Any
from unittest.mock import AsyncMock

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.engine.validation.constants import (
    SHADOW_HOLDOUT_DAYS,
)
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec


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


def _tight_kettle_candidate(sig_id: str, label: str) -> dict[str, Any]:
    """A fitted-style kettle candidate with narrow 2000 W / 180 s boxes."""
    cand = make_switched_candidate(sig_id, label, rise_w=2000.0)
    st = cand["states"][0]
    tight_rise = {"lo": 1950.0, "p50": 2000.0, "hi": 2050.0}
    st["rise_w"] = dict(tight_rise)
    st["fall_w"] = dict(tight_rise)
    st["plateau_w"] = dict(tight_rise)
    st["dur_s"] = {"lo": 160.0, "p50": 180.0, "hi": 200.0}
    cand["fingerprint"] = {"kind": "switched", "states": [st]}
    return cand


async def _setup_confirmed_kettle(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    extra_candidates: list[dict[str, Any]],
) -> Any:
    """A confirmed Kettle device (sig-kettle-2k) over a 22-day synth buffer.

    Returns the config entry; ``sig-kettle-2k`` is confirmed and the extra
    candidates stay visible in Review.
    """
    seed_candidates(
        hass_storage,
        [_tight_kettle_candidate("sig-kettle-2k", "Kettle"), *extra_candidates],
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


async def _candidate_token(ws: Any, signature_id: str) -> str:
    rows = await _send(ws, {"type": "powerguesser/review/list"})
    assert rows["success"], rows
    return next(
        row["expect"]
        for row in rows["result"]["candidates"]
        if row["signature_id"] == signature_id
    )


async def _device_detail(ws: Any, uuid: str) -> dict[str, Any]:
    return await _send(
        ws, {"type": "powerguesser/devices/detail", "uuid": uuid}
    )


async def test_merge_start_leaves_device_then_proposal_then_accept(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Start → marker, device unchanged; refit → merge proposal; Accept → merge version."""
    entry = await _setup_confirmed_kettle(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle-2150", "Kettle 2nd", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None

    ws = await hass_ws_client(hass)
    token = await _candidate_token(ws, "sig-kettle-2150")

    rec = devices.record(uuid)
    versions_before = copy.deepcopy(rec["versions"])
    active_before = rec["active_v"]
    aliases_before = copy.deepcopy(rec["aliases"])
    alias_artefacts_before = copy.deepcopy(rec["alias_artefacts"])
    energy_before = devices.energy_wh(uuid)

    start = await _send(
        ws,
        {
            "type": "powerguesser/devices/merge/start",
            "uuid": uuid,
            "expect_v": active_before,
            "sources": [{"signature_id": "sig-kettle-2150", "expect": token}],
        },
    )
    assert start["success"], start

    # D-01/MRG-02: the device is byte-identical before Accept; only a marker.
    rec = devices.record(uuid)
    assert rec["versions"] == versions_before
    assert rec["active_v"] == active_before
    assert rec["aliases"] == aliases_before
    assert rec["alias_artefacts"] == alias_artefacts_before
    assert devices.energy_wh(uuid) == pytest.approx(energy_before, abs=1e-6)
    marker = devices.pending_merge(uuid)
    assert marker is not None
    assert marker["base_v"] == active_before
    assert [s["signature_id"] for s in marker["sources"]] == ["sig-kettle-2150"]

    # D-07: the pending-merge candidate is hidden from Review and is not an
    # evidence target even though it is still a stored candidate.
    assert all(
        c["signature_id"] != "sig-kettle-2150"
        for c in sup.visible_candidates()
    )
    assert all(
        row.get("signature_id") != "sig-kettle-2150"
        for row in sup._evidence_targets(include_aged=True)
    )

    # The refit runs in the in-process worker to completion.
    task = sup.run_task
    assert task is not None
    await task
    await hass.async_block_till_done()

    # The device now holds a merge proposal; the marker still lives (D-01) with
    # the proposal's merge id.
    detail = await _device_detail(ws, uuid)
    assert detail["success"], detail
    proposal = detail["result"]["proposal"]
    assert proposal is not None
    assert proposal["source"] == "merge"
    rec = devices.record(uuid)
    assert rec["pending_refit"] is False
    assert rec["versions"] == versions_before  # still unchanged before Accept
    marker = devices.pending_merge(uuid)
    assert marker is not None
    stored = rec["pending_proposal"]
    assert stored["merge"]["merge_id"] == marker["merge_id"]

    # T-14-31 / MRG-03: the proposal was fitted with the 7-day holdout and every
    # fit run starts before the cutoff.
    merge = stored["merge"]
    assert merge["holdout_days"] == SHADOW_HOLDOUT_DAYS
    assert isinstance(merge["fit_cutoff_ms"], int)
    assert merge["fit_runs"]
    for start_ms, _dur_s in merge["fit_runs"]:
        assert start_ms < merge["fit_cutoff_ms"]

    # Accept over the panel with the proposal's own proposed_at.
    accept = await _send(
        ws,
        {
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": proposal["proposed_at"],
        },
    )
    assert accept["success"], accept

    rec = devices.record(uuid)
    assert rec["active_v"] == active_before + 1
    version = next(v for v in rec["versions"] if v["v"] == rec["active_v"])
    assert version["source"] == "merge"
    assert set(version["merge"].keys()) == {"sources", "prev_v", "rolled_back_at"}
    assert version["merge"]["prev_v"] == active_before
    assert version["merge"]["rolled_back_at"] is None
    assert [s["signature_id"] for s in version["merge"]["sources"]] == [
        "sig-kettle-2150"
    ]
    assert "sig-kettle-2150" in rec["aliases"]
    assert "sig-kettle-2150" in rec["alias_artefacts"]
    assert devices.pending_merge(uuid) is None
    assert rec["pending_proposal"] is None
    decisions = sup.review.decisions
    assert decisions["sig-kettle-2150"]["status"] == "merged"
    assert decisions["sig-kettle-2150"]["merged_into"] == "sig-kettle-2k"


async def test_second_start_appends_the_marker(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A second start appends its source to the pending marker (D-05, Plan 14-03).

    The earlier source stays in the marker in request order; both candidates stay
    hidden and one refit covers both sources (merge over merge, the only
    supersession a merge proposal allows).
    """
    entry = await _setup_confirmed_kettle(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0),
            make_switched_candidate("sig-cand-b", "Cand B", rise_w=2200.0),
        ],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    # The refit is out of scope here: hold it so only the marker moves.
    monkeypatch.setattr(type(sup), "async_request_refit", AsyncMock())

    ws = await hass_ws_client(hass)
    token_a = await _candidate_token(ws, "sig-cand-a")
    token_b = await _candidate_token(ws, "sig-cand-b")
    expect_v = devices.record(uuid)["active_v"]

    first = await _send(
        ws,
        {
            "type": "powerguesser/devices/merge/start",
            "uuid": uuid,
            "expect_v": expect_v,
            "sources": [{"signature_id": "sig-cand-a", "expect": token_a}],
        },
    )
    assert first["success"], first
    assert [s["signature_id"] for s in devices.pending_merge(uuid)["sources"]] == [
        "sig-cand-a"
    ]
    assert all(c["signature_id"] != "sig-cand-a" for c in sup.visible_candidates())

    second = await _send(
        ws,
        {
            "type": "powerguesser/devices/merge/start",
            "uuid": uuid,
            "expect_v": expect_v,
            "sources": [{"signature_id": "sig-cand-b", "expect": token_b}],
        },
    )
    assert second["success"], second

    # D-05 (review L48@3fab1ca; Plan 14-03 Task 2): the second start appends its
    # source in request order; both candidates stay hidden in one marker.
    marker = devices.pending_merge(uuid)
    assert [s["signature_id"] for s in marker["sources"]] == [
        "sig-cand-a",
        "sig-cand-b",
    ]
    visible = {c["signature_id"] for c in sup.visible_candidates()}
    assert "sig-cand-a" not in visible
    assert "sig-cand-b" not in visible
