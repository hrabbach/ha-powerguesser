"""Builder rules of schema v1 (plan 16-06): time, traces, precision, marginals, content.

Pins the time rules (D-01 per-run hour, D-02 relative traces), the histogram
marginals (D-03), the three precisions (OQ7, OQ10), the empty and pending
targets (E3) and that the structural fingerprint reaches the bundle (OQ7).
"""

from copy import deepcopy
from datetime import datetime, timezone
import json
import math
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from custom_components.powerguesser.engine.export import bundle as bundle_module
from custom_components.powerguesser.engine.export import schema
from custom_components.powerguesser.engine.export.bundle import build_bundle
from custom_components.powerguesser.engine.learning.artefact import Box, SignatureArtefact, State
from custom_components.powerguesser.engine.learning.evidence import _heat
from custom_components.powerguesser.engine.reader import gross_bounds, open_readonly
from tests.engine.export.bundle_fixtures import (
    DAY_MS,
    END_MS,
    HOUR_MS,
    box,
    candidate_target,
    heat_grid,
    make_job,
    pending_evidence,
    program_target,
    seed_canaries,
    state,
    validation_report,
)

INSIDE_MS = END_MS - 2 * DAY_MS  # two days before the buffer's end: inside the 4-day buffer


def _bundle(job: dict[str, Any]) -> dict[str, Any]:
    raw, _sections, refused = build_bundle(job)
    assert refused is None
    bundle = json.loads(raw)
    assert schema.validate_bundle(bundle) == []
    return bundle


def _first_gross_ms(job: dict[str, Any]) -> int:
    conn = open_readonly(job["context"]["buffer_path"])
    try:
        bounds = gross_bounds(conn)
    finally:
        conn.close()
    assert bounds is not None
    return bounds[0]


def _utc_ms(*args: int) -> int:
    return int(datetime(*args, tzinfo=timezone.utc).timestamp() * 1000)


# -- D-01: the per-run hour ---------------------------------------------------------


def test_run_hour_dst(tmp_path: Path) -> None:
    """Runs around the Berlin DST nights bucket by wall-clock hour exactly as the heat map does."""
    zone = "Europe/Berlin"
    starts = [
        _utc_ms(2026, 3, 29, 0, 30),  # 01:30 CET
        _utc_ms(2026, 3, 29, 1, 30),  # 03:30 CEST (02:xx does not exist)
        _utc_ms(2026, 10, 25, 0, 30),  # 02:30 CEST
        _utc_ms(2026, 10, 25, 1, 30),  # 02:30 CET (the repeated hour)
        _utc_ms(2026, 10, 25, 2, 30),  # 03:30 CET
    ]
    target = candidate_target(starts)
    job = make_job(tmp_path, targets=[target], with_buffer=False, validation=None, tz_name=zone)

    runs = _bundle(job)["runs"]

    expected = []
    for start in starts:
        counts = _heat([start], zone)["counts"]
        (hour,) = [h for row in counts for h, n in enumerate(row) if n]
        expected.append(hour)
    assert sorted(r["hour"] for r in runs) == sorted(expected) == [1, 2, 2, 3, 3]


@pytest.mark.parametrize("zone", ["Not/AZone", "", None])
def test_run_hour_unusable_zone_is_null(tmp_path: Path, zone: str | None) -> None:
    """An unusable zone gives hour null, never 0 and never a UTC fallback."""
    target = candidate_target([INSIDE_MS + 3 * HOUR_MS, INSIDE_MS + 20 * HOUR_MS])
    job = make_job(tmp_path, targets=[target], with_buffer=False, validation=None, tz_name=zone)

    runs = _bundle(job)["runs"]

    assert [r["hour"] for r in runs] == [None, None]


# -- D-02: traces are relative and capped -------------------------------------------


