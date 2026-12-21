"""One-off cleanup of the false gap rows written before 0.8.1 (GitHub issue #1).

Reported by Styx85 and waltastic1. Up to 0.8.0 a source written several times per poll
got a median interval of milliseconds, so its stale markers (live) and import markers
(recorder bootstrap) went into the buffer a few milliseconds after almost every value.
The cleanup deletes a gap row when the channel's row before it holds a value less than
0.5 s earlier and the row after it holds a value no later than 0.8.1 would mark a gap:
2.5 x the channel's interval for live rows, 3 x for imported rows (before live_start_ms).
The interval is measured from the channel's own value rows.
"""

import asyncio
import random
import shutil
import sqlite3
import time

import pytest

from custom_components.powerguesser.engine import gap_cleanup
from custom_components.powerguesser.engine.buffer import (
    KIND_GROSS,
    KIND_METERED,
    KIND_PHASE,
    KIND_SESSION,
    BufferDB,
    ChannelSpec,
    GrossLayoutEntry,
)
from custom_components.powerguesser.engine.gap_cleanup import FalseGapScanner

T0 = 1_766_000_000_000  # ms, 2025-12-17
CH = 7
DONE_KEY = "false_gap_cleanup_done"
CUTOFF_KEY = "false_gap_cutoff_ms"


def poll_rows(
    periods_ms: list[int],
    *,
    writes: int = 3,
    spacing_ms: int = 5,
    marker_ms: int | None = 12,
    start: int = T0,
    unav: frozenset[int] | set[int] = frozenset(),
) -> tuple[list[tuple[int, int | None]], dict[int, int]]:
    """Rows of a polled source as 0.8.0 buffered them, and the gap row after each poll.

    periods_ms[k] is the time from poll k to poll k + 1. Poll k writes `writes` values
    `spacing_ms` apart, or one unavailable row if k is in unav. A gap row follows the
    last value of each poll after marker_ms (the 0.8.0 stale timeout; None writes none).
    markers[k] is the gap row after poll k.
    """
    rows: list[tuple[int, int | None]] = []
    markers: dict[int, int] = {}
    t = start
    for k in range(len(periods_ms) + 1):
        if k in unav:
            rows.append((t, None))
        else:
            for i in range(writes):
                rows.append((t + i * spacing_ms, 300 + k % 50))
            if marker_ms is not None:
                markers[k] = t + (writes - 1) * spacing_ms + marker_ms
                rows.append((markers[k], None))
        if k < len(periods_ms):
            t += periods_ms[k]
    return sorted(rows), markers


def scan(
    rows: list[tuple[int, int | None]], *, live_start: int | None = None
) -> set[int]:
    """Timestamps of the rows the scanner deletes, one channel, one pass."""
    scanner = FalseGapScanner({CH: live_start} if live_start is not None else {})
    return {ts for ts, ch in scanner.feed((ts, CH, w) for ts, w in rows) if ch == CH}


def test_live_gap_rows_after_every_poll_are_found() -> None:
    """A 10 s source with 3 writes per poll: every false gap row goes once the
    channel has its 20 spacings; the rows of the first 20 polls and the last stay."""
    rows, markers = poll_rows([10_000] * 59)
    assert scan(rows) == {markers[k] for k in range(20, 59)}


def test_imported_gap_rows_are_found() -> None:
    """The 0.8.0 import put its marker 15 ms after the last report (lr) of each state."""
    rows, markers = poll_rows([10_000] * 59, writes=2, spacing_ms=95, marker_ms=15)
    assert scan(rows, live_start=T0 + 10**9) == {markers[k] for k in range(20, 59)}


def test_a_30_s_source_loses_its_false_gap_rows() -> None:
    """A 30-33 s polled source (the design baseline) with two writes per poll: its next
    value comes more than 30 s after the gap row, so a fixed 30 s window would keep them."""
    rng = random.Random(5)
    periods = [rng.randint(30_000, 33_000) for _ in range(79)]
    rows, markers = poll_rows(periods, writes=2, spacing_ms=10, marker_ms=25)
    assert scan(rows) == {markers[k] for k in range(20, 79)}


@pytest.mark.parametrize(
    ("period_ms", "silence_ms"),
    [(10_000, 600_000), (1_000, 20_000), (1_000, 3_000)],
    ids=["10s-source-10min", "1s-source-20s", "1s-source-3s"],
)
def test_real_silences_stay_marked(period_ms: int, silence_ms: int) -> None:
    """A silence 0.8.1 marks too keeps its gap row, also one shorter than 30 s."""
    periods = [period_ms] * 79
    periods[40] = silence_ms
    rows, markers = poll_rows(periods, writes=2)
    assert scan(rows) == {markers[k] for k in range(20, 79) if k != 40}


