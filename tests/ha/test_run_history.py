"""HA tests for the learning run-history Store (Plan 20-01 Task 2; TRAIN-06, D-06).

The Store keeps the last 20 runs, tolerates corrupt rows, folds ``stopped`` into
``interrupted``, converts a run still ``running`` at load into ``interrupted`` once,
orders finished runs newest first, survives overlapping saves and is removed with the
config entry. No seeding from the old ``last_attempt`` (D-35).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import (
    RUN_HISTORY_MAX,
    RUN_HISTORY_STORE_KEY,
    RUN_HISTORY_STORE_VERSION,
)
from custom_components.powerguesser.run_history import RunHistoryStore
from tests.conftest import async_set_power, async_setup_via_flow


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


def _seed(hass_storage: dict[str, Any], runs: list[dict[str, Any]]) -> None:
    hass_storage[RUN_HISTORY_STORE_KEY] = {
        "version": RUN_HISTORY_STORE_VERSION,
        "minor_version": 1,
        "key": RUN_HISTORY_STORE_KEY,
        "data": {"runs": runs},
    }


def _row(rid: str, *, outcome: str = "success", started_ms: int = 1000, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": rid,
        "trigger": "panel",
        "started_ms": started_ms,
        "ended_ms": 2000,
        "outcome": outcome,
        "candidates": 1,
        "in_tokens": 2,
        "out_tokens": 3,
        "estimated": False,
        "cost": 1.5,
    }
    base.update(extra)
    return base


def _spy_saves(store: RunHistoryStore) -> list[Any]:
    """Replace the underlying Store's save with a recording wrapper."""
    saves: list[Any] = []
    original = store._store.async_save

    async def _spy(data: Any) -> Any:
        saves.append(data)
        return await original(data)

    store._store.async_save = _spy  # type: ignore[method-assign]
    return saves


async def test_ring_keeps_the_last_20(hass: HomeAssistant) -> None:
    """Recording 21 starts keeps 20 records and the oldest id is gone."""
    store = RunHistoryStore(hass)
    await store.async_load()
    for i in range(21):
        await store.async_record_start(f"r{i}", "panel", i)
    ids = [record["id"] for record in store._records]
    assert len(ids) == 20
    assert "r0" not in ids
    assert ids[0] == "r1"
    assert ids[-1] == "r20"