def test_trace_relative_and_capped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Traces carry step_ms, k and w only; 25 runs per signature; aged and failing reads give null."""
    starts = [END_MS - 3 * DAY_MS + i * HOUR_MS for i in range(30)]
    job = make_job(tmp_path, targets=[candidate_target(starts)], validation=None)
    first_ms = _first_gross_ms(job)

    runs = _bundle(job)["runs"]
    assert len(runs) == schema.RUNS_PER_SIGNATURE == 25
    for run in runs:
        assert run["trace"] is not None
        assert set(run["trace"]) == {"step_ms", "k", "w"}
        assert run["trace"]["step_ms"] == 30_000
        assert all(v is None or (isinstance(v, int) and abs(v) < 100_000) for v in run["trace"]["w"])

    # an occurrence whose window ends at or before the first gross sample is aged: null
    aged = candidate_target([first_ms - 3 * HOUR_MS, first_ms - 5 * 60_000])
    aged_runs = _bundle({**job, "targets": [aged]})["runs"]
    assert [r["trace"] for r in aged_runs] == [None, None]

    # a window that starts before but ends after the first sample keeps a trace,
    # with nulls for the steps the buffer does not cover
    partial = candidate_target([first_ms - 600_000])
    partial["evidence"]["occurrences"][0]["dur_s"] = 1800.0
    (run,) = _bundle({**job, "targets": [partial]})["runs"]
    trace = run["trace"]
    assert trace is not None and trace["k"] == 1
    assert trace["w"][0] is None
    assert any(v is not None for v in trace["w"])

    # a failing read is a null trace for that run, never a failed build
    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(bundle_module, "read_trace", _boom)
    failing = _bundle(job)["runs"]
    assert len(failing) == 25
    assert all(r["trace"] is None for r in failing)


# -- OQ10 / OQ7: precision -----------------------------------------------------------


def _floats(value: Any, path: str = "") -> list[tuple[str, float]]:
    if isinstance(value, float):
        return [(path, value)]
    if isinstance(value, dict):
        return [f for k, v in value.items() for f in _floats(v, f"{path}.{k}" if path else k)]
    if isinstance(value, list):
        return [f for v in value for f in _floats(v, path + "[]")]
    return []


def test_validation_precision(tmp_path: Path) -> None:
    """OQ10: the four ratios keep 4 decimals, phase_share 2, every other float 1."""
    report = validation_report()
    report["devices"][0]["mae_w"] = 40.06
    job = make_job(tmp_path, validation=report)

    bundle = _bundle(job)
    validation = bundle["validation"]

    device = validation["devices"][0]
    assert device["nde"] == 0.1423
    assert device["baseline_nde"] == 0.1489
    assert device["energy_error_pct"] == 12.3
    assert device["mae_w"] == 40.1
    session = validation["sessions"][0]
    assert session["nde"] == 0.0712
    klass = validation["classes"][0]
    assert klass["median_nde"] == 0.1234
    assert klass["median_baseline_nde"] == 0.2345
    assert klass["median_error_pct"] == 12.3

    ratios = {"nde", "baseline_nde", "median_nde", "median_baseline_nde"}
    for path, number in _floats(bundle):
        if path.rsplit(".", 1)[-1] in ratios:
            assert round(number, 4) == number, path
        elif ".phase_share." in path:
            assert round(number, 2) == number, path
        else:
            assert round(number, 1) == number, path


# -- D-03: the marginals ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("n_runs", "cells", "expect"),
    [
        (4, {(0, 8): 4}, False),  # below five runs
        (6, {(0, 8): 4, (0, 9): 2}, True),
        (6, {(0, 8): 5}, False),  # the counts sum to 5, not 6
        (6, None, False),  # no heat
    ],
)
def test_marginals(
    tmp_path: Path, n_runs: int, cells: dict[tuple[int, int], int] | None, expect: bool
) -> None:
    """Both histograms need 5+ runs and heat that adds up to n_runs; row 0 is Monday."""
    target = candidate_target([INSIDE_MS + HOUR_MS])
    target["evidence"]["n_runs"] = n_runs
    target["evidence"]["heat_counts"] = None if cells is None else heat_grid(cells)

    sig = _bundle(make_job(tmp_path, targets=[target], validation=None, with_buffer=False))["signatures"][0]

    if expect:
        assert sum(sig["hour_hist"]) == n_runs and sum(sig["weekday_hist"]) == n_runs
        assert sig["hour_hist"][8] == 4 and sig["hour_hist"][9] == 2
        assert sig["weekday_hist"] == [6, 0, 0, 0, 0, 0, 0]  # index 0 is Monday
    else:
        assert sig["hour_hist"] is None and sig["weekday_hist"] is None
    assert sig["n_runs"] == n_runs


def test_captured_runs(tmp_path: Path) -> None:
    """A captured run is a run with captured true and changes neither n_runs nor the histograms."""
    starts = [INSIDE_MS + i * HOUR_MS for i in range(1, 7)]
    plain = make_job(
        tmp_path, targets=[candidate_target(starts)], validation=None, with_buffer=False
    )
    captured = {
        **plain,
        "targets": [candidate_target(starts, captured_starts=(INSIDE_MS + 9 * HOUR_MS,))],
    }

    without, with_captured = _bundle(plain), _bundle(captured)

    assert with_captured["signatures"] == without["signatures"]
    assert with_captured["signatures"][0]["n_runs"] == 6
    assert sum(with_captured["signatures"][0]["hour_hist"]) == 6
    assert len(without["runs"]) == 6 and len(with_captured["runs"]) == 7
    assert [r["captured"] for r in without["runs"]].count(True) == 0
    assert [r["captured"] for r in with_captured["runs"]].count(True) == 1


# -- E3: empty and pending ---------------------------------------------------------------


@pytest.mark.parametrize("evidence_state", ["pending", "failed"])
def test_pending_and_empty(tmp_path: Path, evidence_state: str) -> None:
    """A target without ready evidence is a signature with null counts and no runs."""
    target = candidate_target([INSIDE_MS + HOUR_MS])
    target["evidence"] = pending_evidence(evidence_state)
    job = make_job(tmp_path, targets=[target], validation=None, with_buffer=False)

    raw, sections, refused = build_bundle(job)
    bundle = json.loads(raw)

    assert refused is None
    (sig,) = bundle["signatures"]
    assert sig["evidence"] == evidence_state
    assert sig["n_runs"] is None
    assert sig["hour_hist"] is None and sig["weekday_hist"] is None
    assert sig["profile"] is None
    assert bundle["runs"] == []
    # no validation report: null in the bundle and a section of count 0 (null is 4 bytes)
    assert bundle["validation"] is None
    assert {"id": "validation", "bytes": 4, "n": 0} in sections
    assert schema.validate_bundle(bundle) == []


def test_empty_profile_is_refused(tmp_path: Path) -> None:
    """No target: refused empty_profile, no bytes and no sections."""
    raw, sections, refused = build_bundle(make_job(tmp_path, targets=[], with_buffer=False))

    assert (raw, sections, refused) == (b"", [], "empty_profile")


def test_single_run_signature_has_no_histograms(tmp_path: Path) -> None:
    """A signature with one run has both histograms null."""
    target = candidate_target([INSIDE_MS + HOUR_MS], heat_counts=heat_grid({(0, 8): 1}))

    sig = _bundle(make_job(tmp_path, targets=[target], validation=None, with_buffer=False))["signatures"][0]

    assert sig["n_runs"] == 1
    assert sig["hour_hist"] is None and sig["weekday_hist"] is None


def test_no_per_run_phase_or_extra_run_field(tmp_path: Path) -> None:
    """A run carries exactly its seven keys; a per-run phase never appears."""
    bundle = _bundle(make_job(tmp_path, canaries=True))

    assert bundle["runs"]
    for run in bundle["runs"]:
        assert set(run) == {"sig", "hour", "dur_s", "step_w", "energy_wh", "captured", "trace"}


# -- OQ7: the structural fingerprint ---------------------------------------------------


_PHASE_SHARE = {"l1": (0.123, 0.987), "l2": (0.0, 0.05), "l3": (0.0, 0.04)}


def _artefact(kind: str) -> SignatureArtefact:
    stage_one = {
        "level_w": box(1900.0, 2000.0, 2100.0),
        "entry_w": box(1800.0, 2000.0, 2200.0),
        "dur_s": box(600.0, 900.0, 1200.0),
        "optional": False,
    }
    stage_two = {
        "level_w": box(100.0, 150.0, 200.0),
        "entry_w": box(-1900.0, -1850.0, -1800.0),
        "dur_s": box(300.0, 600.0, 900.0),
        "optional": True,
    }
    session = (
        {
            "energy_wh": box(400.0, 500.0, 600.0),
            "dur_s": box(3000.0, 3600.0, 4200.0),
            "n_segments": box(3.0, 4.0, 5.0),
            "stages": [stage_one, stage_two],
            "terminal": {"fall_w": box(-210.0, -150.0, -100.0)},
        }
        if kind == "program"
        else None
    )
    return SignatureArtefact(
        schema_version=1,
        signature_id="canary-sig-0001",
        kind=kind,
        label="Canary Model Label",
        category="washer" if kind == "program" else "kettle",
        extraction={},
        states=(
            State(
                name="canary-state-name",
                rise_w=Box(1800.0, 2000.0, 2200.0),
                fall_w=Box(-2200.0, -2000.0, -1800.0),
                dur_s=Box(120.0, 180.0, 300.0),
                plateau_w=Box(1800.0, 2000.0, 2200.0),
                phase_share=dict(_PHASE_SHARE),
            ),
        ),
        session=session,
        time_prior={},
        constraints={},
        provenance={},
        scores={},
    )


def _target_of(art: SignatureArtefact) -> dict[str, Any]:
    """The job target the HA collector writes for an artefact (share._collect_target)."""
    fp = art.fingerprint()
    session = art.session
    target = (
        program_target([INSIDE_MS + HOUR_MS])
        if art.kind == "program"
        else candidate_target([INSIDE_MS + HOUR_MS])
    )
    target["states"] = deepcopy(fp["states"])
    if session is not None:
        target["session"] = {
            "energy_wh": session["energy_wh"],
            "dur_s": session["dur_s"],
            "n_segments": session["n_segments"],
            "stages": session["stages"],
            "terminal_fall_w": session["terminal"]["fall_w"],
        }
    return target


@pytest.mark.parametrize("kind", ["switched", "program"])
def test_fingerprint_content(tmp_path: Path, kind: str) -> None:
    """Every key of SignatureArtefact.fingerprint() reaches the bundle (OQ7)."""
    art = _artefact(kind)
    fp = art.fingerprint()
    # the mapping below accounts for every fingerprint key; a new one fails here
    assert set(fp) <= {"kind", "states", "session_stages"}

    sig = _bundle(make_job(tmp_path, targets=[_target_of(art)], validation=None, with_buffer=False))["signatures"][0]

    assert sig["detector"] == fp["kind"]
    assert len(sig["states"]) == len(fp["states"])
    for got, want in zip(sig["states"], fp["states"], strict=True):
        assert set(got) == set(want)
        for name in ("rise_w", "fall_w", "dur_s", "plateau_w"):
            assert got[name] == want[name]
        assert got["phase_share"] == {
            "l1": {"lo": 0.12, "hi": 0.99},
            "l2": {"lo": 0.0, "hi": 0.05},
            "l3": {"lo": 0.0, "hi": 0.04},
        }
    if kind == "program":
        stages = sig["session"]["stages"]
        wanted = fp["session_stages"]
        assert len(stages) == len(wanted) == 2
        for got, want in zip(stages, wanted, strict=True):
            assert got["level_w"] == want["level_w"]
            assert got["dur_s"] == want["dur_s"]
        assert sig["session"]["terminal_fall_w"] == {"lo": -210.0, "p50": -150.0, "hi": -100.0}
    else:
        assert "session_stages" not in fp
        assert sig["session"] is None


@pytest.mark.parametrize(
    "phase_share",
    [
        None,
        {"l1": [0.1, 0.2], "l2": [0.1, 0.2]},  # l3 missing
        {"l1": [math.nan, 0.5], "l2": [0.1, 0.2], "l3": [0.1, 0.2]},  # non-finite bound
        {"l1": [0.1, math.inf], "l2": [0.1, 0.2], "l3": [0.1, 0.2]},
        {"l1": 0.5, "l2": 0.5, "l3": 0.5},  # a single number per phase
        {"l1": [0.1, 0.2, 0.3], "l2": [0.1, 0.2], "l3": [0.1, 0.2]},  # a triple
        "l1-l2-l3",  # not a map at all
    ],
)
def test_phase_share_malformed_ships_null(tmp_path: Path, phase_share: Any) -> None:
    """A phase_share that is not three finite pairs ships as null (OQ7)."""
    target = candidate_target([INSIDE_MS + HOUR_MS])
    target["states"] = [state(phase_share=phase_share)]

    sig = _bundle(make_job(tmp_path, targets=[target], validation=None, with_buffer=False))["signatures"][0]

    assert sig["states"][0]["phase_share"] is None


def test_unusable_state_is_dropped_not_shipped_partial(tmp_path: Path) -> None:
    """A state with an unusable box is dropped; nothing partial ships."""
    target = candidate_target([INSIDE_MS + HOUR_MS])
    broken = state()
    broken["rise_w"] = {"lo": 1.0, "p50": None, "hi": 3.0}
    target["states"] = [broken, state()]

    sig = _bundle(make_job(tmp_path, targets=[target], validation=None, with_buffer=False))["signatures"][0]

    assert len(sig["states"]) == 1


def test_seeded_job_still_builds_the_same_content(tmp_path: Path) -> None:
    """The canary job and the plain job yield the same signatures (the seeds are ignored)."""
    job = make_job(tmp_path, with_buffer=False)
    plain = _bundle(job)
    seeded_job = seed_canaries(job)
    seeded_job["tz_name"] = "UTC"
    seeded = _bundle(seeded_job)

    assert seeded["signatures"] == plain["signatures"]
    assert seeded["validation"] == plain["validation"]
