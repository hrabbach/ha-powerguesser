"""End-to-end tracer tests for the profile bundle share path (Phase 16, Plan 16-01).

An admin starts a build over ``powerguesser/share/build``; the manager collects
the visible rows into a name-free job and starts the niced worker stage
``bundle`` under the single-flight slot; the stage writes
``<config>/powerguesser/export/<sha256>.json.gz``; ``powerguesser/share/state``
shows the manifest; the admin-only view serves exactly those bytes. Also pins
that no bundle is ever written under ``<config>/www`` (never public) and that
reading the Share page never collects or builds (D-15, OQ8).
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import copy
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import re
from typing import Any

from homeassistant.core import HomeAssistant
import homeassistant.util.dt as dt_util

from custom_components.powerguesser import panel_api, share
from custom_components.powerguesser.const import BUFFER_DIR, EXPORT_DIR
from custom_components.powerguesser.engine.export.schema import validate_bundle
from custom_components.powerguesser.learning import LearningSupervisor
from custom_components.powerguesser.share import ShareManager
from tests.conftest import async_set_power, async_setup_via_flow
from tests.fixtures.learning.synth import ENTITY_KETTLE_SESSION
from tests.ha.share_helpers import (
    CAPTURE_LABEL,
    NAME_DEVICE,
    NAME_PROGRAM,
    NAME_SWITCHED,
    TERMINAL_FALL,
    async_setup_share,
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


async def _build(hass: HomeAssistant, entry: Any, ws: Any) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/share/build"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    await entry.runtime_data.share.async_wait_build()
    await hass.async_block_till_done()
    return answer["result"]


async def test_tracer_build_state_download(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Build over the websocket, see the manifest, download bytes that hash to the build id."""
    entry, seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    before = await _state(ws)
    assert before["build"] is None and before["job"] is None and before["stale"] is None
    assert before["empty"] is False and before["consent"] == {"window": False}
    assert len(before["rows"]) == 3

    built = await _build(hass, entry, ws)
    assert built["job"] == {"state": "running", "code": None}

    state = await _state(ws)
    assert state["job"] is None
    assert state["stale"] is None
    build = state["build"]
    assert isinstance(build["build_id"], str) and len(build["build_id"]) == 64
    assert build["build_id"] == build["build_id"].lower()
    assert build["total_bytes"] > 0
    assert [s["id"] for s in build["sections"]] == ["signatures", "traces", "validation"]
    assert build["sections"][0]["counts"]["devices"] == 1
    assert build["sections"][0]["counts"]["candidates"] >= 2
    assert build["sections"][1]["counts"]["n"] >= 1
    assert len(state["rows"]) == 3

    client = await hass_client()
    resp = await client.get(f"/api/powerguesser/export/{build['build_id']}")
    assert resp.status == 200
    assert resp.headers["Content-Type"] == "application/gzip"
    assert "Content-Encoding" not in resp.headers
    assert resp.headers["Content-Disposition"] == (
        f'attachment; filename="powerguesser-profile-v1-{build["build_id"][:8]}.json.gz"'
    )
    body = await resp.read()
    assert hashlib.sha256(body).hexdigest() == build["build_id"]
    assert len(body) == build["total_bytes"]

    raw = gzip.decompress(body)
    bundle = json.loads(raw)
    assert bundle["schema_version"] == 1
    assert validate_bundle(bundle) == []
    sigs = bundle["signatures"]
    assert len(sigs) == len(state["rows"]) == 3
    assert all(s["detector"] in ("switched", "program") and s["states"] for s in sigs)

    # OQ7: the seeded per-phase share arrives as {lo, hi} ranges at 2 decimals.
    shared = [s for s in sigs if s["states"][0]["phase_share"] is not None]
    assert len(shared) >= 1
    assert shared[0]["states"][0]["phase_share"] == {
        "l1": {"lo": 0.5, "hi": 0.6},
        "l2": {"lo": 0.12, "hi": 0.2},
        "l3": {"lo": 0.0, "hi": 0.1},
    }
    # The program signature ships its stage template and the nested terminal fall box.
    program = [s for s in sigs if s["detector"] == "program"]
    assert len(program) == 1
    assert program[0]["session"]["terminal_fall_w"] == TERMINAL_FALL
    assert [set(st) for st in program[0]["session"]["stages"]] == [
        {"level_w", "entry_w", "dur_s", "optional"}
    ] * 2
    assert any(r["trace"] is not None for r in bundle["runs"])
    assert any(r["captured"] for r in bundle["runs"])

    # D-10: no seeded name, label, id or entity id reaches the bytes.
    text = raw.decode("utf-8")
    for needle in seeded:
        assert needle not in text, needle
    assert NAME_SWITCHED not in text and NAME_PROGRAM not in text


