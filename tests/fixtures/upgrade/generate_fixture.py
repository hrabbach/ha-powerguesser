"""Generate an upgrade fixture by running a released tag's own code (D-09).

This module is *not* collected here (its file name does not match ``test_*.py``).
To generate a fixture it is copied byte-for-byte into a tag's own tree as
``tests/ha/test_generate_upgrade_fixture.py`` and run with that tree's code and
its own ``tests/conftest.py`` helpers, so what is recorded is what the released
code writes.

Every tag-specific difference is a capability lookup on the tree (the
captures services, the evidence helpers, the proposal surface, the review
backends), never the tag name, so one committed file produces every folder.
The options-flow helper ``async_open_options_step`` was retired in 0.8.0
(Phase 23); a tree without it is **panel-only**: there the generator names and
dismisses candidates through the tree's own ``review_actions`` panel backends,
and (0.8.0 first) maps the three synthetic phase sensors before filling the
buffer so the buffer carries L1, L2 and L3 phase channels, and gives the
confirmed Kettle candidate a ``phase_share`` range on L1 before the tag's own
``async_confirm_candidate`` stores it. No basis stamp is added (0.8.0 knows
none). Older trees keep the options-flow path, the phase-less buffer and the
null phase share byte-for-byte. This file's SHA-256 is recorded in every
fixture's ``meta.json``; the panel-only branch makes it a fifth distinct
generator hash.

Environment:
    PG_FIXTURE_OUT   directory to write the fixture into (created if missing)
    PG_FIXTURE_TAG   the release tag being generated (must equal manifest.version)
    PG_FIXTURE_SHA   the commit the tag resolves to

The recorded folder holds ``stores.json`` (every ``powerguesser.*`` Store),
``entry.json``, ``entities.json``, ``restore_state.json``, ``buffer.sqlite.gz``
and ``meta.json``.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import restore_state as rs
from homeassistant.helpers.json import JSONEncoder
from homeassistant.util import dt as dt_util

from custom_components.powerguesser.const import (
    BUFFER_DIR,
    BUFFER_FILE,
    DOMAIN,
)
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate

import tests.conftest as _conftest
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_seed_shadow_set,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
    seed_validation_report,
)
from tests.fixtures.learning.synth import SynthSpec, generate

# Capability lookup (never a tag-name check): 0.8.0 retired the options flow
# (Phase 23), so a tree without the options-flow helper is panel-only.
_OPEN_OPTIONS_STEP = getattr(_conftest, "async_open_options_step", None)
PANEL_ONLY = _OPEN_OPTIONS_STEP is None

# One fixed instant for every write, so every key this tag derives from the
# clock (usable_days.computed_at, capture timestamps) is reproducible.
FROZEN = datetime(2026, 11, 21, 23, 0, 0, tzinfo=timezone.utc)
END_MS = int(FROZEN.timestamp() * 1000)
GRID_S = 30
# Panel-only trees (0.8.0 first) carry the three phase channels so the
# confirmed Kettle can hold a phase-gated state learned with 0.8.0's
# first-difference read; older trees keep the phase-less buffer byte-for-byte.
SPEC = SynthSpec(days=3, interval_s=(30.0, 30.0), phases=PANEL_ONLY)
GENERATOR = Path(__file__).resolve()

# The phase range the panel-only generator writes onto the Kettle candidate
# before the tag's own confirm stores it. The synthetic kettle sits on L1
# (tests/fixtures/learning/synth.py: l1 = base/3 + kettle), so its step is
# almost all L1. 0.8.0 knows no share_basis stamp, so none is added.
KETTLE_PHASE_SHARE = {"l1": [0.9, 1.0], "l2": [0.0, 0.05], "l3": [0.0, 0.05]}

CANDIDATES = [
    make_switched_candidate("sig-kettle", "Kettle", rise_w=2000.0),
    make_switched_candidate("sig-toaster", "Toaster", rise_w=800.0),
    make_switched_candidate("sig-iron", "Iron", rise_w=1200.0),
    make_switched_candidate("sig-heater", "Heater", rise_w=1500.0),
]

if PANEL_ONLY:
    # Land the range on the candidate the tag tree's own make_switched_candidate
    # returned (the state dict is shared with its fingerprint), before the
    # candidate is seeded and confirmed.
    for _kettle_state in CANDIDATES[0]["states"]:
        _kettle_state["phase_share"] = {
            key: list(value) for key, value in KETTLE_PHASE_SHARE.items()
        }

STORE_KEYS = (
    "powerguesser.profile",
    "powerguesser.learning",
    "powerguesser.candidates",
    "powerguesser.consent",
    "powerguesser.review",
    "powerguesser.review_sessions",
    "powerguesser.captures",
    "powerguesser.shadow",
    "powerguesser.validation",
    "powerguesser.devices",
    "powerguesser.device_state",
)


# --------------------------------------------------------------------------
# helpers (mirror the patterns of tests/ha/test_device_sensors.py and
# tests/ha/test_capture_lifecycle.py, using this tag's own conftest helpers)
# --------------------------------------------------------------------------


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


def _set_available(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)


def _set_unavailable(hass: HomeAssistant) -> None:
    for entity_id in (
        "sensor.grid_power",
        "sensor.solar_power",
        "sensor.battery_power",
        "sensor.washer_power",
    ):
        async_set_power(hass, entity_id, "unavailable")


def _candidate_expect(hub: Any, sig_id: str) -> str:
    """The stale-candidate token of a visible candidate, from the tree itself."""
    from custom_components.powerguesser import review_actions

    cand = review_actions.find_candidate(hub, sig_id)
    assert cand is not None, f"candidate {sig_id} is not visible"
    return review_actions.candidate_token(hub, cand)


async def _enable_phase_channels(hass: HomeAssistant, entry: Any) -> None:
    """Map the three synthetic phase sensors before the buffer is filled.

    0.8.0 reads the phase mapping from the entry options and its own rebuild
    (scheduled by the option update) creates the L1/L2/L3 phase channels in the
    buffer, so the synthetic rows written next carry phase data.
    """
    from custom_components.powerguesser import const as _const

    options = dict(entry.options)
    for name, entity_id in (
        ("CONF_PHASE_L1", "sensor.l1_power"),
        ("CONF_PHASE_L2", "sensor.l2_power"),
        ("CONF_PHASE_L3", "sensor.l3_power"),
    ):
        options[getattr(_const, name)] = entity_id
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()


async def _name_candidate(
    hass: HomeAssistant, entry: Any, sig_id: str, name: str
) -> None:
    if PANEL_ONLY:
        from custom_components.powerguesser import review_actions

        hub = entry.runtime_data
        expect = _candidate_expect(hub, sig_id)
        await review_actions.async_rename_candidate(
            hub, sig_id, name, expect=expect
        )
        await hass.async_block_till_done()
        return
    res = await _OPEN_OPTIONS_STEP(hass, entry, "review")
    res_cand = await hass.config_entries.options.async_configure(
        res["flow_id"], {"candidate": sig_id}
    )
    res_form = await hass.config_entries.options.async_configure(
        res_cand["flow_id"], {"next_step_id": "rename"}
    )
    await hass.config_entries.options.async_configure(
        res_form["flow_id"], {"name": name}
    )


async def _dismiss_candidate(
    hass: HomeAssistant, entry: Any, sig_id: str
) -> None:
    if PANEL_ONLY:
        from custom_components.powerguesser import review_actions

        hub = entry.runtime_data
        expect = _candidate_expect(hub, sig_id)
        await review_actions.async_dismiss_candidate(
            hub, sig_id, expect=expect
        )
        await hass.async_block_till_done()
        return
    res = await _OPEN_OPTIONS_STEP(hass, entry, "review")
    res_cand = await hass.config_entries.options.async_configure(
        res["flow_id"], {"candidate": sig_id}
    )
    # async_step_dismiss performs the dismissal and returns the review form.
    await hass.config_entries.options.async_configure(
        res_cand["flow_id"], {"next_step_id": "dismiss"}
    )


def _has_captures(hass: HomeAssistant) -> bool:
    try:
        return hass.services.has_service(DOMAIN, "capture_window")
    except Exception:
        return False


def _widened_proposal(active: Mapping[str, Any], gate_basis: str) -> dict[str, Any]:
    """The active artefact with one state's rise box 50 W wider, plus the gate.

    The D-17 gate is attached to the artefact (the shape Plan 05-06 reads), so
    the proposal is a plausible learning-run one; widening the box makes it
    differ from the active version so it is a genuine new proposal.
    """
    proposed = json.loads(json.dumps(active))
    states = proposed.get("states") or []
    if states:
        box = dict(states[0].get("rise_w") or {})
        hi = box.get("hi")
        if isinstance(hi, (int, float)):
            box["hi"] = hi + 50.0
        states[0]["rise_w"] = box
    proposed["proposal_gate"] = {
        "passed": True,
        "active_S": 0.5,
        "proposed_S": 0.5,
        "basis": gate_basis,
    }
    return proposed


async def _force_saves(hass: HomeAssistant, entry: Any) -> None:
    """Flush every store this tag keeps (delayed saves included)."""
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


# --------------------------------------------------------------------------
# the generator
# --------------------------------------------------------------------------


@pytest.mark.evidence_enabled
async def test_generate_upgrade_fixture(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    inprocess_worker: None,
) -> None:
    """Drive one released tag's code and record the stores it writes."""
    out = Path(os.environ["PG_FIXTURE_OUT"])
    tag = os.environ["PG_FIXTURE_TAG"]
    sha = os.environ["PG_FIXTURE_SHA"]

    manifest = json.loads(
        (GENERATOR.parents[2] / "custom_components/powerguesser/manifest.json").read_text(
            encoding="utf-8"
        )
    )
    assert manifest["version"] == tag, (
        f"tree manifest version {manifest['version']} != PG_FIXTURE_TAG {tag}"
    )

    out.mkdir(parents=True, exist_ok=True)

    freezer.move_to(FROZEN)
    energy_manager.data = std_prefs
    _set_available(hass)

    # 1. First setup: no candidates yet, so the evidence hook has no target and
    #    nothing runs against the empty buffer.
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()

    # 1b. Panel-only trees (0.8.0 first): map the three synthetic phase sensors
    #     before the buffer is filled, so the tag's own rebuild creates the
    #     L1/L2/L3 phase channels and the rows written in step 2 carry phase
    #     data. Older trees keep the phase-less buffer byte-for-byte.
    if PANEL_ONLY:
        await _enable_phase_channels(hass, entry)
        _pin_grid(entry)
        await hass.async_block_till_done()

    # 2. A short synthetic buffer with kettle runs.
    truth = generate(SPEC, END_MS)
    await async_fill_synth_buffer(hass, entry, SPEC, end_ms=END_MS)

    # 3. LLM configuration and consent (the learning store keys are written by
    #    this tag's own writer builders below).
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass)

    # 4. A seeded validation report and a shadow set through this tag's helpers.
    seed_validation_report(hass_storage, _validation_report())
    await async_seed_shadow_set(
        hass,
        entry,
        artefacts=[_shadow_artefact()],
        links=[{"entity_id": "sensor.washer_power", "signature_id": "sig-kettle"}],
        created=FROZEN.isoformat(),
    )

    # 5. Seed the candidates in the store, then reload: the reload is the start
    #    the test repeats. It loads the candidates, runs the evidence refresh
    #    in-process (where this tag has it) over the filled buffer and computes
    #    usable_days at the frozen clock. Sources are unavailable so nothing
    #    live moves and no sample reaches the hub.
    seed_candidates(hass_storage, CANDIDATES)
    _set_unavailable(hass)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_get_entry(entry.entry_id)
    assert entry is not None
    _pin_grid(entry)
    await hass.async_block_till_done()
    learning = entry.runtime_data.learning
    task = getattr(learning, "run_task", None)
    if task is not None:
        await task
    await hass.async_block_till_done()

    # 6. Review actions: confirm one, name one, dismiss one, leave one undecided.
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    await _name_candidate(hass, entry, "sig-toaster", "Toaster")
    await _dismiss_candidate(hass, entry, "sig-iron")

    # 7. A non-zero energy total on the confirmed device, shown by its sensor.
    ent_reg = er.async_get(hass)
    device_sub = next(
        s for s in entry.get_subentries_of_type("device") if s.title == "Kettle"
    )
    dev_uuid = device_sub.data["device_uuid"]
    energy_eid = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{dev_uuid}_energy"
    )
    assert energy_eid is not None
    entry.runtime_data.devices.raise_energy_floor(dev_uuid, 1234.5)
    await hass.async_block_till_done()
    assert float(hass.states.get(energy_eid).state) > 0.0

    # 7b. A pending learning-run proposal (D-11). The proposal surface arrives
    #     with 0.4.0; the hasattr guard keeps the older trees regenerating the
    #     same stores byte-for-byte. The proposed artefact is the confirmed
    #     device's active one with its rise box widened, plus the D-17 gate; no
    #     ``source`` is given, so the proposal keeps exactly the LLM path's five
    #     keys. GATE_BASIS is imported inside the guard so the module imports stay
    #     what every older tag already satisfies.
    devices = entry.runtime_data.devices
    if hasattr(devices, "async_set_proposal"):
        from custom_components.powerguesser.engine.learning.score import (
            GATE_BASIS,
        )

        active = devices.record(dev_uuid)["versions"][0]["artefact"]
        await devices.async_set_proposal(
            dev_uuid,
            _widened_proposal(active, GATE_BASIS),
            run_id="fixture-run",
            proposed_at=FROZEN.isoformat(),
            trained_at=FROZEN.isoformat(),
        )
        await hass.async_block_till_done()

    # 7c. One occurrence dismissal (DISM-03). The dismissals Store arrives with
    #     0.5.0; the guard keeps the older trees regenerating the same stores
    #     byte-for-byte. The tombstone has the shape 0.5.0's review_actions writes
    #     (its physical time, owner and provenance), and a fixed id so the
    #     fixture is deterministic. It is taken from the last kettle run: each
    #     element of ``truth.kettle_runs`` is the pair (start_ms, end_ms).
    dismissals = getattr(entry.runtime_data, "dismissals", None)
    if dismissals is not None and hasattr(dismissals, "async_add"):
        start_ms, end_ms = truth.kettle_runs[-1]
        dur_s = (end_ms - start_ms) / 1000.0
        await dismissals.async_add(
            {
                "id": "fixture-dismissal",
                "start_ms": start_ms,
                "dur_s": dur_s,
                "step_ms": 30000,
                "step_w": 2000.0,
                "energy_wh": round(2000.0 * dur_s / 3600, 1),
                "captured": False,
                "capture_ids": [],
                "owner": {"kind": "device", "id": dev_uuid},
                "dismissed_at": FROZEN.isoformat(),
            }
        )
        await hass.async_block_till_done()

    # 7d. Non-default options and a share consent (Phase 21 D-17). The sharing
    #     surface arrives with 0.6.0; the guard keeps the older trees regenerating
    #     the same stores byte-for-byte. The options go in first: every learning
    #     options-flow key this tree's own const module defines gets a valid
    #     non-default value, except that the learning schedule stays off (so no
    #     run starts during the flush) and the share endpoint keeps its default (a
    #     custom value would have to pass this repo's fixture leak scan). In
    #     older trees the phase-mapping keys (and invert_phases) are left out: a
    #     change to them triggers a model rebuild that writes phase channels into
    #     the buffer, whose rows then sit in the SQLite WAL and are missed by the
    #     buffer copy below (IN-08). A panel-only tree already carried its phase
    #     mapping from step 1b, so it keeps those options here (they are
    #     unchanged, so no rebuild is triggered). A fresh consent is then recorded
    #     against exactly those options, so this tree and HEAD both read it with
    #     no renewal. The options are fixed, so only the consent's random donor
    #     id and upload offset differ between two runs.
    share_upload = getattr(entry.runtime_data, "share_upload", None)
    if share_upload is not None and hasattr(share_upload, "async_give_consent"):
        import yarl
        from custom_components.powerguesser import const as _const
        from custom_components.powerguesser.engine.export.schema import (
            SCHEMA_VERSION,
        )
        from custom_components.powerguesser.share_upload import resolve_endpoint

        options: dict[str, Any] = dict(entry.options) if PANEL_ONLY else {}
        for _name, _value in (
            ("CONF_SHARE_NAMES", True),
            ("CONF_MAX_TOKENS", 64000),
            ("CONF_RUN_INPUT_TOKENS", 400000),
            ("CONF_RUN_OUTPUT_TOKENS", 320000),
            ("CONF_MONTH_INPUT_TOKENS", 3000000),
            ("CONF_MONTH_OUTPUT_TOKENS", 900000),
            ("CONF_PRICE_INPUT", 3.0),
            ("CONF_PRICE_OUTPUT", 15.0),
            ("CONF_MONTH_COST_LIMIT", 25.0),
            ("CONF_SCHEDULE", "off"),
            ("CONF_SCHEDULE_WEEKDAY", "mon"),
            ("CONF_SCHEDULE_TIME", "04:30:00"),
            ("CONF_TRUNCATION_GUARD", False),
            ("CONF_VALIDATE_AFTER_LEARNING", True),
            ("CONF_SHARE_WINDOW", True),
        ):
            _key = getattr(_const, _name, None)
            if _key is not None:
                options[_key] = _value
        hass.config_entries.async_update_entry(entry, options=options)
        await hass.async_block_till_done()
        url = resolve_endpoint(entry.options)
        assert url is not None, "the default share endpoint must resolve"
        await share_upload.async_give_consent(
            consent_text_version=_const.CONSENT_TEXT_VERSION,
            schema_version=SCHEMA_VERSION,
            host=yarl.URL(url).host,
        )
        await hass.async_block_till_done()

    # 8. Captures (0.2.3 and later): one finished window capture over a kettle
    #    run, then one live capture left recording.
    if _has_captures(hass):
        start_ms, end_ms = truth.kettle_runs[0]
        await hass.services.async_call(
            DOMAIN,
            "capture_window",
            {
                "start": _iso(start_ms),
                "end": _iso(end_ms),
                "label": "kettle run",
                "target_type": "new_device",
                "target": "Capture device",
            },
            blocking=True,
            return_response=True,
        )
        await hass.async_block_till_done()
        await hass.services.async_call(
            DOMAIN,
            "capture_start",
            {"label": "live", "target_type": "new_device", "target": "Live device"},
            blocking=True,
            return_response=True,
        )
        await hass.async_block_till_done()

    # 9. Flush every delayed save and record.
    await _force_saves(hass, entry)

    _write_fixture(hass, entry, hass_storage, out, tag, sha, energy_eid, dev_uuid)


