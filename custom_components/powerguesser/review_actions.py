"""Shared review backend for the PowerGuesser options flow (D-09, D-14).

Plan 07-01 lands the read-only view builder here: the pure formatter that
turns a candidate's stored ``evidence`` dict into the markdown block the
options-flow Review shows. Plan 07-05 adds the confirm / rename / dismiss /
merge actions (the behaviour-preserving extraction of D-14) to this same
module, which is the single backend the later websocket panel will share.

The view builder is pure: no I/O, no recompute, no job start. Review is
read-only (D-12), and the block carries only numbers, dates and fixed words,
so it is NOT passed through ``_escape_markdown`` (that would mangle the ``-``
bullets, the ``**`` bold markers, the dates and ``+2150 W``).

The actions mutate the review state through the supervisor and the device
manager exactly as the options-flow steps did before the move: every action
keeps the 0.2.0 lookup-then-act order and raises the same errors (typed as
``InvalidName`` / ``InvalidSource`` / the re-exported ``CandidateGone``) the
flow maps back to ``name_invalid`` / ``candidate_gone``.

D-10 stale-candidate guard: every learning run or rescore that re-fits a
candidate (a fingerprint change) or rewrites one of its shares beyond the
3-decimal rounding or one of its run counts, and every validation that flips a
preview to validated, invalidates that candidate's :func:`candidate_token`, so an
open panel's next action on it is refused as stale and the user must reload. That
is the intended "changed, reload" (SC2). The unrounded validation share a rescore
stores is compared only after rounding to three decimals, so float noise below
the 0.1 % the panel prints raises no conflict while any visible share change does.

The guard reads ``visible_candidates()`` once per guarded action, under the
per-hub review lock, and never caches the list across actions: a stale list would
defeat the check. Every public mutation runs under one lazily created per-hub
:class:`asyncio.Lock`, so two concurrent mutations never interleave.
"""

from collections.abc import Mapping, Sequence
import asyncio
import copy
import hashlib
import json
import logging
from typing import Any

from homeassistant.util import dt as dt_util

from .const import CONF_SHARE_WINDOW, EVIDENCE_MAX_FAILURES, SUBENTRY_TYPE_DEVICE
from .devices import override_category
from .engine.capture.constants import CONFIRM_MIN_RUNS
from .engine.learning.artefact import fingerprint_of
from .engine.learning.evidence import (
    EVIDENCE_VERSION,
    MIN_RHYTHM_RUNS,
    TOD_MIN_CONCENTRATION,
    subtract_runs,
)
from .engine.learning.prompts import CATEGORIES
from .engine.learning.tombstones import (
    d07_tolerance_ms,
    match_occurrences,
    same_run,
)
from .engine.validation.constants import MIN_EVENTS_PASS
from .learning import CandidateGone
from .review_store import normalise_name, resolve_session_target

_LOGGER = logging.getLogger(__name__)

# How many occurrences the Review block lists before the "…and N more" line.
SHOWN_OCCURRENCES = 5

# D-12, verbatim: shown while the evidence stage is queued/running or a
# candidate has no evidence yet, and after the failure cap is hit.
EVIDENCE_PENDING_TEXT = (
    "Evidence is being computed in the background. Reopen Review in a few minutes."
)
EVIDENCE_FAILED_TEXT = "Evidence unavailable, will retry at the next learning run"

# The ``source`` values the worker stamps on *stored* evidence (engine/learning/
# worker.py: ``run`` for a fresh learning run, ``rescore`` for a post-preview
# rescore, ``refresh`` for the evidence refresh stage). Any other source —
# notably ``capture`` for a read-time capture preview — is never in the Store and
# so never carries the ``tombstones_rev`` stamp the ``recomputing`` flag compares.
_STORED_EVIDENCE_SOURCES = frozenset({"run", "rescore", "refresh"})


class InvalidName(ValueError):
    """A display name rejected by ``review_store.normalise_name``."""


class InvalidSource(Exception):
    """A merge source value that resolves to no known candidate or device."""


# The length, in hex characters, of a candidate token (D-10). The single source
# of the length: the panel schema (Phase 10) bounds its ``expect`` field with it.
TOKEN_LEN = 16


class StaleCandidate(Exception):
    """The candidate changed since the caller read it (D-10).

    Raised by a guarded action when the token the caller sent no longer matches
    the candidate's current :func:`candidate_token`: a learning run or rescore
    re-fit it, or rewrote one of its shares or run counts, or the validation
    flipped the preview to validated. The caller reloads and retries.
    """


class MergeUnsupported(Exception):
    """A merge target or source kind that a union refit cannot serve (D-40, Plan 14-01).

    Raised by :func:`async_merge_device` when the target device is a program
    device, or a candidate source is a program candidate: a union refit has no
    meaning for a stage template. The panel maps it to ``program_unsupported``;
    the options flow maps it to the ``merge_unsupported`` form error.
    """


# D-15 verbatim: the refusal shown when a newer version sits on top of the merge.
MERGE_UNDO_BLOCKED_TEXT = (
    "Newer versions exist; roll back those first, then undo the merge."
)


class MergeUndoBlocked(Exception):
    """A newer version is active on top of an un-rolled merge version (D-15, Plan 14-04).

    Raised by :func:`async_undo_merge` when ``devices.merge_undo_state`` reports
    ``blocked_newer``: the merge cannot be undone until the newer versions are
    rolled back. The panel maps it to ``merge_undo_blocked``; the options flow
    maps it to the ``merge_undo_blocked`` form error, both with
    :data:`MERGE_UNDO_BLOCKED_TEXT`.
    """

    def __init__(self, message: str = MERGE_UNDO_BLOCKED_TEXT) -> None:
        super().__init__(message)


class ProposalStale(Exception):
    """The pending device proposal changed, was handled or is gone (PROP-01, D-03).

    Raised by :func:`async_accept_proposal` / :func:`async_discard_proposal`
    when the ``expect`` the caller showed no longer equals the device's stored
    ``pending_proposal.proposed_at`` (a newer proposal replaced it, it was
    already accepted or discarded, or it is gone). The caller reloads and
    retries; nothing is applied.
    """


class OccurrenceGone(Exception):
    """The requested run is not in the target's current filtered occurrences (DISM-01, T-13-09).

    Raised by :func:`async_dismiss_occurrence` when the target does not resolve
    (a missing or non-confirmed device, a candidate no longer visible) or when
    the requested ``start_ms`` is not one of the target's current occurrences.
    Nothing is written: the run's values come from the server's own data, never
    from the client. The panel maps it to ``conflict``.
    """


class PlugConfirmRequired(Exception):
    """A plug-labelled run needs ``confirm_plug_run`` before it can be dismissed (DISM-05, D-22).

    Raised by :func:`async_dismiss_occurrence` before any write when the run
    overlaps a plug-labelled capture of any target. The backend enforces the
    confirmation, so a direct websocket call cannot skip the panel dialog; the
    panel maps it to ``plug_confirm_required``.
    """


def format_energy_wh(wh: float | None) -> str:
    """Format energy as whole Wh, or kWh with two decimals from 1000 Wh up."""
    if wh is None:
        return "n/a"
    rounded = round(float(wh))
    if rounded >= 1000:
        return f"{rounded / 1000:.2f} kWh"
    return f"{rounded} Wh"


def format_duration(dur_s: float | None) -> str:
    """Format a duration in whole minutes; "<1 min" below a minute."""
    if dur_s is None:
        return "n/a"
    if dur_s < 60:
        return "<1 min"
    minutes = round(float(dur_s) / 60.0)
    if minutes < 60:
        return f"{minutes} min"
    hours, mins = divmod(minutes, 60)
    return f"{hours} h {mins} min"


def _local_date(ms: int | None) -> str:
    """A UTC-millisecond timestamp as a local YYYY-MM-DD date, or n/a."""
    if ms is None:
        return "n/a"
    return dt_util.as_local(dt_util.utc_from_timestamp(ms / 1000)).strftime("%Y-%m-%d")


def _format_occurrence(occurrence: Mapping[str, Any]) -> str:
    """One bullet: local weekday/date/time, duration, step W and energy.

    EVID-05: a user-captured occurrence ends with a fixed-word `` (captured)``
    suffix; an appended captured run the detector did not claim ends with
    `` (captured, not matched by the detector)``. Only fixed words are added, so
    the block stays outside ``_escape_markdown``.
    """
    start_ms = occurrence.get("start_ms")
    when = (
        dt_util.as_local(dt_util.utc_from_timestamp(start_ms / 1000)).strftime(
            "%a %Y-%m-%d %H:%M"
        )
        if start_ms is not None
        else "n/a"
    )
    step_w = occurrence.get("step_w")
    # A missing step reads a bare "n/a" (like duration/energy/profile), never
    # the odd "step +n/a W" (MR !17 note 4918).
    step = "n/a" if step_w is None else f"+{round(float(step_w))} W"
    suffix = ""
    if occurrence.get("captured"):
        suffix = (
            " (captured, not matched by the detector)"
            if occurrence.get("detected") is False
            else " (captured)"
        )
    return (
        f"- {when}, {format_duration(occurrence.get('dur_s'))}, "
        f"step {step}, {format_energy_wh(occurrence.get('energy_wh'))}{suffix}"
    )


_WEEKDAY_ABBR = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def evidence_state(evidence: Any, failures: int) -> str:
    """The D-12 review state for an evidence value: ready / pending / failed.

    Takes the evidence value rather than the candidate, so the device path
    reuses the same rule. ``ready`` needs a current-version dict; otherwise the
    failure count against ``EVIDENCE_MAX_FAILURES`` decides pending vs failed.
    """
    if isinstance(evidence, Mapping) and evidence.get("v") == EVIDENCE_VERSION:
        return "ready"
    if int(failures or 0) >= EVIDENCE_MAX_FAILURES:
        return "failed"
    return "pending"


def format_gap(seconds: float | None) -> str:
    """A typical gap as minutes, hours or days+hours; ``n/a`` for an unknown."""
    if seconds is None:
        return "n/a"
    minutes = round(float(seconds) / 60.0)
    if minutes < 60:
        return f"{minutes} min"
    hours = round(float(seconds) / 3600.0)
    if hours < 48:
        return f"{hours} h"
    days, rem_hours = divmod(hours, 24)
    return f"{days} d {rem_hours} h"


def _clock_time(minute_of_day: Any) -> str:
    """A minute-of-day as HH:MM."""
    minute = int(minute_of_day or 0) % 1440
    return f"{minute // 60:02d}:{minute % 60:02d}"


def pick_weekdays(dow_counts: Sequence[Any]) -> list[int]:
    """The dominant weekday indices (0 = Monday) of a dow-count row.

    The one rule the options flow and the panel share (owner decision
    2026-11-28; REQUIREMENTS Out of Scope: review logic in the panel's
    frontend): a weekday counts as dominant when it has at least one run and at
    least 1.5 times the mean count, at most the three highest, ties broken in
    weekday order. A flat or empty week yields an empty list. Pure: the panel
    renders the indices, never a threshold.
    """
    counts = [int(count or 0) for count in dow_counts]
    if not counts:
        return []
    threshold = 1.5 * (sum(counts) / len(counts))
    picked = [i for i, count in enumerate(counts) if count > 0 and count >= threshold]
    # Count order, ties in weekday order; at most three names.
    picked.sort(key=lambda i: (-counts[i], i))
    return picked[:3]


def _weekday_phrase(dow_counts: Sequence[Any]) -> str:
    """``most often`` plus up to three dominant weekday abbreviations, or a flat week."""
    picked = pick_weekdays(dow_counts)
    if not picked:
        return "spread over the week"
    return "most often " + ", ".join(_WEEKDAY_ABBR[i] for i in picked)


def tod_window(tod: Any) -> tuple[int, int] | None:
    """The ``(lo_min, hi_min)`` time-of-day window, or None without a fixed time.

    Below ``TOD_MIN_CONCENTRATION`` the circle has no fixed centre, so there is
    no window (the renderer says "no fixed time of day"). Minutes are returned
    modulo 1440, so a wrapping window (lo > hi) survives for the caller to
    format. Shared by the options flow and the panel (owner decision
    2026-11-28); the raw concentration never leaves the backend.
    """
    if not isinstance(tod, Mapping):
        return None
    if float(tod.get("concentration") or 0.0) < TOD_MIN_CONCENTRATION:
        return None
    return int(tod.get("lo_min") or 0) % 1440, int(tod.get("hi_min") or 0) % 1440


