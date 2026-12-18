"""HA tests for the capture services contract (CAP-06).

Plan 08-05 Task 2: the seven capture services are registered admin-only, every
service and field in ``services.yaml`` has a name and description in
``strings.json``, every ``capture_*`` exception key the module raises exists under
``exceptions``, and ``strings.json`` equals ``translations/en.json`` byte for byte.

Plan 23-04 Task 1 adds the capture lifecycle the options flow's Capture menu used
to drive, now asserted on the services and the panel commands, and the
``capture_list`` answer the docs point to (D-17).
"""

import copy
from datetime import datetime, timedelta, timezone
import itertools
from pathlib import Path
import json
import re
from typing import Any
from zoneinfo import ZoneInfo

import pytest
import voluptuous as vol
import yaml

from homeassistant.auth.models import User
from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_capture_events, async_fire_time_changed

from custom_components.powerguesser.const import (
    CAPTURES_STORE_KEY,
    CAPTURES_STORE_VERSION,
    DOMAIN,
    ISSUE_CAPTURE_ORPHANS,
)
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec, generate

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG = REPO_ROOT / "custom_components" / "powerguesser"

SERVICES = (
    "capture_window",
    "capture_list",
    "capture_start",
    "capture_stop",
    "capture_cancel",
    "capture_delete",
    "capture_reassign",
)


