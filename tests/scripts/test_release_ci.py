"""Tests for the release CI wiring: the tag filters, the release workflow and the gate.

Plan 12-01 (D-01) makes a beta tag (``X.Y.ZbN``) a second release channel: it must
be accepted by every tag filter (three GitLab rules, one GitHub glob), exported as a
tag only, and released as a GitHub pre-release. Nothing pinned that agreement before;
this file turns it into a repeatable test that can fail.

Everything is checked against the real files (never a re-implementation):

* the three GitLab tag rules in ``.gitlab-ci.yml`` are one identical, anchored regex
  that accepts exactly ``X.Y.Z`` and ``X.Y.ZbN``. ``.gitlab-ci.yml`` is not exported,
  so the GitLab half simply does not assert when the file is absent (the public tree).
* the GitHub glob in ``.github/workflows/release.yml`` accepts the same shape. GitHub's
  glob is translated with an explicit token map, not a library name matcher: a shell-style
  glob has no ``+`` quantifier, so it would translate ``[0-9]+`` to the wrong regex.
* the release step creates the release as a draft, compares ``isPrerelease`` with what
  the tag shape requires, and only then publishes it. The ``run`` text is taken from
  the parsed YAML and handed to ``bash`` with a stub ``gh`` first on ``PATH``.
* ``release_check.sh`` accepts ``X.Y.ZbN`` and refuses other tag shapes even when
  ``manifest.version`` equals them, and still requires ``docs/releases/<tag>.md``.
* ``release_check.sh`` also requires the single README ``## What is new in X.Y.Z``
  heading to match the tag's X.Y (a beta's ``bN`` is ignored).
* ``AwesomeVersion`` orders ``0.3.1 < 0.4.0b1 < 0.4.0b2 < 0.4.0`` — the Marketplace's
  own comparison.

The scripts and the workflow step are run as they are, so a rewrite of any of them
must keep this file green.

``bash``, ``sh``, ``git`` and ``python3`` are required. All are guaranteed in the
project's canonical test environment (WSL AlmaLinux-10 locally, Linux in
``ci/pytest.sh``); elsewhere the module skips with a reason instead of erroring.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import subprocess
import sys

import pytest
import yaml
from awesomeversion import AwesomeVersion

_REPO_ROOT = Path(__file__).resolve().parents[2]
_GITLAB_CI = _REPO_ROOT / ".gitlab-ci.yml"
_RELEASE_YML = _REPO_ROOT / ".github" / "workflows" / "release.yml"
_RELEASE_CHECK = _REPO_ROOT / "ci" / "release_check.sh"

_SH = shutil.which("sh")
_BASH = shutil.which("bash")
_GIT = shutil.which("git")
# IN-06: _archive_tree shells out to `tar` too, so the module must skip (not
# error) on a host that has sh/bash/git but no tar.
_TAR = shutil.which("tar")

pytestmark = pytest.mark.skipif(
    _SH is None or _BASH is None or _GIT is None or _TAR is None,
    reason="needs a POSIX sh, bash, git and tar (WSL/Linux test environment)",
)

# The one tag shape both CI systems accept: a release X.Y.Z or a beta X.Y.ZbN.
_TAG_RE = r"^[0-9]+\.[0-9]+\.[0-9]+(b[0-9]+)?$"

_ACCEPTED = ["0.4.0", "0.4.0b1", "0.4.0b12", "10.2.30"]
_REJECTED = ["v0.4.0", "0.4.0-rc1", "0.4.0b", "0.4.0b1x", "0.4", "0.4.0.1"]

# The receiver is versioned on its own (plan 17-12, G-17-1): a receiver-vX.Y.Z tag publishes
# the receiver image and nothing else. Its regex is disjoint from the integration one above.
_RECEIVER_TAG_RE = r"^receiver-v[0-9]+\.[0-9]+\.[0-9]+$"

_RECEIVER_ACCEPTED = ["receiver-v1.0.0", "receiver-v0.1.12", "receiver-v10.2.30"]
_RECEIVER_REJECTED = [
    "receiver-v1.0",
    "receiver-1.0.0",
    "receiver-v1.0.0b1",
    "receiver-v1.0.0-rc1",
    "v1.0.0",
    "1.0.0",
    "Receiver-v1.0.0",
    "receiver-v1.0.0.1",
]

# The stub `gh` the release-step test runs against: it records every invocation
# (one line of joined arguments), models whether a release exists through the
# $GH_STATE marker file (`create` makes it; a test may pre-seed it to simulate a
# release the prior run already created), and answers `release view` from the
# environment. `view` fails (exit 1) when no release exists, as the real `gh` does.
_GH_STUB = """#!/bin/sh
printf '%s\\n' "$*" >> "$GH_LOG"
if [ "$1" = "release" ] && [ "$2" = "view" ]; then
  if [ -f "$GH_STATE" ]; then
    printf '%s\\n' "$GH_VIEW_PRERELEASE"
    exit 0
  fi
  exit 1
fi
if [ "$1" = "release" ] && [ "$2" = "create" ]; then
  : > "$GH_STATE"
fi
exit 0
"""


def _gitlab_tag_patterns(text: str) -> list[str]:
    """Every `$CI_COMMIT_TAG =~ /.../ ` regex in the file, in order."""
    return re.findall(r"\$CI_COMMIT_TAG =~ /(.+?)/", text)


def _integration_tag_patterns(text: str) -> list[str]:
    """The tag regexes of the integration release: every one that is not the receiver's."""
    return [p for p in _gitlab_tag_patterns(text) if p != _RECEIVER_TAG_RE]


def _release_workflow() -> dict:
    """The parsed release workflow. PyYAML reads the key `on` as boolean True."""
    return yaml.safe_load(_RELEASE_YML.read_text(encoding="utf-8"))


def _release_step_run() -> str:
    """The `run` text of the step named "Create GitHub Release"."""
    workflow = _release_workflow()
    steps = workflow["jobs"]["release"]["steps"]
    step = next(s for s in steps if s.get("name") == "Create GitHub Release")
    return step["run"]


def _glob_to_regex(pattern: str) -> str:
    """Translate the small GitHub tag-glob subset this repository uses.

    Explicit and commented on purpose: a library name matcher has no ``+``
    quantifier, so it would translate GitHub's ``[0-9]+`` to the wrong regex. The
    mapped tokens are:

    * ``[0-9]`` stays a character class (copied verbatim, closing ``]`` included);
    * ``+`` after a class stays the one-or-more quantifier (GitHub's meaning);
    * ``.`` becomes a literal dot (GitHub's meaning);
    * a lower-case ASCII letter stands for itself (the ``b`` of a beta tag);
    * anything else is outside the repository's tag vocabulary and fails loudly.
    """
    out: list[str] = []
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "[":
            close = pattern.find("]", i + 1)
            if close == -1:
                raise ValueError(f"unterminated class in glob {pattern!r}")
            out.append(pattern[i : close + 1])
            i = close + 1
        elif ch == "+":
            out.append("+")
            i += 1
        elif ch == ".":
            out.append(r"\.")
            i += 1
        elif ch.isascii() and ch.islower():
            out.append(ch)
            i += 1
        else:
            raise ValueError(f"unmapped glob character {ch!r} in glob {pattern!r}")
    return "^" + "".join(out) + "$"


def _github_tag_globs() -> list[str]:
    """The `on.push.tags` globs, tolerating PyYAML's `on` -> True key."""
    workflow = _release_workflow()
    on = workflow.get("on", workflow.get(True))
    return list(on["push"]["tags"])


# --- the tag filters -------------------------------------------------------


def test_tag_filters_accept_the_same_shapes() -> None:
    """The three GitLab rules and the GitHub glob accept exactly X.Y.Z / X.Y.ZbN."""
    if _GITLAB_CI.exists():
        patterns = _gitlab_tag_patterns(_GITLAB_CI.read_text(encoding="utf-8"))
        # exactly three copies of the integration regex, two of the receiver regex, nothing else
        assert sorted(patterns) == sorted([_TAG_RE] * 3 + [_RECEIVER_TAG_RE] * 2), patterns
        integration = _integration_tag_patterns(_GITLAB_CI.read_text(encoding="utf-8"))
        assert len(integration) == 3, integration
        assert len(set(integration)) == 1, integration
        assert integration[0] == _TAG_RE, integration[0]
        for tag in _ACCEPTED:
            assert re.fullmatch(integration[0], tag), f"GitLab rule rejects {tag}"
        for tag in _REJECTED:
            assert not re.fullmatch(integration[0], tag), f"GitLab rule accepts {tag}"

    regexes = [_glob_to_regex(glob) for glob in _github_tag_globs()]
    for tag in _ACCEPTED:
        assert any(re.fullmatch(rx, tag) for rx in regexes), f"GitHub glob rejects {tag}"
    for tag in _REJECTED:
        assert not any(re.fullmatch(rx, tag) for rx in regexes), f"GitHub glob accepts {tag}"


def test_release_workflow_pins_actions_and_bounds_every_job() -> None:
    """WR-01/WR-02: every `uses:` is a pinned ref (full SHA or a major tag) and
    every job in the release workflow carries a job-level timeout."""
    workflow = _release_workflow()
    for name, job in workflow["jobs"].items():
        assert job.get("timeout-minutes"), f"{name} has no timeout-minutes"
        for step in job.get("steps", []):
            if "uses" not in step:
                continue
            ref = step["uses"].split("@", 1)[1]
            assert re.fullmatch(r"[0-9a-f]{40}", ref) or re.fullmatch(
                r"v[0-9]+(\.[0-9]+)*", ref
            ), f"{name}: unpinned action {step['uses']!r}"


def test_glob_translation_raises_on_an_unmapped_character() -> None:
    """A tag glob outside the repository's vocabulary fails instead of matching."""
    with pytest.raises(ValueError):
        _glob_to_regex("[0-9]+.[0-9]+.[0-9]+*")


