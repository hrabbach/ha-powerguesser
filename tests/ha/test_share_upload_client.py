"""The upload client: what the one outbound POST carries (Phase 17, Plan 17-01).

Upload now posts the stored bundle file unchanged, so the posted bytes equal the
stored file and the bytes the admin download serves, ``X-PG-Sha256`` equals the build
id and exactly five request headers are passed (OQ-4, SHARE-04 second half). The
sharing ID travels only in ``X-PG-Install`` (D-09), the request is https-only,
never follows a redirect and has an explicit timeout (D-14).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
import hashlib
import json
import logging
from pathlib import Path
import ssl
from typing import Any
import uuid

import aiohttp
import pytest
from yarl import URL

from homeassistant.core import HomeAssistant
import homeassistant.util.dt as dt_util

from custom_components.powerguesser.const import (
    BUFFER_DIR,
    DEFAULT_UPLOAD_ENDPOINT,
    EXPORT_DIR,
    SHARE_UPLOAD_STORE_KEY,
    UPLOAD_CONNECT_TIMEOUT_S,
    UPLOAD_TIMEOUT_S,
    UPLOAD_USER_AGENT,
)
from tests.ha.share_helpers import (
    async_build_bundle,
    async_give_upload_consent,
    async_setup_share,
    ws_send,
)


async def _state(ws: Any) -> dict[str, Any]:
    answer = await ws_send(ws, {"type": "powerguesser/share/state"})
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]["state"]


def _stored_donor_id(hass_storage: dict[str, Any]) -> str:
    return hass_storage[SHARE_UPLOAD_STORE_KEY]["data"]["consent"]["donor_id"]


async def test_upload_now_posts_the_downloaded_bytes(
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
    """Consent then Upload now makes one POST whose body is the downloaded file (UPL-01, SC2)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    build_id = built["build_id"]

    download = await client.get(f"/api/powerguesser/export/{build_id}")
    assert download.status == 200
    downloaded = await download.read()
    stored = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}.json.gz")).read_bytes()
    assert downloaded == stored

    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=204)
    answers: list[dict[str, Any]] = []
    consent = await async_give_upload_consent(hass, ws)
    answers.append(consent)
    assert aioclient_mock.call_count == 0, "giving consent sends nothing"

    started = await ws_send(ws, {"type": "powerguesser/share/upload_now", "build_id": build_id})
    answers.append(started)
    assert started["success"], started
    assert started["result"]["ok"] is True, started
    assert started["result"]["job"] == {"state": "running"}
    await entry.runtime_data.share_upload.async_wait_upload()
    await hass.async_block_till_done()

    # Exactly one request, to the default endpoint, carrying the stored bytes unchanged.
    assert aioclient_mock.call_count == 1
    method, url, data, headers = aioclient_mock.mock_calls[0]
    assert method.lower() == "post"
    assert str(url) == DEFAULT_UPLOAD_ENDPOINT
    assert url.scheme == "https"
    assert data == stored == downloaded
    assert hashlib.sha256(data).hexdigest() == build_id

    # Exactly the five disclosed headers, nothing else passed (OQ-4).
    donor_id = _stored_donor_id(hass_storage)
    assert uuid.UUID(donor_id).version == 4
    assert dict(headers) == {
        "Content-Type": "application/gzip",
        "X-PG-Schema": "1",
        "X-PG-Install": donor_id,
        "X-PG-Sha256": build_id,
        "User-Agent": UPLOAD_USER_AGENT,
    }
    assert UPLOAD_USER_AGENT == "PowerGuesser"

    # The sharing ID is a header-only value: never inside the posted bytes (D-09).
    assert donor_id.encode() not in data
    assert donor_id not in built["text"]

    # share/state reports the upload as a key INSIDE the state object, with the id8 only.
    state = await _state(ws)
    answers.append({"state": state})
    upload = state["upload"]
    assert upload["endpoint_host"] == URL(DEFAULT_UPLOAD_ENDPOINT).host
    assert upload["consent"]["id8"] == donor_id[:8]
    assert len(upload["consent"]["id8"]) == 8
    assert upload["status"]["last_outcome"] == "ok"
    assert upload["status"]["last_code"] is None
    assert upload["status"]["last_ok_sha8"] == build_id[:8]
    assert upload["status"]["last_ok_bytes"] == len(stored)
    assert upload["preview_uploaded"] is True
    assert upload["job"] is None
    assert upload["renewal"] == []
    # The full sharing ID and the full sha never leave the server in any answer.
    for answer in answers:
        text = json.dumps(answer)
        assert donor_id not in text
    assert build_id not in json.dumps(upload)


