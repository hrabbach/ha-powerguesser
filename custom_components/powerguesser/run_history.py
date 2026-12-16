"""The learning run-history Store: a ring of the last runs (Phase 20, D-06, D-09).

Every learning run writes one record at its start (``outcome`` ``running``) and
finishes that same record in place, by run id, through the single
``_finish_attempt`` seam in ``learning.py``. The records live in their own Store,
``powerguesser.learning_runs``, so no other Store writer (the learning Store keys,
the candidates Store, the review decisions) can erase them (D-06). The list is kept
oldest-first in a copy-on-write tuple and capped at the last :data:`RUN_HISTORY_MAX`
runs, so a runaway cannot grow the Store without bound and the ring never holds more
than 20 records.

The persisted outcome vocabulary is the contract (D-21, costly): ``success``,
``failed``, ``capped``, ``cancelled`` and ``interrupted``. The supervisor's own
``stopped`` outcome (the HA unload / shutdown path) is written as ``interrupted``,
so the history has one word for "did not finish on its own"; a user ``cancelled``
stays distinct. A record still ``running`` when the Store loads is a run cut off by
an unclean restart and is converted to ``interrupted`` (Task 2).

The record holds exactly ten keys — ``id``, ``trigger``, ``started_ms``,
``ended_ms``, ``outcome``, ``candidates``, ``in_tokens``, ``out_tokens``,
``estimated`` and ``cost`` — and never the ``last_error`` text, the endpoint URL,
the model name or the API key (T-20-03).

References: TRAIN-06; D-06, D-09, D-21, D-22, D-35.
"""

from __future__ import annotations

import logging
import math
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    RUN_HISTORY_MAX,
    RUN_HISTORY_STORE_KEY,
    RUN_HISTORY_STORE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

# The ten record keys, in the order the panel reads them. Every writer builds a new
# dict from exactly these keys, so no other field can leak into the payload
# (T-20-03).
_RECORD_KEYS: tuple[str, ...] = (
    "id",
    "trigger",
    "started_ms",
    "ended_ms",
    "outcome",
    "candidates",
    "in_tokens",
    "out_tokens",
    "estimated",
    "cost",
)

# A history record's outcome is one of these persisted words (D-21). ``stopped`` is
# the supervisor's own word for the shutdown path and is written as ``interrupted``;
# ``running`` is the in-flight state and never reads as a finished row.
PERSISTED_OUTCOMES: tuple[str, ...] = (
    "running",
    "success",
    "failed",
    "capped",
    "cancelled",
    "interrupted",
    "stopped",
)
_VALID_OUTCOMES = frozenset(PERSISTED_OUTCOMES)


def _fold_outcome(outcome: str) -> str:
    """The persisted outcome word for a supervisor outcome (D-21).

    ``stopped`` (the HA unload / shutdown branch) is folded into ``interrupted``;
    every other word passes through.
    """
    return "interrupted" if outcome == "stopped" else outcome


