"""The upload consent: its own Store, its binding and its refusals (Phase 17, Plan 17-01).

The upload consent is separate from the LLM consent (D-04), default off, and bound to
the endpoint origin, the bundle schema version, the consent text version and the
power-window scope (D-07). A consent write must echo what the panel showed
(UI-SPEC S44); any drift pauses uploads and ``upload.renewal`` lists the differing
codes in the fixed order endpoint, schema, text, scope. Every refusal makes zero
outbound requests. The endpoint override (OQ-3) fails closed.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import hashlib
from pathlib import Path
from typing import Any

import pytest
from yarl import URL

from homeassistant.core import HomeAssistant

from custom_components.powerguesser import share_upload
from custom_components.powerguesser.const import (
    BUFFER_DIR,
    CONF_SHARE_ENDPOINT,
    CONF_SHARE_WINDOW,
    CONSENT_STORE_KEY,
    CONSENT_TEXT_VERSION,
    DEFAULT_UPLOAD_ENDPOINT,
    EXPORT_DIR,
    EXPORT_LIMIT_BYTES,
    SHARE_UPLOAD_STORE_KEY,
    UPLOAD_WEEK_S,
)
from custom_components.powerguesser.engine.export.schema import SCHEMA_VERSION
from custom_components.powerguesser.learning import LearningSupervisor
from tests.conftest import async_set_power, async_setup_via_flow
from tests.ha.share_helpers import (
    async_build_bundle,
    async_give_upload_consent,
    async_setup_share,
    ws_send,
)

DEFAULT_HOST = URL(DEFAULT_UPLOAD_ENDPOINT).host
OVERRIDE_URL = "https://override.example.test:8443/v1/up"
OVERRIDE_HOST = "override.example.test"


async def _state(ws: Any) -> dict[str, Any]:
    answer = await ws_send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


async def _consent(ws: Any, **overrides: Any) -> dict[str, Any]:
    """Send an upload_consent frame (valid by default, fields overridable)."""
    message: dict[str, Any] = {
        "type": "powerguesser/share/upload_consent",
        "occupants": True,
        "consent_text_version": CONSENT_TEXT_VERSION,
        "schema_version": SCHEMA_VERSION,
        "host": DEFAULT_HOST,
    }
    message.update(overrides)
    return await ws_send(ws, message)


async def _upload_now(ws: Any, build_id: str) -> dict[str, Any]:
    return await ws_send(ws, {"type": "powerguesser/share/upload_now", "build_id": build_id})


def _refused_code(answer: dict[str, Any]) -> str:
    assert answer["success"] is True, answer
    assert answer["result"]["ok"] is False, answer
    return answer["result"]["refused"]["code"]


async def _setup_light(
    hass: HomeAssistant, energy_manager: Any, std_prefs: dict[str, Any]
) -> Any:
    energy_manager.data = std_prefs
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    return await async_setup_via_flow(hass)


async def _set_options(hass: HomeAssistant, entry: Any, **changes: Any) -> None:
    options = {**entry.options, **changes}
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()


def _drop_option(hass: HomeAssistant, entry: Any, key: str) -> None:
    options = {k: v for k, v in entry.options.items() if k != key}
    hass.config_entries.async_update_entry(entry, options=options)


def _stored(hass_storage: dict[str, Any]) -> dict[str, Any] | None:
    item = hass_storage.get(SHARE_UPLOAD_STORE_KEY)
    return None if item is None else item["data"]


class _Resp:
    """An async-context response whose entry can be held open by an event."""

    status = 204

    def __init__(self, gate: asyncio.Event | None) -> None:
        self._gate = gate

    class content:  # noqa: N801 - mimics the aiohttp stream attribute
        @staticmethod
        async def read(_n: int = -1) -> bytes:
            return b""

    async def __aenter__(self) -> _Resp:
        if self._gate is not None:
            await self._gate.wait()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None


def _fake_post(monkeypatch: pytest.MonkeyPatch, entry: Any, gate: asyncio.Event | None) -> list[str]:
    """Replace the manager's session post; returns the list of posted urls."""
    posted: list[str] = []

    def post(url: str, **kwargs: Any) -> _Resp:
        posted.append(str(url))
        return _Resp(gate)

    monkeypatch.setattr(entry.runtime_data.share_upload._session, "post", post)
    return posted


