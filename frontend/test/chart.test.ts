// node:test suite for the pure chart geometry (UI-SPEC Chart Contract, D-11).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  bandPath,
  bandSampleT,
  dayLineMask,
  drawEnabled,
  earlierEnabled,
  gapBands,
  isTap,
  laterEnabled,
  linePath,
  medianSampleT,
  moreCount,
  niceMax,
  nextStarts,
  plotSize,
  previewPlotSize,
  relativeTickLabel,
  relativeTicks,
  residualPlotSize,
  residualTickStepMin,
  residualTicks,
  seriesPeak,
  thinTicks,
  tracePoints,
  traceSpan,
  visibleLoadedStarts,
  yDomain,
  yTicks,
  zoomEnd,
} from "../src/lib/chart.ts";
import { wallHourMin } from "../src/lib/time.ts";
import type { CompareTrace, Trace } from "../src/lib/api.ts";

function trace(partial: Partial<Trace>): Trace {
  return {
    start_ms: 0,
    step_ms: 30_000,
    k: 1,
    w: [],
    gaps: 0,
    min_w: null,
    max_w: null,
    ...partial,
  };
}

test("tracePoints at k 1 places sample i at i * step_ms", () => {
  const points = tracePoints(trace({ k: 1, step_ms: 30_000, w: [1, 2, null] }));
  assert.deepEqual(points, [
    { t: 0, w: 1 },
    { t: 30_000, w: 2 },
    { t: 60_000, w: null },
  ]);
});

test("tracePoints at k 4 places the two values at 0.25 and 0.75 of the bucket", () => {
  const points = tracePoints(
    trace({ k: 4, step_ms: 30_000, w: [10, 20, 30, 40, null, null] }),
  );
  assert.deepEqual(points, [
    { t: 0.25 * 120_000, w: 10 },
    { t: 0.75 * 120_000, w: 20 },
    { t: 1.25 * 120_000, w: 30 },
    { t: 1.75 * 120_000, w: 40 },
    { t: 2.25 * 120_000, w: null },
    { t: 2.75 * 120_000, w: null },
  ]);
});

test("linePath starts a new M after a null", () => {
  assert.equal(
    linePath([
      { x: 0, y: 0 },
      { x: 1, y: 1 },
    ]),
    "M0 0 L1 1",
  );
  assert.equal(
    linePath([{ x: 0, y: 0 }, null, { x: 2, y: 2 }]),
    "M0 0 M2 2",
  );
});

test("niceMax picks from {1, 2, 2.5, 5} x 10^k", () => {
  assert.equal(niceMax(1870), 2000);
  assert.equal(niceMax(0), 1);
  assert.equal(niceMax(1), 1);
  assert.equal(niceMax(2.6), 5);
  assert.equal(niceMax(2400), 2500);
});

test("yTicks splits the domain into equal intervals", () => {
  assert.deepEqual(yTicks(2000, 4), [0, 500, 1000, 1500, 2000]);
});

test("a negative minimum extends the domain and keeps the 0 line", () => {
  const domain = yDomain(-300, 1870);
  assert.deepEqual(domain, { lo: -500, hi: 2000 });
  assert.ok(domain.lo < 0 && domain.hi > 0);
  assert.deepEqual(yDomain(0, 1870), { lo: 0, hi: 2000 });
});

test("relativeTicks picks the unit by span and the label count by width", () => {
  const span180 = relativeTicks(180_000, 700);
  assert.equal(span180.unit, "s");
  assert.ok(span180.ticks.length >= 5 && span180.ticks.length <= 7);
  assert.equal(span180.ticks[0], 0);

  const span45 = relativeTicks(45 * 60_000, 700);
  assert.equal(span45.unit, "min");
  assert.ok(span45.ticks.length >= 5 && span45.ticks.length <= 7);

  const span5h = relativeTicks(5 * 3_600_000, 700);
  assert.equal(span5h.unit, "h");
  assert.ok(span5h.ticks.length >= 5 && span5h.ticks.length <= 7);

  for (const span of [180_000, 45 * 60_000, 5 * 3_600_000]) {
    const narrow = relativeTicks(span, 294);
    assert.ok(
      narrow.ticks.length >= 4 && narrow.ticks.length <= 5,
      `narrow ${span} has ${narrow.ticks.length} labels`,
    );
  }
});

