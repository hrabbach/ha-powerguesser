#!/usr/bin/env python3
"""Seed the throwaway dev Home Assistant config for the plan 11-08 end-to-end checks.

Runs INSIDE the Home Assistant image (``docker run --entrypoint python3``) with the
dev config directory mounted read-write at ``<config>`` and this repository mounted
read-only at ``/repo``. It writes, once, the whole state the panel reads:

* 40 days of synthetic buffer up to now (covering the 2026-10-25 DST fall-back),
  through the integration's own ``BufferDB`` and the learner's ``fill_buffer``;
* three candidates (two switched, one program) whose stored evidence is a **v1**
  dict, so the D-08 upgrade path is exercised: the container's evidence refresh
  recomputes them to v2 with ``heat`` after start;
* three confirmed devices: one class-holdout, one validated by a passing plug
  session with no report, one unvalidated carrying only a learning-split figure;
* an ``ok`` validation report (``--report`` rewrites only the report store).

Usage::

    python3 /repo/frontend/dev/ha/seed.py <config_dir> [--report none|refused|not_passed|passed] [--report-only]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from custom_components.powerguesser.engine.learning.artefact import (  # noqa: E402
    SignatureArtefact,
)


def _load_fixture(name: str, relative: str):
    """Load a tests/fixtures module by file path.

    The HA image ships a pip-installed top-level ``tests`` package, which beats
    this repository's ``tests`` namespace package on sys.path, so the fixtures
    cannot be imported as ``tests.fixtures.*`` inside the container.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(name, REPO / relative)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_synth = _load_fixture("pgdev_synth", "tests/fixtures/learning/synth.py")
SynthSpec = _synth.SynthSpec
build_buffer = _synth.build_buffer
_programs = _load_fixture("pgdev_programs", "tests/fixtures/programs.py")
program_artefact = _programs.program_artefact

DAYS = 40
GRID_S = 30
PRIMARY_CLASS = "switched_1.5_3kw_1_level"
KETTLE_RISE_W = 2000.0


# --------------------------------------------------------------------------- #
# Store helpers (the exact HA Store on-disk shape)
# --------------------------------------------------------------------------- #
def _store(path: Path, key: str, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"version": 1, "minor_version": 1, "key": key, "data": data},
            indent=2,
        ),
        encoding="utf-8",
    )


def _candidate(sig_id: str, label: str, kind: str = "switched", rise_w: float = KETTLE_RISE_W) -> dict:
    box = {"lo": rise_w * 0.9, "p50": rise_w, "hi": rise_w * 1.1}
    dur_box = {"lo": 60.0, "p50": 180.0, "hi": 400.0}
    state = {
        "name": "on",
        "rise_w": box,
        "fall_w": box,
        "dur_s": dur_box,
        "plateau_w": box,
        "phase_share": None,
    }
    cand = {
        "schema_version": 1,
        "signature_id": sig_id,
        "kind": kind,
        "label": label,
        "category": "appliance",
        "extraction": {
            "grid_s": GRID_S,
            "edge_threshold_w": 120.0,
            "merge_samples": 2,
            "pair_tol": 0.25,
        },
        "states": [state],
        "session": None,
        "time_prior": {"hour": [1 / 24] * 24, "dow": [1 / 7] * 7},
        "constraints": {"max_concurrent": 1},
        "provenance": {},
        "scores": {
            "train": {"share": 0.05, "n": 20},
            "val": {"share": 0.045, "n": 10},
            "validated": True,
            "conflicts": 0,
        },
    }
    cand["fingerprint"] = SignatureArtefact.from_dict(cand).fingerprint()
    return cand


