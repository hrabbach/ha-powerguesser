"""Profile bundle sharing: the build manager and the admin download view (Phase 16).

The HA side of the share path. ``ShareManager`` (``hub.share``) collects the
visible Share rows into a name-free job on the event loop (one
``visible_candidates()`` read and one evidence read per row), writes the job
file in the executor and starts the niced worker stage ``bundle`` under the
single-flight slot; the bundle bytes are built only in the worker subprocess
(``engine.export.bundle``), never in the HA process. ``ExportView`` serves the
file the stage wrote to an admin only, re-hashing it on every request, with no
``Content-Encoding`` so the downloaded bytes hash to the shown build id.

Reading the Share page never collects or builds: ``async_state_view`` compares
cheap revision tokens (:meth:`ShareManager._input_tokens`) and never calls the
collector (D-15, OQ8). Nothing is logged that contains a name, an entity id or
bundle content (T-16-05). Bundles live in ``BUFFER_DIR/EXPORT_DIR``, never
under ``<config>/www`` (T-16-03).
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import time
from typing import Any

from aiohttp import web

from homeassistant.components.http import KEY_HASS, HomeAssistantView, require_admin
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util.hass_dict import HassKey

from . import panel_api, review_actions, settings
from .const import BUFFER_DIR, CONF_SHARE_WINDOW, DOMAIN, EXPORT_DIR, EXPORT_LIMIT_BYTES
from .engine.learning.digest import canonical_json

_LOGGER = logging.getLogger(__name__)

_SHA_RE = re.compile(r"[0-9a-f]{64}")
_MANIFEST_SUFFIX = ".manifest.json"
_BUNDLE_SUFFIX = ".json.gz"
# D-07 retention: after each successful build and at entry setup the stored
# bundles are cut back to the newest EXPORT_KEEP by mtime plus every file younger
# than EXPORT_KEEP_YOUNG_S seconds, so a build the admin has not downloaded yet is
# never pruned from under them. The work/ directory is never touched.
EXPORT_KEEP = 3
EXPORT_KEEP_YOUNG_S = 300
_JOB_DIR = "work"
_JOB_FILE = "job_bundle.json"
# At most this many occurrences per target ride in the job (the evidence cap).
_OCCURRENCES_SENT = 25

DATA_EXPORT_VIEW: HassKey[bool] = HassKey("powerguesser_export_view_registered")


def _refuse(translation_key: str) -> ServiceValidationError:
    """Build a typed share refusal from its ``share_<code>`` translation key (fixed message)."""
    return ServiceValidationError(
        translation_domain=DOMAIN, translation_key=translation_key
    )


def _order_token(kind: str, ident: str) -> str:
    """The job's stand-in for an id: 16 hex of sha256 over ``<kind>:<id>``.

    The raw signature id or device uuid never enters the job file (T-16-05); the
    stale tokens use the same token, so it can be compared across both.
    """
    return hashlib.sha256(f"{kind}:{ident}".encode()).hexdigest()[:16]


def _digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _valid_manifest(sha: str, data: Any) -> bool:
    """True when a stored manifest is shaped as the wrapper wrote it for ``sha``."""
    if not isinstance(data, dict) or data.get("build_id") != sha:
        return False
    content = data.get("content_sha256")
    if not isinstance(content, str) or _SHA_RE.fullmatch(content) is None:
        return False
    for key in ("total_bytes", "limit_bytes"):
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            return False
    sections = data.get("sections")
    if not isinstance(sections, list) or not all(
        isinstance(section, dict) and isinstance(section.get("id"), str)
        for section in sections
    ):
        return False
    inputs = data.get("inputs")
    return (
        isinstance(inputs, dict)
        and isinstance(inputs.get("consent"), bool)
        and isinstance(inputs.get("category"), str)
        and isinstance(inputs.get("data"), str)
    )


def _read_latest_manifest(export_dir: Path) -> dict[str, Any] | None:
    """The newest ``<sha>.manifest.json`` whose ``<sha>.json.gz`` exists (executor).

    Defensive: an unreadable, malformed or orphaned manifest is skipped, never
    raised, so setup never fails on it.
    """
    if not export_dir.is_dir():
        return None
    found: list[tuple[float, str, dict[str, Any]]] = []
    for path in export_dir.glob(f"*{_MANIFEST_SUFFIX}"):
        sha = path.name[: -len(_MANIFEST_SUFFIX)]
        if _SHA_RE.fullmatch(sha) is None or not (export_dir / f"{sha}.json.gz").is_file():
            continue
        try:
            mtime = path.stat().st_mtime
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if _valid_manifest(sha, data):
            found.append((mtime, sha, data))
    if not found:
        return None
    return dict(max(found, key=lambda item: (item[0], item[1]))[2])


def _section_view(section: Mapping[str, Any]) -> dict[str, Any]:
    """One built section as the panel reads it: ``{id, bytes, counts}``.

    The worker's section (and the stored manifest) is flat: ``devices`` and
    ``candidates`` on signatures, ``n`` elsewhere. The read model nests the
    figures under ``counts`` (the ``ShareSection`` contract of ``api.ts`` and
    UI-SPEC S36); a section carries only the counts it has, never a made-up zero.
    """
    counts = {key: section[key] for key in ("devices", "candidates", "n") if key in section}
    return {"id": section.get("id"), "bytes": section.get("bytes"), "counts": counts}


def _write_text_atomic(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` through a temp file and a rename (executor)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def prune_exports(export_dir: Path, now_s: float) -> list[str]:
    """Cut the stored bundles back to the retention rule (D-07; blocking, executor only).

    Only files directly in ``export_dir`` whose whole name is 64 lowercase hex
    plus ``.json.gz`` are bundles; every other name (a job directory, a temp
    file, a foreign file) is never listed, read or deleted, and ``work/`` is
    never entered. The newest ``EXPORT_KEEP`` bundles by mtime stay, and so does
    every bundle with ``now_s - mtime < EXPORT_KEEP_YOUNG_S``; the rest go with
    their ``<sha>.manifest.json``. A manifest whose bundle is gone is deleted too.
    Returns the removed build ids (for a debug line without content).
    """
    if not export_dir.is_dir():
        return []
    bundles: list[tuple[float, str]] = []
    manifests: list[str] = []
    with os.scandir(export_dir) as entries:
        for entry in entries:
            name = entry.name
            if name.endswith(_BUNDLE_SUFFIX):
                sha = name[: -len(_BUNDLE_SUFFIX)]
                if _SHA_RE.fullmatch(sha) is None:
                    continue
                try:
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    bundles.append((entry.stat(follow_symlinks=False).st_mtime, sha))
                except OSError:
                    continue
            elif name.endswith(_MANIFEST_SUFFIX):
                sha = name[: -len(_MANIFEST_SUFFIX)]
                if _SHA_RE.fullmatch(sha) is not None:
                    manifests.append(sha)
    bundles.sort(reverse=True)
    removed: list[str] = []
    kept: set[str] = set()
    for rank, (mtime, sha) in enumerate(bundles):
        if rank < EXPORT_KEEP or now_s - mtime < EXPORT_KEEP_YOUNG_S:
            kept.add(sha)
            continue
        with contextlib.suppress(OSError):
            (export_dir / f"{sha}{_BUNDLE_SUFFIX}").unlink()
        with contextlib.suppress(OSError):
            (export_dir / f"{sha}{_MANIFEST_SUFFIX}").unlink()
        removed.append(sha)
    for sha in manifests:
        if sha not in kept and sha not in removed:
            with contextlib.suppress(OSError):
                (export_dir / f"{sha}{_MANIFEST_SUFFIX}").unlink()
    return removed


def _touch_and_prune(export_dir: Path, build_id: str, now_s: float) -> list[str]:
    """Mark the build just made as the newest bundle, then prune (executor).

    A rebuild of an unchanged profile re-uses its existing file (it is never
    rewritten), so its mtime may be the oldest of all; touching it first makes
    the build the admin is about to download the one retention keeps.
    """
    with contextlib.suppress(OSError):
        os.utime(export_dir / f"{build_id}{_BUNDLE_SUFFIX}", (now_s, now_s))
    return prune_exports(export_dir, now_s)


async def async_remove_export_data(hass: HomeAssistant) -> None:
    """Delete every stored bundle with the config entry (D-07).

    The export root is a sibling of the learning and back-fill roots, so neither
    ``async_remove_learning_data`` nor ``async_remove_backfill_data`` covers it.
    """
    root = hass.config.path(BUFFER_DIR, EXPORT_DIR)
    await hass.async_add_executor_job(shutil.rmtree, root, True)


class ShareManager:
    """The per-hub share manager (``hub.share``): one bundle build at a time."""

    def __init__(self, hass: HomeAssistant, entry: Any, hub: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.hub = hub
        self._manifest: dict[str, Any] | None = None
        self._job: dict[str, Any] | None = None
        self._stage_task: Any = None
        self._wrapper_task: Any = None
        # Held across the collection and the stage start, never across the worker
        # run, so a later cancel never waits on it.
        self._op_lock = asyncio.Lock()

    # -- paths ----------------------------------------------------------------

    def _export_dir(self) -> Path:
        return Path(self.hass.config.path(BUFFER_DIR, EXPORT_DIR))

    def _job_path(self) -> Path:
        return self._export_dir() / _JOB_DIR / _JOB_FILE

    # -- lifecycle ------------------------------------------------------------

    async def async_load(self) -> None:
        """Prune the stored bundles (D-07), then read the newest manifest whose bundle exists.

        Never raises on a bad file: an unreadable directory only skips the prune.
        """
        try:
            removed = await self.hass.async_add_executor_job(
                prune_exports, self._export_dir(), time.time()
            )
        except OSError:
            removed = []
        if removed:
            _LOGGER.debug("Pruned %d stored profile bundles at setup", len(removed))
        self._manifest = await self.hass.async_add_executor_job(
            _read_latest_manifest, self._export_dir()
        )

    async def async_unload(self) -> None:
        """Cancel a running build and await its wrapper task."""
        if self._stage_task is not None and not self._stage_task.done():
            self._stage_task.cancel()
        wrapper = self._wrapper_task
        if wrapper is not None:
            if not wrapper.done():
                wrapper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await wrapper
        self._stage_task = None
        self._wrapper_task = None

    # -- read models ----------------------------------------------------------

    def job_running(self) -> bool:
        """True while a build runs (including its collection)."""
        return self._job is not None and self._job.get("state") == "running"

    def last_job(self) -> dict[str, Any] | None:
        """A copy of the current job view (``{state, code}``), or None.

        None after a successful build (the wrapper clears it); after a failed build
        it is ``{"state": "failed", "code": ...}`` while the previous manifest is
        kept, so a consumer that follows a build reads this before
        ``latest_manifest`` and never takes the older file for the new build.
        """
        return dict(self._job) if self._job is not None else None

    def latest_manifest(self) -> dict[str, Any] | None:
        """The latest build's manifest (Phase 17's consumer), or None."""
        return dict(self._manifest) if self._manifest is not None else None

    def _input_tokens(self, rows: list[dict[str, Any]]) -> dict[str, Any]:
        """The D-15 staleness inputs of the Share page: ``{consent, category, data}``.

        A cheap revision comparison on the event loop: it reads only the rows its
        caller already holds plus revision counters, never the job, the collector
        or the executor (OQ8). ``data`` hashes the dismissal revision, the stored
        candidates' creation time, the validation report's ``generated_at``, the HA
        time zone (the job's ``tz_name``) and per row the expect token, active
        version and run counts; evidence
        ``computed_at`` is never an input (a capture preview re-stamps it at every
        read). The tokens are never written into the bundle.
        """
        hub = self.hub
        report = getattr(getattr(hub, "validation", None), "latest_report", None)
        generated_at = report.get("generated_at") if isinstance(report, dict) else None
        dismissals = getattr(hub, "dismissals", None)
        category_rows = sorted(
            (
                [r["kind"], _order_token(r["kind"], r["id"]), r["category"], r["category_source"]]
                for r in rows
            ),
            key=lambda item: (item[0], item[1]),
        )
        data_rows = sorted(
            (
                [
                    r["kind"],
                    _order_token(r["kind"], r["id"]),
                    r["expect"],
                    r["active_v"],
                    r["n_runs"],
                    r["n_captured"],
                ]
                for r in rows
            ),
            key=lambda item: (item[0], item[1]),
        )
        return {
            # Identity with True: only a real boolean True is consent, never a
            # stored "true" or 1 (SHARE-03).
            "consent": settings.option(self.entry, CONF_SHARE_WINDOW, False) is True,
            "category": _digest(category_rows),
            "data": _digest(
                {
                    "dismissals": dismissals.revision() if dismissals is not None else "",
                    "candidates": hub.learning.candidates_created_at,
                    "validation": str(generated_at) if generated_at else None,
                    "tz": str(self.hass.config.time_zone),
                    "rows": data_rows,
                }
            ),
        }

    async def async_state_view(self) -> dict[str, Any]:
        """The Share page read model: rows, the shown build, the job and the stale reason.

        One ``visible_candidates()`` read and one ``share_rows`` read per call,
        then the cheap tokens. It never calls the collector or
        ``build_context_job`` (D-15, OQ8); its only executor call is one existence
        check of the built file. ``share_rows`` still computes the run counts
        through one ``evidence_view`` per row on the loop: accepted read-model
        cost, the same the review list pays.
        """
        rows = review_actions.share_rows(self.hub, self.hub.learning.visible_candidates())
        tokens = self._input_tokens(rows)
        manifest = self._manifest
        build: dict[str, Any] | None = None
        stale: str | None = None
        if manifest is not None:
            build_id = str(manifest["build_id"])
            exists = await self.hass.async_add_executor_job(
                (self._export_dir() / f"{build_id}.json.gz").is_file
            )
            build = {
                "build_id": build_id,
                "total_bytes": int(manifest["total_bytes"]),
                "sections": [_section_view(s) for s in manifest["sections"]],
            }
            if not exists:
                stale = "expired"
            else:
                inputs = manifest["inputs"]
                stale = next(
                    (key for key in ("consent", "category", "data") if inputs[key] != tokens[key]),
                    None,
                )
        job = self._job
        return {
            "empty": not rows,
            "consent": {"window": tokens["consent"]},
            "limit_bytes": EXPORT_LIMIT_BYTES,
            "rows": [
                {
                    "kind": r["kind"],
                    "id": r["id"],
                    "name": r["name"],
                    "category": r["category"],
                    "category_source": r["category_source"],
                    "n_runs": r["n_runs"],
                    "expect": r["expect"],
                }
                for r in rows
            ],
            "build": build,
            "job": None if job is None else {"state": job["state"], "code": job["code"]},
            "stale": stale,
        }

    # -- the build ------------------------------------------------------------

    async def async_start_build(self) -> dict[str, Any]:
        """Start a bundle build under the slot and answer at once with the running job.

        The refusals are raised before any await or file write, in this order
        (the back-fill start-flow order): ``already_running`` while the lock is
        held, a share job runs, or the learning slot is busy (a run, rescore,
        refit, validation or back-fill, or a stopped supervisor); then
        ``empty_profile`` when the one ``share_rows`` read has no row. Only then
        the input tokens, the collector and the stage start. One
        ``visible_candidates()`` read and one ``share_rows`` read; the input
        tokens come from that read, before collecting. The running job view is
        registered BEFORE the first await, so ``share/state`` reads during the
        collection already answer ``running``; the window consent the bundle is
        built with is the token's own value, read once. If the collector or the
        stage start raises, the job view is cleared and the job file deleted
        before the exception propagates; a busy slot at the stage start is
        ``already_running`` too.
        """
        if self._op_lock.locked() or self.job_running():
            raise _refuse("share_already_running")
        learning = getattr(self.hub, "learning", None)
        if learning is not None and (learning._job_active() or learning._stopped):
            raise _refuse("share_already_running")
        async with self._op_lock:
            if self.job_running():
                raise _refuse("share_already_running")
            rows = review_actions.share_rows(
                self.hub, self.hub.learning.visible_candidates()
            )
            if not rows:
                raise _refuse("share_empty_profile")
            inputs = self._input_tokens(rows)
            self._job = {"state": "running", "code": None}
            started = False
            try:
                await self._async_collect(rows, window_enabled=inputs["consent"])
                try:
                    stage_task = await self.hub.learning.async_start_exclusive_stage(
                        "bundle", self._job_path(), on_progress=None
                    )
                except ServiceValidationError:
                    raise _refuse("share_already_running") from None
                started = True
            finally:
                if not started:
                    self._job = None
                    await self._async_discard_job_file()
            self._stage_task = stage_task
            self._wrapper_task = self.entry.async_create_background_task(
                self.hass,
                self._run_wrapper(inputs, stage_task),
                "powerguesser_share_wrapper",
            )
            return {"job": {"state": "running", "code": None}}

    async def _async_collect(
        self, rows: list[dict[str, Any]], *, window_enabled: bool
    ) -> dict[str, Any]:
        """Collect the name-free job from the rows and write it (the collector).

        Runs on the event loop with a yield per row: ``evidence_view`` per row
        (never the raw stored evidence, so dismissal tombstones are honoured),
        the validation reduction, then ``build_context_job`` and the job file
        write in the executor. It never reads ``entry.options``: the window
        consent is its argument, so the bundle and its consent token cannot
        disagree. Nothing in the job carries a name, an entity id, a label or a
        raw signature id (D-10, T-16-05).
        """
        hub = self.hub
        targets: list[dict[str, Any]] = []
        orders: dict[str, str] = {}
        by_uuid: dict[str, str] = {}
        for row in rows:
            targets.append(self._collect_target(row))
            order = _order_token(row["kind"], row["id"])
            if row["kind"] == "candidate":
                orders[row["id"]] = order
            else:
                by_uuid[row["id"]] = order
                record = hub.devices.record(row["id"]) or {}
                for sig in [record.get("signature_id"), *(record.get("aliases") or [])]:
                    if isinstance(sig, str) and sig:
                        orders.setdefault(sig, order)
            await asyncio.sleep(0)
        validation = self._reduce_validation(
            getattr(getattr(hub, "validation", None), "latest_report", None),
            orders,
            by_uuid,
        )
        context = await self.hass.async_add_executor_job(hub.learning.build_context_job)
        job: dict[str, Any] = {
            "stage_dir": str(self._export_dir()),
            "context": {
                "buffer_path": context["buffer_path"],
                "grid_s": context["grid_s"],
                "enabled_event_types": list(context["enabled_event_types"]),
                "metered_channels": list(context["metered_channels"]),
                "phase_channels": dict(context["phase_channels"]),
                "session_windows": [
                    {
                        "channel": w.get("channel"),
                        "key": w.get("key"),
                        "start_ms": w.get("start_ms"),
                        "end_ms": w.get("end_ms"),
                        "target_kind": w.get("target_kind"),
                    }
                    for w in context["session_windows"]
                    if isinstance(w, dict)
                ],
            },
            "tz_name": str(self.hass.config.time_zone),
            "limit_bytes": EXPORT_LIMIT_BYTES,
            "window": {"enabled": bool(window_enabled)},
            "targets": targets,
            "validation": validation,
        }
        job_path = self._job_path()

        def _write() -> None:
            job_path.parent.mkdir(parents=True, exist_ok=True)
            job_path.write_text(json.dumps(job, sort_keys=True), encoding="utf-8")

        await self.hass.async_add_executor_job(_write)
        return job

    def _collect_target(self, row: dict[str, Any]) -> dict[str, Any]:
        """One name-free target of the job from a share row (event loop)."""
        hub = self.hub
        if row["kind"] == "candidate":
            artefact: Any = row["cand"]
            evidence, state = review_actions.evidence_view(hub, cand=row["cand"])
        else:
            artefact, _active_v = hub.devices.active_artefact_and_version(row["uuid"])
            evidence, state = review_actions.evidence_view(hub, dev_uuid=row["uuid"])
        artefact = artefact if hasattr(artefact, "get") else {}
        detector = artefact.get("kind")
        detector = detector if detector in ("switched", "program") else "switched"
        return {
            "kind": row["kind"],
            "order": _order_token(row["kind"], row["id"]),
            "detector": detector,
            "category": row["category"],
            "category_source": row["category_source"],
            "states": [
                _reduce_state(s)
                for s in (artefact.get("states") or [])
                if hasattr(s, "get")
            ],
            "session": _reduce_session(artefact.get("session")) if detector == "program" else None,
            "evidence": _reduce_evidence(evidence, state),
        }

    @staticmethod
    def _reduce_validation(
        report: Any, orders: dict[str, str], by_uuid: dict[str, str]
    ) -> dict[str, Any] | None:
        """The latest validation report reduced to the schema keys, ids replaced by order tokens."""
        if not isinstance(report, dict):
            return None

        def _items(key: str) -> list[dict[str, Any]]:
            raw = report.get(key)
            return [i for i in raw if isinstance(i, dict)] if isinstance(raw, list) else []

        devices = []
        for item in _items("devices"):
            baseline = item.get("baseline") if isinstance(item.get("baseline"), dict) else {}
            devices.append(
                {
                    "target": orders.get(str(item.get("signature_id") or "")),
                    "class": item.get("class"),
                    "n_events": item.get("n_events"),
                    "energy_true_wh": item.get("energy_true_wh"),
                    "energy_est_wh": item.get("energy_est_wh"),
                    "energy_error_pct": item.get("energy_error_pct"),
                    "nde": item.get("nde"),
                    "mae_w": item.get("mae_w"),
                    "bias_pct": item.get("bias_pct"),
                    "baseline_energy_error_pct": baseline.get("energy_error_pct"),
                    "baseline_nde": baseline.get("nde"),
                    "usable_holdout_days": item.get("usable_holdout_days"),
                    "passes": item.get("passes"),
                    "reasons": item.get("reasons"),
                }
            )
        classes = [
            {
                "class": item.get("class"),
                "peers": item.get("peers"),
                "passing": item.get("passing"),
                "n_events": item.get("n_events"),
                "median_error_pct": item.get("median_error_pct"),
                "max_error_pct": item.get("max_error_pct"),
                "median_nde": item.get("median_nde"),
                "median_mae_w": item.get("median_mae_w"),
                "median_baseline_nde": item.get("median_baseline_nde"),
                "passes": item.get("passes"),
            }
            for item in _items("classes")
        ]
        sessions = [
            {
                "target": by_uuid.get(str(item.get("device_uuid") or "")),
                "status": item.get("status"),
                "reason": item.get("reason"),
                "energy_error_pct": item.get("energy_error_pct"),
                "nde": item.get("nde"),
                "mae_w": item.get("mae_w"),
                "n_events": item.get("n_events"),
                "usable_holdout_days": item.get("usable_holdout_days"),
                "passes": item.get("passes"),
                "reasons": item.get("reasons"),
            }
            for item in _items("sessions")
        ]
        return {
            "status": report.get("status"),
            "reason": report.get("reason"),
            "devices": devices,
            "classes": classes,
            "sessions": sessions,
        }

    async def _async_discard_job_file(self) -> None:
        """Delete the job file (executor); a missing file is fine."""
        job_path = self._job_path()

        def _unlink() -> None:
            with contextlib.suppress(OSError):
                job_path.unlink()

        await self.hass.async_add_executor_job(_unlink)

    async def _run_wrapper(self, inputs: dict[str, Any], stage_task: Any) -> None:
        """Await the stage and turn its outputs into the manifest, or a failed job.

        The success branch validates the outputs itself: it subscripts the keys it
        needs (a missing key is a ``KeyError``) and requires a 64-hex sha256, so a
        malformed result lands in the exception branch as ``build_failed`` and
        nothing named ``None.manifest.json`` can ever be written. The job file is
        always deleted.
        """
        try:
            outputs = await stage_task
            refused = outputs.get("refused")
            if refused:
                # The stage returns its refusals: an oversize profile is never cut
                # to fit (too_large); anything else it refuses is a failed build.
                code = "too_large" if refused == "too_large" else "build_failed"
                self._job = {"state": "failed", "code": code}
                return
            sha256 = outputs["sha256"]
            content_sha256 = outputs["content_sha256"]
            total_bytes = outputs["total_bytes"]
            sections = outputs["sections"]
            if not isinstance(sha256, str) or _SHA_RE.fullmatch(sha256) is None:
                raise ValueError("bundle stage returned a malformed sha256")
            built_sections = [dict(s) for s in sections]
            # The window summary is present only when the bundle holds the window
            # (the consent was on when this build started): its step count.
            window_section = next((s for s in built_sections if s.get("id") == "window"), None)
            manifest = {
                "build_id": sha256,
                "content_sha256": str(content_sha256),
                "total_bytes": int(total_bytes),
                "limit_bytes": int(outputs["limit_bytes"]),
                "sections": built_sections,
                "window": None if window_section is None else {"n": int(window_section["n"])},
                "inputs": dict(inputs),
            }
            manifest_path = self._export_dir() / f"{sha256}{_MANIFEST_SUFFIX}"
            await self.hass.async_add_executor_job(
                _write_text_atomic, manifest_path, json.dumps(manifest, sort_keys=True)
            )
            # D-07: cut the store back now that this build is in it. A prune
            # failure never fails the build (the file and manifest are written).
            try:
                removed = await self.hass.async_add_executor_job(
                    _touch_and_prune, self._export_dir(), sha256, time.time()
                )
            except OSError:
                removed = []
            if removed:
                _LOGGER.debug("Pruned %d stored profile bundles after a build", len(removed))
            self._manifest = manifest
            self._job = None
        except asyncio.CancelledError:
            current = asyncio.current_task()
            cancelling = (
                current.cancelling()
                if current is not None and hasattr(current, "cancelling")
                else 0
            )
            if cancelling > 0:
                raise  # unload: the wrapper itself was cancelled
            # The stage task was cancelled (the supervisor stopped): a failed build.
            self._job = {"state": "failed", "code": "build_failed"}
        except Exception:  # noqa: BLE001 - any stage or manifest failure is build_failed
            _LOGGER.warning("Profile bundle build failed", exc_info=True)
            self._job = {"state": "failed", "code": "build_failed"}
        finally:
            self._wrapper_task = None
            self._stage_task = None
            with contextlib.suppress(Exception):
                await self._async_discard_job_file()

    async def async_wait_build(self) -> None:
        """Await the running build's wrapper (tests and the headless path)."""
        wrapper = self._wrapper_task
        if wrapper is not None and not wrapper.done():
            await wrapper


def _num_box(value: Any) -> Any:
    return (
        {"lo": value.get("lo"), "p50": value.get("p50"), "hi": value.get("hi")}
        if hasattr(value, "get")
        else None
    )


def _reduce_state(state: Any) -> dict[str, Any]:
    """One artefact state reduced to the schema keys (the builder normalises phase_share)."""
    return {
        "rise_w": _num_box(state.get("rise_w")),
        "fall_w": _num_box(state.get("fall_w")),
        "dur_s": _num_box(state.get("dur_s")),
        "plateau_w": _num_box(state.get("plateau_w")),
        "phase_share": state.get("phase_share"),
    }


def _reduce_session(session: Any) -> dict[str, Any] | None:
    """A program session reduced to the schema keys, with the nested terminal fall box lifted.

    The compiled artefact nests the terminal box (``session.terminal.fall_w``,
    ``engine/learning/stages.py``), so ``terminal_fall_w`` is read from there and
    is null only when the artefact has none.
    """
    if not hasattr(session, "get"):
        return None
    terminal = session.get("terminal")
    stages = session.get("stages")
    return {
        "energy_wh": _num_box(session.get("energy_wh")),
        "dur_s": _num_box(session.get("dur_s")),
        "n_segments": _num_box(session.get("n_segments")),
        "stages": (
            [
                {
                    "level_w": _num_box(st.get("level_w")),
                    "entry_w": _num_box(st.get("entry_w")),
                    "dur_s": _num_box(st.get("dur_s")),
                    "optional": st.get("optional") is True,
                }
                for st in stages
                if hasattr(st, "get")
            ]
            if isinstance(stages, list)
            else None
        ),
        "terminal_fall_w": _num_box(
            terminal.get("fall_w") if hasattr(terminal, "get") else None
        ),
    }


def _reduce_evidence(evidence: Any, state: str) -> dict[str, Any]:
    """The evidence view reduced to the job's evidence keys (heat counts only, no tz, no times)."""
    ready = state == "ready" and hasattr(evidence, "get")
    if not ready:
        return {
            "state": state,
            "n_runs": None,
            "heat_counts": None,
            "profile": None,
            "phase": None,
            "occurrences": [],
        }
    heat = evidence.get("heat")
    profile = evidence.get("profile")
    profile = profile if hasattr(profile, "get") else {}
    occurrences = evidence.get("occurrences")
    return {
        "state": state,
        "n_runs": evidence.get("n_runs"),
        "heat_counts": heat.get("counts") if hasattr(heat, "get") else None,
        "profile": {
            "step_w": profile.get("step_w"),
            "dur_s": profile.get("dur_s"),
            "wh_per_run": profile.get("wh_per_run"),
            "wh_per_day": profile.get("wh_per_day"),
        },
        "phase": profile.get("phase"),
        "occurrences": [
            {
                "start_ms": occ.get("start_ms"),
                "dur_s": occ.get("dur_s"),
                "step_w": occ.get("step_w"),
                "energy_wh": occ.get("energy_wh"),
                "captured": occ.get("captured") is True,
            }
            for occ in (occurrences if isinstance(occurrences, list) else [])[:_OCCURRENCES_SENT]
            if hasattr(occ, "get")
        ],
    }


class ExportView(HomeAssistantView):
    """``GET /api/powerguesser/export/{build_id}``: the built bundle, admin only.

    With no PowerGuesser entry loaded it answers 404 ``not_found`` without any
    filesystem access (T-16-40). The id must be 64 lowercase hex before any
    filesystem access (T-16-02); the file is read from the fixed export
    directory in the executor and re-hashed on every request, so the served
    bytes always hash to the id the panel shows (T-16-04). It answers
    ``application/gzip`` with a ``Content-Disposition`` attachment and no
    ``Content-Encoding``.
    """

    url = "/api/powerguesser/export/{build_id}"
    name = "api:powerguesser:export"
    requires_auth = True

    @require_admin
    async def get(self, request: web.Request, build_id: str) -> web.Response:
        """Serve the bundle file for ``build_id`` after re-hashing it."""
        hass: HomeAssistant = request.app[KEY_HASS]
        if panel_api.loaded_hub(hass) is None:
            # A disabled or unloaded integration serves no bundle (T-16-40), the
            # way every share command answers not_loaded; no filesystem access.
            return self.json({"code": "not_found"}, status_code=404)
        if _SHA_RE.fullmatch(build_id) is None:
            return self.json({"code": "not_found"}, status_code=404)
        path = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{build_id}.json.gz"))

        def _read() -> tuple[bytes, str] | None:
            try:
                data = path.read_bytes()
            except OSError:
                return None
            return data, hashlib.sha256(data).hexdigest()

        found = await hass.async_add_executor_job(_read)
        if found is None:
            return self.json({"code": "not_found"}, status_code=404)
        data, digest = found
        if digest != build_id:
            return self.json({"code": "export_corrupt"}, status_code=409)
        return web.Response(
            body=data,
            content_type="application/gzip",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="powerguesser-profile-v1-{build_id[:8]}.json.gz"'
                ),
                "Cache-Control": "no-store",
            },
        )


@callback
def async_register_export_view(hass: HomeAssistant) -> None:
    """Register the export view once per process (a view cannot be unregistered).

    With no HTTP server (``hass.http`` is None: a bare ``hass`` that never set up
    ``http``) there is nothing to register on and the flag stays unset, so a later
    setup with a server still registers the view. Real Home Assistant loads the
    declared ``http`` dependency first, so the guard never fires there.
    """
    if hass.data.get(DATA_EXPORT_VIEW) or hass.http is None:
        return
    hass.http.register_view(ExportView())
    hass.data[DATA_EXPORT_VIEW] = True
