"""Settle-based temporal alignment for multi-source gross power."""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from .model import Role

STALE_AFTER_S = 90.0
ON_CHANGE_AFTER_S = 45.0
REREPORT_MIN_COUNT = 3
REREPORT_WINDOW_S = 600.0
# One poll can write an entity several times within milliseconds. Writes less than
# BURST_GAP_S apart are one sample. BURST_MAX_S ends a burst, so a source that really
# writes this fast still gets an interval.
BURST_GAP_S = 0.5
BURST_MAX_S = 2.0
# At most this far from 0 W a value is 0 W: solar at night (D-20 as amended on
# 2026-12-21) and the profiler's on-change zero-delta rule (D-23).
ZERO_W_EPS = 0.5
# Roles whose re-reporting source, silent at 0 W past its timeout, is held at 0 W
# instead of failing: solar (D-20 as amended on 2026-12-21) and battery (F2, D-20 as
# amended on 2026-12-22). The buffer writer skips their stale marker the same way.
ZERO_HELD_ROLES: frozenset[Role] = frozenset({Role.SOLAR, Role.BATTERY})


def same_sample(
    ts: float,
    w: float | None,
    prev_ts: float,
    prev_w: float | None,
    start_ts: float,
) -> bool:
    """True when a write belongs to the sample begun at start_ts (the burst rule).

    Unavailable writes (w is None) are never part of a burst of values; a burst of them
    is a sample of its own.
    """
    return (
        (w is None) == (prev_w is None)
        and ts - prev_ts < BURST_GAP_S
        and ts - start_ts < BURST_MAX_S
    )


@dataclass(slots=True)
class ReReportDetector:
    """Classifies an entity as re-reporting from its unchanged samples (D-24).

    Writes are grouped into samples by the burst rule. A sample with a state_reported
    write and no write that changed the value is unchanged; three unchanged samples
    within REREPORT_WINDOW_S set the class, which then stays. A class restored from the
    store is on trial: three unchanged samples confirm it, and a silence longer than the
    timeout that ends in a new value clears it (D-24 as amended on 2026-12-20).
    """

    re_reporting: bool = False
    on_trial: bool = False
    _reports: deque[float] = field(
        default_factory=lambda: deque(maxlen=REREPORT_MIN_COUNT),
        init=False,
        repr=False,
    )
    _last_ts: float | None = field(default=None, init=False, repr=False)
    _last_w: float | None = field(default=None, init=False, repr=False)
    _start_ts: float = field(default=0.0, init=False, repr=False)
    # The running sample: changed the value, counted as unchanged, follows a silence.
    _changed: bool = field(default=False, init=False, repr=False)
    _counted: bool = field(default=False, init=False, repr=False)
    _after_silence: bool = field(default=False, init=False, repr=False)

    def observe(
        self,
        ts: float,
        w: float | None,
        *,
        reported: bool,
        timeout_s: float = STALE_AFTER_S,
    ) -> bool:
        """Observe one write. Returns True only when the class changes.

        A write that is not newer than the last one is ignored, so the profiler and the
        aligner can both pass the same write. A state_reported write is unchanged; a
        state_changed write changes the value only if w differs. timeout_s is the
        entity's staleness timeout.
        """
        if self._last_ts is not None and ts <= self._last_ts:
            return False
        changed = not reported and (self._last_ts is None or w != self._last_w)
        if self._last_ts is None or not same_sample(
            ts, w, self._last_ts, self._last_w, self._start_ts
        ):
            self._after_silence = (
                self._last_ts is not None
                and self._last_w is not None
                and ts - self._last_ts > timeout_s
            )
            self._start_ts = ts
            self._changed = False
            self._counted = False
        self._last_ts = ts
        self._last_w = w
        if changed:
            return self._sample_changed(w)
        if reported and not self._changed and not self._counted:
            return self._count(ts)
        return False

    def observe_report(self, ts: float) -> bool:
        """Observe a state_reported write, so the value is unchanged. True on flip."""
        return self.observe(ts, self._last_w, reported=True)

    def mark_re_reporting(self, *, on_trial: bool = False) -> None:
        """Set the class without counting; on_trial for a class restored from the store.

        A class already set by counting is not put back on trial.
        """
        self.on_trial = on_trial and (self.on_trial or not self.re_reporting)
        self.re_reporting = True

    def _count(self, ts: float) -> bool:
        """Count the running sample as unchanged. True only on flip."""
        if self.re_reporting and not self.on_trial:
            return False
        self._counted = True
        self._reports.append(ts)
        if (
            len(self._reports) == REREPORT_MIN_COUNT
            and (self._reports[-1] - self._reports[0]) <= REREPORT_WINDOW_S
        ):
            flipped = not self.re_reporting
            self.re_reporting = True
            self.on_trial = False
            return flipped
        return False

    def _sample_changed(self, w: float | None) -> bool:
        """The running sample changed the value. True when a trial class is cleared."""
        self._changed = True
        if self._counted:
            self._counted = False
            self._reports.pop()
        if self.on_trial and self._after_silence and w is not None:
            self.re_reporting = False
            self.on_trial = False
            self._reports.clear()
            return True
        return False


