"""Tests for buffer retention, flush-failure recovery/capping, and corruption handling."""

from datetime import datetime, timedelta, timezone
import logging
import os
import sqlite3
from typing import Any
from unittest.mock import patch
import numpy as np
import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.powerguesser import buffer_writer as bw
from custom_components.powerguesser.buffer_writer import MAX_PENDING_ROWS
from custom_components.powerguesser.const import BUFFER_DIR, BUFFER_FILE, DOMAIN
from custom_components.powerguesser.engine.capture.window import (
    CaptureRefused,
    resolve_window,
)
from custom_components.powerguesser.engine.reader import (
    open_readonly,
    read_range,
    resample_zoh,
)
from tests.conftest import async_set_power, async_setup_via_flow
from tests.fixtures.learning.synth import (
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_SOLAR,
    ENTITY_WASHER,
)


async def _ids(hass: HomeAssistant, writer: Any) -> dict[str, int]:
    """Entity id -> channel id of the live writer's DB (in executor; channel_rows is off-loop)."""
    def _read() -> dict[str, int]:
        return {eid: ch for ch, eid, _role, _kind in writer.db.channel_rows()}

    return await hass.async_add_executor_job(_read)


def _db_rows(writer: Any, ch: int) -> list[tuple[int, int | None]]:
    """All stored rows for a channel, ascending by ts (via a read-only conn)."""
    conn = open_readonly(writer.db.path)
    try:
        return list(
            conn.execute(
                "SELECT ts, w FROM samples WHERE ch = ? ORDER BY ts ASC", (ch,)
            ).fetchall()
        )
    finally:
        conn.close()



async def test_retention_timer_runs_after_5m_and_daily(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Retention runs 5m after start and then daily, deleting rows older than 90 days."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1000)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 100)

    entry = await async_setup_via_flow(hass)
    assert entry.state == ConfigEntryState.LOADED

    path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    now_ms = round(dt_util.utcnow().timestamp() * 1000)
    old_ts = now_ms - 91 * 86_400_000
    new_ts = now_ms - 10 * 86_400_000

    conn = sqlite3.connect(path)
    ch_id = conn.execute("SELECT id FROM channels LIMIT 1").fetchone()[0]
    conn.execute("INSERT INTO samples(ts, ch, w) VALUES(?, ?, ?)", (old_ts, ch_id, 450))
    conn.execute("INSERT INTO samples(ts, ch, w) VALUES(?, ?, ?)", (new_ts, ch_id, 550))
    conn.commit()
    conn.close()

    # Advance clock by 5 minutes (300 s)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=300))
    await hass.async_block_till_done()

    conn = sqlite3.connect(path)
    timestamps = [r[0] for r in conn.execute("SELECT ts FROM samples WHERE ts IN (?, ?)", (old_ts, new_ts)).fetchall()]
    conn.close()

    assert old_ts not in timestamps
    assert new_ts in timestamps

    # Insert another old row and advance by 1 day
    older_ts2 = now_ms - 95 * 86_400_000
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO samples(ts, ch, w) VALUES(?, ?, ?)", (older_ts2, ch_id, 350))
    conn.commit()
    conn.close()

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(days=1, seconds=310))
    await hass.async_block_till_done()

    conn = sqlite3.connect(path)
    timestamps2 = [r[0] for r in conn.execute("SELECT ts FROM samples WHERE ts = ?", (older_ts2,)).fetchall()]
    conn.close()
    assert older_ts2 not in timestamps2


