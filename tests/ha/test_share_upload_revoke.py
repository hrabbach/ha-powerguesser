"""Withdrawing the upload consent: nothing is ever sent after it (Phase 17, Plan 17-04).

Revoke is one command. It removes the consent record, the sharing ID and the status
at once, cancels any upload task, and is saved before the command answers. After it
no new request starts (the consent is gone, the pre-POST re-check refuses), a request
already in flight is cancelled so it writes no status, and a config-entry reload (the
restart path) or a week of time travel makes none either. With sharing never enabled
nothing is ever sent. Every test asserts ``aioclient_mock.call_count``.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import pytest

from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.powerguesser import share_upload
from custom_components.powerguesser.const import (
    CONF_SHARE_WINDOW,
    DEFAULT_UPLOAD_ENDPOINT,
    SHARE_UPLOAD_STORE_KEY,
)
from tests.ha.share_helpers import (
    async_build_bundle,
    async_give_upload_consent,
    async_setup_share,
    ws_send,
)

STEP_TIMEOUT_S = 10


async def _state(ws: Any) -> dict[str, Any]:
    answer = await ws_send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


async def _upload_now(ws: Any, build_id: str) -> dict[str, Any]:
    return await ws_send(ws, {"type": "powerguesser/share/upload_now", "build_id": build_id})


async def _revoke(ws: Any) -> dict[str, Any]:
    answer = await ws_send(ws, {"type": "powerguesser/share/upload_revoke"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]


def _refused_code(answer: dict[str, Any]) -> str:
    assert answer["success"] is True, answer
    assert answer["result"]["ok"] is False, answer
    return answer["result"]["refused"]["code"]


def _stored(hass_storage: dict[str, Any]) -> dict[str, Any] | None:
    item = hass_storage.get(SHARE_UPLOAD_STORE_KEY)
    return None if item is None else item["data"]


def _donor_id(hass_storage: dict[str, Any]) -> str:
    stored = _stored(hass_storage)
    assert stored is not None and stored["consent"] is not None
    return str(stored["consent"]["donor_id"])


async def _wait(event: asyncio.Event) -> None:
    async with asyncio.timeout(STEP_TIMEOUT_S):
        await event.wait()


async def test_revoke_then_upload_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
) -> None:
    """After revoke the consent, the ID and the status are gone and Upload now is refused (UPL-03)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)

    await async_give_upload_consent(hass, ws)
    started = await _upload_now(ws, build_id)
    assert started["result"]["ok"] is True, started
    await entry.runtime_data.share_upload.async_wait_upload()
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 1
    assert (await _state(ws))["upload"]["status"]["last_outcome"] == "ok"

    result = await _revoke(ws)
    assert result["upload"]["consent"] is None
    assert result["upload"]["renewal"] == []
    assert result["upload"]["status"] is None
    assert result["upload"]["job"] is None
    assert _stored(hass_storage) == {"consent": None, "status": None}

    state = await _state(ws)
    assert state["upload"]["consent"] is None
    assert state["upload"]["renewal"] == []
    assert state["upload"]["status"] is None

    assert _refused_code(await _upload_now(ws, build_id)) == "consent_required"
    assert aioclient_mock.call_count == 1, "nothing is sent after the revoke"


async def test_revoke_is_idempotent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
) -> None:
    """Revoking with no consent answers the same empty state, never a refusal."""
    await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    first = await _revoke(ws)
    second = await _revoke(ws)
    assert first["upload"]["consent"] is None
    assert second["upload"]["consent"] is None
    assert second["upload"]["status"] is None
    assert aioclient_mock.call_count == 0


async def test_never_enabled_makes_no_request(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """With sharing never enabled a setup, a reload and a week of time make zero requests (SC4)."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    client = await hass_client()
    await async_build_bundle(hass, entry, client)
    assert SHARE_UPLOAD_STORE_KEY not in hass_storage

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    freezer.tick(timedelta(days=8))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    assert SHARE_UPLOAD_STORE_KEY not in hass_storage


async def test_revoke_survives_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> None:
    """A revoke holds across a config-entry reload and time travel past any former slot."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    await async_build_bundle(hass, entry, client)
    await async_give_upload_consent(hass, ws)
    await _revoke(ws)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry.entry_id)
    assert entry is not None
    freezer.tick(timedelta(days=8))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    stored = _stored(hass_storage)
    assert stored is not None and stored["consent"] is None
    assert entry.runtime_data.share_upload._store.consent is None


