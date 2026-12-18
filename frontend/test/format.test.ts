// Golden parity: every display formatter equals its Python original (SC2).
//
// `tests/fixtures/panel/golden.json` is the fixed contract of these formatters,
// and each test below pins one formatter against it, so a drift in the
// formatters fails a test. The paths are read relative to this file (never
// the cwd), matching the other suites.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  formatAxisDay,
  formatClock,
  formatClockSec,
  formatDay,
  formatDuration,
  formatEnergyWh,
  formatGap,
  formatRange,
  formatSigned,
  formatStep,
  formatWeekdays,
  formatWhen,
  pyRound,
} from "../src/lib/format.ts";
import * as fmt from "../src/lib/format.ts";
import { t } from "../src/lib/i18n.ts";

/** One `<value> -> <string>` case; a null input is the Python `n/a` case. */
interface PairRow {
  in: number | null;
  out: string;
}

/** One timestamp case: a UTC millisecond value stamped in a named zone. */
interface WhenRow {
  ms: number;
  tz: string;
  out: string;
}

interface Golden {
  clock: PairRow[];
  duration: PairRow[];
  energy: PairRow[];
  gap: PairRow[];
  when: WhenRow[];
}

const golden: Golden = JSON.parse(
  readFileSync(
    new URL("../../tests/fixtures/panel/golden.json", import.meta.url),
    "utf8",
  ),
) as Golden;

test("the golden fixture has exactly the five formatting keys", () => {
  assert.deepEqual(Object.keys(golden).sort(), [
    "clock",
    "duration",
    "energy",
    "gap",
    "when",
  ]);
});

test("the golden fixture is non-empty for every formatter", () => {
  for (const key of ["clock", "duration", "energy", "gap", "when"] as const) {
    assert.ok(golden[key].length > 0, `${key} must carry at least one case`);
  }
});

test("formatDuration matches the Python output for every golden case", () => {
  for (const row of golden.duration) {
    if (row.in === null) {
      assert.equal(row.out, "n/a", "Python prints n/a for a null duration");
      assert.equal(formatDuration(null), null);
    } else {
      assert.equal(formatDuration(row.in), row.out, `duration ${row.in}`);
    }
  }
});

test("formatEnergyWh matches the Python output for every golden case", () => {
  for (const row of golden.energy) {
    if (row.in === null) {
      assert.equal(row.out, "n/a", "Python prints n/a for a null energy");
      assert.equal(formatEnergyWh("en", null), null);
    } else {
      assert.equal(formatEnergyWh("en", row.in), row.out, `energy ${row.in}`);
    }
  }
});

test("formatGap matches the Python output for every golden case", () => {
  for (const row of golden.gap) {
    if (row.in === null) {
      assert.equal(row.out, "n/a", "Python prints n/a for a null gap");
      assert.equal(formatGap(null), null);
    } else {
      assert.equal(formatGap(row.in), row.out, `gap ${row.in}`);
    }
  }
});

test("formatClock matches the Python output for every golden case", () => {
  for (const row of golden.clock) {
    assert.equal(formatClock(row.in), row.out, `clock ${row.in}`);
  }
  // A missing or non-numeric minute is an absence, not a plausible midnight
  // (review !24): null is the module-wide contract.
  assert.equal(formatClock(null), null);
  assert.equal(formatClock(undefined), null);
  assert.equal(formatClock(Number.NaN), null);
});

test("the toFixed parity comment shows a genuinely rounding-up example", () => {
  const source = readFileSync(
    new URL("../src/lib/format.ts", import.meta.url),
    "utf8",
  );
  // 12.345's double is above its decimal half, so it rounds UP: the old comment
  // called it a rounds-down case and would mislead a maintainer into "fixing"
  // parity-critical code (review !24).
  assert.ok(
    !source.includes("12.345"),
    "the misleading 12.345 example must be gone (review !24)",
  );
  assert.ok(
    source.includes("12.375"),
    "the example must be a value that genuinely rounds up (review !24)",
  );
});

test("formatWhen matches the Python stamp for every golden case", () => {
  for (const row of golden.when) {
    assert.equal(
      formatWhen(row.ms, row.tz, "en"),
      row.out,
      `when ${row.ms} in ${row.tz}`,
    );
  }
});

test("formatWhen returns null for a NaN timestamp instead of throwing", () => {
  // `new Date(NaN)` makes `Intl.DateTimeFormat.formatToParts` throw a RangeError,
  // crashing the render; a NaN input returns null like the sibling formatters so
  // the view prints `common.na` (review !24).
  assert.equal(formatWhen(Number.NaN, "UTC", "en"), null);
  assert.equal(formatWhen(Number.NaN, "Europe/Berlin", "de"), null);
  // The null/undefined contract still holds.
  assert.equal(formatWhen(null, "UTC", "en"), null);
  assert.equal(formatWhen(undefined, "UTC", "en"), null);
});

