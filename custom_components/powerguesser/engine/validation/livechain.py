"""HA-free mirror of the live publish, tick and drain steps (Phase 25, D-21).

The replay is the live path: the same rows driven through the real hub and
through this mirror give the same device power and the same energy at every
compared tick. Every function below mirrors one live function, one for one:

======================================================  ===========================
Live function                                           Mirrored by
======================================================  ===========================
``hub.PowerGuesserHub._publish_current_state``          ``LiveChain.publish``
``hub.PowerGuesserHub._phase_values``                   ``LiveChain.phase_values``
``hub.PowerGuesserHub._on_tick``                        ``LiveChain.on_tick``
``hub.PowerGuesserHub._on_state_changed``               ``LiveChain.on_row``
``devices.DeviceRuntime._drain_step``                   ``LiveChain.push_and_drain``
``devices.DeviceRuntime.on_tick``                       ``LiveChain.on_tick``
``devices.DeviceRuntime._compile_models``               ``compile_model_set``
``devices.DeviceRuntime._profile_settings``             ``profile_settings``
``hub.PowerGuesserHub._release_due``                    ``LiveChain.release_due``
``hub.PowerGuesserHub._rebuild seed``                   ``LiveChain.seed_gross``/``seed_plug``
``hub.PowerGuesserHub._rebuild profiler restore``       ``LiveChain.seed_profile``
======================================================  ===========================

The live rule is "q1" (26.2 D-03, D-04; live since the owner's decision D-16 of
2026-12-25): a settled gross set waits for its quiet time. Hub, mirror and replay
tool take the publish rule, and with it the plug reading, from one constant,
``engine.settle.LIVE_PUBLISH_RULE``. The hub fires the moment of publishing with a
one-shot timer; the mirror fires it in event time, before every row, before every
tick and after the last row. **The postponed row**, the same in mirror and hub: a
tick that falls while a publish waits for its quiet time pushes no row, else the
detector would get an old value stamped later than the sample that follows; right
after the publish the row just published is pushed once more, value and phases
unchanged, stamped with the deadline that released it. **A tick while a write
waits** for the meter, or for solar or battery up to half a poll after it
(``awaits_meter``, 26.2 D-19), runs as usual, but its row keeps the time stamp of
the row before, because the publish to come is stamped with that write. **A value
that comes late** is published once more, stamped with its own write (26.2 D-03 as
amended on 2026-12-26): the detector gets both rows, and a grid point between the
two time stamps takes the first, wrong one. Phase values are read at publish time,
so they are newer than the sample's time stamp by the quiet time and the wait
(relevant for DET-08). The plugs are read as of the time stamp under the publish
rule "q1" (26.2 D-16); the shared residual builder does that, and a publish without
a gross value reads them at the publish.

**Both sides change together.** A change to any live function above needs the
same change here and a case in ``tests/ha/test_livechain_parity.py`` that goes
red when the mirror drifts; a rejection of the plug rule in particular moves
here and in ``LiveChain.publish`` in the same change (Phase 26 DET-08).

The plug/meter timing rule is ``plug_rule`` (``"emit"`` default, today's live
rule; ``"hold"`` measures R3 on the live path, see ``engine/residual.py``).
The hub keeps ``"emit"`` until plan 26-08 has chosen a rule: ``"hold"`` is a
measurement candidate on the mirror only, and plan 26-09 wires the hub to the
winner with a parity case. ``LiveChain`` feeds ``ResidualBuilder.on_meter``
from every buffer row of a gross channel and passes its aligner's
``AlignStatus.on_change_sources`` at each publish, which is the seam the hub
will feed from ``_on_state_changed`` and ``_on_state_reported``.

What the mirror leaves out, each with its reason:

* session plugs (``hub._session_metered_plugs``): the replay subtracts every
  metered channel, which is what the live path does for a device's own plug;
* why a solar source has no value: the buffer writes the same empty row for one
  that timed out and for one that was unavailable (P2 D-04 stores no reason), so
  the replay reads 0 W for a timed-out one until its next value, where the hub
  has no gross value;
* the restore after a Home Assistant restart (``OnlineDetector.restore``,
  D-31): the replay runs one continuous detector, so a restart's unknown
  seeding and post-gap arming do not appear in it;
* drift tracking (``LiveDrift``), the energy ``Store`` writes and the
  plausibility self-check: none of them changes a detection.

numpy and the standard library only; this module stays HA-free
(``tests/engine/test_no_ha_imports.py``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import math
from typing import Any

from ..compute import OverAttribution, compute_snapshot
from ..detect.online import (
    ClosedEpisode,
    OnlineDetector,
    StepResult,
    compile_model,
    filter_models_by_threshold,
)
from ..detect.stream import GridPoint, GridResampler
from ..intervals import EventType, IntervalProfiler, gate
from ..learning.episodes import LEGACY_PHASE_READ, MIN_EDGE_W
from ..model import Role, SourceModel
from ..residual import METERED_HOLD_MS, ResidualBuilder
from ..settle import (
    BURST_GAP_S,
    BURST_MAX_S,
    LIVE_PUBLISH_RULE,
    PUBLISH_RULES,
    ReReportDetector,
    SettleAligner,
)

# const.py:26 (the hub's periodic tick) and const.py:179 (the detector's guard).
TICK_INTERVAL_S = 10.0
GRID_GUARD_S = 10.0

# A model set is the detection set a replay plays at one moment.
Model = Any

# The previous value of an entity that has not been seen yet.
NO_PREVIOUS: Any = object()


def row_is_re_report(previous: Any, w: float | None) -> bool:
    """True when a row repeats the previous row of its entity (RESEARCH Q1).

    The buffer carries no "reported again" mark, so it is inferred from the
    rows themselves. Two unavailable rows in a row repeat, exactly as Home
    Assistant reports an unchanged ``unavailable`` state again instead of a
    change (``EVENT_STATE_REPORTED`` fires when state and attributes are
    unchanged). ``previous`` is ``NO_PREVIOUS`` for the first row of an entity.
    """
    return previous is not NO_PREVIOUS and previous == w


@dataclass(frozen=True, slots=True)
class ModelSet:
    """What ``DeviceRuntime._compile_models`` returns for one moment."""

    models: tuple[Model, ...]
    mismatched: frozenset[str]
    errors: frozenset[str]
    threshold_w: float


@dataclass(frozen=True, slots=True)
class StepRecord:
    """One drained detector step, with the evidence the scoring needs."""

    grid_ts: float
    value: float
    phases: tuple[float, float, float] | None
    result: StepResult
    closed: tuple[ClosedEpisode, ...]
    on_edge_ts: Mapping[str, float]


def active_artefact(record: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """The artefact of a device record's active version (devices.py:419-430)."""
    try:
        active_v = int(record.get("active_v") or 0)
    except (TypeError, ValueError):
        return None
    for entry in record.get("versions") or []:
        if isinstance(entry, Mapping) and entry.get("v") == active_v:
            artefact = entry.get("artefact")
            return artefact if isinstance(artefact, Mapping) else None
    return None