def test_glob_translation_does_not_use_a_library_glob() -> None:
    """The translator is explicit: a library glob (no `+`) must not be involved."""
    src = Path(__file__).read_text(encoding="utf-8")
    assert "fn" + "match" not in src
    assert not re.search(
        r"^\s*(import\s+" + "glo" + r"b\b|from\s+" + "glo" + r"b\s+import)",
        src,
        re.MULTILINE,
    )


# --- the release step ------------------------------------------------------


def _run_release_step(
    tmp_path: Path, ref_name: str, prerelease_value: str, existing: bool = False
) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run the workflow's release step under `bash -e` with a stub `gh` on PATH.

    ``existing`` pre-seeds the stub's release marker, simulating a draft that a
    prior run already created (the WR-07 resumable path).
    """
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(_GH_STUB)
    gh.chmod(0o755)

    step = tmp_path / "release_step.sh"
    step.write_text(_release_step_run())

    log = tmp_path / "gh.log"
    state = tmp_path / "gh.state"
    if existing:
        state.write_text("")
    env = dict(os.environ)
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    env["GH_LOG"] = str(log)
    env["GH_STATE"] = str(state)
    env["GH_VIEW_PRERELEASE"] = prerelease_value
    env["GITHUB_REF_NAME"] = ref_name

    proc = subprocess.run(
        [_BASH, "-e", str(step)],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    return proc, [c for c in calls if c]


def _subcommands(calls: list[str]) -> list[str]:
    """The `gh release <sub>` subcommands, in call order."""
    return [c.split()[1] for c in calls if c.startswith("release ")]


def test_release_step_beta_creates_a_draft_prerelease_then_publishes(tmp_path: Path) -> None:
    """A beta: probe (not found), create --draft --prerelease, assert true, publish."""
    proc, calls = _run_release_step(tmp_path, "0.4.0b1", "true")

    assert proc.returncode == 0, proc.stderr
    # The leading `view` is the WR-07 existence probe; the release does not exist
    # yet, so the step then creates it, re-reads isPrerelease, and publishes.
    assert _subcommands(calls) == ["view", "create", "view", "edit"]
    create = calls[1]
    assert "--draft" in create
    assert "--prerelease" in create
    assert "--verify-tag" in create
    assert "--notes-file docs/releases/0.4.0b1.md" in create


def test_release_step_stable_creates_a_draft_without_prerelease(tmp_path: Path) -> None:
    """A release: probe, create --draft (no --prerelease), assert false, publish."""
    proc, calls = _run_release_step(tmp_path, "0.4.0", "false")

    assert proc.returncode == 0, proc.stderr
    assert _subcommands(calls) == ["view", "create", "view", "edit"]
    assert "--prerelease" not in calls[1]


def test_release_step_beta_answering_false_stays_a_draft(tmp_path: Path) -> None:
    """A beta whose isPrerelease came back false fails before publishing."""
    proc, calls = _run_release_step(tmp_path, "0.4.0b1", "false")

    assert proc.returncode != 0
    assert _subcommands(calls) == ["view", "create", "view"]


def test_release_step_stable_answering_true_stays_a_draft(tmp_path: Path) -> None:
    """A release whose isPrerelease came back true fails before publishing."""
    proc, calls = _run_release_step(tmp_path, "0.4.0", "true")

    assert proc.returncode != 0
    assert _subcommands(calls) == ["view", "create", "view"]


def test_release_step_resumes_an_existing_draft(tmp_path: Path) -> None:
    """A re-run after a prior run created the draft skips `create` and publishes
    (WR-07): the probe finds the release, the assert passes, the edit publishes."""
    proc, calls = _run_release_step(tmp_path, "0.4.0b1", "true", existing=True)

    assert proc.returncode == 0, proc.stderr
    assert _subcommands(calls) == ["view", "edit"]


def test_release_step_resume_with_a_wrong_flag_stays_a_draft(tmp_path: Path) -> None:
    """A resumed draft whose flag is wrong fails the assert and is not published."""
    proc, calls = _run_release_step(tmp_path, "0.4.0b1", "false", existing=True)

    assert proc.returncode != 0
    assert _subcommands(calls) == ["view"]


# --- version ordering ------------------------------------------------------


def test_beta_orders_below_its_release() -> None:
    """HA's AwesomeVersion is what the Marketplace uses; the chain must hold."""
    assert (
        AwesomeVersion("0.3.1")
        < AwesomeVersion("0.4.0b1")
        < AwesomeVersion("0.4.0b2")
        < AwesomeVersion("0.4.0")
    )


# --- the release gate ------------------------------------------------------


