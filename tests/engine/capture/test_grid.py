"""Unit tests for the shared capture grid helpers (IN-01, Phase 8 review).

``align_down`` / ``align_up`` live once in ``engine/capture/grid.py``; the snap,
the replay check and the earlier-runs replay import them instead of keeping
private byte-identical copies.
"""

import pytest

from custom_components.powerguesser.engine.capture.grid import align_down, align_up

STEP_MS = 30_000


def test_align_snaps_to_the_grid() -> None:
    """A value between two grid multiples aligns down to the lower and up to the higher."""
    assert align_down(65_000, STEP_MS) == 60_000
    assert align_up(65_000, STEP_MS) == 90_000


def test_align_exact_multiple_is_unchanged() -> None:
    """An exact grid multiple is returned unchanged by both helpers."""
    assert align_down(60_000, STEP_MS) == 60_000
    assert align_up(60_000, STEP_MS) == 60_000


def test_align_negative_rounds_toward_minus_infinity() -> None:
    """A negative value aligns toward minus infinity in both directions (moved implementation)."""
    assert align_down(-1, STEP_MS) == -30_000
    assert align_up(-1, STEP_MS) == 0


@pytest.mark.parametrize(
    ("value_ms", "expected_down", "expected_up"),
    [
        (0, 0, 0),
        (1, 0, 30_000),
        (29_999, 0, 30_000),
        (30_000, 30_000, 30_000),
        (30_001, 30_000, 60_000),
        (-30_000, -30_000, -30_000),
        (-30_001, -60_000, -30_000),
    ],
)
def test_align_boundaries(value_ms: int, expected_down: int, expected_up: int) -> None:
    """Pin the exact boundary behaviour of both helpers."""
    assert align_down(value_ms, STEP_MS) == expected_down
    assert align_up(value_ms, STEP_MS) == expected_up
