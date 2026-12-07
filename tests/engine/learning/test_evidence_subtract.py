"""D-18 / D-18a / D-24: read-time removal of dismissed runs from a stored entry.

Plan 13-11 Task 1. ``evidence.subtract_runs`` adjusts a stored evidence entry so
that, on the first read after a dismissal, the target's heatmap and figures no
longer count the removed run:

* the exactness oracle (complete entry): for a synthetic Europe/Berlin table whose
  runs are all stored, ``subtract_runs(build_evidence(all), removed)`` equals
  ``build_evidence(remaining)`` exactly, the DST fall-back case included (D-18);
* D-18a: a larger target (more runs than the 25 stored occurrences) keeps its
  median/percentile figures and names them in ``figures_pending``;
* D-24: a complete entry whose remaining runs disagree on phase keeps the stored
  phase and names ``["profile.phase"]`` in ``figures_pending``.

Tables are built with the ``test_evidence.py`` helpers; the comparisons are
exact, with no tolerance.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import copy

from custom_components.powerguesser.engine.learning.evidence import (
    MIN_RHYTHM_RUNS,
    build_evidence,
    subtract_runs,
)
from tests.engine.learning.test_evidence import make_table

_NOW = "2026-12-06T00:00:00+00:00"
_STEP_MS = 30_000
_BERLIN = ZoneInfo("Europe/Berlin")

# D-18a / D-24: the median/percentile figures an incomplete entry keeps.
_PENDING_KEYS = sorted(
    [
        "profile.step_w",
        "profile.dur_s",
        "profile.wh_per_run",
        "profile.phase",
        "rhythm.tod",
        "rhythm.gap_median_s",
        "rhythm.gap_p90_s",
        "rhythm.active_days",
    ]
)

_ORACLE_KEYS = (
    "n_runs",
    "first_ms",
    "last_ms",
    "occurrences",
    "heat",
    "rhythm",
    "profile",
    "hints",
)


def _berlin_ms(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> int:
    """An absolute ms for a Europe/Berlin wall time."""
    local = datetime(year, month, day, hour, minute, tzinfo=_BERLIN)
    return int(local.timestamp() * 1000)


def _midnights(dates: list[tuple[int, int, int]]) -> list[int]:
    """The local midnights of the given dates, as epoch ms."""
    return [_berlin_ms(y, m, d) for (y, m, d) in dates]


def _weekday(ms: int) -> int:
    return datetime.fromtimestamp(ms / 1000.0, _BERLIN).weekday()


def _build(
    table: dict,
    rows: set[int],
    *,
    bounds: list[int],
    valid_days: list[int],
    tz_name: str | None = "Europe/Berlin",
    now_iso: str = _NOW,
    source: str = "run",
) -> dict:
    """One evidence entry from a table for the given claimed rows."""
    return build_evidence(
        table,
        {"sig": set(rows)},
        start_ms=0,
        step_ms=_STEP_MS,
        day_bounds_ms=bounds,
        valid_days=valid_days,
        now_iso=now_iso,
        source=source,
        tz_name=tz_name,
    )["sig"]


def _table(
    starts: list[int],
    *,
    shares: tuple[list[float], list[float], list[float]],
    energy: list[float] | None = None,
    dur_s: float = 600.0,
) -> dict:
    """A switched-run table whose row index order equals the (ascending) start order."""
    for start in starts:
        assert start % _STEP_MS == 0, "Berlin wall times must be grid-aligned"
    n = len(starts)
    if energy is None:
        energy = [50.0 + i for i in range(n)]
    return make_table(
        start_i=[s // _STEP_MS for s in starts],
        kind=[0] * n,
        rise_w=[2000.0] * n,
        dur_s=[dur_s] * n,
        energy_wh=[float(e) for e in energy],
        dow=[_weekday(s) for s in starts],
        shares=shares,
    )


def _assert_oracle(actual: dict, expected: dict) -> None:
    """Every figure equals the entry the evidence stage would build (D-18)."""
    for key in _ORACLE_KEYS:
        assert actual[key] == expected[key], (
            f"{key}:\n  actual   = {actual[key]!r}\n  expected = {expected[key]!r}"
        )
    assert "figures_pending" not in actual


def _june(day_count: int = 12) -> tuple[list[int], list[int], list[int], tuple]:
    """``day_count`` runs at 07:00 local over consecutive June days, all on l1."""
    starts = [_berlin_ms(2026, 6, 1 + d, 7, 0) for d in range(day_count)]
    bounds = _midnights([(2026, 6, 1 + d) for d in range(day_count + 1)])
    valid = list(range(day_count))
    shares = ([0.9] * day_count, [0.05] * day_count, [0.05] * day_count)
    return starts, bounds, valid, shares


# ---------------------------------------------------------------------------
# D-18: the exactness oracle
# ---------------------------------------------------------------------------


def test_exactness_oracle_newest_oldest_middle_and_two() -> None:
    """subtract_runs equals build_evidence over the remaining runs, exactly."""
    starts, bounds, valid, shares = _june()
    table = _table(starts, shares=shares)
    full = _build(table, set(range(12)), bounds=bounds, valid_days=valid)

    for removed_rows in ([11], [0], [6], [2, 9]):
        remaining = set(range(12)) - set(removed_rows)
        expected = _build(table, remaining, bounds=bounds, valid_days=valid)
        actual = subtract_runs(full, [starts[r] for r in removed_rows])
        _assert_oracle(actual, expected)


def test_exactness_oracle_dst_fall_back_tod_and_heat() -> None:
    """On the fall-back day tod uses elapsed minutes and heat the wall-clock cell (D-18)."""
    starts = [
        _berlin_ms(2026, 10, 23, 10, 0),
        _berlin_ms(2026, 10, 24, 10, 0),
        _berlin_ms(2026, 10, 25, 1, 30),  # CEST, before the repeated hour
        _berlin_ms(2026, 10, 25, 3, 30),  # CET, after the repeated hour
        _berlin_ms(2026, 10, 25, 5, 0),
        _berlin_ms(2026, 10, 26, 10, 0),
    ]
    bounds = _midnights([(2026, 10, 23 + d) for d in range(5)])
    valid = list(range(5))
    shares = ([0.9] * 6, [0.05] * 6, [0.05] * 6)
    table = _table(starts, shares=shares)
    full = _build(table, set(range(6)), bounds=bounds, valid_days=valid)

    # Removing the run at 03:30 CET still leaves 5 runs (rhythm stays).
    actual = subtract_runs(full, [starts[3]])
    expected = _build(table, {0, 1, 2, 4, 5}, bounds=bounds, valid_days=valid)
    _assert_oracle(actual, expected)

    # The removed fall-back run's heat cell is the wall-clock cell _heat uses.
    local = datetime.fromtimestamp(starts[3] / 1000.0, _BERLIN)
    assert local.weekday() == 6 and local.hour == 3  # Sunday, hour 3 (CET)
    assert full["heat"]["counts"][6][3] == 1
    assert actual["heat"]["counts"][6][3] == 0

    # Removing an ordinary run keeps the DST tod exact too.
    actual2 = subtract_runs(full, [starts[0]])
    expected2 = _build(table, {1, 2, 3, 4, 5}, bounds=bounds, valid_days=valid)
    _assert_oracle(actual2, expected2)


def test_rhythm_boundary_min_runs() -> None:
    """5 runs minus one give rhythm None (MIN_RHYTHM_RUNS); 6 minus one give the 5-run rhythm."""
    starts = [_berlin_ms(2026, 6, 1 + d, 7, 0) for d in range(6)]
    bounds = _midnights([(2026, 6, 1 + d) for d in range(7)])
    valid = list(range(6))
    shares = ([0.9] * 6, [0.05] * 6, [0.05] * 6)
    table = _table(starts, shares=shares)

    six = _build(table, set(range(6)), bounds=bounds, valid_days=valid)
    assert six["rhythm"] is not None
    out5 = subtract_runs(six, [starts[0]])
    exp5 = _build(table, {1, 2, 3, 4, 5}, bounds=bounds, valid_days=valid)
    assert out5["rhythm"] == exp5["rhythm"]
    assert out5["n_runs"] == MIN_RHYTHM_RUNS

    five = _build(table, {1, 2, 3, 4, 5}, bounds=bounds, valid_days=valid)
    out4 = subtract_runs(five, [starts[1]])
    assert out4["rhythm"] is None
    assert out4["n_runs"] == 4


def test_heat_only_the_removed_cell_changes_and_sums_to_remaining() -> None:
    """The removed run's cell drops by one, every other cell unchanged (D-18)."""
    starts, bounds, valid, shares = _june()
    table = _table(starts, shares=shares)
    full = _build(table, set(range(12)), bounds=bounds, valid_days=valid)
    actual = subtract_runs(full, [starts[4]])

    before = full["heat"]["counts"]
    after = actual["heat"]["counts"]
    diffs = [
        (row, col, before[row][col] - after[row][col])
        for row in range(7)
        for col in range(24)
        if before[row][col] != after[row][col]
    ]
    assert diffs == [(_weekday(starts[4]), 7, 1)]
    assert sum(sum(row) for row in after) == 11