def _archive_tree(dest: Path) -> None:
    """`git archive HEAD` extracted into dest (a real, exportable tree)."""
    archive = dest.parent / "tree.tar"
    proc = subprocess.run(
        [_GIT, "archive", "HEAD", "-o", str(archive)],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    dest.mkdir(parents=True, exist_ok=True)
    extract = subprocess.run(
        ["tar", "-x", "-C", str(dest), "-f", str(archive)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert extract.returncode == 0, extract.stderr


def _release_check(
    tmp_path: Path,
    tag: str,
    manifest_version: str,
    with_notes: bool,
    notes_text: str | None = None,
    whats_new: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run the real ci/release_check.sh on an extracted tree with a shaped gate input.

    ``whats_new`` replaces the README's ``## What is new`` heading lines. ``None``
    plants one heading matching the tag (``bN`` stripped), so a test about another
    check stays independent of the committed README's version.
    """
    tree = tmp_path / "gate-tree"
    _archive_tree(tree)

    if whats_new is None:
        whats_new = ["## What is new in " + re.sub(r"b[0-9]+$", "", tag)]
    readme_path = tree / "README.md"
    lines = readme_path.read_bytes().decode("utf-8").splitlines(keepends=True)
    eol = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    kept: list[str] = []
    insert_at: int | None = None
    for line in lines:
        if line.startswith("## What is new"):
            if insert_at is None:
                insert_at = len(kept)
            continue
        kept.append(line)
    if insert_at is None:
        insert_at = len(kept)
    kept[insert_at:insert_at] = [heading + eol for heading in whats_new]
    readme_path.write_bytes("".join(kept).encode("utf-8"))

    manifest_path = tree / "custom_components" / "powerguesser" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["version"] = manifest_version
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    notes = tree / "docs" / "releases" / f"{tag}.md"
    if with_notes:
        notes.write_text(
            f"# PowerGuesser {tag}\n" if notes_text is None else notes_text,
            encoding="utf-8",
        )
    elif notes.exists():
        notes.unlink()

    script = tmp_path / "release_check.sh"
    script.write_bytes(_RELEASE_CHECK.read_bytes().replace(b"\r\n", b"\n"))
    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    return subprocess.run(
        [_SH, str(script), tag],
        cwd=str(tree),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_release_check_accepts_a_beta(tmp_path: Path) -> None:
    """A beta whose manifest matches and whose notes file exists passes."""
    proc = _release_check(tmp_path, "0.4.0b1", "0.4.0b1", with_notes=True)
    assert proc.returncode == 0, proc.stderr


def test_release_check_refuses_a_shaped_but_unknown_tag(tmp_path: Path) -> None:
    """A tag that is not X.Y.Z / X.Y.ZbN is refused even when the manifest matches."""
    proc = _release_check(tmp_path, "0.4.0-rc1", "0.4.0-rc1", with_notes=True)
    assert proc.returncode != 0
    assert "is not X.Y.Z" in proc.stderr


def test_release_check_refuses_a_prefixed_tag(tmp_path: Path) -> None:
    """`v0.4.0` is refused even when the manifest equals it."""
    proc = _release_check(tmp_path, "v0.4.0", "v0.4.0", with_notes=True)
    assert proc.returncode != 0
    assert "is not X.Y.Z" in proc.stderr


def test_release_check_beta_needs_its_notes_file(tmp_path: Path) -> None:
    """A beta with no docs/releases/<tag>.md is refused."""
    proc = _release_check(tmp_path, "0.4.0b1", "0.4.0b1", with_notes=False)
    assert proc.returncode != 0
    assert "docs/releases/0.4.0b1.md" in proc.stderr


def test_release_check_refuses_empty_notes(tmp_path: Path) -> None:
    """A whitespace-only release-notes file is refused (IN-07)."""
    proc = _release_check(
        tmp_path, "0.4.0b1", "0.4.0b1", with_notes=True, notes_text="  \n\t\n"
    )
    assert proc.returncode != 0
    assert "docs/releases/0.4.0b1.md" in proc.stderr
    assert "is empty" in proc.stderr


def test_release_check_accepts_the_matching_whats_new_heading(tmp_path: Path) -> None:
    """Tag 0.6.0 under the '0.6.0 (Share)' heading passes."""
    proc = _release_check(
        tmp_path,
        "0.6.0",
        "0.6.0",
        with_notes=True,
        whats_new=["## What is new in 0.6.0 (Share)"],
    )
    assert proc.returncode == 0, proc.stderr
    assert "release_check OK for tag 0.6.0" in proc.stdout


def test_release_check_refuses_a_stale_minor_heading(tmp_path: Path) -> None:
    """Tag 0.7.0 under a 0.6.0 heading fails with the minor mismatch."""
    proc = _release_check(
        tmp_path,
        "0.7.0",
        "0.7.0",
        with_notes=True,
        whats_new=["## What is new in 0.6.0 (Share)"],
    )
    assert proc.returncode != 0
    assert "What-is-new section" in proc.stderr
    assert "is for 0.6 but tag 0.7.0 is release 0.7" in proc.stderr


def test_release_check_refuses_a_missing_whats_new_heading(tmp_path: Path) -> None:
    """A README with no What-is-new heading fails."""
    proc = _release_check(tmp_path, "0.6.0", "0.6.0", with_notes=True, whats_new=[])
    assert proc.returncode != 0
    assert "no '## What is new in X.Y.Z' heading" in proc.stderr
    assert "What-is-new section" in proc.stderr


def test_release_check_refuses_two_whats_new_headings(tmp_path: Path) -> None:
    """Two What-is-new headings fail (exactly one is allowed)."""
    proc = _release_check(
        tmp_path,
        "0.6.0",
        "0.6.0",
        with_notes=True,
        whats_new=[
            "## What is new in 0.6.0 (Share)",
            "## What is new in 0.5.0 (Refine)",
        ],
    )
    assert proc.returncode != 0
    assert "2 '## What is new' headings" in proc.stderr
    assert "What-is-new section" in proc.stderr


def test_release_check_ignores_the_beta_suffix_for_the_heading(tmp_path: Path) -> None:
    """Tag 0.7.0b1 passes under a '0.7.0' heading (the bN is stripped)."""
    proc = _release_check(
        tmp_path,
        "0.7.0b1",
        "0.7.0b1",
        with_notes=True,
        whats_new=["## What is new in 0.7.0"],
    )
    assert proc.returncode == 0, proc.stderr


def test_release_check_keeps_the_minor_heading_for_a_patch(tmp_path: Path) -> None:
    """Tag 0.6.1 passes under the '0.6.0 (Share)' heading (a patch keeps it)."""
    proc = _release_check(
        tmp_path,
        "0.6.1",
        "0.6.1",
        with_notes=True,
        whats_new=["## What is new in 0.6.0 (Share)"],
    )
    assert proc.returncode == 0, proc.stderr


def test_release_check_refuses_a_versionless_heading(tmp_path: Path) -> None:
    """A '## What is new' heading with no version is malformed."""
    proc = _release_check(
        tmp_path, "0.6.0", "0.6.0", with_notes=True, whats_new=["## What is new"]
    )
    assert proc.returncode != 0
    assert "is not '## What is new in X.Y.Z'" in proc.stderr
    assert "What-is-new section" in proc.stderr


def test_release_check_reports_a_truncated_brand_icon(tmp_path: Path) -> None:
    """A brand icon shorter than an IHDR chunk fails with an ERROR line, not a
    traceback (IN-02)."""
    tree = tmp_path / "icon-tree"
    _archive_tree(tree)
    manifest = json.loads(
        (tree / "custom_components" / "powerguesser" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    tag = manifest["version"]
    (tree / "custom_components" / "powerguesser" / "brand" / "icon.png").write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
    )

    script = tmp_path / "release_check.sh"
    script.write_bytes(_RELEASE_CHECK.read_bytes().replace(b"\r\n", b"\n"))
    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    proc = subprocess.run(
        [_SH, str(script), tag],
        cwd=str(tree),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "too short for an IHDR chunk" in proc.stderr
    assert "Traceback" not in proc.stderr



# --- the receiver-test job (plan 17-10, D-17) ----------------------------------------------

_EXPORT_SCRIPT = _REPO_ROOT / "ci" / "export_github.sh"
_RECEIVER_COMPOSE = _REPO_ROOT / "receiver" / "compose.yaml"
_TESTING_DOC = _REPO_ROOT / "docs" / "TESTING.md"


def _gitlab_ci() -> dict:
    """The parsed .gitlab-ci.yml; skips when it is absent (the public tree)."""
    if not _GITLAB_CI.exists():
        pytest.skip(".gitlab-ci.yml is not part of the public tree")
    return yaml.safe_load(_GITLAB_CI.read_text(encoding="utf-8"))


def _changes_summary():
    """The loaded ci/changes_summary.py module; skips when absent (the public tree)."""
    path = _REPO_ROOT / "ci" / "changes_summary.py"
    if not path.exists():
        pytest.skip("ci/changes_summary.py is not part of the public tree")
    spec = importlib.util.spec_from_file_location("changes_summary", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _mr_changes(job: dict) -> list[str]:
    """The `changes` list of the job's merge-request rule."""
    for rule in job["rules"]:
        if "merge_request_event" in rule.get("if", "") and "changes" in rule:
            return list(rule["changes"])
    raise AssertionError("no merge-request rule with a changes list")


def test_receiver_job_runs_the_contract_suite() -> None:
    """receiver-test: validate stage, python:3.14, bounded, hash-pinned install, the receiver suite."""
    job = _gitlab_ci()["receiver-test"]

    assert job["stage"] == "validate"
    assert job["image"] == "python:3.14"
    assert job.get("timeout"), "the job needs a timeout"
    script = "\n".join(job["script"])
    assert "pip install" in script
    assert "--require-hashes" in script
    assert "receiver/requirements-dev.txt" in script
    assert "pytest -c receiver/pytest.ini receiver/tests" in script


def test_receiver_job_rules() -> None:
    """Tags are skipped by the plain presence rule; merge requests run it on receiver or schema changes."""
    text = _GITLAB_CI.read_text(encoding="utf-8") if _GITLAB_CI.exists() else ""
    job = _gitlab_ci()["receiver-test"]
    rules = job["rules"]

    # the &skip-tag anchor shape: the first rule skips a tag by its presence, no regex
    assert rules[0] == {"if": "$CI_COMMIT_TAG", "when": "never"}
    assert not any("=~" in rule.get("if", "") for rule in rules)
    # a regex here would make the three-pattern pin of the tag filters count four
    assert len(_integration_tag_patterns(text)) == 3

    changes = _mr_changes(job)
    assert "receiver/**/*" in changes
    assert "docs/bundle-schema-v1.json" in changes
    assert any('"web"' in rule.get("if", "") for rule in rules)
    assert not any("schedule" in rule.get("if", "") for rule in rules)


def test_receiver_image_job_builds_without_pushing() -> None:
    """receiver-image (G-17-1): the proven docker-in-docker shape on the build runner, check only."""
    job = _gitlab_ci()["receiver-image"]

    assert job["stage"] == "validate"
    assert job["image"] == "docker:29"
    assert "docker:29-dind" in job["services"]
    assert job["variables"]["DOCKER_TLS_CERTDIR"] == ""
    assert job["variables"]["BUILDX_NO_DEFAULT_ATTESTATIONS"] == "1"
    assert sorted(job["tags"]) == ["build", "x86-64"]
    assert job.get("timeout"), "the job needs a timeout"
    script = "\n".join(job["script"])
    assert "sh receiver/ci/image.sh check" in script
    text = "\n".join([*job.get("before_script", []), *job["script"]])
    for word in ("push", "login", "publish", "CI_REGISTRY"):
        assert word not in text, f"the merge-request job text names {word!r}"


def test_receiver_image_job_rules() -> None:
    """receiver-image: one merge-request rule, on the receiver, the bundle schema and the CI file."""
    job = _gitlab_ci()["receiver-image"]

    assert len(job["rules"]) == 1, job["rules"]
    assert "merge_request_event" in job["rules"][0]["if"]
    assert sorted(_mr_changes(job)) == sorted(
        ["receiver/**/*", "docs/bundle-schema-v1.json", ".gitlab-ci.yml"]
    )


def test_code_review_covers_receiver() -> None:
    """A receiver-only merge request gets the automatic review."""
    assert "receiver/**/*" in _mr_changes(_gitlab_ci()["code-review"])


def test_receiver_job_absent_from_export() -> None:
    """The receiver is private: ci/export_github.sh's ALLOWLIST has no receiver entry."""
    if not _EXPORT_SCRIPT.exists():
        pytest.skip("ci/export_github.sh is not part of the public tree")
    match = re.search(r'^ALLOWLIST="([^"]*)"', _EXPORT_SCRIPT.read_text(encoding="utf-8"), re.M)
    assert match, "ALLOWLIST line not found"
    entries = match.group(1).split()
    assert entries, "ALLOWLIST is empty"
    assert not [entry for entry in entries if "receiver" in entry], entries


def test_compose_publishes_only_a_bound_port() -> None:
    """The receiver is reachable only on a bound address: no all-interfaces port, a read-only root, a minimal log.

    Owner decision 2026-12-11 ("B: port + firewall"): NPMplus is on another host, so the app port is
    published on RECEIVER_BIND (default loopback); every published port names a host address.
    """
    if not _RECEIVER_COMPOSE.exists():
        pytest.skip("receiver/ is not part of the public tree")
    compose = yaml.safe_load(_RECEIVER_COMPOSE.read_text(encoding="utf-8"))

    assert compose["services"], "no service"
    for name, service in compose["services"].items():
        assert service.get("ports"), f"{name} publishes no port"
        for entry in service["ports"]:
            assert str(entry).startswith("${RECEIVER_BIND:-127.0.0.1}:"), f"{name} port {entry!r} has no bound address"
        assert service.get("network_mode") != "host", f"{name} uses the host network"
        assert service["logging"]["driver"] == "json-file", name
        assert service["read_only"] is True, name
    assert "networks" not in compose, "the compose file must not declare an external proxy network"


_RECEIVER_DOCKERFILE = _REPO_ROOT / "receiver" / "Dockerfile"
_RECEIVER_PULL_IMAGE_RE = r"registry\.gitlab\.[a-z0-9.-]+/hrabbach/ha-powerguesser/receiver"
_RECEIVER_TAG_PART = "${RECEIVER_TAG:-latest}"


def _receiver_service() -> dict:
    """The single receiver service of receiver/compose.yaml; skips on the public tree."""
    if not _RECEIVER_COMPOSE.exists():
        pytest.skip("receiver/ is not part of the public tree")
    compose = yaml.safe_load(_RECEIVER_COMPOSE.read_text(encoding="utf-8"))
    assert list(compose["services"]) == ["receiver"], list(compose["services"])
    return compose["services"]["receiver"]


def test_compose_pulls_the_registry_image() -> None:
    """The EU host pulls the CI-built image: no build section, the project registry, a pinnable tag."""
    service = _receiver_service()
    assert "build" not in service, "the compose file must pull, not build"
    image = service["image"]
    repository, separator, tag = image.rpartition(":${")
    assert separator, f"image {image!r} has no ${{...}} tag part"
    assert re.fullmatch(_RECEIVER_PULL_IMAGE_RE, repository), repository
    assert "${" + tag == _RECEIVER_TAG_PART, tag


def test_compose_header_describes_the_komodo_stack() -> None:
    """The compose header describes the Komodo Stack and its stack variables, not a host CLI workflow.

    G-17-10 (owner decision 2026-12-10): the file is deployed as a Komodo Stack that uses it from this
    repository's git, so the comment lines above `services:` name Komodo, RECEIVER_TAG, RECEIVER_BIND and
    RECEIVER_PORT and carry no Compose or docker CLI call. Owner decision 2026-12-11 ("B: port + firewall"):
    NPMplus runs on another host, so the old proxy-network stack variable is gone.
    """
    if not _RECEIVER_COMPOSE.exists():
        pytest.skip("receiver/ is not part of the public tree")
    header: list[str] = []
    for line in _RECEIVER_COMPOSE.read_text(encoding="utf-8").splitlines():
        if line.startswith("services:"):
            break
        header.append(line)
    text = "\n".join(header)
    for needle in ("Komodo", "RECEIVER_TAG", "RECEIVER_BIND", "RECEIVER_PORT"):
        assert needle in text, f"the compose header lacks {needle!r}"
    assert "NPMPLUS_NETWORK" not in text, "the compose header still names the old proxy-network variable"
    for banned in ("docker compose", "docker login", ".env", "export "):
        assert banned not in text, f"the compose header still names {banned!r}"


def test_compose_keeps_the_container_hardening() -> None:
    """Every 17-10 container property survives the move from build to pull (T-17-30, T-17-32).

    Owner decision 2026-12-11 ("B: port + firewall"): NPMplus is on another host, so the service has the one
    ports entry below (loopback unless RECEIVER_BIND says otherwise, never all interfaces) and joins the
    Compose project's own default network: no networks block, no external network.
    """
    service = _receiver_service()
    compose = yaml.safe_load(_RECEIVER_COMPOSE.read_text(encoding="utf-8"))

    assert service["ports"] == ["${RECEIVER_BIND:-127.0.0.1}:${RECEIVER_PORT:-8080}:8080"]
    assert "network_mode" not in service
    assert service["read_only"] is True
    assert service["cap_drop"] == ["ALL"]
    assert "no-new-privileges:true" in service["security_opt"]
    assert service["init"] is True
    tmp_entries = [entry for entry in service["tmpfs"] if entry.split(":")[0] == "/tmp"]
    assert len(tmp_entries) == 1, service["tmpfs"]
    tmp_options = tmp_entries[0].split(":", 1)[1].split(",")
    assert "noexec" in tmp_options and "nosuid" in tmp_options, tmp_options
    assert "receiver-data:/data" in service["volumes"]
    assert "receiver-data" in compose["volumes"]
    assert "networks" not in service
    assert "networks" not in compose
    assert service["logging"] == {
        "driver": "json-file",
        "options": {"max-size": "1m", "max-file": "2"},
    }
    assert "privileged" not in service
    assert "user" not in service


def test_receiver_dockerfile_keeps_its_pins() -> None:
    """The image CI builds keeps its digest-pinned base, hashed installs and non-root user."""
    if not _RECEIVER_DOCKERFILE.exists():
        pytest.skip("receiver/ is not part of the public tree")
    lines = _RECEIVER_DOCKERFILE.read_text(encoding="utf-8").splitlines()
    from_lines = [line for line in lines if line.startswith("FROM ")]
    assert len(from_lines) == 1 and "@sha256:" in from_lines[0], from_lines
    pip_lines = [line for line in lines if "pip install" in line and not line.lstrip().startswith("#")]
    assert pip_lines and all("--require-hashes" in line for line in pip_lines), pip_lines
    user_lines = [line for line in lines if line.startswith("USER ")]
    assert user_lines == ["USER 10001:10001"], user_lines


_RECEIVER_README = _REPO_ROOT / "receiver" / "README.md"


def _readme_sections() -> dict[str, str]:
    """README.md split at its "## " headings: heading text -> section body. Skips on the public tree."""
    if not _RECEIVER_README.exists():
        pytest.skip("receiver/ is not part of the public tree")
    sections: dict[str, list[str]] = {}
    current = ""
    in_fence = False
    for line in _RECEIVER_README.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
        if line.startswith("## ") and not in_fence:
            current = line[3:].strip()
            sections[current] = []
        elif current:
            sections[current].append(line)
    return {heading: "\n".join(body) for heading, body in sections.items()}


def _section(prefix: str, *, contains: bool = False) -> str:
    """The body of the one "## " section whose heading starts with (or contains) the text."""
    sections = _readme_sections()
    found = [
        body
        for heading, body in sections.items()
        if (prefix in heading if contains else heading.startswith(prefix))
    ]
    assert len(found) == 1, f"expected one '## {prefix}' section, found {len(found)}: {list(sections)}"
    return found[0]


def test_receiver_readme_deploys_with_komodo() -> None:
    """The Deploy section stands the receiver up from Komodo alone: no host shell command, no .env.

    The owner's EU host is managed entirely through Komodo (G-17-10, owner decision 2026-12-10), so the
    deploy steps are written at the Komodo UI level: a Stack from receiver/compose.yaml in git, a read-only
    registry account for the pulls, and the stack variables the compose file reads. Nothing is built or
    run by hand on the host, so the section carries no code fence and no Compose or docker CLI call.
    Owner decision 2026-12-11 ("B: port + firewall"): NPMplus is on another host, so the section also
    carries RECEIVER_BIND, RECEIVER_PORT and the required firewall rule (DOCKER-USER, with the X-Real-IP reason).
    """
    section = _section("Deploy")
    repository = _receiver_service()["image"].split(":${")[0]
    for needle in (
        "Komodo",
        "Stack",
        "receiver/compose.yaml",
        "stack variable",
        "read-only",
        "RECEIVER_TAG",
        "RECEIVER_BIND",
        "RECEIVER_PORT",
        "firewall",
        "DOCKER-USER",
        "X-Real-IP",
        repository,
    ):
        assert needle in section, f"the Deploy section lacks {needle!r}"
    assert "```" not in section, "the Komodo deploy steps must carry no code fence"
    for banned in (
        "docker compose",
        "docker login",
        "docker network",
        "docker inspect",
        "docker pull",
        "buildx",
        ".env",
        "export RECEIVER_TAG",
        "export RECEIVER_BIND",
        "export RECEIVER_PORT",
        "NPMPLUS_NETWORK",
        "--build",
    ):
        assert banned not in section, f"the Deploy section still names {banned!r}"


def test_receiver_readme_documents_release_and_ci_check() -> None:
    """A maintainer finds how a receiver image is released and where it is checked."""
    release = _section("Release", contains=True)
    assert "receiver-v" in release and "receiver-image-publish" in release
    tests = _section("Tests")
    assert "receiver-image" in tests and "receiver/ci/image.sh" in tests
    text = _RECEIVER_README.read_text(encoding="utf-8")
    assert "-f receiver/compose.yaml" not in text, "host commands run in the compose directory"


def test_receiver_readme_states_the_latest_rule() -> None:
    """The release section says latest moves only for the highest version, and how to run a backport."""
    release = _section("Release", contains=True)
    for needle in ("highest", "backport", "RECEIVER_TAG"):
        assert needle in release, f"the Release section lacks {needle!r}"


def test_receiver_readme_has_no_host_compose_steps() -> None:
    """No operator section asks for a command on the host; the container commands run in Komodo.

    G-17-10 (owner decision 2026-12-10): the EU host is managed entirely through Komodo, so the kill
    switch, the removal command and the post-deploy check reach the container through a Komodo container
    terminal and read the receiver's log in Komodo, never on the host. The section starting "Log retention"
    is the owner's explicit exception: it concerns the NPMplus host, not the receiver, and keeps its
    NPMplus-host commands; so are "What is in this directory" and "Tests" (a file table and the
    developer-machine/CI commands).
    """
    text = _RECEIVER_README.read_text(encoding="utf-8")
    for banned in ("docker compose", "docker login", ".env", "buildx"):
        assert banned not in text, f"the README still names {banned!r}"

    host_command = re.compile(
        r"docker (network|inspect|pull|exec|logs|images)|"
        r"export RECEIVER_TAG|export RECEIVER_BIND|export RECEIVER_PORT"
    )
    excluded = ("What is in this directory", "Log retention", "Tests")
    for heading, body in _readme_sections().items():
        if heading.startswith(excluded):
            continue
        assert not host_command.search(body), f"'## {heading}' still names a host command"

    release = _section("Release", contains=True)
    assert "```" not in release, "the Release section carries no code fence"
    assert "docker" not in release, "the Release section names no docker command"

    for name in ("Kill switch", "Removal on request", "Post-deploy check"):
        assert "Komodo" in _section(name), f"the {name} section must name Komodo"

    kill = _section("Kill switch")
    assert "touch /data/DISABLED" in kill
    assert "rm /data/DISABLED" in kill

    removal = _section("Removal on request")
    for needle in ("python -m pg_receiver remove <8 hex>", "--all", "exits 3"):
        assert needle in removal, f"the Removal on request section lacks {needle!r}"

    post = _section("Post-deploy check")
    assert "receiver/post_deploy_check.py" in post
    assert "ls -t /data" in post


def test_receiver_readme_keeps_the_proxy_and_retention_sections() -> None:
    """The NPMplus snippet and the Log retention section stay as the owner kept them (2026-12-10).

    The Log retention section concerns the NPMplus host, not the receiver: it is the owner's explicit
    exception to G-17-10's no-host-command rule and keeps its NPMplus-host commands, pinned here so
    nobody rewrites the section for Komodo.
    """
    proxy = _section("NPMplus proxy host")
    for needle in ("client_max_body_size 2m;", "proxy_set_header X-Real-IP $remote_addr;"):
        assert needle in proxy, f"the NPMplus snippet lacks {needle!r}"
    retention = _section("Log retention")
    for needle in (
        "LOGROTATE=true",
        "Repeat the check after every NPMplus upgrade",
        "docker inspect --format '{{.HostConfig.LogConfig}}'",
    ):
        assert needle in retention, f"the Log retention section lacks {needle!r}"


def test_receiver_readme_points_the_version_check_at_the_release_item() -> None:
    """The roll-back bullet points at the RELEASING item as a sentence, not a verb-less clause (IN-01).

    The Deploy section carries the "Upgrade or roll back" subsection, whose last bullet ended in a
    clause with no verb ("Which version runs is checked as docs/releases/RELEASING.md, release
    checklist step 6, describes."). It now reads as a sentence naming the same checklist item 6.
    """
    section = _section("Deploy")
    assert "Upgrade or roll back" in section, "the Deploy section no longer carries the roll-back subsection"
    assert "item 6" in section, "the version-check bullet does not point at the release item 6"
    assert "release checklist step 6" not in section


def test_testing_doc_names_receiver_job() -> None:
    """docs/TESTING.md tells a contributor the private receiver jobs exist and states the latest rule."""
    text = _TESTING_DOC.read_text(encoding="utf-8")
    assert "receiver-test" in text
    assert re.search(r"receiver-image(?!-publish)", text), "receiver-image is not named"
    assert "receiver-image-publish" in text
    assert "highest" in text, "docs/TESTING.md does not state the latest rule"


def test_testing_doc_states_the_pytest_durations_timeout() -> None:
    """The durations figure in docs/TESTING.md is derived from the job's own timeout (IN-02).

    docs/TESTING.md quoted a 45-minute cap for the manual ``pytest-durations`` job whose
    ``.gitlab-ci.yml`` entry is ``timeout: 90m``. The figure is read from the parsed job here, so a
    later CI change fails this test instead of silently misleading a maintainer.
    """
    timeout = _gitlab_ci()["pytest-durations"]["timeout"]
    minutes = timeout[:-1] if isinstance(timeout, str) and timeout.endswith("m") else timeout
    text = _TESTING_DOC.read_text(encoding="utf-8")
    assert f"{minutes}-minute timeout" in text, (
        f"docs/TESTING.md does not quote the pytest-durations job's {minutes}-minute timeout"
    )


_RELEASING_DOC = _REPO_ROOT / "docs" / "releases" / "RELEASING.md"


def _releasing_item(number: int) -> str:
    """The privacy-checklist item `N. **` up to the next numbered item; skips on the public tree."""
    if not _RELEASING_DOC.exists():
        pytest.skip("docs/releases/RELEASING.md is not part of the public tree")
    lines = _RELEASING_DOC.read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith(f"{number}. **")), None)
    assert start is not None, f"checklist item {number} not found"
    end = next(
        (i for i, line in enumerate(lines[start + 1 :], start + 1) if re.match(r"^\d+\. \*\*", line)),
        len(lines),
    )
    return "\n".join(lines[start:end])


def test_releasing_item_6_checks_the_receiver_in_komodo() -> None:
    """Item 6 verifies the running receiver in Komodo against the registry, with no host command.

    G-17-10 (owner decision 2026-12-10): the EU host is managed through Komodo, so the retention-sweep
    and running-version checks use Komodo's update check, the registry tag digests and the receiver log
    instead of docker inspect / buildx on the host (this also retires review finding IN-05).
    """
    item = _releasing_item(6)
    for needle in ("Komodo", "receiver-v", "RECEIVER_TAG", "digest", "retention sweep failed"):
        assert needle in item, f"checklist item 6 lacks {needle!r}"
    for banned in ("docker", "buildx"):
        assert banned not in item, f"checklist item 6 still names {banned!r}"


# --- the receiver tag pipeline (plan 17-12, G-17-1) ------------------------------------------


def test_receiver_tag_regex_is_disjoint() -> None:
    """The receiver tag and the integration tag are different shapes: neither starts the other's jobs."""
    for tag in _RECEIVER_ACCEPTED:
        assert re.fullmatch(_RECEIVER_TAG_RE, tag), f"receiver regex rejects {tag}"
        assert not re.fullmatch(_TAG_RE, tag), f"integration regex accepts {tag}"
    for tag in _RECEIVER_REJECTED:
        assert not re.fullmatch(_RECEIVER_TAG_RE, tag), f"receiver regex accepts {tag}"
    for tag in _ACCEPTED:
        assert not re.fullmatch(_RECEIVER_TAG_RE, tag), f"receiver regex accepts {tag}"


def test_receiver_image_publish_job_shape() -> None:
    """receiver-image-publish: release stage, never auto-cancelled, the proven dind shape, one tag rule."""
    job = _gitlab_ci()["receiver-image-publish"]

    assert job["stage"] == "release"
    assert job["interruptible"] is False
    assert job["image"] == "docker:29"
    assert "docker:29-dind" in job["services"]
    assert job["variables"]["DOCKER_TLS_CERTDIR"] == ""
    assert job["variables"]["BUILDX_NO_DEFAULT_ATTESTATIONS"] == "1"
    assert sorted(job["tags"]) == ["build", "x86-64"]
    assert job.get("timeout"), "the job needs a timeout"
    # a retry after a partial push would meet the already-published version tag; settle by hand
    assert "retry" not in job
    assert len(job["rules"]) == 1, job["rules"]
    match = re.fullmatch(r"\$CI_COMMIT_TAG =~ /(.+)/", job["rules"][0]["if"])
    assert match, job["rules"][0]
    assert match.group(1) == _RECEIVER_TAG_RE
    assert 'sh receiver/ci/image.sh publish "$CI_COMMIT_TAG"' in job["script"]
    # the login and both pushes live in the script, never in the YAML
    text = "\n".join([*job.get("before_script", []), *job["script"]])
    assert "docker login" not in text
    assert "docker push" not in text


def _rule_matches(expression: str, variables: dict[str, str]) -> bool:
    """Evaluate one `if` expression of the three forms the file uses; anything else raises."""
    bare = re.fullmatch(r"\$([A-Z_]+)", expression)
    if bare:
        return bool(variables.get(bare.group(1)))
    equal = re.fullmatch(r'\$([A-Z_]+) == "([^"]*)"', expression)
    if equal:
        return variables.get(equal.group(1), "") == equal.group(2)
    regex = re.fullmatch(r"\$([A-Z_]+) =~ /(.+)/", expression)
    if regex:
        value = variables.get(regex.group(1))
        return value is not None and re.search(regex.group(2), value) is not None
    raise ValueError(f"unmodelled rule expression: {expression!r}")


def _first_rule_runs(
    rules: list[dict], variables: dict[str, str], changed: list[str] | None = None
) -> bool:
    """GitLab's rule order: the first rule whose `if` and `changes` match decides.

    A rule's `if` is evaluated before `changed` is consulted, so web, schedule and
    tag simulations (``changed=None``) pass over merge-request rules without
    raising. A rule whose `if` matches and that carries `changes` raises ValueError
    when ``changed`` is None, or when `changes` is not a list; when no changed path
    full-matches a pattern, evaluation falls through to the next rule.
    """
    for rule in rules:
        if "changes" in rule and not isinstance(rule["changes"], list):
            raise ValueError(f"rule changes must be a list: {rule!r}")
        if "if" in rule and not _rule_matches(rule["if"], variables):
            continue
        if "changes" in rule:
            if changed is None:
                raise ValueError(f"rule needs changed paths to evaluate changes: {rule!r}")
            if not any(
                PurePosixPath(path).full_match(pattern)
                for path in changed
                for pattern in rule["changes"]
            ):
                continue
        return rule.get("when", "on_success") not in ("never", "manual")
    return False


def _job_rules(ci: dict, name: str) -> list[dict] | None:
    """A job's own rules, else those of the first `extends` template that has them."""
    job = ci[name]
    if "rules" in job:
        return job["rules"]
    parents = job.get("extends", [])
    for parent in [parents] if isinstance(parents, str) else parents:
        inherited = _job_rules(ci, parent)
        if inherited is not None:
            return inherited
    return None


_NOT_JOBS = {"workflow", "default", "stages", "variables", "include"}


def _pipeline_jobs(
    ci: dict, changed: list[str] | None = None, **variables: str
) -> set[str] | None:
    """The jobs a pipeline with these variables (and changed paths) runs.

    Returns None when the workflow creates no pipeline.
    """
    if not _first_rule_runs(ci["workflow"]["rules"], variables, changed):
        return None
    jobs: set[str] = set()
    for name, job in ci.items():
        if name in _NOT_JOBS or name.startswith(".") or not isinstance(job, dict):
            continue
        rules = _job_rules(ci, name)
        if rules is None or _first_rule_runs(rules, variables, changed):
            jobs.add(name)
    return jobs


def _tag_pipeline(tag: str) -> dict[str, str]:
    return {"CI_PIPELINE_SOURCE": "push", "CI_COMMIT_TAG": tag}


def test_tag_pipelines_do_not_cross() -> None:
    """A receiver tag runs only the receiver publish; an integration tag never publishes the receiver."""
    ci = _gitlab_ci()

    assert _pipeline_jobs(ci, **_tag_pipeline("receiver-v1.2.3")) == {"receiver-image-publish"}
    for tag in ("0.6.0", "0.6.0b1"):
        assert _pipeline_jobs(ci, **_tag_pipeline(tag)) == {"release-check", "export-github"}, tag
    for tag in ("receiver-v1.2", "receiver-v1.2.3b1"):
        assert _pipeline_jobs(ci, **_tag_pipeline(tag)) is None, tag

    merge_request = _pipeline_jobs(
        ci, changed=[".gitlab-ci.yml"], CI_PIPELINE_SOURCE="merge_request_event"
    )
    assert merge_request is not None
    assert "receiver-image" in merge_request
    assert "receiver-image-publish" not in merge_request

    web = _pipeline_jobs(ci, CI_PIPELINE_SOURCE="web")
    assert web is not None
    assert "receiver-image-publish" not in web


def test_rule_evaluator_rejects_unknown_expressions() -> None:
    """An `if` outside the modelled forms raises instead of guessing."""
    for expression in ('$CI_COMMIT_TAG && $CI_COMMIT_BRANCH', '$A != "x"', "$A == 'x'", "not an expression"):
        with pytest.raises(ValueError):
            _rule_matches(expression, {})
    assert _rule_matches('$A == "x"', {"A": "x"})
    assert not _rule_matches("$A", {})
    assert _rule_matches("$A =~ /^b+$/", {"A": "bbb"})
    assert not _rule_matches("$A =~ /^b+$/", {})


# --- merge-request scoping and changes-summary (plan 19-01, D-01..D-11) ----------------------

_TODAY_WEB = {"hassfest", "musl-gate", "pytest", "export-dry-run", "frontend", "receiver-test"}
_TODAY_SCHEDULE = {"hassfest", "musl-gate", "pytest", "export-dry-run", "frontend"}
_TODAY_TAG = {"release-check", "export-github"}
_TODAY_FORCED_TAG = {
    "hassfest",
    "musl-gate",
    "pytest",
    "export-dry-run",
    "frontend",
    "release-check",
    "export-github",
}
_TODAY_RECEIVER_TAG = {"receiver-image-publish"}

# Advisory review keeps its own inclusion allowlist; changes-summary never selects it.
_UNSCOPED_BY_SUMMARY = {"code-review"}


def test_rule_model_evaluates_if_before_changes() -> None:
    """The `if` clause decides before `changes` is read, and malformed `changes` raises."""
    rules = [{"if": '$CI_PIPELINE_SOURCE == "merge_request_event"', "changes": ["docs/**/*"]}]
    assert _first_rule_runs(rules, {"CI_PIPELINE_SOURCE": "web"}, changed=None) is False
    with pytest.raises(ValueError):
        _first_rule_runs(rules, {"CI_PIPELINE_SOURCE": "merge_request_event"}, changed=None)
    assert _first_rule_runs(rules, {"CI_PIPELINE_SOURCE": "merge_request_event"}, changed=["docs/a.md"])
    assert not _first_rule_runs(rules, {"CI_PIPELINE_SOURCE": "merge_request_event"}, changed=["src/a.py"])
    with pytest.raises(ValueError):
        _first_rule_runs(
            [{"if": '$CI_PIPELINE_SOURCE == "merge_request_event"', "changes": "docs/**/*"}],
            {"CI_PIPELINE_SOURCE": "merge_request_event"},
            changed=["docs/a.md"],
        )

    ci = _gitlab_ci()
    assert isinstance(_pipeline_jobs(ci, CI_PIPELINE_SOURCE="web"), set)
    assert isinstance(_pipeline_jobs(ci, CI_PIPELINE_SOURCE="schedule"), set)


def test_release_pipelines_keep_todays_job_sets() -> None:
    """D-01/SC4: tag, forced-tag, schedule and receiver-tag sets are unchanged; web adds changes-summary."""
    ci = _gitlab_ci()
    assert _pipeline_jobs(ci, CI_PIPELINE_SOURCE="schedule") == _TODAY_SCHEDULE
    assert _pipeline_jobs(ci, CI_PIPELINE_SOURCE="web") == _TODAY_WEB | {"changes-summary"}
    assert _pipeline_jobs(ci, **_tag_pipeline("0.7.0")) == _TODAY_TAG
    assert _pipeline_jobs(ci, **_tag_pipeline("0.7.0b1")) == _TODAY_TAG
    assert _pipeline_jobs(ci, **_tag_pipeline("0.7.0"), RELEASE_VALIDATE="1") == _TODAY_FORCED_TAG
    assert _pipeline_jobs(ci, **_tag_pipeline("receiver-v1.2.3")) == _TODAY_RECEIVER_TAG


_CODE_ONLY_JOBS = {"changes-summary", "hassfest", "musl-gate", "pytest", "export-dry-run", "code-review"}
_DOCS_ONLY_JOBS = {"changes-summary", "pytest-docs", "export-dry-run"}


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ([".planning/STATE.md"], {"changes-summary"}),
        (
            [".gitlab-ci.yml"],
            {
                "changes-summary",
                "hassfest",
                "musl-gate",
                "pytest",
                "pytest-docs",
                "export-dry-run",
                "frontend",
                "receiver-test",
                "receiver-image",
                "code-review",
            },
        ),
        (["docs/CAPTURE.md"], _DOCS_ONLY_JOBS),
        (["README.md"], _DOCS_ONLY_JOBS),
        (
            ["frontend/test/format.test.ts"],
            {"changes-summary", "frontend", "pytest-docs", "export-dry-run", "code-review"},
        ),
        (
            ["frontend/src/i18n/en.ts"],
            {"changes-summary", "frontend", "pytest-docs", "export-dry-run", "code-review", "pytest"},
        ),
        (["custom_components/powerguesser/sensor.py"], _CODE_ONLY_JOBS),
        ([".planning/STATE.md", "custom_components/powerguesser/sensor.py"], _CODE_ONLY_JOBS),
        (
            ["receiver/pg_receiver/limits.py"],
            {"changes-summary", "pytest", "receiver-test", "receiver-image", "code-review"},
        ),
        (
            ["custom_components/powerguesser/panel/powerguesser-panel.js"],
            {
                "changes-summary",
                "hassfest",
                "musl-gate",
                "pytest",
                "export-dry-run",
                "frontend",
                "code-review",
            },
        ),
        (
            ["docs/bundle-schema-v1.json"],
            {"changes-summary", "pytest", "pytest-docs", "export-dry-run", "receiver-test", "receiver-image"},
        ),
        ([".githooks/pre-commit"], {"changes-summary", "code-review"}),
        (["renovate.json"], {"changes-summary"}),
        ([".github/workflows/validate.yml"], _DOCS_ONLY_JOBS),
        (["ci/export_github.sh"], {"changes-summary", "pytest", "export-dry-run", "code-review"}),
    ],
    ids=[
        "planning-only",
        "ci-only",
        "docs-only",
        "readme-only",
        "frontend-only",
        "frontend-i18n",
        "code-only",
        "mixed",
        "receiver-only",
        "panel-bundle",
        "bundle-schema",
        "githooks-only",
        "renovate-only",
        "github-only",
        "export-script",
    ],
)
def test_mr_matrix_job_sets(changed: list[str], expected: set[str]) -> None:
    """Each changed-path set selects exactly its jobs in the model and in classify()."""
    ci = _gitlab_ci()
    summary = _changes_summary()
    jobs = _pipeline_jobs(ci, changed=changed, CI_PIPELINE_SOURCE="merge_request_event")
    assert jobs == expected
    selected, unknown = summary.classify(changed)
    assert unknown == []
    assert set(selected) == expected - {"changes-summary", "code-review"}


