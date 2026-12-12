"""Fence: only two modules may reach the network (Phase 17, Plan 17-01).

Inside ``custom_components/powerguesser`` only ``llm_client.py`` (the learning-phase LLM
client) and ``share_upload.py`` (the consent-gated profile upload) may reference
``async_get_clientsession`` or an aiohttp ``ClientSession``. Everything else, the
panel, the share and back-fill managers, the engine, must stay offline, so a third
outbound call site cannot appear without this test going red (PITFALLS: one network
call site per feature, each behind its own consent).

A pure ``ast`` scan: the scanned modules are never imported.
"""

from __future__ import annotations

import ast
from pathlib import Path

_PACKAGE = Path(__file__).resolve().parents[2] / "custom_components" / "powerguesser"

_ALLOWED = {"llm_client.py", "share_upload.py"}

# Every way a module gets an HTTP client session: the HA helpers and aiohttp's class,
# as a name, an attribute (``aiohttp.ClientSession``) or an import alias.
_SESSION_NAMES = {
    "async_get_clientsession",
    "async_create_clientsession",
    "ClientSession",
}


def _session_references(source: str) -> list[int]:
    """Line numbers of every reference to a client session in ``source``."""
    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id in _SESSION_NAMES:
            lines.append(node.lineno)
        elif isinstance(node, ast.Attribute) and node.attr in _SESSION_NAMES:
            lines.append(node.lineno)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            lines.extend(
                node.lineno for alias in node.names if alias.name.split(".")[-1] in _SESSION_NAMES
            )
    return sorted(set(lines))


def _offenders(root: Path) -> dict[str, list[int]]:
    """Relative path -> reference lines, for every module under ``root`` that has any."""
    found: dict[str, list[int]] = {}
    for path in sorted(root.rglob("*.py")):
        lines = _session_references(path.read_text(encoding="utf-8"))
        if lines:
            found[path.relative_to(root).as_posix()] = lines
    return found


def test_only_two_modules_reach_the_network() -> None:
    """Exactly llm_client.py and share_upload.py reference a client session."""
    found = _offenders(_PACKAGE)
    assert set(found) == _ALLOWED, found


def test_scan_reports_a_third_call_site(tmp_path: Path) -> None:
    """The scan itself is not vacuous: planted call sites in a copy of the tree are reported."""
    (tmp_path / "engine").mkdir()
    (tmp_path / "quiet.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "sneaky.py").write_text(
        "from homeassistant.helpers.aiohttp_client import async_get_clientsession\n"
        "\n"
        "def f(hass):\n"
        "    return async_get_clientsession(hass)\n",
        encoding="utf-8",
    )
    (tmp_path / "engine" / "direct.py").write_text(
        "import aiohttp\n\nasync def f():\n    return aiohttp.ClientSession()\n",
        encoding="utf-8",
    )
    (tmp_path / "aliased.py").write_text(
        "from aiohttp import ClientSession as S\n", encoding="utf-8"
    )
    found = _offenders(tmp_path)
    assert set(found) == {"sneaky.py", "engine/direct.py", "aliased.py"}
