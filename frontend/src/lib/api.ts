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
  /** Authenticated fetch of a same-origin path (HA frontend src/types.ts). The
   *  panel never builds a token or a query string itself (D-09, T-16-10). */
  fetchWithAuth(path: string, init?: Record<string, unknown>): Promise<Response>;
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

/** The read-time resemblance hint of a Review row (D-07; MRG-08; S63).
 *
 *  ``device`` is the displayed device name, or null when the name is a
 *  placeholder (the panel then shows the `_unknown` strings). ``this`` is the
 *  candidate's own step/duration, ``other`` the device's; a null figure prints
 *  `common.na`. At most one device, never a score, a distance or a percentage. */
export interface CandidateResembles {
  uuid: string;
  device: string | null;
  this: { step_w: number | null; dur_s: number | null };
  other: { step_w: number | null; dur_s: number | null };
}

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
  /** The device this candidate overlaps with, or null (D-07).
   *
   *  ``uuid`` is the identity the panel compares by, never the name; an old
   *  backend omits it, and an ``overlaps`` with a null uuid never combines
   *  with the resemblance hint. */
  overlaps: { device: string | null; uuid?: string | null } | null;
  /** The read-time resemblance hint, or null (D-07; MRG-08). An old backend
   *  omits the field entirely; a present object means "show it" — the panel
   *  never recomputes the distance, the threshold or eligibility (S63). */
  resembles?: CandidateResembles | null;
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
  /** The device's back-fill block (D-11), read as `detail.backfill ?? {...}` so a
   *  backend without the block renders no card. */
  backfill?: DeviceBackfill;
  /** Every stored parameter version, newest first (S79, D-17, D-22); read with
   *  `?? []` so an older backend renders no Versions card. */
  versions?: DeviceVersion[];
  /** The token of the device's current name (D-27), or null; read with `?? null`. */
  name_expect?: string | null;
}

/** One stored parameter version of a device (S79, D-17, D-22).
 *
 *  Exactly six scalars per row: `source` is one of the closed set `confirm`,
 *  `proposal`, `capture`, `merge`, `learning` (anything else `other`); `merge` is
 *  null for a non-merge version and `{ rolled_back }` for a merge version;
 *  `undoes_merge` is true while some un-rolled merge version sits above this one. */
export interface DeviceVersion {
  v: number;
  source: string;
  accepted_at_ms: number | null;
  active: boolean;
  merge: { rolled_back: boolean } | null;
  undoes_merge: boolean;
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

/** Roll a device back to an earlier stored version (SET-08, D-02, D-17).
 *
 *  ``targetV`` is the version to restore, ``expectV`` the active version read
 *  from `devices/detail` (the stale guard). The chosen version becomes active,
 *  later versions stay stored, and the entity ids, unique ids and energy total
 *  are unchanged; every unselectable version answers `conflict`. */
export function rollbackDevice(
  hass: HomeAssistant,
  uuid: string,
  targetV: number,
  expectV: number,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/devices/rollback",
    uuid,
    target_v: targetV,
    expect_v: expectV,
  });
}

/** Rename a confirmed device (SET-09, D-18, D-27). The name is sent exactly as
 *  typed; `expect` is the detail's `name_expect` (the stale guard), so a rename
 *  from a tab that read the device before another rename answers `conflict`. */
