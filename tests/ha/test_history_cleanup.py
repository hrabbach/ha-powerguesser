"""The one-off cleanup of false gap rows on the first start of 0.8.1 (GitHub issue #1).

Reported by Styx85 and waltastic1: up to 0.8.0 a source written several times per poll
got a stale timeout of milliseconds, and the buffer got a gap row a few milliseconds
after almost every value, live and in the recorder import. The first start of 0.8.1
deletes those rows once per buffer, off the event loop, before the bootstrap imports,
and logs the count per channel.
"""

import logging
import sqlite3
import threading
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.components.recorder.common import async_wait_recording_done

from custom_components.powerguesser.const import (
    BOOTSTRAP_START_TIMEOUT_S,
    BUFFER_DIR,
    BUFFER_FILE,
)
from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_METERED,
    KIND_PHASE,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
    remove_buffer_files,
)
from tests.conftest import async_set_power, async_setup_via_flow

DONE_KEY = "false_gap_cleanup_done"
CUTOFF_KEY = "false_gap_cutoff_ms"
STORED_COMPUTED_AT = "2026-01-01T00:00:00+00:00"
LOGGER = "custom_components.powerguesser"


def _polls(
    start: int,
    periods: list[int],
    *,
    writes: int,
    spacing: int,
    marker: int,
    unav: frozenset[int] = frozenset(),
) -> tuple[list[tuple[int, int | None]], dict[int, int]]:
    """Rows of a polled source as 0.8.0 buffered them; markers[k] follows poll k."""
    rows: list[tuple[int, int | None]] = []
    markers: dict[int, int] = {}
    t = start
    for k in range(len(periods) + 1):
        if k in unav:
            rows.append((t, None))
        else:
            for i in range(writes):
                rows.append((t + i * spacing, 300 + k % 40))
            markers[k] = t + (writes - 1) * spacing + marker
            rows.append((markers[k], None))
        if k < len(periods):
            t += periods[k]
    return rows, markers


def _seed_080_buffer(path: str, now_ms: int, *, solar_done: bool = True) -> dict[str, Any]:
    """A buffer as 0.8.0 left it: grid imported and live, an unmapped L1 phase, the
    washer plug; every one with a gap row ms after each value. Grid live has a real
    10 min silence after poll 50 and 20 s of unavailable at polls 70-71."""
    db = BufferDB(path)
    db.open()
    try:
        specs = [
            ChannelSpec("sensor.grid_power", "grid", KIND_GROSS),
            ChannelSpec("sensor.solar_power", "solar", KIND_GROSS),
            ChannelSpec("sensor.battery_power", "battery", KIND_GROSS),
            ChannelSpec("sensor.washer_power", "metered", KIND_METERED),
            ChannelSpec("sensor.l1_power", "l1", KIND_PHASE),
        ]
        ids = db.ensure_channels(
            specs, [GrossLayoutEntry("grid", "direct", ("sensor.grid_power",))]
        )
        grid = ids[("sensor.grid_power", "grid")]
        l1 = ids[("sensor.l1_power", "l1")]
        washer = ids[("sensor.washer_power", "metered")]
        live_t0 = now_ms - 3 * 3_600_000
        periods = [10_000] * 99
        periods[50] = 600_000
        grid_live, grid_live_m = _polls(
            live_t0, periods, writes=3, spacing=5, marker=12, unav=frozenset({70, 71})
        )
        grid_imp, grid_imp_m = _polls(
            live_t0 - 3_600_000, [10_000] * 119, writes=2, spacing=95, marker=15
        )
        phase, phase_m = _polls(live_t0, [10_000] * 99, writes=3, spacing=5, marker=12)
        plug, _ = _polls(live_t0, [10_000] * 99, writes=3, spacing=5, marker=12)
        db.write_batch(
            [(ts, grid, w) for ts, w in grid_live]
            + [(ts, l1, w) for ts, w in phase]
            + [(ts, washer, w) for ts, w in plug]
        )
        db.insert_bootstrap([(ts, grid, w) for ts, w in grid_imp], grid, live_t0)
        for (eid, role), ch in ids.items():
            if eid == "sensor.solar_power" and not solar_done:
                continue
            db.set_meta(f"bootstrap_done:{ch}", "1")
        db.set_meta(
            "bootstrap_report",
            '{"usable_days": 0.01, "computed_at": "%s", "channels": {}}'
            % STORED_COMPUTED_AT,
        )
    finally:
        db.close_clean()
    # 0.8.0 knew no cleanup: its file has no cutoff
    conn = sqlite3.connect(path)
    conn.execute("DELETE FROM meta WHERE key = ?", (CUTOFF_KEY,))
    conn.commit()
    conn.close()
    return {
        "grid": grid,
        "l1": l1,
        "washer": washer,
        "grid_removed": (
            {grid_imp_m[k] for k in range(20, 119)}
            | {grid_live_m[k] for k in range(99) if k not in (50, 69, 70, 71)}
        ),
        "grid_kept": {grid_live_m[50], grid_live_m[69], grid_live_m[99]}
        | {t for t, w in grid_live if w is None and t not in grid_live_m.values()},
        "l1_removed": {phase_m[k] for k in range(20, 99)},
        "washer_rows": sorted(plug),
    }


