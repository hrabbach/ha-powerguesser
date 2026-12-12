"""The share collector honours dismissals and never ships names (Phase 16, Plan 16-07).

SHARE-02: a run the user dismissed (Phase 13 tombstones) is absent from the
bundle's runs, histograms and ``n_runs``; a dismissed capture is absent from the
captured runs; a dismissed candidate is neither a Share row nor a signature
(T-16-19). D-10: with the LLM names opt-in ``share_entity_names`` turned on, the
downloaded bundle and the temporary job file still contain no device, candidate,
plug or capture name, and the bundle is byte-identical with the option off.
"""

from __future__ import annotations

import ast
import inspect
import textwrap
from datetime import timedelta
from pathlib import Path
import re
from typing import Any

from homeassistant.core import HomeAssistant
import homeassistant.util.dt as dt_util

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import CONF_SHARE_NAMES
from custom_components.powerguesser.engine.export.schema import validate_bundle
from custom_components.powerguesser.learning import LearningSupervisor
from custom_components.powerguesser.share import ShareManager
from tests.conftest import async_seed_consent
from tests.fixtures.learning.synth import ENTITY_KETTLE_SESSION
from tests.ha.share_helpers import (
    CAPTURE_LABEL,
    HOUR_MS,
    NAME_DEVICE,
    NAME_PROGRAM,
    NAME_SWITCHED,
    SIG_DEVICE,
    SIG_PROGRAM,
    SIG_SWITCHED,
    async_build_bundle,
    async_dismiss_capture,
    async_dismiss_run,
    async_setup_share,
    bundle_refs,
    capture_record,
    seed_distinct_runs,
    sig_runs,
    signature,
)

_ENTITY_ID = re.compile(r"[a-z_]+\.[a-z0-9_]+")


def _grid_total(hist: list[int] | None) -> int | None:
    return None if hist is None else sum(hist)


async def test_dismissed_run_absent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A dismissed run leaves the bundle's runs, n_runs and both histograms of its signature."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    starts = seed_distinct_runs(hass, entry)
    client = await hass_client()
    refs = bundle_refs(hub)
    ref = refs[SIG_SWITCHED]

    before = (await async_build_bundle(hass, entry, client))["bundle"]
    runs_before = sig_runs(before, ref)
    assert len(runs_before) == 6
    sig_before = signature(before, ref)
    assert sig_before["n_runs"] == 6
    assert _grid_total(sig_before["hour_hist"]) == 6
    assert _grid_total(sig_before["weekday_hist"]) == 6
    # Run i (newest first) lasts 100 + 10 * i seconds: the third oldest start is rank 3.
    dismissed_start = starts[SIG_SWITCHED][2]
    dismissed_dur = 100.0 + 10.0 * 3
    assert dismissed_dur in {r["dur_s"] for r in runs_before}

    await async_dismiss_run(hub, "candidate", SIG_SWITCHED, dismissed_start)
    await hass.async_block_till_done()

    built = await async_build_bundle(hass, entry, client)
    after = built["bundle"]
    assert validate_bundle(after) == []
    runs_after = sig_runs(after, ref)
    assert len(runs_after) == 5
    assert dismissed_dur not in {r["dur_s"] for r in runs_after}
    sig_after = signature(after, ref)
    assert sig_after["n_runs"] == 5
    assert _grid_total(sig_after["hour_hist"]) == 5
    assert _grid_total(sig_after["weekday_hist"]) == 5
    # The other targets are untouched.
    for other in (SIG_PROGRAM, SIG_DEVICE):
        assert len(sig_runs(after, refs[other])) == 6
        assert signature(after, refs[other])["n_runs"] == 6


async def test_dismissed_capture_absent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A dismissed capture is not a captured run of the bundle; the detected runs stay."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    starts = seed_distinct_runs(hass, entry)
    client = await hass_client()
    ref = bundle_refs(hub)[SIG_SWITCHED]
    # A second capture of the switched candidate, away from every detected run.
    capture_ms = starts[SIG_SWITCHED][0] + 2 * HOUR_MS
    hub.captures._records.append(capture_record("cap-share-2", "candidate", SIG_SWITCHED, capture_ms))

    before = (await async_build_bundle(hass, entry, client))["bundle"]
    runs_before = sig_runs(before, ref)
    captured_before = [r for r in runs_before if r["captured"]]
    assert len(captured_before) == 2, runs_before

    await async_dismiss_capture(hub, "cap-share-2", capture_ms, 180.0)
    await hass.async_block_till_done()

    after = (await async_build_bundle(hass, entry, client))["bundle"]
    assert validate_bundle(after) == []
    runs_after = sig_runs(after, ref)
    captured_after = [r for r in runs_after if r["captured"]]
    assert len(captured_after) == 1, runs_after
    # Only the dismissed capture's run left; every detected run is still there.
    assert len(runs_after) == len(runs_before) - 1
    assert len([r for r in runs_after if not r["captured"]]) == len(
        [r for r in runs_before if not r["captured"]]
    )