export function renameDevice(
  hass: HomeAssistant,
  uuid: string,
  name: string,
  expect: string,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/devices/rename",
    uuid,
    name,
    expect,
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

// --- History back-fill (Phase 15; BKF-01..05) -------------------------------

/** One running, failed or cancelled back-fill preview job (Phase 15; BKF-01). */
export interface BackfillJob {
  uuid: string;
  state: "running" | "failed" | "cancelled";
  day: number | null;
  days: number | null;
  started_at_ms: number;
  error: string | null;
}

/** One day of the preview's per-day table (D-10). */
export interface BackfillDay {
  date: string;
  kwh: number | null;
  coverage_pct: number;
  skipped_hours: number;
  gap: boolean;
}

/** The plug-already-meters-this warning of a preview (D-15, decision 7). */
export interface BackfillPlugWarning {
  plugs: string[];
  parent: boolean;
}

/** A cached dry-run preview from the same code path as the write (D-09, D-10). */
export interface BackfillPreview {
  expect: string;
  range_start_ms: number;
  range_end_ms: number;
  total_kwh: number;
  row_count: number;
  days_covered: number;
  skipped_hours: number;
  coverage_min_pct: number;
  unvalidated: boolean;
  plug_warning: BackfillPlugWarning | null;
  replaces_existing: boolean;
  created_at_ms: number;
  days: BackfillDay[];
}

/** The stored back-fill record of one device (D-11, D-19). */
export interface BackfillRecord {
  status: "written" | "writing";
  range_start_ms: number;
  range_end_ms: number;
  total_kwh: number;
  row_count: number;
  written_at: string;
  written_at_ms: number;
  stale: boolean;
  entity_missing: boolean;
}

/** The `powerguesser/backfill/state` answer (D-08, D-11). */
export interface BackfillState {
  uuid: string;
  job: BackfillJob | null;
  preview: BackfillPreview | null;
  record: BackfillRecord | null;
}

/** A device's back-fill block: its record (or null) and whether a job runs (D-11). */
export interface DeviceBackfill {
  record: BackfillRecord | null;
  running: boolean;
}

/** The typed refusal a back-fill command can answer (T-15-16). */
export interface BackfillRefusal {
  code: string;
  details: Record<string, number>;
}

/** A back-fill command's answer: ok with its own fields, or a typed refusal. */
export type BackfillResult<T> =
  | ({ ok: true } & T)
  | { ok: false; refused: BackfillRefusal };

/** Read the back-fill state of one device (D-08, D-11). */
export function getBackfillState(
  hass: HomeAssistant,
  uuid: string,
): Promise<BackfillState> {
  return hass.callWS<BackfillState>({
    type: "powerguesser/backfill/state",
    uuid,
  });
}

/** Start a dry-run preview job (D-08); the answer carries the running job. */
export function startBackfillPreview(
  hass: HomeAssistant,
  uuid: string,
): Promise<BackfillResult<{ job: BackfillJob }>> {
  return hass.callWS<BackfillResult<{ job: BackfillJob }>>({
    type: "powerguesser/backfill/preview",
    uuid,
  });
}

/** Write the cached preview (D-09, D-17). ``expect`` is the preview token. */
export function writeBackfill(
  hass: HomeAssistant,
  uuid: string,
  expect: string,
  acknowledgeEstimate: boolean,
): Promise<BackfillResult<{ record: BackfillRecord }>> {
  return hass.callWS<BackfillResult<{ record: BackfillRecord }>>({
    type: "powerguesser/backfill/write",
    uuid,
    expect,
    acknowledge_estimate: acknowledgeEstimate,
  });
}

/** Remove the recorded back-fill (D-11). Its command is registered by Plan 15-02. */
export function removeBackfill(
  hass: HomeAssistant,
  uuid: string,
  writtenAt: string,
): Promise<BackfillResult<Record<string, never>>> {
  return hass.callWS<BackfillResult<Record<string, never>>>({
    type: "powerguesser/backfill/remove",
    uuid,
    expect: writtenAt,
  });
}

/** Cancel the running preview job (D-08). Its command is registered by Plan 15-03. */
export function cancelBackfill(
  hass: HomeAssistant,
  uuid: string,
): Promise<BackfillResult<{ cancelled: boolean }>> {
  return hass.callWS<BackfillResult<{ cancelled: boolean }>>({
    type: "powerguesser/backfill/cancel",
    uuid,
  });
}

// --- Profile share (Phase 16; SHARE-01, SHARE-04; D-09, D-15, D-17) ----------

/** The 15 category codes of engine/learning/prompts.py, in the same order
 *  (test/api.test.ts reads the Python tuple and fails on drift). */
export const SHARE_CATEGORIES = [
  "oven",
  "hob",
  "kettle",
  "dryer",
  "water_heater",
  "dishwasher",
  "washer",
  "ev_charger",
  "heat_pump",
  "aircon",
  "heater",
  "other_resistive",
  "other_motor",
  "other",
  "unknown",
] as const;

/** One device or candidate row of the Categories card, in server order (D-12).
 *  ``category`` is a code the panel maps to a string; it may be outside the 15. */
export interface ShareRow {
  kind: "device" | "candidate";
  id: string;
  name: string | null;
  category: string;
  category_source: "llm" | "user";
  n_runs: number | null;
  expect: string;
}

/** One section of a built file: its size before compression and its counts. */
export interface ShareSection {
  id: string;
  bytes: number | null;
  counts: { devices?: number; candidates?: number; n?: number };
}

/** The last built file: its SHA-256 (the build id), compressed size, sections. */
export interface ShareBuild {
  build_id: string;
  total_bytes: number | null;
  sections: ShareSection[];
}

/** A running or failed build job. ``code`` is always sent: null while running. */
export interface ShareJob {
  state: "running" | "failed";
  code: string | null;
}

/** The upload consent the server holds (Phase 17, D-07, D-11). ``id8`` is the
 *  first 8 characters of the sharing ID: the full ID never reaches the panel.
 *  ``scope_window`` is the scope the user consented to, not the current power
 *  window setting (that is ``ShareState.consent.window``). */
export interface ShareUploadConsent {
  given_at_ms: number;
  id8: string;
  scope_window: boolean;
  schedule: boolean;
}

/** The last upload attempt and what comes next (Phase 17, D-11, D-20). Times are
 *  epoch milliseconds, ``last_ok_sha8`` the first 8 characters of the last
 *  accepted file's SHA-256. ``last_outcome`` is a closed code (``ok``,
 *  ``skipped_unchanged``, ``failed``, ``deferred``) the panel maps to a sentence;
 *  anything else reads as unknown. */
export interface ShareUploadStatus {
  last_attempt_ms: number | null;
  last_outcome: string | null;
  last_code: string | null;
  last_ok_bytes: number | null;
  last_ok_sha8: string | null;
  failures: number;
  next_at_ms: number | null;
}

/** The ``upload`` object of ``share/state`` (Phase 17, UI-SPEC "Data the panel
 *  needs"). ``endpoint_host`` is null when the endpoint override is invalid;
 *  ``renewal`` lists the codes that differ from the consented ones (non-empty is
 *  the renewal state); ``job`` is set while an upload runs. */
export interface ShareUpload {
  endpoint_host: string | null;
  schema_version: number;
  consent: ShareUploadConsent | null;
  renewal: string[];
  status: ShareUploadStatus | null;
  preview_uploaded: boolean;
  job: { state: "running" } | null;
}

/** The `powerguesser/share/state` read model (D-15, D-17). */
export interface ShareState {
  empty: boolean;
  consent: { window: boolean };
  limit_bytes: number | null;
  rows: ShareRow[];
  build: ShareBuild | null;
  job: ShareJob | null;
  stale: string | null;
  upload: ShareUpload;
}

/** The typed refusal a share command can answer (closed code set, empty details). */
export interface ShareRefusal {
  code: string;
  details: Record<string, number>;
}

/** A share command's answer: ok with its own fields, or a typed refusal. */
export type ShareResult<T> =
  | ({ ok: true } & T)
  | { ok: false; refused: ShareRefusal };

/** Read the share page's state (never collects: cheap revision tokens only). */
export function getShareState(
  hass: HomeAssistant,
): Promise<ShareResult<{ state: ShareState }>> {
  return hass.callWS<ShareResult<{ state: ShareState }>>({
    type: "powerguesser/share/state",
  });
}

/** Start the bundle build (a low-priority worker stage); answers the running job. */
export function startShareBuild(
  hass: HomeAssistant,
): Promise<ShareResult<{ job: ShareJob }>> {
  return hass.callWS<ShareResult<{ job: ShareJob }>>({
    type: "powerguesser/share/build",
  });
}

/** Give the separate upload consent (Phase 17, D-04, D-07; UI-SPEC S44).
 *
 *  Sends exactly the five keys the server's schema takes: ``occupants`` is always
 *  ``true`` (the panel only calls this after the declaration tick), and the three
 *  echoed facts are what the panel rendered: its own consent-text version, the
 *  schema version and the host from the read model. ``host`` is null when the
 *  server's endpoint override is invalid; it is sent as null so the server
 *  refuses ``consent_mismatch`` itself. A typed refusal comes back as
 *  ``{ok: false, refused}`` (like ``startShareBuild``), not as a rejection. */
export function uploadConsent(
  hass: HomeAssistant,
  facts: {
    consent_text_version: number;
    schema_version: number;
    host: string | null;
  },
): Promise<ShareResult<{ upload: ShareUpload }>> {
  return hass.callWS<ShareResult<{ upload: ShareUpload }>>({
    type: "powerguesser/share/upload_consent",
    occupants: true,
    consent_text_version: facts.consent_text_version,
    schema_version: facts.schema_version,
    host: facts.host,
  });
}

/** Withdraw the upload consent (Phase 17, UPL-03, D-04, D-10; UI-SPEC S48).
 *
 *  Sends only the type key: there is nothing to echo and nothing to mismatch, so
 *  the server never refuses it for a stale panel. It answers the empty upload
 *  state (no consent, no sharing ID, no status). A typed refusal comes back as
 *  ``{ok: false, refused}`` like the other upload commands. */
export function uploadRevoke(
  hass: HomeAssistant,
): Promise<ShareResult<{ upload: ShareUpload }>> {
  return hass.callWS<ShareResult<{ upload: ShareUpload }>>({
    type: "powerguesser/share/upload_revoke",
  });
}

/** Upload the shown build now (Phase 17, UPL-01, T-17-28; UI-SPEC S45).
 *
 *  Sends exactly ``type`` and ``build_id``: the SHA-256 of the stored file the
 *  preview shows, so the server uploads that file unchanged and refuses
 *  ``stale_build`` when it is no longer the current build. The key is
 *  ``build_id``, never ``id`` (the reserved websocket message id). The answer is
 *  the running job; the outcome arrives through ``share/state``. A typed refusal
 *  (``stale_build``, ``consent_required``, ``upload_busy``) comes back as
 *  ``{ok: false, refused}`` like the other upload commands. The browser never
 *  contacts the collection server: the Home Assistant backend does. */
export function uploadNow(
  hass: HomeAssistant,
  buildId: string,
): Promise<ShareResult<{ job: { state: "running" } }>> {
  return hass.callWS<ShareResult<{ job: { state: "running" } }>>({
    type: "powerguesser/share/upload_now",
    build_id: buildId,
  });
}

/** Turn the weekly upload on or off (Phase 17, UPL-02, D-07; UI-SPEC S46).
 *
 *  Sends exactly ``type`` and the boolean ``enabled``. It answers the new upload
 *  state, or ``consent_required`` as a typed refusal outside state C. */
export function uploadSchedule(
  hass: HomeAssistant,
  enabled: boolean,
): Promise<ShareResult<{ upload: ShareUpload }>> {
  return hass.callWS<ShareResult<{ upload: ShareUpload }>>({
    type: "powerguesser/share/upload_schedule",
    enabled,
  });
}

/** The run block of `powerguesser/learning/state` while a learning run goes.
 *
 *  Present while `running_job === "learning"` (UI-SPEC "Data the panel needs");
 *  the five stage codes are the only ones the panel renders, and `round` is set
 *  only for the `ask` stage. `started_ms` is null when the run's start stamp is
 *  missing, and `in_cap`/`out_cap` are null while the run caps are unset: the
 *  server serialises `null` for all three (panel_views.py), never a figure. */
export interface LearningRunProgress {
  stage: string;
  round: number | null;
  started_ms: number | null;
  elapsed_s: number;
  in_tokens: number;
  out_tokens: number;
  in_cap: number | null;
  out_cap: number | null;
}

/** The month-to-date token use of `powerguesser/learning/state` (D-07, D-29). */
export interface LearningMonth {
  in_tokens: number;
  out_tokens: number;
  in_cap: number;
  out_cap: number;
}

/** The schedule block of `powerguesser/learning/state` (TRAIN-07; D-08).
 *
 *  `on` is the weekly schedule switch; `next_ms` is the next instant a run is
 *  due in the Home Assistant time zone, or null while it is off or unknown. The
 *  block is optional on `LearningState`, so a panel can read an older server. */
export interface LearningSchedule {
  on: boolean;
  next_ms: number | null;
}

/** The validation block of `powerguesser/learning/state` (TRAIN-08; D-24).
 *
 *  `last_failure` is the closed-code failure of the last panel validation run
 *  (or null); the server keeps the previous report whenever it is set, so the
 *  validation card never replaces a report with a failure. */
export interface LearningValidation {
  last_failure: { code: string; at_ms: number } | null;
}

/** The `powerguesser/learning/state` read model (D-29, D-37).
 *
 *  `cancelling` is true from a user cancel until the run has ended, also while
 *  an armed cancel waits for a still-pending start — then `running_job` is null
 *  (D-37); `activeJob` in training-view.ts reads that as the `learning` job. The
 *  `schedule` and `validation` blocks are optional (an older server omits them). */
export interface LearningState {
  running_job: string | null;
  cancelling: boolean;
  run: LearningRunProgress | null;
  month: LearningMonth;
  schedule?: LearningSchedule;
  validation?: LearningValidation;
}

/** One `powerguesser/learning/history` run record (D-19..D-23; TRAIN-06).
 *
 *  `ended_ms`, `candidates`, `in_tokens`, `out_tokens` and `cost` are nullable:
 *  an uncleanly interrupted run may carry no token figures, and `cost` is null
 *  while either price is unset. The view prints `common.na` (or the em dash for
 *  cost) for a null figure, never 0. */
export interface LearningRunRecord {
  id: string;
  started_ms: number;
  ended_ms: number | null;
  trigger: string;
  outcome: string;
  candidates: number | null;
  in_tokens: number | null;
  out_tokens: number | null;
  estimated: boolean;
  cost: number | null;
}

/** The `powerguesser/learning/cancel` answer (D-04, D-37).
 *
 *  `cancelled` is true only once the run has ended and the slot is free;
 *  `requested` is true for an armed cancel whose still-pending start never
 *  settled; both false when there was nothing to cancel. */
export interface LearningCancelAnswer {
  cancelled: boolean;
  requested: boolean;
  state: LearningState;
}

/** A learning command's answer: ok with its own fields, or a typed refusal.
 *
 *  `details` carries only the integer `days_remaining` an `insufficient_data`
 *  refusal can name, never backend prose (D-10, T-20-04). */
export type LearningResult<T> =
  | ({ ok: true } & T)
  | {
      ok: false;
      refused: { code: string; details: { days_remaining?: number } };
    };

/** The closed refusal-code set of the learning commands (D-10). The server's
 *  `panel_api.LEARN_CODES` is the source; a Python test pins the two sets equal
 *  (tests/ha/test_learning_panel_api.py), so a vocabulary drift fails at build
 *  time rather than showing a raw code to the user. */
export const KNOWN_LEARN_REFUSAL_CODES: readonly string[] = [
  "no_endpoint",
  "no_consent",
  "insufficient_data",
  "interval_assumed",
  "already_running",
  "cap_reached",
  "invalid_request",
];

/** Read the Training tab's state (a plain read; Start never rides on it). */
export function getLearningState(
  hass: HomeAssistant,
): Promise<LearningResult<{ state: LearningState }>> {
  return hass.callWS<LearningResult<{ state: LearningState }>>({
    type: "powerguesser/learning/state",
  });
}

/** Start a learning run through the shared gate (D-12; UI-SPEC S53).
 *
 *  Sends only the type: the panel never sends a consent value — the server runs
 *  the same gates as the `learn` button and service (endpoint, consent, data,
 *  slot, caps) before any request reaches the LLM. */
export function startLearning(
  hass: HomeAssistant,
): Promise<LearningResult<{ state: LearningState }>> {
  return hass.callWS<LearningResult<{ state: LearningState }>>({
    type: "powerguesser/learning/start",
  });
}

/** Cancel the running learning run (D-04, D-37; UI-SPEC S55).
 *
 *  The server answers only after the job slot is free, with `cancelled`,
 *  `requested` and the resulting state. */
export function cancelLearning(
  hass: HomeAssistant,
): Promise<LearningResult<LearningCancelAnswer>> {
  return hass.callWS<LearningResult<LearningCancelAnswer>>({
    type: "powerguesser/learning/cancel",
  });
}

/** Read the last 20 run records, newest first (TRAIN-06; UI-SPEC S58). */
export function getLearningHistory(
  hass: HomeAssistant,
): Promise<LearningResult<{ runs: LearningRunRecord[] }>> {
  return hass.callWS<LearningResult<{ runs: LearningRunRecord[] }>>({
    type: "powerguesser/learning/history",
  });
}

/** Start a validation run from the panel (TRAIN-08; D-25, D-26, UI-SPEC S57).
 *
 *  Sends only the type: the server claims the shared job slot and answers at
 *  once with the live state. The result is read through `learning/state`
 *  (`running_job` `"validation"`, `validation.last_failure`) and
 *  `devices/report` (the latest report). No payload, no consent. */
export function runValidation(
  hass: HomeAssistant,
): Promise<LearningResult<{ state: LearningState }>> {
  return hass.callWS<LearningResult<{ state: LearningState }>>({
    type: "powerguesser/validation/run",
  });
}

/** The settings refusal shape (D-08, UI-SPEC S71).
 *
 *  `code` is one of the closed set the server names; `field` is an option key
 *  from the closed field set, or null for a card-level refusal. No backend prose
 *  ever reaches the panel: the card maps the code to an i18n key. */
export interface SettingsRefused {
  code: string;
  field: string | null;
}

/** A settings command's answer: ok with its own fields, or a typed refusal. */
export type SettingsResult<T> =
  | ({ ok: true } & T)
  | { ok: false; refused: SettingsRefused };

/** The closed refusal-code set of the settings commands (D-08).
 *
 *  The server's `panel_api.SETTINGS_CODES` is the source; a Python test pins the
 *  two sets equal (`tests/ha/test_settings_panel_api.py`), so a vocabulary drift
 *  fails at build time rather than showing a raw code to the user. Plans 22-05 to
 *  22-10 add their own section codes on both sides. */
export const KNOWN_SETTINGS_CODES: readonly string[] = [
  "conflict",
  "invalid_request",
  "value_out_of_range",
  "cost_limit_needs_prices",
  "max_tokens_above_run_cap",
  "invalid_url",
  "model_required",
  "invalid_auth",
  "cannot_connect",
  "model_unusable",
  "already_running",
  "endpoint_changed",
  "duplicate_phase",
  "phase_self_reference",
  "phase_is_source",
  "not_power_sensor",
  "plug_self_reference",
  "plug_is_source",
  "plug_in_session",
  "target_gone",
  "end_date_past",
];

/** One numeric learning setting's server range (S74, the read model's `limits`). */
export interface LearningLimit {
  min: number;
  max: number;
  step: number;
}

/** The eight numeric ranges, keyed by option key (`const.LEARNING_LIMITS`). */
export interface LearningLimits {
  [key: string]: LearningLimit;
}

/** The Learning options card's three booleans (SET-03, UI-SPEC S76). */
export type OptionsSettingsValues = {
  share_entity_names: boolean;
  truncation_guard: boolean;
  validate_after_learning: boolean;
};

/** The Token and cost limits card's eight values (SET-03, UI-SPEC S74).
 *
 *  The five caps are always defined (the stored value or its default); a price or
 *  the cost limit is `number` when set and `null` when unset (a blank field is
 *  sent as `null` and the server pops the key, D-10). */
export type BudgetSettingsValues = {
  max_tokens_per_call: number;
  run_input_tokens: number;
  run_output_tokens: number;
  month_input_tokens: number;
  month_output_tokens: number;
  price_input_per_1m: number | null;
  price_output_per_1m: number | null;
  month_cost_limit: number | null;
};

/** The Schedule card's three values (SET-03, UI-SPEC S75); the time is `HH:MM`. */
export type ScheduleSettingsValues = {
  schedule: string;
  schedule_weekday: string;
  schedule_time: string;
};

/** The whole settings read model's flat values: every section's keys.
 *
 *  The index signature carries later sections' keys without a second type, so the
 *  cards slice the one mapping they all receive. */
export type LearningSettingsValues = OptionsSettingsValues & {
  max_tokens_per_call: number;
  run_input_tokens: number;
  run_output_tokens: number;
  month_input_tokens: number;
  month_output_tokens: number;
  price_input_per_1m: number | null;
  price_output_per_1m: number | null;
  month_cost_limit: number | null;
  schedule: string;
  schedule_weekday: string;
  schedule_time: string;
  [key: string]: boolean | number | string | null;
};

/** One settings card's slice of the read model (D-13).
 *
 *  `values` holds every learning value, `limits` the eight server ranges and
 *  `expect` one stale-guard token per section, so each card re-bases only its own
 *  slice. */
export interface LearningSettingsState {
  values: LearningSettingsValues;
  limits: LearningLimits;
  expect: { options: string; budget: string; schedule: string; [section: string]: string };
}

/** Read the settings cards' slice of the Training read model (SET-03, D-13).
 *
 *  A memory-only read on the server: no Store, no executor job and no write, so
 *  a card's re-read can never move a stored value or a token. */
export function getLearningSettings(
  hass: HomeAssistant,
): Promise<SettingsResult<{ state: LearningSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: LearningSettingsState }>>({
    type: "powerguesser/settings/learning/state",
  });
}

