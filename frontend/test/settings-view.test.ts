// node:test suite for `lib/settings-view.ts`, the shared settings form kit's
// pure view model (Phase 22; D-13, D-14; UI-SPEC S70, S71).
//
// No Lit and no DOM: the whole module is a node:test target (D-14). Task 1
// covers the refusal mapping and the dirty check; the re-read rule tests follow
// in Task 2 (below the marker).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  budgetRefusalView,
  consentNotice,
  createJobPoller,
  endReasonKey,
  isDirty,
  llmJobRefusalView,
  PHASE_OTHER,
  phaseCheckView,
  phaseOptions,
  rebaseOnRead,
  scheduleRefusalView,
  sensorFieldValue,
  SETTINGS_POLL_MS,
  settingsRefusalView,
} from "../src/lib/settings-view.ts";
import { KNOWN_SETTINGS_CODES } from "../src/lib/api.ts";
import { en } from "../src/i18n/en.ts";

test("a conflict is the stale kind, whatever field came with it", () => {
  const view = settingsRefusalView("conflict", null);
  assert.equal(view.kind, "stale");
  assert.equal(view.field, null);
  assert.equal(view.key, "settings.stale");
  assert.deepEqual(view.params, {});
});

test("a known code with a field lands on that field with its own key", () => {
  const view = settingsRefusalView("invalid_request", "share_entity_names");
  assert.equal(view.kind, "field");
  assert.equal(view.field, "share_entity_names");
  assert.equal(view.key, "settings.refused.invalid_request");
  assert.deepEqual(view.params, {});
});

test("a known code without a field is a banner with its own key", () => {
  const view = settingsRefusalView("invalid_request", null);
  assert.equal(view.kind, "banner");
  assert.equal(view.field, null);
  assert.equal(view.key, "settings.refused.invalid_request");
  assert.deepEqual(view.params, {});
});

test("an unknown code prints settings.refused.unknown with the code as a param", () => {
  const view = settingsRefusalView("not_a_code", null);
  assert.equal(view.kind, "banner");
  assert.equal(view.field, null);
  assert.equal(view.key, "settings.refused.unknown");
  assert.deepEqual(view.params, { code: "not_a_code" });
});

test("every closed code maps to a key that exists in the string table (not unknown)", () => {
  // Non-vacuous guard (IN-01): asserting only `key !== "settings.refused.unknown"`
  // passed even for a code whose `settings.refused.<code>` string was missing, so
  // `endpoint_changed` shipped with no string. Every closed code must instead
  // resolve to a key that is PRESENT in the English table — `de.ts` is
  // `Record<StringKey, string>`, so tsc then pins the German key too.
  for (const code of KNOWN_SETTINGS_CODES) {
    const view = settingsRefusalView(code, null);
    assert.ok(
      Object.prototype.hasOwnProperty.call(en, view.key),
      `${code} maps to "${view.key}", which has no string in en.ts`,
    );
    if (code !== "conflict") {
      // `conflict` is the stale banner (`settings.stale`); every other closed code
      // maps to its own `settings.refused.<code>` sentence.
      assert.equal(view.key, `settings.refused.${code}`);
    }
  }
});

test("isDirty is false for equal values and true for one changed boolean", () => {
  const loaded = {
    share_entity_names: false,
    truncation_guard: true,
    validate_after_learning: false,
  };
  assert.equal(isDirty(loaded, { ...loaded }), false);
  assert.equal(isDirty({ ...loaded, share_entity_names: true }, loaded), true);
  assert.equal(isDirty(loaded, { ...loaded, truncation_guard: false }), true);
  assert.equal(isDirty({}, {}), false);
});

// --- Task 2: the re-read rule (UI-SPEC S70 refresh and sibling rule) ---

