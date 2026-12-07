// The typed websocket API surface for the panel.
//
// HomeAssistant, PanelInfo and PowerguesserInfo live here (moved out of
// panel.ts, plan 10-03); plan 10-05 adds the review list/detail types and their
// wrappers plus the typed error-code mapping. There is no separate types module.
import { sendValue, type Draft } from "./window-select.ts";

/** Minimal shape of the `hass` members the panel uses. */
export interface HomeAssistant {
  language: string;
  connected: boolean;
  dockedSidebar?: string;
  config: { time_zone: string };
  /** HA's theme state; `darkMode` drives the panel's color-scheme (row 27). */
  themes?: { darkMode?: boolean };
  callWS<T>(msg: Record<string, unknown>): Promise<T>;
}

/** Minimal shape of the `panel` info HA hands a custom panel. */
export interface PanelInfo {
  config?: { bundle_hash?: string | null };
}

/** The `powerguesser/info` answer (D-09). */
export interface PowerguesserInfo {
  api_version: number;
  bundle_hash: string | null;
}

/** Ask the server for its API version and served bundle hash (D-09). */
export function fetchInfo(hass: HomeAssistant): Promise<PowerguesserInfo> {
  return hass.callWS<PowerguesserInfo>({ type: "powerguesser/info" });
}

/** The candidate status codes the server sends (never prose, D-08). */
export type CandidateStatus = "validated" | "preview" | "capture_preview";

/** One review/list (and review/candidate) row, exactly as the server shapes it. */
export interface CandidateRow {
  signature_id: string;
  kind: string;
  origin: string | null;
  name: string | null;
  first_label: string | null;
  status: CandidateStatus;
  share_train: number | null;
  share_val: number | null;
  examples: number | null;
  runs: number | null;
  gate: { n: number; required: number } | null;
  confirmable: boolean;
  aliases_count: number;
  overlaps: { device: string | null } | null;
  similar_dismissed: boolean;
  plug_session_active: boolean;
  expect: string;
  /** The S30 merge outcome of a candidate that came back to Review, or null (D-02). */
  merge_outcome: MergeOutcome | null;
}

/** The `powerguesser/review/list` answer. */
export interface CandidateList {
  candidates: CandidateRow[];
  total: number;
  truncated: boolean;
  orphan_count: number;
  /** Confirmed switched devices for the S26 picker (D-09). */
  merge_targets: MergeTarget[];
  /** How many candidates are hidden by a pending merge (S27). */
  merge_hidden_n: number;
}

/** The backend's rhythm selection (no raw counts, no concentration; D-08). */
export interface EvidenceRhythm {
  runs_per_day: number | null;
  runs_per_week: number | null;
  tod: { from_min: number; to_min: number } | null;
  weekdays: number[];
  gap_median_s: number | null;
}

/** The owner provenance of a dismissed run (D-04): here / other / gone.
 *
 *  ``name`` is set only for ``other`` (another candidate or device). */
export interface DismissedOwner {
  kind: string;
  name: string | null;
  state: "here" | "other" | "gone";
}

/** One dismissed run as the evidence read model sends it (DISM-04). */
export interface DismissedRun {
  id: string;
  start_ms: number | null;
  dur_s: number | null;
  step_w: number | null;
  energy_wh: number | null;
  captured: boolean;
  owner: DismissedOwner;
  dismissed_at: string | null;
}

/** The D-15 below-minimum flag: remaining runs and the minimum needed. */
export interface BelowMin {
  n: number;
  min: number;
}