test("relativeTickLabel never prints the same label on adjacent gridlines", () => {
  // A 3 h span picks the 30-minute step (7 labels at the wide max): the
  // offsets are fractional hours, and Math.round printed "0 1 1 2 2 3 3"
  // (review !26).
  const halfHour = relativeTicks(3 * 3_600_000, 700);
  assert.equal(halfHour.unit, "h");
  const halfLabels = halfHour.ticks.map((offset) =>
    relativeTickLabel(offset, halfHour.unit, "en"),
  );
  assert.deepEqual(halfLabels, ["0", "0.5", "1", "1.5", "2", "2.5", "3"]);
  assert.equal(new Set(halfLabels).size, halfLabels.length);

  // A 7 h span picks the 90-minute step.
  const ninety = relativeTicks(7 * 3_600_000, 700);
  assert.equal(ninety.unit, "h");
  const ninetyLabels = ninety.ticks.map((offset) =>
    relativeTickLabel(offset, ninety.unit, "en"),
  );
  assert.deepEqual(ninetyLabels, ["0", "1.5", "3", "4.5", "6"]);
  assert.equal(new Set(ninetyLabels).size, ninetyLabels.length);

  // German decimal separator.
  assert.equal(relativeTickLabel(5_400_000, "h", "de"), "1,5");

  // Whole steps stay whole in every unit.
  assert.equal(relativeTickLabel(7_200_000, "h", "en"), "2");
  assert.equal(relativeTickLabel(900_000, "min", "en"), "15");
  assert.equal(relativeTickLabel(30_000, "s", "en"), "30");
});

test("plotSize matches the UI-SPEC per-view table", () => {
  assert.deepEqual(plotSize("overlay", 718), { w: 662, h: 160 });
  assert.deepEqual(plotSize("overlay", 294), { w: 238, h: 136 });
});

test("gapBands returns only breaks wider than 4 px", () => {
  const small = gapBands(
    [
      { t: 0, w: 1 },
      { t: 1, w: null },
      { t: 2, w: null },
      { t: 3, w: 2 },
    ],
    1000,
    1000,
  );
  assert.deepEqual(small, []);

  const big = gapBands(
    [
      { t: 0, w: 1 },
      { t: 100, w: null },
      { t: 200, w: 2 },
    ],
    1000,
    1000,
  );
  assert.deepEqual(big, [{ x: 0, w: 200 }]);
});

test("moreCount caps a page at 8 and never goes below 0", () => {
  assert.equal(moreCount(25, 8), 8);
  assert.equal(moreCount(25, 24), 1);
  assert.equal(moreCount(25, 25), 0);
  assert.equal(moreCount(0, 0), 0);
});

test("nextStarts returns the next page of at most 8 starts", () => {
  const starts = Array.from({ length: 25 }, (_, i) => i + 1);
  assert.deepEqual(nextStarts(starts, 24), [25]);
  assert.equal(nextStarts(starts, 0).length, 8);
  assert.deepEqual(nextStarts([], 0), []);
});

function compareTrace(partial: Partial<CompareTrace>): CompareTrace {
  return {
    step_ms: 30_000,
    k: 1,
    n: 5,
    median: [],
    p10: null,
    p90: null,
    ...partial,
  };
}

test("medianSampleT places a k-1 median at the sample and a bucketed pair at 0.25/0.75", () => {
  const raw = compareTrace({ k: 1, step_ms: 30_000 });
  assert.equal(medianSampleT(raw, 0), 0);
  assert.equal(medianSampleT(raw, 3), 90_000);
  // k 4: a bucket spans 120 000 ms; the pair sits at 0.25 and 0.75 of it.
  const bucketed = compareTrace({ k: 4, step_ms: 30_000 });
  assert.equal(medianSampleT(bucketed, 0), 30_000);
  assert.equal(medianSampleT(bucketed, 1), 90_000);
  assert.equal(medianSampleT(bucketed, 2), 150_000);
});

test("bandSampleT is the bucket centre for a bucketed trace", () => {
  assert.equal(bandSampleT(compareTrace({ k: 1, step_ms: 30_000 }), 2), 60_000);
  assert.equal(bandSampleT(compareTrace({ k: 4, step_ms: 30_000 }), 0), 60_000);
  assert.equal(bandSampleT(compareTrace({ k: 4, step_ms: 30_000 }), 1), 180_000);
});

