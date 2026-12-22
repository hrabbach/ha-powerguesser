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

test("the across_gap copy is the approved text and states the SNAP_MARGIN_S minutes", () => {
  const constants = readFileSync(
    new URL(
      "../../custom_components/powerguesser/engine/capture/constants.py",
      import.meta.url,
    ),
    "utf8",
  );
  const match = constants.match(/^SNAP_MARGIN_S\s*=\s*([0-9]+)/m);
  assert.ok(match, "SNAP_MARGIN_S not found in constants.py");
  const seconds = Number(match[1]);
  assert.equal(seconds % 60, 0, "SNAP_MARGIN_S must be a whole number of minutes");
  const minutes = seconds / 60;

  const approvedEn = `The window or the ${minutes} minutes around it contain missing power data.`;
  const approvedDe = `Das Fenster oder die ${minutes} Minuten davor und danach enthalten fehlende Leistungsdaten.`;
  assert.equal(en["cap.err.across_gap"], approvedEn);
  assert.equal(de["cap.err.across_gap"], approvedDe);
  assert.ok(en["cap.err.across_gap"].includes(`${minutes} minutes`));
  assert.ok(de["cap.err.across_gap"].includes(`${minutes} Minuten`));

  const strings = JSON.parse(
    readFileSync(
      new URL("../../custom_components/powerguesser/strings.json", import.meta.url),
      "utf8",
    ),
  ) as { exceptions: Record<string, { message: string }> };
  const server = strings.exceptions["capture_across_gap"].message;
  assert.ok(server.includes(`${minutes} minutes`), "server text must state the margin");
  assert.ok(server.includes("{entity_id}"), "server text must name the sensor");
});

// ---------------------------------------------------------------------------
// Phase 16 Share strings (UI-SPEC "Full string table" plus the OQ3 phase line).

/** Every new Share key of the UI-SPEC table, in table order. */
const SHARE_KEYS = [
  "tab.share",
  "share.heading",
  "share.intro",
  "share.included.heading",
  "share.included.sig",
  "share.included.traces",
  "share.included.validation",
  "share.included.hour",
  "share.included.phase",
  "share.included.window",
  "share.excluded",
  "share.consent.heading",
  "share.consent.label",
  "share.consent.body",
  "share.consent.saving",
  "toast.share_consent_on",
  "toast.share_consent_off",
  "share.cat.heading",
  "share.cat.body",
  "share.cat.summary",
  "share.cat.unknown.one",
  "share.cat.unknown.other",
  "share.kind.device",
  "share.kind.candidate",
  "share.catsrc.llm",
  "share.catsrc.user",
  "share.cat.select_aria",
  "share.cat.confirm",
  "share.cat.confirm_aria",
  "share.cat.saving",
  "toast.share_category",
  "share.category.unrecognised",
  "share.preview.heading",
  "share.preview.body",
  "share.build.cta",
  "share.build.rebuild",
  "share.build.pending",
  "share.build.status",
  "share.build.done",
  "toast.share_built",
  "share.table.heading",
  "share.col.section",
  "share.col.count",
  "share.col.size",
  "share.sec.signatures",
  "share.sec.traces",
  "share.sec.validation",
  "share.sec.window",
  "share.sec.unknown",
  "share.count.devices.one",
  "share.count.devices.other",
  "share.count.candidates.one",
  "share.count.candidates.other",
  "share.count.runs.one",
  "share.count.runs.other",
  "share.count.results.one",
  "share.count.results.other",
  "share.count.values.one",
  "share.count.values.other",
  "share.size_note",
  "share.hour_notice",
  "share.window_note",
  "share.total",
  "share.total_value",
  "share.sha",
  "share.sha.copy",
  "toast.share_sha_copied",
  "toast.share_sha_copy_failed",
  "share.stale.title",
  "share.stale.consent",
  "share.stale.category",
  "share.stale.data",
  "share.stale.expired",
  "share.stale.unknown",
  "share.stale.figures",
  "share.dl.cta",
  "share.dl.pending",
  "share.dl.note",
  "share.dl.reason.none",
  "share.dl.reason.building",
  "share.dl.reason.stale",
  "toast.share_downloaded",
  "share.empty.heading",
  "share.empty.body",
  "share.error.heading",
  "share.error.body",
  "share.forbidden.body",
  "banner.share_already_running",
  "banner.share_too_large",
  "banner.share_empty",
  "banner.share_failed",
  "banner.share_corrupt",
  "banner.share_conflict",
  "banner.share_reload",
];

