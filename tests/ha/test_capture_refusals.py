"""HA tests for capture_window refusals and DST time handling (CAP-01).

Plan 08-03 Task 1: each SC1 refusal through the admin ``capture_window`` service
raises ``ServiceValidationError`` with translation_key ``capture_<code>`` and
leaves the captures Store untouched; a naive local time is interpreted in the HA
time zone and the result echoes local and UTC times.
"""

import copy
import json
from datetime import datetime
from pathlib import Path
import re
import sqlite3
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from custom_components.powerguesser.const import CAPTURES_STORE_KEY
from custom_components.powerguesser import buffer_writer as bw
from custom_components.powerguesser.engine.capture.window import REFUSAL_CODES
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from tests.conftest import (
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
)
from tests.fixtures.learning.synth import (
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_SOLAR,
    SynthSpec,
)

GRID_S = 30
REPO_ROOT = Path(__file__).resolve().parents[2]


def _pin_grid(entry: Any, effective_s: float = float(GRID_S)) -> None:
    """Publish a profile snapshot so the capture snap uses the given grid/events."""
    enabled, disabled = gate(effective_s, False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=effective_s,
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


async def _setup(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> tuple[Any, Any]:
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    data = await async_fill_synth_buffer(hass, entry, SynthSpec(days=3))
    return entry, data


def _iso_utc(ms: int) -> str:
    return dt_util.utc_from_timestamp(ms / 1000.0).isoformat()


def _stored_captures(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    return hass_storage.get(CAPTURES_STORE_KEY, {}).get("data", {}).get("captures", [])


async def _capture(hass: HomeAssistant, start: Any, end: Any) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN_CALL(),
        "capture_window",
        {"start": start, "end": end, "label": "k", "target_type": "new_device", "target": "K"},
        blocking=True,
        return_response=True,
    )


def DOMAIN_CALL() -> str:
    from custom_components.powerguesser.const import DOMAIN

    return DOMAIN


async def _insert_grid_anomaly(
    hass: HomeAssistant, entry: Any, ts_ms: int, silence_s: int = 90
) -> None:
    """Write a grid outage: the NULL marker plus no real reading for ``silence_s``.

    Rows are written per state change, so deleting rows is *not* a gap (a quiet
    stretch is ordinary zero-order-hold data); only a NULL marker refuses, and
    only when its sensor had no real reading for more than 60 s around it (C1).
    ``silence_s=0`` writes a lone stale marker and deletes nothing.
    """

    def _do() -> None:
        db = entry.runtime_data.writer.db
        rows = db.channel_rows()
        grid_ch = next(ch for ch, eid, _role, _kind in rows if eid == ENTITY_GRID)
        conn = sqlite3.connect(db.path)
        try:
            conn.execute(
                "DELETE FROM samples WHERE ch = ? AND ts > ? AND ts <= ?",
                (grid_ch, ts_ms, ts_ms + silence_s * 1000),
            )
            conn.execute(
                "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, NULL)",
                (ts_ms, grid_ch),
            )
            conn.commit()
        finally:
            conn.close()

    await hass.async_add_executor_job(_do)
    await hass.async_block_till_done()


def _refusal_cases(on_ms: int, now_ms: int, buf_first: int) -> list[tuple[str, Any, Any]]:
    """The plain refusal windows, shared by the happy-path test and the D-15 regression.

    ``now_ms`` is the only time-dependent input here and exactly one case uses it:
    ``future_end`` deliberately reaches past it. Every other window is built from
    the last synthetic run's ``on_ms`` and the buffer's first row, so the list
    cannot change meaning with the hour it runs at (D-15).
    """
    too_long_start = on_ms - 6 * 3_600_000 - 1000
    assert too_long_start >= buf_first, "the too-long window must stay inside the buffer"
    return [
        ("invalid_window", _iso_utc(on_ms), _iso_utc(on_ms)),
        ("future_end", _iso_utc(on_ms), _iso_utc(now_ms + 60_000)),
        ("window_too_long", _iso_utc(too_long_start), _iso_utc(on_ms)),
        ("too_short_for_rate", _iso_utc(on_ms), _iso_utc(on_ms + GRID_S * 1000)),
        ("outside_buffer", _iso_utc(buf_first - 3_600_000), _iso_utc(buf_first - 3_000_000)),
    ]


async def _run_refusal_list(
    hass: HomeAssistant,
    entry: Any,
    data: Any,
    hass_storage: dict[str, Any],
    now_ms: int,
) -> None:
    """Run every refusal and assert each raises capture_<code> and writes nothing."""
    on_ms, off_ms = data.kettle_runs[-1]
    grid_rows = data.rows[ENTITY_GRID]
    buf_first = grid_rows[0][0]

    for code, start, end in _refusal_cases(on_ms, now_ms, buf_first):
        before = json.dumps(_stored_captures(hass_storage), sort_keys=True)
        with pytest.raises(ServiceValidationError) as err:
            await _capture(hass, start, end)
        assert err.value.translation_key == f"capture_{code}"
        assert json.dumps(_stored_captures(hass_storage), sort_keys=True) == before

    # interval_too_coarse: republish a 60 s grid so STEP is disabled.
    _pin_grid(entry, effective_s=60.0)
    await hass.async_block_till_done()
    before = json.dumps(_stored_captures(hass_storage), sort_keys=True)
    with pytest.raises(ServiceValidationError) as coarse:
        await _capture(hass, _iso_utc(on_ms), _iso_utc(off_ms))
    assert coarse.value.translation_key == "capture_interval_too_coarse"
    assert json.dumps(_stored_captures(hass_storage), sort_keys=True) == before
    _pin_grid(entry)

    # across_gap: a NULL gross row inside the window, placed so the whole window
    # ends at or before the last run's start: it never reaches the future, whatever
    # the hour the suite runs at (D-15).
    slot = on_ms - 1_800_000
    assert slot - 300_000 >= buf_first, "the gap window must stay inside the buffer"
    assert slot + 300_000 <= on_ms, "the gap window must end at or before the last run"
    await _insert_grid_anomaly(hass, entry, slot)
    before = json.dumps(_stored_captures(hass_storage), sort_keys=True)
    with pytest.raises(ServiceValidationError) as gap:
        await _capture(hass, _iso_utc(slot - 300_000), _iso_utc(slot + 300_000))
    assert gap.value.translation_key == "capture_across_gap"
    assert json.dumps(_stored_captures(hass_storage), sort_keys=True) == before
    # The placeholders name the sensor and bound the gap: it starts at the NULL
    # row and ends at that sensor's next real reading, which lies inside the buffer.
    placeholders = gap.value.translation_placeholders
    assert placeholders["entity_id"] == ENTITY_GRID
    gap_start_ms = int(datetime.fromisoformat(placeholders["gap_start"]).timestamp() * 1000)
    gap_end_ms = int(datetime.fromisoformat(placeholders["gap_end"]).timestamp() * 1000)
    assert gap_start_ms == slot
    assert slot < gap_end_ms <= on_ms
    strings = json.loads(
        (REPO_ROOT / "custom_components/powerguesser/strings.json").read_text(encoding="utf-8")
    )
    message = strings["exceptions"]["capture_across_gap"]["message"]
    assert set(re.findall(r"\{(\w+)\}", message)) == set(placeholders)


async def test_refused_window_creates_no_record(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Every refusal raises capture_<code> and leaves the Store untouched."""
    entry, data = await _setup(hass, energy_manager, std_prefs)
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    await _run_refusal_list(hass, entry, data, hass_storage, now_ms)


async def test_refused_window_creates_no_record_after_local_midnight(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """D-15: the whole refusal list holds at 00:05 local, when the buffer ends at midnight.

    The synthetic buffer ends at the HA time zone's local midnight, so just after
    midnight the last kettle run is up to a day behind ``now``. This freezes that
    hour and runs the same list as ``test_refused_window_creates_no_record``: before
    the window was made independent of ``now`` the ``window_too_long`` case ended in
    the future and was refused as ``capture_future_end`` — the 2026-12-14T23:00Z
    shard failure that blocked an unrelated merge request.
    """
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(datetime(2026, 6, 15, 0, 5, tzinfo=ZoneInfo("Europe/Berlin")))
    entry, data = await _setup(hass, energy_manager, std_prefs)
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    await _run_refusal_list(hass, entry, data, hass_storage, now_ms)


async def test_every_refusal_code_has_a_message() -> None:
    """strings.json holds capture_<code> for every code and equals translations/en.json."""
    strings = (REPO_ROOT / "custom_components/powerguesser/strings.json").read_bytes()
    translations = (
        REPO_ROOT / "custom_components/powerguesser/translations/en.json"
    ).read_bytes()
    assert strings == translations

    data = json.loads(strings)
    exceptions = data.get("exceptions", {})
    for code in REFUSAL_CODES:
        key = f"capture_{code}"
        assert key in exceptions, f"missing exception {key}"
        assert exceptions[key].get("message")


async def test_naive_window_uses_ha_time_zone(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A naive local window snaps the run; the echo shows local and UTC an hour apart."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    entry, data = await _setup(hass, energy_manager, std_prefs)
    on_ms, off_ms = data.kettle_runs[-1]
    tz = ZoneInfo("Europe/Berlin")

    def _local_naive(ms: int) -> str:
        return (
            dt_util.utc_from_timestamp(ms / 1000.0)
            .astimezone(tz)
            .replace(tzinfo=None)
            .isoformat()
        )

    res = await _capture(hass, _local_naive(on_ms - 45_000), _local_naive(off_ms + 50_000))
    result = res["result"]
    assert result["verdict"] == "clean"
    assert abs(result["rise_ms"] - on_ms) <= 33_000
    assert abs(result["fall_ms"] - off_ms) <= 33_000
    # The echo carries the interpreted local and UTC window (winter: +01:00 apart).
    assert res["window"]["tz"] == "Europe/Berlin"
    assert res["window"]["start_local"].endswith("+01:00")
    assert res["window"]["start_utc"].endswith("+00:00")


async def test_capture_with_a_lone_marker_in_the_run_snaps_clean(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """C1 + H1 (GitHub #5): one lone stale marker inside a run neither refuses the
    capture nor breaks the snap.

    The marker sits between two real grid readings about 30 s apart and its span
    covers a grid point, so the shared residual loader leaves that point NaN. The
    window rule accepts it (no real reading missing for > 60 s) and the capture
    snap holds the marker (H1): the run snaps clean, with the rise, fall and
    energy of the same run captured before the marker was written.
    """
    entry, data = await _setup(hass, energy_manager, std_prefs)
    on_ms, off_ms = data.kettle_runs[-1]
    step_ms = GRID_S * 1000
    real = [ts for ts, w in data.rows[ENTITY_GRID] if w is not None]
    null_ms = None
    for prev, nxt in zip(real, real[1:]):
        grid_point = (prev // step_ms + 1) * step_ms
        if on_ms < prev and nxt < off_ms and prev < grid_point - 1000 and grid_point < nxt:
            null_ms = grid_point - 1000
            break
    assert null_ms is not None, "no reading pair inside the run straddles a grid point"
    start, end = _iso_utc(on_ms - 45_000), _iso_utc(off_ms + 50_000)
    unmarked = (
        await hass.services.async_call(
            DOMAIN_CALL(),
            "capture_window",
            {"start": start, "end": end, "label": "k", "target_type": "new_device", "target": "K0"},
            blocking=True,
            return_response=True,
        )
    )["result"]
    assert unmarked["verdict"] == "clean", unmarked
    await _insert_grid_anomaly(hass, entry, null_ms, silence_s=0)

    result = (await _capture(hass, start, end))["result"]
    assert result["verdict"] == "clean", result
    assert abs(result["rise_ms"] - on_ms) <= 33_000
    assert abs(result["fall_ms"] - off_ms) <= 33_000
    for key in ("rise_ms", "fall_ms", "energy_wh", "step_w", "plateau_w"):
        assert result[key] == unmarked[key], (key, result, unmarked)


# ---------------------------------------------------------------------------
# Folded todo: a capture window against an overflow loss, marked by the next
# successful flush (CONTEXT Folded Todos, 2026-11-28; A-05/A-06).
# ---------------------------------------------------------------------------


async def _channel_ids(hass: HomeAssistant, entry: Any) -> dict[str, int]:
    """Entity id -> channel id of the live writer's DB (channel_rows is off-loop)."""
    def _read() -> dict[str, int]:
        return {
            eid: ch for ch, eid, _role, _kind in entry.runtime_data.writer.db.channel_rows()
        }

    return await hass.async_add_executor_job(_read)


async def _overflow_loss(
    hass: HomeAssistant,
    entry: Any,
    data: Any,
    monkeypatch: pytest.MonkeyPatch,
    cap: int = 100,
) -> tuple[dict[int, int], dict[int, int]]:
    """Delete a one-hour stretch and re-feed it so two failed flushes overflow.

    Returns (marker_by_channel, kept_row_ts_by_channel) captured before the
    recovery clears the loss record.
    """
    writer = entry.runtime_data.writer
    if writer._unsub_flush is not None:
        writer._unsub_flush()
        writer._unsub_flush = None
    await writer.async_flush()  # store the setup rows so nothing else is pending
    ids = await _channel_ids(hass, entry)

    grid_rows = data.rows[ENTITY_GRID]
    dlo = grid_rows[len(grid_rows) // 2][0]
    dhi = dlo + 3_600_000

    def _delete() -> None:
        conn = sqlite3.connect(writer.db.path)
        try:
            conn.execute("DELETE FROM samples WHERE ts >= ? AND ts < ?", (dlo, dhi))
            conn.commit()
        finally:
            conn.close()

    await hass.async_add_executor_job(_delete)

    deleted = sorted(
        (ts, ids[eid], w)
        for eid, rows in data.rows.items()
        if eid in ids
        for ts, w in rows
        if dlo <= ts < dhi
    )
    assert len(deleted) > 2 * cap

    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", cap)
    original = writer.db.write_batch

    def _fail(_rows: Any) -> None:
        raise sqlite3.OperationalError("database is locked")

    writer.db.write_batch = _fail
    half = len(deleted) // 2
    for batch in (deleted[:half], deleted[half:]):
        for ts, ch, w in batch:
            writer.record(ch, w, ts / 1000.0)
        await writer.async_flush()  # each overflow drops part of the backlog

    assert writer._lost
    markers = {ch: rec[0] for ch, rec in writer._lost.items()}
    kept = {ch: rec[1][0] for ch, rec in writer._lost.items()}
    writer.db.write_batch = original
    await writer.async_flush()  # the recovery writes the loss rows
    assert writer._loss_rows() == []
    return markers, kept


async def test_capture_across_overflow_marker_refused(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A window across the loss of two overflows is refused with capture_across_gap."""
    entry, data = await _setup(hass, energy_manager, std_prefs)
    markers, _kept = await _overflow_loss(hass, entry, data, monkeypatch)
    grid = (await _channel_ids(hass, entry))[ENTITY_GRID]
    grid_marker = markers[grid]
    loss_start = min(markers.values())

    cases = [
        # Across the whole lost stretch.
        (loss_start - 300_000, loss_start + 1_200_000),
        # Starts before the loss and ends inside the part the second overflow dropped.
        (loss_start - 600_000, loss_start + 900_000),
        # Starts 60 s after the grid marker (inside the scan margin of 120 s).
        (grid_marker + 60_000, grid_marker + 660_000),
    ]
    for start, end in cases:
        before = json.dumps(_stored_captures(hass_storage), sort_keys=True)
        with pytest.raises(ServiceValidationError) as err:
            await _capture(hass, _iso_utc(start), _iso_utc(end))
        assert err.value.translation_key == "capture_across_gap"
        assert err.value.translation_placeholders["entity_id"] in (
            ENTITY_GRID,
            ENTITY_BATTERY,
        )
        assert json.dumps(_stored_captures(hass_storage), sort_keys=True) == before


async def test_capture_overflow_marker_window_inside_and_after(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A window starting deep inside the loss is not refused; neither is one after the kept rows."""
    entry, data = await _setup(hass, energy_manager, std_prefs)
    markers, kept = await _overflow_loss(hass, entry, data, monkeypatch)
    ids = await _channel_ids(hass, entry)
    grid_marker = markers[ids[ENTITY_GRID]]

    # Ten minutes inside the loss: more than 120 s after the marker, so it is not
    # refused; gross is NaN there, so no run is found and nothing is taught (A-05).
    res = await _capture(
        hass, _iso_utc(grid_marker + 600_000), _iso_utc(grid_marker + 1_200_000)
    )
    assert res["state"] == "failed"
    assert res["result"]["verdict"] == "none"

    # Starts after the kept rows of grid, solar and battery: every row from there
    # on is present, so it is accepted.
    tracked = [ids[ENTITY_GRID], ids[ENTITY_SOLAR], ids[ENTITY_BATTERY]]
    after = max(kept[ch] for ch in tracked if ch in kept) + 300_000
    res2 = await _capture(hass, _iso_utc(after), _iso_utc(after + 600_000))
    assert "result" in res2
