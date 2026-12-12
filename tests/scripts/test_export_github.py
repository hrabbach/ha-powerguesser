"""Tests for the GitLab -> GitHub allowlist export and its leak scan (Plan 06-10).

Plan 06-10 T1 (D-23, T-06-24) and the plan's DIST-01 prohibition
``MUST NOT publish planning notes, private hostnames, credentials or the private
git history to the public repository`` carry ``verification: test``, but until now
the only check was a one-shot manual ``sh ci/export_github.sh dry-run``. This file
turns that into a repeatable behavioural test that can fail.

Three things are pinned, each against the real script (never a re-implementation):

* ``dry-run`` on the current HEAD succeeds and its file list excludes the private
  trees (``.planning/``, ``.claude/``, ``.memdb/``, ``.memtrace/``, ``spike-out/``),
  ``.gitlab-ci.yml`` and the export script itself, while the allowlisted
  ``custom_components`` tree is present.
* a planted, token-shaped string in an allowlisted file makes the export refuse
  (non-zero exit) and the matched text never reaches stdout or stderr (T-06-23).
* a planted, mixed-case private hostname and a planted PEM private-key header
  each make the export refuse, and the matched text is never printed.
* ``publish`` runs for real against a local bare repository (git ``url.<base>.insteadOf``
  redirects the GitHub URL to it): a stable tag moves ``main`` and creates the tag; a
  beta tag pushes the tag only and leaves ``main`` where it was; a beta whose clone
  fails stops with an explicit error before any commit or push; the export token and
  its base64 header value never reach stdout or stderr (Plan 12-01 T1).
* the public tree now carries all of ``frontend/`` while a personal-home-path class and
  a bundle class refuse planted examples through the real script, and the ``.map`` path
  class refuses a source-map file anywhere (Plan 12-01 T2, D-04/D-05/D-06).

The planted strings are assembled at run time (``"ghp_" + "A" * 30`` and friends).
That is load-bearing, not stylistic: this test file lives in ``tests/``, which is
inside the allowlist, so a literal token or hostname in the source would itself be
found by the positive-case leak scan and fail this very suite.

``git`` and a POSIX ``sh`` are required. Both are guaranteed in the project's
canonical test environment (WSL AlmaLinux-10 locally, Linux in ``ci/pytest.sh``);
elsewhere the module skips with a reason instead of erroring.

The planted tree is built with git plumbing (a throwaway index via
``GIT_INDEX_FILE``), so no ref, branch or working-tree file is ever touched.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "ci" / "export_github.sh"

_SH = shutil.which("sh")
_GIT = shutil.which("git")

pytestmark = pytest.mark.skipif(
    _SH is None or _GIT is None,
    reason="needs a POSIX sh and git (WSL/Linux test environment)",
)

# Assembled at run time: see the module docstring. A contiguous literal would be
# caught by the positive-case dry-run of this same suite.
_TOKEN = "ghp_" + "A" * 30
_PRIVATE_HOST = "GiTlAb." + "RaBbIt-" + "SyStEmS" + ".CoM"
_PEM_HEADER = "-----BEGIN " + "RSA PRIVATE KEY" + "-----"

# The fake export token the publish tests use. Assembled at run time like the
# strings above: this file ships in the public tree and the scan must not fire.
_EXPORT_TOKEN = "ex" + "port" + "token" + "0" * 12

# The public GitHub handle and URL that are on purpose in the exported tree (the
# tests assert the passing dry run keeps them) — never a leak.
_PUBLIC_HANDLE = "hra" + "bbach"
_PUBLIC_URL = "https://github.com/" + _PUBLIC_HANDLE + "/ha-powerguesser"

# Home-path probes, one per planted form, all assembled at run time (this file is
# exported and scanned). The seven forms: a Windows path with a single backslash,
# with a doubled (JSON/JS-escaped) backslash, and with a forward slash; Unix
# ``/home``; macOS ``/Users``; WSL ``/mnt/c/Users``; MSYS ``/c/Users``.
_HOME_WIN = "C:" + "\\" + "Users" + "\\" + "bob" + "\\" + "x"
_HOME_WIN_ESC = "C:" + "\\\\" + "Users" + "\\\\" + "bob" + "\\\\" + "x"
_HOME_WIN_FWD = "C:" + "/" + "Users" + "/" + "bob" + "/" + "x"
_HOME_UNIX = "/" + "home" + "/" + "alice" + "/x"
_HOME_MAC = "/" + "Users" + "/" + "carol" + "/x"
_HOME_WSL = "/" + "mnt" + "/" + "c" + "/" + "Users" + "/" + "dave" + "/x"
_HOME_MSYS = "/" + "c" + "/" + "Users" + "/" + "erin" + "/x"

_BUNDLE = "custom_components/powerguesser/panel/powerguesser-panel.js"
_BUNDLE_MAP = "custom_components/powerguesser/panel/powerguesser-panel.js.map"

# Samples run with grep -aE against the three bundle patterns read out of the
# script. The first group must be matched by at least one pattern, the second by
# none. Assembled at run time where a probe would otherwise look like a leak.
_BUNDLE_MATCH = [
    "/usr/lib/x",
    "/srv/a/b",
    "/Volumes/d/x",
    "/private/var/x",
    '"/api/x"',
    "// see /app/src/x.ts",
    "file:///usr/src/x",
    "root=/usr/src/x",
    "(/srv/a:1:2)",
    'p = "' + "C:" + "/" + 'x"',
]
_BUNDLE_SPARE = [
    'a.replace(/foo/g,"")',
    "a=/b/i.test(c)",
    "a?b:/^x/",
    "{p:/^x/}",
    "x/y/z",
    "https://lit.dev/docs/x",
    '"http://www.w3.org/2000/svg"',
    "./a/b",
    "../a/b",
    "</div></span>",
]


def _script_copy(tmp_path: Path) -> Path:
    """The script as a LF-only copy, matching ci/pytest.sh's CR-stripping precedent."""
    dest = tmp_path / "export_github.sh"
    dest.write_bytes(_SCRIPT.read_bytes().replace(b"\r\n", b"\n"))
    return dest