async def test_capture_services_are_admin_only(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_read_only_user: User,
) -> None:
    """All seven capture services are registered and raise Unauthorized for a non-admin."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    await async_setup_via_flow(hass)

    registered = hass.services.async_services().get(DOMAIN, {})
    for name in SERVICES:
        assert name in registered, name

    ctx = Context(user_id=hass_read_only_user.id)
    payloads: dict[str, dict[str, Any]] = {
        "capture_window": {
            "start": "2026-11-20T10:00:00+00:00",
            "end": "2026-11-20T10:05:00+00:00",
            "label": "l",
            "target_type": "new_device",
            "target": "Kettle",
        },
        "capture_list": {},
        "capture_start": {"label": "l", "target_type": "new_device", "target": "Kettle"},
        "capture_stop": {},
        "capture_cancel": {},
        "capture_delete": {"capture_id": "x"},
        "capture_reassign": {"capture_id": "x", "target_type": "new_device", "target": "K"},
    }
    for name, data in payloads.items():
        with pytest.raises(Unauthorized):
            await hass.services.async_call(
                DOMAIN, name, data, blocking=True, return_response=True, context=ctx
            )


def test_services_yaml_fields_have_strings() -> None:
    """Every service and field in services.yaml has a name and description in strings.json."""
    services_yaml = yaml.safe_load((PKG / "services.yaml").read_text(encoding="utf-8"))
    strings = json.loads((PKG / "strings.json").read_bytes())
    assert (PKG / "strings.json").read_bytes() == (PKG / "translations" / "en.json").read_bytes()

    s_services = strings["services"]
    for name, block in services_yaml.items():
        assert block.get("name"), name
        assert block.get("description"), name
        assert name in s_services, name
        assert s_services[name].get("name"), name
        assert s_services[name].get("description"), name
        for field, field_block in (block.get("fields") or {}).items():
            assert field_block.get("name"), f"{name}.{field}"
            assert field_block.get("description"), f"{name}.{field}"
            str_field = (s_services[name].get("fields") or {}).get(field)
            assert str_field, f"{name}.{field} missing in strings"
            assert str_field.get("name"), f"{name}.{field} name"
            assert str_field.get("description"), f"{name}.{field} description"


def test_capture_exception_keys_exist() -> None:
    """Every capture_* exception key literal in capture.py has an exceptions entry."""
    source = (PKG / "capture.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'translation_key="(capture_[a-z_]+)"', source))
    assert keys, "no capture_* exception keys found"
    strings = json.loads((PKG / "strings.json").read_bytes())
    exceptions = strings["exceptions"]
    for key in keys:
        if key == ISSUE_CAPTURE_ORPHANS:
            # An issue translation key, not an exception.
            assert key in strings["issues"], key
            continue
        assert key in exceptions, key
        assert exceptions[key].get("message")


def test_capture_orphan_issue_and_selector_translations() -> None:
    """issues.capture_orphans carries the locked wording and the selector options exist."""
    strings = json.loads((PKG / "strings.json").read_bytes())
    orphan = strings["issues"]["capture_orphans"]
    assert orphan["title"]
    assert "target no longer exists: reassign or delete" in orphan["description"]

    options = strings["selector"]["capture_target_type"]["options"]
    assert set(options) == {"new_device", "candidate", "device"}


# ---------------------------------------------------------------------------
# The capture lifecycle and the capture_list answer, without the options flow
# (plan 23-04, FLOW-01 and D-17). The options flow's Capture menu only drove
# CaptureManager; every behaviour it offered is asserted here on the manager,
# the services and the panel commands. The three read-only displays it had
# (D-17) are gone; capture_list is what the docs point to for them.
# ---------------------------------------------------------------------------

GRID_S = 30
_SPEC = SynthSpec(days=3, interval_s=(30.0, 30.0))
_END = int(datetime(2026, 11, 21, 23, 0, tzinfo=timezone.utc).timestamp() * 1000)
_TRUTH = generate(_SPEC, _END)
_IDS = itertools.count(1)


def _pin_grid(entry: Any, effective_s: float = float(GRID_S)) -> None:
    """Publish a profile snapshot so the grid is pinned at ``effective_s``."""
    enabled, disabled = gate(float(effective_s), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(effective_s),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


def _stored_captures(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    return hass_storage.get(CAPTURES_STORE_KEY, {}).get("data", {}).get("captures", [])


def _capture_record(
    capture_id: str,
    target_kind: str,
    target_id: str,
    *,
    verdict: str | None = "clean",
    replay: dict[str, Any] | None = None,
    similar: dict[str, Any] | None = None,
    earlier_runs: dict[str, Any] | None = None,
    new_device_name: str | None = "Kettle",
    created_at: str = "2026-11-20T00:00:00+00:00",
) -> dict[str, Any]:
    """One stored capture record of the D-05 shape (23 keys)."""
    result = None
    if verdict is not None:
        result = {
            "verdict": verdict,
            "rise_ms": 10**12,
            "fall_ms": 10**12 + 180_000,
            "step_w": 2000.0,
            "fall_w": -2000.0,
            "plateau_w": 2000.0,
            "dur_s": 180.0,
            "energy_wh": 100.0,
            "grid_s": GRID_S,
        }
        if similar is not None:
            result["similar"] = similar
    return {
        "capture_id": capture_id,
        "mode": "window",
        "state": "done",
        "target_kind": target_kind,
        "target_id": target_id,
        "new_device_name": new_device_name,
        "label": "Kettle capture",
        "press_start_ts": None,
        "press_stop_ts": None,
        "window_start_ms": 10**12,
        "window_end_ms": 10**12 + 180_000,
        "created_at": created_at,
        "resolved_at": created_at,
        "reassigned_at": None,
        "reason_code": None,
        "gap_flagged": False,
        "result": result,
        "features": None,
        "trace": None,
        "holdout_excluded": True,
        "holdout_window_ms": [10**12, 10**12 + 180_000],
        "replay": replay,
        "earlier_runs": earlier_runs,
    }


async def _write_captures(
    hass: HomeAssistant, entry: Any, hass_storage: dict[str, Any], records: list[dict]
) -> None:
    """Write the given capture records into the captures Store and reload."""
    hass_storage[CAPTURES_STORE_KEY] = {
        "version": CAPTURES_STORE_VERSION,
        "minor_version": 1,
        "key": CAPTURES_STORE_KEY,
        "data": {"captures": list(records)},
    }
    await entry.runtime_data.captures.async_load()
    await hass.async_block_till_done()


async def _setup_live(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
    now_ms: int,
    *,
    candidates: list[dict[str, Any]] | None = None,
) -> Any:
    """Set up an entry at a frozen time, fill the buffer, silence the live writer."""
    if candidates:
        seed_candidates(hass_storage, candidates)
    freezer.move_to(dt_util.utc_from_timestamp(now_ms / 1000))
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 250)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    await async_fill_synth_buffer(hass, entry, _SPEC, end_ms=_END)
    writer = entry.runtime_data.writer
    monkeypatch.setattr(writer, "mark_stale", lambda *_a, **_k: None)

    async def _noop(*_a: Any, **_k: Any) -> None:
        return None

    monkeypatch.setattr(writer, "async_flush", _noop)
    return entry


async def _advance(hass: HomeAssistant, freezer: Any, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done()


async def _start(
    hass: HomeAssistant, target_type: str, target: str, label: str | None = None
) -> dict[str, Any]:
    """Start a live capture through the service, labelled like the panel does."""
    return await hass.services.async_call(
        DOMAIN,
        "capture_start",
        {"label": label or target, "target_type": target_type, "target": target},
        blocking=True,
        return_response=True,
    )


async def _stop(hass: HomeAssistant, capture_id: str | None = None) -> dict[str, Any]:
    data = {} if capture_id is None else {"capture_id": capture_id}
    return await hass.services.async_call(
        DOMAIN, "capture_stop", data, blocking=True, return_response=True
    )


async def _cancel(hass: HomeAssistant) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN, "capture_cancel", {}, blocking=True, return_response=True
    )


async def _list(hass: HomeAssistant) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN, "capture_list", {}, blocking=True, return_response=True
    )


async def _set_label(hass: HomeAssistant, value: str) -> None:
    await hass.services.async_call(
        "text",
        "set_value",
        {"entity_id": "text.powerguesser_capture_label", "value": value},
        blocking=True,
    )


async def _press(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call(
        "button", "press", {"entity_id": entity_id}, blocking=True
    )


def _status(hass: HomeAssistant) -> str:
    state = hass.states.get("sensor.powerguesser_capture_status")
    assert state is not None
    return state.state


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def test_start_stop_and_list_through_the_actions(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Start, stop and list round-trip through the actions; the list says what the run was."""
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    entry = await _setup_live(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        monkeypatch,
        on_ms - 60_000,
        candidates=[make_switched_candidate("sig-kettle", "Kettle")],
    )
    hub = entry.runtime_data
    await _advance(hass, freezer, 80)

    assert hub.captures.status_view()["state"] == "idle"
    assert hub.captures.status_view()["capture_id"] is None

    started = await _start(hass, "new_device", "Kettle")
    assert _status(hass) == "recording"
    view = hub.captures.status_view()
    assert view["state"] == "recording" and view["target_name"] == "Kettle"
    assert view["capture_id"] == started["capture_id"]

    await _advance(hass, freezer, (off_ms - on_ms) / 1000)
    await _stop(hass, started["capture_id"])
    assert _status(hass) == "resolving"

    await _advance(hass, freezer, 90)
    assert _status(hass) == "idle"

    listed = await _list(hass)
    row = listed["captures"][-1]
    assert row["target"]["name"] == "Kettle"
    assert row["result"]["verdict"] == "clean"
    assert round(row["result"]["step_w"]) == 2000
    assert round(row["result"]["dur_s"] / 60) == 3
    assert row["result"]["energy_wh"] > 0
    assert row["attached_as"] == "preview"
    assert row["result"]["similar"] is not None
    assert row["earlier_runs"]["n"] > 0


