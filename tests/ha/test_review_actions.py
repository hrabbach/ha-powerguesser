"""Typed-error tests of the shared review backend (D-14).

The four review actions moved into ``review_actions.py`` must raise the same
typed errors the options flow maps back to ``name_invalid`` / ``candidate_gone``,
and must keep the 0.2.0 exception behaviour exactly. The unchanged options net
(``test_review_flow.py``, ``test_device_confirm.py``, ``test_device_merge_retrain.py``,
``test_options_flow.py``) pins the end-to-end behaviour; these tests exercise the
backend in isolation, without an HA setup.
"""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from custom_components.powerguesser.engine.learning.worker import run_stage
from custom_components.powerguesser.learning import CandidateGone
from tests.fixtures.learning.fake_llm import kettle_proposal
from tests.fixtures.learning.synth import SynthSpec, build_buffer, utc_day_bounds


def _hub(
    *,
    visible: list[dict[str, Any]] | None = None,
    records: dict[str, dict[str, Any]] | None = None,
    validated: bool = True,
    record_decision: Any = None,
    confirm: Any = None,
    review: Any = None,
    decisions: dict[str, dict[str, Any]] | None = None,
    merge: Any = None,
) -> Any:
    """A minimal hub stub: a learning view and a devices view.

    ``display_name`` mirrors ``LearningSupervisor._display_name`` (decision name
    from a ``decisions`` dict, else the label, else "Unknown") and ``review``
    carries that same ``decisions`` dict, so ``candidate_token`` reads the same
    alias/name content the real supervisor would. ``_async_merge_candidates_into_device``
    is the learning merge helper the guarded device merge calls (Plan 14-01, D-07).
    """
    decisions = decisions if decisions is not None else {}

    def _display_name(candidate: dict[str, Any]) -> str:
        dec = decisions.get(str(candidate.get("signature_id") or ""))
        return (
            (dec.get("name") if dec else None)
            or candidate.get("label")
            or "Unknown"
        )

    learning = SimpleNamespace(
        visible_candidates=lambda: list(visible or []),
        candidates_validated=validated,
        candidates_created_at="2026-11-01T00:00:00+00:00",
        async_record_decision=record_decision or AsyncMock(),
        display_name=_display_name,
        _async_merge_candidates_into_device=merge or AsyncMock(),
        review=review
        or SimpleNamespace(
            async_record_confirm_override=AsyncMock(), decisions=decisions
        ),
    )
    devices = SimpleNamespace(
        record=lambda uuid: (records or {}).get(uuid),
        async_confirm=confirm or AsyncMock(),
    )
    return SimpleNamespace(learning=learning, devices=devices)


def test_candidate_gone_is_reexported() -> None:
    """The flow may import CandidateGone from either learning or review_actions."""
    assert review_actions.CandidateGone is CandidateGone


async def test_confirm_invalid_name_raises_invalid_name() -> None:
    """A rejected name raises InvalidName, never the raw normalise_name ValueError."""
    hub = _hub(visible=[{"signature_id": "sig-a"}])
    with pytest.raises(review_actions.InvalidName):
        await review_actions.async_confirm_candidate(hub, "sig-a", "   ")
    hub.devices.async_confirm.assert_not_called()


async def test_confirm_gone_raises_candidate_gone() -> None:
    """A candidate that left the visible set raises CandidateGone."""
    hub = _hub(visible=[])
    with pytest.raises(CandidateGone):
        await review_actions.async_confirm_candidate(hub, "sig-a", "Kettle")
    hub.devices.async_confirm.assert_not_called()


async def test_confirm_uses_the_preview_rule() -> None:
    """scores.validated wins; without it the record's validated flag decides."""
    seen: dict[str, Any] = {}

    async def _confirm(
        cand: Any, name: str, *, preview: bool, trained_at: str | None
    ) -> None:
        seen.update(preview=preview, name=name)

    hub = _hub(
        visible=[{"signature_id": "sig-a", "scores": {"validated": False}}],
        validated=True,
        confirm=_confirm,
    )
    await review_actions.async_confirm_candidate(hub, "sig-a", "  Kettle  ")
    assert seen["preview"] is True
    assert seen["name"] == "Kettle"


