// Colour math and the fallback token values behind the panel theme (UI-SPEC Color).
//
// Pure data and arithmetic only: no DOM, no Lit. `derive(mode)` reproduces every
// `--pg-*` colour the token block derives, so `test/contrast.test.ts` can
// recompute the UI-SPEC "Required contrast" table with WCAG relative luminance
// and sRGB `color-mix` interpolation.
export type Mode = "light" | "dark";

/** An 8-bit sRGB colour as `[r, g, b]` floats (never rounded). */
export type RGB = [number, number, number];

/** The HA-theme fallbacks the token block declares (UI-SPEC Color). */
export interface Fallback {
  bg: string;
  surface: string;
  text: string;
  text2: string;
  primary: string;
  error: string;
}

export const FALLBACK: Record<Mode, Fallback> = {
  light: {
    bg: "#fafafa",
    surface: "#ffffff",
    text: "#212121",
    text2: "#727272",
    primary: "#03a9f4",
    error: "#db4437",
  },
  dark: {
    bg: "#111111",
    surface: "#1c1c1c",
    text: "#e1e1e1",
    text2: "#9b9b9b",
    primary: "#03a9f4",
    error: "#db4437",
  },
};

/** The `color-mix` percentages of the token block, keyed by role. */
export const MIX = {
  text2: 75,
  accent: 55,
  danger: 65,
  controlBorder: 50,
  chip: 8,
  hover: 4,
  selected: 12,
  infoBg: 16,
  dangerBg: 12,
  chartGrid: 20,
  chartHatch: 55,
  heat1: 14,
  heat2: 32,
} as const;

/** The draft-band fill percentage (accent over surface, equal to the A band). */
export const DRAFT_MIX = 16;

/** Parse `#rrggbb` into `[r, g, b]` floats. */
export function parseHex(hex: string): RGB {
  const value = hex.replace("#", "");
  return [
    parseInt(value.slice(0, 2), 16),
    parseInt(value.slice(2, 4), 16),
    parseInt(value.slice(4, 6), 16),
  ];
}

/** `color-mix(in srgb, a pctA%, b)` on gamma-encoded 8-bit channels.
 *
 *  Operates directly on the sRGB channel values with no rounding, matching the
 *  browser's `color-mix(in srgb, ...)` interpolation. */
export function mixSrgb(a: string | RGB, b: string | RGB, pctA: number): RGB {
  const ca = typeof a === "string" ? parseHex(a) : a;
  const cb = typeof b === "string" ? parseHex(b) : b;
  const wa = pctA / 100;
  const wb = 1 - wa;
  return [ca[0] * wa + cb[0] * wb, ca[1] * wa + cb[1] * wb, ca[2] * wa + cb[2] * wb];
}

