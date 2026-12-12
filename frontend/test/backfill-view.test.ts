// node:test suite for the pure back-fill view rules in lib/backfill-view.ts
// (Phase 15; D-08, D-10, D-11, BKF-01..05).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  backfillCardState,
  dayLabel,
  progressFraction,
  progressText,
  refusalKey,
  shouldPollBackfill,
  writeDisabledReason,
} from "../src/lib/backfill-view.ts";
import type {
  BackfillJob,
  BackfillPreview,
  BackfillRecord,
  BackfillState,
  DeviceBackfill,
} from "../src/lib/api.ts";

function job(over: Partial<BackfillJob>): BackfillJob {
  return {
    uuid: "u",
    state: "running",
    day: null,
    days: null,
    started_at_ms: 1,
    error: null,
    ...over,
  };
}

function preview(over: Partial<BackfillPreview>): BackfillPreview {
  return {
    expect: "TOKEN___________",
    range_start_ms: 0,
    range_end_ms: 3_600_000,
    total_kwh: 1.5,
    row_count: 5,
    days_covered: 1,
    skipped_hours: 0,
    coverage_min_pct: 90,
    unvalidated: false,
    plug_warning: null,
    replaces_existing: false,
    created_at_ms: 2,
    days: [],
    ...over,
  };
}

function record(over: Partial<BackfillRecord>): BackfillRecord {
  return {
    status: "written",
    range_start_ms: 0,
    range_end_ms: 3_600_000,
    total_kwh: 1.5,
    row_count: 5,
    written_at: "2026-01-01T00:00:00+00:00",
    written_at_ms: 3,
    stale: false,
    entity_missing: false,
    ...over,
  };
}

function state(over: Partial<BackfillState>): BackfillState {
  return { uuid: "u", job: null, preview: null, record: null, ...over };
}

const NO_BLOCK: DeviceBackfill = { record: null, running: false };

test("backfillCardState: none for no block and no state, and for an empty block", () => {
  assert.equal(backfillCardState(null, null), "none");
  assert.equal(backfillCardState(NO_BLOCK, state({})), "none");
});

test("backfillCardState: running wins, also with a record; block.running with no state", () => {
  assert.equal(backfillCardState(NO_BLOCK, state({ job: job({ state: "running" }) })), "running");
  // A record and a running job together read running (the card adds the record lines).
  assert.equal(
    backfillCardState(NO_BLOCK, state({ job: job({ state: "running" }), record: record({}) })),
    "running",
  );
  // No state but the detail block says a job runs.
  assert.equal(backfillCardState({ record: null, running: true }, null), "running");
});

test("backfillCardState: ready when a preview exists", () => {
  assert.equal(backfillCardState(NO_BLOCK, state({ preview: preview({}) })), "ready");
});

test("backfillCardState: failed and cancelled come from the job", () => {
  assert.equal(backfillCardState(NO_BLOCK, state({ job: job({ state: "failed" }) })), "failed");
  assert.equal(
    backfillCardState(NO_BLOCK, state({ job: job({ state: "cancelled" }) })),
    "cancelled",
  );
});

test("backfillCardState: written and writing come from the record (state or block)", () => {
  assert.equal(backfillCardState(NO_BLOCK, state({ record: record({ status: "written" }) })), "written");
  assert.equal(backfillCardState(NO_BLOCK, state({ record: record({ status: "writing" }) })), "writing");
  // The detail block's record is the fallback when the state carries none.
  assert.equal(
    backfillCardState({ record: record({ status: "written" }), running: false }, null),
    "written",
  );
});

test("progressText: starting before the first day, else Day i of N", () => {
  assert.deepEqual(progressText(job({ day: null, days: 90 })), {
    key: "bkf.progress.starting",
    params: {},
  });
  assert.deepEqual(progressText(job({ day: 45, days: 90 })), {
    key: "bkf.progress.day",
    params: { i: 45, n: 90 },
  });
});

test("progressFraction: day/days in [0, 1], null before the first day", () => {
  assert.equal(progressFraction(job({ day: 45, days: 90 })), 0.5);
  assert.equal(progressFraction(job({ day: 90, days: 90 })), 1);
  assert.equal(progressFraction(job({ day: null, days: 90 })), null);
  assert.equal(progressFraction(job({ day: null, days: null })), null);
});

test("shouldPollBackfill: only a running job while connected and visible", () => {
  const running = job({ state: "running" });
  assert.equal(shouldPollBackfill(running, true, true), true);
  assert.equal(shouldPollBackfill(running, false, true), false);
  assert.equal(shouldPollBackfill(running, true, false), false);
  assert.equal(shouldPollBackfill(job({ state: "failed" }), true, true), false);
  assert.equal(shouldPollBackfill(null, true, true), false);
});

test("refusalKey: each of the fourteen codes names its own sentence", () => {
  const known = [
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
  for (const code of known) {
    assert.equal(refusalKey(code), `bkf.refused.${code}`);
  }
  // An unknown code shows the invalid-request sentence, never a raw key.
  assert.equal(refusalKey("nope"), "bkf.refused.invalid_request");
  assert.equal(refusalKey(null), "bkf.refused.invalid_request");
});

test("writeDisabledReason: empty for no rows, ack for unvalidated until ticked", () => {
  // Nothing to write, even when acknowledged.
  assert.equal(writeDisabledReason(preview({ row_count: 0, unvalidated: false }), true), "empty");
  assert.equal(writeDisabledReason(preview({ row_count: 0, unvalidated: true }), false), "empty");
  // An unvalidated device needs the acknowledgement.
  assert.equal(writeDisabledReason(preview({ row_count: 5, unvalidated: true }), false), "ack");
  assert.equal(writeDisabledReason(preview({ row_count: 5, unvalidated: true }), true), null);
  // A validated device needs no acknowledgement.
  assert.equal(writeDisabledReason(preview({ row_count: 5, unvalidated: false }), false), null);
});

test("dayLabel names the UTC date regardless of the process time zone (D-10)", () => {
  const label = dayLabel("2026-03-29", "en");
  assert.ok(label.includes("29"), "the day is 29");
  assert.ok(label.includes("Mar"), "the month is March");
  assert.ok(label.includes("2026"), "the year is 2026");
  // The German label carries the same day in the same UTC bucket.
  assert.ok(dayLabel("2026-03-29", "de").includes("29"));
});
