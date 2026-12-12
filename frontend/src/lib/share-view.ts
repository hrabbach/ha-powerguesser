// `lib/share-view.ts`: the pure rules behind the Share tab (Phase 16; SHARE-01,
// SHARE-04; D-01, D-09, D-15, D-17; UI-SPEC State machine and S32-S40). No DOM,
// no Lit, no I/O: every rule is a named, exported function so a node:test can pin
// it with fixed inputs (like `backfill-view.ts`). The panel renders codes and
// numbers only; every sentence is a string key composed by the views.
import type { StringKey } from "../i18n/en.ts";
import type {
  ShareRow,
  ShareState,
  ShareUpload,
  ShareUploadStatus,
} from "./api.ts";
import { formatBytes } from "./format.ts";
import { t, type Lang } from "./i18n.ts";

/** How often the panel re-reads share/state while a build runs (UI-SPEC Step 1). */
export const SHARE_POLL_MS = 3000;

/** The states of the file preview card (UI-SPEC State machine). */
export type ShareViewState = "empty" | "building" | "none" | "stale" | "ready";

/** The states a build button can fall back to once no job runs. */
export type SettledShareView = "none" | "stale" | "ready";

/** The build button's two fills: the one primary action of the card is filled,
 *  a repeat action over a current preview is outlined (UI-SPEC S35). */
export type ShareButtonVariant = "filled" | "outlined";

/** Derive the view state from the read model (UI-SPEC State machine, precedence:
 *  empty > building > none > stale > ready).
 *
 *  A running job reads `building` with or without a build behind it; a failed
 *  job is not a state of its own, so the card reads the state of the build it
 *  left untouched (the "last build failed" row). */
export function shareViewState(state: ShareState): ShareViewState {
  if (state.empty) {
    return "empty";
  }
  if (state.job?.state === "running") {
    return "building";
  }
  if (state.build === null) {
    return "none";
  }
  return state.stale === null ? "ready" : "stale";
}

/** The build button's label key and fill (UI-SPEC S35, State machine rows).
 *
 *  `none` reads Build preview, filled; `stale` Rebuild preview, filled; `ready`
 *  Rebuild preview, outlined. While `building` the label is the pending one and
 *  the fill is the one of the state before the press: `failedFrom` carries that
 *  settled state when the caller remembers it, else a build behind the job reads
 *  as `ready` (outlined) and a first build as `none` (filled). After a failed
 *  attempt the caller passes the settled state before the attempt as
 *  `failedFrom`, and the button keeps that label and fill (the "last build
 *  failed" row); pass null once the failure is gone. */
export function buildButton(
  view: ShareViewState,
  hadBuild: boolean,
  failedFrom: SettledShareView | null,
): { key: StringKey; variant: ShareButtonVariant } {
  if (view === "building") {
    const before: SettledShareView =
      failedFrom ?? (hadBuild ? "ready" : "none");
    return {
      key: "share.build.pending",
      variant: before === "ready" ? "outlined" : "filled",
    };
  }
  const settled: SettledShareView =
    failedFrom ?? (view === "stale" || view === "ready" ? view : "none");
  if (settled === "none") {
    return { key: "share.build.cta", variant: "filled" };
  }
  return {
    key: "share.build.rebuild",
    variant: settled === "ready" ? "outlined" : "filled",
  };
}

/** Why Download is disabled, as a visible-text key, or null when it may be
 *  pressed (UI-SPEC S39, D-15). `ready` enables it; while a download runs the
 *  label reads `share.dl.pending` and no reason shows. */
export function downloadReason(
  view: ShareViewState,
  downloadPending: boolean,
): StringKey | null {
  if (downloadPending) {
    return null;
  }
  if (view === "none") {
    return "share.dl.reason.none";
  }
  if (view === "building") {
    return "share.dl.reason.building";
  }
  if (view === "stale") {
    return "share.dl.reason.stale";
  }
  return null;
}

/** Whether the panel re-reads share/state on the SHARE_POLL_MS timer (UI-SPEC
 *  Step 1): only while a job runs, the connection is up and the panel is
 *  visible (pattern `backfill-view.shouldPollBackfill`). */
