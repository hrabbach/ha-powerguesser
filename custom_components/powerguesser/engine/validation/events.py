"""Detections, known runs, matching and the figures of the replay (Phase 25).

numpy and the standard library only; this module stays HA-free
(``tests/engine/test_no_ha_imports.py``), because the Phase 27 update guard and
the Phase 29 validation figures reuse it in the worker.

Three rules run through everything here.

**A detection comes from the per-step ON set**, never from
``OnlineDetector.drain_episodes()``: that log holds verified episodes only and
is blind to the false alarms this scoring exists to count (RESEARCH Pitfall 1).
A detection is a maximal run of steps where a device key is in ``StepResult.on``;
its start is the pre-edge grid time the detector reported (``edge_ts``), which
is the same convention as a capture's ``rise_ms``, and it closes at the first
step the key left ``on``.

**An unknown is never shown as a good figure.** Every share with an empty
denominator is None, never 0; a device shows a percentage only from
``MIN_RUNS_FOR_RATE`` clear runs; the false-alarm share covers fully known
periods only (T-25-07).

**The groups decide what may be scored.** A run beside an outage or overlapping
another run is never clear, whatever it looks like (D-02), and a run that is
both is listed once, as beside outage.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from math import comb
import math

# D-03: one sample of padding on each side of a known run, matched one to one.
PAD_SAMPLES = 1

# D-02: a source outage within this many samples on either side of a run.
OUTAGE_SAMPLES = 2

# D-04: a device shows a percentage from this many clear runs.
MIN_RUNS_FOR_RATE = 10

# The three limits of the success bar (D-04, D-07, D-08).
HIT_LIMIT_PCT = 90.0
FALSE_LIMIT_PCT = 5.0
DETECTIONS_PER_OFF_DAY_LIMIT = 1

# The groups of a known run (D-02, D-05).
CLEAR = "clear"
BESIDE_OUTAGE = "beside outage"
OVERLAP = "overlap"

# How a detection closed (D-30).
VERIFIED = "verified"
UNVERIFIED = "unverified"
FORCED = "forced"
OPEN = "open"
# 26.1 D-16: a held run decided at its switch-off; its device was never ON.
SETTLED = "settled"
CLOSE_KINDS: tuple[str, ...] = (VERIFIED, UNVERIFIED, FORCED, OPEN, SETTLED)

# The kinds of a known period (D-10).
OFF = "off"
COMPLETE = "complete"
PERIOD_KINDS: tuple[str, ...] = (OFF, COMPLETE)

_INF = float("inf")
_MILLIS = 1000.0
_DAY_MS = 86_400_000


def to_ms(seconds: float) -> int:
    """Whole milliseconds of a grid time; nothing here rounds earlier."""
    return int(round(float(seconds) * _MILLIS))


@dataclass(frozen=True, slots=True)
class Detection:
    """One device run the replay's detector produced."""

    device: str
    start_ms: int
    on_ms: int
    end_ms: int | None
    energy_wh: float
    closed: str


@dataclass(frozen=True, slots=True)
class KnownRun:
    """One run the truth file or a capture names."""

    device: str
    start_ms: int
    end_ms: int
    group: str = CLEAR
    source: str = "capture"
    capture_id: str | None = None

    @property
    def duration_ms(self) -> int:
        return int(self.end_ms) - int(self.start_ms)


@dataclass(frozen=True, slots=True)
class KnownPeriod:
    """One period whose truth the owner states (D-10).

    ``off`` means no run of that device happened in it; ``complete`` means
    every run of that device in it is listed. The period includes its start and
    excludes its end, and it carries its own UTC offset, so the days inside it
    are the owner's local days.
    """

    device: str
    start_ms: int
    end_ms: int
    kind: str = OFF
    utc_offset_minutes: int = 0

    def __post_init__(self) -> None:
        if self.kind not in PERIOD_KINDS:
            raise ValueError(f"unknown period kind {self.kind!r}")
        if int(self.end_ms) <= int(self.start_ms):
            raise ValueError("a period ends at or before it starts")

    def contains(self, ms: int) -> bool:
        """True when ``ms`` lies in ``[start, end)``."""
        return int(self.start_ms) <= int(ms) < int(self.end_ms)


def _verdict(closed: Sequence, key: str) -> str:
    for episode in closed:
        if getattr(episode, "key", None) == key:
            return VERIFIED if episode.verified else UNVERIFIED
    return FORCED


