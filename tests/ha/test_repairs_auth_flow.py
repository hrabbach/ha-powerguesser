"""Tests for the llm_auth Repairs issue, which links into the panel (FLOW-02, D-03, D-08).

The issue is not fixable any more: the fix flow that opened the options flow is gone,
and the notice carries a "Learn more" link to the LLM endpoint card of the panel's
Training tab. The first test starts a fix flow exactly as the HA frontend does -
through hass.data["repairs"]["flow_manager"] - against the issue a real 401 run
raised, and proves nothing can be started for it.
"""

import json
from pathlib import Path
from typing import Any
import pytest

from homeassistant import data_entry_flow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.powerguesser.const import DOMAIN, ISSUE_LLM_AUTH
from tests.conftest import mock_llm
from tests.ha.test_learning_loop import _setup_ready_supervisor

_STRINGS = (
    Path(__file__).parents[2] / "custom_components" / "powerguesser" / "strings.json"
)


@pytest.mark.parametrize(
    "start_kwargs",
    [
        # Frontend path: POST /api/repairs/issues/fix -> context only, data=None
        pytest.param({"context": {"issue_id": ISSUE_LLM_AUTH}}, id="context"),
        # Legacy custom-integration path: issue_id carried in data only
        pytest.param({"data": {"issue_id": ISSUE_LLM_AUTH}}, id="data"),
    ],
)
async def test_llm_auth_cannot_be_started_as_a_fix_flow(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict,
    aioclient_mock: Any,
    inprocess_worker: Any,
    start_kwargs: dict[str, Any],
) -> None:
    """A real 401 run raises a linked, non-fixable issue; no fix flow can be started."""
    entry = await _setup_ready_supervisor(hass, energy_manager, std_prefs)

    def _responder(request_data: Any) -> dict[str, Any]:
        return {"status": 401, "text": "Unauthorized key"}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)

    supervisor = entry.runtime_data.learning
    await supervisor.async_request_run("service")
    assert supervisor.run_task is not None
    await supervisor.run_task

    # The issue came from production code: not fixable, linked, nothing in data
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LLM_AUTH)
    assert issue is not None
    assert issue.is_fixable is False
    assert issue.learn_more_url == "homeassistant://powerguesser/training/llm"
    assert issue.data is None
    assert issue.severity == ir.IssueSeverity.ERROR

    # Starting a fix flow for it, as the frontend does, is refused
    assert await async_setup_component(hass, "repairs", {})
    flow_manager = hass.data["repairs"]["flow_manager"]
    with pytest.raises(data_entry_flow.UnknownStep):
        await flow_manager.async_init(DOMAIN, **start_kwargs)

    # The refused start leaves the issue open until a successful test clears it
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LLM_AUTH) is not None


def test_llm_auth_strings_name_the_card_in_words() -> None:
    """The issue text reads correctly without the link: it names the panel, tab and card."""
    issue = json.loads(_STRINGS.read_text(encoding="utf-8"))["issues"][ISSUE_LLM_AUTH]
    assert "title" in issue
    assert "description" in issue
    assert "fix_flow" not in issue
    assert "{host}" in issue["description"]
    assert "PowerGuesser panel" in issue["description"]
    assert "Training" in issue["description"]
    assert "LLM endpoint" in issue["description"]


async def test_unknown_issue_id_is_rejected_by_flow_manager(
    hass: HomeAssistant,
) -> None:
    """A non-existent issue id is refused by the manager before any flow is created."""
    assert await async_setup_component(hass, "repairs", {})
    flow_manager = hass.data["repairs"]["flow_manager"]

    with pytest.raises(data_entry_flow.UnknownStep):
        await flow_manager.async_init(
            DOMAIN, context={"issue_id": "no_such_issue"}
        )