async def test_flush_failure_requeue_and_cap(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """write_batch failure re-queues pending rows, logs one WARNING, and caps backlog at MAX_PENDING_ROWS."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1000)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 100)

    entry = await async_setup_via_flow(hass)
    writer = entry.runtime_data.writer

    writer.record(1, 250, dt_util.utcnow().timestamp())
    assert len(writer._pending) >= 1

    original_write = writer.db.write_batch
    failing = True

    def mock_write(rows):
        if failing:
            raise sqlite3.OperationalError("database is locked")
        return original_write(rows)

    writer.db.write_batch = mock_write
    try:
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            await writer.async_flush()

        # Did not crash, pending rows kept
        assert len(writer._pending) >= 1
        assert "Buffer write failed: database is locked" in caplog.text
        assert not any(
            "250" in r.message
            for r in caplog.records
            if "powerguesser" in r.name and r.levelno == logging.WARNING
        )

        # Calling flush again during streak does not repeat WARNING
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            await writer.async_flush()
        assert "Buffer write failed: database is locked" not in caplog.text

        # Recovery logs INFO
        failing = False
        with caplog.at_level(logging.INFO):
            await writer.async_flush()
        assert "Buffer write recovered successfully" in caplog.text
        assert len(writer._pending) == 0

        # Test overflow cap
        failing = True
        grid_ch = (await _ids(hass, writer))[ENTITY_GRID]
        now_ms = round(dt_util.utcnow().timestamp() * 1000)
        writer._pending = [
            (now_ms + i, grid_ch, 100) for i in range(MAX_PENDING_ROWS + 50)
        ]

        caplog.clear()
        with caplog.at_level(logging.WARNING):
            await writer.async_flush()

        assert len(writer._pending) == MAX_PENDING_ROWS
        assert "Dropped 50 oldest pending buffer rows due to overflow" in caplog.text

        # The grid channel is not gap-exempt; the overflow recorded its loss: a
        # NULL marker at the oldest dropped timestamp and the newest dropped row.
        assert grid_ch not in writer.gap_exempt_channels
        assert writer._loss_rows() == [
            (now_ms, grid_ch, None),
            (now_ms + 49, grid_ch, 100),
        ]

        # The next successful flush writes the loss rows first, then the pending rows.
        batches: list[list[tuple[int, int, int | None]]] = []

        def _recording_write(rows: Any) -> None:
            batches.append(list(rows))
            return original_write(rows)

        failing = False
        writer.db.write_batch = _recording_write
        await writer.async_flush()
        assert batches
        assert batches[0][:2] == [(now_ms, grid_ch, None), (now_ms + 49, grid_ch, 100)]
        assert len(batches[0]) == 2 + MAX_PENDING_ROWS
        assert writer._loss_rows() == []
    finally:
        writer.db.write_batch = original_write


async def test_open_corrupt_file_creates_repairs_issue(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A corrupt buffer.sqlite is renamed to .corrupt-<epoch>, setup succeeds and creates Repairs issue."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1000)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 100)

    db_path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with open(db_path, "wb") as f:
        f.write(os.urandom(256))

    entry = await async_setup_via_flow(hass)
    assert entry.state == ConfigEntryState.LOADED

    # Sensors work
    state = hass.states.get("sensor.powerguesser_gross_power")
    assert state is not None

    # Repairs issue exists
    issue_reg = ir.async_get(hass)
    issue = issue_reg.async_get_issue(DOMAIN, "buffer_reset")
    assert issue is not None
    assert issue.severity == ir.IssueSeverity.WARNING
    assert issue.translation_key == "buffer_reset"
    assert issue.translation_placeholders is not None
    backup_file = issue.translation_placeholders.get("backup")
    assert backup_file is not None
    assert backup_file.startswith("buffer.sqlite.corrupt-")


async def test_open_io_error_retries_with_reason(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """I/O error during open puts entry into setup retry with reason containing SQLite error."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1000)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 100)

    with patch(
        "custom_components.powerguesser.engine.buffer.BufferDB.open",
        side_effect=sqlite3.OperationalError("disk I/O error"),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}
        )
        result2 = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()
        entry = result2["result"]

        assert entry.state == ConfigEntryState.SETUP_RETRY
        assert "disk I/O error" in (entry.reason or "")

        issue_reg = ir.async_get(hass)
        assert issue_reg.async_get_issue(DOMAIN, "buffer_reset") is None


