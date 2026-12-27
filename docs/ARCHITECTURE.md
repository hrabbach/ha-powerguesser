<!-- generated-by: gsd-doc-writer -->
# Architecture

## System overview

PowerGuesser is a Home Assistant custom integration (`integration_type: service`,
`iot_class: calculated`, single config entry) for non-intrusive load monitoring (NILM). It
reads the Energy dashboard preferences and the power entities already configured there (grid
`stat_rate`, solar and battery when present, metered devices, optional per-phase power
entities), maintains its own 90-day SQLite sample buffer, and computes a gross/remainder
power snapshot in real time. On top of that snapshot it runs two engines: a deterministic,
local online detector that attributes residual power to confirmed device signatures, and a
scheduled learning pipeline that extracts candidate signatures from the buffer — using an
OpenAI-compatible LLM endpoint **only** during learning, never during day-to-day detection.
Outputs are sensor entities (gross, remainder, per-device power/energy, diagnostics),
Home Assistant Repairs issues, validated per-device energy estimates, and, on request,
back-filled historical energy statistics for a confirmed device.

Two opt-in outbound paths exist besides the learning LLM call, each behind its own consent
and its own Store: the LLM request (learning phase only) and the upload of a redacted
profile bundle to a collection server. Only these two modules may reach the network (a
test enforces the list of call sites). See [PRIVACY.md](PRIVACY.md).

The codebase is split into two layers with a hard boundary:

- **Home Assistant layer** (`custom_components/powerguesser/*.py`) — everything that touches
  `homeassistant.*`: config flow, hub, entity platforms, Stores, Repairs, the LLM HTTP client,
  the profile upload client, the back-fill recorder writes and the subprocess supervisor.
- **Engine** (`custom_components/powerguesser/engine/`) — HA-free computation (numpy/scipy in
  the learning/detect paths). The engine is loaded standalone in a separate, low-priority
  worker process via `engine/worker_entry.py` under the private package name
  `powerguesser_engine`, so worker stages never import Home Assistant.

## Component diagram

```mermaid
graph TD
    subgraph HAL["Home Assistant layer (custom_components/powerguesser/)"]
        HUB["PowerGuesserHub — hub.py"]
        BW["BufferWriter — buffer_writer.py"]
        DEV["DeviceRuntime — devices.py"]
        LS["LearningSupervisor — learning.py"]
        VM["ValidationManager — validation.py"]
        BF["BackfillManager — backfill.py"]
        SH["ShareManager — share.py"]
        SU["ShareUploadManager — share_upload.py"]
    end
    subgraph ENG["HA-free engine (engine/)"]
        BUF["BufferDB (SQLite) — buffer.py"]
        CORE["Snapshot pipeline — prefs / settle / intervals / compute"]
        DET["Online detector — detect/"]
        WRK["Worker subprocess — worker_entry.py (learning/, validation/, backfill, export/)"]
    end

    SRC["Energy prefs + power entity states"] --> HUB
    HUB --> CORE
    CORE --> HUB
    HUB --> BW
    BW --> BUF
    HUB --> DEV
    DEV --> DET
    BUF --> WRK
    LS --> WRK
    VM --> WRK
    BF --> WRK
    SH --> WRK
    LS -->|"prompts (learning phase only)"| LLMEP["OpenAI-compatible LLM endpoint"]
    BF -->|"hourly statistics"| REC["HA Recorder"]
    SH -->|"bundle file"| SU
    SU -->|"consented POST"| COL["Collection server"]
    HUB --> OUT["Sensors, buttons, Repairs issues"]
    DEV --> OUT
```

## Data flow

### 1. Live measurement path (continuous)

1. HA fires state-change and state-report events for every tracked entity (gross sources,
   metered devices, phase entities, active plug-session plugs).
   `PowerGuesserHub._on_state_changed` / `_on_state_reported` receive them.
2. `parse_watts` (hub.py) normalises each state to watts; `BufferWriter.record`
   (buffer_writer.py) batches the sample in memory per buffer channel and flushes to SQLite
   periodically on the executor (`BufferDB`, `buffer.sqlite` under `<config>/powerguesser/`).
