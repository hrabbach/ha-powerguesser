"""Tests for ci/leak_scan.py, the shape scan for real recorded data (plan 25-04).

The scan is private (``ci/`` is not in ``ci/export_github.sh``'s allowlist) but
this test file ships in the public tree, so it skips when the script is absent,
the same way ``tests/scripts/test_release_ci.py`` guards the private CI files.

Two things are pinned, each against the real script (never a re-implementation):

* a planted, entity-id-shaped string in a tracked file makes the repository scan
  refuse (exit 1) and the matched text never reaches stdout or stderr;
* the same planted string makes ``ci/export_github.sh dry-run`` refuse the
  export tree with class and path, and never prints it.

The planted strings are assembled at run time (``"sensor." + "..."``). That is
load-bearing, not stylistic: this file lives in ``tests/``, which is inside the
allowlist, so a contiguous literal token in the source would itself be found by
the scan and fail this very suite.
"""

from __future__ import annotations

import fnmatch
import gzip
import json
import os
from collections.abc import Sequence
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "ci" / "leak_scan.py"

_GIT = shutil.which("git")
_SH = shutil.which("sh")
_GITLAB_CI = _REPO_ROOT / ".gitlab-ci.yml"

pytestmark = [
    pytest.mark.skipif(
        _GIT is None,
        reason="needs git (the scan walks the repository's tracked files)",
    ),
    pytest.mark.skipif(
        not (_REPO_ROOT / "ci" / "leak_check_local.py").exists(),
        reason="ci/leak_check_local.py is maintainer-only (absent on the public tree)",
    ),
]


# --- run-time assembled planted strings ------------------------------------


def _entity(obj: str) -> str:
    """An entity id assembled at run time, so no literal token sits in the source."""
    return "sensor" + "." + obj


# The unlisted ids the planted cases introduce, one per spelling.
_UNLISTED_DQ = _entity("pgplanted_dq1")
_UNLISTED_BT = _entity("pgplanted_bt2")
_UNLISTED_YAML = _entity("pgplanted_yaml3")
_UNLISTED_SLASH = _entity("pgplanted_slash4")
_UNLISTED_SENT = _entity("pgplanted_sentence5")

# A token that is on the invented list: the scan must not report it.
_LISTED = _entity("solar_power")

_ERROR_PREFIX = "ERROR: leak scan: "
_ID_CLASS = "unlisted entity ID"


def _planted_body() -> str:
    """One line per spelling the rule must find, plus one it must not."""
    return (
        f'doubled = "{_UNLISTED_DQ}"\n'
        f"inline = `{_UNLISTED_BT}`\n"
        f"entity: {_UNLISTED_YAML}\n"
        f"url = https://example.test/{_UNLISTED_SLASH}/path\n"
        f"The load is {_UNLISTED_SENT}.\n"
        f"listed = {_LISTED}\n"
    )


def _spared_body() -> str:
    """File names, method calls and a listed token: none may be reported.

    Assembled so the source holds no contiguous token either.
    """
    module = "pkg/" + "sensor" + ".py"
    module_two = "switch" + ".py"
    call_lock = "lock" + "." + "acquire(handle)"
    call_script = "script" + "." + "read_bytes(path)"
    return f"{module} and {module_two} are modules\n{call_lock}\n{call_script}\n{_LISTED}\n"


# --- helpers ---------------------------------------------------------------


