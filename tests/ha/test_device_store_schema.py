"""Cross-plan schema-drift guard for the device Stores (D-11 costly contract).

The cold Store (powerguesser.devices v1) record key set and the hot Store
(powerguesser.device_state v1) top-level keys are pinned here. Plans 04-05..04-12
fill values into these keys and never add record keys; this test must be re-run
by every plan that writes device records.
"""

from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import (
    DEVICES_STORE_KEY,
    DEVICES_STORE_VERSION,
    DEVICE_STATE_STORE_KEY,
)

from tests.conftest import (
    async_confirm_candidate,
    make_switched_candidate,
    seed_candidates,
)
from tests.ha.test_device_confirm import _setup_entry

# The complete v1 device-record key set (Plan 04-03 interfaces block).
# Plan 05-04 deliberately adds exactly one key, "validation" (D-06 per-device
# validation state: the derived class today, drift and rejected proposals in
# 05-05/05-06); plans never add further record keys (RESEARCH Pitfall 8).
# Plan 14-01 deliberately adds exactly one further key, "pending_merge" (the
# D-01 pending-merge marker, {} = none).
# Plan 16-09 deliberately adds exactly one further key, "category_override" (the
# D-12 user category of a confirmed device, {} = none; the Plan 14-01 precedent).
DEVICE_RECORD_KEYS = {
    "name",
    "signature_id",
    "aliases",
    "kind",
    "preview",
    "status",
    "retired_into",
    "subentry_id",
    "versions",
    "active_v",
    "pending_proposal",
    "created_at",
    "alias_artefacts",
    "pending_refit",
    "last_refit",
    "validation",
    "pending_merge",
    "category_override",
}

# Plan 14-01 adds exactly one version key, "merge" (a merge version's
# {sources, prev_v, rolled_back_at} provenance; None on every other version).
VERSION_KEYS = {"v", "artefact", "trained_at", "scores", "accepted_at", "source", "merge"}


