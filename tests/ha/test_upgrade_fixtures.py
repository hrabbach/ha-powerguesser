"""SC1: stored data written by released code loads unchanged on this tree.

Plan 12-02 (D-09, D-10). The fixtures under ``tests/fixtures/upgrade/<tag>/``
were produced by running each released tag's own code (see
``tests/fixtures/upgrade/README.md``); this module loads them into this tree and
proves that candidates, devices, energy totals and captures survive, that the
panel answers over the old data, and that the only recorded differences are the
evidence recompute (11 D-08) and a capture still open at the restart (08 D-08).

Task 1 covers 0.3.1 (the release the beta upgrades from, plan 12-04); Task 2
extends the parametrisation to 0.2.0, 0.2.2 and 0.2.3.
"""

from __future__ import annotations

import copy
import gzip
import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components import frontend
from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import restore_state as rs
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.powerguesser import panel_api, review_actions
from custom_components.powerguesser.capture import _iso_to_ms
from custom_components.powerguesser.const import (
    BACKFILL_STORE_KEY,
    BUFFER_DIR,
    BUFFER_FILE,
    CANDIDATES_STORE_KEY,
    CAPTURES_STORE_KEY,
    CONF_SHARE_ENDPOINT,
    CONF_SHARE_WINDOW,
    DEFAULT_UPLOAD_ENDPOINT,
    DISMISSALS_STORE_KEY,
    DOMAIN,
    RUN_HISTORY_STORE_KEY,
    SHARE_UPLOAD_STORE_KEY,
)
from custom_components.powerguesser.engine.capture.config import DEFAULT_CONFIG
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from tests.conftest import async_set_power

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "upgrade"

# The nine stored shapes: the four older releases, 0.4.0 (the first tag with the
# device-proposal surface, research Pattern 7), 0.5.0 (the first tag with the
# occurrence-dismissal Store), 0.6.1 (the first fixture to record non-default
# entry options and a share consent, Phase 21 D-17), 0.7.0 (the release the
# 0.8.0 beta upgrades from, which repeats 0.6.1's shapes; Phase 22 SET-07) and
# 0.8.0 (the first panel-only tree, the first fixture whose buffer carries the
# L1/L2/L3 phase channels and whose confirmed device stores a phase_share range
# learned with 0.8.0's first-difference read; Phase 26 DET-07).
TAGS = [
    "0.2.0",
    "0.2.2",
    "0.2.3",
    "0.3.1",
    "0.4.0",
    "0.5.0",
    "0.6.1",
    "0.7.0",
    "0.8.0",
]
# The four older folders, produced by one generator file.
OLDER_TAGS = ["0.2.0", "0.2.2", "0.2.3", "0.3.1"]

# git rev-parse <tag>^{commit} - recorded in meta.json and asserted here.
COMMITS = {
    "0.2.0": "9c20e7f8abe8b12cf1e7b0094f1b32fa4d993420",
    "0.2.2": "f7b65e36301b876fb3328b8e21428e999be9d1f0",
    "0.2.3": "4b1b2c5d2b8b1f1928907589dd7292449a4a6ee9",
    "0.3.1": "fbce4a28d06c98dd56f1bec7bc64eee17ebbf3c9",
    "0.4.0": "1e89052fdbe45d25897e9d31bd0999d818589374",
    "0.5.0": "4dbb67c6511c3dfbca5e9e2a43b6054112ebe1ba",
    "0.6.1": "6fd64135fba7933cb1a7ec16878e12697a20bf42",
    "0.7.0": "7a5600672b5c39b8e9c24d4d855a8df939a7a07f",
    "0.8.0": "91266c994e50722719e665303540c04e1f1e37da",
}

# The SHA-256 the four older fixtures recorded for the generator that produced
# them. The generator file has since gained the buffer-copy verification (IN-08)
# and the pending-proposal step, so its live hash is no longer this value; the
# constant is kept so those four are still pinned to one known generator and are
# proven to share it (the plan's "the four generator_sha256 values are one
# value"). Regenerating a fixture with the current generator updates its
# meta.json to the new hash and this map.
_FIXTURE_GENERATOR_SHA256 = (
    "5f72f71e05c2a0eec69961a2387f70b051a03e51eb0f7ddbd8574ab832aa42a1"
)
# 0.4.0 was produced by the current generator, which added the proposal step, so
# it records its own hash; 0.5.0 was produced after the guarded dismissal step
# (7c) was added, so it records a third; 0.6.1 was produced after the guarded
# consent/options step (7d) was added, so it records a fourth; 0.7.0 needed no
# new guard, so the generator ran unchanged and 0.7.0 records 0.6.1's hash
# again; 0.8.0 is the first panel-only tree, so the generator grew the
# panel-only branch (review backends, phase channels, phase-gated Kettle) and
# 0.8.0 records a fifth distinct hash across the nine folders.
_FIXTURE_GENERATOR_SHA256_BY_TAG = {
    **{tag: _FIXTURE_GENERATOR_SHA256 for tag in OLDER_TAGS},
    "0.4.0": "7bde57f14fda545a405a7ac9d828c02af80b415f1ff7c496bc62143e0f21edd2",
    "0.5.0": "95b99ddefa19a9fb5a897e464d953ab8c4c1afcf84ba894d8e91716b0d94812c",
    "0.6.1": "c2c3f5221f4ca175bf6767b09b7c5f9cfb1fdbfdbfe28afd837c0181b9236bbb",
    "0.7.0": "c2c3f5221f4ca175bf6767b09b7c5f9cfb1fdbfdbfe28afd837c0181b9236bbb",
    "0.8.0": "66cca6dc75e7a559d2851856b4256dd5c17b5f4ba2fea6de30de645f47a816cd",
}

# Tags whose released code writes evidence (0.2.0 has none).
EVIDENCE_TAGS = (
    "0.2.2",
    "0.2.3",
    "0.3.1",
    "0.4.0",
    "0.5.0",
    "0.6.1",
    "0.7.0",
    "0.8.0",
)

# Recorded key paths this tree adds to a store, per tag (D-10 additive keys).
# The captures store, the two capture keys of the learning store and the
# per-attempt record arrive with this tree; 0.3.0/0.3.1 already wrote them.
ADDED_KEYS: dict[str, set[tuple[str, ...]]] = {
    "0.2.0": {
        ("powerguesser.captures",),
        ("powerguesser.learning", "data", "capture_verdicts"),
        ("powerguesser.learning", "data", "captures_left_out_run"),
        ("powerguesser.learning", "data", "last_attempt"),
    },
    "0.2.2": {
        ("powerguesser.captures",),
        ("powerguesser.learning", "data", "capture_verdicts"),
        ("powerguesser.learning", "data", "captures_left_out_run"),
    },
    "0.2.3": {
        ("powerguesser.learning", "data", "capture_verdicts"),
        ("powerguesser.learning", "data", "captures_left_out_run"),
    },
    "0.3.1": set(),
    # 0.4.0 already writes every store this tree keeps; the only keys this tree
    # adds are the Phase 14 pending_merge (per device) and merge (per version) and
    # the Phase 16 category_override (per device), which
    # _expected_device_additions computes from the recorded store.
    "0.4.0": set(),
    # 0.5.0 already writes every store this tree keeps up to the dismissals Store.
    # Any key this tree adds beyond the three device paths below is named here
    # with its phase, and only when the recorded store lacks it.
    "0.5.0": set(),
    # 0.6.1 already writes every store this tree keeps, including the Phase 17
    # share_upload Store; the device paths are the same three as 0.5.0.
    "0.6.1": set(),
    # 0.7.0 writes every store this tree keeps, as 0.6.1 does (0.7.0's own code
    # is this tree's code, so nothing is added on the way in); the device paths
    # are the same three as 0.5.0.
    "0.7.0": set(),
    # 0.8.0 writes every store this tree keeps, including the share_upload
    # Store, the phase mapping options and the L1/L2/L3 phase channels in the
    # buffer (Phase 26 DET-07); the device paths are the same three as 0.5.0.
    "0.8.0": set(),
}

