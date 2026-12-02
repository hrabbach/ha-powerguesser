"""Pure payload shapers for the admin panel (PANEL-05; D-14..D-17).

The Devices tab's read commands build their payloads here, apart from the
websocket plumbing in ``panel_api``: one place owns the name hygiene, the
``unvalidated`` honesty rules (D-15) and the report view (D-17). Codes, numbers,
booleans and plain names only; the frontend composes every sentence.

References: PANEL-05; D-15, D-16, D-17; T-11-11, T-11-12.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

from homeassistant.util import dt as dt_util

from . import review_actions
from .capture import UNNAMED_CAPTURE_NAME
from .engine.capture.earlier_runs import basis_days
from .engine.learning.evidence import MIN_RHYTHM_RUNS
from .engine.validation.constants import MIN_COVERED_HOLDOUT_DAYS, MIN_USABLE_DAYS

# A name is capped before it is sent (Pitfall 13): LLM labels are not normalised.
NAME_SEND_MAX = 200
# Occurrences sent per evidence payload (the stored list is already capped at 25).
OCCURRENCES_SENT = 25
# English backend placeholders D-08 forbids showing in the UI: sent as a null name.
PLACEHOLDER_NAMES = (UNNAMED_CAPTURE_NAME, "Unknown")

# The validated bases a device row can carry (D-15). A learning-split figure is
# never one of them: it may appear only under "Unvalidated".
_VALIDATED_BASES = ("plug_session", "class_holdout")


def _plain_name(value: Any) -> str | None:
    """A name-like string capped at NAME_SEND_MAX code points, or None when empty."""
    if value is None:
        return None
    text = str(value)
    if not text:
        return None
    return text[:NAME_SEND_MAX]


def _safe_name(value: Any) -> str | None:
    """A device name through the placeholder filter and ``_plain_name`` (D-08)."""
    if not value or value in PLACEHOLDER_NAMES:
        return None
    return _plain_name(value)


def _finite_or_none(value: Any) -> float | None:
    """A finite float, or None (never NaN/Inf, never a coerced 0)."""
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _int_or_none(value: Any) -> int | None:
    """An int, or None (never a coerced 0)."""
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _dt_to_ms(value: Any) -> int | None:
    """A datetime as epoch milliseconds, or None when it cannot be converted."""
    try:
        return int(round(value.timestamp() * 1000))
    except (AttributeError, OverflowError, OSError, ValueError):
        return None


def _iso_to_ms(value: Any) -> int | None:
    """A stored ISO timestamp or ISO date as epoch milliseconds, or None.

    A full timestamp (with a ``T``) parses through ``dt_util.parse_datetime``; a
    naive one is taken as UTC. A date-only value (the D-16 class drift_since) is a
    local calendar day through ``dt_util.parse_date`` and ``start_of_local_day``,
    so it lands on the same date the HA user reads. Anything unparseable is None
    (never a plausible 0).
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if "T" not in text and " " not in text:
        parsed_date = dt_util.parse_date(text)
        if parsed_date is None:
            return None
        return _dt_to_ms(dt_util.start_of_local_day(parsed_date))
    parsed = dt_util.parse_datetime(text)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.UTC)
    return _dt_to_ms(parsed)


# The validation card's fixed figure keys, all null unless the basis supplies them.
_VALIDATION_KEYS = (
    "class",
    "peers",
    "session_from_ms",
    "session_to_ms",
    "nde",
    "mae_w",
    "baseline_nde",
    "n_events",
    "holdout_start_ms",
    "holdout_end_ms",
    "train_cutoff_ms",
)