async def test_device_store_schema(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Cold and hot Stores carry exactly the v1 key sets; missing keys get defaults."""
    c_kettle = make_switched_candidate(
        "sig-kettle", "Kettle", rise_w=2000.0, train_share=0.052, val_share=0.048
    )
    seed_candidates(hass_storage, [c_kettle])

    # A stored record from before alias_artefacts/pending_refit/last_refit existed
    legacy_uuid = "b" * 32
    legacy_rec = {
        "name": "Legacy",
        "signature_id": "sig-legacy",
        "aliases": [],
        "kind": "switched",
        "preview": False,
        "status": "confirmed",
        "retired_into": None,
        "subentry_id": None,
        "versions": [],
        "active_v": 0,
        "pending_proposal": None,
        "created_at": "2026-11-10T12:00:00Z",
    }
    hass_storage[DEVICES_STORE_KEY] = {
        "version": DEVICES_STORE_VERSION,
        "minor_version": 1,
        "key": DEVICES_STORE_KEY,
        "data": {"devices": {legacy_uuid: legacy_rec}},
    }
    entry = await _setup_entry(hass, energy_manager, std_prefs)
    devices = entry.runtime_data.devices

    # The loaded legacy record gains the missing keys with their defaults
    legacy = devices.record(legacy_uuid)
    assert legacy is not None
    assert set(legacy.keys()) == DEVICE_RECORD_KEYS
    assert legacy["alias_artefacts"] == {}
    assert legacy["pending_refit"] is False
    assert legacy["last_refit"] is None
    # Plan 05-04: a record stored before the validation key existed loads
    # with the default empty dict.
    assert legacy["validation"] == {}
    # Plan 14-01: a record stored before the pending_merge key existed loads
    # with the default empty marker.
    assert legacy["pending_merge"] == {}
    # Plan 16-09: a record stored before the category_override key existed loads
    # with the default empty dict.
    assert legacy["category_override"] == {}

    # Confirm Kettle (the only candidate; the review list then holds only the
    # confirmed device entry as a form, Review contract C2 / Plan 04-10)
    uuid = await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    assert uuid == devices.device_for_signature("sig-kettle")
    assert entry.runtime_data.learning.visible_candidates() == []
    assert [e["option_value"] for e in devices.confirmed_entries()] == [
        f"device_{uuid}"
    ]
    stored = hass_storage[DEVICES_STORE_KEY]["data"]["devices"][uuid]
    assert set(stored.keys()) == DEVICE_RECORD_KEYS
    assert set(stored["versions"][0].keys()) == VERSION_KEYS
    assert stored["status"] == "confirmed"
    assert stored["active_v"] == 1
    assert stored["alias_artefacts"] == {}
    assert stored["pending_refit"] is False
    assert stored["last_refit"] is None
    assert stored["pending_proposal"] is None
    assert stored["category_override"] == {}

    # Hot Store: exact top-level keys; both Stores stay at version 1.
    # Plan 05-05 deliberately adds the "drift" key (D-15 live drift evidence,
    # RESEARCH Pattern 4).
    hot = hass_storage[DEVICE_STATE_STORE_KEY]["data"]
    assert set(hot.keys()) == {"energy_wh", "detector", "drift"}
    assert hot["energy_wh"][uuid] == 0.0
    assert hass_storage[DEVICES_STORE_KEY]["version"] == DEVICES_STORE_VERSION
    assert hass_storage[DEVICE_STATE_STORE_KEY]["version"] == DEVICES_STORE_VERSION


async def test_merge_provenance_survives_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A stored merge version's provenance is byte-identical after async_load
    (Plan 14-01, Pitfall 2): exactly {sources, prev_v, rolled_back_at}, every
    other version carries merge None, and the record has pending_merge {}."""
    import copy

    cand = make_switched_candidate("sig-merge", "Merge Probe")
    artefact = {k: v for k, v in cand.items() if k not in ("fingerprint",)}
    artefact.pop("scores", None)
    merge = {
        "sources": [
            {
                "signature_id": "sig-absorbed",
                "name": "Absorbed",
                "artefact": {"signature_id": "sig-absorbed"},
                "pre_merge": None,
            }
        ],
        "prev_v": 1,
        "rolled_back_at": None,
    }
    uuid = "e" * 32
    record = {
        "name": "Merge Probe",
        "signature_id": "sig-merge",
        "aliases": ["sig-absorbed"],
        "kind": "switched",
        "preview": False,
        "status": "confirmed",
        "retired_into": None,
        "subentry_id": None,
        "versions": [
            {
                "v": 1,
                "artefact": copy.deepcopy(artefact),
                "trained_at": "2026-11-10T12:00:00Z",
                "scores": {},
                "accepted_at": "2026-11-10T12:00:00Z",
                "source": "confirm",
                "merge": None,
            },
            {
                "v": 2,
                "artefact": copy.deepcopy(artefact),
                "trained_at": "2026-11-11T12:00:00Z",
                "scores": {},
                "accepted_at": "2026-11-11T12:00:00Z",
                "source": "merge",
                "merge": copy.deepcopy(merge),
            },
        ],
        "active_v": 2,
        "pending_proposal": None,
        "created_at": "2026-11-10T12:00:00Z",
        "alias_artefacts": {"sig-absorbed": copy.deepcopy(artefact)},
        "pending_refit": False,
        "last_refit": None,
        "validation": {},
        "pending_merge": {},
    }
    hass_storage[DEVICES_STORE_KEY] = {
        "version": DEVICES_STORE_VERSION,
        "minor_version": 1,
        "key": DEVICES_STORE_KEY,
        "data": {"devices": {uuid: record}},
    }
    entry = await _setup_entry(hass, energy_manager, std_prefs)
    devices = entry.runtime_data.devices

    loaded = devices.record(uuid)
    assert loaded is not None
    assert set(loaded.keys()) == DEVICE_RECORD_KEYS
    assert loaded["pending_merge"] == {}
    assert len(loaded["versions"]) == 2
    for version in loaded["versions"]:
        assert set(version.keys()) == VERSION_KEYS
    assert loaded["versions"][0]["merge"] is None
    assert loaded["versions"][1]["merge"] == merge
