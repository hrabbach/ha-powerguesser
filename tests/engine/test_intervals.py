"""Unit tests for the interval profiling and event gating engine."""

from collections import deque
from collections.abc import Callable, Collection, Sequence
from itertools import accumulate
import math
import random

import pytest

from custom_components.powerguesser.engine import intervals
from custom_components.powerguesser.engine.bootstrap import rows_from_history
from custom_components.powerguesser.engine.intervals import (
    EVENT_TYPE_MIN_S,
    FALLBACK_INTERVAL_S,
    MIN_DELTAS,
    PUBLISH_HYSTERESIS_S,
    STALE_FACTOR,
    WINDOW,
    ZERO_W_EPS,
    EventType,
    IntervalProfiler,
    MeasuredFrom,
    Mode,
    SourceProfile,
    effective_interval,
    gate,
)
from custom_components.powerguesser.engine.model import Role
from custom_components.powerguesser.engine.settle import (
    ON_CHANGE_AFTER_S,
    STALE_AFTER_S,
    ReReportDetector,
    SettleAligner,
)


def test_constants() -> None:
    """Verify required constants."""
    assert WINDOW == 120
    assert MIN_DELTAS == 20
    assert STALE_FACTOR == 2.5
    assert FALLBACK_INTERVAL_S == 30.0
    assert ZERO_W_EPS == 0.5
    assert PUBLISH_HYSTERESIS_S == 1.0
    assert EVENT_TYPE_MIN_S[EventType.STEP] == 90.0
    assert EVENT_TYPE_MIN_S[EventType.SHORT_EVENT] == 10.0
    assert EVENT_TYPE_MIN_S[EventType.CYCLE_SHAPE] == 180.0
    assert EVENT_TYPE_MIN_S[EventType.CONTINUOUS] == 0.0


def test_single_observation_gives_no_delta() -> None:
    """A single sample yields no deltas and no published median."""
    profiler = IntervalProfiler()
    changed = profiler.observe(100.0, reported=False, w=50.0)
    assert not changed
    assert profiler.delta_count == 0
    assert profiler.median_s is None
    assert profiler.p90_s is None
    assert profiler.last_ts == 100.0


def test_deltas_across_unavailable_skipped() -> None:
    """Deltas spanning unavailable/unknown (w is None) samples are never counted."""
    profiler = IntervalProfiler()
    profiler.observe(10.0, reported=False, w=100.0)
    profiler.observe(40.0, reported=False, w=None)  # unavailable
    profiler.observe(70.0, reported=False, w=100.0)
    assert profiler.delta_count == 0
    assert profiler.median_s is None


def test_window_capped_at_120() -> None:
    """Counted deltas are capped at WINDOW (120)."""
    profiler = IntervalProfiler()
    t = 0.0
    for _ in range(150):
        t += 10.0
        profiler.observe(t, reported=False, w=100.0)
    assert profiler.delta_count == WINDOW
    assert profiler.median_s == 10.0


def test_histogram() -> None:
    """Histogram returns counts of rounded deltas."""
    profiler = IntervalProfiler()
    t = 0.0
    profiler.observe(t, reported=False, w=100.0)
    for _ in range(10):
        t += 10.2
        profiler.observe(t, reported=False, w=100.0)
    for _ in range(15):
        t += 20.4
        profiler.observe(t, reported=False, w=100.0)
    hist = profiler.histogram()
    assert hist == {10: 10, 20: 15}


def test_on_change_publishes_change_cadence() -> None:
    """D-23: 21 changes 31 s apart publish 31.0 with mode ON_CHANGE and measured_from CHANGES."""
    profiler = IntervalProfiler()
    t = 0.0
    # 20 samples -> 19 deltas -> median_s is None
    for i in range(20):
        profiler.observe(t, reported=False, w=100.0 + i)
        t += 31.0
    assert profiler.delta_count == 19
    assert profiler.median_s is None
    assert profiler.mode == Mode.ON_CHANGE
    snap = profiler.snapshot("test_entity")
    assert snap.measured_from is None

    # 21st sample -> 20th delta -> published
    changed = profiler.observe(t, reported=False, w=150.0)
    assert changed
    assert profiler.delta_count == 20
    assert profiler.median_s == 31.0
    assert profiler.mode == Mode.ON_CHANGE
    snap = profiler.snapshot("test_entity")
    assert snap.measured_from == MeasuredFrom.CHANGES


def test_on_change_skips_zero_w_deltas() -> None:
    """D-23: 20 changes 30 s apart, then 0 W sample followed 3600 s later by 50 W -> delta skipped."""
    profiler = IntervalProfiler()
    t = 0.0
    for i in range(21):
        profiler.observe(t, reported=False, w=50.0 + i)
        t += 30.0
    assert profiler.delta_count == 20
    assert profiler.median_s == 30.0

    # Next sample is 0 W
    profiler.observe(t, reported=False, w=0.0)
    assert profiler.delta_count == 21

    # 3600 s later, changes to 50 W -> skipped because previous sample sat at 0 W
    t += 3600.0
    profiler.observe(t, reported=False, w=50.0)
    assert profiler.delta_count == 21
    assert profiler.median_s == 30.0


def test_re_reporting_counts_zero_w_deltas() -> None:
    """D-11/D-24: 0 W change + 22 re-reports of 0 W 30 s apart -> 2 skipped, 20 counted, mode RE_REPORTING."""
    profiler = IntervalProfiler()
    t = 0.0
    # Sample 0: 0 W change
    profiler.observe(t, reported=False, w=0.0)

    # 22 re-reports of 0 W
    for i in range(22):
        t += 30.0
        profiler.observe(t, reported=True, w=0.0)

    # First 2 re-reports occurred while mode was still ON_CHANGE, so deltas were skipped.
    # Third re-report flipped mode to RE_REPORTING, so that delta and all subsequent 19 deltas count.
    assert profiler.delta_count == 20
    assert profiler.mode == Mode.RE_REPORTING
    assert profiler.median_s == 30.0
    snap = profiler.snapshot("battery")
    assert snap.measured_from == MeasuredFrom.REPORTS


def test_on_change_never_stale() -> None:
    """D-15/D-23: An on-change profiler with a 31 s median returns default STALE_AFTER_S."""
    profiler = IntervalProfiler()
    t = 0.0
    for i in range(21):
        profiler.observe(t, reported=False, w=100.0 + i)
        t += 31.0
    assert profiler.mode == Mode.ON_CHANGE
    assert profiler.median_s == 31.0
    assert profiler.stale_after_s() == STALE_AFTER_S
    assert profiler.stale_after_s() == 90.0


def test_single_stray_report_stays_on_change() -> None:
    """D-24: One stray re-report leaves mode ON_CHANGE, 0 W delta still skipped, stale_after 90s."""
    profiler = IntervalProfiler()
    t = 0.0
    for i in range(21):
        profiler.observe(t, reported=False, w=100.0 + i)
        t += 31.0
    assert profiler.mode == Mode.ON_CHANGE

    # One single re-report
    t += 31.0
    profiler.observe(t, reported=True, w=120.0)
    assert profiler.mode == Mode.ON_CHANGE

    # 0 W sample then 50 W sample
    t += 31.0
    profiler.observe(t, reported=False, w=0.0)
    count_before = profiler.delta_count
    t += 3600.0
    profiler.observe(t, reported=False, w=50.0)
    assert profiler.delta_count == count_before
    assert profiler.stale_after_s() == 90.0


def test_profiler_mode_follows_shared_detector() -> None:
    """D-24: Detector flipped outside makes profiler RE_REPORTING; duplicate reports do not recount."""
    detector = ReReportDetector()
    profiler = IntervalProfiler(detector)
    assert profiler.mode == Mode.ON_CHANGE

    detector.observe_report(10.0)
    detector.observe_report(20.0)
    detector.observe_report(30.0)
    assert detector.re_reporting is True
    assert profiler.mode == Mode.RE_REPORTING

    # Observing same timestamp through profiler changes nothing
    profiler.observe(30.0, reported=True, w=100.0)
    assert detector.re_reporting is True


def test_publish_hysteresis() -> None:
    """Review LOW: Unrounded median must move by at least 1.0 s before republishing."""
    profiler = IntervalProfiler()
    t = 0.0
    # 20 deltas of 30.4 s
    profiler.observe(t, reported=False, w=10.0)
    for _ in range(20):
        t += 30.4
        profiler.observe(t, reported=False, w=10.0)
    assert profiler.median_s == pytest.approx(30.4)

    # Deltas of 30.6 filling the window keep median_s 30.4 and observe returns False
    drifted = False
    for _ in range(WINDOW):
        t += 30.6
        if profiler.observe(t, reported=False, w=10.0):
            drifted = True
    assert not drifted
    assert profiler.median_s == pytest.approx(30.4)

    # Deltas of 31.5 filling the window publish 31.5 and observe returns True
    jumped = False
    for _ in range(WINDOW):
        t += 31.5
        if profiler.observe(t, reported=False, w=10.0):
            jumped = True
    assert jumped
    assert profiler.median_s == pytest.approx(31.5)


