// node:test suite for the pure Training view model and its string table
// (Phase 20; D-05, D-10, D-13..D-23, D-29, D-30, D-37; UI-SPEC S53-S59).
//
// Block 1 (Task 1): the en/de Training strings and their closed sets. The
// view-model and poller block that exercises `lib/training-view.ts` follows in
// Task 2 (below the marker), so this file imports no Lit and no DOM at any point
// (D-14: the whole view model is a node:test target).
import { test } from "node:test";
import assert from "node:assert/strict";

import { en } from "../src/i18n/en.ts";
import { de } from "../src/i18n/de.ts";
import {
  TRAINING_POLL_MS,
  activeJob,
  blockedReasonKey,
  busyKey,
  cancelToastKey,
  cardRows,
  costCell,
  createReadSequence,
  createTrainingPoller,
  durationText,
  lastRunNoteKey,
  nextRunText,
  outcomeText,
  refusalView,
  rowOneValue,
  shouldPollTraining,
  tokenCell,
  trainingCardState,
  triggerText,
  validationCardView,
  whenCell,
  type TrainingCell,
} from "../src/lib/training-view.ts";
import type { LearningRunRecord, LearningState, ReportView } from "../src/lib/api.ts";
import { reportReasonText } from "../src/lib/devices-view.ts";
import { t } from "../src/lib/i18n.ts";

type Table = Record<string, string | undefined>;

const TABLES: [string, Table][] = [
  ["en", en as Table],
  ["de", de as Table],
];

/** Every `training.*` entry of a table, as [key, text]. */
function trainingEntries(table: Table): [string, string][] {
  return Object.entries(table).filter(
    ([key, text]) => key.startsWith("training.") && typeof text === "string",
  ) as [string, string][];
}

test("no Training string carries a percent, a time remaining or a currency symbol", () => {
  // UI-SPEC S53/S58 copy rule, matrix 97 and 114: the tab never shows a
  // percentage, a time remaining ("remaining", "left") or a currency symbol.
  const forbidden = /%|\bremaining\b|\bleft\b/iu;
  const currency = /[$€£¥]/u;
  for (const [lang, table] of TABLES) {
    for (const [key, text] of trainingEntries(table)) {
      assert.ok(
        !forbidden.test(text),
        `${lang} ${key} carries a percent or a time remaining: ${text}`,
      );
      assert.ok(
        !currency.test(text),
        `${lang} ${key} carries a currency symbol: ${text}`,
      );
    }
  }
});

test("the closed Training sets hold exactly their own keys", () => {
  for (const [lang, table] of TABLES) {
    const keys = Object.keys(table);
    const count = (prefix: string): number =>
      keys.filter((key) => key.startsWith(prefix)).length;
    assert.equal(count("training.stage."), 5, `${lang} stage keys`);
    assert.equal(count("training.outcome."), 5, `${lang} outcome keys`);
    assert.equal(count("training.trigger."), 4, `${lang} trigger keys`);
    assert.equal(count("training.busy."), 7, `${lang} busy keys`);
  }
});

test("every refusal base of the closed vocabulary exists in both languages", () => {
  const bases = [
    "training.refused.no_endpoint",
    "training.refused.no_consent",
    "training.refused.insufficient_data.one",
    "training.refused.insufficient_data.other",
    "training.refused.interval_assumed",
    "training.refused.already_running",
    "training.refused.cap_reached",
    "training.refused.unknown",
  ];
  for (const [lang, table] of TABLES) {
    for (const key of bases) {
      assert.equal(typeof table[key], "string", `${lang} missing ${key}`);
    }
  }
});

test("tab.training exists in both languages", () => {
  assert.equal(typeof (en as Table)["tab.training"], "string");
  assert.equal(typeof (de as Table)["tab.training"], "string");
});

test("the three cancel toasts exist in both languages with three different texts", () => {
  // D-37: the cancel answer has three outcomes, each with its own toast.
  const keys = [
    "training.toast.cancelled",
    "training.toast.cancel_requested",
    "training.toast.nothing_to_cancel",
  ] as const;
  for (const [lang, table] of TABLES) {
    const texts = keys.map((key) => table[key]);
    keys.forEach((key, index) => {
      assert.equal(typeof texts[index], "string", `${lang} missing ${key}`);
    });
    assert.equal(new Set(texts).size, 3, `${lang} cancel toasts must differ`);
  }
});

// ===========================================================================
// Block 2 (Task 2): the pure view model and poller (D-05, D-14, D-15,
// D-17..D-23, D-29, D-30, D-37; UI-SPEC S53-S59).

const TZ = "Europe/Berlin";

function run(over: Partial<LearningRunRecord> = {}): LearningRunRecord {
  return {
    id: "run-1",
    started_ms: Date.UTC(2026, 11, 14, 10, 0),
    ended_ms: Date.UTC(2026, 11, 14, 10, 5),
    trigger: "schedule",
    outcome: "success",
    candidates: 3,
    in_tokens: 8000,
    out_tokens: 4340,
    estimated: false,
    cost: 0.42,
    ...over,
  };
}

function state(over: Partial<LearningState> = {}): LearningState {
  return {
    running_job: null,
    cancelling: false,
    run: null,
    month: { in_tokens: 0, out_tokens: 0, in_cap: 100000, out_cap: 100000 },
    ...over,
  };
}