/** Save the Learning options through the shared guarded write (SET-03, SET-07).
 *
 *  One explicit press, one write: `expect` is the section token the card read,
 *  and a mismatch answers `conflict` and writes nothing (D-14). The answer
 *  carries the new read model (including the new `expect`), so the card re-bases
 *  from it rather than from a second read. */
export function saveOptionsSettings(
  hass: HomeAssistant,
  values: OptionsSettingsValues,
  expect: string,
): Promise<SettingsResult<{ state: LearningSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: LearningSettingsState }>>({
    type: "powerguesser/settings/options/save",
    share_entity_names: values.share_entity_names,
    truncation_guard: values.truncation_guard,
    validate_after_learning: values.validate_after_learning,
    expect,
  });
}

/** Save the Token and cost limits through the shared guarded write (SET-03, S74).
 *
 *  One explicit press, one write: `expect` is the budget section token the card
 *  read. A price or the cost limit that is unset travels as `null` (the server
 *  pops the key), and a value outside its range answers `value_out_of_range` on
 *  that field; nothing is written on a refusal (D-14). The answer carries the new
 *  read model, so the card re-bases from it rather than from a second read. */
export function saveBudgetSettings(
  hass: HomeAssistant,
  values: BudgetSettingsValues,
  expect: string,
): Promise<SettingsResult<{ state: LearningSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: LearningSettingsState }>>({
    type: "powerguesser/settings/budget/save",
    max_tokens_per_call: values.max_tokens_per_call,
    run_input_tokens: values.run_input_tokens,
    run_output_tokens: values.run_output_tokens,
    month_input_tokens: values.month_input_tokens,
    month_output_tokens: values.month_output_tokens,
    price_input_per_1m: values.price_input_per_1m,
    price_output_per_1m: values.price_output_per_1m,
    month_cost_limit: values.month_cost_limit,
    expect,
  });
}

