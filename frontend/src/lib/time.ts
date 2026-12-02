// HA-zone wall-clock <-> UTC helpers for the panel charts (UI-SPEC Formatters).
//
// Pure: no DOM, no Lit, no `process.env.TZ` and never a browser-zone getter. The
// zone always comes in as an explicit `timeZone`, so a test that runs the whole
// file in a different process zone gets identical results. The fold rule mirrors
// `engine/capture/window.py` (a local wall time can be ok, ambiguous or
// nonexistent on a DST day).

/** The zone's UTC offset in milliseconds at instant `ms`. */
export function offsetMs(tz: string, ms: number): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(new Date(ms));
  const byType: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") {
      byType[part.type] = part.value;
    }
  }
  const wallAsUtc = Date.UTC(
    Number(byType.year),
    Number(byType.month) - 1,
    Number(byType.day),
    Number(byType.hour),
    Number(byType.minute),
    Number(byType.second),
  );
  const instant = Math.floor(ms / 1000) * 1000;
  return wallAsUtc - instant;
}

/** The wall-clock fields of `ms` in `tz`, as the UTC epoch of those fields. */
function wallAsUtc(ms: number, tz: string): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(new Date(ms));
  const byType: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") {
      byType[part.type] = part.value;
    }
  }
  return Date.UTC(
    Number(byType.year),
    Number(byType.month) - 1,
    Number(byType.day),
    Number(byType.hour),
    Number(byType.minute),
    Number(byType.second),
  );
}

/** The result of mapping a local wall time to a UTC instant. */
export interface WallToUtc {
  kind: "ok" | "ambiguous" | "nonexistent";
  ms: number | null;
}

const WALL_RE =
  /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:Z)?$/;

/** Every UTC instant (`YYYY-MM-DDTHH:MM[:SS]`) matching a local wall time in `tz`.
 *
 *  Probe the zone's offset a half-day either side, so both offsets of a
 *  transition day are seen; a candidate is valid only when its formatted wall
 *  time equals the requested one. Sorted ascending: zero instants for a
 *  nonexistent wall time, two for an ambiguous one. */
export function wallInstants(wall: string, tz: string): number[] {
  const match = WALL_RE.exec(wall.trim());
  if (match === null) {
    return [];
  }
  const [, y, mo, d, h, mi, s] = match;
  const wallEpoch = Date.UTC(
    Number(y),
    Number(mo) - 1,
    Number(d),
    Number(h),
    Number(mi),
    Number(s ?? "0"),
  );
  const offsets = new Set<number>([
    offsetMs(tz, wallEpoch - 43_200_000),
    offsetMs(tz, wallEpoch + 43_200_000),
    offsetMs(tz, wallEpoch),
  ]);
  const valid: number[] = [];
  for (const offset of offsets) {
    const utc = wallEpoch - offset;
    if (wallAsUtc(utc, tz) === wallEpoch && !valid.includes(utc)) {
      valid.push(utc);
    }
  }
  return valid.sort((a, b) => a - b);
}

/** Map a local wall time (`YYYY-MM-DDTHH:MM[:SS]`) in `tz` to a UTC instant.
 *
 *  ``ok`` carries the instant; ``ambiguous`` when the wall time occurs twice on a
 *  fall-back day; ``nonexistent`` when it is skipped on a spring-forward day.
 *  A malformed string is ``nonexistent`` with no instant (never a guess). */
export function wallToUtc(wall: string, tz: string): WallToUtc {
  const valid = wallInstants(wall, tz);
  if (valid.length === 1) {
    return { kind: "ok", ms: valid[0] };
  }
  if (valid.length > 1) {
    return { kind: "ambiguous", ms: null };
  }
  return { kind: "nonexistent", ms: null };
}

/** The wall-clock hour and minute of `ms` in `tz`, 24-hour (HA zone).
 *
 *  Composed with `hourCycle: "h23"` so midnight is `hour` 0, never 24. */
export function wallHourMin(
  ms: number,
  tz: string,
): { hour: number; minute: number } {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    hourCycle: "h23",
    hour: "2-digit",
    minute: "2-digit",
  }).formatToParts(new Date(ms));
  const byType: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") {
      byType[part.type] = part.value;
    }
  }
  return { hour: Number(byType.hour), minute: Number(byType.minute) };
}

