"""The one read path for the settings a config entry stores (D-06).

Every PowerGuesser setting lives in ``entry.options`` (the panel's settings values,
plus the non-secret schedule and cap settings) or in ``entry.data`` (the LLM endpoint
block, the write-only API key and the probe result). Nothing outside this module
reads either mapping directly: a reader calls :func:`option` or :func:`data_value`
for one key, or takes :func:`options_view` / :func:`data_view` when it needs the
whole mapping. ``tests/ha/test_settings_accessor_lint.py`` fails on a direct
``.options`` / ``.data`` read anywhere else; ``settings.py`` is the one allow-listed
file (Configure no longer reads either mapping, FLOW-01).

Phase 22 (Plan 22-04) adds the *section* helpers the panel's guarded write uses:
a section is a fixed group of stored keys with its own stale-guard token, hashed
over the section's **effective** values (each key's stored value with its default
filled) so a save of identical values does not move the token. Only
non-secret keys may ever enter a section's values.

This module is the read half only — it never writes. It must also stay free of
imports from the runtime modules (``learning``, ``review_actions``,
``share_upload``, ...), because those modules import this one: any import back
would be a cycle. ``const`` is imported for the option keys and defaults, which
is what keeps the defaults single-sourced.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry

from .const import (
    CONF_INVERT_PHASES,
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_LLM_MODEL,
    CONF_LLM_PROBE,
    CONF_MAX_TOKENS,
    CONF_MIN_EDGE_W,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    CONF_MONTH_COST_LIMIT,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SHARE_NAMES,
    CONF_TRUNCATION_GUARD,
    CONF_VALIDATE_AFTER_LEARNING,
    DEFAULT_MAX_TOKENS,
    DEFAULT_MIN_EDGE_W,
    DEFAULT_MONTH_INPUT_TOKENS,
    DEFAULT_MONTH_OUTPUT_TOKENS,
    DEFAULT_RUN_INPUT_TOKENS,
    DEFAULT_RUN_OUTPUT_TOKENS,
    DEFAULT_SCHEDULE,
    DEFAULT_SCHEDULE_TIME,
    DEFAULT_SCHEDULE_WEEKDAY,
    DEFAULT_VALIDATE_AFTER_LEARNING,
    MAX_MIN_EDGE_W,
    MIN_MIN_EDGE_W,
)

# The length, in hex characters, of a section's stale-guard token. It is its own
# constant (never an import of ``review_actions.TOKEN_LEN``, which would be a
# cycle: review_actions imports learning.py, which imports this module) and a
# test pins the two equal, so ``panel_api.EXPECT`` bounds every expect field to
# exactly this many characters.
SECTION_TOKEN_LEN = 16


def options_view(entry: ConfigEntry[Any]) -> Mapping[str, Any]:
    """Return the entry's options mapping exactly as stored (read-only)."""
    return entry.options


def data_view(entry: ConfigEntry[Any]) -> Mapping[str, Any]:
    """Return the entry's data mapping exactly as stored (read-only)."""
    return entry.data


def option(entry: ConfigEntry[Any], key: str, default: Any = None) -> Any:
    """Return the stored option ``key``, or ``default`` when the key is absent."""
    return entry.options.get(key, default)


def data_value(entry: ConfigEntry[Any], key: str, default: Any = None) -> Any:
    """Return the stored data value ``key``, or ``default`` when the key is absent."""
    return entry.data.get(key, default)


def min_edge_w(entry: ConfigEntry[Any]) -> float:
    """Return the configured edge floor in W, clamped to the allowed range.

    The floor is the smallest power step a learning run, a capture or the live
    detector treats as an edge (``CONF_MIN_EDGE_W``). Absent or malformed values
    fall back to :data:`DEFAULT_MIN_EDGE_W` (the historical 120 W), so an install
    that never sets the option behaves exactly as before.
    """
    raw = option(entry, CONF_MIN_EDGE_W, DEFAULT_MIN_EDGE_W)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_MIN_EDGE_W
    if not math.isfinite(value):
        return DEFAULT_MIN_EDGE_W
    return min(MAX_MIN_EDGE_W, max(MIN_MIN_EDGE_W, value))


# The Learning options section (S76, D-13): the three booleans the Learning
# options card writes, each with the default the card shows. Every
# value is coerced with ``bool()`` so a stored non-bool is read as the card shows
# it and the token never depends on the stored spelling.
OPTIONS_KEYS: tuple[tuple[str, bool], ...] = (
    (CONF_SHARE_NAMES, False),
    (CONF_TRUNCATION_GUARD, True),
    (CONF_VALIDATE_AFTER_LEARNING, DEFAULT_VALIDATE_AFTER_LEARNING),
)

# The Token and cost limits card's section (S74, D-10; Plan 22-05): the five caps
# with the defaults the card shows, and the three optional prices/limit
# (a float, or None when the key is unset) — exactly the split the panel stores.
BUDGET_CAP_KEYS: tuple[tuple[str, int], ...] = (
    (CONF_MAX_TOKENS, DEFAULT_MAX_TOKENS),
    (CONF_RUN_INPUT_TOKENS, DEFAULT_RUN_INPUT_TOKENS),
    (CONF_RUN_OUTPUT_TOKENS, DEFAULT_RUN_OUTPUT_TOKENS),
    (CONF_MONTH_INPUT_TOKENS, DEFAULT_MONTH_INPUT_TOKENS),
    (CONF_MONTH_OUTPUT_TOKENS, DEFAULT_MONTH_OUTPUT_TOKENS),
)
BUDGET_PRICE_KEYS: tuple[str, ...] = (
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_MONTH_COST_LIMIT,
)
BUDGET_KEYS: tuple[str, ...] = (
    *(key for key, _default in BUDGET_CAP_KEYS),
    *BUDGET_PRICE_KEYS,
)

