"""Learning worker process orchestrator and stage execution."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Any

try:
    import resource
except ImportError:
    resource = None

import numpy as np

from .artefact import SignatureArtefact, _grid_s, detection_differs
from .compile import MIN_TRAIN_EPISODES, compile_proposal, fit_state_boxes
from .digest import (
    build_digest,
    canonical_json,
    dbscan,
    session_features,
    switched_features,
)
from .episodes import (
    PLUG_GAP_S,
    PLUG_ON_W,
    compute_features,
    detect_edges_spanned,
    edge_threshold,
    extract_sessions,
    pair_switched,
    plug_sessions,
    suppress_alignment_artefacts_spanned,
)
from .evidence import build_evidence
from .identity import match_identities
from . import tombstones
from .score import GATE_BASIS, ReplayResult, accept, block_score, gate_proposal, replay, scorecard
from .series import load_residual
from .split import (
    MIN_DAY_COVERAGE,
    block_of,
    calendar_holdout_start,
    data_days,
    split_days,
)
from ..detect.online import compile_model
from ..detect.replay import replay_online, validation_error_pct
from ..reader import grid_len
from ..capture.constants import ANCHOR_TOL_STEPS, HOLDOUT_PAD_STEPS
from ..capture.exclusion import holdout_exclusion_mask
from ..validation import overlap as overlap_metrics
from ..validation.constants import (
    LINK_MIN_OVERLAP,
    MERGE_AB_CONFLICT_ALLOWANCE,
    MERGE_MULTIMODAL_BAND,
    MERGE_RETENTION_MIN_PCT,
    MIN_COVERED_HOLDOUT_DAYS,
    MIN_USABLE_DAYS,
    OVERLAP_MIN_TICKS,
    SHADOW_HOLDOUT_DAYS,
    SHADOW_MAX_AGE_DAYS,
)
from ..validation.drift import SHIPPED_RESIDUAL_RULE
from ..validation.link import assign_links, jaccard, on_mask
from ..validation.metrics import baseline, energy_error_pct, mae, nde
from ..validation.report import assemble_report, assemble_sessions

# DET-02 (this plan): the shadow artefact kinds the validate stage MEASURES.
# A switched and a program shadow artefact are replayed together over the
# gross residual and judged by the unchanged P5 bars (D-24); a link of any
# other kind is reported as an unsupported_kind refusal (D-03), never dropped.
# assemble_report applies the same vocabulary on its side.
MEASURED_KINDS: tuple[str, ...] = ("switched", "program")

STAGES: tuple[str, ...] = (
    "extract",
    "compile_score",
    "rescore",
    "refit",
    # Plan 09-05 (CAP-13, D-09): refit a confirmed device from its captured runs,
    # judged by the same capture-excluded D-17 gate path.
    "capture_refit",
    # Plan 26-14 (DET-07, D-23): offer a legacy phase-gated confirmed device its
    # corrected phase ranges, judged by the same capture-free D-17 gate path.
    "range_refit",
    "validate",
    "validate_sessions",
    "shadow_link",
    # Plan 07-03 (D-10): the pre-upgrade evidence refresh, driven by the
    # supervisor's single-flight hook (Plan 07-04). main() uses STAGES as its
    # argparse choices, so the entry here is what makes the CLI accept it.
    "evidence",
    # Phase 15 (Plan 15-01, D-04/D-08/D-12): the history back-fill replay. LAST
    # entry so the documented stage sequence in docs/ARCHITECTURE.md ends with it.
    "backfill",
    # Phase 16 (Plan 16-01, D-05): the profile bundle build. LAST entry (after
    # backfill): the only producer of bundle bytes, run niced in the worker so
    # the gzip + trace reads never touch the HA event loop.
    "bundle",
)

# Plan 06-09 (REV-04): synthetic plug-line keys start at this base so they can
# never collide with real buffer channel ids (SQLite rowids of a small channels
# table). learning.py builds the same keys and _plug_names maps them to labels.
SESSION_KEY_BASE = 1_000_000


def _write_atomic(target_path: Path, data: bytes) -> None:
    """Write data to target_path atomically using a temporary file in the same directory.

    The temp name carries the pid, so two workers writing the same stage dir never
    share (and steal) one temp file (WR-08).
    """
    tmp_path = target_path.with_name(f"{target_path.name}.{os.getpid()}.tmp")
    with open(tmp_path, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)


def _file_matches(path: Path, size: int, sha256: str) -> bool:
    """True when ``path`` holds exactly ``size`` bytes hashing to ``sha256``.

    Size first (cheap), then the hash; any ``OSError`` reads as a mismatch.
    """
    try:
        if path.stat().st_size != size:
            return False
        return hashlib.sha256(path.read_bytes()).hexdigest() == sha256
    except OSError:
        return False


def _write_atomic_npz(target_path: Path, arrays: Mapping[str, np.ndarray]) -> None:
    """Write numpy arrays to target_path atomically using a temporary file in the same directory."""
    tmp_path = target_path.with_name(f"{target_path.name}.{os.getpid()}.tmp")
    with open(tmp_path, "wb") as f:
        np.savez(f, **arrays)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)


def residual_energy_wh(
    r: np.ndarray,
    start_ms: int,
    step_ms: int,
    day_bounds_ms: Sequence[int],
    days: Sequence[int],
) -> float:
    """Positive residual energy (Wh) over the samples of the given whole days.

    This is the digest's residual definition and the denominator of every candidate share
    and of S, so "% of residual energy" means what the digest means (WR-12).
    """
    if len(r) == 0 or not days:
        return 0.0
    day_idx = np.searchsorted(
        np.array(day_bounds_ms, dtype=np.int64),
        start_ms + np.arange(len(r), dtype=np.int64) * step_ms,
        side="right",
    ) - 1
    sel = r[np.isin(day_idx, list(days))]
    sel = sel[np.isfinite(sel)]
    return float(np.sum(np.maximum(sel, 0.0)) * (step_ms / 1000.0) / 3600.0)


def load_episodes(path: str | Path) -> dict[str, np.ndarray]:
    """Load episodes table and metadata from npz file without pickling."""
    with np.load(str(path), allow_pickle=False) as data:
        return {key: data[key] for key in data.files}


def build_episode_table(
    r: np.ndarray,
    phases: Mapping[str, np.ndarray],
    start_ms: int,
    step_ms: int,
    day_bounds_ms: Sequence[int],
    first_weekday: int,
    enabled_event_types: Sequence[str],
) -> tuple[dict[str, np.ndarray], list[list[list[int]]], float]:
    """Build the episode table shared by extract, rescore (and refit in Plan 04-12).

    The edges -> alignment suppression -> pair_switched -> extract_sessions ->
    combine -> compute_features sequence, moved as-is from the two stages that
    duplicated it; block assignment deliberately stays in each caller (extract:
    split_days/block_of; rescore: its own day_indices/valid_set rule). Returns
    (table without "block", all_rle, threshold_w). The returned table transiently
    carries the session-only clustering columns peak_w and n_segments (switched
    rows hold zeros); each caller pops them, so the published episodes table is
    unchanged.

    DET-05 (plan 26-05): edge spans from ``detect_edges_spanned`` pass through
    the alignment suppression (same keep mask) into ``pair_switched``, so the
    ``rise_span`` column lets ``compute_features`` read each switched row over
    its own whole step.
    """
    step_s = step_ms / 1000.0

    finite_d = np.diff(r[np.isfinite(r)])
    threshold = edge_threshold(finite_d)
    idx, delta, span = detect_edges_spanned(r, threshold)
    idx, delta, span = suppress_alignment_artefacts_spanned(
        idx, delta, span, enabled_event_types=enabled_event_types
    )
    switched_table = pair_switched(r, idx, delta, step_s, spans=span)

    sess_table, sess_rle = extract_sessions(
        r, step_s, threshold, enabled_event_types=enabled_event_types
    )

    combined: dict[str, list[float | int]] = {
        "start_i": list(switched_table["start_i"]) + list(sess_table["start_i"]),
        "end_i": list(switched_table["end_i"]) + list(sess_table["end_i"]),
        "rise_w": list(switched_table["rise_w"]) + list(sess_table["rise_w"]),
        "fall_w": list(switched_table["fall_w"]) + list(sess_table["fall_w"]),
        "dur_s": list(switched_table["dur_s"]) + list(sess_table["dur_s"]),
        "plateau_w": list(switched_table["plateau_w"]) + list(sess_table["plateau_w"]),
        "energy_wh": list(switched_table["energy_wh"]) + list(sess_table["energy_wh"]),
        # DET-05: the rise edge's span (1 or 2); session rows are always span 1.
        "rise_span": list(switched_table["rise_span"]) + list(sess_table["rise_span"]),
        "kind": list(switched_table["kind"]) + list(sess_table["kind"]),
        # Session-only clustering features (extract pops these two columns
        # right after the call; switched rows carry zeros)
        "peak_w": [0.0] * len(switched_table["start_i"]) + list(sess_table["peak_w"]),
        "n_segments": [0] * len(switched_table["start_i"]) + list(sess_table["n_segments"]),
    }

    # Combined RLE list: switched episodes have []
    n_switched = len(switched_table["start_i"])
    all_rle: list[list[list[int]]] = [[] for _ in range(n_switched)] + sess_rle

    table = {
        k: np.array(v, dtype=np.int64 if k in ("start_i", "end_i", "rise_span") else (np.int32 if k == "kind" else np.float64))
        for k, v in combined.items()
    }

    # Add hour, dow, phase shares
    table = compute_features(
        table,
        start_ms,
        step_ms,
        day_bounds_ms,
        first_weekday,
        phases,
    )

    return table, all_rle, threshold


def _load_job_residual(job: Mapping) -> tuple[Any, dict[int, dict]]:
    """Build a stage's replayed residual and its session-window map from the job keys.

    Shared by extract and the evidence stage (Plan 07-03): the evidence stage
    must keep replaying exactly the residual extract scored, so both build it
    here - the channel parsing, the session-window map and the single
    load_residual call with session_windows - rather than duplicating the
    construction. Returns (series, window_by_key); every other job key
    (first_weekday, holdout keys, enabled_event_types) stays with the caller.
    """
    buffer_path = job["buffer_path"]
    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    metered_channels = job.get("metered_channels", [])
    phase_channels = job.get("phase_channels", {})
    # Plan 06-09 (REV-04, D-25/D-12): the plug sessions overlapping this window.
    # Every session plug (candidate and device targets) is subtracted only
    # inside its own window; only a candidate-target window becomes a labelled
    # plug reference line (D-12).
    session_windows_raw = job.get("session_windows", []) or []
    window_map: dict[int, list[tuple[int, int]]] = {}
    window_by_key: dict[int, dict] = {}
    for window in session_windows_raw:
        if not isinstance(window, Mapping) or window.get("channel") is None:
            continue
        ch = int(window["channel"])
        key = int(window.get("key", 0) or 0)
        window_map.setdefault(ch, []).append(
            (int(window.get("start_ms", 0) or 0), int(window.get("end_ms", 0) or 0))
        )
        window_by_key[key] = dict(window)

    start_ms = day_bounds_ms[0]
    end_ms = day_bounds_ms[-1]
    step_ms = grid_s * 1000

    series = load_residual(
        buffer_path,
        start_ms,
        end_ms,
        step_ms,
        metered_channels,
        phase_channels,
        session_windows=window_map,
    )
    return series, window_by_key


def extract(job: Mapping) -> dict:
    """Execute extract stage: load residual, detect episodes, cluster, and save digest."""
    stage_dir = Path(job["stage_dir"])
    stage_dir.mkdir(parents=True, exist_ok=True)

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    first_weekday = int(job.get("first_weekday", 0))
    holdout_days = int(job.get("holdout_days", 0))
    holdout_calendar_days = int(job.get("holdout_calendar_days", 0))
    train_fraction = float(job.get("train_fraction", 0.7))
    enabled_event_types = job.get("enabled_event_types", ["step", "cycle_shape", "continuous"])
    metered_channels = job.get("metered_channels", [])
    phase_channels = job.get("phase_channels", {})

    series, window_by_key = _load_job_residual(job)
    r = series.residual
    start_ms = day_bounds_ms[0]
    step_ms = grid_s * 1000
    step_s = float(grid_s)

    # Day sufficiency and train/val/holdout split
    total_days = len(day_bounds_ms) - 1
    valid_days = data_days(r, start_ms, step_ms, day_bounds_ms)
    n_dropped = total_days - len(valid_days)

    # D-12/RESEARCH Pitfall 5: the shadow extract counts its own valid days.
    # A shortfall the HA usable-days pre-filter missed is a normal result,
    # never the ValueError split_days raises below 2 remaining days; nothing
    # is written on this path.
    if holdout_calendar_days > 0 and len(valid_days) < MIN_USABLE_DAYS:
        return {
            "stage_dir": str(stage_dir),
            "insufficient_data": True,
        }

    if holdout_calendar_days > 0:
        split = split_days(
            valid_days,
            train_fraction=train_fraction,
            holdout_from_day=calendar_holdout_start(total_days, holdout_calendar_days),
            n_dropped=n_dropped,
        )
    else:
        split = split_days(
            valid_days,
            train_fraction=train_fraction,
            holdout_days=holdout_days,
            n_dropped=n_dropped,
        )

    # Episode table through the shared helper (block assignment below stays here).
    # The helper ferries the session-only clustering columns (peak_w,
    # n_segments) out of extract_sessions; the published episodes table carries
    # neither, so pop them before anything downstream. They keep the combined
    # table's row alignment (switched rows first, sessions after), so index
    # them with the same global row indices as the rest of the table.
    table, all_rle, threshold = build_episode_table(
        r,
        series.phases,
        start_ms,
        step_ms,
        day_bounds_ms,
        first_weekday,
        enabled_event_types,
    )
    sess_peak_w = table.pop("peak_w").astype(np.float64)
    sess_n_segments = table.pop("n_segments").astype(np.int64)

    # Tag each episode with block id (0=train, 1=val, 2=holdout, -1=none)
    start_ts_arr = start_ms + table["start_i"] * step_ms
    blocks = block_of(start_ts_arr, day_bounds_ms, split)
    table["block"] = blocks

    # Plan 13-05 (D-04/D-05): demote dismissed training rows before clustering, so
    # the digest, the LLM examples drawn from train rows and every train-block
    # replay stop using a dismissed run. Blocks 1 (val) and 2 (holdout) are never
    # demoted, so validation figures cannot be cherry-picked. No-op without
    # tombstones (the shadow extract carries none), so tombstone-free output stays
    # byte-identical.
    job_tombstones = job.get("tombstones") or ()
    tombstones.apply_tombstones(
        table, start_ms=start_ms, step_ms=step_ms, tombstones=job_tombstones
    )
    blocks = table["block"]

    # Pre-cluster TRAIN block episodes only
    train_mask = blocks == 0
    train_indices = np.where(train_mask)[0]
    n_total = len(table["start_i"])
    cluster_labels = np.full(n_total, -1, dtype=np.int32)

    train_days_count = len(split.train)
    # Residual energy per block: the digest's residual and the share denominator (WR-12)
    block_residual_wh = {
        "train": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.train),
        "val": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.val),
        "holdout": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.holdout),
    }
    train_residual_kwh = block_residual_wh["train"] / 1000.0

    # Extract plug sessions for labelled reference lines (LRN-02)
    plugs_data: dict[int, dict[str, object]] = {}
    for m_ch in metered_channels:
        if m_ch in series.plugs:
            p_series = series.plugs[m_ch]
            p_table, p_rle = plug_sessions(p_series, step_s)
            p_start_ts = start_ms + p_table["start_i"] * step_ms
            p_blocks = block_of(p_start_ts, day_bounds_ms, split)
            # Train block only
            train_p_idx = np.where(p_blocks == 0)[0]
            if len(train_p_idx) > 0:
                sub_p_table = {k: p_table[k][train_p_idx] for k in p_table}
                sub_p_table = compute_features(
                    sub_p_table,
                    start_ms,
                    step_ms,
                    day_bounds_ms,
                    first_weekday,
                    {},
                )
                sub_p_rle = [p_rle[k] for k in train_p_idx]
                plugs_data[m_ch] = {"sessions": sub_p_table, "rle": sub_p_rle}
            else:
                empty_p = {k: np.empty(0, dtype=p_table[k].dtype) for k in p_table}
                empty_p["hour"] = np.empty(0, dtype=np.int32)
                empty_p["dow"] = np.empty(0, dtype=np.int32)
                plugs_data[m_ch] = {"sessions": empty_p, "rle": []}

    # Plan 06-09 (REV-04, D-12): a candidate-target session window becomes a
    # labelled plug reference line, built from the windowed session series like
    # the metered plugs above (train-block days only). Device-target windows are
    # subtracted from the residual but never become a reference line.
    if window_by_key:
        n_points = len(series.residual)
        grid = start_ms + np.arange(n_points, dtype=np.int64) * step_ms
        for key, window in window_by_key.items():
            if str(window.get("target_kind")) != "candidate":
                continue
            ch = int(window["channel"])
            masked_sessions = series.sessions.get(ch)
            if masked_sessions is None:
                continue
            win_start = int(window.get("start_ms", 0) or 0)
            win_end = int(window.get("end_ms", 0) or 0)
            in_win = (grid >= win_start) & (grid < win_end)
            p_series = np.where(in_win, masked_sessions, np.nan)
            p_table, p_rle = plug_sessions(p_series, step_s)
            p_start_ts = start_ms + p_table["start_i"] * step_ms
            p_blocks = block_of(p_start_ts, day_bounds_ms, split)
            train_p_idx = np.where(p_blocks == 0)[0]
            if len(train_p_idx) > 0:
                sub_p_table = {k: p_table[k][train_p_idx] for k in p_table}
                sub_p_table = compute_features(
                    sub_p_table,
                    start_ms,
                    step_ms,
                    day_bounds_ms,
                    first_weekday,
                    {},
                )
                sub_p_rle = [p_rle[k] for k in train_p_idx]
                plugs_data[key] = {"sessions": sub_p_table, "rle": sub_p_rle}
            else:
                empty_p = {k: np.empty(0, dtype=p_table[k].dtype) for k in p_table}
                empty_p["hour"] = np.empty(0, dtype=np.int32)
                empty_p["dow"] = np.empty(0, dtype=np.int32)
                plugs_data[key] = {"sessions": empty_p, "rle": []}

    has_phases = bool(phase_channels and len(series.phases) > 0)

    if len(train_indices) > 0:
        # Cluster switched episodes among train
        train_switched_idx = [i for i in train_indices if table["kind"][i] == 0]
        if train_switched_idx:
            sub_table = {k: table[k][train_switched_idx] for k in table}
            X = switched_features(sub_table)
            sub_labels = dbscan(X)
            for local_i, global_i in enumerate(train_switched_idx):
                cluster_labels[global_i] = sub_labels[local_i]

        # Cluster sessions among train separately (plan 03-01: session clusters on
        # ln energy, ln duration, peak, n_segments), labels offset past the switched ones.
        # Sessions follow the switched rows in the combined table, in sess_table order.
        train_sess_idx = [i for i in train_indices if table["kind"][i] == 1]
        if train_sess_idx:
            Xs = session_features(
                {
                    "energy_wh": table["energy_wh"][train_sess_idx],
                    "dur_s": table["dur_s"][train_sess_idx],
                    "peak_w": sess_peak_w[train_sess_idx],
                    "n_segments": sess_n_segments[train_sess_idx],
                }
            )
            s_labels = dbscan(Xs)
            offset = int(cluster_labels.max()) + 1 if (cluster_labels >= 0).any() else 0
            for local_i, global_i in enumerate(train_sess_idx):
                if s_labels[local_i] >= 0:
                    cluster_labels[global_i] = int(s_labels[local_i]) + offset

        train_table = {k: table[k][train_indices] for k in table}
        train_labels = cluster_labels[train_indices]
        train_all_rle = [all_rle[k] for k in train_indices]
        digest, meta = build_digest(
            train_table,
            train_labels,
            grid_s=grid_s,
            threshold_w=threshold,
            data_days=train_days_count,
            residual_kwh=train_residual_kwh,
            phases_mapped=has_phases,
            plugs_data=plugs_data,
            all_rle=train_all_rle,
        )
    else:
        digest, meta = build_digest(
            {k: np.empty(0) for k in table},
            np.empty(0, dtype=np.int32),
            grid_s=grid_s,
            threshold_w=threshold,
            data_days=train_days_count,
            residual_kwh=train_residual_kwh,
            phases_mapped=has_phases,
            plugs_data=plugs_data,
        )

    # Encode RLE CSR-style for episodes.npz
    rle_offsets: list[int] = [0]
    rle_levels: list[int] = []
    rle_counts: list[int] = []
    for rle in all_rle:
        for lvl, cnt in rle:
            rle_levels.append(int(lvl))
            rle_counts.append(int(cnt))
        rle_offsets.append(len(rle_levels))

    rle_offset_arr = np.array(rle_offsets, dtype=np.int64)
    rle_level_w_arr = np.array(rle_levels, dtype=np.int32)
    rle_n_arr = np.array(rle_counts, dtype=np.int32)

    episodes_arrays = {
        **table,
        "cluster": cluster_labels,
        "rle_offset": rle_offset_arr,
        "rle_level_w": rle_level_w_arr,
        "rle_n": rle_n_arr,
    }

    # Meta records days split details
    dropped_days = [d for d in range(total_days) if d not in valid_days]
    meta["days"] = {
        "train": list(split.train),
        "val": list(split.val),
        "holdout": list(split.holdout),
        "dropped": dropped_days,
    }
    meta["block_residual_wh"] = block_residual_wh

    # D-16 residual cache (Plan 04-07): the gridded residual the replay helper
    # needs to compute validation_error_pct on the validation days, written
    # atomically like episodes.npz and deleted with the stage dir at the next
    # run. Phases are included only when all three are present.
    suppress_alignment = 1 if "short_event" not in enabled_event_types else 0
    residual_arrays: dict[str, np.ndarray] = {
        "r": np.asarray(r, dtype=np.float64),
        "start_ms": np.array([int(start_ms)], dtype=np.int64),
        "step_ms": np.array([int(step_ms)], dtype=np.int64),
        "day_bounds_ms": np.array([int(b) for b in day_bounds_ms], dtype=np.int64),
        "suppress_alignment": np.array([suppress_alignment], dtype=np.int8),
    }
    if has_phases:
        for ph_name in ("l1", "l2", "l3"):
            if ph_name in series.phases:
                residual_arrays[ph_name] = np.asarray(
                    series.phases[ph_name], dtype=np.float64
                )

    _write_atomic(stage_dir / "digest.json", canonical_json(digest))
    _write_atomic(stage_dir / "digest_meta.json", canonical_json(meta))
    _write_atomic_npz(stage_dir / "episodes.npz", episodes_arrays)
    _write_atomic_npz(stage_dir / "residual.npz", residual_arrays)

    return {
        "stage_dir": str(stage_dir),
        "digest": digest,
        "meta": meta,
        "episodes": episodes_arrays,
        "n_episodes": n_total,
        "n_clusters": len(meta["clusters"]),
    }


def _rows_overlapping_windows(
    row_start_ms: np.ndarray,
    row_end_ms: np.ndarray,
    capture_windows: Sequence[Sequence[int]],
    pad_ms: int,
) -> np.ndarray:
    """Bool mask of episode rows whose span overlaps a padded capture window (D-10).

    A row spans ``[row_start_ms, row_end_ms]``; a padded window is the half-open
    ``[start - pad_ms, end + pad_ms)`` of the ``holdout_exclusion_mask`` convention.
    Covered are a row with an endpoint inside a window, and a row that spans a
    whole window (neither endpoint inside).
    """
    mask = holdout_exclusion_mask(row_start_ms, capture_windows, pad_ms) | holdout_exclusion_mask(
        row_end_ms, capture_windows, pad_ms
    )
    for window in capture_windows:
        win_start = int(window[0]) - pad_ms
        win_end = int(window[1]) + pad_ms
        mask |= (row_start_ms < win_start) & (row_end_ms >= win_end)
    return mask


def _capture_gate_table(
    episodes: Mapping[str, np.ndarray],
    capture_windows: Sequence[Sequence[int]],
    start_ms: int | None,
    step_ms: int | None,
) -> Mapping[str, np.ndarray]:
    """The episode table the capture-excluded scorings read (D-10 gate scope, Plan 09-05).

    With no capture windows the original table is returned unchanged, so a
    capture-free run scores exactly as today. Otherwise a shallow copy carries a
    copied ``block`` array in which every row overlapping a padded capture window
    (``HOLDOUT_PAD_STEPS`` grid steps each side) has block ``-1``, so the row is in
    neither the train (0) nor the validation (1) replay; every other array stays
    shared. ``start_ms`` and ``step_ms`` are the residual grid's origin and step;
    without them the exclusion cannot be computed and the caller must treat the
    block as empty (insufficient_validation).
    """
    if not capture_windows:
        return episodes

    table = dict(episodes)
    if start_ms is None or step_ms is None:
        # Deliberate defense-in-depth: every production caller (compile_score and
        # _gate_excluding_captures) already guarantees a non-None residual grid
        # before calling, so this branch is not reached today. It is kept so a
        # future caller cannot score a table it could not exclude against.
        table["block"] = np.full(len(episodes.get("block", [])), -1, dtype=np.int32)
        return table

    step = int(step_ms)
    pad_ms = HOLDOUT_PAD_STEPS * step
    row_start_ms = int(start_ms) + episodes["start_i"] * step
    row_end_ms = int(start_ms) + episodes["end_i"] * step
    excluded = _rows_overlapping_windows(row_start_ms, row_end_ms, capture_windows, pad_ms)

    block = np.array(episodes["block"], copy=True)
    block[excluded] = -1
    table["block"] = block
    return table


def _insufficient_gate_verdict() -> dict[str, object]:
    """The D-10 verdict when the capture-excluded validation block is empty.

    The gate is never a pass here: reporting a pass on a block with no scoreable
    row would be a vacuous 0.0 >= 0.0. The reason marks the verdict as not a score.
    """
    return {
        "passed": False,
        "proposed_S": None,
        "active_S": None,
        "basis": GATE_BASIS,
        "reason": "insufficient_validation",
    }


def _gate_excluding_captures(
    proposed: SignatureArtefact,
    active: SignatureArtefact,
    episodes: Mapping[str, np.ndarray],
    val_residual: float,
    *,
    capture_windows: Sequence[Sequence[int]],
    start_ms: int | None,
    step_ms: int | None,
) -> dict[str, object]:
    """The one D-17 gate path, on the capture-excluded table (D-10 gate scope).

    The only direct caller of the score module's gate helper. With capture windows
    and a residual grid the gate reads ``_capture_gate_table``; a job whose
    exclusion leaves no validation row — or that carries no residual grid to
    exclude with — is never a pass: it returns the ``insufficient_validation``
    verdict and does not call the gate. Without capture windows the table is the
    original episodes object, so a capture-free run gets the unchanged D-17 verdict
    (an emptied block included, per the plan's capture-free pin).
    """
    if capture_windows:
        if start_ms is None or step_ms is None:
            # Deliberate defense-in-depth: today's callers always pass a residual
            # grid alongside a non-empty capture_windows (the grid is written with
            # the episodes the job reads), so this is not reached in practice. It
            # is kept as the documented contract for a future caller that has no
            # grid to exclude with.
            return _insufficient_gate_verdict()
        table = _capture_gate_table(episodes, capture_windows, start_ms, step_ms)
        if not bool(np.any(table["block"] == 1)):
            return _insufficient_gate_verdict()
    else:
        table = episodes
    return gate_proposal(proposed, active, table, val_residual)


def _anchor_rows(
    episodes: Mapping[str, np.ndarray],
    start_ms: int,
    step_ms: int,
    rise_ms: float,
    fall_ms: float,
) -> set[int]:
    """Episode rows a capture's snapped rise/fall anchor to (CAP-09/CAP-13).

    A kind-0 row whose rise is within ``ANCHOR_TOL_STEPS`` grid steps of
    ``rise_ms`` and whose fall is within the same tolerance of ``fall_ms``. The
    same rule drives compile_score's capture-anchor mapping and capture_refit, so a
    capture maps to a row the same way in both.
    """
    tol_ms = ANCHOR_TOL_STEPS * int(step_ms)
    ep_start_ms = int(start_ms) + episodes["start_i"] * int(step_ms)
    ep_end_ms = int(start_ms) + episodes["end_i"] * int(step_ms)
    mask = (
        (episodes["kind"] == 0)
        & (np.abs(ep_start_ms - float(rise_ms)) <= tol_ms)
        & (np.abs(ep_end_ms - float(fall_ms)) <= tol_ms)
    )
    return {int(r) for r in np.where(mask)[0]}


def compile_score(job: Mapping) -> dict:
    """Execute compile_score stage: compile proposal into signature artefacts."""
    stage_dir = Path(job.get("stage_dir", "."))
    episodes_path = job.get("episodes_path", stage_dir / "episodes.npz")
    proposal_path = Path(job["proposal_path"])

    episodes = load_episodes(episodes_path)

    meta_path = stage_dir / "digest_meta.json"
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    with open(proposal_path, "r", encoding="utf-8") as f:
        proposal = json.load(f)

    run_id = str(job.get("run_id", "run-1"))
    round_no = int(job.get("round", 1))
    # Plan 13-05: the tombstone revision the evidence entries were built with. A
    # tombstone-free job leaves it "", so no entry gains the stamp (byte-identical).
    job_tombstones_rev = job.get("tombstones_rev") or ""
    model = str(job.get("model", "model"))
    input_digest = str(meta.get("input_digest", ""))
    threshold_w = float(meta.get("edge_threshold_w", 120))
    extraction = {
        "grid_s": meta.get("grid_s", 30),
        "edge_threshold_w": threshold_w,
        "merge_samples": 2,
        "pair_tol": 0.25,
    }

    # Build cluster index mapping cluster id ("c01", ...) to row indices in episodes table
    cluster_map = meta.get("cluster_map", {})
    cluster_index: dict[str, np.ndarray] = {}
    if cluster_map and "cluster" in episodes:
        for cid, raw_lab in cluster_map.items():
            cluster_index[cid] = np.where(episodes["cluster"] == int(raw_lab))[0]
    elif "cluster" in episodes:
        unique_labels = sorted(set(episodes["cluster"]) - {-1})
        for i, l_id in enumerate(unique_labels[:40]):
            cid = f"c{i + 1:02d}"
            cluster_index[cid] = np.where(episodes["cluster"] == l_id)[0]

    artefacts, unresolved = compile_proposal(
        proposal,
        episodes,
        cluster_index,
        run_id=run_id,
        round_no=round_no,
        model=model,
        input_digest=input_digest,
        extraction=extraction,
        threshold_w=threshold_w,
    )

    # Replay on train (block 0) and validation (block 1); shares and S are fractions of
    # each block's residual energy (WR-12)
    block_residual = meta["block_residual_wh"]
    train_res = replay(artefacts, episodes, block=0, residual_wh=float(block_residual["train"]))
    train_denom = train_res.denominator_wh

    digest_path = stage_dir / "digest.json"
    with open(digest_path, "r", encoding="utf-8") as f:
        digest = json.load(f)

    artefacts_by_ref = {
        str(art.provenance.get("device_ref", "")): art
        for art in artefacts
        if art.provenance.get("device_ref")
    }
    scorecard_dict = scorecard(train_res, artefacts_by_ref, digest, round_no=round_no)
    scorecard_path = stage_dir / f"scorecard_{round_no}.json"
    _write_atomic(scorecard_path, canonical_json(scorecard_dict))

    # D-10 gate scope (Plan 09-05): a run whose compile job carries capture_windows
    # reads the capture-excluded table for every scoring that judges a proposal —
    # the round acceptance below and every D-17 gate call — so captured runs never
    # judge what they trained or informed. The residual grid's origin and step are
    # read once here (header only) so the exclusion can be computed; without them
    # (or with no capture window) the exclusion cannot engage.
    capture_windows = job.get("capture_windows") or []
    residual_path = stage_dir / "residual.npz"
    exclusion_start_ms: int | None = None
    exclusion_step_ms: int | None = None
    if capture_windows and residual_path.is_file():
        with np.load(str(residual_path), allow_pickle=False) as exclusion_grid:
            exclusion_start_ms = int(exclusion_grid["start_ms"][0])
            exclusion_step_ms = int(exclusion_grid["step_ms"][0])
    if capture_windows and exclusion_start_ms is not None and exclusion_step_ms is not None:
        acceptance_table = _capture_gate_table(
            episodes, capture_windows, exclusion_start_ms, exclusion_step_ms
        )
    else:
        acceptance_table = episodes
    insufficient_validation = bool(capture_windows) and (
        exclusion_start_ms is None
        or exclusion_step_ms is None
        or not bool(np.any(acceptance_table["block"] == 1))
    )

    # The full-block validation replay stays as it is: per-artefact scores,
    # validation_error_pct and the evidence claim sets read it and describe a
    # candidate (they judge no proposal). Only the round acceptance and every
    # D-17 gate read the capture-excluded table.
    val_res = replay(artefacts, episodes, block=1, residual_wh=float(block_residual["val"]))
    incumbent = job.get("incumbent")

    if insufficient_validation:
        # D-10: the exclusion emptied the validation block. block_score and accept
        # are not consulted for acceptance, and val_{round}.json carries the reason
        # instead of a score (this holds for round 1 too; the run-level outcome is
        # the HA side's). The 0.0 values keep the stage-output contract numeric.
        val_S = 0.0
        val_conf = 0.0
        accepted = False
        val_dict = {
            "round": round_no,
            "S": 0.0,
            "conflict_share": 0.0,
            "accepted": False,
            "reason": "insufficient_validation",
            "per_signature": {},
        }
    else:
        # The acceptance replay is the full-block replay itself when there is no
        # exclusion (capture-free: no second replay, identical output); otherwise
        # the same artefacts replay over the capture-excluded table on block 1 with
        # the same val residual energy as the denominator (every round of a run and
        # both sides of a gate share it, so comparisons are unaffected).
        accept_res = (
            val_res
            if acceptance_table is episodes
            else replay(
                artefacts,
                acceptance_table,
                block=1,
                residual_wh=float(block_residual["val"]),
            )
        )
        val_S, val_conf = block_score(accept_res)
        accepted = True if incumbent is None else accept((val_S, val_conf), incumbent)
        val_dict = {
            "round": round_no,
            "S": round(float(val_S), 5),
            "conflict_share": round(float(val_conf), 5),
            "accepted": accepted,
            "per_signature": {
                sig: {
                    "claimed_share": round(float(stats["claimed_wh"]) / accept_res.denominator_wh, 4)
                    if accept_res.denominator_wh > 0
                    else 0.0,
                    "n": int(stats["n"]),
                }
                for sig, stats in accept_res.per_signature.items()
            },
        }
    val_path = stage_dir / f"val_{round_no}.json"
    _write_atomic(val_path, canonical_json(val_dict))

    # Fill each artefact's scores
    validated_flag = bool(job.get("validated", True))

    # D-16 (Plan 04-07): the detector-vs-extraction energy error over the
    # learning split's validation days. Runs only here in the niced worker
    # subprocess, never in HA (T-04-19). The residual cache from extract is
    # masked to the validation days; the reference is the summed offline
    # energy of the validation episodes score.replay claims for the artefact
    # (switched rows only), so both sides cover the same episode population.
    # Preview runs and a missing residual cache give None (with basis None).
    val_error_pct: dict[str, float | None] = {}
    if validated_flag and residual_path.is_file():
        with np.load(str(residual_path), allow_pickle=False) as residual_data:
            r_full = np.asarray(residual_data["r"], dtype=np.float64)
            res_start_ms = int(residual_data["start_ms"][0])
            res_step_ms = int(residual_data["step_ms"][0])
            res_bounds = np.asarray(
                residual_data["day_bounds_ms"], dtype=np.int64
            )
            res_suppress = bool(int(residual_data["suppress_alignment"][0]))
            res_phase_keys = [
                k for k in ("l1", "l2", "l3") if k in residual_data.files
            ]
            res_phases = (
                {
                    k: np.asarray(residual_data[k], dtype=np.float64)
                    for k in res_phase_keys
                }
                if res_phase_keys
                else None
            )
        val_days = [int(d) for d in (meta.get("days", {}).get("val") or [])]
        sample_day = (
            np.searchsorted(
                res_bounds,
                res_start_ms + np.arange(len(r_full), dtype=np.int64) * res_step_ms,
                side="right",
            )
            - 1
        )
        r_val = np.where(np.isin(sample_day, val_days), r_full, np.nan)
        res_step_s = res_step_ms / 1000.0
        for art in artefacts:
            if art.kind != "switched":
                # Program devices keep no learning-split figure by design: the
                # program holdout figure comes from the shadow validate stage
                # (Plan 06-07), never from this per-run split (RESEARCH
                # Pitfall 1). Do not route a program figure in here.
                val_error_pct[art.signature_id] = None
                continue
            claimed_rows = [
                int(i)
                for i in val_res.claims.get(art.signature_id, set())
                if int(episodes["kind"][int(i)]) == 0
            ]
            reference_wh = (
                float(np.sum(episodes["energy_wh"][claimed_rows]))
                if claimed_rows
                else 0.0
            )
            val_error_pct[art.signature_id] = validation_error_pct(
                art.to_dict(),
                r_val,
                res_step_s,
                reference_wh,
                phases=res_phases,
                suppress_alignment=res_suppress,
            )

    updated_artefacts: list[SignatureArtefact] = []
    for art in artefacts:
        sig_id = art.signature_id
        t_stats = train_res.per_signature.get(sig_id, {})
        t_claimed = float(t_stats.get("claimed_wh", 0.0))
        t_share = t_claimed / train_denom if train_denom > 0 else 0.0

        v_stats = val_res.per_signature.get(sig_id, {})
        v_claimed = float(v_stats.get("claimed_wh", 0.0))
        v_share = v_claimed / val_res.denominator_wh if val_res.denominator_wh > 0 else 0.0

        conflicts_cnt = len(train_res.conflicts_with.get(sig_id, set()))

        err_pct = val_error_pct.get(sig_id)
        scores = {
            "train": {"share": round(t_share, 3), "n": int(t_stats.get("n", 0))},
            "val": {"share": round(v_share, 3), "n": int(v_stats.get("n", 0))} if validated_flag else None,
            "validated": validated_flag,
            "conflicts": conflicts_cnt,
            "validation_error_pct": err_pct,
            "validation_basis": "learning_split" if err_pct is not None else None,
        }
        updated_art = SignatureArtefact(
            schema_version=art.schema_version,
            signature_id=art.signature_id,
            kind=art.kind,
            label=art.label,
            category=art.category,
            extraction=art.extraction,
            states=art.states,
            session=art.session,
            time_prior=art.time_prior,
            constraints=art.constraints,
            provenance=art.provenance,
            scores=scores,
        )
        updated_artefacts.append(updated_art)

    prior = job.get("prior", [])
    decisions = job.get("decisions", {})
    # CAP-09 (Plan 08-08): map each capture anchor to the episode rows its
    # snapped rise/fall lies within ANCHOR_TOL_STEPS grid steps of. An anchor
    # that maps to no row is dropped and named in the output (learning.py logs
    # it at debug, since the engine has no logging). Without the key the call
    # is byte-identical to before and the output carries no anchors_unmapped.
    capture_anchors_raw = job.get("capture_anchors") or []
    anchors: dict[str, set[int]] = {}
    anchors_unmapped: list[str] = []
    if capture_anchors_raw:
        if residual_path.is_file():
            with np.load(str(residual_path), allow_pickle=False) as anchor_data:
                anchor_start_ms = int(anchor_data["start_ms"][0])
                anchor_step_ms = int(anchor_data["step_ms"][0])
            unmapped: list[str] = []
            for anchor in capture_anchors_raw:
                sig = str(anchor.get("signature_id", ""))
                if not sig:
                    continue
                try:
                    rise_ms = float(anchor["rise_ms"])
                    fall_ms = float(anchor["fall_ms"])
                except (KeyError, TypeError, ValueError):
                    unmapped.append(sig)
                    continue
                rows = _anchor_rows(episodes, anchor_start_ms, anchor_step_ms, rise_ms, fall_ms)
                if rows:
                    # Several captures can share one signature_id: union their
                    # rows rather than overwriting, so every captured episode of
                    # the group anchors the identity (not just the last record's).
                    anchors.setdefault(sig, set()).update(rows)
                else:
                    unmapped.append(sig)
            # A signature that also has a mapping anchor is not unmapped; only a
            # group with no mapped rows at all is named (logging only).
            anchors_unmapped = [sig for sig in unmapped if sig not in anchors]
        else:
            anchors_unmapped = [
                str(a["signature_id"])
                for a in capture_anchors_raw
                if a.get("signature_id")
            ]
    # DET-13 (D-31, D-40): the regrid priors are only the confirmed devices'
    # frozen active artefacts whose stored grid differs from this run's grid.
    # "actives" is devices.gate_actives() (confirmed devices keyed by their own
    # signature id), so alias ids, retired devices, decision-reconstructed
    # priors and dismissed or unconfirmed candidates can never enter; the
    # shadow pass and preview runs pass no actives and never regrid. The read
    # moves above the match call (it was after it) and the D-17 gate below
    # reuses the same map.
    actives = job.get("actives") or {}
    run_grid = _grid_s({"extraction": extraction})
    regrid_priors = sorted(
        sig
        for sig, active_art in actives.items()
        if isinstance(active_art, Mapping) and _grid_s(active_art) != run_grid
    )
    matched_dicts = match_identities(
        updated_artefacts,
        prior,
        decisions,
        # D-06 (Plan 13-05): when the extract persisted the pre-exclusion block
        # column, identity matching replays block_raw, so a dismissed run never
        # drops Jaccard below the threshold, orphans a candidate or loses its
        # stored review decisions. Every scoring replay elsewhere keeps the
        # demoted table.
        ({**episodes, "block": episodes["block_raw"]} if "block_raw" in episodes else episodes),
        owned=job.get("owned", []),
        anchors=anchors,
        capture_prior_ids=job.get("capture_prior_ids") or (),
        regrid_priors=regrid_priors,
    )

    # Phase 8 D-01: stamp every learned candidate with its structural fingerprint,
    # unconditionally (no job flag) — the shadow library included — so a dismissed
    # shape stays a real prior for identity matching on later runs. Put this before
    # the D-17 gate block: SignatureArtefact.from_dict reads only its named keys, so
    # the extra "fingerprint" key reaches validate's measurable_artefacts harmlessly.
    for matched in matched_dicts:
        matched["fingerprint"] = SignatureArtefact.from_dict(matched).fingerprint()

    # D-17 (Plan 05-06): the proposal gate. The HA side passes the frozen
    # active artefact of every confirmed device under its signature id (the
    # job's "actives"); a matched artefact whose detection (grid or states)
    # differs from the active version replays both sides alone on this run's
    # validation block (replay reads the states only, not the grid) and
    # carries the result in its "proposal_gate". Without actives nothing
    # changes (the shadow pass and preview runs pass no actives). A differing
    # artefact without a usable active artefact stays ungated: learning.py
    # records it as not_gated and offers nothing (a device confirmed while
    # the run was in flight).
    if actives:
        val_residual = float(meta["block_residual_wh"]["val"])
        for matched in matched_dicts:
            sig_id = matched.get("signature_id")
            active_raw = actives.get(str(sig_id)) if sig_id else None
            if not isinstance(active_raw, Mapping):
                continue
            if not detection_differs(active_raw, matched):
                continue
            try:
                matched["proposal_gate"] = _gate_excluding_captures(
                    SignatureArtefact.from_dict(matched),
                    SignatureArtefact.from_dict(active_raw),
                    episodes,
                    val_residual,
                    capture_windows=capture_windows,
                    start_ms=exclusion_start_ms,
                    step_ms=exclusion_step_ms,
                )
            except (KeyError, TypeError, ValueError):
                continue

    # Plan 07-01 (D-09, D-11): attach per-candidate evidence computed from
    # this run's own replay claims. Explicit opt-in: only a job that sets
    # "with_evidence" to exactly True gets evidence, so the Plan 04-13 golden
    # compile job (no such key) stays byte-identical and the shadow pass
    # (False) keeps its artefacts lean. Evidence is read-only over claims: it
    # never feeds accept(), block_score or the scorecard (written above).
    if job.get("with_evidence") is True and (stage_dir / "residual.npz").is_file():
        with np.load(str(stage_dir / "residual.npz"), allow_pickle=False) as residual_data:
            ev_start_ms = int(residual_data["start_ms"][0])
            ev_step_ms = int(residual_data["step_ms"][0])
            ev_bounds_ms = np.asarray(residual_data["day_bounds_ms"], dtype=np.int64)
        # Evidence window contract (Plans 07-01/03/04): the union of the replay
        # claims of blocks 0, 1 and 2 (train + val + holdout) over the valid
        # days, with observed_days = the valid-day count. The block-2 replay is
        # evidence-only: with production holdout 0 it is empty and returns at
        # its no-episode exit; it never feeds accept(), block_score, val.json or
        # the scorecard.
        hold_res = replay(
            updated_artefacts,
            episodes,
            block=2,
            residual_wh=float(block_residual.get("holdout", 0.0)),
        )
        meta_days = meta.get("days", {})
        valid_days = (
            [int(d) for d in (meta_days.get("train") or [])]
            + [int(d) for d in (meta_days.get("val") or [])]
            + [int(d) for d in (meta_days.get("holdout") or [])]
        )
        claim_sets = {
            art.signature_id: (
                set(train_res.claims.get(art.signature_id, ()))
                | set(val_res.claims.get(art.signature_id, ()))
                | set(hold_res.claims.get(art.signature_id, ()))
            )
            for art in updated_artefacts
        }
        # D-05 amended (b) (Plan 13-05): ONLY the build_evidence copy drops the
        # dismissed rows. The replay claim sets above feed the D-17 gate, round
        # acceptance and the scorecard's validation figures and are never filtered
        # or reassigned, so a dismissal cannot move a validation figure (DISM-06).
        dismissed_rows = (
            {int(r) for r in np.where(np.asarray(episodes["dismissed"]) == 1)[0]}
            if "dismissed" in episodes
            else set()
        )
        evidence_claims = tombstones.exclude_dismissed(claim_sets, dismissed_rows)
        # Attribution (DISM-06, T-13-37): the demoted training rows are absent from
        # train_res.claims, so one extra replay restricted to exactly those rows
        # (claims are per row) recovers which signature claimed them. Its claims,
        # unioned with the pre-exclusion claim sets, feed excluded_ids and nothing
        # else — never a figure, the gate, acceptance or identity. It runs only when
        # a dismissed training row exists and iterates only those rows.
        attributed_claims = {sig: set(rows) for sig, rows in claim_sets.items()}
        if dismissed_rows and "block_raw" in episodes:
            block_raw = np.asarray(episodes["block_raw"])
            dismissed_train = np.zeros(len(block_raw), dtype=bool)
            for row_index in dismissed_rows:
                if 0 <= row_index < len(dismissed_train):
                    dismissed_train[row_index] = True
            dismissed_train &= block_raw == 0
            if bool(np.any(dismissed_train)):
                attr_block = np.full(len(block_raw), -1, dtype=np.int32)
                attr_block[dismissed_train] = 0
                attr_res = replay(
                    updated_artefacts, {**episodes, "block": attr_block}, block=0
                )
                for art in updated_artefacts:
                    attributed_claims[art.signature_id] = set(
                        attributed_claims.get(art.signature_id, set())
                    ) | set(attr_res.claims.get(art.signature_id, set()))
        excluded_map = (
            tombstones.attributed_ids(attributed_claims, episodes["dismissed_id"])
            if "dismissed_id" in episodes
            else {}
        )
        evidence = build_evidence(
            episodes,
            evidence_claims,
            start_ms=ev_start_ms,
            step_ms=ev_step_ms,
            day_bounds_ms=ev_bounds_ms,
            valid_days=valid_days,
            now_iso=job.get("now_iso"),
            source="run",
            tz_name=job.get("tz_name"),
        )
        # Plan 13-05 stamps: the revision only when a tombstone set built this
        # evidence, and each entry's excluded_ids only when it claimed a dismissed
        # run, so tombstone-free outputs stay byte-identical.
        if job_tombstones_rev:
            for entry in evidence.values():
                entry["tombstones_rev"] = job_tombstones_rev
        for sig_id, ids in excluded_map.items():
            if ids and sig_id in evidence:
                evidence[sig_id]["excluded_ids"] = ids
        # Zip by index: match_identities returns to_dict() copies in the order
        # of updated_artefacts and may rewrite a signature id, so the original
        # artefact id is the evidence key.
        for original_art, matched in zip(updated_artefacts, matched_dicts):
            matched["evidence"] = evidence[original_art.signature_id]

    # Rank by train claimed share descending, ties by signature_id ascending
    matched_dicts.sort(
        key=lambda d: (-d.get("scores", {}).get("train", {}).get("share", 0.0), d["signature_id"])
    )

    lib_path = stage_dir / f"library_{round_no}.json"
    _write_atomic(lib_path, canonical_json(matched_dicts))

    out = {
        "stage_dir": str(stage_dir),
        "library": str(lib_path),
        "scorecard": str(scorecard_path),
        "val": str(val_path),
        "S": float(val_S),
        "conflict_share": float(val_conf),
        "accepted": accepted,
        "n_artefacts": len(matched_dicts),
        "unresolved": unresolved,
    }
    # D-10: only a compile round whose capture-excluded validation block was
    # emptied carries a reason; every other compile output keeps its exact shape.
    if insufficient_validation:
        out["reason"] = "insufficient_validation"
    # Only a job that carried capture_anchors gains the key, so the Plan 04-13
    # golden and the shadow job (no anchors) keep their exact output shape.
    if capture_anchors_raw:
        out["anchors_unmapped"] = sorted(set(anchors_unmapped))
    return out


def rescore(job: Mapping) -> dict:
    """Execute rescore stage: replay candidate artefacts across post-window validation days."""
    buffer_path = job["buffer_path"]
    stage_dir = Path(job.get("stage_dir", "."))
    stage_dir.mkdir(parents=True, exist_ok=True)

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    first_weekday = int(job.get("first_weekday", 0))
    enabled_event_types = job.get("enabled_event_types", ["step", "cycle_shape", "continuous"])
    metered_channels = job.get("metered_channels", [])
    phase_channels = job.get("phase_channels", {})
    candidates_raw = job.get("candidates", [])
    # Plan 13-05 (D-05): rescore never demotes a block; the tombstones list is used
    # only to drop dismissed runs from the build_evidence copy below, never from the
    # S / validation_error_pct replay (DISM-06).
    job_tombstones = job.get("tombstones") or ()
    job_tombstones_rev = job.get("tombstones_rev") or ""

    if len(day_bounds_ms) < 2:
        rescore_dict: dict[str, Any] = {
            "S": 0.0,
            "conflict_share": 0.0,
            "per_signature": {},
            "days": 0,
        }
        rescore_path = stage_dir / "rescore.json"
        _write_atomic(rescore_path, canonical_json(rescore_dict))
        return rescore_dict

    start_ms = day_bounds_ms[0]
    end_ms = day_bounds_ms[-1]
    step_ms = grid_s * 1000
    step_s = float(grid_s)

    series = load_residual(
        buffer_path,
        start_ms,
        end_ms,
        step_ms,
        metered_channels,
        phase_channels,
    )
    r = series.residual

    total_days = len(day_bounds_ms) - 1
    valid_days = data_days(r, start_ms, step_ms, day_bounds_ms)

    if len(valid_days) == 0:
        rescore_dict = {
            "S": 0.0,
            "conflict_share": 0.0,
            "per_signature": {},
            "days": 0,
        }
        rescore_path = stage_dir / "rescore.json"
        _write_atomic(rescore_path, canonical_json(rescore_dict))
        return rescore_dict

    # Episode table through the shared helper (block assignment below stays
    # here). The transient session-only clustering columns are not used by
    # rescore; pop them so the table matches the previous inline sequence.
    table, all_rle, _threshold_w = build_episode_table(
        r,
        series.phases,
        start_ms,
        step_ms,
        day_bounds_ms,
        first_weekday,
        enabled_event_types,
    )
    table.pop("peak_w", None)
    table.pop("n_segments", None)

    start_ts_arr = start_ms + table["start_i"] * step_ms
    day_indices = (
        np.searchsorted(np.array(day_bounds_ms, dtype=np.int64), start_ts_arr, side="right") - 1
    )
    valid_set = set(valid_days)
    blocks = np.where(np.isin(day_indices, list(valid_set)), 1, -1).astype(np.int32)
    table["block"] = blocks

    rle_offsets: list[int] = [0]
    rle_levels: list[int] = []
    rle_counts: list[int] = []
    for rle_item in all_rle:
        for lvl, cnt in rle_item:
            rle_levels.append(int(lvl))
            rle_counts.append(int(cnt))
        rle_offsets.append(len(rle_levels))

    table["rle_offset"] = np.array(rle_offsets, dtype=np.int64)
    table["rle_level_w"] = np.array(rle_levels, dtype=np.int32)
    table["rle_n"] = np.array(rle_counts, dtype=np.int32)

    artefacts = [SignatureArtefact.from_dict(c) for c in candidates_raw]
    residual_wh = residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, valid_days)
    val_res = replay(artefacts, table, block=1, residual_wh=residual_wh)
    val_S, val_conf = block_score(val_res)

    # D-16 (Plan 04-07): same computation as compile_score, with the
    # post-window valid days as the validation days and the artefact replayed
    # alone. Program artefacts and an empty reference give None.
    sample_day = (
        np.searchsorted(
            np.array(day_bounds_ms, dtype=np.int64),
            start_ms + np.arange(len(r), dtype=np.int64) * step_ms,
            side="right",
        )
        - 1
    )
    r_val = np.where(np.isin(sample_day, list(valid_set)), r, np.nan)
    suppress_flag = "short_event" not in enabled_event_types
    res_phases = series.phases if series.phases else None

    denom = val_res.denominator_wh
    per_signature: dict[str, dict[str, Any]] = {}
    for art in artefacts:
        sig_id = art.signature_id
        stats = val_res.per_signature.get(sig_id, {})
        claimed = float(stats.get("claimed_wh", 0.0))
        share = claimed / denom if denom > 0 else 0.0
        claimed_rows = [
            int(i)
            for i in val_res.claims.get(sig_id, set())
            if int(table["kind"][int(i)]) == 0
        ]
        reference_wh = (
            float(np.sum(table["energy_wh"][claimed_rows])) if claimed_rows else 0.0
        )
        per_signature[sig_id] = {
            "share": round(share, 3),
            "n": int(stats.get("n", 0)),
            "validation_error_pct": validation_error_pct(
                art.to_dict(),
                r_val,
                step_s,
                reference_wh,
                phases=res_phases,
                suppress_alignment=suppress_flag,
            ),
        }

    # Plan 07-03 (D-11): per-signature evidence, behind the same explicit
    # opt-in as compile_score. A rescore job without the key (the Plan 04-13
    # golden job) returns per_signature, rescore.json and stage_outputs("rescore")
    # exactly as in 0.2.1, with no "evidence" key.
    #
    # Rescore replays only its own post-window days, so this evidence covers
    # fewer observed days than the evidence stage's full-window refresh. It is
    # coherent only together with the supervisor's never-narrow merge rule in
    # learning._async_run_rescore (Plan 07-04 Task 2: stored evidence covering
    # more observed days is kept) and the evidence stage's full-window refresh
    # of every source "rescore" entry (Plan 07-04 Task 1 predicate); changing
    # either side needs the other reviewed.
    if job.get("with_evidence") is True:
        # Plan 13-05: rejected rows are matched on this rescore table and dropped
        # ONLY from the build_evidence copy; S and validation_error_pct keep
        # reading val_res.claims unchanged (D-05).
        pre_exclusion = {
            art.signature_id: set(val_res.claims.get(art.signature_id, ()))
            for art in artefacts
        }
        dismissed_rows: set[int] = set()
        row_ids = None
        if job_tombstones:
            row_starts = start_ms + table["start_i"] * step_ms
            matched = tombstones.match_rows(
                row_starts, table["dur_s"], table["kind"], job_tombstones, step_ms=step_ms
            )
            row_ids = np.full(len(table["start_i"]), "", dtype="<U64")
            for t_index, row in enumerate(matched):
                if row >= 0:
                    dismissed_rows.add(int(row))
                    row_ids[int(row)] = str(job_tombstones[t_index].get("id") or "")
        evidence_map = build_evidence(
            table,
            tombstones.exclude_dismissed(pre_exclusion, dismissed_rows),
            start_ms=start_ms,
            step_ms=step_ms,
            day_bounds_ms=day_bounds_ms,
            valid_days=valid_days,
            now_iso=job.get("now_iso"),
            source="rescore",
            tz_name=job.get("tz_name"),
        )
        if job_tombstones_rev:
            for entry in evidence_map.values():
                entry["tombstones_rev"] = job_tombstones_rev
        if row_ids is not None:
            excluded_map = tombstones.attributed_ids(pre_exclusion, row_ids)
            for sig_id, ids in excluded_map.items():
                if ids and sig_id in evidence_map:
                    evidence_map[sig_id]["excluded_ids"] = ids
        for sig_id, stats in per_signature.items():
            if sig_id in evidence_map:
                stats["evidence"] = evidence_map[sig_id]

    rescore_dict = {
        "S": round(float(val_S), 5),
        "conflict_share": round(float(val_conf), 5),
        "per_signature": per_signature,
        "days": len(valid_days),
    }

    rescore_path = stage_dir / "rescore.json"
    _write_atomic(rescore_path, canonical_json(rescore_dict))
    return rescore_dict


def evidence(job: Mapping) -> dict:
    """Execute evidence stage: replay the sent artefacts over the whole job window.

    Candidate and device artefacts are treated alike (D-07a): every entry of
    ``job["candidates"]`` goes through ``SignatureArtefact.from_dict`` and the
    output is keyed by the entry's ``signature_id``, so the supervisor can send
    a confirmed or unconfirmed device's active version artefact re-keyed as
    ``device:<uuid>`` and a version artefact carries no decoration keys that
    ``from_dict`` would object to. There is no artefact-only device variant.

    The residual is rebuilt ONLY through ``_load_job_residual``, the same
    helper extract uses, so the evidence rows equal the rows the learner
    scored by construction. The evidence window contract (Plans 07-01/03/04):
    every episode starting on a valid day is block 1 (holdout days included)
    and the stage never splits days or reads the holdout keys; observed days
    are ``data_days`` of the replayed residual. It writes
    ``stage_dir/evidence.json`` with one entry per sent candidate id, including
    the n_runs-0 ones, so the supervisor's evidence-needed predicate clears.
    """
    stage_dir = Path(job["stage_dir"])
    stage_dir.mkdir(parents=True, exist_ok=True)

    day_bounds_ms = job["day_bounds_ms"]
    grid_s = int(job.get("grid_s", 30))
    first_weekday = int(job.get("first_weekday", 0))
    enabled_event_types = job.get("enabled_event_types", ["step", "cycle_shape", "continuous"])
    candidates_raw = job.get("candidates", [])
    # Plan 13-05 (D-05): the evidence stage computes no validation figure, so the
    # tombstones list only drops dismissed runs from the build_evidence copy below.
    job_tombstones = job.get("tombstones") or ()
    job_tombstones_rev = job.get("tombstones_rev") or ""

    # Fewer than 2 day bounds (mirroring rescore's guard): load no residual and
    # still write an n_runs-0 entry for every sent candidate, so the
    # evidence-needed predicate clears and the hook cannot loop on an empty
    # window (Plan 07-04 Pitfall 4).
    if len(day_bounds_ms) < 2:
        sent_ids = [
            str(entry["signature_id"])
            for entry in candidates_raw
            if isinstance(entry, Mapping) and entry.get("signature_id") is not None
        ]
        evidence_map = build_evidence(
            {},
            {sig_id: set() for sig_id in sent_ids},
            start_ms=int(day_bounds_ms[0]) if day_bounds_ms else 0,
            step_ms=grid_s * 1000,
            day_bounds_ms=day_bounds_ms,
            valid_days=[],
            now_iso=job.get("now_iso"),
            source="refresh",
            tz_name=job.get("tz_name"),
        )
        # Plan 13-05: the n_runs 0 early return also carries the revision, so the
        # supervisor can detect stale evidence without a recompute loop.
        if job_tombstones_rev:
            for entry in evidence_map.values():
                entry["tombstones_rev"] = job_tombstones_rev
        evidence_path = stage_dir / "evidence.json"
        _write_atomic(evidence_path, canonical_json(evidence_map))
        return {
            "stage_dir": str(stage_dir),
            "result": str(evidence_path),
            "n": len(evidence_map),
        }

    series, _window_by_key = _load_job_residual(job)
    r = series.residual
    start_ms = day_bounds_ms[0]
    step_ms = grid_s * 1000

    valid_days = data_days(r, start_ms, step_ms, day_bounds_ms)

    # Episode table through the shared helper (block assignment below stays
    # here). The transient session-only clustering columns are not used here;
    # pop them like rescore, then add the CSR rle columns replay needs for
    # program artefacts.
    table, all_rle, _threshold_w = build_episode_table(
        r,
        series.phases,
        start_ms,
        step_ms,
        day_bounds_ms,
        first_weekday,
        enabled_event_types,
    )
    table.pop("peak_w", None)
    table.pop("n_segments", None)

    start_ts_arr = start_ms + table["start_i"] * step_ms
    day_indices = (
        np.searchsorted(np.array(day_bounds_ms, dtype=np.int64), start_ts_arr, side="right") - 1
    )
    valid_set = set(valid_days)
    # Evidence window contract: every episode inside a valid day is block 1
    # (holdout days included; the stage never reads holdout_days,
    # holdout_calendar_days or train_fraction and never splits days).
    table["block"] = np.where(np.isin(day_indices, list(valid_set)), 1, -1).astype(np.int32)

    rle_offsets: list[int] = [0]
    rle_levels: list[int] = []
    rle_counts: list[int] = []
    for rle_item in all_rle:
        for lvl, cnt in rle_item:
            rle_levels.append(int(lvl))
            rle_counts.append(int(cnt))
        rle_offsets.append(len(rle_levels))

    table["rle_offset"] = np.array(rle_offsets, dtype=np.int64)
    table["rle_level_w"] = np.array(rle_levels, dtype=np.int32)
    table["rle_n"] = np.array(rle_counts, dtype=np.int32)

    # WR-02: isolate each sent artefact. One unusable stored candidate or device
    # record (a partial restore, a hand-edit, an artefact written by another
    # version) must not raise and fail the whole stage for every candidate and
    # device. A skipped entry keeps its signature_id and is given an empty claim
    # set below, so it still receives the documented n_runs-0 evidence entry and
    # the supervisor's evidence-needed predicate cannot loop on it.
    artefacts: list[SignatureArtefact] = []
    skipped_ids: list[str] = []
    for entry in candidates_raw:
        if not isinstance(entry, Mapping):
            # WR-01: a non-mapping entry (a list, str or int) has no
            # signature_id to key on and can never be replayed, so it is
            # dropped from the batch like any other unusable artefact.
            err: Exception = TypeError(
                f"candidate entry is {type(entry).__name__}, not a mapping"
            )
            sig_id = None
        else:
            try:
                artefacts.append(SignatureArtefact.from_dict(entry))
                continue
            except Exception as exc:  # noqa: BLE001 - one bad artefact must not fail the batch
                err = exc
                sig_id = (
                    str(entry.get("signature_id"))
                    if entry.get("signature_id") is not None
                    else None
                )
        if sig_id is not None and sig_id not in skipped_ids:
            skipped_ids.append(sig_id)
        # IN-01: the supervisor surfaces this progress event in the HA log (see
        # learning._read_stdout), so a skipped artefact stays visible without
        # failing the whole batch.
        print(
            json.dumps(
                {
                    "event": "progress",
                    "stage": "evidence",
                    "step": "skipped",
                    "id": sig_id,
                    "error": f"{type(err).__name__}: {err}",
                }
            ),
            flush=True,
        )

    residual_wh = residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, valid_days)
    val_res = replay(artefacts, table, block=1, residual_wh=residual_wh)

    claims = {
        art.signature_id: set(val_res.claims.get(art.signature_id, ()))
        for art in artefacts
    }
    for sig_id in skipped_ids:
        claims.setdefault(sig_id, set())
    # Plan 13-05 (D-05): the stage computes no validation figure, so val_res.claims is
    # left untouched; only the build_evidence copy drops the rows a tombstone matched.
    dismissed_rows: set[int] = set()
    row_ids = None
    if job_tombstones:
        row_starts = start_ms + table["start_i"] * step_ms
        matched = tombstones.match_rows(
            row_starts, table["dur_s"], table["kind"], job_tombstones, step_ms=step_ms
        )
        row_ids = np.full(len(table["start_i"]), "", dtype="<U64")
        for t_index, row in enumerate(matched):
            if row >= 0:
                dismissed_rows.add(int(row))
                row_ids[int(row)] = str(job_tombstones[t_index].get("id") or "")
    evidence_map = build_evidence(
        table,
        tombstones.exclude_dismissed(claims, dismissed_rows),
        start_ms=start_ms,
        step_ms=step_ms,
        day_bounds_ms=day_bounds_ms,
        valid_days=valid_days,
        now_iso=job.get("now_iso"),
        source="refresh",
        tz_name=job.get("tz_name"),
    )
    if job_tombstones_rev:
        for entry in evidence_map.values():
            entry["tombstones_rev"] = job_tombstones_rev
    if row_ids is not None:
        excluded_map = tombstones.attributed_ids(claims, row_ids)
        for sig_id, ids in excluded_map.items():
            if ids and sig_id in evidence_map:
                evidence_map[sig_id]["excluded_ids"] = ids
    evidence_path = stage_dir / "evidence.json"
    _write_atomic(evidence_path, canonical_json(evidence_map))
    return {
        "stage_dir": str(stage_dir),
        "result": str(evidence_path),
        "n": len(evidence_map),
    }


# The capture ``features`` columns the refit fit reads with plain ``np.percentile``
# (compile.fit_state_boxes). A non-finite value in any of them makes the whole
# assigned state's box NaN — the rise/fall/dur/plateau percentiles are not
# isfinite-guarded (only the phase-share boxes are) — so a capture row that cannot
# supply a finite value for each is dropped from the fit rather than appended as NaN.
_FIT_REQUIRED_FEATURES: tuple[str, ...] = ("rise_w", "fall_w", "dur_s", "plateau_w")


def _finite_feature(row: Mapping, key: str) -> float | None:
    """Coerce one captured feature to a finite float, else None.

    A missing, non-numeric or NaN/Inf value (a hand-edited or partially written
    capture) yields None, so the caller can drop the offending row instead of
    appending a non-finite value that would poison a state's boxes.
    """
    features = row.get("features")
    value = features.get(key) if isinstance(features, Mapping) else None
    if value is None:
        return None
    try:
        coerced = float(value)
    except (TypeError, ValueError):
        return None
    return coerced if np.isfinite(coerced) else None


def _fit_only_table(
    episodes: Mapping[str, np.ndarray],
    feature_rows: Sequence[Mapping],
) -> dict[str, np.ndarray]:
    """episodes plus one appended row per *usable* unmapped capture, fit columns only.

    An unmapped capture (no anchored episode row) contributes its stored
    ``features`` snapshot — the preview fit's row layout — to the refit fit table,
    but never to a replayed table: the appended rows carry only the columns the
    fit reads (the rise/fall/dur/plateau boxes, the three phase shares, hour and
    dow). Every other column stays the original array, which the fit never indexes
    past its length.

    Phase shares are routed by the capture's own basis (D-27): a capture whose
    features carry ``share_basis: "whole"`` fills the whole-step columns
    (``l*_share``) and leaves the ``_first`` columns NaN; an older capture
    (first-difference reading) fills the ``_first`` columns only and leaves the
    whole-step columns NaN, so a fit never mixes the two readings and old
    captures never count towards ``MIN_PHASE_RUNS``.

    A capture whose required numeric fit feature (rise/fall/dur/plateau) is missing
    or non-finite is DROPPED, never appended as NaN. A NaN rise would be assigned by
    ``_refit_from_rows`` to the nearest-rise state (every containment test is False
    for NaN and an all-NaN ``min`` key returns index 0), and ``fit_state_boxes`` would
    then turn that whole state's rise/fall/dur/plateau boxes NaN. That NaN-boxed
    artefact replays to nothing, and because the D-17 gate is ``proposed_S >=
    active_S`` it PASSES when the active artefact also scores 0 — and its NaN boxes
    are then serialized into capture_refit.json. The appended rows are exactly the
    captures with all four features finite; the caller derives their table indices
    from the returned length.
    """
    n_base = len(episodes["start_i"])
    table = dict(episodes)

    usable = [
        row
        for row in feature_rows
        if all(_finite_feature(row, key) is not None for key in _FIT_REQUIRED_FEATURES)
    ]

    def _float_column(key: str) -> np.ndarray:
        values: list[float] = []
        for row in usable:
            # A required key is finite here (the row passed the filter above); the
            # optional phase-share columns fall back to NaN, which fit_state_boxes
            # ignores, exactly as a missing value did before.
            value = _finite_feature(row, key)
            values.append(float("nan") if value is None else value)
        base = np.asarray(
            episodes.get(key, np.full(n_base, np.nan, dtype=np.float64)), dtype=np.float64
        )
        return np.concatenate([base, np.asarray(values, dtype=np.float64)])

    for key in ("rise_w", "fall_w", "dur_s", "plateau_w"):
        table[key] = _float_column(key)

    def _is_whole_step(row: Mapping) -> bool:
        features = row.get("features")
        basis = features.get("share_basis") if isinstance(features, Mapping) else None
        return basis == "whole"

    def _share_columns(whole_key: str, first_key: str) -> None:
        whole_values: list[float] = []
        first_values: list[float] = []
        for row in usable:
            value = _finite_feature(row, whole_key)
            value = float("nan") if value is None else value
            if _is_whole_step(row):
                whole_values.append(value)
                first_values.append(float("nan"))
            else:
                whole_values.append(float("nan"))
                first_values.append(value)
        base_whole = np.asarray(
            episodes.get(whole_key, np.full(n_base, np.nan, dtype=np.float64)),
            dtype=np.float64,
        )
        base_first = np.asarray(
            episodes.get(first_key, np.full(n_base, np.nan, dtype=np.float64)),
            dtype=np.float64,
        )
        table[whole_key] = np.concatenate(
            [base_whole, np.asarray(whole_values, dtype=np.float64)]
        )
        table[first_key] = np.concatenate(
            [base_first, np.asarray(first_values, dtype=np.float64)]
        )

    for phase in ("l1", "l2", "l3"):
        _share_columns(f"{phase}_share", f"{phase}_share_first")

    for key in ("hour", "dow"):
        values_int: list[int] = []
        for row in usable:
            features = row.get("features")
            raw = features.get(key) if isinstance(features, Mapping) else None
            if raw is None:
                values_int.append(0)
                continue
            try:
                values_int.append(int(raw))
            except (TypeError, ValueError):
                # Same guard as examples._int_or_zero: a hand-edited/partially
                # written capture's hour/dow can be absent or non-numeric, and
                # int() raising here would drop every device's refit. Default 0.
                values_int.append(0)
        table[key] = np.concatenate(
            [np.asarray(episodes[key], dtype=np.int32), np.asarray(values_int, dtype=np.int32)]
        )
    return table


def _assign_union_rows(
    states: Sequence[object],
    table: Mapping[str, np.ndarray],
    union_idx: Sequence[int],
) -> list[list[int]]:
    """Assign each union episode to its state: rise-box containment, else nearest p50.

    Shared by ``_refit_from_rows`` and ``refit_device_ranges`` so the count of
    re-fitted states can never disagree with what the fit actually did.
    """
    per_state: list[list[int]] = [[] for _ in states]
    if not states:
        return per_state
    for idx in union_idx:
        rise = float(table["rise_w"][idx])
        containing = [
            si for si, st in enumerate(states) if st.rise_w.lo <= rise <= st.rise_w.hi
        ]
        if containing:
            si = containing[0]
        else:
            si = min(
                range(len(states)),
                key=lambda s: abs(float(states[s].rise_w.p50) - rise),
            )
        per_state[si].append(int(idx))
    return per_state


def _refit_from_rows(
    current: SignatureArtefact,
    table: Mapping[str, np.ndarray],
    union_idx: Sequence[int],
    threshold_w: float,
    *,
    provenance: Mapping[str, object],
    grid_s: int | None = None,
) -> SignatureArtefact:
    """Fit a device's states from a union of episode rows (shared, Plan 04-12/09-05).

    Each union episode is assigned to the current artefact's state whose rise box
    contains its rise_w, else the state with the nearest rise p50. A state with
    fewer than MIN_TRAIN_EPISODES union episodes keeps its current boxes, so a
    retrain never drops a state. The time prior comes from the union rows with
    compile's Laplace+1 formula. The returned artefact keeps the current
    signature_id, kind, label, category, session and constraints, with the given
    provenance and empty scores (``_refit_scores`` fills them).

    DET-13 (D-31): ``grid_s`` names the table's measured grid. When it differs
    from the stored grid the extraction is re-stamped with ``grid_s`` only when
    every state was fitted from at least MIN_TRAIN_EPISODES union rows; a state
    that kept its old boxes makes the stored extraction stay as it is and adds
    ``regrid: "kept_old_grid"`` and ``regrid_reason: "state_without_rows"`` to
    the provenance, so a visible grid_mismatch never becomes a silent
    never-detecting device. ``edge_threshold_w`` and every other extraction key
    stay as stored (research A16). ``grid_s`` None or equal to the stored grid
    is exactly the old behaviour.
    """
    per_state = _assign_union_rows(current.states, table, union_idx)

    new_states: list[object] = []
    for si, st in enumerate(current.states):
        indices = per_state[si]
        if len(indices) >= MIN_TRAIN_EPISODES:
            new_states.append(
                fit_state_boxes(
                    table,
                    np.array(indices, dtype=np.int64),
                    threshold_w,
                    name=st.name,
                )
            )
        else:
            # Too few union episodes: keep the current boxes (never drop a state).
            new_states.append(st)
    all_refitted = all(
        len(per_state[si]) >= MIN_TRAIN_EPISODES for si in range(len(current.states))
    )
    extraction: Mapping[str, object] = current.extraction
    out_provenance: dict[str, object] = dict(provenance)
    if grid_s is not None and int(grid_s) != _grid_s({"extraction": current.extraction}):
        if all_refitted:
            extraction = {**current.extraction, "grid_s": int(grid_s)}
        else:
            out_provenance["regrid"] = "kept_old_grid"
            out_provenance["regrid_reason"] = "state_without_rows"

    union_arr = np.array(list(union_idx), dtype=np.int64)
    n_union = len(union_idx)
    if n_union > 0:
        hour_counts = np.bincount(table["hour"][union_arr].astype(int), minlength=24)[:24]
        hour_smoothed = (hour_counts + 1.0) / (n_union + 24.0)
        dow_counts = np.bincount(table["dow"][union_arr].astype(int), minlength=7)[:7]
        dow_smoothed = (dow_counts + 1.0) / (n_union + 7.0)
        time_prior: dict[str, list[float]] = {
            "hour": [round(float(x), 4) for x in hour_smoothed],
            "dow": [round(float(x), 4) for x in dow_smoothed],
        }
    else:
        time_prior = dict(current.time_prior)

    return SignatureArtefact(
        schema_version=current.schema_version,
        signature_id=current.signature_id,
        kind=current.kind,
        label=current.label,
        category=current.category,
        extraction=extraction,
        states=tuple(new_states),
        session=current.session,
        time_prior=time_prior,
        constraints=current.constraints,
        provenance=out_provenance,
        scores={},
    )


def refit_device_ranges(
    current: SignatureArtefact | Mapping[str, object] | None,
    table: Mapping[str, np.ndarray],
    threshold_w: float,
    *,
    provenance: Mapping[str, object],
    grid_s: int | None = None,
) -> tuple[SignatureArtefact | None, dict[str, object]]:
    """Re-fit one switched device's ranges from a union of episode rows (D-24).

    Shared by the replay's re-learned row and the corrected-range stage (plan
    26-14), so the two can never select different rows or fit differently.

    The union is chosen with ``score.replay`` on block 0 of ``table``, using a
    selection copy of ``current`` in which every state without a ``share_basis``
    stamp has its ``phase_share`` removed: a union chosen by a legacy range would
    reject the corrected rows those shares were fitted on (26-RESEARCH Code Path
    9). ``current`` is never mutated - the deep copy is the only thing changed.
    Each state is then re-fitted through ``_refit_from_rows``; ``record`` carries
    ``n_union``, ``states_refitted``, ``phase_check_dropped`` (names of states
    that had a phase range and lost it) and, when no artefact is produced, the
    ``reason`` (``not_switched`` for a program or missing artefact,
    ``empty_union`` when no row is claimed).

    No gate runs here: the gate stays with the caller, and ``table`` is taken as
    given, so dismissed runs are the caller's business too. The corrected-range
    stage (plan 26-14) demotes dismissed rows before the union exactly as
    ``refit`` does and gates the result; the replay's re-learned row (D-24)
    demotes nothing and applies no gate.

    DET-13 (D-31): ``grid_s`` is the table's measured grid, forwarded to
    ``_refit_from_rows``; None (the grid was assumed, or no grid is known) keeps
    the stored extraction. The returned record carries the ``regrid`` and
    ``regrid_reason`` provenance keys unchanged when ``_refit_from_rows`` set
    them.
    """
    record: dict[str, object] = {
        "reason": None,
        "n_union": 0,
        "states_refitted": 0,
        "phase_check_dropped": [],
    }
    if isinstance(current, Mapping):
        try:
            current = SignatureArtefact.from_dict(current)
        except (KeyError, TypeError, ValueError):
            return None, {**record, "reason": "not_switched"}
    if current is None or getattr(current, "kind", None) != "switched":
        return None, {**record, "reason": "not_switched"}

    # Selection copy: states with no share_basis stamp read their phase range
    # the legacy way, which would reject whole-step shares in the union.
    selection_states = tuple(
        st
        if getattr(st, "share_basis", None) is not None
        else replace(st, phase_share=None)
        for st in current.states
    )
    selection = replace(current, states=selection_states)
    work_table: Mapping[str, np.ndarray] = table
    if "block" not in work_table:
        work_table = {
            **table,
            "block": np.zeros(len(table.get("start_i", [])), dtype=np.int32),
        }
    claims = replay([selection], work_table, block=0).claims.get(
        selection.signature_id, set()
    )
    union_idx = sorted(
        int(i)
        for i in claims
        if int(work_table["kind"][int(i)]) == 0
    )
    record["n_union"] = len(union_idx)
    if not union_idx or not current.states:
        return None, {**record, "reason": "empty_union"}

    per_state = _assign_union_rows(current.states, table, union_idx)
    if grid_s is not None:
        new_art = _refit_from_rows(
            current, table, union_idx, threshold_w, provenance=provenance, grid_s=grid_s
        )
    else:
        new_art = _refit_from_rows(
            current, table, union_idx, threshold_w, provenance=provenance
        )
    if "regrid" in new_art.provenance:
        record["regrid"] = new_art.provenance["regrid"]
    if "regrid_reason" in new_art.provenance:
        record["regrid_reason"] = new_art.provenance["regrid_reason"]
    record["states_refitted"] = sum(
        1 for indices in per_state if len(indices) >= MIN_TRAIN_EPISODES
    )
    record["phase_check_dropped"] = [
        st.name
        for si, st in enumerate(current.states)
        if st.phase_share is not None and new_art.states[si].phase_share is None
    ]
    return new_art, record


def _refit_scores(
    new_art: SignatureArtefact,
    table: Mapping[str, np.ndarray],
    block_residual_wh: Mapping[str, float],
    validated: bool,
    *,
    residual: np.ndarray | None,
    phases: Mapping[str, np.ndarray] | None,
    day_bounds_ms: Sequence[int],
    start_ms: int | None,
    step_ms: int | None,
    suppress_alignment: bool,
    val_days: Sequence[int],
    conflicts: int,
) -> tuple[SignatureArtefact, ReplayResult]:
    """Score a refitted artefact like compile_score/refit do (shared, Plan 09-05).

    Train and val shares are fractions of each block's residual energy; the D-16
    ``validation_error_pct`` replays the validation days of the residual when
    ``validated`` and a residual plus its grid are available, else stays None.
    Returns the artefact with its scores filled in, plus the block-1 replay of the
    refitted artefact, so ``refit`` reuses that replay for ``new_S`` instead of
    recomputing the identical one.
    """
    train_res = replay([new_art], table, block=0, residual_wh=float(block_residual_wh["train"]))
    train_stats = train_res.per_signature.get(new_art.signature_id, {})
    train_denom = train_res.denominator_wh
    t_share = float(train_stats.get("claimed_wh", 0.0)) / train_denom if train_denom > 0 else 0.0

    val_res = replay([new_art], table, block=1, residual_wh=float(block_residual_wh["val"]))
    v_stats = val_res.per_signature.get(new_art.signature_id, {})
    val_denom = val_res.denominator_wh
    v_share = float(v_stats.get("claimed_wh", 0.0)) / val_denom if val_denom > 0 else 0.0

    err_pct: float | None = None
    if validated and residual is not None and start_ms is not None and step_ms is not None:
        val_days_list = [int(d) for d in val_days]
        sample_day = (
            np.searchsorted(
                np.array(day_bounds_ms, dtype=np.int64),
                int(start_ms) + np.arange(len(residual), dtype=np.int64) * int(step_ms),
                side="right",
            )
            - 1
        )
        r_val = np.where(np.isin(sample_day, val_days_list), residual, np.nan)
        claimed_rows = [
            int(i)
            for i in val_res.claims.get(new_art.signature_id, set())
            if int(table["kind"][int(i)]) == 0
        ]
        reference_wh = float(np.sum(table["energy_wh"][claimed_rows])) if claimed_rows else 0.0
        err_pct = validation_error_pct(
            new_art.to_dict(),
            r_val,
            float(step_ms) / 1000.0,
            reference_wh,
            phases=phases if phases else None,
            suppress_alignment=suppress_alignment,
        )

    return SignatureArtefact(
        schema_version=new_art.schema_version,
        signature_id=new_art.signature_id,
        kind=new_art.kind,
        label=new_art.label,
        category=new_art.category,
        extraction=new_art.extraction,
        states=new_art.states,
        session=new_art.session,
        time_prior=new_art.time_prior,
        constraints=new_art.constraints,
        provenance=new_art.provenance,
        scores={
            "train": {"share": round(t_share, 3), "n": int(train_stats.get("n", 0))},
            "val": (
                {"share": round(v_share, 3), "n": int(v_stats.get("n", 0))} if validated else None
            ),
            "validated": validated,
            "conflicts": conflicts,
            "validation_error_pct": err_pct,
            "validation_basis": "learning_split" if err_pct is not None else None,
        },
    ), val_res


def _refit_insufficient(
    *, holdout_days: int, step_ms: int, fit_cutoff_ms: int | None = None
) -> dict[str, object]:
    """The one insufficient_data refit verdict (D-21, review L359@3fab1ca).

    Every insufficient_data exit — a split_days ValueError (fewer than two
    pre-holdout days), a zero validation-block residual energy, an empty
    validation block — is built here, so the key set can never differ by exit
    path: the D-17 gate and the score pair are null, the difference counters are
    zero and the fit-run list is empty. ``fit_cutoff_ms`` is carried when the
    split already fixed it, else None.
    """
    return {
        "reason": "insufficient_data",
        "passed": False,
        "gate": None,
        "current_S": None,
        "new_S": None,
        "holdout_days": int(holdout_days),
        "step_ms": int(step_ms),
        "fit_cutoff_ms": None if fit_cutoff_ms is None else int(fit_cutoff_ms),
        "n_added": 0,
        "n_already_counted": 0,
        "added_first_ms": None,
        "added_last_ms": None,
        "fit_runs": [],
    }


def _retention_passes(kept_x: int, kept_y: int) -> bool:
    """D-24: the refit keeps at least MERGE_RETENTION_MIN_PCT % of the current
    model's claimed pre-holdout rows. Integer arithmetic so the boundary is exact
    (100 * kept_x >= MERGE_RETENTION_MIN_PCT * kept_y), never a float fraction.
    A device with no such rows (kept_y == 0) passes.
    """
    if kept_y <= 0:
        return True
    return 100 * int(kept_x) >= MERGE_RETENTION_MIN_PCT * int(kept_y)


def _multimodal(
    added: Sequence[int],
    claimed: Sequence[int],
    table: Mapping[str, np.ndarray],
) -> bool:
    """D-24 display-only flag: True when the runs the merge adds and the runs the
    device already claims have rise_w or dur_s p10-p90 bands that do not overlap
    (lo_added > hi_claimed or lo_claimed > hi_added). False when either side is
    empty. The flag never changes the verdict.
    """
    if len(added) == 0 or len(claimed) == 0:
        return False
    added_arr = np.asarray(list(added), dtype=np.int64)
    claimed_arr = np.asarray(list(claimed), dtype=np.int64)
    lo_p, hi_p = MERGE_MULTIMODAL_BAND
    for feat in ("rise_w", "dur_s"):
        a_lo, a_hi = (float(x) for x in np.percentile(table[feat][added_arr], [lo_p, hi_p]))
        c_lo, c_hi = (float(x) for x in np.percentile(table[feat][claimed_arr], [lo_p, hi_p]))
        if a_lo > c_hi or c_lo > a_hi:
            return True
    return False


def refit(job: Mapping) -> dict:
    """Execute the refit stage: locally retrain a device on the union of its own
    and its merged candidates' train episodes (D-13, D-14, MRG-03).

    The episode table comes from the shared build_episode_table helper (Plan
    04-13) with extract's split_days/block_of block marking on a fresh split over
    the current buffer; every refitted state comes from compile.fit_state_boxes on
    that same table (no copy of either sequence). The union = the kind-0 train
    episodes claimed by the current artefact or any extra (merged-candidate)
    artefact, as a SET so a run claimed by both is fitted once (D-14); each union
    episode is assigned to the current artefact's state whose rise box contains
    its rise_w, else the state with the nearest rise p50. A state with fewer than
    MIN_TRAIN_EPISODES union episodes keeps its current boxes, so a retrain never
    drops a state.

    MRG-03: the job's ``holdout_calendar_days`` is a REQUIRED key (no default) and
    must be at least one day, so a fit can never run over the 7-day holdout; the
    split uses ``holdout_from_day=calendar_holdout_start(total_days, ...)`` exactly
    as extract does for the shadow pass. Fitting and validation use only days
    before the holdout; a run starting exactly at the first holdout day counts as
    a holdout run (block_of), never a fit run.

    The stage no longer decides acceptance: it runs the D-17 gate on the block-1
    validation days (the same capture-free gate a learning proposal passes, no
    second gate), then — only if the gate passed — the MRG-03 competitive
    same-holdout A/B (D-20) and the D-24 retention gate. reason is the first check
    that failed: insufficient_data (split, covered holdout days), gate_failed,
    ab_failed, retention_failed, else gated. Every gated/ab_failed/retention_failed
    verdict carries ``ab`` {current_S, new_S, current_conflict_wh, new_conflict_wh}
    (5-decimal floats), ``kept_x``/``kept_y`` (ints) and ``multimodal`` (bool); a
    gate_failed verdict carries none of these, and insufficient_data keeps Plan
    14-01's one helper key set. The refitted artefact (with proposal_gate) is
    written only for a gated verdict. The refitted artefact keeps the current
    signature_id, kind and label, with provenance {"source": "union", "aliases":
    [extra signature ids]}. Every result carries the interfaces key set of
    Plan 14-01: reason, passed, gate, current_S, new_S, holdout_days, step_ms,
    fit_cutoff_ms, n_added, n_already_counted, added_first_ms, added_last_ms,
    fit_runs and — only when the gate passes — artefact (with proposal_gate).
    """
    buffer_path = job["buffer_path"]
    stage_dir = Path(job["stage_dir"])
    stage_dir.mkdir(parents=True, exist_ok=True)

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    first_weekday = int(job.get("first_weekday", 0))
    # MRG-03/T-14-31: the holdout is a required key with no default; an inherited
    # 0 (the job_extract spread carries 0 for a production extract) raises here,
    # which the HA side records as a refit error, so a fit can never run on the
    # holdout.
    holdout_calendar_days = int(job["holdout_calendar_days"])
    if holdout_calendar_days < 1:
        raise ValueError("refit: holdout_calendar_days must be at least 1 day")
    train_fraction = float(job.get("train_fraction", 0.7))
    enabled_event_types = job.get("enabled_event_types", ["step", "cycle_shape", "continuous"])
    metered_channels = job.get("metered_channels", [])
    phase_channels = job.get("phase_channels", {})
    validated = bool(job.get("validated", False))
    # Plan 13-05 (D-04/D-05): a dismissed run never enters a device refit's union.
    job_tombstones = job.get("tombstones") or ()

    start_ms = day_bounds_ms[0]
    end_ms = day_bounds_ms[-1]
    step_ms = grid_s * 1000

    series = load_residual(
        buffer_path,
        start_ms,
        end_ms,
        step_ms,
        metered_channels,
        phase_channels,
    )
    r = series.residual

    total_days = len(day_bounds_ms) - 1
    holdout_from_day = calendar_holdout_start(total_days, holdout_calendar_days)
    fit_cutoff_ms = (
        int(day_bounds_ms[holdout_from_day])
        if 0 <= holdout_from_day < len(day_bounds_ms)
        else None
    )
    valid_days = data_days(r, start_ms, step_ms, day_bounds_ms)
    n_dropped = total_days - len(valid_days)

    def _insufficient() -> dict:
        result = _refit_insufficient(
            holdout_days=holdout_calendar_days,
            step_ms=step_ms,
            fit_cutoff_ms=fit_cutoff_ms,
        )
        _write_atomic(stage_dir / "refit.json", canonical_json(result))
        return {
            "stage_dir": str(stage_dir),
            "result": str(stage_dir / "refit.json"),
            "reason": "insufficient_data",
            "passed": False,
        }

    try:
        split = split_days(
            valid_days,
            train_fraction=train_fraction,
            holdout_from_day=holdout_from_day,
            n_dropped=n_dropped,
        )
    except ValueError:
        # D-21: fewer than two pre-holdout days is a normal outcome, not a crash.
        return _insufficient()

    # D-21 (MRG-03): the covered-holdout check runs BEFORE the D-17 gate. A
    # holdout with fewer than MIN_COVERED_HOLDOUT_DAYS valid days is a normal
    # insufficient_data outcome, so no gate and no A/B ever run on too few
    # held-out days. "Covered" is split.holdout's length: the valid holdout days
    # (>= MIN_DAY_COVERAGE finite samples), the same notion
    # engine/validation/report.py's `_refusal_reason` uses (review L70@3fab1ca).
    if len(split.holdout) < MIN_COVERED_HOLDOUT_DAYS:
        return _insufficient()

    # Episode table through the shared helper (block assignment below stays
    # here, exactly like extract). The transient session-only clustering
    # columns are not used by refit; pop them like rescore does.
    table, _all_rle, threshold_w = build_episode_table(
        r,
        series.phases,
        start_ms,
        step_ms,
        day_bounds_ms,
        first_weekday,
        enabled_event_types,
    )
    table.pop("peak_w", None)
    table.pop("n_segments", None)

    start_ts_arr = start_ms + table["start_i"] * step_ms
    blocks = block_of(start_ts_arr, day_bounds_ms, split)
    table["block"] = blocks

    # Plan 13-05 (D-04/D-05): demote dismissed training rows before the union and the
    # refitted scores, so a dismissed run never enters a refit; block 1 (validation)
    # is untouched, so the gate verdict is unchanged.
    tombstones.apply_tombstones(
        table, start_ms=start_ms, step_ms=step_ms, tombstones=job_tombstones
    )

    block_residual_wh = {
        "train": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.train),
        "val": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.val),
    }
    # D-21: an empty validation block or a zero validation residual is a normal
    # outcome, never a vacuous 0.0 >= 0.0 pass on the gate.
    if not bool(np.any(table["block"] == 1)) or float(block_residual_wh["val"]) <= 0.0:
        return _insufficient()

    current = SignatureArtefact.from_dict(job["current"])
    extra = [SignatureArtefact.from_dict(a) for a in job.get("extra", [])]
    artefacts = [current, *extra]

    # Union of kind-0 train episodes claimed by any of the artefacts (D-14: a SET,
    # so a row claimed by both the device and a merged candidate is fitted once).
    union_res = replay(artefacts, table, block=0, residual_wh=float(block_residual_wh["train"]))
    device_claims = {
        int(i)
        for i in union_res.claims.get(current.signature_id, set())
        if int(table["kind"][int(i)]) == 0
    }
    alias_claims: set[int] = set()
    for art in extra:
        alias_claims |= {
            int(i)
            for i in union_res.claims.get(art.signature_id, set())
            if int(table["kind"][int(i)]) == 0
        }
    union_idx = sorted(device_claims | alias_claims)

    added = sorted(alias_claims - device_claims)
    n_added = len(added)
    n_already_counted = len(device_claims)
    added_starts = [int(start_ms) + int(table["start_i"][int(i)]) * step_ms for i in added]
    fit_runs = sorted(
        (
            [int(start_ms) + int(table["start_i"][int(i)]) * step_ms, float(table["dur_s"][int(i)])]
            for i in union_idx
        ),
        key=lambda row: row[0],
    )

    # Fit the states from the union (shared with the capture_refit stage), then
    # score the refitted artefact like compile_score does.
    # DET-13 (D-31): re-grid only when the HA side says the job grid was
    # measured; an assumed grid (or an absent flag) keeps the stored stamp.
    regrid_to = int(job["grid_s"]) if job.get("grid_measured") is True else None
    if regrid_to is not None:
        new_art = _refit_from_rows(
            current,
            table,
            union_idx,
            threshold_w,
            provenance={"source": "union", "aliases": [a.signature_id for a in extra]},
            grid_s=regrid_to,
        )
    else:
        new_art = _refit_from_rows(
            current,
            table,
            union_idx,
            threshold_w,
            provenance={"source": "union", "aliases": [a.signature_id for a in extra]},
        )
    conflicts_cnt = len(union_res.conflicts_with.get(current.signature_id, set()))
    new_art, _new_val = _refit_scores(
        new_art,
        table,
        block_residual_wh,
        validated,
        residual=r,
        phases=series.phases or None,
        day_bounds_ms=day_bounds_ms,
        start_ms=start_ms,
        step_ms=step_ms,
        suppress_alignment="short_event" not in enabled_event_types,
        val_days=split.val,
        conflicts=conflicts_cnt,
    )

    # D-17 gate, capture-free (a merge carries no capture windows), the same gate
    # a learning proposal passes; current_S/new_S are its block-1 pair.
    gate = _gate_excluding_captures(
        new_art,
        current,
        table,
        float(block_residual_wh["val"]),
        capture_windows=(),
        start_ms=start_ms,
        step_ms=step_ms,
    )
    gate_passed = bool(gate.get("passed"))

    # MRG-03/D-20 (RESEARCH Pitfall 3): a union that widens its boxes into another
    # confirmed device's runs must not be proposed merely because it scores no
    # worse replayed alone. Check the reasons in order — insufficient_data (split,
    # covered days, val block), gate_failed, ab_failed, then (Task 2) retention —
    # and report the first failing one; the later checks do not run. A gate_failed
    # verdict carries no `ab` (the A/B never ran).
    reason = "gate_failed"
    ab: dict[str, float] | None = None
    retained = 0
    retention_y = 0
    multimodal = False
    if gate_passed:
        # The other confirmed devices (job "competitors", artefact dicts, may be
        # empty), deduplicated by signature id in list order and with the target's
        # own id dropped: score.replay keys claims and per_signature by signature
        # id, so a duplicate or a self competitor would collide and read as a
        # conflict (review L360@3fab1ca).
        target_sig = current.signature_id
        competitors: list[SignatureArtefact] = []
        seen_comp: set[str] = {target_sig}
        for raw in job.get("competitors") or []:
            comp = SignatureArtefact.from_dict(raw)
            if comp.signature_id in seen_comp:
                continue
            seen_comp.add(comp.signature_id)
            competitors.append(comp)

        # Replay current vs refit on block 2 (the held-out days) with every
        # competitor present, against the block-2 residual energy. Target S counts
        # only the target's UNIQUE energy (its conflicted energy is excluded), so a
        # refit that only gains by taking contested rows does not score higher;
        # conflict share is the block's total conflict energy over the residual.
        holdout_residual_wh = residual_energy_wh(
            r, start_ms, step_ms, day_bounds_ms, split.holdout
        )
        cur_ab = replay(
            [current, *competitors], table, block=2, residual_wh=holdout_residual_wh
        )
        new_ab = replay(
            [new_art, *competitors], table, block=2, residual_wh=holdout_residual_wh
        )
        denom = cur_ab.denominator_wh
        if denom > 0.0:
            cur_S = (
                float(cur_ab.per_signature.get(target_sig, {}).get("unique_wh", 0.0)) / denom
            )
            new_S = (
                float(new_ab.per_signature.get(target_sig, {}).get("unique_wh", 0.0)) / denom
            )
            cur_conflict = float(cur_ab.conflict_wh) / denom
            new_conflict = float(new_ab.conflict_wh) / denom
        else:
            cur_S = new_S = cur_conflict = new_conflict = 0.0
        ab = {
            "current_S": round(cur_S, 5),
            "new_S": round(new_S, 5),
            "current_conflict_wh": round(float(cur_ab.conflict_wh), 5),
            "new_conflict_wh": round(float(new_ab.conflict_wh), 5),
        }
        # MRG-04 edge (precision): a NaN/inf never reaches the result; the exit
        # goes through the one insufficient_data builder (carrying no ab).
        if not all(np.isfinite(v) for v in ab.values()):
            return _insufficient()
        ab_passed = (
            new_S >= cur_S
            and new_conflict <= cur_conflict + MERGE_AB_CONFLICT_ALLOWANCE
        )
        # D-24 retention: kept_y = the kind-0 rows on blocks 0 and 1 the current
        # model claims ALONE (one replay per block, union of claims); kept_x = how
        # many of exactly those rows the refit still claims alone. A device with no
        # such rows (kept_y == 0) passes.
        cur0 = replay(
            [current], table, block=0, residual_wh=float(block_residual_wh["train"])
        )
        cur1 = replay(
            [current], table, block=1, residual_wh=float(block_residual_wh["val"])
        )
        kept_y_rows = {
            int(i)
            for i in (
                cur0.claims.get(target_sig, set()) | cur1.claims.get(target_sig, set())
            )
            if int(table["kind"][int(i)]) == 0
        }
        new0 = replay(
            [new_art], table, block=0, residual_wh=float(block_residual_wh["train"])
        )
        new_rows = {int(i) for i in new0.claims.get(target_sig, set())}
        new_rows |= {int(i) for i in _new_val.claims.get(target_sig, set())}
        retained = len(kept_y_rows & new_rows)
        retention_y = len(kept_y_rows)
        # D-12/D-24 display-only multimodality: the added runs vs the device's own.
        multimodal = _multimodal(added, device_claims, table)
        if not ab_passed:
            reason = "ab_failed"
        elif _retention_passes(retained, retention_y):
            reason = "gated"
        else:
            reason = "retention_failed"

    passed = reason == "gated"
    refit_dict: dict[str, object] = {
        "reason": reason,
        "passed": passed,
        "gate": dict(gate),
        "current_S": gate.get("active_S"),
        "new_S": gate.get("proposed_S"),
        "holdout_days": holdout_calendar_days,
        "step_ms": step_ms,
        "fit_cutoff_ms": fit_cutoff_ms,
        "n_added": n_added,
        "n_already_counted": n_already_counted,
        "added_first_ms": min(added_starts) if added_starts else None,
        "added_last_ms": max(added_starts) if added_starts else None,
        "fit_runs": fit_runs,
    }
    if ab is not None:
        refit_dict["ab"] = ab
        refit_dict["kept_x"] = int(retained)
        refit_dict["kept_y"] = int(retention_y)
        refit_dict["multimodal"] = bool(multimodal)
    if passed:
        art = new_art.to_dict()
        art["proposal_gate"] = dict(gate)
        refit_dict["artefact"] = art
    refit_path = stage_dir / "refit.json"
    _write_atomic(refit_path, canonical_json(refit_dict))

    return {
        "stage_dir": str(stage_dir),
        "result": str(refit_path),
        "reason": str(refit_dict["reason"]),
        "passed": passed,
    }


def capture_refit(job: Mapping) -> dict:
    """Execute the capture_refit stage: refit a confirmed device from captured runs (CAP-13, D-09).

    The niced worker (no Home Assistant) turns captured runs aimed at a confirmed
    switched device into a refitted candidate and judges it with the unchanged
    D-17 gate on validation days that exclude every captured run — the shared
    ``_gate_excluding_captures``/``_capture_gate_table`` path (D-10), so this stage
    never adds a second gate path. The device itself is never changed here: the
    result is a proposal the HA side routes through ``async_set_proposal``.

    The union is the kind-0 train rows the current artefact already claims plus each
    capture's anchored rows (set semantics, so a captured run already claimed is
    not counted twice). An unmapped capture contributes its stored features row to
    the fit table only, never to a replay, and is counted in ``n_unmapped``.

    A device that raises yields an entry with reason ``error`` and the exception's
    type name, and the other devices are still processed; loading the run's tables
    is outside that isolation, so a failure there fails the stage.
    """
    stage_dir = Path(job.get("stage_dir", "."))
    validated = bool(job.get("validated", False))
    captures_snapshot_at = job.get("captures_snapshot_at")
    capture_windows = job.get("capture_windows") or []
    devices = job.get("devices") or []

    episodes = load_episodes(stage_dir / "episodes.npz")
    with open(stage_dir / "digest_meta.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
    threshold_w = float(meta.get("edge_threshold_w", 120))
    block_residual = meta["block_residual_wh"]
    val_residual = float(block_residual["val"])
    val_days = [int(d) for d in (meta.get("days", {}).get("val") or [])]

    # The residual grid (origin, step) and the D-16 residual come from the run's
    # extract dir, never from the buffer (the extract stage already wrote them).
    start_ms: int | None = None
    step_ms: int | None = None
    residual_r: np.ndarray | None = None
    res_phases: Mapping[str, np.ndarray] | None = None
    res_suppress = False
    day_bounds_ms: list[int] = []
    residual_path = stage_dir / "residual.npz"
    if residual_path.is_file():
        with np.load(str(residual_path), allow_pickle=False) as residual_data:
            start_ms = int(residual_data["start_ms"][0])
            step_ms = int(residual_data["step_ms"][0])
            residual_r = np.asarray(residual_data["r"], dtype=np.float64)
            day_bounds_ms = [
                int(b) for b in np.asarray(residual_data["day_bounds_ms"], dtype=np.int64)
            ]
            res_suppress = bool(int(residual_data["suppress_alignment"][0]))
            phase_keys = [k for k in ("l1", "l2", "l3") if k in residual_data.files]
            if phase_keys:
                res_phases = {
                    k: np.asarray(residual_data[k], dtype=np.float64) for k in phase_keys
                }

    # DET-13 (D-31): the grid the capture_refit table was built on. Only a job
    # whose grid the HA side measured may re-grid a device.
    meta_grid = meta.get("grid_s")
    if meta_grid is not None:
        refit_grid = int(meta_grid)
    elif step_ms:
        refit_grid = int(round(step_ms / 1000))
    else:
        refit_grid = 30

    def _device_entry(device: Mapping) -> dict[str, object]:
        """One device's result entry."""
        device_uuid = str(device.get("device_uuid", ""))
        signature_id = str(device.get("signature_id", ""))
        current = SignatureArtefact.from_dict(device["current"])
        captures = list(device.get("captures") or [])
        capture_ids = sorted(str(cap.get("capture_id", "")) for cap in captures)

        entry: dict[str, object] = {
            "device_uuid": device_uuid,
            "signature_id": signature_id,
            "reason": None,
            "passed": None,
            "proposed_S": None,
            "active_S": None,
            "basis": None,
            "artefact": None,
            "capture_ids": capture_ids,
            "n_unmapped": 0,
        }

        if current.kind == "program":
            # A single rise/fall pair never matches a stage template (RESEARCH Pitfall 1).
            entry["reason"] = "program_not_supported"
            return entry

        # Union: the kind-0 train rows the current artefact claims, plus each
        # capture's anchored rows (set semantics: no double count).
        current_claims = replay(
            [current], episodes, block=0, residual_wh=float(block_residual["train"])
        ).claims.get(current.signature_id, set())
        union_rows = {int(i) for i in current_claims if int(episodes["kind"][int(i)]) == 0}

        feature_rows: list[Mapping] = []
        for capture in captures:
            rows: set[int] = set()
            if start_ms is not None and step_ms is not None:
                try:
                    rows = _anchor_rows(
                        episodes,
                        start_ms,
                        step_ms,
                        float(capture["rise_ms"]),
                        float(capture["fall_ms"]),
                    )
                except (KeyError, TypeError, ValueError):
                    rows = set()
            if rows:
                # Plan 13-05 (D-04 global): a capture over a run the extract marked
                # dismissed never pulls it back into a refit, whichever target
                # dismissed it. capture_refit still never calls apply_tombstones.
                if "dismissed" in episodes:
                    dismissed_col = episodes["dismissed"]
                    rows = {r for r in rows if int(dismissed_col[r]) != 1}
                if rows:
                    union_rows |= rows
            else:
                feature_rows.append(capture)
        entry["n_unmapped"] = len(feature_rows)

        fit_table = episodes
        if feature_rows:
            # An unmapped capture teaches the fit only (its features row), never a
            # replayed table. A capture whose required numeric features are not finite
            # is dropped inside _fit_only_table, so it never poisons a state's boxes;
            # only the rows that survived the append join the union.
            fit_table = _fit_only_table(episodes, feature_rows)
            base = len(episodes["start_i"])
            n_appended = len(fit_table["rise_w"]) - base
            union_rows |= {base + i for i in range(n_appended)}

        # DET-13 (D-31, research A17/E7): unmapped capture features carry their
        # capture-time grid, so re-grid only with none of them in the fit.
        regrid_to = (
            refit_grid
            if job.get("grid_measured") is True and not feature_rows
            else None
        )
        capture_provenance = {
            "source": "capture",
            "capture_ids": capture_ids,
            "captures_snapshot_at": captures_snapshot_at,
        }
        if regrid_to is not None:
            proposed = _refit_from_rows(
                current,
                fit_table,
                sorted(union_rows),
                threshold_w,
                provenance=capture_provenance,
                grid_s=regrid_to,
            )
        else:
            proposed = _refit_from_rows(
                current,
                fit_table,
                sorted(union_rows),
                threshold_w,
                provenance=capture_provenance,
            )

        if not detection_differs(current.to_dict(), proposed.to_dict()):
            # A handful of added rows only moves the percentile boxes when a
            # capture lies in a tail, so many capture refits end here (RESEARCH A6).
            entry["reason"] = "no_change"
            return entry

        gate = _gate_excluding_captures(
            proposed,
            current,
            episodes,
            val_residual,
            capture_windows=capture_windows,
            start_ms=start_ms,
            step_ms=step_ms,
        )
        if gate.get("reason") == "insufficient_validation":
            entry["reason"] = "insufficient_validation"
            entry["passed"] = False
            return entry

        scored, _proposed_val = _refit_scores(
            proposed,
            episodes,
            block_residual,
            validated,
            residual=residual_r,
            phases=res_phases,
            day_bounds_ms=day_bounds_ms,
            start_ms=start_ms,
            step_ms=step_ms,
            suppress_alignment=res_suppress,
            val_days=val_days,
            conflicts=0,
        )
        # Stamp the gate on the artefact dict exactly as compile_score stamps a
        # gated LLM artefact, so the device menu reads one key for both origins.
        artefact = scored.to_dict()
        artefact["proposal_gate"] = dict(gate)
        entry["passed"] = bool(gate["passed"])
        entry["proposed_S"] = gate["proposed_S"]
        entry["active_S"] = gate["active_S"]
        entry["basis"] = gate["basis"]
        entry["artefact"] = artefact
        entry["reason"] = "gated" if gate["passed"] else "worse_than_active"
        return entry

    entries: list[dict[str, object]] = []
    for device in devices:
        try:
            entry = _device_entry(device)
        except Exception as err:  # noqa: BLE001 - one device never costs the others
            # The type name only: a message could carry household values.
            entry = {
                "device_uuid": str(device.get("device_uuid", "")),
                "signature_id": str(device.get("signature_id", "")),
                "reason": "error",
                "error": type(err).__name__,
                "passed": False,
                "proposed_S": None,
                "active_S": None,
                "basis": None,
                "artefact": None,
                "capture_ids": [],
                "n_unmapped": 0,
            }
        entries.append(entry)

    result_path = stage_dir / "capture_refit.json"
    _write_atomic(result_path, canonical_json({"devices": entries}))
    return {
        "stage_dir": str(stage_dir),
        "result": str(result_path),
        "n_devices": len(entries),
    }


