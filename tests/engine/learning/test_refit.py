"""Unit tests for the refit stage's holdout-aware verdict, union dedup and determinism.

Plan 14-01 (Task 2) reworks this file for the 7-day holdout (MRG-03) and the
D-17-gate verdict that replaced the old keep-or-reject boolean (D-03).
The refit stage is implemented by the Task-1 tracer; these tests pin its rules on
synthetic buffers built with tests/fixtures/learning/synth.py, and pin that refit
builds its episode table through worker.build_episode_table and refits each state
through compile.fit_state_boxes (Plan 04-13's shared helpers) with no private copy
of either inside refit.

A 22-day buffer leaves 15 pre-holdout days (train 10, val 5, holdout 7); the first
holdout day is index 15.
"""

from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pytest

from custom_components.powerguesser.engine.buffer import BufferDB
from custom_components.powerguesser.engine.learning import worker
from custom_components.powerguesser.engine.learning.artefact import (
    SignatureArtefact,
    State,
)
from custom_components.powerguesser.engine.learning.score import replay
from custom_components.powerguesser.engine.learning.series import load_residual
from custom_components.powerguesser.engine.learning.split import (
    block_of,
    calendar_holdout_start,
    data_days,
    split_days,
)
from custom_components.powerguesser.engine.learning.worker import run_stage
from tests.fixtures.learning.synth import (
    ENTITY_GRID,
    SynthSpec,
    build_buffer,
    utc_day_bounds,
)