/** The evidence view of one candidate (D-12); `data` is null unless ready. */
export interface Evidence {
  state: "ready" | "pending" | "failed" | "none";
  data: (Record<string, unknown> & {
    n_runs?: number;
    n_total?: number;
    n_captured?: number;
    occurrences?: unknown[];
    rhythm?: EvidenceRhythm | null;
    rhythm_min_runs?: number;
    // The 7 x 24 wall-clock run counts in the HA zone (D-08..D-10).
    heat?: { tz: string; counts: number[][] } | null;
    // The dismissal read model (DISM-04, D-15, D-22); absent when nothing applies.
    dismissed?: DismissedRun[];
    below_min?: BelowMin | null;
    // True while a stored evidence entry's stamp differs from the Store revision
    // (Plan 07); absent means false.
    recomputing?: boolean;
  }) | null;
}

/** The `powerguesser/review/candidate` answer. */
export interface CandidateDetail {
  candidate: CandidateRow;
  evidence: Evidence;
}

/** A traces target: a candidate signature id or a confirmed device uuid (D-11). */
export type TargetKind = "candidate" | "device";

/** The target of a `powerguesser/traces` request. */
export interface Target {
  kind: TargetKind;
  id: string;
}

/** One run's power trace (D-11).
 *
 *  ``k`` 1 means raw samples (``w`` holds one value per grid step); ``k`` > 1
 *  means two values per bucket in time order (min then max, or max then min when
 *  the minimum came first). ``w`` entries are ``null`` for an all-missing bucket. */
export interface Trace {
  start_ms: number;
  step_ms: number;
  k: number;
  w: (number | null)[];
  gaps: number;
  min_w: number | null;
  max_w: number | null;
}

/** One run in a `powerguesser/traces` answer; ``aged`` and ``error`` carry no trace. */
export interface RunTrace {
  start_ms: number;
  state: "ok" | "error" | "aged";
  dur_s: number | null;
  trace: Trace | null;
}

/** The `powerguesser/traces` answer: the evidence state and the requested runs. */
export interface TracesAnswer {
  state: string;
  traces: RunTrace[];
}

/** The median/p10/p90 series of one compare side (D-13).
 *
 *  ``median`` is per aligned sample from the switch-on step; ``p10``/``p90`` are
 *  null below three runs, and every entry is null wherever the median is. */
export interface CompareTrace {
  step_ms: number;
  k: number;
  n: number;
  median: (number | null)[];
  p10: (number | null)[] | null;
  p90: (number | null)[] | null;
}

/** One side of a comparison (D-12).
 *
 *  ``type`` is the artefact kind (switched/program); ``state`` is the evidence
 *  state. Every figure is null unless ``state`` is ``ready`` (never 0). */
export interface CompareSide {
  kind: TargetKind;
  id: string;
  name: string | null;
  type: "switched" | "program";
  state: string;
  n_runs: number | null;
  step_w: number | null;
  dur_s: number | null;
  wh_per_run: number | null;
  wh_per_day: number | null;
  runs_per_day: number | null;
  gap_s: number | null;
  tod: { from_min: number; to_min: number } | null;
  weekdays: number[];
  trace: CompareTrace | null;
}

/** The difference ``b - a`` for the six compare figures (D-12); null is missing. */
export interface CompareDiff {
  step_w: number | null;
  dur_s: number | null;
  wh_per_run: number | null;
  wh_per_day: number | null;
  runs_per_day: number | null;
  gap_s: number | null;
}

/** The `powerguesser/compare` answer (D-12, D-13). */
export interface CompareAnswer {
  a: CompareSide;
  b: CompareSide;
  diff: CompareDiff;
  step_comparable: boolean;
}

/** The panel-level comparison state (an answer, or stubs while loading). */
export interface CompareView {
  a: CompareSide;
  b: CompareSide;
  diff: CompareDiff | null;
  stepComparable: boolean;
  loading: boolean;
  error: string | null;
}

/** Compare two candidates or devices side by side (D-12). */
export function compareTargets(
  hass: HomeAssistant,
  a: Target,
  b: Target,
): Promise<CompareAnswer> {
  return hass.callWS<CompareAnswer>({
    type: "powerguesser/compare",
    a,
    b,
  });
}

