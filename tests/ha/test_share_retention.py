"""Retention and removal of stored profile bundles (Phase 16, Plan 16-07, D-07).

The stored bundles under ``<config>/powerguesser/export`` are a bounded, private
store: after each successful build and at entry setup they are cut back to the
newest three plus every file younger than five minutes (each kept with its
manifest), a manifest whose bundle is gone is removed, a running build's
``work/`` directory is never touched, the whole directory disappears with the
config entry, and a learning run or learning-data wipe leaves it byte-identical.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
from pathlib import Path
import time
from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.powerguesser import async_remove_entry, share
from custom_components.powerguesser.const import BUFFER_DIR, EXPORT_DIR
from custom_components.powerguesser.learning import async_remove_learning_data
from tests.conftest import (
    async_seed_consent,
    async_seed_llm,
    mock_llm,
)
from tests.fixtures.learning.fake_llm import chat_completion
from tests.ha.share_helpers import (
    DAY_MS,
    HOUR_MS,
    SIG_DEVICE,
    SIG_PROGRAM,
    SIG_SWITCHED,
    async_setup_share,
    buffer_last_ms,
    ready_evidence,
)

_IDS = itertools.count(1)
NOW = 1_700_000_000.0
_MIN = 60.0


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _state(ws: Any) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    return answer["result"]["state"]


async def _build(hass: HomeAssistant, entry: Any, ws: Any) -> None:
    answer = await _send(ws, {"type": "powerguesser/share/build"})
    assert answer["success"] and answer["result"]["ok"] is True, answer
    await entry.runtime_data.share.async_wait_build()
    await hass.async_block_till_done()


def _sha(n: int) -> str:
    return f"{n:064x}"


def _make(directory: Path, sha: str, age_s: float, *, manifest: bool = True) -> None:
    """A stored bundle (and its manifest) whose mtime is ``age_s`` before NOW."""
    directory.mkdir(parents=True, exist_ok=True)
    gz = directory / f"{sha}.json.gz"
    gz.write_bytes(b"bundle " + sha.encode())
    os.utime(gz, (NOW - age_s, NOW - age_s))
    if manifest:
        side = directory / f"{sha}.manifest.json"
        side.write_text("{}", encoding="utf-8")
        os.utime(side, (NOW - age_s, NOW - age_s))


def _listing(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir())


def test_prune_keeps_three_and_young(tmp_path: Path) -> None:
    """Newest 3 by mtime plus every file younger than 300 s stay; the rest go with their manifests."""
    export = tmp_path / "export"
    # Aged 10, 9, 8 and 7 minutes: none young, so the newest three (7, 8, 9) stay.
    for n, minutes in enumerate((10, 9, 8, 7), start=1):
        _make(export, _sha(n), minutes * _MIN)
    work = export / "work"
    work.mkdir()
    (work / "job_bundle.json").write_text("{}", encoding="utf-8")
    os.utime(work / "job_bundle.json", (NOW - 3600, NOW - 3600))

    removed = share.prune_exports(export, NOW)

    assert removed == [_sha(1)]
    assert not (export / f"{_sha(1)}.json.gz").exists()
    assert not (export / f"{_sha(1)}.manifest.json").exists()
    for n in (2, 3, 4):
        assert (export / f"{_sha(n)}.json.gz").is_file()
        assert (export / f"{_sha(n)}.manifest.json").is_file()
    assert (work / "job_bundle.json").is_file(), "work/ is never touched"


def test_prune_young_files_all_stay(tmp_path: Path) -> None:
    """Six files: four younger than 300 s all stay, both older ones go."""
    export = tmp_path / "export"
    ages = {1: 4, 2: 3, 3: 2, 4: 1, 5: 10, 6: 9}
    for n, minutes in ages.items():
        _make(export, _sha(n), minutes * _MIN)
    # An orphan manifest (its bundle is gone) is removed too.
    (export / f"{_sha(99)}.manifest.json").write_text("{}", encoding="utf-8")

    removed = share.prune_exports(export, NOW)

    assert sorted(removed) == sorted([_sha(5), _sha(6)])
    assert sorted(p.name for p in export.glob("*.json.gz")) == sorted(
        f"{_sha(n)}.json.gz" for n in (1, 2, 3, 4)
    )
    assert sorted(p.name for p in export.glob("*.manifest.json")) == sorted(
        f"{_sha(n)}.manifest.json" for n in (1, 2, 3, 4)
    )


def test_prune_exactly_three_hundred_seconds_is_not_young(tmp_path: Path) -> None:
    """A file aged exactly 300 s is not younger than 300 s (strict bound)."""
    export = tmp_path / "export"
    for n in (1, 2, 3):
        _make(export, _sha(n), 600.0 + n)
    _make(export, _sha(4), 300.0)
    # Newest by mtime: sha4 (300 s), then sha1, sha2 (601, 602); sha3 (603) goes.
    assert share.prune_exports(export, NOW) == [_sha(3)]


def test_prune_missing_directory_is_a_noop(tmp_path: Path) -> None:
    """No export directory yet: nothing to prune and nothing created."""
    export = tmp_path / "export"
    assert share.prune_exports(export, NOW) == []
    assert not export.exists()


def test_prune_ignores_foreign_names(tmp_path: Path) -> None:
    """Names that are not exactly 64 lowercase hex are never deleted or read."""
    export = tmp_path / "export"
    for n in range(1, 6):
        _make(export, _sha(n), (10 + n) * _MIN)
    foreign = [
        "not-a-sha.json.gz",
        ("A" * 64) + ".json.gz",
        ("A" * 64) + ".manifest.json",
        ("a" * 63) + ".json.gz",
        ("a" * 65) + ".json.gz",
        ("a" * 64) + ".json.gz.123.tmp",
        "notes.txt",
    ]
    for name in foreign:
        path = export / name
        path.write_text("keep", encoding="utf-8")
        os.utime(path, (NOW - 7200, NOW - 7200))

    removed = share.prune_exports(export, NOW)

    assert sorted(removed) == sorted([_sha(4), _sha(5)])
    for name in foreign:
        assert (export / name).read_text(encoding="utf-8") == "keep", name


def _vary_profile(hass: HomeAssistant, entry: Any, runs: int) -> None:
    """Change every row's evidence so the next build has a distinct build id."""
    hub = entry.runtime_data
    base = buffer_last_ms(hass) - 3 * DAY_MS
    starts = [base + i * 5 * HOUR_MS for i in range(6)][:runs]
    for sig_id in (SIG_SWITCHED, SIG_PROGRAM):
        live = next(c for c in hub.learning.candidates if c["signature_id"] == sig_id)
        live["evidence"] = ready_evidence(starts)
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    hub.learning._device_evidence[uuid] = ready_evidence(starts)


