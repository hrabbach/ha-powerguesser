"""Synthetic regrid traces for the DET-13 identity tests (plan 26-16).

Generic synthetic loads only (RPL-04, D-20): a 1 s simulation, one 10 s meter
(point samples at the 10 s grid points) and the 30 s grid as its zero-order
hold. Fixed seeds make every run deterministic.

Loads (research Addendum A5, generic values):
  A  ~1.9 kW, 40 s
  B  ~1.3 kW, 40 s   (short load that collapses on the 30 s grid)
  C  ~1.5 kW, 80 s   (long load: still matches through the Jaccard pass)
  D  ~1.9 kW, 120 s  (same power as A, other duration)
  E  ~1.86 kW, 40 s  (twin of A: boxes overlap)
plus one synthetic two-stage program (D-39).
"""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from custom_components.powerguesser.engine.learning.artefact import (
    Box,
    SignatureArtefact,
    State,
)
from custom_components.powerguesser.engine.learning.compile import (
    WIDEN_FRAC,
    fit_state_boxes,
)

DAYS = 7
SEED = 2616
BASE_W = 250.0
NOISE_W = 15.0
THRESHOLD_W = 120.0
METER_STEP_S = 10
COARSE_STEP_S = 30
RUNS_PER_LOAD = 60


@dataclass(frozen=True, slots=True)
class LoadSpec:
    name: str
    power_w: float
    dur_s: float


LOADS: tuple[LoadSpec, ...] = (
    LoadSpec("A", 1900.0, 40.0),
    LoadSpec("B", 1300.0, 40.0),
    LoadSpec("C", 1500.0, 80.0),
    LoadSpec("D", 1900.0, 120.0),
    LoadSpec("E", 1860.0, 40.0),
)
TWIN_LOADS: tuple[str, ...] = ("A", "E")
SHORT_LOADS: tuple[str, ...] = ("A", "B", "E")

# (power W, duration s) stages of the synthetic program: short alternating
# stages whose segment count changes with the grid, plus a long lower stage
# that keeps the energy and duration medians close across the two grids.
PROGRAM_STAGES: tuple[tuple[float, float], ...] = (
    (800.0, 20.0),
    (200.0, 20.0),
    (800.0, 20.0),
    (300.0, 300.0),
)


@dataclass(frozen=True)
class GridTraces:
    """Episode table of one grid plus the row indices of each synthetic load."""

    step_s: int
    table: dict[str, np.ndarray]
    rows: dict[str, np.ndarray]


def _place_runs(
    specs: list[tuple[str, float, float]], rng: np.random.Generator, days: int
) -> dict[str, list[tuple[int, int, float]]]:
    """Place each load's runs in its own lane, never overlapping another load."""
    total_s = days * 86400
    slot_s = total_s // RUNS_PER_LOAD
    runs: dict[str, list[tuple[int, int, float]]] = {}
    for lane, (name, power_w, dur_s) in enumerate(specs):
        placed: list[tuple[int, int, float]] = []
        for k in range(RUNS_PER_LOAD):
            start = k * slot_s + lane * 600 + int(rng.integers(0, 300))
            dur = max(4, int(round(dur_s + rng.normal(0.0, 3.0))))
            level = float(power_w * (1.0 + rng.normal(0.0, 0.015)))
            placed.append((start, dur, level))
        runs[name] = placed
    return runs


