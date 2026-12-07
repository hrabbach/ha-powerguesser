"""HA tests for the capture-side dismissal filter (Plan 13-07; DISM-02, DISM-06).

One choke point, ``CaptureManager._active_records()``, drops a dismissed capture
(by capture id and, D-04 global, by time) from learning, previews and LLM
examples. Validation holdouts and the Capture tab keep every record. D-23 (owner
2026-12-06) accepts that a preview whose every run is dismissed leaves Review,
restorable only through the panel's Undo.
"""

from __future__ import annotations

import copy
import itertools
from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.powerguesser.capture import CaptureManager
from tests.conftest import async_confirm_candidate, make_switched_candidate
from tests.ha.test_dismissals import _now_ms, _setup


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


def _done_capture(
    capture_id: str,
    target_kind: str,
    target_id: str,
    rise_ms: int,
    *,
    dur_s: float = 600.0,
    grid_s: int = 30,
    verdict: str = "clean",
) -> dict[str, Any]:
    """A structurally valid ``done`` capture record with a snapped pair and features."""
    return {
        "capture_id": capture_id,
        "mode": "window",
        "state": "done",
        "target_kind": target_kind,
        "target_id": target_id,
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
            "verdict": verdict,
            "rise_ms": rise_ms,
            "fall_ms": rise_ms + int(dur_s * 1000),
            "step_w": 2000.0,
            "dur_s": dur_s,
            "energy_wh": 60.0,
            "grid_s": grid_s,
            "threshold_w": 120.0,
        },
        "features": {
            "rise_w": 2000.0,
            "fall_w": 2000.0,
            "plateau_w": 2000.0,
            "dur_s": dur_s,
            "hour": 8,
            "dow": 2,
        },
        "trace": None,
        "holdout_excluded": False,
        "holdout_window_ms": [rise_ms, rise_ms + 600_000],
        "replay": None,
    }


class _FakeStore:
    def __init__(self, records: list[dict[str, Any]]) -> None:
        self._records = records

    def records(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._records]

    def tombstones(self) -> list[dict[str, Any]]:
        rows = [
            {
                "id": str(r.get("id")),
                "start_ms": int(r.get("start_ms") or 0),
                "dur_s": r.get("dur_s"),
                "step_ms": r.get("step_ms"),
            }
            for r in self._records
        ]
        rows.sort(key=lambda row: (row["start_ms"], row["id"]))
        return rows

    def dismissed_capture_ids(self) -> set[str]:
        out: set[str] = set()
        for record in self._records:
            for capture_id in record.get("capture_ids") or []:
                out.add(str(capture_id))
        return out


class _FakeHub:
    def __init__(self, store_records: list[dict[str, Any]] | None) -> None:
        self.dismissals = _FakeStore(store_records) if store_records is not None else None


def _manager(records: list[dict[str, Any]], store_records: list[dict[str, Any]] | None) -> Any:
    manager = object.__new__(CaptureManager)
    manager._records = CaptureManager._valid_captures(records)
    manager.hub = _FakeHub(store_records)
    return manager


def _tombstone(
    start_ms: int, *, capture_ids: list[str] | None = None, dur_s: float = 600.0
) -> dict[str, Any]:
    return {
        "id": f"t-{start_ms}",
        "start_ms": start_ms,
        "dur_s": dur_s,
        "step_ms": 30_000,
        "capture_ids": capture_ids or [],
    }


# ---------------------------------------------------------------------------
# _active_records: the one choke point
# ---------------------------------------------------------------------------


def test_active_records_drops_by_capture_id() -> None:
    base = _now_ms()
    records = [
        _done_capture("c1", "candidate", "sig-a", base),
        _done_capture("c2", "candidate", "sig-a", base + 3_600_000),
    ]
    kept = _manager(records, [_tombstone(base + 3_600_000, capture_ids=["c2"])])._active_records()
    assert [r["capture_id"] for r in kept] == ["c1"]


def test_active_records_drops_another_targets_capture_by_time() -> None:
    """D-04 global: a device B capture of a run dismissed from candidate A is dropped."""
    base = _now_ms()
    records = [
        _done_capture("cB", "device", "uuid-b", base),  # same run as the tombstone
        _done_capture("cOther", "device", "uuid-b", base + 3_600_000),
    ]
    # The tombstone names no capture id, so only the time match can drop cB.
    kept = _manager(records, [_tombstone(base, capture_ids=[])])._active_records()
    assert [r["capture_id"] for r in kept] == ["cOther"]


def test_active_records_keeps_a_run_two_steps_away() -> None:
    base = _now_ms()
    records = [_done_capture("c1", "candidate", "sig-a", base + 60_000)]
    kept = _manager(records, [_tombstone(base)])._active_records()
    assert [r["capture_id"] for r in kept] == ["c1"]


