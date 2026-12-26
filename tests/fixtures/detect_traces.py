"""Synthetic gridded residual builders and switched artefact dicts for detector tests."""

from collections.abc import Mapping, Sequence

import numpy as np

from custom_components.powerguesser.engine.model import Role


def grid_trace(n: int, base_w: float = 250.0, noise_w: float = 15.0, seed: int = 7) -> np.ndarray:
    """Noisy base-load residual series of n 30 s grid samples."""
    rng = np.random.default_rng(seed)
    return base_w + rng.normal(0.0, noise_w, size=n)


def random_series(seed: int, n: int, base_w: float = 250.0) -> np.ndarray:
    """Random series with steps, split steps, opposite spikes and NaN runs."""
    rng = np.random.default_rng(seed)
    r = grid_trace(n, base_w=base_w, noise_w=20.0, seed=seed)
    n_steps = int(rng.integers(1, 6))
    for _ in range(n_steps):
        start = int(rng.integers(0, max(1, n - 6)))
        w = float(rng.uniform(50.0, 3000.0))
        kind = int(rng.integers(0, 4))
        if kind == 0 and start + 2 < n:
            # split step across two samples
            r[start + 1] += w * 0.45
            r[start + 2] += w * 0.55
            end = int(rng.integers(start + 3, min(n, start + 40)))
            r[end:] -= w
        elif kind == 1 and start + 3 < n:
            # single-sample opposite-sign alignment spike
            r[start + 1] += w
            r[start + 2 : start + 3] -= w
        elif kind == 2 and start + 2 < n:
            # NaN run of 1..4 samples
            gap = int(rng.integers(1, 5))
            r[start + 1 : start + 1 + gap] = np.nan
        else:
            dur = int(rng.integers(1, 30))
            r[start + 1 : min(n, start + 1 + dur)] += w
            end = min(n - 1, start + 1 + dur)
            r[end:] -= w
    return r


def add_run(r: np.ndarray, start_i: int, n_samples: int, w: float) -> None:
    """Add a rectangular run of w W so start_i is the pre-edge sample (pair_switched style)."""
    r[start_i + 1 : start_i + 1 + n_samples] += w


def cycling_run(
    r: np.ndarray,
    start_i: int,
    on_samples: int,
    off_samples: int,
    cycles: int,
    w: float,
) -> int:
    """Add thermostat-style on/off cycles; return the index after the last cycle."""
    i = start_i
    for _ in range(cycles):
        if i + 1 >= len(r):
            break
        add_run(r, i, on_samples, w)
        i += on_samples
        i += off_samples
    return i


