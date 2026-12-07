// Pure chart geometry for the PowerGuesser panel (UI-SPEC Chart Contract).
//
// No DOM, no Lit: every function maps an input to numbers, points or a path
// string, so the whole module is a `node:test` target and the Lit components
// stay thin. Charts colour only through `--pg-*` tokens; this module holds no
// colours. Margins and heights are the UI-SPEC per-view table values.
import type { Trace } from "./api.ts";
import type { CompareTrace } from "./api.ts";
import type { Lang } from "./i18n.ts";
import { formatDecimal } from "./format.ts";
import { absoluteTicks, isLocalMidnight } from "./time.ts";

/** A point in a trace's own time/power space; `w` null marks a data gap. */
export interface TracePoint {
  /** Milliseconds since the switch-on step (t = 0). */
  t: number;
  /** Watts, or null for an all-missing bucket (breaks the line). */
  w: number | null;
}

/** A drawn point in pixel space, or null where the line breaks. */
export type PixelPoint = { x: number; y: number } | null;

/** The overlay/compare/residual plot margins (UI-SPEC Chart Contract). */
export const MARGIN = { left: 44, right: 12, top: 12, bottom: 28 } as const;

/** The tile chart box height (UI-SPEC Small multiple tile). */
export const TILE_CHART_H = 96;

/** A chart's plot width and height inside its margins. */
export interface PlotSize {
  w: number;
  h: number;
}

/** The plot size (px) of a chart kind at container width `cw` (UI-SPEC per-view table). */
export function plotSize(kind: "tile" | "overlay", cw: number): PlotSize {
  const w = Math.max(1, cw - MARGIN.left - MARGIN.right);
  if (kind === "tile") {
    return { w: Math.max(1, cw), h: TILE_CHART_H };
  }
  // Overlay: height 200 (wide, CW >= 540) / 176 (narrow); margins T12 B28.
  const h = cw >= 540 ? 200 - MARGIN.top - MARGIN.bottom : 176 - MARGIN.top - MARGIN.bottom;
  return { w, h };
}

/** The smallest nice maximum of `{1, 2, 2.5, 5} x 10^k` at or above `value` (>= 1). */
export function niceMax(value: number): number {
  if (!(value > 0)) {
    return 1;
  }
  const base = Math.pow(10, Math.floor(Math.log10(value)));
  for (const m of [1, 2, 2.5, 5, 10]) {
    if (value <= m * base) {
      return m * base;
    }
  }
  return 10 * base;
}

/** `intervals` + 1 evenly spaced tick values over `[min, max]` (default min 0). */
export function yTicks(max: number, intervals: number, min = 0): number[] {
  const out: number[] = [];
  for (let i = 0; i <= intervals; i += 1) {
    out.push(min + ((max - min) * i) / intervals);
  }
  return out;
}

/** The y domain of a chart: 0..niceMax, or extended below 0 for a negative minimum.
 *
 *  A negative minimum extends the domain to the next nice step below (0 stays
 *  inside the plot so the 0 line is drawn as a solid axis line, UI-SPEC Chart
 *  Contract). */
export function yDomain(minValue: number, maxValue: number): { lo: number; hi: number } {
  const hi = niceMax(maxValue);
  const lo = minValue < 0 ? -niceMax(-minValue) : 0;
  return { lo, hi };
}

/** The unit a relative (since switch-on) axis labels its ticks with. */
export type TickUnit = "s" | "min" | "h";

/** A relative x-axis tick plan: the unit once in the axis label and its offsets. */
export interface RelativeTicks {
  unit: TickUnit;
  /** Tick offsets in milliseconds from t = 0. */
  ticks: number[];
}

// Nice steps (seconds) per unit. The hours list carries half-hours so a 5 h span
// still yields 4-5 narrow labels (UI-SPEC Chart Contract).
const RELATIVE_STEPS_S: Record<TickUnit, number[]> = {
  s: [5, 10, 15, 30, 60, 120, 300, 600],
  min: [60, 120, 300, 600, 900, 1800],
  h: [1800, 3600, 5400, 7200, 10800, 21600, 43200, 86400, 172800],
};

