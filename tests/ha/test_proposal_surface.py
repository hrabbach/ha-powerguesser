"""HA tests for the panel proposal surface (PROP-01; D-01, D-02, D-03).

Plan 13-02 Task 1 (the phase's tracer slice): a stored pending proposal is
visible in the read model (``devices/detail.proposal``, ``devices/list``
``update_available``) and an admin can accept or discard exactly that proposal
over the websocket. A stale, missing, repeated or corrupt request is refused
with ``conflict`` and applies nothing (the ``proposed_at`` guard under
``review_actions._review_lock``).

Task 1 behaviour block, one test each: discard, accept, wrong expect, no
pending, idempotency, concurrency, discard-then-repropose, the detail shapes,
list order, the direct empty-expect refusal and the three corrupt-record
shapes.
"""

import copy
from datetime import datetime
import logging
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


def _next_id() -> Any:
    i = 0
    while True:
        i += 1
        yield i


# The websocket client requires strictly increasing ids per connection; a module
# generator keeps every send on every client distinct even under asyncio.gather.
_IDS = _next_id()


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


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


async def _set_proposal(
    devices: Any,
    uuid: str,
    *,
    proposed_at: str = PROPOSED_AT,
    run_id: str = "run-1",
    source: str | None = None,
    capture_ids: list[str] | None = None,
    active_s: float = 0.81,
    proposed_s: float = 0.8178,
    basis: str = "learning_split_val",
) -> None:
    """Store a pending proposal on the device with a proposal_gate in the artefact."""
    art = copy.deepcopy(devices.record(uuid)["versions"][0]["artefact"])
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": proposed_s,
        "active_S": active_s,
        "basis": basis,
    }
    await devices.async_set_proposal(
        uuid,
        art,
        run_id=run_id,
        proposed_at=proposed_at,
        trained_at=TRAINED_AT,
        source=source,
        capture_ids=capture_ids,
    )


async def _device_rows(ws: Any) -> list[dict[str, Any]]:
    answer = await _send(ws, {"type": "powerguesser/devices/list"})
    assert answer["success"], answer
    return answer["result"]["devices"]


async def _detail(ws: Any, uuid: str) -> dict[str, Any]:
    return await _send(
        ws, {"type": "powerguesser/devices/detail", "uuid": uuid}
    )


async def _accept(ws: Any, uuid: str, expect: str) -> dict[str, Any]:
    return await _send(
        ws,
        {
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": expect,
        },
    )


async def _discard(ws: Any, uuid: str, expect: str) -> dict[str, Any]:
    return await _send(
        ws,
        {
            "type": "powerguesser/devices/proposal/discard",
            "uuid": uuid,
            "expect": expect,
        },
    )


def _ms(iso: str) -> int:
    return int(round(datetime.fromisoformat(iso).timestamp() * 1000))