/** One confirmed device's row (PANEL-05, D-15).
 *
 *  ``via``/``error_pct`` exist only while ``unvalidated`` is false; ``split_pct``
 *  (the learning-split consistency figure) exists only while it is true, so a
 *  figure can never be read as measured accuracy when no validation passed. */
export interface DeviceRow {
  uuid: string;
  name: string | null;
  kind: string;
  unvalidated: boolean;
  via: "plug_session" | "class_holdout" | null;
  error_pct: number | null;
  split_pct: number | null;
  drift: boolean;
  /** True while a pending proposal exists (the S16 update chip, D-01). */
  update_available: boolean;
  /** True while a pending-merge marker exists and no merge proposal is pending
   *  (the S27 Merge pending chip). */
  merge_pending: boolean;
}

/** The `powerguesser/devices/list` answer. */
export interface DeviceList {
  devices: DeviceRow[];
  total: number;
}

/** Fetch the confirmed-device list (PANEL-05, D-15, owner Q5). */
export function listDevices(hass: HomeAssistant): Promise<DeviceList> {
  return hass.callWS<DeviceList>({ type: "powerguesser/devices/list" });
}

/** A device's validation figures (D-15): only the keys its basis supplies.
 *
 *  A plug-session device carries only its session window; a class-holdout device
 *  only its class, peers and the holdout metrics; an unvalidated device none of
 *  them (all null). */
export interface DeviceValidation {
  class: string | null;
  peers: number | null;
  session_from_ms: number | null;
  session_to_ms: number | null;
  nde: number | null;
  mae_w: number | null;
  baseline_nde: number | null;
  n_events: number | null;
  holdout_start_ms: number | null;
  holdout_end_ms: number | null;
  train_cutoff_ms: number | null;
  /** How many dismissed runs are excluded from learning on the device (DISM-06). */
  excluded_n: number;
}

/** A device's drift state (D-16). ``evidence`` reads ``insufficient`` before any
 *  evaluation, so the panel can never read "no drift" when it could not judge. */
export interface DeviceDrift {
  detected: boolean;
  reason: string | null;
  since_ms: number | null;
  evidence: "insufficient" | "sufficient";
}

/** The `powerguesser/devices/detail` answer. */
export interface DeviceDetail {
  device: DeviceRow;
  validation: DeviceValidation;
  drift: DeviceDrift;
  evidence: Evidence;
  /** The pending proposal, or null (PROP-01, D-02). */
  proposal: DeviceProposal | null;
  /** The active parameter version number (the S25/S29 guard token), or null. */
  active_v: number | null;
  /** The pending-merge marker, or null (D-07, S27). */
  pending_merge: PendingMerge | null;
  /** The undoable or blocked merge, or null (D-15, S29). */
  merge_undo: MergeUndo | null;
  /** Eligible visible switched candidates for the S25 dialog (D-09). */
  merge_candidates: MergeCandidate[];
}

/** One pending device proposal (PROP-01, D-02).
 *
 *  Source-agnostic: ``source`` is ``"learning"`` | ``"capture"`` | ``"merge"``
 *  or any other backend code (the card names an unknown code). ``proposed_at``
 *  is the ``expect`` token. Per D-25 ``active_S``/``proposed_S`` are the whole
 *  score delta; a NaN score reads null. ``merged_names``/``n_added_runs`` are the
 *  Phase 14 merge fields (null here). */
export interface DeviceProposal {
  source: string;
  proposed_at: string;
  proposed_at_ms: number | null;
  trained_at_ms: number | null;
  active_S: number | null;
  proposed_S: number | null;
  basis: string | null;
  capture_ids_n: number;
  /** Phase 14 merge preview figures (D-11): null for a non-merge source. */
  added_first_ms: number | null;
  added_last_ms: number | null;
  n_already_counted: number | null;
  kept_x: number | null;
  kept_y: number | null;
  fit_cutoff_ms: number | null;
  holdout_days: number | null;
  plug_link_at_risk: boolean | null;
  multimodal: boolean | null;
  /** The merged candidate names (marker order) and the refit union count (D-11). */
  merged_names: string[] | null;
  n_added_runs: number | null;
}

