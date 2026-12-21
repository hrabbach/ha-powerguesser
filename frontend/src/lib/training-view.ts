// `lib/training-view.ts`: the pure rules behind the Training tab (Phase 20;
// D-05, D-10, D-14, D-15, D-17..D-23, D-29, D-30, D-37; UI-SPEC S53-S59). No
// DOM, no Lit, no I/O: every rule is a named, exported function so a node:test
// can pin it with fixed inputs (like `share-view.ts` and `backfill-view.ts`).
// The panel renders codes and numbers only; every sentence is a string key
// composed here from the `training.*` table.
import type { StringKey } from "../i18n/en.ts";
import type {
  LearningRunRecord,
  LearningState,
  ReportView,
} from "./api.ts";
import { KNOWN_LEARN_REFUSAL_CODES } from "./api.ts";
import {
  reportBodyKey,
  reportChipKey,
  reportReasonText,
} from "./devices-view.ts";
import {
  formatCount,
  formatCost,
  formatDuration,
  formatElapsed,
  formatWhen,
} from "./format.ts";
import { t, tn, type Lang } from "./i18n.ts";

/** How often the panel re-reads learning/state while a job holds the slot
 *  (UI-SPEC S53 poll; D-05, D-29). */
export const TRAINING_POLL_MS = 3000;

/** The in-panel navigation target a refusal's next action can carry (UI-SPEC S59,
 *  S81). Every target stays inside the panel: the Training tab scrolls to and
 *  focuses the card or the consent control it names. No target leaves the panel
 *  any more (`no_consent` moved to the consent block in plan 22-08). */
export type TrainingNavTarget =
  | "devices-report"
  | "settings-llm"
  | "settings-consent"
  | "settings-budget";

/** The four states of card 1 (UI-SPEC State machine). */
export type CardState = "cancelling" | "running" | "busy" | "idle";

/** One row of card 1's `dl`: its term key and its composed value (UI-SPEC S53). */
export interface CardRow {
  term: StringKey;
  value: string;
}

/** One history or summary cell: the visible text and an optional `title`. */
export interface TrainingCell {
  text: string;
  title: string | null;
}

/** The refusal block's content (UI-SPEC S54): the sentence, the next-action
 *  label key (or null) and the navigation target (or null). */
export interface RefusalView {
  text: string;
  actionLabel: StringKey | null;
  target: TrainingNavTarget | null;
}

// --- State derivation (UI-SPEC State machine) --------------------------------

/** The job that keeps the poll alive (D-29, D-37): the server's `running_job`,
 *  or `"learning"` while an armed cancel waits for a still-pending start
 *  (`cancelling` true with `running_job` null), else null. */
export function activeJob(
  state: LearningState | null | undefined,
): string | null {
  if (state === null || state === undefined) {
    return null;
  }
  if (state.running_job !== null && state.running_job !== undefined) {
    return state.running_job;
  }
  if (state.cancelling === true) {
    return "learning";
  }
  return null;
}

/** Whether the panel re-reads learning/state (UI-SPEC S53 poll): only while a
 *  job holds the slot, the connection is up and the panel is visible. */
export function shouldPollTraining(
  state: LearningState | null | undefined,
  connected: boolean,
  visible: boolean,
): boolean {
  return activeJob(state) !== null && connected && visible;
}

/** Derive card 1's state (UI-SPEC State machine; precedence cancelling >
 *  running > busy > idle). A `cancelling` reading wins even over `running`,
 *  because the cancel has been requested either way. */
export function trainingCardState(state: LearningState): CardState {
  if (state.cancelling === true) {
    return "cancelling";
  }
  if (state.running_job === "learning") {
    return "running";
  }
  if (state.running_job !== null && state.running_job !== undefined) {
    return "busy";
  }
  return "idle";
}

// --- The stage word (D-17, a closed set of exactly five) ---------------------

const STAGE_KEYS: Record<string, StringKey> = {
  prepare: "training.stage.prepare",
  ask: "training.stage.ask",
  check: "training.stage.check",
  save: "training.stage.save",
  final: "training.stage.final",
};

/** One of the five stage words, or `common.na` for a missing or unknown code
 *  (never an internal stage name). "Round N" never shows a total. */
