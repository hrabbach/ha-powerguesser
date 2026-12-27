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
from custom_components.powerguesser.engine.validation import livechain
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


def test_a_none_plug_row_after_a_finite_value_is_zero_immediately_on_the_live_path() -> None:
    """26-07 regression fix: live emit has no 300 s metered hold.

    The plug reported 400 W and then None; compute_snapshot counts the None as
    0 W at once, so the live mirror's residual is the full gross (1200 W), not
    gross minus the held 400 W.
    """
    chain = _chain()
    assert chain.builder.hold_s == 0.0
    chain.on_row(T0 - 30.0, PLUG, 400.0)
    chain.on_row(T0 - 10.0, PLUG, None)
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


def _hold_model() -> SourceModel:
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
                key="battery",
                role=Role.BATTERY,
                transform=Transform.DIRECT,
                entity_ids=(BATTERY,),
                label="battery",
            ),
        ),
        metered_roots=(MeteredDevice(stat_consumption="", power_entity=PLUG),),
    )


def _hold_chain() -> LiveChain:
    return LiveChain(
        _hold_model(),
        schedule=[(None, EMPTY_SET)],
        plug_ids=(PLUG,),
        grid_s=GRID_S,
        plug_rule="hold",
        # Its two tests measure an older candidate under the rule of its time.
        publish_rule="now",
    )


def test_livechain_plug_rule_hold_delays_the_publish_until_both_report() -> None:
    """R3 on the live path: the publish waits for the plug and the meter."""
    chain = _hold_chain()
    assert chain.plug_rule == "hold"
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, 500.0)
    chain.on_row(T0, PLUG, 0.0)
    assert chain.last_push is not None and chain.last_push[0] == T0
    chain.on_row(T0 + 5.0, PLUG, 400.0)
    chain.on_row(T0 + 10.0, GRID, 1000.0)
    chain.on_row(T0 + 10.0, BATTERY, 500.0)
    # The plug changed since the last emission and has not reported again.
    assert chain.builder.pending
    chain.on_row(T0 + 12.0, PLUG, 400.0)
    assert chain.builder.pending  # the meter has not reported since 12 s
    chain.on_row(T0 + 20.0, GRID, 1000.0)
    chain.on_row(T0 + 20.0, BATTERY, 500.0)
    assert not chain.builder.pending
    assert chain.last_push is not None
    assert chain.last_push[0] == pytest.approx(T0 + 20.0, abs=1e-6)
    assert chain.last_push[1] == pytest.approx(1100.0, abs=1e-6)


CLUSTER_OFFSETS_S = (0.0, 3.46, 4.00, 8.09, 9.09, 9.40)


def test_hold_multi_cluster_poll_does_not_release_early_through_livechain() -> None:
    """D-35 amendment (owner, 2026-12-22): the mirror does not release on a cluster.

    Same rows as the engine multi-cluster case: six write clusters per 10 s
    poll, a plug changing at +5 s and re-reporting at +10.1 s, the emission at
    the poll's first cluster (+10 s). A meter's writes belong to one poll while
    they fall within one poll period (fallback GRID_GUARD_S = 10 s) of the
    poll's first write; a write inside the emission's own poll never confirms
    it. The hold stays pending through the 10 s poll's later clusters and
    releases at the first write of the next poll (20 s).
    """
    chain = _hold_chain()
    rows: list[tuple[float, str, float]] = []
    for poll in range(3):
        base = T0 + poll * 10.0
        for offset in CLUSTER_OFFSETS_S:
            for k in range(2):
                rows.append((base + offset + 0.005 * k, GRID, 1000.0))
        rows.append((base, BATTERY, 500.0))
    rows.extend(
        [(T0, PLUG, 0.0), (T0 + 5.0, PLUG, 400.0), (T0 + 10.1, PLUG, 400.0)]
    )
    rows.sort(
        key=lambda row: (
            row[0],
            0 if row[1] == PLUG else 1 if row[1] == GRID else 2,
        )
    )
    before_next_poll = [
        row for row in rows if row[0] < T0 + 20.0
    ]
    next_poll = [row for row in rows if row[0] >= T0 + 20.0]
    for ts, entity_id, w in before_next_poll:
        chain.on_row(ts, entity_id, w, reported=False)
    # Nothing released inside the emission's own poll: still pending, and the
    # last push is still the emission at T0.
    assert chain.builder.pending, "the hold released inside the multi-cluster poll"
    assert chain.last_push is not None and chain.last_push[0] == pytest.approx(
        T0, abs=1e-6
    )
    for ts, entity_id, w in next_poll:
        chain.on_row(ts, entity_id, w, reported=False)
    assert not chain.builder.pending, "the hold did not release at the next poll"
    assert chain.last_push is not None and chain.last_push[0] == pytest.approx(
        T0 + 20.0, abs=1e-6
    )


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


