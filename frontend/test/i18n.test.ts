// en/de key parity, placeholder parity, language resolution and the preview-day
// pin against `const.py` (D-07, RESEARCH A8).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { en, type StringKey } from "../src/i18n/en.ts";
import { de } from "../src/i18n/de.ts";
import { TABLES, resolveLanguage, t, tn, type Lang } from "../src/lib/i18n.ts";

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
}

test("en and de have exactly the same keys", () => {
  assert.deepEqual(Object.keys(en).sort(), Object.keys(de).sort());
});

test("every key has the same {placeholder} set in en and de", () => {
  for (const key of Object.keys(en) as StringKey[]) {
    assert.deepEqual(
      placeholders(en[key]),
      placeholders(de[key]),
      `placeholder mismatch for ${key}`,
    );
  }
});

test("resolveLanguage maps German tags (and only those) to de", () => {
  const german = ["de", "de-AT", "de-CH", "DE", "de_DE"];
  for (const tag of german) {
    assert.equal(resolveLanguage(tag), "de", `expected de for ${tag}`);
  }
  const notGerman = ["en", "en-GB", "fr", "fr-FR", "", undefined];
  for (const tag of notGerman) {
    assert.equal(resolveLanguage(tag), "en", `expected en for ${tag}`);
  }
});

test("a key missing from de falls back to the en text", () => {
  const key: StringKey = "empty.heading";
  const copy: Record<string, string> = { ...de };
  delete copy[key];
  const original = TABLES.de;
  TABLES.de = copy;
  try {
    assert.equal(t("de", key), en[key]);
  } finally {
    TABLES.de = original;
  }
});

test("a key missing from both tables resolves to the key itself, never undefined (WR-03)", () => {
  // Dynamic call sites build keys from server values (`result.verdict.${v}`,
  // `result.flag.${f}`) with `as StringKey`, so an unknown server code reaches
  // t() as a key both tables miss: the fallback keeps the chip readable and
  // substitute never throws, with or without params.
  const missing = "result.verdict.not_a_real_verdict" as StringKey;
  assert.equal(t("en", missing), missing);
  assert.equal(t("de", missing), missing);
  assert.equal(t("en", missing, { n: 1 }), missing);
});

test("t substitutes {name} placeholders", () => {
  assert.equal(t("en", "row.share", { pct: 42 }), "42 % of residual energy");
  assert.equal(t("de", "row.share", { pct: 42 }), "42 % der Restenergie");
});

test("tn picks the plural form", () => {
  assert.equal(tn("en", "row.runs", 1), "1 run");
  assert.equal(tn("en", "row.runs", 5), "5 runs");
  assert.equal(tn("de", "row.runs", 2), "2 Läufe");
});

test("tn types its base and guards an absent plural category", () => {
  const source = readFileSync(
    new URL("../src/lib/i18n.ts", import.meta.url),
    "utf8",
  );
  // `base` must be the `PluralBase` union, not an unrestricted string: a typo
  // or a base without plural forms must fail tsc rather than resolve `t()` to
  // an `undefined` key and throw in `substitute()` (review !24).
  assert.match(
    source,
    /export type PluralBase/,
    "the PluralBase type must exist (review !24)",
  );
  assert.match(
    source,
    /base: PluralBase/,
    "tn must type its base from the plural keys (review !24)",
  );
  // A category the tables do not carry falls back to `.other` before `t()`.
  assert.ok(
    source.includes("selected in en ? selected : `${base}.other`"),
    "an absent category key must fall back to `base.other` (review !24)",
  );
});

test("PluralBase requires both .one and .other so the fallback stays a StringKey", () => {
  const source = readFileSync(
    new URL("../src/lib/i18n.ts", import.meta.url),
    "utf8",
  );
  // The fallback builds `${base}.other`; unless `.other` is also a StringKey
  // that lookup can be `undefined` and `substitute()` throws. Requiring it makes
  // the safety net a compile error instead (review !24).
  assert.match(
    source,
    /`\$\{B\}\.other` extends StringKey/,
    "PluralBase must require `${B}.other` to be a StringKey (review !24)",
  );
  // Every plural base in the tables really carries both forms.
  for (const lang of ["en", "de"] as const) {
    const keys = Object.keys(TABLES[lang]);
    for (const key of keys.filter((k) => k.endsWith(".one"))) {
      assert.ok(
        keys.includes(`${key.slice(0, -4)}.other`),
        `${lang} ${key.slice(0, -4)} must have an .other form (review !24)`,
      );
    }
  }
});

test("the forbidden action alert key resolves in both languages", () => {
  // The unauthorized action outcome shows `forbidden.heading`; pin that the key
  // is real so the dialog never falls back to an empty alert (review !24).
  assert.ok(t("en", "forbidden.heading").length > 0);
  assert.ok(t("de", "forbidden.heading").length > 0);
});

test("German confirm.warn_gate uses the grammatical colon construction", () => {
  const gate = de["confirm.warn_gate"];
  // "{runs}" after "basiert auf" needs the dative; the colon construction
  // avoids the ungrammatical interpolation and keeps the noun nominative, in
  // step with runs_captured (review !24).
  assert.ok(
    !gate.includes("basiert auf"),
    "warn_gate must not glue {runs} after 'basiert auf' (review !24)",
  );
  assert.ok(
    gate.startsWith("Vorschau aus Erfassungen: "),
    "warn_gate must use the colon construction (review !24)",
  );
  assert.equal(de["runs_captured.one"], "1 erfasster Lauf");
  assert.equal(de["runs_captured.other"], "{n} erfasste Läufe");
  // Placeholder parity with en is asserted globally above; pin it here too.
  assert.deepEqual(placeholders(gate), placeholders(en["confirm.warn_gate"]));
});

test("the preview copy states the const.py VALIDATED_DAYS number", () => {
  const constSource = readFileSync(
    new URL("../../custom_components/powerguesser/const.py", import.meta.url),
    "utf8",
  );
  const match = constSource.match(/^VALIDATED_DAYS\s*=\s*([0-9.]+)/m);
  assert.ok(match, "VALIDATED_DAYS not found in const.py");
  const days = String(Math.trunc(Number(match[1])));

  for (const lang of ["en", "de"] as Lang[]) {
    assert.ok(
      t(lang, "detail.preview_note").includes(days),
      `${lang} detail.preview_note must state ${days}`,
    );
    assert.ok(
      t(lang, "confirm.warn_preview").includes(days),
      `${lang} confirm.warn_preview must state ${days}`,
    );
  }
});