def test_summary_patterns_equal_job_changes() -> None:
    """JOB_PATTERNS equals every scoped job's MR changes list; D-11 rule constraints hold."""
    ci = _gitlab_ci()
    summary = _changes_summary()
    text = _GITLAB_CI.read_text(encoding="utf-8")

    mr_change_jobs = set()
    for job_name, patterns in summary.JOB_PATTERNS.items():
        changes = _mr_changes(ci[job_name])
        assert sorted(changes) == sorted(patterns), job_name
        assert len(changes) < 50, f"{job_name} has {len(changes)} patterns (limit < 50)"

    for name, job in ci.items():
        if name in _NOT_JOBS or name.startswith(".") or not isinstance(job, dict):
            continue
        rules = _job_rules(ci, name) or []
        for rule in rules:
            if "changes" in rule:
                assert "if" in rule and "merge_request_event" in rule["if"], (name, rule)
                assert len(rule["changes"]) < 50, (name, len(rule["changes"]))
                mr_change_jobs.add(name)
            if "if" not in rule:
                assert rule.get("when") == "manual", (name, rule)

    assert mr_change_jobs - _UNSCOPED_BY_SUMMARY == set(summary.JOB_PATTERNS)
    assert len(summary.JOB_PATTERNS["receiver-image"]) < 50
    assert len(_mr_changes(ci["receiver-image"])) < 50

    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            assert "!reference" not in stripped, line