def _table_has_phase_shares(table: Mapping[str, np.ndarray]) -> bool:
    """True when the table holds at least one finite whole-step phase share."""
    for column in ("l1_share", "l2_share", "l3_share"):
        values = table.get(column)
        if values is not None and bool(np.any(np.isfinite(np.asarray(values, dtype=np.float64)))):
            return True
    return False


def range_refit_device(
    current: SignatureArtefact | Mapping[str, object] | None,
    table: Mapping[str, np.ndarray],
    threshold_w: float,
    *,
    device_uuid: str = "",
    block_residual_wh: Mapping[str, float],
    validated: bool = False,
    residual: np.ndarray | None = None,
    phases: Mapping[str, np.ndarray] | None = None,
    day_bounds_ms: Sequence[int] = (),
    start_ms: int | None = None,
    step_ms: int | None = None,
    suppress_alignment: bool = False,
    val_days: Sequence[int] = (),
    grid_s: int | None = None,
) -> dict[str, object]:
    """Re-fit one legacy phase-gated switched device into a gated proposal entry (DET-07).

    Shared by the ``range_refit`` stage for the devices the HA side offers
    (D-23) and by the unit tests. The re-fit itself is the shared
    ``refit_device_ranges`` (plan 26-02: union selected with the legacy phase
    check off, states fitted whole-step and stamped ``share_basis="whole"``, or
    ``phase_share=None`` below MIN_PHASE_RUNS with the state named in
    ``phase_check_dropped``, D-22). Such a result is no proposal here (reason
    ``phase_check_lost``). This wrapper adds what the stage owns:

    * the provenance ``{"source": "phase_range", "phase_check_dropped": [...]}``;
    * the capture-free D-17 gate ``_gate_excluding_captures`` on the same table,
      where ``score.replay`` scores each artefact on its own basis (plan 26-05:
      a legacy active state reads the first-difference / either columns, a
      stamped proposed state the whole-step columns);
    * the compiled scores (``_refit_scores``) and the ``proposal_gate`` stamp on
      the artefact dict, exactly as ``capture_refit`` does.

    A device with no legacy phase-gated state (every state already stamped or
    with no ``phase_share``), a program device, a table without finite phase
    shares, an empty union, and a result in which any state would lose its phase
    check each return no proposal and a reason. The device
    itself is never changed here: the result is a proposal the HA side stores
    through ``devices.async_set_proposal(source="phase_range")``.

    DET-13 (D-31): ``grid_s`` is the table's measured grid; it is forwarded to
    the shared ``refit_device_ranges`` (None keeps the stored extraction).
    """
    entry: dict[str, object] = {
        "device_uuid": str(device_uuid),
        "signature_id": "",
        "reason": None,
        "passed": None,
        "proposed_S": None,
        "active_S": None,
        "basis": None,
        "artefact": None,
        "n_union": 0,
        "states_refitted": 0,
        "phase_check_dropped": [],
    }
    current_art: SignatureArtefact | None
    if isinstance(current, SignatureArtefact):
        current_art = current
    elif isinstance(current, Mapping):
        entry["signature_id"] = str(current.get("signature_id") or "")
        try:
            current_art = SignatureArtefact.from_dict(current)
        except (KeyError, TypeError, ValueError):
            current_art = None
    else:
        current_art = None
    if current_art is None or current_art.kind != "switched":
        entry["reason"] = "not_switched"
        return entry
    entry["signature_id"] = str(entry["signature_id"] or current_art.signature_id)

    if not any(
        st.phase_share is not None and st.share_basis is None
        for st in current_art.states
    ):
        entry["reason"] = "no_legacy_phase_state"
        return entry
    if not _table_has_phase_shares(table):
        entry["reason"] = "no_phase_data"
        return entry

    proposed, record = refit_device_ranges(
        current_art,
        table,
        threshold_w,
        provenance={"source": "phase_range", "phase_check_dropped": []},
        grid_s=grid_s,
    )
    entry["n_union"] = int(record.get("n_union", 0))
    entry["states_refitted"] = int(record.get("states_refitted", 0))
    dropped = [str(name) for name in (record.get("phase_check_dropped") or [])]
    entry["phase_check_dropped"] = dropped
    if proposed is None:
        entry["reason"] = str(record.get("reason") or "empty_union")
        return entry
    if dropped:
        entry["reason"] = "phase_check_lost"
        return entry
    proposed = replace(
        proposed,
        provenance={
            **dict(proposed.provenance),
            "source": "phase_range",
            "phase_check_dropped": list(dropped),
        },
    )

    if not detection_differs(current_art.to_dict(), proposed.to_dict()):
        entry["reason"] = "no_change"
        return entry

    block_res = {
        "train": float(block_residual_wh.get("train", 0.0)),
        "val": float(block_residual_wh.get("val", 0.0)),
    }
    gate = _gate_excluding_captures(
        proposed,
        current_art,
        table,
        block_res["val"],
        capture_windows=(),
        start_ms=start_ms,
        step_ms=step_ms,
    )
    if gate.get("reason") == "insufficient_validation":
        entry["reason"] = "insufficient_validation"
        entry["passed"] = False
        return entry

    scored, _proposed_val = _refit_scores(
        proposed,
        table,
        block_res,
        validated,
        residual=residual,
        phases=phases,
        day_bounds_ms=day_bounds_ms,
        start_ms=start_ms,
        step_ms=step_ms,
        suppress_alignment=suppress_alignment,
        val_days=val_days,
        conflicts=0,
    )
    artefact = scored.to_dict()
    artefact["proposal_gate"] = dict(gate)
    entry["passed"] = bool(gate["passed"])
    entry["proposed_S"] = gate["proposed_S"]
    entry["active_S"] = gate["active_S"]
    entry["basis"] = gate["basis"]
    entry["artefact"] = artefact
    entry["reason"] = "gated" if gate["passed"] else "worse_than_active"
    return entry


