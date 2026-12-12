"""End-to-end tracer tests for the history back-fill path (Phase 15, Plan 15-01).

Task 1 (the phase's tracer slice): an admin starts a preview for one confirmed
device over ``powerguesser/backfill/preview``; the manager builds a job from the
live detector inputs and starts the niced worker stage under the single-flight
slot, then answers at once; the stage replays the live compile set over the
buffer window, bins the target's energy into UTC hours and writes ``preview.json``;
the manager caches it with an ``expect`` token. A write with that token imports
the cached zero-based rows into the device sensor's own hourly statistics and
shifts the live chain by T (CONTEXT D-02 amended), with the live sensor untouched.
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import MockConfigEntry

from custom_components.powerguesser.const import (
    BACKFILL_DIR,
    BACKFILL_STORE_KEY,
    BACKFILL_STORE_VERSION,
    BUFFER_DIR,
    BUFFER_FILE,
    DOMAIN,
    LEARNING_DIR,
)
from custom_components.powerguesser import backfill as backfill_mod
from custom_components.powerguesser import panel_api, panel_views
from custom_components.powerguesser.backfill import (
    BackfillManager,
    async_remove_backfill_data,
)
from custom_components.powerguesser.engine.backfill import window_start_ms
from custom_components.powerguesser.engine.buffer import KIND_SESSION, RETENTION_DAYS
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.engine.reader import gross_bounds, open_readonly
from custom_components.powerguesser.learning import LearningSupervisor
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    mock_llm,
    seed_candidates,
)
from tests.fixtures.learning.fake_llm import chat_completion
from tests.fixtures.learning.synth import SynthSpec
from tests.ha.backfill_helpers import live_run, negatives, query

import datetime as _dt

from homeassistant.util import dt as dt_util


def _next_id() -> Any:
    i = 0
    while True:
        i += 1
        yield i


_IDS = _next_id()

T_START = _dt.datetime(2026, 12, 20, 10, 0, 0, tzinfo=dt_util.UTC)


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _connect(
    hass: HomeAssistant,
    hass_ws_client: Any,
    admin_user: Any,
    credential: Any,
) -> Any:
    """Connect an admin websocket client with a token minted at the frozen time.

    The pre-made ``hass_access_token`` expires 30 minutes after it was created in
    real time, so a test that freezes the clock far from real time cannot use it.
    Minting a fresh access token here (at the current frozen time) keeps the JWT's
    iat/exp window around the moment the client connects.
    """
    await hass.auth.async_link_user(admin_user, credential)
    refresh = await hass.auth.async_create_refresh_token(
        admin_user, "powerguesser-test", credential=credential
    )
    token = hass.auth.async_create_access_token(refresh)
    return await hass_ws_client(hass, access_token=token)


def _pin_grid(entry: Any) -> None:
    enabled, disabled = gate(30.0, False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=30.0,
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


def _tight_kettle_candidate(sig_id: str, label: str) -> dict[str, Any]:
    """A fitted-style kettle candidate with narrow 2000 W / 180 s boxes."""
    cand = make_switched_candidate(sig_id, label, rise_w=2000.0)
    st = cand["states"][0]
    tight = {"lo": 1950.0, "p50": 2000.0, "hi": 2050.0}
    st["rise_w"] = dict(tight)
    st["fall_w"] = dict(tight)
    st["plateau_w"] = dict(tight)
    st["dur_s"] = {"lo": 160.0, "p50": 180.0, "hi": 200.0}
    cand["fingerprint"] = {"kind": "switched", "states": [st]}
    return cand


async def _setup_confirmed_kettle(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> Any:
    """A confirmed Kettle device (sig-kettle-2k) over a 22-day synth buffer."""
    seed_candidates(hass_storage, [_tight_kettle_candidate("sig-kettle-2k", "Kettle")])
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22))
    await hass.async_block_till_done()
    await async_confirm_candidate(hass, entry, "sig-kettle-2k", "Kettle")
    await hass.async_block_till_done()
    return entry


def _energy_entity(hass: HomeAssistant, entry: Any, uuid: str) -> str:
    eid = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{uuid}_energy"
    )
    assert eid is not None, "device energy entity not registered"
    return eid


def _buffer_last_ms(hass: HomeAssistant) -> int:
    conn = open_readonly(hass.config.path(BUFFER_DIR, BUFFER_FILE))
    try:
        bounds = gross_bounds(conn)
    finally:
        conn.close()
    assert bounds is not None, "synth buffer has no gross samples"
    return int(bounds[1])


def _ceil_hour(ms: int) -> int:
    return -(-ms // 3_600_000) * 3_600_000


def _read_preview(hass: HomeAssistant, uuid: str) -> dict[str, Any]:
    path = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid)) / "preview.json"
    return json.loads(path.read_text(encoding="utf-8"))


async def test_tracer_preview_write_readback(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Preview -> cached token -> write -> back-filled statistics read back, sensor untouched."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)

    # One full live UTC hour after the buffer end, so the hour row at the first
    # live hour compiles (the live chain).
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    snap_state = hass.states.get(eid).state
    snap_attrs = dict(hass.states.get(eid).attributes)
    snap_energy = devices.energy_wh(uuid)

    # Preview.
    resp = await _send(
        ws, {"type": "powerguesser/backfill/preview", "uuid": uuid}
    )
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    assert resp["result"]["job"]["state"] == "running"
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    assert state["success"], state
    preview = state["result"]["preview"]
    assert preview is not None, state["result"]
    token = preview["expect"]
    assert isinstance(token, str) and len(token) == 16, token
    assert preview["total_kwh"] > 0.0, preview
    assert preview["days"], preview
    cached = _read_preview(hass, uuid)
    rows = cached["rows"]
    assert rows, cached
    assert preview["range_start_ms"] == rows[0][0]
    assert preview["row_count"] == len(rows)

    # The live hour row's sum before the write (contiguous uint hours around the seam).
    seam_sec = first_live_hour.timestamp()
    seam_start = dt_util.utc_from_timestamp(seam_sec)
    seam_end = dt_util.utc_from_timestamp(seam_sec + 3600.0)
    pre = await query(hass, eid, seam_start, seam_end, "hour", {"sum"})
    pre_sum = next(float(r["sum"]) for r in pre if int(r["start"]) == int(seam_sec))

    # Write with the token.
    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": token,
            "acknowledge_estimate": True,
        },
    )
    assert resp["success"], resp
    assert resp["result"]["ok"] is True, resp
    record = resp["result"]["record"]
    assert record["status"] == "written", record

    # Read back: the back-filled rows equal the preview rows, joined to the live chain.
    seam_sec = first_live_hour.timestamp()
    start = dt_util.utc_from_timestamp(rows[0][0] / 1000.0 - 3600.0)
    end = dt_util.utc_from_timestamp(seam_sec + 3600.0)
    hour_rows = await query(hass, eid, start, end, "hour", {"change", "sum"})
    by_start = {int(r["start"]): r for r in hour_rows}
    assert not negatives(hour_rows), negatives(hour_rows)
    for start_ms, kwh, _sum in rows:
        sec = int(start_ms / 1000)
        assert sec in by_start, (sec, start_ms)
        assert abs(float(by_start[sec]["change"]) - float(kwh)) < 1e-6, (
            sec,
            by_start[sec]["change"],
            kwh,
        )
    # No row at or after the first live hour was written as a back-fill row: every
    # back-filled row precedes the seam.
    assert all(int(s / 1000) < seam_sec for s, _k, _c in rows)
    # The live hour row's sum rose by exactly T (the record's total_kwh).
    seam_row = by_start[int(seam_sec)]
    post_sum = float(seam_row.get("sum"))
    assert abs((post_sum - pre_sum) - float(record["total_kwh"])) < 1e-6, (
        post_sum,
        pre_sum,
        record["total_kwh"],
    )

    # The live sensor and its counter are untouched.
    assert hass.states.get(eid).state == snap_state
    assert dict(hass.states.get(eid).attributes) == snap_attrs
    assert devices.energy_wh(uuid) == snap_energy


async def test_write_requires_acknowledge(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """An unvalidated device needs acknowledge_estimate; without it, refused."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    token = state["result"]["preview"]["expect"]

    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": token,
            "acknowledge_estimate": False,
        },
    )
    assert resp["success"], resp
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "acknowledge_required", resp

    # No statistics row was written before the first live hour.
    start = dt_util.utc_from_timestamp(0)
    rows = await query(hass, eid, start, first_live_hour, "hour", {"change"})
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []


