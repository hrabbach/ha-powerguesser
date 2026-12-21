"""RPL-04 hardening: no stale exemption in `ci/invented_entity_ids.txt`.

The phase's own verification report recorded this gap: the exceptions file has
`tests/scripts/test_leak_scan.py::test_committed_exceptions_match_tracked_files`, the
allow-list has no equivalent. Every line of the allow-list silently exempts an
entity-id-shaped token from the scan's `unlisted entity ID` class, and the list is the
only narrowing left after the WR-02 fix. An entry whose code token was later removed
(or renamed) therefore keeps exempting the *same shape* forever — and that shape is
one a real device id can have (short single-word object ids were added there more than
once). This test walks the tracked tree with the scan's own token rule and
fails on any entry it can no longer find, so a stale exemption has to be removed
instead of quietly widening what the check accepts.

`ci/leak_scan.py` and its list are private (`ci/export_github.sh` exports only
`ci/pytest.sh`, `ci/release_check.sh` and `ci/musl_gate.sh`), so the file skips when
either is absent, like the other maintainer-only checks.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import shutil
import subprocess

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCAN = _REPO_ROOT / "ci" / "leak_scan.py"
_LIST = _REPO_ROOT / "ci" / "invented_entity_ids.txt"

_GIT = shutil.which("git")

pytestmark = [
    pytest.mark.skipif(
        _GIT is None,
        reason="needs git (the check walks the repository's tracked files)",
    ),
    pytest.mark.skipif(
        not (_SCAN.is_file() and _LIST.is_file()),
        reason="ci/leak_scan.py and its allow-list are maintainer-only (absent on the public tree)",
    ),
]


def _load_scan():
    """Load ci/leak_scan.py as a module via spec_from_file_location."""
    spec = importlib.util.spec_from_file_location("leak_scan", _SCAN)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tracked() -> list[tuple[Path, str]]:
    """(path, relative path) for every tracked file, as the scan itself resolves them."""
    names = subprocess.run(
        [_GIT, "ls-files", "-z"], cwd=str(_REPO_ROOT), capture_output=True, check=True
    )
    top = subprocess.run(
        [_GIT, "rev-parse", "--show-toplevel"],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    root = Path(top)
    return [
        (root / rel, rel)
        for rel in names.stdout.decode("utf-8", errors="replace").split("\0")
        if rel
    ]


def test_the_scan_reads_the_allow_list_this_test_checks() -> None:
    """The check below is only meaningful while the scan reads the committed list."""
    mod = _load_scan()

    assert Path(mod._INVENTED_LIST).resolve() == _LIST.resolve()


def test_every_allow_listed_token_still_occurs_in_the_tracked_tree() -> None:
    """No stale exemption: each entry is still a whole entity-id-shaped token in the tree."""
    mod = _load_scan()
    listed = mod._read_invented(_LIST)
    assert listed, "the allow-list is empty"

    seen: set[str] = set()
    for path, rel in _tracked():
        if rel == ".planning" or rel.startswith(".planning/"):
            continue  # the scan skips the ID class there (D-17)
        seen |= mod._unlisted_ids(mod._decode(path.read_bytes()), frozenset())

    stale = sorted(listed - seen)
    assert stale == [], (
        "the allow-list exempts tokens the tree no longer holds (remove the line, or the "
        "exemption keeps a real entity id of that shape out of the scan): "
        + ", ".join(stale)
    )
