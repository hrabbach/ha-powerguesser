"""HA tests for occurrence dismissal's read side and Store (DISM-01..04; D-04, D-07).

Plan 13-04 Task 1 (the tracer): dismissing one run over the websocket removes it
at once from that target's evidence, runs list, run count and traces, including a
captured-only run and, for the same physical run, from another target (D-04). The
read-time match is exact, so a neighbouring run is never hidden and a tombstone a
stamped recompute already applied removes nothing a second time (T-13-35). Task 2
extends this file with restore, provenance, below-minimum, plug labelling and
proposal clearing.
"""

from __future__ import annotations

import copy
import itertools
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import BUFFER_DIR, BUFFER_FILE
from custom_components.powerguesser.dismissals import DismissalStore
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from custom_components.powerguesser.engine.validation.constants import MIN_EVENTS_PASS
from custom_components.powerguesser.panel_api import loaded_hub
from custom_components.powerguesser.panel_views import report_view
from tests.conftest import (
    async_confirm_candidate,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)

_IDS = itertools.count(1)


def _now_ms() -> int:
    """The current wall-clock in epoch milliseconds (tombstones are age-pruned)."""
    return int(dt_util.utcnow().timestamp() * 1000)


def _ready_evidence(starts: list[int], *, dur_s: float = 600.0) -> dict[str, Any]:
    """A current-version (ready) evidence dict with the given occurrence starts.

    Carries ``source="refresh"`` exactly like the worker's stored evidence
    (``review_actions._STORED_EVIDENCE_SOURCES``): a read-time preview
    (``source="capture"``) never reaches the ``recomputing`` flag (WR-02), so a
    test that asserts the flag must use stored-shaped evidence.
    """
    ordered = sorted(starts, reverse=True)
    return {
        "v": EVIDENCE_VERSION,
        "source": "refresh",
        "n_runs": len(ordered),
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": min(ordered) if ordered else 0,
        "last_ms": max(ordered) if ordered else 0,
        "window": {"observed_days": 3, "n_days": 3},
        "occurrences": [
            {
                "start_ms": start,
                "dur_s": dur_s,
                "step_w": 2000.0,
                "energy_wh": 60.0,
            }
            for start in ordered
        ],
        "rhythm": None,
        "profile": None,
        "hints": [],
    }


def _capture_record(
    capture_id: str,
    kind: str,
    ident: str,
    rise_ms: int,
    *,
    dur_s: float = 600.0,
    grid_s: int = 30,
) -> dict[str, Any]:
    """A done capture record resolving to a target, with a snapped pair."""
    return {
        "capture_id": capture_id,
        "mode": "window",
        "state": "done",
        "target_kind": kind,
        "target_id": ident,
        "new_device_name": None,
        "label": "l",
        "press_start_ts": None,
        "press_stop_ts": None,
        "window_start_ms": rise_ms,
        "window_end_ms": rise_ms + 600_000,
        "created_at": "2026-11-21T20:00:00+00:00",
        "resolved_at": "2026-11-21T20:00:00+00:00",
        "reassigned_at": None,
        "reason_code": None,
        "gap_flagged": False,
        "result": {
            "verdict": "clean",
            "rise_ms": rise_ms,
            "fall_ms": rise_ms + int(dur_s * 1000),
            "step_w": 2000.0,
            "dur_s": dur_s,
            "energy_wh": 60.0,
            "grid_s": grid_s,
        },
        "features": None,
        "trace": None,
        "holdout_excluded": False,
        "holdout_window_ms": [rise_ms, rise_ms + 600_000],
        "replay": None,
    }


