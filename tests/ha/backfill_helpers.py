"""Recorder harness for the back-fill manager tests (Phase 15, Plan 15-01).

Ports the spike harness (``.claude/skills/spike-findings-ha-powerguesser/
sources/conftest.py``) onto the repo's ``recorder_mock`` /
``mock_recorder_before_hass`` fixtures: it drives the real HA recorder with a
plain energy sensor state and ad-hoc statistics compiles, so live rows are
produced exactly as HA does.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import (
    get_metadata,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import (
    async_wait_recording_done,
    do_adhoc_statistics,
)

ENERGY_ATTRS = {
    "device_class": "energy",
    "state_class": "total_increasing",
    "unit_of_measurement": "kWh",
}


async def live_period(
    hass: HomeAssistant,
    freezer: Any,
    entity_id: str,
    start: datetime,
    value: float,
    *,
    others: dict[str, float] | None = None,
) -> None:
    """Record one state inside a 5-minute period, then compile that period."""
    freezer.move_to(start + timedelta(minutes=1))
    hass.states.async_set(entity_id, str(value), ENERGY_ATTRS)
    for oid, oval in (others or {}).items():
        hass.states.async_set(oid, str(oval), ENERGY_ATTRS)
    await async_wait_recording_done(hass)
    freezer.move_to(start + timedelta(minutes=5, seconds=10))
    do_adhoc_statistics(hass, start=start)
    await async_wait_recording_done(hass)


async def live_run(
    hass: HomeAssistant,
    freezer: Any,
    entity_id: str,
    start: datetime,
    periods: int,
    first_value: float,
    step_kwh: float,
) -> float:
    """Feed ``periods`` 5-minute periods with a rising counter. Returns last value."""
    value = first_value
    for k in range(periods):
        await live_period(
            hass, freezer, entity_id, start + timedelta(minutes=5 * k), value
        )
        value += step_kwh
    return value - step_kwh


def meta_for(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Metadata the sensor compile wrote, reused verbatim for the import."""
    found = get_metadata(hass, statistic_ids={entity_id})
    if entity_id in found:
        return dict(found[entity_id][1])
    return {
        "has_sum": True,
        "mean_type": StatisticMeanType.NONE,
        "name": None,
        "source": "recorder",
        "statistic_id": entity_id,
        "unit_class": "energy",
        "unit_of_measurement": "kWh",
    }


async def query(
    hass: HomeAssistant,
    entity_id: str,
    start: datetime,
    end: datetime,
    period: str = "hour",
    types: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Read statistics for the entity via the recorder executor."""
    res = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        start,
        end,
        {entity_id},
        period,
        {entity_id: "kWh"},
        types or {"change", "sum", "state"},
    )
    return res.get(entity_id, [])


def negatives(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rows whose recorded change is negative (a seam bug)."""
    return [
        r for r in rows if r.get("change") is not None and float(r["change"]) < -1e-9
    ]


async def snapshot(
    hass: HomeAssistant, entity_id: str, start: datetime, end: datetime
) -> dict[str, list[tuple[float, float]]]:
    """Snapshot the live ``5minute`` and ``hour`` sums over ``[start, end)``.

    Returns ``{"5minute": [(start_epoch_s, sum)], "hour": [(start_epoch_s, sum)]}``
    with sums rounded to 9 decimals, so a pre-write snapshot can be compared to the
    post-remove chain within 1e-6 (BKF-04: a remove restores the live chain exactly).
    """
    out: dict[str, list[tuple[float, float]]] = {}
    for period in ("5minute", "hour"):
        rows = await query(
            hass, entity_id, start, end, period=period, types={"sum"}
        )
        out[period] = [(float(r["start"]), round(float(r["sum"]), 9)) for r in rows]
    return out


async def all_windows_negatives(
    hass: HomeAssistant,
    entity_id: str,
    first_bf_hour: datetime,
    first_live_hour: datetime,
) -> list[tuple[str, dict[str, Any]]]:
    """Return every negative-change row across the periods the dashboard uses.

    Ports ``check_all_windows`` from spike 001-b onto the integration's own sensor:
    the hour covering the history start, an hour starting inside the back-filled
    range, the hour starting at the seam, ``5minute`` from the first live hour
    (CONTEXT D-21 accepts ``change = T + live`` on the first live 5-minute row, so
    the check starts at the seam), and the day, week and month periods. Each entry
    is ``(window_label, row)``; an empty list means no period shows a negative bar.
    """
    windows: dict[str, tuple[datetime, datetime, str]] = {
        "hour, covers history start": (
            first_bf_hour - timedelta(days=1),
            first_live_hour + timedelta(hours=5),
            "hour",
        ),
        "hour, starts inside back-fill": (
            first_bf_hour + timedelta(hours=5),
            first_live_hour + timedelta(hours=5),
            "hour",
        ),
        "hour, starts at seam": (
            first_live_hour,
            first_live_hour + timedelta(hours=5),
            "hour",
        ),
        "5minute, live": (
            first_live_hour,
            first_live_hour + timedelta(hours=5),
            "5minute",
        ),
        "day": (
            first_bf_hour - timedelta(days=1),
            first_live_hour + timedelta(days=1),
            "day",
        ),
        "week": (
            first_bf_hour - timedelta(days=8),
            first_live_hour + timedelta(days=1),
            "week",
        ),
        "month": (
            first_bf_hour - timedelta(days=40),
            first_live_hour + timedelta(days=1),
            "month",
        ),
    }
    out: list[tuple[str, dict[str, Any]]] = []
    for label, (start, end, period) in windows.items():
        rows = await query(hass, entity_id, start, end, period=period)
        for row in negatives(rows):
            out.append((label, row))
    return out