_DAY_MS = 86_400_000
_END_MS = int(datetime(2026, 11, 23, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
_ENABLED = ["step", "cycle_shape", "continuous"]
_HOLDOUT_DAYS = 7


def _box(lo: float, p50: float, hi: float) -> dict[str, float]:
    return {"lo": lo, "p50": p50, "hi": hi}


def _artefact(
    sig_id: str,
    rise_box: dict[str, float],
    dur_box: dict[str, float],
    *,
    name: str = "on",
) -> dict:
    """A single-state switched artefact; fall/plateau reuse the rise box."""
    return {
        "schema_version": 1,
        "signature_id": sig_id,
        "kind": "switched",
        "label": "Kettle",
        "category": "appliance",
        "extraction": {
            "grid_s": 30,
            "edge_threshold_w": 120.0,
            "merge_samples": 2,
            "pair_tol": 0.25,
        },
        "states": [
            {
                "name": name,
                "rise_w": rise_box,
                "fall_w": dict(rise_box),
                "dur_s": dur_box,
                "plateau_w": dict(rise_box),
                "phase_share": None,
            }
        ],
        "session": None,
        "time_prior": {"hour": [1 / 24] * 24, "dow": [1 / 7] * 7},
        "constraints": {"max_concurrent": 1},
        "provenance": {},
        "scores": {},
    }


def _job(
    stage_dir: Path,
    buffer_path: Path,
    bounds: list[int],
    current: dict,
    extra: list[dict],
    *,
    validated: bool = True,
    holdout_calendar_days: int | None = _HOLDOUT_DAYS,
    competitors: list[dict] | None = None,
) -> dict:
    job = {
        "buffer_path": str(buffer_path),
        "stage_dir": str(stage_dir),
        "grid_s": 30,
        "day_bounds_ms": bounds,
        "first_weekday": datetime.fromtimestamp(
            bounds[0] / 1000.0, tz=timezone.utc
        ).weekday(),
        "train_fraction": 0.7,
        "enabled_event_types": list(_ENABLED),
        "metered_channels": [],
        "phase_channels": {},
        "validated": validated,
        "current": current,
        "extra": extra,
    }
    if holdout_calendar_days is not None:
        job["holdout_calendar_days"] = holdout_calendar_days
    if competitors is not None:
        job["competitors"] = competitors
    return job


def _refit_json(res: dict) -> dict:
    return json.loads(Path(res["result"]).read_text(encoding="utf-8"))


def _fit_starts(refit: dict) -> list[int]:
    return [int(row[0]) for row in refit["fit_runs"]]


def _two_level_kettle_buffer(tmp_path: Path) -> tuple[Path, list[int]]:
    """22 days carrying BOTH kettle levels on every day (Plan 14-01 Task 2).

    Two SynthSpec layers over the same 22 days at distinct per-day times, so
    every train, validation and holdout day holds a ~2150 W and a ~2000 W run.
    """
    buf = tmp_path / "buf_two_level.sqlite"
    build_buffer(
        buf, SynthSpec(days=22, kettle_w=2150.0, kettle_s=180, seed=7), _END_MS
    )
    build_buffer(
        buf, SynthSpec(days=22, kettle_w=2000.0, kettle_s=180, seed=101), _END_MS
    )
    return buf, utc_day_bounds(_END_MS, 22)


def _short_train_buffer(tmp_path: Path) -> tuple[Path, list[int]]:
    """22 days: train days 0-9 short kettle (2150 W, 60 s), days 10-21 long kettle
    (2000 W, 180 s) — the 70/30 split over the 15 pre-holdout days puts only
    shorts in train (days 0-9) and only longs in validation (days 10-14)."""
    buf = tmp_path / "buf_short_train.sqlite"
    build_buffer(
        buf,
        SynthSpec(days=10, kettle_w=2150.0, kettle_s=60, kettle_per_day=(3, 4)),
        _END_MS - 12 * _DAY_MS,
    )
    build_buffer(
        buf,
        SynthSpec(days=12, kettle_w=2000.0, kettle_s=180, kettle_per_day=(2, 3)),
        _END_MS,
    )
    return buf, utc_day_bounds(_END_MS, 22)


def _plain_kettle_buffer(tmp_path: Path) -> tuple[Path, list[int], dict[str, int]]:
    buf = tmp_path / "buf_plain.sqlite"
    data = build_buffer(buf, SynthSpec(days=22), _END_MS)
    return buf, utc_day_bounds(_END_MS, 22), data.channel_ids


def _current_artefact() -> dict:
    """Fitted-style narrow boxes around the 2000 W / 180 s kettle episodes."""
    return _artefact(
        "sig-main",
        _box(1900.0, 2000.0, 2100.0),
        _box(170.0, 180.0, 190.0),
    )


def _extra_artefact() -> dict:
    """The merged duplicate: 2150 W kettle episodes."""
    return _artefact(
        "sig-extra",
        _box(1935.0, 2150.0, 2365.0),
        _box(170.0, 180.0, 190.0),
    )


def _extra_short_artefact() -> dict:
    """A merged duplicate of a short 2150 W pulse (dur box 30-90 s)."""
    return _artefact(
        "sig-extra",
        _box(1935.0, 2150.0, 2365.0),
        _box(30.0, 60.0, 90.0),
    )


def _inject_grid_run(
    buf: Path, channel_ids: dict[str, int], start_ms: int, level_w: float, dur_s: int = 180
) -> None:
    """Append a grid run (rise at start_ms, base load before and after)."""
    db = BufferDB(str(buf))
    db.open()
    grid_ch = int(channel_ids[ENTITY_GRID])
    rows = [(start_ms + i * 30_000, grid_ch, int(level_w)) for i in range(dur_s // 30)]
    rows.append((start_ms + dur_s * 1000, grid_ch, 250))
    db.write_batch(rows)
    db.close_clean()


# ---------------------------------------------------------------------------
# the gate verdict and the widened union
# ---------------------------------------------------------------------------


def test_refit_union_widens_boxes_and_keeps_signature(tmp_path: Path) -> None:
    """The union refit covers both kettle groups and passes the D-17 gate."""
    buf, bounds = _two_level_kettle_buffer(tmp_path)
    res = run_stage(
        "refit",
        _job(tmp_path / "stage", buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    assert res["reason"] == "gated"
    assert res["passed"] is True

    refit = _refit_json(res)
    art = refit["artefact"]
    assert art["signature_id"] == "sig-main"
    assert art["kind"] == "switched"
    assert art["label"] == "Kettle"
    assert art["provenance"]["source"] == "union"
    assert art["provenance"]["aliases"] == ["sig-extra"]

    rise = art["states"][0]["rise_w"]
    # Widened past the current box on both sides: the 2150 W group is covered.
    assert rise["lo"] < 1900.0
    assert rise["hi"] > 2100.0

    # The verdict carries the holdout contract.
    assert refit["holdout_days"] == _HOLDOUT_DAYS
    assert refit["step_ms"] == 30_000
    assert isinstance(refit["fit_cutoff_ms"], int)
    assert refit["fit_cutoff_ms"] == bounds[15]


def test_refit_gate_failed_keeps_no_artefact(tmp_path: Path) -> None:
    """A union that degrades the validation fit fails the gate: reason gate_failed,
    passed false and no artefact key, while the pair is still reported."""
    buf, bounds = _short_train_buffer(tmp_path)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "stage",
            buf,
            bounds,
            _current_artefact(),
            [_extra_short_artefact()],
        ),
    )
    assert res["reason"] == "gate_failed"
    assert res["passed"] is False

    refit = _refit_json(res)
    assert refit["reason"] == "gate_failed"
    assert refit["passed"] is False
    assert "artefact" not in refit
    assert refit["new_S"] < refit["current_S"]


def test_refit_state_with_too_few_episodes_keeps_current_boxes(
    tmp_path: Path,
) -> None:
    """A state whose union has < MIN_TRAIN_EPISODES keeps its current boxes."""
    buf, bounds, _ids = _plain_kettle_buffer(tmp_path)
    current = _artefact(
        "sig-main",
        _box(1900.0, 2000.0, 2100.0),
        _box(170.0, 180.0, 190.0),
        name="tank",
    )
    # Second state at 3000 W with no episodes anywhere in this buffer.
    state_b = {
        "name": "heater",
        "rise_w": _box(2850.0, 3000.0, 3150.0),
        "fall_w": _box(2850.0, 3000.0, 3150.0),
        "dur_s": _box(500.0, 600.0, 700.0),
        "plateau_w": _box(2850.0, 3000.0, 3150.0),
        "phase_share": None,
    }
    current["states"].append(state_b)
    # An extra artefact claiming nothing (box around a load that never runs).
    extra_far = _artefact(
        "sig-extra",
        _box(3600.0, 4000.0, 4400.0),
        _box(170.0, 180.0, 190.0),
    )

    res = run_stage(
        "refit",
        _job(tmp_path / "stage", buf, bounds, current, [extra_far]),
    )
    art = _refit_json(res)["artefact"]
    # The thin state keeps its current boxes exactly; the fed state was refit.
    assert art["states"][1] == state_b
    assert art["states"][0] != current["states"][0]


def test_refit_regrids_only_on_a_measured_new_grid(tmp_path: Path) -> None:
    """DET-13 (D-31): the refit stage re-stamps the job grid only when grid_measured is true.

    Measured: the artefact stored on 10 s fitted from the 30 s table is stamped
    30 s and carries no regrid provenance. grid_measured false or absent keeps
    the stored extraction exactly (today's behaviour).
    """
    buf, bounds, _ids = _plain_kettle_buffer(tmp_path)
    current = _current_artefact()
    current["extraction"]["grid_s"] = 10
    current["extraction"]["merge_samples"] = 2

    measured = _job(tmp_path / "measured", buf, bounds, current, [])
    measured["grid_measured"] = True
    res = run_stage("refit", measured)
    assert res["reason"] == "gated", res
    art = _refit_json(res)["artefact"]
    assert art["extraction"]["grid_s"] == 30
    assert art["extraction"]["edge_threshold_w"] == current["extraction"]["edge_threshold_w"]
    assert art["extraction"]["merge_samples"] == 2
    assert "regrid" not in art["provenance"]

    for label, flag in (("flag_false", False), ("flag_absent", None)):
        job = _job(tmp_path / label, buf, bounds, current, [])
        if flag is not None:
            job["grid_measured"] = flag
        res = run_stage("refit", job)
        art = _refit_json(res)["artefact"]
        assert art["extraction"] == current["extraction"]
        assert "regrid" not in art["provenance"]


def test_refit_regrid_guard_keeps_the_old_grid_when_a_state_was_not_refitted(
    tmp_path: Path,
) -> None:
    """DET-13 guard through the stage: a state with too few rows keeps the old grid."""
    buf, bounds, _ids = _plain_kettle_buffer(tmp_path)
    current = _current_artefact()
    current["extraction"]["grid_s"] = 10
    state_b = {
        "name": "heater",
        "rise_w": _box(2850.0, 3000.0, 3150.0),
        "fall_w": _box(2850.0, 3000.0, 3150.0),
        "dur_s": _box(500.0, 600.0, 700.0),
        "plateau_w": _box(2850.0, 3000.0, 3150.0),
        "phase_share": None,
    }
    current["states"].append(state_b)
    job = _job(tmp_path / "stage", buf, bounds, current, [])
    job["grid_measured"] = True

    res = run_stage("refit", job)
    art = _refit_json(res)["artefact"]
    assert art["extraction"] == current["extraction"]
    assert art["provenance"]["regrid"] == "kept_old_grid"
    assert art["provenance"]["regrid_reason"] == "state_without_rows"
    assert art["states"][1] == state_b


def test_refit_is_deterministic(tmp_path: Path) -> None:
    """The same job twice yields a byte-identical refit.json."""
    buf, bounds = _two_level_kettle_buffer(tmp_path)
    res1 = run_stage(
        "refit",
        _job(tmp_path / "stage1", buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    res2 = run_stage(
        "refit",
        _job(tmp_path / "stage2", buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    assert Path(res1["result"]).read_bytes() == Path(res2["result"]).read_bytes()


def test_refit_preview_has_no_val_scores(tmp_path: Path) -> None:
    """validated false -> scores.val null, validation_error_pct and basis null."""
    buf, bounds = _two_level_kettle_buffer(tmp_path)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "stage",
            buf,
            bounds,
            _current_artefact(),
            [_extra_artefact()],
            validated=False,
        ),
    )
    art = _refit_json(res)["artefact"]
    scores = art["scores"]
    assert scores["validated"] is False
    assert scores["val"] is None
    assert scores["validation_error_pct"] is None
    assert scores["validation_basis"] is None
    assert scores["train"]["n"] > 0


def test_refit_uses_shared_helpers(tmp_path: Path) -> None:
    """Each refitted state equals compile.fit_state_boxes on that state's union
    indices of the table worker.build_episode_table returns for the same
    buffer and bounds — refit holds no private copy of either helper."""
    from custom_components.powerguesser.engine.learning import compile as compile_mod

    buf, bounds = _two_level_kettle_buffer(tmp_path)
    current = _current_artefact()
    extra = _extra_artefact()
    res = run_stage(
        "refit",
        _job(tmp_path / "stage", buf, bounds, current, [extra]),
    )
    new_art = _refit_json(res)["artefact"]

    # Independently rebuild the table through the published helper.
    series = load_residual(str(buf), bounds[0], bounds[-1], 30_000, [], {})
    r = series.residual
    valid_days = data_days(r, bounds[0], 30_000, bounds)
    split = split_days(
        valid_days,
        train_fraction=0.7,
        holdout_from_day=calendar_holdout_start(len(bounds) - 1, _HOLDOUT_DAYS),
        n_dropped=len(bounds) - 1 - len(valid_days),
    )
    table, _all_rle, threshold_w = worker.build_episode_table(
        r,
        {},
        bounds[0],
        30_000,
        bounds,
        datetime.fromtimestamp(bounds[0] / 1000.0, tz=timezone.utc).weekday(),
        list(_ENABLED),
    )
    table.pop("peak_w", None)
    table.pop("n_segments", None)
    table["block"] = block_of(
        bounds[0] + table["start_i"] * 30_000, bounds, split
    )

    # Union of kind-0 train episodes claimed by either artefact (single state:
    # every union episode is assigned to state 0 by the documented rule).
    arts = [SignatureArtefact.from_dict(current), SignatureArtefact.from_dict(extra)]
    claims = replay(arts, table, block=0)
    union = sorted(
        {
            int(i)
            for art in arts
            for i in claims.claims[art.signature_id]
            if int(table["kind"][int(i)]) == 0
        }
    )
    expected = compile_mod.fit_state_boxes(
        table,
        np.array(union, dtype=np.int64),
        threshold_w,
        name="on",
    )
    assert State.from_dict(new_art["states"][0]) == expected


# ---------------------------------------------------------------------------
# MRG-03: fit before the holdout, dedup and insufficient data (Plan 14-01)
# ---------------------------------------------------------------------------


def test_refit_holdout_only_runs_do_not_move_the_fit(tmp_path: Path) -> None:
    """Holdout-only candidate runs leave the fitted model and fit runs identical."""
    base_buf = tmp_path / "base.sqlite"
    build_buffer(base_buf, SynthSpec(days=22), _END_MS)
    bounds = utc_day_bounds(_END_MS, 22)
    res1 = run_stage(
        "refit",
        _job(tmp_path / "s1", base_buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    assert res1["reason"] == "gated"
    r1 = _refit_json(res1)

    with_buf = tmp_path / "with.sqlite"
    build_buffer(with_buf, SynthSpec(days=22), _END_MS)
    # A second layer over the last 7 days only (the holdout) with distinct runs.
    build_buffer(
        with_buf,
        SynthSpec(days=7, kettle_w=2150.0, kettle_s=180, seed=303),
        _END_MS,
    )
    res2 = run_stage(
        "refit",
        _job(tmp_path / "s2", with_buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    assert res2["reason"] == "gated"
    r2 = _refit_json(res2)

    assert r1["artefact"]["states"] == r2["artefact"]["states"]
    assert r1["fit_runs"] == r2["fit_runs"]
    assert r1["n_added"] == r2["n_added"]


def test_refit_holdout_boundary_run_is_not_a_fit_run(tmp_path: Path) -> None:
    """A run starting exactly at the first holdout day's 00:00 is a holdout run;
    a run on a train day is a fit run (MRG-03 adjacency)."""
    buf, bounds, ids = _plain_kettle_buffer(tmp_path)
    train_ep_start = bounds[3] + 1_800_000  # episode start on a train day
    boundary_ep_start = bounds[15]  # exactly 00:00 of the first holdout day
    # The detected episode start is one grid step before the step sample, so inject
    # each step one grid step after the wanted episode start.
    _inject_grid_run(buf, ids, train_ep_start + 30_000, 2250.0)
    _inject_grid_run(buf, ids, boundary_ep_start + 30_000, 2250.0)

    res = run_stage(
        "refit", _job(tmp_path / "s", buf, bounds, _current_artefact(), [])
    )
    starts = _fit_starts(_refit_json(res))
    assert train_ep_start in starts
    assert boundary_ep_start not in starts


def test_refit_dedups_a_run_claimed_by_device_and_candidate(tmp_path: Path) -> None:
    """A run claimed by both the device and a merged candidate is fitted once:
    it appears once in fit_runs and counts in n_already_counted, not n_added."""
    buf, bounds, _ids = _plain_kettle_buffer(tmp_path)
    res = run_stage(
        "refit",
        _job(tmp_path / "s", buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    refit = _refit_json(res)
    starts = _fit_starts(refit)
    assert len(starts) == len(set(starts))  # no double count
    assert refit["n_added"] == 0
    assert refit["n_already_counted"] == len(starts)
    assert refit["added_first_ms"] is None and refit["added_last_ms"] is None


def test_refit_insufficient_data_few_pre_holdout_days(tmp_path: Path) -> None:
    """A buffer with fewer than 2 pre-holdout days returns insufficient_data."""
    buf = tmp_path / "buf_short.sqlite"
    build_buffer(buf, SynthSpec(days=3), _END_MS)
    bounds = utc_day_bounds(_END_MS, 3)
    res = run_stage(
        "refit", _job(tmp_path / "s", buf, bounds, _current_artefact(), [])
    )
    assert res["reason"] == "insufficient_data"
    assert res["passed"] is False
    refit = _refit_json(res)
    assert refit["reason"] == "insufficient_data"
    assert "artefact" not in refit


def test_refit_insufficient_data_key_set_identical(tmp_path: Path) -> None:
    """Every insufficient_data exit writes the one interfaces key set."""
    expected_keys = {
        "reason",
        "passed",
        "gate",
        "current_S",
        "new_S",
        "holdout_days",
        "step_ms",
        "fit_cutoff_ms",
        "n_added",
        "n_already_counted",
        "added_first_ms",
        "added_last_ms",
        "fit_runs",
    }

    # Exit 1: split_days raises ValueError (fewer than 2 pre-holdout days).
    short = tmp_path / "short.sqlite"
    build_buffer(short, SynthSpec(days=3), _END_MS)
    res = run_stage(
        "refit",
        _job(tmp_path / "s1", short, utc_day_bounds(_END_MS, 3), _current_artefact(), []),
    )
    refit = _refit_json(res)
    assert set(refit.keys()) == expected_keys
    assert refit["gate"] is None
    assert refit["current_S"] is None and refit["new_S"] is None
    assert refit["n_added"] == 0 and refit["n_already_counted"] == 0
    assert refit["fit_runs"] == []

    # Exit 2: no validation-block row (a kettleless validation window).
    gap = tmp_path / "gap.sqlite"
    build_buffer(
        gap, SynthSpec(days=10, kettle_w=2000.0, kettle_s=180), _END_MS - 12 * _DAY_MS
    )
    build_buffer(
        gap, SynthSpec(days=12, kettle_per_day=(0, 0)), _END_MS
    )
    res2 = run_stage(
        "refit",
        _job(tmp_path / "s2", gap, utc_day_bounds(_END_MS, 22), _current_artefact(), []),
    )
    refit2 = _refit_json(res2)
    assert set(refit2.keys()) == expected_keys
    assert refit2["reason"] == "insufficient_data"
    # The direct helper is the one builder of every insufficient_data verdict.
    direct = worker._refit_insufficient(holdout_days=7, step_ms=30_000)
    assert set(direct.keys()) == expected_keys


def test_refit_requires_a_holdout_of_at_least_one_day(tmp_path: Path) -> None:
    """A refit job without holdout_calendar_days, or with 0, ends the stage with
    an error — it never fits on the holdout (MRG-03, T-14-31)."""
    buf, bounds = _two_level_kettle_buffer(tmp_path)
    with pytest.raises(KeyError):
        run_stage(
            "refit",
            _job(
                tmp_path / "s1",
                buf,
                bounds,
                _current_artefact(),
                [_extra_artefact()],
                holdout_calendar_days=None,
            ),
        )
    with pytest.raises(ValueError):
        run_stage(
            "refit",
            _job(
                tmp_path / "s2",
                buf,
                bounds,
                _current_artefact(),
                [_extra_artefact()],
                holdout_calendar_days=0,
            ),
        )


# ---------------------------------------------------------------------------
# MRG-03: competitive same-holdout A/B and the covered-holdout check
# (Plan 14-02 Task 1)
# ---------------------------------------------------------------------------


def _inject_night_runs(
    buf: Path,
    channel_ids: dict[str, int],
    runs: list[tuple[int, float, int]],
) -> None:
    """Write grid runs at night, one DB open (solar is 0, so rise = level - base ~250)."""
    db = BufferDB(str(buf))
    db.open()
    grid_ch = int(channel_ids[ENTITY_GRID])
    rows: list[tuple[int, int, int]] = []
    for start_ms, level_w, dur_s in runs:
        for i in range(dur_s // 30):
            rows.append((start_ms + i * 30_000, grid_ch, int(level_w)))
        rows.append((start_ms + dur_s * 1000, grid_ch, 250))
    db.write_batch(rows)
    db.close_clean()


def _daily_runs(
    bounds: list[int], hour: int, level_w: float, *, days: int = 22
) -> list[tuple[int, float, int]]:
    return [(bounds[d] + hour * 3_600_000, level_w, 180) for d in range(days)]


def _mark_grid_missing_after(buf: Path, channel_ids: dict[str, int], ts: int) -> None:
    """Append a NULL grid row at ``ts``; resample_zoh then holds NaN from there on.

    A NULL grid row makes the residual NaN until the next non-NULL grid row, so
    every whole day from ``ts`` on reads under MIN_DAY_COVERAGE (the D-21 covered
    notion) — used to build a buffer with too few covered holdout days.
    """
    db = BufferDB(str(buf))
    db.open()
    db.write_batch([(ts, int(channel_ids[ENTITY_GRID]), None)])
    db.close_clean()


def _ab_buffer(
    tmp_path: Path, *, competitor_w: float, candidate_w: float, competitor_runs: int = 2
) -> tuple[Path, list[int]]:
    """Device at 2000 W (synth) plus injected nightly competitor and candidate runs.

    The competitor and candidate grid runs are injected at night (02:00+, solar 0)
    so the measured rise is ``level - base``; the candidate artefact widens the
    union's rise box up toward ``candidate_w``.
    """
    buf = tmp_path / "buf_ab.sqlite"
    data = build_buffer(
        buf, SynthSpec(days=22, kettle_w=2000.0, kettle_s=180, seed=7), _END_MS
    )
    bounds = utc_day_bounds(_END_MS, 22)
    runs: list[tuple[int, float, int]] = []
    for h in range(competitor_runs):
        runs += _daily_runs(bounds, 2 + h, competitor_w + 250.0)
    runs += _daily_runs(bounds, 5, candidate_w + 250.0)
    _inject_night_runs(buf, data.channel_ids, runs)
    return buf, bounds


def _band_artefact(sig_id: str, center_w: float) -> dict:
    """A single-state switched artefact with a tight box around ``center_w``."""
    return _artefact(
        sig_id, _box(center_w - 100.0, center_w, center_w + 100.0), _box(170, 180, 190)
    )


def test_refit_ab_failed_when_union_steals_a_competitor_run(tmp_path: Path) -> None:
    """A union that widens the device box over a competing confirmed device's
    holdout runs is refused: reason ab_failed, with the A/B conflict energy up."""
    buf, bounds = _ab_buffer(tmp_path, competitor_w=2400.0, candidate_w=2600.0)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "s",
            buf,
            bounds,
            _current_artefact(),
            [_band_artefact("sig-extra", 2600.0)],
            competitors=[_band_artefact("sig-comp", 2400.0)],
        ),
    )
    assert res["reason"] == "ab_failed"
    assert res["passed"] is False
    refit = _refit_json(res)
    assert refit["reason"] == "ab_failed"
    assert "artefact" not in refit
    ab = refit["ab"]
    assert ab["new_conflict_wh"] > ab["current_conflict_wh"]
    assert ab["new_S"] >= ab["current_S"]


def test_refit_gated_with_a_competitor_elsewhere(tmp_path: Path) -> None:
    """A clean merge with a competitor far away passes with its A/B recorded."""
    buf, bounds = _ab_buffer(tmp_path, competitor_w=3000.0, candidate_w=2050.0)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "s",
            buf,
            bounds,
            _current_artefact(),
            [_band_artefact("sig-extra", 2050.0)],
            competitors=[_band_artefact("sig-comp", 3000.0)],
        ),
    )
    assert res["reason"] == "gated"
    refit = _refit_json(res)
    assert refit["ab"]["new_conflict_wh"] == 0.0
    assert refit["ab"]["new_S"] >= refit["ab"]["current_S"]


def test_refit_four_covered_holdout_days_is_insufficient(tmp_path: Path) -> None:
    """A holdout covered on 4 days (< MIN_COVERED_HOLDOUT_DAYS) is insufficient_data."""
    buf = tmp_path / "buf_4h.sqlite"
    data = build_buffer(buf, SynthSpec(days=19), _END_MS - 3 * _DAY_MS)
    bounds = utc_day_bounds(_END_MS, 22)
    # Days 19-21 read NaN from here on, so only holdout days 15-18 are covered.
    _mark_grid_missing_after(buf, data.channel_ids, bounds[19] + 300_000)
    res = run_stage(
        "refit",
        _job(tmp_path / "s", buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    assert res["reason"] == "insufficient_data"
    refit = _refit_json(res)
    assert refit["reason"] == "insufficient_data"
    assert "ab" not in refit


def test_refit_five_covered_holdout_days_is_evaluated(tmp_path: Path) -> None:
    """A holdout covered on 5 days is evaluated (not insufficient_data)."""
    buf = tmp_path / "buf_5h.sqlite"
    data = build_buffer(buf, SynthSpec(days=20), _END_MS - 2 * _DAY_MS)
    bounds = utc_day_bounds(_END_MS, 22)
    # Days 20-21 read NaN from here on, so holdout days 15-19 are covered (5).
    _mark_grid_missing_after(buf, data.channel_ids, bounds[20] + 300_000)
    res = run_stage(
        "refit",
        _job(tmp_path / "s", buf, bounds, _current_artefact(), [_extra_artefact()]),
    )
    assert res["reason"] != "insufficient_data"


def test_refit_gate_failure_wins_over_an_ab_failure(tmp_path: Path) -> None:
    """A failing D-17 gate reports gate_failed even when a competitor is present
    (the A/B never runs, so no `ab` key)."""
    buf, bounds = _short_train_buffer(tmp_path)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "s",
            buf,
            bounds,
            _current_artefact(),
            [_extra_short_artefact()],
            competitors=[_band_artefact("sig-comp", 2400.0)],
        ),
    )
    assert res["reason"] == "gate_failed"
    refit = _refit_json(res)
    assert "ab" not in refit


def test_refit_covered_days_check_precedes_the_gate(tmp_path: Path) -> None:
    """4 covered holdout days AND a union the D-17 gate rejects -> insufficient_data,
    never gate_failed (the covered-holdout check runs before the gate)."""
    buf = tmp_path / "buf_short4.sqlite"
    build_buffer(
        buf,
        SynthSpec(days=10, kettle_w=2150.0, kettle_s=60, kettle_per_day=(3, 4)),
        _END_MS - 12 * _DAY_MS,
    )
    data = build_buffer(
        buf,
        SynthSpec(days=9, kettle_w=2000.0, kettle_s=180, kettle_per_day=(2, 3)),
        _END_MS - 3 * _DAY_MS,
    )
    bounds = utc_day_bounds(_END_MS, 22)
    _mark_grid_missing_after(buf, data.channel_ids, bounds[19] + 300_000)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "s",
            buf,
            bounds,
            _current_artefact(),
            [_extra_short_artefact()],
        ),
    )
    assert res["reason"] == "insufficient_data"
    assert _refit_json(res)["reason"] == "insufficient_data"


def test_refit_ab_shape_and_rounding(tmp_path: Path) -> None:
    """A gated verdict's ab has exactly the four keys, each a 5-decimal float."""
    buf, bounds = _ab_buffer(tmp_path, competitor_w=3000.0, candidate_w=2050.0)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "s",
            buf,
            bounds,
            _current_artefact(),
            [_band_artefact("sig-extra", 2050.0)],
            competitors=[_band_artefact("sig-comp", 3000.0)],
        ),
    )
    ab = _refit_json(res)["ab"]
    assert set(ab) == {"current_S", "new_S", "current_conflict_wh", "new_conflict_wh"}
    for value in ab.values():
        assert isinstance(value, float)
        assert value == round(value, 5)


def test_refit_dedups_competitors_and_drops_self(tmp_path: Path) -> None:
    """A competitor listed twice, or one carrying the target's signature id, gives
    the same verdict and ab as the deduplicated list."""
    buf, bounds = _ab_buffer(tmp_path, competitor_w=3000.0, candidate_w=2050.0)
    comp = _band_artefact("sig-comp", 3000.0)
    current = _current_artefact()
    base = _refit_json(
        run_stage(
            "refit",
            _job(
                tmp_path / "s1",
                buf,
                bounds,
                current,
                [_band_artefact("sig-extra", 2050.0)],
                competitors=[comp],
            ),
        )
    )
    dup = _refit_json(
        run_stage(
            "refit",
            _job(
                tmp_path / "s2",
                buf,
                bounds,
                current,
                [_band_artefact("sig-extra", 2050.0)],
                competitors=[comp, comp, current],
            ),
        )
    )
    assert base["reason"] == dup["reason"]
    assert base["ab"] == dup["ab"]


# ---------------------------------------------------------------------------
# MRG-04: retention gate, multimodality flag and the preview figures
# (Plan 14-02 Task 2)
# ---------------------------------------------------------------------------

_MERGE_FIGURE_KEYS = {"ab", "kept_x", "kept_y", "multimodal"}


def _retention_buffer(tmp_path: Path) -> tuple[Path, list[int]]:
    """A device at 2000 W (1 run/day) plus a dominant added load at 2600 W.

    40 injected 2600 W runs on each train day (days 0-9) dominate the union's rise
    distribution (the device's 10 train rows are < 5 %), so the refit's box shifts
    up to the 2600 cluster and no longer claims the device's 2000 W rows on blocks
    0/1: kept_x 0 of kept_y. The validation/holdout days carry 2600 W runs, so the
    D-17 gate and the A/B still pass (the refit claims those runs), leaving
    retention_failed as the reason.
    """
    buf = tmp_path / "buf_retention.sqlite"
    data = build_buffer(
        buf,
        SynthSpec(days=22, kettle_w=2000.0, kettle_s=180, kettle_per_day=(1, 1), seed=7),
        _END_MS,
    )
    bounds = utc_day_bounds(_END_MS, 22)
    runs: list[tuple[int, float, int]] = []
    for d in range(10):  # train days 0-9: 40 runs/day, 5 min apart from 00:00
        for k in range(40):
            runs.append((bounds[d] + k * 300_000, 2600.0 + 250.0, 180))
    for d in range(10, 22):  # val + holdout: 3 runs/day at 01:00-03:00
        for k in range(3):
            runs.append((bounds[d] + (1 + k) * 3_600_000, 2600.0 + 250.0, 180))
    _inject_night_runs(buf, data.channel_ids, runs)
    return buf, bounds


def _assert_merge_figures(refit: dict) -> None:
    ab = refit["ab"]
    assert set(ab) == {"current_S", "new_S", "current_conflict_wh", "new_conflict_wh"}
    for value in ab.values():
        assert isinstance(value, float)
        assert value == round(value, 5)
    assert isinstance(refit["kept_x"], int)
    assert isinstance(refit["kept_y"], int)
    assert isinstance(refit["multimodal"], bool)


def test_refit_retention_gate_boundary() -> None:
    """kept_x/kept_y exactly 80 % passes and one row fewer fails; integer arithmetic."""
    assert worker._retention_passes(8, 10) is True
    assert worker._retention_passes(7, 10) is False
    assert worker._retention_passes(80, 100) is True
    assert worker._retention_passes(79, 100) is False
    assert worker._retention_passes(0, 0) is True  # no rows to retain passes


def test_refit_retention_failed_and_multimodal_true(tmp_path: Path) -> None:
    """A refit that stops claiming the device's pre-holdout rows fails retention
    (kept_x < kept_y) even though the A/B passes; the added runs look like a
    second mode but that flag alone never changes the verdict."""
    buf, bounds = _retention_buffer(tmp_path)
    res = run_stage(
        "refit",
        _job(
            tmp_path / "s",
            buf,
            bounds,
            _current_artefact(),
            [_band_artefact("sig-extra", 2600.0)],
        ),
    )
    assert res["reason"] == "retention_failed"
    refit = _refit_json(res)
    assert refit["reason"] == "retention_failed"
    assert "artefact" not in refit
    assert refit["kept_x"] < refit["kept_y"]
    assert 100 * refit["kept_x"] < 80 * refit["kept_y"]
    assert refit["multimodal"] is True
    _assert_merge_figures(refit)


def test_refit_multimodal_false_with_no_added_runs(tmp_path: Path) -> None:
    """No added rows -> multimodal false and n_added 0."""
    buf, bounds, _ids = _plain_kettle_buffer(tmp_path)
    refit = _refit_json(
        run_stage(
            "refit", _job(tmp_path / "s", buf, bounds, _current_artefact(), [])
        )
    )
    assert refit["n_added"] == 0
    assert refit["multimodal"] is False


def test_refit_multimodal_false_when_bands_overlap() -> None:
    """Multimodal is true only when a feature's p10-p90 bands are disjoint; bands
    that overlap in both rise_w and dur_s read false."""
    table = {
        "rise_w": np.array(
            [1900.0, 1950.0, 2000.0, 2050.0, 2100.0, 2150.0, 2200.0, 2250.0]
        ),
        "dur_s": np.array([180.0] * 8),
    }
    claimed = [0, 1, 2, 3]  # rise 1900-2050
    overlap = [2, 3, 4, 5]  # rise 2000-2150 -> overlapping band
    separate = [6, 7]  # rise 2200-2250 -> disjoint band
    assert worker._multimodal(overlap, claimed, table) is False
    assert worker._multimodal(separate, claimed, table) is True
    assert worker._multimodal([], claimed, table) is False
    assert worker._multimodal(overlap, [], table) is False


def test_refit_verdict_shape_gated_ab_retention(tmp_path: Path) -> None:
    """gated, ab_failed and retention_failed each carry ab + kept_x + kept_y + multimodal."""
    gbuf, gbounds = _ab_buffer(tmp_path, competitor_w=3000.0, candidate_w=2050.0)
    gated = _refit_json(
        run_stage(
            "refit",
            _job(
                tmp_path / "g",
                gbuf,
                gbounds,
                _current_artefact(),
                [_band_artefact("sig-extra", 2050.0)],
                competitors=[_band_artefact("sig-comp", 3000.0)],
            ),
        )
    )
    assert gated["reason"] == "gated"
    _assert_merge_figures(gated)

    abuf, abounds = _ab_buffer(tmp_path, competitor_w=2400.0, candidate_w=2600.0)
    ab_failed = _refit_json(
        run_stage(
            "refit",
            _job(
                tmp_path / "a",
                abuf,
                abounds,
                _current_artefact(),
                [_band_artefact("sig-extra", 2600.0)],
                competitors=[_band_artefact("sig-comp", 2400.0)],
            ),
        )
    )
    assert ab_failed["reason"] == "ab_failed"
    _assert_merge_figures(ab_failed)

    rbuf, rbounds = _retention_buffer(tmp_path)
    retention = _refit_json(
        run_stage(
            "refit",
            _job(
                tmp_path / "r",
                rbuf,
                rbounds,
                _current_artefact(),
                [_band_artefact("sig-extra", 2600.0)],
            ),
        )
    )
    assert retention["reason"] == "retention_failed"
    _assert_merge_figures(retention)


def test_refit_gate_failed_carries_no_merge_figures(tmp_path: Path) -> None:
    """A gate_failed verdict carries neither ab nor kept_x/kept_y/multimodal."""
    buf, bounds = _short_train_buffer(tmp_path)
    refit = _refit_json(
        run_stage(
            "refit",
            _job(tmp_path / "s", buf, bounds, _current_artefact(), [_extra_short_artefact()]),
        )
    )
    assert refit["reason"] == "gate_failed"
    assert _MERGE_FIGURE_KEYS.isdisjoint(refit)


def test_refit_insufficient_data_carries_no_merge_figures(tmp_path: Path) -> None:
    """Every insufficient_data exit has one key set and none of the merge figures."""
    # Exit: split (fewer than two pre-holdout days).
    short = tmp_path / "short.sqlite"
    build_buffer(short, SynthSpec(days=3), _END_MS)
    split_exit = _refit_json(
        run_stage(
            "refit",
            _job(tmp_path / "s1", short, utc_day_bounds(_END_MS, 3), _current_artefact(), []),
        )
    )
    assert split_exit["reason"] == "insufficient_data"
    assert _MERGE_FIGURE_KEYS.isdisjoint(split_exit)

    # Exit: covered holdout days (4 < MIN_COVERED_HOLDOUT_DAYS).
    cov = tmp_path / "cov.sqlite"
    data = build_buffer(cov, SynthSpec(days=19), _END_MS - 3 * _DAY_MS)
    bounds = utc_day_bounds(_END_MS, 22)
    _mark_grid_missing_after(cov, data.channel_ids, bounds[19] + 300_000)
    cov_exit = _refit_json(
        run_stage(
            "refit",
            _job(tmp_path / "s2", cov, bounds, _current_artefact(), [_extra_artefact()]),
        )
    )
    assert cov_exit["reason"] == "insufficient_data"
    assert _MERGE_FIGURE_KEYS.isdisjoint(cov_exit)

    # Every exit shares one shape: the non-finite exit (which cannot be triggered
    # from a synthetic buffer) routes through the same _refit_insufficient helper,
    # so pinning the helper's key set covers it too.
    assert set(split_exit) == set(cov_exit)
    assert set(worker._refit_insufficient(holdout_days=7, step_ms=30_000)) == set(split_exit)