def _scan(
    cwd: Path,
    *args: str,
    env: dict[str, str] | None = None,
    remove: Sequence[str] = (),
    script: Path | None = None,
):
    """Run the scan (real script by default) with ``cwd``; return the process.

    ``env`` adds or overrides variables. ``remove`` drops them from the inherited
    environment first, so a case that must behave the same whatever the ambient
    environment sets (the ``CI`` variable on the GitLab runner) can strip it,
    instead of depending on it being absent.
    """
    environment = dict(os.environ)
    environment.pop("GIT_INDEX_FILE", None)
    for name in remove:
        environment.pop(name, None)
    if env:
        environment.update(env)
    target = _SCRIPT if script is None else script
    return subprocess.run(
        [sys.executable, str(target), *args],
        cwd=str(cwd),
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def _git_repo(tmp_path: Path, files: dict[str, str | bytes]) -> Path:
    """A throwaway git repository with ``files`` staged (git ls-files sees them)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run([_GIT, "init", "-q", str(repo)], check=True, capture_output=True)
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    subprocess.run([_GIT, "-C", str(repo), "add", "-A"], check=True, capture_output=True)
    return repo


def _tree(tmp_path: Path, files: dict[str, str | bytes], name: str = "tree") -> Path:
    """A plain directory tree, as ``ci/leak_scan.py --tree`` walks it."""
    root = tmp_path / name
    root.mkdir()
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
    return root


def _script_copy(tmp_path: Path) -> Path:
    """The script alone in a directory with no lists, as LF bytes."""
    dest = tmp_path / "leak_scan.py"
    dest.write_bytes(_SCRIPT.read_bytes().replace(b"\r\n", b"\n"))
    return dest


# --- the repository scan ---------------------------------------------------


def test_planted_entity_id_makes_the_repo_scan_refuse(tmp_path: Path) -> None:
    """Every spelling is found, the class and path are printed, the id is not."""
    repo = _git_repo(tmp_path, {"notes.txt": _planted_body()})
    proc = _scan(repo)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_ERROR_PREFIX}{_ID_CLASS} in notes.txt" in proc.stderr
    assert proc.stderr.count(_ERROR_PREFIX) == 1, proc.stderr
    combined = proc.stdout + proc.stderr
    for token in (_UNLISTED_DQ, _UNLISTED_BT, _UNLISTED_YAML, _UNLISTED_SLASH, _UNLISTED_SENT):
        assert token not in combined, f"the scan printed {token!r}"


def test_file_names_calls_and_listed_tokens_are_not_reported(tmp_path: Path) -> None:
    """A module name with a suffix, method calls and a listed token pass."""
    repo = _git_repo(tmp_path, {"notes.txt": _spared_body()})
    proc = _scan(repo)

    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert _ERROR_PREFIX not in proc.stderr


def test_current_tracked_tree_passes(tmp_path: Path) -> None:
    """The committed tree carries no unlisted entity id (after the D-18 change)."""
    proc = _scan(_REPO_ROOT)

    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize(
    "obj",
    ["t" + "v", "o" + "ven", "dr" + "yer"],
    ids=["two_letters", "four_letters", "five_letters"],
)
def test_an_unlisted_short_entity_id_is_reported(tmp_path: Path, obj: str) -> None:
    """A short object id with no separator is still a whole entity id.

    An integration builds such an id from a label of one short word, so no
    length floor may skip it: the curated list is the allow-list, and a token
    that is not on it is reported whatever its shape.
    """
    planted = _entity(obj)
    repo = _git_repo(tmp_path, {"notes.txt": f"the source is {planted} today\n"})
    proc = _scan(repo)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_ERROR_PREFIX}{_ID_CLASS} in notes.txt" in proc.stderr
    assert planted not in (proc.stdout + proc.stderr)


def test_missing_invented_list_is_an_error(tmp_path: Path) -> None:
    """A script with no list beside it fails closed (exit 2), never a silent pass."""
    stub = _script_copy(tmp_path)
    proc = _scan(tmp_path, script=stub)

    assert proc.returncode == 2, (proc.stdout, proc.stderr)
    assert "cannot read list" in proc.stderr


def test_list_unlisted_prints_locally_and_refuses_under_ci(tmp_path: Path) -> None:
    """--list-unlisted prints tokens locally and refuses (exit 2) when CI is set.

    The local run strips ``CI`` from its environment, so it is deterministic on
    the runner (where ``CI`` is set) as well as on a workstation. The refused run
    sets ``CI`` itself, which works whether or not the ambient environment had it.
    """
    printed = _scan(_REPO_ROOT, "--list-unlisted", remove=("CI",))
    assert printed.returncode == 0, printed.stderr

    refused = _scan(_REPO_ROOT, "--list-unlisted", env={"CI": "1"})
    assert refused.returncode == 2, refused.stderr


# --- the export scan -------------------------------------------------------
#
# `export_github.sh` is copied to a temp directory with LF endings and run from
# the repository root, exactly like tests/scripts/test_export_github.py does.


def _export_script_copy(tmp_path: Path) -> Path:
    dest = tmp_path / "export_github.sh"
    dest.write_bytes((_REPO_ROOT / "ci" / "export_github.sh").read_bytes().replace(b"\r\n", b"\n"))
    return dest


def _env_with(export_ref: str | None) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    if export_ref is not None:
        env["EXPORT_REF"] = export_ref
    return env


def _dry_run(tmp_path: Path, export_ref: str | None = None):
    script = _export_script_copy(tmp_path)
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
    """A tree equal to ``base`` plus one planted file, via a throwaway index."""
    index = tmp_path / "index"
    env = dict(os.environ)
    env["GIT_INDEX_FILE"] = str(index)

    def run(*argv: str, stdin: str | None = None):
        return subprocess.run(
            [_GIT, *argv],
            cwd=str(_REPO_ROOT),
            env=env,
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )

    assert run("read-tree", base).returncode == 0
    blob = run("hash-object", "-w", "--stdin", stdin=content)
    assert blob.returncode == 0, blob.stderr
    update = run("update-index", "--add", "--cacheinfo", f"100644,{blob.stdout.strip()},{rel_path}")
    assert update.returncode == 0, update.stderr
    write = run("write-tree")
    assert write.returncode == 0, write.stderr
    return write.stdout.strip()


@pytest.mark.skipif(_SH is None, reason="needs a POSIX sh")
def test_planted_entity_id_makes_the_export_refuse(tmp_path: Path) -> None:
    """A planted id in the exported tree stops the export without printing it."""
    planted = _entity("pgplanted_export9")
    tree = _tree_with(tmp_path, "tests/leak_shapes_probe.txt", f"entity: {planted}\n")
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0, proc.stdout
    assert f"{_ERROR_PREFIX}{_ID_CLASS} in tests/leak_shapes_probe.txt" in proc.stderr
    assert planted not in (proc.stdout + proc.stderr)


# --- the content-reading classes (database, store, raw samples) -------------

_SQLITE = b"SQLite format 3\x00"
_STORE_KEY = "powerguesser" + "." + "devices"
_DB_CLASS = "database file"
_STORE_CLASS = "store content"
_SAMPLES_CLASS = "raw samples"


def _store_doc(key: str, *, spaced: bool = True) -> str:
    """A Home Assistant storage document holding a PowerGuesser store key.

    Built from parts so no contiguous ``key`` + PowerGuesser key literal sits in
    this exported source.
    """
    head = '"key": "' if spaced else '"key":"'
    return "{" + head + key + '", "data": {}}'


def _numbers(sep: str, n: int = 32) -> str:
    """``n`` numbers in a row, joined by ``sep`` (assembled, never a literal run)."""
    return sep.join(str(i) for i in range(n))


def test_database_file_shapes_are_reported(tmp_path: Path) -> None:
    """A SQLite header, a ``-wal`` name and a gzip'd header are each a database file."""
    gz = gzip.compress(_SQLITE + b"\x00" * 64)
    repo = _git_repo(
        tmp_path,
        {
            "notes.bin": _SQLITE + b"\x00" * 64,
            "app.db-wal": "wal\n",
            "blob.bin": gz,
        },
    )
    proc = _scan(repo)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    for name in ("notes.bin", "app.db-wal", "blob.bin"):
        assert f"{_ERROR_PREFIX}{_DB_CLASS} in {name}" in proc.stderr


def test_store_content_shapes_are_reported(tmp_path: Path) -> None:
    """A complete PowerGuesser store key is reported, with or without spaces."""
    repo = _git_repo(
        tmp_path,
        {"a.json": _store_doc(_STORE_KEY), "b.json": _store_doc(_STORE_KEY, spaced=False)},
    )
    proc = _scan(repo)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_ERROR_PREFIX}{_STORE_CLASS} in a.json" in proc.stderr
    assert f"{_ERROR_PREFIX}{_STORE_CLASS} in b.json" in proc.stderr