def device_detail(hub: Any, uuid: str) -> dict[str, Any]:
    """A device's detail: its row plus its validation figures and its drift (D-15, D-16).

    The validation block is decided from the live view's basis, never from the
    attributes' status: a ``plug_session`` device carries only its session window,
    a ``class_holdout`` device only its class, peers and the holdout metrics, and
    an unvalidated device carries none of them (only the row's ``split_pct``).
    Every timestamp is epoch milliseconds (a date-only drift_since through
    ``start_of_local_day``); every number is a finite float or None. The drift
    block passes the reason code through unchanged and names the evidence state
    (``insufficient`` | ``sufficient``), so the panel can never read "no drift"
    when drift could not be judged.
    """
    devices = hub.devices
    row = device_row(hub, uuid)
    _state, details = devices.validation_details(uuid)
    attrs = devices.attributes(uuid)
    drift_view = devices._drift_view(uuid)
    basis = details.get("validation_basis")
    validation = {key: None for key in _VALIDATION_KEYS}
    if basis == "plug_session":
        validation["session_from_ms"] = _iso_to_ms(attrs.get("validation_session_start"))
        validation["session_to_ms"] = _iso_to_ms(attrs.get("validation_session_end"))
    elif basis == "class_holdout":
        validation["class"] = details.get("validation_class")
        validation["peers"] = _int_or_none(details.get("validation_peers"))
        validation["nde"] = _finite_or_none(details.get("nde"))
        validation["mae_w"] = _finite_or_none(details.get("mae_w"))
        validation["baseline_nde"] = _finite_or_none(details.get("baseline_nde"))
        validation["n_events"] = _int_or_none(details.get("n_events"))
        validation["holdout_start_ms"] = _iso_to_ms(details.get("holdout_start"))
        validation["holdout_end_ms"] = _iso_to_ms(details.get("holdout_end"))
        validation["train_cutoff_ms"] = _iso_to_ms(details.get("train_cutoff"))
    reason = drift_view.get("reason")
    return {
        "device": row,
        "validation": validation,
        "drift": {
            "detected": bool(drift_view.get("drift")),
            "reason": str(reason) if reason else None,
            "since_ms": _iso_to_ms(drift_view.get("since")),
            "evidence": str(details.get("drift_evidence") or "insufficient"),
        },
    }


# The eight threshold keys an ok report carries (the report's own values).
_THRESHOLD_KEYS = (
    "min_usable_days",
    "min_covered_holdout_days",
    "min_events_figure",
    "min_events_pass",
    "max_device_error_pct",
    "class_min_passing",
    "class_max_median_pct",
    "class_max_peer_pct",
)


def _device_name(hub: Any, uuid: Any) -> str | None:
    """The confirmed device's name for a uuid, or None when it is gone (D-17)."""
    devices = getattr(hub, "devices", None)
    record = devices.record(str(uuid)) if devices is not None and uuid else None
    if not isinstance(record, Mapping):
        return None
    return _safe_name(record.get("name"))