def rhythm_view(rhythm: Any) -> dict[str, Any] | None:
    """The panel's rhythm selection: five keys, or None below MIN_RHYTHM_RUNS.

    The engine already decided the rhythm null-ness (``None`` below
    ``MIN_RHYTHM_RUNS``); this only re-shapes the stored dict for the panel, so
    no frontend code re-applies a run-count, weekday or concentration rule
    (REQUIREMENTS Out of Scope). ``pick_weekdays`` selects at most three weekday
    indices in display order (empty for a flat week); the time of day is the
    ``tod_window`` range as ``{"from_min", "to_min"}`` or None. The three figures
    pass through unchanged (None stays None).
    """
    if not isinstance(rhythm, Mapping):
        return None
    window = tod_window(rhythm.get("tod"))
    return {
        "runs_per_day": rhythm.get("runs_per_day"),
        "runs_per_week": rhythm.get("runs_per_week"),
        "tod": {"from_min": window[0], "to_min": window[1]} if window else None,
        "weekdays": pick_weekdays(rhythm.get("dow_counts") or []),
        "gap_median_s": rhythm.get("gap_median_s"),
    }


def _rhythm_line(
    rhythm: Any, n_runs: int, observed_days: int
) -> str:
    """The EVID-02 rhythm line, or the D-02 short form below MIN_RHYTHM_RUNS."""
    if not isinstance(rhythm, Mapping):
        return f"Rhythm: too few runs yet ({n_runs} of {MIN_RHYTHM_RUNS} needed)"
    runs_per_day = float(rhythm.get("runs_per_day") or 0.0)
    runs_per_week = float(rhythm.get("runs_per_week") or 0.0)
    window = tod_window(rhythm.get("tod"))
    if window is not None:
        time_of_day = f"mostly {_clock_time(window[0])}-{_clock_time(window[1])}"
    else:
        time_of_day = "no fixed time of day"
    weekdays = _weekday_phrase(rhythm.get("dow_counts") or [])
    gap = format_gap(rhythm.get("gap_median_s"))
    return (
        f"Rhythm: about {runs_per_day:.1f} runs per day ({runs_per_week:.1f} per week), "
        f"{time_of_day}, {weekdays}, typical gap {gap} "
        f"(from {n_runs} runs over {observed_days} observed days)"
    )


def _profile_line(profile: Any) -> str:
    """The EVID-03 profile line; every missing value prints ``n/a``, never 0 (D-04)."""
    data: Mapping[str, Any] = profile if isinstance(profile, Mapping) else {}
    step = data.get("step_w")
    duration = data.get("dur_s")
    step_p50 = step.get("p50") if isinstance(step, Mapping) else None
    dur_p50 = duration.get("p50") if isinstance(duration, Mapping) else None
    wh_per_run = data.get("wh_per_run")
    wh_per_day = data.get("wh_per_day")
    phase = data.get("phase")
    step_text = f"~{round(float(step_p50))} W" if step_p50 is not None else "n/a"
    dur_text = f"~{format_duration(dur_p50)}" if dur_p50 is not None else "n/a"
    run_text = f"~{format_energy_wh(wh_per_run)}" if wh_per_run is not None else "n/a"
    day_text = f"~{format_energy_wh(wh_per_day)}" if wh_per_day is not None else "n/a"
    phase_text = f"L{str(phase)[-1].upper()}" if phase else "n/a"
    return (
        f"Profile: step {step_text}, {dur_text}, {run_text} per run, "
        f"{day_text} per day, phase {phase_text}"
    )


def _hints_line(hints: Any, n_runs: int, observed_days: int) -> str:
    """The D-05 heuristic label and the phrases for the engine's hint codes."""
    phrases: list[str] = []
    for code in hints or []:
        if code == "few_runs":
            phrases.append(f"few runs ({n_runs})")
        elif code == "wide_step_spread":
            phrases.append("step size varies widely")
        elif code == "short_coverage":
            phrases.append(f"short coverage ({observed_days} observed days)")
        else:
            phrases.append(str(code))
    if not phrases:
        return "Hints (heuristic): none triggered"
    return "Hints (heuristic): " + "; ".join(phrases)


def evidence_text(evidence: Any, state: str) -> str:
    """Render the evidence block for the Review menu description.

    ``state`` is ``"ready"`` (a stored evidence dict), ``"pending"`` (missing,
    queued or running), ``"failed"`` (the failure cap was hit) or ``"none"`` (a
    device with no active artefact). Each section of the ready block (header,
    summary, recent runs, Rhythm, Profile, Hints) is its own markdown paragraph,
    separated from the next by exactly one blank line, because CommonMark joins
    two adjacent non-blank lines into one paragraph: the layout must not depend
    on how the frontend renders a single newline. The only adjacent non-blank
    lines allowed are the ``- `` recent-run bullets.
    """
    if state == "pending":
        return EVIDENCE_PENDING_TEXT
    if state == "failed":
        return EVIDENCE_FAILED_TEXT
    if state == "none":
        # A device with no active artefact (nothing to replay, D-07a): every
        # value n/a, never 0, never the pending text.
        return "\n".join(
            [
                "**Evidence** (heuristics, not accuracy)",
                "",
                "Runs: n/a",
                "",
                "Recent runs: n/a",
                "",
                "Rhythm: n/a",
                "",
                "Profile: step n/a, n/a, n/a per run, n/a per day, phase n/a",
                "",
                "Hints (heuristic): n/a",
            ]
        )
    if not isinstance(evidence, Mapping):
        return EVIDENCE_PENDING_TEXT

    n_runs = int(evidence.get("n_runs") or 0)
    window = evidence.get("window") or {}
    observed = int(window.get("observed_days") or 0)
    n_days = int(window.get("n_days") or 0)
    tz_name = str(dt_util.get_default_time_zone())

    lines = ["**Evidence** (heuristics, not accuracy)", ""]
    n_captured = int(evidence.get("n_captured") or 0)
    captured_part = f", {n_captured} captured" if n_captured > 0 else ""
    if n_runs > 0:
        lines.append(
            f"{n_runs} runs{captured_part}, first {_local_date(evidence.get('first_ms'))}, "
            f"last {_local_date(evidence.get('last_ms'))}, "
            f"{observed} of {n_days} days observed, times in {tz_name}"
        )
    else:
        lines.append(
            f"0 runs{captured_part} in {observed} of {n_days} days observed, "
            f"times in {tz_name}"
        )
    lines.append("")

    occurrences = list(evidence.get("occurrences") or [])
    # The stored occurrences list is capped (MAX_OCCURRENCES), so the tail count
    # is the true total: detected runs plus captures that matched no detected run
    # (a captured occurrence whose rise matched a run is already counted in
    # n_runs). Key the empty branch on the overlaid data instead of n_runs: a
    # capture-only group (zero detected runs, read-time overlay appending the
    # captures) must list them, not render "Recent runs: none" (EVID-05).
    n_total = n_runs + int(evidence.get("n_captured_unmatched") or 0)
    if not occurrences:
        lines.append("Recent runs: none")
    else:
        lines.append("Recent runs, newest first:")
        lines.append("")
        for occurrence in occurrences[:SHOWN_OCCURRENCES]:
            lines.append(_format_occurrence(occurrence))
        # EVID-05: the tail count covers every occurrence (detected runs and
        # appended captured-only runs together) beyond the shown five.
        if n_total > SHOWN_OCCURRENCES:
            lines.append(f"- …and {n_total - SHOWN_OCCURRENCES} more")

    # One blank line between each remaining section, so Rhythm, Profile and
    # Hints each render on their own line whatever the frontend does with a
    # single newline (Plan 07-01 layout rule).
    lines.append("")
    lines.append(_rhythm_line(evidence.get("rhythm"), n_runs, observed))
    lines.append("")
    lines.append(_profile_line(evidence.get("profile")))
    lines.append("")
    lines.append(_hints_line(evidence.get("hints"), n_runs, observed))

    return "\n".join(lines)


def _resolve_unconfirmed_uuid(hub: Any, cand: Mapping[str, Any]) -> str | None:
    """The device uuid an unconfirmed-device review row was built from (D-07a).

    ``devices.unconfirmed_candidates()`` builds each row from its record's
    active artefact, so the row's ``states`` name the record it came from:
    prefer the evidence source whose artefact states equal the row's states,
    then the lowest uuid (``evidence_sources()`` is sorted by uuid). This is
    deterministic; an arbitrary first match would show the wrong device's
    evidence when two records share a signature.
    """
    sig_id = str(cand.get("signature_id") or "")
    row_states = cand.get("states")
    matches = [
        source
        for source in hub.devices.evidence_sources()
        if str(source.get("status")) == "unconfirmed"
        and str(source.get("signature_id") or "") == sig_id
    ]
    if not matches:
        return None
    for source in matches:
        artefact = source.get("artefact") or {}
        if artefact.get("states") == row_states:
            return str(source.get("uuid"))
    return str(matches[0].get("uuid"))


def overlay_captured(
    evidence: Mapping[str, Any], captured_runs: Sequence[Mapping[str, Any]], step_ms: int
) -> dict[str, Any]:
    """Overlay user-captured runs on a stored evidence dict (EVID-05, A9).

    Read-time and pure: a deep copy is returned, so the stored evidence is never
    mutated. A detected occurrence whose ``start_ms`` is within ``step_ms`` of a
    captured ``rise_ms`` (inclusive) gains ``captured: True``; several captures
    of one occurrence mark it once. A captured run matched by no occurrence is
    appended as ``{start_ms, dur_s, step_w, energy_wh, captured: True,
    detected: False}``; unmatched captures whose rises lie within ``step_ms`` of
    an already-appended one are dropped, processing them in the fixed order
    ``(verdict != "clean", rise_ms, capture_id)`` so the clean capture wins
    whatever the Store record order. The listed occurrences are re-sorted
    newest first and ``n_captured``/``n_captured_unmatched`` are set. With an
    empty ``captured_runs`` the evidence is returned unchanged (no new keys).
    """
    if not captured_runs:
        return evidence
    out = copy.deepcopy(dict(evidence))
    occurrences = [dict(occ) for occ in (out.get("occurrences") or [])]
    step = int(step_ms)

    unmatched: list[Mapping[str, Any]] = []
    for run in captured_runs:
        rise = run.get("rise_ms")
        matched = False
        if rise is not None:
            rise_int = int(rise)
            for occurrence in occurrences:
                start = occurrence.get("start_ms")
                if start is not None and abs(int(start) - rise_int) <= step:
                    occurrence["captured"] = True
                    matched = True
                    break
        if not matched:
            unmatched.append(run)

    unmatched.sort(
        key=lambda run: (
            run.get("verdict") != "clean",
            int(run.get("rise_ms") or 0),
            str(run.get("capture_id") or ""),
        )
    )
    appended: list[dict[str, Any]] = []
    for run in unmatched:
        rise_int = int(run.get("rise_ms") or 0)
        if any(abs(rise_int - int(a["start_ms"])) <= step for a in appended):
            continue
        appended.append(
            {
                "start_ms": rise_int,
                "dur_s": run.get("dur_s"),
                "step_w": run.get("step_w"),
                "energy_wh": run.get("energy_wh"),
                "captured": True,
                "detected": False,
            }
        )

    occurrences.extend(appended)
    occurrences.sort(key=lambda occ: occ.get("start_ms") or 0, reverse=True)
    out["occurrences"] = occurrences
    out["n_captured"] = sum(1 for occ in occurrences if occ.get("captured"))
    out["n_captured_unmatched"] = len(appended)
    return out


def _capture_step_ms(captured_runs: Sequence[Mapping[str, Any]]) -> int:
    """The overlay step for a run list: the first run's grid as milliseconds."""
    for run in captured_runs:
        grid_s = run.get("grid_s")
        if grid_s:
            return int(round(float(grid_s) * 1000))
    return 30_000


def dismissal_records(hub: Any) -> list[dict[str, Any]]:
    """Every stored dismissal tombstone, or an empty list without a Store.

    ``getattr`` so a hub built by an older test (no ``dismissals`` attribute)
    reads exactly as it did before this plan: no tombstones, nothing filtered.
    Public so a list request can read the store once and pass it to every row
    (review round 4, #2).
    """
    store = getattr(hub, "dismissals", None)
    if store is None:
        return []
    return store.records()