/** Every key of the two Phase 17 UI-SPEC string tables ("consent, data use,
 *  withdrawal" and "upload, schedule, status, outcomes, banners"), in table order,
 *  including the two reworded Phase 16 keys. Pinned by name like SHARE_KEYS, so a
 *  key missing from either language fails here and not when a later plan first
 *  uses it. */
const PHASE17_SHARE_KEYS = [
  "share.intro",
  "share.dl.note",
  "share.priv.heading",
  "share.priv.lead",
  "share.priv.controller.term",
  "share.priv.controller",
  "share.priv.purpose.term",
  "share.priv.purpose",
  "share.priv.data.term",
  "share.priv.data",
  "share.priv.recipient.term",
  "share.priv.recipient",
  "share.priv.country.term",
  "share.priv.country",
  "share.priv.conn.term",
  "share.priv.conn",
  "share.priv.retention.term",
  "share.priv.retention",
  "share.priv.rights.term",
  "share.priv.rights",
  "share.priv.deletion.term",
  "share.priv.deletion",
  "share.priv.basis.term",
  "share.priv.basis",
  "share.priv.link",
  "share.upload.heading",
  "share.upload.off.body",
  "share.upload.dest",
  "share.upload.scope.on",
  "share.upload.scope.off",
  "share.upload.tick",
  "share.upload.consent.cta",
  "share.upload.reconsent.cta",
  "share.upload.consent.reason",
  "share.upload.saving",
  "share.upload.withdraw.cta",
  "share.upload.withdraw.note",
  "share.upload.renew.title",
  "share.upload.renew.body",
  "share.upload.renew.endpoint",
  "share.upload.renew.schema",
  "share.upload.renew.text",
  "share.upload.renew.scope_on",
  "share.upload.renew.scope_off",
  "share.upload.renew.unknown",
  "share.consent.upload_note",
  "toast.share_consent_on_paused",
  "toast.share_consent_off_paused",
  "toast.upload_consented",
  "toast.upload_withdrawn",
  "banner.upload_consent_mismatch",
  "share.upload.now.cta",
  "share.upload.now.pending",
  "share.upload.now.note",
  "share.upload.now.status",
  "share.upload.reason.empty",
  "share.upload.reason.same",
  "share.upload.schedule.label",
  "share.upload.schedule.body",
  "toast.upload_schedule_on",
  "toast.upload_schedule_off",
  "share.upload.status.heading",
  "share.upload.status.state.term",
  "share.upload.status.state.on",
  "share.upload.status.state.paused",
  "share.upload.status.attempt.term",
  "share.upload.status.attempt",
  "share.upload.status.never",
  "share.upload.status.last.term",
  "share.upload.status.next.term",
  "share.upload.status.next.none",
  "share.upload.status.next.paused",
  "share.upload.status.failures.term",
  "share.upload.status.given.term",
  "share.upload.status.scope.term",
  "share.upload.status.scope.on",
  "share.upload.status.scope.off",
  "share.upload.status.host.term",
  "share.upload.status.id.term",
  "share.upload.status.id.hint",
  "share.upload.outcome.ok",
  "share.upload.outcome.skipped_unchanged",
  "share.upload.outcome.failed",
  "share.upload.outcome.deferred",
  "share.upload.outcome.deferred_manual",
  "share.upload.outcome.unknown",
  "toast.upload_done",
  "toast.upload_deferred",
  "banner.upload_failed",
  "banner.upload_rejected",
  "banner.upload_stale",
  "banner.upload_not_allowed",
  "banner.upload_busy",
];