def report_view(hub: Any) -> dict[str, Any]:
    """The latest run_validation report as the panel shows it (PANEL-05; D-17, T-11-10).

    Four states distinguished by words: ``none`` (no report), ``refused`` (with
    its reason and the two data-gate thresholds from the constants), ``not_passed``
    (an ok report where nothing passed) and ``passed`` (with the measured/passed
    counts). Every value is built into a NEW dict from a fixed key list, so no
    plug entity id, channel number, signature id or peer-entity list can reach the
    payload (T-11-10). A session row carries the device name resolved from
    ``device_uuid``, or null when the device is gone. Holdout ``start_ms``/``end_ms``
    and ``train_cutoff_ms`` of 0 become null (never a 1970 window).
    """
    report = getattr(getattr(hub, "validation", None), "latest_report", None)
    empty: dict[str, Any] = {
        "state": "none",
        "generated_ms": None,
        "reason": None,
        "thresholds": None,
        "measured": None,
        "passed": None,
        "classes": [],
        "classes_passed": None,
        "sessions": [],
        "sessions_passed": None,
        "holdout": None,
        "train_cutoff_ms": None,
    }
    if not isinstance(report, Mapping):
        return empty

    holdout_ms: dict[str, int] | None = None
    raw_holdout = report.get("holdout")
    if isinstance(raw_holdout, Mapping):
        start = _int_or_none(raw_holdout.get("start_ms"))
        end = _int_or_none(raw_holdout.get("end_ms"))
        if start and end:
            holdout_ms = {"start_ms": start, "end_ms": end}
    raw_cutoff = _int_or_none(report.get("train_cutoff_ms"))
    common = {
        "generated_ms": _iso_to_ms(report.get("generated_at")),
        "holdout": holdout_ms,
        "train_cutoff_ms": raw_cutoff if raw_cutoff else None,
    }

    if report.get("status") != "ok":
        return {
            **empty,
            **common,
            "state": "refused",
            "reason": str(report.get("reason") or "unknown"),
            "thresholds": {
                "min_usable_days": MIN_USABLE_DAYS,
                "min_covered_holdout_days": MIN_COVERED_HOLDOUT_DAYS,
            },
        }

    raw_thresholds = report.get("thresholds")
    raw_thresholds = raw_thresholds if isinstance(raw_thresholds, Mapping) else {}
    thresholds = {
        key: _finite_or_none(raw_thresholds.get(key)) for key in _THRESHOLD_KEYS
    }
    devices = [d for d in (report.get("devices") or []) if isinstance(d, Mapping)]
    measured = len(devices)
    passed = sum(1 for entry in devices if entry.get("passes") is True)
    raw_classes = [c for c in (report.get("classes") or []) if isinstance(c, Mapping)]
    classes = [
        {
            "class": str(entry.get("class") or ""),
            "peers": _int_or_none(entry.get("peers")),
            "passing": _int_or_none(entry.get("passing")),
            "median_error_pct": _finite_or_none(entry.get("median_error_pct")),
            "max_error_pct": _finite_or_none(entry.get("max_error_pct")),
            "passes": bool(entry.get("passes")),
        }
        for entry in raw_classes
    ]
    classes_passed = sum(1 for entry in raw_classes if entry.get("passes") is True)
    raw_sessions = [s for s in (report.get("sessions") or []) if isinstance(s, Mapping)]
    sessions = [
        {
            "name": _device_name(hub, entry.get("device_uuid")),
            "window_start_ms": _iso_to_ms(entry.get("window_start")),
            "window_end_ms": _iso_to_ms(entry.get("window_end")),
            "error_pct": _finite_or_none(entry.get("energy_error_pct")),
            "passes": bool(entry.get("passes")),
            "reason": str(entry["reason"]) if entry.get("reason") else None,
        }
        for entry in raw_sessions
    ]
    sessions_passed = sum(1 for entry in raw_sessions if entry.get("passes") is True)
    state = "passed" if (passed or classes_passed or sessions_passed) else "not_passed"
    return {
        **common,
        "state": state,
        "reason": None,
        "thresholds": thresholds,
        "measured": measured,
        "passed": passed,
        "classes": classes,
        "classes_passed": classes_passed,
        "sessions": sessions,
        "sessions_passed": sessions_passed,
    }


def evidence_payload(evidence: Any, state: str) -> dict[str, Any]:
    """Shape one evidence value into the panel's ``{"state", "data"}`` block (D-12).

    The stored dict is shallow-copied (never mutated): occurrences are cut to
    OCCURRENCES_SENT, ``n_total`` sizes the more-runs line, and the rhythm is the
    backend's selection (``rhythm_view``) with ``rhythm_min_runs`` for the panel
    to print. A non-Mapping evidence value (or one with no active artefact) is a
    null ``data``.
    """
    data = None
    if isinstance(evidence, Mapping):
        data = dict(evidence)
        data["occurrences"] = list(data.get("occurrences") or [])[:OCCURRENCES_SENT]
        data["n_total"] = int(data.get("n_runs") or 0) + int(
            data.get("n_captured_unmatched") or 0
        )
        data["rhythm"] = review_actions.rhythm_view(data.get("rhythm"))
        data["rhythm_min_runs"] = MIN_RHYTHM_RUNS
    return {"state": state, "data": data}


def device_row(hub: Any, uuid: str) -> dict[str, Any]:
    """One confirmed device's list/detail row (D-15, T-11-11).

    The figure rules are decided here, from the live device view, never the
    report's ``confirmed_devices`` snapshot and never the attributes' ``status``:
    ``via``/``error_pct`` are set only while the live view's ``unvalidated`` is
    false, and ``split_pct`` (the learning-split consistency figure) only while it
    is true, so a figure can never be read as measured accuracy when no validation
    passed. ``drift`` is the device's merged drift flag (D-16). A missing name is
    null (the panel prints ``candidate.unnamed``).
    """
    devices = hub.devices
    rec = devices.record(uuid)
    attrs = devices.attributes(uuid)
    unvalidated = True if rec is None else bool(attrs.get("unvalidated"))
    basis = attrs.get("validation_basis")
    figure = _finite_or_none(attrs.get("validation_error_pct"))
    if unvalidated:
        via: str | None = None
        error_pct: float | None = None
        split_pct: float | None = figure
    else:
        via = basis if basis in _VALIDATED_BASES else None
        error_pct = figure
        split_pct = None
    kind = str(rec.get("kind") or "switched") if isinstance(rec, Mapping) else "switched"
    raw_name = rec.get("name") if isinstance(rec, Mapping) else None
    return {
        "uuid": uuid,
        "name": _safe_name(raw_name),
        "kind": kind,
        "unvalidated": unvalidated,
        "via": via,
        "error_pct": error_pct,
        "split_pct": split_pct,
        "drift": bool(attrs.get("drift")),
    }


