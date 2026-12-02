// node:test suite for the pure heatmap rules in lib/heatmap.ts (UI-SPEC S3,
// D-08..D-10). Fixed inputs only: no DOM, no Lit.
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  cellLevel,
  heatState,
  hourBounds,
  legendRanges,
  maxCount,
  orientation,
} from "../src/lib/heatmap.ts";

test("cellLevel maps count/max to the three fill levels", () => {
  assert.equal(cellLevel(1, 1), 3);
  assert.equal(cellLevel(1, 3), 1);
  assert.equal(cellLevel(2, 3), 2);
  assert.equal(cellLevel(3, 3), 3);
  // The integer third boundaries: 33/100 is level 1, 34/100 level 2.
  assert.equal(cellLevel(33, 100), 1);
  assert.equal(cellLevel(34, 100), 2);
  assert.equal(cellLevel(66, 100), 2);
  assert.equal(cellLevel(67, 100), 3);
  // An empty cell is level 0, never a fill.
  assert.equal(cellLevel(0, 100), 0);
  assert.equal(cellLevel(0, 0), 0);
});

test("legendRanges lists level 0 and only the non-empty ranges", () => {
  assert.deepEqual(legendRanges(1), [
    { level: 0, from: 0, to: 0 },
    { level: 3, from: 1, to: 1 },
  ]);
  assert.deepEqual(legendRanges(3), [
    { level: 0, from: 0, to: 0 },
    { level: 1, from: 1, to: 1 },
    { level: 2, from: 2, to: 2 },
    { level: 3, from: 3, to: 3 },
  ]);
  assert.deepEqual(legendRanges(100), [
    { level: 0, from: 0, to: 0 },
    { level: 1, from: 1, to: 33 },
    { level: 2, from: 34, to: 66 },
    { level: 3, from: 67, to: 100 },
  ]);
});

test("orientation switches at 640 px of the heatmap's own width", () => {
  assert.equal(orientation(639), "hours");
  assert.equal(orientation(640), "weekdays");
  assert.equal(orientation(294), "hours");
  assert.equal(orientation(718), "weekdays");
});

test("heatState: unavailable without counts or in another zone, none at zero runs", () => {
  const tz = "Europe/Berlin";
  const heat = { tz, counts: [[1]] };
  assert.equal(heatState(null, 5, tz), "unavailable");
  assert.equal(heatState(undefined, 5, tz), "unavailable");
  // Counts bucketed in another zone than the HA zone are never named as ours.
  assert.equal(heatState({ tz: "UTC", counts: [[1]] }, 5, tz), "unavailable");
  assert.equal(heatState(heat, 0, tz), "none");
  assert.equal(heatState(heat, 5, tz), "table");
});

test("hourBounds renders the 05:00-06:00 style wall-clock pair", () => {
  assert.deepEqual(hourBounds(5), ["05:00", "06:00"]);
  assert.deepEqual(hourBounds(0), ["00:00", "01:00"]);
  assert.deepEqual(hourBounds(23), ["23:00", "00:00"]);
});

test("maxCount ignores malformed blocks", () => {
  assert.equal(maxCount(null), 0);
  assert.equal(maxCount({ tz: "UTC", counts: [] }), 0);
  assert.equal(maxCount({ tz: "UTC", counts: [[0, 4], [7, 1]] }), 7);
});
