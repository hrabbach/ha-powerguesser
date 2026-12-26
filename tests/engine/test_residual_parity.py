"""One residual builder (DET-08, D-03): streaming vs batch parity, idempotency,
the timestamp tie rule, and the R1/R3 candidate rules."""

from __future__ import annotations

import math

import numpy as np
import pytest

from custom_components.powerguesser.engine.learning.series import resample_hold
from custom_components.powerguesser.engine.model import Role
from custom_components.powerguesser.engine.residual import (
    GRID_GUARD_S,
    HOLD_STEP_W,
    METERED_HOLD_MS,
    PLUG_MEMORY,
    EmitSample,
    ResidualBuilder,
    build_residual,
)
from custom_components.powerguesser.engine.settle import SettleAligner

GRID_MS = 30_000
T0_MS = 1_800_000_000_000  # an epoch multiple of the 30 s grid
T0_S = T0_MS / 1000.0


def _grid_ts(n: int, start_ms: int = T0_MS, step_ms: int = GRID_MS) -> np.ndarray:
    return start_ms + np.arange(n, dtype=np.int64) * step_ms


def _stream_emit(
    gross: list[float],
    plugs: dict[str, list[tuple[float, float | None]]],
    *,
    start_ms: int = T0_MS,
    step_ms: int = GRID_MS,
    rule: str = "emit",
) -> list[tuple[int, float]]:
    """Drive the streaming builder over grid-aligned rows; returns (ts_ms, residual)."""
    builder = ResidualBuilder(rule)
    grid = _grid_ts(len(gross), start_ms, step_ms)
    events: list[tuple[float, int, str, float | None]] = []
    for eid, rows in plugs.items():
        for ts_s, w in rows:
            events.append((ts_s, 0, eid, w))
    for ts_ms in grid:
        events.append((ts_ms / 1000.0, 1, "", None))
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    out: list[tuple[int, float]] = []
    idx = 0
    for ts_s, kind, eid, w in events:
        if kind == 0:
            builder.on_plug(ts_s, eid, w)
        else:
            if idx >= len(gross):
                continue
            sample = builder.on_gross_emit(ts_s)
            assert sample is not None
            out.append((int(round(ts_s * 1000)), gross[idx] - sample.metered_w))
            idx += 1
        for released in builder.poll(ts_s):
            # Hold releases are appended with their release timestamp.
            out.append(
                (int(round(released.ts * 1000)), math.nan - released.metered_w)
            )
    return out


def test_streaming_emit_reads_plugs_at_the_emit_time_and_holds_a_null_plug() -> None:
    builder = ResidualBuilder("emit")
    builder.seed_plug("p1", 0.0)
    builder.seed_plug("p2", 0.0)

    builder.on_plug(T0_S + 10.0, "p1", 200.0)
    assert builder.on_gross_emit(T0_S + 30.0).metered_w == 200.0

    # A None plug holds its last finite value for METERED_HOLD_MS, then 0 W.
    builder.on_plug(T0_S + 45.0, "p1", None)
    assert builder.on_gross_emit(T0_S + 60.0).metered_w == 200.0
    assert builder.on_gross_emit(T0_S + 345.0).metered_w == 200.0
    assert builder.on_gross_emit(T0_S + 360.0).metered_w == 0.0


def test_live_emit_has_no_metered_hold_while_the_learning_grid_rule_still_holds() -> None:
    """26-07 regression fix: the live emit path counts a NULL plug row as 0 W.

    compute_snapshot counted a None metered value as 0 W at once; the hub and
    the replay mirror therefore build their live "emit" builder with hold_ms=0.
    The learning "grid" rule (owner pick C) keeps the METERED_HOLD_MS hold.
    """
    live = ResidualBuilder("emit", hold_ms=0)
    live.seed_plug("p1", 0.0)
    live.on_plug(T0_S + 10.0, "p1", 200.0)
    assert live.on_gross_emit(T0_S + 30.0).metered_w == 200.0
    live.on_plug(T0_S + 45.0, "p1", None)
    # Not held, not even at the NULL row's own timestamp or on a later write.
    assert live.on_gross_emit(T0_S + 45.0).metered_w == 0.0
    assert live.on_gross_emit(T0_S + 60.0).metered_w == 0.0
    assert live.on_gross_emit(T0_S + 300.0).metered_w == 0.0

    # The learning grid rule still holds the last finite value for the full
    # METERED_HOLD_MS after the first NULL row of the run.
    grid = build_residual(
        [1000.0, 1000.0, 1000.0, 1000.0],
        {
            "p": [
                (T0_MS - GRID_MS, 0),
                (T0_MS + 10_000, 200),
                (T0_MS + 45_000, None),
            ]
        },
        GRID_MS,
        "grid",
        start_ms=T0_MS,
    )
    assert grid.plugs["p"][1] == 200.0  # 30 s: finite row
    assert grid.plugs["p"][2] == 200.0  # 60 s: still inside the 300 s hold
    assert grid.plugs["p"][3] == 200.0  # 90 s: still held
    assert grid.residual[2] == 800.0  # 1000 - 200, not 1000 - 0