@pytest.mark.parametrize(
    ("origin", "gap_ms", "deleted"),
    [
        ("live", 25_000, True),
        ("live", 25_001, False),
        ("live", 27_000, False),
        ("imported", 27_000, True),
        ("imported", 30_000, True),
        ("imported", 30_001, False),
    ],
)
def test_window_is_the_gap_rule_of_the_row_origin(
    origin: str, gap_ms: int, deleted: bool
) -> None:
    """Live rows: 0.8.1 marks a silence longer than 2.5 x the interval; imported rows:
    longer than 3 x. A gap row is false only where 0.8.1 would not have marked."""
    periods = [10_000] * 59
    periods[40] = gap_ms
    rows, markers = poll_rows(periods, writes=1)
    live_start = T0 if origin == "live" else T0 + 10**9
    assert (markers[40] in scan(rows, live_start=live_start)) is deleted


@pytest.mark.parametrize(
    ("period_ms", "unav"),
    [(10_000, {40}), (10_000, {40, 41}), (1_000, {40, 41, 42, 43, 44})],
    ids=["10s-one-poll", "10s-20s", "1s-5s"],
)
def test_unavailable_stretches_stay_marked(period_ms: int, unav: set[int]) -> None:
    """Unavailable rows are written at the poll, not ms after a value; they stay, and so
    does the gap row in front of them (its next row is not a value)."""
    rows, markers = poll_rows([period_ms] * 79, unav=unav)
    removed = scan(rows)
    unavailable = {t for t, w in rows if w is None} - set(markers.values())
    assert len(unavailable) == len(unav)
    assert not unavailable & removed
    assert removed == {markers[k] for k in range(20, 79) if k not in unav and k + 1 not in unav}


def test_lifecycle_markers_stay() -> None:
    """Close and hard-cut recovery markers can sit ms after a value; the row after them is
    the next start's activation marker, never a value."""
    rows, _ = poll_rows([10_000] * 59, writes=1, marker_ms=None)
    close_ts = T0 + 30 * 10_000 + 100
    recovery_ts = T0 + 45 * 10_000 + 1
    act1, act2 = close_ts + 40_000, recovery_ts + 45_000
    rows = [r for r in rows if not (close_ts < r[0] <= act1 + 1 or recovery_ts < r[0] <= act2 + 1)]
    rows += [
        (close_ts, None), (act1, None), (act1 + 1, 400),
        (recovery_ts, None), (act2, None), (act2 + 1, 401),
    ]
    assert scan(sorted(rows)) == set()


@pytest.mark.parametrize(
    ("offset_ms", "deleted"),
    [(499, True), (500, False), (1_250, False), (1_500, False)],
)
def test_only_rows_less_than_half_a_second_after_a_value_qualify(
    offset_ms: int, deleted: bool
) -> None:
    """0.8.1 never writes a gap row that close: its interval is at least 0.5 s, so a stale
    marker comes at least 1.25 s and an import marker at least 1.5 s after the value."""
    rows, markers = poll_rows([10_000] * 59, writes=1, marker_ms=offset_ms)
    assert (markers[40] in scan(rows)) is deleted


def test_no_next_value_keeps_the_row() -> None:
    """The last gap row of a channel has no row after it and stays."""
    rows, markers = poll_rows([10_000] * 30)
    assert markers[30] not in scan(rows)


def test_an_unavailable_write_right_after_a_value_is_taken_for_a_false_gap() -> None:
    """Known limit accepted with option B: an integration that writes unavailable less
    than 0.5 s after a value, and a value again within the window, loses that short gap."""
    rows, _ = poll_rows([10_000] * 59, writes=1, marker_ms=None)
    edge = T0 + 40 * 10_000 + 200
    assert scan(sorted(rows + [(edge, None)])) == {edge}


def test_feeding_in_pieces_gives_the_same_result() -> None:
    """The scanner keeps its state between calls, so chunking does not change a decision,
    also for two channels interleaved."""
    a, _ = poll_rows([10_000] * 99)
    b, _ = poll_rows([1_000] * 999, writes=2, start=T0 + 3)
    rows = sorted([(ts, 1, w) for ts, w in a] + [(ts, 2, w) for ts, w in b])
    whole = set(FalseGapScanner({}).feed(rows))
    scanner = FalseGapScanner({})
    pieces: set[tuple[int, int]] = set()
    for i in range(0, len(rows), 37):
        pieces |= set(scanner.feed(rows[i : i + 37]))
    assert pieces == whole
    assert len(whole) > 100


# --- BufferDB.remove_false_gaps ------------------------------------------------


