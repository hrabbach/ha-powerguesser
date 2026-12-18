"""Consent-gated profile upload: the consent Store and the one outbound POST (Phase 17).

The HA side of the upload path. ``ShareUploadManager`` (``hub.share_upload``) keeps
the upload consent in its own Store (``powerguesser.share_upload``, D-04: never the
LLM ``ConsentStore``), default off. An admin gives the consent bound to the endpoint
origin, the bundle schema version, the consent text version and the power-window
scope (D-07); any drift of those pauses uploads (``renewal``), and the renewal codes
are computed at read time from the current values, never stored.

``_async_post`` is the ONLY outbound request of this module and, with the LLM
client, one of the only two call sites that may reach the network
(``tests/ha/test_network_call_sites.py``). It posts the stored bundle file
``BUFFER_DIR/EXPORT_DIR/<sha>.json.gz`` unchanged, so the posted bytes equal the
bytes the admin download serves and ``X-PG-Sha256`` equals the build id (SHARE-04),
with exactly five headers. The sharing ID is a random uuid4 created at consent and
sent only in ``X-PG-Install`` (D-09). Nothing is logged that contains a body, a
header value or the sharing ID (T-16-05).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
import hashlib
import logging
from pathlib import Path
import re
import secrets
import ssl
from typing import Any, TypedDict
import uuid

import aiohttp
import yarl

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_point_in_time
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
import homeassistant.util.dt as dt_util

from . import settings
from .const import (
    BUFFER_DIR,
    CONF_SHARE_ENDPOINT,
    CONF_SHARE_WINDOW,
    CONSENT_TEXT_VERSION,
    DEFAULT_UPLOAD_ENDPOINT,
    DOMAIN,
    EXPORT_DIR,
    EXPORT_LIMIT_BYTES,
    SHARE_UPLOAD_STORE_KEY,
    SHARE_UPLOAD_STORE_VERSION,
    UPLOAD_CONNECT_TIMEOUT_S,
    UPLOAD_TIMEOUT_S,
    UPLOAD_USER_AGENT,
    UPLOAD_WEEK_S,
)
from .consent import format_origin
from .engine.export.schema import SCHEMA_VERSION
from .engine.model import Problem, Severity
from .issues import IssueReconciler
from .llm_client import endpoint_origin

_LOGGER = logging.getLogger(__name__)

_SHA_RE = re.compile(r"[0-9a-f]{64}")
_BUNDLE_SUFFIX = ".json.gz"
# The receiver answers 204 for an accepted bundle; any other status is a failure here.
_STATUS_ACCEPTED = 204
# At most this many bytes of a response body are read, never logged or returned.
_RESPONSE_READ_BYTES = 1024
# The closed outcome vocabulary of the stored status (D-11 read model).
_OUTCOMES = frozenset({"ok", "failed", "deferred", "skipped_unchanged"})
# A busy collection server (429, 503) defers; it is never a failure (UI-SPEC Q4, OQ-11).
_DEFERRED_STATUSES = frozenset({429, 503})
# The next attempt after a deferral is the server's Retry-After clamped to this range.
_RETRY_MIN_S = 3600
_RETRY_MAX_S = 86400
# A longer digit string than this is far beyond the clamp and is not worth int().
_RETRY_MAX_DIGITS = 12
# The weekly slot grid starts on the first Monday of the epoch (D-18): slot k of an
# install is EPOCH_MONDAY + k weeks + its random offset.
EPOCH_MONDAY = datetime(1970, 1, 5, tzinfo=UTC)
# A scheduled tick that finds the worker slot busy tries again after exactly this (D-20).
_BUSY_DEFER_S = 3600
# One attempt per cycle: a failed scheduled attempt is retried after a day (D-20, OQ-5).
_FAILED_RETRY_S = 86400
# A slot that is already past when HA starts runs after start plus this random delay.
_STARTUP_DELAY_MIN_S = 60
_STARTUP_DELAY_SPREAD_S = 241
# The build failure codes a scheduled tick may record; any other job code is build_failed.
_BUILD_CODES = frozenset({"build_failed", "too_large"})
# The upload_failing Repairs warning is raised from this many failed cycles in a row (D-21).
_UPLOAD_FAILING_AFTER = 3
_ISSUE_UPLOAD_FAILING = "upload_failing"


def _refuse(translation_key: str) -> ServiceValidationError:
    """Build a typed share refusal from its ``share_<code>`` translation key (fixed message)."""
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key=translation_key
    )


class _NotAllowed(Exception):
    """Internal signal: consent no longer allows the request, so none was made."""


@dataclass(frozen=True, slots=True)
class _Attempt:
    """The result of one send: the closed outcome and code, plus what an ok or deferral carries."""

    outcome: str
    code: str | None = None
    ok_bytes: int | None = None
    ok_sha: str | None = None
    retry_after: str | None = None


class ConsentRecord(TypedDict):
    """The upload consent (D-07): what was agreed to, bound to endpoint, schema, text, scope."""

    endpoint_origin: str
    schema_version: int
    consent_text_version: int
    scope_window: bool
    schedule_allowed: bool
    donor_id: str
    given_at: str
    offset_s: int


class UploadStatus(TypedDict):
    """The last upload attempt (read model of the Share page)."""

    last_attempt_at: str | None
    last_outcome: str | None
    last_code: str | None
    last_ok_bytes: int | None
    last_ok_sha: str | None
    failures: int
    next_upload_at: str | None


def next_slot(offset_s: int, now_utc: datetime) -> datetime:
    """The first weekly slot strictly after ``now_utc`` at the install's fixed ``offset_s``.

    Slot k is ``EPOCH_MONDAY + k weeks + offset_s`` (D-18). Pure: the grid is the
    only input besides the two arguments, so the same install always lands on the
    same weekday and time of day while installs spread over the whole week.
    """
    base = EPOCH_MONDAY + timedelta(seconds=offset_s)
    week = timedelta(seconds=UPLOAD_WEEK_S)
    return base + ((now_utc - base) // week + 1) * week


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_aware_iso(value: Any) -> bool:
    """True for a string that parses as a timezone-aware ISO-8601 time."""
    if not isinstance(value, str):
        return False
    parsed = dt_util.parse_datetime(value)
    return parsed is not None and parsed.tzinfo is not None


def _is_opt_iso(value: Any) -> bool:
    return value is None or _is_aware_iso(value)


def _valid_consent(data: Any) -> ConsentRecord | None:
    """Rebuild a stored consent field by field; any malformed field reads as no consent."""
    if not isinstance(data, dict):
        return None
    origin = data.get("endpoint_origin")
    donor_id = data.get("donor_id")
    offset_s = data.get("offset_s")
    if not (isinstance(origin, str) and origin):
        return None
    if not (_is_int(data.get("schema_version")) and _is_int(data.get("consent_text_version"))):
        return None
    if not (
        isinstance(data.get("scope_window"), bool)
        and isinstance(data.get("schedule_allowed"), bool)
    ):
        return None
    if not isinstance(donor_id, str):
        return None
    try:
        if str(uuid.UUID(donor_id)) != donor_id:
            return None
    except ValueError:
        return None
    if not _is_aware_iso(data.get("given_at")):
        return None
    if not (_is_int(offset_s) and 0 <= offset_s < UPLOAD_WEEK_S):
        return None
    return {
        "endpoint_origin": origin,
        "schema_version": int(data["schema_version"]),
        "consent_text_version": int(data["consent_text_version"]),
        "scope_window": data["scope_window"],
        "schedule_allowed": data["schedule_allowed"],
        "donor_id": donor_id,
        "given_at": data["given_at"],
        "offset_s": int(offset_s),
    }


def _valid_status(data: Any) -> UploadStatus | None:
    """Rebuild a stored status field by field, or None when any field is malformed."""
    if not isinstance(data, dict):
        return None
    outcome = data.get("last_outcome")
    code = data.get("last_code")
    ok_bytes = data.get("last_ok_bytes")
    ok_sha = data.get("last_ok_sha")
    failures = data.get("failures")
    if outcome is not None and outcome not in _OUTCOMES:
        return None
    if code is not None and not isinstance(code, str):
        return None
    if ok_bytes is not None and not _is_int(ok_bytes):
        return None
    if ok_sha is not None and not (isinstance(ok_sha, str) and _SHA_RE.fullmatch(ok_sha)):
        return None
    if not (_is_int(failures) and failures >= 0):
        return None
    if not (_is_opt_iso(data.get("last_attempt_at")) and _is_opt_iso(data.get("next_upload_at"))):
        return None
    return {
        "last_attempt_at": data.get("last_attempt_at"),
        "last_outcome": outcome,
        "last_code": code,
        "last_ok_bytes": ok_bytes,
        "last_ok_sha": ok_sha,
        "failures": int(failures),
        "next_upload_at": data.get("next_upload_at"),
    }


def _blank_status() -> UploadStatus:
    return {
        "last_attempt_at": None,
        "last_outcome": None,
        "last_code": None,
        "last_ok_bytes": None,
        "last_ok_sha": None,
        "failures": 0,
        "next_upload_at": None,
    }


class ShareUploadStore:
    """Wrapper around the Home Assistant Store of the upload consent and status.

    ``{"consent": <record> | None, "status": <status> | None}``; the status is None
    exactly when the consent is None. Every write uses ``async_save`` (never
    ``async_delay_save``): a consent or a revoke must hit the disk at once.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._store = Store[dict[str, Any]](
            hass, SHARE_UPLOAD_STORE_VERSION, SHARE_UPLOAD_STORE_KEY
        )
        self._consent: ConsentRecord | None = None
        self._status: UploadStatus | None = None

    @property
    def consent(self) -> ConsentRecord | None:
        """The cached consent record, or None (the default: no consent)."""
        return self._consent

    @property
    def status(self) -> UploadStatus | None:
        """The cached status, None exactly when there is no consent."""
        return self._status

    async def async_load(self) -> None:
        """Load both records; anything malformed reads as no consent (fail closed)."""
        data = await self._store.async_load()
        self._consent = None
        self._status = None
        if not isinstance(data, dict):
            return
        consent = _valid_consent(data.get("consent"))
        status = _valid_status(data.get("status"))
        if consent is None or status is None:
            return
        self._consent = consent
        self._status = status

    async def async_save(self, consent: ConsentRecord, status: UploadStatus) -> None:
        """Replace both records in memory and write them at once.

        Memory is replaced first (so a revoke that lands during the write still wins
        by clearing it), but a failed write rolls memory back to what it held before:
        a consent the user was told failed must never be live (fail closed). The
        rollback applies only while memory still holds exactly what this call set.
        """
        previous = (self._consent, self._status)
        self._consent = consent
        self._status = status
        try:
            await self._store.async_save({"consent": consent, "status": status})
        except Exception:
            if self._consent is consent and self._status is status:
                self._consent, self._status = previous
            raise

    def clear_memory(self) -> None:
        """Drop both records from memory at once (synchronous; the disk write follows)."""
        self._consent = None
        self._status = None

    def set_memory(self, consent: ConsentRecord, status: UploadStatus) -> None:
        """Replace both records in memory at once (synchronous; the disk write follows)."""
        self._consent = consent
        self._status = status

    async def async_persist(self) -> None:
        """Write whatever the memory holds now, with the disk write finishing before return."""
        await self._store.async_save({"consent": self._consent, "status": self._status})