def _sampled_signals(
    runs: dict[str, list[tuple[int, int, float]]],
    days: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray]:
    """The 10 s meter and its zero-order hold on the 30 s grid (load + base)."""
    total_s = days * 86400
    n10 = total_s // METER_STEP_S
    noise_rng = np.random.default_rng(seed + 1)
    noise_1s = noise_rng.normal(0.0, NOISE_W, total_s)
    meter_10s = BASE_W + noise_1s[::METER_STEP_S].astype(np.float64)
    for placed in runs.values():
        for start, dur, level in placed:
            first = (start + METER_STEP_S - 1) // METER_STEP_S
            last_excl = (start + dur + METER_STEP_S - 1) // METER_STEP_S
            meter_10s[first:last_excl] += level
    assert len(meter_10s) == n10
    grid_30s = meter_10s[:: (COARSE_STEP_S // METER_STEP_S)].copy()
    return meter_10s, grid_30s


def _episode_rows(
    signal: np.ndarray,
    runs: dict[str, list[tuple[int, int, float]]],
    step_s: int,
) -> tuple[list[dict[str, float | int]], dict[str, list[int]]]:
    """Ideal ground-truth episodes on one grid (one row per surviving run)."""
    rows: list[dict[str, float | int]] = []
    membership: dict[str, list[int]] = {name: [] for name in runs}
    for name, placed in runs.items():
        for start, dur, _level in placed:
            first = (start + step_s - 1) // step_s
            last = (start + dur + step_s - 1) // step_s - 1
            n = last - first + 1
            if n < 2:
                # A single-sample excursion is suppressed (short_event off).
                continue
            pre = float(signal[first - 1])
            post = float(signal[last + 1])
            span = signal[first : last + 1]
            membership[name].append(len(rows))
            rows.append(
                {
                    "start_i": int(first - 1),
                    "end_i": int(last),
                    "rise_w": float(signal[first] - pre),
                    "fall_w": float(post - signal[last]),
                    "dur_s": float(n * step_s),
                    "plateau_w": float(np.median(span) - pre),
                    "energy_wh": float(np.sum(span - pre) * (step_s / 3600.0)),
                    "kind": 0,
                }
            )
    return rows, membership


def _build_table(
    rows: list[dict[str, float | int]], step_s: int
) -> dict[str, np.ndarray]:
    n = len(rows)
    table: dict[str, np.ndarray] = {
        "start_i": np.array([int(r["start_i"]) for r in rows], dtype=np.int64),
        "end_i": np.array([int(r["end_i"]) for r in rows], dtype=np.int64),
        "rise_w": np.array([float(r["rise_w"]) for r in rows], dtype=np.float64),
        "fall_w": np.array([float(r["fall_w"]) for r in rows], dtype=np.float64),
        "dur_s": np.array([float(r["dur_s"]) for r in rows], dtype=np.float64),
        "plateau_w": np.array([float(r["plateau_w"]) for r in rows], dtype=np.float64),
        "energy_wh": np.array([float(r["energy_wh"]) for r in rows], dtype=np.float64),
        "kind": np.array([int(r["kind"]) for r in rows], dtype=np.int32),
        "block": np.zeros(n, dtype=np.int32),
    }
    if any(int(r["kind"]) == 1 for r in rows):
        # Program sessions: the segment count column replay reads directly and
        # the rle_offset its n_segments check derives from.
        ns = np.array([int(r.get("n_segments", 1)) for r in rows], dtype=np.int64)
        rle_offset = np.zeros(n + 1, dtype=np.int64)
        rle_offset[1:] = np.cumsum(ns)
        table["n_segments"] = ns
        table["rle_offset"] = rle_offset
    return table


def simulate_switched(
    *, seed: int = SEED, days: int = DAYS
) -> tuple[GridTraces, GridTraces]:
    """Return (traces_10s, traces_30s) with loads A..E."""
    rng = np.random.default_rng(seed)
    specs = [(spec.name, spec.power_w, spec.dur_s) for spec in LOADS]
    runs = _place_runs(specs, rng, days)
    meter_10s, grid_30s = _sampled_signals(runs, days, seed)
    rows_10, mem_10 = _episode_rows(meter_10s, runs, METER_STEP_S)
    rows_30, mem_30 = _episode_rows(grid_30s, runs, COARSE_STEP_S)
    traces_10 = GridTraces(
        step_s=METER_STEP_S,
        table=_build_table(rows_10, METER_STEP_S),
        rows={
            name: np.array(indices, dtype=np.int64)
            for name, indices in mem_10.items()
        },
    )
    traces_30 = GridTraces(
        step_s=COARSE_STEP_S,
        table=_build_table(rows_30, COARSE_STEP_S),
        rows={
            name: np.array(indices, dtype=np.int64)
            for name, indices in mem_30.items()
        },
    )
    return traces_10, traces_30


def _program_runs(
    rng: np.random.Generator, days: int
) -> list[tuple[int, list[tuple[int, float]]]]:
    """Place program runs; each run is a 1 s-resolved stage sequence."""
    total_s = days * 86400
    slot_s = total_s // RUNS_PER_LOAD
    runs: list[tuple[int, list[tuple[int, float]]]] = []
    for k in range(RUNS_PER_LOAD):
        start = k * slot_s + 1200 + int(rng.integers(0, 300))
        pieces: list[tuple[int, float]] = []
        for power_w, dur_s in PROGRAM_STAGES:
            jittered = max(4, int(round(dur_s + rng.normal(0.0, 3.0))))
            level = float(power_w * (1.0 + rng.normal(0.0, 0.015)))
            pieces.append((jittered, level))
        runs.append((start, pieces))
    return runs


def _program_episode_rows(
    signal: np.ndarray,
    runs: list[tuple[int, list[tuple[int, float]]]],
    step_s: int,
) -> list[dict[str, float | int]]:
    rows: list[dict[str, float | int]] = []
    for start, pieces in runs:
        total = sum(d for d, _l in pieces)
        first = (start + step_s - 1) // step_s
        last = (start + total + step_s - 1) // step_s - 1
        n = last - first + 1
        if n < 2:
            continue
        pre = float(signal[first - 1])
        span = signal[first : last + 1]
        above = span - pre
        rounded = np.round(above / 10.0) * 10.0
        n_segments = 1 + int(
            np.count_nonzero(np.abs(np.diff(rounded)) > 10.0)
        ) if len(rounded) > 1 else 0
        rows.append(
            {
                "start_i": int(first - 1),
                "end_i": int(last),
                "rise_w": 0.0,
                "fall_w": 0.0,
                "dur_s": float(n * step_s),
                "plateau_w": float(np.median(above)),
                "energy_wh": float(np.sum(above) * (step_s / 3600.0)),
                "kind": 1,
                "n_segments": n_segments,
            }
        )
    return rows


def simulate_program(
    *, seed: int = SEED + 7, days: int = DAYS
) -> tuple[GridTraces, GridTraces]:
    """Return (program_10s, program_30s) traces of the synthetic program."""
    total_s = days * 86400
    rng = np.random.default_rng(seed)
    runs = _program_runs(rng, days)
    n10 = total_s // METER_STEP_S
    noise_rng = np.random.default_rng(seed + 1)
    noise_1s = noise_rng.normal(0.0, NOISE_W, total_s)
    meter_10s = BASE_W + noise_1s[::METER_STEP_S].astype(np.float64)
    for start, pieces in runs:
        cursor = start
        for dur, level in pieces:
            first = (cursor + METER_STEP_S - 1) // METER_STEP_S
            last_excl = (cursor + dur + METER_STEP_S - 1) // METER_STEP_S
            meter_10s[first:last_excl] += level
            cursor += dur
    assert len(meter_10s) == n10
    grid_30s = meter_10s[:: (COARSE_STEP_S // METER_STEP_S)].copy()
    rows_10 = _program_episode_rows(meter_10s, runs, METER_STEP_S)
    rows_30 = _program_episode_rows(grid_30s, runs, COARSE_STEP_S)
    traces_10 = GridTraces(
        step_s=METER_STEP_S,
        table=_build_table(rows_10, METER_STEP_S),
        rows={"program": np.arange(len(rows_10), dtype=np.int64)},
    )
    traces_30 = GridTraces(
        step_s=COARSE_STEP_S,
        table=_build_table(rows_30, COARSE_STEP_S),
        rows={"program": np.arange(len(rows_30), dtype=np.int64)},
    )
    return traces_10, traces_30


def simulate_pair(
    separation_w: float,
    *,
    seed: int = SEED + 11,
    days: int = DAYS,
) -> tuple[GridTraces, GridTraces]:
    """Two 40 s loads ``separation_w`` apart in power (the separation sweep)."""
    rng = np.random.default_rng(seed)
    specs = [
        ("base", 1300.0, 40.0),
        ("near", 1300.0 + float(separation_w), 40.0),
    ]
    runs = _place_runs(specs, rng, days)
    meter_10s, grid_30s = _sampled_signals(runs, days, seed)
    rows_10, mem_10 = _episode_rows(meter_10s, runs, METER_STEP_S)
    rows_30, mem_30 = _episode_rows(grid_30s, runs, COARSE_STEP_S)
    traces_10 = GridTraces(
        step_s=METER_STEP_S,
        table=_build_table(rows_10, METER_STEP_S),
        rows={name: np.array(idx, dtype=np.int64) for name, idx in mem_10.items()},
    )
    traces_30 = GridTraces(
        step_s=COARSE_STEP_S,
        table=_build_table(rows_30, COARSE_STEP_S),
        rows={name: np.array(idx, dtype=np.int64) for name, idx in mem_30.items()},
    )
    return traces_10, traces_30


def _artefact(
    sig_id: str,
    *,
    kind: str,
    grid_s: int,
    states: tuple[State, ...],
    session: dict[str, object] | None,
    label: str,
) -> SignatureArtefact:
    return SignatureArtefact(
        schema_version=1,
        signature_id=sig_id,
        kind=kind,
        label=label,
        category="unknown",
        extraction={
            "grid_s": grid_s,
            "edge_threshold_w": THRESHOLD_W,
            "merge_samples": 2,
            "pair_tol": 0.25,
        },
        states=states,
        session=session,
        time_prior={"hour": [1 / 24] * 24, "dow": [1 / 7] * 7},
        constraints={"max_concurrent": 1},
        provenance={"run_id": "regrid-fixture", "round": 1},
        scores={"train": None, "val": None, "validated": False, "conflicts": 0},
    )


def fit_switched_artefact(
    traces: GridTraces, load_name: str, sig_id: str
) -> SignatureArtefact:
    """Fit one switched state for a load from its own episode rows."""
    indices = traces.rows[load_name]
    assert len(indices) >= 3, f"load {load_name} has too few rows on {traces.step_s} s"
    state = fit_state_boxes(traces.table, indices, THRESHOLD_W, name="on")
    return _artefact(
        sig_id,
        kind="switched",
        grid_s=traces.step_s,
        states=(state,),
        session=None,
        label=load_name,
    )


def _scaled_box(
    table: dict[str, np.ndarray],
    indices: np.ndarray,
    column: str,
    *,
    absolute_margin: float,
) -> Box:
    p5, p50, p95 = np.percentile(table[column][indices], [5, 50, 95])
    lo = float(p5) - max(absolute_margin, WIDEN_FRAC * abs(float(p5)))
    hi = float(p95) + max(absolute_margin, WIDEN_FRAC * abs(float(p95)))
    return Box(lo=round(max(0.0, lo), 1), p50=round(float(p50), 1), hi=round(hi, 1))


def fit_program_artefact(traces: GridTraces, sig_id: str) -> SignatureArtefact:
    """Fit a program artefact's session boxes from its own session rows."""
    indices = traces.rows["program"]
    energy_box = _scaled_box(
        traces.table, indices, "energy_wh", absolute_margin=THRESHOLD_W / 2.0
    )
    dur_box = _scaled_box(traces.table, indices, "dur_s", absolute_margin=0.0)
    ns_values = traces.table["n_segments"][indices].astype(np.float64)
    ns_p5, ns_p50, ns_p95 = np.percentile(ns_values, [5, 50, 95])
    ns_box = Box(
        lo=round(max(1.0, float(ns_p5) - WIDEN_FRAC * float(ns_p5)), 1),
        p50=round(float(ns_p50), 1),
        hi=round(float(ns_p95) + WIDEN_FRAC * float(ns_p95), 1),
    )
    stage_state = State(
        name="session",
        rise_w=Box(lo=0.0, p50=0.0, hi=0.0),
        fall_w=Box(lo=0.0, p50=0.0, hi=0.0),
        dur_s=Box(lo=1.0, p50=1.0, hi=float(traces.step_s)),
        plateau_w=Box(lo=0.0, p50=0.0, hi=0.0),
        phase_share=None,
    )
    stages = [
        {
            "name": f"s{k + 1}",
            "level_w": {
                "lo": round(max(0.0, lev - THRESHOLD_W / 2), 1),
                "p50": round(lev, 1),
                "hi": round(lev + THRESHOLD_W / 2, 1),
            },
            "dur_s": {
                "lo": round(dur * 0.8, 1),
                "p50": round(dur, 1),
                "hi": round(dur * 1.2, 1),
            },
            "optional": False,
        }
        for k, (lev, dur) in enumerate(PROGRAM_STAGES)
    ]
    session = {
        "energy_wh": energy_box.to_dict(),
        "dur_s": dur_box.to_dict(),
        "n_segments": ns_box.to_dict(),
        "exemplars": [],
        "stages": stages,
    }
    return _artefact(
        sig_id,
        kind="program",
        grid_s=traces.step_s,
        states=(stage_state,),
        session=session,
        label="program",
    )