def test_active_records_keeps_a_capture_recorded_after_over_a_shorter_run() -> None:
    """A later capture of a different physical run (duration ratio) is kept."""
    base = _now_ms()
    # Same start, far shorter duration (a split) -> the D-07 ratio guard refuses.
    records = [_done_capture("c1", "candidate", "sig-a", base, dur_s=60.0)]
    kept = _manager(records, [_tombstone(base, dur_s=600.0)])._active_records()
    assert [r["capture_id"] for r in kept] == ["c1"]


def test_active_records_without_a_store_returns_every_record() -> None:
    base = _now_ms()
    records = [_done_capture("c1", "candidate", "sig-a", base)]
    manager = _manager(records, None)
    assert manager._active_records() == manager._records


def test_active_records_keeps_a_record_without_a_pair() -> None:
    base = _now_ms()
    record = _done_capture("c1", "candidate", "sig-a", base)
    record["result"] = {"verdict": "clean", "rise_ms": None}
    manager = _manager([record], [_tombstone(base)])
    assert [r["capture_id"] for r in manager._active_records()] == ["c1"]


def test_active_records_tolerates_a_non_numeric_tombstone_step() -> None:
    """A hand-edited store's non-numeric ``step_ms`` must not raise (review round 2, #7).

    The tolerance now comes from ``d07_tolerance_ms`` (``int_or_zero``), not an
    inline ``int()`` cast that would raise ValueError on a corrupt value.
    """
    base = _now_ms()
    records = [
        _done_capture("c1", "candidate", "sig-a", base),
        _done_capture("c2", "candidate", "sig-a", base + 3_600_000),
    ]
    tombstone = _tombstone(base, capture_ids=["c1"])
    tombstone["step_ms"] = "not-a-number"  # a corrupt persisted step
    kept = _manager(records, [tombstone])._active_records()
    # c1 dropped by id, c2 kept; no ValueError from the inline int() cast.
    assert [r["capture_id"] for r in kept] == ["c2"]


def test_active_records_tolerates_a_non_numeric_grid_and_rise() -> None:
    """A hand-edited record's non-numeric ``grid_s``/``rise_ms`` must not raise (review round 3, #1).

    The tolerance comes from the shared ``float_or_none``/``int_or_zero`` helpers
    (not an inline ``float()``/``int()`` cast that would raise ValueError). The
    corrupt grid reads as 0 ms and the corrupt rise as 0 ms, so the record with
    the bad rise never matches the tombstone and survives the read.
    """
    base = _now_ms()
    bad_grid = _done_capture("c1", "candidate", "sig-a", base)
    bad_grid["result"]["grid_s"] = "not-a-number"  # a corrupt persisted grid
    bad_rise = _done_capture("c2", "candidate", "sig-a", base + 3_600_000)
    bad_rise["result"]["rise_ms"] = "not-a-number"  # a corrupt persisted rise
    # No ValueError; c1 still matches the tombstone by its valid start (the
    # tombstone's own step still bounds the tolerance), c2 does not.
    kept = _manager([bad_grid, bad_rise], [_tombstone(base)])._active_records()
    assert [r["capture_id"] for r in kept] == ["c2"]


# ---------------------------------------------------------------------------
# Consumers
# ---------------------------------------------------------------------------


async def test_dismissed_capture_is_omitted_from_learning_consumers(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """captured_runs, clean_device_captures, device_capture_counts and capture_anchors drop it."""
    cand_a = make_switched_candidate("sig-a", "A")
    cand_dev = make_switched_candidate("sig-dev", "Dev")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand_a, cand_dev]
    )
    hub = entry.runtime_data
    base = _now_ms()
    await async_confirm_candidate(hass, entry, "sig-dev", "Dev")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "Dev")
    uuid = str(sub.data["device_uuid"])

    hub.captures._records = CaptureManager._valid_captures(
        [
            _done_capture("c1", "candidate", "sig-a", base),
            _done_capture("c2", "candidate", "sig-a", base + 3_600_000),
            _done_capture("c3", "device", uuid, base),
            _done_capture("c4", "device", uuid, base + 10_800_000),
        ]
    )
    await hub.dismissals.async_add(
        {"start_ms": base + 3_600_000, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["c2"]}
    )
    await hub.dismissals.async_add(
        {"start_ms": base + 10_800_000, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["c4"]}
    )

    runs = hub.captures.captured_runs("candidate", "sig-a")
    assert {r["capture_id"] for r in runs} == {"c1"}
    rows = hub.captures.example_rows()
    assert {r["capture_id"] for r in rows} == {"c1", "c3"}

    by_device = hub.captures.clean_device_captures()
    assert {r["capture_id"] for r in by_device.get(uuid, [])} == {"c3"}
    assert hub.captures.device_capture_counts(uuid)["clean"] == 1
    anchors = hub.captures.capture_anchors()
    assert len([a for a in anchors if a["signature_id"] == "sig-a"]) == 1


