"""HA tests for the dismissal -> learning plumbing (Plan 13-07; DISM-02, DISM-06).

Plan 07 wires the dismissal Store into every non-shadow job (extract, refit,
rescore, evidence and the production compile) and into the evidence staleness /
merge rules, so a dismissal reaches the next learning run and stale evidence
recomputes without a loop. The shadow pass and every validation job stay
tombstone-free (DISM-06). The whole module opts into the real evidence refresh
with ``@pytest.mark.evidence_enabled`` where a stage must run.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import pytest

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from custom_components.powerguesser.learning import LearningSupervisor
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    mock_llm,
    proposal_responder,
)
from tests.fixtures.learning.synth import SynthSpec
from tests.ha.test_dismissals import _now_ms, _ready_evidence, _setup


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _recording_stage(
    hass: HomeAssistant,
    jobs: list[tuple[str, dict[str, Any]]],
    *,
    on_extract: Any = None,
) -> Any:
    """A fake _async_run_stage that records jobs and runs the real worker.

    ``on_extract`` (an async callable taking the extract job) runs after the
    extract stage completes, so a test can add a tombstone between the extract
    and the compile (the mid-run case).
    """
    from custom_components.powerguesser.engine.learning.worker import (
        run_stage_from_file,
        stage_outputs,
    )

    async def _stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        await asyncio.sleep(0)
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        jobs.append((stage, job))
        outputs = await hass.async_add_executor_job(
            lambda: stage_outputs(stage, run_stage_from_file(stage, job_path))
        )
        if on_extract is not None and stage == "extract":
            await on_extract(job)
        return {**outputs, "stats": {"wall_s": 0.0, "max_rss_kb": 0}}

    return _stage


async def _learning_env(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    *,
    days: int = 30,
) -> Any:
    """Set up the entry with a synthetic buffer, LLM seed and consent."""
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=days, washer=True))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


async def _drain(supervisor: LearningSupervisor, limit: int = 20) -> None:
    for _ in range(limit):
        task = supervisor.run_task
        if task is None:
            return
        await task
    raise AssertionError("run_task never cleared")


async def _run_production(
    hass: HomeAssistant,
    entry: Any,
    aioclient_mock: Any,
    jobs: list[tuple[str, dict[str, Any]]],
    monkeypatch: pytest.MonkeyPatch,
    *,
    on_extract: Any = None,
) -> LearningSupervisor:
    supervisor = entry.runtime_data.learning
    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _recording_stage(hass, jobs, on_extract=on_extract),
    )
    mock_llm(aioclient_mock, "http://llm.test/v1", proposal_responder(2))
    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await _drain(supervisor)
    return supervisor


# ---------------------------------------------------------------------------
# Job builders: extract, rescore (no LLM)
# ---------------------------------------------------------------------------


async def test_extract_job_carries_tombstones_and_revision(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    tmp_path: Path,
) -> None:
    """With two tombstones the non-shadow extract job and cache key carry both keys."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    now = _now_ms()
    await hub.dismissals.async_add({"start_ms": now, "dur_s": 600.0, "step_ms": 30_000})
    await hub.dismissals.async_add(
        {"start_ms": now - 3_600_000, "dur_s": 600.0, "step_ms": 30_000}
    )

    job, cache_key, _ = await hass.async_add_executor_job(
        supervisor._build_extract_job_data, tmp_path
    )
    assert job["tombstones"] == hub.dismissals.tombstones()
    assert job["tombstones_rev"] == hub.dismissals.revision()
    assert cache_key["tombstones_rev"] == hub.dismissals.revision()


async def test_extract_job_and_cache_key_have_no_tombstone_keys_without_dismissals(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    tmp_path: Path,
) -> None:
    """With no tombstones the job and cache key stay byte-identical (no new keys)."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    job, cache_key, _ = await hass.async_add_executor_job(
        supervisor._build_extract_job_data, tmp_path
    )
    assert "tombstones" not in job and "tombstones_rev" not in job
    assert "tombstones_rev" not in cache_key


async def test_shadow_extract_job_never_carries_tombstones(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    tmp_path: Path,
) -> None:
    """The shadow extract job (which trains the validation library) never carries tombstones."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )

    job, cache_key, _ = await hass.async_add_executor_job(
        lambda: supervisor._build_extract_job_data(tmp_path, shadow=True)
    )
    assert "tombstones" not in job and "tombstones_rev" not in job
    assert "tombstones_rev" not in cache_key