test("a pristine card takes the read's values and token", () => {
  const card = {
    values: { a: false },
    token: "old",
    draft: { a: false },
    readOnly: { note: "one" },
  };
  const out = rebaseOnRead(card, {
    values: { a: true },
    token: "new",
    readOnly: { note: "two" },
  });
  assert.deepEqual(out.values, { a: true });
  assert.equal(out.token, "new");
  assert.deepEqual(out.draft, { a: true });
  assert.deepEqual(out.readOnly, { note: "two" });
});

test("a dirty card keeps its draft and its held token but takes the read-only parts", () => {
  const card = {
    values: { a: false },
    token: "held",
    draft: { a: true },
    readOnly: { note: "one" },
  };
  const out = rebaseOnRead(card, {
    values: { a: true },
    token: "server",
    readOnly: { note: "two" },
  });
  assert.deepEqual(out.draft, { a: true });
  assert.equal(out.token, "held");
  assert.deepEqual(out.values, { a: false });
  assert.deepEqual(out.readOnly, { note: "two" });
});

// --- Task 1 (Plan 22-05): the two section-specific refusal mappings ---
//
// The closing bracket in UI-SPEC S74's refusal list is the field each cross-field
// code lands on, and `value_out_of_range` renders `settings.err.range` with the
// field's own {min}/{max} from the server's `limits` (never the shared
// `settings.refused.value_out_of_range` sentence). The schedule card maps the same
// code to `settings.err.time` on the time and `settings.err.choice` elsewhere.

const LIMITS = {
  max_tokens_per_call: { min: 256, max: 1000000, step: 1 },
  month_cost_limit: { min: 0.01, max: 100000, step: 0.01 },
};

function rangeFor(field: string): { min: string; max: string } | null {
  const lim = LIMITS[field as keyof typeof LIMITS];
  return lim === undefined ? null : { min: String(lim.min), max: String(lim.max) };
}

test("budgetRefusalView maps cost_limit_needs_prices onto the cost limit field", () => {
  const view = budgetRefusalView("cost_limit_needs_prices", null, rangeFor);
  assert.equal(view.kind, "field");
  assert.equal(view.field, "month_cost_limit");
  assert.equal(view.key, "settings.refused.cost_limit_needs_prices");
});

test("budgetRefusalView maps max_tokens_above_run_cap onto the per-call field", () => {
  const view = budgetRefusalView("max_tokens_above_run_cap", null, rangeFor);
  assert.equal(view.kind, "field");
  assert.equal(view.field, "max_tokens_per_call");
  assert.equal(view.key, "settings.refused.max_tokens_above_run_cap");
});

test("budgetRefusalView renders value_out_of_range with the field's limits", () => {
  const view = budgetRefusalView("value_out_of_range", "max_tokens_per_call", rangeFor);
  assert.equal(view.kind, "field");
  assert.equal(view.field, "max_tokens_per_call");
  assert.equal(view.key, "settings.err.range");
  assert.deepEqual(view.params, { min: "256", max: "1000000" });
});

test("budgetRefusalView still maps conflict and unknown through the shared view", () => {
  assert.equal(budgetRefusalView("conflict", null, rangeFor).kind, "stale");
  assert.equal(budgetRefusalView("invalid_request", null, rangeFor).key, "settings.refused.invalid_request");
  const unknown = budgetRefusalView("weird", null, rangeFor);
  assert.equal(unknown.key, "settings.refused.unknown");
  assert.deepEqual(unknown.params, { code: "weird" });
});

test("scheduleRefusalView maps value_out_of_range to the time or choice sentence", () => {
  const time = scheduleRefusalView("value_out_of_range", "schedule_time");
  assert.equal(time.kind, "field");
  assert.equal(time.field, "schedule_time");
  assert.equal(time.key, "settings.err.time");
  const weekday = scheduleRefusalView("value_out_of_range", "schedule_weekday");
  assert.equal(weekday.field, "schedule_weekday");
  assert.equal(weekday.key, "settings.err.choice");
  assert.equal(scheduleRefusalView("value_out_of_range", "schedule").key, "settings.err.choice");
  assert.equal(scheduleRefusalView("conflict", null).kind, "stale");
});

