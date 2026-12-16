// node:test suite for the pure resemblance-hint view model and its string table
// (Phase 21; D-05, D-07, D-14, S60, S63; MRG-08).
//
// `lib/resembles-view.ts` is the single source of the hint logic for the row
// and (plan 21-04) the detail, so the two surfaces cannot disagree. It is a
// pure module: no DOM, no Lit, no I/O, so the whole thing is a node:test target.
// The component invariant (the row calls hintView and renders the chip in the
// right place) is pinned against the committed source text, the same way
// components.test.ts and styles.test.ts pin the other components.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { en, type StringKey } from "../src/i18n/en.ts";
import { de } from "../src/i18n/de.ts";
import { t } from "../src/lib/i18n.ts";
import {
  hintActionLabels,
  hintChipLabel,
  hintFigures,
  hintView,
} from "../src/lib/resembles-view.ts";
import type {
  CandidateResembles,
  CandidateRow,
  MergeTarget,
} from "../src/lib/api.ts";

type Table = Record<string, string | undefined>;

const TABLES: [string, Table][] = [
  ["en", en as Table],
  ["de", de as Table],
];

/** A base review row; every hint test overrides only what it needs. */
function row(over: Partial<CandidateRow> = {}): CandidateRow {
  return {
    signature_id: "sig-1",
    kind: "switched",
    origin: null,
    name: "Kettle",
    first_label: null,
    status: "validated",
    share_train: 90,
    share_val: null,
    examples: null,
    runs: 10,
    gate: null,
    confirmable: true,
    aliases_count: 0,
    overlaps: null,
    similar_dismissed: false,
    plug_session_active: false,
    expect: "tok",
    merge_outcome: null,
    ...over,
  };
}

/** A resemblance hint payload; 21-01's final shape (no score key). */
function resembles(over: Partial<CandidateResembles> = {}): CandidateResembles {
  return {
    uuid: "dev-1",
    device: "Kettle",
    this: { step_w: 850, dur_s: 720 },
    other: { step_w: 900, dur_s: 750 },
    ...over,
  };
}

/** A confirmed switched device in the S26 picker. */
function target(over: Partial<MergeTarget> = {}): MergeTarget {
  return {
    uuid: "dev-1",
    name: "Kettle",
    unvalidated: false,
    via: null,
    merge_pending: false,
    expect_v: 1,
    ...over,
  };
}

// --- hintView: the kind and the Overlaps-chip decision ----------------------

test("hintView: no resembles gives kind none and keeps the Overlaps chip as before", () => {
  const bare = hintView(row());
  assert.equal(bare.kind, "none");
  assert.equal(bare.uuid, null);
  assert.equal(bare.device, null);
  assert.equal(bare.showOverlapsChip, false);
  assert.equal(bare.canMerge, false);

  const withOverlaps = hintView(
    row({ overlaps: { device: "Toaster", uuid: "dev-9" } }),
  );
  assert.equal(withOverlaps.kind, "none");
  assert.equal(withOverlaps.showOverlapsChip, true);
});

test("hintView: a resembles with no overlaps is kind resembles", () => {
  const view = hintView(row({ resembles: resembles() }));
  assert.equal(view.kind, "resembles");
  assert.equal(view.uuid, "dev-1");
  assert.equal(view.device, "Kettle");
  assert.equal(view.showOverlapsChip, false);
});

test("hintView: a null or missing resembles and a missing overlaps never throw", () => {
  assert.equal(hintView(row({ resembles: null })).kind, "none");
  // An old fixture or backend may omit both new fields entirely.
  const stripped = row();
  delete (stripped as { resembles?: unknown }).resembles;
  assert.equal(hintView(stripped).kind, "none");
  const noOverlaps = row({ resembles: resembles() });
  delete (noOverlaps as { overlaps?: unknown }).overlaps;
  assert.equal(hintView(noOverlaps).kind, "resembles");
  assert.equal(hintView(noOverlaps).showOverlapsChip, false);
});

test("hintView: a null, empty or whitespace-only device name reads as an unknown name", () => {
  assert.equal(hintView(row({ resembles: resembles({ device: null }) })).device, null);
  assert.equal(hintView(row({ resembles: resembles({ device: "" }) })).device, null);
  assert.equal(hintView(row({ resembles: resembles({ device: "   " }) })).device, null);
  assert.equal(
    hintView(row({ resembles: resembles({ device: "  Kettle " }) })).device,
    "Kettle",
  );
});