async def test_no_file_under_www(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A build writes only into <config>/powerguesser/export, never under /local."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)

    state = await _state(ws)
    assert state["build"] is not None
    export_dir = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR))
    assert (export_dir / f"{state['build']['build_id']}.json.gz").is_file()
    assert not Path(hass.config.path("www")).exists() or not any(
        Path(hass.config.path("www")).rglob("*")
    )
    config_dir = Path(hass.config.path())
    www_hits = [p for p in config_dir.rglob("*.json.gz") if "www" in p.relative_to(config_dir).parts]
    assert www_hits == []


async def test_state_does_not_collect(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """Reading share/state never collects or builds; only share/build does (D-15, OQ8)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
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

    ws = await hass_ws_client(hass)
    for _ in range(3):
        state = await _state(ws)
        assert state["build"] is None and state["stale"] is None
    assert counts == {"collect": 0, "context": 0}

    await _build(hass, entry, ws)
    assert counts == {"collect": 1, "context": 1}
    built = await _state(ws)
    assert built["build"] is not None

    for _ in range(3):
        again = await _state(ws)
        assert again["stale"] is None
        assert again["build"] == built["build"]
    assert counts == {"collect": 1, "context": 1}


async def test_state_answers_running_during_collection(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """The running job is registered before the collector's first await (D-15)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    share = entry.runtime_data.share
    seen: list[Any] = []

    original_collect = ShareManager._async_collect

    async def spying_collect(self: ShareManager, rows: Any, *, window_enabled: bool) -> Any:
        seen.append(dict(self._job) if self._job is not None else None)
        return await original_collect(self, rows, window_enabled=window_enabled)

    ShareManager._async_collect = spying_collect  # type: ignore[method-assign]
    try:
        job = await share.async_start_build()
    finally:
        ShareManager._async_collect = original_collect  # type: ignore[method-assign]
    assert job == {"job": {"state": "running", "code": None}}
    assert seen == [{"state": "running", "code": None}]
    assert share.job_running() is True
    await share.async_wait_build()
    await hass.async_block_till_done()
    assert share.job_running() is False
    assert share.latest_manifest() is not None


# ---------------------------------------------------------------------------
# Plan 16-04: refusals, the single-flight slot, job-file redaction, determinism
# and failure outcomes
# ---------------------------------------------------------------------------

_JOB_TOP_KEYS = {
    "stage_dir",
    "context",
    "tz_name",
    "limit_bytes",
    "window",
    "targets",
    "validation",
}
_JOB_CONTEXT_KEYS = {
    "buffer_path",
    "grid_s",
    "enabled_event_types",
    "metered_channels",
    "phase_channels",
    "session_windows",
}
_JOB_WINDOW_KEYS = {"channel", "key", "start_ms", "end_ms", "target_kind"}
_JOB_TARGET_KEYS = {
    "kind",
    "order",
    "detector",
    "category",
    "category_source",
    "states",
    "session",
    "evidence",
}
_JOB_EVIDENCE_KEYS = {"state", "n_runs", "heat_counts", "profile", "phase", "occurrences"}
_JOB_PROFILE_KEYS = {"step_w", "dur_s", "wh_per_run", "wh_per_day"}
_JOB_OCCURRENCE_KEYS = {"start_ms", "dur_s", "step_w", "energy_wh", "captured"}
_ENTITY_ID = re.compile(r"[a-z_]+\.[a-z0-9_]+")


def _export_files(hass: HomeAssistant) -> list[str]:
    """Every file under the export directory (relative), the work directory included."""
    root = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR))
    if not root.exists():
        return []
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


async def _build_raw(ws: Any) -> dict[str, Any]:
    """Send share/build and answer the websocket result without asserting ok."""
    answer = await _send(ws, {"type": "powerguesser/share/build"})
    assert answer["success"], answer
    return answer["result"]


def _refusal(code: str) -> dict[str, Any]:
    return {"ok": False, "refused": {"code": code, "details": {}}}


