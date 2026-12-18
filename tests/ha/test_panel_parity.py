"""What the panel's review and proposal commands write (SC2, D-14).

The EXPECTED snapshots pin what the panel writes: after the panel's
``review/confirm``, ``review/rename``, ``review/dismiss`` and ``review/merge`` on
the seeded store, the visible list, the decision records and the device records
equal the normalised snapshot of that action. The same holds for
``devices/proposal/accept`` on the device record. The snapshots were first
proved equal to what the options flow wrote, before that flow was retired.
"""

import copy
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import REVIEW_STORE_KEY
from tests.conftest import (
    async_confirm_candidate,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)

# One name for both actions: both surfaces normalise it to this value.
MUTATION_NAME = "Wasserkocher"

ACTIONS = ("confirm", "rename", "dismiss", "merge")

# The normalised snapshot each action must produce on the seeded store.
# Timestamps, fingerprints and uuids are normalised away.
EXPECTED: dict[str, dict[str, Any]] = {
    "rename": {
        "visible": ["sig-oven", "sig-kettle", "sig-toaster"],
        "decisions": {
            "sig-kettle": {
                "status": "named",
                "name": MUTATION_NAME,
                "aliases": [],
                "merged_into": None,
            }
        },
        "devices": [],
    },
    "confirm": {
        "visible": ["sig-oven", "sig-toaster"],
        "decisions": {
            "sig-kettle": {
                "status": "named",
                "name": MUTATION_NAME,
                "aliases": [],
                "merged_into": None,
            }
        },
        "devices": [MUTATION_NAME],
    },
    "dismiss": {
        "visible": ["sig-oven", "sig-toaster"],
        "decisions": {
            "sig-kettle": {
                "status": "dismissed",
                "name": None,
                "aliases": [],
                "merged_into": None,
            }
        },
        "devices": [],
    },
    "merge": {
        "visible": ["sig-oven"],
        "decisions": {
            "sig-oven": {
                "status": "kept",
                "name": None,
                "aliases": ["sig-kettle", "sig-toaster"],
                "merged_into": None,
            },
            "sig-kettle": {
                "status": "merged",
                "name": None,
                "aliases": [],
                "merged_into": "sig-oven",
            },
            "sig-toaster": {
                "status": "merged",
                "name": None,
                "aliases": [],
                "merged_into": "sig-oven",
            },
        },
        "devices": [],
    },
}


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup_store(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    """Seed the kettle/oven/toaster store and set up the entry via the config flow."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    seed_candidates(
        hass_storage,
        [
            make_switched_candidate(
                "sig-oven", "Oven", rise_w=2000.0, train_share=0.085, val_share=0.079
            ),
            make_switched_candidate(
                "sig-kettle", "Kettle", rise_w=2200.0, train_share=0.052, val_share=0.048
            ),
            make_switched_candidate(
                "sig-toaster",
                "Toaster",
                rise_w=900.0,
                train_share=0.021,
                val_share=None,
                validated=False,
            ),
        ],
    )
    return await async_setup_via_flow(hass)


async def _run_panel(hass: HomeAssistant, ws: Any, action: str) -> None:
    """Run one action through the panel websocket commands (expect from review/list)."""
    await ws.send_json({"id": 1, "type": "powerguesser/review/list"})
    rows = (await ws.receive_json())["result"]["candidates"]
    tokens = {row["signature_id"]: row["expect"] for row in rows}
    if action in ("confirm", "rename"):
        message: dict[str, Any] = {
            "type": f"powerguesser/review/{action}",
            "signature_id": "sig-kettle",
            "expect": tokens["sig-kettle"],
            "name": MUTATION_NAME,
        }
    elif action == "dismiss":
        message = {
            "type": "powerguesser/review/dismiss",
            "signature_id": "sig-kettle",
            "expect": tokens["sig-kettle"],
        }
    else:  # merge: the target is the oven, the sources are kettle and toaster
        message = {
            "type": "powerguesser/review/merge",
            "signature_id": "sig-oven",
            "expect": tokens["sig-oven"],
            "sources": [
                {"signature_id": "sig-kettle", "expect": tokens["sig-kettle"]},
                {"signature_id": "sig-toaster", "expect": tokens["sig-toaster"]},
            ],
        }
    await ws.send_json({"id": 2, **message})
    answer = await ws.receive_json()
    assert answer["success"], answer


def _snapshot(entry: Any, hass_storage: dict[str, Any]) -> dict[str, Any]:
    """The surface-independent result snapshot: visible ids, decisions, device names."""
    hub = entry.runtime_data
    decisions = (
        hass_storage.get(REVIEW_STORE_KEY, {})
        .get("data", {})
        .get("decisions", {})
    )
    return {
        "visible": [
            c["signature_id"] for c in hub.learning.visible_candidates()
        ],
        "decisions": {
            sig: {
                "status": rec.get("status"),
                "name": rec.get("name"),
                "aliases": list(rec.get("aliases") or []),
                "merged_into": rec.get("merged_into"),
            }
            for sig, rec in decisions.items()
        },
        "devices": sorted(
            sub.title for sub in entry.get_subentries_of_type("device")
        ),
    }


@pytest.mark.parametrize("action", ACTIONS)
async def test_panel_action_store_result(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    action: str,
) -> None:
    """Each panel review command leaves the store in the snapshot EXPECTED for it (SC2)."""
    entry = await _setup_store(hass, hass_storage, energy_manager, std_prefs)

    await _run_panel(hass, await hass_ws_client(hass), action)
    await hass.async_block_till_done()

    assert _snapshot(entry, hass_storage) == EXPECTED[action]


# --- Plan 13-06: proposal accept through the shared review_actions backend ---

PROPOSAL_AT = "2026-11-19T00:00:00Z"


async def _setup_device_with_proposal(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> tuple[Any, str]:
    """Set up the store, confirm the kettle and seed a pending proposal (D-03)."""
    entry = await _setup_store(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    await async_confirm_candidate(hass, entry, "sig-kettle", MUTATION_NAME)
    uuid = hub.devices.device_for_signature("sig-kettle")
    await hub.devices.async_set_proposal(
        uuid,
        copy.deepcopy(hub.devices.record(uuid)["versions"][0]["artefact"]),
        run_id="run-parity",
        proposed_at=PROPOSAL_AT,
        trained_at=PROPOSAL_AT,
    )
    return entry, uuid


async def _run_proposal_accept_panel(hass: HomeAssistant, ws: Any, uuid: str) -> None:
    await ws.send_json(
        {
            "id": 1,
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": PROPOSAL_AT,
        }
    )
    answer = await ws.receive_json()
    assert answer["success"], answer


def _device_record_snapshot(entry: Any, uuid: str) -> dict[str, Any]:
    rec = entry.runtime_data.devices.record(uuid)
    return {
        "versions": [v["v"] for v in rec["versions"]],
        "active_v": rec["active_v"],
        "pending": rec["pending_proposal"],
    }


async def test_panel_proposal_accept_store_result(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The panel's accept leaves the device record with version 2 active and no pending proposal (D-03)."""
    entry, uuid = await _setup_device_with_proposal(
        hass, hass_storage, energy_manager, std_prefs
    )

    await _run_proposal_accept_panel(hass, await hass_ws_client(hass), uuid)
    await hass.async_block_till_done()

    assert _device_record_snapshot(entry, uuid) == {
        "versions": [1, 2],
        "active_v": 2,
        "pending": None,
    }