def _is_int(value: Any) -> bool:
    """True for a real ``int``, never a ``bool`` (an ``int`` subclass, dismissals.py:162)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_record(row: Any) -> dict[str, Any] | None:
    """Validate and normalise one stored row into the ten-key record, or None (T-20-05).

    A row is dropped when any field has the wrong type: a missing or empty ``id``, a
    non-``str`` ``trigger``, a non-int ``started_ms``, a non-int-or-None ``ended_ms``,
    a non-``str`` or unknown ``outcome``, a non-int-or-None
    ``candidates``/``in_tokens``/``out_tokens``,
    a non-bool ``estimated`` or a non-numeric / non-finite ``cost``. Every integer check
    also rejects ``bool`` (Python's ``bool`` is an ``int`` subclass). A corrupt Store
    therefore drops bad rows and never crashes setup.
    """
    if not isinstance(row, dict):
        return None
    record_id = row.get("id")
    if not isinstance(record_id, str) or not record_id:
        return None
    if not isinstance(row.get("trigger"), str):
        return None
    if not _is_int(row.get("started_ms")):
        return None
    ended_ms = row.get("ended_ms")
    if ended_ms is not None and not _is_int(ended_ms):
        return None
    # A str check comes first: a list/dict outcome is unhashable, so a bare
    # membership test would raise TypeError and abort setup instead of dropping
    # the row as this validator promises (review OpenCode LOW round 2 L111).
    outcome = row.get("outcome")
    if not isinstance(outcome, str) or outcome not in _VALID_OUTCOMES:
        return None
    for key in ("candidates", "in_tokens", "out_tokens"):
        value = row.get(key)
        if value is not None and not _is_int(value):
            return None
    if not isinstance(row.get("estimated"), bool):
        return None
    cost = row.get("cost")
    if cost is not None:
        if isinstance(cost, bool) or not isinstance(cost, (int, float)):
            return None
        if isinstance(cost, float) and not math.isfinite(cost):
            return None
    return {key: row.get(key) for key in _RECORD_KEYS}


class RunHistoryStore:
    """Persistent storage for the last RUN_HISTORY_MAX learning runs (D-06)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the run-history store."""
        self._store = Store[dict[str, Any]](
            hass, RUN_HISTORY_STORE_VERSION, RUN_HISTORY_STORE_KEY
        )
        # Copy-on-write tuple, oldest first: every writer replaces it before
        # awaiting the save, readers snapshot it.
        self._records: tuple[dict[str, Any], ...] = ()

    def finished_runs(self) -> tuple[dict[str, Any], ...]:
        """Return copies of the finished runs, newest first (TRAIN-06).

        Ordered by ``(started_ms, recording position)`` descending, so the newest
        run reads first and two records with the same ``started_ms`` keep the
        later-recorded one first. A record still ``running`` (the in-flight run)
        is excluded, so the read model never shows a run that has not ended.
        """
        rows = [
            (position, dict(record))
            for position, record in enumerate(self._records)
            if record.get("outcome") != "running"
        ]
        rows.sort(
            key=lambda pair: (int(pair[1].get("started_ms") or 0), pair[0]), reverse=True
        )
        return tuple(record for _position, record in rows)

    async def async_record_start(
        self, run_id: str, trigger: str, started_ms: int
    ) -> None:
        """Append a fresh ``running`` record and persist the (trimmed) ring.

        The record is written before the run does any work, so a run cut off by a
        restart is visible as ``running`` (converted to ``interrupted`` on the next
        load). The oldest records beyond :data:`RUN_HISTORY_MAX` are dropped.
        """
        record = {
            "id": run_id,
            "trigger": trigger,
            "started_ms": int(started_ms),
            "ended_ms": None,
            "outcome": "running",
            "candidates": None,
            "in_tokens": None,
            "out_tokens": None,
            "estimated": False,
            "cost": None,
        }
        records = [*self._records, record]
        if len(records) > RUN_HISTORY_MAX:
            records = records[-RUN_HISTORY_MAX:]
        self._records = tuple(records)
        await self._store.async_save({"runs": list(self._records)})

    async def async_finish(
        self,
        run_id: str,
        *,
        outcome: str,
        ended_ms: int | None,
        candidates: int | None,
        in_tokens: int | None,
        out_tokens: int | None,
        estimated: bool,
        cost: float | None,
        trigger: str | None = None,
        started_ms: int | None = None,
    ) -> None:
        """Finish the record with ``run_id`` in place, or append a complete one.

        The ``outcome`` is folded through :func:`_fold_outcome` (``stopped`` ->
        ``interrupted``, D-21). An id with no record (a start save that failed) is
        appended as a complete record so the run is never lost; the caller supplies
        the record's own ``trigger``/``started_ms`` for that fallback. The tuple is
        replaced before the save is awaited.
        """
        stored_outcome = _fold_outcome(outcome)
        finished = {
            "id": run_id,
            "trigger": trigger if isinstance(trigger, str) else "",
            "started_ms": (
                int(started_ms)
                if isinstance(started_ms, int) and not isinstance(started_ms, bool)
                else (int(ended_ms) if isinstance(ended_ms, int) else 0)
            ),
            "ended_ms": ended_ms,
            "outcome": stored_outcome,
            "candidates": candidates,
            "in_tokens": in_tokens,
            "out_tokens": out_tokens,
            "estimated": estimated,
            "cost": cost,
        }
        updated = False
        records: list[dict[str, Any]] = []
        for record in self._records:
            if record.get("id") == run_id:
                # Keep the record's own identity fields; overwrite the finish fields.
                merged = dict(record)
                merged.update(
                    {
                        "ended_ms": ended_ms,
                        "outcome": stored_outcome,
                        "candidates": candidates,
                        "in_tokens": in_tokens,
                        "out_tokens": out_tokens,
                        "estimated": estimated,
                        "cost": cost,
                    }
                )
                records.append({key: merged.get(key) for key in _RECORD_KEYS})
                updated = True
            else:
                records.append(record)
        if not updated:
            records.append(finished)
        if len(records) > RUN_HISTORY_MAX:
            records = records[-RUN_HISTORY_MAX:]
        self._records = tuple(records)
        await self._store.async_save({"runs": list(self._records)})

    async def async_load(self) -> list[dict[str, Any]]:
        """Load, validate and normalise the stored runs into memory (T-20-05).

        Malformed rows are dropped with one warning each. A stray ``stopped`` word is
        rewritten as ``interrupted`` and every record still ``running`` (a run cut off
        by an unclean restart) becomes ``interrupted`` with ``ended_ms`` None (D-21).
        The list is trimmed to :data:`RUN_HISTORY_MAX`. The Store is saved whenever the
        load changed anything — a dropped row, a folded outcome or a trimmed ring — so
        the cleaned state is persisted and the same malformed rows are not re-read and
        re-logged on every restart; an absent or already-clean Store writes nothing
        (D-35: the history is never seeded from the old ``last_attempt``).
        """
        data = await self._store.async_load()
        raw = data.get("runs") if isinstance(data, dict) else None
        if not isinstance(raw, list):
            raw = []
        records: list[dict[str, Any]] = []
        converted = False
        for row in raw:
            record = _valid_record(row)
            if record is None:
                _LOGGER.warning("Dropping a malformed learning-run history record")
                # Dropping is a change to persist: otherwise the malformed row stays
                # in the Store and is dropped (and warn-logged) again on every restart.
                converted = True
                continue
            if record["outcome"] == "stopped":
                record["outcome"] = "interrupted"
                converted = True
            elif record["outcome"] == "running":
                record["outcome"] = "interrupted"
                record["ended_ms"] = None
                converted = True
            records.append(record)
        if len(records) > RUN_HISTORY_MAX:
            records = records[-RUN_HISTORY_MAX:]
            # The trim is a change to persist too, so the Store never keeps rows the
            # ring has already dropped.
            converted = True
        self._records = tuple(records)
        if converted:
            await self._store.async_save({"runs": list(self._records)})
        return list(self._records)


async def async_remove_run_history_data(hass: HomeAssistant) -> None:
    """Remove the learning-runs Store on config-entry removal (D-06)."""
    await Store[dict[str, Any]](
        hass, RUN_HISTORY_STORE_VERSION, RUN_HISTORY_STORE_KEY
    ).async_remove()
