"""HA tests for the admin-gated ``powerguesser/*`` websocket commands (PANEL-01).

Plan 10-01 Task 2: every registered ``powerguesser/*`` command refuses a
read-only (non-admin) connection with ``unauthorized`` (D-05), the registered set
equals ``SAMPLE_MESSAGES`` so a new command without a sample fails the test, an
admin gets the info answer, and an unloaded entry answers ``not_loaded``.

``SAMPLE_MESSAGES`` must map every command type to a schema-valid message,
otherwise ``invalid_format`` fires before the admin check. Plans 10-05, 10-07 and
10-08 add their commands here.
"""

import copy
from collections.abc import Iterator
import json
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_api, review_actions
from custom_components.powerguesser.const import REVIEW_STORE_KEY
from custom_components.powerguesser.engine.learning.evidence import (
    EVIDENCE_VERSION,
    MIN_RHYTHM_RUNS,
)
from tests.conftest import (
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)

# A schema-valid token for the sample messages: review_actions.TOKEN_LEN hex chars.
_SAMPLE_TOKEN = "0" * review_actions.TOKEN_LEN

SAMPLE_MESSAGES: dict[str, dict[str, Any]] = {
    "powerguesser/info": {"type": "powerguesser/info"},
    "powerguesser/review/list": {"type": "powerguesser/review/list"},
    "powerguesser/review/candidate": {
        "type": "powerguesser/review/candidate",
        "signature_id": "sig-1",
    },
    "powerguesser/review/confirm": {
        "type": "powerguesser/review/confirm",
        "signature_id": "sig-1",
        "expect": _SAMPLE_TOKEN,
        "name": "Kettle",
    },
    "powerguesser/review/rename": {
        "type": "powerguesser/review/rename",
        "signature_id": "sig-1",
        "expect": _SAMPLE_TOKEN,
        "name": "Kettle",
    },
    "powerguesser/review/dismiss": {
        "type": "powerguesser/review/dismiss",
        "signature_id": "sig-1",
        "expect": _SAMPLE_TOKEN,
    },
    "powerguesser/review/merge": {
        "type": "powerguesser/review/merge",
        "signature_id": "sig-1",
        "expect": _SAMPLE_TOKEN,
        "sources": [{"signature_id": "sig-2", "expect": _SAMPLE_TOKEN}],
    },
    "powerguesser/occurrence/dismiss": {
        "type": "powerguesser/occurrence/dismiss",
        "target_kind": "candidate",
        "target_id": "sig-1",
        "start_ms": 1_700_000_000_000,
    },
    "powerguesser/occurrence/restore": {
        "type": "powerguesser/occurrence/restore",
        "tombstone_id": "tombstone-1",
    },
    "powerguesser/traces": {
        "type": "powerguesser/traces",
        "target": {"kind": "candidate", "id": "sig-1"},
        "starts": [1_700_000_000_000],
    },
    "powerguesser/compare": {
        "type": "powerguesser/compare",
        "a": {"kind": "candidate", "id": "sig-1"},
        "b": {"kind": "candidate", "id": "sig-2"},
    },
    "powerguesser/devices/list": {"type": "powerguesser/devices/list"},
    "powerguesser/devices/detail": {
        "type": "powerguesser/devices/detail",
        "uuid": "dev-1",
    },
    "powerguesser/devices/report": {"type": "powerguesser/devices/report"},
    "powerguesser/devices/proposal/accept": {
        "type": "powerguesser/devices/proposal/accept",
        "uuid": "dev-1",
        "expect": "2026-11-19T00:00:00+00:00",
    },
    "powerguesser/devices/proposal/discard": {
        "type": "powerguesser/devices/proposal/discard",
        "uuid": "dev-1",
        "expect": "2026-11-19T00:00:00+00:00",
    },
    "powerguesser/devices/merge/start": {
        "type": "powerguesser/devices/merge/start",
        "uuid": "dev-1",
        "expect_v": 1,
        "sources": [{"signature_id": "sig-2", "expect": _SAMPLE_TOKEN}],
    },
    "powerguesser/devices/merge/undo": {
        "type": "powerguesser/devices/merge/undo",
        "uuid": "dev-1",
        "expect_v": 1,
    },
    # Phase 22 (Plan 22-03): the rollback command (SET-08, D-17).
    "powerguesser/devices/rollback": {
        "type": "powerguesser/devices/rollback",
        "uuid": "dev-1",
        "target_v": 1,
        "expect_v": 2,
    },
    # Phase 22 (Plan 22-03): the rename command (SET-09, D-18, D-27).
    "powerguesser/devices/rename": {
        "type": "powerguesser/devices/rename",
        "uuid": "dev-1",
        "name": "Kettle",
        "expect": _SAMPLE_TOKEN,
    },
    "powerguesser/capture/state": {"type": "powerguesser/capture/state"},
    "powerguesser/capture/start": {
        "type": "powerguesser/capture/start",
        "target_type": "new_device",
        "target": "Kettle",
    },
    "powerguesser/capture/stop": {"type": "powerguesser/capture/stop"},
    "powerguesser/capture/cancel": {"type": "powerguesser/capture/cancel"},
    "powerguesser/capture/trace": {
        "type": "powerguesser/capture/trace",
        "capture_id": "cap-1",
    },
    "powerguesser/capture/residual": {
        "type": "powerguesser/capture/residual",
        "range_s": 21600,
    },
    "powerguesser/capture/delete": {
        "type": "powerguesser/capture/delete",
        "capture_id": "cap-1",
    },
    "powerguesser/capture/reassign": {
        "type": "powerguesser/capture/reassign",
        "capture_id": "cap-1",
        "target_type": "new_device",
        "target": "Kettle",
    },
    "powerguesser/capture/preview": {
        "type": "powerguesser/capture/preview",
        "start": "2026-11-21T20:00:00+00:00",
        "end": "2026-11-21T20:10:00+00:00",
        "target_type": "new_device",
        "target": "Kettle",
    },
    "powerguesser/capture/create": {
        "type": "powerguesser/capture/create",
        "start": "2026-11-21T20:00:00+00:00",
        "end": "2026-11-21T20:10:00+00:00",
        "target_type": "new_device",
        "target": "Kettle",
        "expect_rise_ms": 1_700_000_000_000,
        "expect_fall_ms": 1_700_000_600_000,
    },
    "powerguesser/backfill/state": {
        "type": "powerguesser/backfill/state",
        "uuid": "dev-1",
    },
    "powerguesser/backfill/preview": {
        "type": "powerguesser/backfill/preview",
        "uuid": "dev-1",
    },
    "powerguesser/backfill/write": {
        "type": "powerguesser/backfill/write",
        "uuid": "dev-1",
        "expect": _SAMPLE_TOKEN,
        "acknowledge_estimate": False,
    },
    "powerguesser/backfill/remove": {
        "type": "powerguesser/backfill/remove",
        "uuid": "dev-1",
        "expect": "2026-11-19T00:00:00+00:00",
    },
    "powerguesser/backfill/cancel": {
        "type": "powerguesser/backfill/cancel",
        "uuid": "dev-1",
    },
    # Phase 16 (Plan 16-01): the share commands; 16-08 adds the consent writer and
    # 16-09 the category writer.
    "powerguesser/share/state": {"type": "powerguesser/share/state"},
    "powerguesser/share/build": {"type": "powerguesser/share/build"},
    "powerguesser/share/set_consent": {
        "type": "powerguesser/share/set_consent",
        "window": False,
    },
    "powerguesser/share/set_category": {
        "type": "powerguesser/share/set_category",
        "kind": "candidate",
        "target_id": "sig-1",
        "category": "kettle",
        "expect": _SAMPLE_TOKEN,
    },
    # Phase 17: the four upload commands (17-01 consent, 17-04 revoke, 17-08
    # schedule, 17-09 now). Plan 17-11's full-suite gate found them registered
    # without a sample here: a read-only connection must be refused on each.
    "powerguesser/share/upload_consent": {
        "type": "powerguesser/share/upload_consent",
        "occupants": True,
        "consent_text_version": 1,
        "schema_version": 1,
        "host": "collect.example.test",
    },
    "powerguesser/share/upload_now": {
        "type": "powerguesser/share/upload_now",
        "build_id": "0" * 64,
    },
    "powerguesser/share/upload_revoke": {"type": "powerguesser/share/upload_revoke"},
    "powerguesser/share/upload_schedule": {
        "type": "powerguesser/share/upload_schedule",
        "enabled": True,
    },
    # Phase 20 (Plan 20-01): the learning commands. Each schema accepts no field
    # besides type, so a start can never carry a consent value (D-12).
    "powerguesser/learning/start": {"type": "powerguesser/learning/start"},
    "powerguesser/learning/state": {"type": "powerguesser/learning/state"},
    "powerguesser/learning/history": {"type": "powerguesser/learning/history"},
    "powerguesser/learning/cancel": {"type": "powerguesser/learning/cancel"},
    # Phase 20 (Plan 20-07): the panel validation run. Its schema accepts only type.
    "powerguesser/validation/run": {"type": "powerguesser/validation/run"},
    # Phase 22 (Plan 22-04): the settings commands (SET-03, SET-07). The state
    # read takes no field besides type; the options save takes the three strict
    # booleans and the section expect token.
    "powerguesser/settings/learning/state": {
        "type": "powerguesser/settings/learning/state",
    },
    "powerguesser/settings/options/save": {
        "type": "powerguesser/settings/options/save",
        "share_entity_names": False,
        "truncation_guard": True,
        "validate_after_learning": False,
        "expect": _SAMPLE_TOKEN,
    },
    # Phase 22 (Plan 22-05): the Token and cost limits card (SET-03). The eight
    # numbers each accept null (a blank optional price or limit means unset).
    "powerguesser/settings/budget/save": {
        "type": "powerguesser/settings/budget/save",
        "max_tokens_per_call": 32_000,
        "run_input_tokens": 300_000,
        "run_output_tokens": 256_000,
        "month_input_tokens": 2_000_000,
        "month_output_tokens": 600_000,
        "price_input_per_1m": None,
        "price_output_per_1m": None,
        "month_cost_limit": None,
        "expect": _SAMPLE_TOKEN,
    },
    # Phase 22 (Plan 22-05): the Schedule card (SET-03). The three fields are
    # bounded strings; the save validates their values.
    "powerguesser/settings/schedule/save": {
        "type": "powerguesser/settings/schedule/save",
        "schedule": "off",
        "schedule_weekday": "sun",
        "schedule_time": "03:00:00",
        "expect": _SAMPLE_TOKEN,
    },
    # Phase 22 (Plan 22-06): the LLM endpoint card (SET-01). The state read takes
    # no field besides type; the save carries the typed key ONLY as ``token`` (the
    # field Home Assistant's websocket debug log redacts).
    "powerguesser/settings/llm/state": {
        "type": "powerguesser/settings/llm/state",
    },
    "powerguesser/settings/llm/save": {
        "type": "powerguesser/settings/llm/save",
        "base_url": "http://llm.test/v1",
        "model": "m1",
        "token": "sk-sample",
        "clear_key": False,
        "expect": _SAMPLE_TOKEN,
    },
    # Phase 22 (Plan 22-08): the consent block (SET-06). The grant echoes the
    # displayed origin and the device-names boolean; the preview is a read-only
    # question with both fields optional.
    "powerguesser/settings/consent/grant": {
        "type": "powerguesser/settings/consent/grant",
        "endpoint": "http://llm.test:80",
        "names": False,
    },
    "powerguesser/settings/llm/consent_preview": {
        "type": "powerguesser/settings/llm/consent_preview",
        "base_url": "http://llm.test/v1",
        "share_names": False,
    },
    # Phase 22 (Plan 22-09): the Phase power card (SET-04). The state read takes no
    # field besides type; the save carries the three ids (or null), the strict JSON
    # invert boolean and the phases expect token; the check's ids are optional.
    "powerguesser/settings/phases/state": {
        "type": "powerguesser/settings/phases/state",
    },
    "powerguesser/settings/phases/save": {
        "type": "powerguesser/settings/phases/save",
        "l1": "sensor.l1_power",
        "l2": None,
        "l3": None,
        "invert": False,
        "expect": _SAMPLE_TOKEN,
    },
    "powerguesser/settings/phases/check": {
        "type": "powerguesser/settings/phases/check",
        "l1": "sensor.l1_power",
        "l2": None,
        "l3": None,
    },
    # Phase 22 (Plan 22-10): the Plug sessions card (SET-05). The state read takes no
    # field besides type; the start carries the plug id, the target value and an
    # optional planned end (null or a bounded string); the end carries the session id.
    "powerguesser/sessions/state": {
        "type": "powerguesser/sessions/state",
    },
    "powerguesser/sessions/start": {
        "type": "powerguesser/sessions/start",
        "plug": "sensor.test_plug_power",
        "target": "candidate_sig-1",
        "end": None,
    },
    "powerguesser/sessions/end": {
        "type": "powerguesser/sessions/end",
        "session_id": "0" * 32,
    },
}