// The merge read-model interfaces below are the client half of the Plan 14-05
// contract: their field names are parsed by tests/ha/test_merge_read_models.py,
// so a rename on either side fails that cross-side parity test.

/** One eligible candidate in the S25 "Add a candidate…" list (D-09).
 *
 *  ``share_train`` carries the same name and meaning as ``CandidateRow.share_train``
 *  so pg-merge-dialog reads one field for candidate rows and merge candidates. */
export interface MergeCandidate {
  signature_id: string;
  expect: string;
  name: string | null;
  share_train: number | null;
}

/** One confirmed switched device in the S26 "Merge into device…" picker (D-09).
 *
 *  ``expect_v`` is the device's active-version guard token. */
export interface MergeTarget {
  uuid: string;
  name: string | null;
  unvalidated: boolean;
  via: "plug_session" | "class_holdout" | null;
  merge_pending: boolean;
  expect_v: number;
}

/** The S30 merge outcome of a candidate that came back to Review (D-02). */
export interface MergeOutcome {
  reason: string;
  at_ms: number | null;
  current_S: number | null;
  new_S: number | null;
  target_name: string | null;
}

/** The S27 pending-merge marker of a device (D-07): the candidate names in the
 *  request order and when the merge was requested. */
export interface PendingMerge {
  names: string[];
  requested_at_ms: number | null;
}

/** The S29 undoable merge of a device (D-15): the merged names and the guard. */
export interface MergeUndo {
  state: "available" | "blocked_newer";
  merged_names: string[];
  accepted_at_ms: number | null;
  expect_v: number | null;
}

/** Fetch one confirmed device's detail (PANEL-05; D-15, D-16). */
export function getDevice(
  hass: HomeAssistant,
  uuid: string,
): Promise<DeviceDetail> {
  return hass.callWS<DeviceDetail>({
    type: "powerguesser/devices/detail",
    uuid,
  });
}

/** Accept the pending device proposal (PROP-01, D-03). ``expect`` is the
 *  proposal's ``proposed_at``; a stale one answers ``conflict`` and nothing is
 *  applied. */
export function acceptProposal(
  hass: HomeAssistant,
  uuid: string,
  expect: string,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/devices/proposal/accept",
    uuid,
    expect,
  });
}

/** Discard the pending device proposal (PROP-01, D-03). Same guard as accept;
 *  a discard keeps every version, entity id and energy total. */
export function discardProposal(
  hass: HomeAssistant,
  uuid: string,
  expect: string,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/devices/proposal/discard",
    uuid,
    expect,
  });
}

/** Start a merge into a confirmed device (MRG-04, D-09).
 *
 *  ``expectV`` guards the device's active version; every source carries its own
 *  token. The server refits in the background and proposes the result. */
export function startMerge(
  hass: HomeAssistant,
  uuid: string,
  expectV: number,
  sources: readonly MergeSource[],
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/devices/merge/start",
    uuid,
    expect_v: expectV,
    sources: sources.map((source) => ({
      signature_id: source.signature_id,
      expect: source.expect,
    })),
  });
}

/** Undo an accepted merge (MRG-07, D-15). ``expectV`` guards the active version;
 *  the pre-merge version is restored and the candidates return to Review. */
export function undoMerge(
  hass: HomeAssistant,
  uuid: string,
  expectV: number,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/devices/merge/undo",
    uuid,
    expect_v: expectV,
  });
}

/** One report class row (D-17): no peer entity ids are ever sent. */
export interface ReportClass {
  class: string;
  peers: number | null;
  passing: number | null;
  median_error_pct: number | null;
  max_error_pct: number | null;
  passes: boolean;
}

