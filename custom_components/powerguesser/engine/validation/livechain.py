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
``hub.PowerGuesserHub._rebuild seed``                   ``LiveChain.seed_gross``/``seed_plug``
``hub.PowerGuesserHub._rebuild profiler restore``       ``LiveChain.seed_profile``
======================================================  ===========================

**Both sides change together.** A change to any live function above needs the
same change here and a case in ``tests/ha/test_livechain_parity.py`` that goes
red when the mirror drifts; a rejection of the plug rule in particular moves
here and in ``LiveChain.metered_values`` in the same change (Phase 26 DET-08).

What the mirror leaves out, each with its reason:

* session plugs (``hub._session_metered_plugs``): the replay subtracts the
  latest value of every metered channel, which is what the live path does for
  a device's own plug;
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
from ..detect.online import ClosedEpisode, OnlineDetector, StepResult, compile_model
from ..detect.stream import GridPoint, GridResampler
from ..intervals import EventType, IntervalProfiler, gate
from ..learning.episodes import MIN_EDGE_W
from ..model import Role, SourceModel
from ..settle import ReReportDetector, SettleAligner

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
        try:
            thresholds.append(float(extraction.get("edge_threshold_w") or 0.0))
        except (TypeError, ValueError):
            pass
    threshold = max(MIN_EDGE_W, min(thresholds)) if thresholds else MIN_EDGE_W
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
    ) -> None:
        """Build the chain for one source model and a schedule of model sets.

        ``schedule`` is sorted by time; its first entry is active from the
        start, later entries replace the detection set when their time is
        reached (the live path rebuilds the detector then). Every entry must
        carry the same threshold: the mirror keeps one edge stream, so a
        changed threshold is refused instead of silently ignored.
        """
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
        )
        self._schedule: list[tuple[float, ModelSet]] = [
            (since, model_set) for since, model_set in entries[1:] if since is not None
        ]
        self._model_set = entries[0][1]

        self.plug_values: dict[str, float | None] = {eid: None for eid in self.plug_ids}
        self.phase_latest: dict[str, float | None] = {
            eid: None for eid in self.phase_ids
        }
        # Entities whose on_change mode the profile store states (hub.py:451-464):
        # the buffer carries no "reported again" mark, so the inferred one must
        # not override it. A stored re_reporting class is on trial instead and is
        # judged by the inferred repeats, as the hub judges it by its reports.
        self._profile_seeded: set[str] = set()
        self.last_push: tuple[float, float | None, tuple | None] | None = None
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
        repeated = bool(reported) and eid not in self._profile_seeded
        profiler = self.profilers.get(eid)
        if profiler is not None:
            profiler.observe(stamp, reported=repeated, w=w)
        if eid in self.roles:
            if self.aligner.on_sample(eid, w, stamp, reported=repeated):
                self.publish(stamp)
        elif eid in self.plug_ids:
            self.plug_values[eid] = w
        elif eid in self.phase_latest:
            self.phase_latest[eid] = w

    def on_tick(self, now: float) -> None:
        """The 10 s tick (hub.py:755-770)."""
        stamp = float(now)
        if self.aligner.on_tick(stamp):
            self.publish(stamp)
            return
        if self.last_push is not None:
            self.push_and_drain(stamp, self.last_push[1], self.last_push[2])

    # -- the rebuild seed -------------------------------------------------

    def seed_gross(self, entity_id: str, w: float | None, ts: float) -> None:
        """The hub's rebuild seed of one gross entity (hub.py:541-544).

        ``_handle_gross_sample``: the aligner takes the held state and publishes
        when it settles. The interval profiler is *not* observed here, exactly
        as in the live seed.
        """
        stamp = float(ts)
        if self.aligner.on_sample(str(entity_id), w, stamp, reported=False):
            self.publish(stamp)

    def seed_plug(self, entity_id: str, w: float | None) -> None:
        """The hub's rebuild seed of one metered entity (hub.py:530-532)."""
        if str(entity_id) in self.plug_values:
            self.plug_values[str(entity_id)] = w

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

    @property
    def metered_values(self) -> dict[str, float | None]:
        """The latest value of every metered channel (hub.py:799-809)."""
        return {eid: self.plug_values[eid] for eid in sorted(self.plug_ids)}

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
        snapshot = compute_snapshot(
            self.model,
            status.values,
            self.metered_values,
            emit_ts,
            accumulator=self.over_attribution,
            align_status=status,
        )
        self.push_and_drain(emit_ts, snapshot.signed_residual_w, self.phase_values())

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
    return chain
