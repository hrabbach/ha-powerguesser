"""The upload_failing Repairs warning after three failed cycles (Phase 17, Plan 17-08).

One non-fixable warning issue, ``upload_failing`` (placeholders ``{count}`` and ``{code}``),
is raised while the weekly schedule is on, the consent is valid and the failure counter
is 3 or more. It is reconciled through the upload manager's OWN ``IssueReconciler`` (never
the hub's, whose ``apply`` deletes every issue outside its own desired set) and clears on
the next ``ok`` or ``skipped_unchanged``, on revoke and when the schedule is turned off.
Deferrals, slot-busy deferrals and a renewal pause never raise it (UI-SPEC S51, Q4, Q5).
"""

from __future__ import annotations

from datetime import datetime, timedelta
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
import homeassistant.util.dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.powerguesser.const import (
    CONF_SHARE_WINDOW,
    DEFAULT_UPLOAD_ENDPOINT,
    DOMAIN,
)
from custom_components.powerguesser.engine.model import Problem, Severity
from tests.ha.share_helpers import (
    async_give_upload_consent,
    async_setup_share,
    ws_send,
)

ISSUE_ID = "upload_failing"
COMPONENT = Path(__file__).parent.parent.parent / "custom_components" / "powerguesser"


@pytest.fixture
async def rig(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    inprocess_worker: Any,
    aioclient_mock: Any,
    freezer: Any,
) -> SimpleNamespace:
    """The loaded entry with the upload consent given and the endpoint answering 500."""
    aioclient_mock.post(DEFAULT_UPLOAD_ENDPOINT, status=500)
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    await async_give_upload_consent(hass, ws)
    return SimpleNamespace(
        entry=entry,
        ws=ws,
        manager=entry.runtime_data.share_upload,
        hass=hass,
        mock=aioclient_mock,
        freezer=freezer,
    )


def _issue(hass: HomeAssistant) -> ir.IssueEntry | None:
    return ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_ID)


def _status(rig: SimpleNamespace) -> dict[str, Any]:
    status = rig.manager._store.status
    assert status is not None
    return dict(status)


def _next_at(rig: SimpleNamespace) -> datetime:
    value = _status(rig)["next_upload_at"]
    assert value is not None
    parsed = dt_util.parse_datetime(value)
    assert parsed is not None
    return parsed


async def _schedule(rig: SimpleNamespace, enabled: bool) -> None:
    answer = await ws_send(
        rig.ws, {"type": "powerguesser/share/upload_schedule", "enabled": enabled}
    )
    assert answer["success"] and answer["result"]["ok"] is True, answer


async def _revoke(rig: SimpleNamespace) -> None:
    answer = await ws_send(rig.ws, {"type": "powerguesser/share/upload_revoke"})
    assert answer["success"] and answer["result"]["ok"] is True, answer


async def _cycle(rig: SimpleNamespace) -> None:
    """Fire the next stored slot and wait for the tick to finish."""
    rig.freezer.move_to(_next_at(rig) + timedelta(seconds=1))
    async_fire_time_changed(rig.hass, dt_util.utcnow())
    await rig.hass.async_block_till_done()
    await rig.manager.async_wait_upload()
    await rig.hass.async_block_till_done()


def _force_failures(rig: SimpleNamespace, failures: int, code: str = "http_500") -> None:
    """Put the failure counter in the Store (as the failed cycles would) and reconcile."""
    status = _status(rig)
    status.update({"failures": failures, "last_outcome": "failed", "last_code": code})
    rig.manager._store.set_memory(rig.manager._store.consent, status)
    rig.manager._apply_issues()


def _respond(rig: SimpleNamespace, status: int, headers: dict[str, str] | None = None) -> None:
    rig.mock.clear_requests()
    rig.mock.post(DEFAULT_UPLOAD_ENDPOINT, status=status, headers=headers)


