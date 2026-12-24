"""Admin-gated websocket API and sidebar panel for PowerGuesser.

The single place every ``powerguesser/*`` websocket command is registered
(:func:`async_register_commands`), plus the panel registration/removal and the
content-hashed static bundle route. HA-bound and flat, like ``learning.py``.

References: PANEL-01, PANEL-06; D-01, D-02, D-03, D-04, D-05, D-09.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import datetime
import hashlib
import logging
from pathlib import Path
import sqlite3
import time
from typing import Any, NamedTuple

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import review_actions, settings, settings_actions
from .capture import CaptureResnapped
from .const import (
    CONF_INVERT_PHASES,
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
    DEFAULT_MIN_EDGE_W,
    DOMAIN,
    MAX_MIN_EDGE_W,
    MIN_MIN_EDGE_W,
    PANEL_URL_PATH,
)
from .engine.capture.constants import LIVE_MAX_OPEN_S, TRACE_PAD_S
from .engine.learning.evidence import EVIDENCE_VERSION
from .engine.learning.identity import similar_dismissed
from .engine.learning.prompts import CATEGORIES
from .engine.learning.resemblance import (
    HINT_MIN_RUNS,
    HintDevice,
    resembling_device,
    state_pairs,
)
from .engine.reader import gross_bounds, open_readonly
from .engine.trace import (
    RESIDUAL_BUCKETS,
    TILE_BUCKETS,
    TRACE_BUCKETS,
    align_stats,
    read_residual,
    read_run,
    read_trace,
    run_window,
)
from .panel_views import (
    MAX_LIST_ROWS,
    NAME_SEND_MAX,
    OCCURRENCES_SENT,
    PLACEHOLDER_NAMES,
    _finite_or_none,
    _plain_name,
    _safe_name,
    _share,
    candidate_display_name,
    capture_targets,
    capture_view,
    compare_diff,
    compare_side,
    device_detail,
    device_row,
    evidence_payload,
    learning_history_view,
    learning_settings_view,
    learning_state_view,
    llm_settings_view,
    phases_settings_view,
    preview_view,
    report_view,
    sessions_view,
)

_LOGGER = logging.getLogger(__name__)

API_VERSION = 1

WEBCOMPONENT = "powerguesser-panel"
SIDEBAR_TITLE = "PowerGuesser"
SIDEBAR_ICON = "mdi:home-lightning-bolt-outline"
STATIC_URL = "/powerguesser_static/powerguesser-panel.js"
BUNDLE_PATH = Path(__file__).parent / "panel" / "powerguesser-panel.js"
HASH_LEN = 12

# The list cap (RESEARCH A2) lives in ``panel_views`` (imported above) because
# panel_api imports panel_views at module level and the merge-candidate builder
# shares it (review L453@3fab1ca). ``panel_api.MAX_LIST_ROWS`` stays valid through
# the import, and ``ws_review_list`` cuts to it before building any row.
# The signature_id length bound (T-10-16), used by the SIG schema below.
ID_MAX = 128

# The signature_id schema bound (T-10-16).
SIG = vol.All(str, vol.Length(min=1, max=ID_MAX))
# The expect token schema: exactly review_actions.TOKEN_LEN hex characters. The
# length is read from review_actions, the single source of the token length, so a
# changed token length cannot leave this schema behind (review L182@bb5ab4c).
EXPECT = vol.All(str, vol.Length(min=review_actions.TOKEN_LEN, max=review_actions.TOKEN_LEN))
# The proposal stale-guard field (PROP-01, D-03): the proposal's ``proposed_at``
# ISO string, bounded. It is a free string, not a token: the panel sends back the
# exact value it read, and review_actions compares it to the stored proposal.
PROPOSED_AT = vol.All(str, vol.Length(min=1, max=64))
# The merge source list (T-10-30): each entry carries the source's signature id
# and its expect token, both bounded by the same SIG/EXPECT pieces the target uses
# (so a source token can never be longer or shorter than review_actions.TOKEN_LEN).
# At least one and at most 50 sources; an empty list is refused as invalid_format
# before any action runs (the plan's must_have). Extra keys on an entry are
# refused by the dict schema.
SOURCES = vol.All(
    [{vol.Required("signature_id"): SIG, vol.Required("expect"): EXPECT}],
    vol.Length(min=1, max=50),
)
# A raw name over this many code points is refused as InvalidName before any
# action runs (T-10-22). A schema length would answer HA's untyped invalid_format
# instead, so the bound lives in _raw_name, not in the schema; normalise_name
# stays the authoritative name rule and the panel has no copy of it.
NAME_RAW_MAX = 256

# The trace request bounds (T-11-03): at most 8 starts per request, each a
# non-negative millisecond epoch no later than 2100-01-01.
TRACE_START_MAX_MS = 4_102_444_800_000
TRACE_STARTS = vol.All(
    [vol.All(int, vol.Range(min=0, max=TRACE_START_MAX_MS))],
    vol.Length(min=1, max=8),
)
# The dismissal request's run start (DISM-01, D-07): a non-negative millisecond
# epoch no later than 2100-01-01, the same bound the trace starts use.
OCCURRENCE_START = vol.All(int, vol.Range(min=0, max=TRACE_START_MAX_MS))
# A tombstone id: the DismissalStore's uuid4().hex, bounded like every other id.
TOMBSTONE_ID = vol.All(str, vol.Length(min=1, max=64))
# A traces target: a candidate signature id or a confirmed device uuid (D-11).
TARGET = vol.Schema(
    {
        vol.Required("kind"): vol.In(("candidate", "device")),
        vol.Required("id"): SIG,
    },
    extra=vol.PREVENT_EXTRA,
)

# The residual chart's closed range set (D-07, T-11-24): 1 h, 6 h, 24 h and 7 d.
# A value outside it is refused by the schema (invalid_format) before any read.
RESIDUAL_RANGES = (3600, 21600, 86400, 604800)
RESIDUAL_RANGE = vol.In(RESIDUAL_RANGES)
# The buffer retention window: nothing earlier than now - this is ever read
# (T-11-25). Mirrors engine.buffer.RETENTION_DAYS (90).
RETENTION_MS = 90 * 86_400_000

# The closed set of capture refusal codes the panel can name (PANEL-04, T-11-19).
# The manager raises ``ServiceValidationError`` with ``translation_key``
# ``"capture_<code>"``; only a code in this set is forwarded, and the refusal
# carries numeric placeholders only (min_seconds, max_hours), never a target name,
# a buffer bound or the exception text.
CAPTURE_CODES = frozenset(
    {
        "invalid_name",
        "invalid_window",
        "future_end",
        "window_too_long",
        "too_short_for_rate",
        "interval_too_coarse",
        "outside_buffer",
        "across_gap",
        "ambiguous_local_time",
        "nonexistent_local_time",
        "already_open",
        "not_open",
        "not_found",
        "target_unknown",
        "target_ambiguous",
        "busy",
        "store_full",
        "label_required",
    }
)
# The capture target kinds the S6 select sends (owner Q6): new_device carries the
# typed name as its target; candidate/device carry the id (the stored label).
CAPTURE_TARGET = vol.In(("new_device", "candidate", "device"))
# The numeric refusal placeholders that may leave the server (T-11-19).
_CAPTURE_DETAIL_KEYS = ("min_seconds", "max_hours")

# Phase 15 (Plan 15-01): the closed set of back-fill refusal codes a preview or
# write can name. The manager raises ServiceValidationError with translation_key
# "backfill_<code>"; only a code in this set is forwarded. A stale token, a moved
# first live hour or an expired cache is the separate BackfillConflict, mapped to
# "conflict". Messages are fixed text, never str(exception) (T-10-24).
BACKFILL_CODES = frozenset(
    {
        "busy",
        "not_confirmed",
        "model_unavailable",
        "entity_missing",
        "not_recorded",
        "no_live_history",
        "already_covered",
        "acknowledge_required",
        "preview_required",
        "nothing_to_write",
        "unit_unsupported",
        "verify_failed",
        "worker_failed",
        "invalid_request",
    }
)

# Phase 16 (Plan 16-01): the closed set of share refusal codes a build can name.
# The manager raises ServiceValidationError with translation_key "share_<code>";
# only a code in this set is forwarded (a foreign key, such as the supervisor's
# own "already_running", answers invalid_request). too_large and build_failed are
# job states, not exceptions, but stay in the set so the panel's code list is one
# closed vocabulary. Messages are fixed text, never str(exception) (T-10-24).
SHARE_CODES = frozenset(
    {
        "already_running",
        "empty_profile",
        "too_large",
        "build_failed",
        "invalid_request",
        # Phase 17 (Plan 17-01): the upload consent and Upload now refusals.
        "consent_required",
        "upload_busy",
        "stale_build",
        "consent_mismatch",
    }
)

# Phase 20 (Plan 20-01, D-10): the closed set of learning refusal codes the panel's
# Training tab can name. The shared gate (`async_request_run`) raises a
# ``ServiceValidationError`` whose ``translation_key`` IS one of these words
# (``already_running``, ``no_endpoint``, ``no_consent``, ``insufficient_data``; the
# month-cap pre-flight adds ``cap_reached`` in 20-02); any other key answers
# ``invalid_request``. Only an integer ``days_remaining`` is ever forwarded (T-20-04),
# and messages are fixed text, never ``str(exception)``. The vocabulary is a costly
# panel/API contract Phase 22 retargets without changing (D-10). Quick 261221-pbe
# (GitHub #4a) adds ``interval_assumed``, raised by the shared gate while the
# effective sample interval is assumed; it carries no details.
LEARN_CODES = frozenset(
    {
        "no_endpoint",
        "no_consent",
        "insufficient_data",
        "interval_assumed",
        "already_running",
        "cap_reached",
        "invalid_request",
    }
)

# Phase 22 (Plan 22-04/22-05, D-08): the closed set of settings refusal codes a
# settings command can name. It starts with the two codes the shared write path
# itself can raise and gains each section's own codes here as the cards land
# (Plan 22-05 adds the three Token and cost limits codes); the matching
# ``KNOWN_SETTINGS_CODES`` in ``frontend/src/lib/api.ts`` is pinned equal by a test.
# Fixed codes only, never ``str(exception)``; a code outside the set answers
# ``invalid_request`` so an unexpected refusal can never name a code the panel
# does not know.
SETTINGS_CODES = frozenset(
    {
        "conflict",
        "invalid_request",
        # Plan 22-05 (S74): the Token and cost limits card's refusals.
        "value_out_of_range",
        "cost_limit_needs_prices",
        "max_tokens_above_run_cap",
        # Plan 22-06 (S72): the LLM endpoint card's typed refusals and job codes.
        # ``invalid_url``/``model_required`` are the immediate save refusals;
        # ``invalid_auth``/``cannot_connect``/``model_unusable`` the probe job's
        # failure codes; ``already_running`` a second save while a job runs.
        "invalid_url",
        "model_required",
        "invalid_auth",
        "cannot_connect",
        "model_unusable",
        "already_running",
        # Plan 22-08 (S73): the consent grant's one refusal — the saved endpoint
        # origin or names setting no longer matches what the admin was shown.
        "endpoint_changed",
        # Plan 22-09 (S77): the Phase power card's lifted flow codes and its
        # D-24 power-sensor rule for a typed entity id.
        "duplicate_phase",
        "phase_self_reference",
        "phase_is_source",
        "not_power_sensor",
        # Plan 22-10 (S78): the Plug sessions card's lifted flow codes. The plug
        # codes and ``not_power_sensor`` (above) land on the plug control,
        # ``target_gone`` on the target select and ``end_date_past`` on the end
        # input; an end of an unknown or already ended session also answers
        # ``target_gone`` (owner decision D-25).
        "plug_self_reference",
        "plug_is_source",
        "plug_in_session",
        "target_gone",
        "end_date_past",
    }
)

# The LLM endpoint save's three string fields (S72, plan 22-06). The bounds are
# the T-22-17 DoS guard: a URL up to 2048, a model id up to 256 and the key (the
# wire field is named ``token`` so Home Assistant's websocket debug log redacts
# it, D-09) up to 4096. The field is named exactly ``token`` (T-22-19).
LLM_BASE_URL = vol.All(str, vol.Length(min=0, max=2048))
LLM_MODEL_FIELD = vol.All(str, vol.Length(min=0, max=256))
LLM_TOKEN_FIELD = vol.All(str, vol.Length(min=0, max=4096))

# The consent grant's echoed endpoint (plan 22-08, S73): the exact
# ``scheme://host:port`` string the block displayed, bounded as a DoS guard. The
# names flag is a strict JSON boolean (``vol.Required(...): bool``), never
# ``cv.boolean``: a string ``"true"`` must be refused by the schema, not coerced.
CONSENT_ENDPOINT_FIELD = vol.All(str, vol.Length(min=0, max=300))
# The read-only consent preview's optional base URL (a draft, so it may be long).
CONSENT_PREVIEW_URL_FIELD = vol.All(str, vol.Length(min=0, max=2048))

# The Phase power card's three id fields (S77, plan 22-09; D-24): each accepts
# ``null`` (a blank select means "Not mapped") or a bounded string. The 255 bound
# is the T-22-46 DoS guard; the VALUE rules (the lifted phase rules, then the
# power-sensor rule) belong to the save, never to the schema.
PHASE_ID_FIELD = vol.Any(None, vol.All(str, vol.Length(min=0, max=255)))

# The Plug sessions card's fields (S78, plan 22-10). The bounds are the T-22-40
# DoS guard; the VALUE rules (the lifted flow codes, then D-24's power-sensor rule
# for a typed plug) belong to the save, never to the schema. ``end`` accepts
# ``null`` (no planned end) or a bounded naive/ISO string the save reads in the
# Home Assistant time zone.
SESSION_PLUG_FIELD = vol.All(str, vol.Length(min=0, max=255))
SESSION_TARGET_FIELD = vol.All(str, vol.Length(min=0, max=300))
SESSION_END_FIELD = vol.Any(None, vol.All(str, vol.Length(min=0, max=64)))
SESSION_ID_FIELD = vol.All(str, vol.Length(min=0, max=64))


# The Token and cost limits card's eight numeric fields (S74, Plan 22-05). Each
# is ``vol.Any(None, int, float)``: a blank optional price or limit arrives as
# ``null`` and means "unset", while a boolean slips through voluptuous (``bool``
# is an ``int`` subclass) and is refused by the range guard as ``invalid_request``.
_BUDGET_NUMBER = vol.Any(None, int, float)
_BUDGET_FIELDS: dict[Any, Any] = {
    vol.Required(key): _BUDGET_NUMBER
    for key in (
        CONF_MAX_TOKENS,
        CONF_RUN_INPUT_TOKENS,
        CONF_RUN_OUTPUT_TOKENS,
        CONF_MONTH_INPUT_TOKENS,
        CONF_MONTH_OUTPUT_TOKENS,
        CONF_PRICE_INPUT,
        CONF_PRICE_OUTPUT,
        CONF_MONTH_COST_LIMIT,
    )
}


def _iso_time(value: Any) -> str:
    """A bounded ISO-8601 time string for the capture start/end fields (T-11-30).

    The schema is the only shape judge: at most 40 characters, parseable by
    ``datetime.fromisoformat`` and with a year in 2000..2100, else ``vol.Invalid``
    (which HA answers as ``invalid_format``). ``resolve_window`` remains the only
    judge of whether the window is *usable*; this only bounds what reaches it.
    """
    if not isinstance(value, str) or len(value) > 40:
        raise vol.Invalid("invalid time")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as err:
        raise vol.Invalid("invalid time") from err
    if not 2000 <= parsed.year <= 2100:
        raise vol.Invalid("invalid time")
    return value


ISO_TIME = _iso_time
# An expected rise/fall millisecond epoch from a preview, or null (verdict none).
EXPECT_MS = vol.Any(
    None, vol.All(int, vol.Range(min=0, max=TRACE_START_MAX_MS))
)
# The merge/undo stale-guard field (Plan 14-01/14-04): the target's active
# version. A strict integer in the file's style (no vol.Coerce), so a float or a
# string is refused; reused by Plan 14-04's undo command.
EXPECT_V = vol.All(int, vol.Range(min=0, max=1_000_000))


DATA_STATIC: HassKey[bool] = HassKey("powerguesser_static_registered")
DATA_BUNDLE_HASH: HassKey[str] = HassKey("powerguesser_bundle_hash")


def admin_command(schema: dict) -> Callable:
    """Return a decorator making a handler an admin-only websocket command (D-05).

    The decorator order (``websocket_command`` outermost, then ``require_admin``,
    then ``async_response``) is the one HA core itself uses for
    ``frontend/update_panel``. ``require_admin`` raises ``Unauthorized`` before
    ``async_response`` schedules anything.
    """

    def decorate(func: Callable) -> Callable:
        return websocket_api.websocket_command(schema)(
            websocket_api.require_admin(websocket_api.async_response(func))
        )

    return decorate


def bundle_hash(path: Path = BUNDLE_PATH) -> str:
    """Return the first HASH_LEN hex chars of sha256 over the bundle bytes.

    Blocking: only ever called through ``hass.async_add_executor_job`` (never on
    the event loop).
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()[:HASH_LEN]