GRID_S = 30
SOURCE_ENTITIES = (
    "sensor.grid_power",
    "sensor.solar_power",
    "sensor.battery_power",
    "sensor.washer_power",
)


def _load(tag: str, name: str) -> Any:
    return json.loads((FIXTURE_ROOT / tag / name).read_text(encoding="utf-8"))


def _pin_grid(entry: Any, grid_s: int = GRID_S) -> None:
    enabled, disabled = gate(float(grid_s), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(grid_s),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


async def _force_saves(hass: HomeAssistant, entry: Any) -> None:
    """Flush every store this tree keeps (delayed saves included)."""
    hub = entry.runtime_data
    writer = getattr(hub, "writer", None)
    if writer is not None and hasattr(writer, "async_flush"):
        await writer.async_flush()
    devices = getattr(hub, "devices", None)
    if devices is not None and hasattr(devices, "async_flush"):
        await devices.async_flush()
    captures = getattr(hub, "captures", None)
    if captures is not None and hasattr(captures, "_async_save"):
        await captures._async_save()
    learning = getattr(hub, "learning", None)
    if learning is not None and hasattr(learning, "_build_learning_store_data"):
        await learning._learning_store.async_save(
            learning._build_learning_store_data()
        )
    store = getattr(hub, "_profile_store", None)
    builder = getattr(hub, "_profile_store_data", None)
    if store is not None and builder is not None:
        await store.async_save(builder())
    await hass.async_block_till_done()


def _install_fixture(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    tag: str,
) -> None:
    """Seed every recorded store, the buffer and the restore cache."""
    stores = _load(tag, "stores.json")
    for key, value in stores.items():
        hass_storage[key] = copy.deepcopy(value)

    buffer_dir = Path(hass.config.path(BUFFER_DIR))
    buffer_dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(FIXTURE_ROOT / tag / "buffer.sqlite.gz", "rb") as src, open(
        hass.config.path(BUFFER_DIR, BUFFER_FILE), "wb"
    ) as dst:
        shutil.copyfileobj(src, dst)


def _add_entry(
    hass: HomeAssistant, tag: str
) -> MockConfigEntry:
    entry_data = _load(tag, "entry.json")
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=entry_data["entry_id"],
        title=entry_data["title"],
        unique_id=entry_data["unique_id"],
        data=entry_data["data"],
        options=entry_data["options"],
        version=entry_data["version"],
        minor_version=entry_data["minor_version"],
        subentries_data=[
            {
                "subentry_id": sub["subentry_id"],
                "subentry_type": sub["subentry_type"],
                "title": sub["title"],
                "unique_id": sub["unique_id"],
                "data": sub["data"],
            }
            for sub in entry_data["subentries"]
        ],
    )
    entry.add_to_hass(hass)
    return entry


def _pre_create_entities(
    hass: HomeAssistant, entry: Any, tag: str
) -> None:
    """Pre-create the recorded entity-registry rows for the entry."""
    registry = er.async_get(hass)
    for row in _load(tag, "entities.json"):
        reg_entry = registry.async_get_or_create(
            domain=row["domain"],
            platform=row["platform"],
            unique_id=row["unique_id"],
            config_entry=entry,
            config_subentry_id=row["config_subentry_id"],
        )
        if reg_entry.entity_id != row["entity_id"]:
            registry.async_update_entity(
                reg_entry.entity_id, new_entity_id=row["entity_id"]
            )


def _load_restore_cache(hass: HomeAssistant, tag: str) -> None:
    payload = _load(tag, "restore_state.json")["states"]
    # Drop the recorded registry ids: they belong to the generating install.
    # Without the key the helper re-derives it from the entity_id, which is what
    # the pre-created registry rows in this run provide.
    rs.async_get(hass)._async_load_stored_states(
        [
            {k: v for k, v in item.items() if k != "entity_registry_id"}
            for item in payload
        ]
    )


def _is_excluded(path: tuple[str, ...], tag: str) -> bool:
    """Evidence (D-10) and the swept capture are not recorded diffs."""
    if len(path) >= 3 and path[0] == "powerguesser.learning" and path[1] == "data":
        if path[2] in ("device_evidence", "evidence_failures"):
            return True
    if path[0] == "powerguesser.candidates" and "evidence" in path:
        return True
    # The capture still open at the restart closes as interrupted (08 D-08);
    # exactly these five fields change and no other capture record moves.
    index = _open_capture_index(tag)
    if (
        index is not None
        and len(path) == 5
        and path[:4] == (CAPTURES_STORE_KEY, "data", "captures", str(index))
    ):
        return path[4] in SWEEP_FIELDS
    return False


def _expected_device_additions(tag: str) -> set[tuple[str, ...]]:
    """Plan 14-01: every recorded device gains pending_merge and every recorded
    version gains merge; Plan 16-09: every recorded device also gains
    category_override. A predicate over the recorded store (next to ADDED_KEYS,
    not a widening of _is_excluded): a path is allowed only where the recorded
    record lacks that key, so a tag that already wrote it (0.5.0 may) expects
    nothing new there and a changed recorded value is still a recorded diff.
    """
    store = _load(tag, "stores.json").get("powerguesser.devices")
    if not store:
        return set()
    out: set[tuple[str, ...]] = set()
    for uuid, rec in store["data"]["devices"].items():
        base = ("powerguesser.devices", "data", "devices", str(uuid))
        if "pending_merge" not in rec:
            out.add(base + ("pending_merge",))
        if "category_override" not in rec:
            out.add(base + ("category_override",))
        for i, version in enumerate(rec.get("versions") or []):
            if "merge" not in version:
                out.add(base + ("versions", str(i), "merge"))
    return out


SWEEP_FIELDS = (
    "state",
    "reason_code",
    "gap_flagged",
    "resolved_at",
    "holdout_window_ms",
)


def _expected_state_additions(tag: str) -> set[tuple[str, ...]]:
    """Plan 26-13 (DET-11): the detector state now persists ``base_window``
    (the rolling household-base window) as an additive key.
    Plan 26.1-02 (D-14): it also persists ``overlap_resolved_by_device``.
    A recorded fixture that lacks one of them expects exactly that new key."""
    store = _load(tag, "stores.json").get("powerguesser.device_state")
    if not store:
        return set()
    detector = store.get("data", {}).get("detector") or {}
    return {
        ("powerguesser.device_state", "data", "detector", key)
        for key in ("base_window", "overlap_resolved_by_device")
        if key not in detector
    }


def _keyed_by(
    records: list[dict[str, Any]], key: str
) -> dict[str, dict[str, Any]]:
    """A list of store records as a mapping keyed by one id field (D-17)."""
    return {str(rec[key]): rec for rec in records}


_OPEN_INDEX: dict[str, int | None] = {}


def _open_capture_index(tag: str) -> int | None:
    if tag not in _OPEN_INDEX:
        store = _load(tag, "stores.json").get(CAPTURES_STORE_KEY)
        records = store["data"]["captures"] if store else []
        _OPEN_INDEX[tag] = next(
            (
                i
                for i, rec in enumerate(records)
                if rec.get("state") in ("recording", "resolving")
            ),
            None,
        )
    return _OPEN_INDEX[tag]


