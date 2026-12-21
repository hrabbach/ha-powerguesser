"""Unit tests for the replay mirror without Home Assistant (plan 25-02, Task 2).

Hand-computed rows through ``LiveChain``: one settled poll cycle, a plug that
reports before the meter, an unavailable plug (0 W, does not block) and an
unavailable battery (the residual is missing). The parity with the real hub
lives in ``tests/ha/test_livechain_parity.py``.
"""

from __future__ import annotations

import math

import pytest

from custom_components.powerguesser.engine.model import (
    GrossChannel,
    MeteredDevice,
    Role,
    SourceModel,
    Transform,
)
from custom_components.powerguesser.engine.validation.livechain import (
    LiveChain,
    ModelSet,
    NO_PREVIOUS,
    compile_model_set,
    profile_settings,
    replay_rows,
    row_is_re_report,
)

GRID = "sensor.grid_power"
SOLAR = "sensor.solar_power"
BATTERY = "sensor.battery_power"
PLUG = "sensor.plug_power"
GRID_S = 30
# An epoch multiple of the 30 s grid, so grid points land on the row times.
T0 = 1_800_000_000.0

EMPTY_SET = ModelSet(
    models=(), mismatched=frozenset(), errors=frozenset(), threshold_w=120.0
)


def _model() -> SourceModel:
    return SourceModel(
        gross_channels=(
            GrossChannel(
                key="grid",
                role=Role.GRID,
                transform=Transform.DIRECT,
                entity_ids=(GRID,),
                label="grid",
            ),
            GrossChannel(
                key="solar",
                role=Role.SOLAR,
                transform=Transform.DIRECT,
                entity_ids=(SOLAR,),
                label="solar",
            ),
            GrossChannel(
                key="battery",
                role=Role.BATTERY,
                transform=Transform.DIRECT,
                entity_ids=(BATTERY,),
                label="battery",
            ),
        ),
        metered_roots=(MeteredDevice(stat_consumption="", power_entity=PLUG),),
    )


def _chain() -> LiveChain:
    return LiveChain(
        _model(),
        schedule=[(None, EMPTY_SET)],
        plug_ids=(PLUG,),
        grid_s=GRID_S,
    )


def test_one_settled_poll_cycle_gives_the_hand_computed_residual() -> None:
    """grid + solar + battery, minus the plug's held 200: 1000 + 300 - 100 - 200."""
    chain = _chain()
    chain.on_row(T0 - 30.0, PLUG, 200.0)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, SOLAR, 300.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_tick(T0 + 10.0)

    assert len(chain.steps) == 1
    assert chain.steps[0].grid_ts == T0
    assert chain.steps[0].value == 1000.0


def test_a_plug_that_reports_before_the_meter_is_subtracted() -> None:
    """The plug's latest value is held at publish time, whatever its order."""
    chain = _chain()
    chain.on_row(T0, PLUG, 400.0)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, SOLAR, 300.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_tick(T0 + 10.0)

    assert chain.steps[0].value == 800.0


def test_an_unavailable_plug_is_zero_and_does_not_block() -> None:
    """A plug reading None adds 0 W and never makes the snapshot unavailable."""
    chain = _chain()
    chain.on_row(T0, PLUG, None)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, SOLAR, 300.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_tick(T0 + 10.0)

    assert chain.steps[0].value == 1200.0


def test_an_unavailable_battery_makes_the_residual_missing() -> None:
    """A blocking gross source publishes no residual: the grid value is NaN.

    The immediate publish of an unavailable source does not clear the fresh
    flags (aligner.on_sample returns before _reset_after_emission), so the
    next tick publishes again instead of draining; the tick after that drains.
    """
    chain = _chain()
    chain.on_row(T0, PLUG, 0.0)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, SOLAR, 300.0)
    chain.on_row(T0, BATTERY, None)
    chain.on_tick(T0 + 10.0)
    chain.on_tick(T0 + 20.0)

    assert len(chain.steps) == 1
    assert math.isnan(chain.steps[0].value)


def test_replay_rows_ticks_every_ten_seconds_of_buffer_time() -> None:
    """The rows are fed in order and the tick keeps the zero-order hold alive."""
    chain = _chain()
    rows = []
    for ts in (T0, T0 + 30.0, T0 + 60.0):
        rows.extend(
            [
                (ts, GRID, 1000.0),
                (ts, SOLAR, 300.0),
                (ts, BATTERY, -100.0),
                (ts, PLUG, 0.0),
            ]
        )
    replay_rows(chain, rows)

    # The 10 s guard drains each 30 s grid point at the tick ten seconds later.
    assert [step.grid_ts for step in chain.steps] == [T0, T0 + 30.0]
    assert [step.value for step in chain.steps] == [1200.0, 1200.0]


def test_row_is_re_report_covers_repeats_and_unavailable() -> None:
    """A row equal to the previous row of its entity is a re-report (Q1)."""
    assert row_is_re_report(NO_PREVIOUS, 5.0) is False
    assert row_is_re_report(5.0, 5.0) is True
    assert row_is_re_report(5.0, 6.0) is False
    assert row_is_re_report(None, None) is True
    assert row_is_re_report(None, 0.0) is False


def test_profile_settings_falls_back_to_thirty_seconds() -> None:
    """Without a stored median the live gate default and 30 s are used."""
    grid_s, _enabled, suppress = profile_settings(None)
    assert grid_s == 30
    assert suppress is True
    assert profile_settings(32.0)[0] == 32