/** Save the Schedule through the shared guarded write (SET-03, S75; TRAIN-07).
 *
 *  `expect` is the schedule section token the card read. The time travels as
 *  `HH:MM:SS` (the client appends the seconds to the `HH:MM` the time input
 *  shows); a value the save refuses answers `value_out_of_range` on its field and
 *  nothing is written. Saving re-arms the schedule with no reload, so the answer's
 *  `learning/state` already reports the new next scheduled run. */
export function saveScheduleSettings(
  hass: HomeAssistant,
  values: ScheduleSettingsValues,
  expect: string,
): Promise<SettingsResult<{ state: LearningSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: LearningSettingsState }>>({
    type: "powerguesser/settings/schedule/save",
    schedule: values.schedule,
    schedule_weekday: values.schedule_weekday,
    schedule_time: values.schedule_time,
    expect,
  });
}

/** One power sensor in the Phase power card's choice list (D-24, S77).
 *
 *  `id` is the entity id and `label` the server-composed friendly name (or the
 *  id when the state carries no name); the card renders the label as a text
 *  binding only. */
export interface PhaseChoice {
  id: string;
  label: string;
}

/** The Phase power card's read model (SET-04, D-13, D-24, S77).
 *
 *  `l1`/`l2`/`l3` are the saved phase ids (`null` when unmapped, and the card
 *  keeps a stored id missing from `choices` as its own option); `invert` the saved
 *  invert flag; `choices` the server's bounded, sorted power-sensor list with its
 *  `truncated` flag; `expect` the `phases` section token the card sends back;
 *  `grid_device_sensors` the power sensors on the grid meter's device, server-sorted,
 *  for one read-only hint line (D-14; empty when none were found). */
