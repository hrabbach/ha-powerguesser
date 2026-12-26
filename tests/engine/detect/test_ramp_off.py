"""D-29: synthetic off-ramp tests for the Zisterne field report (GitHub issue #1).

These tests prove the owner's D-29 pick on synthetic look-alikes of the two
switch-off ramp shapes the reporter described.  The owner chose
**z1-sum-falls with window = MERGE_SAMPLES + 1 (3 grid steps)** plus
**z2-switched-exit** (Z2 is built and proven in plan 26-13).  The synthetic
device is a generic ~650 W switched load with a 400 W base load: a clean
one-reading switch-on, then

- run 1's shape: a monotone switch-off over 3 transitions (13 %, 57 %, 30 % of
  the step) at a 10 s and a 30 s grid.  Its two unmatched fall edges are 2
  grid steps apart (inside the 3-step window) and sum to 650 W, within the
  162.5 W pairing tolerance, so Z1 closes the device unverified at the end of
  the ramp;
- run 2's shape: a non-monotone switch-off over 4 transitions with a small
  rise in the middle (32 %, -1 %, 9 %, 72 % of the step, ending 12 % below the
  pre-run level) at 10 s.  The small mid-ramp rise is below the edge
  threshold (no edge); the merged tail alone is within tolerance, so the
  single-fall DET-10 rule already closes it unverified (Z1 does not change it).

Powers are generic synthetic values; no value is copied from the reporter's
data beyond the shape (D-20).
"""

from __future__ import annotations

import numpy as np
import pytest

import custom_components.powerguesser.engine.detect.online as online_module
from custom_components.powerguesser.engine.detect.online import (
    DeviceModel,
    OnlineDetector,
)
from custom_components.powerguesser.engine.learning.episodes import MERGE_SAMPLES
from tests.fixtures.detect_traces import ramp_off_artefact, ramp_off_trace

KEY = "ramp-dev"
THRESHOLD = 120.0
STEP_W = 650.0
BASE_W = 400.0

MONOTONE_3 = (0.13, 0.57, 0.30)
NON_MONOTONE_4 = (0.32, -0.01, 0.09, 0.72)


def _model(grid_s: int) -> DeviceModel:
    return DeviceModel.from_artefact(
        KEY, ramp_off_artefact(grid_s=grid_s, step_w=STEP_W, threshold_w=THRESHOLD)
    )


def _run(grid_s: int, splits: tuple[float, ...], n_tail: int):
    """Step the detector and record per-step (on, power, unknown, energy)."""
    r, marks = ramp_off_trace(
        grid_s=grid_s,
        step_w=STEP_W,
        base_w=BASE_W,
        splits=splits,
        n_tail=n_tail,
    )
    det = OnlineDetector(
        [_model(grid_s)], grid_s=grid_s, threshold_w=THRESHOLD, suppress_alignment=True
    )
    results = []
    rows: list[tuple[bool, float, bool, float]] = []
    pending_before: list[float] = []
    energy = 0.0
    for i in range(len(r)):
        pending_before.append(det._runtimes[KEY].pending_wh if KEY in det._runtimes else 0.0)
        res = det.step(float(i) * grid_s, float(r[i]))
        results.append(res)
        energy += res.energy_wh_delta[KEY]
        rows.append((KEY in res.on, res.device_w[KEY], KEY in res.unknown, energy))
    return det, results, rows, marks, pending_before