# ---------------------------------------------------------------------------
# Phase (D-18a rule, D-24)
# ---------------------------------------------------------------------------


def test_phase_none_when_no_run_left() -> None:
    """Removing every run gives phase None / phase_available False, as over no rows."""
    starts, bounds, valid, shares = _june()
    table = _table(starts, shares=shares)
    full = _build(table, set(range(12)), bounds=bounds, valid_days=valid)

    actual = subtract_runs(full, starts)
    assert actual["n_runs"] == 0
    assert actual["profile"]["phase"] is None
    assert actual["profile"]["phase_available"] is False
    assert "figures_pending" not in actual
    _assert_oracle(actual, _build(table, set(), bounds=bounds, valid_days=valid))


def test_phase_unanimous_remaining_is_exact() -> None:
    """Remaining runs all on l2 give phase l2, phase_available as stored, no pending."""
    starts = [_berlin_ms(2026, 6, 1 + d, 7, 0) for d in range(6)]
    bounds = _midnights([(2026, 6, 1 + d) for d in range(7)])
    valid = list(range(6))
    shares = ([0.05] * 6, [0.9] * 6, [0.05] * 6)
    table = _table(starts, shares=shares)
    full = _build(table, set(range(6)), bounds=bounds, valid_days=valid)
    assert full["profile"]["phase"] == "l2"

    actual = subtract_runs(full, [starts[0]])
    assert actual["n_runs"] == 5
    assert actual["profile"]["phase"] == "l2"
    assert actual["profile"]["phase_available"] == full["profile"]["phase_available"]
    assert "figures_pending" not in actual


