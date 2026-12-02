// The UI-SPEC "Required contrast" table, recomputed and gated (UI-SPEC Color, SC4).
//
// Reads `src/styles/tokens.ts` relative to this file (never the cwd), checks the
// fallback literals and the color-mix percentages against `src/lib/theme.ts`, and
// asserts every pair in light and dark is at or above its UI-SPEC minimum.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  FALLBACK,
  MIX,
  PAIRS,
  contrastRatio,
  derive,
  type Mode,
} from "../src/lib/theme.ts";

const tokensSource = readFileSync(
  new URL("../src/styles/tokens.ts", import.meta.url),
  "utf8",
);

const DARK_MARKER = "@media (prefers-color-scheme: dark)";

function fallbackLiterals(part: string): Record<string, string> {
  const found: Record<string, string> = {};
  const re = /--pg-fb-(bg|surface|text-2|text|primary|error)\s*:\s*(#[0-9a-fA-F]{6})/g;
  for (const match of part.matchAll(re)) {
    found[match[1]] = match[2];
  }
  return found;
}

/** The `color-mix` percentage of the `--pg-<prop>` derivation line. */
function mixPercent(prop: string): number {
  const match = tokensSource.match(
    new RegExp(`--${prop}:[\\s\\S]*?(\\d+)%`),
  );
  assert.ok(match, `no color-mix percentage found for --${prop}`);
  return Number(match[1]);
}

test("token fallback literals equal theme.ts FALLBACK", () => {
  const darkIndex = tokensSource.indexOf(DARK_MARKER);
  assert.ok(darkIndex > 0, "tokens.ts must contain the dark media query");
  const light = fallbackLiterals(tokensSource.slice(0, darkIndex));
  const dark = fallbackLiterals(tokensSource.slice(darkIndex));

  assert.deepEqual(light, {
    bg: FALLBACK.light.bg,
    surface: FALLBACK.light.surface,
    text: FALLBACK.light.text,
    "text-2": FALLBACK.light.text2,
    primary: FALLBACK.light.primary,
    error: FALLBACK.light.error,
  });

  // The dark block swaps only the surfaces and text; primary and error stay put.
  assert.deepEqual(dark, {
    bg: FALLBACK.dark.bg,
    surface: FALLBACK.dark.surface,
    text: FALLBACK.dark.text,
    "text-2": FALLBACK.dark.text2,
  });
});

test("token color-mix percentages equal theme.ts MIX", () => {
  assert.equal(mixPercent("pg-text-2"), MIX.text2);
  assert.equal(mixPercent("pg-accent"), MIX.accent);
  assert.equal(mixPercent("pg-danger"), MIX.danger);
  assert.equal(mixPercent("pg-control-border"), MIX.controlBorder);
  assert.equal(mixPercent("pg-chip"), MIX.chip);
  assert.equal(mixPercent("pg-hover"), MIX.hover);
  assert.equal(mixPercent("pg-selected"), MIX.selected);
  assert.equal(mixPercent("pg-info-bg"), MIX.infoBg);
  assert.equal(mixPercent("pg-danger-bg"), MIX.dangerBg);
  // The Phase 11 chart and heat roles (UI-SPEC Color).
  assert.equal(mixPercent("pg-chart-grid"), MIX.chartGrid);
  assert.equal(mixPercent("pg-chart-hatch"), MIX.chartHatch);
  assert.equal(mixPercent("pg-heat-1"), MIX.heat1);
  assert.equal(mixPercent("pg-heat-2"), MIX.heat2);
});

test("the not-allowed contrast row is never relied on", () => {
  assert.ok(
    !PAIRS.some((pair) => pair.fg === "text2" && pair.bg === "heat2"),
    "text-2 on heat-2 is never used on heat fills (UI-SPEC)",
  );
});

test("every UI-SPEC contrast pair meets its minimum in both modes and both custom primaries", () => {
  for (const mode of ["light", "dark"] as Mode[]) {
    const colors = derive(mode);
    for (const pair of PAIRS) {
      const ratio = contrastRatio(colors[pair.fg], colors[pair.bg]);
      assert.ok(
        ratio >= pair.min,
        `${pair.label} in ${mode}: ${ratio.toFixed(2)} < ${pair.min}`,
      );
    }
    // The new Phase 11 rows are also gated over the two custom primaries.
    for (const primary of ["#ff9800", "#9c27b0"]) {
      const custom = derive(mode, primary);
      for (const pair of PAIRS.filter((row) => row.custom)) {
        const ratio = contrastRatio(custom[pair.fg], custom[pair.bg]);
        assert.ok(
          ratio >= pair.min,
          `${pair.label} in ${mode} ${primary}: ${ratio.toFixed(2)} < ${pair.min}`,
        );
      }
    }
  }
});
