"""Cross-side parity of the Share read models with ``frontend/src/lib/api.ts``.

Task 2 of Plan 16-10. The key sets ``powerguesser/share/state`` serves for the
state, a row, a build, a section and a job must equal the field list of the
``api.ts`` interface of the same name, so a served key the panel does not know (or
a panel field the server never sends) fails here rather than at runtime. Three
samples show what one call cannot: a running job over rows (the job's ``code`` is
``None`` while running), a ready build that is stale, and a failed job (``too_large``
through a patched ``EXPORT_LIMIT_BYTES``). It also pins that the refusal codes, the
refusal banner strings and the category list agree across the two sides.

Plan 17-11 adds the nested ``upload`` object: its key set, the consent object and the
status object equal ``ShareUpload``, ``ShareUploadConsent`` and ``ShareUploadStatus`` in
four samples (no consent, consent given, an upload held in flight, and after an ok
upload with the weekly schedule on), and ``api.ts`` names the four ``upload_*`` commands.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import re
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.powerguesser import panel_api, share
from custom_components.powerguesser.const import DEFAULT_UPLOAD_ENDPOINT
from custom_components.powerguesser.engine.learning.prompts import CATEGORIES
from tests.ha.share_helpers import (
    async_build_bundle,
    async_give_upload_consent,
    async_setup_share,
    ws_send,
)
from tests.ha.test_merge_read_models import _API_TS_PATH, _interface_fields
from tests.ha.test_share_state import _gate_stage

_ROOT = Path(__file__).resolve().parents[2]
_SHARE_VIEW_TS = _ROOT / "frontend" / "src" / "lib" / "share-view.ts"
_EN_TS = _ROOT / "frontend" / "src" / "i18n" / "en.ts"
_DE_TS = _ROOT / "frontend" / "src" / "i18n" / "de.ts"
_STRINGS = _ROOT / "custom_components" / "powerguesser" / "strings.json"

_IDS = itertools.count(1)


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


async def _state(ws: Any) -> dict[str, Any]:
    answer = await _send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


def _keys(served: dict[str, Any]) -> set[str]:
    return set(served)


async def test_state_keys_match_api(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """Every served Share key set equals its api.ts interface fields, in three samples."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    manager = entry.runtime_data.share
    parsed = _interface_fields(_API_TS_PATH.read_text(encoding="utf-8"))

    # --- Sample 1: a running job over rows (no build yet) -------------------------
    release = _gate_stage(monkeypatch)
    await manager.async_start_build()
    running = await _state(ws)
    assert running["job"] == {"state": "running", "code": None}, running["job"]
    assert running["rows"], running
    assert running["build"] is None, running["build"]
    assert _keys(running) == set(parsed["ShareState"]), (
        _keys(running) ^ set(parsed["ShareState"])
    )
    assert _keys(running["rows"][0]) == set(parsed["ShareRow"]), (
        _keys(running["rows"][0]) ^ set(parsed["ShareRow"])
    )
    assert _keys(running["job"]) == set(parsed["ShareJob"]) == {"state", "code"}
    assert _keys(running["consent"]) == {"window"}

    # --- Sample 2: a ready build that a consent change made stale ----------------
    release.set()
    await manager.async_wait_build()
    await hass.async_block_till_done()
    answer = await _send(ws, {"type": "powerguesser/share/set_consent", "window": True})
    assert answer["success"] is True, answer
    stale = await _state(ws)
    assert stale["stale"] == "consent", stale
    assert stale["job"] is None, stale["job"]
    build = stale["build"]
    assert build is not None and build["sections"], build
    assert _keys(stale) == set(parsed["ShareState"])
    assert _keys(build) == set(parsed["ShareBuild"]), _keys(build) ^ set(parsed["ShareBuild"])
    for section in build["sections"]:
        assert _keys(section) == set(parsed["ShareSection"]), (
            _keys(section) ^ set(parsed["ShareSection"])
        )

    # --- Sample 3: a failed job (too_large), the previous build untouched --------
    monkeypatch.setattr(share, "EXPORT_LIMIT_BYTES", 16)
    await manager.async_start_build()
    await manager.async_wait_build()
    await hass.async_block_till_done()
    failed = await _state(ws)
    assert failed["job"] == {"state": "failed", "code": "too_large"}, failed["job"]
    assert failed["build"] == build, "a failed build leaves the previous build as it was"
    assert _keys(failed) == set(parsed["ShareState"])
    assert _keys(failed["job"]) == set(parsed["ShareJob"]) == {"state", "code"}

    # The nested upload object is served in every sample, consent or not (Plan 17-11).
    for served in (running, stale, failed):
        assert _keys(served["upload"]) == set(parsed["ShareUpload"]), (
            _keys(served["upload"]) ^ set(parsed["ShareUpload"])
        )
        assert served["upload"]["consent"] is None, served["upload"]

    text = _API_TS_PATH.read_text(encoding="utf-8")
    for kind in ("state", "build", "set_consent", "set_category"):
        assert f"powerguesser/share/{kind}" in text, kind