def _walk(
    expected: Any,
    actual: Any,
    path: tuple[str, ...],
    diffs: list[tuple[tuple[str, ...], Any, Any]],
    extras: list[tuple[str, ...]],
) -> None:
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            diffs.append((path, expected, actual))
            return
        for key, value in expected.items():
            if key not in actual:
                diffs.append((path + (str(key),), value, "<missing>"))
            else:
                _walk(value, actual[key], path + (str(key),), diffs, extras)
        for key in actual:
            if key not in expected:
                extras.append(path + (str(key),))
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            diffs.append((path, expected, actual))
            return
        if len(expected) != len(actual):
            diffs.append((path + ("<len>",), len(expected), len(actual)))
        for index, value in enumerate(expected):
            if index < len(actual):
                _walk(value, actual[index], path + (str(index),), diffs, extras)
        return
    if expected != actual:
        diffs.append((path, expected, actual))


def _compare(tag: str, expected: dict[str, Any], actual: dict[str, Any]) -> None:
    diffs: list[tuple[tuple[str, ...], Any, Any]] = []
    extras: list[tuple[str, ...]] = []
    _walk(expected, actual, (), diffs, extras)
    real_diffs = [d for d in diffs if not _is_excluded(d[0], tag)]
    real_extras = sorted(e for e in extras if not _is_excluded(e, tag))
    assert not real_diffs, "recorded keys changed:\n" + "\n".join(
        f"  {'.'.join(p)}: recorded={e!r} now={a!r}" for p, e, a in real_diffs
    )
    expected_extras = sorted(
        ADDED_KEYS[tag] | _expected_device_additions(tag) | _expected_state_additions(tag)
    )
    assert real_extras == expected_extras, (
        "unexpected added keys:\n" + "\n".join("  " + ".".join(p) for p in real_extras)
    )