def _program_candidate(sig_id: str, label: str) -> dict:
    """A valid program candidate (a dishwasher-like stage template)."""
    cand = program_artefact(
        sig_id,
        [(2000.0, 30), (200.0, 80), (500.0, 10)],
        grid_s=GRID_S,
        session_energy_wh=(400.0, 700.0, 900.0),
        session_dur_s=(1800.0, 2580.0, 3200.0),
    )
    cand["label"] = label
    cand["scores"] = {
        "train": {"share": 0.04, "n": 12},
        "val": {"share": 0.035, "n": 6},
        "validated": True,
        "conflicts": 0,
    }
    cand["fingerprint"] = SignatureArtefact.from_dict(cand).fingerprint()
    return cand


def _v1_evidence(starts: list[int], dur_s: float = 180.0) -> dict:
    """A v1 (pre-heatmap) evidence dict, so the refresh recomputes it once."""
    if not starts:
        starts = [0]
    return {
        "v": 1,
        "n_runs": len(starts),
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": min(starts),
        "last_ms": max(starts),
        "window": {"observed_days": DAYS, "n_days": DAYS},
        "occurrences": [
            {"start_ms": s, "dur_s": dur_s, "step_w": KETTLE_RISE_W, "energy_wh": 60.0}
            for s in starts
        ],
        "rhythm": None,
        "profile": None,
        "hints": [],
        "computed_at": "2026-11-01T00:00:00+00:00",
    }


def _device_record(name: str, sig_id: str, artefact: dict, validation: dict | None = None,
                   vep: float | None = None, basis: str | None = None) -> dict:
    scores = dict(artefact["scores"])
    if vep is not None:
        scores["validation_error_pct"] = vep
    if basis is not None:
        scores["validation_basis"] = basis
    return {
        "name": name,
        "signature_id": sig_id,
        "aliases": [],
        "kind": artefact["kind"],
        "preview": False,
        "status": "confirmed",
        "retired_into": None,
        "subentry_id": None,
        "versions": [
            {
                "v": 1,
                "artefact": artefact,
                "trained_at": "2026-11-16T12:00:00+00:00",
                "scores": scores,
                "accepted_at": "2026-11-16T12:00:00+00:00",
                "source": "learning",
            }
        ],
        "active_v": 1,
        "pending_proposal": None,
        "created_at": "2026-11-16T12:00:00+00:00",
        "alias_artefacts": {},
        "pending_refit": False,
        "last_refit": None,
        "validation": validation or {},
    }


# --------------------------------------------------------------------------- #
# Report shapes
# --------------------------------------------------------------------------- #
def _passing_class() -> dict:
    return {
        "class": PRIMARY_CLASS,
        "peers": 3,
        "passing": 2,
        "median_error_pct": 11.0,
        "max_error_pct": 20.0,
        "median_nde": 0.25,
        "median_mae_w": 180.0,
        "median_baseline_nde": 0.4,
        "n_events": 30,
        "peer_entities": ["sensor.grid_power"],
        "passes": True,
    }


def _report(kind: str, session_uuid: str) -> dict | None:
    """The stored latest report for the four --report states."""
    base = {
        "status": "ok",
        "reason": None,
        "generated_at": "2026-11-28T03:00:00+00:00",
        "train_cutoff": "2026-11-10T00:00:00+00:00",
        "train_cutoff_ms": 1_794_268_800_000,  # 2026-11-10T00:00:00+00:00
        "holdout": {
            "start": "2026-11-21T00:00:00+00:00",
            "end": "2026-11-28T00:00:00+00:00",
            "start_ms": 1_795_219_200_000,  # 2026-11-21T00:00:00+00:00
            "end_ms": 1_795_824_000_000,  # 2026-11-28T00:00:00+00:00
        },
        "thresholds": {
            "min_usable_days": 21.0,
            "min_covered_holdout_days": 7.0,
            "min_events_figure": 8,
            "min_events_pass": 8,
            "max_device_error_pct": 30.0,
            "class_min_passing": 2,
            "class_max_median_pct": 25.0,
            "class_max_peer_pct": 40.0,
        },
        "classes": [_passing_class()],
        "devices": [{"passes": True}, {"passes": False}],
        "refusals": [],
        "not_discovered": [],
        "sessions": [
            {
                "session_id": "sess-washer",
                "device_uuid": session_uuid,
                "artefact_v": 1,
                "passes": True,
                "energy_error_pct": 6.0,
                "window_start": "2026-11-03T00:00:00+00:00",
                "window_end": "2026-11-18T00:00:00+00:00",
            }
        ],
    }
    if kind == "none":
        return None
    if kind == "refused":
        return {
            "status": "refused",
            "reason": "insufficient_data",
            "generated_at": "2026-11-28T03:00:00+00:00",
            "classes": [],
            "devices": [],
            "refusals": [],
            "not_discovered": [],
        }
    if kind == "not_passed":
        base["classes"] = []
        base["devices"] = [{"passes": False}]
        base["sessions"] = []
        return base
    return base


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def _new_uuid(sig_id: str) -> str:
    import hashlib

    return hashlib.md5(f"pgdev-{sig_id}".encode()).hexdigest()


