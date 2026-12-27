"""Tests for temporary plug sessions (REV-04, Plan 06-06).

A plug session assigns a spare smart plug to a review candidate or a confirmed
device for a period. These tests drive the panel's shared backend (``settings_actions.async_start_session``
and ``async_end_session``) and the real hub so the session record, the live remainder subtraction, the session buffer channel
and the Review marker are asserted end to end.
"""

import copy
from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
import sqlite3
from typing import Any

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.common import MockConfigEntry

from custom_components.powerguesser import panel_views, settings_actions
from custom_components.powerguesser.const import (
    BUFFER_DIR,
    BUFFER_FILE,
    DOMAIN,
    SESSIONS_STORE_KEY,
    SESSIONS_STORE_VERSION,
)
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.review_store import resolve_session_target
from tests.conftest import (
    async_advance,
    async_mark_retired,
    record_publishes,
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_read_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import ENTITY_KETTLE_SESSION, SynthSpec

GRID_S = 30
PLUG = "sensor.test_plug_power"

# A pinned wall-clock for the one test whose verdict depends on the session /
# synth-buffer / holdout window arithmetic (buffer 20 d, session 15 d,
# holdout 7 d). 12:00:00 UTC is a multiple of GRID_S seconds, i.e. grid-aligned.
# Freezing it keeps that verdict deterministic instead of swinging with the real
# date the suite happens to run at (Windows.md #12).
FIXED_NOW = datetime(2026, 5, 15, 12, 0, 0, tzinfo=timezone.utc)


def _aligned_move(freezer: Any) -> None:
    """Move the freezer to the next epoch multiple of the grid."""
    now = dt_util.utcnow().timestamp()
    aligned = math.ceil(now / GRID_S) * GRID_S
    freezer.move_to(dt_util.utc_from_timestamp(aligned))


def _fixed_move(freezer: Any) -> None:
    """Freeze the clock to FIXED_NOW so a test's windows never depend on the real date."""
    freezer.move_to(FIXED_NOW)


def _pin_grid(entry: Any) -> None:
    """Publish a 30 s profile snapshot so the grid is pinned at 30."""
    enabled, disabled = gate(float(GRID_S), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(GRID_S),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


async def _drive_grid(hass: HomeAssistant, freezer: Any, n: int) -> None:
    """Advance n full grid steps via the 10 s tick path."""
    for _ in range(n * 3):
        freezer.tick(timedelta(seconds=10))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done()


def _stored_sessions(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    """Read the sessions Store payload written to hass_storage."""
    return hass_storage.get(SESSIONS_STORE_KEY, {}).get("data", {}).get("sessions", [])


async def test_candidate_session_subtracts_plug_live(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A plug assigned to a candidate leaves the remainder and marks the candidate."""
    seed_candidates(
        hass_storage, [make_switched_candidate("sig01", "Kettle", rise_w=2000.0)]
    )
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    async_set_power(hass, PLUG, 400)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()

    assert float(hass.states.get("sensor.powerguesser_remainder_power").state) == 1500.0

    await _submit_start(hass, entry, PLUG, "candidate_sig01")

    sessions = _stored_sessions(hass_storage)
    assert len(sessions) == 1
    record = sessions[0]
    assert set(record) == {
        "session_id",
        "plug_entity_id",
        "target_kind",
        "target_id",
        "start_ts",
        "end_ts",
        "planned_end_ts",
        "end_reason",
    }
    assert record["plug_entity_id"] == PLUG
    assert record["target_kind"] == "candidate"
    assert record["target_id"] == "sig01"
    assert record["end_ts"] is None
    assert record["end_reason"] is None
    assert record["planned_end_ts"] is None
    assert len(record["session_id"]) == 32
    assert dt_util.parse_datetime(record["start_ts"]) is not None

    # A fresh grid sample settles and publishes: 1500 gross - 400 plug = 1100.
    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1100.0

    hub = entry.runtime_data
    kettle = next(
        e for e in hub.learning.visible_candidates() if e.get("signature_id") == "sig01"
    )
    assert hub.learning.candidate_label(kettle).endswith(" — plug session active")

    rows = await hass.async_add_executor_job(hub.writer.db.channel_rows)
    assert any(
        r[1] == PLUG and r[2] == "session" and r[3] == "session" for r in rows
    )


# ---------------------------------------------------------------------------
# Task 2: validation, end, list and label survival
# ---------------------------------------------------------------------------


async def _setup_session_home(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    *,
    prefs: dict[str, Any] | None = None,
) -> Any:
    """Seed three switched candidates, the standard powers and set the entry up."""
    seed_candidates(
        hass_storage,
        [
            make_switched_candidate("sig01", "Kettle", rise_w=2000.0),
            make_switched_candidate("sig02", "Mixer", rise_w=1200.0),
            make_switched_candidate("sig03", "Toaster", rise_w=800.0),
        ],
    )
    energy_manager.data = copy.deepcopy(prefs if prefs is not None else std_prefs)
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    async_set_power(hass, PLUG, 400)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    return entry


async def _submit_start(
    hass: HomeAssistant,
    entry: Any,
    plug: str,
    target: str,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Start one session through the panel's shared backend.

    A refusal comes back as ``{"errors": {<card field>: <code>}}``, the field being
    the one the Plug sessions card names (plug / target / end); a started session
    answers an empty ``errors``. The backend only requests the hub rebuild, so it is
    drained here and the applied session is what the caller asserts on.
    """
    errors: dict[str, str] = {}
    try:
        await settings_actions.async_start_session(
            entry.runtime_data, plug, target, end_date
        )
    except settings_actions.SettingsRefusal as refusal:
        errors[refusal.field or "base"] = refusal.code
    await hass.async_block_till_done()
    return {"errors": errors}


async def _end_session(hass: HomeAssistant, entry: Any, session_id: str) -> None:
    """End one active session by hand through the panel's shared backend."""
    await settings_actions.async_end_session(entry.runtime_data, session_id)
    # The backend only requests the hub rebuild; drain it so the session is really
    # gone when the caller asserts.
    await hass.async_block_till_done()


def _session_rows(entry: Any) -> list[dict[str, Any]]:
    """Every session of the Plug sessions card's read model, in the order they were started.

    Running rows and earlier rows are merged and put in the review store's own order
    (oldest first, also when two sessions share a start time); each row carries the
    target label the card prints (None when the target is gone) and, for an earlier
    row, the end reason.
    """
    hub = entry.runtime_data
    view = panel_views.sessions_view(hub)
    by_id = {row["id"]: {**row, "end_reason": None} for row in view["active"]}
    by_id.update({row["id"]: row for row in view["history"]})
    return [
        by_id[session["session_id"]]
        for session in hub.learning.review.sessions
        if session["session_id"] in by_id
    ]


async def test_start_rejects_powerguesser_entity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A PowerGuesser entity cannot be the session plug (plug_self_reference, D-10)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    result = await _submit_start(
        hass, entry, "sensor.powerguesser_remainder_power", "candidate_sig01"
    )
    assert "plug_self_reference" in result["errors"].values()
    assert result["errors"] == {"plug": "plug_self_reference"}
    assert _stored_sessions(hass_storage) == []


async def test_start_rejects_source_and_metered_plug(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A gross source or an Energy device_consumption power entity is refused (D-10)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    for plug in ("sensor.grid_power", "sensor.solar_power", "sensor.washer_power"):
        result = await _submit_start(hass, entry, plug, "candidate_sig01")
        assert "plug_is_source" in result["errors"].values(), plug
        assert result["errors"] == {"plug": "plug_is_source"}, plug
    assert _stored_sessions(hass_storage) == []


async def test_start_rejects_sibling_power_sensor_of_metered_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A sibling power sensor of a device_consumption entity is refused (D-10).

    The device has two power sensors, so the source model resolves no metered
    power entity for it and the sibling set is the only thing naming them.
    """
    mock_entry = MockConfigEntry(domain="test_domain")
    mock_entry.add_to_hass(hass)
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    device = dev_reg.async_get_or_create(
        config_entry_id=mock_entry.entry_id,
        identifiers={("test_domain", "ambig_two_sensors")},
        name="Ambiguous Plug",
    )
    ent_reg.async_get_or_create(
        domain="sensor",
        platform="test_domain",
        unique_id="ambig_energy_uid",
        suggested_object_id="ambig_energy",
        device_id=device.id,
        unit_of_measurement="kWh",
    )
    for name in ("ambig_power1", "ambig_power2"):
        ent_reg.async_get_or_create(
            domain="sensor",
            platform="test_domain",
            unique_id=f"{name}_uid",
            suggested_object_id=name,
            device_id=device.id,
            original_device_class="power",
            unit_of_measurement="W",
        )

    prefs = copy.deepcopy(std_prefs)
    prefs["device_consumption"] = [
        {"stat_consumption": "sensor.ambig_energy", "name": "Ambiguous Plug"}
    ]
    async_set_power(hass, "sensor.ambig_power1", 100)
    async_set_power(hass, "sensor.ambig_power2", 200)

    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer, prefs=prefs
    )
    result = await _submit_start(hass, entry, "sensor.ambig_power1", "candidate_sig01")
    assert "plug_is_source" in result["errors"].values()
    assert result["errors"] == {"plug": "plug_is_source"}
    assert _stored_sessions(hass_storage) == []


async def test_start_rejects_plug_of_active_session(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """The plug of an active session cannot start a second session (D-10)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    first = await _submit_start(hass, entry, PLUG, "candidate_sig01")
    assert first["errors"] == {}
    assert len(_stored_sessions(hass_storage)) == 1

    second = await _submit_start(hass, entry, PLUG, "candidate_sig02")
    assert "plug_in_session" in second["errors"].values()
    assert second["errors"] == {"plug": "plug_in_session"}
    assert len(_stored_sessions(hass_storage)) == 1


async def test_start_rejects_past_end_date(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """An end date that is not in the future is refused (D-10)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    past = (dt_util.utcnow() - timedelta(days=1)).isoformat()
    result = await _submit_start(hass, entry, PLUG, "candidate_sig01", end_date=past)
    assert "end_date_past" in result["errors"].values()
    assert result["errors"] == {"end": "end_date_past"}
    assert _stored_sessions(hass_storage) == []

    future = (dt_util.utcnow() + timedelta(days=1)).isoformat()
    ok = await _submit_start(hass, entry, PLUG, "candidate_sig01", end_date=future)
    assert ok["errors"] == {}
    assert len(_stored_sessions(hass_storage)) == 1
    assert _stored_sessions(hass_storage)[0]["planned_end_ts"] is not None


async def test_start_rejects_gone_target(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A dismissed candidate no longer resolves: target_gone, nothing stored (D-10)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    hub = entry.runtime_data
    # The card's target list was read while the candidate was still there;
    # dismissing it before the start is the race target_gone covers (D-10).
    await hub.learning.async_record_decision("dismiss", "sig01")
    await hass.async_block_till_done()
    result = await _submit_start(hass, entry, PLUG, "candidate_sig01")
    assert "target_gone" in result["errors"].values()
    assert result["errors"] == {"target": "target_gone"}
    assert _stored_sessions(hass_storage) == []

    # The resolver also refuses the stored record shape directly.
    record = {"target_kind": "candidate", "target_id": "sig01"}
    assert (
        resolve_session_target(
            record, hub.learning.review.decisions, hub.devices.record
        )
        is None
    )


async def test_end_step_stops_the_subtraction(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Ending a session closes it with reason user and stops subtracting."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1100.0

    session_id = _stored_sessions(hass_storage)[0]["session_id"]
    await _end_session(hass, entry, session_id)
    record = _stored_sessions(hass_storage)[0]
    assert record["end_ts"] is not None
    assert record["end_reason"] == "user"

    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1500.0


async def test_planned_end_date_ends_the_session_on_a_tick(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A planned end date passing ends the session with reason end_date on a tick."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    planned = dt_util.utcnow() + timedelta(minutes=30)
    await _submit_start(
        hass, entry, PLUG, "candidate_sig01", end_date=planned.isoformat()
    )
    assert _stored_sessions(hass_storage)[0]["end_reason"] is None

    await _drive_grid(hass, freezer, 1)
    assert _stored_sessions(hass_storage)[0]["end_ts"] is None

    freezer.tick(timedelta(minutes=31))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()

    record = _stored_sessions(hass_storage)[0]
    assert record["end_ts"] is not None
    assert record["end_reason"] == "end_date"

    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1500.0


async def test_the_sessions_read_model_shows_the_empty_state_and_the_sessions(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """The card's read model is empty, then holds one running row naming plug and target (D-15)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    view = panel_views.sessions_view(entry.runtime_data)
    assert (view["active"], view["history"]) == ([], [])

    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    view = panel_views.sessions_view(entry.runtime_data)
    assert view["history"] == []
    assert [row["plug"] for row in view["active"]] == [PLUG]
    assert view["active"][0]["target_label"].startswith("Kettle")
    assert view["active"][0]["target_label"].endswith(" — plug session active")


async def test_second_session_leaves_the_first_byte_identical(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Session A ended, session B started: A stays byte-identical and named (SC3)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    first_id = _stored_sessions(hass_storage)[0]["session_id"]
    await _end_session(hass, entry, first_id)
    before = copy.deepcopy(_stored_sessions(hass_storage)[0])

    await _submit_start(hass, entry, PLUG, "candidate_sig02")

    sessions = _stored_sessions(hass_storage)
    assert len(sessions) == 2
    assert sessions[0] == before
    assert sessions[0]["target_id"] == "sig01"
    assert sessions[1]["target_id"] == "sig02"

    first = _session_rows(entry)[0]
    assert first["target_label"].startswith("Kettle")
    assert first["end_reason"] == "user"


async def test_session_target_label_follows_rename_merge_confirm_and_retire(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Earlier labels follow the target's rename, merge, confirm and retire (SC3)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    hub = entry.runtime_data
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    record_before = copy.deepcopy(_stored_sessions(hass_storage)[0])

    assert _session_rows(entry)[0]["target_label"].startswith("Kettle")

    await hub.learning.async_record_decision("rename", "sig01", name="Renamed load")
    assert _session_rows(entry)[0]["target_label"].startswith("Renamed load")
    assert _stored_sessions(hass_storage)[0] == record_before

    await hub.learning.async_record_decision("merge", "sig02", sources=["sig01"])
    assert _session_rows(entry)[0]["target_label"].startswith("Mixer")
    assert _stored_sessions(hass_storage)[0] == record_before

    await async_confirm_candidate(hass, entry, "sig02", "Mixer device")
    assert _session_rows(entry)[0]["target_label"].startswith("Mixer device")
    assert _stored_sessions(hass_storage)[0] == record_before

    await async_confirm_candidate(hass, entry, "sig03", "Survivor")
    uuid_sig02 = hub.devices.device_for_signature("sig02")
    uuid_sig03 = hub.devices.device_for_signature("sig03")
    await async_mark_retired(hub, uuid_sig02, uuid_sig03)
    await hass.async_block_till_done()

    assert _session_rows(entry)[0]["target_label"].startswith("Survivor")
    assert _stored_sessions(hass_storage)[0] == record_before


# ---------------------------------------------------------------------------
# Task 3: Energy dashboard edits, plug outages, restarts and the channel
# ---------------------------------------------------------------------------


async def _channel_row(
    hass: HomeAssistant, hub: Any, entity_id: str, role: str
) -> tuple[int, str, str, str] | None:
    """Return the buffer channel row for (entity_id, role), if any."""
    rows = await hass.async_add_executor_job(hub.writer.db.channel_rows)
    for row in rows:
        if row[1] == entity_id and row[2] == role:
            return row
    return None


async def test_available_plug_added_to_energy_dashboard_ends_the_session(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A plug that becomes a metered device ends the session (plug_metered, D-10).

    It is then subtracted once, as metered, never twice (T-06-15).
    """
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1100.0

    prefs = copy.deepcopy(std_prefs)
    prefs["device_consumption"].append(
        {"stat_consumption": "sensor.test_plug_energy", "stat_rate": PLUG}
    )
    await energy_manager.async_update(prefs)
    await hass.async_block_till_done()

    record = _stored_sessions(hass_storage)[0]
    assert record["end_ts"] is not None
    assert record["end_reason"] == "plug_metered"

    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    remainder = hass.states.get("sensor.powerguesser_remainder_power")
    assert float(remainder.state) == 1100.0
    assert remainder.attributes["metered_w"] == 400.0


async def test_unavailable_plug_is_reported_not_subtracted(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """An unavailable session plug is metered_unavailable, never counted as 0 W."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    hub = entry.runtime_data
    assert hub._session_values.get(PLUG) is not None

    async_set_power(hass, PLUG, "unavailable")
    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)

    remainder = hass.states.get("sensor.powerguesser_remainder_power")
    assert float(remainder.state) == 1500.0
    assert remainder.attributes["metered_unavailable"] == [PLUG]
    assert hub._session_values[PLUG] is None


async def test_device_target_session_is_recorded_but_not_subtracted_live(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A device-target session records the plug on its channel, not the remainder (D-25)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    hub = entry.runtime_data
    await async_confirm_candidate(hass, entry, "sig01", "Kettle")
    device_uuid = hub.devices.device_for_signature("sig01")
    assert device_uuid is not None

    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    before = float(hass.states.get("sensor.powerguesser_remainder_power").state)

    await _submit_start(hass, entry, PLUG, f"device_{device_uuid}")

    record = _stored_sessions(hass_storage)[0]
    assert record["target_kind"] == "device"
    assert record["target_id"] == device_uuid
    assert hub._session_metered_plugs == set()
    assert hub._session_values.get(PLUG) == 400.0

    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    after = float(hass.states.get("sensor.powerguesser_remainder_power").state)
    assert after == before

    await entry.runtime_data.writer.async_flush()
    row = await _channel_row(hass, hub, PLUG, "session")
    assert row is not None and row[3] == "session"


async def test_active_session_survives_a_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """After a reload the hub re-tracks the session plug and subtracts it again."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1100.0

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    reloaded = hass.config_entries.async_get_entry(entry.entry_id)
    assert reloaded is not None
    hub = reloaded.runtime_data
    assert hub._session_metered_plugs == {PLUG}

    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    assert float(
        hass.states.get("sensor.powerguesser_remainder_power").state
    ) == 1100.0
    assert hub._session_values.get(PLUG) == 400.0


async def test_session_channel_survives_session_end(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """An ended session keeps its channel row and samples but leaves held_channels."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    hub = entry.runtime_data
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    async_set_power(hass, "sensor.grid_power", 1500)
    await _drive_grid(hass, freezer, 4)
    row = await _channel_row(hass, hub, PLUG, "session")
    assert row is not None
    session_channel_id = row[0]
    assert session_channel_id in hub.writer.held_channels

    await entry.runtime_data.writer.async_flush()
    session_id = _stored_sessions(hass_storage)[0]["session_id"]
    await _end_session(hass, entry, session_id)
    await hass.async_block_till_done()
    await entry.runtime_data.writer.async_flush()
    await hass.async_block_till_done()

    still_there = await _channel_row(hass, entry.runtime_data, PLUG, "session")
    assert still_there == row
    assert session_channel_id not in entry.runtime_data.writer.held_channels

    data, _layout = await async_read_buffer(hass)
    samples = data[(PLUG, "session")]
    assert samples, "the session channel kept no samples"
    assert samples[-1][1] is None
    assert any(w == 400 for _ts, w in samples if w is not None)


async def test_session_listeners_do_not_accumulate(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Rebuilds do not pile up trackers, and an ended session's plug is dropped."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    hub = entry.runtime_data
    await _submit_start(hass, entry, PLUG, "candidate_sig01")

    await hub.async_rebuild()
    baseline = len(hub._unsub_trackers)
    assert baseline > 0
    for _ in range(3):
        await hub.async_rebuild()
        assert len(hub._unsub_trackers) == baseline

    session_id = _stored_sessions(hass_storage)[0]["session_id"]
    await _end_session(hass, entry, session_id)
    await hass.async_block_till_done()

    assert hub._session_values == {}
    async_set_power(hass, PLUG, 999)
    await hass.async_block_till_done()
    assert PLUG not in hub._session_values
    assert len(hub._unsub_trackers) == baseline


# ---------------------------------------------------------------------------
# Task 1 (Plan 06-09): a device-target session validates the confirmed device
# ---------------------------------------------------------------------------


def _device_power_entity(hass: HomeAssistant, entry: Any, dev_uuid: str) -> str:
    """Return the device's power sensor entity_id from the entity registry."""
    reg = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(reg, entry.entry_id):
        if ent.unique_id == f"{entry.entry_id}_{dev_uuid}_power":
            return ent.entity_id
    raise AssertionError(f"no power sensor for device {dev_uuid}")


async def _seed_device_session(
    hass: HomeAssistant,
    entry: Any,
    *,
    device_uuid: str,
    window_days: int,
) -> int:
    """Seed an active device-target session over the last window_days and return its plug channel."""
    hub = entry.runtime_data
    review = hub.learning.review
    now = dt_util.utcnow()
    review._sessions.append(
        {
            "session_id": "sess-kettle",
            "plug_entity_id": ENTITY_KETTLE_SESSION,
            "target_kind": "device",
            "target_id": device_uuid,
            "start_ts": (now - timedelta(days=window_days)).isoformat(),
            "end_ts": None,
            "planned_end_ts": None,
            "end_reason": None,
        }
    )
    await review._sessions_store.async_save({"sessions": review._sessions})
    # The rebuild registers the session channel (kind session) for the plug.
    await hub.async_rebuild()
    await hass.async_block_till_done()
    return 0


async def _zero_session_baseline(hass: HomeAssistant, channel: int, ts_ms: int) -> None:
    """Set the session channel's samples before ts_ms to 0 W (weak baseline fixture)."""
    buf_path = hass.config.path(BUFFER_DIR, BUFFER_FILE)

    def _run() -> None:
        conn = sqlite3.connect(buf_path, timeout=30)
        try:
            conn.execute(
                "UPDATE samples SET w = 0 WHERE ch = ? AND ts < ? AND w IS NOT NULL",
                (channel, ts_ms),
            )
            conn.commit()
        finally:
            conn.close()

    await hass.async_add_executor_job(_run)


async def test_device_session_validates_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    inprocess_worker: None,
) -> None:
    """A device-target session that clears the P5 bar validates the device (REV-04, D-13).

    No shadow set is seeded, so this exercises the no_shadow_set-plus-sessions
    branch: the report stays refused/no_shadow_set yet carries the session
    verdict, and the device reads status validated via plug_session.
    """
    seed_candidates(
        hass_storage, [make_switched_candidate("sig01", "Kettle", rise_w=2000.0)]
    )
    energy_manager.data = copy.deepcopy(std_prefs)
    # Pin the clock before any entity state is written so every timestamp below
    # is on the fixed instant, not the real wall-clock.
    _fixed_move(freezer)
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    hub = entry.runtime_data

    await async_confirm_candidate(hass, entry, "sig01", "Kettle")
    device_uuid = hub.devices.device_for_signature("sig01")
    assert device_uuid is not None

    await _seed_device_session(hass, entry, device_uuid=device_uuid, window_days=15)
    data = await async_fill_synth_buffer(
        hass, entry, SynthSpec(days=20, kettle_session=True)
    )
    session_ch = data.channel_ids[ENTITY_KETTLE_SESSION]
    await hub.writer.async_flush()

    # The plug's earlier-window readings are 0 W (the device was idle before the
    # holdout), so the constant-baseline is deliberately weak enough for the
    # D-07 energy beat (an honest v0.x limitation, see the engine test).
    # Derive "today" from the local clock — dt_util.now(), the same basis the
    # worker's day bounds and the synth buffer use. start_of_local_day(utcnow())
    # reads the UTC date (HA only re-tags it with the local zone), so it lands a
    # day late whenever the local date differs from the UTC date, which zeroed
    # the first holdout day and pushed the energy error past the bar.
    today_midnight = dt_util.start_of_local_day(dt_util.now())
    holdout_start_ms = int(
        round((today_midnight - timedelta(days=7)).timestamp() * 1000)
    )
    await _zero_session_baseline(hass, session_ch, holdout_start_ms)

    res = await hass.services.async_call(
        DOMAIN, "run_validation", {}, blocking=True, return_response=True
    )
    assert res["status"] == "refused"
    assert res["reason"] == "no_shadow_set"
    sessions = res["sessions"]
    assert len(sessions) == 1
    record = sessions[0]
    assert record["passes"] is True
    assert record["device_uuid"] == device_uuid
    assert record["name"] == "Kettle"
    assert record["window_start"] and record["window_end"]
    assert record["holdout_start"] and record["holdout_end"]

    power_eid = _device_power_entity(hass, entry, device_uuid)
    attrs = dict(hass.states.get(power_eid).attributes)
    assert attrs["status"] == "validated"
    assert attrs["validation_basis"] == "plug_session"
    assert attrs["unvalidated"] is False
    assert attrs["validation_error_pct"] == record["energy_error_pct"]
    assert attrs["validation_session_start"] == record["window_start"]
    assert attrs["validation_session_end"] == record["window_end"]


async def test_short_device_session_stays_provisional(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    inprocess_worker: None,
) -> None:
    """A 5-day session has no baseline/holdout day, so the device stays provisional."""
    seed_candidates(
        hass_storage, [make_switched_candidate("sig01", "Kettle", rise_w=2000.0)]
    )
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    hub = entry.runtime_data

    await async_confirm_candidate(hass, entry, "sig01", "Kettle")
    device_uuid = hub.devices.device_for_signature("sig01")
    assert device_uuid is not None

    await _seed_device_session(hass, entry, device_uuid=device_uuid, window_days=5)
    await async_fill_synth_buffer(hass, entry, SynthSpec(days=20, kettle_session=True))
    await hub.writer.async_flush()

    res = await hass.services.async_call(
        DOMAIN, "run_validation", {}, blocking=True, return_response=True
    )
    assert res["status"] == "refused"
    assert res["reason"] == "no_shadow_set"
    sessions = res["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["passes"] is False
    assert sessions[0]["status"] == "refused"

    power_eid = _device_power_entity(hass, entry, device_uuid)
    attrs = dict(hass.states.get(power_eid).attributes)
    assert attrs["status"] == "provisional"
    assert attrs["unvalidated"] is True
    # The session period is still stored and visible.
    assert attrs["validation_session_start"] == sessions[0]["window_start"]
    assert attrs["validation_session_end"] == sessions[0]["window_end"]


# ---------------------------------------------------------------------------
# Task 2 (Plan 06-09): session windows shape learning
# ---------------------------------------------------------------------------


async def _seed_candidate_session(
    hass: HomeAssistant,
    entry: Any,
    *,
    plug: str,
    sig_id: str,
    window_days: int,
) -> str:
    """Seed an active candidate-target session over the last window_days."""
    hub = entry.runtime_data
    review = hub.learning.review
    now = dt_util.utcnow()
    session_id = f"sess-{sig_id}"
    review._sessions.append(
        {
            "session_id": session_id,
            "plug_entity_id": plug,
            "target_kind": "candidate",
            "target_id": sig_id,
            "start_ts": (now - timedelta(days=window_days)).isoformat(),
            "end_ts": None,
            "planned_end_ts": None,
            "end_reason": None,
        }
    )
    await review._sessions_store.async_save({"sessions": review._sessions})
    await hub.async_rebuild()
    await hass.async_block_till_done()
    return session_id


async def test_candidate_session_is_a_labelled_line_named_from_the_record(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    tmp_path: Path,
) -> None:
    """A candidate session window becomes a plug line named after the record (D-12, SC3)."""
    seed_candidates(
        hass_storage,
        [
            make_switched_candidate("sig01", "Kettle", rise_w=2000.0),
            make_switched_candidate("sig02", "Mixer", rise_w=1200.0),
        ],
    )
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    hub = entry.runtime_data

    session_a = await _seed_candidate_session(
        hass, entry, plug=ENTITY_KETTLE_SESSION, sig_id="sig01", window_days=15
    )
    data = await async_fill_synth_buffer(
        hass, entry, SynthSpec(days=20, kettle_session=True)
    )
    await hub.writer.async_flush()
    session_ch = data.channel_ids[ENTITY_KETTLE_SESSION]
    stage_dir = tmp_path / "learning_job"

    def _build() -> tuple[dict[str, Any], dict[str, Any], int]:
        return hub.learning._build_extract_job_data(stage_dir)

    job, cache_key, _end = await hass.async_add_executor_job(_build)
    windows = job["session_windows"]
    assert len(windows) == 1
    assert windows[0]["target_kind"] == "candidate"
    assert windows[0]["channel"] == session_ch
    assert windows[0]["key"] >= 1_000_000
    assert "Kettle" in windows[0]["label"]
    # The prepare cache key carries the same windows.
    assert cache_key["session_windows"] == windows

    # The extract stage turns the window into a plug line keyed by its window.
    def _extract() -> tuple[dict[str, Any], dict[str, Any]]:
        from custom_components.powerguesser.engine.learning.worker import extract

        res = extract(dict(job))
        return res["digest"], res["meta"]

    digest, meta = await hass.async_add_executor_job(_extract)
    window_key = windows[0]["key"]
    assert window_key in meta["plugs"].values()
    assert digest["plugs"], "the session window produced no reference line"
    channel_rows = await hass.async_add_executor_job(hub.writer.db.channel_rows)
    names = hub.learning._plug_names(meta, channel_rows)
    assert any("Kettle" in value for value in names.values())

    # After A ends and B (same plug, target Y) starts, A keeps X's label.
    await hub.learning.review.async_end_session(session_a, "user")
    await hass.async_block_till_done()
    await _seed_candidate_session(
        hass, entry, plug=ENTITY_KETTLE_SESSION, sig_id="sig02", window_days=5
    )
    job2, _ck2, _e2 = await hass.async_add_executor_job(_build)
    by_key = {window["key"]: window for window in job2["session_windows"]}
    assert window_key in by_key
    assert "Kettle" in by_key[window_key]["label"]
    assert any("Mixer" in window["label"] for window in job2["session_windows"])


async def test_candidate_session_produces_no_device_session_entry(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    inprocess_worker: None,
) -> None:
    """A candidate-target session never produces a report sessions entry (D-25, D-32)."""
    seed_candidates(
        hass_storage, [make_switched_candidate("sig01", "Kettle", rise_w=2000.0)]
    )
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    hub = entry.runtime_data

    await _seed_candidate_session(
        hass, entry, plug=ENTITY_KETTLE_SESSION, sig_id="sig01", window_days=15
    )
    await async_fill_synth_buffer(hass, entry, SynthSpec(days=20, kettle_session=True))
    await hub.writer.async_flush()

    res = await hass.services.async_call(
        DOMAIN, "run_validation", {}, blocking=True, return_response=True
    )
    assert res["status"] == "refused"
    assert res["reason"] == "no_shadow_set"
    # No device-target session: no sessions key and no confirmed device touched.
    assert "sessions" not in res
    assert res["confirmed_devices"] == []


# ---------------------------------------------------------------------------
# REV-04: entry removal must delete the plug-session Store
# ---------------------------------------------------------------------------


async def test_remove_entry_deletes_the_sessions_store(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """Removing the entry deletes powerguesser.review_sessions (REV-04).

    Without this the records survive entry removal, so a remove/re-add restores
    stale open sessions and a ghost session plug is re-tracked and (for a
    candidate target) silently subtracted from the remainder.
    """
    from homeassistant.helpers.storage import Store

    from custom_components.powerguesser import async_remove_entry

    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    assert _stored_sessions(hass_storage), "the session was not stored"
    assert SESSIONS_STORE_KEY in hass_storage

    await async_remove_entry(hass, entry)

    assert SESSIONS_STORE_KEY not in hass_storage
    assert (
        await Store(hass, SESSIONS_STORE_VERSION, SESSIONS_STORE_KEY).async_load()
        is None
    )


# -- 26.2 D-16: a session plug as of the sample's time stamp -------------------


async def _poll_with_late_plug(hass: HomeAssistant, freezer: Any, watts: float) -> None:
    """One poll of the grid; the session plug writes 0.2 s after it."""
    await async_advance(hass, freezer, 10.0)
    async_set_power(hass, "sensor.grid_power", 1500)
    freezer.tick(timedelta(milliseconds=200))
    async_set_power(hass, PLUG, watts)
    await async_advance(hass, freezer, 0.4)


async def test_a_candidate_session_plug_is_read_as_of_the_time_stamp(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A write between the grid's write and the publish counts from the next one."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _submit_start(hass, entry, PLUG, "candidate_sig01")
    hub = entry.runtime_data
    # The rebuild published at once.
    assert hub.coordinator.data.remainder_w == 1100.0

    await async_advance(hass, freezer, 10.0)
    publishes = record_publishes(hub)
    async_set_power(hass, "sensor.grid_power", 1500)
    assert publishes == []
    freezer.tick(timedelta(milliseconds=200))
    async_set_power(hass, PLUG, 900)
    await async_advance(hass, freezer, 0.4)
    assert [(s.remainder_w, s.metered_w) for s in publishes] == [(1100.0, 400.0)]

    await async_advance(hass, freezer, 10.0)
    async_set_power(hass, "sensor.grid_power", 1500)
    await async_advance(hass, freezer, 0.6)
    assert (publishes[-1].remainder_w, publishes[-1].metered_w) == (600.0, 900.0)


async def test_a_confirmed_device_session_plug_is_never_subtracted(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A device-target plug stays out of every publish, early or late (D-25)."""
    entry = await _setup_session_home(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    hub = entry.runtime_data
    await async_confirm_candidate(hass, entry, "sig01", "Kettle")
    device_uuid = hub.devices.device_for_signature("sig01")
    await _submit_start(hass, entry, PLUG, f"device_{device_uuid}")
    assert hub._session_metered_plugs == set()
    publishes = record_publishes(hub)

    await _poll_with_late_plug(hass, freezer, 900)
    await _poll_with_late_plug(hass, freezer, 100)

    assert publishes
    assert {(s.metered_w, s.metered_unavailable) for s in publishes} == {(0.0, ())}
    assert publishes[-1].signed_residual_w == 1500.0