export interface PhaseSettingsState {
  l1: string | null;
  l2: string | null;
  l3: string | null;
  invert: boolean;
  choices: PhaseChoice[];
  truncated: boolean;
  expect: string;
  grid_device_sensors: PhaseChoice[];
}

/** The phase-sum check's read-only answer (SET-04, S77).
 *
 *  `result` is `ok` | `inverted` | `mismatch` | `skipped`; `phase_w` is the sum
 *  of the non-`null` phase readings (or `null`) and `grid_w` the grid reading
 *  (or `null`), so the card formats both through `formatCount` and prints
 *  `common.na` for a `null`. */
export interface PhaseCheckState {
  result: string;
  phase_w: number | null;
  grid_w: number | null;
}

/** Read the Phase power card's state (SET-04, D-13). A memory-only read on the
 *  server: no Store, no executor job and no write. */
export function getPhaseSettings(
  hass: HomeAssistant,
): Promise<SettingsResult<{ state: PhaseSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: PhaseSettingsState }>>({
    type: "powerguesser/settings/phases/state",
  });
}

/** Save the phase mapping through the shared guarded write (SET-04, D-10, D-24).
 *
 *  `l1`/`l2`/`l3` are the selected ids (or `null` for an unmapped select) and
 *  `invert` the admin's explicit checkbox value. `expect` is the `phases` section
 *  token the card read; a mismatch answers `conflict` and writes nothing. The
 *  answer carries the new read model, so the card re-bases from it rather than
 *  from a second read. */
