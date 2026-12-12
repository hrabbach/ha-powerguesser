"""The weekly upload schedule: a fixed random slot, a niced build, one upload (Phase 17, Plan 17-08).

With the upload consent given and the separate weekly checkbox on, a per-install slot
(``1970-01-05T00:00:00Z`` + k weeks + the consent's random offset) arms one point-in-time
listener. When it fires the tick builds the bundle through the share manager's own niced,
single-flight worker stage, waits for it and posts the new file; the stored status shows
the outcome and the next slot. Every test asserts ``aioclient_mock.call_count``.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant, async_noop
import homeassistant.util.dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.powerguesser import share as share_module, share_upload
from custom_components.powerguesser.const import (
    BUFFER_DIR,
    CONF_SHARE_WINDOW,
    DEFAULT_UPLOAD_ENDPOINT,
    EXPORT_DIR,
    SHARE_UPLOAD_STORE_KEY,
    UPLOAD_WEEK_S,
)
from custom_components.powerguesser.learning import LearningSupervisor
from tests.ha.share_helpers import (
    async_build_bundle,
    async_give_upload_consent,
    async_setup_share,
    ws_send,
)

WEEK = timedelta(seconds=UPLOAD_WEEK_S)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _rig(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    *,
    consent: bool = True,
) -> SimpleNamespace:
    """Load the entry, open a websocket and (by default) give the upload consent."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    if consent:
        await async_give_upload_consent(hass, ws)
    return SimpleNamespace(
        entry=entry, ws=ws, manager=entry.runtime_data.share_upload, hass=hass
    )


async def _schedule(ws: Any, enabled: bool) -> dict[str, Any]:
    return await ws_send(ws, {"type": "powerguesser/share/upload_schedule", "enabled": enabled})


async def _schedule_ok(ws: Any, enabled: bool) -> dict[str, Any]:
    answer = await _schedule(ws, enabled)
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]


def _status(rig: SimpleNamespace) -> dict[str, Any]:
    status = rig.manager._store.status
    assert status is not None
    return dict(status)


def _consent(rig: SimpleNamespace) -> dict[str, Any]:
    consent = rig.manager._store.consent
    assert consent is not None
    return dict(consent)


def _next_at(rig: SimpleNamespace) -> datetime | None:
    value = _status(rig)["next_upload_at"]
    return None if value is None else dt_util.parse_datetime(value)


async def _fire(hass: HomeAssistant, freezer: Any, when: datetime) -> None:
    """Move the frozen clock to ``when`` and fire the timers that are due."""
    freezer.move_to(when)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def _settle(rig: SimpleNamespace) -> None:
    """Wait for the tick (build, then upload) to finish."""
    await rig.manager.async_wait_upload()
    await rig.hass.async_block_till_done()


# ---------------------------------------------------------------------------
# next_slot: pure
# ---------------------------------------------------------------------------


def test_epoch_monday_is_a_monday_at_midnight_utc() -> None:
    """The slot grid is anchored on 1970-01-05T00:00:00Z, the first Monday of the epoch."""
    assert share_upload.EPOCH_MONDAY == datetime(1970, 1, 5, tzinfo=UTC)
    assert share_upload.EPOCH_MONDAY.weekday() == 0


def test_next_slot_offset_zero() -> None:
    """With offset 0 the slot is the next Monday 00:00 UTC strictly after now."""
    now = share_upload.EPOCH_MONDAY + 3 * WEEK + timedelta(seconds=1)
    assert share_upload.next_slot(0, now) == share_upload.EPOCH_MONDAY + 4 * WEEK


def test_next_slot_offset_last_second_of_the_week() -> None:
    """The largest offset (604799) lands on the last second before the next Monday."""
    now = share_upload.EPOCH_MONDAY + 3 * WEEK + timedelta(seconds=100)
    assert share_upload.next_slot(UPLOAD_WEEK_S - 1, now) == share_upload.EPOCH_MONDAY + 3 * WEEK + timedelta(
        seconds=UPLOAD_WEEK_S - 1
    )


def test_next_slot_now_exactly_on_a_slot_is_the_following_one() -> None:
    """The slot is strictly after now: standing on a slot gives the next week's."""
    on_slot = share_upload.EPOCH_MONDAY + 2 * WEEK + timedelta(seconds=500)
    assert share_upload.next_slot(500, on_slot) == on_slot + WEEK


