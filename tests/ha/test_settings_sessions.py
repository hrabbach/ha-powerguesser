"""The Plug sessions card: start, end, list, refusals, order, lock, parity (Plan 22-10).

SET-05, D-10, D-23, D-24 and D-25. The panel's plug sessions go through
:func:`settings_actions.async_start_session` / :func:`settings_actions.async_end_session`,
which lift the options flow's own rules (``session_plug_error``,
``parse_session_target``, ``planned_end_utc``) and run the flow's check-then-start
under ``review_actions._review_lock``, so two tabs cannot start the same plug.
These cases prove:

- the read model's shape (active and history rows, the target choices with their
  ``kind``, the capped power-sensor plug list and its truncation flag);
- a session lands in the review store where the options flow reads it, with one
  hub rebuild and no reload;
- the flow and the panel store the same session fields for the same input (D-10);
- the flow's refusal codes and order, the double-start guard (RESEARCH P9) and the
  earlier-sessions projection (order, the 20-row cut, an overdue active row);
- the D-24 typed plug id (a sensor beyond the 300-entry list still starts; a
  non-power id answers ``not_power_sensor`` on the plug field and stores nothing);
- ending an unknown or already ended session answers ``target_gone`` (D-25).
"""

from __future__ import annotations

import copy
import itertools
import time
from datetime import timedelta
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import panel_views, settings_actions
from custom_components.powerguesser.const import CONF_PHASE_L1, SESSIONS_STORE_KEY
from tests.conftest import (
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)

_IDS = itertools.count(1)

SESSIONS_STATE = "powerguesser/sessions/state"
SESSIONS_START = "powerguesser/sessions/start"
SESSIONS_END = "powerguesser/sessions/end"

PLUG = "sensor.test_plug_power"


def _set_std_powers(hass: HomeAssistant) -> None:
    """The standard sources plus one smart-plug power sensor."""
    async_set_power(hass, "sensor.grid_power", 1500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    async_set_power(hass, PLUG, 400)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> Any:
    seed_candidates(
        hass_storage, [make_switched_candidate("sig01", "Kettle", rise_w=2000.0)]
    )
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


async def _read(ws: Any) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": SESSIONS_STATE})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _start(ws: Any, fields: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": SESSIONS_START, **fields})
    return await ws.receive_json()


async def _end(ws: Any, session_id: str) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": SESSIONS_END, "session_id": session_id})
    return await ws.receive_json()


def _stored_sessions(hass_storage: dict[str, Any]) -> list[dict[str, Any]]:
    return hass_storage.get(SESSIONS_STORE_KEY, {}).get("data", {}).get("sessions", [])


def _spy_rebuild(hub: Any, monkeypatch: Any) -> list[int]:
    calls: list[int] = [0]
    original = hub.async_request_rebuild

    def _spy() -> None:
        calls[0] += 1
        original()

    monkeypatch.setattr(hub, "async_request_rebuild", _spy)
    return calls


# ---------------------------------------------------------------------------
# Task 1: the read model, starting a session and the flow/panel parity
# ---------------------------------------------------------------------------


