// Pure window-selection rules for the residual chart (UI-SPEC S10, D-04, D-05).
//
// No DOM, no Lit: every rule maps an input to a value, so the whole module is a
// `node:test` target and the component stays thin. The server is the only judge
// of a window's validity (SERVER decides, D-05/F4); this module only quantises an
// edge to the 30 s grid, sums pixel travel into milliseconds, keeps the two edges
// 30 s apart and never crossed, and converts a typed wall-clock time into its
// edge (aware for a drag/handle, naive for typed text, D-05/F9).
import { inputValueSec, wallInstants } from "./time.ts";

/** One edge of a draft: its epoch ms (null while typed-but-unresolvable, e.g. a
 *  nonexistent DST wall time) and the naive text when it was typed, else null. */
export interface Edge {
  ms: number | null;
  typed: string | null;
}

/** A drawn window draft: a start and an end edge (D-04: the gesture makes only a
 *  draft; it never previews or saves). */
export interface Draft {
  start: Edge;
  end: Edge;
}

/** The visible view: the window `[from, to]` the chart is showing. */
export interface View {
  from: number;
  to: number;
}

/** The 30 s edge precision (UI-SPEC S10: handles and inputs share it). */
export const EDGE_STEP_MS = 30_000;
/** The pointer click slop: a travel under 8 px is a tap, not a draft. */
export const TAP_SLOP_PX = 8;

/** Round `ms` to the nearest 30 s wall-clock multiple (half rounds up). */
export function quantise(ms: number, stepMs: number = EDGE_STEP_MS): number {
  return Math.round(ms / stepMs) * stepMs;
}

/** The epoch ms at pixel `px` over a plot `plotW` px wide showing `view`. */
export function pxToMs(px: number, plotW: number, view: View): number {
  const span = view.to - view.from;
  if (plotW <= 0) {
    return view.from;
  }
  return view.from + (px / plotW) * span;
}

/** The pixel x of epoch `ms` over a plot `plotW` px wide showing `view`. */
export function msToPx(ms: number, plotW: number, view: View): number {
  const span = view.to - view.from;
  if (span <= 0) {
    return 0;
  }
  return ((ms - view.from) / span) * plotW;
}

/** The draft a drag from `x0` to `x1` makes, or null for a tap (under 8 px).
 *
 *  Both edges are quantised to 30 s and clamped to the view; a right-to-left
 *  drag orders the edges so the start is the earlier one. */
export function draftFromDrag(
  x0: number,
  x1: number,
  plotW: number,
  view: View,
): Draft | null {
  if (Math.abs(x1 - x0) < TAP_SLOP_PX) {
    return null;
  }
  const a = Math.max(view.from, Math.min(view.to, quantise(pxToMs(x0, plotW, view))));
  const b = Math.max(view.from, Math.min(view.to, quantise(pxToMs(x1, plotW, view))));
  const start = Math.min(a, b);
  const end = Math.max(a, b);
  return { start: { ms: start, typed: null }, end: { ms: end, typed: null } };
}

/** Move one edge to `ms`, keeping at least 30 s between the edges and never
 *  letting them cross (the other edge is untouched). */
export function moveEdge(
  draft: Draft,
  which: "start" | "end",
  ms: number,
  view: View,
): Draft {
  const q = quantise(ms);
  if (which === "start") {
    const upper = draft.end.ms === null ? view.to : draft.end.ms - EDGE_STEP_MS;
    const start = Math.max(view.from, Math.min(q, upper));
    return { start: { ms: start, typed: null }, end: draft.end };
  }
  const lower = draft.start.ms === null ? view.from : draft.start.ms + EDGE_STEP_MS;
  const end = Math.min(view.to, Math.max(q, lower));
  return { start: draft.start, end: { ms: end, typed: null } };
}

/** Apply a keyboard key to one focused handle (UI-SPEC S10 handle keys).
 *
 *  Left/Right move one grid step (30 s), Shift+Left/Right ten steps, Home/End
 *  jump to the view edge; any other key leaves the draft unchanged. */
export function handleKey(
  key: string,
  shift: boolean,
  which: "start" | "end",
  draft: Draft,
  view: View,
): Draft {
  const edge = which === "start" ? draft.start : draft.end;
  if (edge.ms === null) {
    return draft;
  }
  const step = shift ? 10 * EDGE_STEP_MS : EDGE_STEP_MS;
  switch (key) {
    case "ArrowLeft":
      return moveEdge(draft, which, edge.ms - step, view);
    case "ArrowRight":
      return moveEdge(draft, which, edge.ms + step, view);
    case "Home":
      return moveEdge(draft, which, view.from, view);
    case "End":
      return moveEdge(draft, which, view.to, view);
    default:
      return draft;
  }
}

/** The edge a typed `datetime-local` value makes (UI-SPEC S10 time inputs).
 *
 *  ``ok``: the edge's ms and its canonical `YYYY-MM-DDTHH:MM:SS` text (so an
 *  off-grid value is rounded and written back). ``ambiguous`` (a fall-back hour):
 *  the first (earlier) instant, keeping the typed text. ``nonexistent`` (a
 *  spring-forward hour): ms null, keeping the typed text. An empty value clears
 *  the edge. */
export function typedEdge(value: string, tz: string): Edge {
  const raw = value.trim();
  if (raw === "") {
    return { ms: null, typed: "" };
  }
  const instants = wallInstants(raw, tz);
  if (instants.length === 0) {
    // A skipped (spring-forward) wall time: keep the typed text, no instant.
    return { ms: null, typed: raw };
  }
  if (instants.length > 1) {
    // A repeated (fall-back) wall time: the first instant, keeping the text.
    return { ms: quantise(instants[0]), typed: raw };
  }
  const ms = quantise(instants[0]);
  return { ms, typed: inputValueSec(ms, tz) ?? raw };
}

/** The value a preview/create request sends for an edge (D-05/F9).
 *
 *  An edge from a drag or handle is an aware ISO string ending in ``Z``; a typed
 *  edge is its naive text, so the server's typed DST refusal still fires. */
export function sendValue(edge: Edge): string {
  if (edge.typed !== null) {
    return edge.typed;
  }
  if (edge.ms === null) {
    return "";
  }
  return new Date(edge.ms).toISOString();
}

/** The draft's span in ms, or null while an edge is missing. */
export function spanMs(draft: Draft): number | null {
  if (draft.start.ms === null || draft.end.ms === null) {
    return null;
  }
  return draft.end.ms - draft.start.ms;
}

/** The new view end when an edge lies outside `view`, else null (S10: a typed
 *  time outside the range pans the chart, same range, so the draft is visible). */
export function panFor(draft: Draft, view: View): number | null {
  const start = draft.start.ms;
  const end = draft.end.ms;
  if (start === null || end === null) {
    return null;
  }
  const range = view.to - view.from;
  if (start < view.from) {
    return start + range;
  }
  if (end > view.to) {
    return end;
  }
  return null;
}