def detections_from_steps(steps: Sequence) -> dict[str, tuple[Detection, ...]]:
    """Every detection of every device, from the per-step ON set.

    ``steps`` are the replay's step records (``livechain.StepRecord``): each one
    carries ``grid_ts``, ``result`` (the ``StepResult``), ``closed`` (the
    episodes that closed on that step) and ``on_edge_ts`` (the pre-edge grid
    time of every device that is on). A device that never left ``on`` before
    the data ended closes as ``open``.

    A held run settled at its switch-off (26.1 D-16) is in ``result.settled``
    and in no ON set: it becomes a ``settled`` detection that ends on the step
    of the settlement, and its energy is not counted again in a detection of
    the same device that is running on that step.
    """
    running: dict[str, dict] = {}
    out: dict[str, list[Detection]] = {}
    for step in steps:
        result = step.result
        settled_wh: dict[str, float] = {}
        for item in result.settled:
            settled_wh[item.key] = settled_wh.get(item.key, 0.0) + item.energy_wh
            run = {
                "device": item.key,
                "start_ms": to_ms(item.start_ts),
                "on_ms": to_ms(step.grid_ts),
                "end_ms": to_ms(step.grid_ts),
                "energy_wh": item.energy_wh,
                "closed": SETTLED,
            }
            out.setdefault(item.key, []).append(_as_detection(run))

        def _step_wh(key: str) -> float:
            return float(result.energy_wh_delta.get(key, 0.0)) - settled_wh.get(
                key, 0.0
            )

        for key in list(running):
            if key in result.on:
                continue
            run = running.pop(key)
            run["energy_wh"] += _step_wh(key)
            run["end_ms"] = to_ms(step.grid_ts)
            run["closed"] = _verdict(step.closed, key)
            out.setdefault(key, []).append(_as_detection(run))
        for key in result.on:
            run = running.get(key)
            if run is None:
                edge = step.on_edge_ts.get(key)
                run = {
                    "device": key,
                    "start_ms": to_ms(step.grid_ts) if edge is None else to_ms(edge),
                    "on_ms": to_ms(step.grid_ts),
                    "end_ms": None,
                    "energy_wh": 0.0,
                    "closed": OPEN,
                }
                running[key] = run
            run["energy_wh"] += _step_wh(key)
    for key, run in running.items():
        out.setdefault(key, []).append(_as_detection(run))
    return {key: tuple(items) for key, items in out.items()}


def _as_detection(run: Mapping) -> Detection:
    return Detection(
        device=str(run["device"]),
        start_ms=int(run["start_ms"]),
        on_ms=int(run["on_ms"]),
        end_ms=None if run["end_ms"] is None else int(run["end_ms"]),
        energy_wh=round(float(run["energy_wh"]), 6),
        closed=str(run["closed"]),
    )


# --- groups -----------------------------------------------------------------


def runs_overlap(first: KnownRun, second: KnownRun) -> bool:
    """True when two runs share time; touching is not sharing (D-02)."""
    return int(first.start_ms) < int(second.end_ms) and int(second.start_ms) < int(
        first.end_ms
    )


def sample_index(first_ms: int, step_ms: int, value_ms: int) -> int:
    """The grid index of a time, rounded to the nearest sample."""
    return int(round((int(value_ms) - int(first_ms)) / int(step_ms)))


def group_runs(
    runs: Sequence[KnownRun],
    values: Sequence[float],
    *,
    first_ms: int,
    step_ms: int,
    outage_samples: int = OUTAGE_SAMPLES,
) -> tuple[KnownRun, ...]:
    """Assign every run its group from the replayed grid (D-02, D-05).

    ``values`` are the replayed grid values in order, NaN where a source was
    out. A run is beside outage when a NaN step lies within ``outage_samples``
    on either side of it, overlapping when another known run shares its time or
    the owner marked it so. Beside outage wins over overlapping, so a run that
    is both is listed once (D-02).
    """
    ordered = tuple(runs)
    out: list[KnownRun] = []
    for run in ordered:
        start_i = sample_index(first_ms, step_ms, run.start_ms)
        end_i = sample_index(first_ms, step_ms, run.end_ms)
        beside = False
        for index in range(start_i - int(outage_samples), end_i + int(outage_samples) + 1):
            if 0 <= index < len(values) and math.isnan(float(values[index])):
                beside = True
                break
        overlapping = run.group == OVERLAP or any(
            other is not run and runs_overlap(run, other) for other in ordered
        )
        group = BESIDE_OUTAGE if beside else (OVERLAP if overlapping else CLEAR)
        out.append(replace(run, group=group))
    return tuple(out)