def _channel_rows(path: str, ch: int, before_ms: int) -> list[tuple[int, int | None]]:
    conn = sqlite3.connect(path)
    try:
        return conn.execute(
            "SELECT ts, w FROM samples WHERE ch = ? AND ts < ? ORDER BY ts",
            (ch, before_ms),
        ).fetchall()
    finally:
        conn.close()


def _set_states(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 600)
    async_set_power(hass, "sensor.solar_power", 1500)
    async_set_power(hass, "sensor.battery_power", 100)
    async_set_power(hass, "sensor.washer_power", 75)


async def _run_bootstrap(hass: HomeAssistant, hub: Any) -> None:
    async_fire_time_changed(
        hass, dt_util.utcnow() + timedelta(seconds=BOOTSTRAP_START_TIMEOUT_S + 1)
    )
    await hub.bootstrap_task


def _removed_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if "false gap rows" in r.getMessage()]


@pytest.mark.bootstrap_enabled
async def test_first_start_removes_false_gap_rows_written_before_the_update(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """False gap rows of gross and phase channels go, imported and live; a real silence,
    unavailable rows and the metered plug stay; one log line per channel; the cleanup
    runs in the executor; the bootstrap report is computed again."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    energy_manager.data = std_prefs
    _set_states(hass)
    path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    setup_ms = round(dt_util.utcnow().timestamp() * 1000)
    seeded = await hass.async_add_executor_job(_seed_080_buffer, path, setup_ms)
    grid_before = await hass.async_add_executor_job(
        _channel_rows, path, seeded["grid"], setup_ms
    )

    real = BufferDB.remove_false_gaps
    threads: list[int] = []

    def _spy(self: BufferDB, *args: Any, **kwargs: Any) -> Any:
        threads.append(threading.get_ident())
        return real(self, *args, **kwargs)

    with patch.object(BufferDB, "remove_false_gaps", _spy):
        entry = await async_setup_via_flow(hass)
        hub = entry.runtime_data
        await _run_bootstrap(hass, hub)

    assert threads and threading.get_ident() not in threads

    grid_after = await hass.async_add_executor_job(
        _channel_rows, path, seeded["grid"], setup_ms
    )
    gone = {ts for ts, _w in set(grid_before) - set(grid_after)}
    assert gone == seeded["grid_removed"]
    assert seeded["grid_kept"] <= {ts for ts, w in grid_after if w is None}

    l1_after = await hass.async_add_executor_job(
        _channel_rows, path, seeded["l1"], setup_ms
    )
    assert not seeded["l1_removed"] & {ts for ts, _w in l1_after}
    assert len([w for _ts, w in l1_after if w is None]) == 21
    assert (
        await hass.async_add_executor_job(
            _channel_rows, path, seeded["washer"], setup_ms
        )
        == seeded["washer_rows"]
    )

    assert await hass.async_add_executor_job(hub.writer.db.get_meta, DONE_KEY) == "1"
    lines = _removed_lines(caplog)
    assert any(
        "sensor.grid_power" in m and str(len(seeded["grid_removed"])) in m for m in lines
    )
    assert any(
        "sensor.l1_power" in m and str(len(seeded["l1_removed"])) in m for m in lines
    )
    assert not any("sensor.washer_power" in m for m in lines)

    report = hub.bootstrap_coordinator.data
    assert report["status"] == "done"
    assert report["computed_at"] != STORED_COMPUTED_AT


@pytest.mark.bootstrap_enabled
async def test_second_start_does_not_run_the_cleanup_again(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The marker in the buffer keeps a later start from scanning again: rows of the
    same shape written before the first 0.8.1 start stay after a reload."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    energy_manager.data = std_prefs
    _set_states(hass)
    path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    setup_ms = round(dt_util.utcnow().timestamp() * 1000)
    seeded = await hass.async_add_executor_job(_seed_080_buffer, path, setup_ms)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    await _run_bootstrap(hass, hub)
    assert _removed_lines(caplog)

    more, _ = _polls(
        setup_ms - 6 * 3_600_000, [10_000] * 59, writes=3, spacing=5, marker=12
    )
    await hass.async_add_executor_job(
        hub.writer.db.insert_bootstrap,
        [(ts, seeded["grid"], w) for ts, w in more],
        seeded["grid"],
        0,
    )
    before = await hass.async_add_executor_job(
        _channel_rows, path, seeded["grid"], setup_ms
    )
    caplog.clear()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await _run_bootstrap(hass, entry.runtime_data)

    assert (
        await hass.async_add_executor_job(
            _channel_rows, path, seeded["grid"], setup_ms
        )
        == before
    )
    assert _removed_lines(caplog) == []


@pytest.mark.bootstrap_enabled
async def test_fresh_install_and_a_missing_buffer_file(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A new buffer has no history from before 0.8.1: the marker is set, nothing is
    logged, nothing fails; the same after the buffer file was deleted."""
    caplog.set_level(logging.INFO, logger=LOGGER)
    energy_manager.data = std_prefs
    _set_states(hass)
    path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    entry = await async_setup_via_flow(hass)
    await _run_bootstrap(hass, entry.runtime_data)
    assert (
        await hass.async_add_executor_job(entry.runtime_data.writer.db.get_meta, DONE_KEY)
        == "1"
    )

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await hass.async_add_executor_job(remove_buffer_files, path)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await _run_bootstrap(hass, entry.runtime_data)

    assert (
        await hass.async_add_executor_job(entry.runtime_data.writer.db.get_meta, DONE_KEY)
        == "1"
    )
    assert _removed_lines(caplog) == []
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING and "powerguesser" in r.name]