@pytest.mark.parametrize(
    ("grid_s", "n_tail"),
    [(10, 140), (30, 45)],
    ids=["10s", "30s"],
)
def test_monotone_three_transition_off_ramp_closes_under_z1(
    grid_s: int, n_tail: int
) -> None:
    """D-29 Z1 (window = MERGE_SAMPLES + 1 = 3 steps): run 1 closes unverified.

    The 3-transition monotone ramp yields two unmatched fall edges: the merged
    -455 W edge (pre-index 13) and the -195 W tail (pre-index 15).  They are
    2 grid steps apart, inside the 3-step window, and sum to 650 W, which is
    within the 162.5 W pairing tolerance of ``on_w`` 650 W, so the device
    closes unverified on step 17: off with 0 W from then on, never in
    ``unknown``, and the DET-09 pending bucket (7 intervals of 650 W at this
    grid) is dropped by the unverified close, leaving committed energy at
    exactly 0 Wh.
    """
    assert online_module.UNMATCHED_FALL_WINDOW == MERGE_SAMPLES + 1 == 3
    det, results, rows, marks, pending_before = _run(grid_s, MONOTONE_3, n_tail)
    assert marks == {"on_i": 8, "ramp_start": 14, "ramp_end": 17}

    # rise attributed at step 9 (pre-edge sample 7 + 2), full 650 W
    assert rows[9] == (True, 650.0, False, 0.0)
    assert rows[13] == (True, 650.0, False, 0.0)
    # before the ramp edges land the device is still ON (clamped to residual)
    assert rows[15] == (True, 595.0, False, 0.0)
    assert rows[16] == (True, 400.0, False, 0.0)
    # exact dropped DET-09 pending bucket: 7 held intervals of 650 W
    expected_dropped = STEP_W * 7 * (grid_s / 3600.0)
    assert pending_before[17] == pytest.approx(expected_dropped, rel=1e-12)
    # Z1 closes the device unverified on step 17: off, 0 W, never unknown
    for on, power, unknown, energy in rows[17:]:
        assert on is False
        assert power == 0.0
        assert unknown is False
        assert energy == 0.0
    assert det._runtimes[KEY].pending_wh == 0.0
    assert det.energy_wh[KEY] == 0.0
    assert sum(res.energy_wh_delta[KEY] for res in results) == 0.0
    # D-29 Z2 (proof in plan 26-13, DET-11): the switched device is out of
    # unknown with a power value (0.0 W) after the ramp.
    assert KEY not in det.unknown
    assert det._runtimes[KEY].unknown is False

    last = results[-1]
    assert last.unattributed_total == 1  # first edge counted; the close counts nothing
    assert last.unverified_episodes[KEY] == 1
    assert last.forced_off == 0
    closed = det.drain_closed()
    assert len(closed) == 1
    assert closed[0].key == KEY
    assert closed[0].verified is False
    assert closed[0].unattributed == 0
    assert closed[0].end_ts == 17 * float(grid_s)
    assert det.drain_episodes() == {}


def test_non_monotone_four_transition_off_ramp_closes_unverified() -> None:
    """D-29 Z1: run 2 (non-monotone, 4 transitions, 10 s) stays closed unverified.

    The 4-transition ramp yields a single -208 W edge (outside the 162.5 W
    pairing tolerance, counted unattributed) and a merged -526.5 W tail whose
    size is within 162.5 W of ``on_w`` 650 W: the single-fall DET-10 rule
    closes the device unverified on that step (Z1's sum does not change it;
    the +6.5 W and -58.5 W mid-ramp changes are below the edge threshold), so
    it reports 0 W from then on and is never in ``unknown``.  The DET-09
    pending bucket held at the close (9 intervals of 650 W, 16.25 Wh) is
    dropped by the unverified close, so the committed energy is exactly 0 Wh.
    """
    det, results, rows, marks, pending_before = _run(10, NON_MONOTONE_4, 50)
    assert marks == {"on_i": 8, "ramp_start": 14, "ramp_end": 18}

    # rise attributed at step 9, full 650 W
    assert rows[9] == (True, 650.0, False, 0.0)
    # fall edges: -208 W lands on step 15 (unattributed, still ON); the
    # merged -526.5 W tail closes the device unverified on step 17
    assert rows[15] == (True, 650.0, False, 0.0)
    assert rows[16] == (True, 650.0, False, 0.0)
    assert results[15].unattributed_total == 1
    for on, power, unknown, energy_row in rows[17:]:
        assert on is False
        assert power == 0.0
        assert unknown is False
        assert energy_row == 0.0

    # exact energy from the synthetic trace: the dropped pending bucket was
    # 9 held intervals of 650 W at 10 s (2 back-dated + 7 ticks)
    expected_dropped = STEP_W * 9 * (10.0 / 3600.0)
    assert expected_dropped == 16.25
    assert pending_before[17] == pytest.approx(expected_dropped, rel=1e-12)
    assert det._runtimes[KEY].pending_wh == 0.0
    assert det.energy_wh[KEY] == 0.0
    assert sum(res.energy_wh_delta[KEY] for res in results) == 0.0
    # D-29 Z2 (proof in plan 26-13, DET-11): the switched device is out of
    # unknown with a power value (0.0 W) after the ramp.
    assert KEY not in det.unknown
    assert det._runtimes[KEY].unknown is False

    last = results[-1]
    assert last.unattributed_total == 1  # only the -208 W edge; the close counts nothing
    assert last.unverified_episodes[KEY] == 1
    assert last.forced_off == 0
    closed = det.drain_closed()
    assert len(closed) == 1
    assert closed[0].key == KEY
    assert closed[0].verified is False
    assert closed[0].unattributed == 0
    assert closed[0].end_ts == 17 * 10.0
    assert det.drain_episodes() == {}