/** The CATEGORIES tuple of engine/learning/prompts.py, in order. */
function pythonCategories(): string[] {
  const source = readFileSync(
    new URL(
      "../../custom_components/powerguesser/engine/learning/prompts.py",
      import.meta.url,
    ),
    "utf8",
  );
  const block = source.match(/^CATEGORIES:[^=]*=\s*\(([\s\S]*?)\)/m);
  assert.ok(block, "CATEGORIES not found in prompts.py");
  return [...block[1].matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);
}

test("every Share key of the UI-SPEC string table exists in en and de, non-empty", () => {
  for (const key of SHARE_KEYS) {
    for (const [lang, table] of [["en", en], ["de", de]] as const) {
      const text = (table as Record<string, string | undefined>)[key];
      assert.ok(
        typeof text === "string" && text.length > 0,
        `${lang} is missing ${key}`,
      );
    }
  }
});

test("every Phase 17 key of the two UI-SPEC string tables exists in en and de, non-empty (SHARE-05)", () => {
  assert.equal(PHASE17_SHARE_KEYS.length, 93, "the two tables hold 93 keys");
  assert.equal(
    new Set(PHASE17_SHARE_KEYS).size,
    PHASE17_SHARE_KEYS.length,
    "no key is listed twice",
  );
  for (const key of PHASE17_SHARE_KEYS) {
    for (const [lang, table] of [["en", en], ["de", de]] as const) {
      const text = (table as Record<string, string | undefined>)[key];
      assert.ok(
        typeof text === "string" && text.length > 0,
        `${lang} is missing ${key}`,
      );
    }
    // Identical placeholders in both languages, so a sentence composed with
    // {host}, {code} or {mailbox} never prints a raw brace.
    assert.deepEqual(
      placeholders(en[key as StringKey]),
      placeholders(de[key as StringKey]),
      `${key} placeholders differ between en and de`,
    );
  }
});

test("the Phase 17 placeholders are the text-bound facts the UI-SPEC names", () => {
  const expected: Record<string, string[]> = {
    "share.priv.controller": ["address", "mailbox", "name"],
    "share.priv.recipient": ["host"],
    "share.priv.country": ["country"],
    "share.priv.deletion": ["mailbox"],
    "share.upload.dest": ["host"],
    "share.upload.renew.endpoint": ["host"],
    "share.upload.renew.unknown": ["code"],
    "share.upload.now.note": ["host", "sha"],
    "share.upload.now.status": ["host"],
    "share.upload.status.attempt": ["outcome", "when"],
    "share.upload.outcome.failed": ["code"],
    "share.upload.outcome.unknown": ["code"],
    "toast.upload_schedule_on": ["when"],
    "toast.upload_done": ["host", "size"],
    "banner.upload_failed": ["code"],
    "banner.upload_rejected": ["code"],
  };
  for (const [key, names] of Object.entries(expected)) {
    assert.deepEqual(
      [...placeholders(en[key as StringKey])].sort(),
      names,
      `${key} placeholders`,
    );
  }
});

test("share.intro and share.dl.note carry the Phase 17 rewording, honestly (SHARE-05, matrix 80)", () => {
  assert.equal(
    en["share.intro" as StringKey],
    "This page shows exactly what a shareable profile file contains. You can save it on this device or, if you choose, upload it to the PowerGuesser project. Nothing is sent unless you turn on uploading further down this page.",
  );
  assert.equal(
    en["share.dl.note" as StringKey],
    "Saves {file} on this device. Downloading sends nothing.",
  );
  assert.equal(
    de["share.dl.note" as StringKey],
    "Speichert {file} auf diesem Gerät. Das Herunterladen sendet nichts.",
  );
  assert.ok(
    en["share.intro" as StringKey].includes("Nothing is sent unless you turn on uploading"),
  );
  assert.ok(
    de["share.intro" as StringKey].includes("Es wird nichts gesendet, solange das Hochladen"),
  );
  // The removal-on-request statement (D-24): email, first 8 characters, and
  // noting the ID before withdrawing, on the data-use text and the withdraw note.
  assert.ok(en["share.priv.deletion" as StringKey].includes("by email"));
  assert.ok(en["share.priv.deletion" as StringKey].includes("first 8 characters"));
  assert.ok(en["share.priv.deletion" as StringKey].includes("note it before you withdraw"));
  assert.ok(de["share.priv.deletion" as StringKey].includes("per E-Mail"));
  assert.ok(de["share.priv.deletion" as StringKey].includes("ersten 8 Zeichen"));
  assert.ok(de["share.priv.deletion" as StringKey].includes("vorher notieren"));
  assert.ok(en["share.upload.withdraw.note" as StringKey].includes("by email"));
  assert.ok(de["share.upload.withdraw.note" as StringKey].includes("per E-Mail"));
});