async def test_write_stale_expect_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A wrong expect token answers conflict and writes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": "f" * 16,
            "acknowledge_estimate": True,
        },
    )
    assert resp["success"] is False, resp
    assert resp["error"]["code"] == "conflict", resp

    rows = await query(
        hass, eid, dt_util.utc_from_timestamp(0), first_live_hour, "hour", {"change"}
    )
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []


# --- Task 2: the HA-side contracts the tracer relies on ----------------------

JOB_KEYS = frozenset(
    {
        "buffer_path",
        "stage_dir",
        "grid_s",
        "enabled_event_types",
        "metered_channels",
        "phase_channels",
        "session_windows",
        "target",
        "actives",
        "threshold_w",
        "start_ms",
        "end_ms",
        "tz_name",
    }
)
STATE_KEYS = frozenset({"uuid", "job", "preview", "record"})
JOB_VIEW_KEYS = frozenset(
    {"uuid", "state", "day", "days", "started_at_ms", "error"}
)
PREVIEW_KEYS = frozenset(
    {
        "expect",
        "range_start_ms",
        "range_end_ms",
        "total_kwh",
        "row_count",
        "days_covered",
        "skipped_hours",
        "coverage_min_pct",
        "unvalidated",
        "plug_warning",
        "replaces_existing",
        "created_at_ms",
        "days",
    }
)
DAY_KEYS = frozenset({"date", "kwh", "coverage_pct", "skipped_hours", "gap"})
RECORD_KEYS = frozenset(
    {
        "status",
        "range_start_ms",
        "range_end_ms",
        "total_kwh",
        "row_count",
        "written_at",
        "written_at_ms",
        "stale",
        "entity_missing",
    }
)


def _buffer_first_ms(hass: HomeAssistant) -> int | None:
    conn = open_readonly(hass.config.path(BUFFER_DIR, BUFFER_FILE))
    try:
        bounds = gross_bounds(conn)
    finally:
        conn.close()
    return int(bounds[0]) if bounds is not None else None


async def _setup_two_kettles(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> Any:
    """A confirmed Kettle device plus a second confirmed switched device."""
    seed_candidates(
        hass_storage,
        [
            _tight_kettle_candidate("sig-kettle-2k", "Kettle"),
            _tight_kettle_candidate("sig-kettle-2150", "Kettle 2nd"),
        ],
    )
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22))
    await hass.async_block_till_done()
    await async_confirm_candidate(hass, entry, "sig-kettle-2k", "Kettle")
    await async_confirm_candidate(hass, entry, "sig-kettle-2150", "Kettle 2nd")
    await hass.async_block_till_done()
    return entry


def test_backfill_codes_have_exception_messages() -> None:
    """Every refusal code has a fixed message, and strings.json == en.json."""
    root = Path(__file__).resolve().parents[2] / "custom_components" / "powerguesser"
    strings_path = root / "strings.json"
    en_path = root / "translations" / "en.json"
    assert strings_path.read_bytes() == en_path.read_bytes(), "strings.json != en.json"
    exceptions = json.loads(strings_path.read_text(encoding="utf-8"))["exceptions"]
    for code in sorted(panel_api.BACKFILL_CODES):
        if code == "invalid_request":
            continue
        key = f"backfill_{code}"
        assert key in exceptions, key
        assert str(exceptions[key].get("message") or "").strip(), key
    assert "backfill_conflict" in exceptions
    assert str(exceptions["backfill_conflict"].get("message") or "").strip()