/** The relative x-axis tick plan for a span (ms) on a plot of `plotWidth` px.
 *
 *  Under 10 min the unit is seconds, under 3 h minutes, else hours. A wide figure
 *  (>= 540 px) carries 5-7 labels, a narrow one 4-5 (UI-SPEC Chart Contract). */
export function relativeTicks(spanMs: number, plotWidth: number): RelativeTicks {
  const span = Math.max(1, spanMs);
  const unit: TickUnit =
    span < 600_000 ? "s" : span < 10_800_000 ? "min" : "h";
  const maxLabels = plotWidth >= 540 ? 7 : 5;
  const steps = RELATIVE_STEPS_S[unit];
  let stepS = steps[steps.length - 1];
  for (const candidate of steps) {
    if (Math.floor(span / (candidate * 1000)) + 1 <= maxLabels) {
      stepS = candidate;
      break;
    }
  }
  const ticks: number[] = [];
  for (let t = 0; t <= span; t += stepS * 1000) {
    ticks.push(t);
  }
  return { unit, ticks };
}

/** Milliseconds per relative tick unit. */
export const TICK_UNIT_MS: Record<TickUnit, number> = {
  s: 1000,
  min: 60_000,
  h: 3_600_000,
};

/** The label of one relative x tick: the offset in its unit, whole when the
 *  step is whole and with one decimal when it is not (the half-hour steps of
 *  the hours list, UI-SPEC Chart Contract), so adjacent gridlines never print
 *  the same rounded label ("0 2 3 5" for a 5.5 h span read 0 1.5 3 4.5 5.5). */
export function relativeTickLabel(
  offsetMs: number,
  unit: TickUnit,
  lang: Lang,
): string {
  const value = offsetMs / TICK_UNIT_MS[unit];
  return formatDecimal(lang, value, Number.isInteger(value) ? 0 : 1) ?? "";
}

/** Expand a trace into its drawable points in time/power space (D-11).
 *
 *  ``k`` 1 places sample `i` at `i * step_ms`; ``k`` > 1 places a bucket's two
 *  values at 0.25 and 0.75 of the bucket width (`k * step_ms`), in time order, so
 *  a one-sample spike survives. A null value is kept so the line can break. */
export function tracePoints(trace: Trace): TracePoint[] {
  const step = trace.step_ms;
  const out: TracePoint[] = [];
  if (trace.k <= 1) {
    for (let i = 0; i < trace.w.length; i += 1) {
      out.push({ t: i * step, w: trace.w[i] });
    }
    return out;
  }
  const bucket = trace.k * step;
  for (let j = 0; j * 2 < trace.w.length; j += 1) {
    out.push({ t: (j + 0.25) * bucket, w: trace.w[2 * j] });
    out.push({ t: (j + 0.75) * bucket, w: trace.w[2 * j + 1] });
  }
  return out;
}

/** Format a number for an SVG path with at most two decimals. */
function coord(value: number): string {
  return (Math.round(value * 100) / 100).toString();
}

/** An SVG path `d` over pixel points in order, starting a new `M` after each null. */
export function linePath(points: readonly PixelPoint[]): string {
  let d = "";
  let drawing = false;
  for (const point of points) {
    if (point === null) {
      drawing = false;
      continue;
    }
    d += `${drawing ? "L" : "M"}${coord(point.x)} ${coord(point.y)} `;
    drawing = true;
  }
  return d.trim();
}

/** A gap band: the x and width (px) of a break wider than the 4 px floor. */
export interface GapBand {
  x: number;
  w: number;
}

/** The gap bands of `points` over a `spanMs` span drawn `plotW` px wide.
 *
 *  Only breaks wider than 4 px are returned (UI-SPEC Chart Contract: a narrower
 *  break would smear the dot pattern). */
export function gapBands(
  points: readonly TracePoint[],
  spanMs: number,
  plotW: number,
): GapBand[] {
  const bands: GapBand[] = [];
  if (spanMs <= 0 || plotW <= 0) {
    return bands;
  }
  const xOf = (t: number): number => (t / spanMs) * plotW;
  let lastT: number | null = null;
  let inGap = false;
  for (const point of points) {
    if (point.w === null) {
      inGap = true;
      continue;
    }
    if (inGap && lastT !== null) {
      const x = xOf(lastT);
      const w = xOf(point.t) - x;
      if (w > 4) {
        bands.push({ x, w });
      }
    }
    inGap = false;
    lastT = point.t;
  }
  return bands;
}