def test_legacy_phase_read_reaches_the_detector_and_survives_a_model_update() -> None:
    """LiveChain(legacy_phase_read=) passes it to the mirror detector on every rebuild."""
    from custom_components.powerguesser.engine.detect.online import compile_model
    from custom_components.powerguesser.engine.learning.episodes import (
        LEGACY_PHASE_READ,
    )
    from tests.fixtures.detect_traces import switched_artefact

    def _model_set(sig: str) -> ModelSet:
        model = compile_model(
            sig, switched_artefact(sig, grid_s=GRID_S, threshold_w=120.0)
        )
        return ModelSet(
            models=(model,), mismatched=frozenset(), errors=frozenset(), threshold_w=120.0
        )

    default = _chain()
    assert default.detector._legacy_phase_read == LEGACY_PHASE_READ

    chain = LiveChain(
        _model(),
        schedule=[(None, _model_set("a")), (T0, _model_set("b"))],
        grid_s=GRID_S,
        legacy_phase_read="either",
    )
    detector = chain.detector
    assert detector._legacy_phase_read == "either"
    assert set(detector._models) == {"a"}

    # The model-update path replaces the models on the same detector instance.
    chain._apply_schedule(T0)
    assert chain.detector is detector
    assert set(detector._models) == {"b"}
    assert detector._legacy_phase_read == "either"


def _published(chain: LiveChain, rows: list[tuple[float, str, float]]) -> list[float]:
    """The signed residual of every publish while the rows are replayed."""
    values: list[float] = []
    publish = chain.publish

    def recording(ts: float) -> None:
        publish(ts)
        assert chain.last_push is not None
        values.append(chain.last_push[1])

    chain.publish = recording  # type: ignore[method-assign]
    replay_rows(chain, rows)
    return values


def test_a_value_sent_again_before_the_new_one_is_not_pushed_under_q1() -> None:
    """DET-15: the old value, the new meter value, then the new value, in one poll.

    The battery sends its old value again 2 ms before the meter writes and its
    new one 3 ms after the meter. Old battery plus new meter is a gross value no
    poll has. The values are 100 W apart per poll and 7 W within one, so a mixed
    value equals no true one.
    """
    rows: list[tuple[float, str, float]] = []
    truth: list[float] = []
    previous = 10.0
    for poll in range(60):
        base = T0 + poll * 10.0
        grid = 1000.0 + 100.0 * poll
        battery = 17.0 if poll % 2 == 0 else 10.0
        rows.extend(
            [
                (base, BATTERY, previous),
                (base + 0.002, GRID, grid),
                (base + 0.005, BATTERY, battery),
            ]
        )
        truth.append(grid + battery)
        previous = battery

    pushed: dict[str, list[float]] = {}
    for rule in ("now", "q1"):
        chain = LiveChain(
            _hold_model(),
            schedule=[(None, EMPTY_SET)],
            plug_ids=(PLUG,),
            grid_s=GRID_S,
            publish_rule=rule,
        )
        chain.seed_profile(BATTERY, 10.0, 10.2, "re_reporting")
        pushed[rule] = _published(chain, rows)

    assert [value for value in pushed["now"] if value not in truth]
    assert not [value for value in pushed["q1"] if value not in truth]
    assert sorted(set(pushed["q1"])) == truth