# ---------------------------------------------------------------------------
# Folded todo: NULL-mark rows dropped on a MAX_PENDING_ROWS overflow and keep
# each channel's newest dropped row (owner decision 2026-11-28, CONTEXT Folded
# Todos; A-05 and A-06). Non-solar channels get a marker + kept row; solar gets
# the kept row only.
# ---------------------------------------------------------------------------


async def _live_writer(
    hass: HomeAssistant, energy_manager: EnergyManager, std_prefs: dict[str, Any]
) -> tuple[Any, Any]:
    """Set up the flow with the standard sources and return (entry, writer)."""
    energy_manager.data = std_prefs
    async_set_power(hass, ENTITY_GRID, 500)
    async_set_power(hass, ENTITY_SOLAR, 1000)
    async_set_power(hass, ENTITY_BATTERY, 0)
    async_set_power(hass, ENTITY_WASHER, 100)
    entry = await async_setup_via_flow(hass)
    return entry, entry.runtime_data.writer


def _fail_write(writer: Any) -> Any:
    """Patch write_batch to raise a sqlite3.Error; return the original."""
    original = writer.db.write_batch

    def _fail(_rows: Any) -> None:
        raise sqlite3.OperationalError("database is locked")

    writer.db.write_batch = _fail
    return original


async def test_overflow_marker_per_channel(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A loss of grid, battery and plug rows is marked per channel and read back as a NaN gap."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    ids = await _ids(hass, writer)
    grid, battery, plug = ids[ENTITY_GRID], ids[ENTITY_BATTERY], ids[ENTITY_WASHER]

    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 3)
    t0 = 1_700_000_000_000
    step = 1000
    expected = {
        grid: (t0, t0 + 3 * step, 103),
        battery: (t0 + step, t0 + 4 * step, 203),
        plug: (t0 + 2 * step, t0 + 5 * step, 303),
    }
    writer._pending = [
        (t0, grid, 100),
        (t0 + step, battery, 200),
        (t0 + 2 * step, plug, 300),
        (t0 + 3 * step, grid, 103),
        (t0 + 4 * step, battery, 203),
        (t0 + 5 * step, plug, 303),
        (t0 + 6 * step, grid, 106),
        (t0 + 7 * step, battery, 206),
        (t0 + 8 * step, plug, 306),
    ]
    original = _fail_write(writer)
    try:
        await writer.async_flush()
        assert len(writer._pending) == 3
        loss = writer._loss_rows()
        assert set(loss) == {
            (t0, grid, None),
            (t0 + 3 * step, grid, 103),
            (t0 + step, battery, None),
            (t0 + 4 * step, battery, 203),
            (t0 + 2 * step, plug, None),
            (t0 + 5 * step, plug, 303),
        }
        assert loss == sorted(loss, key=lambda row: (row[1], row[0]))
    finally:
        writer.db.write_batch = original

    await writer.async_flush()  # the recovery writes the loss rows before the pending rows
    for ch, (marker_ts, kept_ts, kept_w) in expected.items():
        data = dict(_db_rows(writer, ch))
        assert data[marker_ts] is None
        assert data[kept_ts] == kept_w
        conn = open_readonly(writer.db.path)
        try:
            rr = read_range(conn, [ch], marker_ts, kept_ts + step)
        finally:
            conn.close()
        arr = resample_zoh(rr[ch], marker_ts, kept_ts + step, step)
        assert np.isnan(arr[0])
        assert np.isnan(arr[1])
        assert arr[-1] == kept_w


