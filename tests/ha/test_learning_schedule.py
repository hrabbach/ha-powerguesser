"""Tests for PowerGuesser opt-in weekly learning schedule."""

from datetime import datetime, timedelta
import json
from typing import Any

import pytest
from homeassistant.core import HomeAssistant
import homeassistant.util.dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.powerguesser.const import (
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    DEFAULT_SCHEDULE,
)
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    mock_llm,
)
from tests.fixtures.learning.fake_llm import chat_completion


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def _setup_ready_supervisor(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    days: int = 22,
) -> Any:
    from tests.fixtures.learning.synth import SynthSpec

    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    spec = SynthSpec(days=days, oven=True)
    await async_fill_synth_buffer(hass, entry, spec=spec)
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


def _make_proposal(devices: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "analysis": "Test proposal.",
        "schema_version": 1,
        "devices": devices,
        "rejected_clusters": [],
        "merge_suggestions": [],
    }


def _make_device(ref: str, cluster: str) -> dict[str, Any]:
    return {
        "ref": ref,
        "label": f"Device {ref}",
        "category": "unknown",
        "tracker_kind": "switched",
        "member_clusters": [cluster],
        "states": [
            {
                "name": "on",
                "cluster_ref": cluster,
                "role": "main",
            }
        ],
        "phase_hint": "single",
        "confidence": "medium",
        "rationale": f"Device for {cluster}.",
        "ambiguous_with": [],
        "reference_plug": "",
    }


async def test_schedule_off_by_default(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    freezer: Any,
) -> None:
    """With default options, firing time changes over a full week never starts a run."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    if supervisor._unsub_refresh:
        supervisor._unsub_refresh()
        supervisor._unsub_refresh = None

    assert entry.options.get(CONF_SCHEDULE, DEFAULT_SCHEDULE) == "off"

    prop = _make_proposal([_make_device("d1", "c01")])
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 200, "json": chat_completion(json.dumps(prop))},
    )

    now = dt_util.now()
    for day in range(7):
        for hour in (2, 8, 14, 20):
            target = (now + timedelta(days=day)).replace(hour=hour, minute=30, second=0)
            freezer.move_to(target)
            async_fire_time_changed(hass, target)
            await hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    assert supervisor.run_task is None


async def test_weekly_schedule_triggers_at_configured_weekday_and_time(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Schedule weekly on Tuesday 02:30 triggers on Tuesday 02:30 and not on Monday or Wednesday."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    if supervisor._unsub_refresh:
        supervisor._unsub_refresh()
        supervisor._unsub_refresh = None

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    prop = _make_proposal([_make_device("d1", "c01")])
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 200, "json": chat_completion(json.dumps(prop))},
    )

    now = dt_util.now()
    days_to_monday = (0 - now.weekday()) % 7 or 7  # never today: the slot may already be past
    monday = (now + timedelta(days=days_to_monday)).replace(hour=0, minute=0, second=0, microsecond=0)
    freezer.move_to(monday)
    async_fire_time_changed(hass, monday)
    await hass.async_block_till_done()

    # 1. Monday 02:30:00 -> no run
    mon_230 = monday.replace(hour=2, minute=30, second=0)
    freezer.move_to(mon_230)
    async_fire_time_changed(hass, mon_230)
    await hass.async_block_till_done()
    assert supervisor.run_task is None
    assert aioclient_mock.call_count == 0

    # 2. Tuesday 02:30:00 -> run triggers
    tue_230 = monday + timedelta(days=1, hours=2, minutes=30)
    freezer.move_to(tue_230)
    async_fire_time_changed(hass, tue_230)
    await hass.async_block_till_done(wait_background_tasks=True)

    # Assert the trigger, not an exact HTTP total: since Plan 05 a run may make a
    # second call for the masked shadow pass (present or skipped depending on
    # usable days), so the count is 1 or 2 here.
    after_tue = aioclient_mock.call_count
    assert after_tue >= 1
    assert supervisor.coordinator.data["status"] == "idle"

    # 3. Wednesday 02:30:00 -> no run
    wed_230 = monday + timedelta(days=2, hours=2, minutes=30)
    freezer.move_to(wed_230)
    async_fire_time_changed(hass, wed_230)
    await hass.async_block_till_done()
    # Still no new call
    assert aioclient_mock.call_count == after_tue


async def test_schedule_rearms_on_time_change_and_removes_on_off(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Changing time re-arms the schedule; switching to off removes the schedule."""
    monkeypatch.setattr("custom_components.powerguesser.learning.MAX_REFINE_ROUNDS", 0)
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    if supervisor._unsub_refresh:
        supervisor._unsub_refresh()
        supervisor._unsub_refresh = None

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    prop = _make_proposal([_make_device("d1", "c01")])
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 200, "json": chat_completion(json.dumps(prop))},
    )

    # Change time to 04:15:00
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "04:15:00",
        },
    )
    await hass.async_block_till_done()

    now = dt_util.now()
    days_to_tue = (1 - now.weekday()) % 7 or 7  # never today: the slot may already be past
    tue = (now + timedelta(days=days_to_tue)).replace(hour=0, minute=0, second=0, microsecond=0)

    # Old time 02:30:00 does not trigger
    tue_230 = tue.replace(hour=2, minute=30)
    freezer.move_to(tue_230)
    async_fire_time_changed(hass, tue_230)
    await hass.async_block_till_done()
    assert supervisor.run_task is None

    # New time 04:15:00 triggers
    tue_415 = tue.replace(hour=4, minute=15)
    freezer.move_to(tue_415)
    async_fire_time_changed(hass, tue_415)
    await hass.async_block_till_done(wait_background_tasks=True)
    # Assert the trigger, not an exact HTTP total: a run may also make a masked
    # shadow-pass call (Plan 05), so the count is 1 or 2 here.
    after = aioclient_mock.call_count
    assert after >= 1
    assert supervisor.coordinator.data["status"] == "idle"

    # Switch to off
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "off",
        },
    )
    await hass.async_block_till_done()

    # Next Tuesday at 04:15 does not trigger
    next_tue_415 = tue_415 + timedelta(days=7)
    freezer.move_to(next_tue_415)
    async_fire_time_changed(hass, next_tue_415)
    await hass.async_block_till_done()
    # No new call
    assert aioclient_mock.call_count == after


