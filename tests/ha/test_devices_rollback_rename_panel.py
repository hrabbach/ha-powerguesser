"""Roll back and rename a confirmed device from the Devices panel (Plan 22-03).

Task 1 pins SET-08's end-to-end tracer: ``powerguesser/devices/detail`` carries
``versions`` (every stored version, newest first, six scalars, no truncation key,
D-22) and ``powerguesser/devices/rollback`` restores an earlier version through the
options flow's own activation path, leaving the later versions stored and the
device's entity ids and energy total untouched. Later tasks extend this file with
every rollback state, the projection edge cases and the SET-09 rename (D-27).
"""

from typing import Any

import asyncio

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import DOMAIN
from tests.conftest import make_switched_candidate
from tests.ha.test_merge_undo import (
    _accept_a_merge,
    _accept_learning_proposal,
    _setup_confirmed_kettle,
)


def _next_id() -> Any:
    i = 0
    while True:
        i += 1
        yield i


_IDS = _next_id()


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


# --- Task 1: the versions projection and the rollback tracer ----------------


async def test_versions_projection_lists_every_stored_version(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """devices/detail carries versions newest first with exactly six keys (D-22)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _accept_learning_proposal(
        hass, entry, run_id="run-2", proposed_at="2026-12-02T00:00:00+00:00"
    )

    ws = await hass_ws_client(hass)
    resp = await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
    assert resp["success"], resp
    detail = resp["result"]
    versions = detail["versions"]
    # Newest first, both stored versions present.
    assert [row["v"] for row in versions] == [2, 1]
    # Exactly the six projection keys, no artefact/scores/params/state body.
    assert all(
        set(row) == {"v", "source", "accepted_at_ms", "active", "merge", "undoes_merge"}
        for row in versions
    )
    assert versions[0]["active"] is True
    assert versions[0]["source"] == "proposal"
    assert versions[1]["active"] is False
    assert versions[1]["source"] == "confirm"
    assert versions[0]["merge"] is None
    assert versions[0]["undoes_merge"] is False
    # No cap and no truncation flag (owner decision D-22).
    assert "versions_truncated" not in detail


async def test_panel_rollback_succeeds_and_keeps_entities(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """devices/rollback restores an earlier version; entity ids and energy stay."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    await _accept_learning_proposal(
        hass, entry, run_id="run-2", proposed_at="2026-12-02T00:00:00+00:00"
    )
    assert int(devices.record(uuid)["active_v"]) == 2

    ent_reg = er.async_get(hass)
    power_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{uuid}_power"
    )
    energy_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{uuid}_energy"
    )
    assert power_id is not None and energy_id is not None
    energy_state_before = hass.states.get(energy_id).state
    energy_wh_before = devices.energy_wh(uuid)

    ws = await hass_ws_client(hass)
    resp = await _send(
        ws,
        {
            "type": "powerguesser/devices/rollback",
            "uuid": uuid,
            "target_v": 1,
            "expect_v": 2,
        },
    )
    assert resp["success"], resp
    await hass.async_block_till_done()

    rec = devices.record(uuid)
    assert int(rec["active_v"]) == 1
    # Later versions stay stored (D-22): nothing is removed.
    assert any(int(v["v"]) == 2 for v in rec["versions"])
    # Entity ids and the energy total are unchanged by a rollback.
    assert (
        ent_reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{uuid}_power")
        == power_id
    )
    assert (
        ent_reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{uuid}_energy")
        == energy_id
    )
    assert hass.states.get(energy_id).state == energy_state_before
    assert devices.energy_wh(uuid) == pytest.approx(energy_wh_before, abs=1e-6)


# --- Task 2: every rollback state and the projection edge cases --------------