# The six numeric figures a compare side carries and their differences compute from
# (D-12): step, duration, energy per run/day and rhythm runs-per-day and gap.
_COMPARE_FIGURES = (
    "step_w",
    "dur_s",
    "wh_per_run",
    "wh_per_day",
    "runs_per_day",
    "gap_s",
)


def _compare_identity(
    hub: Any,
    kind: str,
    ident: str,
    visible: Sequence[Mapping[str, Any]],
) -> tuple[str | None, str]:
    """One compare side's name and kind (``switched`` | ``program``), D-12.

    A device resolves its name from the in-memory record (through the placeholder
    filter and the cap); a candidate resolves the same name ``candidate_row`` does
    (the decision record's name, else the label when it is not a backend
    placeholder). ``visible`` is the one ``visible_candidates()`` read the caller
    already took, so the resolution starts no second fit.
    """
    if kind == "device":
        devices = getattr(hub, "devices", None)
        record = devices.record(ident) if devices is not None else None
        if not isinstance(record, Mapping):
            return None, "switched"
        return _safe_name(record.get("name")), str(record.get("kind") or "switched")
    cand = review_actions.find_candidate(hub, ident, visible=visible)
    if cand is None:
        return None, "switched"
    review = getattr(getattr(hub, "learning", None), "review", None)
    decisions = getattr(review, "decisions", None)
    record = (
        decisions.get(str(cand.get("signature_id") or ""))
        if isinstance(decisions, Mapping)
        else None
    )
    decision = record if isinstance(record, Mapping) else {}
    name = decision.get("name")
    if name:
        out = _plain_name(name)
    else:
        label = cand.get("label")
        out = None if not label or label in PLACEHOLDER_NAMES else _plain_name(label)
    return out, str(cand.get("kind") or "switched")