function stageWord(
  stage: string | null | undefined,
  round: number | null | undefined,
  lang: Lang,
): string {
  if (stage === null || stage === undefined) {
    return t(lang, "common.na");
  }
  const key = STAGE_KEYS[stage];
  if (key === undefined) {
    return t(lang, "common.na");
  }
  if (key === "training.stage.ask") {
    if (round === null || round === undefined || !Number.isFinite(round)) {
      return t(lang, "common.na");
    }
    return t(lang, key, { n: round });
  }
  return t(lang, key);
}

/** Row 1's value (UI-SPEC S53): the cancelling state word while a cancel waits,
 *  else the stage word of the run, else `common.na`. Its outputs are exactly the
 *  five stage words, the cancelling word and `common.na`. */
export function rowOneValue(state: LearningState, lang: Lang): string {
  if (state.cancelling === true) {
    return t(lang, "training.status.cancelling");
  }
  const run = state.run;
  if (run === null || run === undefined) {
    return t(lang, "common.na");
  }
  return stageWord(run.stage, run.round, lang);
}

/** A `{used} of {cap}` pair; a missing side prints `common.na`, never 0, and a
 *  pair with both sides missing is a single `common.na`. */
function ofValue(
  used: number | null | undefined,
  cap: number | null | undefined,
  lang: Lang,
): string {
  const usedText = formatCount(lang, used);
  const capText = formatCount(lang, cap);
  if (usedText === null && capText === null) {
    return t(lang, "common.na");
  }
  return t(lang, "training.val.of", {
    used: usedText ?? t(lang, "common.na"),
    cap: capText ?? t(lang, "common.na"),
  });
}

/** Row 2 of the idle and busy card (UI-SPEC S53, TRAIN-07; D-08):
 *  `formatWhen(next_ms, tz, lang)` when the schedule is on, `training.next.off`
 *  when it is off, and `common.na` for a missing schedule or a null next
 *  instant. The time is stamped in the HA time zone, never the browser's. */
export function nextRunText(
  lang: Lang,
  tz: string,
  schedule: LearningState["schedule"] | null,
): string {
  if (schedule === null || schedule === undefined) {
    return t(lang, "common.na");
  }
  if (schedule.on === false) {
    return t(lang, "training.next.off");
  }
  return formatWhen(schedule.next_ms, tz, lang) ?? t(lang, "common.na");
}

/** The four rows of card 1 (UI-SPEC S53, D-15): always exactly four. Running and
 *  cancelling read the stage/elapsed/run-token rows; idle and busy read the
 *  status/next-run/month-token rows through `nextRunText` (TRAIN-07, D-08). */
export function cardRows(
  state: LearningState,
  lang: Lang,
  tz: string,
): CardRow[] {
  const view = trainingCardState(state);
  if (view === "running" || view === "cancelling") {
    const run = state.run;
    return [
      { term: "training.row.stage", value: rowOneValue(state, lang) },
      {
        term: "training.row.elapsed",
        value: run === null || run === undefined
          ? t(lang, "common.na")
          : formatElapsed(run.elapsed_s) ?? t(lang, "common.na"),
      },
      {
        term: "training.row.run_in",
        value: ofValue(
          run === null || run === undefined ? null : run.in_tokens,
          run === null || run === undefined ? null : run.in_cap,
          lang,
        ),
      },
      {
        term: "training.row.run_out",
        value: ofValue(
          run === null || run === undefined ? null : run.out_tokens,
          run === null || run === undefined ? null : run.out_cap,
          lang,
        ),
      },
    ];
  }
  const month = state.month;
  return [
    {
      term: "training.row.status",
      value: t(
        lang,
        view === "busy" ? "training.status.busy" : "training.status.idle",
      ),
    },
    { term: "training.row.next", value: nextRunText(lang, tz, state.schedule) },
    {
      term: "training.row.month_in",
      value: ofValue(month?.in_tokens, month?.in_cap, lang),
    },
    {
      term: "training.row.month_out",
      value: ofValue(month?.out_tokens, month?.out_cap, lang),
    },
  ];
}

// --- The busy banner (D-18) --------------------------------------------------

const BUSY_KEYS: Record<string, StringKey> = {
  backfill: "training.busy.backfill",
  bundle: "training.busy.bundle",
  validation: "training.busy.validation",
  refit: "training.busy.refit",
  rescore: "training.busy.rescore",
  evidence: "training.busy.evidence",
};

/** The busy-banner key for the slot holder, or null when there is none or the
 *  holder is the learning run itself (which reads the running view). An unknown
 *  holder reads `training.busy.unknown`, never a raw code. */