def range_refit(job: Mapping) -> dict:
    """Execute the range_refit stage: offer legacy phase-gated devices corrected ranges (DET-07, D-23).

    Builds the episode table once with the shared builder over the job's buffer
    (the same days split as ``refit``: ``split_days``/``block_of`` over the
    valid days with the job's ``holdout_calendar_days``, dismissed rows demoted
    with ``tombstones.apply_tombstones``), then runs ``range_refit_device`` per
    job device in uuid order. The residual is ``load_residual``'s default plug
    rule - the shipped rule plan 26-09 pinned - so corrected ranges are learned
    on the final residual (D-14). No device is changed here: each gated result
    is a proposal the HA side stores.

    The stage never raises on a normal data shortfall: a split that cannot be
    formed yields one ``insufficient_data`` entry per device and the learning
    run still succeeds (DET-07 empty edge). The capture-free gate scores on
    block 1 exactly as ``compile_score``'s capture-free gate does (no capture
    windows -> no ``insufficient_validation`` short-circuit).
    """
    stage_dir = Path(job.get("stage_dir", "."))
    stage_dir.mkdir(parents=True, exist_ok=True)
    devices_in = sorted(
        (dev for dev in (job.get("devices") or []) if isinstance(dev, Mapping)),
        key=lambda dev: str(dev.get("device_uuid", "")),
    )
    result_path = stage_dir / "range_refit.json"

    if not devices_in:
        _write_atomic(result_path, canonical_json({"devices": []}))
        return {
            "stage_dir": str(stage_dir),
            "result": str(result_path),
            "n_devices": 0,
        }

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    first_weekday = int(job.get("first_weekday", 0))
    holdout_calendar_days = int(job.get("holdout_calendar_days", 0))
    train_fraction = float(job.get("train_fraction", 0.7))
    enabled_event_types = job.get(
        "enabled_event_types", ["step", "cycle_shape", "continuous"]
    )
    validated = bool(job.get("validated", False))
    job_tombstones = job.get("tombstones") or ()
    start_ms = int(day_bounds_ms[0])
    end_ms = int(day_bounds_ms[-1])
    step_ms = grid_s * 1000

    series, _window_by_key = _load_job_residual(job)
    r = series.residual

    total_days = len(day_bounds_ms) - 1
    holdout_from_day = calendar_holdout_start(total_days, holdout_calendar_days)
    valid_days = data_days(r, start_ms, step_ms, day_bounds_ms)
    n_dropped = total_days - len(valid_days)
    split = None
    try:
        split = split_days(
            valid_days,
            train_fraction=train_fraction,
            holdout_from_day=holdout_from_day,
            n_dropped=n_dropped,
        )
    except ValueError:
        split = None

    table: dict[str, np.ndarray] | None = None
    threshold_w = 0.0
    block_residual: dict[str, float] | None = None
    if split is not None:
        table, _all_rle, threshold_w = build_episode_table(
            r,
            series.phases,
            start_ms,
            step_ms,
            day_bounds_ms,
            first_weekday,
            enabled_event_types,
        )
        table.pop("peak_w", None)
        table.pop("n_segments", None)
        table["block"] = block_of(
            start_ms + table["start_i"] * step_ms, day_bounds_ms, split
        )
        # Plan 13-05 (D-04/D-05): a dismissed run never enters the union; the
        # validation block is untouched, so the gate verdict is unchanged.
        tombstones.apply_tombstones(
            table, start_ms=start_ms, step_ms=step_ms, tombstones=job_tombstones
        )
        block_residual = {
            "train": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.train),
            "val": residual_energy_wh(r, start_ms, step_ms, day_bounds_ms, split.val),
        }

    entries: list[dict[str, object]] = []
    if split is None or table is None or block_residual is None:
        for dev in devices_in:
            entries.append(
                {
                    "device_uuid": str(dev.get("device_uuid", "")),
                    "signature_id": str(dev.get("signature_id", "")),
                    "reason": "insufficient_data",
                    "passed": False,
                    "proposed_S": None,
                    "active_S": None,
                    "basis": None,
                    "artefact": None,
                    "n_union": 0,
                    "states_refitted": 0,
                    "phase_check_dropped": [],
                }
            )
    else:
        regrid_to = grid_s if job.get("grid_measured") is True else None
        for dev in devices_in:
            try:
                entry = range_refit_device(
                    dev.get("current"),
                    table,
                    threshold_w,
                    device_uuid=str(dev.get("device_uuid", "")),
                    block_residual_wh=block_residual,
                    validated=validated,
                    residual=r,
                    phases=series.phases or None,
                    day_bounds_ms=day_bounds_ms,
                    start_ms=start_ms,
                    step_ms=step_ms,
                    suppress_alignment="short_event" not in enabled_event_types,
                    val_days=split.val,
                    grid_s=regrid_to,
                )
            except Exception as err:  # noqa: BLE001 - one device never costs the others
                # The type name only: a message could carry household values.
                entry = {
                    "device_uuid": str(dev.get("device_uuid", "")),
                    "signature_id": str(dev.get("signature_id", "")),
                    "reason": "error",
                    "error": type(err).__name__,
                    "passed": False,
                    "proposed_S": None,
                    "active_S": None,
                    "basis": None,
                    "artefact": None,
                    "n_union": 0,
                    "states_refitted": 0,
                    "phase_check_dropped": [],
                }
            if not entry.get("signature_id"):
                entry["signature_id"] = str(dev.get("signature_id", ""))
            entries.append(entry)

    _write_atomic(result_path, canonical_json({"devices": entries}))
    return {
        "stage_dir": str(stage_dir),
        "result": str(result_path),
        "n_devices": len(entries),
    }