async def _setup_fixture(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> Any:
    meta = _load(tag, "meta.json")
    freezer.move_to(datetime.fromisoformat(meta["time"]))
    energy_manager.data = copy.deepcopy(std_prefs)
    for entity_id in SOURCE_ENTITIES:
        async_set_power(hass, entity_id, "unavailable")

    _install_fixture(hass, hass_storage, tag)
    entry = _add_entry(hass, tag)
    _pre_create_entities(hass, entry, tag)
    _load_restore_cache(hass, tag)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    _pin_grid(entry)
    await hass.async_block_till_done()
    return entry


@pytest.mark.parametrize("tag", TAGS)
async def test_old_data_loads_unchanged(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """Every recorded key survives; only evidence and the open capture change."""
    meta = _load(tag, "meta.json")
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )

    # (0) the normal setup: the source model is not fatal.
    assert entry.runtime_data.model.fatal is False

    # (1) provenance. The generator's recorded hash is asserted against the
    # per-tag map (not by hashing the live file): the generator has evolved since
    # the older fixtures were produced, so only the recorded value can be checked.
    assert meta["manifest_version"] == tag
    assert meta["commit"] == COMMITS[tag]
    assert meta["generator_sha256"] == _FIXTURE_GENERATOR_SHA256_BY_TAG[tag]

    # (2a) the open capture: exactly the five writes of the restart sweep.
    recorded_store = _load(tag, "stores.json")
    if CAPTURES_STORE_KEY in recorded_store:
        recorded = recorded_store[CAPTURES_STORE_KEY]["data"]["captures"]
        now = hass_storage[CAPTURES_STORE_KEY]["data"]["captures"]
        open_id = next(
            rec["capture_id"]
            for rec in recorded
            if rec["state"] in ("recording", "resolving")
        )
        recorded_open = next(r for r in recorded if r["capture_id"] == open_id)
        swept = next(r for r in now if r["capture_id"] == open_id)
        press_start_ms = _iso_to_ms(recorded_open["press_start_ts"])
        assert press_start_ms is not None
        assert swept["state"] == "interrupted"
        assert swept["reason_code"] == "restart"
        assert swept["gap_flagged"] is True
        assert swept["resolved_at"] == meta["time"]
        assert swept["holdout_window_ms"] == [
            press_start_ms,
            press_start_ms + DEFAULT_CONFIG.live_max_open_s * 1000,
        ]
        for key, value in recorded_open.items():
            if key in SWEEP_FIELDS:
                continue
            assert swept[key] == value, key

    # (2b) a forced save of every manager, then the recorded-key comparison.
    await _force_saves(hass, entry)
    _compare(tag, _load(tag, "stores.json"), {
        key: value
        for key, value in hass_storage.items()
        if key.startswith("powerguesser.")
    })

    # (3) entity ids, unique ids and the energy total.
    registry = er.async_get(hass)
    for row in _load(tag, "entities.json"):
        reg_entry = registry.async_get(row["entity_id"])
        assert reg_entry is not None, row["entity_id"]
        assert reg_entry.unique_id == row["unique_id"], row["entity_id"]
    own = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert [e.entity_id for e in own if e.entity_id.endswith("_2")] == []
    energy_eid = meta["energy_entity"]
    recorded_energy = next(
        r for r in _load(tag, "entities.json") if r["entity_id"] == energy_eid
    )
    assert energy_eid.endswith("_2") is False
    energy_state = hass.states.get(energy_eid)
    assert energy_state is not None
    assert float(energy_state.state) == pytest.approx(
        float(recorded_energy["state"]), abs=1e-6
    )


# --------------------------------------------------------------------------
# the nine shapes are the nine the research names, and each one is the shape
# its own tag wrote (so a fixture from the wrong code cannot pass)
# --------------------------------------------------------------------------


def _buffer_channels(tag: str) -> list[tuple[str, str, str]]:
    """The (entity_id, role, kind) rows the fixture buffer recorded."""
    import sqlite3
    import tempfile

    with gzip.open(FIXTURE_ROOT / tag / "buffer.sqlite.gz", "rb") as src:
        data = src.read()
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        tmp.write(data)
        tmp.flush()
        conn = sqlite3.connect(tmp.name)
        try:
            return [
                (str(row[0]), str(row[1]), str(row[2]))
                for row in conn.execute("select entity_id, role, kind from channels")
            ]
        finally:
            conn.close()


def test_fixture_folders_are_the_nine_shapes() -> None:
    """The committed folders are exactly the nine stored shapes."""
    folders = sorted(
        p.name
        for p in FIXTURE_ROOT.iterdir()
        if p.is_dir() and p.name != "__pycache__"
    )
    assert len(folders) == 9
    assert folders == sorted(TAGS)


def test_fixtures_share_one_generator() -> None:
    """The four older fixtures record one generator SHA-256 (one generator made
    them); 0.4.0 records its own, because the current generator added the
    pending-proposal step that produced it; 0.5.0 records a third, because the
    generator then gained the guarded dismissal step; 0.6.1 records a fourth,
    because the generator then gained the guarded consent/options step; 0.7.0
    records 0.6.1's hash again, because its tree needed no new guard and
    generate_fixture.py ran unchanged; and 0.8.0 records a fifth, because it is
    the first panel-only tree and the generator grew the panel-only branch for
    it. Five distinct hashes across the nine folders."""
    older = {_load(tag, "meta.json")["generator_sha256"] for tag in OLDER_TAGS}
    assert older == {_FIXTURE_GENERATOR_SHA256}
    zero_four = _load("0.4.0", "meta.json")["generator_sha256"]
    assert zero_four == _FIXTURE_GENERATOR_SHA256_BY_TAG["0.4.0"]
    zero_five = _load("0.5.0", "meta.json")["generator_sha256"]
    assert zero_five == _FIXTURE_GENERATOR_SHA256_BY_TAG["0.5.0"]
    zero_six_one = _load("0.6.1", "meta.json")["generator_sha256"]
    assert zero_six_one == _FIXTURE_GENERATOR_SHA256_BY_TAG["0.6.1"]
    zero_seven = _load("0.7.0", "meta.json")["generator_sha256"]
    assert zero_seven == _FIXTURE_GENERATOR_SHA256_BY_TAG["0.7.0"]
    zero_eight = _load("0.8.0", "meta.json")["generator_sha256"]
    assert zero_eight == _FIXTURE_GENERATOR_SHA256_BY_TAG["0.8.0"]
    assert len(
        {
            _FIXTURE_GENERATOR_SHA256,
            zero_four,
            zero_five,
            zero_six_one,
            zero_seven,
            zero_eight,
        }
    ) == 5


def _assert_share_shapes(
    tag: str, candidates: list[dict[str, Any]], stores: dict[str, Any]
) -> None:
    """The shapes 0.6.1 introduced (Phase 21 D-17) and 0.7.0 repeats.

    Evidence v2, a captures store, the one dismissal tombstone, one pending
    proposal, and a share_upload Store holding a consent with a donor id next to
    non-empty entry options.
    """
    assert all(c["evidence"]["v"] == 2 for c in candidates), tag
    assert CAPTURES_STORE_KEY in stores, tag
    assert DISMISSALS_STORE_KEY in stores, tag
    dismissals = stores[DISMISSALS_STORE_KEY]["data"]["dismissals"]
    assert [d["id"] for d in dismissals] == ["fixture-dismissal"], tag
    device_records = stores["powerguesser.devices"]["data"]["devices"]
    pending = [
        rec for rec in device_records.values() if rec.get("pending_proposal")
    ]
    assert len(pending) == 1, tag
    assert SHARE_UPLOAD_STORE_KEY in stores, tag
    consent = stores[SHARE_UPLOAD_STORE_KEY]["data"]["consent"]
    assert consent is not None, tag
    assert consent["donor_id"], tag
    assert _load(tag, "entry.json")["options"], tag


def test_fixture_shapes_are_what_the_tag_wrote() -> None:
    """0.2.0 has no evidence and no captures store; 0.2.2 has evidence v1 and
    no captures store; 0.2.3 and 0.3.1 have a captures store; 0.4.0 has a
    captures store, evidence v2, no dismissal store and one pending proposal;
    0.5.0 has a captures store, evidence v2, a dismissals store holding exactly
    the one tombstone "fixture-dismissal" and one pending proposal; 0.6.1 has all
    of 0.5.0's shapes plus a share_upload Store holding a consent and non-empty
    entry options (Phase 21 D-17); 0.7.0's own code is this tree's code, so it
    writes every one of 0.6.1's shapes and no v1 evidence."""
    for tag in TAGS:
        stores = _load(tag, "stores.json")
        candidates = stores[CANDIDATES_STORE_KEY]["data"]["candidates"]
        assert candidates, tag
        if tag == "0.2.0":
            assert all("evidence" not in c for c in candidates), tag
            assert CAPTURES_STORE_KEY not in stores, tag
        elif tag == "0.2.2":
            assert all(c["evidence"]["v"] == 1 for c in candidates), tag
            assert CAPTURES_STORE_KEY not in stores, tag
        elif tag == "0.4.0":
            # 0.4.0's engine/learning/evidence.py sets EVIDENCE_VERSION = 2.
            assert all(c["evidence"]["v"] == 2 for c in candidates), tag
            assert CAPTURES_STORE_KEY in stores, tag
            assert DISMISSALS_STORE_KEY not in stores, tag
            device_records = stores["powerguesser.devices"]["data"]["devices"]
            pending = [
                rec
                for rec in device_records.values()
                if rec.get("pending_proposal")
            ]
            assert len(pending) == 1, tag
        elif tag == "0.5.0":
            assert all(c["evidence"]["v"] == 2 for c in candidates), tag
            assert CAPTURES_STORE_KEY in stores, tag
            assert DISMISSALS_STORE_KEY in stores, tag
            dismissals = stores[DISMISSALS_STORE_KEY]["data"]["dismissals"]
            assert [d["id"] for d in dismissals] == ["fixture-dismissal"], tag
            device_records = stores["powerguesser.devices"]["data"]["devices"]
            pending = [
                rec
                for rec in device_records.values()
                if rec.get("pending_proposal")
            ]
            assert len(pending) == 1, tag
        elif tag == "0.6.1":
            # Phase 21 D-17: the first fixture with a share consent and settings.
            _assert_share_shapes(tag, candidates, stores)
        elif tag == "0.7.0":
            # Phase 22 SET-07: 0.7.0 is the release the 0.8.0 beta upgrades from
            # and its own code is this tree's code, so it writes at least every
            # shape 0.6.1 writes (v2 evidence), never the v1 evidence the else
            # branch below asserts.
            _assert_share_shapes(tag, candidates, stores)
        elif tag == "0.8.0":
            # Plan 26-01 DET-07: 0.8.0 is the first panel-only tree and writes
            # every shape 0.7.0 writes, plus the L1/L2/L3 phase channels in the
            # buffer and a phase_share range on the confirmed device's state.
            _assert_share_shapes(tag, candidates, stores)
            channel_kinds = {
                (entity_id, role, kind)
                for entity_id, role, kind in _buffer_channels(tag)
            }
            for entity_id, role in (
                ("sensor.l1_power", "l1"),
                ("sensor.l2_power", "l2"),
                ("sensor.l3_power", "l3"),
            ):
                assert (entity_id, role, "phase") in channel_kinds, (tag, entity_id)
            device_records = stores["powerguesser.devices"]["data"]["devices"]
            states = [
                state
                for rec in device_records.values()
                for state in rec["versions"][0]["artefact"]["states"]
            ]
            assert states, tag
            assert any(
                isinstance(state.get("phase_share"), dict) for state in states
            ), tag
        else:
            assert all(c["evidence"]["v"] == 1 for c in candidates), tag
            assert CAPTURES_STORE_KEY in stores, tag


@pytest.mark.parametrize("tag", EVIDENCE_TAGS)
@pytest.mark.evidence_enabled
async def test_evidence_recompute_changes_evidence_only(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    inprocess_worker: None,
    tag: str,
) -> None:
    """The one recompute (11 D-08) rewrites every evidence block to this tree's
    version and changes nothing else; a second setup starts no further run."""
    from custom_components.powerguesser.engine.learning.evidence import (
        EVIDENCE_VERSION,
    )

    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    learning = entry.runtime_data.learning
    task = getattr(learning, "run_task", None)
    if task is not None:
        await task
    await hass.async_block_till_done()

    await _force_saves(hass, entry)
    _compare(
        tag,
        _load(tag, "stores.json"),
        {
            key: value
            for key, value in hass_storage.items()
            if key.startswith("powerguesser.")
        },
    )

    candidates = hass_storage[CANDIDATES_STORE_KEY]["data"]["candidates"]
    assert candidates
    decisions = hass_storage["powerguesser.review"]["data"]["decisions"]
    # Owned (confirmed to a device), merged or dismissed signatures are no longer
    # Review targets; their stale block is not recomputed and the panel reads the
    # device evidence instead.
    hidden = {
        signature_id
        for signature_id, decision in decisions.items()
        if decision.get("device_uuid") is not None
        or decision.get("status") in ("merged", "dismissed")
    }
    for candidate in candidates:
        signature_id = candidate["signature_id"]
        if signature_id in hidden:
            continue
        assert candidate["evidence"]["v"] == EVIDENCE_VERSION, signature_id

    # The confirmed device's own evidence was computed for its active version.
    device_uuid = _load(tag, "meta.json")["device_uuid"]
    learning_data = hass_storage["powerguesser.learning"]["data"]
    device_evidence = learning_data.get("device_evidence") or {}
    assert device_uuid in device_evidence, sorted(device_evidence)
    assert device_evidence[device_uuid]["v"] == EVIDENCE_VERSION

    evidence_before = json.dumps(
        [c.get("evidence") for c in candidates], sort_keys=True
    )
    device_evidence_before = json.dumps(
        learning_data.get("device_evidence"), sort_keys=True
    )

    # A second setup finds no target and starts nothing.
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry.entry_id)
    assert entry is not None
    assert getattr(entry.runtime_data.learning, "run_task", None) is None
    await _force_saves(hass, entry)
    after = hass_storage[CANDIDATES_STORE_KEY]["data"]["candidates"]
    assert json.dumps([c.get("evidence") for c in after], sort_keys=True) == (
        evidence_before
    )
    assert json.dumps(
        hass_storage["powerguesser.learning"]["data"].get("device_evidence"),
        sort_keys=True,
    ) == device_evidence_before