def test_every_tracked_file_is_in_a_known_area() -> None:
    """Every git-tracked file matches at least one JOB_PATTERNS or NO_JOB_PATTERNS glob."""
    _gitlab_ci()
    summary = _changes_summary()
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=_REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert tracked, "no tracked files found"
    selected, unknown = summary.classify(tracked)
    assert unknown == []
    assert selected


def test_prefix_lookalikes_are_unknown() -> None:
    """Whole-path full_match never treats a shared prefix as a known area (edge CI-02)."""
    _gitlab_ci()
    summary = _changes_summary()
    paths = ["docsx/a.md", "README.md.bak", "tests_old/x.py", "uv.lock"]
    selected, unknown = summary.classify(paths)
    assert selected == []
    assert unknown == sorted(paths)


# --- pytest-docs and read guards (plan 19-01 Task 2, D-06, D-07, D-03) -----------------------

# Tests whose source hits the doc-reader tripwire without reading a repository doc.
_NOT_DOC_READERS = {
    "tests/ha/test_upgrade_fixtures.py": "names tests/fixtures/upgrade/README.md in its docstring only",
    "tests/scripts/test_render_accuracy_table.py": "writes a README template into tmp_path and never reads the repository README",
}

_DOC_READER_RE = re.compile(r"[\"']docs[\"']|docs/|README|CONTRIBUTING|NOTICE|LICENSE|\.github")
_FRONTEND_TOKEN_RE = re.compile(r"^frontend/[A-Za-z0-9_./-]+$")


