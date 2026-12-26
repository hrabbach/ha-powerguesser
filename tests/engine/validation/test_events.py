"""Unit tests for the scoring module of the replay (plan 25-02, Task 3).

The rules under test: the exact binomial interval, the groups of a known run
(clear, beside outage, overlap), one-to-one matching with splits, the
false-alarm share of fully known periods, the off-day counts and the taught
split. Every case is hand-computed; nothing here reads a file.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from custom_components.powerguesser.engine.validation.events import (
    BESIDE_OUTAGE,
    CLEAR,
    FORCED,
    OPEN,
    OVERLAP,
    UNVERIFIED,
    VERIFIED,
    Detection,
    HitRate,
    KnownPeriod,
    KnownRun,
    MIN_RUNS_FOR_RATE,
    OUTAGE_SAMPLES,
    detections_from_steps,
    exact_interval,
    group_runs,
    limit_state,
    match_runs,
    pad_ms,
    score,
)

STEP_MS = 30_000
T0 = 1_800_000_000_000  # an epoch multiple of the 30 s grid


def _run(start_i: int, samples: int, *, device: str = "d", group: str = CLEAR) -> KnownRun:
    return KnownRun(
        device=device,
        start_ms=T0 + start_i * STEP_MS,
        end_ms=T0 + (start_i + samples) * STEP_MS,
        group=group,
    )


def _detection(
    start_i: int,
    end_i: int | None,
    *,
    device: str = "d",
    energy_wh: float = 100.0,
    closed: str = VERIFIED,
) -> Detection:
    return Detection(
        device=device,
        start_ms=T0 + start_i * STEP_MS,
        on_ms=T0 + start_i * STEP_MS,
        end_ms=None if end_i is None else T0 + end_i * STEP_MS,
        energy_wh=energy_wh,
        closed=closed,
    )


# --- interval ---------------------------------------------------------------


def test_interval_exact_reference_values() -> None:
    """3 of 13, 0 of 1 and 13 of 13 give the exact Clopper-Pearson bounds."""
    assert exact_interval(3, 13) == (5.0, 53.8)
    assert exact_interval(0, 1) == (0.0, 97.5)
    assert exact_interval(13, 13) == (75.3, 100.0)
    assert exact_interval(0, 0) is None
    assert exact_interval(4, 3) is None


def test_interval_is_shown_only_from_ten_clear_runs() -> None:
    """A device below MIN_RUNS_FOR_RATE shows counts only (D-04)."""
    assert MIN_RUNS_FOR_RATE == 10
    below = score(
        runs_by_device={"d": [_run(i * 5, 2) for i in range(9)]},
        detections_by_device={"d": [_detection(i * 5, i * 5 + 2) for i in range(9)]},
        padding=pad_ms(STEP_MS),
    )
    at_limit = score(
        runs_by_device={"d": [_run(i * 5, 2) for i in range(10)]},
        detections_by_device={"d": [_detection(i * 5, i * 5 + 2) for i in range(10)]},
        padding=pad_ms(STEP_MS),
    )
    assert below.devices[0].hit_rate.interval_pct is None
    assert below.devices[0].hit_rate.share_pct == 100.0
    assert at_limit.devices[0].hit_rate.interval_pct == (69.2, 100.0)


# --- groups -----------------------------------------------------------------


def _grouped(values: list[float], runs: list[KnownRun]) -> tuple[KnownRun, ...]:
    return group_runs(runs, values, first_ms=T0, step_ms=STEP_MS)


def test_groups_mark_a_gap_two_samples_away_as_beside_outage() -> None:
    """D-02: an outage within OUTAGE_SAMPLES on either side is never clear."""
    assert OUTAGE_SAMPLES == 2
    run = _run(5, 3)
    before = [1200.0] * 20
    before[3] = math.nan
    after = [1200.0] * 20
    after[10] = math.nan
    three_before = [1200.0] * 20
    three_before[2] = math.nan
    three_after = [1200.0] * 20
    three_after[11] = math.nan

    assert _grouped(before, [run])[0].group == BESIDE_OUTAGE
    assert _grouped(after, [run])[0].group == BESIDE_OUTAGE
    assert _grouped(three_before, [run])[0].group == CLEAR
    assert _grouped(three_after, [run])[0].group == CLEAR


def test_groups_mark_shared_time_as_overlap_and_touching_as_clear() -> None:
    """Two runs overlap only when they share time; touching is not sharing."""
    mine = _run(5, 3)
    theirs = _run(7, 3, device="other")
    touching = _run(8, 3, device="other")
    values = [1200.0] * 30

    shared = _grouped(values, [mine, theirs])
    assert [item.group for item in shared] == [OVERLAP, OVERLAP]
    assert [item.group for item in _grouped(values, [mine, touching])] == [CLEAR, CLEAR]


def test_groups_keep_an_owner_overlap_mark() -> None:
    """A line the owner marked overlap stays in the overlap group (D-05)."""
    marked = _run(5, 3, group=OVERLAP)
    values = [1200.0] * 20
    assert _grouped(values, [marked])[0].group == OVERLAP


def test_groups_prefer_beside_outage_over_overlap() -> None:
    """A run that is both is listed once, as beside outage."""
    mine = _run(5, 3)
    theirs = _run(7, 3, device="other")
    values = [1200.0] * 30
    values[4] = math.nan
    grouped = _grouped(values, [mine, theirs])
    assert [item.group for item in grouped] == [BESIDE_OUTAGE, OVERLAP]


# --- matching ---------------------------------------------------------------


def test_detections_match_with_one_sample_of_padding() -> None:
    """One sample of gap is a hit, two samples is a miss (D-03)."""
    run = _run(10, 3)
    padding = pad_ms(STEP_MS)
    assert padding == STEP_MS
    one_before = match_runs([run], [_detection(6, 9)], padding)
    two_before = match_runs([run], [_detection(6, 8)], padding)

    assert one_before[0].hit is True
    assert two_before[0].hit is False


def test_detections_of_one_run_are_a_hit_then_a_split() -> None:
    """D-30: the first detection of a run is the hit, the rest are splits."""
    run = _run(10, 4)
    matches = match_runs(
        [run], [_detection(10, 12), _detection(12, 14), _detection(20, 22)], STEP_MS
    )

    assert matches[0].detection is not None
    assert matches[0].detection.start_ms == T0 + 10 * STEP_MS
    assert [item.start_ms for item in matches[0].splits] == [T0 + 12 * STEP_MS]


def test_detections_never_serve_two_runs() -> None:
    """One detection is matched once, in time order."""
    first = _run(10, 4)
    second = _run(11, 4, device="d")
    matches = match_runs([first, second], [_detection(10, 15)], STEP_MS)

    assert matches[0].hit is True
    assert matches[1].hit is False


def test_detections_carry_their_closing_kind() -> None:
    """Every closing kind of a detection reaches the row (D-30)."""
    runs = [_run(2, 3), _run(12, 3), _run(22, 3), _run(32, 3)]
    detections = [
        _detection(2, 5, closed=VERIFIED, energy_wh=10.0),
        _detection(12, 15, closed=UNVERIFIED, energy_wh=20.0),
        _detection(22, 25, closed=FORCED, energy_wh=30.0),
        _detection(32, None, closed=OPEN, energy_wh=40.0),
    ]
    result = score(
        runs_by_device={"d": runs},
        detections_by_device={"d": detections},
        padding=STEP_MS,
    )
    assert result.devices[0].by_close == {
        VERIFIED: 1,
        UNVERIFIED: 1,
        FORCED: 1,
        OPEN: 1,
        "settled": 0,
    }
    assert result.devices[0].energy_wh == 100.0
    assert result.devices[0].splits == 0


# --- settled runs (26.1 D-16) -----------------------------------------------


def _ts(i: int) -> float:
    return (T0 + i * STEP_MS) / 1000.0


def _step(
    i: int,
    *,
    on: tuple[str, ...] = (),
    energy: dict[str, float] | None = None,
    settled: tuple = (),
    edge_i: int | None = None,
) -> SimpleNamespace:
    """A step record with only what the detections are built from."""
    return SimpleNamespace(
        grid_ts=_ts(i),
        result=SimpleNamespace(
            on=frozenset(on),
            energy_wh_delta=dict(energy or {}),
            settled=tuple(settled),
        ),
        closed=(),
        on_edge_ts={} if edge_i is None else {key: _ts(edge_i) for key in on},
    )


def _settled(key: str, start_i: int, energy_wh: float) -> SimpleNamespace:
    return SimpleNamespace(key=key, start_ts=_ts(start_i), energy_wh=energy_wh)


def test_settled_run_of_a_step_result_becomes_one_detection() -> None:
    """D-16: start is the pre-edge time, switch-on and end are the step's time."""
    from custom_components.powerguesser.engine.detect.online import (
        SettledRun,
        StepResult,
    )

    result = StepResult(
        grid_ts=_ts(20),
        device_w={"a": 0.0},
        on=frozenset(),
        unknown=frozenset(),
        match_score={},
        energy_wh_delta={"a": 142.5},
        unattributed_edges={"a": 0},
        unverified_episodes={"a": 0},
        unattributed_total=0,
        forced_off=0,
        estimated_w=0.0,
        settled=(SettledRun(key="a", start_ts=_ts(1), energy_wh=142.5),),
    )
    step = SimpleNamespace(grid_ts=_ts(20), result=result, closed=(), on_edge_ts={})

    assert detections_from_steps([step]) == {
        "a": (
            Detection(
                device="a",
                start_ms=T0 + STEP_MS,
                on_ms=T0 + 20 * STEP_MS,
                end_ms=T0 + 20 * STEP_MS,
                energy_wh=142.5,
                closed="settled",
            ),
        )
    }


