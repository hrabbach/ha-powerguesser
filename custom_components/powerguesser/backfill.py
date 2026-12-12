"""History back-fill manager (Phase 15, Plan 15-01; D-02 amended, D-08, D-09, D-19).

The HA side of back-fill: eligibility, first-live-hour and unit reads on the
recorder executor, the preview cache (outside the learning root, D-09 amended),
the write (zero-based import plus ``async_adjust_statistics(+T)`` from
``first_live_hour``, D-02 amended), and the ``powerguesser.backfill`` Store
record (D-19). The recorder seam functions are module level so 15-02/15-03 reuse
them; the spike skill's ``statistics-write-remove.md`` is authoritative for every
recorder call. The manager never imports a row the user was not shown: the write
imports only the cached preview rows for that device and token and never re-runs
the replay (BKF-02).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import asyncio
import contextlib
import hashlib
import json
import logging
import math
from pathlib import Path
from typing import Any

from homeassistant.components.recorder import get_instance, is_entity_recorded
from homeassistant.components.recorder.statistics import (
    async_import_statistics,
    get_metadata,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from . import energy_prefs, review_actions
from .review_store import resolve_session_target
from .const import (
    BACKFILL_DIR,
    BACKFILL_STORE_KEY,
    BACKFILL_STORE_VERSION,
    BUFFER_DIR,
    BUFFER_FILE,
    DOMAIN,
)
from .engine.backfill import backfill_window, window_start_ms
from .engine.buffer import RETENTION_DAYS
from .engine.learning.digest import canonical_json
from .engine.reader import gross_bounds, open_readonly

_LOGGER = logging.getLogger(__name__)

_HOUR_MS = 3_600_000


class BackfillConflict(Exception):
    """A stale token, a moved first live hour or an expired cache (Plan 15-01).

    Raised by :meth:`BackfillManager.async_write` when the cached preview no
    longer matches the device; the websocket layer maps it to ``conflict``.
    """


def _refuse(code: str) -> ServiceValidationError:
    """Build a typed back-fill refusal: translation key ``backfill_<code>``."""
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key=f"backfill_{code}"
    )


def _hour_floor_ms(ms: int) -> int:
    return (int(ms) // _HOUR_MS) * _HOUR_MS


async def _await_task_suppressing_foreign_cancel(task: asyncio.Task[Any]) -> None:
    """Await ``task``, suppressing only a cancellation aimed at *that* task.

    ``contextlib.suppress(asyncio.CancelledError)`` also swallows a cancellation
    of the CALLING task, so an unload that cancels the caller would be silently
    ignored. Re-raise when the current task is itself being cancelled (its
    ``cancelling()`` count is above zero); suppress only the ``CancelledError``
    raised because ``task`` was cancelled (D-08, review !38).
    """
    try:
        await task
    except asyncio.CancelledError:
        current = asyncio.current_task()
        cancelling = (
            current.cancelling()
            if current is not None and hasattr(current, "cancelling")
            else 0
        )
        if cancelling > 0:
            raise


async def _query_statistics(
    hass: HomeAssistant,
    eid: str,
    start: Any,
    end: Any,
    period: str,
    types: set[str],
) -> list[dict[str, Any]]:
    """One ``statistics_during_period`` read on the recorder executor (units kWh)."""

    def _run() -> list[dict[str, Any]]:
        res = statistics_during_period(
            hass, start, end, {eid}, period, {eid: "kWh"}, types
        )
        return res.get(eid, [])

    return await get_instance(hass).async_add_executor_job(_run)


async def async_live_start(
    hass: HomeAssistant, eid: str, window_start: int
) -> tuple[bool, Any]:
    """Return ``(covered, first_live_hour)`` for a device's energy statistic.

    ``covered`` is true when an hourly row starts at or before the window start's
    UTC hour ``W`` (one hour query from the epoch to ``W + 1 h``): an older live
    chain exists (for example an install older than 90 days with a recorder gap
    across the window start), and a zero-based import after it would put a
    negative bar at the first back-filled hour. ``first_live_hour`` is the UTC
    hour floor of ``min(earliest 5minute start, earliest hour start)`` over rows
    starting at or after ``W``; it is returned only when an hour row starts exactly
    at it (no live row yet, only 5-minute rows, or a first live hour that has not
    compiled → ``None``).
    """
    w_ms = _hour_floor_ms(window_start)
    w_sec = w_ms / 1000.0
    epoch = dt_util.utc_from_timestamp(0)
    end_w = dt_util.utc_from_timestamp(w_ms / 1000.0 + 3600.0)
    pre = await _query_statistics(hass, eid, epoch, end_w, "hour", {"sum"})
    covered = any(float(row["start"]) <= w_sec for row in pre)

    start_w = dt_util.utc_from_timestamp(w_ms / 1000.0)
    rows_short = await _query_statistics(hass, eid, start_w, None, "5minute", {"sum"})
    rows_hour = await _query_statistics(hass, eid, start_w, None, "hour", {"sum"})
    starts = [float(r["start"]) for r in rows_short] + [float(r["start"]) for r in rows_hour]
    if not starts:
        return covered, None
    first_ms = _hour_floor_ms(int(min(starts) * 1000))
    first_sec = first_ms / 1000.0
    if not any(float(r["start"]) == first_sec for r in rows_hour):
        return covered, None
    return covered, dt_util.utc_from_timestamp(first_ms / 1000.0)


async def async_statistic_unit(hass: HomeAssistant, eid: str) -> str:
    """Return the statistic's stored unit; refuse a unit ``EnergyConverter`` rejects.

    Accepts every energy unit ``EnergyConverter`` knows (kWh, Wh, MWh, J, MJ, ...)
    and raises ``unit_unsupported`` for any other (an empty or unknown unit). The
    write converts each kWh sum into this unit with the recorder's own converter
    (no 1000x seam, Pitfall 8). It runs before any Store or recorder change, so a
    re-run refused for its unit has changed nothing (T-15-11, T-15-26).
    """

    def _run() -> str:
        found = get_metadata(hass, statistic_ids={eid})
        meta = found.get(eid)
        if meta is None:
            return ""
        data = meta[1]
        return str(data.get("unit_of_measurement") or "")

    unit = await hass.async_add_executor_job(_run)
    if unit not in EnergyConverter.VALID_UNITS:
        raise _refuse("unit_unsupported")
    return unit


async def async_seam_probe(
    hass: HomeAssistant, eid: str, first_live_hour: Any
) -> dict[str, Any] | None:
    """The hour row starting exactly at ``first_live_hour`` (never-purged, D-23).

    Always that hourly row: hourly rows are never purged, while 5-minute rows go
    after about 10 days, and an hour compile can land between a write and a later
    remove. Every later verify or recovery re-queries exactly this row.
    """
    probe_sec = float(first_live_hour.timestamp())
    end = dt_util.utc_from_timestamp(probe_sec + 3600.0)
    rows = await _query_statistics(
        hass, eid, first_live_hour, end, "hour", {"sum"}
    )
    for row in rows:
        if float(row["start"]) == probe_sec:
            return {"period": "hour", "start_ms": int(probe_sec * 1000), "sum": float(row.get("sum") or 0.0)}
    return None


async def async_import_and_shift(
    hass: HomeAssistant,
    eid: str,
    rows: list[dict[str, Any]],
    first_live_hour: Any,
    shift_kwh: float,
    unit: str,
) -> None:
    """Import the zero-based rows, shift the live chain by ``+T``, then drain.

    Reuses ``get_metadata`` verbatim for the metadata, calls
    ``async_import_statistics``, then queues ``async_adjust_statistics(eid,
    first_live_hour, shift_kwh, "kWh")`` back to back with no await between them,
    then awaits ``async_block_till_done``. ``unit`` comes from
    :func:`async_statistic_unit` (kWh here; 15-02 adds the Wh conversion).
    """

    def _meta() -> dict[str, Any] | None:
        found = get_metadata(hass, statistic_ids={eid})
        meta = found.get(eid)
        return dict(meta[1]) if meta is not None else None

    metadata = await get_instance(hass).async_add_executor_job(_meta)
    if metadata is None:
        raise _refuse("entity_missing")
    if unit != "kWh":
        # Convert each kWh sum into the statistic's own unit (Pitfall 8): a
        # Wh-overridden statistic would otherwise get a 1000x seam.
        rows = [
            {**row, "sum": EnergyConverter.convert(float(row["sum"]), "kWh", unit)}
            for row in rows
        ]
    async_import_statistics(hass, metadata, rows)
    get_instance(hass).async_adjust_statistics(eid, first_live_hour, shift_kwh, "kWh")
    await get_instance(hass).async_block_till_done()


async def async_verify_written(
    hass: HomeAssistant,
    eid: str,
    rows: list[list[float]],
    first_live_hour: Any,
    probe: Mapping[str, Any] | None,
    shift_kwh: float,
) -> bool:
    """Read back the write: row count, no negative change, the seam shift landed.

    Returns False (never raises) on any mismatch, so the manager refuses with
    ``verify_failed`` and leaves the record ``"writing"``. "Nothing changed" is a
    failure (a stale id makes import and adjust silent no-ops).
    """
    if not rows:
        return False
    range_start_sec = float(rows[0][0]) / 1000.0
    seam_sec = float(first_live_hour.timestamp())
    start = dt_util.utc_from_timestamp(range_start_sec - 3600.0)
    end = dt_util.utc_from_timestamp(seam_sec + 7200.0)
    window = await _query_statistics(hass, eid, start, end, "hour", {"change", "sum"})
    backfilled = [
        r for r in window if range_start_sec - 1e-6 <= float(r["start"]) < seam_sec
    ]
    if len(backfilled) != len(rows):
        return False
    for r in window:
        change = r.get("change")
        if change is not None and float(change) < -1e-9:
            return False
    if probe is None:
        return False
    probe_sec = float(probe["start_ms"]) / 1000.0
    probe_end = dt_util.utc_from_timestamp(probe_sec + 3600.0)
    probe_start = dt_util.utc_from_timestamp(probe_sec)
    seam_rows = await _query_statistics(
        hass, eid, probe_start, probe_end, "hour", {"sum"}
    )
    for r in seam_rows:
        if float(r["start"]) == probe_sec:
            rose = float(r.get("sum") or 0.0) - float(probe["sum"])
            return abs(rose - float(shift_kwh)) < 1e-6
    return False


def shift_landed(
    probe_at_write: Mapping[str, Any] | None,
    probe_now: Mapping[str, Any] | None,
    shift_kwh: float,
) -> bool | None:
    """Did ``+T`` land on the probe row? ``True`` / ``False`` / ``None`` (ambiguous).

    ``probe_now`` is always the same hourly row as ``probe_at_write``: the row at
    the record's ``first_live_hour_ms``, re-queried exactly through
    :func:`async_seam_probe`. A compiled hourly row's sum changes only through an
    adjust and is never purged, so the delta is exactly ``0`` or ``T``: ``True``
    when within 1e-6 of ``shift_kwh``, ``False`` when within 1e-6 of 0, ``None``
    otherwise (then the remove refuses ``verify_failed`` and changes nothing).
    """
    if probe_at_write is None or probe_now is None:
        return None
    delta = float(probe_now.get("sum") or 0.0) - float(probe_at_write.get("sum") or 0.0)
    if abs(delta - float(shift_kwh)) < 1e-6:
        return True
    if abs(delta) < 1e-6:
        return False
    return None


async def async_clear_and_unshift(
    hass: HomeAssistant,
    eid: str,
    range_start_ms: int,
    first_live_hour: Any,
    shift_kwh: float,
    *,
    unshift: bool,
) -> None:
    """Clear ``[range_start, first_live_hour)`` and, when ``unshift``, adjust ``-T``.

    ``Recorder.async_clear_statistics([eid], start_time=..., end_time=..., on_done=cb)``
    is queued with BOTH bounds (a one-sided range raises ``ValueError`` in HA); the
    ``on_done`` callback runs on the recorder thread and hops back with
    ``hass.loop.call_soon_threadsafe`` to set an asyncio.Event. When ``unshift`` is
    true, ``async_adjust_statistics(eid, first_live_hour, -shift_kwh, "kWh")`` is
    queued straight after the clear (the recorder converts the kWh shift); then the
    event is awaited and ``async_block_till_done`` drains the recorder.
    """
    done = asyncio.Event()

    def _on_done() -> None:
        hass.loop.call_soon_threadsafe(done.set)

    start = dt_util.utc_from_timestamp(int(range_start_ms) / 1000.0)
    get_instance(hass).async_clear_statistics(
        [eid], start_time=start, end_time=first_live_hour, on_done=_on_done
    )
    if unshift:
        get_instance(hass).async_adjust_statistics(
            eid, first_live_hour, -float(shift_kwh), "kWh"
        )
    await done.wait()
    await get_instance(hass).async_block_till_done()


async def async_verify_removed(
    hass: HomeAssistant,
    eid: str,
    range_start_ms: int,
    first_live_hour: Any,
    probe_before: Mapping[str, Any] | None,
    shift_kwh: float,
    *,
    unshifted: bool,
) -> bool:
    """Read back the remove: no row in range, no negative change, the unshift landed.

    Returns False (never raises) so the manager refuses ``verify_failed`` and keeps
    the record. When ``unshifted`` is true the hourly row at ``probe_before``'s
    ``start_ms`` must have fallen by ``shift_kwh`` within 1e-6 against
    ``probe_before`` (the exact same row, re-queried).
    """
    range_start_sec = float(range_start_ms) / 1000.0
    seam_sec = float(first_live_hour.timestamp())
    start = dt_util.utc_from_timestamp(range_start_sec - 3600.0)
    end = dt_util.utc_from_timestamp(seam_sec + 7200.0)
    window = await _query_statistics(hass, eid, start, end, "hour", {"change", "sum"})
    for r in window:
        if range_start_sec - 1e-6 <= float(r["start"]) < seam_sec:
            return False
    for r in window:
        change = r.get("change")
        if change is not None and float(change) < -1e-9:
            return False
    if not unshifted:
        return True
    if probe_before is None:
        return False
    probe_sec = float(probe_before["start_ms"]) / 1000.0
    probe_start = dt_util.utc_from_timestamp(probe_sec)
    probe_end = dt_util.utc_from_timestamp(probe_sec + 3600.0)
    seam_rows = await _query_statistics(
        hass, eid, probe_start, probe_end, "hour", {"sum"}
    )
    for r in seam_rows:
        if float(r["start"]) == probe_sec:
            fell = float(probe_before.get("sum") or 0.0) - float(r.get("sum") or 0.0)
            return abs(fell - float(shift_kwh)) < 1e-6
    return False


class BackfillManager:
    """The per-hub back-fill manager (``hub.backfill``)."""

    def __init__(self, hass: HomeAssistant, entry: Any, hub: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.hub = hub
        self._store = Store[dict[str, Any]](
            hass, BACKFILL_STORE_VERSION, BACKFILL_STORE_KEY
        )
        self._records: dict[str, dict[str, Any]] = {}
        self._jobs: dict[str, dict[str, Any]] = {}
        self._previews: dict[str, dict[str, Any]] = {}
        self._stage_tasks: dict[str, Any] = {}
        self._wrapper_tasks: dict[str, Any] = {}
        # One manager-wide lock over the start, write and remove transitions. It
        # is coarse on purpose (a write holds it across its recorder I/O), but it
        # is never held across the worker run, so a later cancel never waits on it.
        self._op_lock = asyncio.Lock()

    # -- Store and lifecycle ------------------------------------------------

    async def async_load(self) -> None:
        """Load the back-fill Store defensively (T-15-13: setup never fails on it).

        A record is kept only when it is a dict whose ``device_uuid`` equals its
        key and it carries the D-19 shape: ``status`` in {"writing", "written"}, an
        int ``range_start_ms`` / ``range_end_ms`` / ``first_live_hour_ms`` /
        ``row_count`` / ``active_v``, a finite float ``shift_kwh``, a str ``unit``
        and ``written_at``, and a ``seam_probe`` dict with an int ``start_ms`` and a
        finite float ``sum`` (every remove decides its unshift from that probe).
        Anything else is dropped with one warning per record. The manager never
        saves on load, so loading an old install writes nothing.
        """
        data = await self._store.async_load()
        records: dict[str, dict[str, Any]] = {}
        if isinstance(data, dict):
            raw = data.get("records")
            if isinstance(raw, dict):
                for key, value in raw.items():
                    if not self._valid_record(key, value):
                        _LOGGER.warning("Dropping a malformed back-fill record")
                        continue
                    records[key] = dict(value)
        self._records = records

    @staticmethod
    def _valid_record(key: Any, value: Any) -> bool:
        """True when a stored record carries the exact D-19 shape keyed by ``key``."""
        if not isinstance(key, str) or not key or not isinstance(value, dict):
            return False
        if value.get("device_uuid") != key:
            return False
        if value.get("status") not in ("writing", "written"):
            return False
        for field in (
            "range_start_ms",
            "range_end_ms",
            "first_live_hour_ms",
            "row_count",
            "active_v",
        ):
            raw = value.get(field)
            if isinstance(raw, bool) or not isinstance(raw, int):
                return False
        try:
            shift_kwh = float(value.get("shift_kwh"))
        except (TypeError, ValueError):
            return False
        if not math.isfinite(shift_kwh):
            return False
        if not isinstance(value.get("unit"), str):
            return False
        if not isinstance(value.get("written_at"), str):
            return False
        probe = value.get("seam_probe")
        if not isinstance(probe, dict):
            return False
        probe_start = probe.get("start_ms")
        if isinstance(probe_start, bool) or not isinstance(probe_start, int):
            return False
        try:
            probe_sum = float(probe.get("sum"))
        except (TypeError, ValueError):
            return False
        if not math.isfinite(probe_sum):
            return False
        # IN-01: the D-19 shape also carries three fields (``artefact_fp``,
        # ``competitors``, ``coverage_min``) that no reader consumes yet. They are
        # kept as part of the owner-confirmed shape; validating them here keeps a
        # load-bearing shape a reader can rely on instead of dead state that can
        # drift silently.
        if not isinstance(value.get("artefact_fp"), str):
            return False
        if not isinstance(value.get("competitors"), dict):
            return False
        if "coverage_min" not in value:
            return False
        return True

    async def async_unload(self) -> None:
        """Cancel any running back-fill stage and await its wrapper task."""
        for task in list(self._stage_tasks.values()):
            if not task.done():
                task.cancel()
        for task in list(self._wrapper_tasks.values()):
            if not task.done():
                task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._stage_tasks.clear()
        self._wrapper_tasks.clear()

    @staticmethod
    async def async_remove_data(hass: HomeAssistant) -> None:
        """Remove the back-fill Store on config-entry removal."""
        await Store[dict[str, Any]](
            hass, BACKFILL_STORE_VERSION, BACKFILL_STORE_KEY
        ).async_remove()

    # -- Read models --------------------------------------------------------

    def job_running(self) -> bool:
        """True while a back-fill job runs."""
        return any(job.get("state") == "running" for job in self._jobs.values())

    def job_running_for(self, uuid: str) -> bool:
        """True when a running job exists for exactly ``uuid`` (D-11 read model)."""
        job = self._jobs.get(uuid)
        return job is not None and job.get("state") == "running"

    async def async_cancel(self, uuid: str) -> bool:
        """Cancel a running back-fill preview and answer only after it ended (D-08).

        It cancels the stage task ``async_start_exclusive_stage`` returned, then
        awaits the manager's wrapper task via
        :func:`_await_task_suppressing_foreign_cancel`: a bare ``task.cancel()``
        only schedules the ``CancelledError``, so returning without the await would
        answer before the process was killed and the slot freed. It takes no lock —
        ``_op_lock`` is never held across the worker run — so it cannot deadlock
        against the wrapper. When the await returns, the process is killed, the
        slot is free (the runner's finally cleared ``run_task`` without a
        follow-up), the job reads ``cancelled`` and no preview is cached. Returns
        False when no stage task is running for ``uuid``.
        """
        task = self._stage_tasks.get(uuid)
        if task is None or task.done():
            return False
        task.cancel()
        wrapper = self._wrapper_tasks.get(uuid)
        if wrapper is not None:
            await _await_task_suppressing_foreign_cancel(wrapper)
        return True

    def records(self) -> dict[str, dict[str, Any]]:
        """A shallow copy of the stored back-fill records."""
        return {k: dict(v) for k, v in self._records.items()}

    def record_view(self, uuid: str) -> dict[str, Any] | None:
        """The ``BackfillRecord`` read model, or None (D-05 staleness derived here)."""
        record = self._records.get(uuid)
        if record is None:
            return None
        devices = getattr(self.hub, "devices", None)
        device = devices.record(uuid) if devices is not None else None
        confirmed = isinstance(device, Mapping) and device.get("status") == "confirmed"
        stale = False
        if confirmed:
            # D-16: staleness is derived at read time — the record reads stale
            # exactly when the device's active_v differs from the record's. A
            # rollback to the record's own version reads not stale; a competitor
            # device's version change never marks it stale (D-05).
            try:
                stale = int(record.get("active_v") or 0) != int(
                    device.get("active_v") or 0
                )
            except (TypeError, ValueError):
                stale = True
        written_at = str(record.get("written_at") or "")
        return {
            "status": str(record.get("status") or "written"),
            "range_start_ms": int(record.get("range_start_ms") or 0),
            "range_end_ms": int(record.get("range_end_ms") or 0),
            "total_kwh": float(record.get("shift_kwh") or 0.0),
            "row_count": int(record.get("row_count") or 0),
            "written_at": written_at,
            "written_at_ms": int(record.get("written_at_ms") or 0),
            "stale": stale,
            "entity_missing": self._resolve_entity(uuid) is None,
        }

    async def async_state_view(self, uuid: str) -> dict[str, Any]:
        """The ``BackfillState`` read model for one device.

        ``_preview_view`` is the sole decider of whether a preview is served: it
        already loads the on-disk cache (``_read_cache``) and returns None when
        there is nothing usable. It must run for a device with no record and no
        job too, so a preview that finished before a restart — restored from
        ``preview.json``/``key.json`` — is still shown. An unknown uuid has no
        cache on disk, so it still reads an all-``None`` state (a conflict at the
        websocket layer).
        """
        job = self._jobs.get(uuid)
        record = self.record_view(uuid)
        preview = await self._preview_view(uuid)
        return {
            "uuid": uuid,
            "job": dict(job) if job is not None else None,
            "preview": preview,
            "record": record,
        }

    # -- Plug warning (D-15) ------------------------------------------------

    async def async_plug_warning(self, uuid: str) -> dict[str, Any] | None:
        """The D-15 plug-overlap advisory for a device's cached preview, or None.

        Warns when a non-revoked device-target plug session resolves to this
        device and names a plug entity that is metered now: in the source model's
        metered entities (``hub.model.metered_entity_ids``), or a power entity of
        an Energy ``device_consumption`` item — its ``stat_rate``, or a sibling
        power sensor of its ``stat_consumption`` (``facts.siblings``), so an item
        listed only through ``stat_consumption`` counts too. ``parent`` is true
        when any counted plug's item has a non-empty ``included_in_stat``. A plug
        session whose stored validation result is revoked is skipped. Names are
        the plug state's friendly name through ``panel_views._safe_name``, else
        the entity id. Computed once per cached preview, never per state poll.
        """
        review = getattr(getattr(self.hub, "learning", None), "review", None)
        devices = getattr(self.hub, "devices", None)
        if review is None or devices is None:
            return None
        sessions = review.sessions
        if not sessions:
            return None
        decisions = review.decisions

        def _lookup(device_uuid: str) -> Mapping[str, Any] | None:
            return devices.record(device_uuid)

        # ``energy_prefs.async_get_prefs`` is a coroutine (energy_prefs.py ~21);
        # None reads as no device_consumption item.
        prefs = await energy_prefs.async_get_prefs(self.hass)
        facts = energy_prefs.collect_registry_facts(self.hass, prefs)
        dc_power = energy_prefs.device_consumption_power_entities(prefs, facts)
        model = getattr(self.hub, "model", None)
        metered = set(getattr(model, "metered_entity_ids", ()) or ())
        dc_items: list[Mapping[str, Any]] = []
        if isinstance(prefs, Mapping):
            raw_items = prefs.get("device_consumption")
            if isinstance(raw_items, list):
                dc_items = [item for item in raw_items if isinstance(item, Mapping)]

        device_rec = devices.record(uuid)
        validation = (
            device_rec.get("validation") if isinstance(device_rec, Mapping) else None
        )
        stored_session = validation.get("session") if isinstance(validation, Mapping) else None
        stored_session_id = (
            str(stored_session.get("session_id") or "")
            if isinstance(stored_session, Mapping)
            else ""
        )
        stored_revoked = (
            stored_session.get("revoked") if isinstance(stored_session, Mapping) else None
        )

        from .panel_views import _safe_name

        plugs: list[str] = []
        parent = False
        for record in sessions:
            if resolve_session_target(record, decisions, _lookup) != ("device", uuid):
                continue
            plug = str(record.get("plug_entity_id") or "")
            if not plug:
                continue
            if (
                stored_session_id
                and str(record.get("session_id") or "") == stored_session_id
                and stored_revoked is not None
            ):
                continue
            if plug not in metered and plug not in dc_power:
                continue
            state = self.hass.states.get(plug)
            name = _safe_name(state.name if state is not None else None) or plug
            if name not in plugs:
                plugs.append(name)
            if not parent:
                # A plug can be counted by more than one item (as a ``stat_rate``
                # and again as a sibling of another item's ``stat_consumption``),
                # so scan every item for a parent one and break only on a hit
                # (WR-04: `parent` is true when ANY counted item has
                # ``included_in_stat``).
                for item in dc_items:
                    stat_rate = item.get("stat_rate")
                    stat_consumption = item.get("stat_consumption")
                    counted = (
                        isinstance(stat_rate, str) and stat_rate == plug
                    ) or (
                        isinstance(stat_consumption, str)
                        and plug in (facts.siblings.get(stat_consumption) or ())
                    )
                    if counted and item.get("included_in_stat"):
                        parent = True
                        break
        if not plugs:
            return None
        return {"plugs": plugs, "parent": parent}

    # -- Preview ------------------------------------------------------------

    async def async_start_preview(self, uuid: str) -> dict[str, Any]:
        """Start a back-fill preview under the slot and return the running job.

        The busy refusal is raised before any Store or job-file work: a preview
        while a write or remove holds ``_op_lock`` (the coarse lock is intended,
        BKF-04 concurrency), while a back-fill job already runs, or while a
        learning run/rescore/refit/validation holds the single-flight slot (Pitfall
        3) answers ``busy`` in the same response and writes nothing.
        """
        if self._op_lock.locked() or self.job_running():
            raise _refuse("busy")
        learning = getattr(self.hub, "learning", None)
        if learning is not None and (learning._job_active() or learning._stopped):
            raise _refuse("busy")
        async with self._op_lock:
            if self.job_running():
                raise _refuse("busy")
            devices = self.hub.devices
            record = devices.record(uuid) if devices is not None else None
            if record is None or record.get("status") != "confirmed":
                raise _refuse("not_confirmed")
            inputs = devices.detector_inputs()
            if uuid not in {key for key, _artefact in inputs["actives"]}:
                raise _refuse("model_unavailable")
            eid = self._resolve_entity(uuid)
            if eid is None:
                raise _refuse("entity_missing")
            if not is_entity_recorded(self.hass, eid):
                # A recorder-excluded entity imports nothing (spike 004): refuse
                # not_recorded before any Store or job-file work.
                raise _refuse("not_recorded")

            step_ms = int(inputs["grid_s"]) * 1000
            now_ms = int(dt_util.utcnow().timestamp() * 1000)
            buffer_first = await self.hass.async_add_executor_job(self._buffer_first_ms)
            stored = self._records.get(uuid)
            if stored is not None:
                # Re-run (Pitfall 1): the cap is the record's stored first live hour,
                # never the old back-fill's first row. The covered / already_covered
                # check is skipped, because the old back-fill's rows may now lie before
                # the new window start. A missing hourly row at the stored cap refuses
                # conflict (the seam probe is that row).
                first_live_ms = int(stored.get("first_live_hour_ms") or 0)
                probe = await async_seam_probe(
                    self.hass,
                    eid,
                    dt_util.utc_from_timestamp(first_live_ms / 1000.0),
                )
                if probe is None:
                    raise BackfillConflict()
            else:
                ws = window_start_ms(now_ms, step_ms, RETENTION_DAYS, buffer_first)
                covered, first_live_hour = await async_live_start(self.hass, eid, ws)
                if covered:
                    raise _refuse("already_covered")
                if first_live_hour is None:
                    raise _refuse("no_live_history")
                first_live_ms = int(first_live_hour.timestamp() * 1000)
            try:
                start_ms, end_ms = backfill_window(
                    now_ms, first_live_ms, step_ms, RETENTION_DAYS, buffer_first
                )
            except ValueError:
                raise _refuse("already_covered") from None

            channels = await self.hass.async_add_executor_job(
                self.hub.learning.build_backfill_channels, end_ms
            )
            cache_dir = Path(self.hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
            job_path = cache_dir / "job_backfill.json"
            job = {
                "buffer_path": channels["buffer_path"],
                "stage_dir": str(cache_dir),
                "grid_s": int(inputs["grid_s"]),
                "enabled_event_types": list(inputs["enabled_event_types"]),
                "metered_channels": list(channels["metered_channels"]),
                "phase_channels": dict(channels["phase_channels"]),
                "session_windows": list(channels["session_windows"]),
                "target": uuid,
                "actives": [
                    {"key": key, "artefact": artefact}
                    for key, artefact in inputs["actives"]
                ],
                "threshold_w": float(inputs["threshold_w"]),
                "start_ms": int(start_ms),
                "end_ms": int(end_ms),
                "tz_name": str(self.hass.config.time_zone),
            }

            def _prepare() -> Any:
                cache_dir.mkdir(parents=True, exist_ok=True)
                for name in ("preview.json", "key.json"):
                    p = cache_dir / name
                    if p.exists():
                        p.unlink()
                job_path.write_text(
                    json.dumps(job, sort_keys=True), encoding="utf-8"
                )
                return None

            # A re-run replaces the previous preview: drop the in-memory mirror so
            # a re-run in flight never serves the previous preview (old token/rows)
            # as ready, then `_prepare` deletes the on-disk cache (WR-02).
            self._previews.pop(uuid, None)
            await self.hass.async_add_executor_job(_prepare)

            # Register the running job BEFORE the stage task starts, so an eager
            # task factory cannot deliver a progress line before the job exists.
            job_view = {
                "uuid": uuid,
                "state": "running",
                "day": None,
                "days": None,
                "started_at_ms": now_ms,
                "error": None,
            }
            self._jobs[uuid] = job_view
            try:
                stage_task = await self.hub.learning.async_start_exclusive_stage(
                    "backfill", job_path, on_progress=self._progress_cb(uuid)
                )
            except ServiceValidationError:
                self._jobs.pop(uuid, None)
                raise _refuse("busy") from None
            self._stage_tasks[uuid] = stage_task
            wrapper = self.entry.async_create_background_task(
                self.hass,
                self._run_wrapper(uuid, record, first_live_ms, cache_dir, stage_task),
                f"powerguesser_backfill_wrapper_{uuid}",
            )
            self._wrapper_tasks[uuid] = wrapper
            return dict(job_view)

    def _progress_cb(self, uuid: str) -> Callable[[int, int], None]:
        def _cb(day: int, days: int) -> None:
            job = self._jobs.get(uuid)
            if job is not None:
                job["day"] = int(day)
                job["days"] = int(days)

        return _cb

    async def _run_wrapper(
        self,
        uuid: str,
        record: Mapping[str, Any],
        first_live_ms: int,
        cache_dir: Path,
        stage_task: Any,
    ) -> None:
        try:
            await stage_task
            preview, preview_bytes = await self.hass.async_add_executor_job(
                self._read_preview, cache_dir / "preview.json"
            )
            self._validate_preview(preview, first_live_ms)
            key = self._build_key(uuid, record, first_live_ms, preview)
            token = hashlib.sha256(
                canonical_json(key) + preview_bytes
            ).hexdigest()[: review_actions.TOKEN_LEN]
            # D-15/WR-03: stamp the preview's creation time here, on the cached
            # preview (mirror and key.json), since the job view is popped on
            # success and its ``started_at_ms`` cannot be the served value.
            created_at_ms = int(dt_util.utcnow().timestamp() * 1000)
            key_payload = canonical_json(
                {"key": key, "token": token, "created_at_ms": created_at_ms}
            )

            def _write_key() -> None:
                (cache_dir / "key.json").write_bytes(key_payload)

            await self.hass.async_add_executor_job(_write_key)
            # The D-15 plug warning is computed ONCE per cached preview here and
            # kept on the in-memory preview view, never recomputed on a poll.
            plug_warning = await self.async_plug_warning(uuid)
            self._previews[uuid] = {
                "key": key,
                "token": token,
                "preview": preview,
                "plug_warning": plug_warning,
                "created_at_ms": created_at_ms,
            }
            self._jobs.pop(uuid, None)
        except asyncio.CancelledError:
            current = asyncio.current_task()
            cancelling = (
                current.cancelling()
                if current is not None and hasattr(current, "cancelling")
                else 0
            )
            if cancelling > 0:
                # Unload: the wrapper itself was cancelled — propagate.
                raise
            # async_cancel cancelled the stage task (D-08). The wrapper still owns
            # the job: the 15-01 runner's finally already killed the process,
            # cleared run_task and started no follow-up, so record "cancelled" and
            # cache no preview — a new preview can start at once.
            self._drop_cache_files(cache_dir)
            self._previews.pop(uuid, None)
            job = self._jobs.get(uuid)
            if job is not None:
                job["state"] = "cancelled"
        except Exception:  # noqa: BLE001 - any stage/preview failure is worker_failed
            _LOGGER.warning("Back-fill preview failed for %s", uuid, exc_info=True)
            job = self._jobs.get(uuid)
            if job is not None:
                job["state"] = "failed"
                job["error"] = "worker_failed"
        finally:
            self._wrapper_tasks.pop(uuid, None)
            self._stage_tasks.pop(uuid, None)

    @staticmethod
    def _drop_cache_files(cache_dir: Path) -> None:
        """Unlink a preview cache's files, ignoring a missing one."""
        for name in ("preview.json", "key.json"):
            path = cache_dir / name
            try:
                if path.exists():
                    path.unlink()
            except OSError:  # noqa: PERF203 - a missing/locked file is not fatal
                pass

    @staticmethod
    def _read_preview(path: Path) -> tuple[dict[str, Any], bytes]:
        raw = path.read_bytes()
        return json.loads(raw.decode("utf-8")), raw

    @staticmethod
    def _validate_preview(preview: Mapping[str, Any], first_live_ms: int) -> None:
        rows = preview.get("rows")
        if not isinstance(rows, list):
            raise ValueError("preview rows missing")
        prev_start = None
        for row in rows:
            start = int(row[0])
            if start >= first_live_ms:
                raise ValueError("preview row at or after the cap")
            if prev_start is not None and start <= prev_start:
                raise ValueError("preview rows not strictly ascending")
            prev_start = start
            for value in row[1:]:
                if not isinstance(value, int | float) or not math.isfinite(value):
                    raise ValueError("preview row value not finite")
        if int(preview.get("row_count", -1)) != len(rows):
            raise ValueError("preview row_count inconsistent")

    def _build_key(
        self,
        uuid: str,
        record: Mapping[str, Any],
        first_live_ms: int,
        preview: Mapping[str, Any],
    ) -> dict[str, Any]:
        report = self.hub.validation.latest_report if self.hub.validation is not None else None
        report_stamp = (report or {}).get("generated_at")
        return {
            "uuid": uuid,
            "active_v": record.get("active_v"),
            "range_end_ms": first_live_ms,
            "report_stamp": report_stamp,
            "coverage_min": preview.get("coverage_min"),
        }

    async def _preview_view(self, uuid: str) -> dict[str, Any] | None:
        cached = self._previews.get(uuid)
        if cached is None:
            cache_dir = Path(self.hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
            loaded = await self.hass.async_add_executor_job(
                self._read_cache, cache_dir
            )
            if loaded is None:
                return None
            cached = loaded
            self._previews[uuid] = cached
        key = cached["key"]
        preview = cached["preview"]
        # D-15: the plug warning is computed once per cached preview. When the
        # cache was just loaded from disk into an empty mirror, compute it now and
        # keep it, so a later state poll never recomputes it.
        if "plug_warning" not in cached:
            cached["plug_warning"] = await self.async_plug_warning(uuid)
        # A preview is shown only while its key still matches the live inputs.
        record = self.hub.devices.record(uuid) if self.hub.devices is not None else None
        report = self.hub.validation.latest_report if self.hub.validation is not None else None
        report_stamp = (report or {}).get("generated_at")
        if record is None or key.get("active_v") != record.get("active_v"):
            return None
        if key.get("report_stamp") != report_stamp:
            return None
        rows = preview.get("rows") or []
        days = preview.get("days") or []
        range_start_ms = int(rows[0][0]) if rows else int(preview.get("start_ms") or 0)
        days_covered = sum(1 for d in days if d.get("kwh") is not None)
        unvalidated = bool(self.hub.devices.attributes(uuid).get("unvalidated"))
        return {
            "expect": cached["token"],
            "range_start_ms": range_start_ms,
            "range_end_ms": int(preview.get("end_ms") or 0),
            "total_kwh": float(preview.get("shift_kwh") or 0.0),
            "row_count": int(preview.get("row_count") or 0),
            "days_covered": days_covered,
            "skipped_hours": int(preview.get("skipped_hours") or 0),
            "coverage_min_pct": int(round(float(preview.get("coverage_min") or 0.0) * 100)),
            "unvalidated": unvalidated,
            "plug_warning": cached.get("plug_warning"),
            "replaces_existing": uuid in self._records,
            "created_at_ms": int(cached.get("created_at_ms") or 0),
            "days": [
                {
                    "date": str(d.get("date")),
                    "kwh": None if d.get("kwh") is None else float(d.get("kwh")),
                    "coverage_pct": float(d.get("coverage_pct") or 0.0),
                    "skipped_hours": int(d.get("skipped_hours") or 0),
                    "gap": bool(d.get("gap")),
                }
                for d in days
            ],
        }

    @staticmethod
    def _read_cache(cache_dir: Path) -> dict[str, Any] | None:
        key_path = cache_dir / "key.json"
        preview_path = cache_dir / "preview.json"
        if not key_path.exists() or not preview_path.exists():
            return None
        key_doc = json.loads(key_path.read_text(encoding="utf-8"))
        preview = json.loads(preview_path.read_text(encoding="utf-8"))
        return {
            "key": key_doc.get("key"),
            "token": key_doc.get("token"),
            "created_at_ms": key_doc.get("created_at_ms"),
            "preview": preview,
        }

    # -- Write --------------------------------------------------------------

    async def async_write(
        self, uuid: str, *, expect: str | None, acknowledge_estimate: bool
    ) -> dict[str, Any]:
        """Import the cached preview rows and shift the live chain by +T (D-09/D-17)."""
        if self._op_lock.locked() or self.job_running():
            raise _refuse("busy")
        async with self._op_lock:
            if self.job_running():
                raise _refuse("busy")
            cache_dir = Path(self.hass.config.path(BUFFER_DIR, BACKFILL_DIR, uuid))
            async with review_actions._review_lock(self.hub):
                record = self.hub.devices.record(uuid)
                if record is None or record.get("status") != "confirmed":
                    raise _refuse("not_confirmed")
                cached = await self.hass.async_add_executor_job(
                    self._read_cache, cache_dir
                )
                if cached is None or cached.get("key") is None:
                    if expect is not None:
                        raise BackfillConflict()
                    raise _refuse("preview_required")
                key = cached["key"]
                preview = cached["preview"]
                report = (
                    self.hub.validation.latest_report
                    if self.hub.validation is not None
                    else None
                )
                report_stamp = (report or {}).get("generated_at")
                if key.get("active_v") != record.get("active_v"):
                    raise BackfillConflict()
                if key.get("report_stamp") != report_stamp:
                    raise BackfillConflict()
                if expect is not None and expect != cached["token"]:
                    raise BackfillConflict()
                if (
                    self.hub.devices.attributes(uuid).get("unvalidated")
                    and not acknowledge_estimate
                ):
                    raise _refuse("acknowledge_required")

            eid = self._resolve_entity(uuid)
            if eid is None:
                raise _refuse("entity_missing")
            if not is_entity_recorded(self.hass, eid):
                raise _refuse("not_recorded")
            rows = preview.get("rows") or []
            if not rows:
                raise _refuse("nothing_to_write")

            # The unit pre-flight runs before ANY Store or recorder change, so a
            # re-run refused for its unit has changed nothing (T-15-26).
            unit = await async_statistic_unit(self.hass, eid)

            old = self._records.get(uuid)
            if old is not None:
                # Re-run = remove the old record, then write. The first-live-hour
                # check is the stored-cap check (an hourly row must start at the
                # record's first_live_hour_ms, which must equal the key's range_end_ms);
                # the covered check is skipped (the old back-fill's own rows may lie
                # before the new window start).
                first_live_ms = int(old.get("first_live_hour_ms") or 0)
                if first_live_ms != int(key.get("range_end_ms") or 0):
                    raise BackfillConflict()
                first_live_hour = dt_util.utc_from_timestamp(first_live_ms / 1000.0)
                probe_now = await async_seam_probe(self.hass, eid, first_live_hour)
                if probe_now is None:
                    raise BackfillConflict()
                old_shift = float(old.get("shift_kwh") or 0.0)
                unshift = shift_landed(old.get("seam_probe"), probe_now, old_shift)
                if unshift is None:
                    raise _refuse("verify_failed")
                await async_clear_and_unshift(
                    self.hass,
                    eid,
                    int(old.get("range_start_ms") or 0),
                    first_live_hour,
                    old_shift,
                    unshift=unshift,
                )
                if not await async_verify_removed(
                    self.hass,
                    eid,
                    int(old.get("range_start_ms") or 0),
                    first_live_hour,
                    probe_now,
                    old_shift,
                    unshifted=unshift,
                ):
                    raise _refuse("verify_failed")
                # The old record is deleted and persisted at once, before the new
                # seam probe and the new "writing" record (T-15-26 ordering).
                self._records.pop(uuid, None)
                await self._store.async_save(self._store_data())
            else:
                covered, first_live_hour = await async_live_start(
                    self.hass, eid, int(preview.get("start_ms") or 0)
                )
                if covered:
                    raise _refuse("already_covered")
                if first_live_hour is None:
                    raise _refuse("no_live_history")
                first_live_ms = int(first_live_hour.timestamp() * 1000)
                if first_live_ms != int(key.get("range_end_ms") or 0):
                    raise BackfillConflict()

            probe = await async_seam_probe(self.hass, eid, first_live_hour)
            if probe is None:
                raise _refuse("no_live_history")

            shift_kwh = float(preview.get("shift_kwh") or 0.0)
            artefact = self.hub.devices._active_artefact(record) or {}
            competitors = self._competitors(uuid)
            # ``artefact_fp`` (D-05 model_generation), ``competitors`` (the other
            # actives' {signature_id: active_v}) and ``coverage_min`` are part of
            # the owner-confirmed D-19 record shape; no current reader consumes
            # them. They are validated by ``_valid_record`` so the shape is
            # load-bearing (IN-01), not dead state that can drift silently.
            store_record = {
                "device_uuid": uuid,
                "status": "writing",
                "range_start_ms": int(rows[0][0]),
                "range_end_ms": first_live_ms,
                "first_live_hour_ms": first_live_ms,
                "shift_kwh": shift_kwh,
                "unit": unit,
                "row_count": int(preview.get("row_count") or len(rows)),
                "active_v": record.get("active_v"),
                "artefact_fp": hashlib.sha256(
                    canonical_json(artefact)
                ).hexdigest()[:16],
                "competitors": competitors,
                "coverage_min": preview.get("coverage_min"),
                "written_at": dt_util.utcnow().isoformat(),
                "written_at_ms": int(dt_util.utcnow().timestamp() * 1000),
                "seam_probe": probe,
            }
            self._records[uuid] = store_record
            await self._store.async_save(self._store_data())

            import_rows = [
                {
                    "start": dt_util.utc_from_timestamp(int(r[0]) / 1000.0),
                    "sum": float(r[2]),
                    "state": None,
                }
                for r in rows
            ]
            await async_import_and_shift(
                self.hass, eid, import_rows, first_live_hour, shift_kwh, unit
            )
            ok = await async_verify_written(
                self.hass, eid, rows, first_live_hour, probe, shift_kwh
            )
            if not ok:
                raise _refuse("verify_failed")

            store_record["status"] = "written"
            self._records[uuid] = store_record
            await self._store.async_save(self._store_data())

            def _cleanup() -> None:
                for name in ("preview.json", "key.json"):
                    p = cache_dir / name
                    if p.exists():
                        p.unlink()

            await self.hass.async_add_executor_job(_cleanup)
            self._previews.pop(uuid, None)
            self._jobs.pop(uuid, None)
            return self.record_view(uuid)

    # -- Remove -------------------------------------------------------------

    async def async_remove(self, uuid: str, *, expect: str) -> None:
        """Remove a recorded back-fill: clear its range, reverse the exact shift.

        Order (Plan 15-02 interfaces, BKF-04): refuse busy; no record or a wrong
        ``expect`` -> :class:`BackfillConflict`; resolve the entity (``entity_missing``
        keeps the record); log the resolved id; decide the unshift from the exact
        hourly probe row for EVERY record status; clear and unshift; verify; then
        delete the record and persist it. A record whose remove already ran (its
        shift reversed) shows a probe delta of 0, so no second adjust is applied.
        """
        if self._op_lock.locked() or self.job_running():
            raise _refuse("busy")
        async with self._op_lock:
            if self.job_running():
                raise _refuse("busy")
            record = self._records.get(uuid)
            if record is None:
                raise BackfillConflict()
            if expect != str(record.get("written_at") or ""):
                raise BackfillConflict()
            eid = self._resolve_entity(uuid)
            if eid is None:
                raise _refuse("entity_missing")
            _LOGGER.info("Back-fill remove for %s resolving entity %s", uuid, eid)
            first_live = dt_util.utc_from_timestamp(
                int(record.get("first_live_hour_ms") or 0) / 1000.0
            )
            shift_kwh = float(record.get("shift_kwh") or 0.0)
            probe_now = await async_seam_probe(self.hass, eid, first_live)
            unshift = shift_landed(record.get("seam_probe"), probe_now, shift_kwh)
            if unshift is None:
                raise _refuse("verify_failed")
            await async_clear_and_unshift(
                self.hass,
                eid,
                int(record.get("range_start_ms") or 0),
                first_live,
                shift_kwh,
                unshift=unshift,
            )
            ok = await async_verify_removed(
                self.hass,
                eid,
                int(record.get("range_start_ms") or 0),
                first_live,
                probe_now,
                shift_kwh,
                unshifted=unshift,
            )
            if not ok:
                raise _refuse("verify_failed")
            self._records.pop(uuid, None)
            await self._store.async_save(self._store_data())

    def _competitors(self, uuid: str) -> dict[str, int]:
        out: dict[str, int] = {}
        inputs = self.hub.devices.detector_inputs()
        for key, _artefact in inputs["actives"]:
            if key == uuid:
                continue
            rec = self.hub.devices.record(key)
            if rec is not None and rec.get("signature_id") is not None:
                out[str(rec.get("signature_id"))] = int(rec.get("active_v") or 0)
        return out

    # -- Helpers ------------------------------------------------------------

    def _store_data(self) -> dict[str, Any]:
        return {"records": self._records}

    def _resolve_entity(self, uuid: str) -> str | None:
        return er.async_get(self.hass).async_get_entity_id(
            "sensor", DOMAIN, f"{self.entry.entry_id}_{uuid}_energy"
        )

    def _buffer_first_ms(self) -> int | None:
        try:
            conn = open_readonly(self.hass.config.path(BUFFER_DIR, BUFFER_FILE))
        except Exception:  # noqa: BLE001 - unreadable buffer means no clip
            return None
        try:
            bounds = gross_bounds(conn)
        except Exception:  # noqa: BLE001
            return None
        finally:
            conn.close()
        return int(bounds[0]) if bounds is not None else None

    async def async_preview_and_wait(self, uuid: str) -> dict[str, Any]:
        """Start a preview and await it, then return the ``BackfillPreview`` view.

        The service's dry run (D-07): it starts the worker stage under the slot via
        :meth:`async_start_preview`, awaits the manager's wrapper task to its end and
        returns the cached preview view. A failed job — or a cancelled one, which a
        service caller can never cause but a concurrent panel cancel can — raises
        ``backfill_worker_failed`` (the service cannot show a cancel). It never
        re-runs the replay: the write consumes this same cache (BKF-02).
        """
        await self.async_start_preview(uuid)
        task = self._wrapper_tasks.get(uuid)
        if task is not None:
            await _await_task_suppressing_foreign_cancel(task)
        job = self._jobs.get(uuid)
        if job is not None and job.get("state") in ("failed", "cancelled"):
            raise _refuse("worker_failed")
        view = await self._preview_view(uuid)
        if view is None:
            raise _refuse("worker_failed")
        return view

    async def async_wait_preview(self, uuid: str) -> None:
        """Await the running preview wrapper task, if any (tests, target convenience)."""
        task = self._wrapper_tasks.get(uuid)
        if task is not None:
            with contextlib.suppress(Exception):
                await task


async def async_remove_backfill_data(hass: HomeAssistant) -> None:
    """Remove the back-fill Store and its preview cache root on entry removal.

    The ``powerguesser.backfill`` Store and the whole ``BUFFER_DIR/backfill``
    cache tree are deleted. The cache root is a sibling of the learning root, so
    ``async_remove_learning_data`` does not cover it (D-09 amended).
    """
    await Store[dict[str, Any]](
        hass, BACKFILL_STORE_VERSION, BACKFILL_STORE_KEY
    ).async_remove()

    def _rmtree() -> None:
        import shutil

        shutil.rmtree(hass.config.path(BUFFER_DIR, BACKFILL_DIR), ignore_errors=True)

    await hass.async_add_executor_job(_rmtree)