async def test_button_and_panel_share_the_capture(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A button-started capture stops through powerguesser/capture/stop and the other way round."""
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    # The client authenticates before the clock is frozen at the synthetic day.
    ws = await hass_ws_client(hass)
    entry = await _setup_live(
        hass, energy_manager, std_prefs, hass_storage, freezer, monkeypatch, on_ms - 60_000
    )
    await _advance(hass, freezer, 80)

    # Start with the button, stop with the panel command.
    await _set_label(hass, "Kettle")
    await _press(hass, "button.powerguesser_start_capture")
    await hass.async_block_till_done()
    assert _status(hass) == "recording"

    state = await _send(ws, {"type": "powerguesser/capture/state"})
    assert state["result"]["open"]["state"] == "recording"
    await _advance(hass, freezer, (off_ms - on_ms) / 1000)
    stopped = await _send(ws, {"type": "powerguesser/capture/stop"})
    assert stopped["result"]["ok"] is True
    assert _status(hass) == "resolving"
    await _advance(hass, freezer, 90)
    assert _status(hass) == "idle"

    # Start with the panel command, stop with the button.
    started = await _send(
        ws,
        {
            "type": "powerguesser/capture/start",
            "target_type": "new_device",
            "target": "Kettle",
        },
    )
    assert started["result"]["ok"] is True
    assert _status(hass) == "recording"
    await _press(hass, "button.powerguesser_stop_capture")
    await hass.async_block_till_done()
    assert _status(hass) == "resolving"
    assert entry.runtime_data.captures.status_view()["state"] == "resolving"


async def test_a_second_start_is_refused_and_a_stop_with_nothing_open_says_so(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Start while open is refused; stop when nothing is open is refused too (CAP-08 edges)."""
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    await _setup_live(
        hass, energy_manager, std_prefs, hass_storage, freezer, monkeypatch, on_ms - 60_000
    )
    await _advance(hass, freezer, 80)

    await _start(hass, "new_device", "Kettle")
    assert len(_stored_captures(hass_storage)) == 1

    with pytest.raises(ServiceValidationError) as again:
        await _start(hass, "new_device", "Toaster")
    assert again.value.translation_key == "capture_already_open"
    assert len(_stored_captures(hass_storage)) == 1

    await _advance(hass, freezer, (off_ms - on_ms) / 1000)
    await _press(hass, "button.powerguesser_stop_capture")
    await hass.async_block_till_done()
    assert _status(hass) == "resolving"
    await _advance(hass, freezer, 90)
    assert _status(hass) == "idle"

    with pytest.raises(ServiceValidationError) as idle:
        await _stop(hass)
    assert idle.value.translation_key == "capture_not_open"
    assert len(_stored_captures(hass_storage)) == 1


async def test_start_stores_the_target_id_for_candidate_device_and_preview(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A start stores the target's kind and id, and labels it with the id (owner Q6)."""
    on_ms, _off_ms = _TRUTH.kettle_runs[-1]
    entry = await _setup_live(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        monkeypatch,
        on_ms - 60_000,
        candidates=[
            make_switched_candidate("sig-kettle", "Kettle"),
            make_switched_candidate("sig-toaster", "Toaster", rise_w=800.0),
        ],
    )
    hub = entry.runtime_data
    await _advance(hass, freezer, 80)

    # A labelled candidate stores the signature id.
    await _start(hass, "candidate", "sig-kettle")
    rec = _stored_captures(hass_storage)[0]
    assert rec["target_kind"] == "candidate"
    assert rec["target_id"] == "sig-kettle"
    assert rec["label"] == "sig-kettle"
    await _cancel(hass)

    # A target dismissed since it was listed is refused and writes nothing.
    await hub.learning.async_record_decision("dismiss", "sig-toaster")
    await hass.async_block_till_done()
    with pytest.raises(ServiceValidationError) as gone:
        await _start(hass, "candidate", "sig-toaster")
    assert gone.value.translation_key == "capture_target_unknown"
    assert len(_stored_captures(hass_storage)) == 1

    # A renamed candidate still stores the id, never the Review decision name.
    await hub.learning.async_record_decision(
        "rename", "sig-kettle", name="Kettle renamed"
    )
    await _start(hass, "candidate", "sig-kettle")
    rec = _stored_captures(hass_storage)[1]
    assert rec["label"] == "sig-kettle"
    await _cancel(hass)

    # A device stores its uuid, also as the label.
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle device")
    dev_uuid = hub.devices.device_for_signature("sig-kettle")
    assert dev_uuid is not None
    await _start(hass, "device", dev_uuid)
    rec = _stored_captures(hass_storage)[2]
    assert rec["target_kind"] == "device"
    assert rec["target_id"] == dev_uuid
    assert rec["label"] == dev_uuid
    await _cancel(hass)

    # An "Unnamed capture" preview also stores its signature id.
    preview = _capture_record("cap-unnamed", "candidate", "cap_unnamed", new_device_name=None)
    await _write_captures(
        hass, entry, hass_storage, [*_stored_captures(hass_storage), preview]
    )
    visible = {c["signature_id"] for c in hub.learning.visible_candidates()}
    assert "cap_unnamed" in visible

    await _start(hass, "candidate", "cap_unnamed")
    rec = _stored_captures(hass_storage)[-1]
    assert rec["target_id"] == "cap_unnamed"
    assert rec["label"] == "cap_unnamed"


def _local_naive(ms: int, tz: ZoneInfo) -> str:
    """A UTC millisecond epoch as a naive local datetime string (as a form sent it)."""
    return (
        dt_util.utc_from_timestamp(ms / 1000.0)
        .astimezone(tz)
        .replace(tzinfo=None)
        .isoformat()
    )


async def _setup_retro(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    *,
    candidates: list[dict[str, Any]] | None = None,
    timezone_name: str = "Europe/Berlin",
) -> tuple[Any, Any, ZoneInfo]:
    """Set up an entry with a 3-day synthetic buffer ending at today's local midnight."""
    if candidates:
        seed_candidates(hass_storage, candidates)
    await hass.config.async_set_time_zone(timezone_name)
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    data = await async_fill_synth_buffer(hass, entry, SynthSpec(days=3))
    return entry, data, ZoneInfo(timezone_name)


async def _window(
    hass: HomeAssistant,
    start: str,
    end: str,
    target_type: str = "new_device",
    target: str = "Kettle",
    label: str | None = None,
) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN,
        "capture_window",
        {
            "start": start,
            "end": end,
            "label": label or target,
            "target_type": target_type,
            "target": target,
        },
        blocking=True,
        return_response=True,
    )


async def test_a_past_run_is_captured_and_listed(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A past run captured by local time is stored, listed with its figures and announced."""
    entry, data, tz = await _setup_retro(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        candidates=[make_switched_candidate("sig01", "Kettle", rise_w=2000.0)],
    )
    hub = entry.runtime_data
    on_ms, off_ms = data.kettle_runs[-1]

    events = async_capture_events(hass, DOMAIN)
    await _window(
        hass, _local_naive(on_ms - 45_000, tz), _local_naive(off_ms + 50_000, tz)
    )
    records = _stored_captures(hass_storage)
    assert len(records) == 1
    assert records[0]["mode"] == "window"
    assert records[0]["state"] == "done"
    assert records[0]["target_id"] == hub.captures.records[0]["target_id"]

    listed = await _list(hass)
    assert len(listed["captures"]) == 1
    assert listed["captures"][0]["result"]["similar"] is not None
    row = listed["captures"][0]
    assert row["result"]["verdict"] == "clean"
    assert row["result"]["step_w"] > 0
    assert row["result"]["dur_s"] > 0
    assert row["result"]["energy_wh"] > 0
    assert row["result"]["similar"]["near_twin"] is True
    assert row["earlier_runs"]["n"] > 0

    finished = [e for e in events if e.data.get("type") == "capture_finished"]
    assert len(finished) == 1


async def test_a_past_run_targets_a_candidate_and_a_confirmed_device(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """The window action targets a visible candidate and a confirmed device by id."""
    entry, data, tz = await _setup_retro(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        candidates=[make_switched_candidate("sig01", "Kettle", rise_w=2000.0)],
    )
    hub = entry.runtime_data
    on_ms, off_ms = data.kettle_runs[-1]
    start, end = _local_naive(on_ms - 45_000, tz), _local_naive(off_ms + 50_000, tz)

    await _window(hass, start, end, "candidate", "sig01")
    rec = _stored_captures(hass_storage)[0]
    assert rec["target_kind"] == "candidate"
    assert rec["target_id"] == "sig01"
    assert rec["label"] == "sig01"

    await async_confirm_candidate(hass, entry, "sig01", "Kettle device")
    dev_uuid = hub.devices.device_for_signature("sig01")
    assert dev_uuid is not None

    await _window(hass, start, end, "device", dev_uuid)
    rec = _stored_captures(hass_storage)[1]
    assert rec["target_kind"] == "device"
    assert rec["target_id"] == dev_uuid
    assert rec["label"] == dev_uuid


async def test_an_unparseable_datetime_is_refused_before_the_capture_runs(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A malformed start or end is refused by the action's schema and stores nothing (Plan 09-07)."""
    await _setup_retro(hass, energy_manager, std_prefs, hass_storage)

    with pytest.raises(vol.Invalid) as bad_start:
        await _window(hass, "not-a-date", "2026-11-20T10:05:00")
    assert "start" in str(bad_start.value)
    with pytest.raises(vol.Invalid) as bad_end:
        await _window(hass, "2026-11-20T10:00:00", "also-not-a-date")
    assert "end" in str(bad_end.value)
    assert "name_invalid" not in str(bad_start.value) + str(bad_end.value)
    assert _stored_captures(hass_storage) == []


async def test_capture_list_returns_the_fields_the_docs_name(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """capture_list answers, per capture, what the docs will name (D-17).

    Verdict and the most-similar block (top, near twin, twin), the earlier runs,
    the stored model verdict, the replay check and how the capture is used. It
    carries neither per-device total the options flow showed (how many captures
    are not used for retraining, and k of n the active version would claim).
    """
    seed_candidates(hass_storage, [make_switched_candidate("sig01", "Kettle")])
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 250)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    hub = entry.runtime_data
    await async_confirm_candidate(hass, entry, "sig01", "Kettle")
    dev_uuid = hub.devices.device_for_signature("sig01")
    assert dev_uuid is not None

    twin = {"id": "sig-toaster", "kind": "candidate", "name": "Toaster"}
    similar = {
        "top": [{**twin, "score": 0.9, "step_w": 2000.0, "dur_s": 180.0, "claims": True}],
        "near_twin": True,
        "twin": twin,
    }
    records = [
        _capture_record("cap-dirty", "device", dev_uuid, verdict="contaminated"),
        _capture_record(
            "cap-claim",
            "device",
            dev_uuid,
            replay={"would_claim": True, "n_episodes": 4, "basis": "x"},
            similar=similar,
            earlier_runs={"n": 3, "basis": "this capture's tolerance box on the last 3 days"},
        ),
        _capture_record(
            "cap-noclaim",
            "device",
            dev_uuid,
            replay={"would_claim": False, "n_episodes": 1, "basis": "x"},
        ),
        _capture_record("cap-plain", "device", dev_uuid),
    ]
    for i, record in enumerate(records):
        record["created_at"] = f"2026-11-20T00:0{i}:00+00:00"
        record["resolved_at"] = f"2026-11-20T00:0{i}:05+00:00"
    await _write_captures(hass, entry, hass_storage, records)
    hub.learning._capture_verdicts["cap-claim"] = "consistent"

    listed = await _list(hass)
    assert set(listed) == {"captures"}
    by_id = {row["capture_id"]: row for row in listed["captures"]}
    assert list(by_id) == ["cap-dirty", "cap-claim", "cap-noclaim", "cap-plain"]

    claim = by_id["cap-claim"]
    assert claim["result"]["verdict"] == "clean"
    assert claim["result"]["similar"]["top"][0]["name"] == "Toaster"
    assert claim["result"]["similar"]["near_twin"] is True
    assert claim["result"]["similar"]["twin"]["name"] == "Toaster"
    assert claim["earlier_runs"]["n"] == 3
    assert claim["earlier_runs"]["basis"].endswith("last 3 days")
    assert claim["llm_verdict"] == "consistent"
    assert claim["attached_as"] == "device_example"
    assert by_id["cap-claim"]["replay"]["would_claim"] is True
    assert by_id["cap-noclaim"]["replay"]["would_claim"] is False
    assert by_id["cap-noclaim"]["llm_verdict"] is None

    # A contaminated capture does not teach, and says so.
    assert by_id["cap-dirty"]["attached_as"] == "not_teaching"
    assert by_id["cap-plain"]["attached_as"] == "device_example"
    # Only the two captures that carry a replay result carry the replay block.
    assert sorted(cid for cid, row in by_id.items() if row["replay"] is not None) == [
        "cap-claim",
        "cap-noclaim",
    ]

    # Neither per-device total exists in the answer: only per-capture fields.
    keys = {key for row in listed["captures"] for key in row}
    assert not {key for key in keys if "retrain" in key or "claimed" in key or "total" in key}