@dataclass(slots=True)
class EntityState:
    """State tracking for a single gross channel entity."""

    value_w: float | None = None
    last_ts: float | None = None
    fresh: bool = False
    available: bool = False
    stale: bool = False
    on_change: bool = False
    # Past its settle wait, not failed: its last value is published (D-15 as amended
    # on 2026-12-22). Not gating; not listed as on-change.
    held: bool = False


@dataclass(frozen=True, slots=True)
class AlignStatus:
    """Status summary produced by SettleAligner."""

    values: Mapping[str, float]
    blocking: tuple[str, ...]
    stale_sources: tuple[str, ...]
    solar_unavailable: tuple[str, ...]
    on_change_sources: tuple[str, ...]
    source_age_s: Mapping[str, float]
    emit_ts: float


class SettleAligner:
    """Aligns multiple power readings under D-05 settle mode."""

    def __init__(
        self,
        entity_roles: Mapping[str, Role],
        *,
        detectors: Mapping[str, ReReportDetector] | None = None,
        stale_after: Callable[[str], float] | None = None,
        profiled_interval: Callable[[str], float | None] | None = None,
        settle_wait: Callable[[str], float | None] | None = None,
    ) -> None:
        """Initialize aligner for a set of gross entities.

        settle_wait gives each entity's settle wait (None: none); without it a silent
        entity is waited for until its timeout.
        """
        self.entity_roles: dict[str, Role] = dict(entity_roles)
        self.detectors: dict[str, ReReportDetector] = (
            {e: detectors[e] for e in self.entity_roles if e in detectors}
            if detectors is not None
            else {}
        )
        for e in self.entity_roles:
            if e not in self.detectors:
                self.detectors[e] = ReReportDetector()

        self._stale_after: Callable[[str], float] | None = stale_after
        self._settle_wait: Callable[[str], float | None] | None = settle_wait
        self._profiled_interval: Callable[[str], float | None] | None = (
            profiled_interval
        )
        self._entities: dict[str, EntityState] = {
            e: EntityState() for e in self.entity_roles
        }
        self._emit_ts: float = 0.0
        self._init_ts: float | None = None
        # Closer-sample wait (A1): True after a skipped settle until the next emission,
        # so a settle is never skipped twice in a row.
        self._skipped: bool = False

    @property
    def values(self) -> Mapping[str, float | None]:
        """Current held values per entity."""
        return {e: s.value_w for e, s in self._entities.items()}

    @property
    def emit_ts(self) -> float | None:
        """Latest timestamp among the emitting sample set."""
        return self._emit_ts if self._emit_ts > 0.0 else None

    def on_sample(
        self,
        entity_id: str,
        value_w: float | None,
        ts: float,
        *,
        reported: bool = False,
    ) -> bool:
        """Record an entity update. Returns True if all gross sources settled."""
        if entity_id not in self.entity_roles:
            return False

        if self._init_ts is None:
            self._init_ts = ts

        state = self._entities[entity_id]
        state.value_w = value_w
        state.last_ts = ts
        state.fresh = True
        state.available = value_w is not None
        self.detectors[entity_id].observe(
            ts, value_w, reported=reported, timeout_s=self._timeout_s(entity_id)
        )
        state.stale = False
        state.on_change = False
        state.held = False

        if not self.entity_roles:
            return False

        # If any gross entity becomes unavailable/None, trigger immediate publication
        if not state.available:
            self._emit_ts = ts
            return True


        gating = self._gating()
        if not gating:
            self._emit_ts = ts
            self._reset_after_emission()
            return True

        if all(self._entities[e].fresh for e in gating):
            if not self._skipped:
                behind = self._behind_sources(entity_id, gating, ts)
                if behind:
                    # A1 closer-sample wait: another source's sample belongs to an earlier
                    # poll cycle; wait for its next sample instead of pairing across cycles.
                    for e in behind:
                        self._entities[e].fresh = False
                    self._skipped = True
                    return False
            valid_ts = [self._entities[e].last_ts for e in gating if self._entities[e].last_ts is not None]
            self._emit_ts = max(valid_ts) if valid_ts else ts
            self._reset_after_emission()
            return True

        return False

    def _behind_sources(
        self, entity_id: str, gating: list[str], ts: float
    ) -> list[str]:
        """Other gating sources whose last sample is older than half their profiled interval."""
        if self._profiled_interval is None:
            return []
        behind: list[str] = []
        for e in gating:
            if e == entity_id:
                continue
            last_ts = self._entities[e].last_ts
            interval = self._profiled_interval(e)
            if last_ts is None or interval is None or interval <= 0:
                continue
            if (ts - last_ts) > 0.5 * interval:
                behind.append(e)
        return behind

    def _held_at_zero(self, entity_id: str, state: EntityState) -> bool:
        """True for a solar or battery entity whose last value is 0 W (ZERO_W_EPS)."""
        return (
            self.entity_roles.get(entity_id) in ZERO_HELD_ROLES
            and state.value_w is not None
            and abs(state.value_w) <= ZERO_W_EPS
        )

    def _timeout_s(self, entity_id: str) -> float:
        """Staleness timeout of a re-reporting entity (D-15)."""
        if self._stale_after is not None:
            return self._stale_after(entity_id)
        return STALE_AFTER_S

    def _measured(self, entity_id: str) -> bool:
        """True once the entity's interval is measured: its profiler publishes a median.

        Without a profiled_interval source every entity counts as measured, so an
        aligner built on its own keeps the plain timeout.
        """
        if self._profiled_interval is None:
            return True
        return self._profiled_interval(entity_id) is not None

    def _gating(self) -> list[str]:
        """Entities a settle waits for: neither held at their last value nor on-change."""
        return [
            e for e, s in self._entities.items() if not (s.on_change or s.held)
        ]

    def _waited_out(self, entity_id: str, age_s: float) -> bool:
        """True once a silent entity is past its settle wait (D-15 as amended on 2026-12-22).

        Without a settle_wait source, or without a settle wait for this entity, it is
        waited for until its timeout.
        """
        if self._settle_wait is None:
            return False
        wait_s = self._settle_wait(entity_id)
        return wait_s is not None and age_s > wait_s

    def _reset_after_emission(self) -> None:
        """Clear fresh flags and re-arm the closer-sample wait after a settle emission."""
        for state in self._entities.values():
            state.fresh = False
        self._skipped = False

    def on_tick(self, now: float) -> bool:
        """Periodic staleness and on-change evaluation tick. Returns True if settle released."""
        if self._init_ts is None:
            self._init_ts = now

        newly_stale = False

        for entity_id, state in self._entities.items():
            ref_ts = state.last_ts if state.last_ts is not None else self._init_ts
            # Staleness check (D-06, D-15): only re-reporting entities time out, and
            # only once their interval is measured (D-15 as amended by F1 on
            # 2026-12-21): a startup burst sets the class long before 20 deltas
            # publish a median. A solar or battery entity silent at 0 W is held like
            # an on-change one instead: some write nothing while they produce or
            # store nothing (D-20 as amended on 2026-12-21 and, F2, on 2026-12-22).
            times_out = self.detectors[entity_id].re_reporting and self._measured(
                entity_id
            )
            if times_out and (now - ref_ts) > self._timeout_s(entity_id):
                if self._held_at_zero(entity_id, state):
                    state.on_change = True
                else:
                    # A failed entity gates again: nothing is published until it writes.
                    state.held = False
                    if not state.stale:
                        state.stale = True
                        newly_stale = True
            elif times_out and self._waited_out(entity_id, now - ref_ts):
                # Settle wait (D-15 as amended on 2026-12-22): past it the entity is
                # held at its last value; it counts as failed only at its timeout.
                state.held = True

            # On-change classification (Option b / D-19): entities that do not time
            # out, idle for > ON_CHANGE_AFTER_S, become on_change
            if not times_out and (now - ref_ts) > ON_CHANGE_AFTER_S:
                state.on_change = True

        gating = self._gating()

        # Check if pending settle was released
        if any(self._entities[e].fresh for e in self._entities) and all(
            self._entities[e].fresh for e in gating
        ):
            valid_ts = [self._entities[e].last_ts for e in gating if self._entities[e].last_ts is not None]
            self._emit_ts = max(valid_ts) if valid_ts else now
            self._reset_after_emission()
            return True

        if newly_stale:
            return True

        return False

    def status(self, now: float) -> AlignStatus:
        """Calculate the current alignment, staleness, and blocking status."""
        values: dict[str, float] = {}
        solar_unavailable: list[str] = []
        blocking: list[str] = []
        stale_sources: list[str] = []
        on_change_sources: list[str] = []
        source_age_s: dict[str, float] = {}

        for eid, state in self._entities.items():
            role = self.entity_roles.get(eid)
            age = round(now - state.last_ts, 1) if state.last_ts is not None else 0.0
            source_age_s[eid] = age

            if state.stale:
                stale_sources.append(eid)
                blocking.append(eid)

            if state.on_change:
                on_change_sources.append(eid)

            if state.value_w is None or not state.available:
                if role == Role.SOLAR:
                    solar_unavailable.append(eid)
                    values[eid] = 0.0
                else:
                    blocking.append(eid)
                    values[eid] = 0.0
            else:
                values[eid] = state.value_w

        return AlignStatus(
            values=values,
            blocking=tuple(sorted(set(blocking))),
            stale_sources=tuple(sorted(stale_sources)),
            solar_unavailable=tuple(sorted(solar_unavailable)),
            on_change_sources=tuple(sorted(on_change_sources)),
            source_age_s=source_age_s,
            emit_ts=self._emit_ts,
        )
