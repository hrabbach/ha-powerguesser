"""Tests for confirmed-device update proposals, acceptance, rollback and rename (D-11, D-25, OUT-05, REV-02).

Plan 04-10 Task 1: a later learning run whose artefact matches a confirmed
device only proposes an update — the device's parameters never change without
the user's explicit Accept, which stores the proposal as parameter version
n+1 under the same device uuid and activates it without a reload. Confirmed
devices are rows of the panel's devices list (Review contract C2); their
detail carries the pending proposal and the stored versions.

Plan 04-10 Task 2: Restore an earlier parameter version is offered only with
two or more stored versions, re-activating any stored version through the same
path as Accept without touching sensors, history, energy totals or a pending
proposal; renaming a device updates the subentry so the reconcile path renames
everything. Accept, Restore and Rename run on ``review_actions``, the code the
panel's commands call.
"""

import copy
import itertools
import json
import math
import re
from datetime import timedelta
from typing import Any

import pytest

import custom_components.powerguesser as pg
from custom_components.powerguesser import review_actions
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    mock_llm,
    seed_candidates,
)
from tests.fixtures.learning.fake_llm import chat_completion, kettle_proposal
from tests.fixtures.learning.synth import SynthSpec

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
    """The panel's device detail: its pending proposal and its stored versions."""
    return await _send(ws, {"type": "powerguesser/devices/detail", "uuid": dev_uuid})


async def _accept(hass: HomeAssistant, entry: ConfigEntry, dev_uuid: str) -> int:
    """Accept the pending proposal with the proposed_at the panel read."""
    hub = entry.runtime_data
    proposed_at = hub.devices.record(dev_uuid)["pending_proposal"]["proposed_at"]
    new_v = await review_actions.async_accept_proposal(hub, dev_uuid, expect=proposed_at)
    await hass.async_block_till_done()
    return new_v


_CLUSTER_RE = re.compile(
    r"id=(?P<id>c\d+)\s+kind=(?P<kind>\w+)\s+n=(?P<n>\d+)\s+"
    r"rise=(?P<r10>-?[\d.]+)/(?P<r50>-?[\d.]+)/(?P<r90>-?[\d.]+)\s+"
    r"fall=(?P<f50>-?[\d.]+)\s+dur_min=(?P<d10>[\d.]+)-(?P<d90>[\d.]+)"
)