/** How many more runs a Load more page offers: at most 8, never below 0. */
export function moreCount(total: number, loaded: number): number {
  return Math.max(0, Math.min(8, total - loaded));
}

/** The next page of starts after `loaded` of `starts`, at most 8 (D-11). */
export function nextStarts(starts: readonly number[], loaded: number): number[] {
  return starts.slice(loaded, loaded + 8);
}

/** The loaded starts that are still in the current occurrence starts (S18).
 *
 *  A dismissed run leaves the evidence's current starts but stays in the traces
 *  session cache, so its loaded run must not be drawn; a start that returns
 *  (Undo or Restore) returns to the result without a reload. The loaded order is
 *  preserved, so the tiles keep their positions. */
export function visibleLoadedStarts(
  loaded: readonly number[],
  current: readonly number[],
): number[] {
  const present = new Set(current);
  return loaded.filter((start) => present.has(start));
}

/** The ms-since-the-rise x of a compare median value at flat index `j` (D-13).
 *
 *  ``k`` 1 is one value per grid step (``j * step_ms``); ``k`` > 1 places a
 *  bucket's interleaved pair at 0.25 and 0.75 of the bucket width, so a bucket's
 *  two extremes sit inside their own time span. */
export function medianSampleT(trace: CompareTrace, j: number): number {
  if (trace.k <= 1) {
    return j * trace.step_ms;
  }
  const bucket = Math.floor(j / 2);
  return (bucket + (j % 2 === 1 ? 0.75 : 0.25)) * trace.k * trace.step_ms;
}

/** The ms-since-the-rise x of a compare band value at bucket `i` (D-13).
 *
 *  The p10/p90 series carry one value per bucket, so a band point sits at the
 *  bucket's centre (``k`` 1 is one value per grid step). */
export function bandSampleT(trace: CompareTrace, i: number): number {
  if (trace.k <= 1) {
    return i * trace.step_ms;
  }
  return (i + 0.5) * trace.k * trace.step_ms;
}

/** The band area path between p10 and p90 across aligned samples (D-13).
 *
 *  Each finite stretch (a run of indices where both percentiles are finite) is
 *  closed separately, so a null breaks the band the way it breaks the line. */
export function bandPath(
  p10: readonly (number | null)[],
  p90: readonly (number | null)[],
  xAt: (index: number) => number,
  yAt: (value: number) => number,
): string {
  const len = Math.min(p10.length, p90.length);
  let d = "";
  let upper: string[] = [];
  let lower: string[] = [];
  const flush = (): void => {
    if (upper.length >= 2) {
      const back = [...lower].reverse();
      d += `M${upper.join(" L ")} L${back.join(" L ")} Z `;
    }
    upper = [];
    lower = [];
  };
  for (let i = 0; i < len; i += 1) {
    const lo = p10[i];
    const hi = p90[i];
    if (lo === null || hi === null) {
      flush();
      continue;
    }
    upper.push(`${coord(xAt(i))} ${coord(yAt(hi))}`);
    lower.push(`${coord(xAt(i))} ${coord(yAt(lo))}`);
  }
  flush();
  return d.trim();
}

/** The largest finite value of a compare series, or null when it has none. */
export function seriesPeak(values: readonly (number | null)[] | null): number | null {
  if (values === null) {
    return null;
  }
  let peak: number | null = null;
  for (const value of values) {
    if (value === null) {
      continue;
    }
    peak = peak === null ? value : Math.max(peak, value);
  }
  return peak;
}

/** The ms-since-the-rise span of a compare median series (its last finite x). */
export function traceSpan(trace: CompareTrace): number {
  let last = 0;
  for (let j = 0; j < trace.median.length; j += 1) {
    if (trace.median[j] !== null) {
      last = j;
    }
  }
  return medianSampleT(trace, last);
}

// --- Preview / residual absolute chart geometry (UI-SPEC S8, Chart Contract) --