# The Schedule card's section (S75, D-10; Plan 22-05): the mode, the weekday code
# and the time as the stored "HH:MM:SS".
SCHEDULE_KEYS: tuple[tuple[str, Any], ...] = (
    (CONF_SCHEDULE, DEFAULT_SCHEDULE),
    (CONF_SCHEDULE_WEEKDAY, DEFAULT_SCHEDULE_WEEKDAY),
    (CONF_SCHEDULE_TIME, DEFAULT_SCHEDULE_TIME),
)

# Every section name a card can re-base (Sections = the guarded write's domains).
# The LLM endpoint's section is NOT listed here: it lives in ``entry.data`` (the
# write-only key and the probe) and its card reads its own read model
# (``panel_views.llm_settings_view``), so ``learning_settings_view`` never learns
# the endpoint URL, the model id or the key. ``section_values`` / ``section_token``
# still answer it by name (plan 22-06).
SECTION_NAMES: tuple[str, ...] = ("options", "budget", "schedule")

# The LLM endpoint section's non-secret values (S72, D-13, plan 22-06): the saved
# base URL and model (None when unset), the probe's timestamp and whether a key is
# stored. The key itself is NEVER a value — the token is a proxy that only says a
# key exists, never what it is (D-09, T-22-19).
LLM_SECTION = "llm"

# The Phase power card's section (S77, D-10, plan 22-09): the three raw stored
# phase entity ids (None when a phase is unmapped) and the invert flag. The ids
# are RAW (uncoerced) so the `hub.py` phase-id rename rewrite — which replaces a
# stored id in place — moves the token: a stale tab's save is then refused rather
# than allowed to undo the rename (D-14, T-22-33).
PHASE_SECTION = "phases"
PHASE_KEYS: tuple[str, ...] = (
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    CONF_INVERT_PHASES,
)


def _cap(entry: ConfigEntry[Any], key: str, default: int) -> int:
    """A stored cap as an int, or the default when nothing usable is stored.

    A hand-edited non-number reads as the default rather than raising on every
    panel read; the write path heals the stored value on the next save.
    """
    stored = option(entry, key, None)
    if isinstance(stored, bool) or not isinstance(stored, (int, float)):
        return int(default)
    return int(stored)


def _price(entry: ConfigEntry[Any], key: str) -> float | None:
    """A stored price or limit as a float, or None when unset or not a number."""
    stored = option(entry, key, None)
    if isinstance(stored, bool) or not isinstance(stored, (int, float)):
        return None
    return float(stored)


def section_values(entry: ConfigEntry[Any], section: str) -> dict[str, Any]:
    """The effective, non-secret values of one section, defaults filled (D-13).

    ``options`` is the Learning options card's three booleans, ``budget`` the
    Token and cost limits card's five defaulted caps and three prices/limit
    (float or None), ``schedule`` the Schedule card's mode, weekday code and
    time string, ``phases`` the Phase power card's three raw stored entity ids
    (None when unmapped) and its invert flag, and ``llm`` the LLM endpoint
    card's base URL, model, probe timestamp and "a key is stored" boolean (never
    the key itself). A section name outside those raises ``KeyError`` (the
    command maps it to ``invalid_request``); nothing is ever read for it, so a
    typo cannot silently hash an empty mapping.
    """
    if section == "options":
        return {
            key: bool(option(entry, key, default))
            for key, default in OPTIONS_KEYS
        }
    if section == "budget":
        values: dict[str, Any] = {
            key: _cap(entry, key, default) for key, default in BUDGET_CAP_KEYS
        }
        for key in BUDGET_PRICE_KEYS:
            values[key] = _price(entry, key)
        return values
    if section == "schedule":
        return {
            key: option(entry, key, default) for key, default in SCHEDULE_KEYS
        }
    if section == PHASE_SECTION:
        # Raw stored ids (None when absent) and the invert flag as a bool: the
        # rename rewrite replaces an id in place, so the token moves with it.
        return {
            CONF_PHASE_L1: option(entry, CONF_PHASE_L1) or None,
            CONF_PHASE_L2: option(entry, CONF_PHASE_L2) or None,
            CONF_PHASE_L3: option(entry, CONF_PHASE_L3) or None,
            CONF_INVERT_PHASES: bool(option(entry, CONF_INVERT_PHASES, False)),
        }
    if section == LLM_SECTION:
        probe = data_value(entry, CONF_LLM_PROBE)
        probed_at = probe.get("probed_at") if isinstance(probe, Mapping) else None
        return {
            "base_url": data_value(entry, CONF_LLM_BASE_URL) or None,
            "model": data_value(entry, CONF_LLM_MODEL) or None,
            "probed_at": probed_at,
            "key_set": bool(data_value(entry, CONF_LLM_API_KEY, "")),
        }
    raise KeyError(f"Unknown settings section: {section}")


def section_token(entry: ConfigEntry[Any], section: str) -> str:
    """The stale-guard token of one section (D-13, RESEARCH Pattern 2).

    ``SECTION_TOKEN_LEN`` lowercase hex characters: the sha256 of the canonical
    JSON of ``{"section": section, "values": section_values(entry, section)}``
    (sorted keys, compact separators, ``default=str``), the same idiom as
    ``review_actions.candidate_token``. It is identical across repeated reads of
    unchanged values and moves the moment one effective value moves, so a tab
    that read a different state is refused rather than allowed to overwrite it.
    """
    payload = json.dumps(
        {"section": section, "values": section_values(entry, section)},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:SECTION_TOKEN_LEN]