async def test_issue_after_three_failures(rig: SimpleNamespace) -> None:
    """Three failed cycles in a row raise one non-fixable warning; two do not (D-21)."""
    await _schedule(rig, True)
    await _cycle(rig)
    await _cycle(rig)
    assert _status(rig)["failures"] == 2
    assert _issue(rig.hass) is None, "two failures raise nothing"

    await _cycle(rig)
    assert _status(rig)["failures"] == 3
    assert rig.mock.call_count == 3
    issue = _issue(rig.hass)
    assert issue is not None
    assert issue.severity == ir.IssueSeverity.WARNING
    assert issue.is_fixable is False
    assert issue.translation_key == ISSUE_ID
    assert issue.translation_placeholders == {"count": "3", "code": "http_500"}

    await _cycle(rig)
    issue = _issue(rig.hass)
    assert issue is not None
    assert issue.translation_placeholders == {"count": "4", "code": "http_500"}


async def test_issue_clears_on_ok(rig: SimpleNamespace) -> None:
    """The next successful upload deletes the issue."""
    await _schedule(rig, True)
    _force_failures(rig, 3)
    assert _issue(rig.hass) is not None

    _respond(rig, 204)
    await _cycle(rig)
    assert _status(rig)["last_outcome"] == "ok"
    assert _status(rig)["failures"] == 0
    assert _issue(rig.hass) is None


async def test_issue_clears_on_skipped_unchanged(rig: SimpleNamespace) -> None:
    """A skipped unchanged cycle resets the counter and deletes the issue."""
    await _schedule(rig, True)
    _respond(rig, 204)
    await _cycle(rig)
    assert _status(rig)["last_outcome"] == "ok"

    _force_failures(rig, 3)
    assert _issue(rig.hass) is not None
    await _cycle(rig)
    assert _status(rig)["last_outcome"] == "skipped_unchanged"
    assert _issue(rig.hass) is None


async def test_issue_clears_on_revoke(rig: SimpleNamespace) -> None:
    """Withdrawing the consent deletes the issue."""
    await _schedule(rig, True)
    _force_failures(rig, 3)
    assert _issue(rig.hass) is not None
    await _revoke(rig)
    assert _issue(rig.hass) is None


async def test_issue_clears_when_schedule_turned_off(rig: SimpleNamespace) -> None:
    """Turning the weekly upload off deletes the issue."""
    await _schedule(rig, True)
    _force_failures(rig, 3)
    assert _issue(rig.hass) is not None
    await _schedule(rig, False)
    assert _status(rig)["failures"] == 0
    assert _issue(rig.hass) is None


async def test_issue_needs_the_schedule(rig: SimpleNamespace) -> None:
    """Without the weekly schedule a failure count alone raises nothing."""
    _force_failures(rig, 5)
    assert rig.manager._store.consent["schedule_allowed"] is False
    assert _issue(rig.hass) is None