def _open(path: str) -> BufferDB:
    db = BufferDB(path)
    db.open()
    return db


def _seed(db: BufferDB) -> dict[str, int]:
    """Gross, phase, metered and session channels, all with the 0.8.0 pattern.

    Grid: imported rows (before live_start) and live rows, each part with a 27 s
    silence after poll 40 (marked live, not marked imported). Rows at and after the
    cutoff copy the pattern and must stay.
    """
    specs = [
        ChannelSpec("sensor.grid", "grid", KIND_GROSS),
        ChannelSpec("sensor.l1", "l1", KIND_PHASE),
        ChannelSpec("sensor.washer_power", "metered", KIND_METERED),
        ChannelSpec("sensor.plug", "session", KIND_SESSION),
    ]
    ids = db.ensure_channels(specs, [GrossLayoutEntry("grid", "direct", ("sensor.grid",))])
    grid, l1 = ids[("sensor.grid", "grid")], ids[("sensor.l1", "l1")]
    washer, plug = ids[("sensor.washer_power", "metered")], ids[("sensor.plug", "session")]
    periods = [10_000] * 59
    periods[40] = 27_000
    live_t0 = T0 + 86_400_000
    live, _ = poll_rows(periods, start=live_t0)
    imported, _ = poll_rows(periods, writes=2, spacing_ms=95, marker_ms=15)
    phase, _ = poll_rows([10_000] * 59, start=live_t0)
    db.write_batch(
        [(ts, grid, w) for ts, w in live]
        + [(ts, l1, w) for ts, w in phase]
        + [(ts, washer, w) for ts, w in phase]
        + [(ts, plug, w) for ts, w in phase]
    )
    db.insert_bootstrap([(ts, grid, w) for ts, w in imported], grid, live_t0)
    # rows of the running 0.8.1, an hour after the first open (the buffer's cutoff)
    after_start = int(time.time() * 1000) + 3_600_000
    after, _ = poll_rows([10_000] * 59, start=after_start)
    db.write_batch([(ts, grid, w) for ts, w in after])
    return {"grid": grid, "l1": l1, "washer": washer, "plug": plug, "after": after_start}


def _rows(path: str) -> list[tuple[int, int, int | None]]:
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT ts, ch, w FROM samples ORDER BY ts, ch").fetchall()
    finally:
        conn.close()


def test_remove_false_gaps_cleans_gross_and_phase_rows_before_the_cutoff(tmp_path) -> None:
    """Only gross and phase channels, only rows before the first 0.8.1 open; per channel
    counts; the done marker is set."""
    path = str(tmp_path / "buffer.sqlite")
    db = _open(path)
    try:
        ids = _seed(db)
        before = _rows(path)
        removed = db.remove_false_gaps()
        after = _rows(path)
        gone = set(before) - set(after)
        assert set(after) <= set(before)

        cutoff = ids["after"]
        assert int(db.get_meta(CUTOFF_KEY)) < cutoff
        assert all(w is None and ts < cutoff for ts, _ch, w in gone)
        assert {ch for _ts, ch, _w in gone} == {ids["grid"], ids["l1"]}
        # grid imported: polls 20-58, the 27 s silence included (0.8.1 imports it
        # unmarked); grid live: polls 0-58 (the interval carries over from the imported
        # rows) without the 27 s silence, which 0.8.1 marks live; l1: polls 20-58.
        assert removed == {ids["grid"]: 39 + 58, ids["l1"]: 39}
        assert db.get_meta(DONE_KEY) == "1"
        for ch in (ids["washer"], ids["plug"]):
            assert [r for r in before if r[1] == ch] == [r for r in after if r[1] == ch]
        assert [r for r in before if r[0] >= cutoff] == [r for r in after if r[0] >= cutoff]
    finally:
        db.close_clean()


def test_remove_false_gaps_runs_once_per_buffer(tmp_path) -> None:
    """With the marker set, a later call does nothing and returns None, also after a
    reopen and with new rows of the same shape before the cutoff."""
    path = str(tmp_path / "buffer.sqlite")
    db = _open(path)
    ids = _seed(db)
    assert db.remove_false_gaps()
    db.close_clean()

    db = _open(path)
    try:
        more, _ = poll_rows([10_000] * 59, start=T0 + 5 * 86_400_000)
        db.insert_bootstrap([(ts, ids["grid"], w) for ts, w in more], ids["grid"], 0)
        before = _rows(path)
        assert db.remove_false_gaps() is None
        assert _rows(path) == before
    finally:
        db.close_clean()