async def test_rename_device_without_subentry_raises_candidate_gone() -> None:
    """A device record whose config subentry is gone raises CandidateGone."""
    hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_update_subentry=Mock())
    )
    entry = SimpleNamespace(get_subentries_of_type=lambda kind: [])
    hub = _hub(records={"dev-1": {"subentry_id": "sub-1"}})
    with pytest.raises(CandidateGone):
        await review_actions.async_rename_device(
            hass, entry, hub, "dev-1", "Kettle"
        )
    hass.config_entries.async_update_subentry.assert_not_called()


async def test_rename_device_invalid_name_raises_invalid_name() -> None:
    """The device path validates the name first, before touching the subentry."""
    hass = SimpleNamespace(
        config_entries=SimpleNamespace(async_update_subentry=Mock())
    )
    entry = SimpleNamespace(get_subentries_of_type=lambda kind: [])
    hub = _hub(records={"dev-1": {"subentry_id": "sub-1"}})
    with pytest.raises(review_actions.InvalidName):
        await review_actions.async_rename_device(hass, entry, hub, "dev-1", "")
    hass.config_entries.async_update_subentry.assert_not_called()


async def test_merge_device_unknown_option_raises_invalid_source() -> None:
    """An unresolvable merge pick raises InvalidSource (the flow's candidate_gone)."""
    merge = AsyncMock()
    hub = _hub(
        records={
            "dev-1": {
                "signature_id": "sig-target",
                "status": "confirmed",
                "active_v": 1,
                "kind": "switched",
            }
        },
        merge=merge,
    )
    with pytest.raises(review_actions.InvalidSource):
        await review_actions.async_merge_device(
            hub, "dev-1", ["device_missing"], expect_v=1, source_expects={}
        )
    merge.assert_not_awaited()


async def test_merge_device_refuses_a_device_source() -> None:
    """A ``device_<uuid>`` source is no candidate: InvalidSource, nothing merged (D-07)."""
    merge = AsyncMock()
    hub = _hub(
        visible=[],
        records={
            "dev-1": {
                "signature_id": "sig-target",
                "status": "confirmed",
                "active_v": 1,
                "kind": "switched",
            },
            "dev-2": {
                "signature_id": "sig-other",
                "status": "confirmed",
                "active_v": 1,
                "kind": "switched",
            },
        },
        merge=merge,
    )
    with pytest.raises(review_actions.InvalidSource):
        await review_actions.async_merge_device(
            hub, "dev-1", ["device_dev-2"], expect_v=1, source_expects={}
        )
    merge.assert_not_awaited()


async def test_merge_device_stale_expect_v_raises_proposal_stale() -> None:
    """A target that moved off the shown active_v refuses the merge (D-10)."""
    merge = AsyncMock()
    hub = _hub(
        records={
            "dev-1": {
                "signature_id": "sig-target",
                "status": "confirmed",
                "active_v": 2,
                "kind": "switched",
            }
        },
        merge=merge,
    )
    with pytest.raises(review_actions.ProposalStale):
        await review_actions.async_merge_device(
            hub, "dev-1", [], expect_v=1, source_expects={}
        )
    merge.assert_not_awaited()


async def test_merge_device_program_target_raises_merge_unsupported() -> None:
    """A program device can never be a merge target (D-40)."""
    merge = AsyncMock()
    hub = _hub(
        records={
            "dev-1": {
                "signature_id": "sig-target",
                "status": "confirmed",
                "active_v": 1,
                "kind": "program",
            }
        },
        merge=merge,
    )
    with pytest.raises(review_actions.MergeUnsupported):
        await review_actions.async_merge_device(
            hub, "dev-1", [], expect_v=1, source_expects={}
        )
    merge.assert_not_awaited()