async def test_discard_via_ws_clears_pending_and_records(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Discard with the right expect: pending cleared, versions/active_v kept,
    a diagnostic recorded and the row chip gone (D-03)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    active_before = devices.record(uuid)["active_v"]

    ws = await hass_ws_client(hass)
    answer = await _discard(ws, uuid, PROPOSED_AT)
    assert answer["success"], answer

    rec = devices.record(uuid)
    assert rec["pending_proposal"] is None
    assert rec["versions"] == versions_before
    assert rec["active_v"] == active_before
    discarded = rec["validation"]["last_discarded_proposal"]
    assert discarded["run_id"] == "run-1"
    assert discarded["proposed_at"] == PROPOSED_AT
    assert discarded["source"] == "proposal"
    assert discarded["reason"] == "user"
    assert discarded["discarded_at"]

    row = next(r for r in await _device_rows(ws) if r["uuid"] == uuid)
    assert row["update_available"] is False


async def test_accept_via_ws_appends_and_activates(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Accept with the right expect: version n+1 appended and active, pending gone."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)
    n = max(int(v["v"]) for v in devices.record(uuid)["versions"])

    ws = await hass_ws_client(hass)
    answer = await _accept(ws, uuid, PROPOSED_AT)
    assert answer["success"], answer

    rec = devices.record(uuid)
    assert rec["pending_proposal"] is None
    assert rec["active_v"] == n + 1
    assert max(int(v["v"]) for v in rec["versions"]) == n + 1


async def test_wrong_expect_conflict_nothing_changed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A replaced proposal (adjacency): the old expect refuses, the new one stays."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid, proposed_at="2026-11-19T00:00:00+00:00")
    # A newer proposal replaces it with a fresh proposed_at.
    await _set_proposal(
        devices, uuid, proposed_at="2026-11-20T00:00:00+00:00", run_id="run-2"
    )
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    active_before = devices.record(uuid)["active_v"]

    ws = await hass_ws_client(hass)
    answer = await _accept(ws, uuid, "2026-11-19T00:00:00+00:00")
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"

    rec = devices.record(uuid)
    assert rec["pending_proposal"]["run_id"] == "run-2"
    assert rec["versions"] == versions_before
    assert rec["active_v"] == active_before


async def test_discard_with_a_replaced_proposal_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Discard refuses a replaced proposal as conflict and applies nothing (T-13-23)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid, proposed_at="2026-11-19T00:00:00+00:00")
    # A newer proposal replaces it with a fresh proposed_at.
    await _set_proposal(
        devices, uuid, proposed_at="2026-11-20T00:00:00+00:00", run_id="run-2"
    )

    ws = await hass_ws_client(hass)
    answer = await _discard(ws, uuid, "2026-11-19T00:00:00+00:00")
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert devices.record(uuid)["pending_proposal"]["run_id"] == "run-2"


async def test_no_pending_proposal_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no pending proposal, accept and discard both answer conflict."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    assert devices.record(uuid)["pending_proposal"] is None

    ws = await hass_ws_client(hass)
    accepted = await _accept(ws, uuid, PROPOSED_AT)
    discarded = await _discard(ws, uuid, PROPOSED_AT)
    assert accepted["success"] is False and accepted["error"]["code"] == "conflict"
    assert discarded["success"] is False and discarded["error"]["code"] == "conflict"
    assert devices.record(uuid)["pending_proposal"] is None


async def test_same_expect_twice_second_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Idempotency: a second accept with the same expect conflicts, no second version."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)
    versions_before = len(devices.record(uuid)["versions"])

    ws = await hass_ws_client(hass)
    first = await _accept(ws, uuid, PROPOSED_AT)
    second = await _accept(ws, uuid, PROPOSED_AT)
    assert first["success"], first
    assert second["success"] is False and second["error"]["code"] == "conflict"
    assert len(devices.record(uuid)["versions"]) == versions_before + 1


async def test_concurrent_accepts_only_one(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Concurrency: two accepts with the same expect apply exactly once."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)
    versions_before = len(devices.record(uuid)["versions"])

    ws = await hass_ws_client(hass)
    message = {
        "type": "powerguesser/devices/proposal/accept",
        "uuid": uuid,
        "expect": PROPOSED_AT,
    }
    # Send both before receiving: the ws test client forbids concurrent receive().
    await ws.send_json({"id": next(_IDS), **message})
    await ws.send_json({"id": next(_IDS), **message})
    results = [await ws.receive_json(), await ws.receive_json()]
    assert sum(1 for r in results if r["success"]) == 1
    assert [r["error"]["code"] for r in results if not r["success"]] == ["conflict"]
    assert len(devices.record(uuid)["versions"]) == versions_before + 1


async def test_after_discard_new_proposal_returns(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A discard does not block a later proposal: pending and the chip both return."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)

    ws = await hass_ws_client(hass)
    assert (await _discard(ws, uuid, PROPOSED_AT))["success"]
    assert devices.record(uuid)["pending_proposal"] is None

    await _set_proposal(devices, uuid, proposed_at="2026-11-21T00:00:00+00:00")
    assert devices.record(uuid)["pending_proposal"] is not None
    assert devices.update_available(uuid) is True
    row = next(r for r in await _device_rows(ws) if r["uuid"] == uuid)
    assert row["update_available"] is True


async def test_detail_proposal_shapes(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The read model: null without a proposal, learning/capture sources and the gate pair."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    # No proposal: the block is null.
    assert (await _detail(ws, uuid))["result"]["proposal"] is None

    # A learning proposal: source "learning", no capture ids.
    await _set_proposal(devices, uuid)
    proposal = (await _detail(ws, uuid))["result"]["proposal"]
    assert proposal["source"] == "learning"
    assert proposal["proposed_at"] == PROPOSED_AT
    assert proposal["proposed_at_ms"] == _ms(PROPOSED_AT)
    assert proposal["trained_at_ms"] == _ms(TRAINED_AT)
    assert proposal["active_S"] == 0.81
    assert proposal["proposed_S"] == 0.8178
    assert proposal["basis"] == "learning_split_val"
    assert proposal["capture_ids_n"] == 0
    assert proposal["merged_names"] is None
    assert proposal["n_added_runs"] is None

    # A capture proposal: source "capture" and the capture count.
    await _set_proposal(
        devices,
        uuid,
        proposed_at="2026-11-20T00:00:00+00:00",
        source="capture",
        capture_ids=["c1", "c2", "c3"],
    )
    proposal = (await _detail(ws, uuid))["result"]["proposal"]
    assert proposal["source"] == "capture"
    assert proposal["capture_ids_n"] == 3

    # A NaN score is null, never a coerced 0 (written directly, bypassing the store).
    rec = devices.record(uuid)
    art = copy.deepcopy(rec["pending_proposal"]["artefact"])
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": float("nan"),
        "active_S": 0.5,
        "basis": "learning_split_val",
    }
    rec["pending_proposal"] = {
        "artefact": art,
        "run_id": "run-nan",
        "proposed_at": PROPOSED_AT,
        "trained_at": TRAINED_AT,
        "scores": {},
    }
    proposal = (await _detail(ws, uuid))["result"]["proposal"]
    assert proposal["active_S"] == 0.5
    assert proposal["proposed_S"] is None


async def test_list_order_identical_with_and_without_proposal(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Devices/list order is untouched by a pending proposal (name order only)."""
    candidates = [
        make_switched_candidate("sig-b", "Bravo", rise_w=900.0),
        make_switched_candidate("sig-a", "Alpha", rise_w=2000.0),
    ]
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, candidates
    )
    devices = entry.runtime_data.devices
    ws = await hass_ws_client(hass)

    before = [r["uuid"] for r in await _device_rows(ws)]
    assert before  # two devices, name order
    await _set_proposal(devices, devices.device_for_signature("sig-a"))
    after = [r["uuid"] for r in await _device_rows(ws)]
    assert after == before


async def test_direct_empty_expect_raises_proposal_stale(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The stale guard has no bypass: an empty or non-string expect refuses, nothing changes."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])

    for bad_expect in ("", None):
        with pytest.raises(review_actions.ProposalStale):
            await review_actions.async_accept_proposal(hub, uuid, expect=bad_expect)
        with pytest.raises(review_actions.ProposalStale):
            await review_actions.async_discard_proposal(hub, uuid, expect=bad_expect)

    rec = devices.record(uuid)
    assert rec["pending_proposal"] is not None
    assert rec["versions"] == versions_before


@pytest.mark.parametrize("corrupt", ["missing", "none", "empty"])
async def test_corrupt_pending_proposal_is_ignored(
    corrupt: str,
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    caplog: Any,
) -> None:
    """A pending proposal without a usable proposed_at never crashes and is refused (T-13-34)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid)
    rec = devices.record(uuid)
    if corrupt == "missing":
        del rec["pending_proposal"]["proposed_at"]
    elif corrupt == "none":
        rec["pending_proposal"]["proposed_at"] = None
    else:
        rec["pending_proposal"]["proposed_at"] = ""

    ws = await hass_ws_client(hass)
    caplog.clear()
    with caplog.at_level(logging.ERROR):
        detail = await _detail(ws, uuid)
        row = next(r for r in await _device_rows(ws) if r["uuid"] == uuid)
        accepted = await _accept(ws, uuid, PROPOSED_AT)
        discarded = await _discard(ws, uuid, PROPOSED_AT)

    assert detail["success"], detail
    assert detail["result"]["proposal"] is None
    assert row["update_available"] is False
    assert accepted["success"] is False and accepted["error"]["code"] == "conflict"
    assert discarded["success"] is False and discarded["error"]["code"] == "conflict"
    # Nothing changed and no exception was logged for the dev.
    assert devices.record(uuid)["pending_proposal"] is not None
    assert not [
        r for r in caplog.records if r.levelno >= logging.ERROR and uuid in r.getMessage()
    ]


async def test_phase_range_proposal_detail_and_accept_via_ws(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Plan 26-14: the panel read model shows a phase_range proposal with no
    error (the generic source chip until Phase 27), and Accept through the
    existing ws command appends the version (source "other" chip for the
    not-yet-named stored source)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid, source="phase_range")

    view = panel_views._proposal_view(entry.runtime_data, uuid)
    assert view["source"] == "phase_range"
    assert view["capture_ids_n"] == 0
    assert view["active_S"] == 0.81
    assert view["proposed_S"] == 0.8178

    ws = await hass_ws_client(hass)
    detail = await _detail(ws, uuid)
    assert detail["success"], detail
    assert detail["result"]["proposal"]["source"] == "phase_range"
    assert detail["result"]["proposal"]["proposed_at"] == PROPOSED_AT
    rows = await _device_rows(ws)
    assert next(r for r in rows if r["uuid"] == uuid)["update_available"] is True

    accepted = await _accept(ws, uuid, PROPOSED_AT)
    assert accepted["success"], accepted
    rec = devices.record(uuid)
    assert rec["active_v"] == 2
    assert rec["versions"][1]["source"] == "phase_range"
    detail = await _detail(ws, uuid)
    assert detail["success"], detail
    versions = detail["result"]["versions"]
    assert versions[0]["v"] == 2
    # The closed version-source set maps the source Phase 27 will name to the
    # generic "other" chip (no frontend nuance in Phase 26).
    assert versions[0]["source"] == "other"


async def test_phase_range_proposal_discard_via_ws(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Discard through the existing ws command with the expect token leaves the
    active version unchanged and records last_discarded_proposal source phase_range."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle")],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle")
    await _set_proposal(devices, uuid, source="phase_range")
    versions_before = copy.deepcopy(devices.record(uuid)["versions"])
    active_before = devices.record(uuid)["active_v"]

    ws = await hass_ws_client(hass)
    answer = await _discard(ws, uuid, PROPOSED_AT)
    assert answer["success"], answer
    rec = devices.record(uuid)
    assert rec["pending_proposal"] is None
    assert rec["versions"] == versions_before
    assert rec["active_v"] == active_before
    discarded = rec["validation"]["last_discarded_proposal"]
    assert discarded["source"] == "phase_range"
    assert discarded["reason"] == "user"