def compile_model_set(
    devices: Mapping[str, Mapping[str, Any]], grid_s: int
) -> ModelSet:
    """Compile the confirmed records on ``grid_s`` (devices.py:432-476).

    Confirmed records only, the active version's artefact, ``extraction.grid_s``
    equal to the grid (D-26) and one shared threshold of
    ``max(MIN_EDGE_W, min(thresholds))``. A record that does not compile is
    reported instead of dropped silently.
    """
    models: list[Model] = []
    mismatched: set[str] = set()
    errors: set[str] = set()
    thresholds: list[float] = []
    artefacts: dict[str, Mapping[str, Any]] = {}
    for dev_uuid, rec in sorted(devices.items()):
        if not isinstance(rec, Mapping) or rec.get("status") != "confirmed":
            continue
        artefact = active_artefact(rec)
        if artefact is None:
            errors.add(str(dev_uuid))
            continue
        extraction = artefact.get("extraction")
        extraction = extraction if isinstance(extraction, Mapping) else {}
        try:
            art_grid = int(round(float(extraction.get("grid_s") or 0)))
        except (TypeError, ValueError):
            art_grid = 0
        if art_grid != int(grid_s):
            mismatched.add(str(dev_uuid))
            continue
        try:
            model = compile_model(str(dev_uuid), artefact)
        except (ValueError, TypeError, KeyError):
            errors.add(str(dev_uuid))
            continue
        models.append(model)
        artefacts[str(dev_uuid)] = artefact
        try:
            thresholds.append(float(extraction.get("edge_threshold_w") or 0.0))
        except (TypeError, ValueError):
            pass
    threshold = max(MIN_EDGE_W, min(thresholds)) if thresholds else MIN_EDGE_W
    # D-25 / D-32: same check and threshold as devices._compile_models and the
    # replay (one pass; T stays).
    models, threshold_errors = filter_models_by_threshold(
        models, artefacts, float(threshold)
    )
    errors.update(threshold_errors)
    return ModelSet(
        models=tuple(models),
        mismatched=frozenset(mismatched),
        errors=frozenset(errors),
        threshold_w=float(threshold),
    )