def test_a_stored_profile_keeps_its_mode_against_the_buffer_inference() -> None:
    """A restored on_change mode is not flipped by repeated rows (hub.py:451-464).

    The buffer keeps only changed values, so a repeated value there is not a
    Home Assistant ``state_reported`` event; for an entity whose mode the store
    already states, the inference must not override it.
    """
    chain = _chain()
    chain.seed_profile(GRID, 30.0, 31.0, "on_change")

    assert chain.profilers[GRID].mode.value == "on_change"
    for index in range(3):
        chain.on_row(T0 + index * 30.0, GRID, 1000.0, reported=True)

    assert chain.profilers[GRID].mode.value == "on_change"
    assert chain.profilers[GRID].stale_after_s() == 90.0


def test_a_stored_median_of_milliseconds_is_dropped_and_its_mode_kept() -> None:
    """The mirror restores through the same profiler rule as the hub (issue #1)."""
    chain = _chain()
    chain.seed_profile(GRID, 0.0055, 0.0095, "re_reporting")

    assert chain.profilers[GRID].median_s is None
    assert chain.profilers[GRID].mode.value == "re_reporting"
    assert chain.profilers[GRID].stale_after_s() == 90.0

    for poll in range(21):
        for write in range(3):
            chain.on_row(T0 + poll * 10.0 + write * 0.005, GRID, 1000.0 + poll)
    assert chain.profilers[GRID].median_s == pytest.approx(10.0)
    assert chain.profilers[GRID].stale_after_s() == pytest.approx(25.0)


@pytest.mark.parametrize(
    ("values", "cleared"),
    [
        pytest.param((1001.0, 1002.0, 1003.0, 1004.0), True, id="cleared"),
        pytest.param((1001.0, 1001.0, 1001.0, 1001.0), False, id="confirmed"),
    ],
)
def test_a_stored_re_reporting_class_is_on_trial_in_the_mirror(
    values: tuple[float, ...], cleared: bool
) -> None:
    """As in the hub (D-24 as amended, issue #1): three repeated rows confirm the class.

    Without them a silence longer than the 25 s timeout that ends in a new value
    clears it. The repeats are inferred from the rows, as the hub counts reports.
    """
    chain = _chain()
    chain.seed_profile(GRID, 10.0, 11.0, "re_reporting")
    previous = NO_PREVIOUS
    for index, w in enumerate(values):
        chain.on_row(T0 + 10.0 * index, GRID, w, row_is_re_report(previous, w))
        previous = w
    assert chain.profilers[GRID].mode.value == "re_reporting"

    chain.on_row(T0 + 30.0 + 60.0, GRID, 2000.0, row_is_re_report(previous, 2000.0))
    expected = "on_change" if cleared else "re_reporting"
    assert chain.profilers[GRID].mode.value == expected


@pytest.mark.parametrize("writes", [2, 3, 20])
def test_a_quiet_source_writing_several_times_per_change_stays_on_change(
    writes: int,
) -> None:
    """The mirror groups the repeated rows of one change as the hub does (issue #1)."""
    chain = _chain()
    t = T0
    previous = NO_PREVIOUS
    for change in range(10):
        w = 1000.0 + change
        for write in range(writes):
            chain.on_row(t + 0.005 * write, GRID, w, row_is_re_report(previous, w))
            previous = w
        t += 120.0
    assert chain.profilers[GRID].mode.value == "on_change"


def test_repeated_rows_flip_a_mode_without_a_stored_profile() -> None:
    """Without a stored mode the buffer inference still flips it to re-reporting."""
    chain = _chain()
    for index in range(3):
        chain.on_row(T0 + index * 30.0, GRID, 1000.0, reported=True)

    assert chain.profilers[GRID].mode.value == "re_reporting"


def test_a_changed_threshold_between_model_sets_is_refused() -> None:
    """The mirror keeps one edge stream, so a changed threshold fails loudly."""
    other = ModelSet(
        models=(), mismatched=frozenset(), errors=frozenset(), threshold_w=200.0
    )
    with pytest.raises(ValueError):
        LiveChain(_model(), schedule=[(None, EMPTY_SET), (0.0, other)], grid_s=GRID_S)


def test_compile_model_set_reports_each_fault_by_key() -> None:
    """A damaged or off-grid record is named, never dropped silently."""
    from tests.fixtures.detect_traces import switched_artefact

    artefact = switched_artefact("sig", grid_s=30, threshold_w=150.0)
    off_grid = switched_artefact("sig", grid_s=31, threshold_w=150.0)
    devices = {
        "good": _device(artefact),
        "off-grid": _device(off_grid),
        "unconfirmed": {"status": "candidate", "active_v": 1, "versions": []},
        "no-version": {"status": "confirmed", "active_v": 1, "versions": []},
    }
    model_set = compile_model_set(devices, 30)

    assert [model.key for model in model_set.models] == ["good"]
    assert model_set.mismatched == frozenset({"off-grid"})
    assert model_set.errors == frozenset({"no-version"})
    assert model_set.threshold_w == 150.0


def _device(artefact: dict) -> dict:
    return {
        "status": "confirmed",
        "active_v": 1,
        "versions": [{"v": 1, "artefact": artefact}],
    }
