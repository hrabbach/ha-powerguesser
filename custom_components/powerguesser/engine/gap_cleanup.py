"""One-off removal of the false gap rows written before 0.8.1 (GitHub issue #1).

Up to 0.8.0 a source written several times per poll got a median interval of a few
milliseconds. Its stale markers (live, STALE_FACTOR x the median after the last write)
and its import markers (recorder bootstrap, GAP_FACTOR x the median after the last
report) went into the buffer a few milliseconds after almost every value. 0.8.1 cannot
write a gap row that close: an interval is at least BURST_GAP_S, so a stale marker
comes at least 1.25 s and an import marker at least 1.5 s after the value.

A NULL row is a false gap row when the channel's row right before it holds a value less
than BURST_GAP_S earlier, and the row right after it holds a value no later than 0.8.1
would have marked a gap after that value: STALE_FACTOR x the channel's interval for a
live row, GAP_FACTOR x for an imported row (older than the channel's live_start_ms). The
interval is the median of the channel's last WINDOW spacings between value samples in
the buffer, grouped by the burst rule as the profiler groups writes, NULL rows ignored.
With fewer than MIN_DELTAS spacings nothing is deleted.
"""

from bisect import bisect_left, insort
from collections import deque
from collections.abc import Iterable, Mapping

from .bootstrap import GAP_FACTOR
from .intervals import MIN_DELTAS, STALE_FACTOR, WINDOW
from .settle import BURST_GAP_S, same_sample

# Buffer meta keys. The cutoff is the first open by 0.8.1: only older rows are scanned.
DONE_KEY = "false_gap_cleanup_done"
CUTOFF_KEY = "false_gap_cutoff_ms"
_NEAR_MS = round(BURST_GAP_S * 1000)


class _ChannelScan:
    """Scan state of one channel."""

    __slots__ = (
        "last_ts",
        "last_is_value",
        "value_ts",
        "value_w",
        "start_ts",
        "spacings",
        "ordered",
        "pending",
    )

    def __init__(self) -> None:
        self.last_ts = 0
        self.last_is_value = False
        self.value_ts: int | None = None
        self.value_w: int | None = None
        self.start_ts = 0
        self.spacings: deque[int] = deque()
        self.ordered: list[int] = []
        # (gap row ts, value ts before it, longest silence 0.8.1 leaves unmarked)
        self.pending: tuple[int, int, float] | None = None

    def add_spacing(self, spacing_ms: int) -> None:
        self.spacings.append(spacing_ms)
        insort(self.ordered, spacing_ms)
        if len(self.spacings) > WINDOW:
            del self.ordered[bisect_left(self.ordered, self.spacings.popleft())]

    def interval_ms(self) -> float | None:
        n = len(self.ordered)
        if n < MIN_DELTAS:
            return None
        mid = n // 2
        if n % 2:
            return float(self.ordered[mid])
        return (self.ordered[mid - 1] + self.ordered[mid]) / 2


class FalseGapScanner:
    """Finds the false gap rows in one pass over buffer rows in (ts, ch) order.

    feed() takes consecutive pieces of the rows. A gap row is decided by the channel's
    next row, which can come in a later piece; one with no row after it is kept.
    """

    def __init__(self, live_start_ms: Mapping[int, int]) -> None:
        """Initialize with the channels' live_start_ms (older rows were imported)."""
        self._live_start = dict(live_start_ms)
        self._channels: dict[int, _ChannelScan] = {}

    @property
    def channels(self) -> list[int]:
        """The channels seen so far."""
        return list(self._channels)

    def feed(
        self, rows: Iterable[tuple[int, int, int | None]]
    ) -> list[tuple[int, int]]:
        """Return (ts, ch) of the false gap rows these rows decide."""
        false_rows: list[tuple[int, int]] = []
        for ts, ch, w in rows:
            scan = self._channels.get(ch)
            if scan is None:
                scan = self._channels[ch] = _ChannelScan()
            if scan.pending is not None:
                gap_ts, value_ts, limit_ms = scan.pending
                scan.pending = None
                if w is not None and ts - value_ts <= limit_ms:
                    false_rows.append((gap_ts, ch))
            if w is None:
                if scan.last_is_value and ts - scan.last_ts < _NEAR_MS:
                    interval = scan.interval_ms()
                    if interval is not None:
                        live_start = self._live_start.get(ch)
                        imported = live_start is not None and ts < live_start
                        factor = GAP_FACTOR if imported else STALE_FACTOR
                        scan.pending = (ts, scan.last_ts, factor * interval)
                scan.last_is_value = False
            else:
                if scan.value_ts is None:
                    scan.start_ts = ts
                elif not same_sample(
                    ts / 1000,
                    w,
                    scan.value_ts / 1000,
                    scan.value_w,
                    scan.start_ts / 1000,
                ):
                    scan.add_spacing(ts - scan.start_ts)
                    scan.start_ts = ts
                scan.value_ts = ts
                scan.value_w = w
                scan.last_is_value = True
            scan.last_ts = ts
        return false_rows
