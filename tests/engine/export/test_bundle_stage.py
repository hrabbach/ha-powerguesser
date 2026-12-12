"""Engine half of the Phase 16 tracer: schema v1, the allow-list builder, the bundle stage.

In-process (the test_backfill_stage.py pattern): the job is built inline over a
synthetic buffer and ``worker.bundle`` runs without HA or a subprocess. Pins the
file the stage writes (its SHA-256 is the file's), that the bytes validate
against schema v1 and carry the structural fingerprint content (OQ7: per-state
phase_share and the program stage template with its terminal fall box), the
three frozen precisions (OQ10), the stage output contract and the refusals.
16-06 extends this file with the full stage contract.
"""

from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import pytest

from custom_components.powerguesser import learning
from custom_components.powerguesser.engine.export import schema
from custom_components.powerguesser.engine.export.bundle import (
    build_bundle,
    canonical,
    local_hour,
    pack,
)
from custom_components.powerguesser.engine.learning import worker
from tests.fixtures.learning.synth import SynthSpec, build_buffer

DAY_MS = 86_400_000
HOUR_MS = 3_600_000
# 2026-06-08T00:00:00Z (a UTC midnight) is the synth buffer's end.
END_MS = int(datetime(2026, 6, 8, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
CANDIDATE_ORDER = "0123456789abcdef"
DEVICE_ORDER = "fedcba9876543210"


def _box(lo: float, p50: float, hi: float) -> dict[str, float]:
    return {"lo": lo, "p50": p50, "hi": hi}


def _state(*, phase_share: dict[str, list[float]] | None = None) -> dict[str, Any]:
    return {
        "rise_w": _box(1800.04, 2000.0, 2200.0),
        "fall_w": _box(-2200.0, -2000.0, -1800.0),
        "dur_s": _box(120.0, 180.0, 300.0),
        "plateau_w": _box(1800.0, 2000.0, 2200.0),
        "phase_share": phase_share,
    }


def _grid(n_runs: int) -> list[list[int]]:
    """A 7 x 24 heat grid holding n_runs run starts in one cell."""
    counts = [[0] * 24 for _ in range(7)]
    counts[2][14] = n_runs
    return counts


def _evidence(
    n_runs: int | None,
    occurrences: list[dict[str, Any]],
    *,
    state: str = "ready",
    heat_counts: list[list[int]] | None = None,
) -> dict[str, Any]:
    return {
        "state": state,
        "n_runs": n_runs,
        "heat_counts": heat_counts,
        "profile": {
            "step_w": {"p10": 1900.04, "p50": 2000.0, "p90": 2100.0},
            "dur_s": {"p10": 120.0, "p50": 180.0, "p90": 240.0},
            "wh_per_run": 100.04,
            "wh_per_day": 250.0,
        },
        "phase": None,
        "occurrences": occurrences,
    }


def _occurrence(start_ms: int, *, captured: bool = False) -> dict[str, Any]:
    return {
        "start_ms": start_ms,
        "dur_s": 180.0,
        "step_w": 2000.04,
        "energy_wh": 100.06,
        "captured": captured,
    }


def _candidate_target(starts: list[int]) -> dict[str, Any]:
    return {
        "kind": "candidate",
        "order": CANDIDATE_ORDER,
        "detector": "switched",
        "category": "kettle",
        "category_source": "llm",
        "states": [_state()],
        "session": None,
        "evidence": _evidence(
            len(starts), [_occurrence(s) for s in starts], heat_counts=_grid(len(starts))
        ),
    }


def _program_target(starts: list[int]) -> dict[str, Any]:
    ps = {"l1": [0.5, 0.6], "l2": [0.1234, 0.2], "l3": [0.0, 0.0]}
    occurrences = [_occurrence(s, captured=(i == 0)) for i, s in enumerate(starts)]
    return {
        "kind": "device",
        "order": DEVICE_ORDER,
        "detector": "program",
        "category": "washer",
        "category_source": "user",
        "states": [_state(phase_share=ps)],
        "session": {
            "energy_wh": _box(400.0, 500.0, 600.0),
            "dur_s": _box(3000.0, 3600.0, 4200.0),
            "n_segments": _box(3.0, 4.0, 5.0),
            "stages": [
                {
                    "level_w": _box(1900.0, 2000.0, 2100.0),
                    "entry_w": _box(1800.0, 2000.0, 2200.0),
                    "dur_s": _box(600.0, 900.0, 1200.0),
                    "optional": False,
                },
                {
                    "level_w": _box(100.0, 150.0, 200.0),
                    "entry_w": _box(-1900.0, -1850.0, -1800.0),
                    "dur_s": _box(300.0, 600.0, 900.0),
                    "optional": True,
                },
            ],
            "terminal_fall_w": _box(-210.0, -150.0, -100.0),
        },
        "evidence": _evidence(6, occurrences, heat_counts=_grid(6)),
    }


def _context(buffer_path: Path) -> dict[str, Any]:
    return {
        "buffer_path": str(buffer_path),
        "grid_s": 30,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
        "metered_channels": [],
        "phase_channels": {},
        "session_windows": [],
    }


def _job(
    stage_dir: Path,
    targets: list[dict[str, Any]],
    *,
    context: dict[str, Any] | None = None,
    validation: dict[str, Any] | None = None,
    limit_bytes: int = 2 * 1024 * 1024,
) -> dict[str, Any]:
    return {
        "stage_dir": str(stage_dir),
        "context": context,
        "tz_name": "UTC",
        "limit_bytes": limit_bytes,
        "window": {"enabled": False},
        "targets": targets,
        "validation": validation,
    }


@pytest.fixture
def buffer_path(tmp_path: Path) -> Path:
    path = tmp_path / "buffer.sqlite"
    build_buffer(path, SynthSpec(days=4, kettle_plug=True, seed=7), END_MS)
    return path


def _bundle_of(job: dict[str, Any]) -> dict[str, Any]:
    raw, _sections, refused = build_bundle(job)
    assert refused is None
    return json.loads(raw)


def test_stage_bundle_writes_verified_file(tmp_path: Path, buffer_path: Path) -> None:
    """The stage writes <sha256>.json.gz whose bytes hash to the returned sha256."""
    inside = END_MS - 2 * DAY_MS
    before_buffer = END_MS - 5 * DAY_MS
    job = _job(
        tmp_path / "export",
        [
            _candidate_target([inside + HOUR_MS, inside + 3 * HOUR_MS, inside + 5 * HOUR_MS]),
            _program_target([inside + 7 * HOUR_MS, before_buffer]),
        ],
        context=_context(buffer_path),
    )

    result = worker.bundle(job)

    assert result["refused"] is None
    target = tmp_path / "export" / f"{result['sha256']}.json.gz"
    assert target.is_file()
    data = target.read_bytes()
    assert hashlib.sha256(data).hexdigest() == result["sha256"]
    assert result["total_bytes"] == len(data)
    raw = gzip.decompress(data)
    assert hashlib.sha256(raw).hexdigest() == result["content_sha256"]
    bundle = json.loads(raw)
    assert bundle["schema_version"] == 1
    assert schema.validate_bundle(bundle) == []
    assert set(bundle) == {"schema_version", "signatures", "runs", "validation", "window"}
    assert bundle["validation"] is None
    assert bundle["window"] is None

    sigs = bundle["signatures"]
    assert [s["ref"] for s in sigs] == ["s001", "s002"]
    assert [s["kind"] for s in sigs] == ["candidate", "device"]
    switched, program = sigs
    assert switched["detector"] == "switched"
    assert program["detector"] == "program"
    # the switched state without a phase_share carries null
    assert switched["states"][0]["phase_share"] is None
    # OQ7: the program state's phase_share ships as {lo, hi} at 2 decimals
    assert program["states"][0]["phase_share"] == {
        "l1": {"lo": 0.5, "hi": 0.6},
        "l2": {"lo": 0.12, "hi": 0.2},
        "l3": {"lo": 0.0, "hi": 0.0},
    }
    # the stage template (session_stages) and the terminal fall box ship
    stages = program["session"]["stages"]
    assert [set(st) for st in stages] == [
        {"level_w", "entry_w", "dur_s", "optional"}
    ] * 2
    assert stages[0]["level_w"] == {"lo": 1900.0, "p50": 2000.0, "hi": 2100.0}
    assert program["session"]["terminal_fall_w"] == {"lo": -210.0, "p50": -150.0, "hi": -100.0}
    assert switched["session"] is None
    # one decimal on boxes; watts in traces are ints
    assert switched["states"][0]["rise_w"]["lo"] == 1800.0
    assert switched["profile"]["wh_per_run"] == 100.0

    # five runs: three switched candidate runs, two program runs
    runs = bundle["runs"]
    assert len(runs) == 5
    assert {r["sig"] for r in runs} == {"s001", "s002"}
    aged = [r for r in runs if r["sig"] == "s002" and r["captured"] is False]
    assert len(aged) == 1 and aged[0]["trace"] is None  # ended before the first sample
    traced = [r for r in runs if r["trace"] is not None]
    assert len(traced) == 4
    for run in traced:
        assert set(run["trace"]) == {"step_ms", "k", "w"}
        assert run["trace"]["step_ms"] == 30_000
        assert run["trace"]["k"] >= 1
        assert all(w is None or isinstance(w, int) for w in run["trace"]["w"])
    assert all(r["hour"] in range(24) for r in runs)
    assert all(isinstance(r["step_w"], int) for r in runs)
    captured_runs = [r for r in runs if r["captured"]]
    assert len(captured_runs) == 1


def test_stage_bundle_ratio_precision(tmp_path: Path) -> None:
    """OQ10: the four validation ratios keep 4 decimals, other floats 1 decimal."""
    validation = {
        "status": "ok",
        "reason": None,
        "devices": [
            {
                "target": CANDIDATE_ORDER,
                "class": "switched_0.5_1.5kw_1_level",
                "n_events": 12,
                "energy_true_wh": 100.04,
                "energy_est_wh": 112.37,
                "energy_error_pct": 12.34,
                "nde": 0.1423,
                "mae_w": 55.55,
                "bias_pct": 3.33,
                "baseline_energy_error_pct": 40.04,
                "baseline_nde": 0.1489,
                "usable_holdout_days": 5,
                "passes": True,
                "reasons": [],
            }
        ],
        "classes": [
            {
                "class": "switched_0.5_1.5kw_1_level",
                "peers": 1,
                "passing": 1,
                "n_events": 12,
                "median_error_pct": 12.34,
                "max_error_pct": 12.34,
                "median_nde": 0.1234,
                "median_mae_w": 55.55,
                "median_baseline_nde": 0.2345,
                "passes": True,
            }
        ],
        "sessions": [],
    }
    job = _job(
        tmp_path / "export",
        [_candidate_target([END_MS - DAY_MS])],
        validation=validation,
    )

    bundle = _bundle_of(job)

    assert schema.validate_bundle(bundle) == []
    device = bundle["validation"]["devices"][0]
    assert device["sig"] == "s001"
    assert device["nde"] == 0.1423
    assert device["baseline_nde"] == 0.1489
    assert device["energy_error_pct"] == 12.3
    assert device["energy_true_wh"] == 100.0
    klass = bundle["validation"]["classes"][0]
    assert klass["median_nde"] == 0.1234
    assert klass["median_baseline_nde"] == 0.2345
    assert klass["median_error_pct"] == 12.3


def test_stage_bundle_outputs(tmp_path: Path) -> None:
    """stage_outputs reports exactly seven keys and bundle is the last stage."""
    assert worker.STAGES[-2:] == ("backfill", "bundle")
    job = _job(tmp_path / "export", [_candidate_target([END_MS - DAY_MS])])
    result = worker.bundle(job)

    out = worker.stage_outputs("bundle", {**result, "extra": 1})

    assert set(out) == {
        "stage_dir",
        "sha256",
        "content_sha256",
        "total_bytes",
        "sections",
        "refused",
        "limit_bytes",
    }
    assert out["refused"] is None
    assert out["limit_bytes"] == 2 * 1024 * 1024
    assert [s["id"] for s in out["sections"]] == ["signatures", "traces", "validation"]
    signatures = out["sections"][0]
    assert signatures["devices"] == 0 and signatures["candidates"] == 1
    assert out["sections"][1]["n"] == 1
    assert out["sections"][2]["n"] == 0
    assert json.loads(json.dumps(out)) == out  # JSON-safe


def test_stage_bundle_empty_profile(tmp_path: Path) -> None:
    """No target is refused as a returned output and nothing is written."""
    job = _job(tmp_path / "export", [])

    result = worker.bundle(job)
    out = worker.stage_outputs("bundle", result)

    assert out["refused"] == "empty_profile"
    assert list((tmp_path / "export").glob("*.json.gz")) == []


def test_stage_bundle_too_large_writes_nothing(tmp_path: Path) -> None:
    """A gzip over limit_bytes is a returned refusal and writes nothing."""
    job = _job(
        tmp_path / "export", [_candidate_target([END_MS - DAY_MS])], limit_bytes=10
    )

    out = worker.stage_outputs("bundle", worker.bundle(job))

    assert out["refused"] == "too_large"
    assert out["total_bytes"] > 10
    assert list((tmp_path / "export").glob("*.json.gz")) == []


def test_stage_contract(tmp_path: Path) -> None:
    """Plan 16-06: the full stage contract the supervisor and the Share manager rely on."""
    assert worker.STAGES[-1] == "bundle"
    job = _job(tmp_path / "export", [_candidate_target([END_MS - DAY_MS])])
    result = worker.bundle(job)

    # exactly the seven manifest keys, whatever else the stage result carries
    out = worker.stage_outputs("bundle", {**result, "extra": 1})
    assert set(out) == {
        "stage_dir",
        "sha256",
        "content_sha256",
        "total_bytes",
        "sections",
        "refused",
        "limit_bytes",
    }

    # the supervisor refuses a bundle result that lacks a key the wrapper subscripts
    assert learning._REQUIRED_STAGE_OUTPUTS["bundle"] == ("sha256", "total_bytes", "sections")
    assert learning._require_outputs("bundle", out) is out
    for key in learning._REQUIRED_STAGE_OUTPUTS["bundle"]:
        partial = {k: v for k, v in out.items() if k != key}
        with pytest.raises(learning.LearningStageError):
            learning._require_outputs("bundle", partial)

    # an oversize profile is refused, never cut, and nothing is written
    small = _job(
        tmp_path / "small", [_candidate_target([END_MS - DAY_MS])], limit_bytes=16
    )
    refused = worker.bundle(small)
    assert refused["refused"] == "too_large"
    assert refused["total_bytes"] > 16
    assert list((tmp_path / "small").glob("*")) == []

    # no target is refused empty_profile
    assert worker.bundle(_job(tmp_path / "empty", []))["refused"] == "empty_profile"
    assert list((tmp_path / "empty").glob("*.json.gz")) == []

    # an unchanged profile is not rewritten: the existing file keeps its mtime
    path = tmp_path / "export" / f"{result['sha256']}.json.gz"
    assert path.is_file()
    old_ns = 1_000_000_000_000_000_000
    os.utime(path, ns=(old_ns, old_ns))
    again = worker.bundle(job)
    assert again["sha256"] == result["sha256"]
    assert path.stat().st_mtime_ns == old_ns
    assert len(list((tmp_path / "export").glob("*.json.gz"))) == 1


def test_stage_rewrites_a_damaged_file(tmp_path: Path) -> None:
    """A stored <sha>.json.gz that no longer hashes to its name is repaired by the next build."""
    job = _job(tmp_path / "export", [_candidate_target([END_MS - DAY_MS])])
    first = worker.bundle(job)
    sha = first["sha256"]
    path = tmp_path / "export" / f"{sha}.json.gz"
    original = path.read_bytes()
    assert hashlib.sha256(original).hexdigest() == sha

    damaged = (b"not a gzip", original[:-1] + bytes([original[-1] ^ 0xFF]))
    assert len(damaged[1]) == len(original)
    for bad in damaged:
        path.write_bytes(bad)
        assert hashlib.sha256(path.read_bytes()).hexdigest() != sha
        again = worker.bundle(job)
        assert again["sha256"] == sha
        assert hashlib.sha256(path.read_bytes()).hexdigest() == sha


def test_bundle_is_deterministic_and_order_free(tmp_path: Path) -> None:
    """Same input, same bytes; the order of a signature's runs never shows."""
    starts = [END_MS - DAY_MS + i * HOUR_MS for i in range(4)]
    forward = _job(tmp_path / "a", [_candidate_target(starts)])
    backward = _job(tmp_path / "b", [_candidate_target(list(reversed(starts)))])

    raw_a, _, _ = build_bundle(forward)
    raw_a2, _, _ = build_bundle(forward)
    raw_b, _, _ = build_bundle(backward)

    assert raw_a == raw_a2
    assert raw_a == raw_b
    gz1, sha1, content1 = pack(raw_a)
    gz2, sha2, content2 = pack(raw_a)
    assert (gz1, sha1, content1) == (gz2, sha2, content2)
    assert hashlib.sha256(gz1).hexdigest() == sha1
    assert hashlib.sha256(raw_a).hexdigest() == content1


@pytest.mark.parametrize(
    ("n_runs", "grid_runs", "heat", "expect_hist"),
    [
        (4, 4, "grid", False),  # below MIN_RHYTHM_RUNS
        (5, 5, "grid", True),
        (5, 6, "grid", False),  # the counts do not sum to n_runs
        (5, 5, None, False),  # heat missing
    ],
)
def test_histograms_follow_the_rhythm_rule(
    tmp_path: Path, n_runs: int, grid_runs: int, heat: str | None, expect_hist: bool
) -> None:
    """D-03: hour_hist and weekday_hist only at 5+ runs with counts that add up."""
    target = _candidate_target([END_MS - DAY_MS])
    target["evidence"]["n_runs"] = n_runs
    target["evidence"]["heat_counts"] = _grid(grid_runs) if heat else None

    sig = _bundle_of(_job(tmp_path / "export", [target]))["signatures"][0]

    if expect_hist:
        assert len(sig["hour_hist"]) == 24 and sum(sig["hour_hist"]) == 5
        assert sig["hour_hist"][14] == 5
        assert len(sig["weekday_hist"]) == 7 and sig["weekday_hist"][2] == 5
    else:
        assert sig["hour_hist"] is None and sig["weekday_hist"] is None


def test_run_cap_and_unknown_enums_coerced(tmp_path: Path) -> None:
    """At most 25 runs per signature; an unknown category becomes unknown."""
    starts = [END_MS - 3 * DAY_MS + i * HOUR_MS for i in range(30)]
    target = _candidate_target(starts)
    target["category"] = "not-a-category"
    target["category_source"] = "somebody"

    bundle = _bundle_of(_job(tmp_path / "export", [target]))

    assert len(bundle["runs"]) == schema.RUNS_PER_SIGNATURE == 25
    sig = bundle["signatures"][0]
    assert sig["category"] == "unknown"
    assert sig["category_source"] == "llm"
    assert schema.validate_bundle(bundle) == []


def test_local_hour() -> None:
    """The run's wall-clock hour in the job's zone; None for an unusable zone."""
    late = int(datetime(2026, 6, 8, 22, 30, tzinfo=timezone.utc).timestamp() * 1000)
    assert local_hour(late, "UTC") == 22
    assert local_hour(late, "Europe/Berlin") == 0  # CEST is UTC+2
    assert local_hour(late, "Not/AZone") is None
    assert local_hour(late, "") is None
    assert local_hour(late, None) is None


def test_canonical_maps_non_finite_to_null() -> None:
    """allow_nan is False; a non-finite float becomes null first."""
    assert canonical({"b": float("nan"), "a": [float("inf"), 1.5]}) == b'{"a":[null,1.5],"b":null}'


def test_validate_bundle_reports_and_never_raises() -> None:
    """Every violation comes back as a string; garbage never raises."""
    assert schema.validate_bundle("not a bundle") != []
    assert schema.validate_bundle(None) != []
    bad = {
        "schema_version": 2,
        "signatures": [],
        "runs": [{"sig": "s009"}],
        "validation": None,
        "window": None,
        "extra": 1,
    }
    errors = schema.validate_bundle(bad)
    assert any("extra" in e for e in errors)
    assert any("schema_version" in e for e in errors)
    assert any("sig" in e for e in errors)
