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
* ``AwesomeVersion`` orders ``0.3.1 < 0.4.0b1 < 0.4.0b2 < 0.4.0`` — the Marketplace's
  own comparison.

The scripts and the workflow step are run as they are, so a rewrite of any of them
must keep this file green.

``bash``, ``sh``, ``git`` and ``python3`` are required. All are guaranteed in the
project's canonical test environment (WSL AlmaLinux-10 locally, Linux in
``ci/pytest.sh``); elsewhere the module skips with a reason instead of erroring.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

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
        assert len(patterns) == 3, patterns
        assert len(set(patterns)) == 1, patterns
        assert patterns[0] == _TAG_RE, patterns[0]
        for tag in _ACCEPTED:
            assert re.fullmatch(patterns[0], tag), f"GitLab rule rejects {tag}"
        for tag in _REJECTED:
            assert not re.fullmatch(patterns[0], tag), f"GitLab rule accepts {tag}"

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
) -> subprocess.CompletedProcess[str]:
    """Run the real ci/release_check.sh on an extracted tree with a shaped gate input."""
    tree = tmp_path / "gate-tree"
    _archive_tree(tree)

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