def test_settled_energy_is_not_counted_again_in_a_running_detection() -> None:
    """D-16: the winner switches on again in the same step; energy counts once."""
    steps = [
        _step(
            20,
            on=("a",),
            energy={"a": 142.5 + 7.5},
            settled=(_settled("a", 1, 142.5),),
            edge_i=19,
        ),
        _step(21, on=("a",), energy={"a": 7.5}),
        _step(22, energy={"a": 0.0}),
    ]

    found = sorted(detections_from_steps(steps)["a"], key=lambda item: item.start_ms)

    assert [item.closed for item in found] == ["settled", FORCED]
    assert [item.energy_wh for item in found] == [142.5, 15.0]


def test_settled_detections_count_like_every_other_detection() -> None:
    """D-16: a hit, false on an off day, not judged outside every period."""
    steps = [
        _step(13, settled=(_settled("d", 10, 10.0),), energy={"d": 10.0}),
        _step(103, settled=(_settled("d", 100, 20.0),), energy={"d": 20.0}),
        _step(203, settled=(_settled("d", 200, 30.0),), energy={"d": 30.0}),
    ]
    detections = detections_from_steps(steps)["d"]

    def _score(items):
        return score(
            runs_by_device={"d": [_run(10, 3)]},
            detections_by_device={"d": items},
            padding=STEP_MS,
            periods=[_period(90, 20, kind="off")],
        )

    settled = _score(detections)
    plain = _score([replace(item, closed=VERIFIED) for item in detections])

    assert settled.devices[0].by_close == {
        VERIFIED: 0,
        UNVERIFIED: 0,
        FORCED: 0,
        OPEN: 0,
        "settled": 3,
    }
    assert settled.devices[0].hits == 1
    assert settled.devices[0].energy_wh == 60.0
    assert settled.false_alarm.known_period_detections == 1
    assert settled.false_alarm.false_detections == 1
    assert settled.false_alarm.false_energy_wh == 20.0
    assert settled.pooled == plain.pooled
    assert settled.false_alarm == plain.false_alarm
    assert settled.off_days == plain.off_days


