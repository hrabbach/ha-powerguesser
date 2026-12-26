"""Tests for retired devices and for merging candidates into a confirmed device (D-12, D-23, OUT-02, OUT-05).

Release 0.7.0 could merge one confirmed device into another and retire the
absorbed one in place; 0.8.0 has no writer for that state (D-07), but a record
that 0.7.0 retired is still read. These tests build such a record with
``async_mark_retired`` (conftest): its status is ``retired`` with
``retired_into`` the survivor, its signature and aliases are aliases of the
survivor (identity routing only, never detection), its power sensor is
unavailable (reason "retired"), its energy sensor keeps its last value with the
``retired`` attribute and neither energy counter moves. A retired device is
never listed in the panel; Plan 04-11 Task 2 adds the retired lifecycle tests
(Energy-dashboard Repairs hint, reload, deletion, later learning runs).

Merging a candidate into a confirmed device (Plan 04-12 and later) runs on
``review_actions.async_merge_device``, the code the panel's merge command calls,
and the merge, undo and rollback read models come from the devices commands.
"""

import copy
import itertools
import json
import math
from pathlib import Path
from datetime import timedelta
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import (
    CANDIDATE_DECORATION_KEYS,
    DOMAIN,
)
from tests.conftest import (
    async_confirm_candidate,
    async_mark_retired,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    mock_llm,
    seed_candidates,
)
from tests.fixtures.learning.fake_llm import chat_completion
from tests.ha.test_merge_outcomes import _install_refit
from tests.ha.test_merge_undo import (
    _accept_a_merge,
    _gated_verdict,
    _setup_confirmed_kettle,
    _start_marker_merge,
)

GRID_S = 30


def _aligned_move(freezer: Any, grid_s: int = GRID_S) -> None:
    """Move the freezer to the next epoch multiple of the grid."""
    now = dt_util.utcnow().timestamp()
    aligned = math.ceil(now / grid_s) * grid_s
    freezer.move_to(dt_util.utc_from_timestamp(aligned))