async def test_dismissed_capture_stays_in_holdouts_and_list_and_delete_and_reassign(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """holdout_windows, list_view, delete and reassign keep reading every record (DISM-06)."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    hub.captures._records = CaptureManager._valid_captures(
        [_done_capture("c1", "candidate", "sig-a", base)]
    )
    await hub.dismissals.async_add(
        {"start_ms": base, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["c1"]}
    )

    assert hub.captures.holdout_windows() == [[base, base + 600_000]]
    assert "c1" in {r["capture_id"] for r in hub.captures.list_view()}
    assert hub.captures._index_of("c1") is not None

    deleted = await hub.captures.async_delete("c1")
    assert deleted["deleted"] is True


async def test_preview_with_two_captures_survives_one_dismissal(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A preview with two captures and one dismissed stays listed and fits from the other."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data
    base = _now_ms()
    hub.captures._records = CaptureManager._valid_captures(
        [
            _done_capture("c1", "candidate", "cap_keep", base),
            _done_capture("c2", "candidate", "cap_keep", base + 3_600_000),
        ]
    )
    await hub.dismissals.async_add(
        {"start_ms": base + 3_600_000, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["c2"]}
    )
    previews = hub.captures.preview_candidates()
    assert [p["signature_id"] for p in previews] == ["cap_keep"]


# ---------------------------------------------------------------------------
# D-23: a fully dismissed preview leaves Review and returns only through Undo
# ---------------------------------------------------------------------------


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_send_ids), **message})
    return await ws.receive_json()


_send_ids = itertools.count(1)


async def test_fully_dismissed_preview_leaves_review_and_restores_by_id(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """D-23: the last run's dismissal removes the preview; the Undo (restore by id) brings it back."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data
    base = _now_ms()
    hub.captures._records = CaptureManager._valid_captures(
        [_done_capture("c1", "candidate", "cap_solo", base)]
    )
    ws = await hass_ws_client(hass)

    before = await _send(ws, {"type": "powerguesser/review/list"})
    assert "cap_solo" in {row["signature_id"] for row in before["result"]["candidates"]}
    previews = hub.captures.preview_candidates()
    assert "cap_solo" in {p["signature_id"] for p in previews}
    assert "cap_solo" in {p["signature_id"] for p in hub.captures.identity_priors()}

    answer = await _send(
        ws,
        {
            "type": "powerguesser/occurrence/dismiss",
            "target_kind": "candidate",
            "target_id": "cap_solo",
            "start_ms": base,
            "confirm_plug_run": False,
        },
    )
    assert answer["success"], answer
    tombstone_id = answer["result"]["id"]
    assert tombstone_id

    # The preview left Review; its row answers conflict; no prior remains.
    after = await _send(ws, {"type": "powerguesser/review/list"})
    assert "cap_solo" not in {row["signature_id"] for row in after["result"]["candidates"]}
    assert "cap_solo" not in {p["signature_id"] for p in hub.captures.preview_candidates()}
    assert "cap_solo" not in {p["signature_id"] for p in hub.captures.identity_priors()}
    conflict = await _send(
        ws, {"type": "powerguesser/review/candidate", "signature_id": "cap_solo"}
    )
    assert conflict["success"] is False
    assert conflict["error"]["code"] == "conflict"

    # The panel's 10-second Undo: restore by the id the dismiss answered.
    restored = await _send(
        ws, {"type": "powerguesser/occurrence/restore", "tombstone_id": tombstone_id}
    )
    assert restored["success"], restored
    back = await _send(ws, {"type": "powerguesser/review/list"})
    assert "cap_solo" in {row["signature_id"] for row in back["result"]["candidates"]}


async def test_dismissed_capture_returns_to_every_consumer_after_restore(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Restoring the run brings the capture back in every filtered consumer."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    hub = entry.runtime_data
    base = _now_ms()
    hub.captures._records = CaptureManager._valid_captures(
        [_done_capture("c1", "candidate", "sig-a", base)]
    )
    tombstone_id = await hub.dismissals.async_add(
        {"start_ms": base, "dur_s": 600.0, "step_ms": 30_000, "capture_ids": ["c1"]}
    )
    assert hub.captures.captured_runs("candidate", "sig-a") == []
    assert hub.captures.example_rows() == []

    await hub.dismissals.async_remove(tombstone_id)
    assert {r["capture_id"] for r in hub.captures.captured_runs("candidate", "sig-a")} == {"c1"}
    assert {r["capture_id"] for r in hub.captures.example_rows()} == {"c1"}
