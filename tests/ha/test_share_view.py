"""Export view security and integrity contracts (Phase 16, Plan 16-04).

``GET /api/powerguesser/export/{build_id}`` serves a stored bundle to an admin
only: a non-admin or anonymous request gets 401, a malformed id answers 404
before any filesystem read (T-16-02), a file whose bytes no longer hash to its
name answers 409 and serves nothing of it (T-16-04), and a disabled or unloaded
integration serves no bundle at all (T-16-40).
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from yarl import URL

from custom_components.powerguesser.const import BUFFER_DIR, EXPORT_DIR
from custom_components.powerguesser.share import DATA_EXPORT_VIEW, async_register_export_view
from tests.ha.share_helpers import async_setup_share

_URL = "/api/powerguesser/export/{}"


async def _build(hass: HomeAssistant, entry: Any) -> str:
    """Build a bundle through the manager and return its build id."""
    share = entry.runtime_data.share
    await share.async_start_build()
    await share.async_wait_build()
    await hass.async_block_till_done()
    manifest = share.latest_manifest()
    assert manifest is not None
    return str(manifest["build_id"])


def _spy_executor(hass: HomeAssistant, monkeypatch: Any) -> list[str]:
    """Record the name of every executor job the hass instance is handed."""
    calls: list[str] = []
    original = hass.async_add_executor_job

    def spying(target: Any, *args: Any) -> Any:
        calls.append(getattr(target, "__name__", ""))
        return original(target, *args)

    monkeypatch.setattr(hass, "async_add_executor_job", spying)
    return calls


async def test_view_non_admin_401(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_read_only_access_token: str,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A read-only user cannot download a bundle, even for a valid build id."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    client = await hass_client(hass_read_only_access_token)
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 401


async def test_view_no_auth_401(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client_no_auth: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """An unauthenticated request cannot download a bundle."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    client = await hass_client_no_auth()
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 401


async def test_view_malformed_id_404(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """A malformed id answers 404 not_found before any filesystem read (T-16-02)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    client = await hass_client()
    calls = _spy_executor(hass, monkeypatch)
    malformed = [
        "x..y",
        "....",
        "not-a-hash",
        build_id.upper(),
        build_id[:63],
        build_id + "0",
        build_id[:-1] + "g",
    ]
    for ident in malformed:
        resp = await client.get(URL(_URL.format(ident), encoded=True))
        assert resp.status == 404, ident
        assert await resp.json() == {"code": "not_found"}, ident
    # Encoded traversal never reaches the view: HA's own path filter answers 400
    # first; either way nothing is read.
    for ident in ("..%2Fx", "..%2F..%2F" + build_id):
        resp = await client.get(URL(_URL.format(ident), encoded=True))
        assert resp.status in (400, 404), ident
    assert "_read" not in calls, calls


async def test_view_unknown_id_404(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A well-formed id with no stored file answers 404 not_found."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    await _build(hass, entry)
    client = await hass_client()
    resp = await client.get(_URL.format("a" * 64))
    assert resp.status == 404
    assert await resp.json() == {"code": "not_found"}


async def test_view_corrupt_409(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A stored file whose bytes no longer match its SHA-256 answers 409 and serves none of it."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    path = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}.json.gz"))
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(bytes(data))
    assert hashlib.sha256(bytes(data)).hexdigest() != build_id

    client = await hass_client()
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 409
    body = await resp.read()
    assert await resp.json() == {"code": "export_corrupt"}
    assert bytes(data[8:64]) not in body
    assert "Content-Disposition" not in resp.headers
    assert resp.headers["Content-Type"].startswith("application/json")


async def test_view_success_headers(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """A good download is the stored bytes, never content-encoded, never cached, as an attachment."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    client = await hass_client()
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 200
    assert "Content-Encoding" not in resp.headers
    assert resp.headers["Content-Type"] == "application/gzip"
    assert resp.headers["Cache-Control"] == "no-store"
    assert resp.headers["Content-Disposition"] == (
        f'attachment; filename="powerguesser-profile-v1-{build_id[:8]}.json.gz"'
    )
    assert hashlib.sha256(await resp.read()).hexdigest() == build_id


async def test_view_registered_once(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
) -> None:
    """The view is registered once, and still serves after an entry reload."""

    def _routes() -> int:
        return sum(
            1
            for route in hass.http.app.router.routes()
            if route.method == "GET"
            and route.resource is not None
            and route.resource.canonical == _URL.format("{build_id}")
        )

    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    assert hass.data[DATA_EXPORT_VIEW] is True
    assert _routes() == 1

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _routes() == 1
    client = await hass_client()
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 200


async def test_view_registration_without_http(hass: HomeAssistant) -> None:
    """A hass with no HTTP server registers nothing and does not raise.

    A bare ``hass`` that never set up ``http`` (the unit tests that call the
    integration's ``async_setup`` directly) has ``hass.http`` set to None. Real
    Home Assistant loads the declared ``http`` dependency first, so the guard
    never fires there; a later setup with a server still registers the view.
    """
    assert hass.http is None
    async_register_export_view(hass)
    assert DATA_EXPORT_VIEW not in hass.data


async def test_view_unloaded_entry(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """A disabled or unloaded integration serves no bundle; reloading serves it again (T-16-40)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    build_id = await _build(hass, entry)
    client = await hass_client()

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    calls = _spy_executor(hass, monkeypatch)
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 404
    assert await resp.json() == {"code": "not_found"}
    assert "_read" not in calls, calls

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    resp = await client.get(_URL.format(build_id))
    assert resp.status == 200
    assert hashlib.sha256(await resp.read()).hexdigest() == build_id
