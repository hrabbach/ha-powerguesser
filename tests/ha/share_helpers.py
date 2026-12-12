"""Setup harness for the share (profile bundle) tests (Phase 16, Plan 16-01).

Loads the entry over a synthetic buffer and seeds the rows a Share page lists:
two visible candidates (one switched with per-phase ``phase_share``, one program
with a compiled session holding a nested terminal fall box) whose evidence is
ready with occurrences inside the buffer, and one candidate confirmed as a
device. Every row has a seeded name, one run is a user capture labelled
"Canary Plug Label", and the helper returns every seeded string so a test can
grep the downloaded bytes for it (D-10).
"""

from __future__ import annotations

import copy
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant

from custom_components.powerguesser.const import BUFFER_DIR, BUFFER_FILE
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from custom_components.powerguesser.engine.reader import gross_bounds, open_readonly
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec

DAY_MS = 86_400_000
HOUR_MS = 3_600_000

NAME_SWITCHED = "Seed Alpha Kettle"
NAME_PROGRAM = "Seed Beta Washer"
NAME_DEVICE = "Seed Gamma Heater"
CAPTURE_LABEL = "Canary Plug Label"
SIG_SWITCHED = "sig-share-a"
SIG_PROGRAM = "sig-share-prog"
SIG_DEVICE = "sig-share-dev"

PHASE_SHARE = {"l1": [0.5, 0.6], "l2": [0.1234, 0.2], "l3": [0.0, 0.1]}
TERMINAL_FALL = {"lo": -210.0, "p50": -150.0, "hi": -100.0}


def _box(lo: float, p50: float, hi: float) -> dict[str, float]:
    return {"lo": lo, "p50": p50, "hi": hi}


