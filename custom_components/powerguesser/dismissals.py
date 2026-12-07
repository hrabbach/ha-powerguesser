"""The occurrence-dismissal Store: tombstones keyed by physical time (DISM-03, D-04).

A dismissal removes one *run* of a candidate or a confirmed device, so the
Store records the run's physical time ``{start_ms, dur_s, step_ms}`` and never a
candidate id, a list index or a token — a run dismissed for one target is
excluded for every target that holds the same physical run (D-04). The record
carries its owner target only for listing, provenance and undo.

The records are held as an immutable tuple that is replaced on every write
(copy-on-write), so an executor thread iterating a snapshot never sees a torn
list. The Store is pruned at load and on add: tombstones older than
``RETENTION_DAYS + 7`` days are dropped, and the list is capped at 2000 records
oldest-first with one WARNING (T-13-12).

References: DISM-03, DISM-04; D-04, D-07.
"""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import logging
from typing import Any
from uuid import uuid4

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DISMISSALS_STORE_KEY, DISMISSALS_STORE_VERSION
from .engine.buffer import RETENTION_DAYS

_LOGGER = logging.getLogger(__name__)

# A tombstone is kept for the buffer retention window plus a week, so a dismissal
# outlives every run it could still filter (the buffer holds RETENTION_DAYS).
_PRUNE_EXTRA_DAYS = 7
_MS_PER_DAY = 86_400_000
# The hard cap (T-13-12): beyond this the oldest starts are dropped, so a runaway
# client cannot grow the Store without bound. 2000 tombstones is far more than any
# real household leaves behind inside the retention window.
MAX_RECORDS = 2000