export function shouldPollShare(
  state: ShareState | null | undefined,
  connected: boolean,
  visible: boolean,
): boolean {
  // A build job or (Phase 17, S45) an upload job keeps the 3 s re-read going.
  const running =
    state?.job?.state === "running" || state?.upload?.job?.state === "running";
  return running && connected && visible;
}

/** The refusal and failure codes a build can name; 16-10 pins the Python set
 *  against this array. */
export const KNOWN_SHARE_REFUSAL_CODES: readonly string[] = [
  "already_running",
  "empty_profile",
  "too_large",
  "build_failed",
  "invalid_request",
  "consent_required",
  "upload_busy",
  "stale_build",
  "consent_mismatch",
];

/** The banner key for a build refusal or failure code (UI-SPEC S40, T-16-12).
 *  Any other code, including a missing one, reads the generic failure banner,
 *  so a code a newer server adds never reaches the user as a raw key. */
export function shareRefusalKey(code: string | null | undefined): StringKey {
  if (code === "already_running") {
    return "banner.share_already_running";
  }
  if (code === "too_large") {
    return "banner.share_too_large";
  }
  if (code === "empty_profile") {
    return "banner.share_empty";
  }
  return "banner.share_failed";
}

/** The stale notice's sentence for the server's reason code (UI-SPEC S38). */
export function staleReasonKey(code: string | null | undefined): StringKey {
  switch (code) {
    case "consent":
      return "share.stale.consent";
    case "category":
      return "share.stale.category";
    case "data":
      return "share.stale.data";
    case "expired":
      return "share.stale.expired";
    default:
      return "share.stale.unknown";
  }
}

/** The contents table's row label for a section id (UI-SPEC S36). */
export function sectionLabelKey(id: string): StringKey {
  switch (id) {
    case "signatures":
      return "share.sec.signatures";
    case "traces":
      return "share.sec.traces";
    case "validation":
      return "share.sec.validation";
    case "window":
      return "share.sec.window";
    default:
      return "share.sec.unknown";
  }
}

/** The SHA-256 as eight groups of eight characters (UI-SPEC S37), so the digest
 *  wraps cleanly and reads against the file name. Anything that is not 64 hex
 *  characters is returned as one group, never regrouped into a digest-looking
 *  string. */
export function shaGroups(sha: string): string[] {
  if (!/^[0-9a-f]{64}$/.test(sha)) {
    return [sha];
  }
  const groups: string[] = [];
  for (let i = 0; i < 64; i += 8) {
    groups.push(sha.slice(i, i + 8));
  }
  return groups;
}

/** The saved file's name: the first eight characters of the SHA-256 tie the file
 *  on disk to the digest the page shows (D-09, owner Q5). */
export function exportFileName(buildId: string): string {
  return `powerguesser-profile-v1-${buildId.slice(0, 8)}.json.gz`;
}

// --- Upload (Phase 17; UPL-01, UPL-03; UI-SPEC S43, S47) ----------------------

/** The four states of the upload card (UI-SPEC S43): `off` is A (no consent
 *  record), `renewal` is B (a consent exists but something it was bound to
 *  changed), `on` is C and `empty` is D (empty profile, consent kept so status
 *  and withdrawal stay reachable). */
export type UploadCardState = "off" | "renewal" | "on" | "empty";

/** The state of card 6, decided by the server's read model and never inferred
 *  by the panel (UI-SPEC S43). Precedence: no consent is A; an empty profile
 *  with a consent is D; a non-empty renewal list is B; otherwise C. An empty
 *  renewal list with a consent is C, never B. */
export function uploadCardState(state: ShareState): UploadCardState {
  const upload = state.upload;
  if (upload.consent === null) {
    return "off";
  }
  if (state.empty) {
    return "empty";
  }
  return upload.renewal.length > 0 ? "renewal" : "on";
}

/** One item of the renewal notice (UI-SPEC S43 state B): its string key and the
 *  placeholders the string needs. */
export interface RenewalItem {
  key: StringKey;
  params: Record<string, string>;
}

/** The known renewal codes in their fixed display order (UI-SPEC S43). */
const RENEWAL_ORDER = ["endpoint", "schema", "text", "scope"] as const;