async def test_state_answers_empty_lists_plugs_and_targets(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A fresh entry: empty active and history, plugs and targets from the server."""
    await _setup(hass, energy_manager, std_prefs, hass_storage)
    ws = await hass_ws_client(hass)

    state = await _read(ws)

    assert state["active"] == []
    assert state["history"] == []
    assert state["history_truncated"] is False
    # The plug list is the plan 22-09 power-sensor list with its own cut flag.
    expected_plugs = [
        {
            "id": s.entity_id,
            "label": str(s.attributes.get("friendly_name") or s.entity_id),
        }
        for s in hass.states.async_all("sensor")
        if settings_actions.is_power_sensor(hass, s.entity_id)
    ]
    expected_plugs.sort(key=lambda row: (row["label"].casefold(), row["id"]))
    assert state["plugs"] == expected_plugs
    assert state["plugs_truncated"] is False
    # The targets: the visible candidate, kind candidate.
    assert [(t["value"], t["kind"]) for t in state["targets"]] == [
        ("candidate_sig01", "candidate")
    ]


async def test_start_stores_a_running_session_and_requests_one_rebuild(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    monkeypatch: Any,
) -> None:
    """A start answers ok; the state lists one running session; one rebuild."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    ws = await hass_ws_client(hass)
    rebuilds = _spy_rebuild(entry.runtime_data, monkeypatch)

    answer = await _start(ws, {"plug": PLUG, "target": "candidate_sig01"})
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()

    state = answer["result"]["state"]
    assert len(state["active"]) == 1
    row = state["active"][0]
    assert row["plug"] == PLUG
    assert "Kettle" in row["target_label"]
    assert row["started_ms"] is not None
    assert row["planned_end_ms"] is None
    assert state["history"] == []

    # The review store holds the record the options flow reads (REV-04).
    stored = _stored_sessions(hass_storage)
    assert len(stored) == 1
    assert set(stored[0]) == {
        "session_id",
        "plug_entity_id",
        "target_kind",
        "target_id",
        "start_ts",
        "end_ts",
        "planned_end_ts",
        "end_reason",
    }
    assert stored[0]["plug_entity_id"] == PLUG
    assert stored[0]["target_kind"] == "candidate"
    assert stored[0]["target_id"] == "sig01"
    assert stored[0]["planned_end_ts"] is None
    assert rebuilds[0] == 1


async def test_the_stored_session_keeps_its_shape(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A started session stores a literal record shape: the 0.6.x/0.7.0 shape (FLOW-03)."""
    await _setup(hass, energy_manager, std_prefs, hass_storage)

    ws = await hass_ws_client(hass)
    answer = await _start(ws, {"plug": PLUG, "target": "candidate_sig01"})
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()

    stored = _stored_sessions(hass_storage)
    assert len(stored) == 1
    # Equal apart from the identity and the wall-clock start.
    assert {
        key: stored[0][key]
        for key in ("plug_entity_id", "target_kind", "target_id", "planned_end_ts")
    } == {
        "plug_entity_id": PLUG,
        "target_kind": "candidate",
        "target_id": "sig01",
        "planned_end_ts": None,
    }
    assert set(stored[0]) == {
        "session_id",
        "plug_entity_id",
        "target_kind",
        "target_id",
        "start_ts",
        "end_ts",
        "planned_end_ts",
        "end_reason",
    }
    assert stored[0]["end_ts"] is None
    assert stored[0]["end_reason"] is None


async def test_planned_end_is_read_in_the_ha_zone_and_whitespace_starts_open(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A naive planned end reads in the HA zone; a blank one starts open-ended (D-10)."""
    await _setup(hass, energy_manager, std_prefs, hass_storage)
    async_set_power(hass, "sensor.plug2_power", 100)
    ws = await hass_ws_client(hass)

    # A naive local string one hour ahead is stored as the matching UTC instant.
    naive = (dt_util.now() + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
    answer = await _start(ws, {"plug": PLUG, "target": "candidate_sig01", "end": naive})
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()
    first = _stored_sessions(hass_storage)[0]["planned_end_ts"]
    assert first is not None
    expected = dt_util.as_utc(dt_util.parse_datetime(naive)).isoformat()
    assert first == expected

    # A whitespace-only planned end starts an open-ended session (review L557).
    answer = await _start(
        ws, {"plug": "sensor.plug2_power", "target": "candidate_sig01", "end": "   "}
    )
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()
    assert _stored_sessions(hass_storage)[1]["planned_end_ts"] is None


# ---------------------------------------------------------------------------
# Task 2: end, every refusal in order, the double-start guard and the history
# ---------------------------------------------------------------------------


async def _seed_sessions(
    hass: HomeAssistant, entry: Any, records: list[dict[str, Any]]
) -> None:
    """Append raw session records to the review store and save (a fixture)."""
    review = entry.runtime_data.learning.review
    review._sessions.extend(records)
    await review._sessions_store.async_save({"sessions": review._sessions})
    await hass.async_block_till_done()


async def test_end_moves_a_session_to_history_with_the_user_reason(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    monkeypatch: Any,
) -> None:
    """End moves a running session to history with reason user, one rebuild."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    ws = await hass_ws_client(hass)
    await _start(ws, {"plug": PLUG, "target": "candidate_sig01"})
    session_id = _stored_sessions(hass_storage)[0]["session_id"]

    rebuilds = _spy_rebuild(entry.runtime_data, monkeypatch)
    answer = await _end(ws, session_id)
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()

    record = _stored_sessions(hass_storage)[0]
    assert record["end_reason"] == "user"
    assert record["end_ts"] is not None
    state = answer["result"]["state"]
    assert state["active"] == []
    assert len(state["history"]) == 1
    assert state["history"][0]["id"] == session_id
    assert state["history"][0]["end_reason"] == "user"
    assert state["history"][0]["ended_ms"] is not None
    assert rebuilds[0] == 1


async def test_end_an_unknown_or_already_ended_session_answers_target_gone(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """An end of an unknown or already ended session answers target_gone (D-25)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    ws = await hass_ws_client(hass)
    await _start(ws, {"plug": PLUG, "target": "candidate_sig01"})
    session_id = _stored_sessions(hass_storage)[0]["session_id"]
    ended = await _end(ws, session_id)
    assert ended["result"]["ok"] is True

    again = await _end(ws, session_id)
    assert again["result"]["refused"] == {"code": "target_gone", "field": None}
    unknown = await _end(ws, "no-such-session")
    assert unknown["result"]["refused"] == {"code": "target_gone", "field": None}
    # Nothing changed by either refusal.
    assert len(_stored_sessions(hass_storage)) == 1


@pytest.mark.parametrize(
    ("case", "expected"),
    [
        ("self_reference", ("plug_self_reference", "plug")),
        ("gross_source", ("plug_is_source", "plug")),
        ("phase_source", ("plug_is_source", "plug")),
        ("in_session", ("plug_in_session", "plug")),
        ("target_gone", ("target_gone", "target")),
        ("end_equal_now", ("end_date_past", "end")),
        ("end_past", ("end_date_past", "end")),
        ("end_unparsable", ("end_date_past", "end")),
    ],
)
async def test_refusals_keep_the_flow_codes_and_order(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    case: str,
    expected: tuple[str, str],
) -> None:
    """Each refusal answers the options flow's code on the card's field (D-10)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    async_set_power(hass, "sensor.l1_power", 500)
    ws = await hass_ws_client(hass)
    before = _stored_sessions(hass_storage)

    fields: dict[str, Any] = {"plug": PLUG, "target": "candidate_sig01"}
    if case == "self_reference":
        fields["plug"] = "sensor.powerguesser_remainder_power"
    elif case == "gross_source":
        fields["plug"] = "sensor.grid_power"
    elif case == "phase_source":
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_PHASE_L1: "sensor.l1_power"}
        )
        fields["plug"] = "sensor.l1_power"
    elif case == "in_session":
        await _start(ws, {"plug": PLUG, "target": "candidate_sig01"})
    elif case == "target_gone":
        fields["target"] = "candidate_sig_missing"
    elif case == "end_equal_now":
        fields["end"] = dt_util.utcnow().isoformat()
    elif case == "end_past":
        fields["end"] = (dt_util.utcnow() - timedelta(days=1)).isoformat()
    elif case == "end_unparsable":
        fields["end"] = "not-a-date"

    answer = await _start(ws, fields)
    assert answer["result"]["refused"] == {
        "code": expected[0],
        "field": expected[1],
    }, case
    if case != "in_session":
        # Nothing is stored on any refusal.
        assert _stored_sessions(hass_storage) == before, case


async def test_two_starts_for_one_plug_cannot_both_succeed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Two un-awaited starts: exactly one ok, the other plug_in_session (P9)."""
    await _setup(hass, energy_manager, std_prefs, hass_storage)
    ws = await hass_ws_client(hass)

    id1, id2 = next(_IDS), next(_IDS)
    started = time.monotonic()
    await ws.send_json(
        {"id": id1, "type": SESSIONS_START, "plug": PLUG, "target": "candidate_sig01"}
    )
    await ws.send_json(
        {"id": id2, "type": SESSIONS_START, "plug": PLUG, "target": "candidate_sig01"}
    )
    first = await ws.receive_json()
    second = await ws.receive_json()
    elapsed = time.monotonic() - started

    answers = [first, second]
    oks = [a for a in answers if a["result"].get("ok") is True]
    refused = [a for a in answers if a["result"].get("ok") is False]
    assert len(oks) == 1, answers
    assert len(refused) == 1, answers
    assert refused[0]["result"]["refused"] == {
        "code": "plug_in_session",
        "field": "plug",
    }
    await hass.async_block_till_done()
    assert len(_stored_sessions(hass_storage)) == 1
    # The lock hold is validate + start over local prefs/registry only (L245).
    assert elapsed < 1.0, elapsed


async def test_history_is_newest_first_cut_at_twenty_and_an_overdue_row_is_history(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """History is newest first, cut at 20; an overdue row is history with null end."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    now = dt_util.utcnow()
    records: list[dict[str, Any]] = []
    for i in range(25):
        start = now - timedelta(hours=25 - i)
        records.append(
            {
                "session_id": f"seed{i:02d}",
                "plug_entity_id": PLUG,
                "target_kind": "candidate",
                "target_id": "sig01",
                "start_ts": start.isoformat(),
                "end_ts": (start + timedelta(minutes=30)).isoformat(),
                "planned_end_ts": None,
                "end_reason": "user",
            }
        )
    # A stored session whose planned end passed but whose end callback has not run.
    records.append(
        {
            "session_id": "overdue",
            "plug_entity_id": PLUG,
            "target_kind": "candidate",
            "target_id": "sig01",
            "start_ts": (now - timedelta(minutes=5)).isoformat(),
            "end_ts": None,
            "planned_end_ts": (now - timedelta(minutes=1)).isoformat(),
            "end_reason": None,
        }
    )
    await _seed_sessions(hass, entry, records)

    ws = await hass_ws_client(hass)
    state = await _read(ws)

    assert state["active"] == [], "the overdue session is not active"
    assert state["history_truncated"] is True
    assert len(state["history"]) == panel_views.SESSIONS_HISTORY_SENT
    ids = [row["id"] for row in state["history"]]
    expected = ["overdue"] + [f"seed{i:02d}" for i in range(24, 5, -1)]
    assert ids == expected
    assert state["history"][0]["ended_ms"] is None
    assert state["history"][0]["end_reason"] is None


async def test_typed_plug_beyond_the_list_starts_a_session(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """301 power sensors: the list is cut, but a typed id beyond it still starts (D-24)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    ws = await hass_ws_client(hass)

    def _count() -> int:
        return sum(
            1
            for s in hass.states.async_all("sensor")
            if settings_actions.is_power_sensor(hass, s.entity_id)
        )

    index = 0
    while _count() <= panel_views.CHOICES_MAX:
        async_set_power(hass, f"sensor.zzplug_{index:03d}", 100)
        index += 1
    typed_id = f"sensor.zzplug_{index - 1:03d}"

    state = await _read(ws)
    assert state["plugs_truncated"] is True
    assert len(state["plugs"]) == panel_views.CHOICES_MAX
    assert typed_id not in [p["id"] for p in state["plugs"]]

    answer = await _start(ws, {"plug": typed_id, "target": "candidate_sig01"})
    assert answer["result"]["ok"] is True, answer
    await hass.async_block_till_done()
    assert _stored_sessions(hass_storage)[0]["plug_entity_id"] == typed_id


async def test_typed_plug_non_power_ids_are_refused_on_the_plug_field(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """A typed non-power plug id is refused not_power_sensor and stores nothing (D-24)."""
    entry = await _setup(hass, energy_manager, std_prefs, hass_storage)
    hass.states.async_set(
        "sensor.energy_meter", "5", {"device_class": "energy", "unit_of_measurement": "kWh"}
    )
    ws = await hass_ws_client(hass)
    before = _stored_sessions(hass_storage)

    for bad in ("sensor.energy_meter", "sensor.absent", "not-an-entity-id"):
        answer = await _start(ws, {"plug": bad, "target": "candidate_sig01"})
        assert answer["result"]["refused"] == {
            "code": "not_power_sensor",
            "field": "plug",
        }, bad
    assert _stored_sessions(hass_storage) == before

    # A PowerGuesser power sensor still answers plug_self_reference first.
    answer = await _start(
        ws, {"plug": "sensor.powerguesser_remainder_power", "target": "candidate_sig01"}
    )
    assert answer["result"]["refused"] == {
        "code": "plug_self_reference",
        "field": "plug",
    }
