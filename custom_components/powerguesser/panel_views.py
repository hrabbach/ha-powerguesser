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

from homeassistant.const import ATTR_FRIENDLY_NAME
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from . import review_actions, settings, settings_actions
from .capture import UNNAMED_CAPTURE_NAME
from .consent import consent_valid, format_origin
from .const import (
    CONF_INVERT_PHASES,
    CONF_LLM_API_KEY,
    CONF_LLM_BASE_URL,
    CONF_LLM_MODEL,
    CONF_LLM_PROBE,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    CONF_SCHEDULE,
    CONF_SHARE_NAMES,
    DEFAULT_SCHEDULE,
    DOMAIN,
    ISSUE_LEARNING_CONSENT,
    LEARNING_LIMITS,
)
from .engine.capture.earlier_runs import basis_days
from .engine.learning.evidence import MIN_RHYTHM_RUNS
from .engine.model import Role
from .engine.validation.constants import MIN_COVERED_HOLDOUT_DAYS, MIN_USABLE_DAYS
from .llm_client import endpoint_location, endpoint_origin
from .review_store import resolve_session_target

# A name is capped before it is sent (Pitfall 13): LLM labels are not normalised.
NAME_SEND_MAX = 200
# Occurrences sent per evidence payload (the stored list is already capped at 25).
OCCURRENCES_SENT = 25
# The list cap (RESEARCH A2): each row costs one candidate token, i.e. one
# canonical JSON plus sha256 plus a fingerprint, computed synchronously on the
# event loop, so the cap is not raised without measuring (review L140@bb5ab4c).
# The visible list is cut to this before any row is built, so a request over a
# long candidate list never pays for a row it does not send. It lives here and
# panel_api imports it: panel_api imports panel_views at module level (never the
# other way round), so the shared helpers and this cap must not live in panel_api
# (review L453@3fab1ca, T-14-34).
MAX_LIST_ROWS = 100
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


def _share(mapping: Any) -> float | None:
    """The ``share`` of a scores sub-mapping, or None (never 0, never NaN/Inf).

    Finite-guarded through ``_finite_or_none`` so a NaN or infinite share reads
    null in the review list rows and in the S25 merge-candidate rows alike
    (review L453@3fab1ca).
    """
    if not isinstance(mapping, Mapping):
        return None
    return _finite_or_none(mapping.get("share"))


def candidate_display_name(
    cand: Mapping[str, Any], decision: Mapping[str, Any]
) -> str | None:
    """A candidate's displayed name: the decision record's name, else the label.

    The decision record's name wins (through ``_plain_name``); otherwise the
    candidate label unless it is empty or a backend placeholder, else None. The
    single rule the review list rows (:func:`panel_api.candidate_row`) and the S25
    merge-candidate rows share, so a candidate never reads two names (D-08; review
    L453@3fab1ca).
    """
    name = decision.get("name")
    if name:
        return _plain_name(name)
    label = cand.get("label")
    return None if not label or label in PLACEHOLDER_NAMES else _plain_name(label)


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


def _pending_merge_view(devices: Any, uuid: str) -> dict[str, Any] | None:
    """The device's pending-merge marker as ``{names, requested_at_ms}`` or None (D-07, S27).

    The names come from the marker snapshot in request order (never the live
    Review list), each through the placeholder filter and the cap (T-14-15). The
    marker is authoritative over a re-emitted signature; an empty or non-mapping
    marker reads None. A missing ``requested_at`` is null (never a plausible 0).
    """
    marker = devices.pending_merge(uuid)
    if not isinstance(marker, Mapping):
        return None
    names = [
        _safe_name(source.get("name"))
        for source in (marker.get("sources") or [])
        if isinstance(source, Mapping)
    ]
    return {
        "names": names,
        "requested_at_ms": _iso_to_ms(marker.get("requested_at")),
    }


def _merge_undo_view(
    devices: Any, uuid: str, active_v: int | None
) -> dict[str, Any] | None:
    """The undoable or blocked merge as ``{state, merged_names, accepted_at_ms, expect_v}`` (D-15, S29).

    ``state`` is the device layer's ``available`` (the active version is an
    un-rolled merge) or ``blocked_newer`` (a newer version sits on top of an
    un-rolled merge below it); None when neither applies. ``merged_names`` are the
    merge version's provenance source names in order (safe names, T-14-15),
    ``accepted_at_ms`` its accepted timestamp and ``expect_v`` the active-version
    guard token the panel sends back.
    """
    state = devices.merge_undo_state(uuid)
    if not isinstance(state, Mapping):
        return None
    version_no = _int_or_none(state.get("version"))
    rec = devices.record(uuid)
    entry: Mapping[str, Any] | None = None
    for candidate in (rec.get("versions") or []) if isinstance(rec, Mapping) else []:
        if isinstance(candidate, Mapping) and _int_or_none(candidate.get("v")) == version_no:
            entry = candidate
            break
    merge = entry.get("merge") if isinstance(entry, Mapping) else None
    names: list[str | None] = []
    if isinstance(merge, Mapping):
        for source in merge.get("sources") or []:
            if isinstance(source, Mapping):
                names.append(_safe_name(source.get("name")))
    return {
        "state": str(state.get("state") or ""),
        "merged_names": names,
        "accepted_at_ms": (
            _iso_to_ms(entry.get("accepted_at")) if isinstance(entry, Mapping) else None
        ),
        "expect_v": active_v,
    }


# The closed set of version ``source`` words the card names (UI-SPEC S79).
# Anything else (a hand-edited Store, a future source) reads "other".
_VERSION_SOURCES = ("confirm", "proposal", "capture", "merge", "learning")


