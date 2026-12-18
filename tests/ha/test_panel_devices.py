"""HA tests for the panel's Devices read commands (PANEL-05; D-15, D-16, T-11-11..13).

Plan 11-03 Task 1: the devices list is one honest row per confirmed device,
read-only, retired and unconfirmed devices absent, with one validation chip
whose figure rules are decided from the live device view (never the report's
``confirmed_devices`` snapshot). Task 2 adds the detail and Task 3 the report.
"""

import copy
from typing import Any
from unittest.mock import AsyncMock

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.engine.validation.constants import (
    MIN_COVERED_HOLDOUT_DAYS,
    MIN_USABLE_DAYS,
)
from custom_components.powerguesser.const import (
    DEVICE_STATE_STORE_KEY,
    DEVICES_STORE_KEY,
    LEARNING_STORE_KEY,
    VALIDATION_STORE_KEY,
)
from tests.conftest import (
    async_mark_retired,
    async_confirm_candidate,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
    seed_validation_report,
)

KETTLE_CLASS = "switched_1.5_3kw_1_level"
HOLDOUT_START = "2026-11-10T00:00:00+00:00"
HOLDOUT_END = "2026-11-17T00:00:00+00:00"
TRAIN_CUTOFF = "2026-11-10T00:00:00+00:00"

# The UI-SPEC Verification Matrix item 9 XSS fixture: it must round-trip as the
# exact plain string (D-06, SC3, T-11-12).
XSS_NAME = "<img src=x onerror=alert(1)> **bold**"

# The four stores a Devices read must never write (T-11-13).
_STORE_KEYS = (
    DEVICES_STORE_KEY,
    DEVICE_STATE_STORE_KEY,
    VALIDATION_STORE_KEY,
    LEARNING_STORE_KEY,
)


def _passing_class(class_name: str = KETTLE_CLASS, **overrides: Any) -> dict[str, Any]:
    """One D-08-passing class entry as the report builder writes it."""
    entry: dict[str, Any] = {
        "class": class_name,
        "peers": 3,
        "passing": 2,
        "median_error_pct": 11.0,
        "max_error_pct": 20.0,
        "median_nde": 0.25,
        "median_mae_w": 180.0,
        "median_baseline_nde": 0.4,
        "n_events": 30,
        "peer_entities": ["sensor.kettle_power", "sensor.plug_two_power"],
        "passes": True,
    }
    entry.update(overrides)
    return entry


def _ok_report(classes: list[dict[str, Any]] | None = None, **overrides: Any) -> dict[str, Any]:
    """An ok report in the stored v1 shape (ISO strings already stamped)."""
    report: dict[str, Any] = {
        "status": "ok",
        "reason": None,
        "train_cutoff": TRAIN_CUTOFF,
        "holdout": {"start": HOLDOUT_START, "end": HOLDOUT_END},
        "classes": classes if classes is not None else [_passing_class()],
        "devices": [],
        "refusals": [],
        "not_discovered": [],
    }
    report.update(overrides)
    return report


async def _setup_confirmed(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    candidates: list[dict[str, Any]],
    report: dict[str, Any] | None = None,
    plug_classes: dict[str, str] | None = None,
    confirm: list[str] | None = None,
) -> Any:
    """Seed candidates (+ optional report), set up, confirm the named candidates."""
    if report is not None:
        seed_validation_report(hass_storage, report, plug_classes)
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


async def _devices(ws: Any, msg_id: int = 1) -> dict[str, Any]:
    await ws.send_json({"id": msg_id, "type": "powerguesser/devices/list"})
    return await ws.receive_json()


async def _detail(ws: Any, uuid: str, msg_id: int = 2) -> dict[str, Any]:
    await ws.send_json(
        {"id": msg_id, "type": "powerguesser/devices/detail", "uuid": uuid}
    )
    return await ws.receive_json()