def resolve_endpoint(options: Any) -> str | None:
    """The endpoint upload requests go to, or None when the override is not acceptable.

    The default is the ``DEFAULT_UPLOAD_ENDPOINT`` constant (D-14). An options
    ``share_endpoint`` overrides it only when it is an https URL with a host and no
    userinfo, query or fragment (OQ-3); anything else is None (fail closed: no request
    is ever made with None).
    """
    if CONF_SHARE_ENDPOINT not in options:
        return DEFAULT_UPLOAD_ENDPOINT
    raw = options.get(CONF_SHARE_ENDPOINT)
    if not isinstance(raw, str) or not raw or "?" in raw or "#" in raw:
        return None
    try:
        url = yarl.URL(raw)
    except ValueError:
        return None
    if url.scheme != "https" or not url.host:
        return None
    if url.user is not None or url.password is not None:
        return None
    if url.query_string or url.fragment:
        return None
    return raw


def current_origin(url: str) -> str:
    """The origin ``scheme://host:port`` of ``url`` (the default port filled in)."""
    return format_origin(*endpoint_origin(url))


def renewal_codes(
    consent: ConsentRecord | None,
    *,
    url: str | None,
    schema_version: int,
    text_version: int,
    window_now: bool,
) -> list[str]:
    """The consented values that differ from today's, in the fixed order (D-07).

    ``[]`` without a consent; otherwise the subset of endpoint, schema, text, scope.
    Compared at read time against the current origin (never a stored URL string).
    """
    if consent is None:
        return []
    codes: list[str] = []
    if url is None or current_origin(url) != consent["endpoint_origin"]:
        codes.append("endpoint")
    if consent["schema_version"] != schema_version:
        codes.append("schema")
    if consent["consent_text_version"] != text_version:
        codes.append("text")
    if consent["scope_window"] is not window_now:
        codes.append("scope")
    return codes