function progress(
  over: Partial<NonNullable<LearningState["run"]>> = {},
): NonNullable<LearningState["run"]> {
  return {
    stage: "prepare",
    round: null,
    started_ms: Date.UTC(2026, 11, 14, 10, 0),
    elapsed_s: 252,
    in_tokens: 100,
    out_tokens: 50,
    in_cap: 1000,
    out_cap: 1000,
    ...over,
  };
}

// --- State derivation -------------------------------------------------------

test("activeJob is running_job, or learning while an armed cancel waits (D-37)", () => {
  assert.equal(activeJob(state({ running_job: "refit" })), "refit");
  assert.equal(activeJob(state({ running_job: "learning" })), "learning");
  assert.equal(activeJob(state({ running_job: null, cancelling: true })), "learning");
  assert.equal(activeJob(state({ running_job: null, cancelling: false })), null);
  assert.equal(activeJob(null), null);
});

test("trainingCardState follows cancelling > running > busy > idle", () => {
  assert.equal(
    trainingCardState(state({ cancelling: true, running_job: "learning" })),
    "cancelling",
  );
  assert.equal(
    trainingCardState(state({ cancelling: true, running_job: null, run: null })),
    "cancelling",
  );
  assert.equal(trainingCardState(state({ running_job: "learning" })), "running");
  assert.equal(trainingCardState(state({ running_job: "backfill" })), "busy");
  assert.equal(trainingCardState(state({ running_job: null })), "idle");
});

// --- The four rows of card 1 ------------------------------------------------

test("cardRows always returns exactly four rows, with the S53 term keys", () => {
  const idle = cardRows(state(), "en", TZ);
  assert.deepEqual(idle.map((r) => r.term), [
    "training.row.status",
    "training.row.next",
    "training.row.month_in",
    "training.row.month_out",
  ]);
  assert.equal(idle[0].value, t("en", "training.status.idle"));
  // Row 2 reads common.na until the schedule field exists (TRAIN-07, D-08).
  assert.equal(idle[1].value, t("en", "common.na"));

  const busy = cardRows(state({ running_job: "refit" }), "en", TZ);
  assert.equal(busy.length, 4);
  assert.equal(busy[0].value, t("en", "training.status.busy"));

  const running = cardRows(
    state({ running_job: "learning", run: progress({ stage: "check" }) }),
    "en",
    TZ,
  );
  assert.deepEqual(running.map((r) => r.term), [
    "training.row.stage",
    "training.row.elapsed",
    "training.row.run_in",
    "training.row.run_out",
  ]);
  assert.equal(running[0].value, t("en", "training.stage.check"));
  assert.equal(running[1].value, "4:12");
});

test("cardRows month and run token rows read '{used} of {cap}' with locale grouping", () => {
  const idle = cardRows(
    state({ month: { in_tokens: 12340, out_tokens: 999, in_cap: 100000, out_cap: 100000 } }),
    "en",
    TZ,
  );
  assert.equal(idle[2].value, "12,340 of 100,000");
  assert.equal(idle[3].value, "999 of 100,000");
  const de = cardRows(
    state({ month: { in_tokens: 12340, out_tokens: 0, in_cap: 100000, out_cap: 100000 } }),
    "de",
    TZ,
  );
  assert.equal(de[2].value, "12.340 von 100.000");
});

test("cardRows for the armed cancelling state returns the cancelling word and common.na", () => {
  const rows = cardRows(
    state({ cancelling: true, running_job: null, run: null }),
    "en",
    TZ,
  );
  assert.equal(rows.length, 4);
  assert.equal(rows[0].value, t("en", "training.status.cancelling"));
  assert.equal(rows[1].value, t("en", "common.na"));
  assert.equal(rows[2].value, t("en", "common.na"));
  assert.equal(rows[3].value, t("en", "common.na"));
});

// --- Row 1 (the stage word, D-17) -------------------------------------------

test("rowOneValue gives each stage its word and the cancelling state word", () => {
  assert.equal(
    rowOneValue(state({ running_job: "learning", run: progress({ stage: "prepare" }) }), "en"),
    t("en", "training.stage.prepare"),
  );
  assert.equal(
    rowOneValue(state({ running_job: "learning", run: progress({ stage: "ask", round: 3 }) }), "en"),
    "Asking the model, round 3",
  );
  assert.equal(
    rowOneValue(state({ running_job: "learning", run: progress({ stage: "check" }) }), "de"),
    t("de", "training.stage.check"),
  );
  assert.equal(
    rowOneValue(state({ cancelling: true, running_job: null, run: null }), "en"),
    t("en", "training.status.cancelling"),
  );
  // An unknown or missing stage prints common.na, never an internal name.
  assert.equal(
    rowOneValue(state({ running_job: "learning", run: progress({ stage: "extract" }) }), "en"),
    t("en", "common.na"),
  );
  assert.equal(rowOneValue(state(), "en"), t("en", "common.na"));
});