def pin_grid(entry: Any) -> None:
    """Pin a 30 s effective grid so the learner's channel context is usable."""
    enabled, disabled = gate(30.0, False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=30.0,
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


def ready_evidence(starts: list[int], *, tz: str = "UTC") -> dict[str, Any]:
    """A current-version (ready) stored-evidence dict for the given run starts."""
    zone = ZoneInfo(tz)
    ordered = sorted(starts, reverse=True)
    counts = [[0] * 24 for _ in range(7)]
    for start in ordered:
        local = datetime.fromtimestamp(start / 1000.0, zone)
        counts[local.weekday()][local.hour] += 1
    n = len(ordered)
    return {
        "v": EVIDENCE_VERSION,
        "source": "refresh",
        "computed_at": "2026-12-08T00:00:00+00:00",
        "n_runs": n,
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": min(ordered) if ordered else None,
        "last_ms": max(ordered) if ordered else None,
        "window": {"start_ms": min(ordered), "end_ms": max(ordered), "observed_days": 3, "n_days": 3},
        "occurrences": [
            {
                "start_ms": start,
                "dur_s": 180.0,
                "step_w": 2000.0,
                "energy_wh": 100.0,
                "phase": "l1",
            }
            for start in ordered
        ],
        "rhythm": None,
        "heat": {"tz": tz, "counts": counts},
        "profile": {
            "step_w": {"p10": 1900.0, "p50": 2000.0, "p90": 2100.0},
            "dur_s": {"p10": 170.0, "p50": 180.0, "p90": 190.0},
            "wh_per_run": 100.0,
            "wh_per_day": 100.0 * n / 3.0,
            "phase": "l1",
            "phase_available": True,
        },
        "hints": [],
    }


def switched_candidate(sig_id: str, label: str) -> dict[str, Any]:
    """A switched candidate whose state carries per-phase ``phase_share`` (OQ7)."""
    cand = make_switched_candidate(sig_id, label, rise_w=2000.0)
    cand["states"][0]["phase_share"] = copy.deepcopy(PHASE_SHARE)
    cand["fingerprint"] = {"kind": "switched", "states": [copy.deepcopy(cand["states"][0])]}
    return cand


def program_candidate(sig_id: str, label: str) -> dict[str, Any]:
    """A program candidate with a compiled session (stages and a nested terminal box)."""
    cand = make_switched_candidate(sig_id, label, rise_w=2000.0, kind="program")
    cand["session"] = {
        "energy_wh": _box(400.0, 500.0, 600.0),
        "dur_s": _box(3000.0, 3600.0, 4200.0),
        "n_segments": _box(3.0, 4.0, 5.0),
        "stages": [
            {
                "name": "s1",
                "level_w": _box(1900.0, 2000.0, 2100.0),
                "entry_w": _box(1800.0, 2000.0, 2200.0),
                "dur_s": _box(600.0, 900.0, 1200.0),
                "optional": False,
            },
            {
                "name": "s2",
                "level_w": _box(100.0, 150.0, 200.0),
                "entry_w": _box(-1900.0, -1850.0, -1800.0),
                "dur_s": _box(300.0, 600.0, 900.0),
                "optional": True,
            },
        ],
        "terminal": {"fall_w": dict(TERMINAL_FALL)},
    }
    return cand


def capture_record(capture_id: str, kind: str, ident: str, rise_ms: int) -> dict[str, Any]:
    """A done capture record resolving to a target; its label is the canary."""
    return {
        "capture_id": capture_id,
        "mode": "window",
        "state": "done",
        "target_kind": kind,
        "target_id": ident,
        "new_device_name": None,
        "label": CAPTURE_LABEL,
        "press_start_ts": None,
        "press_stop_ts": None,
        "window_start_ms": rise_ms,
        "window_end_ms": rise_ms + 600_000,
        "created_at": "2026-11-21T20:00:00+00:00",
        "resolved_at": "2026-11-21T20:00:00+00:00",
        "reassigned_at": None,
        "reason_code": None,
        "gap_flagged": False,
        "result": {
            "verdict": "clean",
            "rise_ms": rise_ms,
            "fall_ms": rise_ms + 180_000,
            "step_w": 2000.0,
            "dur_s": 180.0,
            "energy_wh": 100.0,
            "grid_s": 30,
        },
        "features": None,
        "trace": None,
        "holdout_excluded": False,
        "holdout_window_ms": [rise_ms, rise_ms + 600_000],
        "replay": None,
    }


def buffer_last_ms(hass: HomeAssistant) -> int:
    """The last gross sample of the synthetic buffer."""
    conn = open_readonly(hass.config.path(BUFFER_DIR, BUFFER_FILE))
    try:
        bounds = gross_bounds(conn)
    finally:
        conn.close()
    assert bounds is not None, "synth buffer has no gross samples"
    return int(bounds[1])


def seed_distinct_runs(hass: HomeAssistant, entry: Any) -> dict[str, list[int]]:
    """Give every target its own run starts and run durations (Plan 16-07).

    The three rows of ``async_setup_share`` share their run starts and values, and
    a dismissal tombstone matches a run of any target (D-04 global), so a test that
    dismisses one run could not tell the targets apart. Each target here gets six
    runs on its own 5 h grid, offset by 0, 2 and 3 hours, and run ``i`` (newest
    first) lasts ``base + 10 * i`` seconds with ``base`` 100, 300 and 500, so a run
    is identified in the bundle by its duration alone. Returns the run starts
    (ascending) per target key: ``SIG_SWITCHED``, ``SIG_PROGRAM`` and ``"device"``.
    """
    hub = entry.runtime_data
    base = buffer_last_ms(hass) - 3 * DAY_MS
    plan = {
        SIG_SWITCHED: (0, 100.0),
        SIG_PROGRAM: (2 * HOUR_MS, 300.0),
        "device": (3 * HOUR_MS, 500.0),
    }
    starts_by: dict[str, list[int]] = {}
    evidence_by: dict[str, dict[str, Any]] = {}
    for key, (offset, dur_base) in plan.items():
        starts = [base + offset + i * 5 * HOUR_MS for i in range(6)]
        evidence = ready_evidence(starts)
        for rank, occurrence in enumerate(evidence["occurrences"]):
            occurrence["dur_s"] = dur_base + 10.0 * rank
        starts_by[key] = starts
        evidence_by[key] = evidence
    for sig_id in (SIG_SWITCHED, SIG_PROGRAM):
        live = next(c for c in hub.learning.candidates if c["signature_id"] == sig_id)
        live["evidence"] = evidence_by[sig_id]
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    hub.learning._device_evidence[uuid] = evidence_by["device"]
    return starts_by


def bundle_refs(hub: Any) -> dict[str, str]:
    """The bundle signature ref of each seeded target, as the builder assigns it.

    Targets sort by ``(kind, order token)`` and the ref is ``s`` plus the 1-based
    position. Keys: ``SIG_SWITCHED``, ``SIG_PROGRAM`` and ``SIG_DEVICE`` (the
    confirmed device, keyed by its signature id).
    """
    from custom_components.powerguesser import share

    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    targets = [
        ("candidate", share._order_token("candidate", SIG_SWITCHED), SIG_SWITCHED),
        ("candidate", share._order_token("candidate", SIG_PROGRAM), SIG_PROGRAM),
        ("device", share._order_token("device", uuid), SIG_DEVICE),
    ]
    targets.sort(key=lambda t: (t[0], t[1]))
    return {key: f"s{index + 1:03d}" for index, (_k, _o, key) in enumerate(targets)}


async def async_build_bundle(hass: HomeAssistant, entry: Any, client: Any) -> dict[str, Any]:
    """Build over the manager, download through the admin view and return the bundle JSON.

    Returns ``{"build_id", "text", "bundle"}``: the decompressed text and its
    parsed JSON, read back through ``/api/powerguesser/export`` so the view and
    the build id hash check are on the path.
    """
    import gzip
    import hashlib
    import json

    share_mgr = entry.runtime_data.share
    await share_mgr.async_start_build()
    await share_mgr.async_wait_build()
    await hass.async_block_till_done()
    manifest = share_mgr.latest_manifest()
    assert manifest is not None, "the build produced no manifest"
    build_id = str(manifest["build_id"])
    resp = await client.get(f"/api/powerguesser/export/{build_id}")
    assert resp.status == 200
    body = await resp.read()
    assert hashlib.sha256(body).hexdigest() == build_id
    text = gzip.decompress(body).decode("utf-8")
    return {"build_id": build_id, "text": text, "bundle": json.loads(text)}


_WS_IDS: dict[int, int] = {}


async def ws_send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    """Send one websocket message with the next id of this connection; return the answer.

    HA requires strictly increasing message ids per connection, so the counter is
    kept per connection here and every share test file goes through this helper.
    """
    ident = _WS_IDS.get(id(ws), 0) + 1
    _WS_IDS[id(ws)] = ident
    await ws.send_json({"id": ident, **message})
    return await ws.receive_json()


async def async_give_upload_consent(
    hass: HomeAssistant, ws_client: Any, *, host: str | None = None
) -> dict[str, Any]:
    """Give the upload consent as the panel does: occupants true plus the echoed versions.

    ``host`` defaults to the host of the default endpoint. Returns the answer's
    ``result`` (``{"ok": True, "upload": ...}``); asserts the write succeeded.
    """
    from yarl import URL

    from custom_components.powerguesser.const import (
        CONSENT_TEXT_VERSION,
        DEFAULT_UPLOAD_ENDPOINT,
    )
    from custom_components.powerguesser.engine.export.schema import SCHEMA_VERSION

    answer = await ws_send(
        ws_client,
        {
            "type": "powerguesser/share/upload_consent",
            "occupants": True,
            "consent_text_version": CONSENT_TEXT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "host": host if host is not None else URL(DEFAULT_UPLOAD_ENDPOINT).host,
        },
    )
    assert answer["success"], answer
    assert answer["result"]["ok"] is True, answer
    return answer["result"]


async def async_dismiss_run(
    hub: Any, target_kind: str, target_id: str, start_ms: int
) -> dict[str, Any]:
    """Dismiss one run through the review action (the path the panel takes)."""
    from custom_components.powerguesser import review_actions

    return await review_actions.async_dismiss_occurrence(hub, target_kind, target_id, start_ms)


async def async_dismiss_capture(hub: Any, capture_id: str, start_ms: int, dur_s: float) -> None:
    """Dismiss one capture (and only it) by id, the way a capture dismissal is stored."""
    await hub.dismissals.async_add(
        {"start_ms": start_ms, "dur_s": dur_s, "step_ms": 30_000, "capture_ids": [capture_id]}
    )


def sig_runs(bundle: dict[str, Any], ref: str) -> list[dict[str, Any]]:
    """Every run of the bundle that belongs to signature ``ref``."""
    return [r for r in bundle["runs"] if r["sig"] == ref]


def signature(bundle: dict[str, Any], ref: str) -> dict[str, Any]:
    """The bundle signature with ref ``ref``."""
    return next(s for s in bundle["signatures"] if s["ref"] == ref)


async def async_setup_share(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
    n_candidates: int | None = None,
) -> tuple[Any, list[str]]:
    """Load the entry over a synth buffer and seed the Share rows.

    Returns ``(entry, seeded)`` where ``seeded`` lists every name, label, id and
    entity id the bundle must never contain.

    ``n_candidates`` (Plan 16-07) seeds that many visible candidates instead of
    the default two (the switched and the program one first, then switched
    candidates with every fifth a program one), each with 25 runs two hours
    apart inside the buffer; the confirmed device row stays and has 25 runs too.
    The default (None) is the unchanged three-row setup with six runs per row.
    """
    candidates = [
        switched_candidate(SIG_SWITCHED, NAME_SWITCHED),
        program_candidate(SIG_PROGRAM, NAME_PROGRAM),
    ]
    extra_names: list[str] = []
    for i in range(2, max(2, int(n_candidates)) if n_candidates is not None else 2):
        sig_id, name = f"sig-bulk-{i:02d}", f"Bulk Candidate {i:02d}"
        build = program_candidate if i % 5 == 0 else switched_candidate
        candidates.append(build(sig_id, name))
        extra_names += [sig_id, name]
    candidates.append(make_switched_candidate(SIG_DEVICE, NAME_DEVICE, rise_w=2000.0))
    seed_candidates(hass_storage, candidates)
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    entry = await async_setup_via_flow(hass)
    pin_grid(entry)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22))
    await hass.async_block_till_done()
    hub = entry.runtime_data

    base = buffer_last_ms(hass) - 3 * DAY_MS
    if n_candidates is None:
        starts = [base + i * 5 * HOUR_MS for i in range(6)]
    else:
        starts = [base + i * 2 * HOUR_MS for i in range(25)]
    for cand in candidates:
        live = next(
            c for c in hub.learning.candidates if c["signature_id"] == cand["signature_id"]
        )
        live["evidence"] = ready_evidence(starts)

    await async_confirm_candidate(hass, entry, SIG_DEVICE, NAME_DEVICE)
    await hass.async_block_till_done()
    uuid = hub.devices.device_for_signature(SIG_DEVICE)
    assert uuid is not None
    hub.learning._device_evidence[uuid] = ready_evidence(starts)
    # One user capture of the switched candidate's first run: carries the canary label.
    hub.captures._records.append(capture_record("cap-share-1", "candidate", SIG_SWITCHED, starts[0]))

    seeded = [
        NAME_SWITCHED,
        NAME_PROGRAM,
        NAME_DEVICE,
        CAPTURE_LABEL,
        SIG_SWITCHED,
        SIG_PROGRAM,
        SIG_DEVICE,
        uuid,
        "sensor.grid_power",
        "sensor.washer_power",
        *extra_names,
    ]
    return entry, seeded