async def _report(ws: Any, msg_id: int = 3) -> dict[str, Any]:
    await ws.send_json({"id": msg_id, "type": "powerguesser/devices/report"})
    return await ws.receive_json()


def _ms(iso: str) -> int:
    """The epoch milliseconds of an ISO timestamp (the test's own conversion)."""
    from datetime import datetime

    return int(round(datetime.fromisoformat(iso).timestamp() * 1000))


def _rows(answer: dict[str, Any]) -> list[dict[str, Any]]:
    assert answer["success"], answer
    return answer["result"]["devices"]


def _store_snapshot(hass_storage: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(hass_storage.get(key)) for key in _STORE_KEYS}


async def test_list_class_holdout_is_validated(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A class-holdout device reads validated with the class median as its
    figure even while its attributes status stays provisional (D-15, T-11-11)."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    candidate["scores"]["validation_error_pct"] = 3.2
    candidate["scores"]["validation_basis"] = "learning_split"
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate], report=_ok_report()
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")
    # The attributes status never says validated for a class-holdout device.
    assert entry.runtime_data.devices.attributes(dev_uuid)["status"] == "provisional"

    ws = await hass_ws_client(hass)
    row = next(r for r in _rows(await _devices(ws)) if r["uuid"] == dev_uuid)
    assert row["unvalidated"] is False
    assert row["via"] == "class_holdout"
    assert row["error_pct"] == 11.0
    assert row["split_pct"] is None
    assert row["drift"] is False