@pytest.mark.parametrize("sep", [",", " ", ";", "\n"])
def test_raw_sample_runs_of_32_are_reported_and_31_are_not(tmp_path: Path, sep: str) -> None:
    """32 numbers in a row are a run; 31 are not, for every separator."""
    repo = _git_repo(
        tmp_path,
        {"over.txt": _numbers(sep, 32) + "\n", "under.txt": _numbers(sep, 31) + "\n"},
    )
    proc = _scan(repo)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_ERROR_PREFIX}{_SAMPLES_CLASS} in over.txt" in proc.stderr
    assert "under.txt" not in proc.stderr


def test_raw_sample_run_in_brackets_is_reported(tmp_path: Path) -> None:
    """A bracketed list of 32 numbers is a run."""
    repo = _git_repo(tmp_path, {"braced.txt": "[" + _numbers(", ") + "]\n"})
    proc = _scan(repo)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_ERROR_PREFIX}{_SAMPLES_CLASS} in braced.txt" in proc.stderr


def test_markdown_table_of_numbers_is_not_a_run(tmp_path: Path) -> None:
    """A Markdown table of 32 numbers is not a run (a pipe is not a separator)."""
    header = "| " + " | ".join(f"h{i}" for i in range(32)) + " |"
    row = "| " + " | ".join(str(i) for i in range(32)) + " |"
    repo = _git_repo(tmp_path, {"table.md": header + "\n" + row + "\n"})
    proc = _scan(repo)

    assert proc.returncode == 0, proc.stderr


def test_planning_files_check_three_classes_but_not_ids(tmp_path: Path) -> None:
    """Under .planning/ the three content classes are reported and an id is not (D-17)."""
    planted_id = _entity("pgplanted_planning7")
    tree = _tree(
        tmp_path,
        {
            ".planning/series.txt": _numbers(",", 32) + "\n",
            ".planning/cache.db": "x\n",
            ".planning/state.json": _store_doc(_STORE_KEY) + "\n" + planted_id + "\n",
        },
    )
    proc = _scan(_REPO_ROOT, "--tree", str(tree))

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_ERROR_PREFIX}{_SAMPLES_CLASS} in .planning/series.txt" in proc.stderr
    assert f"{_ERROR_PREFIX}{_DB_CLASS} in .planning/cache.db" in proc.stderr
    assert f"{_ERROR_PREFIX}{_STORE_CLASS} in .planning/state.json" in proc.stderr
    assert _ID_CLASS not in proc.stderr


# --- exceptions ------------------------------------------------------------


def _script_with_lists(tmp_path: Path, exceptions_text: str | None, name: str = "copy") -> Path:
    """A copy of the script with its own lists beside it (an empty invented list)."""
    directory = tmp_path / name
    directory.mkdir()
    (directory / "leak_scan.py").write_bytes(_SCRIPT.read_bytes())
    (directory / "invented_entity_ids.txt").write_text("# none\n", encoding="utf-8")
    if exceptions_text is not None:
        (directory / "leak_exceptions.txt").write_text(exceptions_text, encoding="utf-8")
    return directory / "leak_scan.py"


def test_exception_silences_only_its_class_and_path(tmp_path: Path) -> None:
    """An exception line silences one class in one path, nothing else."""
    script = _script_with_lists(tmp_path, f"{_STORE_CLASS} | data/x.json | known file\n")
    tree = _tree(
        tmp_path,
        {
            "data/x.json": _store_doc(_STORE_KEY) + "\n" + _numbers(",", 32) + "\n",
            "data/y.json": _store_doc(_STORE_KEY) + "\n",
        },
    )
    proc = _scan(_REPO_ROOT, "--tree", str(tree), script=script)

    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert f"{_STORE_CLASS} in data/x.json" not in proc.stderr
    assert f"{_SAMPLES_CLASS} in data/x.json" in proc.stderr
    assert f"{_STORE_CLASS} in data/y.json" in proc.stderr


def test_unknown_class_in_an_exception_line_is_skipped(tmp_path: Path) -> None:
    """A line for a class this script does not know is skipped, not an error."""
    script = _script_with_lists(tmp_path, "some future class | **/* | from a later plan\n")
    tree = _tree(tmp_path, {"data/x.json": "x\n"})
    proc = _scan(_REPO_ROOT, "--tree", str(tree), script=script)

    assert proc.returncode == 0, proc.stderr


def test_exception_line_without_a_reason_is_an_error(tmp_path: Path) -> None:
    """A non-comment exception line without three parts fails closed (exit 2)."""
    script = _script_with_lists(tmp_path, f"{_STORE_CLASS} | data/x.json\n")
    tree = _tree(tmp_path, {"data/x.json": "x\n"})
    proc = _scan(_REPO_ROOT, "--tree", str(tree), script=script)

    assert proc.returncode == 2, (proc.stdout, proc.stderr)
    assert "cannot read list" in proc.stderr


