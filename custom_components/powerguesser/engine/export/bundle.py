"""HA-free allow-list builder for the profile bundle, schema v1 (Phase 16, SHARE-01/02).

``build_bundle(job)`` turns the name-free job the HA collector writes into the
canonical JSON bytes of the bundle. Every output dict is built from literal keys
only (never ``dict(x)`` of an input, never a passthrough), so a field nobody
listed here cannot reach the bytes: no name, label, id, provenance, absolute
time, entity id or free text (D-02, D-10; T-16-08). Enums are coerced into their
closed sets; the result is validated against schema v1 and a violation is a
builder bug (``ValueError``), never user data.

Quantisation has three precisions (owner resolutions OQ7 and OQ10): the four
validation ratios keep 4 decimals, the phase_share bounds 2 decimals, every
other float 1 decimal; watts in runs and traces are ints.

The only I/O is the per-run trace read and, under the consent flag, the 28-day
power window read of the job's buffer context, run in the worker subprocess.
HA-free (``tests/engine/test_no_ha_imports.py``).
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
import gzip
import hashlib
import json
import math
import sqlite3
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np

from ..learning.evidence import MIN_RHYTHM_RUNS
from ..learning.worker import _load_job_residual
from ..reader import gross_bounds, open_readonly
from ..trace import TILE_BUCKETS, read_trace, run_window
from . import schema

# A failing trace read never fails the build: the run keeps a null trace.
_TRACE_ERRORS = (sqlite3.Error, ValueError, OSError, KeyError, TypeError, IndexError)


# -- serialisation -----------------------------------------------------------


def _clean(value: Any) -> Any:
    """Map every non-finite float to None, recursively (allow_nan is False)."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, Mapping):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


def canonical(obj: Any) -> bytes:
    """Canonical UTF-8 JSON: sorted keys, compact separators, no NaN, no ASCII escaping."""
    return json.dumps(
        _clean(obj),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def pack(raw: bytes) -> tuple[bytes, str, str]:
    """Return ``(gz, sha256, content_sha256)`` of the canonical bytes.

    ``mtime=0`` keeps the gzip header stable; the build id is the SHA-256 of the
    gz bytes (what is served and shown). ``content_sha256`` hashes the
    uncompressed bytes, which stay equal across zlib builds where the gz bytes
    may not (RESEARCH Pitfall 5).
    """
    gz = gzip.compress(raw, compresslevel=6, mtime=0)
    return gz, hashlib.sha256(gz).hexdigest(), hashlib.sha256(raw).hexdigest()


def local_hour(start_ms: int, tz_name: str | None) -> int | None:
    """Wall-clock hour (0..23) of ``start_ms`` in ``tz_name``; None without a usable zone.

    Bucketed exactly like ``engine.learning.evidence._heat``; never 0 for a
    missing zone, and no UTC fallback.
    """
    if not tz_name or not isinstance(tz_name, str):
        return None
    try:
        zone = ZoneInfo(tz_name)
        return datetime.fromtimestamp(int(start_ms) / 1000.0, zone).hour
    except (ZoneInfoNotFoundError, ValueError, OSError, OverflowError, TypeError):
        return None


# -- number helpers ----------------------------------------------------------


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _round(value: Any, digits: int) -> float | None:
    number = _finite(value)
    if number is None:
        return None
    return round(number, digits) + 0.0  # + 0.0 turns -0.0 into 0.0


def _r1(value: Any) -> float | None:
    return _round(value, 1)


def _r2(value: Any) -> float | None:
    return _round(value, 2)


def _r4(value: Any) -> float | None:
    return _round(value, 4)


def _int(value: Any) -> int | None:
    number = _finite(value)
    return None if number is None else int(round(number))


def _count(value: Any) -> int:
    number = _int(value)
    return 0 if number is None or number < 0 else number


def _is_sequence(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes))