@pytest.mark.parametrize("tag", TAGS)
async def test_panel_answers_over_old_data(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_ws_client: Any,
    tag: str,
) -> None:
    """The panel is registered and the admin commands answer over the old data."""
    # Connect before the clock freezes: a frozen clock earlier than the access
    # token's `iat` makes the JWT look immature and the handshake fail.
    ws = await hass_ws_client(hass)
    await _setup_fixture(hass, hass_storage, energy_manager, std_prefs, freezer, tag)

    panels = hass.data[frontend.DATA_PANELS]
    panel = panels[panel_api.PANEL_URL_PATH]
    assert panel.require_admin is True

    bundle = panel_api.BUNDLE_PATH.read_bytes()
    expected_hash = hashlib.sha256(bundle).hexdigest()[: panel_api.HASH_LEN]

    await ws.send_json({"id": 1, "type": "powerguesser/info"})
    info = await ws.receive_json()
    assert info["success"], info
    assert info["result"]["bundle_hash"] == expected_hash

    await ws.send_json({"id": 2, "type": "powerguesser/review/list"})
    review = await ws.receive_json()
    assert review["success"], review
    listed = {
        row.get("signature_id") or row.get("id")
        for row in review["result"]["candidates"]
    }
    assert "sig-heater" in listed  # undecided
    assert "sig-toaster" in listed  # named

    await ws.send_json({"id": 3, "type": "powerguesser/devices/list"})
    devices = await ws.receive_json()
    assert devices["success"], devices
    assert len(devices["result"]["devices"]) == 1

    await ws.send_json({"id": 4, "type": "powerguesser/capture/state"})
    capture = await ws.receive_json()
    assert capture["success"], capture


# --------------------------------------------------------------------------
# (4) the 0.4.0 pending proposal survives, is readable, and Accepts safely
# --------------------------------------------------------------------------


def _next_ws_id() -> Any:
    i = 0
    while True:
        i += 1
        yield i


_WS_IDS = _next_ws_id()


async def _ws_send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_WS_IDS), **message})
    return await ws.receive_json()


async def test_040_pending_proposal_survives(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_ws_client: Any,
) -> None:
    """The 0.4.0 pending proposal loads with its proposed_at, the panel's device
    detail carries it, and Accept's expect guard appends a version (D-11, D-18)."""
    tag = "0.4.0"
    recorded = _load(tag, "stores.json")["powerguesser.devices"]["data"]["devices"]
    uuid, recorded_rec = next(
        (u, rec) for u, rec in recorded.items() if rec.get("pending_proposal")
    )
    recorded_proposal = recorded_rec["pending_proposal"]

    # Connect before the clock freezes: a frozen clock earlier than the access
    # token's `iat` makes the JWT look immature and the handshake fail.
    ws = await hass_ws_client(hass)
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    devices = entry.runtime_data.devices

    rec = devices.record(uuid)
    assert rec is not None
    assert rec["status"] == "confirmed"
    assert rec["pending_proposal"] == recorded_proposal

    detail = await _ws_send(
        ws, {"type": "powerguesser/devices/detail", "uuid": uuid}
    )
    assert detail["success"], detail
    proposal = detail["result"]["proposal"]
    assert proposal is not None, detail["result"]
    assert proposal["proposed_at"] == recorded_proposal["proposed_at"]
    assert proposal["proposed_at_ms"] == _iso_to_ms(recorded_proposal["proposed_at"])
    assert proposal["source"] == "learning"

    versions_before = len(rec["versions"])
    active_before = rec["active_v"]

    # A wrong expect answers conflict and applies nothing (T-13-04).
    wrong = await _ws_send(
        ws,
        {
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": "2026-01-01T00:00:00+00:00",
        },
    )
    assert wrong["success"] is False
    assert wrong["error"]["code"] == "conflict"
    rec = devices.record(uuid)
    assert rec["pending_proposal"] == recorded_proposal
    assert len(rec["versions"]) == versions_before

    # The proposal's own proposed_at appends version n+1 and activates it.
    ok = await _ws_send(
        ws,
        {
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": proposal["proposed_at"],
        },
    )
    assert ok["success"], ok
    rec = devices.record(uuid)
    assert rec["pending_proposal"] is None
    assert len(rec["versions"]) == versions_before + 1
    assert rec["active_v"] == active_before + 1


async def test_040_dismissals_empty(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """The 0.4.0 data has no dismissal store, and no tombstone appears (D-18)."""
    tag = "0.4.0"
    assert DISMISSALS_STORE_KEY not in _load(tag, "stores.json")
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    await _force_saves(hass, entry)
    store = hass_storage.get(DISMISSALS_STORE_KEY)
    records = (store or {}).get("data", {}).get("dismissals")
    assert not records, records


async def test_050_pending_proposal_and_dismissal_survive(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_ws_client: Any,
) -> None:
    """The 0.5.0 dismissal tombstone and pending proposal load as recorded, the
    panel's device detail carries the proposal, and Accept's expect guard appends
    a version (DISM-03, D-11, D-18)."""
    tag = "0.5.0"
    stores = _load(tag, "stores.json")
    recorded_dismissals = stores[DISMISSALS_STORE_KEY]["data"]["dismissals"]
    assert [d["id"] for d in recorded_dismissals] == ["fixture-dismissal"]
    recorded = stores["powerguesser.devices"]["data"]["devices"]
    uuid, recorded_rec = next(
        (u, rec) for u, rec in recorded.items() if rec.get("pending_proposal")
    )
    recorded_proposal = recorded_rec["pending_proposal"]

    # Connect before the clock freezes: a frozen clock earlier than the access
    # token's `iat` makes the JWT look immature and the handshake fail.
    ws = await hass_ws_client(hass)
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )

    # The dismissal: loaded as recorded, listed by the store, and still the same
    # one record after a forced save.
    dismissals = entry.runtime_data.dismissals
    assert dismissals.records() == recorded_dismissals
    assert [row["id"] for row in dismissals.tombstones()] == ["fixture-dismissal"]
    await _force_saves(hass, entry)
    saved = hass_storage[DISMISSALS_STORE_KEY]["data"]["dismissals"]
    assert saved == recorded_dismissals

    devices = entry.runtime_data.devices
    rec = devices.record(uuid)
    assert rec is not None
    assert rec["status"] == "confirmed"
    assert rec["pending_proposal"] == recorded_proposal

    detail = await _ws_send(
        ws, {"type": "powerguesser/devices/detail", "uuid": uuid}
    )
    assert detail["success"], detail
    proposal = detail["result"]["proposal"]
    assert proposal is not None, detail["result"]
    assert proposal["proposed_at"] == recorded_proposal["proposed_at"]
    assert proposal["proposed_at_ms"] == _iso_to_ms(recorded_proposal["proposed_at"])

    versions_before = len(rec["versions"])
    active_before = rec["active_v"]

    # A wrong expect answers conflict and applies nothing (T-13-04).
    wrong = await _ws_send(
        ws,
        {
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": "2026-01-01T00:00:00+00:00",
        },
    )
    assert wrong["success"] is False
    assert wrong["error"]["code"] == "conflict"
    rec = devices.record(uuid)
    assert rec["pending_proposal"] == recorded_proposal
    assert len(rec["versions"]) == versions_before

    # The proposal's own proposed_at appends version n+1 and activates it.
    ok = await _ws_send(
        ws,
        {
            "type": "powerguesser/devices/proposal/accept",
            "uuid": uuid,
            "expect": proposal["proposed_at"],
        },
    )
    assert ok["success"], ok
    rec = devices.record(uuid)
    assert rec["pending_proposal"] is None
    assert len(rec["versions"]) == versions_before + 1
    assert rec["active_v"] == active_before + 1