def test_committed_exceptions_match_tracked_files() -> None:
    """Every path pattern in ci/leak_exceptions.txt matches at least one tracked file."""
    text = (_REPO_ROOT / "ci" / "leak_exceptions.txt").read_text(encoding="utf-8")
    patterns: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("|")]
        assert len(parts) == 3 and all(parts), line
        patterns.append(parts[1])
    assert patterns

    tracked = subprocess.run(
        [_GIT, "ls-files"], cwd=_REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout.split()
    for pattern in patterns:
        assert any(fnmatch.fnmatch(rel, pattern) for rel in tracked), (
            f"stale exception pattern (no tracked file matches): {pattern}"
        )


@pytest.mark.skipif(_SH is None, reason="needs a POSIX sh")
def test_planted_content_shapes_make_the_export_refuse(tmp_path: Path) -> None:
    """A database header, a store key and a sample run each stop the export."""
    tree = _tree_with(tmp_path, "tests/shapes_probe.bin", _SQLITE.decode("latin-1"))
    tree = _tree_with(tmp_path, "tests/shapes_store.json", _store_doc(_STORE_KEY), base=tree)
    tree = _tree_with(tmp_path, "tests/shapes_samples.txt", _numbers(",", 32), base=tree)
    proc = _dry_run(tmp_path, export_ref=tree)

    assert proc.returncode != 0, proc.stdout
    assert f"{_ERROR_PREFIX}{_DB_CLASS} in tests/shapes_probe.bin" in proc.stderr
    assert f"{_ERROR_PREFIX}{_STORE_CLASS} in tests/shapes_store.json" in proc.stderr
    assert f"{_ERROR_PREFIX}{_SAMPLES_CLASS} in tests/shapes_samples.txt" in proc.stderr


# =================== the local check (plan 25-05, RPL-04) ===================
#
# ci/leak_check_local.py reads the owner's real data. These tests never touch it:
# they build an invented data directory at run time and point the clone's git
# setting `powerguesser.dataDir` at it, so the check compares against strings the
# tests control. Every planted string is assembled at run time -- this file lives
# in tests/, inside the allowlist, so a literal token would trip ci/leak_scan.py.

_LOCAL_SCRIPT = _REPO_ROOT / "ci" / "leak_check_local.py"
_LOCAL_HOOK = _REPO_ROOT / ".githooks" / "pre-commit"

_LOCAL_ID_CLASS = "real entity ID"
_LOCAL_NAME_CLASS = "household name"
_LOCAL_SAMPLES_CLASS = "copied samples"
_LOCAL_ERROR = "ERROR: leak check: "
_LOCAL_DEVICES_KEY = "power" + "guesser" + ".devices"
_LOCAL_SAMPLES = [1000, 1005, 1010, 1015, 1020, 1025, 1030, 1035, 1040, 1045, 1050, 1055, 1060, 1065]


def _local_id(obj: str) -> str:
    """An entity id assembled at run time, so no literal token sits in the source."""
    return "sensor" + "." + obj


def _local_data_dir(
    root: Path,
    *,
    entity: str | None,
    name: str | None,
    samples: Sequence[int] | None = None,
    store_name: bool = True,
    with_channels: bool = True,
    with_samples: bool = True,
) -> Path:
    """An invented data directory: one channel, one store name and a few samples."""
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(root / "buffer.sqlite"))
    try:
        if with_channels:
            db.execute(
                "CREATE TABLE channels(id INTEGER PRIMARY KEY, entity_id TEXT NOT NULL, "
                "role TEXT NOT NULL, kind TEXT NOT NULL, UNIQUE(entity_id, role))"
            )
            if entity is not None:
                db.execute(
                    "INSERT INTO channels(entity_id, role, kind) VALUES (?,?,?)",
                    (entity, "grid", "gross"),
                )
        if with_samples:
            db.execute(
                "CREATE TABLE samples(ts INTEGER NOT NULL, ch INTEGER NOT NULL, w INTEGER, "
                "PRIMARY KEY(ts,ch))"
            )
            for i, value in enumerate(_LOCAL_SAMPLES if samples is None else samples):
                db.execute("INSERT INTO samples(ts,ch,w) VALUES (?,?,?)", (i, 1, value))
        db.commit()
    finally:
        db.close()
    data = {"devices": {"u": {"name": name}}} if (store_name and name) else {"devices": {}}
    doc = {"version": 1, "minor_version": 1, "key": _LOCAL_DEVICES_KEY, "data": data}
    (root / _LOCAL_DEVICES_KEY).write_text(json.dumps(doc), encoding="utf-8")
    return root


def _git_run(repo: Path, *argv: str, env: dict | None = None):
    environment = dict(os.environ)
    environment.pop("GIT_INDEX_FILE", None)
    if env:
        environment.update(env)
    return subprocess.run(
        [_GIT, "-C", str(repo), *argv], env=environment, capture_output=True, text=True
    )


def _copy_local_scripts(
    repo: Path, *, exceptions_text: str | None = None, word_list: str | None = None, hooks: bool = True
) -> None:
    if hooks:
        dest = repo / ".githooks" / "pre-commit"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(_LOCAL_HOOK.read_bytes().replace(b"\r\n", b"\n"))
        os.chmod(dest, 0o755)
    ci = repo / "ci"
    ci.mkdir(parents=True, exist_ok=True)
    for fname in ("leak_check_local.py", "leak_scan.py", "invented_entity_ids.txt"):
        (ci / fname).write_bytes((_REPO_ROOT / "ci" / fname).read_bytes().replace(b"\r\n", b"\n"))
    (ci / "leak_exceptions.txt").write_text(
        "# none\n" if exceptions_text is None else exceptions_text, encoding="utf-8"
    )
    if word_list is not None:
        (ci / "generic_words.txt").write_text(word_list, encoding="utf-8")


def _local_repo(
    tmp_path: Path,
    data_dir: Path,
    *,
    branch: str = "main",
    exceptions_text: str | None = None,
    word_list: str | None = None,
    files: dict | None = None,
    hooks: bool = True,
    seed: str = "seed\n",
    name: str = "local-repo",
) -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True)
    subprocess.run(
        [_GIT, "init", "-q", "-b", branch, str(repo)], check=True, capture_output=True
    )
    _git_run(repo, "config", "user.email", "t@example.test")
    _git_run(repo, "config", "user.name", "t")
    if hooks:
        _git_run(repo, "config", "core.hooksPath", ".githooks")
    _git_run(repo, "config", "powerguesser.dataDir", str(data_dir))
    _copy_local_scripts(repo, exceptions_text=exceptions_text, word_list=word_list, hooks=hooks)
    if seed is not None:
        (repo / "seed.md").write_text(seed, encoding="utf-8")
    for rel, content in (files or {}).items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git_run(repo, "add", "-A")
    _git_run(repo, "commit", "-m", "seed", "--no-verify")
    return repo