test("hintView: combined only when overlaps.uuid is a non-empty string equal to resembles.uuid", () => {
  const combined = hintView(
    row({
      resembles: resembles({ uuid: "dev-1" }),
      overlaps: { device: "Kettle", uuid: "dev-1" },
    }),
  );
  assert.equal(combined.kind, "combined");
  assert.equal(combined.showOverlapsChip, false);

  for (const uuid of [null, "", undefined] as const) {
    const view = hintView(
      row({
        resembles: resembles({ uuid: "dev-1" }),
        overlaps: { device: "Kettle", uuid },
      }),
    );
    assert.equal(view.kind, "resembles", `uuid ${String(uuid)} never combines`);
    assert.equal(view.showOverlapsChip, true);
  }

  const different = hintView(
    row({
      resembles: resembles({ uuid: "dev-1" }),
      overlaps: { device: "Toaster", uuid: "dev-2" },
    }),
  );
  assert.equal(different.kind, "resembles");
  assert.equal(different.showOverlapsChip, true);
});

test("hintView: canMerge is switched and the uuid in mergeTargets (D-07)", () => {
  assert.equal(
    hintView(row({ resembles: resembles() }), [target()]).canMerge,
    true,
  );
  assert.equal(
    hintView(row({ kind: "program", resembles: resembles() }), [target()]).canMerge,
    false,
    "a program row never merges",
  );
  assert.equal(
    hintView(row({ resembles: resembles() }), [target({ uuid: "other" })]).canMerge,
    false,
    "a uuid not in the list never merges",
  );
  assert.equal(
    hintView(row({ resembles: resembles() })).canMerge,
    false,
    "mergeTargets defaults to an empty list",
  );
});

// --- hintChipLabel: the four chip keys --------------------------------------

test("hintChipLabel: the four cases pick the four chip keys, in both languages", () => {
  const known = [
    hintView(row({ resembles: resembles() })),
    hintView(
      row({
        resembles: resembles(),
        overlaps: { device: "Kettle", uuid: "dev-1" },
      }),
    ),
  ];
  const unknown = [
    hintView(row({ resembles: resembles({ device: null }) })),
    hintView(
      row({
        resembles: resembles({ device: null }),
        overlaps: { device: "Kettle", uuid: "dev-1" },
      }),
    ),
  ];

  for (const lang of ["en", "de"] as const) {
    assert.equal(
      hintChipLabel(known[0], lang),
      t(lang, "chip.resembles", { device: "Kettle" }),
    );
    assert.equal(
      hintChipLabel(known[1], lang),
      t(lang, "chip.resembles_overlaps", { device: "Kettle" }),
    );
    assert.equal(
      hintChipLabel(unknown[0], lang),
      t(lang, "chip.resembles_unknown"),
    );
    assert.equal(
      hintChipLabel(unknown[1], lang),
      t(lang, "chip.resembles_overlaps_unknown"),
    );
  }
});

test("hintChipLabel text is composed with no raw placeholder, null or undefined", () => {
  const samples = [
    hintView(row({ resembles: resembles() })),
    hintView(row({ resembles: resembles({ device: null }) })),
    hintView(
      row({ resembles: resembles(), overlaps: { device: "Kettle", uuid: "dev-1" } }),
    ),
    hintView(
      row({
        resembles: resembles({ device: null }),
        overlaps: { device: "Kettle", uuid: "dev-1" },
      }),
    ),
  ];
  for (const lang of ["en", "de"] as const) {
    for (const view of samples) {
      const text = hintChipLabel(view, lang);
      assert.ok(!text.includes("{device}"), `${lang}: ${text}`);
      assert.ok(!/\bnull\b|\bundefined\b/.test(text), `${lang}: ${text}`);
    }
  }
});

// --- hintActionLabels: the two button labels --------------------------------

test("hintActionLabels: compare and merge with the name, or the _unknown variant", () => {
  const known = hintView(row({ resembles: resembles() }));
  for (const lang of ["en", "de"] as const) {
    const labels = hintActionLabels(known, lang);
    assert.equal(labels.compare, t(lang, "resembles.compare", { device: "Kettle" }));
    assert.equal(labels.merge, t(lang, "resembles.merge", { device: "Kettle" }));
  }
  const unknown = hintView(row({ resembles: resembles({ device: null }) }));
  for (const lang of ["en", "de"] as const) {
    const labels = hintActionLabels(unknown, lang);
    assert.equal(labels.compare, t(lang, "resembles.compare_unknown"));
    assert.equal(labels.merge, t(lang, "resembles.merge_unknown"));
    assert.ok(!labels.compare.includes("{device}"), labels.compare);
    assert.ok(!labels.merge.includes("{device}"), labels.merge);
  }
});