async def test_overflow_marker_exempt_channels(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A gap-exempt (solar) channel gets its kept row only, never a marker (A-05)."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    solar = (await _ids(hass, writer))[ENTITY_SOLAR]
    writer.gap_exempt_channels = frozenset({solar})
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 1)
    t0 = 1_700_000_000_000
    original = _fail_write(writer)
    try:
        # Two dropped rows: the newest is kept, no marker.
        writer._pending = [(t0, solar, 100), (t0 + 1000, solar, 110), (t0 + 2000, solar, 120)]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._loss_rows() == [(t0 + 1000, solar, 110)]

        # One dropped row: that row alone, no marker.
        writer._pending = [(t0, solar, 100), (t0 + 1000, solar, 110)]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._loss_rows() == [(t0, solar, 100)]

        # A newest dropped row that is NULL is kept as NULL, no marker.
        writer._pending = [(t0, solar, 100), (t0 + 1000, solar, None), (t0 + 2000, solar, 120)]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._loss_rows() == [(t0 + 1000, solar, None)]

        # A second overflow keeps the start and moves the kept row; still no marker.
        writer._pending = [(t0, solar, 100), (t0 + 1000, solar, 110), (t0 + 2000, solar, 120)]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._lost[solar] == (t0, (t0 + 1000, solar, 110))
        writer._pending = [(t0 + 2000, solar, 120), (t0 + 3000, solar, 130)]
        await writer.async_flush()
        assert writer._lost[solar][0] == t0
        assert writer._loss_rows() == [(t0 + 2000, solar, 120)]
    finally:
        writer.db.write_batch = original


async def test_overflow_solar_kept_row_without_marker(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hub-filled exempt set holds the solar id across a rebuild without solar (A-05)."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    solar = (await _ids(hass, writer))[ENTITY_SOLAR]
    assert writer.gap_exempt_channels == frozenset({solar})

    # A solar-only loss writes the kept row and no marker, so the channel reads as
    # the undropped stream from before the loss (no NaN).
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 1)
    t0 = 1_700_000_000_000

    def _seed() -> None:
        conn = sqlite3.connect(writer.db.path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, ?)",
                (t0 - 1000, solar, 650),
            )
            conn.commit()
        finally:
            conn.close()

    await hass.async_add_executor_job(_seed)
    original = _fail_write(writer)
    try:
        writer._pending = [(t0, solar, 700), (t0 + 1000, solar, 800), (t0 + 2000, solar, 900)]
        await writer.async_flush()
        assert writer._loss_rows() == [(t0 + 1000, solar, 800)]
    finally:
        writer.db.write_batch = original
    await writer.async_flush()  # the recovery writes the kept row

    data = dict(_db_rows(writer, solar))
    assert data.get(t0) is None  # no marker at the loss start
    assert data[t0 + 1000] == 800
    conn = open_readonly(writer.db.path)
    try:
        rr = read_range(conn, [solar], t0 - 1000, t0 + 2000)
    finally:
        conn.close()
    arr = resample_zoh(rr[solar], t0 - 1000, t0 + 2000, 1000)
    # Held at the pre-loss value up to the kept row, then the kept row: no NaN.
    assert not np.isnan(arr).any()
    assert list(arr) == [650.0, 650.0, 800.0]

    # The exempt set only grows: a rebuild without solar keeps the id.
    energy_manager.data = {
        **std_prefs,
        "energy_sources": [
            s for s in std_prefs["energy_sources"] if s.get("type") != "solar"
        ],
    }
    await entry.runtime_data.async_rebuild()
    await hass.async_block_till_done()
    assert solar in writer.gap_exempt_channels


async def test_overflow_marker_single_row_channel(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A channel that dropped a single row (or two at one timestamp) gets no marker."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    grid = (await _ids(hass, writer))[ENTITY_GRID]
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 1)
    t0 = 1_700_000_000_000
    original = _fail_write(writer)
    try:
        # Exactly one dropped row: written unchanged, no marker.
        writer._pending = [(t0, grid, 100), (t0 + 1000, grid, 110)]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._loss_rows() == [(t0, grid, 100)]

        # Two dropped rows with the same timestamp: the later appended one wins, no marker.
        writer._pending = [(t0, grid, 100), (t0, grid, 110), (t0 + 5000, grid, 120)]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._loss_rows() == [(t0, grid, 110)]
    finally:
        writer.db.write_batch = original

    # The single key (ts, ch) is written once.
    await writer.async_flush()
    ts_list = [ts for ts, _w in _db_rows(writer, grid)]
    assert ts_list.count(t0) == 1