async def test_merge_candidate_value_error_propagates() -> None:
    """The candidate merge keeps 0.2.0 behaviour: a ValueError is not caught."""
    calls: list[tuple[str, str, Any]] = []

    async def _decision(
        action: str, sig: str, *, sources: Any = None, name: Any = None
    ) -> None:
        calls.append((action, sig, sources))
        raise ValueError("Sources required for merge")

    hub = _hub(
        visible=[{"signature_id": "sig-a"}, {"signature_id": "sig-b"}],
        record_decision=_decision,
    )
    with pytest.raises(ValueError):
        await review_actions.async_merge_candidate(hub, "sig-a", None)
    assert calls == [("merge", "sig-a", [])]


async def test_dismiss_records_decision() -> None:
    """Dismiss routes through the supervisor's decision record with the action."""
    calls: list[tuple[str, str]] = []

    async def _decision(
        action: str, sig: str, *, sources: Any = None, name: Any = None
    ) -> None:
        calls.append((action, sig))

    hub = _hub(record_decision=_decision)
    await review_actions.async_dismiss_candidate(hub, "sig-a")
    assert calls == [("dismiss", "sig-a")]


async def test_merge_candidate_normalises_a_bare_string() -> None:
    """A bare string source becomes a one-element list, exactly as the flow did."""
    calls: list[Any] = []

    async def _decision(
        action: str, sig: str, *, sources: Any = None, name: Any = None
    ) -> None:
        calls.append(sources)

    hub = _hub(visible=[{"signature_id": "sig-a"}], record_decision=_decision)
    await review_actions.async_merge_candidate(hub, "sig-a", "sig-b")
    assert calls == [["sig-b"]]


def test_gate_rule_and_wording_are_shared() -> None:
    """One gate rule and one wording: the form, the log and the exception agree.

    ``capture_gate`` is the single rule the backend refuses on and the form
    shows ``confirm_anyway`` on; ``captured_runs_phrase`` is the single place
    the singular/plural wording is built. The form-side equivalence
    (``confirm_anyway`` present exactly when ``capture_gate`` is not None) is
    exercised through the real options flow in
    ``tests/ha/test_capture_confirm_gate.py``.
    """

    def capture_preview(n: int) -> dict[str, Any]:
        return {
            "signature_id": "cap_x",
            "origin": "capture",
            "scores": {"validated": False, "n_examples": n},
        }

    assert review_actions.capture_gate(capture_preview(1)) == (1, 3)
    assert review_actions.capture_gate(capture_preview(2)) == (2, 3)
    assert review_actions.capture_gate(capture_preview(3)) is None
    learned = {"signature_id": "sig-a", "scores": {"validated": True, "n_examples": 1}}
    assert review_actions.capture_gate(learned) is None

    assert review_actions.captured_runs_phrase(1) == "1 captured run"
    assert review_actions.captured_runs_phrase(2) == "2 captured runs"
    assert review_actions.captured_runs_phrase(5) == "5 captured runs"

    err = review_actions.PreviewNeedsRuns(2, 3)
    assert err.n == 2
    assert err.required == 3
    assert review_actions.captured_runs_phrase(2) in str(err)


async def test_async_confirm_candidate_raises_preview_needs_runs() -> None:
    """A 2-run capture preview refuses without override and confirms with it."""
    cand = {
        "signature_id": "cap_x",
        "origin": "capture",
        "kind": "switched",
        "scores": {"validated": False, "n_examples": 2},
    }
    override_mock = AsyncMock()
    hub = _hub(
        visible=[cand],
        review=SimpleNamespace(async_record_confirm_override=override_mock),
    )

    with pytest.raises(review_actions.PreviewNeedsRuns) as err:
        await review_actions.async_confirm_candidate(hub, "cap_x", "Kettle")
    assert err.value.n == 2
    assert err.value.required == 3
    hub.devices.async_confirm.assert_not_called()
    override_mock.assert_not_awaited()

    await review_actions.async_confirm_candidate(hub, "cap_x", "Kettle", override=True)
    hub.devices.async_confirm.assert_awaited_once()
    override_mock.assert_awaited_once_with("cap_x", n_runs=2, required=3)