test("rowOneValue never prints 'of' and its outputs are one of the closed set", () => {
  const allowed = new Set([
    t("en", "training.stage.prepare"),
    t("en", "training.stage.check"),
    t("en", "training.stage.save"),
    t("en", "training.stage.final"),
    t("en", "common.na"),
    t("en", "training.status.cancelling"),
  ]);
  for (const round of [1, 2, 3]) {
    const ask = rowOneValue(
      state({ running_job: "learning", run: progress({ stage: "ask", round }) }),
      "en",
    );
    assert.ok(ask.startsWith("Asking the model, round "), ask);
    assert.ok(!ask.includes(" of"), ask);
    assert.ok(!allowed.has(ask), "the ask word carries its round");
  }
});

// --- The busy banner key (D-18) ---------------------------------------------

test("busyKey names the seven jobs, falls back to unknown and never fires for learning", () => {
  assert.equal(busyKey(state({ running_job: "backfill" })), "training.busy.backfill");
  assert.equal(busyKey(state({ running_job: "bundle" })), "training.busy.bundle");
  assert.equal(busyKey(state({ running_job: "validation" })), "training.busy.validation");
  assert.equal(busyKey(state({ running_job: "refit" })), "training.busy.refit");
  assert.equal(busyKey(state({ running_job: "rescore" })), "training.busy.rescore");
  assert.equal(busyKey(state({ running_job: "evidence" })), "training.busy.evidence");
  assert.equal(busyKey(state({ running_job: "mystery" })), "training.busy.unknown");
  assert.equal(busyKey(state({ running_job: "learning" })), null);
  assert.equal(busyKey(state({ running_job: null })), null);
});

test("blockedReasonKey is the busy sentence only for a held slot, never while offline (UI-REVIEW #2)", () => {
  assert.equal(
    blockedReasonKey(state({ running_job: "backfill" }), false),
    "training.reason.busy",
  );
  assert.equal(
    blockedReasonKey(state({ running_job: "validation" }), false),
    "training.reason.busy",
  );
  assert.equal(blockedReasonKey(state({ running_job: null }), false), null);
  // Offline wins: the description stays unchanged (empty) even while a job
  // holds the slot, because the offline banner explains the cause.
  assert.equal(blockedReasonKey(state({ running_job: "backfill" }), true), null);
  assert.equal(blockedReasonKey(state({ running_job: null }), true), null);
});

// --- The refusal mapping (D-10, D-16) ---------------------------------------

test("refusalView maps each code to its sentence, action key and target", () => {
  const noEndpoint = refusalView("no_endpoint", null, "en");
  assert.equal(noEndpoint.text, t("en", "training.refused.no_endpoint"));
  // Retargeted to the panel's own LLM card (Plan 22-06, S81): the endpoint is set
  // up in the card below, so the answer never leaves the panel.
  assert.equal(noEndpoint.actionLabel, "training.action.llm");
  assert.equal(noEndpoint.target, "settings-llm");

  const noConsent = refusalView("no_consent", null, "en");
  assert.equal(noConsent.text, t("en", "training.refused.no_consent"));
  // Retargeted to the panel's own consent block (Plan 22-08, S81): the grant lives
  // in the LLM card's consent block below, so the answer never leaves the panel.
  assert.equal(noConsent.actionLabel, "training.action.consent");
  assert.equal(noConsent.target, "settings-consent");

  // cap_reached now points at the panel's own limits card (Plan 22-05, A-9, S81):
  // the settings card below carries the raise-the-limits answer, never Configure.
  const cap = refusalView("cap_reached", null, "en");
  assert.equal(cap.text, t("en", "training.refused.cap_reached"));
  assert.equal(cap.actionLabel, "training.action.budget");
  assert.equal(cap.target, "settings-budget");

  const running = refusalView("already_running", null, "en");
  assert.equal(running.text, t("en", "training.refused.already_running"));
  assert.equal(running.actionLabel, null);
  assert.equal(running.target, null);
});

test("the changed cap_reached and capped copy point at the limits card, never Configure", () => {
  const strings = [
    en["training.refused.cap_reached"],
    en["training.last.note.capped"],
    de["training.refused.cap_reached"],
    de["training.last.note.capped"],
  ];
  for (const text of strings) {
    assert.ok(
      !/configure|konfiguration/i.test(text),
      `no Configure mention in: ${text}`,
    );
  }
  assert.equal(en["training.action.budget"], "Open limits");
  assert.equal(de["training.action.budget"], "Limits öffnen");
});

test("refusalView picks the insufficient_data plural and prints common.na for a missing count", () => {
  assert.equal(
    refusalView("insufficient_data", 1, "en").text,
    t("en", "training.refused.insufficient_data.one", { n: 1 }),
  );
  assert.equal(
    refusalView("insufficient_data", 5, "en").text,
    t("en", "training.refused.insufficient_data.other", { n: 5 }),
  );
  const missing = refusalView("insufficient_data", undefined, "en");
  assert.ok(missing.text.includes(t("en", "common.na")), missing.text);
  assert.equal(missing.actionLabel, null);
  assert.equal(missing.target, null);
});

test("refusalView names interval_assumed with its own sentence and no action", () => {
  for (const lang of ["en", "de"] as const) {
    const view = refusalView("interval_assumed", null, lang);
    assert.equal(view.text, t(lang, "training.refused.interval_assumed"));
    assert.notEqual(
      view.text,
      t(lang, "training.refused.unknown", { code: "interval_assumed" }),
    );
    assert.equal(view.actionLabel, null);
    assert.equal(view.target, null);
  }
});