/** One report plug-session row (D-17); the name resolves from the device uuid. */
export interface ReportSession {
  name: string | null;
  window_start_ms: number | null;
  window_end_ms: number | null;
  error_pct: number | null;
  passes: boolean;
  reason: string | null;
}

/** The `powerguesser/devices/report` answer (PANEL-05, D-17).
 *
 *  Four states distinguished by words; no plug entity id, channel number or
 *  signature id is ever carried (T-11-10). */
export interface ReportView {
  state: "none" | "refused" | "not_passed" | "passed";
  generated_ms: number | null;
  reason: string | null;
  thresholds: Record<string, number | null> | null;
  measured: number | null;
  passed: number | null;
  classes: ReportClass[];
  classes_passed: number | null;
  sessions: ReportSession[];
  sessions_passed: number | null;
  holdout: { start_ms: number; end_ms: number } | null;
  train_cutoff_ms: number | null;
  /** Total dismissed runs excluded from learning across devices (DISM-06). */
  excluded_total: number;
}

/** Fetch the latest run_validation report (PANEL-05, D-17). */
export function getReport(hass: HomeAssistant): Promise<ReportView> {
  return hass.callWS<ReportView>({ type: "powerguesser/devices/report" });
}

/** Fetch the traces of the given occurrence starts, newest first (D-11). */
export function loadTraces(
  hass: HomeAssistant,
  target: Target,
  starts: readonly number[],
): Promise<TracesAnswer> {
  return hass.callWS<TracesAnswer>({
    type: "powerguesser/traces",
    target,
    starts: [...starts],
  });
}

/** The backend's typed error codes the panel can act on (D-08, D-10). */
export type ErrorCode =
  | "conflict"
  | "name_invalid"
  | "preview_needs_runs"
  | "invalid_request"
  | "not_loaded"
  | "unauthorized"
  | "plug_confirm_required"
  | "unknown";

const KNOWN_CODES: readonly string[] = [
  "conflict",
  "name_invalid",
  "preview_needs_runs",
  "invalid_request",
  "not_loaded",
  "unauthorized",
  "plug_confirm_required",
];

/** Fetch the candidate list (D-08). */
export function listCandidates(hass: HomeAssistant): Promise<CandidateList> {
  return hass.callWS<CandidateList>({ type: "powerguesser/review/list" });
}

/** Fetch one candidate's row and evidence (D-08, D-12). */
export function getCandidate(
  hass: HomeAssistant,
  signatureId: string,
): Promise<CandidateDetail> {
  return hass.callWS<CandidateDetail>({
    type: "powerguesser/review/candidate",
    signature_id: signatureId,
  });
}

/** Confirm a candidate as a device (D-14). `override` is the panel's Confirm anyway. */
export function confirmCandidate(
  hass: HomeAssistant,
  row: CandidateRow,
  name: string,
  override: boolean,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/review/confirm",
    signature_id: row.signature_id,
    expect: row.expect,
    name,
    override,
  });
}

/** Rename a candidate (D-14). The name is sent exactly as typed; the server judges it. */
export function renameCandidate(
  hass: HomeAssistant,
  row: CandidateRow,
  name: string,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/review/rename",
    signature_id: row.signature_id,
    expect: row.expect,
    name,
  });
}

/** One merge source: a candidate's signature id and its token (both from review/list). */
export interface MergeSource {
  signature_id: string;
  expect: string;
}

/** Dismiss a candidate (D-14). `expect` is the row's token; a stale one answers `conflict`. */
export function dismissCandidate(
  hass: HomeAssistant,
  row: CandidateRow,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/review/dismiss",
    signature_id: row.signature_id,
    expect: row.expect,
  });
}

/** The `powerguesser/occurrence/dismiss` answer (DISM-01): the new tombstone id
 *  and the below-minimum flag of the re-read. */
export interface DismissAnswer {
  id: string;
  below_min: BelowMin | null;
}