async def test_detector_inputs_match_live_compile(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """detector_inputs() returns exactly the live compile set, sorted, with the live flags."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    grid_s, enabled, suppress = devices._profile_settings()
    models, _mismatched, _errors, threshold = devices._compile_models(grid_s)
    inputs = devices.detector_inputs()
    assert inputs["grid_s"] == grid_s
    assert inputs["suppress_alignment"] is suppress
    assert inputs["enabled_event_types"] == [t.value for t in enabled]
    assert inputs["threshold_w"] == threshold
    assert [key for key, _art in inputs["actives"]] == sorted(m.key for m in models)


async def test_job_file_exact_keys(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """The job a preview writes holds exactly the contract keys, the live set and the clipped start."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_two_kettles(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()

    await entry.runtime_data.backfill.async_start_preview(uuid)
    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    job_path = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid)) / "job_backfill.json"
    job = json.loads(job_path.read_text(encoding="utf-8"))
    assert set(job.keys()) == JOB_KEYS, set(job.keys()) ^ JOB_KEYS
    assert "tombstones" not in job

    inputs = devices.detector_inputs()
    assert [(e["key"], e["artefact"]) for e in job["actives"]] == inputs["actives"]
    assert len(job["actives"]) == 2  # both confirmed devices compete in the replay
    assert job["target"] == uuid
    assert job["threshold_w"] == inputs["threshold_w"]

    now_ms = int(dt_util.utcnow().timestamp() * 1000)
    expected = window_start_ms(
        now_ms, inputs["grid_s"] * 1000, RETENTION_DAYS, _buffer_first_ms(hass)
    )
    assert job["start_ms"] == expected


async def test_read_model_key_sets(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """The served read models expose exactly the interfaces-block key sets."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    uuid = devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["success"], resp
    assert set(resp["result"].keys()) == {"ok", "job"}
    assert set(resp["result"]["job"].keys()) == JOB_VIEW_KEYS, set(
        resp["result"]["job"].keys()
    ) ^ JOB_VIEW_KEYS

    await entry.runtime_data.backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    body = state["result"]
    assert set(body.keys()) == STATE_KEYS, set(body.keys()) ^ STATE_KEYS
    preview = body["preview"]
    assert set(preview.keys()) == PREVIEW_KEYS, set(preview.keys()) ^ PREVIEW_KEYS
    for day in preview["days"]:
        assert set(day.keys()) == DAY_KEYS, set(day.keys()) ^ DAY_KEYS

    write = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": preview["expect"],
            "acknowledge_estimate": True,
        },
    )
    assert write["success"], write
    record = write["result"]["record"]
    assert set(record.keys()) == RECORD_KEYS, set(record.keys()) ^ RECORD_KEYS
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    assert set(state["result"]["record"].keys()) == RECORD_KEYS, set(
        state["result"]["record"].keys()
    ) ^ RECORD_KEYS


async def test_job_session_windows_candidate_only(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """Only candidate-target sessions with a session channel appear, each clipped (D-20)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    review = entry.runtime_data.learning.review

    t0 = int(dt_util.utcnow().timestamp() * 1000)
    await review.async_start_session("sensor.plug_a", "candidate", "sig-a")
    freezer.move_to(dt_util.utc_from_timestamp((t0 + 600_000) / 1000.0))
    ended = await review.async_start_session("sensor.plug_a", "candidate", "sig-a")
    await review.async_end_session(
        ended["session_id"],
        "manual",
        end_ts=dt_util.utc_from_timestamp((t0 + 1_800_000) / 1000.0),
    )
    await review.async_start_session("sensor.plug_b", "device", "dev-b")
    freezer.move_to(dt_util.utc_from_timestamp((t0 + 1_200_000) / 1000.0))
    await review.async_start_session(
        "sensor.plug_c",
        "candidate",
        "sig-c",
        planned_end_ts=dt_util.utc_from_timestamp((t0 + 3_600_000) / 1000.0),
    )

    channel_rows = [
        (1, "sensor.plug_a", "session", KIND_SESSION),
        (2, "sensor.plug_b", "session", KIND_SESSION),
        (3, "sensor.plug_c", "session", KIND_SESSION),
    ]
    window_end_ms = t0 + 7_200_000
    windows = entry.runtime_data.learning._backfill_session_windows(
        channel_rows, window_end_ms
    )
    expected = [
        {"channel": 1, "start_ms": t0, "end_ms": window_end_ms},
        {"channel": 1, "start_ms": t0 + 600_000, "end_ms": t0 + 1_800_000},
        {"channel": 3, "start_ms": t0 + 1_200_000, "end_ms": t0 + 3_600_000},
    ]
    expected.sort(key=lambda w: (w["channel"], w["start_ms"], w["end_ms"]))
    assert windows == expected, windows

    # With the window end before every session start, nothing is returned.
    assert entry.runtime_data.learning._backfill_session_windows(
        channel_rows, t0 - 3_600_000
    ) == []


# --- Task 3: preview cache, token and slot contract --------------------------

async def _prepare_live_hour(
    hass: HomeAssistant,
    entry: Any,
    freezer: Any,
) -> tuple[str, str, _dt.datetime]:
    """Confirm-device setup helper: produce one full live hour, return (uuid, eid, hour)."""
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()
    return uuid, eid, first_live_hour


async def test_preview_cache_survives_learning_run(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A full learning run wipes the learning root but not the back-fill cache (D-09 amended)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
    preview_bytes = (cache_dir / "preview.json").read_bytes()
    key_bytes = (cache_dir / "key.json").read_bytes()

    # A sentinel directory under the learning root, which a full run wipes.
    learning_root = Path(hass.config.path(BUFFER_DIR, LEARNING_DIR))
    sentinel = learning_root / "sentinel"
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

    assert not sentinel.exists(), "the learning run must have wiped the sentinel"
    assert (cache_dir / "preview.json").read_bytes() == preview_bytes
    assert (cache_dir / "key.json").read_bytes() == key_bytes


async def test_write_same_rows_no_rerun(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The write imports exactly the cached preview without a second replay."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, eid, first_live_hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill

    started: list[str] = []
    real = LearningSupervisor.async_start_exclusive_stage

    async def _spy(self: Any, stage: str, job_path: Any, *, on_progress: Any = None) -> Any:
        started.append(stage)
        return await real(self, stage, job_path, on_progress=on_progress)

    monkeypatch.setattr(
        LearningSupervisor, "async_start_exclusive_stage", _spy
    )

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    preview = state["result"]["preview"]
    rows = _read_preview(hass, uuid)["rows"]

    write = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": preview["expect"],
            "acknowledge_estimate": True,
        },
    )
    assert write["success"], write
    assert write["result"]["ok"] is True, write
    assert started == ["backfill"], started  # the stage ran once across preview and write

    seam_sec = first_live_hour.timestamp()
    start = dt_util.utc_from_timestamp(rows[0][0] / 1000.0 - 3600.0)
    end = dt_util.utc_from_timestamp(seam_sec + 3600.0)
    hour_rows = await query(hass, eid, start, end, "hour", {"change", "sum"})
    by_start = {int(r["start"]): r for r in hour_rows}
    for start_ms, kwh, running in rows:
        sec = int(start_ms / 1000)
        assert abs(float(by_start[sec]["change"]) - float(kwh)) < 1e-6
        assert abs(float(by_start[sec]["sum"]) - float(running)) < 1e-6

    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
    assert not (cache_dir / "preview.json").exists()
    assert not (cache_dir / "key.json").exists()


async def test_write_cache_missing_with_expect_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A missing cache under a given token answers conflict and writes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, eid, first_live_hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
    (cache_dir / "preview.json").unlink()
    (cache_dir / "key.json").unlink()

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": "a" * 16,
            "acknowledge_estimate": True,
        },
    )
    assert resp["success"] is False, resp
    assert resp["error"]["code"] == "conflict", resp

    rows = await query(
        hass, eid, dt_util.utc_from_timestamp(0), first_live_hour, "hour", {"change"}
    )
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []
    assert backfill.record_view(uuid) is None