async def test_schedule_skips_when_blocked_or_capped(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    freezer: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A scheduled trigger while learning is blocked or capped sends nothing and leaves status unchanged."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    if supervisor._unsub_refresh:
        supervisor._unsub_refresh()
        supervisor._unsub_refresh = None

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    prop = _make_proposal([_make_device("d1", "c01")])
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 200, "json": chat_completion(json.dumps(prop))},
    )

    now = dt_util.now()
    days_to_tue = (1 - now.weekday()) % 7 or 7  # never today: the slot may already be past
    tue_230 = (now + timedelta(days=days_to_tue)).replace(hour=2, minute=30, second=0, microsecond=0)

    # Set status to capped
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "capped"
    c_data["last_error"] = "cap_reached: month_input"
    supervisor.coordinator.data = c_data

    freezer.move_to(tue_230)
    async_fire_time_changed(hass, tue_230)
    await hass.async_block_till_done()

    # Did not send request
    assert aioclient_mock.call_count == 0
    assert supervisor.coordinator.data["status"] == "capped"
    assert supervisor.run_task is None
    # No error logged
    assert not any(r.levelname == "ERROR" for r in caplog.records)


async def test_run_cap_does_not_suppress_schedule_or_settings(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    inprocess_worker: object,
    freezer: Any,
) -> None:
    """A per-run cap is not sticky: the next weekly slot runs, and a settings change clears it (WR-01)."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    if supervisor._unsub_refresh:
        supervisor._unsub_refresh()
        supervisor._unsub_refresh = None

    # A settings change clears a run-cap "capped" and re-evaluates the gates
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "capped"
    c_data["last_error"] = "cap_reached: run_input"
    supervisor.coordinator.data = c_data
    await supervisor.async_settings_changed()
    assert supervisor.coordinator.data["status"] == "idle"
    assert supervisor.coordinator.data["last_error"] is None

    # A month cap stays capped across a settings change
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "capped"
    c_data["last_error"] = "cap_reached: month_input"
    supervisor.coordinator.data = c_data
    await supervisor.async_settings_changed()
    assert supervisor.coordinator.data["status"] == "capped"

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    prop = _make_proposal([_make_device("d1", "c01")])
    mock_llm(
        aioclient_mock,
        "http://llm.test/v1",
        lambda _r: {"status": 200, "json": chat_completion(json.dumps(prop))},
    )

    # The options update above re-ran the gates; force the run-cap state again
    c_data = dict(supervisor.coordinator.data)
    c_data["status"] = "capped"
    c_data["last_error"] = "cap_reached: run_output"
    supervisor.coordinator.data = c_data

    now = dt_util.now()
    days_to_monday = (0 - now.weekday()) % 7 or 7  # never today: the slot may already be past
    monday = (now + timedelta(days=days_to_monday)).replace(hour=0, minute=0, second=0, microsecond=0)
    freezer.move_to(monday)
    async_fire_time_changed(hass, monday)
    await hass.async_block_till_done()
    assert supervisor.run_task is None

    calls_before = aioclient_mock.call_count
    tue_230 = monday + timedelta(days=1, hours=2, minutes=30)
    freezer.move_to(tue_230)
    async_fire_time_changed(hass, tue_230)
    await hass.async_block_till_done(wait_background_tasks=True)

    # 04-12 (T-04-25) releases the background slot in the run finale, so
    # run_task is None again by the time the run finishes; the WR-01 contract
    # — the weekly slot starts a run despite the per-run cap — is proven by
    # the fresh LLM request.
    assert aioclient_mock.call_count > calls_before


async def test_schedule_skips_when_run_is_active(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    aioclient_mock: object,
    freezer: Any,
) -> None:
    """A scheduled trigger while a run is active does not start another run."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    if supervisor._unsub_refresh:
        supervisor._unsub_refresh()
        supervisor._unsub_refresh = None

    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "tue",
            CONF_SCHEDULE_TIME: "02:30:00",
        },
    )
    await hass.async_block_till_done()

    import asyncio
    hang_future: asyncio.Future[None] = asyncio.Future()

    async def _hanging_run(_trigger: str) -> None:
        await hang_future

    fake_task = entry.async_create_background_task(hass, _hanging_run("active"), "fake_task")
    supervisor.run_task = fake_task

    now = dt_util.now()
    days_to_tue = (1 - now.weekday()) % 7 or 7  # never today: the slot may already be past
    tue_230 = (now + timedelta(days=days_to_tue)).replace(hour=2, minute=30, second=0, microsecond=0)

    freezer.move_to(tue_230)
    async_fire_time_changed(hass, tue_230)
    await hass.async_block_till_done()

    assert supervisor.run_task is fake_task
    hang_future.set_result(None)
    await fake_task