# --- share ------------------------------------------------------------------


def _period(start_i: int, samples: int, *, kind: str, device: str = "d") -> KnownPeriod:
    return KnownPeriod(
        device=device,
        start_ms=T0 + start_i * STEP_MS,
        end_ms=T0 + (start_i + samples) * STEP_MS,
        kind=kind,
    )


def test_share_counts_only_detections_of_fully_known_periods() -> None:
    """D-07: false over all detections in complete periods, pooled."""
    run = _run(10, 3)
    detections = [
        _detection(10, 13),   # inside the period, overlaps the run: true
        _detection(20, 22),   # inside the period, no run: false
        _detection(40, 42),   # outside every period: not counted
    ]
    result = score(
        runs_by_device={"d": [run]},
        detections_by_device={"d": detections},
        padding=STEP_MS,
        periods=[_period(9, 20, kind="complete")],
    )

    assert result.false_alarm.known_period_detections == 2
    assert result.false_alarm.false_detections == 1
    assert result.false_alarm.share_pct == 50.0
    assert result.false_alarm.false_energy_wh == 100.0


def test_share_is_none_without_detections() -> None:
    """No detections reads 'n/a', never 0 % (D-07)."""
    result = score(
        runs_by_device={"d": [_run(10, 3)]},
        detections_by_device={"d": []},
        padding=STEP_MS,
        periods=[_period(9, 20, kind="complete")],
    )
    assert result.false_alarm.known_period_detections == 0
    assert result.false_alarm.share_pct is None
    assert limit_state(result.false_alarm.share_pct, 5.0, lower_is_better=True) == "n/a"