def test_phase_mixed_keeps_stored_with_pending() -> None:
    """A complete entry of 10 runs (8 l1, 2 l2) minus one l1 keeps the stored phase (D-24)."""
    starts = [_berlin_ms(2026, 6, 1 + d, 7, 0) for d in range(10)]
    bounds = _midnights([(2026, 6, 1 + d) for d in range(11)])
    valid = list(range(10))
    shares = ([0.9] * 8 + [0.05] * 2, [0.05] * 8 + [0.9] * 2, [0.05] * 10)
    table = _table(starts, shares=shares)
    full = _build(table, set(range(10)), bounds=bounds, valid_days=valid)

    actual = subtract_runs(full, [starts[0]])  # one l1 run
    assert actual["profile"]["phase"] == full["profile"]["phase"]
    assert actual["profile"]["phase_available"] == full["profile"]["phase_available"]
    assert actual["figures_pending"] == ["profile.phase"]

    expected = _build(table, {1, 2, 3, 4, 5, 6, 7, 8, 9}, bounds=bounds, valid_days=valid)
    for key in ("n_runs", "first_ms", "last_ms", "occurrences", "heat", "rhythm", "hints"):
        assert actual[key] == expected[key]
    assert actual["profile"]["step_w"] == expected["profile"]["step_w"]
    assert actual["profile"]["dur_s"] == expected["profile"]["dur_s"]
    assert actual["profile"]["wh_per_run"] == expected["profile"]["wh_per_run"]
    assert actual["profile"]["wh_per_day"] == expected["profile"]["wh_per_day"]


