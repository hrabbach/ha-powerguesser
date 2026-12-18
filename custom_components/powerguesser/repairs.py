"""Repairs platform for PowerGuesser."""

from typing import Any
import voluptuous as vol

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from . import settings_actions
from .const import ISSUE_LEARNING_CONSENT


class ConsentRepairFlow(RepairsFlow):
    """Handler for an LLM learning consent fix flow."""

    def __init__(self, data: dict[str, Any], hass: HomeAssistant | None = None) -> None:
        """Initialize the consent repair flow."""
        self.data = data
        if hass is not None:
            self.hass = hass

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle first step, redirect to confirm.

        The init input is not a confirmation: HA's repairs flow manager injects
        {"issue_id": ...} here, so forwarding it would grant consent unseen.
        """
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle confirm step showing description placeholders from data.

        Submitting grants through the one shared grant
        (:func:`settings_actions.async_grant_consent`, plan 22-08): the same
        echo-bound, review-locked write the panel's consent block uses, so the
        Repairs flow stays a working fallback on the same implementation (D-16). A
        refusal (no entry or hub, no base URL, a changed origin or names setting) is
        the flow's own ``endpoint_changed`` abort.
        """
        if user_input is not None:
            entry = self.hass.config_entries.async_get_entry(self.data["entry_id"])
            names = self.data.get("names")
            names_flag = (
                True if names == "included" else False if names == "not included" else None
            )
            try:
                await settings_actions.async_grant_consent(
                    self.hass,
                    entry,
                    endpoint=str(self.data.get("endpoint") or ""),
                    names=names_flag,
                )
            except settings_actions.SettingsRefusal:
                return self.async_abort(reason="endpoint_changed")
            return self.async_create_entry(data={})

        placeholders = {k: v for k, v in self.data.items() if k != "entry_id"}
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders=placeholders,
        )


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create a fix flow for PowerGuesser repairs issues."""
    if issue_id == ISSUE_LEARNING_CONSENT and data and "entry_id" in data:
        return ConsentRepairFlow(data, hass=hass)
    return ConfirmRepairFlow()
