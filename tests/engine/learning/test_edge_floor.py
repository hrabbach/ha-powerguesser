"""Tests for the configurable edge floor (``CONF_MIN_EDGE_W``).

A fridge compressor is the motivating case: it steps ~90 W for ~30 min every
~90 min with almost no noise around it. The historical 120 W floor hides it;
a lower floor must let the same episode detection see it, while the default
stays exactly at 120 W.
"""

import numpy as np
import pytest

from custom_components.powerguesser.engine.learning import episodes


def fridge_series(
    *,
    days: int = 1,
    step_s: int = 10,
    base_w: float = 137.0,
    step_w: float = 90.0,
    on_s: int = 1800,
    period_s: int = 5400,
    noise_w: float = 2.0,
) -> np.ndarray:
    """A synthetic fridge sawtooth: base for the off time, +step_w for on."""
    n = int(days * 86400 / step_s)
    rng = np.random.default_rng(7)
    r = base_w + rng.normal(0.0, noise_w, n)
    t = np.arange(n) * step_s
    r[(t % period_s) < on_s] += step_w
    return r


def test_default_floor_stays_at_120_w():
    r = fridge_series()
    assert episodes.edge_threshold(np.diff(r)) == 120.0


def test_lower_floor_lets_the_90_w_fridge_step_through():
    r = fridge_series()
    d = np.diff(r)

    # The default floor hides the 90 W steps completely.
    idx_default, _ = episodes.detect_edges(r, episodes.edge_threshold(d))
    assert len(idx_default) == 0

    # A 60 W floor detects the rising and the falling edge of every cycle.
    threshold = episodes.edge_threshold(d, 60.0)
    assert threshold == 60.0
    idx, delta = episodes.detect_edges(r, threshold)
    assert len(idx) >= 2
    assert float(np.max(np.abs(delta))) == pytest.approx(90.0, abs=5.0)

    table = episodes.pair_switched(r, idx, delta, step_s=10.0)
    assert len(table["start_i"]) >= 1
    assert float(np.median(table["plateau_w"])) == pytest.approx(90.0, abs=5.0)
    assert float(np.median(table["dur_s"])) == pytest.approx(1800.0, abs=30.0)
    assert float(np.median(table["energy_wh"])) == pytest.approx(45.0, abs=3.0)


def test_mad_above_the_floor_still_wins():
    rng = np.random.default_rng(3)
    noisy = np.cumsum(rng.normal(0.0, 60.0, 2000))  # large, heavy diffs
    assert episodes.edge_threshold(noisy, 60.0) > 60.0
