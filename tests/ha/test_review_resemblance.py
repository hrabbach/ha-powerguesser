"""HA tests for the read-time resemblance hint on review/list and review/candidate.

MRG-08 (the hint) and MRG-09 (it never merges and never moves the token). The
tests drive the real admin websocket commands against seeded Stores. Confirmed
devices are created through the real confirm flow: a store-seeded confirmed
record is un-confirmed by ``async_reconcile`` when its subentry is missing, so a
directly seeded confirmed record is not a stable fixture.
"""

import copy
import logging
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from custom_components.powerguesser import devices as devices_mod
from custom_components.powerguesser import panel_api, review_actions
from custom_components.powerguesser.const import (
    DEVICE_STATE_STORE_KEY,
    DEVICES_STORE_KEY,
    LEARNING_STORE_KEY,
    REVIEW_STORE_KEY,
    VALIDATION_STORE_KEY,
)
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION

from tests.conftest import (
    async_confirm_candidate,
    async_set_power,
    async_setup_via_flow,
    hint_evidence,
    make_switched_candidate,
    seed_candidates,
    seed_device_record,
)

_LOGGER_NAME = panel_api._LOGGER.name
_TOKEN_KEYS = {
    "sig",
    "name",
    "fp",
    "preview",
    "n_ex",
    "aliases",
    "share_train",
    "n_train",
    "share_val",
    "n_val",
}
_STORE_KEYS = (
    DEVICES_STORE_KEY,
    DEVICE_STATE_STORE_KEY,
    VALIDATION_STORE_KEY,
    LEARNING_STORE_KEY,
    REVIEW_STORE_KEY,
)


def _setup_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)


def _rhythm(center_min: float = 400, concentration: float = 0.8) -> dict[str, Any]:
    """A stored rhythm dict in the engine's contract (D-10 inputs)."""
    return {
        "runs_per_week": 14.0,
        "tod": {
            "center_min": center_min,
            "lo_min": center_min,
            "hi_min": center_min,
            "concentration": concentration,
        },
        "gap_median_s": 86_400.0,
    }


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    candidates: list[dict[str, Any]],
    *,
    device_records: list[dict[str, Any]] | None = None,
    confirm: list[tuple[str, str]] | None = None,
) -> Any:
    """Seed stores, set up the entry and optionally confirm device candidates."""
    seed_candidates(hass_storage, candidates)
    for spec in device_records or []:
        fields = dict(spec)
        dev_uuid = fields.pop("uuid")
        seed_device_record(hass_storage, dev_uuid, **fields)
    energy_manager.data = copy.deepcopy(std_prefs)
    _setup_powers(hass)
    entry = await async_setup_via_flow(hass)
    for sig_id, name in confirm or []:
        await async_confirm_candidate(hass, entry, sig_id, name)
    await hass.async_block_till_done()
    return entry


async def _list_rows(ws: Any, msg_id: int = 1) -> list[dict[str, Any]]:
    await ws.send_json({"id": msg_id, "type": "powerguesser/review/list"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["candidates"]


async def _candidate_row(ws: Any, signature_id: str, msg_id: int = 2) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": msg_id,
            "type": "powerguesser/review/candidate",
            "signature_id": signature_id,
        }
    )
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["candidate"]