def _recorded_pushes(chain: LiveChain) -> list[tuple[float, float | None]]:
    """Every row pushed to the detector from now on: (time stamp, value)."""
    pushes: list[tuple[float, float | None]] = []
    push = chain.push_and_drain

    def recording(now: float, value: float | None, phases: tuple | None) -> None:
        pushes.append((round(now - T0, 6), value))
        push(now, value, phases)

    chain.push_and_drain = recording  # type: ignore[method-assign]
    return pushes


def _q1_chain(model: SourceModel, rule: str = "q1") -> LiveChain:
    chain = LiveChain(
        model,
        schedule=[(None, EMPTY_SET)],
        plug_ids=(PLUG,),
        grid_s=GRID_S,
        publish_rule=rule,
    )
    for eid in (GRID, BATTERY):
        chain.seed_profile(eid, 10.0, 10.2, "re_reporting")
    return chain


@pytest.mark.parametrize("rule", ["q1"])
def test_a_tick_while_a_publish_waits_pushes_its_row_after_it(rule: str) -> None:
    """No row is pushed before the publish; one right after it, at the deadline."""
    chain = _q1_chain(_hold_model(), rule)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, -100.0)
    pushes = _recorded_pushes(chain)
    chain.on_tick(T0 + 0.2)
    assert pushes == []
    chain.release_due(T0 + 5.0)
    assert pushes == [(0.0, 900.0), (0.5, 900.0)]


@pytest.mark.parametrize("rule", ["q1"])
def test_a_tick_while_a_follow_up_waits_pushes_its_row_after_it(rule: str) -> None:
    """The same beside a follow-up after the 2 s cap."""
    chain = _q1_chain(_model(), rule)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_row(T0 + 0.3, SOLAR, 300.0)
    for n in range(5):
        chain.on_row(T0 + 0.6 + 0.3 * n, BATTERY, -100.0, reported=True)
    pushes = _recorded_pushes(chain)
    chain.on_row(T0 + 2.1, BATTERY, -200.0)
    assert pushes == [(1.8, 1200.0)]
    pushes.clear()
    chain.on_tick(T0 + 2.3)
    assert pushes == []
    chain.release_due(T0 + 5.0)
    assert pushes == [(2.1, 1100.0), (2.6, 1100.0)]


@pytest.mark.parametrize("rule", ["q1"])
def test_a_deadline_goes_before_the_tick_that_times_a_source_out(rule: str) -> None:
    """First the settled value, stamped with its newest write, then unavailable."""
    chain = _q1_chain(_hold_model(), rule)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_row(T0 + 10.0, GRID, 1000.0, reported=True)
    chain.on_tick(T0 + 12.0)
    chain.on_row(T0 + 20.0, GRID, 1100.0)
    chain.on_row(T0 + 24.8, GRID, 1200.0)
    pushes = _recorded_pushes(chain)
    chain.on_tick(T0 + 25.4)
    assert pushes[0] == (24.8, 1100.0)
    assert [value for _ts, value in pushes[1:]] == [None]


def test_a_plug_write_after_the_stamp_counts_from_the_next_publish_under_q1() -> None:
    """26.2 D-16: the plugs are read as of the sample's time stamp, not at the publish.

    The grid writes first, the battery 5 ms later, so the sample is stamped +5 ms.
    The plug writes a new value at +200 ms, before the publish at +505 ms: it
    belongs to the next sample.
    """
    rows: list[tuple[float, str, float]] = []
    truth: list[float] = []
    previous = 100.0
    for poll in range(30):
        base = T0 + poll * 10.0
        grid = 1000.0 + 100.0 * poll
        plug = 100.0 + 7.0 * (poll + 1)
        rows.extend(
            [
                (base, GRID, grid),
                (base + 0.005, BATTERY, 40.0),
                (base + 0.2, PLUG, plug),
            ]
        )
        truth.append(grid + 40.0 - previous)
        previous = plug

    chain = _q1_chain(_hold_model())
    chain.seed_plug(PLUG, 100.0)

    assert _published(chain, rows) == truth