// --- The background-job poller (S72, plan 22-06) -----------------------------

/** A fake timer queue plus a test-flush helper, so the poller is pure. */
function fakeClock() {
  let now = 0;
  let id = 0;
  const jobs = new Map<number, { at: number; fn: () => void }>();
  return {
    setTimeout: (fn: () => void, ms: number): number => {
      jobs.set(++id, { at: now + ms, fn });
      return id;
    },
    clearTimeout: (handle: number): void => {
      jobs.delete(handle);
    },
    /** Run every timer due within `ms` (a single step of the fake clock). */
    advance(ms: number): void {
      now += ms;
      for (const [handle, job] of [...jobs]) {
        if (job.at <= now) {
          jobs.delete(handle);
          job.fn();
        }
      }
    },
    pending: (): number => jobs.size,
  };
}

const flush = (): Promise<void> => new Promise((resolve) => setTimeout(resolve, 0));

test("createJobPoller reads every SETTINGS_POLL_MS while the job runs and the page is visible", async () => {
  const clock = fakeClock();
  const reads: number[] = [];
  let readsDone = 0;
  const poller = createJobPoller<{ running: boolean }>({
    read: async () => {
      readsDone += 1;
      return { running: true };
    },
    isRunning: (state) => state.running,
    setTimeout: clock.setTimeout,
    clearTimeout: clock.clearTimeout,
    visible: () => true,
    connected: () => true,
    onState: () => reads.push(readsDone),
  });
  poller.start();
  await flush();
  assert.equal(readsDone, 1, "reads at once on start");
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  assert.equal(readsDone, 2, "one read per interval");
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  assert.equal(readsDone, 3);
  poller.stop();
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  assert.equal(readsDone, 3, "stopped: no further read");
  assert.equal(clock.pending(), 0);
});

test("createJobPoller stops after the state leaves running, with that read as the final one", async () => {
  const clock = fakeClock();
  const sequence = [{ running: true }, { running: true }, { running: false }];
  let i = 0;
  const applied: boolean[] = [];
  const poller = createJobPoller<{ running: boolean }>({
    read: async () => sequence[Math.min(i++, sequence.length - 1)],
    isRunning: (state) => state.running,
    setTimeout: clock.setTimeout,
    clearTimeout: clock.clearTimeout,
    visible: () => true,
    connected: () => true,
    onState: (state) => applied.push(state.running),
  });
  poller.start();
  await flush();
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  assert.deepEqual(applied, [true, true, false]);
  assert.equal(clock.pending(), 0, "the not-running read is the final one");
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  assert.deepEqual(applied, [true, true, false]);
});

test("createJobPoller never schedules while hidden or disconnected, and reads at once on becoming visible", async () => {
  const clock = fakeClock();
  let done = 0;
  let visible = false;
  let connected = false;
  const poller = createJobPoller<{ running: boolean }>({
    read: async () => {
      done += 1;
      return { running: true };
    },
    isRunning: (state) => state.running,
    setTimeout: clock.setTimeout,
    clearTimeout: clock.clearTimeout,
    visible: () => visible,
    connected: () => connected,
    onState: () => {},
  });
  poller.start();
  await flush();
  assert.equal(done, 0, "hidden/disconnected: start reads nothing");
  assert.equal(clock.pending(), 0);
  connected = true;
  visible = true;
  poller.visibilityChanged();
  await flush();
  assert.equal(done, 1, "reads at once on becoming visible");
  // Going hidden clears the scheduled timer (the document fires visibilitychange,
  // so the next advance fires nothing).
  visible = false;
  poller.visibilityChanged();
  clock.advance(SETTINGS_POLL_MS);
  await flush();
  assert.equal(done, 1, "hidden: no read");
  assert.equal(clock.pending(), 0);
  poller.stop();
});