class DismissalStore:
    """Persistent storage for occurrence-dismissal tombstones (DISM-03)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the dismissal store."""
        self._store = Store[dict[str, Any]](
            hass, DISMISSALS_STORE_VERSION, DISMISSALS_STORE_KEY
        )
        # Copy-on-write tuple: every writer replaces it, readers snapshot it.
        self._records: tuple[dict[str, Any], ...] = ()

    def records(self) -> list[dict[str, Any]]:
        """Return a copy of every stored tombstone, in insertion order."""
        return [dict(record) for record in self._records]

    def tombstones(self) -> list[dict[str, Any]]:
        """The job payload Plan 07 sends: ``[{id, start_ms, dur_s, step_ms}]`` sorted.

        Sorted by ``(start_ms, id)``: Plan 05's worker matches these against its
        episode table, and a stable order keeps its output byte-identical across
        runs. The ``id`` is included so ``revision()`` changes when a run is
        restored and re-dismissed.
        """
        rows = [
            {
                "id": str(record.get("id")),
                "start_ms": int(record.get("start_ms") or 0),
                "dur_s": record.get("dur_s"),
                "step_ms": record.get("step_ms"),
            }
            for record in self._records
        ]
        rows.sort(key=lambda row: (row["start_ms"], row["id"]))
        return rows

    def revision(self) -> str:
        """The first 12 hex of sha256 over the canonical tombstones list, or "".

        The ids are part of the hashed content (and the list is sorted), so
        restoring a run and dismissing it again yields a new revision and the
        worker re-attributes it. The owner, the provenance and the dismissal time
        never enter the hash.
        """
        rows = self.tombstones()
        if not rows:
            return ""
        payload = json.dumps(
            rows, sort_keys=True, separators=(",", ":"), default=str
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]

    def dismissed_capture_ids(self) -> set[str]:
        """Every capture id any tombstone names (D-16 proposal clearing)."""
        out: set[str] = set()
        for record in self._records:
            for capture_id in record.get("capture_ids") or []:
                out.add(str(capture_id))
        return out

    async def async_add(self, record: Mapping[str, Any]) -> str:
        """Add a tombstone, prune, persist and return its id.

        The caller supplies the run's physical time and provenance; a missing id
        is minted (``uuid4().hex``), matching the ReviewStore id convention.
        """
        record_id = str(record.get("id") or uuid4().hex)
        new_record = {**dict(record), "id": record_id}
        pruned = self._prune([*self._records, new_record])
        self._records = tuple(pruned)
        await self._store.async_save({"dismissals": list(self._records)})
        return record_id

    async def async_remove(self, tombstone_id: str) -> bool:
        """Remove one tombstone by id; return True when one was removed.

        Restore is the only writer that removes a record: it never rewrites a
        buffer sample, a capture record or a plug session (DISM-04).
        """
        kept = [record for record in self._records if record.get("id") != tombstone_id]
        if len(kept) == len(self._records):
            return False
        self._records = tuple(kept)
        await self._store.async_save({"dismissals": list(self._records)})
        return True

    async def async_load(self) -> list[dict[str, Any]]:
        """Load, validate and prune the stored tombstones into memory."""
        data = await self._store.async_load()
        records = self._valid_records(data)
        self._records = tuple(self._prune(records))
        return list(self._records)

    @staticmethod
    def _valid_records(data: Any) -> list[dict[str, Any]]:
        """Keep only well-typed records with an int ``start_ms`` (T-13-14).

        A non-dict, a missing/empty ``id`` or a non-int ``start_ms`` drops that
        record with a warning; every other field is carried through, normalising
        only ``capture_ids`` (a string list) and ``owner`` (a mapping). A corrupt
        Store therefore never crashes setup.
        """
        if not isinstance(data, dict):
            return []
        raw = data.get("dismissals")
        if not isinstance(raw, list):
            return []
        records: list[dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict):
                _LOGGER.warning("Dropping a non-dict dismissal record")
                continue
            record_id = item.get("id")
            start_ms = item.get("start_ms")
            if (
                not isinstance(record_id, str)
                or not record_id
                or isinstance(start_ms, bool)
                or not isinstance(start_ms, int)
            ):
                _LOGGER.warning("Dropping a malformed dismissal record")
                continue
            owner = item.get("owner")
            record = {**item}
            record["id"] = record_id
            record["start_ms"] = int(start_ms)
            # ``capture_ids`` must be a list of ids: guard the type before
            # normalising, so a corrupt string entry is not exploded into
            # single-character ids (review round 2, #6).
            raw_capture_ids = item.get("capture_ids")
            record["capture_ids"] = (
                [str(capture_id) for capture_id in raw_capture_ids if capture_id is not None]
                if isinstance(raw_capture_ids, list)
                else []
            )
            record["owner"] = dict(owner) if isinstance(owner, Mapping) else {}
            records.append(record)
        return records

    def _prune(self, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Drop aged records and cap the list oldest-first with one warning.

        Age is measured against ``now``: a start older than
        ``RETENTION_DAYS + 7`` days is gone. When more than ``MAX_RECORDS``
        remain, the oldest starts are dropped (a stable ``(start_ms, id)`` order
        decides) and a single WARNING names the count.
        """
        cutoff_ms = int(dt_util.utcnow().timestamp() * 1000) - (
            (RETENTION_DAYS + _PRUNE_EXTRA_DAYS) * _MS_PER_DAY
        )
        kept = [
            record
            for record in records
            if int(record.get("start_ms") or 0) >= cutoff_ms
        ]
        if len(kept) > MAX_RECORDS:
            kept.sort(key=lambda record: (int(record.get("start_ms") or 0), str(record.get("id"))))
            dropped = len(kept) - MAX_RECORDS
            _LOGGER.warning(
                "Dismissal store capped at %d records: dropping %d oldest",
                MAX_RECORDS,
                dropped,
            )
            kept = kept[dropped:]
        return kept


async def async_remove_dismissal_data(hass: HomeAssistant) -> None:
    """Remove the dismissals Store on config-entry removal (parallels the others)."""
    await Store[dict[str, Any]](
        hass, DISMISSALS_STORE_VERSION, DISMISSALS_STORE_KEY
    ).async_remove()