def test_next_slot_is_aware_utc_and_within_one_week() -> None:
    """Whatever now is, the result is timezone-aware, after now and at most a week away."""
    now = datetime(2026, 12, 9, 13, 14, 15, 123456, tzinfo=UTC)
    for offset in (0, 1, 3600, 302_400, UPLOAD_WEEK_S - 1):
        slot = share_upload.next_slot(offset, now)
        assert slot.tzinfo is not None and slot.utcoffset() == timedelta(0)
        assert now < slot <= now + WEEK
        assert (slot - share_upload.EPOCH_MONDAY).total_seconds() % UPLOAD_WEEK_S == offset


# ---------------------------------------------------------------------------
# The tracer: switch it on, the slot fires a niced build and an upload
# ---------------------------------------------------------------------------


async def test_schedule_tick_builds_and_uploads(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """Schedule on stores the first slot; at that time the tick builds, posts the new file (UPL-02)."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    rig = await _rig(hass, hass_ws_client, hass_storage, energy_manager, std_prefs)
    offset = _consent(rig)["offset_s"]
    assert 0 <= offset < UPLOAD_WEEK_S
    assert rig.manager._store.consent["schedule_allowed"] is False

    now = dt_util.utcnow()
    result = await _schedule_ok(rig.ws, True)
    first_slot = share_upload.next_slot(offset, now)
    assert _status(rig)["next_upload_at"] == first_slot.isoformat()
    assert _status(rig)["next_upload_at"].endswith("+00:00")
    assert _consent(rig)["schedule_allowed"] is True
    assert result["upload"]["consent"]["schedule"] is True
    assert result["upload"]["status"]["next_at_ms"] == int(first_slot.timestamp() * 1000)
    assert rig.manager._unsub is not None, "one point-in-time listener is armed"
    assert aioclient_mock.call_count == 0, "switching it on sends nothing"

    # No bundle exists yet: the tick must build one itself, in the worker.
    assert rig.manager.hub.share.latest_manifest() is None

    await _fire(rig.hass, freezer, first_slot + timedelta(seconds=1))
    await _settle(rig)

    manifest = rig.manager.hub.share.latest_manifest()
    assert manifest is not None, "the tick went through the share manager's build"
    build_id = str(manifest["build_id"])
    assert aioclient_mock.call_count == 1
    method, url, data, headers = aioclient_mock.mock_calls[0]
    assert method.lower() == "post"
    assert str(url) == DEFAULT_UPLOAD_ENDPOINT
    stored = Path(rig.hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}.json.gz")).read_bytes()
    assert data == stored
    assert headers["X-PG-Sha256"] == build_id

    status = _status(rig)
    assert status["last_outcome"] == "ok"
    assert status["last_code"] is None
    assert status["last_ok_sha"] == build_id
    assert status["failures"] == 0
    following = share_upload.next_slot(offset, dt_util.utcnow())
    assert following > first_slot
    assert status["next_upload_at"] == following.isoformat()
    assert rig.manager._unsub is not None, "the next slot is armed"
    assert rig.manager._tick_task is None


# ---------------------------------------------------------------------------
# Task 2: skip unchanged, busy slot, retries, deferrals, restart, pause, revoke, schedule off
# ---------------------------------------------------------------------------

STEP_TIMEOUT_S = 10


@pytest.fixture
async def rig(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> SimpleNamespace:
    """The loaded entry with the upload consent given and the endpoint answering 204."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    return await _rig(hass, hass_ws_client, hass_storage, energy_manager, std_prefs)


@pytest.fixture
async def bare_rig(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> SimpleNamespace:
    """The loaded entry with no upload consent."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    return await _rig(hass, hass_ws_client, hass_storage, energy_manager, std_prefs, consent=False)


async def _wait(event: asyncio.Event) -> None:
    async with asyncio.timeout(STEP_TIMEOUT_S):
        await event.wait()


def _refused_code(answer: dict[str, Any]) -> str:
    assert answer["success"] is True, answer
    assert answer["result"]["ok"] is False, answer
    return str(answer["result"]["refused"]["code"])


async def _state(ws: Any) -> dict[str, Any]:
    answer = await ws_send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


async def _schedule_on(rig: SimpleNamespace) -> datetime:
    """Switch the weekly upload on; return the first slot."""
    await _schedule_ok(rig.ws, True)
    slot = _next_at(rig)
    assert slot is not None
    return slot


async def _revoke(ws: Any) -> None:
    answer = await ws_send(ws, {"type": "powerguesser/share/upload_revoke"})
    assert answer["success"] and answer["result"]["ok"] is True, answer


def _gate_build_wait(rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> tuple[asyncio.Event, asyncio.Event]:
    """Hold the tick at its build wait: ``(reached, release)``; release lets the real wait run."""
    share_mgr = rig.manager.hub.share
    reached = asyncio.Event()
    release = asyncio.Event()
    real = share_mgr.async_wait_build

    async def gated() -> None:
        reached.set()
        await release.wait()
        await real()

    monkeypatch.setattr(share_mgr, "async_wait_build", gated)
    return reached, release


def _held_post(aioclient_mock: Any) -> tuple[asyncio.Event, asyncio.Event]:
    """Make the endpoint hold its answer: ``(in_flight, release)``."""
    in_flight = asyncio.Event()
    release = asyncio.Event()

    async def held(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        in_flight.set()
        await release.wait()
        return AiohttpClientMockResponse(method, url, status=204)

    aioclient_mock.clear_requests()
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, side_effect=held)
    return in_flight, release


async def _week_passes(rig: SimpleNamespace, freezer: Any, *, weeks: int = 1) -> None:
    await _fire(rig.hass, freezer, dt_util.utcnow() + weeks * WEEK + timedelta(hours=1))


async def test_consent_keeps_schedule_off(rig: SimpleNamespace, aioclient_mock: Any, freezer: Any) -> None:
    """Giving consent, and consenting again, never switches the weekly upload on (OQ-8, D-10)."""
    assert _consent(rig)["schedule_allowed"] is False
    assert _status(rig)["next_upload_at"] is None
    assert rig.manager._unsub is None

    await _schedule_on(rig)
    assert rig.manager._unsub is not None
    await async_give_upload_consent(rig.hass, rig.ws)
    assert _consent(rig)["schedule_allowed"] is False
    assert _status(rig)["next_upload_at"] is None
    assert rig.manager._unsub is None, "a re-consent cancels the old listener"

    await _week_passes(rig, freezer)
    await _settle(rig)
    assert aioclient_mock.call_count == 0


async def test_skip_unchanged(rig: SimpleNamespace, aioclient_mock: Any, freezer: Any) -> None:
    """A tick whose build equals the last uploaded SHA sends nothing and resets failures (D-19)."""
    slot = await _schedule_on(rig)
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _settle(rig)
    assert aioclient_mock.call_count == 1
    assert _status(rig)["last_outcome"] == "ok"
    first_sha = _status(rig)["last_ok_sha"]

    status = _status(rig)
    status["failures"] = 2
    rig.manager._store.set_memory(rig.manager._store.consent, status)
    second_slot = _next_at(rig)
    assert second_slot is not None and second_slot > slot

    await _fire(rig.hass, freezer, second_slot + timedelta(seconds=1))
    await _settle(rig)

    assert aioclient_mock.call_count == 1, "an unchanged profile is not sent again"
    after = _status(rig)
    assert after["last_outcome"] == "skipped_unchanged"
    assert after["last_code"] is None
    assert after["failures"] == 0
    assert after["last_ok_sha"] == first_sha
    third = _next_at(rig)
    assert third is not None and third > second_slot
    assert rig.manager._unsub is not None


async def test_busy_slot_defers_one_hour(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A busy worker defers the tick by exactly 1 h: no outcome, no failure, never queued (D-20)."""
    slot = await _schedule_on(rig)
    status = _status(rig)
    status["failures"] = 1
    rig.manager._store.set_memory(rig.manager._store.consent, status)

    learning = rig.manager.hub.learning
    fire_at = slot + timedelta(seconds=1)
    with monkeypatch.context() as mp:
        mp.setattr(learning, "_job_active", lambda: True)
        await _fire(rig.hass, freezer, fire_at)
        await _settle(rig)
        assert aioclient_mock.call_count == 0
        after = _status(rig)
        assert after["last_outcome"] is None, "a busy slot records no outcome"
        assert after["failures"] == 1, "a busy slot is not a failure"
        assert after["next_upload_at"] == (fire_at + timedelta(hours=1)).isoformat()
        assert rig.manager._unsub is not None
        assert rig.manager.hub.share.latest_manifest() is None, "no build was queued"

    # The deferred tick runs normally once the worker is free.
    await _fire(rig.hass, freezer, fire_at + timedelta(hours=1, seconds=1))
    await _settle(rig)
    assert aioclient_mock.call_count == 1
    assert _status(rig)["last_outcome"] == "ok"
    assert _status(rig)["failures"] == 0


async def test_empty_profile_skips_quietly(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With nothing to share the tick records nothing and moves to the next slot (D-20)."""
    slot = await _schedule_on(rig)
    offset = _consent(rig)["offset_s"]
    fire_at = slot + timedelta(seconds=1)
    monkeypatch.setattr(share_module.review_actions, "share_rows", lambda hub, visible: [])
    await _fire(rig.hass, freezer, fire_at)
    await _settle(rig)

    assert aioclient_mock.call_count == 0
    after = _status(rig)
    assert after["last_outcome"] is None
    assert after["failures"] == 0
    assert after["next_upload_at"] == share_upload.next_slot(offset, fire_at).isoformat()
    assert rig.manager._unsub is not None


async def test_failure_retries_after_24h(rig: SimpleNamespace, aioclient_mock: Any, freezer: Any) -> None:
    """A failed attempt is retried once a day and counts each time (D-20, OQ-5)."""
    aioclient_mock.clear_requests()
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=500)
    slot = await _schedule_on(rig)
    fire_at = slot + timedelta(seconds=1)
    await _fire(rig.hass, freezer, fire_at)
    await _settle(rig)

    assert aioclient_mock.call_count == 1
    status = _status(rig)
    assert status["last_outcome"] == "failed"
    assert status["last_code"] == "http_500"
    assert status["failures"] == 1
    assert status["next_upload_at"] == (fire_at + timedelta(hours=24)).isoformat()

    await _fire(rig.hass, freezer, fire_at + timedelta(hours=24, seconds=1))
    await _settle(rig)
    assert aioclient_mock.call_count == 2, "one attempt per cycle, the retry is the next day's"
    assert _status(rig)["failures"] == 2


@pytest.mark.parametrize(
    ("status", "retry_after", "expected_s"),
    [
        (429, "60", 3600),
        (503, "172800", 86400),
        (429, "7200", 7200),
        (503, None, 86400),
    ],
)
async def test_deferred_clamped(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    status: int,
    retry_after: str | None,
    expected_s: int,
) -> None:
    """429 and 503 defer by the clamped Retry-After (1 h to 24 h, default 24 h) and never count (OQ-5)."""
    aioclient_mock.clear_requests()
    headers = {"Retry-After": retry_after} if retry_after is not None else None
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=status, headers=headers)
    slot = await _schedule_on(rig)
    fire_at = slot + timedelta(seconds=1)
    await _fire(rig.hass, freezer, fire_at)
    await _settle(rig)

    assert aioclient_mock.call_count == 1
    after = _status(rig)
    assert after["last_outcome"] == "deferred"
    assert after["last_code"] == f"http_{status}"
    assert after["failures"] == 0
    assert after["next_upload_at"] == (fire_at + timedelta(seconds=expected_s)).isoformat()


async def test_past_due_runs_after_start(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stored past next time runs after start plus 60-300 s, never inline during setup (D-18, T-17-26)."""
    real = share_upload.secrets.randbelow
    monkeypatch.setattr(
        share_upload.secrets,
        "randbelow",
        lambda n: 99 if n == share_upload._STARTUP_DELAY_SPREAD_S else real(n),
    )
    slot = await _schedule_on(rig)
    freezer.move_to(slot + timedelta(hours=5))
    entry_id = rig.entry.entry_id

    await rig.hass.config_entries.async_reload(entry_id)
    await rig.hass.async_block_till_done()
    entry = rig.hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    manager = entry.runtime_data.share_upload
    assert manager is not rig.manager

    assert aioclient_mock.call_count == 0, "nothing runs during setup"
    assert manager._tick_task is None
    assert manager._unsub is not None, "the startup delay is held"

    started_at = dt_util.utcnow()
    await _fire(rig.hass, freezer, started_at + timedelta(seconds=158))
    assert manager._tick_task is None and aioclient_mock.call_count == 0, "60 + 99 s is not yet over"

    await _fire(rig.hass, freezer, started_at + timedelta(seconds=161))
    await manager.async_wait_upload()
    await rig.hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert manager._store.status["last_outcome"] == "ok"


async def test_startup_delay_range() -> None:
    """The past-due delay is drawn from 60 to 300 s inclusive."""
    assert share_upload._STARTUP_DELAY_MIN_S == 60
    assert share_upload._STARTUP_DELAY_MIN_S + share_upload._STARTUP_DELAY_SPREAD_S - 1 == 300


async def test_renewal_pauses_schedule(rig: SimpleNamespace, aioclient_mock: Any, freezer: Any) -> None:
    """Toggling the power-window option after consent pauses the schedule: no call, no next time (D-07)."""
    slot = await _schedule_on(rig)
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, CONF_SHARE_WINDOW: True}
    )
    await rig.hass.async_block_till_done()
    assert rig.manager._renewal() == ["scope"]

    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _settle(rig)

    assert aioclient_mock.call_count == 0
    assert rig.manager.hub.share.latest_manifest() is None, "a paused tick builds nothing"
    assert _status(rig)["next_upload_at"] is None
    assert _status(rig)["last_outcome"] is None
    assert rig.manager._unsub is None

    await _week_passes(rig, freezer)
    await _settle(rig)
    assert aioclient_mock.call_count == 0


async def test_schedule_rearms_when_renewal_clears(
    rig: SimpleNamespace, aioclient_mock: Any, freezer: Any
) -> None:
    """Reverting the option after a paused tick arms the next slot again, no HA restart needed (WR-01)."""
    slot = await _schedule_on(rig)
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, CONF_SHARE_WINDOW: True}
    )
    await rig.hass.async_block_till_done()
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _settle(rig)
    assert _status(rig)["next_upload_at"] is None
    assert rig.manager._unsub is None, "the paused tick armed nothing"
    assert aioclient_mock.call_count == 0

    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, CONF_SHARE_WINDOW: False}
    )
    await rig.hass.async_block_till_done()
    assert rig.manager._renewal() == []
    assert rig.manager._unsub is not None, "the cleared renewal re-armed the schedule"
    nxt = _next_at(rig)
    assert nxt is not None and nxt > dt_util.utcnow()

    await _fire(rig.hass, freezer, nxt + timedelta(seconds=1))
    await _settle(rig)
    assert aioclient_mock.call_count == 1, "the re-armed slot uploads"
    assert _status(rig)["last_outcome"] == "ok"