def _with_recomputing(hub: Any, evidence: Any) -> Any:
    """Attach the Plan 07 ``recomputing`` flag to a stored evidence Mapping (D-18a).

    True when the stored entry's ``tombstones_rev`` differs from the Store's
    current revision (an absent stamp counts as ""), so the panel can tell the
    user the background figures are catching up. A non-Mapping evidence value
    (None: pending or failed) is returned unchanged, with no key; the panel reads
    an absent key as false. A shallow copy is returned, so the stored entry is
    never mutated (the read model stays read-only, D-12).

    Only evidence the server *stores* carries a ``tombstones_rev`` stamp to
    compare: the worker writes ``source`` in {``run``, ``rescore``, ``refresh``}.
    Read-time evidence (a capture preview, ``source`` ``capture``, or evidence
    without a stored source) is never in the Store and never has stored figures
    to refresh, so it is returned unchanged and the panel never shows the
    spurious "being refreshed" line (WR-02).
    """
    if not isinstance(evidence, Mapping):
        return evidence
    if evidence.get("source") not in _STORED_EVIDENCE_SOURCES:
        return evidence
    store = getattr(hub, "dismissals", None)
    rev = store.revision() if store is not None else ""
    out = dict(evidence)
    out["recomputing"] = str(evidence.get("tombstones_rev") or "") != rev
    return out


def _tombstone_rows(records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The minimal ``{start_ms, dur_s, step_ms}`` view the predicate matches on."""
    return [
        {
            "start_ms": record.get("start_ms"),
            "dur_s": record.get("dur_s"),
            "step_ms": record.get("step_ms"),
        }
        for record in records
    ]


def filter_dismissed(
    evidence: Any,
    records: Sequence[Mapping[str, Any]],
    *,
    step_ms: int,
) -> tuple[Any, list[Mapping[str, Any]]]:
    """Drop a target's stored occurrences that are dismissed (DISM-01, D-07, D-18 read side).

    Pure: it never mutates the input. When a tombstone matches, the matched
    occurrences' starts are handed to :func:`evidence.subtract_runs`,
    which deep-copies the entry and adjusts the heatmap and the counts/figures
    (D-18, D-18a, D-24) so every ``evidence_view`` reader sees the filtered heat
    and figures. Matching uses :func:`match_occurrences` in **exact** mode: a
    tombstone's ``start_ms`` is copied from a stored occurrence of the shared
    episode table, so the identical start finds the same run on every target built
    from that table, a neighbour one step away is never hidden, and a tombstone a
    stamped recompute already applied finds nothing to drop (no double
    subtraction, T-13-35).

    Returns ``(filtered_evidence, matched_records)``; the matched records are
    de-duplicated by first occurrence and in occurrence order, so the caller can
    attribute each applied tombstone (DISM-06).
    """
    if not records or not isinstance(evidence, Mapping):
        return evidence, []
    tombstones = _tombstone_rows(records)
    occurrences = list(evidence.get("occurrences") or [])
    matched = match_occurrences(occurrences, tombstones, step_ms=step_ms, exact=True)
    if not matched:
        return evidence, []

    removed_starts = [
        int(occurrence["start_ms"])
        for index, occurrence in enumerate(occurrences)
        if index in matched and occurrence.get("start_ms") is not None
    ]
    out = subtract_runs(evidence, removed_starts)

    matched_records: list[Mapping[str, Any]] = []
    seen_tombstones: set[int] = set()
    for index in sorted(matched):
        tombstone_index = matched[index]
        if tombstone_index not in seen_tombstones:
            matched_records.append(records[tombstone_index])
            seen_tombstones.add(tombstone_index)
    return out, matched_records


def drop_dismissed_captures(
    captured: Sequence[Mapping[str, Any]],
    records: Sequence[Mapping[str, Any]],
) -> list[Mapping[str, Any]]:
    """Drop captured runs that a dismissal covers, before the overlay (D-04, D-22).

    A captured run is dropped when its ``capture_id`` is named by any record's
    ``capture_ids`` (the ids the dismiss collected, Task 1), or when its snapped
    ``(rise_ms, dur_s)`` matches a tombstone by :func:`same_run` with the D-07
    tolerance of the tombstone's step and the capture's own grid (a missing
    ``grid_s`` uses the tombstone step alone). Time matching is global: a capture
    of any target that covers the dismissed physical run is dropped (D-04), and a
    dismissed captured-only run is never re-appended as ``captured: true``.
    """
    if not captured or not records:
        return list(captured)
    dismissed_ids: set[str] = set()
    for record in records:
        for capture_id in record.get("capture_ids") or []:
            dismissed_ids.add(str(capture_id))

    out: list[Mapping[str, Any]] = []
    for run in captured:
        capture_id = run.get("capture_id")
        if capture_id is not None and str(capture_id) in dismissed_ids:
            continue
        rise = run.get("rise_ms")
        if rise is not None and _matches_any_tombstone(
            rise, run.get("dur_s"), run.get("grid_s"), records
        ):
            continue
        out.append(run)
    return out


def _matches_any_tombstone(
    rise_ms: Any,
    dur_s: Any,
    grid_s: Any,
    records: Sequence[Mapping[str, Any]],
) -> bool:
    """True when a captured run's snapped pair matches any tombstone by time (D-04)."""
    grid_ms = int(round(float(grid_s) * 1000)) if grid_s else 0
    for record in records:
        tol = d07_tolerance_ms(record.get("step_ms"), grid_ms)
        if same_run(
            rise_ms,
            dur_s,
            record.get("start_ms"),
            record.get("dur_s"),
            tol_ms=tol,
        ):
            return True
    return False


def filtered_run_count(
    hub: Any,
    evidence: Any,
    records: Sequence[Mapping[str, Any]] | None = None,
) -> int:
    """A target's run count with the exact read-time dismissals removed (DISM-06).

    The light count ``review/list`` uses per row: the stored ``n_runs`` minus the
    exact matches among its stored occurrences, without a deep copy, a
    ``subtract_runs`` (Plan 11) or a full ``evidence_view`` per row (T-13-12).
    The caller may pass the store's ``records`` it already read for the whole
    request (as :func:`dismissal_records` returns), so a list row does not
    re-read and re-copy the store once per row (review round 4, #2).
    """
    if not isinstance(evidence, Mapping):
        return 0
    n_runs = int(evidence.get("n_runs") or 0)
    if records is None:
        records = dismissal_records(hub)
    if not records:
        return n_runs
    occurrences = list(evidence.get("occurrences") or [])
    matched = match_occurrences(
        occurrences, _tombstone_rows(records), step_ms=0, exact=True
    )
    return max(0, n_runs - len(matched))


def _iso_to_epoch_ms(value: Any) -> int | None:
    """A stored ISO timestamp as epoch milliseconds, or None (never a plausible 0)."""
    if not isinstance(value, str) or not value:
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.UTC)
    return int(round(parsed.timestamp() * 1000))


def _overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    """True when two closed intervals overlap (D-22's overlap test, inclusive)."""
    return a_start <= b_end and b_start <= a_end


def _visible_lazy_factory(hub: Any) -> Any:
    """A zero-arg getter that reads ``visible_candidates()`` at most once.

    A guarded read side must not re-fit every capture preview: an owner resolution
    only reads the list when a non-here candidate owner must be resolved, and a
    second owner resolution in the same call reuses the one read.
    """
    cache: dict[str, Any] = {}

    def _get() -> Any:
        if "v" not in cache:
            cache["v"] = hub.learning.visible_candidates()
        return cache["v"]

    return _get


def _device_lookup(hub: Any) -> Any:
    """A ``record(uuid)`` callable for ``resolve_session_target``, or a null lookup."""
    devices = getattr(hub, "devices", None)
    if devices is None:
        return lambda _uuid: None
    return lambda uuid: devices.record(uuid)


def _plug_labelled_captures(hub: Any) -> list[tuple[int, int]]:
    """The run intervals of every plug-labelled capture (D-14, D-22).

    A capture is plug-labelled when its snapped ``[rise_ms, fall_ms]`` overlaps a
    plug session whose target resolves to the *same* target the capture resolves
    to. Session ``start_ts``/``end_ts`` are ISO strings compared in epoch
    milliseconds (an open session ends at ``now``; a session whose start does not
    parse is skipped). Computed at most once per read and shared by every
    occurrence of the viewed target, whichever target the capture belongs to
    (D-22, owner 2026-12-06).
    """
    captures = getattr(hub, "captures", None)
    learning = getattr(hub, "learning", None)
    review = getattr(learning, "review", None) if learning is not None else None
    if captures is None or review is None:
        return []
    sessions = review.sessions
    capture_records = captures.records
    if not sessions or not capture_records:
        return []

    decisions = review.decisions
    lookup = _device_lookup(hub)
    now_ms = int(round(dt_util.utcnow().timestamp() * 1000))
    session_spans: list[tuple[tuple[str, str], int, int]] = []
    for session in sessions:
        resolved = resolve_session_target(session, decisions, lookup)
        if resolved is None:
            continue
        start = _iso_to_epoch_ms(session.get("start_ts"))
        if start is None:
            continue
        end = _iso_to_epoch_ms(session.get("end_ts"))
        session_spans.append((resolved, start, end if end is not None else now_ms))
    if not session_spans:
        return []

    intervals: list[tuple[int, int]] = []
    for rec in capture_records:
        resolved = resolve_session_target(rec, decisions, lookup)
        if resolved is None:
            continue
        result = rec.get("result") if isinstance(rec.get("result"), Mapping) else {}
        rise = result.get("rise_ms")
        if rise is None:
            continue
        fall = result.get("fall_ms")
        run_start = int(rise)
        run_end = int(fall) if fall is not None else run_start
        for target, span_start, span_end in session_spans:
            if target == resolved and _overlaps(run_start, run_end, span_start, span_end):
                intervals.append((run_start, run_end))
                break
    return intervals


def _occ_overlaps(occurrence: Mapping[str, Any], intervals: Sequence[tuple[int, int]]) -> bool:
    """True when an occurrence's run overlaps any plug-labelled capture interval (D-22)."""
    start = occurrence.get("start_ms")
    if start is None or not intervals:
        return False
    duration = occurrence.get("dur_s")
    try:
        end = int(start) + int(round(float(duration) * 1000)) if duration else int(start)
    except (TypeError, ValueError):
        end = int(start)
    start = int(start)
    for span_start, span_end in intervals:
        if _overlaps(start, end, span_start, span_end):
            return True
    return False


def _tombstone_covers_capture(
    record: Mapping[str, Any], captured: Sequence[Mapping[str, Any]]
) -> bool:
    """True when a tombstone dropped any of the target's captured runs (DISM-06)."""
    record_ids = {str(capture_id) for capture_id in record.get("capture_ids") or []}
    for run in captured:
        capture_id = run.get("capture_id")
        if capture_id is not None and str(capture_id) in record_ids:
            return True
        rise = run.get("rise_ms")
        if rise is not None and _matches_any_tombstone(
            rise, run.get("dur_s"), run.get("grid_s"), [record]
        ):
            return True
    return False


def _dismissal_claims(
    hub: Any,
    records: Sequence[Mapping[str, Any]],
    viewed: tuple[str, str],
    raw: Any,
    captured: Sequence[Mapping[str, Any]],
    matched: Mapping[int, int] | None = None,
) -> list[Mapping[str, Any]]:
    """The tombstones attributable to a viewed target (DISM-06, D-11, T-13-36).

    The union, de-duplicated by record, of (a) tombstones owned by the viewed
    target, (b) tombstones the worker attributed to the target's stored entry (its
    ``excluded_ids``, written by every stamped recompute, Plan 05) and (c)
    tombstones matched now against the target's stored occurrences (exact) or its
    captured runs (time or id).
    """
    if not records:
        return []
    if matched is None:
        if isinstance(raw, Mapping):
            occurrences = list(raw.get("occurrences") or [])
            matched = match_occurrences(
                occurrences, _tombstone_rows(records), step_ms=0, exact=True
            )
        else:
            matched = {}

    covered: set[int] = set(matched.values())
    for index, record in enumerate(records):
        if _tombstone_covers_capture(record, captured):
            covered.add(index)

    excluded_ids: set[str] = set()
    if isinstance(raw, Mapping):
        for entry in raw.get("excluded_ids") or []:
            excluded_ids.add(str(entry))

    owner_kind, owner_id = viewed
    claims: list[Mapping[str, Any]] = []
    for index, record in enumerate(records):
        record_id = str(record.get("id"))
        owner = record.get("owner") if isinstance(record.get("owner"), Mapping) else {}
        owned = (
            str(owner.get("kind")) == owner_kind and str(owner.get("id")) == owner_id
        )
        if index in covered or record_id in excluded_ids or owned:
            claims.append(record)
    return claims