def test_batch_emit_equals_streaming_at_the_emit_times_and_is_idempotent() -> None:
    gross = [1000.0, 1000.0, 1200.0, 1200.0, 900.0]
    grid = _grid_ts(len(gross))
    plugs_ms = {
        "p1": [
            (T0_MS - GRID_MS, 0),
            (T0_MS + 10_000, 200),
            (T0_MS + 45_000, None),
            (T0_MS + 125_000, 350),
        ],
        "p2": [
            (T0_MS - GRID_MS, 50),
            (T0_MS + 70_000, 120),
        ],
    }
    plugs_s = {
        eid: [(ts / 1000.0, w) for ts, w in rows] for eid, rows in plugs_ms.items()
    }
    streamed = _stream_emit(gross, plugs_s)

    first = build_residual(
        gross, plugs_ms, GRID_MS, "emit", start_ms=T0_MS, emit_times_ms=grid
    )
    second = build_residual(
        gross, plugs_ms, GRID_MS, "emit", start_ms=T0_MS, emit_times_ms=grid
    )
    expected = [(int(ts), float(g - s)) for ts, g, s in zip(grid, gross, [
        0.0 + 50.0,
        200.0 + 50.0,
        200.0 + 50.0,
        200.0 + 120.0,
        200.0 + 120.0,
    ])]
    assert list(first.samples) == streamed == expected
    assert np.array_equal(first.residual, second.residual)
    assert np.array_equal(first.plugs["p1"], second.plugs["p1"], equal_nan=True)
    assert np.array_equal(first.plugs["p2"], second.plugs["p2"], equal_nan=True)


def test_a_plug_row_at_the_emit_timestamp_counts_in_both_paths() -> None:
    gross = [1000.0, 1000.0]
    grid = _grid_ts(len(gross))
    plugs_ms = {
        "p1": [
            (T0_MS - GRID_MS, 0),
            (T0_MS, 300),            # tie with the first emit
            (T0_MS + GRID_MS, 700),  # tie with the second emit
        ]
    }
    streamed = _stream_emit(
        gross, {"p1": [(ts / 1000.0, w) for ts, w in plugs_ms["p1"]]}
    )
    batch = build_residual(
        gross, plugs_ms, GRID_MS, "emit", start_ms=T0_MS, emit_times_ms=grid
    )
    assert list(batch.samples) == streamed
    assert batch.samples[0][1] == 700.0  # 1000 - 300
    assert batch.samples[1][1] == 300.0  # 1000 - 700


