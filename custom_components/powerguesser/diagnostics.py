"""Diagnostics platform for PowerGuesser."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import PowerGuesserConfigEntry, settings
from .const import (
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_LLM_PROBE,
    CONF_SHARE_ENDPOINT,
    DEFAULT_UPLOAD_ENDPOINT,
)
from .engine.intervals import MeasuredFrom, Mode
from .share_upload import current_origin

# CLEAN-01 (D-16): the explicit allow-list copied out of entry.data["llm_probe"].
# The probe dict is built by llm_client.probe with exactly these keys (no secrets);
# copying by allow-list means a future extra key never reaches a shared dump.
LLM_PROBE_DIAG_KEYS = (
    "strategy",
    "token_param",
    "send_temperature",
    "model_returned",
    "model_mismatch",
    "probed_at",
)

# D-11: the explicit allow-list copied out of the upload manager's diagnostics source.
# No part of the sharing ID is among them (not even its first eight characters, the
# removal credential: diagnostics get attached to public issues), and
# ``endpoint_origin`` is shown only when it is the default collection origin.
SHARE_UPLOAD_DIAG_KEYS = (
    "endpoint_origin",
    "schema_version",
    "consent_text_version",
    "scope_window",
    "schedule_allowed",
    "failures",
    "last_outcome",
    "last_code",
)
_REDACTED = "**REDACTED**"  # the marker async_redact_data writes


def _share_upload_block(hub: Any) -> dict[str, Any] | None:
    """The upload block of the dump: allow-listed copy, None without a consent."""
    manager = getattr(hub, "share_upload", None)
    source = manager.diagnostics_source() if manager is not None else None
    if source is None:
        return None
    block = {key: source.get(key) for key in SHARE_UPLOAD_DIAG_KEYS}
    # A custom override host must not leak here while the option itself is redacted.
    if block["endpoint_origin"] != current_origin(DEFAULT_UPLOAD_ENDPOINT):
        block["endpoint_origin"] = _REDACTED
    return block


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: PowerGuesserConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry (aggregates only, no raw samples)."""
    hub = entry.runtime_data

    # Buffer statistics from SQLite
    buffer_stats = await hass.async_add_executor_job(hub.writer.db.stats)

    # Interval profiles for current tracked sources
    profiles: dict[str, Any] = {}
    for entity_id, source in hub.profile_sources.items():
        profiler = hub.profilers.get(entity_id)
        if profiler is None:
            continue

        measured_from: str | None = None
        if profiler.median_s is not None:
            measured_from = (
                MeasuredFrom.REPORTS.value
                if profiler.mode == Mode.RE_REPORTING
                else MeasuredFrom.CHANGES.value
            )

        profiles[entity_id] = {
            "role": source.role,
            "mode": profiler.mode.value,
            "measured_from": measured_from,
            "restored": profiler.restored,
            "median_s": profiler.median_s,
            "p90_s": profiler.p90_s,
            "delta_count": profiler.delta_count,
            "histogram": profiler.histogram(),
        }

    # Effective gating snapshot
    prof_data = hub.profile_coordinator.data
    if prof_data is not None:
        effective = {
            "interval_s": prof_data.effective_s,
            "assumed": prof_data.assumed,
            "enabled": [e.value for e in prof_data.enabled],
            "disabled": {
                e.value: reason for e, reason in prof_data.disabled.items()
            },
        }
    else:
        effective = {
            "interval_s": 30.0,
            "assumed": True,
            "enabled": ["step", "cycle_shape", "continuous"],
            "disabled": {},
        }

    # Bootstrap status and report
    bootstrap = dict(hub.bootstrap_coordinator.data or {})

    # Entry options (redacted: the upload endpoint override may name a private host)
    options = async_redact_data(
        dict(settings.options_view(entry)), {CONF_SHARE_ENDPOINT}
    )

    # Entry data (redacted: the key and the whole base URL, which may carry
    # userinfo or a key in the query, CLEAN-01 / T-07-04)
    data = async_redact_data(
        dict(settings.data_view(entry)), {CONF_LLM_API_KEY, CONF_LLM_BASE_URL}
    )

    # The probe result, copied once from a snapshot of entry.data with no await in
    # between, so a probe re-run racing this download yields the old or the new
    # six-field record, never a mix (CLEAN-01). A missing probe (or a non-dict)
    # reads None; model_mismatch is copied as stored, never recomputed.
    probe = settings.data_value(entry, CONF_LLM_PROBE)
    llm_probe = (
        {k: probe.get(k) for k in LLM_PROBE_DIAG_KEYS}
        if isinstance(probe, dict)
        else None
    )
    # WR-01: async_redact_data only replaces values by key NAME, so the raw probe
    # (every stored key, including a future secret-bearing one) would still ship
    # inside ``data``. Replace it there with the same allow-listed copy, so the
    # allow-list guarantee holds for the whole dump, not just the ``llm_probe`` key.
    if CONF_LLM_PROBE in data:
        data[CONF_LLM_PROBE] = llm_probe

    return {
        "buffer": buffer_stats,
        "profiles": profiles,
        "effective": effective,
        "bootstrap": bootstrap,
        "options": options,
        "data": data,
        "llm_probe": llm_probe,
        "share_upload": _share_upload_block(hub),
    }