export function savePhaseSettings(
  hass: HomeAssistant,
  values: { l1: string | null; l2: string | null; l3: string | null; invert: boolean },
  expect: string,
): Promise<SettingsResult<{ state: PhaseSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: PhaseSettingsState }>>({
    type: "powerguesser/settings/phases/save",
    l1: values.l1,
    l2: values.l2,
    l3: values.l3,
    invert: values.invert,
    expect,
  });
}

/** Run the live phase-sum check for a draft mapping, read-only (SET-04, S77).
 *
 *  Each id field is optional and absent means "use the stored value"; the check
 *  sends no write and never blocks a Save. The card requests it on every select
 *  `change` (latest wins), once on load with a saved mapping, and on `Check
 *  again`. */
export function checkPhases(
  hass: HomeAssistant,
  values: { l1?: string | null; l2?: string | null; l3?: string | null } = {},
): Promise<SettingsResult<{ state: PhaseCheckState }>> {
  const message: Record<string, unknown> = {
    type: "powerguesser/settings/phases/check",
  };
  if (values.l1 !== undefined) {
    message.l1 = values.l1;
  }
  if (values.l2 !== undefined) {
    message.l2 = values.l2;
  }
  if (values.l3 !== undefined) {
    message.l3 = values.l3;
  }
  return hass.callWS<SettingsResult<{ state: PhaseCheckState }>>(message);
}

/** One target in the Plug sessions card's choice list (S78, plan 22-10).
 *
 *  `value` is the `candidate_<sig>` / `device_<uuid>` the start command resolves,
 *  `label` the server-composed display name (or null) and `kind` `candidate` |
 *  `device`, so the card groups them into two `optgroup`s. */
export interface SessionTarget {
  value: string;
  label: string | null;
  kind: "candidate" | "device";
}