def test_share_of_an_off_period_makes_every_detection_false() -> None:
    """In an off period every detection is a false run (D-08)."""
    detections = [_detection(10, 12), _detection(14, 16)]
    result = score(
        runs_by_device={"d": []},
        detections_by_device={"d": detections},
        padding=STEP_MS,
        periods=[_period(9, 10, kind="off")],
    )
    assert result.false_alarm.known_period_detections == 2
    assert result.false_alarm.false_detections == 2
    assert result.false_alarm.share_pct == 100.0


def test_share_ignores_a_detection_at_the_end_of_the_period() -> None:
    """A period is half open: a detection starting at its end is outside."""
    result = score(
        runs_by_device={"d": []},
        detections_by_device={"d": [_detection(19, 21)]},
        padding=STEP_MS,
        periods=[_period(9, 10, kind="off")],
    )
    assert result.false_alarm.known_period_detections == 0
    assert result.false_alarm.share_pct is None


def test_share_pools_over_devices() -> None:
    """The share is pooled, not averaged over devices (D-07)."""
    result = score(
        runs_by_device={"a": [], "b": []},
        detections_by_device={
            "a": [_detection(10, 12, device="a")],
            "b": [
                _detection(10, 12, device="b"),
                _detection(12, 14, device="b"),
                _detection(14, 16, device="b"),
            ],
        },
        padding=STEP_MS,
        periods=[
            KnownPeriod(device="a", start_ms=T0, end_ms=T0 + 30 * STEP_MS, kind="off"),
            KnownPeriod(device="b", start_ms=T0, end_ms=T0 + 30 * STEP_MS, kind="off"),
        ],
    )
    assert result.false_alarm.known_period_detections == 4
    assert result.false_alarm.false_detections == 4
    assert result.false_alarm.share_pct == 100.0


def test_off_days_split_by_the_period_own_offset() -> None:
    """Two local days give two rows, in the period's own UTC offset."""
    # 2026-06-01T23:00Z to 2026-06-03T01:00Z at +02:00 covers 06-02 and 06-03.
    start = int(datetime(2026, 6, 1, 23, 0, tzinfo=timezone.utc).timestamp() * 1000)
    end = int(datetime(2026, 6, 3, 1, 0, tzinfo=timezone.utc).timestamp() * 1000)
    detections = [
        Detection(
            device="d",
            start_ms=start + 3_600_000,  # 06-02T00:00Z -> 02:00+02:00
            on_ms=start + 3_600_000,
            end_ms=start + 3_700_000,
            energy_wh=50.0,
            closed=VERIFIED,
        )
    ]
    result = score(
        runs_by_device={"d": []},
        detections_by_device={"d": detections},
        padding=STEP_MS,
        periods=[
            KnownPeriod(
                device="d",
                start_ms=start,
                end_ms=end,
                kind="off",
                utc_offset_minutes=120,
            )
        ],
    )
    rows = result.off_days
    assert [(row.day, row.detections) for row in rows] == [
        ("2026-06-02", 1),
        ("2026-06-03", 0),
    ]
    assert rows[0].energy_wh == 50.0
    assert rows[0].utc_offset_minutes == 120
    assert result.limits.off_day_state == "met"  # one detection against a limit of one


def test_detections_taught_split_uses_the_version_trained_at() -> None:
    """A run that ended at or before trained_at is in the taught group (D-06)."""
    early = _run(2, 3)
    late = _run(10, 3)
    detections = [_detection(2, 5), _detection(10, 13)]
    result = score(
        runs_by_device={"d": [early, late]},
        detections_by_device={"d": detections},
        padding=STEP_MS,
        trained_at_ms={"d": T0 + 6 * STEP_MS},
    )
    row = result.devices[0]
    assert (row.taught.hits, row.taught.clear_runs) == (1, 1)
    assert (row.not_taught.hits, row.not_taught.clear_runs) == (1, 1)


def test_unknown_steps_and_limits_reach_the_row() -> None:
    """The row carries the unknown-step count and the three limit states."""
    result = score(
        runs_by_device={"d": [_run(10, 3)]},
        detections_by_device={"d": [_detection(10, 13)]},
        padding=STEP_MS,
        unknown_steps={"d": 7},
    )
    assert result.devices[0].unknown_steps == 7
    assert result.limits.hit_state == "n/a"  # one clear run, no percentage yet
    assert result.limits.false_state == "n/a"
    assert result.limits.off_day_state == "n/a"