test("bandPath closes each finite stretch separately and breaks at nulls", () => {
  const xAt = (i: number): number => i * 10;
  const yAt = (v: number): number => 100 - v;
  // One null in the middle splits the band into two closed stretches.
  const d = bandPath([1, 2, null, 4, 5], [3, 4, null, 6, 7], xAt, yAt);
  assert.equal((d.match(/Z/g) ?? []).length, 2);
  assert.equal((d.match(/M/g) ?? []).length, 2);
  // A stretch shorter than two points is not drawn.
  assert.equal(bandPath([1, null], [3, null], xAt, yAt), "");
  // The whole band is one stretch with no nulls.
  assert.equal((bandPath([1, 2, 3], [3, 4, 5], xAt, yAt).match(/Z/g) ?? []).length, 1);
});

test("seriesPeak returns the largest finite value or null", () => {
  assert.equal(seriesPeak([1, 3, null, 2]), 3);
  assert.equal(seriesPeak([null, null]), null);
  assert.equal(seriesPeak(null), null);
  assert.equal(seriesPeak([]), null);
});

test("traceSpan is the last finite median x", () => {
  const trace = compareTrace({
    k: 1,
    step_ms: 30_000,
    median: [0, 100, null, null],
  });
  assert.equal(traceSpan(trace), 30_000);
  assert.equal(traceSpan(compareTrace({ median: [null] })), 0);
});

test("previewPlotSize matches the S8 preview trace box (160 / 144)", () => {
  // Wide: total 160 px, plot 160 - 24 - 28 = 108.
  assert.deepEqual(previewPlotSize(718), { w: 718 - 44 - 12, h: 160 - 24 - 28 });
  // Narrow: total 144 px, plot 144 - 24 - 28 = 92.
  assert.deepEqual(previewPlotSize(294), { w: 294 - 44 - 12, h: 144 - 24 - 28 });
});

// --- Plan 11-06 Task 1: residual chart rules (S9, D-07) ---------------------

test("drawEnabled is true for 1 h and 6 h only (D-07)", () => {
  assert.equal(drawEnabled(3600), true);
  assert.equal(drawEnabled(21600), true);
  assert.equal(drawEnabled(86400), false);
  assert.equal(drawEnabled(604800), false);
});

test("isTap is any travel under 8 px (UI-SPEC click slop)", () => {
  assert.equal(isTap(7, 0), true);
  assert.equal(isTap(8, 0), false);
  assert.equal(isTap(0, 7), true);
  assert.equal(isTap(5, 3), true); // hypot ~5.83 < 8 -> a tap
});

test("isTap measures Euclidean travel, so a diagonal 6/6 is a drag", () => {
  // hypot(6,6) ~ 8.49 >= 8 -> a drag.
  assert.equal(isTap(6, 6), false);
  assert.equal(isTap(4, 4), true);
});

test("earlierEnabled and laterEnabled gate the pager at the buffer and now", () => {
  assert.equal(earlierEnabled(1000, 500), true);
  assert.equal(earlierEnabled(500, 500), false);
  assert.equal(earlierEnabled(400, 500), false);
  assert.equal(earlierEnabled(1000, null), false);
  assert.equal(laterEnabled(999, 1000), true);
  assert.equal(laterEnabled(1000, 1000), false);
});

test("zoomEnd centres a 6 h view and clamps to the buffer start + 6 h and now", () => {
  const hour = 3_600_000;
  const bufferStart = 0;
  const now = 100 * hour;
  // A tap in the middle: a 6 h view centred on it.
  assert.equal(zoomEnd(50 * hour, bufferStart, now), 53 * hour);
  // A tap near the buffer start: the start cannot go before the buffer.
  assert.equal(zoomEnd(1 * hour, bufferStart, now), 6 * hour);
  // A tap near now: the end cannot pass now.
  assert.equal(zoomEnd(99 * hour, bufferStart, now), now);
});

test("residualPlotSize is 240 / 200 tall with the S9 margins", () => {
  assert.deepEqual(residualPlotSize(718), { w: 718 - 44 - 12, h: 240 - 12 - 40 });
  assert.deepEqual(residualPlotSize(294), { w: 294 - 44 - 12, h: 200 - 12 - 40 });
});