async def test_option_change_keeps_a_live_listener(
    rig: SimpleNamespace, freezer: Any
) -> None:
    """An option change with nothing to recover leaves the one armed listener alone (WR-01)."""
    slot = await _schedule_on(rig)
    handle = rig.manager._unsub
    assert handle is not None
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, "unrelated": 1}
    )
    await rig.hass.async_block_till_done()
    assert rig.manager._unsub is handle
    assert _next_at(rig) == slot


async def _dead_tick(rig: SimpleNamespace) -> None:
    """Park a tick task that already died with an exception, as a failed Store write leaves it."""

    async def boom() -> None:
        raise RuntimeError("store write failed")

    task = asyncio.ensure_future(boom())
    await asyncio.sleep(0)
    assert task.done() and task.exception() is not None
    rig.manager._tick_task = task


async def test_revoke_survives_a_dead_tick_task(
    rig: SimpleNamespace, hass_storage: dict[str, Any], aioclient_mock: Any
) -> None:
    """A tick task that died with an exception does not stop the revoke before its Store write (WR-04)."""
    await _schedule_on(rig)
    await _dead_tick(rig)

    await _revoke(rig.ws)

    assert rig.manager._store.consent is None
    assert rig.manager._tick_task is None
    assert hass_storage[SHARE_UPLOAD_STORE_KEY]["data"] == {"consent": None, "status": None}, (
        "the withdrawal reached the disk"
    )
    assert aioclient_mock.call_count == 0


