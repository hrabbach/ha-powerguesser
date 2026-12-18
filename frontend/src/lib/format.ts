// Display formatters: the one place where every figure the panel prints is produced.
//
// `test/format.test.ts` pins each formatter against
// `tests/fixtures/panel/golden.json`, the fixed contract of these formatters.
// Units W, Wh, kWh, min, h and d are never translated; only the decimal
// separator follows the language.
//
// Pure: no DOM, no Lit. A null or undefined input returns null, so a view can
// print `common.na` — never 0 (UI-SPEC Data rules).
import { t, type Lang } from "./i18n.ts";

/** Python's `round`: round-half-to-even on the double value. */
export function pyRound(x: number): number {
  const floor = Math.floor(x);
  if (x - floor === 0.5) {
    return floor % 2 === 0 ? floor : floor + 1;
  }
  return Math.round(x);
}

/** The language's decimal separator. */
function separator(lang: Lang): string {
  return lang === "de" ? "," : ".";
}

/** `value` fixed to `digits` decimals with the language's decimal separator.
 *
 * `Number.prototype.toFixed` reproduces Python's `f"{value:.2f}"` on the exact
 * double (Python 12.375 -> "12.38" rounds up; 1.005 -> "1.00" rounds down
 * because its double sits just below the decimal half). `Intl.NumberFormat`
 * does not: its half-up rounding prints "1.01" for 1.005, which would break the
 * golden parity this fixture pins. */
function fixed(lang: Lang, value: number, digits: number): string {
  return value.toFixed(digits).replace(".", separator(lang));
}

/** ``<1 min`` below a minute, whole minutes below an hour, else ``H h M min``. */
export function formatDuration(durS: number | null | undefined): string | null {
  if (durS === null || durS === undefined) {
    return null;
  }
  const seconds = Number(durS);
  if (seconds < 60) {
    return "<1 min";
  }
  const minutes = pyRound(seconds / 60);
  if (minutes < 60) {
    return `${minutes} min`;
  }
  const hours = Math.floor(minutes / 60);
  const rem = minutes - hours * 60;
  return `${hours} h ${rem} min`;
}

/** Whole Wh below 1000, else ``X.XX kWh`` with the language's decimal mark. */
export function formatEnergyWh(
  lang: Lang,
  wh: number | null | undefined,
): string | null {
  if (wh === null || wh === undefined) {
    return null;
  }
  const rounded = pyRound(Number(wh));
  if (rounded >= 1000) {
    return `${fixed(lang, rounded / 1000, 2)} kWh`;
  }
  return `${rounded} Wh`;
}

/** Minutes below an hour, whole hours below 48 h, else ``D d H h``. */
export function formatGap(seconds: number | null | undefined): string | null {
  if (seconds === null || seconds === undefined) {
    return null;
  }
  const value = Number(seconds);
  const minutes = pyRound(value / 60);
  if (minutes < 60) {
    return `${minutes} min`;
  }
  const hours = pyRound(value / 3600);
  if (hours < 48) {
    return `${hours} h`;
  }
  const days = Math.floor(hours / 24);
  const remHours = hours - days * 24;
  return `${days} d ${remHours} h`;
}

/** A minute of day as ``HH:MM``, modulo 1440, or null for a missing/NaN value.
 *
 *  A null, undefined or NaN input returns null so the view prints `common.na`
 *  alone, like every other formatter here (a coerced ``00:00`` would be a
 *  plausible lie, not an absence). */
export function formatClock(
  minuteOfDay: number | null | undefined,
): string | null {
  if (minuteOfDay === null || minuteOfDay === undefined) {
    return null;
  }
  const value = Number(minuteOfDay);
  if (Number.isNaN(value)) {
    return null;
  }
  const raw = Math.trunc(value);
  const minute = ((raw % 1440) + 1440) % 1440;
  const hours = String(Math.floor(minute / 60)).padStart(2, "0");
  const mins = String(minute % 60).padStart(2, "0");
  return `${hours}:${mins}`;
}

/** The When stamp of the review lists in ``timeZone``: ``%a YYYY-MM-DD HH:MM``.
 *
 * Composed from `Intl.DateTimeFormat.formatToParts` with `hourCycle: "h23"`, so
 * it is 24-hour and rendered in the panel's Home Assistant time zone, never the
 * browser's. */
