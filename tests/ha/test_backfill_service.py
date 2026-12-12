"""Service contract tests for ``powerguesser.backfill_device`` (Phase 15, Plan 15-06).

Task 1 of the phase-closing plan: the headless entry point (D-07, D-17). An admin
calls the service with a device and ``dry_run`` true (the default) and sees the
preview summary to its end; ``dry_run: false`` writes only what the dry run showed
(no cached preview -> ``preview_required``; a mismatching token -> ``conflict``;
an empty ``expect`` from a cleared Developer Tools field is omitted; an unvalidated
device needs ``acknowledge_estimate``; a read-only caller gets ``Unauthorized``).
The service never runs the replay itself and never re-runs it on a write (BKF-02).
"""

from __future__ import annotations

import datetime as _dt
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.powerguesser.const import DOMAIN, SERVICE_BACKFILL_DEVICE
from tests.ha.backfill_helpers import query
from tests.ha.test_backfill_manager import (
    T_START,
    _buffer_last_ms,
    _ceil_hour,
    _energy_entity,
    _read_preview,
    _setup_confirmed_kettle,
    live_run,
)


def _device_id_for(hass: HomeAssistant, entry: Any, uuid: str) -> str:
    """The device registry id of a confirmed device, via its energy entity entry."""
    ent_reg = er.async_get(hass)
    eid = ent_reg.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_{uuid}_energy"
    )
    assert eid is not None
    reg_entry = ent_reg.async_get(eid)
    assert reg_entry is not None and reg_entry.device_id is not None
    return reg_entry.device_id