def _pin_grid(entry: ConfigEntry, grid_s: int = GRID_S) -> None:
    """Publish a profile snapshot pinning the D-26 grid."""
    from custom_components.powerguesser.engine.intervals import (
        ProfileSnapshot,
        gate,
    )

    enabled, disabled = gate(float(grid_s), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(grid_s),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


async def _tick(hass: HomeAssistant, freezer: Any, seconds: int) -> None:
    """Advance the freezer and fire the time-changed event."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def _drive_grid(hass: HomeAssistant, freezer: Any, n: int, grid_s: int = GRID_S) -> None:
    """Advance n full grid steps via the 10 s tick path."""
    for _ in range(n * 3):
        await _tick(hass, freezer, 10)


async def _load_on(hass: HomeAssistant, freezer: Any, grid_w: float) -> None:
    """Raise grid power by one device's step and settle three grid points.

    Ages the gross sources past the aligner's on-change window (45 s, D-19)
    first: the initial samples carry the real pre-alignment timestamp, so
    without the ageing the settle release can land on the last drive tick,
    where the raised value is overwritten by the base value before any grid
    point drains — the device then never sees the step (flaky energy 0).
    """
    await _drive_grid(hass, freezer, 2)
    async_set_power(hass, "sensor.grid_power", grid_w)
    await hass.async_block_till_done()
    await _drive_grid(hass, freezer, 3)


async def _load_off(hass: HomeAssistant, freezer: Any) -> None:
    """Return grid power to base load and settle three grid points."""
    async_set_power(hass, "sensor.grid_power", 500)
    await hass.async_block_till_done()
    await _drive_grid(hass, freezer, 3)


async def _setup_two_devices(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> tuple[ConfigEntry, dict[str, tuple[str, str, str]]]:
    """Entry with two confirmed devices (Kettle 2000 W, Water heater 3000 W).

    Returns (entry, {label: (power_eid, energy_eid, device_uuid)}).
    """
    seed_candidates(
        hass_storage,
        [
            make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0),
            make_switched_candidate("sig-heater", "Water heater", rise_w=3000.0),
        ],
    )
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    entities: dict[str, tuple[str, str, str]] = {}
    for sig_id, label in (("sig-kettle", "Kettle"), ("sig-heater", "Water heater")):
        await async_confirm_candidate(hass, entry, sig_id, label)
        sub = next(s for s in entry.get_subentries_of_type("device") if s.title == label)
        dev_uuid = sub.data["device_uuid"]
        power_eid = ent_reg.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{dev_uuid}_power"
        )
        energy_eid = ent_reg.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{dev_uuid}_energy"
        )
        assert power_eid is not None and energy_eid is not None
        entities[label] = (power_eid, energy_eid, dev_uuid)
    return entry, entities


_IDS = itertools.count(1)


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    """One admin websocket command; its result."""
    await ws.send_json({"id": next(_IDS), **message})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]


async def _device_rows(ws: Any) -> list[dict[str, Any]]:
    """The panel's devices list: one row per confirmed device."""
    return (await _send(ws, {"type": "powerguesser/devices/list"}))["devices"]


async def _detail(ws: Any, dev_uuid: str) -> dict[str, Any]:
    """The panel's device detail: merge candidates, pending merge, undo and versions."""
    return await _send(ws, {"type": "powerguesser/devices/detail", "uuid": dev_uuid})


async def _retire(
    hass: HomeAssistant, entry: ConfigEntry, target_uuid: str, source_uuid: str
) -> None:
    """Leave the source retired into the target, as a 0.7.0 merge did (D-07)."""
    await async_mark_retired(entry.runtime_data, source_uuid, target_uuid)
    await hass.async_block_till_done()


def _state(hass: HomeAssistant, entity_id: str) -> Any:
    return hass.states.get(entity_id)


def _energy_kwh(hass: HomeAssistant, entity_id: str) -> float:
    return float(_state(hass, entity_id).state)


async def test_retired_power_unavailable_energy_frozen(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """After the merge: the retired device's power sensor is unavailable, its
    energy sensor keeps exactly its pre-merge value with retired true, and a
    later run of its load moves neither counter."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    devices = entry.runtime_data.devices
    power_a, energy_a, uuid_a = entities["Kettle"]
    power_b, energy_b, uuid_b = entities["Water heater"]

    await _load_on(hass, freezer, 3500)
    await _load_off(hass, freezer)
    energy_b_before = _energy_kwh(hass, energy_b)
    energy_a_before = _energy_kwh(hass, energy_a)
    assert energy_b_before > 0.0

    await _retire(hass, entry, uuid_a, uuid_b)
    devices = entry.runtime_data.devices

    # Power unavailable, energy frozen at the pre-merge value. (HA does not
    # write custom attributes of an unavailable entity, so the power sensor's
    # retired flag is asserted at the runtime seam; the energy sensor is
    # available and carries it on the state.)
    assert _state(hass, power_b).state == "unavailable"
    energy_state = _state(hass, energy_b)
    assert energy_state.state != "unavailable"
    assert float(energy_state.state) == pytest.approx(energy_b_before, abs=1e-6)
    assert energy_state.attributes["retired"] is True
    assert devices.attributes(uuid_b)["retired"] is True

    # A later run of the absorbed load is not modelled: neither counter moves.
    await _load_on(hass, freezer, 3500)
    await _drive_grid(hass, freezer, 4)
    assert float(_state(hass, energy_a).state) == pytest.approx(
        energy_a_before, abs=1e-6
    )
    assert float(_state(hass, energy_b).state) == pytest.approx(
        energy_b_before, abs=1e-6
    )
    assert _state(hass, power_a).state != "unavailable"
    await _load_off(hass, freezer)

    # The survivor still detects its own load.
    await _load_on(hass, freezer, 2500)
    assert float(_state(hass, power_a).state) == pytest.approx(2000.0, abs=1.0)
    await _load_off(hass, freezer)


async def test_device_menu_merge_needs_a_source(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """With one confirmed device and no visible candidate the device detail has
    no merge candidate to add; another confirmed device is no source (D-07);
    a visible switched candidate is one."""
    seed_candidates(
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
    )
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()

    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    uuid_kettle = sub.data["device_uuid"]

    ws = await hass_ws_client(hass)
    detail = await _detail(ws, uuid_kettle)
    assert detail["merge_candidates"] == []

    # Confirm a second device: another confirmed device is not a merge source.
    devices = entry.runtime_data.devices
    await devices.async_confirm(
        make_switched_candidate("sig-heater", "Water heater", rise_w=3000.0),
        "Water heater",
        preview=False,
        trained_at=None,
    )
    detail = await _detail(ws, uuid_kettle)
    assert detail["merge_candidates"] == []
    uuid_heater = entry.runtime_data.devices.device_for_signature("sig-heater")
    detail_heater = await _detail(ws, uuid_heater)
    assert detail_heater["merge_candidates"] == []

    # A visible switched candidate is a source for either device.
    sup = entry.runtime_data.learning
    record = sup._candidates_record
    record["candidates"] = [
        *record["candidates"],
        make_switched_candidate("sig-kettle-2", "Kettle 2nd", rise_w=2150.0),
    ]
    sup.candidates = record["candidates"]
    detail = await _detail(ws, uuid_kettle)
    assert [row["signature_id"] for row in detail["merge_candidates"]] == ["sig-kettle-2"]
    detail_heater = await _detail(ws, uuid_heater)
    assert [row["signature_id"] for row in detail_heater["merge_candidates"]] == [
        "sig-kettle-2"
    ]


async def test_retired_not_listed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A retired device is not listed in the panel: neither as a device row nor
    through its signature id."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    uuid_a = entities["Kettle"][2]
    uuid_b = entities["Water heater"][2]

    await _retire(hass, entry, uuid_a, uuid_b)

    ws = await hass_ws_client(hass)
    values = [row["uuid"] for row in await _device_rows(ws)]
    assert values == [uuid_a]
    candidate_ids = [
        row["signature_id"]
        for row in (await _send(ws, {"type": "powerguesser/review/list"}))["candidates"]
    ]
    assert "sig-heater" not in candidate_ids
    assert uuid_b not in values


async def test_retired_availability_polarity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Availability polarity (D-12, D-33/D-34): a retired device reads
    "retired" with its power sensor unavailable and its energy sensor available
    at the frozen total — before and while the step type is disabled. A
    confirmed device under a disabled step type reads disabled_interval with
    its power sensor unavailable and its energy available, and the
    detection_interval_too_slow issue names it but not the retired device."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    power_a, energy_a, uuid_a = entities["Kettle"]
    power_b, energy_b, uuid_b = entities["Water heater"]

    await _load_on(hass, freezer, 3500)
    await _load_off(hass, freezer)
    energy_b_before = _energy_kwh(hass, energy_b)
    assert energy_b_before > 0.0

    # Before the merge the retired reason does not exist; the devices are healthy.
    devices = entry.runtime_data.devices
    assert devices.unavailable_reason(uuid_b) is None

    await _retire(hass, entry, uuid_a, uuid_b)
    assert devices.unavailable_reason(uuid_b) == "retired"
    assert devices.power_available(uuid_b) is False
    assert devices.energy_available(uuid_b) is True

    # Disable the step type (a 60 s effective interval gates STEP off, D-34).
    _pin_grid(entry, 60)
    await hass.async_block_till_done()

    # Retired device: still "retired", power unavailable, energy available.
    assert devices.unavailable_reason(uuid_b) == "retired"
    assert _state(hass, power_b).state == "unavailable"
    energy_state = _state(hass, energy_b)
    assert energy_state.state != "unavailable"
    assert float(energy_state.state) == pytest.approx(energy_b_before, abs=1e-6)

    # Confirmed device: disabled_interval, power unavailable, energy available.
    assert devices.unavailable_reason(uuid_a) == "disabled_interval"
    assert _state(hass, power_a).state == "unavailable"
    assert _state(hass, energy_a).state != "unavailable"

    # The D-34 issue names the confirmed device and not the retired one.
    issue_reg = ir.async_get(hass)
    issue = issue_reg.async_get_issue(DOMAIN, "detection_interval_too_slow")
    assert issue is not None
    assert issue.translation_placeholders is not None
    assert "Kettle" in issue.translation_placeholders["devices"]
    assert "Water heater" not in issue.translation_placeholders["devices"]


# --- Task 2: a retired device stays honest over time (TDD, D-12) ------------


def _kettle_and_heater_responder() -> Any:
    """Responder proposing two switched devices: kettle (~2000 W) + water heater (~3000 W)."""

    def _responder(data: Any) -> dict[str, Any]:
        from tests.ha.test_device_proposals import _digest_from_request

        digest = _digest_from_request(data)
        clusters = digest["clusters"]
        ck = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 2000))["id"]
        cw = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 3000))["id"]
        prop = {
            "analysis": "Kettle and water heater.",
            "schema_version": 1,
            "devices": [
                {
                    "ref": "d1",
                    "label": "Kettle",
                    "category": "kettle",
                    "tracker_kind": "switched",
                    "member_clusters": [ck],
                    "states": [
                        {"name": "heat", "cluster_ref": ck, "role": "main"}
                    ],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "2kW resistive step typical of a kettle.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                },
                {
                    "ref": "d2",
                    "label": "Water heater",
                    "category": "water_heater",
                    "tracker_kind": "switched",
                    "member_clusters": [cw],
                    "states": [
                        {"name": "tank", "cluster_ref": cw, "role": "main"}
                    ],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "3kW resistive step typical of a water heater.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                },
            ],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    return _responder


def _changed_kettle_and_heater_responder() -> Any:
    """Run-2 responder: the kettle device is proposed with a changed state
    (its artefact differs from the confirmed version -> a proposal), and the
    water-heater load is proposed again (its artefact matches the absorbed
    signature). Each device claims its own cluster."""

    def _responder(data: Any) -> dict[str, Any]:
        from tests.ha.test_device_proposals import _digest_from_request

        digest = _digest_from_request(data)
        clusters = digest["clusters"]
        ck = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 2000))["id"]
        cw = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 3000))["id"]
        prop = {
            "analysis": "Kettle state renamed; water heater still present.",
            "schema_version": 1,
            "devices": [
                {
                    "ref": "d1",
                    "label": "Kettle",
                    "category": "kettle",
                    "tracker_kind": "switched",
                    "member_clusters": [ck],
                    "states": [
                        {"name": "boil", "cluster_ref": ck, "role": "main"}
                    ],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "2kW resistive step, state renamed after refit.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                },
                {
                    "ref": "d2",
                    "label": "Water heater",
                    "category": "water_heater",
                    "tracker_kind": "switched",
                    "member_clusters": [cw],
                    "states": [
                        {"name": "tank", "cluster_ref": cw, "role": "main"}
                    ],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "3kW resistive step typical of a water heater.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                },
            ],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    return _responder


async def test_retired_energy_in_prefs_raises_and_clears_issue(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A retired device whose energy entity is still in Energy prefs
    device_consumption raises retired_device_in_energy_<uuid> naming both
    devices; removing it from the prefs clears the issue; a confirmed device
    never raises it."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    _power_a, energy_a, uuid_a = entities["Kettle"]
    _power_b, energy_b, uuid_b = entities["Water heater"]
    devices = entry.runtime_data.devices
    issue_reg = ir.async_get(hass)

    # The confirmed device's energy entity in the prefs raises nothing.
    prefs = copy.deepcopy(std_prefs)
    prefs["device_consumption"].append(
        {"stat_consumption": energy_b, "name": "Water heater"}
    )
    await energy_manager.async_update(prefs)
    await hass.async_block_till_done()
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_b}")
        is None
    )

    await _retire(hass, entry, uuid_a, uuid_b)

    # Retired and still listed: WARNING issue naming both devices.
    issue = issue_reg.async_get_issue(
        DOMAIN, f"retired_device_in_energy_{uuid_b}"
    )
    assert issue is not None
    assert issue.severity == ir.IssueSeverity.WARNING
    assert issue.translation_placeholders["name"] == "Water heater"
    assert issue.translation_placeholders["entity"] == energy_b
    assert issue.translation_placeholders["target"] == "Kettle"
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_a}")
        is None
    )

    # Removing the entity from the prefs clears the issue.
    prefs2 = copy.deepcopy(prefs)
    prefs2["device_consumption"] = [
        item
        for item in prefs2["device_consumption"]
        if item.get("stat_consumption") != energy_b
    ]
    await energy_manager.async_update(prefs2)
    await hass.async_block_till_done()
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_b}")
        is None
    )


async def test_retired_device_survives_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Reload: the retired device's energy state is the same value, its power
    sensor is still unavailable and the Energy-dashboard issue state is
    unchanged."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    power_b, energy_b, uuid_b = entities["Water heater"]
    uuid_a = entities["Kettle"][2]

    await _load_on(hass, freezer, 3500)
    await _load_off(hass, freezer)
    energy_before = _energy_kwh(hass, energy_b)

    prefs = copy.deepcopy(std_prefs)
    prefs["device_consumption"].append(
        {"stat_consumption": energy_b, "name": "Water heater"}
    )
    await energy_manager.async_update(prefs)
    await hass.async_block_till_done()

    await _retire(hass, entry, uuid_a, uuid_b)
    issue_reg = ir.async_get(hass)
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_b}")
        is not None
    )

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert _state(hass, power_b).state == "unavailable"
    assert float(_state(hass, energy_b).state) == pytest.approx(
        energy_before, abs=1e-6
    )
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_b}")
        is not None
    )


async def test_delete_retired_device_removes_record_no_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Deleting the retired device's subentry removes its record entirely (no
    candidate returns to the review list), the survivor keeps the alias and the
    retired-device Repairs issue is deleted."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    _power_a, energy_a, uuid_a = entities["Kettle"]
    _power_b, energy_b, uuid_b = entities["Water heater"]
    devices = entry.runtime_data.devices

    prefs = copy.deepcopy(std_prefs)
    prefs["device_consumption"].append(
        {"stat_consumption": energy_b, "name": "Water heater"}
    )
    await energy_manager.async_update(prefs)
    await hass.async_block_till_done()

    await _retire(hass, entry, uuid_a, uuid_b)
    issue_reg = ir.async_get(hass)
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_b}")
        is not None
    )

    # The user deletes the retired device under Settings.
    sub = next(
        s
        for s in entry.get_subentries_of_type("device")
        if s.data.get("device_uuid") == uuid_b
    )
    hass.config_entries.async_remove_subentry(entry, sub.subentry_id)
    await hass.async_block_till_done()

    # The record is removed entirely; nothing returns to Review.
    assert devices.record(uuid_b) is None
    ws = await hass_ws_client(hass)
    values = [row["uuid"] for row in await _device_rows(ws)]
    values += [
        row["signature_id"]
        for row in (await _send(ws, {"type": "powerguesser/review/list"}))["candidates"]
    ]
    assert uuid_b not in values
    assert "sig-heater" not in values

    # The survivor keeps the absorbed alias; the issue for B is deleted.
    assert "sig-heater" in devices.record(uuid_a)["aliases"]
    assert (
        issue_reg.async_get_issue(DOMAIN, f"retired_device_in_energy_{uuid_b}")
        is None
    )


# --- Plan 04-12: merging an unconfirmed candidate into a confirmed device
# retrains it locally over the union of both signatures' episodes (D-13) -----


async def test_merge_candidate_into_device_holds_a_marker_not_a_version(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
) -> None:
    """Merging a duplicate kettle candidate into the confirmed Kettle device records
    ONE pending-merge marker and nothing else (D-01): the device's versions, active
    version, aliases, alias artefacts and energy total are byte-identical before
    Accept. The refit turns the marker into a source "merge" proposal; only Accept
    writes the merge version, the alias and the Review decision (MRG-05)."""
    from tests.conftest import async_fill_synth_buffer
    from tests.fixtures.learning.synth import SynthSpec

    cand_main = make_switched_candidate("sig-kettle-2k", "Kettle", rise_w=2000.0)
    # Narrow, fitted-style boxes so the refit re-fits around the same runs.
    st = cand_main["states"][0]
    tight_rise = {"lo": 1950.0, "p50": 2000.0, "hi": 2050.0}
    st["rise_w"] = dict(tight_rise)
    st["fall_w"] = dict(tight_rise)
    st["plateau_w"] = dict(tight_rise)
    st["dur_s"] = {"lo": 160.0, "p50": 180.0, "hi": 200.0}
    cand_main["fingerprint"] = {"kind": "switched", "states": [st]}
    seed_candidates(
        hass_storage,
        [
            cand_main,
            make_switched_candidate("sig-kettle-2150", "Kettle 2nd", rise_w=2150.0),
        ],
    )
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22))
    await hass.async_block_till_done()

    await async_confirm_candidate(hass, entry, "sig-kettle-2k", "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning

    await _load_on(hass, freezer, 2500)
    # DET-09 holds switched energy until dur.lo (160 s) or a verified fall.
    # _load_on gives 3 grid steps (90 s); hold the kettle ON 3 more grid steps
    # (6 total = 180 s >= dur.lo) so the pending bucket commits while ON.
    await _drive_grid(hass, freezer, 3)
    await _load_off(hass, freezer)
    ent_reg = er.async_get(hass)
    energy_eid = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{dev_uuid}_energy"
    )
    energy_before = _energy_kwh(hass, energy_eid)
    assert energy_before > 0.0
    rec_before = copy.deepcopy(devices.record(dev_uuid))

    # Merge the unconfirmed candidate into the device through the Review flow.
    await _merge_candidate(hass, entry, dev_uuid)

    # D-01: nothing but the marker moved.
    rec = devices.record(dev_uuid)
    assert rec["versions"] == rec_before["versions"]
    assert rec["active_v"] == rec_before["active_v"]
    assert rec["aliases"] == rec_before["aliases"]
    assert rec["alias_artefacts"] == rec_before["alias_artefacts"]
    marker = devices.pending_merge(dev_uuid)
    assert marker is not None
    assert marker["base_v"] == rec_before["active_v"]
    assert [s["signature_id"] for s in marker["sources"]] == ["sig-kettle-2150"]

    # The refit runs and turns the marker into a source "merge" proposal.
    assert sup.run_task is not None
    await sup.run_task
    await hass.async_block_till_done()
    rec = devices.record(dev_uuid)
    assert rec["pending_refit"] is False
    assert rec["versions"] == rec_before["versions"]  # still unchanged
    assert rec["pending_proposal"] is not None
    assert rec["pending_proposal"]["source"] == "merge"
    assert devices.pending_merge(dev_uuid) is not None
    assert _energy_kwh(hass, energy_eid) == pytest.approx(energy_before, abs=1e-6)

    # Accept writes the merge version, the alias and the Review decision.
    proposed_at = rec["pending_proposal"]["proposed_at"]
    await review_actions.async_accept_proposal(
        entry.runtime_data, dev_uuid, expect=proposed_at
    )
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == rec_before["active_v"] + 1
    version = next(v for v in rec["versions"] if v["v"] == rec["active_v"])
    assert version["source"] == "merge"
    assert "sig-kettle-2150" in rec["aliases"]
    assert "sig-kettle-2150" in rec["alias_artefacts"]
    assert devices.pending_merge(dev_uuid) is None
    assert rec["pending_proposal"] is None
    decisions = sup.review.decisions
    assert decisions["sig-kettle-2150"]["status"] == "merged"
    assert decisions["sig-kettle-2150"]["merged_into"] == "sig-kettle-2k"


async def test_confirmed_target_merge_sources_include_unconfirmed_switched(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A confirmed device's merge sources are the visible unconfirmed switched
    candidates: never a program candidate, never another device, never a retired
    device, never the device itself (D-13, C3, D-07)."""
    entry, entities = await _setup_two_devices(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    uuid_a = entities["Kettle"][2]
    uuid_b = entities["Water heater"][2]
    sup = entry.runtime_data.learning

    # Add a visible switched candidate and a program candidate to the store.
    cand2 = make_switched_candidate("sig-kettle-2", "Kettle 2nd", rise_w=2150.0)
    prog = make_switched_candidate(
        "sig-dish", "Dishwasher", rise_w=800.0, kind="program"
    )
    record = sup._candidates_record
    record["candidates"] = [*record["candidates"], cand2, prog]
    sup.candidates = record["candidates"]
    await sup._candidates_store.async_save(record)

    # The device detail offers Add a candidate while a switched candidate exists.
    ws = await hass_ws_client(hass)
    detail = await _detail(ws, uuid_a)
    assert len(detail["merge_candidates"]) > 0

    # The list holds the switched candidate, never the program candidate, the
    # other device or the device itself.
    values = [row["signature_id"] for row in detail["merge_candidates"]]
    assert values == ["sig-kettle-2"]
    assert uuid_b not in values

    # Retire the water heater into the kettle as 0.7.0 did: the retired device
    # is no source; the switched candidate still is.
    await _retire(hass, entry, uuid_a, uuid_b)
    detail2 = await _detail(ws, uuid_a)
    assert len(detail2["merge_candidates"]) > 0
    assert [row["signature_id"] for row in detail2["merge_candidates"]] == ["sig-kettle-2"]


# --- Plan 04-12 Task 3: retrains never collide with learning runs, survive
# restarts and failures, and keep later runs consistent (TDD) ----------------

import asyncio

from homeassistant.exceptions import ServiceValidationError

from custom_components.powerguesser.learning import (
    LearningStageError,
    LearningSupervisor,
)
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
)
from tests.fixtures.learning.synth import SynthSpec


async def _setup_device_with_candidate(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    *,
    extra_cands: list[dict[str, Any]] | None = None,
    buffer_fills: list[tuple[SynthSpec, int]] | None = None,
) -> tuple[ConfigEntry, str]:
    """Confirmed Kettle device (sig-kettle-2k) with one visible candidate.

    ``buffer_fills`` is a list of (spec, end_days_ago) tuples; the default is
    one 22-day fill ending today. The confirmed candidate carries narrow,
    fitted-style boxes (a subset of what the union refit fits), so the
    keep-or-reject rule deterministically accepts the retrain. Returns
    (entry, dev_uuid).
    """
    cand_main = make_switched_candidate("sig-kettle-2k", "Kettle", rise_w=2000.0)
    st = cand_main["states"][0]
    tight_rise = {"lo": 1950.0, "p50": 2000.0, "hi": 2050.0}
    st["rise_w"] = dict(tight_rise)
    st["fall_w"] = dict(tight_rise)
    st["plateau_w"] = dict(tight_rise)
    st["dur_s"] = {"lo": 160.0, "p50": 180.0, "hi": 200.0}
    cand_main["fingerprint"] = {"kind": "switched", "states": [st]}
    seed_candidates(
        hass_storage,
        [
            cand_main,
            *(
                extra_cands
                if extra_cands is not None
                else [
                    make_switched_candidate(
                        "sig-kettle-2150", "Kettle 2nd", rise_w=2150.0
                    )
                ]
            ),
        ],
    )
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    if buffer_fills is None:
        buffer_fills = [(SynthSpec(days=22), 0)]
    today_midnight = dt_util.start_of_local_day(dt_util.now())
    for spec, end_days_ago in buffer_fills:
        end_ms = int(
            round((today_midnight - timedelta(days=end_days_ago)).timestamp() * 1000)
        )
        await async_fill_synth_buffer(hass, entry, spec=spec, end_ms=end_ms)
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    await hass.async_block_till_done()
    # The gates were evaluated against the empty buffer at setup; re-evaluate
    # now that the synth buffer and LLM config exist, so the status is the
    # realistic post-gate "idle".
    await entry.runtime_data.learning._async_reevaluate_gates()

    await async_confirm_candidate(hass, entry, "sig-kettle-2k", "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    return entry, sub.data["device_uuid"]


async def _merge_candidate(
    hass: HomeAssistant,
    entry: ConfigEntry,
    dev_uuid: str,
    source_sig: str = "sig-kettle-2150",
) -> None:
    """Merge the visible candidate into the device with the tokens the panel read."""
    hub = entry.runtime_data
    cand = next(
        c for c in hub.learning.visible_candidates() if c["signature_id"] == source_sig
    )
    await review_actions.async_merge_device(
        hub,
        dev_uuid,
        [source_sig],
        expect_v=int(hub.devices.record(dev_uuid)["active_v"]),
        source_expects={source_sig: review_actions.candidate_token(hub, cand)},
    )


async def test_refit_waits_for_running_learning(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
) -> None:
    """Merging while a learning run is in progress records pending_refit and the
    marker, starts the retrain exactly once when the run ends, and that retrain
    produces a source "merge" proposal rather than a new version (D-01, T-04-25)."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    versions_before = copy.deepcopy(devices.record(dev_uuid)["versions"])

    started = asyncio.Event()
    release = asyncio.Event()

    async def _held_responder(data: Any) -> dict[str, Any]:
        from tests.ha.test_device_proposals import _kettle_responder

        started.set()
        await release.wait()
        return _kettle_responder("Kettle")(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _held_responder)

    await sup.async_request_run("service")
    learn_task = sup.run_task
    assert learn_task is not None
    await started.wait()

    # Merge while the run is held: queued as pending, the marker written, no refit.
    await _merge_candidate(hass, entry, dev_uuid)
    rec = devices.record(dev_uuid)
    assert rec["pending_refit"] is True
    assert rec["last_refit"] is None
    assert rec["versions"] == versions_before
    assert devices.pending_merge(dev_uuid) is not None
    assert sup.run_task is learn_task

    release.set()
    await learn_task

    # The queued retrain now ran once, cleared the flag and proposed the merge.
    refit_task = sup.run_task
    assert refit_task is not None and refit_task is not learn_task
    await refit_task
    rec = devices.record(dev_uuid)
    assert rec["pending_refit"] is False
    assert rec["pending_proposal"] is not None
    assert rec["pending_proposal"]["source"] == "merge"
    assert len(rec["versions"]) == len(versions_before)


async def test_learn_refused_during_refit(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A learn request during a refit raises already_running (single-flight)."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    sup = entry.runtime_data.learning

    started = asyncio.Event()
    release = asyncio.Event()
    orig = LearningSupervisor._async_run_stage

    async def _held(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        if stage == "refit":
            started.set()
            await release.wait()
        return await orig(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _held)

    await _merge_candidate(hass, entry, dev_uuid)
    await started.wait()
    assert sup.coordinator.data["running_job"] == "refit"

    with pytest.raises(ServiceValidationError):
        await sup.async_request_run("service")

    release.set()
    await sup.run_task
    rec = entry.runtime_data.devices.record(dev_uuid)
    assert rec["pending_refit"] is False
    assert rec["pending_proposal"] is not None
    assert rec["pending_proposal"]["source"] == "merge"


async def test_pending_refit_resumes_after_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
) -> None:
    """A restart resumes the queued refit from pending_refit and the marker: the
    refit runs after startup and produces the source "merge" proposal."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    cand = next(
        c for c in sup.visible_candidates() if c["signature_id"] == "sig-kettle-2150"
    )
    marker = {
        "merge_id": "a" * 8,
        "requested_at": "2026-11-24T00:00:00+00:00",
        "base_v": devices.record(dev_uuid)["active_v"],
        "sources": [
            {
                "signature_id": "sig-kettle-2150",
                "name": "Kettle 2nd",
                "artefact": {
                    k: v
                    for k, v in cand.items()
                    if k not in CANDIDATE_DECORATION_KEYS
                },
                "pre_merge": None,
                "requested_at": "2026-11-24T00:00:00+00:00",
            }
        ],
    }
    await devices.async_set_pending_merge(dev_uuid, marker)
    await devices.async_mark_refit_pending(dev_uuid)
    assert devices.record(dev_uuid)["pending_refit"] is True

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    # The retrain started at startup and may already have finished (the slot
    # is released when the job ends); await it when still referenced.
    task = sup.run_task
    if task is not None:
        await task
    rec = devices.record(dev_uuid)
    assert rec["pending_refit"] is False
    assert rec["pending_proposal"] is not None
    assert rec["pending_proposal"]["source"] == "merge"
    assert devices.pending_merge(dev_uuid) is not None
    # Refits never touch the learning run's status metadata.
    assert sup.coordinator.data["last_run"] is None
    assert sup.coordinator.data["last_error"] is None


async def test_refit_without_a_marker_is_dropped_a8(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    inprocess_worker: Any,
) -> None:
    """A refit queued with no pending-merge marker (e.g. one 0.4.0 queued before
    the upgrade) is dropped at the refit slot and never changes the device (A8)."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    versions_before = copy.deepcopy(devices.record(dev_uuid)["versions"])

    await devices.async_mark_refit_pending(dev_uuid)
    await sup._async_run_refit(dev_uuid)

    rec = devices.record(dev_uuid)
    assert rec["pending_refit"] is False
    assert rec["versions"] == versions_before
    assert rec["last_refit"]["reason"] == "no_marker"
    assert devices.pending_merge(dev_uuid) is None


async def test_refit_failure_keeps_version(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failing refit keeps every version, clears the marker and records
    last_refit with the error; no alias or Review decision is written (D-01)."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    orig = LearningSupervisor._async_run_stage

    async def _fail(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        if stage == "refit":
            raise LearningStageError("refit: injected failure")
        return await orig(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fail)

    await _merge_candidate(hass, entry, dev_uuid)
    assert sup.run_task is not None
    await sup.run_task

    rec = devices.record(dev_uuid)
    assert len(rec["versions"]) == 1
    assert rec["active_v"] == 1
    assert "error" in rec["last_refit"]
    assert "LearningStageError" in rec["last_refit"]["error"]
    assert rec["pending_refit"] is False
    assert devices.pending_merge(dev_uuid) is None
    assert rec["pending_proposal"] is None
    assert "sig-kettle-2150" not in rec["aliases"]
    # Plan 14-03 (D-02): the candidate is back in Review with a visible outcome;
    # its review record carries the outcome and no status (never absorbed).
    decision = sup.review.decisions.get("sig-kettle-2150")
    assert decision is not None
    assert "status" not in decision
    assert decision["merge_outcome"]["reason"] == "refit_error"
    assert "sig-kettle-2150" in {c["signature_id"] for c in sup.visible_candidates()}
    # The learning run's status metadata is untouched by the refit failure.
    assert sup.coordinator.data["last_run"] is None
    assert sup.coordinator.data["last_error"] is None
    assert sup.coordinator.data["status"] == "idle"


def _short_kettle_responder() -> Any:
    """Run responder proposing the short-kettle cluster (the merged candidate)."""

    def _responder(data: Any) -> dict[str, Any]:
        from tests.ha.test_device_proposals import _digest_from_request

        digest = _digest_from_request(data)
        clusters = digest["clusters"]
        cs = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 2150))["id"]
        prop = {
            "analysis": "Short kettle pulses again.",
            "schema_version": 1,
            "devices": [
                {
                    "ref": "d1",
                    "label": "Kettle 2nd",
                    "category": "kettle",
                    "tracker_kind": "switched",
                    "member_clusters": [cs],
                    "states": [{"name": "on", "cluster_ref": cs, "role": "main"}],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "Short 2.1kW kettle pulses, same as merged.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                }
            ],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    return _responder


async def test_gate_failed_refit_proposes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A union the D-17 gate rejects writes no proposal: the marker is cleared,
    the candidate returns to Review, and no version, alias or Review decision
    moves (D-03, D-21). The buffer trains on short kettle pulses (days 0-9) and
    validates on long runs (days 10-21), so the refit (fit on the shorts) is
    genuinely worse than the device's tight long-run boxes."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        buffer_fills=[
            (
                SynthSpec(
                    days=10, kettle_w=2150.0, kettle_s=60, kettle_per_day=(3, 4)
                ),
                12,
            ),
            (SynthSpec(days=12, kettle_w=2000.0, kettle_s=180), 0),
        ],
    )
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    versions_before = copy.deepcopy(devices.record(dev_uuid)["versions"])

    await _merge_candidate(hass, entry, dev_uuid)
    assert sup.run_task is not None
    await sup.run_task

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert rec["pending_refit"] is False
    assert rec["versions"] == versions_before
    assert rec["active_v"] == 1
    assert devices.pending_merge(dev_uuid) is None
    assert rec["last_refit"]["reason"] == "gate_failed"
    assert "sig-kettle-2150" not in rec["aliases"]
    # Plan 14-03 (D-02): the candidate is back in Review showing its outcome.
    decision = sup.review.decisions.get("sig-kettle-2150")
    assert decision is not None
    assert "status" not in decision
    assert decision["merge_outcome"]["reason"] == "gate_failed"
    # The candidate is visible again: never absorbed.
    assert any(
        c["signature_id"] == "sig-kettle-2150" for c in sup.visible_candidates()
    )


async def test_refit_running_job_reported(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The learning status sensor shows running_job "refit" while the retrain
    runs and null afterwards; last_run is unchanged by refits."""
    entry, dev_uuid = await _setup_device_with_candidate(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    sup = entry.runtime_data.learning

    started = asyncio.Event()
    release = asyncio.Event()
    stages: list[str] = []
    orig = LearningSupervisor._async_run_stage

    async def _held(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        stages.append(stage)
        if stage == "refit":
            started.set()
            await release.wait()
        return await orig(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _held)

    await _merge_candidate(hass, entry, dev_uuid)
    await started.wait()

    state = hass.states.get("sensor.powerguesser_learning_status")
    assert state is not None
    assert state.state == "running"
    assert state.attributes.get("running_job") == "refit"
    assert state.attributes.get("last_run") is None

    release.set()
    await sup.run_task

    state = hass.states.get("sensor.powerguesser_learning_status")
    assert state is not None
    assert state.state == "idle"
    assert state.attributes.get("running_job") is None
    assert state.attributes.get("last_run") is None
    # Exactly one stage ran, and it was the refit.
    assert stages == ["refit"]
    rec = entry.runtime_data.devices.record(dev_uuid)
    assert rec["pending_proposal"] is not None
    assert rec["pending_proposal"]["source"] == "merge"


async def test_later_run_maps_absorbed_signature_to_merged(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A later learning run whose artefact matches the absorbed signature maps
    it to merged (hidden, no proposal); a match for the survivor's own
    signature still yields a proposal."""
    from tests.ha.test_device_proposals import _run_learning, _setup_learning_env

    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    # --- Run 1: propose kettle + water heater; confirm both ---
    call_count = 0

    def _responder(data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _kettle_and_heater_responder()(data)
        return _changed_kettle_and_heater_responder()(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    await _run_learning(sup)
    cands = sup.visible_candidates()
    kettle_cand = next(c for c in cands if c.get("label") == "Kettle")
    heater_cand = next(c for c in cands if c.get("label") == "Water heater")
    sig_a = str(kettle_cand["signature_id"])
    sig_b = str(heater_cand["signature_id"])
    await async_confirm_candidate(hass, entry, sig_a, "Kettle")
    await async_confirm_candidate(hass, entry, sig_b, "Water heater")
    sub_a = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    sub_b = next(
        s for s in entry.get_subentries_of_type("device") if s.title == "Water heater"
    )
    uuid_a = sub_a.data["device_uuid"]
    uuid_b = sub_b.data["device_uuid"]

    # The water heater is retired into the kettle as 0.7.0 left it: the record
    # is retired and its signature a kettle alias, and the Review store holds
    # the merged decision the old merge wrote for the absorbed signature.
    await _retire(hass, entry, uuid_a, uuid_b)
    assert devices.record(uuid_b)["status"] == "retired"
    target_rec = devices.record(uuid_a)
    source_rec = devices.record(uuid_b)
    await sup.review.async_merge(
        sig_a,
        sup._device_fingerprint(target_rec),
        [(sig_b, sup._device_fingerprint(source_rec))],
        label=str(target_rec.get("name") or sig_a),
    )

    # --- Run 2: the kettle load changed (renamed state -> proposal for A);
    # the water-heater load is proposed again (matches the absorbed signature) ---
    await _run_learning(sup)

    # The absorbed signature maps to merged: hidden, never proposed.
    matched_b = [c for c in sup.candidates if c["signature_id"] == sig_b]
    assert len(matched_b) == 1
    assert matched_b[0]["identity"]["status"] == "merged"
    assert matched_b[0]["identity"]["merged_into"] == sig_a
    assert all(c["signature_id"] != sig_b for c in sup.visible_candidates())
    rec_b = devices.record(uuid_b)
    assert rec_b["status"] == "retired"
    assert rec_b["pending_proposal"] is None

    # The survivor's own changed match still yields a proposal.
    rec_a = devices.record(uuid_a)
    assert rec_a["status"] == "confirmed"
    assert rec_a["pending_proposal"] is not None
    assert devices.update_available(uuid_a) is True


# --- Merge undo, rollback and merge read models (the former options-flow steps) -----

_REPO = Path(__file__).resolve().parents[2]


def _selectable_versions(detail: dict[str, Any]) -> list[int]:
    """The versions the panel offers to restore: not active, not a rolled-back merge."""
    return [
        row["v"]
        for row in detail["versions"]
        if not row["active"] and not (row["merge"] or {}).get("rolled_back")
    ]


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


async def test_detail_offers_undo_merge_only_when_available(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The device detail carries merge_undo only while the merge is undoable."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)

    detail = await _detail(ws, uuid)
    assert detail["merge_undo"] is None
    assert [row["v"] for row in detail["versions"] if not row["active"]] == []  # one version only

    await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    detail = await _detail(ws, uuid)
    assert detail["merge_undo"]["state"] == "available"
    assert [row["v"] for row in detail["versions"] if not row["active"]] != []


async def test_rollback_not_offered_after_an_undo_leaves_no_selectable_version(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Review L423@3fab1ca: no version to restore once the only other version is a rolled-back merge."""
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

    detail = await _detail(await hass_ws_client(hass), uuid)
    # Two stored versions, but the only non-active one is the rolled-back merge.
    assert len(devices.record(uuid)["versions"]) == 2
    assert _selectable_versions(detail) == []
    assert detail["merge_undo"] is None


async def test_undo_merge_names_the_merged_candidates_and_undoes(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The undo view names the merged candidates; undoing returns the device to the version before."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid, merge_v = await _accept_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    detail = await _detail(await hass_ws_client(hass), uuid)
    assert detail["merge_undo"]["merged_names"] == ["Cand A"]

    await review_actions.async_undo_merge(entry.runtime_data, uuid, expect_v=merge_v)
    await hass.async_block_till_done()
    assert devices.record(uuid)["active_v"] == merge_v - 1
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"


async def test_rollback_excludes_rolled_back_merge_version_and_undoes_implicitly(
    hass: HomeAssistant,
    hass_ws_client: Any,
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
    ws = await hass_ws_client(hass)

    detail = await _detail(ws, uuid)
    values = [str(v) for v in _selectable_versions(detail)]
    assert str(merge_v) in values  # the un-rolled merge version is selectable
    below = next(row for row in detail["versions"] if row["v"] == 1)
    assert below["undoes_merge"] is True  # restoring it also undoes the merge

    await review_actions.async_rollback_version(
        entry.runtime_data, uuid, 1, expect_v=top_v
    )
    await hass.async_block_till_done()
    rec = devices.record(uuid)
    assert rec["active_v"] == 1
    assert sup.review.decisions["sig-cand-a"]["merge_outcome"]["reason"] == "undone"
    version = next(v for v in rec["versions"] if v["v"] == merge_v)
    assert version["merge"]["rolled_back_at"] is not None

    # The rolled-back merge version is excluded from a later restore.
    detail2 = await _detail(ws, uuid)
    values2 = [str(v) for v in _selectable_versions(detail2)]
    assert str(merge_v) not in values2
    assert str(top_v) in values2
    assert not any(row["undoes_merge"] for row in detail2["versions"])


async def test_pending_merge_shows_and_disappears_with_a_proposal(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S31 pending merge: shown by name while a marker exists and no proposal, gone with the proposal."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    devices = entry.runtime_data.devices
    sup = entry.runtime_data.learning
    uuid = devices.device_for_signature("sig-kettle-2k")
    ws = await hass_ws_client(hass)

    # A marker with no proposal pending: the block names the merged candidates.
    await _start_marker_merge(sup, uuid, "sig-kettle-2k", ["sig-cand-a"], monkeypatch)
    detail = await _detail(ws, uuid)
    assert detail["pending_merge"]["names"] == ["Cand A"]

    # Once the refit produces a merge proposal, the block disappears.
    _install_refit(monkeypatch, _gated_verdict())
    await sup._async_run_refit(uuid)
    await hass.async_block_till_done()
    detail = await _detail(ws, uuid)
    assert detail["pending_merge"] is None


async def test_merge_proposal_carries_the_merge_preview(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """S31 proposal: a merge proposal carries the merge-preview figures and never reads as a learning run."""
    entry = await _setup_confirmed_kettle(
        hass, energy_manager, std_prefs, hass_storage,
        [make_switched_candidate("sig-cand-a", "Cand A", rise_w=2150.0)],
    )
    uuid = await _propose_a_merge(hass, entry, monkeypatch, ["sig-cand-a"])

    proposal = (await _detail(await hass_ws_client(hass), uuid))["proposal"]
    assert proposal["n_added_runs"] == 1
    assert proposal["n_already_counted"] is not None
    assert proposal["kept_x"] is not None and proposal["kept_y"] is not None
    assert proposal["source"] == "merge"
    assert (proposal["active_S"], proposal["proposed_S"]) == (0.6, 0.61)


def test_strings_json_equals_en_translations() -> None:
    """strings.json and translations/en.json stay byte-identical (S31 contract)."""
    strings = (_REPO / "custom_components/powerguesser/strings.json").read_bytes()
    en = (_REPO / "custom_components/powerguesser/translations/en.json").read_bytes()
    assert strings == en