test("residualTickStepMin picks the wall-clock step per range and width", () => {
  assert.equal(residualTickStepMin(3600, 484), 10);
  assert.equal(residualTickStepMin(3600, 238), 20);
  assert.equal(residualTickStepMin(21600, 484), 60);
  assert.equal(residualTickStepMin(21600, 238), 120);
  assert.equal(residualTickStepMin(86400, 484), 180);
  assert.equal(residualTickStepMin(86400, 238), 360);
  assert.equal(residualTickStepMin(604800, 484), 1440);
  assert.equal(residualTickStepMin(604800, 238), 2880);
});

test("residualTicks gives the UI-SPEC label counts wide and narrow", () => {
  // A Berlin wall midnight end keeps every designed step dividing the span.
  const to = Date.UTC(2026, 11, 14, 23, 0, 0); // 2026-12-15 00:00 CET
  const tz = "Europe/Berlin";
  const cases: [number, number, number][] = [
    [3600, 484, 7],
    [3600, 238, 4],
    [21600, 484, 7],
    [21600, 238, 4],
    [86400, 484, 9],
    [86400, 238, 5],
    [604800, 484, 8],
    [604800, 238, 4],
  ];
  for (const [rangeS, plotW, expected] of cases) {
    const ticks = residualTicks(to, rangeS, plotW, tz);
    assert.equal(ticks.length, expected, `${rangeS} at ${plotW}px: ${ticks.length}`);
  }
});

test("residualTicks keeps wall-clock multiples across the Berlin DST fall-back", () => {
  // 2026-10-25 falls back at 03:00 CEST -> 02:00 CET; a 24 h plan keeps
  // wall-clock 3-hour multiples.
  const to = Date.UTC(2026, 9, 25, 12, 0, 0);
  const ticks = residualTicks(to, 86400, 484, "Europe/Berlin");
  for (const tick of ticks) {
    const { hour, minute } = wallHourMin(tick, "Europe/Berlin");
    assert.equal(minute, 0);
    assert.equal(hour % 3, 0, `hour ${hour} is not a 3 h multiple`);
  }
});

test("thinTicks drops every second tick when the pitch is under label + 8", () => {
  const ticks = [0, 1000, 2000, 3000];
  // pitch = 100 * 1000 / 4000 = 25 < 34 + 8 -> every second kept.
  assert.deepEqual(thinTicks(ticks, 4000, 100, 34), [0, 2000]);
  // pitch = 400 * 1000 / 4000 = 100 >= 42 -> unchanged.
  assert.deepEqual(thinTicks(ticks, 4000, 400, 34), ticks);
});

test("dayLineMask keeps the first tick and midnights, dropping a crowded first line", () => {
  const day = 86_400_000;
  const ticks = [0, day, 2 * day]; // all UTC midnight
  // Wide: the first-to-second pitch clears 66 px -> the first day line stays.
  assert.deepEqual(dayLineMask(ticks, "UTC", 7 * day, 484), [true, true, true]);
  // Narrow: pitch = 238 / 7 = 34 < 66 -> the first tick's day line is dropped.
  const narrow = dayLineMask(ticks, "UTC", 7 * day, 238);
  assert.equal(narrow[0], false);
  assert.equal(narrow[1], true);
});

test("visibleLoadedStarts keeps the loaded order and drops starts no longer current", () => {
  // S18: a dismissed run leaves the current starts but stays in the cache.
  assert.deepEqual(visibleLoadedStarts([1, 2, 3], [1, 3]), [1, 3]);
  // The loaded order wins, not the current order.
  assert.deepEqual(visibleLoadedStarts([1, 2, 3], [3, 1]), [1, 3]);
  assert.deepEqual(visibleLoadedStarts([1, 2, 3], []), []);
  assert.deepEqual(visibleLoadedStarts([], [1, 2]), []);
});

test("a start that returns to the current list returns to the result (Undo/Restore)", () => {
  assert.deepEqual(visibleLoadedStarts([10, 20], [20]), [20]);
  assert.deepEqual(visibleLoadedStarts([10, 20], [10, 20]), [10, 20]);
});