def _owner_view(
    hub: Any, owner: Mapping[str, Any], viewed: tuple[str, str], visible_lazy: Any
) -> dict[str, Any]:
    """Resolve a tombstone's owner to ``{kind, name, state}`` at read time (D-11).

    ``here`` when the owner resolves to the viewed target; ``other`` with that
    target's display name when it resolves to a visible candidate or a confirmed
    device; ``gone`` with no name when it resolves to nothing, to a candidate no
    longer visible (replaced, dismissed or merged) or to a device record that is
    missing or not confirmed. ``visible_lazy`` reads ``visible_candidates()`` at
    most once (only when a non-here candidate owner must be checked).
    """
    kind = str(owner.get("kind") or "")
    ident = str(owner.get("id") or "")
    decisions = hub.learning.review.decisions
    lookup = _device_lookup(hub)
    resolved = resolve_session_target(
        {"target_kind": kind, "target_id": ident}, decisions, lookup
    )
    if resolved is None:
        return {"kind": kind, "name": None, "state": "gone"}
    resolved_kind, resolved_id = resolved
    if (resolved_kind, resolved_id) == viewed:
        return {"kind": resolved_kind, "name": None, "state": "here"}
    if resolved_kind == "candidate":
        cand = find_candidate(hub, resolved_id, visible=visible_lazy())
        if cand is None:
            return {"kind": "candidate", "name": None, "state": "gone"}
        return {
            "kind": "candidate",
            "name": str(hub.learning.display_name(cand) or "") or None,
            "state": "other",
        }
    record = hub.devices.record(resolved_id) if getattr(hub, "devices", None) else None
    if not isinstance(record, Mapping) or record.get("status") != "confirmed":
        return {"kind": "device", "name": None, "state": "gone"}
    return {"kind": "device", "name": record.get("name") or None, "state": "other"}


def _dismissed_rows(
    hub: Any,
    claims: Sequence[Mapping[str, Any]],
    viewed: tuple[str, str],
    visible_lazy: Any,
) -> list[dict[str, Any]]:
    """Shape attributable tombstones into the newest-first dismissed list (DISM-04 ordering)."""
    if not claims:
        return []
    rows = [
        {
            "id": str(record.get("id")),
            "start_ms": record.get("start_ms"),
            "dur_s": record.get("dur_s"),
            "step_w": record.get("step_w"),
            "energy_wh": record.get("energy_wh"),
            "captured": bool(record.get("captured")),
            "owner": _owner_view(
                hub,
                record.get("owner")
                if isinstance(record.get("owner"), Mapping)
                else {},
                viewed,
                visible_lazy,
            ),
            "dismissed_at": record.get("dismissed_at"),
        }
        for record in claims
    ]
    # Newest dismissal first, ties by id ascending (two stable sorts).
    rows.sort(key=lambda row: row["id"])
    rows.sort(key=lambda row: str(row.get("dismissed_at") or ""), reverse=True)
    return rows


def _below_min(n_runs: Any, rows: Sequence[Mapping[str, Any]]) -> dict[str, int] | None:
    """The D-15 below-minimum warning, or None (DISM-06 edge boundary).

    Appears exactly when the dismissed list is non-empty and the remaining run
    count is below ``MIN_EVENTS_PASS`` (8): 7 remaining shows it, 8 does not, and
    a target that always had fewer than 8 runs with no applicable tombstone shows
    none (the list is empty).
    """
    if not rows:
        return None
    remaining = int(n_runs or 0)
    if remaining < MIN_EVENTS_PASS:
        return {"n": remaining, "min": MIN_EVENTS_PASS}
    return None


def _augment_dismissal_view(
    hub: Any,
    evidence: Any,
    records: Sequence[Mapping[str, Any]],
    viewed: tuple[str, str],
    raw: Any,
    captured_all: Sequence[Mapping[str, Any]],
) -> Any:
    """Attach the dismissal read model to a filtered evidence Mapping (D-11, D-15, D-22).

    Adds ``dismissed`` (the attributable tombstones, newest first), ``below_min``
    (D-15) and a per-occurrence ``plug_labelled`` flag, on a deep copy so the
    stored evidence is never mutated. A non-Mapping (pending/none) is returned
    unchanged. When there is nothing to add (no tombstones and no plug sessions)
    the input is returned as-is so the common path pays nothing.

    ``captured_all`` is the viewed target's *unfiltered* captured runs
    (``capture.captured_runs_all``), used only to attribute a tombstone that
    covers one of them (DISM-06 route (c)); the caller already removed those runs
    from the overlay and figures with the filtered list, so passing the
    unfiltered list here never resurrects a dismissed run.
    """
    if not isinstance(evidence, Mapping):
        return evidence
    intervals = _plug_labelled_captures(hub)
    if not records and not intervals:
        return evidence
    out = copy.deepcopy(dict(evidence))
    for occurrence in out.get("occurrences") or []:
        if isinstance(occurrence, dict):
            occurrence["plug_labelled"] = _occ_overlaps(occurrence, intervals)
    visible_lazy = _visible_lazy_factory(hub)
    rows = _dismissed_rows(
        hub,
        _dismissal_claims(hub, records, viewed, raw, captured_all),
        viewed,
        visible_lazy,
    )
    out["dismissed"] = rows
    out["below_min"] = _below_min(out.get("n_runs"), rows)
    return out


def dismissed_for(hub: Any, *, dev_uuid: str) -> list[dict[str, Any]]:
    """The dismissed-list rows for a device, for its detail's ``excluded_n`` (DISM-06).

    The same union :func:`_augment_dismissal_view` builds, resolved for a device
    without the full evidence shape, so ``devices/detail`` can report the length
    cheaply and always agree with the evidence payload.
    """
    records = dismissal_records(hub)
    if not records:
        return []
    viewed = ("device", str(dev_uuid))
    raw = hub.learning.device_evidence(dev_uuid)
    captures = getattr(hub, "captures", None)
    captured = (
        captures.captured_runs_all("device", str(dev_uuid)) if captures is not None else []
    )
    claims = _dismissal_claims(hub, records, viewed, raw, captured)
    return _dismissed_rows(hub, claims, viewed, _visible_lazy_factory(hub))


def evidence_view(
    hub: Any, *, cand: Any = None, dev_uuid: str | None = None
) -> tuple[Any, str]:
    """The evidence value and D-12 state for a Review row (D-07, D-07a, D-12).

    A ``dev_uuid`` without an active artefact (nothing to replay) is the
    ``none`` state; otherwise the supervisor's stored device evidence (or its
    read-time fallback) decides ready/pending/failed. A ``cand`` that is one of
    the supervisor's own candidates uses its stored evidence; a capture-origin
    preview uses its own ``capture`` evidence; an unconfirmed-device row is
    resolved to its record and read as a device, so it never shows the pending
    text forever. A ready learned candidate's or device's evidence is overlaid
    with the captures that resolve to it (EVID-05). Read-only: it starts no job
    and writes no Store (D-12).
    """
    learning = hub.learning
    data = getattr(getattr(learning, "coordinator", None), "data", None) or {}
    failures = int(data.get("evidence_failures", 0) or 0)
    captures = getattr(hub, "captures", None)
    records = dismissal_records(hub)
    if dev_uuid is not None:
        # Comment: the artefact decides "none"; the evidence value never does.
        artefact, _active_v = hub.devices.active_artefact_and_version(dev_uuid)
        if artefact is None:
            return None, "none"
        raw = learning.device_evidence(dev_uuid)
        state = evidence_state(raw, failures)
        device_evidence = raw
        if state == "ready" and isinstance(raw, Mapping):
            captured_raw = (
                captures.captured_runs("device", str(dev_uuid))
                if captures is not None
                else []
            )
            captured_all = (
                captures.captured_runs_all("device", str(dev_uuid))
                if captures is not None
                else []
            )
            device_evidence, _matched = filter_dismissed(raw, records, step_ms=0)
            captured = drop_dismissed_captures(captured_raw, records)
            if captured:
                device_evidence = overlay_captured(
                    device_evidence, captured, _capture_step_ms(captured)
                )
            device_evidence = _augment_dismissal_view(
                hub, device_evidence, records, ("device", str(dev_uuid)), raw, captured_all
            )
        return _with_recomputing(hub, device_evidence), state
    if cand is not None:
        sig_id = str(cand.get("signature_id") or "")
        if str(cand.get("origin") or "") == "capture":
            # A capture preview's evidence is built from its own captured runs;
            # filter it and its captured list the same way a learned target is
            # (D-04), so a dismissed capture never comes back through the preview.
            raw = cand.get("evidence")
            preview_evidence, _matched = filter_dismissed(raw, records, step_ms=0)
            captured_raw = (
                captures.captured_runs("candidate", sig_id)
                if captures is not None
                else []
            )
            captured_all = (
                captures.captured_runs_all("candidate", sig_id)
                if captures is not None
                else []
            )
            captured = drop_dismissed_captures(captured_raw, records)
            if captured and isinstance(preview_evidence, Mapping):
                preview_evidence = overlay_captured(
                    preview_evidence, captured, _capture_step_ms(captured)
                )
            preview_evidence = _augment_dismissal_view(
                hub, preview_evidence, records, ("candidate", sig_id), raw, captured_all
            )
            return _with_recomputing(hub, preview_evidence), evidence_state(preview_evidence, failures)
        own_sigs = {str(c.get("signature_id") or "") for c in learning.candidates}
        if sig_id in own_sigs:
            raw = cand.get("evidence")
            state = evidence_state(raw, failures)
            candidate_evidence = raw
            if state == "ready" and isinstance(raw, Mapping):
                captured_raw = (
                    captures.captured_runs("candidate", sig_id)
                    if captures is not None
                    else []
                )
                captured_all = (
                    captures.captured_runs_all("candidate", sig_id)
                    if captures is not None
                    else []
                )
                candidate_evidence, _matched = filter_dismissed(
                    raw, records, step_ms=0
                )
                captured = drop_dismissed_captures(captured_raw, records)
                if captured:
                    candidate_evidence = overlay_captured(
                        candidate_evidence, captured, _capture_step_ms(captured)
                    )
                candidate_evidence = _augment_dismissal_view(
                    hub, candidate_evidence, records, ("candidate", sig_id), raw, captured_all
                )
            return _with_recomputing(hub, candidate_evidence), state
        # The row came from devices.unconfirmed_candidates(): it is a device view.
        resolved = _resolve_unconfirmed_uuid(hub, cand)
        if resolved is None:
            return None, "none"
        return evidence_view(hub, dev_uuid=resolved)
    return None, "none"


# ---------------------------------------------------------------------------
# Review actions (D-14): the behaviour-preserving extraction of the confirm,
# rename, dismiss and merge logic for candidates and confirmed devices.
# ---------------------------------------------------------------------------


def find_candidate(
    hub: Any, cand_id: str | None, *, visible: Sequence[Mapping[str, Any]] | None = None
) -> dict[str, Any] | None:
    """The visible candidate with that signature id, or None (D-14).

    ``visible`` lets a guarded action pass the list it already read (once, under
    the review lock) so the target and, in a merge, every source are resolved
    from one fresh read. ``None`` reads ``hub.learning.visible_candidates()`` as
    before, so every existing caller is unchanged. Every ``visible_candidates()``
    call re-fits all capture previews synchronously on the event loop, so a
    guarded action reads it exactly once.
    """
    candidates = hub.learning.visible_candidates() if visible is None else visible
    return next(
        (c for c in candidates if c.get("signature_id") == cand_id),
        None,
    )


def _decision_aliases(hub: Any, cand: Mapping[str, Any]) -> int:
    """The size of the candidate's decision-record aliases list, else 0 (D-10)."""
    learning = getattr(hub, "learning", None)
    review = getattr(learning, "review", None)
    decisions = getattr(review, "decisions", None)
    if not isinstance(decisions, Mapping):
        return 0
    record = decisions.get(str(cand.get("signature_id") or ""))
    if not isinstance(record, Mapping):
        return 0
    aliases = record.get("aliases")
    return len(aliases) if isinstance(aliases, (list, tuple)) else 0