def retry_after_seconds(header: str | None, now: datetime) -> int:
    """Seconds until the next attempt after a 429 or 503, from its Retry-After header.

    Digits mean that many seconds; anything else is read as an HTTP date (a naive
    result, as a ``-0000`` zone gives, is taken as UTC). A missing, empty or
    unparsable header means the maximum. The result is clamped to 3600..86400 and
    this never raises, whatever the server sent.
    """
    if not isinstance(header, str) or not header.strip():
        return _RETRY_MAX_S
    text = header.strip()
    if text.isascii() and text.isdigit():
        seconds = int(text) if len(text) <= _RETRY_MAX_DIGITS else _RETRY_MAX_S
    else:
        try:
            when = parsedate_to_datetime(text)
            if when.tzinfo is None:
                when = when.replace(tzinfo=UTC)
            seconds = round((when - now).total_seconds())
        except (TypeError, ValueError, IndexError, OverflowError):
            return _RETRY_MAX_S
    return max(_RETRY_MIN_S, min(_RETRY_MAX_S, seconds))


def _ms(value: str | None) -> int | None:
    """An ISO-8601 string as integer milliseconds (only the read model converts)."""
    if value is None:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    return int(parsed.timestamp() * 1000)


def _read_bundle(path: Path) -> tuple[str, bytes | None]:
    """Read and re-hash the stored bundle (executor); ``(kind, bytes)``.

    ``kind`` is ``ok``, ``missing``, ``too_large`` (bigger than ``EXPORT_LIMIT_BYTES``,
    never read) or ``corrupt`` (the bytes no longer hash to the file's name).
    """
    try:
        if path.stat().st_size > EXPORT_LIMIT_BYTES:
            return "too_large", None
        data = path.read_bytes()
    except OSError:
        return "missing", None
    if len(data) > EXPORT_LIMIT_BYTES:
        return "too_large", None
    if hashlib.sha256(data).hexdigest() != path.name[: -len(_BUNDLE_SUFFIX)]:
        return "corrupt", None
    return "ok", data


async def async_remove_share_upload_data(hass: HomeAssistant) -> None:
    """Remove the upload Store (consent, sharing ID, status) on entry removal."""
    await Store[dict[str, Any]](
        hass, SHARE_UPLOAD_STORE_VERSION, SHARE_UPLOAD_STORE_KEY
    ).async_remove()