def _enum(value: Any, allowed: Sequence[str], default: str | None) -> str | None:
    return value if isinstance(value, str) and value in allowed else default


# -- fingerprint pieces ------------------------------------------------------


def _box(value: Any) -> dict[str, float] | None:
    if not isinstance(value, Mapping):
        return None
    lo, p50, hi = _r1(value.get("lo")), _r1(value.get("p50")), _r1(value.get("hi"))
    if lo is None or p50 is None or hi is None:
        return None
    return {"lo": lo, "p50": p50, "hi": hi}


def _pct(value: Any) -> dict[str, float] | None:
    if not isinstance(value, Mapping):
        return None
    p10, p50, p90 = _r1(value.get("p10")), _r1(value.get("p50")), _r1(value.get("p90"))
    if p10 is None or p50 is None or p90 is None:
        return None
    return {"p10": p10, "p50": p50, "p90": p90}


def _phase_share(value: Any) -> dict[str, dict[str, float]] | None:
    """Per-phase share ranges (OQ7): all of l1, l2, l3 as finite pairs, else None."""
    if not isinstance(value, Mapping):
        return None
    out: dict[str, dict[str, float]] = {}
    for key in schema.PHASES:
        pair = value.get(key)
        if not _is_sequence(pair) or len(pair) != 2:
            return None
        lo, hi = _r2(pair[0]), _r2(pair[1])
        if lo is None or hi is None:
            return None
        out[key] = {"lo": lo, "hi": hi}
    return {"l1": out["l1"], "l2": out["l2"], "l3": out["l3"]}


def _state(value: Any) -> dict[str, Any] | None:
    """One fingerprint state; None when a box is unusable (nothing partial ships)."""
    if not isinstance(value, Mapping):
        return None
    rise, fall = _box(value.get("rise_w")), _box(value.get("fall_w"))
    dur, plateau = _box(value.get("dur_s")), _box(value.get("plateau_w"))
    if rise is None or fall is None or dur is None or plateau is None:
        return None
    return {
        "rise_w": rise,
        "fall_w": fall,
        "dur_s": dur,
        "plateau_w": plateau,
        "phase_share": _phase_share(value.get("phase_share")),
    }


