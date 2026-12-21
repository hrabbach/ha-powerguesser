"""CI-05 (plan 25-06 Task 3): the six shard durations and the steps that regenerate them.

`tests/scripts/test_release_ci.py::test_pytest_jobs_runner_tags` pins the first half
of CI-05 (the three pytest jobs on `aws` + `x86-64`, `pytest-durations` on `docker`,
six shards). Nothing guarded the other half — the artifact the runner move exists for:

* `ci/merge_durations.py` is the tool the manual `pytest-durations` job runs
  (`python3 ci/merge_durations.py --expect 6`, see `.gitlab-ci.yml`). A merge that
  dropped a shard, took the smaller value of a repeated name, accepted a broken or
  empty part, or overwrote a good file with an unusable one would leave the six
  shards mis-balanced, with no test failing.
* the committed `ci/.test_durations` has to be a file pytest-split can read (named
  tests, finite non-negative seconds, the exact JSON shape pytest-split writes), it
  has to cover the collected suite (the 95 % bar of plan 25-06 Task 3) and it has to
  balance the six shards within 10 % (roadmap success criterion 4).

Both files are private to this repository: `ci/export_github.sh` exports only
`ci/pytest.sh`, `ci/release_check.sh` and `ci/musl_gate.sh`, so every case skips when
its file is absent — the guard `tests/scripts/test_release_ci.py` already uses for the
other maintainer-only files.
"""

from __future__ import annotations

import heapq
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import warnings

import pytest
import yaml

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MERGE = _REPO_ROOT / "ci" / "merge_durations.py"
_DURATIONS = _REPO_ROOT / "ci" / ".test_durations"
_GITLAB_CI = _REPO_ROOT / ".gitlab-ci.yml"

# The "old file" bar of the plan's own check: the committed durations must be newer
# than the 2325-entry file the phase started from.
_OLD_FILE_ENTRIES = 2325

# pytest-split's `least_duration` target: the shards the phase moved must stay
# balanced, and the artifact must cover the collected suite.
_SHARDS = 6
_MAX_SPREAD = 0.10
_MIN_COVERAGE = 0.95


