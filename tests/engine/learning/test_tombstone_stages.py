"""Real-stage tests for the occurrence-dismissal tombstone seams (Plan 13-05).

Each worker stage that builds an episode table (extract, compile_score, rescore,
evidence, refit) is run in-process over a synthetic buffer, so the tests exercise
the real seam rather than a mock: a dismissed run is demoted in extract and refit,
dropped from the build_evidence copy in compile_score/rescore/evidence, never from
the validation block or the replay claim sets that feed the D-17 gate, round
acceptance and the scorecard (D-05 amended, DISM-06). The AST completeness guard
is the last test: a new stage that builds an episode table fails until it decides,
and capture_refit / the validate functions must never apply tombstones.

No library is patched except where a spy records an internal argument, so the
golden byte-identity tests in test_episode_table_golden.py keep their meaning.
"""

from __future__ import annotations

import ast
import inspect
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from custom_components.powerguesser.engine.learning import tombstones as tombstones_module
from custom_components.powerguesser.engine.learning import worker as worker_mod
from custom_components.powerguesser.engine.learning.artefact import SignatureArtefact
from custom_components.powerguesser.engine.learning.score import replay
from custom_components.powerguesser.engine.learning.worker import load_episodes, run_stage
from tests.fixtures.learning.fake_llm import kettle_proposal
from tests.fixtures.learning.synth import SynthSpec, build_buffer, utc_day_bounds

_STEP_MS = 30_000
_NOW = "2026-11-25T07:00:00+00:00"
_EVENT_TYPES = ["step", "cycle_shape", "continuous"]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _first_weekday(bounds: list[int]) -> int:
    return datetime.fromtimestamp(bounds[0] / 1000.0, tz=timezone.utc).weekday()


