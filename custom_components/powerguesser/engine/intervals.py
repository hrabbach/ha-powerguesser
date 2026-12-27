"""Sample interval profiling and resolution gating engine."""

from collections import Counter, deque
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
import math
import statistics

from .settle import (
    BURST_GAP_S,
    FALLBACK_INTERVAL_S,
    ON_CHANGE_AFTER_S,
    STALE_AFTER_S,
    ZERO_W_EPS,
    ReReportDetector,
    same_sample,
)

WINDOW = 120
# Only the longest gap is remembered this long; WINDOW still sets the median and the
# 90th percentile (26.2 D-07). 2000 gaps are about 5.5 hours at a 10 s poll and 18
# hours at 32 s.
LONGEST_GAP_WINDOW = 2000
MIN_DELTAS = 20
STALE_FACTOR = 2.5
# A source written in several clusters per poll has a median of a fraction of its
# poll; its p90 measures the longest regular gap (D-15 as amended on 2026-12-21).
P90_STALE_FACTOR = 1.5
# A meter with a regular tail of long gaps rarer than one in ten (GitHub issue #5)
# times out only after 1.2 x its longest counted gap; an outage raises that term to at
# most the cap, for as long as the gap is remembered (D-15 as amended on 2026-12-22,
# 26.2 D-07).
MAX_GAP_STALE_FACTOR = 1.2
MAX_GAP_STALE_CAP_S = 45.0
# Settle wait without a p90 (a restored profile that has none): 1.5 x median.
SETTLE_WAIT_MEDIAN_FACTOR = 1.5
# A source's gaps are irregular when their p90 is above this factor times their
# median (26.2 D-03, second amendment of 2026-12-25, and D-13): such a re-reporting
# source is not waited for, and unless it is the meter it does not set the effective
# interval.
REGULAR_P90_FACTOR = 1.25
# The published median can be up to PUBLISH_HYSTERESIS_S behind the window's. Beyond
# this share of it the window's median decides about regularity, which only happens
# below a published median of 5 s: using it for every source made the interval of
# sources at the limit switch more often in simulated days (26.2 D-19). The value
# comes from simulated patterns.
LIVE_MEDIAN_SHARE = 0.2
# The effective interval in use is kept over a new value that differs by at most this
# share of it, at least KEEP_INTERVAL_MIN_S (26.2 D-13): each change rebuilds the
# detector. Both values come from simulated patterns.
KEEP_INTERVAL_SHARE = 0.1
KEEP_INTERVAL_MIN_S = 1.0
PUBLISH_HYSTERESIS_S = 1.0
# The burst rule (BURST_GAP_S, BURST_MAX_S, same_sample) lives in settle.py, so the
# shared ReReportDetector groups writes into the same samples as this profiler.
# The detection grid is the effective interval in whole seconds and is divided by.
MIN_EFFECTIVE_S = 1.0


class Mode(StrEnum):
    """Classification mode for a power source."""

    RE_REPORTING = "re_reporting"
    ON_CHANGE = "on_change"


class MeasuredFrom(StrEnum):
    """Source of interval measurement (D-23)."""

    REPORTS = "reports"
    CHANGES = "changes"


class EventType(StrEnum):
    """Catalogued event types for NILM decomposition."""

    SHORT_EVENT = "short_event"
    STEP = "step"
    CYCLE_SHAPE = "cycle_shape"
    CONTINUOUS = "continuous"


EVENT_TYPE_MIN_S: dict[EventType, float] = {
    EventType.SHORT_EVENT: 10.0,
    EventType.STEP: 90.0,
    EventType.CYCLE_SHAPE: 180.0,
    EventType.CONTINUOUS: 0.0,
}


def regular_gaps(
    median_s: float | None,
    p90_s: float | None,
    live_median_s: float | None = None,
) -> bool:
    """False only when both are known and the p90 is above 1.25 x the median.

    ``median_s`` is the published median. A ``live_median_s`` that differs from it by
    more than LIVE_MEDIAN_SHARE of it takes its place.
    """
    if median_s is None or p90_s is None:
        return True
    if (
        live_median_s is not None
        and abs(live_median_s - median_s) > LIVE_MEDIAN_SHARE * median_s
    ):
        median_s = live_median_s
    return p90_s <= REGULAR_P90_FACTOR * median_s