3. Each sample also feeds the per-entity `IntervalProfiler` (engine/intervals.py), which
   measures the real sample cadence and drives the staleness and effective-interval gates,
   and the `SettleAligner` (engine/settle.py), which time-aligns the multi-source gross
   signal. A publish waits for:
   - the grid or home meter, at most about 10 s longer than its usual gap;
   - solar and battery sources with regular gaps, at most half of the meter's usual gap after
     the meter's write. One that writes only on change is waited for only if it writes about as
     often as the meter (median gap at most 1.25 times the meter's), and no longer than its own
     90th-percentile gap plus 0.5 s after its last write. A re-reporting one that is slower than
     that is waited for without the bound of half a gap;
   - a timed-out source.

   Any other solar or battery source is not waited for: one with irregular gaps, one whose gap
   is not measured yet, or one that writes only on change and less often than the meter. Then
   the publish waits for 0.5 s without a gross write, at most 2 s after the last awaited source
   has written or its wait has ended.

   A value that a publish went out without can still come late: within half of its source's
   usual gap (15 s while that is not measured) after the time stamp of that publish, and before
   the meter's next write. Solar and battery can write several times in between; that ends the
   time only for the source that writes, and for a late meter. If the late value differs from the
   value published, the set is published once more, 0.5 s after the late write. This happens at
   most once per late source, so a reading with two late sources can be corrected twice. A
   correction is stamped like every set, with the newest write in it, here the late one. It does
   not take back the first publish: the sensors
   have shown the wrong value until then, and the detector gets both rows, of which the wrong one
   counts only if a grid point lies between the two time stamps.

   A battery or solar source that stops writing while its last value is within 5 W (battery)
   or 0.5 W (solar) is held at that value instead of timing out, so a sensor that has frozen
   within that band is not noticed; an `unavailable` battery still blocks gross at once.
   An `unavailable` solar source counts as 0 W until it writes again and does not block gross.
   A solar source silent above its band without being `unavailable` still times out.
4. The publish follows that quiet time and, like a correction, is fired by a one-shot timer in
   the hub. Then `compute_snapshot` (engine/compute.py) produces a `Snapshot` (gross W,
   metered W, remainder W, over-attribution, plausibility) that the hub publishes through its
   `DataUpdateCoordinator` to `GrossPowerSensor` and `RemainderPowerSensor`. The metered plugs
   are read as of the sample's time stamp, the phases at the publish. `SignSelfCheck`
   (engine/selfcheck.py) and the `IssueReconciler` (issues.py) turn configuration and
   plausibility problems into Repairs issues.
5. `DeviceRuntime` (devices.py) resamples the residual onto an epoch-aligned grid
   (`GridResampler`, engine/detect/stream.py) at the measured effective interval and runs the
   `OnlineDetector` (engine/detect/online.py), which attributes rising/falling edges to the
   confirmed device models (box matching, joint subset scoring in detect/joint.py, program
   stage tracking in detect/program.py). Results update the per-device power and energy
   sensors. The effective interval is the largest median gap among the gross sources
   that count: the grid or home meter, and every other source whose gaps are regular; a source
   that writes only on change and has a usual gap above 45 s does not count. If that leaves
   nothing, the 45 s limit alone decides, and if nothing passes it, all sources count. A new
   value within 10 % (at least 1 s) of the interval in use is ignored, and the interval in use
   is kept over a restart. A value is kept only once the meter is measured. It is worked out
   again when a source's usual gap, class or restored state changes, not when only the
   regularity of its gaps does.
6. A 10-second tick (`TICK_INTERVAL` in const.py) drives staleness marking, plug-session end
   dates, and detector grid-point draining between publishes. It is no longer the only timer
   (step 4), and a tick that falls in the quiet time postpones its row until after the publish.
   While a write waits for the meter, or for solar or battery within the limits of step 3, a
   tick's row keeps the time stamp of the row before it.

### 2. Recorder bootstrap (first setup / rebuild)

On setup, `BootstrapRunner` (bootstrap.py) imports up to 90 days of recorder history into the
buffer so the system starts with usable data. The start is gated until every gross
`IntervalProfiler` has seen enough deltas (`MIN_DELTAS`) or a timeout releases the gate. The
runner publishes its progress through `bootstrap_coordinator` to
`BootstrappedUsableHistorySensor`.

### 3. Learning run (scheduled or `powerguesser.learn`)

1. `LearningSupervisor` (learning.py) starts a run on the configured schedule or via the
   admin service. It verifies LLM consent (`ConsentStore`, consent.py) and token/cost caps
   (engine/learning/budget.py) before anything leaves the network.
2. The heavy stages run one at a time in a niced worker subprocess:
   `python -P engine/worker_entry.py <stage> --job <dir> --watch-stdin`, prefixed with
   `ionice -c3` when available, with BLAS thread counts pinned to 1 and a
   `STAGE_TIMEOUT_S` timeout. The worker reports progress as JSON-lines events on stdout.
   The stage sequence is defined in engine/learning/worker.py:
   `extract → compile_score → rescore → refit → capture_refit → range_refit → validate →
   validate_sessions → shadow_link → evidence → backfill → bundle`.
   `range_refit` runs at the commit tail of a learning run, after the capture proposals: it
   re-fits the corrected phase ranges for confirmed devices whose active artefact still holds a
   legacy phase-gated state and stores the gated result as a pending proposal the admin
   accepts or discards (DET-07, D-14, D-23); nothing about the device changes until Accept.
   A result that would drop the phase check of a state is no proposal (reason `phase_check_lost`),
   and one still waiting from a 0.9.0 beta is withdrawn when the device records load.
   The last two are on-demand stages that reuse the same single-flight worker slot and are
   described in sections 6 and 7.
3. `extract` reads the residual series from the buffer (engine/learning/series.py), detects
   edges and episodes (episodes.py), clusters features with DBSCAN (digest.py), and emits a
   canonical digest. The supervisor builds the prompt (engine/learning/prompts.py) and calls
   the LLM **from the HA process** through `LlmClient` (llm_client.py) — the worker itself
   never talks to the network.
4. The LLM proposal is validated and sanitised (engine/learning/proposal.py), compiled into
   `SignatureArtefact` records with locally refitted state boxes (compile.py, stages.py),
   replayed and scored on a whole-day train/holdout split (score.py, split.py), and matched
   against prior candidates to preserve user decisions across runs (identity.py). After identity
   matching, `compile_score` attaches per-candidate **evidence** (build_evidence in
   engine/learning/evidence.py) from the same episode rows the learner scored.
5. The `evidence` worker stage refreshes that evidence in the same single-flight slot: at the end
   of `async_start`, after every released job (run, rescore, refit, stage — after the rescore hook
   so a due rescore keeps priority), and from the existing 6-hourly timer once a candidate's
   evidence is older than about 7 days. It sends no LLM request. This is the refresh path for
   pre-upgrade candidates and for validated candidates that never rescore again.
6. Surviving candidates land in the review store (review_store.py). The user confirms,
   renames, merges, or dismisses them through config-flow subentries or the review panel;
   confirmation turns a candidate into a device record managed by `DeviceRuntime`, whose
   artefact is compiled into a `DeviceModel`/`ProgramModel` for the online detector.

### 4. Holdout validation and plug sessions

`ValidationManager` (validation.py) runs the `validate*` worker stages against plug-in meter
sessions: shadow artefacts are replayed over the holdout days (engine/detect/replay.py),
linked to plug channels (engine/validation/link.py), and scored with energy-error, NDE/MAE,
and overlap metrics (metrics.py, overlap.py) against the class pass bars (classes.py). The
resulting report feeds `DeviceValidationSensor` and the accuracy table. A live drift guard
(engine/validation/drift.py) watches confirmed devices between validations. Active plug
sessions are tracked as extra buffer channels (`KIND_SESSION`) and, for candidate targets,
subtracted live from the remainder exactly once (hub.py).

### 5. Guided capture

Guided capture teaches PowerGuesser one real device run without waiting for a learning pass. It is
reachable from the dashboard (a `sensor.powerguesser_capture_status` enum sensor, the
`button.powerguesser_start_capture` / `button.powerguesser_stop_capture` buttons, the
`select.powerguesser_capture_target` select and the `text.powerguesser_capture_label` text — all
reading one `CaptureManager` through a dispatcher signal), from the panel's Capture tab, and from
the seven admin services below. When a capture reaches a
terminal state, `CaptureManager` fires one `powerguesser` event with `type: capture_finished` (ids
and numbers only; the capture label never travels on the bus — an automation reads it through
`capture_list`).
`CaptureManager` (`capture.py`) owns its own
`powerguesser.captures` Store and drives the flow. The seven admin services are:

- `powerguesser.capture_window` — snap a past local start/end window to the real rise/fall
  pair. `window.resolve_window` (engine/capture/window.py) validates the window (outside the
  buffer, across a gap, too short for the sample rate, too long, a future end, and ambiguous
  or non-existent local times in the Home Assistant time zone), then `snap.snap_run`
  (engine/capture/snap.py) rebuilds the learner's own residual over the window through the
  shared `_load_job_residual` and reuses `detect_edges` → `suppress_alignment_artefacts` →
  `pair_switched`, so a captured episode equals the extract row. The result carries edge
  times, step W, duration, Wh, a quality verdict (`clean` / `contaminated` / `ambiguous` /
  `none`) and the attachment; only a `clean` capture teaches.
- `powerguesser.capture_start` — start a live "on now" capture; a second start is refused
  while one is open.
- `powerguesser.capture_stop` — stop the open live capture and return at once with state
  `resolving`; the manager owns the settle wait and the max-open expiry timers and ends an
  open capture as `interrupted` on a restart.
- `powerguesser.capture_cancel` — cancel an open capture; idempotent on a finished one.
- `powerguesser.capture_list` — read every stored capture (or the one named by `capture_id`)
  with its result block, the interpreted window and its read-time resolved target.
- `powerguesser.capture_delete` — remove a stored capture and report whether its preview card
  was removed.
- `powerguesser.capture_reassign` — re-target a capture to a new device, a candidate or a
  confirmed device; the only action that rewrites a target.

A capture aimed at a new device or an existing `cap_` preview appears in Review at once as a
**preview candidate** derived at read time (`CaptureManager.preview_candidates`) from its clean
records, never stored — so delete, reassign, merge and dismiss can never leave a stale preview.
A capture aimed at a learned candidate or a confirmed device is stored and reported but
attaches as an example only (no new preview card). Confirming a preview is gated on
`CONFIRM_MIN_RUNS` clean runs (`CaptureManager`/`review_actions` raise `preview_needs_runs`), and
the gate never blocks reconciliation.

The next learning run reconciles the preview with the LLM's candidate. On the HA side
`learning._async_run` feeds the capture context into the local compile job (never a prompt):
`captures.identity_priors()` (the preview artefact dicts), `captures.capture_prior_ids()` (their
ids) and `captures.capture_anchors()` (each clean capture's snapped rise/fall). In
`identity.match_identities` (engine/learning/identity.py) a capture-origin prior sorts first in
the greedy one-to-one pass, so a capture of a dismissed shape reconciles instead of being
twin-suppressed; and a containment-anchor pass matches a still-unmatched learned artefact to a
capture prior when the artefact's own claims — the union of the train, validation and holdout
block replays — contain the captured episode within `ANCHOR_TOL_STEPS` grid steps. An anchor
attached to a learned candidate therefore anchors that candidate's identity: a later LLM artefact
for the same run keeps the learned id — **same load, same identity** — because the artefact must
itself claim the captured run (never a hijack). `worker.compile_score` maps each job
`capture_anchors` entry to the episode rows its rise/fall lies within tolerance of, drops an
anchor that maps to no row, and names the dropped ids in the output's `anchors_unmapped`, which
`learning` logs at debug level.

Captured windows are excluded from holdout validation from day one: every capture record carries
a holdout-exclusion marker, `run_validation` passes the capture windows to the validate stages,
and the report's `holdout.excluded_capture` names the windows that overlap the holdout and the
samples removed (engine/capture/exclusion.py). Captures whose target no longer resolves surface
in Review with a notice and as a non-fixable Repairs issue.

At settle, `CaptureManager._async_insight` runs one bounded, off-loop executor job: the pure
`similar()` (engine/capture/similar.py) scores every visible candidate and confirmed device from
the capture's own tolerance box and the learned boxes, returning a top-k list and a
`near_twin`/`twin` decision read over the **full** scored pool; the pure `earlier_runs()`
(engine/capture/earlier_runs.py) replays the captured signature over a bounded lookback ending at
the rise and returns `{n, basis}`. Both are advisory only, isolated per computation, and never
strand or fail the capture. The result is stored on the record (`result.similar`, `earlier_runs`)
returned by `capture_list`, carried by the status sensor's `last_result` and shown on the panel's
Capture tab for the newest capture.

Captures also reach the learning request as labelled **examples**. One HA-side builder,
`LearningSupervisor._round1_request`, is the single caller of `prompts.build_request` for the
preview action, the consent estimate and run round 1, so the preview body is byte-identical to the
sent body; capture rows (`CaptureManager.example_rows()`) are added fresh at request time and stay
out of the cached worker digest and the prepare-cache key. The HA-free
`engine/learning/examples.py` selects and trims the rows into an opaque, timestamp-free block
inside a byte budget (`eN`/`tN`, no capture id, labels only under `share_entity_names` in
`<example_names>`), the left-out count is reported in the payload, the preview response and the
status sensor, and the LLM's optional per-example verdicts are stored and shown as `llm_verdict`.
The capture windows are written into every production compile round, where
`worker._capture_gate_table` excludes them from round acceptance and from every acceptance-gate
call, so a captured run can never judge the update it informed.

Clean captures aimed at a confirmed device feed the `capture_refit` worker stage, which refits the
device on its captured runs plus the rows it already claims and judges the result through the same
capture-excluded gate. `learning._async_capture_proposals` routes a `gated` result to
`devices.async_set_proposal(source="capture", capture_ids, captures_snapshot_at)` and a failing one
to `async_record_rejected_proposal`; a newer gated proposal supersedes an unaccepted one (recorded
as `validation.last_superseded_proposal`) and Accept appends a version that rollback can undo.

### 6. History back-fill (on demand)

Back-fill makes a confirmed device's past visible in the Energy dashboard: it computes what the
live detector would have counted over the buffered window (up to 90 days) and writes that as the
device's own hourly energy statistics. It is reachable from the `powerguesser.backfill_device`
admin service and from the panel (the `powerguesser/backfill/*` websocket commands: `state`,
`preview`, `write`, `remove`, `cancel`).

1. **Preview (dry run first).** `BackfillManager` (backfill.py) checks eligibility, reads the
   device's first live statistics hour and unit on the recorder executor, and starts the
   `backfill` worker stage. That stage replays every confirmed device's active version together,
   keyed by device uuid and using the live detector's threshold, over the buffered window
   (`engine/backfill.py`: `backfill_window`, `replay_target_energy`, `hour_bins`,
   `zero_based_rows`, `day_table`). Hours are UTC; an hour is kept only when its sample coverage
   reaches the minimum, and the result is a per-day table, a total in kWh and the rows to write.
   The preview is cached outside the learning root and returned with a token.
2. **Write.** A write imports only the cached preview rows for that device and token — it never
   re-runs the replay, so nothing is written that the user was not shown. The rows are zero-based
   (`async_import_statistics`); the manager then queues `async_adjust_statistics` to shift the
   live chain by the total from the first live hour, so the cumulative sum stays continuous at the
   seam. A stale token, a moved first live hour or an expired cache refuses with
   `backfill_conflict`; an unvalidated device additionally requires `acknowledge_estimate`
   because its back-fill is an estimate. The result is recorded in the `powerguesser.backfill`
   Store, which keeps what every later remove needs (range, shift and a seam probe).
3. **Remove.** `async_clear_and_unshift` clears the written range and applies the reverse shift,
   then `async_verify_removed` checks the recorder state.

### 7. Profile bundle and optional upload

PowerGuesser can build a **profile bundle** — a small, name-free summary of what it learned —
so the project can improve its detection. Building and uploading are separate, individually
consented steps.

1. **Build.** `ShareManager` (share.py) collects the visible Share rows into a name-free job on
   the event loop, writes the job file in the executor and starts the `bundle` worker stage
   under the single-flight slot. The HA-free allow-list builder in `engine/export/` (`bundle.py`)
   turns the job into canonical schema v1 bytes: only keys in the frozen spec
   (`engine/export/schema.py`, published as `docs/bundle-schema-v1.json`) can appear, and
   `validate_bundle` checks the result. The worker gzips the bytes and writes
   `<config>/powerguesser/export/<sha256>.json.gz` atomically; a build over
   `EXPORT_LIMIT_BYTES` is refused as `too_large`. The bundle bytes are never built inside the
   HA process. Stored bundles are pruned to the newest few (younger files are always kept).
   Reading the Share page only compares cheap revision tokens and never collects or builds.
2. **Download.** `ExportView` (`/api/powerguesser/export/{build_id}`, admin-only) serves the
   stored file, re-hashing it on each request, so the downloaded bytes hash to the build id
   shown in the panel. Bundles are never placed under `<config>/www`.
3. **Upload (default off).** `ShareUploadManager` (share_upload.py) keeps its own consent Store
   (`powerguesser.share_upload`, never the LLM `ConsentStore`). Consent is bound to the endpoint
   origin, the bundle schema version, the consent-text version and the power-window scope; if
   any of these drift, uploads pause and a renewal is required. The only outbound request is
   `_async_post`, which POSTs the stored bundle file unchanged with exactly five headers
   (including `X-PG-Schema`, `X-PG-Install` — a random sharing ID created at consent — and
   `X-PG-Sha256`, which equals the build id). Consent is re-checked immediately before the POST.
   The collection server answers `204` for an accepted bundle; `429`/`503` defer the next
   attempt (the server's `Retry-After`, clamped to one hour to one day) and are not failures.
4. **Schedule and status.** An admin can upload on demand (`powerguesser/share/upload_now`) or
   enable a weekly schedule: each install gets a random offset within a week on a fixed weekly
   grid, one attempt is made per cycle, a failed attempt is retried after a day, and a busy
   worker slot defers the tick by an hour. An unchanged bundle is skipped. After three failed
   cycles in a row the upload manager raises its own Repairs warning (it uses its own
   `IssueReconciler`, never the hub's). Revoking consent (`upload_revoke`) clears the consent, the status and the sharing ID, and cancels a running upload; a later consent creates a new sharing ID.
   The panel's Share tab exposes build, consent, category and schedule controls through the
   `powerguesser/share/*` websocket commands.

The receiving side is a separate, minimal service outside this integration. It accepts a
single `POST /v1/bundles`, answers with bare status codes, and stores the file unchanged; it
never serves, lists or deletes stored bundles over the network.

## Key abstractions

| Abstraction | Location | Purpose |
| --- | --- | --- |
| `PowerGuesserHub` | `custom_components/powerguesser/hub.py` | Central runtime coordinator: entity tracking, rebuilds, snapshot publishing, Repairs reconciliation; owns the `backfill`, `share` and `share_upload` managers. |
| `SourceModel` / `Snapshot` | `custom_components/powerguesser/engine/model.py` | Immutable model of gross/metered/phase channels derived from Energy prefs, and the computed power snapshot. |
| `BufferDB` / `ChannelSpec` | `custom_components/powerguesser/engine/buffer.py` | SQLite buffer schema, channel lifecycle (gross/metered/phase/session), 90-day retention. Executor-only; asserts it is off the event loop. |
| `BufferWriter` | `custom_components/powerguesser/buffer_writer.py` | In-memory batching adapter that flushes samples to `BufferDB` on the executor. |
| `SettleAligner` / `ReReportDetector` | `custom_components/powerguesser/engine/settle.py` | Temporal alignment of asynchronous gross sources and detection of re-reporting (push-style) entities. |
| `IntervalProfiler` / `ProfileSnapshot` / `gate` | `custom_components/powerguesser/engine/intervals.py` | Per-source sample-interval measurement; gates detection features on the effective interval. |
| `SignatureArtefact` | `custom_components/powerguesser/engine/learning/artefact.py` | Versioned, fingerprinted learned device signature (switched or program). |
| `OnlineDetector` / `DeviceModel` / `ProgramModel` | `custom_components/powerguesser/engine/detect/online.py` | Deterministic box-based online attribution of confirmed devices from grid residual edges. |
| `GridResampler` / `StreamEdges` | `custom_components/powerguesser/engine/detect/stream.py` | Causal epoch-aligned resampling and edge streaming for the online detector. |
| `LearningSupervisor` | `custom_components/powerguesser/learning.py` | Owns learning runs: consent, budget, worker subprocess lifecycle, LLM calls, candidate stores. |
| `LlmClient` | `custom_components/powerguesser/llm_client.py` | OpenAI-compatible HTTP client with capability probe, retries, and secret redaction. |
| `ValidationManager` | `custom_components/powerguesser/validation.py` | Shadow/validation stores and the `run_validation` holdout pipeline. |
| `DeviceRuntime` | `custom_components/powerguesser/devices.py` | Confirmed-device records, online-detector wiring, and per-device sensor state. |
| `ConsentStore` | `custom_components/powerguesser/consent.py` | Persisted, destination-bound LLM consent records. |
| `BackfillManager` | `custom_components/powerguesser/backfill.py` | On-demand history back-fill: eligibility, preview cache, the zero-based import plus live-chain shift (`async_import_and_shift`), the reverse (`async_clear_and_unshift`), the `powerguesser.backfill` Store and the post-write verification reads. Never imports a row the user was not shown. |
| back-fill engine | `custom_components/powerguesser/engine/backfill.py` | HA-free numerics: replay window, coverage rule, UTC hour binning (`HourBin`), zero-based rows and the local-day table. |
| `ShareManager` / `ExportView` | `custom_components/powerguesser/share.py` | Profile bundle build orchestration (name-free job, `bundle` worker stage, retention) and the authenticated download view. |
| bundle builder and schema | `custom_components/powerguesser/engine/export/` | HA-free allow-list builder (`build_bundle`, `canonical`, `pack`) and the frozen schema v1 spec with its validator and JSON Schema (`to_json_schema`, `validate_bundle`). |
| `ShareUploadManager` / `ShareUploadStore` | `custom_components/powerguesser/share_upload.py` | The optional profile upload: its own consent Store bound to endpoint origin, schema version, consent-text version and power-window scope, the random sharing ID, the weekly schedule and status, and the single outbound POST. Consent is re-checked immediately before the POST; any drift pauses uploads until the user consents again. |
| `review_actions` | `custom_components/powerguesser/review_actions.py` | Shared review backend of the panel's commands, including the expect-token stale-candidate guard: confirm / rename / dismiss / merge for candidates and devices with typed errors, plus `evidence_view` (the evidence value and its state). |
| `panel_api` | `custom_components/powerguesser/panel_api.py` | The panel's admin-gated websocket commands (`powerguesser/*`) across every family — `review/*` (list, candidate, confirm, rename, dismiss, merge), `occurrence/*`, `traces`, `compare`, `capture/*` (state, start, stop, cancel, trace, delete, reassign, residual, preview, create), `devices/*` (list, detail, proposal, merge, report), `backfill/*`, `share/*`, `learning/*` (state, start, cancel, history) and `validation/run` — plus panel registration, the single-file static bundle route and the content-hash cache busting. |
| `panel_views` | `custom_components/powerguesser/panel_views.py` | Pure payload shapers for the panel: `evidence_payload`, `candidate_row`, `compare_side`/`compare_diff`, `device_row`/`device_detail`, `report_view`, `capture_view`/`preview_view`, `learning_state_view` and `learning_history_view`. They build new dicts from fixed key lists, so no entity id, channel number or signature id leaks, and every figure is null (never a coerced 0) when it is not a measured value. |
| Panel frontend | `frontend/` (Lit source) → `custom_components/powerguesser/panel/powerguesser-panel.js` (committed bundle) | The panel UI: a Review / Capture / Devices / Share / Training tab strip over `pg-*` Lit elements — power-trace tiles and overlay, the weekday-by-hour heatmap, the median-trace compare view, the residual chart with the armed window selection, the capture preview/Create flow, the devices/validation/drift views, the back-fill card and dialogs, the Share tab (preview, categories, consent, upload) and the Training tab (start, live stage and tokens, cancel, last run, the 20-run history and validation) — with the `--pg-*` theme tokens, the en/de string tables and the display formatters (`format.ts`, pinned by the fixed fixture `tests/fixtures/panel/golden.json`). See [PANEL.md](PANEL.md). |
| `build_evidence` / evidence statistics | `custom_components/powerguesser/engine/learning/evidence.py` | HA-free per-candidate evidence: recent occurrences, rhythm, power/energy profile, heuristic hints and, at `EVIDENCE_VERSION` 2, the `heat` block (7 x 24 wall-clock run counts in the HA time zone, bucketed by `zoneinfo`, `None` without a usable zone — never a UTC fallback). Pure, so the flow, the worker stage and the panel reuse it. |
| `CaptureManager` | `custom_components/powerguesser/capture.py` | Guided-capture Store (`powerguesser.captures`), the seven admin services, read-time preview candidates, capture priors and anchors for reconciliation, and the orphan Repairs issue. The drawn-window flow shares one read-only `_snap_job` between the dry-run preview (`async_preview_window`, which writes nothing) and the commit (`async_capture_window` with the `expect` re-snap guard: a differing authoritative re-snap raises `CaptureResnapped` before the first write). |
| `engine/trace.py` | `custom_components/powerguesser/engine/trace.py` | HA-free trace/residual reads: `minmax_buckets` (min/max pairs in time order, so a one-sample spike survives and an all-missing bucket is a gap), `run_window`, `read_trace`/`read_run` (one occurrence through the learner's residual), `align_stats` (per-sample median/p10/p90 across rise-aligned runs for the compare view) and `read_residual` (the day-chunked min/max residual for the chart, equal to one unchunked read). |
| capture engine | `custom_components/powerguesser/engine/capture/` | HA-free capture snap (window, snap, preview, similar, earlier_runs, replay_check, exclusion, constants/config): retro/live window validation, the residual snap, the preview fit, the similarity/near-twin scoring, the earlier-runs replay, the read-only replay check and the holdout exclusion. |
| Capture surfaces | `custom_components/powerguesser/sensor.py`, `button.py`, `select.py`, `text.py` | Hub capture entities (status enum sensor, Start/Stop buttons, target-kind select, label text) over one `CaptureManager` dispatcher signal. |
| Capture insight & examples | `custom_components/powerguesser/engine/capture/similar.py`, `engine/capture/earlier_runs.py`, `engine/learning/examples.py` | HA-free settle-time similarity/near-twin (`similar`), the bounded earlier-runs replay (`earlier_runs`) and the labelled-example selection/trim block the learning request carries. |

## Directory structure rationale

```text
custom_components/powerguesser/        Home Assistant integration package
├── __init__.py                        Setup/unload, admin services (learn, preview_learning_payload, run_validation, capture_window/start/stop/cancel/list/delete/reassign, backfill_device)
├── config_flow.py                     Config flow, the Configure pointer screen and device subentries
├── panel_api.py                       Panel websocket commands, registration, static bundle route
├── panel/powerguesser-panel.js        The committed review-panel bundle (built from frontend/)
├── hub.py, buffer_writer.py           Runtime coordinator and buffer write path
├── learning.py, validation.py         Supervisors for the worker subprocess pipelines
├── backfill.py                        History back-fill: eligibility, preview cache, hourly import + shift, Store
├── share.py                           Profile bundle: job collector, build wrapper and the authenticated download view
├── share_upload.py                    Optional consent-gated upload of the bundle: consent Store, schedule, status, the one POST
├── capture.py                         Guided capture: captures Store, admin services, previews
├── devices.py, review_store.py        Confirmed devices and candidate review state
├── review_actions.py                  Shared review backend (confirm/rename/dismiss/merge, evidence view)
├── panel_views.py                     Pure panel payload shapers (evidence, compare, devices, report, capture)
├── llm_client.py, consent.py          LLM transport and consent (learning phase only)
├── sensor.py, button.py, select.py, text.py  Entity platforms
├── repairs.py, issues.py              Repairs issue reconciliation
├── bootstrap.py, energy_prefs.py      Recorder history import, Energy dashboard adapter
├── dismissals.py, diagnostics.py      Occurrence-dismissal Store, config-entry diagnostics
├── run_history.py                     The powerguesser.learning_runs Store (ring of the last 20 runs)
└── engine/                            HA-free computation core (worker-loadable)
    ├── buffer.py, reader.py, coverage.py   SQLite storage, reads/resampling, coverage math
    ├── bootstrap.py                        Recorder history conversion and gap reconstruction
    ├── prefs.py, model.py, hierarchy.py    Energy-prefs → SourceModel, device hierarchy
    ├── settle.py, intervals.py             Alignment and sample-interval profiling
    ├── trace.py                            Min/max trace buckets, run alignment stats, residual reads
    ├── compute.py, selfcheck.py, phases.py Snapshot math, plausibility, phase checks
    ├── llm_wire.py                         LLM wire formats and probe strategy (pure)
    ├── worker_entry.py                     Standalone subprocess entrypoint
    ├── detect/                             Online detection (stream, online, joint, program, replay, stats)
    ├── capture/                            Guided capture (window, snap, preview, similar, earlier_runs, replay_check, exclusion, constants)
    ├── backfill.py                         History back-fill: hourly UTC binning, coverage rule, zero-based rows
    ├── export/                             Profile bundle: schema v1 spec, validator and JSON Schema (schema), allow-list builder (bundle)
    ├── learning/                           Learning stages (episodes, digest, examples, prompts, compile, score, split, evidence, tombstones, worker)
    └── validation/                         Holdout validation (link, metrics, classes, drift, report)

tests/                Test suites mirroring the layer split
├── engine/           HA-free engine tests (fast, no HA fixtures)
├── ha/               Home Assistant integration tests
├── fixtures/         Shared sample data
└── scripts/          Test tooling

ci/                   CI and release helper scripts
frontend/             Review panel source (Lit + TypeScript); the built bundle under
                      custom_components/powerguesser/panel/ is what Home Assistant loads
docs/                 User and developer documentation, the published bundle schema
                      (bundle-schema-v1.json) and release notes
scripts/              Developer helper scripts
```