/** Whether an instant's wall-clock time in `tz` is exactly local midnight. */
export function isLocalMidnight(ms: number, tz: string): boolean {
  const { hour, minute } = wallHourMin(ms, tz);
  return hour === 0 && minute === 0;
}

/** The `datetime-local` value (`YYYY-MM-DDTHH:MM`) of `ms` in `tz`, or null. */
export function inputValue(ms: number | null | undefined, tz: string): string | null {
  if (ms === null || ms === undefined || Number.isNaN(Number(ms))) {
    return null;
  }
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).formatToParts(new Date(Number(ms)));
  const byType: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") {
      byType[part.type] = part.value;
    }
  }
  return `${byType.year}-${byType.month}-${byType.day}T${byType.hour}:${byType.minute}`;
}

/** The `datetime-local` value with seconds (`YYYY-MM-DDTHH:MM:SS`) of `ms` in
 *  `tz`, or null. The window-selection inputs use the 30 s step, so the seconds
 *  part always reads `00` or `30` (UI-SPEC S10 time inputs). */
export function inputValueSec(
  ms: number | null | undefined,
  tz: string,
): string | null {
  if (ms === null || ms === undefined || Number.isNaN(Number(ms))) {
    return null;
  }
  const byType: Record<string, string> = {};
  for (const part of new Intl.DateTimeFormat("en-US", {
    timeZone: tz,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(new Date(Number(ms)))) {
    if (part.type !== "literal") {
      byType[part.type] = part.value;
    }
  }
  return `${byType.year}-${byType.month}-${byType.day}T${byType.hour}:${byType.minute}:${byType.second}`;
}

/** The absolute-axis tick instants (ms) on wall-clock multiples of `stepMin`.
 *
 *  The ticks sit on wall-clock multiples in `tz` between `fromMs` and `toMs`
 *  inclusive, so a DST day keeps its wall-clock alignment. A tick whose wall
 *  time is skipped or repeated on a transition day does not resolve through
 *  `wallToUtc` and is DROPPED, not offset-resolved: on a DST-transition day
 *  such a chart tick simply disappears. */
export function absoluteTicks(
  fromMs: number,
  toMs: number,
  tz: string,
  stepMin: number,
): number[] {
  const stepMs = Math.max(1, Math.round(stepMin)) * 60_000;
  const wallFrom = wallAsUtc(fromMs, tz);
  const wallTo = wallAsUtc(toMs, tz);
  const out: number[] = [];
  let tick = Math.ceil(wallFrom / stepMs) * stepMs;
  for (; tick <= wallTo; tick += stepMs) {
    const date = new Date(tick);
    const wall =
      `${String(date.getUTCFullYear()).padStart(4, "0")}-` +
      `${String(date.getUTCMonth() + 1).padStart(2, "0")}-` +
      `${String(date.getUTCDate()).padStart(2, "0")}T` +
      `${String(date.getUTCHours()).padStart(2, "0")}:` +
      `${String(date.getUTCMinutes()).padStart(2, "0")}`;
    const resolved = wallToUtc(wall, tz);
    if (resolved.ms !== null) {
      out.push(resolved.ms);
    }
  }
  return out;
}

// The preview-trace tick steps (UI-SPEC Chart Contract preview rule).
const PREVIEW_STEPS_MIN = [1, 2, 5, 10, 15, 30, 60, 120, 180, 360];
// A `HH:mm` label is about 34 px; the pitch must clear it by 8 px.
const PREVIEW_MIN_PITCH_PX = 42;

/** The preview-trace tick step (whole minutes): the smallest nice step whose
 *  pitch `plotPx x step / lengthMs` is at least 42 px (UI-SPEC preview rule). */
export function previewStepMin(plotPx: number, lengthMs: number): number {
  if (lengthMs <= 0 || plotPx <= 0) {
    return PREVIEW_STEPS_MIN[PREVIEW_STEPS_MIN.length - 1];
  }
  for (const step of PREVIEW_STEPS_MIN) {
    const pitch = (plotPx * step * 60_000) / lengthMs;
    if (pitch >= PREVIEW_MIN_PITCH_PX) {
      return step;
    }
  }
  return PREVIEW_STEPS_MIN[PREVIEW_STEPS_MIN.length - 1];
}