@dataclass(frozen=True, slots=True)
class SourceProfile:
    """Live profile data for a single tracked power source."""

    entity_id: str
    mode: Mode
    median_s: float | None
    p90_s: float | None
    delta_count: int
    restored: bool
    # The window's median, None until MIN_DELTAS gaps are counted.
    live_median_s: float | None = None

    @property
    def measured_from(self) -> MeasuredFrom | None:
        """Indicate whether the interval was measured from reports or changes (D-23)."""
        if self.median_s is None:
            return None
        return (
            MeasuredFrom.REPORTS
            if self.mode == Mode.RE_REPORTING
            else MeasuredFrom.CHANGES
        )


@dataclass(frozen=True, slots=True)
class ProfileSource:
    """Metadata for a source tracked by the interval profiler."""

    entity_id: str
    role: str
    label: str


@dataclass(frozen=True, slots=True)
class ProfileSnapshot:
    """Coordinator snapshot combining all source profiles and effective gating."""

    sources: Mapping[str, SourceProfile]
    effective_s: float
    assumed: bool
    enabled: tuple[EventType, ...]
    disabled: Mapping[EventType, str]


class IntervalProfiler:
    """Measures native sample intervals live per source.

    A burst of writes is one sample, timed at its first write.
    """

    def __init__(self, detector: ReReportDetector | None = None) -> None:
        """Initialize profiler over a shared or private ReReportDetector."""
        self.detector: ReReportDetector = (
            detector if detector is not None else ReReportDetector()
        )
        self._deltas: deque[float] = deque(maxlen=WINDOW)
        # The same deltas, kept longer for the longest one only (26.2 D-07). Not
        # stored, so a restart empties it.
        self._longest_deltas: deque[float] = deque(maxlen=LONGEST_GAP_WINDOW)
        # p90 of the window and the longest remembered delta, recomputed when a delta
        # is counted: the timeout reads them at every write.
        self._live_p90: float | None = None
        self._max_delta: float | None = None
        self.prev_ts: float | None = None
        self.prev_w: float | None = None
        self._burst_start_ts: float = 0.0
        self._published_median: float | None = None
        # The window's own median, which the published one can stay behind.
        self._live_median: float | None = None
        self._restored_median: float | None = None
        self._restored_p90: float | None = None
        self._restored: bool = False

    @property
    def mode(self) -> Mode:
        """Current mode derived from the shared ReReportDetector (D-24)."""
        return Mode.RE_REPORTING if self.detector.re_reporting else Mode.ON_CHANGE

    @property
    def median_s(self) -> float | None:
        """Published median interval held by hysteresis."""
        return self._published_median

    @property
    def p90_s(self) -> float | None:
        """90th percentile interval once MIN_DELTAS deltas exist, or restored p90."""
        if len(self._deltas) >= MIN_DELTAS:
            return self._live_p90
        return self._restored_p90

    @property
    def delta_count(self) -> int:
        """Number of counted deltas currently in the window."""
        return len(self._deltas)

    @property
    def restored(self) -> bool:
        """True if the median comes from restore() and live deltas < MIN_DELTAS."""
        return self._restored

    @property
    def last_ts(self) -> float | None:
        """Timestamp of the most recent write, also inside a burst."""
        return self.prev_ts

    def stale_after_s(self) -> float:
        """Staleness timeout (D-15 as amended on 2026-12-22), else STALE_AFTER_S.

        A re-reporting channel with a median times out after max(2.5 x median,
        1.5 x p90, min(1.2 x longest counted gap, 45 s)): a source written in several
        clusters per poll is not timed out between its polls, a meter with a regular
        tail of long gaps is not timed out inside that tail, and a regular meter keeps 2.5 x median.
        The longest gap is the longest of the last LONGEST_GAP_WINDOW gaps, not only
        of the window; after a restore it covers the gaps counted so far.
        """
        if self.mode == Mode.RE_REPORTING and self._published_median is not None:
            timeout = STALE_FACTOR * self._published_median
            p90 = self.p90_s
            if p90 is not None:
                timeout = max(timeout, P90_STALE_FACTOR * p90)
            if self._max_delta is not None:
                timeout = max(
                    timeout,
                    min(MAX_GAP_STALE_FACTOR * self._max_delta, MAX_GAP_STALE_CAP_S),
                )
            return timeout
        return STALE_AFTER_S

    def settle_wait_s(self) -> float | None:
        """Settle wait for a late sample (D-15 as amended on 2026-12-22), or None.

        The p90 of the counted gaps (the restored p90 until 20 live deltas exist), else
        1.5 x median; None for a source that does not time out (no median, or not
        re-reporting), which keeps the on-change hold. Always below stale_after_s().
        """
        if self.mode != Mode.RE_REPORTING or self._published_median is None:
            return None
        p90 = self.p90_s
        if p90 is not None:
            return p90
        return SETTLE_WAIT_MEDIAN_FACTOR * self._published_median

    def meter_wait_s(self) -> float | None:
        """How long a source is waited for after its last write (26.2 D-03), or None.

        The meter, and an on-change solar or battery source; the aligner says who. Its
        p90 gap plus BURST_GAP_S, at most ON_CHANGE_AFTER_S; without a p90 1.5 x median
        takes its place. None without a published median. The class does not matter.
        """
        if self._published_median is None:
            return None
        p90 = self.p90_s
        if p90 is None:
            p90 = SETTLE_WAIT_MEDIAN_FACTOR * self._published_median
        return min(ON_CHANGE_AFTER_S, BURST_GAP_S + p90)

    @property
    def regular(self) -> bool:
        """True unless the median and the p90 show irregular gaps.

        The published median, or the window's where that has moved away from it
        (``regular_gaps``).
        """
        return regular_gaps(self.median_s, self.p90_s, self._live_median)

    def histogram(self) -> dict[int, int]:
        """Distribution of rounded deltas in the window."""
        counts = Counter(round(d) for d in self._deltas)
        return dict(sorted(counts.items()))

    def restore(
        self,
        median_s: float,
        p90_s: float | None,
        mode: Mode | str,
    ) -> None:
        """Seed profiler from persisted Store data across restarts.

        A median below BURST_GAP_S is dropped and only the mode is restored: no source
        can have one, but up to 0.8.0 bursts were stored that way. A restored
        re_reporting mode puts the shared detector on trial (D-24 as amended).
        """
        if not (
            isinstance(median_s, (int, float))
            and math.isfinite(median_s)
            and median_s > 0
        ):
            raise ValueError(f"Invalid restored median: {median_s}")
        if isinstance(mode, str):
            try:
                mode = Mode(mode)
            except ValueError:
                raise ValueError(f"Unknown mode: {mode}")
        if mode == Mode.RE_REPORTING:
            self.detector.mark_re_reporting(on_trial=True)
        if median_s < BURST_GAP_S:
            return
        self._restored_median = float(median_s)
        self._restored_p90 = (
            float(p90_s)
            if (p90_s is not None and math.isfinite(p90_s) and p90_s > 0)
            else None
        )
        self._restored = True
        self._published_median = self._restored_median

    def observe(self, ts_s: float, *, reported: bool, w: float | None) -> bool:
        """Observe a live write. Returns True if mode, median_s, or restored status changed.

        An unavailable write (w is None) ends a burst and never borders a counted delta.
        A write that is not newer than the last one is ignored. Every write also goes
        to the shared detector, which classes the source (D-24).
        """
        old_mode = self.mode
        old_published = self._published_median
        old_restored = self._restored

        self.detector.observe(
            ts_s, w, reported=reported, timeout_s=self.stale_after_s()
        )

        current_mode = self.mode

        if self.prev_ts is None or ts_s > self.prev_ts:
            same_burst = self.prev_ts is not None and same_sample(
                ts_s, w, self.prev_ts, self.prev_w, self._burst_start_ts
            )
            if not same_burst and self.prev_w is not None and w is not None:
                # While ON_CHANGE, skip deltas starting at 0 W (e.g. solar at night).
                # The last write of a burst decides: its value is the one held since.
                at_zero = abs(self.prev_w) <= ZERO_W_EPS
                if not (current_mode == Mode.ON_CHANGE and at_zero):
                    self._deltas.append(ts_s - self._burst_start_ts)
                    self._longest_deltas.append(ts_s - self._burst_start_ts)
                    self._max_delta = max(self._longest_deltas)
                    if len(self._deltas) >= MIN_DELTAS:
                        self._live_p90 = float(
                            statistics.quantiles(self._deltas, n=10)[8]
                        )
            if not same_burst:
                self._burst_start_ts = ts_s
            self.prev_ts = ts_s
            self.prev_w = w

        # Evaluate raw median
        if len(self._deltas) >= MIN_DELTAS:
            raw_median = float(statistics.median(self._deltas))
            self._live_median = raw_median
            if self._restored:
                # The first live raw median always replaces a restored one
                self._published_median = raw_median
                self._restored = False
                self._restored_median = None
                self._restored_p90 = None
            elif self._published_median is None:
                self._published_median = raw_median
            else:
                if abs(raw_median - self._published_median) >= PUBLISH_HYSTERESIS_S:
                    self._published_median = raw_median
        else:
            if self._restored:
                self._published_median = self._restored_median
            else:
                self._published_median = None

        new_mode = self.mode
        new_published = self._published_median
        new_restored = self._restored

        return (
            (new_mode != old_mode)
            or (new_published != old_published)
            or (new_restored != old_restored)
        )

    def snapshot(self, entity_id: str) -> SourceProfile:
        """Produce an immutable snapshot of current profiler state."""
        return SourceProfile(
            entity_id=entity_id,
            mode=self.mode,
            median_s=self.median_s,
            p90_s=self.p90_s,
            delta_count=self.delta_count,
            restored=self.restored,
            live_median_s=self._live_median,
        )


