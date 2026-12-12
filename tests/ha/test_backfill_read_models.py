"""Cross-side parity of the back-fill read models with ``frontend/src/lib/api.ts``.

Task 2 of the phase-closing plan (Plan 15-06). The served key sets of every
back-fill read model must equal the field list of the ``api.ts`` interface of the
same name, so a served key the client does not know (or a client field the server
never sends) fails here rather than at runtime. Two ``powerguesser/backfill/state``
calls sample the states that a single call cannot show at once: while a fake waiting
stage runs (a non-null ``BackfillJob`` and ``running`` true on the device detail),
and after a completed preview that carries the plug warning (a non-null
``BackfillPreview`` with its per-day table and the ``BackfillRecord``). It also pins
that every code in ``panel_api.BACKFILL_CODES`` has an ``en``/``de`` refusal sentence
and a ``strings.json`` exception (except ``invalid_request``).
"""

from __future__ import annotations

import asyncio
import datetime as _dt
import json
from pathlib import Path
from typing import Any

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import panel_api
from tests.ha.test_backfill_manager import (
    T_START,
    _buffer_last_ms,
    _ceil_hour,
    _connect,
    _energy_entity,
    _send,
    _setup_confirmed_kettle,
    _write_device_backfill,
    live_run,
)
from tests.ha.test_merge_read_models import _API_TS_PATH, _interface_fields

_ROOT = Path(__file__).resolve().parents[2]
_EN_TS = _ROOT / "frontend" / "src" / "i18n" / "en.ts"
_DE_TS = _ROOT / "frontend" / "src" / "i18n" / "de.ts"
_STRINGS = _ROOT / "custom_components" / "powerguesser" / "strings.json"


def _plug_state(hass: HomeAssistant, eid: str, name: str) -> None:
    hass.states.async_set(
        eid,
        "1200",
        {"device_class": "power", "unit_of_measurement": "W", "friendly_name": name},
    )