/** One running session row (S78). `plug` is the entity id, `plug_label` its
 *  friendly name (or the id); `target_label` is null when the target no longer
 *  resolves (the card prints settings.sessions.target_gone); `planned_end_ms` is
 *  null for an open-ended session. */
export interface SessionActiveRow {
  id: string;
  plug: string;
  plug_label: string | null;
  target_label: string | null;
  started_ms: number | null;
  planned_end_ms: number | null;
}

/** One earlier session row (S78). `ended_ms` is null for a row whose planned end
 *  passed but whose end callback has not run (the card prints common.na). */
export interface SessionHistoryRow {
  id: string;
  plug_label: string | null;
  target_label: string | null;
  started_ms: number | null;
  ended_ms: number | null;
  end_reason: string | null;
}

/** The Plug sessions card's read model (SET-05, D-23, D-24, S78). No expect
 *  token: sessions are actions guarded by the review lock and their typed
 *  refusals. */
export interface SessionsState {
  active: SessionActiveRow[];
  history: SessionHistoryRow[];
  history_truncated: boolean;
  targets: SessionTarget[];
  plugs: PhaseChoice[];
  plugs_truncated: boolean;
}

/** Read the Plug sessions card's state (SET-05, D-23). A memory-only read on the
 *  server: no Store, no executor job and no write. */
export function getSessions(
  hass: HomeAssistant,
): Promise<SettingsResult<{ state: SessionsState }>> {
  return hass.callWS<SettingsResult<{ state: SessionsState }>>({
    type: "powerguesser/sessions/state",
  });
}

/** Start a plug session through the shared guarded call (SET-05, D-10, D-23, D-24).
 *
 *  `plug` is the picked or typed power-sensor id, `target` the `candidate_<sig>` /
 *  `device_<uuid>` value and `end` the typed naive datetime-local string (or null).
 *  There is no expect token: the server guards the write with the review lock and
 *  its typed refusals. A refusal keeps the flow's code on the card's field (plug /
 *  target / end). The answer carries the new read model, so the card re-reads both
 *  lists from it. */
export function startSession(
  hass: HomeAssistant,
  values: { plug: string; target: string; end: string | null },
): Promise<SettingsResult<{ state: SessionsState }>> {
  return hass.callWS<SettingsResult<{ state: SessionsState }>>({
    type: "powerguesser/sessions/start",
    plug: values.plug,
    target: values.target,
    end: values.end,
  });
}

/** End a running plug session (SET-05, D-11, D-23, D-25).
 *
 *  `id` is the session id from the read model, sent as the `session_id` wire field
 *  (Home Assistant reserves the message's own `id`). There is no expect token: the
 *  server guards the write with the review lock, and an unknown or already ended
 *  id answers `target_gone` (the review actions' own code, D-25). */
export function endSession(
  hass: HomeAssistant,
  id: string,
): Promise<SettingsResult<{ state: SessionsState }>> {
  return hass.callWS<SettingsResult<{ state: SessionsState }>>({
    type: "powerguesser/sessions/end",
    session_id: id,
  });
}

/** The probe result block of `powerguesser/settings/llm/state` (S72).
 *
 *  `probed_at_ms` is the probe's timestamp (or null); `model_returned` is the
 *  endpoint-authored model name, cut to 256 characters by the server (T-22-23),
 *  rendered as a text binding only; `model_mismatch` flags a router fallback. */
export interface LlmProbe {
  probed_at_ms: number | null;
  model_returned: string | null;
  model_mismatch: boolean;
}

/** The single-flight probe job's state (D-15, D-25).
 *
 *  `status` is `idle` | `running` | `ok` | `failed`; `code` is the typed failure
 *  code (`invalid_auth` | `cannot_connect` | `model_unusable` | `conflict`) or
 *  null. `started_ms`/`finished_ms` bound the last job, so a card re-entering the
 *  tab can tell a job it never observed from one it watched end. */
export interface LlmJob {
  status: string;
  code: string | null;
  started_ms: number | null;
  finished_ms: number | null;
}

/** The LLM endpoint card's read model (SET-01, D-13, D-15).
 *
 *  `llm_api_key_set` is a boolean — never the key, its length or a hash (D-09);
 *  `expect` is the `llm` section token the panel sends back with its save. */
export interface LlmSettingsState {
  base_url: string | null;
  model: string | null;
  llm_api_key_set: boolean;
  probe: LlmProbe | null;
  job: LlmJob;
  expect: string;
  consent: ConsentBlock;
}

/** The consent block's three states (UI-SPEC S73, SET-06). */
export type ConsentState = "no_endpoint" | "needed" | "granted";

/** The size estimate the Repairs notice already carries for the same endpoint and
 *  names setting, or null when there is none (the block never prepares a payload). */
export interface ConsentEstimate {
  bytes: number;
  tokens: number;
}

/** The consent block of the LLM card's read model (SET-06, D-01, D-16).
 *
 *  Every fact is the SAVED endpoint and the SAVED names setting, never the draft:
 *  the grant echoes exactly `endpoint` and `names`, so what an admin reads is what
 *  is sent. `location` is `local` | `remote`, `transport` is `https` | `http`. */
export interface ConsentBlock {
  state: ConsentState;
  endpoint: string | null;
  location: string | null;
  transport: string | null;
  model: string | null;
  names: boolean | null;
  estimate: ConsentEstimate | null;
}

/** The consent preview's answer (SET-06, D-16): whether a consent-coupled edit
 *  would ask for consent again before the next learning run. */
export interface ConsentPreviewState {
  needs_consent: boolean;
}