# ---------------------------------------------------------------------------
# The store: separate, default off
# ---------------------------------------------------------------------------


async def test_store_is_separate_and_default_off(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A fresh install has no upload consent; the LLM consent Store is never touched (D-04)."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert _stored(hass_storage) is None
    upload = (await _state(ws))["upload"]
    assert upload["consent"] is None
    assert upload["renewal"] == []
    assert upload["status"] is None
    assert upload["job"] is None
    assert upload["preview_uploaded"] is False
    assert entry.runtime_data.share_upload._store.consent is None

    llm_before = hass_storage.get(CONSENT_STORE_KEY)
    await async_give_upload_consent(hass, ws)
    stored = _stored(hass_storage)
    assert stored is not None and stored["consent"] is not None
    assert set(stored["consent"]) == {
        "endpoint_origin",
        "schema_version",
        "consent_text_version",
        "scope_window",
        "schedule_allowed",
        "donor_id",
        "given_at",
        "offset_s",
    }
    assert stored["status"] == {
        "last_attempt_at": None,
        "last_outcome": None,
        "last_code": None,
        "last_ok_bytes": None,
        "last_ok_sha": None,
        "failures": 0,
        "next_upload_at": None,
    }
    assert hass_storage.get(CONSENT_STORE_KEY) == llm_before


async def test_consent_mismatch_records_nothing(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """A stale text version, schema version or host is refused and nothing is stored (S44)."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    for field, wrong in (
        ("consent_text_version", CONSENT_TEXT_VERSION + 1),
        ("schema_version", SCHEMA_VERSION + 1),
        ("host", "wrong.example.test"),
        ("consent_text_version", True),
    ):
        answer = await _consent(ws, **{field: wrong})
        assert _refused_code(answer) == "consent_mismatch", (field, wrong)
        assert _stored(hass_storage) is None
        assert entry.runtime_data.share_upload._store.consent is None
        assert aioclient_mock.call_count == 0


async def test_occupants_must_be_true(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """Only the JSON boolean true passes: false, 1 and "true" are refused by the schema."""
    await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    for bad in (False, 1, "true", None):
        answer = await _consent(ws, occupants=bad)
        assert answer["success"] is False, (bad, answer)
        assert answer["error"]["code"] == "invalid_format", (bad, answer)
        assert _stored(hass_storage) is None
        assert aioclient_mock.call_count == 0


async def test_new_id_per_consent(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """Every consent, a re-consent in the renewal state included, rolls a new ID and offset."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    first = _stored(hass_storage)["consent"]  # type: ignore[index]
    # Drift (the window option) puts the consent into the renewal state.
    await _set_options(hass, entry, **{CONF_SHARE_WINDOW: True})
    assert (await _state(ws))["upload"]["renewal"] == ["scope"]
    await async_give_upload_consent(hass, ws)
    second = _stored(hass_storage)["consent"]  # type: ignore[index]
    assert first["donor_id"] != second["donor_id"]
    for record in (first, second):
        assert 0 <= record["offset_s"] < UPLOAD_WEEK_S
        assert record["schedule_allowed"] is False
    assert second["scope_window"] is True
    assert (await _state(ws))["upload"]["renewal"] == []
    assert (await _state(ws))["upload"]["consent"]["id8"] == second["donor_id"][:8]


# ---------------------------------------------------------------------------
# The renewal codes
# ---------------------------------------------------------------------------


def _record(**over: Any) -> Any:
    base = {
        "endpoint_origin": share_upload.current_origin(DEFAULT_UPLOAD_ENDPOINT),
        "schema_version": SCHEMA_VERSION,
        "consent_text_version": CONSENT_TEXT_VERSION,
        "scope_window": False,
        "schedule_allowed": False,
        "donor_id": "00000000-0000-4000-8000-000000000000",
        "given_at": "2026-12-09T10:00:00+00:00",
        "offset_s": 0,
    }
    base.update(over)
    return base


def test_renewal_codes_pure_function() -> None:
    """The pure function: no consent gives [], each drift one code, all four in the fixed order."""
    kwargs: dict[str, Any] = {
        "url": DEFAULT_UPLOAD_ENDPOINT,
        "schema_version": SCHEMA_VERSION,
        "text_version": CONSENT_TEXT_VERSION,
        "window_now": False,
    }
    assert share_upload.renewal_codes(None, **kwargs) == []
    assert share_upload.renewal_codes(_record(), **kwargs) == []
    assert share_upload.renewal_codes(_record(), **{**kwargs, "url": OVERRIDE_URL}) == ["endpoint"]
    assert share_upload.renewal_codes(_record(), **{**kwargs, "url": None}) == ["endpoint"]
    assert share_upload.renewal_codes(_record(), **{**kwargs, "schema_version": 9}) == ["schema"]
    assert share_upload.renewal_codes(_record(), **{**kwargs, "text_version": 9}) == ["text"]
    assert share_upload.renewal_codes(_record(), **{**kwargs, "window_now": True}) == ["scope"]
    assert share_upload.renewal_codes(
        _record(),
        url=OVERRIDE_URL,
        schema_version=9,
        text_version=9,
        window_now=True,
    ) == ["endpoint", "schema", "text", "scope"]
    # The origin is compared, never the URL string: another path is no drift.
    assert share_upload.renewal_codes(
        _record(), **{**kwargs, "url": "https://" + DEFAULT_HOST + "/other/path"}
    ) == []


async def test_renewal_codes_in_fixed_order(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each drift one at a time gives one code; all four give the fixed order (D-07)."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    assert (await _state(ws))["upload"]["renewal"] == []

    with monkeypatch.context() as patch:
        patch.setattr(share_upload, "CONSENT_TEXT_VERSION", CONSENT_TEXT_VERSION + 1)
        assert (await _state(ws))["upload"]["renewal"] == ["text"]
    with monkeypatch.context() as patch:
        patch.setattr(share_upload, "SCHEMA_VERSION", SCHEMA_VERSION + 1)
        assert (await _state(ws))["upload"]["renewal"] == ["schema"]

    await _set_options(hass, entry, **{CONF_SHARE_WINDOW: True})
    assert (await _state(ws))["upload"]["renewal"] == ["scope"]
    await _set_options(hass, entry, **{CONF_SHARE_WINDOW: False})
    assert (await _state(ws))["upload"]["renewal"] == []

    await _set_options(hass, entry, **{CONF_SHARE_ENDPOINT: OVERRIDE_URL})
    assert (await _state(ws))["upload"]["renewal"] == ["endpoint"]

    await _set_options(hass, entry, **{CONF_SHARE_WINDOW: True})
    with monkeypatch.context() as patch:
        patch.setattr(share_upload, "CONSENT_TEXT_VERSION", CONSENT_TEXT_VERSION + 1)
        patch.setattr(share_upload, "SCHEMA_VERSION", SCHEMA_VERSION + 1)
        assert (await _state(ws))["upload"]["renewal"] == [
            "endpoint",
            "schema",
            "text",
            "scope",
        ]


async def test_scope_compares_with_is_true(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A stored truthy non-bool never counts as the consented window (SHARE-03 identity rule)."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    for truthy in (1, "true", "yes"):
        await _set_options(hass, entry, **{CONF_SHARE_WINDOW: truthy})
        assert (await _state(ws))["upload"]["renewal"] == [], truthy
    await _set_options(hass, entry, **{CONF_SHARE_WINDOW: True})
    assert (await _state(ws))["upload"]["renewal"] == ["scope"]


# ---------------------------------------------------------------------------
# Upload now refusals: closed codes, zero requests
# ---------------------------------------------------------------------------


async def test_upload_now_refusals(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every refusal is a closed code and no request is made."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    any_id = "a" * 64

    # No consent -> consent_required, even for an id that looks fine.
    assert _refused_code(await _upload_now(ws, any_id)) == "consent_required"

    # Consent but no build yet, and malformed ids -> stale_build.
    await async_give_upload_consent(hass, ws)
    assert _refused_code(await _upload_now(ws, any_id)) == "stale_build"
    for bad in ("", "abc", "A" * 64, "g" * 64, "a" * 63, "a" * 65):
        assert _refused_code(await _upload_now(ws, bad)) == "stale_build", bad

    # A build exists but the id is not the latest one.
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]
    other = "b" * 64 if build_id[0] != "b" else "c" * 64
    assert _refused_code(await _upload_now(ws, other)) == "stale_build"

    # Expired: the stored file is gone.
    path = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}.json.gz"))
    saved = path.read_bytes()
    path.unlink()
    assert (await _state(ws))["stale"] == "expired"
    assert _refused_code(await _upload_now(ws, build_id)) == "stale_build"
    path.write_bytes(saved)
    assert (await _state(ws))["stale"] is None

    # Renewal non-empty (the window consent changed after the upload consent).
    answer = await ws_send(ws, {"type": "powerguesser/share/set_consent", "window": True})
    assert answer["success"] is True, answer
    assert (await _state(ws))["upload"]["renewal"] == ["scope"]
    assert _refused_code(await _upload_now(ws, build_id)) == "consent_required"

    # Re-consent: the shown preview is stale (its window consent differs) -> stale_build.
    await async_give_upload_consent(hass, ws)
    state = await _state(ws)
    assert state["stale"] == "consent"
    assert _refused_code(await _upload_now(ws, build_id)) == "stale_build"
    assert aioclient_mock.call_count == 0

    # Single flight: a second Upload now while one runs is refused upload_busy.
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]
    gate = asyncio.Event()
    posted = _fake_post(monkeypatch, entry, gate)
    started = await _upload_now(ws, build_id)
    assert started["result"]["ok"] is True, started
    assert (await _state(ws))["upload"]["job"] == {"state": "running"}
    assert _refused_code(await _upload_now(ws, build_id)) == "upload_busy"
    gate.set()
    await entry.runtime_data.share_upload.async_wait_upload()
    assert len(posted) == 1
    assert aioclient_mock.call_count == 0
    assert (await _state(ws))["upload"]["status"]["last_outcome"] == "ok"


# ---------------------------------------------------------------------------
# The endpoint override (OQ-3)
# ---------------------------------------------------------------------------


def test_resolve_endpoint_validation() -> None:
    """Only an https URL with a host and no userinfo, query or fragment overrides the default."""
    resolve = share_upload.resolve_endpoint
    assert resolve({}) == DEFAULT_UPLOAD_ENDPOINT
    assert resolve({CONF_SHARE_ENDPOINT: OVERRIDE_URL}) == OVERRIDE_URL
    for bad in (
        "http://override.example.test/v1/up",
        "https://user:pw@override.example.test/v1/up",
        "https://user@override.example.test/v1/up",
        "https://override.example.test/v1/up?x=1",
        "https://override.example.test/v1/up?",
        "https://override.example.test/v1/up#frag",
        "https://override.example.test/v1/up#",
        "https:///v1/up",
        "ftp://override.example.test/v1/up",
        "override.example.test/v1/up",
        "",
        None,
        5,
    ):
        assert resolve({CONF_SHARE_ENDPOINT: bad}) is None, bad


async def test_endpoint_override(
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
    """A valid override is used and its origin bound; an invalid one fails closed."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    build_id = (await async_build_bundle(hass, entry, client))["build_id"]

    await _set_options(hass, entry, **{CONF_SHARE_ENDPOINT: OVERRIDE_URL})
    assert (await _state(ws))["upload"]["endpoint_host"] == OVERRIDE_HOST
    # The default host no longer matches; the override host does.
    assert _refused_code(await _consent(ws)) == "consent_mismatch"
    await async_give_upload_consent(hass, ws, host=OVERRIDE_HOST)
    stored = _stored(hass_storage)["consent"]  # type: ignore[index]
    assert stored["endpoint_origin"] == f"https://{OVERRIDE_HOST}:8443"

    aioclient_mock.post(OVERRIDE_URL, status=204)
    answer = await _upload_now(ws, build_id)
    assert answer["result"]["ok"] is True, answer
    await entry.runtime_data.share_upload.async_wait_upload()
    assert aioclient_mock.call_count == 1
    assert str(aioclient_mock.mock_calls[0][1]) == OVERRIDE_URL
    aioclient_mock.clear_requests()

    # Invalid overrides: no host, consent refused, upload refused, zero requests.
    for bad in (
        "http://override.example.test/v1/up",
        "https://user:pw@override.example.test/v1/up",
        "https://override.example.test/v1/up?x=1",
        "https://override.example.test/v1/up#frag",
    ):
        await _set_options(hass, entry, **{CONF_SHARE_ENDPOINT: bad})
        upload = (await _state(ws))["upload"]
        assert upload["endpoint_host"] is None, bad
        assert upload["renewal"] == ["endpoint"], bad
        assert _refused_code(await _consent(ws, host=OVERRIDE_HOST)) == "consent_mismatch", bad
        assert _refused_code(await _consent(ws, host=None)) == "consent_mismatch", bad
        assert _refused_code(await _upload_now(ws, build_id)) == "consent_required", bad
        assert aioclient_mock.call_count == 0, bad


async def test_null_host_is_consent_mismatch(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> None:
    """The panel echoes a null endpoint_host: the typed refusal, never invalid_format."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await _set_options(hass, entry, **{CONF_SHARE_ENDPOINT: "http://override.example.test/x"})
    assert (await _state(ws))["upload"]["endpoint_host"] is None
    answer = await _consent(ws, host=None)
    assert answer["success"] is True, answer
    assert _refused_code(answer) == "consent_mismatch"
    assert _stored(hass_storage) is None
    assert aioclient_mock.call_count == 0


# ---------------------------------------------------------------------------
# The client-side size cap and the stored timestamps
# ---------------------------------------------------------------------------


async def test_oversize_file_not_sent(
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
    """A stored file larger than EXPORT_LIMIT_BYTES is not sent: failed/too_large."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    await async_build_bundle(hass, entry, client)
    share_mgr = entry.runtime_data.share
    manifest = share_mgr.latest_manifest()
    assert manifest is not None

    # Plant an oversize file under its own sha name, with a matching manifest.
    big = b"\0" * (EXPORT_LIMIT_BYTES + 1)
    big_sha = hashlib.sha256(big).hexdigest()
    Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{big_sha}.json.gz")).write_bytes(big)
    share_mgr._manifest = {**manifest, "build_id": big_sha}

    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    await async_give_upload_consent(hass, ws)
    answer = await _upload_now(ws, big_sha)
    assert answer["result"]["ok"] is True, answer
    await entry.runtime_data.share_upload.async_wait_upload()
    assert aioclient_mock.call_count == 0
    status = (await _state(ws))["upload"]["status"]
    assert status["last_outcome"] == "failed"
    assert status["last_code"] == "too_large"
    assert status["failures"] == 1


async def test_timestamps_round_trip(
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
    """Stored times are timezone-aware UTC ISO-8601 and read back unchanged after a reload."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    build_id = (await async_build_bundle(hass, entry, client))["build_id"]
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    await async_give_upload_consent(hass, ws)
    await _upload_now(ws, build_id)
    await entry.runtime_data.share_upload.async_wait_upload()

    before = _stored(hass_storage)
    assert before is not None
    given_at = before["consent"]["given_at"]
    attempt_at = before["status"]["last_attempt_at"]
    for text in (given_at, attempt_at):
        parsed = datetime.fromisoformat(text)
        assert parsed.utcoffset() == timedelta(0), text
    ms_before = (await _state(ws))["upload"]

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _stored(hass_storage) == before
    reloaded = entry.runtime_data.share_upload._store
    assert reloaded.consent is not None and reloaded.status is not None
    assert reloaded.consent["given_at"] == given_at
    assert reloaded.status["last_attempt_at"] == attempt_at
    after = (await _state(ws))["upload"]
    assert after["consent"] == ms_before["consent"]
    assert after["status"] == ms_before["status"]


async def test_malformed_store_reads_as_no_consent(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A malformed stored record is no consent (fail closed), never a crash."""
    hass_storage[SHARE_UPLOAD_STORE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": SHARE_UPLOAD_STORE_KEY,
        "data": {"consent": _record(donor_id="not-a-uuid"), "status": None},
    }
    entry = await _setup_light(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    assert entry.runtime_data.share_upload._store.consent is None
    upload = (await _state(ws))["upload"]
    assert upload["consent"] is None and upload["renewal"] == []


async def test_failed_store_write_leaves_no_live_consent(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A consent whose Store write raises is not live in memory afterwards (WR-03, fail closed)."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    manager = entry.runtime_data.share_upload

    async def broken(_data: Any) -> None:
        raise OSError("disk full")

    working = manager._store._store.async_save
    monkeypatch.setattr(manager._store._store, "async_save", broken)
    with pytest.raises(OSError):
        await manager.async_give_consent(
            consent_text_version=CONSENT_TEXT_VERSION,
            schema_version=SCHEMA_VERSION,
            host=DEFAULT_HOST,
        )
    assert manager._store.consent is None and manager._store.status is None
    with pytest.raises(share_upload._NotAllowed):
        manager._allowed_url()
    assert _stored(hass_storage) is None
    assert aioclient_mock.call_count == 0
    monkeypatch.setattr(manager._store._store, "async_save", working)

    # A later, working consent then a failing schedule-on keeps the schedule off.
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    before = (dict(manager._store.consent), dict(manager._store.status))
    monkeypatch.setattr(manager._store._store, "async_save", broken)
    with pytest.raises(OSError):
        await manager.async_set_schedule(True)
    assert manager._store.consent == before[0]
    assert manager._store.status == before[1]
    assert manager._store.consent["schedule_allowed"] is False
    assert manager._unsub is None


# ---------------------------------------------------------------------------
# The share_endpoint option never wakes learning (like share_power_window)
# ---------------------------------------------------------------------------


async def test_share_endpoint_change_skips_learning_reevaluation(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An options update that changes only share_endpoint skips async_settings_changed."""
    entry = await _setup_light(hass, energy_manager, std_prefs)
    calls = {"n": 0}
    original = LearningSupervisor.async_settings_changed

    async def counting(self: LearningSupervisor) -> None:
        calls["n"] += 1
        await original(self)

    monkeypatch.setattr(LearningSupervisor, "async_settings_changed", counting)
    await _set_options(hass, entry, **{CONF_SHARE_ENDPOINT: OVERRIDE_URL})
    await _set_options(hass, entry, **{CONF_SHARE_WINDOW: True, CONF_SHARE_ENDPOINT: OVERRIDE_URL})
    _drop_option(hass, entry, CONF_SHARE_ENDPOINT)
    await hass.async_block_till_done()
    assert calls["n"] == 0
