"""Settle-based temporal alignment for multi-source gross power.

Gross power is built from several sources that are polled together. A set of their
values is "settled" when it may be published. What that means depends on the
publish rule (PUBLISH_RULES):

* "now": every source that is neither held nor on-change has written since the
  last publish; published at the write that completes the set.
* "q1" (26.2 D-03 and D-04, decided 2026-12-24, amended 2026-12-25 and 2026-12-26):
  every awaited source has written since the last publish; published once the gross
  writes have been quiet for BURST_GAP_S, at most BURST_MAX_S after the set was
  complete. Awaited are the re-reporting sources with regular gaps, a stale source,
  and for a limited time after its last write the grid or home meter and an on-change
  solar or battery source with regular gaps that writes about as often as the meter.
  Solar and battery are awaited for at most half a poll after the meter's write. A
  value that is missing from a publish and comes soon after it is late: the set is
  published once more with it.

The time stamp of a published set is the newest write in it; only the moment of
publishing moves. Nothing here reads a clock: the caller passes the times and fires
release_deadline (a timer in the hub, event time in a replay).
"""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
import math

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
# The usual gap of a source whose interval is not measured yet.
FALLBACK_INTERVAL_S = 30.0
# A write belongs to a reading if it is at most this share of a usual gap away from it
# (26.2 D-03 as amended on 2026-12-26): solar and battery are waited for that share of
# the meter's gap after the meter's write, and a value that a publish went out without
# is late, not the next one, up to that share of its source's gap after it.
READING_SHARE = 0.5
# An on-change solar or battery source is waited for only if its median gap is at most
# this factor times the meter's: beside a slower one most meter readings would wait
# for a write that does not come.
SAME_PACE_FACTOR = 1.25
# At most this far from 0 W a value is 0 W: solar at night (D-20 as amended on
# 2026-12-21) and the profiler's on-change zero-delta rule (D-23).
ZERO_W_EPS = 0.5
# A battery inverter at rest shows a few watts and stops writing (reported: 2 W,
# GitHub #1); within this band it is held instead of timing out (26.2 D-12).
BATTERY_IDLE_W = 5.0
# Per role, the band around 0 W within which a re-reporting source, silent past its
# timeout, is held at its last value instead of failing: solar (D-20 as amended on
# 2026-12-21) and battery (F2, D-20 as amended on 2026-12-22, and 26.2 D-12). The
# buffer writer skips their stale marker the same way. A solar source without a
# value counts as 0 W, so it is within its band too (P1 D-20).
HELD_BAND_W: Mapping[Role, float] = {
    Role.SOLAR: ZERO_W_EPS,
    Role.BATTERY: BATTERY_IDLE_W,
}
# When a settled set is published (26.2 D-03): "now" at the write that completes it,
# "q1" after the gross writes have been quiet.
PUBLISH_RULES = ("now", "q1")
# The hub, the mirror and the replay tool take their rule from this constant. "q1"
# since the owner's word "live" of 2026-12-25 (26.2 D-16); with it the plugs are
# read as of the sample's time stamp.
LIVE_PUBLISH_RULE = "q1"
# Roles of a whole-home meter.
METER_ROLES: frozenset[Role] = frozenset({Role.GRID, Role.HOME})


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

    @property
    def sample_start_ts(self) -> float | None:
        """First write of the running sample, or None before the first write."""
        return None if self._last_ts is None else self._start_ts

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
    """Aligns multiple power readings and says when the set is settled.

    on_sample and on_tick return True when the set is to be published at once. Under
    "q1" a settled set waits for its quiet time instead: release_deadline says until
    when, on_deadline publishes it. See the module docstring for what settled means
    under each rule (26.2 D-03, D-04).
    """

    def __init__(
        self,
        entity_roles: Mapping[str, Role],
        *,
        detectors: Mapping[str, ReReportDetector] | None = None,
        stale_after: Callable[[str], float] | None = None,
        profiled_interval: Callable[[str], float | None] | None = None,
        settle_wait: Callable[[str], float | None] | None = None,
        publish_rule: str = "now",
        meter_wait: Callable[[str], float | None] | None = None,
        regular: Callable[[str], bool] | None = None,
    ) -> None:
        """Initialize aligner for a set of gross entities.

        settle_wait gives each entity's settle wait (None: none); without it a silent
        entity is waited for until its timeout. publish_rule says when a settled set is
        published: see PUBLISH_RULES. Under "q1" meter_wait gives how long a grid or
        home meter, or an on-change solar or battery source, is waited for after its
        last write (None: not at all), and regular says whether a source's gaps are
        regular (without it every source counts as regular).
        """
        if publish_rule not in PUBLISH_RULES:
            raise ValueError(
                f"publish_rule must be one of {PUBLISH_RULES}, got {publish_rule!r}"
            )
        self.publish_rule = publish_rule
        self._meter_wait: Callable[[str], float | None] | None = meter_wait
        self._regular: Callable[[str], bool] | None = regular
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
        # The quiet-time rules: the newest gross write, when the set became complete
        # and when it is published. A replay's time stamps can be below zero, so
        # nothing here starts at 0.
        self._newest_ts: float = -math.inf
        self._completed_ts: float | None = None
        self._release_deadline: float | None = None
        # A write is not yet published and a source with a limited wait is missing.
        self._awaits_meter: bool = False
        # The sources whose value of that reading the last publish lacks, with the older
        # value it holds for them: their next write may be the late one.
        self._owed: dict[str, float | None] = {}
        # Per source whose writes belong to the last publish (after a publish at the
        # cap, or a late value) the start of its sample and the value published, and
        # the first such write that is not published yet (the follow-up).
        self._noted: dict[str, tuple[float | None, float | None]] = {}
        self._follow_since: float | None = None
        # The stamp of the last follow-up: no set is stamped earlier.
        self._follow_stamp: float = -math.inf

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
        """Record an entity update. Returns True if the set is to be published now."""
        if entity_id not in self.entity_roles:
            return False

        if self._init_ts is None:
            self._init_ts = ts

        state = self._entities[entity_id]
        # Solar that was unavailable already: its loss takes no gross away (D-20),
        # so writing it again is an ordinary write of the poll.
        dark_solar_again = (
            value_w is None
            and state.last_ts is not None
            and not state.available
            and self.entity_roles[entity_id] == Role.SOLAR
        )
        state.value_w = value_w
        state.last_ts = ts
        state.available = value_w is not None
        self.detectors[entity_id].observe(
            ts, value_w, reported=reported, timeout_s=self._timeout_s(entity_id)
        )
        if self._belongs_to_the_last_publish(entity_id, ts):
            # D-35, samples and not writes: the value is taken over, but the source
            # does not count as written since the last publish.
            if self._follow_since is None:
                self._follow_since = ts
        else:
            state.fresh = True
        state.stale = False
        state.on_change = False
        state.held = False
        self._newest_ts = max(self._newest_ts, ts)

        if not self.entity_roles:
            return False

        # A gross entity without a value is published at once, except, under a
        # quiet-time rule, a solar source that had none already (26.2).
        if not state.available and not (dark_solar_again and self.publish_rule != "now"):
            self._emit_ts = ts
            if self.publish_rule != "now":
                self._published_at_once()
            return True

        if self.publish_rule != "now":
            self._evaluate(ts, writer=entity_id)
            return False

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

    def _held_in_band(self, entity_id: str, state: EntityState) -> bool:
        """True when the role has a band and the last value is within it (HELD_BAND_W).

        A solar source whose last write had no value counts as 0 W (P1 D-20) and is
        within its band. One that has never written is not known to be unavailable.
        """
        role = self.entity_roles.get(entity_id)
        if state.value_w is None:
            return role == Role.SOLAR and state.last_ts is not None
        band = None if role is None else HELD_BAND_W.get(role)
        return band is not None and abs(state.value_w) <= band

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
        """Periodic staleness and on-change evaluation tick. True: publish now.

        A re-reporting source past its timeout turns stale, unless its last value is
        within the band of its role (HELD_BAND_W): it is then held at that value like
        an on-change source. An unavailable solar source is held at 0 W the same way
        (P1 D-20).
        """
        if self._init_ts is None:
            self._init_ts = now

        newly_stale = False

        for entity_id, state in self._entities.items():
            ref_ts = state.last_ts if state.last_ts is not None else self._init_ts
            # Staleness check (D-06, D-15): only re-reporting entities time out, and
            # only once their interval is measured (D-15 as amended by F1 on
            # 2026-12-21): a startup burst sets the class long before 20 deltas
            # publish a median. A solar or battery entity silent within its band is
            # held like an on-change one instead: some write nothing while they
            # produce or store (almost) nothing (D-20 as amended on 2026-12-21 and,
            # F2, on 2026-12-22; the battery's 5 W band: 26.2 D-12). So is an
            # unavailable solar entity, which counts as 0 W (D-20).
            times_out = self.detectors[entity_id].re_reporting and self._measured(
                entity_id
            )
            if times_out and (now - ref_ts) > self._timeout_s(entity_id):
                if self._held_in_band(entity_id, state):
                    state.on_change = True
                else:
                    # A failed entity gates again: nothing is published until it writes.
                    state.held = False
                    if not state.stale:
                        state.stale = True
                        newly_stale = True
                        # Its return is not a late value: it counts for the next set.
                        self._owed.pop(entity_id, None)
            elif times_out and self._waited_out(entity_id, now - ref_ts):
                # Settle wait (D-15 as amended on 2026-12-22): past it the entity is
                # held at its last value; it counts as failed only at its timeout.
                state.held = True

            # On-change classification (Option b / D-19): entities that do not time
            # out, idle for > ON_CHANGE_AFTER_S, become on_change
            if not times_out and (now - ref_ts) > ON_CHANGE_AFTER_S:
                state.on_change = True

        if self.publish_rule != "now":
            if newly_stale:
                self._published_at_once()
                return True
            self._evaluate(now)
            return self.on_deadline(now)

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

    # -- the quiet-time rules (26.2 D-03, D-04) ----------------------------

    @property
    def release_deadline(self) -> float | None:
        """When to call on_deadline, or None. Always None under "now"."""
        return self._release_deadline

    @property
    def settling(self) -> bool:
        """True while a complete set or a follow-up waits for its quiet time."""
        return self._completed_ts is not None or self._follow_up_pending()

    @property
    def awaits_meter(self) -> bool:
        """True while a write waits for a source with a limited wait (26.2 D-19).

        That is the meter, or solar or battery up to half a poll after it. The
        publish can be stamped with that write, earlier than a tick in between. The
        row such a tick gives the detector therefore keeps the time stamp of the row
        before it.
        """
        return self._awaits_meter

    def on_deadline(self, now: float) -> bool:
        """Publish what is due at now. Returns True if something is to be published.

        An open set is looked at again, so a source whose wait has ended is no longer
        waited for. A call that comes late does the same.
        """
        if self._release_deadline is None or now < self._release_deadline:
            return False
        if self._completed_ts is None:
            self._evaluate(now)
            if self._release_deadline is None or now < self._release_deadline:
                return False
        if self._completed_ts is not None:
            # Compare the two moments, not a difference of time stamps.
            capped = self._completed_ts + BURST_MAX_S < self._newest_ts + BURST_GAP_S
            self._publish_set(capped=capped)
        else:
            self._publish_follow_up(now)
        return True

    def release_pending(self) -> bool:
        """Publish a complete set without waiting (the seed at a rebuild)."""
        if self._completed_ts is None:
            return False
        self._publish_set(capped=False)
        return True

    def _usual_gap(self, entity_id: str) -> float | None:
        """The source's published median interval, or None while it is not measured."""
        if self._profiled_interval is None:
            return None
        return self._profiled_interval(entity_id)

    def _half_gap(self, entity_id: str) -> float:
        """How far a write of the source can be from the reading it belongs to."""
        return READING_SHARE * (self._usual_gap(entity_id) or FALLBACK_INTERVAL_S)

    def _slower_than_the_meter(self, entity_id: str) -> bool:
        """True for a measured source that writes clearly less often than the meter."""
        gap = self._usual_gap(entity_id)
        meter_gaps = [
            meter_gap
            for e, role in self.entity_roles.items()
            if role in METER_ROLES and (meter_gap := self._usual_gap(e))
        ]
        return (
            gap is not None
            and bool(meter_gaps)
            and gap > SAME_PACE_FACTOR * min(meter_gaps)
        )

    def _wait_limit(self, entity_id: str) -> float | None:
        """How long after its last write an on-change source is waited for, else None.

        A grid or home meter in any case; solar and battery only with regular gaps and
        when they write about as often as the meter.
        """
        if self._meter_wait is None:
            return None
        if self.entity_roles[entity_id] not in METER_ROLES and (
            (self._regular is not None and not self._regular(entity_id))
            or self._slower_than_the_meter(entity_id)
        ):
            return None
        return self._meter_wait(entity_id)

    def _awaited_like_a_re_reporter(self, entity_id: str) -> bool:
        """Stale, or re-reporting, measured and regular: awaited without a limit."""
        if self._entities[entity_id].stale:
            return True
        return (
            self.detectors[entity_id].re_reporting
            and self._measured(entity_id)
            and (self._regular is None or self._regular(entity_id))
        )

    def _reading_end(self) -> float:
        """Half a poll after the meter's write; what solar or battery write later belongs
        to the next reading. inf until the meter has written, or while it is unmeasured.
        """
        return min(
            (
                state.last_ts + READING_SHARE * gap
                for e, state in self._entities.items()
                if self.entity_roles[e] in METER_ROLES
                and state.fresh
                and state.last_ts is not None
                and (gap := self._usual_gap(e))
            ),
            default=math.inf,
        )

    def _wait_end(self, entity_id: str) -> float:
        """Until when a missing source is waited for (D-03 as amended three times).

        inf: until it writes; -inf: not at all.
        """
        state = self._entities[entity_id]
        if self._awaited_like_a_re_reporter(entity_id):
            end = math.inf
        else:
            limit = self._wait_limit(entity_id)
            if limit is None or state.last_ts is None:
                return -math.inf
            end = state.last_ts + limit
        if (
            state.stale
            or self.entity_roles[entity_id] in METER_ROLES
            or self._slower_than_the_meter(entity_id)
        ):
            return end
        return min(end, self._reading_end())

    def _required(self, now: float) -> list[str]:
        """The sources a publish waits for at now."""
        return [e for e in self._gating() if now < self._wait_end(e)]

    def _missing(self, required: list[str]) -> list[str]:
        """Required sources not written since the last publish."""
        return [e for e in required if not self._entities[e].fresh]

    def _evaluate(self, now: float, writer: str | None = None) -> None:
        """Whether the set is complete at now, and when on_deadline is due.

        writer is the source whose write is being handled.
        """
        required = self._required(now)
        something = any(s.fresh for s in self._entities.values())
        missing = self._missing(required)
        complete = something and not missing
        if complete and writer is not None and self._completed_ts is None:
            behind = (
                [] if self._skipped else self._behind_sources(writer, required, now)
            )
            if behind:
                # A1 closer-sample wait, as under "now".
                for e in behind:
                    self._entities[e].fresh = False
                self._skipped = True
                something = any(s.fresh for s in self._entities.values())
                missing = self._missing(required)
                complete = False

        # Until when each missing source is waited for; inf: until it writes.
        ends = [self._wait_end(e) for e in missing] if something else []
        self._awaits_meter = any(end < math.inf for end in ends)
        if complete:
            if self._completed_ts is None:
                self._completed_ts = now
            self._release_deadline = min(
                self._newest_ts + BURST_GAP_S, self._completed_ts + BURST_MAX_S
            )
            return

        self._completed_ts = None
        deadlines: list[float] = []
        if ends and max(ends) < math.inf:
            deadlines.append(max(ends))
        if self._follow_up_pending():
            deadlines.append(
                min(
                    self._newest_ts + BURST_GAP_S,
                    self._follow_since + BURST_MAX_S,  # type: ignore[operator]
                )
            )
        else:
            # The time of a follow-up counts from the write that makes one necessary.
            self._follow_since = None
        self._release_deadline = min(deadlines) if deadlines else None

    def _belongs_to_the_last_publish(self, entity_id: str, ts: float) -> bool:
        """True for a late value, and for a write of a sample a publish at the cap holds."""
        start = self.detectors[entity_id].sample_start_ts
        near = abs(ts - self._emit_ts) <= self._half_gap(entity_id)
        if entity_id in self._owed and near:
            self._noted[entity_id] = (start, self._owed.pop(entity_id))
            return True
        noted = self._noted.get(entity_id)
        if noted is not None:
            if start == noted[0]:
                return True
            del self._noted[entity_id]
        # A write of the next reading. If a meter's, nothing is late from now on. Solar and
        # battery can write several times per reading, so another of them can still be.
        meter = self.entity_roles[entity_id] in METER_ROLES
        self._owed = {
            e: value
            for e, value in self._owed.items()
            if not meter and e != entity_id and self.entity_roles[e] not in METER_ROLES
        }
        return False

    def _follow_up_pending(self) -> bool:
        """A write that belongs to the last publish has left another value than it holds."""
        return self._follow_since is not None and any(
            self._entities[e].value_w != value
            for e, (_start, value) in self._noted.items()
        )

    def _publish_set(self, *, capped: bool) -> None:
        """Publish the complete set and note whose writes can still belong to it."""
        written = [
            s.last_ts
            for s in self._entities.values()
            if s.fresh and s.last_ts is not None
        ]
        self._emit_ts = max([self._follow_stamp, *written])
        # A source that has not written since the last publish, or so long before this
        # one that it was for the reading before.
        self._owed = {
            e: s.value_w
            for e, s in self._entities.items()
            if s.last_ts is not None
            and (not s.fresh or self._emit_ts - s.last_ts > self._half_gap(e))
        }
        self._reset_after_emission()
        self._clear_deadline()
        self._follow_since = None
        self._noted = (
            {
                e: (self.detectors[e].sample_start_ts, s.value_w)
                for e, s in self._entities.items()
                if s.last_ts is not None
            }
            if capped
            else {}
        )

    def _publish_follow_up(self, now: float) -> None:
        """Publish the present values once more; who is waited for stays.

        The time stamp is the newest write, as in every set.
        """
        self._emit_ts = self._follow_stamp = self._newest_ts
        self._note_present_values()
        self._clear_deadline()
        self._evaluate(now)

    def _published_at_once(self) -> None:
        """An unavailable write or a newly stale source: nothing stays pending."""
        self._note_present_values()
        self._clear_deadline()

    def _note_present_values(self) -> None:
        """The publish holds every present value: no follow-up is owed."""
        self._noted = {
            e: (start, self._entities[e].value_w)
            for e, (start, _value) in self._noted.items()
        }
        self._follow_since = None

    def _clear_deadline(self) -> None:
        """Forget the pending publish."""
        self._completed_ts = None
        self._release_deadline = None
        self._awaits_meter = False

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
