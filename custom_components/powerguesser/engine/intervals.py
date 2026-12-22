"""Sample interval profiling and resolution gating engine."""

from collections import Counter, deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
import math
import statistics

from .settle import (
    BURST_GAP_S,
    ON_CHANGE_AFTER_S,
    STALE_AFTER_S,
    ZERO_W_EPS,
    ReReportDetector,
    same_sample,
)

WINDOW = 120
MIN_DELTAS = 20
STALE_FACTOR = 2.5
# A source written in several clusters per poll has a median of a fraction of its
# poll; its p90 measures the longest regular gap (D-15 as amended on 2026-12-21).
P90_STALE_FACTOR = 1.5
# A meter with a regular tail of long gaps rarer than one in ten (GitHub issue #5)
# times out only after 1.2 x its longest counted gap; an outage in the window raises
# that term to at most the cap (D-15 as amended on 2026-12-22).
MAX_GAP_STALE_FACTOR = 1.2
MAX_GAP_STALE_CAP_S = 45.0
# Settle wait without a p90 (a restored profile that has none): 1.5 x median.
SETTLE_WAIT_MEDIAN_FACTOR = 1.5
FALLBACK_INTERVAL_S = 30.0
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


@dataclass(frozen=True, slots=True)
class SourceProfile:
    """Live profile data for a single tracked power source."""

    entity_id: str
    mode: Mode
    median_s: float | None
    p90_s: float | None
    delta_count: int
    restored: bool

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
        # p90 and longest delta of the window, recomputed when a delta is counted: the
        # timeout reads them at every write.
        self._live_p90: float | None = None
        self._max_delta: float | None = None
        self.prev_ts: float | None = None
        self.prev_w: float | None = None
        self._burst_start_ts: float = 0.0
        self._published_median: float | None = None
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
        After a restore the longest-gap term covers the gaps counted so far.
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
                    self._max_delta = max(self._deltas)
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
        )


def effective_interval(gross_profiles: Iterable[SourceProfile]) -> tuple[float, bool]:
    """Calculate effective gross sample interval (D-13, D-23), at least MIN_EFFECTIVE_S.

    The largest median that counts (D-23 as amended on 2026-12-21): a re-reporting
    median always counts, an on-change median (its change cadence) only up to
    ON_CHANGE_AFTER_S, after which the settle aligner holds the source at its last
    value. If no median counts, the largest median of all is used.

    Returns (interval_s, assumed).
    """
    medians = [(p.mode, p.median_s) for p in gross_profiles if p.median_s is not None]
    if not medians:
        return (FALLBACK_INTERVAL_S, True)
    counted = [
        median_s
        for mode, median_s in medians
        if mode == Mode.RE_REPORTING or median_s <= ON_CHANGE_AFTER_S
    ] or [median_s for _mode, median_s in medians]
    return (max(MIN_EFFECTIVE_S, *counted), False)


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