def _tracked_test_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", "tests/"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return sorted(
        _REPO_ROOT / p for p in out.split("\0") if p.startswith("tests/") and p.endswith(".py")
    )


def _resolve_test_module(dotted: str) -> Path | None:
    rel = dotted.replace(".", "/")
    for candidate in (f"{rel}.py", f"{rel}/__init__.py"):
        path = _REPO_ROOT / candidate
        if path.is_file():
            return path
    return None


def _imported_test_modules(module_path: Path) -> set[Path]:
    """Tracked tests/**/*.py files imported via `from tests.X import ...` or `import tests.X`."""
    tree = ast.parse(module_path.read_text(encoding="utf-8"), filename=str(module_path))
    found: set[Path] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "tests" or alias.name.startswith("tests."):
                    hit = _resolve_test_module(alias.name)
                    if hit is not None:
                        found.add(hit)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if node.module == "tests" or node.module.startswith("tests."):
                hit = _resolve_test_module(node.module)
                if hit is not None:
                    found.add(hit)
                for alias in node.names:
                    sub = _resolve_test_module(f"{node.module}.{alias.name}")
                    if sub is not None:
                        found.add(sub)
    found.discard(module_path)
    return found


def _transitive_test_imports(module_path: Path) -> set[Path]:
    seen: set[Path] = set()
    stack = list(_imported_test_modules(module_path))
    while stack:
        current = stack.pop()
        if current in seen or current == module_path:
            continue
        seen.add(current)
        stack.extend(_imported_test_modules(current))
    return seen