async def test_panel_rollback_refuses_every_unselectable_version(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A stale expect_v, an unknown version, the active version and an unknown uuid conflict."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)

    async def _rollback(**fields: Any) -> dict[str, Any]:
        return await _send(
            ws,
            {"type": "powerguesser/devices/rollback", "uuid": uuid, **fields},
        )

    # (a) expect_v not equal to the active version.
    stale = await _rollback(target_v=1, expect_v=99)
    assert stale["success"] is False and stale["error"]["code"] == "conflict"
    # (b) an unknown target_v.
    unknown = await _rollback(target_v=999, expect_v=1)
    assert unknown["success"] is False and unknown["error"]["code"] == "conflict"
    # (c) the target_v is the active version.
    active = await _rollback(target_v=1, expect_v=1)
    assert active["success"] is False and active["error"]["code"] == "conflict"
    # (f) an unknown uuid.
    gone = await _send(
        ws,
        {
            "type": "powerguesser/devices/rollback",
            "uuid": "no-such-uuid",
            "target_v": 1,
            "expect_v": 1,
        },
    )
    assert gone["success"] is False and gone["error"]["code"] == "conflict"
    # Nothing changed by any refusal.
    assert int(devices.record(uuid)["active_v"]) == 1


async def test_panel_rollback_refuses_a_rolled_back_merge_version(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A rolled-back merge version can never be restored again (T-14-12, D-17)."""
    entry = await _setup_confirmed_kettle(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    await hub.learning.async_undo_merge(uuid)
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)
    resp = await _send(
        ws,
        {
            "type": "powerguesser/devices/rollback",
            "uuid": uuid,
            "target_v": merge_v,
            "expect_v": merge_v - 1,
        },
    )
    assert resp["success"] is False and resp["error"]["code"] == "conflict"
    assert int(devices.record(uuid)["active_v"]) == merge_v - 1


async def test_panel_rollback_refuses_a_retired_device(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A device that is no longer confirmed answers conflict and changes nothing."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    # The device layer's status is the guard the shared backend reads.
    devices.record(uuid)["status"] = "retired"

    ws = await hass_ws_client(hass)
    resp = await _send(
        ws,
        {
            "type": "powerguesser/devices/rollback",
            "uuid": uuid,
            "target_v": 1,
            "expect_v": 1,
        },
    )
    assert resp["success"] is False and resp["error"]["code"] == "conflict"


async def test_versions_undoes_merge_and_rolled_back_merge(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """undoes_merge is true below an un-rolled merge and false once it is undone (D-17)."""
    entry = await _setup_confirmed_kettle(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    hub = entry.runtime_data
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])
    ws = await hass_ws_client(hass)

    detail = (await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid}))[
        "result"
    ]
    by_v = {row["v"]: row for row in detail["versions"]}
    assert by_v[merge_v]["merge"] == {"rolled_back": False}
    assert by_v[merge_v]["undoes_merge"] is False
    assert by_v[merge_v - 1]["undoes_merge"] is True

    await hub.learning.async_undo_merge(uuid)
    await hass.async_block_till_done()

    detail = (await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid}))[
        "result"
    ]
    by_v = {row["v"]: row for row in detail["versions"]}
    assert by_v[merge_v]["merge"] == {"rolled_back": True}
    assert all(row["undoes_merge"] is False for row in detail["versions"])


async def test_versions_lists_every_stored_version(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """60 stored versions give 60 rows, newest first, no cap and no truncation key (D-22)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    rec = devices.record(uuid)
    base = dict(rec["versions"][0])
    for v in range(2, 61):
        rec["versions"].append(
            {
                **base,
                "v": v,
                "source": "proposal",
                "accepted_at": f"2026-11-{(v % 28) + 1:02d}T00:00:00+00:00",
                "merge": None,
            }
        )
    rec["active_v"] = 60

    ws = await hass_ws_client(hass)
    detail = (await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid}))[
        "result"
    ]
    versions = detail["versions"]
    assert len(versions) == 60
    assert [row["v"] for row in versions] == list(range(60, 0, -1))
    assert "versions_truncated" not in detail
    # Exactly the six projection keys: no artefact, scores, params or states body.
    assert all(
        set(row) == {"v", "source", "accepted_at_ms", "active", "merge", "undoes_merge"}
        for row in versions
    )
    assert versions[0]["active"] is True