async def test_options_save_with_phase_change_still_rearms_schedule(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
) -> None:
    """An options save that changes phases and the schedule rebuilds and re-arms (WR-10)."""
    from unittest.mock import patch

    from custom_components.powerguesser.const import CONF_PHASE_L1

    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    assert supervisor._unsub_schedule is None
    async_set_power(hass, "sensor.l1_power", 500)

    with patch.object(
        entry.runtime_data, "async_request_rebuild", wraps=entry.runtime_data.async_request_rebuild
    ) as rebuild:
        hass.config_entries.async_update_entry(
            entry,
            options={
                **entry.options,
                CONF_PHASE_L1: "sensor.l1_power",
                CONF_SCHEDULE: "weekly",
                CONF_SCHEDULE_WEEKDAY: "tue",
                CONF_SCHEDULE_TIME: "02:30:00",
            },
        )
        await hass.async_block_till_done()

    assert rebuild.call_count == 1
    assert supervisor._unsub_schedule is not None


# --- TRAIN-07: the next scheduled run instant, in HA local time (Plan 20-07, Task 1) ---

from custom_components.powerguesser import learning as learning_mod  # noqa: E402


def _weekly(wday: str, time_str: str) -> dict[str, Any]:
    return {
        CONF_SCHEDULE: "weekly",
        CONF_SCHEDULE_WEEKDAY: wday,
        CONF_SCHEDULE_TIME: time_str,
    }


