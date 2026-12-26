"""The synthetic 64 s Kettle run (two samples on) survives every residual rule (D-04).

DET-08, D-03: a switched Kettle state whose duration box covers 64 s is still
detected by ``OnlineDetector`` when the residual comes from the "grid", "emit"
(R1) or "hold" (R3) rule over the same synthetic rows with a plug changing
nearby.
"""

from __future__ import annotations

import numpy as np
import pytest

from custom_components.powerguesser.engine.detect.online import DeviceModel, OnlineDetector
from custom_components.powerguesser.engine.residual import GRID_GUARD_S, build_residual
from tests.fixtures.detect_traces import short_kettle_artefact, short_kettle_rows

GRID_S = 30
THRESHOLD = 120.0


def _built(rule: str):
    src = short_kettle_rows()
    residual = build_residual(
        src["gross"],
        src["plugs"],
        src["grid_ms"],
        rule,
        start_ms=src["start_ms"],
        plug_first_ms=src["plug_first_ms"],
        emit_times_ms=src["emit_times_ms"],
        meter_rows=src["meter_rows"] if rule == "hold" else None,
        entity_roles=src["entity_roles"] if rule == "hold" else None,
    )
    return src, residual


@pytest.mark.parametrize("rule", ["grid", "emit", "hold"])
def test_the_64s_kettle_run_is_detected_under_every_rule(rule: str) -> None:
    """Two samples on (64 s) with a plug changing nearby is still a detected run."""
    src, built = _built(rule)
    artefact = short_kettle_artefact()
    state = artefact["states"][0]
    assert state["dur_s"]["lo"] <= 64.0 <= state["dur_s"]["hi"]
    residual = built.residual
    assert np.isfinite(residual).all(), f"{rule} left a NaN in the residual"

    model = DeviceModel.from_artefact("kettle-short", artefact)
    detector = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    results = [
        detector.step(float(i) * GRID_S, float(residual[i]))
        for i in range(len(residual))
    ]
    on_steps = [i for i, res in enumerate(results) if "kettle-short" in res.on]
    assert len(on_steps) >= 2, f"{rule}: the 64 s Kettle run disappeared"
    detector.flush()
    episodes = detector.drain_episodes().get("kettle-short", [])
    verified = [ep for ep in episodes if ep.end_i - ep.start_i == 2]
    assert verified, f"{rule}: no two-sample verified episode ({episodes})"
    assert verified[0].energy_wh > 0.0
    device_state = detector.state()["devices"].get("kettle-short")
    assert device_state is not None


def test_the_64s_kettle_run_is_credited_when_its_state_covers_it() -> None:
    """DET-09: a 64 s Kettle run whose state's dur.lo is at most 64 s is credited.

    The pending bucket commits on the attribution tick (dur.lo 60 s == two 30 s
    grid steps, elapsed 60 s >= dur.lo) and the committed total equals the
    verified episode's energy.
    """
    src, built = _built("grid")
    artefact = short_kettle_artefact(dur=(60.0, 64.0, 120.0))
    state = artefact["states"][0]
    assert state["dur_s"]["lo"] <= 64.0
    residual = built.residual
    model = DeviceModel.from_artefact("kettle-short", artefact)
    detector = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    results = [
        detector.step(float(i) * GRID_S, float(residual[i]))
        for i in range(len(residual))
    ]
    total = sum(res.energy_wh_delta.get("kettle-short", 0.0) for res in results)
    assert total > 0.0
    detector.flush()
    verified = [
        ep for ep in detector.drain_episodes().get("kettle-short", [])
        if ep.end_i - ep.start_i == 2
    ]
    assert verified, "the 64 s Kettle run was not verified"
    assert total == pytest.approx(verified[0].energy_wh, rel=1e-9)


def test_hold_adds_at_most_one_poll_of_delay_on_a_ten_second_meter() -> None:
    """The hold delay is bounded by GRID_GUARD_S (10 s = one poll, D-04 latency)."""
    _src, emit = _built("emit")
    _src, hold = _built("hold")
    assert emit.samples and hold.samples
    emit_ts = {ts for ts, _ in emit.samples}
    hold_ts = {ts for ts, _ in hold.samples}
    # The first kettle sample is emitted one poll later under "hold".
    delays_ms = [
        h - e
        for e in sorted(emit_ts)
        for h in sorted(hold_ts)
        if 0 <= h - e <= GRID_GUARD_S * 1000 and h not in emit_ts
    ]
    assert delays_ms, "no emitted sample was delayed by the hold"
    assert max(delays_ms) == int(GRID_GUARD_S * 1000)
    assert min(delays_ms) <= int(GRID_GUARD_S * 1000)