/** Dismiss one run of a candidate or a confirmed device (DISM-01, DISM-05).
 *
 *  The run is addressed by ``(target_kind, target_id, start_ms)``. A plug-labelled
 *  run needs ``confirmPlugRun`` true, else the server answers
 *  ``plug_confirm_required`` (DISM-05, D-22); a run no longer stored answers
 *  ``conflict``. Returns the tombstone id and the below-minimum flag (D-15). */
export function dismissOccurrence(
  hass: HomeAssistant,
  target: Target,
  startMs: number,
  confirmPlugRun: boolean,
): Promise<DismissAnswer> {
  return hass.callWS<DismissAnswer>({
    type: "powerguesser/occurrence/dismiss",
    target_kind: target.kind,
    target_id: target.id,
    start_ms: startMs,
    confirm_plug_run: confirmPlugRun,
  });
}

/** Restore a dismissed run by its tombstone id (DISM-04). An unknown id answers
 *  ``conflict``. The wire field is ``tombstone_id`` (``id`` is the protocol's own
 *  message id; Plan 04 renamed it). */
export function restoreOccurrence(
  hass: HomeAssistant,
  tombstoneId: string,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/occurrence/restore",
    tombstone_id: tombstoneId,
  });
}

/** Merge candidates into a candidate target (D-14). The target and every source carry
 *  their expect tokens; the server re-resolves both and refuses the whole merge on a miss. */
export function mergeCandidates(
  hass: HomeAssistant,
  target: CandidateRow,
  sources: readonly MergeSource[],
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/review/merge",
    signature_id: target.signature_id,
    expect: target.expect,
    sources: sources.map((source) => ({
      signature_id: source.signature_id,
      expect: source.expect,
    })),
  });
}

/** The server's error code string, or `"unknown"` when there is none.
 *
 *  `hass.callWS` rejects with either an `Error` carrying `.code` or the raw
 *  `{code, message}` object, so both shapes are read. */
export function rawCode(err: unknown): string {
  if (err && typeof err === "object") {
    const direct = (err as { code?: unknown }).code;
    if (typeof direct === "string" && direct) {
      return direct;
    }
    const nested = (err as { error?: { code?: unknown } }).error;
    if (nested && typeof nested.code === "string" && nested.code) {
      return nested.code;
    }
  }
  return "unknown";
}

/** Map a backend error to its known code, or `"unknown"` for anything else. */
export function errorCode(err: unknown): ErrorCode {
  const code = rawCode(err);
  return KNOWN_CODES.includes(code) ? (code as ErrorCode) : "unknown";
}

// --- Capture tab (PANEL-04; D-03, D-14) -------------------------------------

/** The kinds of capture target the S6 select sends (owner Q6). */
export type CaptureTargetKind = "new_device" | "candidate" | "device";

/** One capture target option: a candidate id or a device uuid, name or null. */
export interface CaptureTargetOption {
  id: string;
  name: string | null;
}

/** The S6 option set: visible candidates then confirmed devices. */
export interface CaptureTargets {
  candidates: CaptureTargetOption[];
  devices: CaptureTargetOption[];
}

/** The server's one open capture (S7). */
export interface CaptureOpen {
  capture_id: string;
  state: string;
  started_ms: number | null;
  target: { kind: string; id: string; name: string | null } | null;
}

/** One similar row of the S8 result (no score, D-11). */
export interface CaptureSimilar {
  kind: string;
  name: string | null;
  step_w: number | null;
  dur_s: number | null;
}

/** The newest terminal capture's view (S8, D-03, owner Q3). */
export interface CaptureView {
  capture_id: string | null;
  mode: string | null;
  state: string | null;
  reason_code: string | null;
  verdict: string | null;
  flags: string[];
  rise_ms: number | null;
  fall_ms: number | null;
  step_w: number | null;
  dur_s: number | null;
  energy_wh: number | null;
  window_start_ms: number | null;
  window_end_ms: number | null;
  target: { kind: string; id: string; name: string | null } | null;
  target_state: string | null;
  attached_as: string | null;
  similar: CaptureSimilar[];
  near_twin: boolean;
  twin: { kind: string; name: string | null } | null;
  earlier: { n: number | null; days: number | null } | null;
}