export function busyKey(state: LearningState): StringKey | null {
  const job = state.running_job;
  if (job === null || job === undefined || job === "learning") {
    return null;
  }
  return BUSY_KEYS[job] ?? "training.busy.unknown";
}

/** The visible disabled reason under a blocked Start / Run-validation control
 *  (S53 "Busy" and "Idle, offline"; S57). Only another job holding the shared
 *  slot earns the busy sentence; while offline the description stays empty,
 *  because the root offline banner explains the cause — neither a sighted nor a
 *  screen-reader user is told to wait for a job that does not exist. `null`
 *  means "render no description line at all". */
export function blockedReasonKey(
  state: LearningState | null | undefined,
  offline: boolean,
): StringKey | null {
  if (offline) {
    return null;
  }
  const job = state?.running_job;
  return job === null || job === undefined ? null : "training.reason.busy";
}

// --- The refusal mapping (D-10, D-16; UI-SPEC S54) --------------------------

/** Map a start-refusal code to its sentence and next action. The closed
 *  `_learn_code` vocabulary of the server; only the integer `days_remaining` is
 *  forwarded as the `.one`/`.other` count. Any other code prints the unknown
 *  sentence with its `{code}` and no action — a hostile string never reaches the
 *  UI as prose (T-20-17), and `KNOWN_LEARN_REFUSAL_CODES` pins the vocabulary. */
export function refusalView(
  code: string | null | undefined,
  daysRemaining: number | null | undefined,
  lang: Lang,
): RefusalView {
  switch (code) {
    case "no_endpoint":
      return {
        text: t(lang, "training.refused.no_endpoint"),
        actionLabel: "training.action.llm",
        target: "settings-llm",
      };
    case "no_consent":
      // Retargeted to the panel's own consent block (Plan 22-08, S81, D-16): the
      // grant lives in the LLM card's consent block below, so the answer never
      // leaves the panel.
      return {
        text: t(lang, "training.refused.no_consent"),
        actionLabel: "training.action.consent",
        target: "settings-consent",
      };
    case "cap_reached":
      // Retargeted to the panel's own limits card (Plan 22-05, A-9, S81): the card
      // below is where a limit is raised, so the answer never leaves the panel.
      return {
        text: t(lang, "training.refused.cap_reached"),
        actionLabel: "training.action.budget",
        target: "settings-budget",
      };
    case "insufficient_data": {
      const days = Number(daysRemaining);
      const text =
        daysRemaining === null ||
        daysRemaining === undefined ||
        !Number.isFinite(days)
          ? t(lang, "training.refused.insufficient_data.other", {
              n: t(lang, "common.na"),
            })
          : tn(lang, "training.refused.insufficient_data", days);
      return { text, actionLabel: null, target: null };
    }
    case "interval_assumed":
      return {
        text: t(lang, "training.refused.interval_assumed"),
        actionLabel: null,
        target: null,
      };
    case "already_running":
      return {
        text: t(lang, "training.refused.already_running"),
        actionLabel: null,
        target: null,
      };
    default:
      return {
        text: t(lang, "training.refused.unknown", {
          code: code === null || code === undefined ? "unknown" : code,
        }),
        actionLabel: null,
        target: null,
      };
  }
}

/** The toast key for a `learning/cancel` answer (D-37): a real cancel, an armed
 *  cancel on a still-pending start, or nothing to cancel. */
export function cancelToastKey(answer: {
  cancelled: boolean;
  requested: boolean;
}): StringKey {
  if (answer.cancelled) {
    return "training.toast.cancelled";
  }
  if (answer.requested) {
    return "training.toast.cancel_requested";
  }
  return "training.toast.nothing_to_cancel";
}

// --- History and summary cells (D-19..D-23) ---------------------------------

const OUTCOME_KEYS: Record<string, StringKey> = {
  success: "training.outcome.success",
  failed: "training.outcome.failed",
  capped: "training.outcome.capped",
  cancelled: "training.outcome.cancelled",
};

/** The outcome word key, or null for an unknown code. The persisted `stopped`,
 *  `interrupted` and a record still `running` at startup all read `interrupted`
 *  (D-21; the server folds `stopped` in, this also covers a stale record). */
export function outcomeKey(
  outcome: string | null | undefined,
): StringKey | null {
  if (outcome === "stopped" || outcome === "interrupted" || outcome === "running") {
    return "training.outcome.interrupted";
  }
  if (outcome === null || outcome === undefined) {
    return null;
  }
  return OUTCOME_KEYS[outcome] ?? null;
}