def _env_with(export_ref: str | None) -> dict[str, str]:
    env = dict(os.environ)
    # Never let a leftover index from a caller leak into the script's own git calls.
    env.pop("GIT_INDEX_FILE", None)
    if export_ref is not None:
        env["EXPORT_REF"] = export_ref
    return env


def _dry_run(tmp_path: Path, export_ref: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run `sh ci/export_github.sh dry-run <dest>` and return the finished process."""
    script = _script_copy(tmp_path)
    dest = tmp_path / "out"
    return subprocess.run(
        [_SH, str(script), "dry-run", str(dest)],
        cwd=str(_REPO_ROOT),
        env=_env_with(export_ref),
        capture_output=True,
        text=True,
        check=False,
    )


def _tree_with(tmp_path: Path, rel_path: str, content: str, base: str = "HEAD") -> str:
    """A tree object equal to ``base`` plus one planted file, built with a throwaway index.

    ``base`` defaults to HEAD; passing a tree returned by an earlier call chains a
    second planted file onto the first without touching a ref or the working tree.
    """
    index = tmp_path / "index"
    env = dict(os.environ)
    env["GIT_INDEX_FILE"] = str(index)

    read_tree = subprocess.run(
        [_GIT, "read-tree", base],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert read_tree.returncode == 0, read_tree.stderr

    blob = subprocess.run(
        [_GIT, "hash-object", "-w", "--stdin"],
        cwd=str(_REPO_ROOT),
        env=env,
        input=content,
        capture_output=True,
        text=True,
        check=False,
    )
    assert blob.returncode == 0, blob.stderr

    update = subprocess.run(
        [
            _GIT,
            "update-index",
            "--add",
            "--cacheinfo",
            f"100644,{blob.stdout.strip()},{rel_path}",
        ],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert update.returncode == 0, update.stderr

    write = subprocess.run(
        [_GIT, "write-tree"],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert write.returncode == 0, write.stderr
    return write.stdout.strip()


def test_dry_run_succeeds_and_keeps_private_trees_out(tmp_path: Path) -> None:
    """HEAD exports green, and the built tree holds the allowlist but no private tree."""
    proc = _dry_run(tmp_path)
    assert proc.returncode == 0, proc.stderr

    listed = [line for line in proc.stdout.splitlines() if line]
    assert listed, "dry-run printed no file list"

    for path in listed:
        for forbidden in (".planning", ".claude", ".memdb", ".memtrace", "spike-out"):
            assert not path.startswith(f"{forbidden}/"), f"{forbidden} leaked into {path}"
        # Phase 17: the receiver (its own deployment tree) never rides the public export.
        assert not path.startswith("receiver/"), f"receiver/ leaked into {path}"
    allowlist_line = next(
        line for line in _SCRIPT.read_text(encoding="utf-8").splitlines()
        if line.startswith("ALLOWLIST=")
    )
    assert "receiver" not in allowlist_line
    assert ".gitlab-ci.yml" not in listed
    assert "ci/export_github.sh" not in listed
    assert "ci/release_check.sh" in listed
    assert "custom_components/powerguesser/manifest.json" in listed


def test_dry_run_lists_the_privacy_documents(tmp_path: Path) -> None:
    """Phase 17 (SHARE-05): both privacy documents ride the public export.

    The panel's privacy card links to them on the public repository, so a donor must
    be able to open them there. ``docs/`` is exported wholesale; only the internal
    release runbook is excluded, so the checklist that names the owner's private
    files stays private.
    """
    proc = _dry_run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    listed = [line for line in proc.stdout.splitlines() if line]
    assert "docs/PRIVACY.md" in listed
    assert "docs/PRIVACY.de.md" in listed
    assert "docs/releases/RELEASING.md" not in listed


def test_planted_token_makes_the_export_refuse_without_printing_it(tmp_path: Path) -> None:
    """A token-shaped string in an allowlisted file stops the export (T-06-23)."""
    tree = _tree_with(tmp_path, "tests/leak_probe.txt", f"token = {_TOKEN}\n")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert "token shape" in proc.stderr
    assert "tests/leak_probe.txt" in proc.stderr
    assert _TOKEN not in proc.stdout
    assert _TOKEN not in proc.stderr


def test_planted_mixed_case_private_host_makes_the_export_refuse(tmp_path: Path) -> None:
    """The private-domain scan is case-insensitive and never echoes the match."""
    tree = _tree_with(tmp_path, "tests/host_probe.txt", f"host: {_PRIVATE_HOST}\n")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert "private host domain" in proc.stderr
    assert "tests/host_probe.txt" in proc.stderr
    assert _PRIVATE_HOST not in proc.stdout
    assert _PRIVATE_HOST.lower() not in (proc.stdout + proc.stderr).lower()


def test_planted_private_key_header_makes_the_export_refuse(tmp_path: Path) -> None:
    """A PEM private-key header in an allowlisted file stops the export."""
    tree = _tree_with(tmp_path, "tests/key_probe.txt", f"{_PEM_HEADER}\n")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert "private key header" in proc.stderr
    assert "tests/key_probe.txt" in proc.stderr
    assert _PEM_HEADER not in proc.stdout
    assert _PEM_HEADER not in proc.stderr


# --- the two exempt strings of the private-domain scan (Phase 17, OQ-7) -----
#
# The collection host and the controller mailbox are the only two strings that may
# appear in the public tree, exactly and only when not embedded in a longer host or
# address token. Every spelling here is assembled at run time, like the planted
# strings above: this file ships in the public tree and is itself scanned, so a
# contiguous non-exempt spelling in its source would fail the HEAD dry run (and the
# export-dry-run CI job) on every commit after it is committed.

_DOM = "rabbit-" + "systems" + ".com"
_COLLECT = "collect." + "powerguesser." + _DOM
_MAIL = "info" + "@" + _DOM

_PROBE_DIR = "tests/exempt_probe"


def _plant(tmp_path: Path, cases: list[tuple[str, str]]) -> str:
    """A tree equal to HEAD plus one planted file per ``(name, line)`` case."""
    tree = "HEAD"
    for name, line in cases:
        tree = _tree_with(tmp_path, f"{_PROBE_DIR}/{name}.txt", line + "\n", base=tree)
    return tree


def _flagged(proc: subprocess.CompletedProcess[str]) -> set[str]:
    """The planted probe names the scan reported as a private host domain."""
    prefix = "ERROR: leak scan: private host domain in "
    return {
        line[len(prefix) :]
        for line in proc.stderr.splitlines()
        if line.startswith(prefix)
    }


def _assert_all_pass(tmp_path: Path, cases: list[tuple[str, str]]) -> None:
    proc = _dry_run(tmp_path, export_ref=_plant(tmp_path, cases))
    assert proc.returncode == 0, proc.stderr
    assert _flagged(proc) == set()
    listed = proc.stdout.splitlines()
    for name, _line in cases:
        assert f"{_PROBE_DIR}/{name}.txt" in listed


def _assert_all_refuse(tmp_path: Path, cases: list[tuple[str, str]]) -> None:
    proc = _dry_run(tmp_path, export_ref=_plant(tmp_path, cases))
    assert proc.returncode != 0
    assert "private host domain" in proc.stderr
    assert _flagged(proc) == {f"{_PROBE_DIR}/{name}.txt" for name, _line in cases}
    # The matched text is never printed, in any case.
    for stream in (proc.stdout, proc.stderr):
        assert _DOM not in stream.lower()


def test_exempt_strings_alone_pass(tmp_path: Path) -> None:
    """The collect host and the controller mailbox each export green, alone and in prose."""
    _assert_all_pass(
        tmp_path,
        [
            ("collect_only", _COLLECT),
            ("mail_only", _MAIL),
            ("both", f"{_COLLECT} and {_MAIL}"),
            ("url", f"POST https://{_COLLECT}/v1/bundles"),
            ("backtick", f"`{_MAIL}` or `{_COLLECT}`"),
            ("paren", f"({_MAIL}) and ({_COLLECT})"),
        ],
    )


def test_exempt_strings_with_sentence_punctuation_pass(tmp_path: Path) -> None:
    """Sentence-final, quoted and parenthesised mentions pass (OQ-7 amendment)."""
    _assert_all_pass(
        tmp_path,
        [
            ("end_period", f"Write to {_MAIL}."),
            ("period_then_text", f"Write to {_MAIL}. Then wait"),
            ("paren", f"({_MAIL})"),
            ("paren_period", f"({_MAIL}.)"),
            ("quoted_period", f'He wrote "{_MAIL}." and left'),
            ("comma", f"{_MAIL}, quoting"),
            ("semicolon", f"{_MAIL}; or"),
            ("collect_colon", f"host {_COLLECT}: done"),
            ("collect_period", f"at {_COLLECT}."),
            ("ellipsis", f"{_MAIL}.."),
        ],
    )


def test_adjacent_exempt_strings_pass(tmp_path: Path) -> None:
    """Two exempt strings separated by a single delimiter both pass."""
    _assert_all_pass(
        tmp_path,
        [
            ("comma", f"{_MAIL},{_COLLECT}"),
            ("slash", f"({_COLLECT}/{_MAIL})"),
            ("space", f"{_COLLECT} {_MAIL}"),
            ("three", f"{_MAIL},{_COLLECT},{_MAIL}"),
        ],
    )


def test_other_private_occurrences_still_refuse(tmp_path: Path) -> None:
    """Every other spelling of the private domain still stops the export."""
    _assert_all_refuse(
        tmp_path,
        [
            ("llmproxy", "llmproxy." + _DOM),
            ("bare", "host " + _DOM),
            ("privacy_mail", "privacy@" + _DOM),
            ("prefixed_mail", "x" + _MAIL),
            ("mail_longer_host", _MAIL + ".example"),
            ("mail_dot_x_eol", "Write to " + _MAIL + ".x"),
            ("collect_longer_host", _COLLECT + ".evil"),
            ("collect_subdomain", "sub." + _COLLECT),
            ("collect_mixed_case", "COLLECT.PowerGuesser." + _DOM),
            ("mail_upper", "INFO@" + _DOM),
            ("mail_trailing_hyphen", _MAIL + "-x"),
            ("mail_trailing_underscore_dot", _MAIL + "._x"),
        ],
    )


def test_mixed_line_still_refuses(tmp_path: Path) -> None:
    """One line holding both exempt strings and a private host refuses."""
    _assert_all_refuse(
        tmp_path,
        [("mixed", f"{_MAIL} {_COLLECT} llmproxy.{_DOM}")],
    )


# --- publish (stable vs beta) against a local bare repository --------------
#
# git's `url.<base>.insteadOf` config redirects the script's hard-coded
# https://github.com/<repo>.git to a local bare repository, so `publish` runs for
# real (clone, replace, commit, push, tag) with no network and no credential.


def _seed_bare_repo(tmp_path: Path) -> tuple[Path, str]:
    """A bare repository with one commit on main; returns (path, main sha)."""
    bare = tmp_path / "remote.git"
    subprocess.run(
        [_GIT, "init", "-q", "--bare", "-b", "main", str(bare)],
        check=True,
        capture_output=True,
    )
    seed = tmp_path / "seed"
    subprocess.run([_GIT, "init", "-q", "-b", "main", str(seed)], check=True, capture_output=True)
    (seed / "SEED").write_text("seed\n", encoding="utf-8")
    subprocess.run([_GIT, "-C", str(seed), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        [
            _GIT, "-C", str(seed),
            "-c", "user.name=seed", "-c", "user.email=seed@example.com",
            "commit", "-q", "-m", "seed",
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [_GIT, "-C", str(seed), "push", "-q", str(bare), "main:main"],
        check=True,
        capture_output=True,
    )
    sha = subprocess.run(
        [_GIT, "-C", str(bare), "rev-parse", "refs/heads/main"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return bare, sha


def _tree_for_tag(tmp_path: Path, tag: str) -> str:
    """A tree whose manifest.version, docs/releases/<tag>.md and README What-is-new
    heading all match the tag (the release gate checks each)."""
    manifest_path = _REPO_ROOT / "custom_components" / "powerguesser" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["version"] = tag
    tree = _tree_with(
        tmp_path,
        "custom_components/powerguesser/manifest.json",
        json.dumps(manifest, indent=2) + "\n",
    )
    tree = _tree_with(tmp_path, f"docs/releases/{tag}.md", f"# PowerGuesser {tag}\n", base=tree)
    readme = (_REPO_ROOT / "README.md").read_text(encoding="utf-8")
    readme = re.sub(
        r"(?m)^## What is new.*$",
        "## What is new in " + re.sub(r"b[0-9]+$", "", tag),
        readme,
    )
    return _tree_with(tmp_path, "README.md", readme, base=tree)


def _publish(
    tmp_path: Path, export_ref: str, tag: str, redirect_to: Path
) -> subprocess.CompletedProcess[str]:
    """Run `sh ci/export_github.sh publish` with the GitHub URL redirected locally."""
    script = _script_copy(tmp_path)
    env = _env_with(export_ref)
    env["CI_COMMIT_TAG"] = tag
    env["CI_COMMIT_SHORT_SHA"] = "abc1234"
    env["GITHUB_REPO"] = "own/repo"
    env["GITHUB_EXPORT_TOKEN"] = _EXPORT_TOKEN
    env["GIT_CONFIG_COUNT"] = "1"
    env["GIT_CONFIG_KEY_0"] = f"url.file://{redirect_to}.insteadOf"
    env["GIT_CONFIG_VALUE_0"] = "https://github.com/own/repo.git"
    return subprocess.run(
        [_SH, str(script), "publish"],
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _bare_ref(bare: Path, rev: str) -> str | None:
    """`rev` in the bare repository, or None when it does not resolve."""
    proc = subprocess.run(
        [_GIT, "-C", str(bare), "rev-parse", "--verify", rev],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else None


def _bare_tags(bare: Path) -> list[str]:
    proc = subprocess.run(
        [_GIT, "-C", str(bare), "tag", "--list"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [tag for tag in proc.stdout.splitlines() if tag]


def _release_check_in_tag(tmp_path: Path, bare: Path, tag: str) -> subprocess.CompletedProcess[str]:
    """Clone the push, check out the tag, and run the real release gate there."""
    clone = tmp_path / "verify-clone"
    subprocess.run([_GIT, "clone", "-q", str(bare), str(clone)], check=True, capture_output=True)
    subprocess.run([_GIT, "-C", str(clone), "checkout", "-q", tag], check=True, capture_output=True)
    script = clone / "ci" / "release_check.sh"
    assert script.is_file(), "release_check.sh is missing from the exported tree"
    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    return subprocess.run(
        [_SH, str(script), tag],
        cwd=str(clone),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _assert_token_never_printed(proc: subprocess.CompletedProcess[str]) -> None:
    header = base64.b64encode(f"x-access-token:{_EXPORT_TOKEN}".encode()).decode()
    combined = proc.stdout + proc.stderr
    assert _EXPORT_TOKEN not in combined
    assert header not in combined


def test_stable_publish_moves_main_and_creates_the_tag(tmp_path: Path) -> None:
    """A stable tag replaces the tree on main and creates the tag (the old behaviour)."""
    bare, seed_sha = _seed_bare_repo(tmp_path)
    tree = _tree_for_tag(tmp_path, "9.9.9")
    proc = _publish(tmp_path, tree, "9.9.9", bare)

    assert proc.returncode == 0, proc.stderr
    assert _bare_tags(bare) == ["9.9.9"]
    main = _bare_ref(bare, "refs/heads/main")
    assert main == _bare_ref(bare, "9.9.9^{commit}")
    assert main != seed_sha
    _assert_token_never_printed(proc)


def test_beta_publish_pushes_only_the_tag(tmp_path: Path) -> None:
    """A beta pushes the tag only, leaves main untouched, and passes the gate in its tree."""
    bare, seed_sha = _seed_bare_repo(tmp_path)
    tree = _tree_for_tag(tmp_path, "9.9.9b1")
    proc = _publish(tmp_path, tree, "9.9.9b1", bare)

    assert proc.returncode == 0, proc.stderr
    assert _bare_ref(bare, "refs/heads/main") == seed_sha, "beta moved public main"
    assert _bare_tags(bare) == ["9.9.9b1"]

    bundle = subprocess.run(
        [
            _GIT, "-C", str(bare), "cat-file", "-s",
            "9.9.9b1:custom_components/powerguesser/panel/powerguesser-panel.js",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bundle.returncode == 0, bundle.stderr
    assert int(bundle.stdout.strip()) > 0

    gate = _release_check_in_tag(tmp_path, bare, "9.9.9b1")
    assert gate.returncode == 0, gate.stderr
    _assert_token_never_printed(proc)


def test_beta_publish_with_a_failed_clone_stops_with_an_error(tmp_path: Path) -> None:
    """A beta whose clone failed stops before any commit, tag or push."""
    missing = tmp_path / "does-not-exist.git"
    tree = _tree_for_tag(tmp_path, "9.9.9b1")
    proc = _publish(tmp_path, tree, "9.9.9b1", missing)

    assert proc.returncode != 0
    assert "cloning own/repo failed" in proc.stderr
    assert "a beta needs the existing public main branch" in proc.stderr
    assert not missing.exists()


def test_publish_passes_the_token_via_env_not_argv(tmp_path: Path) -> None:
    """WR-04: the publish credential travels in git's GIT_CONFIG_* environment
    config, never in `git -c` argv (which `ps` / /proc/<pid>/cmdline expose)."""
    text = _script_text(tmp_path)
    assert '-c "http.extraHeader=' not in text
    assert "http.extraHeader=$pb_header" not in text
    assert "GIT_CONFIG_KEY_" in text
    assert "GIT_CONFIG_VALUE_" in text
    assert "http.extraHeader" in text


def test_stable_publish_is_idempotent_on_rerun(tmp_path: Path) -> None:
    """A second stable publish of the same tag succeeds and changes nothing (WR-06)."""
    bare, _ = _seed_bare_repo(tmp_path)
    tree = _tree_for_tag(tmp_path, "9.9.9")
    first = _publish(tmp_path, tree, "9.9.9", bare)
    assert first.returncode == 0, first.stderr
    main_after_first = _bare_ref(bare, "refs/heads/main")
    tag_after_first = _bare_ref(bare, "refs/tags/9.9.9^{commit}")

    second = _publish(tmp_path, tree, "9.9.9", bare)

    assert second.returncode == 0, second.stderr
    assert _bare_tags(bare) == ["9.9.9"]
    assert _bare_ref(bare, "refs/heads/main") == main_after_first
    assert _bare_ref(bare, "refs/tags/9.9.9^{commit}") == tag_after_first


def test_stable_publish_recovers_after_a_lost_tag_push(tmp_path: Path) -> None:
    """The partial failure WR-06 fixes: main moved but the tag push was lost. The
    retry must not fail on "nothing to commit" and must recreate the tag on the
    already-exported main."""
    bare, _ = _seed_bare_repo(tmp_path)
    tree = _tree_for_tag(tmp_path, "9.9.9")
    assert _publish(tmp_path, tree, "9.9.9", bare).returncode == 0
    main_after_first = _bare_ref(bare, "refs/heads/main")
    # Simulate the tag push never landing.
    subprocess.run(
        [_GIT, "-C", str(bare), "tag", "-d", "9.9.9"], check=True, capture_output=True
    )

    retry = _publish(tmp_path, tree, "9.9.9", bare)

    assert retry.returncode == 0, retry.stderr
    assert _bare_tags(bare) == ["9.9.9"]
    assert _bare_ref(bare, "refs/heads/main") == main_after_first
    assert _bare_ref(bare, "refs/tags/9.9.9^{commit}") == main_after_first


def test_beta_publish_is_idempotent_on_rerun(tmp_path: Path) -> None:
    """A second beta publish succeeds, leaves main untouched, and does not move
    the already-published tag (WR-06)."""
    bare, seed_sha = _seed_bare_repo(tmp_path)
    tree = _tree_for_tag(tmp_path, "9.9.9b1")
    assert _publish(tmp_path, tree, "9.9.9b1", bare).returncode == 0
    tag_after_first = _bare_ref(bare, "refs/tags/9.9.9b1^{commit}")

    second = _publish(tmp_path, tree, "9.9.9b1", bare)

    assert second.returncode == 0, second.stderr
    assert _bare_ref(bare, "refs/heads/main") == seed_sha
    assert _bare_tags(bare) == ["9.9.9b1"]
    assert _bare_ref(bare, "refs/tags/9.9.9b1^{commit}") == tag_after_first


# --- the exported frontend and the new leak-scan classes (D-04, D-05, D-06) ---


def _tree_without(tmp_path: Path, rel_path: str) -> str:
    """A tree object equal to HEAD minus one tracked file, via a throwaway index."""
    index = tmp_path / "index"
    env = dict(os.environ)
    env["GIT_INDEX_FILE"] = str(index)
    for argv in (
        ["read-tree", "HEAD"],
        ["update-index", "--force-remove", rel_path],
        ["write-tree"],
    ):
        proc = subprocess.run(
            [_GIT, *argv], cwd=str(_REPO_ROOT), env=env, capture_output=True, text=True, check=False
        )
        assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def _script_text(tmp_path: Path) -> str:
    return _script_copy(tmp_path).read_text(encoding="utf-8")


def _script_constant(text: str, name: str) -> str:
    """The value of a sh assignment ``name=...`` in the script, unescaped by sh."""
    match = re.search(rf"^{name}=(.*)$", text, re.MULTILINE)
    assert match is not None, f"{name} is not defined in the script"
    proc = subprocess.run(
        [_SH, "-c", "printf %s " + match.group(1)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def _sample_hits(pattern: str, sample: str) -> bool:
    proc = subprocess.run(
        [_SH, "-c", 'grep -qaE -e "$1"', "sh", pattern],
        input=sample + "\n",
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def test_dry_run_carries_the_frontend(tmp_path: Path) -> None:
    """HEAD exports green and now lists the frontend source, tests and dev harness."""
    proc = _dry_run(tmp_path)
    assert proc.returncode == 0, proc.stderr
    listed = {line for line in proc.stdout.splitlines() if line}

    for wanted in (
        "frontend/package.json",
        "frontend/package-lock.json",
        "frontend/src/panel.ts",
        "frontend/dev/audit.ts",
        "frontend/test/audit.test.ts",
        _BUNDLE,
    ):
        assert wanted in listed, f"{wanted} is missing from the export"

    assert not any(p.startswith("frontend/node_modules/") for p in listed)
    assert not any(p.startswith("frontend/dev/ha/config/") for p in listed)
    assert not any(p.endswith(".map") for p in listed)


def test_dry_run_keeps_the_public_handle(tmp_path: Path) -> None:
    """The exported manifest still carries the public GitHub handle and URL."""
    proc = _dry_run(tmp_path)
    assert proc.returncode == 0, proc.stderr

    manifest = json.loads(
        (tmp_path / "out" / "custom_components" / "powerguesser" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    assert manifest["codeowners"] == ["@" + _PUBLIC_HANDLE]
    assert manifest["documentation"] == _PUBLIC_URL


def test_planted_home_paths_make_the_export_refuse(tmp_path: Path) -> None:
    """Each of the seven home-path forms is reported, and no probe text is printed."""
    forms = {
        "tests/probe_win.txt": _HOME_WIN,
        "tests/probe_win_esc.txt": _HOME_WIN_ESC,
        "tests/probe_win_fwd.txt": _HOME_WIN_FWD,
        "tests/probe_unix.txt": _HOME_UNIX,
        "tests/probe_mac.txt": _HOME_MAC,
        "tests/probe_wsl.txt": _HOME_WSL,
        "tests/probe_msys.txt": _HOME_MSYS,
    }
    tree = "HEAD"
    for rel_path, value in forms.items():
        tree = _tree_with(tmp_path, rel_path, f"probe = {value}\n", base=tree)

    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert "personal home path" in proc.stderr
    for rel_path in forms:
        assert rel_path in proc.stderr, f"{rel_path} was not reported"
    both = proc.stdout + proc.stderr
    for value in forms.values():
        assert value not in both, "a planted home path reached the output"


def test_missing_bundle_makes_the_export_refuse(tmp_path: Path) -> None:
    """A tree without the committed panel bundle stops the export."""
    tree = _tree_without(tmp_path, _BUNDLE)
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert "panel bundle missing or empty" in proc.stderr
    assert _BUNDLE in proc.stderr


def test_empty_bundle_makes_the_export_refuse(tmp_path: Path) -> None:
    """A present but empty bundle stops the export."""
    tree = _tree_with(tmp_path, _BUNDLE, "")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert "panel bundle missing or empty" in proc.stderr
    assert _BUNDLE in proc.stderr


def test_bundle_and_map_findings_make_the_export_refuse(tmp_path: Path) -> None:
    """A source-map reference, a drive-letter path and any .map file each refuse once."""
    bundle = "const p = " + '"' + "C:" + "\\" + 'x";\n//# sourceMappingURL=x.map\n'
    tree = _tree_with(tmp_path, _BUNDLE, bundle)
    tree = _tree_with(tmp_path, "custom_components/powerguesser/panel/x.js.map", "x\n", base=tree)
    tree = _tree_with(tmp_path, "frontend/deps.map", "x\n", base=tree)

    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert f"ERROR: leak scan: source map reference in {_BUNDLE}" in proc.stderr
    assert "absolute path in bundle" in proc.stderr
    assert "custom_components/powerguesser/panel/x.js.map" in proc.stderr
    assert "frontend/deps.map" in proc.stderr
    both = proc.stdout + proc.stderr
    assert str(tmp_path) not in both, "a host temporary path reached the output"


def test_bundle_general_path_pattern_is_wired(tmp_path: Path) -> None:
    """A bundle holding only a comment path under /app refuses via the general rule."""
    tree = _tree_with(tmp_path, _BUNDLE, "// see " + "/" + "app" + "/src/x.ts\n")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert f"ERROR: leak scan: absolute path in bundle in {_BUNDLE}" in proc.stderr


def test_bundle_root_pattern_is_wired(tmp_path: Path) -> None:
    """A bundle holding only `root=` then a path under /usr refuses via the root rule."""
    tree = _tree_with(tmp_path, _BUNDLE, "root=" + "/" + "usr" + "/src/x\n")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0
    assert f"ERROR: leak scan: absolute path in bundle in {_BUNDLE}" in proc.stderr


def _scan_grep_function(tmp_path: Path) -> Path:
    """The real `scan_grep` function, lifted out of the script, as a sourceable file."""
    text = _script_text(tmp_path)
    start = text.index("scan_grep() {")
    end = text.index("\n}\n", start) + len("\n}\n")
    dest = tmp_path / "scan_grep.sh"
    dest.write_text(text[start:end], encoding="utf-8")
    return dest


def test_scan_grep_fails_closed_on_a_grep_error(tmp_path: Path) -> None:
    """WR-05: a grep error (exit >= 2) is a scan failure, not a clean pass. An
    unreadable directory makes grep exit 2; the function must refuse, not pass."""
    if not hasattr(os, "geteuid") or os.geteuid() == 0:
        pytest.skip("a permission-based grep error needs a non-root POSIX user")

    funcs = _scan_grep_function(tmp_path)
    tree = tmp_path / "tree"
    locked = tree / "locked"
    locked.mkdir(parents=True)
    (locked / "f.txt").write_text("hello\n", encoding="utf-8")
    locked.chmod(0o000)
    try:
        proc = subprocess.run(
            [
                _SH,
                "-c",
                '. "$1"\nscan_grep "$2" "test class" "-E" "needle"\n',
                "sh",
                str(funcs),
                str(tree),
            ],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        locked.chmod(0o755)

    assert proc.returncode != 0
    assert "grep failed" in proc.stderr
    assert "test class" in proc.stderr


def test_bundle_patterns_match_and_spare_the_samples(tmp_path: Path) -> None:
    """The three bundle patterns, read from the script, hit the samples listed."""
    text = _script_text(tmp_path)
    patterns = [
        _script_constant(text, name)
        for name in ("BUNDLE_DRIVE_PATTERN", "BUNDLE_PATH_PATTERN", "BUNDLE_ROOT_PATTERN")
    ]
    for sample in _BUNDLE_MATCH:
        assert any(_sample_hits(p, sample) for p in patterns), f"no pattern matched {sample!r}"
    for sample in _BUNDLE_SPARE:
        assert not any(_sample_hits(p, sample) for p in patterns), f"a pattern matched {sample!r}"