async def test_write_cache_missing_without_expect_preview_required(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """No cached preview with no token refuses preview_required via the manager (D-17)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    with pytest.raises(ServiceValidationError) as exc:
        await backfill.async_write(uuid, expect=None, acknowledge_estimate=True)
    assert exc.value.translation_key == "backfill_preview_required", exc.value
    assert backfill.record_view(uuid) is None


async def test_preview_cache_rejects_row_at_cap(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A worker preview with a row at or after the first live hour fails the job (T-15-07)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill

    async def _fake(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        stage_dir = Path(job["stage_dir"])
        preview = {
            "target": job["target"],
            "start_ms": job["start_ms"],
            "end_ms": job["end_ms"],
            "grid_s": job["grid_s"],
            "threshold_w": job["threshold_w"],
            "coverage_min": 0.9,
            "rows": [[job["end_ms"], 1.0, 1.0]],
            "shift_kwh": 1.0,
            "row_count": 1,
            "skipped_hours": 0,
            "days": [],
        }
        (stage_dir / "preview.json").write_text(json.dumps(preview), encoding="utf-8")
        return {
            "stage_dir": str(stage_dir),
            "preview": str(stage_dir / "preview.json"),
            "row_count": 1,
        }

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake)
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    view = await backfill.async_state_view(uuid)
    assert view["job"] is not None and view["job"]["state"] == "failed", view["job"]
    assert view["job"]["error"] == "worker_failed", view["job"]
    assert view["preview"] is None
    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
    assert not (cache_dir / "key.json").exists()


async def test_stage_followups_run_in_order(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A successful preview runs the refit then the evidence follow-up, in order (D-08)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill

    order: list[str] = []

    async def _refit() -> None:
        order.append("refit_start")
        await asyncio.sleep(0)
        order.append("refit_end")

    async def _evidence() -> None:
        order.append("evidence")

    monkeypatch.setattr(LearningSupervisor, "_async_maybe_refit", lambda self: _refit())
    monkeypatch.setattr(
        LearningSupervisor, "_async_maybe_evidence", lambda self: _evidence()
    )

    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    assert order == ["refit_start", "refit_end", "evidence"], order
    assert entry.runtime_data.learning.run_task is None


async def test_stage_missing_outputs_worker_failed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stage result without row_count fails the job via the runner's _require_outputs."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill

    async def _fake(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        stage_dir = Path(job["stage_dir"])
        (stage_dir / "preview.json").write_text(
            json.dumps({"rows": []}), encoding="utf-8"
        )
        return {"stage_dir": str(stage_dir), "preview": str(stage_dir / "preview.json")}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake)
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    view = await backfill.async_state_view(uuid)
    assert view["job"] is not None and view["job"]["state"] == "failed", view["job"]
    assert view["job"]["error"] == "worker_failed", view["job"]
    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
    assert not (cache_dir / "key.json").exists()


# --- Plan 15-03 Task 1: live progress, cancel and the busy refusal -----------


def _install_waiting_stage(
    monkeypatch: pytest.MonkeyPatch,
    *,
    progress: list[tuple[int, int]] | None = None,
    release: asyncio.Event | None = None,
) -> None:
    """Replace ``_async_run_stage`` with a fake of exactly ``(self, stage, job_path)``.

    It reports the given ``(day, days)`` progress lines through
    ``self._stage_progress`` and then waits on ``release`` (a fresh Event when
    None) until cancelled or the event is set.
    """
    gate = release if release is not None else asyncio.Event()

    async def _fake(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        for day, days in progress or []:
            if self._stage_progress is not None:
                self._stage_progress(day, days)
        await gate.wait()
        return {"stage_dir": "", "preview": "", "row_count": 0}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake)


async def test_progress_reported(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A running preview reports day i of N from the worker's progress lines (D-08)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    _install_waiting_stage(monkeypatch, progress=[(1, 3), (2, 3)])

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["success"] and resp["result"]["ok"] is True, resp
    # Let the stage task reach its progress calls without blocking on it.
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid})
    job = state["result"]["job"]
    assert job is not None and job["state"] == "running", job
    assert job["day"] == 2 and job["days"] == 3, job

    cancel = await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})
    assert cancel["success"] and cancel["result"]["cancelled"] is True, cancel


async def test_cancel_frees_slot(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cancel answers only after the slot is free, starts no follow-up, and re-previews."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill

    refit_calls: list[int] = []
    evidence_calls: list[int] = []

    async def _refit(self: Any) -> None:
        refit_calls.append(1)

    async def _evidence(self: Any) -> None:
        evidence_calls.append(1)

    monkeypatch.setattr(LearningSupervisor, "_async_maybe_refit", _refit)
    monkeypatch.setattr(LearningSupervisor, "_async_maybe_evidence", _evidence)
    _install_waiting_stage(monkeypatch)

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["success"] and resp["result"]["ok"] is True, resp
    await asyncio.sleep(0)

    cancel = await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})
    assert cancel["success"] and cancel["result"]["cancelled"] is True, cancel

    # Directly after the response, with no extra wait: the job reads cancelled,
    # the slot is free, no follow-up started, no preview is cached.
    assert backfill.job_running_for(uuid) is False
    state = await backfill.async_state_view(uuid)
    assert state["job"] is not None and state["job"]["state"] == "cancelled", state
    assert entry.runtime_data.learning._job_active() is False
    assert refit_calls == [] and evidence_calls == []
    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
    assert not (cache_dir / "preview.json").exists()

    # A new preview starts at once.
    resp2 = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp2["success"] and resp2["result"]["ok"] is True, resp2
    await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})


async def test_cancel_nothing_running(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Cancel with no job answers cancelled false."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    resp = await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})
    assert resp["success"], resp
    assert resp["result"]["cancelled"] is False, resp


async def test_busy_refused_before_response(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A preview while a learning run holds the slot refuses busy and writes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    hang = hass.loop.create_task(asyncio.Event().wait())
    entry.runtime_data.learning.run_task = hang
    try:
        ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
        resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
        assert resp["success"], resp
        assert resp["result"]["ok"] is False, resp
        assert resp["result"]["refused"]["code"] == "busy", resp
        assert entry.runtime_data.backfill._jobs.get(uuid) is None
        cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
        assert not (cache_dir / "job_backfill.json").exists()
    finally:
        hang.cancel()
        import contextlib as _contextlib

        with _contextlib.suppress(asyncio.CancelledError):
            await hang


async def test_write_busy_while_job_runs(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A write while a preview job runs answers busy and changes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, eid, first_live_hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    _install_waiting_stage(monkeypatch)

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await asyncio.sleep(0)
    resp = await _send(
        ws,
        {
            "type": "powerguesser/backfill/write",
            "uuid": uuid,
            "expect": "a" * 16,
            "acknowledge_estimate": True,
        },
    )
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "busy", resp
    assert backfill.record_view(uuid) is None
    rows = await query(
        hass, eid, dt_util.utc_from_timestamp(0), first_live_hour, "hour", {"change"}
    )
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []
    await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})


async def test_remove_busy_while_job_runs(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A remove while a preview job runs answers busy and changes nothing."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    _install_waiting_stage(monkeypatch)

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    await asyncio.sleep(0)
    resp = await _send(
        ws,
        {"type": "powerguesser/backfill/remove", "uuid": uuid, "expect": "2026-01-01T00:00:00+00:00"},
    )
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "busy", resp
    assert backfill.record_view(uuid) is None
    await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})


async def test_preview_busy_while_other_device_writes(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The coarse lock is intended: a preview for another device answers busy mid-write."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_two_kettles(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    uuid_a = devices.device_for_signature("sig-kettle-2k")
    uuid_b = devices.device_for_signature("sig-kettle-2150")
    assert uuid_a is not None and uuid_b is not None
    eid_a = _energy_entity(hass, entry, uuid_a)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid_a, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()

    backfill = entry.runtime_data.backfill
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)
    await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid_a})
    await backfill.async_wait_preview(uuid_a)
    await hass.async_block_till_done()
    state = await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid_a})
    token = state["result"]["preview"]["expect"]

    entered = asyncio.Event()
    release = asyncio.Event()
    real_import = backfill_mod.async_import_and_shift

    async def _slow_import(*args: Any, **kwargs: Any) -> None:
        entered.set()
        await release.wait()
        await real_import(*args, **kwargs)

    monkeypatch.setattr(backfill_mod, "async_import_and_shift", _slow_import)

    write_task = asyncio.create_task(
        backfill.async_write(uuid_a, expect=token, acknowledge_estimate=True)
    )
    await asyncio.wait_for(entered.wait(), timeout=10)
    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid_b})
    assert resp["result"]["ok"] is False, resp
    assert resp["result"]["refused"]["code"] == "busy", resp
    release.set()
    record = await asyncio.wait_for(write_task, timeout=10)
    assert record["status"] == "written", record


# --- Plan 15-03 Task 1: slow real-subprocess tests (CI only, -m slow) --------


@pytest.mark.slow
async def test_slow_progress_forwarded(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real worker forwards one ``(i, n)`` progress line per local day."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill

    calls: list[tuple[int, int]] = []
    original = BackfillManager._progress_cb

    def _spy(self: Any, job_uuid: str) -> Any:
        inner = original(self, job_uuid)

        def _cb(day: int, days: int) -> None:
            calls.append((int(day), int(days)))
            inner(day, days)

        return _cb

    monkeypatch.setattr(BackfillManager, "_progress_cb", _spy)

    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()

    assert calls, "the real worker forwarded no progress lines"
    counts = {n for _i, n in calls}
    assert len(counts) == 1, counts
    n = counts.pop()
    assert n >= 1
    assert [i for i, _n in calls] == list(range(1, n + 1)), calls


@pytest.mark.slow
async def test_slow_cancel_kills_process(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """Directly after the cancel response the real process has a return code and the slot is free."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)

    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["result"]["ok"] is True, resp
    # Real-time wait for the OS subprocess to spawn. A non-zero asyncio.sleep
    # hangs here: HA's freezer holds the event-loop clock (every other wait in
    # this file is asyncio.sleep(0)). The executor hop resolves independently.
    await hass.async_add_executor_job(time.sleep, 0.3)
    cancel = await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})
    assert cancel["result"]["cancelled"] is True, cancel

    proc = entry.runtime_data.learning._proc
    assert proc is not None and proc.returncode is not None
    assert entry.runtime_data.learning._job_active() is False
    assert backfill.job_running_for(uuid) is False