def profile_settings(
    effective_s: float | None, *, fallback_s: float = 30.0
) -> tuple[int, tuple[EventType, ...], bool]:
    """The grid, enabled event types and suppression (devices.py:402-417).

    ``effective_s`` is the hub's effective gross sample interval, or None while
    no profile has been published; the fallback is the gate default at 30 s.
    """
    if effective_s is None or not math.isfinite(float(effective_s)):
        fallback = float(fallback_s)
        enabled, _disabled = gate(fallback, True)
        return int(round(fallback)), tuple(enabled), EventType.SHORT_EVENT not in enabled
    value = float(effective_s)
    enabled, _disabled = gate(value, False)
    return int(round(value)), tuple(enabled), EventType.SHORT_EVENT not in enabled


class LiveChain:
    """Drives the live steps from buffered rows (mirrors, see the module doc)."""

    def __init__(
        self,
        model: SourceModel,
        *,
        schedule: Sequence[tuple[float | None, ModelSet]],
        plug_ids: Iterable[str] = (),
        phase_ids: Sequence[str] = (),
        phase_invert: bool = False,
        grid_s: int = 30,
        guard_s: float = GRID_GUARD_S,
        suppress_alignment: bool | None = None,
        legacy_phase_read: str = LEGACY_PHASE_READ,
        plug_rule: str = "emit",
        publish_rule: str = LIVE_PUBLISH_RULE,
    ) -> None:
        """Build the chain for one source model and a schedule of model sets.

        ``schedule`` is sorted by time; its first entry is active from the
        start, later entries replace the detection set when their time is
        reached (the live path rebuilds the detector then). Every entry must
        carry the same threshold: the mirror keeps one edge stream, so a
        changed threshold is refused instead of silently ignored.

        ``legacy_phase_read`` (D-02) is passed to the mirror's detector (the
        reading for unstamped legacy states); a model update keeps the same
        detector, so the setting survives every rebuild of the model set.

        ``plug_rule`` selects the residual rule measured on the mirror:
        ``"emit"`` (default, today's live rule, no metered hold: a NULL plug row
        counts as 0 W at once) or ``"hold"`` (R3; a measurement candidate until
        plan 26-08, the hub is not wired to it).

        ``publish_rule`` says when a settled gross set is published, as the
        aligner's argument of that name does (``engine/settle.py``). The builder
        gets it too: under "q1" with ``plug_rule`` "emit" a publish reads the
        plugs as of the sample's time stamp (26.2 D-16).
        """
        if plug_rule not in ("emit", "hold"):
            raise ValueError(f"plug_rule must be 'emit' or 'hold', got {plug_rule!r}")
        if publish_rule not in PUBLISH_RULES:
            raise ValueError(
                f"publish_rule must be one of {PUBLISH_RULES}, got {publish_rule!r}"
            )
        entries = [
            (None if since is None else float(since), model_set)
            for since, model_set in schedule
        ]
        if not entries:
            raise ValueError("LiveChain needs at least one model set")
        if len({round(entry[1].threshold_w, 6) for entry in entries}) > 1:
            raise ValueError(
                "the mirror keeps one edge threshold; a changed threshold rebuilds "
                "the live detector and needs a new parity case"
            )

        self.model = model
        self.grid_s = int(grid_s)
        self.guard_s = float(guard_s)
        self.phase_invert = bool(phase_invert)
        self.plug_ids = frozenset(str(pid) for pid in plug_ids)
        self.phase_ids = tuple(str(pid) for pid in phase_ids)

        roles: dict[str, Role] = {}
        for channel in model.gross_channels:
            for eid in channel.entity_ids:
                roles[eid] = channel.role
        self.roles = roles
        self.plug_rule = plug_rule
        # One residual builder for every path (DET-08, D-03): today's live rule
        # is "emit" (plugs as of the gross emit time); "hold" measures R3.
        # The live "emit" path has no metered hold: a NULL plug row counts as
        # 0 W at once, as compute_snapshot did (26-07 regression fix); the
        # 300 s hold is the learning grid rule's (owner pick C). The hub passes
        # the same hold_ms=0 to its builder.
        hold_ms = 0 if plug_rule == "emit" else METERED_HOLD_MS
        self.builder = ResidualBuilder(
            plug_rule, roles=roles, hold_ms=hold_ms, publish_rule=publish_rule
        )
        self._pending_publish: Any | None = None

        tracked = set(roles) | set(self.plug_ids) | set(self.phase_ids)
        self.modes: dict[str, ReReportDetector] = {
            eid: ReReportDetector() for eid in tracked
        }
        self.profilers: dict[str, IntervalProfiler] = {
            eid: IntervalProfiler(self.modes[eid]) for eid in tracked
        }
        self.aligner = SettleAligner(
            roles,
            detectors=self.modes,
            stale_after=lambda eid: self.profilers[eid].stale_after_s(),
            profiled_interval=lambda eid: self.profilers[eid].median_s,
            settle_wait=lambda eid: self.profilers[eid].settle_wait_s(),
            publish_rule=publish_rule,
            meter_wait=lambda eid: self.profilers[eid].meter_wait_s(),
            regular=lambda eid: self.profilers[eid].regular,
        )
        self.over_attribution = OverAttribution()
        self.resampler = GridResampler(self.grid_s, guard_s=self.guard_s)

        threshold = entries[0][1].threshold_w
        if suppress_alignment is None:
            suppress_alignment = profile_settings(float(self.grid_s))[2]
        self.detector = OnlineDetector(
            entries[0][1].models,
            grid_s=self.grid_s,
            threshold_w=threshold,
            suppress_alignment=bool(suppress_alignment),
            legacy_phase_read=legacy_phase_read,
        )
        self._schedule: list[tuple[float, ModelSet]] = [
            (since, model_set) for since, model_set in entries[1:] if since is not None
        ]
        self._model_set = entries[0][1]

        self.phase_latest: dict[str, float | None] = {
            eid: None for eid in self.phase_ids
        }
        # Entities whose on_change mode the profile store states (hub.py:451-464):
        # the buffer carries no "reported again" mark, so the inferred one must
        # not override it. A stored re_reporting class is on trial instead and is
        # judged by the inferred repeats, as the hub judges it by its reports.
        self._profile_seeded: set[str] = set()
        self.last_push: tuple[float, float | None, tuple | None] | None = None
        # A tick fell while a publish waited for its quiet time.
        self._tick_postponed = False
        self.steps: list[StepRecord] = []
        self._open_edge: dict[str, float] = {}

    # -- the rows ---------------------------------------------------------

    def on_row(self, ts: float, entity_id: str, w: float | None, reported: bool = False) -> None:
        """One buffered row (hub.py:925-995).

        The profiler observes every tracked entity; a gross entity goes to the
        aligner and publishes when it settles; a plug only replaces its latest
        value; a phase entity replaces its latest value as well.

        ``reported`` is the replay's *inference* for a repeated row. For an
        entity whose profiler was seeded with an on_change mode from the profile
        store the inference is dropped: the store already states the mode, and
        the buffer keeps only changed values, so repeated values there are not a
        Home Assistant ``state_reported`` event. A seeded re_reporting class is on
        trial (D-24 as amended), so the inference still confirms it.
        """
        eid = str(entity_id)
        stamp = float(ts)
        self.release_due(stamp)
        repeated = bool(reported) and eid not in self._profile_seeded
        profiler = self.profilers.get(eid)
        if profiler is not None:
            profiler.observe(stamp, reported=repeated, w=w)
        if eid in self.roles:
            # The seam (plan 26-09): every gross meter write reaches on_meter,
            # unchanged re-reports included, grouped into samples by same_sample.
            self.builder.on_meter(stamp, eid, w, reported=repeated)
            self._drain_released(stamp)
            if self.aligner.on_sample(eid, w, stamp, reported=repeated):
                self.publish(stamp)
        elif eid in self.plug_ids:
            self.builder.on_plug(stamp, eid, w)
            self._drain_released(stamp)
        elif eid in self.phase_latest:
            self.phase_latest[eid] = w

    def on_tick(self, now: float) -> None:
        """The 10 s tick (hub.py:755-770)."""
        stamp = float(now)
        self.release_due(stamp)
        self._drain_released(stamp)
        self._tick_postponed = False
        if self.aligner.on_tick(stamp):
            self.publish(stamp)
            return
        if self.aligner.settling:
            self._tick_postponed = True
            return
        if self.last_push is None:
            return
        if self.aligner.awaits_meter:
            self.drain_keeping_stamp(stamp)
        else:
            self.push_and_drain(stamp, self.last_push[1], self.last_push[2])

    def release_due(self, now: float) -> None:
        """Publish what is due by ``now``, at its deadline (the hub's timer)."""
        limit = float(now)
        while (
            deadline := self.aligner.release_deadline
        ) is not None and deadline <= limit:
            if self.aligner.on_deadline(deadline):
                self.publish(deadline)
                if self._tick_postponed and self.last_push is not None:
                    self._tick_postponed = False
                    self.push_and_drain(deadline, self.last_push[1], self.last_push[2])

    # -- the rebuild seed -------------------------------------------------

    def seed_gross(self, entity_id: str, w: float | None, ts: float) -> None:
        """The hub's rebuild seed of one gross entity (hub.py:541-544).

        ``_handle_gross_sample``: the aligner takes the held state and publishes
        when it settles. The interval profiler is *not* observed here, exactly
        as in the live seed.
        """
        stamp = float(ts)
        self.builder.on_meter(stamp, str(entity_id), w, reported=False)
        if self.aligner.on_sample(str(entity_id), w, stamp, reported=False):
            self.publish(stamp)

    def seed_plug(self, entity_id: str, w: float | None) -> None:
        """The hub's rebuild seed of one metered entity (hub.py:530-532)."""
        if str(entity_id) in self.plug_ids:
            self.builder.seed_plug(str(entity_id), w)

    def seed_phase(self, entity_id: str, w: float | None) -> None:
        """The hub reads the phase state directly at publish time (hub.py:773-792).

        The rebuild seed does not touch the phase entities because the live
        path never holds them: it reads ``hass.states`` at every publish. The
        mirror holds the latest value, so it seeds the latch from the same
        state before it replays rows.
        """
        if str(entity_id) in self.phase_latest:
            self.phase_latest[str(entity_id)] = w

    def seed_profile(
        self,
        entity_id: str,
        median_s: float | None,
        p90_s: float | None,
        mode: str | None,
    ) -> None:
        """The hub restores a profiler from the profile store (hub.py:451-464).

        On a rebuild the live hub creates each ``IntervalProfiler`` and, when
        the ``powerguesser.profile`` store holds an entry for that entity,
        restores it through ``IntervalProfiler.restore``: a median below 0.5 s
        is dropped and only the mode kept, and a ``re_reporting`` mode puts the
        shared detector on trial (D-24 as amended: three unchanged samples
        confirm it, a silence longer than the timeout that ends in a new value
        clears it). The mirror starts empty, so the script seeds the same three
        fields from the same store before it replays; without it the mirror's
        learned median and mode can differ from the restored live ones and its
        staleness gate closes on a source the live hub keeps fresh.
        """
        profiler = self.profilers.get(str(entity_id))
        if profiler is None:
            return
        if not isinstance(median_s, (int, float)) or not math.isfinite(float(median_s)):
            return
        if float(median_s) <= 0.0:
            return
        profiler.restore(float(median_s), p90_s, mode)
        if not profiler.detector.re_reporting:
            self._profile_seeded.add(str(entity_id))

    # -- the publish ------------------------------------------------------

    def phase_values(self) -> tuple[float, float, float] | None:
        """The three phase powers at publish time (hub.py:772-792)."""
        if not self.phase_ids:
            return None
        values: list[float] = []
        for eid in self.phase_ids:
            watts = self.phase_latest.get(eid)
            if watts is None:
                return None
            values.append(-watts if self.phase_invert else watts)
        return (values[0], values[1], values[2])

    def publish(self, ts: float) -> None:
        """Publish from the aligner status (hub.py:795-847)."""
        status = self.aligner.status(ts)
        emit_ts = status.emit_ts or float(ts)
        # hub.py:799-809. Without a gross value there is no sample the plugs
        # could belong to, so they are read at the publish (26.2 D-16).
        plugs = self.builder.values_at(float(ts) if status.blocking else emit_ts)
        snapshot = compute_snapshot(
            self.model,
            status.values,
            {eid: plugs.get(eid) for eid in sorted(self.plug_ids)},
            emit_ts,
            accumulator=self.over_attribution,
            align_status=status,
        )
        # The detector input takes its plug sum from the shared residual builder;
        # the displayed snapshot stays as computed. Under "hold" the emission
        # can be held and is pushed later, when the builder releases it.
        signed = snapshot.signed_residual_w
        if signed is None:
            self.push_and_drain(emit_ts, None, self.phase_values())
            return
        sample = self.builder.on_gross_emit(
            emit_ts, on_change=status.on_change_sources
        )
        if sample is None:
            self._pending_publish = snapshot
            return
        self.push_and_drain(
            sample.ts, self._detector_value(snapshot, sample), self.phase_values()
        )
        self._drain_released(emit_ts)

    def _detector_value(self, snapshot: Any, sample: Any) -> float | None:
        """The signed residual for one emitted sample (builder plug sum)."""
        if snapshot.signed_residual_w is None or snapshot.gross_w is None:
            return snapshot.signed_residual_w
        return snapshot.gross_w - sample.metered_w

    def _drain_released(self, now: float) -> None:
        """Push any emission the builder has released (hold rule)."""
        for sample in self.builder.poll(now):
            if self._pending_publish is None:
                continue
            snapshot = self._pending_publish
            self._pending_publish = None
            self.push_and_drain(
                sample.ts,
                self._detector_value(snapshot, sample),
                self.phase_values(),
            )

    # -- the drain --------------------------------------------------------

    def push_and_drain(
        self, now: float, value: float | None, phases: tuple | None
    ) -> None:
        """Push one row, drain due grid points and step the detector."""
        stamp = float(now)
        self.last_push = (stamp, value, phases)
        self.resampler.push(stamp, value, phases)
        for point in self.resampler.drain(stamp):
            self._step(point)

    def drain_keeping_stamp(self, now: float) -> None:
        """Push the last row again as it is and drain the points due by ``now``.

        ``devices.DeviceRuntime.on_tick`` with ``keep_stamp`` (26.2 D-19).
        """
        assert self.last_push is not None
        self.resampler.push(*self.last_push)
        for point in self.resampler.drain(float(now)):
            self._step(point)

    def _apply_schedule(self, grid_ts: float) -> None:
        while self._schedule and grid_ts >= self._schedule[0][0]:
            _since, model_set = self._schedule.pop(0)
            self._model_set = model_set
            self.detector.set_models(model_set.models)

    def _edge_ts_of(self, key: str) -> float | None:
        devices = self.detector.state().get("devices") or {}
        entry = devices.get(key)
        if not isinstance(entry, Mapping):
            return None
        stamp = entry.get("edge_ts")
        return float(stamp) if stamp is not None else None

    def _step(self, point: GridPoint) -> None:
        self._apply_schedule(point.grid_ts)
        was_on = frozenset(self._open_edge)
        result = self.detector.step(point.grid_ts, point.value, point.phases)
        closed = tuple(self.detector.drain_closed())
        # Drained and dropped: the scoring never reads verified episodes.
        self.detector.drain_episodes()
        edge_ts: dict[str, float] = {}
        for key in result.on:
            if key not in was_on and key not in self._open_edge:
                found = self._edge_ts_of(key)
                if found is not None:
                    self._open_edge[key] = found
            if key in self._open_edge:
                edge_ts[key] = self._open_edge[key]
        for key in [k for k in self._open_edge if k not in result.on]:
            del self._open_edge[key]
        self.steps.append(
            StepRecord(
                grid_ts=float(point.grid_ts),
                value=float(point.value),
                phases=point.phases,
                result=result,
                closed=closed,
                on_edge_ts=edge_ts,
            )
        )