async def test_dismissed_candidate_absent(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A dismissed candidate is neither a Share row nor a signature; the counts agree."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    client = await hass_client()

    state = await hub.share.async_state_view()
    assert len(state["rows"]) == 3
    assert any(r["id"] == SIG_PROGRAM for r in state["rows"])

    await review_actions.async_dismiss_candidate(hub, SIG_PROGRAM)
    await hass.async_block_till_done()

    state = await hub.share.async_state_view()
    assert [r["id"] for r in state["rows"] if r["kind"] == "candidate"] == [SIG_SWITCHED]
    assert len(state["rows"]) == 2

    bundle = (await async_build_bundle(hass, entry, client))["bundle"]
    assert validate_bundle(bundle) == []
    assert len(bundle["signatures"]) == len(state["rows"]) == 2
    assert all(s["detector"] != "program" for s in bundle["signatures"])
    assert {r["sig"] for r in bundle["runs"]} <= {s["ref"] for s in bundle["signatures"]}


def _walk_strings(value: Any) -> list[str]:
    """Every string in a nested structure of dicts and lists."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _walk_strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _walk_strings(v)]
    return []


async def test_names_opt_in_does_not_leak(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """With share_entity_names on, no name reaches the bundle or the job file; the bundle does not change (D-10)."""
    entry, seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    client = await hass_client()
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None

    renamed_candidate = "Renamed Skillet Zeta"
    renamed_device = "Renamed Heater Omega"
    await review_actions.async_rename_candidate(hub, SIG_SWITCHED, renamed_candidate)
    await review_actions.async_rename_device(hass, entry, hub, uuid, renamed_device)
    # A plug session whose resolved target (the confirmed device) carries a label.
    review = hub.learning.review
    review._sessions.append(
        {
            "session_id": "sess-names",
            "plug_entity_id": ENTITY_KETTLE_SESSION,
            "target_kind": "device",
            "target_id": uuid,
            "start_ts": (dt_util.utcnow() - timedelta(days=1)).isoformat(),
            "end_ts": None,
            "planned_end_ts": None,
            "end_reason": None,
        }
    )
    await review._sessions_store.async_save({"sessions": review._sessions})
    await hub.async_rebuild()
    await hass.async_block_till_done()
    context = await hass.async_add_executor_job(hub.learning.build_context_job)
    assert [w for w in context["session_windows"] if w.get("label")], "the session window must be labelled"

    captured: list[str] = []
    original = LearningSupervisor._async_run_stage

    async def spying(self: LearningSupervisor, stage: str, job_path: Any) -> Any:
        captured.append(await hass.async_add_executor_job(Path(job_path).read_text, "utf-8"))
        return await original(self, stage, job_path)

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", spying)

    off = await async_build_bundle(hass, entry, client)
    assert entry.options.get(CONF_SHARE_NAMES, False) is False

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_SHARE_NAMES: True}
    )
    await async_seed_consent(hass, host="llm.test", names=True)
    await hass.async_block_till_done()
    assert entry.options[CONF_SHARE_NAMES] is True

    on = await async_build_bundle(hass, entry, client)
    assert len(captured) == 2
    assert on["build_id"] == off["build_id"], "the names option must not change a single byte"

    needles = set(seeded) | {
        renamed_candidate,
        renamed_device,
        NAME_SWITCHED,
        NAME_PROGRAM,
        NAME_DEVICE,
        CAPTURE_LABEL,
        ENTITY_KETTLE_SESSION,
        uuid,
        "sess-names",
    }
    needles |= set(hass.states.async_entity_ids())
    needles |= {s for s in _walk_strings(std_prefs) if _ENTITY_ID.fullmatch(s)}
    for label in (w.get("label") for w in context["session_windows"]):
        if label:
            needles.add(str(label))
    for needle in sorted(needles):
        assert needle not in on["text"], needle
        for job_text in captured:
            assert needle not in job_text, needle


def _code_without_docstring(func: Any) -> str:
    """The source of ``func`` as normalised code with its docstring removed."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(func)))
    node = tree.body[0]
    assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    if (
        node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
        and isinstance(node.body[0].value.value, str)
    ):
        node.body = node.body[1:]
    return ast.unparse(node)


def test_collector_reads_no_options_and_yields_per_row() -> None:
    """The collector takes the window consent as an argument, never reads entry.options, and yields per row.

    The per-row ``await asyncio.sleep(0)`` keeps the longest loop stretch of a build
    to one row's evidence read (SHARE-04); it is safe only because the consent was
    read once by ``async_start_build`` and is passed in (D-10, review L445).
    """
    collect = _code_without_docstring(ShareManager._async_collect)
    assert "options" not in collect
    assert "CONF_SHARE" not in collect
    assert "await asyncio.sleep(0)" in collect
    start = _code_without_docstring(ShareManager.async_start_build)
    registered = start.index("self._job = {'state': 'running'")
    first_collect = start.index("await self._async_collect")
    assert registered < first_collect, "the running job view is set before the collector's first await"
    assert "options" not in start.replace("self._input_tokens", "")