/** The preview-trace plot margins (UI-SPEC S8: L44 R12 T24 B28). */
export const PREVIEW_MARGIN = { left: 44, right: 12, top: 24, bottom: 28 } as const;

/** The preview-trace box height: 160 px wide, 144 px narrow (UI-SPEC S8). */
export const PREVIEW_CHART_H = { wide: 160, narrow: 144 } as const;

/** The preview-trace plot size at container width `cw` (UI-SPEC S8). */
export function previewPlotSize(cw: number): PlotSize {
  const w = Math.max(1, cw - PREVIEW_MARGIN.left - PREVIEW_MARGIN.right);
  const total = cw >= 540 ? PREVIEW_CHART_H.wide : PREVIEW_CHART_H.narrow;
  return { w, h: Math.max(1, total - PREVIEW_MARGIN.top - PREVIEW_MARGIN.bottom) };
}

/** An absolute-time trace point: t is epoch milliseconds since the tick origin. */
export interface AbsolutePoint {
  t: number;
  w: number | null;
}

/** Expand a trace into absolute-time points (D-11), the same bucket rule as
 *  :func:`tracePoints` but placed on the absolute ms axis. */
export function absoluteTracePoints(trace: Trace): AbsolutePoint[] {
  const step = trace.step_ms;
  const out: AbsolutePoint[] = [];
  if (trace.k <= 1) {
    for (let i = 0; i < trace.w.length; i += 1) {
      out.push({ t: trace.start_ms + i * step, w: trace.w[i] });
    }
    return out;
  }
  const bucket = trace.k * step;
  for (let j = 0; j * 2 < trace.w.length; j += 1) {
    out.push({ t: trace.start_ms + (j + 0.25) * bucket, w: trace.w[2 * j] });
    out.push({ t: trace.start_ms + (j + 0.75) * bucket, w: trace.w[2 * j + 1] });
  }
  return out;
}

/** The pixel x of an absolute ms within `[fromMs, toMs]` over `plotW` px. */
export function absoluteX(
  ms: number,
  fromMs: number,
  toMs: number,
  plotW: number,
): number {
  const span = toMs - fromMs;
  if (span <= 0) {
    return 0;
  }
  return ((ms - fromMs) / span) * plotW;
}

// --- Residual chart absolute geometry and rules (UI-SPEC S9, D-07) ----------

/** The residual chart's plot margins (UI-SPEC S9: L44 R12 T12 B40). */
export const RESIDUAL_MARGIN = { left: 44, right: 12, top: 12, bottom: 40 } as const;

/** The residual chart's total heights (px) wide / narrow (UI-SPEC S9). */
export const RESIDUAL_CHART_H = { wide: 240, narrow: 200 } as const;

/** The residual chart's plot size at container width `cw` (UI-SPEC S9). */
export function residualPlotSize(cw: number): PlotSize {
  const w = Math.max(1, cw - RESIDUAL_MARGIN.left - RESIDUAL_MARGIN.right);
  const total = cw >= 540 ? RESIDUAL_CHART_H.wide : RESIDUAL_CHART_H.narrow;
  return { w, h: Math.max(1, total - RESIDUAL_MARGIN.top - RESIDUAL_MARGIN.bottom) };
}

/** The four residual ranges (seconds) and the default (6 h, D-07). */
export const RESIDUAL_RANGES = [3600, 21600, 86400, 604800] as const;
export type ResidualRange = (typeof RESIDUAL_RANGES)[number];
export const RESIDUAL_DEFAULT_RANGE: ResidualRange = 21600;

/** Whether a range offers the window-selection draw layer (D-07).
 *
 *  Drawing works at 1 h and 6 h only; at 24 h and 7 d a tap zooms to a 6 h view
 *  instead. This is the one gate the chart and the window selection share. */
export function drawEnabled(rangeS: number): boolean {
  return rangeS === 3600 || rangeS === 21600;
}

/** Whether a pointer gesture is a tap rather than a drag (UI-SPEC click slop).
 *
 *  Any pointer travel under 8 px (Euclidean, either axis) is a tap. */
export function isTap(dxPx: number, dyPx: number): boolean {
  return Math.hypot(dxPx, dyPx) < 8;
}