def test_cutoff_is_the_first_open_and_kept(tmp_path) -> None:
    """The cutoff is written once, at the first open by 0.8.1, so rows of a later start
    are never scanned, also when a run was interrupted."""
    path = str(tmp_path / "buffer.sqlite")
    db = _open(path)
    first = db.get_meta(CUTOFF_KEY)
    db.close_clean()
    assert first is not None and int(first) > T0
    db = _open(path)
    try:
        assert db.get_meta(CUTOFF_KEY) == first
    finally:
        db.close_clean()


@pytest.mark.parametrize("where", ["empty", "missing"])
def test_remove_false_gaps_on_an_empty_or_new_buffer(tmp_path, where: str) -> None:
    """An empty buffer and a buffer file that did not exist: nothing to scan, no channel
    reported, the marker is set."""
    path = tmp_path / ("buffer.sqlite" if where == "empty" else "new/dir/buffer.sqlite")
    db = _open(str(path))
    try:
        if where == "empty":
            db.ensure_channels([ChannelSpec("sensor.grid", "grid", KIND_GROSS)], [])
        assert db.remove_false_gaps() == {}
        assert db.get_meta(DONE_KEY) == "1"
    finally:
        db.close_clean()


def test_chunk_size_does_not_change_the_result(tmp_path) -> None:
    """Chunks of 1 s give the same rows as the default chunks."""
    path_a = str(tmp_path / "a.sqlite")
    db = _open(path_a)
    _seed(db)
    db.close_clean()
    path_b = str(tmp_path / "b.sqlite")
    shutil.copyfile(path_a, path_b)
    for path, chunk_ms in ((path_a, None), (path_b, 1_000)):
        db = _open(path)
        try:
            if chunk_ms is None:
                db.remove_false_gaps()
            else:
                db.remove_false_gaps(chunk_ms=chunk_ms)
        finally:
            db.close_clean()
    assert _rows(path_a) == _rows(path_b)


def test_an_interrupted_run_raises_and_finishes_at_the_next_start(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Closing the buffer mid-run (HA stops) ends the run with a sqlite3 error and no
    marker; the next run removes exactly what one uninterrupted run removes."""
    path = str(tmp_path / "buffer.sqlite")
    ref_path = str(tmp_path / "ref.sqlite")
    db = _open(path)
    _seed(db)
    db.close_clean()
    shutil.copyfile(path, ref_path)
    db = _open(ref_path)
    db.remove_false_gaps()
    db.close_clean()

    db = _open(path)
    real_feed = FalseGapScanner.feed
    calls = {"n": 0}

    def _feed_then_close(self, rows):
        out = real_feed(self, rows)
        calls["n"] += 1
        if calls["n"] == 3:
            db.close_clean()
        return out

    monkeypatch.setattr(gap_cleanup.FalseGapScanner, "feed", _feed_then_close)
    with pytest.raises(sqlite3.ProgrammingError):
        db.remove_false_gaps(chunk_ms=60_000)
    monkeypatch.setattr(gap_cleanup.FalseGapScanner, "feed", real_feed)

    db = _open(path)
    try:
        assert db.get_meta(DONE_KEY) is None
        db.remove_false_gaps()
        assert db.get_meta(DONE_KEY) == "1"
    finally:
        db.close_clean()
    assert _rows(path) == _rows(ref_path)


def test_a_row_written_again_meanwhile_is_not_deleted(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The delete only takes rows that are still NULL: a value written to the same key
    between the scan and the delete (the lock is released in between) survives."""
    path = str(tmp_path / "buffer.sqlite")
    db = _open(path)
    try:
        ids = _seed(db)
        real_feed = FalseGapScanner.feed
        rewritten: list[tuple[int, int]] = []

        def _feed_then_write(self, rows):
            out = real_feed(self, rows)
            if out and not rewritten:
                ts, ch = out[0]
                db.write_batch([(ts, ch, 1234)])
                rewritten.append((ts, ch))
            return out

        monkeypatch.setattr(gap_cleanup.FalseGapScanner, "feed", _feed_then_write)
        removed = db.remove_false_gaps()
        ts, ch = rewritten[0]
        assert (ts, ch, 1234) in _rows(path)
        assert removed[ids["grid"]] == 39 + 58 - (ch == ids["grid"])
    finally:
        db.close_clean()


async def test_remove_false_gaps_refuses_the_event_loop(tmp_path) -> None:
    """Like every BufferDB method, the cleanup raises when called on an event loop."""
    db = BufferDB(str(tmp_path / "buffer.sqlite"))
    await asyncio.get_running_loop().run_in_executor(None, db.open)
    try:
        with pytest.raises(RuntimeError, match="BufferDB called from an event loop thread"):
            db.remove_false_gaps()
    finally:
        await asyncio.get_running_loop().run_in_executor(None, db.close_clean)