def _validation_report() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "status": "ok",
        "reason": None,
        "generated_at": FROZEN.isoformat(),
    }


def _shadow_artefact() -> dict[str, Any]:
    cand = make_switched_candidate("sig-washer", "Washer", rise_w=2000.0)
    return {
        "signature_id": cand["signature_id"],
        "label": cand["label"],
        "kind": cand["kind"],
        "fingerprint": cand["fingerprint"],
        "states": cand["states"],
        "session": None,
    }


def _iso(ms: int) -> str:
    return dt_util.utc_from_timestamp(ms / 1000.0).isoformat()


def _verify_buffer_copy(source_path: Path, gz_path: Path) -> None:
    """IN-08: prove the copied buffer holds every row the live database holds.

    ``buffer.sqlite`` is copied on its own out of a WAL-mode database while the
    integration is still loaded, so any content still in the ``-wal`` journal
    would be silently missing from the copy (the file copy reads the main
    database only). Read the copy and the live database (main + WAL) and fail the
    generator on a per-table row-count mismatch, instead of shipping a stale
    fixture the upgrade tests would then treat as ground truth. Both connections
    are opened ``mode=ro``, so neither file is modified: the copy's bytes stay
    exactly the live file's bytes.
    """

    def counts(path: Path, *, uri: bool) -> dict[str, int]:
        conn = sqlite3.connect(
            f"file:{path}?mode=ro" if uri else str(path), uri=uri
        )
        try:
            tables = [
                row[0]
                for row in conn.execute(
                    "select name from sqlite_master where type='table'"
                )
            ]
            return {
                table: conn.execute(
                    f"select count(*) from {table}"
                ).fetchone()[0]
                for table in tables
            }
        finally:
            conn.close()

    with gzip.open(gz_path, "rb") as src:
        copied = src.read()
    with tempfile.NamedTemporaryFile(suffix=".sqlite") as tmp:
        tmp.write(copied)
        tmp.flush()
        copied_counts = counts(Path(tmp.name), uri=False)

    try:
        live_counts = counts(source_path, uri=True)
    except sqlite3.Error as err:
        raise AssertionError(
            f"could not read the live buffer {source_path} for the copy check: {err}"
        ) from err

    assert live_counts == copied_counts, (
        "the copied buffer is missing rows the live database holds "
        f"(live={live_counts}, copy={copied_counts}); the WAL was not checkpointed"
    )