@pytest.fixture(scope="module")
def staged(tmp_path_factory) -> dict:
    """One synthetic buffer with switched + session episodes and one baseline extract."""
    tmp = tmp_path_factory.mktemp("tombstone_stages")
    end_ms = int(datetime(2026, 11, 23, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    bounds = utc_day_bounds(end_ms, 22)
    buf_path = tmp / "buf.sqlite"
    build_buffer(
        buf_path,
        SynthSpec(days=22, oven=True, washer=True, spikes=True, gaps=True),
        end_ms,
    )
    stage_dir = tmp / "stage"
    extract_job = {
        "buffer_path": str(buf_path),
        "stage_dir": str(stage_dir),
        "grid_s": 30,
        "day_bounds_ms": bounds,
        "first_weekday": _first_weekday(bounds),
        "holdout_days": 0,
        "train_fraction": 0.7,
        "enabled_event_types": _EVENT_TYPES,
        "metered_channels": [],
        "phase_channels": {},
    }
    extract_res = run_stage("extract", extract_job)
    (stage_dir / "proposal_1.json").write_text(
        json.dumps(kettle_proposal(extract_res["digest"])), encoding="utf-8"
    )
    return {
        "tmp": tmp,
        "buf_path": buf_path,
        "stage_dir": stage_dir,
        "bounds": bounds,
        "first_weekday": _first_weekday(bounds),
        "extract_job": extract_job,
        "digest": extract_res["digest"],
    }


@pytest.fixture(scope="module")
def base_compile(staged) -> tuple[dict, list[dict]]:
    """One baseline compile with evidence and no tombstones."""
    res, lib = _compile(
        staged, name="base", extra={"with_evidence": True, "now_iso": _NOW}
    )
    return res, lib


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _abs(staged: dict, episodes: dict, row: int) -> int:
    return int(staged["bounds"][0]) + int(episodes["start_i"][row]) * _STEP_MS


def _row_end_abs(staged: dict, episodes: dict, row: int) -> int:
    return int(staged["bounds"][0]) + int(episodes["end_i"][row]) * _STEP_MS


def _tombstone_for_row(staged: dict, episodes: dict, row: int, tomb_id: str) -> dict:
    return {
        "id": tomb_id,
        "start_ms": _abs(staged, episodes, row),
        "dur_s": float(episodes["dur_s"][row]),
        "step_ms": _STEP_MS,
    }


def _demoted_episodes(staged: dict, tombstones: list[dict], name: str) -> Path:
    """Write a copy of the baseline episodes with the tombstones applied."""
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    table = dict(episodes)
    tombstones_module.apply_tombstones(
        table, start_ms=int(staged["bounds"][0]), step_ms=_STEP_MS, tombstones=tombstones
    )
    path = staged["tmp"] / f"{name}_episodes.npz"
    np.savez(path, **table)
    return path


def _compile(
    staged: dict,
    *,
    name: str,
    episodes_path: Path | None = None,
    extra: dict | None = None,
) -> tuple[dict, list[dict]]:
    job = {
        "stage_dir": str(staged["stage_dir"]),
        "run_id": "ts-run",
        "round": 1,
        "model": "fake-model",
        "proposal_path": str(staged["stage_dir"] / "proposal_1.json"),
        "incumbent": None,
        "validated": True,
        "prior": [],
        "decisions": {},
    }
    if episodes_path is not None:
        job["episodes_path"] = str(episodes_path)
    if extra:
        job.update(extra)
    res = run_stage("compile_score", job)
    lib = json.loads(Path(res["library"]).read_text(encoding="utf-8"))
    return res, lib


def _candidate(base_lib: list[dict]) -> SignatureArtefact:
    return SignatureArtefact.from_dict(base_lib[0])


def _claimed_rows(episodes: dict, art: SignatureArtefact) -> tuple[list[int], list[int]]:
    train = sorted(
        int(r)
        for r in replay([art], episodes, block=0).claims.get(art.signature_id, set())
        if int(episodes["kind"][int(r)]) == 0
    )
    val = sorted(
        int(r) for r in replay([art], episodes, block=1).claims.get(art.signature_id, set())
    )
    return train, val


def _claimed_occurrence_row(
    staged: dict, base_entry: dict, episodes: dict, art: SignatureArtefact, block: int
) -> int:
    """A claimed row of the given block whose evidence occurrence survived the cap."""
    base_starts = {int(o["start_ms"]) for o in base_entry["occurrences"]}
    claims = sorted(replay([art], episodes, block=block).claims.get(art.signature_id, set()))
    for row in claims:
        if int(episodes["block"][int(row)]) == block and _abs(staged, episodes, row) in base_starts:
            return int(row)
    raise AssertionError(f"no claimed block-{block} occurrence in the baseline evidence")


# ---------------------------------------------------------------------------
# extract seam
# ---------------------------------------------------------------------------


def test_extract_without_tombstones_has_no_extra_columns(staged) -> None:
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    assert "block_raw" not in episodes
    assert "dismissed" not in episodes
    assert "dismissed_id" not in episodes


def test_extract_demotes_dismissed_train_row_and_stamps_columns(staged) -> None:
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    block = np.asarray(episodes["block"])
    cluster = np.asarray(episodes["cluster"])
    rows = [
        i
        for i in range(len(block))
        if int(block[i]) == 0 and int(cluster[i]) != -1 and int(episodes["kind"][i]) == 0
    ]
    assert rows, "no clustered train row in the synthetic buffer"
    row = rows[0]

    tomb = _tombstone_for_row(staged, episodes, row, "tex")
    new_dir = staged["tmp"] / "extract_demoted"
    job = dict(staged["extract_job"], stage_dir=str(new_dir), tombstones=[tomb], tombstones_rev="rev-e")
    run_stage("extract", job)
    dem = load_episodes(new_dir / "episodes.npz")

    assert int(dem["block"][row]) == -1  # demoted (D-04)
    assert int(dem["block_raw"][row]) == 0  # pre-exclusion block kept (D-06)
    assert int(dem["dismissed"][row]) == 1
    assert str(dem["dismissed_id"][row]) == "tex"
    # The digest's cluster members exclude it: the demoted row is no longer clustered.
    assert int(dem["cluster"][row]) == -1
    assert int(cluster[row]) != -1


# ---------------------------------------------------------------------------
# compile_score seam
# ---------------------------------------------------------------------------


def test_compile_evidence_excludes_dismissed_rows_and_keeps_identity(staged, base_compile) -> None:
    _res, base_lib = base_compile
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    base_entry = base_lib[0]["evidence"]
    art = _candidate(base_lib)
    train, _val = _claimed_rows(episodes, art)
    assert train
    train_row = train[0]  # a claimed training row (older than the capped occurrences)
    val_row = _claimed_occurrence_row(staged, base_entry, episodes, art, 1)

    tombstones = [
        _tombstone_for_row(staged, episodes, train_row, "tt"),
        _tombstone_for_row(staged, episodes, val_row, "tv"),
    ]
    dem_path = _demoted_episodes(staged, tombstones, "compile")
    dem = load_episodes(dem_path)
    assert int(dem["block"][train_row]) == -1  # training row demoted (D-04)
    assert int(dem["block"][val_row]) == 1  # validation row never demoted (D-05)

    _dem_res, dem_lib = _compile(
        staged,
        name="compile_dem",
        episodes_path=dem_path,
        extra={"with_evidence": True, "now_iso": _NOW, "tombstones_rev": "rev-1"},
    )
    dem_entry = dem_lib[0]["evidence"]
    val_start = _abs(staged, episodes, val_row)
    assert val_start in {o["start_ms"] for o in base_entry["occurrences"]}
    assert val_start not in {o["start_ms"] for o in dem_entry["occurrences"]}
    # n_runs counts every claim (not only the capped occurrences): both the
    # dismissed training row and the validation row leave it.
    assert dem_entry["n_runs"] == base_entry["n_runs"] - 2
    assert dem_entry["tombstones_rev"] == "rev-1"
    # DISM-06 attribution: the training row (recovered by the per-row attribution
    # replay) and the validation row are both listed for the candidate.
    assert dem_entry["excluded_ids"] == ["tt", "tv"]
    assert "tombstones_rev" not in base_entry
    assert "excluded_ids" not in base_entry


def test_compile_passes_block_raw_to_identity(staged, base_compile, monkeypatch) -> None:
    _res, base_lib = base_compile
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    art = _candidate(base_lib)
    train, val = _claimed_rows(episodes, art)
    assert train and val

    tombstones = [
        _tombstone_for_row(staged, episodes, train[0], "tt"),
        _tombstone_for_row(staged, episodes, val[0], "tv"),
    ]
    dem_path = _demoted_episodes(staged, tombstones, "ident")
    dem = load_episodes(dem_path)

    seen: dict = {}
    real = worker_mod.match_identities

    def spy(new_artefacts, prior, decisions, table, **kwargs):
        seen["block"] = np.asarray(table["block"]).copy()
        return real(new_artefacts, prior, decisions, table, **kwargs)

    monkeypatch.setattr(worker_mod, "match_identities", spy)
    _dem_res, dem_lib = _compile(
        staged,
        name="ident_dem",
        episodes_path=dem_path,
        extra={"with_evidence": True, "now_iso": _NOW, "tombstones_rev": "rev-i"},
    )
    # D-06: identity matching reads the pre-exclusion block_raw table, not the demoted one.
    assert np.array_equal(seen["block"], dem["block_raw"])
    assert not np.array_equal(seen["block"], dem["block"])


def test_d05_validation_block_and_claims_unchanged(staged, base_compile) -> None:
    _res, base_lib = base_compile
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    art = _candidate(base_lib)
    _train, val = _claimed_rows(episodes, art)
    assert val
    row = val[0]

    dem_path = _demoted_episodes(
        staged, [_tombstone_for_row(staged, episodes, row, "tv")], "d05"
    )
    dem = load_episodes(dem_path)
    assert int(dem["dismissed"][row]) == 1
    assert int(dem["block"][row]) == 1  # D-05: a validation row is never demoted
    assert int(dem["block_raw"][row]) == 1
    # The block-1 replay claims are identical with and without the tombstone.
    assert replay([art], dem, block=1).claims[art.signature_id] == replay(
        [art], episodes, block=1
    ).claims[art.signature_id]


def test_d05_evidence_copy_pin(staged, base_compile) -> None:
    """A dismissed validation row leaves the evidence copy but the claim sets do not move."""
    _res, base_lib = base_compile
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    art = _candidate(base_lib)
    base_entry = base_lib[0]["evidence"]
    row = _claimed_occurrence_row(staged, base_entry, episodes, art, 1)
    target = _abs(staged, episodes, row)

    dem_path = _demoted_episodes(
        staged, [_tombstone_for_row(staged, episodes, row, "tp")], "pin"
    )
    _dem_res, dem_lib = _compile(
        staged,
        name="pin_dem",
        episodes_path=dem_path,
        extra={"with_evidence": True, "now_iso": _NOW, "tombstones_rev": "rev-p"},
    )
    dem_entry = dem_lib[0]["evidence"]
    base_starts = [o["start_ms"] for o in base_entry["occurrences"]]
    assert target in base_starts
    assert target not in [o["start_ms"] for o in dem_entry["occurrences"]]
    # The row leaves the evidence copy (n_runs drops); the occurrences list may pull
    # in an older row to fill MAX_OCCURRENCES, so only the removal is asserted.
    assert dem_entry["n_runs"] == base_entry["n_runs"] - 1
    # The pre-exclusion replay claims are unchanged (block 1 untouched).
    dem = load_episodes(dem_path)
    assert replay([art], dem, block=1).claims[art.signature_id] == replay(
        [art], episodes, block=1
    ).claims[art.signature_id]
    assert dem_entry["excluded_ids"] == ["tp"]


# ---------------------------------------------------------------------------
# rescore seam
# ---------------------------------------------------------------------------


def test_rescore_seam_drops_evidence_row_and_keeps_S(staged, base_compile) -> None:
    _res, base_lib = base_compile
    candidate = base_lib[0]
    sig = candidate["signature_id"]
    bounds = staged["bounds"][14:]
    common = {
        "buffer_path": str(staged["buf_path"]),
        "grid_s": 30,
        "day_bounds_ms": bounds,
        "first_weekday": _first_weekday(bounds),
        "enabled_event_types": _EVENT_TYPES,
        "metered_channels": [],
        "phase_channels": {},
        "candidates": [candidate],
        "with_evidence": True,
        "now_iso": _NOW,
    }
    base_out = run_stage(
        "rescore", {**common, "stage_dir": str(staged["tmp"] / "rescore_base")}
    )
    occ = base_out["per_signature"][sig]["evidence"]["occurrences"]
    assert occ
    tomb = {
        "id": "tr",
        "start_ms": occ[0]["start_ms"],
        "dur_s": occ[0]["dur_s"],
        "step_ms": _STEP_MS,
    }
    dem_out = run_stage(
        "rescore",
        {
            **common,
            "stage_dir": str(staged["tmp"] / "rescore_dem"),
            "tombstones": [tomb],
            "tombstones_rev": "rev-r",
        },
    )
    # S and the validation error figure stay on the unfiltered val claims (D-05).
    assert dem_out["S"] == base_out["S"]
    assert (
        dem_out["per_signature"][sig]["validation_error_pct"]
        == base_out["per_signature"][sig]["validation_error_pct"]
    )
    dem_entry = dem_out["per_signature"][sig]["evidence"]
    assert tomb["start_ms"] not in {o["start_ms"] for o in dem_entry["occurrences"]}
    assert dem_entry["n_runs"] == base_out["per_signature"][sig]["evidence"]["n_runs"] - 1
    assert dem_entry["tombstones_rev"] == "rev-r"
    assert dem_entry["excluded_ids"] == ["tr"]


# ---------------------------------------------------------------------------
# evidence seam
# ---------------------------------------------------------------------------


def _evidence_job(staged: dict, *, name: str, candidate: dict, **extra) -> dict:
    job = {
        "buffer_path": str(staged["buf_path"]),
        "stage_dir": str(staged["tmp"] / name),
        "grid_s": 30,
        "day_bounds_ms": staged["bounds"],
        "first_weekday": staged["first_weekday"],
        "enabled_event_types": _EVENT_TYPES,
        "metered_channels": [],
        "phase_channels": {},
        "candidates": [candidate],
        "now_iso": _NOW,
    }
    job.update(extra)
    return job


def test_evidence_stage_seam_drops_run_and_stamps(staged, base_compile) -> None:
    _res, base_lib = base_compile
    candidate = base_lib[0]
    sig = candidate["signature_id"]
    base_out = run_stage("evidence", _evidence_job(staged, name="ev_base", candidate=candidate))
    base_map = json.loads(Path(base_out["result"]).read_text(encoding="utf-8"))
    occ = base_map[sig]["occurrences"]
    assert occ
    target = occ[0]["start_ms"]

    dem_out = run_stage(
        "evidence",
        _evidence_job(
            staged,
            name="ev_dem",
            candidate=candidate,
            tombstones=[{"id": "te", "start_ms": target, "dur_s": occ[0]["dur_s"], "step_ms": _STEP_MS}],
            tombstones_rev="rev-ev",
        ),
    )
    dem_map = json.loads(Path(dem_out["result"]).read_text(encoding="utf-8"))
    assert target not in {o["start_ms"] for o in dem_map[sig]["occurrences"]}
    assert dem_map[sig]["n_runs"] == base_map[sig]["n_runs"] - 1
    assert dem_map[sig]["tombstones_rev"] == "rev-ev"
    assert dem_map[sig]["excluded_ids"] == ["te"]
    assert "tombstones_rev" not in base_map[sig]


def test_evidence_stage_n_runs_zero_early_return_stamps_rev(staged, base_compile) -> None:
    _res, base_lib = base_compile
    out = run_stage(
        "evidence",
        {
            "stage_dir": str(staged["tmp"] / "ev_zero"),
            "day_bounds_ms": [staged["bounds"][0]],
            "grid_s": 30,
            "candidates": [base_lib[0]],
            "now_iso": _NOW,
            "tombstones_rev": "rev-0",
        },
    )
    loaded = json.loads(Path(out["result"]).read_text(encoding="utf-8"))
    assert loaded
    for entry in loaded.values():
        assert entry["n_runs"] == 0
        assert entry["tombstones_rev"] == "rev-0"


# ---------------------------------------------------------------------------
# refit seam
# ---------------------------------------------------------------------------


def _refit_job(staged: dict, *, name: str, current: SignatureArtefact, tombstones=None, rev=None) -> dict:
    job = {
        "buffer_path": str(staged["buf_path"]),
        "stage_dir": str(staged["tmp"] / name),
        "grid_s": 30,
        "day_bounds_ms": staged["bounds"],
        "first_weekday": staged["first_weekday"],
        "holdout_calendar_days": 7,
        "train_fraction": 0.7,
        "enabled_event_types": _EVENT_TYPES,
        "metered_channels": [],
        "phase_channels": {},
        "validated": True,
        "current": current.to_dict(),
        "extra": [],
    }
    if tombstones is not None:
        job["tombstones"] = tombstones
    if rev is not None:
        job["tombstones_rev"] = rev
    return job


def _spy_refit_rows(monkeypatch) -> dict:
    captured: dict = {"unions": []}
    real = worker_mod._refit_from_rows

    def spy(current, table, union_idx, threshold_w, *, provenance):
        captured["unions"].append(sorted(int(i) for i in union_idx))
        return real(current, table, union_idx, threshold_w, provenance=provenance)

    monkeypatch.setattr(worker_mod, "_refit_from_rows", spy)
    return captured


def test_refit_seam_demotes_train_rows_and_keeps_block1(staged, base_compile, monkeypatch) -> None:
    _res, base_lib = base_compile
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    current = _candidate(base_lib)
    train, _val = _claimed_rows(episodes, current)
    assert train

    base_out = run_stage("refit", _refit_job(staged, name="refit_base", current=current))

    captured = _spy_refit_rows(monkeypatch)
    tombstones = [
        _tombstone_for_row(staged, episodes, row, f"tf{i}") for i, row in enumerate(train)
    ]
    dem_out = run_stage(
        "refit",
        _refit_job(
            staged, name="refit_dem", current=current, tombstones=tombstones, rev="rev-f"
        ),
    )
    # Every claimed train row is dismissed, so the union is empty (D-04/refit seam).
    assert captured["unions"] == [[]]
    # The refit stage no longer decides acceptance (D-03): the pair is read from
    # refit.json and both sides read the unchanged block 1, so an empty union
    # keeps the current boxes and the gate finds no regression.
    base_refit = json.loads(Path(base_out["result"]).read_text(encoding="utf-8"))
    dem_refit = json.loads(Path(dem_out["result"]).read_text(encoding="utf-8"))
    assert dem_refit["current_S"] == base_refit["current_S"]
    assert dem_refit["new_S"] == dem_refit["current_S"]  # empty union keeps the current boxes


# ---------------------------------------------------------------------------
# capture_refit seam
# ---------------------------------------------------------------------------


def test_capture_refit_drops_dismissed_anchor_rows(staged, base_compile, monkeypatch) -> None:
    _res, base_lib = base_compile
    episodes = load_episodes(staged["stage_dir"] / "episodes.npz")
    current = _candidate(base_lib)
    train, _val = _claimed_rows(episodes, current)
    assert train
    dismissed_row = train[0]
    other_rows = [
        i
        for i in range(len(episodes["start_i"]))
        if int(episodes["block"][i]) == 0
        and int(episodes["kind"][i]) == 0
        and i not in set(train)
    ]
    assert other_rows, "no unclaimed train row in the synthetic buffer"
    keep_row = other_rows[0]

    cap_dir = staged["tmp"] / "cap_stage"
    cap_dir.mkdir()
    (cap_dir / "digest_meta.json").write_bytes(
        (staged["stage_dir"] / "digest_meta.json").read_bytes()
    )
    (cap_dir / "residual.npz").write_bytes(
        (staged["stage_dir"] / "residual.npz").read_bytes()
    )
    (cap_dir / "episodes.npz").write_bytes(
        _demoted_episodes(
            staged,
            [_tombstone_for_row(staged, episodes, dismissed_row, "td")],
            "cap",
        ).read_bytes()
    )

    def _device(uuid: str, row: int) -> dict:
        return {
            "device_uuid": uuid,
            "signature_id": current.signature_id,
            "current": current.to_dict(),
            "captures": [
                {
                    "capture_id": f"cap-{uuid}",
                    "rise_ms": _abs(staged, episodes, row),
                    "fall_ms": _row_end_abs(staged, episodes, row),
                }
            ],
        }

    captured = _spy_refit_rows(monkeypatch)
    run_stage(
        "capture_refit",
        {
            "stage_dir": str(cap_dir),
            "devices": [_device("dismissed", dismissed_row), _device("kept", keep_row)],
            "validated": False,
            "capture_windows": [],
        },
    )
    assert len(captured["unions"]) == 2
    dismissed_union, kept_union = captured["unions"]
    # D-04 global: the dismissed row never re-enters the union through a capture;
    # a capture over an undismissed row still does.
    assert dismissed_row not in dismissed_union
    assert keep_row in kept_union


# ---------------------------------------------------------------------------
# Completeness guard (part a) and its negative half
# ---------------------------------------------------------------------------


def _worker_tree() -> ast.Module:
    return ast.parse(inspect.getsource(worker_mod))


def _functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
    }


def _called_names(func: ast.FunctionDef) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(func):
        if isinstance(node, ast.Call):
            target = node.func
            if isinstance(target, ast.Name):
                found.add(target.id)
            elif isinstance(target, ast.Attribute):
                found.add(target.attr)
    return found


def _referenced_names(func: ast.FunctionDef) -> set[str]:
    return {node.id for node in ast.walk(func) if isinstance(node, ast.Name)}


def _string_literals(func: ast.FunctionDef) -> set[str]:
    return {
        node.value
        for node in ast.walk(func)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def test_completeness_guard_episode_table_builders() -> None:
    """Exactly extract, rescore, evidence, refit and range_refit build an episode
    table, and each applies the seam."""
    funcs = _functions(_worker_tree())
    builders = {name for name, node in funcs.items() if "build_episode_table" in _called_names(node)}
    assert builders == {"extract", "rescore", "evidence", "refit", "range_refit"}
    for name in ("extract", "rescore", "evidence", "refit", "range_refit"):
        assert "tombstones" in _referenced_names(funcs[name]), name


def test_negative_guard_validate_and_capture_refit_never_apply_tombstones() -> None:
    """capture_refit and every validate function read the demoted table but never apply tombstones."""
    funcs = _functions(_worker_tree())
    guarded = [name for name in funcs if name == "capture_refit" or name.startswith("validate")]
    assert "capture_refit" in guarded
    assert any(name.startswith("validate") for name in guarded)
    for name in guarded:
        assert "apply_tombstones" not in _called_names(funcs[name]), name
    # capture_refit drops the rows the extract marked dismissed.
    assert "dismissed" in _string_literals(funcs["capture_refit"])