@pytest.mark.slow
async def test_slow_busy(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
) -> None:
    """A second preview while the first real worker runs answers busy."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)

    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["result"]["ok"] is True, resp
    resp2 = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp2["result"]["ok"] is False, resp2
    assert resp2["result"]["refused"]["code"] == "busy", resp2
    await _send(ws, {"type": "powerguesser/backfill/cancel", "uuid": uuid})


# --- Plan 15-03 Task 2: eligibility, plug warning, staleness, guarantees ------


async def _confirmed_kettle_with_session(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    plug_entity: str,
) -> tuple[Any, str, dict[str, Any]]:
    """A confirmed kettle with one device-target plug session."""
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    review = entry.runtime_data.learning.review
    record = await review.async_start_session(plug_entity, "device", uuid)
    return entry, uuid, record


def _plug_state(hass: HomeAssistant, eid: str, name: str) -> None:
    hass.states.async_set(
        eid,
        "1200",
        {
            "device_class": "power",
            "unit_of_measurement": "W",
            "friendly_name": name,
        },
    )


async def test_plug_warning_present(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A device-target session on a metered Energy plug warns, with parent from included_in_stat."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    _plug_state(hass, "sensor.plug_power", "Coffee Machine")
    entry, uuid, _rec = await _confirmed_kettle_with_session(
        hass, energy_manager, std_prefs, hass_storage, "sensor.plug_power"
    )
    prefs = {
        "device_consumption": [
            {
                "stat_consumption": "sensor.plug_energy",
                "stat_rate": "sensor.plug_power",
                "name": "Coffee",
            }
        ]
    }
    energy_manager.data = prefs
    warning = await entry.runtime_data.backfill.async_plug_warning(uuid)
    assert warning == {"plugs": ["Coffee Machine"], "parent": False}, warning

    # included_in_stat on the counted plug's item -> parent True.
    prefs["device_consumption"][0]["included_in_stat"] = "sensor.parent_energy"
    warning2 = await entry.runtime_data.backfill.async_plug_warning(uuid)
    assert warning2 == {"plugs": ["Coffee Machine"], "parent": True}, warning2


async def test_plug_warning_stat_consumption_sibling(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A stat_consumption-only item with two sibling power sensors still warns (D-15)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    # A mock device whose stat_consumption energy sensor has two power siblings, so
    # neither lands in hub.model.metered_entity_ids (test_metered pattern).
    mock_entry = MockConfigEntry(domain="test_domain")
    mock_entry.add_to_hass(hass)
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    device = dev_reg.async_get_or_create(
        config_entry_id=mock_entry.entry_id,
        identifiers={("test_domain", "plug_ambiguous")},
        name="Ambiguous Plug",
    )
    ent_reg.async_get_or_create(
        domain="sensor",
        platform="test_domain",
        unique_id="ambig_energy_uid",
        suggested_object_id="plug_energy",
        device_id=device.id,
        unit_of_measurement="kWh",
    )
    for n in (1, 2):
        ent_reg.async_get_or_create(
            domain="sensor",
            platform="test_domain",
            unique_id=f"ambig_p{n}_uid",
            suggested_object_id=f"plug_power{n}",
            device_id=device.id,
            original_device_class="power",
            unit_of_measurement="W",
        )
    plug = ent_reg.async_get_entity_id("sensor", "test_domain", "ambig_p1_uid")
    assert plug is not None
    _plug_state(hass, plug, "Ambiguous Plug")
    entry, uuid, _rec = await _confirmed_kettle_with_session(
        hass, energy_manager, std_prefs, hass_storage, plug
    )
    prefs = {"device_consumption": [{"stat_consumption": "sensor.plug_energy"}]}
    energy_manager.data = prefs
    warning = await entry.runtime_data.backfill.async_plug_warning(uuid)
    assert warning == {"plugs": ["Ambiguous Plug"], "parent": False}, warning

    prefs["device_consumption"][0]["included_in_stat"] = "sensor.parent_energy"
    warning2 = await entry.runtime_data.backfill.async_plug_warning(uuid)
    assert warning2 == {"plugs": ["Ambiguous Plug"], "parent": True}, warning2


async def test_plug_warning_absent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """No session, an unmetered plug, or a revoked session each gives plug_warning null."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    _plug_state(hass, "sensor.plug_power", "Coffee Machine")
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    review = entry.runtime_data.learning.review
    energy_manager.data = {
        "device_consumption": [
            {"stat_consumption": "sensor.plug_energy", "stat_rate": "sensor.plug_power"}
        ]
    }

    # (a) no session.
    assert await entry.runtime_data.backfill.async_plug_warning(uuid) is None

    # (b) a session on an unmetered plug.
    await review.async_start_session("sensor.other_power", "device", uuid)
    assert await entry.runtime_data.backfill.async_plug_warning(uuid) is None

    # (c) a metered session whose stored validation result is revoked.
    metered = await review.async_start_session("sensor.plug_power", "device", uuid)
    entry.runtime_data.devices.record(uuid)["validation"] = {
        "session": {
            "session_id": str(metered["session_id"]),
            "revoked": {"reason": "version_changed"},
        }
    }
    assert await entry.runtime_data.backfill.async_plug_warning(uuid) is None