def _drive_stream_hold(
    *,
    roles: dict[str, Role] | None,
    plugs: dict[str, list[tuple[float, float | None]]],
    meters: dict[str, list[tuple[float, float | None]]] | None,
    emit_times: list[float],
    profiled_interval=None,
    tick_s: float = 10.0,
) -> list[EmitSample]:
    """Drive a streaming hold builder with an aligner like the batch path does."""
    builder = ResidualBuilder("hold", roles=roles)
    aligner = (
        SettleAligner(dict(roles or {}), profiled_interval=profiled_interval)
        if roles is not None
        else None
    )
    events: list[tuple[float, int, int, tuple]] = []
    for p_idx, (eid, rows) in enumerate(plugs.items()):
        for ts, w in rows:
            events.append((float(ts), 0, p_idx, ("plug", eid, w)))
    if meters is not None:
        for m_idx, (eid, rows) in enumerate(sorted(meters.items())):
            for ts, w in rows:
                events.append((float(ts), 1, m_idx, ("meter", eid, w)))
    for e_idx, ts in enumerate(sorted(set(emit_times))):
        events.append((float(ts), 2, e_idx, ("emit", ts)))
    events.sort(key=lambda item: (item[0], item[1], item[2]))

    collected: list[EmitSample] = []
    previous: dict[str, float | None] = {}
    next_tick: float | None = None

    def advance_ticks(to_s: float) -> None:
        nonlocal next_tick
        if aligner is None:
            return
        if next_tick is None:
            next_tick = to_s + tick_s
            return
        while next_tick < to_s:
            aligner.on_tick(next_tick)
            next_tick += tick_s

    for ts, _rank, _seq, payload in events:
        deadline = builder.next_deadline
        while deadline is not None and deadline <= ts:
            collected.extend(builder.poll(deadline))
            deadline = builder.next_deadline
        advance_ticks(ts)
        kind = payload[0]
        if kind == "plug":
            _, eid, w = payload
            builder.on_plug(ts, eid, w)
            collected.extend(builder.poll(ts))
        elif kind == "meter":
            _, eid, w = payload
            builder.on_meter(ts, eid, w, reported=False)
            collected.extend(builder.poll(ts))
            if aligner is not None:
                reported = eid in previous and previous[eid] == w
                previous[eid] = w
                aligner.on_sample(eid, w, ts, reported=reported)
        else:
            _, emit_ts = payload
            on_change = (
                frozenset(
                    str(e) for e in aligner.status(emit_ts).on_change_sources
                )
                if aligner is not None
                else frozenset()
            )
            sample = builder.on_gross_emit(emit_ts, on_change=on_change)
            if sample is not None:
                collected.append(sample)
            collected.extend(builder.poll(emit_ts))
    while builder.next_deadline is not None:
        collected.extend(builder.poll(builder.next_deadline))
    return collected


def test_hold_delays_an_emission_until_the_changed_plug_and_the_meter_report() -> None:
    builder = ResidualBuilder("hold")
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "grid", 1000.0)
    assert builder.on_gross_emit(0.0).metered_w == 0.0

    builder.on_plug(5.0, "p", 400.0)
    builder.on_meter(10.0, "grid", 1000.0)
    assert builder.on_gross_emit(10.0) is None  # held: plug has not reported again

    builder.on_plug(12.0, "p", 400.0)  # new sample: the plug reported again
    assert builder.poll(12.0) == []  # the meter has not reported since 12 s
    # D-35 amendment: the 10 s write began the emission's own poll; a write
    # inside that poll (17 s) is not a new poll report.
    builder.on_meter(17.0, "grid", 1000.0)
    assert builder.poll(17.0) == []
    builder.on_meter(20.0, "grid", 1000.0)  # first write of the next poll
    released = builder.poll(20.0)
    assert [sample.ts for sample in released] == [20.0]
    assert released[0].metered_w == 400.0
    assert released[0].emit_ts == 10.0


def test_hold_emits_at_the_guard_when_no_meter_reports_again() -> None:
    builder = ResidualBuilder("hold")
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "grid", 1000.0)
    assert builder.on_gross_emit(0.0) is not None
    builder.on_plug(5.0, "p", 400.0)
    builder.on_meter(10.0, "grid", 1000.0)
    assert builder.on_gross_emit(10.0) is None
    builder.on_plug(12.0, "p", 400.0)
    assert builder.poll(10.0 + GRID_GUARD_S - 0.1) == []
    released = builder.poll(10.0 + GRID_GUARD_S)
    assert [sample.ts for sample in released] == [10.0 + GRID_GUARD_S]
    assert released[0].metered_w == 400.0


def test_hold_does_not_start_on_a_meter_only_change() -> None:
    builder = ResidualBuilder("hold")
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "grid", 1000.0)
    assert builder.on_gross_emit(0.0) is not None
    builder.on_meter(10.0, "grid", 1500.0)
    sample = builder.on_gross_emit(10.0)
    assert sample is not None and sample.ts == 10.0