def _ms(*parts: int) -> int:
    """Millisecond epoch of a UTC datetime built from (y, m, d, h, mi, s)."""
    y, mo, d, h, mi, s = parts
    return int(datetime(y, mo, d, h, mi, s, tzinfo=dt_util.UTC).timestamp() * 1000)


async def test_next_run_off(hass: HomeAssistant) -> None:
    """The schedule option off (or absent) gives no next instant."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 7, 12, 0, tzinfo=dt_util.UTC)  # a Sunday
    assert learning_mod.next_scheduled_run_ms({CONF_SCHEDULE: "off"}, now) is None
    assert learning_mod.next_scheduled_run_ms({}, now) is None


async def test_next_run_later_today(hass: HomeAssistant) -> None:
    """The slot is later today: the next instant is today at the configured time."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 7, 2, 59, 0, tzinfo=dt_util.UTC)  # Sunday 02:59
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "03:00:00"), now) == _ms(
        2026, 6, 7, 3, 0, 0
    )


async def test_next_run_exactly_now(hass: HomeAssistant) -> None:
    """At exactly the configured instant the answer is strictly after now (next week)."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 7, 3, 0, 0, tzinfo=dt_util.UTC)  # Sunday 03:00:00.000
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "03:00:00"), now) == _ms(
        2026, 6, 14, 3, 0, 0
    )


async def test_next_run_subsecond_past_slot(hass: HomeAssistant) -> None:
    """A now 500 ms past the slot answers next week, never an instant 500 ms in the past."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 7, 3, 0, 0, 500_000, tzinfo=dt_util.UTC)
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "03:00:00"), now) == _ms(
        2026, 6, 14, 3, 0, 0
    )


async def test_next_run_earlier_today(hass: HomeAssistant) -> None:
    """A slot earlier today has passed: the answer is next week."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 7, 3, 1, 0, tzinfo=dt_util.UTC)  # Sunday 03:01
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "03:00:00"), now) == _ms(
        2026, 6, 14, 3, 0, 0
    )


async def test_next_run_other_weekday(hass: HomeAssistant) -> None:
    """A different target weekday answers the coming weekday, not today."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 6, 12, 0, tzinfo=dt_util.UTC)  # Saturday 12:00
    assert learning_mod.next_scheduled_run_ms(_weekly("wed", "03:00:00"), now) == _ms(
        2026, 6, 10, 3, 0, 0
    )


async def test_next_run_midnight_edge(hass: HomeAssistant) -> None:
    """A 00:00:00 slot one second after now resolves to that midnight, not a week later."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 6, 23, 59, 59, tzinfo=dt_util.UTC)  # Saturday 23:59:59
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "00:00:00"), now) == _ms(
        2026, 6, 7, 0, 0, 0
    )


async def test_next_run_local_not_utc(hass: HomeAssistant) -> None:
    """The hour and weekday are evaluated in the HA time zone, never in UTC."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    now = datetime(2026, 1, 10, 23, 30, tzinfo=dt_util.UTC)  # Sunday 00:30 local
    # This Sunday 03:00 local (01:00 UTC), not the Sunday after (the UTC weekday is Saturday).
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "03:00:00"), now) == _ms(
        2026, 1, 11, 2, 0, 0
    )