export function formatWhen(
  ms: number | null | undefined,
  timeZone: string,
  lang: Lang,
): string | null {
  if (ms === null || ms === undefined) {
    return null;
  }
  // `new Date(NaN)` makes `formatToParts` throw a RangeError and crash the
  // render, so a NaN input returns null like the sibling formatters and the
  // view prints `common.na` (review !24).
  if (Number.isNaN(Number(ms))) {
    return null;
  }
  const parts = new Intl.DateTimeFormat(lang, {
    timeZone,
    weekday: "short",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(Number(ms)));
  const byType: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") {
      byType[part.type] = part.value;
    }
  }
  return `${byType.weekday} ${byType.year}-${byType.month}-${byType.day} ${byType.hour}:${byType.minute}`;
}

/** A local calendar day in ``timeZone`` as ``YYYY-MM-DD`` (UI-SPEC Formatters).
 *
 *  Used for the drift since-date; the date is stamped in the HA zone, never the
 *  browser's. A null, undefined or NaN input returns null (the view prints
 *  `common.na`), like the sibling formatters. */
export function formatDay(
  ms: number | null | undefined,
  timeZone: string,
): string | null {
  if (ms === null || ms === undefined || Number.isNaN(Number(ms))) {
    return null;
  }
  const byType = byTypeOf(
    new Intl.DateTimeFormat("en", {
      timeZone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(new Date(Number(ms))),
  );
  return `${byType.year}-${byType.month}-${byType.day}`;
}

/** A from–to range in the HA zone (UI-SPEC Formatters).
 *
 *  Same calendar day: ``Tue 2026-11-24 08:00 – 14:00``; across days:
 *  ``2026-11-23 14:00 – 2026-11-24 14:00``. The separator is an en dash
 *  surrounded by spaces. A null or NaN endpoint returns null. */
export function formatRange(
  fromMs: number | null | undefined,
  toMs: number | null | undefined,
  timeZone: string,
  lang: Lang,
): string | null {
  if (
    fromMs === null ||
    fromMs === undefined ||
    toMs === null ||
    toMs === undefined ||
    Number.isNaN(Number(fromMs)) ||
    Number.isNaN(Number(toMs))
  ) {
    return null;
  }
  const formatter = new Intl.DateTimeFormat(lang, {
    timeZone,
    weekday: "short",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const from = byTypeOf(formatter.formatToParts(new Date(Number(fromMs))));
  const to = byTypeOf(formatter.formatToParts(new Date(Number(toMs))));
  const fromDate = `${from.year}-${from.month}-${from.day}`;
  const toDate = `${to.year}-${to.month}-${to.day}`;
  // Some locales (German with a numeric day) abbreviate the weekday with a
  // trailing period ("Di."); the UI-SPEC writes it bare ("Mo 11-24"), so it is
  // dropped while the other locales are unaffected.
  const weekday = from.weekday.replace(/\.$/, "");
  if (fromDate === toDate) {
    return `${weekday} ${fromDate} ${from.hour}:${from.minute} – ${to.hour}:${to.minute}`;
  }
  return `${fromDate} ${from.hour}:${from.minute} – ${toDate} ${to.hour}:${to.minute}`;
}

/** A stored number rendered for an editable `<input>` (UI-SPEC S71 "Inputs").
 *
 *  The locale's decimal mark with **no grouping** (en `0.001`, de `0,001`), so the
 *  field shows exactly the stored number and nothing is lost on the round trip.
 *  Distinct from `formatCount` (which groups) and `formatCost` (2..4 digits, an em
 *  dash for a missing value): a missing, null or non-finite value renders as the
 *  blank field the admin sees, never a placeholder or a plausible zero. */
export function formatInputNumber(
  lang: Lang,
  n: number | null | undefined,
): string {
  if (n === null || n === undefined || !Number.isFinite(n)) {
    return "";
  }
  return new Intl.NumberFormat(lang, {
    useGrouping: false,
    maximumFractionDigits: 20,
  }).format(Number(n));
}

/** Parse an editable number field into a number, `null` or `NaN` (UI-SPEC S71).
 *
 *  One `.` or `,` is the decimal mark; spaces, no-break spaces and narrow
 *  no-break spaces are trimmed. Blank (or all-whitespace) text is `null` (the
 *  server reads it as "unset" for an optional price or limit); text that is not a
 *  single number is `NaN`, which the card refuses with `settings.err.number`.
 *
 *  This is a SYNTAX check only: ranges and every cross-field rule stay the
 *  server's (D-10). A second decimal mark (`1.2.3`) or any other character is
 *  `NaN`, never a best-effort number. */
export function parseInputNumber(text: string): number | null {
  const trimmed = String(text).replace(/[\s\u00a0\u202f]/g, "");
  if (trimmed === "") {
    return null;
  }
  const normalized = trimmed.replace(/,/g, ".");
  if (!/^[+-]?(\d+(\.\d*)?|\.\d+)$/.test(normalized)) {
    return Number.NaN;
  }
  const value = Number(normalized);
  return Number.isFinite(value) ? value : Number.NaN;
}

/** The non-literal parts of a `formatToParts` result, keyed by type. */
function byTypeOf(parts: Intl.DateTimeFormatPart[]): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of parts) {
    if (part.type !== "literal") {
      out[part.type] = part.value;
    }
  }
  return out;
}

/** A share as a percentage with exactly one decimal (``Intl``). */
export function formatPercent(
  lang: Lang,
  share: number | null | undefined,
): string | null {
  if (share === null || share === undefined) {
    return null;
  }
  return new Intl.NumberFormat(lang, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
    useGrouping: false,
  }).format(Number(share) * 100);
}

/** A number with a fixed number of decimals (``Intl``, no grouping). */
export function formatDecimal(
  lang: Lang,
  value: number | null | undefined,
  digits: number,
): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  return new Intl.NumberFormat(lang, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    useGrouping: false,
  }).format(Number(value));
}