async def _setup(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> Any:
    """Seed candidates, set up the entry and return it."""
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    seed_candidates(hass_storage, candidates, True)
    entry = await async_setup_via_flow(hass)
    await hass.async_block_till_done()
    return entry


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _dismiss(
    ws: Any, kind: str, ident: str, start_ms: int, *, confirm: bool = False
) -> dict[str, Any]:
    return await _send(
        ws,
        {
            "type": "powerguesser/occurrence/dismiss",
            "target_kind": kind,
            "target_id": ident,
            "start_ms": start_ms,
            "confirm_plug_run": confirm,
        },
    )


async def _candidate_evidence(ws: Any, signature_id: str) -> dict[str, Any]:
    answer = await _send(
        ws,
        {"type": "powerguesser/review/candidate", "signature_id": signature_id},
    )
    assert answer["success"], answer
    return answer["result"]["evidence"]


async def _row_runs(ws: Any, signature_id: str) -> int | None:
    answer = await _send(ws, {"type": "powerguesser/review/list"})
    rows = answer["result"]["candidates"]
    return next(row["runs"] for row in rows if row["signature_id"] == signature_id)


async def _device_evidence(ws: Any, uuid: str) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
    assert answer["success"], answer
    return answer["result"]["evidence"]


def _starts(evidence: dict[str, Any]) -> list[int]:
    return [occ["start_ms"] for occ in evidence["data"]["occurrences"]]


# ---------------------------------------------------------------------------
# Pure unit tests: the read-side filters
# ---------------------------------------------------------------------------


class _FakeDismissals:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self._records = records

    def records(self) -> list[dict[str, Any]]:
        return list(self._records)


class _FakeHub:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self.dismissals = _FakeDismissals(records)


def test_filter_dismissed_exact_mode_drops_only_the_identical_start() -> None:
    evidence = _ready_evidence([1_000_000, 1_030_000])
    records = [
        {"id": "t", "start_ms": 1_000_000, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": []}
    ]
    out, matched = review_actions.filter_dismissed(evidence, records, step_ms=0)
    assert [occ["start_ms"] for occ in out["occurrences"]] == [1_030_000]
    assert out["n_runs"] == 1
    assert matched == records
    # The stored evidence is untouched (the neighbour is never hidden).
    assert [occ["start_ms"] for occ in evidence["occurrences"]] == [1_030_000, 1_000_000]
    assert evidence["n_runs"] == 2


def test_filter_dismissed_without_records_returns_the_same_object() -> None:
    evidence = _ready_evidence([1_000_000])
    out, matched = review_actions.filter_dismissed(evidence, [], step_ms=0)
    assert out is evidence
    assert matched == []


def test_drop_dismissed_captures_by_id_and_by_time() -> None:
    runs = [
        {"capture_id": "c1", "rise_ms": 1_000_000, "dur_s": 600.0, "grid_s": 30},
        {"capture_id": "c2", "rise_ms": 2_000_000, "dur_s": 600.0, "grid_s": 30},
        {"capture_id": "c3", "rise_ms": 5_000_000, "dur_s": 600.0, "grid_s": 30},
    ]
    records = [
        {"id": "t", "start_ms": 2_000_000, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["c1"]}
    ]
    kept = review_actions.drop_dismissed_captures(runs, records)
    assert [run["capture_id"] for run in kept] == ["c3"]


def test_filtered_run_count_subtracts_exact_matches() -> None:
    evidence = _ready_evidence([1_000_000, 1_030_000, 2_000_000])
    records = [
        {"id": "t", "start_ms": 1_030_000, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": []}
    ]
    assert review_actions.filtered_run_count(_FakeHub(records), evidence) == 2
    assert review_actions.filtered_run_count(_FakeHub([]), evidence) == 3


# ---------------------------------------------------------------------------
# DismissalStore unit tests
# ---------------------------------------------------------------------------


async def test_dismissal_store_add_remove_revision(hass: HomeAssistant) -> None:
    store = DismissalStore(hass)
    await store.async_load()
    assert store.revision() == ""
    assert store.tombstones() == []

    now = _now_ms()
    first = await store.async_add(
        {"start_ms": now, "dur_s": 600.0, "step_ms": 30_000, "owner": {"kind": "candidate", "id": "s"}}
    )
    second = await store.async_add(
        {"start_ms": now - 3_600_000, "dur_s": 600.0, "step_ms": 30_000}
    )
    revision = store.revision()
    assert revision != ""
    # Sorted by (start_ms, id): the older run first.
    assert [row["start_ms"] for row in store.tombstones()] == [now - 3_600_000, now]
    assert store.tombstones()[0] == {
        "id": second,
        "start_ms": now - 3_600_000,
        "dur_s": 600.0,
        "step_ms": 30_000,
    }

    assert await store.async_remove(first) is True
    assert await store.async_remove(first) is False
    await store.async_remove(second)
    assert store.revision() == ""
    # Restoring and dismissing the same physical run again is a new id and a new
    # revision (the worker re-attributes it).
    third = await store.async_add({"start_ms": now - 3_600_000, "dur_s": 600.0, "step_ms": 30_000})
    assert third != second
    assert store.revision() != revision


def test_valid_records_guards_a_non_list_capture_ids() -> None:
    """A corrupt string ``capture_ids`` is not exploded into single-character ids.

    Review round 2, #6: the field's type is guarded before normalising, as every
    other field in ``_valid_records`` already guards its own.
    """
    records = DismissalStore._valid_records(
        {
            "dismissals": [
                {"id": "t", "start_ms": 1_000_000, "capture_ids": "cap1"},
                {"id": "u", "start_ms": 2_000_000, "capture_ids": ["c1", None, "c2"]},
                {"id": "v", "start_ms": 3_000_000},
            ]
        }
    )
    by_id = {rec["id"]: rec for rec in records}
    assert by_id["t"]["capture_ids"] == []  # a str is dropped, not exploded
    assert by_id["u"]["capture_ids"] == ["c1", "c2"]  # None filtered out
    assert by_id["v"]["capture_ids"] == []  # a missing field -> empty list


# ---------------------------------------------------------------------------
# Websocket: dismiss one run
# ---------------------------------------------------------------------------


async def test_dismiss_candidate_run_over_websocket(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A dismissed run is gone at once from evidence, runs list, count and traces."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    starts = [base, base - 3_600_000, base - 7_200_000]
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence(starts)
    stored_before = copy.deepcopy(live["evidence"])

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", base - 3_600_000)
    assert answer["success"], answer
    # Three runs, one dismissed, two below MIN_EVENTS_PASS: the D-15 warning fires.
    assert answer["result"]["below_min"] == {"n": 2, "min": 8}
    assert isinstance(answer["result"]["id"], str) and answer["result"]["id"]

    evidence = await _candidate_evidence(ws, "sig-a")
    assert evidence["state"] == "ready"
    assert set(_starts(evidence)) == {base, base - 7_200_000}
    assert evidence["data"]["n_runs"] == 2
    assert await _row_runs(ws, "sig-a") == 2

    traces = await _send(
        ws,
        {
            "type": "powerguesser/traces",
            "target": {"kind": "candidate", "id": "sig-a"},
            "starts": [base - 3_600_000],
        },
    )
    assert traces["success"], traces
    assert traces["result"]["state"] == "ready"
    assert traces["result"]["traces"] == []

    # The stored evidence is untouched (the filter is read-time).
    assert live["evidence"] == stored_before
    assert hub.dismissals.tombstones() == [
        {"id": answer["result"]["id"], "start_ms": base - 3_600_000, "dur_s": 600.0, "step_ms": 30_000}
    ]


async def test_dismiss_neighbour_is_not_hidden(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing a run leaves a run one step later listed (exact read match)."""
    cand = make_switched_candidate("sig-n", "N")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    neighbour = base - 30_000
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-n")
    live["evidence"] = _ready_evidence([base, neighbour, base - 3_600_000])

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", "sig-n", base))["success"]
    evidence = await _candidate_evidence(ws, "sig-n")
    assert set(_starts(evidence)) == {neighbour, base - 3_600_000}
    assert evidence["data"]["n_runs"] == 2


async def test_dismiss_stamped_entry_no_double_subtraction(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A tombstone a stamped recompute already applied removes nothing on read."""
    cand = make_switched_candidate("sig-s", "S")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    # The stored entry as the recompute leaves it: the run is absent and n_runs one
    # lower; the tombstone that removed it exists.
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-s")
    live["evidence"] = _ready_evidence([base, base - 7_200_000])
    await hub.dismissals.async_add(
        {
            "start_ms": base - 3_600_000,
            "dur_s": 600.0,
            "step_ms": 30_000,
            "owner": {"kind": "candidate", "id": "sig-s"},
        }
    )

    ws = await hass_ws_client(hass)
    evidence = await _candidate_evidence(ws, "sig-s")
    assert set(_starts(evidence)) == {base, base - 7_200_000}
    assert evidence["data"]["n_runs"] == 2


async def test_dismiss_captured_only_run_is_not_reappended(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A dismissed captured-only run disappears and overlay_captured never re-appends it."""
    cand = make_switched_candidate("sig-c", "C")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-c")
    live["evidence"] = _ready_evidence([])
    hub.captures._records.append(_capture_record("cap-1", "candidate", "sig-c", base))

    ws = await hass_ws_client(hass)
    before = await _candidate_evidence(ws, "sig-c")
    assert base in _starts(before)

    assert (await _dismiss(ws, "candidate", "sig-c", base))["success"]
    after = await _candidate_evidence(ws, "sig-c")
    assert base not in _starts(after)
    # The capture record itself is never written or removed (DISM-04).
    assert any(rec["capture_id"] == "cap-1" for rec in hub.captures.records)


async def test_dismiss_unknown_start_is_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A start that is not a current occurrence answers conflict and stores nothing."""
    cand = make_switched_candidate("sig-x", "X")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-x")
    live["evidence"] = _ready_evidence([base])

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-x", base - 12_345_678)
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"
    assert hub.dismissals.records() == []


async def test_dismiss_is_global_across_targets_same_start(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing a run for one target hides the same physical run on another (D-04)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    shared = base - 3_600_000
    other = base - 7_200_000
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([base, shared])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([shared, other])

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", "sig-a", shared))["success"]

    dev = await _device_evidence(ws, uuid_b)
    assert shared not in _starts(dev)
    assert other in _starts(dev)


async def test_dismiss_does_not_exclude_a_different_start(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A target holding the run at a different start keeps it (no wrong exclusion, D-07)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    shared = base - 3_600_000
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([shared])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    # B holds the run two grid steps away (another window/grid): the exact read
    # match must leave it alone.
    hub.learning._device_evidence[uuid_b] = _ready_evidence([shared + 60_000])

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", "sig-a", shared))["success"]
    dev = await _device_evidence(ws, uuid_b)
    assert _starts(dev) == [shared + 60_000]


async def test_dismissal_store_survives_reload(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A dismissal is persisted and reloads with the same tombstone."""
    cand = make_switched_candidate("sig-r", "R")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-r")
    live["evidence"] = _ready_evidence([base])

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-r", base)
    assert answer["success"], answer
    revision = hub.dismissals.revision()
    assert revision != ""

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    hub_after = loaded_hub(hass)
    assert hub_after is not None
    assert hub_after.dismissals.revision() == revision
    assert hub_after.dismissals.records()[0]["start_ms"] == base


# ===========================================================================
# Task 2: restore, provenance, below-minimum, plug labelling, proposal clearing
# ===========================================================================


def _session_spans(
    kind: str, ident: str, start_ms: int, end_ms: int | None, *, session_id: str = "sess-1"
) -> dict[str, Any]:
    """A plug-session record covering an explicit span, for a target."""
    return {
        "session_id": session_id,
        "plug_entity_id": "sensor.plug_power",
        "target_kind": kind,
        "target_id": ident,
        "start_ts": dt_util.utc_from_timestamp(start_ms / 1000).isoformat(),
        "end_ts": (
            dt_util.utc_from_timestamp(end_ms / 1000).isoformat()
            if end_ms is not None
            else None
        ),
        "planned_end_ts": None,
        "end_reason": None,
    }


async def _restore(ws: Any, tombstone_id: str) -> dict[str, Any]:
    return await _send(
        ws, {"type": "powerguesser/occurrence/restore", "tombstone_id": tombstone_id}
    )


async def _device_detail_full(ws: Any, uuid: str) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
    assert answer["success"], answer
    return answer["result"]


async def test_restore_returns_run_and_unknown_is_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Restore returns the run; an unknown or already-restored id answers conflict."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base, base - 3_600_000])

    ws = await hass_ws_client(hass)
    dismissed = await _dismiss(ws, "candidate", "sig-a", base)
    assert dismissed["success"], dismissed
    tombstone_id = dismissed["result"]["id"]
    assert base not in _starts(await _candidate_evidence(ws, "sig-a"))

    restored = await _restore(ws, tombstone_id)
    assert restored["success"], restored
    assert base in _starts(await _candidate_evidence(ws, "sig-a"))

    again = await _restore(ws, tombstone_id)
    assert again["success"] is False
    assert again["error"]["code"] == "conflict"

    unknown = await _restore(ws, "no-such-id")
    assert unknown["success"] is False
    assert unknown["error"]["code"] == "conflict"


async def test_dismiss_and_restore_write_no_other_store(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A dismiss plus restore never writes the buffer, the captures or the sessions (DISM-04)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base])
    hub.captures._records.append(_capture_record("cap-a", "candidate", "sig-a", base))
    # A session that does not overlap the run: the run is not plug-labelled, and
    # the session record exists only to prove the dismiss+restore never writes it.
    hub.learning.review._sessions.append(
        _session_spans("candidate", "sig-a", base + 10_000_000, base + 10_700_000)
    )

    buffer_path = Path(hass.config.path(BUFFER_DIR, BUFFER_FILE))
    buffer_before = buffer_path.read_bytes() if buffer_path.exists() else None
    captures_before = copy.deepcopy(hub.captures._records)
    sessions_before = copy.deepcopy(hub.learning.review.sessions)

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", base)
    assert answer["success"], answer
    assert (await _restore(ws, answer["result"]["id"]))["success"]

    buffer_after = buffer_path.read_bytes() if buffer_before is not None else None
    assert buffer_after == buffer_before
    assert hub.captures._records == captures_before
    assert hub.learning.review.sessions == sessions_before
    assert hub.dismissals.records() == []


async def test_dismissed_list_owner_states(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A tombstone reads here on its owner and other with the name on a second target."""
    a = make_switched_candidate("sig-a", "Kettle A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    shared = base - 3_600_000
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([shared])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([shared])

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", "sig-a", shared))["success"]

    ev_a = await _candidate_evidence(ws, "sig-a")
    assert ev_a["data"]["dismissed"][0]["owner"]["state"] == "here"
    dev_b = await _device_evidence(ws, uuid_b)
    assert dev_b["data"]["dismissed"][0]["owner"]["state"] == "other"
    assert dev_b["data"]["dismissed"][0]["owner"]["name"] == "Kettle A"


async def test_tombstone_covers_capture_attributes_to_the_other_target(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A tombstone that covers a target's captured run is listed for that target (WR-01, DISM-06).

    The run is a capture of device B, dismissed for a *different* owner (candidate
    A), and B's stored evidence never listed it as an occurrence, so only the
    captured-run attribution (route (c)) can list it. The filtered
    ``captured_runs`` (which ``_active_records`` emptied, D-04) misses it; the
    unfiltered ``captured_runs_all`` finds it, so the branch is reachable.
    """
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    # B's stored evidence holds a different run; the captured run is not an occurrence.
    hub.learning._device_evidence[uuid_b] = _ready_evidence([run - 7_200_000])
    # A captured run of B at ``run`` that the tombstone below covers.
    hub.captures._records.append(_capture_record("cap-b", "device", uuid_b, run))
    await hub.dismissals.async_add(
        {
            "start_ms": run,
            "dur_s": 600.0,
            "step_ms": 30_000,
            "capture_ids": ["cap-b"],
            "owner": {"kind": "candidate", "id": "sig-a"},
        }
    )

    # The filtered reader already dropped the run (D-04) ...
    assert hub.captures.captured_runs("device", uuid_b) == []
    # ... but the unfiltered one still sees it, so the attribution is reachable.
    assert [
        r["capture_id"] for r in hub.captures.captured_runs_all("device", uuid_b)
    ] == ["cap-b"]

    rows = review_actions.dismissed_for(hub, dev_uuid=uuid_b)
    assert len(rows) == 1
    assert rows[0]["owner"]["state"] == "other"
    assert rows[0]["owner"]["name"] == "A"

    evidence, state = review_actions.evidence_view(hub, dev_uuid=uuid_b)
    assert state == "ready"
    assert [row["id"] for row in evidence["dismissed"]] == [rows[0]["id"]]


async def test_dismiss_uses_the_dismissed_runs_own_capture_grid(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The stored tombstone step is the dismissed run's OWN capture grid (review round 3, #4).

    A second own capture inside the one-step window but on another grid used to
    overwrite the step in list order; the fix keys the step on the dismissed run's
    own capture (its rise equals the dismissed start), so the result no longer
    depends on the captured runs' order.
    """
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    wanted = base - 3_600_000
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base, wanted, base - 7_200_000])
    # The dismissed run's OWN capture (grid 45 s) first, then a nearby own capture
    # (grid 120 s) inside the one-step window. The old loop ended on the nearby
    # grid (120 s); the fix stops the neighbour from overwriting the own grid.
    hub.captures._records = [
        _capture_record("cap-own", "candidate", "sig-a", wanted, grid_s=45),
        _capture_record("cap-near", "candidate", "sig-a", wanted + 30_000, grid_s=120),
    ]

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", wanted)
    assert answer["success"], answer
    assert hub.dismissals.tombstones() == [
        {
            "id": answer["result"]["id"],
            "start_ms": wanted,
            "dur_s": 600.0,
            "step_ms": 45_000,
        }
    ]


async def test_dismiss_collects_only_same_run_capture_ids(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A neighbouring run one grid step away is not collected into the tombstone (review round 4, #1).

    The one-step id-collection window is wider-or-equal to the D-07 tolerance, so
    without the duration-ratio guard a distinct neighbouring run exactly one step
    away (a 60 s split beside the dismissed 600 s run) would be persisted into the
    tombstone's ``capture_ids`` and then dropped globally (D-04), taking other
    devices' proposals with it. The dismissed run's own capture (same start,
    matching duration) must still be collected.
    """
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    wanted = base - 3_600_000
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base, wanted, base - 7_200_000])
    hub.captures._records = [
        # The dismissed run's own capture: same start, matching duration.
        _capture_record("cap-own", "candidate", "sig-a", wanted, dur_s=600.0, grid_s=30),
        # One grid step away but a far shorter duration: the D-07 ratio guard
        # (60 s vs 600 s) refuses the match, so its id must not be collected.
        _capture_record(
            "cap-near", "candidate", "sig-a", wanted + 30_000, dur_s=60.0, grid_s=30
        ),
    ]

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", wanted)
    assert answer["success"], answer
    records = hub.dismissals.records()
    assert len(records) == 1
    assert records[0]["capture_ids"] == ["cap-own"]


async def test_capture_preview_does_not_report_recomputing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A capture preview never reports ``recomputing``; only stored evidence can (WR-02).

    A read-time preview's evidence is built with ``source="capture"`` and carries
    no ``tombstones_rev``, so once the Store holds a tombstone (a non-empty
    revision) the old stamp comparison flagged it forever. The flag is a property
    of *stored* evidence only.
    """
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms() - 999_999_999, "dur_s": 600.0, "step_ms": 30_000}
    )
    preview = {
        "signature_id": "cap-x",
        "origin": "capture",
        "evidence": {**_ready_evidence([_now_ms()]), "source": "capture"},
    }
    evidence, state = review_actions.evidence_view(hub, cand=preview)
    assert state == "ready"
    assert "recomputing" not in evidence
    assert evidence.get("recomputing") is not True


async def test_dismissed_list_survives_recompute_via_excluded_ids(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A tombstone attributed by excluded_ids stays listed after the recompute removed the run."""
    a = make_switched_candidate("sig-a", "Kettle A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    shared = base - 3_600_000
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([shared])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", shared)
    assert answer["success"], answer
    tombstone_id = answer["result"]["id"]

    # Seed B's stored entry as the stamped recompute leaves it: the run is absent,
    # n_runs one lower, excluded_ids names the tombstone.
    b_evidence = _ready_evidence([shared - 3_600_000, shared - 7_200_000])
    b_evidence["excluded_ids"] = [tombstone_id]
    hub.learning._device_evidence[uuid_b] = b_evidence

    dev_b = await _device_evidence(ws, uuid_b)
    rows = dev_b["data"]["dismissed"]
    assert len(rows) == 1
    assert rows[0]["id"] == tombstone_id
    assert rows[0]["owner"]["state"] == "other"
    assert dev_b["data"]["below_min"] == {"n": 2, "min": MIN_EVENTS_PASS}

    detail = await _device_detail_full(ws, uuid_b)
    assert detail["validation"]["excluded_n"] == 1


async def test_owner_gone_cases(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A replaced candidate, a dismissed candidate and a missing device all read gone."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([run])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([run])

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", run)
    assert answer["success"], answer

    # The owner candidate is replaced: sig-a leaves the stored candidate list.
    hub.learning.candidates = [
        c for c in hub.learning.candidates if c["signature_id"] != "sig-a"
    ]
    dev_b = await _device_evidence(ws, uuid_b)
    assert dev_b["data"]["dismissed"][0]["owner"] == {
        "kind": "candidate",
        "name": None,
        "state": "gone",
    }


async def test_owner_gone_dismissed_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A candidate owner that is later dismissed reads gone."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([run])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([run])

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", "sig-a", run))["success"]
    await hub.learning.async_record_decision("dismiss", "sig-a")
    dev_b = await _device_evidence(ws, uuid_b)
    assert dev_b["data"]["dismissed"][0]["owner"]["state"] == "gone"


async def test_owner_gone_missing_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A device owner whose record is missing reads gone."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_a = hub.devices.device_for_signature("sig-a")
    uuid_b = hub.devices.device_for_signature("sig-b")
    hub.learning._device_evidence[uuid_a] = _ready_evidence([run])
    hub.learning._device_evidence[uuid_b] = _ready_evidence([run])

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "device", uuid_a, run))["success"]
    del hub.devices._devices[uuid_a]
    dev_b = await _device_evidence(ws, uuid_b)
    assert dev_b["data"]["dismissed"][0]["owner"] == {
        "kind": "device",
        "name": None,
        "state": "gone",
    }


async def test_below_min_thresholds(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """D-15: 7 remaining shows below_min, 8 does not, and no tombstone shows none."""
    cand8 = make_switched_candidate("sig-8", "Eight")
    cand9 = make_switched_candidate("sig-9", "Nine")
    cand5 = make_switched_candidate("sig-5", "Five")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand8, cand9, cand5]
    )
    hub = entry.runtime_data
    base = _now_ms()
    # Distinct physical runs per candidate: a tombstone is global (D-04), so the
    # three candidates must not share a start or one dismissal would hide another.
    starts8 = [base - i * 3_600_000 for i in range(8)]
    starts9 = [base - 100_000_000 - i * 3_600_000 for i in range(9)]
    starts5 = [base - 200_000_000 - i * 3_600_000 for i in range(5)]
    for sig, starts in (("sig-8", starts8), ("sig-9", starts9), ("sig-5", starts5)):
        next(c for c in hub.learning.candidates if c["signature_id"] == sig)[
            "evidence"
        ] = _ready_evidence(starts)

    ws = await hass_ws_client(hass)
    answer8 = await _dismiss(ws, "candidate", "sig-8", starts8[0])
    assert answer8["result"]["below_min"] == {"n": 7, "min": MIN_EVENTS_PASS}
    answer9 = await _dismiss(ws, "candidate", "sig-9", starts9[0])
    assert answer9["result"]["below_min"] is None
    evidence5 = await _candidate_evidence(ws, "sig-5")
    assert not evidence5["data"].get("below_min")
    assert not evidence5["data"].get("dismissed")


async def test_plug_labelled_same_target_needs_confirmation(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A captured run overlapping a plug session of the same target needs confirm_plug_run."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base])
    hub.captures._records.append(_capture_record("cap-a", "candidate", "sig-a", base))
    hub.learning.review._sessions.append(
        _session_spans("candidate", "sig-a", base - 60_000, base + 700_000)
    )

    ws = await hass_ws_client(hass)
    evidence = await _candidate_evidence(ws, "sig-a")
    assert evidence["data"]["occurrences"][0]["plug_labelled"] is True

    refused = await _dismiss(ws, "candidate", "sig-a", base)
    assert refused["success"] is False, refused
    assert refused["error"]["code"] == "plug_confirm_required"
    assert hub.dismissals.records() == []

    stored = await _dismiss(ws, "candidate", "sig-a", base, confirm=True)
    assert stored["success"], stored
    assert len(hub.dismissals.records()) == 1


async def test_plug_labelled_cross_target(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A detected run overlapping another target's plug-labelled capture is gated (D-22)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    c = make_switched_candidate("sig-c", "C")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b, c])
    hub = entry.runtime_data
    base = _now_ms()
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([base])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    await async_confirm_candidate(hass, entry, "sig-c", "C")
    uuid_b = hub.devices.device_for_signature("sig-b")
    uuid_c = hub.devices.device_for_signature("sig-c")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([])
    # B's capture of the run, covered by B's own plug session (D-14).
    hub.captures._records.append(_capture_record("cap-b", "device", uuid_b, base))
    hub.learning.review._sessions.append(
        _session_spans("device", uuid_b, base - 60_000, base + 700_000)
    )

    ws = await hass_ws_client(hass)
    ev_a = await _candidate_evidence(ws, "sig-a")
    assert ev_a["data"]["occurrences"][0]["plug_labelled"] is True

    refused = await _dismiss(ws, "candidate", "sig-a", base)
    assert refused["success"] is False, refused
    assert refused["error"]["code"] == "plug_confirm_required"
    assert hub.dismissals.records() == []

    stored = await _dismiss(ws, "candidate", "sig-a", base, confirm=True)
    assert stored["success"], stored
    # B's capture of the same run is gone from B's evidence (D-04).
    dev_b = await _device_evidence(ws, uuid_b)
    assert base not in _starts(dev_b)


async def test_plug_labelled_ignores_another_targets_session(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A session of another target never makes a run plug-labelled (D-14, D-22)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    c = make_switched_candidate("sig-c", "C")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b, c])
    hub = entry.runtime_data
    base = _now_ms()
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([base])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    await async_confirm_candidate(hass, entry, "sig-c", "C")
    uuid_b = hub.devices.device_for_signature("sig-b")
    uuid_c = hub.devices.device_for_signature("sig-c")
    hub.learning._device_evidence[uuid_b] = _ready_evidence([])
    hub.captures._records.append(_capture_record("cap-b", "device", uuid_b, base))
    # The plug session belongs to C, not to the capture's own target B.
    hub.learning.review._sessions.append(
        _session_spans("device", uuid_c, base - 60_000, base + 700_000)
    )

    ws = await hass_ws_client(hass)
    ev_a = await _candidate_evidence(ws, "sig-a")
    assert not ev_a["data"]["occurrences"][0].get("plug_labelled")
    answer = await _dismiss(ws, "candidate", "sig-a", base)
    assert answer["success"], answer


async def test_d16_capture_proposal_cleared(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A capture-source proposal of any device on the dismissed run is cleared (D-16)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _ready_evidence([base])
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    # A capture of the dismissed run, resolving to A.
    hub.captures._records.append(_capture_record("cap-x", "candidate", "sig-a", base))
    rec_b = hub.devices.record(uuid_b)
    rec_b["pending_proposal"] = {
        "source": "capture",
        "capture_ids": ["cap-x"],
        "proposed_at": "2026-12-01T00:00:00+00:00",
        "trained_at": "2026-12-01T00:00:00+00:00",
        "artefact": {},
        "run_id": "run-1",
    }

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "candidate", "sig-a", base)
    assert answer["success"], answer
    assert rec_b["pending_proposal"] is None
    assert rec_b["validation"]["last_discarded_proposal"]["reason"] == "input_dismissed"


async def test_d20_learning_proposal_cleared_owner_only(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Only the owner device's learning proposal fitted after the run is cleared (D-20)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    c = make_switched_candidate("sig-c", "C")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b, c])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    await async_confirm_candidate(hass, entry, "sig-c", "C")
    uuid_a = hub.devices.device_for_signature("sig-a")
    uuid_b = hub.devices.device_for_signature("sig-b")
    uuid_c = hub.devices.device_for_signature("sig-c")
    hub.learning._device_evidence[uuid_a] = _ready_evidence([run])
    hub.learning._device_evidence[uuid_b] = _ready_evidence([run])

    trained_after = dt_util.utc_from_timestamp((run + 60_000) / 1000).isoformat()
    hub.devices.record(uuid_a)["pending_proposal"] = {
        "source": None,
        "trained_at": trained_after,
        "proposed_at": trained_after,
        "artefact": {},
        "run_id": "run-a",
    }
    # B holds the same physical run but is not the owner: its proposal stays.
    hub.devices.record(uuid_b)["pending_proposal"] = {
        "source": "learning",
        "trained_at": trained_after,
        "proposed_at": trained_after,
        "artefact": {},
        "run_id": "run-b",
    }

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "device", uuid_a, run)
    assert answer["success"], answer
    assert hub.devices.record(uuid_a)["pending_proposal"] is None
    assert hub.devices.record(uuid_a)["validation"]["last_discarded_proposal"]["reason"] == (
        "input_dismissed"
    )
    assert hub.devices.record(uuid_b)["pending_proposal"] is not None


async def test_d20_learning_proposal_kept_when_before_start(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A learning proposal fitted before the dismissed run started is kept (D-20)."""
    a = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    uuid_a = hub.devices.device_for_signature("sig-a")
    hub.learning._device_evidence[uuid_a] = _ready_evidence([run])
    trained_before = dt_util.utc_from_timestamp((run - 60_000) / 1000).isoformat()
    hub.devices.record(uuid_a)["pending_proposal"] = {
        "source": "learning",
        "trained_at": trained_before,
        "proposed_at": trained_before,
        "artefact": {},
        "run_id": "run-a",
    }

    ws = await hass_ws_client(hass)
    answer = await _dismiss(ws, "device", uuid_a, run)
    assert answer["success"], answer
    assert hub.devices.record(uuid_a)["pending_proposal"] is not None


async def test_excluded_counts_and_report_states(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """excluded_n and excluded_total appear in every report state; figures unchanged (DISM-06)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    run = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    uuid_a = hub.devices.device_for_signature("sig-a")
    hub.learning._device_evidence[uuid_a] = _ready_evidence([run, run - 3_600_000])

    ws = await hass_ws_client(hass)
    before = await _device_detail_full(ws, uuid_a)
    assert before["validation"]["excluded_n"] == 0

    answer = await _dismiss(ws, "device", uuid_a, run)
    assert answer["success"], answer
    after = await _device_detail_full(ws, uuid_a)
    assert after["validation"]["excluded_n"] == 1
    # Every validation figure except excluded_n is unchanged.
    assert {
        key: value for key, value in after["validation"].items() if key != "excluded_n"
    } == {
        key: value for key, value in before["validation"].items() if key != "excluded_n"
    }

    assert report_view(hub)["excluded_total"] == 1  # none
    hub.validation._report = {"status": "refused", "reason": "insufficient_data"}
    assert report_view(hub)["state"] == "refused"
    assert report_view(hub)["excluded_total"] == 1
    hub.validation._report = {"status": "ok", "devices": [], "classes": [], "sessions": []}
    assert report_view(hub)["state"] == "not_passed"
    assert report_view(hub)["excluded_total"] == 1


# ===========================================================================
# Plan 13-11 Task 2: the read-time heat and figure filter (D-18, D-18a, D-24)
# ===========================================================================


def _full_evidence(
    starts: list[int], *, tz: str = "Europe/Berlin", phase: str = "l1"
) -> dict[str, Any]:
    """A current-version (ready) evidence dict with heat, rhythm and profile figures.

    ``observed_days`` equals the number of distinct local dates, so the stored
    ``rhythm.active_days`` matches (the guard ``subtract_runs`` checks); every
    occurrence carries ``phase`` so a unanimous remainder is exact (D-24).
    """
    zone = ZoneInfo(tz)
    ordered = sorted(starts, reverse=True)
    counts = [[0] * 24 for _ in range(7)]
    dow_counts = [0] * 7
    dates: set[tuple[int, int, int]] = set()
    for start in ordered:
        local = datetime.fromtimestamp(start / 1000.0, zone)
        counts[local.weekday()][local.hour] += 1
        dow_counts[local.weekday()] += 1
        dates.add((local.year, local.month, local.day))
    n = len(ordered)
    observed = max(1, len(dates))
    return {
        "v": EVIDENCE_VERSION,
        "n_runs": n,
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": min(ordered) if ordered else None,
        "last_ms": max(ordered) if ordered else None,
        "window": {"observed_days": observed, "n_days": observed},
        "occurrences": [
            {
                "start_ms": start,
                "dur_s": 600.0,
                "step_w": 2000.0,
                "energy_wh": 60.0,
                "phase": phase,
            }
            for start in ordered
        ],
        "rhythm": {
            "runs_per_day": n / observed,
            "runs_per_week": 7.0 * n / observed,
            "active_days": len(dates),
            "tod": {"center_min": 420, "lo_min": 400, "hi_min": 440, "concentration": 0.8},
            "dow_counts": dow_counts,
            "gap_median_s": 86_400.0,
            "gap_p90_s": 86_400.0,
        },
        "heat": {"tz": tz, "counts": counts},
        "profile": {
            "step_w": {"p10": 1900.0, "p50": 2000.0, "p90": 2100.0},
            "dur_s": {"p10": 590.0, "p50": 600.0, "p90": 610.0},
            "wh_per_run": 60.0,
            "wh_per_day": 60.0 * n / observed,
            "phase": phase,
            "phase_available": True,
        },
        "hints": [],
    }


def _heat_sum(counts: list[list[int]]) -> int:
    return sum(sum(row) for row in counts)


async def test_subtract_runs_filters_heat_and_figures_across_readers(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """After one dismissal heat drops by one, rhythm follows, and every reader agrees (D-18)."""
    a = make_switched_candidate("sig-a", "Kettle A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    day = 86_400_000
    shared = base - 3 * day
    a_starts = [base - i * day for i in range(6)]  # i=3 is the shared run
    b_starts = [shared - i * day for i in range(6)]  # i=0 is the shared run
    live_a = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live_a["evidence"] = _full_evidence(a_starts)
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    uuid_b = hub.devices.device_for_signature("sig-b")
    hub.learning._device_evidence[uuid_b] = _full_evidence(b_starts)

    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", "sig-a", shared))["success"]

    ev_a = await _candidate_evidence(ws, "sig-a")
    assert ev_a["state"] == "ready"
    assert _heat_sum(ev_a["data"]["heat"]["counts"]) == 5
    assert ev_a["data"]["n_runs"] == 5
    assert ev_a["data"]["rhythm"]["runs_per_week"] == 7.0 * (5 / 6)
    assert "figures_pending" not in ev_a["data"]

    dev_b = await _device_evidence(ws, uuid_b)
    assert dev_b["state"] == "ready"
    assert _heat_sum(dev_b["data"]["heat"]["counts"]) == 5
    assert dev_b["data"]["n_runs"] == 5

    compare = await _send(
        ws,
        {
            "type": "powerguesser/compare",
            "a": {"kind": "candidate", "id": "sig-a"},
            "b": {"kind": "device", "id": uuid_b},
        },
    )
    assert compare["success"], compare
    assert compare["result"]["a"]["n_runs"] == 5
    assert compare["result"]["a"]["runs_per_day"] == 5 / 6

    raw, state = review_actions.evidence_view(hub, cand=live_a)
    assert state == "ready"
    assert raw["n_runs"] == 5
    assert raw["rhythm"]["runs_per_day"] == 5 / 6


async def test_no_tombstone_match_keeps_stored_heat_and_figures(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A tombstone that matches no stored occurrence leaves heat and figures as stored."""
    cand = make_switched_candidate("sig-nm", "NM")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    starts = [base - i * 86_400_000 for i in range(6)]
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-nm")
    live["evidence"] = _full_evidence(starts)
    stored = copy.deepcopy(live["evidence"])
    await hub.dismissals.async_add(
        {
            "start_ms": base - 12_345_678,
            "dur_s": 600.0,
            "step_ms": 30_000,
            "owner": {"kind": "candidate", "id": "sig-nm"},
        }
    )

    ws = await hass_ws_client(hass)
    ev = await _candidate_evidence(ws, "sig-nm")
    assert ev["data"]["n_runs"] == 6
    assert ev["data"]["heat"] == stored["heat"]
    assert ev["data"]["profile"] == stored["profile"]
    assert ev["data"]["rhythm"]["runs_per_week"] == stored["rhythm"]["runs_per_week"]
    assert "figures_pending" not in ev["data"]


async def test_stamped_entry_no_double_subtraction_of_heat(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A stored entry as the recompute leaves it (run absent, excluded_ids set) is unchanged."""
    cand = make_switched_candidate("sig-st", "ST")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    starts = [base - i * 86_400_000 for i in range(1, 6)]  # the dismissed run (base) absent
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-st")
    live["evidence"] = _full_evidence(starts)
    stored = copy.deepcopy(live["evidence"])
    tombstone_id = await hub.dismissals.async_add(
        {
            "start_ms": base,
            "dur_s": 600.0,
            "step_ms": 30_000,
            "owner": {"kind": "candidate", "id": "sig-st"},
        }
    )
    live["evidence"]["excluded_ids"] = [tombstone_id]

    ws = await hass_ws_client(hass)
    ev = await _candidate_evidence(ws, "sig-st")
    assert ev["data"]["n_runs"] == 5
    assert _heat_sum(ev["data"]["heat"]["counts"]) == 5
    assert ev["data"]["heat"] == stored["heat"]
    assert ev["data"]["profile"] == stored["profile"]
    assert "figures_pending" not in ev["data"]
    assert ev["data"]["dismissed"][0]["id"] == tombstone_id


# ---------------------------------------------------------------------------
# Plan 23-03: the run tests of the retired options flow, on the panel's commands
# ---------------------------------------------------------------------------


async def test_runs_are_listed_only_for_ready_evidence_with_a_current_or_dismissed_run(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The evidence lists a run only for ready evidence with a current or dismissed run (D-13)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    ws = await hass_ws_client(hass)

    # No evidence yet: pending.
    evidence = await _candidate_evidence(ws, "sig-a")
    assert evidence["state"] != "ready"

    # Ready evidence with no run and no dismissal.
    live["evidence"] = _ready_evidence([])
    evidence = await _candidate_evidence(ws, "sig-a")
    assert (evidence["data"]["occurrences"], evidence["data"].get("dismissed", [])) == ([], [])

    # Ready evidence with a run: listed.
    live["evidence"] = _ready_evidence([_now_ms()])
    evidence = await _candidate_evidence(ws, "sig-a")
    assert len(evidence["data"]["occurrences"]) == 1


async def test_dismiss_and_restore_a_run_lists_it_again(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Dismiss removes the run and lists it as a dismissed row; restoring the row lists the run again."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base, other])
    ws = await hass_ws_client(hass)

    evidence = await _candidate_evidence(ws, "sig-a")
    assert set(_starts(evidence)) == {base, other}
    assert base in _starts(evidence)

    dismissed = await _dismiss(ws, "candidate", "sig-a", base)
    assert dismissed["success"], dismissed
    evidence = await _candidate_evidence(ws, "sig-a")
    assert base not in _starts(evidence)
    assert len(evidence["data"]["dismissed"]) == 1
    assert len(hub.dismissals.records()) == 1

    # Restore the dismissed row.
    restored = await _restore(ws, dismissed["result"]["id"])
    assert restored["success"], restored
    evidence = await _candidate_evidence(ws, "sig-a")
    assert set(_starts(evidence)) == {base, other}
    assert hub.dismissals.records() == []


async def test_dismissing_the_last_run_keeps_it_restorable_for_a_learned_candidate(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing the only learned run still lists the run as a dismissed row, restorable."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base])
    ws = await hass_ws_client(hass)

    dismissed = await _dismiss(ws, "candidate", "sig-a", base)
    assert dismissed["success"], dismissed
    evidence = await _candidate_evidence(ws, "sig-a")
    assert evidence["state"] == "ready"
    assert len(evidence["data"]["dismissed"]) >= 1


async def test_run_gone_when_evidence_recomputed_between_read_and_dismiss(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A run no longer in the recomputed evidence answers conflict and stores nothing."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base, other])
    ws = await hass_ws_client(hass)
    assert base in _starts(await _candidate_evidence(ws, "sig-a"))

    # The evidence is replaced by a recomputed entry without the picked start.
    live["evidence"] = _ready_evidence([other, other - 3_600_000])

    refused = await _dismiss(ws, "candidate", "sig-a", base)
    assert refused["success"] is False, refused
    assert refused["error"]["code"] == "conflict"
    assert hub.dismissals.records() == []


async def test_candidate_gone_when_target_dismissed_between_read_and_dismiss_run(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A target dismissed as a whole answers conflict for a run of it and stores nothing (D-13)."""
    a = make_switched_candidate("sig-a", "A")
    b = make_switched_candidate("sig-b", "B")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _ready_evidence([base])
    ws = await hass_ws_client(hass)
    assert base in _starts(await _candidate_evidence(ws, "sig-a"))

    # The candidate is dismissed as a whole.
    await hub.learning.async_record_decision("dismiss", "sig-a")

    refused = await _dismiss(ws, "candidate", "sig-a", base)
    assert refused["success"] is False, refused
    assert refused["error"]["code"] == "conflict"
    assert hub.dismissals.records() == []


async def test_dismissing_the_last_run_of_a_capture_preview_answers_without_error(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Dismissing the only run of a capture preview succeeds and stores one tombstone (D-23)."""
    cand = make_switched_candidate("cap-x", "Kettle")
    cand["origin"] = "capture"
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "cap-x")
    live["evidence"] = _ready_evidence([base])
    ws = await hass_ws_client(hass)

    answer = await _dismiss(ws, "candidate", "cap-x", base)
    assert answer["success"], answer
    assert len(hub.dismissals.records()) == 1


async def test_dismiss_and_restore_a_run_of_a_confirmed_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The device detail lists its runs; dismissing and restoring a run uses the same backend (D-13)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    uuid = hub.devices.device_for_signature("sig-a")
    hub.learning._device_evidence[uuid] = _ready_evidence([base, other])
    ws = await hass_ws_client(hass)

    evidence = await _device_evidence(ws, uuid)
    assert evidence["state"] == "ready"
    assert set(_starts(evidence)) == {base, other}

    dismissed = await _dismiss(ws, "device", uuid, base)
    assert dismissed["success"], dismissed
    evidence = await _device_evidence(ws, uuid)
    assert base not in _starts(evidence)
    assert len(evidence["data"]["dismissed"]) == 1
    assert len(hub.dismissals.records()) == 1

    restored = await _restore(ws, dismissed["result"]["id"])
    assert restored["success"], restored
    assert set(_starts(await _device_evidence(ws, uuid))) == {base, other}


async def test_restore_with_unready_evidence_answers_success_and_leaves_it_pending(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A restore while the device's evidence is unready still succeeds; the evidence stays pending."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    other = base - 3_600_000
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    uuid = hub.devices.device_for_signature("sig-a")
    hub.learning._device_evidence[uuid] = _ready_evidence([base, other])
    ws = await hass_ws_client(hass)

    dismissed = await _dismiss(ws, "device", uuid, base)
    assert dismissed["success"], dismissed

    # The evidence goes unready between the dismiss and the restore.
    hub.learning._device_evidence[uuid] = {}
    restored = await _restore(ws, dismissed["result"]["id"])
    assert restored["success"], restored
    assert (await _device_evidence(ws, uuid))["state"] == "pending"
