"""Panel vs options-flow parity for the review mutations (SC2, D-14).

Plan 10-07 Task 1: the panel's ``review/confirm`` and ``review/rename`` call the
same ``review_actions`` functions the options flow calls, so the visible list,
the decision records and the device records after an action equal those of the
options-flow path on the same seeded store. Parametrized over surface in
(``panel``, ``options_flow``) and action in (``confirm``, ``rename``); plan 10-08
adds ``dismiss`` and ``merge`` to the same parametrization.
"""

import copy
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import REVIEW_STORE_KEY
from tests.conftest import (
    async_confirm_candidate,
    async_open_options_step,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)

# One name for both actions: both surfaces normalise it to this value.
MUTATION_NAME = "Wasserkocher"

SURFACES = ("panel", "options_flow")
ACTIONS = ("confirm", "rename", "dismiss", "merge")

# The normalised snapshot each action must produce on the seeded store, whatever
# the surface. Timestamps, fingerprints and uuids are normalised away.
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
    """Seed the kettle/oven/toaster store and set up the entry via the flow."""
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


async def _run_options(hass: HomeAssistant, entry: Any, action: str) -> None:
    """Run one action through the options flow steps."""
    if action == "confirm":
        await async_confirm_candidate(hass, entry, "sig-kettle", MUTATION_NAME)
        return
    if action == "merge":
        res_review = await async_open_options_step(hass, entry, "review")
        res_cand = await hass.config_entries.options.async_configure(
            res_review["flow_id"], {"candidate": "sig-oven"}
        )
        res_merge = await hass.config_entries.options.async_configure(
            res_cand["flow_id"], {"next_step_id": "merge"}
        )
        await hass.config_entries.options.async_configure(
            res_merge["flow_id"], {"sources": ["sig-kettle", "sig-toaster"]}
        )
        return
    if action == "dismiss":
        res_review = await async_open_options_step(hass, entry, "review")
        res_cand = await hass.config_entries.options.async_configure(
            res_review["flow_id"], {"candidate": "sig-kettle"}
        )
        await hass.config_entries.options.async_configure(
            res_cand["flow_id"], {"next_step_id": "dismiss"}
        )
        return
    res_review = await async_open_options_step(hass, entry, "review")
    res_cand = await hass.config_entries.options.async_configure(
        res_review["flow_id"], {"candidate": "sig-kettle"}
    )
    res_rename = await hass.config_entries.options.async_configure(
        res_cand["flow_id"], {"next_step_id": "rename"}
    )
    await hass.config_entries.options.async_configure(
        res_rename["flow_id"], {"name": MUTATION_NAME}
    )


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
@pytest.mark.parametrize("surface", SURFACES)
async def test_panel_and_options_flow_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    surface: str,
    action: str,
) -> None:
    """Panel and options flow produce the same store result for confirm and rename (SC2)."""
    entry = await _setup_store(hass, hass_storage, energy_manager, std_prefs)

    if surface == "panel":
        await _run_panel(hass, await hass_ws_client(hass), action)
    else:
        await _run_options(hass, entry, action)
    await hass.async_block_till_done()

    assert _snapshot(entry, hass_storage) == EXPECTED[action]


# --- Plan 13-06: proposal accept parity through the shared review_actions backend ---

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


async def _run_proposal_accept_options(hass: HomeAssistant, entry: Any, uuid: str) -> None:
    res_review = await async_open_options_step(hass, entry, "review")
    res_dev = await hass.config_entries.options.async_configure(
        res_review["flow_id"], {"candidate": f"device_{uuid}"}
    )
    await hass.config_entries.options.async_configure(
        res_dev["flow_id"], {"next_step_id": "accept_update"}
    )


def _device_record_snapshot(entry: Any, uuid: str) -> dict[str, Any]:
    rec = entry.runtime_data.devices.record(uuid)
    return {
        "versions": [v["v"] for v in rec["versions"]],
        "active_v": rec["active_v"],
        "pending": rec["pending_proposal"],
    }


@pytest.mark.parametrize("surface", SURFACES)
async def test_panel_and_options_flow_proposal_accept_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    surface: str,
) -> None:
    """Accepting the same proposal through either surface leaves an identical device record (D-03)."""
    entry, uuid = await _setup_device_with_proposal(
        hass, hass_storage, energy_manager, std_prefs
    )

    if surface == "panel":
        await _run_proposal_accept_panel(hass, await hass_ws_client(hass), uuid)
    else:
        await _run_proposal_accept_options(hass, entry, uuid)
    await hass.async_block_till_done()

    assert _device_record_snapshot(entry, uuid) == {
        "versions": [1, 2],
        "active_v": 2,
        "pending": None,
    }