def test_restored_flag() -> None:
    """Review LOW: restore() sets restored flag, live data replaces it, and re_reporting marks detector."""
    profiler = IntervalProfiler()
    profiler.restore(30.5, 33.0, "on_change")
    assert profiler.restored is True
    assert profiler.median_s == 30.5
    assert profiler.p90_s == 33.0
    assert profiler.mode == Mode.ON_CHANGE
    assert profiler.detector.re_reporting is False

    # 20 live deltas of 30.0 replace restored median even if diff < 1.0
    t = 0.0
    profiler.observe(t, reported=False, w=100.0)
    for _ in range(20):
        t += 30.0
        profiler.observe(t, reported=False, w=100.0)
    assert profiler.median_s == 30.0
    assert profiler.restored is False

    # Restoring re_reporting mode marks detector and updates staleness immediately
    p2 = IntervalProfiler()
    p2.restore(10.0, 11.0, "re_reporting")
    assert p2.detector.re_reporting is True
    assert p2.mode == Mode.RE_REPORTING
    assert p2.stale_after_s() == 25.0


def test_effective_interval() -> None:
    """D-13/D-23 as amended on 2026-12-21: the largest median that counts, or (30.0, True).

    Every re-reporting median counts; an on-change median counts only up to
    ON_CHANGE_AFTER_S. When no median counts, the largest median of all is used.
    """
    p1 = SourceProfile("s1", Mode.RE_REPORTING, 30.2, 31.0, 50, False)
    p2 = SourceProfile("s2", Mode.ON_CHANGE, 31.0, 32.0, 50, False)
    assert effective_interval([p1, p2]) == (31.0, False)
    assert effective_interval([p2, p1]) == (31.0, False)

    slow = SourceProfile("s3", Mode.ON_CHANGE, 305.3, 327.0, 50, False)
    assert effective_interval([p1, slow]) == (30.2, False)
    assert effective_interval([slow, p1]) == (30.2, False)
    assert effective_interval([p1, p2, slow]) == (31.0, False)
    assert effective_interval([slow]) == (305.3, False)

    p_none1 = SourceProfile("s1", Mode.ON_CHANGE, None, None, 5, False)
    p_none2 = SourceProfile("s2", Mode.RE_REPORTING, None, None, 10, False)
    assert effective_interval([p_none1, p_none2]) == (30.0, True)
    assert effective_interval([p_none2, slow]) == (305.3, False)
    assert effective_interval([]) == (30.0, True)


# D-23 as amended on 2026-12-21 (GitHub issue #5, debug session
# on-change-effective-interval): a slow on-change source is held, not the interval.

RR = Mode.RE_REPORTING
OC = Mode.ON_CHANGE


def _profiles(medians: dict[str, tuple[Mode, float]]) -> list[SourceProfile]:
    return [
        SourceProfile(eid, mode, median_s, median_s, 50, False)
        for eid, (mode, median_s) in medians.items()
    ]


@pytest.mark.parametrize(
    ("medians", "expected_s"),
    [
        pytest.param(
            {"grid": (RR, 7.0), "solar": (RR, 30.1), "battery": (OC, 305.3)},
            30.1,
            id="S1-issue-5-cloud-battery",
        ),
        pytest.param(
            {"grid": (RR, 7.0), "solar": (RR, 30.1), "battery": (OC, 31.3)},
            31.3,
            id="S2-issue-5-mqtt-battery",
        ),
        pytest.param(
            {"grid": (OC, 31.6), "solar": (OC, 31.7), "battery": (OC, 32.5)},
            32.5,
            id="S3-reference-install-all-on-change",
        ),
        pytest.param(
            {"grid": (OC, 10.0), "solar": (RR, 10.0)},
            10.0,
            id="S4-issue-1-grid-changes-every-poll",
        ),
        pytest.param(
            {"grid": (OC, 29.9), "solar": (RR, 5.0)},
            29.9,
            id="S5-on-change-load-meter",
        ),
        pytest.param(
            {"grid": (RR, 30.0), "battery": (OC, 50.5)},
            30.0,
            id="S6-on-change-just-above-45",
        ),
        pytest.param(
            {"grid": (OC, 10.0), "battery": (OC, 299.7)},
            10.0,
            id="S7-all-on-change-slow-battery",
        ),
        pytest.param(
            {"grid": (OC, 60.0), "battery": (OC, 299.7)},
            299.7,
            id="no-median-counts-largest-of-all",
        ),
        pytest.param(
            {"grid": (RR, 7.0), "battery": (RR, 300.0)},
            300.0,
            id="slow-re-reporting-counts",
        ),
    ],
)
def test_a_slow_on_change_source_does_not_set_the_interval(
    medians: dict[str, tuple[Mode, float]], expected_s: float
) -> None:
    """Re-reporting medians count; an on-change median only up to 45 s; else all."""
    profiles = _profiles(medians)
    assert effective_interval(profiles) == (expected_s, False)
    assert effective_interval(reversed(profiles)) == (expected_s, False)


@pytest.mark.parametrize(
    ("on_change_s", "expected_s"),
    [(45.0, 45.0), (45.001, 7.0)],
)
def test_an_on_change_median_counts_up_to_45_s(
    on_change_s: float, expected_s: float
) -> None:
    """ON_CHANGE_AFTER_S is the inclusive limit: the aligner holds a source after it."""
    assert ON_CHANGE_AFTER_S == 45.0
    profiles = _profiles({"grid": (RR, 7.0), "battery": (OC, on_change_s)})
    assert effective_interval(profiles) == (expected_s, False)


