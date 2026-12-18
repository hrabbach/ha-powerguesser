"""Tests for the settings accessor and the direct-read lint (D-06).

Two subjects share this module:

* the accessor itself, :mod:`custom_components.powerguesser.settings`, which is the
  one read path for the settings stored in a config entry's ``options`` and ``data``;
* the AST lint that keeps it that way, which fails on a direct ``.options`` /
  ``.data`` read of a config entry anywhere outside the allow-list.

**The lint is a name-based guard, not a whole-program dataflow proof.** It flags an
``.options`` / ``.data`` attribute whose base expression's last identifier ends in
``entry`` (and is not a ``subentry``) — the shapes the package actually writes:
``entry``, ``self.entry``, ``self._entry``, ``self.config_entry``, ``hub.entry``,
``updated_entry``, an alias such as ``options = hub.entry.options``. An alias whose
own name does not end in ``entry`` (``cfg = entry`` then ``cfg.options``) is outside
its reach, and so is a read through a helper that is passed the mapping rather than
the entry. The lint is the cheap, deterministic guard; keeping a new direct read out
of the package is the reviewer's and the accessor's job.
"""

import ast
from collections.abc import Mapping
from pathlib import Path

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.powerguesser import settings
from custom_components.powerguesser.const import (
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_SCHEDULE,
    CONF_SHARE_NAMES,
    DOMAIN,
)

PACKAGE = Path(__file__).resolve().parents[2] / "custom_components" / "powerguesser"

# The one file that may read ``entry.options`` / ``entry.data`` directly: the
# accessor module itself. Configure (config_flow.py) is a pointer screen that reads
# neither mapping (FLOW-01).
ALLOWED_FILES = {"settings.py"}

# Planted source text: every one of these is a direct config-entry read the lint
# must report.
FLAGGED_SOURCES = [
    'value = self.entry.options.get("x")',
    'value = self.config_entry.options.get("x")',
    "options = hub.entry.options",
    "snapshot = dict(updated_entry.data)",
    'value = self._entry.data["k"]',
]

# Planted source text: none of these is a config-entry attribute read.
CLEAN_SOURCES = [
    # A keyword argument, not an attribute read.
    "hass.config_entries.async_update_entry(entry, options=new)",
    # A config subentry's data, explicitly outside this lint (L360@8bd6713e).
    "value = sub.data",
    'name = subentry.data.get("name")',
    # The accessor is the intended replacement and reads nothing itself.
    'value = settings.option(entry, "k")',
]


def find_direct_reads(source: str, path: str) -> list[tuple[str, int]]:
    """Return ``(path, lineno)`` for every direct config-entry ``.options`` / ``.data`` read.

    A read is an attribute access named ``options`` or ``data`` whose base is a name
    or attribute whose last identifier ends in ``entry`` and is not a ``subentry``.
    Findings are de-duplicated and ordered by line, so the report names file and line
    of every finding.
    """
    findings: set[tuple[str, int]] = set()
    for node in ast.walk(ast.parse(source, filename=path)):
        if not isinstance(node, ast.Attribute) or node.attr not in {"options", "data"}:
            continue
        base = node.value
        if isinstance(base, ast.Name):
            name = base.id
        elif isinstance(base, ast.Attribute):
            name = base.attr
        else:
            continue
        if name.endswith("entry") and not name.endswith("subentry"):
            findings.add((path, node.lineno))
    return sorted(findings, key=lambda finding: (finding[0], finding[1]))


def _entry(
    data: dict | None = None, options: dict | None = None
) -> MockConfigEntry:
    """A config entry holding the given data and options."""
    return MockConfigEntry(
        domain=DOMAIN,
        data=data if data is not None else {CONF_LLM_BASE_URL: "https://llm.local"},
        options=options if options is not None else {CONF_SCHEDULE: "weekly"},
    )


def test_option_and_data_value_read_the_entry_and_keep_falsy_values() -> None:
    """A stored value is returned as stored; the default only fills an absent key."""
    entry = _entry(
        data={CONF_LLM_BASE_URL: "", CONF_LLM_API_KEY: "secret"},
        options={CONF_SHARE_NAMES: False, CONF_SCHEDULE: "weekly"},
    )

    # A stored falsy value is returned as stored, never replaced by the default.
    assert settings.option(entry, CONF_SHARE_NAMES, True) is False
    assert settings.option(entry, CONF_SCHEDULE) == "weekly"
    # An absent key takes the caller's default, or None when none is given.
    assert settings.option(entry, "absent", "fallback") == "fallback"
    assert settings.option(entry, "absent") is None

    assert settings.data_value(entry, CONF_LLM_BASE_URL, "fallback") == ""
    assert settings.data_value(entry, CONF_LLM_API_KEY) == "secret"
    assert settings.data_value(entry, "absent", 0) == 0
    assert settings.data_value(entry, "absent") is None


def test_the_views_equal_the_entry_and_refuse_item_assignment() -> None:
    """Both views read as the entry's own mappings and reject a write."""
    entry = _entry(
        data={CONF_LLM_BASE_URL: "https://llm.local", CONF_LLM_API_KEY: "secret"},
        options={CONF_SHARE_NAMES: True, CONF_SCHEDULE: "daily"},
    )

    options = settings.options_view(entry)
    data = settings.data_view(entry)

    assert isinstance(options, Mapping)
    assert isinstance(data, Mapping)
    assert dict(options) == dict(entry.options)
    assert dict(data) == dict(entry.data)
    # The whole mapping is visible through the view, not a subset.
    assert options[CONF_SCHEDULE] == "daily"
    assert data[CONF_LLM_API_KEY] == "secret"

    with pytest.raises(TypeError):
        options[CONF_SHARE_NAMES] = False  # type: ignore[index]
    with pytest.raises(TypeError):
        data[CONF_LLM_API_KEY] = "other"  # type: ignore[index]


def test_no_direct_entry_reads_outside_the_allow_list() -> None:
    """The package reads its settings through the accessor, with one named exception."""
    findings: list[tuple[str, int]] = []
    for module in sorted(PACKAGE.rglob("*.py")):
        if module.name in ALLOWED_FILES:
            continue
        findings.extend(
            find_direct_reads(module.read_text(encoding="utf-8"), str(module))
        )

    report = "\n".join(f"{path}:{line}" for path, line in findings)
    assert not findings, (
        "direct config-entry reads outside the allow-list "
        f"{sorted(ALLOWED_FILES)} — read through settings.option / settings.options_view "
        f"/ settings.data_value instead:\n{report}"
    )


def test_find_direct_reads_flags_an_entry_read_and_spares_a_keyword_and_a_subentry() -> None:
    """The planted shapes decide the lint: the config-entry reads are reported, the rest are not."""
    for source in FLAGGED_SOURCES:
        assert find_direct_reads(source, "planted.py") == [("planted.py", 1)], source

    for source in CLEAN_SOURCES:
        assert find_direct_reads(source, "planted.py") == [], source


def test_the_allow_listed_files_exist() -> None:
    """An allow-list entry can never silently cover a renamed or deleted file."""
    for name in sorted(ALLOWED_FILES):
        assert (PACKAGE / name).is_file(), f"allow-listed file {name} does not exist"