def loaded_hub(hass: HomeAssistant) -> Any | None:
    """Return the runtime_data of the first loaded entry, else None."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        return None
    return entries[0].runtime_data


def _raw_name(value: Any) -> str:
    """The caller's name exactly as sent, or ``InvalidName`` above ``NAME_RAW_MAX`` (T-10-22).

    No trimming and no normalising here: the server's ``normalise_name`` is the
    only judge of a name, and the panel sends the name exactly as typed. An
    over-long paste is refused like every other bad name, so the answer is the
    typed ``name_invalid`` (a schema length limit would answer HA's untyped
    ``invalid_format`` instead).
    """
    text = value if isinstance(value, str) else ""
    if len(text) > NAME_RAW_MAX:
        raise review_actions.InvalidName(
            f"Name is longer than {NAME_RAW_MAX} characters"
        )
    return text


async def _run_action(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[None]],
) -> None:
    """Resolve the loaded hub, run one guarded action and map its typed errors (D-08, D-10).

    Error mapping, in this order: ``InvalidName`` -> ``name_invalid``;
    ``PreviewNeedsRuns`` -> ``preview_needs_runs``; ``CandidateGone``,
    ``StaleCandidate`` and ``InvalidSource`` -> ``conflict``; any other
    ``ValueError`` -> ``invalid_request``; no loaded entry -> ``not_loaded``.
    Messages are fixed short English texts, never ``str(exception)`` (T-10-24).

    ``preview_needs_runs`` carries no data because the panel already holds the
    row's gate ``{n, required}``. That gate cannot be stale: ``n_examples`` is
    hashed into the candidate token and the token is compared before the gate, so
    a changed example count answers ``conflict`` first (review L186@bb5ab4c).
    The ``ValueError`` branch also catches the documented latent ``ValueError``
    of ``async_merge_candidate`` (plan 10-08 routes it here), which must not
    become ``unknown_error``.
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        await action(hub)
    except review_actions.InvalidName:
        connection.send_error(msg["id"], "name_invalid", "Invalid name")
    except review_actions.PreviewNeedsRuns:
        connection.send_error(
            msg["id"], "preview_needs_runs", "Confirm anyway is required"
        )
    except (
        review_actions.CandidateGone,
        review_actions.StaleCandidate,
        review_actions.InvalidSource,
        review_actions.OccurrenceGone,
    ):
        connection.send_error(
            msg["id"], "conflict", "Candidate changed or is no longer available"
        )
    except review_actions.MergeUnsupported:
        connection.send_error(
            msg["id"], "program_unsupported", "This device cannot be merged"
        )
    except review_actions.ProposalStale:
        connection.send_error(
            msg["id"], "conflict", "Proposal changed or is no longer available"
        )
    except review_actions.MergeUndoBlocked:
        connection.send_error(
            msg["id"], "merge_undo_blocked", review_actions.MERGE_UNDO_BLOCKED_TEXT
        )
    except ValueError:
        connection.send_error(msg["id"], "invalid_request", "Invalid request")
    else:
        connection.send_result(msg["id"], None)


async def _run_payload_action(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[Mapping[str, Any]]],
) -> None:
    """Resolve the loaded hub, run one payload-returning action and map typed errors.

    The payload-returning twin of :func:`_run_action` (DISM-01): the action
    returns a Mapping that becomes the result. ``OccurrenceGone`` and
    ``CandidateGone`` map to ``conflict`` ("Run changed or is no longer
    available"); any other ``ValueError`` to ``invalid_request``; no loaded entry
    to ``not_loaded``. Messages are fixed short English texts, never
    ``str(exception)`` (T-10-24).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        payload = await action(hub)
    except (review_actions.OccurrenceGone, review_actions.CandidateGone):
        connection.send_error(
            msg["id"], "conflict", "Run changed or is no longer available"
        )
    except review_actions.PlugConfirmRequired:
        connection.send_error(
            msg["id"], "plug_confirm_required", "Confirmation is required for this run"
        )
    except ValueError:
        connection.send_error(msg["id"], "invalid_request", "Invalid request")
    else:
        connection.send_result(msg["id"], dict(payload))


def _capture_refusal_details(err: ServiceValidationError) -> dict[str, int]:
    """The numeric refusal placeholders (min_seconds, max_hours) as ints (T-11-19).

    Only these two names are ever read from the exception's placeholders; a
    target name, a buffer bound or the exception text never leaves the server.
    A value that is not an int is dropped rather than coerced.
    """
    placeholders = getattr(err, "translation_placeholders", None) or {}
    out: dict[str, int] = {}
    for name in _CAPTURE_DETAIL_KEYS:
        value = placeholders.get(name)
        if value is None:
            continue
        try:
            out[name] = int(value)
        except (TypeError, ValueError):
            continue
    return out


def _capture_code(err: ServiceValidationError) -> str:
    """Map a capture ``ServiceValidationError`` to a closed-set code (T-11-19).

    The manager raises ``translation_key`` ``"capture_<code>"``; a key outside
    ``CAPTURE_CODES`` (or a missing one) becomes ``invalid_request`` so an
    unexpected refusal can never name a code the panel does not know.
    """
    key = getattr(err, "translation_key", None) or ""
    code = key[len("capture_") :] if key.startswith("capture_") else ""
    return code if code in CAPTURE_CODES else "invalid_request"


async def _run_capture(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[Mapping[str, Any] | None]],
) -> None:
    """Run one capture action and answer ``{ok, ...}`` or ``{ok: false, refused}``.

    A typed ``ServiceValidationError`` becomes a refusal carrying a closed-set
    ``code`` and numeric ``details`` only (T-11-19); any other ``ValueError`` is
    ``invalid_request``; no loaded entry is ``not_loaded``. Success merges the
    action's own mapping (e.g. ``{capture_id, state}``) beside ``ok: true``.
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        result = await action(hub)
    except ServiceValidationError as err:
        connection.send_result(
            msg["id"],
            {
                "ok": False,
                "refused": {
                    "code": _capture_code(err),
                    "details": _capture_refusal_details(err),
                },
            },
        )
    except (ValueError, KeyError, TypeError):
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": "invalid_request", "details": {}}},
        )
    else:
        payload = dict(result) if isinstance(result, Mapping) else {}
        connection.send_result(msg["id"], {"ok": True, **payload})


def _backfill_code(err: ServiceValidationError) -> str:
    """Map a back-fill ``ServiceValidationError`` to a closed-set code.

    The manager raises ``translation_key`` ``"backfill_<code>"``; a key outside
    ``BACKFILL_CODES`` (or a missing one) becomes ``invalid_request`` so an
    unexpected refusal can never name a code the panel does not know.
    """
    key = getattr(err, "translation_key", None) or ""
    code = key[len("backfill_") :] if key.startswith("backfill_") else ""
    return code if code in BACKFILL_CODES else "invalid_request"


async def _run_backfill(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[Mapping[str, Any] | None]],
) -> None:
    """Run one back-fill action and answer ``{ok, ...}`` or ``{ok: false, refused}``.

    A typed ``ServiceValidationError`` becomes a refusal carrying a closed-set
    ``code`` (empty ``details``); a ``BackfillConflict`` becomes ``conflict`` via
    ``send_error`` with a fixed message (never ``str(exception)``, T-10-24); any
    other ``ValueError``/``KeyError``/``TypeError`` is ``invalid_request``; no
    loaded entry is ``not_loaded``. Success merges the action's own mapping beside
    ``ok: true``.
    """
    from .backfill import BackfillConflict

    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        result = await action(hub)
    except BackfillConflict:
        connection.send_error(
            msg["id"], "conflict", "Back-fill changed or is no longer available"
        )
    except ServiceValidationError as err:
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": _backfill_code(err), "details": {}}},
        )
    except (ValueError, KeyError, TypeError):
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": "invalid_request", "details": {}}},
        )
    else:
        payload = dict(result) if isinstance(result, Mapping) else {}
        connection.send_result(msg["id"], {"ok": True, **payload})


def _share_code(err: ServiceValidationError) -> str:
    """Map a share ``ServiceValidationError`` to a closed-set code.

    A translation key that is not ``share_<member of SHARE_CODES>`` (or a missing
    one) becomes ``invalid_request``, so an unexpected refusal can never name a
    code the panel does not know.
    """
    key = getattr(err, "translation_key", None) or ""
    code = key[len("share_") :] if key.startswith("share_") else ""
    return code if code in SHARE_CODES else "invalid_request"


async def _run_share(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[Mapping[str, Any] | None]],
) -> None:
    """Run one share action and answer ``{ok, ...}`` or ``{ok: false, refused}``.

    The same shape as :func:`_run_backfill`: a typed ``ServiceValidationError``
    becomes a refusal carrying a closed-set code (empty ``details``); any other
    ``ValueError``/``KeyError``/``TypeError`` is ``invalid_request``; no loaded
    entry is ``not_loaded``. Success merges the action's own mapping beside
    ``ok: true``.
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        result = await action(hub)
    except ServiceValidationError as err:
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": _share_code(err), "details": {}}},
        )
    except (ValueError, KeyError, TypeError):
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": "invalid_request", "details": {}}},
        )
    else:
        payload = dict(result) if isinstance(result, Mapping) else {}
        connection.send_result(msg["id"], {"ok": True, **payload})


def _learn_code(err: ServiceValidationError) -> str:
    """Map a learning ``ServiceValidationError`` to a closed-set code (D-10).

    The shared gate raises the ``translation_key`` AS the code; a key outside
    ``LEARN_CODES`` (or a missing one, which coerces to ``invalid_request``) answers
    ``invalid_request``, so an unexpected refusal can never name a code the panel
    does not know. Fixed text only, never ``str(exception)`` (T-20-04).
    """
    key = getattr(err, "translation_key", None) or ""
    return key if key in LEARN_CODES else "invalid_request"


def _learn_details(err: ServiceValidationError) -> dict[str, int]:
    """The one numeric refusal placeholder an insufficient_data refusal may name.

    Only an integer ``days_remaining`` leaves the server, read through ``int()`` in a
    try/except like :func:`_capture_refusal_details`: a non-numeric value (``"abc"``)
    or a missing one is dropped rather than coerced (T-20-04).
    """
    placeholders = getattr(err, "translation_placeholders", None) or {}
    value = placeholders.get("days_remaining")
    if value is None:
        return {}
    try:
        return {"days_remaining": int(value)}
    except (TypeError, ValueError):
        return {}


async def _run_learning(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[Mapping[str, Any] | None]],
) -> None:
    """Run one learning action and answer ``{ok, ...}`` or ``{ok: false, refused}``.

    The same shape as :func:`_run_backfill`: a typed ``ServiceValidationError``
    becomes a refusal carrying a closed-set ``code`` and integer ``details`` only; any
    other ``ValueError``/``KeyError``/``TypeError`` is ``invalid_request``; no loaded
    entry is ``not_loaded``. Success merges the action's own mapping beside
    ``ok: true``. Never ``str(exception)`` (T-20-04).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        result = await action(hub)
    except ServiceValidationError as err:
        connection.send_result(
            msg["id"],
            {
                "ok": False,
                "refused": {"code": _learn_code(err), "details": _learn_details(err)},
            },
        )
    except (ValueError, KeyError, TypeError):
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": "invalid_request", "details": {}}},
        )
    else:
        payload = dict(result) if isinstance(result, Mapping) else {}
        connection.send_result(msg["id"], {"ok": True, **payload})