/** The items of the renewal notice, one per changed code (D-07, UI-SPEC S43):
 *  the four known codes in the fixed order `endpoint`, `schema`, `text`,
 *  `scope` whatever order the server listed them in, then every other code in
 *  server order, each printed once through `share.upload.renew.unknown` with its
 *  `{code}`, so a newer server's code is shown rather than dropped. `endpoint`
 *  carries `{host}` (empty when the server reports none: the view prints
 *  `common.na`); `scope` reads `scope_on` or `scope_off` from the CURRENT power
 *  window setting (`windowNow`), never the consented one. An empty list is not
 *  state B and gives no items. */
export function renewalItems(
  upload: ShareUpload,
  windowNow: boolean,
): RenewalItem[] {
  const codes = new Set(upload.renewal);
  const items: RenewalItem[] = [];
  for (const code of RENEWAL_ORDER) {
    if (!codes.has(code)) {
      continue;
    }
    switch (code) {
      case "endpoint":
        items.push({
          key: "share.upload.renew.endpoint",
          params: { host: upload.endpoint_host ?? "" },
        });
        break;
      case "schema":
        items.push({ key: "share.upload.renew.schema", params: {} });
        break;
      case "text":
        items.push({ key: "share.upload.renew.text", params: {} });
        break;
      case "scope":
        items.push({
          key: windowNow
            ? "share.upload.renew.scope_on"
            : "share.upload.renew.scope_off",
          params: {},
        });
        break;
    }
  }
  for (const code of codes) {
    if (!(RENEWAL_ORDER as readonly string[]).includes(code)) {
      items.push({ key: "share.upload.renew.unknown", params: { code } });
    }
  }
  return items;
}

/** What one status row prints; the view formats it with the page language and
 *  the Home Assistant time zone (times through `formatWhen`, sizes through
 *  `formatBytes`). */
export type StatusValue =
  | { kind: "text"; key: StringKey }
  | { kind: "when"; ms: number | null }
  | { kind: "attempt"; ms: number; outcome: StringKey; code: string }
  | { kind: "last"; bytes: number | null; sha8: string | null }
  | { kind: "count"; n: number }
  | { kind: "host"; host: string | null }
  | { kind: "id"; id8: string };

/** One row of the status block: a stable id, its term key and its value. */
export interface StatusRow {
  id:
    | "state"
    | "attempt"
    | "last"
    | "next"
    | "failures"
    | "given"
    | "scope"
    | "host"
    | "id";
  term: StringKey;
  value: StatusValue;
}

/** The sentence key of a last outcome (UI-SPEC S47 outcome words). `deferred`
 *  reads "will retry" while weekly upload is on and "try again later" while it
 *  is off; any code the panel does not know, including a missing one, reads the
 *  unknown sentence so a newer server never shows a raw code as prose. */
export function outcomeKey(
  outcome: string | null | undefined,
  schedule: boolean,
): StringKey {
  switch (outcome) {
    case "ok":
      return "share.upload.outcome.ok";
    case "skipped_unchanged":
      return "share.upload.outcome.skipped_unchanged";
    case "failed":
      return "share.upload.outcome.failed";
    case "deferred":
      return schedule
        ? "share.upload.outcome.deferred"
        : "share.upload.outcome.deferred_manual";
    default:
      return "share.upload.outcome.unknown";
  }
}

/** The ordered rows of the status block (UI-SPEC S47), with the omission rules:
 *  `Last upload` only when an accepted upload exists, `Failed attempts in a row`
 *  only from 1, and the consent rows only while a consent exists. A renewal
 *  pauses uploads, so the first row and `Next upload` read Paused. With no
 *  attempt yet `Last attempt` reads "No upload yet"; an attempt with an unknown
 *  or missing outcome keeps its time and prints the unknown sentence with the
 *  best code the server gave. Figures stay data (null stays null): the view
 *  prints `common.na` for a missing one, never 0. */