test("German renders the kWh decimal with a comma", () => {
  assert.equal(formatEnergyWh("en", 1234.5), "1.23 kWh");
  assert.equal(formatEnergyWh("de", 1234.5), "1,23 kWh");
});

test("formatStep renders +N W by whole watts, or null for a missing step", () => {
  assert.equal(formatStep(2150), "+2150 W");
  assert.equal(formatStep(2150.4), "+2150 W");
  assert.equal(formatStep(0), "+0 W");
  assert.equal(formatStep(null), null);
  assert.equal(formatStep(undefined), null);
});

test("formatSigned prints the difference with a sign, U+2212 for negatives", () => {
  const watts = (v: number): string => `${pyRound(v)} W`;
  assert.equal(formatSigned("en", 120, watts), "+120 W");
  assert.equal(formatSigned("en", -180, formatDuration), "\u22123 min");
  // Zero prints with no sign, and a value whose magnitude rounds to the zero
  // text (e.g. -0.4 W) prints the zero text too, never a spurious "−0 W".
  assert.equal(formatSigned("en", 0, watts), "0 W");
  assert.equal(formatSigned("en", -0.4, watts), "0 W");
  // A missing value is null (the view prints common.na).
  assert.equal(formatSigned("en", null, watts), null);
  assert.equal(formatSigned("en", undefined, watts), null);
  // The unit formatter carries the language: German uses the comma in energy.
  assert.equal(
    formatSigned("de", -1234, (v) => formatEnergyWh("de", v)),
    "\u22121,23 kWh",
  );
});

// The short weekday names come from the ICU data of the Node that runs this
// test, not from the repo: a name that changes after a Node bump is an ICU
// change and not a code regression (review L158@bb5ab4c). Node 26.13.1 on this
// host prints the pinned names below.
test("formatWeekdays joins localized short names in the given order (0 = Monday)", () => {
  assert.equal(formatWeekdays("en", [4, 0]), "Fri, Mon");
  assert.equal(formatWeekdays("de", [4, 0]), "Fr, Mo");
  assert.equal(formatWeekdays("en", [6]), "Sun");
  assert.equal(formatWeekdays("en", []), "");
});

// Phase 11 formatters (UI-SPEC Formatters): formatDay and formatRange are stamped
// in the HA zone, never the browser's.
test("formatDay is YYYY-MM-DD in the HA zone across the UTC day line", () => {
  // 23:30Z on the 23rd is 00:30 on the 24th in Berlin.
  assert.equal(formatDay(Date.UTC(2026, 10, 23, 23, 30), "Europe/Berlin"), "2026-11-24");
  assert.equal(formatDay(Date.UTC(2026, 10, 24, 0, 30), "Europe/Berlin"), "2026-11-24");
  // 23:30Z on the 24th is already the 25th in Berlin.
  assert.equal(formatDay(Date.UTC(2026, 10, 24, 23, 30), "Europe/Berlin"), "2026-11-25");
  assert.equal(formatDay(Date.UTC(2026, 10, 23, 23, 30), "UTC"), "2026-11-23");
  // A missing or NaN input is an absence, not a plausible date.
  assert.equal(formatDay(null, "Europe/Berlin"), null);
  assert.equal(formatDay(Number.NaN, "Europe/Berlin"), null);
});

test("formatRange renders a same-day range with the weekday and an across-days range without", () => {
  // Same Berlin day: one weekday + date, then both clock times.
  assert.equal(
    formatRange(
      Date.UTC(2026, 10, 24, 7, 0),
      Date.UTC(2026, 10, 24, 13, 0),
      "Europe/Berlin",
      "en",
    ),
    "Tue 2026-11-24 08:00 – 14:00",
  );
  // Across days: full date + time on both sides, no weekday.
  assert.equal(
    formatRange(
      Date.UTC(2026, 10, 23, 13, 0),
      Date.UTC(2026, 10, 24, 13, 0),
      "Europe/Berlin",
      "en",
    ),
    "2026-11-23 14:00 – 2026-11-24 14:00",
  );
  // German uses the localized short weekday.
  assert.equal(
    formatRange(
      Date.UTC(2026, 10, 24, 7, 0),
      Date.UTC(2026, 10, 24, 13, 0),
      "Europe/Berlin",
      "de",
    ),
    "Di 2026-11-24 08:00 – 14:00",
  );
  // A missing or NaN endpoint returns null (the view prints n/a).
  assert.equal(formatRange(null, Date.UTC(2026, 10, 24), "Europe/Berlin", "en"), null);
  assert.equal(formatRange(Date.UTC(2026, 10, 24), Number.NaN, "Europe/Berlin", "en"), null);
});