// --- The LLM refusals (S72, plan 22-06 Task 2) -------------------------------

test("the LLM job failure codes are banners and the immediate refusals land on their fields", () => {
  for (const code of ["invalid_auth", "cannot_connect", "model_unusable"]) {
    const banner = settingsRefusalView(code, null);
    assert.equal(banner.kind, "banner");
    assert.equal(banner.field, null);
    assert.equal(banner.key, `settings.refused.${code}`);
  }
  const url = settingsRefusalView("invalid_url", "base_url");
  assert.equal(url.kind, "field");
  assert.equal(url.field, "base_url");
  assert.equal(url.key, "settings.refused.invalid_url");
  const model = settingsRefusalView("model_required", "model");
  assert.equal(model.kind, "field");
  assert.equal(model.field, "model");
  assert.equal(model.key, "settings.refused.model_required");
  assert.equal(
    settingsRefusalView("already_running", null).key,
    "settings.refused.already_running",
  );
});

// --- The LLM job-conflict mapping (S72 step 4a, plan 22-06 Task 3) -----------

test("llmJobRefusalView maps the job conflict to the LLM stale banner and the rest to banners", () => {
  const conflict = llmJobRefusalView("conflict");
  assert.equal(conflict.kind, "stale");
  assert.equal(conflict.field, null);
  assert.equal(conflict.key, "settings.llm.job_conflict");
  for (const code of ["invalid_auth", "cannot_connect", "model_unusable"]) {
    const banner = llmJobRefusalView(code);
    assert.equal(banner.kind, "banner");
    assert.equal(banner.key, `settings.refused.${code}`);
  }
});

// --- The consent-coupled notice (S71/S73/S76, plan 22-08 Task 3) -------------

test("consentNotice needs a granted state AND a needs_consent preview", () => {
  assert.equal(consentNotice("granted", { needs_consent: true }), true);
  // A toggle back to the consented value: the preview says no new consent is needed.
  assert.equal(consentNotice("granted", { needs_consent: false }), false);
  // A model-only draft fires no preview at all (nothing is sent on a model edit).
  assert.equal(consentNotice("granted", null), false);
  assert.equal(consentNotice("granted", undefined), false);
  // Consent is not granted (or there is no endpoint): the block's own state is the
  // message, so a notice about asking AGAIN would be wrong.
  assert.equal(consentNotice("needed", { needs_consent: true }), false);
  assert.equal(consentNotice("no_endpoint", { needs_consent: true }), false);
});

// --- The Phase power card's pure rules (S77, plan 22-09; D-24) ----------------

test("phaseOptions puts Not mapped first, then the server list, then the not-in-list option, then Other last", () => {
  const choices = [
    { id: "sensor.a", label: "A" },
    { id: "sensor.b", label: "B" },
  ];
  const plain = phaseOptions(choices, null);
  assert.deepEqual(
    plain.map((o) => [o.value, o.kind]),
    [
      ["", "none"],
      ["sensor.a", "listed"],
      ["sensor.b", "listed"],
      [PHASE_OTHER, "other"],
    ],
  );

  // A stored id in the list is not duplicated.
  assert.equal(phaseOptions(choices, "sensor.a").length, 4);

  // A stored id missing from the list is added as one extra option before Other.
  const stored = phaseOptions(choices, "sensor.legacy");
  assert.deepEqual(
    stored.map((o) => [o.value, o.kind]),
    [
      ["", "none"],
      ["sensor.a", "listed"],
      ["sensor.b", "listed"],
      ["sensor.legacy", "not_in_list"],
      [PHASE_OTHER, "other"],
    ],
  );
  assert.equal(stored[3].id, "sensor.legacy");
});