def _gate_stage(monkeypatch: Any) -> asyncio.Event:
    """Hold every worker stage until the returned event is set (wraps the in-process stage)."""
    original = LearningSupervisor._async_run_stage
    release = asyncio.Event()

    async def gated(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        await release.wait()
        return await original(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", gated)
    return release


def test_share_codes_have_exception_messages() -> None:
    """Every share code has a fixed message, and strings.json == en.json byte for byte."""
    root = Path(__file__).resolve().parents[2] / "custom_components" / "powerguesser"
    strings_path = root / "strings.json"
    en_path = root / "translations" / "en.json"
    assert strings_path.read_bytes() == en_path.read_bytes(), "strings.json != en.json"
    exceptions = json.loads(strings_path.read_text(encoding="utf-8"))["exceptions"]
    for code in sorted(panel_api.SHARE_CODES):
        if code == "invalid_request":
            continue
        key = f"share_{code}"
        assert key in exceptions, key
        assert str(exceptions[key].get("message") or "").strip(), key


async def test_build_refused_when_empty(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """With no device or candidate at all the build is refused empty_profile and writes nothing (OQ1)."""
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    hub = entry.runtime_data
    started: list[str] = []

    async def spying_start(stage: str, job_path: Any, **kwargs: Any) -> Any:
        started.append(stage)
        raise AssertionError("no stage may start for an empty profile")

    monkeypatch.setattr(hub.learning, "async_start_exclusive_stage", spying_start)
    ws = await hass_ws_client(hass)

    state = await _state(ws)
    assert state["empty"] is True and state["rows"] == []
    result = await _build_raw(ws)
    assert result == _refusal("empty_profile")
    assert started == []
    assert _export_files(hass) == []
    assert not Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, "work")).exists()
    assert hub.share.job_running() is False
    after = await _state(ws)
    assert after["job"] is None and after["build"] is None


async def test_build_refused_when_busy(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """A held lock, a running share job and a busy learning slot each refuse already_running at once."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    share_mgr = hub.share
    ws = await hass_ws_client(hass)

    # 1) _op_lock held: refused in the same response, nothing written, nothing started.
    async with share_mgr._op_lock:
        result = await _build_raw(ws)
    assert result == _refusal("already_running")
    assert _export_files(hass) == []
    assert share_mgr.latest_manifest() is None and share_mgr.job_running() is False
    assert hub.learning.run_task is None

    # 2) a learning run / rescore / validation holds the slot (and a stopped supervisor).
    hub.learning.run_task = hass.loop.create_future()
    try:
        result = await _build_raw(ws)
    finally:
        hub.learning.run_task = None
    assert result == _refusal("already_running")
    hub.learning._stopped = True
    try:
        result = await _build_raw(ws)
    finally:
        hub.learning._stopped = False
    assert result == _refusal("already_running")
    assert _export_files(hass) == []
    assert share_mgr.latest_manifest() is None

    # 3) a share job runs: the second build is refused, the shown build and job are untouched.
    built = await _build(hass, entry, ws)
    assert built["job"] == {"state": "running", "code": None}
    shown = (await _state(ws))["build"]
    assert shown is not None
    release = _gate_stage(monkeypatch)
    started = await _build_raw(ws)
    assert started["ok"] is True and started["job"] == {"state": "running", "code": None}
    during = await _state(ws)
    assert during["job"] == {"state": "running", "code": None}
    assert during["build"] == shown
    again = await _build_raw(ws)
    assert again == _refusal("already_running")
    still = await _state(ws)
    assert still["job"] == {"state": "running", "code": None}
    assert still["build"] == shown
    release.set()
    await share_mgr.async_wait_build()
    await hass.async_block_till_done()
    finished = await _state(ws)
    assert finished["job"] is None
    assert finished["build"]["build_id"] == shown["build_id"]


async def test_job_file_exact_keys(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """The job file holds exactly the contract keys and no name, label, entity id or identifier (D-10)."""
    entry, seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    device_uuid = hub.devices.device_for_signature("sig-share-dev")
    assert device_uuid is not None
    # An active plug session whose resolved target (the confirmed device) has a label.
    review = hub.learning.review
    review._sessions.append(
        {
            "session_id": "sess-share",
            "plug_entity_id": ENTITY_KETTLE_SESSION,
            "target_kind": "device",
            "target_id": device_uuid,
            "start_ts": (dt_util.utcnow() - timedelta(days=1)).isoformat(),
            "end_ts": None,
            "planned_end_ts": None,
            "end_reason": None,
        }
    )
    await review._sessions_store.async_save({"sessions": review._sessions})
    await hub.async_rebuild()
    await hass.async_block_till_done()

    context = await hass.async_add_executor_job(hub.learning.build_context_job)
    labelled = [w for w in context["session_windows"] if w.get("label") == NAME_DEVICE]
    assert labelled, "the seeded session must resolve to a labelled window"

    captured: list[str] = []
    original = LearningSupervisor._async_run_stage

    async def spying(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        captured.append(await hass.async_add_executor_job(Path(job_path).read_text, "utf-8"))
        return await original(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", spying)
    await hub.share.async_start_build()
    await hub.share.async_wait_build()
    await hass.async_block_till_done()

    assert len(captured) == 1
    text = captured[0]
    job = json.loads(text)
    assert set(job) == _JOB_TOP_KEYS, set(job) ^ _JOB_TOP_KEYS
    assert set(job["context"]) == _JOB_CONTEXT_KEYS
    assert set(job["window"]) == {"enabled"}
    windows = job["context"]["session_windows"]
    assert windows, "the redaction must be exercised, not vacuous"
    for window in windows:
        assert set(window) == _JOB_WINDOW_KEYS
        assert "label" not in window
    assert job["tz_name"] == str(hass.config.time_zone)
    assert len(job["targets"]) == 3
    for target in job["targets"]:
        assert set(target) == _JOB_TARGET_KEYS, set(target) ^ _JOB_TARGET_KEYS
        assert re.fullmatch(r"[0-9a-f]{16}", target["order"])
        evidence = target["evidence"]
        assert set(evidence) == _JOB_EVIDENCE_KEYS
        assert set(evidence["profile"]) == _JOB_PROFILE_KEYS
        assert evidence["occurrences"]
        for occurrence in evidence["occurrences"]:
            assert set(occurrence) == _JOB_OCCURRENCE_KEYS

    needles = set(seeded) | {CAPTURE_LABEL, NAME_DEVICE, ENTITY_KETTLE_SESSION, device_uuid}
    needles |= set(hass.states.async_entity_ids())
    needles |= {s for s in _walk_strings(std_prefs) if _ENTITY_ID.fullmatch(s)}
    for needle in sorted(needles):
        assert needle not in text, needle
    # The job file is deleted once the build finished.
    assert not Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, "work", "job_bundle.json")).exists()


def _walk_strings(value: Any) -> list[str]:
    """Every string in a nested structure of dicts and lists."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _walk_strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _walk_strings(v)]
    return []


async def test_rebuild_same_build_id(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Two builds of an unchanged profile, settings and buffer give the same build_id and one file (D-06)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    first = (await _state(ws))["build"]["build_id"]
    await _build(hass, entry, ws)
    state = await _state(ws)
    assert state["build"]["build_id"] == first
    assert state["stale"] is None
    gz = [f for f in _export_files(hass) if f.endswith(".json.gz")]
    assert gz == [f"{first}.json.gz"]


async def test_too_large_keeps_previous_build(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """An oversize profile is refused, never cut: no new file and the previous build stays shown."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    first = (await _state(ws))["build"]
    files = _export_files(hass)

    monkeypatch.setattr(share, "EXPORT_LIMIT_BYTES", 16)
    await _build(hass, entry, ws)
    state = await _state(ws)
    assert state["job"] == {"state": "failed", "code": "too_large"}
    assert state["build"] == first
    assert state["stale"] is None
    assert _export_files(hass) == files
    assert len([f for f in files if f.endswith(".json.gz")]) == 1


async def test_worker_failure_build_failed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """A stage that raises, or returns no sha256, ends build_failed and replaces nothing."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    first = (await _state(ws))["build"]
    files = _export_files(hass)

    async def raising(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        raise RuntimeError("boom with /secret/path")

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", raising)
    await _build(hass, entry, ws)
    state = await _state(ws)
    assert state["job"] == {"state": "failed", "code": "build_failed"}
    assert state["build"] == first
    assert _export_files(hass) == files

    async def no_sha(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        return {
            "stage_dir": str(Path(job_path).parent.parent),
            "content_sha256": "0" * 64,
            "total_bytes": 1,
            "sections": [],
            "refused": None,
            "limit_bytes": 1,
        }

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", no_sha)
    await _build(hass, entry, ws)
    state = await _state(ws)
    assert state["job"] == {"state": "failed", "code": "build_failed"}
    assert state["build"] == first
    assert _export_files(hass) == files
    assert not [f for f in _export_files(hass) if f.startswith("None")]


async def test_stale_expired(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """When the built file is gone the preview is reported expired (D-15)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    state = await _state(ws)
    assert state["stale"] is None
    build_id = state["build"]["build_id"]
    Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}.json.gz")).unlink()
    state = await _state(ws)
    assert state["stale"] == "expired"
    assert state["build"]["build_id"] == build_id