def _versions_view(rec: Any, active_v: int | None) -> list[dict[str, Any]]:
    """Every stored parameter version of a device, newest first (S79, D-17, D-22).

    One row per stored version with exactly the six keys ``v``, ``source``,
    ``accepted_at_ms``, ``active``, ``merge`` and ``undoes_merge``: no artefact,
    score, parameter or state body is ever sent (T-22-08). ``source`` is mapped
    through the closed set (:data:`_VERSION_SOURCES`), anything else "other".
    ``merge`` is None for a non-merge version and ``{"rolled_back": bool}`` for a
    merge version. ``undoes_merge`` is true for a row whose version lies below an
    un-rolled merge version (rolling back to it would undo that merge), mirroring
    ``config_flow._rollback_merge_note``. Owner decision D-22 sends every stored
    version with no cap and no truncation flag; a version is added only by an
    accepted change, so the list grows with deliberate admin actions (T-22-45).
    """
    if not isinstance(rec, Mapping):
        return []
    entries: list[tuple[int, str, int | None, dict[str, Any] | None]] = []
    merge_versions: list[int] = []
    for entry in rec.get("versions") or []:
        if not isinstance(entry, Mapping):
            continue
        v = _int_or_none(entry.get("v"))
        if v is None:
            continue
        source = str(entry.get("source") or "")
        if source not in _VERSION_SOURCES:
            source = "other"
        merge = entry.get("merge")
        if isinstance(merge, Mapping):
            if merge.get("rolled_back_at") is None:
                merge_versions.append(v)
            merge_view: dict[str, Any] | None = {
                "rolled_back": merge.get("rolled_back_at") is not None
            }
        else:
            merge_view = None
        entries.append((v, source, _iso_to_ms(entry.get("accepted_at")), merge_view))
    entries.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "v": v,
            "source": source,
            "accepted_at_ms": accepted,
            "active": active_v is not None and v == active_v,
            "merge": merge_view,
            "undoes_merge": any(mv > v for mv in merge_versions),
        }
        for v, source, accepted, merge_view in entries
    ]