# --- Task 3: rename with the D-27 stale guard --------------------------------


async def _get_detail(ws: Any, uuid: str) -> dict[str, Any]:
    resp = await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
    assert resp["success"], resp
    return resp["result"]


def _device_entity_ids(
    hass: HomeAssistant, entry: Any, uuid: str
) -> tuple[str, str]:
    ent_reg = er.async_get(hass)
    power_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{uuid}_power"
    )
    energy_id = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{uuid}_energy"
    )
    assert power_id is not None and energy_id is not None
    return power_id, energy_id


def _registry_name(hass: HomeAssistant, power_id: str) -> str | None:
    ent = er.async_get(hass).async_get(power_id)
    assert ent is not None and ent.device_id is not None
    device = dr.async_get(hass).async_get(ent.device_id)
    return None if device is None else device.name


async def test_panel_rename_succeeds_with_the_name_expect_token(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """devices/rename matches the options flow's result and keeps entities (D-18, D-27)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)

    detail = await _get_detail(ws, uuid)
    name_expect = detail["name_expect"]
    rec = devices.record(uuid)
    assert name_expect == review_actions.device_name_token(entry, rec)
    assert isinstance(name_expect, str) and len(name_expect) == 16
    assert name_expect == name_expect.lower()

    power_id, energy_id = _device_entity_ids(hass, entry, uuid)
    energy_state_before = hass.states.get(energy_id).state

    resp = await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": uuid,
            "name": "Kettle 2",
            "expect": name_expect,
        },
    )
    assert resp["success"], resp
    await hass.async_block_till_done()

    sub = entry.get_subentries_of_type("device")[0]
    assert sub.title == "Kettle 2"
    assert sub.data["name"] == "Kettle 2"
    assert _registry_name(hass, power_id) == "Kettle 2"
    assert devices.record(uuid)["name"] == "Kettle 2"
    # Entity ids and the energy total are unchanged by a rename.
    assert _device_entity_ids(hass, entry, uuid) == (power_id, energy_id)
    assert hass.states.get(energy_id).state == energy_state_before
    # A fresh read carries a different token (the name moved).
    assert (await _get_detail(ws, uuid))["name_expect"] != name_expect


async def test_rename_stale_token_answers_conflict(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A rename carrying a token read before another rename conflicts and writes nothing (D-27)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)

    stale_token = (await _get_detail(ws, uuid))["name_expect"]
    power_id, energy_id = _device_entity_ids(hass, entry, uuid)
    energy_state_before = hass.states.get(energy_id).state

    # Another surface (here: the options flow's own path, no token) renames first.
    await review_actions.async_rename_device(hass, entry, hub, uuid, "Kettle 2")
    await hass.async_block_till_done()

    resp = await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": uuid,
            "name": "Kettle 3",
            "expect": stale_token,
        },
    )
    assert resp["success"] is False and resp["error"]["code"] == "conflict"
    # Nothing was overwritten.
    assert entry.get_subentries_of_type("device")[0].title == "Kettle 2"
    assert _registry_name(hass, power_id) == "Kettle 2"
    assert _device_entity_ids(hass, entry, uuid) == (power_id, energy_id)
    assert hass.states.get(energy_id).state == energy_state_before


async def test_rename_fresh_token_succeeds_after_a_conflict(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """After a conflict a fresh token renames successfully (D-27)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)

    stale = (await _get_detail(ws, uuid))["name_expect"]
    await review_actions.async_rename_device(hass, entry, hub, uuid, "Kettle 2")
    await hass.async_block_till_done()
    refused = await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": uuid,
            "name": "Kettle 3",
            "expect": stale,
        },
    )
    assert refused["success"] is False

    fresh = (await _get_detail(ws, uuid))["name_expect"]
    resp = await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": uuid,
            "name": "Kettle 3",
            "expect": fresh,
        },
    )
    assert resp["success"], resp
    await hass.async_block_till_done()
    assert entry.get_subentries_of_type("device")[0].title == "Kettle 3"