# The UI-SPEC Verification Matrix item 9 XSS fixture: it must round-trip as the
# exact plain string (D-06, SC3).
XSS_NAME = "<img src=x onerror=alert(1)> **bold**"


def _next_id() -> Iterator[int]:
    i = 0
    while True:
        i += 1
        yield i


def _rhythm(
    *,
    lo_min: int = 390,
    hi_min: int = 410,
    concentration: float = 0.8,
    dow_counts: list[int] | None = None,
    gap_median_s: float | None = 86_400.0,
) -> dict[str, Any]:
    """A hand-built rhythm dict in the engine's contract."""
    return {
        "runs_per_day": 2.0,
        "runs_per_week": 14.0,
        "active_days": 18,
        "tod": {
            "center_min": 400,
            "lo_min": lo_min,
            "hi_min": hi_min,
            "concentration": concentration,
        },
        "dow_counts": dow_counts if dow_counts is not None else [3, 3, 3, 3, 3, 3, 3],
        "gap_median_s": gap_median_s,
        "gap_p90_s": gap_median_s,
    }


def _ready_evidence(
    *,
    n_runs: int = 12,
    n_unmatched: int = 0,
    occurrences: int = 30,
    rhythm: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A current-version (ready) evidence dict with an explicit rhythm section."""
    counts = [[0] * 24 for _ in range(7)]
    if n_runs:
        counts[0][0] = n_runs
    return {
        "v": EVIDENCE_VERSION,
        "n_runs": n_runs,
        "n_captured": 0,
        "n_captured_unmatched": n_unmatched,
        "first_ms": 1_700_000_000_000,
        "last_ms": 1_700_000_000_000,
        "window": {"observed_days": 10, "n_days": 30},
        "occurrences": [
            {
                "start_ms": 1_700_000_000_000 - i * 3_600_000,
                "dur_s": 120.0,
                "step_w": 2000.0,
                "energy_wh": 60.0,
            }
            for i in range(occurrences)
        ],
        "rhythm": rhythm,
        "heat": {"tz": "UTC", "counts": counts},
        "profile": None,
        "hints": [],
    }


async def _setup_candidates(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    candidates: list[dict[str, Any]],
    *,
    validated: bool = True,
) -> Any:
    """Seed the candidates store, set up the entry via the flow and return it."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    seed_candidates(hass_storage, candidates, validated)
    return await async_setup_via_flow(hass)


async def _list_answer(ws: Any, msg_id: int = 1) -> dict[str, Any]:
    await ws.send_json({"id": msg_id, "type": "powerguesser/review/list"})
    return await ws.receive_json()


async def _candidate_answer(
    ws: Any, signature_id: str, msg_id: int = 2
) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": msg_id,
            "type": "powerguesser/review/candidate",
            "signature_id": signature_id,
        }
    )
    return await ws.receive_json()