async def test_schedule_off_survives_a_dead_tick_task(
    rig: SimpleNamespace, hass_storage: dict[str, Any]
) -> None:
    """Schedule off persists even when the awaited tick task had died with an exception (WR-04)."""
    await _schedule_on(rig)
    await _dead_tick(rig)

    await _schedule_ok(rig.ws, False)

    stored = hass_storage[SHARE_UPLOAD_STORE_KEY]["data"]
    assert stored["consent"]["schedule_allowed"] is False
    assert stored["status"]["next_upload_at"] is None
    assert rig.manager._unsub is None


async def test_revoke_persists_even_if_task_cleanup_raises(
    rig: SimpleNamespace, hass_storage: dict[str, Any]
) -> None:
    """Whatever the task cleanup does, revoke writes the Store in a finally (WR-04)."""
    await _schedule_on(rig)

    async def failing(*, manual: bool = True) -> None:
        raise RuntimeError("cleanup failed")

    rig.manager._async_cancel_tasks = failing
    try:
        with pytest.raises(RuntimeError):
            await rig.manager.async_revoke()
    finally:
        del rig.manager._async_cancel_tasks  # back to the class method for the teardown
    assert hass_storage[SHARE_UPLOAD_STORE_KEY]["data"] == {"consent": None, "status": None}


