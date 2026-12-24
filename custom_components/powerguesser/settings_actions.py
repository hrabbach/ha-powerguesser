"""The settings write path: one guarded write per section (Phase 22; D-07, D-13, D-14).

Every panel settings save goes through :func:`_async_guarded_write`: the single
place that takes the per-hub review lock, compares the section's stale-guard
token, merges the section's own keys into the live mappings and makes exactly
one ``hass.config_entries.async_update_entry`` call with **no await between the
read and the write** (RESEARCH P1). A tab whose ``expect`` no longer matches is
refused with :class:`SettingsRefusal` ``conflict`` and nothing is written; there
is no control anywhere that overwrites a section another session changed (D-14).

The lock is ``review_actions._review_lock``: the panel's one write lock, shared
with the review, share, back-fill and device actions, so a settings save can
never interleave with a rename rewrite or another section's save. It is not
reentrant, so it is taken exactly once here and never by a ``build`` callable.

A save never reloads the integration: ``async_update_entry`` fires the entry's
update listener like any options write, and that listener (`__init__`) reconciles
devices, rebuilds the hub for a phase-subset change and re-evaluates the learning
gates — all without a reload (D-07).

Reads go through :mod:`settings` only (the Plan 22-02 accessor lint); the keys and
their defaults stay single-sourced in ``const`` / ``settings``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from datetime import datetime
import logging
import math
from typing import Any, NamedTuple

import voluptuous as vol

from homeassistant.core import valid_entity_id
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from . import review_actions, settings
from .consent import consent_valid, format_origin
from .energy_prefs import (
    async_get_prefs,
    collect_registry_facts,
    device_consumption_power_entities,
)
from .review_store import SESSION_END_USER
from .const import (
    CONF_INVERT_PHASES,
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_LLM_MODEL,
    CONF_LLM_PROBE,
    CONF_MAX_TOKENS,
    CONF_MIN_EDGE_W,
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
    DOMAIN,
    ISSUE_LLM_AUTH,
    LEARNING_LIMITS,
    SCHEDULE_MODES,
    WEEKDAYS,
)
from .engine.compute import channel_value_w
from .engine.model import Role
from .engine.phases import PhaseSumResult, check_phase_sum
from .hub import parse_watts
from .llm_client import (
    LlmAuthError,
    LlmClient,
    LlmUnusableModel,
    endpoint_origin,
    normalise_base_url,
)

# The sections the Learning cards write (S74-S76, D-10, C1/A-2).
SECTION_OPTIONS = "options"
SECTION_BUDGET = "budget"
SECTION_SCHEDULE = "schedule"
# The LLM endpoint card's section (S72, D-13, plan 22-06). The values live in
# ``entry.data``; the token hashes the non-secret ones only.
SECTION_LLM = settings.LLM_SECTION
# The Phase power card's section (S77, D-10, plan 22-09). Its values are the raw
# stored phase ids and the invert flag, so the hub's rename rewrite moves the token.
SECTION_PHASES = settings.PHASE_SECTION

# The four LLM endpoint keys a "Remove endpoint" write drops in one update.
LLM_KEYS: tuple[str, ...] = (
    CONF_LLM_BASE_URL,
    CONF_LLM_API_KEY,
    CONF_LLM_MODEL,
    CONF_LLM_PROBE,
)

_LOGGER = logging.getLogger(__name__)

# The five cap keys and the three optional price/limit keys (the split the cards use).
_CAP_KEYS: tuple[str, ...] = (
    CONF_MAX_TOKENS,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
)
_PRICE_KEYS: tuple[str, ...] = (
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_MONTH_COST_LIMIT,
)
_BOOL_KEYS: tuple[str, ...] = (
    CONF_SHARE_NAMES,
    CONF_TRUNCATION_GUARD,
    CONF_VALIDATE_AFTER_LEARNING,
)
_STRING_KEYS: tuple[str, ...] = (
    CONF_SCHEDULE,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SCHEDULE_TIME,
)

# The option key each cross-field learning code lands on (S74's brackets).
_LEARNING_ERROR_FIELDS: dict[str, str] = {
    "cost_limit_needs_prices": CONF_MONTH_COST_LIMIT,
    "max_tokens_above_run_cap": CONF_MAX_TOKENS,
}

# A ``build`` callable: given the live options and data views, it returns the
# mapping to write for each (or ``None`` to leave that mapping untouched).
Build = Callable[
    [Mapping[str, Any], Mapping[str, Any]],
    "tuple[dict[str, Any] | None, dict[str, Any] | None]",
]


class SettingsRefusal(Exception):
    """A typed settings refusal: a closed-set ``code`` and an optional ``field``.

    ``code`` is one of ``panel_api.SETTINGS_CODES`` (the panel maps it to an i18n
    key); ``field`` is an option key from the closed field set, or ``None`` for a
    card-level refusal. The message text is for logs only — a response never
    carries ``str(exception)`` (T-10-24).
    """

    def __init__(self, code: str, field: str | None = None) -> None:
        super().__init__(f"Settings refused: {code}")
        self.code = code
        self.field = field


async def _async_guarded_write(
    hub: Any,
    section: str,
    expect: str,
    build: Build,
) -> bool:
    """Compare one section's token and write it once, under the review lock (D-07).

    Inside :func:`review_actions._review_lock`: the section's current token is
    compared with ``expect`` (a mismatch raises :class:`SettingsRefusal`
    ``conflict`` and writes nothing), then ``build`` is called with the entry's
    live views and its result written with one ``async_update_entry`` call. There
    is no ``await`` between taking the views and the write, so a concurrent
    rename rewrite or another section's save can never be overwritten (P1).

    Returns the ``async_update_entry`` verdict: ``False`` when the build asked for
    no change at all, and Home Assistant's own value (``False`` for identical
    values, which fires no update listener) otherwise.
    """
    async with review_actions._review_lock(hub):
        if settings.section_token(hub.entry, section) != expect:
            raise SettingsRefusal("conflict")
        options_view = settings.options_view(hub.entry)
        data_view = settings.data_view(hub.entry)
        new_options, new_data = build(options_view, data_view)
        update: dict[str, Any] = {}
        if new_options is not None:
            update["options"] = new_options
        if new_data is not None:
            update["data"] = new_data
        if not update:
            return False
        return hub.hass.config_entries.async_update_entry(hub.entry, **update)


def _options_merge(
    options_view: Mapping[str, Any], values: Mapping[str, Any]
) -> dict[str, Any]:
    """The live options with the three Learning option booleans applied (SET-03).

    Every other option key is kept exactly as stored. The three values are
    written as real booleans (the command schema already refused anything else),
    so a stored non-bool is healed in the same write.
    """
    return {
        **options_view,
        CONF_SHARE_NAMES: bool(values[CONF_SHARE_NAMES]),
        CONF_TRUNCATION_GUARD: bool(values[CONF_TRUNCATION_GUARD]),
        CONF_VALIDATE_AFTER_LEARNING: bool(values[CONF_VALIDATE_AFTER_LEARNING]),
    }


async def async_save_options(
    hub: Any, values: Mapping[str, Any], *, expect: str
) -> bool:
    """Persist the Learning options through the one guarded write (SET-03, D-13).

    ``values`` carries the three booleans keyed by their option key
    (``share_entity_names``, ``truncation_guard``, ``validate_after_learning``).
    Saving values identical to the stored ones answers success but writes
    nothing and fires no listener (``async_update_entry`` returns False), so the
    section token is unchanged (SET-07).

    Saving options never starts a learning run, calls the LLM endpoint or spends
    tokens (SET-03): the only effect is the options write, and the update
    listener's own work.
    """

    def build(
        options_view: Mapping[str, Any], data_view: Mapping[str, Any]
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        return _options_merge(options_view, values), None

    return await _async_guarded_write(hub, SECTION_OPTIONS, expect, build)


async def async_save_min_edge_w(hub: Any, value: float) -> bool:
    """Persist the edge floor (W) in the config entry options.

    The option has no settings card of its own, so there is no section token to
    compare; the write is an admin-only, idempotent value update under the
    review lock. Returns the ``async_update_entry`` verdict (``False`` when the
    stored value already equals ``value`` and nothing was written).
    """
    async with review_actions._review_lock(hub):
        options_view = settings.options_view(hub.entry)
        try:
            current = float(options_view.get(CONF_MIN_EDGE_W, -1.0))
        except (TypeError, ValueError):
            current = -1.0
        if current == float(value):
            return False
        return hub.hass.config_entries.async_update_entry(
            hub.entry,
            options={**options_view, CONF_MIN_EDGE_W: float(value)},
        )


# ---------------------------------------------------------------------------
# The lifted learning validator (Plan 22-05; D-10, SET-03, T-22-14)
# ---------------------------------------------------------------------------
#
# These three functions are the learning rules the panel's cards share (Phase 22
# moved them out of the config flow's former learning step, so there is exactly
# one implementation): ``learning_errors`` holds the cross-field checks and
# their precedence, ``merge_learning`` the storage (int caps, float
# prices/limit, a blank price or limit pops its key), and ``learning_range_error``
# adds the server-side range/type/finiteness guard the panel needs, because a raw
# websocket client need not use a NumberSelector at all.


def learning_range_error(values: Mapping[str, Any]) -> tuple[str, str] | None:
    """The first numeric learning field outside its range, or ``None`` (T-22-14).

    Checked BEFORE any coercion, in a fixed key order (``LEARNING_LIMITS``'s own
    insertion order), and returns ``(field, "value_out_of_range")``:

    - a value whose type is ``bool`` raises ``TypeError`` — ``bool`` is an ``int``
      subclass, so the websocket schema's ``vol.Any(None, int, float)`` lets it
      through, and it must be refused as a malformed request
      (``invalid_request``), never coerced to 0 or 1;
    - a missing or ``None``/empty required cap counts as out of range (a cap is
      never silently stored as 0 or "unlimited"); a missing, ``None`` or empty
      price or limit is legal and means "unset";
    - a value that is not an ``int``/``float``, or is non-finite (``NaN``, ``inf``,
      ``-inf``), is out of range — ``math.isfinite`` is checked here so a ``NaN``
      can never reach ``int(nan)`` or ``entry.options`` (review L692@8bd6713e);
    - the bounds test is ``not (min <= value <= max)``, never ``value < min or
      value > max``: ``NaN`` compares ``False`` to both, so the negated-range form
      is the one that cannot be slipped through (review L430@8bd6713e).
    """
    for key, limit in LEARNING_LIMITS.items():
        if key not in values:
            continue
        value = values[key]
        if isinstance(value, bool):
            raise TypeError(f"{key} must be a number, not a boolean")
        if value is None or value == "":
            if key in _CAP_KEYS:
                return (key, "value_out_of_range")
            continue
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            return (key, "value_out_of_range")
        if not (limit["min"] <= value <= limit["max"]):
            return (key, "value_out_of_range")
    return None


def learning_errors(values: Mapping[str, Any]) -> dict[str, str]:
    """The cross-field learning errors, in their fixed order (D-10).

    Returns a ``{"base": code}`` mapping, so every caller answers the same way:
    a monthly cost limit without both token
    prices first (``cost_limit_needs_prices``), then a per-call maximum above the
    run's output cap (``max_tokens_above_run_cap``) only when no earlier error
    applies.
    """
    errors: dict[str, str] = {}
    cost_limit = values.get(CONF_MONTH_COST_LIMIT)
    price_in = values.get(CONF_PRICE_INPUT)
    price_out = values.get(CONF_PRICE_OUTPUT)
    has_cost_limit = cost_limit is not None and cost_limit != ""
    has_price_in = price_in is not None and price_in != ""
    has_price_out = price_out is not None and price_out != ""
    if has_cost_limit and (not has_price_in or not has_price_out):
        errors["base"] = "cost_limit_needs_prices"
    max_tokens = int(values[CONF_MAX_TOKENS])
    run_output = int(values[CONF_RUN_OUTPUT_TOKENS])
    if max_tokens > run_output and "base" not in errors:
        errors["base"] = "max_tokens_above_run_cap"
    return errors


def merge_learning(
    options: Mapping[str, Any], values: Mapping[str, Any]
) -> dict[str, Any]:
    """The live options with ``values`` applied, exactly as they are stored.

    Only the keys present in ``values`` are touched, so a section save writes its
    own keys and leaves every other option (a phase mapping, a share consent, a
    later section) exactly as stored. The coercions are: booleans
    through ``bool()``, caps through ``int()``, prices and the limit through
    ``float()`` with NO decimal rounding, and a blank (``None`` or empty) price or
    limit pops its key — but only when that key is present, so a section that does
    not carry the price keys cannot clear them by accident. Schedule values are
    written as the strings they are (the save path validates them first).
    """
    merged = dict(options)
    for key in _BOOL_KEYS:
        if key in values:
            merged[key] = bool(values[key])
    for key in _CAP_KEYS:
        if key in values:
            merged[key] = int(values[key])
    for key in _STRING_KEYS:
        if key in values:
            merged[key] = values[key]
    for key in _PRICE_KEYS:
        if key not in values:
            continue
        value = values[key]
        if value is None or value == "":
            merged.pop(key, None)
        else:
            merged[key] = float(value)
    return merged


async def async_save_budget(
    hub: Any, values: Mapping[str, Any], *, expect: str
) -> bool:
    """Persist the Token and cost limits through the one guarded write (SET-03).

    Order matters and is the reviewed contract: the numeric range/type/finiteness
    guard runs first (``learning_range_error``), then the cross-field rules
    (``learning_errors``), and only then the guarded write of ``merge_learning``
    over the eight budget keys — so a cost limit with a missing price answers
    ``cost_limit_needs_prices`` even when the per-call maximum is also above the
    run cap (review L141@8bd6713e).

    Refusals are :class:`SettingsRefusal` values carrying a closed-set code and the
    field the code belongs to; a boolean value raises ``TypeError``, which the
    command maps to ``invalid_request`` with a null field.
    """
    range_error = learning_range_error(values)
    if range_error is not None:
        raise SettingsRefusal(range_error[1], range_error[0])
    errors = learning_errors(values)
    if errors:
        code = errors["base"]
        raise SettingsRefusal(code, _LEARNING_ERROR_FIELDS.get(code))
    budget_values = {key: values[key] for key in LEARNING_LIMITS if key in values}

    def build(
        options_view: Mapping[str, Any], data_view: Mapping[str, Any]
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        return merge_learning(options_view, budget_values), None

    return await _async_guarded_write(hub, SECTION_BUDGET, expect, build)


async def async_save_schedule(
    hub: Any, values: Mapping[str, Any], *, expect: str
) -> bool:
    """Persist the Schedule through the one guarded write (SET-03, S75; TRAIN-07).

    The three fields are validated strictly: the mode must be one of ``SCHEDULE_MODES``, the weekday one of
    ``WEEKDAYS`` (exact, case-sensitive) and the time must parse through Home
    Assistant's own ``cv.time``, which accepts ``HH:MM`` and ``HH:MM:SS`` and
    rejects anything else — including a whitespace-only string and fractional
    seconds. The time is stored as ``HH:MM:SS`` (the shape the schedule tracker
    reads), so a value the panel sent as ``HH:MM`` becomes the canonical form. Any
    failure is :class:`SettingsRefusal` ``value_out_of_range`` on that field.

    The write goes through :func:`merge_learning` over the three schedule keys, so
    the update listener re-arms the schedule from the live options with no reload
    (D-07) — ``powerguesser/learning/state`` reports the new
    ``next_scheduled_run_ms`` as soon as the save returns.
    """
    schedule = values.get(CONF_SCHEDULE)
    if schedule not in SCHEDULE_MODES:
        raise SettingsRefusal("value_out_of_range", CONF_SCHEDULE)
    weekday = values.get(CONF_SCHEDULE_WEEKDAY)
    if weekday not in WEEKDAYS:
        raise SettingsRefusal("value_out_of_range", CONF_SCHEDULE_WEEKDAY)
    try:
        parsed = cv.time(values.get(CONF_SCHEDULE_TIME))
    except (vol.Invalid, TypeError, ValueError):
        raise SettingsRefusal("value_out_of_range", CONF_SCHEDULE_TIME) from None
    schedule_values = {
        CONF_SCHEDULE: schedule,
        CONF_SCHEDULE_WEEKDAY: weekday,
        CONF_SCHEDULE_TIME: (
            f"{parsed.hour:02d}:{parsed.minute:02d}:{parsed.second:02d}"
        ),
    }

    def build(
        options_view: Mapping[str, Any], data_view: Mapping[str, Any]
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        return merge_learning(options_view, schedule_values), None

    return await _async_guarded_write(hub, SECTION_SCHEDULE, expect, build)


# ---------------------------------------------------------------------------
# The lifted LLM endpoint logic (Plan 22-06; D-10, D-15, SET-01)
# ---------------------------------------------------------------------------
#
# These are the LLM endpoint rules the panel's card shares (Phase 22 moved them out
# of the config flow's former endpoint step, so there is exactly one
# implementation): ``resolve_llm_proposal`` holds the URL/model/key resolution (the
# same-origin key reuse included), ``llm_clear_data`` the silent clear of the
# four keys, ``llm_commit_data`` the one stored write and ``probe_error_code`` the
# error mapping. The stored data and the error codes are unchanged (D-10). The
# blank-URL decision stays in each caller, never inside
# ``resolve_llm_proposal`` (owner decision D-25).


class LlmProposal(NamedTuple):
    """The endpoint a probe will test: a normalised base URL, key and model."""

    base_url: str
    key: str
    model: str


def resolve_llm_proposal(
    data: Mapping[str, Any],
    raw_url: str,
    raw_model: Any,
    typed_key: Any,
    clear_key: bool,
) -> tuple[LlmProposal | None, str | None]:
    """Resolve the URL/model/key rules for a NON-BLANK base URL (D-10).

    Returns ``(proposal, None)`` on success or ``(None, code)`` where ``code`` is
    the error code (``invalid_url`` or ``model_required``). The order is
    fixed: an unparsable URL answers ``invalid_url`` before a blank model is
    checked (so only a valid URL can answer ``model_required``); the key is typed,
    else the stored key reused only for the same scheme, host and port unless
    ``clear_key`` asks to drop it, with any failure in the origin comparison giving
    an empty key. The blank-URL decision is deliberately NOT here — each caller
    owns it, because a blank URL with an endpoint stored clears it silently while
    ``invalid_url`` is refused with no endpoint stored (D-25).
    """
    try:
        base_url = normalise_base_url(str(raw_url))
    except ValueError:
        return None, "invalid_url"
    model = str(raw_model or "").strip()
    if not model:
        return None, "model_required"
    key = str(typed_key or "").strip()
    if not key and not clear_key:
        stored_url = data.get(CONF_LLM_BASE_URL)
        if stored_url:
            try:
                if endpoint_origin(base_url) == endpoint_origin(str(stored_url)):
                    key = str(data.get(CONF_LLM_API_KEY, "") or "")
            except Exception:
                key = ""
    return LlmProposal(base_url=base_url, key=key, model=model), None


def llm_clear_data(data: Mapping[str, Any]) -> dict[str, Any]:
    """The entry data with every LLM endpoint key dropped (D-10, D-25)."""
    return {key: value for key, value in data.items() if key not in LLM_KEYS}


def llm_commit_data(
    data: Mapping[str, Any], proposal: LlmProposal, profile: Mapping[str, Any]
) -> dict[str, Any]:
    """The entry data with the probed proposal stored (D-10, D-15).

    One write: the normalised base URL, the resolved key, the model and the probe
    profile. Every other data key is kept exactly as stored.
    """
    return {
        **data,
        CONF_LLM_BASE_URL: proposal.base_url,
        CONF_LLM_API_KEY: proposal.key,
        CONF_LLM_MODEL: proposal.model,
        CONF_LLM_PROBE: dict(profile),
    }


def probe_error_code(err: BaseException) -> str:
    """The probe-failure code for a raised error (D-10, D-15).

    401/403 -> ``invalid_auth``, an unreachable endpoint or an unexpected error ->
    ``cannot_connect`` and an endpoint that could not answer a rung ->
    ``model_unusable``. Anything else is ``cannot_connect``; the caller logs only
    ``type(err).__name__``, never the message (T-22-19).
    """
    if isinstance(err, LlmAuthError):
        return "invalid_auth"
    if isinstance(err, LlmUnusableModel):
        return "model_unusable"
    return "cannot_connect"


def _now_ms() -> int:
    """Epoch milliseconds of the current UTC instant (one clock read)."""
    return int(dt_util.utcnow().timestamp() * 1000)


class SettingsManager:
    """The single-flight LLM probe job and its section token (D-15, SET-01).

    The probe runs as exactly one background job owned by this manager: a save
    resolves the proposal and (under ``review_actions._review_lock``) compares the
    ``llm`` section token, refuses ``already_running`` while a job runs, marks the
    job ``running`` and starts ``entry.async_create_background_task``. The probe
    itself runs outside the lock; on success the job takes the lock again,
    re-checks the token (a changed section ends the job ``failed`` with code
    ``conflict``, writing nothing — D-25) and makes one ``async_update_entry``.
    The manager never touches ``review_actions._review_lock`` while awaiting the
    probe, so a live learning run is never blocked by a test. Unloading the entry
    cancels and awaits the task and resets the state to idle.
    """

    def __init__(self, hass: Any, entry: Any, hub: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.hub = hub
        self._task: asyncio.Task[None] | None = None
        self._status = "idle"
        self._code: str | None = None
        self._started_ms: int | None = None
        self._finished_ms: int | None = None

    def job_state(self) -> dict[str, Any]:
        """The job block of the read model: exactly four non-secret fields.

        ``status`` is ``idle`` | ``running`` | ``ok`` | ``failed``; ``code`` is the
        typed failure code or None; ``started_ms``/``finished_ms`` bound the last
        job. Nothing here carries the key, the URL or the model (T-22-19).
        """
        return {
            "status": self._status,
            "code": self._code,
            "started_ms": self._started_ms,
            "finished_ms": self._finished_ms,
        }

    async def async_save_llm(
        self, values: Mapping[str, Any], *, expect: str
    ) -> None:
        """Validate a "Save and test" and start the probe job (SET-01, D-15).

        A blank base URL is the one branch that is NOT ``resolve_llm_proposal``:
        with an endpoint stored it removes all four LLM keys in one guarded write
        and probes nothing ("Remove endpoint"); with no endpoint stored it refuses
        ``invalid_url`` on ``base_url`` (owner decision D-25). A non-blank URL goes
        through the lifted resolver, whose ``invalid_url``/``model_required``
        refusals land on ``base_url``/``model``. Only then does the job start, under
        the review lock, with the token compared and ``already_running`` refused.
        """
        raw_url = str(values.get("base_url") or "").strip()
        if not raw_url:
            if settings.data_value(self.entry, CONF_LLM_BASE_URL):
                await self._async_remove_endpoint(expect)
                return
            raise SettingsRefusal("invalid_url", "base_url")

        proposal, code = resolve_llm_proposal(
            settings.data_view(self.entry),
            raw_url,
            values.get("model"),
            values.get("token"),
            bool(values.get("clear_key", False)),
        )
        if proposal is None:
            # The field is the CARD's own field name (base_url / model), so the
            # panel's refusal lands on that input (S71, D-25).
            field = "base_url" if code == "invalid_url" else "model"
            raise SettingsRefusal(code or "invalid_request", field)

        async with review_actions._review_lock(self.hub):
            if settings.section_token(self.entry, SECTION_LLM) != expect:
                raise SettingsRefusal("conflict")
            if self._status == "running":
                raise SettingsRefusal("already_running")
            self._status = "running"
            self._code = None
            self._started_ms = _now_ms()
            self._finished_ms = None
            self._task = self.entry.async_create_background_task(
                self.hass,
                self._async_probe_job(proposal, expect),
                "powerguesser_settings_probe",
            )

    async def _async_remove_endpoint(self, expect: str) -> None:
        """One guarded write dropping the four LLM keys, probing nothing (D-25)."""

        def build(
            options_view: Mapping[str, Any], data_view: Mapping[str, Any]
        ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
            return None, llm_clear_data(data_view)

        await _async_guarded_write(self.hub, SECTION_LLM, expect, build)

    async def _async_probe_job(
        self, proposal: LlmProposal, expect: str
    ) -> None:
        """Run the probe, then commit under the lock or fail with a typed code.

        The probe (and its key) live only as the coroutine's arguments: never an
        attribute, the task name, a log argument or part of any answer (T-22-19).
        A failure sets the typed code and writes nothing. A success takes the lock
        and re-checks the section token: a section changed while the probe ran ends
        the job ``failed`` with ``conflict`` and writes nothing (D-25); otherwise it
        deletes the ``llm_auth`` Repairs issue and makes the one stored write.
        """
        try:
            profile = await LlmClient(
                self.hass, proposal.base_url, proposal.key
            ).async_probe(proposal.model)
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - every probe error maps to a code
            _LOGGER.debug("LLM probe job failed: %s", type(err).__name__)
            self._status = "failed"
            self._code = probe_error_code(err)
            self._finished_ms = _now_ms()
            return

        async with review_actions._review_lock(self.hub):
            if settings.section_token(self.entry, SECTION_LLM) != expect:
                self._status = "failed"
                self._code = "conflict"
                self._finished_ms = _now_ms()
                return
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_LLM_AUTH)
            new_data = llm_commit_data(
                settings.data_view(self.entry), proposal, profile
            )
            self.hass.config_entries.async_update_entry(self.entry, data=new_data)
            self._status = "ok"
            self._code = None
            self._finished_ms = _now_ms()

    async def async_wait_idle(self, timeout: float = 5.0) -> None:
        """Await the running job's task to completion, bounded (test helper).

        Home Assistant's ``async_block_till_done()`` does NOT await a task created
        with ``entry.async_create_background_task`` (homeassistant/config_entries.py),
        so a test waits through this instead. It shields the task and swallows a
        timeout, a cancellation or a raised error: production never calls it, so the
        probe flow does not depend on it (review L157@8bd6713e).
        """
        task = self._task
        if task is None:
            return
        try:
            await asyncio.wait_for(asyncio.shield(task), timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            pass
        except Exception:  # noqa: BLE001 - a raised probe error must not leak here
            pass

    async def async_unload(self) -> None:
        """Cancel the running probe, await it and reset the state to idle (D-15).

        An unload during a probe cancels the task, writes nothing and leaves no job
        running (T-22-22).
        """
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        self._status = "idle"
        self._code = None
        self._started_ms = None
        self._finished_ms = None


# ---------------------------------------------------------------------------
# The shared consent grant and the read-only preview (Plan 22-08; SET-06,
# D-01, D-16)
# ---------------------------------------------------------------------------
#
# The Repairs consent flow and the panel's LLM card both grant through
# :func:`async_grant_consent`: one implementation of the echo-bound rule, so the
# panel can never grant for an endpoint origin or a names setting other than the
# one it displayed (T-22-28). The grant is a panel write and therefore runs under
# the panel's one write lock: the echo check (the live base URL and names setting,
# read through ``settings``) and the consent write share exactly one hold of
# ``review_actions._review_lock``, so a concurrent panel save cannot slip an origin
# or a names change between the comparison and the write (T-22-49). The lock is
# released before the post-grant re-check or the refusal's prepare job is awaited,
# so the non-reentrant lock is never held across a job and nothing inside the hold
# takes it again.


async def async_grant_consent(
    hass: Any, entry: Any, *, endpoint: str, names: bool | None
) -> None:
    """Grant LLM learning consent for exactly the echoed origin and names flag.

    Reproduces the Repairs consent flow's confirm rules exactly (repairs.py): a
    missing entry or hub, no saved base URL, a different origin or a different
    names setting all refuse :class:`SettingsRefusal` ``endpoint_changed`` — and the
    refusal re-runs ``supervisor._async_check_consent(immediate=True)`` so the
    notice is prepared again for the settings that are actually stored. A ``names``
    value that is not a JSON boolean never matches, and a stored base URL that
    :func:`endpoint_origin` cannot parse is treated as an origin mismatch rather
    than raised into the caller as ``invalid_request``. On a match the consent
    record is written once (``supervisor.consent.async_grant``) and
    ``supervisor.async_settings_changed()`` follows outside the lock.
    """
    hub = getattr(entry, "runtime_data", None) if entry is not None else None
    supervisor = getattr(hub, "learning", None) if hub is not None else None
    if supervisor is None:
        raise SettingsRefusal("endpoint_changed")

    granted = False
    async with review_actions._review_lock(hub):
        base_url = settings.data_value(entry, CONF_LLM_BASE_URL)
        if base_url:
            names_flag = bool(settings.option(entry, CONF_SHARE_NAMES, False))
            try:
                current_endpoint: str | None = format_origin(
                    *endpoint_origin(str(base_url))
                )
            except (ValueError, TypeError):
                # A corrupted/unparsable stored URL is an origin mismatch, never an
                # invalid_request raised out of the command (review L500@8bd6713e).
                current_endpoint = None
            if (
                isinstance(names, bool)
                and current_endpoint is not None
                and current_endpoint == endpoint
                and names is names_flag
            ):
                await supervisor.consent.async_grant(str(base_url), names_flag)
                granted = True

    if granted:
        await supervisor.async_settings_changed()
        return
    await supervisor._async_check_consent(immediate=True)
    raise SettingsRefusal("endpoint_changed")


def consent_preview(
    hass: Any,
    entry: Any,
    *,
    base_url: str | None,
    share_names: bool | None,
) -> bool:
    """Whether a consent-coupled edit would ask for consent again (SET-06, D-16).

    Read-only, on the server's memory only: the given values (or the stored ones
    when a field is absent) are compared with the live consent record, and a blank
    or unparsable base URL answers ``False`` (a blank address removes the endpoint,
    which needs no new consent — the removal notice states what that also drops).
    No request is sent anywhere and no token is accepted; the answer carries the
    one boolean a card's "consent will be asked again" notice needs.
    """
    hub = getattr(entry, "runtime_data", None) if entry is not None else None
    supervisor = getattr(hub, "learning", None) if hub is not None else None
    if supervisor is None:
        return False
    url = base_url if base_url else settings.data_value(entry, CONF_LLM_BASE_URL)
    if not url:
        return False
    names = (
        share_names
        if isinstance(share_names, bool)
        else bool(settings.option(entry, CONF_SHARE_NAMES, False))
    )
    try:
        endpoint_origin(str(url))
    except (ValueError, TypeError):
        return False
    return not consent_valid(supervisor.consent.record, str(url), names)


# ---------------------------------------------------------------------------
# The lifted phase rules and the Phase power card (Plan 22-09; SET-04, D-10,
# D-14, D-24)
# ---------------------------------------------------------------------------
#
# The phase rules are shared by the panel's Phase power card (Phase 22 lifted them
# out of the config flow's former phase step): ``phase_mapping_errors`` holds the
# duplicate/self-reference/source checks and their precedence, ``phase_check`` the
# grid reading and the ``check_phase_sum`` call, and ``merge_phases`` the storage
# of the four phase keys. ``async_save_phases`` adds the owner decision D-24
# power-sensor rule (a typed id is not limited to a selector's choices), applied
# after the shared rules so a duplicate or a self-reference still wins.

# The three mapped phase option keys, in their field order.
PHASE_MAPPED_KEYS: tuple[str, ...] = (CONF_PHASE_L1, CONF_PHASE_L2, CONF_PHASE_L3)


def is_power_sensor(hass: Any, entity_id: Any) -> bool:
    """Whether an id names a power sensor whose ``device_class`` is power (D-24).

    The exact test that builds the choice list
    (:func:`panel_views.power_sensor_choices`) and the exact test a typed entity id
    is validated with on save, so the list and the save can never disagree: a
    syntactically valid entity id in the ``sensor`` domain whose current state
    carries the ``power`` device class. A missing, malformed, non-``sensor`` or
    non-power id is ``False``; this never reads the entity registry (a phase sensor
    need not be registered) and never raises.
    """
    if not isinstance(entity_id, str) or not valid_entity_id(entity_id):
        return False
    if not entity_id.startswith("sensor."):
        return False
    state = hass.states.get(entity_id)
    if state is None:
        return False
    return state.attributes.get("device_class") == "power"


def phase_mapping_errors(
    hass: Any, hub: Any, mapped: Mapping[str, str]
) -> dict[str, str]:
    """The phase mapping errors, in their fixed order (D-10).

    ``mapped`` is keyed by the option key (``phase_l1``/``phase_l2``/``phase_l3``)
    and holds only the non-empty values. Returns an ``errors`` dict: a
    duplicate value across fields under ``"base"`` (``duplicate_phase``), then a
    PowerGuesser-owned sensor or a ``sensor.powerguesser_`` id under its own key
    (``phase_self_reference``), then a value that is already a gross or metered
    source under its own key (``phase_is_source``) — but never overwriting a field
    that already carries the self-reference error. The
    precedence is fixed: ``"base"`` is set before the per-field codes and a
    field keeps the FIRST error it gets.
    """
    errors: dict[str, str] = {}
    values = list(mapped.values())
    if len(values) != len(set(values)):
        errors["base"] = "duplicate_phase"

    ent_reg = er.async_get(hass)
    for key, entity_id in mapped.items():
        reg_entry = ent_reg.async_get(entity_id)
        if (reg_entry and reg_entry.platform == DOMAIN) or entity_id.startswith(
            f"sensor.{DOMAIN}_"
        ):
            errors[key] = "phase_self_reference"

    gross_or_metered: set[str] = set()
    if hub is not None and getattr(hub, "model", None):
        gross_or_metered = set(hub.model.gross_entity_ids) | set(
            hub.model.metered_entity_ids
        )
    for key, entity_id in mapped.items():
        if entity_id in gross_or_metered and key not in errors:
            errors[key] = "phase_is_source"
    return errors


def phase_check(
    hass: Any, hub: Any, mapped: Mapping[str, str]
) -> tuple[PhaseSumResult, float | None, float | None]:
    """Run the phase-sum check, read-only (SET-04, S77).

    Returns ``(result, phase_w, grid_w)``: the ``PhaseSumResult`` of the check
    (grid power from the ``Role.GRID`` gross
    channels, the mapped phases' raw watt readings, ``engine.phases.check_phase_sum``),
    the sum of the non-``None`` phase readings (``None`` when none is numeric) and
    the grid reading (``None`` when it cannot be computed). Reads the state machine
    only: no registry write, no buffer write, no options write — a tab's check can
    never move a stored value or a section token (S77 "never writes").
    """
    grid_w: float | None = None
    if hub is not None and getattr(hub, "model", None):
        grid_channels = [
            ch for ch in hub.model.gross_channels if ch.role == Role.GRID
        ]
        if grid_channels:
            grid_states = {
                entity_id: parse_watts(hass.states.get(entity_id))
                for ch in grid_channels
                for entity_id in ch.entity_ids
            }
            ch_vals = [channel_value_w(ch, grid_states) for ch in grid_channels]
            if all(v is not None for v in ch_vals):
                grid_w = sum(v for v in ch_vals if v is not None)

    phase_values = [parse_watts(hass.states.get(eid)) for eid in mapped.values()]
    result = check_phase_sum(phase_values, grid_w)
    defined = [v for v in phase_values if v is not None]
    phase_w = sum(defined) if defined else None
    return result, phase_w, grid_w


def merge_phases(
    options: Mapping[str, Any], mapped: Mapping[str, str], invert: bool
) -> dict[str, Any]:
    """The live options with the four phase keys replaced by ``mapped`` (D-10).

    Every other option key is kept exactly as stored. The three phase ids and the
    invert key are dropped first and only the mapped ones added, so clearing all
    three removes ``phase_l1``/``phase_l2``/``phase_l3`` AND ``invert_phases`` in
    one write. ``invert_phases`` is stored as ``True`` only
    when ``invert`` is true AND at least one phase is mapped — the admin's explicit
    checkbox value is what is saved, and never a lone invert flag with no mapping
    (owner-confirmed A-5, UI-SPEC C4).
    """
    merged = {key: value for key, value in options.items() if key not in settings.PHASE_KEYS}
    merged.update(mapped)
    if invert and mapped:
        merged[CONF_INVERT_PHASES] = True
    return merged


async def async_save_phases(
    hub: Any, values: Mapping[str, Any], *, expect: str
) -> bool:
    """Persist the phase mapping through the one guarded write (SET-04, D-10, D-24).

    ``values`` carries the three phase ids under their option keys (``phase_l1``/
    ``phase_l2``/``phase_l3``; a blank or ``None`` value is unmapped) and the
    explicit invert flag under ``invert_phases``. The refusals keep the
    shared codes and precedence: :func:`phase_mapping_errors` is consulted
    first, and ``"base"`` (``duplicate_phase``, a card-level banner with a null
    field) is raised before the per-field codes, which are then walked in the fixed
    ``(phase_l1, phase_l2, phase_l3)`` order so a multi-error mapping is
    deterministic. Only then is the owner decision D-24 power-sensor rule applied:
    every id that DIFFERS from the stored value of its own key must pass
    :func:`is_power_sensor`, else ``not_power_sensor`` lands on that key — so a card
    whose stored sensor has vanished still saves, while a newly introduced
    non-power id (on the same key or a different one) is refused. Nothing is
    written on any refusal. An empty mapping clears all four phase keys in one write
    (D-10).
    """
    mapped = {
        key: str(values[key])
        for key in PHASE_MAPPED_KEYS
        if values.get(key)
    }

    errors = phase_mapping_errors(hub.hass, hub, mapped)
    if "base" in errors:
        raise SettingsRefusal(errors["base"], None)
    for key in PHASE_MAPPED_KEYS:
        if key in errors:
            raise SettingsRefusal(errors[key], key)

    entry = hub.entry
    for key in PHASE_MAPPED_KEYS:
        entity_id = mapped.get(key)
        if entity_id is None:
            continue
        if entity_id == settings.option(entry, key):
            continue
        if not is_power_sensor(hub.hass, entity_id):
            raise SettingsRefusal("not_power_sensor", key)

    invert = bool(values.get(CONF_INVERT_PHASES, False))

    def build(
        options_view: Mapping[str, Any], data_view: Mapping[str, Any]
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        return merge_phases(options_view, mapped, invert), None

    return await _async_guarded_write(hub, SECTION_PHASES, expect, build)


# ---------------------------------------------------------------------------
# The lifted plug-session logic and the Plug sessions card (Plan 22-10; SET-05,
# D-10, D-23, D-24, D-25)
# ---------------------------------------------------------------------------
#
# The plug-session rules are shared by the panel's session card (Phase 22 lifted
# them out of the config flow's former session step): ``session_plug_error`` holds
# the self-reference / source / in-session checks, ``parse_session_target`` the
# candidate_/device_ resolution and ``planned_end_utc`` the datetime
# normalisation (with the whitespace-only fix below). ``async_start_session`` adds
# one guarantee: the whole check-then-start runs inside
# ``review_actions._review_lock``, so two tabs cannot both start the same plug
# (RESEARCH P9, T-22-37). ``async_end_session`` is the panel's one end path.
#
# The panels' refusals use the CARD's own field names (plug / target / end), never
# an option key, so the card's refusal display and focus target agree with the
# server without a translation table (D-10, S78).


def planned_end_utc(raw: Any) -> tuple[str | None, bool]:
    """Normalise a planned end to an ISO 8601 UTC string and whether one was given.

    ``(None, False)`` for a blank or whitespace-only value (``"   "`` is treated
    exactly like ``""``, the HTML ``datetime-local`` empty string, so a
    whitespace-only planned end starts an open-ended session rather than refusing
    ``end_date_past`` — review L557@8bd6713e). Otherwise ``(iso, True)``: a naive
    string is read in the Home Assistant time zone through ``dt_util.as_utc``, and an unparsable value answers
    ``(None, True)`` so the caller can refuse ``end_date_past``.
    """
    if isinstance(raw, datetime):
        return dt_util.as_utc(raw).isoformat(), True
    text = str(raw or "").strip()
    if not text:
        return None, False
    parsed = dt_util.parse_datetime(text)
    if parsed is None:
        return None, True
    return dt_util.as_utc(parsed).isoformat(), True


def parse_session_target(hub: Any, value: str) -> tuple[str | None, str]:
    """Resolve a ``candidate_<sig>`` / ``device_<uuid>`` option to its target (D-10).

    Returns ``("candidate", sig_id)`` for a visible candidate and ``("device",
    uuid)`` for a confirmed device, else ``(None, "")`` when the target is gone
    (T-06-13).
    """
    learning = getattr(hub, "learning", None)
    devices = getattr(hub, "devices", None)
    if value.startswith("candidate_"):
        sig_id = value[len("candidate_") :]
        if learning is not None and any(
            c.get("signature_id") == sig_id for c in learning.visible_candidates()
        ):
            return ("candidate", sig_id)
        return (None, "")
    if value.startswith("device_"):
        device_uuid = value[len("device_") :]
        rec = devices.record(device_uuid) if devices is not None else None
        if rec is not None and rec.get("status") == "confirmed":
            return ("device", device_uuid)
        return (None, "")
    return (None, "")


async def session_plug_error(hass: Any, hub: Any, plug: str) -> str | None:
    """The D-10 plug validation, lifted unchanged (D-10).

    In this order: a PowerGuesser-owned sensor (``plug_self_reference``), a
    gross / referenced / phase / device-consumption source
    (``plug_is_source``), then a plug a running session already holds
    (``plug_in_session``). Returns the code, or ``None`` when the plug is usable.
    """
    ent_reg = er.async_get(hass)
    reg_entry = ent_reg.async_get(plug)
    if (reg_entry is not None and reg_entry.platform == DOMAIN) or plug.startswith(
        f"sensor.{DOMAIN}_"
    ):
        return "plug_self_reference"

    prefs = await async_get_prefs(hass)
    facts = collect_registry_facts(hass, prefs)
    entry = getattr(hub, "entry", None)
    phase_eids: set[str] = set()
    if entry is not None:
        for key in (CONF_PHASE_L1, CONF_PHASE_L2, CONF_PHASE_L3):
            value = settings.option(entry, key)
            if value:
                phase_eids.add(str(value))
    model = getattr(hub, "model", None)
    sources: set[str] = set()
    if model is not None:
        sources = set(model.gross_entity_ids) | set(model.referenced_entity_ids)
    sources |= phase_eids
    sources |= set(device_consumption_power_entities(prefs, facts))
    if plug in sources:
        return "plug_is_source"

    review = getattr(getattr(hub, "learning", None), "review", None)
    if review is not None and any(
        s.get("plug_entity_id") == plug
        for s in review.active_sessions(dt_util.utcnow())
    ):
        return "plug_in_session"
    return None


async def async_start_session(
    hub: Any, plug: str, target: str, end: Any
) -> None:
    """Validate and start one plug session under the review lock (SET-05, D-10).

    The whole check-then-start runs inside ``review_actions._review_lock`` (the
    panel's one write lock), so two tabs starting the same plug cannot both pass
    the in-session check and both append (RESEARCH P9, T-22-37). The checks run in
    the same order and raise :class:`SettingsRefusal` with the CARD's field name:
    the lifted plug error (self-reference, source, in-session) on ``"plug"``, then
    the D-24 power-sensor rule on ``"plug"`` (a value the panel's capped list cannot
    reach is still validated, so no power sensor is unreachable and a non-power
    entity id is refused), then ``target_gone`` on ``"target"``, then
    ``end_date_past`` on ``"end"`` when a planned end was given and does not parse
    or is not strictly after now. Nothing is written on a refusal. On success the
    review store appends and saves, and the hub rebuild is requested synchronously.
    The hold is limited to validate + start + the sync rebuild request: no read-model
    building and no unrelated work inside it (review L244@8bd6713e).
    """
    plug_text = str(plug or "")
    target_text = str(target or "")
    async with review_actions._review_lock(hub):
        plug_error = await session_plug_error(hub.hass, hub, plug_text)
        if plug_error is not None:
            raise SettingsRefusal(plug_error, "plug")
        if not is_power_sensor(hub.hass, plug_text):
            raise SettingsRefusal("not_power_sensor", "plug")
        target_kind, target_id = parse_session_target(hub, target_text)
        if target_kind is None:
            raise SettingsRefusal("target_gone", "target")
        planned_end, end_given = planned_end_utc(end)
        if end_given and (
            planned_end is None
            or dt_util.parse_datetime(planned_end) <= dt_util.utcnow()
        ):
            raise SettingsRefusal("end_date_past", "end")
        review = getattr(getattr(hub, "learning", None), "review", None)
        if review is None:
            raise SettingsRefusal("target_gone", "target")
        await review.async_start_session(
            plug_text, target_kind, target_id, planned_end_ts=planned_end
        )
        hub.async_request_rebuild()


async def async_end_session(hub: Any, session_id: str) -> None:
    """End one running session by hand under the review lock (SET-05, D-11, D-25).

    Inside ``review_actions._review_lock`` (the panel's one write lock): a session
    that is not currently active (unknown, or already ended) refuses
    :class:`SettingsRefusal` ``target_gone`` — the code for an
    unknown session (owner decision D-25) — and writes nothing; otherwise the
    review store closes the record with reason ``user`` and the hub rebuild is
    requested synchronously. No expect token: the check and the write share one
    hold, so a second end of the same session can never both pass (D-23).
    """
    session_text = str(session_id or "")
    review = getattr(getattr(hub, "learning", None), "review", None)
    async with review_actions._review_lock(hub):
        if review is None:
            raise SettingsRefusal("target_gone")
        actives = review.active_sessions(dt_util.utcnow())
        if not any(s.get("session_id") == session_text for s in actives):
            raise SettingsRefusal("target_gone")
        await review.async_end_session(session_text, SESSION_END_USER)
        hub.async_request_rebuild()