# ---------------------------------------------------------------------------
# D-18a: an entry holding more runs than it stores
# ---------------------------------------------------------------------------


def _forty_run_entry(tz_name: str | None = "Europe/Berlin") -> dict:
    """A real build_evidence entry over 40 runs (n_runs 40, only 25 stored)."""
    base = datetime(2026, 5, 1, 7, 0, tzinfo=_BERLIN)
    starts = [int((base + timedelta(days=i)).timestamp() * 1000) for i in range(40)]
    bounds = [
        int((datetime(2026, 5, 1, tzinfo=_BERLIN) + timedelta(days=d)).timestamp() * 1000)
        for d in range(41)
    ]
    valid = list(range(40))
    shares = ([0.9] * 40, [0.05] * 40, [0.05] * 40)
    table = _table(starts, shares=shares)
    entry = _build(table, set(range(40)), bounds=bounds, valid_days=valid, tz_name=tz_name)
    assert entry["n_runs"] == 40 and len(entry["occurrences"]) == 25
    return entry


def test_incomplete_entry_keeps_median_figures_named_in_pending() -> None:
    """A 40-run entry minus one stored run adjusts counts and names the kept figures (D-18a)."""
    full = _forty_run_entry()
    removed = full["occurrences"][0]["start_ms"]  # newest stored run
    actual = subtract_runs(full, [removed])

    assert actual["n_runs"] == 39
    assert actual["first_ms"] == full["first_ms"]  # oldest run never stored, never removed
    remaining_stored = [occ["start_ms"] for occ in full["occurrences"][1:]]
    assert actual["last_ms"] == max(remaining_stored)

    assert sum(sum(row) for row in actual["heat"]["counts"]) == 39
    assert sum(actual["rhythm"]["dow_counts"]) == 39

    observed = int(full["window"]["observed_days"])
    assert actual["rhythm"]["runs_per_day"] == 39 / observed
    assert actual["rhythm"]["runs_per_week"] == 7.0 * 39 / observed

    removed_energy = next(
        occ["energy_wh"] for occ in full["occurrences"] if occ["start_ms"] == removed
    )
    assert actual["profile"]["wh_per_day"] == full["profile"]["wh_per_day"] - (
        removed_energy / observed
    )

    for key in ("step_w", "dur_s", "wh_per_run", "phase"):
        assert actual["profile"][key] == full["profile"][key]
    for key in ("tod", "gap_median_s", "gap_p90_s", "active_days"):
        assert actual["rhythm"][key] == full["rhythm"][key]
    assert actual["hints"] == full["hints"]
    assert actual["figures_pending"] == _PENDING_KEYS


def test_incomplete_wh_per_day_clamped_and_none_safe() -> None:
    """wh_per_day never goes below 0.0 and stays None when it was None (D-18a)."""
    full = _forty_run_entry()
    removed = full["occurrences"][0]["start_ms"]

    tiny = copy.deepcopy(full)
    tiny["profile"]["wh_per_day"] = 0.001
    assert subtract_runs(tiny, [removed])["profile"]["wh_per_day"] == 0.0

    missing = copy.deepcopy(full)
    missing["profile"]["wh_per_day"] = None
    assert subtract_runs(missing, [removed])["profile"]["wh_per_day"] is None