def single_phase_load_trace(
    phase: str,
    *,
    magnitude_w: float = 2000.0,
    n: int = 40,
    start_i: int = 10,
    on_samples: int = 8,
    base_w: float = 250.0,
    phase_base_w: float = 100.0,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """One single-phase load switches on and off (D-16 scan, synthetic powers).

    The residual rises by ``magnitude_w`` at ``start_i + 1`` and so does only
    the named phase; the other two phases stay flat.  Returns ``(residual,
    phases)`` for ``OnlineDetector.step``.
    """
    if phase not in ("l1", "l2", "l3"):
        raise ValueError(f"unknown phase {phase!r}")
    r = np.full(n, base_w, dtype=np.float64)
    add_run(r, start_i, on_samples, magnitude_w)
    phases = {
        name: np.full(n, phase_base_w, dtype=np.float64)
        for name in ("l1", "l2", "l3")
    }
    phases[phase][start_i + 1 : start_i + 1 + on_samples] += magnitude_w
    return r, phases


def staggered_single_phase_trace(
    *,
    magnitude_w: float = 700.0,
    n: int = 50,
    start_i: int = 10,
    base_w: float = 250.0,
    phase_base_w: float = 100.0,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """L1, L2 and L3 single-phase loads each start one reading apart (D-16).

    Every phase carries the same ``magnitude_w`` load; they start at
    ``start_i + 1``, ``start_i + 2`` and ``start_i + 3`` and stay on.  The
    merged span-2 edge from the first two starts reads (1, 0, 0) first and
    (1/2, 1/2, 0) whole-step, never one third each.
    """
    r = np.full(n, base_w, dtype=np.float64)
    phases = {
        name: np.full(n, phase_base_w, dtype=np.float64)
        for name in ("l1", "l2", "l3")
    }
    for k, name in enumerate(("l1", "l2", "l3")):
        first = start_i + 1 + k
        r[first:] += magnitude_w
        phases[name][first:] += magnitude_w
    return r, phases


def staggered_third_phase_trace(
    *,
    n: int = 40,
    start_i: int = 10,
    on_samples: int = 18,
    first_w: float = 900.0,
    rest_w: float = 1100.0,
    base_w: float = 250.0,
    phase_base_w: float = 100.0,
    l1_jump_w: float = 2000.0,
    l3_jump_w: float = 1000.0,
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Merged span-2 rise with the third phase starting one reading later.

    The first difference reads (1, 0, 0) (L1 only); the whole step reads
    (2/3, 0, 1/3) (L1 and L3).  L2 never moves.  Synthetic powers only.
    """
    r = np.full(n, base_w, dtype=np.float64)
    r[start_i + 1] = base_w + first_w
    r[start_i + 2 : start_i + 2 + on_samples] = base_w + first_w + rest_w
    l1 = np.full(n, phase_base_w, dtype=np.float64)
    l2 = np.full(n, phase_base_w, dtype=np.float64)
    l3 = np.full(n, phase_base_w, dtype=np.float64)
    l1[start_i + 1 :] += l1_jump_w
    l3[start_i + 2 :] += l3_jump_w
    return r, {"l1": l1, "l2": l2, "l3": l3}


def short_kettle_rows(
    *,
    n: int = 16,
    grid_s: int = 30,
    on_i: int = 8,
    base_w: float = 250.0,
    kettle_w: float = 2000.0,
    plug_w: float = 100.0,
    start_ms: int = 1_800_000_000_000,
    lead_s: float = 10.0,
) -> dict:
    """Synthetic 64 s Kettle run (two samples on) with a plug changing nearby.

    The raw rows feed ``engine/residual.py``'s rules: a grid gross array, one
    metered plug that steps on just after a grid point and back off at the
    fall, meter rows at the grid times and emit times ``lead_s`` earlier (a
    regular emitter that leads the grid).  The kettle is two 30 s samples on
    (64 s of real run); the plug 100 W change keeps every residual inside the
    Kettle artefact's boxes so each rule's residual can be detected.
    """
    grid_ms = int(grid_s) * 1000
    grid_ts = [int(start_ms) + i * grid_ms for i in range(n)]
    gross = [
        float(base_w) + (float(kettle_w) if i in (on_i, on_i + 1) else 0.0)
        for i in range(n)
    ]
    t_on = grid_ts[on_i]
    t_off = grid_ts[on_i + 2]
    seed = int(start_ms) - grid_ms
    plugs = {
        "plug": [
            (seed, 0.0),
            # On before the leading emit of the first kettle sample, off between
            # the leading emit and the grid time of the first off sample.
            (t_on - 12_000, float(plug_w)),
            (t_on - 11_000, float(plug_w)),
            (t_off - 8_000, 0.0),
            (t_off - 7_000, 0.0),
        ]
    }
    emit_times_ms = [t - int(lead_s * 1000) for t in grid_ts]
    meter_rows = {"grid": [(t, gross[i]) for i, t in enumerate(grid_ts)]}
    return {
        "grid_ms": grid_ms,
        "start_ms": int(start_ms),
        "grid_ts": grid_ts,
        "gross": np.array(gross, dtype=np.float64),
        "plugs": plugs,
        "plug_first_ms": {"plug": seed},
        "emit_times_ms": emit_times_ms,
        "meter_rows": meter_rows,
        "entity_roles": {"grid": Role.GRID},
    }


def short_kettle_artefact(dur: Sequence[float] = (50.0, 64.0, 120.0)) -> dict:
    """A switched Kettle state whose duration box covers a 64 s (two-sample) run."""
    return switched_artefact(
        "kettle-short",
        rise=(1800.0, 2000.0, 2200.0),
        fall=(-2200.0, -2000.0, -1800.0),
        dur=dur,
        plateau=(1800.0, 2000.0, 2200.0),
        grid_s=30,
        threshold_w=120.0,
    )


def switched_state(
    name: str,
    rise: Sequence[float],
    fall: Sequence[float],
    dur: Sequence[float],
    plateau: Sequence[float],
    *,
    phase_share: Mapping[str, tuple[float, float]] | None = None,
) -> dict:
    """One switched state dict (for multi-state detector artefacts, DET-09 tests)."""
    return {
        "name": name,
        "rise_w": {"lo": float(rise[0]), "p50": float(rise[1]), "hi": float(rise[2])},
        "fall_w": {"lo": float(fall[0]), "p50": float(fall[1]), "hi": float(fall[2])},
        "dur_s": {"lo": float(dur[0]), "p50": float(dur[1]), "hi": float(dur[2])},
        "plateau_w": {
            "lo": float(plateau[0]),
            "p50": float(plateau[1]),
            "hi": float(plateau[2]),
        },
        "phase_share": (
            {k: [float(v[0]), float(v[1])] for k, v in phase_share.items()}
            if phase_share is not None
            else None
        ),
    }


def oven_like_artefact() -> dict:
    """A synthetic state with a long minimum duration (rise 1820-2256, dur 2399-9516 s)."""
    return switched_artefact(
        "oven-like",
        rise=(1820.0, 2038.0, 2256.0),
        fall=(-2256.0, -2038.0, -1820.0),
        dur=(2399.0, 5000.0, 9516.0),
        plateau=(1820.0, 2038.0, 2256.0),
    )


def ramp_off_trace(
    *,
    grid_s: int = 10,
    step_w: float = 650.0,
    base_w: float = 400.0,
    n_pre: int = 8,
    n_hold: int = 6,
    splits: Sequence[float] = (0.13, 0.57, 0.30),
    n_tail: int = 40,
) -> tuple[np.ndarray, dict[str, int]]:
    """Synthetic switched load with a one-reading switch-on and an off ramp (D-29).

    ``n_pre`` base-load samples come first, so sample ``n_pre`` is the first
    sample of the full ``base_w + step_w`` run (the rise's pre-edge sample is
    ``n_pre - 1``).  After ``n_hold`` full-power samples each value in
    ``splits`` moves the level by ``-split * step_w`` (a negative split is a
    small rise inside the ramp), then the final level is held for ``n_tail``
    samples.

    Generic synthetic look-alikes of the two ramp shapes in GitHub issue #1,
    not the reporter's values (D-20): run 1's monotone 3-transition shape is
    ``splits=(0.13, 0.57, 0.30)``; run 2's non-monotone 4-transition shape
    (ending below the pre-run level) is ``splits=(0.32, -0.01, 0.09, 0.72)``.
    ``grid_s`` only labels the trace (the caller steps the detector with it).

    Returns ``(residual, marks)`` with ``marks`` giving the first high sample
    (``on_i``), the last full-power sample (``ramp_start``, the pre-edge of the
    first transition) and the first settled sample after the ramp
    (``ramp_end``).
    """
    if grid_s <= 0:
        raise ValueError("grid_s must be positive")
    values: list[float] = [float(base_w)] * int(n_pre)
    values += [float(base_w) + float(step_w)] * int(n_hold)
    level = float(base_w) + float(step_w)
    for split in splits:
        level -= float(split) * float(step_w)
        values.append(level)
    values += [level] * int(n_tail)
    on_i = int(n_pre)
    ramp_start = on_i + int(n_hold)
    marks = {
        "on_i": on_i,
        "ramp_start": ramp_start,
        "ramp_end": ramp_start + len(splits),
    }
    return np.array(values, dtype=np.float64), marks


def ramp_off_artefact(
    *,
    grid_s: int = 10,
    step_w: float = 650.0,
    dur: Sequence[float] = (300.0, 600.0, 900.0),
    threshold_w: float = 120.0,
) -> dict:
    """A switched state of about ``step_w`` W whose fall box is tight (D-29)."""
    return switched_artefact(
        "ramp-dev",
        rise=(step_w - 100.0, step_w, step_w + 100.0),
        fall=(-(step_w + 100.0), -step_w, -(step_w - 100.0)),
        dur=dur,
        plateau=(step_w - 100.0, step_w, step_w + 100.0),
        grid_s=grid_s,
        threshold_w=threshold_w,
    )


def base_load_switched_artefact(
    sig_id: str = "base-load-dev",
    *,
    step_w: float = 600.0,
    grid_s: int = 30,
    threshold_w: float = 120.0,
) -> dict:
    """A switched device whose base load exceeds 0.5 x its min_step (DET-11 Z2).

    With ``step_w`` 600 W and a 430 W household base load the old absolute
    unknown exit (0.5 x 600 = 300 W) can never fire; synthetic only (D-20).
    """
    return switched_artefact(
        sig_id,
        rise=(step_w - 50.0, step_w, step_w + 50.0),
        fall=(-(step_w + 50.0), -step_w, -(step_w - 50.0)),
        dur=(600.0, 900.0, 1800.0),
        plateau=(step_w - 50.0, step_w, step_w + 50.0),
        grid_s=grid_s,
        threshold_w=threshold_w,
    )


def switched_artefact(
    sig_id: str,
    rise: Sequence[float] = (1900.0, 2000.0, 2100.0),
    fall: Sequence[float] = (-2100.0, -2000.0, -1900.0),
    dur: Sequence[float] = (120.0, 180.0, 300.0),
    plateau: Sequence[float] = (1900.0, 2000.0, 2100.0),
    *,
    grid_s: int = 30,
    threshold_w: float = 120.0,
    phase_share: Mapping[str, tuple[float, float]] | None = None,
) -> dict:
    """Build a SignatureArtefact v1 switched dict (scores with train/val shares)."""
    states = [
        {
            "name": "on",
            "rise_w": {"lo": float(rise[0]), "p50": float(rise[1]), "hi": float(rise[2])},
            "fall_w": {"lo": float(fall[0]), "p50": float(fall[1]), "hi": float(fall[2])},
            "dur_s": {"lo": float(dur[0]), "p50": float(dur[1]), "hi": float(dur[2])},
            "plateau_w": {
                "lo": float(plateau[0]),
                "p50": float(plateau[1]),
                "hi": float(plateau[2]),
            },
            "phase_share": (
                {k: [float(v[0]), float(v[1])] for k, v in phase_share.items()}
                if phase_share is not None
                else None
            ),
        }
    ]
    return {
        "schema_version": 1,
        "signature_id": sig_id,
        "kind": "switched",
        "label": sig_id,
        "category": "switching",
        "extraction": {"grid_s": int(grid_s), "edge_threshold_w": float(threshold_w)},
        "states": states,
        "session": None,
        "time_prior": {},
        "constraints": {},
        "provenance": {},
        "scores": {"train": {"share": 0.5, "n": 5}, "val": {"share": 0.5, "n": 2}},
    }