/** Read the LLM endpoint card's state (SET-01, D-13). A memory-only read on the
 *  server: no Store, no executor job and no write. */
export function getLlmSettings(
  hass: HomeAssistant,
): Promise<SettingsResult<{ state: LlmSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: LlmSettingsState }>>({
    type: "powerguesser/settings/llm/state",
  });
}

/** Save and test the LLM endpoint through the shared guarded write (SET-01, D-15).
 *
 *  The typed key travels ONLY as `token` (the field Home Assistant's websocket
 *  debug log redacts, D-09); `clear_key` is the "Remove the stored API key"
 *  checkbox. The answer arrives at once with the job `running`; the card then
 *  polls `settings/llm/state`. Nothing is saved unless the probe passes. */
export function saveLlmSettings(
  hass: HomeAssistant,
  values: { base_url: string; model: string; token?: string; clear_key?: boolean },
  expect: string,
): Promise<SettingsResult<{ state: LlmSettingsState }>> {
  const message: Record<string, unknown> = {
    type: "powerguesser/settings/llm/save",
    base_url: values.base_url,
    model: values.model,
    expect,
  };
  if (values.token !== undefined && values.token !== "") {
    message.token = values.token;
  }
  if (values.clear_key === true) {
    message.clear_key = true;
  }
  return hass.callWS<SettingsResult<{ state: LlmSettingsState }>>(message);
}

/** Grant LLM learning consent for exactly the displayed endpoint and names (SET-06).
 *
 *  `endpoint` is the `scheme://host:port` string the consent block showed and
 *  `names` the boolean it showed; the server compares both with the live saved
 *  settings and refuses `endpoint_changed` (granting nothing) when they differ.
 *  The answer carries the live LLM read model, so the block re-bases from it. */
export function grantConsent(
  hass: HomeAssistant,
  endpoint: string,
  names: boolean,
): Promise<SettingsResult<{ state: LlmSettingsState }>> {
  return hass.callWS<SettingsResult<{ state: LlmSettingsState }>>({
    type: "powerguesser/settings/consent/grant",
    endpoint,
    names,
  });
}

/** Ask whether a consent-coupled edit would ask for consent again (SET-06, D-16).
 *
 *  Read-only: `base_url` is a draft address (on the Base URL `change` event) and
 *  `share_names` the toggled names flag; each falls back to the stored value when
 *  absent. The preview sends no request to the endpoint, accepts no token and never
 *  blocks a Save. */
export function previewConsent(
  hass: HomeAssistant,
  values: { base_url?: string; share_names?: boolean } = {},
): Promise<SettingsResult<{ state: ConsentPreviewState }>> {
  const message: Record<string, unknown> = {
    type: "powerguesser/settings/llm/consent_preview",
  };
  if (values.base_url !== undefined) {
    message.base_url = values.base_url;
  }
  if (values.share_names !== undefined) {
    message.share_names = values.share_names;
  }
  return hass.callWS<SettingsResult<{ state: ConsentPreviewState }>>(message);
}

export function setShareConsent(
  hass: HomeAssistant,
  window: boolean,
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/share/set_consent",
    window,
  });
}

/** Override or confirm one row's category (D-12). ``expect`` is the row token.
 *  The row id travels as ``target_id``: ``id`` is the reserved websocket message
 *  id, and ``callWS`` overwrites it with its own counter (owner decision A). */
export function setShareCategory(
  hass: HomeAssistant,
  target: { kind: ShareRow["kind"]; id: string; category: string; expect: string },
): Promise<null> {
  return hass.callWS<null>({
    type: "powerguesser/share/set_category",
    kind: target.kind,
    target_id: target.id,
    category: target.category,
    expect: target.expect,
  });
}

/** A download's outcome: the status, the file on 200 only, the server's code on
 *  404 and 409 only (null when the body is not the expected JSON). */
export interface ShareFile {
  status: number;
  blob: Blob | null;
  code: string | null;
}

/** The shape of a build id: the bundle's SHA-256 as 64 lowercase hex digits. */
const SHARE_BUILD_ID_RE = /^[0-9a-f]{64}$/;

/** Download the built file with the user's own session (D-09).
 *
 *  The build id is checked against the 64-hex shape before the path is
 *  composed; anything else is refused locally as the server's own 404
 *  (`not_found`) and no request is made. The path is composed from fixed
 *  segments plus the 64-hex build id, so the literal never sits in the bundle;
 *  it carries no query and no token, which `fetchWithAuth` adds as a header.
 *  The 404 and 409 bodies are parsed inside a
 *  try/catch: a plain-text or HTML body from a reverse proxy gives code null
 *  rather than a rejected promise. */
export async function fetchShareFile(
  hass: HomeAssistant,
  buildId: string,
): Promise<ShareFile> {
  if (!SHARE_BUILD_ID_RE.test(buildId)) {
    return { status: 404, blob: null, code: "not_found" };
  }
  const path = "/" + ["api", "powerguesser", "export", buildId].join("/");
  const response = await hass.fetchWithAuth(path);
  if (response.status === 200) {
    return { status: 200, blob: await response.blob(), code: null };
  }
  let code: string | null = null;
  if (response.status === 404 || response.status === 409) {
    try {
      const body: unknown = await response.json();
      const value =
        body !== null && typeof body === "object"
          ? (body as { code?: unknown }).code
          : undefined;
      code = typeof value === "string" ? value : null;
    } catch {
      code = null;
    }
  }
  return { status: response.status, blob: null, code };
}