def _settings_refused(code: str, field: str | None) -> dict[str, Any]:
    """The closed-vocabulary settings refusal answer (D-08).

    Only a code in ``SETTINGS_CODES`` is forwarded; anything else answers
    ``invalid_request``, so a code the panel cannot localise is never shown. The
    ``field`` is an option key from the closed field set, or ``None`` for a
    card-level refusal; a non-string (or empty) value is dropped rather than
    echoed.
    """
    safe_code = code if code in SETTINGS_CODES else "invalid_request"
    safe_field = field if isinstance(field, str) and field else None
    return {"ok": False, "refused": {"code": safe_code, "field": safe_field}}


async def _run_settings(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[Any], Awaitable[Mapping[str, Any] | None]],
) -> None:
    """Run one settings action and answer ``{ok, state}`` or ``{ok: false, refused}``.

    The same shape as :func:`_run_learning` with the settings refusal vocabulary:
    a :class:`settings_actions.SettingsRefusal` becomes ``{ok: false, refused:
    {code, field}}``, any other ``ValueError``/``KeyError``/``TypeError`` is
    ``invalid_request`` with a null field, and no loaded entry is
    ``not_loaded``. Success merges the action's own mapping beside ``ok: true``.
    Never ``str(exception)`` (T-10-24).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        result = await action(hub)
    except settings_actions.SettingsRefusal as err:
        connection.send_result(msg["id"], _settings_refused(err.code, err.field))
    except (ValueError, KeyError, TypeError):
        connection.send_result(msg["id"], _settings_refused("invalid_request", None))
    else:
        payload = dict(result) if isinstance(result, Mapping) else {}
        connection.send_result(msg["id"], {"ok": True, **payload})


def _target_payload(target: Any) -> dict[str, Any] | None:
    """A capture open-state target as ``{kind, id, name|null}`` (S7)."""
    if not isinstance(target, Mapping):
        return None
    return {
        "kind": str(target.get("kind") or ""),
        "id": str(target.get("id") or ""),
        "name": _safe_name(target.get("name")),
    }


# The sentinel that tells candidate_row to build the hint pool itself (the
# single-row review/candidate path); the list path threads one pool per request.
_POOL_UNSET: Any = object()


class HintPool(NamedTuple):
    """The request's hint input: the confirmed devices and the linked signatures."""

    devices: tuple[HintDevice, ...]
    linked: frozenset[str]


def hint_pool(hub: Any) -> HintPool:
    """Build the hint pool once per request (D-06).

    Confirmed, switched, merge-free devices with a usable active artefact and
    their stored rhythm, plus the set of signatures held by any device record
    (the "linked" test, research Pitfall 4). The names are the displayed names
    (``_safe_name``: placeholder filter and cap) so the (d, name, uuid)
    tie-break orders by what the chip shows and a placeholder reads as null.
    """
    devices = getattr(hub, "devices", None)
    entries = devices.hint_pool_entries() if devices is not None else []
    learning = getattr(hub, "learning", None)
    pool: list[HintDevice] = []
    for entry in entries:
        dev_uuid = str(entry.get("uuid") or "")
        artefact = entry.get("artefact")
        states = state_pairs(
            artefact.get("states") if isinstance(artefact, Mapping) else None
        )
        rhythm = None
        if learning is not None:
            evidence = learning.device_evidence(dev_uuid)
            if isinstance(evidence, Mapping):
                stored = evidence.get("rhythm")
                if isinstance(stored, Mapping):
                    rhythm = stored
        pool.append(
            HintDevice(
                uuid=dev_uuid,
                name=_safe_name(entry.get("name")) or "",
                states=tuple(states),
                rhythm=rhythm,
            )
        )
    linked = (
        frozenset(devices.linked_signature_ids()) if devices is not None else frozenset()
    )
    return HintPool(tuple(pool), linked)


# candidate_row takes a ``hint_pool`` argument that shadows the builder's name;
# this module-level alias lets the row build the pool itself on the sentinel path.
_build_hint_pool = hint_pool


def candidate_row(
    hub: Any,
    cand: Mapping[str, Any],
    decisions: Mapping[str, Any],
    records: Sequence[Mapping[str, Any]] | None = None,
    hint_pool: Any = _POOL_UNSET,
) -> dict[str, Any]:
    """Build one review/list (and review/candidate) row (D-08, SC2).

    Codes, numbers, booleans and plain names only: the frontend composes every
    sentence. The name is the decision record's name when set, else the
    candidate label unless it is empty or a backend placeholder, else None. The
    selector-style label (``candidate_label``) is never built or
    forwarded, and ``str(exception)`` never reaches a payload. ``records`` is the
    tombstone store read once for a whole list request, so a row does not re-read
    it (review round 4, #2); a single-row caller may omit it.
    """
    learning = hub.learning
    sig = str(cand.get("signature_id") or "")
    origin = str(cand.get("origin") or "")
    scores = cand.get("scores") if isinstance(cand.get("scores"), Mapping) else {}
    train = scores.get("train") if isinstance(scores.get("train"), Mapping) else None
    val = scores.get("val") if isinstance(scores.get("val"), Mapping) else None

    record = decisions.get(sig) if isinstance(decisions, Mapping) else None
    decision = record if isinstance(record, Mapping) else {}

    # The review-list name is the same rule ``panel_views.candidate_display_name``
    # gives the S25 merge-candidate rows, so one candidate never reads two names
    # (review L453@3fab1ca).
    name = candidate_display_name(cand, decision)

    first_label = cand.get("first_label")
    if first_label and first_label != name and first_label not in PLACEHOLDER_NAMES:
        first_label_out = _plain_name(first_label)
    else:
        first_label_out = None

    if origin == "capture":
        status = "capture_preview"
    elif review_actions.candidate_is_preview(hub, cand):
        status = "preview"
    else:
        status = "validated"

    examples = int(scores.get("n_examples") or 0) if origin == "capture" else None

    # A run count only exists while the stored evidence is the current version;
    # it counts the target's read-time dismissals out (DISM-06, T-13-12), so
    # review/list never runs a full evidence_view per row. The store is read once
    # per list request and threaded in (review round 4, #2).
    evidence = cand.get("evidence")
    runs = (
        review_actions.filtered_run_count(hub, evidence, records)
        if isinstance(evidence, Mapping) and evidence.get("v") == EVIDENCE_VERSION
        else None
    )

    gate_pair = review_actions.capture_gate(cand)
    gate = {"n": gate_pair[0], "required": gate_pair[1]} if gate_pair else None

    aliases = decision.get("aliases")
    aliases_count = len(aliases) if isinstance(aliases, (list, tuple)) else 0

    ident = cand.get("identity") if isinstance(cand.get("identity"), Mapping) else {}
    overlaps_sig = ident.get("overlaps")
    overlaps = None
    if overlaps_sig:
        devices = getattr(hub, "devices", None)
        if devices is not None:
            overlaps = {
                "device": _plain_name(devices.owner_name(str(overlaps_sig))),
                "uuid": devices.owner_uuid(str(overlaps_sig)),
            }
        else:
            overlaps = {"device": None, "uuid": None}

    # MRG-08 (D-06, D-12): a switched candidate with at least HINT_MIN_RUNS
    # filtered runs gets one resemblance candidate from the confirmed-device
    # pool; every other case carries null. The hint is a read-time signal only:
    # it never enters ``expect`` (MRG-09).
    kind = str(cand.get("kind") or "")
    resembles = None
    if kind == "switched" and runs is not None and runs >= HINT_MIN_RUNS:
        pool = hint_pool if hint_pool is not _POOL_UNSET else _build_hint_pool(hub)
        if pool.devices and sig not in pool.linked:
            stored_rhythm = evidence.get("rhythm") if isinstance(evidence, Mapping) else None
            cand_rhythm = stored_rhythm if isinstance(stored_rhythm, Mapping) else None
            found = resembling_device(
                state_pairs(cand.get("states")), cand_rhythm, pool.devices
            )
            if found is not None:
                # ``resembling_device`` drew the uuid from this very frozen
                # pool, so the lookup is total: a StopIteration here is a real
                # inconsistency, not a state to paper over with a None fallback.
                chosen = next(
                    entry for entry in pool.devices if entry.uuid == found["uuid"]
                )
                resembles = {
                    "uuid": found["uuid"],
                    "device": chosen.name or None,
                    "this": found["this"],
                    "other": found["other"],
                }
            else:
                # 0.7.0b3 calibration diagnostic (D-11): an eligible switched
                # candidate that matched no pool device -- counts and outcome
                # only, no name or figure (the T-20-04/T-21-05 convention), so a
                # beta can tell the hint's gate apart from a silent absence.
                _LOGGER.debug(
                    "review/list hint: eligible switched candidate (runs=%d)"
                    " matched no device (pool=%d)",
                    runs,
                    len(pool.devices),
                )

    # S30 (D-02): a candidate that came back from a merge carries its outcome on
    # its review record; a missing or non-mapping value reads null (a hand-edited
    # Store must not raise). The scores are finite-guarded, the target name runs
    # through the placeholder filter (T-14-15) and a missing reason names the
    # frontend's own "unknown" code rather than a guessed one.
    raw_outcome = decision.get("merge_outcome")
    merge_outcome = None
    if isinstance(raw_outcome, Mapping):
        reason = raw_outcome.get("reason")
        merge_outcome = {
            "reason": str(reason) if reason else "unknown",
            "at_ms": _iso_to_ms(raw_outcome.get("at")),
            "current_S": _finite_or_none(raw_outcome.get("current_S")),
            "new_S": _finite_or_none(raw_outcome.get("new_S")),
            "target_name": _safe_name(raw_outcome.get("target_name")),
        }

    return {
        "signature_id": sig,
        "kind": str(cand.get("kind") or ""),
        "origin": cand.get("origin"),
        "name": name,
        "first_label": first_label_out,
        "status": status,
        "share_train": _share(train),
        "share_val": _share(val),
        "examples": examples,
        "runs": runs,
        "gate": gate,
        "confirmable": str(cand.get("kind") or "") in ("switched", "program"),
        "aliases_count": aliases_count,
        "overlaps": overlaps,
        "resembles": resembles,
        "similar_dismissed": bool(
            origin == "capture" and similar_dismissed(cand, decisions) is not None
        ),
        "plug_session_active": bool(learning.session_target_active("candidate", sig)),
        "expect": review_actions.candidate_token(hub, cand),
        "merge_outcome": merge_outcome,
    }