def _token_payload(hub: Any, cand: Mapping[str, Any]) -> dict[str, Any]:
    """The stable, hashable content of a candidate token (D-10, owner 2026-11-28).

    Identity (signature id, display name, alias count), the structural
    fingerprint, the preview flag, a capture preview's example count and the
    stable evidence subset the owner chose: the train and validation shares
    rounded to three decimals and the train and validation run counts. The stored
    ``evidence`` dict itself is deliberately excluded: it flips pending to ready
    in place and a capture preview re-stamps its ``computed_at`` at every read,
    so hashing it would raise phantom conflicts. Factored out of
    :func:`candidate_token` so a re-run test can name the differing field.
    """
    scores = cand.get("scores") if isinstance(cand.get("scores"), Mapping) else {}
    train = scores.get("train") if isinstance(scores.get("train"), Mapping) else None
    val = scores.get("val") if isinstance(scores.get("val"), Mapping) else None

    def _share(mapping: Mapping[str, Any] | None) -> float | None:
        if not isinstance(mapping, Mapping) or mapping.get("share") is None:
            return None
        return round(float(mapping["share"]), 3)

    def _count(mapping: Mapping[str, Any] | None) -> int | None:
        if not isinstance(mapping, Mapping) or mapping.get("n") is None:
            return None
        return int(mapping["n"])

    return {
        "sig": str(cand.get("signature_id") or ""),
        "name": hub.learning.display_name(cand),
        "fp": fingerprint_of(cand),
        "preview": candidate_is_preview(hub, cand),
        "n_ex": (
            int(scores.get("n_examples") or 0)
            if str(cand.get("origin") or "") == "capture"
            else None
        ),
        "aliases": _decision_aliases(hub, cand),
        "share_train": _share(train),
        "n_train": _count(train),
        "share_val": _share(val),
        "n_val": _count(val),
    }


def candidate_token(hub: Any, cand: Mapping[str, Any]) -> str:
    """The stale-candidate guard token of a candidate (D-10).

    ``TOKEN_LEN`` lowercase hex characters: the sha256 of the canonical JSON of
    :func:`_token_payload`. Identical across repeated reads of an unchanged
    candidate (a repeated capture-preview read, a re-stamped evidence
    ``computed_at``, the stored evidence flipping pending to ready) and across an
    identical learning or rescore re-run; it changes when any hashed field moves.
    """
    payload = json.dumps(
        _token_payload(hub, cand), sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:TOKEN_LEN]


def _review_lock(hub: Any) -> asyncio.Lock:
    """The per-hub review lock, created lazily on first use (D-10).

    Never a module-level lock: that would bind one event loop across tests. Not
    reentrant, so it is taken exactly once at the top of each public mutation and
    never inside a helper. ``hub.devices.async_confirm`` has its own lock, so no
    deadlock.
    """
    lock = getattr(hub, "_review_lock", None)
    if lock is None:
        lock = asyncio.Lock()
        setattr(hub, "_review_lock", lock)
    return lock


def _guard(
    hub: Any,
    cand_id: str | None,
    expect: str,
    visible: Sequence[Mapping[str, Any]] | None,
) -> dict[str, Any]:
    """Re-resolve a candidate and check its token (D-10).

    The candidate is resolved from ``visible`` (the action's one read) through
    :func:`find_candidate`; a missing or merged-away candidate raises
    ``CandidateGone``, a token mismatch ``StaleCandidate``. Nothing is written on
    either. Only called when a token was supplied; the options flow sends none.
    """
    cand = find_candidate(hub, cand_id, visible=visible)
    if cand is None:
        raise CandidateGone(f"Candidate {cand_id} is no longer visible")
    if candidate_token(hub, cand) != expect:
        raise StaleCandidate(
            f"Candidate {cand_id} changed since it was read; reload and retry"
        )
    return cand


def _decision_override(hub: Any, sig_id: str) -> Any:
    """The raw ``category_override`` of a candidate's review decision, else None.

    Tolerant of an absent review store, an absent decision and a non-Mapping
    record (a hand-edited Store must never raise, T-16-26); the value itself is
    returned unvalidated, :func:`override_category` decides whether it counts.
    """
    learning = getattr(hub, "learning", None)
    review = getattr(learning, "review", None)
    decisions = getattr(review, "decisions", None)
    if not isinstance(decisions, Mapping):
        return None
    record = decisions.get(sig_id)
    if not isinstance(record, Mapping):
        return None
    return record.get("category_override")


def candidate_is_preview(hub: Any, cand: Mapping[str, Any]) -> bool:
    """True when the candidate is a preview: today's confirm rule (D-14).

    ``scores.validated`` wins; when it is absent the stored candidates
    record's ``validated`` flag decides, exactly as ``async_step_confirm`` did.
    """
    scores = cand.get("scores") or {}
    validated = scores.get("validated")
    if validated is None:
        validated = hub.learning.candidates_validated
    return not bool(validated)


def captured_runs_phrase(n: int) -> str:
    """Render a captured-run count as ``1 captured run`` / ``N captured runs`` (D-03).

    The single place this wording is built: the confirm form warning, the
    override WARNING log line and the ``PreviewNeedsRuns`` message all call it,
    so the gate cannot show two different counts for the same preview.
    """
    count = int(n)
    if count == 1:
        return "1 captured run"
    return f"{count} captured runs"


class PreviewNeedsRuns(Exception):
    """A capture preview backed by fewer than ``CONFIRM_MIN_RUNS`` clean runs (D-03).

    Raised by ``async_confirm_candidate`` unless the caller passes
    ``override=True``. The options flow maps it to the ``preview_needs_runs``
    form error and offers the ``confirm_anyway`` override checkbox.
    """

    def __init__(self, n: int, required: int) -> None:
        self.n = int(n)
        self.required = int(required)
        super().__init__(
            f"This preview is based on {captured_runs_phrase(self.n)}, "
            f"fewer than the {self.required} needed to confirm without an "
            "explicit override"
        )


def capture_gate(cand: Mapping[str, Any]) -> tuple[int, int] | None:
    """The D-03 confirm gate for a candidate: ``(n, required)`` or None.

    A capture-origin preview backed by fewer clean captured runs than
    ``CONFIRM_MIN_RUNS`` is gated; every other candidate (a mature preview with
    enough runs, any learned candidate) returns None. This is the one gate rule:
    ``async_confirm_candidate`` refuses on it and ``config_flow.async_step_confirm``
    shows the ``confirm_anyway`` override exactly when it is not None (D-03). The
    gate lives only on confirm: preview creation, identity priors and
    reconciliation never consult it.
    """
    if str(cand.get("origin") or "") != "capture":
        return None
    scores = cand.get("scores") or {}
    n = int(scores.get("n_examples") or 0)
    if n < CONFIRM_MIN_RUNS:
        return (n, CONFIRM_MIN_RUNS)
    return None


def _insight_name(hub: Any, kind: Any, ident: Any, stored: Any) -> str:
    """The current name of a similar/twin entry, else its stored name (T-09-08).

    Names are re-resolved from the current candidate or device when it still
    exists, so a rename is shown under its new name; otherwise the name stored
    with the capture is used.
    """
    kind_s = str(kind or "")
    ident_s = str(ident or "")
    if kind_s == "candidate":
        learning = getattr(hub, "learning", None)
        if learning is not None:
            cand = next(
                (
                    c
                    for c in learning.visible_candidates()
                    if str(c.get("signature_id") or "") == ident_s
                ),
                None,
            )
            if cand is not None:
                return str(learning.display_name(cand))
    elif kind_s == "device":
        devices = getattr(hub, "devices", None)
        rec = devices.record(ident_s) if devices is not None else None
        if isinstance(rec, Mapping) and rec.get("status") == "confirmed":
            name = rec.get("name")
            if isinstance(name, str) and name.strip():
                return name
    return str(stored) if stored else ident_s


def _insight_detail(entry: Mapping[str, Any]) -> str:
    """``<score>, <step_w> W, <dur> min`` for one similar entry."""
    details = [str(entry.get("score"))]
    step_w = entry.get("step_w")
    if step_w is not None:
        try:
            details.append(f"{round(float(step_w))} W")
        except (TypeError, ValueError):
            pass
    dur_s = entry.get("dur_s")
    if dur_s is not None:
        try:
            details.append(f"{round(float(dur_s) / 60)} min")
        except (TypeError, ValueError):
            pass
    return ", ".join(details)


def capture_insight_text(hub: Any, target_kind: str, target_id: str) -> str:
    """The stored similarity, near-twin and earlier-runs insight for a target.

    D-11/D-12 (CAP-11, CAP-12): the newest ``done`` capture whose read-time
    resolved target is ``(target_kind, target_id)`` and that carries
    ``result.similar`` or ``earlier_runs`` decides the block: up to three
    ``Most similar`` entries (`` — near twin`` on the stored twin), a
    ``Near twin:`` line when the twin is not among the listed entries, and
    ``Earlier runs matched: <n> (<basis>)`` with the stored basis. It ends with
    the D-11 advisory sentence. Read-only and pure; ``""`` when nothing applies.
    """
    captures = getattr(hub, "captures", None)
    if captures is None:
        return ""

    best: Mapping[str, Any] | None = None
    for entry in reversed(captures.list_view()):
        if entry.get("state") != "done":
            continue
        target = entry.get("target")
        if (
            not isinstance(target, Mapping)
            or str(target.get("kind")) != str(target_kind)
            or str(target.get("id")) != str(target_id)
        ):
            continue
        result = entry.get("result")
        similar = result.get("similar") if isinstance(result, Mapping) else None
        if not similar and not entry.get("earlier_runs"):
            continue
        best = entry
        break
    if best is None:
        return ""

    result = best.get("result")
    similar = (
        result.get("similar")
        if isinstance(result, Mapping) and isinstance(result.get("similar"), Mapping)
        else {}
    )
    twin = similar.get("twin")
    if not isinstance(twin, Mapping):
        twin = {}
    twin_id = str(twin.get("id")) if twin.get("id") else None

    lines: list[str] = []
    rendered: set[str] = set()
    for item in (similar.get("top") or [])[:3]:
        if not isinstance(item, Mapping):
            continue
        item_id = str(item.get("id"))
        rendered.add(item_id)
        note = " — near twin" if twin_id is not None and item_id == twin_id else ""
        lines.append(
            "Most similar: "
            + _insight_name(hub, item.get("kind"), item_id, item.get("name"))
            + f" ({_insight_detail(item)}){note}"
        )
    if similar.get("near_twin") and twin_id is not None and twin_id not in rendered:
        lines.append(
            "Near twin: " + _insight_name(hub, twin.get("kind"), twin_id, twin.get("name"))
        )
    earlier = best.get("earlier_runs")
    if isinstance(earlier, Mapping) and earlier.get("n") is not None:
        lines.append(f"Earlier runs matched: {earlier.get('n')} ({earlier.get('basis')})")
    if not lines:
        return ""
    return "\n".join(lines) + "\n\nAdvisory only; it never blocks Confirm."


