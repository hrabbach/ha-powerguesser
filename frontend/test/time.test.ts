// Unit tests for the HA-zone time helpers (UI-SPEC Formatters, S8).
//
// The whole file uses explicit zones and never `process.env.TZ`, so it passes
// identically whether the runner's process zone is UTC or America/New_York (the
// verify command runs it in both).
import { test } from "node:test";
import assert from "node:assert/strict";

import { formatClockSec } from "../src/lib/format.ts";
import {
  absoluteTicks,
  inputValue,
  offsetMs,
  previewStepMin,
  wallToUtc,
} from "../src/lib/time.ts";

const BERLIN = "Europe/Berlin";

test("offsetMs reads the zone's own offset, not the process zone", () => {
  // Berlin winter (+1 h) and summer (+2 h): the difference is one hour.
  const winter = offsetMs(BERLIN, Date.UTC(2026, 0, 15, 12, 0));
  const summer = offsetMs(BERLIN, Date.UTC(2026, 6, 15, 12, 0));
  assert.equal(winter, 3_600_000);
  assert.equal(summer, 7_200_000);
  assert.equal(summer - winter, 3_600_000);
  assert.equal(offsetMs("UTC", Date.UTC(2026, 6, 15, 12, 0)), 0);
});

test("wallToUtc classifies a skipped, repeated and valid local time", () => {
  // Spring-forward 2026-03-29: 02:30 does not exist in Berlin.
  assert.deepEqual(wallToUtc("2026-03-29T02:30:00", BERLIN), {
    kind: "nonexistent",
    ms: null,
  });
  // Fall-back 2026-10-25: 02:30 happens twice.
  assert.deepEqual(wallToUtc("2026-10-25T02:30:00", BERLIN), {
    kind: "ambiguous",
    ms: null,
  });
  // A valid local time resolves and round-trips through inputValue.
  const ok = wallToUtc("2026-10-25T04:30:00", BERLIN);
  assert.equal(ok.kind, "ok");
  assert.equal(inputValue(ok.ms, BERLIN), "2026-10-25T04:30");
});

test("wallToUtc rejects a malformed wall time rather than guessing", () => {
  assert.deepEqual(wallToUtc("nonsense", BERLIN), { kind: "nonexistent", ms: null });
  assert.deepEqual(wallToUtc("", BERLIN), { kind: "nonexistent", ms: null });
});

test("absoluteTicks sit on wall-clock multiples with the clock labels", () => {
  const from = wallToUtc("2026-10-25T00:00:00", BERLIN).ms;
  const to = wallToUtc("2026-10-25T23:59:00", BERLIN).ms;
  assert.notEqual(from, null);
  assert.notEqual(to, null);
  const ticks = absoluteTicks(from as number, to as number, BERLIN, 180);
  const labels = ticks.map((tick) => formatClockSec(tick, BERLIN));
  assert.ok(labels.length >= 8, `expected at least 8 ticks, got ${labels.length}`);
  assert.equal(labels[0], "00:00:00");
  assert.equal(labels[1], "03:00:00");
  assert.equal(labels[2], "06:00:00");
});

test("previewStepMin picks the smallest step clearing a 42 px pitch", () => {
  const min10 = 10 * 60_000;
  const min70 = 70 * 60_000;
  const min130 = 130 * 60_000;
  const h6m10 = (6 * 60 + 10) * 60_000;
  assert.equal(previewStepMin(238, min10), 2);
  assert.equal(previewStepMin(238, min70), 15);
  assert.equal(previewStepMin(662, min70), 5);
  assert.equal(previewStepMin(238, h6m10), 120);
  assert.equal(previewStepMin(662, min130), 10);
});