def _load_merge():
    """Load ci/merge_durations.py as a module; skips when it is absent (public tree)."""
    if not _MERGE.exists():
        pytest.skip("ci/merge_durations.py is not part of the public tree")
    spec = importlib.util.spec_from_file_location("merge_durations", _MERGE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _part(directory: Path, name: str, payload: object) -> Path:
    path = directory / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _collected_file(directory: Path, ids: list[str]) -> Path:
    """A stand-in for `pytest --collect-only -q` output, so no case collects the suite."""
    path = directory / "collected.txt"
    path.write_text("\n".join(ids) + "\n", encoding="utf-8")
    return path


# --- ci/merge_durations.py: the tool the durations job runs ------------------


def test_merge_unions_the_shard_parts_and_keeps_the_larger_value(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The six parts become one file; a name in two parts keeps the slower value, loudly."""
    mod = _load_merge()
    parts = tmp_path / "parts"
    parts.mkdir()
    _part(parts, "part1.json", {"t/a.py::x": 1.0, "t/a.py::y": 3.5})
    _part(parts, "part2.json", {"t/a.py::y": 2.0, "t/b.py::z": 4})
    out = tmp_path / "merged.json"
    collected = _collected_file(tmp_path, ["t/a.py::x", "t/a.py::y", "t/b.py::z"])

    rc = mod.main(
        [
            "--parts",
            str(parts / "*.json"),
            "--out",
            str(out),
            "--collected",
            str(collected),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8")) == {
        "t/a.py::x": 1.0,
        # 3.5 beat 2.0: a stale part must not shorten a measured test.
        "t/a.py::y": 3.5,
        "t/b.py::z": 4.0,
    }
    assert "parts: 2" in captured.out
    assert "merged: 3 entries" in captured.out
    # The surprise is visible, not silent.
    assert "1 test name(s) appear in more than one part" in captured.err
    # The coverage line the owner reads before committing the file.
    assert "coverage: 3/3 collected tests (100.0%)" in captured.out


def test_merge_refuses_a_part_count_other_than_the_shard_count(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A missing shard (or a stale extra part) is refused, and a good file is never overwritten."""
    mod = _load_merge()
    parts = tmp_path / "parts"
    parts.mkdir()
    _part(parts, "part1.json", {"t/a.py::x": 1.0})
    _part(parts, "part2.json", {"t/b.py::y": 2.0})
    out = tmp_path / "committed.json"
    good = '{\n    "t/a.py::x": 1.0\n}'
    out.write_text(good, encoding="utf-8")

    rc = mod.main(
        [
            "--parts",
            str(parts / "*.json"),
            "--out",
            str(out),
            "--expect",
            str(_SHARDS),
            "--collected",
            str(_collected_file(tmp_path, ["t/a.py::x"])),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 2
    assert "2 part file(s) match" in captured.err
    assert f"expected {_SHARDS}" in captured.err
    assert captured.out == ""
    assert out.read_text(encoding="utf-8") == good, "an unusable set of parts overwrote a good file"


@pytest.mark.parametrize(
    ("payload", "needle"),
    [
        ("", "is empty"),
        ("   \n", "is empty"),
        ("not json at all", "is not valid JSON"),
        ('["t/a.py::x"]', "old list format"),
        ('"a string"', "is not a JSON object"),
        ("{}", "holds no entries"),
        ('{"t/a.py::x": -1}', "negative duration"),
        ('{"t/a.py::x": true}', "non-numeric duration"),
        ('{"t/a.py::x": "1.5"}', "non-numeric duration"),
        ('{"t/a.py::x": null}', "non-numeric duration"),
        ('{"": 1.0}', "non-string or empty test name"),
    ],
)
def test_merge_refuses_a_broken_part_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture, payload: str, needle: str
) -> None:
    """Every broken part exits 2 naming the file, and the committed file is untouched."""
    mod = _load_merge()
    parts = tmp_path / "parts"
    parts.mkdir()
    bad = parts / "part1.json"
    bad.write_text(payload, encoding="utf-8")
    out = tmp_path / "committed.json"

    rc = mod.main(
        [
            "--parts",
            str(parts / "*.json"),
            "--out",
            str(out),
            "--collected",
            str(_collected_file(tmp_path, ["t/a.py::x"])),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 2, captured.out
    assert needle in captured.err, captured.err
    assert "part1.json" in captured.err
    assert not out.exists(), f"{out} was written from an unusable set of parts"


def test_merge_writes_the_json_shape_pytest_split_itself_writes(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Sorted keys, a four-space indent, no trailing newline: what pytest-split's store writes."""
    mod = _load_merge()
    parts = tmp_path / "parts"
    parts.mkdir()
    _part(parts, "part1.json", {"t/b.py::y": 2, "t/a.py::x": 1})
    out = tmp_path / "merged.json"

    rc = mod.main(
        [
            "--parts",
            str(parts / "*.json"),
            "--out",
            str(out),
            "--collected",
            str(_collected_file(tmp_path, ["t/a.py::x", "t/b.py::y"])),
        ]
    )
    capsys.readouterr()
    text = out.read_text(encoding="utf-8")

    assert rc == 0
    assert text == json.dumps({"t/a.py::x": 1.0, "t/b.py::y": 2.0}, sort_keys=True, indent=4)
    assert not text.endswith("\n")


# --- the committed ci/.test_durations ---------------------------------------


def _committed() -> dict[str, float]:
    if not _DURATIONS.exists():
        pytest.skip("ci/.test_durations is not part of the public tree")
    return json.loads(_DURATIONS.read_text(encoding="utf-8"))


def test_the_committed_durations_hold_finite_non_negative_seconds() -> None:
    """A named test per line, a finite non-negative number per line, in pytest-split's shape."""
    data = _committed()

    assert isinstance(data, dict)
    assert len(data) > _OLD_FILE_ENTRIES, f"{len(data)} entries: older than the pre-move file"
    for name, value in data.items():
        assert isinstance(name, str) and "::" in name, name
        assert not isinstance(value, bool) and isinstance(value, (int, float)), (name, value)
        assert math.isfinite(value), (name, value)
        assert value >= 0, (name, value)

    # The format pytest-split writes and reads back; a hand-edited file would show here.
    assert _DURATIONS.read_text(encoding="utf-8") == json.dumps(data, sort_keys=True, indent=4)


@pytest.fixture(scope="module")
def collected_ids(tmp_path_factory: pytest.TempPathFactory) -> list[str]:
    """The ids pytest collects here, from a real `--collect-only` run (about 20 s)."""
    if not _DURATIONS.exists():
        pytest.skip("ci/.test_durations is not part of the public tree")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
        cwd=str(_REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=900,
    )
    assert proc.returncode == 0, f"collect-only failed:\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}"
    ids = [line.strip() for line in proc.stdout.splitlines() if "::" in line]
    assert len(ids) > _OLD_FILE_ENTRIES, f"the collection looks empty: {len(ids)} ids"
    return ids


def test_the_committed_durations_cover_the_collected_suite(collected_ids: list[str]) -> None:
    """The 95 % bar of plan 25-06 Task 3: the file was measured on today's suite, not an older one.

    A warning, not a failure (owner, 2026-12-21): a stale durations file only unbalances the
    shards, it never makes a test wrong, so it must not fail a pytest shard.
    """
    data = _committed()
    missing = [name for name in collected_ids if name not in data]
    share = (len(collected_ids) - len(missing)) / len(collected_ids)

    if share < _MIN_COVERAGE:
        warnings.warn(
            f"ci/.test_durations covers {share:.1%} of the {len(collected_ids)} collected tests "
            f"(bar: {_MIN_COVERAGE:.0%}; {len(missing)} missing, e.g. {missing[:5]}). "
            "Regenerate it: run the branch's pytest shards, then "
            "`python3 ci/merge_durations.py --expect 6` in the manual pytest-durations job.",
            stacklevel=1,
        )


def test_the_committed_durations_balance_the_six_shards(collected_ids: list[str]) -> None:
    """Roadmap success criterion 4: the durations measure the six shards into a 10 % band."""
    data = _committed()
    totals = _six_shard_totals(collected_ids, data)
    minutes = [round(total / 60, 1) for total in totals]

    assert max(totals) <= min(totals) * (1 + _MAX_SPREAD), (
        f"the six shards are not balanced within {_MAX_SPREAD:.0%}: {minutes} min. "
        "Regenerate ci/.test_durations from a fresh sharded run."
    )


def _six_shard_totals(ids: list[str], durations: dict[str, float]) -> list[float]:
    """The six shard totals pytest-split's `least_duration` produces for `ids`.

    Mirrors `pytest_split.algorithms.LeastDurationAlgorithm` (0.11.0), which is what
    `ci/pytest.sh` selects: a test with no recorded duration counts as the average of
    the recorded ones, items are ordered by name and then by duration descending, and
    each item goes to the shard with the smallest sum (heap ties by shard index).
    """
    known = {name: durations[name] for name in ids if name in durations}
    average = sum(known.values()) / len(known) if known else 1.0
    by_name = sorted((name, known.get(name, average)) for name in ids)

    heap: list[tuple[float, int]] = [(0.0, index) for index in range(_SHARDS)]
    heapq.heapify(heap)
    totals = [0.0] * _SHARDS
    for _name, value in sorted(by_name, key=lambda pair: pair[1], reverse=True):
        total, index = heapq.heappop(heap)
        total += value
        totals[index] = total
        heapq.heappush(heap, (total, index))
    return totals


# --- the pipeline wiring between the two ------------------------------------


def test_the_durations_job_merges_the_shard_count_the_pytest_job_runs() -> None:
    """`--expect 6` matches `parallel: 6`, and the parts the merge reads are the shards' output."""
    if not _GITLAB_CI.exists():
        pytest.skip(".gitlab-ci.yml is not part of the public tree")
    ci = yaml.safe_load(_GITLAB_CI.read_text(encoding="utf-8"))

    shards = ci["pytest"]["parallel"]
    assert shards == _SHARDS, f"the pytest job runs {shards} shards, not {_SHARDS}"
    script = ci["pytest-durations"]["script"]
    joined = "\n".join(script) if isinstance(script, list) else script
    assert f"ci/merge_durations.py --expect {shards}" in joined, joined
    assert sorted(ci["pytest-durations"]["tags"]) == ["docker"], ci["pytest-durations"]["tags"]

    produced = [str(entry) for entry in ci["pytest"]["artifacts"]["paths"]]
    assert any("ci/.test_durations.part.*" in entry for entry in produced), produced
    uploaded = [str(entry) for entry in ci["pytest-durations"]["artifacts"]["paths"]]
    assert "ci/.test_durations" in uploaded, uploaded