async def test_upload_keys_match_api(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
) -> None:
    """The nested upload read model equals ShareUpload, ShareUploadConsent and ShareUploadStatus.

    Four samples: no consent; consent given; an upload held in flight by an
    aioclient_mock side_effect gate (``job == {"state": "running"}``); after an ok
    upload with the weekly schedule on (the status object is served). The four
    ``powerguesser/share/upload_*`` command names appear in api.ts.
    """
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    parsed = _interface_fields(_API_TS_PATH.read_text(encoding="utf-8"))
    upload_keys = set(parsed["ShareUpload"])
    consent_keys = set(parsed["ShareUploadConsent"])
    status_keys = set(parsed["ShareUploadStatus"])
    assert consent_keys and status_keys and upload_keys

    async def state() -> dict[str, Any]:
        answer = await ws_send(ws, {"type": "powerguesser/share/state"})
        assert answer["success"], answer
        assert answer["result"]["ok"] is True, answer
        return answer["result"]["state"]

    # --- Sample 1: no consent -----------------------------------------------------
    served = (await state())["upload"]
    assert _keys(served) == upload_keys, _keys(served) ^ upload_keys
    assert served["consent"] is None
    assert served["status"] is None
    assert served["job"] is None
    assert served["renewal"] == []

    # --- Sample 2: consent given --------------------------------------------------
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]
    await async_give_upload_consent(hass, ws)
    served = (await state())["upload"]
    assert _keys(served) == upload_keys, _keys(served) ^ upload_keys
    assert served["consent"] is not None
    assert _keys(served["consent"]) == consent_keys, _keys(served["consent"]) ^ consent_keys

    # The consent changed the build's inputs: build again so the shown file is current.
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]

    # --- Sample 3: an upload held in flight ---------------------------------------
    in_flight = asyncio.Event()
    release = asyncio.Event()

    async def held(method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        in_flight.set()
        await release.wait()
        return AiohttpClientMockResponse(method, url, status=204)

    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, side_effect=held)
    started = await ws_send(ws, {"type": "powerguesser/share/upload_now", "build_id": build_id})
    assert started["result"]["ok"] is True, started
    await asyncio.wait_for(in_flight.wait(), timeout=10)
    served = (await state())["upload"]
    assert served["job"] == {"state": "running"}, served["job"]
    assert _keys(served) == upload_keys, _keys(served) ^ upload_keys
    assert _keys(served["consent"]) == consent_keys
    release.set()
    await entry.runtime_data.share_upload.async_wait_upload()
    await hass.async_block_till_done()

    # --- Sample 4: after an ok upload with the schedule on ------------------------
    answer = await ws_send(
        ws, {"type": "powerguesser/share/upload_schedule", "enabled": True}
    )
    assert answer["result"]["ok"] is True, answer
    served = (await state())["upload"]
    assert served["job"] is None
    assert served["consent"]["schedule"] is True
    assert served["status"] is not None
    assert served["status"]["last_outcome"] == "ok"
    assert _keys(served) == upload_keys, _keys(served) ^ upload_keys
    assert _keys(served["consent"]) == consent_keys
    assert _keys(served["status"]) == status_keys, _keys(served["status"]) ^ status_keys

    text = _API_TS_PATH.read_text(encoding="utf-8")
    for kind in ("upload_consent", "upload_now", "upload_schedule", "upload_revoke"):
        assert f"powerguesser/share/{kind}" in text, kind


def _known_refusal_codes() -> list[str]:
    """The ``KNOWN_SHARE_REFUSAL_CODES`` array of share-view.ts, in order."""
    source = _SHARE_VIEW_TS.read_text(encoding="utf-8")
    match = re.search(
        r"export const KNOWN_SHARE_REFUSAL_CODES: readonly string\[\] = \[(.*?)\];",
        source,
        flags=re.DOTALL,
    )
    assert match, "share-view.ts must declare KNOWN_SHARE_REFUSAL_CODES"
    return re.findall(r'"(\w+)"', match.group(1))


def test_refusal_codes_match() -> None:
    """The server's closed refusal set equals the panel's known-code array."""
    known = _known_refusal_codes()
    assert known, "the parsed array must not be empty"
    assert len(known) == len(set(known)), known
    assert set(known) == set(panel_api.SHARE_CODES), set(known) ^ set(panel_api.SHARE_CODES)


def test_refusal_codes_have_panel_strings() -> None:
    """Every banner key shareRefusalKey can return, and every code, has its string."""
    en = _EN_TS.read_text(encoding="utf-8")
    de = _DE_TS.read_text(encoding="utf-8")
    source = _SHARE_VIEW_TS.read_text(encoding="utf-8")
    match = re.search(
        r"export function shareRefusalKey\(.*?\n\}\n", source, flags=re.DOTALL
    )
    assert match, "share-view.ts must declare shareRefusalKey"
    keys = sorted(set(re.findall(r'"(banner\.share_\w+)"', match.group(0))))
    assert keys, "shareRefusalKey must return banner.share_* keys"
    for key in keys:
        assert f'"{key}"' in en, f"en.ts missing {key}"
        assert f'"{key}"' in de, f"de.ts missing {key}"
    exceptions = json.loads(_STRINGS.read_bytes())["exceptions"]
    for code in sorted(panel_api.SHARE_CODES):
        if code == "invalid_request":
            continue
        assert f"share_{code}" in exceptions, f"strings.json missing share_{code}"


def test_categories_match() -> None:
    """api.ts SHARE_CATEGORIES equals engine.learning.prompts.CATEGORIES, in order."""
    source = _API_TS_PATH.read_text(encoding="utf-8")
    match = re.search(
        r"export const SHARE_CATEGORIES = \[(.*?)\] as const;", source, flags=re.DOTALL
    )
    assert match, "api.ts must declare SHARE_CATEGORIES"
    assert re.findall(r'"(\w+)"', match.group(1)) == list(CATEGORIES)
