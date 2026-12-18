"""Release-artifact invariants for the v1.1 panel release (Phase 12, REL-01).

Three Phase-12 requirements were carried to completion by one-shot ``node -e``
verify commands and never pinned in the suite:

* the third-party credits in ``NOTICE`` (12-01 T3, SC2 / D-NOTICE) — the verbatim
  BSD 3-Clause text for the four bundled Lit packages and the seven Material
  Design Icons paths;
* the user guides (12-03 T1, SC4) — ``docs/CAPTURE.md`` and ``docs/PANEL.md``
  exist and are linked from ``README.md`` and ``docs/GETTING-STARTED.md``;
* the release gate's own invariant on the committed tree (``ci/release_check.sh``
  sections (a) and (f)) — ``manifest.version`` is a valid ``X.Y.Z`` / ``X.Y.ZbN``
  tag shape and its ``docs/releases/<version>.md`` notes file exists and is
  non-empty.

This file turns them into repeatable behavioural tests that can fail. Everything
reads the committed files, never a re-implementation. ``NOTICE``, ``README.md``,
``docs/`` and ``tests/`` are all in the public export, so the file runs there too.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_NOTICE = _REPO_ROOT / "NOTICE"
_MANIFEST = _REPO_ROOT / "custom_components" / "powerguesser" / "manifest.json"
_NOTES_DIR = _REPO_ROOT / "docs" / "releases"
_README = _REPO_ROOT / "README.md"
_GETTING_STARTED = _REPO_ROOT / "docs" / "GETTING-STARTED.md"
_CAPTURE = _REPO_ROOT / "docs" / "CAPTURE.md"
_PANEL = _REPO_ROOT / "docs" / "PANEL.md"

# The one tag shape the release gate accepts (`ci/release_check.sh` section (a)).
_TAG_RE = r"[0-9]+\.[0-9]+\.[0-9]+(b[0-9]+)?"

# The four Lit packages the committed bundle contains, with the versions NOTICE
# records. Kept as literals: the requirement is what NOTICE says, and the check
# must not depend on frontend/node_modules being installed.
_LIT_PACKAGES = [
    "lit 3.3.3",
    "@lit/reactive-element 2.1.2",
    "lit-html 3.3.3",
    "lit-element 4.2.2",
]

# The seven Material Design Icons the panel bundles (frontend/src/components/pg-icon.ts).
_MDI_ICONS = [
    "information-outline",
    "alert-circle-outline",
    "menu",
    "arrow-left",
    "refresh",
    "chevron-left",
    "chevron-right",
]

# Anchors of the BSD 3-Clause text NOTICE must reproduce verbatim. White-space is
# normalised before matching so a re-wrapped reproduction still passes.
_BSD3_ANCHORS = [
    "BSD 3-Clause License",
    "Copyright (c) 2017 Google LLC. All rights reserved.",
    "Redistribution and use in source and binary forms, with or without",
    'THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"',
    "OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE",
]


def _normalise(text: str) -> str:
    """Collapse runs of whitespace so a line-wrapped copy still matches."""
    return re.sub(r"\s+", " ", text)


def test_notice_credits_the_bundled_third_party_software() -> None:
    """SC2 / D-NOTICE: NOTICE carries the verbatim Lit licence and the MDI credits."""
    notice = _NOTICE.read_text(encoding="utf-8")
    flat = _normalise(notice)

    assert "Third-party software" in notice
    for credit in _LIT_PACKAGES:
        assert credit in notice, f"NOTICE does not credit {credit!r}"
    for anchor in _BSD3_ANCHORS:
        assert _normalise(anchor) in flat, f"NOTICE is missing the licence line {anchor!r}"

    assert "Material Design Icons" in notice
    assert "Apache License 2.0" in notice
    for icon in _MDI_ICONS:
        assert re.search(rf"\b{re.escape(icon)}\b", notice), f"NOTICE does not credit {icon!r}"


def test_committed_version_has_a_valid_shape_and_its_notes_file() -> None:
    """REL-01 / D-03: the committed tree satisfies the release gate's own
    invariants — manifest.version is X.Y.Z / X.Y.ZbN and its notes file exists
    and is non-empty (ci/release_check.sh sections (a) and (f))."""
    version = json.loads(_MANIFEST.read_text(encoding="utf-8"))["version"]
    assert re.fullmatch(_TAG_RE, version), f"manifest version {version!r} is not a tag shape"

    notes = _NOTES_DIR / f"{version}.md"
    assert notes.is_file(), f"docs/releases/{version}.md is missing for version {version}"
    assert notes.read_text(encoding="utf-8").strip(), f"{notes} is empty"


def test_release_check_passes_on_the_committed_tree(tmp_path: Path) -> None:
    """The real ci/release_check.sh passes for the committed version on the tree.

    Sections (a)-(f) run end to end (shape, manifest equality, hacs.json, the
    public links, LICENSE/NOTICE/README, the brand icons and the notes file), so a
    rewording of any of them must keep this green.
    """
    sh = shutil.which("sh")
    if sh is None or shutil.which("python3") is None:
        pytest.skip("needs a POSIX sh and python3 (WSL/Linux test environment)")

    version = json.loads(_MANIFEST.read_text(encoding="utf-8"))["version"]
    script = _REPO_ROOT / "ci" / "release_check.sh"
    assert script.is_file(), "ci/release_check.sh is missing"

    # An LF copy, matching ci/pytest.sh's CR-stripping precedent on a CRLF checkout.
    local = tmp_path / "release_check.sh"
    local.write_bytes(script.read_bytes().replace(b"\r\n", b"\n"))

    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    proc = subprocess.run(
        [sh, str(local), version],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert f"release_check OK for tag {version}" in proc.stdout


def test_user_guides_exist_and_are_linked() -> None:
    """SC4: the capture how-to and the panel guide ship and are reachable from
    README and Getting started, with their distinctive content present."""
    for guide in (_CAPTURE, _PANEL):
        assert guide.is_file(), f"{guide} is missing"

    capture = _CAPTURE.read_text(encoding="utf-8")
    # The automation route carries its single NFC recipe and links the full recipe
    # set and the event table in CONFIGURATION.md instead of copying them.
    assert "CONFIGURATION.md#automation-event-and-recipes" in capture
    assert "trigger: tag" in capture
    assert "interrupted" in capture

    panel = _PANEL.read_text(encoding="utf-8")
    for label in (
        "Reload page",
        "Load power traces",
        "Load {n} more",
        "Create capture",
        "Start training",
        "Cancel run",
        "Run validation",
        "Resembles {device}",
        "Compare with {device}",
        "Merge into {device}…",
        # Phase 22 (UI-SPEC matrix 144): the Settings area of the Training and
        # Devices tabs and the two device actions must be quoted too.
        "Save and test",
        "Grant consent",
        "Save limits",
        "Save schedule",
        "Save options",
        "Save phases",
        "Start session",
        "End session",
        "Roll back…",
        "Rename…",
        # Phase 23 (D-07, D-08, D-14): the two published deep links, the warning
        # that deleting a duplicate device takes its entities with it, and the
        # read-only meter line of the Phase power card.
        "/powerguesser/training/llm",
        "/powerguesser/training/budget",
        "removes its entities",
        "Power sensors on your grid meter's device",
    ):
        assert label in panel, f"docs/PANEL.md does not quote the label {label!r}"

    for doc in (_README, _GETTING_STARTED):
        text = doc.read_text(encoding="utf-8")
        assert "CAPTURE.md" in text, f"{doc.name} does not link the capture guide"
        assert "PANEL.md" in text, f"{doc.name} does not link the panel guide"


_CONFIGURATION = _REPO_ROOT / "docs" / "CONFIGURATION.md"


def _current_docs() -> list[Path]:
    """README and every guide under docs/, except the notes of earlier releases."""
    guides = [
        path
        for path in sorted((_REPO_ROOT / "docs").rglob("*.md"))
        if "releases" not in path.relative_to(_REPO_ROOT / "docs").parts
    ]
    return [_README, *guides]


def _section(text: str, title: str) -> str:
    """The text under the heading ``title`` up to the next heading of the same or a higher level."""
    lines = text.split("\n")
    for index, line in enumerate(lines):
        match = re.fullmatch(r"(#+)\s+" + re.escape(title) + r"\s*", line)
        if match is None:
            continue
        level = len(match.group(1))
        body: list[str] = []
        for later in lines[index + 1 :]:
            heading = re.match(r"(#+)\s", later)
            if heading is not None and len(heading.group(1)) <= level:
                break
            body.append(later)
        return "\n".join(body)
    raise AssertionError(f"no heading {title!r}")


def test_docs_describe_the_panel_as_the_only_settings_surface() -> None:
    """FLOW-03, D-02: no current guide sends a reader into the retired options flow,
    and CONFIGURATION.md names the two actions that work without the panel."""
    for doc in _current_docs():
        text = doc.read_text(encoding="utf-8").lower()
        for phrase in ("options flow", "options-flow", "options step", "phase 23"):
            assert phrase not in text, f"{doc.relative_to(_REPO_ROOT)} still says {phrase!r}"

    configuration = _CONFIGURATION.read_text(encoding="utf-8")
    without_panel = _section(configuration, "Without the panel")
    assert "powerguesser.learn" in without_panel
    assert "powerguesser.backfill_device" in without_panel
    # The anchors other guides link to stay.
    for heading in ("Guided capture", "Admin capture actions", "Automation event and recipes"):
        _section(configuration, heading)


def test_capture_docs_claim_only_what_capture_list_returns() -> None:
    """D-17: the docs name the per-capture fields the action returns (pinned by
    tests/ha/test_capture_services.py) and never a per-device total it does not."""
    fields = ("llm_verdict", "replay", "similar", "earlier_runs", "attached_as")
    for doc in (_CAPTURE, _CONFIGURATION):
        text = doc.read_text(encoding="utf-8")
        assert "capture_list" in text, f"{doc.name} does not name capture_list"
        for field in fields:
            assert f"`{field}`" in text or f"`result.{field}`" in text, (
                f"{doc.name} does not name the capture_list field {field!r}"
            )
        for line in text.split("\n"):
            if "capture_list" in line:
                lowered = line.lower()
                assert "not used for retraining" not in lowered, line
                assert "would have claimed" not in lowered, line
                assert "k of n" not in lowered, line


def test_testing_doc_names_the_validation_jobs() -> None:
    """12-03 T1: docs/TESTING.md names every sibling validation job and no longer
    carries the pre-Phase-11 shard facts."""
    testing = (_REPO_ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8")
    for job in ("hassfest", "musl-gate", "frontend", "export-dry-run"):
        assert job in testing, f"docs/TESTING.md does not name the {job} job"
    assert "parallel: 4" not in testing, "docs/TESTING.md still claims 4 parallel shards"