# --- matching ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RunMatch:
    """One known run and the detection that hit it (None when it was missed)."""

    run: KnownRun
    detection: Detection | None
    splits: tuple[Detection, ...] = ()

    @property
    def hit(self) -> bool:
        return self.detection is not None


def pad_ms(step_ms: int, samples: int = PAD_SAMPLES) -> int:
    """The padding of D-03, in milliseconds."""
    return int(step_ms) * int(samples)


def detection_overlaps(run: KnownRun, detection: Detection, padding: int) -> bool:
    """True when a detection's interval reaches the run within the padding."""
    end = _INF if detection.end_ms is None else float(detection.end_ms)
    return (
        end + padding >= float(run.start_ms)
        and float(detection.start_ms) - padding <= float(run.end_ms)
    )


def _detection_order(detection: Detection) -> tuple[float, float, float]:
    end = _INF if detection.end_ms is None else float(detection.end_ms)
    return (float(detection.start_ms), float(detection.on_ms), end)


def match_runs(
    runs: Sequence[KnownRun],
    detections: Sequence[Detection],
    padding: int,
) -> tuple[RunMatch, ...]:
    """Match known runs to detections one to one, in time order (D-03, D-30).

    For each run in time order the first unused detection of the same device
    whose interval reaches the run within ``padding`` is the hit; every further
    unused detection that reaches the same run is a split — neither a hit nor a
    false alarm — and is consumed, so one detection never serves two runs.
    """
    by_device: dict[str, list[Detection]] = {}
    for detection in detections:
        by_device.setdefault(detection.device, []).append(detection)
    for items in by_device.values():
        items.sort(key=_detection_order)

    taken: dict[str, set[int]] = {device: set() for device in by_device}
    out: list[RunMatch] = []
    for run in sorted(runs, key=lambda item: (item.start_ms, item.end_ms)):
        used = taken.setdefault(run.device, set())
        hit: Detection | None = None
        splits: list[Detection] = []
        for index, detection in enumerate(by_device.get(run.device, ())):
            if index in used:
                continue
            if not detection_overlaps(run, detection, padding):
                continue
            used.add(index)
            if hit is None:
                hit = detection
            else:
                splits.append(detection)
        out.append(RunMatch(run=run, detection=hit, splits=tuple(splits)))
    return tuple(out)


def unmatched_detections(
    matches: Sequence[RunMatch], detections: Sequence[Detection]
) -> tuple[Detection, ...]:
    """The detections no known run claimed: the raw material of a false alarm."""
    claimed: set[Detection] = set()
    for match in matches:
        if match.detection is not None:
            claimed.add(match.detection)
        claimed.update(match.splits)
    return tuple(item for item in detections if item not in claimed)


# --- intervals --------------------------------------------------------------


def exact_interval(k: int, n: int, alpha: float = 0.05) -> tuple[float, float] | None:
    """The exact binomial (Clopper-Pearson) interval, in percent.

    Bisection on the binomial sum with ``math.comb``: no scipy, no normal
    approximation (RESEARCH "Exact interval, stdlib", PITFALLS C6). Returns
    ``(lower, upper)`` as percentages rounded to one decimal, or None when
    there is no run to measure.
    """
    k = int(k)
    n = int(n)
    if n <= 0 or k < 0 or k > n:
        return None

    def cdf(x: int, p: float) -> float:
        return sum(comb(n, i) * p**i * (1.0 - p) ** (n - i) for i in range(x + 1))

    def boundary(predicate) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2.0
            if predicate(mid):
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2.0

    lower = 0.0 if k == 0 else boundary(lambda p: 1.0 - cdf(k - 1, p) < alpha / 2.0)
    upper = 1.0 if k == n else boundary(lambda p: cdf(k, p) > alpha / 2.0)
    return (round(lower * 100.0, 1), round(upper * 100.0, 1))


def limit_state(value: float | None, limit: float, *, lower_is_better: bool) -> str:
    """``met``, ``not met`` or ``n/a`` for a figure against one limit.

    A figure that is not there reads ``n/a``: a limit is never claimed to hold
    on a denominator that is empty (T-25-07).
    """
    if value is None:
        return "n/a"
    if lower_is_better:
        return "met" if float(value) <= float(limit) else "not met"
    return "met" if float(value) >= float(limit) else "not met"