def _merge_candidates(hub: Any, kind: str) -> list[dict[str, Any]]:
    """The S25 "Add a candidate…" list: eligible visible switched candidates (D-09).

    Empty for a program device (programs are never a merge target, D-40). The
    visible list is cut to :data:`MAX_LIST_ROWS` BEFORE any token is computed
    (each :func:`review_actions.candidate_token` is a canonical JSON plus sha256
    plus a fingerprint on the event loop, so the cap bounds the cost, T-14-34;
    the same rule ``ws_review_list`` applies, review L454@3fab1ca): each row is
    ``{signature_id, expect, name, share_train}`` and a NaN or infinite train
    share reads null.
    """
    if kind == "program":
        return []
    review = getattr(getattr(hub, "learning", None), "review", None)
    decisions = getattr(review, "decisions", None)
    visible = hub.learning.visible_candidates()
    rows: list[dict[str, Any]] = []
    for cand in visible[:MAX_LIST_ROWS]:
        if str(cand.get("kind") or "") != "switched":
            continue
        sig = str(cand.get("signature_id") or "")
        record = decisions.get(sig) if isinstance(decisions, Mapping) else None
        decision = record if isinstance(record, Mapping) else {}
        scores = cand.get("scores") if isinstance(cand.get("scores"), Mapping) else {}
        train = scores.get("train") if isinstance(scores.get("train"), Mapping) else None
        rows.append(
            {
                "signature_id": sig,
                "expect": review_actions.candidate_token(hub, cand),
                "name": candidate_display_name(cand, decision),
                "share_train": _share(train),
            }
        )
    return rows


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
    rec = devices.record(uuid)
    active_v = _int_or_none(rec.get("active_v")) if isinstance(rec, Mapping) else None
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
    # DISM-06: how many runs this device's dismissal list holds (D-11). It never
    # changes a validation figure; it only makes the dismissals visible at the
    # figure. 0 without a Store.
    validation["excluded_n"] = len(review_actions.dismissed_for(hub, dev_uuid=uuid))
    reason = drift_view.get("reason")
    # D-11: the back-fill block carries the device's BackfillRecord (or null) and
    # whether a preview job runs for it. A hub without a backfill attribute reads
    # {record: None, running: False}, so an old call path never crashes.
    backfill = getattr(hub, "backfill", None)
    backfill_block = {
        "record": backfill.record_view(uuid) if backfill is not None else None,
        "running": bool(backfill.job_running_for(uuid))
        if backfill is not None
        else False,
    }
    return {
        "device": row,
        "validation": validation,
        "backfill": backfill_block,
        "drift": {
            "detected": bool(drift_view.get("drift")),
            "reason": str(reason) if reason else None,
            "since_ms": _iso_to_ms(drift_view.get("since")),
            "evidence": str(details.get("drift_evidence") or "insufficient"),
        },
        "proposal": _proposal_view(hub, uuid),
        # Every stored parameter version, newest first (D-17, D-22, S79): the
        # Versions card lists them all with no cap and no truncation flag.
        "versions": _versions_view(rec, active_v),
        # The token of the device's current name (D-27): the panel sends it back
        # with a rename, the same function the rename guard compares. None for a
        # missing, retired or unconfirmed record, so the panel never exposes a
        # usable token for a device that cannot be renamed.
        "name_expect": review_actions.device_name_token(hub.entry, rec),
        "active_v": active_v,
        "pending_merge": (
            _pending_merge_view(devices, uuid) if row["merge_pending"] else None
        ),
        "merge_undo": _merge_undo_view(devices, uuid, active_v),
        "merge_candidates": _merge_candidates(hub, row["kind"]),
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


def _excluded_total(hub: Any) -> int:
    """The size of the dismissal Store, 0 without one (DISM-06)."""
    store = getattr(hub, "dismissals", None)
    if store is None:
        return 0
    return len(store.records())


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
        "excluded_total": _excluded_total(hub),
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
        "excluded_total": _excluded_total(hub),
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


def _pending_proposal(hub: Any, uuid: str) -> Mapping[str, Any] | None:
    """The device's pending proposal, or None when it has no usable one (PROP-01, D-03).

    A hand-edited record whose pending proposal is not a mapping or has no
    non-empty string ``proposed_at`` is treated as absent: it can never be
    accepted or discarded (the stale guard refuses it), so the panel must not
    offer the card or the row chip for it (T-13-34).
    """
    rec = hub.devices.record(uuid)
    pending = rec.get("pending_proposal") if isinstance(rec, Mapping) else None
    if not isinstance(pending, Mapping):
        return None
    proposed_at = pending.get("proposed_at")
    if not isinstance(proposed_at, str) or not proposed_at:
        return None
    return pending


def _proposal_view(hub: Any, uuid: str) -> dict[str, Any] | None:
    """The device's proposal read model, or None with no usable pending proposal (PROP-01; D-02, D-25).

    Source-agnostic (D-02): ``source`` defaults to ``"learning"`` (the LLM path
    stores no source) and an unknown code passes through unchanged, so Phase 14's
    ``"merge"`` fits without a redesign. ``active_S``/``proposed_S`` come from the
    stored ``artefact.proposal_gate`` through ``_finite_or_none`` (never a coerced
    0; a NaN score is null); ``basis`` is the gate's code or null. For a merge
    source the same pair comes from the refit's ``merge.ab`` when present (Phase 13
    D-25 same-holdout delta), else the gate pair, and the whole S28 preview group
    (``merged_names`` marker order, the run counts, the retention pair, the fit
    cutoff and holdout days, the plug-link and multimodality flags) is filled from
    the stored ``merge`` payload, null when it is absent or not a mapping (D-11).
    Every value is a finite number, an int, a bool or None: a merge flag is a bool
    only when it was stored as one, else null.
    """
    pending = _pending_proposal(hub, uuid)
    if pending is None:
        return None
    artefact = pending.get("artefact")
    gate = artefact.get("proposal_gate") if isinstance(artefact, Mapping) else None
    gate = gate if isinstance(gate, Mapping) else {}
    source = str(pending.get("source") or "learning")
    capture_ids = pending.get("capture_ids")

    basis = gate.get("basis")
    active_S = _finite_or_none(gate.get("active_S"))
    proposed_S = _finite_or_none(gate.get("proposed_S"))
    merged_names: list[str | None] | None = None
    n_added_runs: int | None = None
    added_first_ms: int | None = None
    added_last_ms: int | None = None
    n_already_counted: int | None = None
    kept_x: int | None = None
    kept_y: int | None = None
    fit_cutoff_ms: int | None = None
    holdout_days: int | None = None
    plug_link_at_risk: bool | None = None
    multimodal: bool | None = None

    if source == "merge":
        basis = "merge_holdout"
        merge = pending.get("merge")
        merge = merge if isinstance(merge, Mapping) else None
        if merge is not None:
            raw_names = merge.get("names")
            merged_names = (
                [_safe_name(name) for name in raw_names]
                if isinstance(raw_names, (list, tuple))
                else []
            )
            n_added_runs = _int_or_none(merge.get("n_added"))
            added_first_ms = _int_or_none(merge.get("added_first_ms"))
            added_last_ms = _int_or_none(merge.get("added_last_ms"))
            n_already_counted = _int_or_none(merge.get("n_already_counted"))
            kept_x = _int_or_none(merge.get("kept_x"))
            kept_y = _int_or_none(merge.get("kept_y"))
            fit_cutoff_ms = _int_or_none(merge.get("fit_cutoff_ms"))
            holdout_days = _int_or_none(merge.get("holdout_days"))
            raw_risk = merge.get("plug_link_at_risk")
            plug_link_at_risk = raw_risk if isinstance(raw_risk, bool) else None
            raw_multi = merge.get("multimodal")
            multimodal = raw_multi if isinstance(raw_multi, bool) else None
            # Phase 13 D-25: the same-holdout A/B pair when the refit carried it,
            # else the stored proposal_gate pair.
            ab = merge.get("ab")
            if isinstance(ab, Mapping):
                active_S = _finite_or_none(ab.get("current_S"))
                proposed_S = _finite_or_none(ab.get("new_S"))

    return {
        "source": source,
        "proposed_at": str(pending.get("proposed_at")),
        "proposed_at_ms": _iso_to_ms(pending.get("proposed_at")),
        "trained_at_ms": _iso_to_ms(pending.get("trained_at")),
        "active_S": active_S,
        "proposed_S": proposed_S,
        "basis": str(basis) if basis else None,
        "capture_ids_n": (
            len(capture_ids) if isinstance(capture_ids, (list, tuple)) else 0
        ),
        "added_first_ms": added_first_ms,
        "added_last_ms": added_last_ms,
        "n_already_counted": n_already_counted,
        "kept_x": kept_x,
        "kept_y": kept_y,
        "fit_cutoff_ms": fit_cutoff_ms,
        "holdout_days": holdout_days,
        "plug_link_at_risk": plug_link_at_risk,
        "multimodal": multimodal,
        "merged_names": merged_names,
        "n_added_runs": n_added_runs,
    }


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
    # D-01/D-07: the row carries the merge chip while a pending-merge marker
    # exists and no merge proposal is pending (once the proposal arrives the
    # action is the user's, so the UI-SPEC shows the update chip instead).
    pending = _pending_proposal(hub, uuid)
    merge_proposal_pending = (
        pending is not None and str(pending.get("source")) == "merge"
    )
    merge_pending = (
        devices.pending_merge(uuid) is not None and not merge_proposal_pending
    )
    return {
        "uuid": uuid,
        "name": _safe_name(raw_name),
        "kind": kind,
        "unvalidated": unvalidated,
        "via": via,
        "error_pct": error_pct,
        "split_pct": split_pct,
        "drift": bool(attrs.get("drift")),
        "update_available": bool(devices.update_available(uuid))
        and _pending_proposal(hub, uuid) is not None,
        "merge_pending": merge_pending,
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
    return candidate_display_name(cand, decision)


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


# The closed set of progress stage codes the panel shows (D-17).
_RUN_STAGES = ("prepare", "ask", "check", "save", "final")


def learning_state_view(hub: Any) -> dict[str, Any]:
    """The Training tab's live read model: memory only (D-05; T-20-34, T-20-08).

    ``running_job`` comes from the coordinator's memory, the month figures from the
    supervisor's non-mutating :meth:`LearningSupervisor._usage_snapshot` and the caps
    from :meth:`LearningSupervisor._build_caps`. The ``run`` block is built from the
    coordinator's ``run_progress`` (one of the five closed stage codes, D-17) and the
    run's own frozen ``_run_caps``; ``elapsed_s`` is computed at read time from a single
    clock read. Every value is a code, an int or null: no percentage, no time remaining,
    no endpoint URL, model name or API key can reach the payload. No executor job runs,
    no Store is read and nothing is written: the read path must never advance the stored
    month key or reset a capped status (review consensus 3). ``cancelling`` comes from
    ``_cancel_requested`` in memory (D-14): true while a user cancel is in flight,
    including while an armed cancel waits for its still-pending start (D-37).
    ``schedule`` carries the next scheduled run instant in the HA time zone, or
    ``{on: false, next_ms: null}`` when the schedule is off (TRAIN-07). ``validation``
    carries the in-memory last panel-validation failure code and timestamp, or null
    (TRAIN-08, D-34). ``running_job`` reads the coordinator value or, while a panel
    validation holds its slot lease, ``"validation"``.
    """
    learning = getattr(hub, "learning", None)
    validation = getattr(hub, "validation", None)
    run: dict[str, Any] | None = None
    cancelling = False
    schedule: dict[str, Any] = {"on": False, "next_ms": None}
    if learning is None:
        data: Mapping[str, Any] = {}
        month = {"in_tokens": 0, "out_tokens": 0, "in_cap": 0, "out_cap": 0}
    else:
        data = getattr(getattr(learning, "coordinator", None), "data", None) or {}
        usage = learning._usage_snapshot()
        caps = learning._build_caps()
        month = {
            "in_tokens": int(usage.month_input),
            "out_tokens": int(usage.month_output),
            "in_cap": int(caps.month_input),
            "out_cap": int(caps.month_output),
        }
        # Phase 20 (TRAIN-04, D-14, D-37): the memory-only cancel flag. True from the
        # moment a user cancel is requested until the run has ended, including while an
        # armed cancel waits for its still-pending start (cancelling true with
        # running_job null); false otherwise, also after a refused start cleared the armed
        # cancel. The flag only ever arises from a learning start or run, so the
        # running_job/_start_pending guard is the slot reader.
        cancelling = bool(getattr(learning, "_cancel_requested", False)) and (
            data.get("running_job") == "learning"
            or bool(getattr(learning, "_start_pending", False))
        )
        # One clock read per call feeds elapsed_s and the next-run value (TRAIN-07).
        now = dt_util.utcnow()
        now_ms = int(now.timestamp() * 1000)
        options = getattr(getattr(learning, "entry", None), "options", None) or {}
        schedule = {
            "on": options.get(CONF_SCHEDULE, DEFAULT_SCHEDULE) == "weekly",
            "next_ms": learning.next_run_ms(now),
        }
        run_progress = data.get("run_progress")
        if (
            data.get("running_job") == "learning"
            and isinstance(run_progress, Mapping)
            and run_progress.get("stage") in _RUN_STAGES
        ):
            started_ms = _int_or_none(run_progress.get("started_ms"))
            run_caps = getattr(learning, "_run_caps", None)
            tokens_run = data.get("tokens_run") or {}
            run = {
                "stage": str(run_progress["stage"]),
                "round": _int_or_none(run_progress.get("round")),
                "started_ms": started_ms,
                "elapsed_s": (
                    max(0, (now_ms - started_ms) // 1000)
                    if started_ms is not None
                    else 0
                ),
                "in_tokens": int(tokens_run.get("input", 0)),
                "out_tokens": int(tokens_run.get("output", 0)),
                "in_cap": int(run_caps.run_input) if run_caps is not None else None,
                "out_cap": int(run_caps.run_output) if run_caps is not None else None,
            }
    running_job = data.get("running_job")
    is_panel_validation = getattr(validation, "is_running", None)
    if running_job is None and callable(is_panel_validation) and is_panel_validation():
        running_job = "validation"
    last_failure = getattr(validation, "last_failure", None)
    return {
        "running_job": running_job,
        "cancelling": cancelling,
        "run": run,
        "month": month,
        "schedule": schedule,
        "validation": {
            "last_failure": (
                dict(last_failure) if isinstance(last_failure, Mapping) else None
            )
        },
    }


def learning_settings_view(hub: Any) -> dict[str, Any]:
    """The settings cards' slice of the Training tab's read model (SET-03, D-13).

    ``values`` carries **all fourteen** learning values (each stored value with its
    default filled, so a card pre-fills what the settings really are) as one
    flat mapping the cards slice by their own keys; ``limits`` is the server's own
    eight numeric ranges (``const.LEARNING_LIMITS``), so a card's hint can never
    disagree with the range the server enforces; and ``expect`` carries one
    stale-guard token per section (``options``, ``budget``, ``schedule``) so each
    card re-bases only its own slice. The keys are the stored option keys; none of
    them is a secret, so no endpoint URL, model id or API key is read here at all.

    A hub without an entry (not loaded) answers empty mappings rather than
    raising: the command's own ``not_loaded`` check is the one gate.
    """
    entry = getattr(hub, "entry", None)
    if entry is None:
        return {"values": {}, "limits": {}, "expect": {}}
    values: dict[str, Any] = {}
    expect: dict[str, str] = {}
    for section in settings.SECTION_NAMES:
        values.update(settings.section_values(entry, section))
        expect[section] = settings.section_token(entry, section)
    return {
        "values": values,
        "limits": {key: dict(limit) for key, limit in LEARNING_LIMITS.items()},
        "expect": expect,
    }


# A hostile or over-long endpoint-authored model name is cut before it is sent
# (T-22-23): the panel renders it as a text binding, and the server caps it.
LLM_MODEL_RETURNED_MAX = 256

# The exact key set of the LLM card's read model (SET-02, D-09). Declared once and
# asserted against the built mapping, so the answer can never grow a key by a dict
# spread of the config entry — the key itself above all.
LLM_SETTINGS_VIEW_KEYS: frozenset[str] = frozenset(
    {"base_url", "model", "llm_api_key_set", "probe", "job", "expect", "consent"}
)

# The exact key set of the consent block (SET-06, plan 22-08). Pinned like the read
# model: the block shows the saved endpoint and names setting, a computed estimate
# and nothing else.
CONSENT_VIEW_KEYS: frozenset[str] = frozenset(
    {"state", "endpoint", "location", "transport", "model", "names", "estimate"}
)

# The block's three states (UI-SPEC S73).
CONSENT_NO_ENDPOINT = "no_endpoint"
CONSENT_NEEDED = "needed"
CONSENT_GRANTED = "granted"


def _consent_estimate(
    hass: Any, endpoint: str, names_flag: bool
) -> dict[str, Any] | None:
    """The Repairs notice's size estimate, only for the same endpoint AND names.

    The block never starts a payload preparation (RESEARCH, Discretion resolved):
    it reuses the figures the open ``learning_consent`` issue already carries, and
    only when that issue describes the very same origin and names string and both
    figures are digit strings (``"unknown"`` when the prepare could not compute
    them). Otherwise the size row is absent.
    """
    issue = ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_LEARNING_CONSENT)
    if issue is None:
        return None
    data = issue.data if isinstance(issue.data, Mapping) else {}
    names_str = "included" if names_flag else "not included"
    if data.get("endpoint") != endpoint or data.get("names") != names_str:
        return None
    raw_bytes = data.get("bytes")
    raw_tokens = data.get("tokens")
    if not (isinstance(raw_bytes, str) and isinstance(raw_tokens, str)):
        return None
    if not (raw_bytes.isdigit() and raw_tokens.isdigit()):
        return None
    return {"bytes": int(raw_bytes), "tokens": int(raw_tokens)}


def consent_settings_view(hub: Any) -> dict[str, Any]:
    """The consent block of the LLM card's read model (SET-06, D-01, D-16).

    Echo-bound by construction: every fact is derived from the SAVED endpoint and
    the SAVED names option (never a draft), so the block an admin reads is exactly
    what a grant will send. ``state`` is ``no_endpoint`` when nothing is saved (or
    the stored URL is unparsable), ``granted`` when ``consent_valid`` holds for the
    saved origin and names flag, else ``needed``. A hub without an entry or without
    a supervisor answers the ``no_endpoint`` state rather than raising.
    """
    empty = {
        "state": CONSENT_NO_ENDPOINT,
        "endpoint": None,
        "location": None,
        "transport": None,
        "model": None,
        "names": None,
        "estimate": None,
    }
    entry = getattr(hub, "entry", None)
    supervisor = getattr(hub, "learning", None)
    hass = getattr(hub, "hass", None)
    if entry is None or supervisor is None or hass is None:
        return empty
    base_url = settings.data_value(entry, CONF_LLM_BASE_URL)
    if not base_url:
        return empty
    try:
        endpoint = format_origin(*endpoint_origin(str(base_url)))
    except (ValueError, TypeError):
        return empty
    names_flag = bool(settings.option(entry, CONF_SHARE_NAMES, False))
    granted = consent_valid(supervisor.consent.record, str(base_url), names_flag)
    location = endpoint_location(str(base_url))
    return {
        "state": CONSENT_GRANTED if granted else CONSENT_NEEDED,
        "endpoint": endpoint,
        "location": "local" if location.local else "remote",
        "transport": "https" if location.transport == "https" else "http",
        "model": str(settings.data_value(entry, CONF_LLM_MODEL, "") or ""),
        "names": names_flag,
        "estimate": _consent_estimate(hass, endpoint, names_flag),
    }


def llm_settings_view(hub: Any) -> dict[str, Any]:
    """The LLM endpoint card's read model (SET-01, D-13, D-15).

    A NEW dict from a fixed key list, so no config-entry key can leak past it:
    ``base_url``/``model`` (None when unset), ``llm_api_key_set`` (a boolean —
    never the key, its length or a hash), ``probe`` (an allow-list copy of the
    stored probe with the timestamp as epoch ms, the endpoint-authored
    ``model_returned`` cut to :data:`LLM_MODEL_RETURNED_MAX` and the mismatch
    flag), ``job`` (the manager's four non-secret fields), the ``llm`` section
    token and the ``consent`` block (SET-06, plan 22-08). A hub without an entry or
    without the manager answers empty/idle defaults rather than raising.
    """
    entry = getattr(hub, "entry", None)
    idle_job = {
        "status": "idle",
        "code": None,
        "started_ms": None,
        "finished_ms": None,
    }
    if entry is None:
        return {
            "base_url": None,
            "model": None,
            "llm_api_key_set": False,
            "probe": None,
            "job": idle_job,
            "expect": "",
            "consent": consent_settings_view(hub),
        }
    raw_probe = settings.data_value(entry, CONF_LLM_PROBE)
    probe: dict[str, Any] | None = None
    if isinstance(raw_probe, Mapping):
        returned = raw_probe.get("model_returned")
        probe = {
            "probed_at_ms": _iso_to_ms(raw_probe.get("probed_at")),
            "model_returned": (
                str(returned)[:LLM_MODEL_RETURNED_MAX]
                if isinstance(returned, str) and returned
                else None
            ),
            "model_mismatch": bool(raw_probe.get("model_mismatch")),
        }
    manager = getattr(hub, "settings", None)
    job = manager.job_state() if manager is not None else idle_job
    view = {
        "base_url": settings.data_value(entry, CONF_LLM_BASE_URL) or None,
        "model": settings.data_value(entry, CONF_LLM_MODEL) or None,
        "llm_api_key_set": bool(settings.data_value(entry, CONF_LLM_API_KEY, "")),
        "probe": probe,
        "job": job,
        "expect": settings.section_token(entry, settings.LLM_SECTION),
        "consent": consent_settings_view(hub),
    }
    # By construction (SET-02, D-09): the answer is exactly the declared allow-list.
    assert view.keys() == LLM_SETTINGS_VIEW_KEYS
    return view


def learning_history_view(hub: Any) -> list[dict[str, Any]]:
    """The finished runs, newest first (TRAIN-06; D-06, D-09).

    Each row is a new dict holding exactly the ten record keys, so no ``last_error``
    text, endpoint URL, model name or API key can reach the payload (T-20-03). The
    in-flight ``running`` record is excluded, so the read model never shows a run
    that has not ended.
    """
    store = getattr(hub, "run_history", None)
    if store is None:
        return []
    return [dict(record) for record in store.finished_runs()]


# ---------------------------------------------------------------------------
# The Phase power card's read model (Plan 22-09; SET-04, D-24, S77)
# ---------------------------------------------------------------------------

# The choice list cap (D-24, S77): the server sends at most this many power
# sensors plus a truncation flag, so a hostile-friendly-name list stays bounded
# (T-22-35). A sensor beyond the cap is still reachable through the card's own
# "Other sensor" input, so no power sensor is ever unreachable.
CHOICES_MAX = 300

# The exact key set of the Phase power card's read model (D-13, S77). Pinned like
# the LLM read model, so the answer cannot grow a key by a dict spread of the
# config entry.
PHASES_VIEW_KEYS: frozenset[str] = frozenset(
    {
        "l1",
        "l2",
        "l3",
        "invert",
        "choices",
        "truncated",
        "expect",
        "grid_device_sensors",
    }
)


def power_sensor_choices(hass: Any) -> tuple[list[dict[str, str]], bool]:
    """The bounded power-sensor choice list and its truncation flag (D-24, S77).

    Every ``sensor`` entity whose current state passes
    :func:`settings_actions.is_power_sensor` — the SAME test a typed entity id is
    validated with on save, so the list and the save can never disagree — as
    ``{id, label}``, the friendly name or the bare id. Sorted by the casefolded
    label then the id (a stable, locale-independent order) and cut to
    :data:`CHOICES_MAX`; the second value is True when rows were dropped. Friendly
    names are hostile input: they travel as plain strings and the panel renders
    them as text bindings only (T-22-35).
    """
    rows: list[dict[str, str]] = []
    for state in hass.states.async_all("sensor"):
        if not settings_actions.is_power_sensor(hass, state.entity_id):
            continue
        label = state.attributes.get(ATTR_FRIENDLY_NAME)
        rows.append(
            {
                "id": state.entity_id,
                "label": str(label) if label else state.entity_id,
            }
        )
    rows.sort(key=lambda row: (row["label"].casefold(), row["id"]))
    return rows[:CHOICES_MAX], len(rows) > CHOICES_MAX


def grid_device_sensors(hub: Any) -> list[dict[str, str]]:
    """The power sensors on the grid meter's HA device, for the card's hint (D-14).

    The source rule: walk the grid
    channels in order, and for each of their entities that sits on a device take the
    sensors of that device that are power sensors by their registered device class,
    are not PowerGuesser's own and are not the grid entity itself; the first device
    that has at least one such sensor answers. ``er.async_entries_for_device`` is
    called with its default, which leaves disabled entities out. Rows are
    ``{id, label}`` (the friendly name from the state, or the id) sorted by entity
    id, and an empty list stands for "none found". The hint only informs: it maps
    nothing and preselects nothing. Friendly names are hostile input and travel as
    plain strings (T-23-06).
    """
    hass = getattr(hub, "hass", None)
    model = getattr(hub, "model", None)
    if hass is None or model is None:
        return []
    registry = er.async_get(hass)
    for channel in model.gross_channels:
        if channel.role != Role.GRID:
            continue
        for entity_id in channel.entity_ids:
            registered = registry.async_get(entity_id)
            if not registered or not registered.device_id:
                continue
            found = sorted(
                other.entity_id
                for other in er.async_entries_for_device(registry, registered.device_id)
                if other.domain == "sensor"
                and (
                    other.device_class == "power"
                    or other.original_device_class == "power"
                )
                and other.platform != DOMAIN
                and other.entity_id != entity_id
            )
            if found:
                rows: list[dict[str, str]] = []
                for found_id in found:
                    state = hass.states.get(found_id)
                    label = state.attributes.get(ATTR_FRIENDLY_NAME) if state else None
                    rows.append(
                        {"id": found_id, "label": str(label) if label else found_id}
                    )
                return rows
    return []


def phases_settings_view(hub: Any) -> dict[str, Any]:
    """The Phase power card's read model (SET-04, D-10, D-13, D-24, S77).

    A NEW dict from a fixed key list: the three saved phase ids (None when
    unmapped), the saved invert flag, the server-built choice list and its
    truncation flag, the read-only ``grid_device_sensors`` hint rows (D-14, not a
    setting) and the ``phases`` section token the card sends back with its
    save (hashed over the raw ids, so a rename rewrite moves it — D-14). A hub
    without an entry answers nulls and an empty token rather than raising; a hub
    without a state machine answers an empty choice list.
    """
    hass = getattr(hub, "hass", None)
    entry = getattr(hub, "entry", None)
    choices: list[dict[str, str]] = []
    truncated = False
    if hass is not None:
        choices, truncated = power_sensor_choices(hass)
    grid_sensors = grid_device_sensors(hub)
    if entry is None:
        return {
            "l1": None,
            "l2": None,
            "l3": None,
            "invert": False,
            "choices": choices,
            "truncated": truncated,
            "expect": "",
            "grid_device_sensors": grid_sensors,
        }
    view = {
        "l1": settings.option(entry, CONF_PHASE_L1) or None,
        "l2": settings.option(entry, CONF_PHASE_L2) or None,
        "l3": settings.option(entry, CONF_PHASE_L3) or None,
        "invert": bool(settings.option(entry, CONF_INVERT_PHASES, False)),
        "choices": choices,
        "truncated": truncated,
        "expect": settings.section_token(entry, settings.PHASE_SECTION),
        "grid_device_sensors": grid_sensors,
    }
    assert view.keys() == PHASES_VIEW_KEYS
    return view


# ---------------------------------------------------------------------------
# The Plug sessions card's read model (Plan 22-10; SET-05, D-23, D-24, S78)
# ---------------------------------------------------------------------------

# The earlier-sessions cut (S78): the server sends at most this many history rows
# plus a truncation flag, so a long session list stays bounded. Running sessions
# are never cut (a session ends by hand or at its planned end).
SESSIONS_HISTORY_SENT = 20

# The exact key set of the Plug sessions card's read model (S78). Pinned like the
# LLM and Phase cards, so the answer cannot grow a key by a dict spread.
SESSIONS_VIEW_KEYS: frozenset[str] = frozenset(
    {"active", "history", "history_truncated", "targets", "plugs", "plugs_truncated"}
)


def _session_plug_label(hass: Any, plug: str) -> str | None:
    """A session plug's friendly name, or its bare id (S78 row line 2)."""
    if not plug:
        return None
    if hass is not None:
        state = hass.states.get(plug)
        if state is not None:
            label = state.attributes.get(ATTR_FRIENDLY_NAME)
            if label:
                return _plain_name(label)
    return _plain_name(plug)


def _session_target_label(hub: Any, resolved: tuple[str, str]) -> str | None:
    """The display label of a resolved session target (D-09, D-10).

    The label rule: a visible
    candidate's or a confirmed device's ``candidate_label``; a candidate no longer
    visible reads its decision record's name/label, else the id; a device reads its
    stored name, else the id. Never rewrites the record: the label is derived at
    read time (SC3).
    """
    kind, ident = resolved
    learning = getattr(hub, "learning", None)
    if kind == "candidate":
        if learning is not None:
            cand = next(
                (
                    c
                    for c in learning.visible_candidates()
                    if c.get("signature_id") == ident
                ),
                None,
            )
            if cand is not None:
                return _plain_name(learning.candidate_label(cand))
            review = getattr(learning, "review", None)
            decisions = getattr(review, "decisions", None)
            dec = decisions.get(ident) if isinstance(decisions, Mapping) else None
            dec = dec if isinstance(dec, Mapping) else {}
            name = dec.get("name") or dec.get("label")
            return _plain_name(name) if name else _plain_name(ident)
        return _plain_name(ident)
    devices = getattr(hub, "devices", None)
    if learning is not None and devices is not None:
        entry = next(
            (e for e in devices.confirmed_entries() if e.get("device_uuid") == ident),
            None,
        )
        if entry is not None:
            return _plain_name(learning.candidate_label(entry))
    rec = devices.record(ident) if devices is not None else None
    if isinstance(rec, Mapping):
        return _plain_name(rec.get("name") or ident)
    return _plain_name(ident)


def _session_targets_view(hub: Any) -> list[dict[str, Any]]:
    """The target choice list: candidates then devices, sorted by label then value (S78).

    Each row is ``{value, label, kind}``: ``value`` is the ``candidate_<sig>`` /
    ``device_<uuid>`` the start command resolves, ``label`` the display name
    (through ``_plain_name``) and ``kind`` ``candidate`` | ``device``, so the card
    groups them into the two ``optgroup``s. The list is the server's own order:
    casefolded label then value (a stable, locale-independent sort).
    """
    rows: list[dict[str, Any]] = []
    learning = getattr(hub, "learning", None)
    if learning is not None:
        for cand in learning.visible_candidates():
            sig_id = str(cand.get("signature_id") or "")
            if not sig_id:
                continue
            rows.append(
                {
                    "value": f"candidate_{sig_id}",
                    "label": _plain_name(learning.candidate_label(cand)),
                    "kind": "candidate",
                }
            )
    devices = getattr(hub, "devices", None)
    if devices is not None and learning is not None:
        for entry in devices.confirmed_entries():
            device_uuid = str(entry.get("device_uuid") or "")
            if not device_uuid:
                continue
            rows.append(
                {
                    "value": f"device_{device_uuid}",
                    "label": _plain_name(learning.candidate_label(entry)),
                    "kind": "device",
                }
            )
    rows.sort(key=lambda row: ((row["label"] or "").casefold(), row["value"]))
    return rows


def sessions_view(hub: Any) -> dict[str, Any]:
    """The Plug sessions card's read model (SET-05, D-23, D-24, S78).

    A NEW dict from a fixed key list: ``active`` are the running rows
    (``id, plug, plug_label, target_label, started_ms, planned_end_ms``),
    ``history`` the earlier rows
    (``id, plug_label, target_label, started_ms, ended_ms, end_reason``) — every
    session not active, newest first by start then session id, cut to
    :data:`SESSIONS_HISTORY_SENT` with ``history_truncated`` — ``targets`` the
    candidate/device choice rows sorted by label then value, and ``plugs`` the
    capped power-sensor list of plan 22-09 with ``plugs_truncated`` (D-24). No
    expect token: sessions are actions guarded by the review lock and their typed
    refusals (D-23).

    A session whose target no longer resolves reads a null ``target_label`` (the
    card prints ``settings.sessions.target_gone``); a stored session whose planned
    end has passed but whose end callback has not yet run is absent from
    ``active_sessions(now)`` and appears in history with a null ``ended_ms``
    (rendered ``common.na``), never crashing the read (review L241@8bd6713e). A hub
    without a state machine answers an empty plug list; a hub without a review store
    answers empty lists.
    """
    hass = getattr(hub, "hass", None)
    plugs: list[dict[str, str]] = []
    plugs_truncated = False
    if hass is not None:
        plugs, plugs_truncated = power_sensor_choices(hass)
    targets = _session_targets_view(hub)
    review = getattr(getattr(hub, "learning", None), "review", None)
    if review is None:
        view = {
            "active": [],
            "history": [],
            "history_truncated": False,
            "targets": targets,
            "plugs": plugs,
            "plugs_truncated": plugs_truncated,
        }
        assert view.keys() == SESSIONS_VIEW_KEYS
        return view

    now = dt_util.utcnow()
    active_sessions = review.active_sessions(now)
    active_ids = {s.get("session_id") for s in active_sessions}
    decisions = getattr(review, "decisions", {})
    devices = getattr(hub, "devices", None)
    device_lookup = getattr(devices, "record", None) if devices is not None else None

    def _label(session: Mapping[str, Any]) -> str | None:
        if not callable(device_lookup):
            return None
        resolved = resolve_session_target(session, decisions, device_lookup)
        return None if resolved is None else _session_target_label(hub, resolved)

    def _start_key(session: Mapping[str, Any]) -> tuple[str, str]:
        return (str(session.get("start_ts") or ""), str(session.get("session_id") or ""))

    active_rows = [
        {
            "id": str(session.get("session_id") or ""),
            "plug": str(session.get("plug_entity_id") or ""),
            "plug_label": _session_plug_label(
                hass, str(session.get("plug_entity_id") or "")
            ),
            "target_label": _label(session),
            "started_ms": _iso_to_ms(session.get("start_ts")),
            "planned_end_ms": _iso_to_ms(session.get("planned_end_ts")),
        }
        for session in sorted(active_sessions, key=_start_key, reverse=True)
    ]
    history = [s for s in review.sessions if s.get("session_id") not in active_ids]
    history.sort(key=_start_key, reverse=True)
    history_truncated = len(history) > SESSIONS_HISTORY_SENT
    history_rows = [
        {
            "id": str(session.get("session_id") or ""),
            "plug_label": _session_plug_label(
                hass, str(session.get("plug_entity_id") or "")
            ),
            "target_label": _label(session),
            "started_ms": _iso_to_ms(session.get("start_ts")),
            "ended_ms": _iso_to_ms(session.get("end_ts")),
            "end_reason": (
                str(session["end_reason"]) if session.get("end_reason") else None
            ),
        }
        for session in history[:SESSIONS_HISTORY_SENT]
    ]
    view = {
        "active": active_rows,
        "history": history_rows,
        "history_truncated": history_truncated,
        "targets": targets,
        "plugs": plugs,
        "plugs_truncated": plugs_truncated,
    }
    assert view.keys() == SESSIONS_VIEW_KEYS
    return view