async def test_session_options_are_https_no_redirect_with_timeout(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    monkeypatch: Any,
) -> None:
    """The request is https only, never follows a redirect and has an explicit timeout (D-14)."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    await async_give_upload_consent(hass, ws)

    seen: dict[str, Any] = {}

    class _Resp:
        status = 204

        class content:  # noqa: N801 - mimics the aiohttp stream attribute
            @staticmethod
            async def read(_n: int = -1) -> bytes:
                return b""

        async def __aenter__(self) -> _Resp:
            return self

        async def __aexit__(self, *exc: Any) -> None:
            return None

    def fake_post(url: str, **kwargs: Any) -> _Resp:
        seen["url"] = url
        seen["kwargs"] = kwargs
        return _Resp()

    session = entry.runtime_data.share_upload._session
    monkeypatch.setattr(session, "post", fake_post)

    started = await ws_send(
        ws, {"type": "powerguesser/share/upload_now", "build_id": built["build_id"]}
    )
    assert started["result"]["ok"] is True, started
    await entry.runtime_data.share_upload.async_wait_upload()

    assert str(seen["url"]).startswith("https://")
    kwargs = seen["kwargs"]
    assert kwargs["allow_redirects"] is False
    timeout = kwargs["timeout"]
    assert isinstance(timeout, aiohttp.ClientTimeout)
    assert timeout.total == UPLOAD_TIMEOUT_S
    assert timeout.sock_connect == UPLOAD_CONNECT_TIMEOUT_S
    assert set(kwargs) == {"data", "headers", "allow_redirects", "timeout"}


# ---------------------------------------------------------------------------
# Outcomes of a manual upload: closed codes, neutral deferrals (Plan 17-04, OQ-5, OQ-11)
# ---------------------------------------------------------------------------


def _aiohttp_error(cls: type[Exception]) -> Exception:
    """An aiohttp connection error instance without its constructor arguments.

    Only the class matters to the outcome mapping, and the code under test never
    formats the error, so the connection key aiohttp wants is not needed.
    """
    return cls.__new__(cls)


class _Rig:
    """A ready upload: built bundle, given consent, and a helper that makes one attempt."""

    def __init__(
        self, hass: HomeAssistant, entry: Any, ws: Any, build_id: str, mock: Any
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.ws = ws
        self.build_id = build_id
        self.mock = mock

    @property
    def manager(self) -> Any:
        return self.entry.runtime_data.share_upload

    async def attempt(self, **mock_kwargs: Any) -> dict[str, Any]:
        """Register one answer, run Upload now, and return ``(upload view, calls)`` merged."""
        self.mock.clear_requests()
        self.mock.post(DEFAULT_UPLOAD_ENDPOINT, **mock_kwargs)
        started = await ws_send(
            self.ws, {"type": "powerguesser/share/upload_now", "build_id": self.build_id}
        )
        assert started["result"]["ok"] is True, started
        await self.manager.async_wait_upload()
        await self.hass.async_block_till_done()
        state = await _state(self.ws)
        return {"upload": state["upload"], "calls": self.mock.call_count}


async def _rig(
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
) -> _Rig:
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    client = await hass_client()
    built = await async_build_bundle(hass, entry, client)
    await async_give_upload_consent(hass, ws)
    return _Rig(hass, entry, ws, built["build_id"], aioclient_mock)


async def test_rejections_are_failures(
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
    """400, 413, 415 and 422 each record failed http_<n> and count as one failure."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )
    expected_failures = 0
    for code in (400, 413, 415, 422):
        expected_failures += 1
        result = await rig.attempt(status=code)
        status = result["upload"]["status"]
        assert result["calls"] == 1
        assert status["last_outcome"] == "failed", code
        assert status["last_code"] == f"http_{code}"
        assert status["failures"] == expected_failures