/** The visible outcome word, or `common.na` for an unknown code (D-21). */
export function outcomeText(
  outcome: string | null | undefined,
  lang: Lang,
): string {
  const key = outcomeKey(outcome);
  return key === null ? t(lang, "common.na") : t(lang, key);
}

const TRIGGER_KEYS: Record<string, StringKey> = {
  schedule: "training.trigger.schedule",
  button: "training.trigger.button",
  service: "training.trigger.service",
  panel: "training.trigger.panel",
};

/** The visible trigger word, or `common.na` for an unknown code (D-20). */
export function triggerText(
  trigger: string | null | undefined,
  lang: Lang,
): string {
  const key =
    trigger === null || trigger === undefined ? undefined : TRIGGER_KEYS[trigger];
  return t(lang, key ?? "common.na");
}

/** The Tokens cell: the input+output total through `formatCount`, prefixed `~`
 *  when the run is estimated, with a title naming both figures. When either
 *  token figure is null (an uncleanly interrupted run) the cell reads
 *  `common.na` with **no** title, never `0`. */
export function tokenCell(
  record: LearningRunRecord,
  lang: Lang,
): TrainingCell {
  if (record.in_tokens === null || record.out_tokens === null) {
    return { text: t(lang, "common.na"), title: null };
  }
  const total = record.in_tokens + record.out_tokens;
  const count = formatCount(lang, total) ?? t(lang, "common.na");
  const inText = formatCount(lang, record.in_tokens) ?? t(lang, "common.na");
  const outText = formatCount(lang, record.out_tokens) ?? t(lang, "common.na");
  const title = t(
    lang,
    record.estimated ? "training.tokens.title_est" : "training.tokens.title",
    { in: inText, out: outText },
  );
  return { text: record.estimated ? `~${count}` : count, title };
}

/** The Cost cell: `formatCost` (a bare number, no currency), prefixed `~` when
 *  the run is estimated (D-23). A null cost reads the em dash with the "Set both
 *  prices" title. */
export function costCell(record: LearningRunRecord, lang: Lang): TrainingCell {
  const text = formatCost(lang, record.cost);
  if (
    record.cost === null ||
    record.cost === undefined ||
    !Number.isFinite(record.cost)
  ) {
    return { text, title: t(lang, "training.cost.unset") };
  }
  const title = t(
    lang,
    record.estimated ? "training.cost.title_est" : "training.cost.title",
  );
  return { text: record.estimated ? `~${text}` : text, title };
}

/** The Started cell: `formatWhen` in the Home Assistant zone, with a title
 *  naming the start and (when there is one) the end. */
export function whenCell(
  record: LearningRunRecord,
  lang: Lang,
  tz: string,
): TrainingCell {
  if (record.started_ms === null || record.started_ms === undefined) {
    return { text: t(lang, "common.na"), title: null };
  }
  const start = formatWhen(record.started_ms, tz, lang) ?? t(lang, "common.na");
  if (record.ended_ms === null || record.ended_ms === undefined) {
    return {
      text: start,
      title: t(lang, "training.when.title_open", { start }),
    };
  }
  const end = formatWhen(record.ended_ms, tz, lang) ?? t(lang, "common.na");
  return { text: start, title: t(lang, "training.when.title", { start, end }) };
}

/** The Duration cell: the start-to-end span through `formatDuration`, or
 *  `common.na` when the run has no end (an interrupted run; D-19). */
export function durationText(record: LearningRunRecord, lang: Lang): string {
  if (
    record.started_ms === null ||
    record.started_ms === undefined ||
    record.ended_ms === null ||
    record.ended_ms === undefined
  ) {
    return t(lang, "common.na");
  }
  const seconds = (record.ended_ms - record.started_ms) / 1000;
  return formatDuration(seconds) ?? t(lang, "common.na");
}

/** The note under card 2 by outcome, or null (no note for `success` or an
 *  unknown code; UI-SPEC S56). */
export function lastRunNoteKey(
  outcome: string | null | undefined,
): StringKey | null {
  switch (outcome) {
    case "failed":
      return "training.last.note.failed";
    case "capped":
      return "training.last.note.capped";
    case "cancelled":
      return "training.last.note.cancelled";
    case "stopped":
    case "interrupted":
    case "running":
      return "training.last.note.interrupted";
    default:
      return null;
  }
}

/** True when `code` is one of the closed server refusal codes (re-exported for
 *  callers that want to distinguish a typed refusal from an unknown one). */
