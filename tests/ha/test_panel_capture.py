"""HA tests for the admin-gated ``powerguesser/capture/*`` websocket commands.

Plan 11-05 Task 1 (PANEL-04, D-03, D-14): the Capture tab's live half over the
existing CAP-05 backend. Every command is admin-gated (enumerated in
``test_panel_api.py``); this file proves the state payload, the label-is-target-id
rule (owner Q6), the closed-set refusals with numeric details only (T-11-19), the
start/stop/cancel flow and that a capture opened on another surface is shown.
"""

import copy
from collections.abc import Iterator
from datetime import datetime, timezone
import sqlite3
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import capture as capture_mod
from custom_components.powerguesser import panel_api
from custom_components.powerguesser.const import (
    CAPTURE_FINISHED,
    CAPTURES_STORE_KEY,
    DOMAIN,
    REVIEW_STORE_KEY,
)
from custom_components.powerguesser.engine.capture.constants import LIVE_MAX_OPEN_S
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

XSS_NAME = "<img src=x onerror=alert(1)> **bold**"

_GRID_S = 30
_SPEC = SynthSpec(days=3, interval_s=(30.0, 30.0))
_END = int(datetime(2026, 11, 21, 23, 0, tzinfo=timezone.utc).timestamp() * 1000)
_TRUTH = generate(_SPEC, _END)


async def _noop_async(*_a: Any, **_k: Any) -> None:
    return None


def _next_id() -> Iterator[int]:
    i = 0
    while True:
        i += 1
        yield i


_IDS = _next_id()


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


def _stored(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    return hass_storage.get(CAPTURES_STORE_KEY, {}).get("data", {}).get("captures", [])


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)


