// node:test suite for the pure window-selection rules (UI-SPEC S10, D-04, D-05).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  bandGeometry,
  draftFromDrag,
  handleDrag,
  handleKey,
  moveEdge,
  msToPx,
  panFor,
  pxToMs,
  quantise,
  sendValue,
  spanMs,
  typedEdge,
  type Draft,
  type View,
} from "../src/lib/window-select.ts";

const VIEW: View = { from: 0, to: 3_600_000 };
const PLOT = 240;

function draft(start: number | null, end: number | null): Draft {
  return { start: { ms: start, typed: null }, end: { ms: end, typed: null } };
}

test("quantise rounds to the nearest 30 s wall-clock multiple", () => {
  const at = (s: number): number => Date.UTC(2026, 10, 24, 14, 5, s);
  assert.equal(quantise(at(14)), Date.UTC(2026, 10, 24, 14, 5, 0));
  assert.equal(quantise(at(15)), Date.UTC(2026, 10, 24, 14, 5, 30));
  assert.equal(quantise(at(44)), Date.UTC(2026, 10, 24, 14, 5, 30));
});

test("pxToMs / msToPx map over the view", () => {
  assert.equal(pxToMs(120, PLOT, VIEW), 1_800_000);
  assert.equal(msToPx(1_800_000, PLOT, VIEW), 120);
});

test("draftFromDrag returns null for a tap under 8 px", () => {
  assert.equal(draftFromDrag(100, 107, PLOT, VIEW), null);
  assert.equal(draftFromDrag(100, 93, PLOT, VIEW), null);
  // Exactly 8 px of travel is a drag, not a tap (matches isTap(8, 0) === false).
  assert.notEqual(draftFromDrag(100, 92, PLOT, VIEW), null);
});

test("draftFromDrag makes edges on 30 s multiples clamped to the view", () => {
  const d = draftFromDrag(100, 200, PLOT, VIEW);
  assert.deepEqual(d, draft(1_500_000, 3_000_000));
});

test("draftFromDrag orders a right-to-left drag and clamps to the view", () => {
  assert.deepEqual(draftFromDrag(200, 100, PLOT, VIEW), draft(1_500_000, 3_000_000));
  assert.deepEqual(draftFromDrag(-50, 300, PLOT, VIEW), draft(0, 3_600_000));
});

test("moveEdge keeps at least 30 s between the edges and never crosses", () => {
  const d = draft(900_000, 1_800_000);
  const crossedStart = moveEdge(d, "start", 1_790_000, VIEW);
  assert.equal(crossedStart.start.ms, 1_770_000);
  assert.equal(crossedStart.end.ms, 1_800_000);
  const crossedEnd = moveEdge(d, "end", 100, VIEW);
  assert.equal(crossedEnd.end.ms, 930_000);
  assert.equal(crossedEnd.start.ms, 900_000);
});

test("handleKey moves one grid step, ten with Shift, and Home/End to the edge", () => {
  const d = draft(900_000, 1_800_000);
  assert.deepEqual(handleKey("ArrowRight", false, "start", d, VIEW), draft(930_000, 1_800_000));
  assert.deepEqual(handleKey("ArrowLeft", false, "end", d, VIEW), draft(900_000, 1_770_000));
  assert.deepEqual(handleKey("ArrowRight", true, "start", d, VIEW), draft(1_200_000, 1_800_000));
  assert.deepEqual(handleKey("End", false, "start", d, VIEW), draft(1_770_000, 1_800_000));
  assert.deepEqual(handleKey("Home", false, "end", d, VIEW), draft(900_000, 930_000));
  // Another key leaves the draft unchanged.
  assert.equal(handleKey("a", false, "start", d, VIEW), d);
});

test("typedEdge resolves an off-grid value and writes it back on 30 s", () => {
  assert.deepEqual(typedEdge("2026-11-24T14:05", "UTC"), {
    ms: Date.UTC(2026, 10, 24, 14, 5, 0),
    typed: "2026-11-24T14:05:00",
  });
  assert.deepEqual(typedEdge("2026-11-24T14:05:20", "UTC"), {
    ms: Date.UTC(2026, 10, 24, 14, 5, 30),
    typed: "2026-11-24T14:05:30",
  });
});

test("typedEdge keeps typed text on an ambiguous DST hour (first instant)", () => {
  // 2026-10-25 falls back at 03:00 CEST -> 02:00 CET; 02:30 occurs twice.
  const edge = typedEdge("2026-10-25T02:30", "Europe/Berlin");
  assert.equal(edge.typed, "2026-10-25T02:30");
  assert.equal(edge.ms, Date.UTC(2026, 9, 25, 0, 30, 0)); // the first (CEST) instant
});