def test_issue_5_writes_keep_step_and_cycle_shape_enabled() -> None:
    """GitHub issue #5: grid re-reports every 7 s, solar every 30 s, battery changes at 300 s.

    Before 0.8.2 the battery's change cadence was the effective interval and
    only `continuous` was enabled.
    """
    grid, solar, battery = IntervalProfiler(), IntervalProfiler(), IntervalProfiler()
    end_s = 21 * 300.0
    for n in range(int(end_s // 7.0) + 1):
        grid.observe(7.0 * n, reported=n > 0, w=500.0)
    for n in range(int(end_s // 30.0) + 1):
        solar.observe(30.0 * n, reported=n > 0, w=1200.0)
    for n in range(21):
        battery.observe(300.0 * n, reported=False, w=-300.0 - n)

    profiles = [
        grid.snapshot("grid"),
        solar.snapshot("solar"),
        battery.snapshot("battery"),
    ]
    assert [(p.mode, p.median_s) for p in profiles] == [
        (RR, 7.0),
        (RR, 30.0),
        (OC, 300.0),
    ]
    effective_s, assumed = effective_interval(profiles)
    assert (effective_s, assumed) == (30.0, False)
    enabled, _disabled = gate(effective_s, assumed)
    assert enabled == (EventType.STEP, EventType.CYCLE_SHAPE, EventType.CONTINUOUS)


def test_gate() -> None:
    """SRC-07 / D-18: Gating rules, catalogue ordering, inclusive boundary, and assumed reasons."""
    enabled, disabled = gate(31.0, False)
    assert enabled == (EventType.STEP, EventType.CYCLE_SHAPE, EventType.CONTINUOUS)
    assert disabled == {
        EventType.SHORT_EVENT: "short_event disabled: needs ≤5 s interval, effective is 31 s"
    }

    # Adjacency: 45.0 s enables step, 45.001 s disables step
    en45, dis45 = gate(45.0, False)
    assert EventType.STEP in en45

    en45_001, dis45_001 = gate(45.001, False)
    assert EventType.STEP not in en45_001
    assert dis45_001[EventType.STEP] == "step disabled: needs ≤45 s interval, effective is 45 s"

    # Assumed suffix
    _, dis_assumed = gate(30.0, True)
    assert dis_assumed[EventType.SHORT_EVENT] == "short_event disabled: needs ≤5 s interval, effective is 30 s (assumed)"


# Bursts: one poll that writes the same entity several times (GitHub issue #1).
# The burst, staleness and minimum tests are adapted from Styx85's patch there.

# 19 gaps of 2 to 10 ms: the first write of a poll and 19 more.
BURST_GAPS_S = [0.002 * (1 + i % 5) for i in range(19)]


def _write_poll(
    profiler: IntervalProfiler,
    t: float,
    values: Sequence[float | None],
    gaps_s: Sequence[float],
) -> bool:
    """Write the values of one poll from t on; an unchanged value is a re-report, as in HA."""
    changed = False
    for offset, w in zip(accumulate(gaps_s, initial=0.0), values, strict=True):
        reported = profiler.prev_ts is not None and w == profiler.prev_w
        changed |= profiler.observe(t + offset, reported=reported, w=w)
    return changed


def test_burst_of_re_reports_counts_as_one_sample() -> None:
    """A new value every 10 s, each written 20 times within 0.11 s, is a 10 s source."""
    profiler = IntervalProfiler()
    for n in range(60):
        _write_poll(profiler, 10.0 * n, [100.0 + n] * 20, BURST_GAPS_S)
        assert profiler.stale_after_s() >= 25.0
    assert profiler.delta_count == 59
    assert profiler.mode == Mode.ON_CHANGE
    assert profiler.median_s == 10.0
    assert profiler.p90_s == 10.0
    assert profiler.stale_after_s() == STALE_AFTER_S
    # last_ts is the last write, not the start of the burst
    assert profiler.last_ts == pytest.approx(590.0 + sum(BURST_GAPS_S))


@pytest.mark.parametrize(
    ("steps_w", "mode"),
    [
        pytest.param([0] * 10 + [1] * 10, Mode.ON_CHANGE, id="change-inside"),
        pytest.param([i // 5 for i in range(20)], Mode.ON_CHANGE, id="four-values"),
        pytest.param([0, 1, 2], Mode.ON_CHANGE, id="three-changes-no-re-report"),
    ],
)
def test_value_changes_inside_a_burst_count_as_one_sample(
    steps_w: list[int], mode: Mode
) -> None:
    """The value may change inside a burst, e.g. a template that adds up three phases."""
    profiler = IntervalProfiler()
    for n in range(60):
        values = [100.0 + 10 * n + step for step in steps_w]
        _write_poll(profiler, 10.0 * n, values, BURST_GAPS_S[: len(values) - 1])
    assert profiler.mode == mode
    assert profiler.delta_count == 59
    assert profiler.median_s == 10.0


def test_wide_burst_counts_as_one_sample() -> None:
    """21 writes spread over 1.2 s: each is close to the one before, not to the first."""
    profiler = IntervalProfiler()
    for n in range(60):
        _write_poll(profiler, 10.0 * n, [100.0 + n] * 21, [0.06] * 20)
    assert profiler.delta_count == 59
    assert profiler.median_s == 10.0
    assert profiler.stale_after_s() == STALE_AFTER_S


@pytest.mark.parametrize("writes", [1, 2, 3])
def test_a_poll_written_twice_publishes_the_poll_interval(writes: int) -> None:
    """A new value, then the same value 10 ms later; every 10.021 s, one poll 14 s late.

    The grid meter of the second report on GitHub issue #1 (waltastic1): 0.8.0 counted
    the 10 ms as an interval, so the window held as many ~0 s deltas as ~10 s ones, the
    published median flipped between 0.01 s and 5 s while it filled, and the source
    timed out 25 ms after each poll. One and three writes per poll are the neighbours.
    """
    profiler = IntervalProfiler()
    published: set[float] = set()
    timeouts: list[float] = []
    t = 0.0
    for n in range(80):
        _write_poll(profiler, t, [400.0 + n] * writes, [0.010] * (writes - 1))
        if profiler.median_s is not None:
            published.add(round(profiler.median_s, 3))
            timeouts.append(profiler.stale_after_s())
        t += 14.0 if n == 69 else 10.021
    assert published == {10.021}
    assert profiler.histogram() == {10: 78, 14: 1}
    assert profiler.p90_s == pytest.approx(10.021)
    assert min(timeouts) >= STALE_FACTOR * 10.0


@pytest.mark.parametrize(("gap_s", "deltas"), [(0.499, 0), (0.5, 1)])
def test_burst_gap_boundary(gap_s: float, deltas: int) -> None:
    """Writes less than 0.5 s apart are one sample, 0.5 s apart are two."""
    profiler = IntervalProfiler()
    profiler.observe(0.0, reported=False, w=100.0)
    profiler.observe(gap_s, reported=False, w=101.0)
    assert profiler.delta_count == deltas


def test_fast_source_is_not_one_endless_burst() -> None:
    """A burst ends after 2 s, so a real 0.25 s source is measured at 2 s."""
    profiler = IntervalProfiler()
    for i in range(200):
        profiler.observe(0.25 * i, reported=False, w=100.0 + i)
    assert profiler.histogram() == {2: 24}
    assert profiler.median_s == 2.0


@pytest.mark.parametrize(
    ("values", "deltas"),
    [
        # The gap between two polls borders on an unavailable write: not counted.
        pytest.param([None, 1.0, 1.0, 1.0], 0, id="start"),
        pytest.param([1.0, 1.0, 1.0, None], 0, id="end"),
        # The gap from the last available write to the next poll is a real one.
        pytest.param([1.0, 1.0, None, 1.0, 1.0], 29, id="inside"),
    ],
)
def test_unavailable_write_ends_a_burst(
    values: list[float | None], deltas: int
) -> None:
    """Unavailable is never part of a burst and never adds a delta of milliseconds."""
    profiler = IntervalProfiler()
    for n in range(30):
        poll = [None if v is None else 100.0 + n for v in values]
        _write_poll(profiler, 10.0 * n, poll, [0.005] * (len(poll) - 1))
    assert profiler.delta_count == deltas
    assert profiler.median_s == (pytest.approx(9.985) if deltas else None)


@pytest.mark.parametrize(
    ("values", "deltas"),
    [([0.0, 50.0], 29), ([50.0, 0.0, 50.0], 29), ([50.0, 0.0], 0)],
)
def test_on_change_zero_w_rule_uses_the_last_write_of_a_burst(
    values: list[float], deltas: int
) -> None:
    """D-23: the value held until the next poll is the last one; only that one can be 0 W."""
    profiler = IntervalProfiler()
    for n in range(30):
        poll = [v + n if v else 0.0 for v in values]
        _write_poll(profiler, 10.0 * n, poll, [0.005] * (len(poll) - 1))
    assert profiler.mode == Mode.ON_CHANGE
    assert profiler.delta_count == deltas
    assert profiler.median_s == (10.0 if deltas else None)


def test_equal_or_older_timestamp_leaves_the_burst_unchanged() -> None:
    """A write that is not newer than the last one moves neither the time, value nor burst."""
    profiler = IntervalProfiler()
    profiler.observe(100.0, reported=False, w=50.0)
    profiler.observe(100.005, reported=False, w=51.0)
    profiler.observe(100.005, reported=False, w=None)
    profiler.observe(99.0, reported=False, w=0.0)
    assert profiler.last_ts == 100.005
    profiler.observe(110.0, reported=False, w=52.0)
    assert profiler.histogram() == {10: 1}


@pytest.mark.parametrize("median_s", [0.0055, 0.499])
@pytest.mark.parametrize("mode", list(Mode))
def test_restore_drops_a_median_no_source_can_have(median_s: float, mode: Mode) -> None:
    """0.8.0 stored medians of milliseconds: the mode stays, the first live median replaces it."""
    profiler = IntervalProfiler()
    profiler.restore(median_s, 0.6, mode.value)
    assert profiler.median_s is None
    assert profiler.p90_s is None
    assert profiler.restored is False
    assert profiler.mode == mode
    assert profiler.stale_after_s() == STALE_AFTER_S

    changed = [
        _write_poll(profiler, 10.0 * n, [100.0 + n] * 20, BURST_GAPS_S)
        for n in range(21)
    ]
    assert changed[-1] is True
    assert profiler.median_s == 10.0
    assert profiler.restored is False
    expected = 25.0 if mode == Mode.RE_REPORTING else STALE_AFTER_S
    assert profiler.stale_after_s() == expected


def test_restore_keeps_the_smallest_median_a_source_can_have() -> None:
    """Writes 0.5 s apart are samples, so a stored 0.5 s is a real median."""
    profiler = IntervalProfiler()
    profiler.restore(0.5, 0.6, "re_reporting")
    assert profiler.median_s == 0.5
    assert profiler.restored is True


def test_effective_interval_is_at_least_one_second() -> None:
    """The detection grid rounds this value and divides by it, so it must never round to 0."""
    burst = SourceProfile("burst", Mode.RE_REPORTING, 0.003, 0.6, 120, False)
    fast = SourceProfile("fast", Mode.RE_REPORTING, 0.5, 0.6, 120, False)
    real = SourceProfile("real", Mode.RE_REPORTING, 1.2, 1.4, 120, False)
    assert effective_interval([burst]) == (1.0, False)
    assert effective_interval([burst, fast]) == (1.0, False)
    assert effective_interval([fast, real]) == (1.2, False)


def test_burst_source_history_imports_without_false_gaps() -> None:
    """The recorder import marks a gap after 3 published intervals: 30 s here, not 15 ms."""
    profiler = IntervalProfiler()
    # The value repeats at every second poll, so the source re-reports (D-24).
    for n in range(60):
        _write_poll(profiler, 10.0 * n, [100.0 + n // 2] * 20, BURST_GAPS_S)
    assert profiler.mode == Mode.RE_REPORTING
    assert profiler.median_s is not None

    # One recorder row per value, last reported at the end of its burst; 60 s are missing.
    starts = [10.0 * n for n in range(60)] + [10.0 * n + 60.0 for n in range(60, 120)]
    states = [(str(100 + n), t, t + 0.11) for n, t in enumerate(starts)]
    rows = rows_from_history(
        states,
        ch=1,
        unit_factor=1.0,
        mode=profiler.mode.value,
        interval_s=profiler.median_s,
    )
    assert [ts for ts, _ch, w in rows if w is None] == [590_110 + 30_000]


@pytest.mark.parametrize("reported", [True, False])
@pytest.mark.parametrize("interval_s", [1.0, 30.0])
def test_single_writes_are_all_counted(interval_s: float, reported: bool) -> None:
    """A source that writes once per poll is measured as before, also with 10 % jitter."""
    profiler = IntervalProfiler()
    jitter = [0.0, 0.1, -0.1, 0.05, -0.05]
    for i in range(101):
        t = interval_s * (i + jitter[i % 5])
        profiler.observe(t, reported=reported, w=100.0 if reported else 100.0 + i)
    assert profiler.delta_count == 100
    assert profiler.median_s == pytest.approx(interval_s, rel=0.11)
    expected = 2.5 * profiler.median_s if reported else STALE_AFTER_S
    assert profiler.stale_after_s() == expected


def test_rare_value_changes_keep_the_report_interval() -> None:
    """A 10 s re-reporter whose value changes every 300 s still times out after 25 s (D-15)."""
    profiler = IntervalProfiler()
    for n in range(21 * 30):
        profiler.observe(10.0 * n, reported=n % 30 != 0, w=100.0 + n // 30)
    assert profiler.median_s == 10.0
    assert profiler.stale_after_s() == 25.0


# D-24 as amended on 2026-12-20 (GitHub issue #1, debug session
# burst-reports-stale-source): a re-report is a sample whose value did not change,
# grouped by the burst rule; a class restored from the store is on trial.

SOURCE = "sensor.grid_power"
# Changes 5 to 300 s apart: quiet periods on both sides of every timeout.
QUIET_GAPS_S = (5.0, 40.0, 120.0, 300.0, 15.0, 200.0, 60.0, 280.0, 95.0, 150.0)
STORED = (10.0, 11.0, "re_reporting")


class _Wired:
    """A profiler and an aligner over one shared detector, fed as the hub feeds them.

    The hub's 10 s tick runs between the writes. An unchanged value is a re-report,
    as in Home Assistant.
    """

    def __init__(self, stored: tuple[float, float, str] | None = None) -> None:
        self.detector = ReReportDetector()
        self.profiler = IntervalProfiler(self.detector)
        if stored is not None:
            self.profiler.restore(*stored)
        self.aligner = SettleAligner(
            {SOURCE: Role.GRID},
            detectors={SOURCE: self.detector},
            stale_after=lambda _eid: self.profiler.stale_after_s(),
        )
        self.next_tick: float | None = None
        self.stale_ticks: list[float] = []
        self.modes: set[Mode] = set()
        self.first_re_reporting_ts: float | None = None

    def tick_until(self, ts: float) -> None:
        """Run every 10 s tick before ts and note the ticks with the source stale."""
        if self.next_tick is None:
            self.next_tick = 10.0 * (ts // 10.0 + 1)
        while self.next_tick < ts:
            self.aligner.on_tick(self.next_tick)
            if SOURCE in self.aligner.status(self.next_tick).stale_sources:
                self.stale_ticks.append(self.next_tick)
            self.next_tick += 10.0

    def write(self, ts: float, w: float | None) -> bool:
        """One write; returns True when the aligner publishes at once."""
        self.tick_until(ts)
        reported = self.profiler.prev_ts is not None and w == self.profiler.prev_w
        self.profiler.observe(ts, reported=reported, w=w)
        published = self.aligner.on_sample(SOURCE, w, ts, reported=reported)
        self.modes.add(self.profiler.mode)
        if self.profiler.mode == Mode.RE_REPORTING and self.first_re_reporting_ts is None:
            self.first_re_reporting_ts = ts
        return published

    def poll(self, ts: float, w: float | None, writes: int = 1) -> float:
        """One poll that writes w `writes` times, 2 to 10 ms apart; returns the last time."""
        offsets = list(accumulate(BURST_GAPS_S[: writes - 1], initial=0.0))
        for offset in offsets:
            self.write(ts + offset, w)
        return ts + offsets[-1]


@pytest.mark.parametrize("writes", [1, 2, 3, 4, 20])
def test_quiet_source_writing_several_times_per_change_stays_on_change(
    writes: int,
) -> None:
    """A source that writes only when its value changes is held, however often it writes."""
    src = _Wired()
    t = 1000.0
    for n in range(60):
        src.poll(t, 100.0 + n, writes)
        t += QUIET_GAPS_S[n % len(QUIET_GAPS_S)]
    src.tick_until(t + 600.0)

    assert len(src.stale_ticks) == 0, f"stale on {len(src.stale_ticks)} ticks"
    assert src.modes == {Mode.ON_CHANGE}
    assert src.profiler.stale_after_s() == STALE_AFTER_S


@pytest.mark.parametrize(
    ("interval_s", "unchanged", "polls", "flip_poll"),
    [
        pytest.param(10.0, {2, 5, 7}, 20, 7, id="10s"),
        pytest.param(30.0, {1, 15, 25, 30}, 40, 30, id="30s-window-600s"),
        pytest.param(10.0, set(range(1, 40)), 40, 3, id="10s-constant"),
        pytest.param(1.0, {3, 8, 13}, 30, 13, id="1s"),
    ],
)
def test_polled_source_with_one_write_per_poll_is_classed_as_before(
    interval_s: float, unchanged: set[int], polls: int, flip_poll: int
) -> None:
    """The third unchanged poll within 600 s sets the class, at the same write as before."""
    src = _Wired()
    w = 100.0
    for n in range(polls):
        if n not in unchanged:
            w += 1.0
        src.poll(1000.0 + interval_s * n, w)
    assert src.first_re_reporting_ts == 1000.0 + interval_s * flip_poll


def test_re_reports_inside_one_poll_are_one_unchanged_sample() -> None:
    """A change written four times is no re-report; three unchanged polls are."""
    profiler = IntervalProfiler()
    profiler.observe(0.0, reported=False, w=100.0)
    for i in range(1, 4):
        profiler.observe(0.005 * i, reported=True, w=100.0)
    assert profiler.mode == Mode.ON_CHANGE
    for poll in (10.0, 20.0):
        for i in range(3):
            profiler.observe(poll + 0.005 * i, reported=True, w=100.0)
    assert profiler.mode == Mode.ON_CHANGE
    profiler.observe(30.0, reported=True, w=100.0)
    assert profiler.mode == Mode.RE_REPORTING


def test_a_value_change_later_in_a_poll_cancels_its_unchanged_count() -> None:
    """The old value again, then the new one 5 ms later: the poll changed the value."""
    profiler = IntervalProfiler()
    w = 100.0
    profiler.observe(0.0, reported=False, w=w)
    for poll in range(1, 6):
        profiler.observe(10.0 * poll, reported=True, w=w)
        w += 1.0
        profiler.observe(10.0 * poll + 0.005, reported=False, w=w)
    assert profiler.mode == Mode.ON_CHANGE


def test_a_burst_of_unavailable_writes_is_one_sample() -> None:
    """A quiet source that goes unavailable with 20 writes and comes back stays held."""
    src = _Wired()
    t = 1000.0
    for n in range(6):
        src.poll(t, 100.0 + n, 3)
        t += 120.0
        if n == 2:
            src.poll(t, None, 20)
            t += 120.0
    assert src.modes == {Mode.ON_CHANGE}
    assert src.stale_ticks == []


def test_repeats_that_change_only_an_attribute_never_count() -> None:
    """An attribute-only change arrives as state_changed with the same watts."""
    profiler = IntervalProfiler()
    for poll in range(10):
        for i in range(3):
            profiler.observe(10.0 * poll + 0.005 * i, reported=False, w=100.0)
    assert profiler.mode == Mode.ON_CHANGE


def test_a_stored_class_is_confirmed_by_three_unchanged_samples() -> None:
    """Three unchanged polls confirm a stored class: a later stall is noticed every time."""
    src = _Wired(stored=STORED)
    t = 1000.0
    for w in (100.0, 101.0, 101.0, 102.0, 102.0, 102.0):
        last = src.poll(t, w, 20)
        t += 10.0
    for stall in range(2):
        stale_before = len(src.stale_ticks)
        src.tick_until(last + 60.0)
        assert len(src.stale_ticks) > stale_before, f"stall {stall} was not noticed"
        last = src.poll(last + 60.0, 200.0 + stall, 20)
        assert src.profiler.mode == Mode.RE_REPORTING


@pytest.mark.parametrize(
    ("ending", "cleared"),
    [("new value", True), ("same value", False), ("unavailable", False)],
)
def test_a_stored_class_is_cleared_by_a_silence_that_ends_in_a_new_value(
    ending: str, cleared: bool
) -> None:
    """The issue's source with a class 0.8.0 stored: noticed at its first stall only.

    It writes 20 times per 10 s poll and changes at every poll. Its first stall is
    still noticed; it comes back with a new value, so the class is cleared and its
    last value is held in the next stall (0.8.1 release note).
    """
    src = _Wired(stored=STORED)
    t = 1000.0
    for n in range(10):
        last = src.poll(t, 100.0 + n, 20)
        t += 10.0
    src.tick_until(last + 60.0)
    first_stall = len(src.stale_ticks)
    assert first_stall > 0, "the first stall must be noticed while the class is on trial"

    w = {"new value": 200.0, "same value": 109.0, "unavailable": None}[ending]
    last = src.poll(last + 60.0, w, 20)
    assert (src.profiler.mode == Mode.ON_CHANGE) is cleared

    last = src.poll(last + 10.0, 201.0, 20)
    src.tick_until(last + 300.0)
    second_stall = len(src.stale_ticks) - first_stall
    assert (second_stall == 0) is cleared


@pytest.mark.parametrize(
    ("silence_s", "cleared"), [(24.5, False), (25.0, False), (25.5, True)]
)
def test_only_a_silence_longer_than_the_timeout_clears_a_stored_class(
    silence_s: float, cleared: bool
) -> None:
    """The timeout of the stored class is 2.5 x 10 s; the aligner times out after it too."""
    src = _Wired(stored=STORED)
    for n in range(5):
        src.poll(1000.0 + 10.0 * n, 100.0 + n)
    src.poll(1040.0 + silence_s, 200.0)
    assert (src.profiler.mode == Mode.ON_CHANGE) is cleared


@pytest.mark.parametrize("writes", [1, 3])
@pytest.mark.parametrize("stop_after", [1, 2, 4, 9, 30])
def test_a_correctly_classed_source_keeps_its_failure_detection(
    stop_after: int, writes: int
) -> None:
    """A 10 s source whose value repeats at every 4th poll, with a stored class.

    Wherever it stops, on trial or confirmed, it is noticed within its 25 s timeout.
    """
    src = _Wired(stored=STORED)
    w = 100.0
    for n in range(stop_after):
        if n % 4 != 3:
            w += 1.0
        last = src.poll(1000.0 + 10.0 * n, w, writes)
    src.tick_until(last + 40.0)
    assert src.modes == {Mode.RE_REPORTING}
    assert src.stale_ticks, "the stopped source was not noticed"
    assert src.stale_ticks[0] <= last + 25.0 + 10.0


@pytest.mark.parametrize("stored", [None, STORED], ids=["fresh", "stored"])
@pytest.mark.parametrize("writes", [1, 3, 20])
def test_unavailable_is_noticed_at_once_in_either_class(
    stored: tuple[float, float, str] | None, writes: int
) -> None:
    """A write of unavailable publishes at once and blocks gross power (P1 D-06)."""
    src = _Wired(stored=stored)
    t = 1000.0
    for n in range(10):
        src.poll(t, 100.0 + n, writes)
        t += QUIET_GAPS_S[n]
    assert src.write(t, None) is True
    assert src.aligner.status(t).blocking == (SOURCE,)


# D-15 as amended on 2026-12-21 (GitHub issue #1 follow-up, debug session
# interval-stale-reporting-srcs): a re-reporting source times out after
# max(2.5 x median, 1.5 x p90), so a source written in several clusters per poll is
# not timed out between its polls. Regular meters keep 2.5 x median.

# Write clusters of the battery on GitHub issue #1, seconds after its 10 s poll, as
# (first write, last write, writes); the four polls quoted there.
ISSUE_POLLS = (
    # poll A
    ((0.00, 0.00, 1), (8.95, 9.41, 125)),
    # poll B
    ((0.00, 0.00, 1), (3.46, 3.46, 1), (4.00, 4.05, 15), (8.09, 8.59, 2), (9.09, 9.27, 55)),
    # poll C
    ((0.01, 0.01, 1), (3.66, 4.15, 43), (7.42, 7.42, 1)),
    # poll D
    ((0.00, 0.00, 1), (2.35, 2.62, 86), (6.94, 6.94, 1), (9.19, 9.40, 62), (10.00, 10.00, 1)),
)
# In the reporter's log two in three polls are written like the first one: a quarter
# of the gaps between samples are 8 to 10 s long and their p90 is 9.1 s.
ISSUE_POLL_ORDER = (0, 1, 0, 0, 2, 0, 0, 3, 0)
ISSUE_PERIOD_S = 10.02


def _issue_poll_writes(t0: float, poll: int) -> list[float]:
    """The write times of one poll of the issue's battery, from t0 on."""
    shape = ISSUE_POLLS[ISSUE_POLL_ORDER[poll % len(ISSUE_POLL_ORDER)]]
    times: list[float] = []
    for first, last, writes in shape:
        step = (last - first) / (writes - 1) if writes > 1 else 0.0
        times.extend(t0 + first + step * i for i in range(writes))
    return times


@pytest.mark.parametrize("polls", [89, 272])
def test_a_source_written_in_clusters_is_not_timed_out_between_its_polls(
    polls: int,
) -> None:
    """The battery of GitHub issue #1: 1 to 6 write clusters per 10 s poll, at 0 W.

    0.8.1 measured a 2 to 3 s median and timed it out after 6 s, inside its own poll.
    When it stops writing it is still noticed within 1.5 x p90 and one tick.
    """
    src = _Wired()
    last = 0.0
    for poll in range(polls):
        for ts in _issue_poll_writes(1000.0 + ISSUE_PERIOD_S * poll, poll):
            src.write(ts, 0.0)
            last = ts
    assert src.profiler.mode == Mode.RE_REPORTING
    assert src.stale_ticks == [], f"stale on {len(src.stale_ticks)} ticks while writing"
    p90_s = src.profiler.p90_s
    assert p90_s is not None
    assert src.profiler.stale_after_s() == pytest.approx(1.5 * p90_s)
    assert src.profiler.stale_after_s() > ISSUE_PERIOD_S

    src.tick_until(last + 60.0)
    assert src.stale_ticks, "the stopped source was not noticed"
    assert src.stale_ticks[0] <= last + 1.5 * p90_s + 10.0


@pytest.mark.parametrize("interval_s", [1.0, 2.0, 10.0, 30.0])
def test_regular_meters_keep_two_and_a_half_medians(interval_s: float) -> None:
    """A re-reporting meter with up to 10 % jitter: its p90 never sets the timeout."""
    profiler = IntervalProfiler()
    jitter = [0.0, 0.1, -0.1, 0.05, -0.05]
    for i in range(121):
        profiler.observe(
            interval_s * (i + jitter[i % 5]), reported=i > 0, w=100.0
        )
    assert profiler.mode == Mode.RE_REPORTING
    assert profiler.median_s is not None
    assert profiler.stale_after_s() == STALE_FACTOR * profiler.median_s


@pytest.mark.parametrize("restored", [False, True], ids=["live", "restored"])
@pytest.mark.parametrize(("p90_s", "timeout_s"), [(16.0, 25.0), (17.0, 25.5)])
def test_the_p90_sets_the_timeout_once_it_exceeds_the_median_timeout(
    p90_s: float, timeout_s: float, restored: bool
) -> None:
    """Median 10 s: 1.5 x p90 is the timeout once it is above 2.5 x 10 s."""
    profiler = IntervalProfiler()
    if restored:
        profiler.restore(10.0, p90_s, "re_reporting")
    else:
        t = 0.0
        profiler.observe(t, reported=False, w=100.0)
        for delta in [10.0] * 16 + [p90_s] * 4:
            t += delta
            profiler.observe(t, reported=True, w=100.0)
        assert profiler.mode == Mode.RE_REPORTING
    assert profiler.median_s == 10.0
    assert profiler.p90_s == p90_s
    assert profiler.stale_after_s() == pytest.approx(timeout_s)


def test_a_source_that_re_reports_every_minute_between_ramps_keeps_its_timeout() -> None:
    """Changes 1 s apart while a load ramps, else the same value again every 60 s.

    0.8.1 measured the 1 s ramps and timed the source out 2.5 s after each write.
    """
    src = _Wired()
    t = 1000.0
    w = 100.0
    for _ in range(12):
        for _ in range(8):
            w += 5.0
            src.write(t, w)
            t += 1.0
        t += 59.0
        for _ in range(3):
            src.write(t, w)
            t += 60.0
    last = t - 60.0
    assert src.profiler.mode == Mode.RE_REPORTING
    assert src.stale_ticks == [], f"stale on {len(src.stale_ticks)} ticks while writing"
    assert src.profiler.stale_after_s() >= 60.0

    src.tick_until(last + 200.0)
    assert src.stale_ticks, "the stopped source was not noticed"
    assert src.stale_ticks[0] <= last + src.profiler.stale_after_s() + 10.0


# D-15 as amended on 2026-12-22 (owner, GitHub issue #5, debug session tail-gap-timeout):
# the timeout of a re-reporting source also covers 1.2 x its longest counted gap, that
# term capped at 45 s, and the settle aligner waits for a late source only up to its
# settle wait (the p90 of its gaps, else 1.5 x median).

# The Shelly Pro 3EM of GitHub issue #5: 6 s median, p90 9 s, one gap in twenty 15 to
# 17 s long (None marks it). Its value changes at every third write.
TAIL_GAPS_S = (6.0, 6.0, 6.0, 9.0, 6.0, 6.0, 6.0, 6.0, None, 6.0) + (
    6.0, 9.0, 6.0, 6.0, 6.0, 6.0, 9.0, 6.0, 6.0, 6.0
)
TAIL_LONG_S = (15.0, 16.0, 17.0)


def _tail_gap_meter(src: _Wired, cycles: int) -> float:
    """Write the issue's meter for `cycles` x 20 gaps; returns the last write time."""
    t = 1000.0
    w = 100.0
    writes = 0
    for cycle in range(cycles):
        for gap in TAIL_GAPS_S:
            if writes % 3 == 0:
                w += 1.0
            src.write(t, w)
            writes += 1
            t += TAIL_LONG_S[cycle % len(TAIL_LONG_S)] if gap is None else gap
    src.write(t, w)
    return t


def test_a_meter_with_a_regular_tail_of_long_gaps_is_not_timed_out() -> None:
    """GitHub issue #5: max(2.5 x 6 s, 1.5 x 9 s) = 15 s timed out the 15 to 17 s gaps.

    1.2 x its longest counted gap (17 s) covers them; a stop is still noticed within
    that timeout and one tick.
    """
    src = _Wired()
    last = _tail_gap_meter(src, 30)
    assert src.profiler.mode == Mode.RE_REPORTING
    assert src.profiler.median_s == 6.0
    assert src.profiler.p90_s == 9.0
    assert src.stale_ticks == [], f"stale on {len(src.stale_ticks)} ticks while writing"
    assert src.profiler.stale_after_s() == pytest.approx(1.2 * 17.0)

    src.tick_until(last + 60.0)
    assert src.stale_ticks, "the stopped source was not noticed"
    assert src.stale_ticks[0] <= last + 1.2 * 17.0 + 10.0


def test_the_longest_gap_term_is_capped_and_outlives_the_window() -> None:
    """A 200 s outage of a 10 s meter raises its timeout to the 45 s cap, not 240 s.

    The longest gap is remembered for 2000 deltas, far beyond the window of 120
    (26.2 D-07); then 2.5 x 10 s is back.
    """
    profiler = IntervalProfiler()
    t = 0.0
    profiler.observe(t, reported=False, w=100.0)
    for delta in [10.0] * 30 + [200.0]:
        t += delta
        profiler.observe(t, reported=True, w=100.0)
    assert profiler.mode == Mode.RE_REPORTING
    assert profiler.median_s == 10.0
    assert profiler.stale_after_s() == 45.0

    for _ in range(WINDOW):
        t += 10.0
        profiler.observe(t, reported=True, w=100.0)
    assert profiler.stale_after_s() == 45.0
    for _ in range(2000 - WINDOW - 1):
        t += 10.0
        profiler.observe(t, reported=True, w=100.0)
    assert profiler.stale_after_s() == 45.0
    t += 10.0
    profiler.observe(t, reported=True, w=100.0)
    assert profiler.stale_after_s() == pytest.approx(25.0)


def _ten_second_source(deltas: Sequence[float]) -> IntervalProfiler:
    """A re-reporting source that wrote with these gaps."""
    profiler = IntervalProfiler()
    t = 0.0
    profiler.observe(t, reported=False, w=100.0)
    for delta in deltas:
        t += delta
        profiler.observe(t, reported=True, w=100.0)
    assert profiler.mode == Mode.RE_REPORTING
    return profiler


@pytest.mark.parametrize(
    ("after", "timeout_s"),
    [
        pytest.param(119, 1.2 * 24.0, id="119-inside-the-window"),
        pytest.param(120, 1.2 * 24.0, id="120-past-the-window"),
        pytest.param(1999, 1.2 * 24.0, id="1999-last-remembered"),
        pytest.param(2000, 2.5 * 10.0, id="2000-forgotten"),
    ],
)
def test_one_long_gap_is_remembered_for_2000_gaps(
    after: int, timeout_s: float
) -> None:
    """A source that writes in clusters keeps its longer timeout (26.2 D-07)."""
    assert intervals.LONGEST_GAP_WINDOW == 2000
    profiler = _ten_second_source([10.0] * 30 + [24.0] + [10.0] * after)
    assert profiler.median_s == 10.0
    assert profiler.stale_after_s() == pytest.approx(timeout_s)


def test_only_the_longest_gap_is_remembered_past_the_window() -> None:
    """Median, p90, count and histogram after 130 gaps come from the last 120 only;
    the ten gaps of 30 s that left them still set the timeout (26.2 D-07)."""
    profiler = _ten_second_source([30.0] * 10 + [10.0] * 120)
    assert profiler.delta_count == WINDOW
    assert profiler.histogram() == {10: WINDOW}
    assert (profiler.median_s, profiler.p90_s) == (10.0, 10.0)
    assert profiler.stale_after_s() == pytest.approx(1.2 * 30.0)


def test_the_longest_gap_term_counts_the_gaps_since_a_restore() -> None:
    """After a restart the stored median and p90 hold until 20 deltas; the gaps counted
    so far already feed the longest-gap term (owner, 2026-12-22)."""
    profiler = IntervalProfiler()
    profiler.restore(6.0, 9.0, "re_reporting")
    assert profiler.stale_after_s() == pytest.approx(15.0)
    t = 0.0
    profiler.observe(t, reported=True, w=100.0)
    for delta in (6.0, 6.0, 17.0):
        t += delta
        profiler.observe(t, reported=True, w=100.0)
    assert profiler.mode == Mode.RE_REPORTING
    assert profiler.restored is True
    assert (profiler.median_s, profiler.p90_s) == (6.0, 9.0)
    assert profiler.stale_after_s() == pytest.approx(1.2 * 17.0)


@pytest.mark.parametrize(
    ("case", "wait_s"),
    [
        pytest.param("live", 9.0, id="live-p90"),
        pytest.param("restored", 9.0, id="restored-p90"),
        pytest.param("restored-without-p90", 9.0, id="restored-1.5-median"),
        pytest.param("unmeasured", None, id="unmeasured"),
        pytest.param("on-change", None, id="on-change"),
    ],
)
def test_the_settle_wait_is_the_p90_of_a_source_that_times_out(
    case: str, wait_s: float | None
) -> None:
    """The settle wait is the p90, else 1.5 x median; none where nothing times out."""
    if case == "live":
        src = _Wired()
        _tail_gap_meter(src, 6)
        profiler = src.profiler
    else:
        profiler = IntervalProfiler()
        if case == "restored":
            profiler.restore(6.0, 9.0, "re_reporting")
        elif case == "restored-without-p90":
            profiler.restore(6.0, None, "re_reporting")
        elif case == "on-change":
            profiler.restore(6.0, 9.0, "on_change")
        else:
            for n in range(5):
                profiler.observe(6.0 * n, reported=n > 0, w=100.0)
            assert profiler.mode == Mode.RE_REPORTING
    assert profiler.settle_wait_s() == (
        None if wait_s is None else pytest.approx(wait_s)
    )
    if wait_s is not None:
        assert profiler.settle_wait_s() < profiler.stale_after_s()


# --- DET-15: the meter's wait limit and regular gaps (26.2 D-03) -------------


@pytest.mark.parametrize(
    ("restored", "wait_s"),
    [
        pytest.param((10.0, 10.2, "on_change"), 10.7, id="on-change"),
        pytest.param((10.0, 10.2, "re_reporting"), 10.7, id="re-reporting"),
        pytest.param((10.0, None, "on_change"), 15.5, id="no-p90-1.5-median"),
        pytest.param((10.0, 120.0, "on_change"), 45.0, id="capped"),
        pytest.param(None, None, id="no-median"),
    ],
)
def test_the_meter_wait_is_the_p90_plus_half_a_second_at_most_45_s(
    restored: tuple[float, float | None, str] | None, wait_s: float | None
) -> None:
    """The limit does not depend on the class; without a median there is none."""
    profiler = IntervalProfiler()
    if restored is not None:
        profiler.restore(*restored)
    assert profiler.meter_wait_s() == (
        None if wait_s is None else pytest.approx(wait_s)
    )


def test_the_meter_wait_of_a_live_meter_uses_its_measured_p90() -> None:
    """20 gaps of 10 s: the median is published and the limit is 10.5 s."""
    profiler = IntervalProfiler()
    for n in range(MIN_DELTAS):
        profiler.observe(10.0 * n, reported=False, w=100.0 + n)
    assert profiler.meter_wait_s() is None
    profiler.observe(10.0 * MIN_DELTAS, reported=False, w=50.0)
    assert profiler.meter_wait_s() == pytest.approx(10.5)


@pytest.mark.parametrize(
    ("median_s", "p90_s", "regular"),
    [
        (10.0, 12.5, True),
        (10.0, 12.6, False),
        (10.0, None, True),
        (None, None, True),
        (None, 50.0, True),
    ],
)
def test_regular_gaps_means_a_p90_of_at_most_1_25_times_the_median(
    median_s: float | None, p90_s: float | None, regular: bool
) -> None:
    """D-03 (second amendment) and D-13 share one definition."""
    from custom_components.powerguesser.engine.intervals import regular_gaps

    assert regular_gaps(median_s, p90_s) is regular


@pytest.mark.parametrize(("p90_s", "regular"), [(12.5, True), (200.0, False)])
def test_a_profiler_is_regular_by_its_published_figures(
    p90_s: float, regular: bool
) -> None:
    profiler = IntervalProfiler()
    assert profiler.regular is True
    profiler.restore(10.0, p90_s, "re_reporting")
    assert profiler.regular is regular


@pytest.mark.parametrize(
    ("median_s", "p90_s", "live_median_s", "regular"),
    [
        (2.0, 2.9, 2.9, True),
        (2.9, 2.7, 2.0, False),
        # Less than a fifth apart: the published median decides.
        (10.0, 12.6, 10.9, False),
        # Exactly a fifth is not enough.
        (5.0, 6.3, 6.0, False),
        (2.0, 2.9, None, False),
    ],
)
def test_the_live_median_decides_beyond_a_fifth_of_the_published_one(
    median_s: float, p90_s: float, live_median_s: float | None, regular: bool
) -> None:
    """The published median can stay behind by up to PUBLISH_HYSTERESIS_S."""
    from custom_components.powerguesser.engine.intervals import regular_gaps

    assert regular_gaps(median_s, p90_s, live_median_s) is regular


@pytest.mark.parametrize(
    ("first_gaps", "then_gaps", "published_s", "regular", "interval_s"),
    [
        ([2.0] * 120, [2.9] * 120, 2.0, True, 2.0),
        ([3.0] * 120, [3.9] * 120, 3.0, True, 3.0),
        ([2.9] * 120, [2.0, 2.0, 2.0, 2.0, 2.7] * 24, 2.9, False, 1.0),
    ],
    ids=["2.0-to-2.9", "3.0-to-3.9", "2.9-to-irregular"],
)
def test_regularity_follows_a_shift_below_the_publish_hysteresis(
    first_gaps: list[float],
    then_gaps: list[float],
    published_s: float,
    regular: bool,
    interval_s: float,
) -> None:
    """Both consumers judge by the gaps of now while the published median stays."""
    profiler = IntervalProfiler()
    ts, previous_w = 1000.0, None
    for index, gap_s in enumerate([0.0, *first_gaps, *then_gaps]):
        ts += gap_s
        w = 800.0 + index // 2
        profiler.observe(ts, reported=w == previous_w, w=w)
        previous_w = w
    assert profiler.mode == Mode.RE_REPORTING
    assert profiler.median_s == pytest.approx(published_s)
    assert profiler.regular is regular

    source = profiler.snapshot("solar")
    meter = SourceProfile("grid", Mode.RE_REPORTING, 1.0, 1.0, 120, False)
    effective_s, assumed = effective_interval([meter, source], meter_ids={"grid"})
    assert effective_s == pytest.approx(interval_s)
    assert assumed is False

    from custom_components.powerguesser.engine.intervals import regular_gaps

    assert (
        regular_gaps(source.median_s, source.p90_s, source.live_median_s)
        is profiler.regular
    )


def _idle_battery_hour(seed: int, rule: str) -> tuple[int, int]:
    """(meter readings, those without a publish within 1 s) over one hour.

    Grid and solar write at every 10 s poll; two batteries repeat 0 W, after one
    poll in six cases of ten and after 2 to 20 polls otherwise (invented).
    """
    rng = random.Random(seed)
    roles = {
        "grid": Role.GRID,
        "solar": Role.SOLAR,
        "bat_a": Role.BATTERY,
        "bat_b": Role.BATTERY,
    }
    detectors = {eid: ReReportDetector() for eid in roles}
    for detector in detectors.values():
        detector.mark_re_reporting()
    profilers = {eid: IntervalProfiler(detectors[eid]) for eid in roles}
    aligner = SettleAligner(
        roles,
        detectors=detectors,
        stale_after=lambda eid: profilers[eid].stale_after_s(),
        profiled_interval=lambda eid: profilers[eid].median_s,
        settle_wait=lambda eid: profilers[eid].settle_wait_s(),
        publish_rule=rule,
        meter_wait=lambda eid: profilers[eid].meter_wait_s(),
        regular=lambda eid: profilers[eid].regular,
    )
    published: list[float] = []

    def until(t: float) -> None:
        while (deadline := aligner.release_deadline) is not None and deadline <= t:
            if aligner.on_deadline(deadline):
                published.append(deadline)

    next_poll = {eid: 0 for eid in roles}
    previous: dict[str, float] = {}
    readings: list[float] = []
    offsets = {"grid": 0.0, "solar": 0.003, "bat_a": 0.005, "bat_b": 0.007}
    for n in range(360):
        start = 1000.0 + 10.0 * n
        for eid in roles:
            if n < next_poll[eid]:
                continue
            ts = start + offsets[eid]
            w = 0.0 if eid.startswith("bat") else 500.0 + n
            reported = previous.get(eid) == w
            previous[eid] = w
            until(ts)
            profilers[eid].observe(ts, reported=reported, w=w)
            if aligner.on_sample(eid, w, ts, reported=reported):
                published.append(ts)
            if eid == "grid":
                readings.append(ts)
            gap = 1
            if eid.startswith("bat") and rng.random() >= 0.6:
                gap = rng.randint(2, 20)
            next_poll[eid] = n + gap
        until(start + 4.0)
        if aligner.on_tick(start + 4.0):
            published.append(start + 4.0)
    until(1000.0 + 10.0 * 360)
    skipped = sum(
        1 for t in readings if not any(t <= moment <= t + 1.0 for moment in published)
    )
    return len(readings), skipped


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("rule", ["q1"])
def test_two_idling_irregular_batteries_skip_no_meter_reading(
    seed: int, rule: str
) -> None:
    """D-05 additional limit (2026-12-25), with real profilers."""
    assert _idle_battery_hour(seed, rule) == (360, 0)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_todays_rule_skips_most_readings_beside_the_same_batteries(seed: int) -> None:
    readings, skipped = _idle_battery_hour(seed, "now")
    assert skipped > readings / 2


# --- DET-15: a steady effective interval (26.2 D-13) -------------------------

# The interval in use from the profiles and the one used before.
_Rule = Callable[[list[SourceProfile], int | None], tuple[float, bool]]
# The sources written at one poll, with their values.
_Writes = Callable[[int], dict[str, float]]

POLLS_24_H = 8640
SETTLED_POLL = 120  # the 20th minute of 10 s polls
_OFFSET_S = {"grid": 0.0, "solar": 0.003, "battery": 0.005, "bat_b": 0.007}


def _meter_rule(meter_ids: Collection[str]) -> _Rule:
    def rule(profiles: list[SourceProfile], in_use_s: int | None) -> tuple[float, bool]:
        return effective_interval(
            profiles, meter_ids=frozenset(meter_ids), current_s=in_use_s
        )

    return rule


def _series(writes: _Writes, times: Sequence[float], rule: _Rule) -> list[int | None]:
    """The interval in use after each poll, in whole seconds, kept as the hub keeps it."""
    profilers: dict[str, IntervalProfiler] = {}
    in_use: int | None = None
    series: list[int | None] = []
    for n, t in enumerate(times):
        for eid, w in writes(n).items():
            profiler = profilers.setdefault(eid, IntervalProfiler())
            profiler.observe(
                1000.0 + t + _OFFSET_S[eid], reported=w == profiler.prev_w, w=w
            )
        effective_s, assumed = rule(
            [p.snapshot(eid) for eid, p in profilers.items()], in_use
        )
        in_use = None if assumed else round(effective_s)
        series.append(in_use)
    return series


def _switches(series: Sequence[int | None]) -> int:
    return sum(a != b for a, b in zip(series, series[1:]))


def _ten_second_times(polls: int = POLLS_24_H) -> list[float]:
    return [10.0 * n for n in range(polls)]


def _beside_the_meter(
    seed: int, share: Callable[[int], float], others: Sequence[str] = ("battery",)
) -> _Writes:
    """A meter that changes at nearly every poll; the others hold 1 to 3 W and write
    only when the value changes, in `share` of the polls (invented)."""
    rng = random.Random(seed)
    values = {eid: 2.0 for eid in others}

    def writes(n: int) -> dict[str, float]:
        out: dict[str, float] = {}
        if rng.random() < 0.98:
            out["grid"] = 500.0 + n % 97
        for eid in others:
            if rng.random() < share(n):
                values[eid] = rng.choice(
                    [w for w in (1.0, 2.0, 3.0) if w != values[eid]]
                )
                out[eid] = values[eid]
        return out

    return writes


D13_PATTERNS: dict[str, tuple[Callable[[int], float], tuple[str, ...]]] = {
    "half-of-the-polls": (lambda n: 0.5, ("battery",)),
    # Wandering between 30 and 70 %, one swing in two hours.
    "wandering-share": (
        lambda n: 0.5 + 0.2 * math.sin(2 * math.pi * n / 720),
        ("battery",),
    ),
    "third-of-the-polls": (lambda n: 1 / 3, ("battery",)),
    "with-solar-of-the-kind": (lambda n: 0.5, ("battery", "solar")),
}


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("pattern", list(D13_PATTERNS))
def test_the_interval_stays_with_the_meter_beside_sources_written_on_change(
    pattern: str, seed: int
) -> None:
    """26.2 D-13: a meter writing every 10 s holds the interval at 10 s for a day."""
    share, others = D13_PATTERNS[pattern]
    series = _series(
        _beside_the_meter(seed, share, others),
        _ten_second_times(),
        _meter_rule({"grid"}),
    )
    assert set(series[SETTLED_POLL:]) == {10}, _switches(series[SETTLED_POLL:])


def _slow_meter_beside_an_irregular_battery(seed: int) -> _Writes:
    """A meter that changes at every 30 s poll, a battery written in half of them."""
    return _beside_the_meter(seed, lambda n: 0.5)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_30_s_meter_beside_an_irregular_battery_stays_at_30_s(seed: int) -> None:
    series = _series(
        _slow_meter_beside_an_irregular_battery(seed),
        [30.0 * n for n in range(2880)],
        _meter_rule({"grid"}),
    )
    assert set(series[40:]) == {30}, _switches(series[40:])


def test_a_lasting_change_from_30_s_to_10_s_is_followed_within_20_minutes() -> None:
    """D-13 with Phase 26 D-31: two hours at 30 s, then every source at 10 s."""

    def writes(n: int) -> dict[str, float]:
        return {eid: 500.0 + n // 2 for eid in ("grid", "solar", "battery")}

    slow_polls = 240
    times = [30.0 * n for n in range(slow_polls)]
    times += [times[-1] + 10.0 * n for n in range(1, 361)]
    series = _series(writes, times, _meter_rule({"grid"}))
    assert series[slow_polls - 1] == 30
    assert set(series[slow_polls + SETTLED_POLL :]) == {10}


def _idle_batteries_beside_regular_sources(seed: int) -> _Writes:
    """The shape of a real install (invented figures): grid and solar write at every
    10 s poll; two batteries repeat 0 W, after one poll in six cases of ten and after
    2 to 20 polls otherwise."""
    rng = random.Random(seed)
    next_poll = {"battery": 0, "bat_b": 0}

    def writes(n: int) -> dict[str, float]:
        out = {"grid": 500.0 + n // 2, "solar": 800.0 + n // 2}
        for eid, due in next_poll.items():
            if n >= due:
                out[eid] = 0.0
                next_poll[eid] = n + (1 if rng.random() < 0.6 else rng.randint(2, 20))
        return out

    return writes


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_idle_batteries_with_irregular_gaps_do_not_move_the_interval(seed: int) -> None:
    series = _series(
        _idle_batteries_beside_regular_sources(seed),
        _ten_second_times(),
        _meter_rule({"grid"}),
    )
    assert set(series[SETTLED_POLL:]) == {10}, _switches(series[SETTLED_POLL:])


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_without_a_meter_a_regular_source_keeps_the_interval(seed: int) -> None:
    """No grid or home meter among the gross sources: the regular one sets it."""
    series = _series(
        _beside_the_meter(seed, lambda n: 0.5),
        _ten_second_times(),
        _meter_rule(()),
    )
    assert set(series[SETTLED_POLL:]) == {10}, _switches(series[SETTLED_POLL:])


def _source(
    entity_id: str, mode: Mode, median_s: float, p90_s: float | None = None
) -> SourceProfile:
    return SourceProfile(
        entity_id,
        mode,
        median_s,
        median_s if p90_s is None else p90_s,
        50,
        False,
    )


@pytest.mark.parametrize(
    ("in_use_s", "median_s", "expected_s"),
    [
        (32, 33.4, 32.0),
        (32, 30.2, 32.0),
        (32, 35.3, 35.3),
        (10, 11.0, 10.0),
        (10, 11.2, 11.2),
    ],
)
def test_a_shift_of_at_most_10_percent_keeps_the_interval_in_use(
    in_use_s: int, median_s: float, expected_s: float
) -> None:
    """At least 1 s: 10 keeps 11.0; above it the new value is taken."""
    meter = _source("grid", RR, median_s)
    assert effective_interval([meter], meter_ids={"grid"}, current_s=in_use_s) == (
        expected_s,
        False,
    )


def test_from_assumed_the_measured_value_is_always_taken() -> None:
    """Nothing measured is (30.0, True) whatever was in use; the hub has no value
    in use while assumed, so the first measured one is taken."""
    unmeasured = SourceProfile("grid", OC, None, None, 5, False)
    assert effective_interval([unmeasured], current_s=10) == (30.0, True)
    assert effective_interval([_source("grid", OC, 31.0)], current_s=None) == (
        31.0,
        False,
    )


@pytest.mark.parametrize(
    ("in_use_s", "expected_s"), [(None, 30.0), (31, 31.0), (10, 30.0)]
)
def test_irregular_sources_without_a_meter_give_the_largest_counting_median(
    in_use_s: int | None, expected_s: float
) -> None:
    """Every source irregular and no meter: rule 1 alone, the band still holds."""
    profiles = [
        _source("battery", OC, 20.0, 60.0),
        _source("solar", OC, 30.0, 90.0),
    ]
    assert effective_interval(profiles, current_s=in_use_s) == (expected_s, False)


@pytest.mark.parametrize(
    ("in_use_s", "expected_s"), [(None, 60.0), (57, 57.0), (50, 60.0)]
)
def test_the_band_holds_for_the_largest_median_of_all(
    in_use_s: int | None, expected_s: float
) -> None:
    """Nothing counts: two on-change sources slower than 45 s."""
    profiles = [_source("battery", OC, 50.0), _source("solar", OC, 60.0)]
    assert effective_interval(profiles, current_s=in_use_s) == (expected_s, False)


@pytest.mark.parametrize(("in_use_s", "expected_s"), [(None, 20.0), (21, 21.0)])
def test_the_band_holds_when_the_only_counting_source_is_irregular(
    in_use_s: int | None, expected_s: float
) -> None:
    profiles = [_source("battery", RR, 20.0, 30.0)]
    assert effective_interval(profiles, current_s=in_use_s) == (expected_s, False)


def test_the_meter_counts_with_irregular_gaps_except_when_slow_on_change() -> None:
    """D-13: an irregular meter sets the interval, an irregular other source does not;
    a meter written only on change above 45 s does not while another source counts."""
    meter = _source("grid", OC, 20.0, 50.0)
    other = _source("solar", RR, 10.0, 10.5)
    assert effective_interval([meter, other], meter_ids={"grid"}) == (20.0, False)
    assert effective_interval([meter, other]) == (10.0, False)
    slow = _source("grid", OC, 60.0, 62.0)
    assert effective_interval([slow, other], meter_ids={"grid"}) == (10.0, False)


@pytest.mark.parametrize("in_use_s", [None, 15])
def test_the_shape_of_a_real_install_gives_10_s(in_use_s: int | None) -> None:
    """D-15: invented figures near the reporter's; the battery set 10.7 s there."""
    profiles = [
        _source("grid", RR, 10.0, 10.6),
        _source("solar", RR, 10.0, 10.5),
        _source("bat_a", RR, 10.7, 50.0),
        _source("bat_b", RR, 10.1, 200.0),
    ]
    assert effective_interval(
        profiles, meter_ids={"grid"}, current_s=in_use_s
    ) == (10.0, False)


@pytest.mark.parametrize(("median_s", "expected_s"), [(33.3, 32), (35.3, 35)])
def test_ten_restarts_keep_the_interval_in_use(
    median_s: float, expected_s: int
) -> None:
    """Each restart reads the stored whole seconds and computes the same value again."""
    stored = 32
    for _ in range(10):
        effective_s, _assumed = effective_interval(
            [_source("grid", RR, median_s)], meter_ids={"grid"}, current_s=stored
        )
        stored = round(effective_s)
        assert stored == expected_s


@pytest.mark.parametrize(
    ("meter_ids", "profiles", "kept"),
    [
        pytest.param(
            {"grid"},
            [_source("battery", RR, 10.7, 50.0)],
            False,
            id="meter-not-among-profiles",
        ),
        pytest.param(
            {"grid"},
            [SourceProfile("grid", OC, None, None, 5, False)],
            False,
            id="meter-unmeasured",
        ),
        pytest.param(
            {"grid", "export"},
            [_source("grid", RR, 10.0), SourceProfile("export", OC, None, None, 0, False)],
            True,
            id="one-of-two-measured",
        ),
        pytest.param(
            {"grid"}, [_source("grid", OC, 60.0)], True, id="measured-but-slow"
        ),
        pytest.param(set(), [_source("battery", RR, 10.7)], True, id="no-meter-named"),
    ],
)
def test_the_interval_is_kept_only_once_a_named_meter_is_measured(
    meter_ids: set[str], profiles: list[SourceProfile], kept: bool
) -> None:
    """26.2 D-13: a value another source set while no meter was measured is not kept."""
    assert intervals.meter_measured(profiles, meter_ids=meter_ids) is kept

