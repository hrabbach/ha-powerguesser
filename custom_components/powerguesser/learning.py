"""Learning supervisor and worker subprocess orchestration for PowerGuesser."""

from collections.abc import Callable, Mapping, Sequence
import contextlib
import copy
import dataclasses
from dataclasses import dataclass
from datetime import datetime, time, timedelta
import json
import logging
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Coroutine, Literal
import uuid

import asyncio

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import (
    async_call_later,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
import homeassistant.util.dt as dt_util

from . import settings
from .consent import ConsentStore, consent_valid, format_origin
from .review_store import ReviewStore, normalise_name, resolve_session_target
from .const import (
    BUFFER_DIR,
    BUFFER_FILE,
    CANDIDATES_STORE_KEY,
    CANDIDATE_DECORATION_KEYS,
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_LLM_MODEL,
    CONF_LLM_PROBE,
    CONF_MAX_TOKENS,
    CONF_MONTH_COST_LIMIT,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SHARE_NAMES,
    CONF_TRUNCATION_GUARD,
    CONF_VALIDATE_AFTER_LEARNING,
    CONSENT_STORE_KEY,
    DEFAULT_MAX_TOKENS,
    DEFAULT_MONTH_INPUT_TOKENS,
    DEFAULT_MONTH_OUTPUT_TOKENS,
    DEFAULT_RUN_INPUT_TOKENS,
    DEFAULT_RUN_OUTPUT_TOKENS,
    DEFAULT_SCHEDULE,
    DEFAULT_SCHEDULE_TIME,
    DEFAULT_SCHEDULE_WEEKDAY,
    DEFAULT_VALIDATE_AFTER_LEARNING,
    DOMAIN,
    EVIDENCE_MAX_FAILURES,
    EVIDENCE_REFRESH_AGE,
    ISSUE_LEARNING_CAPPED,
    ISSUE_LEARNING_CONSENT,
    ISSUE_LLM_AUTH,
    LEARNING_DIR,
    LEARNING_STORE_KEY,
    LEARNING_STORES_VERSION,
    MAX_REFINE_ROUNDS,
    MAX_REPAIR_TURNS,
    MERGE_MARKER_STALE_HOURS,
    MIN_LEARNING_DAYS,
    PANEL_LINK_BUDGET,
    PANEL_LINK_LLM,
    PREPARE_DEBOUNCE_S,
    PREPARE_DIR,
    PREPARE_STARTUP_DELAY_S,
    REPAIR_OUTPUT_MAX_CHARS,
    REVIEW_STORE_KEY,
    SESSIONS_STORE_KEY,
    SESSIONS_STORE_VERSION,
    STAGE_TIMEOUT_S,
    USABLE_DAYS_REFRESH,
    VALIDATED_DAYS,
    WEEKDAYS,
)
from .engine.buffer import KIND_METERED, KIND_PHASE, KIND_SESSION, RETENTION_DAYS
from .engine.capture.constants import PREVIEW_ID_PREFIX
from .engine.coverage import MS_PER_DAY
from .engine.intervals import gate
from .engine.learning import prompts, proposal
from .engine.learning.artefact import SignatureArtefact, fingerprint_of
from .engine.learning.identity import similar_dismissed
from .engine.learning.tombstones import d07_tolerance_ms, same_run
from .engine.learning.budget import (
    BYTES_PER_TOKEN,
    CAP_ORDER,
    Caps,
    Usage,
    check_request,
    estimate_tokens,
    month_cap_reached,
    month_key,
    output_estimate,
    request_cost,
    truncation_suspected,
    update_ratio,
)
from .engine.learning.evidence import EVIDENCE_VERSION
from .engine.learning.examples import (
    EXAMPLE_MAX_COUNT,
    ExampleSelection,
    example_budget_bytes,
    select_examples,
)
from .engine.learning.prompts import payload_bytes
from .engine.learning.worker import SESSION_KEY_BASE, peak_memory_text
from .engine.llm_wire import extract_json, model_matches
from .engine.validation.constants import (
    MIN_USABLE_DAYS,
    SHADOW_HOLDOUT_DAYS,
    SHADOW_SCHEMA_VERSION,
)
from .llm_client import (
    LlmAuthError,
    LlmBadResponse,
    LlmBudgetError,
    LlmClient,
    LlmConnectError,
    LlmHttpError,
    LlmTimeoutError,
    endpoint_location,
    endpoint_origin,
    endpoint_secrets,
    redact_secrets,
    secret_text_forms,
)

_LOGGER = logging.getLogger(__name__)

# D-37: the bounded wait for a pending learning start to settle before a cancel
# gives up and stays armed. A start still pending after this many seconds answers
# "requested" (never "nothing") and that run ends as cancelled as soon as it starts.
CANCEL_START_WAIT_S = 60

# D-37: async_cancel_run's answer. "cancelled" - a learning run was cancelled and
# the slot is free; "requested" - the bounded wait ran out on a still-pending start
# and the cancel is armed; "nothing" - no learning run and no armed cancel.
CancelAnswer = Literal["cancelled", "requested", "nothing"]

WORKER_ENTRY = Path(__file__).parent / "engine" / "worker_entry.py"
IONICE = shutil.which("ionice")


class LearningStageError(Exception):
    """Raised when a learning worker stage fails or times out."""


class LearningRunError(Exception):
    """Raised when a learning run fails with a known error code."""

    def __init__(self, code: str) -> None:
        """Initialize learning run error."""
        super().__init__(code)
        self.code = code


class LearningCapped(Exception):
    """Raised when a request would exceed a token cap or cost limit."""

    def __init__(self, cap: str, limit: Any) -> None:
        """Initialize learning capped exception."""
        super().__init__(f"cap_reached: {cap}")
        self.cap = cap
        self.limit = limit


class CandidateGone(Exception):
    """Raised when a candidate or merge source is no longer visible."""


# Keys each stage must report in its worker `done` event (worker.stage_outputs).
_REQUIRED_STAGE_OUTPUTS: dict[str, tuple[str, ...]] = {
    "compile_score": ("S", "conflict_share", "accepted"),
    "rescore": ("S", "conflict_share", "per_signature"),
    "refit": ("result", "reason", "passed"),
    "capture_refit": ("result", "n_devices"),
    # Plan 26-14 (DET-07, D-23): the corrected-range stage reports a result file
    # and the number of device entries it judged.
    "range_refit": ("result", "n_devices"),
    "evidence": ("result",),
    # Phase 15 (D-08): a back-fill stage result without these fails the job.
    "backfill": ("preview", "row_count"),
    # Phase 16 (SHARE-04): a profile bundle stage result without these fails the job.
    # A returned refusal keeps all of them (sha256 empty), so the check passes on presence.
    "bundle": ("sha256", "total_bytes", "sections"),
}


def _require_outputs(stage: str, outputs: Mapping[str, Any]) -> Mapping[str, Any]:
    """Raise LearningStageError when a stage result lacks a key the supervisor relies on."""
    missing = [k for k in _REQUIRED_STAGE_OUTPUTS.get(stage, ()) if k not in outputs]
    if missing:
        raise LearningStageError(f"{stage}: worker result lacks {', '.join(missing)}")
    return outputs


# Phase 20 (D-18): the running_job value each exclusive stage publishes while it holds
# the shared slot. The exclusive stages (back-fill, share bundle, validation) leave
# running_job None today; naming them lets the panel show which job is busy and lets
# Cancel refuse a non-learning holder. A stage that is not mapped publishes nothing.
_EXCLUSIVE_STAGE_JOBS: dict[str, str] = {
    "backfill": "backfill",
    "bundle": "bundle",
    "validate": "validation",
    "validate_sessions": "validation",
}


def _parse_iso_ms(value: Any) -> int | None:
    """Parse an ISO 8601 timestamp to a millisecond epoch, or None when unusable."""
    if not isinstance(value, str) or not value:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    return int(round(parsed.timestamp() * 1000))


def _evidence_is_aged(evidence: Mapping[str, Any]) -> bool:
    """True when an evidence dict's computed_at is missing, unparsable or stale.

    D-11a: only the 6-hourly refresh checks age; a missing or unparsable
    computed_at counts as aged so the stage recomputes it.
    """
    computed = evidence.get("computed_at")
    if not isinstance(computed, str):
        return True
    parsed = dt_util.parse_datetime(computed)
    if parsed is None:
        return True
    return parsed < dt_util.utcnow() - EVIDENCE_REFRESH_AGE


async def _await_absorbing_cancel(task: asyncio.Future[Any]) -> Any:
    """Await ``task`` to completion, absorbing cancels of the awaiting task (D-31, T-20-15).

    A bare ``await asyncio.shield(task)`` keeps the shielded inner task running when the
    outer is cancelled, but raises out of the shield the moment the outer is cancelled a
    second time (review OpenCode MEDIUM L124@45c1e89). This loop keeps awaiting the inner
    task until it is done and then re-raises exactly one ``CancelledError`` when a
    cancellation was absorbed and the inner task succeeded, so the shielded candidates
    commit and the stage ``proc.wait()`` both finish before the run ends. The inner task's
    own result is returned, or its exception re-raised (the commit-error policy).
    """
    absorbed = False
    while True:
        try:
            result = await asyncio.shield(task)
        except asyncio.CancelledError:
            if task.cancelled():
                raise
            absorbed = True
            if task.done():
                break
            continue
        else:
            if absorbed:
                raise asyncio.CancelledError
            return result
    if task.cancelled():
        raise asyncio.CancelledError
    exc = task.exception()
    if exc is not None:
        raise exc
    if absorbed:
        raise asyncio.CancelledError
    return task.result()


@dataclass(frozen=True, slots=True)
class RunSnapshot:
    """Immutable snapshot of configuration taken at learning run start."""

    base_url: str
    api_key: str
    model: str
    profile: dict[str, Any]
    names_flag: bool
    max_tokens: int
    validated: bool
    caps: Caps = dataclasses.field(default_factory=Caps)
    truncation_guard: bool = True


@dataclasses.dataclass
class _RoundsState:
    """Mutable holder for the shared LLM rounds (production and shadow, Plan 05-03).

    A cap hit mid-loop raises LearningCapped and must leave the paid-for
    library readable by the caller: the production LearningCapped handler
    keeps saving best_library, and the shadow pass turns the cap into a skip
    that never costs the production result (D-04, D-21 shadow cap).
    """

    best_library: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    incumbent_round: int = 1
    rounds_run: int = 1
    refine_error: str | None = None
    proposal_empty: bool = False
    # D-07: the captured-example eN -> capture_id map and the accepted round's
    # optional per-example verdicts. Empty on a capture-free run or the shadow
    # pass (with_examples False); the ids themselves ride the _async_ask calls.
    example_id_map: dict[str, str] = dataclasses.field(default_factory=dict)
    example_verdicts: list[Any] = dataclasses.field(default_factory=list)


def _schedule_time_parts(value: Any) -> tuple[int, int, int]:
    """Parse a stored ``schedule_time`` "HH:MM:SS" into (hour, minute, second).

    Missing parts default to 03:00:00 and a non-numeric part is dropped, exactly
    as the arm path has always parsed it, with NO range check:
    :meth:`LearningSupervisor._async_arm_schedule` hands the parts straight to
    ``async_track_time_change`` and must behave as before, while
    :func:`next_scheduled_run_ms` turns an out-of-range part into None instead of
    raising on every 3 s poll (TRAIN-07).
    """
    parts = [int(p) for p in str(value).split(":") if p.strip().isdigit()]
    hour = parts[0] if len(parts) > 0 else 3
    minute = parts[1] if len(parts) > 1 else 0
    second = parts[2] if len(parts) > 2 else 0
    return hour, minute, second


def next_scheduled_run_ms(options: Mapping[str, Any], now: datetime) -> int | None:
    """The next instant a weekly scheduled run is due, in HA local time (TRAIN-07).

    None unless the schedule option is "weekly". The search starts strictly after
    ``now``: the cursor is the HA-local now without microseconds plus one second,
    the step the tracker takes after it fires, so a slot that has just passed is
    never answered. The hour and weekday are evaluated in the HA time zone (never
    UTC) with Home Assistant's own ``find_next_time_expression_time``, so a local
    time that does not exist on that date is skipped and an ambiguous one resolves
    to its first occurrence, exactly as ``async_track_time_change`` resolves it. A
    weekday that is not the target is skipped to the next local midnight, so the
    helper never walks a whole day second by second. An out-of-range part (for
    example "25:00:00") makes this answer None rather than raising on every poll.
    The value is "due", not "will run": the gates or a busy slot can still skip it.
    """
    if options.get(CONF_SCHEDULE, DEFAULT_SCHEDULE) != "weekly":
        return None
    wday_opt = options.get(CONF_SCHEDULE_WEEKDAY, DEFAULT_SCHEDULE_WEEKDAY)
    target_weekday = WEEKDAYS.index(wday_opt) if wday_opt in WEEKDAYS else 0
    hour, minute, second = _schedule_time_parts(
        options.get(CONF_SCHEDULE_TIME, DEFAULT_SCHEDULE_TIME)
    )
    cursor = dt_util.as_local(now).replace(microsecond=0) + timedelta(seconds=1)
    for _ in range(3):
        if cursor.weekday() != target_weekday:
            # Skip whole days: move the cursor to the next target local midnight.
            days_ahead = (target_weekday - cursor.weekday()) % 7 or 7
            cursor = dt_util.start_of_local_day(cursor) + timedelta(days=days_ahead)
        try:
            candidate = dt_util.find_next_time_expression_time(
                cursor, [second], [minute], [hour]
            )
        except ValueError:
            return None
        if candidate.weekday() == target_weekday:
            return int(candidate.timestamp() * 1000)
        cursor = dt_util.start_of_local_day(candidate) + timedelta(days=1)
    return None


class LearningSupervisor:
    """Manages background learning runs, worker subprocesses, and candidate storage."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, hub: Any) -> None:
        """Initialize the learning supervisor."""
        self.hass = hass
        self.entry = entry
        self.hub = hub
        self.coordinator = DataUpdateCoordinator[dict[str, Any]](
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_learning",
            update_interval=None,
        )
        self.coordinator.data = {
            "status": "idle",
            "running_job": None,
            "rescore_failures": 0,
            "evidence_failures": 0,
            "blocked_reason": None,
            "last_run": None,
            "last_error": None,
            "last_attempt": None,
            "pending_candidates": 0,
            "tokens_run": {"input": 0, "output": 0},
            "model_mismatch_run": None,
            "trimmed_run": 0,
            "captures_left_out_run": 0,
            "month": {"key": None, "input": 0, "output": 0, "cost": None},
            "usable_days": {"value": 0.0, "computed_at": None},
        }
        self._candidates_store = Store[dict[str, Any]](
            hass, LEARNING_STORES_VERSION, CANDIDATES_STORE_KEY
        )
        self._learning_store = Store[dict[str, Any]](
            hass, LEARNING_STORES_VERSION, LEARNING_STORE_KEY
        )
        self.consent_store = ConsentStore(hass)
        self.consent = self.consent_store
        self.review = ReviewStore(hass)
        self.candidates: list[dict[str, Any]] = []
        self._candidates_record: dict[str, Any] | None = None
        self._rescore_failures: int = 0
        self._evidence_failures: int = 0
        # D-07a/D-13: device evidence lives here, keyed by device uuid, never in
        # a device record (whose schema is pinned and whose versions D-13 keeps
        # evidence-free).
        self._device_evidence: dict[str, dict[str, Any]] = {}
        self._calibration: dict[str, dict[str, Any]] = {}
        # D-07: the last successful production run's per-example verdicts, mapped
        # from example id to capture id. Stored and shown on capture_list only;
        # never read by candidate, preview or device logic.
        self._capture_verdicts: dict[str, str] = {}
        self.run_task: asyncio.Task[Any] | None = None
        # Phase 15 (D-08): the back-fill stage's progress callback, set by
        # async_start_exclusive_stage while its task runs and cleared once the
        # stage returned (so no progress call arrives after the job ended).
        self._stage_progress: Callable[[int, int], None] | None = None
        # Set synchronously while a run or rescore start is between its slot check and
        # the task assignment, which spans awaits (WR-09)
        self._start_pending = False
        # Set by async_stop(): follow-up job starts (refit/rescore) must not begin a new
        # background task while teardown is in flight (WR-01).
        self._stopped = False
        self._proc: asyncio.subprocess.Process | None = None
        self._usable_days_cache: dict[str, Any] | None = None
        self._channel_rows_cache: list[tuple[int, str, str, str]] | None = None
        self._unsub_prepare_timer: Callable[[], None] | None = None
        self._unsub_at_started: Callable[[], None] | None = None
        self._prepare_task: asyncio.Task[None] | None = None
        # Serialises prepares (consent job, preview action) on the shared prepare dir (WR-08)
        self._prepare_lock = asyncio.Lock()
        self._unsub_refresh: Callable[[], None] | None = None
        self._unsub_schedule: Callable[[], None] | None = None
        # Phase 20 (TRAIN-06): how many candidates the current run committed, or
        # None while no commit has happened. Set at each candidates-commit site and
        # read by _finish_attempt, so a cancel after the commit cannot leave the
        # sensor's pending count stale (review L410@45c1e89).
        self._run_candidates: int | None = None
        # Phase 20 (D-03, D-32): set True only when the user-cancel in-flight estimate is
        # added (the only flagged estimate of this phase), read by _finish_attempt so the
        # history row's ``estimated`` flag marks exactly that figure. The no-usage and
        # timeout estimates in _record_tokens and _on_billable_failure leave it False.
        self._run_estimated = False
        # Phase 20 (TRAIN-03, D-09, D-17): the live progress words the panel polls
        # from coordinator memory. _progress_final flips True when the shadow pass
        # begins, so every later write reads "final"; _run_started_ms stamps the
        # progress dict with the run start; _run_caps freezes the run caps the run
        # started with (D-12). None of these is persisted or exposed on a sensor.
        self._progress_final = False
        self._run_started_ms: int | None = None
        self._run_caps: Caps | None = None
        # Phase 20 (TRAIN-04, D-11, D-33, D-37): a user cancel. _cancel_requested is
        # set once per cancel (task.cancel called exactly once) and also armed when the
        # bounded pending-start wait (CANCEL_START_WAIT_S) runs out; the run's first
        # check then ends a late start as cancelled. _start_settled is cleared by a
        # learning start and set in its finally, so a cancel can wait for a pending
        # start to settle. It starts SET, so a rescore/refit/evidence start window
        # (which never clears it) falls through at once to the "nothing" answer.
        self._cancel_requested = False
        self._start_settled = asyncio.Event()
        self._start_settled.set()
        # Phase 20 (TRAIN-07): the cached next scheduled run instant and its key
        # (schedule, weekday, time, HA time zone), so the 3 s read computes it at
        # most once per due time (review OpenCode LOW L202@45c1e89). Memory only.
        self._next_run_key: tuple[Any, ...] | None = None
        self._next_run_ms: int | None = None
        # Phase 20 (TRAIN-08, T-20-36): the panel-validation slot lease. While it is
        # set, _job_active() is true for every other caller, so a panel validation
        # that answered ok keeps the shared slot through its executor hops and
        # between its stages; only the holder (identity match) can release it.
        self._slot_lease: object | None = None

    def _build_learning_store_data(self) -> dict[str, Any]:
        """Build dictionary for persisting learning supervisor state."""
        data = self.coordinator.data or {}
        return {
            "status": data.get("status", "idle"),
            "blocked_reason": data.get("blocked_reason"),
            "last_run": data.get("last_run"),
            "last_error": data.get("last_error"),
            "last_attempt": data.get("last_attempt"),
            "tokens_run": data.get("tokens_run", {"input": 0, "output": 0}),
            "model_mismatch_run": data.get("model_mismatch_run"),
            "trimmed_run": data.get("trimmed_run", 0),
            "captures_left_out_run": data.get("captures_left_out_run", 0),
            "month": data.get(
                "month",
                {"key": month_key(dt_util.now()), "input": 0, "output": 0, "cost": None},
            ),
            "usable_days": data.get("usable_days", {"value": 0.0, "computed_at": None}),
            "rescore_failures": getattr(self, "_rescore_failures", 0),
            "evidence_failures": getattr(self, "_evidence_failures", 0),
            "device_evidence": getattr(self, "_device_evidence", {}),
            "calibration": getattr(self, "_calibration", {}),
            "capture_verdicts": getattr(self, "_capture_verdicts", {}),
        }

    @staticmethod
    def _attempt_record(
        started: str | None, outcome: str, ended: str | None
    ) -> dict[str, Any]:
        """Build the persisted last_attempt record (CLEAN-02, D-15).

        outcome is one of running, success, failed, capped, stopped, interrupted.
        """
        return {"started": started, "ended": ended, "outcome": outcome}

    async def async_start(self) -> None:
        """Load candidate and consent stores, start interval timer, and check gates."""
        await self.consent_store.async_load()
        await self.review.async_load()

        stored_learning = await self._learning_store.async_load()
        if stored_learning and isinstance(stored_learning, dict):
            c_data = dict(self.coordinator.data)
            if stored_learning.get("status") == "running":
                stored_learning["status"] = "failed"
                stored_learning["last_error"] = "interrupted"
                await self._learning_store.async_save(stored_learning)

            # D-15a: a lingering running attempt (the restart killed the run) becomes
            # interrupted with its start time kept, so the sensor still shows when it
            # happened. Independent of the status fix-up above.
            stored_attempt = stored_learning.get("last_attempt")
            if (
                isinstance(stored_attempt, dict)
                and stored_attempt.get("outcome") == "running"
            ):
                stored_learning["last_attempt"] = self._attempt_record(
                    stored_attempt.get("started"), "interrupted", None
                )
                await self._learning_store.async_save(stored_learning)

            # A last_error stored before 03-10 may carry the key, plain or JSON-escaped:
            # scrub it before it reaches the sensor attribute again (IN-10).
            stored_error = stored_learning.get("last_error")
            if isinstance(stored_error, str):
                secrets = secret_text_forms(
                    endpoint_secrets(
                        str(settings.data_value(self.entry, CONF_LLM_API_KEY) or ""),
                        str(settings.data_value(self.entry, CONF_LLM_BASE_URL) or ""),
                    )
                )
                scrubbed = redact_secrets(stored_error, secrets)
                if scrubbed != stored_error:
                    stored_learning["last_error"] = scrubbed
                    await self._learning_store.async_save(stored_learning)

            for k in (
                "status",
                "blocked_reason",
                "last_run",
                "last_error",
                "last_attempt",
                "tokens_run",
                "model_mismatch_run",
                "trimmed_run",
                "captures_left_out_run",
                "month",
                "usable_days",
                "rescore_failures",
                "evidence_failures",
                "device_evidence",
            ):
                if k in stored_learning:
                    c_data[k] = stored_learning[k]

            self._rescore_failures = int(c_data.get("rescore_failures", 0))
            self._evidence_failures = int(c_data.get("evidence_failures", 0))
            stored_device_evidence = c_data.get("device_evidence")
            if isinstance(stored_device_evidence, dict):
                self._device_evidence = {
                    str(uuid): dict(entry)
                    for uuid, entry in stored_device_evidence.items()
                    if isinstance(entry, dict)
                }
            if "calibration" in stored_learning and isinstance(
                stored_learning["calibration"], dict
            ):
                self._calibration = dict(stored_learning["calibration"])
            stored_capture_verdicts = stored_learning.get("capture_verdicts")
            if isinstance(stored_capture_verdicts, dict):
                self._capture_verdicts = {
                    str(key): str(value)
                    for key, value in stored_capture_verdicts.items()
                }

            curr_month = month_key(dt_util.now())
            month_dict = c_data.get("month") or {}
            if month_dict.get("key") != curr_month:
                c_data["month"] = {"key": curr_month, "input": 0, "output": 0, "cost": None}
                ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CAPPED)
                if c_data.get("status") == "capped":
                    c_data["status"] = "idle"
                    c_data["last_error"] = None

            self.coordinator.data = c_data

        data = await self._candidates_store.async_load()
        if data and isinstance(data, dict):
            self._candidates_record = data
            self.candidates = data.get("candidates", [])
            data_dict = dict(self.coordinator.data)
            data_dict["pending_candidates"] = len(self.visible_candidates())
            self.coordinator.data = data_dict

        self._unsub_refresh = async_track_time_interval(
            self.hass, self._async_periodic_refresh, USABLE_DAYS_REFRESH
        )
        if self.coordinator.data.get("status") not in ("failed", "capped"):
            await self._async_reevaluate_gates()

        await self._async_check_consent(is_startup=True)
        # Plan 14-03 (D-24, Pitfall 9): repair stale merge state before any job
        # can claim the slot. Placed BEFORE the rescore on purpose: run_task is
        # None by construction here, so a due rescore can never make this step
        # skip (it would if it ran after the rescore claimed the slot).
        await self._async_reconcile_merge_state()
        await self._async_maybe_rescore()
        # A retrain queued while a job was running (or before a restart)
        # resumes here (D-13); single-flight keeps it behind any job above.
        await self._async_maybe_refit()
        # D-10: the evidence refresh runs last, so a due rescore at startup keeps
        # the slot and evidence follows from that rescore's own finally.
        await self._async_maybe_evidence()
        self._async_arm_schedule()

    async def _async_reconcile_merge_state(self) -> None:
        """Repair stale merge state at startup, before any job (D-24, Pitfall 9).

        Runs before ``_async_maybe_rescore`` so nothing has claimed the job slot
        and a due rescore can never make this step skip. Under one review-lock
        hold:

        (a) D-24: for every confirmed record whose pending-merge marker is older
            than ``MERGE_MARKER_STALE_HOURS``, with no queued refit and no pending
            proposal carrying its merge_id, its candidates return with
            ``refit_error`` — a stranded marker never hides a candidate forever.
        (b) Pitfall 9: for every version whose merge provenance has
            ``rolled_back_at`` null, the merged review decision is written (the
            devices half was saved first at Accept; this completes the review half
            after a crash between the two saves). Plan 14-04 extends this with the
            rolled-back repair.
        """
        from . import review_actions

        devices = getattr(self.hub, "devices", None)
        if devices is None:
            return
        stale_before_ms = int(dt_util.utcnow().timestamp() * 1000) - (
            MERGE_MARKER_STALE_HOURS * 3600 * 1000
        )
        async with review_actions._review_lock(self.hub):
            uuids = [
                str(entry.get("device_uuid") or "")
                for entry in devices.confirmed_entries()
            ]
            for dev_uuid in uuids:
                if not dev_uuid:
                    continue
                rec = devices.record(dev_uuid)
                if not isinstance(rec, Mapping) or rec.get("status") != "confirmed":
                    continue
                marker = devices.pending_merge(dev_uuid)
                if isinstance(marker, Mapping):
                    requested_ms = _parse_iso_ms(marker.get("requested_at"))
                    carries = False
                    pending = rec.get("pending_proposal")
                    if isinstance(pending, Mapping) and (
                        (pending.get("source") or "") == "merge"
                    ):
                        merge = pending.get("merge")
                        if isinstance(merge, Mapping) and str(
                            merge.get("merge_id")
                        ) == str(marker.get("merge_id")):
                            carries = True
                    if (
                        requested_ms is not None
                        and requested_ms <= stale_before_ms
                        and not rec.get("pending_refit")
                        and not carries
                    ):
                        await self.async_return_merge_candidates(dev_uuid, "refit_error")
                target_sig = str(rec.get("signature_id") or "")
                target_fp = self._device_fingerprint(rec)
                target_name = str(rec.get("name") or target_sig)
                unrolled_sources: set[str] = set()
                pairs: list[tuple[str, Any]] = []
                for version in rec.get("versions") or []:
                    if not isinstance(version, Mapping):
                        continue
                    merge = version.get("merge")
                    if not isinstance(merge, Mapping):
                        continue
                    if merge.get("rolled_back_at") is not None:
                        continue
                    for src in merge.get("sources") or []:
                        if not isinstance(src, Mapping):
                            continue
                        sig_id = str(src.get("signature_id") or "")
                        if not sig_id:
                            continue
                        unrolled_sources.add(sig_id)
                        dec = self.review.decisions.get(sig_id) or {}
                        if dec.get("status") == "merged":
                            continue
                        pairs.append(
                            (sig_id, fingerprint_of(src.get("artefact") or {}))
                        )
                if pairs:
                    await self.review.async_merge(
                        target_sig, target_fp, pairs, label=target_name
                    )

                # Plan 14-04 (Pitfall 9): a rolled-back merge whose source is
                # still marked merged lost its Review half (a crash between the
                # two saves). Restore those records, but never one a later
                # not-rolled-back merge absorbed again (its sig is now a device
                # alias or an un-rolled merge source).
                aliases = {str(a) for a in (rec.get("aliases") or [])}
                restores: dict[str, Any] = {}
                for version in rec.get("versions") or []:
                    if not isinstance(version, Mapping):
                        continue
                    merge = version.get("merge")
                    if not isinstance(merge, Mapping):
                        continue
                    if merge.get("rolled_back_at") is None:
                        continue
                    for src in merge.get("sources") or []:
                        if not isinstance(src, Mapping):
                            continue
                        sig_id = str(src.get("signature_id") or "")
                        if not sig_id:
                            continue
                        if sig_id in aliases or sig_id in unrolled_sources:
                            continue
                        dec = self.review.decisions.get(sig_id) or {}
                        if dec.get("status") != "merged":
                            continue
                        restores[sig_id] = src.get("pre_merge")
                if restores:
                    await self.review.async_restore_merged(target_sig, restores)

    async def async_stop(self) -> None:
        """Cancel background run and clean up resources."""
        # Latch FIRST, unconditionally: even with no active job, a periodic-refresh
        # callback already in flight could otherwise spawn a stray rescore task
        # during/after teardown (WR-01 re-review).
        self._stopped = True
        self._cancel_prepare_timers()
        if self._prepare_task is not None and not self._prepare_task.done():
            self._prepare_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._prepare_task
            self._prepare_task = None
        if self._unsub_refresh is not None:
            self._unsub_refresh()
            self._unsub_refresh = None
        if self._unsub_schedule is not None:
            self._unsub_schedule()
            self._unsub_schedule = None
        if self.run_task is not None and not self.run_task.done():
            self.run_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.run_task
            # The cancelled job's finally may have released the slot and started a
            # follow-up job while we were awaiting it: cancel and await that too
            # rather than dropping the reference untracked (WR-01).
            if self.run_task is not None and not self.run_task.done():
                self.run_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await self.run_task
            self.run_task = None

    def _is_run_capped(self) -> bool:
        """Return True when the status is capped by a per-run cap (run_input/run_output).

        Per-run caps reset with every run, so unlike month caps they must not keep
        the schedule or the gate re-evaluation suppressed until the next month (WR-01).
        """
        data = self.coordinator.data or {}
        return data.get("status") == "capped" and str(data.get("last_error") or "") in (
            "cap_reached: run_input",
            "cap_reached: run_output",
        )

    async def async_settings_changed(self) -> None:
        """Handle entry settings or options change."""
        if self._is_run_capped():
            # The user may have raised the per-run cap; a run cap does not outlive the run.
            c_data = dict(self.coordinator.data)
            c_data["status"] = "idle"
            c_data["last_error"] = None
            self.coordinator.data = c_data
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CAPPED)
            await self._learning_store.async_save(self._build_learning_store_data())
        await self._async_reevaluate_gates()
        await self._async_check_consent()
        self._async_arm_schedule()
        # The status sensor shows the stored probe result from entry.data
        self.coordinator.async_update_listeners()

    def _async_arm_schedule(self) -> None:
        """Arm or re-arm weekly learning schedule timer."""
        if self._unsub_schedule is not None:
            self._unsub_schedule()
            self._unsub_schedule = None

        if settings.option(self.entry, CONF_SCHEDULE, DEFAULT_SCHEDULE) != "weekly":
            return

        hour, minute, second = _schedule_time_parts(
            settings.option(self.entry, CONF_SCHEDULE_TIME, DEFAULT_SCHEDULE_TIME)
        )

        self._unsub_schedule = async_track_time_change(
            self.hass,
            self._async_on_schedule,
            hour=hour,
            minute=minute,
            second=second,
        )

    def next_run_ms(self, now: datetime) -> int | None:
        """The next-run instant for the current schedule, cached until it is due (TRAIN-07).

        Computed at most once per due time: the result is cached per key
        (schedule, weekday option, time option, HA time zone) and reused while
        ``now`` is before the cached instant, so the 3 s panel read does not
        recompute it. A key change (an options or a time-zone change) or a passed
        instant recomputes. Memory only (review OpenCode LOW L202@45c1e89).
        """
        options = settings.options_view(self.entry)
        key = (
            options.get(CONF_SCHEDULE, DEFAULT_SCHEDULE),
            options.get(CONF_SCHEDULE_WEEKDAY, DEFAULT_SCHEDULE_WEEKDAY),
            options.get(CONF_SCHEDULE_TIME, DEFAULT_SCHEDULE_TIME),
            self.hass.config.time_zone,
        )
        now_ms = int(now.timestamp() * 1000)
        if (
            key == self._next_run_key
            and self._next_run_ms is not None
            and now_ms < self._next_run_ms
        ):
            return self._next_run_ms
        value = next_scheduled_run_ms(options, now)
        self._next_run_key = key
        self._next_run_ms = value
        return value

    async def _async_on_schedule(self, now: datetime) -> None:
        """Handle weekly scheduled time event."""
        if settings.option(self.entry, CONF_SCHEDULE, DEFAULT_SCHEDULE) != "weekly":
            return

        wday_opt = settings.option(
            self.entry, CONF_SCHEDULE_WEEKDAY, DEFAULT_SCHEDULE_WEEKDAY
        )
        target_weekday = WEEKDAYS.index(wday_opt) if wday_opt in WEEKDAYS else 0
        if now.weekday() != target_weekday:
            return

        if self._job_active():
            return

        status = self.coordinator.data.get("status")
        if status == "blocked" or (status == "capped" and not self._is_run_capped()):
            return

        try:
            await self.async_request_run("schedule")
        except ServiceValidationError as err:
            _LOGGER.info("Scheduled learning run skipped by gate: %s", err)

    def invalidate_usable_days_cache(self) -> None:
        """Clear usable days cache."""
        self._usable_days_cache = None

    async def _async_compute_usable_days(self) -> float:
        """Compute usable buffer days from live SQLite coverage."""
        def _calc() -> float:
            gross_layout_raw = self.hub.writer.db.get_meta("gross_layout")
            gross_roles: dict[int, str] = {}
            if gross_layout_raw:
                try:
                    layout_data = json.loads(gross_layout_raw)
                    for item in layout_data:
                        r = item["role"]
                        for c in item["channels"]:
                            gross_roles[c] = r
                except Exception:
                    pass
            now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
            active_rows = self.hub.writer.db.channel_rows()
            windows = {
                ch: (now_ms - RETENTION_DAYS * MS_PER_DAY, now_ms)
                for ch, _, _, _ in active_rows
            }
            val, _ = self.hub.writer.db.coverage_for(windows, gross_roles)
            return float(val)

        try:
            val = await self.hass.async_add_executor_job(_calc)
        except AssertionError:
            # The buffer can close while this executor job is running:
            # async_stop unsubscribes future refresh fires but cannot recall an
            # already-dispatched callback, and BufferDB raises AssertionError
            # ("BufferDB not open") once closed (CI teardown race, WR-01 family).
            # During teardown a skipped refresh is harmless; while running the
            # error must propagate.
            if not self._stopped:
                raise
            if self._usable_days_cache is not None:
                return float(self._usable_days_cache["value"])
            return 0.0
        now_dt = dt_util.utcnow()
        self._usable_days_cache = {
            "value": val,
            "computed_at": now_dt,
        }
        c_data = dict(self.coordinator.data)
        c_data["usable_days"] = {
            "value": round(val, 2),
            "computed_at": now_dt.isoformat(),
        }
        self.coordinator.data = c_data
        return val

    async def _async_get_usable_days(self) -> float:
        """Return cached usable days if younger than 6 hours, else recompute."""
        if self._usable_days_cache is not None:
            age = dt_util.utcnow() - self._usable_days_cache["computed_at"]
            if age < USABLE_DAYS_REFRESH:
                return float(self._usable_days_cache["value"])
        return await self._async_compute_usable_days()

    def _evaluate_endpoint_and_consent(self) -> str | None:
        """Evaluate endpoint and consent gates. Return reason or None."""
        base_url = settings.data_value(self.entry, CONF_LLM_BASE_URL)
        probe = settings.data_value(self.entry, CONF_LLM_PROBE)
        if not base_url or not probe:
            return "no_endpoint"

        names_flag = bool(settings.option(self.entry, CONF_SHARE_NAMES, False))
        if not consent_valid(self.consent_store.record, str(base_url), names_flag):
            return "no_consent"

        return None

    def _learning_interval_assumed(self) -> bool:
        """Return True while the effective sample interval is still assumed.

        A missing profile coordinator or snapshot counts as assumed, matching the
        Effective sample interval sensor (a missing snapshot reads as assumed).
        """
        profile_data = getattr(self.hub, "profile_coordinator", None)
        snap_data = profile_data.data if profile_data else None
        if snap_data is None:
            return True
        return bool(getattr(snap_data, "assumed", True))

    def _evaluate_gates(self, usable_days: float) -> str | None:
        """Evaluate learning gates in strict order. Return first failing reason or None."""
        reason = self._evaluate_endpoint_and_consent()
        if reason is not None:
            return reason

        if usable_days < MIN_LEARNING_DAYS:
            return "insufficient_data"

        return None

    async def _async_handle_month_rollover_if_needed(self) -> bool:
        """Check if month has rolled over, reset counters, clear cap issue, and re-evaluate gates if capped."""
        curr_month = month_key(dt_util.now())
        c_data = dict(self.coordinator.data)
        month_dict = c_data.get("month") or {}
        if month_dict.get("key") != curr_month:
            c_data["month"] = {"key": curr_month, "input": 0, "output": 0, "cost": None}
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CAPPED)
            was_capped = c_data.get("status") == "capped"
            if was_capped:
                c_data["status"] = "idle"
                c_data["last_error"] = None
            self.coordinator.data = c_data
            await self._learning_store.async_save(self._build_learning_store_data())
            if was_capped:
                await self._async_reevaluate_gates()
            return True
        return False

    def _get_current_usage(self) -> Usage:
        """Return current Usage snapshot, checking for month rollover."""
        curr_month = month_key(dt_util.now())
        c_data = dict(self.coordinator.data)
        month_dict = c_data.get("month") or {}
        if month_dict.get("key") != curr_month:
            month_dict = {"key": curr_month, "input": 0, "output": 0, "cost": None}
            c_data["month"] = month_dict
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CAPPED)
            self.coordinator.data = c_data

        tokens_run = c_data.get("tokens_run") or {}
        return Usage(
            run_input=int(tokens_run.get("input", 0)),
            run_output=int(tokens_run.get("output", 0)),
            month_input=int(month_dict.get("input", 0)),
            month_output=int(month_dict.get("output", 0)),
            month_cost=float(month_dict["cost"]) if month_dict.get("cost") is not None else None,
        )

    def _usage_snapshot(self) -> Usage:
        """A pure read of the run and month figures for the panel read model (T-20-34).

        Unlike :meth:`_get_current_usage`, this never writes: it does not advance the
        stored month key, does not delete the capped Repairs issue and does not change
        a capped status. A read in a new month after a capped month answers 0 for the
        month figures and leaves the stored key for
        :meth:`_async_handle_month_rollover_if_needed` to reset (the sensor.py:418-426
        rule; review consensus 3). ``_get_current_usage`` stays as it is for the run's
        own callers.
        """
        data = self.coordinator.data or {}
        tokens_run = data.get("tokens_run") or {}
        month_data = data.get("month") or {}
        if month_data.get("key") == month_key(dt_util.now()):
            month_input = int(month_data.get("input", 0))
            month_output = int(month_data.get("output", 0))
            cost_raw = month_data.get("cost")
            month_cost = float(cost_raw) if cost_raw is not None else None
        else:
            month_input = 0
            month_output = 0
            month_cost = None
        return Usage(
            run_input=int(tokens_run.get("input", 0)),
            run_output=int(tokens_run.get("output", 0)),
            month_input=month_input,
            month_output=month_output,
            month_cost=month_cost,
        )

    async def _async_reevaluate_gates(self) -> None:
        """Re-evaluate gates passively when idle or blocked."""
        await self._async_handle_month_rollover_if_needed()

        if self.coordinator.data.get("status") not in ("idle", "blocked"):
            return
        reason = self._evaluate_endpoint_and_consent()
        if reason is None:
            usable_days = await self._async_get_usable_days()
            if usable_days < MIN_LEARNING_DAYS:
                reason = "insufficient_data"

        c_data = dict(self.coordinator.data)
        if reason is not None:
            c_data["status"] = "blocked"
            c_data["blocked_reason"] = reason
        else:
            c_data["status"] = "idle"
            c_data["blocked_reason"] = None
        self.coordinator.async_set_updated_data(c_data)

    async def _async_periodic_refresh(self, _now: Any) -> None:
        """Refresh usable days and re-evaluate gates every 6 hours."""
        # An already-dispatched callback can outlive async_stop's unsubscription;
        # nothing below is safe or useful during teardown (WR-01 family).
        if self._stopped:
            return
        await self._async_handle_month_rollover_if_needed()
        await self._async_compute_usable_days()
        await self._async_reevaluate_gates()
        await self._async_maybe_rescore()
        # D-11a: the existing 6-hourly refresh also recomputes aged candidate and
        # device evidence; all other hook sites leave age unchecked.
        await self._async_maybe_evidence(include_aged=True)

    def _job_active(self) -> bool:
        """Return True while a job holds the shared slot (run, rescore or a lease).

        Phase 20 (TRAIN-08, T-20-36): a panel validation holds a slot lease for its
        whole duration, so ``_job_active`` is true for every other caller while the
        lease is set — even in the executor hops and between the validation stages.
        """
        return (
            self._start_pending
            or self._run_task_live()
            or self._slot_lease is not None
        )

    def _run_task_live(self) -> bool:
        """True while ``run_task`` is a live (not-yet-done) task.

        The eager task factory can leave ``run_task`` pointing at a finished task
        (20-03), so every "a run exists yet" reader uses this rather than
        ``run_task is not None``; :meth:`_job_active` and :meth:`async_cancel_run` share
        it, so a cancel on a still-pending start is never lost behind a stale finished
        task.
        """
        return self.run_task is not None and not self.run_task.done()

    def async_claim_slot_lease(self) -> object:
        """Claim the shared job slot for a panel validation (TRAIN-08, T-20-36).

        Synchronous: it raises before any await when a job already holds the slot
        or the supervisor is stopped, otherwise it stores a fresh lease object and
        returns it. The lease makes :meth:`_job_active` true for every other caller
        until :meth:`async_release_slot_lease` clears it, so a panel validation that
        answered ok cannot lose the slot during its executor hops or between its two
        stages (review consensus 6, L668@45c1e89).
        """
        if self._job_active() or self._stopped:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="already_running",
            )
        lease = object()
        self._slot_lease = lease
        return lease

    async def async_release_slot_lease(self, lease: object) -> None:
        """Release a panel-validation slot lease and start queued follow-ups (T-20-36).

        Clears the lease synchronously BEFORE its first await, so a cancellation of
        the run during the follow-up awaits (an unload that cancels it) cannot leave
        it set; only the stored lease can be released. Then, unless stopped, it
        awaits the refit and evidence follow-ups the exclusive stages could not
        start while the lease held the slot.
        """
        if self._slot_lease is lease:
            self._slot_lease = None
        if self._stopped:
            return
        await self._async_maybe_refit()
        await self._async_maybe_evidence()

    async def async_cancel_run(self) -> CancelAnswer:
        """Cancel a learning run: answer only once the job slot is free (TRAIN-04, D-04).

        It cancels only a learning run (``running_job`` ``learning``): every other slot
        holder (rescore, refit, evidence, back-fill, bundle, validation) and an idle
        supervisor are left alone and answered ``nothing``. A cancel that arrives while
        a learning start is pending waits a bounded time for that start to settle, then
        cancels the started run; if the bounded wait runs out on a still-pending, not
        refused start, the cancel stays armed and answers ``requested`` (D-37) and the
        start ends as ``cancelled`` at the run's first check. It never calls
        :meth:`async_stop` and never sets ``_stopped`` (D-09), so a later Start works.
        """
        if self._start_pending and not self._run_task_live():
            try:
                async with asyncio.timeout(CANCEL_START_WAIT_S):
                    await self._start_settled.wait()
            except TimeoutError:
                # D-37: re-check synchronously (no await between the check and the arm);
                # a start still pending and not refused is never answered "nothing".
                if self._start_pending and not self._run_task_live():
                    self._cancel_requested = True
                    return "requested"

        if (self.coordinator.data or {}).get("running_job") != "learning":
            return "nothing"
        task = self.run_task
        if task is None or task.done():
            return "nothing"
        # One task.cancel() per cancel, guarded by _cancel_requested (D-11, idempotent):
        # an already-armed cancel leaves the run to stop itself at its first check.
        if not self._cancel_requested:
            self._cancel_requested = True
            task.cancel()
        # Lazily import the back-fill precedent's helper (backfill.py does not import
        # learning.py; panel_api.py imports from .backfill the same way). Suppressing it
        # only for THIS task means a foreign cancel of the caller still propagates.
        from .backfill import _await_task_suppressing_foreign_cancel

        await _await_task_suppressing_foreign_cancel(task)
        return "cancelled"

    async def async_request_run(self, trigger: str) -> None:
        """Request a learning run to start in the background (single-flight)."""
        if self._job_active():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="already_running",
            )
        # Claim the slot before the first await, so a concurrent request or rescore
        # cannot pass the same check (WR-09)
        self._start_pending = True
        # D-33/D-37: mark the pending-start window open; a cancel waits on this event
        # until the start settles (or times out and arms). Cleared here, set in the
        # finally, so only a learning start clears it.
        self._start_settled.clear()
        try:
            await self._async_request_run_claimed(trigger)
        finally:
            # D-37, T-20-39: an armed cancel never outlives a start that created no
            # run task (refused or raised); clear it before releasing the waiters, so
            # a later Start from any trigger is not cancelled. A stale finished
            # run_task from a previous run is not "a run exists" (see _run_task_live).
            if not self._run_task_live():
                self._cancel_requested = False
            self._start_pending = False
            self._start_settled.set()

    async def _async_request_run_claimed(self, trigger: str) -> None:
        """Check the gates and start the run; the caller holds the start slot."""
        # D-33: reset the cancel bookkeeping for this start, so a stale armed flag
        # from a previous run can never cancel the new one.
        self._cancel_requested = False
        # Phase 20 (D-07, review consensus 3): the first Start of a new month performs
        # the persisted month rollover (new key, counters 0, a capped status reset, the
        # cap issue cleared, gates re-evaluated) before anything reads the month, so the
        # pre-flight below sees the reset figures. The read model never rolls the month.
        await self._async_handle_month_rollover_if_needed()
        reason = self._evaluate_endpoint_and_consent()
        if reason is None:
            usable_days = await self._async_get_usable_days()
            if usable_days < MIN_LEARNING_DAYS:
                reason = "insufficient_data"
                days_rem = str(math.ceil(MIN_LEARNING_DAYS - usable_days))
                c_data = dict(self.coordinator.data)
                c_data["status"] = "blocked"
                c_data["blocked_reason"] = reason
                self.coordinator.async_set_updated_data(c_data)
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key=reason,
                    translation_placeholders={"days_remaining": days_rem},
                )

        if reason is not None:
            if reason == "no_consent":
                issue_reg = ir.async_get(self.hass)
                if not issue_reg.async_get_issue(DOMAIN, ISSUE_LEARNING_CONSENT):
                    await self._async_check_consent(immediate=True)

            c_data = dict(self.coordinator.data)
            c_data["status"] = "blocked"
            c_data["blocked_reason"] = reason
            self.coordinator.async_set_updated_data(c_data)
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=reason,
            )

        # Quick 261221-pbe (GitHub #4a): a run on the assumed fallback interval would
        # seed artefacts with grid_s 30 that go grid_mismatch once the interval is
        # measured, so every start path (action, button, panel, schedule) is refused
        # here. Like cap_reached, this leaves status, blocked_reason, Repairs issues and
        # the run history untouched (OD-5 A).
        if self._learning_interval_assumed():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="interval_assumed",
            )

        # Phase 20 (TRAIN-02, D-07): a month already at its token or cost cap refuses the
        # Start with cap_reached before any request, worker process or status change. A
        # month cap is the capped family, not blocked: status and blocked_reason are left
        # untouched. The slot is already claimed, so no other job adds tokens before the
        # pre-flight (single-flight).
        cap = month_cap_reached(self._usage_snapshot(), self._build_caps())
        if cap is not None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="cap_reached",
            )

        snapshot = self._build_snapshot()

        run_id = uuid.uuid4().hex
        self.run_task = self.entry.async_create_background_task(
            self.hass,
            self._async_run(run_id, trigger, snapshot),
            "powerguesser_learning",
        )

    def _build_caps(self) -> Caps:
        """Build the run and month caps from the entry options.

        Shared by the run snapshot and the panel's read model
        (:func:`panel_views.learning_state_view`): the read path takes the caps from
        here and never builds a :class:`RunSnapshot`, which would carry the API key
        (T-20-03).
        """
        options = settings.options_view(self.entry)
        return Caps(
            run_input=int(options.get(CONF_RUN_INPUT_TOKENS, DEFAULT_RUN_INPUT_TOKENS)),
            run_output=int(options.get(CONF_RUN_OUTPUT_TOKENS, DEFAULT_RUN_OUTPUT_TOKENS)),
            month_input=int(options.get(CONF_MONTH_INPUT_TOKENS, DEFAULT_MONTH_INPUT_TOKENS)),
            month_output=int(options.get(CONF_MONTH_OUTPUT_TOKENS, DEFAULT_MONTH_OUTPUT_TOKENS)),
            month_cost=float(options[CONF_MONTH_COST_LIMIT]) if options.get(CONF_MONTH_COST_LIMIT) is not None else None,
            price_input_per_1m=float(options[CONF_PRICE_INPUT]) if options.get(CONF_PRICE_INPUT) is not None else None,
            price_output_per_1m=float(options[CONF_PRICE_OUTPUT]) if options.get(CONF_PRICE_OUTPUT) is not None else None,
        )

    def _set_progress(self, stage: str, round_no: int | None = None) -> None:
        """Publish a coarse progress word into coordinator memory (TRAIN-03, D-09, D-17).

        Only while a learning run holds the slot: any other job (or no job) leaves the
        dict untouched. Once the shadow pass has begun (``self._progress_final``) every
        write reads ``final`` and drops the round, so a run never falls back to
        ``prepare`` or ``ask``. A write equal to the current stage/round is skipped, so
        a repair turn inside one round does not re-publish. The dict is a fresh copy
        carrying the run's original ``started_ms``; it is never persisted.
        """
        data = self.coordinator.data or {}
        if data.get("running_job") != "learning":
            return
        if self._progress_final:
            stage = "final"
            round_no = None
        current = data.get("run_progress")
        if (
            isinstance(current, dict)
            and current.get("stage") == stage
            and current.get("round") == round_no
        ):
            return
        c_data = dict(data)
        c_data["run_progress"] = {
            "stage": stage,
            "round": round_no,
            "started_ms": self._run_started_ms,
        }
        self.coordinator.async_set_updated_data(c_data)

    def _publish_running_job(self, value: str | None) -> None:
        """Publish ``running_job`` into coordinator memory (Phase 20, D-18).

        Used by the exclusive stages (back-fill, share bundle, validation), which hold
        the shared slot without starting a learning run. It never touches ``status``
        (precedent: the evidence stage keeps status, ``_async_run_evidence``).
        """
        c_data = dict(self.coordinator.data or {})
        c_data["running_job"] = value
        self.coordinator.async_set_updated_data(c_data)

    def _build_snapshot(self) -> RunSnapshot:
        """Build the run snapshot from the entry; shared by the run, the preview and consent prepare.

        One builder keeps the previewed body and the consent estimate identical to what
        the run sends (WR-07).
        """
        caps = self._build_caps()

        return RunSnapshot(
            base_url=str(settings.data_value(self.entry, CONF_LLM_BASE_URL, "")),
            api_key=str(settings.data_value(self.entry, CONF_LLM_API_KEY, "")),
            model=str(settings.data_value(self.entry, CONF_LLM_MODEL, "")),
            profile=settings.data_value(self.entry, CONF_LLM_PROBE) or {},
            names_flag=bool(settings.option(self.entry, CONF_SHARE_NAMES, False)),
            max_tokens=int(
                settings.option(self.entry, CONF_MAX_TOKENS, DEFAULT_MAX_TOKENS)
            ),
            validated=False,
            caps=caps,
            truncation_guard=bool(
                settings.option(self.entry, CONF_TRUNCATION_GUARD, True)
            ),
        )

    def _metered_channel_rows(
        self, channel_rows: list[tuple[int, str, str, str]]
    ) -> list[tuple[int, str]]:
        """(channel, entity_id) pairs for metered, model-known channels.

        The single copy of the metered-predicate shared by the extract job
        (which needs both the channel list and the masked dicts) and the
        shadow pass (IN-04).
        """
        metered_entity_ids = getattr(self.hub.model, "metered_entity_ids", set())
        return [
            (ch, entity_id)
            for ch, entity_id, _role, kind in channel_rows
            if kind == KIND_METERED and entity_id in metered_entity_ids
        ]

    def _build_extract_job_data(
        self, stage_dir: Path, *, shadow: bool = False
    ) -> tuple[dict[str, Any], dict[str, Any], int]:
        """Build job_extract dict, prepare cache key, and window_end_ms.

        With shadow=True (D-01/D-05) the job learns the household with every
        eligible plug added back and no plug reference lines: both the
        prepare cache key and the job carry holdout_calendar_days =
        SHADOW_HOLDOUT_DAYS and empty metered_channels, and the job
        additionally names the masked channels (channel + entity_id, sorted
        by entity_id) for the shadow_link stage and the D-04 eligibility
        fingerprint. Production callers pass nothing: holdout_days 0,
        holdout_calendar_days 0, metered plugs subtracted, holdout empty.
        """
        channel_rows = self.hub.writer.db.channel_rows()
        self._channel_rows_cache = channel_rows
        # One shared projection of the metered/model-known predicate (IN-04),
        # shaped two ways below.
        metered_rows = self._metered_channel_rows(channel_rows)
        metered_channels = [ch for ch, _entity_id in metered_rows]
        masked_channels = sorted(
            (
                {"channel": ch, "entity_id": entity_id}
                for ch, entity_id in metered_rows
            ),
            key=lambda m: str(m["entity_id"]),
        )
        if shadow:
            holdout_calendar_days = SHADOW_HOLDOUT_DAYS
            job_metered_channels: list[int] = []
        else:
            holdout_calendar_days = 0
            job_metered_channels = metered_channels

        phase_map = {
            CONF_PHASE_L1: "l1",
            CONF_PHASE_L2: "l2",
            CONF_PHASE_L3: "l3",
        }
        phase_opts = {
            role: settings.option(self.entry, conf)
            for conf, role in phase_map.items()
        }
        phase_channels: dict[str, int] = {}
        for ch, entity_id, role, kind in channel_rows:
            if kind == KIND_PHASE:
                for r_name, opt_eid in phase_opts.items():
                    if opt_eid and opt_eid == entity_id:
                        phase_channels[r_name] = ch

        now = dt_util.now()
        today_midnight = dt_util.start_of_local_day(now)
        day_bounds_ms: list[int] = []
        for i in range(RETENTION_DAYS, -1, -1):
            target_date = today_midnight.date() - timedelta(days=i)
            target_dt = datetime.combine(
                target_date, time.min, tzinfo=today_midnight.tzinfo
            )
            local_midnight = dt_util.start_of_local_day(target_dt)
            day_bounds_ms.append(int(round(local_midnight.timestamp() * 1000)))

        first_date = today_midnight.date() - timedelta(days=RETENTION_DAYS)
        first_weekday = first_date.weekday()

        profile_data = getattr(self.hub, "profile_coordinator", None)
        snap_data = profile_data.data if profile_data else None
        if snap_data is not None and getattr(snap_data, "effective_s", None) is not None:
            grid_s = int(round(snap_data.effective_s))
            enabled_types = [t.value for t in snap_data.enabled]
        else:
            grid_s = 30
            enabled_types = [t.value for t in gate(30.0, True)[0]]

        # The prepare cache key is (last day bound, grid_s, enabled types, metered channels, phase channels, holdout_days)
        # and deliberately excludes the names flag and the model, which are applied at request-build time
        # (review 03-06 C4). Do not add names_flag or model here.
        # D-05: the shadow key differs from the production key by
        # holdout_calendar_days and the emptied metered_channels, so a stale
        # 0-holdout split is never served to a shadow extract.
        # Plan 06-09: the production key also carries the session windows, so a
        # new or ended session invalidates a cached extract. Plan 07 adds the
        # dismissals revision (``tombstones_rev``) only when the Store holds
        # tombstones, so a dismissal or restore invalidates a cached extract while
        # a tombstone-free key stays byte-identical.
        session_windows = (
            []
            if shadow
            else self._session_windows_for_extract(channel_rows, day_bounds_ms[-1])
        )
        cache_key = {
            "last_day_bound": day_bounds_ms[-1],
            "grid_s": grid_s,
            "enabled_types": enabled_types,
            "metered_channels": job_metered_channels,
            "phase_channels": phase_channels,
            "holdout_days": 0,
            "holdout_calendar_days": holdout_calendar_days,
            "session_windows": session_windows,
        }

        job_extract = {
            "buffer_path": self.hass.config.path(BUFFER_DIR, BUFFER_FILE),
            "stage_dir": str(stage_dir),
            "grid_s": grid_s,
            "day_bounds_ms": day_bounds_ms,
            "first_weekday": first_weekday,
            "holdout_days": 0,
            "holdout_calendar_days": holdout_calendar_days,
            "train_fraction": 0.7,
            "enabled_event_types": enabled_types,
            "metered_channels": job_metered_channels,
            "phase_channels": phase_channels,
            "masked_channels": masked_channels if shadow else [],
            "session_windows": session_windows,
        }
        if not shadow:
            # DISM-02 (Plan 07): a production job carries the Store's tombstones
            # and the revision they were read at, so the worker excludes a
            # dismissed run from the digest, the refit union and the evidence
            # copy, and stamps the evidence it writes with that revision. The
            # revision also joins the cache key, so a dismissal (or restore)
            # invalidates a cached extract. The shadow pass never carries them
            # (DISM-06: it trains the validation library), and with no tombstones
            # every job and cache key stays byte-identical to before this plan.
            dismissals = getattr(self.hub, "dismissals", None)
            tombstones = dismissals.tombstones() if dismissals is not None else []
            if tombstones:
                job_extract["tombstones"] = tombstones
                job_extract["tombstones_rev"] = dismissals.revision()
                cache_key["tombstones_rev"] = job_extract["tombstones_rev"]
        return job_extract, cache_key, day_bounds_ms[-1]

    def _session_windows_for_extract(
        self, channel_rows: Sequence[tuple[int, str, str, str]], window_end_ms: int
    ) -> list[dict[str, Any]]:
        """Build the extract job's session_windows (Plan 06-09; REV-04, D-25/D-12).

        One entry per session whose plug has a session channel and whose target
        still resolves, so every session plug is subtracted only inside its own
        window and every candidate-target window becomes a labelled plug
        reference line (D-12). The window end is the record's end_ts or the
        job's window end; the key starts at worker.SESSION_KEY_BASE so it can
        never collide with a buffer channel id; the label is the resolved
        target's display name, derived from the record, never from the plug
        entity (D-09, SC3). Runs in the executor (reads the channels table
        cached in the caller).
        """
        review = self.review
        sessions = review.sessions
        if not sessions:
            return []
        session_channels = {
            str(entity_id): int(ch)
            for ch, entity_id, _role, kind in channel_rows
            if kind == KIND_SESSION
        }
        if not session_channels:
            return []
        decisions = review.decisions
        devices = getattr(self.hub, "devices", None)

        def _lookup(device_uuid: str) -> Any:
            return devices.record(device_uuid) if devices is not None else None

        windows: list[dict[str, Any]] = []
        for index, record in enumerate(sessions):
            plug = str(record.get("plug_entity_id") or "")
            channel = session_channels.get(plug)
            if channel is None:
                continue
            resolved = resolve_session_target(record, decisions, _lookup)
            if resolved is None:
                continue
            target_kind, ident = resolved
            start_ms = _parse_iso_ms(record.get("start_ts"))
            if start_ms is None:
                continue
            end_ts = record.get("end_ts")
            end_ms = _parse_iso_ms(end_ts) if end_ts else window_end_ms
            if end_ms is None or end_ms <= start_ms:
                continue
            windows.append(
                {
                    "channel": channel,
                    "key": SESSION_KEY_BASE + index,
                    "start_ms": int(start_ms),
                    "end_ms": int(end_ms),
                    "target_kind": str(target_kind),
                    "label": self._session_window_label(target_kind, ident),
                }
            )
        return windows

    def _session_window_label(self, target_kind: str, ident: str) -> str:
        """Return a session window's label: the resolved target's display name.

        Derived from the resolved identity (the final candidate after any
        merged_into chain, or the surviving device), so an earlier session's
        line keeps its target's name after the plug moves on (D-09, SC3).
        """
        if target_kind == "device":
            devices = getattr(self.hub, "devices", None)
            record = devices.record(ident) if devices is not None else None
            return str((record or {}).get("name") or ident)
        for candidate in self.candidates:
            if candidate.get("signature_id") == ident:
                return self._display_name(candidate)
        decision = self.review.decisions.get(ident) or {}
        return str(decision.get("name") or ident)

    def _plug_session_labels(self) -> dict[int, str]:
        """Map each session window key to its label for _plug_names (Plan 06-09).

        Recomputed from the same ReviewStore sessions the extract job used, so
        the key (SESSION_KEY_BASE + index) matches the job's entry. Only used
        when the share-names flag is on, like the metered plug names.
        """
        sessions = self.review.sessions
        if not sessions:
            return {}
        channel_rows = self._channel_rows_cache
        if channel_rows is None:
            try:
                channel_rows = self.hub.writer.db.channel_rows()
            except RuntimeError:
                channel_rows = []
        session_channels = {
            str(entity_id)
            for _ch, entity_id, _role, kind in channel_rows
            if kind == KIND_SESSION
        }
        devices = getattr(self.hub, "devices", None)

        def _lookup(device_uuid: str) -> Any:
            return devices.record(device_uuid) if devices is not None else None

        labels: dict[int, str] = {}
        for index, record in enumerate(sessions):
            plug = str(record.get("plug_entity_id") or "")
            if plug not in session_channels:
                continue
            resolved = resolve_session_target(record, self.review.decisions, _lookup)
            if resolved is None:
                continue
            labels[SESSION_KEY_BASE + index] = self._session_window_label(
                resolved[0], resolved[1]
            )
        return labels

    def build_context_job(self) -> dict[str, Any]:
        """Build the capture channel context, executor only.

        Must run in the executor: it delegates to _build_extract_job_data,
        which reads the buffer's channel rows through SQLite (a blocking call)
        and reads the profile coordinator's snapshot. Returns the six keys the
        capture snap needs: buffer_path, grid_s, enabled_event_types,
        metered_channels, phase_channels and session_windows.
        """
        job_extract, _cache_key, _window_end_ms = self._build_extract_job_data(
            Path(self.hass.config.path(BUFFER_DIR, LEARNING_DIR))
        )
        return {
            "buffer_path": job_extract["buffer_path"],
            "grid_s": job_extract["grid_s"],
            "enabled_event_types": job_extract["enabled_event_types"],
            "metered_channels": job_extract["metered_channels"],
            "phase_channels": job_extract["phase_channels"],
            "session_windows": job_extract["session_windows"],
        }

    def build_window_job(self, stage_dir: Path) -> dict[str, Any]:
        """Build a window-only job (buffer_path, grid_s, day_bounds_ms, enabled_event_types, phase_channels).

        Reads the buffer DB through _build_extract_job_data and therefore must
        run in the executor. Written-down side effect: _build_extract_job_data
        overwrites self._channel_rows_cache with the current channel rows; that
        is harmless because every learning run and rescore refreshes the cache
        before reading it.
        """
        job_extract, _cache_key, _window_end_ms = self._build_extract_job_data(stage_dir)
        return {
            "buffer_path": job_extract["buffer_path"],
            "grid_s": job_extract["grid_s"],
            "day_bounds_ms": job_extract["day_bounds_ms"],
            "enabled_event_types": job_extract["enabled_event_types"],
            "phase_channels": job_extract["phase_channels"],
        }

    async def async_run_exclusive_stage(
        self, stage: str, job_path: Path | str, *, lease: object | None = None
    ) -> dict[str, Any]:
        """Run one worker stage through the shared single-flight job slot.

        Raises ServiceValidationError already_running while a learning run,
        rescore, refit or another stage holds the slot. The slot is released
        before queueing a follow-up refit (release-before-follow-up, P4-12).

        ``lease`` (Phase 20, T-20-36) is the caller's panel-validation slot lease:
        the busy check refuses while stopped, while a start is pending, while an
        active run_task exists, or while a stored lease that is NOT the caller's is
        held — so the lease holder's own two stages pass while every other caller is
        refused.
        """
        if (
            self._stopped
            or self._start_pending
            or self._run_task_live()
            or (self._slot_lease is not None and self._slot_lease is not lease)
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="already_running",
            )
        # D-18: name the holder in running_job (back-fill / bundle / validation) after
        # the busy check and before the task exists, so a racing reader never sees the
        # slot held with running_job None. Cleared in the finally, before the follow-ups.
        job = _EXCLUSIVE_STAGE_JOBS.get(stage)
        if job is not None:
            self._publish_running_job(job)
        task = self.entry.async_create_background_task(
            self.hass,
            self._async_run_stage(stage, job_path),
            f"powerguesser_{stage}",
        )
        self.run_task = task
        try:
            return await task
        finally:
            if self.run_task is task:
                self.run_task = None
            if job is not None and (
                self.coordinator.data or {}
            ).get("running_job") == job:
                self._publish_running_job(None)
            await self._async_maybe_refit()
            await self._async_maybe_evidence()

    async def async_start_exclusive_stage(
        self,
        stage: str,
        job_path: Path | str,
        *,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> asyncio.Task[Any]:
        """Start one worker stage under the slot and return at once (Phase 15, D-08).

        The synchronous sibling of :meth:`async_run_exclusive_stage`: it makes the
        same ``_job_active``/``_stopped`` check BEFORE any await (so the busy
        refusal reaches the websocket caller before the response) and creates ONE
        background task, registered as ``self.run_task``, which it returns instead
        of awaiting. The inner runner checks the stage's required outputs, awaits
        the refit then evidence follow-ups one after the other in its ``finally``
        (skipping them after a cancel, so a cancelled stage frees the slot at
        once), and clears ``self.run_task`` (only while it is still this task) and
        ``self._stage_progress`` after the stage returned — so every progress line
        is delivered before the clear and none arrives after the job ended. It
        stores ``on_progress`` in ``self._stage_progress`` for ``_read_stdout``.
        ``_async_run_stage``'s signature is never widened (the in-process test
        fixture monkeypatches exactly ``(self, stage, job_path)``).
        """
        if self._job_active() or self._stopped:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="already_running",
            )
        # D-18: name the holder in running_job, same synchronous region as the task
        # creation. The clear below must not depend on ``started``: with the eager task
        # factory the runner can run to completion before the create call returns.
        job = _EXCLUSIVE_STAGE_JOBS.get(stage)
        if job is not None:
            self._publish_running_job(job)
        self._stage_progress = on_progress
        # A one-element holder instead of a closure over the task name: with an
        # eager task factory (HA sets asyncio.eager_task_factory) `_runner` can
        # run to completion before the create call returns, so a bare
        # `current_task` reference in its finally would raise NameError (#15-03).
        started: list[asyncio.Task[Any]] = []

        async def _runner() -> dict[str, Any]:
            cancelled = False
            try:
                outputs = await self._async_run_stage(stage, job_path)
            except asyncio.CancelledError:
                cancelled = True
                raise
            finally:
                if started and self.run_task is started[0]:
                    self.run_task = None
                self._stage_progress = None
                # Clear running_job only while it still holds THIS stage's value, so a
                # follow-up job's own value is never clobbered. Independent of `started`.
                if job is not None and (
                    self.coordinator.data or {}
                ).get("running_job") == job:
                    self._publish_running_job(None)
            outputs = _require_outputs(stage, outputs)
            if not cancelled and not self._stopped:
                await self._async_maybe_refit()
                await self._async_maybe_evidence()
            return outputs

        task = self.entry.async_create_background_task(
            self.hass, _runner(), f"powerguesser_{stage}"
        )
        started.append(task)
        self.run_task = task
        return task

    def build_backfill_channels(self, window_end_ms: int) -> dict[str, Any]:
        """Build the capture channel context for a back-fill job (Phase 15, executor only).

        Modelled on :meth:`build_context_job`: it calls ``_build_extract_job_data``
        the same way (which reads the buffer's channel rows through SQLite, a
        blocking call) and copies exactly ``buffer_path``, ``metered_channels`` and
        ``phase_channels``, so no ``tombstones`` key can reach the back-fill job
        (BKF-05). ``session_windows`` comes from :meth:`_backfill_session_windows`
        over the cache the call above just refreshed, never from the extract job's
        own windows (those follow the current target resolution and include
        device-target windows that live never subtracted).
        """
        job_extract, _cache_key, _window_end_ms = self._build_extract_job_data(
            Path(self.hass.config.path(BUFFER_DIR, LEARNING_DIR))
        )
        return {
            "buffer_path": job_extract["buffer_path"],
            "metered_channels": job_extract["metered_channels"],
            "phase_channels": job_extract["phase_channels"],
            "session_windows": self._backfill_session_windows(
                self._channel_rows_cache or [], window_end_ms
            ),
        }

    def _backfill_session_windows(
        self,
        channel_rows: Sequence[tuple[int, str, str, str]],
        window_end_ms: int,
    ) -> list[dict[str, Any]]:
        """Session windows the live replay subtracted (Phase 15, D-20).

        One ``{channel, start_ms, end_ms}`` per record of ``self.review.sessions``
        whose recorded ``target_kind`` is ``"candidate"`` (the target live resolved
        when the session started; a later confirm, merge or dismissal requests no
        hub rebuild, so live kept subtracting the plug until the session ended) and
        whose ``plug_entity_id`` has a ``KIND_SESSION`` channel in ``channel_rows``.
        ``end_ms`` is ``min(end_ts, window_end_ms)`` for an ended session; for an
        open session (``end_ts`` null) it is ``min(planned_end_ts, window_end_ms)``
        when ``planned_end_ts`` is set, else ``window_end_ms`` — live's
        ``active_sessions`` stops subtracting an open session once its planned end
        has passed, even when HA was stopped at that time and never wrote
        ``end_ts``. A window is kept only when ``start_ms < end_ms``; the list is
        sorted by ``(channel, start_ms, end_ms)``.
        """
        sessions = self.review.sessions
        if not sessions:
            return []
        session_channels = {
            str(entity_id): int(ch)
            for ch, entity_id, _role, kind in channel_rows
            if kind == KIND_SESSION
        }
        if not session_channels:
            return []
        windows: list[dict[str, Any]] = []
        for record in sessions:
            if str(record.get("target_kind")) != "candidate":
                continue
            plug = str(record.get("plug_entity_id") or "")
            channel = session_channels.get(plug)
            if channel is None:
                continue
            start_ms = _parse_iso_ms(record.get("start_ts"))
            if start_ms is None:
                continue
            end_ts = record.get("end_ts")
            if end_ts:
                end_ms = _parse_iso_ms(end_ts)
            else:
                planned = record.get("planned_end_ts")
                planned_ms = _parse_iso_ms(planned) if planned else None
                end_ms = planned_ms if planned_ms is not None else window_end_ms
            if end_ms is None:
                continue
            end_ms = min(int(end_ms), int(window_end_ms))
            if start_ms >= end_ms:
                continue
            windows.append(
                {"channel": int(channel), "start_ms": int(start_ms), "end_ms": int(end_ms)}
            )
        windows.sort(key=lambda w: (w["channel"], w["start_ms"], w["end_ms"]))
        return windows

    def _plug_names(
        self,
        meta: Mapping[str, Any],
        channel_rows: Sequence[tuple[int, str, str, str]] | None = None,
    ) -> dict[str, str]:
        """Map each pN plug id to its entity display name.

        Plan 06-09: a synthetic session-window key at or above
        worker.SESSION_KEY_BASE maps to that window's resolved target label
        instead of a plug entity name, so a candidate session's reference line
        is named after the target from the record, never after the plug (D-09).
        """
        if channel_rows is None:
            if self._channel_rows_cache is not None:
                channel_rows = self._channel_rows_cache
            else:
                try:
                    channel_rows = self.hub.writer.db.channel_rows()
                except RuntimeError:
                    channel_rows = []
        ch_to_entity = {ch: entity_id for ch, entity_id, role, kind in channel_rows}
        window_labels = self._plug_session_labels()
        names: dict[str, str] = {}
        for pid, ch_id in meta.get("plugs", {}).items():
            try:
                ch_int = int(ch_id)
            except (TypeError, ValueError):
                continue
            if ch_int >= SESSION_KEY_BASE:
                label = window_labels.get(ch_int)
                if label:
                    names[pid] = label
                continue
            entity_id = ch_to_entity.get(ch_int)
            if entity_id:
                state = self.hass.states.get(entity_id)
                if state is not None and state.name:
                    names[pid] = state.name
        return names

    async def _async_prepare(
        self, snapshot: RunSnapshot | None = None
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Run or reuse extract stage in prepare directory and return (digest, meta).

        Concurrent callers are serialised, so the second one reuses the first one's
        cached extract instead of racing it on the same files.
        """
        async with self._prepare_lock:
            return await self._async_prepare_unlocked()

    async def _async_prepare_unlocked(self) -> tuple[dict[str, Any], dict[str, Any]]:
        """Run or reuse the extract stage in the prepare directory (caller holds the lock)."""
        prepare_dir = Path(
            self.hass.config.path(BUFFER_DIR, LEARNING_DIR, PREPARE_DIR)
        )

        def _check_cached_or_prepare_job() -> tuple[
            dict[str, Any] | None,
            dict[str, Any] | None,
            Path | None,
            dict[str, Any],
        ]:
            job_extract, cache_key, _ = self._build_extract_job_data(prepare_dir)
            key_file = prepare_dir / "key.json"
            digest_file = prepare_dir / "digest.json"
            meta_file = prepare_dir / "digest_meta.json"

            if key_file.exists() and digest_file.exists() and meta_file.exists():
                try:
                    with open(key_file, "r", encoding="utf-8") as f:
                        cached_key = json.load(f)
                    if cached_key == cache_key:
                        with open(digest_file, "r", encoding="utf-8") as f:
                            digest = json.load(f)
                        with open(meta_file, "r", encoding="utf-8") as f:
                            meta = json.load(f)
                        return digest, meta, None, cache_key
                except Exception:
                    pass

            prepare_dir.mkdir(parents=True, exist_ok=True)
            job_path = prepare_dir / "job_extract.json"
            job_path.write_text(json.dumps(job_extract, indent=2), encoding="utf-8")
            return None, None, job_path, cache_key

        digest, meta, job_path, cache_key = await self.hass.async_add_executor_job(
            _check_cached_or_prepare_job
        )

        if digest is not None and meta is not None:
            return digest, meta

        assert job_path is not None
        await self._async_run_stage("extract", job_path)

        def _save_key_and_read_results() -> tuple[dict[str, Any], dict[str, Any]]:
            digest_file = prepare_dir / "digest.json"
            meta_file = prepare_dir / "digest_meta.json"
            key_file = prepare_dir / "key.json"

            with open(digest_file, "r", encoding="utf-8") as f:
                d = json.load(f)
            with open(meta_file, "r", encoding="utf-8") as f:
                m = json.load(f)

            key_file.write_text(json.dumps(cache_key, indent=2), encoding="utf-8")
            return d, m

        return await self.hass.async_add_executor_job(_save_key_and_read_results)

    def _round1_request(
        self,
        snapshot: RunSnapshot,
        digest: Mapping[str, Any],
        names: Mapping[str, str] | None,
        *,
        with_examples: bool = True,
    ) -> tuple[dict[str, Any], ExampleSelection]:
        """Build the one round-1 body shared by preview, consent prepare and the run.

        D-06 (refined 2026-11-27): captures are read fresh from the capture manager at
        every call and stay out of the cached worker digest and the prepare-cache key,
        so the preview body is byte-identical to the run's first sent body. With no
        captures (or ``with_examples=False``, the shadow pass) the body is
        byte-identical to the capture-free request.
        """
        rows: list[dict[str, Any]] = []
        captures = getattr(self.hub, "captures", None)
        if with_examples and captures is not None:
            rows = captures.example_rows()
        selection = select_examples(
            rows,
            digest=digest,
            names_flag=snapshot.names_flag,
            max_bytes=example_budget_bytes(snapshot.caps.run_input),
            max_count=EXAMPLE_MAX_COUNT,
        )
        body = prompts.build_request(
            digest,
            model=snapshot.model,
            profile=snapshot.profile,
            max_tokens=snapshot.max_tokens,
            names=names,
            examples=selection.text,
        )
        return body, selection

    async def async_preview_payload(self) -> dict[str, Any]:
        """Return the exact request body the next learning run will send."""
        base_url = settings.data_value(self.entry, CONF_LLM_BASE_URL)
        probe = settings.data_value(self.entry, CONF_LLM_PROBE)
        if not base_url or not probe:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="no_endpoint",
            )

        snapshot = self._build_snapshot()

        try:
            digest, meta = await self._async_prepare(snapshot)
        except Exception as err:
            _LOGGER.warning("Prepare stage failed for preview: %s", err)
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="preview_unavailable",
                translation_placeholders={"reason": str(err)},
            ) from err

        names: dict[str, str] | None = None
        if snapshot.names_flag:
            channel_rows = await self.hass.async_add_executor_job(
                self.hub.writer.db.channel_rows
            )
            self._channel_rows_cache = channel_rows
            names = self._plug_names(meta, channel_rows)

        body, selection = self._round1_request(snapshot, digest, names)

        n_bytes = payload_bytes(body)
        return {
            "url": f"{snapshot.base_url}/chat/completions",
            "body": body,
            "bytes": n_bytes,
            "estimated_input_tokens": estimate_tokens(n_bytes),
            "max_tokens": snapshot.max_tokens,
            "entity_names_included": bool(names),
            "captures_left_out": selection.left_out,
        }

    def visible_candidates(self) -> list[dict[str, Any]]:
        """Return visible candidates excluding dismissed, suppressed, merged or owned candidates.

        Owned signatures (confirmed or retired devices, incl. aliases) are never
        offered as candidates: Review contract C1, asserted by
        tests/ha/test_device_confirm.py::test_confirmed_candidate_leaves_review_list.

        Unconfirmed device records (deleted devices, D-05) re-appear as ordinary
        candidates keyed by their signature id, built from the device record's
        active artefact, when the current run's candidates do not already list
        them — so a deleted device can always be re-confirmed.
        """
        decisions = self.review.decisions
        devices = getattr(self.hub, "devices", None)
        owned = devices.owned_signature_ids() if devices is not None else set()
        # D-07: the pending-merge marker is authoritative — a signature held by
        # a marker is hidden from Review even when a learning run re-emits it.
        pending_merge = (
            devices.pending_merge_signatures() if devices is not None else set()
        )
        stored = list(self.candidates)
        if devices is not None:
            stored_sigs = {c.get("signature_id") for c in stored}
            for cand in devices.unconfirmed_candidates():
                sig_id = cand.get("signature_id", "")
                if sig_id and sig_id not in stored_sigs and sig_id not in owned:
                    stored.append(cand)
        # Capture previews (CAP-09, Plan 08-01) are derived at read time from the
        # capture records, never written into the candidates Store (which every
        # run and rescore rewrites wholesale). A preview is skipped when a stored
        # candidate already carries its signature id or when it is owned.
        captures = getattr(self.hub, "captures", None)
        if captures is not None:
            stored_sigs = {c.get("signature_id") for c in stored}
            for cand in captures.preview_candidates():
                sig_id = cand.get("signature_id", "")
                if sig_id and sig_id not in stored_sigs and sig_id not in owned:
                    stored.append(cand)
        visible: list[dict[str, Any]] = []
        for c in stored:
            ident = c.get("identity") or {}
            if ident.get("status") in ("suppressed", "merged"):
                continue
            sig_id = c.get("signature_id", "")
            if sig_id in owned:
                continue
            if sig_id in pending_merge:
                continue
            dec = decisions.get(sig_id)
            if dec and dec.get("status") in ("dismissed", "merged"):
                continue
            visible.append(c)

        def _sort_key(cand: dict[str, Any]) -> tuple[float, str]:
            scores = cand.get("scores") or {}
            train = scores.get("train") or {}
            share = float(train.get("share") or 0.0)
            return (-share, str(cand.get("signature_id", "")))

        visible.sort(key=_sort_key)
        return visible

    @property
    def candidates_created_at(self) -> str | None:
        """Creation time of the stored candidates record (read-only, D-18)."""
        rec = self._candidates_record
        created = rec.get("created") if rec else None
        return str(created) if created else None

    @property
    def candidates_validated(self) -> bool | None:
        """Validated flag of the stored candidates record (read-only, D-18)."""
        rec = self._candidates_record
        if rec is None:
            return None
        validated = rec.get("validated")
        return bool(validated) if validated is not None else None

    def display_name(self, candidate: dict[str, Any]) -> str:
        """Public display name for a candidate (review insight re-resolution).

        A thin public alias of ``_display_name`` so other modules do not couple to
        the private name; the precedence rule itself is documented there.
        """
        return self._display_name(candidate)

    def session_target_active(self, kind: str, ident: str) -> bool:
        """Public alias of ``_session_target_active`` for the panel read side (D-09, D-11).

        A thin public wrapper so ``panel_api`` does not call a private name; the
        read-time rule itself is documented on the private method.
        """
        return self._session_target_active(kind, ident)

    def _display_name(self, candidate: dict[str, Any]) -> str:
        """Display name without merge info: decision name, else label.

        The review list, the Confirm pre-fill and the rename pre-fill all follow
        the learning run's latest label: a re-run has more data behind its guess,
        so that is what the user should see and be offered. A user-given decision
        name still wins. The first-ever label stays stored on the candidate as
        first_label (carry-over in _apply_first_labels is unchanged) and is
        surfaced as history in the rename dialog, not as the display name —
        this supersedes the D-18 display precedence.
        """
        sig_id = candidate.get("signature_id", "")
        dec = self.review.decisions.get(sig_id)
        return (
            (dec.get("name") if dec else None)
            or candidate.get("label")
            or "Unknown"
        )

    def _apply_first_labels(self, library: list[dict[str, Any]]) -> None:
        """Set first_label on every artefact dict of a freshly compiled library (D-18).

        A candidate matched across learning runs keeps the label it first had as
        first_label: provenance shown as history in the rename dialog ("First seen
        as: …"), never the display name — display follows the latest label
        (decision name > label; supersedes the D-18 display precedence).
        Precedence: the prior stored candidate's first_label, else its label,
        else the label stored on the review decision record at decision time,
        else the artefact's own label. New identities get first_label = their
        own label. Read-only over the review Store: this helper must never
        write it (REV-01).
        """
        priors = {c.get("signature_id"): c for c in self.candidates}
        decisions = self.review.decisions
        for art in library:
            sig_id = art.get("signature_id")
            first_label: Any = None
            prior = priors.get(sig_id)
            if prior is not None:
                first_label = prior.get("first_label")
                if first_label is None:
                    first_label = prior.get("label")
            if first_label is None:
                dec = decisions.get(sig_id)
                if dec is not None:
                    first_label = dec.get("label")
            if first_label is None:
                first_label = art.get("label")
            if first_label is not None:
                art["first_label"] = first_label

    async def _route_device_matches(
        self, library: list[dict[str, Any]], run_id: str, created: str
    ) -> None:
        """Route a run's matched artefacts into device update proposals (D-11).

        Runs right after _apply_first_labels at every library save: a run
        artefact whose signature id belongs to a confirmed device and whose
        detection (grid or states) differs from the device's active version
        becomes the device's pending_proposal only when its D-17 proposal_gate
        passed (the worker replayed it no worse than the frozen active version
        on the run's validation block). A differing artefact with a failing gate,
        or with no gate (a device confirmed while the run was in flight), is not
        offered: learning records validation.last_rejected_proposal with both
        scores, the basis and the reason for diagnosis only. Identical states on
        the same grid store nothing. Retired and unconfirmed devices never get proposals
        (device_for_signature only resolves confirmed records), and a matched
        artefact never changes the device's parameters — only the user's
        explicit Accept does (T-04-20). The artefact stays in the stored
        library: visible_candidates already hides owned signatures from
        Review.
        """
        devices = getattr(self.hub, "devices", None)
        if devices is None:
            return
        now = dt_util.utcnow().isoformat()
        for art in library:
            sig_id = art.get("signature_id")
            if not sig_id:
                continue
            dev_uuid = devices.device_for_signature(str(sig_id))
            if dev_uuid is None:
                continue
            if not devices.active_version_differs(dev_uuid, art):
                continue
            gate = art.get("proposal_gate")
            if isinstance(gate, Mapping) and gate.get("passed") is True:
                await devices.async_set_proposal(
                    dev_uuid, art, run_id=run_id, proposed_at=now, trained_at=created
                )
                continue
            if isinstance(gate, Mapping):
                info = {
                    "run_id": run_id,
                    "rejected_at": now,
                    "proposed_S": gate.get("proposed_S"),
                    "active_S": gate.get("active_S"),
                    "basis": gate.get("basis"),
                    # D-10 gate scope: a capture-excluded gate that emptied the
                    # validation block carries its own reason
                    # (insufficient_validation); a capture-free gate carries no
                    # reason key, so its record stays "worse_than_active".
                    "reason": gate.get("reason") or "worse_than_active",
                }
            else:
                info = {
                    "run_id": run_id,
                    "rejected_at": now,
                    "proposed_S": None,
                    "active_S": None,
                    "basis": None,
                    "reason": "not_gated",
                }
            await devices.async_record_rejected_proposal(dev_uuid, info)

    def _capture_refit_devices(self) -> tuple[list[dict[str, Any]], str]:
        """Build the capture_refit job devices and the snapshot (D-09/CAP-13).

        A plain synchronous method (never a coroutine): the first statement
        takes the snapshot time and the device capture list is read in the same
        step with no await in between, so ``snapshot_at`` is never later than the
        read (T-09-26). A capture is eligible for a device's refit when it is not
        already in the active version's provenance ``capture_ids`` and its
        ``resolved_at`` is not earlier than that version's
        ``captures_snapshot_at`` (else its ``trained_at``); captures already in
        the pending capture proposal's ``capture_ids`` are skipped, so a run whose
        eligible captures are all already pending produces no entry at all
        (D-09).

        Returns ``(device entries, snapshot_at)``: one entry per device with at
        least one new eligible capture, shaped for 09-05's capture_refit job.
        """
        snapshot_at = dt_util.utcnow().isoformat()
        devices_mgr = getattr(self.hub, "devices", None)
        captures = getattr(self.hub, "captures", None)
        if devices_mgr is None or captures is None:
            return [], snapshot_at
        by_device = captures.clean_device_captures()
        entries: list[dict[str, Any]] = []
        for dev_uuid in sorted(by_device):
            rec = devices_mgr.record(dev_uuid)
            if rec is None or rec.get("status") != "confirmed":
                continue
            artefact, active_v = devices_mgr.active_artefact_and_version(dev_uuid)
            if artefact is None:
                continue
            consumed: set[str] = set()
            floor: str | None = None
            for version in rec.get("versions") or []:
                if not isinstance(version, Mapping) or version.get("v") != active_v:
                    continue
                prov = version.get("artefact")
                prov = prov.get("provenance") if isinstance(prov, Mapping) else None
                if isinstance(prov, Mapping):
                    consumed = {str(c) for c in (prov.get("capture_ids") or [])}
                    snap = prov.get("captures_snapshot_at")
                    if isinstance(snap, str) and snap:
                        floor = snap
                if floor is None:
                    trained = version.get("trained_at")
                    if isinstance(trained, str) and trained:
                        floor = trained
                break
            pending = rec.get("pending_proposal")
            pending_ids: set[str] = set()
            if isinstance(pending, Mapping):
                pending_ids = {str(c) for c in (pending.get("capture_ids") or [])}
            new_caps: list[dict[str, Any]] = []
            for cap in by_device[dev_uuid]:
                cid = str(cap.get("capture_id") or "")
                if not cid or cid in consumed or cid in pending_ids:
                    continue
                resolved_at = cap.get("resolved_at")
                if (
                    floor is not None
                    and isinstance(resolved_at, str)
                    and resolved_at < floor
                ):
                    continue
                new_caps.append(
                    {
                        "capture_id": cid,
                        "rise_ms": cap.get("rise_ms"),
                        "fall_ms": cap.get("fall_ms"),
                        "features": cap.get("features"),
                    }
                )
            if not new_caps:
                continue
            entries.append(
                {
                    "device_uuid": dev_uuid,
                    "signature_id": str(rec.get("signature_id") or ""),
                    "current": dict(artefact),
                    "captures": new_caps,
                }
            )
        return entries, snapshot_at

    async def _async_capture_proposals(
        self, stage_dir: Path, run_id: str, created: str, validated: bool
    ) -> None:
        """Run 09-05's capture_refit stage for the eligible device captures (D-09).

        Called right after every ``_route_device_matches`` save, so a capture
        proposal from this run supersedes an LLM one with the same run id (a
        newer gated proposal wins, D-09). The device list is built by the
        synchronous ``_capture_refit_devices`` (snapshot and read in one step,
        T-09-26) and no job is written without an eligible capture. A gated
        result becomes the device's pending proposal (source "capture", with its
        capture ids and the snapshot); a worse_than_active or
        insufficient_validation result is recorded as
        ``validation.last_rejected_proposal`` with source "capture"; a
        no_change or program_not_supported result logs at debug; an error result
        (that device failed in the worker) logs a warning. The whole call
        is isolated: a stage failure logs a warning and never fails or
        fail-marks the learning run (T-09-18).
        """
        devices = getattr(self.hub, "devices", None)
        captures = getattr(self.hub, "captures", None)
        if devices is None or captures is None:
            return
        try:
            entries, snapshot_at = self._capture_refit_devices()
            if not entries:
                return
            job = {
                "stage_dir": str(stage_dir),
                "validated": bool(validated),
                "captures_snapshot_at": snapshot_at,
                "capture_windows": captures.holdout_windows(),
                "devices": entries,
                # DET-13 (D-31): the worker re-grids on the run grid only when
                # the HA side measured it.
                "grid_measured": not self._learning_interval_assumed(),
            }
            job_path = stage_dir / "capture_refit_job.json"

            def _write_capture_job() -> None:
                job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")

            await self.hass.async_add_executor_job(_write_capture_job)
            res = _require_outputs(
                "capture_refit",
                await self._async_run_stage("capture_refit", job_path),
            )
            result_path = str(res["result"])

            def _read_capture_result() -> dict[str, Any]:
                with open(result_path, "r", encoding="utf-8") as f:
                    return json.load(f)

            result = await self.hass.async_add_executor_job(_read_capture_result)
            now = dt_util.utcnow().isoformat()
            for entry in result.get("devices", []):
                try:
                    await self._async_apply_capture_entry(
                        entry,
                        devices=devices,
                        run_id=run_id,
                        created=created,
                        now=now,
                        snapshot_at=snapshot_at,
                    )
                except Exception:  # noqa: BLE001 - one entry never costs the others
                    _LOGGER.warning(
                        "capture_refit entry for device %s skipped",
                        (entry.get("device_uuid") or "?")
                        if isinstance(entry, Mapping)
                        else "?",
                        exc_info=True,
                    )
        except Exception:  # noqa: BLE001 - a failing refit never fails the run
            _LOGGER.warning(
                "capture_refit stage failed; the learning run continues",
                exc_info=True,
            )

    async def _async_apply_capture_entry(
        self,
        entry: Mapping[str, Any],
        *,
        devices: Any,
        run_id: str,
        created: str,
        now: str,
        snapshot_at: str,
    ) -> None:
        """Store what one capture_refit result entry says about its device."""
        dev_uuid = str(entry.get("device_uuid") or "")
        if not dev_uuid:
            return
        reason = entry.get("reason")
        if (
            reason == "gated"
            and entry.get("passed") is True
            and isinstance(entry.get("artefact"), Mapping)
        ):
            # T-09-16: the artefact crosses the process boundary back only
            # through SignatureArtefact.from_dict; the gate verdict is
            # re-attached so the device detail reads one key for both origins.
            art = SignatureArtefact.from_dict(entry["artefact"]).to_dict()
            gate = entry["artefact"].get("proposal_gate")
            if isinstance(gate, Mapping):
                art["proposal_gate"] = dict(gate)
            await devices.async_set_proposal(
                dev_uuid,
                art,
                run_id=run_id,
                proposed_at=now,
                trained_at=created,
                source="capture",
                capture_ids=list(entry.get("capture_ids") or []),
                captures_snapshot_at=snapshot_at,
            )
        elif reason in ("worse_than_active", "insufficient_validation"):
            await devices.async_record_rejected_proposal(
                dev_uuid,
                {
                    "run_id": run_id,
                    "rejected_at": now,
                    "proposed_S": entry.get("proposed_S"),
                    "active_S": entry.get("active_S"),
                    "basis": entry.get("basis"),
                    "reason": reason,
                    "source": "capture",
                },
            )
        elif reason in ("no_change", "program_not_supported"):
            _LOGGER.debug("capture_refit for device %s: %s", dev_uuid, reason)
        elif reason == "error":
            _LOGGER.warning(
                "capture_refit for device %s failed in the worker: %s",
                dev_uuid,
                entry.get("error"),
            )

    def _range_refit_devices(self) -> list[dict[str, Any]]:
        """Build the range_refit job devices (DET-07, D-23).

        A confirmed switched device whose active artefact holds at least one
        legacy phase-gated state (a ``phase_share`` and no ``share_basis``
        stamp, D-01) and which has no pending proposal: at most one pending
        proposal per device (D-23), so a device with any pending proposal -
        including one stored earlier in the same run by
        ``_route_device_matches`` or ``_async_capture_proposals`` - is skipped.

        Called only inside ``_async_range_refit_proposals``, never at
        extract-job build time, so this run's routed and capture proposals are
        already stored and visible. Devices come back in uuid order.
        """
        devices_mgr = getattr(self.hub, "devices", None)
        if devices_mgr is None:
            return []
        uuids = sorted(
            str(entry.get("device_uuid") or "")
            for entry in devices_mgr.confirmed_entries()
        )
        entries: list[dict[str, Any]] = []
        for dev_uuid in uuids:
            if not dev_uuid:
                continue
            rec = devices_mgr.record(dev_uuid)
            if not isinstance(rec, Mapping) or rec.get("status") != "confirmed":
                continue
            if rec.get("pending_proposal"):
                continue
            artefact, _active_v = devices_mgr.active_artefact_and_version(dev_uuid)
            if not isinstance(artefact, Mapping):
                continue
            if artefact.get("kind") != "switched":
                continue
            states = artefact.get("states") or []
            has_legacy_state = any(
                isinstance(state, Mapping)
                and state.get("phase_share") is not None
                and state.get("share_basis") is None
                for state in states
            )
            if not has_legacy_state:
                continue
            entries.append(
                {
                    "device_uuid": dev_uuid,
                    "signature_id": str(
                        rec.get("signature_id") or artefact.get("signature_id") or ""
                    ),
                    "current": dict(artefact),
                }
            )
        return entries

    async def _async_range_refit_proposals(
        self, stage_dir: Path, run_id: str, created: str, validated: bool
    ) -> None:
        """Run the range_refit stage for legacy phase-gated devices (DET-07, D-23).

        Called right after ``_async_capture_proposals`` at the shared commit
        tail, so the device list (built inside this call by
        ``_range_refit_devices``) already sees every proposal stored earlier in
        this run. A gated result becomes the device's pending proposal
        (source "phase_range", trained at the run's ``created``) only after the
        device record is re-read and found to hold no pending proposal - a
        proposal stored while the stage ran is never superseded. The artefact
        crosses the process boundary only through
        ``SignatureArtefact.from_dict(...).to_dict()`` with its gate verdict
        re-attached. A worse_than_active or insufficient_validation result is
        recorded through ``async_record_rejected_proposal`` with source
        "phase_range"; a no-proposal reason logs at debug. The whole call is
        isolated: a stage failure logs a warning and never fails the learning
        run.
        """
        devices = getattr(self.hub, "devices", None)
        if devices is None:
            return
        try:
            entries = self._range_refit_devices()
            if not entries:
                return

            def _prepare_range_job() -> Path:
                stage_dir.mkdir(parents=True, exist_ok=True)
                job_extract, _cache_key, _window_end_ms = self._build_extract_job_data(
                    stage_dir
                )
                job = {
                    **job_extract,
                    "stage_dir": str(stage_dir),
                    "validated": bool(validated),
                    "devices": entries,
                    # DET-13 (D-31): the worker re-grids on the run grid only
                    # when the HA side measured it.
                    "grid_measured": not self._learning_interval_assumed(),
                }
                job_path = stage_dir / "range_refit_job.json"
                job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
                return job_path

            job_path = await self.hass.async_add_executor_job(_prepare_range_job)
            res = _require_outputs(
                "range_refit",
                await self._async_run_stage("range_refit", job_path),
            )
            result_path = str(res["result"])

            def _read_range_result() -> dict[str, Any]:
                with open(result_path, "r", encoding="utf-8") as f:
                    return json.load(f)

            result = await self.hass.async_add_executor_job(_read_range_result)
            now = dt_util.utcnow().isoformat()
            for entry in result.get("devices", []):
                try:
                    await self._async_apply_range_entry(
                        entry,
                        devices=devices,
                        run_id=run_id,
                        created=created,
                        now=now,
                    )
                except Exception:  # noqa: BLE001 - one entry never costs the others
                    _LOGGER.warning(
                        "range_refit entry for device %s skipped",
                        (entry.get("device_uuid") or "?")
                        if isinstance(entry, Mapping)
                        else "?",
                        exc_info=True,
                    )
        except Exception:  # noqa: BLE001 - a failing refit never fails the run
            _LOGGER.warning(
                "range_refit stage failed; the learning run continues",
                exc_info=True,
            )

    async def _async_apply_range_entry(
        self,
        entry: Mapping[str, Any],
        *,
        devices: Any,
        run_id: str,
        created: str,
        now: str,
    ) -> None:
        """Store what one range_refit result entry says about its device."""
        dev_uuid = str(entry.get("device_uuid") or "")
        if not dev_uuid:
            return
        reason = entry.get("reason")
        if (
            reason == "gated"
            and entry.get("passed") is True
            and isinstance(entry.get("artefact"), Mapping)
        ):
            # T-26-24: the artefact crosses only through
            # SignatureArtefact.from_dict; the gate verdict is
            # re-attached so the device detail reads one key.
            art = SignatureArtefact.from_dict(entry["artefact"]).to_dict()
            gate = entry["artefact"].get("proposal_gate")
            if isinstance(gate, Mapping):
                art["proposal_gate"] = dict(gate)
            # T-26-45: re-read the device record right before storing; a
            # proposal stored earlier in the run or while the stage ran
            # is never superseded by a phase_range proposal.
            rec = devices.record(dev_uuid)
            if not isinstance(rec, Mapping) or rec.get("status") != "confirmed":
                _LOGGER.debug(
                    "range_refit for device %s skipped: device_gone", dev_uuid
                )
                return
            if rec.get("pending_proposal"):
                _LOGGER.debug(
                    "range_refit for device %s skipped: pending_proposal",
                    dev_uuid,
                )
                return
            await devices.async_set_proposal(
                dev_uuid,
                art,
                run_id=run_id,
                proposed_at=now,
                trained_at=created,
                source="phase_range",
            )
        elif reason in ("worse_than_active", "insufficient_validation"):
            await devices.async_record_rejected_proposal(
                dev_uuid,
                {
                    "run_id": run_id,
                    "rejected_at": now,
                    "proposed_S": entry.get("proposed_S"),
                    "active_S": entry.get("active_S"),
                    "basis": entry.get("basis"),
                    "reason": reason,
                    "source": "phase_range",
                },
            )
        elif reason in (
            "no_change",
            "not_switched",
            "no_legacy_phase_state",
            "empty_union",
            "no_phase_data",
            "insufficient_data",
            "phase_check_lost",
        ):
            _LOGGER.debug("range_refit for device %s: %s", dev_uuid, reason)
        elif reason == "error":
            _LOGGER.warning(
                "range_refit for device %s failed in the worker: %s",
                dev_uuid,
                entry.get("error"),
            )

    def candidate_label(self, candidate: dict[str, Any], *, include_overlaps: bool = True) -> str:
        """Format candidate label for selector.

        D-27: a candidate whose identity carries "overlaps" (a confirmed or
        retired device's signature it overlaps without being its near twin)
        shows " — overlaps <device name>" at the end of the label, so every
        place that shows the label explains the overlap before the user decides.
        The note rides inside the whole label, so a caller that renders it as
        markdown escapes the whole label. Review-record labels pass include_overlaps=False: the
        stored label stays the plain recognition label.
        """
        sig_id = candidate.get("signature_id", "")
        if candidate.get("confirmed"):
            # Review contract C2 device entry: the plain device name, the
            # confirmed-device marker, the update note while a proposal is
            # pending (D-11 minimal surface) and the D-16 drift note while
            # live drift is set (from confirmed_entries()["drift"]).
            label = f"{self._display_name(candidate)} — confirmed device"
            if candidate.get("update_available"):
                label += " — update available"
            if candidate.get("drift"):
                label += " — drift detected"
            if self._session_target_active(
                "device", str(candidate.get("device_uuid") or "")
            ):
                label += " — plug session active"
            return label
        dec = self.review.decisions.get(sig_id)
        name = self._display_name(candidate)
        aliases = (dec.get("aliases") if dec else None) or []
        if aliases:
            name = f"{name} (+{len(aliases)} merged)"
        scores = candidate.get("scores") or {}
        if candidate.get("origin") == "capture":
            # CAP-09/D-03: a capture preview reports its clean captured example
            # count, never a residual-energy share (it carries no train share).
            n_examples = int(scores.get("n_examples") or 0)
            noun = "example" if n_examples == 1 else "examples"
            label = (
                f"{name} — from {n_examples} captured {noun} — "
                "preview, not yet validated"
            )
            # D-07 (HA half): a re-captured dismissed shape stays visible and is
            # noted, before the overlaps and plug-session suffixes.
            if similar_dismissed(candidate, self.review.decisions) is not None:
                label += " — similar to a candidate you dismissed"
            if include_overlaps:
                ident = candidate.get("identity") or {}
                overlaps = ident.get("overlaps")
                if overlaps:
                    devices = getattr(self.hub, "devices", None)
                    owner = (
                        devices.owner_name(str(overlaps))
                        if devices is not None
                        else None
                    )
                    label += " — overlaps " + (owner or "a confirmed device")
            if self._session_target_active("candidate", str(sig_id)):
                label += " — plug session active"
            return label
        train = scores.get("train") or {}
        train_share = float(train.get("share") or 0.0)
        share_pct = f"{train_share * 100:.1f}"

        # D-07: preview candidates show no train/validation figures beyond share
        is_validated = scores.get("validated")
        if is_validated is None:
            is_validated = self.candidates_validated
        if bool(is_validated):
            val = scores.get("val") or {}
            val_share = float(val.get("share") or 0.0)
            val_pct = f"{val_share * 100:.1f}"
            label = f"{name} — {share_pct} % of residual energy — explained: train {share_pct} % / validation {val_pct} %"
        else:
            label = f"{name} — {share_pct} % of residual energy — preview, not yet validated"

        if include_overlaps:
            ident = candidate.get("identity") or {}
            overlaps = ident.get("overlaps")
            if overlaps:
                devices = getattr(self.hub, "devices", None)
                owner = (
                    devices.owner_name(str(overlaps)) if devices is not None else None
                )
                label += " — overlaps " + (owner or "a confirmed device")
        if self._session_target_active("candidate", str(sig_id)):
            label += " — plug session active"
        return label

    def _session_target_active(self, kind: str, ident: str) -> bool:
        """True while an active plug session resolves to this candidate or device.

        The marker is derived at read time from the session records and the
        current identities, so it never rewrites an earlier session (D-09, D-11).
        """
        review = getattr(self, "review", None)
        if review is None or not ident:
            return False
        sessions = review.active_sessions(dt_util.utcnow())
        if not sessions:
            return False
        devices = getattr(self.hub, "devices", None)

        def _lookup(device_uuid: str) -> Any:
            return devices.record(device_uuid) if devices is not None else None

        decisions = review.decisions
        for session in sessions:
            if resolve_session_target(session, decisions, _lookup) == (kind, ident):
                return True
        return False

    async def async_record_decision(
        self,
        action: str,
        sig_id: str,
        *,
        name: str | None = None,
        sources: list[str] | None = None,
    ) -> None:
        """Record user review decision (dismiss, rename, merge) for a candidate.

        Plan 14-01 deleted the device branch: a confirmed-device merge is started
        through ``review_actions.async_merge_device`` →
        ``_async_merge_candidates_into_device`` (guarded and under the review lock), so
        a merge decision here only ever joins visible candidates. A
        candidate-to-candidate merge whose target was confirmed in the meantime
        now answers CandidateGone instead of starting an unguarded device merge
        (D-10).
        """
        visible = self.visible_candidates()
        cand = next((c for c in visible if c.get("signature_id") == sig_id), None)
        if cand is None:
            raise CandidateGone(f"Candidate {sig_id} is no longer visible")

        fp = fingerprint_of(cand)
        if action == "dismiss":
            await self.review.async_dismiss(sig_id, fp, label=self._display_name(cand))
        elif action == "rename":
            if name is None:
                raise ValueError("Name required for rename")
            norm_name = normalise_name(name)
            await self.review.async_set_name(sig_id, norm_name, fp, label=norm_name)
        elif action == "merge":
            if not sources:
                raise ValueError("Sources required for merge")
            source_pairs: list[tuple[str, Any]] = []
            for s_id in sources:
                s_cand = next((c for c in visible if c.get("signature_id") == s_id), None)
                if s_cand is None or s_id == sig_id:
                    raise CandidateGone(f"Source candidate {s_id} is no longer visible")
                source_pairs.append((s_id, fingerprint_of(s_cand)))
            await self.review.async_merge(
                sig_id, fp, source_pairs, label=self._display_name(cand)
            )
        else:
            raise ValueError(f"Unknown review action: {action}")

        new_visible = self.visible_candidates()
        c_data = dict(self.coordinator.data or {})
        c_data["pending_candidates"] = len(new_visible)
        self.coordinator.async_set_updated_data(c_data)

    @staticmethod
    def _device_fingerprint(rec: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """Fingerprint of a device record's active version's artefact.

        The same value version activation stores on the review record, so a
        merged device's fingerprint stays comparable with the ACTIVE version.
        """
        for entry in rec.get("versions") or []:
            if not isinstance(entry, Mapping) or entry.get("v") != rec.get("active_v"):
                continue
            artefact = entry.get("artefact")
            if not isinstance(artefact, Mapping):
                return None
            try:
                return SignatureArtefact.from_dict(artefact).fingerprint()
            except (KeyError, TypeError, ValueError):
                return None
        return None

    async def _async_merge_candidates_into_device(
        self,
        target_uuid: str,
        target_sig: str,
        candidate_sources: list[str] | None,
    ) -> None:
        """Merge unconfirmed candidates into a confirmed device (D-01, MRG-02).

        A confirmed device is never a source (Phase 23 D-07); the caller passes
        visible switched candidates only. The merge writes ONE pending-merge
        marker through devices.async_set_pending_merge — a fresh merge_id, the target's active
        version as base_v, and, in request order, each candidate's signature id,
        display name, artefact (decorations stripped) and a copy of its current
        Review decision (pre_merge) — followed by ONE async_request_refit. The
        device's versions, active version, aliases, alias artefacts and energy
        totals are untouched here; the alias and the ReviewStore ``merged``
        decision are written only on Accept. Review gains no new status value.
        """
        devices = self.hub.devices
        target = devices.record(target_uuid)
        if target is None or target.get("status") != "confirmed":
            raise ValueError(f"Unknown merge target device {target_uuid}")
        candidates = [str(s) for s in candidate_sources or []]
        if not candidates:
            raise ValueError("Sources required for merge")

        visible = self.visible_candidates()
        now = dt_util.utcnow().isoformat()
        existing_marker = devices.pending_merge(target_uuid)
        marker_sources: list[dict[str, Any]] = []
        if isinstance(existing_marker, Mapping):
            # D-05: a second start appends its sources to the pending marker in
            # request order; the earlier sources keep their original snapshot.
            marker_sources.extend(
                dict(src)
                for src in (existing_marker.get("sources") or [])
                if isinstance(src, Mapping)
            )
        for source_sig in candidates:
            cand = next(
                (c for c in visible if c.get("signature_id") == source_sig),
                None,
            )
            if (
                cand is None
                or source_sig == target_sig
                or cand.get("kind") != "switched"
            ):
                # Program candidates and a device target are refused before this
                # helper (D-40); a stale candidate is the caller's conflict.
                raise ValueError(f"Invalid merge source {source_sig!r}")
            artefact = {
                k: v
                for k, v in cand.items()
                if k not in CANDIDATE_DECORATION_KEYS
            }
            decision = self.review.decisions.get(source_sig)
            marker_sources.append(
                {
                    "signature_id": source_sig,
                    "name": self.display_name(cand),
                    "artefact": artefact,
                    "pre_merge": dict(decision) if isinstance(decision, Mapping) else None,
                    "requested_at": now,
                }
            )
        # UI-SPEC S30: merging a candidate again clears its previous outcome.
        # IN-02: only once every source has resolved, so an invalid request that
        # raises above writes nothing.
        await self.review.async_clear_merge_outcomes(candidates)

        marker = {
            "merge_id": uuid.uuid4().hex,
            "requested_at": now,
            "base_v": int(target.get("active_v") or 0),
            "sources": marker_sources,
        }
        if isinstance(existing_marker, Mapping):
            # D-05: write the appended marker and withdraw a pending merge
            # proposal (reason merge_restarted) in one save, then queue one refit
            # over all its sources; a source already in the marker cannot reach
            # here (it is no longer visible, so the guard refuses it).
            await devices.async_restart_merge(target_uuid, marker)
        else:
            await devices.async_set_pending_merge(target_uuid, marker)
        await self.async_request_refit(target_uuid)
        # The candidate(s) are now hidden from Review (D-07): push the count like
        # async_after_confirm.
        new_visible = self.visible_candidates()
        c_data = dict(self.coordinator.data or {})
        c_data["pending_candidates"] = len(new_visible)
        self.coordinator.async_set_updated_data(c_data)

    async def async_record_merge_accepted(self, target_uuid: str) -> None:
        """Record an accepted merge in the ReviewStore and push pending_candidates.

        Plan 14-01, MRG-05: after devices.async_accept_proposal appended the merge
        version (devices first, review second, Pitfall 9), the absorbed signatures
        become aliases of the target through review.async_merge so a later learning
        run maps them to identity.merged (hidden, no proposal). The pairs come from
        the accepted version's merge provenance, and each source's artefact
        fingerprint is the value stored with the candidate.
        """
        devices = self.hub.devices
        rec = devices.record(target_uuid)
        if rec is None:
            return
        target_sig = str(rec.get("signature_id") or "")
        target_fp = self._device_fingerprint(rec)
        target_name = str(rec.get("name") or target_sig)
        version = None
        for entry in rec.get("versions") or []:
            if isinstance(entry, Mapping) and entry.get("v") == rec.get("active_v"):
                version = entry
        merge = version.get("merge") if isinstance(version, Mapping) else None
        sources = merge.get("sources") if isinstance(merge, Mapping) else None
        if not sources:
            return
        pairs: list[tuple[str, Any]] = []
        for src in sources:
            if not isinstance(src, Mapping):
                continue
            sig_id = str(src.get("signature_id") or "")
            if not sig_id:
                continue
            pairs.append((sig_id, fingerprint_of(src.get("artefact") or {})))
        if pairs:
            await self.review.async_merge(
                target_sig, target_fp, pairs, label=target_name
            )
        new_visible = self.visible_candidates()
        c_data = dict(self.coordinator.data or {})
        c_data["pending_candidates"] = len(new_visible)
        self.coordinator.async_set_updated_data(c_data)

    async def async_restore_candidate(
        self, sig_id: str, artefact: Mapping[str, Any]
    ) -> None:
        """Re-insert a returned merge candidate into the stored list (D-02, Pitfall 1).

        Derived candidates are never stored: a capture preview (signature id
        starting ``PREVIEW_ID_PREFIX``) and a deleted device's re-offered candidate
        (``devices.unconfirmed_candidates()``) re-appear by themselves through
        ``visible_candidates`` once the marker no longer hides them, keeping origin
        capture and the ``CONFIRM_MIN_RUNS`` confirm gate of
        ``review_actions.capture_gate``. Storing one would lose its origin and
        bypass the gate (review concern L383@3fab1ca, T-14-33), so this method
        returns without touching the stored list for either.

        Otherwise, when the signature is absent from ``self.candidates``, the
        snapshot minus ``CANDIDATE_DECORATION_KEYS`` is appended and persisted with
        the WR-05 record/Store pair (review concern L391@3fab1ca) so the in-memory
        record and the Store stay in step: a candidate lost from ``self.candidates``
        (a learning run replaced the list while the merge was pending) is visible
        again and still listed after a restart.
        """
        sig = str(sig_id or "")
        if not sig:
            return
        if sig.startswith(PREVIEW_ID_PREFIX):
            return
        devices = getattr(self.hub, "devices", None)
        if devices is not None:
            for cand in devices.unconfirmed_candidates():
                if str(cand.get("signature_id") or "") == sig:
                    return
        if any(
            str(c.get("signature_id") or "") == sig for c in self.candidates
        ):
            return
        stored = {
            k: v for k, v in artefact.items() if k not in CANDIDATE_DECORATION_KEYS
        }
        self.candidates.append(stored)
        if self._candidates_record is None:
            self._candidates_record = {"candidates": self.candidates}
        else:
            self._candidates_record["candidates"] = self.candidates
        await self._candidates_store.async_save(self._candidates_record)

    async def async_return_merge_candidates(
        self,
        uuid: str,
        reason: str,
        *,
        current_S: float | None = None,
        new_S: float | None = None,
        last_refit: Mapping[str, Any] | None = None,
    ) -> None:
        """End a pending merge visibly and losslessly (D-02, D-21).

        The single return path every non-accept outcome goes through: it reads the
        marker (Mapping-guarded), clears it (plus ``pending_refit`` and a pending
        merge proposal) in one save through ``devices.async_finish_merge``, then
        per source writes the user-visible ``merge_outcome``
        ``{reason, at, current_S, new_S, target_name}`` on the candidate's review
        record, re-inserts the candidate (``async_restore_candidate``) and finally
        starts the evidence refresh (``_async_maybe_evidence``, which takes no
        review lock and defers itself while a job holds the slot; inside a refit
        the refit's own ``finally`` starts it). ``pending_candidates`` is pushed so
        the returned candidate shows without waiting for a publish.

        It never takes the review lock: its callers either already hold it or take
        it (``_async_run_refit``, the reconcile that removes a deleted target
        under the caller's review lock, the deferred reconcile task, the startup
        step).
        """
        devices = self.hub.devices
        rec = devices.record(uuid)
        marker = devices.pending_merge(uuid)
        sources = (
            [s for s in (marker.get("sources") or []) if isinstance(s, Mapping)]
            if isinstance(marker, Mapping)
            else []
        )
        target_name = str(rec.get("name") or "") if isinstance(rec, Mapping) else ""
        await devices.async_finish_merge(uuid, last_refit=last_refit)
        at = dt_util.utcnow().isoformat()
        for src in sources:
            sig = str(src.get("signature_id") or "")
            if not sig:
                continue
            await self.review.async_set_merge_outcome(
                sig,
                {
                    "reason": str(reason),
                    "at": at,
                    "current_S": current_S,
                    "new_S": new_S,
                    "target_name": target_name,
                },
            )
            artefact = src.get("artefact")
            await self.async_restore_candidate(
                sig, artefact if isinstance(artefact, Mapping) else {}
            )
        new_visible = self.visible_candidates()
        c_data = dict(self.coordinator.data or {})
        c_data["pending_candidates"] = len(new_visible)
        self.coordinator.async_set_updated_data(c_data)
        await self._async_maybe_evidence()

    async def _async_restore_merge_review(
        self, rec: Mapping[str, Any], merge: Mapping[str, Any]
    ) -> None:
        """Restore the Review half of an undone merge (D-15, Pitfall 9).

        Reads the merge provenance's sources, removes exactly those signatures
        from the target's Review aliases and restores each source record through
        ``review.async_restore_merged`` (its pre-merge record, or no record when
        ``pre_merge`` is None), then writes the visible ``undone`` outcome on each
        source and re-inserts it (``async_restore_candidate``, whose
        derived-candidate guard applies), pushes ``pending_candidates`` and
        starts the evidence refresh (the Plan 14-03 return-path rule). The
        devices half must already be saved by the caller (devices first).
        """
        target_sig = str(rec.get("signature_id") or "")
        target_name = str(rec.get("name") or target_sig)
        sources = [
            src for src in (merge.get("sources") or []) if isinstance(src, Mapping)
        ]
        restores = {
            str(src.get("signature_id")): src.get("pre_merge")
            for src in sources
            if src.get("signature_id")
        }
        await self.review.async_restore_merged(target_sig, restores)
        at = dt_util.utcnow().isoformat()
        for src in sources:
            sig = str(src.get("signature_id") or "")
            if not sig:
                continue
            await self.review.async_set_merge_outcome(
                sig,
                {
                    "reason": "undone",
                    "at": at,
                    "current_S": None,
                    "new_S": None,
                    "target_name": target_name,
                },
            )
            artefact = src.get("artefact")
            await self.async_restore_candidate(
                sig, artefact if isinstance(artefact, Mapping) else {}
            )
        new_visible = self.visible_candidates()
        c_data = dict(self.coordinator.data or {})
        c_data["pending_candidates"] = len(new_visible)
        self.coordinator.async_set_updated_data(c_data)
        await self._async_maybe_evidence()

    async def async_undo_merge(self, uuid: str) -> None:
        """Undo the active merge version and return its candidates (D-15, MRG-07).

        The devices half runs first (``devices.async_undo_merge_version``:
        pre-merge version active, source aliases removed, merge marked rolled
        back) and is fully saved before the Review restore (Pitfall 9). Raises
        ``ValueError`` unless the active version carries an un-rolled merge
        provenance (the caller, ``review_actions.async_undo_merge``, guards the
        blocked_newer and stale cases first).
        """
        devices = self.hub.devices
        rec = devices.record(uuid)
        if not isinstance(rec, Mapping):
            raise ValueError(f"Unknown device {uuid}")
        state = devices.merge_undo_state(uuid)
        if not isinstance(state, Mapping) or state.get("state") != "available":
            raise ValueError(f"Device {uuid} has no undoable merge")
        v = int(state["version"])
        version = next(
            (
                entry
                for entry in rec.get("versions") or []
                if isinstance(entry, Mapping) and int(entry.get("v") or 0) == v
            ),
            None,
        )
        merge = version.get("merge") if isinstance(version, Mapping) else None
        if not isinstance(merge, Mapping):
            raise ValueError(f"Device {uuid} version {v} is not a merge version")
        await devices.async_undo_merge_version(uuid, v)
        await self._async_restore_merge_review(rec, merge)

    async def async_implicit_undo(self, uuid: str, v: int) -> None:
        """Implicitly undo one merge version during a generic rollback (D-22).

        Same review restore as :meth:`async_undo_merge`, but the devices half is
        ``devices.async_mark_merge_rolled_back`` (alias removal plus the
        rolled-back mark, NO activation): the caller activates its own rollback
        target afterwards.
        """
        devices = self.hub.devices
        rec = devices.record(uuid)
        if not isinstance(rec, Mapping):
            raise ValueError(f"Unknown device {uuid}")
        version = next(
            (
                entry
                for entry in rec.get("versions") or []
                if isinstance(entry, Mapping) and int(entry.get("v") or 0) == int(v)
            ),
            None,
        )
        merge = version.get("merge") if isinstance(version, Mapping) else None
        if not isinstance(merge, Mapping):
            raise ValueError(f"Device {uuid} version {v} is not a merge version")
        await devices.async_mark_merge_rolled_back(uuid, int(v))
        await self._async_restore_merge_review(rec, merge)

    async def async_after_confirm(self) -> None:
        """Recompute and push pending_candidates after a device confirm (C1)."""
        new_visible = self.visible_candidates()
        c_data = dict(self.coordinator.data or {})
        c_data["pending_candidates"] = len(new_visible)
        self.coordinator.async_set_updated_data(c_data)

    def _cancel_prepare_timers(self) -> None:
        """Cancel any scheduled prepare timers or startup listeners."""
        if self._unsub_prepare_timer is not None:
            self._unsub_prepare_timer()
            self._unsub_prepare_timer = None
        if self._unsub_at_started is not None:
            self._unsub_at_started()
            self._unsub_at_started = None

    @callback
    def _async_scheduled_prepare_callback(self, _now: Any) -> None:
        """Callback from timer to start background prepare job."""
        self._unsub_prepare_timer = None
        self._start_prepare_job()

    def _start_prepare_job(self) -> None:
        """Start the background prepare task."""
        if self._prepare_task is not None and not self._prepare_task.done():
            return
        self._prepare_task = self.entry.async_create_background_task(
            self.hass,
            self._async_run_prepare_job(),
            "powerguesser_learning_prepare",
        )

    async def _async_check_consent(
        self, *, immediate: bool = False, is_startup: bool = False
    ) -> None:
        """Check consent and schedule or run prepare to create/update consent issue."""
        base_url = settings.data_value(self.entry, CONF_LLM_BASE_URL)
        probe = settings.data_value(self.entry, CONF_LLM_PROBE)
        if not base_url or not probe:
            self._cancel_prepare_timers()
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CONSENT)
            return

        names_flag = bool(settings.option(self.entry, CONF_SHARE_NAMES, False))
        if consent_valid(self.consent.record, str(base_url), names_flag):
            self._cancel_prepare_timers()
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CONSENT)
            return

        self._cancel_prepare_timers()

        if immediate:
            self._start_prepare_job()
            return

        if is_startup:
            @callback
            def _on_started(_hass: HomeAssistant) -> None:
                self._unsub_at_started = None
                self._unsub_prepare_timer = async_call_later(
                    self.hass,
                    PREPARE_STARTUP_DELAY_S,
                    self._async_scheduled_prepare_callback,
                )

            self._unsub_at_started = async_at_started(self.hass, _on_started)
        else:
            self._unsub_prepare_timer = async_call_later(
                self.hass,
                PREPARE_DEBOUNCE_S,
                self._async_scheduled_prepare_callback,
            )

    async def _async_run_prepare_job(self) -> None:
        """Execute prepare stage and create or remove consent issue."""
        base_url = settings.data_value(self.entry, CONF_LLM_BASE_URL)
        probe = settings.data_value(self.entry, CONF_LLM_PROBE)
        if not base_url or not probe:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CONSENT)
            return

        names_flag = bool(settings.option(self.entry, CONF_SHARE_NAMES, False))
        if consent_valid(self.consent.record, str(base_url), names_flag):
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CONSENT)
            return

        snapshot = self._build_snapshot()

        tokens_str = "unknown"
        bytes_str = "unknown"
        try:
            digest, meta = await self._async_prepare(snapshot)
            names: dict[str, str] | None = None
            if snapshot.names_flag:
                channel_rows = await self.hass.async_add_executor_job(
                    self.hub.writer.db.channel_rows
                )
                self._channel_rows_cache = channel_rows
                names = self._plug_names(meta, channel_rows)

            body, _selection = self._round1_request(snapshot, digest, names)
            n_bytes = payload_bytes(body)
            tokens_str = str(estimate_tokens(n_bytes))
            bytes_str = str(n_bytes)
        except Exception as err:
            _LOGGER.debug("Consent prepare failed: %s", err)
            tokens_str = "unknown"
            bytes_str = "unknown"

        # Re-check consent before creating issue (user may have consented meanwhile)
        base_url = settings.data_value(self.entry, CONF_LLM_BASE_URL)
        if not base_url:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CONSENT)
            return

        loc = endpoint_location(base_url)
        names_flag = bool(settings.option(self.entry, CONF_SHARE_NAMES, False))
        if consent_valid(self.consent.record, str(base_url), names_flag):
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CONSENT)
            return

        location_str = "local network" if loc.local else "remote"
        transport_str = "https" if loc.transport == "https" else "http, unencrypted"
        model_str = str(settings.data_value(self.entry, CONF_LLM_MODEL, ""))
        names_str = "included" if names_flag else "not included"

        issue_data = {
            "entry_id": self.entry.entry_id,
            # The notice names the full origin consent is given for (WR-11)
            "endpoint": format_origin(*endpoint_origin(str(base_url))),
            "location": location_str,
            "transport": transport_str,
            "model": model_str,
            "tokens": tokens_str,
            "bytes": bytes_str,
            "names": names_str,
        }
        placeholders = {k: v for k, v in issue_data.items() if k != "entry_id"}

        ir.async_create_issue(
            self.hass,
            DOMAIN,
            ISSUE_LEARNING_CONSENT,
            is_fixable=True,
            is_persistent=False,
            config_entry_id=self.entry.entry_id,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_LEARNING_CONSENT,
            data=issue_data,
            translation_placeholders=placeholders,
        )

    async def _async_run(
        self, run_id: str, trigger: str, snapshot: RunSnapshot
    ) -> None:
        """Execute the multi-stage learning run in the background."""
        started = dt_util.utcnow().isoformat()
        run_started_ms = int(dt_util.utcnow().timestamp() * 1000)
        coord_data = dict(self.coordinator.data)
        coord_data["status"] = "running"
        coord_data["running_job"] = "learning"
        # Phase 20 (TRAIN-03, D-17): the run start publishes "prepare", which covers
        # the stage-dir prep, the worker extract, the digest read and the plug-name
        # lookup. The panel reads this from coordinator memory only.
        coord_data["run_progress"] = {
            "stage": "prepare",
            "round": None,
            "started_ms": run_started_ms,
        }
        self._run_started_ms = run_started_ms
        self._run_caps = snapshot.caps
        self._progress_final = False
        coord_data["tokens_run"] = {"input": 0, "output": 0}
        # Phase 20 (D-22): the run's cost accumulates beside its tokens and resets
        # with them at run start.
        coord_data["cost_run"] = None
        coord_data["model_mismatch_run"] = None
        coord_data["trimmed_run"] = 0
        coord_data["captures_left_out_run"] = 0
        coord_data["blocked_reason"] = None
        coord_data["last_error"] = None
        # D-15a: persist the attempt start before any work, so one save records both
        coord_data["last_attempt"] = self._attempt_record(started, "running", None)
        self.coordinator.async_set_updated_data(coord_data)

        best_library: list[dict[str, Any]] = []
        window_end_ms: int = 0
        state = _RoundsState()
        self._reached_idle = False
        self._run_candidates = None
        # Phase 20 (D-32): reset the estimate flag at run start, so only this run's
        # user-cancel in-flight estimate can flag its history row.
        self._run_estimated = False

        try:
            # The start-time save and the history start record sit inside the try,
            # so a cancel or an error during either ends the run through
            # _finish_attempt instead of wedging running_job/status at running
            # (review Antigravity HIGH L382@45c1e89, threat T-20-33).
            await self._learning_store.async_save(self._build_learning_store_data())
            run_history = getattr(self.hub, "run_history", None)
            if run_history is not None:
                try:
                    await run_history.async_record_start(
                        run_id, trigger, _parse_iso_ms(started) or 0
                    )
                except Exception:  # noqa: BLE001 - a history write never aborts the run
                    _LOGGER.warning(
                        "Learning run %s history start failed", run_id, exc_info=True
                    )

            # D-37: a start that completed after an armed cancel (the bounded
            # pending-start wait ran out) ends here, before any worker stage or LLM
            # request, through the user-cancel branch below.
            if self._cancel_requested:
                raise asyncio.CancelledError

            fresh_days = await self._async_compute_usable_days()
            validated = fresh_days >= VALIDATED_DAYS
            snapshot = dataclasses.replace(snapshot, validated=validated)

            # 1. Setup stage directory and clean previous runs
            learning_root = Path(self.hass.config.path(BUFFER_DIR, LEARNING_DIR))
            stage_dir = learning_root / run_id

            def _prepare_fs_and_job() -> tuple[Path, int, str]:
                stage_dir.mkdir(parents=True, exist_ok=True)
                if learning_root.exists():
                    for item in learning_root.iterdir():
                        if item.is_dir() and item.name not in (run_id, PREPARE_DIR):
                            shutil.rmtree(item, ignore_errors=True)

                job_extract, _, window_end_ms = self._build_extract_job_data(stage_dir)
                job_extract_path = stage_dir / "job_extract.json"
                job_extract_path.write_text(json.dumps(job_extract, indent=2), encoding="utf-8")
                # Plan 07: the compile job is stamped with the extract's own
                # revision, never a fresh read after the LLM call.
                return job_extract_path, window_end_ms, job_extract.get("tombstones_rev", "")

            job_extract_path, window_end_ms, extract_tombstones_rev = (
                await self.hass.async_add_executor_job(_prepare_fs_and_job)
            )

            # 2. Run extract stage in subprocess
            await self._async_run_stage("extract", job_extract_path)

            def _read_extract_results() -> tuple[dict[str, Any], dict[str, Any]]:
                with open(stage_dir / "digest.json", "r", encoding="utf-8") as f:
                    digest = json.load(f)
                with open(stage_dir / "digest_meta.json", "r", encoding="utf-8") as f:
                    meta = json.load(f)
                return digest, meta

            digest, meta = await self.hass.async_add_executor_job(_read_extract_results)

            if not digest.get("clusters") and not digest.get("plugs"):
                last_run = {
                    "run_id": run_id,
                    "trigger": trigger,
                    "started": started,
                    "ended": "",
                    "stage": "extract",
                    "candidates": 0,
                    "train_share": 0.0,
                    "val_share": 0.0,
                    "preview": not snapshot.validated,
                    "rounds": 1,
                    "model_mismatch": self.coordinator.data.get("model_mismatch_run"),
                    "trimmed_fields": self.coordinator.data.get("trimmed_run", 0),
                    "days": {
                        "train": len(meta.get("days", {}).get("train", [])),
                        "val": len(meta.get("days", {}).get("val", [])),
                        "dropped": len(meta.get("days", {}).get("dropped", [])),
                    },
                }
                # The empty-digest success path saves no candidates record but its run
                # committed 0 candidates; record that so the history row reads 0, not
                # null (review Antigravity MEDIUM L329@45c1e89).
                self._run_candidates = 0
                await self._async_publish_idle(
                    run_id=run_id,
                    snapshot=snapshot,
                    fresh_days=fresh_days,
                    stage_dir=stage_dir,
                    last_run=last_run,
                    pending_candidates=0,
                    last_error=None,
                )
                return

            # 3-6. LLM rounds through the shared method (production identity
            # context; the shadow pass reuses the same code path with an
            # empty context and its own run_id, D-01)
            names: dict[str, str] | None = None
            if snapshot.names_flag:
                channel_rows = await self.hass.async_add_executor_job(
                    self.hub.writer.db.channel_rows
                )
                self._channel_rows_cache = channel_rows
                names = self._plug_names(meta, channel_rows)

            devices = getattr(self.hub, "devices", None)
            captures = getattr(self.hub, "captures", None)
            # CAP-09 (Plan 08-08): capture previews join the identity context as
            # priors (after the stored candidates, before the devices so a
            # confirmed device stays authoritative per id), with their ids marked
            # for D-07 precedence and their clean captured runs as containment
            # anchors. Empty without a capture manager.
            capture_priors = (
                captures.identity_priors() if captures is not None else []
            )
            capture_prior_ids = (
                captures.capture_prior_ids() if captures is not None else []
            )
            capture_anchors = (
                captures.capture_anchors() if captures is not None else []
            )
            await self._async_llm_rounds(
                stage_dir=stage_dir,
                run_id=run_id,
                snapshot=snapshot,
                digest=digest,
                names=names,
                prior=list(self.candidates)
                + capture_priors
                + (devices.identity_priors() if devices is not None else []),
                owned=(
                    sorted(devices.owned_signature_ids())
                    if devices is not None
                    else []
                ),
                decisions=dict(self.review.decisions),
                state=state,
                # D-17: the confirmed devices' frozen active versions gate
                # re-learn proposals in compile_score ({} without devices).
                actives=devices.gate_actives() if devices is not None else {},
                # Plan 07-01 (D-11): the production run computes and attaches
                # per-candidate evidence; the shadow pass below writes False.
                with_evidence=True,
                # CAP-09 (Plan 08-08): the local compile job only — never a
                # prompt (T-08-25).
                capture_anchors=capture_anchors,
                capture_prior_ids=capture_prior_ids,
                # D-10 gate scope (Plan 09-06): every production compile round of
                # a run whose captures carry a holdout window is judged on the
                # capture-excluded table (round acceptance and the D-17 gate),
                # so a captured run never judges what it informed.
                capture_windows=(
                    captures.holdout_windows() if captures is not None else []
                ),
                # Plan 07 (DISM-02): the compile job is stamped with the extract
                # job's own revision, so a dismissal landing while the LLM is
                # answering leaves the entries stamped with the extract's revision
                # and a follow-up evidence job refreshes them (no mis-stamp).
                tombstones_rev=extract_tombstones_rev,
            )
            best_library = state.best_library
            # D-07: map the accepted round's optional per-example verdicts (example
            # id -> capture id) and store them. Read-only: nothing downstream may
            # let a verdict change a candidate, a preview or a device.
            self._capture_verdicts = self._map_capture_verdicts(state)

            if state.proposal_empty:
                ended = dt_util.utcnow().isoformat()
                last_run = {
                    "run_id": run_id,
                    "trigger": trigger,
                    "started": started,
                    "ended": ended,
                    "stage": "proposal",
                    "candidates": 0,
                    "train_share": 0.0,
                    "val_share": 0.0,
                    "preview": not snapshot.validated,
                    "rounds": 1,
                    "model_mismatch": self.coordinator.data.get("model_mismatch_run"),
                    "trimmed_fields": self.coordinator.data.get("trimmed_run", 0),
                    "days": {
                        "train": len(meta.get("days", {}).get("train", [])),
                        "val": len(meta.get("days", {}).get("val", [])),
                        "dropped": len(meta.get("days", {}).get("dropped", [])),
                    },
                }
                candidates_record = {
                    "run_id": run_id,
                    "created": ended,
                    "window_end_ms": window_end_ms,
                    "validated": snapshot.validated,
                    "candidates": [],
                }
                await self._async_run_commit_shielded(
                    self._async_commit_candidates(
                        candidates_record, run_id=run_id, stage_dir=stage_dir
                    )
                )

                await self._async_publish_idle(
                    run_id=run_id,
                    snapshot=snapshot,
                    fresh_days=fresh_days,
                    stage_dir=stage_dir,
                    last_run=last_run,
                    pending_candidates=0,
                    last_error=None,
                )
                return

            # 7. Save candidates Store
            candidates_record = {
                "run_id": run_id,
                "created": dt_util.utcnow().isoformat(),
                "window_end_ms": window_end_ms,
                "validated": snapshot.validated,
                "candidates": best_library,
            }
            await self._async_run_commit_shielded(
                self._async_commit_candidates(
                    candidates_record, run_id=run_id, stage_dir=stage_dir
                )
            )

            # 8. Complete run: the shadow pass (D-01) runs after the production
            # candidates are saved and before the idle publish.
            train_share = sum(
                c.get("scores", {}).get("train", {}).get("share", 0.0) for c in best_library
            )
            val_share = sum(
                (c.get("scores", {}).get("val") or {}).get("share", 0.0) for c in best_library
            )

            last_run = {
                "run_id": run_id,
                "trigger": trigger,
                "started": started,
                "ended": "",
                "stage": "compile_score",
                "candidates": len(best_library),
                "train_share": round(train_share, 3),
                "val_share": round(val_share, 3),
                "preview": not snapshot.validated,
                "rounds": state.rounds_run,
                "accepted_round": state.incumbent_round,
                "model_mismatch": self.coordinator.data.get("model_mismatch_run"),
                "trimmed_fields": self.coordinator.data.get("trimmed_run", 0),
                "days": {
                    "train": len(meta.get("days", {}).get("train", [])),
                    "val": len(meta.get("days", {}).get("val", [])),
                    "dropped": len(meta.get("days", {}).get("dropped", [])),
                },
            }

            await self._async_publish_idle(
                run_id=run_id,
                snapshot=snapshot,
                fresh_days=fresh_days,
                stage_dir=stage_dir,
                last_run=last_run,
                pending_candidates=len(self.visible_candidates()),
                last_error=(
                    f"refinement stopped: {state.refine_error}"[:500]
                    if state.refine_error is not None
                    else None
                ),
            )

        except LearningCapped as err:
            cap = err.cap
            limit = err.limit
            # The commit runs FIRST and _finish_attempt copies the coordinator data
            # afterwards, so a write landing during the commit is never clobbered by a
            # stale pre-commit copy (review OpenCode MEDIUM L71@45c1e89).
            if state.best_library:
                candidates_record = {
                    "run_id": run_id,
                    "created": dt_util.utcnow().isoformat(),
                    "window_end_ms": window_end_ms,
                    "validated": snapshot.validated,
                    "candidates": state.best_library,
                }
                try:
                    await self._async_run_commit_shielded(
                        self._async_commit_candidates(
                            candidates_record, run_id=run_id, stage_dir=stage_dir
                        )
                    )
                except asyncio.CancelledError:
                    # A user cancel inside the capped commit records the run as cancelled
                    # (status idle); a raw (unload) cancel records it as stopped (D-15) so
                    # no path leaves the attempt ``running``. This handler is not caught by
                    # the sibling ``except asyncio.CancelledError`` clause, so the outcome is
                    # written here for both paths (review OpenCode MEDIUM L125@45c1e89,
                    # round 2 L3521).
                    if self._cancel_requested:
                        await self._finish_attempt(
                            run_id=run_id,
                            trigger=trigger,
                            started=started,
                            outcome="cancelled",
                            status="idle",
                            last_error=None,
                            suppress_errors=True,
                        )
                    else:
                        await self._finish_attempt(
                            run_id=run_id,
                            trigger=trigger,
                            started=started,
                            outcome="stopped",
                            status=self.coordinator.data.get("status"),
                            last_error=self.coordinator.data.get("last_error"),
                            suppress_errors=True,
                        )
                    raise
                except Exception as commit_err:  # noqa: BLE001 - a capped commit never escapes the run
                    # A capped commit that raises is recorded as failed with the commit's
                    # own error and never escapes the run (review OpenCode MEDIUM
                    # L125@45c1e89; consensus 2).
                    _LOGGER.exception(
                        "Learning run %s capped commit failed: %s", run_id, commit_err
                    )
                    await self._finish_attempt(
                        run_id=run_id,
                        trigger=trigger,
                        started=started,
                        outcome="failed",
                        status="failed",
                        last_error=f"{type(commit_err).__name__}: {commit_err}"[:500],
                    )
                    return

            ir.async_create_issue(
                self.hass,
                DOMAIN,
                ISSUE_LEARNING_CAPPED,
                is_fixable=False,
                is_persistent=False,
                config_entry_id=self.entry.entry_id,
                severity=ir.IssueSeverity.WARNING,
                learn_more_url=PANEL_LINK_BUDGET,
                translation_key=ISSUE_LEARNING_CAPPED,
                translation_placeholders={"cap": cap, "limit": str(limit)},
            )
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="capped",
                status="capped",
                last_error=f"cap_reached: {cap}",
            )
        except LlmAuthError as err:
            _LOGGER.warning("Learning run %s auth failed: %s", run_id, err)
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                ISSUE_LLM_AUTH,
                is_fixable=False,
                is_persistent=False,
                config_entry_id=self.entry.entry_id,
                severity=ir.IssueSeverity.ERROR,
                learn_more_url=PANEL_LINK_LLM,
                translation_key=ISSUE_LLM_AUTH,
                translation_placeholders={"host": endpoint_location(snapshot.base_url).host},
            )
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error=f"auth_failed (HTTP {err.status})"[:500],
            )
        except LlmBudgetError:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error="provider_budget_exceeded",
            )
        except LlmTimeoutError:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error="timeout",
            )
        except LlmConnectError:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error="cannot_connect",
            )
        except LlmHttpError as err:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error=f"http_{err.status}: {err.excerpt}"[:500],
            )
        except LlmBadResponse as err:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error=str(err.reason)[:500],
            )
        except LearningStageError as err:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error=f"worker: {err}"[:500],
            )
        except LearningRunError as err:
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error=str(err.code)[:500],
            )
        except asyncio.CancelledError:
            # Keep the tokens this run already spent in the persisted month counter
            # (WR-04). Two distinct causes land here: a USER cancel ends the run as
            # cancelled/idle with last_error None (D-01, D-35); a raw task.cancel()
            # (the HA unload/shutdown path) keeps the run's attempt as stopped (D-15),
            # which the history folds to interrupted (D-21). status and last_error are
            # left as they were on the stopped path, and both writes sit under
            # contextlib.suppress so a Store error cannot replace the cancellation
            # (review consensus 4, L658@45c1e89).
            if self._cancel_requested:
                await self._finish_attempt(
                    run_id=run_id,
                    trigger=trigger,
                    started=started,
                    outcome="cancelled",
                    status="idle",
                    last_error=None,
                    suppress_errors=True,
                )
            else:
                await self._finish_attempt(
                    run_id=run_id,
                    trigger=trigger,
                    started=started,
                    outcome="stopped",
                    status=self.coordinator.data.get("status"),
                    last_error=self.coordinator.data.get("last_error"),
                    suppress_errors=True,
                )
            raise
        except Exception as err:
            _LOGGER.exception("Learning run %s failed: %s", run_id, err)
            await self._finish_attempt(
                run_id=run_id,
                trigger=trigger,
                started=started,
                outcome="failed",
                status="failed",
                last_error=f"{type(err).__name__}: {err}"[:500],
            )
        finally:
            c_data = dict(self.coordinator.data)
            c_data["running_job"] = None
            c_data["run_progress"] = None
            self.coordinator.async_set_updated_data(c_data)
            self._progress_final = False
            # Release the slot before queueing follow-up jobs: while this
            # coroutine runs, run_task is still this (not yet done) task, so
            # _job_active() would otherwise see the slot as occupied.
            self.run_task = None
            # D-02: after a user cancel NO after-learning validation, refit or
            # evidence follow-up starts for this run. The _reached_idle flag is
            # already true during the shadow pass, so the value of _cancel_requested
            # captured here is the guard that matters.
            user_cancelled = self._cancel_requested
            # D-13: with the opt-in toggle, a run that reached the idle
            # publish chains exactly one validation (trigger after_learning)
            # after releasing the job slot and before queued refits start.
            # Failed, capped, cancelled or blocked runs chain nothing. The
            # chain logs and swallows failures so the refit queue still starts.
            if (
                self._reached_idle
                and not self._stopped
                and not user_cancelled
                and bool(
                    settings.option(
                        self.entry,
                        CONF_VALIDATE_AFTER_LEARNING,
                        DEFAULT_VALIDATE_AFTER_LEARNING,
                    )
                )
            ):
                try:
                    await self.hub.validation.async_run_validation(
                        trigger="after_learning"
                    )
                except (ServiceValidationError, HomeAssistantError) as err:
                    _LOGGER.warning("After-learning validation failed: %s", err)
                except Exception as err:  # noqa: BLE001 - the chain must never starve the refit queue
                    _LOGGER.warning(
                        "After-learning validation error: %s", err
                    )
            if not user_cancelled:
                # The slot is free again: start a queued union retrain, if any
                # (D-13, T-04-25).
                await self._async_maybe_refit()
                await self._async_maybe_evidence()
            # D-33: this run is over; a stale armed flag must not cancel the next one.
            self._cancel_requested = False

    async def _finish_attempt(
        self,
        *,
        run_id: str,
        trigger: str | None,
        started: str | None,
        outcome: str,
        status: str,
        last_error: str | None,
        ended: str | None = None,
        extra: dict[str, Any] | None = None,
        suppress_errors: bool = False,
    ) -> None:
        """Finish one run attempt: publish the coordinator state and write the history row.

        The single seam every outcome of :meth:`_async_run` goes through (D-09). It
        copies ``self.coordinator.data`` at call time (never a dict a branch copied
        before its own awaits), sets ``status``/``last_error`` exactly as passed,
        builds the ``last_attempt`` record from ``started``/``ended``, sets
        ``pending_candidates`` from ``visible_candidates()`` whenever this run
        committed candidates (an explicit ``pending_candidates`` in ``extra`` wins),
        merges ``extra``, publishes, saves the learning store and writes the history
        row. A history error is logged and never raised; with ``suppress_errors=True``
        the learning-store save also runs under ``contextlib.suppress(Exception)``
        (the cancel path, review consensus 4).
        """
        ended_iso = ended if ended is not None else dt_util.utcnow().isoformat()
        c_data = dict(self.coordinator.data)
        c_data["status"] = status
        c_data["last_error"] = last_error
        c_data["last_attempt"] = self._attempt_record(started, outcome, ended_iso)
        # Phase 20 (D-17): every exit path finishes with no stale progress word.
        c_data["run_progress"] = None
        # A cancel after the candidates commit must not leave the sensor's pending
        # count stale (review L410@45c1e89): set it whenever this run committed.
        if self._run_candidates is not None:
            c_data["pending_candidates"] = len(self.visible_candidates())
        if extra:
            c_data.update(extra)
        self.coordinator.async_set_updated_data(c_data)
        if suppress_errors:
            with contextlib.suppress(Exception):
                await self._learning_store.async_save(self._build_learning_store_data())
        else:
            await self._learning_store.async_save(self._build_learning_store_data())

        run_history = getattr(self.hub, "run_history", None)
        if run_history is None:
            return
        cost_run = c_data.get("cost_run")
        try:
            await run_history.async_finish(
                run_id,
                outcome=outcome,
                ended_ms=_parse_iso_ms(ended_iso),
                candidates=self._run_candidates,
                in_tokens=int((c_data.get("tokens_run") or {}).get("input", 0)),
                out_tokens=int((c_data.get("tokens_run") or {}).get("output", 0)),
                estimated=self._run_estimated,
                cost=float(cost_run) if cost_run is not None else None,
                trigger=trigger,
                started_ms=_parse_iso_ms(started),
            )
        except Exception:  # noqa: BLE001 - a history write never aborts the run
            _LOGGER.warning(
                "Learning run %s history finish failed", run_id, exc_info=True
            )

    async def _async_commit_candidates(
        self,
        candidates_record: dict[str, Any],
        *,
        run_id: str,
        stage_dir: Path,
    ) -> None:
        """Commit one run's candidate list to every store as a single unit (D-11, D-31).

        The shared tail of all three commit sites (the empty-proposal, the success and the
        capped path): the "save" progress word, the first-label application, the
        device-match routing, the capture_refit worker proposals, clearing every merge
        outcome, the candidates save, the in-memory assignment and resetting the evidence
        failure counter. The caller runs it through :meth:`_async_run_commit_shielded`, so
        a user cancel lets the whole unit finish (all-or-nothing on cancel) rather than
        half-applying it; a mid-commit error propagates and the clear-before-save order
        keeps the store from landing a list with stale outcomes (WR-03). Each site's own
        extra writes (``last_run``) stay at the site.
        """
        self._set_progress("save")
        created = candidates_record["created"]
        candidates = candidates_record["candidates"]
        self._apply_first_labels(candidates)
        await self._route_device_matches(candidates, run_id, created)
        await self._async_capture_proposals(
            stage_dir, run_id, created, bool(candidates_record.get("validated"))
        )
        # Plan 26-14 (DET-07, D-23): corrected phase ranges for legacy
        # phase-gated devices, after the capture proposals so a device with this
        # run's pending proposal is skipped.
        await self._async_range_refit_proposals(
            stage_dir, run_id, created, bool(candidates_record.get("validated"))
        )
        # UI-SPEC S30: a learning run that stores a new candidate list clears every
        # merge outcome, so no outcome can point at a candidate of a previous run.
        # The clear runs BEFORE the candidates save so a mid-commit error can never
        # leave the store holding a new list with stale outcomes (WR-03): if this
        # clear raises, the run aborts with the previous (still current) list and no
        # outcome pointing past it; only then is the new list written.
        await self.review.async_clear_merge_outcomes()
        await self._candidates_store.async_save(candidates_record)
        self.candidates = candidates
        self._candidates_record = candidates_record
        # A run's candidates arrive with evidence from compile_score, so the refresh
        # counter starts over (D-12a).
        self._reset_evidence_failures()
        # The 20-01 seam rule: _finish_attempt reads _run_candidates, so the sensor's
        # pending count always comes from the run that committed (review L410@45c1e89).
        self._run_candidates = len(candidates)

    async def _async_run_commit_shielded(
        self, coro: Coroutine[Any, Any, None]
    ) -> None:
        """Run the candidates commit behind a shield so it is all-or-nothing on a user cancel (D-31).

        The commit runs as its own task behind ``asyncio.shield``; a user cancel
        (``_cancel_requested``) lets the whole commit finish through
        :func:`_await_absorbing_cancel` and then re-raises one ``CancelledError``, so the
        stores, the device proposals and the merge outcomes all come from the same run
        (T-20-14). An exception raised by the commit propagates as that exception even when
        a user cancel was absorbed, so the caller records the run as failed with the
        commit's own error. A raw (unload) cancel, not a user cancel, cancels the commit as
        before (D-31).

        The commit's own exception is captured inside the task, so the shielded task never
        completes with an exception: CPython 3.14 logs one from a shield the awaiter was
        cancelled out of, which would otherwise surface as an unhandled loop error.
        """
        box: dict[str, BaseException] = {}

        async def _guarded() -> None:
            try:
                await coro
            except asyncio.CancelledError:
                raise
            except BaseException as exc:  # noqa: BLE001 - re-raised by this method
                box["error"] = exc

        task = asyncio.ensure_future(_guarded())
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            if self._cancel_requested and not self._stopped:
                # D-31: let the whole commit finish; any further cancellation is absorbed
                # by the helper. Re-raise one CancelledError below unless the commit itself
                # raised, in which case that error is the more informative outcome.
                try:
                    await _await_absorbing_cancel(task)
                except asyncio.CancelledError:
                    pass
                if "error" in box:
                    raise box["error"]
                raise
            # A raw (unload) cancel cancels the commit as before.
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            raise
        if "error" in box:
            raise box["error"]

    async def _async_publish_idle(
        self,
        *,
        run_id: str,
        snapshot: RunSnapshot,
        fresh_days: float,
        stage_dir: Path,
        last_run: dict[str, Any],
        pending_candidates: int,
        last_error: str | None,
    ) -> None:
        """Publish the idle state for a successful run after its shadow pass.

        The shadow pass (D-01) runs after the production candidates are saved
        and before the idle publish; its outcome lands in last_run["shadow"]
        and never touches status, last_error, Repairs issues, the candidates
        Store, the review Store or device records (_async_shadow_pass
        contract). A failed, capped or cancelled production run never reaches
        this tail, so it never runs a shadow pass (D-04). Sets
        self._reached_idle so the run's finally can chain the opt-in
        after-learning validation (D-13).
        """
        self._reached_idle = True
        # Phase 20 (D-17): the shadow pass re-uses the extract, ask and compile_score
        # boundaries; the flag makes every later progress write read "final", so a run
        # never falls back to "prepare" or "ask" once the shadow pass begins.
        self._progress_final = True
        self._set_progress("final")
        last_run["shadow"] = await self._async_shadow_pass(
            run_id, snapshot, fresh_days, stage_dir
        )
        last_run["ended"] = dt_util.utcnow().isoformat()
        ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LEARNING_CAPPED)
        # A successful run completes the attempt with last_run's own timestamps (the
        # adjacency truth of must_haves: last_attempt_* == last_run_* on success) and
        # forwards its own last_error verbatim (review Antigravity L330@45c1e89).
        await self._finish_attempt(
            run_id=run_id,
            trigger=last_run.get("trigger"),
            started=last_run.get("started"),
            ended=last_run["ended"],
            outcome="success",
            status="idle",
            last_error=last_error,
            extra={"last_run": last_run, "pending_candidates": pending_candidates},
        )

    async def _async_llm_rounds(
        self,
        *,
        stage_dir: Path,
        run_id: str,
        snapshot: RunSnapshot,
        digest: dict[str, Any],
        names: dict[str, str] | None,
        prior: list[dict[str, Any]],
        owned: list[str],
        decisions: dict[str, Any],
        state: _RoundsState,
        actives: dict[str, Any],
        with_evidence: bool,
        capture_anchors: list[dict[str, Any]],
        capture_prior_ids: list[str],
        capture_windows: list[list[int]],
        with_examples: bool = True,
        tombstones_rev: str = "",
    ) -> None:
        """Run the shared R1 + refinement LLM rounds and compile scores.

        Plan 05-03: the production run and the shadow pass use exactly this
        code path; the caller supplies the identity context (prior/owned/
        decisions), the run id and the names decision. The compile job
        writers read the passed context instead of the coordinator Stores, so
        the shadow pass (empty context, run_id suffixed "-shadow") can never
        surface hidden artefacts as review candidates or device proposals
        (D-01, RESEARCH Pitfalls 1-2). Plan 05-06 (D-17): the production run
        passes the confirmed devices' frozen active artefacts as ``actives``
        so compile_score can gate each differing proposal against the active
        version on the run's validation block; the shadow pass passes {} and
        never produces a gate entry, a proposal or a rejection record. When
        R1 proposes no devices, state.proposal_empty is set and the caller
        handles the empty exit; a cap raised mid-loop propagates with
        state.best_library holding the last accepted, already-paid-for
        library. ``with_evidence`` is forwarded to the compile job verbatim:
        the production run passes True and the shadow pass False, and the
        worker attaches per-candidate evidence only when the job sets that key
        to exactly True (Plan 07-01, D-11). ``capture_anchors`` and
        ``capture_prior_ids`` (CAP-09, Plan 08-08) ride the local compile job
        only — never a prompt — and only when non-empty, so a capture-free run
        keeps a byte-identical job and output. ``capture_windows`` (D-10 gate
        scope) rides the local compile job the same way: the production run
        passes the captures manager's ``holdout_windows()`` (the run's captured
        runs, the same set holdout validation excludes) and the shadow pass
        passes ``[]``, so a compile round of a run with capture records is never
        judged by a captured run and a capture-free job keeps its exact shape.
        """
        cluster_ids = [c["id"] for c in digest.get("clusters", [])]
        plug_ids = [p["id"] for p in digest.get("plugs", [])]
        cluster_kinds = {
            c["id"]: str(c.get("kind", "")) for c in digest.get("clusters", [])
        }

        body, selection = self._round1_request(
            snapshot, digest, names, with_examples=with_examples
        )
        if with_examples:
            state.example_id_map = dict(selection.id_map)
            self._record_captures_left_out(selection.left_out)

        parsed_proposal = await self._async_ask(
            body,
            round_no=1,
            digest_bytes=prompts.digest_payload_bytes(
                digest, names, examples=selection.text
            ),
            cluster_ids=cluster_ids,
            plug_ids=plug_ids,
            cluster_kinds=cluster_kinds,
            snapshot=snapshot,
            stage_dir=stage_dir,
            example_ids=selection.ids,
        )
        # D-07: verdicts are popped before the proposal reaches the compile job or
        # the refine `previous`; the run keeps the accepted round's list only.
        parsed_proposal, verdicts = proposal.pop_example_verdicts(parsed_proposal)
        if with_examples:
            state.example_verdicts = list(verdicts)

        if not parsed_proposal.get("devices"):
            state.proposal_empty = True
            return

        def _write_job(round_num: int, incumbent: dict[str, Any] | None) -> Path:
            job_compile = {
                "stage_dir": str(stage_dir),
                "episodes_path": str(stage_dir / "episodes.npz"),
                "proposal_path": str(stage_dir / f"proposal_{round_num}.json"),
                "run_id": run_id,
                "round": round_num,
                "model": getattr(self, "_last_llm_model", None) or snapshot.model,
                "incumbent": incumbent,
                "validated": snapshot.validated,
                # D-11/OUT-05: the device's frozen active version anchors
                # the prior pool — appended after the stored candidates,
                # it replaces any stored library artefact with the same
                # signature id. "owned" drives the D-27 twin pass.
                "prior": prior,
                "owned": owned,
                "decisions": decisions,
                # D-17 (Plan 05-06): the frozen active artefact of every
                # confirmed device, keyed by signature id; the worker gates
                # each differing matched artefact against it on this run's
                # validation block. The shadow pass passes {} (no actives),
                # so shadow artefacts never produce a gate entry.
                "actives": actives,
                # Plan 07-01 (D-11): explicit evidence opt-in for the worker;
                # the production caller writes True, the shadow caller False.
                # now_iso stamps each candidate's evidence computed_at, so the
                # HA-free engine reads no wall-clock time itself.
                "with_evidence": with_evidence,
                "now_iso": dt_util.utcnow().isoformat(),
            }
            # CAP-09 (Plan 08-08): capture anchors and priors go only into the
            # local compile job (never a prompt, T-08-25), and only when
            # non-empty so a capture-free job keeps its exact shape and output.
            if capture_anchors:
                job_compile["capture_anchors"] = capture_anchors
            if capture_prior_ids:
                job_compile["capture_prior_ids"] = capture_prior_ids
            # D-10 gate scope (Plan 09-06): the run's capture windows reach every
            # production compile round (this writer serves round 1 and every
            # refinement round) so round acceptance and the D-17 gate read the
            # capture-excluded table. A capture-free run writes no key, so its
            # job keeps its exact shape (the trigger is holdout_windows()).
            if capture_windows:
                job_compile["capture_windows"] = capture_windows
            # Plan 11-02 (D-10): only an evidence-carrying compile job needs the
            # HA time zone for its heat counts, so the Plan 04-13 golden job and
            # the shadow pass (with_evidence False) keep their exact shape.
            if with_evidence:
                job_compile["tz_name"] = str(dt_util.get_default_time_zone())
                # Plan 07 (DISM-02): the run's own extract revision stamps the
                # evidence the worker writes. Never re-read the Store here: this
                # writer runs after _async_ask, and a fresh read would stamp the
                # entries with a revision their extract never saw.
                if tombstones_rev:
                    job_compile["tombstones_rev"] = tombstones_rev
            job_compile_path = stage_dir / f"job_compile_{round_num}.json"
            job_compile_path.write_text(
                json.dumps(job_compile, indent=2), encoding="utf-8"
            )
            return job_compile_path

        job_compile_path = await self.hass.async_add_executor_job(_write_job, 1, None)

        self._set_progress("check")
        compile_out = _require_outputs(
            "compile_score",
            await self._async_run_stage("compile_score", job_compile_path),
        )
        # CAP-09 (Plan 08-08): a capture anchor that maps to no episode row is
        # dropped by the worker and named here, so a capture that silently fails
        # to anchor is visible in a debug log (the engine has no logging).
        unmapped = compile_out.get("anchors_unmapped")
        if unmapped:
            _LOGGER.debug(
                "capture anchor maps to no episode row: %s", ", ".join(unmapped)
            )

        def _read_library(round_num: int) -> list[dict[str, Any]]:
            lib_path = stage_dir / f"library_{round_num}.json"
            with open(lib_path, "r", encoding="utf-8") as f:
                return json.load(f)

        library_1 = await self.hass.async_add_executor_job(_read_library, 1)

        incumbent = {
            "round": 1,
            "S": float(compile_out["S"]),
            "conflict_share": float(compile_out["conflict_share"]),
        }
        incumbent_proposal = parsed_proposal
        state.best_library = library_1

        # D-10 gate scope (owner direction): round 1 never had an incumbent to
        # beat, so its library stays the run's base library exactly as today —
        # but every refinement round would be judged on the same emptied
        # validation block and could never be accepted, so none is requested
        # (no LLM cost for rounds that cannot count). The reason surfaces through
        # the existing last_error path ("refinement stopped: ...").
        if compile_out.get("reason") == "insufficient_validation":
            state.refine_error = "insufficient_validation"
            return

        for k in range(2, 2 + MAX_REFINE_ROUNDS):
            if not state.best_library:
                break

            def _read_scorecard(r: int) -> dict[str, Any]:
                with open(stage_dir / f"scorecard_{r}.json", "r", encoding="utf-8") as f:
                    return json.load(f)

            try:
                scorecard_data = await self.hass.async_add_executor_job(
                    _read_scorecard, incumbent["round"]
                )
            except Exception as err:
                state.refine_error = f"{type(err).__name__}: {err}"
                break

            body_k = prompts.build_refine_request(
                model=snapshot.model,
                profile=snapshot.profile,
                max_tokens=snapshot.max_tokens,
                digest=digest,
                previous=incumbent_proposal,
                scorecard=scorecard_data,
                names=names,
                examples=selection.text,
            )

            state.rounds_run = k
            try:
                proposal_k = await self._async_ask(
                    body_k,
                    round_no=k,
                    digest_bytes=prompts.digest_payload_bytes(
                        digest, names, examples=selection.text
                    ),
                    cluster_ids=cluster_ids,
                    plug_ids=plug_ids,
                    cluster_kinds=cluster_kinds,
                    snapshot=snapshot,
                    stage_dir=stage_dir,
                    example_ids=selection.ids,
                )
            except LearningCapped:
                raise
            except LlmAuthError as err:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    ISSUE_LLM_AUTH,
                    is_fixable=False,
                    is_persistent=False,
                    config_entry_id=self.entry.entry_id,
                    severity=ir.IssueSeverity.ERROR,
                    learn_more_url=PANEL_LINK_LLM,
                    translation_key=ISSUE_LLM_AUTH,
                    translation_placeholders={"host": endpoint_location(snapshot.base_url).host},
                )
                state.refine_error = f"auth_failed (HTTP {err.status})"
                break
            except LlmBudgetError:
                state.refine_error = "provider_budget_exceeded"
                break
            except LlmTimeoutError:
                state.refine_error = "timeout"
                break
            except LlmConnectError:
                state.refine_error = "cannot_connect"
                break
            except LlmHttpError as err:
                state.refine_error = f"http_{err.status}: {err.excerpt}"
                break
            except LlmBadResponse as err:
                state.refine_error = str(err.reason)
                break
            except LearningRunError as err:
                state.refine_error = str(err.code)
                break
            except Exception as err:
                state.refine_error = f"{type(err).__name__}: {err}"
                break

            if not proposal_k.get("devices"):
                continue

            # D-07: pop the round's verdicts from the proposal so refine's
            # `previous` never carries them. The adopted list is committed only
            # in the acceptance branch below (WR-01), so a refinement round that
            # is later rejected cannot overwrite the accepted round's verdicts.
            proposal_k, verdicts_k = proposal.pop_example_verdicts(proposal_k)

            # A worker or file failure in a refinement round stops refining but keeps
            # the incumbent library the run already paid for (WR-03).
            try:
                job_k_path = await self.hass.async_add_executor_job(_write_job, k, incumbent)
                self._set_progress("check")
                compile_out_k = _require_outputs(
                    "compile_score",
                    await self._async_run_stage("compile_score", job_k_path),
                )
                unmapped_k = compile_out_k.get("anchors_unmapped")
                if unmapped_k:
                    _LOGGER.debug(
                        "capture anchor maps to no episode row: %s",
                        ", ".join(unmapped_k),
                    )
                library_k: list[dict[str, Any]] | None = None
                if compile_out_k["accepted"] is True:
                    library_k = await self.hass.async_add_executor_job(_read_library, k)
                if compile_out_k.get("reason") == "insufficient_validation":
                    # D-10 gate scope: a refinement round judged on an emptied
                    # block is never accepted (accepted is False above) and stops
                    # refining; the incumbent library the run already paid for
                    # stays. Capture-free outputs carry no reason key.
                    state.refine_error = "insufficient_validation"
                    break
            except LearningStageError as err:
                state.refine_error = f"worker: {err}"
                break
            except Exception as err:
                state.refine_error = f"{type(err).__name__}: {err}"
                break

            if library_k is not None:
                # D-07 (WR-01): only an adopted (accepted) refinement round
                # replaces the run's per-example verdicts, so a rejected round's
                # list is never persisted or shown as the capture's llm_verdict.
                if with_examples:
                    state.example_verdicts = list(verdicts_k)
                incumbent = {
                    "round": k,
                    "S": float(compile_out_k["S"]),
                    "conflict_share": float(compile_out_k["conflict_share"]),
                }
                state.incumbent_round = k
                incumbent_proposal = proposal_k
                state.best_library = library_k

    @staticmethod
    def _shadow_result(
        status: str,
        reason: str | None,
        *,
        run_id: str | None = None,
        rounds: int = 0,
        artefacts: int = 0,
        links: int = 0,
        not_discovered: int = 0,
    ) -> dict[str, Any]:
        """One last_run.shadow-shaped dict (the Plan 05-01 contract)."""
        return {
            "status": status,
            "reason": reason,
            "run_id": run_id,
            "rounds": rounds,
            "artefacts": artefacts,
            "links": links,
            "not_discovered": not_discovered,
        }

    async def _async_shadow_pass(
        self,
        run_id: str,
        snapshot: RunSnapshot,
        fresh_days: float,
        stage_dir: Path,
    ) -> dict[str, Any]:
        """Run the hidden masked shadow pass and store its set (D-01..D-05).

        Only called after a successful production run, with the production
        candidates already saved. The pass re-learns the household on the
        gross residual (every eligible plug added back, no plug reference
        lines in the digest, names=None regardless of the share-names option,
        D-02) on the training block only (the extract carries
        holdout_calendar_days = SHADOW_HOLDOUT_DAYS, D-18), links what it
        found to the plugs locally in the shadow_link stage (D-03) and stores
        the set under run_id f"{run_id}-shadow" — the identity Plan 05-06
        tags plug validation history with, so holdout drift never compares
        errors across shadow sets (D-17).

        The pass never writes status, last_error, Repairs issues, the
        candidates Store, the review Store or device records, and never calls
        _apply_first_labels/_route_device_matches (RESEARCH Pitfalls 1-2). A
        cap hit is a skip (reason cap_reached) that keeps the previous shadow
        set (D-21); the worker counting fewer than MIN_USABLE_DAYS valid days
        is a skip (reason insufficient_data), never a failure (Pitfall 5); a
        cancellation propagates CancelledError; any other failure records
        {status: failed, reason} (<= 200 chars) and leaves the production
        result untouched.
        """
        def _masked_channels() -> list[dict[str, Any]]:
            channel_rows = self.hub.writer.db.channel_rows()
            return sorted(
                (
                    {"channel": ch, "entity_id": entity_id}
                    for ch, entity_id in self._metered_channel_rows(channel_rows)
                ),
                key=lambda m: str(m["entity_id"]),
            )

        masked = await self.hass.async_add_executor_job(_masked_channels)
        if not masked:
            return self._shadow_result("skipped", "no_plugs")
        if fresh_days < MIN_USABLE_DAYS:
            return self._shadow_result("skipped", "insufficient_data")

        try:
            shadow_dir = stage_dir / "shadow"

            def _prepare_shadow_job() -> Path:
                shadow_dir.mkdir(parents=True, exist_ok=True)
                job, _cache_key, _window_end = self._build_extract_job_data(
                    shadow_dir, shadow=True
                )
                job_path = shadow_dir / "job_shadow_extract.json"
                job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
                return job_path

            job_path = await self.hass.async_add_executor_job(_prepare_shadow_job)

            def _read_job_meta() -> tuple[list[str], int, list[str]]:
                with open(job_path, "r", encoding="utf-8") as f:
                    job = json.load(f)
                return (
                    sorted(str(m["entity_id"]) for m in job.get("masked_channels", [])),
                    int(job["grid_s"]),
                    [str(t) for t in job.get("enabled_event_types", [])],
                )

            eligible, grid_s, enabled_types = await self.hass.async_add_executor_job(
                _read_job_meta
            )
            # D-04: the pass costs tokens only when the stored set is missing
            # or stale; not_due returns before any extract or LLM request.
            due = self.hub.validation.shadow_due(
                eligible, grid_s, enabled_types, dt_util.utcnow()
            )
            if due is None:
                return self._shadow_result("skipped", "not_due")

            extract_outputs = await self._async_run_stage("extract", job_path)
            if extract_outputs.get("insufficient_data"):
                # The worker counted the valid days itself (Pitfall 5): a
                # skip, never a failure.
                return self._shadow_result("skipped", "insufficient_data")

            def _read_shadow_digest() -> dict[str, Any]:
                with open(shadow_dir / "digest.json", "r", encoding="utf-8") as f:
                    return json.load(f)

            digest = await self.hass.async_add_executor_job(_read_shadow_digest)

            state = _RoundsState()
            if digest.get("clusters"):
                await self._async_llm_rounds(
                    stage_dir=shadow_dir,
                    run_id=f"{run_id}-shadow",
                    snapshot=snapshot,
                    digest=digest,
                    names=None,
                    prior=[],
                    owned=[],
                    decisions={},
                    state=state,
                    # D-01/D-17: the shadow pass sends an empty actives map,
                    # so shadow artefacts never produce a proposal gate, a
                    # device proposal or a rejection record.
                    actives={},
                    # Plan 07-01: the shadow set stays lean — no evidence is
                    # computed or stored for shadow artefacts.
                    with_evidence=False,
                    # CAP-09 (Plan 08-08): the shadow pass carries no capture
                    # data (T-08-25).
                    capture_anchors=[],
                    capture_prior_ids=[],
                    # D-10 gate scope (Plan 09-06): the masked pass sends no
                    # examples and keeps full-block scoring, so it carries no
                    # capture windows (its compile jobs keep no key).
                    capture_windows=[],
                    # 09-04: the masked validation pass is never the run whose
                    # preview is shown, and its digest differs; it sends no
                    # capture examples at all.
                    with_examples=False,
                )

            def _write_shadow_library() -> str:
                if state.best_library:
                    path = shadow_dir / f"library_{state.incumbent_round}.json"
                    payload: Any = state.best_library
                else:
                    # Empty proposal: the set still stores every eligible plug
                    # as not_discovered, with no artefacts.
                    path = shadow_dir / "library_0.json"
                    payload = []
                path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
                return str(path)

            library_path = await self.hass.async_add_executor_job(
                _write_shadow_library
            )

            def _read_shadow_job() -> dict[str, Any]:
                with open(job_path, "r", encoding="utf-8") as f:
                    return json.load(f)

            shadow_job = await self.hass.async_add_executor_job(_read_shadow_job)

            link_job = {
                "buffer_path": shadow_job["buffer_path"],
                "stage_dir": str(shadow_dir),
                "library_path": library_path,
                "masked_channels": shadow_job["masked_channels"],
                "grid_s": shadow_job["grid_s"],
                "day_bounds_ms": shadow_job["day_bounds_ms"],
            }

            def _write_link_job() -> Path:
                link_job_path = shadow_dir / "job_shadow_link.json"
                link_job_path.write_text(
                    json.dumps(link_job, indent=2), encoding="utf-8"
                )
                return link_job_path

            link_job_path = await self.hass.async_add_executor_job(_write_link_job)
            await self._async_run_stage("shadow_link", link_job_path)

            def _read_link_result() -> dict[str, Any]:
                with open(shadow_dir / "shadow_link.json", "r", encoding="utf-8") as f:
                    return json.load(f)

            link = await self.hass.async_add_executor_job(_read_link_result)

            shadow_set = {
                "schema_version": SHADOW_SCHEMA_VERSION,
                "created": dt_util.utcnow().isoformat(),
                "run_id": f"{run_id}-shadow",
                "grid_s": shadow_job["grid_s"],
                "enabled_event_types": list(shadow_job["enabled_event_types"]),
                "eligible": sorted(str(m["entity_id"]) for m in masked),
                "train_cutoff_ms": int(link["train_cutoff_ms"]),
                "holdout_days": SHADOW_HOLDOUT_DAYS,
                "artefacts": state.best_library,
                "links": link["links"],
                "not_discovered": link["not_discovered"],
                "plugs": link["plugs"],
            }
            await self.hub.validation.async_store_shadow(shadow_set)

            return self._shadow_result(
                "ran",
                due,
                run_id=f"{run_id}-shadow",
                rounds=state.rounds_run,
                artefacts=len(state.best_library),
                links=len(link["links"]),
                not_discovered=len(link["not_discovered"]),
            )
        except LearningCapped:
            # D-21 shadow cap: keep the production result, the previous
            # shadow set and the idle status; no capped status, no Repairs
            # issue. The shared per-run/month counters already recorded the
            # tokens both passes spent.
            return self._shadow_result("skipped", "cap_reached")
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - any shadow failure is recorded, never raised
            _LOGGER.warning("Shadow pass of run %s failed: %s", run_id, err)
            return self._shadow_result(
                "failed", f"{type(err).__name__}: {err}"[:200]
            )

    async def _async_maybe_rescore(self) -> None:
        """Trigger background candidate re-score once 21 days of data exist."""
        if self._stopped or self._job_active():
            return
        self._start_pending = True
        try:
            await self._async_maybe_rescore_claimed()
        finally:
            self._start_pending = False

    async def _async_maybe_rescore_claimed(self) -> None:
        """Start the rescore when due; the caller holds the start slot."""
        rescore_bounds_ms = await self._async_rescore_due_bounds()
        if rescore_bounds_ms is None:
            return

        # Re-check at the point of task creation: the flag may have been latched
        # by async_stop while this coroutine was suspended in the awaits above
        # (WR-01 re-review).
        if self._stopped:
            return

        self.run_task = self.entry.async_create_background_task(
            self.hass,
            self._async_run_rescore(rescore_bounds_ms),
            "powerguesser_rescore",
        )

    async def _async_rescore_due_bounds(self) -> list[int] | None:
        """Return the rescore's daily bounds when a rescore is due, else None (D-10).

        The exact predicate _async_maybe_rescore uses: a preview candidates
        record (present, candidates, not validated), at least VALIDATED_DAYS
        usable days, a window_end_ms and at least 2 local-midnight bounds from
        that window end to today. Extracted unchanged so the evidence hook can
        evaluate the same rule without duplicating it (a due rescore keeps
        priority over evidence at every hook site).
        """
        if self._candidates_record is None:
            data = await self._candidates_store.async_load()
            if data and isinstance(data, dict):
                self._candidates_record = data
                self.candidates = data.get("candidates", [])

        if not self._candidates_record or not self.candidates:
            return None

        if self._candidates_record.get("validated") is True:
            return None

        usable_days = await self._async_get_usable_days()
        if usable_days < VALIDATED_DAYS:
            return None

        window_end_ms = self._candidates_record.get("window_end_ms")
        if not window_end_ms:
            return None

        now = dt_util.now()
        today_midnight = dt_util.start_of_local_day(now)
        cur_dt = dt_util.start_of_local_day(
            datetime.fromtimestamp(window_end_ms / 1000.0, tz=today_midnight.tzinfo)
        )
        cur_date = cur_dt.date()
        rescore_bounds_ms: list[int] = []
        while cur_date <= today_midnight.date():
            target_dt = datetime.combine(cur_date, time.min, tzinfo=today_midnight.tzinfo)
            local_mid = dt_util.start_of_local_day(target_dt)
            rescore_bounds_ms.append(int(round(local_mid.timestamp() * 1000)))
            cur_date += timedelta(days=1)

        if len(rescore_bounds_ms) < 2:
            return None

        return rescore_bounds_ms

    async def _async_run_rescore(self, rescore_bounds_ms: list[int]) -> None:
        """Execute local replay rescore of preview candidates without LLM."""
        prev_status = self.coordinator.data.get("status", "idle")
        c_data = dict(self.coordinator.data)
        c_data["status"] = "running"
        c_data["running_job"] = "rescore"
        self.coordinator.async_set_updated_data(c_data)

        stage_dir = Path(tempfile.mkdtemp(prefix="powerguesser-rescore-"))
        try:
            def _prepare_rescore() -> Path:
                stage_dir.mkdir(parents=True, exist_ok=True)
                channel_rows = self.hub.writer.db.channel_rows()
                metered_entity_ids = getattr(self.hub.model, "metered_entity_ids", set())
                metered_channels = [
                    ch
                    for ch, entity_id, role, kind in channel_rows
                    if kind == KIND_METERED and entity_id in metered_entity_ids
                ]

                phase_map = {
                    CONF_PHASE_L1: "l1",
                    CONF_PHASE_L2: "l2",
                    CONF_PHASE_L3: "l3",
                }
                phase_opts = {
                    role: settings.option(self.entry, conf)
                    for conf, role in phase_map.items()
                }
                phase_channels: dict[str, int] = {}
                for ch, entity_id, role, kind in channel_rows:
                    if kind == KIND_PHASE:
                        for r_name, opt_eid in phase_opts.items():
                            if opt_eid and opt_eid == entity_id:
                                phase_channels[r_name] = ch

                today_tz = dt_util.now().tzinfo
                first_dt = datetime.fromtimestamp(rescore_bounds_ms[0] / 1000.0, tz=today_tz)
                first_weekday = first_dt.weekday()

                profile_data = getattr(self.hub, "profile_coordinator", None)
                snap_data = profile_data.data if profile_data else None
                if snap_data is not None and getattr(snap_data, "effective_s", None) is not None:
                    grid_s = int(round(snap_data.effective_s))
                    enabled_types = [t.value for t in snap_data.enabled]
                else:
                    grid_s = 30
                    enabled_types = [t.value for t in gate(30.0, True)[0]]

                job_rescore = {
                    "buffer_path": self.hass.config.path(BUFFER_DIR, BUFFER_FILE),
                    "stage_dir": str(stage_dir),
                    "grid_s": grid_s,
                    "day_bounds_ms": rescore_bounds_ms,
                    "first_weekday": first_weekday,
                    "enabled_event_types": enabled_types,
                    "metered_channels": metered_channels,
                    "phase_channels": phase_channels,
                    "candidates": self.candidates,
                    # D-11: explicit evidence opt-in (the worker attaches
                    # per_signature evidence only when this key is exactly True)
                    # and the computed_at stamp the HA-free engine reads.
                    "with_evidence": True,
                    "now_iso": dt_util.utcnow().isoformat(),
                    # Plan 11-02 (D-10): the HA time zone for the heat counts.
                    "tz_name": str(dt_util.get_default_time_zone()),
                }
                # Plan 07 (DISM-02): a rescore carries the Store's tombstones and
                # revision under the same rule as the extract job, so its evidence
                # excludes a dismissed run and stamps the revision. With no
                # tombstones neither key is written (byte-identical job).
                dismissals = getattr(self.hub, "dismissals", None)
                tombstones = dismissals.tombstones() if dismissals is not None else []
                if tombstones:
                    job_rescore["tombstones"] = tombstones
                    job_rescore["tombstones_rev"] = dismissals.revision()
                job_path = stage_dir / "job_rescore.json"
                job_path.write_text(json.dumps(job_rescore, indent=2), encoding="utf-8")
                return job_path

            job_path = await self.hass.async_add_executor_job(_prepare_rescore)
            res = _require_outputs(
                "rescore", await self._async_run_stage("rescore", job_path)
            )

            per_sig = res["per_signature"]
            for cand in self.candidates:
                sig_id = cand["signature_id"]
                stats = per_sig.get(sig_id, {})
                cand_scores = dict(cand.get("scores", {}))
                cand_scores["val"] = {
                    "share": float(stats.get("share", 0.0)),
                    "n": int(stats.get("n", 0)),
                }
                cand_scores["validated"] = True
                # D-16 merge (Plan 04-07): the rescore entry's key is
                # "validation_error_pct" (rescore never emits the compile-side
                # "claimed_share"); a missing key means None for both value
                # and basis.
                vep = stats.get("validation_error_pct")
                cand_scores["validation_error_pct"] = (
                    None if vep is None else float(vep)
                )
                cand_scores["validation_basis"] = (
                    "learning_split" if vep is not None else None
                )
                cand["scores"] = cand_scores
                # D-11 never-narrow merge: rescore evidence replaces the stored
                # one only when that is missing, not a dict, of another version,
                # or covers no more observed days. The comparison is like for
                # like because every source counts observed_days by the same
                # evidence window contract.
                rescore_evidence = stats.get("evidence")
                if isinstance(rescore_evidence, dict):
                    stored_evidence = cand.get("evidence")
                    if self._should_replace_evidence(stored_evidence, rescore_evidence):
                        cand["evidence"] = rescore_evidence

            if self._candidates_record is not None:
                self._candidates_record["validated"] = True
                self._candidates_record["candidates"] = self.candidates
                await self._candidates_store.async_save(self._candidates_record)

            self._rescore_failures = 0
            c_data = dict(self.coordinator.data)
            c_data["rescore_failures"] = 0
            self.coordinator.async_set_updated_data(c_data)
        except Exception as err:
            _LOGGER.warning("Preview rescore failed: %s", err)
            self._rescore_failures += 1
            c_data = dict(self.coordinator.data)
            c_data["rescore_failures"] = self._rescore_failures
            self.coordinator.async_set_updated_data(c_data)
        finally:
            shutil.rmtree(stage_dir, ignore_errors=True)
            c_data = dict(self.coordinator.data)
            c_data["status"] = prev_status
            c_data["running_job"] = None
            self.coordinator.async_set_updated_data(c_data)
            # Persist only after the status is restored: a stored "running" would turn
            # into "failed / interrupted" on the next start (WR-02).
            await self._learning_store.async_save(self._build_learning_store_data())
            if prev_status in ("idle", "blocked"):
                await self._async_reevaluate_gates()
            # Release the slot (see _async_run's finally), then start a queued
            # union retrain, if any (D-13, T-04-25).
            self.run_task = None
            await self._async_maybe_refit()
            # This finally is the one site where the rescore has just had its turn:
            # rescore_attempted=True skips the rescore-due predicate, so evidence
            # follows even a failing rescore (which stays due and would otherwise
            # starve it, D-10).
            await self._async_maybe_evidence(rescore_attempted=True)

    async def async_request_refit(self, uuid: str) -> None:
        """Queue or start a local union retrain for a device (D-13, T-04-25).

        Single-flight with learning runs and rescores: while a background job
        occupies the slot the retrain is recorded as pending on the device (it
        survives a restart in the cold Store) and starts when the job ends or
        at the next startup; otherwise the slot is claimed and the retrain
        starts immediately as run_task with running_job "refit".
        """
        devices = self.hub.devices
        if devices.record(uuid) is None:
            return
        if self._job_active():
            await devices.async_mark_refit_pending(uuid)
            return
        self._start_pending = True
        try:
            await devices.async_mark_refit_pending(uuid)
            self.run_task = self.entry.async_create_background_task(
                self.hass,
                self._async_run_refit(uuid),
                "powerguesser_refit",
            )
        finally:
            self._start_pending = False

    async def _async_maybe_refit(self) -> None:
        """Start the first queued device retrain once the slot is free (D-13)."""
        if self._stopped or self._job_active():
            return
        self._start_pending = True
        try:
            await self._async_maybe_refit_claimed()
        finally:
            self._start_pending = False

    async def _async_maybe_refit_claimed(self) -> None:
        """Start the first pending device retrain; the caller holds the slot."""
        devices = getattr(self.hub, "devices", None)
        if devices is None:
            return
        pending = devices.refit_pending_uuids()
        if not pending:
            return
        uuid = pending[0]
        # Re-check at the point of task creation: the flag may have been latched
        # by async_stop while this coroutine was suspended in the awaits above
        # (WR-01 re-review).
        if self._stopped:
            return
        self.run_task = self.entry.async_create_background_task(
            self.hass,
            self._async_run_refit(uuid),
            "powerguesser_refit",
        )

    async def _async_run_refit(self, uuid: str) -> None:
        """Execute the local merge refit of one device in the niced worker (D-01, D-03, MRG-03).

        A8: with no pending-merge marker at the refit slot (job-build time) the
        queued refit is dropped — async_finish_merge clears the stale pending_refit
        and writes last_refit reason "no_marker"; there is no marker to clear and
        the device is never changed. Otherwise the job is built as
        ``{**job_extract, ...}`` with the Plan 14-01 keys written AFTER the spread
        (holdout_calendar_days = SHADOW_HOLDOUT_DAYS, extra = the marker artefacts,
        competitors, merge_id, base_v), so job_extract's inherited
        holdout_calendar_days 0 can never win (MRG-03, T-14-31).

        The refit stage fits before the 7-day holdout and returns a verdict; the
        stage never changes the device. A gated verdict becomes the device's
        pending ``source: "merge"`` proposal (the one write of the gated path; the
        marker stays until Accept, Discard or a return path). Any other reason, or
        an exception, ends the pending merge through async_finish_merge (clearing
        the marker, the pending_refit flag and any merge proposal) with last_refit
        recording the reason and pair (or the error). Plan 14-03 moves the two
        verdict call sites behind learning.async_return_merge_candidates.
        """
        prev_status = self.coordinator.data.get("status", "idle")
        c_data = dict(self.coordinator.data)
        c_data["status"] = "running"
        c_data["running_job"] = "refit"
        self.coordinator.async_set_updated_data(c_data)

        stage_dir = Path(tempfile.mkdtemp(prefix="powerguesser-refit-"))
        devices = self.hub.devices
        try:
            from . import review_actions

            record = devices.record(uuid)
            if record is None:
                return

            async with review_actions._review_lock(self.hub):
                marker = devices.pending_merge(uuid)
                if marker is None:
                    # A8: a refit queued by 0.4.0 with no pending merge recorded
                    # is dropped at this slot and never changes the device.
                    await devices.async_finish_merge(
                        uuid,
                        last_refit={
                            "at": dt_util.utcnow().isoformat(),
                            "reason": "no_marker",
                        },
                    )
                    return
                if int(record.get("active_v") or 0) != int(marker.get("base_v") or 0):
                    # D-25: the device changed before the refit slot; no refit runs
                    # and the candidates return with the stale merge outcome.
                    _LOGGER.warning(
                        "Merge refit for device %s (%s) refused as stale: active "
                        "version %s no longer matches the merge's base version %s",
                        uuid,
                        record.get("name"),
                        record.get("active_v"),
                        int(marker.get("base_v") or 0),
                    )
                    await self.async_return_merge_candidates(
                        uuid,
                        "refit_error",
                        last_refit={
                            "at": dt_util.utcnow().isoformat(),
                            "reason": "refit_error",
                        },
                    )
                    return
                refit_tomb_rev = self._tombstones_rev()

            fresh_days = await self._async_get_usable_days()
            validated = fresh_days >= VALIDATED_DAYS
            target_sig = str(record.get("signature_id") or "")
            marker_artefacts = [
                dict(src["artefact"])
                for src in (marker.get("sources") or [])
                if isinstance(src, Mapping) and isinstance(src.get("artefact"), Mapping)
            ]
            competitors = [
                dict(artefact)
                for sig, artefact in devices.gate_actives().items()
                if sig != target_sig
            ]

            def _prepare_refit() -> Path:
                stage_dir.mkdir(parents=True, exist_ok=True)
                job_extract, _cache_key, _window_end_ms = self._build_extract_job_data(
                    stage_dir
                )
                current = None
                for entry in record.get("versions") or []:
                    if isinstance(entry, Mapping) and entry.get("v") == record.get(
                        "active_v"
                    ):
                        current = entry.get("artefact")
                if not isinstance(current, Mapping):
                    raise LearningStageError("refit: device has no active artefact")
                job_refit = {
                    **job_extract,
                    "stage_dir": str(stage_dir),
                    "validated": validated,
                    "current": dict(current),
                    # Plan 14-01 keys AFTER the spread: the holdout is required by
                    # the worker (MRG-03), the marker artefacts feed the union
                    # (D-04), and competitors/merge_id/base_v are the merge context.
                    "extra": marker_artefacts,
                    "competitors": competitors,
                    "merge_id": str(marker.get("merge_id")),
                    "base_v": int(marker.get("base_v") or 0),
                    "holdout_calendar_days": SHADOW_HOLDOUT_DAYS,
                    # DET-13 (D-31): the worker re-grids on this job's grid
                    # only when the HA side measured it.
                    "grid_measured": not self._learning_interval_assumed(),
                }
                job_path = stage_dir / "job_refit.json"
                job_path.write_text(json.dumps(job_refit, indent=2), encoding="utf-8")
                return job_path

            job_path = await self.hass.async_add_executor_job(_prepare_refit)
            res = _require_outputs(
                "refit", await self._async_run_stage("refit", job_path)
            )

            now = dt_util.utcnow().isoformat()
            reason = str(res["reason"])
            result_path = str(res["result"])

            def _read_refit() -> Mapping[str, Any]:
                with open(result_path, "r", encoding="utf-8") as f:
                    return json.load(f)

            refit_json = await self.hass.async_add_executor_job(_read_refit)
            async with review_actions._review_lock(self.hub):
                current = devices.record(uuid)
                if current is None or current.get("status") != "confirmed":
                    # Pitfall 8: the target is gone or no longer confirmed.
                    await self.async_return_merge_candidates(
                        uuid,
                        "target_gone",
                        last_refit={"at": now, "reason": "target_gone"},
                    )
                    return
                live_marker = devices.pending_merge(uuid)
                if (
                    not isinstance(live_marker, Mapping)
                    or str(live_marker.get("merge_id")) != str(marker.get("merge_id"))
                ):
                    # Pitfall 8: a result for an older merge changes nothing.
                    return
                if int(current.get("active_v") or 0) != int(marker.get("base_v") or 0):
                    # D-25: the device changed while the refit ran; refused as
                    # stale, no re-queue (the marker's base_v).
                    _LOGGER.warning(
                        "Merge refit for device %s (%s) refused as stale: active "
                        "version %s no longer matches the merge's base version %s",
                        uuid,
                        current.get("name"),
                        current.get("active_v"),
                        int(marker.get("base_v") or 0),
                    )
                    await self.async_return_merge_candidates(
                        uuid,
                        "refit_error",
                        last_refit={"at": now, "reason": "refit_error"},
                    )
                    return
                if self._refit_run_dismissed(refit_tomb_rev, refit_json):
                    await self.async_return_merge_candidates(
                        uuid,
                        "run_dismissed",
                        last_refit={"at": now, "reason": "run_dismissed"},
                    )
                    return
                if reason == "gated" and bool(res.get("passed")):
                    # T-04-26: the artefact crosses the process boundary only
                    # through SignatureArtefact.from_dict; a parse failure is a
                    # refit error that ends the merge through the except path.
                    artefact = SignatureArtefact.from_dict(
                        refit_json["artefact"]
                    ).to_dict()
                    artefact["proposal_gate"] = dict(refit_json["gate"])
                    merge = {
                        "merge_id": str(marker.get("merge_id")),
                        "base_v": int(marker.get("base_v") or 0),
                        "sources": [
                            str(src["signature_id"]) for src in marker["sources"]
                        ],
                        "names": [src.get("name") for src in marker["sources"]],
                        "fit_runs": refit_json["fit_runs"],
                        "step_ms": refit_json["step_ms"],
                        "n_added": refit_json["n_added"],
                        "n_already_counted": refit_json["n_already_counted"],
                        "added_first_ms": refit_json["added_first_ms"],
                        "added_last_ms": refit_json["added_last_ms"],
                        "fit_cutoff_ms": refit_json["fit_cutoff_ms"],
                        "holdout_days": refit_json["holdout_days"],
                        "ab": dict(refit_json.get("ab") or {}),
                        "kept_x": refit_json.get("kept_x"),
                        "kept_y": refit_json.get("kept_y"),
                        "multimodal": refit_json.get("multimodal"),
                        "plug_link_at_risk": devices.merge_plug_link_at_risk(
                            uuid, artefact
                        ),
                    }
                    await devices.async_set_proposal(
                        uuid,
                        artefact,
                        run_id="merge-" + str(marker.get("merge_id")),
                        proposed_at=now,
                        trained_at=now,
                        source="merge",
                        merge=merge,
                        last_refit={
                            "at": now,
                            "reason": reason,
                            "current_S": refit_json.get("current_S"),
                            "new_S": refit_json.get("new_S"),
                        },
                    )
                elif reason in (
                    "gate_failed",
                    "ab_failed",
                    "retention_failed",
                    "insufficient_data",
                ):
                    # D-21: gate_failed carries the D-17 score pair; ab_failed
                    # and retention_failed carry the A/B pair; insufficient_data
                    # carries no scores.
                    if reason == "gate_failed":
                        cur_s = refit_json.get("current_S")
                        new_s = refit_json.get("new_S")
                    elif reason in ("ab_failed", "retention_failed"):
                        ab = refit_json.get("ab")
                        cur_s = ab.get("current_S") if isinstance(ab, Mapping) else None
                        new_s = ab.get("new_S") if isinstance(ab, Mapping) else None
                    else:
                        cur_s = None
                        new_s = None
                    await self.async_return_merge_candidates(
                        uuid,
                        reason,
                        current_S=cur_s,
                        new_S=new_s,
                        last_refit={
                            "at": now,
                            "reason": reason,
                            "current_S": refit_json.get("current_S"),
                            "new_S": refit_json.get("new_S"),
                        },
                    )
                else:
                    # An unknown reason (or a gated verdict that did not pass):
                    # the stale / merge-error outcome.
                    await self.async_return_merge_candidates(
                        uuid,
                        "refit_error",
                        last_refit={"at": now, "reason": "refit_error"},
                    )
        except Exception as err:
            _LOGGER.warning("Union retrain of device %s failed: %s", uuid, err)
            # WR-01: async_return_merge_candidates mutates the shared record and
            # is documented to run only under the review lock (its callers hold it
            # or take it), so this final call site takes it too. The lock is
            # non-reentrant, but any exception raised inside the two ``async with``
            # blocks above has already released it before reaching here.
            from . import review_actions

            async with review_actions._review_lock(self.hub):
                await self.async_return_merge_candidates(
                    uuid,
                    "refit_error",
                    last_refit={
                        "at": dt_util.utcnow().isoformat(),
                        "error": f"{type(err).__name__}: {err}"[:200],
                        "reason": "refit_error",
                    },
                )
        finally:
            shutil.rmtree(stage_dir, ignore_errors=True)
            c_data = dict(self.coordinator.data)
            c_data["status"] = prev_status
            c_data["running_job"] = None
            self.coordinator.async_set_updated_data(c_data)
            # Persist only after the status is restored (WR-02, same as rescore).
            await self._learning_store.async_save(self._build_learning_store_data())
            # Release the slot (see _async_run's finally), then start the next
            # queued device retrain, if any.
            self.run_task = None
            await self._async_maybe_refit()
            await self._async_maybe_evidence()

    # -- evidence refresh (D-10, D-11, D-12, D-18) ------------------------

    def _reset_evidence_failures(self) -> None:
        """Reset the evidence failure counter (a successful stage or a fresh run)."""
        self._evidence_failures = 0
        c_data = dict(self.coordinator.data or {})
        if c_data.get("evidence_failures") != 0:
            c_data["evidence_failures"] = 0
            self.coordinator.async_set_updated_data(c_data)

    def _tombstones_rev(self) -> str:
        """The dismissal Store's current revision, or "" without a Store (Plan 07).

        The stamp every evidence entry is compared against: an entry whose
        ``tombstones_rev`` differs from this (absent counts as "") is stale and
        recomputed. A hub built by an older test has no Store, so the revision is
        "" and an unstamped entry is never needed (the upgrade case).
        """
        store = getattr(self.hub, "dismissals", None)
        return store.revision() if store is not None else ""

    def _refit_run_dismissed(
        self, job_rev: str, refit_json: Mapping[str, Any]
    ) -> bool:
        """True when a run the refit was fitted on was dismissed since it started (D-06).

        Only consulted when the dismissal Store's revision changed since the refit
        job was built (``job_rev``); then a current tombstone that matches a result
        fit run by the D-07 tolerance (``d07_tolerance_ms`` of the tombstone's and
        the refit's step) marks the verdict ``run_dismissed``. Dismissing an
        unrelated run leaves the revision changed but matches no fit run, so the
        verdict stands. Takes no review lock.
        """
        if self._tombstones_rev() == job_rev:
            return False
        dismissals = getattr(self.hub, "dismissals", None)
        if dismissals is None:
            return False
        tombstones = dismissals.tombstones()
        if not tombstones:
            return False
        step_ms = refit_json.get("step_ms")
        for pair in refit_json.get("fit_runs") or []:
            if not (isinstance(pair, (list, tuple)) and len(pair) >= 2):
                continue
            run_start, run_dur = pair[0], pair[1]
            for tomb in tombstones:
                if not isinstance(tomb, Mapping):
                    continue
                if same_run(
                    run_start,
                    run_dur,
                    tomb.get("start_ms"),
                    tomb.get("dur_s"),
                    tol_ms=d07_tolerance_ms(tomb.get("step_ms"), step_ms),
                ):
                    return True
        return False

    def _evidence_targets(self, *, include_aged: bool) -> list[dict[str, Any]]:
        """Stored candidates whose evidence the refresh stage must (re)compute.

        Only signatures visible in Review are targets: owned, dismissed, merged
        and suppressed signatures are not. Iterates self.candidates -- never
        visible_candidates() itself, which also appends
        devices.unconfirmed_candidates(): those rows are device targets that can
        never gain candidate evidence, so a predicate over them would stay true
        forever (Pitfall 3). ``include_aged`` additionally selects evidence whose
        computed_at is missing, unparsable or older than EVIDENCE_REFRESH_AGE
        (the 6-hourly refresh only, D-11a).
        """
        visible_sigs = {c.get("signature_id") for c in self.visible_candidates()}
        rev = self._tombstones_rev()
        targets: list[dict[str, Any]] = []
        for cand in self.candidates:
            sig_id = cand.get("signature_id")
            if not sig_id or sig_id not in visible_sigs:
                continue
            if self._evidence_needed(cand.get("evidence"), include_aged=include_aged, rev=rev):
                targets.append(cand)
        return targets

    @staticmethod
    def _evidence_needed(evidence: Any, *, include_aged: bool, rev: str = "") -> bool:
        """True when a stored candidate evidence dict must be (re)computed.

        Needed when it is missing, not a dict, of another EVIDENCE_VERSION, was
        computed by rescore (a narrower post-preview window that the stage
        then refreshes over the full window, D-11), or was stamped with another
        dismissal revision (``tombstones_rev`` differing from the current Store
        revision, absent counting as "", Plan 07). With ``include_aged`` a
        stored entry whose computed_at is missing, unparsable or older than
        EVIDENCE_REFRESH_AGE is needed too (D-11a).
        """
        if not isinstance(evidence, dict) or evidence.get("v") != EVIDENCE_VERSION:
            return True
        if evidence.get("source") == "rescore":
            return True
        if (evidence.get("tombstones_rev") or "") != rev:
            return True
        if include_aged:
            return _evidence_is_aged(evidence)
        return False

    @staticmethod
    def _should_replace_evidence(stored: Any, new: Mapping[str, Any]) -> bool:
        """D-11 never-narrow rule for a rescore evidence merge.

        The stored evidence is replaced only when it is missing, not a dict, of
        another EVIDENCE_VERSION, or covers no more observed days than the new
        one. Both sides measure observed_days by the same evidence window
        contract, so the comparison is like for like.
        """
        if not isinstance(stored, dict) or stored.get("v") != EVIDENCE_VERSION:
            return True
        stored_days = int((stored.get("window") or {}).get("observed_days") or 0)
        new_days = int((new.get("window") or {}).get("observed_days") or 0)
        return new_days >= stored_days

    async def _async_maybe_evidence(
        self, *, include_aged: bool = False, rescore_attempted: bool = False
    ) -> None:
        """Deferred single-flight entry to the evidence refresh stage (D-10, D-12).

        Defers (never raises already_running) while a job holds the slot, and
        stops once the failure cap is reached. A due rescore keeps priority
        (D-10): unless rescore_attempted, the claimed part starts nothing while
        a rescore is due, so evidence follows from that rescore's own finally.
        """
        if self._stopped or self._job_active():
            return
        if self._evidence_failures >= EVIDENCE_MAX_FAILURES:
            return
        self._start_pending = True
        try:
            await self._async_maybe_evidence_claimed(include_aged, rescore_attempted)
        finally:
            self._start_pending = False

    async def _async_maybe_evidence_claimed(
        self, include_aged: bool, rescore_attempted: bool
    ) -> None:
        """Start the evidence stage when targets exist; the caller holds the slot."""
        # Drop device_evidence for devices that are gone before computing targets:
        # a retired or removed device loses its entry at the next hook check,
        # even when no stage starts.
        self._prune_device_evidence()
        cand_targets = self._evidence_targets(include_aged=include_aged)
        device_targets = self._device_evidence_targets(include_aged=include_aged)
        if not cand_targets and not device_targets:
            return
        if not rescore_attempted and await self._async_rescore_due_bounds() is not None:
            # A due rescore takes the slot at its own trigger (restart or the
            # 6-hourly refresh); it never starts here, because that would change
            # when rescores begin and re-run a failing rescore from this finally.
            return
        if self._stopped:
            return
        self.run_task = self.entry.async_create_background_task(
            self.hass,
            self._async_run_evidence(
                [str(t.get("signature_id")) for t in cand_targets],
                evidence_devices=device_targets,
            ),
            "powerguesser_evidence",
        )

    def _device_evidence_targets(self, *, include_aged: bool) -> list[dict[str, Any]]:
        """evidence_sources() entries whose device evidence must be (re)computed.

        Needed when the stored entry is missing, not a dict, of another
        EVIDENCE_VERSION or computed for another active_v, or (``include_aged``
        only) aged. Reads only devices.evidence_sources(): it never touches a
        device record (D-07a/D-13).
        """
        devices = getattr(self.hub, "devices", None)
        if devices is None:
            return []
        targets: list[dict[str, Any]] = []
        # Hoisted once: the Store revision does not change inside this read loop
        # (review round 3, #14).
        rev = self._tombstones_rev()
        for source in devices.evidence_sources():
            uuid = str(source.get("uuid"))
            stored = self._device_evidence.get(uuid)
            if not isinstance(stored, dict) or stored.get("v") != EVIDENCE_VERSION:
                targets.append(source)
                continue
            if int(stored.get("active_v") or 0) != int(source.get("active_v") or 0):
                targets.append(source)
                continue
            # Plan 07 (DISM-02): an entry stamped with another dismissal revision
            # is stale and recomputed (absent counts as "").
            if (stored.get("tombstones_rev") or "") != rev:
                targets.append(source)
                continue
            if include_aged and _evidence_is_aged(stored):
                targets.append(source)
        return targets

    def _prune_device_evidence(self) -> None:
        """Drop device_evidence entries whose uuid is no longer an evidence source.

        A retired or removed device loses its evidence entry at the next hook
        check even when no stage starts; the next learning Store save persists
        the pruned map. Not called from _build_learning_store_data: that is a
        plain serializer used at every save site, and a pruning side effect there
        would couple every save to the device view.
        """
        if not self._device_evidence:
            return
        devices = getattr(self.hub, "devices", None)
        if devices is None:
            return
        live = {str(source.get("uuid")) for source in devices.evidence_sources()}
        for uuid in [u for u in self._device_evidence if u not in live]:
            del self._device_evidence[uuid]

    def device_evidence(self, uuid: str) -> dict[str, Any] | None:
        """Stored device evidence, or the confirmed-from candidate's evidence (D-07a).

        The stored entry wins while it is a dict of the current
        EVIDENCE_VERSION (an entry for an older active_v keeps showing until the
        refresh replaces it). As a read-time fallback for a just-confirmed device
        (confirm starts no job, so no stage has run since), the evidence of the
        candidate whose signature_id is the record's signature_id is returned
        when it is a dict of the current version; nothing is copied into the
        record (D-13, resolve at read time).
        """
        stored = self._device_evidence.get(str(uuid))
        if isinstance(stored, dict) and stored.get("v") == EVIDENCE_VERSION:
            return stored
        devices = getattr(self.hub, "devices", None)
        record = devices.record(str(uuid)) if devices is not None else None
        sig_id = str((record or {}).get("signature_id") or "")
        if sig_id:
            for cand in self.candidates:
                if str(cand.get("signature_id")) != sig_id:
                    continue
                evidence = cand.get("evidence")
                if isinstance(evidence, dict) and evidence.get("v") == EVIDENCE_VERSION:
                    return evidence
                break
        return None

    async def _merge_evidence(
        self, evidence_map: Mapping[str, Any], evidence_devices: Sequence[Any]
    ) -> None:
        """Merge a stage result into candidates and device evidence (D-07a, T-07-11).

        Candidate evidence merges by signature_id only into candidates still
        present: a candidate removed mid-stage is never resurrected. Device
        entries merge only for the uuids the stage was sent (still among
        evidence_sources()), recording the active_v the artefact was computed
        for, so a later version change re-targets the entry.
        """
        changed = False
        rev = self._tombstones_rev()
        device_by_key = {
            f"device:{source['uuid']}": (
                str(source["uuid"]),
                int(source.get("active_v") or 0),
            )
            for source in evidence_devices
        }
        for key, entry in evidence_map.items():
            if not isinstance(entry, dict):
                continue
            device = device_by_key.get(str(key))
            if device is not None:
                uuid, active_v = device
                stored = self._device_evidence.get(uuid)
                # An unparsable artefact yields an n_runs-0 entry (the deliberate
                # D-12b anti-loop mechanism). Keep a good stored entry rather than
                # clobber it, but ALWAYS replace a missing or stale one: a stale
                # entry (wrong EVIDENCE_VERSION, active_v or dismissal revision)
                # keeps _device_evidence_targets true, so the success path would
                # re-run the stage from its finally without bound (MR !17 notes
                # 4917/4921; the revision is never tested for key presence, or the
                # entry written after the last restore would loop, Plan 07).
                if (
                    entry.get("n_runs")
                    or not isinstance(stored, dict)
                    or stored.get("v") != EVIDENCE_VERSION
                    or int(stored.get("active_v") or 0) != active_v
                    or (stored.get("tombstones_rev") or "") != rev
                ):
                    self._device_evidence[uuid] = {**entry, "active_v": active_v}
                    changed = True
        for cand in self.candidates:
            sig_id = str(cand.get("signature_id"))
            evidence = evidence_map.get(sig_id)
            if isinstance(evidence, dict):
                existing = cand.get("evidence")
                # Same rule as the device path: keep a good entry rather than
                # clobber it with an n_runs-0 entry, but always replace a stale one
                # (older EVIDENCE_VERSION, source == "rescore", or another
                # dismissal revision) — otherwise _evidence_needed stays true and
                # the success path re-runs the stage from its finally without bound
                # (MR !17 notes 4917/4922; the revision is never tested for key
                # presence, or the entry written after the last restore would
                # loop, Plan 07).
                if (
                    evidence.get("n_runs")
                    or self._evidence_needed(existing, include_aged=False, rev=rev)
                ):
                    cand["evidence"] = evidence
                    changed = True
        self._prune_device_evidence()
        if changed and self._candidates_record is not None:
            self._candidates_record["candidates"] = self.candidates
            await self._candidates_store.async_save(self._candidates_record)

    async def _async_run_evidence(
        self, sig_ids: Sequence[str], *, evidence_devices: Sequence[Any] = ()
    ) -> None:
        """Run the worker evidence stage for the given candidate signatures.

        Mirrors _async_run_refit's job shape, except the stage directory is
        created and removed in the executor (never on the event loop, project
        constraint). D-18: status is untouched; only running_job becomes
        "evidence", so a restart during the stage never reads as failed.
        """
        sig_id_set = {str(s) for s in sig_ids}
        c_data = dict(self.coordinator.data)
        c_data["running_job"] = "evidence"
        self.coordinator.async_set_updated_data(c_data)

        stage_dir: Path | None = None
        evidence_succeeded = False
        try:
            # The executor thread must not read supervisor state the loop
            # mutates: build the plain deep-copied job inputs here, on the loop.
            cand_artefacts = [
                copy.deepcopy(c)
                for c in self.candidates
                if str(c.get("signature_id")) in sig_id_set
            ]
            device_artefacts = [
                dict(
                    copy.deepcopy(source["artefact"]),
                    signature_id=f"device:{source['uuid']}",
                )
                for source in evidence_devices
            ]
            now_iso = dt_util.utcnow().isoformat()
            # Plan 11-02 (D-10): the HA time zone reaches the evidence stage so
            # its heat counts bucket in the same zone the panel names.
            tz_name = str(dt_util.get_default_time_zone())

            def _prepare_evidence(
                cand_artefacts: list[dict[str, Any]],
                device_artefacts: list[dict[str, Any]],
                now_iso: str,
                tz_name: str,
            ) -> tuple[Path, Path]:
                new_dir = Path(tempfile.mkdtemp(prefix="powerguesser-evidence-"))
                # Only job_extract is used, and never via shadow=True: the shadow
                # job empties metered_channels, which changes the residual and
                # would break the cross-plan evidence window contract.
                job_extract, _cache_key, _window_end_ms = self._build_extract_job_data(
                    new_dir
                )
                job = {
                    **job_extract,
                    "stage_dir": str(new_dir),
                    "candidates": cand_artefacts + device_artefacts,
                    "now_iso": now_iso,
                    "tz_name": tz_name,
                }
                job_path = new_dir / "job_evidence.json"
                job_path.write_text(json.dumps(job, indent=2), encoding="utf-8")
                return new_dir, job_path

            stage_dir, job_path = await self.hass.async_add_executor_job(
                _prepare_evidence, cand_artefacts, device_artefacts, now_iso, tz_name
            )
            res = _require_outputs(
                "evidence", await self._async_run_stage("evidence", job_path)
            )

            def _read_evidence(path: str) -> dict[str, Any]:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)

            evidence_map = await self.hass.async_add_executor_job(
                _read_evidence, str(res["result"])
            )

            await self._merge_evidence(evidence_map, evidence_devices)
            evidence_succeeded = True
            self._reset_evidence_failures()
        except Exception as err:  # noqa: BLE001 - a stage failure is counted, never raised
            _LOGGER.warning("Evidence refresh failed: %s", err)
            self._evidence_failures += 1
            c_data = dict(self.coordinator.data)
            c_data["evidence_failures"] = self._evidence_failures
            self.coordinator.async_set_updated_data(c_data)
        finally:
            if stage_dir is not None:
                await self.hass.async_add_executor_job(shutil.rmtree, stage_dir, True)
            c_data = dict(self.coordinator.data)
            c_data["running_job"] = None
            self.coordinator.async_set_updated_data(c_data)
            await self._learning_store.async_save(self._build_learning_store_data())
            self.run_task = None
            if evidence_succeeded:
                # D-12b: only a SUCCESS re-checks the hook from its own finally; a
                # failure waits for the next natural trigger, so the cap is spread
                # over time rather than spent in one burst.
                await self._async_maybe_evidence()

    async def _async_run_stage(
        self, stage: str, job_path: Path | str
    ) -> dict[str, Any]:
        """Spawn the worker subprocess for a stage and stream results."""
        argv = [
            sys.executable,
            "-P",
            str(WORKER_ENTRY),
            stage,
            "--job",
            str(job_path),
            "--watch-stdin",
        ]
        if IONICE is not None:
            argv = [IONICE, "-c3"] + argv

        env = {
            **os.environ,
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }

        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            close_fds=False,
        )
        self._proc = proc
        stderr_tail = bytearray()

        async def _drain_stderr() -> None:
            if proc.stderr is None:
                return
            while True:
                chunk = await proc.stderr.read(1024)
                if not chunk:
                    break
                stderr_tail.extend(chunk)
                if len(stderr_tail) > 2048:
                    del stderr_tail[:-2048]

        drain_task = asyncio.create_task(_drain_stderr())

        async def _read_stdout() -> dict[str, Any]:
            done_payload: dict[str, Any] | None = None
            last_error: str | None = None
            assert proc.stdout is not None
            while True:
                line_bytes = await proc.stdout.readline()
                if not line_bytes:
                    break
                line_str = line_bytes.decode("utf-8", errors="replace").strip()
                if not line_str:
                    continue
                try:
                    event = json.loads(line_str)
                except Exception:
                    continue
                ev_type = event.get("event")
                if ev_type == "done":
                    done_payload = event
                elif ev_type == "error":
                    last_error = event.get("error", "Unknown worker error")
                elif ev_type == "progress" and event.get("step") == "skipped":
                    # IN-01: the reader drops every non-`done`/`error` event, so
                    # a per-artefact skip would otherwise leave no trace. Surface
                    # it in the HA log here; the batch still succeeds.
                    _LOGGER.warning(
                        "Learning stage %s skipped an unusable artefact (id=%s): %s",
                        stage,
                        event.get("id"),
                        event.get("error"),
                    )
                elif ev_type == "progress" and event.get("step") == "day":
                    # Phase 15 (D-08): forward the back-fill stage's per-day
                    # progress to the manager's callback. A non-int i/n is
                    # ignored, never raised.
                    callback = self._stage_progress
                    if callback is not None:
                        try:
                            callback(int(event.get("i")), int(event.get("n")))
                        except (TypeError, ValueError):
                            pass

            await proc.wait()
            await drain_task
            tail_text = stderr_tail.decode("utf-8", errors="replace").strip()
            if last_error is not None:
                raise LearningStageError(f"{stage}: {last_error}")
            if proc.returncode != 0:
                raise LearningStageError(
                    f"{stage} exited with code {proc.returncode}; stderr: {tail_text}"
                )
            if done_payload is None:
                raise LearningStageError(
                    f"{stage} produced no done event; exit code {proc.returncode}; stderr: {tail_text}"
                )

            stats = done_payload.get("stats", {})
            wall_s = float(stats.get("wall_s", 0.0))
            _LOGGER.info(
                "Learning stage %s finished in %.1f s, peak memory %s",
                stage,
                wall_s,
                peak_memory_text(stats),
            )
            outputs = done_payload.get("outputs", {})
            return {**outputs, "stats": stats}

        try:
            async with asyncio.timeout(STAGE_TIMEOUT_S):
                return await _read_stdout()
        except TimeoutError:
            tail_text = stderr_tail.decode("utf-8", errors="replace").strip()
            raise LearningStageError(
                f"{stage} timed out after {STAGE_TIMEOUT_S} s; stderr: {tail_text}"
            ) from None
        finally:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                # T-20-15 (review OpenCode MEDIUM L124@45c1e89): await the reaper through
                # the absorb-and-retry helper, so a second cancellation cannot detach it
                # before the killed child is reaped. The child is already killed, so the
                # wait is bounded.
                await _await_absorbing_cancel(asyncio.ensure_future(proc.wait()))
            if not drain_task.done():
                drain_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await drain_task

    def _record_model_mismatch(self, snapshot: RunSnapshot, returned: str) -> None:
        """Count a learning request answered by another model than requested.

        A router (for example LiteLLM) can silently fall back to another model, so
        the run records the requested and returned model and the number of
        affected requests, and warns once per run. The run is not aborted.
        """
        c_data = dict(self.coordinator.data)
        current = c_data.get("model_mismatch_run")
        if not current:
            _LOGGER.warning(
                "LLM endpoint %s answered a learning request for model %s with model %s; "
                "the router may have fallen back to another model",
                endpoint_location(snapshot.base_url).host,
                snapshot.model,
                returned,
            )
            current = {"requested": snapshot.model, "returned": returned, "requests": 0}
        c_data["model_mismatch_run"] = {
            **current,
            "requests": int(current.get("requests", 0)) + 1,
        }
        self.coordinator.async_set_updated_data(c_data)

    def _record_trimmed(self, paths: Sequence[str]) -> None:
        """Count free-text fields of an accepted proposal that were cut to their length cap.

        Providers do not reliably honour the caps (03-SPIKE.md follow-up 7), so over-long
        labels, rationales, analysis and merge reasons are trimmed locally instead of costing
        a repair turn. This is a soft note: logged at INFO (paths only, no text) and counted
        in the run, never an error.
        """
        if not paths:
            return
        _LOGGER.info(
            "Trimmed %d over-long free-text field(s) of the LLM proposal to their length caps: %s",
            len(paths),
            ", ".join(paths),
        )
        c_data = dict(self.coordinator.data)
        c_data["trimmed_run"] = int(c_data.get("trimmed_run") or 0) + len(paths)
        self.coordinator.async_set_updated_data(c_data)

    def _record_captures_left_out(self, left_out: int) -> None:
        """Store how many eligible captures the example budget left out (D-08).

        Set once per production run right after round 1 is built; the shadow pass
        never calls this, so it cannot clear the production figure.
        """
        c_data = dict(self.coordinator.data)
        c_data["captures_left_out_run"] = int(left_out)
        self.coordinator.async_set_updated_data(c_data)

    def _map_capture_verdicts(self, state: _RoundsState) -> dict[str, str]:
        """Map the run's example verdicts (eN -> capture_id) to {capture_id: verdict}."""
        mapped: dict[str, str] = {}
        for entry in state.example_verdicts:
            if not isinstance(entry, Mapping):
                continue
            capture_id = state.example_id_map.get(str(entry.get("example", "")))
            verdict = entry.get("verdict")
            if capture_id and verdict in proposal.EXAMPLE_VERDICTS:
                mapped[str(capture_id)] = str(verdict)
        return mapped

    def capture_verdict(self, capture_id: str) -> str | None:
        """The stored per-example LLM verdict for one capture, or None (D-07)."""
        return self._capture_verdicts.get(str(capture_id))

    def _record_tokens(
        self,
        usage: Any,
        *,
        est_in: int,
        content_bytes: int,
        caps: Caps,
    ) -> tuple[int, int, bool]:
        """Record tokens and cost used by an LLM completion.

        Returns (prompt tokens, completion tokens, reported): reported is False when the
        counts are local estimates, which must never feed the truncation guard or its
        calibration (WR-13).
        """
        has_usage = False
        prompt_t = 0
        comp_t = 0
        if isinstance(usage, dict) and "prompt_tokens" in usage and "completion_tokens" in usage:
            p_val = usage.get("prompt_tokens")
            c_val = usage.get("completion_tokens")
            if p_val is not None and c_val is not None:
                prompt_t = int(p_val)
                comp_t = int(c_val)
                has_usage = True
        elif isinstance(usage, (tuple, list)) and len(usage) >= 2:
            prompt_t = int(usage[0])
            comp_t = int(usage[1])
            has_usage = True

        if not has_usage:
            prompt_t = est_in
            comp_t = output_estimate(content_bytes)

        self._add_tokens(prompt_t, comp_t, caps)
        return prompt_t, comp_t, has_usage

    def _add_tokens(
        self, prompt_t: int, comp_t: int, caps: Caps, *, estimated: bool = False
    ) -> None:
        """Add tokens (and cost) to the run and month counters and persist them soon.

        The delayed save keeps the month counters across a reload or restart that
        cancels the run, also for endpoints that report no usage (WR-04).

        ``estimated=True`` marks only the user-cancel in-flight estimate (D-03, D-32):
        it sets ``_run_estimated`` so the finished history row carries the flag. Every
        other caller (the no-usage local estimate in ``_record_tokens`` and the billed
        timeout/5xx estimate in ``_on_billable_failure``) leaves it False.
        """
        if estimated:
            self._run_estimated = True
        c_data = dict(self.coordinator.data)
        tokens_run = c_data.get("tokens_run", {"input": 0, "output": 0})
        tokens_run = {
            "input": int(tokens_run.get("input", 0)) + prompt_t,
            "output": int(tokens_run.get("output", 0)) + comp_t,
        }
        c_data["tokens_run"] = tokens_run

        # Phase 20 (D-22): accumulate the run's cost beside its tokens, from the same
        # request_cost value the month counter uses, so a history record's cost is the
        # run's cost_run at finish and is never re-derived from later prices. It stays
        # None while request_cost returns None (a price unset).
        cost_add = request_cost(prompt_t, comp_t, caps)
        if cost_add is not None:
            previous_run_cost = c_data.get("cost_run")
            c_data["cost_run"] = (
                float(previous_run_cost) if previous_run_cost is not None else 0.0
            ) + cost_add
        else:
            c_data.setdefault("cost_run", None)

        curr_month_key = month_key(dt_util.now())
        month_info = c_data.get(
            "month",
            {"key": curr_month_key, "input": 0, "output": 0, "cost": None},
        )
        if month_info.get("key") != curr_month_key:
            month_info = {"key": curr_month_key, "input": 0, "output": 0, "cost": None}

        new_cost = month_info.get("cost")
        if cost_add is not None:
            new_cost = (float(new_cost) if new_cost is not None else 0.0) + cost_add

        month_info = {
            "key": curr_month_key,
            "input": int(month_info.get("input", 0)) + prompt_t,
            "output": int(month_info.get("output", 0)) + comp_t,
            "cost": new_cost,
        }
        c_data["month"] = month_info
        self.coordinator.async_set_updated_data(c_data)
        self._learning_store.async_delay_save(self._build_learning_store_data, 1)

    async def _async_ask(
        self,
        body: dict[str, Any],
        *,
        round_no: int,
        digest_bytes: int,
        cluster_ids: Sequence[str],
        plug_ids: Sequence[str],
        snapshot: RunSnapshot,
        cluster_kinds: Mapping[str, str] | None = None,
        stage_dir: Path | None = None,
        example_ids: Sequence[str] = (),
    ) -> dict[str, Any]:
        """Request completion from LLM with classification, validation, repair, and salvage.

        digest_bytes is the escaped digest's share of body's payload bytes; repair turns
        resend no digest and are checked with 0. ``example_ids`` lists the capture-example
        ids the reply must answer; with the default the body is capture-free and every
        code path is unchanged (D-07). The written proposal file never carries the
        optional example_verdicts key, so the compile job and the prompt-refine
        ``previous`` stay free of them.
        """
        if stage_dir is None:
            stage_dir = Path(self.hass.config.path(BUFFER_DIR, LEARNING_DIR)) / getattr(
                self, "_current_run_id", "current"
            )

        client = LlmClient(self.hass, snapshot.base_url, snapshot.api_key)
        current_body = body
        turn = 1
        # The last parsed object, its trimmed paths and its own validation errors; salvage
        # must pair the object with the errors of the same turn (WR-06).
        last_parsed_obj: object = None
        last_trimmed: list[str] = []
        last_parsed_errors: list[str] = []

        calib_key = f"{endpoint_location(snapshot.base_url).host}|{snapshot.model}"
        calib_entry = self._calibration.get(calib_key)
        calib_ratio = (
            float(calib_entry["ratio"]) if calib_entry and "ratio" in calib_entry else None
        )
        calib_n = int(calib_entry["n"]) if calib_entry and "n" in calib_entry else 0

        while True:
            # Phase 20 (D-17): each ask round publishes "ask" with its round number;
            # a repair turn inside the round re-publishes the same value and is a no-op.
            self._set_progress("ask", round_no)
            turn_no = turn
            req_to_write = current_body

            n_bytes = payload_bytes(current_body)
            est_in = estimate_tokens(n_bytes, calibrated_ratio=calib_ratio)

            usage = self._get_current_usage()
            cap = check_request(est_in, snapshot.max_tokens, usage, snapshot.caps)
            if cap is not None:
                limit = getattr(snapshot.caps, cap)
                raise LearningCapped(cap, limit)

            def _write_req() -> None:
                (stage_dir / f"request_{round_no}_{turn_no}.json").write_text(
                    json.dumps(req_to_write, indent=2), encoding="utf-8"
                )
                if turn_no == 1:
                    (stage_dir / f"request_{round_no}.json").write_text(
                        json.dumps(req_to_write, indent=2), encoding="utf-8"
                    )

            await self.hass.async_add_executor_job(_write_req)

            # D-03/D-32, T-20-35: mark the request as being on the wire right before
            # each attempt and clear the mark as soon as that attempt settles, so the
            # flag brackets only the window a request is genuinely in flight. A user
            # cancel that interrupts the call counts it once as a flagged estimate; a
            # cancel during the retry back-off after any settled attempt — a billed
            # timeout or 5xx, a connect error, or a retryable 408/429/503 that sleeps up
            # to 60 s on Retry-After — adds nothing (review OpenCode MEDIUM round 2
            # L5901).
            on_wire = [False]

            def _on_attempt_start() -> None:
                on_wire[0] = True

            def _on_attempt_end() -> None:
                # The attempt's send has settled (a response or a connect/timeout error):
                # nothing is on the wire, so the back-off before the next retry is not an
                # in-flight request. A CancelledError out of the send never reaches here,
                # so a cancel of the live request still counts.
                on_wire[0] = False

            def _on_billable_failure(will_retry: bool, est_in: int = est_in) -> None:
                # A timed-out or 5xx attempt may have been billed without usage: count the
                # worst case, and refuse a retry that would exceed a cap (WR-04). The
                # attempt is no longer on the wire, so clear the flag first.
                on_wire[0] = False
                self._add_tokens(est_in, snapshot.max_tokens, snapshot.caps)
                if will_retry:
                    retry_cap = check_request(
                        est_in, snapshot.max_tokens, self._get_current_usage(), snapshot.caps
                    )
                    if retry_cap is not None:
                        raise LearningCapped(retry_cap, getattr(snapshot.caps, retry_cap))

            try:
                resp = await client.async_complete(
                    current_body,
                    on_billable_failure=_on_billable_failure,
                    on_attempt_start=_on_attempt_start,
                    on_attempt_end=_on_attempt_end,
                )
            except asyncio.CancelledError:
                # D-03: the in-flight request is counted once against the caps as a
                # conservative estimate — the figure check_request reserved for it
                # (est_in + max_tokens) — and flagged so the history row reads
                # estimated (D-32). ``on_wire`` is cleared as soon as any attempt
                # settles, so a cancel during a retry back-off (after a connect error or
                # a retryable status that charges nothing) adds nothing.
                if self._cancel_requested and on_wire[0]:
                    self._add_tokens(
                        est_in, snapshot.max_tokens, snapshot.caps, estimated=True
                    )
                raise
            self._last_llm_model = resp.model
            if not model_matches(snapshot.model, resp.model):
                self._record_model_mismatch(snapshot, resp.model)

            # The first successful LLM response of any run deletes ISSUE_LLM_AUTH
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LLM_AUTH)

            # Update tokens
            prompt_t, comp_t, usage_reported = self._record_tokens(
                resp.usage,
                est_in=est_in,
                content_bytes=resp.content_bytes,
                caps=snapshot.caps,
            )

            if usage_reported:
                if snapshot.truncation_guard and truncation_suspected(
                    prompt_t, n_bytes, digest_bytes
                ):
                    raise LearningRunError(
                        f"prompt_truncated: endpoint reported {prompt_t} prompt tokens for {n_bytes} bytes; if your provider counts tokens differently, turn off the truncation check on the Learning options card of the PowerGuesser panel's Training tab"
                    )
                new_ratio, new_n = update_ratio(calib_ratio, calib_n, prompt_t, n_bytes)
                calib_ratio = new_ratio
                calib_n = new_n
                self._calibration[calib_key] = {"ratio": new_ratio, "n": new_n}
                await self._learning_store.async_save(self._build_learning_store_data())

            # Classify response
            if resp.finish_reason == "length":
                _LOGGER.warning(
                    "Learning reply hit the per-call completion limit of %d tokens "
                    "(output_truncated). Raise 'Maximum completion tokens per call' on the "
                    "Token and cost limits card of the PowerGuesser panel's Training tab; "
                    "reasoning models spend hidden reasoning tokens inside this limit.",
                    snapshot.max_tokens,
                )
                raise LearningRunError("output_truncated")

            msg = resp.message or {}
            refusal = msg.get("refusal")
            if refusal:
                raise LearningRunError("refused")

            content = msg.get("content")
            tool_calls = msg.get("tool_calls")
            if (
                content is None or (isinstance(content, str) and not content.strip())
            ) and not tool_calls:
                raise LearningRunError("empty_output")

            # Extract raw output text
            if isinstance(content, str) and content.strip():
                raw_text = content
            elif tool_calls and isinstance(tool_calls, list) and len(tool_calls) > 0:
                raw_text = tool_calls[0].get("function", {}).get("arguments", "")
            else:
                raw_text = ""

            parsed_obj, _ = extract_json(msg)
            parsed_proposal, errors, trimmed = proposal.parse_proposal(
                msg,
                cluster_ids=cluster_ids,
                plug_ids=plug_ids,
                cluster_kinds=cluster_kinds,
                example_ids=example_ids,
            )
            if parsed_obj is not None:
                last_parsed_obj = parsed_obj
                last_trimmed = trimmed
                last_parsed_errors = errors

            if not errors and parsed_proposal is not None:
                self._record_trimmed(trimmed)
                # D-07: the on-disk proposal is strip of the optional verdict list;
                # the caller pops it from the returned dict to store it.
                file_proposal = parsed_proposal
                if example_ids:
                    file_proposal, _ = proposal.pop_example_verdicts(parsed_proposal)

                def _write_prop() -> None:
                    (stage_dir / f"proposal_{round_no}.json").write_text(
                        json.dumps(file_proposal, indent=2), encoding="utf-8"
                    )

                await self.hass.async_add_executor_job(_write_prop)
                return parsed_proposal

            if turn <= MAX_REPAIR_TURNS:
                current_body = prompts.build_repair_request(
                    model=snapshot.model,
                    profile=snapshot.profile,
                    max_tokens=snapshot.max_tokens,
                    cluster_ids=cluster_ids,
                    plug_ids=plug_ids,
                    invalid_output=raw_text[:REPAIR_OUTPUT_MAX_CHARS],
                    errors=sorted(errors),
                    example_ids=example_ids,
                )
                digest_bytes = 0
                turn += 1
                continue

            # After MAX_REPAIR_TURNS repair requests failed, attempt salvage
            if last_parsed_obj is not None:
                salvaged = proposal.salvage(
                    last_parsed_obj,
                    last_parsed_errors,
                    cluster_ids=cluster_ids,
                    plug_ids=plug_ids,
                    cluster_kinds=cluster_kinds,
                    example_ids=example_ids,
                )
                if salvaged is not None:
                    salvaged_proposal, _ = salvaged
                    self._record_trimmed(last_trimmed)
                    file_salvaged = salvaged_proposal
                    if example_ids:
                        file_salvaged, _ = proposal.pop_example_verdicts(
                            salvaged_proposal
                        )

                    def _write_salvaged() -> None:
                        (stage_dir / f"proposal_{round_no}.json").write_text(
                            json.dumps(file_salvaged, indent=2), encoding="utf-8"
                        )

                    await self.hass.async_add_executor_job(_write_salvaged)
                    return salvaged_proposal

            raise LearningRunError("malformed_output")



async def async_remove_learning_data(hass: HomeAssistant) -> None:
    """Remove learning files and stores."""
    learning_dir = hass.config.path(BUFFER_DIR, LEARNING_DIR)
    await hass.async_add_executor_job(shutil.rmtree, learning_dir, True)
    for key in (
        LEARNING_STORE_KEY,
        CANDIDATES_STORE_KEY,
        CONSENT_STORE_KEY,
        REVIEW_STORE_KEY,
    ):
        await Store(hass, LEARNING_STORES_VERSION, key).async_remove()
    # Plug sessions (Plan 06-06, D-09) live in their own Store. Without this the
    # records survive entry removal, so a reinstall restores stale open sessions
    # and a ghost session plug is re-tracked and silently subtracted from the
    # remainder (REV-04).
    await Store(hass, SESSIONS_STORE_VERSION, SESSIONS_STORE_KEY).async_remove()
