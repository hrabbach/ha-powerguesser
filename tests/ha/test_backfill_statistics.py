"""Recorder-robustness tests for back-fill write/remove/re-run (Phase 15, Plan 15-02).

On the integration's own device energy sensor with the real recorder
(``recorder_mock``), porting the spikes:
- remove restores the live chain exactly, clears the recorded range and keeps the
  statistic metadata (BKF-04, spike 003);
- a re-run (remove then write) replaces the device's own range with no double
  counting, and an interrupted write, remove or re-run can always be finished
  without a double or missing shift at the seam (BKF-04, spike 001-b);
- the write and remove touch only this device's back-filled range across unit
  overrides and renames (BKF-03, spikes 002/004).

The write/remove helpers are the 15-01 tracer setup, reused here.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    async_update_statistics_metadata,
    get_metadata,
    statistic_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import async_wait_recording_done

from custom_components.powerguesser import backfill as backfill_mod
from custom_components.powerguesser.backfill import async_seam_probe
from custom_components.powerguesser.learning import LearningSupervisor

from tests.ha.backfill_helpers import (
    all_windows_negatives,
    live_period,
    live_run,
    meta_for,
    query,
    snapshot,
)
from tests.ha.test_backfill_manager import (
    T_START,
    _buffer_first_ms,
    _buffer_last_ms,
    _ceil_hour,
    _connect,
    _energy_entity,
    _install_waiting_stage,
    _prepare_live_hour,
    _read_preview,
    _send,
    _setup_confirmed_kettle,
    _setup_two_kettles,
)


async def _preview_kettle(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    ws: Any,
) -> tuple[Any, str, str, _dt.datetime, dict[str, Any]]:
    """Confirm the kettle over the synth buffer, produce one live hour, then preview."""
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, eid, first_live_hour = await _prepare_live_hour(hass, entry, freezer)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview = state["result"]["preview"]
    assert preview is not None, state["result"]
    return entry, uuid, eid, first_live_hour, preview


async def _write(
    hass: HomeAssistant, ws: Any, uuid: str, expect: str, *, acknowledge: bool = True
) -> dict[str, Any]:
    """Write a back-fill and return its record; asserts success."""
    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": expect,
            "acknowledge_estimate": acknowledge,
        },
    )
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    return resp["result"]["record"]


async def _remove(ws: Any, uuid: str, expect: str) -> dict[str, Any]:
    """Send a remove and return the raw response."""
    return await _send(
        ws,
        {"type": "powerguesser/backfill/remove", "uuid": uuid, "expect": expect},
    )


def _first_bf(hass: HomeAssistant, uuid: str) -> _dt.datetime:
    rows = _read_preview(hass, uuid)["rows"]
    return dt_util.utc_from_timestamp(rows[0][0] / 1000.0)


async def _rows_before_seam(
    hass: HomeAssistant, eid: str, seam: _dt.datetime
) -> list[dict[str, Any]]:
    start = dt_util.utc_from_timestamp(0)
    rows = await query(hass, eid, start, seam, "hour", {"change", "sum"})
    return [r for r in rows if int(r["start"]) < seam.timestamp()]


# --- Task 1: remove - clear the range, reverse the exact shift, clear the record ---


async def test_remove_restores_live_rows(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Remove clears the range, restores every live row exactly, keeps the metadata."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    first_bf = _first_bf(hass, uuid)
    snap_start = first_bf - _dt.timedelta(days=1)
    snap_end = first_live_hour + _dt.timedelta(hours=6)
    before = await snapshot(hass, eid, snap_start, snap_end)

    record = await _write(hass, ws, uuid, preview["expect"])
    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp

    # No hourly row before the first live hour remains.
    assert await _rows_before_seam(hass, eid, first_live_hour) == []

    # Every live hourly and 5-minute sum equals the pre-write snapshot within 1e-6.
    after = await snapshot(hass, eid, snap_start, snap_end)
    for period in ("hour", "5minute"):
        pre_map = dict(before[period])
        for st, sum_kwh in after[period]:
            if st in pre_map:
                assert abs(sum_kwh - pre_map[st]) < 1e-6, (period, st, sum_kwh)

    # The statistic metadata is kept.
    found = await hass.async_add_executor_job(
        lambda: get_metadata(hass, statistic_ids={eid})
    )
    assert eid in found

    # The Store record is gone.
    assert entry.runtime_data.backfill.record_view(uuid) is None

    # No period the dashboard uses shows a negative change.
    assert await all_windows_negatives(hass, eid, first_bf, first_live_hour) == []


async def test_remove_stale_written_at(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A written_at that differs answers conflict and changes no row."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    await _write(hass, ws, uuid, preview["expect"])

    resp = await _remove(ws, uuid, "2020-01-01T00:00:00+00:00")
    assert resp["success"] is False, resp
    assert resp["error"]["code"] == "conflict", resp

    assert await _rows_before_seam(hass, eid, first_live_hour) != []
    assert entry.runtime_data.backfill.record_view(uuid) is not None


async def test_remove_without_record(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A remove for a device without a record answers conflict and calls no recorder op."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, _eid, _hour, _preview = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )

    calls: list[str] = []
    rec = get_instance(hass)
    monkeypatch.setattr(
        rec, "async_clear_statistics", lambda *a, **k: calls.append("clear")
    )
    monkeypatch.setattr(
        rec, "async_adjust_statistics", lambda *a, **k: calls.append("adjust")
    )

    resp = await _remove(ws, uuid, "2026-11-19T00:00:00+00:00")
    assert resp["success"] is False, resp
    assert resp["error"]["code"] == "conflict", resp
    assert calls == [], calls


async def test_remove_twice(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The second remove answers conflict and changes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    record = await _write(hass, ws, uuid, preview["expect"])
    first = await _remove(ws, uuid, record["written_at"])
    assert first["result"]["ok"] is True, first

    snap_start = (
        dt_util.utc_from_timestamp(preview["range_start_ms"] / 1000.0)
        - _dt.timedelta(days=1)
    )
    after_first = await snapshot(
        hass, eid, snap_start, first_live_hour + _dt.timedelta(hours=6)
    )

    second = await _remove(ws, uuid, record["written_at"])
    assert second["success"] is False, second
    assert second["error"]["code"] == "conflict", second

    after_second = await snapshot(
        hass, eid, snap_start, first_live_hour + _dt.timedelta(hours=6)
    )
    assert after_first == after_second


async def test_clear_end_exclusive(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The live row starting exactly at the first live hour survives every remove."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )

    seam_sec = first_live_hour.timestamp()
    pre = await query(
        hass,
        eid,
        first_live_hour,
        first_live_hour + _dt.timedelta(hours=1),
        "hour",
        {"sum"},
    )
    pre_sum = next(float(r["sum"]) for r in pre if int(r["start"]) == int(seam_sec))

    record = await _write(hass, ws, uuid, preview["expect"])
    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["result"]["ok"] is True, resp

    post = await query(
        hass,
        eid,
        first_live_hour,
        first_live_hour + _dt.timedelta(hours=1),
        "hour",
        {"change", "sum"},
    )
    seam_row = next((r for r in post if int(r["start"]) == int(seam_sec)), None)
    assert seam_row is not None, "the live row at the seam was cleared"
    assert abs(float(seam_row["sum"]) - pre_sum) < 1e-6


# --- Task 2: re-run and interrupted writes -----------------------------------


async def _seam_sum(hass: HomeAssistant, eid: str, seam: _dt.datetime) -> float:
    rows = await query(
        hass, eid, seam, seam + _dt.timedelta(hours=1), "hour", {"sum"}
    )
    return next(float(r["sum"]) for r in rows if int(r["start"]) == int(seam.timestamp()))


async def _assert_backfilled(
    hass: HomeAssistant,
    eid: str,
    first_bf: float,
    seam: _dt.datetime,
    rows: list[list[float]],
) -> None:
    start = dt_util.utc_from_timestamp(first_bf / 1000.0 - 3600.0)
    end = dt_util.utc_from_timestamp(seam.timestamp() + 3600.0)
    hour_rows = await query(hass, eid, start, end, "hour", {"change", "sum"})
    by_start = {int(r["start"]): r for r in hour_rows}
    for start_ms, kwh, running in rows:
        sec = int(start_ms / 1000)
        assert sec in by_start, (sec, start_ms)
        assert abs(float(by_start[sec]["change"]) - float(kwh)) < 1e-6, (sec, kwh)
        assert abs(float(by_start[sec]["sum"]) - float(running)) < 1e-6, (sec, running)


async def test_rerun_uses_stored_first_live_hour(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A re-run preview caps at the record's stored first live hour, not the old first row (Pitfall 1)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    record = await _write(hass, ws, uuid, preview1["expect"])

    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview2 = state["result"]["preview"]
    assert preview2 is not None, state["result"]
    assert preview2["range_end_ms"] == int(first_live_hour.timestamp() * 1000)
    assert preview2["range_end_ms"] == record["range_end_ms"]
    assert preview2["replaces_existing"] is True
    rows2 = _read_preview(hass, uuid)["rows"]
    assert rows2[0][0] < preview2["range_end_ms"]


async def test_rerun_equals_single_write(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A re-run without a remove equals a single write (no double counting)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    live_sum = await _seam_sum(hass, eid, first_live_hour)
    await _write(hass, ws, uuid, preview1["expect"])

    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview2 = state["result"]["preview"]
    rows2 = _read_preview(hass, uuid)["rows"]
    record2 = await _write(hass, ws, uuid, preview2["expect"])

    await _assert_backfilled(hass, eid, rows2[0][0], first_live_hour, rows2)
    assert record2["total_kwh"] == preview2["total_kwh"]
    # The seam rose by exactly T from the pre-write value (not 2T).
    assert abs(
        await _seam_sum(hass, eid, first_live_hour)
        - (live_sum + float(record2["total_kwh"]))
    ) < 1e-6


async def test_remove_then_rerun_identical(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """write, remove, preview, write: rows and sums equal the first write."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    rows1 = _read_preview(hass, uuid)["rows"]
    live_sum = await _seam_sum(hass, eid, first_live_hour)
    record1 = await _write(hass, ws, uuid, preview1["expect"])
    assert (await _remove(ws, uuid, record1["written_at"]))["result"]["ok"] is True

    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview2 = state["result"]["preview"]
    rows2 = _read_preview(hass, uuid)["rows"]
    record2 = await _write(hass, ws, uuid, preview2["expect"])

    assert [list(map(float, r)) for r in rows2] == [list(map(float, r)) for r in rows1]
    await _assert_backfilled(hass, eid, rows2[0][0], first_live_hour, rows2)
    assert abs(
        await _seam_sum(hass, eid, first_live_hour)
        - (live_sum + float(record2["total_kwh"]))
    ) < 1e-6