# ---------------------------------------------------------------------------
# D-10 stale-candidate guard: token stability/change, expect guards, atomic
# merge, one review lock. The token content is the owner decision of
# 2026-11-28 (D-10 kept literal).
# ---------------------------------------------------------------------------


def _learned_cand(sig_id: str = "sig-a", **over: Any) -> dict[str, Any]:
    """A fingerprint-readable learned candidate for token tests."""
    cand: dict[str, Any] = {
        "schema_version": 1,
        "signature_id": sig_id,
        "kind": "switched",
        "label": "Kettle",
        "category": "kettle",
        "extraction": {"grid_s": 30, "edge_threshold_w": 120.0},
        "states": [
            {
                "name": "pulse",
                "rise_w": {"lo": 1800.0, "p50": 2000.0, "hi": 2200.0},
                "fall_w": {"lo": -2200.0, "p50": -2000.0, "hi": -1800.0},
                "dur_s": {"lo": 120.0, "p50": 180.0, "hi": 240.0},
                "plateau_w": {"lo": 1800.0, "p50": 2000.0, "hi": 2200.0},
                "phase_share": None,
            }
        ],
        "session": None,
        "time_prior": {},
        "constraints": {},
        "provenance": {"device_ref": "d1", "cluster_ids": ["c01"]},
        "scores": {
            "train": {"share": 0.05, "n": 12},
            "val": None,
            "validated": False,
            "conflicts": 0,
        },
    }
    cand.update(over)
    return cand


def _capture_cand(n_examples: int = 2, **over: Any) -> dict[str, Any]:
    """A capture-origin preview candidate for token tests."""
    cand = _learned_cand(
        "cap_x",
        origin="capture",
        scores={
            "train": None,
            "val": None,
            "validated": False,
            "conflicts": 0,
            "n_examples": n_examples,
        },
    )
    cand.update(over)
    return cand


def test_token_stable() -> None:
    """A re-read, an evidence refresh and sub-rounding noise do not move the token."""
    cap = _capture_cand(2)
    hub = _hub(visible=[cap])
    cap["evidence"] = {"v": EVIDENCE_VERSION, "computed_at": "2026-11-28T00:00:00+00:00", "n_runs": 2}
    t1 = review_actions.candidate_token(hub, cap)
    assert len(t1) == review_actions.TOKEN_LEN

    # A repeated capture-preview read: a re-stamped computed_at gives the same token.
    reread = dict(cap)
    reread["evidence"] = {
        "v": EVIDENCE_VERSION,
        "computed_at": "2026-11-28T01:23:45+00:00",
        "n_runs": 2,
    }
    assert review_actions.candidate_token(hub, reread) == t1

    # The stored evidence flipping pending (absent) to ready: same token.
    pending = dict(cap)
    del pending["evidence"]
    assert review_actions.candidate_token(hub, pending) == t1

    # A learned share that moves within the 3-decimal rounding: same token.
    a = _learned_cand()
    hub2 = _hub(visible=[a])
    a["scores"]["train"]["share"] = 0.0501
    ta = review_actions.candidate_token(hub2, a)
    a["scores"]["train"]["share"] = 0.0504
    assert review_actions.candidate_token(hub2, a) == ta


def test_candidate_token_ignores_evidence_version() -> None:
    """D-08: the stale-candidate token is equal for v1, v2 and missing evidence."""
    cap = _capture_cand(2)
    hub = _hub(visible=[cap])
    cap["evidence"] = {"v": EVIDENCE_VERSION, "computed_at": "x", "n_runs": 2}
    t_v2 = review_actions.candidate_token(hub, cap)

    cap["evidence"] = {"v": 1, "computed_at": "x", "n_runs": 2}
    assert review_actions.candidate_token(hub, cap) == t_v2

    del cap["evidence"]
    assert review_actions.candidate_token(hub, cap) == t_v2