async def test_running_converts_to_interrupted_once(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A running record loads as interrupted (ended_ms None), saved once."""
    _seed(hass_storage, [_row("r1", outcome="running", ended_ms=None)])
    store = RunHistoryStore(hass)
    saves = _spy_saves(store)

    await store.async_load()
    assert len(saves) == 1
    assert store._records[0]["outcome"] == "interrupted"
    assert store._records[0]["ended_ms"] is None
    assert (
        hass_storage[RUN_HISTORY_STORE_KEY]["data"]["runs"][0]["outcome"]
        == "interrupted"
    )

    # A second load of the now-clean Store writes nothing.
    await store.async_load()
    assert len(saves) == 1


async def test_stopped_reads_as_interrupted(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A stray persisted stopped loads as interrupted; a stopped finish writes interrupted."""
    _seed(hass_storage, [_row("r1", outcome="stopped")])
    store = RunHistoryStore(hass)
    await store.async_load()
    assert store._records[0]["outcome"] == "interrupted"

    await store.async_record_start("r2", "panel", 5)
    await store.async_finish(
        "r2",
        outcome="stopped",
        ended_ms=9,
        candidates=0,
        in_tokens=0,
        out_tokens=0,
        estimated=False,
        cost=None,
    )
    record = next(r for r in store._records if r["id"] == "r2")
    assert record["outcome"] == "interrupted"


async def test_malformed_rows_dropped(
    hass: HomeAssistant, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """Rows with a bad id, started_ms, outcome, estimated or cost are dropped with one warning each."""
    rows = [
        _row("", outcome="success"),  # empty id
        _row("a", started_ms="x"),  # non-int started_ms
        _row("b", outcome="weird"),  # unknown outcome
        _row("c", estimated="yes"),  # non-bool estimated
        _row("d", cost="free"),  # non-numeric cost
        _row("ok"),
    ]
    _seed(hass_storage, rows)
    store = RunHistoryStore(hass)
    with caplog.at_level(logging.WARNING, logger="custom_components.powerguesser.run_history"):
        await store.async_load()
    assert [r["id"] for r in store._records] == ["ok"]
    warnings = [r for r in caplog.records if "malformed learning-run" in r.getMessage()]
    assert len(warnings) == 5


async def test_bool_and_non_finite_rejected(
    hass: HomeAssistant, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """bool ints and a non-finite or bool cost are all rejected with one warning each."""
    rows = [
        _row("s", started_ms=True),
        _row("e", ended_ms=False),
        _row("c", candidates=True),
        _row("i", in_tokens=False),
        _row("o", out_tokens=True),
        _row("b", cost=True),
        _row("n", cost=float("nan")),
        _row("f", cost=float("inf")),
        _row("ok"),
    ]
    _seed(hass_storage, rows)
    store = RunHistoryStore(hass)
    with caplog.at_level(logging.WARNING, logger="custom_components.powerguesser.run_history"):
        await store.async_load()
    assert [r["id"] for r in store._records] == ["ok"]
    warnings = [r for r in caplog.records if "malformed learning-run" in r.getMessage()]
    assert len(warnings) == 8


async def test_unhashable_outcome_row_is_dropped_not_crashing(
    hass: HomeAssistant, hass_storage: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    """A list/dict outcome is dropped as malformed, never raising TypeError (review OpenCode LOW round 2 L111).

    ``outcome not in _VALID_OUTCOMES`` raises TypeError for an unhashable value, which
    would abort setup instead of dropping the corrupt row as ``_valid_record`` promises.
    """
    rows = [
        _row("l", outcome=["success"]),  # unhashable list outcome
        _row("d", outcome={"a": 1}),  # unhashable dict outcome
        _row("ok"),
    ]
    _seed(hass_storage, rows)
    store = RunHistoryStore(hass)
    with caplog.at_level(
        logging.WARNING, logger="custom_components.powerguesser.run_history"
    ):
        await store.async_load()
    assert [r["id"] for r in store._records] == ["ok"]
    warnings = [r for r in caplog.records if "malformed learning-run" in r.getMessage()]
    assert len(warnings) == 2


async def test_dropped_malformed_row_is_persisted_clean(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A dropped malformed row is written back, so the next start does not drop it again (review OpenCode LOW)."""
    _seed(hass_storage, [_row("bad", outcome="weird"), _row("ok")])
    store = RunHistoryStore(hass)
    saves = _spy_saves(store)

    await store.async_load()
    assert [r["id"] for r in store._records] == ["ok"]
    assert len(saves) == 1, "the cleaned Store is saved once"
    persisted = hass_storage[RUN_HISTORY_STORE_KEY]["data"]["runs"]
    assert [r["id"] for r in persisted] == ["ok"]

    # The now-clean Store writes nothing on the next load.
    await store.async_load()
    assert len(saves) == 1


async def test_trimmed_ring_is_persisted_clean(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A ring longer than RUN_HISTORY_MAX is trimmed in memory and persisted (review OpenCode LOW)."""
    rows = [_row(f"r{i}", started_ms=1000 + i) for i in range(RUN_HISTORY_MAX + 1)]
    _seed(hass_storage, rows)
    store = RunHistoryStore(hass)
    saves = _spy_saves(store)

    await store.async_load()
    assert len(store._records) == RUN_HISTORY_MAX
    assert len(saves) == 1, "the trimmed Store is saved once"
    persisted = hass_storage[RUN_HISTORY_STORE_KEY]["data"]["runs"]
    assert len(persisted) == RUN_HISTORY_MAX
    assert "r0" not in [r["id"] for r in persisted]

    # Idempotent: a second load of the trimmed Store writes nothing.
    await store.async_load()
    assert len(saves) == 1


async def test_absent_store_is_empty(hass: HomeAssistant) -> None:
    """No Store data loads as an empty history and writes nothing."""
    store = RunHistoryStore(hass)
    saves = _spy_saves(store)
    loaded = await store.async_load()
    assert loaded == []
    assert store.finished_runs() == ()
    assert saves == []


async def test_same_start_ms_stays_two_records(hass: HomeAssistant) -> None:
    """Two records with the same started_ms stay two; finishing one leaves the other."""
    store = RunHistoryStore(hass)
    await store.async_load()
    await store.async_record_start("a", "panel", 1000)
    await store.async_record_start("b", "panel", 1000)
    assert len(store._records) == 2

    await store.async_finish(
        "a",
        outcome="success",
        ended_ms=1500,
        candidates=1,
        in_tokens=1,
        out_tokens=1,
        estimated=False,
        cost=None,
    )
    by_id = {r["id"]: r for r in store._records}
    assert by_id["a"]["outcome"] == "success"
    assert by_id["b"]["outcome"] == "running"
    assert by_id["b"]["ended_ms"] is None


async def test_order_newest_first_with_ties(hass: HomeAssistant) -> None:
    """finished_runs orders by started_ms desc; equal starts keep the later record first."""
    store = RunHistoryStore(hass)
    await store.async_load()
    await store.async_record_start("r1", "panel", 1000)
    await store.async_record_start("r2", "panel", 1000)
    await store.async_record_start("r3", "panel", 2000)
    for rid in ("r1", "r2", "r3"):
        await store.async_finish(
            rid,
            outcome="success",
            ended_ms=3000,
            candidates=1,
            in_tokens=1,
            out_tokens=1,
            estimated=False,
            cost=None,
        )
    order = [r["id"] for r in store.finished_runs()]
    assert order == ["r3", "r2", "r1"]
    assert [r["id"] for r in store.finished_runs()] == order


async def test_finish_twice_keeps_one_record(hass: HomeAssistant) -> None:
    """Finishing the same id twice keeps one record with the second outcome."""
    store = RunHistoryStore(hass)
    await store.async_load()
    await store.async_record_start("r1", "panel", 1000)
    await store.async_finish(
        "r1",
        outcome="failed",
        ended_ms=1100,
        candidates=None,
        in_tokens=0,
        out_tokens=0,
        estimated=False,
        cost=None,
    )
    await store.async_finish(
        "r1",
        outcome="success",
        ended_ms=1200,
        candidates=2,
        in_tokens=5,
        out_tokens=6,
        estimated=False,
        cost=None,
    )
    records = [r for r in store._records if r["id"] == "r1"]
    assert len(records) == 1
    assert records[0]["outcome"] == "success"
    assert records[0]["ended_ms"] == 1200


async def test_overlapping_saves_keep_both(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """A start recorded while the finish save is still awaited persists both records."""
    store = RunHistoryStore(hass)
    await store.async_load()
    await store.async_record_start("a", "panel", 1000)

    finish_gate = asyncio.Event()
    start_gate = asyncio.Event()
    original = store._store.async_save
    counter = {"n": 0}

    async def _gated(data: Any) -> Any:
        counter["n"] += 1
        if counter["n"] == 1:
            await finish_gate.wait()
        elif counter["n"] == 2:
            await start_gate.wait()
        return await original(data)

    store._store.async_save = _gated  # type: ignore[method-assign]

    finish_task = asyncio.ensure_future(
        store.async_finish(
            "a",
            outcome="success",
            ended_ms=2000,
            candidates=1,
            in_tokens=1,
            out_tokens=1,
            estimated=False,
            cost=None,
        )
    )
    await asyncio.sleep(0)
    start_task = asyncio.ensure_future(store.async_record_start("b", "panel", 3000))
    await asyncio.sleep(0)

    # The copy-on-write tuple already holds both records.
    assert {r["id"] for r in store._records} == {"a", "b"}

    finish_gate.set()
    await finish_task
    start_gate.set()
    await start_task

    runs = hass_storage[RUN_HISTORY_STORE_KEY]["data"]["runs"]
    assert {r["id"] for r in runs} == {"a", "b"}


async def test_remove_entry_removes_store(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Removing the config entry deletes the learning_runs Store (D-06)."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await entry.runtime_data.run_history.async_record_start("r1", "panel", 1000)
    assert RUN_HISTORY_STORE_KEY in hass_storage

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert RUN_HISTORY_STORE_KEY not in hass_storage