async def test_rerun_refuses_when_live_row_gone(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """With the live row at the stored cap cleared, the preview answers conflict."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, _eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    await _write(hass, ws, uuid, preview1["expect"])

    get_instance(hass).async_clear_statistics(
        [_energy_entity(hass, entry, uuid)],
        start_time=first_live_hour,
        end_time=first_live_hour + _dt.timedelta(hours=1),
    )
    await async_wait_recording_done(hass)

    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["success"] is False, resp
    assert resp["error"]["code"] == "conflict", resp


async def test_writing_record_recovery_shift_landed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A 'writing' record whose shift landed is removed with adjust(-T), even after more live hours."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    live_sum = await _seam_sum(hass, eid, first_live_hour)
    record = await _write(hass, ws, uuid, preview1["expect"])

    backfill = entry.runtime_data.backfill
    backfill._records[uuid]["status"] = "writing"
    await backfill._store.async_save(backfill._store_data())
    await backfill.async_load()
    assert backfill._records[uuid]["status"] == "writing"

    # Two more live hours compile between the write and the remove.
    await live_run(hass, freezer, eid, first_live_hour + _dt.timedelta(hours=1), 24, 200.0, 0.1)
    await hass.async_block_till_done()

    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    assert abs(await _seam_sum(hass, eid, first_live_hour) - live_sum) < 1e-6


async def test_writing_record_recovery_shift_missing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A 'writing' record whose shift never landed is removed without an adjust."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    rows = _read_preview(hass, uuid)["rows"]
    live_sum = await _seam_sum(hass, eid, first_live_hour)
    probe = await async_seam_probe(hass, eid, first_live_hour)
    assert probe is not None

    backfill = entry.runtime_data.backfill
    dev = entry.runtime_data.devices.record(uuid)
    first_live_ms = int(first_live_hour.timestamp() * 1000)
    rec = {
        "device_uuid": uuid,
        "status": "writing",
        "range_start_ms": int(rows[0][0]),
        "range_end_ms": first_live_ms,
        "first_live_hour_ms": first_live_ms,
        "shift_kwh": float(preview1["total_kwh"]),
        "unit": "kWh",
        "row_count": len(rows),
        "active_v": dev.get("active_v"),
        "artefact_fp": "deadbeef",
        "competitors": {},
        "coverage_min": 0.9,
        "written_at": "2026-12-20T10:30:00.000000+00:00",
        "written_at_ms": 0,
        "seam_probe": probe,
    }
    backfill._records[uuid] = rec
    await backfill._store.async_save(backfill._store_data())
    await backfill.async_load()

    # Import the zero-based rows WITHOUT the adjust (a crash between import and adjust).
    async_import_statistics(
        hass,
        meta_for(hass, eid),
        [
            {
                "start": dt_util.utc_from_timestamp(r[0] / 1000.0),
                "sum": float(r[2]),
                "state": None,
            }
            for r in rows
        ],
    )
    await async_wait_recording_done(hass)

    resp = await _remove(ws, uuid, rec["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    assert await _rows_before_seam(hass, eid, first_live_hour) == []
    assert abs(await _seam_sum(hass, eid, first_live_hour) - live_sum) < 1e-6


async def test_writing_record_recovery_ambiguous(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A probe delta that is neither 0 nor T refuses verify_failed and changes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    record = await _write(hass, ws, uuid, preview1["expect"])

    # A foreign adjust of the probe row makes the delta neither 0 nor T.
    get_instance(hass).async_adjust_statistics(eid, first_live_hour, 5.0, "kWh")
    await async_wait_recording_done(hass)

    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "verify_failed", resp
    assert entry.runtime_data.backfill.record_view(uuid) is not None
    assert await _rows_before_seam(hass, eid, first_live_hour) != []


async def test_remove_interrupted_no_double_unshift(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A remove that crashed before its Store save does not unshift a second time."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    live_sum = await _seam_sum(hass, eid, first_live_hour)
    record = await _write(hass, ws, uuid, preview1["expect"])

    # Drive the remove's recorder calls directly; the Store record stays "written".
    await backfill_mod.async_clear_and_unshift(
        hass,
        eid,
        int(record["range_start_ms"]),
        first_live_hour,
        float(record["total_kwh"]),
        unshift=True,
    )
    assert await _rows_before_seam(hass, eid, first_live_hour) == []

    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    assert abs(await _seam_sum(hass, eid, first_live_hour) - live_sum) < 1e-6
    assert entry.runtime_data.backfill.record_view(uuid) is None


async def test_rerun_interrupted_remove_half_no_double_unshift(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A re-run after an interrupted remove applies no second adjust and equals a single write."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    rows1 = _read_preview(hass, uuid)["rows"]
    live_sum = await _seam_sum(hass, eid, first_live_hour)
    record1 = await _write(hass, ws, uuid, preview1["expect"])

    await backfill_mod.async_clear_and_unshift(
        hass,
        eid,
        int(record1["range_start_ms"]),
        first_live_hour,
        float(record1["total_kwh"]),
        unshift=True,
    )

    # Re-run instead of a remove.
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview2 = state["result"]["preview"]
    rows2 = _read_preview(hass, uuid)["rows"]
    record2 = await _write(hass, ws, uuid, preview2["expect"])

    assert [list(map(float, r)) for r in rows2] == [list(map(float, r)) for r in rows1]
    await _assert_backfilled(hass, eid, rows2[0][0], first_live_hour, rows2)
    assert abs(
        await _seam_sum(hass, eid, first_live_hour)
        - (live_sum + float(record2["total_kwh"]))
    ) < 1e-6


# --- Task 3: recorder robustness ---------------------------------------------


async def _period_change(
    hass: HomeAssistant, eid: str, start: _dt.datetime, end: _dt.datetime
) -> float:
    res = await get_instance(hass).async_add_executor_job(
        statistic_during_period, hass, start, end, eid, {"change"}, None
    )
    return float((res or {}).get("change") or 0.0)


async def _set_unit(hass: HomeAssistant, eid: str, unit: str, unit_class: str | None) -> None:
    async_update_statistics_metadata(
        hass, eid, new_unit_of_measurement=unit, new_unit_class=unit_class
    )
    await async_wait_recording_done(hass)


def _entity_obj(hass: HomeAssistant, eid: str) -> Any:
    return hass.data["entity_components"]["sensor"].get_entity(eid)


async def _restore_value(hass: HomeAssistant, eid: str) -> Any:
    data = await _entity_obj(hass, eid).async_get_last_sensor_data()
    return None if data is None else (data.native_value, data.native_unit_of_measurement)


async def test_join_all_windows_no_negative(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """After a write, no period the dashboard uses shows a negative change (spike 001-b)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    first_bf = _first_bf(hass, uuid)
    await _write(hass, ws, uuid, preview1["expect"])
    assert await all_windows_negatives(hass, eid, first_bf, first_live_hour) == []


async def test_seam_exact(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The seam is exact in every period: no jump and no T term (D-02 amended, D-21)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    rows = _read_preview(hass, uuid)["rows"]
    first_bf = dt_util.utc_from_timestamp(rows[0][0] / 1000.0)

    pre_seam = await query(
        hass, eid, first_live_hour, first_live_hour + _dt.timedelta(hours=1), "hour", {"change"}
    )
    pre_seam_change = float(pre_seam[0]["change"])
    live_change = await _period_change(
        hass, eid, first_live_hour, first_live_hour + _dt.timedelta(hours=2)
    )

    record = await _write(hass, ws, uuid, preview1["expect"])
    start = dt_util.utc_from_timestamp(rows[0][0] / 1000.0 - 3600.0)
    end = dt_util.utc_from_timestamp(first_live_hour.timestamp() + 3600.0)
    hour_rows = await query(hass, eid, start, end, "hour", {"change", "sum"})
    by_start = {int(r["start"]): r for r in hour_rows}

    # The first back-filled row's change equals its own previewed kWh.
    assert abs(float(by_start[int(rows[0][0] / 1000)]["change"]) - float(rows[0][1])) < 1e-6
    # The seam hour's change equals the live hour's own energy (no T).
    assert abs(float(by_start[int(first_live_hour.timestamp())]["change"]) - pre_seam_change) < 1e-6
    # The summed changes from range start through the live rows equal preview total + live energy.
    total = await _period_change(
        hass, eid, first_bf - _dt.timedelta(hours=1), first_live_hour + _dt.timedelta(hours=2)
    )
    assert abs(total - (float(record["total_kwh"]) + live_change)) < 1e-6

    # The day, week and month periods containing the seam equal their inner hourly changes.
    for period in ("day", "week", "month"):
        period_rows = await query(
            hass,
            eid,
            first_bf - _dt.timedelta(days=40),
            first_live_hour + _dt.timedelta(days=1),
            period=period,
            types={"change"},
        )
        containing = [r for r in period_rows if float(r["start"]) <= first_live_hour.timestamp()]
        assert containing, period
        p_start = max(float(r["start"]) for r in containing)
        p_row = next(r for r in period_rows if float(r["start"]) == p_start)
        inner = await query(
            hass,
            eid,
            dt_util.utc_from_timestamp(p_start),
            first_live_hour + _dt.timedelta(hours=1),
            "hour",
            {"change"},
        )
        inner_sum = sum(float(r["change"]) for r in inner if r.get("change") is not None)
        assert abs(float(p_row["change"]) - inner_sum) < 1e-6, period


async def test_cap_no_row_at_or_after_first_live_hour(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Live hours are never overwritten: every row at or after the cap is a live row."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    pre = await query(
        hass,
        eid,
        first_live_hour,
        first_live_hour + _dt.timedelta(hours=6),
        "hour",
        {"change", "state", "sum"},
    )
    pre_by_start = {int(r["start"]): r for r in pre}
    await _write(hass, ws, uuid, preview1["expect"])
    post = await query(
        hass,
        eid,
        first_live_hour,
        first_live_hour + _dt.timedelta(hours=6),
        "hour",
        {"change", "state", "sum"},
    )
    for row in post:
        assert int(row["start"]) in pre_by_start, row
        before = pre_by_start[int(row["start"])]
        assert row.get("change") == before.get("change"), row
        assert row.get("state") == before.get("state"), row


async def test_live_state_unchanged(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The live sensor, its energy counter and its restore data are byte-identical (BKF-03)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, _hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    devices = entry.runtime_data.devices
    snap = (
        hass.states.get(eid).state,
        dict(hass.states.get(eid).attributes),
        devices.energy_wh(uuid),
        await _restore_value(hass, eid),
    )
    record = await _write(hass, ws, uuid, preview1["expect"])
    assert (
        hass.states.get(eid).state,
        dict(hass.states.get(eid).attributes),
        devices.energy_wh(uuid),
        await _restore_value(hass, eid),
    ) == snap
    await _remove(ws, uuid, record["written_at"])
    assert (
        hass.states.get(eid).state,
        dict(hass.states.get(eid).attributes),
        devices.energy_wh(uuid),
        await _restore_value(hass, eid),
    ) == snap


async def test_other_entity_untouched(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A second device's statistic and a plain energy sensor are untouched (D-06)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry = await _setup_two_kettles(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    other_uuid = devices.device_for_signature("sig-kettle-2150")
    assert uuid is not None and other_uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    other_eid = _energy_entity(hass, entry, other_uuid)
    plain = "sensor.plain_energy"

    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    value = 100.0
    other = 500.0
    for k in range(12):
        await live_period(
            hass,
            freezer,
            eid,
            first_live_hour + _dt.timedelta(minutes=5 * k),
            value,
            others={plain: other, other_eid: 50.0 + k * 0.2},
        )
        value += 0.1
        other += 0.2
    await hass.async_block_till_done()

    span_start = first_live_hour - _dt.timedelta(hours=2)
    span_end = first_live_hour + _dt.timedelta(hours=6)
    before_other = await snapshot(hass, other_eid, span_start, span_end)
    before_plain = await snapshot(hass, plain, span_start, span_end)

    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    record = await _write(hass, ws, uuid, state["result"]["preview"]["expect"])

    assert await snapshot(hass, other_eid, span_start, span_end) == before_other
    assert await snapshot(hass, plain, span_start, span_end) == before_plain

    await _remove(ws, uuid, record["written_at"])
    assert await snapshot(hass, other_eid, span_start, span_end) == before_other
    assert await snapshot(hass, plain, span_start, span_end) == before_plain


async def test_unit_override_wh(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A Wh-overridden statistic imports converted sums; the kWh read-back shows the preview (Pitfall 8)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    rows = _read_preview(hass, uuid)["rows"]
    await _set_unit(hass, eid, "Wh", "energy")

    record = await _write(hass, ws, uuid, preview1["expect"])
    assert record["status"] == "written", record
    # The kWh read-back shows the previewed kWh per hour (no 1000x seam).
    await _assert_backfilled(hass, eid, rows[0][0], first_live_hour, rows)
    assert await all_windows_negatives(
        hass, eid, dt_util.utc_from_timestamp(rows[0][0] / 1000.0), first_live_hour
    ) == []
    # The remove restores the live rows.
    assert (await _remove(ws, uuid, record["written_at"]))["result"]["ok"] is True


async def test_unit_unsupported(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A stored unit EnergyConverter rejects refuses unit_unsupported (no Store, no row, no adjust)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    await _set_unit(hass, eid, "bananas", None)

    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": preview1["expect"],
            "acknowledge_estimate": True,
        },
    )
    assert resp["success"], resp
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "unit_unsupported", resp
    assert entry.runtime_data.backfill.record_view(uuid) is None
    assert await _rows_before_seam(hass, eid, first_live_hour) == []


async def test_rerun_unit_unsupported_keeps_old_record(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A re-run refused for its unit keeps the old record and changes nothing (T-15-26)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    await _write(hass, ws, uuid, preview1["expect"])
    rows_before = await _rows_before_seam(hass, eid, first_live_hour)
    live_sum = await _seam_sum(hass, eid, first_live_hour)

    await _set_unit(hass, eid, "bananas", None)

    # A new preview (the unit does not invalidate the key), then a re-run write.
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview2 = state["result"]["preview"]
    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": preview2["expect"],
            "acknowledge_estimate": True,
        },
    )
    assert resp["success"], resp
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "unit_unsupported", resp

    record_after = entry.runtime_data.backfill.record_view(uuid)
    assert record_after is not None and record_after["status"] == "written"
    assert await _rows_before_seam(hass, eid, first_live_hour) == rows_before
    assert abs(await _seam_sum(hass, eid, first_live_hour) - live_sum) < 1e-6


async def test_rename_between_write_and_remove(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The remove resolves the renamed entity through the unique id and succeeds (spike 004)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    record = await _write(hass, ws, uuid, preview1["expect"])

    reg = er.async_get(hass)
    new_eid = "sensor.renamed_device_energy"
    reg.async_update_entity(eid, new_entity_id=new_eid)
    await hass.async_block_till_done()
    await async_wait_recording_done(hass)

    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    assert entry.runtime_data.backfill.record_view(uuid) is None
    assert await _rows_before_seam(hass, new_eid, first_live_hour) == []


async def test_entity_missing_keeps_record(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """With the entity removed from the registry, the remove answers entity_missing (record kept)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, _hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    record = await _write(hass, ws, uuid, preview1["expect"])

    er.async_get(hass).async_remove(eid)
    await hass.async_block_till_done()

    resp = await _remove(ws, uuid, record["written_at"])
    assert resp["success"], resp
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "entity_missing", resp
    assert entry.runtime_data.backfill.record_view(uuid) is not None


async def test_later_live_compile_after_write(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A later live compile after a write succeeds with no lost period (spike 002)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    entry, uuid, eid, first_live_hour, preview1 = await _preview_kettle(
        hass, energy_manager, std_prefs, hass_storage, freezer, ws
    )
    first_bf = _first_bf(hass, uuid)
    await _write(hass, ws, uuid, preview1["expect"])

    # Continue the live chain for one more hour (values continue the counter).
    await live_run(hass, freezer, eid, first_live_hour + _dt.timedelta(hours=1), 12, 101.2, 0.1)
    await hass.async_block_till_done()

    next_hour = first_live_hour + _dt.timedelta(hours=1)
    rows = await query(
        hass, eid, next_hour, next_hour + _dt.timedelta(hours=1), "hour", {"change", "sum"}
    )
    row = next((r for r in rows if int(r["start"]) == int(next_hour.timestamp())), None)
    assert row is not None, "the later live hour did not compile"
    assert abs(float(row["change"]) - 1.2) < 1e-6, row
    # No negative change anywhere across the join.
    start = dt_util.utc_from_timestamp(first_bf.timestamp() - 3600.0)
    all_rows = await query(
        hass, eid, start, next_hour + _dt.timedelta(hours=1), "hour", {"change"}
    )
    assert not [
        r for r in all_rows if r.get("change") is not None and float(r["change"]) < -1e-9
    ]


# --- Plan 15-03 Task 2: every eligibility refusal (BKF-02) -------------------


async def _refuse_code(backfill: Any, uuid: str) -> str:
    """Return the typed refusal code a preview raises for ``uuid``."""
    with pytest.raises(ServiceValidationError) as exc:
        await backfill.async_start_preview(uuid)
    key = exc.value.translation_key or ""
    assert key.startswith("backfill_"), key
    return key[len("backfill_") :]


async def test_refuse_not_confirmed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """An unknown uuid and a retired device both refuse not_confirmed."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    backfill = entry.runtime_data.backfill
    assert await _refuse_code(backfill, "unknown-uuid") == "not_confirmed"

    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    entry.runtime_data.devices.record(uuid)["status"] = "retired"
    assert await _refuse_code(backfill, uuid) == "not_confirmed"


async def test_refuse_model_unavailable(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """An active artefact learned on another grid is not in the live compile set."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    rec = entry.runtime_data.devices.record(uuid)
    rec["versions"][-1]["artefact"]["extraction"]["grid_s"] = 60
    assert await _refuse_code(entry.runtime_data.backfill, uuid) == "model_unavailable"


async def test_refuse_entity_missing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A device whose energy entity was removed refuses entity_missing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    er.async_get(hass).async_remove(eid)
    assert await _refuse_code(entry.runtime_data.backfill, uuid) == "entity_missing"


async def test_refuse_not_recorded(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A recorder-excluded entity refuses not_recorded (spike 004)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    monkeypatch.setattr(backfill_mod, "is_entity_recorded", lambda *a, **k: False)
    assert await _refuse_code(entry.runtime_data.backfill, uuid) == "not_recorded"


async def test_refuse_no_live_history(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A device with no statistics row yet refuses no_live_history."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    assert await _refuse_code(entry.runtime_data.backfill, uuid) == "no_live_history"


async def test_refuse_already_covered(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A live hourly row at the window start refuses already_covered."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_bf = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_first_ms(hass) or 0) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_bf, 12, 100.0, 0.1)
    await hass.async_block_till_done()
    assert await _refuse_code(entry.runtime_data.backfill, uuid) == "already_covered"


async def test_refuse_no_live_history_first_hour_not_compiled(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """5-minute rows inside an uncompiled hour refuse; once it compiles the preview starts."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    hour_start = T_START.replace(minute=0, second=0, microsecond=0)
    # One 5-minute row inside the hour, NOT at its boundary: no hourly row yet.
    await live_period(hass, freezer, eid, hour_start + _dt.timedelta(minutes=5), 1.0)
    await hass.async_block_till_done()
    backfill = entry.runtime_data.backfill
    assert await _refuse_code(backfill, uuid) == "no_live_history"

    # A full hour of 5-minute rows compiles the hourly row: the preview now starts.
    await live_run(hass, freezer, eid, hour_start, 12, 2.0, 0.0)
    await hass.async_block_till_done()
    _install_waiting_stage(monkeypatch)
    job = await backfill.async_start_preview(uuid)
    assert job["state"] == "running", job
    assert await backfill.async_cancel(uuid) is True


async def test_refuse_already_covered_old_chain_gap(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """An older live chain before a recorder gap across the window start refuses already_covered."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    old_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_first_ms(hass) or 0) / 1000.0, tz=dt_util.UTC
    ) - _dt.timedelta(days=2)
    await live_run(hass, freezer, eid, old_hour, 12, 10.0, 0.1)
    await hass.async_block_till_done()

    backfill = entry.runtime_data.backfill
    assert await _refuse_code(backfill, uuid) == "already_covered"
    # Nothing was imported and no record exists.
    assert backfill.record_view(uuid) is None
    start = dt_util.utc_from_timestamp(old_hour.timestamp() + 3600.0)
    rows = await query(
        hass, eid, start, dt_util.utc_from_timestamp(_buffer_last_ms(hass) / 1000.0), "hour", {"change"}
    )
    assert [r for r in rows if r.get("change") is not None] == []


async def test_nothing_to_write(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A preview with no kept hour writes nothing_to_write with no Store record."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    real = backfill_mod.async_import_and_shift
    imported: list[int] = []

    async def _fake_stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        import json as _json
        from pathlib import Path as _Path

        job = _json.loads(_Path(job_path).read_text(encoding="utf-8"))
        stage_dir = _Path(job["stage_dir"])
        preview = {
            "target": job["target"],
            "start_ms": job["start_ms"],
            "end_ms": job["end_ms"],
            "grid_s": job["grid_s"],
            "threshold_w": job["threshold_w"],
            "coverage_min": 0.9,
            "rows": [],
            "shift_kwh": 0.0,
            "row_count": 0,
            "skipped_hours": 0,
            "days": [],
        }
        (stage_dir / "preview.json").write_text(_json.dumps(preview), encoding="utf-8")
        return {
            "stage_dir": str(stage_dir),
            "preview": str(stage_dir / "preview.json"),
            "row_count": 0,
        }

    def _no_import(*args: Any, **kwargs: Any) -> None:
        imported.append(1)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake_stage)
    monkeypatch.setattr(backfill_mod, "async_import_and_shift", _no_import)

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    token = state["result"]["preview"]["expect"]

    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": token,
            "acknowledge_estimate": True,
        },
    )
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "nothing_to_write", resp
    assert backfill.record_view(uuid) is None
    assert imported == []