/** The `powerguesser/capture/state` answer (S6/S7). */
export interface CaptureStateAnswer {
  open: CaptureOpen | null;
  latest: CaptureView | null;
  max_open_min: number;
  targets: CaptureTargets;
}

/** The typed refusal a capture command can answer (T-11-19). */
export interface CaptureRefusal {
  code: string;
  details: Record<string, number>;
}

/** A capture command's answer: ok with its own fields, or a typed refusal. */
export type CaptureResult =
  | { ok: true; capture_id?: string; state?: string; deleted?: boolean }
  | { ok: false; refused: CaptureRefusal };

/** Read the Capture tab's server-mirrored state (PANEL-04). */
export function captureState(hass: HomeAssistant): Promise<CaptureStateAnswer> {
  return hass.callWS<CaptureStateAnswer>({
    type: "powerguesser/capture/state",
  });
}

/** Start a live capture (owner Q6): the label is the target id, never a name. */
export function startCapture(
  hass: HomeAssistant,
  targetType: CaptureTargetKind,
  target: string,
): Promise<CaptureResult> {
  return hass.callWS<CaptureResult>({
    type: "powerguesser/capture/start",
    target_type: targetType,
    target,
  });
}

/** Stop the open live capture (owner Q2). */
export function stopCapture(
  hass: HomeAssistant,
  captureId?: string,
): Promise<CaptureResult> {
  const msg: Record<string, unknown> = { type: "powerguesser/capture/stop" };
  if (captureId !== undefined) {
    msg.capture_id = captureId;
  }
  return hass.callWS<CaptureResult>(msg);
}

/** Cancel the open live capture (owner Q2); idempotent. */
export function cancelCapture(
  hass: HomeAssistant,
  captureId?: string,
): Promise<CaptureResult> {
  const msg: Record<string, unknown> = { type: "powerguesser/capture/cancel" };
  if (captureId !== undefined) {
    msg.capture_id = captureId;
  }
  return hass.callWS<CaptureResult>(msg);
}

/** The capture/trace answer: a settled pair's trace, or the state why not (S8). */
export type CaptureTraceAnswer =
  | { ok: true; state: "ok" | "aged" | "none" | "error"; trace: Trace | null }
  | { ok: false; refused: CaptureRefusal };

/** Read a settled capture's trace over its run plus 300 s each side (S8). */
export function captureTrace(
  hass: HomeAssistant,
  captureId: string,
): Promise<CaptureTraceAnswer> {
  return hass.callWS<CaptureTraceAnswer>({
    type: "powerguesser/capture/trace",
    capture_id: captureId,
  });
}

/** Delete a capture record (S11, CAP-05); idempotent on an unknown id. */
export function deleteCapture(
  hass: HomeAssistant,
  captureId: string,
): Promise<CaptureResult> {
  return hass.callWS<CaptureResult>({
    type: "powerguesser/capture/delete",
    capture_id: captureId,
  });
}

/** Re-target a capture (S11, CAP-05). The label is the target text, never a name. */
export function reassignCapture(
  hass: HomeAssistant,
  captureId: string,
  targetType: CaptureTargetKind,
  target: string,
): Promise<CaptureResult> {
  return hass.callWS<CaptureResult>({
    type: "powerguesser/capture/reassign",
    capture_id: captureId,
    target_type: targetType,
    target,
  });
}

// --- Residual chart (S9; D-07) ----------------------------------------------