class ShareUploadManager:
    """The per-hub upload manager (``hub.share_upload``): one upload at a time."""

    def __init__(self, hass: HomeAssistant, entry: Any, hub: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.hub = hub
        self._store = ShareUploadStore(hass)
        # The manual upload task (Upload now) and the scheduled tick task share one
        # upload slot: while either runs the job is running, Upload now is refused
        # busy and a second POST can never start (review 8d880fc).
        self._task: Any = None
        self._tick_task: Any = None
        # The one held cancel handle of the schedule: the point-in-time listener, the
        # startup handle or the startup delay. Re-arming cancels the previous one.
        self._unsub: CALLBACK_TYPE | None = None
        # The upload manager's OWN reconciler: never the hub's one, whose apply()
        # deletes every issue outside its own desired set (T-17-27).
        self._issues = IssueReconciler(hass, entry)
        self._client_session: aiohttp.ClientSession | None = None

    # -- lifecycle ------------------------------------------------------------

    async def async_load(self) -> None:
        """Load the consent Store (default off: an absent Store is no consent), then arm the schedule."""
        await self._store.async_load()
        await self._async_arm_from_store()
        self._apply_issues()
        # A renewal (an option the consent is bound to changed) pauses the schedule and
        # with it the issue; reverting the option brings both back (the listener re-arms).
        self.entry.async_on_unload(self.entry.add_update_listener(self._async_entry_updated))

    async def async_unload(self) -> None:
        """Cancel the schedule and both upload tasks, awaiting them (before the share manager unloads)."""
        self._cancel_unsub()
        await self._async_cancel_tasks()
        self._issues.clear()

    async def async_wait_upload(self) -> None:
        """Await the running upload and tick tasks (tests and the headless path)."""
        for task in (self._task, self._tick_task):
            if task is not None and not task.done():
                await task

    # -- helpers --------------------------------------------------------------

    @property
    def _session(self) -> aiohttp.ClientSession:
        """The shared HA client session, taken at first use."""
        if self._client_session is None:
            self._client_session = async_get_clientsession(self.hass)
        return self._client_session

    def _manual_running(self) -> bool:
        """True while a manual upload (Upload now) runs."""
        return self._task is not None and not self._task.done()

    def _tick_running(self) -> bool:
        """True while a scheduled tick (its build, then its upload) runs."""
        return self._tick_task is not None and not self._tick_task.done()

    def _upload_running(self) -> bool:
        """True while either upload task holds the one upload slot."""
        return self._manual_running() or self._tick_running()

    async def _async_cancel_tasks(self, *, manual: bool = True) -> None:
        """Cancel the tick (and, unless told not to, the manual upload) and await them.

        A cancelled task writes no status and arms nothing: neither catches
        ``CancelledError``.
        """
        tasks = [self._tick_task]
        if manual:
            tasks.append(self._task)
        for task in tasks:
            if task is not None and not task.done():
                task.cancel()
        for task in tasks:
            if task is not None:
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception as err:  # noqa: BLE001 - a dead task must not abort a withdrawal
                    # The task died on its own error; the awaiting caller (revoke,
                    # schedule off, unload) must still reach its Store write.
                    _LOGGER.warning("Upload task ended with an error: %s", type(err).__name__)
        self._tick_task = None
        if manual:
            self._task = None

    def _cancel_unsub(self) -> None:
        """Cancel the held schedule handle (listener, startup handle or startup delay)."""
        unsub, self._unsub = self._unsub, None
        if unsub is not None:
            unsub()

    def _renewal(self) -> list[str]:
        """Today's drift against the consent (empty without a consent)."""
        return renewal_codes(
            self._store.consent,
            url=resolve_endpoint(settings.options_view(self.entry)),
            schema_version=SCHEMA_VERSION,
            text_version=CONSENT_TEXT_VERSION,
            window_now=settings.option(self.entry, CONF_SHARE_WINDOW, False) is True,
        )

    def _allowed_url(self, *, scheduled: bool = False) -> str:
        """The endpoint when consent is present, current and the endpoint valid, else raise.

        A scheduled send also needs ``schedule_allowed`` to still be True (review
        8d880fc): turning the schedule off while the build runs sends nothing.
        Synchronous: it is called with no await between it and entering the post call.
        """
        url = resolve_endpoint(settings.options_view(self.entry))
        consent = self._store.consent
        if consent is None or url is None or self._renewal():
            raise _NotAllowed
        if scheduled and consent["schedule_allowed"] is not True:
            raise _NotAllowed
        return url

    def _bundle_path(self, build_id: str) -> Path:
        return Path(
            self.hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}{_BUNDLE_SUFFIX}")
        )

    # -- consent --------------------------------------------------------------

    async def async_give_consent(
        self, *, consent_text_version: int, schema_version: int, host: str | None
    ) -> dict[str, Any]:
        """Record a fresh upload consent bound to what the panel showed (UI-SPEC S44).

        Refused ``share_consent_mismatch`` (and nothing recorded) when the echoed
        text version, schema version or host differs from the server's current
        value, or when the endpoint override is not acceptable. Every successful
        consent, a re-consent in the renewal state included, creates a new random
        sharing ID and a new random schedule offset; ``schedule_allowed`` is False
        after any consent (OQ-8, D-10).
        """
        url = resolve_endpoint(settings.options_view(self.entry))
        # A JSON boolean is an int in Python: true must not pass as version 1.
        if (
            not _is_int(consent_text_version)
            or not _is_int(schema_version)
            or consent_text_version != CONSENT_TEXT_VERSION
            or schema_version != SCHEMA_VERSION
            or url is None
            or host != yarl.URL(url).host
        ):
            raise _refuse("share_consent_mismatch")
        consent: ConsentRecord = {
            "endpoint_origin": current_origin(url),
            "schema_version": SCHEMA_VERSION,
            "consent_text_version": CONSENT_TEXT_VERSION,
            "scope_window": settings.option(self.entry, CONF_SHARE_WINDOW, False) is True,
            "schedule_allowed": False,
            "donor_id": str(uuid.uuid4()),
            "given_at": dt_util.utcnow().isoformat(),
            "offset_s": secrets.randbelow(UPLOAD_WEEK_S),
        }
        # A fresh consent never carries a schedule (OQ-8): stop the old one first.
        self._cancel_unsub()
        await self._async_cancel_tasks(manual=False)
        await self._store.async_save(consent, _blank_status())
        self._apply_issues()
        return {"upload": self.state_view(await self.hub.share.async_state_view())}

    async def async_revoke(self) -> dict[str, Any]:
        """Withdraw the consent: nothing is sent after this returns (UPL-03, D-10, D-22).

        The order is the proof. The in-memory consent and status are cleared first
        and synchronously, so the pre-POST re-check of any task that is between its
        awaits refuses from here on. The running upload task is then cancelled and
        awaited: a request already in flight is abandoned and writes no status, and
        no new one starts. Only then is the Store written, and the write has
        finished before the answer. The sharing ID goes with the consent, so a later
        consent creates a new one; there is no separate reset action. Idempotent:
        with no consent the answer is the same empty state.
        """
        self._store.clear_memory()
        self._cancel_unsub()
        try:
            await self._async_cancel_tasks()
        finally:
            # The withdrawal reaches the disk whatever the awaited tasks did.
            await self._store.async_persist()
        self._apply_issues()
        return {"upload": self.state_view(await self.hub.share.async_state_view())}

    # -- the upload -----------------------------------------------------------

    async def async_upload_now(self, build_id: str) -> dict[str, Any]:
        """Start one upload of the shown build and answer at once with the running job.

        The refusals come in this order: ``share_consent_required`` (no consent, an
        invalid endpoint or a non-empty renewal), ``share_upload_busy`` (an upload
        runs), ``share_stale_build`` (the id is not 64 lowercase hex, is not the
        latest build, or the Phase 16 state view reports the preview stale or
        expired). The first two are synchronous, before any await or file read; the
        stale check needs the state view's one executor call, after which consent
        and single-flight are checked again with no await before the task starts.
        """
        self._check_start_allowed()
        if _SHA_RE.fullmatch(build_id) is None:
            raise _refuse("share_stale_build")
        manifest = self.hub.share.latest_manifest()
        if manifest is None or str(manifest.get("build_id")) != build_id:
            raise _refuse("share_stale_build")
        view = await self.hub.share.async_state_view()
        build = view.get("build")
        if (
            build is None
            or build.get("build_id") != build_id
            or view.get("stale") is not None
        ):
            raise _refuse("share_stale_build")
        # An await passed: consent may have been revoked and another upload may have
        # started. Check again, then start with no await in between.
        self._check_start_allowed()
        consent = self._store.consent
        assert consent is not None
        self._task = self.entry.async_create_background_task(
            self.hass,
            self._async_run(build_id, consent["donor_id"]),
            "powerguesser_share_upload",
        )
        return {"job": {"state": "running"}}

    def _check_start_allowed(self) -> None:
        if (
            self._store.consent is None
            or resolve_endpoint(settings.options_view(self.entry)) is None
            or self._renewal()
        ):
            raise _refuse("share_consent_required")
        if self._upload_running():
            raise _refuse("share_upload_busy")

    async def _async_run(self, build_id: str, donor_id: str) -> None:
        """Read the stored bundle and post it, recording the outcome (manual background task)."""
        try:
            attempt = await self._async_attempt(build_id, donor_id, scheduled=False)
            if attempt is None:
                # The pre-POST re-check refused (revoked or drifted): no request was made
                # and nothing is recorded, so the failure counter is untouched.
                return
            if attempt.outcome == "deferred":
                await self._async_record_deferred(
                    donor_id, attempt.code or "http_503", attempt.retry_after
                )
            else:
                await self._async_record(
                    donor_id,
                    attempt.outcome,
                    attempt.code,
                    ok_bytes=attempt.ok_bytes,
                    ok_sha=attempt.ok_sha,
                )
        except asyncio.CancelledError:
            # A revoke or an unload: nothing is written after it.
            raise
        except Exception as err:  # noqa: BLE001 - a failed Store write must not escape the task
            _LOGGER.warning("Profile upload could not be recorded: %s", type(err).__name__)
        finally:
            if self._task is asyncio.current_task():
                self._task = None

    async def _async_attempt(
        self, build_id: str, donor_id: str, *, scheduled: bool
    ) -> _Attempt | None:
        """Read the stored bundle and post it once; the closed outcome, or None when refused.

        None means the pre-POST re-check refused (consent revoked, drifted or, for a
        scheduled send, the schedule turned off) so no request was made. A cancel
        propagates: nothing is returned and nothing is written after it. Every other
        failure maps to a closed code, never to the exception text.
        """
        try:
            kind, data = await self.hass.async_add_executor_job(
                _read_bundle, self._bundle_path(build_id)
            )
            if data is None:
                return _Attempt(
                    "failed", "too_large" if kind == "too_large" else "file_corrupt"
                )
            status, retry_after = await self._async_post(
                data, build_id, donor_id, scheduled=scheduled
            )
            if status == _STATUS_ACCEPTED:
                return _Attempt("ok", ok_bytes=len(data), ok_sha=build_id)
            if status in _DEFERRED_STATUSES:
                return _Attempt("deferred", f"http_{status}", retry_after=retry_after)
            # Any other answer is a failure, a 3xx included (never followed).
            return _Attempt("failed", f"http_{status}")
        except _NotAllowed:
            return None
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            return _Attempt("failed", "timeout")
        except (
            aiohttp.ClientSSLError,
            aiohttp.ClientConnectorCertificateError,
            ssl.SSLError,
        ):
            # Before the generic branches: a TLS alert raised while the response is read
            # can surface as a bare ssl.SSLError, which is also an OSError.
            return _Attempt("failed", "tls")
        except (aiohttp.ClientError, OSError):
            return _Attempt("failed", "connect")
        except Exception as err:  # noqa: BLE001 - any failure is a recorded closed code
            _LOGGER.warning("Profile upload failed: %s", type(err).__name__)
            return _Attempt("failed", "upload_error")

    async def _async_record_deferred(
        self, donor_id: str, code: str, retry_after: str | None
    ) -> None:
        """Record a 429 or 503 as a neutral deferral (never a failure).

        The next attempt time is the clamped Retry-After, stored only when a schedule
        exists, and the listener is armed to it; a manual-only consent keeps no next time
        (the panel shows the code).
        """
        now = dt_util.utcnow()
        consent = self._store.consent
        next_at: str | None = None
        if consent is not None and consent["schedule_allowed"]:
            delay = retry_after_seconds(retry_after, now)
            next_at = (now + timedelta(seconds=delay)).isoformat()
        await self._async_record(donor_id, "deferred", code, next_at=next_at)
        # The stored next time and the armed listener must agree: arm the stored time,
        # unless the schedule stopped or paused while the request was in flight.
        if next_at is not None and self._tick_state(donor_id) == "run":
            status = self._store.status
            when = (
                dt_util.parse_datetime(status["next_upload_at"])
                if status is not None and status["next_upload_at"] is not None
                else None
            )
            if when is not None:
                self._arm(when)

    async def _async_post(
        self, data: bytes, sha: str, donor_id: str, *, scheduled: bool = False
    ) -> tuple[int, str | None]:
        """The ONLY outbound request: post the stored bundle bytes, return status and Retry-After.

        The Retry-After header value is read only for a deferral status (429, 503).

        Consent, drift and the endpoint are re-checked synchronously right before the
        call is entered (no await in between), so no new request starts once the check
        fails; a revoke that lands while a request is already in flight is handled by
        the caller cancelling and awaiting the task. Exactly five headers are passed
        (OQ-4); redirects are never followed and the timeout is explicit. At most
        1024 bytes of the response body are read, never logged or returned.
        """
        url = self._allowed_url(scheduled=scheduled)
        timeout = aiohttp.ClientTimeout(
            total=UPLOAD_TIMEOUT_S, sock_connect=UPLOAD_CONNECT_TIMEOUT_S
        )
        async with self._session.post(
            url,
            data=data,
            headers={
                "Content-Type": "application/gzip",
                "X-PG-Schema": str(SCHEMA_VERSION),
                "X-PG-Install": donor_id,
                "X-PG-Sha256": sha,
                "User-Agent": UPLOAD_USER_AGENT,
            },
            allow_redirects=False,
            timeout=timeout,
        ) as resp:
            await resp.content.read(_RESPONSE_READ_BYTES)
            status = int(resp.status)
            _LOGGER.debug("Profile upload answered status %d", status)
            retry_after = (
                resp.headers.get("Retry-After") if status in _DEFERRED_STATUSES else None
            )
            return status, retry_after

    async def _async_record(
        self,
        donor_id: str,
        outcome: str,
        code: str | None,
        *,
        ok_bytes: int | None = None,
        ok_sha: str | None = None,
        next_at: str | None = None,
    ) -> None:
        """Write the attempt's outcome, only while the consent it ran under is still held.

        ``ok`` and ``skipped_unchanged`` reset the failure counter, ``deferred`` leaves
        it as it is, every other outcome adds one. ``next_at`` replaces the stored next upload time when
        given, otherwise the stored one is kept.
        """
        consent = self._store.consent
        previous = self._store.status
        if consent is None or previous is None or consent["donor_id"] != donor_id:
            return
        if outcome in ("ok", "skipped_unchanged"):
            failures = 0
        elif outcome == "deferred":
            failures = previous["failures"]
        else:
            failures = previous["failures"] + 1
        status: UploadStatus = {
            "last_attempt_at": dt_util.utcnow().isoformat(),
            "last_outcome": outcome,
            "last_code": code,
            "last_ok_bytes": ok_bytes if outcome == "ok" else previous["last_ok_bytes"],
            "last_ok_sha": ok_sha if outcome == "ok" else previous["last_ok_sha"],
            "failures": failures,
            "next_upload_at": next_at if next_at is not None else previous["next_upload_at"],
        }
        await self._store.async_save(consent, status)
        self._apply_issues()

    # -- the Repairs warning --------------------------------------------------

    @callback
    def _apply_issues(self) -> None:
        """Reconcile the upload_failing warning with the stored failure counter (D-21).

        Raised while the schedule is on, the consent is valid (no renewal pending) and
        three or more cycles failed in a row; every other state deletes it, so a
        success, a skip, a revoke, turning the schedule off and a renewal pause all
        clear it. Deferrals never raise it: they leave the counter alone.
        """
        consent = self._store.consent
        status = self._store.status
        problems: list[Problem] = []
        if (
            consent is not None
            and status is not None
            and consent["schedule_allowed"] is True
            and status["failures"] >= _UPLOAD_FAILING_AFTER
            and not self._renewal()
        ):
            problems.append(
                Problem(
                    issue_id=_ISSUE_UPLOAD_FAILING,
                    kind=_ISSUE_UPLOAD_FAILING,
                    severity=Severity.WARNING,
                    translation_key=_ISSUE_UPLOAD_FAILING,
                    placeholders={
                        "count": str(status["failures"]),
                        "code": status["last_code"] or "unknown",
                    },
                )
            )
        self._issues.apply(problems)

    async def _async_entry_updated(self, _hass: HomeAssistant, _entry: Any) -> None:
        """An option changed: reconcile the warning and, when a renewal cleared, re-arm the schedule.

        A tick that fired during a renewal stored no next time and armed nothing
        (D-07). When the option is reverted the consent is valid again, so the
        weekly slot is armed here instead of waiting for the next HA restart.
        """
        self._apply_issues()
        consent = self._store.consent
        status = self._store.status
        if (
            consent is None
            or status is None
            or consent["schedule_allowed"] is not True
            or self._renewal()
            or self._unsub is not None
            or self._tick_running()
        ):
            return
        when = next_slot(consent["offset_s"], dt_util.utcnow())
        try:
            await self._store.async_save(consent, {**status, "next_upload_at": when.isoformat()})
        except Exception as err:  # noqa: BLE001 - an option listener must not raise
            _LOGGER.warning("Upload schedule could not be re-armed: %s", type(err).__name__)
            return
        current = self._store.consent
        if (
            current is not None
            and current["donor_id"] == consent["donor_id"]
            and current["schedule_allowed"] is True
            and not self._renewal()
        ):
            self._arm(when)

    # -- the schedule ---------------------------------------------------------

    async def async_set_schedule(self, enabled: bool) -> dict[str, Any]:
        """Turn the weekly upload on or off (UPL-02, D-18, D-22, UI-SPEC S46).

        Refused ``share_consent_required`` without a consent or while a renewal is
        pending. On: ``schedule_allowed`` becomes True, ``next_upload_at`` the first
        slot after now and one point-in-time listener is armed. Off: the in-memory
        state changes first and synchronously (no schedule, no next time, failures
        0), then the listener is cancelled, then a running tick is cancelled and
        awaited, so a scheduled build that is still running sends nothing and arms
        nothing. A manual upload is left alone: it was consented without the schedule.
        """
        consent = self._store.consent
        status = self._store.status
        if consent is None or status is None or self._renewal():
            raise _refuse("share_consent_required")
        donor_id = consent["donor_id"]
        if enabled:
            when = next_slot(consent["offset_s"], dt_util.utcnow())
            on_consent: ConsentRecord = {**consent, "schedule_allowed": True}
            on_status: UploadStatus = {**status, "next_upload_at": when.isoformat()}
            await self._store.async_save(on_consent, on_status)
            current = self._store.consent
            if (
                current is not None
                and current["donor_id"] == donor_id
                and current["schedule_allowed"] is True
            ):
                self._arm(when)
        else:
            off_consent: ConsentRecord = {**consent, "schedule_allowed": False}
            off_status: UploadStatus = {**status, "next_upload_at": None, "failures": 0}
            self._store.set_memory(off_consent, off_status)
            self._cancel_unsub()
            await self._async_cancel_tasks(manual=False)
            await self._store.async_persist()
        self._apply_issues()
        return {"upload": self.state_view(await self.hub.share.async_state_view())}

    async def _async_arm_from_store(self) -> None:
        """Arm the schedule from the stored consent and next time (at load).

        A past next time runs after HA has started plus a random 60-300 s delay,
        never inline during setup (D-18, T-17-26). The held cancel handle is the one
        ``async_at_started`` returns while HA is still starting; when HA is already
        running it runs ``_on_started`` synchronously, which stores the delay handle,
        and returns a no-op that must not overwrite it (HA helpers/start.py).
        """
        consent = self._store.consent
        status = self._store.status
        if consent is None or status is None or consent["schedule_allowed"] is not True:
            return
        stored = status["next_upload_at"]
        when = dt_util.parse_datetime(stored) if stored is not None else None
        if when is None:
            if self._renewal():
                return
            when = next_slot(consent["offset_s"], dt_util.utcnow())
            await self._store.async_save(consent, {**status, "next_upload_at": when.isoformat()})
        if when <= dt_util.utcnow():
            self._unsub = None
            handle = async_at_started(self.hass, self._on_started)
            if self._unsub is None:
                self._unsub = handle
        else:
            self._arm(when)

    def _arm(self, when: datetime) -> None:
        """Hold exactly one point-in-time listener at ``when``; re-arming cancels the old one."""
        self._cancel_unsub()
        self._unsub = async_track_point_in_time(self.hass, self._on_slot, when)

    @callback
    def _on_started(self, _hass: HomeAssistant) -> None:
        """HA has started: run the past-due slot after a random 60-300 s delay."""
        delay = _STARTUP_DELAY_MIN_S + secrets.randbelow(_STARTUP_DELAY_SPREAD_S)
        self._unsub = async_call_later(self.hass, delay, self._on_slot)

    @callback
    def _on_slot(self, _now: datetime) -> None:
        """The slot fired: start the tick as the tracked task, or defer behind a manual upload."""
        self._unsub = None
        consent = self._store.consent
        if consent is None or consent["schedule_allowed"] is not True:
            return
        if self._tick_running():
            return
        self._tick_task = self.entry.async_create_background_task(
            self.hass,
            self._async_tick_task(defer_only=self._manual_running()),
            "powerguesser_share_upload_tick",
        )

    def _tick_state(self, donor_id: str) -> str:
        """``run`` while the consent, its schedule and the terms hold, ``paused`` on drift, else ``stop``."""
        consent = self._store.consent
        if (
            consent is None
            or consent["donor_id"] != donor_id
            or consent["schedule_allowed"] is not True
        ):
            return "stop"
        return "paused" if self._renewal() else "run"

    async def _async_tick_task(self, *, defer_only: bool) -> None:
        """The tracked tick task: one scheduled cycle, or a one-hour deferral behind a manual upload."""
        try:
            consent = self._store.consent
            if consent is None or consent["schedule_allowed"] is not True:
                return
            donor_id = consent["donor_id"]
            if defer_only:
                # A manual upload holds the slot: no outcome, no failure, one hour later.
                await self._async_schedule_next(
                    donor_id, dt_util.utcnow() + timedelta(seconds=_BUSY_DEFER_S)
                )
                return
            try:
                await self._async_tick_cycle(donor_id)
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - an unexpected fault is a recorded failure
                _LOGGER.warning("Scheduled profile upload failed: %s", type(err).__name__)
                try:
                    await self._async_finish(donor_id, "failed", "upload_error")
                except asyncio.CancelledError:
                    raise
                except Exception as finish_err:  # noqa: BLE001 - the task must not die on a failed write
                    _LOGGER.warning(
                        "Scheduled profile upload could not be recorded: %s",
                        type(finish_err).__name__,
                    )
        finally:
            if self._tick_task is asyncio.current_task():
                self._tick_task = None

    async def _async_tick_cycle(self, donor_id: str) -> None:
        """Build through the share manager's niced worker stage, then upload the new file (D-18..D-20)."""
        if self._renewal():
            # D-07: the schedule pauses; a re-consent starts again with it off.
            await self._async_set_next(donor_id, None)
            return
        try:
            await self.hub.share.async_start_build()
        except ServiceValidationError as err:
            await self._async_after_refused_build(donor_id, err.translation_key)
            return
        await self._async_wait_build()
        state = self._tick_state(donor_id)
        if state == "paused":
            await self._async_set_next(donor_id, None)
            return
        if state == "stop":
            return
        # The job before the manifest: a failed rebuild keeps the older manifest, whose
        # file must never be uploaded in its place.
        job = self.hub.share.last_job()
        if job is not None and job.get("state") == "failed":
            code = job.get("code")
            await self._async_finish(
                donor_id, "failed", code if code in _BUILD_CODES else "build_failed"
            )
            return
        manifest = self.hub.share.latest_manifest()
        status = self._store.status
        if manifest is None or status is None:
            await self._async_finish(donor_id, "failed", "build_failed")
            return
        sha = str(manifest.get("build_id"))
        if status["last_ok_sha"] == sha:
            # D-19: nothing changed since the last accepted upload; send nothing.
            await self._async_finish(donor_id, "skipped_unchanged", None)
            return
        attempt = await self._async_attempt(sha, donor_id, scheduled=True)
        if attempt is None:
            if self._tick_state(donor_id) == "paused":
                await self._async_set_next(donor_id, None)
            return
        await self._async_finish(
            donor_id,
            attempt.outcome,
            attempt.code,
            ok_bytes=attempt.ok_bytes,
            ok_sha=attempt.ok_sha,
            retry_after=attempt.retry_after,
        )

    async def _async_after_refused_build(self, donor_id: str, translation_key: str | None) -> None:
        """The build was refused at its start: a busy worker defers an hour, an empty profile skips."""
        now = dt_util.utcnow()
        consent = self._store.consent
        if translation_key == "share_already_running":
            # D-20: never queue behind learning; no outcome and no failure.
            await self._async_schedule_next(donor_id, now + timedelta(seconds=_BUSY_DEFER_S))
        elif translation_key == "share_empty_profile" and consent is not None:
            await self._async_schedule_next(donor_id, next_slot(consent["offset_s"], now))
        else:
            await self._async_finish(donor_id, "failed", "build_failed")

    async def _async_wait_build(self) -> None:
        """Wait for the running build without ever cancelling it.

        The wait is shielded: cancelling the tick (schedule off, revoke, unload) must
        not cancel the build's wrapper, whose cancel would leave the share job stuck
        as running.
        """
        waiter = self.entry.async_create_background_task(
            self.hass, self.hub.share.async_wait_build(), "powerguesser_share_upload_wait"
        )
        await asyncio.shield(waiter)

    async def _async_set_next(self, donor_id: str, next_at: str | None) -> None:
        """Store a new next upload time only (no outcome, failures unchanged)."""
        consent = self._store.consent
        status = self._store.status
        if consent is None or status is None or consent["donor_id"] != donor_id:
            return
        await self._store.async_save(consent, {**status, "next_upload_at": next_at})
        self._apply_issues()

    async def _async_schedule_next(self, donor_id: str, when: datetime) -> None:
        """Store the next time, then arm it while the schedule still stands."""
        await self._async_set_next(donor_id, when.isoformat())
        if self._tick_state(donor_id) == "run":
            self._arm(when)

    async def _async_finish(
        self,
        donor_id: str,
        outcome: str,
        code: str | None,
        *,
        ok_bytes: int | None = None,
        ok_sha: str | None = None,
        retry_after: str | None = None,
    ) -> None:
        """Record the tick's outcome and arm the next time, only while the schedule is still on.

        ok and skipped_unchanged go to the next weekly slot, a failure to now plus 24 h
        (one attempt per cycle, OQ-5) and a deferral to now plus the clamped
        Retry-After. The Store is saved before the listener is armed.
        """
        consent = self._store.consent
        if (
            consent is None
            or consent["donor_id"] != donor_id
            or consent["schedule_allowed"] is not True
        ):
            return
        now = dt_util.utcnow()
        if outcome in ("ok", "skipped_unchanged"):
            when = next_slot(consent["offset_s"], now)
        elif outcome == "failed":
            when = now + timedelta(seconds=_FAILED_RETRY_S)
        else:
            when = now + timedelta(seconds=retry_after_seconds(retry_after, now))
        await self._async_record(
            donor_id, outcome, code, ok_bytes=ok_bytes, ok_sha=ok_sha, next_at=when.isoformat()
        )
        if self._tick_state(donor_id) == "run":
            self._arm(when)

    # -- read model -----------------------------------------------------------

    def diagnostics_source(self) -> dict[str, Any] | None:
        """The values a diagnostics dump may copy, or None without a consent (D-11).

        Never any part of the sharing ID (its first 8 characters are the removal
        credential, and diagnostics get attached to public issues).
        ``endpoint_origin`` is the consented origin as stored; diagnostics shows it only when it is the default origin.
        """
        consent = self._store.consent
        if consent is None:
            return None
        status = self._store.status
        return {
            "endpoint_origin": consent["endpoint_origin"],
            "schema_version": consent["schema_version"],
            "consent_text_version": consent["consent_text_version"],
            "scope_window": consent["scope_window"],
            "schedule_allowed": consent["schedule_allowed"],
            "failures": status["failures"] if status is not None else 0,
            "last_outcome": status["last_outcome"] if status is not None else None,
            "last_code": status["last_code"] if status is not None else None,
        }

    def state_view(self, share_view: dict[str, Any]) -> dict[str, Any]:
        """The ``upload`` object of ``share/state`` (UI-SPEC "Data the panel needs").

        Only the first 8 characters of the sharing ID and of the last accepted build
        id leave the server (D-11); ISO strings become integer milliseconds here
        and nowhere else.
        """
        url = resolve_endpoint(settings.options_view(self.entry))
        consent = self._store.consent
        status = self._store.status
        build = share_view.get("build")
        consent_view: dict[str, Any] | None = None
        if consent is not None:
            consent_view = {
                "given_at_ms": _ms(consent["given_at"]),
                "id8": consent["donor_id"][:8],
                "scope_window": consent["scope_window"],
                "schedule": consent["schedule_allowed"],
            }
        status_view: dict[str, Any] | None = None
        if status is not None:
            ok_sha = status["last_ok_sha"]
            status_view = {
                "last_attempt_ms": _ms(status["last_attempt_at"]),
                "last_outcome": status["last_outcome"],
                "last_code": status["last_code"],
                "last_ok_bytes": status["last_ok_bytes"],
                "last_ok_sha8": ok_sha[:8] if ok_sha is not None else None,
                "failures": status["failures"],
                "next_at_ms": _ms(status["next_upload_at"]),
            }
        return {
            "endpoint_host": yarl.URL(url).host if url is not None else None,
            "schema_version": SCHEMA_VERSION,
            "consent": consent_view,
            "renewal": self._renewal(),
            "status": status_view,
            "preview_uploaded": (
                build is not None
                and status is not None
                and status["last_ok_sha"] is not None
                and build.get("build_id") == status["last_ok_sha"]
            ),
            "job": {"state": "running"} if self._upload_running() else None,
        }
