"""Config flow for PowerGuesser integration.

The config flow sets the integration up from the Energy dashboard. The device
subentry flow renames a confirmed device. The options flow (Configure) is one
screen that points to the PowerGuesser panel, where every setting lives, and
changes nothing (FLOW-01).
"""

from typing import Any

import voluptuous as vol

from homeassistant.components import frontend
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
)
from homeassistant.core import CoreState, callback
from homeassistant.helpers import selector

from .const import DOMAIN, PANEL_URL_PATH, SUBENTRY_TYPE_DEVICE
from .energy_prefs import (
    async_get_prefs,
    collect_registry_facts,
)
from .engine.prefs import ABORT_ORDER, build_source_model
from .review_store import normalise_name


def _escape_markdown(text: str) -> str:
    """Backslash-escape markdown-significant characters."""
    out: list[str] = []
    for ch in text:
        if ch in "\\`*_{}[]()#+-.!<>|~":
            out.append(f"\\{ch}")
        else:
            out.append(ch)
    return "".join(out)


class PowerGuesserConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for PowerGuesser."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial setup step."""
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        prefs = await async_get_prefs(self.hass)
        facts = collect_registry_facts(self.hass, prefs)
        model = build_source_model(prefs, facts=facts)

        for kind in ABORT_ORDER:
            if kind == "source_not_found" and self.hass.state is not CoreState.running:
                continue
            matching = [p for p in model.problems if p.kind == kind]
            if matching:
                prob = matching[0]
                return self.async_abort(
                    reason=kind,
                    description_placeholders=dict(prob.placeholders),
                )

        if user_input is not None:
            return self.async_create_entry(title="PowerGuesser", data={})

        gross_labels = ", ".join(ch.label for ch in model.gross_channels)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({}),
            description_placeholders={
                "gross_sources": gross_labels,
                "metered_count": str(len(model.metered_roots)),
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Create the options flow (the gear stays; it points to the panel)."""
        return PowerGuesserOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return subentries supported by this handler."""
        return {SUBENTRY_TYPE_DEVICE: DeviceSubentryFlow}


class DeviceSubentryFlow(ConfigSubentryFlow):
    """Subentry flow for confirmed devices (RESEARCH Pattern 7).

    Devices are created only by confirming a candidate in the PowerGuesser
    panel's Review tab (REV-02), so the "Add" button's user step always aborts
    with the use_review reason. Rename (the Settings "Configure" action)
    validates the name with normalise_name and updates the subentry via
    async_update_and_abort — never the reload variant, which raises
    ValueError when the entry has update listeners (Pitfall 1).
    """

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Refuse direct creation: devices come from confirming a candidate."""
        return self.async_abort(reason="use_review")

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Rename a device from Settings (OUT-05: identity never changes)."""
        entry = self._get_entry()
        sub = self._get_reconfigure_subentry()

        errors: dict[str, str] = {}
        if user_input is not None:
            raw_name = str(user_input.get("name", ""))
            try:
                name = normalise_name(raw_name)
            except ValueError:
                errors["base"] = "name_invalid"
            else:
                # async_update_and_abort (never the reload variant): the
                # update listener's reconcile mirrors the name into the cold
                # record, the review record and the device registry; the
                # sensors keep their entity IDs and history. The reason is
                # passed explicitly so our translated "The device was
                # renamed." message is used instead of HA's default.
                return self.async_update_and_abort(
                    entry,
                    sub,
                    title=name,
                    data_updates={"name": name},
                    reason="reconfigure_successful",
                )

        schema = vol.Schema({vol.Required("name"): selector.TextSelector()})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                schema, {"name": sub.title}
            ),
            errors=errors,
            description_placeholders={"name": _escape_markdown(sub.title)},
        )


class PowerGuesserOptionsFlow(OptionsFlow):
    """Configure: one screen that points to the panel and changes nothing (FLOW-01).

    Every setting lives in the PowerGuesser panel. The step reads and writes
    neither the entry nor any store, and the text holds no value from either, so
    opening Configure on an entry of any release, loaded or not, cannot change
    stored data (FLOW-03). Which of the two texts shows is decided at the click
    by Home Assistant's own panel registry, never by a stored bundle hash that
    can outlive the panel (D-10).
    """

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """End at once with the text that fits the panel's state right now."""
        if frontend.async_panel_exists(self.hass, PANEL_URL_PATH):
            return self.async_abort(reason="panel_available")
        return self.async_abort(reason="panel_unavailable")