async def test_rename_concurrent_same_token_one_wins(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Two renames with the same token resolve to one success and one conflict (D-27)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)
    token = (await _get_detail(ws, uuid))["name_expect"]

    async def _rename(name: str) -> bool:
        try:
            await review_actions.async_rename_device(
                hass, entry, hub, uuid, name, expect=token
            )
            return True
        except review_actions.ProposalStale:
            return False

    outcomes = await asyncio.gather(_rename("Kettle 2"), _rename("Kettle 3"))
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 1


async def test_rename_options_flow_path_without_token_still_succeeds(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The options flow's rename (no token) keeps working after a panel rename (D-27)."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    hub = entry.runtime_data
    devices = hub.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)
    token = (await _get_detail(ws, uuid))["name_expect"]

    await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": uuid,
            "name": "Kettle 2",
            "expect": token,
        },
    )
    await hass.async_block_till_done()

    # The options flow's own path sends no token and still succeeds.
    await review_actions.async_rename_device(hass, entry, hub, uuid, "Kettle 3")
    await hass.async_block_till_done()
    sub = entry.get_subentries_of_type("device")[0]
    assert sub.title == "Kettle 3"
    # Parity: the subentry data carries exactly the D-03 keys.
    assert set(sub.data.keys()) == {"device_uuid", "name", "signature_id"}
    assert sub.data["name"] == "Kettle 3"


async def test_rename_refusals_name_invalid_conflict_and_schema(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """name_invalid, conflict and invalid_format are the only rename answers."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage, []
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)
    token = (await _get_detail(ws, uuid))["name_expect"]

    async def _rename(**fields: Any) -> dict[str, Any]:
        return await _send(
            ws,
            {
                "type": "powerguesser/devices/rename",
                "uuid": uuid,
                "expect": token,
                **fields,
            },
        )

    # A 257-character name and a whitespace-only name are name_invalid (the name
    # check answers before the token).
    assert (await _rename(name="x" * 257))["error"]["code"] == "name_invalid"
    assert (await _rename(name="   "))["error"]["code"] == "name_invalid"
    # An unknown uuid conflicts.
    unknown = await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": "no-such-uuid",
            "name": "Kettle 2",
            "expect": token,
        },
    )
    assert unknown["error"]["code"] == "conflict"
    # A retired and an unconfirmed device conflict.
    devices.record(uuid)["status"] = "retired"
    assert (await _rename(name="Kettle 2"))["error"]["code"] == "conflict"
    devices.record(uuid)["status"] = "unconfirmed"
    assert (await _rename(name="Kettle 2"))["error"]["code"] == "conflict"
    devices.record(uuid)["status"] = "confirmed"
    # An expect that is not exactly 16 characters is refused by the schema.
    short = await _send(
        ws,
        {
            "type": "powerguesser/devices/rename",
            "uuid": uuid,
            "name": "Kettle 2",
            "expect": "0" * 15,
        },
    )
    assert short["success"] is False and short["error"]["code"] == "invalid_format"
    # Nothing was renamed by any refusal.
    assert entry.get_subentries_of_type("device")[0].title == "Kettle"


def test_device_name_token_none_for_missing_retired_or_unconfirmed(
    hass_storage: dict[str, Any],
) -> None:
    """device_name_token never yields a token for a missing, retired or unconfirmed record."""
    assert review_actions.device_name_token(None, None) is None
    assert review_actions.device_name_token(None, {"status": "retired"}) is None
    assert review_actions.device_name_token(None, {"status": "unconfirmed"}) is None
    assert review_actions.device_name_token(None, "not-a-mapping") is None


