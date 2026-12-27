"""PowerGuesser coordinator and runtime hub."""

import asyncio
from collections.abc import Callable, Mapping
import dataclasses
from datetime import datetime
import functools
import logging
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfPower,
)
from homeassistant.core import (
    Event,
    EventStateChangedData,
    HassJob,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_state_report_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import PowerConverter

from . import settings
from .bootstrap import BootstrapRunner, load_stored_report
from .buffer_writer import BufferWriter
from .const import (
    BOOTSTRAP_START_TIMEOUT_S,
    CONF_INVERT_PHASES,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    DOMAIN,
    PHASE_OPTION_ROLES,
    PROFILE_SAVE_DELAY_S,
    PROFILE_STORE_KEY,
    PROFILE_STORE_VERSION,
    SIGNAL_PROFILE_SOURCES,
    STRUCTURAL_GRACE_S,
    TICK_INTERVAL,
)
from .energy_prefs import (
    async_get_prefs,
    collect_registry_facts,
    device_consumption_power_entities,
)
from .engine.buffer import (
    ChannelSpec,
    KIND_GROSS,
    KIND_METERED,
    KIND_PHASE,
    KIND_SESSION,
    ROLE_SESSION,
    channel_specs_from_model,
)
from .engine.compute import OverAttribution, compute_snapshot
from .engine.intervals import (
    MIN_DELTAS,
    IntervalProfiler,
    ProfileSnapshot,
    ProfileSource,
    SourceProfile,
    effective_interval,
    gate,
    meter_measured,
)
from .engine.model import Problem, Role, Severity, Snapshot, SourceModel
from .engine.prefs import build_source_model
from .engine.residual import ResidualBuilder
from .engine.selfcheck import SignSelfCheck, evaluate_plausibility
from .engine.settle import (
    HELD_BAND_W,
    LIVE_PUBLISH_RULE,
    METER_ROLES,
    STALE_AFTER_S,
    ReReportDetector,
    SettleAligner,
)
from .issues import IssueReconciler
from .review_store import (
    SESSION_END_DATE,
    SESSION_END_PLUG_METERED,
    resolve_session_target,
)


_LOGGER = logging.getLogger(__name__)


def parse_watts(state: State | None) -> float | None:
    """Parse and convert an entity state to watts, or None if invalid."""
    if state is None:
        return None
    if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        val = float(state.state)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(val):
        return None
    unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    if unit not in PowerConverter.VALID_UNITS:
        return None
    try:
        return float(PowerConverter.convert(val, unit, UnitOfPower.WATT))
    except Exception:
        return None


class PowerGuesserHub:
    """Central manager for event tracking, calculation, and sensor updates."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        writer: BufferWriter,
    ) -> None:
        """Initialize the hub."""
        self.hass = hass
        self.entry = entry
        self.writer = writer
        self.modes: dict[str, ReReportDetector] = {}
        self.profilers: dict[str, IntervalProfiler] = {}
        self.profile_sources: dict[str, ProfileSource] = {}
        self._entity_channels: dict[str, tuple[int, ...]] = {}
        self._channel_entities: dict[int, str] = {}
        self.coordinator = DataUpdateCoordinator[Snapshot](
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=None,
        )
        self.profile_coordinator = DataUpdateCoordinator[ProfileSnapshot](
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_profile",
            update_interval=None,
        )
        self.bootstrap_coordinator = DataUpdateCoordinator[dict[str, Any]](
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_bootstrap",
            update_interval=None,
        )
        self.bootstrap_coordinator.data = {"status": None}
        self.bootstrap_task: asyncio.Task[None] | None = None
        self._stored_bootstrap_report: dict[str, Any] = {}
        self._bootstrap_gate = asyncio.Event()
        self._unsub_bootstrap_timer: Callable[[], None] | None = None
        self._last_profile_publish_key: Any = None
        self.reconciler = IssueReconciler(hass, entry)
        self._profile_store = Store[dict[str, Any]](
            hass, PROFILE_STORE_VERSION, PROFILE_STORE_KEY
        )
        self._stored_profiles: dict[str, Any] = {}
        # The effective sample interval in use, in whole seconds; None while assumed or
        # while no meter is measured yet. Kept over a restart, so a small shift does
        # not rebuild the detector (26.2 D-13).
        self._present_interval_s: int | None = None
        self.model: SourceModel = SourceModel()
        self.aligner: SettleAligner = SettleAligner({})
        self.over_attribution = OverAttribution()
        self.self_check = SignSelfCheck()
        self._cached_active_checks: frozenset[str] = frozenset()
        self._metered_values: dict[str, float | None] = {}
        # One residual builder for the detector input and the displayed snapshot
        # (DET-08, D-03): the live rule "emit" counts a NULL plug row as 0 W at
        # once (no metered hold: compute_snapshot parity, 26-07 regression fix),
        # and under the publish rule it reads the plugs as of the sample's time
        # stamp (26.2 D-16).
        self._residual_builder = ResidualBuilder(
            "emit", hold_ms=0, publish_rule=LIVE_PUBLISH_RULE
        )
        # Active plug sessions (Plan 06-06): the plug value per session plug
        # entity, and the subset whose target is a candidate and is therefore
        # subtracted live by the builder like a metered plug (D-25).
        self._session_values: dict[str, float | None] = {}
        self._session_metered_plugs: set[str] = set()
        # Earliest planned end date across the active sessions, cached at every
        # rebuild and checked on the hub's existing tick (D-11); the task slot
        # keeps the ending single-flight.
        self._session_planned_end_ts: str | None = None
        self._session_end_task: asyncio.Task[None] | None = None

        self._unsub_trackers: list[Callable[[], None]] = []
        self._unsub_at_started: Callable[[], None] | None = None
        self._unsub_grace: Callable[[], None] | None = None
        self._unsub_er: Callable[[], None] | None = None
        self._unsub_tick: Callable[[], None] | None = None
        # The one-shot timer that publishes after the quiet time (26.2 D-04), the
        # deadline it is armed for, and a tick that fell while a publish waited.
        self._unsub_settle: Callable[[], None] | None = None
        self._settle_at: float = 0.0
        self._tick_deferred: bool = False
        self._last_available: bool | None = None
        self._structural_ready: bool = False

        self._rebuild_running: bool = False
        self._rebuild_pending: bool = False
        self._stopped: bool = False
        self._setup_done: bool = False

    async def async_start(self) -> None:
        """Load preferences, build model, start trackers, and initialize timers."""
        self._structural_ready = False

        @callback
        def _start_grace_timer(_hass: HomeAssistant) -> None:
            self._unsub_grace = async_call_later(
                self.hass, STRUCTURAL_GRACE_S, self._on_structural_grace_expired
            )

        self._unsub_at_started = async_at_started(self.hass, _start_grace_timer)

        @callback
        def _on_er_updated(event: Event) -> None:
            entity_id = event.data.get("entity_id")
            old_entity_id = event.data.get("old_entity_id")
            if old_entity_id and old_entity_id in self._entity_channels and entity_id:
                self.hass.async_create_task(
                    self._async_follow_rename(old_entity_id, entity_id)
                )
                return
            phase_opts = settings.options_view(self.entry)
            phase_eids = {
                phase_opts[k]
                for k in PHASE_OPTION_ROLES
                if k in phase_opts and phase_opts[k]
            }
            refs = set(self.model.referenced_entity_ids) | phase_eids
            if entity_id in refs or old_entity_id in refs:
                self.async_request_rebuild()

        self._unsub_er = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, _on_er_updated
        )
        self._unsub_tick = async_track_time_interval(
            self.hass, self._on_tick, TICK_INTERVAL
        )

        self._stored_profiles = {}
        self._present_interval_s = None
        stored = await self._profile_store.async_load()
        if isinstance(stored, dict) and isinstance(stored.get("sources"), dict):
            self._stored_profiles = stored["sources"]
            # A stored number decides the detection grid: only a finite one of at least 1.
            in_use_s = stored.get("effective_s")
            if type(in_use_s) in (int, float) and 1 <= in_use_s < math.inf:
                self._present_interval_s = round(in_use_s)

        # Awaited before the bootstrap task exists, so its first waiting publish has the report
        self._stored_bootstrap_report = await self.hass.async_add_executor_job(
            load_stored_report, self.writer.db
        )

        await self.async_rebuild()


    @callback
    def _on_structural_grace_expired(self, _now: Any) -> None:
        """Flip structural readiness flag and update Repairs issues after grace period."""
        self._structural_ready = True
        self._reconcile_issues()

    @callback
    def async_request_rebuild(self) -> None:
        """Request a model and tracker rebuild scheduled on the event loop, coalescing bursts."""
        if self._rebuild_running:
            self._rebuild_pending = True
            return
        self.hass.async_create_task(self._run_rebuild())

    async def _run_rebuild(self) -> None:
        """Run the rebuild task and process any pending requests."""
        self._rebuild_running = True
        try:
            await self.async_rebuild()
            while self._rebuild_pending:
                self._rebuild_pending = False
                await self.async_rebuild()
        finally:
            self._rebuild_running = False

    async def async_rebuild(self) -> None:
        """Re-read Energy dashboard preferences, rebuild engine model, and restart tracking."""
        self._clear_trackers()

        prefs = await async_get_prefs(self.hass)
        facts = collect_registry_facts(self.hass, prefs)
        self.model = build_source_model(prefs, facts=facts)

        self.self_check.reset()
        self._cached_active_checks = frozenset()
        self._reconcile_issues()


        # Configuration faults never raise setup errors; gross/remainder go unavailable while entry stays loaded
        if self.model.fatal:
            _LOGGER.warning(
                "PowerGuesser configuration is fatal; sensors marked unavailable"
            )
            now_ms = round(dt_util.utcnow().timestamp() * 1000)
            self.writer.set_active((), now_ms)
            self.coordinator.async_set_updated_data(
                Snapshot(
                    available=False,
                    gross_w=None,
                    remainder_w=None,
                    signed_residual_w=None,
                    metered_w=0.0,
                    metered_unavailable=(),
                    over_attribution_wh=self.over_attribution.total_wh,
                    clipped=False,
                    ts=dt_util.utcnow().timestamp(),
                )
            )
            self._republish_profiles()
            return

        specs, layout = channel_specs_from_model(self.model)

        gross_or_metered = set(self.model.gross_entity_ids) | set(self.model.metered_entity_ids)
        phase_specs: list[ChannelSpec] = []
        phase_eids: list[str] = []
        phase_opts = settings.options_view(self.entry)
        for opt_key, role in PHASE_OPTION_ROLES.items():
            eid = phase_opts.get(opt_key)
            if not eid:
                continue
            if eid in gross_or_metered:
                _LOGGER.warning(
                    "Phase entity %s is already configured as a gross or metered entity; skipping phase mapping",
                    eid,
                )
                continue
            phase_specs.append(ChannelSpec(eid, role, KIND_PHASE))
            phase_eids.append(eid)

        specs.extend(phase_specs)

        # Active plug sessions (Plan 06-06, D-09/D-10/D-25): one session channel
        # per plug entity, the plug tracked and recorded on it, and — for a
        # candidate target only — the plug value given to the residual builder
        # so the remainder drops by it exactly once. A device target is
        # recorded but not subtracted live, so the device's own sensor and drift
        # evidence keep running.
        session_specs: list[ChannelSpec] = []
        session_plugs: list[str] = []
        session_planned_ends: list[str] = []
        self._session_values = {}
        self._session_metered_plugs = set()
        review = self._learning_review()
        if review is not None:
            # D-10/T-06-15: a later Energy dashboard edit can turn an active
            # session's plug into a metered device or a gross source. Subtracting
            # it live as a session plug AND as metered would double-count it, so
            # the session ends here (reason plug_metered) and the plug is
            # subtracted once, as metered, by the specs below.
            now_metered_or_source = (
                set(self.model.gross_entity_ids)
                | set(self.model.referenced_entity_ids)
                | set(phase_eids)
                | set(device_consumption_power_entities(prefs, facts))
            )
            for session in review.active_sessions(dt_util.utcnow()):
                plug = str(session.get("plug_entity_id") or "")
                if not plug or plug not in now_metered_or_source:
                    continue
                await review.async_end_session(
                    session.get("session_id"), SESSION_END_PLUG_METERED
                )
                _LOGGER.info(
                    "Plug session %s on %s ended with reason plug_metered: the "
                    "plug is now an Energy dashboard source or metered device",
                    session.get("session_id"),
                    plug,
                )

            decisions = review.decisions
            for session in review.active_sessions(dt_util.utcnow()):
                plug = str(session.get("plug_entity_id") or "")
                if (
                    not plug
                    or plug in gross_or_metered
                    or plug in phase_eids
                    or plug in self._session_values
                ):
                    continue
                resolved = resolve_session_target(
                    session, decisions, self._device_lookup
                )
                if resolved is None:
                    continue
                planned = session.get("planned_end_ts")
                if isinstance(planned, str):
                    session_planned_ends.append(planned)
                session_specs.append(ChannelSpec(plug, ROLE_SESSION, KIND_SESSION))
                session_plugs.append(plug)
                if resolved[0] == "candidate":
                    self._session_metered_plugs.add(plug)

        self._session_planned_end_ts = (
            min(session_planned_ends) if session_planned_ends else None
        )

        specs.extend(session_specs)

        phase_invert = bool(settings.option(self.entry, CONF_INVERT_PHASES, False))
        id_map = await self.hass.async_add_executor_job(
            functools.partial(
                self.writer.db.ensure_channels,
                specs,
                layout,
                phase_invert=phase_invert,
            )
        )
        entity_channels: dict[str, list[int]] = {}
        channel_entities: dict[int, str] = {}
        gross_channels: set[int] = set()
        metered_channels: set[int] = set()
        session_channels: set[int] = set()
        solar_channels: set[int] = set()
        held_band_w: dict[int, float] = {}
        for spec in specs:
            key = (spec.entity_id, spec.role)
            if key in id_map:
                ch_id = id_map[key]
                entity_channels.setdefault(spec.entity_id, []).append(ch_id)
                channel_entities[ch_id] = spec.entity_id
                if spec.kind == KIND_GROSS:
                    gross_channels.add(ch_id)
                elif spec.kind == KIND_METERED:
                    metered_channels.add(ch_id)
                elif spec.kind == KIND_SESSION:
                    session_channels.add(ch_id)
                if spec.role == Role.SOLAR:
                    solar_channels.add(ch_id)
                if spec.role in HELD_BAND_W:
                    held_band_w[ch_id] = HELD_BAND_W[spec.role]

        self._entity_channels = {e: tuple(ch_ids) for e, ch_ids in entity_channels.items()}
        self._channel_entities = channel_entities

        now_ms = round(dt_util.utcnow().timestamp() * 1000)
        newly = self.writer.set_active(channel_entities.keys(), now_ms)
        # Session channels are held like metered ones: no age limit, never
        # stale-marked. The assignment replaces the set every rebuild, so an
        # ended session leaves held_channels here (Plan 06-06 retention contract).
        self.writer.held_channels = frozenset(metered_channels | session_channels)
        # Solar channels get no NULL gap marker on an overflow (window.py leaves
        # them out of its gap scan). A union, never a replacement: a channel id
        # keeps its role for good (channels rows are never deleted), so a solar
        # channel removed from the Energy preferences still writes no marker.
        self.writer.gap_exempt_channels = self.writer.gap_exempt_channels | frozenset(
            solar_channels
        )
        # The aligner holds a solar or battery source silent within its band instead
        # of timing it out, so its channel gets no stale marker (D1 parity; F2 adds
        # battery; 26.2 D-12 gives it 5 W).
        self.writer.held_band_w = held_band_w
        self.writer.re_reporting = lambda ch: (
            self.modes[self._channel_entities[ch]].re_reporting
            if ch in self._channel_entities and self._channel_entities[ch] in self.modes
            else False
        )
        self.writer.stale_after_ms = lambda ch: (
            round(self.profilers[self._channel_entities[ch]].stale_after_s() * 1000)
            if ch in self._channel_entities and self._channel_entities[ch] in self.profilers
            else 90_000
        )
        # The settle aligner's F1 rule (P2 D-15 as amended on 2026-12-21): a gross
        # source with no published median is held, not timed out, so its channel gets
        # no stale marker either; the same test as the aligner's profiled_interval.
        self.writer.unmeasured_gross = lambda ch: (
            ch in gross_channels
            and ch in self._channel_entities
            and self._profiled_interval_s(self._channel_entities[ch]) is None
        )

        all_tracked = (
            set(self.model.gross_entity_ids)
            | set(self.model.metered_entity_ids)
            | set(phase_eids)
        )
        for eid in all_tracked:
            if eid not in self.modes:
                self.modes[eid] = ReReportDetector()
            if eid not in self.profilers:
                profiler = IntervalProfiler(self.modes[eid])
                if eid in self._stored_profiles:
                    entry_data = self._stored_profiles[eid]
                    if isinstance(entry_data, dict):
                        try:
                            profiler.restore(
                                entry_data.get("median_s"),
                                entry_data.get("p90_s"),
                                entry_data.get("mode"),
                            )
                        except Exception:
                            pass
                self.profilers[eid] = profiler
        self.modes = {eid: d for eid, d in self.modes.items() if eid in all_tracked}
        self.profilers = {eid: p for eid, p in self.profilers.items() if eid in all_tracked}

        profile_sources: dict[str, ProfileSource] = {}
        for ch in self.model.gross_channels:
            for eid in ch.entity_ids:
                state = self.hass.states.get(eid)
                label = state.name if state and state.name else eid
                profile_sources[eid] = ProfileSource(
                    entity_id=eid,
                    role=ch.role.value if hasattr(ch.role, "value") else str(ch.role),
                    label=label,
                )
        for eid in self.model.metered_entity_ids:
            state = self.hass.states.get(eid)
            label = state.name if state and state.name else eid
            profile_sources[eid] = ProfileSource(
                entity_id=eid,
                role="metered",
                label=label,
            )
        for spec in phase_specs:
            eid = spec.entity_id
            state = self.hass.states.get(eid)
            label = state.name if state and state.name else eid
            profile_sources[eid] = ProfileSource(
                entity_id=eid,
                role=spec.role,
                label=label,
            )
        self.profile_sources = profile_sources

        role_map = {
            entity_id: channel.role
            for channel in self.model.gross_channels
            for entity_id in channel.entity_ids
        }
        self.aligner = SettleAligner(
            role_map,
            detectors=self.modes,
            stale_after=self._stale_after_s,
            profiled_interval=self._profiled_interval_s,
            settle_wait=self._settle_wait_s,
            publish_rule=LIVE_PUBLISH_RULE,
            meter_wait=self._meter_wait_s,
            regular=self._gaps_regular,
        )
        self._metered_values = {e: None for e in self.model.metered_entity_ids}

        tracked = (
            set(self.model.gross_entity_ids)
            | set(self.model.metered_entity_ids)
            | set(phase_eids)
            | set(session_plugs)
        )
        if tracked:
            tracked_list = list(tracked)
            self._unsub_trackers.append(
                async_track_state_change_event(
                    self.hass, tracked_list, self._on_state_changed
                )
            )
            self._unsub_trackers.append(
                async_track_state_report_event(
                    self.hass, tracked_list, self._on_state_reported
                )
            )

        # Seed metered entities
        for entity_id in self.model.metered_entity_ids:
            state = self.hass.states.get(entity_id)
            self._metered_values[entity_id] = parse_watts(state)

        # Seed session plugs (Plan 06-06): an unavailable plug stays None so
        # compute_snapshot reports it in metered_unavailable, never 0 W.
        for plug in session_plugs:
            self._session_values[plug] = parse_watts(self.hass.states.get(plug))

        # Seed gross entities
        now_ts = dt_util.utcnow().timestamp()
        self._residual_builder = ResidualBuilder(
            "emit",
            hold_ms=0,
            roles={
                eid: channel.role
                for channel in self.model.gross_channels
                for eid in channel.entity_ids
            },
            publish_rule=LIVE_PUBLISH_RULE,
        )
        for entity_id in self.model.metered_entity_ids:
            self._residual_builder.seed_plug(entity_id, self._metered_values.get(entity_id))
        for plug in self._session_metered_plugs:
            self._residual_builder.seed_plug(plug, self._session_values.get(plug))
        for entity_id in self.model.gross_entity_ids:
            state = self.hass.states.get(entity_id)
            ts = state.last_reported_timestamp if state else now_ts
            self._handle_gross_sample(entity_id, state, ts, reported=False, seed=True)
        # The seeded set has no quiet time to wait for.
        if self.aligner.release_pending():
            self._publish_current_state(now_ts)
        self._arm_settle_timer()

        # Seed newly activated channels in the buffer
        for ch in newly:
            if ch in self._channel_entities:
                entity_id = self._channel_entities[ch]
                state = self.hass.states.get(entity_id)
                if state is not None:
                    seed_ts = max(state.last_reported_timestamp, (now_ms + 1) / 1000)
                    self.writer.record(ch, parse_watts(state), seed_ts)

        self._republish_profiles()
        async_dispatcher_send(
            self.hass, f"{SIGNAL_PROFILE_SOURCES}_{self.entry.entry_id}"
        )
        if self._setup_done:
            self.async_schedule_bootstrap()

    def _reconcile_issues(self, active_checks: frozenset[str] | None = None) -> None:
        """Apply current diagnostic problems to the Repairs issue reconciler."""
        if self._structural_ready:
            problems_to_apply = list(self.model.problems)
        else:
            problems_to_apply = [p for p in self.model.problems if not p.structural]

        if active_checks is not None:
            self._cached_active_checks = active_checks

        for check in self._cached_active_checks:
            problems_to_apply.append(
                Problem(
                    issue_id=f"implausible_{check}",
                    kind=f"implausible_{check}",
                    severity=Severity.WARNING,
                    translation_key=f"implausible_{check}",
                    placeholders={},
                )
            )

        self.reconciler.apply(problems_to_apply)


    def _learning_review(self) -> Any:
        """Return the review store once learning exists (None before, Plan 06-06)."""
        learning = getattr(self, "learning", None)
        return getattr(learning, "review", None) if learning is not None else None

    def _device_lookup(self, device_uuid: str) -> dict[str, Any] | None:
        """Return the device record for a uuid, for session target resolution."""
        devices = getattr(self, "devices", None)
        return devices.record(device_uuid) if devices is not None else None

    @callback
    def _check_session_end_dates(self) -> None:
        """End the sessions whose planned end date has passed, on the existing tick."""
        due = self._session_planned_end_ts
        if due is None or self._session_end_task is not None:
            return
        parsed = dt_util.parse_datetime(due)
        if parsed is None or parsed > dt_util.utcnow():
            return
        self._session_end_task = self.hass.async_create_task(
            self._async_end_due_sessions()
        )

    async def _async_end_due_sessions(self) -> None:
        """Close every session whose end date passed and request one rebuild (D-11)."""
        try:
            review = self._learning_review()
            if review is None:
                return
            now = dt_util.utcnow()
            ended = 0
            for session in review.sessions:
                if session.get("end_ts") is not None:
                    continue
                planned = session.get("planned_end_ts")
                if not isinstance(planned, str):
                    continue
                parsed = dt_util.parse_datetime(planned)
                if parsed is None or parsed > now:
                    continue
                await review.async_end_session(session["session_id"], SESSION_END_DATE)
                _LOGGER.info(
                    "Plug session %s on %s ended on its end date",
                    session.get("session_id"),
                    session.get("plug_entity_id"),
                )
                ended += 1
            if ended:
                self.async_request_rebuild()
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Ending due plug sessions failed")
        finally:
            self._session_end_task = None

    def _clear_trackers(self) -> None:
        """Cancel tracked state listeners and a pending publish."""
        self._cancel_settle_timer()
        self._tick_deferred = False
        for unsub in self._unsub_trackers:
            unsub()
        self._unsub_trackers.clear()

    @callback
    def _check_bootstrap_gate(self) -> None:
        """Release bootstrap gate if all current gross profilers have >= MIN_DELTAS."""
        if self._bootstrap_gate.is_set():
            return
        gross_eids = self.model.gross_entity_ids
        if not gross_eids:
            return
        if all(
            eid in self.profilers and self.profilers[eid].delta_count >= MIN_DELTAS
            for eid in gross_eids
        ):
            _LOGGER.info(
                "Bootstrap start gate released: all gross profilers reached %d deltas",
                MIN_DELTAS,
            )
            if self._unsub_bootstrap_timer is not None:
                self._unsub_bootstrap_timer()
                self._unsub_bootstrap_timer = None
            self._bootstrap_gate.set()

    @callback
    def async_schedule_bootstrap(self) -> None:
        """Schedule the recorder bootstrap background task if not already running."""
        if self._stopped:
            return
        self._setup_done = True
        if self._unsub_bootstrap_timer is None and not self._bootstrap_gate.is_set():
            @callback
            def _on_bootstrap_timeout(_now: Any) -> None:
                self._unsub_bootstrap_timer = None
                if not self._bootstrap_gate.is_set():
                    _LOGGER.info(
                        "Bootstrap start gate released after %d s timeout",
                        BOOTSTRAP_START_TIMEOUT_S,
                    )
                    self._bootstrap_gate.set()

            self._unsub_bootstrap_timer = async_call_later(
                self.hass,
                BOOTSTRAP_START_TIMEOUT_S,
                _on_bootstrap_timeout,
            )

        if self.bootstrap_task is None or self.bootstrap_task.done():
            self.bootstrap_task = self.entry.async_create_background_task(
                self.hass,
                BootstrapRunner(self.hass, self).async_run(),
                "powerguesser_bootstrap",
            )

    async def async_stop(self) -> None:
        """Unsubscribe all event listeners and clear active Repairs issues."""
        self._stopped = True
        self._clear_trackers()
        if self.bootstrap_task is not None and not self.bootstrap_task.done():
            self.bootstrap_task.cancel()
        if self._unsub_bootstrap_timer is not None:
            self._unsub_bootstrap_timer()
            self._unsub_bootstrap_timer = None
        if self._unsub_tick is not None:
            self._unsub_tick()
            self._unsub_tick = None
        if self._unsub_grace is not None:
            self._unsub_grace()
            self._unsub_grace = None
        if self._unsub_at_started is not None:
            self._unsub_at_started()
            self._unsub_at_started = None
        if self._unsub_er is not None:
            self._unsub_er()
            self._unsub_er = None
        self.reconciler.clear()

    async def _async_follow_rename(
        self, old_entity_id: str, new_entity_id: str
    ) -> None:
        """Follow an entity registry rename in buffer and detectors before rebuilding."""
        if self._stopped or self.entry.state is not ConfigEntryState.LOADED:
            return
        await self.hass.async_add_executor_job(
            self.writer.db.rename_entity, old_entity_id, new_entity_id
        )
        if old_entity_id in self.modes:
            self.modes[new_entity_id] = self.modes.pop(old_entity_id)
        if old_entity_id in self.profilers:
            self.profilers[new_entity_id] = self.profilers.pop(old_entity_id)

        options = settings.options_view(self.entry)
        phase_keys = [
            k
            for k, v in options.items()
            if v == old_entity_id and k in PHASE_OPTION_ROLES
        ]
        if (
            phase_keys
            and not self._stopped
            and self.entry.state is ConfigEntryState.LOADED
        ):
            new_options = dict(options)
            for k in phase_keys:
                new_options[k] = new_entity_id
            self.hass.config_entries.async_update_entry(
                self.entry, options=new_options
            )
            return

        self.async_request_rebuild()

    @callback
    def _on_tick(self, _now: Any) -> None:
        """Periodic staleness and on-change evaluation tick."""
        now_ts = dt_util.utcnow().timestamp()
        # A publish that is due goes out first: else a tick just after its deadline
        # takes a silent source as failed and the settled value is never shown.
        self._release_due(now_ts)
        self._check_session_end_dates()
        self.writer.mark_stale(round(now_ts * 1000))
        self._tick_deferred = False
        if self.aligner.on_tick(now_ts):
            self._publish_current_state(now_ts)
            self._arm_settle_timer()
            return
        self._arm_settle_timer()
        if self.aligner.settling:
            # The detector gets no row now: an old value would be stamped later
            # than the sample that follows. The publish repeats its row (26.2).
            self._tick_deferred = True
            return
        # No aligner publish: still drain due detector grid points so energy
        # accrues and ON/OFF changes surface at grid cadence (Plan 04-04). While a
        # write waits for the meter, solar or battery, the row keeps its old time
        # stamp (26.2 D-19).
        self._drain_devices(now_ts, keep_stamp=self.aligner.awaits_meter)

    @callback
    def _drain_devices(self, now_ts: float, *, keep_stamp: bool = False) -> None:
        """Push the last row once more and drain the grid points due by now_ts."""
        devices = getattr(self, "devices", None)
        if devices is not None and self.coordinator.data is not None:
            updated = devices.on_tick(
                now_ts, self.coordinator.data, keep_stamp=keep_stamp
            )
            if updated is not None:
                self.coordinator.async_set_updated_data(updated)

    @callback
    def _phase_values(self) -> tuple[float, float, float] | None:
        """Read the three mapped phase powers, negated when configured.

        Returns None unless every mapped phase entity reports a numeric
        value. Only called from _publish_current_state (aligner publishes),
        so the 10 s tick path does no state lookups and the per-tick timing
        measures the detector alone.
        """
        invert = bool(settings.option(self.entry, CONF_INVERT_PHASES, False))
        phase_opts = settings.options_view(self.entry)
        vals: list[float] = []
        for key in (CONF_PHASE_L1, CONF_PHASE_L2, CONF_PHASE_L3):
            entity_id = phase_opts.get(key)
            if not entity_id:
                return None
            watts = parse_watts(self.hass.states.get(entity_id))
            if watts is None:
                return None
            vals.append(-watts if invert else watts)
        return (vals[0], vals[1], vals[2])

    @callback
    def _publish_current_state(self, ts: float) -> None:
        """Produce a snapshot from aligner status and publish to coordinator."""
        align_status = self.aligner.status(ts)
        emit_ts = align_status.emit_ts or ts
        # The builder holds the metered plugs and those of candidate sessions (a
        # device-target plug is recorded but never subtracted, D-25). Sensors,
        # plausibility check and detector see the values of the sample's time
        # stamp; without a gross value there is no sample, so the present ones.
        metered_values = self._residual_builder.values_at(
            ts if align_status.blocking else emit_ts
        )
        snapshot = compute_snapshot(
            self.model,
            align_status.values,
            metered_values,
            emit_ts,
            accumulator=self.over_attribution,
            align_status=align_status,
        )

        if snapshot.available and snapshot.gross_w is not None:
            failing = evaluate_plausibility(snapshot.gross_w, snapshot.metered_w)
            plausibility = "ok" if not failing else ",".join(failing)
            active_checks = self.self_check.observe(
                emit_ts,
                failing,
                gross_w=snapshot.gross_w,
                metered_w=snapshot.metered_w,
            )
            snapshot = dataclasses.replace(snapshot, plausibility=plausibility)
            self._reconcile_issues(active_checks=active_checks)

        # The detector input takes its plug sum from the shared residual builder
        # (rule "emit"), the same values as the displayed snapshot's.
        detector_snapshot = snapshot
        if snapshot.available and snapshot.gross_w is not None:
            sample = self._residual_builder.on_gross_emit(emit_ts)
            if sample is not None:
                detector_signed = snapshot.gross_w - sample.metered_w
                detector_snapshot = dataclasses.replace(
                    snapshot,
                    signed_residual_w=detector_signed,
                    remainder_w=max(0.0, detector_signed),
                    clipped=detector_signed < 0.0,
                )
        devices = getattr(self, "devices", None)
        if devices is not None:
            adjusted = devices.apply_snapshot(
                detector_snapshot, emit_ts, self._phase_values()
            )
            if snapshot.available and snapshot.signed_residual_w is not None:
                snapshot = dataclasses.replace(
                    adjusted,
                    signed_residual_w=snapshot.signed_residual_w,
                    remainder_w=max(
                        0.0, snapshot.signed_residual_w - adjusted.estimated_w
                    ),
                )
            else:
                snapshot = adjusted

        if self._last_available is not None and self._last_available != snapshot.available:

            if not snapshot.available:
                _LOGGER.info(
                    "PowerGuesser became unavailable due to blocking sources: %s",
                    list(align_status.blocking),
                )
            else:
                _LOGGER.info("PowerGuesser became available")
        self._last_available = snapshot.available
        self.coordinator.async_set_updated_data(snapshot)

    @callback
    def _arm_settle_timer(self) -> None:
        """Have the timer fire at the aligner's release deadline, or not at all.

        A timer armed for this or an earlier time stays: it arms itself again, so
        writes do not create timers. One armed for a later time is replaced.
        """
        deadline = self.aligner.release_deadline
        if deadline is None or self._stopped:
            self._cancel_settle_timer()
            return
        if self._unsub_settle is not None:
            if self._settle_at <= deadline:
                return
            self._cancel_settle_timer()
        self._settle_at = deadline
        self._unsub_settle = async_call_later(
            self.hass,
            max(0.0, deadline - dt_util.utcnow().timestamp()),
            HassJob(
                self._on_settle_deadline,
                "powerguesser settle",
                cancel_on_shutdown=True,
            ),
        )

    @callback
    def _cancel_settle_timer(self) -> None:
        """Cancel the settle timer, if one is armed."""
        if self._unsub_settle is not None:
            self._unsub_settle()
            self._unsub_settle = None

    @callback
    def _on_settle_deadline(self, fired: datetime) -> None:
        """Publish what is due and arm the timer for what is not."""
        self._unsub_settle = None
        self._release_due(fired.timestamp())
        self._arm_settle_timer()

    @callback
    def _release_due(self, now: float) -> None:
        """Publish what is due by now (LiveChain.release_due does the same).

        It runs before a write is taken and before a tick, so a late timer changes
        nothing in the order. A tick that was postponed is made up for with the row
        just published, stamped with the deadline. The publish is as of the
        deadline, so a late timer does not change the source ages.
        """
        while (
            deadline := self.aligner.release_deadline
        ) is not None and deadline <= now:
            if self.aligner.on_deadline(deadline):
                self._publish_current_state(deadline)
                if self._tick_deferred:
                    self._tick_deferred = False
                    self._drain_devices(deadline)

    def _meter_wait_s(self, entity_id: str) -> float | None:
        """Return how long a source is waited for after its last write, or None."""
        profiler = self.profilers.get(entity_id)
        return profiler.meter_wait_s() if profiler is not None else None

    def _gaps_regular(self, entity_id: str) -> bool:
        """Return False for an entity whose gaps are known to be irregular."""
        profiler = self.profilers.get(entity_id)
        return profiler.regular if profiler is not None else True

    def _stale_after_s(self, entity_id: str) -> float:
        """Return dynamic staleness timeout for an entity (D-15)."""
        if entity_id in self.profilers:
            return self.profilers[entity_id].stale_after_s()
        return STALE_AFTER_S

    def _settle_wait_s(self, entity_id: str) -> float | None:
        """Return the settle wait of an entity, or None (D-15 as amended on 2026-12-22)."""
        profiler = self.profilers.get(entity_id)
        return profiler.settle_wait_s() if profiler is not None else None

    def _profiled_interval_s(self, entity_id: str) -> float | None:
        """Return the published median sample interval of an entity, or None if not profiled yet."""
        profiler = self.profilers.get(entity_id)
        return profiler.median_s if profiler is not None else None

    def _build_profile_snapshot(self) -> ProfileSnapshot:
        """Construct the current ProfileSnapshot across all tracked sources."""
        sources = {
            eid: profiler.snapshot(eid)
            for eid, profiler in self.profilers.items()
        }
        eff_s, assumed = effective_interval(
            self._gross_profiles(sources),
            meter_ids=self._meter_ids(),
            current_s=self._present_interval_s,
        )
        enabled, disabled = gate(eff_s, assumed)
        return ProfileSnapshot(
            sources=sources,
            effective_s=eff_s,
            assumed=assumed,
            enabled=enabled,
            disabled=disabled,
        )

    def _gross_profiles(
        self, sources: Mapping[str, SourceProfile]
    ) -> list[SourceProfile]:
        """Return the profiles of the gross sources."""
        return [sources[eid] for eid in self.model.gross_entity_ids if eid in sources]

    def _meter_ids(self) -> set[str]:
        """Return the entities of the grid or home meter."""
        return {
            eid
            for channel in self.model.gross_channels
            if channel.role in METER_ROLES
            for eid in channel.entity_ids
        }

    @callback
    def _profile_store_data(self) -> dict[str, Any]:
        """Return serialized interval profile data for Store."""
        sources: dict[str, Any] = {}
        for eid, profiler in self.profilers.items():
            if profiler.median_s is not None:
                mode_str = (
                    profiler.mode.value
                    if hasattr(profiler.mode, "value")
                    else str(profiler.mode)
                )
                sources[eid] = {
                    "median_s": profiler.median_s,
                    "p90_s": profiler.p90_s,
                    "mode": mode_str,
                }
        data: dict[str, Any] = {"sources": sources}
        if self._present_interval_s is not None:
            data["effective_s"] = self._present_interval_s
        return data

    @callback
    def _republish_profiles(self) -> None:
        """Publish updated profiles to profile_coordinator when publish key changes."""
        snapshot = self._build_profile_snapshot()
        # A value another source set before any meter was measured is shown but not
        # kept, else the keep band would hold the meter to it (26.2 D-13).
        if snapshot.assumed:
            self._present_interval_s = None
        elif meter_measured(
            self._gross_profiles(snapshot.sources), meter_ids=self._meter_ids()
        ):
            self._present_interval_s = round(snapshot.effective_s)
        source_keys = tuple(
            (
                eid,
                prof.mode,
                round(prof.median_s) if prof.median_s is not None else None,
                prof.restored,
            )
            for eid, prof in sorted(snapshot.sources.items())
        )
        publish_key = (
            source_keys,
            round(snapshot.effective_s),
            snapshot.assumed,
            snapshot.enabled,
        )
        if publish_key != self._last_profile_publish_key:
            self._last_profile_publish_key = publish_key
            self.profile_coordinator.async_set_updated_data(snapshot)
            self._profile_store.async_delay_save(
                self._profile_store_data, PROFILE_SAVE_DELAY_S
            )

    @callback
    def _on_state_changed(self, event: Event[EventStateChangedData]) -> None:
        """Handle state change event for a tracked entity."""
        entity_id = event.data["entity_id"]
        new_state = event.data.get("new_state")
        ts = new_state.last_reported_timestamp if new_state else dt_util.utcnow().timestamp()
        self._release_due(ts)

        _LOGGER.debug("Tracked entity state changed: %s", entity_id)
        val = parse_watts(new_state)
        for ch in self._entity_channels.get(entity_id, ()):
            self.writer.record(ch, val, ts)

        if entity_id in self.profilers:
            self._observe_profile(entity_id, ts, val, reported=False)

        if entity_id in self.aligner.entity_roles:
            self._handle_gross_sample(entity_id, new_state, ts, reported=False)
        elif entity_id in self._metered_values:
            self._metered_values[entity_id] = val
            self._residual_builder.on_plug(ts, entity_id, val)
        elif entity_id in self._session_values:
            self._session_values[entity_id] = val
            if entity_id in self._session_metered_plugs:
                self._residual_builder.on_plug(ts, entity_id, val)

    @callback
    def _on_state_reported(self, event: Event[dict[str, Any]]) -> None:
        """Handle state report (unchanged re-report) event for a tracked entity."""
        entity_id = event.data["entity_id"]
        last_reported_dt = event.data.get("last_reported")
        ts = last_reported_dt.timestamp() if last_reported_dt else dt_util.utcnow().timestamp()
        self._release_due(ts)

        state = self.hass.states.get(entity_id)
        _LOGGER.debug("Tracked entity state reported: %s", entity_id)
        val = parse_watts(state)
        for ch in self._entity_channels.get(entity_id, ()):
            self.writer.record(ch, val, ts)

        if entity_id in self.profilers:
            self._observe_profile(entity_id, ts, val, reported=True)

        if entity_id in self.aligner.entity_roles:
            self._handle_gross_sample(entity_id, state, ts, reported=True)
        elif entity_id in self._metered_values:
            self._metered_values[entity_id] = val
            self._residual_builder.on_plug(ts, entity_id, val)
        elif entity_id in self._session_values:
            self._session_values[entity_id] = val
            if entity_id in self._session_metered_plugs:
                self._residual_builder.on_plug(ts, entity_id, val)

    @callback
    def _observe_profile(
        self, entity_id: str, ts: float, val: float | None, *, reported: bool
    ) -> None:
        """Feed one write to the profiler and its shared detector (D-24).

        The profiler is the first to pass a write to the detector, so a class change
        happens here; it is logged with the entity id only, never a value.
        """
        profiler = self.profilers[entity_id]
        was_re_reporting = profiler.detector.re_reporting
        if profiler.observe(ts, reported=reported, w=val):
            self._republish_profiles()
        if profiler.detector.re_reporting and not was_re_reporting:
            _LOGGER.info(
                "Tracked entity %s is now classified as a re-reporting source; will be marked stale when silent once its interval is measured",
                entity_id,
            )
        elif was_re_reporting and not profiler.detector.re_reporting:
            _LOGGER.info(
                "Tracked entity %s is no longer classified as a re-reporting source; its stored class was not confirmed and its last value is held when silent",
                entity_id,
            )
        self._check_bootstrap_gate()

    @callback
    def _handle_gross_sample(
        self,
        entity_id: str,
        state: State | None,
        ts: float,
        *,
        reported: bool,
        seed: bool = False,
    ) -> None:
        """Process a gross entity sample through the aligner and coordinator.

        The rebuild's seed arms no timer: the rebuild publishes when all are in.
        """
        val = parse_watts(state)
        settled = self.aligner.on_sample(entity_id, val, ts, reported=reported)
        if settled:
            self._publish_current_state(ts)
        if not seed:
            self._arm_settle_timer()