def test_hold_ignores_a_solar_source_at_zero_watts() -> None:
    builder = ResidualBuilder("hold", roles={"solar": Role.SOLAR})
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "solar", 0.0)
    assert builder.on_gross_emit(0.0) is not None
    builder.on_plug(5.0, "p", 400.0)
    builder.on_meter(10.0, "solar", 0.0)
    assert builder.on_gross_emit(10.0) is None
    builder.on_plug(12.0, "p", 400.0)
    released = builder.poll(12.0)
    assert [sample.ts for sample in released] == [12.0]

    # A solar source above ZERO_W_EPS is a gating meter: the hold waits for it.
    gating = ResidualBuilder("hold", roles={"solar": Role.SOLAR})
    gating.seed_plug("p", 0.0)
    gating.on_meter(0.0, "solar", 200.0)
    assert gating.on_gross_emit(0.0) is not None
    gating.on_plug(5.0, "p", 400.0)
    gating.on_meter(10.0, "solar", 200.0)
    assert gating.on_gross_emit(10.0) is None
    gating.on_plug(12.0, "p", 400.0)
    assert gating.poll(12.0) == []
    # D-35 amendment: 17 s is still inside the emission's own poll.
    gating.on_meter(17.0, "solar", 200.0)
    assert gating.poll(17.0) == []
    gating.on_meter(20.0, "solar", 200.0)  # first write of the next poll
    assert [sample.ts for sample in gating.poll(20.0)] == [20.0]


def test_hold_skips_an_on_change_source() -> None:
    builder = ResidualBuilder("hold", roles={"grid": Role.GRID})
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "grid", 1000.0)
    assert builder.on_gross_emit(0.0) is not None
    builder.on_plug(5.0, "p", 400.0)
    builder.on_meter(10.0, "grid", 1000.0)
    assert builder.on_gross_emit(10.0, on_change=("grid",)) is None
    builder.on_plug(12.0, "p", 400.0)
    # The on-change source never keeps the hold open.
    assert [sample.ts for sample in builder.poll(12.0)] == [12.0]


def test_hold_ignores_plug_changes_below_the_step_threshold() -> None:
    builder = ResidualBuilder("hold")
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "grid", 1000.0)
    assert builder.on_gross_emit(0.0) is not None
    builder.on_plug(5.0, "p", HOLD_STEP_W - 1.0)
    builder.on_meter(10.0, "grid", 1000.0)
    sample = builder.on_gross_emit(10.0)
    assert sample is not None and sample.ts == 10.0


def test_on_change_meter_releases_on_its_next_changed_write_or_at_the_guard() -> None:
    """A meter with no unchanged re-reports releases on its next changed write.

    Under the D-35 amendment (2026-12-22) that write confirms the emission only
    when it starts a new poll; here the meter's profiled period is 5 s, so its
    changed write at 15 s is the first write of the next poll (before the 20 s
    guard). A changed write inside the emission's own poll does not confirm.
    """
    builder = ResidualBuilder(
        "hold",
        roles={"grid": Role.GRID},
        profiled_interval=lambda _eid: 5.0,
    )
    builder.seed_plug("p", 0.0)
    builder.on_meter(0.0, "grid", 1000.0)
    assert builder.on_gross_emit(0.0) is not None
    builder.on_plug(5.0, "p", 400.0)
    builder.on_meter(10.0, "grid", 1000.0)
    assert builder.on_gross_emit(10.0) is None
    builder.on_plug(12.0, "p", 400.0)
    assert builder.poll(12.0) == []
    builder.on_meter(14.0, "grid", 1200.0)  # inside the 10 s poll: not a new poll
    assert builder.poll(14.0) == []
    builder.on_meter(15.0, "grid", 1200.0)  # first write of the next 5 s poll
    assert [sample.ts for sample in builder.poll(15.0)] == [15.0]

    # Without a next write the hold releases at GRID_GUARD_S, never later.
    quiet = ResidualBuilder("hold", roles={"grid": Role.GRID})
    quiet.seed_plug("p", 0.0)
    quiet.on_meter(0.0, "grid", 1000.0)
    assert quiet.on_gross_emit(0.0) is not None
    quiet.on_plug(5.0, "p", 400.0)
    quiet.on_meter(10.0, "grid", 1000.0)
    assert quiet.on_gross_emit(10.0) is None
    quiet.on_plug(12.0, "p", 400.0)
    assert quiet.poll(10.0 + GRID_GUARD_S - 0.1) == []
    assert [sample.ts for sample in quiet.poll(10.0 + GRID_GUARD_S)] == [
        10.0 + GRID_GUARD_S
    ]