async def test_next_run_dst_gap(hass: HomeAssistant) -> None:
    """A spring-forward gap skips the missing local time to the next matching weekday."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    now = datetime(2026, 3, 28, 11, 0, tzinfo=dt_util.UTC)  # Saturday 12:00 CET
    # 2026-03-29 has no 02:30 local: the tracker's next match falls on Monday, so
    # the following Sunday 02:30 CEST is the answer.
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "02:30:00"), now) == _ms(
        2026, 4, 5, 0, 30, 0
    )


async def test_next_run_dst_repeat(hass: HomeAssistant) -> None:
    """A fall-back repeat resolves to its first occurrence (fold 0), as the tracker does."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    now = datetime(2026, 10, 24, 10, 0, tzinfo=dt_util.UTC)  # Saturday 12:00 CEST
    got = learning_mod.next_scheduled_run_ms(_weekly("sun", "02:30:00"), now)
    assert got == _ms(2026, 10, 25, 0, 30, 0)  # 02:30 CEST (fold 0)
    assert got != _ms(2026, 10, 25, 1, 30, 0)  # not the second, CET occurrence


async def test_unknown_weekday_falls_back_to_monday(hass: HomeAssistant) -> None:
    """An unknown weekday option falls back to Monday, exactly as _async_on_schedule does."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 6, 12, 0, tzinfo=dt_util.UTC)  # Saturday 12:00
    assert learning_mod.next_scheduled_run_ms(_weekly("xyz", "03:00:00"), now) == _ms(
        2026, 6, 8, 3, 0, 0
    )


async def test_next_run_malformed_time_is_none(hass: HomeAssistant) -> None:
    """An out-of-range schedule_time answers None instead of raising on every poll."""
    await hass.config.async_set_time_zone("UTC")
    now = datetime(2026, 6, 7, 2, 0, tzinfo=dt_util.UTC)  # Sunday 02:00
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "25:00:00"), now) is None
    assert learning_mod.next_scheduled_run_ms(_weekly("sun", "03:61:00"), now) is None


async def test_next_run_cached_until_due(
    hass: HomeAssistant,
    energy_manager: object,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The next-run instant is cached per key until it has passed, then recomputed."""
    await hass.config.async_set_time_zone("UTC")
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)
    supervisor = entry.runtime_data.learning
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_SCHEDULE: "weekly",
            CONF_SCHEDULE_WEEKDAY: "sun",
            CONF_SCHEDULE_TIME: "03:00:00",
        },
    )
    await hass.async_block_till_done()

    calls = {"n": 0}
    real = learning_mod.next_scheduled_run_ms

    def _counting(options: Any, now: Any) -> Any:
        calls["n"] += 1
        return real(options, now)

    monkeypatch.setattr(learning_mod, "next_scheduled_run_ms", _counting)

    now = datetime(2026, 6, 7, 2, 0, tzinfo=dt_util.UTC)
    first = supervisor.next_run_ms(now)
    again = supervisor.next_run_ms(now)
    assert calls["n"] == 1, "a read before the due instant must reuse the cache"
    assert first == again == _ms(2026, 6, 7, 3, 0, 0)

    # Once the cached instant has passed, it recomputes.
    after = supervisor.next_run_ms(datetime(2026, 6, 7, 4, 0, tzinfo=dt_util.UTC))
    assert calls["n"] == 2
    assert after == _ms(2026, 6, 14, 3, 0, 0)

    # An options change recomputes.
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_SCHEDULE_TIME: "04:00:00"},
    )
    await hass.async_block_till_done()
    changed = supervisor.next_run_ms(datetime(2026, 6, 7, 4, 30, tzinfo=dt_util.UTC))
    assert calls["n"] == 3
    assert changed == _ms(2026, 6, 14, 4, 0, 0)

    # A time-zone change recomputes.
    await hass.config.async_set_time_zone("Europe/Berlin")
    tz_changed = supervisor.next_run_ms(datetime(2026, 6, 7, 4, 30, tzinfo=dt_util.UTC))
    assert calls["n"] == 4
    assert isinstance(tz_changed, int)