def _write_fixture(
    hass: HomeAssistant,
    entry: Any,
    hass_storage: dict[str, Any],
    out: Path,
    tag: str,
    sha: str,
    energy_eid: str,
    dev_uuid: str,
) -> None:
    stores = {
        key: value
        for key, value in hass_storage.items()
        if key.startswith("powerguesser.")
    }
    (out / "stores.json").write_text(
        json.dumps(stores, indent=1, sort_keys=True), encoding="utf-8"
    )

    subentries = [
        {
            "subentry_id": sub.subentry_id,
            "subentry_type": sub.subentry_type,
            "title": sub.title,
            "unique_id": sub.unique_id,
            "data": dict(sub.data),
        }
        for sub in entry.subentries.values()
    ]
    entry_data = {
        "version": entry.version,
        "minor_version": entry.minor_version,
        "entry_id": entry.entry_id,
        "domain": entry.domain,
        "title": entry.title,
        "unique_id": entry.unique_id,
        "data": dict(entry.data),
        "options": dict(entry.options),
        "subentries": subentries,
    }
    (out / "entry.json").write_text(
        json.dumps(entry_data, indent=1, sort_keys=True), encoding="utf-8"
    )

    registry = er.async_get(hass)
    rows: list[dict[str, Any]] = []
    for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        state = hass.states.get(reg_entry.entity_id)
        rows.append(
            {
                "entity_id": reg_entry.entity_id,
                "unique_id": reg_entry.unique_id,
                "domain": reg_entry.domain,
                "platform": reg_entry.platform,
                "config_subentry_id": reg_entry.config_subentry_id,
                "disabled_by": reg_entry.disabled_by,
                "state": None if state is None else state.state,
                "unit": (
                    None
                    if state is None
                    else state.attributes.get("unit_of_measurement")
                ),
            }
        )
    rows.sort(key=lambda r: r["entity_id"])
    (out / "entities.json").write_text(
        json.dumps(rows, indent=1, sort_keys=True), encoding="utf-8"
    )

    # The restore cache the entities wrote in this session, in the stored-state
    # shape (homeassistant.helpers.restore_state.StoredState).
    restore_data = rs.async_get(hass)
    stored: list[dict[str, Any]] = []
    seen: set[str] = set()
    for collection in (
        restore_data.last_states_by_entity_id,
        restore_data.last_states_by_entity_registry_id,
    ):
        for stored_state in collection.values():
            entity_id = stored_state.state.entity_id
            if entity_id in seen:
                continue
            seen.add(entity_id)
            last_seen = stored_state.last_seen
            stored.append(
                {
                    "state": stored_state.state.as_dict(),
                    "extra_data": stored_state.extra_data,
                    "last_seen": (
                        last_seen.isoformat() if last_seen is not None else None
                    ),
                    "entity_registry_id": stored_state.entity_registry_id,
                }
            )
    stored.sort(key=lambda item: item["state"]["entity_id"])
    (out / "restore_state.json").write_text(
        json.dumps({"states": stored}, cls=JSONEncoder, indent=1, sort_keys=True),
        encoding="utf-8",
    )

    buffer_path = Path(hass.config.path(BUFFER_DIR, BUFFER_FILE))
    with open(buffer_path, "rb") as src, gzip.open(
        out / "buffer.sqlite.gz", "wb"
    ) as dst:
        shutil.copyfileobj(src, dst)
    _verify_buffer_copy(buffer_path, out / "buffer.sqlite.gz")

    meta = {
        "tag": tag,
        "commit": sha,
        "time": FROZEN.isoformat(),
        "grid_s": GRID_S,
        "generator_sha256": hashlib.sha256(GENERATOR.read_bytes()).hexdigest(),
        "manifest_version": tag,
        "energy_entity": energy_eid,
        "device_uuid": dev_uuid,
        "buffer": "buffer.sqlite.gz",
    }
    (out / "meta.json").write_text(
        json.dumps(meta, indent=1, sort_keys=True), encoding="utf-8"
    )

    print("PG_FIXTURE_WRITTEN", out)
    print("stores:", sorted(stores))
