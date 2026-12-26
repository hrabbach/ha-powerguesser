"""One residual builder for live detection, the replay mirror and learning (DET-08, D-03).

The live hub, the replay mirror (``engine/validation/livechain.py``) and the
learning path (``engine/learning/series.py``) share one rule for how plug
(metered) readings are aligned with the meter/gross reading. That is the plug
alignment (Phase 26 D-03), a named option of this builder, the argument
``rule``:

* ``"grid"`` -- today's learning read: each plug is read at the grid sample
  time (``resample_hold`` semantics, a NULL run holds the last value for
  ``METERED_HOLD_MS`` then counts as 0 W in the residual and NaN in the plug
  series). This is the default of ``build_residual`` / ``load_residual``.
* ``"emit"`` -- R1: a plug is read for each meter/gross emission. This is the
  hub's plug alignment. The batch path reads each plug as of the emit time; a
  plug row whose timestamp equals the emit time counts as already reported.
  Which value the streaming builder gives a publish depends on a second
  argument, the publish rule (``publish_rule``, ``engine/settle.py``), which
  says when a settled sample is published. Under ``"now"`` it is the latest
  value at the publish. Under ``"q1"`` it is the value as of the sample's time
  stamp, in whole milliseconds, although the publish comes later (26.2 D-16,
  decided 2026-12-25).
* ``"hold"`` -- R3: when a plug changed by more than ``HOLD_STEP_W`` since the
  last emission, the emission is held until that plug has reported again (a
  new sample) and the meter has reported again (a new sample), at most
  ``GRID_GUARD_S``; at the guard the builder emits with the values it has.
  "The meter reported" means the meter began a new poll, not a new write
  cluster (D-35 as amended by the owner, 2026-12-22): a meter's writes belong
  to one poll while they fall within one poll period of that poll's first
  write; the period is the meter's profiled interval, falling back to
  ``GRID_GUARD_S`` (10 s = one poll) when unprofiled. A write belonging to the
  emission's own poll never confirms it; the first write of the next poll, or
  the next ``on_gross_emit``, does. Plug writes still group into samples with
  the public ``same_sample`` burst rule from ``engine/settle.py``. Solar
  sources sitting at 0 W (``ZERO_W_EPS``) and sources the aligner holds as
  on-change (``AlignStatus.on_change_sources``) never keep a hold open. Once
  its timeout passes, the aligner holds a silent solar or battery source that way
  if its last value is within the band of its role, 0.5 W for solar and 5 W for a
  battery (``engine/settle.py``, ``HELD_BAND_W`` and ``_held_in_band``). The batch path
  bridges a held point with the previous finite value, never NaN (NaN ends
  edge segments and arms the gap rules).

The module is HA-free: numpy and the standard library only (``engine`` cannot
import the integration package). ``GRID_GUARD_S`` mirrors ``const.py:179`` the
way ``livechain.py`` does, and ``ZERO_W_EPS`` is imported from
``engine/settle.py``, never redefined.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
import math
from typing import Any

import numpy as np

from .model import Role
from .settle import (
    PUBLISH_RULES,
    ZERO_W_EPS,
    ReReportDetector,
    SettleAligner,
    same_sample,
)

# A missing metered value holds its last known value this long, then counts as
# 0 W in the residual and NaN in the plug series (owner pick C, amends P3 A7 /
# P2 D-03 for metered channels in the learning path).
METERED_HOLD_MS = 300_000
METERED_HOLD_S = METERED_HOLD_MS / 1000.0

# const.py:179 (the detector's guard; a whole poll on a 10 s meter, D-35).
GRID_GUARD_S = 10.0

# R3: a plug change larger than this since the last emission arms the hold.
HOLD_STEP_W = 50.0

# The rule names the builder accepts.
RULES = ("grid", "emit", "hold")

# How many changed values of a plug are kept, so that a publish can read it as of
# an older time stamp (26.2 D-16). That is about two minutes at one write a
# second, and no wait for a meter is longer than 45 s.
PLUG_MEMORY = 120


def _effective(w: float | None) -> float:
    """A plug value as it contributes to the residual (NaN counts as 0 W)."""
    if w is None or not math.isfinite(w):
        return 0.0
    return float(w)


@dataclass(frozen=True, slots=True)
class EmitSample:
    """One emitted residual sample in builder time (seconds).

    ``ts`` is the emission timestamp (the release time for a held emission);
    ``emit_ts`` is the meter emit time the emission belongs to (equal to ``ts``
    unless the emission was held); ``metered_w`` is the plug sum used.
    """

    ts: float
    metered_w: float
    emit_ts: float = 0.0

    def __post_init__(self) -> None:
        if self.emit_ts == 0.0:
            object.__setattr__(self, "emit_ts", self.ts)


@dataclass(frozen=True, slots=True)
class BatchResidual:
    """The batch (learning/grid) result of one rule over the same rows."""

    residual: np.ndarray
    plugs: dict[Any, np.ndarray]
    # Emitted samples as (ts_ms, residual_w) for "emit" and "hold"; empty for
    # "grid" (which has no separate emitted sample list).
    samples: tuple[tuple[int, float], ...] = ()


@dataclass(slots=True)
class _Plug:
    """Streaming state of one metered plug."""

    last_ts: float | None = None
    last_w: float | None = None
    last_finite_w: float | None = None
    none_run_ts: float | None = None
    sample_start_ts: float = 0.0
    sample_prev_ts: float | None = None
    sample_prev_w: float | None = None
    # Latest significant change of a sample and whether a later sample has
    # confirmed it ("the plug reported again").
    change_ts: float | None = None
    change_reported: bool = False
    change_report_ts: float | None = None
    # The last changed values, oldest first: (time in whole ms, value or None).
    kept: deque[tuple[float, float | None]] = field(
        default_factory=lambda: deque(maxlen=PLUG_MEMORY)
    )

    def kept_at(self, stamp_ms: int) -> float | None:
        """The value as of ``stamp_ms``, or the oldest one kept when all are later."""
        for at_ms, value in reversed(self.kept):
            if at_ms <= stamp_ms:
                return value
        return self.kept[0][1] if self.kept else None

    def value_at(self, ts: float, hold_s: float) -> float:
        """Value of the plug at ``ts``: NaN when missing/expired.

        A non-positive ``hold_s`` disables the metered hold: a NULL plug row
        counts as 0 W at once (the live ``emit`` rule, as ``compute_snapshot``
        did). A positive ``hold_s`` keeps the last finite value for that long
        after the first NULL row of a run (the learning ``grid`` rule, pick C).
        """
        if self.last_ts is None:
            return math.nan
        if self.last_w is not None:
            return float(self.last_w)
        if (
            hold_s > 0.0
            and self.none_run_ts is not None
            and self.last_finite_w is not None
            and ts - self.none_run_ts <= hold_s
        ):
            return float(self.last_finite_w)
        return math.nan


@dataclass(slots=True)
class _Meter:
    """Streaming state of one gross (meter) entity."""

    last_ts: float | None = None
    last_w: float | None = None
    sample_start_ts: float | None = None
    last_reported: bool = False


@dataclass(slots=True)
class _Pending:
    """An emission held under rule "hold"."""

    emit_ts: float
    deadline: float
    changed: frozenset[Any]
    on_change: frozenset[str] = field(default_factory=frozenset)


class ResidualBuilder:
    """Streaming residual builder shared by the hub, the mirror and replay.

    ``rule`` is set at construction (``"grid"``, ``"emit"`` or ``"hold"``).
    ``hold_ms`` is the metered hold (``METERED_HOLD_MS`` by default, the
    learning ``grid`` rule's pick C); ``hold_ms=0`` disables it so a NULL plug
    row counts as 0 W at once, which is the live ``emit`` rule (the hub and the
    replay mirror pass 0, restoring ``compute_snapshot`` parity).
    Plug writes go to :meth:`on_plug`; gross meter writes go to :meth:`on_meter`
    (every write, so ``same_sample`` can group them into samples); an emission
    is requested with :meth:`on_gross_emit`. For ``"hold"`` an emission may be
    held: ``on_gross_emit`` returns ``None`` and the released sample comes out
    of :meth:`poll` (or is triggered by a later :meth:`on_plug` / :meth:`on_meter`).

    ``publish_rule`` is the aligner's argument of that name. With ``"q1"`` and
    the plug alignment ``"emit"`` every plug is read as of the time stamp of the
    emission (26.2 D-16), see :meth:`values_at`.
    """

    def __init__(
        self,
        rule: str = "emit",
        *,
        step_w: float = HOLD_STEP_W,
        guard_s: float = GRID_GUARD_S,
        hold_ms: int = METERED_HOLD_MS,
        roles: Mapping[str, Role] | None = None,
        profiled_interval: Callable[[str], float | None] | None = None,
        publish_rule: str = "now",
    ) -> None:
        if rule not in RULES:
            raise ValueError(f"unknown residual rule {rule!r}")
        if publish_rule not in PUBLISH_RULES:
            raise ValueError(f"unknown publish rule {publish_rule!r}")
        self.rule = rule
        self.publish_rule = publish_rule
        # 26.2 D-16: the one condition for reading the plugs as of the time stamp.
        self._at_stamp = publish_rule == "q1" and rule == "emit"
        self.step_w = float(step_w)
        self.guard_s = float(guard_s)
        self.hold_s = float(hold_ms) / 1000.0
        self.roles: dict[str, Role] = dict(roles) if roles is not None else {}
        # The meter's profiled poll interval (seconds), the same callback the
        # aligner takes; None means unprofiled and falls back to GRID_GUARD_S.
        self.profiled_interval = profiled_interval
        self._plugs: dict[Any, _Plug] = {}
        self._meters: dict[str, _Meter] = {}
        self._last_emit_values: dict[Any, float] | None = None
        self._pending: _Pending | None = None
        self._out: deque[EmitSample] = deque()

    # -- inputs -----------------------------------------------------------

    def seed_plug(self, entity_id: Any, w: float | None) -> None:
        """Seed a plug value before any timestamped row arrives."""
        plug = self._plugs.setdefault(entity_id, _Plug())
        plug.last_ts = -1e18
        plug.last_w = None if w is None else float(w)
        plug.last_finite_w = None if w is None else float(w)
        plug.none_run_ts = -1e18 if w is None else None
        plug.sample_start_ts = -1e18
        plug.sample_prev_ts = None
        plug.sample_prev_w = None
        # The seeded value is older than any time stamp.
        plug.kept.clear()
        plug.kept.append((-math.inf, plug.last_w))

    def on_plug(self, ts: float, entity_id: Any, w: float | None) -> None:
        """Observe one plug write at time ``ts`` (seconds)."""
        stamp = float(ts)
        # A guard release at or before this write uses the state before it.
        self._guard_check(stamp)
        plug = self._plugs.setdefault(entity_id, _Plug())
        old_eff = _effective(plug.value_at(stamp, self.hold_s)) if plug.last_ts is not None else 0.0
        new_w = None if w is None else float(w)

        # Group writes into samples with the aligner's burst rule; a new sample
        # after a change is the plug reporting again.
        same = (
            plug.last_ts is not None
            and same_sample(
                stamp,
                new_w,
                plug.sample_prev_ts if plug.sample_prev_ts is not None else plug.last_ts,
                plug.sample_prev_w,
                plug.sample_start_ts,
            )
        )
        if plug.last_ts is None:
            same = False
        if not same:
            if (
                plug.change_ts is not None
                and not plug.change_reported
                and plug.last_ts is not None
            ):
                plug.change_reported = True
                plug.change_report_ts = stamp
            plug.sample_start_ts = stamp

        # None-run and last finite value for the METERED_HOLD rule.
        if new_w is None:
            if plug.last_w is not None or plug.none_run_ts is None:
                plug.none_run_ts = stamp
            plug.last_w = None
        else:
            plug.none_run_ts = None
            plug.last_finite_w = new_w
            plug.last_w = new_w

        plug.sample_prev_ts = stamp
        plug.sample_prev_w = new_w
        plug.last_ts = stamp
        # A write that repeats the value takes no place.
        if not plug.kept or plug.kept[-1][1] != new_w:
            plug.kept.append((round(stamp * 1000), new_w))

        new_eff = _effective(new_w)
        if abs(new_eff - old_eff) > self.step_w:
            plug.change_ts = stamp
            plug.change_reported = False
            plug.change_report_ts = None

        self._maybe_release(stamp)

    def on_meter(
        self, ts: float, entity_id: str, w: float | None, reported: bool = False
    ) -> None:
        """Observe one gross meter write at time ``ts`` (seconds).

        Every write is taken, unchanged re-reports included. Under the D-35
        amendment (2026-12-22) a write begins a new poll sample only when it
        falls at least one poll period after the poll's first write; the period
        is the meter's profiled interval, falling back to ``GRID_GUARD_S`` when
        unprofiled. A write inside the emission's own poll never confirms it.
        """
        stamp = float(ts)
        self._guard_check(stamp)
        eid = str(entity_id)
        meter = self._meters.setdefault(eid, _Meter())
        new_w = None if w is None else float(w)
        period = self._meter_poll_period(eid)
        is_new = (
            meter.sample_start_ts is None
            or stamp - meter.sample_start_ts >= period
        )
        if is_new:
            meter.sample_start_ts = stamp
        meter.last_ts = stamp
        meter.last_w = new_w
        meter.last_reported = bool(reported)
        self._maybe_release(stamp)

    def _meter_poll_period(self, entity_id: str) -> float:
        """The meter's poll period: its profiled interval, else GRID_GUARD_S."""
        if self.profiled_interval is not None:
            try:
                interval = self.profiled_interval(entity_id)
            except (KeyError, TypeError, ValueError):
                interval = None
            if interval is not None:
                try:
                    period = float(interval)
                except (TypeError, ValueError):
                    period = 0.0
                if math.isfinite(period) and period > 0.0:
                    return period
        return GRID_GUARD_S

    def on_gross_emit(
        self, ts: float, *, on_change: Collection[str] = ()
    ) -> EmitSample | None:
        """Request the emission for the meter sample at ``ts`` (seconds).

        Returns the emitted sample for rules ``"grid"`` and ``"emit"`` and for
        an immediate ``"hold"`` emission. Under ``"hold"`` the emission can be
        held: the method returns ``None`` and the released sample is returned
        by a later :meth:`poll`.
        """
        stamp = float(ts)
        self._guard_check(stamp)
        if self.rule in ("grid", "emit"):
            if self._at_stamp:
                # As of the time stamp; the live rule has no metered hold.
                vals = {
                    eid: _effective(value)
                    for eid, value in self.values_at(stamp).items()
                }
            else:
                vals = self._current_values(stamp)
            if self._pending is not None:
                self._pending = None
            sample = EmitSample(stamp, self._sum_values(vals), stamp)
            self._last_emit_values = vals
            return sample

        # rule == "hold"
        if self._pending is not None:
            # A new emission while one is held releases the held one first (a
            # later meter sample is a new report); the caller drains the queue.
            self._release_pending(stamp)
        vals = self._current_values(stamp)
        changed: set[Any] = set()
        if self._last_emit_values is not None:
            for eid, value in vals.items():
                previous = self._last_emit_values.get(eid, 0.0)
                if abs(value - previous) > self.step_w:
                    changed.add(eid)
            # A plug that appeared with a large value since the last emission.
            for eid, previous in self._last_emit_values.items():
                if eid not in vals and abs(previous) > self.step_w:
                    changed.add(eid)
        on_change_set = frozenset(str(e) for e in on_change)
        if not changed:
            sample = EmitSample(stamp, self._sum_values(vals), stamp)
            self._last_emit_values = vals
            return sample

        self._pending = _Pending(
            emit_ts=stamp,
            deadline=stamp + self.guard_s,
            changed=frozenset(changed),
            on_change=on_change_set,
        )
        self._maybe_release(stamp)
        if self._pending is not None:
            return None
        # Released immediately.
        return self._out.pop() if self._out else None

    def poll(self, now: float) -> list[EmitSample]:
        """Check the hold condition at ``now`` and drain released samples."""
        stamp = float(now)
        self._guard_check(stamp)
        self._maybe_release(stamp)
        out: list[EmitSample] = []
        while self._out:
            out.append(self._out.popleft())
        return out

    def drain(self) -> list[EmitSample]:
        """Drain samples already released."""
        out: list[EmitSample] = []
        while self._out:
            out.append(self._out.popleft())
        return out

    @property
    def pending(self) -> bool:
        """True while an emission is held."""
        return self._pending is not None

    @property
    def next_deadline(self) -> float | None:
        """Deadline of the held emission, or None."""
        return None if self._pending is None else self._pending.deadline

    # -- values -----------------------------------------------------------

    def values_at(self, stamp: float) -> dict[Any, float | None]:
        """Every plug's value for a publish stamped ``stamp`` (26.2 D-16).

        None stands for an unavailable or never seen plug. With the publish rule
        "q1" and the plug alignment "emit" the value is the one as of the stamp,
        compared in whole milliseconds, the unit of the buffer; of several writes
        in one millisecond the last one counts. A stamp older than everything
        kept gets the oldest kept value. In every other combination it is the
        latest value.
        """
        if not self._at_stamp:
            return {eid: plug.last_w for eid, plug in self._plugs.items()}
        stamp_ms = round(float(stamp) * 1000)
        return {eid: plug.kept_at(stamp_ms) for eid, plug in self._plugs.items()}

    def _current_values(self, ts: float) -> dict[Any, float]:
        return {
            eid: _effective(plug.value_at(ts, self.hold_s))
            for eid, plug in self._plugs.items()
        }

    def _sum_values(self, vals: Mapping[Any, float]) -> float:
        total = 0.0
        for eid in self._plugs:
            total += vals.get(eid, 0.0)
        return float(total)

    # -- hold -------------------------------------------------------------

    def _meter_reported_since(self, since: float, on_change: frozenset[str]) -> bool:
        """True when an eligible meter entity started a new sample at/after since."""
        eligible = 0
        for eid, meter in self._meters.items():
            if eid in on_change:
                continue
            role = self.roles.get(eid)
            if (
                role == Role.SOLAR
                and meter.last_w is not None
                and abs(meter.last_w) <= ZERO_W_EPS
            ):
                continue
            eligible += 1
            if meter.sample_start_ts is not None and meter.sample_start_ts >= since:
                return True
        # No eligible meter (all on-change or solar at 0 W) never keeps a hold
        # open.
        return eligible == 0

    def _release_pending(self, ts: float) -> None:
        pending = self._pending
        if pending is None:
            return
        vals = self._current_values(ts)
        self._out.append(EmitSample(ts, self._sum_values(vals), pending.emit_ts))
        self._last_emit_values = vals
        self._pending = None

    def _guard_check(self, now: float) -> None:
        pending = self._pending
        if pending is not None and now >= pending.deadline:
            self._release_pending(pending.deadline)

    def _maybe_release(self, now: float) -> None:
        pending = self._pending
        if pending is None:
            return
        latest_report: float | None = None
        for eid in pending.changed:
            plug = self._plugs.get(eid)
            if plug is None:
                continue
            if not plug.change_reported or plug.change_report_ts is None:
                return
            stamp = plug.change_report_ts
            if latest_report is None or stamp > latest_report:
                latest_report = stamp
        if latest_report is None:
            return
        if not self._meter_reported_since(latest_report, pending.on_change):
            return
        self._release_pending(now)


# -- batch (learning) path -------------------------------------------------


def _plug_lookup_ms(
    rows: Sequence[tuple[int, float | None]],
    query_ms: np.ndarray,
    hold_ms: int,
) -> np.ndarray:
    """Vectorised plug value at arbitrary query times (ms).

    Same arithmetic as ``series.resample_hold`` (zero-order hold, a NULL run
    holds the last finite value for ``hold_ms`` from the first NULL row of the
    run, NaN beyond), evaluated at ``query_ms`` with a left-inclusive ZOH
    (a row whose timestamp equals the query counts).
    """
    q = np.asarray(query_ms, dtype=np.int64)
    out = np.full(q.shape, np.nan, dtype=np.float64)
    if not rows or q.size == 0:
        return out
    row_ts = np.array([r[0] for r in rows], dtype=np.int64)
    row_w = np.array(
        [np.nan if r[1] is None else float(r[1]) for r in rows], dtype=np.float64
    )
    pos = np.arange(len(rows))
    is_null = np.isnan(row_w)

    last_value = np.where(~is_null, pos, -1)
    np.maximum.accumulate(last_value, out=last_value)
    held_w = np.where(last_value >= 0, row_w[np.maximum(last_value, 0)], np.nan)

    run_first = np.where(is_null & np.r_[True, ~is_null[:-1]], pos, -1)
    np.maximum.accumulate(run_first, out=run_first)
    run_ts = row_ts[np.maximum(run_first, 0)]

    idx = np.searchsorted(row_ts, q, side="right") - 1
    valid = idx >= 0
    j = idx[valid]
    # hold_ms <= 0 disables the metered hold: a NULL row counts as 0 W at once.
    if hold_ms > 0:
        keep = ~is_null[j] | (q[valid] - run_ts[j] <= hold_ms)
    else:
        keep = ~is_null[j]
    out[valid] = np.where(keep, held_w[j], np.nan)
    return out


def _grid_plug_array(
    rows: Sequence[tuple[int, float | None]],
    grid_ts: np.ndarray,
    hold_ms: int,
    first_ms: int | None,
    has_first: bool,
) -> np.ndarray:
    """The plug array on the grid (today's ``resample_hold`` + A7 rule)."""
    if has_first and first_ms is None:
        return np.zeros(len(grid_ts), dtype=np.float64)
    arr = _plug_lookup_ms(rows, grid_ts, hold_ms)
    if has_first and first_ms is not None:
        before = grid_ts < first_ms
        arr[before] = np.where(np.isnan(arr[before]), 0.0, arr[before])
    return arr


def _gross_for_emit_ms(
    gross: np.ndarray,
    start_ms: int,
    grid_ms: int,
    emit_ms: int,
) -> float:
    """Gross sample that belongs to an emit time (the grid point at or after it)."""
    if len(gross) == 0:
        return math.nan
    offset = emit_ms - start_ms
    if offset <= 0:
        return float(gross[0])
    index = math.ceil(offset / grid_ms)
    if index >= len(gross):
        index = len(gross) - 1
    return float(gross[index])


def _build_hold(
    gross: np.ndarray,
    plug_items: list[tuple[Any, Sequence[tuple[int, float | None]]]],
    grid_ts: np.ndarray,
    grid_ms: int,
    start_ms: int,
    *,
    hold_ms: int,
    emit_times_ms: Sequence[int] | None,
    meter_rows: Mapping[str, Sequence[tuple[int, float | None]]] | None,
    entity_roles: Mapping[str, Role] | None,
    stale_after: Callable[[str], float] | None,
    profiled_interval: Callable[[str], float | None] | None,
    detectors: Mapping[str, ReReportDetector] | None,
    on_change_sources: Collection[str],
    step_w: float,
    guard_s: float,
    tick_s: float,
) -> tuple[list[EmitSample], set[str]]:
    """Drive a streaming hold builder over the rows; returns samples and emissions."""
    roles = dict(entity_roles) if entity_roles is not None else {}
    builder = ResidualBuilder(
        "hold",
        step_w=step_w,
        guard_s=guard_s,
        hold_ms=hold_ms,
        roles=roles,
        profiled_interval=profiled_interval,
    )
    collected: list[EmitSample] = []

    # Events: (ts_ms, kind_rank, seq, payload); plug writes before meter writes
    # at equal timestamps, so a plug row with ts == emit ts counts as reported.
    items: list[tuple[int, int, int, tuple]] = []
    for p_idx, (key, rows) in enumerate(plug_items):
        for ts, w in rows:
            items.append((int(ts), 0, p_idx, ("plug", key, w)))
    aligner_enabled = meter_rows is not None and entity_roles is not None
    explicit_emit = emit_times_ms is not None or not aligner_enabled
    if meter_rows is not None:
        for m_idx, (eid, rows) in enumerate(sorted(meter_rows.items())):
            for ts, w in rows:
                items.append((int(ts), 1, m_idx, ("meter", str(eid), w)))
    if explicit_emit:
        if emit_times_ms is not None:
            emit_list = sorted({int(v) for v in emit_times_ms})
        else:
            emit_list = [int(v) for v in grid_ts.tolist()]
        for e_idx, ts in enumerate(emit_list):
            items.append((int(ts), 2, e_idx, ("emit", int(ts))))
    items.sort(key=lambda item: (item[0], item[1], item[2]))

    aligner: SettleAligner | None = None
    if aligner_enabled:
        aligner = SettleAligner(
            dict(entity_roles or {}),
            detectors=detectors,
            stale_after=stale_after,
            profiled_interval=profiled_interval,
        )
    previous: dict[str, Any] = {}
    next_tick: float | None = None
    fixed_on_change = frozenset(str(e) for e in on_change_sources)

    def on_change_now(last_tick_or_t: float) -> frozenset[str]:
        if aligner is not None:
            return frozenset(
                str(e) for e in aligner.status(last_tick_or_t).on_change_sources
            )
        return fixed_on_change

    def drain_released(now_s: float) -> None:
        collected.extend(builder.poll(now_s))

    def do_emit(emit_ts_s: float, on_change: frozenset[str]) -> None:
        sample = builder.on_gross_emit(emit_ts_s, on_change=on_change)
        if sample is not None:
            collected.append(sample)
        collected.extend(builder.poll(emit_ts_s))

    def advance_ticks(to_s: float) -> None:
        nonlocal next_tick
        if aligner is None:
            return
        if next_tick is None:
            next_tick = to_s + tick_s
            return
        while next_tick < to_s:
            released = aligner.on_tick(next_tick)
            if released and not explicit_emit:
                status = aligner.status(next_tick)
                emit_ts = status.emit_ts or next_tick
                do_emit(
                    float(emit_ts),
                    frozenset(str(e) for e in status.on_change_sources),
                )
            next_tick += tick_s

    for ts_ms, _rank, _seq, payload in items:
        t_s = ts_ms / 1000.0
        deadline = builder.next_deadline
        while deadline is not None and round(deadline * 1000) <= ts_ms:
            deadline_s = deadline
            drain_released(deadline_s)
            deadline = builder.next_deadline
        advance_ticks(t_s)
        kind = payload[0]
        if kind == "plug":
            _, key, w = payload
            builder.on_plug(t_s, key, w)
            drain_released(t_s)
        elif kind == "meter":
            _, eid, w = payload
            builder.on_meter(t_s, eid, w, reported=False)
            drain_released(t_s)
            if aligner is not None:
                reported = (
                    eid in previous and previous[eid] == (None if w is None else float(w))
                )
                previous[eid] = None if w is None else float(w)
                settled = aligner.on_sample(
                    eid, None if w is None else float(w), t_s, reported=reported
                )
                if settled and not explicit_emit:
                    status = aligner.status(t_s)
                    emit_ts = status.emit_ts or t_s
                    do_emit(
                        float(emit_ts),
                        frozenset(str(e) for e in status.on_change_sources),
                    )
        else:  # emit (explicit mode)
            _, emit_ts_ms = payload
            ts_s = emit_ts_ms / 1000.0
            do_emit(ts_s, on_change_now(ts_s))

    # Flush any held emission at its guard deadline.
    while builder.next_deadline is not None:
        drain_released(builder.next_deadline)
        if builder.next_deadline is not None:
            # Safety: a pending emission always releases at its deadline.
            builder.poll(builder.next_deadline)
    return collected, set()


def build_residual(
    gross: np.ndarray | Sequence[float],
    plugs: Mapping[Any, Sequence[tuple[int, float | None]]],
    grid_ms: int,
    rule: str = "grid",
    *,
    start_ms: int = 0,
    plug_hold_ms: int = METERED_HOLD_MS,
    plug_first_ms: Mapping[Any, int | None] | None = None,
    emit_times_ms: Sequence[int] | None = None,
    meter_rows: Mapping[str, Sequence[tuple[int, float | None]]] | None = None,
    entity_roles: Mapping[str, Role] | None = None,
    stale_after: Callable[[str], float] | None = None,
    profiled_interval: Callable[[str], float | None] | None = None,
    detectors: Mapping[str, ReReportDetector] | None = None,
    on_change_sources: Collection[str] = (),
    step_w: float = HOLD_STEP_W,
    guard_s: float = GRID_GUARD_S,
    tick_s: float = 10.0,
) -> BatchResidual:
    """Batch residual over grid samples and raw rows (learning path).

    ``gross`` is the grid gross array the caller built (its current ZOH and
    ``gross_on_read`` handling stay in ``load_residual``). ``plugs`` maps each
    plug (channel) to the rows ``read_range`` returns (ms, value|None).
    ``grid_ms`` is the grid step. ``rule`` is ``"grid"``, ``"emit"`` or
    ``"hold"``.

    * ``"grid"`` reproduces today's ``load_residual`` plug subtraction byte for
      byte (``plug_first_ms`` carries the A7 before-first-row rule).
    * ``"emit"`` reads each plug as of the emit time (``emit_times_ms`` per
      grid point, default the grid timestamps).
    * ``"hold"`` drives the streaming builder over the rows (with the
      ``SettleAligner`` when ``meter_rows`` and ``entity_roles`` are given,
      reading ``AlignStatus.on_change_sources``) and bridges held grid points
      with the previous finite residual value.
    """
    if rule not in RULES:
        raise ValueError(f"unknown residual rule {rule!r}")
    gross_arr = np.asarray(gross, dtype=np.float64)
    n = len(gross_arr)
    grid_ts = start_ms + np.arange(n, dtype=np.int64) * int(grid_ms)
    plug_items = list(plugs.items())

    plug_arrays: dict[Any, np.ndarray] = {}
    for key, rows in plug_items:
        has_first = plug_first_ms is not None and key in plug_first_ms
        first = plug_first_ms.get(key) if plug_first_ms is not None else None
        plug_arrays[key] = _grid_plug_array(
            rows, grid_ts, plug_hold_ms, first, has_first
        )

    if rule == "grid":
        residual = gross_arr.copy()
        for key, _rows in plug_items:
            arr = plug_arrays[key]
            residual = residual - np.where(np.isnan(arr), 0.0, arr)
        return BatchResidual(residual=residual, plugs=plug_arrays, samples=())

    if rule == "emit":
        if emit_times_ms is None:
            emit_ms = grid_ts
        else:
            emit_ms = np.asarray(emit_times_ms, dtype=np.int64)
            if len(emit_ms) != n:
                raise ValueError("emit_times_ms must have one entry per grid point")
        residual = gross_arr.copy()
        for key, rows in plug_items:
            vals = _plug_lookup_ms(rows, emit_ms, plug_hold_ms)
            residual = residual - np.where(np.isnan(vals), 0.0, vals)
        samples: list[tuple[int, float]] = []
        for i in range(n):
            if i == 0 or int(emit_ms[i]) != int(emit_ms[i - 1]):
                samples.append((int(emit_ms[i]), float(residual[i])))
        return BatchResidual(
            residual=residual, plugs=plug_arrays, samples=tuple(samples)
        )

    # rule == "hold"
    collected, _ = _build_hold(
        gross_arr,
        plug_items,
        grid_ts,
        int(grid_ms),
        int(start_ms),
        hold_ms=plug_hold_ms,
        emit_times_ms=emit_times_ms,
        meter_rows=meter_rows,
        entity_roles=entity_roles,
        stale_after=stale_after,
        profiled_interval=profiled_interval,
        detectors=detectors,
        on_change_sources=on_change_sources,
        step_w=step_w,
        guard_s=guard_s,
        tick_s=tick_s,
    )
    samples_hold: list[tuple[int, float]] = []
    emitted_ts: list[int] = []
    emitted_vals: list[float] = []
    for sample in sorted(collected, key=lambda s: (s.ts, s.emit_ts)):
        ts_ms = int(round(sample.ts * 1000))
        emit_ms = int(round(sample.emit_ts * 1000))
        gross_w = _gross_for_emit_ms(gross_arr, start_ms, int(grid_ms), emit_ms)
        value = (
            gross_w - sample.metered_w
            if not math.isnan(gross_w)
            else math.nan
        )
        samples_hold.append((ts_ms, float(value)))
        emitted_ts.append(ts_ms)
        emitted_vals.append(float(value))

    # Grid residual: the emitted samples ZOH onto the grid, bridged with the
    # previous finite residual value; before the first emission the grid-rule
    # residual stands (so no NaN appears anywhere the grid rule is finite).
    base_residual = gross_arr.copy()
    for key, _rows in plug_items:
        arr = plug_arrays[key]
        base_residual = base_residual - np.where(np.isnan(arr), 0.0, arr)
    residual = base_residual.copy()
    if emitted_ts and n:
        ts_arr = np.asarray(emitted_ts, dtype=np.int64)
        val_arr = np.asarray(emitted_vals, dtype=np.float64)
        order = np.argsort(ts_arr, kind="stable")
        ts_sorted = ts_arr[order]
        val_sorted = val_arr[order]
        idx = np.searchsorted(ts_sorted, grid_ts, side="right") - 1
        valid = idx >= 0
        vals = np.full(len(grid_ts), np.nan, dtype=np.float64)
        vals[valid] = val_sorted[idx[valid]]
        # Carry the previous finite emitted value across held grid points.
        finite = ~np.isnan(vals)
        if finite.any():
            pos = np.arange(len(vals))
            last_finite = np.where(finite, pos, -1)
            np.maximum.accumulate(last_finite, out=last_finite)
            carries = last_finite >= 0
            residual = np.where(carries, vals[np.maximum(last_finite, 0)], base_residual)
    return BatchResidual(
        residual=residual, plugs=plug_arrays, samples=tuple(samples_hold)
    )
