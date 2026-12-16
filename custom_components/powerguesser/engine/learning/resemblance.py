"""Read-time resemblance hint for Review (MRG-08; D-01, D-02, D-10, D-11, D-12, D-18).

The hint is computed at read time from the candidate's stored evidence and the
confirmed devices' stored evidence. It is never persisted, never cached and
never enters the candidate's stale-guard token
(``review_actions._token_payload``; MRG-09, D-10). The device pool is built once
per request and threaded through the row builder (D-06).

Distance is the digest-space distance from ``engine/capture/similar.py``
(``_nearest``): ``sqrt((dlog_step / RISE_SCALE) ** 2 + (dlog_dur / DUR_SCALE) ** 2)``.
The maths is copied rather than imported because ``similar`` imports
``..learning`` and importing it back would be circular. A candidate and a device
are compared as symmetric state sets, so one coinciding state of a two-state
artefact is never enough (assumption A3).

Rhythm and time of day act only as a veto gate, never as a term in the distance
(D-10, D-18). The gate abstains unless both sides carry a stored rhythm, so the
hint is the distance plus the evidence minimum whenever a rhythm is missing.

Accepted limits (research): the stored rhythm may lag a dismissal until the
background recompute refreshes it (Pitfall 6); a device's stored evidence may
describe an older active version (research Q4). Both are tolerable for a veto
gate on a 6 h / 5x scale. The rhythm's weekly run rate is deliberately not read
(D-18), so this module never names that key.

The module itself imports no numpy, but it reads ``RISE_SCALE``/``DUR_SCALE`` from
``digest`` and ``TOD_MIN_CONCENTRATION`` from ``evidence``, so importing it pulls
numpy and scipy in. It is Home Assistant-free and reads no wall clock.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math
from math import log, sqrt
from typing import Any

from .digest import DUR_SCALE, RISE_SCALE
from .evidence import TOD_MIN_CONCENTRATION

# The hint's own threshold, a literal equal to digest.EPS at 0.7.0b1 (D-02, D-11);
# owned here so tuning the hint never moves the capture near-twin rule.
HINT_EPS = 1.0
# D-12: the candidate's filtered run count below which the hint is hidden.
# 0.7.0b2 tuning (D-11): lowered 5 -> 4. The reference-install beta showed a
# single-state candidate (4 runs) whose state set sits well inside HINT_EPS of a
# confirmed device (distance ~0.62), so the evidence floor alone was hiding a
# correct hint. Tuned here, on the phase branch, never in the stable 0.7.0.
HINT_MIN_RUNS = 4
# D-10: a circular time-of-day centre gap above 6 h vetoes the hint.
HINT_TOD_MAX_GAP_MIN = 360
# D-10: a gap_median_s ratio above 5x vetoes the hint.
HINT_GAP_MAX_RATIO = 5.0


@dataclass(frozen=True)
class HintDevice:
    """One confirmed device offered to the hint: pairs and stored rhythm."""

    uuid: str
    name: str
    states: tuple[tuple[float, float], ...]
    rhythm: Mapping[str, Any] | None


def _positive_float(value: Any) -> float | None:
    """A finite positive float, or None (a bool, string, 0 or NaN is unusable)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        return None
    return number


def state_pairs(states: Any) -> list[tuple[float, float]]:
    """The usable ``(step_w.p50, dur_s.p50)`` pairs of artefact-style states.

    A state whose p50 is missing, not a number or not positive is skipped, the
    same rule ``similar._nearest`` applies. The ordering follows ``states``.
    """
    pairs: list[tuple[float, float]] = []
    for state in states or []:
        if not isinstance(state, Mapping):
            continue
        rise = state.get("rise_w")
        duration = state.get("dur_s")
        step = rise.get("p50") if isinstance(rise, Mapping) else None
        length = duration.get("p50") if isinstance(duration, Mapping) else None
        step_w = _positive_float(step)
        dur_s = _positive_float(length)
        if step_w is None or dur_s is None:
            continue
        pairs.append((step_w, dur_s))
    return pairs