async def test_revoke_during_scheduled_build_sends_nothing(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A revoke while the scheduled build runs sends nothing and leaves no listener (D-22, T-17-25)."""
    slot = await _schedule_on(rig)
    reached, release = _gate_build_wait(rig, monkeypatch)
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _wait(reached)
    tick = rig.manager._tick_task
    assert tick is not None and not tick.done()

    await _revoke(rig.ws)
    assert tick.done(), "the revoke cancelled and awaited the tick"
    assert rig.manager._unsub is None
    release.set()
    await rig.manager.hub.share.async_wait_build()
    await rig.hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    assert rig.manager._store.consent is None and rig.manager._store.status is None
    assert not rig.manager.hub.share.job_running(), "the shielded build ended on its own"
    await _week_passes(rig, freezer)
    assert aioclient_mock.call_count == 0


async def test_schedule_off(rig: SimpleNamespace, aioclient_mock: Any, freezer: Any) -> None:
    """Turning the schedule off clears the next time, the failures and the listener (D-22)."""
    await _schedule_on(rig)
    status = _status(rig)
    status["failures"] = 2
    rig.manager._store.set_memory(rig.manager._store.consent, status)
    assert rig.manager._unsub is not None

    result = await _schedule_ok(rig.ws, False)
    assert result["upload"]["consent"]["schedule"] is False
    assert result["upload"]["status"]["next_at_ms"] is None
    assert _consent(rig)["schedule_allowed"] is False
    assert _status(rig)["next_upload_at"] is None
    assert _status(rig)["failures"] == 0
    assert rig.manager._unsub is None

    await _week_passes(rig, freezer)
    await _settle(rig)
    assert aioclient_mock.call_count == 0


async def test_schedule_refused_without_consent(bare_rig: SimpleNamespace, aioclient_mock: Any) -> None:
    """No consent: the schedule command is refused consent_required and nothing is stored."""
    assert _refused_code(await _schedule(bare_rig.ws, True)) == "consent_required"
    assert _refused_code(await _schedule(bare_rig.ws, False)) == "consent_required"
    assert bare_rig.manager._unsub is None
    assert aioclient_mock.call_count == 0


async def test_schedule_refused_during_renewal(rig: SimpleNamespace, aioclient_mock: Any) -> None:
    """A pending renewal refuses the schedule command consent_required (UI-SPEC S46)."""
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, CONF_SHARE_WINDOW: True}
    )
    await rig.hass.async_block_till_done()
    assert _refused_code(await _schedule(rig.ws, True)) == "consent_required"
    assert _consent(rig)["schedule_allowed"] is False
    assert aioclient_mock.call_count == 0


async def test_schedule_command_rejects_non_boolean(rig: SimpleNamespace) -> None:
    """Only a JSON boolean is accepted: 1 and "true" fail the schema."""
    for bad in (1, "true", None):
        answer = await ws_send(rig.ws, {"type": "powerguesser/share/upload_schedule", "enabled": bad})
        assert answer["success"] is False, answer
    assert _consent(rig)["schedule_allowed"] is False


async def test_schedule_off_during_scheduled_build_sends_nothing_and_stays_disarmed(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Switching off while the scheduled build runs sends nothing, arms nothing, writes nothing (review 8d880fc)."""
    slot = await _schedule_on(rig)
    reached, release = _gate_build_wait(rig, monkeypatch)
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _wait(reached)
    tick = rig.manager._tick_task
    assert tick is not None and not tick.done()
    before = _status(rig)

    await _schedule_ok(rig.ws, False)
    assert tick.done(), "turning it off cancelled and awaited the tick"
    release.set()
    await rig.manager.hub.share.async_wait_build()
    await rig.hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    after = _status(rig)
    assert after["next_upload_at"] is None
    assert after["last_outcome"] == before["last_outcome"] is None
    assert after["failures"] == 0
    assert rig.manager._unsub is None, "no listener is armed"
    assert rig.manager._tick_task is None
    assert not rig.manager.hub.share.job_running()

    await _week_passes(rig, freezer)
    await _settle(rig)
    assert aioclient_mock.call_count == 0


async def test_slot_during_manual_upload_defers(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    hass_client: Any,
    freezer: Any,
) -> None:
    """A slot that fires while a manual upload runs defers by 1 h: one POST in total (review 8d880fc)."""
    client = await hass_client()
    built = await async_build_bundle(rig.hass, rig.entry, client)
    in_flight, release = _held_post(aioclient_mock)
    slot = await _schedule_on(rig)

    started = await ws_send(
        rig.ws, {"type": "powerguesser/share/upload_now", "build_id": built["build_id"]}
    )
    assert started["result"]["ok"] is True, started
    await _wait(in_flight)
    assert aioclient_mock.call_count == 1

    fire_at = slot + timedelta(seconds=1)
    await _fire(rig.hass, freezer, fire_at)
    tick = rig.manager._tick_task
    if tick is not None:
        await tick
    assert aioclient_mock.call_count == 1, "no second request while the manual POST runs"
    mid = _status(rig)
    assert mid["last_outcome"] is None, "the deferred tick records no outcome"
    assert mid["failures"] == 0
    assert mid["next_upload_at"] == (fire_at + timedelta(hours=1)).isoformat()
    assert rig.manager._unsub is not None

    release.set()
    await rig.manager.async_wait_upload()
    await rig.hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    done = _status(rig)
    assert done["last_outcome"] == "ok", "the manual upload records its own outcome"
    assert done["last_ok_sha"] == built["build_id"]


async def test_manual_deferral_arms_the_stored_next_time(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    hass_client: Any,
    freezer: Any,
) -> None:
    """A manual 429 with the schedule on stores the retry time and arms a listener for it (WR-02)."""
    client = await hass_client()
    built = await async_build_bundle(rig.hass, rig.entry, client)
    await _schedule_on(rig)
    aioclient_mock.clear_requests()
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=429, headers={"Retry-After": "7200"})

    started = await ws_send(
        rig.ws, {"type": "powerguesser/share/upload_now", "build_id": built["build_id"]}
    )
    assert started["result"]["ok"] is True, started
    await _settle(rig)

    assert aioclient_mock.call_count == 1
    stored = _next_at(rig)
    assert stored == dt_util.utcnow() + timedelta(hours=2)
    assert rig.manager._unsub is not None, "the displayed next time has a listener behind it"

    aioclient_mock.clear_requests()
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    await _fire(rig.hass, freezer, stored + timedelta(seconds=1))
    await _settle(rig)
    assert aioclient_mock.call_count == 1, "the armed retry time ran the tick"
    assert _status(rig)["last_outcome"] in ("ok", "skipped_unchanged")