export function isKnownLearnRefusalCode(code: string | null | undefined): boolean {
  return code !== null && code !== undefined && KNOWN_LEARN_REFUSAL_CODES.includes(code);
}

// --- The validation card (D-24..D-26; UI-SPEC S57) --------------------------

/** The validation card's chip, body line, "Report from" text and whether the
 *  Open-report control shows (UI-SPEC S57, D-24). */
export interface ValidationCardView {
  chipText: string;
  bodyText: string;
  /** The `report.run_at` text when the report carries a `generated_ms`, else null. */
  reportWhen: string | null;
  showOpen: boolean;
}

/** The report's body line, composed exactly like `pg-validation-report` (D-24):
 *  the reason sentence for `refused` (through the shared `reportReasonText`),
 *  the counts for `not_passed` / `passed`. `none` never reaches here (the card
 *  reads `training.validation.none` instead). */
function reportBodyText(lang: Lang, report: ReportView): string {
  const na = t(lang, "common.na");
  if (report.state === "refused") {
    return t(lang, reportBodyKey("refused"), {
      reason: reportReasonText(lang, report.reason, report.thresholds),
    });
  }
  if (report.state === "not_passed") {
    return t(lang, reportBodyKey("not_passed"), { n: report.measured ?? na });
  }
  if (report.state === "passed") {
    return t(lang, reportBodyKey("passed"), {
      n: report.measured ?? na,
      p: report.passed ?? na,
    });
  }
  return t(lang, "training.validation.none");
}

/** Build the S57 validation card from the latest report and the last failure.
 *
 *  A failure takes the chip (`training.validation.chip.failed`): with a kept
 *  report (any state but none) the body is `training.validation.failed` with the
 *  code and the report's time (its `generated_ms` or `common.na`), and the report
 *  stays reachable (`showOpen` true); with a null report or a `none` state it is
 *  `training.validation.failed_nokeep` and nothing can be opened. Without a
 *  failure the chip is `reportChipKey(state)` and the body the shared report
 *  wording (`training.validation.none` for none). No percentage is ever produced
 *  (the card shows counts, never the report's percentage fields). An absent
 *  `report` or `lastFailure` is treated as missing, never as a throw. */
export function validationCardView(
  lang: Lang,
  tz: string,
  report: ReportView | null,
  lastFailure: { code: string; at_ms: number } | null | undefined,
): ValidationCardView {
  const reportWhen =
    report !== null && report.generated_ms !== null
      ? t(lang, "report.run_at", {
          when:
            formatWhen(report.generated_ms, tz, lang) ?? t(lang, "common.na"),
        })
      : null;

  if (lastFailure !== null && lastFailure !== undefined) {
    const chipText = t(lang, "training.validation.chip.failed");
    if (report === null || report.state === "none") {
      return {
        chipText,
        bodyText: t(lang, "training.validation.failed_nokeep", {
          code: lastFailure.code,
        }),
        reportWhen: null,
        showOpen: false,
      };
    }
    return {
      chipText,
      bodyText: t(lang, "training.validation.failed", {
        code: lastFailure.code,
        when: formatWhen(report.generated_ms, tz, lang) ?? t(lang, "common.na"),
      }),
      reportWhen,
      showOpen: true,
    };
  }

  if (report === null || report.state === "none") {
    return {
      chipText: t(lang, reportChipKey("none")),
      bodyText: t(lang, "training.validation.none"),
      reportWhen: null,
      showOpen: false,
    };
  }

  return {
    chipText: t(lang, reportChipKey(report.state)),
    bodyText: reportBodyText(lang, report),
    reportWhen,
    showOpen: true,
  };
}

// --- The latest-wins read sequence (review OpenCode MEDIUM L734) --------------

/** A monotonic latest-wins guard for the tab's state reads.
 *
 *  Every full read (`_read`, the first read and each Refresh) claims a ticket with
 *  `start()`. A write handler (Start, Run validation, Cancel) or the poller that
 *  applies an authoritative state calls `supersede()`, which invalidates every
 *  ticket issued before it: a read that resolves after that write or poll applies
 *  nothing, so an older Refresh cannot overwrite the newer state — e.g. restoring
 *  the idle Start button while a run is active (review OpenCode MEDIUM L734,
 *  round 2 L354). */