def _log_point(step_w: float, dur_s: float) -> tuple[float, float]:
    """The scaled log-space point of one (step_w, dur_s) pair."""
    return (log(step_w) / RISE_SCALE, log(dur_s) / DUR_SCALE)


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    """The scaled log-space distance between two precomputed points."""
    return sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def _real_number(value: Any) -> float | None:
    """A finite real number, or None (a bool, string, NaN or infinity is unusable)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _tod_usable(tod: Any) -> bool:
    """A time-of-day block whose concentration is at or above the floor (D-10)."""
    if not isinstance(tod, Mapping):
        return False
    center = _real_number(tod.get("center_min"))
    concentration = _real_number(tod.get("concentration"))
    if center is None or concentration is None:
        return False
    return concentration >= TOD_MIN_CONCENTRATION


def set_distance(
    cand_pairs: Sequence[tuple[float, float]],
    dev_pairs: Sequence[tuple[float, float]],
) -> tuple[float, tuple[float, float] | None, tuple[float, float] | None] | None:
    """The candidate state set's distance to a device, or None for an empty side.

    One-directional since 0.7.0b3 (D-01, A3 amended by the 0.7.0b2 beta): every
    candidate state takes its nearest device state and ``d`` is the max of those
    minima, so a candidate state with no device counterpart within HINT_EPS makes
    ``d`` infinite. A device state with no candidate counterpart is **not**
    required: a candidate that reproduces one state of a multi-state device still
    resembles it. The symmetric rule the 0.7.0b1 hint used hid the hint on exactly
    that shape -- a single-state candidate against the two-state preheat+cycle
    oven -- so the hint never appeared there. A pair whose scaled log step differs
    by more than HINT_EPS is early-rejected before the square root; HINT_EPS is
    read from the module at call time, so a monkeypatched value applies. Returns
    ``(d, cand_pair, dev_pair)`` for the closest matched pair.
    """
    if not cand_pairs or not dev_pairs:
        return None
    cand_points = [_log_point(pair[0], pair[1]) for pair in cand_pairs]
    dev_points = [_log_point(pair[0], pair[1]) for pair in dev_pairs]
    eps = HINT_EPS
    best: tuple[float, tuple[float, float], tuple[float, float]] | None = None
    d = 0.0
    for i, a in enumerate(cand_points):
        row_min = math.inf
        for j, b in enumerate(dev_points):
            if abs(a[0] - b[0]) > eps:
                continue
            distance = _dist(a, b)
            if distance > eps:
                continue
            if distance < row_min:
                row_min = distance
            if best is None or distance < best[0]:
                best = (distance, cand_pairs[i], dev_pairs[j])
        if row_min > eps:
            return (math.inf, None, None)
        d = max(d, row_min)
    assert best is not None
    return (d, best[1], best[2])


def resembling_device(
    cand_pairs: Sequence[tuple[float, float]],
    cand_rhythm: Mapping[str, Any] | None,
    pool: Sequence[HintDevice],
) -> dict[str, Any] | None:
    """The closest non-vetoed pool device within HINT_EPS, or None.

    Devices with ``d <= HINT_EPS`` (inclusive) that the rhythm gate does not veto
    compete on the key ``(d, name, uuid)`` so the pick is deterministic. At most
    one device is returned, and HINT_EPS is read at call time.
    """
    best: (
        tuple[
            tuple[float, str, str],
            HintDevice,
            tuple[float, float] | None,
            tuple[float, float] | None,
        ]
        | None
    ) = None
    for device in pool:
        result = set_distance(cand_pairs, device.states)
        if result is None:
            continue
        distance, this_pair, other_pair = result
        if distance > HINT_EPS:
            continue
        if vetoed(cand_rhythm, device.rhythm):
            continue
        key = (distance, device.name, device.uuid)
        if best is None or key < best[0]:
            best = (key, device, this_pair, other_pair)
    if best is None:
        return None
    _key, device, this_pair, other_pair = best
    assert this_pair is not None and other_pair is not None
    return {
        "uuid": device.uuid,
        "this": {"step_w": this_pair[0], "dur_s": this_pair[1]},
        "other": {"step_w": other_pair[0], "dur_s": other_pair[1]},
    }


def vetoed(
    cand_rhythm: Mapping[str, Any] | None,
    dev_rhythm: Mapping[str, Any] | None,
) -> bool:
    """Whether rhythm or time of day vetoes the hint (D-10 as amended by D-18).

    Returns False unless both sides are mappings. Time of day vetoes only when
    both time-of-day blocks are usable (a concentration at or above
    ``TOD_MIN_CONCENTRATION``) and the circular centre gap exceeds
    HINT_TOD_MAX_GAP_MIN. The gap ratio vetoes only when both ``gap_median_s``
    values are positive and their ratio exceeds HINT_GAP_MAX_RATIO. The rhythm's
    weekly run rate is never read (D-18). A malformed figure makes its rule
    abstain instead of raising.
    """
    if not isinstance(cand_rhythm, Mapping) or not isinstance(dev_rhythm, Mapping):
        return False
    cand_tod = cand_rhythm.get("tod")
    dev_tod = dev_rhythm.get("tod")
    if _tod_usable(cand_tod) and _tod_usable(dev_tod):
        cand_center = _real_number(cand_tod["center_min"])
        dev_center = _real_number(dev_tod["center_min"])
        assert cand_center is not None and dev_center is not None
        gap = abs(cand_center - dev_center)
        if min(gap, 1440.0 - gap) > HINT_TOD_MAX_GAP_MIN:
            return True
    cand_gap = _positive_float(cand_rhythm.get("gap_median_s"))
    dev_gap = _positive_float(dev_rhythm.get("gap_median_s"))
    if cand_gap is not None and dev_gap is not None:
        if max(cand_gap, dev_gap) / min(cand_gap, dev_gap) > HINT_GAP_MAX_RATIO:
            return True
    return False