def measurable_artefacts(shadow: Mapping) -> list[Mapping]:
    """The shadow artefacts the validate stage replays (DET-02, D-03).

    Every switched and program artefact in the set is replayed, so the two
    kinds compete for the same edges exactly as before (the program tracker
    joins the same online step). An artefact of another kind is never replayed
    (assemble_report refuses its link with unsupported_kind), and a measured
    artefact the detector cannot compile — a program whose stage template is
    missing — is skipped here too: its link is still reported, with a zero
    power series, so it measures 0 Wh rather than failing the whole stage
    (P5 D-03: nothing is silently dropped, no refit of another kind).
    """
    out: list[Mapping] = []
    for artefact in shadow.get("artefacts", []):
        if not isinstance(artefact, Mapping) or artefact.get("kind") not in MEASURED_KINDS:
            continue
        try:
            compile_model(str(artefact.get("signature_id", "")), artefact)
        except (KeyError, TypeError, ValueError):
            continue
        out.append(artefact)
    return out


def overlap_block(
    ys: Mapping[str, np.ndarray],
    ests: Mapping[str, np.ndarray],
    masks: Mapping[str, np.ndarray],
    online: Any,
    step_s: float,
) -> dict[str, Any]:
    """Assemble the D-08 overlap block from plug ground truth and replay counters.

    ``masks`` holds each measured plug's ON ticks over the holdout (plug ground
    truth, D-08: an ON tick is a holdout sample where the plug reads above
    PLUG_ON_W), ``ests`` the replay's per-step power for the linked signature and
    ``online`` the collect_power replay whose cumulative edge counters are read
    over the overlap samples. The result is plain data handed to
    assemble_report, the single report writer (Plan 06-08).

    The per-device solo/overlap errors, the pair rows and the energy left in the
    remainder follow the report's refuse-never-0 rule: a figure over fewer than
    OVERLAP_MIN_TICKS ticks is None, never 0. The tick counts and the edge
    counts keep their numeric value (0 is a fact for a count).
    """
    solo_by_entity, overlap_by_entity, n_on = overlap_metrics.tick_masks(masks)
    n_overlap_ticks = int(np.count_nonzero(n_on >= 2))
    n_solo_ticks = int(np.count_nonzero(n_on == 1))
    per_device = [
        {
            "entity_id": entity_id,
            **overlap_metrics.split_errors(
                ys.get(entity_id),
                ests.get(entity_id),
                solo_by_entity[entity_id],
                overlap_by_entity[entity_id],
                step_s,
            ),
        }
        for entity_id in sorted(masks)
    ]
    energy_left: float | None = None
    if n_overlap_ticks >= OVERLAP_MIN_TICKS:
        energy_left = round(
            overlap_metrics.remainder_energy_wh(ys, ests, overlap_by_entity, step_s), 1
        )
    return {
        "definition": overlap_metrics.OVERLAP_DEFINITION,
        "n_overlap_ticks": n_overlap_ticks,
        "n_solo_ticks": n_solo_ticks,
        "per_device": per_device,
        "edges": overlap_metrics.edge_counts(
            getattr(online, "joint_attributed_cum", None),
            getattr(online, "overlap_refused_cum", None),
            n_on >= 2,
        ),
        "edges_definition": overlap_metrics.EDGES_DEFINITION,
        "energy_left_in_remainder_wh": energy_left,
        "energy_left_definition": overlap_metrics.ENERGY_LEFT_DEFINITION,
        "pairs": overlap_metrics.pair_table(ys, ests, masks, step_s),
    }