@admin_command({vol.Required("type"): "powerguesser/info"})
async def ws_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Report the API version and the served bundle hash (D-09).

    ``bundle_hash`` is ``None`` when an earlier setup could not read the bundle
    file: the value is never a stale hash of a bundle the server can no longer
    read (plan 10-03's ``reloadRequired`` handles the null).
    """
    if loaded_hub(hass) is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    connection.send_result(
        msg["id"],
        {
            "api_version": API_VERSION,
            "bundle_hash": hass.data.get(DATA_BUNDLE_HASH),
        },
    )


@admin_command({vol.Required("type"): "powerguesser/review/list"})
async def ws_review_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The admin's candidate list: rows in server order, with total/truncated/orphans (D-08).

    ``visible_candidates()`` is read exactly once (it re-fits capture previews on
    every call) and the list is cut to MAX_LIST_ROWS *before* any row is built,
    so no candidate token is computed for a row that is not sent (T-10-14).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    visible = hub.learning.visible_candidates()
    decisions = hub.learning.review.decisions
    # Read the tombstone store once for the whole request and thread it into
    # every row: each row's run count needs it, and a per-row read would re-copy
    # the store up to MAX_LIST_ROWS times (review round 4, #2).
    records = review_actions.dismissal_records(hub)
    # MRG-08 (D-06, D-13): the hint pool is built once per request, after the
    # MAX_LIST_ROWS cut, and threaded into every row. One DEBUG line reports the
    # request's own cost for the beta (counts and milliseconds only, never a name
    # or a figure; T-20-04 convention).
    started = time.perf_counter()
    pool = _build_hint_pool(hub)
    rows = [
        candidate_row(hub, cand, decisions, records, hint_pool=pool)
        for cand in visible[:MAX_LIST_ROWS]
    ]
    _LOGGER.debug(
        "review/list: %d rows, %d hint devices, %.1f ms",
        len(rows),
        len(pool.devices),
        (time.perf_counter() - started) * 1000.0,
    )
    devices = hub.devices
    # S26 (D-09, D-10): every CONFIRMED SWITCHED device is a merge target, in the
    # server's name order (``confirmed_entries``); a program device is absent
    # (never a target, D-40). ``expect_v`` is the active-version guard token and
    # ``merge_pending`` marks a device already carrying a merge.
    merge_targets = []
    for entry in devices.confirmed_entries():
        dev_uuid = str(entry.get("device_uuid") or "")
        rec = devices.record(dev_uuid)
        if str((rec or {}).get("kind") or "switched") != "switched":
            continue
        row = device_row(hub, dev_uuid)
        merge_targets.append(
            {
                "uuid": dev_uuid,
                "name": row["name"],
                "unvalidated": row["unvalidated"],
                "via": row["via"],
                "merge_pending": row["merge_pending"],
                "expect_v": int((rec or {}).get("active_v") or 0),
            }
        )
    captures = getattr(hub, "captures", None)
    orphan_count = len(captures.orphans()) if captures is not None else 0
    connection.send_result(
        msg["id"],
        {
            "candidates": rows,
            "total": len(visible),
            "truncated": len(visible) > MAX_LIST_ROWS,
            "orphan_count": orphan_count,
            "merge_targets": merge_targets,
            "merge_hidden_n": len(devices.pending_merge_signatures()),
        },
    )


@admin_command(
    {
        vol.Required("type"): "powerguesser/review/candidate",
        vol.Required("signature_id"): vol.All(str, vol.Length(min=1, max=ID_MAX)),
    }
)
async def ws_review_candidate(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """One candidate's row plus its evidence view (D-08, D-12).

    The evidence dict is shallow-copied (the stored dict is never mutated): the
    occurrences are cut to OCCURRENCES_SENT, ``n_total`` sizes the more-runs
    line, and the rhythm is the backend's selection (``rhythm_view``) with
    ``rhythm_min_runs`` for the panel to print. An unknown signature_id answers a
    typed ``conflict`` (T-10-16), never a lookup error.
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    visible = hub.learning.visible_candidates()
    cand = review_actions.find_candidate(hub, msg["signature_id"], visible=visible)
    if cand is None:
        connection.send_error(
            msg["id"], "conflict", "Candidate changed or is no longer available"
        )
        return
    row = candidate_row(hub, cand, hub.learning.review.decisions)
    evidence, state = review_actions.evidence_view(hub, cand=cand)
    connection.send_result(
        msg["id"],
        {"candidate": row, "evidence": evidence_payload(evidence, state)},
    )


@admin_command(
    {
        vol.Required("type"): "powerguesser/review/confirm",
        vol.Required("signature_id"): SIG,
        vol.Required("expect"): EXPECT,
        vol.Required("name"): str,
        vol.Optional("override", default=False): bool,
    }
)
async def ws_review_confirm(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Confirm a candidate as a device (D-14, D-03 override, D-10 guard).

    Calls ``review_actions.async_confirm_candidate``, the one shared rule for
    confirming, so the visible list, the decision records and the device records
    after it follow from that rule alone (SC2). ``override`` is the panel's
    ``Confirm anyway``; ``expect`` is the row's token and a mismatch answers
    ``conflict`` and writes nothing.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_confirm_candidate(
            hub,
            msg["signature_id"],
            _raw_name(msg["name"]),
            override=msg["override"],
            expect=msg["expect"],
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/review/rename",
        vol.Required("signature_id"): SIG,
        vol.Required("expect"): EXPECT,
        vol.Required("name"): str,
    }
)
async def ws_review_rename(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename a candidate (D-14, D-10 guard).

    Calls ``review_actions.async_rename_candidate``, the shared rename rule.
    The name is sent exactly as typed: ``normalise_name`` on the
    server is the only judge of it, and a refused name answers ``name_invalid``.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_rename_candidate(
            hub, msg["signature_id"], _raw_name(msg["name"]), expect=msg["expect"]
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/review/dismiss",
        vol.Required("signature_id"): SIG,
        vol.Required("expect"): EXPECT,
    }
)
async def ws_review_dismiss(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Dismiss a candidate (D-14, D-10 guard).

    Calls ``review_actions.async_dismiss_candidate``, the shared dismiss rule, so
    the visible list and the decision records after it follow from that rule
    alone (SC2). ``expect`` is the row's token
    read from ``review/list``; a missing, merged-away or token-mismatched
    candidate answers ``conflict`` and writes nothing (D-10).
    """

    async def action(hub: Any) -> None:
        await review_actions.async_dismiss_candidate(
            hub, msg["signature_id"], expect=msg["expect"]
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/review/merge",
        vol.Required("signature_id"): SIG,
        vol.Required("expect"): EXPECT,
        vol.Required("sources"): SOURCES,
    }
)
async def ws_review_merge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Merge source candidates into a candidate target (D-14, D-10 guard).

    Calls ``review_actions.async_merge_candidate``, the shared merge rule,
    carrying the target's ``expect`` and a ``source_expects`` map for
    every source. Before any write, a source that equals the target or a repeated
    source refuses the whole action as ``invalid_request`` (nothing written,
    PANEL-01 adjacency); ``review_actions`` then re-resolves the target and every
    source from one under-lock ``visible_candidates()`` read and token-checks
    each, so a stale or missing source answers ``conflict`` and writes nothing for
    the target or any source (D-10, T-10-30). An empty ``sources`` list fails
    schema validation (``invalid_format``) before this handler runs.
    """

    async def action(hub: Any) -> None:
        source_ids = [entry["signature_id"] for entry in msg["sources"]]
        if msg["signature_id"] in source_ids:
            raise ValueError("A merge source must not be the target")
        if len(set(source_ids)) != len(source_ids):
            raise ValueError("Merge sources must be unique")
        source_expects = {
            entry["signature_id"]: entry["expect"] for entry in msg["sources"]
        }
        await review_actions.async_merge_candidate(
            hub,
            msg["signature_id"],
            source_ids,
            expect=msg["expect"],
            source_expects=source_expects,
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/occurrence/dismiss",
        vol.Required("target_kind"): vol.In(("candidate", "device")),
        vol.Required("target_id"): SIG,
        vol.Required("start_ms"): OCCURRENCE_START,
        vol.Optional("confirm_plug_run", default=False): bool,
    }
)
async def ws_occurrence_dismiss(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Dismiss one run of a candidate or a confirmed device (DISM-01, D-04).

    Calls ``review_actions.async_dismiss_occurrence``; the run is addressed by
    ``(target_kind, target_id, start_ms)``. A run that is not in the target's
    current occurrences answers ``conflict`` and stores nothing (T-13-09). The
    optional ``confirm_plug_run`` acknowledges a plug-labelled run (DISM-05,
    D-22); without it such a run answers ``plug_confirm_required``.
    """

    async def action(hub: Any) -> Mapping[str, Any]:
        return await review_actions.async_dismiss_occurrence(
            hub,
            str(msg["target_kind"]),
            str(msg["target_id"]),
            int(msg["start_ms"]),
            confirm_plug_run=bool(msg["confirm_plug_run"]),
        )

    await _run_payload_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/occurrence/restore",
        vol.Required("tombstone_id"): TOMBSTONE_ID,
    }
)
async def ws_occurrence_restore(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Restore a dismissed run by tombstone id (DISM-04).

    Calls ``review_actions.async_restore_occurrence``; the run returns to the
    target's evidence on the next read. An unknown or already-restored id answers
    ``conflict`` and changes nothing. The buffer, the capture records and the plug
    sessions are never written. The field is ``tombstone_id`` because ``id`` is
    the websocket protocol's own message id.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_restore_occurrence(hub, str(msg["tombstone_id"]))

    await _run_action(hass, connection, msg, action)


def _target_evidence(
    hub: Any,
    target: Mapping[str, Any],
    visible: Sequence[Mapping[str, Any]] | None = None,
) -> tuple[Any, str] | None:
    """The evidence value and D-12 state for a traces target, or None when gone.

    A candidate is resolved from one ``visible_candidates()`` read plus
    ``find_candidate`` (D-14); ``visible`` lets a caller (``powerguesser/compare``)
    reuse the one list it already read for both sides. A device is resolved from
    its in-memory record and must be ``confirmed``. ``None`` means the target is
    gone and the caller answers ``conflict``.
    """
    kind = str(target.get("kind") or "")
    ident = str(target.get("id") or "")
    if kind == "candidate":
        candidates = (
            hub.learning.visible_candidates() if visible is None else visible
        )
        cand = review_actions.find_candidate(hub, ident, visible=candidates)
        if cand is None:
            return None
        return review_actions.evidence_view(hub, cand=cand)
    if kind == "device":
        devices = getattr(hub, "devices", None)
        record = devices.record(ident) if devices is not None else None
        if record is None or record.get("status") != "confirmed":
            return None
        return review_actions.evidence_view(hub, dev_uuid=ident)
    return None


def _read_traces_job(
    hub: Any,
    starts: list[int],
    by_start: Mapping[int, Mapping[str, Any]],
    now_ms: int,
) -> list[dict[str, Any]]:
    """Read each known start's trace in one executor job (D-11, T-11-03).

    ``build_context_job`` runs once (executor only) and ``read_trace`` once per
    run with the tile bucket count. The buffer's gross bounds are read once: a run
    whose window ends at or before the first gross sample (or an empty buffer) is
    ``aged`` with a null trace. A per-run SQLite/parse failure becomes a ``state``
    ``error`` with a null trace, so one bad run never loses the rest.
    """
    try:
        context = hub.learning.build_context_job()
        bounds = _buffer_bounds(context["buffer_path"])
    except (sqlite3.Error, ValueError):
        # The context/bounds reads hit the same buffer as the per-run reads: a
        # locked/corrupt buffer fails every run, never the whole job (T-11-03).
        return [
            {
                "start_ms": start,
                "state": "error",
                "dur_s": by_start[start].get("dur_s"),
                "trace": None,
            }
            for start in starts
        ]
    grid_s = int(context.get("grid_s", 30) or 30)
    step_ms = grid_s * 1000
    first_ms = bounds[0] if bounds is not None else None
    out: list[dict[str, Any]] = []
    for start in starts:
        occurrence = by_start[start]
        dur_s = occurrence.get("dur_s")
        _w_start, w_end = run_window(start, dur_s, step_ms, now_ms)
        if first_ms is None or w_end <= first_ms:
            out.append(
                {"start_ms": start, "state": "aged", "dur_s": dur_s, "trace": None}
            )
            continue
        try:
            trace = read_trace(context, start, w_end, TILE_BUCKETS)
        except (sqlite3.Error, ValueError):
            out.append(
                {"start_ms": start, "state": "error", "dur_s": dur_s, "trace": None}
            )
        else:
            out.append(
                {"start_ms": start, "state": "ok", "dur_s": dur_s, "trace": trace}
            )
    return out


def _buffer_bounds(buffer_path: str) -> tuple[int, int] | None:
    """The buffer's gross bounds, or None when the buffer is empty (executor only).

    Only the open is guarded (an unreadable file answers like an empty buffer);
    a ``gross_bounds`` failure (a locked/corrupt database) propagates so the
    caller's own ``sqlite3.Error`` guard answers its typed error state instead
    of silently passing the corruption off as an empty buffer."""
    try:
        conn = open_readonly(buffer_path)
    except sqlite3.Error:
        return None
    try:
        return gross_bounds(conn)
    finally:
        conn.close()


def _side_occurrences(evidence: Any) -> list[Mapping[str, Any]]:
    """The up-to-25 stored occurrences of one compare side (D-13)."""
    if not isinstance(evidence, Mapping):
        return []
    raw = evidence.get("occurrences")
    if not isinstance(raw, list):
        return []
    return [occ for occ in raw[:OCCURRENCES_SENT] if isinstance(occ, Mapping)]


def _compare_traces_job(
    hub: Any,
    occ_a: list[Mapping[str, Any]],
    occ_b: list[Mapping[str, Any]],
    now_ms: int,
) -> list[dict[str, Any] | None]:
    """Read both sides' runs and align their statistics in ONE executor job (D-13).

    ``build_context_job`` runs once (executor only). Each side reads its stored
    runs over :func:`run_window` and takes the per-sample median/p10/p90 across
    them with :func:`align_stats`. A run whose window ends at or before the first
    gross sample (or an empty buffer) is skipped; a per-run read error drops that
    run. A side with no usable run returns a null trace while its stored figures
    remain (the aged case). T-11-15: at most 25 narrow reads per side, one job.
    """
    try:
        context = hub.learning.build_context_job()
        bounds = _buffer_bounds(context["buffer_path"])
    except (sqlite3.Error, ValueError):
        # A locked/corrupt buffer leaves both sides without a usable run: the
        # stored figures remain and the traces are null (the aged shape), never
        # an exception out of the websocket handler (T-11-15).
        return [None, None]
    grid_s = int(context.get("grid_s", 30) or 30)
    step_ms = grid_s * 1000
    first_ms = bounds[0] if bounds is not None else None
    out: list[dict[str, Any] | None] = []
    for occurrences in (occ_a, occ_b):
        values: list[Any] = []
        for occurrence in occurrences:
            start = occurrence.get("start_ms")
            if start is None:
                continue
            start = int(start)
            _w_start, w_end = run_window(start, occurrence.get("dur_s"), step_ms, now_ms)
            if first_ms is None or w_end <= first_ms:
                continue
            try:
                values.append(read_run(context, start, w_end))
            except (sqlite3.Error, ValueError):
                continue
        stats = align_stats(values, TRACE_BUCKETS)
        out.append(None if stats is None else {"step_ms": int(step_ms), **stats})
    return out


@admin_command(
    {
        vol.Required("type"): "powerguesser/traces",
        vol.Required("target"): TARGET,
        vol.Required("starts"): TRACE_STARTS,
    }
)
async def ws_traces(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The power traces of the requested occurrences of one candidate or device (D-11).

    Only the target's own stored occurrences are read: a requested ``start_ms``
    that is not one of them is dropped here, before any buffer read (T-11-02). An
    unknown or non-confirmed target answers ``conflict``; evidence that is not
    ready answers ``{"state": <state>, "traces": []}``. Every read runs in one
    executor job over narrow windows (T-11-03).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    found = _target_evidence(hub, msg["target"])
    if found is None:
        connection.send_error(
            msg["id"], "conflict", "Candidate changed or is no longer available"
        )
        return
    evidence, state = found
    if state != "ready" or not isinstance(evidence, Mapping):
        connection.send_result(msg["id"], {"state": state, "traces": []})
        return

    occurrences = list(evidence.get("occurrences") or [])[:OCCURRENCES_SENT]
    by_start: dict[int, Mapping[str, Any]] = {}
    for occurrence in occurrences:
        if not isinstance(occurrence, Mapping):
            continue
        start = occurrence.get("start_ms")
        if start is None:
            continue
        by_start[int(start)] = occurrence
    known = [int(start) for start in msg["starts"] if int(start) in by_start]
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    traces = await hass.async_add_executor_job(
        _read_traces_job, hub, known, by_start, now_ms
    )
    connection.send_result(msg["id"], {"state": "ready", "traces": traces})


@admin_command(
    {
        vol.Required("type"): "powerguesser/compare",
        vol.Required("a"): TARGET,
        vol.Required("b"): TARGET,
    }
)
async def ws_compare(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Two candidates or devices side by side (D-12, D-13).

    Any pair is allowed: candidate or device on either side, switched or program.
    The two targets resolve at read time against one ``visible_candidates()`` read
    (T-11-17): an unknown side answers ``conflict``; the same item twice answers
    ``invalid_request``. Each side carries the stored evidence's figures (null
    unless ready, never 0) and its name and state; ``diff`` is ``b - a`` with a
    null wherever either side lacks a value. ``step_comparable`` is false for a
    switched/program pair, so the step difference is null and the panel reads
    ``compare.not_comparable`` (the switch-on step and the plateau are different
    quantities). Read-only: no store is written.
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    target_a = msg["a"]
    target_b = msg["b"]
    if target_a == target_b:
        connection.send_error(
            msg["id"], "invalid_request", "An item cannot be compared with itself"
        )
        return
    visible = hub.learning.visible_candidates()
    found_a = _target_evidence(hub, target_a, visible=visible)
    found_b = _target_evidence(hub, target_b, visible=visible)
    if found_a is None or found_b is None:
        connection.send_error(
            msg["id"], "conflict", "Candidate changed or is no longer available"
        )
        return
    evidence_a, state_a = found_a
    evidence_b, state_b = found_b
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    traces = await hass.async_add_executor_job(
        _compare_traces_job,
        hub,
        _side_occurrences(evidence_a),
        _side_occurrences(evidence_b),
        now_ms,
    )
    side_a = compare_side(
        hub, target_a, evidence_a, state_a, visible=visible, trace=traces[0]
    )
    side_b = compare_side(
        hub, target_b, evidence_b, state_b, visible=visible, trace=traces[1]
    )
    step_comparable = side_a["type"] == side_b["type"]
    connection.send_result(
        msg["id"],
        {
            "a": side_a,
            "b": side_b,
            "diff": compare_diff(side_a, side_b, step_comparable=step_comparable),
            "step_comparable": step_comparable,
        },
    )


@admin_command({vol.Required("type"): "powerguesser/devices/list"})
async def ws_devices_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The confirmed-device list of the Devices tab (PANEL-05, D-15, owner Q5).

    Read-only: one row per confirmed device in ``confirmed_entries`` order
    (retired and unconfirmed devices are absent), each with its one honest
    validation chip and its drift flag. No store is written (T-11-13).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    entries = hub.devices.confirmed_entries()
    rows = [device_row(hub, str(entry.get("device_uuid") or "")) for entry in entries]
    connection.send_result(msg["id"], {"devices": rows, "total": len(rows)})


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/detail",
        vol.Required("uuid"): SIG,
    }
)
async def ws_devices_detail(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """One confirmed device's detail, read-only (PANEL-05; D-15, D-16).

    A retired, unknown or unconfirmed uuid answers a typed ``conflict``. The
    payload is the row plus the validation figures, the drift block and the
    device's evidence view (``powerguesser/traces`` reads the traces). Nothing is
    written (T-11-13).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    uuid = str(msg["uuid"])
    record = hub.devices.record(uuid)
    if record is None or record.get("status") != "confirmed":
        connection.send_error(
            msg["id"], "conflict", "Device changed or is no longer available"
        )
        return
    detail = device_detail(hub, uuid)
    evidence, state = review_actions.evidence_view(hub, dev_uuid=uuid)
    detail["evidence"] = evidence_payload(evidence, state)
    connection.send_result(msg["id"], detail)


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/proposal/accept",
        vol.Required("uuid"): SIG,
        vol.Required("expect"): PROPOSED_AT,
    }
)
async def ws_devices_proposal_accept(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Accept the pending device proposal over the panel (PROP-01, D-03).

    Calls the shared ``review_actions.async_accept_proposal``. ``expect`` is the proposal's ``proposed_at`` read from
    ``powerguesser/devices/detail``; a proposal replaced, handled or gone since
    that read answers ``conflict`` and applies nothing (T-13-04). On success the
    new version n+1 is active and the row's ``update_available`` drops.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_accept_proposal(
            hub, str(msg["uuid"]), expect=str(msg["expect"])
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/proposal/discard",
        vol.Required("uuid"): SIG,
        vol.Required("expect"): PROPOSED_AT,
    }
)
async def ws_devices_proposal_discard(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Discard the pending device proposal over the panel (PROP-01, D-03).

    Calls the shared ``review_actions.async_discard_proposal``. Same guard as
    accept: a stale ``expect`` answers ``conflict`` and nothing is applied. A
    discard clears the pending proposal and changes no version, active version,
    entity id or energy total; a later run can propose again.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_discard_proposal(
            hub, str(msg["uuid"]), expect=str(msg["expect"])
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/merge/start",
        vol.Required("uuid"): SIG,
        vol.Required("expect_v"): EXPECT_V,
        vol.Required("sources"): SOURCES,
    }
)
async def ws_devices_merge_start(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a merge of visible switched candidates into a confirmed device (MRG-01, D-10).

    The panel's device-detail "Add a candidate…" entry point. Before any write:
    a source equal to the target device's signature id, a repeated source, or any
    value starting with ``device_`` refuses the whole action as
    ``invalid_request`` (candidates only: a confirmed device cannot be a merge
    source, Phase 23 D-07). ``review_actions.async_merge_device`` then re-reads the
    target under the lock (a stale ``expect_v`` answers ``conflict``), re-resolves
    every source, token-checks the candidates (a stale token answers ``conflict``)
    and writes the pending-merge marker plus the refit. A program target or a
    program candidate answers ``program_unsupported`` (D-40).
    """

    async def action(hub: Any) -> None:
        uuid = str(msg["uuid"])
        rec = hub.devices.record(uuid)
        target_sig = str((rec or {}).get("signature_id") or "")
        source_ids = [entry["signature_id"] for entry in msg["sources"]]
        for source_id in source_ids:
            if source_id == target_sig:
                raise ValueError("A merge source must not be the target")
            if source_id.startswith("device_"):
                raise ValueError("A confirmed device cannot be a merge source")
        if len(set(source_ids)) != len(source_ids):
            raise ValueError("Merge sources must be unique")
        source_expects = {
            entry["signature_id"]: entry["expect"] for entry in msg["sources"]
        }
        await review_actions.async_merge_device(
            hub,
            uuid,
            source_ids,
            expect_v=int(msg["expect_v"]),
            source_expects=source_expects,
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/merge/undo",
        vol.Required("uuid"): SIG,
        vol.Required("expect_v"): EXPECT_V,
    }
)
async def ws_devices_merge_undo(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Undo the last accepted merge over the panel (MRG-07, D-15, D-16).

    Calls the shared ``review_actions.async_undo_merge``, with ``expect_v`` the active version read from
    ``powerguesser/devices/detail``: a device whose active version moved, a
    device with no merge to undo, or a device where a newer version sits on top
    answer ``conflict`` / ``merge_undo_blocked`` and change nothing (T-14-11).
    """

    async def action(hub: Any) -> None:
        await review_actions.async_undo_merge(
            hub, str(msg["uuid"]), expect_v=int(msg["expect_v"])
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/rollback",
        vol.Required("uuid"): SIG,
        vol.Required("target_v"): EXPECT_V,
        vol.Required("expect_v"): EXPECT_V,
    }
)
async def ws_devices_rollback(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Roll a device back to an earlier stored version over the panel (SET-08, D-02, D-17).

    Calls ``review_actions.async_rollback_version`` — the shared activation
    path — with ``expect_v`` the active version read from
    ``powerguesser/devices/detail``: a device whose active version moved, a
    device that is no longer confirmed, an unknown version, the active version or
    a rolled-back merge version answers ``conflict`` and changes nothing. A plain
    ``ValueError`` of the rollback backend (its "unknown / active / rolled-back"
    refusals) is mapped to ``conflict`` too, never to ``invalid_request``
    (RESEARCH P8, D-17). The chosen version becomes active, later versions stay
    stored (D-22), and the entity ids, unique ids and energy total are unchanged.
    """

    async def action(hub: Any) -> None:
        try:
            await review_actions.async_rollback_version(
                hub,
                str(msg["uuid"]),
                int(msg["target_v"]),
                expect_v=int(msg["expect_v"]),
            )
        except review_actions.ProposalStale:
            raise
        except ValueError as err:
            # RESEARCH P8: every unselectable version answers the typed conflict,
            # never invalid_request. The shared backend's ValueError is the
            # "unknown version / already active / rolled-back merge" refusal.
            raise review_actions.ProposalStale(str(err)) from err

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/devices/rename",
        vol.Required("uuid"): SIG,
        vol.Required("name"): str,
        vol.Required("expect"): EXPECT,
    }
)
async def ws_devices_rename(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Rename a confirmed device over the panel (SET-09, D-03, D-18, D-27).

    Calls ``review_actions.async_rename_device`` — the shared rename path —
    with ``expect`` the detail's ``name_expect`` token, so a rename from a tab that
    read the device before another rename (another tab) answers
    ``conflict`` and writes nothing (D-27). The name is sent exactly as typed;
    ``normalise_name`` is the only judge and ``InvalidName`` stays ahead of the
    generic mapping (``name_invalid``). A retired or unconfirmed device answers
    ``conflict``. Entity ids and energy totals never change (D-18).
    """

    async def action(hub: Any) -> None:
        await review_actions.async_rename_device(
            hass,
            hub.entry,
            hub,
            str(msg["uuid"]),
            _raw_name(msg["name"]),
            expect=msg["expect"],
        )

    await _run_action(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/devices/report"})
async def ws_devices_report(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The latest run_validation report as the panel shows it (PANEL-05, D-17).

    Read-only: it never triggers a run and carries no plug entity id, channel
    number or signature id (T-11-10). No store is written (T-11-13).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    connection.send_result(msg["id"], report_view(hub))


def _capture_state_payload(hub: Any) -> dict[str, Any]:
    """The ``powerguesser/capture/state`` payload (S6/S7, PANEL-04).

    ``open`` mirrors the server's one open capture (from any surface), ``latest``
    is the newest terminal capture's CaptureView (owner Q3) or null,
    ``max_open_min`` is the auto-stop limit in whole minutes and ``targets`` is
    the S6 option set (one ``visible_candidates()`` read per request).
    """
    captures = hub.captures
    visible = hub.learning.visible_candidates()
    open_rec = captures._open_record()
    open_view = None
    if open_rec is not None:
        entry = captures._list_view_entry(open_rec)
        open_view = {
            "capture_id": open_rec.get("capture_id"),
            "state": open_rec.get("state"),
            "started_ms": _iso_to_ms(open_rec.get("press_start_ts")),
            "target": _target_payload(entry.get("target")),
        }
    latest_entry = captures.latest_view()
    return {
        "open": open_view,
        "latest": capture_view(hub, latest_entry) if latest_entry is not None else None,
        "max_open_min": int(round(LIVE_MAX_OPEN_S / 60)),
        "targets": capture_targets(hub, visible),
    }


def _iso_to_ms(value: Any) -> int | None:
    """A stored ISO timestamp as epoch milliseconds, or None."""
    if value is None:
        return None
    parsed = dt_util.parse_datetime(str(value))
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.UTC)
    return int(round(parsed.timestamp() * 1000))


@admin_command({vol.Required("type"): "powerguesser/capture/state"})
async def ws_capture_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The Capture tab's server-mirrored state (PANEL-04; D-03, D-14).

    Read-only: no store is written. It mirrors the server's one open capture and
    the newest terminal capture, so the card follows a capture opened on any
    surface (owner Q3, Pitfall 18).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    connection.send_result(msg["id"], _capture_state_payload(hub))


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/start",
        vol.Required("target_type"): CAPTURE_TARGET,
        vol.Required("target"): str,
    }
)
async def ws_capture_start(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a live capture from the Capture tab (PANEL-04, owner Q6).

    The handler passes ``label=target`` and ``target=target``: for an existing
    target the stored label is the target id, never its display name (the label
    can reach the LLM prompt under the names opt-in, T-11-20); for a new device
    the target text is the typed name.
    """

    async def action(hub: Any) -> Mapping[str, Any] | None:
        return await hub.captures.async_start(
            label=msg["target"],
            target_type=msg["target_type"],
            target=msg["target"],
        )

    await _run_capture(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/stop",
        vol.Optional("capture_id"): SIG,
    }
)
async def ws_capture_stop(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Stop the panel's open live capture; answers ``resolving`` (owner Q2)."""

    async def action(hub: Any) -> Mapping[str, Any] | None:
        return await hub.captures.async_stop(msg.get("capture_id"))

    await _run_capture(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/cancel",
        vol.Optional("capture_id"): SIG,
    }
)
async def ws_capture_cancel(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Cancel the panel's open live capture (owner Q2); idempotent."""

    async def action(hub: Any) -> Mapping[str, Any] | None:
        return await hub.captures.async_cancel(msg.get("capture_id"))

    await _run_capture(hass, connection, msg, action)


def _capture_trace_job(
    hub: Any, record: Mapping[str, Any], now_ms: int
) -> dict[str, Any]:
    """Read a settled capture's trace over its run plus TRACE_PAD_S each side (D-11).

    One executor job: ``build_context_job`` once, then ``read_trace`` over
    ``rise - 300 s .. fall + 300 s`` (clamped to ``now``) with TRACE_BUCKETS. A
    record with no snapped pair is ``none``; a window that ends at or before the
    buffer's first gross sample (or an empty buffer) is ``aged`` with a null trace.
    """
    try:
        context = hub.learning.build_context_job()
    except (sqlite3.Error, ValueError):
        return {"state": "error", "trace": None}
    result = record.get("result")
    result = result if isinstance(result, Mapping) else {}
    rise = result.get("rise_ms")
    fall = result.get("fall_ms")
    if rise is None or fall is None:
        return {"state": "none", "trace": None}
    start_ms = int(rise) - TRACE_PAD_S * 1000
    end_ms = min(int(fall) + TRACE_PAD_S * 1000, now_ms)
    try:
        bounds = _buffer_bounds(context["buffer_path"])
    except (sqlite3.Error, ValueError):
        return {"state": "error", "trace": None}
    first_ms = bounds[0] if bounds is not None else None
    if first_ms is None or end_ms <= first_ms:
        return {"state": "aged", "trace": None}
    try:
        trace = read_trace(context, start_ms, end_ms, TRACE_BUCKETS)
    except (sqlite3.Error, ValueError):
        return {"state": "error", "trace": None}
    return {"state": "ok", "trace": trace}


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/trace",
        vol.Required("capture_id"): SIG,
    }
)
async def ws_capture_trace(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The settled capture's trace over its run plus 300 s each side (S8).

    Read-only. An unknown id is refused as ``not_found``; a record without a
    snapped pair answers ``{"state": "none", "trace": null}``; a window that aged
    out of the buffer answers ``aged`` and the stored values stay (S8 aged-out).
    One narrow read runs in one executor job (T-11-15).
    """
    capture_id = str(msg["capture_id"])

    async def action(hub: Any) -> Mapping[str, Any] | None:
        record = hub.captures._find(capture_id)
        if record is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="capture_not_found",
                translation_placeholders={"capture_id": capture_id},
            )
        now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
        return await hass.async_add_executor_job(
            _capture_trace_job, hub, record, now_ms
        )

    await _run_capture(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/delete",
        vol.Required("capture_id"): SIG,
    }
)
async def ws_capture_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a capture record (S11, CAP-05, D-03); idempotent on an unknown id."""

    async def action(hub: Any) -> Mapping[str, Any] | None:
        return await hub.captures.async_delete(str(msg["capture_id"]))

    await _run_capture(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/reassign",
        vol.Required("capture_id"): SIG,
        vol.Required("target_type"): CAPTURE_TARGET,
        vol.Required("target"): str,
    }
)
async def ws_capture_reassign(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Re-target a capture (S11, CAP-05, D-03).

    The handler passes ``target`` as the target text: for an existing target the
    stored label is the target id, never a display name (owner Q6, T-11-20).
    """

    async def action(hub: Any) -> Mapping[str, Any] | None:
        return await hub.captures.async_reassign(
            str(msg["capture_id"]),
            target_type=msg["target_type"],
            target=msg["target"],
        )

    await _run_capture(hass, connection, msg, action)


def _residual_job(
    hub: Any, range_ms: int, end_ms: int | None, now_ms: int
) -> dict[str, Any]:
    """Read the residual chart's window and the buffer bounds in one job (D-07).

    The server decides the window (Pattern 3): without ``end_ms`` the newest page
    ends at the server's ``now``; a supplied ``end_ms`` is clamped to ``now`` and,
    together with ``range_ms``, to the 90-day retention floor so nothing earlier
    than ``now - 90 d`` is ever read (T-11-25). ``start`` is aligned down to the
    learner grid and then floored at the retention edge, so a caller can never
    reach past the buffer. ``range_ms`` is one of the four closed-set values.

    A locked/corrupt buffer (the context build, the residual read or the bounds
    read raising ``sqlite3.Error``/``ValueError``) answers ``state`` ``error``
    with a null trace — the chart's typed error payload — never an exception
    out of the websocket handler.
    """
    context: dict[str, Any] | None
    try:
        context = hub.learning.build_context_job()
    except (sqlite3.Error, ValueError):
        context = None
    grid_s = int(context.get("grid_s", 30) or 30) if context is not None else 30
    step_ms = max(1, grid_s * 1000)
    if end_ms is None:
        end = int(now_ms)
    else:
        end = min(int(end_ms), int(now_ms))
    floor_end = int(now_ms) - RETENTION_MS + int(range_ms)
    if end < floor_end:
        end = floor_end
    start = end - int(range_ms)
    start = (start // step_ms) * step_ms
    retention_floor = int(now_ms) - RETENTION_MS
    if start < retention_floor:
        start = retention_floor
    trace: dict[str, Any] | None = None
    bounds: tuple[int, int] | None = None
    state = "ok"
    if context is None:
        state = "error"
    else:
        try:
            trace = read_residual(context, start, end, RESIDUAL_BUCKETS)
            bounds = _buffer_bounds(context["buffer_path"])
        except (sqlite3.Error, ValueError):
            state = "error"
            trace = None
            bounds = None
    return {
        "state": state,
        "start_ms": int(start),
        "end_ms": int(end),
        "grid_s": int(grid_s),
        "trace": trace,
        "buffer_start_ms": None if bounds is None else int(bounds[0]),
        "newest_ms": None if bounds is None else int(bounds[1]),
        "loaded_at_ms": int(now_ms),
    }


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/residual",
        vol.Required("range_s"): RESIDUAL_RANGE,
        vol.Optional("end_ms"): vol.All(int, vol.Range(min=0, max=TRACE_START_MAX_MS)),
    }
)
async def ws_capture_residual(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """The unexplained power over one of the four ranges for the residual chart (D-07).

    Read-only. Without ``end_ms`` the newest page ends at the server's ``now`` and
    the writer is flushed first, so the chart is not up to 60 s behind (Pitfall 4,
    A8); a paged read (with ``end_ms``) flushes nothing. ``range_s`` is a closed
    set; the window is clamped to the 90-day buffer and the server's now. The read
    is capped at RESIDUAL_BUCKETS min/max buckets in one executor job (T-11-24).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    requested_end = msg.get("end_ms")
    if requested_end is None:
        writer = getattr(hub, "writer", None)
        if writer is not None:
            await writer.async_flush()
    payload = await hass.async_add_executor_job(
        _residual_job,
        hub,
        int(msg["range_s"]) * 1000,
        None if requested_end is None else int(requested_end),
        now_ms,
    )
    connection.send_result(msg["id"], payload)


def _capture_refusal_result(
    msg: dict[str, Any], err: ServiceValidationError
) -> dict[str, Any]:
    """The ``{ok: false, refused}`` answer for a typed capture refusal (T-11-19)."""
    return {
        "ok": False,
        "refused": {
            "code": _capture_code(err),
            "details": _capture_refusal_details(err),
        },
    }


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/preview",
        vol.Required("start"): ISO_TIME,
        vol.Required("end"): ISO_TIME,
        vol.Required("target_type"): CAPTURE_TARGET,
        vol.Required("target"): str,
    }
)
async def ws_capture_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read-only dry-run of a drawn window (S8 preview, D-01, PANEL-04).

    Writes nothing at all (T-11-28); the answer is ``{"ok": true, "preview":
    PreviewView}``. A window refusal answers the usual typed refusal; a target
    that no longer resolves answers the Phase 10 ``conflict`` (UI-SPEC
    Interaction: preview against a replaced target reloads the list).
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    try:
        out = await hub.captures.async_preview_window(
            start=msg["start"],
            end=msg["end"],
            target_type=msg["target_type"],
            target=msg["target"],
        )
    except ServiceValidationError as err:
        if _capture_code(err) == "target_unknown":
            connection.send_error(
                msg["id"], "conflict", "Target changed or is no longer available"
            )
        else:
            connection.send_result(msg["id"], _capture_refusal_result(msg, err))
    except (ValueError, KeyError, TypeError):
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": "invalid_request", "details": {}}},
        )
    else:
        connection.send_result(
            msg["id"], {"ok": True, "preview": preview_view(hub, out)}
        )