/** WCAG relative luminance of an sRGB colour. */
export function relativeLuminance(rgb: RGB): number {
  const [r, g, b] = rgb.map((channel) => {
    const c = channel / 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio between two colours (order-independent). */
export function contrastRatio(a: RGB, b: RGB): number {
  const la = relativeLuminance(a);
  const lb = relativeLuminance(b);
  const lighter = Math.max(la, lb);
  const darker = Math.min(la, lb);
  return (lighter + 0.05) / (darker + 0.05);
}

/** Every `--pg-*` colour for a mode, as sRGB floats. */
export interface Colors {
  bg: RGB;
  surface: RGB;
  text: RGB;
  text2: RGB;
  accent: RGB;
  onAccent: RGB;
  danger: RGB;
  onDanger: RGB;
  controlBorder: RGB;
  chip: RGB;
  hover: RGB;
  selected: RGB;
  infoBg: RGB;
  dangerBg: RGB;
  // Chart and heat roles (UI-SPEC Color).
  chartA: RGB;
  chartB: RGB;
  chartAxis: RGB;
  chartLabel: RGB;
  chartGrid: RGB;
  chartHatch: RGB;
  draft: RGB;
  heat1: RGB;
  heat2: RGB;
  heat3: RGB;
}

/** Reproduce the token block derivations for `mode` (UI-SPEC Color).
 *
 *  `primary` optionally overrides the HA primary colour, so the contrast test can
 *  run the same table for the two custom primaries `#ff9800` and `#9c27b0`. */
export function derive(mode: Mode, primary?: string): Colors {
  const f = FALLBACK[mode];
  const { bg, surface, text, error } = {
    bg: parseHex(f.bg),
    surface: parseHex(f.surface),
    text: parseHex(f.text),
    error: f.error,
  };
  const primaryColor = primary ?? f.primary;
  const accent = mixSrgb(primaryColor, text, MIX.accent);
  const controlBorder = mixSrgb(text, surface, MIX.controlBorder);
  return {
    bg,
    surface,
    text,
    text2: mixSrgb(f.text2, text, MIX.text2),
    accent,
    onAccent: surface,
    danger: mixSrgb(error, text, MIX.danger),
    onDanger: surface,
    controlBorder,
    chip: mixSrgb(text, surface, MIX.chip),
    hover: mixSrgb(text, surface, MIX.hover),
    selected: mixSrgb(primaryColor, surface, MIX.selected),
    infoBg: mixSrgb(primaryColor, surface, MIX.infoBg),
    dangerBg: mixSrgb(error, surface, MIX.dangerBg),
    chartA: accent,
    chartB: text,
    chartAxis: controlBorder,
    chartLabel: mixSrgb(f.text2, text, MIX.text2),
    chartGrid: mixSrgb(text, surface, MIX.chartGrid),
    chartHatch: mixSrgb(text, surface, MIX.chartHatch),
    draft: mixSrgb(accent, surface, DRAFT_MIX),
    heat1: mixSrgb(accent, surface, MIX.heat1),
    heat2: mixSrgb(accent, surface, MIX.heat2),
    heat3: accent,
  };
}

/** One row of the UI-SPEC "Required contrast" table. */
export interface Pair {
  /** `foreground role` on `background role`, for the test output. */
  label: string;
  fg: keyof Colors;
  bg: keyof Colors;
  /** The minimum the UI-SPEC states for this pair. */
  min: number;
  /** True for a Phase 11 or Phase 13 row, which the UI-SPEC also gates over the
   *  custom primaries `#ff9800` and `#9c27b0` (not only the default HA theme). */
  custom?: boolean;
}

/** Every pair of the UI-SPEC "Required contrast" table with its minimum. */
export const PAIRS: Pair[] = [
  { label: "text on surface", fg: "text", bg: "surface", min: 4.5 },
  { label: "text on bg", fg: "text", bg: "bg", min: 4.5 },
  { label: "text-2 on surface", fg: "text2", bg: "surface", min: 4.5 },
  { label: "text-2 on bg", fg: "text2", bg: "bg", min: 4.5 },
  { label: "text-2 on selected", fg: "text2", bg: "selected", min: 4.5 },
  { label: "text-2 on chip", fg: "text2", bg: "chip", min: 4.5 },
  { label: "text on selected", fg: "text", bg: "selected", min: 4.5 },
  { label: "text on info-bg", fg: "text", bg: "infoBg", min: 4.5 },
  { label: "text on danger-bg", fg: "text", bg: "dangerBg", min: 4.5 },
  { label: "accent on surface", fg: "accent", bg: "surface", min: 4.5 },
  { label: "accent on bg", fg: "accent", bg: "bg", min: 4.5 },
  { label: "accent on selected", fg: "accent", bg: "selected", min: 4.5 },
  { label: "accent on info-bg", fg: "accent", bg: "infoBg", min: 4.5 },
  { label: "on-accent on accent", fg: "onAccent", bg: "accent", min: 4.5 },
  { label: "danger on surface", fg: "danger", bg: "surface", min: 4.5 },
  { label: "danger on danger-bg", fg: "danger", bg: "dangerBg", min: 4.5 },
  { label: "on-danger on danger", fg: "onDanger", bg: "danger", min: 4.5 },
  { label: "control-border on surface", fg: "controlBorder", bg: "surface", min: 3 },
  // New Phase 11 pairs (UI-SPEC Required contrast, lines 367-385). The UI-SPEC
  // gates these over the custom primaries `#ff9800` and `#9c27b0` too.
  { label: "text on heat-1", fg: "text", bg: "heat1", min: 4.5, custom: true },
  { label: "text on heat-2", fg: "text", bg: "heat2", min: 4.5, custom: true },
  { label: "on-accent on heat-3", fg: "onAccent", bg: "heat3", min: 4.5, custom: true },
  { label: "text on draft fill", fg: "text", bg: "draft", min: 4.5, custom: true },
  { label: "text-2 on draft fill", fg: "text2", bg: "draft", min: 4.5, custom: true },
  { label: "accent on draft fill", fg: "accent", bg: "draft", min: 3, custom: true },
  { label: "chart-a on surface", fg: "chartA", bg: "surface", min: 3, custom: true },
  { label: "chart-b on surface", fg: "chartB", bg: "surface", min: 3, custom: true },
  { label: "chart-hatch on surface", fg: "chartHatch", bg: "surface", min: 3, custom: true },
  { label: "chart-axis on surface", fg: "chartAxis", bg: "surface", min: 3, custom: true },
  { label: "chart-label on surface", fg: "chartLabel", bg: "surface", min: 4.5, custom: true },
  { label: "chart-label on bg", fg: "chartLabel", bg: "bg", min: 4.5, custom: true },
  // Phase 13 rows (UI-SPEC 13 "Required contrast", the 11-row Phase 13 table).
  // Each is its own labelled row even where an older row already holds the same
  // colours without the flag (text-2 on surface, accent on surface, on-accent on
  // accent, on-danger on danger), so the pair is gated over the custom primaries
  // too and no table row escapes the custom check.
  { label: "update chip accent on surface", fg: "accent", bg: "surface", min: 3, custom: true },
  { label: "update chip accent on hover", fg: "accent", bg: "hover", min: 3, custom: true },
  { label: "update chip accent on selected", fg: "accent", bg: "selected", min: 3, custom: true },
  { label: "update chip accent on chip", fg: "accent", bg: "chip", min: 3, custom: true },
  { label: "update chip label on chip", fg: "text", bg: "chip", min: 4.5, custom: true },
  { label: "text button accent on surface", fg: "accent", bg: "surface", min: 4.5, custom: true },
  { label: "text button accent on hover", fg: "accent", bg: "hover", min: 4.5, custom: true },
  { label: "provenance text-2 on surface", fg: "text2", bg: "surface", min: 4.5, custom: true },
  { label: "notice text on chip", fg: "text", bg: "chip", min: 4.5, custom: true },
  { label: "on-accent on accent (accept update)", fg: "onAccent", bg: "accent", min: 4.5, custom: true },
  { label: "on-danger on danger (dialog cta)", fg: "onDanger", bg: "danger", min: 4.5, custom: true },
];