async def test_manual_refused_while_tick_runs(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """While the scheduled tick runs the job reads running and Upload now is refused upload_busy."""
    slot = await _schedule_on(rig)
    reached, release = _gate_build_wait(rig, monkeypatch)
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _wait(reached)

    state = await _state(rig.ws)
    assert state["upload"]["job"] == {"state": "running"}
    refused = await ws_send(
        rig.ws, {"type": "powerguesser/share/upload_now", "build_id": "a" * 64}
    )
    assert _refused_code(refused) == "upload_busy"
    assert aioclient_mock.call_count == 0

    release.set()
    await _settle(rig)
    assert aioclient_mock.call_count == 1
    assert _status(rig)["last_outcome"] == "ok"
    assert (await _state(rig.ws))["upload"]["job"] is None


async def test_unload_during_tick_records_nothing(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A reload while the tick awaits its build writes no status, posts nothing and re-arms (T-17-43)."""
    slot = await _schedule_on(rig)
    reached, release = _gate_build_wait(rig, monkeypatch)
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _wait(reached)
    entry_id = rig.entry.entry_id

    await rig.hass.config_entries.async_reload(entry_id)
    release.set()
    await rig.hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    entry = rig.hass.config_entries.async_get_entry(entry_id)
    assert entry is not None
    manager = entry.runtime_data.share_upload
    stored = manager._store.status
    assert stored is not None
    assert stored["last_outcome"] is None, "no bogus build_failed after the reload"
    assert stored["failures"] == 0
    assert stored["next_upload_at"] == slot.isoformat(), "the slot is still due"
    assert manager._unsub is not None, "the reloaded manager re-arms from the stored time"
    assert manager._tick_task is None


async def test_startup_handle_cancelled_before_ha_started(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """A revoke before HA has started cancels the startup handle: nothing runs after STARTED (review 8d880fc)."""
    slot = await _schedule_on(rig)
    freezer.move_to(slot + timedelta(hours=5))
    manager = rig.manager
    manager._cancel_unsub()
    rig.hass.set_state(CoreState.not_running)
    await manager._async_arm_from_store()
    assert manager._unsub is not None, "async_at_started's listen-once handle is held"
    assert manager._tick_task is None

    await _revoke(rig.ws)
    assert manager._unsub is None
    rig.hass.set_state(CoreState.running)
    rig.hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await rig.hass.async_block_till_done()
    await _fire(rig.hass, freezer, dt_util.utcnow() + timedelta(seconds=300))
    await _settle(rig)

    assert aioclient_mock.call_count == 0
    assert manager._store.consent is None
    assert manager._tick_task is None


async def test_startup_handle_cancelled_when_ha_running(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """With HA already running the delay handle, not async_at_started's no-op, is the held one (review 8d880fc)."""
    slot = await _schedule_on(rig)
    freezer.move_to(slot + timedelta(hours=5))
    manager = rig.manager
    manager._cancel_unsub()
    await manager._async_arm_from_store()
    assert manager._unsub is not None
    assert manager._unsub is not async_noop, "the no-op returned by async_at_started must not be held"

    await _revoke(rig.ws)
    assert manager._unsub is None
    await _fire(rig.hass, freezer, dt_util.utcnow() + timedelta(seconds=300))
    await _settle(rig)
    assert aioclient_mock.call_count == 0
    assert manager._tick_task is None


async def test_failed_build_not_uploaded(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    hass_client: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed scheduled rebuild records build_failed and never uploads the older file (review 8d880fc)."""
    client = await hass_client()
    await async_build_bundle(rig.hass, rig.entry, client)
    assert rig.manager.hub.share.latest_manifest() is not None

    async def broken(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        raise RuntimeError("worker crashed")

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", broken)
    slot = await _schedule_on(rig)
    fire_at = slot + timedelta(seconds=1)
    await _fire(rig.hass, freezer, fire_at)
    await _settle(rig)

    assert aioclient_mock.call_count == 0, "the older bundle is never sent in place of the new build"
    status = _status(rig)
    assert status["last_outcome"] == "failed"
    assert status["last_code"] == "build_failed"
    assert status["failures"] == 1
    assert status["next_upload_at"] == (fire_at + timedelta(hours=24)).isoformat()


@pytest.mark.parametrize(
    ("job_code", "recorded"),
    [("weird", "build_failed"), ("too_large", "too_large"), ("build_failed", "build_failed")],
)
async def test_failed_build_code_mapping(
    rig: SimpleNamespace,
    aioclient_mock: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
    job_code: str,
    recorded: str,
) -> None:
    """The job's code is recorded when it is build_failed or too_large, any other code is build_failed."""
    monkeypatch.setattr(
        rig.manager.hub.share,
        "last_job",
        lambda: {"state": "failed", "code": job_code},
    )
    slot = await _schedule_on(rig)
    await _fire(rig.hass, freezer, slot + timedelta(seconds=1))
    await _settle(rig)
    assert aioclient_mock.call_count == 0
    status = _status(rig)
    assert status["last_outcome"] == "failed"
    assert status["last_code"] == recorded
