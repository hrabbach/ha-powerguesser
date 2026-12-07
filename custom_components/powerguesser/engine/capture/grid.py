"""Shared capture grid alignment helpers (IN-01, Phase 8 review).

``align_down`` and ``align_up`` snap a millisecond timestamp onto the capture
grid; the snap, the replay check and the earlier-runs replay each used a private
byte-identical copy before, so the pair lives here once. numpy only; no Home
Assistant import (enforced by ``tests/engine/test_no_ha_imports.py``).
"""


def align_down(value_ms: int, step_ms: int) -> int:
    """Return the greatest grid multiple at or below ``value_ms``."""
    return (value_ms // step_ms) * step_ms


def align_up(value_ms: int, step_ms: int) -> int:
    """Return the least grid multiple at or above ``value_ms``."""
    return -((-value_ms) // step_ms) * step_ms
