"""BufferWriter adapter managing in-memory batches and executor flushes."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
import asyncio
import logging
import sqlite3
from typing import Any

from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import FLUSH_INTERVAL, RETENTION_FIRST_RUN_S, RETENTION_INTERVAL
from .engine.buffer import RETENTION_DAYS, BufferDB
from .engine.settle import STALE_AFTER_S

_LOGGER = logging.getLogger(__name__)

MAX_PENDING_ROWS = 20_000


@dataclass(slots=True)
class ChannelState:
    """Tracking state for a single buffered channel."""

    last_ts_ms: int | None = None
    last_null: bool = False
    stale_marked: bool = False
    # The last recorded value in W, before rounding; None after a NULL row.
    last_w: float | None = None


class BufferWriter:
    """Manages in-memory sample batching and periodic SQLite executor flushes."""

    def __init__(self, hass: HomeAssistant, db: BufferDB) -> None:
        """Initialize the buffer writer."""
        self.hass = hass
        self.db = db
        self._pending: list[tuple[int, int, int | None]] = []
        self._channel_states: dict[int, ChannelState] = {}
        self._active_channels: set[int] | None = None
        self._lock = asyncio.Lock()
        self._unsub_flush: Callable[[], None] | None = None
        self._unsub_stop: Callable[[], None] | None = None
        self._unsub_retention_first: Callable[[], None] | None = None
        self._unsub_retention: Callable[[], None] | None = None
        self._flush_failing: bool = False
        self._closed: bool = False

        self.stale_after_ms: Callable[[int], int] = lambda _ch: round(STALE_AFTER_S * 1000)
        self.re_reporting: Callable[[int], bool] = lambda _ch: False
        # Gross channels whose interval is not measured yet (no published median):
        # the settle aligner holds them like on-change sources instead of timing
        # them out (P2 D-15 as amended by F1 on 2026-12-21), so mark_stale skips
        # them too and a replay of the buffer sees the same held value.
        self.unmeasured_gross: Callable[[int], bool] = lambda _ch: False
        # Metered plug channels: held with no age limit (P1 D-07), never stale-marked
        self.held_channels: frozenset[int] = frozenset()
        # Solar channels: an overflow writes no NULL gap marker on them (window.py
        # leaves solar out of its gap scan); their kept row is written like any
        # other channel's. A channel id keeps its role for good (channels rows are
        # never deleted), so this set only grows — a solar channel that left the
        # Energy preferences still writes no marker.
        self.gap_exempt_channels: frozenset[int] = frozenset()
        # Channel id -> band in W, for the channels of a role in settle.HELD_BAND_W
        # (solar 0.5 W, battery 5 W): one silent within its band gets no stale
        # marker, because the settle aligner holds it at that value instead of
        # timing it out (P1 D-20 as amended on 2026-12-21 and, F2, 2026-12-22;
        # 26.2 D-08, D-12).
        self.held_band_w: Mapping[int, float] = {}
        # Overflow loss records, in memory only, outside ``_pending``: channel id ->
        # (oldest dropped timestamp, newest dropped row). At most two rows per
        # channel (one for solar). A NULL marker at the oldest dropped timestamp is
        # what makes a capture window across the loss refused; the newest dropped
        # row ends the gap there instead of at the channel's next live row.
        self._lost: dict[int, tuple[int, tuple[int, int, int | None]]] = {}

    def _loss_rows(self) -> list[tuple[int, int, int | None]]:
        """The loss rows to write before the pending rows: per channel, the NULL
        marker (unless the channel is gap-exempt) then the newest dropped row.

        Ascending channel id; the store does not depend on the order (distinct
        keys, one transaction), only on these rows coming before the pending rows.
        A channel that dropped a single timestamp has one row and no marker: it
        lost no sample, so no two loss rows share a store key ``(ts, ch)``.
        """
        rows: list[tuple[int, int, int | None]] = []
        for ch in sorted(self._lost):
            oldest_ts, newest_row = self._lost[ch]
            if ch not in self.gap_exempt_channels and oldest_ts < newest_row[0]:
                rows.append((oldest_ts, ch, None))
            rows.append(newest_row)
        return rows

    def _note_loss(self, dropped: Sequence[tuple[int, int, int | None]]) -> None:
        """Record the dropped rows of one overflow, channel by channel.

        A first row of a channel sets both the oldest timestamp and the newest
        row; a later one lowers the oldest timestamp if it is older and replaces
        the newest row when its timestamp is equal or higher, so a second overflow
        of a streak keeps the start and moves the newest row. ``_channel_states``
        is never touched: the latest-sample state stays the newest real row.
        """
        for ts, ch, w in dropped:
            prev = self._lost.get(ch)
            if prev is None:
                self._lost[ch] = (ts, (ts, ch, w))
                continue
            oldest_ts, newest_row = prev
            if ts < oldest_ts:
                oldest_ts = ts
            if ts >= newest_row[0]:
                newest_row = (ts, ch, w)
            self._lost[ch] = (oldest_ts, newest_row)


    @callback
    def set_active(self, channel_ids: Sequence[int] | set[int], now_ms: int) -> set[int]:
        """Update active channel set, writing activation and removal NULL markers."""
        new_set = set(channel_ids)
        prev_set = self._active_channels if self._active_channels is not None else set()
        newly_active = new_set - prev_set
        removed = prev_set - new_set

        for ch in sorted(newly_active):
            self.mark_gap(ch, now_ms)
        for ch in sorted(removed):
            self.mark_gap(ch, now_ms)

        self._active_channels = new_set
        return newly_active

    @callback
    def record(self, ch: int, w: float | None, ts_s: float) -> None:
        """Record a power sample in memory for later batch flushing."""
        # The hub clears its trackers at the start of async_rebuild, before set_active,
        # so only an already-scheduled callback can race the removal marker and dropping
        # it keeps that marker the channel's last row (D-03).
        if self._active_channels is not None and ch not in self._active_channels:
            return

        ts_ms = round(ts_s * 1000)
        w_val = None if w is None else round(w)
        self._pending.append((ts_ms, ch, w_val))
        state = self._channel_states.setdefault(ch, ChannelState())
        state.last_ts_ms = ts_ms
        state.last_null = (w_val is None)
        state.stale_marked = False
        state.last_w = w

    @callback
    def mark_gap(self, ch: int, ts_ms: int) -> None:
        """Record a gap (NULL sample) at a specific timestamp in milliseconds."""
        self._pending.append((ts_ms, ch, None))
        state = self._channel_states.setdefault(ch, ChannelState())
        state.last_ts_ms = ts_ms
        state.last_null = True
        state.last_w = None

    @callback
    def mark_stale(self, now_ms: int) -> None:
        """Record a NULL stale marker for any silent re-reporting non-metered channel.

        A channel whose last recorded value is within its band (held_band_w: solar
        0.5 W, battery 5 W) is skipped: the settle aligner holds it like an
        on-change source instead of timing it out (P1 D-20 as amended on 2026-12-21
        and, F2, on 2026-12-22; 26.2 D-12), and a replay of the buffer must see the
        same held value, not a gap (26.2 D-08). A gross channel
        whose interval is not measured yet is skipped for the same reason (P2 D-15 as
        amended by F1 on 2026-12-21).
        """
        if self._active_channels is None:
            return
        for ch in sorted(self._active_channels):
            if ch in self.held_channels or not self.re_reporting(ch):
                continue
            if self.unmeasured_gross(ch):
                continue
            state = self._channel_states.get(ch)
            if state is None or state.last_ts_ms is None or state.last_null or state.stale_marked:
                continue
            band = self.held_band_w.get(ch)
            if (
                band is not None
                and state.last_w is not None
                and abs(state.last_w) <= band
            ):
                continue
            threshold = self.stale_after_ms(ch)
            if now_ms - state.last_ts_ms > threshold:
                marker_ts = state.last_ts_ms + threshold
                self._pending.append((marker_ts, ch, None))
                state.last_ts_ms = marker_ts
                state.last_null = True
                state.stale_marked = True
                state.last_w = None

    async def async_start(self) -> None:
        """Start periodic flush timer, retention timers, and stop listener."""
        self._unsub_flush = async_track_time_interval(
            self.hass,
            self._async_on_flush_timer,
            FLUSH_INTERVAL,
            name="powerguesser buffer flush",
        )
        self._unsub_retention_first = async_call_later(
            self.hass,
            RETENTION_FIRST_RUN_S,
            self._async_on_retention_timer,
        )
        self._unsub_retention = async_track_time_interval(
            self.hass,
            self._async_on_retention_timer,
            RETENTION_INTERVAL,
            name="powerguesser buffer retention",
        )
        self._unsub_stop = self.hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STOP,
            self._async_on_stop,
        )

    async def _async_on_flush_timer(self, _now: Any) -> None:
        """Handle periodic flush timer tick."""
        await self.async_flush()

    async def _async_on_retention_timer(self, _now: Any) -> None:
        """Handle periodic retention cleanup."""
        now_ms = round(dt_util.utcnow().timestamp() * 1000)
        cutoff_ms = now_ms - RETENTION_DAYS * 86_400_000
        try:
            deleted = await self.hass.async_add_executor_job(
                self.db.delete_older_than,
                cutoff_ms,
            )
            _LOGGER.debug("Deleted %d buffer rows older than %s", deleted, cutoff_ms)
        except sqlite3.Error as err:
            _LOGGER.warning("Buffer retention cleanup failed: %s", err)

    async def _async_on_stop(self, _event: Any) -> None:
        """Handle Home Assistant stop event."""
        self._unsub_stop = None
        await self.async_close()

    async def async_flush(self) -> None:
        """Flush pending buffered samples to SQLite in executor.

        The loss rows (a NULL marker per non-solar channel that lost rows plus
        each such channel's newest dropped row) go first, in the same batch as the
        pending rows. On success the loss record is cleared. The early return on an
        empty ``_pending`` never skips a record: after an overflow ``_pending``
        holds ``MAX_PENDING_ROWS`` rows, and only a successful flush, which clears
        the record, empties it.
        """
        async with self._lock:
            if not self._pending:
                return
            rows = self._pending
            self._pending = []
            try:
                await self.hass.async_add_executor_job(
                    self.db.write_batch, self._loss_rows() + rows
                )
            except sqlite3.Error as err:
                self._pending = rows + self._pending
                if not self._flush_failing:
                    self._flush_failing = True
                    _LOGGER.warning("Buffer write failed: %s", err)
                if len(self._pending) > MAX_PENDING_ROWS:
                    overflow = len(self._pending) - MAX_PENDING_ROWS
                    dropped = self._pending[:overflow]
                    del self._pending[:overflow]
                    self._note_loss(dropped)
                    _LOGGER.warning(
                        "Dropped %d oldest pending buffer rows due to overflow",
                        overflow,
                    )
                return

            self._lost.clear()
            if self._flush_failing:
                self._flush_failing = False
                _LOGGER.info("Buffer write recovered successfully")

    async def async_close(self) -> None:
        """Flush remaining samples and close database cleanly."""
        if self._closed:
            return
        self._closed = True
        if self._unsub_flush is not None:
            self._unsub_flush()
            self._unsub_flush = None
        if self._unsub_retention_first is not None:
            self._unsub_retention_first()
            self._unsub_retention_first = None
        if self._unsub_retention is not None:
            self._unsub_retention()
            self._unsub_retention = None
        if self._active_channels:
            now_ms = round(dt_util.utcnow().timestamp() * 1000)
            for ch in sorted(self._active_channels):
                self.mark_gap(ch, now_ms)
        await self.async_flush()
        await self.hass.async_add_executor_job(self.db.close_clean)
        if self._unsub_stop is not None:
            self._unsub_stop()
            self._unsub_stop = None