async def test_rescore_job_carries_tombstones(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The hand-built rescore job carries tombstones and the revision."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )

    jobs: list[tuple[str, dict[str, Any]]] = []

    async def _fake_stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        await asyncio.sleep(0)
        jobs.append((stage, json.loads(Path(job_path).read_text(encoding="utf-8"))))
        return {"S": 0.0, "conflict_share": 0.0, "per_signature": {}, "days": 1}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _fake_stage)
    await supervisor._async_run_rescore([0, 86_400_000])

    rescore_job = next(job for stage, job in jobs if stage == "rescore")
    assert rescore_job["tombstones"] == hub.dismissals.tombstones()
    assert rescore_job["tombstones_rev"] == hub.dismissals.revision()


# ---------------------------------------------------------------------------
# Production compile + shadow compile (full run, real worker)
# ---------------------------------------------------------------------------


async def test_compile_jobs_never_carry_tombstones_without_dismissals(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A tombstone-free run writes neither a production- nor a shadow-compile tombstones_rev."""
    entry = await _learning_env(hass, energy_manager, std_prefs)
    jobs: list[tuple[str, dict[str, Any]]] = []
    supervisor = await _run_production(
        hass, entry, aioclient_mock, jobs, monkeypatch
    )

    run_id = supervisor.coordinator.data["last_run"]["run_id"]
    production = [
        job
        for stage, job in jobs
        if stage == "compile_score" and job.get("run_id") == run_id
    ]
    assert production, jobs
    for job in production:
        assert "tombstones_rev" not in job

    shadow = [
        job
        for stage, job in jobs
        if stage == "compile_score" and str(job.get("run_id", "")).endswith("-shadow")
    ]
    assert shadow, (
        supervisor.coordinator.data["last_run"].get("shadow"),
        [(s, j.get("run_id")) for s, j in jobs],
    )
    for job in shadow:
        assert "tombstones_rev" not in job
        assert job.get("with_evidence") is False


async def test_mid_run_dismissal_leaves_compile_unstamped_and_evidence_stale(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dismissal landing during a run leaves the compile unstamped and the entries stale."""
    entry = await _learning_env(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    jobs: list[tuple[str, dict[str, Any]]] = []

    async def _dismiss_mid_extract(_job: dict[str, Any]) -> None:
        # The tombstone arrives after the extract job was built (its revision is
        # ""), so the compile this run writes carries no stamp.
        await hub.dismissals.async_add(
            {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
        )

    supervisor = await _run_production(
        hass, entry, aioclient_mock, jobs, monkeypatch, on_extract=_dismiss_mid_extract
    )

    rev = hub.dismissals.revision()
    assert rev, "the tombstone must be present"
    run_id = supervisor.coordinator.data["last_run"]["run_id"]
    production = [
        job
        for stage, job in jobs
        if stage == "compile_score" and job.get("run_id") == run_id
    ]
    assert production
    for job in production:
        # The extract ran with no tombstones, so the compile is stamped with "".
        assert "tombstones_rev" not in job

    # The stored entries are stale against the new revision, so an evidence job
    # would follow (the run's finally queues it via _async_maybe_evidence).
    for cand in supervisor.candidates:
        assert supervisor._evidence_needed(
            cand.get("evidence"), include_aged=False, rev=rev
        )


# ---------------------------------------------------------------------------
# Staleness predicate and device targets (pure)
# ---------------------------------------------------------------------------


def test_evidence_needed_revision_rule() -> None:
    """An entry stamped with another revision is needed; equal or upgrade is not."""
    base = {"v": EVIDENCE_VERSION, "source": "refresh"}
    assert LearningSupervisor._evidence_needed(
        {**base, "tombstones_rev": "abc"}, include_aged=False, rev="def"
    )
    assert not LearningSupervisor._evidence_needed(
        {**base, "tombstones_rev": "abc"}, include_aged=False, rev="abc"
    )
    # Upgrade: an unstamped entry with no tombstones is not needed.
    assert not LearningSupervisor._evidence_needed(base, include_aged=False, rev="")
    # An unstamped entry with a non-empty revision is stale.
    assert LearningSupervisor._evidence_needed(base, include_aged=False, rev="x")


async def test_device_evidence_targets_revision_change(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A device entry stamped with another revision is a target; a matching one is not."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    await async_confirm_candidate(hass, entry, "sig-a", "A")
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    sub = next(
        s for s in entry.get_subentries_of_type("device") if s.title == "A"
    )
    uuid = str(sub.data["device_uuid"])
    active_v = hub.devices.record(uuid)["active_v"]

    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )
    rev = hub.dismissals.revision()

    supervisor._device_evidence[uuid] = {
        "v": EVIDENCE_VERSION,
        "source": "refresh",
        "n_runs": 2,
        "active_v": active_v,
        "tombstones_rev": "old",
    }
    targets = supervisor._device_evidence_targets(include_aged=False)
    assert uuid in {str(t["uuid"]) for t in targets}

    supervisor._device_evidence[uuid]["tombstones_rev"] = rev
    assert uuid not in {
        str(t["uuid"])
        for t in supervisor._device_evidence_targets(include_aged=False)
    }


# ---------------------------------------------------------------------------
# Merge rule
# ---------------------------------------------------------------------------


async def test_merge_evidence_replaces_on_revision_change_even_when_zero_runs(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A differing revision forces a replace (even n_runs 0); a matching one keeps a good entry."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms(), "dur_s": 600.0, "step_ms": 30_000}
    )
    rev = hub.dismissals.revision()
    live = next(c for c in supervisor.candidates if c["signature_id"] == "sig-a")

    stale = {"v": EVIDENCE_VERSION, "source": "refresh", "n_runs": 4, "tombstones_rev": "old"}
    live["evidence"] = stale
    await supervisor._merge_evidence(
        {"sig-a": {"v": EVIDENCE_VERSION, "source": "refresh", "n_runs": 0}}, ()
    )
    assert live["evidence"]["n_runs"] == 0

    good = {"v": EVIDENCE_VERSION, "source": "refresh", "n_runs": 4, "tombstones_rev": rev}
    live["evidence"] = good
    await supervisor._merge_evidence(
        {"sig-a": {"v": EVIDENCE_VERSION, "source": "refresh", "n_runs": 0}}, ()
    )
    assert live["evidence"] is good

    # Upgrade (no tombstones): an unstamped good entry keeps its runs.
    for record in list(hub.dismissals.records()):
        await hub.dismissals.async_remove(str(record["id"]))
    upgraded = {"v": EVIDENCE_VERSION, "source": "refresh", "n_runs": 4}
    live["evidence"] = upgraded
    await supervisor._merge_evidence(
        {"sig-a": {"v": EVIDENCE_VERSION, "source": "refresh", "n_runs": 0}}, ()
    )
    assert live["evidence"] is upgraded


# ---------------------------------------------------------------------------
# The recomputing read-model flag
# ---------------------------------------------------------------------------


async def test_recomputing_flag_reflects_stamp(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """recomputing is true for a stale stamp, false for a current one, absent for no evidence."""
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs,
        [make_switched_candidate("sig-a", "A")],
    )
    hub = entry.runtime_data
    await hub.dismissals.async_add(
        {"start_ms": _now_ms() - 999_999_999, "dur_s": 600.0, "step_ms": 30_000}
    )
    live = next(
        c for c in hub.learning.candidates if c["signature_id"] == "sig-a"
    )
    live["evidence"] = _ready_evidence([_now_ms()])

    evidence, state = review_actions.evidence_view(hub, cand=live)
    assert state == "ready"
    assert evidence["recomputing"] is True

    live["evidence"] = {
        **_ready_evidence([_now_ms()]),
        "tombstones_rev": hub.dismissals.revision(),
    }
    evidence, _state = review_actions.evidence_view(hub, cand=live)
    assert evidence["recomputing"] is False

    live.pop("evidence", None)
    evidence, state = review_actions.evidence_view(hub, cand=live)
    assert state == "pending"
    assert evidence is None


# ---------------------------------------------------------------------------
# evidence_enabled: refresh trigger, loop termination, provenance
# ---------------------------------------------------------------------------


def _stored_occurrences(supervisor: LearningSupervisor, sig: str) -> list[dict[str, Any]]:
    """The current stored occurrences of a candidate- or device-keyed target."""
    if sig.startswith("device:"):
        stored = supervisor._device_evidence.get(sig.split(":", 1)[1])
    else:
        stored = next(
            (
                c.get("evidence")
                for c in supervisor.candidates
                if str(c.get("signature_id")) == sig
            ),
            None,
        )
    if isinstance(stored, dict):
        return [dict(occ) for occ in (stored.get("occurrences") or [])]
    return []


def _fake_evidence_stage(
    hass: HomeAssistant,
    calls: dict[str, int],
    computed: dict[str, Any],
    runs: dict[str, list[dict[str, Any]]] | None = None,
) -> Any:
    """A fake evidence stage: stamps the job's revision and excludes tombstone-matched runs.

    ``runs`` overrides the occurrences the fake reports per signature (used when
    the stored entry's occurrences differ from the real re-learned set, e.g. the
    loop-termination and provenance cases).
    """
    runs = runs or {}

    async def _stage(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        await asyncio.sleep(0)
        if stage != "evidence":
            return {}
        calls["n"] += 1
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        rev = job.get("tombstones_rev", "")
        tombstones = job.get("tombstones") or []
        tomb_starts = {
            int(t["start_ms"]) for t in tombstones if t.get("start_ms") is not None
        }
        result: dict[str, Any] = {}
        for cand_job in job["candidates"]:
            sig = str(cand_job["signature_id"])
            occs = runs.get(sig)
            if occs is None:
                occs = _stored_occurrences(self, sig)
            kept = [o for o in occs if int(o["start_ms"]) not in tomb_starts]
            entry: dict[str, Any] = {
                "v": EVIDENCE_VERSION,
                "source": "refresh",
                "n_runs": len(kept),
                "computed_at": dt_util.utcnow().isoformat(),
                "occurrences": [
                    {
                        "start_ms": int(o["start_ms"]),
                        "dur_s": o.get("dur_s", 600.0),
                        "step_w": o.get("step_w", 2000.0),
                        "energy_wh": o.get("energy_wh", 60.0),
                    }
                    for o in kept
                ],
                "window": {"observed_days": 3, "n_days": 3},
            }
            if tombstones:
                entry["excluded_ids"] = [str(t.get("id")) for t in tombstones]
            if rev:
                entry["tombstones_rev"] = rev
            result[sig] = entry
        computed["last"] = result
        path = Path(job["stage_dir"]) / "evidence.json"
        path.write_text(json.dumps(result), encoding="utf-8")
        return {"result": str(path)}

    return _stage


@pytest.mark.evidence_enabled
async def test_loop_terminates_after_the_last_restore(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A 1-run target: dismiss -> one stamped recompute; restore -> exactly one more; then stop."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand]
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    live = next(c for c in supervisor.candidates if c["signature_id"] == "sig-a")
    start = _now_ms()
    live["evidence"] = _ready_evidence([start])

    calls = {"n": 0}
    computed: dict[str, Any] = {}
    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _fake_evidence_stage(
            hass, calls, computed, runs={"sig-a": [{"start_ms": start, "dur_s": 600.0}]}
        ),
    )

    # Dismiss the only run: the stale entry triggers one recompute that stamps rev.
    answer = await review_actions.async_dismiss_occurrence(
        hub, "candidate", "sig-a", start
    )
    tombstone_id = answer["id"]
    await _drain(supervisor)
    assert calls["n"] == 1
    assert live["evidence"]["tombstones_rev"] == hub.dismissals.revision()
    assert live["evidence"]["n_runs"] == 0
    # No further recompute loops.
    assert supervisor.run_task is None

    # Restore the run: the stamped entry is now stale -> exactly one more recompute.
    await review_actions.async_restore_occurrence(hub, tombstone_id)
    await _drain(supervisor)
    assert calls["n"] == 2
    assert "tombstones_rev" not in live["evidence"]
    assert live["evidence"]["n_runs"] == 1
    assert supervisor.run_task is None


@pytest.mark.evidence_enabled
async def test_dismissal_calls_maybe_evidence_and_defers_while_busy(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dismissal triggers the refresh hook; the hook defers while another job holds the slot."""
    cand = make_switched_candidate("sig-a", "A")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand]
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    live = next(c for c in supervisor.candidates if c["signature_id"] == "sig-a")
    start = _now_ms()
    live["evidence"] = _ready_evidence([start])

    calls = {"n": 0}
    computed: dict[str, Any] = {}
    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _fake_evidence_stage(
            hass, calls, computed, runs={"sig-a": [{"start_ms": start, "dur_s": 600.0}]}
        ),
    )

    # Hold the single-flight slot: the dismissal's hook must defer, not start.
    release = asyncio.Event()

    async def _hold() -> None:
        await release.wait()

    task = entry.async_create_background_task(hass, _hold(), "test_hold")
    supervisor.run_task = task
    answer = await review_actions.async_dismiss_occurrence(
        hub, "candidate", "sig-a", start
    )
    assert calls["n"] == 0
    assert supervisor.run_task is task
    release.set()
    await task
    supervisor.run_task = None

    # The next natural trigger (a direct hook call) starts the deferred refresh.
    await supervisor._async_maybe_evidence()
    await _drain(supervisor)
    assert calls["n"] == 1
    assert live["evidence"]["tombstones_rev"] == hub.dismissals.revision()
    assert answer["id"]


@pytest.mark.evidence_enabled
async def test_post_recompute_provenance_survives_on_another_target(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After the stamped recompute: the other target's read model keeps the run and its provenance."""
    cand_a = make_switched_candidate("sig-a", "A")
    cand_b = make_switched_candidate("sig-b", "B")
    entry = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand_a, cand_b]
    )
    supervisor = entry.runtime_data.learning
    hub = entry.runtime_data
    live_a = next(c for c in supervisor.candidates if c["signature_id"] == "sig-a")
    start = _now_ms()
    neighbour = start + 30_000
    live_a["evidence"] = _ready_evidence([start])

    # Confirm B as a device; A stays a candidate. B holds R and a neighbour N.
    await async_confirm_candidate(hass, entry, "sig-b", "B")
    sub = next(s for s in entry.get_subentries_of_type("device") if s.title == "B")
    uuid = str(sub.data["device_uuid"])
    active_v = hub.devices.record(uuid)["active_v"]
    supervisor._device_evidence[uuid] = {
        "v": EVIDENCE_VERSION,
        "source": "refresh",
        "n_runs": 2,
        "active_v": active_v,
        "occurrences": [
            {"start_ms": neighbour, "dur_s": 600.0, "step_w": 2000.0, "energy_wh": 60.0},
            {"start_ms": start, "dur_s": 600.0, "step_w": 2000.0, "energy_wh": 60.0},
        ],
        "window": {"observed_days": 3, "n_days": 3},
    }

    calls = {"n": 0}
    computed: dict[str, Any] = {}
    monkeypatch.setattr(
        LearningSupervisor,
        "_async_run_stage",
        _fake_evidence_stage(
            hass,
            calls,
            computed,
            runs={
                "sig-a": [{"start_ms": start, "dur_s": 600.0}],
                f"device:{uuid}": [
                    {"start_ms": neighbour, "dur_s": 600.0},
                    {"start_ms": start, "dur_s": 600.0},
                ],
            },
        ),
    )

    # Dismiss R from candidate A: it is excluded for every target (D-04).
    answer = await review_actions.async_dismiss_occurrence(hub, "candidate", "sig-a", start)
    await _drain(supervisor)
    assert answer["id"]

    # B's read model lists R as dismissed (owner state other, A), excluded_n 1.
    from custom_components.powerguesser.panel_views import device_detail

    rows = review_actions.dismissed_for(hub, dev_uuid=uuid)
    assert len(rows) == 1
    assert rows[0]["start_ms"] == start
    assert rows[0]["owner"]["state"] == "other"
    detail = device_detail(hub, uuid)
    assert detail["validation"]["excluded_n"] == 1

    # The neighbour one step later stays in the device's occurrences.
    evidence, state = review_actions.evidence_view(hub, dev_uuid=uuid)
    assert state == "ready"
    starts = {occ["start_ms"] for occ in evidence["occurrences"]}
    assert neighbour in starts