def test_limits_state_helper() -> None:
    """A limit without a figure reads n/a; otherwise met or not met."""
    assert limit_state(None, 5.0, lower_is_better=True) == "n/a"
    assert limit_state(4.9, 5.0, lower_is_better=True) == "met"
    assert limit_state(5.1, 5.0, lower_is_better=True) == "not met"
    assert limit_state(90.0, 90.0, lower_is_better=False) == "met"
    assert limit_state(89.9, 90.0, lower_is_better=False) == "not met"


def test_hit_rate_percent_is_rounded_to_one_decimal() -> None:
    """A percentage is rounded once, when it is shown."""
    rate = HitRate(hits=3, clear_runs=13)
    assert rate.share_pct == 23.1
    assert HitRate(hits=0, clear_runs=0).share_pct is None


def test_events_module_is_deterministic_for_equal_inputs() -> None:
    """The same inputs give the same figures, run after run."""
    runs = [_run(i * 4, 2) for i in range(12)]
    detections = [_detection(i * 4, i * 4 + 3) for i in range(12)]
    first = score(
        runs_by_device={"d": runs}, detections_by_device={"d": detections}, padding=STEP_MS
    )
    second = score(
        runs_by_device={"d": runs}, detections_by_device={"d": detections}, padding=STEP_MS
    )
    assert first == second
    assert first.pooled.interval_pct is not None


@pytest.mark.parametrize("samples", [1, 2, 5])
def test_group_runs_keeps_the_run_times(samples: int) -> None:
    """Grouping never rewrites a run's times or its device."""
    run = _run(5, samples)
    grouped = _grouped([1200.0] * 30, [run])[0]
    assert grouped.start_ms == run.start_ms
    assert grouped.end_ms == run.end_ms
    assert grouped.device == run.device


def test_off_day_uses_a_utc_offset_of_the_period() -> None:
    """Without an offset the day is the UTC day."""
    start = int(datetime(2026, 6, 1, 23, 0, tzinfo=timezone.utc).timestamp() * 1000)
    end = start + 4 * 3_600_000
    result = score(
        runs_by_device={"d": []},
        detections_by_device={"d": []},
        padding=STEP_MS,
        periods=[KnownPeriod(device="d", start_ms=start, end_ms=end, kind="off")],
    )
    assert [row.day for row in result.off_days] == ["2026-06-01", "2026-06-02"]
    assert all(row.detections == 0 for row in result.off_days)


def test_a_period_of_another_kind_is_refused() -> None:
    """Only off and complete are known period kinds."""
    with pytest.raises(ValueError):
        score(
            runs_by_device={"d": []},
            detections_by_device={"d": []},
            padding=STEP_MS,
            periods=[
                KnownPeriod(device="d", start_ms=T0, end_ms=T0 + STEP_MS, kind="maybe")
            ],
        )


def test_off_day_rows_keep_the_period_order() -> None:
    """Periods are listed in time order, so the report is stable."""
    result = score(
        runs_by_device={"d": []},
        detections_by_device={"d": []},
        padding=STEP_MS,
        periods=[
            KnownPeriod(
                device="d",
                start_ms=T0 + 3 * 86_400_000,
                end_ms=T0 + 3 * 86_400_000 + 3_600_000,
                kind="off",
            ),
            KnownPeriod(
                device="d",
                start_ms=T0,
                end_ms=T0 + 3_600_000,
                kind="off",
            ),
        ],
    )
    assert [row.day for row in result.off_days] == sorted(row.day for row in result.off_days)


def test_a_later_period_does_not_change_an_earlier_day_count() -> None:
    """Two off periods of one device count their own days separately."""
    start = int(datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
    later = start + timedelta(days=5).total_seconds() * 1000
    result = score(
        runs_by_device={"d": []},
        detections_by_device={"d": []},
        padding=STEP_MS,
        periods=[
            KnownPeriod(device="d", start_ms=int(start), end_ms=int(start) + 3_600_000, kind="off"),
            KnownPeriod(device="d", start_ms=int(later), end_ms=int(later) + 3_600_000, kind="off"),
        ],
    )
    assert [row.day for row in result.off_days] == ["2026-06-01", "2026-06-06"]