export function statusRows(upload: ShareUpload): StatusRow[] {
  const consent = upload.consent;
  const status = upload.status;
  const paused = upload.renewal.length > 0;
  const schedule = consent?.schedule === true;
  const rows: StatusRow[] = [
    {
      id: "state",
      term: "share.upload.status.state.term",
      value: {
        kind: "text",
        key: paused
          ? "share.upload.status.state.paused"
          : "share.upload.status.state.on",
      },
    },
  ];
  if (status === null || status.last_attempt_ms === null) {
    rows.push({
      id: "attempt",
      term: "share.upload.status.attempt.term",
      value: { kind: "text", key: "share.upload.status.never" },
    });
  } else {
    rows.push({
      id: "attempt",
      term: "share.upload.status.attempt.term",
      value: {
        kind: "attempt",
        ms: status.last_attempt_ms,
        outcome: outcomeKey(status.last_outcome, schedule),
        code: status.last_code ?? status.last_outcome ?? "unknown",
      },
    });
  }
  if (
    status !== null &&
    (status.last_ok_sha8 !== null || status.last_ok_bytes !== null)
  ) {
    rows.push({
      id: "last",
      term: "share.upload.status.last.term",
      value: {
        kind: "last",
        bytes: status.last_ok_bytes,
        sha8: status.last_ok_sha8,
      },
    });
  }
  rows.push({
    id: "next",
    term: "share.upload.status.next.term",
    value: paused
      ? { kind: "text", key: "share.upload.status.next.paused" }
      : status !== null && status.next_at_ms !== null
        ? { kind: "when", ms: status.next_at_ms }
        : { kind: "text", key: "share.upload.status.next.none" },
  });
  if (status !== null && status.failures >= 1) {
    rows.push({
      id: "failures",
      term: "share.upload.status.failures.term",
      value: { kind: "count", n: status.failures },
    });
  }
  if (consent !== null) {
    rows.push({
      id: "given",
      term: "share.upload.status.given.term",
      value: { kind: "when", ms: consent.given_at_ms },
    });
    rows.push({
      id: "scope",
      term: "share.upload.status.scope.term",
      value: {
        kind: "text",
        key: consent.scope_window
          ? "share.upload.status.scope.on"
          : "share.upload.status.scope.off",
      },
    });
  }
  rows.push({
    id: "host",
    term: "share.upload.status.host.term",
    value: { kind: "host", host: upload.endpoint_host },
  });
  if (consent !== null) {
    rows.push({
      id: "id",
      term: "share.upload.status.id.term",
      value: { kind: "id", id8: consent.id8 },
    });
  }
  return rows;
}

// --- Upload profile now (Phase 17; UPL-01; UI-SPEC S45, S50) --------------------

/** What the Upload profile now button shows (UI-SPEC S45): whether it renders at
 *  all, whether a press does anything, the one line under it (a disabled reason
 *  or the enabled / in-flight note) and whether an upload is in flight. */
export interface UploadNowState {
  rendered: boolean;
  enabled: boolean;
  reasonKey: StringKey | null;
  noteKey: StringKey | null;
  pending: boolean;
}

/** The S45 precedence, first match wins. Absent in state A and in state B (an
 *  absent control cannot be pressed past the pause, D-07). Then: an empty profile
 *  (state D), an upload in flight (the in-flight line, whatever the preview
 *  says: a scheduled upload shows it too), the Phase 16 download reasons (no
 *  build, building, stale; reused, not repeated), the same file already uploaded,
 *  and otherwise enabled with the note. A missing connection disables the button
 *  and leaves the line as it was (the offline banner explains). The panel never
 *  asks the server to build as part of an upload. */
export function uploadNowState(
  state: ShareState,
  view: ShareViewState,
  connected: boolean,
): UploadNowState {
  const card = uploadCardState(state);
  const line: UploadNowState = {
    rendered: true,
    enabled: false,
    reasonKey: null,
    noteKey: null,
    pending: false,
  };
  if (card === "off" || card === "renewal") {
    return { ...line, rendered: false };
  }
  if (card === "empty") {
    return { ...line, reasonKey: "share.upload.reason.empty" };
  }
  if (state.upload.job?.state === "running") {
    return { ...line, noteKey: "share.upload.now.status", pending: true };
  }
  const fileReason = downloadReason(view, false);
  if (fileReason !== null) {
    return { ...line, reasonKey: fileReason };
  }
  if (state.upload.preview_uploaded) {
    return { ...line, reasonKey: "share.upload.reason.same" };
  }
  return { ...line, enabled: connected, noteKey: "share.upload.now.note" };
}

/** The user's own upload press, as the panel latches it: the server's
 *  `last_attempt_ms` at the press, and whether the server has already answered the
 *  press with a running job (`accepted`). */