def test_batch_hold_equals_streaming_and_bridges_with_the_previous_finite_value() -> None:
    gross = [1000.0] * 4
    grid = _grid_ts(4)
    plugs_ms = {
        "p": [
            (T0_MS - GRID_MS, 0),
            (T0_MS + 35_000, 400),
            (T0_MS + 64_000, 400),
        ]
    }
    meters_ms = {"grid": [(t, 1000.0) for t in grid]}
    plugs_s = {"p": [(ts / 1000.0, w) for ts, w in plugs_ms["p"]]}
    meters_s = {"grid": [(ts / 1000.0, w) for ts, w in meters_ms["grid"]]}
    streamed = _drive_stream_hold(
        roles={"grid": Role.GRID},
        plugs=plugs_s,
        meters=meters_s,
        emit_times=[t / 1000.0 for t in grid],
    )
    streamed_samples = [
        (int(round(sample.ts * 1000)), 1000.0 - sample.metered_w)
        for sample in streamed
    ]

    batch = build_residual(
        gross,
        plugs_ms,
        GRID_MS,
        "hold",
        start_ms=T0_MS,
        emit_times_ms=grid,
        meter_rows=meters_ms,
        entity_roles={"grid": Role.GRID},
    )
    second = build_residual(
        gross,
        plugs_ms,
        GRID_MS,
        "hold",
        start_ms=T0_MS,
        emit_times_ms=grid,
        meter_rows=meters_ms,
        entity_roles={"grid": Role.GRID},
    )
    assert list(batch.samples) == streamed_samples
    assert [ts for ts, _ in batch.samples] == [
        T0_MS,
        T0_MS + GRID_MS,
        T0_MS + 70_000,
        T0_MS + 3 * GRID_MS,
    ]
    # The grid point inside the hold carries the previous finite residual.
    assert batch.residual[2] == 1000.0
    assert batch.residual[3] == 600.0
    assert np.isfinite(batch.residual).all()
    assert np.array_equal(batch.residual, second.residual)
    assert np.array_equal(batch.plugs["p"], second.plugs["p"], equal_nan=True)


@pytest.mark.parametrize("measured", [False, True], ids=["unmeasured", "measured"])
def test_an_unmeasured_re_reporting_meter_never_keeps_the_hold_open(
    measured: bool,
) -> None:
    """F1: an unmeasured re-reporting meter is on-change after ON_CHANGE_AFTER_S."""
    T = 1000.0
    roles = {"grid": Role.GRID}
    meter_times = [T, T + 2.0, T + 4.0, T + 6.0]
    meter_rows_s = [(ts, 1000.0) for ts in meter_times]
    plug_rows_s = [(T, 0.0), (T + 30.0, 400.0), (T + 40.0, 400.0)]
    emit_times = [T, T + 65.0]
    profiled = (lambda eid: 10.0) if measured else (lambda eid: None)

    streamed = _drive_stream_hold(
        roles=roles,
        plugs={"p": plug_rows_s},
        meters={"grid": meter_rows_s},
        emit_times=emit_times,
        profiled_interval=profiled,
    )
    streamed_ms = [
        (int(round(sample.ts * 1000)), 1000.0 - sample.metered_w)
        for sample in streamed
    ]
    batch = build_residual(
        [1000.0, 1000.0],
        {"p": [(int(ts * 1000), w) for ts, w in plug_rows_s]},
        65_000,
        "hold",
        start_ms=int(T * 1000),
        emit_times_ms=[int(ts * 1000) for ts in emit_times],
        meter_rows={
            "grid": [(int(ts * 1000), w) for ts, w in meter_rows_s]
        },
        entity_roles=roles,
        profiled_interval=profiled,
    )
    assert list(batch.samples) == streamed_ms
    release_ms = batch.samples[1][0]
    if measured:
        # A measured re-reporting meter is not on-change: the hold waits for
        # the guard (10 s after the 65 s emission).
        assert release_ms == int((T + 75.0) * 1000)
    else:
        # Unmeasured (F1): on_change_sources holds it; it never keeps the hold
        # open, so the emission is released at once.
        assert release_ms == int((T + 65.0) * 1000)


