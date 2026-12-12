// `lib/backfill-view.ts`: the pure rules behind the back-fill card and dialogs
// (Phase 15; D-08, D-10, D-11, BKF-01..05). No DOM, no Lit, no I/O: every rule is
// a named, exported function so a node:test can pin it with fixed inputs (like
// `capture-view.ts` and `devices-view.ts`).
import type { StringKey } from "../i18n/en.ts";
import type { Lang } from "./i18n.ts";
import type {
  BackfillJob,
  BackfillPreview,
  BackfillState,
  DeviceBackfill,
} from "./api.ts";

/** What the Back-filled history card renders (D-11): nothing, a running job, a
 *  ready preview, a failed or cancelled job, or a written/writing record. */
export type BackfillCardState =
  | "none"
  | "running"
  | "ready"
  | "failed"
  | "cancelled"
  | "written"
  | "writing";

/** Decide what the back-fill card shows (D-11).
 *
 *  A running job (from the state's job, else the detail block's `running`) wins,
 *  so a record with a running job still reads running and the card adds the
 *  record lines. Else a stored preview reads ready; else a failed/cancelled job
 *  names itself; else the record reads written/writing; else none. */
export function backfillCardState(
  block: DeviceBackfill | null | undefined,
  state: BackfillState | null,
): BackfillCardState {
  const job = state?.job ?? null;
  const running = job === null ? block?.running === true : job.state === "running";
  if (running) {
    return "running";
  }
  if (state?.preview) {
    return "ready";
  }
  if (job?.state === "failed") {
    return "failed";
  }
  if (job?.state === "cancelled") {
    return "cancelled";
  }
  const record = state?.record ?? block?.record ?? null;
  if (record) {
    return record.status === "writing" ? "writing" : "written";
  }
  return "none";
}

/** The progress line of a running job (D-08): "Day i of N" once a day lands, the
 *  starting text before the first day. */
export function progressText(job: BackfillJob): {
  key: StringKey;
  params: Record<string, number>;
} {
  if (job.day === null || job.days === null) {
    return { key: "bkf.progress.starting", params: {} };
  }
  return { key: "bkf.progress.day", params: { i: job.day, n: job.days } };
}

/** The progress fraction in [0, 1], or null before the first day (D-08). */
export function progressFraction(job: BackfillJob): number | null {
  if (job.day === null || job.days === null || job.days <= 0) {
    return null;
  }
  return job.day / job.days;
}

/** Whether the panel re-reads backfill/state on a 10 s timer (D-08).
 *
 *  Only while a job is running, the connection is up and the panel is visible;
 *  a finished job or a hidden panel stops the timer (pattern
 *  `capture-view.shouldPoll`). */
export function shouldPollBackfill(
  job: BackfillJob | null | undefined,
  connected: boolean,
  visible: boolean,
): boolean {
  return job?.state === "running" && connected && visible;
}

/** The `bkf.refused.*` key for a refusal code (D-08, T-15-16).
 *
 *  Each of the fourteen known codes names its own sentence; anything else reads
 *  the invalid-request sentence, so an unknown code never reaches the user as a
 *  raw key. */
const KNOWN_REFUSAL_CODES: readonly string[] = [
  "busy",
  "not_confirmed",
  "model_unavailable",
  "entity_missing",
  "not_recorded",
  "no_live_history",
  "already_covered",
  "acknowledge_required",
  "preview_required",
  "nothing_to_write",
  "unit_unsupported",
  "verify_failed",
  "worker_failed",
  "invalid_request",
];

export function refusalKey(code: string | null | undefined): StringKey {
  return KNOWN_REFUSAL_CODES.includes(code ?? "")
    ? (`bkf.refused.${code}` as StringKey)
    : "bkf.refused.invalid_request";
}

/** Why the preview's Write button is disabled, or null when it may be pressed
 *  (BKF-02, decision 6). "empty" when there is nothing to write; "ack" while an
 *  unvalidated device's acknowledgement checkbox is unchecked. */
export function writeDisabledReason(
  preview: BackfillPreview,
  acknowledged: boolean,
): "empty" | "ack" | null {
  if (preview.row_count === 0) {
    return "empty";
  }
  if (preview.unvalidated && !acknowledged) {
    return "ack";
  }
  return null;
}

/** A "YYYY-MM-DD" day as a medium-format label in `lang`.
 *
 *  Built from `Date.UTC` with `timeZone: "UTC"`, so the label is the HA-zone
 *  date the server bucketed into the row, regardless of the browser's zone. */
export function dayLabel(date: string, lang: Lang): string {
  const [y, m, d] = date.split("-").map(Number);
  return new Intl.DateTimeFormat(lang, {
    dateStyle: "medium",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(y, m - 1, d)));
}