export interface UploadAttempt {
  prevAttemptMs: number | null;
  accepted: boolean;
}

/** What a committed read says about a latched press: `wait` (a job runs, or the
 *  press has not been answered yet, so this read may predate it), `settled` (the
 *  job is gone and `last_attempt_ms` moved: this press's own attempt, show its
 *  outcome) or `dropped` (an accepted press whose job is gone with nothing
 *  recorded, for example a consent revoked or an option drifted between the
 *  press and the request: no outcome will ever come, so the latch must not stay
 *  and claim a later scheduled attempt). */
export function uploadAttemptVerdict(
  attempt: UploadAttempt,
  upload: ShareUpload,
): "wait" | "settled" | "dropped" {
  if (upload.job !== null || !attempt.accepted) {
    return "wait";
  }
  const status = upload.status;
  if (status === null || status.last_attempt_ms === attempt.prevAttemptMs) {
    return "dropped";
  }
  return "settled";
}

/** The server's rejection codes (400, 413, 415, 422): the receiver read the file
 *  and did not accept it, so the banner says "did not accept" rather than "could
 *  not reach" (UI-SPEC S45, S50). 17-04 maps every other answer to a transport or
 *  server failure. */
export const KNOWN_UPLOAD_REJECT_CODES: readonly string[] = [
  "http_400",
  "http_413",
  "http_415",
  "http_422",
];

/** One panel message for an upload outcome. */
export interface UploadOutcomeMessage {
  kind: "toast" | "banner";
  key: StringKey;
  params: Record<string, string>;
}

/** The panel output for the outcome of the user's own upload press (UI-SPEC S45,
 *  S50, Q4): `ok` is the done toast with the formatted size and the host;
 *  `deferred` (429 / 503) is the neutral toast, never a banner; a rejected
 *  `failed` is `banner.upload_rejected`; every other failure, an unknown outcome
 *  and a missing one are `banner.upload_failed` with the best code the server
 *  gave, so a real failure is never hidden by a newer server's code. A skipped
 *  upload says nothing here (the status block is the history). */
export function uploadOutcomeMessage(
  status: ShareUploadStatus,
  host: string | null,
  lang: Lang,
): UploadOutcomeMessage | null {
  switch (status.last_outcome) {
    case "ok":
      return {
        kind: "toast",
        key: "toast.upload_done",
        params: {
          size: formatBytes(lang, status.last_ok_bytes),
          host: host ?? t(lang, "common.na"),
        },
      };
    case "deferred":
      return { kind: "toast", key: "toast.upload_deferred", params: {} };
    case "skipped_unchanged":
      return null;
    case "failed": {
      const code = status.last_code ?? "unknown";
      return {
        kind: "banner",
        key: KNOWN_UPLOAD_REJECT_CODES.includes(code)
          ? "banner.upload_rejected"
          : "banner.upload_failed",
        params: { code },
      };
    }
    default:
      return {
        kind: "banner",
        key: "banner.upload_failed",
        params: { code: status.last_code ?? status.last_outcome ?? "unknown" },
      };
  }
}

/** The banner key for a refusal of `share/upload_now` (UI-SPEC S50). Any other
 *  code, including a missing one, reads the generic failure banner, so a code a
 *  newer server adds never reaches the user as a raw key. */
export function uploadRefusalKey(code: string | null | undefined): StringKey {
  switch (code) {
    case "stale_build":
      return "banner.upload_stale";
    case "consent_required":
      return "banner.upload_not_allowed";
    case "upload_busy":
      return "banner.upload_busy";
    case "consent_mismatch":
      return "banner.upload_consent_mismatch";
    default:
      return "banner.upload_failed";
  }
}

/** The Categories card's summary figures (UI-SPEC S34): rows suggested
 *  automatically, rows set by the user, and rows still `unknown`. */
export function categorySummary(rows: readonly ShareRow[]): {
  auto: number;
  user: number;
  unknown: number;
} {
  let auto = 0;
  let user = 0;
  let unknown = 0;
  for (const row of rows) {
    if (row.category_source === "user") {
      user += 1;
    } else {
      auto += 1;
    }
    if (row.category === "unknown") {
      unknown += 1;
    }
  }
  return { auto, user, unknown };
}