def _add_device_subentries(config: Path, devices: list[tuple[str, str, str]]) -> None:
    """Add the device subentries the startup reconcile links the records to.

    A confirmed device record whose subentry is gone is un-confirmed at load
    (D-05), so the seed must register one ``device`` subentry per record, with
    ``unique_id`` = the device uuid (the reconcile's by-unique-id link). The
    config entry exists already (the harness adds the integration before
    seeding) and Home Assistant is stopped while this runs.
    """
    import hashlib

    path = config / ".storage" / "core.config_entries"
    store = json.loads(path.read_text(encoding="utf-8"))
    entries = store.get("data", {}).get("entries", [])
    entry = next((e for e in entries if e.get("domain") == "powerguesser"), None)
    if entry is None:
        raise RuntimeError("no powerguesser config entry to add subentries to")
    subentries = entry.setdefault("subentries", [])
    have = {s.get("unique_id") for s in subentries}
    for uuid, name, sig_id in devices:
        if uuid in have:
            continue
        subentries.append(
            {
                "data": {
                    "device_uuid": uuid,
                    "name": name,
                    "signature_id": sig_id,
                },
                "subentry_id": hashlib.md5(f"pgdev-sub-{uuid}".encode()).hexdigest(),
                "subentry_type": "device",
                "title": name,
                "unique_id": uuid,
            }
        )
    path.write_text(json.dumps(store, indent=2), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("config_dir")
    ap.add_argument("--report", default="passed",
                    choices=["none", "refused", "not_passed", "passed"])
    ap.add_argument("--report-only", action="store_true",
                    help="rewrite only the report store (any --report state)")
    args = ap.parse_args()

    config = Path(args.config_dir).resolve()
    storage = config / ".storage"
    report_kind = args.report

    # UUIDs for the three confirmed devices.
    uuid_a = _new_uuid("sig-kettle")      # class holdout
    uuid_b = _new_uuid("sig-washer")      # plug session
    uuid_c = _new_uuid("sig-dishwasher")  # unvalidated split

    # -- the report store alone (a later --report rewrites nothing else) --------
    _store(
        storage / "powerguesser.validation",
        "powerguesser.validation",
        {
            "report": _report(report_kind, uuid_b),
            "plug_classes": {},
        },
    )
    if args.report_only:
        print(json.dumps({"seeded": "report-only", "report": report_kind}))
        return 0

    # -- buffer: 40 days up to now, with one NULL gap --------------------------
    # The buffer is built fresh at a container-local path and then copied over
    # the config's buffer: opening the HA container's WAL database from a second
    # container SIGBUSes on the Docker Desktop file share (the -shm recovery),
    # while a fresh container-local WAL database is fine and HA opens the copied,
    # checkpointed file cleanly.
    import shutil
    import sqlite3
    import tempfile

    end_ms = int(time.time() * 1000) // (GRID_S * 1000) * (GRID_S * 1000)
    spec = SynthSpec(days=DAYS, washer=True, spikes=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="pg-seed-"))
    tmp_db = tmp_dir / "buffer.sqlite"
    data = build_buffer(tmp_db, spec, end_ms)
    channel_ids = data.channel_ids

    # One NULL gap: blank a 20-minute window of the grid channel mid-buffer.
    grid_ch = channel_ids.get("sensor.grid_power")
    if grid_ch is not None:
        gap_start = end_ms - 20 * 86_400_000
        gap_end = gap_start + 20 * 60 * 1000
        conn = sqlite3.connect(str(tmp_db))
        try:
            conn.execute(
                "UPDATE samples SET w = NULL WHERE ch = ? AND ts >= ? AND ts < ?",
                (grid_ch, gap_start, gap_end),
            )
            conn.commit()
        finally:
            conn.close()

    kettle_starts = [int(s) for s, _e in data.kettle_runs][-25:]

    # Replace the config's buffer with the freshly seeded one.
    buffer_dir = config / "powerguesser"
    buffer_dir.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        stale = buffer_dir / f"buffer.sqlite{suffix}"
        if stale.exists():
            stale.unlink()
    shutil.copyfile(tmp_db, buffer_dir / "buffer.sqlite")
    shutil.rmtree(tmp_dir, ignore_errors=True)

    # -- candidates: two switched + one program, each carrying v1 evidence -----
    c_kettle = _candidate("sig-kettle", "Kettle")
    c_kettle["evidence"] = _v1_evidence(kettle_starts)
    c_washer = _candidate("sig-washer", "Washer")
    c_washer["evidence"] = _v1_evidence(kettle_starts[:10])
    c_dish = _program_candidate("sig-dishwasher", "Dishwasher")
    c_dish["evidence"] = _v1_evidence(kettle_starts[:5], dur_s=2400.0)

    _store(
        storage / "powerguesser.candidates",
        "powerguesser.candidates",
        {
            "run_id": "run-dev-seed",
            "created": "2026-11-16T12:00:00Z",
            "window_end_ms": end_ms,
            "validated": True,
            "candidates": [c_kettle, c_washer, c_dish],
        },
    )

    # -- devices: class holdout, plug session, unvalidated split ---------------
    dev_a = _device_record(
        "Kettle", "sig-kettle", c_kettle, validation={"class": PRIMARY_CLASS}
    )
    dev_b = _device_record(
        "Washer",
        "sig-washer",
        c_washer,
        validation={
            "session": {
                "session_id": "sess-washer",
                "artefact_v": 1,
                "passes": True,
                "revoked": None,
                "energy_error_pct": 6.0,
                "window_start": "2026-11-03T00:00:00+00:00",
                "window_end": "2026-11-18T00:00:00+00:00",
            }
        },
    )
    dev_c = _device_record(
        "Dishwasher", "sig-dishwasher", c_dish, vep=3.2, basis="learning_split"
    )

    _store(
        storage / "powerguesser.devices",
        "powerguesser.devices",
        {
            "devices": {
                uuid_a: dev_a,
                uuid_b: dev_b,
                uuid_c: dev_c,
            }
        },
    )

    # The startup reconcile un-confirms a record whose subentry is gone, so the
    # seed registers one device subentry per record (unique_id = the uuid).
    _add_device_subentries(
        config,
        [
            (uuid_a, "Kettle", "sig-kettle"),
            (uuid_b, "Washer", "sig-washer"),
            (uuid_c, "Dishwasher", "sig-dishwasher"),
        ],
    )

    print(
        json.dumps(
            {
                "seeded": True,
                "config": str(config),
                "end_ms": end_ms,
                "kettle_runs": len(data.kettle_runs),
                "channels": list(channel_ids),
                "devices": {"kettle": uuid_a, "washer": uuid_b, "dishwasher": uuid_c},
                "report": report_kind,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