# --- the figures ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class HitRate:
    """Hits of a set of clear runs, with its interval once it is earned."""

    hits: int
    clear_runs: int
    interval_pct: tuple[float, float] | None = None

    @property
    def share_pct(self) -> float | None:
        return None if self.clear_runs <= 0 else round(100.0 * self.hits / self.clear_runs, 1)


@dataclass(frozen=True, slots=True)
class DeviceScore:
    """One device's row of the report."""

    device: str
    name: str
    known_runs: int
    clear_runs: int
    hits: int
    hit_rate: HitRate
    taught: HitRate
    not_taught: HitRate
    beside_outage: tuple[KnownRun, ...]
    overlapping: tuple[KnownRun, ...]
    matches: tuple[RunMatch, ...]
    detections: tuple[Detection, ...]
    splits: int
    by_close: Mapping[str, int]
    energy_wh: float
    unknown_steps: int

    @property
    def missed(self) -> tuple[RunMatch, ...]:
        return tuple(match for match in self.matches if not match.hit)


@dataclass(frozen=True, slots=True)
class FalseAlarm:
    """The pooled false-alarm figures of the fully known periods (D-07, D-09)."""

    false_detections: int
    known_period_detections: int
    share_pct: float | None
    false_energy_wh: float


@dataclass(frozen=True, slots=True)
class OffDay:
    """One local day inside an off period (D-08)."""

    device: str
    day: str
    utc_offset_minutes: int
    detections: int
    energy_wh: float


@dataclass(frozen=True, slots=True)
class Limits:
    """The three states of the success bar."""

    hit_state: str
    false_state: str
    off_day_state: str


@dataclass(frozen=True, slots=True)
class Score:
    """Everything the report prints, as plain data."""

    pooled: HitRate
    devices: tuple[DeviceScore, ...]
    false_alarm: FalseAlarm
    off_days: tuple[OffDay, ...]
    limits: Limits


def _hit_rate(hits: int, clear_runs: int) -> HitRate:
    return HitRate(
        hits=hits,
        clear_runs=clear_runs,
        interval_pct=(
            exact_interval(hits, clear_runs) if clear_runs >= MIN_RUNS_FOR_RATE else None
        ),
    )


def _period_for(periods: Sequence[KnownPeriod], device: str, ms: int) -> KnownPeriod | None:
    for period in periods:
        if period.device == device and period.contains(ms):
            return period
    return None


def _local_day(ms: int, offset_minutes: int) -> str:
    zone = timezone(timedelta(minutes=int(offset_minutes)))
    return datetime.fromtimestamp(int(ms) / _MILLIS, tz=zone).date().isoformat()


def _local_day_start_ms(day: str, offset_minutes: int) -> int:
    zone = timezone(timedelta(minutes=int(offset_minutes)))
    year, month, date = (int(part) for part in day.split("-"))
    return int(datetime(year, month, date, tzinfo=zone).timestamp() * _MILLIS)


def off_day_rows(
    periods: Sequence[KnownPeriod],
    detections_by_device: Mapping[str, Sequence[Detection]],
) -> tuple[OffDay, ...]:
    """One row per local day of every off period, in the period's own offset.

    A day without a detection is listed with 0, so "no detections" can be told
    apart from "not looked at" (D-08, D-09).
    """
    rows: list[OffDay] = []
    for period in periods:
        if period.kind != OFF:
            continue
        first = _local_day(period.start_ms, period.utc_offset_minutes)
        last = _local_day(int(period.end_ms) - 1, period.utc_offset_minutes)
        day = first
        while True:
            start = max(_local_day_start_ms(day, period.utc_offset_minutes), period.start_ms)
            end = min(
                _local_day_start_ms(day, period.utc_offset_minutes) + _DAY_MS,
                period.end_ms,
            )
            found = [
                detection
                for detection in detections_by_device.get(period.device, ())
                if start <= int(detection.start_ms) < end
            ]
            rows.append(
                OffDay(
                    device=period.device,
                    day=day,
                    utc_offset_minutes=int(period.utc_offset_minutes),
                    detections=len(found),
                    energy_wh=round(sum(item.energy_wh for item in found), 6),
                )
            )
            if day >= last:
                break
            day = _local_day(
                _local_day_start_ms(day, period.utc_offset_minutes) + _DAY_MS,
                period.utc_offset_minutes,
            )
    return tuple(sorted(rows, key=lambda row: (row.day, row.device)))