test("formatClockSec is HH:mm:ss in the HA zone, never the browser zone", () => {
  // 2026-11-23 08:05:09 UTC is 09:05:09 in Europe/Berlin (CET, +1).
  assert.equal(
    formatClockSec(Date.UTC(2026, 10, 23, 8, 5, 9), "Europe/Berlin"),
    "09:05:09",
  );
  // The same instant in UTC.
  assert.equal(formatClockSec(Date.UTC(2026, 10, 23, 8, 5, 9), "UTC"), "08:05:09");
  assert.equal(formatClockSec(null, "UTC"), null);
  assert.equal(formatClockSec(undefined, "UTC"), null);
  assert.equal(formatClockSec(Number.NaN, "UTC"), null);
});

test("formatAxisDay is a short weekday and MM-DD in the zone", () => {
  // 2026-11-23 is a Monday.
  const ms = Date.UTC(2026, 10, 23, 12, 0);
  assert.equal(formatAxisDay(ms, "UTC", "en"), "Mon 11-23");
  assert.equal(formatAxisDay(ms, "UTC", "de"), "Mo 11-23");
  assert.equal(formatAxisDay(null, "UTC", "en"), null);
  assert.equal(formatAxisDay(Number.NaN, "UTC", "en"), null);
});

test("formatBytes prints B, kB with one decimal and MB with two (UI-SPEC Formatters)", () => {
  // Decimal (SI) units, Intl separator, units never translated.
  assert.equal(fmt.formatBytes("en", 0), "0 B");
  assert.equal(fmt.formatBytes("en", 999), "999 B");
  assert.equal(fmt.formatBytes("en", 1000), "1.0 kB");
  assert.equal(fmt.formatBytes("en", 1500), "1.5 kB");
  assert.equal(fmt.formatBytes("de", 1500), "1,5 kB");
  assert.equal(fmt.formatBytes("en", 999_900), "999.9 kB");
  assert.equal(fmt.formatBytes("en", 1_000_000), "1.00 MB");
  assert.equal(fmt.formatBytes("en", 2_097_152), "2.10 MB");
  assert.equal(fmt.formatBytes("de", 2_097_152), "2,10 MB");
  // A size just below 1 000 000 B is capped at 999.9 kB, never MB.
  assert.equal(fmt.formatBytes("en", 999_999), "999.9 kB");
  assert.equal(fmt.formatBytes("en", 999_950), "999.9 kB");
  assert.equal(fmt.formatBytes("en", 999_949), "999.9 kB");
  assert.equal(fmt.formatBytes("en", 999_000), "999.0 kB");
  assert.equal(fmt.formatBytes("de", 999_999), "999,9 kB");
  // No thousands separator: the limit prints as 2.10 MB, never 2,10 MB in en.
  assert.equal(fmt.formatBytes("en", 12_345_678), "12.35 MB");
});

test("formatBytes prints common.na for a missing or non-finite size", () => {
  assert.equal(fmt.formatBytes("en", undefined), "n/a");
  assert.equal(fmt.formatBytes("en", null), "n/a");
  assert.equal(fmt.formatBytes("en", Number.NaN), "n/a");
  assert.equal(fmt.formatBytes("en", Number.POSITIVE_INFINITY), "n/a");
  assert.equal(fmt.formatBytes("de", undefined), t("de", "common.na"));
  assert.equal(fmt.formatBytes("de", Number.NaN), t("de", "common.na"));
});

// --- Phase 20 Training formatters (UI-SPEC S58 "Number and cost display"; D-22, D-23).

test("formatElapsed prints m:ss below an hour and h:mm:ss from an hour", () => {
  assert.equal(fmt.formatElapsed(0), "0:00");
  assert.equal(fmt.formatElapsed(59), "0:59");
  assert.equal(fmt.formatElapsed(252), "4:12");
  assert.equal(fmt.formatElapsed(3600), "1:00:00");
  assert.equal(fmt.formatElapsed(3852), "1:04:12");
  // A negative value (a clock skew) is clamped to 0:00, never a negative clock.
  assert.equal(fmt.formatElapsed(-5), "0:00");
});

