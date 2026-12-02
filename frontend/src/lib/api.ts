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
}

/** The `powerguesser/review/list` answer. */
export interface CandidateList {
  candidates: CandidateRow[];
  total: number;
  truncated: boolean;
  orphan_count: number;
}

/** The backend's rhythm selection (no raw counts, no concentration; D-08). */
export interface EvidenceRhythm {
  runs_per_day: number | null;
  runs_per_week: number | null;
  tod: { from_min: number; to_min: number } | null;
  weekdays: number[];
  gap_median_s: number | null;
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
  | "unknown";

const KNOWN_CODES: readonly string[] = [
  "conflict",
  "name_invalid",
  "preview_needs_runs",
  "invalid_request",
  "not_loaded",
  "unauthorized",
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