async def async_confirm_candidate(
    hub: Any,
    cand_id: str | None,
    raw_name: str,
    *,
    override: bool = False,
    expect: str | None = None,
) -> None:
    """Confirm a candidate as a device (D-14, D-03 override, D-10 guard).

    Raises ``CandidateGone`` when the candidate is no longer visible, ``StaleCandidate``
    when ``expect`` no longer matches its token, ``InvalidName`` when the name is
    rejected and ``PreviewNeedsRuns`` when a capture preview is backed by fewer
    than ``CONFIRM_MIN_RUNS`` clean runs and ``override`` is not set.

    On an override the refusal is logged at WARNING and recorded on the review
    decision through ``ReviewStore.async_record_confirm_override`` *before* the
    device is created, so the record means "override attempted" (a confirm that
    then fails keeps the audit entry). A capture preview passes its group's
    ``created_at`` as ``trained_at``; every other candidate keeps the last
    learning run's ``candidates_created_at``.
    """
    async with _review_lock(hub):
        visible = hub.learning.visible_candidates() if expect is not None else None
        cand = find_candidate(hub, cand_id, visible=visible)
        if cand is None:
            raise CandidateGone(f"Candidate {cand_id} is no longer visible")
        if expect is not None and candidate_token(hub, cand) != expect:
            raise StaleCandidate(
                f"Candidate {cand_id} changed since it was read; reload and retry"
            )
        try:
            norm_name = normalise_name(raw_name)
        except ValueError as err:
            raise InvalidName(str(err)) from err

        gate = capture_gate(cand)
        trained_at = hub.learning.candidates_created_at
        if gate is not None:
            n, required = gate
            if not override:
                raise PreviewNeedsRuns(n, required)
            _LOGGER.warning(
                "Confirming capture preview %s with %s (%d of %d required) via override",
                cand_id,
                captured_runs_phrase(n),
                n,
                required,
            )
            await hub.learning.review.async_record_confirm_override(
                cand_id, n_runs=n, required=required
            )

        if str(cand.get("origin") or "") == "capture":
            created_at = (cand.get("provenance") or {}).get("created_at")
            if created_at:
                trained_at = str(created_at)

        # Plan 16-09 (OQ4): a category the user set on the candidate follows it
        # into its device record. Only a valid override is passed (a malformed
        # or absent one carries nothing and a re-confirmed record keeps its own).
        carry: dict[str, Any] = {}
        decision_override = _decision_override(hub, str(cand_id or ""))
        if override_category(decision_override) is not None:
            carry["category_override"] = decision_override
        await hub.devices.async_confirm(
            cand,
            norm_name,
            preview=candidate_is_preview(hub, cand),
            trained_at=trained_at,
            **carry,
        )


async def async_rename_candidate(
    hub: Any, cand_id: str | None, raw_name: str, *, expect: str | None = None
) -> None:
    """Rename a visible candidate (D-14, D-10 guard); CandidateGone propagates from the decision."""
    async with _review_lock(hub):
        if expect is not None:
            visible = hub.learning.visible_candidates()
            _guard(hub, cand_id, expect, visible)
        elif find_candidate(hub, cand_id) is None:
            raise CandidateGone(f"Candidate {cand_id} is no longer visible")
        try:
            norm_name = normalise_name(raw_name)
        except ValueError as err:
            raise InvalidName(str(err)) from err
        await hub.learning.async_record_decision("rename", cand_id, name=norm_name)


async def async_rename_device(
    hass: Any, entry: Any, hub: Any, dev_uuid: str, raw_name: str
) -> None:
    """Rename a confirmed device through its config subentry (D-14, OUT-05)."""
    async with _review_lock(hub):
        try:
            norm_name = normalise_name(raw_name)
        except ValueError as err:
            raise InvalidName(str(err)) from err
        rec = hub.devices.record(dev_uuid)
        if rec is None:
            raise CandidateGone(f"Device {dev_uuid} is no longer available")
        sub = next(
            (
                s
                for s in entry.get_subentries_of_type(SUBENTRY_TYPE_DEVICE)
                if s.subentry_id == rec.get("subentry_id")
            ),
            None,
        )
        if sub is None:
            raise CandidateGone(f"Device {dev_uuid} has no config subentry")
        hass.config_entries.async_update_subentry(
            entry,
            sub,
            title=norm_name,
            data={**sub.data, "name": norm_name},
        )


async def async_dismiss_candidate(
    hub: Any, cand_id: str, *, expect: str | None = None
) -> None:
    """Dismiss a candidate (D-14, D-10 guard); CandidateGone propagates from the decision.

    Called without ``expect`` (the options flow) it keeps today's behaviour: the
    supervisor's decision raises ``CandidateGone`` on a missing candidate.
    """
    async with _review_lock(hub):
        if expect is not None:
            visible = hub.learning.visible_candidates()
            _guard(hub, cand_id, expect, visible)
        await hub.learning.async_record_decision("dismiss", cand_id)


async def async_merge_candidate(
    hub: Any,
    target_id: str,
    sources: Any,
    *,
    expect: str | None = None,
    source_expects: Mapping[str, str] | None = None,
) -> None:
    """Merge candidates into a candidate target (D-14, D-10 guard).

    ``sources`` is normalised exactly as the flow did (a bare string becomes a
    one-element list). When ``expect`` or ``source_expects`` is given, the target
    and every source are re-resolved from one ``visible_candidates()`` read under
    the review lock and token-checked before anything is written; a missing
    source or a token mismatch refuses the whole merge. A normalised source id
    absent from ``source_expects`` raises ``ValueError`` (the panel maps it to
    ``invalid_request``). CandidateGone and ValueError propagate unchanged: the
    candidate path keeps its 0.2.0 behaviour, where a ValueError from the
    decision is not caught (a latent crash, kept on purpose).
    """
    if isinstance(sources, str):
        sources = [sources]
    elif not isinstance(sources, list):
        sources = list(sources or [])
    async with _review_lock(hub):
        if expect is not None or source_expects is not None:
            visible = hub.learning.visible_candidates()
            if expect is not None:
                _guard(hub, target_id, expect, visible)
            if source_expects is not None:
                for src_id in sources:
                    if src_id not in source_expects:
                        raise ValueError(
                            f"Missing source token for merge source {src_id}"
                        )
                    _guard(hub, src_id, source_expects[src_id], visible)
        await hub.learning.async_record_decision("merge", target_id, sources=sources)


async def async_merge_device(
    hub: Any,
    dev_uuid: str,
    option_values: Any,
    *,
    expect_v: int,
    source_expects: Mapping[str, str],
) -> None:
    """Merge device and/or candidate sources into a confirmed device (D-10, Plan 14-01).

    The shared guarded backend for the panel and the options flow. Under the
    review lock, the target is re-read and :class:`ProposalStale` is raised when
    it is missing, not confirmed or its active version no longer equals the
    ``expect_v`` the caller showed the user (D-10: nothing is written). A program
    target or a program candidate source raises :class:`MergeUnsupported` (D-40).
    Every source is resolved server-side before anything is written:
    ``device_<uuid>`` maps to that record's signature id (a device source, D-04),
    any other value to a visible switched candidate that must be unique, not the
    target, and pass the token guard (a missing token or a token mismatch raises
    :class:`StaleCandidate`; a candidate not visible/switched raises
    :class:`InvalidSource`). Only then does it call the four-argument
    ``learning._async_merge_confirmed_devices`` with the two ordered lists.
    """
    async with _review_lock(hub):
        rec = hub.devices.record(dev_uuid)
        if (
            not isinstance(rec, Mapping)
            or rec.get("status") != "confirmed"
            or int(rec.get("active_v") or 0) != int(expect_v)
        ):
            raise ProposalStale(
                f"Device {dev_uuid} changed since it was read; reload and retry"
            )
        target_sig = str(rec.get("signature_id") or "")
        if rec.get("kind") == "program":
            raise MergeUnsupported("A program device cannot be a merge target")
        raw = option_values
        if isinstance(raw, str):
            raw = [raw]
        elif not isinstance(raw, list):
            raw = list(raw or [])
        visible = hub.learning.visible_candidates()
        device_sources: list[str] = []
        candidate_sources: list[str] = []
        seen: set[str] = set()
        for value in raw:
            value = str(value)
            if value in seen:
                raise ValueError(f"Duplicate merge source {value}")
            seen.add(value)
            if value.startswith("device_"):
                src_uuid = value[len("device_") :]
                src_rec = hub.devices.record(src_uuid) if src_uuid else None
                if (
                    src_rec is None
                    or not src_rec.get("signature_id")
                    or str(src_rec["signature_id"]) == target_sig
                ):
                    raise InvalidSource(f"Unknown merge source device {value}")
                device_sources.append(str(src_rec["signature_id"]))
            else:
                # An unconfirmed source: a visible switched candidate only (D-13);
                # signature ids never start with "device_".
                cand = next(
                    (c for c in visible if c.get("signature_id") == value),
                    None,
                )
                if cand is None:
                    raise InvalidSource(f"Unknown merge source {value}")
                if cand.get("kind") == "program":
                    raise MergeUnsupported(
                        "A program candidate cannot be a merge source"
                    )
                if cand.get("kind") != "switched" or value == target_sig:
                    raise InvalidSource(f"Unknown merge source {value}")
                if value not in source_expects:
                    raise StaleCandidate(
                        f"Candidate {value} changed since it was read; reload and retry"
                    )
                _guard(hub, value, source_expects[value], visible)
                candidate_sources.append(value)
        await hub.learning._async_merge_confirmed_devices(
            dev_uuid, target_sig, device_sources, candidate_sources
        )


def _guard_proposal(hub: Any, uuid: str, expect: Any) -> None:
    """Refuse a stale or unhandled proposal without writing anything (PROP-01, D-03).

    Reads ``hub.devices.record(uuid)`` once and raises :class:`ProposalStale`
    when the record is missing or not confirmed, when there is no Mapping
    pending proposal, when ``expect`` is not a non-empty string, when the stored
    proposal's ``proposed_at`` is not a non-empty string, or when it differs from
    ``expect``. Called only under ``_review_lock`` (never inside a helper that
    takes the lock itself). There is no unguarded path: ``expect`` is a required
    non-empty string, so no caller can skip the comparison.
    """
    rec = hub.devices.record(uuid)
    pending = rec.get("pending_proposal") if isinstance(rec, Mapping) else None
    stored = pending.get("proposed_at") if isinstance(pending, Mapping) else None
    if (
        not isinstance(rec, Mapping)
        or rec.get("status") != "confirmed"
        or not isinstance(pending, Mapping)
        or not isinstance(expect, str)
        or not expect
        or not isinstance(stored, str)
        or not stored
        or stored != expect
    ):
        raise ProposalStale(
            f"Proposal for device {uuid} changed or is no longer available"
        )


async def async_accept_proposal(hub: Any, uuid: str, *, expect: str) -> int:
    """Accept the pending device proposal carrying exactly ``expect`` (PROP-01, D-03).

    The single backend the panel websocket and (Plan 06) the options flow share.
    Under ``_review_lock``, :func:`_guard_proposal` reads the device's one stored
    pending proposal and refuses a stale, missing or already-handled one with
    :class:`ProposalStale` (nothing written); only then does the unchanged
    ``devices.async_accept_proposal`` run, which appends version n+1 and activates
    it. ``expect`` is a required keyword (never optional), so no caller can skip
    the comparison: the panel and the options flow both pass the ``proposed_at``
    they showed the user. Returns the new version number.
    """
    async with _review_lock(hub):
        _guard_proposal(hub, uuid, expect)
        # D-21/D-25: a merge proposal whose base version is no longer active is
        # refused as stale (the existing stale refusal); Discard stays possible.
        rec = hub.devices.record(uuid)
        stored = rec.get("pending_proposal") if isinstance(rec, Mapping) else None
        if isinstance(stored, Mapping) and stored.get("source") == "merge":
            merge = stored.get("merge")
            base_v = merge.get("base_v") if isinstance(merge, Mapping) else None
            try:
                base_ok = int(base_v) == int(rec.get("active_v") or 0)
            except (TypeError, ValueError):
                base_ok = False
            if not base_ok:
                raise ProposalStale(
                    f"Merge proposal for device {uuid} is stale; the device changed"
                )
        new_v = await hub.devices.async_accept_proposal(uuid)
        # Pitfall 9 (Plan 14-01, MRG-05): devices first, review second — when the
        # accepted version carries a merge provenance, record the absorbed
        # signatures in the ReviewStore so a later run maps them to identity.merged.
        rec = hub.devices.record(uuid)
        version = next(
            (
                entry
                for entry in (rec.get("versions") if isinstance(rec, Mapping) else []) or []
                if isinstance(entry, Mapping) and entry.get("v") == new_v
            ),
            None,
        )
        if isinstance(version, Mapping) and version.get("merge"):
            await hub.learning.async_record_merge_accepted(uuid)
        return new_v


async def async_discard_proposal(hub: Any, uuid: str, *, expect: str) -> None:
    """Discard the pending device proposal carrying exactly ``expect`` (PROP-01, D-03).

    Same lock and guard as :func:`async_accept_proposal`; a stale, missing or
    already-handled proposal raises :class:`ProposalStale` and nothing is
    applied. Discard delegates to ``devices.async_discard_proposal`` with reason
    "user": the version history, the active version, the entity ids and both
    energy totals are untouched and a later run can propose again.
    """
    async with _review_lock(hub):
        _guard_proposal(hub, uuid, expect)
        rec = hub.devices.record(uuid)
        pending = rec.get("pending_proposal") if isinstance(rec, Mapping) else None
        was_merge = isinstance(pending, Mapping) and pending.get("source") == "merge"
        await hub.devices.async_discard_proposal(uuid, reason="user")
        # D-02: discarding a merge proposal returns its candidates with reason
        # "discarded" (the marker is cleared and the outcome written).
        if was_merge:
            await hub.learning.async_return_merge_candidates(uuid, "discarded")