async def test_issue_not_raised_by_deferrals(
    rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    """429 and 503 deferrals and slot-busy deferrals never raise it and never count (Q4, D-20)."""
    await _schedule(rig, True)
    _respond(rig, 429, {"Retry-After": "3600"})
    for _ in range(2):
        await _cycle(rig)
    _respond(rig, 503)
    for _ in range(2):
        await _cycle(rig)
    assert _status(rig)["last_outcome"] == "deferred"
    assert _status(rig)["failures"] == 0
    assert _issue(rig.hass) is None

    with monkeypatch.context() as mp:
        mp.setattr(rig.manager.hub.learning, "_job_active", lambda: True)
        for _ in range(4):
            await _cycle(rig)
    assert _status(rig)["failures"] == 0
    assert _issue(rig.hass) is None


async def test_no_issue_for_pause(rig: SimpleNamespace) -> None:
    """A renewal pause with failures stored raises no issue and no prompt (UI-SPEC Q5)."""
    await _schedule(rig, True)
    _force_failures(rig, 3)
    assert _issue(rig.hass) is not None
    rig.hass.config_entries.async_update_entry(
        rig.entry, options={**rig.entry.options, CONF_SHARE_WINDOW: True}
    )
    await rig.hass.async_block_till_done()
    assert rig.manager._renewal() == ["scope"]
    assert _issue(rig.hass) is None, "a paused consent raises nothing, as soon as the option changes"
    rig.freezer.move_to(_next_at(rig) + timedelta(seconds=1))
    async_fire_time_changed(rig.hass, dt_util.utcnow())
    await rig.hass.async_block_till_done()
    await rig.manager.async_wait_upload()
    assert _issue(rig.hass) is None
    assert rig.mock.call_count == 0
    assert not [i for i in ir.async_get(rig.hass).issues.values() if i.domain == DOMAIN and "renew" in i.issue_id]


async def test_issue_recreated_after_reload(rig: SimpleNamespace) -> None:
    """The issue is not persistent: after a reload the stored failures raise it again."""
    await _schedule(rig, True)
    _force_failures(rig, 3)
    await rig.manager._store.async_persist()
    assert _issue(rig.hass) is not None

    await rig.hass.config_entries.async_reload(rig.entry.entry_id)
    await rig.hass.async_block_till_done()
    entry = rig.hass.config_entries.async_get_entry(rig.entry.entry_id)
    assert entry is not None
    assert entry.runtime_data.share_upload._store.status["failures"] == 3
    issue = _issue(rig.hass)
    assert issue is not None
    assert issue.translation_placeholders == {"count": "3", "code": "http_500"}


async def test_hub_issues_untouched(rig: SimpleNamespace) -> None:
    """A hub-owned issue survives every share-upload apply and clear (T-17-27)."""
    hub = rig.manager.hub
    hub.reconciler.apply(
        [
            Problem(
                issue_id="missing_stat_rate_sensor_canary",
                kind="missing_stat_rate",
                severity=Severity.ERROR,
                translation_key="missing_stat_rate",
                placeholders={"source": "canary"},
            )
        ]
    )
    registry = ir.async_get(rig.hass)
    assert registry.async_get_issue(DOMAIN, "missing_stat_rate_sensor_canary") is not None

    canary = "missing_stat_rate_sensor_canary"
    donor_id = rig.manager._store.consent["donor_id"]

    await _schedule(rig, True)
    _force_failures(rig, 3)
    assert _issue(rig.hass) is not None
    assert registry.async_get_issue(DOMAIN, canary) is not None, "raising leaves the hub issue"

    # An outcome that clears the warning goes through the same apply (no clock is moved,
    # so the hub itself has no reason to reconcile its own issues in between).
    await rig.manager._async_record(donor_id, "ok", None, ok_bytes=1, ok_sha="a" * 64)
    assert _issue(rig.hass) is None
    assert registry.async_get_issue(DOMAIN, canary) is not None, "an ok clears only its own issue"

    _force_failures(rig, 3)
    await _schedule(rig, False)
    assert _issue(rig.hass) is None
    assert registry.async_get_issue(DOMAIN, canary) is not None, "schedule-off clears only its own issue"

    await _schedule(rig, True)
    _force_failures(rig, 3)
    await _revoke(rig)
    assert _issue(rig.hass) is None
    assert registry.async_get_issue(DOMAIN, canary) is not None, "a revoke clears only its own issue"


def test_issue_strings() -> None:
    """issues.upload_failing exists in strings.json and translations/en.json, byte-identical."""
    strings_path = COMPONENT / "strings.json"
    en_path = COMPONENT / "translations" / "en.json"
    assert strings_path.read_bytes() == en_path.read_bytes()
    entry = json.loads(strings_path.read_text(encoding="utf-8"))["issues"]["upload_failing"]
    assert entry["title"]
    assert "{count}" in entry["description"]
    assert "{code}" in entry["description"]
