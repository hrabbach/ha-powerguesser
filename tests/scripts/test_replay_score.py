"""Tests for the replay scoring tool (scripts/replay_score.py, plan 25-02).

Every case runs on an invented data directory built at run time
(``tests/fixtures/replay_data.py``): a synthetic buffer and the four Home
Assistant stores. The expectations are hand-computable, so a silent no-op
cannot pass on merely in-range numbers.

Script loading follows tests/scripts/test_tune_offline.py (importlib by path).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sqlite3
from types import SimpleNamespace
from typing import Any

import pytest

from custom_components.powerguesser.engine.validation.events import (
    Detection,
    KnownRun,
    score,
)
from tests.fixtures.detect_traces import switched_artefact
from tests.fixtures.replay_data import (
    BUFFER_FILE,
    DEVICE_NAME,
    DEVICE_UUID,
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_L1,
    ENTITY_L2,
    ENTITY_L3,
    ENTITY_SOLAR,
    ENTITY_WASHER,
    GRID_DEVICE_UUID,
    GRID_S,
    HIT_RUN,
    MISS_RUN,
    OTHER_UUID,
    PROGRAM_UUID,
    START_MS,
    STEP_MS,
    STORE_KEYS,
    STORE_PROFILE,
    UNCONFIRMED_UUID,
    UNVERIFIED_RUN,
    Run,
    build_data_dir,
    build_default,
    capture_record,
    device_record,
    iso,
    notes_dir,
    other_grid_device_record,
    program_device_record,
    runs_captures,
    washed_artefact,
    write_notes,
    write_store,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SCRIPT_PATH = _REPO_ROOT / "scripts" / "replay_score.py"


def _load_script():
    """Load scripts/replay_score.py as a module via spec_from_file_location."""
    if not _SCRIPT_PATH.exists():
        pytest.fail(f"Script {_SCRIPT_PATH} does not exist yet")
    spec = importlib.util.spec_from_file_location("replay_score", _SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load spec from {_SCRIPT_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _tree_fingerprint(directory: Path) -> dict[str, str]:
    """Every file of a directory with its sha256, so a run can be compared."""
    out: dict[str, str] = {}
    for path in sorted(directory.iterdir()):
        if path.is_file():
            out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def _is_closed(conn: sqlite3.Connection) -> bool:
    try:
        conn.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        return True
    return False


@contextmanager
def _recording_connections(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    """Record every SQLite connection opened and every removed tree.

    The removal hook asserts that every recorded connection is already closed
    at the moment its directory is deleted — the Windows fault (WinError 32)
    made visible under WSL as well.
    """
    real_connect = sqlite3.connect
    real_rmtree = shutil.rmtree
    record: dict[str, Any] = {"opened": [], "removed": []}

    def spy_connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        conn = real_connect(*args, **kwargs)
        record["opened"].append(conn)
        return conn

    def spy_rmtree(path: Any, *args: Any, **kwargs: Any) -> None:
        for conn in record["opened"]:
            assert _is_closed(conn), f"connection left open while {path} was removed"
        record["removed"].append(Path(path))
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", spy_connect)
    monkeypatch.setattr(shutil, "rmtree", spy_rmtree)
    yield record


def _run_score(
    mod: Any, data_dir: Path, capsys: pytest.CaptureFixture
) -> tuple[int, str, str]:
    """Run ``score`` and return (exit code, stdout, stderr)."""
    rc = mod.main(["score", "--data-dir", str(data_dir)])
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _assert_error(rc: int, err: str) -> None:
    assert rc == 1
    lines = [line for line in err.strip().splitlines() if line.strip()]
    assert len(lines) == 1, err
    assert lines[0].startswith("ERROR: "), err


# --- the path from a data directory to a hit count --------------------------


def test_score_reports_one_of_two_clear_runs_and_lists_every_detection(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """One detected run of two clear captures: the miss is named with its times."""
    data = build_default(tmp_path / "data")
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert err == ""
    assert rc == 0
    assert f": {GRID_S} s" in out
    assert "1 of 2 clear runs detected" in out
    assert (
        f"missed: {_iso(data.grid_ms(MISS_RUN.start_i))} - "
        f"{_iso(data.grid_ms(MISS_RUN.last_high_i()))}" in out
    )
    assert out.count("  detection  ") == 1


def test_capture_labelled_with_the_device_but_targeting_another_is_not_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A capture's device comes from its target, never from its label (D-01)."""
    runs = (HIT_RUN, MISS_RUN)
    captures = runs_captures(runs)
    captures.append(
        capture_record(
            "cap-misleading",
            label="Washer",
            target_kind="device",
            target_id=OTHER_UUID,
            rise_ms=START_MS + 150 * STEP_MS,
            fall_ms=START_MS + 158 * STEP_MS,
        )
    )
    data = build_data_dir(tmp_path / "data", runs=runs, captures=captures, n_samples=200)

    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert "2 clear runs" in out
    assert "1 of 2 clear runs detected" in out
    assert "cap-misleading" not in out