async def test_revoke_during_upload_sends_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A revoke between reading the file and posting sends nothing and records nothing."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    await async_give_upload_consent(hass, ws)

    reached = asyncio.Event()
    gate = asyncio.Event()
    real = hass.async_add_executor_job

    async def gated(func: Any, *args: Any) -> Any:
        if func is share_upload._read_bundle:
            reached.set()
            await gate.wait()
        return await real(func, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", gated)

    started = await _upload_now(ws, built["build_id"])
    assert started["result"]["ok"] is True, started
    await _wait(reached)

    await _revoke(ws)
    gate.set()
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    assert _stored(hass_storage) == {"consent": None, "status": None}
    assert entry.runtime_data.share_upload._store.status is None


async def test_post_recheck_refuses_when_consent_vanishes_before_the_post(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The synchronous pre-POST re-check refuses on drift: no request, nothing recorded, failures unchanged."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    await async_give_upload_consent(hass, ws)
    manager = entry.runtime_data.share_upload
    before = dict(manager._store.status)

    reached = asyncio.Event()
    gate = asyncio.Event()
    real = hass.async_add_executor_job

    async def gated(func: Any, *args: Any) -> Any:
        if func is share_upload._read_bundle:
            reached.set()
            await gate.wait()
        return await real(func, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", gated)

    started = await _upload_now(ws, built["build_id"])
    assert started["result"]["ok"] is True, started
    await _wait(reached)

    # The window consent changes while the task waits: the renewal is non-empty.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SHARE_WINDOW: True}
    )
    gate.set()
    await manager.async_wait_upload()
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == 0
    assert manager._store.status == before, "a refused send records nothing and keeps failures"


async def test_revoke_during_post_writes_no_status(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
) -> None:
    """A revoke while the POST awaits the answer cancels the task: no status, no further request."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    await async_give_upload_consent(hass, ws)

    in_flight = asyncio.Event()
    release = asyncio.Event()

    async def held(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        in_flight.set()
        await release.wait()
        return AiohttpClientMockResponse(method, url, status=204)

    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, side_effect=held)
    manager = entry.runtime_data.share_upload

    started = await _upload_now(ws, built["build_id"])
    assert started["result"]["ok"] is True, started
    task = manager._task
    assert task is not None
    await _wait(in_flight)

    await _revoke(ws)
    assert task.done() and task.cancelled()
    release.set()
    await hass.async_block_till_done()

    assert aioclient_mock.call_count == 1, "only the request already in flight"
    assert _stored(hass_storage) == {"consent": None, "status": None}
    assert manager._store.status is None
    assert _refused_code(await _upload_now(ws, built["build_id"])) == "consent_required"
    assert aioclient_mock.call_count == 1


async def test_reconsent_after_revoke_new_id(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
) -> None:
    """Consenting again after a revoke creates a new sharing ID (D-10); there is no reset action."""
    await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    first = _donor_id(hass_storage)
    await _revoke(ws)
    await async_give_upload_consent(hass, ws)
    second = _donor_id(hass_storage)
    assert first != second
    reset = await ws_send(ws, {"type": "powerguesser/share/upload_reset_id"})
    assert reset["success"] is False, "no separate reset-ID action exists"
    assert aioclient_mock.call_count == 0


# ---------------------------------------------------------------------------
# Lifecycle: removal with the entry, upgrade from an install without the Store (Task 3)
# ---------------------------------------------------------------------------


async def test_remove_entry_removes_store(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
) -> None:
    """Removing the config entry deletes the upload Store, sharing ID included."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    assert SHARE_UPLOAD_STORE_KEY in hass_storage

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert SHARE_UPLOAD_STORE_KEY not in hass_storage
    assert aioclient_mock.call_count == 0


async def test_upgrade_without_store_is_off(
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
    """An install from before the upload Store reads as never consented and sends nothing."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    assert SHARE_UPLOAD_STORE_KEY not in hass_storage
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    state = await _state(ws)
    assert state["upload"]["consent"] is None
    assert state["upload"]["status"] is None
    assert state["upload"]["renewal"] == []

    freezer.tick(timedelta(days=8))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 0
    assert entry.runtime_data.share_upload._store.consent is None