def _local_commit(repo: Path, message: str = "change", *, no_verify: bool = False, add: bool = True, env: dict | None = None):
    if add:
        _git_run(repo, "add", "-A")
    argv = ["commit", "-m", message]
    if no_verify:
        argv.append("--no-verify")
    return _git_run(repo, *argv, env=env)


def _local_run(repo: Path, *args: str, env: dict | None = None):
    environment = dict(os.environ)
    environment.pop("GIT_INDEX_FILE", None)
    if env:
        environment.update(env)
    return subprocess.run(
        [sys.executable, str(repo / "ci" / "leak_check_local.py"), *args],
        cwd=str(repo),
        env=environment,
        capture_output=True,
        text=True,
    )


def _write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _local_assert_clean(proc, *tokens: str) -> None:
    combined = proc.stdout + proc.stderr
    for token in tokens:
        assert token not in combined, f"the check printed {token!r}"


# --- the commit hook -------------------------------------------------------


def test_local_hook_refuses_a_real_id_on_a_feature_branch(tmp_path: Path) -> None:
    """A commit adding the data's entity id is refused, and the id is not printed."""
    entity = _local_id("localplantchan1")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _write(repo, "note.txt", f"the source is {entity} today\n")
    proc = _local_commit(repo)

    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_ID_CLASS} in note.txt" in proc.stderr, proc.stderr
    _local_assert_clean(proc, entity)

def test_local_hook_refuses_a_real_id_on_main(tmp_path: Path) -> None:
    """The check runs before the base-branch exit, so main is covered too."""
    entity = _local_id("localplantchan2")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="main")
    _write(repo, "cfg/thing.yaml", f"entity: {entity}\n")
    proc = _local_commit(repo)

    assert proc.returncode != 0, proc.stdout + proc.stderr
    assert _LOCAL_ID_CLASS in proc.stderr
    _local_assert_clean(proc, entity)


def test_local_hook_allows_a_harmless_commit(tmp_path: Path) -> None:
    """A commit with no planted data goes through and says names are not checked."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan3"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _write(repo, "notes.md", "nothing to see here\n")
    proc = _local_commit(repo)

    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_local_skips_when_the_flag_is_set(tmp_path: Path) -> None:
    """LEAK_CHECK_SKIP=1 lets a planted commit through with a visible message."""
    entity = _local_id("localplantchan4")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _write(repo, "note.txt", f"the source is {entity} today\n")
    proc = _local_commit(repo, env={"LEAK_CHECK_SKIP": "1"})

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "skipped" in (proc.stdout + proc.stderr).lower()


def test_local_only_the_staged_lines_are_judged(tmp_path: Path) -> None:
    """What is only in the working tree is not judged, and cannot hide a staged id."""
    entity = _local_id("localplantchan5")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")

    _write(repo, "note.txt", "an innocent line\n")
    _git_run(repo, "add", "note.txt")
    _write(repo, "note.txt", f"an innocent line\nand {entity}\n")  # unstaged
    clean = _local_commit(repo, add=False)
    assert clean.returncode == 0, clean.stdout + clean.stderr

    _write(repo, "note.txt", f"staged {entity}\n")
    _git_run(repo, "add", "note.txt")
    _write(repo, "note.txt", "clean now\n")  # the index still holds the id
    caught = _local_commit(repo, add=False)
    assert caught.returncode != 0
    _local_assert_clean(caught, entity)


def test_local_a_change_to_another_line_goes_through(tmp_path: Path) -> None:
    """A file that already holds an id may still be edited elsewhere."""
    entity = _local_id("localplantchan6")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _write(repo, "note.txt", f"the source is {entity} today\na second line\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    _write(repo, "note.txt", f"the source is {entity} today\na changed second line\n")
    proc = _local_commit(repo)
    assert proc.returncode == 0, proc.stdout + proc.stderr


# --- the whole tree, the export tree and the commits -----------------------


def test_local_tree_scan_refuses_a_planted_id(tmp_path: Path) -> None:
    """--tree refuses a planted id, prints class and path, and never the id."""
    entity = _local_id("localplantchan7")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    export = tmp_path / "export"
    (export / "sub").mkdir(parents=True)
    (export / "sub" / "notes.txt").write_text(f"entity: {entity}\n", encoding="utf-8")
    proc = _local_run(repo, "--tree", str(export))

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_ID_CLASS} in sub/notes.txt" in proc.stderr
    _local_assert_clean(proc, entity)


def test_local_id_exceptions_count_for_all_only(tmp_path: Path) -> None:
    """An id exception silences --all but not a commit that adds the id."""
    entity = _local_id("localplantchan8")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    exceptions = f"{_LOCAL_ID_CLASS} | .planning/known.md | known before the check existed\n"
    repo = _local_repo(tmp_path, data, branch="feature", exceptions_text=exceptions)
    _write(repo, ".planning/known.md", f"the source is {entity}\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    with_exception = _local_run(repo, "--all")
    assert with_exception.returncode == 2, with_exception.stderr  # only "names not checked"
    assert _LOCAL_ERROR not in with_exception.stderr

    _write(repo, ".planning/known.md", f"the source is {entity}\nadded {entity}\n")
    caught = _local_commit(repo)
    assert caught.returncode != 0
    assert f"{_LOCAL_ERROR}{_LOCAL_ID_CLASS} in .planning/known.md" in caught.stderr
    _local_assert_clean(caught, entity)


def test_local_without_the_exception_line_all_reports_the_file(tmp_path: Path) -> None:
    """Without the exception line --all reports the known file."""
    entity = _local_id("localplantchan9")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _write(repo, ".planning/known.md", f"the source is {entity}\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    proc = _local_run(repo, "--all")
    assert proc.returncode == 1, proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_ID_CLASS} in .planning/known.md" in proc.stderr
    _local_assert_clean(proc, entity)


def test_local_store_content_is_refused_in_a_commit_and_a_tree(tmp_path: Path) -> None:
    """The store-shape class runs here too, in a commit, under .planning/ and --tree."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan10"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    doc = "{" + '"key": "' + _LOCAL_DEVICES_KEY + '", "data": {}}' + "\n"
    _write(repo, ".planning/cache.json", doc)
    commit = _local_commit(repo)
    assert commit.returncode != 0, commit.stdout + commit.stderr
    assert f"{_LOCAL_ERROR}{_STORE_CLASS} in .planning/cache.json" in commit.stderr
    _local_assert_clean(commit, doc.strip())

    export = tmp_path / "export"
    export.mkdir()
    (export / "cache.json").write_text(doc, encoding="utf-8")
    tree = _local_run(repo, "--tree", str(export))
    assert tree.returncode == 1
    assert f"{_LOCAL_ERROR}{_STORE_CLASS} in cache.json" in tree.stderr
    _local_assert_clean(tree, doc.strip())