def _synthetic_overlap_block(
    *,
    ys: Mapping[str, np.ndarray],
    sig_of: Mapping[str, str],
    masks: Mapping[str, np.ndarray],
    r_masked: np.ndarray,
    artefacts: Sequence[Mapping],
    step_s: float,
    phases: Mapping[str, np.ndarray] | None,
    suppress_alignment: bool,
) -> dict[str, Any]:
    """Build the D-28 synthetic-overlap block, or a labelled refusal.

    With fewer than two measured plugs that have holdout ON ticks the block is
    ``{synthetic: true, status: refused, reason: fewer_than_two_plugs}``; when
    the two busiest plugs' first ON runs start in the same sample the computed
    shift is 0 (the copy would only duplicate a natural overlap), so the block
    refuses with ``zero_shift``. Otherwise plug B (the second busiest) is
    time-shifted onto plug A's first ON run and added to the holdout-masked
    residual (NaN as 0 W), which is replayed once more; B's ground truth is its
    real series plus that shifted copy (both are in the injected residual) so
    B's real runs are not read as over-estimation, and A's ground truth is
    unchanged. Every figure is computed by the same ``overlap_block`` as the
    real block, so the two cannot drift apart.
    """
    entity_ids = sorted(
        entity_id for entity_id, mask in masks.items() if int(np.count_nonzero(mask)) > 0
    )
    if len(entity_ids) < 2:
        return {
            "synthetic": True,
            "status": "refused",
            "reason": "fewer_than_two_plugs",
        }
    ranked = sorted(
        entity_ids,
        key=lambda entity_id: (-int(np.count_nonzero(masks[entity_id])), entity_id),
    )
    entity_a, entity_b = ranked[0], ranked[1]
    start_a = int(np.flatnonzero(masks[entity_a])[0])
    start_b = int(np.flatnonzero(masks[entity_b])[0])
    shift = start_a - start_b
    if shift == 0:
        return {"synthetic": True, "status": "refused", "reason": "zero_shift"}

    n = int(len(np.asarray(r_masked)))
    b_shifted = overlap_metrics.shifted_copy(ys[entity_b], shift)
    r_injected = np.asarray(r_masked, dtype=np.float64) + b_shifted

    injected = replay_online(
        artefacts,
        r_injected,
        step_s,
        phases=phases,
        suppress_alignment=suppress_alignment,
        collect_power=True,
    )

    ys_injected = {key: np.asarray(value, dtype=np.float64) for key, value in ys.items()}
    ys_injected[entity_b] = ys_injected[entity_b] + b_shifted
    finite_injected = np.isfinite(r_injected)
    masks_injected = {
        key: finite_injected & np.isfinite(value) & (value > PLUG_ON_W)
        for key, value in ys_injected.items()
    }
    ests_injected: dict[str, np.ndarray] = {}
    for key in ys_injected:
        power = injected.power_w.get(sig_of.get(key, ""))
        if power is None:
            power = np.zeros(n, dtype=np.float64)
        ests_injected[key] = power

    shift_s = shift * int(round(step_s))
    return {
        "synthetic": True,
        "label": (
            f"SYNTHETIC: {entity_b} time-shifted by {shift_s} s and added to "
            f"the measured residual to force overlap with {entity_a}; not a "
            "real measurement"
        ),
        "injected": {"a": entity_a, "b": entity_b, "shift_s": shift_s},
        **overlap_block(ys_injected, ests_injected, masks_injected, injected, step_s),
    }


