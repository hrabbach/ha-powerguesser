"""Windows-Python clean-up of the temp copy, for ci/leak_check_local.py (plan 25-05).

The pre-commit hook runs the leak check under Git Bash with Windows Python. The
check copies ``buffer.sqlite`` (with ``-wal`` and ``-shm``) to a temp directory,
reads it, and deletes the copy. On Windows a SQLite connection that is still open
makes that deletion fail (WinError 32): the commit would stop and a copy of real
data would be left behind. This test runs the script as a subprocess under
Windows Python, with ``TEMP`` / ``TMP`` / ``TMPDIR`` pointing at a folder of its
own, and looks into that folder afterwards: nothing may be left, and no traceback
may appear, on the clean path and on the path where the buffer opens but has no
``channels`` table.

Standard library only, and independent of the pytest suite: it builds its own
invented data directory. It skips when ``ci/leak_check_local.py`` is absent, as
on the public tree, and when the interpreter is not Windows Python.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT = _REPO_ROOT / "ci" / "leak_check_local.py"
_GIT = shutil.which("git")
_KEY = "power" + "guesser" + ".devices"
_ENTITY = "sensor" + "." + "temptestchan1"


def _git(repo: Path, *argv: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    return subprocess.run(
        [_GIT, "-C", str(repo), *argv], env=env, capture_output=True, text=True
    )


class TempCopyTest(unittest.TestCase):
    """The temp copy is deleted on every path, under Windows Python."""

    def setUp(self) -> None:
        if not _SCRIPT.exists():
            self.skipTest("ci/leak_check_local.py is maintainer-only")
        if _GIT is None:
            self.skipTest("needs git")
        if sys.platform != "win32":
            self.skipTest("this test runs under Windows Python (the hook's interpreter)")
        self.root = Path(tempfile.mkdtemp(prefix="pg-tempcopy-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)

    # --- helpers -----------------------------------------------------------

    def _data_dir(self, root: Path, *, with_channels: bool) -> Path:
        root.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(str(root / "buffer.sqlite"))
        try:
            db.execute(
                "CREATE TABLE samples(ts INTEGER NOT NULL, ch INTEGER NOT NULL, w INTEGER, "
                "PRIMARY KEY(ts,ch))"
            )
            for i in range(16):
                db.execute("INSERT INTO samples(ts,ch,w) VALUES (?,?,?)", (i, 1, 1000 + i))
            if with_channels:
                db.execute(
                    "CREATE TABLE channels(id INTEGER PRIMARY KEY, entity_id TEXT NOT NULL, "
                    "role TEXT NOT NULL, kind TEXT NOT NULL)"
                )
                db.execute(
                    "INSERT INTO channels(entity_id, role, kind) VALUES (?,?,?)",
                    (_ENTITY, "grid", "gross"),
                )
            db.commit()
        finally:
            db.close()
        doc = {
            "version": 1,
            "minor_version": 1,
            "key": _KEY,
            "data": {"devices": {"u": {"name": "Washer"}}},
        }
        (root / _KEY).write_text(json.dumps(doc), encoding="utf-8")
        return root

    def _repo(self, data_dir: Path) -> Path:
        repo = self.root / "repo"
        repo.mkdir()
        subprocess.run(
            [_GIT, "init", "-q", "-b", "feature", str(repo)], check=True, capture_output=True
        )
        _git(repo, "config", "user.email", "[EMAIL_REDACTED]")
        _git(repo, "config", "user.name", "t")
        _git(repo, "config", "powerguesser.dataDir", str(data_dir))
        ci = repo / "ci"
        ci.mkdir()
        for name in ("leak_check_local.py", "leak_scan.py", "invented_entity_ids.txt"):
            (ci / name).write_bytes((_REPO_ROOT / "ci" / name).read_bytes())
        (ci / "leak_exceptions.txt").write_text("# none\n", encoding="utf-8")
        (repo / "seed.md").write_text("seed\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", "seed", "--no-verify")
        (repo / "notes.md").write_text("a plain line\n", encoding="utf-8")
        _git(repo, "add", "notes.md")
        return repo

    def _run(self, repo: Path, scrape: Path) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env.pop("GIT_INDEX_FILE", None)
        env["TEMP"] = str(scrape)
        env["TMP"] = str(scrape)
        env["TMPDIR"] = str(scrape)
        return subprocess.run(
            [sys.executable, str(repo / "ci" / "leak_check_local.py")],
            cwd=str(repo),
            env=env,
            capture_output=True,
            text=True,
        )

    # --- tests -------------------------------------------------------------

    def test_local_clean_run_leaves_nothing_in_the_temp_folder(self) -> None:
        data = self._data_dir(self.root / "data", with_channels=True)
        repo = self._repo(data)
        scrape = self.root / "scrape"
        scrape.mkdir()

        proc = self._run(repo, scrape)

        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(list(scrape.iterdir()), [], "a temp copy was left behind")

    def test_local_buffer_without_channels_exits_2_cleanly(self) -> None:
        data = self._data_dir(self.root / "data2", with_channels=False)
        repo = self._repo(data)
        scrape = self.root / "scrape2"
        scrape.mkdir()

        proc = self._run(repo, scrape)

        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(list(scrape.iterdir()), [], "a temp copy was left behind")


if __name__ == "__main__":
    unittest.main()
