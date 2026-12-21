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
from typing import Any

import pytest

from tests.fixtures.replay_data import (
    BUFFER_FILE,
    DEVICE_NAME,
    DEVICE_UUID,
    ENTITY_BATTERY,
    ENTITY_GRID,
    ENTITY_L1,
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