export interface ReadSequence {
  /** Claim the next ticket for a full read. */
  start(): number;
  /** Invalidate every ticket issued before this call. */
  supersede(): void;
  /** True while nothing has superseded the sequence since `ticket` was issued. */
  isCurrent(ticket: number): boolean;
}

/** Build a {@link ReadSequence} (framework-free, so `node --test` can drive it). */
export function createReadSequence(): ReadSequence {
  let seq = 0;
  return {
    start(): number {
      return (seq += 1);
    },
    supersede(): void {
      seq += 1;
    },
    isCurrent(ticket: number): boolean {
      return ticket === seq;
    },
  };
}

// --- The poller (D-05, D-29, D-37) ------------------------------------------

/** The injected dependencies of the poller, so a fake clock and a stub read can
 *  drive it under `node --test`. */
export interface TrainingPollerOptions {
  read: () => Promise<LearningState>;
  setTimeout: (fn: () => void, ms: number) => number;
  clearTimeout: (id: number) => void;
  visible: () => boolean;
  connected: () => boolean;
  onState: (state: LearningState) => void;
  onEnded: (job: string) => void;
}

/** The poller's handle (UI-SPEC S53 poll). */
export interface TrainingPoller {
  start(state: LearningState): void;
  update(state: LearningState): void;
  visibilityChanged(): void;
  stop(): void;
}

/** A framework-free 3 s poller with injected timers.
 *
 *  It reads every `TRAINING_POLL_MS` only while `activeJob` is set, the
 *  connection is up and the page is visible (D-05, D-29, D-37); it reads at once
 *  when the page becomes visible again; a failed read keeps the last state and
 *  raises nothing. Whenever an applied read shows an `activeJob` different from
 *  the last non-null one seen it calls `onEnded(previousJob)` once and keeps
 *  polling while the new job is set (a run that hands straight over to
 *  validation, refit or evidence between two ticks still reports its ending). A
 *  read showing `activeJob` null calls `onEnded` once and stops. A slower older
 *  read never overwrites a newer one (latest-read-wins by sequence number). */
export function createTrainingPoller(
  options: TrainingPollerOptions,
): TrainingPoller {
  const {
    read,
    setTimeout: setTimer,
    clearTimeout: clearTimer,
    visible,
    connected,
    onState,
    onEnded,
  } = options;
  let timer: number | null = null;
  let lastState: LearningState | null = null;
  let lastJob: string | null = null;
  let seq = 0;
  let stopped = false;

  function clear(): void {
    if (timer !== null) {
      clearTimer(timer);
      timer = null;
    }
  }

  function schedule(): void {
    clear();
    timer = setTimer(() => {
      void tick();
    }, TRAINING_POLL_MS);
  }

  function scheduleIfActive(): void {
    if (stopped) {
      clear();
      return;
    }
    if (
      lastState === null ||
      activeJob(lastState) === null ||
      !connected() ||
      !visible()
    ) {
      clear();
      return;
    }
    schedule();
  }

  function apply(state: LearningState): void {
    const job = activeJob(state);
    lastState = state;
    if (job !== lastJob) {
      if (lastJob !== null) {
        onEnded(lastJob);
      }
      lastJob = job;
    }
    scheduleIfActive();
  }

  async function tick(): Promise<void> {
    clear();
    const mySeq = (seq += 1);
    let state: LearningState;
    try {
      state = await read();
    } catch {
      if (mySeq === seq) {
        scheduleIfActive();
      }
      return;
    }
    if (mySeq !== seq) {
      return;
    }
    onState(state);
    apply(state);
  }

  return {
    start(state: LearningState): void {
      stopped = false;
      lastState = state;
      lastJob = activeJob(state);
      scheduleIfActive();
    },
    update(state: LearningState): void {
      if (stopped) {
        return;
      }
      // A newer authoritative state (a write handler's answer or a Refresh)
      // invalidates every in-flight tick: bumping `seq` makes an older poll read
      // that resolves later drop out (it would otherwise pass `mySeq === seq`,
      // overwrite this state through `onState`, regress `lastJob` — resurrecting
      // a job that just ended and restarting the poll — and fire a second
      // `onEnded`). The reschedule below keeps the poll alive from the new state.
      seq += 1;
      apply(state);
    },
    visibilityChanged(): void {
      if (stopped) {
        return;
      }
      if (
        visible() &&
        connected() &&
        lastState !== null &&
        activeJob(lastState) !== null
      ) {
        void tick();
      }
    },
    stop(): void {
      stopped = true;
      seq += 1;
      clear();
    },
  };
}