async def async_undo_merge(hub: Any, uuid: str, *, expect_v: int) -> None:
    """Undo the active merge version through the one guarded backend (D-15, D-16).

    The panel's undo command and the options flow share this. Under
    ``_review_lock`` the target is re-read and :class:`ProposalStale` is raised
    when the record is missing, not confirmed, or its active version no longer
    equals the ``expect_v`` the caller showed the user (T-14-11: nothing is
    written). ``devices.merge_undo_state`` then decides: None -> stale (no
    merge to undo), ``blocked_newer`` -> :class:`MergeUndoBlocked`,
    ``available`` -> the review-wide undo in ``hub.learning.async_undo_merge``.
    """
    async with _review_lock(hub):
        rec = hub.devices.record(uuid)
        if (
            not isinstance(rec, Mapping)
            or rec.get("status") != "confirmed"
            or int(rec.get("active_v") or 0) != int(expect_v)
        ):
            raise ProposalStale(
                f"Device {uuid} changed since it was read; reload and retry"
            )
        state = hub.devices.merge_undo_state(uuid)
        if not isinstance(state, Mapping):
            raise ProposalStale(f"Device {uuid} has no merge to undo")
        if state.get("state") == "blocked_newer":
            raise MergeUndoBlocked()
        if state.get("state") != "available":
            raise ProposalStale(f"Device {uuid} has no merge to undo")
        await hub.learning.async_undo_merge(uuid)


async def async_rollback_version(
    hub: Any, uuid: str, target_v: int, *, expect_v: int
) -> None:
    """Restore an earlier parameter version, undoing every merge it passes (D-16, D-22).

    The same lock and stale guard as :func:`async_undo_merge`. ``ValueError`` is
    raised when ``target_v`` is not a stored version, is the active one, or is a
    merge version already rolled back (T-14-12). When the active version is an
    un-rolled merge version and ``target_v`` is exactly its ``prev_v``, the
    generic rollback IS the undo. Otherwise every un-rolled merge version above
    ``target_v`` is implicitly undone (``hub.learning.async_implicit_undo``) in
    DESCENDING version order (newest first, review L114/L422@3fab1ca) so no
    candidate is left both absorbed and in Review, then ``target_v`` is
    activated through the single activation path.
    """
    async with _review_lock(hub):
        rec = hub.devices.record(uuid)
        if (
            not isinstance(rec, Mapping)
            or rec.get("status") != "confirmed"
            or int(rec.get("active_v") or 0) != int(expect_v)
        ):
            raise ProposalStale(
                f"Device {uuid} changed since it was read; reload and retry"
            )
        active_v = int(rec.get("active_v") or 0)
        versions: dict[int, Mapping[str, Any]] = {}
        for entry in rec.get("versions") or []:
            if not isinstance(entry, Mapping):
                continue
            try:
                versions[int(entry.get("v"))] = entry
            except (TypeError, ValueError):
                continue
        try:
            target_int = int(target_v)
        except (TypeError, ValueError):
            raise ValueError(f"Unknown version {target_v!r} for device {uuid}") from None
        target = versions.get(target_int)
        if target is None:
            raise ValueError(f"Unknown version {target_int} for device {uuid}")
        if target_int == active_v:
            raise ValueError(f"Version {target_int} is already active")
        target_merge = target.get("merge")
        if isinstance(target_merge, Mapping) and target_merge.get("rolled_back_at") is not None:
            raise ValueError(
                f"Version {target_int} of device {uuid} is a rolled-back merge version"
            )
        active = versions.get(active_v)
        active_merge = active.get("merge") if isinstance(active, Mapping) else None
        if (
            isinstance(active_merge, Mapping)
            and active_merge.get("rolled_back_at") is None
            and int(active_merge.get("prev_v") or 0) == target_int
        ):
            # Rolling back to exactly the pre-merge version IS the undo.
            await hub.learning.async_undo_merge(uuid)
            return
        merge_versions = sorted(
            (
                v
                for v, entry in versions.items()
                if v > target_int
                and isinstance(entry.get("merge"), Mapping)
                and entry["merge"].get("rolled_back_at") is None
            ),
            reverse=True,
        )
        for merge_v in merge_versions:
            await hub.learning.async_implicit_undo(uuid, merge_v)
        await hub.devices.async_activate_version(uuid, target_int)


# ---------------------------------------------------------------------------
# Occurrence dismissal (DISM-01..06): the read side filters a target's evidence
# against the tombstones; these two actions add and remove them.
# ---------------------------------------------------------------------------


def _effective_step_ms(hub: Any) -> int:
    """The profile coordinator's grid as milliseconds, else the 30 s default (D-07).

    The same read ``learning.py`` uses for the grid: a dismissed occurrence's
    step is the profile's ``effective_s`` unless the run is a captured one, in
    which case its own ``grid_s`` wins (the caller).
    """
    coordinator = getattr(hub, "profile_coordinator", None)
    snapshot = getattr(coordinator, "data", None) if coordinator is not None else None
    effective = getattr(snapshot, "effective_s", None) if snapshot is not None else None
    if effective:
        try:
            return int(round(float(effective) * 1000))
        except (TypeError, ValueError):
            pass
    return 30_000


async def async_dismiss_occurrence(
    hub: Any,
    target_kind: str,
    target_id: str,
    start_ms: int,
    *,
    confirm_plug_run: bool = False,
) -> dict[str, Any]:
    """Dismiss one run of a candidate or a confirmed device (DISM-01, DISM-03, D-04).

    Under :func:`_review_lock`, the target is resolved (a visible candidate by
    signature id, a confirmed device by uuid) and its *current, filtered*
    occurrences are read through :func:`evidence_view`; the run whose ``start_ms``
    equals the request is the one dismissed. Every value stored (duration, step,
    energy, captured flag) comes from that occurrence, and the run's
    ``capture_ids`` are collected from the target's own captures within one step
    plus every capture of any target whose snapped run matches by the D-07
    tolerance (D-04). A start that is not in the target's occurrences raises
    :class:`OccurrenceGone` and stores nothing (T-13-09). Returns
    ``{"id": <tombstone id>, "below_min": ...}``.
    """
    async with _review_lock(hub):
        kind = str(target_kind or "")
        ident = str(target_id or "")
        if kind == "candidate":
            cand = find_candidate(hub, ident)
            if cand is None:
                raise OccurrenceGone(f"Run {start_ms} of {ident} is not available")
            evidence, state = evidence_view(hub, cand=cand)
            owner = {"kind": "candidate", "id": ident}
        elif kind == "device":
            devices = getattr(hub, "devices", None)
            record = devices.record(ident) if devices is not None else None
            if record is None or record.get("status") != "confirmed":
                raise OccurrenceGone(f"Run {start_ms} of {ident} is not available")
            evidence, state = evidence_view(hub, dev_uuid=ident)
            owner = {"kind": "device", "id": ident}
        else:
            raise ValueError(f"Unknown target kind {kind!r}")

        if state != "ready" or not isinstance(evidence, Mapping):
            raise OccurrenceGone(f"Run {start_ms} of {ident} is not available")
        wanted = int(start_ms)
        occurrence = next(
            (
                occ
                for occ in (evidence.get("occurrences") or [])
                if isinstance(occ, Mapping) and occ.get("start_ms") == wanted
            ),
            None,
        )
        if occurrence is None:
            raise OccurrenceGone(f"Run {start_ms} of {ident} is not available")
        if occurrence.get("plug_labelled") and not confirm_plug_run:
            # Measured ground truth (DISM-05, D-22): the backend gates it, so a
            # direct websocket call cannot skip the panel's confirmation dialog.
            raise PlugConfirmRequired(
                f"Run {start_ms} of {ident} is plug-labelled and needs confirmation"
            )

        captures = getattr(hub, "captures", None)
        step_ms = _effective_step_ms(hub)
        captured_runs = (
            captures.captured_runs(kind, ident) if captures is not None else []
        )
        capture_ids: list[str] = []
        for run in captured_runs:
            rise = run.get("rise_ms")
            if rise is None:
                continue
            grid = run.get("grid_s")
            grid_ms = int(round(float(grid) * 1000)) if grid else step_ms
            if abs(int(rise) - wanted) <= grid_ms:
                # The one-step window is wider-or-equal to the D-07 tolerance, so
                # the id collection applies the same guard as every other match
                # here: without the duration-ratio check a distinct neighbouring
                # run exactly one grid step away would be persisted into the
                # tombstone and then dropped globally (D-04), discarding other
                # devices' proposals with it (review round 4, #1).
                if same_run(
                    rise,
                    run.get("dur_s"),
                    wanted,
                    occurrence.get("dur_s"),
                    tol_ms=grid_ms,
                ):
                    if run.get("capture_id") is not None:
                        capture_ids.append(str(run["capture_id"]))
                # Only the dismissed run's OWN capture grid sets the step (the
                # docstring's "its own grid_s wins"): a capture merely near
                # ``wanted`` inside the one-step window must not overwrite it, so
                # the stored step no longer depends on the captured runs' order
                # (review round 3, #4).
                if grid and int(rise) == wanted:
                    step_ms = grid_ms
        result_by_record = captures.records if captures is not None else []
        for cap in result_by_record:
            snapped = cap.get("result") if isinstance(cap.get("result"), Mapping) else {}
            rise = snapped.get("rise_ms")
            if rise is None:
                continue
            grid = snapped.get("grid_s")
            grid_ms = int(round(float(grid) * 1000)) if grid else 0
            tol = d07_tolerance_ms(step_ms, grid_ms)
            if same_run(
                rise, snapped.get("dur_s"), wanted, occurrence.get("dur_s"), tol_ms=tol
            ):
                if cap.get("capture_id") is not None:
                    capture_ids.append(str(cap["capture_id"]))
        capture_ids = list(dict.fromkeys(capture_ids))

        store = getattr(hub, "dismissals", None)
        if store is None:
            raise OccurrenceGone(f"Run {start_ms} of {ident} is not available")

        tombstone: dict[str, Any] = {
            "start_ms": wanted,
            "dur_s": occurrence.get("dur_s"),
            "step_ms": step_ms,
            "step_w": occurrence.get("step_w"),
            "energy_wh": occurrence.get("energy_wh"),
            "captured": bool(occurrence.get("captured")),
            "capture_ids": capture_ids,
            "owner": owner,
            "dismissed_at": dt_util.utcnow().isoformat(),
        }
        new_id = await store.async_add(tombstone)
        # A pending proposal fitted on the dismissed run is cleared while the same
        # review lock is held; the devices method takes no review lock, so this
        # cannot deadlock (D-16, D-20, D-06).
        await _clear_proposals_on_dismiss(hub, owner, capture_ids, tombstone)

        refreshed, _state = (
            evidence_view(hub, cand=cand)
            if kind == "candidate"
            else evidence_view(hub, dev_uuid=ident)
        )
        below_min = refreshed.get("below_min") if isinstance(refreshed, Mapping) else None
        result = {"id": new_id, "below_min": below_min}
    # Plan 07 (DISM-02): the dismissal invalidated the target's stored evidence,
    # so refresh it in the background. Called after the review lock is released;
    # the hook defers itself while another job holds the single-flight slot.
    learning = getattr(hub, "learning", None)
    if learning is not None:
        await learning._async_maybe_evidence()
    return result