def _rows_by_sig(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {row["signature_id"]: row for row in rows}


def _confirmed_uuid(entry: Any, signature_id: str = "sig-dev") -> str:
    dev_uuid = entry.runtime_data.devices.device_for_signature(signature_id)
    assert dev_uuid is not None
    return str(dev_uuid)


async def test_list_row_carries_resembles(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A close switched candidate names one confirmed device, with no score key."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    dev_uuid = _confirmed_uuid(entry)

    ws = await hass_ws_client(hass)
    row = _rows_by_sig(await _list_rows(ws))["sig-a"]
    assert row["resembles"] is not None
    assert set(row["resembles"]) == {"uuid", "device", "this", "other"}
    assert row["resembles"]["uuid"] == dev_uuid
    assert row["resembles"]["device"] == "Kettle"
    assert row["resembles"]["this"] == {"step_w": 2000.0, "dur_s": 120.0}
    assert row["resembles"]["other"] == {"step_w": 2000.0, "dur_s": 120.0}


async def test_list_row_without_device_has_no_resembles(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no confirmed device the same candidate carries resembles None."""
    await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6))],
    )
    ws = await hass_ws_client(hass)
    assert _rows_by_sig(await _list_rows(ws))["sig-a"]["resembles"] is None


async def test_evidence_minimum_boundary(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The hint appears at HINT_MIN_RUNS and never below it (D-12)."""
    stale = hint_evidence(6)
    stale["v"] = EVIDENCE_VERSION + 1
    await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-5", "Five", evidence=hint_evidence(5)),
            make_switched_candidate("sig-4", "Four", evidence=hint_evidence(4)),
            make_switched_candidate("sig-3", "Three", evidence=hint_evidence(3)),
            make_switched_candidate("sig-none", "None"),
            make_switched_candidate("sig-old", "Old", evidence=stale),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    ws = await hass_ws_client(hass)
    rows = _rows_by_sig(await _list_rows(ws))
    # HINT_MIN_RUNS is 4 at 0.7.0b2 (D-11 tuning): the 4-run candidate hints, the
    # 3-run one does not.
    assert rows["sig-5"]["resembles"] is not None
    assert rows["sig-4"]["resembles"] is not None
    assert rows["sig-3"]["resembles"] is None
    assert rows["sig-none"]["resembles"] is None
    assert rows["sig-old"]["resembles"] is None


async def test_program_candidate_never_hints(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A program candidate, or a program device in the pool, never hints."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6)),
            make_switched_candidate(
                "sig-p", "Program load", kind="program", evidence=hint_evidence(6)
            ),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    ws = await hass_ws_client(hass)
    rows = _rows_by_sig(await _list_rows(ws))
    assert rows["sig-p"]["resembles"] is None
    assert rows["sig-a"]["resembles"] is not None

    # A confirmed program device with an identical state is never in the pool.
    rec = entry.runtime_data.devices.record(_confirmed_uuid(entry))
    assert rec is not None
    rec["kind"] = "program"
    rows = _rows_by_sig(await _list_rows(ws, msg_id=3))
    assert rows["sig-a"]["resembles"] is None
    rec["kind"] = "switched"
    rows = _rows_by_sig(await _list_rows(ws, msg_id=4))
    assert rows["sig-a"]["resembles"] is not None


async def test_retired_or_pending_target(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A retired, unconfirmed or merge-pending device never gives a hint."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    rec = entry.runtime_data.devices.record(_confirmed_uuid(entry))
    assert rec is not None
    ws = await hass_ws_client(hass)

    for index, mutate in enumerate(
        [
            lambda: None,
            lambda: rec.update({"status": "retired"}),
            lambda: rec.update(
                {"status": "confirmed", "pending_merge": {"sources": [{"signature_id": "x"}]}}
            ),
            lambda: rec.update({"pending_merge": {}}),
            lambda: rec.update({"status": "unconfirmed"}),
        ]
    ):
        mutate()
        rows = _rows_by_sig(await _list_rows(ws, msg_id=10 + index))
        if index in (0, 3):
            assert rows["sig-a"]["resembles"] is not None, index
        else:
            assert rows["sig-a"]["resembles"] is None, index
    rec.update({"status": "confirmed", "pending_merge": {}})


async def test_linked_candidate_never_hints(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A candidate already tied to a device (id or alias) never hints."""
    await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "A", evidence=hint_evidence(6)),
            make_switched_candidate("sig-b", "B", evidence=hint_evidence(6)),
            make_switched_candidate("sig-c", "C", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        device_records=[
            {"uuid": "u-sig", "name": "", "signature_id": "sig-a", "status": "unconfirmed"},
            {"uuid": "u-alias", "name": "", "signature_id": "x", "aliases": ["sig-c"], "status": "unconfirmed"},
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    ws = await hass_ws_client(hass)
    rows = _rows_by_sig(await _list_rows(ws))
    assert rows["sig-a"]["resembles"] is None
    assert rows["sig-c"]["resembles"] is None
    assert rows["sig-b"]["resembles"] is not None


async def test_no_devices_every_row_null(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """With no confirmed devices every row carries resembles None."""
    await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "A", evidence=hint_evidence(6)),
            make_switched_candidate("sig-b", "B", evidence=hint_evidence(6)),
        ],
    )
    ws = await hass_ws_client(hass)
    rows = await _list_rows(ws)
    assert rows and all(row["resembles"] is None for row in rows)


async def test_payload_shape_and_overlaps_uuid(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The payload is fixed; overlaps.uuid mirrors the record owner_name selects."""
    cand_a = make_switched_candidate("sig-a", "A", evidence=hint_evidence(6))
    cand_a["identity"] = {"status": "new", "overlaps": "ov-sig"}
    cand_b = make_switched_candidate("sig-b", "B", evidence=hint_evidence(6))
    cand_b["identity"] = {"status": "new", "overlaps": "no-such-sig"}
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [cand_a, cand_b, make_switched_candidate("sig-dev", "Kettle")],
        device_records=[
            {"uuid": "u-1", "name": "", "signature_id": "", "aliases": ["ov-sig"]},
            {"uuid": "u-2", "name": "Named", "signature_id": "", "aliases": ["ov-sig"]},
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    ws = await hass_ws_client(hass)
    rows = _rows_by_sig(await _list_rows(ws))

    assert set(rows["sig-a"]["resembles"]) == {"uuid", "device", "this", "other"}
    assert rows["sig-a"]["overlaps"] == {"device": "Named", "uuid": "u-2"}
    assert rows["sig-b"]["overlaps"] == {"device": None, "uuid": None}

    # A placeholder device name reads as a null device (D-07 fallback).
    rec = entry.runtime_data.devices.record(_confirmed_uuid(entry))
    assert rec is not None
    rec["name"] = "Unknown"
    rows = _rows_by_sig(await _list_rows(ws, msg_id=3))
    assert rows["sig-a"]["resembles"]["device"] is None
    rec["name"] = "Kettle"


async def test_single_pool_built_once(
    monkeypatch: pytest.MonkeyPatch,
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The pool is built once per request; both commands give the same hint."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "A", evidence=hint_evidence(6)),
            make_switched_candidate("sig-b", "B", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    calls = {"n": 0}
    real = panel_api._build_hint_pool

    def counting(hub: Any) -> Any:
        calls["n"] += 1
        return real(hub)

    monkeypatch.setattr(panel_api, "_build_hint_pool", counting)
    ws = await hass_ws_client(hass)
    rows = _rows_by_sig(await _list_rows(ws))
    assert calls["n"] == 1
    assert rows["sig-a"]["resembles"] is not None

    candidate = await _candidate_row(ws, "sig-a")
    assert calls["n"] == 2
    assert candidate["resembles"] == rows["sig-a"]["resembles"]


async def test_cap_beyond_max_list_rows(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """More than MAX_LIST_ROWS candidates are cut before any hint is evaluated."""
    candidates = [
        make_switched_candidate(f"sig-{i:03d}", f"Load {i}", evidence=hint_evidence(6))
        for i in range(102)
    ]
    candidates.append(make_switched_candidate("sig-dev", "Kettle"))
    await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        candidates,
        confirm=[("sig-dev", "Kettle")],
    )
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "powerguesser/review/list"})
    result = (await ws.receive_json())["result"]
    assert len(result["candidates"]) == panel_api.MAX_LIST_ROWS
    assert result["truncated"] is True


async def test_rhythm_gate_vetoes(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A 12 h time-of-day gap vetoes; a missing device rhythm abstains (D-10)."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate(
                "sig-a", "Shower", evidence=hint_evidence(6, rhythm=_rhythm(0.0, 0.8))
            ),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    dev_uuid = _confirmed_uuid(entry)
    learning = entry.runtime_data.learning
    learning._device_evidence[dev_uuid] = hint_evidence(6, rhythm=_rhythm(720.0, 0.8))

    ws = await hass_ws_client(hass)
    assert _rows_by_sig(await _list_rows(ws))["sig-a"]["resembles"] is None

    del learning._device_evidence[dev_uuid]
    assert _rows_by_sig(await _list_rows(ws, msg_id=3))["sig-a"]["resembles"] is not None


async def test_token_unaffected_by_hint(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The hint never enters the token; expect is stable across device states."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    hub = entry.runtime_data
    cand = next(
        c for c in hub.learning.visible_candidates() if c["signature_id"] == "sig-a"
    )
    assert set(review_actions._token_payload(hub, cand)) == _TOKEN_KEYS

    ws = await hass_ws_client(hass)
    row = _rows_by_sig(await _list_rows(ws))["sig-a"]
    assert row["expect"] == review_actions.candidate_token(hub, cand)

    dev_uuid = _confirmed_uuid(entry)
    rec = hub.devices.record(dev_uuid)
    rec["status"] = "retired"
    retired = _rows_by_sig(await _list_rows(ws, msg_id=3))["sig-a"]
    assert retired["expect"] == row["expect"]

    hub.devices._devices.pop(dev_uuid)
    absent = _rows_by_sig(await _list_rows(ws, msg_id=4))["sig-a"]
    assert absent["expect"] == row["expect"]
    assert absent["resembles"] is None


async def test_never_calls_merge(
    monkeypatch: pytest.MonkeyPatch,
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Review reads call no merge, no DeviceRuntime mutator and no Store save."""
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("a hint read must not write")

    for name in ("async_merge_candidate", "async_merge_device", "async_undo_merge"):
        monkeypatch.setattr(review_actions, name, boom)
    for name in (
        "async_restart_merge",
        "async_set_pending_merge",
        "async_finish_merge",
        "async_mark_merge_rolled_back",
        "async_undo_merge_version",
        "async_activate_version",
        "async_accept_proposal",
        "async_discard_proposal",
        "async_retire",
        "async_mark_refit_pending",
        "async_set_category_override",
        "async_add_aliases",
        "async_set_proposal",
        "async_record_rejected_proposal",
        "async_check_retired_issues",
    ):
        monkeypatch.setattr(devices_mod.DeviceRuntime, name, boom)
    monkeypatch.setattr(Store, "async_save", boom)

    # The patches must be lifted before the fixture teardown unloads the entry
    # (unloading flushes and saves the Stores legitimately).
    try:
        before = {key: copy.deepcopy(hass_storage.get(key)) for key in _STORE_KEYS}
        ws = await hass_ws_client(hass)
        rows = _rows_by_sig(await _list_rows(ws))
        assert rows["sig-a"]["resembles"] is not None
        await _candidate_row(ws, "sig-a")
        after = {key: copy.deepcopy(hass_storage.get(key)) for key in _STORE_KEYS}
        assert before == after
    finally:
        monkeypatch.undo()


async def test_timing_line_is_one_debug_record(
    caplog: pytest.LogCaptureFixture,
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """One review/list writes exactly one timing DEBUG line, with no names (D-13)."""
    await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        [
            make_switched_candidate("sig-a", "Shower", evidence=hint_evidence(6)),
            make_switched_candidate("sig-dev", "Kettle"),
        ],
        confirm=[("sig-dev", "Kettle")],
    )
    caplog.set_level(logging.DEBUG, logger=_LOGGER_NAME)
    ws = await hass_ws_client(hass)
    await _list_rows(ws)

    timing = [
        record
        for record in caplog.records
        if record.name == _LOGGER_NAME
        and record.getMessage().startswith("review/list:")
    ]
    assert len(timing) == 1
    message = timing[0].getMessage()
    assert "rows" in message and "hint devices" in message and "ms" in message
    assert "Kettle" not in message and "Shower" not in message and "sig" not in message