CLUSTER_OFFSETS_S = (0.0, 3.46, 4.00, 8.09, 9.09, 9.40)
CLUSTER_WRITES = 2
CLUSTER_POLL_S = 10.0


def _cluster_rows(*, plug_repeat_s: float = 10.1):
    plugs_s = {
        "p": [(0.0, 0.0), (5.0, 400.0), (plug_repeat_s, 400.0)],
    }
    meters_s: dict[str, list[tuple[float, float]]] = {"grid": []}
    for poll in range(3):
        base = poll * CLUSTER_POLL_S
        for offset in CLUSTER_OFFSETS_S:
            for k in range(CLUSTER_WRITES):
                meters_s["grid"].append((base + offset + 0.005 * k, 1000.0))
    return plugs_s, meters_s


@pytest.mark.parametrize("path", ["streaming", "batch"])
def test_hold_multi_cluster_poll_does_not_release_early(path: str) -> None:
    """D-35 amendment (owner, 2026-12-22): one poll's clusters are one sample.

    The 0.8.2b1 battery shape: six write clusters per 10 s poll spread over the
    poll (offsets 0.0, 3.46, 4.00, 8.09, 9.09, 9.40 s; gaps 3.46, 0.54, 4.09,
    1.00, 0.31 s; span 9.405 s). A meter's writes belong to one poll while they
    fall within one poll period (profiled interval, else GRID_GUARD_S = 10 s) of
    that poll's first write. A write inside the emission's own poll never
    confirms it; the first write of the next poll (20.0 s) does, releasing the
    emission held at 10.0 s.
    """
    plugs_s, meters_s = _cluster_rows()
    emit_times_s = [poll * CLUSTER_POLL_S for poll in range(3)]
    if path == "streaming":
        samples = _drive_stream_hold(
            roles={"grid": Role.GRID},
            plugs=plugs_s,
            meters=meters_s,
            emit_times=emit_times_s,
        )
        released_ts_s = [sample.ts for sample in samples]
    else:
        T = 1_000_000
        plugs_ms = {
            eid: [(int(round(ts * 1000)) + T, w) for ts, w in rows]
            for eid, rows in plugs_s.items()
        }
        meters_ms = {
            eid: [(int(round(ts * 1000)) + T, w) for ts, w in rows]
            for eid, rows in meters_s.items()
        }
        grid = [1000.0, 1000.0, 1000.0]
        emit_ms = [T + int(t * 1000) for t in emit_times_s]
        built = build_residual(
            grid,
            plugs_ms,
            10_000,
            "hold",
            start_ms=T,
            emit_times_ms=emit_ms,
            meter_rows=meters_ms,
            entity_roles={"grid": Role.GRID},
        )
        released_ts_s = [ts / 1000.0 - T / 1000.0 for ts, _ in built.samples]
    # No release inside the emission's own poll: between its first cluster
    # (10 s) and the next poll (20 s).
    assert not [
        ts for ts in released_ts_s if 10.0 < ts < 20.0 - 1e-6
    ], f"{path}: hold released inside the multi-cluster poll at {released_ts_s}"
    # The first write of the next poll releases the held emission at 20 s.
    assert any(
        abs(ts - 20.0) < 1e-6 for ts in released_ts_s
    ), f"{path}: hold did not release at the next poll: {released_ts_s}"


def test_grid_rule_reproduces_resample_hold_byte_for_byte() -> None:
    gross = np.array([1000.0, 1000.0, 1000.0, 1000.0, 1000.0], dtype=np.float64)
    grid = _grid_ts(len(gross))
    rows = [
        (T0_MS - GRID_MS, 100),
        (T0_MS + 30_000, 100),
        (T0_MS + 60_000, None),
        (T0_MS + 120_000, 250),
    ]
    first_ms = rows[0][0]
    result = build_residual(
        gross,
        {"p": rows},
        GRID_MS,
        "grid",
        start_ms=T0_MS,
        plug_first_ms={"p": first_ms},
    )
    expected_plug = resample_hold(rows, T0_MS, T0_MS + GRID_MS * len(gross), GRID_MS, METERED_HOLD_MS)
    assert np.array_equal(result.plugs["p"], expected_plug, equal_nan=True)
    assert np.array_equal(
        result.residual,
        gross - np.where(np.isnan(expected_plug), 0.0, expected_plug),
    )