def effective_interval(
    gross_profiles: Iterable[SourceProfile],
    *,
    meter_ids: Collection[str] = frozenset(),
    current_s: float | None = None,
) -> tuple[float, bool]:
    """Effective gross sample interval (D-23, amended by 26.2 D-13), >= MIN_EFFECTIVE_S.

    1. A median counts: a re-reporting one always, an on-change median (its change
       cadence) only up to ON_CHANGE_AFTER_S, after which the settle aligner holds
       the source at its last value.
    2. A counting source that is not in ``meter_ids``, the grid or home meter, must
       also have regular gaps (``regular_gaps``). If that leaves nothing, rule 1
       alone decides; if nothing counts at all, the medians of all sources do.
    3. The largest of these is the new value. A new value that differs from
       ``current_s``, the interval in use, by at most the larger of 1 s and 10 % of it
       is ignored, whichever rule gave it.

    So the interval stays steady while the meter keeps its rhythm. Without a meter
    among the gross sources a regular source does the same; where every source is
    irregular the interval can still switch, as there is no meter whose rhythm could
    be kept.

    Returns (interval_s, assumed): (FALLBACK_INTERVAL_S, True) while nothing is
    measured.
    """
    measured = [
        (p, p.median_s) for p in gross_profiles if p.median_s is not None
    ]
    if not measured:
        return (FALLBACK_INTERVAL_S, True)
    counting = [
        (p, median_s)
        for p, median_s in measured
        if p.mode == Mode.RE_REPORTING or median_s <= ON_CHANGE_AFTER_S
    ]
    steady = [
        (p, median_s)
        for p, median_s in counting
        if p.entity_id in meter_ids
        or regular_gaps(median_s, p.p90_s, p.live_median_s)
    ]
    value = max(
        MIN_EFFECTIVE_S, *(median_s for _p, median_s in steady or counting or measured)
    )
    if current_s is not None and abs(value - current_s) <= max(
        KEEP_INTERVAL_MIN_S, KEEP_INTERVAL_SHARE * current_s
    ):
        return (float(current_s), False)
    return (value, False)