/** The `powerguesser/capture/residual` answer (S9).
 *
 *  ``state`` is ``error`` when the buffer could not be read (locked/corrupt):
 *  the panel shows the chart's error state with its retry, never the empty
 *  state. Otherwise ``trace`` is the unexplained power over
 *  ``[start_ms, end_ms)`` as min/max buckets (the same shape as a traces
 *  Trace); ``buffer_start_ms`` / ``newest_ms`` are the buffer's gross bounds
 *  (null for an empty buffer) and ``loaded_at_ms`` is the server's now for the
 *  ``chart.loaded_at`` footer. */
export interface ResidualAnswer {
  state: "ok" | "error";
  start_ms: number;
  end_ms: number;
  grid_s: number;
  trace: Trace | null;
  buffer_start_ms: number | null;
  newest_ms: number | null;
  loaded_at_ms: number;
}

/** Read the residual chart's window (S9). Without `end_ms` the newest page ends
 *  at the server's now and the server flushes the writer first (D-07). */
export function captureResidual(
  hass: HomeAssistant,
  rangeS: number,
  endMs?: number,
): Promise<ResidualAnswer> {
  const msg: Record<string, unknown> = {
    type: "powerguesser/capture/residual",
    range_s: rangeS,
  };
  if (endMs !== undefined) {
    msg.end_ms = endMs;
  }
  return hass.callWS<ResidualAnswer>(msg);
}

// --- Capture preview / create (S8 preview; D-01, D-02) ----------------------

/** The read-only preview of a drawn window (S8 preview, D-01).
 *
 *  Nothing is saved: the snapped verdict, flags, the five figures, the
 *  interpreted window, the preview trace (null for verdict none), up to three
 *  similar rows without a score, and the near-twin flag with its twin. */
export interface PreviewView {
  verdict: string | null;
  flags: string[];
  reason_code: string | null;
  rise_ms: number | null;
  fall_ms: number | null;
  step_w: number | null;
  dur_s: number | null;
  energy_wh: number | null;
  window_start_ms: number | null;
  window_end_ms: number | null;
  trace: Trace | null;
  similar: CaptureSimilar[];
  near_twin: boolean;
  twin: { kind: string; name: string | null } | null;
}

/** A preview answer: the preview, or a typed refusal, or a conflict error. */
export type PreviewAnswer =
  | { ok: true; preview: PreviewView }
  | { ok: false; refused: CaptureRefusal };

/** A create answer: the stored capture, or a typed refusal — and for a re-snap
 *  refusal the fresh preview to accept (D-02). */
export type CreateAnswer =
  | { ok: true; capture: CaptureView }
  | { ok: false; refused: CaptureRefusal; preview?: PreviewView };

/** Dry-run a drawn window without writing anything (S8 preview, D-01). The edges
 *  travel through `sendValue` (an aware ISO for a drag/handle, the naive text for
 *  a typed edge, F9), the target text as typed. */
export function previewCapture(
  hass: HomeAssistant,
  draft: Draft,
  targetType: CaptureTargetKind,
  target: string,
): Promise<PreviewAnswer> {
  return hass.callWS<PreviewAnswer>({
    type: "powerguesser/capture/preview",
    start: sendValue(draft.start),
    end: sendValue(draft.end),
    target_type: targetType,
    target,
  });
}

/** Commit the previewed window (S8 Create, D-02). Carries the previewed rise and
 *  fall ms so the server refuses a differing authoritative re-snap with `resnap`. */
export function createCapture(
  hass: HomeAssistant,
  draft: Draft,
  targetType: CaptureTargetKind,
  target: string,
  expect: { rise_ms: number | null; fall_ms: number | null },
): Promise<CreateAnswer> {
  return hass.callWS<CreateAnswer>({
    type: "powerguesser/capture/create",
    start: sendValue(draft.start),
    end: sendValue(draft.end),
    target_type: targetType,
    target,
    expect_rise_ms: expect.rise_ms,
    expect_fall_ms: expect.fall_ms,
  });
}