# -- 26.2 D-16: under the publish rule q1 the plugs are read as of the time stamp


def _q1_builder(
    *writes: tuple[float, float | None], rule: str = "emit", publish_rule: str = "q1"
) -> ResidualBuilder:
    """A live builder (no metered hold) with one plug "p" and its writes."""
    builder = ResidualBuilder(rule, hold_ms=0, publish_rule=publish_rule)
    for ts, w in writes:
        builder.on_plug(ts, "p", w)
    return builder


def test_q1_reads_a_plug_as_of_the_emit_time_and_todays_rule_the_latest() -> None:
    writes = ((9.9, 100.0), (10.2, 280.0))
    builder = _q1_builder(*writes)
    assert builder.on_gross_emit(10.0).metered_w == 100.0
    assert builder.on_gross_emit(20.0).metered_w == 280.0

    today = _q1_builder(*writes, publish_rule="now")
    assert today.on_gross_emit(10.0).metered_w == 280.0


@pytest.mark.parametrize(("written", "counts"), [(10.0004, True), (10.0006, False)])
def test_q1_compares_times_in_whole_milliseconds(written: float, counts: bool) -> None:
    builder = _q1_builder((9.0, 100.0), (written, 200.0))
    assert builder.on_gross_emit(10.0001).metered_w == (200.0 if counts else 100.0)


def test_q1_takes_the_last_of_two_writes_in_one_millisecond() -> None:
    builder = _q1_builder((9.0, 100.0), (10.0001, 200.0), (10.0003, 300.0))
    assert builder.on_gross_emit(10.0).metered_w == 300.0


def test_q1_keeps_the_value_of_a_plug_that_became_unavailable_after_the_stamp() -> None:
    builder = _q1_builder((9.9, 100.0), (10.2, None))
    assert builder.values_at(10.0) == {"p": 100.0}
    assert builder.values_at(20.0) == {"p": None}
    assert builder.on_gross_emit(20.0).metered_w == 0.0


def test_q1_counts_a_plug_that_came_back_after_the_stamp_as_unavailable() -> None:
    builder = _q1_builder((5.0, 100.0), (8.0, None), (10.2, 300.0))
    assert builder.values_at(10.0) == {"p": None}
    assert builder.on_gross_emit(10.0).metered_w == 0.0
    assert builder.on_gross_emit(20.0).metered_w == 300.0


def test_q1_takes_a_seeded_value_as_older_than_any_time_stamp() -> None:
    builder = _q1_builder()
    builder.seed_plug("p", 250.0)
    for stamp in (10.0 - 3600.0, 0.0, 10.0, 1e9):
        assert builder.values_at(stamp) == {"p": 250.0}

    builder.on_plug(10.2, "p", 300.0)
    assert builder.values_at(10.0) == {"p": 250.0}


def test_q1_reads_a_plug_45_s_back() -> None:
    builder = _q1_builder(*((float(second), float(second)) for second in range(100)))
    assert builder.on_gross_emit(99.0 - 45.0).metered_w == 54.0


def test_q1_keeps_at_most_120_changed_values_of_a_plug() -> None:
    builder = _q1_builder(*((float(second), float(second)) for second in range(1, 501)))
    assert len(builder._plugs["p"].kept) == PLUG_MEMORY == 120
    assert builder.values_at(400.0) == {"p": 400.0}
    # Older than everything kept: the oldest kept value.
    assert builder.values_at(100.0) == {"p": 381.0}

    repeating = _q1_builder(*((float(second), 50.0) for second in range(1000)))
    assert len(repeating._plugs["p"].kept) == 1


@pytest.mark.parametrize("rule", ["grid", "hold"])
def test_another_plug_alignment_reads_the_latest_value_under_q1(rule: str) -> None:
    builder = _q1_builder((9.9, 100.0), (10.2, 280.0), rule=rule)
    assert builder.values_at(10.0) == {"p": 280.0}


def test_the_builder_checks_the_publish_rule() -> None:
    with pytest.raises(ValueError, match="q9"):
        ResidualBuilder("emit", publish_rule="q9")