/** A file size in decimal (SI) units (UI-SPEC Formatters, Share page).
 *
 *  A missing or non-finite size prints `common.na` (never 0). Below 1 000 the
 *  size is ``{n} B``; below 1 000 000 it is ``{x} kB`` with one decimal, capped
 *  at 999.9 kB so a size just under 1 MB never rounds up to 1000.0 kB or to MB;
 *  from 1 000 000 it is ``{x} MB`` with two decimals, so a 2 MiB limit reads
 *  ``2.10 MB``, never ``2 MB``. The decimal mark follows `Intl` (a comma in
 *  German); the units are not translated. */
export function formatBytes(
  lang: Lang,
  n: number | null | undefined,
): string {
  if (n === null || n === undefined || !Number.isFinite(n)) {
    return t(lang, "common.na");
  }
  const size = Number(n);
  const decimals = (value: number, digits: number): string =>
    new Intl.NumberFormat(lang, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
      useGrouping: false,
    }).format(value);
  if (size < 1000) {
    return `${decimals(size, 0)} B`;
  }
  if (size < 1_000_000) {
    return `${decimals(Math.min(size / 1000, 999.9), 1)} kB`;
  }
  return `${decimals(size / 1_000_000, 2)} MB`;
}

/** A step as ``+N W`` (whole watts via `pyRound`), or null for a missing step.
 *
 *  The step is never ``n/a`` glued to a unit: a missing value returns null so
 *  the view prints `common.na` alone (a bare ``n/a`` would read as a value). */
/** An elapsed time as ``m:ss`` below an hour, ``h:mm:ss`` from it (UI-SPEC S58).
 *
 *  Language-neutral and zero-padded, so a run's elapsed figure reads the same in
 *  both languages. A null, undefined or non-finite input returns null (the view
 *  prints `common.na`); a negative value (a clock skew) is clamped to 0 so it
 *  never prints a negative time. The browser time zone is never read. */
export function formatElapsed(
  seconds: number | null | undefined,
): string | null {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) {
    return null;
  }
  const total = Math.max(0, Math.floor(Number(seconds)));
  const secs = String(total % 60).padStart(2, "0");
  const mins = Math.floor(total / 60) % 60;
  const hours = Math.floor(total / 3600);
  if (hours > 0) {
    return `${hours}:${String(mins).padStart(2, "0")}:${secs}`;
  }
  return `${mins}:${secs}`;
}

/** A token or candidate count, grouped by the language (UI-SPEC S58; D-22).
 *
 *  An integer through `Intl.NumberFormat(lang, { maximumFractionDigits: 0 })`
 *  with the locale's default grouping, so en reads ``12,340`` and de ``12.340``;
 *  below 1000 it is plain digits. A null, undefined or non-finite input returns
 *  null (the view prints `common.na`, never 0). The browser time zone is never
 *  read. */
export function formatCount(
  lang: Lang,
  n: number | null | undefined,
): string | null {
  if (n === null || n === undefined || !Number.isFinite(n)) {
    return null;
  }
  return new Intl.NumberFormat(lang, { maximumFractionDigits: 0 }).format(
    Number(n),
  );
}