test("the 15 share.category.* codes equal the prompts.py CATEGORIES tuple, in order", () => {
  const codes = pythonCategories();
  assert.equal(codes.length, 15);
  for (const [lang, table] of [["en", en], ["de", de]] as const) {
    const fromTable = Object.keys(table)
      .filter((k) => k.startsWith("share.category."))
      .map((k) => k.slice("share.category.".length))
      .filter((code) => code !== "unrecognised");
    assert.deepEqual(fromTable, codes, `${lang} share.category.* drifted`);
  }
});

test("the Share plural families carry both .one and .other and tn resolves them", () => {
  const bases = [
    "share.count.devices",
    "share.count.candidates",
    "share.count.runs",
    "share.count.results",
    "share.count.values",
    "share.cat.unknown",
  ] as const;
  for (const base of bases) {
    for (const lang of ["en", "de"] as const) {
      const table = TABLES[lang];
      assert.ok(`${base}.one` in table, `${lang} ${base}.one`);
      assert.ok(`${base}.other` in table, `${lang} ${base}.other`);
    }
  }
  assert.equal(tn("en", "share.count.devices", 1), "1 device");
  assert.equal(tn("en", "share.count.devices", 3), "3 devices");
  assert.equal(tn("de", "share.count.candidates", 1), "1 Kandidat");
  assert.equal(tn("de", "share.count.candidates", 4), "4 Kandidaten");
  assert.equal(tn("de", "share.count.results", 2), "2 Ergebnisse");
  assert.equal(tn("de", "share.count.values", 2), "2 Werte");
});

test("no Share string calls the file anonymous (UI-SPEC copy rule, T-16-12)", () => {
  for (const [lang, table] of [["en", en], ["de", de]] as const) {
    for (const [key, text] of Object.entries(table)) {
      assert.ok(
        !/anonym/i.test(text),
        `${lang} ${key} contains 'anonym': ${text}`,
      );
    }
  }
});

test("the OQ3 phase line and the time notices are stated plainly (D-01, D-17)", () => {
  assert.ok(en["share.included.phase" as StringKey].includes("L1, L2 or L3"));
  assert.ok(de["share.included.phase" as StringKey].includes("L1, L2 oder L3"));
  // The never-collapsed time-content sentences keep the linkability warning.
  assert.ok(en["share.hour_notice" as StringKey].includes("easier to link"));
  assert.ok(de["share.hour_notice" as StringKey].includes("zuordenbar"));
  assert.ok(en["share.window_note" as StringKey].includes("Daily patterns"));
  assert.ok(de["share.window_note" as StringKey].includes("Tagesmuster"));
});

test("share.total_value and the size toast keep their size placeholders", () => {
  assert.deepEqual(
    placeholders(en["share.total_value" as StringKey]),
    ["limit", "size"],
  );
  assert.deepEqual(placeholders(en["toast.share_built" as StringKey]), ["size"]);
  assert.deepEqual(placeholders(en["share.dl.note" as StringKey]), ["file"]);
  assert.deepEqual(placeholders(en["banner.share_too_large" as StringKey]), [
    "limit",
  ]);
});