def validate(job: Mapping) -> dict:
    """Execute the validate stage: replay stored shadow artefacts over the holdout block.

    The estimate comes from replay_online over the gross residual (every masked
    plug added back, series.gross), masked to NaN outside the holdout days, with
    every switched and program shadow artefact competing for edges (RESEARCH
    Pattern 3, A6; DET-02): energy_est_wh is the detector's committed per-step
    energy for the linked artefact summed over exactly the samples where the
    residual and the plug are both finite. The naive baseline is the plug's
    train_mean_w constant (A8). The holdout is the last shadow["holdout_days"]
    calendar days before today's local midnight, gaps included, restricted to
    valid days that start at or after the shadow set's train_cutoff_ms (D-11,
    D-18, RESEARCH Pitfall 3). Every shadow link becomes a device_result —
    switched and program links with figures, links of any other kind without —
    and engine.validation.report.assemble_report applies the D-12 data gates,
    the D-07/D-08 pass bars and the VAL-03 unvalidated flag, so report.json
    carries exactly one metrics object (the one assemble_report builds). Data
    refusals are report content, never exceptions (Pattern 5).

    Plan 06-08 adds the D-08 overlap block (per-device solo/overlap errors, the
    joint vs refused overlap edges, the energy left in the remainder and the
    device-pair table) and, under job["synthetic_overlap"], the D-28
    ``"overlap_synthetic"`` block: a labelled time-shifted plug copy replayed
    once more so SC2 can be demonstrated when natural overlap is rare. Both are
    handed to assemble_report as plain data and never feed devices, classes or a
    verdict (D-28).
    """
    buffer_path = job["buffer_path"]
    stage_dir = Path(job.get("stage_dir", "."))
    stage_dir.mkdir(parents=True, exist_ok=True)

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    enabled_event_types = job.get("enabled_event_types", ["step", "cycle_shape", "continuous"])
    phase_channels = job.get("phase_channels", {})
    shadow = job.get("shadow") or {}
    # D-07 (plan 26-10): the replay tool passes the old and the shipped learning
    # rule to compare holdout figures; the HA side never sets this key, so it
    # stays on the shipped rule.
    plug_rule = str(job.get("plug_rule") or SHIPPED_RESIDUAL_RULE)

    # D-27: the report says what it measured — the shadow set's age at
    # validation time (the HA side supplies the clock as validation_time_ms so
    # identical jobs stay byte-identical; the worker never reads the clock).
    created_raw = shadow.get("created")
    shadow_created = created_raw if isinstance(created_raw, str) else None
    shadow_age_days: float | None = None
    shadow_stale: bool | None = None
    validation_time_ms = int(job.get("validation_time_ms") or 0)
    if shadow_created and validation_time_ms:
        try:
            created_dt = datetime.fromisoformat(shadow_created)
        except ValueError:
            created_dt = None
        if created_dt is not None:
            if created_dt.tzinfo is None:
                created_dt = created_dt.replace(tzinfo=timezone.utc)
            created_ms = int(round(created_dt.timestamp() * 1000))
            shadow_age_days = round((validation_time_ms - created_ms) / 86_400_000, 1)
            shadow_stale = shadow_age_days > SHADOW_MAX_AGE_DAYS

    report_path = stage_dir / "report.json"

    if len(day_bounds_ms) < 2:
        report = assemble_report(
            [],
            shadow=shadow,
            holdout_days_info={"start_ms": 0, "end_ms": 0, "days": []},
            usable_days=0,
            grid_s=grid_s,
            enabled_event_types=enabled_event_types,
            plug_classes=job.get("plug_classes", {}),
            shadow_created=shadow_created,
            shadow_age_days=shadow_age_days,
            shadow_stale=shadow_stale,
        )
        _write_atomic(report_path, canonical_json(report))
        return report

    holdout_days = int(shadow.get("holdout_days", 7) or 7)
    # Every shadow link becomes a device_result: switched and program links
    # with their holdout figures, links of any other kind without
    # (assemble_report turns those into unsupported_kind refusals; D-03:
    # nothing is silently dropped).
    links = [
        link
        for link in shadow.get("links", [])
        if isinstance(link, Mapping) and link.get("channel") is not None
    ]
    measured_links = [
        link for link in links if str(link.get("kind", "")) in MEASURED_KINDS
    ]
    channels = sorted({int(link["channel"]) for link in measured_links})

    start_ms = int(day_bounds_ms[0])
    end_ms = int(day_bounds_ms[-1])
    step_ms = grid_s * 1000
    step_s = float(grid_s)

    series = load_residual(
        buffer_path,
        start_ms,
        end_ms,
        step_ms,
        channels,
        phase_channels,
        plug_rule=plug_rule,
    )
    r = series.gross
    valid = data_days(r, start_ms, step_ms, day_bounds_ms)
    n_days = len(day_bounds_ms) - 1
    first_holdout = calendar_holdout_start(n_days, holdout_days)
    train_cutoff_ms = int(
        shadow.get("train_cutoff_ms", day_bounds_ms[first_holdout])
        or day_bounds_ms[first_holdout]
    )
    valid_set = set(valid)
    holdout_idx = [
        d
        for d in range(first_holdout, n_days)
        if d in valid_set and int(day_bounds_ms[d]) >= train_cutoff_ms
    ]
    holdout_set = set(holdout_idx)

    bounds = np.array(day_bounds_ms, dtype=np.int64)
    sample_day = (
        np.searchsorted(
            bounds,
            start_ms + np.arange(len(r), dtype=np.int64) * step_ms,
            side="right",
        )
        - 1
    )
    if holdout_set:
        holdout_mask = np.isin(sample_day, list(holdout_set))
        r_masked = np.where(holdout_mask, r, np.nan)
    else:
        holdout_mask = np.zeros(len(r), dtype=bool)
        r_masked = np.full_like(r, np.nan)

    # D-05 (Plan 08-04): each capture window's padded span is dropped from the
    # METRIC mask only -- r_masked stays exactly as built so the replay keeps its
    # continuity (RESEARCH Pitfall 5). ``windows`` counts the capture windows
    # whose padded span overlaps the holdout (computed through the same helper,
    # never by re-deriving bounds inline); ``samples`` counts the holdout samples
    # removed. The whole block is a no-op without a non-empty capture_windows key,
    # so the report stays byte-identical.
    cap_mask: np.ndarray | None = None
    excluded_capture: dict[str, int] | None = None
    capture_windows = job.get("capture_windows") or []
    if capture_windows:
        grid_ts = start_ms + np.arange(len(r), dtype=np.int64) * step_ms
        pad_ms = HOLDOUT_PAD_STEPS * step_ms
        cap_mask = holdout_exclusion_mask(grid_ts, capture_windows, pad_ms)
        overlapping = sum(
            1
            for window in capture_windows
            if bool(
                np.any(holdout_mask & holdout_exclusion_mask(grid_ts, [window], pad_ms))
            )
        )
        samples_removed = int(np.sum(holdout_mask & cap_mask))
        holdout_mask = holdout_mask & ~cap_mask
        excluded_capture = {"windows": int(overlapping), "samples": samples_removed}

    days_report = []
    for d in holdout_idx:
        m = sample_day == d
        n_total = int(np.sum(m))
        n_finite = int(np.sum(np.isfinite(r[m]))) if n_total else 0
        days_report.append(
            {
                "day_start_ms": int(day_bounds_ms[d]),
                "coverage": round(n_finite / n_total, 3) if n_total else 0.0,
            }
        )

    artefacts = measurable_artefacts(shadow)
    suppress_flag = "short_event" not in enabled_event_types
    phases = series.phases if series.phases else None
    online = replay_online(
        artefacts,
        r_masked,
        step_s,
        phases=phases,
        suppress_alignment=suppress_flag,
        collect_power=True,
    )

    plugs_meta = shadow.get("plugs", {})
    artefact_of = {
        str(a.get("signature_id", "")): a
        for a in shadow.get("artefacts", [])
        if isinstance(a, Mapping)
    }
    device_results: list[dict[str, Any]] = []
    for link in links:
        entity_id = str(link.get("entity_id", ""))
        channel = int(link["channel"])
        sig_id = str(link.get("signature_id", ""))
        kind = str(link.get("kind", ""))
        overlap = float(link.get("overlap", 0.0) or 0.0)
        if kind not in MEASURED_KINDS or not entity_id or not sig_id:
            # D-03: a link of any other kind is reported as unsupported_kind by
            # assemble_report and nothing is replayed for it. A measured link
            # whose artefact the detector could not compile (see
            # measurable_artefacts) lands on the same figures path below, where
            # its power and energy series default to zeros: it reads 0 Wh
            # instead of disappearing (P5 D-03).
            if entity_id and sig_id:
                device_results.append(
                    {
                        "entity_id": entity_id,
                        "channel": channel,
                        "signature_id": sig_id,
                        "kind": kind,
                        "overlap": overlap,
                    }
                )
            continue
        y = series.plugs.get(channel)
        if y is None:
            device_results.append(
                {
                    "entity_id": entity_id,
                    "channel": channel,
                    "signature_id": sig_id,
                    "kind": kind,
                    "overlap": overlap,
                }
            )
            continue
        ok = holdout_mask & np.isfinite(r) & np.isfinite(y)
        # A6/Pattern 3: both energy sums and every metric use exactly the
        # samples where the residual and the plug both have a reading, so a
        # plug gap removes the same samples from the reference and the
        # estimate. A linked signature without a collected series yields a
        # zero series, never a KeyError.
        power = online.power_w.get(sig_id)
        if power is None:
            power = np.zeros(len(y), dtype=np.float64)
        step_energy = online.energy_step_wh.get(sig_id)
        if step_energy is None:
            step_energy = np.zeros(len(y), dtype=np.float64)
        y_ok = y[ok]
        power_ok = power[ok]
        energy_true_wh = float(np.sum(y_ok)) * step_s / 3600.0
        energy_est_wh = float(np.sum(step_energy[ok]))
        table, _rle = plug_sessions(y, step_s)
        start_rows = table.get("start_i")
        day_of_event: np.ndarray = np.empty(0, dtype=np.int64)
        if start_rows is not None and len(start_rows):
            idx = np.asarray(start_rows, dtype=np.int64)
            idx = idx[(idx >= 0) & (idx < len(sample_day))]
            if cap_mask is not None:
                # D-05: a plug event whose start sample lies in a capture window
                # is a taught example and leaves n_events / per_day.
                idx = idx[~cap_mask[idx]]
            day_of_event = sample_day[idx]
        n_events = int(np.sum(np.isin(day_of_event, list(holdout_set)))) if len(day_of_event) else 0

        per_day = []
        for d in holdout_idx:
            m = sample_day == d
            n_total = int(np.sum(m))
            n_finite = int(np.sum(np.isfinite(r[m]))) if n_total else 0
            ok_d = m & ok
            true_d = float(np.sum(y[ok_d])) * step_s / 3600.0
            est_d = float(np.sum(step_energy[ok_d]))
            per_day.append(
                {
                    "day_start_ms": int(day_bounds_ms[d]),
                    "coverage": round(n_finite / n_total, 3) if n_total else 0.0,
                    "n_events": (
                        int(np.sum(day_of_event == d)) if len(day_of_event) else 0
                    ),
                    "energy_true_wh": round(true_d, 1),
                    "energy_est_wh": round(est_d, 1),
                    "energy_error_pct": energy_error_pct(true_d, est_d),
                }
            )
        mean_w = 0.0
        if isinstance(plugs_meta, Mapping):
            plug_meta = plugs_meta.get(entity_id)
            if isinstance(plug_meta, Mapping):
                mean_w = float(plug_meta.get("train_mean_w", 0.0) or 0.0)
        device_results.append(
            {
                "entity_id": entity_id,
                "channel": channel,
                "signature_id": sig_id,
                "kind": kind,
                "overlap": overlap,
                "artefact": artefact_of.get(sig_id, {}),
                "n_events": n_events,
                "energy_true_wh": round(energy_true_wh, 1),
                "energy_est_wh": round(energy_est_wh, 1),
                "energy_error_pct": energy_error_pct(energy_true_wh, energy_est_wh),
                "nde": nde(y_ok, power_ok),
                "mae_w": mae(y_ok, power_ok),
                "baseline": baseline(y_ok, mean_w, step_s),
                "usable_holdout_days": len(holdout_idx),
                "per_day": per_day,
            }
        )

    # Plan 06-08 (D-08/D-28): the overlap block. Its judge is the plug ground
    # truth - an ON tick is a holdout sample where a linked plug reads above
    # PLUG_ON_W - and its edge counters are the replay's cumulative arrays. It
    # is built here, where every linked plug series and the replay's per-step
    # power are in hand, and handed to assemble_report (the single report
    # writer) as plain data.
    overlap_ys: dict[str, np.ndarray] = {}
    overlap_ests: dict[str, np.ndarray] = {}
    overlap_masks: dict[str, np.ndarray] = {}
    sig_of: dict[str, str] = {}
    for link in measured_links:
        entity_id = str(link.get("entity_id", ""))
        channel = int(link["channel"])
        y = series.plugs.get(channel)
        if not entity_id or y is None:
            continue
        ok_holdout = holdout_mask & np.isfinite(r) & np.isfinite(y)
        power = online.power_w.get(str(link.get("signature_id", "")))
        if power is None:
            power = np.zeros(len(y), dtype=np.float64)
        overlap_ys[entity_id] = y
        overlap_ests[entity_id] = power
        overlap_masks[entity_id] = ok_holdout & (y > PLUG_ON_W)
        sig_of[entity_id] = str(link.get("signature_id", ""))
    overlap_report = overlap_block(
        overlap_ys, overlap_ests, overlap_masks, online, step_s
    )
    overlap_synthetic: dict[str, Any] | None = None
    if bool(job.get("synthetic_overlap")):
        overlap_synthetic = _synthetic_overlap_block(
            ys=overlap_ys,
            sig_of=sig_of,
            masks=overlap_masks,
            r_masked=r_masked,
            artefacts=artefacts,
            step_s=step_s,
            phases=phases,
            suppress_alignment=suppress_flag,
        )

    holdout_info = {
        "start_ms": (
            int(day_bounds_ms[holdout_idx[0]])
            if holdout_idx
            else int(day_bounds_ms[first_holdout])
        ),
        "end_ms": (
            int(day_bounds_ms[holdout_idx[-1] + 1])
            if holdout_idx
            else int(day_bounds_ms[-1])
        ),
        "days": days_report,
    }
    report = assemble_report(
        device_results,
        shadow=shadow,
        holdout_days_info=holdout_info,
        usable_days=len(valid),
        grid_s=grid_s,
        enabled_event_types=enabled_event_types,
        plug_classes=job.get("plug_classes", {}),
        shadow_created=shadow_created,
        shadow_age_days=shadow_age_days,
        shadow_stale=shadow_stale,
        overlap=overlap_report,
        overlap_synthetic=overlap_synthetic,
        excluded_capture=excluded_capture,
    )
    _write_atomic(report_path, canonical_json(report))
    return report