def score(
    *,
    runs_by_device: Mapping[str, Sequence[KnownRun]],
    detections_by_device: Mapping[str, Sequence[Detection]],
    padding: int,
    names: Mapping[str, str] | None = None,
    periods: Sequence[KnownPeriod] = (),
    trained_at_ms: Mapping[str, int] | None = None,
    unknown_steps: Mapping[str, int] | None = None,
) -> Score:
    """Score every device, pool the clear runs and read the success bar.

    The pooled hit rate counts every clear run of every device whatever the
    device's own count (D-04). A detection is false when it starts inside a
    fully known period and either the period is an off period or no known run
    of that device reaches it — the group of a run never decides this (D-07).
    """
    labels = dict(names or {})
    trains = {str(key): int(value) for key, value in (trained_at_ms or {}).items()}
    unknowns = {str(key): int(value) for key, value in (unknown_steps or {}).items()}
    known_periods = tuple(periods)
    for period in known_periods:
        if period.kind not in PERIOD_KINDS:
            raise ValueError(f"unknown period kind {period.kind!r}")

    devices: list[DeviceScore] = []
    pooled_hits = 0
    pooled_clear = 0
    false_detections = 0
    known_detections = 0
    false_energy = 0.0
    devices_of_interest = sorted(set(runs_by_device) | set(detections_by_device))

    for device in devices_of_interest:
        runs = tuple(runs_by_device.get(device, ()))
        detections = tuple(detections_by_device.get(device, ()))
        clear = tuple(item for item in runs if item.group == CLEAR)
        matches = match_runs(clear, detections, padding)
        hits = sum(1 for match in matches if match.hit)
        pooled_hits += hits
        pooled_clear += len(clear)

        trained_at = trains.get(device)
        taught_matches = tuple(
            match
            for match in matches
            if trained_at is not None and int(match.run.end_ms) <= trained_at
        )
        not_taught_matches = tuple(
            match
            for match in matches
            if not (trained_at is not None and int(match.run.end_ms) <= trained_at)
        )
        by_close = {kind: 0 for kind in CLOSE_KINDS}
        for detection in detections:
            by_close[detection.closed] = by_close.get(detection.closed, 0) + 1

        for detection in detections:
            period = _period_for(known_periods, device, detection.start_ms)
            if period is None:
                continue
            known_detections += 1
            false = period.kind == OFF or not any(
                detection_overlaps(run, detection, padding) for run in runs
            )
            if false:
                false_detections += 1
                false_energy += detection.energy_wh

        devices.append(
            DeviceScore(
                device=device,
                name=labels.get(device, device),
                known_runs=len(runs),
                clear_runs=len(clear),
                hits=hits,
                hit_rate=_hit_rate(hits, len(clear)),
                taught=_hit_rate(
                    sum(1 for match in taught_matches if match.hit), len(taught_matches)
                ),
                not_taught=_hit_rate(
                    sum(1 for match in not_taught_matches if match.hit),
                    len(not_taught_matches),
                ),
                beside_outage=tuple(
                    item for item in runs if item.group == BESIDE_OUTAGE
                ),
                overlapping=tuple(item for item in runs if item.group == OVERLAP),
                matches=matches,
                detections=detections,
                splits=sum(len(match.splits) for match in matches),
                by_close=by_close,
                energy_wh=round(sum(item.energy_wh for item in detections), 6),
                unknown_steps=int(unknowns.get(device, 0)),
            )
        )

    pooled = _hit_rate(pooled_hits, pooled_clear)
    days = off_day_rows(known_periods, detections_by_device)
    worst_day = max((row.detections for row in days), default=None)
    return Score(
        pooled=pooled,
        devices=tuple(devices),
        false_alarm=FalseAlarm(
            false_detections=false_detections,
            known_period_detections=known_detections,
            share_pct=(
                None
                if known_detections <= 0
                else round(100.0 * false_detections / known_detections, 1)
            ),
            false_energy_wh=round(false_energy, 6),
        ),
        off_days=days,
        limits=Limits(
            hit_state=limit_state(
                pooled.share_pct if pooled.clear_runs >= MIN_RUNS_FOR_RATE else None,
                HIT_LIMIT_PCT,
                lower_is_better=False,
            ),
            false_state=limit_state(
                None
                if known_detections <= 0
                else round(100.0 * false_detections / known_detections, 1),
                FALSE_LIMIT_PCT,
                lower_is_better=True,
            ),
            off_day_state=limit_state(
                worst_day, float(DETECTIONS_PER_OFF_DAY_LIMIT), lower_is_better=True
            ),
        ),
    )