def test_token_changes() -> None:
    """Every hashed field moves the token: shares, counts, name, aliases, fingerprint, preview, examples."""
    a = _learned_cand()
    hub = _hub(visible=[a])
    base = review_actions.candidate_token(hub, a)

    # A share rewritten beyond the rounding.
    a["scores"]["train"]["share"] = 0.052
    assert review_actions.candidate_token(hub, a) != base
    a["scores"]["train"]["share"] = 0.05

    # A train run count change.
    a["scores"]["train"]["n"] = 13
    assert review_actions.candidate_token(hub, a) != base
    a["scores"]["train"]["n"] = 12

    # A rescore rewrites scores.val (share, then count).
    a["scores"]["val"] = {"share": 0.04, "n": 9}
    v1 = review_actions.candidate_token(hub, a)
    assert v1 != base
    a["scores"]["val"] = {"share": 0.045, "n": 9}
    assert review_actions.candidate_token(hub, a) != v1
    a["scores"]["val"] = {"share": 0.045, "n": 11}
    assert review_actions.candidate_token(hub, a) != v1
    del a["scores"]["val"]

    # The validation flipping preview to validated.
    a["scores"]["validated"] = True
    assert review_actions.candidate_token(hub, a) != base
    a["scores"]["validated"] = False

    # A different structural fingerprint.
    a["states"][0]["rise_w"]["p50"] = 2100.0
    assert review_actions.candidate_token(hub, a) != base
    a["states"][0]["rise_w"]["p50"] = 2000.0

    # A capture preview that gained a clean example.
    cap = _capture_cand(2)
    hub2 = _hub(visible=[cap])
    cbase = review_actions.candidate_token(hub2, cap)
    cap["scores"]["n_examples"] = 3
    assert review_actions.candidate_token(hub2, cap) != cbase

    # A rename (decision name) and a merged alias.
    decisions: dict[str, dict[str, Any]] = {}
    hub3 = _hub(visible=[a], decisions=decisions)
    nbase = review_actions.candidate_token(hub3, a)
    decisions["sig-a"] = {"name": "New"}
    assert review_actions.candidate_token(hub3, a) != nbase
    decisions["sig-a"] = {"name": "New", "aliases": ["sig-b"]}
    assert review_actions.candidate_token(hub3, a) != nbase


async def test_rename_expect_match_records() -> None:
    """A matching expect records the rename through the supervisor's decision."""
    a = _learned_cand()
    calls: list[tuple[str, str, Any]] = []

    async def _decision(action: str, sig: str, *, sources: Any = None, name: Any = None):
        calls.append((action, sig, name))

    hub = _hub(visible=[a], record_decision=_decision)
    tok = review_actions.candidate_token(hub, a)
    await review_actions.async_rename_candidate(hub, "sig-a", "New", expect=tok)
    assert calls == [("rename", "sig-a", "New")]


async def test_rename_stale_expect_refused() -> None:
    """A stale expect raises StaleCandidate and never awaits the decision."""
    a = _learned_cand()
    mock = AsyncMock()
    hub = _hub(visible=[a], record_decision=mock)
    with pytest.raises(review_actions.StaleCandidate):
        await review_actions.async_rename_candidate(
            hub, "sig-a", "New", expect="0" * review_actions.TOKEN_LEN
        )
    mock.assert_not_awaited()


async def test_dismiss_expect_missing_candidate_gone() -> None:
    """A dismiss token on an absent candidate raises CandidateGone and writes nothing."""
    mock = AsyncMock()
    hub = _hub(visible=[], record_decision=mock)
    with pytest.raises(CandidateGone):
        await review_actions.async_dismiss_candidate(
            hub, "sig-x", expect="a" * review_actions.TOKEN_LEN
        )
    mock.assert_not_awaited()
    # Without expect it keeps today's behaviour (delegates to the decision).
    await review_actions.async_dismiss_candidate(hub, "sig-x")
    mock.assert_awaited_once_with("dismiss", "sig-x")