@admin_command(
    {
        vol.Required("type"): "powerguesser/capture/create",
        vol.Required("start"): ISO_TIME,
        vol.Required("end"): ISO_TIME,
        vol.Required("target_type"): CAPTURE_TARGET,
        vol.Required("target"): str,
        vol.Required("expect_rise_ms"): EXPECT_MS,
        vol.Required("expect_fall_ms"): EXPECT_MS,
    }
)
async def ws_capture_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Commit a previewed drawn window (S8 Create, D-02, PANEL-04).

    Carries the previewed rise/fall ms (D-02). When the authoritative re-snap
    differs on either time, nothing is saved and the answer is
    ``{"ok": false, "refused": {"code": "resnap"}, "preview": PreviewView}`` with a
    fresh preview to accept (T-11-29). Success answers
    ``{"ok": true, "capture": CaptureView}``; the label is the target text (owner
    Q6), exactly as ``capture/start``.
    """
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    expect = (msg.get("expect_rise_ms"), msg.get("expect_fall_ms"))
    try:
        entry = await hub.captures.async_capture_window(
            start=msg["start"],
            end=msg["end"],
            label=msg["target"],
            target_type=msg["target_type"],
            target=msg["target"],
            expect=expect,
        )
    except CaptureResnapped:
        try:
            out = await hub.captures.async_preview_window(
                start=msg["start"],
                end=msg["end"],
                target_type=msg["target_type"],
                target=msg["target"],
            )
        except ServiceValidationError as err:
            connection.send_result(msg["id"], _capture_refusal_result(msg, err))
            return
        connection.send_result(
            msg["id"],
            {
                "ok": False,
                "refused": {"code": "resnap", "details": {}},
                "preview": preview_view(hub, out),
            },
        )
    except ServiceValidationError as err:
        connection.send_result(msg["id"], _capture_refusal_result(msg, err))
    except (ValueError, KeyError, TypeError):
        connection.send_result(
            msg["id"],
            {"ok": False, "refused": {"code": "invalid_request", "details": {}}},
        )
    else:
        connection.send_result(
            msg["id"], {"ok": True, "capture": capture_view(hub, entry)}
        )


@admin_command(
    {
        vol.Required("type"): "powerguesser/backfill/state",
        vol.Required("uuid"): SIG,
    }
)
async def ws_backfill_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the BackfillState for one device, or conflict when it is unknown."""
    hub = loaded_hub(hass)
    if hub is None:
        connection.send_error(msg["id"], "not_loaded", "PowerGuesser is not loaded")
        return
    state = await hub.backfill.async_state_view(msg["uuid"])
    if state["job"] is None and state["preview"] is None and state["record"] is None:
        connection.send_error(
            msg["id"], "conflict", "Back-fill changed or is no longer available"
        )
        return
    connection.send_result(msg["id"], state)