# --------------------------------------------------------------------------
# (4b) the 0.8.0 phase-gated legacy device survives the load unchanged
# (Plan 26-01, DET-07, D-14). Plans 26-04 and 26-14 extend this anchor: the
# legacy first-difference read, then the offered corrected-range update.
# --------------------------------------------------------------------------


async def test_080_phase_gated_device_survives(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """0.8.0's phase-gated Kettle loads unchanged and compiles into the detector.

    After the upgrade the Kettle keeps its name, active_v, every version and its
    active artefact byte-for-byte (as stored JSON), both energy totals equal
    the stored values, the active state keeps its 0.8.0 ``phase_share`` range
    with no ``share_basis`` stamp, the device is not ``model_error`` and the
    detector holds a compiled model for it; the pending proposal is still
    pending and unchanged.
    """
    tag = "0.8.0"
    meta = _load(tag, "meta.json")
    uuid = meta["device_uuid"]
    recorded_store = _load(tag, "stores.json")
    recorded_rec = recorded_store["powerguesser.devices"]["data"]["devices"][uuid]
    recorded_state = recorded_store["powerguesser.device_state"]["data"]
    recorded_proposal = recorded_rec["pending_proposal"]
    assert recorded_proposal is not None

    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    devices = entry.runtime_data.devices
    rec = devices.record(uuid)
    assert rec is not None
    assert rec["status"] == "confirmed"

    # Test 1: name, active_v, every version and the active artefact unchanged;
    # both energy totals equal the stored values.
    assert rec["name"] == recorded_rec["name"] == "Kettle"
    assert rec["active_v"] == recorded_rec["active_v"]
    assert rec["versions"] == recorded_rec["versions"]
    active_index = int(rec["active_v"]) - 1
    active = rec["versions"][active_index]["artefact"]
    assert active == recorded_rec["versions"][active_index]["artefact"]
    assert devices.energy_wh(uuid) == pytest.approx(
        recorded_state["energy_wh"][uuid], abs=1e-9
    )
    detector_state = devices._detector.state()
    assert detector_state["energy_wh"][uuid] == pytest.approx(
        recorded_state["detector"]["energy_wh"][uuid], abs=1e-9
    )

    # Test 2: the state carries 0.8.0's phase range and no basis stamp; the
    # device is not model_error and the detector holds a compiled model.
    states = active["states"]
    assert states
    assert all("share_basis" not in state for state in states)
    assert states[0]["phase_share"] == {
        "l1": [0.9, 1.0],
        "l2": [0.0, 0.05],
        "l3": [0.0, 0.05],
    }
    assert devices.unavailable_reason(uuid) != "model_error"
    detector = devices._detector
    assert uuid in detector._models
    compiled = detector._models[uuid]
    assert compiled.states[0].phase_share == (
        ("l1", 0.9, 1.0),
        ("l2", 0.0, 0.05),
        ("l3", 0.0, 0.05),
    )
    # Plan 26-04 (D-01): every 0.8.0 state is unstamped, so it keeps the
    # 0.8.0 first-difference read (whole_step False) after the upgrade.
    assert all(state.whole_step is False for state in compiled.states)

    # Test 3: the pending learning proposal (generator step 7b) is unchanged.
    assert rec["pending_proposal"] == recorded_proposal


async def test_080_phase_gated_device_offers_corrected_ranges(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    inprocess_worker: None,
    tmp_path: Path,
) -> None:
    """Plan 26-14 (DET-07, success criterion 2): after the 0.8.0 upgrade the
    device is unchanged until Accept; once the fixture's own pending proposal
    is discarded, the next run's range_refit stage offers the corrected phase
    ranges as a pending phase_range proposal, and Accept appends the stamped
    version with name, entity ids and energy totals unchanged."""
    tag = "0.8.0"
    meta = _load(tag, "meta.json")
    uuid = meta["device_uuid"]
    recorded_store = _load(tag, "stores.json")
    recorded_rec = recorded_store["powerguesser.devices"]["data"]["devices"][uuid]
    recorded_state = recorded_store["powerguesser.device_state"]["data"]
    recorded_proposal = recorded_rec["pending_proposal"]
    recorded_entities = _load(tag, "entities.json")

    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    hub = entry.runtime_data
    devices = hub.devices
    registry = er.async_get(hass)

    def _entity_ids() -> list[str]:
        return sorted(
            row["entity_id"]
            for row in recorded_entities
            if registry.async_get(row["entity_id"]) is not None
        )

    entity_ids_before = _entity_ids()
    assert entity_ids_before

    # (1) After load: name, active_v, versions, both energy totals and the
    # entity ids equal the stored values; the legacy read is kept.
    rec = devices.record(uuid)
    assert rec["name"] == recorded_rec["name"] == "Kettle"
    assert rec["active_v"] == recorded_rec["active_v"] == 1
    assert rec["versions"] == recorded_rec["versions"]
    assert devices.energy_wh(uuid) == pytest.approx(
        recorded_state["energy_wh"][uuid], abs=1e-9
    )
    assert devices._detector.state()["energy_wh"][uuid] == pytest.approx(
        recorded_state["detector"]["energy_wh"][uuid], abs=1e-9
    )
    assert all("share_basis" not in state for state in rec["versions"][0]["artefact"]["states"])
    assert devices.unavailable_reason(uuid) != "model_error"
    assert _entity_ids() == entity_ids_before

    # (2) The fixture's own pending learning proposal blocks the offer.
    sup = hub.learning
    assert rec["pending_proposal"] == recorded_proposal
    assert sup._range_refit_devices() == []

    # (3) Discard it through the shared backend with its expect token.
    await review_actions.async_discard_proposal(
        hub, uuid, expect=recorded_proposal["proposed_at"]
    )
    await hass.async_block_till_done()
    assert devices.record(uuid)["pending_proposal"] is None

    # (4) The next learning run's commit tail stores a phase_range proposal and
    # nothing about the device changes before Accept.
    created = "2026-11-22T00:00:00+00:00"
    await sup._async_range_refit_proposals(tmp_path, "run-014", created, False)
    await hass.async_block_till_done()
    rec = devices.record(uuid)
    proposal = rec["pending_proposal"]
    assert proposal is not None
    assert proposal["source"] == "phase_range"
    assert proposal["trained_at"] == created
    assert rec["active_v"] == 1
    assert rec["versions"] == recorded_rec["versions"]
    assert devices.energy_wh(uuid) == pytest.approx(
        recorded_state["energy_wh"][uuid], abs=1e-9
    )
    assert _entity_ids() == entity_ids_before
    art = proposal["artefact"]
    assert art["provenance"]["source"] == "phase_range"
    # The 0.8.0 fixture's 3-day buffer holds fewer than MIN_PHASE_RUNS (5)
    # training rows for the Kettle, so the D-22 dropped-check outcome applies:
    # the re-fitted state has phase_share None and provenance names it.
    assert art["provenance"]["phase_check_dropped"] == ["on"]
    assert art["states"][0]["phase_share"] is None
    assert "share_basis" not in art["states"][0]

    # (5) Accept through the shared backend with the expect token: version n+1
    # with source phase_range, active, stamped whole; identity and totals stay.
    new_v = await review_actions.async_accept_proposal(
        hub, uuid, expect=proposal["proposed_at"]
    )
    await hass.async_block_till_done()
    assert new_v == 2
    rec = devices.record(uuid)
    assert rec["active_v"] == 2
    assert rec["versions"][1]["source"] == "phase_range"
    assert rec["versions"][1]["artefact"]["provenance"]["source"] == "phase_range"
    assert rec["name"] == "Kettle"
    assert devices.energy_wh(uuid) == pytest.approx(
        recorded_state["energy_wh"][uuid], abs=1e-9
    )
    assert _entity_ids() == entity_ids_before
    assert devices.unavailable_reason(uuid) != "model_error"
    active_states = rec["versions"][1]["artefact"]["states"]
    assert active_states[0]["phase_share"] is None
    assert "share_basis" not in active_states[0]


@pytest.mark.parametrize("tag", TAGS)
async def test_backfill_store_absent_after_upgrade(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """No recorded release wrote a back-fill Store, and loading writes none (BKF-01)."""
    assert BACKFILL_STORE_KEY not in _load(tag, "stores.json")
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    # Setup does not save the back-fill Store: loading an old install writes nothing.
    store = hass_storage.get(BACKFILL_STORE_KEY)
    assert not (store or {}).get("data", {}).get("records"), store
    await _force_saves(hass, entry)
    store = hass_storage.get(BACKFILL_STORE_KEY)
    assert not (store or {}).get("data", {}).get("records"), store

    backfill = entry.runtime_data.backfill
    for uuid in entry.runtime_data.devices._devices:
        assert backfill.record_view(uuid) is None


@pytest.mark.parametrize("tag", TAGS)
async def test_learning_runs_store_absent_after_upgrade(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """No recorded release wrote a learning-runs Store, and loading writes none (D-35).

    The new history is not seeded from the old single ``last_attempt`` on upgrade, so
    it starts empty on every recorded tag.
    """
    assert RUN_HISTORY_STORE_KEY not in _load(tag, "stores.json")
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    store = hass_storage.get(RUN_HISTORY_STORE_KEY)
    assert not (store or {}).get("data", {}).get("runs"), store
    await _force_saves(hass, entry)
    store = hass_storage.get(RUN_HISTORY_STORE_KEY)
    assert not (store or {}).get("data", {}).get("runs"), store


# --------------------------------------------------------------------------
# (4b) the Phase 17 sharing settings start safe on every recorded tag (SC2)
# --------------------------------------------------------------------------


@pytest.mark.parametrize("tag", TAGS)
async def test_share_defaults_after_upgrade(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_ws_client: Any,
    aioclient_mock: Any,
    inprocess_worker: None,
    tag: str,
) -> None:
    """Over every recorded tag's data the sharing state is what that tag wrote,
    the options are unchanged and no upload request is made.

    Every tag up to 0.5.0 wrote no share_upload Store; 0.6.1 is the first whose
    generator recorded a consent against non-default options (Phase 21 D-17) and
    0.7.0 records the same shape, so HEAD reads either consent back field for
    field with no renewal. The share and back-fill state are read only through
    the panel's websocket commands. After eight days of time the upload endpoint
    is still unvisited: it is the only mock registered, and the mock records only
    a request that matched a registered one, so a zero count means exactly zero
    requests to it.
    """
    stores = _load(tag, "stores.json")
    recorded_options = _load(tag, "entry.json")["options"]
    recorded_devices = stores["powerguesser.devices"]["data"]["devices"]
    confirmed = [
        uuid for uuid, rec in recorded_devices.items() if rec.get("status") == "confirmed"
    ]
    assert confirmed, tag

    # The recorded tags whose generator gave a consent against non-default
    # options; every older tag wrote no share_upload Store at all.
    has_share = tag in ("0.6.1", "0.7.0", "0.8.0")
    recorded_consent = None
    if has_share:
        recorded_consent = stores[SHARE_UPLOAD_STORE_KEY]["data"]["consent"]
        assert recorded_consent is not None, tag
        assert recorded_options, tag
    else:
        assert SHARE_UPLOAD_STORE_KEY not in stores, tag

    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)

    # Connect before the clock freezes: a frozen clock earlier than the access
    # token's `iat` makes the JWT look immature and the handshake fail.
    ws = await hass_ws_client(hass)
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )

    # The options are what the tag recorded; the share keys are what it wrote.
    assert dict(entry.options) == recorded_options
    if has_share:
        assert entry.options[CONF_SHARE_WINDOW] is True
        assert CONF_SHARE_ENDPOINT not in entry.options
    else:
        assert CONF_SHARE_WINDOW not in entry.options
        assert CONF_SHARE_ENDPOINT not in entry.options

    # The share state is what the tag recorded: no consent up to 0.5.0, and the
    # 0.6.1 consent read back unchanged, with no renewal and so no upload.
    share = await _ws_send(ws, {"type": "powerguesser/share/state"})
    assert share["success"], share
    assert share["result"]["ok"] is True, share
    upload = share["result"]["state"]["upload"]
    if has_share:
        # The consent HEAD reads is the recorded one: the view carries its
        # derived fields, and the stored record is compared field for field below.
        consent_view = upload["consent"]
        assert consent_view is not None, upload
        assert consent_view["id8"] == recorded_consent["donor_id"][:8]
        assert consent_view["scope_window"] == recorded_consent["scope_window"]
        assert consent_view["schedule"] == recorded_consent["schedule_allowed"]
        assert consent_view["given_at_ms"] == _iso_to_ms(recorded_consent["given_at"])
        # The recorded status is blank; it loads as a present, empty status.
        status_view = upload["status"]
        assert status_view is not None, upload
        assert status_view["last_outcome"] is None
        assert status_view["failures"] == 0
        assert upload["renewal"] == []
    else:
        assert upload["consent"] is None
        assert upload["status"] is None
        assert upload["renewal"] == []

    # No back-fill record: the device detail answers an empty block, and the
    # state command answers conflict for a device with no job, preview or record.
    for uuid in confirmed:
        detail = await _ws_send(
            ws, {"type": "powerguesser/devices/detail", "uuid": uuid}
        )
        assert detail["success"], detail
        assert detail["result"]["backfill"] == {"record": None, "running": False}
        state = await _ws_send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
        assert state["success"] is False, state
        assert state["error"]["code"] == "conflict"

    # Eight days of time make no upload request, and the share Store is unchanged.
    freezer.tick(timedelta(days=8))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert aioclient_mock.call_count == 0

    await _force_saves(hass, entry)
    if has_share:
        # The recorded consent and status are still the stored ones, field for field.
        assert (
            hass_storage[SHARE_UPLOAD_STORE_KEY]["data"]
            == stores[SHARE_UPLOAD_STORE_KEY]["data"]
        )
    else:
        assert SHARE_UPLOAD_STORE_KEY not in hass_storage
    assert aioclient_mock.call_count == 0


# --------------------------------------------------------------------------
# (4c) the 0.6.1, 0.7.0 and 0.8.0 upgrades prove every setting and every store
# record survives, keyed by id, also after Configure was opened (Phase 21 D-17,
# Phase 22 SET-07, Phase 23 FLOW-03; REL-03 adjacency / empty / ordering)
# --------------------------------------------------------------------------

OPTION_TAGS = ("0.6.1", "0.7.0", "0.8.0")


@pytest.mark.parametrize("tag", OPTION_TAGS)
async def test_061_upgrade_keeps_every_option(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """Every option key the tag's own code recorded is present on this tree with
    an equal value, and no recorded key is dropped (D-17: every setting
    unchanged)."""
    recorded = _load(tag, "entry.json")
    recorded_options = recorded["options"]
    recorded_data = recorded["data"]
    assert recorded_options, f"the {tag} fixture records non-default options"

    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )

    missing = sorted(set(recorded_options) - set(entry.options))
    assert not missing, f"options dropped by the upgrade: {missing}"
    for key, value in recorded_options.items():
        assert entry.options[key] == value, (key, value, entry.options[key])
    missing_data = sorted(set(recorded_data) - set(entry.data))
    assert not missing_data, f"data keys dropped by the upgrade: {missing_data}"
    for key, value in recorded_data.items():
        assert entry.data[key] == value, (key, value, entry.data[key])
    options_before = copy.deepcopy(dict(entry.options))
    data_before = copy.deepcopy(dict(entry.data))

    # Opening Configure on the upgraded entry changes nothing (FLOW-03).
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "panel_available"
    assert hass.config_entries.options.async_progress() == []

    # A forced save must not rewrite any of them either.
    await _force_saves(hass, entry)
    assert dict(entry.options) == options_before
    assert dict(entry.data) == data_before
    for key, value in recorded_options.items():
        assert entry.options[key] == value, (key, value)
    for key, value in recorded_data.items():
        assert entry.data[key] == value, (key, value)


@pytest.mark.parametrize("tag", OPTION_TAGS)
async def test_061_store_records_survive_keyed_by_id(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    tag: str,
) -> None:
    """Candidates (by signature_id), device records (by uuid), captures (by
    capture id) and dismissals (by their id) compare equal as id-keyed mappings
    before and after setup, independent of storage order, and every store's
    version and minor_version are unchanged (D-17)."""
    recorded = _load(tag, "stores.json")
    entry = await _setup_fixture(
        hass, hass_storage, energy_manager, std_prefs, freezer, tag
    )
    # Configure was opened on the upgraded entry before the stores were saved:
    # it must not touch any of them (FLOW-03).
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    await _force_saves(hass, entry)
    now = {
        key: value
        for key, value in hass_storage.items()
        if key.startswith("powerguesser.")
    }

    # Every recorded store keeps its version and minor_version.
    for key, store in recorded.items():
        assert now[key]["version"] == store["version"], key
        assert now[key]["minor_version"] == store["minor_version"], key

    # Candidates, keyed by signature_id (the evidence block is recomputed, D-10).
    rec_cands = _keyed_by(
        recorded[CANDIDATES_STORE_KEY]["data"]["candidates"], "signature_id"
    )
    now_cands = _keyed_by(
        now[CANDIDATES_STORE_KEY]["data"]["candidates"], "signature_id"
    )
    assert set(now_cands) == set(rec_cands)
    for sig, rec in rec_cands.items():
        for key, value in rec.items():
            if key == "evidence":
                continue
            assert now_cands[sig][key] == value, (sig, key)

    # Devices, keyed by uuid. The upgrade adds pending_merge, category_override
    # and per-version merge where the recorded record lacks them (Plans 14-01,
    # 16-09); every other recorded field is unchanged.
    rec_devs = recorded["powerguesser.devices"]["data"]["devices"]
    now_devs = now["powerguesser.devices"]["data"]["devices"]
    assert set(now_devs) == set(rec_devs)
    device_additions = _expected_device_additions(tag)
    for uuid, rec in rec_devs.items():
        base = ("powerguesser.devices", "data", "devices", str(uuid))
        for key, value in rec.items():
            if key == "versions":
                for i, version in enumerate(value):
                    for vkey, vvalue in version.items():
                        vpath = base + ("versions", str(i), vkey)
                        if vpath in device_additions:
                            continue
                        assert now_devs[uuid]["versions"][i][vkey] == vvalue, vpath
                continue
            if base + (key,) in device_additions:
                continue
            assert now_devs[uuid][key] == value, base + (key,)

    # Captures, keyed by capture_id (the capture open at the restart is swept by
    # exactly SWEEP_FIELDS, 08 D-08).
    open_index = _open_capture_index(tag)
    open_id = (
        None
        if open_index is None
        else recorded[CAPTURES_STORE_KEY]["data"]["captures"][open_index]["capture_id"]
    )
    rec_caps = _keyed_by(
        recorded[CAPTURES_STORE_KEY]["data"]["captures"], "capture_id"
    )
    now_caps = _keyed_by(now[CAPTURES_STORE_KEY]["data"]["captures"], "capture_id")
    assert set(now_caps) == set(rec_caps)
    for cid, rec in rec_caps.items():
        for key, value in rec.items():
            if cid == open_id and key in SWEEP_FIELDS:
                continue
            assert now_caps[cid][key] == value, (cid, key)

    # Dismissals, keyed by their id.
    rec_dis = _keyed_by(
        recorded[DISMISSALS_STORE_KEY]["data"]["dismissals"], "id"
    )
    now_dis = _keyed_by(now[DISMISSALS_STORE_KEY]["data"]["dismissals"], "id")
    assert now_dis == rec_dis

    # The learning run history started empty (Phase 20 D-35): no other store is
    # emptied, and this one is absent.
    assert RUN_HISTORY_STORE_KEY not in recorded
    assert not (now.get(RUN_HISTORY_STORE_KEY) or {}).get("data", {}).get("runs")


# --------------------------------------------------------------------------
# (5) no machine path and no secret path in any committed fixture file
# --------------------------------------------------------------------------

POSIX_PATH = re.compile(r"(?<![A-Za-z0-9.:/_-])/[A-Za-z0-9._-]+/[A-Za-z0-9._/-]+")
DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]{1,2}[A-Za-z0-9._-]+")
LEAD_ROOT = re.compile(
    rb"(?<![A-Za-z0-9.])/(tmp|home|Users|root|mnt|builds|var|opt|workspace)/"
)
PYTEST_TMP = re.compile(rb"pytest-of-|pytest-\d")