test("refusalView shows an unknown code only as the {code} placeholder and no action", () => {
  const unknown = refusalView("weird_code", null, "en");
  assert.equal(unknown.text, t("en", "training.refused.unknown", { code: "weird_code" }));
  assert.ok(unknown.text.includes("weird_code"));
  assert.equal(unknown.actionLabel, null);
  assert.equal(unknown.target, null);
  // A missing code never reaches the output as raw prose.
  const none = refusalView(null, null, "en");
  assert.ok(none.text.includes("unknown"));
});

// --- History cells (D-19..D-23) ---------------------------------------------

test("outcomeText folds stopped, interrupted and running into Interrupted", () => {
  assert.equal(outcomeText("success", "en"), t("en", "training.outcome.success"));
  assert.equal(outcomeText("capped", "en"), t("en", "training.outcome.capped"));
  assert.equal(outcomeText("cancelled", "en"), t("en", "training.outcome.cancelled"));
  assert.equal(outcomeText("failed", "en"), t("en", "training.outcome.failed"));
  for (const code of ["interrupted", "stopped", "running"]) {
    assert.equal(outcomeText(code, "en"), t("en", "training.outcome.interrupted"), code);
  }
  assert.equal(outcomeText("mystery", "en"), t("en", "common.na"));
  assert.equal(outcomeText(null, "en"), t("en", "common.na"));
});

test("triggerText names the four triggers and common.na for anything else", () => {
  assert.equal(triggerText("schedule", "en"), t("en", "training.trigger.schedule"));
  assert.equal(triggerText("button", "en"), t("en", "training.trigger.button"));
  assert.equal(triggerText("service", "en"), t("en", "training.trigger.service"));
  assert.equal(triggerText("panel", "en"), t("en", "training.trigger.panel"));
  assert.equal(triggerText("mystery", "en"), t("en", "common.na"));
});

test("tokenCell totals input and output, marks an estimate with a tilde and a title", () => {
  const plain = tokenCell(run({ in_tokens: 8000, out_tokens: 4340, estimated: false }), "en");
  assert.equal(plain.text, "12,340");
  assert.ok(plain.title !== null && !plain.title.includes("Estimated"));

  const estEn = tokenCell(run({ in_tokens: 8000, out_tokens: 4340, estimated: true }), "en");
  assert.equal(estEn.text, "~12,340");
  assert.ok(estEn.title !== null && estEn.title.includes("Estimated"));

  const estDe = tokenCell(run({ in_tokens: 8000, out_tokens: 4340, estimated: true }), "de");
  assert.equal(estDe.text, "~12.340");
});

test("tokenCell returns common.na and no title when either token figure is null", () => {
  for (const estimated of [false, true]) {
    const cell = tokenCell(
      run({ in_tokens: null, out_tokens: 4340, estimated }),
      "en",
    );
    assert.equal(cell.text, t("en", "common.na"));
    assert.equal(cell.title, null);
    const other = tokenCell(
      run({ in_tokens: 8000, out_tokens: null, estimated }),
      "en",
    );
    assert.equal(other.text, t("en", "common.na"));
    assert.equal(other.title, null);
  }
});

test("costCell prints the figure, a tilde when estimated and the unset title on a dash", () => {
  const plain = costCell(run({ cost: 0.42, estimated: false }), "en");
  assert.equal(plain.text, "0.42");
  const est = costCell(run({ cost: 0.42, estimated: true }), "en");
  assert.equal(est.text, "~0.42");
  assert.ok(est.title !== null && est.title.includes("Estimated"));
  const none = costCell(run({ cost: null }), "en");
  assert.equal(none.text, "\u2014");
  assert.equal(none.title, t("en", "training.cost.unset"));
  const de = costCell(run({ cost: 0.42, estimated: false }), "de");
  assert.equal(de.text, "0,42");
});

const cellSample: TrainingCell = { text: "x", title: null };
assert.equal(typeof cellSample.text, "string");

test("whenCell stamps start in the HA zone and titles the start and end", () => {  const r = run({
    started_ms: Date.UTC(2026, 11, 14, 9, 0),
    ended_ms: Date.UTC(2026, 11, 14, 9, 5),
  });
  const closed = whenCell(r, "en", TZ);
  assert.equal(closed.text, "Mon 2026-12-14 10:00");
  assert.ok(closed.title !== null && closed.title.includes("10:00") && closed.title.includes("10:05"));

  const open = whenCell(run({ ended_ms: null }), "en", TZ);
  assert.ok(open.title !== null && open.title.startsWith("Started "));
  assert.ok(!open.title.includes("ended"));
});

test("durationText is the start-to-end span or common.na without an end", () => {
  assert.equal(durationText(run({ started_ms: 0, ended_ms: 300_000 }), "en"), "5 min");
  assert.equal(durationText(run({ ended_ms: null }), "en"), t("en", "common.na"));
});

