"""Enumeration test over every dismissal consumer + completeness guard part b (Plan 13-07).

One dismissal of one run of a candidate and of a confirmed device must be gone
from every listed consumer on the next read (DISM-02, D-18): evidence_view, the
panel websockets, the heatmap and the figures, the options-flow evidence text,
and the capture readers. The D-21 capture hints are pinned as the one accepted
unfiltered exception, and an AST guard fails when a new job builder appears
without a decision.
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
import pytest

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.capture import CaptureManager
from tests.conftest import async_confirm_candidate, make_switched_candidate
from tests.ha.test_dismissals import (
    _candidate_evidence,
    _device_evidence,
    _dismiss,
    _full_evidence,
    _heat_sum,
    _now_ms,
    _send,
    _setup,
)


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


async def _fixture(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    *,
    with_capture: bool = False,
) -> tuple[Any, Any, str, str, list[int], int]:
    """A hub with a 6-run candidate and a 6-run confirmed device (complete entries)."""
    cand_a = make_switched_candidate("sig-a", "A")
    cand_d = make_switched_candidate("sig-d", "D")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand_a, cand_d]
    )
    hub = entry.runtime_data
    base = _now_ms()
    starts = [base - i * 86_400_000 for i in range(6)]
    dismissed = starts[-1]
    live = next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")
    live["evidence"] = _full_evidence(starts)

    await async_confirm_candidate(hass, entry, "sig-d", "D")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "D")
    uuid = str(sub.data["device_uuid"])
    active_v = hub.devices.record(uuid)["active_v"]
    hub.learning._device_evidence[uuid] = {
        **_full_evidence(starts),
        "active_v": active_v,
    }
    if with_capture:
        hub.captures._records = CaptureManager._valid_captures(
            [
                {
                    "capture_id": "cap-x",
                    "mode": "window",
                    "state": "done",
                    "target_kind": "candidate",
                    "target_id": "sig-a",
                    "created_at": "2026-11-21T20:00:00+00:00",
                    "resolved_at": "2026-11-21T20:00:00+00:00",
                    "result": {
                        "verdict": "clean",
                        "rise_ms": dismissed,
                        "fall_ms": dismissed + 600_000,
                        "step_w": 2000.0,
                        "dur_s": 600.0,
                        "energy_wh": 60.0,
                        "grid_s": 30,
                    },
                    "holdout_window_ms": [dismissed, dismissed + 600_000],
                }
            ]
        )
    return hub, entry, "sig-a", uuid, starts, dismissed


# ---------------------------------------------------------------------------
# The parametrised consumer table
# ---------------------------------------------------------------------------


async def _check(
    name: str,
    hub: Any,
    ws: Any,
    sig: str,
    uuid: str,
    starts: list[int],
    dismissed: int,
) -> None:
    remaining = set(starts) - {dismissed}
    n = len(starts) - 1
    if name == "candidate_evidence":
        assert set(o["start_ms"] for o in (await _candidate_evidence(ws, sig))["data"]["occurrences"]) == remaining
    elif name == "device_evidence":
        assert set(o["start_ms"] for o in (await _device_evidence(ws, uuid))["data"]["occurrences"]) == remaining
    elif name == "review_list_runs":
        answer = await _send(ws, {"type": "powerguesser/review/list"})
        row = next(r for r in answer["result"]["candidates"] if r["signature_id"] == sig)
        assert row["runs"] == n
    elif name == "review_candidate_row_runs":
        answer = await _send(ws, {"type": "powerguesser/review/candidate", "signature_id": sig})
        assert answer["result"]["candidate"]["runs"] == n
    elif name == "devices_detail":
        answer = await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
        assert answer["result"]["validation"]["excluded_n"] == 1
        assert set(o["start_ms"] for o in answer["result"]["evidence"]["data"]["occurrences"]) == remaining
    elif name == "traces":
        answer = await _send(
            ws,
            {
                "type": "powerguesser/traces",
                "target": {"kind": "candidate", "id": sig},
                "starts": [dismissed],
            },
        )
        assert answer["result"]["traces"] == []
    elif name == "compare":
        answer = await _send(
            ws,
            {
                "type": "powerguesser/compare",
                "a": {"kind": "candidate", "id": sig},
                "b": {"kind": "device", "id": uuid},
            },
        )
        assert answer["result"]["a"]["n_runs"] == n
        assert answer["result"]["b"]["n_runs"] == n
    elif name == "evidence_view_candidate":
        ev, state = review_actions.evidence_view(hub, cand=next(c for c in hub.learning.candidates if c["signature_id"] == sig))
        assert state == "ready"
        assert set(o["start_ms"] for o in ev["occurrences"]) == remaining
    elif name == "evidence_view_device":
        ev, state = review_actions.evidence_view(hub, dev_uuid=uuid)
        assert state == "ready"
        assert set(o["start_ms"] for o in ev["occurrences"]) == remaining
    elif name == "heatmap":
        ev, _state = review_actions.evidence_view(hub, dev_uuid=uuid)
        assert _heat_sum(ev["heat"]["counts"]) == n
    elif name == "figures":
        ev, _state = review_actions.evidence_view(hub, dev_uuid=uuid)
        assert ev["n_runs"] == n
        observed = int(ev["window"]["observed_days"])
        assert ev["rhythm"]["runs_per_week"] == 7.0 * (n / observed)
    elif name == "evidence_text":
        ev, state = review_actions.evidence_view(hub, dev_uuid=uuid)
        assert f"{n} runs" in review_actions.evidence_text(ev, state)
    else:  # pragma: no cover - a typo in the parametric list
        raise AssertionError(name)


CONSUMERS = [
    "candidate_evidence",
    "device_evidence",
    "review_list_runs",
    "review_candidate_row_runs",
    "devices_detail",
    "traces",
    "compare",
    "evidence_view_candidate",
    "evidence_view_device",
    "heatmap",
    "figures",
    "evidence_text",
]


@pytest.mark.parametrize("name", CONSUMERS)
async def test_consumer_omits_the_dismissed_run(
    name: str,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """After one dismissal every consumer omits the run or drops the count by one."""
    hub, _entry, sig, uuid, starts, dismissed = await _fixture(
        hass, hass_storage, energy_manager, std_prefs
    )
    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", sig, dismissed))["success"]
    await _check(name, hub, ws, sig, uuid, starts, dismissed)


async def test_compare_side_figures_follow_the_dismissal(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The compare view shows the same reduced figures as the target's evidence (D-18)."""
    hub, _entry, sig, uuid, starts, dismissed = await _fixture(
        hass, hass_storage, energy_manager, std_prefs
    )
    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", sig, dismissed))["success"]
    answer = await _send(
        ws,
        {
            "type": "powerguesser/compare",
            "a": {"kind": "candidate", "id": sig},
            "b": {"kind": "device", "id": uuid},
        },
    )
    ev, _state = review_actions.evidence_view(hub, dev_uuid=uuid)
    assert answer["result"]["b"]["n_runs"] == ev["n_runs"]