def _digest_from_request(request_data: Any) -> dict[str, Any]:
    """Rebuild a digest-shaped dict from the rendered digest in an LLM request.

    Same helper as tests/ha/test_device_identity.py.
    """
    if isinstance(request_data, (bytes, bytearray)):
        request_data = request_data.decode("utf-8")
    req = json.loads(request_data) if isinstance(request_data, str) else request_data
    clusters: list[dict[str, Any]] = []
    for m in req.get("messages", []):
        content = m.get("content", "")
        if not isinstance(content, str):
            continue
        for cm in _CLUSTER_RE.finditer(content):
            d10 = float(cm.group("d10"))
            d90 = float(cm.group("d90"))
            clusters.append(
                {
                    "id": cm.group("id"),
                    "kind": cm.group("kind"),
                    "n": int(cm.group("n")),
                    "rise_w": {
                        "p10": float(cm.group("r10")),
                        "p50": float(cm.group("r50")),
                        "p90": float(cm.group("r90")),
                    },
                    "fall_w": {"p50": float(cm.group("f50"))},
                    "dur_min": {"p10": d10, "p50": (d10 + d90) / 2.0, "p90": d90},
                }
            )
    return {"clusters": clusters}


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup_learning_env(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> ConfigEntry:
    """Entry with a 22-day synth buffer (kettle + oven + water heater), refine off."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    spec = SynthSpec(days=22, oven=True, water_heater=True)
    await async_fill_synth_buffer(hass, entry, spec=spec)
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _run_learning(sup: Any) -> None:
    """Request a learning run and wait for it."""
    await sup.async_request_run("service")
    assert sup.run_task is not None
    await sup.run_task


def _kettle_responder(label: str = "Kettle") -> Any:
    """Responder proposing the kettle cluster, relabelled as requested."""

    def _responder(data: Any) -> dict[str, Any]:
        prop = kettle_proposal(_digest_from_request(data))
        prop["devices"][0]["label"] = label
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    return _responder


def _kettle_wh_responder(
    label: str = "Kettle", state_names: tuple[str, str] = ("heat", "tank")
) -> Any:
    """Responder proposing the kettle device over the kettle AND water-heater clusters.

    The compiled artefact carries two states (kettle boxes + water-heater
    boxes): its episode claims overlap the confirmed kettle device enough to
    match its signature, while its states differ from the one-state active
    version — the D-11 proposal shape.
    """

    def _responder(data: Any) -> dict[str, Any]:
        digest = _digest_from_request(data)
        clusters = digest["clusters"]
        ck = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 2000))["id"]
        cw = min(clusters, key=lambda c: abs(c["rise_w"]["p50"] - 3000))["id"]
        prop = {
            "analysis": "Kettle plus water heater state.",
            "schema_version": 1,
            "devices": [
                {
                    "ref": "d1",
                    "label": label,
                    "category": "unknown",
                    "tracker_kind": "switched",
                    "member_clusters": [ck, cw],
                    "states": [
                        {"name": state_names[0], "cluster_ref": ck, "role": "main"},
                        {"name": state_names[1], "cluster_ref": cw, "role": "main"},
                    ],
                    "phase_hint": "single",
                    "confidence": "high",
                    "rationale": "Two switched states refit from real episodes.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                }
            ],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(prop))}

    return _responder


def _device_ids(hass: HomeAssistant, entry: ConfigEntry, dev_uuid: str) -> dict[str, Any]:
    """Collect the entity ids and unique ids of a confirmed device's sensors."""
    ent_reg = er.async_get(hass)
    power_unique_id = f"{entry.entry_id}_{dev_uuid}_power"
    energy_unique_id = f"{entry.entry_id}_{dev_uuid}_energy"
    return {
        "power_eid": ent_reg.async_get_entity_id("sensor", "powerguesser", power_unique_id),
        "energy_eid": ent_reg.async_get_entity_id("sensor", "powerguesser", energy_unique_id),
        "power_unique_id": power_unique_id,
        "energy_unique_id": energy_unique_id,
    }


def _count_setups(monkeypatch: pytest.MonkeyPatch) -> list[None]:
    """Monkeypatch async_setup_entry to count reload-driven setup calls."""
    setup_calls: list[None] = []
    orig_setup = pg.async_setup_entry

    async def _counting_setup(hass_: HomeAssistant, entry_: ConfigEntry) -> bool:
        setup_calls.append(None)
        return await orig_setup(hass_, entry_)

    monkeypatch.setattr(pg, "async_setup_entry", _counting_setup)
    return setup_calls


async def test_learning_run_proposes_and_accept_creates_version(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A later run proposes an update for the confirmed kettle; Accept stores it
    as version 2 under the same uuid and activates it without touching identity."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)

    call_count = 0

    def _responder(data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _kettle_responder("Kettle")(data)
        return _kettle_wh_responder("Kettle")(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    # --- Run 1: propose and confirm the kettle ---
    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    ids = _device_ids(hass, entry, dev_uuid)
    rec = devices.record(dev_uuid)
    v1_blob = json.dumps(rec["versions"][0], sort_keys=True)
    assert rec["active_v"] == 1

    setup_calls = _count_setups(monkeypatch)

    # --- Run 2: the matched artefact's states differ -> a proposal, no param change ---
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 1
    assert len(rec["versions"]) == 1
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob
    proposal = rec["pending_proposal"]
    assert set(proposal.keys()) == {"artefact", "run_id", "proposed_at", "trained_at", "scores"}
    assert [s["name"] for s in proposal["artefact"]["states"]] == ["heat", "tank"]
    assert devices.update_available(dev_uuid) is True

    # The load is not offered as a candidate (C1); the devices list shows the
    # device with the update flag; pending_candidates counts candidates only.
    assert sup.visible_candidates() == []
    assert sup.coordinator.data["pending_candidates"] == 0
    ws = await hass_ws_client(hass)
    rows = await _device_rows(ws)
    assert [row["uuid"] for row in rows] == [dev_uuid]
    assert (rows[0]["name"], rows[0]["update_available"]) == ("Kettle", True)

    # The power sensor carries update_available true.
    state = hass.states.get(ids["power_eid"])
    assert state is not None
    assert state.attributes["update_available"] is True

    # --- Accept the update ---
    detail = await _detail(ws, dev_uuid)
    assert detail["proposal"] is not None
    await _accept(hass, entry, dev_uuid)

    # Version 2 stored under the same uuid, activated, proposal cleared.
    rec = devices.record(dev_uuid)
    assert [v["v"] for v in rec["versions"]] == [1, 2]
    assert rec["active_v"] == 2
    assert rec["pending_proposal"] is None
    assert rec["versions"][1]["source"] == "proposal"
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob

    # Identity: unique_ids, entity_ids and no reload.
    ids_after = _device_ids(hass, entry, dev_uuid)
    assert ids_after == ids
    assert len(setup_calls) == 0
    assert hass.states.get(ids["power_eid"]).attributes["update_available"] is False

    # The row no longer carries the update flag.
    rows = await _device_rows(ws)
    assert (rows[0]["name"], rows[0]["update_available"]) == ("Kettle", False)


async def test_identical_states_make_no_proposal(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A run whose matched artefact has the active version's states stores nothing."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]

    # Run 2 proposes exactly the same device: compiled states are identical.
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert len(rec["versions"]) == 1
    assert devices.update_available(dev_uuid) is False

    rows = await _device_rows(await hass_ws_client(hass))
    assert (rows[0]["name"], rows[0]["update_available"]) == ("Kettle", False)
    assert rows[0]["update_available"] is False
    state = hass.states.get(
        er.async_get(hass).async_get_entity_id(
            "sensor", "powerguesser", f"{entry.entry_id}_{dev_uuid}_power"
        )
    )
    assert state.attributes["update_available"] is False


async def test_run_never_changes_confirmed_params(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Learning runs without an Accept never touch the device's parameters:
    versions and the active artefact stay byte-identical (T-04-20, VAL-05)."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)

    call_count = 0

    def _responder(data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _kettle_responder("Kettle")(data)
        return _kettle_wh_responder("Kettle")(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    blob = json.dumps(devices.record(dev_uuid), sort_keys=True, default=str)

    # Two runs whose artefact differs from the active version: both only replace
    # the pending proposal; the record's parameters never move.
    await _run_learning(sup)
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    assert [v["v"] for v in rec["versions"]] == [1]
    assert rec["active_v"] == 1
    unchanged = copy.deepcopy(json.loads(blob))
    assert rec["pending_proposal"] is not None
    # Plan 09-06: replacing an unaccepted proposal also records the supersession
    # under validation (a diagnostics key, like last_rejected_proposal), so the
    # byte-identity check clears it alongside the pending proposal.
    cleared = {
        **rec,
        "pending_proposal": unchanged["pending_proposal"],
        "validation": unchanged["validation"],
    }
    assert json.dumps(cleared, sort_keys=True, default=str) == blob


async def test_confirmed_device_listed_as_device_entry(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Review contract C2: the confirmed device is one row of the devices list
    under its uuid; its signature id is never a candidate row;
    pending_candidates counts candidates only."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]

    assert sup.coordinator.data["pending_candidates"] == 0
    ws = await hass_ws_client(hass)
    rows = await _device_rows(ws)
    values = [row["uuid"] for row in rows]
    assert values == [dev_uuid]
    assert sig_kettle not in values
    assert rows[0]["name"] == "Kettle"

    # The candidate list holds no row for the confirmed signature.
    assert (await _send(ws, {"type": "powerguesser/review/list"}))["candidates"] == []


# --- Task 2: rollback and rename from Review (D-25) -------------------------


async def _aligned_move(freezer: Any, grid_s: int) -> None:
    """Move the freezer to the next epoch multiple of the detector grid."""
    now = dt_util.utcnow().timestamp()
    aligned = math.ceil(now / grid_s) * grid_s
    freezer.move_to(dt_util.utc_from_timestamp(aligned))


async def _pin_grid(entry: ConfigEntry, grid_s: int) -> None:
    """Publish a profile snapshot pinning the D-26 grid at the artefact grid."""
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


async def _drive_grid_steps(hass: HomeAssistant, freezer: Any, n: int, grid_s: int) -> None:
    """Advance n full grid steps via the 10 s tick path."""
    ticks_per_step = max(3, math.ceil(grid_s / 10) + 1)
    for _ in range(n * ticks_per_step):
        await _tick(hass, freezer, 10)


async def _wh_on(hass: HomeAssistant, freezer: Any, grid_s: int) -> None:
    """Switch a 3000 W water-heater load on and settle three grid points."""
    async_set_power(hass, "sensor.grid_power", 3500)
    await hass.async_block_till_done()
    await _drive_grid_steps(hass, freezer, 3, grid_s)


async def _wh_off(hass: HomeAssistant, freezer: Any, grid_s: int) -> None:
    """Switch the water-heater load off and settle three grid points."""
    async_set_power(hass, "sensor.grid_power", 500)
    await hass.async_block_till_done()
    await _drive_grid_steps(hass, freezer, 3, grid_s)


async def _rollback_to(
    hass: HomeAssistant, entry: ConfigEntry, dev_uuid: str, version: int
) -> None:
    """Restore the given stored version, guarded by the active version the panel read."""
    hub = entry.runtime_data
    expect_v = int(hub.devices.record(dev_uuid)["active_v"])
    await review_actions.async_rollback_version(hub, dev_uuid, version, expect_v=expect_v)
    await hass.async_block_till_done()


async def test_rollback_reactivates_earlier_version(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
    freezer: Any,
) -> None:
    """D-25: Restore re-activates an earlier stored version through the same
    path as Accept — no version added or removed, identity and energy totals
    untouched, no reload — and the detector uses the re-activated boxes from
    the next edge on, in both directions."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)

    call_count = 0

    def _responder(data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _kettle_responder("Kettle")(data)
        return _kettle_wh_responder("Kettle")(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    # --- Run 1: confirm the kettle; run 2: accept the two-state proposal as v2 ---
    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    ids = _device_ids(hass, entry, dev_uuid)
    await _run_learning(sup)
    await _accept(hass, entry, dev_uuid)
    rec = devices.record(dev_uuid)
    assert [v["v"] for v in rec["versions"]] == [1, 2]
    assert rec["active_v"] == 2
    v1_blob = json.dumps(rec["versions"][0], sort_keys=True)
    v2_blob = json.dumps(rec["versions"][1], sort_keys=True)
    energy_before = devices.energy_wh(dev_uuid)
    grid_s = int(rec["versions"][1]["artefact"]["extraction"]["grid_s"])

    setup_calls = _count_setups(monkeypatch)

    # --- Roll back to v1 through the device menu ---
    await _rollback_to(hass, entry, dev_uuid, 1)
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 1
    assert [v["v"] for v in rec["versions"]] == [1, 2]
    assert json.dumps(rec["versions"][0], sort_keys=True) == v1_blob
    assert json.dumps(rec["versions"][1], sort_keys=True) == v2_blob
    assert devices.energy_wh(dev_uuid) == energy_before
    assert _device_ids(hass, entry, dev_uuid) == ids
    assert len(setup_calls) == 0

    # The panel's version choices are every stored version except the active one.
    ws = await hass_ws_client(hass)
    detail = await _detail(ws, dev_uuid)
    choices = [row for row in detail["versions"] if not row["active"]]
    assert [str(row["v"]) for row in choices] == ["2"]
    assert choices[0]["source"] == "proposal"

    # --- The detector uses the re-activated boxes from the next edge on ---
    _aligned_move(freezer, grid_s)
    await _pin_grid(entry, grid_s)

    def _power_w() -> float:
        st = hass.states.get(ids["power_eid"])
        if st is None:
            return 0.0
        try:
            return float(st.state)
        except (TypeError, ValueError):
            return 0.0

    # A 3000 W water-heater edge: v1 (kettle only) does not attribute it.
    await _wh_on(hass, freezer, grid_s)
    assert _power_w() < 2500.0
    await _wh_off(hass, freezer, grid_s)

    # Rolling forward to v2: the same edge shape is attributed again.
    await _rollback_to(hass, entry, dev_uuid, 2)
    assert devices.record(dev_uuid)["active_v"] == 2
    await _wh_on(hass, freezer, grid_s)
    assert _power_w() >= 2500.0
    await _wh_off(hass, freezer, grid_s)

    # And back to v1: not attributed.
    await _rollback_to(hass, entry, dev_uuid, 1)
    assert devices.record(dev_uuid)["active_v"] == 1
    await _wh_on(hass, freezer, grid_s)
    assert _power_w() < 2500.0
    await _wh_off(hass, freezer, grid_s)


async def test_rollback_hidden_with_single_version(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A device with one stored version has no Restore option."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    assert len(entry.runtime_data.devices.record(dev_uuid)["versions"]) == 1

    # The panel offers no version to restore, and the backend refuses the active one.
    detail = await _detail(await hass_ws_client(hass), dev_uuid)
    choices = [row["v"] for row in detail["versions"] if not row["active"]]
    assert choices == []
    with pytest.raises(ValueError):
        await _rollback_to(hass, entry, dev_uuid, 1)


async def test_rollback_keeps_pending_proposal(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rollback with a pending proposal: the proposal survives, update_available
    stays true and Accept afterwards appends the proposal as v3 over the
    rolled-back state (review concern L264@4e11826)."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)

    call_count = 0

    def _responder(data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _kettle_responder("Kettle")(data)
        if call_count == 2:
            return _kettle_wh_responder("Kettle")(data)
        # Run 3: the same two-cluster device under different state names —
        # its states differ from the ACTIVE v2, so it becomes a new proposal.
        return _kettle_wh_responder("Kettle", state_names=("boil", "cylinder"))(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]

    # Accept the first proposal -> v2 active; a third run stores a second proposal.
    await _run_learning(sup)
    await _accept(hass, entry, dev_uuid)
    assert devices.record(dev_uuid)["active_v"] == 2

    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is not None
    assert [s["name"] for s in rec["pending_proposal"]["artefact"]["states"]] == [
        "boil",
        "cylinder",
    ]
    proposal_blob = json.dumps(rec["pending_proposal"], sort_keys=True)

    # Roll back to v1: active_v 1, proposal untouched, update still offered.
    await _rollback_to(hass, entry, dev_uuid, 1)
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 1
    assert [v["v"] for v in rec["versions"]] == [1, 2]
    assert json.dumps(rec["pending_proposal"], sort_keys=True) == proposal_blob
    assert devices.update_available(dev_uuid) is True

    rows = await _device_rows(await hass_ws_client(hass))
    assert (rows[0]["name"], rows[0]["update_available"]) == ("Kettle", True)
    state = hass.states.get(
        er.async_get(hass).async_get_entity_id(
            "sensor", "powerguesser", f"{entry.entry_id}_{dev_uuid}_power"
        )
    )
    assert state.attributes["update_available"] is True

    # Accept appends the pending proposal as v3 over the rolled-back state.
    await _accept(hass, entry, dev_uuid)
    rec = devices.record(dev_uuid)
    assert [v["v"] for v in rec["versions"]] == [1, 2, 3]
    assert rec["active_v"] == 3
    assert rec["pending_proposal"] is None
    assert [s["name"] for s in rec["versions"][2]["artefact"]["states"]] == [
        "boil",
        "cylinder",
    ]


async def test_rename_confirmed_device_from_review_renames_everything(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Renaming a confirmed device from Review updates the subentry title and
    data name; the Plan 04-05 reconcile renames the cold record, the review
    record and the device registry; entity ids never change (OUT-05)."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    ids = _device_ids(hass, entry, dev_uuid)
    dev_reg = dr.async_get(hass)
    device_entry = dev_reg.async_get_device_by_identifier(
        ("powerguesser", dev_uuid), entry.entry_id
    )
    assert device_entry is not None

    # Rename with the name token the panel read from the device detail.
    ws = await hass_ws_client(hass)
    detail = await _detail(ws, dev_uuid)
    await review_actions.async_rename_device(
        hass,
        entry,
        entry.runtime_data,
        dev_uuid,
        "  Water   boiler ",
        expect=detail["name_expect"],
    )
    await hass.async_block_till_done()

    # The subentry title and data name are updated.
    sub = next(s for s in entry.get_subentries_of_type("device") if s.subentry_id == sub.subentry_id)
    assert sub.title == "Water boiler"
    assert sub.data["name"] == "Water boiler"

    # The reconcile mirrors the name into the cold record and the review record.
    rec = devices.record(dev_uuid)
    assert rec["name"] == "Water boiler"
    dec = sup.review.decisions[sig_kettle]
    assert dec["name"] == "Water boiler"
    assert dec["status"] == "named"

    # The device registry follows; entity ids and unique ids never move.
    device_entry = dev_reg.async_get_device_by_identifier(
        ("powerguesser", dev_uuid), entry.entry_id
    )
    assert device_entry is not None
    assert device_entry.name == "Water boiler"
    assert _device_ids(hass, entry, dev_uuid) == ids

    # The devices list shows the new name.
    rows = await _device_rows(ws)
    assert rows[0]["name"] == "Water boiler"


async def test_device_detail_offers_update_and_restore_only_when_applicable(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The device detail carries a proposal only while one is pending and a version to restore only with two stored versions."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning

    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    ws = await hass_ws_client(hass)

    detail = await _detail(ws, dev_uuid)
    assert detail["proposal"] is None

    devices = entry.runtime_data.devices
    await devices.async_set_proposal(
        dev_uuid,
        copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"]),
        run_id="run-x",
        proposed_at="2026-11-19T00:00:00Z",
        trained_at="2026-11-19T00:00:00Z",
    )
    detail = await _detail(ws, dev_uuid)
    # Plan 13-06 (D-03): Accept and Discard are both on offer while a proposal is pending.
    assert detail["proposal"] is not None

    await devices.async_accept_proposal(dev_uuid)
    detail = await _detail(ws, dev_uuid)
    choices = [row["v"] for row in detail["versions"] if not row["active"]]
    assert choices == [1]
    assert detail["proposal"] is None


# --- D-17: the proposal gate (Plan 05-06) ---


async def _confirm_kettle(
    hass: HomeAssistant, entry: ConfigEntry, sup: Any
) -> tuple[str, str, dict[str, Any]]:
    """Run one learning round, confirm the kettle and return (sig, uuid, v1 artefact)."""
    devices = entry.runtime_data.devices
    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    v1_artefact = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    return sig_kettle, dev_uuid, v1_artefact


def _differing_entry(v1_artefact: dict[str, Any], sig_kettle: str) -> dict[str, Any]:
    """A matched library entry whose states differ from the active version."""
    entry = copy.deepcopy(v1_artefact)
    entry["signature_id"] = sig_kettle
    for st in entry["states"]:
        st["rise_w"] = {"lo": 600.0, "p50": 700.0, "hi": 800.0}
        st["plateau_w"] = {"lo": 600.0, "p50": 700.0, "hi": 800.0}
    return entry


async def test_compile_job_carries_actives(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-17: after a confirm, the run's compile job carries the device's frozen
    active artefact under its signature id; the shadow pass sends an empty
    actives map, so shadow artefacts never produce a gate entry."""
    from pathlib import Path

    from custom_components.powerguesser.const import BUFFER_DIR, LEARNING_DIR

    # 35 usable days so the masked shadow pass actually runs on the first run.
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    spec = SynthSpec(days=35, oven=True, water_heater=True)
    await async_fill_synth_buffer(hass, entry, spec=spec)
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)

    call_count = 0

    def _responder(data: Any) -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _kettle_responder("Kettle")(data)
        return _kettle_wh_responder("Kettle")(data)

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices

    # --- Run 1 (no confirmed device yet): both jobs carry empty actives ---
    await _run_learning(sup)
    sig_kettle = sup.visible_candidates()[0]["signature_id"]
    run1_dir = (
        Path(hass.config.path(BUFFER_DIR, LEARNING_DIR))
        / str(sup.coordinator.data["last_run"]["run_id"])
    )
    run1_job = json.loads((run1_dir / "job_compile_1.json").read_text(encoding="utf-8"))
    assert run1_job["actives"] == {}
    assert (run1_dir / "shadow" / "job_compile_1.json").is_file()
    shadow_job = json.loads(
        (run1_dir / "shadow" / "job_compile_1.json").read_text(encoding="utf-8")
    )
    assert shadow_job["actives"] == {}
    # The shadow library carries no gate entries.
    shadow_lib = json.loads(
        (run1_dir / "shadow" / "library_1.json").read_text(encoding="utf-8")
    )
    assert all("proposal_gate" not in a for a in shadow_lib)

    # --- Confirm, run 2 (a two-state proposal): the production job carries
    # the frozen v1 artefact and the gate passes the no-worse proposal ---
    await async_confirm_candidate(hass, entry, sig_kettle, "Kettle")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Kettle")
    dev_uuid = sub.data["device_uuid"]
    v1_artefact = devices.record(dev_uuid)["versions"][0]["artefact"]

    await _run_learning(sup)
    run2_dir = (
        Path(hass.config.path(BUFFER_DIR, LEARNING_DIR))
        / str(sup.coordinator.data["last_run"]["run_id"])
    )
    run2_job = json.loads((run2_dir / "job_compile_1.json").read_text(encoding="utf-8"))
    assert set(run2_job["actives"].keys()) == {sig_kettle}
    assert run2_job["actives"][sig_kettle] == v1_artefact
    run2_lib = json.loads(
        (run2_dir / "library_1.json").read_text(encoding="utf-8")
    )
    kettle_entry = next(c for c in run2_lib if c["signature_id"] == sig_kettle)
    gate = kettle_entry["proposal_gate"]
    assert gate["passed"] is True
    assert gate["proposed_S"] >= gate["active_S"]
    assert gate["basis"] == "learning_split_val"
    assert devices.record(dev_uuid)["pending_proposal"] is not None


async def test_worse_proposal_not_offered_and_recorded(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-17: a differing matched artefact whose proposal_gate failed is not
    offered; validation.last_rejected_proposal records both scores, the basis
    and the reason, and nothing else changes."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    sig_kettle, dev_uuid, v1_artefact = await _confirm_kettle(hass, entry, sup)

    blob = json.dumps(devices.record(dev_uuid), sort_keys=True, default=str)
    art = _differing_entry(v1_artefact, sig_kettle)
    art["proposal_gate"] = {
        "passed": False,
        "proposed_S": 0.01234,
        "active_S": 0.05678,
        "basis": "learning_split_val",
    }
    await sup._route_device_matches([art], "run-reject", "2026-11-21T10:00:00Z")

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert [v["v"] for v in rec["versions"]] == [1]
    assert rec["active_v"] == 1
    rejected = rec["validation"]["last_rejected_proposal"]
    assert rejected["run_id"] == "run-reject"
    assert rejected["reason"] == "worse_than_active"
    assert rejected["proposed_S"] == 0.01234
    assert rejected["active_S"] == 0.05678
    assert rejected["basis"] == "learning_split_val"
    assert "rejected_at" in rejected
    # The record changed only in the diagnostics key.
    cleared = copy.deepcopy(rec)
    cleared["validation"] = copy.deepcopy(json.loads(blob)["validation"])
    assert json.dumps(cleared, sort_keys=True, default=str) == json.dumps(
        json.loads(blob), sort_keys=True, default=str
    )


async def test_ungated_proposal_not_offered_and_recorded(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-17: a differing matched artefact with no proposal_gate (a device
    confirmed while the run was in flight) is not offered and records
    reason not_gated."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    sig_kettle, dev_uuid, v1_artefact = await _confirm_kettle(hass, entry, sup)

    art = _differing_entry(v1_artefact, sig_kettle)
    assert "proposal_gate" not in art
    await sup._route_device_matches([art], "run-ungated", "2026-11-21T10:05:00Z")

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    rejected = rec["validation"]["last_rejected_proposal"]
    assert rejected["run_id"] == "run-ungated"
    assert rejected["reason"] == "not_gated"
    assert rejected["proposed_S"] is None
    assert rejected["active_S"] is None
    assert rejected["basis"] is None


async def test_gated_proposal_offered(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-17: a differing matched artefact whose proposal_gate passed is offered
    as the device's pending proposal (the run scores it no worse than the
    frozen active version on the same validation block)."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    sig_kettle, dev_uuid, v1_artefact = await _confirm_kettle(hass, entry, sup)

    art = _differing_entry(v1_artefact, sig_kettle)
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": 0.05678,
        "active_S": 0.05678,
        "basis": "learning_split_val",
    }
    await sup._route_device_matches([art], "run-pass", "2026-11-21T10:10:00Z")

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is not None
    assert rec["pending_proposal"]["run_id"] == "run-pass"
    assert "last_rejected_proposal" not in rec["validation"]


def _publish_interval(entry: ConfigEntry, effective_s: float, assumed: bool) -> None:
    """Publish an effective sample interval through the hub's profile coordinator."""
    enabled, disabled = gate(effective_s, assumed)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(effective_s),
            assumed=assumed,
            enabled=tuple(enabled),
            disabled=disabled,
        )
    )


async def test_a_relearn_with_the_same_states_on_another_grid_is_offered(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GitHub issue #1: a matched artefact with the active version's states but another
    detection grid is a gated update proposal; on the active grid it stays nothing."""
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    sig_kettle, dev_uuid, v1_artefact = await _confirm_kettle(hass, entry, sup)
    passed = {
        "passed": True,
        "proposed_S": 0.05678,
        "active_S": 0.05678,
        "basis": "learning_split_val",
    }

    same = copy.deepcopy(v1_artefact)
    same["proposal_gate"] = dict(passed)
    await sup._route_device_matches([same], "run-same-grid", "2026-12-21T10:00:00Z")
    assert devices.record(dev_uuid)["pending_proposal"] is None

    moved = copy.deepcopy(v1_artefact)
    moved["extraction"]["grid_s"] = int(v1_artefact["extraction"]["grid_s"]) * 2
    moved["proposal_gate"] = dict(passed)
    await sup._route_device_matches([moved], "run-new-grid", "2026-12-21T10:05:00Z")
    proposal = devices.record(dev_uuid)["pending_proposal"]
    assert proposal is not None
    assert proposal["run_id"] == "run-new-grid"
    assert proposal["artefact"]["extraction"]["grid_s"] == moved["extraction"]["grid_s"]


async def test_relearn_after_an_interval_change_brings_the_device_back(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GitHub issue #1 (Styx85, waltastic1), the full path of the release note.

    0.8.0 measured a meter written twice per poll at half its interval, so a device
    learned then carries half the grid. 0.8.1 measures the real interval: the device
    goes grid_mismatch. A learning run on the new grid learns the same states; its
    update must be offered (the worker gates it against the active version on the
    run's own data), and accepting it brings the device back.
    """
    entry = await _setup_learning_env(hass, energy_manager, std_prefs, monkeypatch)
    mock_llm(aioclient_mock, "http://llm.test/v1", _kettle_responder("Kettle"))
    sup = entry.runtime_data.learning
    devices = entry.runtime_data.devices
    sig_kettle, dev_uuid, v1_artefact = await _confirm_kettle(hass, entry, sup)
    run_grid = int(v1_artefact["extraction"]["grid_s"])
    power_eid = _device_ids(hass, entry, dev_uuid)["power_eid"]
    snapshot = entry.runtime_data.profile_coordinator.data
    assumed = bool(snapshot.assumed) if snapshot is not None else True
    assert snapshot is None or int(round(snapshot.effective_s)) == run_grid

    # The device as 0.8.0 learned it: on half the grid, available while 0.8.0 ran
    old_grid = run_grid // 2
    devices.record(dev_uuid)["versions"][0]["artefact"]["extraction"]["grid_s"] = old_grid
    _publish_interval(entry, old_grid, assumed=False)
    await hass.async_block_till_done()
    assert devices.unavailable_reason(dev_uuid) is None

    # The update: the real interval again, the device on grid_mismatch
    _publish_interval(entry, run_grid, assumed=assumed)
    await hass.async_block_till_done()
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"
    assert hass.states.get(power_eid).state == "unavailable"

    # A learning run on the new grid learns the same states and offers the update
    await _run_learning(sup)
    rec = devices.record(dev_uuid)
    proposal = rec["pending_proposal"]
    assert proposal is not None
    assert proposal["artefact"]["extraction"]["grid_s"] == run_grid
    assert json.dumps(proposal["artefact"]["states"], sort_keys=True) == json.dumps(
        v1_artefact["states"], sort_keys=True
    )
    assert devices.unavailable_reason(dev_uuid) == "grid_mismatch"

    # Accepting it brings the device back on the new grid
    await _accept(hass, entry, dev_uuid)
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 2
    assert devices.unavailable_reason(dev_uuid) is None
    assert hass.states.get(power_eid).state != "unavailable"

# --------------------------------------------------------------------------- #
# Plan 26-14 (DET-07, D-14): the corrected-range update through the existing
# proposal backends - Accept and Discard with the expect token
# --------------------------------------------------------------------------- #

_PHASE_RANGE_PROPOSED_AT = "2026-12-01T10:00:00+00:00"
_PHASE_RANGE_TRAINED_AT = "2026-12-01T09:00:00+00:00"


def _phase_range_artefact(current: dict[str, Any]) -> dict[str, Any]:
    """A gated phase_range artefact derived from the active version (whole-step)."""
    art = copy.deepcopy(current)
    art["provenance"] = {"source": "phase_range", "phase_check_dropped": []}
    for state in art["states"]:
        state["phase_share"] = {"l1": [0.9, 1.0], "l2": [0.0, 0.05], "l3": [0.0, 0.05]}
        state["share_basis"] = "whole"
    art["proposal_gate"] = {
        "passed": True,
        "proposed_S": 0.05,
        "active_S": 0.05,
        "basis": "learning_split_val",
    }
    return art


def _entry_entity_ids(hass: HomeAssistant, entry: Any) -> list[str]:
    registry = er.async_get(hass)
    return sorted(
        row.entity_id
        for row in er.async_entries_for_config_entry(registry, entry.entry_id)
    )


async def _setup_phase_range_device(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> tuple[Any, str]:
    """Entry with one confirmed Kettle device (no learning run needed)."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    seed_candidates(
        hass_storage, [make_switched_candidate("sig-kettle", "Kettle")]
    )
    entry = await async_setup_via_flow(hass)
    await hass.async_block_till_done()
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    devices = entry.runtime_data.devices
    dev_uuid = devices.device_for_signature("sig-kettle")
    assert dev_uuid is not None
    return entry, dev_uuid


async def test_phase_range_proposal_accept_appends_stamped_version(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Accept through the shared backend with the expect token: version n+1
    with source phase_range, active, states stamped share_basis whole; name,
    entity ids and the energy total stay unchanged (D-14)."""
    entry, dev_uuid = await _setup_phase_range_device(
        hass, energy_manager, std_prefs, hass_storage
    )
    hub = entry.runtime_data
    devices = hub.devices
    v1 = copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    name_before = devices.record(dev_uuid)["name"]
    energy_before = devices.energy_wh(dev_uuid)
    entities_before = _entry_entity_ids(hass, entry)

    await devices.async_set_proposal(
        dev_uuid,
        _phase_range_artefact(v1),
        run_id="run-014",
        proposed_at=_PHASE_RANGE_PROPOSED_AT,
        trained_at=_PHASE_RANGE_TRAINED_AT,
        source="phase_range",
    )
    proposal = devices.record(dev_uuid)["pending_proposal"]
    assert proposal["source"] == "phase_range"

    new_v = await review_actions.async_accept_proposal(
        hub, dev_uuid, expect=proposal["proposed_at"]
    )
    await hass.async_block_till_done()

    assert new_v == 2
    rec = devices.record(dev_uuid)
    assert rec["active_v"] == 2
    assert rec["versions"][1]["source"] == "phase_range"
    active = rec["versions"][1]["artefact"]
    assert active["provenance"]["source"] == "phase_range"
    assert [state["share_basis"] for state in active["states"]] == ["whole"]
    assert all(state["phase_share"] is not None for state in active["states"])
    assert rec["name"] == name_before == "Kettle"
    assert devices.energy_wh(dev_uuid) == pytest.approx(energy_before, abs=1e-9)
    assert _entry_entity_ids(hass, entry) == entities_before


@pytest.mark.parametrize(
    ("source", "dropped", "withdrawn"),
    [
        ("phase_range", ["on"], True),
        ("phase_range", [], False),
        ("capture", ["on"], False),
    ],
)
async def test_a_waiting_corrected_range_update_is_withdrawn_at_start_only_when_it_loses_the_phase_check(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    source: str,
    dropped: list[str],
    withdrawn: bool,
) -> None:
    """A beta stored corrected ranges that remove the phase check: they are gone
    after the start and cannot be accepted. Every other proposal still waits."""
    entry, dev_uuid = await _setup_phase_range_device(
        hass, energy_manager, std_prefs, hass_storage
    )
    devices = entry.runtime_data.devices
    art = _phase_range_artefact(
        copy.deepcopy(devices.record(dev_uuid)["versions"][0]["artefact"])
    )
    art["provenance"] = {"source": source, "phase_check_dropped": dropped}
    if dropped:
        for state in art["states"]:
            state["phase_share"] = None
            del state["share_basis"]
    await devices.async_set_proposal(
        dev_uuid,
        art,
        run_id="run-014",
        proposed_at=_PHASE_RANGE_PROPOSED_AT,
        trained_at=_PHASE_RANGE_TRAINED_AT,
        source=source,
    )
    before = copy.deepcopy(devices.record(dev_uuid))
    assert before["pending_proposal"]["source"] == source
    assert devices.update_available(dev_uuid)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    hub = entry.runtime_data
    rec = hub.devices.record(dev_uuid)
    assert rec["versions"] == before["versions"]
    assert rec["active_v"] == before["active_v"]
    if not withdrawn:
        assert rec["pending_proposal"] == before["pending_proposal"]
        assert hub.devices.update_available(dev_uuid)
        return
    assert rec["pending_proposal"] is None
    assert not hub.devices.update_available(dev_uuid)
    with pytest.raises(review_actions.ProposalStale):
        await review_actions.async_accept_proposal(
            hub, dev_uuid, expect=_PHASE_RANGE_PROPOSED_AT
        )


async def test_phase_range_proposal_discard_leaves_device_unchanged(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Discard through the shared backend: every version, the active version,
    the name, the entity ids and the energy total are unchanged and
    last_discarded_proposal records source phase_range."""
    entry, dev_uuid = await _setup_phase_range_device(
        hass, energy_manager, std_prefs, hass_storage
    )
    hub = entry.runtime_data
    devices = hub.devices
    rec = devices.record(dev_uuid)
    v1 = copy.deepcopy(rec["versions"][0]["artefact"])
    versions_before = copy.deepcopy(rec["versions"])
    active_before = rec["active_v"]
    name_before = rec["name"]
    energy_before = devices.energy_wh(dev_uuid)
    entities_before = _entry_entity_ids(hass, entry)

    await devices.async_set_proposal(
        dev_uuid,
        _phase_range_artefact(v1),
        run_id="run-014",
        proposed_at=_PHASE_RANGE_PROPOSED_AT,
        trained_at=_PHASE_RANGE_TRAINED_AT,
        source="phase_range",
    )
    await review_actions.async_discard_proposal(
        hub, dev_uuid, expect=_PHASE_RANGE_PROPOSED_AT
    )
    await hass.async_block_till_done()

    rec = devices.record(dev_uuid)
    assert rec["pending_proposal"] is None
    assert rec["versions"] == versions_before
    assert rec["active_v"] == active_before
    assert rec["name"] == name_before
    assert devices.energy_wh(dev_uuid) == pytest.approx(energy_before, abs=1e-9)
    assert _entry_entity_ids(hass, entry) == entities_before
    discarded = rec["validation"]["last_discarded_proposal"]
    assert discarded["source"] == "phase_range"
    assert discarded["reason"] == "user"