def compare_side(
    hub: Any,
    target: Mapping[str, Any],
    evidence: Any,
    state: str,
    *,
    visible: Sequence[Mapping[str, Any]],
    trace: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One side of a comparison (D-12, D-13).

    ``kind``/``id`` are the caller's target; ``name`` and ``type`` come from the
    stored record (through ``_compare_identity``). Every figure is null unless the
    evidence is ready (D-12): a none/pending/failed side shows its state and a null
    figure, never 0. The six figures are the stored profile p50s (step, duration),
    the energy per run and per day and the rhythm selection's runs-per-day and gap.
    ``tod`` and ``weekdays`` are the rhythm selection for the Pattern table.
    ``trace`` is the median/band series (D-13), null until plan 11-04 Task 2.
    """
    kind = str(target.get("kind") or "")
    ident = str(target.get("id") or "")
    name, side_type = _compare_identity(hub, kind, ident, visible)
    side: dict[str, Any] = {
        "kind": kind,
        "id": ident,
        "name": name,
        "type": side_type,
        "state": state,
        "n_runs": None,
        "step_w": None,
        "dur_s": None,
        "wh_per_run": None,
        "wh_per_day": None,
        "runs_per_day": None,
        "gap_s": None,
        "tod": None,
        "weekdays": [],
        "trace": trace,
    }
    if state != "ready" or not isinstance(evidence, Mapping):
        return side
    profile = evidence.get("profile")
    profile = profile if isinstance(profile, Mapping) else {}
    step = profile.get("step_w")
    step = step if isinstance(step, Mapping) else {}
    dur = profile.get("dur_s")
    dur = dur if isinstance(dur, Mapping) else {}
    side["n_runs"] = _int_or_none(evidence.get("n_runs"))
    side["step_w"] = _finite_or_none(step.get("p50"))
    side["dur_s"] = _finite_or_none(dur.get("p50"))
    side["wh_per_run"] = _finite_or_none(profile.get("wh_per_run"))
    side["wh_per_day"] = _finite_or_none(profile.get("wh_per_day"))
    rhythm = review_actions.rhythm_view(evidence.get("rhythm"))
    if isinstance(rhythm, Mapping):
        side["runs_per_day"] = _finite_or_none(rhythm.get("runs_per_day"))
        side["gap_s"] = _finite_or_none(rhythm.get("gap_median_s"))
        tod = rhythm.get("tod")
        side["tod"] = dict(tod) if isinstance(tod, Mapping) else None
        side["weekdays"] = [int(d) for d in (rhythm.get("weekdays") or [])]
    return side


def _candidate_name(hub: Any, cand: Mapping[str, Any]) -> str | None:
    """A candidate's displayed name for a capture target (owner Q6, D-08).

    The decision record's name wins; otherwise the candidate label while it is
    not a backend placeholder. The same rule ``candidate_row`` uses, so a target
    list and the review list never disagree on a name.
    """
    review = getattr(getattr(hub, "learning", None), "review", None)
    decisions = getattr(review, "decisions", None)
    record = (
        decisions.get(str(cand.get("signature_id") or ""))
        if isinstance(decisions, Mapping)
        else None
    )
    decision = record if isinstance(record, Mapping) else {}
    name = decision.get("name")
    if name:
        return _plain_name(name)
    label = cand.get("label")
    return None if not label or label in PLACEHOLDER_NAMES else _plain_name(label)


def capture_targets(
    hub: Any, visible: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """The capture target options (S6, PANEL-04, owner Q6).

    Every visible candidate (capture previews included) and every confirmed
    device, in the order the server sends them; a backend placeholder name is
    sent as null, so the panel prints ``candidate.unnamed`` rather than an
    English placeholder. ``visible`` is the one ``visible_candidates()`` read the
    caller already took (T-11-20: no display name is ever a capture label).
    """
    candidates = [
        {"id": str(cand.get("signature_id") or ""), "name": _candidate_name(hub, cand)}
        for cand in visible
    ]
    devices_api = getattr(hub, "devices", None)
    devices: list[dict[str, Any]] = []
    if devices_api is not None:
        devices = [
            {
                "id": str(entry.get("device_uuid") or ""),
                "name": _safe_name(entry.get("label")),
            }
            for entry in devices_api.confirmed_entries()
        ]
    return {"candidates": candidates, "devices": devices}


def capture_view(hub: Any, entry: Mapping[str, Any]) -> dict[str, Any]:
    """Shape one capture record's list_view entry into the panel's CaptureView.

    Codes, numbers, booleans and plain names only: verdict, quality flags, the
    five snapped figures, the window, the resolved target, the attached_as state,
    up to three similar rows (no score, D-11), the near-twin flag and its twin,
    and the earlier-runs count with its basis days. A placeholder or empty name
    is sent as null; every number is a finite float or None (never a coerced 0).
    """
    result = entry.get("result")
    result = result if isinstance(result, Mapping) else {}
    similar_raw = result.get("similar")
    similar_raw = similar_raw if isinstance(similar_raw, Mapping) else {}
    raw_top = similar_raw.get("top")
    raw_top = raw_top if isinstance(raw_top, list) else []
    similar = [
        {
            "kind": str(row.get("kind") or ""),
            "name": _safe_name(row.get("name")),
            "step_w": _finite_or_none(row.get("step_w")),
            "dur_s": _finite_or_none(row.get("dur_s")),
        }
        for row in raw_top[:3]
        if isinstance(row, Mapping)
    ]
    raw_twin = similar_raw.get("twin")
    twin = (
        {
            "kind": str(raw_twin.get("kind") or ""),
            "name": _safe_name(raw_twin.get("name")),
        }
        if isinstance(raw_twin, Mapping)
        else None
    )
    earlier_raw = entry.get("earlier_runs")
    earlier = None
    if isinstance(earlier_raw, Mapping) and earlier_raw.get("n") is not None:
        earlier = {
            "n": _int_or_none(earlier_raw.get("n")),
            "days": basis_days(earlier_raw.get("basis")),
        }
    raw_target = entry.get("target")
    target = (
        {
            "kind": str(raw_target.get("kind") or ""),
            "id": str(raw_target.get("id") or ""),
            "name": _safe_name(raw_target.get("name")),
        }
        if isinstance(raw_target, Mapping)
        else None
    )
    return {
        "capture_id": entry.get("capture_id"),
        "mode": entry.get("mode"),
        "state": entry.get("state"),
        "reason_code": entry.get("reason_code"),
        "verdict": result.get("verdict"),
        "flags": [str(flag) for flag in (result.get("quality_flags") or [])],
        "rise_ms": _int_or_none(result.get("rise_ms")),
        "fall_ms": _int_or_none(result.get("fall_ms")),
        "step_w": _finite_or_none(result.get("step_w")),
        "dur_s": _finite_or_none(result.get("dur_s")),
        "energy_wh": _finite_or_none(result.get("energy_wh")),
        "window_start_ms": _int_or_none(entry.get("window_start_ms")),
        "window_end_ms": _int_or_none(entry.get("window_end_ms")),
        "target": target,
        "target_state": entry.get("target_state"),
        "attached_as": entry.get("attached_as"),
        "similar": similar,
        "near_twin": bool(similar_raw.get("near_twin")),
        "twin": twin,
        "earlier": earlier,
    }


def preview_view(hub: Any, preview: Mapping[str, Any]) -> dict[str, Any]:
    """Shape a preview dry-run into the panel's PreviewView (S8 preview, D-01).

    Codes, numbers, booleans and plain names only, using the same name hygiene as
    :func:`capture_view`: the snapped verdict, quality flags, reason code, the
    five figures, the interpreted window, the preview trace (null for verdict
    none), up to three similar rows without a score (D-11), the near-twin flag
    and its twin. No earlier-runs block exists in the preview (D-01).
    """
    result = preview.get("result")
    result = result if isinstance(result, Mapping) else {}
    similar_raw = preview.get("similar")
    similar_raw = similar_raw if isinstance(similar_raw, Mapping) else {}
    raw_top = similar_raw.get("top")
    raw_top = raw_top if isinstance(raw_top, list) else []
    similar = [
        {
            "kind": str(row.get("kind") or ""),
            "name": _safe_name(row.get("name")),
            "step_w": _finite_or_none(row.get("step_w")),
            "dur_s": _finite_or_none(row.get("dur_s")),
        }
        for row in raw_top[:3]
        if isinstance(row, Mapping)
    ]
    raw_twin = similar_raw.get("twin")
    twin = (
        {
            "kind": str(raw_twin.get("kind") or ""),
            "name": _safe_name(raw_twin.get("name")),
        }
        if isinstance(raw_twin, Mapping)
        else None
    )
    raw_trace = preview.get("trace")
    trace = dict(raw_trace) if isinstance(raw_trace, Mapping) else None
    return {
        "verdict": result.get("verdict"),
        "flags": [str(flag) for flag in (result.get("quality_flags") or [])],
        "reason_code": result.get("reason_code"),
        "rise_ms": _int_or_none(result.get("rise_ms")),
        "fall_ms": _int_or_none(result.get("fall_ms")),
        "step_w": _finite_or_none(result.get("step_w")),
        "dur_s": _finite_or_none(result.get("dur_s")),
        "energy_wh": _finite_or_none(result.get("energy_wh")),
        "window_start_ms": _int_or_none(preview.get("start_ms")),
        "window_end_ms": _int_or_none(preview.get("end_ms")),
        "trace": trace,
        "similar": similar,
        "near_twin": bool(similar_raw.get("near_twin")),
        "twin": twin,
    }


def compare_diff(
    a: Mapping[str, Any], b: Mapping[str, Any], *, step_comparable: bool
) -> dict[str, Any]:
    """The difference ``b - a`` for the six compare figures (D-12).

    A figure is null when either side lacks it (a none/pending/failed side, or a
    missing profile or rhythm value), so missing evidence never becomes a number.
    ``step_w`` is additionally null when the two sides are not comparable (a
    switched side's step is its rise, a program's its plateau), so the panel can
    read ``compare.not_comparable``.
    """
    out: dict[str, Any] = {}
    for key in _COMPARE_FIGURES:
        av = a.get(key)
        bv = b.get(key)
        if key == "step_w" and not step_comparable:
            out[key] = None
        elif isinstance(av, (int, float)) and isinstance(bv, (int, float)):
            out[key] = float(bv) - float(av)
        else:
            out[key] = None
    return out