def _scan(text: str) -> list[str]:
    findings = []
    for match in POSIX_PATH.finditer(text):
        findings.append(match.group(0))
    for match in DRIVE_PATH.finditer(text):
        findings.append(match.group(0))
    return findings


def _buffer_texts(path: Path) -> list[str]:
    import sqlite3
    import tempfile

    with gzip.open(path, "rb") as src:
        data = src.read()
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        tmp.write(data)
        tmp.flush()
        conn = sqlite3.connect(tmp.name)
        try:
            table_names = [
                row[0]
                for row in conn.execute(
                    "select name from sqlite_master where type='table'"
                )
            ]
            texts: list[str] = []
            for table in table_names:
                for row in conn.execute(f"select * from {table}"):
                    for value in row:
                        if isinstance(value, str):
                            texts.append(value)
            return texts
        finally:
            conn.close()


@pytest.mark.parametrize("tag", TAGS)
def test_fixture_files_hold_no_machine_path(tag: str) -> None:
    """No fixture file carries a machine path (T-12-10)."""
    folder = FIXTURE_ROOT / tag
    findings: list[str] = []
    for path in sorted(folder.iterdir()):
        if path.name == "buffer.sqlite.gz":
            texts = _buffer_texts(path)
        else:
            raw = path.read_bytes()
            texts = [raw.decode("utf-8", "replace")]
        for text in texts:
            findings.extend(_scan(text))
        raw = path.read_bytes()
        for match in LEAD_ROOT.finditer(raw):
            findings.append(f"{path.name}: root {match.group(0)!r}")
        for match in PYTEST_TMP.finditer(raw):
            findings.append(f"{path.name}: {match.group(0)!r}")
    assert findings == [], findings

    # The same function reports planted paths and spares an URL and an entity id.
    probes = [
        "/" + "tmp" + "/pg-one/two",
        "C:" + "\\" + "Users" + "\\" + "someone" + "\\" + "x",
    ]
    for probe in probes:
        assert _scan(probe), probe
    assert _scan("http://llm.test/v1") == []
    assert _scan("sensor.grid_power") == []