def test_a_follow_up_reads_the_plugs_as_of_its_own_time_stamp() -> None:
    """26.2 D-16: the cap publish is stamped 1.8 s, the follow-up 2.1 s."""
    chain = _q1_chain(_model())
    chain.seed_plug(PLUG, 100.0)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_row(T0 + 0.3, SOLAR, 300.0)
    for n in range(5):
        chain.on_row(T0 + 0.6 + 0.3 * n, BATTERY, -100.0, reported=True)
    pushes = _recorded_pushes(chain)
    chain.on_row(T0 + 1.9, PLUG, 150.0)
    chain.on_row(T0 + 2.1, BATTERY, -200.0)
    chain.release_due(T0 + 5.0)
    assert pushes == [(1.8, 1100.0), (2.1, 950.0)]


def test_a_publish_without_a_gross_value_reads_the_plugs_at_the_publish(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """26.2 D-16: no sample they could belong to, so the latest value counts."""
    metered: list[float] = []
    compute = livechain.compute_snapshot

    def recording(*args, **kwargs):
        snapshot = compute(*args, **kwargs)
        metered.append(snapshot.metered_w)
        return snapshot

    monkeypatch.setattr(livechain, "compute_snapshot", recording)
    chain = _q1_chain(_hold_model())
    chain.seed_plug(PLUG, 100.0)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_row(T0 + 10.0, GRID, 1000.0, reported=True)
    chain.on_tick(T0 + 12.0)
    chain.on_row(T0 + 20.0, GRID, 1100.0)
    chain.release_due(T0 + 24.0)
    chain.on_row(T0 + 24.5, PLUG, 300.0)
    metered.clear()
    # The battery times out: unavailable, and the sample's stamp lies before 24.5 s.
    chain.on_tick(T0 + 25.4)
    assert metered == [300.0]
    assert chain.last_push is not None and chain.last_push[1] is None


def test_a_tick_during_a_wait_for_the_meter_takes_no_grid_point_away() -> None:
    """26.2 D-19: the publish released by the meter's limit keeps its grid point.

    The meter holds its value. The battery is back after it was unavailable, a tick
    follows 2 s later and the meter's limit releases the publish at 45 s, stamped
    with the battery's write. The grid point between the write and the tick belongs
    to that value.
    """
    chain = LiveChain(
        _hold_model(),
        schedule=[(None, EMPTY_SET)],
        plug_ids=(PLUG,),
        grid_s=10,
        publish_rule="q1",
    )
    chain.seed_profile(GRID, 10.0, 44.5, "on_change")
    chain.seed_profile(BATTERY, 10.0, 10.2, "re_reporting")
    pushes = _recorded_pushes(chain)
    chain.on_row(T0, GRID, 1000.0)
    chain.on_row(T0, BATTERY, -100.0)
    chain.on_tick(T0 + 5.0)
    for n, at in enumerate((10.0, 20.0, 30.0)):
        chain.on_row(T0 + at, BATTERY, None, reported=n > 0)
        chain.on_tick(T0 + at + 5.0)
    chain.on_row(T0 + 39.0, BATTERY, -200.0)
    for at in (41.0, 51.0):
        chain.on_tick(T0 + at)

    stamps = [ts for ts, _value in pushes]
    assert [s.value for s in chain.steps if s.grid_ts - T0 == 40.0] == [800.0]
    assert stamps == sorted(stamps)