async def test_server_errors_and_redirects_are_failures(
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
    """A 3xx (never followed), 500, 502 and 504 record failed http_<n> and count."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )
    expected_failures = 0
    for code in (301, 302, 500, 502, 504):
        expected_failures += 1
        result = await rig.attempt(
            status=code, headers={"Location": "https://elsewhere.invalid/x"}
        )
        status = result["upload"]["status"]
        assert result["calls"] == 1, f"{code}: no second request, a redirect is not followed"
        assert status["last_outcome"] == "failed", code
        assert status["last_code"] == f"http_{code}"
        assert status["failures"] == expected_failures


async def test_transport_errors(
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
    """Timeout, connection and TLS errors each record a closed code and count as a failure."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )
    cases: list[tuple[Exception, str]] = [
        (TimeoutError(), "timeout"),
        (_aiohttp_error(aiohttp.ClientConnectorError), "connect"),
        (_aiohttp_error(aiohttp.ClientSSLError), "tls"),
        (_aiohttp_error(aiohttp.ClientConnectorCertificateError), "tls"),
        (ssl.SSLError("alert"), "tls"),
        (aiohttp.ClientPayloadError("broken"), "connect"),
        (OSError("down"), "connect"),
    ]
    expected_failures = 0
    for exc, code in cases:
        expected_failures += 1
        result = await rig.attempt(exc=exc)
        status = result["upload"]["status"]
        assert status["last_outcome"] == "failed", code
        assert status["last_code"] == code, type(exc).__name__
        assert status["failures"] == expected_failures


async def test_tls_error_while_reading_the_response(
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
    """A bare ssl.SSLError raised mid-stream is mapped to tls, never an unhandled task error (8d880fc)."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )

    class _Resp:
        status = 200

        class content:  # noqa: N801 - mimics the aiohttp stream attribute
            @staticmethod
            async def read(_n: int = -1) -> bytes:
                raise ssl.SSLError("tlsv1 alert")

        async def __aenter__(self) -> _Resp:
            return self

        async def __aexit__(self, *exc: Any) -> None:
            return None

    monkeypatch.setattr(rig.manager._session, "post", lambda url, **kwargs: _Resp())
    started = await ws_send(
        rig.ws, {"type": "powerguesser/share/upload_now", "build_id": rig.build_id}
    )
    assert started["result"]["ok"] is True, started
    await rig.manager.async_wait_upload()
    await hass.async_block_till_done()
    assert not rig.manager._upload_running()
    status = (await _state(rig.ws))["upload"]["status"]
    assert status["last_outcome"] == "failed"
    assert status["last_code"] == "tls"
    assert status["failures"] == 1


async def test_deferred_not_counted(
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
    """429 and 503 are neutral deferrals: they never count, and keep the failure count."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )
    failed = await rig.attempt(status=500)
    assert failed["upload"]["status"]["failures"] == 1

    for code in (429, 503):
        result = await rig.attempt(status=code, headers={"Retry-After": "120"})
        status = result["upload"]["status"]
        assert status["last_outcome"] == "deferred", code
        assert status["last_code"] == f"http_{code}"
        assert status["failures"] == 1, "a deferral never changes the failure counter"
        assert status["next_at_ms"] is None, "no schedule, so no stored next attempt time"

    # With a schedule the clamped Retry-After becomes the next attempt time.
    consent = rig.manager._store.consent
    assert consent is not None
    consent["schedule_allowed"] = True
    result = await rig.attempt(status=429, headers={"Retry-After": "7200"})
    status = result["upload"]["status"]
    assert status["last_outcome"] == "deferred"
    expected_ms = int((dt_util.utcnow() + timedelta(seconds=7200)).timestamp() * 1000)
    assert abs(status["next_at_ms"] - expected_ms) < 60_000, "next attempt is now plus Retry-After"


def test_retry_after_is_parsed_and_clamped() -> None:
    """Retry-After seconds or HTTP date, clamped to [3600, 86400]; never raises (OQ-5)."""
    from custom_components.powerguesser.share_upload import retry_after_seconds

    now = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
    in_two_hours = now + timedelta(hours=2)
    gmt = format_datetime(in_two_hours, usegmt=True)
    naive_zone = gmt.replace("GMT", "-0000")
    past = format_datetime(now - timedelta(hours=5), usegmt=True)
    assert retry_after_seconds("120", now) == 3600
    assert retry_after_seconds("7200", now) == 7200
    assert retry_after_seconds("999999", now) == 86400
    assert retry_after_seconds("9" * 30, now) == 86400
    assert retry_after_seconds(gmt, now) == 7200
    assert retry_after_seconds(naive_zone, now) == 7200, "a -0000 zone parses naive and is read as UTC"
    assert retry_after_seconds(past, now) == 3600
    assert retry_after_seconds("soon", now) == 86400
    assert retry_after_seconds("Mon, 99 Foo 2026 99:99:99 GMT", now) == 86400
    assert retry_after_seconds("\u00b2", now) == 86400
    assert retry_after_seconds("", now) == 86400
    assert retry_after_seconds(None, now) == 86400


async def test_ok_resets_failures(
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
    """Two failures then an accepted upload leave failures 0 and the outcome ok (OQ-11)."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )
    await rig.attempt(status=500)
    second = await rig.attempt(exc=TimeoutError())
    assert second["upload"]["status"]["failures"] == 2
    accepted = await rig.attempt(status=204)
    status = accepted["upload"]["status"]
    assert status["last_outcome"] == "ok"
    assert status["last_code"] is None
    assert status["failures"] == 0


async def test_no_body_surfaced(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A rejection's response body is in no log record and no share/state field (T-17-15)."""
    rig = await _rig(
        hass, hass_ws_client, hass_client, hass_storage, energy_manager, std_prefs, aioclient_mock
    )
    marker = "LEAKMARKER-7f3a"
    body = (marker + " " + "x" * 1000) * 10
    assert len(body) > 10_000
    caplog.set_level(logging.DEBUG)
    result = await rig.attempt(status=400, text=body)
    assert result["upload"]["status"]["last_code"] == "http_400"
    assert marker not in caplog.text
    assert marker not in json.dumps(result["upload"])
    assert marker not in json.dumps(hass_storage.get(SHARE_UPLOAD_STORE_KEY, {}))