test("typedEdge keeps typed text with no instant on a nonexistent DST hour", () => {
  const edge = typedEdge("2026-03-29T02:30", "Europe/Berlin");
  assert.equal(edge.typed, "2026-03-29T02:30");
  assert.equal(edge.ms, null);
});

test("typedEdge clears the edge on an empty value", () => {
  assert.deepEqual(typedEdge("", "UTC"), { ms: null, typed: "" });
});

test("sendValue sends aware ISO for a drag edge and naive text for a typed edge", () => {
  assert.equal(sendValue({ ms: 0, typed: null }), new Date(0).toISOString());
  assert.match(sendValue({ ms: 1_700_000_000_000, typed: null }), /Z$/);
  assert.equal(
    sendValue({ ms: 1_700_000_000_000, typed: "2026-11-24T14:05:30" }),
    "2026-11-24T14:05:30",
  );
  assert.equal(sendValue({ ms: null, typed: null }), "");
});

test("spanMs allows a span over 6 h and is null while an edge is missing", () => {
  assert.equal(spanMs(draft(0, 21_600_001)), 21_600_001);
  assert.equal(spanMs(draft(0, null)), null);
});

test("panFor returns the new end when an edge is outside the view, else null", () => {
  assert.equal(panFor(draft(0, 1_000_000), VIEW), null);
  assert.equal(panFor(draft(-1_000, 1_000), VIEW), 3_599_000);
  assert.equal(panFor(draft(0, 7_200_000), VIEW), 7_200_000);
});

test("handleDrag moves only the given edge, clearing its typed text and leaving the other edge", () => {
  const d: Draft = {
    start: { ms: 900_000, typed: "2026-11-24T14:05:30" },
    end: { ms: 1_800_000, typed: null },
  };
  const movedStart = handleDrag(d, "start", msToPx(1_200_000, PLOT, VIEW), PLOT, VIEW);
  assert.equal(movedStart.start.ms, 1_200_000);
  assert.equal(movedStart.start.typed, null, "a dragged edge is no longer typed");
  assert.equal(movedStart.end.ms, 1_800_000, "the other edge is untouched");
  assert.equal(movedStart.end.typed, null);

  const movedEnd = handleDrag(d, "end", msToPx(2_400_000, PLOT, VIEW), PLOT, VIEW);
  assert.equal(movedEnd.end.ms, 2_400_000);
  assert.equal(movedEnd.end.typed, null);
  assert.equal(movedEnd.start.ms, 900_000, "the other edge is untouched");
  assert.equal(
    movedEnd.start.typed,
    "2026-11-24T14:05:30",
    "the other edge's typed text is preserved",
  );
});

test("handleDrag quantises the moved edge to the nearest 30 s", () => {
  const d = draft(900_000, 2_400_000);
  // 10 s past a boundary rounds back: the ms is unchanged.
  assert.equal(
    handleDrag(d, "start", msToPx(910_000, PLOT, VIEW), PLOT, VIEW).start.ms,
    900_000,
  );
  // 20 s past a boundary rounds up one step.
  assert.equal(
    handleDrag(d, "start", msToPx(920_000, PLOT, VIEW), PLOT, VIEW).start.ms,
    930_000,
  );
});

test("handleDrag clamps to the view and never crosses the other edge", () => {
  const d = draft(900_000, 1_800_000);
  // A pixel left of the plot clamps start to the view start.
  assert.equal(handleDrag(d, "start", -50, PLOT, VIEW).start.ms, 0);
  // A pixel right of the plot clamps end to the view end.
  assert.equal(handleDrag(d, "end", PLOT + 50, PLOT, VIEW).end.ms, 3_600_000);
  // A start pushed past the end stops one grid step before it.
  assert.equal(
    handleDrag(d, "start", msToPx(2_400_000, PLOT, VIEW), PLOT, VIEW).start.ms,
    1_770_000,
  );
  // An end pushed before the start stops one grid step after it.
  assert.equal(
    handleDrag(d, "end", msToPx(300_000, PLOT, VIEW), PLOT, VIEW).end.ms,
    930_000,
  );
});

test("bandGeometry is null with no draft or a missing edge, else the band pixels", () => {
  assert.equal(bandGeometry(null, PLOT, VIEW), null);
  assert.equal(bandGeometry(draft(null, 1_800_000), PLOT, VIEW), null);
  assert.equal(bandGeometry(draft(900_000, null), PLOT, VIEW), null);
  const g = bandGeometry(draft(900_000, 1_800_000), PLOT, VIEW);
  assert.deepEqual(g, { x: 60, w: 60, startX: 60, endX: 120 });
  // A right-to-left pair still yields a positive width.
  const reversed = bandGeometry(draft(1_800_000, 900_000), PLOT, VIEW);
  assert.deepEqual(reversed, { x: 60, w: 60, startX: 120, endX: 60 });
});