def test_local_commits_range_finds_a_run_that_was_removed(tmp_path: Path) -> None:
    """--commits reports what one commit added, even when a later one removed it."""
    name = "Wa" + "sher"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan11"), name=name)
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    base = _git_run(repo, "rev-parse", "HEAD").stdout.strip()

    _write(repo, "notes.md", f"the {name} is here\n")
    assert _local_commit(repo, no_verify=True).returncode == 0
    (repo / "notes.md").write_text("nothing now\n", encoding="utf-8")
    assert _local_commit(repo, no_verify=True).returncode == 0

    proc = _local_run(repo, "--commits", f"{base}..HEAD")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_NAME_CLASS} in notes.md" in proc.stderr
    assert "(" in proc.stderr and ")" in proc.stderr  # the short hash
    _local_assert_clean(proc, name)

    whole = _local_run(repo, "--all")
    assert _LOCAL_NAME_CLASS not in whole.stderr


def test_local_commits_range_judges_a_merge_commit(tmp_path: Path) -> None:
    """A merge is judged against its first parent, not counted while judging nothing.

    ``git diff-tree <merge-sha>`` lists no file at all, so the merge used to add
    nothing to the report and still be counted as checked. The id below is only
    ever in the merge's own conflict resolution, and a later commit removes it
    again, so the per-commit walk is the only walk that can find it.
    """
    entity = _local_id("localmergechan33")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="main")
    base = _git_run(repo, "rev-parse", "HEAD").stdout.strip()

    _write(repo, "common.txt", "on the base branch\n")
    _write(repo, "aside.md", "untouched by the merge\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    assert _git_run(repo, "checkout", "-q", "-b", "feature").returncode == 0
    _write(repo, "common.txt", "on the side branch\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    assert _git_run(repo, "checkout", "-q", "main").returncode == 0
    _write(repo, "common.txt", "on the base branch again\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    conflicting = _git_run(repo, "merge", "--no-ff", "feature")
    assert conflicting.returncode != 0, "the merge was expected to conflict"
    _write(repo, "common.txt", f"resolution: {entity}\n")
    assert _local_commit(repo, "merge", no_verify=True).returncode == 0
    _write(repo, "common.txt", "resolved without it\n")
    assert _local_commit(repo, no_verify=True).returncode == 0

    proc = _local_run(repo, "--commits", f"{base}..HEAD")

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_ID_CLASS} in common.txt" in proc.stderr, proc.stderr
    _local_assert_clean(proc, entity)

    whole = _local_run(repo, "--all")
    assert _LOCAL_ID_CLASS not in whole.stderr, whole.stderr


def test_local_commits_range_judges_a_root_commit(tmp_path: Path) -> None:
    """A root commit has no parent: ``--root`` must list the files it brings in."""
    entity = _local_id("localrootchan34")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(
        tmp_path, data, branch="feature", seed=f"the source is {entity}\n"
    )

    proc = _local_run(repo, "--commits", "HEAD")

    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_ID_CLASS} in seed.md" in proc.stderr, proc.stderr
    _local_assert_clean(proc, entity)


def test_local_commits_range_accepts_a_commit_that_adds_no_content(
    tmp_path: Path,
) -> None:
    """No file is listed for a commit that adds none: that is checked, not an error."""
    data = _local_data_dir(
        tmp_path / "data", entity=_local_id("localemptychan35"), name="Washer"
    )
    repo = _local_repo(tmp_path, data, branch="feature")
    base = _git_run(repo, "rev-parse", "HEAD").stdout.strip()
    empty = _git_run(repo, "commit", "--allow-empty", "-m", "empty", "--no-verify")
    assert empty.returncode == 0, empty.stdout + empty.stderr

    proc = _local_run(repo, "--commits", f"{base}..HEAD")

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "checked 1 commits" in proc.stdout, proc.stdout


# --- the names class -------------------------------------------------------


def test_local_name_class_needs_the_word_list_in_the_index(tmp_path: Path) -> None:
    """Without the list a name goes through; with it the same name is refused."""
    name = "Wa" + "sher"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan12"), name=name)

    repo_without = _local_repo(tmp_path / "a", data, branch="feature")
    _write(repo_without, "notes.md", f"the {name} runs at night\n")
    without = _local_commit(repo_without)
    assert without.returncode == 0, without.stdout + without.stderr
    assert "names are not checked yet" in _local_run(repo_without).stdout

    repo_with = _local_repo(tmp_path / "b", data, branch="feature", word_list="kettle\noven\n")
    _write(repo_with, "notes.md", f"the {name} runs at night\n")
    with_list = _local_commit(repo_with)
    assert with_list.returncode != 0
    assert f"{_LOCAL_ERROR}{_LOCAL_NAME_CLASS} in notes.md" in with_list.stderr
    _local_assert_clean(with_list, name)


def test_local_name_class_prints_the_list_version(tmp_path: Path) -> None:
    """Every run prints the short blob hash and the number of words."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan13"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature", word_list="# a comment\nkettle\noven\n")
    proc = _local_run(repo)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "word list" in proc.stdout
    assert "(2 words)" in proc.stdout


def test_local_name_case_umlaut_and_decomposed_are_found(tmp_path: Path) -> None:
    """The comparison folds case and normalises the umlaut, in composed or decomposed form."""
    name = "K\u00fcche"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan14"), name=name)
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    export = tmp_path / "export"
    export.mkdir()
    (export / "a.md").write_text("k\u00fcche\n", encoding="utf-8")            # lower case
    (export / "b.md").write_text("Ku\u0308che\n", encoding="utf-8")          # decomposed
    (export / "c.md").write_bytes("K\u00fcche\n".encode("utf-16"))           # UTF-16

    proc = _local_run(repo, "--tree", str(export))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    for rel in ("a.md", "b.md", "c.md"):
        assert f"{_LOCAL_ERROR}{_LOCAL_NAME_CLASS} in {rel}" in proc.stderr
    _local_assert_clean(proc, name, "k\u00fcche", "Ku\u0308che")


def test_local_a_listed_name_is_not_reported(tmp_path: Path) -> None:
    """A name made only of listed words is exempt (D-16)."""
    name = "Kettle"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan15"), name=name)
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    export = tmp_path / "export"
    export.mkdir()
    (export / "notes.md").write_text("the kettle boils\n", encoding="utf-8")

    proc = _local_run(repo, "--tree", str(export))
    assert _LOCAL_NAME_CLASS not in proc.stderr, proc.stderr


def test_local_one_unusual_word_of_a_name_is_refused_alone(tmp_path: Path) -> None:
    """The whole name is a phrase; one of its unusual words is refused on its own."""
    name = "Bad " + "Kessel"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan31"), name=name)
    repo = _local_repo(tmp_path, data, branch="feature", word_list="bad\n")
    export = tmp_path / "export"
    export.mkdir()
    (export / "odd.md").write_text("kessel alone\n", encoding="utf-8")
    (export / "short.md").write_text("only bad here\n", encoding="utf-8")

    proc = _local_run(repo, "--tree", str(export))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_NAME_CLASS} in odd.md" in proc.stderr
    assert "short.md" not in proc.stderr
    _local_assert_clean(proc, "kessel")


def test_local_name_in_planning_passes(tmp_path: Path) -> None:
    """A store name under .planning/ is allowed (D-17)."""
    name = "Wa" + "sher"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan16"), name=name)
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    _write(repo, ".planning/notes.md", f"the {name} runs at night\n")
    proc = _local_commit(repo)

    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_local_private_names_file_adds_a_short_name(tmp_path: Path) -> None:
    """names.txt adds a three-letter name; without it the run says store names only."""
    short = "Tom"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan17"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")

    without = _local_run(repo)
    assert "covers store names only" in without.stdout

    notes = Path(str(data) + "-notes")
    notes.mkdir()
    (notes / "names.txt").write_text(short + "\n", encoding="utf-8")
    try:
        _write(repo, "notes.md", f"{short} was home\n")
        caught = _local_commit(repo)
        assert caught.returncode != 0
        assert f"{_LOCAL_ERROR}{_LOCAL_NAME_CLASS} in notes.md" in caught.stderr
        _local_assert_clean(caught, short)
        assert "names.txt" in _local_run(repo).stdout
    finally:
        shutil.rmtree(notes, ignore_errors=True)


def test_local_a_store_name_under_four_letters_is_not_seen(tmp_path: Path) -> None:
    """A name of one short word is below the owner's list and is never reported.

    The learning stores also hold machine labels ("on", "s1"); a bare word of
    fewer than four letters is not something the owner decides on, so it must
    not flag ordinary prose (it would flag nearly every tracked file).
    """
    data = _local_data_dir(
        tmp_path / "data", entity=_local_id("localplantchan32"), name="on"
    )
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    export = tmp_path / "export"
    export.mkdir()
    (export / "prose.md").write_text("the kettle is on\n", encoding="utf-8")

    proc = _local_run(repo, "--tree", str(export))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert _LOCAL_NAME_CLASS not in proc.stderr


# --- the samples class -----------------------------------------------------


def test_local_samples_class_refuses_a_copied_run(tmp_path: Path) -> None:
    """A run of 12 values copied from the buffer is refused in a commit and --tree."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan18"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    copied = ", ".join(str(v) for v in _LOCAL_SAMPLES[:12])
    _write(repo, "series.txt", copied + "\n")
    commit = _local_commit(repo)
    assert commit.returncode != 0, commit.stdout + commit.stderr
    assert f"{_LOCAL_ERROR}{_LOCAL_SAMPLES_CLASS} in series.txt" in commit.stderr
    _local_assert_clean(commit, copied)

    export = tmp_path / "export"
    export.mkdir()
    (export / "series.txt").write_text(copied + "\n", encoding="utf-8")
    tree = _local_run(repo, "--tree", str(export))
    assert tree.returncode == 1
    assert f"{_LOCAL_ERROR}{_LOCAL_SAMPLES_CLASS} in series.txt" in tree.stderr
    _local_assert_clean(tree, copied)


def test_local_samples_class_ignores_other_and_equal_numbers(tmp_path: Path) -> None:
    """Other numbers are not copied samples, and a run of equal values is not either."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan19"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    export = tmp_path / "export"
    export.mkdir()
    (export / "other.txt").write_text(", ".join(str(2000 + i) for i in range(12)) + "\n", encoding="utf-8")
    (export / "flat.txt").write_text(", ".join(["500"] * 12) + "\n", encoding="utf-8")

    proc = _local_run(repo, "--tree", str(export))
    assert _LOCAL_SAMPLES_CLASS not in proc.stderr, proc.stderr


def test_local_samples_are_refused_under_planning(tmp_path: Path) -> None:
    """A copied sample run is refused under .planning/ too."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan20"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    copied = ", ".join(str(v) for v in _LOCAL_SAMPLES[:12])
    _write(repo, ".planning/series.txt", copied + "\n")
    proc = _local_commit(repo)

    assert proc.returncode != 0
    assert f"{_LOCAL_ERROR}{_LOCAL_SAMPLES_CLASS} in .planning/series.txt" in proc.stderr
    _local_assert_clean(proc, copied)


# --- the "cannot compare" cases --------------------------------------------


def _unset_data_dir(repo: Path) -> None:
    _git_run(repo, "config", "--unset", "powerguesser.dataDir")


def test_local_fails_when_the_data_path_is_unset(tmp_path: Path) -> None:
    """No setting: the check fails closed and says how to set it."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan21"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _unset_data_dir(repo)
    proc = _local_run(repo, "--all")

    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "git config powerguesser.dataDir" in proc.stderr


def test_local_fails_when_the_directory_is_missing(tmp_path: Path) -> None:
    """A missing directory fails closed."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan22"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _git_run(repo, "config", "powerguesser.dataDir", str(tmp_path / "does-not-exist"))
    proc = _local_run(repo, "--all")

    assert proc.returncode == 2
    assert "does not exist" in proc.stderr


def test_local_fails_when_the_buffer_is_unreadable(tmp_path: Path) -> None:
    """A buffer that is not a database fails closed."""
    data = tmp_path / "data"
    data.mkdir()
    (data / "buffer.sqlite").write_bytes(b"not a database at all")
    (data / _LOCAL_DEVICES_KEY).write_text("{}", encoding="utf-8")
    repo = _local_repo(tmp_path, data, branch="feature")
    proc = _local_run(repo, "--all")

    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert _LOCAL_ERROR in proc.stderr


def test_local_fails_when_there_is_no_entity_id(tmp_path: Path) -> None:
    """A directory with no entity id fails closed."""
    data = _local_data_dir(tmp_path / "data", entity=None, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    proc = _local_run(repo, "--all")

    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "no entity id" in proc.stderr


def test_local_fails_when_the_stores_hold_no_name(tmp_path: Path) -> None:
    """Stores with no name fail closed."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan23"), name=None, store_name=False)
    repo = _local_repo(tmp_path, data, branch="feature")
    proc = _local_run(repo, "--all")

    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "no name" in proc.stderr


def test_local_fails_when_the_buffer_holds_no_sample(tmp_path: Path) -> None:
    """A buffer without samples fails closed."""
    data = _local_data_dir(
        tmp_path / "data", entity=_local_id("localplantchan24"), name="Washer", samples=[]
    )
    repo = _local_repo(tmp_path, data, branch="feature")
    proc = _local_run(repo, "--all")

    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "no sample" in proc.stderr


# --- the rest ---------------------------------------------------------------


def test_local_umlaut_and_blank_in_a_file_name_is_found(tmp_path: Path) -> None:
    """A file name with an umlaut and a blank is found and printed readably."""
    entity = _local_id("localplantchan25")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    export = tmp_path / "export"
    export.mkdir()
    (export / "K\u00fc chen note.txt").write_text(f"entity: {entity}\n", encoding="utf-8")

    proc = _local_run(repo, "--tree", str(export))
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "K\u00fc chen note.txt" in proc.stderr
    _local_assert_clean(proc, entity)


def test_local_data_dir_is_unchanged_and_no_temp_copy_is_left(tmp_path: Path) -> None:
    """The run copies the data, never touches it, and deletes its temp copy."""
    entity = _local_id("localplantchan26")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    before = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in data.iterdir()}
    repo = _local_repo(tmp_path, data, branch="feature")

    for _ in range(2):
        proc = _local_run(repo, "--all")
        assert proc.returncode in (1, 2)
    after = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in data.iterdir()}
    assert before == after


def test_local_two_runs_print_identical_output(tmp_path: Path) -> None:
    """The check changes nothing: the same index gives the same lines and code."""
    entity = _local_id("localplantchan27")
    data = _local_data_dir(tmp_path / "data", entity=entity, name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _write(repo, "note.txt", f"entity: {entity}\n")
    _local_commit(repo, no_verify=True)

    first = _local_run(repo, "--all")
    second = _local_run(repo, "--all")
    assert (first.returncode, first.stdout, first.stderr) == (
        second.returncode,
        second.stdout,
        second.stderr,
    )


def test_local_write_words_writes_beside_the_data(tmp_path: Path) -> None:
    """--write-words writes the undecided words outside the repository."""
    name = "Wa" + "sher"
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan28"), name=name)
    repo = _local_repo(tmp_path, data, branch="feature", word_list="kettle\n")
    export = tmp_path / "export"
    export.mkdir()
    (export / "notes.md").write_text(f"the {name} and the kettle\n", encoding="utf-8")

    proc = _local_run(repo, "--tree", str(export), "--write-words")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    questions = Path(str(data) + "-notes") / "word-questions.txt"
    assert questions.is_file()
    text = questions.read_text(encoding="utf-8")
    assert any(line.startswith(name.lower() + " ") for line in text.splitlines())
    # the word the owner already listed is not asked about
    assert not any(line.startswith("kettle ") for line in text.splitlines())


def test_local_write_words_refuses_inside_the_repository(tmp_path: Path) -> None:
    """--write-words refuses when the notes directory lies inside the repository."""
    data = _local_data_dir(tmp_path / "data", entity=_local_id("localplantchan29"), name="Washer")
    repo = _local_repo(tmp_path, data, branch="feature")
    _git_run(repo, "config", "powerguesser.dataDir", str(repo / "inner-data"))
    _local_data_dir(repo / "inner-data", entity=_local_id("localplantchan30"), name="Washer")

    proc = _local_run(repo, "--all", "--write-words")
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "inside the repository" in proc.stderr