async def test_confirm_stale_expect_refused_before_any_write() -> None:
    """A stale confirm token raises StaleCandidate before the gate, audit and device write."""
    a = _learned_cand()
    confirm = AsyncMock()
    decision = AsyncMock()
    hub = _hub(visible=[a], confirm=confirm, record_decision=decision)
    with pytest.raises(review_actions.StaleCandidate):
        await review_actions.async_confirm_candidate(
            hub, "sig-a", "Kettle", expect="0" * review_actions.TOKEN_LEN
        )
    confirm.assert_not_awaited()
    decision.assert_not_awaited()


async def test_merge_stale_source_refused() -> None:
    """One stale source refuses the whole merge before any write."""
    a = _learned_cand("sig-a")
    b = _learned_cand("sig-b")
    c = _learned_cand("sig-c")
    mock = AsyncMock()
    hub = _hub(visible=[a, b, c], record_decision=mock)
    tok_a = review_actions.candidate_token(hub, a)
    tok_b = review_actions.candidate_token(hub, b)
    with pytest.raises(review_actions.StaleCandidate):
        await review_actions.async_merge_candidate(
            hub,
            "sig-a",
            ["sig-b", "sig-c"],
            expect=tok_a,
            source_expects={
                "sig-b": tok_b,
                "sig-c": "f" * review_actions.TOKEN_LEN,
            },
        )
    mock.assert_not_awaited()


async def test_merge_expect_missing_source_gone() -> None:
    """A merge source absent from the visible list raises CandidateGone and writes nothing."""
    a = _learned_cand("sig-a")
    b = _learned_cand("sig-b")
    mock = AsyncMock()
    hub = _hub(visible=[a, b], record_decision=mock)
    tok_a = review_actions.candidate_token(hub, a)
    tok_b = review_actions.candidate_token(hub, b)
    with pytest.raises(CandidateGone):
        await review_actions.async_merge_candidate(
            hub,
            "sig-a",
            ["sig-b", "sig-x"],
            expect=tok_a,
            source_expects={
                "sig-b": tok_b,
                "sig-x": "a" * review_actions.TOKEN_LEN,
            },
        )
    mock.assert_not_awaited()


async def test_merge_expect_guard_reads_visible_once() -> None:
    """The guard reads visible_candidates() once per action, never cached (T-10-32).

    The stub async_record_decision never reads, so the count is the guard's own
    read only and excludes the supervisor's two reads (one before its write, one
    after it for pending_candidates) which this plan leaves unchanged.
    """
    cands = [_learned_cand(f"sig-{i}") for i in range(4)]
    reads = 0

    def _visible() -> list[dict[str, Any]]:
        nonlocal reads
        reads += 1
        return list(cands)

    hub = _hub(record_decision=AsyncMock())
    hub.learning.visible_candidates = _visible
    tokens = {
        c["signature_id"]: review_actions.candidate_token(hub, c) for c in cands
    }
    sources = ["sig-1", "sig-2", "sig-3"]
    expects = {s: tokens[s] for s in sources}
    await review_actions.async_merge_candidate(
        hub, "sig-0", sources, expect=tokens["sig-0"], source_expects=expects
    )
    assert reads == 1
    await review_actions.async_merge_candidate(
        hub, "sig-0", sources, expect=tokens["sig-0"], source_expects=expects
    )
    assert reads == 2


async def test_merge_lock_serializes_actions() -> None:
    """Two concurrent merges never interleave (one per-hub lock)."""
    a = _learned_cand("sig-a")
    b = _learned_cand("sig-b")
    c = _learned_cand("sig-c")
    order: list[str] = []

    async def _decision(action: str, sig: str, *, sources: Any = None, name: Any = None):
        order.append(f"enter:{sig}")
        await asyncio.sleep(0)
        order.append(f"exit:{sig}")

    hub = _hub(visible=[a, b, c], record_decision=_decision)
    await asyncio.gather(
        review_actions.async_merge_candidate(hub, "sig-a", ["sig-b"]),
        review_actions.async_merge_candidate(hub, "sig-b", ["sig-c"]),
    )
    assert order == ["enter:sig-a", "exit:sig-a", "enter:sig-b", "exit:sig-b"]