async def _clear_proposals_on_dismiss(
    hub: Any,
    owner: Mapping[str, Any],
    capture_ids: Sequence[str],
    tombstone: Mapping[str, Any],
) -> None:
    """Clear any pending proposal fitted on the dismissed run (D-16, D-20, D-06).

    For every confirmed device: a merge-source proposal (``source == "merge"``)
    whose ``merge.fit_runs`` holds a pair matching the dismiss-run tombstone by the
    D-07 tolerance is discarded and its candidates returned with reason
    ``run_dismissed`` (D-06); a capture-source proposal (``source == "capture"``)
    whose ``capture_ids`` intersect the new tombstone's (of any target, D-04) is
    discarded. For the owner device only: a learning-source proposal
    (``(source or "learning") == "learning"``) whose ``trained_at`` is after the
    dismissed run's start is discarded. A proposal on any other device stays
    pending (D-20).
    """
    devices = getattr(hub, "devices", None)
    if devices is None:
        return
    dismissed_ids = {str(capture_id) for capture_id in capture_ids}
    owner_kind = str(owner.get("kind") or "")
    owner_id = str(owner.get("id") or "")
    for uuid in _confirmed_uuids(hub):
        record = devices.record(uuid)
        pending = record.get("pending_proposal") if isinstance(record, Mapping) else None
        if not isinstance(pending, Mapping):
            continue
        source = pending.get("source") or "learning"
        if source == "merge":
            merge = pending.get("merge")
            merge = merge if isinstance(merge, Mapping) else {}
            merge_step = merge.get("step_ms")
            if merge_step is None:
                merge_step = _effective_step_ms(hub)
            for pair in merge.get("fit_runs") or []:
                if not (isinstance(pair, (list, tuple)) and len(pair) >= 2):
                    continue
                if same_run(
                    pair[0],
                    pair[1],
                    tombstone["start_ms"],
                    tombstone["dur_s"],
                    tol_ms=d07_tolerance_ms(tombstone["step_ms"], merge_step),
                ):
                    # The Phase 13 D-16 diagnostic, then the D-02 return (no
                    # automatic re-refit).
                    await devices.async_discard_proposal(
                        uuid, reason="input_dismissed"
                    )
                    await hub.learning.async_return_merge_candidates(
                        uuid, "run_dismissed"
                    )
                    break
            continue
        if source == "capture":
            proposal_ids = {
                str(capture_id) for capture_id in (pending.get("capture_ids") or [])
            }
            if dismissed_ids & proposal_ids:
                await devices.async_discard_proposal(uuid, reason="input_dismissed")
            continue
        if owner_kind == "device" and owner_id == uuid:
            trained_ms = _iso_to_epoch_ms(pending.get("trained_at"))
            if trained_ms is not None and int(tombstone["start_ms"]) < trained_ms:
                await devices.async_discard_proposal(uuid, reason="input_dismissed")


def _confirmed_uuids(hub: Any) -> list[str]:
    """Every confirmed device's uuid, or an empty list without a device runtime."""
    devices = getattr(hub, "devices", None)
    if devices is None:
        return []
    out: list[str] = []
    for entry in devices.confirmed_entries():
        uuid = str(entry.get("device_uuid") or "")
        if uuid:
            out.append(uuid)
    return out


async def async_restore_occurrence(hub: Any, tombstone_id: str) -> None:
    """Restore one dismissed run by its tombstone id (DISM-04).

    Under :func:`_review_lock`, the tombstone is removed from the Store; the run
    returns to the target's evidence on the next read (after a stamped recompute
    that already excluded it, the run returns with the recompute the restore
    triggers, Plan 07). An unknown or already-restored id raises
    :class:`OccurrenceGone` and changes nothing. The buffer samples, the capture
    records and the plug sessions are never written (DISM-04).
    """
    async with _review_lock(hub):
        store = getattr(hub, "dismissals", None)
        if store is None:
            raise OccurrenceGone(f"Dismissal {tombstone_id} is not available")
        removed = await store.async_remove(str(tombstone_id))
        if not removed:
            raise OccurrenceGone(f"Dismissal {tombstone_id} is not available")
    # Plan 07 (DISM-02): the restore invalidated the target's stored evidence, so
    # refresh it in the background. Called after the review lock is released; the
    # hook defers itself while another job holds the single-flight slot.
    learning = getattr(hub, "learning", None)
    if learning is not None:
        await learning._async_maybe_evidence()


# ---------------------------------------------------------------------------
# Share rows (Phase 16, SHARE-01/SHARE-04): the one read model of what the
# Share page lists and the profile bundle contains.
# ---------------------------------------------------------------------------


def _share_category(artefact: Any) -> str:
    """The effective share category of an artefact, coerced into CATEGORIES.

    Plan 16-01: the learning LLM's category with source ``llm``; an unknown or
    foreign value is ``unknown``. A user override (Plan 16-09) is applied by
    :func:`share_rows`, never here.
    """
    category = artefact.get("category") if isinstance(artefact, Mapping) else None
    return category if isinstance(category, str) and category in CATEGORIES else "unknown"


def _share_counts(evidence: Any, state: str) -> tuple[int | None, int]:
    """``(n_runs, n_captured)`` of an evidence view: n_runs only when ready, else None."""
    if state != "ready" or not isinstance(evidence, Mapping):
        return None, 0
    n_runs = evidence.get("n_runs")
    n_captured = evidence.get("n_captured")
    return (
        n_runs if isinstance(n_runs, int) and not isinstance(n_runs, bool) else None,
        n_captured
        if isinstance(n_captured, int) and not isinstance(n_captured, bool)
        else 0,
    )


def _device_expect(uuid: str, status: str, signature_id: str) -> str:
    """The stale-guard token of a confirmed device row: its identity, not its content.

    The first ``TOKEN_LEN`` hex of the sha256 over the canonical JSON of
    ``{uuid, status, signature_id}``, so a refit between reading and writing a
    category never raises a spurious conflict.
    """
    payload = json.dumps(
        {"uuid": uuid, "status": status, "signature_id": signature_id},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:TOKEN_LEN]


def _candidate_share_category(hub: Any, cand: Mapping[str, Any]) -> tuple[str, str]:
    """``(category, category_source)`` of a candidate row (D-11, D-12, OQ13).

    Precedence: the review decision's valid ``category_override`` (source
    ``user``); else, for a row re-offered from an unconfirmed device record
    (found through :func:`_resolve_unconfirmed_uuid`, the helper the evidence
    view uses), that record's valid ``category_override`` (source ``user``);
    else the artefact's category coerced into ``CATEGORIES`` (source ``llm``). A
    malformed override at either place is ignored.
    """
    chosen = override_category(_decision_override(hub, str(cand.get("signature_id") or "")))
    if chosen is None and getattr(hub, "devices", None) is not None:
        dev_uuid = _resolve_unconfirmed_uuid(hub, cand)
        record = hub.devices.record(dev_uuid) if dev_uuid else None
        if isinstance(record, Mapping):
            chosen = override_category(record.get("category_override"))
    if chosen is not None:
        return chosen, "user"
    return _share_category(cand), "llm"


def share_rows(hub: Any, visible: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One row per visible candidate and per confirmed device: what a bundle holds.

    ``visible`` is the caller's single ``visible_candidates()`` read (it re-fits
    every capture preview on the event loop, so a caller reads it once). Reads
    only: no lock, no write, no job. Each row is ``{kind, id, name, category,
    category_source, n_runs, n_captured, expect, active_v}`` plus ``cand`` (the
    candidate dict) or ``uuid``. ``n_captured`` and ``active_v`` are internal
    (stale tokens only) and never reach the state view. Sorted by ``(category !=
    "unknown", casefolded name, kind, id)``.
    """
    rows: list[dict[str, Any]] = []
    for cand in visible:
        evidence, state = evidence_view(hub, cand=cand)
        n_runs, n_captured = _share_counts(evidence, state)
        category, category_source = _candidate_share_category(hub, cand)
        rows.append(
            {
                "kind": "candidate",
                "id": str(cand.get("signature_id") or ""),
                "name": hub.learning.display_name(cand),
                "category": category,
                "category_source": category_source,
                "n_runs": n_runs,
                "n_captured": n_captured,
                "expect": candidate_token(hub, cand),
                "active_v": None,
                "cand": cand,
            }
        )
    devices = getattr(hub, "devices", None)
    for entry in devices.confirmed_entries() if devices is not None else []:
        uuid = str(entry.get("device_uuid") or "")
        record = devices.record(uuid)
        if not uuid or record is None:
            continue
        artefact, active_v = devices.active_artefact_and_version(uuid)
        evidence, state = evidence_view(hub, dev_uuid=uuid)
        n_runs, n_captured = _share_counts(evidence, state)
        record_override = override_category(record.get("category_override"))
        rows.append(
            {
                "kind": "device",
                "id": uuid,
                "name": str(entry.get("label") or ""),
                "category": record_override or _share_category(artefact),
                "category_source": "user" if record_override else "llm",
                "n_runs": n_runs,
                "n_captured": n_captured,
                "expect": _device_expect(
                    uuid,
                    str(record.get("status") or ""),
                    str(record.get("signature_id") or ""),
                ),
                "active_v": active_v,
                "uuid": uuid,
            }
        )
    rows.sort(
        key=lambda r: (
            r["category"] != "unknown",
            str(r["name"]).casefold(),
            r["kind"],
            r["id"],
        )
    )
    return rows


async def async_set_share_category(
    hub: Any, kind: str, ident: str, category: str, expect: str
) -> None:
    """Confirm or change the category of one Share row (D-11, D-12, Plan 16-09).

    A confirm and a change are the same call: the category the row shows, or a
    new one; both store source ``user``. ``category`` outside ``CATEGORIES`` (or a
    ``kind`` other than ``candidate`` / ``device``) raises ``ValueError`` before
    anything is read or written. Under :func:`_review_lock`, taken exactly once:

    - ``candidate``: one ``visible_candidates()`` read and :func:`_guard`
      (``CandidateGone`` when it is no longer visible, ``StaleCandidate`` on a
      token mismatch), then ``ReviewStore.async_set_category``. The candidate
      token ignores the category, so a write never stales another row's token.
    - ``device``: the record must be confirmed (``CandidateGone``) and ``expect``
      must equal the :func:`share_rows` device token (``StaleCandidate``), then
      ``DeviceRuntime.async_set_category_override``. When the device's review
      decision already carries an override (copied at confirm, OQ4) the decision
      is updated too, so un-confirming the device later re-offers the row with the
      category the user last chose rather than the confirm-time one (T-16-27).
    """
    if not isinstance(category, str) or category not in CATEGORIES:
        raise ValueError("category must be one of the share categories")
    if kind not in ("candidate", "device"):
        raise ValueError("kind must be candidate or device")
    async with _review_lock(hub):
        if kind == "candidate":
            visible = hub.learning.visible_candidates()
            _guard(hub, ident, expect, visible)
            await hub.learning.review.async_set_category(ident, category)
            return
        record = hub.devices.record(ident)
        if record is None or record.get("status") != "confirmed":
            raise CandidateGone(f"Device {ident} is no longer confirmed")
        token = _device_expect(
            ident, str(record.get("status") or ""), str(record.get("signature_id") or "")
        )
        if token != expect:
            raise StaleCandidate(
                f"Device {ident} changed since it was read; reload and retry"
            )
        await hub.devices.async_set_category_override(ident, category)
        sig_id = str(record.get("signature_id") or "")
        if override_category(_decision_override(hub, sig_id)) is not None:
            await hub.learning.review.async_set_category(sig_id, category)


# ---------------------------------------------------------------------------
# The power-window consent (Phase 16, SHARE-03, D-14): one persisted option the
# panel command and the options-flow step both write through here.
# ---------------------------------------------------------------------------


def share_window_options(options: Mapping[str, Any], value: Any) -> dict[str, Any]:
    """The options with ``share_power_window`` set to ``value`` (a real bool only).

    A string such as ``"true"`` or an int is never coerced: it raises
    ``ValueError`` (the panel maps it to ``invalid_request``), so the consent can
    only ever be set by an explicit boolean. Every other option key is kept.
    """
    if not isinstance(value, bool):
        raise ValueError("share_power_window must be a boolean")
    return {**options, CONF_SHARE_WINDOW: value}


async def async_set_share_window(hub: Any, value: Any) -> None:
    """Persist the power-window consent (D-14); the one backend of both surfaces.

    Under :func:`_review_lock` it merges the value into the entry options and
    writes them only when the stored value is not already that real bool (an
    absent option reads ``False`` and stays absent on a ``False`` write; a stored
    non-bool such as ``"true"`` is rewritten to the real bool, which heals it).
    It never reloads the entry: ``async_update_entry`` fires the entry's update
    listener like any options save, and that listener leaves learning alone for
    a share-window-only change (``__init__``).
    """
    async with _review_lock(hub):
        options = hub.entry.options
        new_options = share_window_options(options, value)
        if options.get(CONF_SHARE_WINDOW, False) is value:
            return
        hub.hass.config_entries.async_update_entry(hub.entry, options=new_options)