@pytest.mark.bootstrap_enabled
async def test_cleanup_finishes_before_the_bootstrap_imports(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A channel still pending import is imported only after the cleanup, so the
    cleanup never sees rows the 0.8.1 import writes."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.solar_power", 1400)
    await async_wait_recording_done(hass)
    _set_states(hass)
    path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
    setup_ms = round(dt_util.utcnow().timestamp() * 1000)
    await hass.async_add_executor_job(
        lambda: _seed_080_buffer(path, setup_ms, solar_done=False)
    )

    order: list[str] = []
    real_clean = BufferDB.remove_false_gaps
    real_insert = BufferDB.insert_bootstrap

    def _clean(self: BufferDB, *args: Any, **kwargs: Any) -> Any:
        order.append("cleanup")
        return real_clean(self, *args, **kwargs)

    def _insert(self: BufferDB, *args: Any, **kwargs: Any) -> Any:
        order.append("import")
        return real_insert(self, *args, **kwargs)

    with (
        patch.object(BufferDB, "remove_false_gaps", _clean),
        patch.object(BufferDB, "insert_bootstrap", _insert),
    ):
        entry = await async_setup_via_flow(hass)
        await _run_bootstrap(hass, entry.runtime_data)

    assert order[0] == "cleanup"
    assert "import" in order
    assert order.count("cleanup") == 1