def replay_rows(
    chain: LiveChain,
    rows: Iterable[tuple[float, str, float | None]],
    *,
    tick_s: float = TICK_INTERVAL_S,
) -> LiveChain:
    """Feed buffered rows in order of time and channel id, ticking every 10 s.

    ``rows`` yields ``(ts_s, entity_id, w)`` sorted by time and, within one
    time, by channel id (the buffer's primary key order). A row whose value
    equals the previous row of the same entity counts as a re-report
    (RESEARCH Q1: the buffer carries no such mark).
    """
    step = float(tick_s)
    previous: dict[str, float | None] = {}
    next_tick: float | None = None
    last_ts: float | None = None
    for ts, entity_id, w in rows:
        stamp = float(ts)
        eid = str(entity_id)
        if next_tick is None:
            next_tick = stamp + step
        else:
            while next_tick < stamp:
                chain.on_tick(next_tick)
                next_tick += step
        before = previous.get(eid, NO_PREVIOUS)
        previous[eid] = w
        last_ts = stamp
        chain.on_row(stamp, eid, w, row_is_re_report(before, w))
    if next_tick is not None and last_ts is not None:
        while next_tick <= last_ts:
            chain.on_tick(next_tick)
            next_tick += step
    if last_ts is not None:
        # A publish still waiting after the last row runs out, as its timer would.
        chain.release_due(last_ts + BURST_GAP_S + BURST_MAX_S)
    return chain