/** A cost as a bare number with the locale's decimal mark (UI-SPEC S58; D-22).
 *
 *  2 to 4 fraction digits, no grouping, no currency symbol and no unit: the
 *  user's own price unit is stated by the header aria-label and the cell titles.
 *  A null, undefined or non-finite input prints U+2014 ``—`` (the "cost is
 *  unset" mark); a negative zero is normalised to ``0.00``. The browser time
 *  zone is never read.
 *
 *  `Intl.NumberFormat` rounds half-expand here while the month-cost sensor
 *  rounds Python half-even at 4 decimals, so the two can differ by 0.0001 only
 *  at an exact binary half-way value — display only, never the stored figure. */
export function formatCost(
  lang: Lang,
  value: number | null | undefined,
): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "\u2014";
  }
  const number = Number(value);
  return new Intl.NumberFormat(lang, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
    useGrouping: false,
  }).format(number === 0 ? 0 : number);
}

export function formatStep(stepW: number | null | undefined): string | null {
  if (stepW === null || stepW === undefined) {
    return null;
  }
  return `+${pyRound(Number(stepW))} W`;
}

/** A signed figure in a unit formatter's own text (UI-SPEC compare differences).
 *
 *  ``unitFormatter`` formats the magnitude (its rounded value and unit). A null
 *  value returns null. A zero value prints with no sign; a value whose magnitude
 *  renders exactly the zero text (e.g. ``-0.4 W`` rounding to ``0 W``) also prints
 *  with no sign, so a sub-unit rounding never shows a spurious ``−0 W``. Otherwise
 *  the sign is ``+`` or U+2212 ``−`` (the typographic minus the UI-SPEC uses). */
export function formatSigned(
  lang: Lang,
  value: number | null | undefined,
  unitFormatter: (magnitude: number) => string | null,
): string | null {
  if (value === null || value === undefined) {
    return null;
  }
  const number = Number(value);
  if (Number.isNaN(number)) {
    return null;
  }
  void lang;
  const magnitude = Math.abs(number);
  const text = unitFormatter(magnitude);
  if (text === null) {
    return null;
  }
  if (number === 0 || text === unitFormatter(0)) {
    return text;
  }
  return `${number < 0 ? "\u2212" : "+"}${text}`;
}

/** The localized short weekday names of `indices` (0 = Monday), in the given
 *  order, joined with ``", "``: ``[4, 0]`` gives ``"Fri, Mon"`` in en and
 *  ``"Fr, Mo"`` in de. Fixed 2024 dates in UTC are the source, so the names are
 *  stable and the order is exactly the order the server sent (UI-SPEC Data
 *  rules: the server's selection, never re-sorted). */
export function formatWeekdays(lang: Lang, indices: readonly number[]): string {
  const formatter = new Intl.DateTimeFormat(lang, {
    weekday: "short",
    timeZone: "UTC",
  });
  // 2024-01-01 is a Monday, so Date.UTC(2024, 0, 1 + i) is the weekday i.
  return indices
    .map((index) =>
      formatter.format(new Date(Date.UTC(2024, 0, 1 + (Number(index) || 0)))),
    )
    .join(", ");
}

/** The wall clock of ``ms`` in ``timeZone`` as ``HH:mm:ss`` (UI-SPEC Formatters).
 *
 *  Composed with `hourCycle: "h23"`, so it is always 24-hour and rendered in the
 *  Home Assistant time zone, never the browser's. A null, undefined or NaN input
 *  returns null (the view prints `common.na`), like the sibling formatters. */
export function formatClockSec(
  ms: number | null | undefined,
  timeZone: string,
): string | null {
  if (ms === null || ms === undefined || Number.isNaN(Number(ms))) {
    return null;
  }
  const byType = byTypeOf(
    new Intl.DateTimeFormat("en", {
      timeZone,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).formatToParts(new Date(Number(ms))),
  );
  return `${byType.hour}:${byType.minute}:${byType.second}`;
}

/** An absolute-axis day label ``Mon 11-23`` / ``Mo 11-23`` (UI-SPEC Chart Contract).
 *
 *  A short weekday then ``MM-DD`` in ``timeZone``; the German weekday's trailing
 *  period (``Mo.``) is stripped, like ``formatRange``. A null or NaN input
 *  returns null. */
export function formatAxisDay(
  ms: number | null | undefined,
  timeZone: string,
  lang: Lang,
): string | null {
  if (ms === null || ms === undefined || Number.isNaN(Number(ms))) {
    return null;
  }
  const byType = byTypeOf(
    new Intl.DateTimeFormat(lang, {
      timeZone,
      weekday: "short",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(new Date(Number(ms))),
  );
  const weekday = byType.weekday.replace(/\.$/, "");
  return `${weekday} ${byType.month}-${byType.day}`;
}