test("lastRunNoteKey names the note per outcome, none for success", () => {
  assert.equal(lastRunNoteKey("failed"), "training.last.note.failed");
  assert.equal(lastRunNoteKey("capped"), "training.last.note.capped");
  assert.equal(lastRunNoteKey("cancelled"), "training.last.note.cancelled");
  for (const code of ["interrupted", "stopped", "running"]) {
    assert.equal(lastRunNoteKey(code), "training.last.note.interrupted", code);
  }
  assert.equal(lastRunNoteKey("success"), null);
  assert.equal(lastRunNoteKey("mystery"), null);
});

// --- shouldPollTraining -----------------------------------------------------

test("shouldPollTraining is true only for an active job on a visible, connected tab", () => {
  assert.equal(shouldPollTraining(state({ running_job: "learning" }), true, true), true);
  assert.equal(shouldPollTraining(state({ cancelling: true, running_job: null }), true, true), true);
  assert.equal(shouldPollTraining(state({ running_job: "learning" }), false, true), false);
  assert.equal(shouldPollTraining(state({ running_job: "learning" }), true, false), false);
  assert.equal(shouldPollTraining(state({ running_job: null }), true, true), false);
});

// --- The poller (D-05, D-29, D-37) ------------------------------------------

/** A fake clock whose scheduled callbacks the test fires by hand. */
function fakeClock() {
  let nextId = 1;
  const scheduled = new Map<number, () => void>();
  return {
    setTimeout(fn: () => void, _ms: number): number {
      const id = nextId++;
      scheduled.set(id, fn);
      return id;
    },
    clearTimeout(id: number): void {
      scheduled.delete(id);
    },
    pending: (): number => scheduled.size,
    runAll(): void {
      const callbacks = [...scheduled.values()];
      scheduled.clear();
      for (const fn of callbacks) {
        fn();
      }
    },
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

/** Let the poller's awaited reads settle. */
function flush(): Promise<void> {
  return new Promise((resolve) => setImmediate(resolve));
}

function harness(
  read: () => Promise<LearningState>,
  opts: { visible?: boolean; connected?: boolean } = {},
) {
  const clock = fakeClock();
  let isVisible = opts.visible ?? true;
  let isConnected = opts.connected ?? true;
  const seen: LearningState[] = [];
  const ended: string[] = [];
  const poller = createTrainingPoller({
    read,
    setTimeout: clock.setTimeout,
    clearTimeout: clock.clearTimeout,
    visible: () => isVisible,
    connected: () => isConnected,
    onState: (s) => seen.push(s),
    onEnded: (job) => ended.push(job),
  });
  return {
    poller,
    clock,
    seen,
    ended,
    setVisible: (v: boolean) => {
      isVisible = v;
    },
    setConnected: (c: boolean) => {
      isConnected = c;
    },
  };
}

test("the poller runs no timer while idle, hidden, offline or stopped", () => {
  const idle = harness(async () => state());
  idle.poller.start(state());
  assert.equal(idle.clock.pending(), 0);

  const hidden = harness(async () => state(), { visible: false });
  hidden.poller.start(state({ running_job: "learning" }));
  assert.equal(hidden.clock.pending(), 0);

  const offline = harness(async () => state(), { connected: false });
  offline.poller.start(state({ running_job: "learning" }));
  assert.equal(offline.clock.pending(), 0);

  const running = harness(async () => state({ running_job: "learning" }));
  running.poller.start(state({ running_job: "learning" }));
  assert.equal(running.clock.pending(), 1);
  running.poller.stop();
  assert.equal(running.clock.pending(), 0);
});

test("the poller reads at TRAINING_POLL_MS steps while a job runs", async () => {
  assert.equal(TRAINING_POLL_MS, 3000);
  let reads = 0;
  const h = harness(async () => {
    reads += 1;
    return state({ running_job: "learning" });
  });
  h.poller.start(state({ running_job: "learning" }));
  assert.equal(h.clock.pending(), 1);
  h.clock.runAll();
  await flush();
  assert.equal(reads, 1);
  assert.equal(h.clock.pending(), 1);
  h.clock.runAll();
  await flush();
  assert.equal(reads, 2);
  h.poller.stop();
  assert.equal(h.clock.pending(), 0);
});

test("the poller reads at once when the page becomes visible again", async () => {
  let reads = 0;
  const h = harness(async () => {
    reads += 1;
    return state({ running_job: "learning" });
  }, { visible: false });
  h.poller.start(state({ running_job: "learning" }));
  assert.equal(h.clock.pending(), 0);
  h.setVisible(true);
  h.poller.visibilityChanged();
  await flush();
  assert.equal(reads, 1);
  assert.equal(h.clock.pending(), 1);
  h.poller.stop();
});

test("a failed read keeps the last state and reschedules", async () => {
  let reads = 0;
  const h = harness(async () => {
    reads += 1;
    if (reads === 1) {
      throw new Error("transient");
    }
    return state({ running_job: "learning" });
  });
  h.poller.start(state({ running_job: "learning" }));
  h.clock.runAll();
  await flush();
  assert.equal(h.seen.length, 0, "a failed read raises nothing");
  assert.equal(h.clock.pending(), 1, "still polling");
  h.clock.runAll();
  await flush();
  assert.equal(h.seen.length, 1);
  h.poller.stop();
});

test("the read that shows the job gone calls onEnded once and leaves no timer", async () => {
  let reads = 0;
  const h = harness(async () => {
    reads += 1;
    return reads === 1 ? state({ running_job: "learning" }) : state();
  });
  h.poller.start(state({ running_job: "learning" }));
  h.clock.runAll();
  await flush();
  assert.deepEqual(h.ended, []);
  h.clock.runAll();
  await flush();
  assert.deepEqual(h.ended, ["learning"]);
  assert.equal(h.clock.pending(), 0);
});

test("the poller reports each job change once and keeps polling through a hand-over", async () => {
  const jobs = ["learning", "evidence", null];
  let reads = 0;
  const h = harness(async () => {
    const job = jobs[Math.min(reads, jobs.length - 1)];
    reads += 1;
    return state({ running_job: job });
  });
  h.poller.start(state({ running_job: "learning" }));
  h.clock.runAll();
  await flush();
  h.clock.runAll();
  await flush();
  assert.deepEqual(h.ended, ["learning"]);
  assert.equal(h.clock.pending(), 1, "still polling while evidence runs");
  h.clock.runAll();
  await flush();
  assert.deepEqual(h.ended, ["learning", "evidence"]);
  assert.equal(h.clock.pending(), 0);
});

test("a three-way hand-over reports three endings in order", async () => {
  const jobs = ["learning", "validation", "refit", null];
  let reads = 0;
  const h = harness(async () => {
    const job = jobs[Math.min(reads, jobs.length - 1)];
    reads += 1;
    return state({ running_job: job });
  });
  h.poller.start(state({ running_job: "learning" }));
  for (let i = 0; i < 4; i += 1) {
    h.clock.runAll();
    await flush();
  }
  assert.deepEqual(h.ended, ["learning", "validation", "refit"]);
  assert.equal(h.clock.pending(), 0);
});

test("the poller follows an armed cancel until its run has stopped (D-37)", async () => {
  const states = [
    state({ cancelling: true, running_job: null }),
    state({ cancelling: false, running_job: null }),
  ];
  let reads = 0;
  const h = harness(async () => {
    const s = states[Math.min(reads, states.length - 1)];
    reads += 1;
    return s;
  });
  h.poller.start(state({ cancelling: true, running_job: null }));
  assert.equal(h.clock.pending(), 1);
  h.clock.runAll();
  await flush();
  assert.equal(h.clock.pending(), 1, "still polling an armed cancel");
  assert.deepEqual(h.ended, []);
  h.clock.runAll();
  await flush();
  assert.deepEqual(h.ended, ["learning"]);
  assert.equal(h.clock.pending(), 0);
});

test("an older read resolving after a newer one is ignored", async () => {
  const first = deferred<LearningState>();
  const second = deferred<LearningState>();
  let reads = 0;
  const h = harness(() => {
    reads += 1;
    return reads === 1 ? first.promise : second.promise;
  });
  h.poller.start(state({ running_job: "learning" }));
  h.clock.runAll();
  await flush();
  h.setVisible(false);
  h.setVisible(true);
  h.poller.visibilityChanged();
  await flush();
  second.resolve(state({ running_job: "evidence" }));
  await flush();
  first.resolve(state({ running_job: "learning" }));
  await flush();
  assert.equal(h.seen.length, 1);
  assert.equal(h.seen[0].running_job, "evidence");
  assert.deepEqual(h.ended, ["learning"]);
  h.poller.stop();
});

test("update applies a new state and reschedules from it", async () => {
  const h = harness(async () => state({ running_job: "learning" }));
  h.poller.start(state());
  assert.equal(h.clock.pending(), 0);
  h.poller.update(state({ running_job: "learning" }));
  assert.equal(h.clock.pending(), 1);
  h.poller.stop();
});

test("update drops an in-flight older poll read (review OpenCode MEDIUM L734)", async () => {
  // A write handler (Start / Run validation / Cancel) or a Refresh applies a
  // newer state while a poll read is still in flight. Without a sequence bump
  // that older read resolves later, passes `mySeq === seq`, overwrites the newer
  // state through `onState` and regresses `lastJob`, so the panel shows the stale
  // job again and restarts a poll that had just ended.
  const slow = deferred<LearningState>();
  let reads = 0;
  const h = harness(() => {
    reads += 1;
    return reads === 1 ? slow.promise : Promise.resolve(state({ running_job: "evidence" }));
  });
  h.poller.start(state({ running_job: "learning" }));
  h.clock.runAll(); // the first tick: a run is going, its read hangs
  await flush();

  // A refresh/handler applies a newer state that has already ended the run.
  h.poller.update(state());
  assert.equal(h.clock.pending(), 0, "the timer is cleared while no job is active");

  // The stale read now resolves; it must be dropped, not applied.
  slow.resolve(state({ running_job: "learning" }));
  await flush();
  assert.equal(h.seen.length, 0, "the stale read never reaches onState");
  assert.equal(h.clock.pending(), 0, "the ended run is not resurrected into a poll");
  assert.deepEqual(h.ended, ["learning"], "the end is reported exactly once, by the update");

  h.poller.stop();
});

test("a Refresh resolving after a write applies nothing (review OpenCode MEDIUM round 2 L354)", async () => {
  // A Refresh started before Start / Run validation / Cancel can resolve afterward.
  // The tab applies every authoritative write (and poll) state through the same
  // sequence a full read claims, so the older Refresh response is dropped instead of
  // restoring e.g. the idle Start button while a run is active. Each write is driven
  // with a deferred response in turn.
  for (const write of ["Start", "Run validation", "Cancel"]) {
    const seq = createReadSequence();
    let shown = "idle";
    const pending = deferred<string>();
    // Mimic `_read()`: claim a ticket, await the deferred response, apply only while
    // the ticket is still current.
    const refresh = (async () => {
      const ticket = seq.start();
      const older = await pending.promise;
      if (seq.isCurrent(ticket)) {
        shown = older;
      }
    })();
    await flush();
    // Mimic a write handler: the authoritative answer supersedes, then applies.
    seq.supersede();
    shown = `${write}:running`;
    pending.resolve("stale-idle");
    await refresh;
    assert.equal(shown, `${write}:running`, `${write} keeps its newer state`);
  }
});

test("the read sequence drops only the tickets issued before a supersede", () => {
  const seq = createReadSequence();
  const first = seq.start(); // a Refresh claims ticket 1
  assert.equal(seq.isCurrent(first), true, "in flight");
  seq.supersede(); // a write handler or the poller applies an authoritative state
  assert.equal(seq.isCurrent(first), false, "the older Refresh is dropped");
  const second = seq.start(); // the next Refresh claims the newest ticket
  assert.equal(seq.isCurrent(second), true, "the newest read is current");
  assert.equal(seq.isCurrent(first), false, "the old ticket stays stale");
});

// ===========================================================================
// Block 3 (plan 20-08): row 2 of the idle/busy card and the validation card
// (TRAIN-07, TRAIN-08; D-08, D-15, D-24, D-25, D-26, D-34).

/** A zone that differs from the test process zone, so `tz` is proven honoured. */
const TOKYO = "Asia/Tokyo";

test("nextRunText stamps the next run in the HA zone, off, or common.na (TRAIN-07, D-08)", () => {
  const ms = Date.UTC(2026, 11, 14, 9, 0); // 18:00 in Asia/Tokyo
  assert.equal(
    nextRunText("en", TOKYO, { on: true, next_ms: ms }),
    "Mon 2026-12-14 18:00",
  );
  assert.equal(
    nextRunText("en", TOKYO, { on: false, next_ms: null }),
    t("en", "training.next.off"),
  );
  // On but with no instant reads common.na, never a blank or a raw figure.
  assert.equal(
    nextRunText("en", TOKYO, { on: true, next_ms: null }),
    t("en", "common.na"),
  );
  // A missing schedule (an older server) reads common.na.
  assert.equal(nextRunText("en", TOKYO, undefined), t("en", "common.na"));
  assert.equal(nextRunText("en", TOKYO, null), t("en", "common.na"));
});

test("cardRows row 2 reads the schedule through nextRunText in idle and busy (TRAIN-07, D-15)", () => {
  const schedule = { on: true, next_ms: Date.UTC(2026, 11, 14, 9, 0) };
  const idle = cardRows(state({ schedule }), "en", TZ);
  assert.equal(idle[1].term, "training.row.next");
  assert.equal(idle[1].value, nextRunText("en", TZ, schedule));

  const busy = cardRows(state({ running_job: "refit", schedule }), "en", TZ);
  assert.equal(busy[1].value, nextRunText("en", TZ, schedule));

  const off = cardRows(
    state({ schedule: { on: false, next_ms: null } }),
    "en",
    TZ,
  );
  assert.equal(off[1].value, t("en", "training.next.off"));
});

test("trainingCardState reads busy, never running, for the validation slot holder (TRAIN-08, D-25)", () => {
  assert.equal(trainingCardState(state({ running_job: "validation" })), "busy");
});

/** A `devices/report` answer with the plan's fields, defaulting to none. */
function report(over: Partial<ReportView> = {}): ReportView {
  return {
    state: "none",
    generated_ms: null,
    reason: null,
    thresholds: null,
    measured: null,
    passed: null,
    classes: [],
    classes_passed: null,
    sessions: [],
    sessions_passed: null,
    holdout: null,
    train_cutoff_ms: null,
    excluded_total: 0,
    ...over,
  };
}

const FAILURE = { code: "validation_failed", at_ms: Date.UTC(2026, 11, 14, 9, 30) };

test("validationCardView uses reportChipKey and reportBodyKey in every report state (TRAIN-08, D-24)", () => {
  const none = validationCardView("en", TZ, report({ state: "none" }), null);
  assert.equal(none.chipText, t("en", "report.state.none"));
  assert.equal(none.bodyText, t("en", "training.validation.none"));
  assert.equal(none.reportWhen, null);
  assert.equal(none.showOpen, false);

  const refused = validationCardView(
    "en",
    TZ,
    report({
      state: "refused",
      reason: "grid_mismatch",
      generated_ms: Date.UTC(2026, 11, 14, 9, 0),
    }),
    null,
  );
  assert.equal(refused.chipText, t("en", "report.state.refused"));
  assert.equal(
    refused.bodyText,
    t("en", "report.refused", {
      reason: reportReasonText("en", "grid_mismatch", null),
    }),
  );
  assert.equal(
    refused.reportWhen,
    t("en", "report.run_at", { when: "Mon 2026-12-14 10:00" }),
  );
  assert.equal(refused.showOpen, true);

  // An unknown reason is only the {code}, never prose (T-20-32).
  const unknown = validationCardView(
    "en",
    TZ,
    report({ state: "refused", reason: "weird" }),
    null,
  );
  assert.equal(
    unknown.bodyText,
    t("en", "report.refused", { reason: "reason code weird." }),
  );

  const notPassed = validationCardView(
    "en",
    TZ,
    report({ state: "not_passed", measured: 4 }),
    null,
  );
  assert.equal(notPassed.bodyText, t("en", "report.not_passed", { n: 4 }));

  const passed = validationCardView(
    "en",
    TZ,
    report({ state: "passed", measured: 7, passed: 5 }),
    null,
  );
  assert.equal(passed.bodyText, t("en", "report.passed", { n: 7, p: 5 }));
  // No percentage ever appears on the card.
  assert.ok(!/%/.test(passed.bodyText), passed.bodyText);
});

test("validationCardView shows the Run failed chip with the kept report or failed_nokeep (D-24)", () => {
  const kept = validationCardView(
    "en",
    TZ,
    report({
      state: "passed",
      measured: 7,
      passed: 5,
      generated_ms: Date.UTC(2026, 11, 14, 8, 0),
    }),
    FAILURE,
  );
  assert.equal(kept.chipText, t("en", "training.validation.chip.failed"));
  assert.equal(
    kept.bodyText,
    t("en", "training.validation.failed", {
      code: "validation_failed",
      when: "Mon 2026-12-14 09:00",
    }),
  );
  assert.equal(
    kept.reportWhen,
    t("en", "report.run_at", { when: "Mon 2026-12-14 09:00" }),
  );
  assert.equal(kept.showOpen, true, "the kept report stays reachable");

  const noKeep = validationCardView("en", TZ, report({ state: "none" }), FAILURE);
  assert.equal(noKeep.chipText, t("en", "training.validation.chip.failed"));
  assert.equal(
    noKeep.bodyText,
    t("en", "training.validation.failed_nokeep", { code: "validation_failed" }),
  );
  assert.equal(noKeep.showOpen, false);

  const nullReport = validationCardView("en", TZ, null, FAILURE);
  assert.equal(
    nullReport.bodyText,
    t("en", "training.validation.failed_nokeep", { code: "validation_failed" }),
  );
  assert.equal(nullReport.showOpen, false);
});

test("a kept report with a null time reads common.na, never null or {when} (review Antigravity MEDIUM L527)", () => {
  const kept = validationCardView(
    "en",
    TZ,
    report({ state: "passed", measured: 1, passed: 1, generated_ms: null }),
    FAILURE,
  );
  assert.equal(
    kept.bodyText,
    t("en", "training.validation.failed", {
      code: "validation_failed",
      when: t("en", "common.na"),
    }),
  );
  assert.ok(!kept.bodyText.includes("{when}"), kept.bodyText);
  assert.ok(!/\bnull\b/.test(kept.bodyText), kept.bodyText);
  assert.equal(kept.reportWhen, null);
  assert.equal(kept.showOpen, true);
});

test("no validation card text carries a raw placeholder or a null word (review OpenCode LOW L226)", () => {
  const samples = [
    report({ state: "none" }),
    report({
      state: "refused",
      reason: "insufficient_data",
      thresholds: { min_usable_days: 5, min_covered_holdout_days: 3 },
    }),
    report({ state: "refused", reason: "weird_code" }),
    report({ state: "not_passed", measured: 4 }),
    report({ state: "passed", measured: 7, passed: 5 }),
    report({ state: "passed", measured: null, passed: null }),
  ];
  for (const lang of ["en", "de"] as const) {
    for (const r of samples) {
      for (const failure of [null, FAILURE]) {
        const view = validationCardView(lang, TZ, r, failure);
        const label = `${lang}/${r.state}/${failure ? "failed" : "ok"}`;
        for (const text of [view.chipText, view.bodyText]) {
          assert.ok(!/[{]/.test(text), `${label}: raw brace in ${text}`);
          assert.ok(!/\bnull\b|\bundefined\b/.test(text), `${label}: ${text}`);
        }
        if (typeof view.reportWhen === "string") {
          assert.ok(!/[{]/.test(view.reportWhen), `${label}: ${view.reportWhen}`);
          assert.ok(
            !/\bnull\b|\bundefined\b/.test(view.reportWhen),
            `${label}: ${view.reportWhen}`,
          );
        }
      }
    }
  }
});

test("an absent schedule or validation field never throws (review OpenCode LOW L227)", () => {
  // state() builds a LearningState without the optional schedule/validation keys.
  const bare = state();
  assert.ok(!("schedule" in bare) && !("validation" in bare));
  assert.equal(cardRows(bare, "en", TZ)[1].value, t("en", "common.na"));
  const view = validationCardView("en", TZ, report({ state: "none" }), bare.validation?.last_failure);
  assert.equal(view.bodyText, t("en", "training.validation.none"));
  assert.equal(view.showOpen, false);
});