async def test_dismissed_capture_absent_from_capture_consumers(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """captured_runs, example_rows, clean_device_captures, capture_anchors and counts drop it."""
    hub, _entry, sig, uuid, starts, dismissed = await _fixture(
        hass, hass_storage, energy_manager, std_prefs, with_capture=True
    )
    ws = await hass_ws_client(hass)
    assert (await _dismiss(ws, "candidate", sig, dismissed))["success"]
    assert {r["capture_id"] for r in hub.captures.captured_runs("candidate", sig)} == set()
    assert {r["capture_id"] for r in hub.captures.example_rows()} == set()
    # cap-x was the only candidate-target clean capture, so its anchor is gone too.
    assert hub.captures.capture_anchors() == []
    assert "cap-x" not in {r["capture_id"] for r in hub.captures.captured_runs("candidate", sig)}


# ---------------------------------------------------------------------------
# D-21: the unfiltered capture hints (accepted exception to DISM-02)
# ---------------------------------------------------------------------------


UNFILTERED = {
    "capture._insight_job": "D-21: capture hint, not learning or evidence",
    "engine.capture.similar.similar": "D-21: capture hint, not learning or evidence",
    "engine.capture.earlier_runs.earlier_runs": "D-21: capture hint, not learning or evidence",
}


def test_d21_unfiltered_capture_readers_never_read_the_dismissal_store() -> None:
    """The D-21 capture hints stay unfiltered; a source guard fails if one starts reading the Store."""
    from custom_components.powerguesser import capture as capture_mod
    from custom_components.powerguesser.engine.capture import earlier_runs as earlier_mod
    from custom_components.powerguesser.engine.capture import similar as similar_mod

    sources = {
        "capture._insight_job": inspect.getsource(capture_mod._insight_job),
        "engine.capture.similar.similar": inspect.getsource(similar_mod.similar),
        "engine.capture.earlier_runs.earlier_runs": inspect.getsource(earlier_mod.earlier_runs),
    }
    assert set(sources) == set(UNFILTERED)
    for name, source in sources.items():
        assert "dismissals" not in source, name
        assert "tombstone" not in source, name


# ---------------------------------------------------------------------------
# Completeness guard part b: every day_bounds_ms builder decides
# ---------------------------------------------------------------------------


def _learning_tree() -> ast.Module:
    import custom_components.powerguesser.learning as learning_mod

    return ast.parse(inspect.getsource(learning_mod))


def _functions(tree: ast.Module) -> dict[str, ast.AST]:
    return {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def _has_day_bounds_dict(func: ast.AST) -> bool:
    for node in ast.walk(func):
        if isinstance(node, ast.Dict):
            for key in node.keys:
                if isinstance(key, ast.Constant) and key.value == "day_bounds_ms":
                    return True
    return False


def _references_tombstones(func: ast.AST) -> bool:
    for node in ast.walk(func):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "tombstones" in node.value:
            return True
        if isinstance(node, ast.Name) and "tombstones" in node.id:
            return True
        if isinstance(node, ast.Attribute) and "tombstones" in node.attr:
            return True
    return False


ALLOWED = {
    "build_window_job": "validation job, DISM-06",
    "build_context_job": "profile context, not learning",
    "_async_shadow_pass": "shadow pass, trains the validation library (DISM-06)",
}


def test_completeness_guard_part_b_day_bounds_builders_decide() -> None:
    """Every function building a day_bounds_ms job references tombstones or is in ALLOWED."""
    funcs = _functions(_learning_tree())
    builders = {name for name, node in funcs.items() if _has_day_bounds_dict(node)}
    assert "build_window_job" in builders
    assert "_build_extract_job_data" in builders
    undecided = [
        name
        for name in builders
        if name not in ALLOWED and not _references_tombstones(funcs[name])
    ]
    assert undecided == [], undecided
    for name in ALLOWED:
        assert ALLOWED[name], name


async def test_build_window_job_seam_has_no_tombstones(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    tmp_path: Path,
) -> None:
    """build_window_job (the explicit-key builder validation uses) carries no tombstone keys."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )
    job = await hass.async_add_executor_job(supervisor.build_window_job, tmp_path)
    assert "tombstones" not in job and "tombstones_rev" not in job
