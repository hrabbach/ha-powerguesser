// `lib/heatmap.ts`: the pure rules behind the Evidence card's weekday-by-hour
// heatmap (UI-SPEC S3; D-08..D-10). No DOM, no Lit, no I/O: every rule is a
// named, exported function with the UI-SPEC rule in its doc comment, so a
// node:test can pin it with fixed inputs (like `ui-state.ts`).

/** The evidence `heat` block: 7 x 24 wall-clock counts (row 0 = Monday) in `tz`. */
export interface Heat {
  tz: string;
  counts: number[][];
}

/** Which of the S3 states the section is in (UI-SPEC S3).
 *
 *  `none` = `n_runs` 0 (nothing to plot, no table, no legend); `unavailable` =
 *  no counts, or counts bucketed in a zone other than the HA zone (the caption
 *  must never name a zone the counts do not use); `table` = render the table. */
export type HeatState = "none" | "unavailable" | "table";

/** Map the stored heat block, the run count and the HA zone to the S3 state. */
export function heatState(
  heat: Heat | null | undefined,
  nRuns: number,
  haTz: string,
): HeatState {
  if (heat === null || heat === undefined || !Array.isArray(heat.counts)) {
    return "unavailable";
  }
  if (heat.tz !== haTz) {
    return "unavailable";
  }
  return nRuns > 0 ? "table" : "none";
}

/** The fill level of one cell: 0 for an empty cell, else 1..3 from `count / max`
 *  (f <= 1/3 -> 1, f <= 2/3 -> 2, else 3). Integer arithmetic keeps the exact
 *  thirds exact, so 33/100 is level 1 and 34/100 is level 2. */
export function cellLevel(count: number, max: number): 0 | 1 | 2 | 3 {
  const c = Math.max(0, Math.floor(count));
  const m = Math.max(0, Math.floor(max));
  if (c === 0 || m === 0) {
    return 0;
  }
  if (c * 3 <= m) {
    return 1;
  }
  if (c * 3 <= m * 2) {
    return 2;
  }
  return 3;
}

/** One legend swatch: the count range a level covers. */
export interface LegendRange {
  level: 0 | 1 | 2 | 3;
  from: number;
  to: number;
}

/** The legend rows for a heatmap whose largest cell is `max`: level 0, then the
 *  non-empty integer ranges derived from max (level 1 = 1..floor(m/3), level 2
 *  the next range, level 3 the rest). An empty range (from > to) is dropped, so
 *  a small max lists fewer levels. */
export function legendRanges(max: number): LegendRange[] {
  const m = Math.max(0, Math.floor(max));
  const third = Math.floor(m / 3);
  const twoThirds = Math.floor((2 * m) / 3);
  const candidates: LegendRange[] = [
    { level: 1, from: 1, to: third },
    { level: 2, from: third + 1, to: twoThirds },
    { level: 3, from: twoThirds + 1, to: m },
  ];
  const out: LegendRange[] = [{ level: 0, from: 0, to: 0 }];
  for (const range of candidates) {
    if (range.from <= range.to) {
      out.push(range);
    }
  }
  return out;
}

/** The orientation boundary, keyed to the heatmap's own width (UI-SPEC S3). */
export const HEAT_ORIENTATION_PX = 640;

/** Which way the table is laid out: at >= 640 px of its own width rows are
 *  weekdays (24 hour columns); below, rows are hours (7 weekday columns). */
export function orientation(cwPx: number): "weekdays" | "hours" {
  return cwPx >= HEAT_ORIENTATION_PX ? "weekdays" : "hours";
}

/** The largest cell of a heat block (0 for a missing or malformed block). */
export function maxCount(heat: Heat | null | undefined): number {
  let m = 0;
  for (const row of heat?.counts ?? []) {
    for (const count of row) {
      if (count > m) {
        m = count;
      }
    }
  }
  return m;
}

/** A `[from, to]` clock pair in the heatmap's 05:00-06:00 style (24 h, no AM/PM). */
export function hourBounds(hour: number): [string, string] {
  const pad = (h: number): string => String(h).padStart(2, "0");
  const from = ((Math.floor(hour) % 24) + 24) % 24;
  return [`${pad(from)}:00`, `${pad((from + 1) % 24)}:00`];
}