def _div_operands(node: ast.AST) -> list[ast.AST]:
    """Flatten a left-associative `/` chain into [leftmost, seg1, seg2, ...]."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return [*_div_operands(node.left), node.right]
    return [node]


def _frontend_paths_read(module_path: Path) -> set[str]:
    """Frontend paths a Python module reads via `/` joins or whitespace-free path literals.

    A bare `_ROOT / "frontend"` directory handle is not a file read, and an assertion
    message such as "frontend/src/lib/api.ts is missing" holds spaces and is ignored.
    """
    tree = ast.parse(module_path.read_text(encoding="utf-8"), filename=str(module_path))
    inner_lefts = {
        id(node.left)
        for node in ast.walk(tree)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)
    }
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if _FRONTEND_TOKEN_RE.match(node.value):
                found.add(node.value)
        elif (
            isinstance(node, ast.BinOp)
            and isinstance(node.op, ast.Div)
            and id(node) not in inner_lefts
        ):
            operands = _div_operands(node)
            for index, operand in enumerate(operands):
                if isinstance(operand, ast.Constant) and operand.value == "frontend":
                    segments: list[str] = []
                    for rest in operands[index + 1 :]:
                        if isinstance(rest, ast.Constant) and isinstance(rest.value, str):
                            segments.append(rest.value)
                        else:
                            break
                    if segments:
                        found.add("/".join(["frontend", *segments]))
    return found


def _pytest_doc_tests() -> list[str]:
    job = _gitlab_ci()["pytest-docs"]
    return job["variables"]["PYTEST_DOC_TESTS"].split()


def test_pytest_docs_job_shape() -> None:
    """pytest-docs: MR-only validate job running the doc-reading test files in one unsplit pass."""
    ci = _gitlab_ci()
    summary = _changes_summary()
    job = ci["pytest-docs"]

    assert job["stage"] == "validate"
    assert job["image"] == "python:3.14"
    assert job.get("timeout"), "pytest-docs needs a timeout"
    assert "sh ci/pytest.sh $PYTEST_DOC_TESTS" in job["script"]
    assert len(job["rules"]) == 1, job["rules"]
    rule = job["rules"][0]
    assert "merge_request_event" in rule["if"]
    assert rule["changes"] == list(summary.JOB_PATTERNS["pytest-docs"])
    for rel in _pytest_doc_tests():
        assert (_REPO_ROOT / rel).is_file(), f"PYTEST_DOC_TESTS entry {rel} is missing"


def test_pytest_jobs_runner_tags() -> None:
    """CI-05 (D-26): the three pytest jobs are pinned to aws + x86-64, durations stays on docker.

    A pipeline created from this branch can only place ``pytest``, ``pytest-docs``
    and ``receiver-test`` on a runner that carries both ``aws`` and ``x86-64``
    (the pin test compares the sorted list, so the order in the file is free),
    while ``pytest-durations`` keeps its single ``docker`` tag for disk. The
    release gate's job names (``pytest N/6``) stay valid only with six shards,
    so the count is pinned here too.
    """
    ci = _gitlab_ci()

    for job_name in ("pytest", "pytest-docs", "receiver-test"):
        job = ci[job_name]
        assert job.get("tags"), f"{job_name} needs a runner-tag list"
        assert sorted(job["tags"]) == ["aws", "x86-64"], (job_name, job["tags"])

    assert sorted(ci["pytest-durations"]["tags"]) == ["docker"]
    assert ci["pytest"]["parallel"] == 6


def test_doc_reading_tests_run_in_pytest_docs() -> None:
    """Every test module reading docs/README/CONTRIBUTING/NOTICE/LICENSE/.github (or importing one) runs in pytest-docs."""
    _gitlab_ci()
    doc_tests = set(_pytest_doc_tests())
    tracked = _tracked_test_files()
    tracked_rel = {p.relative_to(_REPO_ROOT).as_posix(): p for p in tracked}

    hits = {
        rel
        for rel, path in tracked_rel.items()
        if _DOC_READER_RE.search(path.read_text(encoding="utf-8"))
    }
    for excluded, reason in _NOT_DOC_READERS.items():
        assert excluded in tracked_rel, f"stale _NOT_DOC_READERS entry {excluded} ({reason})"
        assert excluded in hits, f"{excluded} no longer hits the doc-reader regex ({reason})"

    doc_modules = {tracked_rel[rel] for rel in hits - set(_NOT_DOC_READERS)}
    covered = set(doc_modules)
    for path in tracked:
        if _transitive_test_imports(path) & doc_modules:
            covered.add(path)

    missing = sorted(
        p.relative_to(_REPO_ROOT).as_posix()
        for p in covered
        if p.relative_to(_REPO_ROOT).as_posix() not in doc_tests
    )
    assert missing == [], f"doc-reading test modules missing from PYTEST_DOC_TESTS: {missing}"


def test_frontend_paths_read_by_python_tests_select_their_job() -> None:
    """Every frontend path a Python test reads (directly or via imported test modules) selects its job."""
    ci = _gitlab_ci()
    summary = _changes_summary()
    doc_tests = set(_pytest_doc_tests())
    pytest_patterns = tuple(summary.JOB_PATTERNS["pytest"])
    docs_patterns = tuple(summary.JOB_PATTERNS["pytest-docs"])

    effective: dict[Path, set[str]] = {}
    for path in _tracked_test_files():
        paths = set(_frontend_paths_read(path))
        for imported in _transitive_test_imports(path):
            paths |= _frontend_paths_read(imported)
        effective[path] = paths
        patterns = docs_patterns if path.relative_to(_REPO_ROOT).as_posix() in doc_tests else pytest_patterns
        for rel in sorted(paths):
            assert any(PurePosixPath(rel).full_match(p) for p in patterns), (
                f"{path.relative_to(_REPO_ROOT)} reads {rel}, which selects no job in its pipeline"
            )

    union = set().union(*effective.values())
    assert "frontend/src/i18n/en.ts" in union
    assert "frontend/src/lib/api.ts" in union
    assert "frontend/src/components/pg-share-privacy-card.ts" in union
    assert "frontend" not in union
    assert "frontend/src/components/pg-share-privacy-card.ts is missing" not in union


def test_paths_read_by_frontend_tests_select_the_frontend_job() -> None:
    """Repository files read by frontend tests or the panel build outside frontend/ select frontend."""
    _gitlab_ci()
    summary = _changes_summary()
    frontend_patterns = tuple(summary.JOB_PATTERNS["frontend"])
    # Only frontend/**/*.ts (npm test / typecheck) and top-level frontend/*.mjs
    # (build.mjs) run in the frontend CI job. PurePosixPath.full_match's `*` never
    # crosses `/`, so frontend/dev/**/*.mjs (dev/ha/e2e.mjs, dev/serve.mjs,
    # dev/audit.mjs — the local Docker and audit harness, where e2e.mjs's
    # "../../.." repo-root handle normalizes to ".") is deliberately not scanned.
    scanned = [
        _REPO_ROOT / p
        for p in subprocess.run(
            ["git", "ls-files"], cwd=_REPO_ROOT, capture_output=True, text=True, check=True
        ).stdout.splitlines()
        if PurePosixPath(p).full_match("frontend/**/*.ts") or PurePosixPath(p).full_match("frontend/*.mjs")
    ]
    assert scanned, "no frontend test or build files found"

    outside: set[str] = set()
    for path in scanned:
        text = path.read_text(encoding="utf-8")
        rel_dir = path.parent.relative_to(_REPO_ROOT).as_posix()
        for match in re.finditer(r"""["'`](\.\./[^"'`]*)["'`]""", text):
            resolved = posixpath.normpath(posixpath.join(rel_dir, match.group(1)))
            if resolved != "frontend" and not resolved.startswith("frontend/"):
                outside.add(resolved)

    assert outside, "expected frontend tests or build.mjs to read repository files outside frontend/"
    for rel in sorted(outside):
        assert any(PurePosixPath(rel).full_match(p) for p in frontend_patterns), (
            f"{rel} is read by a frontend test/build but selects no frontend job"
        )
    assert "tests/fixtures/panel/golden.json" in outside
    assert "custom_components/powerguesser/panel/powerguesser-panel.js" in outside


def test_every_exported_file_selects_export_and_a_pytest_job() -> None:
    """Every tracked file inside the export ALLOWLIST selects export-dry-run and a pytest job."""
    _gitlab_ci()
    summary = _changes_summary()
    if not _EXPORT_SCRIPT.exists():
        pytest.skip("ci/export_github.sh is not part of the public tree")
    match = re.search(r'^ALLOWLIST="([^"]*)"', _EXPORT_SCRIPT.read_text(encoding="utf-8"), re.M)
    assert match, "ALLOWLIST line not found"
    entries = match.group(1).split()
    includes = [e for e in entries if not e.startswith(":(exclude)")]
    excludes = [e.removeprefix(":(exclude)") for e in entries if e.startswith(":(exclude)")]

    def under(rel: str, entry: str) -> bool:
        return rel == entry or rel.startswith(entry.rstrip("/") + "/")

    checked = 0
    for rel in subprocess.run(
        ["git", "ls-files"], cwd=_REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines():
        if not any(under(rel, e) for e in includes) or any(under(rel, e) for e in excludes):
            continue
        checked += 1
        selected, unknown = summary.classify([rel])
        assert unknown == [], rel
        assert "export-dry-run" in selected, f"exported file {rel} does not select export-dry-run"
        assert {"pytest", "pytest-docs"} & set(selected), (
            f"exported file {rel} selects neither pytest nor pytest-docs"
        )
    assert checked > 0


def _summary_run(
    tmp_path: Path, commits: list[dict[str, str]], env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ci/changes_summary.py in a temporary git repo with one base commit plus `commits`."""
    script = _REPO_ROOT / "ci" / "changes_summary.py"
    if not script.exists():
        pytest.skip("ci/changes_summary.py is not part of the public tree")
    repo = tmp_path / "repo"
    repo.mkdir()
    git_env = dict(os.environ)
    for key in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE"):
        git_env.pop(key, None)
    git_env.update(
        {
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
    )

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=repo, env=git_env, capture_output=True, text=True, check=True
        ).stdout.strip()

    git("init", "-q")
    (repo / "seed.txt").write_text("seed\n", encoding="utf-8")
    git("add", "seed.txt")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")

    head = base
    for files in commits:
        for rel, content in files.items():
            target = repo / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "case")
        head = git("rev-parse", "HEAD")

    run_env = dict(git_env)
    run_env.pop("CI_MERGE_REQUEST_DIFF_BASE_SHA", None)
    run_env.pop("CI_COMMIT_SHA", None)
    run_env["CI_PIPELINE_SOURCE"] = "merge_request_event"
    run_env.update({"CI_MERGE_REQUEST_DIFF_BASE_SHA": base, "CI_COMMIT_SHA": head})
    if env:
        run_env.update(env)
    return subprocess.run(
        [sys.executable, str(script)],
        cwd=repo,
        env=run_env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_summary_cli_names_every_unknown_path(tmp_path: Path) -> None:
    """Every unknown path is named on stderr in sorted order and exits 1."""
    proc = _summary_run(tmp_path, [{"uv.lock": "lock\n", "docsx/a.md": "doc\n"}])
    assert proc.returncode == 1, proc.stdout + proc.stderr
    lines = [line for line in proc.stderr.splitlines() if line.startswith("ERROR: ")]
    assert len(lines) == 2, proc.stderr
    assert lines[0].startswith("ERROR: docsx/a.md matches no known area")
    assert lines[1].startswith("ERROR: uv.lock matches no known area")


def test_summary_cli_planning_only_selects_none(tmp_path: Path) -> None:
    """Planning-only diff selects no job and drops the trailing NUL of git's -z output."""
    proc = _summary_run(tmp_path, [{".planning/STATE.md": "state\n"}])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ".planning/STATE.md -> no job" in proc.stdout
    assert "selected jobs: none" in proc.stdout
    assert "UNKNOWN" not in proc.stdout
    assert "UNKNOWN" not in proc.stderr


def test_summary_cli_empty_diff(tmp_path: Path) -> None:
    """An empty merge-request diff prints 'no changed files' and exits 0."""
    proc = _summary_run(tmp_path, [])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "changes-summary: no changed files; no scoped job selected" in proc.stdout


def test_summary_cli_fails_closed_without_a_base(tmp_path: Path) -> None:
    """An empty CI_MERGE_REQUEST_DIFF_BASE_SHA exits 2 with an ERROR."""
    proc = _summary_run(tmp_path, [], env={"CI_MERGE_REQUEST_DIFF_BASE_SHA": ""})
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "ERROR: CI_MERGE_REQUEST_DIFF_BASE_SHA or CI_COMMIT_SHA is empty" in proc.stderr


@pytest.mark.parametrize("bad_base", ["0" * 40, "--stat"], ids=["forty-zeros", "option-like"])
def test_summary_cli_fails_closed_on_a_bad_base(tmp_path: Path, bad_base: str) -> None:
    """An unknown or option-looking base fails git diff (--end-of-options) and exits 2."""
    proc = _summary_run(tmp_path, [], env={"CI_MERGE_REQUEST_DIFF_BASE_SHA": bad_base})
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert f"ERROR: git diff {bad_base} " in proc.stderr


def test_summary_cli_web_is_not_scoped(tmp_path: Path) -> None:
    """Non-merge-request pipelines print the not-scoped line and exit 0."""
    proc = _summary_run(tmp_path, [], env={"CI_PIPELINE_SOURCE": "web"})
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "changes-summary: web pipeline, not scoped: every job runs as before" in proc.stdout


# --- release gate and exported docs (plan 19-01 Task 3, D-02) --------------------------------


def _gate_section() -> str:
    if not _RELEASING_DOC.exists():
        pytest.skip("docs/releases/RELEASING.md is not part of the public tree")
    text = _RELEASING_DOC.read_text(encoding="utf-8")
    start = text.index("## 1. The D-34 gate")
    end = text.index("## 2. ", start)
    return text[start:end]


def _jobs_check_program(section: str) -> str:
    start_marker = "JOBS_CHECK='\n"
    start = section.index(start_marker) + len(start_marker)
    end = section.index("\n'\n", start)
    return section[start:end]


def test_releasing_gate_checks_the_pytest_and_export_jobs() -> None:
    """JOBS_CHECK refuses a release MR pipeline without all pytest shards and export-dry-run green."""
    section = _gate_section()
    program = _jobs_check_program(section)
    assert "'" not in program, "JOBS_CHECK must use double quotes only (no apostrophes)"
    for needle in ("pipelines/$PIPE_ID/jobs", 'python -c "$JOBS_CHECK"', "pipelines?per_page=100", "MR_SHA"):
        assert needle in section, f"gate lacks {needle}"
    assert sum(1 for line in section.splitlines() if line.strip() == 'if [ -n "$MR" ]; then') == 2

    releasing = _RELEASING_DOC.read_text(encoding="utf-8")
    pre = releasing[releasing.index("## Preconditions") : releasing.index("## Privacy release checklist")]
    bullets = pre.split("\n- ")
    assert any(
        "Settled by the owner" in b and "newest merge on main" in b for b in bullets
    ), "Preconditions lacks the settled release-ordering rule"
    assert not any(
        "PROPOSED" in b or "awaiting owner confirmation" in b for b in bullets
    ), "Preconditions still carries the release-ordering rule as a proposal"

    def shard_jobs(total: int = 6) -> list[dict]:
        return [
            {"id": i, "name": f"pytest {i}/{total}", "status": "success"}
            for i in range(1, total + 1)
        ]

    base = [
        *shard_jobs(6),
        {"id": 10, "name": "export-dry-run", "status": "success"},
        {"id": 11, "name": "pytest-docs", "status": "success"},
        {"id": 12, "name": "changes-summary", "status": "success"},
    ]

    def run(jobs: list[dict]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-c", program],
            input=json.dumps(jobs),
            capture_output=True,
            text=True,
            check=False,
        )

    # (a) all shards + export-dry-run + pytest-docs + changes-summary succeed
    ok = run(base)
    assert ok.returncode == 0, ok.stderr
    assert "export-dry-run succeeded" in ok.stdout

    # (b) export-dry-run absent
    missing_export = run([j for j in base if j["name"] != "export-dry-run"])
    assert missing_export.returncode != 0
    assert "export-dry-run" in missing_export.stderr

    # (c) pytest 3/6 failed
    failed_shard = run(
        [{**j, "status": "failed"} if j["name"] == "pytest 3/6" else j for j in base]
    )
    assert failed_shard.returncode != 0
    assert "pytest 3/6" in failed_shard.stderr

    # (d) no pytest shard (scoped tip MR): points at the settled rule under Preconditions
    no_shard = run([j for j in base if not j["name"].startswith("pytest ")])
    assert no_shard.returncode != 0
    assert "Preconditions" in no_shard.stderr
    assert "settled release-ordering rule" in no_shard.stderr

    # (e) missing pytest 6/6
    missing_shard = run([j for j in base if j["name"] != "pytest 6/6"])
    assert missing_shard.returncode != 0
    assert "pytest 6/6" in missing_shard.stderr

    # (f) older failed attempt of pytest 3/6 (lower id) is superseded by the newer success
    older_failed = run([{"id": 1, "name": "pytest 3/6", "status": "failed"}, *base])
    assert older_failed.returncode == 0, older_failed.stderr

    # (g) newer failed attempt of pytest 3/6 (higher id) decides
    newer_failed = run([*base, {"id": 99, "name": "pytest 3/6", "status": "failed"}])
    assert newer_failed.returncode != 0
    assert "pytest 3/6" in newer_failed.stderr


def test_ci_docs_name_the_scoping_jobs() -> None:
    """Exported docs name changes-summary and pytest-docs without naming the private area module."""
    module_name = Path(_changes_summary().__file__).name
    for rel in ("docs/TESTING.md", "docs/DEVELOPMENT.md"):
        text = (_REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "changes-summary" in text, f"{rel} does not name changes-summary"
        assert "pytest-docs" in text, f"{rel} does not name pytest-docs"
        assert module_name not in text, f"{rel} names the private module {module_name}"


def test_changes_summary_runs_the_leak_scan() -> None:
    """The always-run job runs the shape leak scan, and its MR rule has no changes list."""
    job = _gitlab_ci()["changes-summary"]

    script = job["script"]
    assert "python3 ci/changes_summary.py" in script
    assert "python3 ci/leak_scan.py" in script
    assert script.index("python3 ci/leak_scan.py") > script.index("python3 ci/changes_summary.py")

    mr_rules = [rule for rule in job["rules"] if "merge_request_event" in rule.get("if", "")]
    assert mr_rules, "changes-summary needs a merge-request rule"
    assert all("changes" not in rule for rule in mr_rules)