test("formatElapsed returns null for a missing or non-finite value", () => {
  assert.equal(fmt.formatElapsed(null), null);
  assert.equal(fmt.formatElapsed(undefined), null);
  assert.equal(fmt.formatElapsed(Number.NaN), null);
  assert.equal(fmt.formatElapsed(Number.POSITIVE_INFINITY), null);
});

test("formatCount groups by locale and prints plain digits below 1000", () => {
  assert.equal(fmt.formatCount("en", 0), "0");
  assert.equal(fmt.formatCount("en", 999), "999");
  assert.equal(fmt.formatCount("en", 12340), "12,340");
  assert.equal(fmt.formatCount("de", 12340), "12.340");
  assert.equal(fmt.formatCount("en", 1234567), "1,234,567");
  assert.equal(fmt.formatCount("de", 1234567), "1.234.567");
});

test("formatCount returns null for a missing or non-finite value", () => {
  assert.equal(fmt.formatCount("en", null), null);
  assert.equal(fmt.formatCount("en", undefined), null);
  assert.equal(fmt.formatCount("en", Number.NaN), null);
  assert.equal(fmt.formatCount("en", Number.POSITIVE_INFINITY), null);
});

test("formatCost prints 2..4 decimals with the locale mark and no grouping", () => {
  assert.equal(fmt.formatCost("en", 0.42), "0.42");
  assert.equal(fmt.formatCost("de", 0.42), "0,42");
  assert.equal(fmt.formatCost("en", 0.123456), "0.1235");
  // No thousands grouping, and 2 fraction digits minimum.
  assert.equal(fmt.formatCost("en", 1234.5), "1234.50");
  // -0 is normalised to 0.00, never "-0.00".
  assert.equal(fmt.formatCost("en", -0), "0.00");
});

test("formatCost prints an em dash for a missing or non-finite value", () => {
  assert.equal(fmt.formatCost("en", null), "\u2014");
  assert.equal(fmt.formatCost("en", undefined), "\u2014");
  assert.equal(fmt.formatCost("en", Number.NaN), "\u2014");
  assert.equal(fmt.formatCost("en", Number.POSITIVE_INFINITY), "\u2014");
});

// --- Phase 22 Plan 22-05: the editable number field (UI-SPEC S71 "Inputs") ---
//
// `formatInputNumber` renders a stored number for an `<input>`: the locale
// decimal mark and NO grouping (unlike `formatCount`), so the field shows exactly
// the stored number. `parseInputNumber` is a syntax check only: one `.` or `,` is
// the decimal mark, spaces and no-break spaces are trimmed, blank is `null`, and
// anything else is `NaN` (the client's one refusal; ranges stay the server's).

test("formatInputNumber uses the locale mark and no grouping", () => {
  assert.equal(fmt.formatInputNumber("de", 0.001), "0,001");
  assert.equal(fmt.formatInputNumber("en", 0.001), "0.001");
  assert.equal(fmt.formatInputNumber("en", 1000000), "1000000");
  assert.equal(fmt.formatInputNumber("de", 1000000), "1000000");
  assert.equal(fmt.formatInputNumber("en", 32000), "32000");
  assert.equal(fmt.formatInputNumber("de", 0.01), "0,01");
  assert.equal(fmt.formatInputNumber("en", 100000), "100000");
});

test("formatInputNumber renders a blank field for a missing value", () => {
  assert.equal(fmt.formatInputNumber("en", null), "");
  assert.equal(fmt.formatInputNumber("en", undefined), "");
  assert.equal(fmt.formatInputNumber("en", Number.NaN), "");
  assert.equal(fmt.formatInputNumber("en", Number.POSITIVE_INFINITY), "");
});

test("parseInputNumber accepts one decimal mark and trims spaces", () => {
  assert.equal(fmt.parseInputNumber("0,5"), 0.5);
  assert.equal(fmt.parseInputNumber("0.5"), 0.5);
  assert.equal(fmt.parseInputNumber(" 12 "), 12);
  assert.equal(fmt.parseInputNumber("\u00a012\u00a0"), 12);
  assert.equal(fmt.parseInputNumber("\u202f1000000\u202f"), 1000000);
  assert.equal(fmt.parseInputNumber("1000"), 1000);
});

test("parseInputNumber returns null for blank and NaN for unparseable text", () => {
  assert.equal(fmt.parseInputNumber(""), null);
  assert.equal(fmt.parseInputNumber("   "), null);
  assert.ok(Number.isNaN(fmt.parseInputNumber("1.2.3") as number));
  assert.ok(Number.isNaN(fmt.parseInputNumber("abc") as number));
  assert.ok(Number.isNaN(fmt.parseInputNumber("1,2.3") as number));
});