# ---------------------------------------------------------------------------
# Empty / purity / no-zone edge
# ---------------------------------------------------------------------------


def test_removing_nothing_and_everything() -> None:
    """Removing nothing is an equal dict; removing all equals build_evidence over none."""
    starts, bounds, valid, shares = _june()
    table = _table(starts, shares=shares)
    full = _build(table, set(range(12)), bounds=bounds, valid_days=valid)
    before = copy.deepcopy(full)

    nothing = subtract_runs(full, [])
    assert nothing == full
    assert "figures_pending" not in nothing

    empty = subtract_runs(full, starts)
    _assert_oracle(empty, _build(table, set(), bounds=bounds, valid_days=valid))

    # The input dict is never mutated.
    assert full == before


def test_input_never_mutated() -> None:
    """A partial removal leaves the stored entry byte-for-byte unchanged."""
    starts, bounds, valid, shares = _june()
    table = _table(starts, shares=shares)
    full = _build(table, set(range(12)), bounds=bounds, valid_days=valid)
    before = copy.deepcopy(full)
    _ = subtract_runs(full, [starts[3]])
    assert full == before


def test_heat_none_keeps_heat_dow_and_tod() -> None:
    """Without a usable zone heat stays None and dow_counts/tod keep their stored values."""
    starts = [_berlin_ms(2026, 6, 1 + d, 7, 0) for d in range(6)]
    bounds = _midnights([(2026, 6, 1 + d) for d in range(7)])
    valid = list(range(6))
    shares = ([0.9] * 6, [0.05] * 6, [0.05] * 6)
    table = _table(starts, shares=shares)
    full = _build(table, set(range(6)), bounds=bounds, valid_days=valid, tz_name=None)
    assert full["heat"] is None

    actual = subtract_runs(full, [starts[0]])
    assert actual["n_runs"] == 5
    assert actual["heat"] is None
    assert actual["rhythm"]["dow_counts"] == full["rhythm"]["dow_counts"]
    assert actual["rhythm"]["tod"] == full["rhythm"]["tod"]
    assert actual["rhythm"]["active_days"] == full["rhythm"]["active_days"]
    # The kept local-time figures are *named* so a client never shows them as if
    # they still described ``n_runs`` (review round 2, #5).
    assert actual["figures_pending"] == [
        "rhythm.active_days",
        "rhythm.dow_counts",
        "rhythm.tod",
    ]


def test_incomplete_entry_without_a_zone_names_dow_counts_pending() -> None:
    """An incomplete entry with no usable heat zone names the kept dow_counts pending (round 3, #2).

    The dropped run's weekday is unknown without the zone, so the kept
    ``dow_counts`` is stale exactly like the complete path's and must be named in
    ``figures_pending`` rather than shown as if it still described ``n_runs``.
    """
    full = _forty_run_entry(tz_name=None)
    assert full["heat"] is None
    removed = full["occurrences"][0]["start_ms"]
    actual = subtract_runs(full, [removed])

    assert actual["rhythm"]["dow_counts"] == full["rhythm"]["dow_counts"]
    assert actual["figures_pending"] == sorted([*_PENDING_KEYS, "rhythm.dow_counts"])


def test_dow_counts_decrement_has_a_floor() -> None:
    """A stale ``dow_counts`` slot never goes negative (review round 3, #3)."""
    starts, bounds, valid, shares = _june()
    table = _table(starts, shares=shares)
    full = _build(table, set(range(12)), bounds=bounds, valid_days=valid)
    removed = 4
    weekday = _weekday(starts[removed])
    # A hand-edited/stale store whose count for that weekday is already 0.
    full["rhythm"]["dow_counts"][weekday] = 0
    actual = subtract_runs(full, [starts[removed]])
    # The decrement is floored like the heat cell (max(0, ...)), never -1.
    assert actual["rhythm"]["dow_counts"][weekday] == 0
