"""Fixtures for PowerGuesser tests."""

from datetime import timedelta
from typing import Any
import pytest

from homeassistant.components.energy import async_get_manager
from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import (
    async_fire_time_changed,
    async_fire_time_changed_exact,
)

from custom_components.powerguesser.const import (
    BUFFER_DIR,
    BUFFER_FILE,
    CANDIDATES_STORE_KEY,
    DEVICES_STORE_KEY,
    DOMAIN,
    LEARNING_STORES_VERSION,
    PROFILE_STORE_KEY,
    PROFILE_STORE_VERSION,
    VALIDATION_STORE_KEY,
    VALIDATION_STORES_VERSION,
)
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from custom_components.powerguesser.engine.reader import load_gross_layout, open_readonly


def pytest_configure(config: pytest.Config) -> None:
    """Register custom markers."""
    config.addinivalue_line(
        "markers",
        "bootstrap_enabled: run the recorder bootstrap in this test",
    )
    config.addinivalue_line(
        "markers",
        "evidence_enabled: run the background evidence refresh in this test",
    )
    config.addinivalue_line(
        "markers",
        "interval_gate_enabled: run the assumed-interval learning gate in this test",
    )


@pytest.fixture(autouse=True)
def disable_bootstrap_schedule(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Disable PowerGuesser bootstrap scheduling unless marked with bootstrap_enabled."""
    if request.node.get_closest_marker("bootstrap_enabled") is None:
        monkeypatch.setattr(
            "custom_components.powerguesser.hub.PowerGuesserHub.async_schedule_bootstrap",
            lambda self: None,
        )


@pytest.fixture(autouse=True)
def disable_evidence_refresh(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No-op the evidence refresh hook unless marked with evidence_enabled.

    The hook runs at the end of async_start and in every job slot-release
    finally, so an un-isolated net would spawn evidence stages (and subprocesses)
    in tests that seed evidence-less candidates for other reasons. The
    monkeypatch keeps raising=True, so a rename of the hook fails loudly instead
    of silently re-enabling it.
    """
    if request.node.get_closest_marker("evidence_enabled") is None:

        async def _noop_maybe_evidence(self: Any, *args: Any, **kwargs: Any) -> None:
            return None

        monkeypatch.setattr(
            "custom_components.powerguesser.learning.LearningSupervisor._async_maybe_evidence",
            _noop_maybe_evidence,
        )


@pytest.fixture(autouse=True)
def disable_interval_gate(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Bypass the assumed-interval learning gate unless marked with interval_gate_enabled.

    The hub publishes an assumed ProfileSnapshot at setup and the learning tests fill
    the buffer directly (async_fill_synth_buffer), so no profiler ever measures and
    about 26 test files that start runs would otherwise be refused. A bypass is used
    instead of publishing a measured snapshot in every setup because the snapshot also
    drives device detection (devices.py reads profile_coordinator.data) and would
    change unrelated tests. The monkeypatch keeps raising=True, so a rename of the
    predicate fails loudly instead of silently re-enabling the gate.
    """
    if request.node.get_closest_marker("interval_gate_enabled") is None:
        monkeypatch.setattr(
            "custom_components.powerguesser.learning.LearningSupervisor._learning_interval_assumed",
            lambda self: False,
        )


@pytest.fixture
def hass_config_dir(hass_tmp_config_dir: str) -> str:
    """Return a temporary directory for HA configuration."""
    return hass_tmp_config_dir


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable custom integrations for all tests."""


@pytest.fixture
def mock_recorder_before_hass(recorder_db_url: str) -> None:
    """Ensure recorder_db_url is evaluated before hass."""


@pytest.fixture
async def energy_manager(recorder_mock: Any, hass: HomeAssistant) -> EnergyManager:
    """Fixture that initializes the energy component and returns EnergyManager."""
    assert await async_setup_component(hass, "energy", {"energy": {}})
    manager = await async_get_manager(hass)
    assert manager is not None
    manager.data = EnergyManager.default_preferences()
    return manager


@pytest.fixture
def std_prefs() -> dict[str, Any]:
    """Standard preferences fixture for Energy dashboard."""
    return {
        "energy_sources": [
            {
                "type": "grid",
                "stat_rate": "sensor.grid_power",
            },
            {
                "type": "solar",
                "stat_rate": "sensor.solar_power",
            },
            {
                "type": "battery",
                "stat_rate": "sensor.battery_power",
            },
        ],
        "device_consumption": [
            {
                "stat_consumption": "sensor.washer_energy",
                "stat_rate": "sensor.washer_power",
            }
        ],
    }


def async_set_power(
    hass: HomeAssistant,
    entity_id: str,
    value: Any,
    unit: str = "W",
) -> None:
    """Helper to set a power entity state with proper attributes."""
    if value in ("unavailable", "unknown"):
        hass.states.async_set(entity_id, value, {})
        return

    attrs: dict[str, Any] = {
        "device_class": "power",
        "unit_of_measurement": unit,
    }
    hass.states.async_set(entity_id, str(value), attrs)


async def async_settle(
    hass: HomeAssistant, freezer: Any = None, seconds: float = 2.5
) -> None:
    """Let the quiet time of a publish pass.

    Gross power is published 0.5 s after the last write, at most 2 s after the set
    was complete (26.2 D-04). Not for a test that expects "nothing yet": such a
    test moves the freezer by less than 0.5 s, or by more than 2 s when nothing
    may come at all. Only the timers due by then fire (no fire_all, which would
    also fire the daily ones).
    """
    if freezer is not None:
        freezer.tick(timedelta(seconds=seconds))
        async_fire_time_changed(hass, dt_util.utcnow())
    else:
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


async def async_advance(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    """Move the freezer and fire the timers due by exactly that time."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed_exact(hass, dt_util.utcnow())
    await hass.async_block_till_done()


def record_publishes(hub: Any) -> list[Any]:
    """Every snapshot the hub's coordinator hands out from now on."""
    publishes: list[Any] = []

    @callback
    def _record() -> None:
        publishes.append(hub.coordinator.data)

    hub.coordinator.async_add_listener(_record)
    return publishes


def seed_profiles(
    hass_storage: dict[str, Any], profiles: dict[str, tuple[float, float, str]]
) -> None:
    """Store a profile (median_s, p90_s, mode) per source before the setup."""
    hass_storage[PROFILE_STORE_KEY] = {
        "version": PROFILE_STORE_VERSION,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                entity_id: {"median_s": median_s, "p90_s": p90_s, "mode": mode}
                for entity_id, (median_s, p90_s, mode) in profiles.items()
            }
        },
    }


async def async_setup_via_flow(hass: HomeAssistant) -> ConfigEntry:
    """Helper to run the PowerGuesser config flow and set up the entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == "form"
    result2 = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result2["type"] == "create_entry"
    await hass.async_block_till_done()
    return result2["result"]


async def async_flush_buffer(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Flush pending buffer writer rows to SQLite."""
    await entry.runtime_data.writer.async_flush()
    await hass.async_block_till_done()


async def async_read_buffer(
    hass: HomeAssistant,
) -> tuple[dict[tuple[str, str], list[tuple[int, int | None]]], list[tuple[str, str, tuple[int, ...]]]]:
    """Read all samples and gross layout from the buffer database."""

    def _read() -> tuple[dict[tuple[str, str], list[tuple[int, int | None]]], list[tuple[str, str, tuple[int, ...]]]]:
        path = hass.config.path(BUFFER_DIR, BUFFER_FILE)
        conn = open_readonly(path)
        try:
            cur = conn.execute("SELECT id, entity_id, role FROM channels")
            channels = cur.fetchall()
            ch_map = {row[0]: (row[1], row[2]) for row in channels}

            data: dict[tuple[str, str], list[tuple[int, int | None]]] = {
                key: [] for key in ch_map.values()
            }
            for ch_id, key in ch_map.items():
                cur = conn.execute(
                    "SELECT ts, w FROM samples WHERE ch = ? ORDER BY ts ASC",
                    (ch_id,),
                )
                data[key] = cur.fetchall()

            layout = load_gross_layout(conn)
            return data, layout
        finally:
            conn.close()

    return await hass.async_add_executor_job(_read)


def load_llm_cassette(file: str, name: str) -> dict[str, Any]:
    """Read named fixture from tests/fixtures/llm/<file>.json."""
    import json
    from pathlib import Path

    path = Path(__file__).parent / "fixtures" / "llm" / f"{file}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return data[name]


def mock_llm(aioclient_mock: Any, base_url: str, responder: Any) -> None:
    """Register POST mock for {base_url}/chat/completions."""
    import inspect
    import aiohttp
    from pytest_homeassistant.test_util.aiohttp import AiohttpClientMockResponse

    async def _side_effect(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        res = await responder(data) if inspect.iscoroutinefunction(responder) else responder(data)
        status = res.get("status", 200)
        json_data = res.get("json")
        text = res.get("text")
        headers = res.get("headers")
        exc_type = res.get("exc")
        exc = None
        if exc_type == "timeout":
            exc = TimeoutError()
        elif exc_type == "connect":
            exc = aiohttp.ClientConnectionError("Connection error")
        return AiohttpClientMockResponse(
            method,
            url,
            status=status,
            json=json_data,
            text=text,
            headers=headers,
            exc=exc,
        )

    aioclient_mock.post(f"{base_url}/chat/completions", side_effect=_side_effect)


@pytest.fixture
def inprocess_worker(monkeypatch: pytest.MonkeyPatch, hass: HomeAssistant) -> None:
    """Monkeypatch LearningSupervisor._async_run_stage to run worker in executor.

    The stage result goes through the same output contract as the real subprocess
    (worker.stage_outputs, then a JSON round trip as on stdout), so the supervisor sees
    exactly what `_async_run_stage` returns in production (WR-15).
    """
    import json

    from custom_components.powerguesser.engine.learning.worker import (
        run_stage_from_file,
        stage_outputs,
    )
    from custom_components.powerguesser.learning import LearningSupervisor

    def _run(stage: str, job_path: Any) -> dict[str, Any]:
        outputs = stage_outputs(stage, run_stage_from_file(stage, job_path))
        return json.loads(json.dumps(outputs))

    async def _mock_run_stage(self: LearningSupervisor, stage: str, job_path: Any) -> dict[str, Any]:
        outputs = await hass.async_add_executor_job(_run, stage, job_path)
        return {**outputs, "stats": {"wall_s": 0.0, "max_rss_kb": 0}}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _mock_run_stage)


async def async_fill_synth_buffer(
    hass: HomeAssistant,
    entry: ConfigEntry,
    spec: Any = None,
    end_ms: int | None = None,
) -> Any:
    """Fill buffer with synthetic data using channel IDs from writer.db."""
    from tests.fixtures.learning.synth import SynthSpec, fill_buffer
    import homeassistant.util.dt as dt_util

    if spec is None:
        spec = SynthSpec(days=22, washer=True)
    if end_ms is None:
        now = dt_util.now()
        today_midnight = dt_util.start_of_local_day(now)
        end_ms = int(round(today_midnight.timestamp() * 1000))

    def _fill() -> Any:
        db = entry.runtime_data.writer.db
        rows = db.channel_rows()
        channel_ids = {entity_id: ch for ch, entity_id, role, kind in rows}
        res = fill_buffer(db, channel_ids, spec, end_ms)
        return res

    res = await hass.async_add_executor_job(_fill)
    if getattr(entry.runtime_data, "learning", None) is not None:
        entry.runtime_data.learning.invalidate_usable_days_cache()
    return res


async def async_seed_llm(
    hass: HomeAssistant,
    entry: ConfigEntry,
    base_url: str = "http://llm.test/v1",
    api_key: str = "sk-test-secret",
    model: str = "m1",
    probe: dict[str, Any] | None = None,
) -> None:
    """Seed entry.data with LLM configuration and capability probe."""
    import homeassistant.util.dt as dt_util

    if probe is None:
        probe = {
            "strategy": "json_schema",
            "token_param": "max_completion_tokens",
            "send_temperature": True,
            "model_returned": model,
            "probed_at": dt_util.utcnow().isoformat(),
        }
    new_data = {
        **entry.data,
        "llm_base_url": base_url,
        "llm_api_key": api_key,
        "llm_model": model,
        "llm_probe": probe,
    }
    hass.config_entries.async_update_entry(entry, data=new_data)
    await hass.async_block_till_done()


async def async_seed_consent(
    hass: HomeAssistant,
    host: str = "llm.test",
    names: bool = False,
    base_url: str | None = None,
) -> None:
    """Grant consent in supervisor's consent store.

    Consent is keyed on scheme + host + port (WR-11); without base_url the grant is for
    http://<host>/v1, the shape async_seed_llm uses by default.
    """
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    assert entries, "No PowerGuesser entry loaded"
    supervisor = entries[0].runtime_data.learning
    await supervisor.consent_store.async_grant(base_url or f"http://{host}/v1", names)


@pytest.fixture
def kettle_plug_prefs(std_prefs: dict[str, Any]) -> dict[str, Any]:
    """Standard preferences plus a kettle plug in device_consumption."""
    import copy

    prefs = copy.deepcopy(std_prefs)
    prefs["device_consumption"].append(
        {
            "stat_consumption": "sensor.kettle_energy",
            "stat_rate": "sensor.kettle_power",
        }
    )
    return prefs


async def async_seed_shadow_set(
    hass: HomeAssistant,
    entry: ConfigEntry,
    artefacts: list[dict[str, Any]],
    links: list[dict[str, Any]],
    *,
    train_mean_w: float = 12.5,
    created: str | None = None,
) -> dict[str, Any]:
    """Build a v1 shadow set (powerguesser.shadow contract) and store it.

    Channel ids, grid_s and enabled_event_types come from the live buffer DB
    and profile (executor); train_cutoff_ms is the start of the 7th-last local
    day; created is the set's ISO UTC creation time (utcnow when None). Plans
    05-02 to 05-06 reuse this helper.
    """
    from datetime import timedelta
    from pathlib import Path

    import homeassistant.util.dt as dt_util

    from custom_components.powerguesser.engine.buffer import KIND_METERED
    from custom_components.powerguesser.engine.validation.constants import (
        SHADOW_HOLDOUT_DAYS,
        SHADOW_SCHEMA_VERSION,
    )

    def _build() -> dict[str, Any]:
        job = entry.runtime_data.learning.build_window_job(Path("seed-shadow"))
        channel_rows = entry.runtime_data.writer.db.channel_rows()
        day_bounds_ms = job["day_bounds_ms"]
        metered = [
            (ch, entity_id)
            for ch, entity_id, _role, kind in channel_rows
            if kind == KIND_METERED
        ]
        eligible = sorted(entity_id for _ch, entity_id in metered)
        ch_of = {entity_id: ch for ch, entity_id in metered}
        n_days = len(day_bounds_ms) - 1
        first_holdout = max(0, n_days - SHADOW_HOLDOUT_DAYS)
        linked_entities = {link["entity_id"] for link in links}
        not_discovered = [
            {
                "entity_id": entity_id,
                "channel": ch_of[entity_id],
                "n_train_sessions": 0,
            }
            for entity_id in eligible
            if entity_id not in linked_entities
        ]
        full_links = [
            {**link, "channel": ch_of.get(link["entity_id"], 0)} for link in links
        ]
        created_iso = created or dt_util.utcnow().isoformat()
        return {
            "schema_version": SHADOW_SCHEMA_VERSION,
            "created": created_iso,
            "run_id": "test-shadow",
            "grid_s": job["grid_s"],
            "enabled_event_types": list(job["enabled_event_types"]),
            "eligible": eligible,
            "train_cutoff_ms": int(day_bounds_ms[first_holdout]),
            "holdout_days": SHADOW_HOLDOUT_DAYS,
            "artefacts": [dict(a) for a in artefacts],
            "links": full_links,
            "not_discovered": not_discovered,
            "plugs": {
                entity_id: {"train_mean_w": train_mean_w} for entity_id in eligible
            },
        }

    shadow = await hass.async_add_executor_job(_build)
    await entry.runtime_data.validation.async_store_shadow(shadow)
    return shadow


def seed_validation_report(
    hass_storage: dict[str, Any],
    report: dict[str, Any] | None,
    plug_classes: dict[str, str] | None = None,
) -> None:
    """Seed the powerguesser.validation Store in its v1 shape (Plan 05-04).

    report is the stored latest report (ok or refused) or None for "never
    run"; plug_classes is the stored class map. Plans 05-04..05-06 reuse this
    helper.
    """
    hass_storage[VALIDATION_STORE_KEY] = {
        "version": VALIDATION_STORES_VERSION,
        "minor_version": 1,
        "key": VALIDATION_STORE_KEY,
        "data": {"report": report, "plug_classes": plug_classes or {}},
    }


def make_switched_candidate(
    sig_id: str,
    label: str,
    rise_w: float = 2000.0,
    train_share: float = 0.05,
    val_share: float = 0.045,
    validated: bool = True,
    kind: str = "switched",
    dur_s: float = 120.0,
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a candidate dict (artefact + scores) for device-flow tests.

    ``dur_s`` scales the duration box (120 keeps the historical 60/120/300 box
    byte-for-byte) and ``evidence`` is stored under ``"evidence"`` when given, so
    an MRG-08 hint test can seed a current-version run count (Default 120 ->
    ``{"lo": 60, "p50": 120, "hi": 300}``).
    """
    box = {"lo": rise_w * 0.9, "p50": rise_w, "hi": rise_w * 1.1}
    if dur_s == 120:
        dur_box: dict[str, Any] = {"lo": 60, "p50": 120, "hi": 300}
    else:
        dur_box = {"lo": dur_s / 2, "p50": dur_s, "hi": dur_s * 2.5}
    state = {
        "name": "on",
        "rise_w": box,
        "fall_w": box,
        "dur_s": dur_box,
        "plateau_w": box,
        "phase_share": None,
    }
    cand = {
        "schema_version": 1,
        "signature_id": sig_id,
        "kind": kind,
        "label": label,
        "category": "appliance",
        "extraction": {"grid_s": 30, "edge_threshold_w": 120.0, "merge_samples": 2, "pair_tol": 0.25},
        "states": [state],
        "session": None,
        "time_prior": {"hour": [1 / 24] * 24, "dow": [1 / 7] * 7},
        "constraints": {"max_concurrent": 1},
        "provenance": {},
        "scores": {
            "train": {"share": train_share, "n": 20},
            "val": {"share": val_share, "n": 10} if val_share is not None else None,
            "validated": validated,
            "conflicts": 0,
        },
        "fingerprint": {
            "kind": kind,
            "states": [state],
        },
    }
    if evidence is not None:
        cand["evidence"] = evidence
    return cand


def seed_candidates(
    hass_storage: dict[str, Any],
    candidates: list[dict[str, Any]],
    validated: bool = True,
) -> None:
    """Seed the candidates Store with the given candidates."""
    hass_storage[CANDIDATES_STORE_KEY] = {
        "version": LEARNING_STORES_VERSION,
        "minor_version": 1,
        "key": CANDIDATES_STORE_KEY,
        "data": {
            "run_id": "run-test-devices",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": 1700000000000,
            "validated": validated,
            "candidates": candidates,
        },
    }


def hint_evidence(
    n_runs: int,
    rhythm: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A current-version candidate evidence dict with a chosen run count (MRG-08 D-12).

    ``review_actions.filtered_run_count`` reads ``n_runs`` and ``occurrences``;
    with no review tombstones the row's ``runs`` equals ``n_runs``.
    """
    return {
        "v": EVIDENCE_VERSION,
        "n_runs": n_runs,
        "occurrences": [
            {
                "start_ms": 1_700_000_000_000 - i * 3_600_000,
                "dur_s": 120.0,
                "step_w": 2000.0,
                "energy_wh": 60.0,
            }
            for i in range(n_runs)
        ],
        "rhythm": rhythm,
    }


def make_state(
    step_w: float = 2000.0,
    dur_s: float = 120.0,
    name: str = "on",
) -> dict[str, Any]:
    """One artefact state dict with a p50 rise and duration (MRG-08 D-01)."""
    box = {"lo": step_w * 0.9, "p50": step_w, "hi": step_w * 1.1}
    return {
        "name": name,
        "rise_w": box,
        "fall_w": box,
        "dur_s": {"lo": dur_s / 2, "p50": dur_s, "hi": dur_s * 2.5},
        "plateau_w": box,
        "phase_share": None,
    }


def seed_device_record(
    hass_storage: dict[str, Any],
    dev_uuid: str,
    *,
    name: str = "Device",
    signature_id: str = "",
    states: list[dict[str, Any]] | None = None,
    kind: str = "switched",
    status: str = "confirmed",
    aliases: list[str] | None = None,
    pending_merge: dict[str, Any] | None = None,
    active_v: int = 1,
) -> dict[str, Any]:
    """Seed the devices Store with one record and return it (MRG-08 hint tests).

    The record's active version carries an artefact built from ``states`` (a
    single 2000 W / 120 s state by default), so ``hint_pool_entries`` and the
    overlaps lookups read the same shape a confirm writes. ``pending_merge`` is
    ``{}`` (no merge) unless a marker is given; ``aliases``/``status``/``kind``
    drive the D-06 exclusions.
    """
    artefact = {
        "kind": kind,
        "signature_id": signature_id,
        "states": list(states) if states is not None else [make_state()],
    }
    record: dict[str, Any] = {
        "name": name,
        "signature_id": signature_id,
        "aliases": list(aliases) if aliases is not None else [],
        "kind": kind,
        "preview": False,
        "status": status,
        "retired_into": None,
        "subentry_id": None,
        "versions": [
            {
                "v": active_v,
                "artefact": artefact,
                "trained_at": "2026-11-16T12:00:00Z",
                "scores": {},
                "accepted_at": "2026-11-16T12:00:00Z",
                "source": "confirm",
                "merge": None,
            }
        ],
        "active_v": active_v,
        "pending_proposal": None,
        "created_at": "2026-11-16T12:00:00Z",
        "alias_artefacts": {},
        "pending_refit": False,
        "last_refit": None,
        "validation": {},
        "pending_merge": dict(pending_merge) if pending_merge is not None else {},
        "category_override": {},
    }
    store = hass_storage.setdefault(
        DEVICES_STORE_KEY,
        {
            "version": 1,
            "minor_version": 1,
            "key": DEVICES_STORE_KEY,
            "data": {"devices": {}},
        },
    )
    store["data"].setdefault("devices", {})[dev_uuid] = record
    return record


async def async_confirm_candidate(
    hass: HomeAssistant,
    entry: ConfigEntry,
    sig_id: str,
    name: str,
    *,
    override: bool = False,
) -> str | None:
    """Confirm a candidate through the shared backend and return the device's uuid.

    Calls ``review_actions.async_confirm_candidate`` with the entry's hub, the
    same function the panel and the options flow use, waits for the loop to
    settle and returns the uuid of the confirmed device owning ``sig_id``.
    """
    from custom_components.powerguesser import review_actions

    await review_actions.async_confirm_candidate(
        entry.runtime_data, sig_id, name, override=override
    )
    await hass.async_block_till_done()
    return entry.runtime_data.devices.device_for_signature(sig_id)


async def async_mark_retired(hub: Any, source_uuid: str, into_uuid: str) -> None:
    """Bring a confirmed record into the state a 0.7.0 device-to-device merge left behind.

    Release 0.8.0 has no writer for this state (D-07): the merge of one confirmed
    device into another is gone. A device that 0.7.0 retired is still read, listed
    nowhere, kept unavailable and reported, so those tests need such a record
    without calling production merge code. The helper sets status ``retired``,
    ``retired_into`` and no pending proposal on the source, appends the source's
    signature and its aliases to the target's aliases, then runs the save,
    detector rebuild, republish and retired-issue check that 0.7.0's merge ran.
    0.7.0's merge also returned the candidates of a pending-merge marker; the
    helper leaves that out, so it refuses a source that holds one.
    """
    devices = hub.devices
    source = devices.record(source_uuid)
    target = devices.record(into_uuid)
    assert source is not None and source.get("status") == "confirmed", source_uuid
    assert target is not None and target.get("status") == "confirmed", into_uuid
    assert source_uuid != into_uuid
    assert not source.get("pending_merge"), (
        "async_mark_retired leaves out the return of a pending merge's candidates;"
        " add that step to the helper before using it on such a record"
    )
    target_aliases = target.setdefault("aliases", [])
    for alias in (source.get("signature_id"), *(source.get("aliases") or [])):
        if alias and alias not in target_aliases:
            target_aliases.append(str(alias))
    source["status"] = "retired"
    source["retired_into"] = into_uuid
    source["pending_proposal"] = None
    await devices._async_save_cold()
    devices._maybe_rebuild_detector()
    devices._republish()
    await devices.async_check_retired_issues()


def switched_cluster_ids(request_data: Any) -> list[str]:
    """Return the switched cluster ids of the digest in an LLM request body, in digest order.

    Session clusters sit between switched ones since CR-03, so tests that propose
    switched devices pick their clusters from this list instead of hard-coding c01/c02.
    """
    import json
    import re

    if isinstance(request_data, (bytes, bytearray)):
        request_data = request_data.decode("utf-8")
    req = json.loads(request_data) if isinstance(request_data, str) else request_data
    ids: list[str] = []
    for m in req.get("messages", []):
        content = m.get("content", "")
        if isinstance(content, str):
            for match in re.finditer(r"\bid=(c\d{2}) kind=switched\b", content):
                if match.group(1) not in ids:
                    ids.append(match.group(1))
    return ids


def proposal_responder(n_devices: int = 2) -> Any:
    """Return a mock_llm responder answering with a valid proposal for clusters in request."""
    import json
    import re
    from tests.fixtures.learning.fake_llm import chat_completion

    def _responder(request_data: Any) -> dict[str, Any]:
        if isinstance(request_data, (bytes, bytearray)):
            request_data = request_data.decode("utf-8")
        if isinstance(request_data, str):
            req_dict = json.loads(request_data)
        else:
            req_dict = request_data

        cluster_ids: list[str] = []
        cluster_kinds: dict[str, str] = {}
        messages = req_dict.get("messages", [])
        for m in messages:
            content = m.get("content", "")
            if isinstance(content, str):
                for match in re.finditer(r"\bid=(c\d{2}) kind=(\w+)", content):
                    cluster_kinds[match.group(1)] = match.group(2)
                for match in re.finditer(r"\b(c\d{2})\b", content):
                    cid = match.group(1)
                    if cid not in cluster_ids:
                        cluster_ids.append(cid)

        dev_list = []
        for i, cid in enumerate(cluster_ids[:n_devices]):
            dev_list.append(
                {
                    "ref": f"d{i+1}",
                    "label": f"Device {i+1}",
                    "category": "unknown",
                    "tracker_kind": "program" if cluster_kinds.get(cid) == "session" else "switched",
                    "member_clusters": [cid],
                    "states": [
                        {
                            "name": "on",
                            "cluster_ref": cid,
                            "role": "main",
                        }
                    ],
                    "phase_hint": "single",
                    "confidence": "medium",
                    "rationale": f"Device from cluster {cid}.",
                    "ambiguous_with": [],
                    "reference_plug": "",
                }
            )

        proposal = {
            "analysis": "Generated proposal.",
            "schema_version": 1,
            "devices": dev_list,
            "rejected_clusters": [cid for cid in cluster_ids[n_devices:]],
            "merge_suggestions": [],
        }

        if "tools" in req_dict:
            return {"status": 200, "json": chat_completion(tool_arguments=json.dumps(proposal))}
        return {"status": 200, "json": chat_completion(content=json.dumps(proposal))}

    return _responder