test("sensorFieldValue sends the picked id, the trimmed typed text, or null", () => {
  // A picked id sends itself.
  assert.equal(sensorFieldValue("sensor.a", ""), "sensor.a");
  // Not mapped sends null.
  assert.equal(sensorFieldValue("", ""), null);
  // Other sends the trimmed typed text.
  assert.equal(sensorFieldValue(PHASE_OTHER, "  sensor.typed  "), "sensor.typed");
  // An empty Other input is null (the card then blocks Save on settings.err.entity_id).
  assert.equal(sensorFieldValue(PHASE_OTHER, ""), null);
  assert.equal(sensorFieldValue(PHASE_OTHER, "   "), null);
});

test("phaseCheckView maps the four results, checking and error to their keys", () => {
  const inFlight = phaseCheckView("en", {
    result: null,
    phase_w: null,
    grid_w: null,
    error: null,
  });
  assert.equal(inFlight.key, "settings.phases.check.checking");

  const skipped = phaseCheckView("en", {
    result: "skipped",
    phase_w: null,
    grid_w: null,
    error: null,
  });
  assert.equal(skipped.key, "settings.phases.check.skipped");
  assert.deepEqual(skipped.params, {});

  const ok = phaseCheckView("en", {
    result: "ok",
    phase_w: 1250,
    grid_w: 1250,
    error: null,
  });
  assert.equal(ok.key, "settings.phases.check.ok");
  assert.deepEqual(ok.params, { phase: "1,250", grid: "1,250" });

  // A null watt value prints common.na, never 0.
  const inverted = phaseCheckView("en", {
    result: "inverted",
    phase_w: -300,
    grid_w: null,
    error: null,
  });
  assert.equal(inverted.key, "settings.phases.check.inverted");
  assert.deepEqual(inverted.params, { phase: "-300", grid: "n/a" });

  const mismatch = phaseCheckView("en", {
    result: "mismatch",
    phase_w: 300,
    grid_w: 1000,
    error: null,
  });
  assert.equal(mismatch.key, "settings.phases.check.mismatch");

  // A failed request wins and carries the code.
  const failed = phaseCheckView("en", {
    result: null,
    phase_w: null,
    grid_w: null,
    error: "not_loaded",
  });
  assert.equal(failed.key, "settings.phases.check.error");
  assert.deepEqual(failed.params, { code: "not_loaded" });
});

test("not_power_sensor lands on its phase field as a known field refusal", () => {
  const view = settingsRefusalView("not_power_sensor", "phase_l1");
  assert.equal(view.kind, "field");
  assert.equal(view.field, "phase_l1");
  assert.equal(view.key, "settings.refused.not_power_sensor");
  // The phase codes are all in the closed set (no fall-through to unknown).
  for (const code of [
    "duplicate_phase",
    "phase_self_reference",
    "phase_is_source",
    "not_power_sensor",
  ]) {
    assert.notEqual(
      settingsRefusalView(code, null).key,
      "settings.refused.unknown",
      code,
    );
  }
});

// --- The Plug sessions card's pure rules (S78, plan 22-10; D-25) -------------

test("endReasonKey maps the three end-reason words and falls back to other", () => {
  assert.equal(endReasonKey("user"), "settings.sessions.reason.user");
  assert.equal(endReasonKey("end_date"), "settings.sessions.reason.end_date");
  assert.equal(endReasonKey("plug_metered"), "settings.sessions.reason.plug_metered");
  for (const unknown of ["other", "weird", "", "USER", "end-date"]) {
    assert.equal(
      endReasonKey(unknown),
      "settings.sessions.reason.other",
      `${unknown} falls back to other`,
    );
  }
});

test("the sessions codes are in the closed set (no fall-through to unknown)", () => {
  for (const code of [
    "plug_self_reference",
    "plug_is_source",
    "plug_in_session",
    "target_gone",
    "end_date_past",
  ]) {
    assert.notEqual(
      settingsRefusalView(code, null).key,
      "settings.refused.unknown",
      code,
    );
  }
});
