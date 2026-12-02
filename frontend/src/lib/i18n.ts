// Language resolution and string lookup for the panel (D-07).
//
// Pure functions only (no DOM, no Lit): the whole module is a node:test target.
// `en` and `de` are the two tables; `en` is the fallback for any missing key,
// and the key itself is the fallback of last resort so `t()` is total (WR-03).
import { en, type StringKey } from "../i18n/en.ts";
import { de } from "../i18n/de.ts";

/** The panel's two languages. */
export type Lang = "en" | "de";

/** The tables, exported so a test can prove the English fallback for a
 *  missing key without mutating the real table. */
export const TABLES: Record<Lang, Record<string, string>> = { en, de };

/** Map a `hass.language` tag to the panel language (D-07).
 *
 *  `de`, `de-AT`, `de-CH`, any `de-*` / `de_*` tag and `DE` resolve to `de`;
 *  everything else and a missing tag resolve to `en`. */
export function resolveLanguage(tag?: string): Lang {
  if (!tag) {
    return "en";
  }
  const lower = tag.toLowerCase();
  if (lower === "de" || lower.startsWith("de-") || lower.startsWith("de_")) {
    return "de";
  }
  return "en";
}

/** Substitute `{name}` placeholders in a resolved string. */
function substitute(
  raw: string,
  params?: Record<string, string | number>,
): string {
  if (!params) {
    return raw;
  }
  return raw.replace(/\{(\w+)\}/g, (match, name: string) => {
    const value = params[name];
    return value === undefined ? match : String(value);
  });
}

/** Look up `key` in `lang`, falling back to English for a missing key, then
 *  substitute the `{name}` placeholders from `params`.
 *
 *  A key missing from BOTH tables resolves to the key itself: visible in the
 *  UI and naming the gap, never `undefined` — so a dynamic key built from a
 *  server value (a verdict or quality-flag code a stale bundle does not know
 *  yet) degrades to a readable label instead of a blank chip, and `substitute`
 *  never throws on an undefined raw string (WR-03). */
export function t(
  lang: Lang,
  key: StringKey,
  params?: Record<string, string | number>,
): string {
  const table: Record<string, string | undefined> = TABLES[lang];
  const raw = table[key] ?? (en as Record<string, string | undefined>)[key] ?? key;
  return substitute(raw, params);
}

/** The plural base keys: every `StringKey` that carries both a `.one` and an
 *  `.other` form, without the suffix. `tn` accepts only these, so a typo or a
 *  base with no plural forms is a compile error rather than an `undefined` that
 *  `t()` would choke on at runtime. Requiring `.other` too keeps the fallback
 *  (`${base}.other`) a `StringKey`, so the safety net is compile-time rather
 *  than a runtime `undefined` (review !24). */
export type PluralBase = {
  [K in StringKey]: K extends `${infer B}.one`
    ? `${B}.other` extends StringKey
      ? B
      : never
    : never;
}[StringKey];

/** Plural-aware lookup: pick `base.one` / `base.other` with
 *  `Intl.PluralRules(lang)` and pass `n` as `{n}`. A category the tables do not
 *  carry falls back to `base.other`, so the selected key never reaches `t()` as
 *  an undefined lookup. */
export function tn(
  lang: Lang,
  base: PluralBase,
  n: number,
  params?: Record<string, string | number>,
): string {
  const category = new Intl.PluralRules(lang).select(n);
  const selected = `${base}.${category}` as StringKey;
  const key = (selected in en ? selected : `${base}.other`) as StringKey;
  return t(lang, key, { ...params, n });
}