def _day_coverage(sample_day: np.ndarray, day: int, *arrays: np.ndarray) -> float:
    """Fraction of one day's samples where every array is finite (0 when empty)."""
    mask = sample_day == day
    n_total = int(np.count_nonzero(mask))
    if n_total == 0:
        return 0.0
    finite = mask
    for arr in arrays:
        finite = finite & np.isfinite(arr)
    return float(np.count_nonzero(finite)) / n_total


def validate_sessions(job: Mapping) -> dict:
    """Execute the validate_sessions stage: judge device-target plug sessions (REV-04, D-13).

    For every device-target plug session the session's own device is replayed
    over the production residual (metered plugs subtracted, the session plug
    left in exactly once) with every other confirmed device competing for
    edges, on the last up to SHADOW_HOLDOUT_DAYS whole local days inside the
    session window, and judged against the session plug's readings with the
    unchanged P5 bars (D-13). The holdout day must carry MIN_DAY_COVERAGE
    finite residual AND finite plug samples; the baseline is the NaN-ignoring
    mean of the plug over the earlier window days that carry MIN_DAY_COVERAGE
    finite plug samples (a day the plug was unrecorded never poisons it, review
    L231). No such holdout or baseline day refuses the session insufficient_data.

    Compile isolation (review L233): every competitor artefact is compiled up
    front; one that fails compile_model is dropped from the replay and named in
    each session entry's skipped_competitors, and a session whose own artefact
    fails is refused model_error while every other session is still judged — one
    unusable artefact never aborts the stage. The per-session verdicts are
    written with report.assemble_sessions (the second report writer surface).
    """
    buffer_path = job["buffer_path"]
    stage_dir = Path(job.get("stage_dir", "."))
    stage_dir.mkdir(parents=True, exist_ok=True)
    sessions_path = stage_dir / "sessions.json"

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = [int(b) for b in job["day_bounds_ms"]]
    enabled_event_types = job.get(
        "enabled_event_types", ["step", "cycle_shape", "continuous"]
    )
    phase_channels = job.get("phase_channels", {})
    metered_channels = [int(c) for c in (job.get("metered_channels") or [])]
    others = [
        a for a in (job.get("others") or []) if isinstance(a, Mapping)
    ]
    sessions = [
        s for s in (job.get("sessions") or []) if isinstance(s, Mapping)
    ]

    if len(day_bounds_ms) < 2 or not sessions:
        _write_atomic(sessions_path, canonical_json([]))
        return {"stage_dir": str(stage_dir), "sessions": [], "n": 0}

    step_ms = grid_s * 1000
    step_s = float(grid_s)
    start_ms = day_bounds_ms[0]
    end_ms = day_bounds_ms[-1]
    bounds = np.array(day_bounds_ms, dtype=np.int64)

    # Every session's plug channel is added to the metered read so its series is
    # available; the per-session residual then adds it (and every other session
    # plug) back, so the residual is the production residual (metered plugs
    # subtracted) with the session plugs left in.
    session_chs = sorted(
        {
            int(s["plug_channel"])
            for s in sessions
            if s.get("plug_channel") is not None
        }
    )
    read_channels = sorted(set(metered_channels) | set(session_chs))
    series = load_residual(
        buffer_path, start_ms, end_ms, step_ms, read_channels, phase_channels
    )
    residual_base = series.residual.copy()
    for s_ch in session_chs:
        plug_series = series.plugs.get(s_ch)
        if plug_series is not None:
            residual_base = residual_base + np.where(
                np.isnan(plug_series), 0.0, plug_series
            )
    grid_ts = start_ms + np.arange(len(residual_base), dtype=np.int64) * step_ms
    sample_day = (
        np.searchsorted(bounds, grid_ts, side="right") - 1
    )
    phases = series.phases if series.phases else None
    suppress_flag = "short_event" not in enabled_event_types

    # D-05 (Plan 08-04): capture windows are dropped from each session's holdout
    # METRIC mask (the session holdout is a holdout window). No output key: the
    # sessions.json shape is unchanged; only the main report carries
    # holdout.excluded_capture. The residual replay is untouched (Pitfall 5).
    capture_windows = job.get("capture_windows") or []
    cap_mask: np.ndarray | None = None
    if capture_windows:
        cap_mask = holdout_exclusion_mask(
            grid_ts, capture_windows, HOLDOUT_PAD_STEPS * step_ms
        )

    # Compile the competitors once. A failing one is dropped from every replay
    # and named in each session entry's skipped_competitors (review L233).
    valid_others: list[Mapping] = []
    skipped: list[str] = []
    for art in others:
        try:
            compile_model(str(art.get("signature_id", "")), art)
        except (KeyError, TypeError, ValueError):
            skipped.append(str(art.get("signature_id", "")))
            continue
        valid_others.append(art)
    other_sigs = {str(a.get("signature_id", "")) for a in valid_others}

    results: list[dict[str, Any]] = []
    n_days = len(day_bounds_ms) - 1
    for session in sessions:
        session_id = str(session.get("session_id", ""))
        device_uuid = str(session.get("device_uuid", ""))
        plug_channel = int(session.get("plug_channel") or 0)
        artefact = session.get("artefact")
        artefact = artefact if isinstance(artefact, Mapping) else {}
        artefact_v = int(session.get("artefact_v") or 0)
        w_start = int(session.get("window_start_ms", 0) or 0)
        w_end = int(session.get("window_end_ms", 0) or 0)
        base: dict[str, Any] = {
            "session_id": session_id,
            "device_uuid": device_uuid,
            "plug_channel": plug_channel,
            "artefact_v": artefact_v,
            "window_start_ms": w_start,
            "window_end_ms": w_end,
            "skipped_competitors": list(skipped),
        }
        own_sig = str(artefact.get("signature_id", ""))
        try:
            compile_model(own_sig, artefact)
        except (KeyError, TypeError, ValueError):
            results.append({**base, "status": "refused", "reason": "model_error"})
            continue
        plug = series.plugs.get(plug_channel)
        if plug is None:
            results.append(
                {**base, "status": "refused", "reason": "insufficient_data"}
            )
            continue

        in_window = (grid_ts >= w_start) & (grid_ts < w_end)
        plug_w = np.where(in_window, plug, np.nan)
        residual_w = np.where(in_window, residual_base, np.nan)

        # Whole local days fully inside the window.
        inside = [
            d
            for d in range(n_days)
            if day_bounds_ms[d] >= w_start and day_bounds_ms[d + 1] <= w_end
        ]
        covered = [
            d
            for d in inside
            if _day_coverage(sample_day, d, residual_w, plug_w) >= MIN_DAY_COVERAGE
        ]
        holdout_idx = covered[-SHADOW_HOLDOUT_DAYS:]
        holdout_set = set(holdout_idx)
        earlier = [d for d in inside if d not in holdout_set]
        baseline_days = [
            d
            for d in earlier
            if _day_coverage(sample_day, d, plug_w) >= MIN_DAY_COVERAGE
        ]
        if not holdout_idx or not baseline_days:
            results.append(
                {**base, "status": "refused", "reason": "insufficient_data"}
            )
            continue

        holdout_mask = np.isin(sample_day, list(holdout_set))
        # D-05: the capture windows drop samples from the holdout METRIC mask
        # only. The replay input keeps the pre-exclusion mask (r_session_mask) so
        # capture windows are never NaN holes in the replay (Pitfall 5) — exactly
        # as the main ``validate`` path keeps its pre-exclusion replay residual.
        r_session_mask = holdout_mask
        if cap_mask is not None:
            holdout_mask = holdout_mask & ~cap_mask
        baseline_mask = np.isin(sample_day, baseline_days)
        mean_w = (
            float(np.nanmean(plug_w[baseline_mask]))
            if bool(np.any(baseline_mask))
            else float("nan")
        )

        pool = list(valid_others)
        if own_sig not in other_sigs:
            pool = [*pool, artefact]
        r_session = np.where(r_session_mask, residual_w, np.nan)
        online = replay_online(
            pool,
            r_session,
            step_s,
            phases=phases,
            suppress_alignment=suppress_flag,
            collect_power=True,
        )
        power = online.power_w.get(own_sig)
        if power is None:
            power = np.zeros(len(plug_w), dtype=np.float64)
        step_energy = online.energy_step_wh.get(own_sig)
        if step_energy is None:
            step_energy = np.zeros(len(plug_w), dtype=np.float64)

        ok = holdout_mask & np.isfinite(residual_base) & np.isfinite(plug_w)
        y_ok = plug_w[ok]
        power_ok = power[ok]
        energy_true_wh = float(np.sum(y_ok)) * step_s / 3600.0
        energy_est_wh = float(np.sum(step_energy[ok]))

        p_table, _p_rle = plug_sessions(plug_w, step_s)
        start_rows = p_table.get("start_i")
        day_of_event: np.ndarray = np.empty(0, dtype=np.int64)
        if start_rows is not None and len(start_rows):
            idx = np.asarray(start_rows, dtype=np.int64)
            idx = idx[(idx >= 0) & (idx < len(sample_day))]
            if cap_mask is not None:
                # D-05: a session plug event starting in a capture window is not
                # counted (no output key; the sessions.json shape is unchanged).
                idx = idx[~cap_mask[idx]]
            day_of_event = sample_day[idx]
        n_events = (
            int(np.sum(np.isin(day_of_event, list(holdout_set))))
            if len(day_of_event)
            else 0
        )

        results.append(
            {
                **base,
                "status": "ok",
                "reason": None,
                "holdout_start_ms": day_bounds_ms[holdout_idx[0]],
                "holdout_end_ms": day_bounds_ms[holdout_idx[-1] + 1],
                "usable_holdout_days": len(holdout_idx),
                "energy_true_wh": round(energy_true_wh, 1),
                "energy_est_wh": round(energy_est_wh, 1),
                "energy_error_pct": energy_error_pct(energy_true_wh, energy_est_wh),
                "nde": nde(y_ok, power_ok),
                "mae_w": mae(y_ok, power_ok),
                "baseline": baseline(y_ok, mean_w, step_s),
                "n_events": n_events,
            }
        )

    entries = assemble_sessions(results)
    _write_atomic(sessions_path, canonical_json(entries))
    return {"stage_dir": str(stage_dir), "sessions": entries, "n": len(entries)}