async def _setup(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> Any:
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    seed_candidates(hass_storage, candidates, validated=True)
    return await async_setup_via_flow(hass)


async def test_state_idle_targets(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Idle state: open and latest null, max_open_min 60, the target lists filled."""
    await _setup(
        hass,
        hass_storage,
        energy_manager,
        std_prefs,
        [
            make_switched_candidate("sig-kettle", "Kettle", train_share=0.05),
            make_switched_candidate("sig-ph", "Unnamed capture", train_share=0.04),
        ],
    )
    ws = await hass_ws_client(hass)
    answer = await _send(ws, {"type": "powerguesser/capture/state"})
    assert answer["success"], answer
    result = answer["result"]
    assert result["open"] is None
    assert result["latest"] is None
    # LIVE_MAX_OPEN_S is 3600 s -> 60 minutes.
    assert result["max_open_min"] == LIVE_MAX_OPEN_S / 60
    candidates = {row["id"]: row["name"] for row in result["targets"]["candidates"]}
    assert candidates["sig-kettle"] == "Kettle"
    # A backend placeholder name is sent as null, never the English string.
    assert candidates["sig-ph"] is None
    assert isinstance(result["targets"]["devices"], list)


async def test_start_label_is_target_id(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Starting a candidate by id stores the id as the label, never the name (Q6)."""
    await _setup(
        hass,
        hass_storage,
        energy_manager,
        std_prefs,
        [make_switched_candidate("sig-kettle", "Kettle", train_share=0.05)],
    )
    ws = await hass_ws_client(hass)
    answer = await _send(
        ws,
        {
            "type": "powerguesser/capture/start",
            "target_type": "candidate",
            "target": "sig-kettle",
        },
    )
    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    record = _stored(hass_storage)[0]
    assert record["state"] == "recording"
    assert record["target_kind"] == "candidate"
    assert record["target_id"] == "sig-kettle"
    assert record["label"] == "sig-kettle"  # the id, never the display name "Kettle"
    # Clear the open capture so no timer lingers into the next test.
    await _send(ws, {"type": "powerguesser/capture/cancel"})


async def test_start_name_64_and_65(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A 64-character new-device name is accepted; a 65-character one is refused."""
    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)

    too_long = await _send(
        ws,
        {
            "type": "powerguesser/capture/start",
            "target_type": "new_device",
            "target": "x" * 65,
        },
    )
    assert too_long["success"], too_long
    assert too_long["result"]["ok"] is False
    assert too_long["result"]["refused"]["code"] == "invalid_name"
    assert _stored(hass_storage) == []  # the refused start added nothing

    ok = await _send(
        ws,
        {
            "type": "powerguesser/capture/start",
            "target_type": "new_device",
            "target": "y" * 64,
        },
    )
    assert ok["success"], ok
    assert ok["result"]["ok"] is True
    record = _stored(hass_storage)[0]
    assert record["new_device_name"] == "y" * 64
    assert record["label"] == "y" * 64
    await _send(ws, {"type": "powerguesser/capture/cancel"})


async def test_start_already_open(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A second start with a capture open is refused as already_open, adding nothing."""
    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    first = await _send(
        ws,
        {"type": "powerguesser/capture/start", "target_type": "new_device", "target": "Kettle"},
    )
    assert first["result"]["ok"] is True
    second = await _send(
        ws,
        {"type": "powerguesser/capture/start", "target_type": "new_device", "target": "Other"},
    )
    assert second["result"]["ok"] is False
    assert second["result"]["refused"]["code"] == "already_open"
    assert len(_stored(hass_storage)) == 1
    await _send(ws, {"type": "powerguesser/capture/cancel"})


async def test_stop_twice_one_settle(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Stop answers resolving; a second stop answers the same without a second write."""
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    started = await _send(
        ws,
        {"type": "powerguesser/capture/start", "target_type": "new_device", "target": "Kettle"},
    )
    capture_id = started["result"]["capture_id"]

    first = await _send(ws, {"type": "powerguesser/capture/stop", "capture_id": capture_id})
    assert first["result"]["ok"] is True
    assert first["result"]["state"] == "resolving"
    after_first = copy.deepcopy(_stored(hass_storage))

    second = await _send(ws, {"type": "powerguesser/capture/stop", "capture_id": capture_id})
    assert second["result"]["ok"] is True
    assert second["result"]["state"] == "resolving"
    assert _stored(hass_storage) == after_first  # no write on the second stop
    # Exactly one settle timer is armed.
    assert entry.runtime_data.captures._unsub_settle is not None
    # Cancel clears the timer; the late resolution writes nothing.
    cancelled = await _send(
        ws, {"type": "powerguesser/capture/cancel", "capture_id": capture_id}
    )
    assert cancelled["result"]["ok"] is True
    assert cancelled["result"]["state"] == "cancelled"


async def test_stop_without_open_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Stop with nothing open answers refused not_open; cancel of an unknown id not_found."""
    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    stop = await _send(ws, {"type": "powerguesser/capture/stop"})
    assert stop["result"]["ok"] is False
    assert stop["result"]["refused"]["code"] == "not_open"

    cancel = await _send(
        ws, {"type": "powerguesser/capture/cancel", "capture_id": "nope"}
    )
    assert cancel["result"]["ok"] is False
    assert cancel["result"]["refused"]["code"] == "not_found"


async def test_cancel(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Cancel moves the open capture to cancelled and is idempotent."""
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    started = await _send(
        ws,
        {"type": "powerguesser/capture/start", "target_type": "new_device", "target": "Kettle"},
    )
    capture_id = started["result"]["capture_id"]
    first = await _send(ws, {"type": "powerguesser/capture/cancel", "capture_id": capture_id})
    assert first["result"]["ok"] is True
    assert first["result"]["state"] == "cancelled"
    assert _stored(hass_storage)[0]["state"] == "cancelled"
    # Idempotent: a second cancel of the terminal record answers the same.
    second = await _send(ws, {"type": "powerguesser/capture/cancel", "capture_id": capture_id})
    assert second["result"]["ok"] is True
    assert second["result"]["state"] == "cancelled"
    assert entry.runtime_data.captures._unsub_settle is None


async def test_refusals_carry_no_names_or_bounds(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A refusal carries only a closed-set code and numeric details (T-11-19)."""
    import json

    from custom_components.powerguesser import panel_api

    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    refused_target = XSS_NAME + "x" * 40  # over 64 characters -> invalid_name
    answer = await _send(
        ws,
        {
            "type": "powerguesser/capture/start",
            "target_type": "new_device",
            "target": refused_target,
        },
    )
    refused = answer["result"]["refused"]
    assert refused["code"] in panel_api.CAPTURE_CODES
    # Only ints leave the server, and only the two numeric placeholder names.
    assert set(refused["details"]) <= {"min_seconds", "max_hours"}
    assert all(isinstance(value, int) for value in refused["details"].values())
    blob = json.dumps(answer)
    # The refusal never echoes the refused name or any exception text.
    assert "<img" not in blob and refused_target not in blob


async def test_capture_from_other_surface_is_shown(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A capture started through the service appears in capture/state's open (Q3)."""
    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    started = await hass.services.async_call(
        DOMAIN,
        "capture_start",
        {"label": "Kettle", "target_type": "new_device", "target": "Kettle"},
        blocking=True,
        return_response=True,
    )
    ws = await hass_ws_client(hass)
    answer = await _send(ws, {"type": "powerguesser/capture/state"})
    open_state = answer["result"]["open"]
    assert open_state is not None
    assert open_state["capture_id"] == started["capture_id"]
    assert open_state["state"] == "recording"
    assert open_state["target"]["kind"] == "candidate"
    assert open_state["target"]["name"] == "Kettle"
    await _send(ws, {"type": "powerguesser/capture/cancel"})


async def _synthetic_setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    end_ms: int | None = None,
) -> Any:
    """Set up an entry with a filled synthetic buffer (default end 2026-11-21).

    The live writer is silenced so it cannot inject NULL stale markers into the
    synthetic buffer while the test runs. No freezer: the buffer end is passed in
    (a caller needing the server's real "now" fills up to just past it).
    """
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    enabled, disabled = gate(float(_GRID_S), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(_GRID_S),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )
    await hass.async_block_till_done()
    await async_fill_synth_buffer(hass, entry, _SPEC, end_ms=end_ms or _END)
    writer = entry.runtime_data.writer
    monkeypatch.setattr(writer, "mark_stale", lambda *_a, **_k: None)
    monkeypatch.setattr(writer, "async_flush", _noop_async)
    return entry


def _clean_result(rise_ms: int, fall_ms: int) -> dict[str, Any]:
    return {
        "verdict": "clean",
        "quality_flags": [],
        "rise_ms": rise_ms,
        "fall_ms": fall_ms,
        "step_w": 2000.0,
        "dur_s": 600.0,
        "energy_wh": 300.0,
        "similar": {"top": [], "near_twin": False, "twin": None},
    }


def _terminal(
    capture_id: str,
    resolved_at: str,
    *,
    mode: str = "live",
    state: str = "done",
    target_id: str | None = None,
    result: dict[str, Any] | None,
    earlier: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "capture_id": capture_id,
        "mode": mode,
        "state": state,
        "resolved_at": resolved_at,
        "target_kind": "candidate",
        # A plain candidate id (not a cap_ preview id), so the injected record
        # never enters the capture-preview refit path.
        "target_id": target_id or "sig-kettle",
        "result": result,
        "earlier_runs": earlier,
    }


async def test_latest_any_surface(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """capture/state shows the newest terminal capture from any surface (Q3/F15)."""
    entry = await _synthetic_setup(hass, energy_manager, std_prefs, monkeypatch)
    captures = entry.runtime_data.captures
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    captures._records.append(
        _terminal(
            "live-1",
            "2026-11-21T20:00:00+00:00",
            result=_clean_result(on_ms, off_ms),
            earlier={
                "n": 5,
                "basis": "this capture's tolerance box on the last 14 days",
            },
        )
    )
    # A second, newer terminal window capture (mode window) is the one shown,
    # proving the card follows the newest terminal record from any surface.
    captures._records.append(
        _terminal(
            "window-1",
            "2030-01-01T00:00:00+00:00",
            mode="window",
            result=_clean_result(1_700_000_000_000, 1_700_000_600_000),
            earlier={
                "n": 3,
                "basis": "this capture's tolerance box on the last 21 days",
            },
        )
    )
    await captures._async_save()
    # Persisted, so it survives a reload (owner Q3).
    assert len(_stored(hass_storage)) == 2

    ws = await hass_ws_client(hass)
    answer = await _send(ws, {"type": "powerguesser/capture/state"})
    latest = answer["result"]["latest"]
    assert latest is not None
    assert latest["capture_id"] == "window-1"
    assert latest["mode"] == "window"
    assert latest["state"] == "done"
    assert latest["verdict"] == "clean"
    assert latest["rise_ms"] == 1_700_000_000_000
    assert latest["step_w"] == 2000.0
    # An earlier-runs count with its basis days (21) is carried through.
    assert latest["earlier"] == {"n": 3, "days": 21.0}


async def test_trace_ok_aged_none(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """capture/trace: ok for a settled pair, aged past the buffer, none without a pair."""
    entry = await _synthetic_setup(hass, energy_manager, std_prefs, monkeypatch)
    captures = entry.runtime_data.captures
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    # A pair inside the buffer -> ok.
    captures._records.append(
        _terminal("ok-1", "2026-11-21T20:00:00+00:00", result=_clean_result(on_ms, off_ms))
    )
    # A pair whose window precedes the buffer -> aged.
    captures._records.append(
        _terminal("aged-1", "2026-11-21T21:00:00+00:00", result=_clean_result(1_000, 2_000))
    )
    # A record without a snapped pair -> none.
    captures._records.append(
        _terminal("nopair-1", "2026-11-21T22:00:00+00:00", state="cancelled", result=None)
    )

    ws = await hass_ws_client(hass)
    ok = await _send(ws, {"type": "powerguesser/capture/trace", "capture_id": "ok-1"})
    assert ok["result"]["ok"] is True, ok
    assert ok["result"]["state"] == "ok"
    assert ok["result"]["trace"] is not None
    assert ok["result"]["trace"]["k"] >= 1

    aged = await _send(ws, {"type": "powerguesser/capture/trace", "capture_id": "aged-1"})
    assert aged["result"]["ok"] is True
    assert aged["result"]["state"] == "aged"
    assert aged["result"]["trace"] is None

    none = await _send(ws, {"type": "powerguesser/capture/trace", "capture_id": "nopair-1"})
    assert none["result"]["ok"] is True
    assert none["result"]["state"] == "none"
    assert none["result"]["trace"] is None

    # Unknown id: a typed not_found refusal.
    missing = await _send(ws, {"type": "powerguesser/capture/trace", "capture_id": "nope"})
    assert missing["result"]["ok"] is False
    assert missing["result"]["refused"]["code"] == "not_found"




async def test_delete_idempotent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Delete removes the record and answers ok; a second delete answers deleted false."""
    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    started = await _send(
        ws,
        {"type": "powerguesser/capture/start", "target_type": "new_device", "target": "Kettle"},
    )
    capture_id = started["result"]["capture_id"]

    first = await _send(
        ws, {"type": "powerguesser/capture/delete", "capture_id": capture_id}
    )
    assert first["result"]["ok"] is True
    assert first["result"]["deleted"] is True
    assert _stored(hass_storage) == []

    second = await _send(
        ws, {"type": "powerguesser/capture/delete", "capture_id": capture_id}
    )
    assert second["result"]["ok"] is True
    assert second["result"]["deleted"] is False


async def test_reassign_and_busy(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Reassign stores the typed name, refuses an open capture/unknown/too-long, unknown id."""
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    captures = entry.runtime_data.captures
    captures._records.append(
        _terminal(
            "done-1",
            "2026-11-21T20:00:00+00:00",
            result=_clean_result(1_700_000_000_000, 1_700_000_600_000),
        )
    )
    ws = await hass_ws_client(hass)

    moved = await _send(
        ws,
        {
            "type": "powerguesser/capture/reassign",
            "capture_id": "done-1",
            "target_type": "new_device",
            "target": "Toaster",
        },
    )
    assert moved["result"]["ok"] is True, moved
    record = next(x for x in captures._records if x["capture_id"] == "done-1")
    assert record["new_device_name"] == "Toaster"

    unknown_target = await _send(
        ws,
        {
            "type": "powerguesser/capture/reassign",
            "capture_id": "done-1",
            "target_type": "device",
            "target": "no-such-device",
        },
    )
    assert unknown_target["result"]["ok"] is False
    assert unknown_target["result"]["refused"]["code"] == "target_unknown"

    too_long = await _send(
        ws,
        {
            "type": "powerguesser/capture/reassign",
            "capture_id": "done-1",
            "target_type": "new_device",
            "target": "x" * 65,
        },
    )
    assert too_long["result"]["refused"]["code"] == "invalid_name"

    missing = await _send(
        ws,
        {
            "type": "powerguesser/capture/reassign",
            "capture_id": "nope",
            "target_type": "new_device",
            "target": "Toaster",
        },
    )
    assert missing["result"]["refused"]["code"] == "not_found"

    # An open capture is refused as busy.
    started = await _send(
        ws,
        {"type": "powerguesser/capture/start", "target_type": "new_device", "target": "Live"},
    )
    busy = await _send(
        ws,
        {
            "type": "powerguesser/capture/reassign",
            "capture_id": started["result"]["capture_id"],
            "target_type": "new_device",
            "target": "Toaster",
        },
    )
    assert busy["result"]["refused"]["code"] == "busy"
    await _send(ws, {"type": "powerguesser/capture/cancel"})


# --- Plan 11-06 Task 1: powerguesser/capture/residual (D-07) -----------------


def _now_ms() -> int:
    return int(round(dt_util.utcnow().timestamp() * 1000))


async def test_residual_newest_page_ends_now_and_flushes(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A range without end_ms ends at the server's now, after one writer flush."""
    # Fill the buffer so it extends past the real now, so the newest page has data.
    entry = await _synthetic_setup(
        hass, energy_manager, std_prefs, monkeypatch, end_ms=_now_ms() + 2 * 3_600_000
    )
    flushes: list[int] = []

    async def _flush() -> None:
        flushes.append(1)

    monkeypatch.setattr(entry.runtime_data.writer, "async_flush", _flush)

    ws = await hass_ws_client(hass)
    before = _now_ms()
    answer = await _send(ws, {"type": "powerguesser/capture/residual", "range_s": 3600})
    after = _now_ms()
    assert answer["success"], answer
    result = answer["result"]
    # The newest page ends at the server's now.
    assert before <= result["end_ms"] <= after
    # The start is end - 1 h aligned down to the 30 s grid.
    assert result["start_ms"] % 30_000 == 0
    assert 0 <= (result["end_ms"] - 3_600_000) - result["start_ms"] < 30_000
    assert result["grid_s"] == 30
    assert before <= result["loaded_at_ms"] <= after
    assert result["trace"]["k"] >= 1
    # The newest page flushes the writer once so the chart is not behind (A8).
    assert flushes == [1]


async def test_residual_clamps_to_now_and_90_days(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """end_ms is clamped to now and together with the range to the 90-day floor."""
    entry = await _synthetic_setup(
        hass, energy_manager, std_prefs, monkeypatch, end_ms=_now_ms() + 2 * 3_600_000
    )
    flushes: list[int] = []

    async def _flush() -> None:
        flushes.append(1)

    monkeypatch.setattr(entry.runtime_data.writer, "async_flush", _flush)

    ws = await hass_ws_client(hass)
    # A future end is clamped to now.
    before = _now_ms()
    future = await _send(
        ws,
        {
            "type": "powerguesser/capture/residual",
            "range_s": 86400,
            "end_ms": _now_ms() + 10_000_000,
        },
    )
    after = _now_ms()
    assert before <= future["result"]["end_ms"] <= after

    # A very old end is clamped so nothing earlier than now - 90 d is read; the
    # window keeps its full 7-day range above the floor.
    b2 = _now_ms()
    old = await _send(
        ws, {"type": "powerguesser/capture/residual", "range_s": 604800, "end_ms": 1}
    )
    a2 = _now_ms()
    result = old["result"]
    assert result["end_ms"] - result["start_ms"] == 7 * 86_400_000
    # The floor is exactly now - 90 d, so start + 90 d is the handler's now.
    assert b2 <= result["start_ms"] + 90 * 86_400_000 <= a2

    # A paged read (with end_ms) never flushes the writer.
    assert flushes == []


async def test_residual_range_is_closed_set(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """range_s is one of the four values; anything else answers invalid_format."""
    await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)

    bad = await _send(ws, {"type": "powerguesser/capture/residual", "range_s": 7200})
    assert bad["success"] is False
    assert bad["error"]["code"] == "invalid_format"

    for good in (3600, 21600, 86400, 604800):
        ok = await _send(ws, {"type": "powerguesser/capture/residual", "range_s": good})
        assert ok["success"], ok


async def test_residual_empty_buffer(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty buffer answers all-null buckets and a null buffer_start_ms."""
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [])
    # Stop the writer from re-seeding rows, then truncate any that landed.
    monkeypatch.setattr(entry.runtime_data.writer, "async_flush", _noop_async)
    await hass.async_block_till_done()
    conn = sqlite3.connect(entry.runtime_data.writer.db.path)
    conn.execute("DELETE FROM samples")
    conn.commit()
    conn.close()

    ws = await hass_ws_client(hass)
    answer = await _send(ws, {"type": "powerguesser/capture/residual", "range_s": 3600})
    assert answer["success"], answer
    result = answer["result"]
    assert result["buffer_start_ms"] is None
    assert result["newest_ms"] is None
    assert result["trace"]["w"]
    assert all(value is None for value in result["trace"]["w"])


async def test_residual_locked_buffer_answers_typed_error(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A locked/corrupt buffer answers the chart's typed error state, never an
    opaque websocket exception."""
    await _synthetic_setup(
        hass, energy_manager, std_prefs, monkeypatch, end_ms=_now_ms() + 2 * 3_600_000
    )

    def _locked(*_a: Any, **_k: Any) -> dict[str, Any]:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(panel_api, "read_residual", _locked)

    ws = await hass_ws_client(hass)
    answer = await _send(ws, {"type": "powerguesser/capture/residual", "range_s": 3600})
    assert answer["success"], answer
    result = answer["result"]
    assert result["state"] == "error"
    assert result["trace"] is None
    assert result["buffer_start_ms"] is None
    assert result["newest_ms"] is None


async def test_residual_ok_answer_carries_state_ok(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A readable buffer answers state ok with the trace (the typed-error
    contract's other half)."""
    await _synthetic_setup(
        hass, energy_manager, std_prefs, monkeypatch, end_ms=_now_ms() + 2 * 3_600_000
    )
    ws = await hass_ws_client(hass)
    answer = await _send(ws, {"type": "powerguesser/capture/residual", "range_s": 3600})
    assert answer["success"], answer
    assert answer["result"]["state"] == "ok"
    assert answer["result"]["trace"] is not None


# --- Plan 11-07 Task 1: capture/preview and capture/create (D-01, D-02) -------


def _iso(ms: int) -> str:
    return dt_util.utc_from_timestamp(ms / 1000.0).isoformat()


def _review_decisions(hass_storage: dict[str, Any]) -> dict[str, Any]:
    return hass_storage.get(REVIEW_STORE_KEY, {}).get("data", {}).get("decisions", {})


def _issues(hass: HomeAssistant) -> dict[str, Any]:
    from homeassistant.helpers import issue_registry as ir

    return dict(ir.async_get(hass).issues)


def _purity(hass: HomeAssistant, hass_storage: dict[str, Any], captures: Any) -> tuple:
    """The five things a preview must never change (T-11-28)."""
    return (
        copy.deepcopy(_stored(hass_storage)),
        copy.deepcopy(_review_decisions(hass_storage)),
        copy.deepcopy(captures.records),
        copy.deepcopy(captures.holdout_windows()),
        copy.deepcopy(_issues(hass)),
    )


async def _preview_setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    hass_storage: dict[str, Any],
    candidates: list[dict[str, Any]] | None = None,
    end_ms: int | None = None,
) -> Any:
    if candidates:
        seed_candidates(hass_storage, candidates, validated=True)
    return await _synthetic_setup(
        hass, energy_manager, std_prefs, monkeypatch, end_ms=end_ms
    )


async def _preview(
    ws: Any,
    start_ms: int,
    end_ms: int,
    *,
    target_type: str = "new_device",
    target: str = "Kettle",
    start_text: str | None = None,
    end_text: str | None = None,
) -> dict[str, Any]:
    return await _send(
        ws,
        {
            "type": "powerguesser/capture/preview",
            "start": start_text if start_text is not None else _iso(start_ms),
            "end": end_text if end_text is not None else _iso(end_ms),
            "target_type": target_type,
            "target": target,
        },
    )


async def _create(
    ws: Any,
    start_ms: int,
    end_ms: int,
    *,
    target_type: str = "new_device",
    target: str = "Kettle",
    expect: tuple[int | None, int | None],
) -> dict[str, Any]:
    return await _send(
        ws,
        {
            "type": "powerguesser/capture/create",
            "start": _iso(start_ms),
            "end": _iso(end_ms),
            "target_type": target_type,
            "target": target,
            "expect_rise_ms": expect[0],
            "expect_fall_ms": expect[1],
        },
    )


async def test_preview_writes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A clean, contaminated, none and refused preview leave every store unchanged (D-01)."""
    kettle = make_switched_candidate("sig-kettle", "Kettle")
    entry = await _preview_setup(
        hass, energy_manager, std_prefs, monkeypatch, hass_storage, candidates=[kettle]
    )
    captures = entry.runtime_data.captures
    on_ms, off_ms = _TRUTH.kettle_runs[-1]

    # earlier_runs must never be reached by a preview (D-01: not part of it).
    def _boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("earlier_runs reached by a preview")

    monkeypatch.setattr(capture_mod, "earlier_runs", _boom)

    events: list[dict[str, Any]] = []
    unsub = hass.bus.async_listen(DOMAIN, lambda event: events.append(dict(event.data)))
    try:
        ws = await hass_ws_client(hass)
        before = _purity(hass, hass_storage, captures)

        clean = await _preview(ws, on_ms - 45_000, off_ms + 50_000)
        assert clean["result"]["ok"] is True, clean
        assert clean["result"]["preview"]["verdict"] == "clean"

        quiet = off_ms + 45 * 60 * 1000
        none = await _preview(ws, quiet, quiet + 5 * 60 * 1000)
        assert none["result"]["ok"] is True, none
        assert none["result"]["preview"]["verdict"] == "none"
        assert none["result"]["preview"]["trace"] is None

        refused = await _preview(
            ws, on_ms, off_ms, end_text="2030-01-01T00:00:00+00:00"
        )
        assert refused["result"]["ok"] is False
        assert refused["result"]["refused"]["code"] == "future_end"

        real_snap = capture_mod.snap.snap_run

        def _contaminated(*a: Any, **k: Any) -> Any:
            out = real_snap(*a, **k)
            if out.get("result") is not None:
                out["result"]["verdict"] = "contaminated"
                out["result"]["quality_flags"] = ["inside_edges"]
            return out

        monkeypatch.setattr(capture_mod.snap, "snap_run", _contaminated)
        cont = await _preview(ws, on_ms - 45_000, off_ms + 50_000)
        assert cont["result"]["preview"]["verdict"] == "contaminated"
        monkeypatch.setattr(capture_mod.snap, "snap_run", real_snap)

        after = _purity(hass, hass_storage, captures)
        assert after == before
        assert [e for e in events if e.get("type") == CAPTURE_FINISHED] == []
    finally:
        unsub()


async def test_preview_equals_commit(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The committed record equals the preview and a capture_window record (D-01)."""
    kettle = make_switched_candidate("sig-kettle", "Kettle")
    entry = await _preview_setup(
        hass, energy_manager, std_prefs, monkeypatch, hass_storage, candidates=[kettle]
    )
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    prev = await _preview(ws, on_ms - 45_000, off_ms + 50_000)
    preview = prev["result"]["preview"]
    assert preview["verdict"] == "clean"

    created = await _create(
        ws, on_ms - 45_000, off_ms + 50_000, expect=(preview["rise_ms"], preview["fall_ms"])
    )
    assert created["result"]["ok"] is True, created
    capture = created["result"]["capture"]
    assert capture["rise_ms"] == preview["rise_ms"]
    assert capture["fall_ms"] == preview["fall_ms"]
    assert capture["verdict"] == preview["verdict"]
    assert capture["step_w"] == preview["step_w"]

    # The create-made record has exactly the keys a capture_window record has.
    await hass.services.async_call(
        DOMAIN,
        "capture_window",
        {
            "start": _iso(on_ms - 45_000),
            "end": _iso(off_ms + 50_000),
            "label": "kettle",
            "target_type": "new_device",
            "target": "Kettle",
        },
        blocking=True,
        return_response=True,
    )
    records = _stored(hass_storage)
    assert len(records) == 2
    assert set(records[0].keys()) == set(records[1].keys())

    # Review/list then contains the capture preview with the typed name.
    listing = await _send(ws, {"type": "powerguesser/review/list"})
    rows = listing["result"]["candidates"]
    assert any(
        row["name"] == "Kettle" and row["status"] == "capture_preview" for row in rows
    ), rows


async def test_preview_excludes_own_target(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A candidate or device target never lists itself as similar or twin (D-01)."""
    kettle = make_switched_candidate("sig-kettle", "Kettle")
    heater = make_switched_candidate("sig-heater", "Heater", rise_w=9000.0)
    entry = await _preview_setup(
        hass,
        energy_manager,
        std_prefs,
        monkeypatch,
        hass_storage,
        candidates=[kettle, heater],
    )
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    # Candidate target: its own name is absent from similar and twin.
    by_candidate = await _preview(
        ws, on_ms - 45_000, off_ms + 50_000, target_type="candidate", target="sig-kettle"
    )
    preview = by_candidate["result"]["preview"]
    assert all(row["name"] != "Kettle" for row in preview["similar"])
    assert preview["near_twin"] is False
    assert preview["twin"] is None

    # Device target: confirm the kettle, then it must not list itself either.
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    devices = entry.runtime_data.devices.confirmed_entries()
    uuid = str(devices[0]["device_uuid"])
    by_device = await _preview(
        ws, on_ms - 45_000, off_ms + 50_000, target_type="device", target=uuid
    )
    device_preview = by_device["result"]["preview"]
    assert all(row["name"] != "Kettle" for row in device_preview["similar"])
    assert device_preview["near_twin"] is False

    # A new device with an empty target previews (the name is required only at Create).
    unnamed = await _preview(ws, on_ms - 45_000, off_ms + 50_000, target="")
    assert unnamed["result"]["ok"] is True, unnamed


async def test_preview_without_name(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty name previews but is refused at Create; 64 chars work, 65 do not."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    # visible_candidates() is read exactly once per preview.
    learning = entry.runtime_data.learning
    calls: list[int] = []
    real_visible = learning.visible_candidates

    def _counted() -> Any:
        calls.append(1)
        return real_visible()

    monkeypatch.setattr(learning, "visible_candidates", _counted)

    prev = await _preview(ws, on_ms - 45_000, off_ms + 50_000, target="")
    assert prev["result"]["ok"] is True, prev
    assert len(calls) == 1
    times = (prev["result"]["preview"]["rise_ms"], prev["result"]["preview"]["fall_ms"])

    empty = await _create(ws, on_ms - 45_000, off_ms + 50_000, target="", expect=times)
    assert empty["result"]["ok"] is False
    assert empty["result"]["refused"]["code"] == "invalid_name"

    ok = await _create(ws, on_ms - 45_000, off_ms + 50_000, target="y" * 64, expect=times)
    assert ok["result"]["ok"] is True, ok

    long = await _create(ws, on_ms - 45_000, off_ms + 50_000, target="x" * 65, expect=times)
    assert long["result"]["ok"] is False
    assert long["result"]["refused"]["code"] == "invalid_name"


async def test_create_resnap_refuses_before_first_write(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A buffer that re-snaps differently answers resnap and writes nothing (D-02)."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    captures = entry.runtime_data.captures
    on_ms, off_ms = _TRUTH.kettle_runs[-1]

    def _boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("earlier_runs reached by a refused commit")

    monkeypatch.setattr(capture_mod, "earlier_runs", _boom)

    real_snap = capture_mod.snap.snap_run
    state = {"n": 0}

    def _shift(*a: Any, **k: Any) -> Any:
        out = real_snap(*a, **k)
        state["n"] += 1
        result = out.get("result")
        if state["n"] >= 2 and result is not None and result.get("rise_ms") is not None:
            result["rise_ms"] = int(result["rise_ms"]) + 30_000
        return out

    ws = await hass_ws_client(hass)
    monkeypatch.setattr(capture_mod.snap, "snap_run", _shift)

    prev = await _preview(ws, on_ms - 45_000, off_ms + 50_000)
    preview = prev["result"]["preview"]
    assert preview["verdict"] == "clean"
    before = _purity(hass, hass_storage, captures)

    refused = await _create(
        ws, on_ms - 45_000, off_ms + 50_000, expect=(preview["rise_ms"], preview["fall_ms"])
    )
    assert refused["result"]["ok"] is False
    assert refused["result"]["refused"]["code"] == "resnap"
    # The answer carries the new preview to accept.
    assert refused["result"]["preview"]["rise_ms"] == preview["rise_ms"] + 30_000

    # Expect values that never matched behave the same.
    never = await _create(ws, on_ms - 45_000, off_ms + 50_000, expect=(1, 2))
    assert never["result"]["refused"]["code"] == "resnap"

    assert _purity(hass, hass_storage, captures) == before


async def test_create_near_twin_change_commits(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A change only in the near-twin result never refuses the commit (D-02)."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    prev = await _preview(ws, on_ms - 45_000, off_ms + 50_000)
    preview = prev["result"]["preview"]

    def _twin(*_a: Any, **_k: Any) -> dict[str, Any]:
        return {
            "top": [],
            "near_twin": True,
            "twin": {"id": "sig-other", "kind": "candidate", "name": "Other"},
        }

    monkeypatch.setattr(capture_mod, "similar", _twin)
    created = await _create(
        ws, on_ms - 45_000, off_ms + 50_000, expect=(preview["rise_ms"], preview["fall_ms"])
    )
    assert created["result"]["ok"] is True, created
    record = _stored(hass_storage)[0]
    assert record["result"]["similar"]["near_twin"] is True


async def test_create_verdict_change_commits(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A verdict change with equal times commits and returns the stored verdict (D-02)."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    prev = await _preview(ws, on_ms - 45_000, off_ms + 50_000)
    preview = prev["result"]["preview"]

    real_snap = capture_mod.snap.snap_run
    state = {"n": 0}

    def _flip(*a: Any, **k: Any) -> Any:
        out = real_snap(*a, **k)
        state["n"] += 1
        result = out.get("result")
        if state["n"] >= 1 and result is not None:
            result["verdict"] = "contaminated"
            result["quality_flags"] = ["inside_edges"]
        return out

    monkeypatch.setattr(capture_mod.snap, "snap_run", _flip)
    created = await _create(
        ws, on_ms - 45_000, off_ms + 50_000, expect=(preview["rise_ms"], preview["fall_ms"])
    )
    assert created["result"]["ok"] is True, created
    assert created["result"]["capture"]["verdict"] == "contaminated"


async def test_create_lands_in_review(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A created capture lands in Review and shows as the newest terminal record."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    prev = await _preview(ws, on_ms - 45_000, off_ms + 50_000, target="New Kettle")
    preview = prev["result"]["preview"]
    created = await _create(
        ws,
        on_ms - 45_000,
        off_ms + 50_000,
        target="New Kettle",
        expect=(preview["rise_ms"], preview["fall_ms"]),
    )
    assert created["result"]["ok"] is True, created
    assert created["result"]["capture"]["mode"] == "window"
    assert created["result"]["capture"]["target"]["name"] == "New Kettle"

    listing = await _send(ws, {"type": "powerguesser/review/list"})
    rows = listing["result"]["candidates"]
    assert any(
        row["name"] == "New Kettle" and row["status"] == "capture_preview" for row in rows
    ), rows

    state = await _send(ws, {"type": "powerguesser/capture/state"})
    assert state["result"]["latest"]["mode"] == "window"
    assert state["result"]["latest"]["target"]["name"] == "New Kettle"


async def _insert_grid_anomaly(hass: HomeAssistant, entry: Any, ts_ms: int) -> None:
    """Write a 90 s grid outage: the NULL marker plus no real reading for 90 s (C1)."""
    from tests.fixtures.learning.synth import ENTITY_GRID

    def _do() -> None:
        db = entry.runtime_data.writer.db
        rows = db.channel_rows()
        grid_ch = next(ch for ch, eid, _role, _kind in rows if eid == ENTITY_GRID)
        conn = sqlite3.connect(db.path)
        try:
            conn.execute(
                "DELETE FROM samples WHERE ch = ? AND ts > ? AND ts <= ?",
                (grid_ch, ts_ms, ts_ms + 90_000),
            )
            conn.execute(
                "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, NULL)",
                (ts_ms, grid_ch),
            )
            conn.commit()
        finally:
            conn.close()

    await hass.async_add_executor_job(_do)
    await hass.async_block_till_done()


async def test_window_refusal_codes(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each window refusal maps to its closed-set code with no other detail (T-11-19)."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    ws = await hass_ws_client(hass)

    def _assert_refused(answer: dict[str, Any], code: str) -> None:
        assert answer["result"]["ok"] is False, answer
        refused = answer["result"]["refused"]
        assert refused["code"] == code, refused
        assert set(refused["details"]) <= {"min_seconds", "max_hours"}
        assert all(isinstance(v, int) for v in refused["details"].values())

    _assert_refused(
        await _preview(ws, on_ms, on_ms, end_text=_iso(on_ms)), "invalid_window"
    )
    _assert_refused(
        await _preview(ws, on_ms, off_ms, end_text=_iso(now_ms + 60_000)), "future_end"
    )
    _assert_refused(
        await _preview(ws, on_ms, on_ms + 6 * 3_600_000 + 1_000), "window_too_long"
    )
    _assert_refused(
        await _preview(ws, on_ms, on_ms + _GRID_S * 1000), "too_short_for_rate"
    )
    _assert_refused(
        await _preview(ws, on_ms - 5 * 86_400_000, on_ms - 5 * 86_400_000 + 300_000),
        "outside_buffer",
    )

    # across_gap: a NULL gross row inside the window.
    slot = off_ms + 1_800_000
    await _insert_grid_anomaly(hass, entry, slot)
    _assert_refused(
        await _preview(ws, slot - 300_000, slot + 300_000), "across_gap"
    )

    # interval_too_coarse: republish a 60 s grid so STEP is disabled.
    enabled, disabled = gate(60.0, False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=60.0,
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )
    await hass.async_block_till_done()
    _assert_refused(await _preview(ws, on_ms, off_ms), "interval_too_coarse")

    # DST: a naive local time in an ambiguous or skipped hour is refused.
    await hass.config.async_set_time_zone("Europe/Berlin")
    ambiguous = await _send(
        ws,
        {
            "type": "powerguesser/capture/preview",
            "start": "2026-10-25T02:30:00",
            "end": "2026-10-25T02:40:00",
            "target_type": "new_device",
            "target": "Kettle",
        },
    )
    _assert_refused(ambiguous, "ambiguous_local_time")
    nonexistent = await _send(
        ws,
        {
            "type": "powerguesser/capture/preview",
            "start": "2026-03-29T02:30:00",
            "end": "2026-03-29T02:40:00",
            "target_type": "new_device",
            "target": "Kettle",
        },
    )
    _assert_refused(nonexistent, "nonexistent_local_time")

    # A malformed ISO, year 1 or an over-long string answer invalid_format.
    for bad in ("not-a-time", "0001-01-01T00:00:00", "x" * 60):
        answer = await _send(
            ws,
            {
                "type": "powerguesser/capture/preview",
                "start": bad,
                "end": _iso(off_ms),
                "target_type": "new_device",
                "target": "Kettle",
            },
        )
        assert answer["success"] is False, answer
        assert answer["error"]["code"] == "invalid_format", answer


async def test_preview_vanished_target_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A preview of a replaced target answers the Phase 10 conflict (UI-SPEC)."""
    entry = await _preview_setup(hass, energy_manager, std_prefs, monkeypatch, hass_storage)
    on_ms, off_ms = _TRUTH.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    unknown = await _preview(
        ws, on_ms, off_ms, target_type="candidate", target="no-such-candidate"
    )
    assert unknown["success"] is False, unknown
    assert unknown["error"]["code"] == "conflict"

    gone_device = await _preview(
        ws, on_ms, off_ms, target_type="device", target="no-such-device"
    )
    assert gone_device["success"] is False
    assert gone_device["error"]["code"] == "conflict"