/** The end ms of a 6 h view centred on `ms`, clamped to the buffer start + 6 h
 *  and to `now` (D-07). */
export function zoomEnd(
  ms: number,
  bufferStartMs: number | null,
  nowMs: number,
): number {
  const half = 3 * 3_600_000;
  const minEnd = (bufferStartMs ?? -Infinity) + 2 * half;
  return Math.min(Math.max(ms + half, minEnd), nowMs);
}

/** Whether Earlier is offered: the view start is past the buffer start (S9). */
export function earlierEnabled(
  startMs: number,
  bufferStartMs: number | null,
): boolean {
  return bufferStartMs !== null && startMs > bufferStartMs;
}

/** Whether Later is offered: the view does not already end at now (S9). */
export function laterEnabled(endMs: number, nowMs: number): boolean {
  return endMs < nowMs;
}

/** The residual chart's x-tick step (whole minutes) for a range and plot width.
 *
 *  Aligned to wall-clock multiples (UI-SPEC Absolute tick plan): 1 h -> 10 / 20
 *  min, 6 h -> 60 / 120, 24 h -> 180 / 360, 7 d -> 1440 / 2880 (every local
 *  midnight / every second local midnight). Wide means the plot is >= 484 px. */
export function residualTickStepMin(rangeS: number, plotW: number): number {
  const wide = plotW >= 484;
  switch (rangeS) {
    case 3600:
      return wide ? 10 : 20;
    case 21600:
      return wide ? 60 : 120;
    case 86400:
      return wide ? 180 : 360;
    case 604800:
      return wide ? 1440 : 2880;
    default:
      return wide ? 60 : 120;
  }
}

/** The label widths (px) the fit rule uses (UI-SPEC Fit check). */
export const RESIDUAL_LABEL_PX = { clock: 34, day: 58 } as const;

/** Drop every second tick while the closest neighbour pitch is under
 *  `labelPx + 8` px, so labels can never touch (UI-SPEC Fit check). */
export function thinTicks(
  ticks: readonly number[],
  spanMs: number,
  plotW: number,
  labelPx: number,
): number[] {
  if (ticks.length < 2 || spanMs <= 0) {
    return [...ticks];
  }
  let minPitch = Infinity;
  for (let i = 1; i < ticks.length; i += 1) {
    minPitch = Math.min(minPitch, (plotW * (ticks[i] - ticks[i - 1])) / spanMs);
  }
  if (minPitch >= labelPx + 8) {
    return [...ticks];
  }
  return ticks.filter((_, i) => i % 2 === 0);
}

/** The residual chart's x-tick instants over `[toMs - rangeS*1000, toMs]` in `tz`.
 *
 *  Ticks sit on wall-clock multiples of the range's step (DST-correct, via
 *  :func:`absoluteTicks`); the fit rule drops every second tick when the pitch
 *  is under the label width + 8 px. */
export function residualTicks(
  toMs: number,
  rangeS: number,
  plotW: number,
  tz: string,
): number[] {
  const span = Math.max(1, rangeS * 1000);
  const step = residualTickStepMin(rangeS, plotW);
  const ticks = absoluteTicks(toMs - span, toMs, tz, step);
  const labelPx = rangeS === 604800 ? RESIDUAL_LABEL_PX.day : RESIDUAL_LABEL_PX.clock;
  return thinTicks(ticks, span, plotW, labelPx);
}

/** Which residual ticks carry a day second line (UI-SPEC Fit check).
 *
 *  The first tick and every local midnight; the first tick's day line is dropped
 *  when the next tick is a midnight at a pitch below 66 px (58 + 8), so the
 *  midnight tick keeps its own. */
export function dayLineMask(
  ticks: readonly number[],
  tz: string,
  spanMs: number,
  plotW: number,
): boolean[] {
  if (ticks.length === 0) {
    return [];
  }
  const mask = ticks.map((ms, i) => i === 0 || isLocalMidnight(ms, tz));
  if (ticks.length >= 2 && mask[0] && mask[1] && spanMs > 0) {
    const pitch = (plotW * (ticks[1] - ticks[0])) / spanMs;
    if (pitch < 66) {
      mask[0] = false;
    }
  }
  return mask;
}