async def _write_device_backfill(hass: HomeAssistant, entry: Any, uuid: str) -> dict[str, Any]:
    """Preview then write a device's back-fill through the manager; return the record."""
    backfill = entry.runtime_data.backfill
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    view = await backfill.async_state_view(uuid)
    token = view["preview"]["expect"]
    return await backfill.async_write(
        uuid, expect=token, acknowledge_estimate=True
    )


async def test_stale_after_active_v_change(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A version change (accept/merge/rollback/re-confirm) makes the record read stale (D-16)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await _write_device_backfill(hass, entry, uuid)
    assert backfill.record_view(uuid)["stale"] is False

    devices = entry.runtime_data.devices
    record = devices.record(uuid)
    original = int(record["active_v"])
    record["active_v"] = original + 1
    assert backfill.record_view(uuid)["stale"] is True


async def test_stale_after_rollback_reads_not_stale(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A rollback to the record's own version reads not stale (D-16)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await _write_device_backfill(hass, entry, uuid)
    devices = entry.runtime_data.devices
    record = devices.record(uuid)
    original = int(record["active_v"])
    record["active_v"] = original + 1
    assert backfill.record_view(uuid)["stale"] is True
    record["active_v"] = original
    assert backfill.record_view(uuid)["stale"] is False


async def test_stale_after_reconfirm(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A re-confirm that moves the active version makes the record read stale."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await _write_device_backfill(hass, entry, uuid)
    devices = entry.runtime_data.devices
    record = devices.record(uuid)
    # A re-confirm reuses the uuid with a new active version.
    record["active_v"] = int(record["active_v"]) + 1
    assert backfill.record_view(uuid)["stale"] is True


async def test_competitor_change_not_stale(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A competitor device's version change never marks this record stale (D-05)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_two_kettles(hass, energy_manager, std_prefs, hass_storage)
    devices = entry.runtime_data.devices
    uuid_a = devices.device_for_signature("sig-kettle-2k")
    uuid_b = devices.device_for_signature("sig-kettle-2150")
    assert uuid_a is not None and uuid_b is not None
    eid_a = _energy_entity(hass, entry, uuid_a)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid_a, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()
    backfill = entry.runtime_data.backfill
    await _write_device_backfill(hass, entry, uuid_a)

    record_b = devices.record(uuid_b)
    record_b["active_v"] = int(record_b["active_v"]) + 1
    assert backfill.record_view(uuid_a)["stale"] is False


async def test_dismissals_ignored(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A tombstone over one of the device's runs leaves the preview identical (BKF-05)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    first_view = await backfill.async_state_view(uuid)
    first_rows = _read_preview(hass, uuid)["rows"]

    # A tombstone over a run the synth buffer contains.
    await entry.runtime_data.dismissals.async_add(
        {
            "id": "tombstone-1",
            "start_ms": int(first_rows[0][0]) if first_rows else 0,
            "owner": {},
            "capture_ids": [],
        }
    )
    await hass.async_block_till_done()

    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    second_view = await backfill.async_state_view(uuid)
    second_rows = _read_preview(hass, uuid)["rows"]
    assert second_rows == first_rows
    assert second_view["preview"]["total_kwh"] == first_view["preview"]["total_kwh"]
    assert second_view["preview"]["expect"] == first_view["preview"]["expect"]

    job_path = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid)) / "job_backfill.json"
    assert "tombstones" not in json.loads(job_path.read_text(encoding="utf-8"))


async def test_never_automatic(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Setup, reload and a learning run never start a preview or a write (BKF-01)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)

    calls: list[str] = []

    async def _start(self: Any, uuid: str) -> Any:
        calls.append("preview")
        raise AssertionError("back-fill must never start on its own")

    async def _write(self: Any, uuid: str, **kwargs: Any) -> Any:
        calls.append("write")
        raise AssertionError("back-fill must never write on its own")

    monkeypatch.setattr(BackfillManager, "async_start_preview", _start)
    monkeypatch.setattr(BackfillManager, "async_write", _write)

    # A reload re-runs setup.
    await hass.config_entries.async_reload(entry.entry_id)
    entry = hass.config_entries.async_get_entry(entry.entry_id)
    await hass.async_block_till_done()

    # A full in-process learning run.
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
    await supervisor.run_task
    await hass.async_block_till_done()

    assert calls == []
    assert entry.runtime_data.backfill.records() == {}


async def test_no_network(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A preview and a write make no outbound request (BKF-01 locality)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    await _write_device_backfill(hass, entry, uuid)
    assert aioclient_mock.call_count == 0


async def test_acknowledge_validated_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A validated device writes without the acknowledgement (decision 6)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    devices = entry.runtime_data.devices
    monkeypatch.setattr(devices, "attributes", lambda u: {"unvalidated": False})
    backfill = entry.runtime_data.backfill
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    view = await backfill.async_state_view(uuid)
    token = view["preview"]["expect"]
    assert view["preview"]["unvalidated"] is False
    record = await backfill.async_write(
        uuid, expect=token, acknowledge_estimate=False
    )
    assert record["status"] == "written", record


async def test_record_kept_when_entity_removed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A written record survives its entity being removed and reads entity_missing (Pitfall 9)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    await _write_device_backfill(hass, entry, uuid)

    er.async_get(hass).async_remove(eid)
    view = backfill.record_view(uuid)
    assert view is not None
    assert view["entity_missing"] is True


# --- Plan 15-03 Task 3: Store hardening, lifecycle, device-detail read model --


# The exact 15-01 D-19 record key set (Store version 1).
STORE_RECORD_KEYS = frozenset(
    {
        "device_uuid",
        "status",
        "range_start_ms",
        "range_end_ms",
        "first_live_hour_ms",
        "shift_kwh",
        "unit",
        "row_count",
        "active_v",
        "artefact_fp",
        "competitors",
        "coverage_min",
        "written_at",
        "written_at_ms",
        "seam_probe",
    }
)


def _valid_store_record(uuid: str) -> dict[str, Any]:
    return {
        "device_uuid": uuid,
        "status": "written",
        "range_start_ms": 1_700_000_000_000,
        "range_end_ms": 1_700_003_600_000,
        "first_live_hour_ms": 1_700_003_600_000,
        "shift_kwh": 1.5,
        "unit": "kWh",
        "row_count": 3,
        "active_v": 1,
        "artefact_fp": "abc",
        "competitors": {},
        "coverage_min": 0.9,
        "written_at": "2026-12-07T00:00:00+00:00",
        "written_at_ms": 1_700_003_600_000,
        "seam_probe": {"period": "hour", "start_ms": 1_700_003_600_000, "sum": 9.0},
    }


def _seed_backfill_store(hass_storage: dict[str, Any], data: Any) -> None:
    hass_storage[BACKFILL_STORE_KEY] = {
        "version": BACKFILL_STORE_VERSION,
        "minor_version": 1,
        "key": BACKFILL_STORE_KEY,
        "data": data,
    }


async def test_store_defensive_load(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A corrupt record is dropped with a warning; a valid one survives; setup succeeds."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    valid = _valid_store_record("valid-uuid")
    bad_missing_shift = {k: v for k, v in valid.items() if k != "shift_kwh"}
    bad_probe = {**valid, "seam_probe": {"start_ms": 5, "sum": "not-a-number"}}
    bad_status = {**valid, "device_uuid": "d", "status": "done"}
    bad_mismatch = {**valid, "device_uuid": "other"}
    _seed_backfill_store(
        hass_storage,
        {
            "records": {
                "valid-uuid": valid,
                "non-dict": "not-a-record",
                "bad-missing-shift": {**bad_missing_shift, "device_uuid": "bad-missing-shift"},
                "bad-probe": {**bad_probe, "device_uuid": "bad-probe"},
                "bad-status": bad_status,
                "bad-mismatch": bad_mismatch,
            }
        },
    )
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    records = entry.runtime_data.backfill.records()
    assert set(records) == {"valid-uuid"}, set(records)
    assert records["valid-uuid"]["shift_kwh"] == 1.5


async def test_store_defensive_load_non_dict_data(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """Non-dict Store data loads as no records and setup still succeeds."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    _seed_backfill_store(hass_storage, ["not", "a", "dict"])
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    assert entry.runtime_data.backfill.records() == {}


async def test_store_schema(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A written record has exactly the 15-01 key set and Store version 1."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    await _write_device_backfill(hass, entry, uuid)
    store = hass_storage[BACKFILL_STORE_KEY]
    assert store["version"] == BACKFILL_STORE_VERSION
    assert store["key"] == BACKFILL_STORE_KEY
    record = store["data"]["records"][uuid]
    assert set(record) == STORE_RECORD_KEYS, set(record) ^ STORE_RECORD_KEYS


async def test_unload_cancels_job(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unloading the entry cancels the running stage and leaves no lingering task."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    backfill = entry.runtime_data.backfill
    _install_waiting_stage(monkeypatch)
    await backfill.async_start_preview(uuid)
    await asyncio.sleep(0)
    task = backfill._stage_tasks.get(uuid)
    assert task is not None and not task.done()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert task.done()
    assert backfill._stage_tasks == {}
    assert backfill._wrapper_tasks == {}


async def test_remove_entry_deletes_store_and_cache(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """async_remove_entry removes the back-fill Store and the cache root."""
    from custom_components.powerguesser import async_remove_entry

    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    _seed_backfill_store(hass_storage, {"records": {"valid-uuid": _valid_store_record("valid-uuid")}})
    cache_dir = Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, "valid-uuid"))
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "preview.json").write_text("{}", encoding="utf-8")

    await async_remove_entry(hass, entry)
    await hass.async_block_till_done()
    assert BACKFILL_STORE_KEY not in hass_storage
    assert not cache_dir.exists()


async def test_preview_unknown_uuid_creates_no_dir(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    freezer: Any,
) -> None:
    """A preview for an unknown uuid refuses and creates no cache directory (T-15-05)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    with pytest.raises(ServiceValidationError):
        await entry.runtime_data.backfill.async_start_preview("unknown-uuid")
    assert not Path(hass.config.path(BUFFER_DIR, BACKFILL_DIR, "unknown-uuid")).exists()


async def test_device_detail_backfill_block(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """devices/detail carries the backfill block: no record, the record, and running (D-11)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid, _eid, _hour = await _prepare_live_hour(hass, entry, freezer)
    hub = entry.runtime_data
    detail = panel_views.device_detail(hub, uuid)
    assert detail["backfill"] == {"record": None, "running": False}

    await _write_device_backfill(hass, entry, uuid)
    detail = panel_views.device_detail(hub, uuid)
    assert detail["backfill"]["record"] is not None
    assert detail["backfill"]["record"]["status"] == "written"
    assert detail["backfill"]["running"] is False

    _install_waiting_stage(monkeypatch)
    await hub.backfill.async_start_preview(uuid)
    await asyncio.sleep(0)
    detail = panel_views.device_detail(hub, uuid)
    assert detail["backfill"]["running"] is True
    await hub.backfill.async_cancel(uuid)