@admin_command(
    {
        vol.Required("type"): "powerguesser/backfill/preview",
        vol.Required("uuid"): SIG,
    }
)
async def ws_backfill_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a back-fill preview and return the running job at once."""

    async def action(hub: Any) -> dict[str, Any]:
        job = await hub.backfill.async_start_preview(msg["uuid"])
        return {"job": job}

    await _run_backfill(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/backfill/write",
        vol.Required("uuid"): SIG,
        vol.Required("expect"): EXPECT,
        vol.Required("acknowledge_estimate"): bool,
    }
)
async def ws_backfill_write(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Import the cached preview rows for a device and shift the live chain."""

    async def action(hub: Any) -> dict[str, Any]:
        record = await hub.backfill.async_write(
            msg["uuid"],
            expect=msg["expect"],
            acknowledge_estimate=bool(msg["acknowledge_estimate"]),
        )
        return {"record": record}

    await _run_backfill(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/backfill/remove",
        vol.Required("uuid"): SIG,
        vol.Required("expect"): PROPOSED_AT,
    }
)
async def ws_backfill_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remove a device's recorded back-fill (range clear plus adjust(-T))."""

    async def action(hub: Any) -> dict[str, Any]:
        await hub.backfill.async_remove(msg["uuid"], expect=msg["expect"])
        return {}

    await _run_backfill(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/backfill/cancel",
        vol.Required("uuid"): SIG,
    }
)
async def ws_backfill_cancel(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Cancel a running back-fill preview (D-08) and answer once it has ended."""

    async def action(hub: Any) -> dict[str, Any]:
        cancelled = await hub.backfill.async_cancel(msg["uuid"])
        return {"cancelled": bool(cancelled)}

    await _run_backfill(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/share/state"})
async def ws_share_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the Share page read model (rows, shown build, job, stale reason).

    Phase 17: the upload read model rides INSIDE the state object as its ``upload``
    key (never beside it), built from the same view so both agree on the shown build.
    """

    async def action(hub: Any) -> dict[str, Any]:
        view = await hub.share.async_state_view()
        return {"state": {**view, "upload": hub.share_upload.state_view(view)}}

    await _run_share(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/share/build"})
async def ws_share_build(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a bundle build and return the running job at once."""

    async def action(hub: Any) -> dict[str, Any]:
        return await hub.share.async_start_build()

    await _run_share(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/share/set_consent",
        vol.Required("window"): bool,
    }
)
async def ws_share_set_consent(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Persist the power-window consent (D-14, SHARE-03) and answer null.

    Delegates to the shared ``review_actions.async_set_share_window`` the options
    flow also writes through. It never reloads the entry; the panel re-reads
    ``share/state``, which reports the preview stale when the consent changed.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_set_share_window(hub, msg["window"])

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/share/set_category",
        vol.Required("kind"): vol.In(("device", "candidate")),
        # The target key is ``target_id``, not ``id``: ``id`` is the reserved
        # websocket message id, so a schema key of that name collides with it
        # (owner decision A, 2026-12-08).
        vol.Required("target_id"): SIG,
        vol.Required("category"): vol.In(CATEGORIES),
        vol.Required("expect"): EXPECT,
    }
)
async def ws_share_set_category(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Confirm or change one Share row's category (D-11, D-12) and answer null.

    Delegates to the shared ``review_actions.async_set_share_category``. A category
    outside ``CATEGORIES`` is refused by the schema (``invalid_format``); a
    vanished, stale or no longer confirmed target answers ``conflict`` through
    ``_run_action``. The panel re-reads ``share/state``, which reports the preview
    stale (``category``) when the choice changed after the shown build.
    """

    async def action(hub: Any) -> None:
        await review_actions.async_set_share_category(
            hub, msg["kind"], msg["target_id"], msg["category"], msg["expect"]
        )

    await _run_action(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/share/upload_consent",
        # Only the JSON boolean true is consent: false, 1 and "true" are refused by
        # the schema (invalid_format) and nothing is stored.
        vol.Required("occupants"): vol.All(bool, vol.Equal(True)),
        vol.Required("consent_text_version"): vol.All(int, vol.Range(min=0)),
        vol.Required("schema_version"): vol.All(int, vol.Range(min=0)),
        # endpoint_host is null for an invalid override and the panel echoes it, so a
        # null host must reach async_give_consent and be refused consent_mismatch
        # instead of failing schema validation (review 8d880fc).
        vol.Required("host"): vol.Any(str, None),
    }
)
async def ws_share_upload_consent(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Record the upload consent bound to the endpoint, schema and text the panel showed.

    A write whose echoed text version, schema version or host differs from the
    server's current value is refused ``consent_mismatch`` and records nothing
    (UI-SPEC S44). Never names a payload key ``id`` (reserved by HA).
    """

    async def action(hub: Any) -> dict[str, Any]:
        return await hub.share_upload.async_give_consent(
            consent_text_version=msg["consent_text_version"],
            schema_version=msg["schema_version"],
            host=msg["host"],
        )

    await _run_share(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/share/upload_now",
        vol.Required("build_id"): str,
    }
)
async def ws_share_upload_now(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start one upload of the shown build and answer at once with the running job."""

    async def action(hub: Any) -> dict[str, Any]:
        return await hub.share_upload.async_upload_now(msg["build_id"])

    await _run_share(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/share/upload_revoke"})
async def ws_share_upload_revoke(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Withdraw the upload consent: the ID, the consent and the status are removed at once.

    Idempotent and never refused; no request is made. After the answer nothing is
    sent until a new consent is given (UPL-03, D-10, D-22).
    """

    async def action(hub: Any) -> dict[str, Any]:
        return await hub.share_upload.async_revoke()

    await _run_share(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/share/upload_schedule",
        # Only a JSON boolean: 1 and "true" are refused by the schema.
        vol.Required("enabled"): bool,
    }
)
async def ws_share_upload_schedule(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Turn the weekly upload on or off (UPL-02, UI-SPEC S46).

    Refused ``consent_required`` without a consent or while a renewal is pending.
    Switching it on arms the first slot; switching it off cancels the listener and a
    running scheduled tick. Never named with a payload key ``id`` (reserved by HA).
    """

    async def action(hub: Any) -> dict[str, Any]:
        return await hub.share_upload.async_set_schedule(msg["enabled"])

    await _run_share(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/learning/start"})
async def ws_learning_start(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a learning run through the shared gate and answer the live state (TRAIN-01).

    The schema accepts no field besides ``type``, so a start can never carry a
    consent value (D-12); the handler only calls ``async_request_run("panel")``, the
    same gate the button, the service and the schedule use (D-20). A refused start
    answers ``{ok: false, refused: {code, details}}`` from the closed LEARN_CODES set.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await hub.learning.async_request_run("panel")
        return {"state": learning_state_view(hub)}

    await _run_learning(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/learning/state"})
async def ws_learning_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the Training tab's memory-only read model (D-05).

    No executor job, no Store read and no write: the month figures come from the
    supervisor's non-mutating read.
    """

    async def action(hub: Any) -> dict[str, Any]:
        return {"state": learning_state_view(hub)}

    await _run_learning(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/learning/history"})
async def ws_learning_history(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the last finished runs, newest first (TRAIN-06)."""

    async def action(hub: Any) -> dict[str, Any]:
        return {"runs": learning_history_view(hub)}

    await _run_learning(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/learning/cancel"})
async def ws_learning_cancel(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Cancel a learning run and answer once the job slot is free (TRAIN-04, D-04, D-37).

    The schema accepts no field besides ``type`` (D-12). The answer is built from
    ``async_cancel_run``'s CancelAnswer: ``cancelled`` is true once the run has ended and
    the slot is free, ``requested`` is true when an armed cancel waits for a still-pending
    start (D-37), and both are false when there was nothing to cancel (no run, a refused
    start or another job holding the slot). The handler only calls the supervisor's own
    cancel; it never calls ``async_stop`` and never sets ``_stopped`` (D-09). A refused
    start answers ``{ok: false, refused}`` from the closed LEARN_CODES set through
    ``_run_learning``.
    """

    async def action(hub: Any) -> dict[str, Any]:
        answer = await hub.learning.async_cancel_run()
        return {
            "cancelled": answer == "cancelled",
            "requested": answer == "requested",
            "state": learning_state_view(hub),
        }

    await _run_learning(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/validation/run"})
async def ws_validation_run(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a validation run from the panel (TRAIN-08, D-25).

    The schema accepts no field besides ``type`` (T-20-24). The action refuses
    ``already_running`` synchronously before answering (like
    ``async_start_exclusive_stage``): while any job holds the shared slot or the
    supervisor is stopped the slot lease is refused, so repeated presses cannot
    stack worker jobs (T-20-25). Otherwise it starts ``async_run_validation`` as a
    background task and answers the live state at once through ``_run_learning``
    (whose ``already_running`` is in LEARN_CODES); it never awaits the worker.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await hub.validation.async_start_run()
        return {"state": learning_state_view(hub)}

    await _run_learning(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/settings/learning/state"})
async def ws_settings_learning_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the settings cards' slice of the Training read model (SET-03, D-13).

    The schema accepts no field besides ``type``. A memory-only read: no Store,
    no executor job and no write, so a card's re-read can never move a stored
    value or a token. Each card reads and re-bases only its own section.
    """

    async def action(hub: Any) -> dict[str, Any]:
        return {"state": learning_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/options/save",
        # Only a JSON boolean each: ``"true"`` and ``1`` are refused by the
        # schema (invalid_format) before any action runs, never coerced. Home
        # Assistant's ``cv.boolean`` would accept both, so it is not used here.
        vol.Required(CONF_SHARE_NAMES): bool,
        vol.Required(CONF_TRUNCATION_GUARD): bool,
        vol.Required(CONF_VALIDATE_AFTER_LEARNING): bool,
        vol.Required("expect"): EXPECT,
    }
)
async def ws_settings_options_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save the Learning options and answer the re-based state (SET-03, SET-07, D-13).

    One guarded write through :func:`settings_actions.async_save_options`: the
    section token is compared under the review lock and the three booleans merged
    into the live options. Saving identical values answers ok and writes nothing;
    a token mismatch answers ``conflict`` and writes nothing (D-14). The answer
    carries the new read model (including the new ``expect``), so the card re-bases
    from it rather than from a second read.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_save_options(
            hub,
            {
                CONF_SHARE_NAMES: msg[CONF_SHARE_NAMES],
                CONF_TRUNCATION_GUARD: msg[CONF_TRUNCATION_GUARD],
                CONF_VALIDATE_AFTER_LEARNING: msg[CONF_VALIDATE_AFTER_LEARNING],
            },
            expect=msg["expect"],
        )
        return {"state": learning_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/budget/save",
        **_BUDGET_FIELDS,
        vol.Required("expect"): EXPECT,
    }
)
async def ws_settings_budget_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save the Token and cost limits and answer the re-based state (SET-03, S74).

    One guarded write through :func:`settings_actions.async_save_budget`: the
    numeric range guard runs first, then the cross-field learning rules, then
    the ``budget`` section is merged into the live options under the review lock. A
    value outside its range answers ``value_out_of_range`` on that field, a cost
    limit without both prices answers ``cost_limit_needs_prices`` on the limit, a
    per-call maximum above the run cap answers ``max_tokens_above_run_cap`` on that
    field, and a boolean answers ``invalid_request`` — never coerced, nothing
    written (T-22-14). The answer carries the new read model, so every card
    re-bases from it rather than from a second read.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_save_budget(
            hub,
            {
                CONF_MAX_TOKENS: msg[CONF_MAX_TOKENS],
                CONF_RUN_INPUT_TOKENS: msg[CONF_RUN_INPUT_TOKENS],
                CONF_RUN_OUTPUT_TOKENS: msg[CONF_RUN_OUTPUT_TOKENS],
                CONF_MONTH_INPUT_TOKENS: msg[CONF_MONTH_INPUT_TOKENS],
                CONF_MONTH_OUTPUT_TOKENS: msg[CONF_MONTH_OUTPUT_TOKENS],
                CONF_PRICE_INPUT: msg[CONF_PRICE_INPUT],
                CONF_PRICE_OUTPUT: msg[CONF_PRICE_OUTPUT],
                CONF_MONTH_COST_LIMIT: msg[CONF_MONTH_COST_LIMIT],
            },
            expect=msg["expect"],
        )
        return {"state": learning_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/schedule/save",
        # Bounded strings: the value rules (the mode set, the weekday set, the time
        # shape) belong to the save, which answers value_out_of_range on the field,
        # never the schema's untyped invalid_format. The bounds are the T-22-17
        # DoS guard.
        vol.Required(CONF_SCHEDULE): vol.All(str, vol.Length(min=0, max=16)),
        vol.Required(CONF_SCHEDULE_WEEKDAY): vol.All(str, vol.Length(min=0, max=8)),
        vol.Required(CONF_SCHEDULE_TIME): vol.All(str, vol.Length(min=0, max=8)),
        vol.Required("expect"): EXPECT,
    }
)
async def ws_settings_schedule_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save the Schedule and answer the re-based state (SET-03, S75; TRAIN-07).

    One guarded write through :func:`settings_actions.async_save_schedule`: the
    mode, weekday and time are validated first (a bad value answers
    ``value_out_of_range`` on its field), then the ``schedule`` section is merged
    into the live options under the review lock, which re-arms the schedule with no
    reload (D-07). The answer carries the new read model.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_save_schedule(
            hub,
            {
                CONF_SCHEDULE: msg[CONF_SCHEDULE],
                CONF_SCHEDULE_WEEKDAY: msg[CONF_SCHEDULE_WEEKDAY],
                CONF_SCHEDULE_TIME: msg[CONF_SCHEDULE_TIME],
            },
            expect=msg["expect"],
        )
        return {"state": learning_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/settings/llm/state"})
async def ws_settings_llm_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the LLM endpoint card's read model (SET-01, D-13).

    The schema accepts no field besides ``type``. A memory-only read: no Store,
    no executor job and no write, so a card's re-read can never move a stored
    value or the section token. The key itself is never read here — only the
    ``llm_api_key_set`` boolean (D-09, T-22-19).
    """

    async def action(hub: Any) -> dict[str, Any]:
        return {"state": llm_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/llm/save",
        # The key travels ONLY as ``token`` (Home Assistant's own REDACT_KEYS
        # redacts the websocket debug log by this name, D-09, T-22-19); the field
        # it is stored to is llm_api_key, mapped server-side.
        vol.Required("base_url"): LLM_BASE_URL,
        vol.Required("model"): LLM_MODEL_FIELD,
        vol.Optional("token"): LLM_TOKEN_FIELD,
        vol.Optional("clear_key", default=False): bool,
        vol.Required("expect"): EXPECT,
    }
)
async def ws_settings_llm_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save and test the LLM endpoint (SET-01, D-15).

    One write through :func:`settings_actions.SettingsManager.async_save_llm`: the
    ``llm`` section token is compared under the review lock, ``already_running`` is
    refused while a job runs and the proposed values are probed in a single-flight
    background job. The answer carries the live read model at once (job
    ``running``); the card then polls ``settings/llm/state``. An immediate
    ``invalid_url``/``model_required`` refusal lands on its field, a blank URL with
    an endpoint saved removes all four keys and probes nothing (D-25). Nothing is
    ever saved unless the probe passes.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await hub.settings.async_save_llm(
            {
                "base_url": msg["base_url"],
                "model": msg["model"],
                "token": msg.get("token"),
                "clear_key": msg.get("clear_key", False),
            },
            expect=msg["expect"],
        )
        return {"state": llm_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/consent/grant",
        # The echoed origin and the strict JSON boolean (never a coerced "true").
        vol.Required("endpoint"): CONSENT_ENDPOINT_FIELD,
        vol.Required("names"): bool,
    }
)
async def ws_settings_consent_grant(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Grant LLM learning consent for exactly the displayed endpoint and names (SET-06).

    One shared write through :func:`settings_actions.async_grant_consent` (the same
    function the Repairs consent flow uses, D-16): the echoed origin and names flag
    are compared with the live saved settings under the review lock, and a drift
    refuses ``endpoint_changed`` — after re-running
    ``supervisor._async_check_consent(immediate=True)`` — granting nothing, so the
    panel can never grant for settings other than the ones it showed (T-22-28). The
    answer carries the live LLM read model (the block switches to ``granted``).
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_grant_consent(
            hass,
            hub.entry,
            endpoint=msg["endpoint"],
            names=msg["names"],
        )
        return {"state": llm_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/llm/consent_preview",
        # Both fields optional: the card asks with a draft base URL on its change
        # event, or with the toggled names flag, or with neither (the stored
        # values). No other field is accepted.
        vol.Optional("base_url"): CONSENT_PREVIEW_URL_FIELD,
        vol.Optional("share_names"): bool,
    }
)
async def ws_settings_llm_consent_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer whether a consent-coupled edit would ask for consent again (SET-06, D-16).

    Read-only and memory-only: :func:`settings_actions.consent_preview` compares the
    given values (or the stored ones) with the live consent record. No request
    reaches the endpoint, no token is accepted and nothing is written, so the notice
    a card shows before saving can never probe or block a Save.
    """

    async def action(hub: Any) -> dict[str, Any]:
        return {
            "state": {
                "needs_consent": settings_actions.consent_preview(
                    hass,
                    hub.entry,
                    base_url=msg.get("base_url"),
                    share_names=msg.get("share_names"),
                )
            }
        }

    await _run_settings(hass, connection, msg, action)


def edge_floor_view(hub: Any) -> dict[str, Any]:
    """The edge floor (W) read model: the stored value, the default and bounds."""
    entry = getattr(hub, "entry", None)
    return {
        "min_edge_w": (
            settings.min_edge_w(entry) if entry is not None else DEFAULT_MIN_EDGE_W
        ),
        "default": DEFAULT_MIN_EDGE_W,
        "min": MIN_MIN_EDGE_W,
        "max": MAX_MIN_EDGE_W,
    }


@admin_command({vol.Required("type"): "powerguesser/settings/edge_floor/state"})
async def ws_settings_edge_floor_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the edge floor (W) the next learning run, capture and detector use."""

    async def action(hub: Any) -> dict[str, Any]:
        return {"state": edge_floor_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/edge_floor/save",
        vol.Required(CONF_MIN_EDGE_W): vol.All(
            vol.Coerce(float), vol.Range(min=MIN_MIN_EDGE_W, max=MAX_MIN_EDGE_W)
        ),
    }
)
async def ws_settings_edge_floor_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save the edge floor (W) and answer the state.

    The floor is the smallest step learning, capture and the live detector treat
    as an edge. The default 120 W keeps the behaviour before this option; a
    lower value lets small but clean loads (e.g. a fridge compressor at ~90 W)
    be captured and tracked. Takes effect on the next capture, learning run or
    detector rebuild (no reload needed: the devices read the option when they
    compile their models).
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_save_min_edge_w(hub, msg[CONF_MIN_EDGE_W])
        return {"state": edge_floor_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/settings/phases/state"})
async def ws_settings_phases_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the Phase power card's read model (SET-04, D-13, S77).

    The schema accepts no field besides ``type``. A memory-only read of the saved
    phase ids, the invert flag, the server-built power-sensor choice list and the
    ``phases`` section token: no Store, no executor job and no write, so a card's
    re-read can never move a stored value or the token.
    """

    async def action(hub: Any) -> dict[str, Any]:
        return {"state": phases_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/phases/save",
        # Each id accepts null or a bounded string (a blank select is unmapped);
        # the value rules live in the save, so a bad id answers a typed refusal,
        # never the schema's untyped invalid_format.
        vol.Required("l1"): PHASE_ID_FIELD,
        vol.Required("l2"): PHASE_ID_FIELD,
        vol.Required("l3"): PHASE_ID_FIELD,
        # A strict JSON boolean: ``"true"`` and ``1`` are refused by the schema,
        # never coerced (the admin's explicit checkbox value is what is saved).
        vol.Required("invert"): bool,
        vol.Required("expect"): EXPECT,
    }
)
async def ws_settings_phases_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save the phase mapping and answer the re-based state (SET-04, S77).

    One guarded write through :func:`settings_actions.async_save_phases`: the
    ``phases`` section token is compared under the review lock and the four phase
    keys are merged into the live options with no reload (the update listener
    rebuilds the hub's channels live). The refusals keep the shared phase
    rules' codes and precedence (`duplicate_phase` card-level first, then
    `phase_self_reference`/`phase_is_source` on their field in the fixed
    l1/l2/l3 order), then the D-24 `not_power_sensor` rule for a typed id. Nothing
    is written on any refusal. The answer carries the new read model, so the card
    re-bases from it rather than from a second read.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_save_phases(
            hub,
            {
                CONF_PHASE_L1: msg["l1"],
                CONF_PHASE_L2: msg["l2"],
                CONF_PHASE_L3: msg["l3"],
                CONF_INVERT_PHASES: msg["invert"],
            },
            expect=msg["expect"],
        )
        return {"state": phases_settings_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/settings/phases/check",
        # Optional like the save's ids (a draft mapping the card has not saved
        # yet); each absent field falls back to the stored value.
        vol.Optional("l1"): PHASE_ID_FIELD,
        vol.Optional("l2"): PHASE_ID_FIELD,
        vol.Optional("l3"): PHASE_ID_FIELD,
    }
)
async def ws_settings_phases_check(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Run the live phase-sum check, read-only (SET-04, S77).

    Answers ``{state: {result, phase_w, grid_w}}`` through
    :func:`settings_actions.phase_check`, using the given draft ids or the stored
    ones. It reads the state machine only: it never writes, so it can never block a
    Save, move a section token or change the invert setting (the card's own rule).
    """

    async def action(hub: Any) -> dict[str, Any]:
        entry = getattr(hub, "entry", None)
        mapped = {
            key: value
            for key, value in (
                (CONF_PHASE_L1, msg.get("l1")),
                (CONF_PHASE_L2, msg.get("l2")),
                (CONF_PHASE_L3, msg.get("l3")),
            )
            if value
        }
        if entry is not None:
            # The message carries the WIRE keys (l1/l2/l3) while `mapped` is keyed
            # by the OPTION keys (phase_l1/phase_l2/phase_l3): the two key spaces
            # differ, so a field the card SENT -- `null` included -- is a draft
            # request to clear it and must never fall back to the stored id (S77).
            # Only a field the message omits entirely falls back to the stored
            # value (the schema keeps all three optional).
            for wire, key in (
                ("l1", CONF_PHASE_L1),
                ("l2", CONF_PHASE_L2),
                ("l3", CONF_PHASE_L3),
            ):
                if wire in msg:
                    continue
                stored = settings.option(entry, key)
                if stored:
                    mapped[key] = str(stored)
        result, phase_w, grid_w = settings_actions.phase_check(
            hub.hass, hub, mapped
        )
        return {
            "state": {
                "result": str(result),
                "phase_w": phase_w,
                "grid_w": grid_w,
            }
        }

    await _run_settings(hass, connection, msg, action)


@admin_command({vol.Required("type"): "powerguesser/sessions/state"})
async def ws_sessions_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Answer the Plug sessions card's read model (SET-05, D-23, S78).

    The schema accepts no field besides ``type``. A memory-only read of the running
    and earlier sessions, the candidate/device target choices and the capped
    power-sensor plug list: no Store, no executor job and no write, so a card's
    re-read can never move a stored session or a choice.
    """

    async def action(hub: Any) -> dict[str, Any]:
        return {"state": sessions_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/sessions/start",
        # The plug id, the target value and an optional planned end, each bounded
        # as a DoS guard; the value rules live in the save, so a bad id answers a
        # typed refusal, never the schema's untyped invalid_format.
        vol.Required("plug"): SESSION_PLUG_FIELD,
        vol.Required("target"): SESSION_TARGET_FIELD,
        vol.Optional("end"): SESSION_END_FIELD,
    }
)
async def ws_sessions_start(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Start a plug session and answer the re-based state (SET-05, S78; D-10, D-23, D-24).

    One guarded call through :func:`settings_actions.async_start_session`: the
    shared checks run under the review lock (so two tabs cannot both start
    the same plug, T-22-37), the D-24 power-sensor rule validates the plug, and a
    refusal keeps the shared rule's code on the card's field (plug / target / end).
    Nothing is written on a refusal. The answer carries the new read model, so the
    card re-reads both lists from it rather than from a second read.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_start_session(
            hub, msg["plug"], msg["target"], msg.get("end")
        )
        return {"state": sessions_view(hub)}

    await _run_settings(hass, connection, msg, action)


@admin_command(
    {
        vol.Required("type"): "powerguesser/sessions/end",
        # ``session_id`` (never ``id``: Home Assistant reserves the message's own
        # ``id`` field, so a payload field named ``id`` would be validated as the
        # request id).
        vol.Required("session_id"): SESSION_ID_FIELD,
    }
)
async def ws_sessions_end(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """End a running plug session and answer the re-based state (SET-05, S78; D-11, D-25).

    One guarded call through :func:`settings_actions.async_end_session`: the
    session is looked up and closed under the review lock, and an unknown or
    already ended id answers ``target_gone`` (the code the session rules always
    used, owner decision D-25). There is no expect token (D-23) and nothing is written on a
    refusal. The answer carries the new read model, so the card re-reads both lists.
    """

    async def action(hub: Any) -> dict[str, Any]:
        await settings_actions.async_end_session(hub, msg["session_id"])
        return {"state": sessions_view(hub)}

    await _run_settings(hass, connection, msg, action)


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register every ``powerguesser/*`` command.

    This is the only place commands are registered. Called once per process from
    ``async_setup``.
    """
    websocket_api.async_register_command(hass, ws_info)
    websocket_api.async_register_command(hass, ws_review_list)
    websocket_api.async_register_command(hass, ws_review_candidate)
    websocket_api.async_register_command(hass, ws_review_confirm)
    websocket_api.async_register_command(hass, ws_review_rename)
    websocket_api.async_register_command(hass, ws_review_dismiss)
    websocket_api.async_register_command(hass, ws_review_merge)
    websocket_api.async_register_command(hass, ws_occurrence_dismiss)
    websocket_api.async_register_command(hass, ws_occurrence_restore)
    websocket_api.async_register_command(hass, ws_traces)
    websocket_api.async_register_command(hass, ws_compare)
    websocket_api.async_register_command(hass, ws_devices_list)
    websocket_api.async_register_command(hass, ws_devices_detail)
    websocket_api.async_register_command(hass, ws_devices_report)
    websocket_api.async_register_command(hass, ws_devices_proposal_accept)
    websocket_api.async_register_command(hass, ws_devices_proposal_discard)
    websocket_api.async_register_command(hass, ws_devices_merge_start)
    websocket_api.async_register_command(hass, ws_devices_merge_undo)
    websocket_api.async_register_command(hass, ws_devices_rollback)
    websocket_api.async_register_command(hass, ws_devices_rename)
    websocket_api.async_register_command(hass, ws_capture_state)
    websocket_api.async_register_command(hass, ws_capture_start)
    websocket_api.async_register_command(hass, ws_capture_stop)
    websocket_api.async_register_command(hass, ws_capture_cancel)
    websocket_api.async_register_command(hass, ws_capture_trace)
    websocket_api.async_register_command(hass, ws_capture_residual)
    websocket_api.async_register_command(hass, ws_capture_preview)
    websocket_api.async_register_command(hass, ws_capture_create)
    websocket_api.async_register_command(hass, ws_capture_delete)
    websocket_api.async_register_command(hass, ws_capture_reassign)
    websocket_api.async_register_command(hass, ws_backfill_state)
    websocket_api.async_register_command(hass, ws_backfill_preview)
    websocket_api.async_register_command(hass, ws_backfill_write)
    websocket_api.async_register_command(hass, ws_backfill_remove)
    websocket_api.async_register_command(hass, ws_backfill_cancel)
    websocket_api.async_register_command(hass, ws_share_state)
    websocket_api.async_register_command(hass, ws_share_build)
    websocket_api.async_register_command(hass, ws_share_set_consent)
    websocket_api.async_register_command(hass, ws_share_set_category)
    websocket_api.async_register_command(hass, ws_share_upload_consent)
    websocket_api.async_register_command(hass, ws_share_upload_now)
    websocket_api.async_register_command(hass, ws_share_upload_revoke)
    websocket_api.async_register_command(hass, ws_share_upload_schedule)
    websocket_api.async_register_command(hass, ws_learning_start)
    websocket_api.async_register_command(hass, ws_learning_state)
    websocket_api.async_register_command(hass, ws_learning_history)
    websocket_api.async_register_command(hass, ws_learning_cancel)
    websocket_api.async_register_command(hass, ws_validation_run)
    websocket_api.async_register_command(hass, ws_settings_learning_state)
    websocket_api.async_register_command(hass, ws_settings_options_save)
    websocket_api.async_register_command(hass, ws_settings_budget_save)
    websocket_api.async_register_command(hass, ws_settings_schedule_save)
    websocket_api.async_register_command(hass, ws_settings_llm_state)
    websocket_api.async_register_command(hass, ws_settings_llm_save)
    websocket_api.async_register_command(hass, ws_settings_consent_grant)
    websocket_api.async_register_command(hass, ws_settings_llm_consent_preview)
    websocket_api.async_register_command(hass, ws_settings_phases_state)
    websocket_api.async_register_command(hass, ws_settings_phases_save)
    websocket_api.async_register_command(hass, ws_settings_phases_check)
    websocket_api.async_register_command(hass, ws_sessions_state)
    websocket_api.async_register_command(hass, ws_sessions_start)
    websocket_api.async_register_command(hass, ws_sessions_end)


async def async_setup_panel(hass: HomeAssistant, entry: Any) -> None:
    """Register the static bundle route (once per process) and the panel (D-09).

    Guarded (D-04): a broken install where the bundle cannot be read, or where a
    duplicate panel path raises, must never fail integration setup.
    """
    # Drop an earlier setup's hash first, so ``powerguesser/info`` never reports
    # bytes that can no longer be read (D-09).
    hass.data.pop(DATA_BUNDLE_HASH, None)
    try:
        hash_value = await hass.async_add_executor_job(bundle_hash)
        hass.data[DATA_BUNDLE_HASH] = hash_value
        if not hass.data.get(DATA_STATIC):
            # Single bundle FILE, never the directory (Pitfall 12): nothing else
            # is exposed and no directory index exists.
            await hass.http.async_register_static_paths(
                [StaticPathConfig(STATIC_URL, str(BUNDLE_PATH), cache_headers=False)]
            )
            hass.data[DATA_STATIC] = True
        # Clear a stale registration (idempotent even after a failed unload).
        frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name=WEBCOMPONENT,
            sidebar_title=SIDEBAR_TITLE,
            sidebar_icon=SIDEBAR_ICON,
            module_url=f"{STATIC_URL}?v={hash_value}",
            require_admin=True,
        )
    except (ValueError, RuntimeError, OSError) as err:
        _LOGGER.warning("PowerGuesser panel not registered: %s", err)


@callback
def async_remove_panel(hass: HomeAssistant) -> None:
    """Remove the PowerGuesser sidebar panel (D-09)."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