async def _setup_kettle_with_plug_and_hour(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> tuple[Any, str, str]:
    """A confirmed kettle, a metered device-target plug session and one live hour.

    Returns ``(entry, uuid, eid)``. The device-target session on a metered plug makes
    the preview carry the D-15 plug warning (a non-null ``BackfillPlugWarning``).
    """
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(T_START)
    _plug_state(hass, "sensor.plug_power", "Coffee Machine")
    entry = await _setup_confirmed_kettle(hass, energy_manager, std_prefs, hass_storage)
    uuid = entry.runtime_data.devices.device_for_signature("sig-kettle-2k")
    assert uuid is not None
    eid = _energy_entity(hass, entry, uuid)
    review = entry.runtime_data.learning.review
    await review.async_start_session("sensor.plug_power", "device", uuid)
    energy_manager.data = {
        "device_consumption": [
            {
                "stat_consumption": "sensor.plug_energy",
                "stat_rate": "sensor.plug_power",
                "name": "Coffee",
            }
        ]
    }
    first_live_hour = _dt_hour(_buffer_last_ms(hass))
    await live_run(hass, freezer, eid, first_live_hour, 12, 100.0, 0.1)
    await hass.async_block_till_done()
    return entry, uuid, eid


def _dt_hour(last_ms: int) -> Any:
    return _dt.datetime.fromtimestamp(
        _ceil_hour(last_ms + 1) / 1000.0, tz=dt_util.UTC
    )


async def test_api_ts_backfill_contract_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    freezer: Any,
    hass_admin_user: Any,
    hass_admin_credential: Any,
    monkeypatch: Any,
) -> None:
    """Every served back-fill key set equals its api.ts interface fields, in two samples."""
    from custom_components.powerguesser.learning import LearningSupervisor

    entry, uuid, eid = await _setup_kettle_with_plug_and_hour(
        hass, energy_manager, std_prefs, hass_storage, freezer
    )
    backfill = entry.runtime_data.backfill
    # A written back-fill first, so both samples carry a non-null BackfillRecord.
    await _write_device_backfill(hass, entry, uuid)
    assert backfill.record_view(uuid)["status"] == "written"

    ws = await _connect(hass, hass_ws_client, hass_admin_user, hass_admin_credential)

    # --- Sample 1: a fake waiting stage -> a running BackfillJob, running detail ---
    real_stage = LearningSupervisor._async_run_stage
    gate = asyncio.Event()

    async def _waiting(self: Any, stage: str, job_path: Any) -> dict[str, Any]:
        await gate.wait()
        return {"stage_dir": "", "preview": "", "row_count": 0}

    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", _waiting)
    resp = await _send(ws, {"type": "powerguesser/backfill/preview", "uuid": uuid})
    assert resp["success"] and resp["result"]["ok"] is True, resp
    await asyncio.sleep(0)
    await asyncio.sleep(0)

    state1 = (await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid}))[
        "result"
    ]
    detail1 = (
        await _send(ws, {"type": "powerguesser/devices/detail", "uuid": uuid})
    )["result"]
    assert state1["job"] is not None and state1["job"]["state"] == "running", state1["job"]
    assert detail1["backfill"]["running"] is True, detail1["backfill"]

    await backfill.async_cancel(uuid)
    monkeypatch.setattr(LearningSupervisor, "_async_run_stage", real_stage)

    # --- Sample 2: a finished preview with the plug warning + the record ---
    await backfill.async_start_preview(uuid)
    await backfill.async_wait_preview(uuid)
    await hass.async_block_till_done()
    state2 = (await _send(ws, {"type": "powerguesser/backfill/state", "uuid": uuid}))[
        "result"
    ]
    assert state2["job"] is None, state2["job"]
    preview = state2["preview"]
    assert preview is not None, state2
    assert preview["plug_warning"] is not None, preview["plug_warning"]
    assert preview["days"], preview

    parsed = _interface_fields(_API_TS_PATH.read_text(encoding="utf-8"))

    assert set(state1) == set(parsed["BackfillState"]), (
        set(state1) ^ set(parsed["BackfillState"])
    )
    assert set(state2) == set(parsed["BackfillState"])
    assert set(state1["job"]) == set(parsed["BackfillJob"]), (
        set(state1["job"]) ^ set(parsed["BackfillJob"])
    )
    assert set(preview) == set(parsed["BackfillPreview"]), (
        set(preview) ^ set(parsed["BackfillPreview"])
    )
    assert set(preview["days"][0]) == set(parsed["BackfillDay"]), (
        set(preview["days"][0]) ^ set(parsed["BackfillDay"])
    )
    assert set(preview["plug_warning"]) == set(parsed["BackfillPlugWarning"]), (
        set(preview["plug_warning"]) ^ set(parsed["BackfillPlugWarning"])
    )
    assert set(state2["record"]) == set(parsed["BackfillRecord"]), (
        set(state2["record"]) ^ set(parsed["BackfillRecord"])
    )
    assert set(detail1["backfill"]) == set(parsed["DeviceBackfill"]), (
        set(detail1["backfill"]) ^ set(parsed["DeviceBackfill"])
    )

    text = _API_TS_PATH.read_text(encoding="utf-8")
    assert "backfill" in parsed["DeviceDetail"]
    for kind in ("state", "preview", "write", "remove", "cancel"):
        assert f"powerguesser/backfill/{kind}" in text, kind


def test_refusal_codes_have_panel_strings() -> None:
    """Every BACKFILL_CODES code has an en/de refusal sentence and a strings exception."""
    en = _EN_TS.read_text(encoding="utf-8")
    de = _DE_TS.read_text(encoding="utf-8")
    exceptions = json.loads(_STRINGS.read_bytes())["exceptions"]
    for code in sorted(panel_api.BACKFILL_CODES):
        assert f'"bkf.refused.{code}"' in en, f"en.ts missing bkf.refused.{code}"
        assert f'"bkf.refused.{code}"' in de, f"de.ts missing bkf.refused.{code}"
        if code == "invalid_request":
            continue
        assert f"backfill_{code}" in exceptions, f"strings.json missing backfill_{code}"