async def test_overflow_marker_null_newest_row(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A newest dropped row that is NULL is kept as NULL: the gap lasts to the next real row."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    grid = (await _ids(hass, writer))[ENTITY_GRID]
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 1)
    t0 = 1_700_000_000_000
    original = _fail_write(writer)
    try:
        writer._pending = [
            (t0, grid, 100),
            (t0 + 1000, grid, None),
            (t0 + 2000, grid, 120),
        ]
        writer._lost.clear()
        await writer.async_flush()
        assert writer._loss_rows() == [
            (t0, grid, None),
            (t0 + 1000, grid, None),
        ]
    finally:
        writer.db.write_batch = original
    await writer.async_flush()

    conn = open_readonly(writer.db.path)
    try:
        rr = read_range(conn, [grid], t0, t0 + 3000)
    finally:
        conn.close()
    arr = resample_zoh(rr[grid], t0, t0 + 3000, 1000)
    # NaN from the marker to the next non-NULL row (the pending t0+2000 row).
    assert np.isnan(arr[0]) and np.isnan(arr[1])
    assert arr[-1] == 120


async def test_overflow_marker_second_overflow_keeps_start(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A second overflow keeps the marker and one record per channel; ten more keep it at two rows."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    ids = await _ids(hass, writer)
    grid, battery = ids[ENTITY_GRID], ids[ENTITY_BATTERY]
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 2)
    t0 = 1_700_000_000_000
    original = _fail_write(writer)
    try:
        writer._pending = [
            (t0, grid, 100),
            (t0 + 1, grid, 101),
            (t0 + 2, battery, 200),
            (t0 + 3, battery, 201),
            (t0 + 4, grid, 104),
            (t0 + 5, battery, 205),
        ]
        await writer.async_flush()  # overflow 4 -> drops grid t0,t0+1 and battery t0+2,t0+3
        assert len(writer._pending) == 2
        assert writer._lost[grid] == (t0, (t0 + 1, grid, 101))
        assert writer._lost[battery] == (t0 + 2, (t0 + 3, battery, 201))

        battery_before = writer._lost[battery]
        writer._pending.append((t0 + 6, grid, 106))
        await writer.async_flush()  # overflow 1 -> drops grid t0+4
        assert writer._lost[grid][0] == t0  # start kept
        assert writer._lost[grid][1] == (t0 + 4, grid, 104)  # newest moved
        assert writer._lost[battery] == battery_before  # lost nothing further

        for i in range(10):
            writer._pending.extend([(t0 + 100 + i, grid, 150), (t0 + 200 + i, grid, 151)])
            await writer.async_flush()
        assert len(writer._pending) == 2
        # At most two rows per channel (one marker + one kept row).
        loss = writer._loss_rows()
        assert len([r for r in loss if r[1] == grid]) == 2
        assert len([r for r in loss if r[1] == battery]) == 2
    finally:
        writer.db.write_batch = original


