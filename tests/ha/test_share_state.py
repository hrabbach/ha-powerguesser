"""The server's stale reasons for a shown preview (Phase 16, Plan 16-08).

SHARE-04 / D-15: ``share/state`` compares the settings and the profile a build was
made with against the current ones from cheap revision tokens (never a
collection), in the order ``consent``, ``category``, ``data``, with ``expired``
first when the file is gone. A SHA-256 is never reported current next to
settings it was not built with. E7: the window consent is read once when a build
starts, so a toggle while the build runs or collects cannot change that build
and makes the finished preview stale ``consent``.
"""

from __future__ import annotations

import asyncio
import gzip
import itertools
import json
from pathlib import Path
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import CONF_SHARE_WINDOW
from custom_components.powerguesser.learning import LearningSupervisor
from custom_components.powerguesser.share import ShareManager, _read_latest_manifest
from tests.ha.share_helpers import (
    SIG_SWITCHED,
    async_build_bundle,
    async_dismiss_run,
    async_setup_share,
    seed_distinct_runs,
)

_IDS = itertools.count(1)


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _state(ws: Any) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


async def _consent(ws: Any, value: bool) -> None:
    answer = await _send(ws, {"type": "powerguesser/share/set_consent", "window": value})
    assert answer["success"] is True and answer["result"] is None, answer


