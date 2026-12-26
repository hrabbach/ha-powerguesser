"""Property test: StreamEdges is provably the learning-time edge detection.

For 300 seeded random series (noise, steps, split steps, single-sample
opposite spikes, NaN runs), run twice -- once with E = (EventType.STEP,)
and once with E = (EventType.STEP, EventType.SHORT_EVENT) -- the
concatenated StreamEdges output must equal
suppress_alignment_artefacts_spanned(*detect_edges_spanned(r, threshold_w),
enabled_event_types=E) exactly (same indices, same deltas, same spans; D-10).
The real gate decides the expected edges, locking the mapping
suppress_alignment = (SHORT_EVENT not in E) to episodes.py lines 98-108,
including the enabled-SHORT_EVENT case where the gate returns the edges
unchanged (review concern L59@4e11826).
"""

import random

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.stream import StreamEdges
from custom_components.powerguesser.engine.intervals import EventType
from custom_components.powerguesser.engine.learning.episodes import (
    detect_edges_spanned,
    is_alignment_pair,
    suppress_alignment_artefacts_spanned,
)
from tests.fixtures.detect_traces import random_series

THRESHOLD = 120.0
EVENT_SETS = [
    (EventType.STEP,),
    (EventType.STEP, EventType.SHORT_EVENT),
]


def _stream_edges(
    r: np.ndarray, suppress_alignment: bool
) -> list[tuple[int, float, int]]:
    stream = StreamEdges(THRESHOLD, suppress_alignment)
    out: list[tuple[int, float, int]] = []
    for v in r:
        out.extend((e.index, e.delta_w, e.span) for e in stream.push(float(v)))
    out.extend((e.index, e.delta_w, e.span) for e in stream.flush())
    return out


@pytest.mark.parametrize("event_types", EVENT_SETS)
@pytest.mark.parametrize("seed", range(300))
def test_stream_edges_parity_with_learning_detection(seed: int, event_types) -> None:
    """Streaming output equals detect_edges_spanned + the real suppression gate."""
    r = random_series(seed, n=200)
    expected_idx, expected_delta, expected_span = detect_edges_spanned(r, THRESHOLD)
    expected_idx, expected_delta, expected_span = suppress_alignment_artefacts_spanned(
        expected_idx, expected_delta, expected_span, enabled_event_types=event_types
    )
    expected = [
        (int(i), float(d), int(s))
        for i, d, s in zip(
            expected_idx, expected_delta, expected_span, strict=True
        )
    ]

    suppress_alignment = EventType.SHORT_EVENT not in event_types
    assert _stream_edges(r, suppress_alignment) == expected


def _old_alignment_rule(
    first_index: int,
    first_delta: float,
    second_index: int,
    second_delta: float,
) -> bool:
    """The dip rule as the two copies wrote it before unification (D-05)."""
    return (
        second_index == first_index + 1
        and first_delta * second_delta < 0
        and abs(first_delta + second_delta) < 0.25 * abs(first_delta)
    )


def test_shared_dip_predicate_matches_the_old_alignment_rule_on_random_edge_pairs() -> None:
    """is_alignment_pair decides edge pairs exactly as the two old copies did."""
    fixed = [
        (0, 400.0, 1, -400.0),  # dropped
        (0, 400.0, 1, -300.0),  # exact 25 % bound, kept
        (0, 400.0, 1, -300.0001),  # just inside, dropped
        (0, 400.0, 1, -299.9999),  # just outside, kept
        (0, -400.0, 1, 300.0),  # mirrored bound, kept
        (0, -400.0, 1, 300.0001),  # mirrored just inside, dropped
        (0, 300.0, 1, -400.0),  # second bigger, kept
        (0, 400.0, 1, 400.0),  # same sign, kept
        (0, 400.0, 2, -400.0),  # not consecutive, kept
        (5, 400.0, 6, 0.0),  # zero second, kept
    ]
    for pair in fixed:
        assert is_alignment_pair(*pair) == _old_alignment_rule(*pair)
    rng = random.Random(20261222)
    for _ in range(1000):
        first_idx = rng.randint(0, 50)
        second_idx = first_idx + rng.choice((1, 1, 1, 2))
        magnitude = rng.uniform(120.0, 5000.0)
        sign = rng.choice((1.0, -1.0))
        first_delta = sign * magnitude
        if rng.random() < 0.6:
            second_delta = -sign * rng.choice(
                (
                    0.2500001 * magnitude,
                    0.25 * magnitude,
                    0.2499999 * magnitude,
                    rng.uniform(0.0, 1.5) * magnitude,
                )
            )
        else:
            second_delta = sign * rng.uniform(0.0, 1.5) * magnitude
        pair = (first_idx, first_delta, second_idx, second_delta)
        assert is_alignment_pair(*pair) == _old_alignment_rule(*pair)