async def test_overflow_marker_cap_with_many_channels(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Thirty non-solar channels: the cap holds; the 20 that lost two rows are marked, the 10 that lost one are not."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 10)
    base = 1_700_000_000_000
    idx = 0
    rows: list[tuple[int, int, int | None]] = []
    for i in range(20):
        ch = 1000 + i
        rows.append((base + idx, ch, 10))
        idx += 1
        rows.append((base + idx, ch, 11))
        idx += 1
    for i in range(20, 30):
        rows.append((base + idx, 1000 + i, 10))
        idx += 1
    for i in range(20, 30):
        rows.append((base + idx, 1000 + i, 11))
        idx += 1

    original = _fail_write(writer)
    try:
        writer._pending = list(rows)
        await writer.async_flush()
        assert len(writer._pending) == 10
        loss = writer._loss_rows()
        markers = [r for r in loss if r[2] is None]
        kept = [r for r in loss if r[2] is not None]
        assert len(markers) == 20
        assert len(kept) == 30
        assert len(loss) == 50
    finally:
        writer.db.write_batch = original


async def test_overflow_close_writes_loss_rows(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """async_close's one flush stores the loss rows, the pending rows and the stop markers."""
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    grid = (await _ids(hass, writer))[ENTITY_GRID]
    if writer._unsub_flush is not None:
        writer._unsub_flush()
        writer._unsub_flush = None
    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 3)
    t0 = round(dt_util.utcnow().timestamp() * 1000) - 60_000
    writer._pending = [(t0 + i * 1000, grid, 100 + i) for i in range(6)]
    original = _fail_write(writer)
    await writer.async_flush()  # overflow 3: drops t0, t0+1000, t0+2000
    assert writer._loss_rows() == [(t0, grid, None), (t0 + 2000, grid, 102)]
    writer.db.write_batch = original

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    data = _db_rows(writer, grid)
    stored = dict(data)
    assert stored[t0] is None
    assert stored[t0 + 2000] == 102
    assert data[-1][1] is None  # the NULL stop marker is the last row
    assert writer._loss_rows() == []
    assert writer._pending == []

    conn = open_readonly(writer.db.path)
    try:
        clean_stop = conn.execute(
            "SELECT value FROM meta WHERE key = 'clean_stop'"
        ).fetchone()
    finally:
        conn.close()
    assert clean_stop is not None and clean_stop[0] == "1"


async def test_overflow_close_failed_flush_clean_stop(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    freezer: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A close whose flush still fails discards the backlog and record; clean_stop is "1" (A-07).

    This states what the unchanged close and restart do with a backlog that could
    not be written, not a requirement.
    """
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    grid = (await _ids(hass, writer))[ENTITY_GRID]
    if writer._unsub_flush is not None:
        writer._unsub_flush()
        writer._unsub_flush = None
    await writer.async_flush()  # store the setup rows (activation NULL and seed)

    # At least five minutes of stored rows after the setup, so the setup's own
    # activation NULL is outside the 120 s scan margin.
    for _ in range(11):
        freezer.tick(timedelta(seconds=30))
        await hass.async_block_till_done()
        writer.record(grid, 500, dt_util.utcnow().timestamp())
        await writer.async_flush()
    last_stored = max(ts for ts, _w in _db_rows(writer, grid))

    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 4)
    t0 = last_stored + 1000
    writer._pending = [(t0 + i, grid, 100 + i) for i in range(6)]
    _fail_write(writer)  # keep failing through the close
    await writer.async_flush()  # overflow 2 -> _pending holds 4 rows
    assert len(writer._pending) == 4

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

    # No row after the last stored one is in the store.
    assert max(ts for ts, _w in _db_rows(writer, grid)) == last_stored
    conn = open_readonly(writer.db.path)
    try:
        clean_stop = conn.execute(
            "SELECT value FROM meta WHERE key = 'clean_stop'"
        ).fetchone()
    finally:
        conn.close()
    assert clean_stop is not None and clean_stop[0] == "1"
    # The stop markers pushed the capped list over: N is the active-channel count.
    assert "Dropped 4 oldest pending buffer rows due to overflow" in caplog.text
    assert "discard" not in caplog.text.lower()

    freezer.tick(timedelta(minutes=10))
    await hass.async_block_till_done()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    writer2 = entry.runtime_data.writer
    await writer2.async_flush()
    assert writer2._loss_rows() == []

    rows = _db_rows(writer2, grid)
    after = [r for r in rows if r[0] > last_stored]
    assert after[0][1] is None  # activation NULL of the setup
    assert after[1][1] is not None  # seed row
    conn = open_readonly(writer2.db.path)
    try:
        rr = read_range(conn, [grid], last_stored, after[0][0])
    finally:
        conn.close()
    arr = resample_zoh(rr[grid], last_stored, after[0][0], 30_000)
    assert not np.isnan(arr).any()  # held up to the activation NULL

    now_ms = round(dt_util.utcnow().timestamp() * 1000)
    start_ms, end_ms = resolve_window(
        dt_util.utc_from_timestamp(last_stored / 1000.0),
        dt_util.utc_from_timestamp((last_stored + 300_000) / 1000.0),
        tz_name=str(dt_util.get_default_time_zone()),
        now_ms=now_ms,
        grid_s=30,
        enabled_event_types=["step", "cycle_shape", "continuous"],
        buffer_path=writer2.db.path,
    )
    assert end_ms - start_ms == 300_000


async def test_overflow_close_failed_flush_unclean_stop(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    freezer: Any,
) -> None:
    """A close whose connection rejects every write leaves clean_stop at "0" (A-07).

    This states what the unchanged close and restart do with a backlog that could
    not be written, not a requirement.
    """
    entry, writer = await _live_writer(hass, energy_manager, std_prefs)
    grid = (await _ids(hass, writer))[ENTITY_GRID]
    if writer._unsub_flush is not None:
        writer._unsub_flush()
        writer._unsub_flush = None
    await writer.async_flush()

    for _ in range(11):
        freezer.tick(timedelta(seconds=30))
        await hass.async_block_till_done()
        writer.record(grid, 500, dt_util.utcnow().timestamp())
        await writer.async_flush()
    last_stored = max(ts for ts, _w in _db_rows(writer, grid))
    last_flush_ms = last_stored  # write_batch stamps last_flush_ms = the max ts

    monkeypatch.setattr(bw, "MAX_PENDING_ROWS", 4)
    t0 = last_stored + 1000
    writer._pending = [(t0 + i, grid, 100 + i) for i in range(6)]

    def _query_only() -> None:
        assert writer.db._conn is not None
        writer.db._conn.execute("PRAGMA query_only=ON")

    await hass.async_add_executor_job(_query_only)
    await writer.async_flush()  # every write now raises a real OperationalError

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    conn = open_readonly(writer.db.path)
    try:
        clean_stop = conn.execute(
            "SELECT value FROM meta WHERE key = 'clean_stop'"
        ).fetchone()
    finally:
        conn.close()
    assert clean_stop is not None and clean_stop[0] == "0"

    freezer.tick(timedelta(minutes=10))
    await hass.async_block_till_done()
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    writer2 = entry.runtime_data.writer
    await writer2.async_flush()

    # The hard-cut recovery wrote a NULL at last_flush_ms + 1 on every channel.
    for ch in (await _ids(hass, writer2)).values():
        data = dict(_db_rows(writer2, ch))
        assert data.get(last_flush_ms + 1) is None
    conn = open_readonly(writer2.db.path)
    try:
        rr = read_range(conn, [grid], last_flush_ms, last_flush_ms + 1 + 300_000)
    finally:
        conn.close()
    arr = resample_zoh(
        rr[grid], last_flush_ms + 1, last_flush_ms + 1 + 300_000, 30_000
    )
    assert np.isnan(arr).any()

    now_ms = round(dt_util.utcnow().timestamp() * 1000)
    with pytest.raises(CaptureRefused) as err:
        resolve_window(
            dt_util.utc_from_timestamp(last_stored / 1000.0),
            dt_util.utc_from_timestamp((last_stored + 300_000) / 1000.0),
            tz_name=str(dt_util.get_default_time_zone()),
            now_ms=now_ms,
            grid_s=30,
            enabled_event_types=["step", "cycle_shape", "continuous"],
            buffer_path=writer2.db.path,
        )
    assert err.value.code == "across_gap"