async def test_expect_rechecked_under_lock() -> None:
    """The token comparison happens inside the lock: the second of two stale renames refuses."""
    a = _learned_cand("sig-a")
    decisions: dict[str, dict[str, Any]] = {}
    writes = 0

    async def _decision(action: str, sig: str, *, sources: Any = None, name: Any = None):
        nonlocal writes
        await asyncio.sleep(0)
        writes += 1
        decisions[sig] = {"status": "named", "name": name}

    hub = _hub(visible=[a], record_decision=_decision, decisions=decisions)
    tok = review_actions.candidate_token(hub, a)
    results = await asyncio.gather(
        review_actions.async_rename_candidate(hub, "sig-a", "One", expect=tok),
        review_actions.async_rename_candidate(hub, "sig-a", "Two", expect=tok),
        return_exceptions=True,
    )
    assert sum(isinstance(r, review_actions.StaleCandidate) for r in results) == 1
    assert writes == 1


def _run_library(
    tmp_path: Path, buffer_path: Path, prior: list[dict[str, Any]], stage_name: str
) -> list[dict[str, Any]]:
    """Run extract then compile_score on a synth buffer, returning the library."""
    stage_dir = tmp_path / stage_name
    stage_dir.mkdir()
    end_ms = int(datetime(2026, 11, 23, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    all_bounds = utc_day_bounds(end_ms, 22)
    preview_bounds = all_bounds[:15]
    extract_job = {
        "buffer_path": str(buffer_path),
        "stage_dir": str(stage_dir),
        "grid_s": 30,
        "day_bounds_ms": preview_bounds,
        "first_weekday": datetime.fromtimestamp(
            preview_bounds[0] / 1000.0, tz=timezone.utc
        ).weekday(),
        "holdout_days": 0,
        "train_fraction": 0.7,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
        "metered_channels": [],
        "phase_channels": {},
    }
    extract_res = run_stage("extract", extract_job)
    proposal = kettle_proposal(extract_res["digest"])
    (stage_dir / "proposal_1.json").write_text(json.dumps(proposal), encoding="utf-8")
    compile_job = {
        "stage_dir": str(stage_dir),
        "run_id": stage_name,
        "round": 1,
        "model": "test-model",
        "proposal_path": str(stage_dir / "proposal_1.json"),
        "validated": False,
        "prior": prior,
        "decisions": {},
    }
    compile_res = run_stage("compile_score", compile_job)
    return json.loads(Path(compile_res["library"]).read_text(encoding="utf-8"))


def test_token_stable_across_identical_learning_rerun(tmp_path: Path) -> None:
    """A second extract+compile_score on identical records with the first library as prior
    gives every candidate that keeps its signature_id the same candidate_token (D-10)."""
    end_ms = int(datetime(2026, 11, 23, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    buffer_path = tmp_path / "buf.sqlite"
    build_buffer(
        buffer_path,
        SynthSpec(days=22, oven=True, washer=True, spikes=True, gaps=True),
        end_ms,
    )

    lib1 = _run_library(tmp_path, buffer_path, prior=[], stage_name="run1")
    assert lib1
    lib2 = _run_library(tmp_path, buffer_path, prior=lib1, stage_name="run2")
    assert lib2

    by_sig = {c["signature_id"]: c for c in lib1}
    hub = _hub()
    compared = 0
    for c2 in lib2:
        sig = c2["signature_id"]
        assert sig in by_sig, f"run 2 candidate {sig} is not in run 1"
        c1 = by_sig[sig]
        t1 = review_actions.candidate_token(hub, c1)
        t2 = review_actions.candidate_token(hub, c2)
        assert t2 == t1, (
            f"token drifted for {sig}: "
            f"{review_actions._token_payload(hub, c1)} != "
            f"{review_actions._token_payload(hub, c2)}"
        )
        compared += 1
    assert compared >= 1