def _stage(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    level, entry = _box(value.get("level_w")), _box(value.get("entry_w"))
    dur = _box(value.get("dur_s"))
    if level is None or entry is None or dur is None:
        return None
    return {
        "level_w": level,
        "entry_w": entry,
        "dur_s": dur,
        "optional": value.get("optional") is True,
    }


def _session(value: Any) -> dict[str, Any] | None:
    """A program's session template, reduced; None unless its three boxes are usable."""
    if not isinstance(value, Mapping):
        return None
    energy, dur = _box(value.get("energy_wh")), _box(value.get("dur_s"))
    n_segments = _box(value.get("n_segments"))
    if energy is None or dur is None or n_segments is None:
        return None
    raw_stages = value.get("stages")
    stages: list[dict[str, Any]] | None = None
    if _is_sequence(raw_stages):
        stages = [s for s in (_stage(item) for item in raw_stages) if s is not None]
    return {
        "energy_wh": energy,
        "dur_s": dur,
        "n_segments": n_segments,
        "stages": stages,
        "terminal_fall_w": _box(value.get("terminal_fall_w")),
    }


def _profile(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    return {
        "step_w": _pct(value.get("step_w")),
        "dur_s": _pct(value.get("dur_s")),
        "wh_per_run": _r1(value.get("wh_per_run")),
        "wh_per_day": _r1(value.get("wh_per_day")),
    }


def _grid(value: Any) -> list[list[int]] | None:
    """A 7 x 24 grid of non-negative ints, else None."""
    if not _is_sequence(value) or len(value) != 7:
        return None
    rows: list[list[int]] = []
    for row in value:
        if not _is_sequence(row) or len(row) != 24:
            return None
        cells: list[int] = []
        for cell in row:
            if isinstance(cell, bool) or not isinstance(cell, int) or cell < 0:
                return None
            cells.append(cell)
        rows.append(cells)
    return rows


def _histograms(
    heat_counts: Any, n_runs: int | None
) -> tuple[list[int] | None, list[int] | None]:
    """hour_hist and weekday_hist from the heat counts (D-03), or both None.

    Null below MIN_RHYTHM_RUNS, when heat is missing, or when the counts do not
    sum to n_runs. The 7 x 24 grid itself is never shipped.
    """
    if n_runs is None or n_runs < MIN_RHYTHM_RUNS:
        return None, None
    grid = _grid(heat_counts)
    if grid is None or sum(sum(row) for row in grid) != n_runs:
        return None, None
    hours = [sum(row[hour] for row in grid) for hour in range(24)]
    weekdays = [sum(row) for row in grid]
    return hours, weekdays


# -- traces ------------------------------------------------------------------


class _TraceReader:
    """Reads a run's residual trace against the job's buffer context.

    Mirrors ``panel_api._read_traces_job``: the buffer's first gross sample is
    read once; a run whose window ends at or before it is aged (null trace); a
    read that fails is a null trace, never a failed build. A run window is
    clipped at the end of the buffer's last gross sample (``last + one step``),
    never at the wall clock, so the same buffer and job give the same bytes
    whenever they are built (D-06/SC4). ``now_ms`` is a test override of that
    clip.
    """

    def __init__(self, context: Any, now_ms: int | None = None) -> None:
        self._context: Mapping[str, Any] | None = (
            context if isinstance(context, Mapping) else None
        )
        self._now_ms: int | None = None if now_ms is None else int(now_ms)
        self._first_ms: int | None = None
        self._step_ms = 30_000
        if self._context is None:
            return
        grid_s = _int(self._context.get("grid_s")) or 30
        self._step_ms = max(1, grid_s) * 1000
        try:
            conn = open_readonly(str(self._context["buffer_path"]))
            try:
                bounds = gross_bounds(conn)
            finally:
                conn.close()
        except _TRACE_ERRORS:
            bounds = None
        self._first_ms = bounds[0] if bounds is not None else None
        if self._now_ms is None and bounds is not None:
            self._now_ms = bounds[1] + self._step_ms

    def read(self, start_ms: int | None, dur_s: float | None) -> dict[str, Any] | None:
        if self._context is None or self._first_ms is None or start_ms is None:
            return None
        _w_start, w_end = run_window(start_ms, dur_s, self._step_ms, self._now_ms)
        if w_end <= self._first_ms:
            return None
        try:
            trace = read_trace(self._context, start_ms, w_end, TILE_BUCKETS)
            step_ms = int(trace["step_ms"])
            k = int(trace["k"])
            raw_w = trace["w"]
            if k < 1 or step_ms < 1 or not _is_sequence(raw_w):
                return None
            w = [None if v is None else int(v) for v in raw_w]
        except _TRACE_ERRORS:
            return None
        return {"step_ms": step_ms, "k": k, "w": w}


# -- validation --------------------------------------------------------------


def _ref_of(item: Mapping[str, Any], refs: Mapping[str, str]) -> str | None:
    token = item.get("target")
    return refs.get(token) if isinstance(token, str) else None


def _reasons(value: Any, allowed: Sequence[str]) -> list[str]:
    if not _is_sequence(value):
        return []
    return sorted({r for r in value if isinstance(r, str) and r in allowed})


def _device_result(item: Mapping[str, Any], refs: Mapping[str, str]) -> dict[str, Any]:
    return {
        "sig": _ref_of(item, refs),
        "class": _enum(item.get("class"), schema.VALIDATION_CLASSES, None),
        "n_events": _count(item.get("n_events")),
        "energy_true_wh": _r1(item.get("energy_true_wh")),
        "energy_est_wh": _r1(item.get("energy_est_wh")),
        "energy_error_pct": _r1(item.get("energy_error_pct")),
        "nde": _r4(item.get("nde")),
        "mae_w": _r1(item.get("mae_w")),
        "bias_pct": _r1(item.get("bias_pct")),
        "baseline_energy_error_pct": _r1(item.get("baseline_energy_error_pct")),
        "baseline_nde": _r4(item.get("baseline_nde")),
        "usable_holdout_days": _count(item.get("usable_holdout_days")),
        "passes": item.get("passes") is True,
        "reasons": _reasons(item.get("reasons"), schema.DEVICE_REASONS),
    }


def _class_result(item: Mapping[str, Any]) -> dict[str, Any] | None:
    klass = _enum(item.get("class"), schema.VALIDATION_CLASSES, None)
    if klass is None:
        return None
    return {
        "class": klass,
        "peers": _count(item.get("peers")),
        "passing": _count(item.get("passing")),
        "n_events": _count(item.get("n_events")),
        "median_error_pct": _r1(item.get("median_error_pct")),
        "max_error_pct": _r1(item.get("max_error_pct")),
        "median_nde": _r4(item.get("median_nde")),
        "median_mae_w": _r1(item.get("median_mae_w")),
        "median_baseline_nde": _r4(item.get("median_baseline_nde")),
        "passes": item.get("passes") is True,
    }


def _session_result(item: Mapping[str, Any], refs: Mapping[str, str]) -> dict[str, Any]:
    status = _enum(item.get("status"), schema.VALIDATION_STATUSES, "refused")
    reason = item.get("reason")
    return {
        "sig": _ref_of(item, refs),
        "status": status,
        "reason": (
            None
            if status == "ok" or reason is None
            else _enum(reason, schema.SESSION_REFUSALS, "other")
        ),
        "energy_error_pct": _r1(item.get("energy_error_pct")),
        "nde": _r4(item.get("nde")),
        "mae_w": _r1(item.get("mae_w")),
        "n_events": _count(item.get("n_events")),
        "usable_holdout_days": (
            None if item.get("usable_holdout_days") is None else _count(item.get("usable_holdout_days"))
        ),
        "passes": item.get("passes") is True,
        "reasons": _reasons(item.get("reasons"), schema.SESSION_REASONS),
    }


def _by_value(entry: Mapping[str, Any]) -> tuple[str, bytes]:
    """Sort key: the signature ref first, then the canonical bytes (never time)."""
    return (str(entry.get("sig") or "~"), canonical(entry))


def _validation(value: Any, refs: Mapping[str, str]) -> dict[str, Any] | None:
    if not isinstance(value, Mapping):
        return None
    status = _enum(value.get("status"), schema.VALIDATION_STATUSES, "refused")
    reason = _enum(value.get("reason"), schema.VALIDATION_REASONS, "other")
    devices = [
        _device_result(item, refs)
        for item in (value.get("devices") or [])
        if isinstance(item, Mapping)
    ]
    classes = [
        c
        for c in (
            _class_result(item)
            for item in (value.get("classes") or [])
            if isinstance(item, Mapping)
        )
        if c is not None
    ]
    sessions = [
        _session_result(item, refs)
        for item in (value.get("sessions") or [])
        if isinstance(item, Mapping)
    ]
    return {
        "status": status,
        "reason": None if status == "ok" or value.get("reason") is None else reason,
        "devices": sorted(devices, key=_by_value),
        "classes": sorted(classes, key=lambda c: c["class"]),
        "sessions": sorted(sessions, key=_by_value),
    }


# -- the power window ----------------------------------------------------------


def _block_means(values: Any, block: int) -> list[int | None]:
    """Reduce a series block by block to rounded ints; null below half finite steps.

    The sum and the count come from the finite steps only, so an all-gap block
    never reaches a mean (no numpy warning, no division by zero). A block with
    exactly half its steps finite carries a value; fewer is null (OQ2).
    """
    arr = np.asarray(values, dtype=np.float64)
    finite = np.isfinite(arr)
    totals = np.where(finite, arr, 0.0).reshape(-1, block).sum(axis=1)
    counts = finite.reshape(-1, block).sum(axis=1)
    return [
        int(round(float(total) / int(count))) if 2 * int(count) >= block else None
        for total, count in zip(totals, counts, strict=True)
    ]


def _window(context: Any) -> dict[str, Any]:
    """The consented power window: the last 28 days of gross and residual power (D-04, OQ2).

    Relative means of whole grid steps of at least 300 s, ending at, and
    including, the buffer's latest gross sample (``read_range`` reads
    ``[start, end)`` and the last grid point is ``end - step``, so the end is one
    step past that sample). When the span is not a whole number of blocks the
    oldest steps are dropped, never the newest. Only the whole-house gross and
    the plug-subtracted residual are read: no phase, plug, session, solar, grid
    or battery series, and no absolute time or bound is written (offsets are
    implied by the index and ``step_s``).
    """
    ctx = context if isinstance(context, Mapping) else {}
    grid_s = max(1, _int(ctx.get("grid_s")) or 30)
    block = max(1, -(-schema.WINDOW_MIN_STEP_S // grid_s))  # ceil(300 / grid_s)
    step_s = block * grid_s
    empty: dict[str, Any] = {"step_s": step_s, "gross_w": [], "residual_w": []}
    if "buffer_path" not in ctx:
        return empty
    conn = open_readonly(str(ctx["buffer_path"]))
    try:
        bounds = gross_bounds(conn)
    finally:
        conn.close()
    if bounds is None:
        return empty
    first_ms, last_ms = bounds
    step_ms = grid_s * 1000
    end_ms = last_ms + step_ms
    start_ms = max(first_ms, end_ms - schema.WINDOW_DAYS * 86_400_000)
    series, _window_by_key = _load_job_residual(
        {**ctx, "day_bounds_ms": [start_ms, end_ms]}
    )
    drop = len(series.gross) % block
    return {
        "step_s": step_s,
        "gross_w": _block_means(series.gross[drop:], block),
        "residual_w": _block_means(series.residual[drop:], block),
    }


# -- the builder -------------------------------------------------------------


def _run_sort_key(run: Mapping[str, Any]) -> tuple[Any, ...]:
    """The value tuple runs are sorted by, null as -1; never the run's time."""

    def _n(value: Any) -> float:
        return -1 if value is None else value

    trace = run["trace"]
    return (
        int(str(run["sig"])[1:]),
        _n(run["hour"]),
        _n(run["dur_s"]),
        _n(run["step_w"]),
        _n(run["energy_wh"]),
        run["captured"],
        canonical(trace) if trace is not None else b"",
    )


def _section_bytes(value: Any) -> int:
    return len(canonical(value))


def build_bundle(
    job: Mapping[str, Any], *, now_ms: int | None = None
) -> tuple[bytes, list[dict[str, Any]], str | None]:
    """Build the bundle bytes from the name-free job: ``(raw, sections, refused)``.

    ``refused`` is ``"empty_profile"`` (raw empty, no sections) when the job has
    no target; otherwise None. A run window is clipped at the end of the buffer's
    last gross sample, so the same buffer and job give the same bytes and SHA-256
    whatever the wall clock (D-06/SC4); ``now_ms`` is a test override of that clip.
    """
    raw_targets = job.get("targets")
    targets = (
        [t for t in raw_targets if isinstance(t, Mapping)] if _is_sequence(raw_targets) else []
    )
    if not targets:
        return b"", [], "empty_profile"

    for target in targets:
        if target.get("kind") not in schema.KINDS or target.get("detector") not in schema.DETECTORS:
            raise ValueError("target kind or detector outside the closed sets (collector bug)")
    targets.sort(key=lambda t: (str(t["kind"]), str(t.get("order", ""))))

    tz_name = job.get("tz_name") if isinstance(job.get("tz_name"), str) else None
    reader = _TraceReader(job.get("context"), now_ms)
    order_to_ref: dict[str, str] = {}
    signatures: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []

    for index, target in enumerate(targets):
        ref = f"s{index + 1:03d}"
        order = target.get("order")
        if isinstance(order, str):
            order_to_ref.setdefault(order, ref)
        detector = str(target["detector"])
        evidence = target.get("evidence")
        evidence = evidence if isinstance(evidence, Mapping) else {}
        n_runs_raw = _int(evidence.get("n_runs"))
        n_runs = None if n_runs_raw is None or n_runs_raw < 0 else n_runs_raw
        hour_hist, weekday_hist = _histograms(evidence.get("heat_counts"), n_runs)
        raw_states = target.get("states")
        states = [
            s
            for s in (_state(item) for item in (raw_states if _is_sequence(raw_states) else []))
            if s is not None
        ]
        signatures.append(
            {
                "ref": ref,
                "kind": str(target["kind"]),
                "detector": detector,
                "category": _enum(target.get("category"), schema.CATEGORIES, "unknown"),
                "category_source": _enum(
                    target.get("category_source"), schema.CATEGORY_SOURCES, "llm"
                ),
                "evidence": _enum(evidence.get("state"), schema.EVIDENCE_STATES, "none"),
                "n_runs": n_runs,
                "hour_hist": hour_hist,
                "weekday_hist": weekday_hist,
                "phase": _enum(evidence.get("phase"), schema.PHASES, None),
                "profile": _profile(evidence.get("profile")),
                "states": states,
                "session": _session(target.get("session")) if detector == "program" else None,
            }
        )
        occurrences = evidence.get("occurrences")
        for occurrence in (occurrences if _is_sequence(occurrences) else [])[
            : schema.RUNS_PER_SIGNATURE
        ]:
            if not isinstance(occurrence, Mapping):
                continue
            start_ms = _int(occurrence.get("start_ms"))
            dur_s = _finite(occurrence.get("dur_s"))
            runs.append(
                {
                    "sig": ref,
                    "hour": None if start_ms is None else local_hour(start_ms, tz_name),
                    "dur_s": _r1(dur_s),
                    "step_w": _int(occurrence.get("step_w")),
                    "energy_wh": _r1(occurrence.get("energy_wh")),
                    "captured": occurrence.get("captured") is True,
                    "trace": reader.read(start_ms, dur_s),
                }
            )
    runs.sort(key=_run_sort_key)

    validation = _validation(job.get("validation"), order_to_ref)
    window_flag = job.get("window")
    window = (
        _window(job.get("context"))
        if isinstance(window_flag, Mapping) and window_flag.get("enabled") is True
        else None
    )
    bundle = {
        "schema_version": schema.SCHEMA_VERSION,
        "signatures": signatures,
        "runs": runs,
        "validation": validation,
        "window": window,
    }
    violations = schema.validate_bundle(bundle)
    if violations:
        raise ValueError("bundle violates schema v1: " + "; ".join(violations[:10]))

    n_validation = (
        0
        if validation is None
        else len(validation["devices"]) + len(validation["sessions"])
    )
    n_devices = sum(1 for s in signatures if s["kind"] == "device")
    sections: list[dict[str, Any]] = [
        {
            "id": "signatures",
            "bytes": _section_bytes(signatures),
            "devices": n_devices,
            "candidates": len(signatures) - n_devices,
        },
        {"id": "traces", "bytes": _section_bytes(runs), "n": len(runs)},
        {"id": "validation", "bytes": _section_bytes(validation), "n": n_validation},
    ]
    if window is not None:
        sections.append(
            {"id": "window", "bytes": _section_bytes(window), "n": len(window["gross_w"])}
        )
    return canonical(bundle), sections, None