# The websocket client requires strictly increasing message ids per connection.
# The mutation tests share one generator so an id is never reused on any client.
_IDS = _next_id()


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    """Send one websocket message and return its answer."""
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _list_rows(ws: Any) -> list[dict[str, Any]]:
    """Read the candidate rows via review/list."""
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/review/list"})
    return (await ws.receive_json())["result"]["candidates"]


async def _expect_of(ws: Any, signature_id: str) -> str:
    """Read the row's token via review/list (the token the panel sends back)."""
    rows = await _list_rows(ws)
    return next(row["expect"] for row in rows if row["signature_id"] == signature_id)


def _decisions(hass_storage: dict[str, Any]) -> dict[str, Any]:
    """The stored review decisions, or an empty mapping."""
    return (
        hass_storage.get(REVIEW_STORE_KEY, {})
        .get("data", {})
        .get("decisions", {})
    )


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


async def test_commands_refuse_non_admin(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_read_only_access_token: str,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Every powerguesser/* command refuses a read-only connection."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    await async_setup_via_flow(hass)

    registry = hass.data["websocket_api"]
    commands = sorted(c for c in registry if c.startswith("powerguesser/"))
    # A new command registered without a sample message fails this assertion.
    assert commands == sorted(SAMPLE_MESSAGES)

    ids = _next_id()
    client = await hass_ws_client(hass, hass_read_only_access_token)
    for command in commands:
        await client.send_json({"id": next(ids), **SAMPLE_MESSAGES[command]})
        resp = await client.receive_json()
        assert resp["success"] is False, resp
        assert resp["error"]["code"] == "unauthorized"


async def test_info_answers_admin(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An admin's powerguesser/info call succeeds with the API version."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    await async_setup_via_flow(hass)

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/info"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    assert answer["result"]["api_version"] == panel_api.API_VERSION


async def test_info_not_loaded_after_unload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no loaded entry, powerguesser/info answers not_loaded."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/info"})
    answer = await ws.receive_json()
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "not_loaded"


async def test_review_list_rows_are_codes_and_numbers(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Rows carry codes, numbers, booleans and plain names, never label prose (D-08)."""
    entry = await _setup_candidates(
        hass,
        hass_storage,
        energy_manager,
        std_prefs,
        [
            make_switched_candidate(
                "sig-validated", "Validated load", train_share=0.05, val_share=0.045
            ),
            make_switched_candidate(
                "sig-preview", "Preview load", train_share=0.02, val_share=None,
                validated=False,
            ),
        ],
    )
    ws = await hass_ws_client(hass)
    answer = await _list_answer(ws)
    assert answer["success"], answer
    result = answer["result"]
    assert result["total"] == 2
    assert result["truncated"] is False
    assert result["orphan_count"] == 0

    rows = {row["signature_id"]: row for row in result["candidates"]}
    validated = rows["sig-validated"]
    preview = rows["sig-preview"]
    assert validated["status"] == "validated" and preview["status"] == "preview"
    assert validated["share_train"] == 0.05 and validated["share_val"] == 0.045
    assert preview["share_train"] == 0.02 and preview["share_val"] is None
    assert validated["confirmable"] is True and preview["confirmable"] is True

    # The token the panel sends back is the candidate's current token.
    hub = entry.runtime_data
    cand = next(
        c
        for c in hub.learning.visible_candidates()
        if c["signature_id"] == "sig-validated"
    )
    assert validated["expect"] == review_actions.candidate_token(hub, cand)

    blob = json.dumps(result)
    assert " — " not in blob and "residual" not in blob


async def test_review_list_caps_and_order(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """More than MAX_LIST_ROWS candidates are cut to the cap with truncated true and the true total."""
    candidates = [
        make_switched_candidate(f"sig-{i:03d}", f"Load {i}", train_share=0.05)
        for i in range(102)
    ]
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, candidates)
    ws = await hass_ws_client(hass)

    first = (await _list_answer(ws, 1))["result"]
    second = (await _list_answer(ws, 2))["result"]
    assert first["total"] == 102 and first["truncated"] is True
    assert len(first["candidates"]) == panel_api.MAX_LIST_ROWS
    ids = [row["signature_id"] for row in first["candidates"]]
    # Equal train share -> signature_id ascending (the server order the panel never re-sorts).
    assert ids == sorted(ids)
    assert ids == [row["signature_id"] for row in second["candidates"]]


async def test_review_list_empty(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no candidates the list is empty, total 0, truncated false and orphan_count 0."""
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, [])
    ws = await hass_ws_client(hass)
    result = (await _list_answer(ws))["result"]
    assert result["candidates"] == []
    assert result["total"] == 0
    assert result["truncated"] is False
    assert result["orphan_count"] == 0


async def test_review_list_xss_name_and_placeholders(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A markup label round-trips byte-identical; placeholders and over-long labels are sent as null/capped."""
    entry = await _setup_candidates(
        hass,
        hass_storage,
        energy_manager,
        std_prefs,
        [
            make_switched_candidate("sig-xss", XSS_NAME, train_share=0.09),
            make_switched_candidate("sig-nolabel", "", train_share=0.08),
            make_switched_candidate("sig-placeholder", "Unnamed capture", train_share=0.07),
            make_switched_candidate("sig-long", "x" * 300, train_share=0.06),
        ],
    )
    ws = await hass_ws_client(hass)
    result = (await _list_answer(ws))["result"]
    rows = {row["signature_id"]: row for row in result["candidates"]}
    assert rows["sig-xss"]["name"] == XSS_NAME
    assert rows["sig-nolabel"]["name"] is None
    assert rows["sig-placeholder"]["name"] is None
    assert len(rows["sig-long"]["name"]) == panel_api.NAME_SEND_MAX

    # The live backend fallback for a label-less candidate must be a known
    # placeholder: a reworded ``display_name`` fails this test.
    hub = entry.runtime_data
    label_less = next(
        c
        for c in hub.learning.visible_candidates()
        if c["signature_id"] == "sig-nolabel"
    )
    assert hub.learning.display_name(label_less) in panel_api.PLACEHOLDER_NAMES


async def test_review_list_not_loaded(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no loaded entry, review/list answers not_loaded."""
    energy_manager.data = copy.deepcopy(std_prefs)
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)
    answer = await _list_answer(ws)
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "not_loaded"


async def test_review_candidate_ready_evidence_payload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Ready evidence: state ready, occurrences capped, n_total sized and row runs == data.n_runs."""
    cand = make_switched_candidate("sig-ready", "Ready load", train_share=0.05)
    cand["evidence"] = _ready_evidence(n_runs=12, n_unmatched=3, occurrences=30)
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, [cand])

    ws = await hass_ws_client(hass)
    answer = await _candidate_answer(ws, "sig-ready")
    assert answer["success"], answer
    result = answer["result"]
    evidence = result["evidence"]
    assert evidence["state"] == "ready"
    data = evidence["data"]
    assert len(data["occurrences"]) == panel_api.OCCURRENCES_SENT
    assert data["n_total"] == 12 + 3
    assert result["candidate"]["runs"] == data["n_runs"] == 12


async def test_review_candidate_pending_evidence(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Without evidence the candidate answers state pending and a null evidence data."""
    cand = make_switched_candidate("sig-novid", "No evidence", train_share=0.05)
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, [cand])

    ws = await hass_ws_client(hass)
    answer = await _candidate_answer(ws, "sig-novid")
    assert answer["success"], answer
    assert answer["result"]["evidence"]["state"] == "pending"
    assert answer["result"]["evidence"]["data"] is None


async def test_review_candidate_rhythm_selections(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The rhythm block is the backend's selection: exactly five keys, no raw counts or concentration."""
    stored = _rhythm(
        lo_min=390,
        hi_min=410,
        concentration=0.3,
        dow_counts=[0, 0, 0, 0, 5, 0, 0],
    )
    with_rhythm = make_switched_candidate("sig-rhythm", "Rhythm load", train_share=0.05)
    with_rhythm["evidence"] = _ready_evidence(rhythm=stored)
    no_rhythm = make_switched_candidate("sig-norhythm", "No rhythm", train_share=0.04)
    no_rhythm["evidence"] = _ready_evidence(rhythm=None)
    await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [with_rhythm, no_rhythm]
    )

    ws = await hass_ws_client(hass)
    first = (await _candidate_answer(ws, "sig-rhythm", 1))["result"]
    second = (await _candidate_answer(ws, "sig-norhythm", 2))["result"]

    chosen = first["evidence"]["data"]["rhythm"]
    assert chosen == review_actions.rhythm_view(stored)
    assert set(chosen) == {
        "runs_per_day",
        "runs_per_week",
        "tod",
        "weekdays",
        "gap_median_s",
    }
    assert chosen["tod"] == {"from_min": 390, "to_min": 410}
    assert chosen["weekdays"] == [4]
    assert first["evidence"]["data"]["rhythm_min_runs"] == MIN_RHYTHM_RUNS

    assert second["evidence"]["data"]["rhythm"] is None
    assert second["evidence"]["data"]["rhythm_min_runs"] == MIN_RHYTHM_RUNS

    blob = json.dumps(first) + json.dumps(second)
    assert "dow_counts" not in blob and "concentration" not in blob


async def test_review_candidate_unknown_is_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unknown signature_id answers a typed conflict, never a lookup error."""
    await _setup_candidates(
        hass,
        hass_storage,
        energy_manager,
        std_prefs,
        [make_switched_candidate("sig-known", "Known", train_share=0.05)],
    )
    ws = await hass_ws_client(hass)
    answer = await _candidate_answer(ws, "sig-unknown")
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"


# --- Confirm and rename mutations (Task 1) ----------------------------------


def _kettle() -> dict[str, Any]:
    """One validated switched candidate for the mutation tests."""
    return make_switched_candidate(
        "sig-kettle", "Kettle", train_share=0.05, val_share=0.045
    )


async def test_rename_stale_expect_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A wrong expect token is refused as conflict and writes no decision (D-10)."""
    await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": _SAMPLE_TOKEN,
            "name": "Wasserkocher",
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert "sig-kettle" not in _decisions(hass_storage)


async def test_confirm_unknown_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Confirming an unknown signature answers conflict, never a lookup error."""
    await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/confirm",
            "signature_id": "sig-unknown",
            "expect": _SAMPLE_TOKEN,
            "name": "Kettle",
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"


async def test_rename_back_to_back_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Two renames of one candidate with the same token: the second is refused.

    The two messages are sent before either answer is read; the review lock runs
    them one at a time, and the first rename changes the candidate's name and
    therefore its token, so the second answers conflict (PANEL-01 adjacency).
    """
    await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-kettle")
    first_id = next(_IDS)
    second_id = next(_IDS)
    await ws.send_json(
        {
            "id": first_id,
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": expect,
            "name": "First",
        }
    )
    await ws.send_json(
        {
            "id": second_id,
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": expect,
            "name": "Second",
        }
    )
    first = await ws.receive_json()
    second = await ws.receive_json()
    answers = {first["id"]: first, second["id"]: second}
    assert answers[first_id]["success"], answers[first_id]
    assert answers[second_id]["success"] is False, answers[second_id]
    assert answers[second_id]["error"]["code"] == "conflict"
    assert _decisions(hass_storage)["sig-kettle"]["name"] == "First"


async def test_rescore_between_list_and_rename_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A rescore that rewrites a listed candidate's validation share/run count conflicts (D-10)."""
    entry = await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-kettle")

    # A rescore rewrites the candidate's val share and run count in the stably
    # hashed subset of the token (ReviewStore decisions are untouched).
    hub = entry.runtime_data
    cand = next(
        c for c in hub.learning.candidates if c["signature_id"] == "sig-kettle"
    )
    cand["scores"]["val"] = {"share": 0.06, "n": 11}

    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": expect,
            "name": "Wasserkocher",
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert "sig-kettle" not in _decisions(hass_storage)


async def test_pending_to_ready_between_list_and_rename_succeeds(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Stored evidence flipping pending to ready leaves the same rename successful (D-10)."""
    entry = await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-kettle")

    # The stored evidence dict is deliberately outside the token (D-10).
    hub = entry.runtime_data
    cand = next(
        c for c in hub.learning.candidates if c["signature_id"] == "sig-kettle"
    )
    cand["evidence"] = _ready_evidence(n_runs=5)

    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": expect,
            "name": "Wasserkocher",
        },
    )
    assert answer["success"], answer
    assert _decisions(hass_storage)["sig-kettle"]["name"] == "Wasserkocher"


@pytest.mark.parametrize(
    "command, name, expected, mode",
    [
        ("rename", "   ", "name_invalid", "normal"),
        ("rename", "a" * 65, "name_invalid", "normal"),
        ("rename", "Kettle\u202e", "name_invalid", "normal"),
        ("rename", "x" * 300, "name_invalid", "normal"),
        ("confirm", "   ", "name_invalid", "normal"),
        ("confirm", "Kettle", "preview_needs_runs", "patch_preview"),
        ("rename", "Kettle", "invalid_request", "patch_valueerror"),
        ("rename", "Kettle", "not_loaded", "unload"),
    ],
    ids=[
        "rename_whitespace",
        "rename_65_code_points",
        "rename_control_character",
        "rename_300_code_point_paste",
        "confirm_whitespace",
        "confirm_preview_needs_runs",
        "rename_value_error",
        "not_loaded_after_unload",
    ],
)
async def test_action_errors_are_typed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    name: str,
    expected: str,
    mode: str,
) -> None:
    """Every refusal is a typed code; a bad name writes nothing (D-08, T-10-22)."""
    entry = await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-kettle")

    if mode == "patch_preview":

        async def _raise_preview(hub: Any, cand_id: Any, raw_name: str, **kw: Any) -> None:
            raise review_actions.PreviewNeedsRuns(1, 3)

        monkeypatch.setattr(
            review_actions, "async_confirm_candidate", _raise_preview
        )
    elif mode == "patch_valueerror":

        async def _raise_value(hub: Any, cand_id: Any, raw_name: str, **kw: Any) -> None:
            raise ValueError("latent merge error")

        monkeypatch.setattr(review_actions, "async_rename_candidate", _raise_value)
    elif mode == "unload":
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

    message: dict[str, Any] = {
        "type": f"powerguesser/review/{command}",
        "signature_id": "sig-kettle",
        "expect": expect,
        "name": name,
    }
    if command == "confirm":
        message["override"] = False

    answer = await _send(ws, message)
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == expected
    if expected != "not_loaded":
        # A refused action never writes a decision.
        assert "sig-kettle" not in _decisions(hass_storage)


async def test_rename_xss_name_round_trips(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A rename to the UI-SPEC XSS fixture stores and returns that exact plain string (SC3)."""
    await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [_kettle()]
    )
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-kettle")

    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/rename",
            "signature_id": "sig-kettle",
            "expect": expect,
            "name": XSS_NAME,
        },
    )
    assert answer["success"], answer

    rows = await _list_rows(ws)
    row = next(r for r in rows if r["signature_id"] == "sig-kettle")
    assert row["name"] == XSS_NAME


async def test_confirm_override_passes_gate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Confirm without override is gated; override true confirms the capture preview (D-03)."""
    cand = make_switched_candidate("sig-capture", "Capture load", train_share=0.05)
    cand["origin"] = "capture"
    cand["scores"]["n_examples"] = 1
    await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, [cand]
    )
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-capture")

    gated = await _send(
        ws,
        {
            "type": "powerguesser/review/confirm",
            "signature_id": "sig-capture",
            "expect": expect,
            "name": "Wasserkocher",
            "override": False,
        },
    )
    assert gated["success"] is False, gated
    assert gated["error"]["code"] == "preview_needs_runs"

    confirmed = await _send(
        ws,
        {
            "type": "powerguesser/review/confirm",
            "signature_id": "sig-capture",
            "expect": expect,
            "name": "Wasserkocher",
            "override": True,
        },
    )
    assert confirmed["success"], confirmed
    decisions = _decisions(hass_storage)
    assert decisions["sig-capture"]["status"] == "named"
    assert decisions["sig-capture"]["confirm_override"]["n_runs"] == 1


# --- Dismiss and merge mutations (Task 1) -----------------------------------


def _three() -> list[dict[str, Any]]:
    """The seeded oven/kettle/toaster store (oven and kettle validated)."""
    return [
        make_switched_candidate(
            "sig-oven", "Oven", rise_w=2000.0, train_share=0.085, val_share=0.079
        ),
        make_switched_candidate(
            "sig-kettle", "Kettle", rise_w=2200.0, train_share=0.052, val_share=0.048
        ),
        make_switched_candidate(
            "sig-toaster",
            "Toaster",
            rise_w=900.0,
            train_share=0.021,
            val_share=None,
            validated=False,
        ),
    ]


def _decision_snapshot(
    hass_storage: dict[str, Any], sig_ids: list[str]
) -> dict[str, Any]:
    """The stored decision record (or its absence) for each signature id."""
    decisions = _decisions(hass_storage)
    return {sig: copy.deepcopy(decisions.get(sig)) for sig in sig_ids}


def _tokens(rows: list[dict[str, Any]]) -> dict[str, str]:
    """The row token per signature id, as review/list sends them."""
    return {row["signature_id"]: row["expect"] for row in rows}


async def test_dismiss_unknown_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing an unknown signature answers conflict and writes nothing (D-10)."""
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, [_kettle()])
    ws = await hass_ws_client(hass)
    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/dismiss",
            "signature_id": "sig-unknown",
            "expect": _SAMPLE_TOKEN,
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert _decisions(hass_storage) == {}


async def test_dismiss_back_to_back_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Two dismisses of one candidate with the same token: the second is refused.

    Both messages are sent before either answer is read. The review lock runs them
    one at a time; the first dismiss makes the candidate invisible, so the second
    answers conflict (PANEL-01 adjacency).
    """
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, [_kettle()])
    ws = await hass_ws_client(hass)
    expect = await _expect_of(ws, "sig-kettle")
    first_id = next(_IDS)
    second_id = next(_IDS)
    await ws.send_json(
        {
            "id": first_id,
            "type": "powerguesser/review/dismiss",
            "signature_id": "sig-kettle",
            "expect": expect,
        }
    )
    await ws.send_json(
        {
            "id": second_id,
            "type": "powerguesser/review/dismiss",
            "signature_id": "sig-kettle",
            "expect": expect,
        }
    )
    first = await ws.receive_json()
    second = await ws.receive_json()
    answers = {first["id"]: first, second["id"]: second}
    assert answers[first_id]["success"], answers[first_id]
    assert answers[second_id]["success"] is False, answers[second_id]
    assert answers[second_id]["error"]["code"] == "conflict"
    assert _decisions(hass_storage)["sig-kettle"]["status"] == "dismissed"


async def test_merge_stale_source_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A merge with one stale source token answers conflict and writes nothing.

    The decision record (or its absence) of the target and of every source — the
    valid ones included — equals the one before the request, and review/list
    returns the same rows (D-10, review L208@bb5ab4c).
    """
    entry = await _setup_candidates(
        hass, hass_storage, energy_manager, std_prefs, _three()
    )
    ws = await hass_ws_client(hass)
    rows = await _list_rows(ws)
    tokens = _tokens(rows)
    before_rows = [row["signature_id"] for row in rows]
    sigs = ["sig-oven", "sig-kettle", "sig-toaster"]
    before = _decision_snapshot(hass_storage, sigs)

    # A rescore rewrites one source's validation share in the hashed token subset.
    hub = entry.runtime_data
    src = next(
        c for c in hub.learning.candidates if c["signature_id"] == "sig-kettle"
    )
    src["scores"]["val"] = {"share": 0.06, "n": 11}

    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/merge",
            "signature_id": "sig-oven",
            "expect": tokens["sig-oven"],
            "sources": [
                {"signature_id": "sig-kettle", "expect": tokens["sig-kettle"]},
                {"signature_id": "sig-toaster", "expect": tokens["sig-toaster"]},
            ],
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert _decision_snapshot(hass_storage, sigs) == before
    assert [row["signature_id"] for row in await _list_rows(ws)] == before_rows


async def test_merge_missing_source_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A merge with a source no longer visible answers conflict and writes nothing.

    The decision record of the target and of every source (the valid one
    included) is unchanged, and review/list returns the same rows (D-10,
    review L208@bb5ab4c).
    """
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, _three())
    ws = await hass_ws_client(hass)
    rows = await _list_rows(ws)
    tokens = _tokens(rows)
    before_rows = [row["signature_id"] for row in rows]
    sigs = ["sig-oven", "sig-kettle", "sig-missing"]
    before = _decision_snapshot(hass_storage, sigs)

    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/merge",
            "signature_id": "sig-oven",
            "expect": tokens["sig-oven"],
            "sources": [
                {"signature_id": "sig-kettle", "expect": tokens["sig-kettle"]},
                {"signature_id": "sig-missing", "expect": _SAMPLE_TOKEN},
            ],
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert _decision_snapshot(hass_storage, sigs) == before
    assert [row["signature_id"] for row in await _list_rows(ws)] == before_rows


@pytest.mark.parametrize(
    "mode, expected",
    [
        ("self_source", "invalid_request"),
        ("duplicate_source", "invalid_request"),
        ("empty_sources", "invalid_format"),
        ("plain_valueerror", "invalid_request"),
    ],
    ids=[
        "merge_self_source",
        "merge_duplicate_source",
        "merge_empty_sources",
        "merge_plain_value_error",
    ],
)
async def test_merge_errors_are_typed(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    expected: str,
) -> None:
    """A merge refuses as a whole on a self, duplicate or empty source list or a latent error (D-10, T-10-30)."""
    await _setup_candidates(hass, hass_storage, energy_manager, std_prefs, _three())
    ws = await hass_ws_client(hass)

    if mode == "plain_valueerror":

        async def _raise_value(
            hub: Any, target: Any, sources: Any, **kw: Any
        ) -> None:
            raise ValueError("latent merge error")

        monkeypatch.setattr(
            review_actions, "async_merge_candidate", _raise_value
        )

    target = "sig-oven"
    if mode == "self_source":
        sources: list[dict[str, str]] = [
            {"signature_id": target, "expect": _SAMPLE_TOKEN}
        ]
    elif mode == "duplicate_source":
        sources = [
            {"signature_id": "sig-kettle", "expect": _SAMPLE_TOKEN},
            {"signature_id": "sig-kettle", "expect": _SAMPLE_TOKEN},
        ]
    elif mode == "empty_sources":
        sources = []
    else:
        sources = [{"signature_id": "sig-kettle", "expect": _SAMPLE_TOKEN}]

    answer = await _send(
        ws,
        {
            "type": "powerguesser/review/merge",
            "signature_id": target,
            "expect": _SAMPLE_TOKEN,
            "sources": sources,
        },
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == expected
    # A refused merge never writes a decision, for the target or any source.
    assert _decisions(hass_storage) == {}