def _export_dir(hass: HomeAssistant) -> Path:
    return Path(hass.config.path(BUFFER_DIR, EXPORT_DIR))


def _age_files(hass: HomeAssistant, build_id: str, seconds: float) -> None:
    """Make a built bundle and its manifest look ``seconds`` old."""
    when = time.time() - seconds
    for suffix in (".json.gz", ".manifest.json"):
        os.utime(_export_dir(hass) / f"{build_id}{suffix}", (when, when))


async def test_prune_after_build_and_at_load(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Four distinct builds leave three files after the fourth; a reload prunes again."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    export = _export_dir(hass)

    ids: list[str] = []
    for runs, age_min in ((6, 40), (5, 30), (4, 20), (3, 0)):
        _vary_profile(hass, entry, runs)
        await _build(hass, entry, ws)
        build_id = (await _state(ws))["build"]["build_id"]
        ids.append(build_id)
        if age_min:
            _age_files(hass, build_id, age_min * _MIN)
    assert len(set(ids)) == 4, "the four builds must be distinct"

    assert sorted(p.name for p in export.glob("*.json.gz")) == sorted(
        f"{i}.json.gz" for i in ids[1:]
    )
    assert not (export / f"{ids[0]}.manifest.json").exists()
    assert sorted(p.name for p in export.glob("*.manifest.json")) == sorted(
        f"{i}.manifest.json" for i in ids[1:]
    )
    assert (await _state(ws))["build"]["build_id"] == ids[3]

    # An old stray bundle appears (a restored backup, another process): the next
    # entry setup prunes it before reading the newest manifest.
    stray = _sha(7)
    _make(export, stray, 0.0)
    when = time.time() - 3600
    for suffix in (".json.gz", ".manifest.json"):
        os.utime(export / f"{stray}{suffix}", (when, when))
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert not (export / f"{stray}.json.gz").exists()
    assert not (export / f"{stray}.manifest.json").exists()
    assert len(list(export.glob("*.json.gz"))) == 3
    assert entry.runtime_data.share.latest_manifest()["build_id"] == ids[3]


async def test_rebuilt_old_bundle_is_never_pruned_right_away(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Rebuilding an old profile whose file is the oldest keeps it: the build just made is newest."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    ids: list[str] = []
    for runs in (6, 5, 4, 3):
        _vary_profile(hass, entry, runs)
        await _build(hass, entry, ws)
        ids.append((await _state(ws))["build"]["build_id"])
    # All four are younger than five minutes, so all four were kept; now age them.
    export = _export_dir(hass)
    assert len(list(export.glob("*.json.gz"))) == 4
    for build_id, age_min in zip(ids, (10, 8, 7, 6)):
        _age_files(hass, build_id, age_min * _MIN)

    # Rebuilding the oldest profile re-uses its file: it must count as the newest.
    _vary_profile(hass, entry, 6)
    await _build(hass, entry, ws)
    state = await _state(ws)
    assert state["build"]["build_id"] == ids[0]
    assert state["stale"] is None
    assert (export / f"{ids[0]}.json.gz").is_file()
    assert (export / f"{ids[0]}.manifest.json").is_file()
    assert not (export / f"{ids[1]}.json.gz").exists(), "the next-oldest went instead"
    assert len(list(export.glob("*.json.gz"))) == 3


async def test_pruned_build_is_expired(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Pruning the shown build's file: share/state says expired and the download is 404 not_found."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    shown = (await _state(ws))["build"]["build_id"]
    export = _export_dir(hass)
    _age_files(hass, shown, 3600)
    # Three newer files make the shown one the fourth newest, and it is not young.
    for n in (1, 2, 3):
        _make(export, _sha(n), 0.0)
        when = time.time() - n
        for suffix in (".json.gz", ".manifest.json"):
            os.utime(export / f"{_sha(n)}{suffix}", (when, when))

    removed = await hass.async_add_executor_job(share.prune_exports, export, time.time())
    assert removed == [shown]

    state = await _state(ws)
    assert state["stale"] == "expired"
    assert state["build"]["build_id"] == shown
    client = await hass_client()
    resp = await client.get(f"/api/powerguesser/export/{shown}")
    assert resp.status == 404
    assert await resp.json() == {"code": "not_found"}


async def test_remove_entry_deletes_export(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """Removing the config entry deletes every stored bundle and the export directory."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    export = _export_dir(hass)
    assert any(export.glob("*.json.gz"))

    await async_remove_entry(hass, entry)
    await hass.async_block_till_done()
    assert not export.exists()


async def test_remove_export_data_without_a_directory(hass: HomeAssistant) -> None:
    """Removing a directory that never existed is fine."""
    await share.async_remove_export_data(hass)
    assert not _export_dir(hass).exists()


def _export_bytes(hass: HomeAssistant) -> dict[str, str]:
    """Every export file (work/ included) mapped to the SHA-256 of its bytes."""
    root = _export_dir(hass)
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


async def test_learning_wipe_leaves_export(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
) -> None:
    """A learning-data wipe and a full learning run leave every stored bundle byte-identical (D-07)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _build(hass, entry, ws)
    before = _export_bytes(hass)
    assert any(name.endswith(".json.gz") for name in before)
    assert any(name.endswith(".manifest.json") for name in before)

    # A sentinel under the learning root, which a full run wipes.
    from custom_components.powerguesser.const import LEARNING_DIR

    sentinel = Path(hass.config.path(BUFFER_DIR, LEARNING_DIR)) / "sentinel"
    sentinel.mkdir(parents=True, exist_ok=True)
    (sentinel / "keep.txt").write_text("x", encoding="utf-8")
    await async_remove_learning_data(hass)
    assert not sentinel.exists(), "the wipe must have removed the learning root"
    assert _export_bytes(hass) == before

    sentinel.mkdir(parents=True, exist_ok=True)
    (sentinel / "keep.txt").write_text("x", encoding="utf-8")
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)

    def _responder(_request: Any) -> dict[str, Any]:
        proposal = {
            "analysis": "No devices.",
            "schema_version": 1,
            "devices": [],
            "rejected_clusters": [],
            "merge_suggestions": [],
        }
        return {"status": 200, "json": chat_completion(json.dumps(proposal))}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await supervisor.run_task
    assert not sentinel.exists(), "the learning run must have wiped the learning root"
    assert _export_bytes(hass) == before