async def _build_started(ws: Any) -> dict[str, Any]:
    """Send share/build; the answer comes once the collection is done and the stage started."""
    answer = await _send(ws, {"type": "powerguesser/share/build"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]


def _gate_stage(monkeypatch: Any) -> asyncio.Event:
    """Hold every worker stage until the returned event is set (wraps the in-process stage)."""
    original = LearningSupervisor._async_run_stage
    release = asyncio.Event()

    async def gated(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        await release.wait()
        return await original(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", gated)
    return release


async def _finish(hass: HomeAssistant, entry: Any) -> None:
    await entry.runtime_data.share.async_wait_build()
    await hass.async_block_till_done()


async def test_stale_consent_and_back(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A consent change after a build is stale consent; changing it back is not stale (D-15)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]

    state = await _state(ws)
    assert state["stale"] is None and state["build"]["build_id"] == build_id
    assert state["consent"] == {"window": False}

    await _consent(ws, True)
    state = await _state(ws)
    assert state["stale"] == "consent"
    assert state["build"]["build_id"] == build_id

    await _consent(ws, False)
    state = await _state(ws)
    assert state["stale"] is None
    assert state["build"]["build_id"] == build_id


async def test_toggle_during_build(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A toggle while the stage runs cannot change the build; the preview is stale consent (E7)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    release = _gate_stage(monkeypatch)

    await _build_started(ws)
    assert (await _state(ws))["job"] == {"state": "running", "code": None}
    await _consent(ws, True)
    release.set()
    await _finish(hass, entry)

    state = await _state(ws)
    assert state["job"] is None
    assert state["stale"] == "consent"
    assert state["consent"] == {"window": True}
    assert [s["id"] for s in state["build"]["sections"]] == ["signatures", "traces", "validation"]
    manifest = entry.runtime_data.share.latest_manifest()
    assert manifest is not None
    assert manifest["inputs"]["consent"] is False
    assert manifest["window"] is None

    resp = await client.get(f"/api/powerguesser/export/{state['build']['build_id']}")
    assert resp.status == 200
    assert json.loads(gzip.decompress(await resp.read()))["window"] is None


async def test_toggle_during_collection(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A toggle during the collector's per-row yields leaves the bundle as the consent read at start."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    flags = {"collecting": False, "calls": 0, "flipped": False}

    original_collect = ShareManager._async_collect

    async def marking_collect(self: ShareManager, rows: Any, *, window_enabled: bool) -> Any:
        flags["collecting"] = True
        try:
            return await original_collect(self, rows, window_enabled=window_enabled)
        finally:
            flags["collecting"] = False

    monkeypatch.setattr(ShareManager, "_async_collect", marking_collect)

    original_view = review_actions.evidence_view

    def flipping_view(*args: Any, **kwargs: Any) -> Any:
        if flags["collecting"]:
            flags["calls"] += 1
            if flags["calls"] == 2:
                hass.config_entries.async_update_entry(
                    entry, options={**entry.options, CONF_SHARE_WINDOW: True}
                )
                flags["flipped"] = True
        return original_view(*args, **kwargs)

    monkeypatch.setattr(review_actions, "evidence_view", flipping_view)

    await _build_started(ws)
    await _finish(hass, entry)
    assert flags["flipped"] is True
    assert entry.options[CONF_SHARE_WINDOW] is True

    manifest = entry.runtime_data.share.latest_manifest()
    assert manifest is not None
    assert manifest["inputs"]["consent"] is False
    state = await _state(ws)
    assert state["stale"] == "consent"
    assert [s["id"] for s in state["build"]["sections"]] == ["signatures", "traces", "validation"]
    resp = await client.get(f"/api/powerguesser/export/{manifest['build_id']}")
    assert resp.status == 200
    bundle = json.loads(gzip.decompress(await resp.read()))
    assert bundle["window"] is None


async def test_state_during_collection_shows_running(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """share/state answers job running while the collector waits (registered before the first await)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    entered = asyncio.Event()
    release = asyncio.Event()
    original_collect = ShareManager._async_collect

    async def waiting_collect(self: ShareManager, rows: Any, *, window_enabled: bool) -> Any:
        entered.set()
        await release.wait()
        return await original_collect(self, rows, window_enabled=window_enabled)

    monkeypatch.setattr(ShareManager, "_async_collect", waiting_collect)

    task = hass.async_create_task(hub.share.async_start_build())
    await asyncio.wait_for(entered.wait(), timeout=10)
    during = await _state(ws)
    assert during["job"] == {"state": "running", "code": None}
    assert during["build"] is None

    release.set()
    assert await task == {"job": {"state": "running", "code": None}}
    await _finish(hass, entry)
    after = await _state(ws)
    assert after["job"] is None
    assert after["build"] is not None and after["stale"] is None


async def test_stale_data(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A dismissed run of a bundled candidate makes the preview stale data; a rebuild clears it."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    starts = seed_distinct_runs(hass, entry)
    ws = await hass_ws_client(hass)
    client = await hass_client()

    first = await async_build_bundle(hass, entry, client)
    assert (await _state(ws))["stale"] is None

    await async_dismiss_run(hub, "candidate", SIG_SWITCHED, starts[SIG_SWITCHED][2])
    await hass.async_block_till_done()
    state = await _state(ws)
    assert state["stale"] == "data"
    assert state["build"]["build_id"] == first["build_id"]

    second = await async_build_bundle(hass, entry, client)
    assert second["build_id"] != first["build_id"]
    state = await _state(ws)
    assert state["stale"] is None
    assert state["build"]["build_id"] == second["build_id"]


async def test_stale_order(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A consent change and a data change together report consent first (consent, category, data)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    starts = seed_distinct_runs(hass, entry)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    await async_build_bundle(hass, entry, client)

    await async_dismiss_run(hub, "candidate", SIG_SWITCHED, starts[SIG_SWITCHED][2])
    await hass.async_block_till_done()
    assert (await _state(ws))["stale"] == "data"
    await _consent(ws, True)
    assert (await _state(ws))["stale"] == "consent"
    await _consent(ws, False)
    assert (await _state(ws))["stale"] == "data"


async def test_state_poll_during_build_does_not_collect(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """share/state polled while a build runs reads tokens only: one collection, one context read (SHARE-04)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    client = await hass_client()
    first = await async_build_bundle(hass, entry, client)

    counts = {"collect": 0, "context": 0}
    original_collect = ShareManager._async_collect

    async def counting_collect(self: ShareManager, rows: Any, *, window_enabled: bool) -> Any:
        counts["collect"] += 1
        return await original_collect(self, rows, window_enabled=window_enabled)

    monkeypatch.setattr(ShareManager, "_async_collect", counting_collect)
    original_context = hub.learning.build_context_job

    def counting_context() -> Any:
        counts["context"] += 1
        return original_context()

    monkeypatch.setattr(hub.learning, "build_context_job", counting_context)

    await _consent(ws, True)
    release = _gate_stage(monkeypatch)
    await _build_started(ws)
    assert counts == {"collect": 1, "context": 1}

    for _ in range(5):
        state = await _state(ws)
        assert state["job"] == {"state": "running", "code": None}
        assert state["stale"] == "consent"
        assert state["build"]["build_id"] == first["build_id"]
    assert counts == {"collect": 1, "context": 1}

    release.set()
    await _finish(hass, entry)
    assert counts == {"collect": 1, "context": 1}
    state = await _state(ws)
    assert state["job"] is None and state["stale"] is None
    assert state["build"]["build_id"] != first["build_id"]
    assert counts == {"collect": 1, "context": 1}


async def test_stale_data_on_time_zone_change(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """The HA time zone is a data input: a change marks the preview stale, changing back clears it."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    seed_distinct_runs(hass, entry)
    ws = await hass_ws_client(hass)
    client = await hass_client()

    first = await async_build_bundle(hass, entry, client)
    assert (await _state(ws))["stale"] is None

    original = str(hass.config.time_zone)
    other = "Europe/Berlin" if original != "Europe/Berlin" else "Asia/Tokyo"
    await hass.config.async_set_time_zone(other)
    state = await _state(ws)
    assert state["stale"] == "data"
    assert state["build"]["build_id"] == first["build_id"]

    await hass.config.async_set_time_zone(original)
    assert (await _state(ws))["stale"] is None


_SHA = "a" * 64


def _write_manifest(directory: Path, sections: Any) -> None:
    (directory / f"{_SHA}.json.gz").write_bytes(b"x")
    manifest = {
        "build_id": _SHA,
        "content_sha256": _SHA,
        "total_bytes": 1,
        "limit_bytes": 10,
        "sections": sections,
        "inputs": {"consent": False, "category": "c", "data": "d"},
    }
    (directory / f"{_SHA}.manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


@pytest.mark.parametrize(
    "sections", [["x"], [None], [{"bytes": 1}], [{"id": 3}], [{"id": "ok"}, 5]]
)
def test_manifest_with_malformed_sections_is_absent(tmp_path: Path, sections: Any) -> None:
    """A section that is not a dict with a str id makes the manifest absent, never raises."""
    _write_manifest(tmp_path, sections)
    assert _read_latest_manifest(tmp_path) is None


def test_manifest_with_wellformed_sections_is_read(tmp_path: Path) -> None:
    """The same manifest with a well-formed section is returned."""
    sections = [{"id": "signatures", "bytes": 10, "devices": 1}]
    _write_manifest(tmp_path, sections)
    manifest = _read_latest_manifest(tmp_path)
    assert manifest is not None and manifest["sections"] == sections