// --- hintFigures: the four table cells (S61) --------------------------------

test("hintFigures: numbers format through formatStep/formatDuration, a null prints common.na", () => {
  const known = hintFigures(row({ resembles: resembles() }), "en");
  assert.equal(known.thisStep, "+850 W");
  assert.equal(known.otherStep, "+900 W");
  assert.equal(known.thisDuration, "12 min");
  assert.equal(known.otherDuration, "12 min");

  const nul = hintFigures(
    row({
      resembles: resembles({
        this: { step_w: null, dur_s: null },
        other: { step_w: 900, dur_s: null },
      }),
    }),
    "de",
  );
  assert.equal(nul.thisStep, t("de", "common.na"));
  assert.equal(nul.thisDuration, t("de", "common.na"));
  assert.equal(nul.otherStep, "+900 W");
  assert.equal(nul.otherDuration, t("de", "common.na"));
});

test("hintFigures with no resembles prints common.na everywhere, never 0 or 0 W", () => {
  const view = hintFigures(row(), "en");
  const na = t("en", "common.na");
  assert.equal(view.thisStep, na);
  assert.equal(view.otherStep, na);
  assert.equal(view.thisDuration, na);
  assert.equal(view.otherDuration, na);
});

// --- The 13 new strings (D-14: en and de together; MRG-08 copy rules) -------

/** Every new hint key of the UI-SPEC "Full string table", in table order. */
const HINT_KEYS: StringKey[] = [
  "chip.resembles",
  "chip.resembles_unknown",
  "chip.resembles_overlaps",
  "chip.resembles_overlaps_unknown",
  "resembles.col_this",
  "resembles.col_device_unknown",
  "resembles.table_label",
  "resembles.device_generic",
  "resembles.compare",
  "resembles.compare_unknown",
  "resembles.merge",
  "resembles.merge_unknown",
  "resembles.note",
];

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
}

test("the 13 hint keys exist in en and de with identical placeholders", () => {
  assert.equal(HINT_KEYS.length, 13, "the table holds 13 keys");
  assert.equal(new Set(HINT_KEYS).size, HINT_KEYS.length, "no key is listed twice");
  for (const key of HINT_KEYS) {
    for (const [lang, table] of TABLES) {
      const text = table[key];
      assert.equal(typeof text, "string", `${lang} is missing ${key}`);
      assert.ok((text ?? "").length > 0, `${lang} ${key} is empty`);
    }
    assert.deepEqual(
      placeholders(en[key]),
      placeholders(de[key]),
      `${key} placeholders differ between en and de`,
    );
  }
});

test("no hint string carries a percent or a banned sameness word (MRG-08)", () => {
  const banned = /%|duplicate|same device|Duplikat|gleiches Gerät|identisch|derselbe/i;
  for (const [lang, table] of TABLES) {
    for (const key of HINT_KEYS) {
      const text = table[key] ?? "";
      assert.ok(!banned.test(text), `${lang} ${key} carries a banned word: ${text}`);
    }
  }
});

// --- The row component source pin (S60) -------------------------------------

const CANDIDATE_ROW = readFileSync(
  new URL("../src/components/pg-candidate-row.ts", import.meta.url),
  "utf8",
);

test("pg-candidate-row calls hintView and places the hint chip immediately before Overlaps", () => {
  assert.match(CANDIDATE_ROW, /hintView\(/, "the row must call hintView");
  assert.match(CANDIDATE_ROW, /hintChipLabel\(/, "the row must use hintChipLabel");

  const lines = CANDIDATE_ROW.split("\n");
  const hintAt = lines.findIndex((l) => l.includes("hintChipLabel(hint"));
  const overlapsAt = lines.findIndex((l) => l.includes('"chip.overlaps"'));
  assert.ok(hintAt >= 0, "the hint chip line must exist");
  assert.ok(
    overlapsAt > hintAt,
    "the hint chip must sit before the Overlaps chip",
  );

  // The hint chip is plain: no preview dashed border and no emphasis accent.
  const hintLine = lines[hintAt];
  assert.ok(hintLine.includes("pg-chip"), hintLine);
  assert.ok(!/preview|emphasis/.test(hintLine), hintLine);

  // The Overlaps chip is skipped when the hint already covers the device.
  assert.match(
    CANDIDATE_ROW,
    /showOverlapsChip/,
    "the row must honour showOverlapsChip",
  );
});