async def test_list_plug_session_without_report_is_validated(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A passing plug session validates a device without any report (D-15)."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    devices = entry.runtime_data.devices
    dev_uuid = devices.device_for_signature("sig-kettle")
    active_v = devices.record(dev_uuid)["active_v"]
    devices.apply_validation(
        {
            "status": "ok",
            "reason": None,
            "classes": [],
            "devices": [],
            "refusals": [],
            "not_discovered": [],
            "sessions": [
                {
                    "session_id": "sess-kettle",
                    "device_uuid": dev_uuid,
                    "artefact_v": active_v,
                    "passes": True,
                    "energy_error_pct": 6.0,
                    "window_start": "2026-11-03T00:00:00+00:00",
                    "window_end": "2026-11-18T00:00:00+00:00",
                }
            ],
        }
    )

    ws = await hass_ws_client(hass)
    row = next(r for r in _rows(await _devices(ws)) if r["uuid"] == dev_uuid)
    assert row["unvalidated"] is False
    assert row["via"] == "plug_session"
    assert row["error_pct"] == 6.0
    assert row["split_pct"] is None


async def test_list_unvalidated_split_only(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Without a passing validation the learning-split figure appears only as
    split_pct under Unvalidated, never as error_pct (D-15, PANEL-05)."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    candidate["scores"]["validation_error_pct"] = 3.2
    candidate["scores"]["validation_basis"] = "learning_split"
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    row = next(r for r in _rows(await _devices(ws)) if r["uuid"] == dev_uuid)
    assert row["unvalidated"] is True
    assert row["via"] is None
    assert row["error_pct"] is None
    assert row["split_pct"] == 3.2


async def test_list_excludes_retired(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Retired and unconfirmed devices are absent from the list (owner Q5)."""
    candidates = [
        make_switched_candidate("sig-oven", "Oven", rise_w=2200.0),
        make_switched_candidate("sig-toaster", "Toaster", rise_w=900.0),
        make_switched_candidate("sig-extra", "Unconfirmed", rise_w=700.0),
    ]
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        candidates,
        confirm=["sig-oven", "sig-toaster"],
    )
    devices = entry.runtime_data.devices
    oven = devices.device_for_signature("sig-oven")
    toaster = devices.device_for_signature("sig-toaster")
    await async_mark_retired(entry.runtime_data, toaster, oven)

    ws = await hass_ws_client(hass)
    rows = _rows(await _devices(ws))
    uuids = [row["uuid"] for row in rows]
    assert uuids == [oven]
    assert toaster not in uuids


async def test_list_ordering_and_names(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Rows follow confirmed_entries order (name ascending) with plain names."""
    candidates = [
        make_switched_candidate("sig-b", "Bravo", rise_w=900.0),
        make_switched_candidate("sig-a", "Alpha", rise_w=2000.0),
    ]
    await _setup_confirmed(hass, energy_manager, std_prefs, hass_storage, candidates)
    ws = await hass_ws_client(hass)
    rows = _rows(await _devices(ws))
    assert [row["name"] for row in rows] == ["Alpha", "Bravo"]
    assert all(row["kind"] == "switched" for row in rows)


async def test_list_xss_name_round_trips(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A markup device name round-trips byte-identical as a plain string (T-11-12)."""
    candidate = make_switched_candidate("sig-xss", XSS_NAME, rise_w=2000.0)
    await _setup_confirmed(hass, energy_manager, std_prefs, hass_storage, [candidate])
    ws = await hass_ws_client(hass)
    row = next(r for r in _rows(await _devices(ws)) if r["name"] == XSS_NAME)
    assert row["name"] == XSS_NAME


async def test_list_not_loaded(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no loaded entry, devices/list answers not_loaded."""
    entry = await _setup_confirmed(hass, energy_manager, std_prefs, hass_storage, [])
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)
    answer = await _devices(ws)
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "not_loaded"


async def test_devices_commands_write_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Opening the Devices tab writes no device, report or learning state (T-11-13)."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate], report=_ok_report()
    )
    ws = await hass_ws_client(hass)
    before = _store_snapshot(hass_storage)

    assert (await _devices(ws, 1))["success"]
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")
    assert (await _detail(ws, dev_uuid, 2))["success"]
    assert (await _report(ws, 3))["success"]
    await hass.async_block_till_done()

    after = _store_snapshot(hass_storage)
    assert after == before


# --- Task 2: the device detail (PANEL-05; D-15, D-16) -----------------------


async def test_detail_plug_session_window(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A plug-session device carries its session window in ms and no class figures."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    devices = entry.runtime_data.devices
    dev_uuid = devices.device_for_signature("sig-kettle")
    active_v = devices.record(dev_uuid)["active_v"]
    window_start = "2026-11-03T00:00:00+00:00"
    window_end = "2026-11-18T00:00:00+00:00"
    devices.apply_validation(
        {
            "status": "ok",
            "reason": None,
            "classes": [],
            "devices": [],
            "refusals": [],
            "not_discovered": [],
            "sessions": [
                {
                    "session_id": "sess-kettle",
                    "device_uuid": dev_uuid,
                    "artefact_v": active_v,
                    "passes": True,
                    "energy_error_pct": 6.0,
                    "window_start": window_start,
                    "window_end": window_end,
                }
            ],
        }
    )

    ws = await hass_ws_client(hass)
    answer = await _detail(ws, dev_uuid)
    assert answer["success"], answer
    result = answer["result"]
    assert result["device"]["via"] == "plug_session"
    validation = result["validation"]
    assert validation["session_from_ms"] == _ms(window_start)
    assert validation["session_to_ms"] == _ms(window_end)
    assert validation["class"] is None and validation["peers"] is None
    assert validation["nde"] is None and validation["n_events"] is None
    assert validation["holdout_start_ms"] is None


async def test_detail_class_holdout_figures(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A class-holdout device carries class, peers, metrics, window and cutoff."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate], report=_ok_report()
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    result = (await _detail(ws, dev_uuid))["result"]
    assert result["device"]["via"] == "class_holdout"
    validation = result["validation"]
    assert validation["class"] == KETTLE_CLASS
    assert validation["peers"] == 3
    assert validation["nde"] == 0.25
    assert validation["mae_w"] == 180.0
    assert validation["baseline_nde"] == 0.4
    assert validation["n_events"] == 30
    assert validation["holdout_start_ms"] == _ms(HOLDOUT_START)
    assert validation["holdout_end_ms"] == _ms(HOLDOUT_END)
    assert validation["train_cutoff_ms"] == _ms(TRAIN_CUTOFF)
    assert validation["session_from_ms"] is None


async def test_detail_unvalidated_carries_no_figure(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unvalidated device carries no validation figure and only split_pct."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    candidate["scores"]["validation_error_pct"] = 3.2
    candidate["scores"]["validation_basis"] = "learning_split"
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    result = (await _detail(ws, dev_uuid))["result"]
    assert result["device"]["unvalidated"] is True
    assert result["device"]["split_pct"] == 3.2
    validation = result["validation"]
    # DISM-06 adds excluded_n (a count, 0 here) beside the figures; every figure
    # itself stays None for an unvalidated device.
    assert validation["excluded_n"] == 0
    assert all(
        value is None for key, value in validation.items() if key != "excluded_n"
    )


async def test_detail_drift_insufficient(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Before any evaluation the drift block reads insufficient (never "no drift")."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    drift = (await _detail(ws, dev_uuid))["result"]["drift"]
    assert drift["detected"] is False
    assert drift["reason"] is None
    assert drift["since_ms"] is None
    assert drift["evidence"] == "insufficient"


async def test_detail_drift_live_timestamp_and_class_date(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A live drift timestamp and a class drift since-date both become since_ms (D-16)."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [candidate],
        report=_ok_report(classes=[_passing_class(drift=True, drift_since="2026-11-24")]),
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    drift = (await _detail(ws, dev_uuid))["result"]["drift"]
    assert drift["detected"] is True
    # The class-holdout drift outranks, with its reason and its date-only since.
    assert drift["reason"] == "validation_error_rising"
    assert drift["evidence"] == "insufficient"
    # A date-only since lands on the local calendar day start (D-16): the same
    # date the HA user reads, at local midnight in the HA zone.
    from datetime import datetime

    from homeassistant.util import dt as dt_util

    local = datetime.fromtimestamp(
        drift["since_ms"] / 1000, tz=dt_util.get_default_time_zone()
    )
    assert local.date().isoformat() == "2026-11-24"
    assert (local.hour, local.minute) == (0, 0)

    # A live drift timestamp passes its reason code through unchanged.
    record = entry.runtime_data.devices.record(dev_uuid)
    validation = record.setdefault("validation", {})
    validation["drift"] = {
        "drift": True,
        "reason": "match_score_low",
        "since": "2026-11-20T10:00:00+00:00",
    }
    validation["class"] = None
    drift = (await _detail(ws, dev_uuid, 3))["result"]["drift"]
    assert drift["detected"] is True
    assert drift["reason"] == "match_score_low"
    assert drift["since_ms"] == _ms("2026-11-20T10:00:00+00:00")


async def test_detail_gone_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unknown, retired or unconfirmed uuid answers conflict (D-14)."""
    candidates = [
        make_switched_candidate("sig-oven", "Oven", rise_w=2200.0),
        make_switched_candidate("sig-toaster", "Toaster", rise_w=900.0),
    ]
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, candidates
    )
    devices = entry.runtime_data.devices
    oven = devices.device_for_signature("sig-oven")
    toaster = devices.device_for_signature("sig-toaster")
    await async_mark_retired(entry.runtime_data, toaster, oven)

    ws = await hass_ws_client(hass)
    unknown = await _detail(ws, "no-such-uuid", 1)
    assert unknown["success"] is False, unknown
    assert unknown["error"]["code"] == "conflict"

    retired = await _detail(ws, toaster, 2)
    assert retired["success"] is False, retired
    assert retired["error"]["code"] == "conflict"


async def test_detail_carries_device_evidence(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The detail carries the device's evidence block (state/data), never the report's."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")

    ws = await hass_ws_client(hass)
    evidence = (await _detail(ws, dev_uuid))["result"]["evidence"]
    # A device with an active artefact but no stored evidence reads pending.
    assert set(evidence) == {"state", "data"}
    assert evidence["state"] in {"ready", "pending", "failed", "none"}


# --- Task 3: the validation report card (PANEL-05; D-17, T-11-10) -----------

_GENERATED = "2026-11-29T12:00:00+00:00"
_HOLDOUT_START_MS = 1_762_600_000_000
_HOLDOUT_END_MS = 1_763_200_000_000
_TRAIN_CUTOFF_MS = 1_762_000_000_000


def _plug_device(**overrides: Any) -> dict[str, Any]:
    """One stored plug-device entry with the id/name fields the report keeps."""
    entry: dict[str, Any] = {
        "entity_id": "sensor.secret_plug_power",
        "signature_id": "sig-secret-abc",
        "channel": 7,
        "class": KETTLE_CLASS,
        "n_events": 12,
        "energy_error_pct": 11.0,
        "passes": True,
    }
    entry.update(overrides)
    return entry


def _stored_ok_report(
    *,
    devices: list[dict[str, Any]] | None = None,
    classes: list[dict[str, Any]] | None = None,
    sessions: list[dict[str, Any]] | None = None,
    holdout_start_ms: int = _HOLDOUT_START_MS,
    holdout_end_ms: int = _HOLDOUT_END_MS,
    train_cutoff_ms: int = _TRAIN_CUTOFF_MS,
) -> dict[str, Any]:
    """A stored ok report in the shape validation.py writes (numeric + ISO)."""
    report: dict[str, Any] = {
        "status": "ok",
        "reason": None,
        "schema_version": 1,
        "generated_at": _GENERATED,
        "train_cutoff_ms": train_cutoff_ms,
        "train_cutoff": TRAIN_CUTOFF,
        "holdout": {
            "start_ms": holdout_start_ms,
            "end_ms": holdout_end_ms,
            "start": HOLDOUT_START,
            "end": HOLDOUT_END,
        },
        "thresholds": {
            "min_usable_days": 28,
            "min_covered_holdout_days": 5,
            "min_events_figure": 5,
            "min_events_pass": 8,
            "max_device_error_pct": 20.0,
            "class_min_passing": 2,
            "class_max_median_pct": 25.0,
            "class_max_peer_pct": 35.0,
        },
        "devices": devices if devices is not None else [],
        "classes": classes if classes is not None else [],
        "refusals": [],
        "not_discovered": [],
    }
    if sessions is not None:
        report["sessions"] = sessions
    return report


async def test_report_none(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no stored report the card reads the none state with no figures."""
    await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
    )
    ws = await hass_ws_client(hass)
    result = (await _report(ws))["result"]
    assert result["state"] == "none"
    assert result["thresholds"] is None
    assert result["measured"] is None and result["passed"] is None
    assert result["classes"] == [] and result["sessions"] == []
    assert result["holdout"] is None and result["train_cutoff_ms"] is None


@pytest.mark.parametrize(
    "reason",
    ["no_shadow_set", "grid_mismatch", "event_types_mismatch", "insufficient_data"],
)
async def test_report_refused_reasons_and_thresholds(
    reason: str,
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A refused report keeps its reason and carries the two data-gate thresholds."""
    await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
        report={"status": "refused", "reason": reason, "generated_at": _GENERATED},
    )
    ws = await hass_ws_client(hass)
    result = (await _report(ws))["result"]
    assert result["state"] == "refused"
    assert result["reason"] == reason
    assert result["thresholds"]["min_usable_days"] == MIN_USABLE_DAYS
    assert result["thresholds"]["min_covered_holdout_days"] == MIN_COVERED_HOLDOUT_DAYS


async def test_report_not_passed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An ok report where nothing passed reads not_passed with its measured count."""
    report = _stored_ok_report(
        devices=[_plug_device(passes=False), _plug_device(passes=False, channel=8)]
    )
    await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
        report=report,
    )
    ws = await hass_ws_client(hass)
    result = (await _report(ws))["result"]
    assert result["state"] == "not_passed"
    assert result["measured"] == 2 and result["passed"] == 0
    assert result["classes_passed"] == 0 and result["sessions_passed"] == 0


async def test_report_passed_counts(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An ok report with a pass reads passed with measured/passed and class/session counts."""
    report = _stored_ok_report(
        devices=[_plug_device(passes=True), _plug_device(passes=False, channel=8)],
        classes=[_passing_class(), _passing_class("other", passes=False, peers=1, passing=0)],
        sessions=[
            {
                "session_id": "s1",
                "device_uuid": "gone",
                "passes": True,
                "energy_error_pct": 6.0,
                "window_start": "2026-11-03T00:00:00+00:00",
                "window_end": "2026-11-18T00:00:00+00:00",
            }
        ],
    )
    await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
        report=report,
    )
    ws = await hass_ws_client(hass)
    result = (await _report(ws))["result"]
    assert result["state"] == "passed"
    assert result["measured"] == 2 and result["passed"] == 1
    assert result["classes_passed"] == 1
    assert result["sessions_passed"] == 1
    assert result["thresholds"]["max_device_error_pct"] == 20.0
    assert result["holdout"] == {"start_ms": _HOLDOUT_START_MS, "end_ms": _HOLDOUT_END_MS}
    assert result["train_cutoff_ms"] == _TRAIN_CUTOFF_MS


async def test_report_holdout_zero_is_null(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A zero holdout/cutoff becomes null, never a 1970 window."""
    report = _stored_ok_report(
        devices=[_plug_device()], holdout_start_ms=0, holdout_end_ms=0, train_cutoff_ms=0
    )
    await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
        report=report,
    )
    ws = await hass_ws_client(hass)
    result = (await _report(ws))["result"]
    assert result["holdout"] is None
    assert result["train_cutoff_ms"] is None


async def test_report_session_name_resolves_from_uuid(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A session row carries the device name, or null when the device is gone."""
    candidate = make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)
    entry = await _setup_confirmed(
        hass, energy_manager, std_prefs, hass_storage, [candidate]
    )
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")
    report = _stored_ok_report(
        devices=[_plug_device()],
        sessions=[
            {
                "session_id": "s1",
                "device_uuid": dev_uuid,
                "passes": True,
                "energy_error_pct": 6.0,
                "window_start": "2026-11-03T00:00:00+00:00",
                "window_end": "2026-11-18T00:00:00+00:00",
            },
            {
                "session_id": "s2",
                "device_uuid": "gone",
                "passes": False,
                "reason": "model_error",
                "window_start": "2026-11-03T00:00:00+00:00",
                "window_end": "2026-11-18T00:00:00+00:00",
            },
        ],
    )
    entry.runtime_data.validation._report = report
    ws = await hass_ws_client(hass)
    sessions = (await _report(ws))["result"]["sessions"]
    by_id = {s["name"]: s for s in sessions}
    assert by_id["Kettle"]["passes"] is True
    assert by_id["Kettle"]["error_pct"] == 6.0
    # The gone device's session keeps its reason code and a null figure.
    assert by_id[None]["passes"] is False
    assert by_id[None]["reason"] == "model_error"
    assert by_id[None]["error_pct"] is None


async def test_report_leaks_no_entity_ids(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The report payload names no plug entity id, channel, signature id or peer list (T-11-10)."""
    import json

    report = _stored_ok_report(
        devices=[_plug_device()],
        classes=[_passing_class(peer_entities=["sensor.secret_plug_power"])],
        sessions=[
            {
                "session_id": "s1",
                "device_uuid": "gone",
                "plug_channel": 9,
                "passes": True,
                "energy_error_pct": 6.0,
                "window_start": "2026-11-03T00:00:00+00:00",
                "window_end": "2026-11-18T00:00:00+00:00",
            }
        ],
    )
    await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0)],
        report=report,
    )
    ws = await hass_ws_client(hass)
    result = (await _report(ws))["result"]
    blob = json.dumps(result)
    assert "sensor.secret_plug_power" not in blob
    assert "sig-secret-abc" not in blob
    assert "peer_entities" not in blob
    assert "entity_id" not in blob
    assert "plug_channel" not in blob
    assert "channel" not in blob


# --- D-07: a confirmed device is no merge source; deleting it is the way back --


async def _ws(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json(message)
    return await ws.receive_json()


async def test_a_duplicate_deleted_in_home_assistant_merges_back_as_a_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The way to merge two confirmed devices after D-07: delete the duplicate, then merge it back.

    The deleted device's record stays as unconfirmed, its entities go with its
    subentry, it returns to Review as a candidate with a token, and the panel
    merges it into the other device: a pending merge with its signature, the
    candidate hidden from Review (the refit itself is out of scope here).
    """
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-oven", "Oven", rise_w=2200.0),
            make_switched_candidate("sig-toaster", "Toaster", rise_w=900.0),
        ],
    )
    hub = entry.runtime_data
    devices = hub.devices
    monkeypatch.setattr(type(hub.learning), "async_request_refit", AsyncMock())
    oven = devices.device_for_signature("sig-oven")
    toaster = devices.device_for_signature("sig-toaster")
    assert oven is not None and toaster is not None

    sub = next(
        s
        for s in entry.get_subentries_of_type("device")
        if s.data.get("device_uuid") == toaster
    )
    registry = er.async_get(hass)

    def _toaster_entities() -> list[str]:
        return [
            e.entity_id
            for e in er.async_entries_for_config_entry(registry, entry.entry_id)
            if e.config_subentry_id == sub.subentry_id
        ]

    assert _toaster_entities()
    hass.config_entries.async_remove_subentry(entry, sub.subentry_id)
    await hass.async_block_till_done()
    assert devices.record(toaster)["status"] == "unconfirmed"
    assert _toaster_entities() == []

    ws = await hass_ws_client(hass)
    listed = await _ws(ws, {"id": 1, "type": "powerguesser/review/list"})
    assert listed["success"], listed
    row = next(
        r for r in listed["result"]["candidates"] if r["signature_id"] == "sig-toaster"
    )
    assert row["expect"]

    start = await _ws(
        ws,
        {
            "id": 2,
            "type": "powerguesser/devices/merge/start",
            "uuid": oven,
            "expect_v": devices.record(oven)["active_v"],
            "sources": [{"signature_id": "sig-toaster", "expect": row["expect"]}],
        },
    )
    assert start["success"], start
    marker = devices.pending_merge(oven)
    assert marker is not None
    assert [s["signature_id"] for s in marker["sources"]] == ["sig-toaster"]
    relisted = await _ws(ws, {"id": 3, "type": "powerguesser/review/list"})
    assert "sig-toaster" not in [r["signature_id"] for r in relisted["result"]["candidates"]]


async def test_a_device_source_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A confirmed device cannot be a merge source: invalid_request, nothing written (D-07)."""
    entry = await _setup_confirmed(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-oven", "Oven", rise_w=2200.0),
            make_switched_candidate("sig-toaster", "Toaster", rise_w=900.0),
        ],
    )
    devices = entry.runtime_data.devices
    oven = devices.device_for_signature("sig-oven")
    toaster = devices.device_for_signature("sig-toaster")
    before = _store_snapshot(hass_storage)

    ws = await hass_ws_client(hass)
    answer = await _ws(
        ws,
        {
            "id": 1,
            "type": "powerguesser/devices/merge/start",
            "uuid": oven,
            "expect_v": devices.record(oven)["active_v"],
            "sources": [
                {
                    "signature_id": f"device_{toaster}",
                    "expect": "0" * review_actions.TOKEN_LEN,
                }
            ],
        },
    )

    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_request"
    assert devices.pending_merge(oven) is None
    assert devices.record(toaster)["status"] == "confirmed"
    assert _store_snapshot(hass_storage) == before