async def _setup_confirmed_kettle_with_hour(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> tuple[Any, str, str, str]:
    """A confirmed kettle plus one live UTC hour; return (entry, uuid, eid, device_id)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    first_live_hour = _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()
    return entry, uuid, eid, _device_id_for(hass, entry, uuid)


def _first_live_hour(hass: HomeAssistant) -> _dt.datetime:
    return _dt.datetime.fromtimestamp(
        _ceil_hour(_buffer_last_ms(hass) + 1) / 1000.0, tz=dt_util.UTC
    )


async def _call_backfill(
    hass: HomeAssistant, device_id: str, **data: Any
) -> dict[str, Any]:
    """Call ``powerguesser.backfill_device`` as an admin and return the response."""
    return await hass.services.async_call(
        DOMAIN,
        SERVICE_BACKFILL_DEVICE,
        {"device_id": device_id, **data},
        blocking=True,
        return_response=True,
    )


async def test_service_dry_run_returns_summary(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """dry_run true (and omitted) returns status preview with a 16-hex expect and days."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    first_live_hour = _first_live_hour(hass)

    res = await _call_backfill(hass, device_id, dry_run=True)

    assert res["status"] == "preview", res
    token = res["expect"]
    assert isinstance(token, str) and len(token) == 16, token
    assert res["range_start"].endswith("+00:00"), res["range_start"]
    assert res["range_end"].endswith("+00:00"), res["range_end"]
    assert res["range_end"] == first_live_hour.isoformat(), res["range_end"]
    assert res["total_kwh"] > 0.0, res
    assert res["row_count"] > 0, res
    assert res["days"], res

    # The default (omitted dry_run) behaves exactly like dry_run true.
    res_default = await _call_backfill(hass, device_id)
    assert res_default["status"] == "preview", res_default
    # No statistics row was written before the first live hour.
    rows = await query(
        hass, eid, dt_util.utc_from_timestamp(0), first_live_hour, "hour", {"change"}
    )
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []


async def test_service_write_requires_preview(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """dry_run false with no cached preview raises backfill_preview_required."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    first_live_hour = _first_live_hour(hass)

    with pytest.raises(ServiceValidationError) as exc:
        await _call_backfill(hass, device_id, dry_run=False, acknowledge_estimate=True)
    assert exc.value.translation_key == "backfill_preview_required", exc.value

    rows = await query(
        hass, eid, dt_util.utc_from_timestamp(0), first_live_hour, "hour", {"change"}
    )
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []
    assert entry.runtime_data.backfill.record_view(uuid) is None


async def test_service_write_uses_cached_preview(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dry run then a write imports exactly the previewed rows; the replay ran once."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    backfill = entry.runtime_data.backfill

    from custom_components.powerguesser.learning import LearningSupervisor

    started: list[str] = []
    real = LearningSupervisor.async_start_exclusive_stage

    async def _spy(self: Any, stage: str, job_path: Any, *, on_progress: Any = None) -> Any:
        started.append(stage)
        return await real(self, stage, job_path, on_progress=on_progress)

    monkeypatch.setattr(LearningSupervisor, "async_start_exclusive_stage", _spy)

    preview_res = await _call_backfill(hass, device_id, dry_run=True)
    rows = _read_preview(hass, uuid)["rows"]

    write_res = await _call_backfill(
        hass, device_id, dry_run=False, acknowledge_estimate=True
    )
    assert write_res["status"] == "written", write_res
    assert write_res["row_count"] == preview_res["row_count"], write_res
    assert abs(write_res["total_kwh"] - preview_res["total_kwh"]) < 1e-9, write_res
    assert started == ["backfill"], started  # the replay ran once across dry run and write

    first_live_hour = _first_live_hour(hass)
    start = dt_util.utc_from_timestamp(rows[0][0] / 1000.0 - 3600.0)
    end = dt_util.utc_from_timestamp(first_live_hour.timestamp() + 3600.0)
    hour_rows = await query(hass, eid, start, end, "hour", {"change"})
    by_start = {int(r["start"]): r for r in hour_rows}
    for start_ms, kwh, _sum in rows:
        sec = int(start_ms / 1000)
        assert abs(float(by_start[sec]["change"]) - float(kwh)) < 1e-6
    assert backfill.record_view(uuid)["status"] == "written"


async def test_service_blank_expect_is_omitted(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A blank expect "" (a cleared form field) writes the cached preview, not a refusal."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    preview_res = await _call_backfill(hass, device_id, dry_run=True)

    write_res = await _call_backfill(
        hass, device_id, dry_run=False, acknowledge_estimate=True, expect=""
    )
    assert write_res["status"] == "written", write_res
    assert write_res["row_count"] == preview_res["row_count"], write_res


async def test_service_write_stale_expect(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A wrong 16-hex expect raises backfill_conflict and writes nothing."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    first_live_hour = _first_live_hour(hass)
    await _call_backfill(hass, device_id, dry_run=True)

    with pytest.raises(ServiceValidationError) as exc:
        await _call_backfill(
            hass,
            device_id,
            dry_run=False,
            acknowledge_estimate=True,
            expect="f" * 16,
        )
    assert exc.value.translation_key == "backfill_conflict", exc.value

    rows = await query(
        hass, eid, dt_util.utc_from_timestamp(0), first_live_hour, "hour", {"change"}
    )
    assert [r for r in rows if int(r["start"]) < first_live_hour.timestamp()] == []
    assert entry.runtime_data.backfill.record_view(uuid) is None


async def test_service_acknowledge_required(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """An unvalidated device without acknowledge_estimate raises backfill_acknowledge_required."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    await _call_backfill(hass, device_id, dry_run=True)

    with pytest.raises(ServiceValidationError) as exc:
        await _call_backfill(hass, device_id, dry_run=False, acknowledge_estimate=False)
    assert exc.value.translation_key == "backfill_acknowledge_required", exc.value
    assert entry.runtime_data.backfill.record_view(uuid) is None


async def test_service_unknown_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
) -> None:
    """A device_id that is not a PowerGuesser device raises backfill_not_confirmed."""
    await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    with pytest.raises(ServiceValidationError) as exc:
        await _call_backfill(hass, "not-a-powerguesser-device", dry_run=True)
    assert exc.value.translation_key == "backfill_not_confirmed", exc.value


async def test_service_admin_only(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_read_only_user: Any,
) -> None:
    """A read-only user calling backfill_device gets Unauthorized."""
    entry, uuid, eid, device_id = await _setup_confirmed_kettle_with_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    ctx = Context(user_id=hass_read_only_user.id)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_BACKFILL_DEVICE,
            {"device_id": device_id, "dry_run": True},
            blocking=True,
            return_response=True,
            context=ctx,
        )