def test_detections_include_a_run_that_closes_unverified(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A run whose fall is attributed but does not verify still counts (D-30)."""
    runs = (HIT_RUN, UNVERIFIED_RUN)
    data = build_data_dir(
        tmp_path / "data", runs=runs, captures=runs_captures(runs), n_samples=200
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert out.count("  detection  ") == 2
    assert "unverified" in out


def test_a_residual_run_outside_the_box_is_not_detected(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """An 800 W run is an edge but no device claims it: no detection, no hit."""
    runs = (Run(20, 8, 800.0),)
    data = build_data_dir(
        tmp_path / "data", runs=runs, captures=runs_captures(runs), n_samples=200
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert "0 of 1 clear runs detected" in out
    assert out.count("  detection  ") == 0


# --- the copy the tool makes ------------------------------------------------


def test_the_data_directory_is_untouched_and_the_copy_is_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """The tool only ever reads the source: its bytes survive a run (T-25-04)."""
    data = build_default(tmp_path / "data")
    before = _tree_fingerprint(data.path)

    mod = _load_script()
    with _recording_connections(monkeypatch) as record:
        rc, _out, err = _run_score(mod, data.path, capsys)
        assert rc == 0, err
        removed = list(record["removed"])

    after = _tree_fingerprint(data.path)
    assert after == before
    assert set(after) >= set(STORE_KEYS) | {BUFFER_FILE}
    assert removed, "the temp copy was never removed"
    for path in removed:
        assert not path.exists()


def test_every_connection_is_closed_before_the_temp_copy_is_removed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """Windows cannot delete a file with an open handle, so none may be open."""
    data = build_default(tmp_path / "data")
    mod = _load_script()
    with _recording_connections(monkeypatch) as record:
        rc, _out, err = _run_score(mod, data.path, capsys)
    assert rc == 0, err
    assert record["opened"], "the tool opened no database at all"
    assert all(_is_closed(conn) for conn in record["opened"])
    assert record["removed"]


def test_the_error_path_closes_every_connection_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """A buffer without a channels table fails after opening: nothing stays open."""
    directory = tmp_path / "data"
    directory.mkdir()
    conn = sqlite3.connect(str(directory / BUFFER_FILE))
    conn.execute("CREATE TABLE other(x INTEGER)")
    conn.commit()
    conn.close()

    mod = _load_script()
    with _recording_connections(monkeypatch) as record:
        rc, _out, err = _run_score(mod, directory, capsys)

    _assert_error(rc, err)
    assert all(_is_closed(conn) for conn in record["opened"])
    assert record["removed"], "the temp copy was left behind on the error path"
    for path in record["removed"]:
        assert not path.exists()


def test_buffer_with_rows_in_its_wal_gives_the_same_report(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The -wal of the copy is read: the same rows give the same report.

    The wal directory's buffer holds only the hit run on disk; the second run's
    rows are still in its ``-wal`` when the copy is made. That second run is a
    detectable 2000 W step, so a copy that dropped the ``-wal`` reads the 250 W
    base there and reports one run less: both assertions below fail then, which
    a comparison over an undetectable run could not do.
    """
    base_w = 250.0
    second = Run(MISS_RUN.start_i, MISS_RUN.samples, 2000.0)
    runs = (HIT_RUN, second)
    captures = runs_captures(runs)
    plain = build_data_dir(
        tmp_path / "plain", runs=runs, captures=captures, n_samples=200, base_w=base_w
    )
    wal = build_data_dir(
        tmp_path / "wal", runs=(HIT_RUN,), captures=captures, n_samples=200, base_w=base_w
    )

    pending = sqlite3.connect(str(wal.path / BUFFER_FILE))
    try:
        pending.execute("PRAGMA wal_autocheckpoint=0")
        rows: list[tuple[int, int, int]] = []
        for entity in (ENTITY_GRID, ENTITY_L1):
            row = pending.execute(
                "SELECT id FROM channels WHERE entity_id = ?", (entity,)
            ).fetchone()
            assert row is not None
            channel = int(row[0])
            rows.extend(
                (wal.grid_ms(i), channel, int(round(base_w + second.w)))
                for i in range(second.first_high_i(), second.last_high_i() + 1)
            )
        pending.executemany(
            "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, ?)", rows
        )
        pending.commit()
        assert (wal.path / (BUFFER_FILE + "-wal")).exists()

        mod = _load_script()
        rc_plain, out_plain, err_plain = _run_score(mod, plain.path, capsys)
        rc_wal, out_wal, err_wal = _run_score(mod, wal.path, capsys)
    finally:
        pending.close()

    assert (rc_plain, rc_wal) == (0, 0), (err_plain, err_wal)
    assert "2 of 2 clear runs detected" in out_wal, out_wal
    assert out_plain == out_wal


def test_the_copy_carries_the_wal_and_the_rows_it_holds(tmp_path: Path) -> None:
    """The copy the tool reads holds the ``-wal`` file and the rows in it.

    A copy that skipped the ``-wal`` would leave the file absent and read the
    base value instead of the value the ``-wal`` holds.
    """
    base_w = 250.0
    wal = build_data_dir(tmp_path / "wal", n_samples=100, base_w=base_w)
    marker = int(round(base_w)) + 4000

    pending = sqlite3.connect(str(wal.path / BUFFER_FILE))
    try:
        pending.execute("PRAGMA wal_autocheckpoint=0")
        row = pending.execute(
            "SELECT id FROM channels WHERE entity_id = ?", (ENTITY_GRID,)
        ).fetchone()
        assert row is not None
        channel = int(row[0])
        pending.execute(
            "INSERT OR REPLACE INTO samples(ts, ch, w) VALUES(?, ?, ?)",
            (wal.grid_ms(5), channel, marker),
        )
        pending.commit()
        assert (wal.path / (BUFFER_FILE + "-wal")).is_file()

        mod = _load_script()
        work = tmp_path / "work"
        work.mkdir()
        mod._copy_inputs(wal.path, work)

        assert (work / (BUFFER_FILE + "-wal")).is_file(), "the -wal was not copied"
        copy = sqlite3.connect(str(work / BUFFER_FILE))
        try:
            got = copy.execute(
                "SELECT w FROM samples WHERE ts = ? AND ch = ?",
                (wal.grid_ms(5), channel),
            ).fetchone()
        finally:
            copy.close()
    finally:
        pending.close()

    assert got is not None, "the copied buffer holds no such row"
    assert int(got[0]) == marker, "the copy reads the base value, not the -wal's"


# --- refusals ---------------------------------------------------------------


def test_missing_buffer_file_ends_with_one_error_line(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A data directory without buffer.sqlite is refused, not half-read."""
    directory = tmp_path / "empty"
    directory.mkdir()
    mod = _load_script()
    rc, _out, err = _run_score(mod, directory, capsys)
    _assert_error(rc, err)


def test_buffer_failing_the_integrity_check_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A damaged copy is caught by PRAGMA integrity_check before any read."""
    directory = tmp_path / "corrupt"
    directory.mkdir()
    (directory / BUFFER_FILE).write_bytes(b"SQLite format 3\x00" + b"\x00" * 64)
    mod = _load_script()
    rc, _out, err = _run_score(mod, directory, capsys)
    _assert_error(rc, err)


def test_buffer_without_samples_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A valid buffer with an empty samples table has nothing to replay."""
    data = build_data_dir(tmp_path / "data", runs=(), captures=(), n_samples=0)
    mod = _load_script()
    rc, _out, err = _run_score(mod, data.path, capsys)
    _assert_error(rc, err)


def test_report_has_no_filesystem_path(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The terminal report never prints where the data sits (D-22)."""
    data = build_default(tmp_path / "data")
    mod = _load_script()
    _rc, out, _err = _run_score(mod, data.path, capsys)
    assert str(tmp_path) not in out
    assert str(data.path) not in out


# --- the copy of the target resolution --------------------------------------


def test_the_local_target_resolution_matches_review_store() -> None:
    """The script's copy resolves every chain exactly as the live function does."""
    from custom_components.powerguesser.review_store import (
        resolve_session_target as live_resolve,
    )

    mod = _load_script()
    devices = {
        "dev-1": {"status": "confirmed"},
        "dev-2": {"status": "retired", "retired_into": "dev-1"},
        "dev-3": {"status": "retired", "retired_into": "dev-2"},
        "dev-4": {"status": "confirmed", "retired_into": "dev-4"},
        "dev-5": {"status": "retired", "retired_into": "dev-2"},
    }
    decisions = {
        "sig-merged": {"status": "open", "merged_into": "sig-linked"},
        "sig-linked": {"status": "open", "device_uuid": "dev-2"},
        "sig-dismissed": {"status": "dismissed"},
        "sig-cyclic": {"status": "open", "merged_into": "sig-cyclic"},
        "sig-loop": {"status": "open", "merged_into": "sig-loop-two"},
        "sig-loop-two": {"status": "open", "merged_into": "sig-loop"},
        "sig-plain": {"status": "open"},
        "sig-dangling": {"status": "open", "device_uuid": "dev-unknown"},
        "sig-dismissed-link": {"status": "open", "device_uuid": "dev-1"},
    }
    cases = [
        {"target_kind": "device", "target_id": "dev-1"},
        {"target_kind": "device", "target_id": "dev-3"},
        {"target_kind": "device", "target_id": "dev-5"},
        {"target_kind": "device", "target_id": "dev-4"},
        {"target_kind": "device", "target_id": "missing"},
        {"target_kind": "device", "target_id": ""},
        {"target_kind": "candidate", "target_id": "sig-merged"},
        {"target_kind": "candidate", "target_id": "sig-dismissed"},
        {"target_kind": "candidate", "target_id": "sig-cyclic"},
        {"target_kind": "candidate", "target_id": "sig-loop"},
        {"target_kind": "candidate", "target_id": "sig-plain"},
        {"target_kind": "candidate", "target_id": "sig-dangling"},
        {"target_kind": "new_device", "target_id": "sig-dismissed-link"},
        {"target_kind": None, "target_id": "sig-plain"},
    ]
    lookup = devices.get
    for record in cases:
        expected = live_resolve(record, decisions, lookup)
        assert mod.resolve_session_target(record, decisions, lookup) == expected, record
    assert live_resolve({"target_kind": "device", "target_id": "dev-3"}, decisions, lookup) == (
        "device",
        "dev-1",
    )
    assert live_resolve({"target_kind": "device", "target_id": "dev-4"}, decisions, lookup) is None


# --- the notes files, groups and off days -----------------------------------

FALSE_RUN = Run(120, 8, 2000.0)
OWNER_MISS = Run(150, 8, 2000.0)


def _noted_directory(root: Path, **kwargs) -> tuple[Any, Path]:
    """One scored device, one program device, one excluded and one off-grid."""
    data = build_data_dir(
        root / "data",
        runs=(HIT_RUN, FALSE_RUN),
        captures=runs_captures((HIT_RUN,)),
        n_samples=200,
        devices={
            DEVICE_UUID: device_record(DEVICE_UUID, DEVICE_NAME),
            PROGRAM_UUID: program_device_record(
                PROGRAM_UUID, "Dishwasher", [(3000.0, 4), (500.0, 3)]
            ),
            GRID_DEVICE_UUID: other_grid_device_record(GRID_DEVICE_UUID, "Fridge"),
            UNCONFIRMED_UUID: device_record(
                UNCONFIRMED_UUID, "Ghost", status="candidate"
            ),
        },
        **kwargs,
    )
    write_notes(
        data.path,
        exclude={"Dishwasher": "no captures yet"},
        runs=[
            {
                "device": DEVICE_NAME,
                "start": iso(data.grid_ms(OWNER_MISS.start_i)),
                "end": iso(data.grid_ms(OWNER_MISS.last_high_i())),
            }
        ],
        periods=[
            {
                "device": DEVICE_NAME,
                "start": iso(data.grid_ms(110)),
                "end": iso(data.grid_ms(140)),
                "kind": "off",
            }
        ],
    )
    return data, data.path


def test_an_off_day_a_missed_run_and_n_a_reach_the_report(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A planted off day, a planted missed run and a refused figure."""
    data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    rc, out, err = _run_score(mod, directory, capsys)

    assert rc == 0, err
    assert "n/a" in out  # the hit-rate limit is refused below ten clear runs
    assert "1 detections, " in out  # the off day carries the false detection
    assert (
        f"missed: {iso(data.grid_ms(OWNER_MISS.start_i))} - "
        f"{iso(data.grid_ms(OWNER_MISS.last_high_i()))}" in out
    )
    assert "excluded: no captures yet" in out
    assert "another grid than the replayed" in out


def test_every_confirmed_device_appears_once_with_a_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A row per scored device, a named reason for every other confirmed one."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    rc, out, err = _run_score(mod, directory, capsys)

    assert rc == 0, err
    assert f"Not scored (2)" in out
    assert "Fridge" in out and "Dishwasher" in out
    # The unconfirmed record appears nowhere at all.
    assert "Ghost" not in out
    assert out.count(f"({DEVICE_UUID})") == 1


def test_a_confirmed_device_without_captures_still_gets_a_row(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """An excluded device is not scored, but one without captures still is."""
    data = build_data_dir(
        tmp_path / "data",
        runs=(HIT_RUN,),
        captures=runs_captures((HIT_RUN,)),
        n_samples=200,
        devices={
            DEVICE_UUID: device_record(DEVICE_UUID, DEVICE_NAME),
            PROGRAM_UUID: program_device_record(
                PROGRAM_UUID, "Dishwasher", [(3000.0, 4), (500.0, 3)]
            ),
        },
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert "Dishwasher" in out
    assert "0 known runs, no known runs" in out
    assert "Not scored (0)" in out


def test_a_run_beside_an_outage_is_grouped_as_beside_outage(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-02: a gap two samples before the rise keeps the run out of the clear set."""
    run = Run(30, 8, 2000.0)
    data = build_data_dir(
        tmp_path / "data",
        runs=(run,),
        captures=runs_captures((run,)),
        n_samples=200,
        gaps=[(28, 1)],
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert "beside outage: 1 runs, overlap: 0 runs" in out
    assert "1 known runs, no clear runs" in out


def test_two_runs_on_the_same_data_print_the_same_bytes(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The tool is deterministic: the same inputs give the same report."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    first = _run_score(mod, directory, capsys)
    second = _run_score(mod, directory, capsys)

    assert first[0] == second[0] == 0
    assert first[1] == second[1]
    assert first[2] == second[2] == ""


def test_a_draft_line_changes_no_figure(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-11: an unconfirmed line is never scored."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    _rc, before, _err = _run_score(mod, directory, capsys)

    notes = notes_dir(directory)
    with (notes / "known-runs.csv").open("a", encoding="utf-8") as handle:
        handle.write(
            f"draft,{DEVICE_NAME},2026-06-01T03:00:00+00:00,"
            "2026-06-01T03:10:00+00:00,,\n"
        )
    _rc, after, _err = _run_score(mod, directory, capsys)
    assert before == after


def test_a_missing_settings_file_scores_from_the_first_sample(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Without settings.json the start is the first sample and the header says so."""
    data = build_data_dir(
        tmp_path / "data", runs=(HIT_RUN,), captures=runs_captures((HIT_RUN,)), n_samples=200
    )
    write_notes(data.path, write_settings=False, write_runs=False, write_periods=False)
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert "(first sample)" in out


def test_a_scoring_start_excludes_earlier_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-28: only runs from the configured start on are scored."""
    runs = (HIT_RUN, Run(150, 8, 2000.0))
    data = build_data_dir(
        tmp_path / "data",
        runs=runs,
        captures=runs_captures(runs),
        n_samples=200,
    )
    write_notes(
        data.path,
        score_from=iso(data.grid_ms(100), offset_minutes=60),
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert "(settings.json)" in out
    assert "1 known runs, 1 of 1 clear runs detected" in out


# --- refusals of the notes files --------------------------------------------


def _refused(tmp_path: Path, capsys: pytest.CaptureFixture, **notes: Any) -> str:
    data, directory = _noted_directory(tmp_path)
    write_notes(directory, **notes)
    mod = _load_script()
    rc, out, err = _run_score(mod, directory, capsys)
    _assert_error(rc, err)
    assert out == ""
    return err.strip()


@pytest.mark.parametrize(
    ("runs_text", "expected"),
    [
        (
            "status,device,start,end,group,source\n"
            "confirmed,Washer,2026-06-01T01:00:00,2026-06-01T01:10:00,,\n",
            "line 2: ",
        ),
        (
            "status,device,start,end,group,source\n"
            "confirmed,Washer,2026-06-01T01:10:00+00:00,2026-06-01T01:00:00+00:00,,\n",
            "line 2: the end is not after the start",
        ),
        (
            "status,device,start,end,group,source\n"
            "maybe,Washer,2026-06-01T01:00:00+00:00,2026-06-01T01:10:00+00:00,,\n",
            "line 2: unknown status",
        ),
        (
            "status,device,start,end,group,source\n"
            "confirmed,Washer,2026-06-01T01:00:00+00:00,2026-06-01T01:10:00+00:00,twin,\n",
            "line 2: unknown group",
        ),
        (
            "status,device,start,end,group,source\n"
            "confirmed,Ghost,2026-06-01T01:00:00+00:00,2026-06-01T01:10:00+00:00,,\n",
            "line 2: 'Ghost' is not a confirmed device",
        ),
    ],
)
def test_a_bad_known_runs_line_is_refused_with_its_line(
    tmp_path: Path, capsys: pytest.CaptureFixture, runs_text: str, expected: str
) -> None:
    """Every bad line of known-runs.csv is refused, naming its line."""
    err = _refused(tmp_path, capsys, runs_text=runs_text)
    assert "known-runs.csv" in err
    assert expected in err


@pytest.mark.parametrize(
    ("periods_text", "expected"),
    [
        (
            "device,start,end,kind\n"
            "Washer,2026-06-01T01:00:00+00:00,2026-06-01T02:00:00+00:00,sometimes\n",
            "line 2: unknown kind",
        ),
        (
            "device,start,end,kind\n"
            "Ghost,2026-06-01T01:00:00+00:00,2026-06-01T02:00:00+00:00,off\n",
            "line 2: 'Ghost' is not a confirmed device",
        ),
        (
            "device,start,end,kind\n"
            "Washer,2026-06-01T02:00:00+00:00,2026-06-01T01:00:00+00:00,off\n",
            "line 2: the end is not after the start",
        ),
        (
            "device,start,end,kind\n"
            "Washer,2026-06-01T01:00:00+00:00,2026-06-01T03:00:00+00:00,off\n"
            "Washer,2026-06-01T02:00:00+00:00,2026-06-01T04:00:00+00:00,off\n",
            "line 3: this period overlaps another period",
        ),
    ],
)
def test_a_bad_known_periods_line_is_refused_with_its_line(
    tmp_path: Path, capsys: pytest.CaptureFixture, periods_text: str, expected: str
) -> None:
    """Every bad line of known-periods.csv is refused, naming its line."""
    err = _refused(
        tmp_path, capsys, runs_text="status,device,start,end,group,source\n", periods_text=periods_text
    )
    assert "known-periods.csv" in err
    assert expected in err


def test_a_confirmed_run_inside_an_off_period_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A run and an off period over the same time contradict each other."""
    err = _refused(
        tmp_path,
        capsys,
        runs_text=(
            "status,device,start,end,group,source\n"
            "confirmed,Washer,2026-06-01T01:00:00+00:00,2026-06-01T01:05:00+00:00,,\n"
        ),
        periods_text=(
            "device,start,end,kind\n"
            f"Washer,{iso(START_MS + 110 * STEP_MS)},{iso(START_MS + 140 * STEP_MS)},off\n"
        ),
    )
    assert "inside an off period" in err


def test_an_exclude_entry_without_a_reason_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-14: every excluded device carries its reason."""
    err = _refused(tmp_path, capsys, exclude={"Dishwasher": ""})
    assert "has no reason" in err


def test_an_exclude_entry_for_an_unknown_device_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """An exclude name that is no confirmed device is a typo, not a silence."""
    err = _refused(tmp_path, capsys, exclude={"Nobody": "not a device"})
    assert "'Nobody' is not a confirmed device" in err


# --- listed runs that only repeat the tool's own detections ------------------

_UNVERIFIED_REASON = "listed runs are the tool's own detections"
OFF_RUN = Run(170, 8, 2000.0)


def _listed(data: Any, run: Run, source: str) -> dict[str, str]:
    """One confirmed line of the run list for ``run``, with its ``source`` cell."""
    return {
        "device": DEVICE_NAME,
        "start": iso(data.grid_ms(run.start_i)),
        "end": iso(data.grid_ms(run.last_high_i())),
        "source": source,
    }


def _unverified_settings() -> str:
    return json.dumps({"unverified_runs": {DEVICE_NAME: _UNVERIFIED_REASON}})


def test_unverified_runs_leave_the_scores_and_are_named(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A self-made line and its complete period judge nothing; an off day still does."""
    data = build_data_dir(
        tmp_path / "data", runs=(HIT_RUN, FALSE_RUN, OFF_RUN), n_samples=240
    )
    notes: dict[str, Any] = {
        "runs": [_listed(data, HIT_RUN, "detection")],
        "periods": [
            {
                "device": DEVICE_NAME,
                "start": iso(data.grid_ms(5)),
                "end": iso(data.grid_ms(140)),
                "kind": "complete",
            },
            {
                "device": DEVICE_NAME,
                "start": iso(data.grid_ms(160)),
                "end": iso(data.grid_ms(200)),
                "kind": "off",
            },
        ],
    }

    # Without the entry: the line counts and nothing new is written or printed.
    write_notes(data.path, **notes)
    mod, before, _path = _run_totals(tmp_path, data.path, capsys)
    _rc, before_text, _err = _run_score(mod, data.path, capsys)
    listed = before["rows"]["live"]["devices"][DEVICE_NAME]
    assert "unverified_runs" not in before
    assert "Unverified runs" not in before_text
    assert listed["runs"]["clear"] == 1
    assert listed["known_period_detections"] == 3
    assert listed["known_period_false"] == 2

    write_notes(data.path, settings_text=_unverified_settings(), **notes)
    mod, payload, path = _run_totals(tmp_path, data.path, capsys)
    rc, text, err = _run_score(mod, data.path, capsys)

    assert rc == 0, err
    assert payload["unverified_runs"] == {
        DEVICE_NAME: {"reason": _UNVERIFIED_REASON, "runs": 1, "complete_periods": 1}
    }
    device = payload["rows"]["live"]["devices"][DEVICE_NAME]
    assert device["runs"] == {"clear": 0, "beside_outage": 0, "overlap": 0}
    assert device["hit_vector"] == ""
    # Only the off period judges, and what starts inside it is still false.
    assert device["known_period_detections"] == 1
    assert device["known_period_false"] == 1
    assert device["off_days"][0]["detections"] == 1
    pooled = payload["rows"]["live"]["pooled"]
    assert pooled["runs"]["clear"] == 0
    assert pooled["known_period_detections"] == 1
    assert pooled["false_detections"] == 1
    # What was detected does not change, only what it is judged against.
    assert device["detections"] == listed["detections"]
    assert device["energy_wh"] == listed["energy_wh"]

    assert "Unverified runs left out (1)" in text
    assert (
        f"  {DEVICE_NAME}: {_UNVERIFIED_REASON} (1 runs, 1 complete periods)" in text
    )
    assert text.index("Not scored (") < text.index("Unverified runs left out")
    assert "0 known runs, no known runs" in text
    totals_text = path.read_text(encoding="utf-8")
    assert ENTITY_WASHER not in totals_text
    assert iso(data.grid_ms(HIT_RUN.start_i)) not in totals_text


def test_a_real_run_of_an_unverified_device_still_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Captures and lines of any source but ``detection`` stay ground truth."""
    runs = tuple(Run(start, 8, 2000.0) for start in (30, 80, 130, 180, 230))
    captured, owner, from_capture, unclaimed, detected = runs
    data = build_data_dir(
        tmp_path / "data",
        runs=runs,
        captures=runs_captures((captured,)),
        n_samples=300,
    )
    write_notes(
        data.path,
        settings_text=_unverified_settings(),
        runs=[
            _listed(data, owner, "owner"),
            _listed(data, from_capture, "capture"),
            _listed(data, unclaimed, "unclaimed"),
            _listed(data, detected, "detection"),
        ],
    )
    _mod, payload, _path = _run_totals(tmp_path, data.path, capsys)

    device = payload["rows"]["live"]["devices"][DEVICE_NAME]
    assert device["runs"]["clear"] == 4
    assert device["hits"]["clear"] == 4
    assert payload["unverified_runs"][DEVICE_NAME]["runs"] == 1
    assert payload["unverified_runs"][DEVICE_NAME]["complete_periods"] == 0


def test_an_unverified_entry_needs_a_reason_and_a_confirmed_device(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The entry is checked like an ``exclude`` entry: a typo is never a silence."""

    def refused(folder: str, table: object) -> str:
        text = json.dumps({"unverified_runs": table})
        return _refused(tmp_path / folder, capsys, settings_text=text)

    assert (
        f"the unverified_runs entry '{DEVICE_NAME}' has no reason"
        in refused("blank", {DEVICE_NAME: "  "})
    )
    assert "'Nobody' is not a confirmed device" in refused(
        "unknown", {"Nobody": "not a device"}
    )
    assert "unverified_runs must be an object" in refused("list", [DEVICE_NAME])


# --- draft (D-11) -----------------------------------------------------------


def _run_draft(
    mod: Any, data_dir: Path, device: str, start: str, end: str, capsys: pytest.CaptureFixture
) -> tuple[int, str, str]:
    rc = mod.main(
        [
            "draft",
            "--data-dir",
            str(data_dir),
            "--device",
            device,
            "--start",
            start,
            "--end",
            end,
        ]
    )
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _data_lines(directory: Path) -> list[str]:
    path = notes_dir(directory) / "known-runs.csv"
    text = path.read_text(encoding="utf-8")
    return [line for line in text.splitlines() if line.strip()][1:]


def test_draft_writes_three_kinds_of_lines_in_time_order(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A capture, a detection and an unclaimed switch-on, in time order (D-11)."""
    runs = (HIT_RUN, Run(60, 8, 2000.0), Run(120, 8, 1200.0))
    data = build_data_dir(
        tmp_path / "data",
        runs=runs,
        captures=runs_captures((HIT_RUN,)),
        n_samples=200,
    )
    write_notes(data.path, write_runs=False)
    mod = _load_script()
    rc, out, err = _run_draft(
        mod, data.path, DEVICE_NAME, iso(data.grid_ms(0)), iso(data.grid_ms(199)), capsys
    )

    assert rc == 0, err
    assert "capture" in out and "unclaimed" in out and " W" in out
    cells = [line.split(",") for line in _data_lines(data.path)]
    assert [row[5] for row in cells] == ["capture", "detection", "unclaimed"]
    assert [row[2] for row in cells] == sorted(row[2] for row in cells)


def test_a_draft_line_changes_no_figure_and_a_confirmed_one_does(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Unconfirmed lines are never scored; confirming one adds exactly its run (D-11)."""
    runs = (HIT_RUN, Run(60, 8, 2000.0))
    data = build_data_dir(
        tmp_path / "data",
        runs=runs,
        captures=runs_captures((HIT_RUN,)),
        n_samples=200,
    )
    write_notes(data.path, write_runs=False)
    mod = _load_script()
    _rc, before, _err = _run_score(mod, data.path, capsys)
    _run_draft(
        mod, data.path, DEVICE_NAME, iso(data.grid_ms(0)), iso(data.grid_ms(199)), capsys
    )
    _rc, after, _err = _run_score(mod, data.path, capsys)

    assert before == after

    path = notes_dir(data.path) / "known-runs.csv"
    detection = next(
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.endswith("detection")
    )
    cells = detection.split(",")
    start_iso, end_iso = cells[2], cells[3]
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            detection, detection.replace("draft,", "confirmed,", 1)
        ),
        encoding="utf-8",
    )
    _rc, confirmed, _err = _run_score(mod, data.path, capsys)

    assert confirmed != after
    assert f"clear  {start_iso} - {end_iso}  hit" in confirmed


def test_drafting_twice_keeps_an_edited_line_byte_for_byte(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A second draft of the same period adds nothing and leaves the edits (D-11)."""
    runs = (HIT_RUN, Run(60, 8, 2000.0))
    data = build_data_dir(
        tmp_path / "data", runs=runs, captures=runs_captures((HIT_RUN,)), n_samples=200
    )
    write_notes(data.path, write_runs=False)
    mod = _load_script()
    _run_draft(
        mod, data.path, DEVICE_NAME, iso(data.grid_ms(0)), iso(data.grid_ms(199)), capsys
    )
    path = notes_dir(data.path) / "known-runs.csv"
    edited = path.read_text(encoding="utf-8").replace("draft,", "confirmed,", 1)
    path.write_text(edited, encoding="utf-8")

    rc, _out, err = _run_draft(
        mod, data.path, DEVICE_NAME, iso(data.grid_ms(0)), iso(data.grid_ms(199)), capsys
    )

    assert rc == 0, err
    assert path.read_text(encoding="utf-8") == edited


def test_a_switch_on_without_a_switch_off_is_drafted_with_an_empty_end(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """An open rise is proposed with no end; confirming it without one is refused."""
    runs = (HIT_RUN, Run(190, 9, 1200.0))
    data = build_data_dir(
        tmp_path / "data", runs=runs, captures=runs_captures((HIT_RUN,)), n_samples=200
    )
    write_notes(data.path, write_runs=False)
    mod = _load_script()
    rc, _out, err = _run_draft(
        mod, data.path, DEVICE_NAME, iso(data.grid_ms(0)), iso(data.grid_ms(199)), capsys
    )
    assert rc == 0, err

    path = notes_dir(data.path) / "known-runs.csv"
    open_line = next(
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.endswith("unclaimed")
    )
    assert open_line.split(",")[3] == ""
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            open_line, open_line.replace("draft,", "confirmed,", 1)
        ),
        encoding="utf-8",
    )

    _rc, out, err = _run_score(mod, data.path, capsys)
    _assert_error(_rc, err)
    assert "known-runs.csv line 3:" in err
    assert "needs an end" in err
    assert out == ""


def test_an_unknown_draft_device_lists_the_known_names(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """An unknown name ends with exit 1 and the known names (D-11)."""
    data = build_default(tmp_path / "data")
    mod = _load_script()
    rc, out, err = _run_draft(
        mod, data.path, "Nobody", iso(data.grid_ms(0)), iso(data.grid_ms(199)), capsys
    )
    _assert_error(rc, err)
    assert DEVICE_NAME in err
    assert out == ""


def test_a_data_directory_inside_the_repo_is_refused_by_draft(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-22: a data directory inside the repository is refused before any write."""
    inside = _REPO_ROOT / ".planning" / "tmp-replay-draft"
    inside.mkdir(parents=True, exist_ok=True)
    try:
        mod = _load_script()
        rc = mod.main(
            [
                "draft",
                "--data-dir",
                str(inside),
                "--device",
                DEVICE_NAME,
                "--start",
                "2026-06-01T00:00:00+00:00",
                "--end",
                "2026-06-01T01:00:00+00:00",
            ]
        )
        captured = capsys.readouterr()
        _assert_error(rc, captured.err)
        assert "inside the repository" in captured.err
    finally:
        shutil.rmtree(inside, ignore_errors=True)


# --- reports, totals, compare and offsets (Task 2) --------------------------


def _run_totals(
    tmp_path: Path, directory: Path, capsys: pytest.CaptureFixture, *extra: str
) -> tuple[Any, dict[str, Any], Path]:
    """Run ``score --totals`` and return the module, the payload and the path."""
    mod = _load_script()
    path = tmp_path / "totals.json"
    rc = mod.main(
        ["score", "--data-dir", str(directory), "--totals", str(path), *extra]
    )
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    return mod, json.loads(path.read_text(encoding="utf-8")), path


def test_totals_hold_a_named_row_per_device_and_none_of_the_private_data(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-23: the totals carry real names and figures, and no run time or id."""
    data, directory = _noted_directory(tmp_path)
    _mod, payload, path = _run_totals(tmp_path, directory, capsys)

    allowed = {
        "schema",
        "code",
        "versions",
        "buffer_sha256",
        "devices_sha256",
        "run_list_sha256",
        "periods_sha256",
        "settings",
        "confirmed_devices",
        "not_scored",
        "rows",
        "spread",
        "variant",
    }
    assert set(payload) <= allowed
    assert set(payload["rows"]) == {"live", "learning residual"}
    live = payload["rows"]["live"]
    assert DEVICE_NAME in live["devices"]
    # Every confirmed device is scored or named with its reason.
    assert "Dishwasher" in payload["not_scored"]
    assert "Fridge" in payload["not_scored"]
    assert payload["settings"]["grid_s"] == GRID_S
    device = live["devices"][DEVICE_NAME]
    assert set(device["off_days"][0]) == {"day", "detections", "energy_wh"}
    assert device["off_days"][0]["day"] == 1

    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_WASHER):
        assert token not in text
    for run in (HIT_RUN, FALSE_RUN):
        assert iso(data.grid_ms(run.start_i)) not in text
        assert str(data.grid_ms(run.start_i)) not in text


def test_totals_carry_unknown_entries_per_device_counts_only(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """DET-11: each device row carries its unknown-entry reason tally (counts only)."""
    # A gap longer than GAP_HOLD_STEPS before an OFF device's next high sample:
    # the D-31 post-gap check puts the device into unknown via the post_gap path.
    data = build_data_dir(
        tmp_path / "data",
        runs=(Run(31, 8, 2000.0),),
        n_samples=80,
        gaps=[(29, 3)],
    )
    write_notes(data.path, write_runs=False)
    _mod, payload, _path = _run_totals(tmp_path, data.path, capsys, "--relearn")

    for row in ("live", "learning residual", "re-learned"):
        entries = payload["rows"][row]["devices"][DEVICE_NAME]["unknown_entries"]
        assert isinstance(entries, dict)
        assert all(
            isinstance(reason, str) and isinstance(count, int) and count > 0
            for reason, count in entries.items()
        )
    live = payload["rows"]["live"]["devices"][DEVICE_NAME]["unknown_entries"]
    assert live.get("post_gap") == 1


def test_totals_are_deterministic(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Two runs over the same inputs write byte-identical totals (RPL-03)."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    for path in (first, second):
        rc = mod.main(["score", "--data-dir", str(directory), "--totals", str(path)])
        capsys.readouterr()
        assert rc == 0
    assert first.read_bytes() == second.read_bytes()


def test_score_refuses_a_data_directory_inside_the_repo(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-22: a data directory inside the repository is refused before any copy."""
    inside = _REPO_ROOT / ".planning" / "tmp-replay-score"
    inside.mkdir(parents=True, exist_ok=True)
    try:
        mod = _load_script()
        rc = mod.main(["score", "--data-dir", str(inside)])
        captured = capsys.readouterr()
        _assert_error(rc, captured.err)
        assert "inside the repository" in captured.err
        assert captured.out == ""
    finally:
        shutil.rmtree(inside, ignore_errors=True)


def test_compare_of_a_file_with_its_own_twin_is_all_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """RPL-03: the same result compared with itself differs by nothing."""
    _data, directory = _noted_directory(tmp_path)
    mod, _payload, path = _run_totals(tmp_path, directory, capsys)

    rc = mod.main(["compare", str(path), str(path)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "hits clear +0" in out
    assert "energy_wh +0.000" in out
    assert "+1" not in out and "-1" not in out
    assert "additional versions" not in out


def test_compare_refuses_a_result_with_other_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-24: a differing buffer, run list or settings is refused and named."""
    _data, directory = _noted_directory(tmp_path)
    mod, payload, path = _run_totals(tmp_path, directory, capsys)
    other = json.loads(json.dumps(payload))
    other["buffer_sha256"] = {"buffer.sqlite": "0" * 64}
    other_path = tmp_path / "other.json"
    other_path.write_text(json.dumps(other), encoding="utf-8")

    rc = mod.main(["compare", str(path), str(other_path)])
    captured = capsys.readouterr()

    _assert_error(rc, captured.err)
    assert "buffer_sha256" in captured.err


def test_compare_names_a_device_only_one_side_has(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A device only one side carries shows as '-' on the other (RPL-03)."""
    base = {
        "rows": {
            "live": {
                "devices": {"A": {"hits": {"clear": 1}, "energy_wh": 1.0}},
                "pooled": {"hits": {"clear": 1}},
            }
        },
        "buffer_sha256": {},
        "run_list_sha256": "x",
        "periods_sha256": "y",
        "settings": {},
        "versions": {"policy": "active", "devices": {}},
    }
    other = json.loads(json.dumps(base))
    other["rows"]["live"]["devices"] = {"B": {"hits": {"clear": 2}, "energy_wh": 2.0}}
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    first.write_text(json.dumps(base), encoding="utf-8")
    second.write_text(json.dumps(other), encoding="utf-8")

    mod = _load_script()
    text = mod._compare(str(first), str(second))

    assert "B: - -> 2 hits" in text
    assert "A: 1 hits -> -" in text


def test_compare_shows_a_later_hit_with_its_sign(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A later file with one more hit shows +1 (RPL-03)."""
    base = {
        "rows": {
            "live": {
                "devices": {"A": {"hits": {"clear": 1}, "energy_wh": 1.0}},
                "pooled": {"hits": {"clear": 1}},
            }
        },
        "buffer_sha256": {},
        "run_list_sha256": "x",
        "periods_sha256": "y",
        "settings": {},
        "versions": {"policy": "active", "devices": {}},
    }
    other = json.loads(json.dumps(base))
    other["rows"]["live"]["devices"]["A"]["hits"]["clear"] = 2
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    first.write_text(json.dumps(base), encoding="utf-8")
    second.write_text(json.dumps(other), encoding="utf-8")

    mod = _load_script()
    text = mod._compare(str(first), str(second))

    assert "hits clear +1" in text


def _two_files(tmp_path: Path, earlier: dict, later: dict) -> str:
    """``compare`` of two hand-written result files with one device "A"."""
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    for path, device in ((first, earlier), (second, later)):
        path.write_text(
            json.dumps(
                {
                    "rows": {
                        "live": {
                            "devices": {"A": device},
                            "pooled": {"hits": {"clear": 1}},
                        }
                    },
                    "buffer_sha256": {},
                    "run_list_sha256": "x",
                    "periods_sha256": "y",
                    "settings": {},
                    "versions": {"policy": "active", "devices": {}},
                }
            ),
            encoding="utf-8",
        )
    return _load_script()._compare(str(first), str(second))


def test_compare_shows_the_settled_runs_against_a_file_without_the_key(
    tmp_path: Path,
) -> None:
    """26.1 D-16: an older file has no "settled" key and reads as 0."""
    older = {"hits": {"clear": 1}, "energy_wh": 1.0, "detections": {"verified": 1}}
    newer = {
        "hits": {"clear": 1},
        "energy_wh": 3.0,
        "detections": {"verified": 1, "settled": 2},
    }

    assert "  A: settled at the switch-off: 0 -> 2" in _two_files(
        tmp_path, older, newer
    )
    assert "  A: settled at the switch-off: 2 -> 0" in _two_files(
        tmp_path, newer, older
    )


def test_compare_prints_no_settled_line_when_both_sides_are_zero(
    tmp_path: Path,
) -> None:
    """26.1 D-16: no settled run on either side, no line."""
    older = {"hits": {"clear": 1}, "energy_wh": 1.0, "detections": {"verified": 1}}
    newer = {
        "hits": {"clear": 1},
        "energy_wh": 1.0,
        "detections": {"verified": 1, "settled": 0},
    }

    assert "settled" not in _two_files(tmp_path, older, newer)


def test_latency_has_no_value_for_a_run_hit_by_a_settled_detection() -> None:
    """26.1 D-16: a settled run is known only at its end; it is not "late"."""
    mod = _load_script()
    runs = [KnownRun("d", 0, 600_000), KnownRun("d", 3_000_000, 3_600_000)]
    verified = Detection("d", 0, 30_000, 600_000, 10.0, "verified")
    settled = Detection("d", 3_000_000, 3_630_000, 3_630_000, 10.0, "settled")

    def _figures(detections: list) -> dict:
        scored = score(
            runs_by_device={"d": runs},
            detections_by_device={"d": detections},
            padding=30_000,
            names={"d": "A"},
        )
        return mod._latency_figures(SimpleNamespace(step_ms=30_000, scored=scored))

    mixed = _figures([verified, settled])
    assert mixed["devices"]["A"] == {
        "median": 1.0,
        "largest": 1.0,
        "runs": [1.0, None],
    }
    assert mixed["pooled"] == {"median": 1.0, "largest": 1.0}

    alone = _figures([settled])
    assert alone["devices"]["A"] == {
        "median": None,
        "largest": None,
        "runs": [None, None],
    }
    assert alone["pooled"] == {"median": None, "largest": None}


def test_compare_of_a_missing_or_foreign_file_exits_1(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A missing or non-replay file is refused with a message (RPL-03)."""
    _data, directory = _noted_directory(tmp_path)
    mod, _payload, path = _run_totals(tmp_path, directory, capsys)

    rc = mod.main(["compare", str(tmp_path / "nope.json"), str(path)])
    captured = capsys.readouterr()
    _assert_error(rc, captured.err)
    assert "no such file" in captured.err

    foreign = tmp_path / "foreign.json"
    foreign.write_text(json.dumps({"hello": "world"}), encoding="utf-8")
    rc = mod.main(["compare", str(foreign), str(path)])
    captured = capsys.readouterr()
    _assert_error(rc, captured.err)
    assert "not a replay result" in captured.err


def test_offsets_prints_only_the_histogram_and_writes_no_report(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-03: offsets prints the histogram and no hit count, rate or detection."""
    data = build_default(tmp_path / "data")
    mod = _load_script()
    rc = mod.main(["offsets", "--data-dir", str(data.path)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "rise:" in out and "fall:" in out
    lowered = out.lower()
    for word in ("hit", "detect", "rate"):
        assert word not in lowered
    assert not (notes_dir(data.path) / "reports").exists()


def test_the_learning_residual_is_a_labelled_second_row(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-21: the learning residual is a second row, never the terminal bar."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, _path = _run_totals(tmp_path, directory, capsys)
    capsys.readouterr()
    mod = _load_script()
    rc = mod.main(["score", "--data-dir", str(directory)])
    out = capsys.readouterr().out

    assert rc == 0
    assert "learning residual" in payload["rows"]
    assert "devices" in payload["rows"]["learning residual"]
    assert "pooled" in payload["rows"]["learning residual"]
    assert "learning residual" not in out


def test_a_history_schedule_follows_the_accepted_times(tmp_path: Path) -> None:
    """D-27: before the first accepted_at nothing is modelled; then the version jumps."""
    mod = _load_script()
    devices = {
        "d1": {
            "status": "confirmed",
            "active_v": 2,
            "versions": [
                {
                    "v": 1,
                    "artefact": washed_artefact(),
                    "accepted_at": "2026-06-01T00:00:00Z",
                },
                {
                    "v": 2,
                    "artefact": washed_artefact(),
                    "accepted_at": "2026-06-02T00:00:00Z",
                },
            ],
        }
    }

    class _Fake:
        pass

    fake = _Fake()
    fake.devices = devices
    base = mod.compile_model_set(devices, GRID_S)
    schedule = mod._history_schedule(fake, GRID_S, base)

    assert schedule[0][1].models == ()
    assert len(schedule) == 3
    assert schedule[0][1].threshold_w == base.threshold_w
    assert all(len(item[1].models) == 1 for item in schedule[1:])
    assert all(item[1].threshold_w == base.threshold_w for item in schedule)


def test_spread_adds_the_extremes_of_the_off_day_count(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-25: --spread records the smallest and largest off-day count."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    path = tmp_path / "totals.json"
    rc = mod.main(["score", "--data-dir", str(directory), "--spread", "--totals", str(path)])
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["spread"]["min_off_day"] <= payload["spread"]["max_off_day"]
    assert payload["spread"]["shifts"] == [-3.0, -1.0, 1.0, 3.0]
    assert captured.err.count("replay pass") >= 4


# --- the re-learned row, variant, hit vectors and flip counts (Phase 26) ----


def test_totals_name_their_variant_and_keep_todays_keys_without_relearn(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-15: the variant sits top level; without --relearn no re-learned row exists."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, _path = _run_totals(tmp_path, directory, capsys)

    assert payload["variant"] == {
        "relearn": False,
        "corrected": False,
        "legacy_phase_read": "first",
        "plug_rule": "current",
        "publish_rule": _mod.LIVE_PUBLISH_RULE,
    }
    assert "relearn" not in payload
    assert "corrected" not in payload
    assert set(payload["rows"]) == {"live", "learning residual"}


def test_relearn_adds_the_relearned_row_variant_and_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-24: --relearn writes a re-learned row, counts only and no private data."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, path = _run_totals(tmp_path, directory, capsys, "--relearn")

    assert payload["variant"] == {
        "relearn": True,
        "corrected": False,
        "legacy_phase_read": "first",
        "plug_rule": "current",
        "publish_rule": _mod.LIVE_PUBLISH_RULE,
    }
    assert set(payload["rows"]) == {"live", "learning residual", "re-learned"}
    rel = payload["rows"]["re-learned"]
    assert DEVICE_NAME in rel["devices"]
    # The program device kept its stored version and the other-grid device stays
    # unmodelled in the re-learned row exactly as in the live row.
    assert "Dishwasher" not in rel["devices"]
    assert "Fridge" not in rel["devices"]
    info = payload["relearn"]
    assert info["grid_assumed"] is False
    assert info["regridded"] == 0
    assert info["kept"]["Dishwasher"] == "not_switched"
    stats = info["devices"][DEVICE_NAME]
    assert set(stats) == {"n_union", "states_refitted", "phase_check_dropped"}
    assert stats["n_union"] >= 1

    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_WASHER):
        assert token not in text
    for run in (HIT_RUN, FALSE_RUN, OWNER_MISS):
        assert iso(_data.grid_ms(run.start_i)) not in text
        assert str(_data.grid_ms(run.start_i)) not in text


def test_relearn_records_the_grid_as_assumed_without_stored_medians(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """A copy with no stored medians runs on the assumed 30 s grid (D-24)."""
    devices = {
        DEVICE_UUID: device_record(
            DEVICE_UUID, DEVICE_NAME, artefact=washed_artefact(grid_s=30)
        )
    }
    data = build_default(
        tmp_path / "data", grid_s=30, profile_median_s=0.0055, devices=devices
    )
    mod = _load_script()
    path = tmp_path / "totals.json"
    rc = mod.main(
        ["score", "--data-dir", str(data.path), "--relearn", "--totals", str(path)]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["relearn"]["grid_assumed"] is True
    assert payload["relearn"]["regridded"] == 0
    assert "re-learned" in payload["rows"]


def test_relearn_regrids_a_device_stored_on_another_grid_and_counts_it(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """DET-13 (D-24): --relearn stamps the measured replay grid on an other-grid device.

    The same-grid device is not counted; only the device whose stored grid
    differs and whose re-fitted artefact took the replay grid is in regridded.
    """
    runs = (Run(20, 8, 2000.0), Run(60, 8, 2000.0), Run(100, 8, 2000.0))
    devices = {
        DEVICE_UUID: device_record(DEVICE_UUID, DEVICE_NAME),
        GRID_DEVICE_UUID: other_grid_device_record(
            GRID_DEVICE_UUID, "Fridge", grid_s=GRID_S + 1
        ),
    }
    data = build_data_dir(
        tmp_path / "data",
        runs=runs,
        captures=runs_captures(runs),
        n_samples=200,
        devices=devices,
    )
    mod = _load_script()
    path = tmp_path / "totals.json"
    rc = mod.main(
        ["score", "--data-dir", str(data.path), "--relearn", "--totals", str(path)]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["relearn"]["grid_assumed"] is False
    assert payload["relearn"]["regridded"] == 1
    rel = payload["rows"]["re-learned"]["devices"]
    assert DEVICE_NAME in rel
    assert "Fridge" in rel
    assert payload["relearn"]["devices"]["Fridge"]["n_union"] >= 3
    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_WASHER):
        assert token not in text


def test_relearn_regrid_is_skipped_when_the_grid_is_assumed(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """DET-13: without stored medians no grid is passed; an other-grid device stays off."""
    runs = (Run(20, 8, 2000.0), Run(60, 8, 2000.0), Run(100, 8, 2000.0))
    devices = {
        DEVICE_UUID: device_record(
            DEVICE_UUID, DEVICE_NAME, artefact=washed_artefact(grid_s=30)
        ),
        GRID_DEVICE_UUID: other_grid_device_record(
            GRID_DEVICE_UUID, "Fridge", grid_s=31
        ),
    }
    data = build_data_dir(
        tmp_path / "data",
        runs=runs,
        captures=runs_captures(runs),
        n_samples=200,
        grid_s=30,
        profile_median_s=0.0055,
        devices=devices,
    )
    mod = _load_script()
    path = tmp_path / "totals.json"
    rc = mod.main(
        ["score", "--data-dir", str(data.path), "--relearn", "--totals", str(path)]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["relearn"]["grid_assumed"] is True
    assert payload["relearn"]["regridded"] == 0
    assert "Fridge" not in payload["rows"]["re-learned"]["devices"]


def test_legacy_read_switch_records_its_variant_and_reaches_every_detector(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """D-02: --legacy-read either is recorded and passed to every detector the replay builds."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    chain_reads: list[str | None] = []
    detector_reads: list[str | None] = []
    real_chain = mod.LiveChain
    real_detector = mod.OnlineDetector

    def spy_chain(*args: Any, **kwargs: Any) -> Any:
        chain_reads.append(kwargs.get("legacy_phase_read"))
        return real_chain(*args, **kwargs)

    def spy_detector(*args: Any, **kwargs: Any) -> Any:
        detector_reads.append(kwargs.get("legacy_phase_read"))
        return real_detector(*args, **kwargs)

    monkeypatch.setattr(mod, "LiveChain", spy_chain)
    monkeypatch.setattr(mod, "OnlineDetector", spy_detector)

    path = tmp_path / "totals.json"
    rc = mod.main(
        [
            "score",
            "--data-dir",
            str(directory),
            "--legacy-read",
            "either",
            "--totals",
            str(path),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["variant"]["legacy_phase_read"] == "either"
    assert chain_reads and all(value == "either" for value in chain_reads)
    assert detector_reads and all(value == "either" for value in detector_reads)


def test_legacy_read_defaults_to_first_and_accepts_only_first_or_either() -> None:
    """D-02: the CLI defaults to the 0.8.0 read and refuses any other value."""
    mod = _load_script()
    args = mod.build_parser().parse_args(["score", "--data-dir", "somewhere"])
    assert args.legacy_read == "first"
    with pytest.raises(SystemExit):
        mod.build_parser().parse_args(
            ["score", "--data-dir", "somewhere", "--legacy-read", "third"]
        )


def test_the_hit_vector_lists_the_clear_runs_in_order(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-04/D-20: per device and pooled, only 1 and 0 in the frozen run-list order."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, _path = _run_totals(tmp_path, directory, capsys)

    live = payload["rows"]["live"]
    device = live["devices"][DEVICE_NAME]
    # Clear runs in time order: HIT_RUN (hit), OWNER_MISS (missed).
    assert device["hit_vector"] == "10"
    assert live["pooled"]["hit_vector"] == "10"


def _compare_pair(
    tmp_path: Path, left: dict[str, Any], right: dict[str, Any]
) -> str:
    first = tmp_path / "left.json"
    second = tmp_path / "right.json"
    first.write_text(json.dumps(left), encoding="utf-8")
    second.write_text(json.dumps(right), encoding="utf-8")
    mod = _load_script()
    return mod._compare(str(first), str(second))


def test_compare_counts_one_hit_to_miss_flip(tmp_path: Path) -> None:
    """D-04: one run that goes from hit to miss reports exactly 1 hit->miss flip."""
    base = {
        "rows": {
            "live": {
                "devices": {
                    "A": {"hits": {"clear": 2}, "energy_wh": 1.0, "hit_vector": "10"}
                },
                "pooled": {"hits": {"clear": 2}, "hit_vector": "10"},
            }
        },
        "buffer_sha256": {},
        "run_list_sha256": "x",
        "periods_sha256": "y",
        "settings": {},
        "versions": {"policy": "active", "devices": {}},
    }
    other = json.loads(json.dumps(base))
    other["rows"]["live"]["devices"]["A"]["hits"]["clear"] = 1
    other["rows"]["live"]["devices"]["A"]["hit_vector"] = "00"
    other["rows"]["live"]["pooled"]["hits"]["clear"] = 1
    other["rows"]["live"]["pooled"]["hit_vector"] = "00"

    text = _compare_pair(tmp_path, base, other)

    assert text.count("flips hit->miss 1, flips miss->hit 0") == 2
    assert "flips hit->miss 0, flips miss->hit 0" not in text


def test_compare_flips_not_available_without_a_vector(tmp_path: Path) -> None:
    """D-04: a totals file without hit vectors prints flips: not available."""
    base = {
        "rows": {
            "live": {
                "devices": {"A": {"hits": {"clear": 1}, "energy_wh": 1.0}},
                "pooled": {"hits": {"clear": 1}},
            }
        },
        "buffer_sha256": {},
        "run_list_sha256": "x",
        "periods_sha256": "y",
        "settings": {},
        "versions": {"policy": "active", "devices": {}},
    }
    other = json.loads(json.dumps(base))

    text = _compare_pair(tmp_path, base, other)

    assert "flips: not available" in text


# --- stored medians follow the hub's restore rules (GitHub issue #1) --------


def test_medians_of_milliseconds_stored_by_0_8_0_give_the_assumed_grid(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """0.8.0 stored medians of milliseconds for burst sources (GitHub issue #1).

    The hub drops a stored median below 0.5 s, so with no other median it runs on
    the assumed 30 s grid. The replay must do the same instead of a 0 s grid.
    """
    devices = {
        DEVICE_UUID: device_record(
            DEVICE_UUID, DEVICE_NAME, artefact=washed_artefact(grid_s=30)
        )
    }
    data = build_default(
        tmp_path / "data", grid_s=30, profile_median_s=0.0055, devices=devices
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert err == ""
    assert rc == 0
    assert "  grid           : 30 s" in out


# Stored profile modes (D-23 as amended on 2026-12-21, GitHub issue #5).
RR = "re_reporting"
OC = "on_change"


def test_a_slow_on_change_source_does_not_set_the_replay_grid(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """GitHub issue #5: an on-change source changing every ~300 s is held, as live.

    Before 0.8.2 its change cadence set the replay grid (305 s), and no device
    learned on the 32 s grid could be modelled.
    """
    data = build_default(tmp_path / "data", grid_s=GRID_S)
    write_store(
        data.path,
        STORE_PROFILE,
        {
            "sources": {
                ENTITY_GRID: {"median_s": 32.0, "p90_s": 33.0, "mode": OC},
                ENTITY_SOLAR: {"median_s": 305.3, "p90_s": 327.0, "mode": OC},
                ENTITY_BATTERY: {"median_s": 299.7, "p90_s": 320.0, "mode": OC},
            }
        },
    )
    mod = _load_script()
    rc, out, err = _run_score(mod, data.path, capsys)

    assert err == ""
    assert rc == 0
    assert f"  grid           : {GRID_S} s" in out


def test_stored_medians_drop_what_no_source_can_have(tmp_path: Path) -> None:
    """A stored median below 0.5 s is dropped; exactly 0.5 s is a real one."""
    write_store(
        tmp_path,
        STORE_PROFILE,
        {
            "sources": {
                ENTITY_GRID: {"median_s": 0.0055, "p90_s": 0.0095, "mode": "re_reporting"},
                ENTITY_SOLAR: {"median_s": 0.5, "p90_s": 0.6, "mode": "on_change"},
                ENTITY_BATTERY: {"median_s": 0.499, "p90_s": 0.6, "mode": "on_change"},
            }
        },
    )
    mod = _load_script()

    assert mod._stored_medians(tmp_path) == {ENTITY_SOLAR: 0.5}


@pytest.mark.parametrize(
    ("stored", "grid_s"),
    [
        pytest.param({ENTITY_SOLAR: (0.5, OC)}, 1, id="at-least-1s"),
        pytest.param(
            {ENTITY_SOLAR: (0.5, OC), ENTITY_BATTERY: (1.2, OC)}, 1, id="largest"
        ),
        pytest.param({ENTITY_SOLAR: (32.0, OC)}, GRID_S, id="real"),
        pytest.param({}, 30, id="assumed"),
        pytest.param(
            {ENTITY_GRID: (7.0, RR), ENTITY_SOLAR: (30.1, RR), ENTITY_BATTERY: (305.3, OC)},
            30,
            id="issue-5-slow-on-change-held",
        ),
        pytest.param(
            {ENTITY_GRID: (50.0, RR), ENTITY_BATTERY: (305.3, OC)},
            50,
            id="stored-re-reporting-counts",
        ),
        pytest.param(
            {ENTITY_GRID: (50.0, OC), ENTITY_BATTERY: (305.3, OC)},
            305,
            id="no-median-counts-largest-of-all",
        ),
        pytest.param(
            {ENTITY_GRID: (7.0, RR), ENTITY_BATTERY: (45.0, OC)},
            45,
            id="on-change-45s-counts",
        ),
        pytest.param(
            {ENTITY_GRID: (7.0, RR), ENTITY_BATTERY: (45.001, OC)},
            7,
            id="on-change-above-45s-held",
        ),
        pytest.param(
            {ENTITY_GRID: (7.0, RR), ENTITY_BATTERY: (50.0, None)},
            7,
            id="no-stored-mode-is-on-change",
        ),
    ],
)
def test_the_replay_grid_is_the_live_effective_interval(
    stored: dict[str, tuple[float, str | None]], grid_s: int
) -> None:
    """The grid rounds the live effective interval over the stored medians and modes.

    It is at least 1 s, and an on-change median above 45 s counts only when no
    other median does (intervals.py, D-23 as amended on 2026-12-21). A missing
    mode restores as on-change (``IntervalProfiler.restore``).
    """
    mod = _load_script()

    class _Fake:
        pass

    fake = _Fake()
    fake.effective_s = None
    fake.medians = {eid: median for eid, (median, _mode) in stored.items()}
    fake.profile_entries = {
        eid: {"median_s": median, "p90_s": median}
        | ({} if mode is None else {"mode": mode})
        for eid, (median, mode) in stored.items()
    }
    fake.model = mod.SourceModel(
        gross_channels=tuple(
            mod.GrossChannel(
                key=eid,
                role=mod.Role.GRID,
                transform=mod.Transform.DIRECT,
                entity_ids=(eid,),
                label=eid,
            )
            for eid in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY)
        ),
        metered_roots=(),
    )

    assert mod._grid_s(fake) == grid_s


@pytest.mark.parametrize(
    ("stored", "in_use_s", "grid_s"),
    [
        pytest.param(
            {ENTITY_GRID: (32.0, 33.0), ENTITY_BATTERY: (40.0, 120.0)},
            None,
            32,
            id="irregular-battery-does-not-set-the-grid",
        ),
        pytest.param(
            {ENTITY_GRID: (33.0, 34.0)}, 32, 32, id="stored-32-keeps-a-computed-33"
        ),
        pytest.param(
            {ENTITY_GRID: (33.0, 34.0)}, None, 33, id="old-store-gives-todays-grid"
        ),
        pytest.param(
            {ENTITY_GRID: (40.0, 120.0), ENTITY_BATTERY: (10.0, 10.5)},
            None,
            40,
            id="an-irregular-meter-counts",
        ),
    ],
)
def test_the_replay_grid_follows_the_meter_and_the_interval_in_use(
    stored: dict[str, tuple[float, float]], in_use_s: int | None, grid_s: int
) -> None:
    """26.2 D-13: the replay tool passes the p90, the meter and the stored interval."""
    mod = _load_script()

    class _Fake:
        pass

    fake = _Fake()
    fake.effective_s = in_use_s
    fake.medians = {eid: median for eid, (median, _p90) in stored.items()}
    fake.profile_entries = {
        eid: {"median_s": median, "p90_s": p90, "mode": RR}
        for eid, (median, p90) in stored.items()
    }
    fake.model = mod.SourceModel(
        gross_channels=tuple(
            mod.GrossChannel(
                key=eid,
                role=role,
                transform=mod.Transform.DIRECT,
                entity_ids=(eid,),
                label=eid,
            )
            for eid, role in (
                (ENTITY_GRID, mod.Role.GRID),
                (ENTITY_BATTERY, mod.Role.BATTERY),
            )
        ),
        metered_roots=(),
    )

    assert mod._grid_s(fake) == grid_s


@pytest.mark.parametrize(
    ("extra", "in_use_s"),
    [
        pytest.param({}, None, id="old-store"),
        pytest.param({"effective_s": 32}, 32, id="stored"),
        pytest.param({"effective_s": "32"}, None, id="text"),
        pytest.param({"effective_s": True}, None, id="bool"),
        pytest.param({"effective_s": 0.5}, None, id="below-1"),
        pytest.param({"effective_s": float("inf")}, None, id="inf"),
    ],
)
def test_the_stored_interval_in_use_is_read_as_the_hub_reads_it(
    extra: dict[str, Any], in_use_s: int | None, tmp_path: Path
) -> None:
    write_store(tmp_path, STORE_PROFILE, {"sources": {}, **extra})
    mod = _load_script()

    assert mod._stored_effective_s(tmp_path) == in_use_s


# --- the plug rule switch, residual figures and latency (plan 26-08) --------


def _early_plug_directory(root: Path):
    """One run whose plug reports 2 s before the grid point and its meter 3 s after.

    Under the learning grid read the plug has already changed while the meter
    row for the new value has not arrived, so the residual shows a negative
    sample; reading the plug at the gross emit time (R1) keeps both in step.
    """
    run = HIT_RUN
    data = build_data_dir(
        root,
        runs=(run,),
        captures=runs_captures((run,)),
        n_samples=120,
        plug_w=0.0,
    )
    conn = sqlite3.connect(str(data.path / BUFFER_FILE))
    try:
        channels = conn.execute("SELECT id, entity_id FROM channels").fetchall()
        plug_id = next(int(cid) for cid, eid in channels if eid == ENTITY_WASHER)
        for cid, _eid in channels:
            if int(cid) == plug_id:
                conn.execute(
                    "UPDATE samples SET ts = ts - 2000 WHERE ch = ?", (int(cid),)
                )
            else:
                conn.execute(
                    "UPDATE samples SET ts = ts + 3000 WHERE ch = ?", (int(cid),)
                )
        plug_ts = [
            int(row[0])
            for row in conn.execute(
                "SELECT ts FROM samples WHERE ch = ? ORDER BY ts", (plug_id,)
            )
        ]
        grid_id = next(int(cid) for cid, eid in channels if eid == ENTITY_GRID)
        grid_ts = [
            int(row[0])
            for row in conn.execute(
                "SELECT ts FROM samples WHERE ch = ? ORDER BY ts", (grid_id,)
            )
        ]
        assert len(plug_ts) == 120 and len(grid_ts) == 120
        # A separate 500 W plug load rides along with the washer's 2000 W run
        # (gross = base 250 + run 2000 + plug 500, plug 500, residual 2250).
        plug_w = 500
        for i in range(run.first_high_i(), run.last_high_i() + 1):
            conn.execute(
                "UPDATE samples SET w = ? WHERE ch = ? AND ts = ?",
                (plug_w, plug_id, plug_ts[i]),
            )
            conn.execute(
                "UPDATE samples SET w = ? WHERE ch = ? AND ts = ?",
                (int(round(250.0 + run.w + plug_w)), grid_id, grid_ts[i]),
            )
        conn.commit()
    finally:
        conn.close()
    return data


def test_plug_rule_switch_defaults_to_current_and_refuses_other_values() -> None:
    """D-24: the CLI offers current, r1, r2 and r3 only, with current as the default."""
    mod = _load_script()
    args = mod.build_parser().parse_args(["score", "--data-dir", "somewhere"])
    assert args.plug_rule == "current"
    for choice in ("current", "r1", "r2", "r3"):
        parsed = mod.build_parser().parse_args(
            ["score", "--data-dir", "somewhere", "--plug-rule", choice]
        )
        assert parsed.plug_rule == choice
    with pytest.raises(SystemExit):
        mod.build_parser().parse_args(
            ["score", "--data-dir", "somewhere", "--plug-rule", "r4"]
        )


@pytest.mark.parametrize(
    ("choice", "live_rule", "learning_rule"),
    [
        ("current", "emit", "grid"),
        ("r1", "emit", "emit"),
        ("r2", "emit", "emit"),
        ("r3", "hold", "hold"),
    ],
)
def test_plug_rule_switch_reaches_chain_and_learning_and_names_its_variant(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
    choice: str,
    live_rule: str,
    learning_rule: str,
) -> None:
    """D-24: current = emit + grid, r1 = emit + emit, r2 = r1 + plug delays, r3 = hold + hold."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    chain_rules: list[str | None] = []
    load_rules: list[str | None] = []
    real_chain = mod.LiveChain
    real_load = mod.load_residual

    def spy_chain(*args: Any, **kwargs: Any) -> Any:
        chain_rules.append(kwargs.get("plug_rule"))
        return real_chain(*args, **kwargs)

    def spy_load(*args: Any, **kwargs: Any) -> Any:
        load_rules.append(kwargs.get("plug_rule"))
        return real_load(*args, **kwargs)

    monkeypatch.setattr(mod, "LiveChain", spy_chain)
    monkeypatch.setattr(mod, "load_residual", spy_load)
    path = tmp_path / f"totals-{choice}.json"
    rc = mod.main(
        [
            "score",
            "--data-dir",
            str(directory),
            "--plug-rule",
            choice,
            "--totals",
            str(path),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["variant"]["plug_rule"] == choice
    assert chain_rules and all(rule == live_rule for rule in chain_rules)
    assert load_rules and all(rule == learning_rule for rule in load_rules)


def test_publish_rule_switch_reaches_every_chain_and_names_its_variant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """26.2 D-03: --publish-rule reaches every chain, the spread passes included."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    chain_rules: list[str | None] = []
    real_chain = mod.LiveChain

    def spy_chain(*args: Any, **kwargs: Any) -> Any:
        chain_rules.append(kwargs.get("publish_rule"))
        return real_chain(*args, **kwargs)

    monkeypatch.setattr(mod, "LiveChain", spy_chain)
    path = tmp_path / "totals-q1.json"
    rc = mod.main(
        [
            "score",
            "--data-dir",
            str(directory),
            "--publish-rule",
            "q1",
            "--relearn",
            "--corrected",
            "--spread",
            "--totals",
            str(path),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["variant"]["publish_rule"] == "q1"
    # live, re-learned, corrected and one pass per spread shift
    assert chain_rules == ["q1"] * (3 + len(mod.SPREAD_SHIFTS))

    parser = mod.build_parser()
    args = parser.parse_args(["score", "--data-dir", str(directory)])
    assert args.publish_rule == mod.LIVE_PUBLISH_RULE
    with pytest.raises(SystemExit):
        parser.parse_args(
            ["score", "--data-dir", str(directory), "--publish-rule", "later"]
        )
    with pytest.raises(mod.ReplayError):
        mod.score_directory(directory, publish_rule="later")


# --- the late-value check of the publish rule --------------------------------

POLL_S = 32.0


def _write_gross(data: Any, writes: dict[str, list[tuple[float, float | None]]]) -> None:
    """Put these writes (seconds after the start, W) in the place of the gross rows."""
    conn = sqlite3.connect(str(data.path / BUFFER_FILE))
    try:
        ids = dict(conn.execute("SELECT entity_id, id FROM channels WHERE kind = 'gross'"))
        conn.executemany("DELETE FROM samples WHERE ch = ?", [(ch,) for ch in ids.values()])
        conn.executemany(
            "INSERT INTO samples(ts, ch, w) VALUES(?, ?, ?)",
            [
                (data.start_ms + round(at * 1000), ids[eid], w)
                for eid, rows in writes.items()
                for at, w in rows
            ],
        )
        conn.commit()
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conn.close()


def _late_directory(root: Path, *, every: int = 3, polls: int = 62) -> Any:
    """Grid, solar 3 s later, and a battery that writes last, in every third poll only.

    Rule now takes the battery for resting 45 s after a write and publishes the third
    poll without it. Every grid value is new by 10 W, every battery value by 400 W.
    """
    data = build_data_dir(root, n_samples=polls)
    _write_gross(
        data,
        {
            ENTITY_GRID: [(i * POLL_S, 500 + 10 * (i % 2)) for i in range(polls)],
            ENTITY_SOLAR: [(i * POLL_S + 3.0, 0) for i in range(polls)],
            ENTITY_BATTERY: [
                (i * POLL_S + 4.5, 400 * (i // every % 2)) for i in range(0, polls, every)
            ],
        },
    )
    return data


def _run_late(mod: Any, capsys: pytest.CaptureFixture, *args: Any) -> tuple[int, str, str]:
    rc = mod.main(["late", *(str(arg) for arg in args)])
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def test_late_counts_a_value_by_the_first_publish_that_holds_it() -> None:
    """In time, a reading late, never shown, and what is no new value (by hand)."""
    mod = _load_script()
    writes = [
        (0.0, 100.0),  # the first value: nothing to compare with
        (32.0, 500.0),  # in time: shown after 1 s
        (64.0, 900.0),  # late: the publish at 66 s still holds 500 W
        (100.0, 200.0),  # never: no publish until 250 W follow
        (132.0, 250.0),  # in time, a step of 50 W
        (164.0, 250.5),  # less than 1 W: the same value
        (196.0, None),
        (228.0, 260.0),  # after no value: not counted
        (260.0, 3000.0),  # replaced 0.1 s later: one write with the next
        (260.1, 400.0),  # in time, exactly 16 s after the first write of the two
        (292.0, 800.0),  # the last value of the source: not counted
    ]
    published = [
        (33.0, 500.0),
        (66.0, 500.0),
        (96.5, 900.0),
        (100.0, 900.0),  # due just before the write of the same moment
        (132.5, 250.0),
        (228.5, 260.0),
        (276.0, 400.0),
    ]
    counts = mod._late_counts(writes, published, 16.0)

    assert counts["all"] == {"new": 5, "late": 1, "never": 1}
    assert counts["steps"] == {"new": 3, "late": 1, "never": 1}
    # 1.0, 32.5, 0.5 and 16.0 s
    assert counts["shown_after_s"] == {"p50": 16.0, "p90": 32.5, "max": 32.5}


def test_late_tells_a_rule_that_shows_the_battery_a_reading_late_from_one_that_does_not(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The same data under two rules: every battery value late, and none."""
    data = _late_directory(tmp_path / "data")
    before = _tree_fingerprint(data.path)
    path = tmp_path / "late.json"
    mod = _load_script()
    both = ("--publish-rule", "now", "--publish-rule", "q1")
    rc, out, err = _run_late(
        mod, capsys, "--data-dir", data.path, *both, "--totals", path
    )
    assert rc == 0, err
    assert _tree_fingerprint(data.path) == before

    rules = json.loads(path.read_text(encoding="utf-8"))["rules"]
    assert list(rules) == ["now", "q1"]
    # 21 battery writes: the first and the last do not count.
    assert rules["now"]["battery"]["all"] == {"new": 19, "late": 19, "never": 0}
    assert rules["now"]["battery"]["steps"] == {"new": 19, "late": 19, "never": 0}
    assert rules["q1"]["battery"]["all"] == {"new": 19, "late": 0, "never": 0}
    # Rule now waits for the battery in the poll after each of its writes, until 45 s
    # after that write: the grid value of these 20 polls comes 18 to 23 s late.
    assert rules["now"]["grid"]["all"] == {"new": 60, "late": 20, "never": 0}
    assert rules["q1"]["grid"]["all"] == {"new": 60, "late": 0, "never": 0}
    for rule in rules.values():
        assert rule["grid"]["steps"] == {"new": 0, "late": 0, "never": 0}
        assert rule["solar"]["all"] == {"new": 0, "late": 0, "never": 0}

    # The reader sees what "a reading late" means, and every count with its total.
    assert "more than 17.0 s after it was written: half the meter's usual gap of 32.0 s" in out
    assert "never shown" in out
    assert "19 of 19" in out and "0 of 19" in out and "20 of 60" in out


def test_late_runs_the_rule_of_the_code_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    data = _late_directory(tmp_path / "data")
    mod = _load_script()
    path = tmp_path / "late.json"
    rc, _out, err = _run_late(mod, capsys, "--data-dir", data.path, "--totals", path)
    assert rc == 0, err
    assert list(json.loads(path.read_text(encoding="utf-8"))["rules"]) == [mod.LIVE_PUBLISH_RULE]
    with pytest.raises(SystemExit):
        mod.build_parser().parse_args(
            ["late", "--data-dir", str(data.path), "--publish-rule", "later"]
        )


def test_late_puts_an_earlier_result_beside_its_own(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Two versions: one writes its counts, the other shows them beside its own."""
    data = _late_directory(tmp_path / "data")
    mod = _load_script()
    old = tmp_path / "old.json"
    rc, _out, err = _run_late(
        mod, capsys, "--data-dir", data.path, "--publish-rule", "now", "--totals", old
    )
    assert rc == 0, err
    payload = json.loads(old.read_text(encoding="utf-8"))
    payload["code"] = {"manifest": "0.1.2", "commit": "abc1234", "dirty": False}
    # SQLite rewrites the index file when it opens a copy; it holds no measurement.
    payload["buffer_sha256"]["buffer.sqlite-shm"] = "0" * 64
    old.write_text(json.dumps(payload), encoding="utf-8")

    rc, out, err = _run_late(mod, capsys, "--data-dir", data.path, "--against", old)
    assert rc == 0, err
    assert "0.1.2 abc1234, rule now" in out
    assert out.index("rule now") < out.index("rule q1")
    assert "19 of 19" in out and "0 of 19" in out

    payload["buffer_sha256"][BUFFER_FILE] = "0" * 64
    old.write_text(json.dumps(payload), encoding="utf-8")
    rc, _out, err = _run_late(mod, capsys, "--data-dir", data.path, "--against", old)
    _assert_error(rc, err)
    assert "other data" in err

    old.write_text(json.dumps({"rows": {}}), encoding="utf-8")
    rc, _out, err = _run_late(mod, capsys, "--data-dir", data.path, "--against", old)
    _assert_error(rc, err)
    assert "not a result of the late command" in err


def test_late_prints_and_writes_no_entity_id_and_no_time_of_day(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    data = _late_directory(tmp_path / "data")
    mod = _load_script()
    path = tmp_path / "late.json"
    rc, out, err = _run_late(mod, capsys, "--data-dir", data.path, "--totals", path)
    assert rc == 0, err
    assert not (notes_dir(data.path) / "reports").exists()
    for text in (out, path.read_text(encoding="utf-8")):
        for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, "2026-", str(START_MS)[:7]):
            assert token not in text
        assert str(data.path) not in text


def test_late_numbers_the_sources_of_one_role(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Separate import and export sensors are two sources of the role grid."""
    data = _late_directory(tmp_path / "data")
    conn = sqlite3.connect(str(data.path / BUFFER_FILE))
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = 'gross_layout'").fetchone()
        layout = json.loads(row[0])
        assert [entry["role"] for entry in layout] == ["grid", "solar", "battery"]
        layout[1]["role"] = "grid"
        conn.execute(
            "UPDATE meta SET value = ? WHERE key = 'gross_layout'", (json.dumps(layout),)
        )
        conn.commit()
    finally:
        conn.close()
    mod = _load_script()
    path = tmp_path / "late.json"
    rc, _out, err = _run_late(mod, capsys, "--data-dir", data.path, "--totals", path)
    assert rc == 0, err
    rule = json.loads(path.read_text(encoding="utf-8"))["rules"][mod.LIVE_PUBLISH_RULE]
    assert set(rule) == {"grid", "grid 2", "battery"}


def test_residual_counts_follow_the_f8_definitions() -> None:
    """F8: below -50 W; short dips/spikes at least 300 W, back within 1-2 samples."""
    mod = _load_script()
    values = [
        0.0, 0.0, 0.0, -350.0, 0.0, 0.0, 0.0, 0.0,
        400.0, 400.0, 0.0, 0.0, 0.0, 200.0, 0.0, 0.0, 0.0,
        -100.0, 0.0, 0.0,
    ]
    counts = mod._residual_counts(values)
    assert counts["below_minus_50w"] == 2
    assert counts["below_minus_50w_beside_1500w_step"] == 0
    assert counts["short_dips"] == 1
    assert counts["short_spikes"] == 1

    beside = mod._residual_counts([0.0, 0.0, 1600.0, -100.0, 1600.0, 0.0, 0.0])
    assert beside["below_minus_50w"] == 1
    assert beside["below_minus_50w_beside_1500w_step"] == 1


def test_r1_gives_fewer_negatives_than_current_on_an_early_plug(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-24: the learning residual read at the emit time removes the dip R1 fixes."""
    data = _early_plug_directory(tmp_path / "data")
    _mod, current, _current_path = _run_totals(tmp_path, data.path, capsys)
    mod = _load_script()
    r1_path = tmp_path / "totals-r1.json"
    rc = mod.main(
        [
            "score",
            "--data-dir",
            str(data.path),
            "--plug-rule",
            "r1",
            "--totals",
            str(r1_path),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    r1 = json.loads(r1_path.read_text(encoding="utf-8"))

    assert current["variant"]["plug_rule"] == "current"
    assert r1["variant"]["plug_rule"] == "r1"
    current_learning = current["rows"]["learning residual"]["residual"]
    r1_learning = r1["rows"]["learning residual"]["residual"]
    assert current_learning["below_minus_50w"] >= 1, current_learning
    assert r1_learning["below_minus_50w"] < current_learning["below_minus_50w"]
    # R1 does not change live: the live rule is emit under both.
    assert r1["rows"]["live"]["residual"] == current["rows"]["live"]["residual"]

    assert current_learning["by_plug"], current_learning
    entry = current_learning["by_plug"][0]
    assert entry["plug"] == "plug 1"
    assert entry["negatives"] >= 1
    for key in ("lag_s", "consistency", "width_s"):
        assert key in entry

    text = r1_path.read_text(encoding="utf-8")
    for token in (
        ENTITY_GRID,
        ENTITY_SOLAR,
        ENTITY_BATTERY,
        ENTITY_WASHER,
        ENTITY_L1,
    ):
        assert token not in text


def test_totals_carry_residual_figures_and_latency_steps(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Every row reports the residual figures and the detection-start latency."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, _path = _run_totals(tmp_path, directory, capsys)

    for label in ("live", "learning residual"):
        row = payload["rows"][label]
        residual = row["residual"]
        assert set(residual) == {
            "below_minus_50w",
            "below_minus_50w_beside_1500w_step",
            "short_dips",
            "short_spikes",
            "by_plug",
        }
        latency = row["latency_steps"]
        device = latency["devices"][DEVICE_NAME]
        assert set(device) == {"median", "largest", "runs"}
        assert set(latency["pooled"]) == {"median", "largest"}
        assert device["median"] is not None
        # Two clear runs: HIT_RUN is a hit, OWNER_MISS is a miss (None).
        assert len(device["runs"]) == 2
        assert None in device["runs"]
        assert latency["pooled"]["median"] is not None


def test_latency_is_measured_from_the_frozen_run_start_and_grows_one_step_when_shifted(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """The run start comes from the frozen run list, never from the residual."""
    captures = runs_captures((HIT_RUN,))
    a = build_data_dir(
        tmp_path / "a", runs=(HIT_RUN,), captures=captures, n_samples=120
    )
    shifted = Run(HIT_RUN.start_i + 1, HIT_RUN.samples, HIT_RUN.w)
    b = build_data_dir(
        tmp_path / "b", runs=(shifted,), captures=captures, n_samples=120
    )
    mod = _load_script()
    path_a = tmp_path / "a.json"
    path_b = tmp_path / "b.json"
    for path, data in ((path_a, a), (path_b, b)):
        rc = mod.main(
            ["score", "--data-dir", str(data.path), "--totals", str(path)]
        )
        captured = capsys.readouterr()
        assert rc == 0, captured.err
    lat_a = json.loads(path_a.read_text(encoding="utf-8"))["rows"]["live"][
        "latency_steps"
    ]
    lat_b = json.loads(path_b.read_text(encoding="utf-8"))["rows"]["live"][
        "latency_steps"
    ]
    assert lat_b["devices"][DEVICE_NAME]["median"] - lat_a["devices"][DEVICE_NAME][
        "median"
    ] == 1
    assert (
        lat_b["devices"][DEVICE_NAME]["largest"]
        - lat_a["devices"][DEVICE_NAME]["largest"]
        == 1
    )
    assert lat_b["pooled"]["median"] - lat_a["pooled"]["median"] == 1


def test_compare_prints_residual_figures_by_plug_and_latency_deltas(
    tmp_path: Path,
) -> None:
    """The gate figures sit side by side: counts, ranked plugs, and latency deltas."""
    left = {
        "rows": {
            "live": {
                "devices": {
                    "A": {
                        "hits": {"clear": 1},
                        "energy_wh": 1.0,
                        "hit_vector": "1",
                    }
                },
                "pooled": {"hits": {"clear": 1}, "hit_vector": "1"},
                "residual": {
                    "below_minus_50w": 3,
                    "below_minus_50w_beside_1500w_step": 1,
                    "short_dips": 1,
                    "short_spikes": 2,
                    "by_plug": [
                        {
                            "plug": "plug 1",
                            "negatives": 2,
                            "negatives_beside_1500w_step": 1,
                            "lag_s": 3.0,
                            "consistency": 0.75,
                            "width_s": 6,
                        }
                    ],
                },
                "latency_steps": {
                    "devices": {
                        "A": {"median": 1, "largest": 1, "runs": [1]}
                    },
                    "pooled": {"median": 1, "largest": 1},
                },
            }
        },
        "buffer_sha256": {},
        "run_list_sha256": "x",
        "periods_sha256": "y",
        "settings": {},
        "versions": {"policy": "active", "devices": {}},
    }
    right = json.loads(json.dumps(left))
    row = right["rows"]["live"]
    row["residual"].update(
        {
            "below_minus_50w": 1,
            "below_minus_50w_beside_1500w_step": 0,
            "short_dips": 0,
            "short_spikes": 1,
        }
    )
    row["residual"]["by_plug"] = [
        {
            "plug": "plug 1",
            "negatives": 1,
            "negatives_beside_1500w_step": 0,
            "lag_s": 3.0,
            "consistency": 0.75,
            "width_s": 6,
        }
    ]
    row["latency_steps"] = {
        "devices": {"A": {"median": 2, "largest": 3, "runs": [3]}},
        "pooled": {"median": 2, "largest": 3},
    }

    text = _compare_pair(tmp_path, left, right)

    assert "residual below -50 W: 3 -> 1 (-2)" in text
    assert "residual beside 1.5 kW step: 1 -> 0 (-1)" in text
    assert "residual short dips: 1 -> 0 (-1)" in text
    assert "residual short spikes: 2 -> 1 (-1)" in text
    assert "by_plug (later):" in text
    assert (
        "plug 1: negatives 1, beside step 0, lag_s 3, consistency 0.75, width_s 6"
        in text
    )
    assert "median 1 -> 2 (+1)" in text
    assert "largest single-run 1 -> 3 (+2)" in text
    assert "largest per-run delta +2" in text
    assert "runs growing >1 step: 1" in text
    assert "pooled: median 1 -> 2 (+1)" in text


def test_r2_shifts_only_plugs_that_pass_the_f8_bar() -> None:
    """D-03: R2 applies a per-plug delay only at consistency >= 0.5 and width <= 12 s."""
    mod = _load_script()

    class _Fake:
        pass

    fake = _Fake()
    fake._plug_context = {
        "plugs": [
            {"eid": "p1", "rows": [], "f8": {"lag_s": 14.0, "consistency": 0.551, "width_s": 11}},
            {"eid": "p2", "rows": [], "f8": {"lag_s": 1.0, "consistency": 0.5, "width_s": 12}},
            {"eid": "p3", "rows": [], "f8": {"lag_s": 5.0, "consistency": 0.49, "width_s": 6}},
            {"eid": "p4", "rows": [], "f8": {"lag_s": 5.0, "consistency": 0.6, "width_s": 13}},
            {"eid": "p5", "rows": [], "f8": {"lag_s": None, "consistency": 0.0, "width_s": None}},
            {"eid": "p6", "rows": [], "f8": {"lag_s": 0.0, "consistency": 0.8, "width_s": 4}},
        ]
    }

    assert mod._r2_plug_shifts(fake) == {"p1": -14.0, "p2": -1.0}


def test_row_iter_shifts_a_named_plug_by_its_delay_and_leaves_the_rest(
    tmp_path: Path,
) -> None:
    """R2's per-plug delay moves only that plug's rows; the uniform shift still adds."""
    data = build_data_dir(
        tmp_path / "data",
        runs=(HIT_RUN,),
        captures=runs_captures((HIT_RUN,)),
        n_samples=40,
        plug_w=0.0,
    )
    mod = _load_script()
    conn = sqlite3.connect(str(data.path / BUFFER_FILE))
    try:
        entity_of = {
            int(row[0]): str(row[1])
            for row in conn.execute("SELECT id, entity_id FROM channels")
        }
        metered = frozenset({ENTITY_WASHER})
        plain = list(mod._row_iter(conn, entity_of, metered, 0.0))
        shifted = list(
            mod._row_iter(conn, entity_of, metered, 0.0, {ENTITY_WASHER: -12.0})
        )
    finally:
        conn.close()
    plain_by_eid: dict[str, list[float]] = {}
    shifted_by_eid: dict[str, list[float]] = {}
    for ts, eid, _w in plain:
        plain_by_eid.setdefault(eid, []).append(ts)
    for ts, eid, _w in shifted:
        shifted_by_eid.setdefault(eid, []).append(ts)
    assert set(plain_by_eid) == set(shifted_by_eid)
    for eid in plain_by_eid:
        a = sorted(plain_by_eid[eid])
        b = sorted(shifted_by_eid[eid])
        assert len(a) == len(b)
        if eid == ENTITY_WASHER:
            assert a and all(round((y - x) * 1000) == -12000 for x, y in zip(a, b))
        else:
            assert a == b


def test_r2_threads_its_plug_shifts_to_the_chain_and_the_learning_residual(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    """D-03: an r2 run records its rule, shifts the live rows and the learning plugs."""
    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    seen_rows: list[Any] = []
    seen_loads: list[Any] = []
    real_row_iter = mod._row_iter
    real_load = mod.load_residual

    monkeypatch.setattr(mod, "_r2_plug_shifts", lambda _inputs: {ENTITY_WASHER: -12.0})

    def spy_rows(*args: Any, **kwargs: Any):
        seen_rows.append(args[4] if len(args) > 4 else kwargs.get("plug_shift_by_eid"))
        return real_row_iter(*args, **kwargs)

    def spy_load(*args: Any, **kwargs: Any):
        seen_loads.append(kwargs.get("plug_shift_ms"))
        return real_load(*args, **kwargs)

    monkeypatch.setattr(mod, "_row_iter", spy_rows)
    monkeypatch.setattr(mod, "load_residual", spy_load)
    path = tmp_path / "totals-r2.json"
    rc = mod.main(
        [
            "score",
            "--data-dir",
            str(directory),
            "--plug-rule",
            "r2",
            "--totals",
            str(path),
        ]
    )
    captured = capsys.readouterr()

    assert rc == 0, captured.err
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["variant"]["plug_rule"] == "r2"
    assert payload["variant"]["r2_shifted_plugs"] == 1
    assert seen_rows and all(item == {ENTITY_WASHER: -12.0} for item in seen_rows)
    assert seen_loads and all(
        item and list(item.values()) == [-12000] for item in seen_loads
    )

# --- holdout figures (DET-08 / D-07, plan 26-10) -----------------------------


def test_holdout_without_a_shadow_set_records_the_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """D-07: without a copied shadow set the holdout section names the reason."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, _path = _run_totals(tmp_path, directory, capsys, "--holdout")

    assert payload["holdout"] == {"reason": "no_shadow_set"}
    assert "holdout" not in payload["rows"]


def test_holdout_runs_old_and_shipped_rule_and_hides_entity_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
    """D-07: score --holdout runs validate with the old learning rule and the
    shipped rule, records NDE and MAE per class and ranked plug, and names no
    entity id (T-26-17)."""
    from custom_components.powerguesser.engine.validation.constants import (
        SHADOW_SCHEMA_VERSION,
    )

    _data, directory = _noted_directory(tmp_path)
    mod = _load_script()
    write_store(
        directory,
        mod.SHADOW_STORE,
        {
            "schema_version": SHADOW_SCHEMA_VERSION,
            "created": "2026-11-20T00:00:00+00:00",
            "run_id": "holdout-shadow",
            "grid_s": GRID_S,
            "enabled_event_types": ["step", "cycle_shape", "continuous"],
            "eligible": [ENTITY_WASHER],
            "train_cutoff_ms": START_MS,
            "holdout_days": 7,
            "artefacts": [],
            "links": [],
            "not_discovered": [],
            "plugs": {},
        },
    )
    calls: list[tuple[str, dict[str, Any]]] = []
    other_plug = "sensor.other_plug_power"

    def fake_validate(job: dict[str, Any]) -> dict[str, Any]:
        rule = str(job["plug_rule"])
        calls.append((rule, dict(job)))
        nde = 0.5 if rule == "grid" else 0.25
        mae = 40.0 if rule == "grid" else 35.0
        return {
            "status": "ok",
            "reason": None,
            "devices": [
                {
                    "entity_id": other_plug,
                    "class": "switched_over_3kw_1_level",
                    "nde": 0.9,
                    "mae_w": 80.0,
                    "energy_error_pct": 30.0,
                    "n_events": 12,
                    "passes": False,
                },
                {
                    "entity_id": ENTITY_WASHER,
                    "class": "switched_1.5_3kw_1_level",
                    "nde": nde,
                    "mae_w": mae,
                    "energy_error_pct": 12.0,
                    "n_events": 20,
                    "passes": True,
                },
            ],
            "classes": [
                {
                    "class": "switched_1.5_3kw_1_level",
                    "peers": 1,
                    "passing": 1,
                    "median_nde": nde,
                    "median_mae_w": mae,
                    "median_error_pct": 12.0,
                    "n_events": 20,
                    "peer_entities": [ENTITY_WASHER],
                },
                {
                    "class": "switched_over_3kw_1_level",
                    "peers": 1,
                    "passing": 0,
                    "median_nde": 0.9,
                    "median_mae_w": 80.0,
                    "median_error_pct": 30.0,
                    "n_events": 12,
                    "peer_entities": [other_plug],
                },
            ],
        }

    monkeypatch.setattr(mod, "validate_stage", fake_validate)
    path = tmp_path / "totals-holdout.json"
    rc = mod.main(
        [
            "score",
            "--data-dir",
            str(directory),
            "--plug-rule",
            "r1",
            "--holdout",
            "--totals",
            str(path),
        ]
    )
    captured = capsys.readouterr()
    assert rc == 0, captured.err

    assert [rule for rule, _job in calls] == ["grid", "emit"]
    for _rule, job in calls:
        assert job["shadow"]["run_id"] == "holdout-shadow"
        assert job["grid_s"] == GRID_S
        assert len(job["day_bounds_ms"]) >= 2

    payload = json.loads(path.read_text(encoding="utf-8"))
    holdout = payload["holdout"]
    assert holdout["before_rule"] == "grid"
    assert holdout["after_rule"] == "emit"
    assert holdout["before"]["status"] == "ok"
    assert holdout["after"]["status"] == "ok"
    assert holdout["before"]["classes"][0]["class"] == "switched_1.5_3kw_1_level"
    assert holdout["before"]["classes"][0]["nde"] == 0.5
    assert holdout["after"]["classes"][0]["nde"] == 0.25
    assert holdout["before"]["classes"][0]["mae_w"] == 40.0
    assert holdout["after"]["classes"][0]["mae_w"] == 35.0

    before_washer = next(
        p for p in holdout["before"]["plugs"] if p["class"] == "switched_1.5_3kw_1_level"
    )
    after_washer = next(
        p for p in holdout["after"]["plugs"] if p["class"] == "switched_1.5_3kw_1_level"
    )
    assert before_washer["plug"] == after_washer["plug"] == "plug 2"
    assert before_washer["nde"] == 0.5 and before_washer["mae_w"] == 40.0
    assert after_washer["nde"] == 0.25 and after_washer["mae_w"] == 35.0
    assert {p["plug"] for p in holdout["after"]["plugs"]} == {"plug 1", "plug 2"}

    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_WASHER, other_plug, "peer_entities", "entity_id"):
        assert token not in text


# --- the corrected row (DET-07 plan 26-15) ----------------------------------

STAGGER_BASE_W = 250
STAGGER_RISE_FIRST_W = 1000
STAGGER_TOTAL_W = 3000
STAGGER_RUN_SAMPLES = 8


def _legacy_phase_artefact(
    *, grid_s: int = GRID_S, signature_id: str = "sig-washer"
) -> dict[str, Any]:
    """A legacy three-phase switched artefact (no share_basis stamp, D-01)."""
    return switched_artefact(
        signature_id,
        rise=(2500.0, 3000.0, 3500.0),
        fall=(-3500.0, -3000.0, -2500.0),
        dur=(60.0, 256.0, 400.0),
        plateau=(2500.0, 3000.0, 3500.0),
        grid_s=int(grid_s),
        threshold_w=120.0,
        phase_share={"l1": (0.3, 0.36), "l2": (0.3, 0.36), "l3": (0.3, 0.36)},
    )


def _staggered_phase_directory(
    root: Path,
    *,
    grid_s: int = GRID_S,
    device_name: str = DEVICE_NAME,
    devices: dict[str, Any] | None = None,
    profile_median_s: float | None = None,
) -> Any:
    """Two full days of synthetic staggered three-phase runs (plan 26-15).

    Each run rises by +1000 W on L1 only, then +2000 W split over L2 and L3:
    the first difference sees (1, 0, 0) while the whole step sees (1/3, 1/3,
    1/3). A legacy state whose range matches the whole step refuses the run
    under the first-difference read and accepts it once the corrected whole-step
    range is accepted. Day 0 carries six runs (the train block, enough for the
    D-11 five-row phase fit) and day 1 four (the validation block for the gate).
    """
    day_samples = 86_400 // int(grid_s)
    n_samples = 2 * day_samples
    starts = (
        20,
        80,
        140,
        200,
        260,
        320,
        day_samples + 20,
        day_samples + 80,
        day_samples + 140,
        day_samples + 200,
    )
    data = build_data_dir(
        root,
        runs=(),
        captures=(),
        devices=devices,
        n_samples=n_samples,
        grid_s=grid_s,
        phases=True,
        profile_median_s=profile_median_s,
    )
    step_ms = int(grid_s) * 1000
    conn = sqlite3.connect(str(data.path / BUFFER_FILE))
    try:
        channels = {
            str(eid): int(cid)
            for cid, eid in conn.execute("SELECT id, entity_id FROM channels")
        }
        grid_ch = channels[ENTITY_GRID]
        phase_ch = {
            "l1": channels[ENTITY_L1],
            "l2": channels[ENTITY_L2],
            "l3": channels[ENTITY_L3],
        }
        conn.execute(
            "UPDATE samples SET w = 0 WHERE ch IN (?, ?, ?)",
            (phase_ch["l1"], phase_ch["l2"], phase_ch["l3"]),
        )
        for start_i in starts:
            first = start_i + 1
            last = start_i + STAGGER_RUN_SAMPLES
            t_first = START_MS + first * step_ms
            conn.execute(
                "UPDATE samples SET w = ? WHERE ch = ? AND ts = ?",
                (STAGGER_BASE_W + STAGGER_RISE_FIRST_W, grid_ch, t_first),
            )
            conn.execute(
                "UPDATE samples SET w = ? WHERE ch = ? AND ts = ?",
                (STAGGER_RISE_FIRST_W, phase_ch["l1"], t_first),
            )
            for i in range(first + 1, last + 1):
                ts = START_MS + i * step_ms
                conn.execute(
                    "UPDATE samples SET w = ? WHERE ch = ? AND ts = ?",
                    (STAGGER_BASE_W + STAGGER_TOTAL_W, grid_ch, ts),
                )
                for phase in ("l1", "l2", "l3"):
                    conn.execute(
                        "UPDATE samples SET w = ? WHERE ch = ? AND ts = ?",
                        (STAGGER_TOTAL_W // 3, phase_ch[phase], ts),
                    )
        # The phase rows carry the sample they describe one millisecond earlier
        # than the grid row, so the mirror reads each sample's phases with its
        # power (the row order is ts then channel).
        conn.execute(
            "UPDATE samples SET ts = ts - 1 WHERE ch IN (?, ?, ?)",
            (phase_ch["l1"], phase_ch["l2"], phase_ch["l3"]),
        )
        conn.commit()
    finally:
        conn.close()
    write_notes(
        data.path,
        runs=[
            {
                "status": "confirmed",
                "device": device_name,
                "start": iso(data.grid_ms(start_i)),
                "end": iso(data.grid_ms(start_i + STAGGER_RUN_SAMPLES)),
            }
            for start_i in starts
        ],
    )
    return data


def _gentle_artefact(*, grid_s: int = GRID_S, signature_id: str = "sig-washer") -> dict[str, Any]:
    """A same-grid switched artefact that claims none of the staggered runs."""
    return washed_artefact(grid_s=grid_s)


def test_corrected_row_detects_staggered_runs_the_legacy_first_difference_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """DET-07: corrected whole-step ranges detect what the live legacy read refuses."""
    devices = {
        DEVICE_UUID: device_record(
            DEVICE_UUID, DEVICE_NAME, artefact=_legacy_phase_artefact(grid_s=GRID_S)
        )
    }
    data = _staggered_phase_directory(tmp_path / "data", devices=devices)
    _mod, payload, path = _run_totals(tmp_path, data.path, capsys, "--corrected")

    assert payload["variant"]["corrected"] is True
    assert set(payload["rows"]) == {"live", "learning residual", "corrected"}
    live = payload["rows"]["live"]["devices"][DEVICE_NAME]
    corrected = payload["rows"]["corrected"]["devices"][DEVICE_NAME]
    assert live["hits"]["clear"] == 0
    assert corrected["hits"]["clear"] == 10
    info = payload["corrected"]
    assert info["kept"] == {}
    assert info["grid_assumed"] is False
    assert info["regridded"] == 0
    assert info["devices"][DEVICE_NAME]["n_union"] >= 5
    assert info["devices"][DEVICE_NAME]["states_refitted"] == 1
    assert info["devices"][DEVICE_NAME]["phase_check_dropped"] == 0

    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_WASHER, ENTITY_L1):
        assert token not in text


def test_corrected_grid_regrids_an_other_grid_legacy_device_when_measured(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """DET-13: with stored medians --corrected passes the replay grid to the stage."""
    devices = {
        DEVICE_UUID: device_record(
            DEVICE_UUID, DEVICE_NAME, artefact=_gentle_artefact(grid_s=GRID_S)
        ),
        GRID_DEVICE_UUID: device_record(
            GRID_DEVICE_UUID,
            "Fridge",
            artefact=_legacy_phase_artefact(grid_s=GRID_S + 1, signature_id="sig-fridge"),
        ),
    }
    data = _staggered_phase_directory(
        tmp_path / "data", devices=devices, device_name="Fridge"
    )
    _mod, payload, path = _run_totals(tmp_path, data.path, capsys, "--corrected")

    info = payload["corrected"]
    assert info["grid_assumed"] is False
    assert info["regridded"] == 1
    assert "Fridge" in payload["rows"]["corrected"]["devices"]
    assert payload["corrected"]["devices"]["Fridge"]["n_union"] >= 5
    assert "Fridge" not in payload["rows"]["live"]["devices"]
    assert payload["corrected"]["kept"][DEVICE_NAME] == "no_legacy_phase_state"
    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_WASHER, ENTITY_L1):
        assert token not in text


def test_corrected_grid_is_assumed_without_stored_medians_and_skips_the_regrid(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """DET-13: without stored medians no grid is passed; the other-grid device stays off."""
    devices = {
        DEVICE_UUID: device_record(
            DEVICE_UUID, DEVICE_NAME, artefact=_gentle_artefact(grid_s=30)
        ),
        GRID_DEVICE_UUID: device_record(
            GRID_DEVICE_UUID,
            "Fridge",
            artefact=_legacy_phase_artefact(grid_s=31, signature_id="sig-fridge"),
        ),
    }
    data = _staggered_phase_directory(
        tmp_path / "data",
        grid_s=30,
        devices=devices,
        device_name="Fridge",
        profile_median_s=0.0055,
    )
    _mod, payload, _path = _run_totals(
        tmp_path, data.path, capsys, "--relearn", "--corrected"
    )

    assert payload["relearn"]["grid_assumed"] is True
    assert payload["relearn"]["regridded"] == 0
    info = payload["corrected"]
    assert info["grid_assumed"] is True
    assert info["regridded"] == 0
    assert "Fridge" not in payload["rows"]["corrected"]["devices"]
    assert info["kept"]["Fridge"] == "grid_mismatch"


def test_corrected_with_relearn_has_exactly_the_four_row_keys(
    tmp_path: Path, capsys: pytest.CaptureFixture
) -> None:
    """Plan 26-15: a --relearn --corrected totals file has exactly four rows."""
    _data, directory = _noted_directory(tmp_path)
    _mod, payload, path = _run_totals(
        tmp_path, directory, capsys, "--relearn", "--corrected"
    )

    assert set(payload["rows"]) == {
        "live",
        "learning residual",
        "re-learned",
        "corrected",
    }
    assert payload["variant"]["relearn"] is True
    assert payload["variant"]["corrected"] is True
    # The default copy spans less than two days: the stage's split cannot be
    # formed, its insufficient_data exit keeps every stored version.
    assert payload["corrected"]["kept"][DEVICE_NAME] == "insufficient_data"
    text = path.read_text(encoding="utf-8")
    for token in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_WASHER):
        assert token not in text
    for run in (HIT_RUN, FALSE_RUN, OWNER_MISS):
        assert iso(_data.grid_ms(run.start_i)) not in text
        assert str(_data.grid_ms(run.start_i)) not in text