def shadow_link(job: Mapping) -> dict:
    """Execute the shadow_link stage: link shadow artefacts to plugs (D-03, A12).

    Runs once per shadow set, after the shadow compile rounds, while the
    train-block plug data still exists in the buffer (RESEARCH: linking at
    shadow time, not validation time). Every shadow artefact of every kind is
    scored against every masked plug by the Jaccard overlap of their ON masks
    on the shadow run's TRAIN-block days only (holdout overlap never counts);
    assignment is one-to-one greedy at or above LINK_MIN_OVERLAP, and every
    plug left over is reported not_discovered. Each plug's train-block mean
    power (the naive validation baseline, A8) is recorded under plugs. The
    result is part of the powerguesser.shadow Store contract (Plan 05-01):
    plugs entries carry only train_mean_w.
    """
    buffer_path = job["buffer_path"]
    stage_dir = Path(job["stage_dir"])
    stage_dir.mkdir(parents=True, exist_ok=True)

    grid_s = int(job.get("grid_s", 30))
    day_bounds_ms = job["day_bounds_ms"]
    masked_channels = job.get("masked_channels", [])
    step_ms = grid_s * 1000
    step_s = float(grid_s)
    start_ms = int(day_bounds_ms[0])
    end_ms = int(day_bounds_ms[-1])
    gap_samples = int(PLUG_GAP_S // grid_s)

    with open(stage_dir / "digest_meta.json", "r", encoding="utf-8") as f:
        meta = json.load(f)
    with open(job["library_path"], "r", encoding="utf-8") as f:
        library = json.load(f)

    days_meta = meta.get("days", {})
    train_days = [int(d) for d in days_meta.get("train", [])]
    val_days = [int(d) for d in days_meta.get("val", [])]
    episodes = load_episodes(stage_dir / "episodes.npz")

    # Train-block sample mask over the gridded window. The count comes from the
    # one ceil rule the reader sizes every series with (D-21), never a
    # round-to-nearest expression: on a window that is no whole number of grid
    # steps (one 25 h day at a 32 s grid) the two disagreed by one sample and
    # ``p[allowed]`` below raised IndexError.
    n_samples = grid_len(start_ms, end_ms, step_ms)
    allowed = np.zeros(n_samples, dtype=bool)
    bounds = np.array(day_bounds_ms, dtype=np.int64)
    for d in train_days:
        i0 = max(0, int(round((int(bounds[d]) - start_ms) / step_ms)))
        i1 = min(n_samples, int(round((int(bounds[d + 1]) - start_ms) / step_ms)))
        allowed[i0:i1] = True

    # Artefact ON masks from the train-block replay claims.
    artefacts = [SignatureArtefact.from_dict(d) for d in library]
    block_residual_wh = float(meta.get("block_residual_wh", {}).get("train", 0.0))
    claims = replay(artefacts, episodes, block=0, residual_wh=block_residual_wh).claims
    artefact_masks: dict[str, np.ndarray] = {}
    for art in artefacts:
        rows = sorted(claims.get(art.signature_id, set()))
        spans = [
            (int(episodes["start_i"][i]), int(episodes["end_i"][i])) for i in rows
        ]
        artefact_masks[art.signature_id] = on_mask(
            spans, n_samples, allowed=allowed, gap_samples=gap_samples
        )

    # Plug ON masks from plug_sessions spans starting on train days, plus the
    # train-block mean power (the naive baseline constant, A8).
    eligible = [str(m["entity_id"]) for m in masked_channels]
    channel_of = {str(m["entity_id"]): int(m["channel"]) for m in masked_channels}
    train_day_set = set(train_days)
    plug_masks: dict[str, np.ndarray] = {}
    train_mean: dict[str, float] = {}
    n_train_sessions: dict[str, int] = {}
    series = load_residual(buffer_path, start_ms, end_ms, step_ms, list(channel_of.values()), {})
    for entity_id in eligible:
        channel = channel_of[entity_id]
        p = np.asarray(series.plugs.get(channel, np.full(n_samples, np.nan)), dtype=np.float64)
        p_table, _p_rle = plug_sessions(p, step_s)
        n_spans = len(p_table["start_i"])
        train_spans = [
            (int(p_table["start_i"][i]), int(p_table["end_i"][i]))
            for i in range(n_spans)
            if int(np.searchsorted(bounds, start_ms + int(p_table["start_i"][i]) * step_ms, side="right")) - 1
            in train_day_set
        ]
        plug_masks[entity_id] = on_mask(
            train_spans, n_samples, allowed=allowed, gap_samples=gap_samples
        )
        finite_train = p[allowed] if allowed.any() else np.empty(0, dtype=np.float64)
        finite_train = finite_train[np.isfinite(finite_train)]
        train_mean[entity_id] = (
            round(float(np.mean(finite_train)), 1) if len(finite_train) else 0.0
        )
        n_train_sessions[entity_id] = len(train_spans)

    kind_of = {str(a.get("signature_id")): str(a.get("kind", "")) for a in library}
    scores = {
        (entity_id, sig_id): jaccard(plug_masks[entity_id], artefact_masks[sig_id])
        for entity_id in eligible
        for sig_id in artefact_masks
    }
    assigned, unlinked = assign_links(scores, eligible, min_overlap=LINK_MIN_OVERLAP)

    links = []
    for entry in assigned:
        sig_id = str(entry["signature_id"])
        entity_id = str(entry["entity_id"])
        links.append(
            {
                "entity_id": entity_id,
                "channel": channel_of[entity_id],
                "signature_id": sig_id,
                "kind": kind_of.get(sig_id, ""),
                "overlap": round(float(entry["overlap"]), 4),
            }
        )
    not_discovered = [
        {
            "entity_id": entity_id,
            "channel": channel_of[entity_id],
            "n_train_sessions": int(n_train_sessions[entity_id]),
        }
        for entity_id in unlinked
    ]

    last_train_val = max(train_days + val_days) if (train_days or val_days) else 0
    link_dict = {
        "links": links,
        "not_discovered": not_discovered,
        "plugs": {entity_id: {"train_mean_w": train_mean[entity_id]} for entity_id in eligible},
        "train_cutoff_ms": int(bounds[last_train_val + 1]),
    }
    link_path = stage_dir / "shadow_link.json"
    _write_atomic(link_path, canonical_json(link_dict))

    return {
        "stage_dir": str(stage_dir),
        "result": str(link_path),
        "n_links": len(links),
        "n_not_discovered": len(not_discovered),
    }


def backfill(job: Mapping) -> dict:
    """Execute the backfill stage: replay the live detector over the buffer window.

    Replays every active in the job (the live compile set, D-04 amended) over the
    gridded residual through one ``OnlineDetector`` (live parity), bins the
    target's per-step energy into UTC hours with the D-12 coverage rule and writes
    ``preview.json`` (atomic, canonical JSON, so identical jobs give identical
    bytes). Reads only the job keys listed in the Phase 15 contract; a tombstones
    key, if present, is never read (BKF-05: the replay ignores dismissals). The
    residual is ``series.residual`` (metered plugs subtracted), never ``.gross``,
    and the job's session windows (D-20) are grouped by channel and passed to
    ``load_residual``.
    """
    from ..backfill import (
        covered_mask,
        day_table,
        hour_bins,
        local_day_slices,
        replay_target_energy,
        zero_based_rows,
    )
    from ..validation.constants import BACKFILL_MIN_HOUR_COVERAGE

    buffer_path = job["buffer_path"]
    stage_dir = Path(job.get("stage_dir", "."))
    stage_dir.mkdir(parents=True, exist_ok=True)
    preview_path = stage_dir / "preview.json"

    grid_s = int(job.get("grid_s", 30))
    step_ms = grid_s * 1000
    start_ms = int(job["start_ms"])
    end_ms = int(job["end_ms"])
    tz_name = str(job.get("tz_name") or "UTC")
    target = str(job["target"])
    threshold_w = float(job["threshold_w"])
    enabled_event_types = job.get(
        "enabled_event_types", ["step", "cycle_shape", "continuous"]
    )
    suppress = "short_event" not in enabled_event_types
    metered_channels = [int(c) for c in (job.get("metered_channels") or [])]
    phase_channels = job.get("phase_channels", {})

    session_windows: dict[int, list[tuple[int, int]]] = {}
    for entry in job.get("session_windows") or []:
        if not isinstance(entry, Mapping):
            continue
        ch = int(entry["channel"])
        session_windows.setdefault(ch, []).append(
            (int(entry["start_ms"]), int(entry["end_ms"]))
        )

    actives: list[tuple[str, Mapping]] = []
    for entry in job.get("actives") or []:
        if not isinstance(entry, Mapping):
            continue
        artefact = entry.get("artefact")
        if isinstance(artefact, Mapping):
            actives.append((str(entry.get("key")), artefact))

    series = load_residual(
        buffer_path,
        start_ms,
        end_ms,
        step_ms,
        metered_channels,
        phase_channels,
        session_windows=session_windows or None,
    )
    residual = series.residual
    phases = series.phases if series.phases else None
    num = len(residual)
    grid_ts = start_ms + np.arange(num, dtype=np.int64) * step_ms

    day_slices = local_day_slices(grid_ts, tz_name)

    def _on_day(day_i: int, total_days: int) -> None:
        print(
            json.dumps(
                {
                    "event": "progress",
                    "stage": "backfill",
                    "step": "day",
                    "i": day_i,
                    "n": total_days,
                }
            ),
            flush=True,
        )

    step_energy = replay_target_energy(
        actives,
        residual,
        grid_ts,
        target=target,
        grid_s=grid_s,
        threshold_w=threshold_w,
        suppress_alignment=suppress,
        phases=phases,
        day_slices=day_slices,
        on_day=_on_day,
    )

    covered = covered_mask(residual, phases)
    bins = hour_bins(
        grid_ts, step_energy, covered, coverage_min=BACKFILL_MIN_HOUR_COVERAGE
    )
    rows, shift_kwh = zero_based_rows(bins)
    days = day_table(bins, tz_name)
    skipped_hours = sum(1 for b in bins if not b.kept)

    preview = {
        "target": target,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "grid_s": grid_s,
        "threshold_w": threshold_w,
        "coverage_min": float(BACKFILL_MIN_HOUR_COVERAGE),
        "rows": [[int(s), float(k), float(c)] for s, k, c in rows],
        "shift_kwh": float(shift_kwh),
        "row_count": len(rows),
        "skipped_hours": skipped_hours,
        "days": days,
    }
    _write_atomic(preview_path, canonical_json(preview))
    return {
        "stage_dir": str(stage_dir),
        "preview": str(preview_path),
        "row_count": len(rows),
    }


def bundle(job: Mapping) -> dict:
    """Execute the bundle stage: build, gzip and write the profile bundle (Phase 16).

    ``build_bundle`` (HA-free, allow-list) produces the canonical bytes from the
    name-free job; ``pack`` gzips them (``mtime=0``) and hashes both forms. The
    file ``stage_dir/<sha256>.json.gz`` is written atomically (tmp + rename).
    An existing file is kept only when its bytes hash to its name (an intact
    file keeps its mtime); a damaged one is rewritten. The refusals
    ``empty_profile`` (no target) and ``too_large`` (gzip over ``limit_bytes``)
    are RETURNED, never raised, and write nothing.
    """
    from ..export.bundle import build_bundle, pack

    stage_dir = Path(job["stage_dir"])
    stage_dir.mkdir(parents=True, exist_ok=True)
    limit_bytes = int(job["limit_bytes"])

    def _refused(code: str, total_bytes: int = 0, sections: list | None = None) -> dict:
        return {
            "stage_dir": str(stage_dir),
            "sha256": "",
            "content_sha256": "",
            "total_bytes": total_bytes,
            "sections": sections or [],
            "refused": code,
            "limit_bytes": limit_bytes,
        }

    raw, sections, refused = build_bundle(job)
    if refused is not None:
        return _refused(refused)
    gz, sha256, content_sha256 = pack(raw)
    if len(gz) > limit_bytes:
        return _refused("too_large", len(gz), sections)
    target_path = stage_dir / f"{sha256}.json.gz"
    if not _file_matches(target_path, len(gz), sha256):
        _write_atomic(target_path, gz)
    return {
        "stage_dir": str(stage_dir),
        "sha256": sha256,
        "content_sha256": content_sha256,
        "total_bytes": len(gz),
        "sections": sections,
        "refused": None,
        "limit_bytes": limit_bytes,
    }


def run_stage(stage: str, job: Mapping) -> dict:
    """Dispatch stage execution."""
    if stage == "extract":
        return extract(job)
    if stage == "compile_score":
        return compile_score(job)
    if stage == "rescore":
        return rescore(job)
    if stage == "refit":
        return refit(job)
    if stage == "capture_refit":
        return capture_refit(job)
    if stage == "range_refit":
        return range_refit(job)
    if stage == "validate":
        return validate(job)
    if stage == "validate_sessions":
        return validate_sessions(job)
    if stage == "shadow_link":
        return shadow_link(job)
    if stage == "evidence":
        return evidence(job)
    if stage == "backfill":
        return backfill(job)
    if stage == "bundle":
        return bundle(job)
    raise ValueError(f"Unknown stage: {stage}")


def run_stage_from_file(stage: str, job_path: str | Path) -> dict:
    """Load job from JSON file and run stage."""
    with open(job_path, "r", encoding="utf-8") as f:
        job = json.load(f)
    return run_stage(stage, job)


def stage_outputs(stage: str, result: Mapping) -> dict:
    """Return the JSON-safe outputs a stage reports to the supervisor in its `done` event.

    This is the single output contract between the worker and the supervisor: the
    supervisor reads exactly these keys from `_async_run_stage`, and the in-process test
    fixture goes through the same function.
    """
    stage_dir = Path(str(result.get("stage_dir", "")))
    if stage == "extract":
        return {
            "stage_dir": str(stage_dir),
            "digest": str(stage_dir / "digest.json"),
            "meta": str(stage_dir / "digest_meta.json"),
            "episodes": str(stage_dir / "episodes.npz"),
            "n_episodes": int(result.get("n_episodes", 0)),
            "n_clusters": int(result.get("n_clusters", 0)),
            "insufficient_data": bool(result.get("insufficient_data", False)),
        }
    if stage == "compile_score":
        out = {
            "stage_dir": str(stage_dir),
            "library": str(result["library"]),
            "scorecard": str(result["scorecard"]),
            "val": str(result["val"]),
            "S": float(result["S"]),
            "conflict_share": float(result["conflict_share"]),
            "accepted": bool(result["accepted"]),
            "n_artefacts": int(result.get("n_artefacts", 0)),
            "unresolved": [str(r) for r in result.get("unresolved", [])],
        }
        # D-10 (Plan 09-05): a compile round whose capture-excluded validation
        # block was emptied reports insufficient_validation; the supervisor reads
        # this key to keep round 1 as the base library and stop refining (09-06).
        # Capture-free rounds carry no reason key, so their shape is unchanged.
        if "reason" in result:
            out["reason"] = str(result["reason"])
        # CLEAN-04 (Phase 13 Plan 01): the supervisor reads
        # compile_out.get("anchors_unmapped") to debug-log a capture anchor that
        # mapped to no episode row (learning.py). Copy it only when the stage
        # result carries the key, so a capture-free compile output keeps its
        # exact shape (the Plan 04-13 golden and the shadow job carry no key).
        if "anchors_unmapped" in result:
            out["anchors_unmapped"] = [str(x) for x in result["anchors_unmapped"]]
        return out
    if stage == "rescore":
        return {
            "S": float(result["S"]),
            "conflict_share": float(result["conflict_share"]),
            "per_signature": {
                str(sig): {
                    "share": float(v["share"]),
                    "n": int(v["n"]),
                    "validation_error_pct": (
                        None
                        if v.get("validation_error_pct") is None
                        else float(v["validation_error_pct"])
                    ),
                    # Plan 07-03 (D-11): copied as is only when the entry has
                    # it, so a rescore without with_evidence keeps stage_outputs
                    # unchanged (no "evidence": None placeholder).
                    **({"evidence": v["evidence"]} if "evidence" in v else {}),
                }
                for sig, v in dict(result["per_signature"]).items()
            },
            "days": int(result.get("days", 0)),
        }
    if stage == "refit":
        return {
            "stage_dir": str(stage_dir),
            "result": str(result["result"]),
            "reason": str(result["reason"]),
            "passed": bool(result["passed"]),
        }
    if stage == "capture_refit":
        return {
            "stage_dir": str(stage_dir),
            "result": str(result["result"]),
            "n_devices": int(result.get("n_devices", 0)),
        }
    if stage == "range_refit":
        return {
            "stage_dir": str(stage_dir),
            "result": str(result["result"]),
            "n_devices": int(result.get("n_devices", 0)),
        }
    if stage == "validate":
        return {
            "stage_dir": str(stage_dir),
            "report": str(stage_dir / "report.json"),
            "status": str(result.get("status", "")),
        }
    if stage == "validate_sessions":
        return {
            "stage_dir": str(stage_dir),
            "sessions": str(stage_dir / "sessions.json"),
            "n": int(result.get("n", 0)),
        }
    if stage == "shadow_link":
        return {
            "stage_dir": str(stage_dir),
            "result": str(result["result"]),
            "n_links": int(result["n_links"]),
            "n_not_discovered": int(result["n_not_discovered"]),
        }
    if stage == "evidence":
        return {
            "result": str(result["result"]),
            "n": int(result["n"]),
        }
    if stage == "backfill":
        return {
            "stage_dir": str(stage_dir),
            "preview": str(result["preview"]),
            "row_count": int(result.get("row_count", 0)),
        }
    if stage == "bundle":
        # Phase 16: a small manifest only; the bytes stay in the file the stage wrote.
        return {
            "stage_dir": str(stage_dir),
            "sha256": str(result["sha256"]),
            "content_sha256": str(result["content_sha256"]),
            "total_bytes": int(result["total_bytes"]),
            "sections": [dict(s) for s in result["sections"]],
            "refused": None if result.get("refused") is None else str(result["refused"]),
            "limit_bytes": int(result["limit_bytes"]),
        }
    raise ValueError(f"Unknown stage: {stage}")


def _start_stdin_watchdog(
    stream: object,
    exit_fn: object,
    completed_event: threading.Event | None = None,
) -> threading.Thread:
    """Start daemon thread monitoring stdin EOF for orphan shutdown."""
    fd = None
    if hasattr(stream, "fileno"):
        try:
            fd = stream.fileno()
        except Exception:
            fd = None

    def _watch() -> None:
        try:
            if fd is not None:
                while os.read(fd, 1024):
                    pass
            else:
                read_fn = getattr(stream, "read", None)
                if read_fn is not None:
                    while read_fn(1024):
                        pass
        except Exception:
            pass
        if (completed_event is None or not completed_event.is_set()) and callable(exit_fn):
            exit_fn(3)

    t = threading.Thread(target=_watch, daemon=True)
    t.start()
    return t


def _peak_rss(status_path: str = "/proc/self/status") -> tuple[int, str]:
    """Return this process's own peak resident memory in kB and where the figure came from.

    The source is "vmhwm", "ru_maxrss" or "unavailable" (figure 0), so consumers can say
    when the number is not VmHWM (IN-11).

    Reads VmHWM from /proc/self/status. On Linux, ru_maxrss keeps the spawning process's RSS
    high-water mark across fork/vfork and exec, so a worker spawned by Home Assistant would
    report at least Home Assistant's RSS (03-VERIFICATION reproduction: 326 MB reported vs
    11 MB real). VmHWM belongs to the process's own address space, which exec creates fresh.
    ru_maxrss is only the fallback where /proc is absent (macOS, the BSDs); on Linux that
    fallback figure includes the parent's high-water mark. macOS reports ru_maxrss in bytes,
    so it is converted to kB there. Without the resource module (Windows) it is unavailable.
    """
    try:
        with open(status_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]), "vmhwm"
    except (OSError, ValueError, IndexError):
        pass
    if resource is not None and hasattr(resource, "RUSAGE_SELF"):
        try:
            max_rss = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        except Exception:
            return 0, "unavailable"
        if sys.platform == "darwin":
            max_rss //= 1024
        return max_rss, "ru_maxrss"
    return 0, "unavailable"


def peak_memory_text(stats: Mapping[str, Any]) -> str:
    """Render a stage's peak memory for a log line, marking a figure that is not VmHWM (IN-11)."""
    source = stats.get("max_rss_source")
    if source == "unavailable":
        return "unavailable"
    text = f"{int(stats.get('max_rss_kb', 0)) // 1024} MB"
    if source == "ru_maxrss":
        text += " (ru_maxrss fallback, may include the parent's peak)"
    return text


def main(argv: Sequence[str] | None = None) -> int:
    """Entrypoint for worker script."""
    if argv is None:
        argv = sys.argv[1:]

    # Refuse execution if inside homeassistant process
    if "homeassistant" in sys.modules:
        print(
            json.dumps({"event": "error", "error": "homeassistant imported in worker process"}),
            flush=True,
        )
        return 4

    try:
        if hasattr(os, "nice"):
            os.nice(19)
    except OSError:
        pass

    parser = argparse.ArgumentParser(description="PowerGuesser learning worker")
    parser.add_argument("stage", choices=STAGES, help="Stage to execute")
    parser.add_argument("--job", required=True, help="Path to job.json file")
    parser.add_argument("--watch-stdin", action="store_true", help="Exit on stdin EOF")
    args = parser.parse_args(argv)

    completed_event = threading.Event()
    if args.watch_stdin:
        _start_stdin_watchdog(sys.stdin.buffer, os._exit, completed_event=completed_event)

    nice_val = os.nice(0) if hasattr(os, "nice") else 0
    omp_val = os.environ.get("OMP_NUM_THREADS")
    print(
        json.dumps(
            {
                "event": "env",
                "nice": nice_val,
                "omp": omp_val,
                "ha_imported": False,
            }
        ),
        flush=True,
    )

    t0 = time.monotonic()
    print(json.dumps({"event": "progress", "stage": args.stage, "step": "start"}), flush=True)

    try:
        outputs = stage_outputs(args.stage, run_stage_from_file(args.stage, args.job))
        t1 = time.monotonic()
        print(json.dumps({"event": "progress", "stage": args.stage, "step": "complete"}), flush=True)

        max_rss, max_rss_source = _peak_rss()

        done_payload = {
            "event": "done",
            "outputs": outputs,
            "stats": {
                "wall_s": round(t1 - t0, 1),
                "max_rss_kb": int(max_rss),
                "max_rss_source": max_rss_source,
            },
        }
        completed_event.set()
        print(json.dumps(done_payload), flush=True)
        return 0
    except Exception as ex:
        completed_event.set()
        print(json.dumps({"event": "error", "error": f"{type(ex).__name__}: {ex}"}), flush=True)
        return 1