def meter_measured(
    gross_profiles: Iterable[SourceProfile], *, meter_ids: Collection[str]
) -> bool:
    """False while every meter named in ``meter_ids`` still lacks a median.

    Until then another source alone decides ``effective_interval``, so the caller
    does not keep that value as the interval in use (26.2 D-13). True without a
    named meter. A measured meter that rule 1 leaves out, written only on change
    above ON_CHANGE_AFTER_S, counts as measured.
    """
    return not meter_ids or any(
        p.entity_id in meter_ids and p.median_s is not None for p in gross_profiles
    )


def gate(
    effective_s: float, assumed: bool
) -> tuple[tuple[EventType, ...], dict[EventType, str]]:
    """Determine enabled/disabled event types based on effective sample interval (D-18, SRC-07)."""
    enabled: list[EventType] = []
    disabled: dict[EventType, str] = {}
    assumed_suffix = " (assumed)" if assumed else ""
    eff_rounded = round(effective_s)

    for event_type in EventType:
        if event_type == EventType.CONTINUOUS:
            enabled.append(event_type)
            continue
        min_s = EVENT_TYPE_MIN_S[event_type]
        if min_s >= 2 * effective_s:
            enabled.append(event_type)
        else:
            max_interval = min_s / 2
            max_int_str = f"{max_interval:g}"
            disabled[event_type] = (
                f"{event_type.value} disabled: needs ≤{max_int_str} s interval, "
                f"effective is {eff_rounded} s{assumed_suffix}"
            )

    return (tuple(enabled), disabled)
