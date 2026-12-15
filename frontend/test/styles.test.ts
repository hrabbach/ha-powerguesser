// G-10-14 style-invariant guard: the three 10-UI-REVIEW.md cosmetic defects
// (Findings 1-3) must not regress.
//
// The components are LitElements and cannot be imported under `node --test`
// (no DOM, no HTMLElement), so — like panel.test.ts and contrast.test.ts — this
// reads the committed sources relative to this file and asserts the CSS
// declarations directly.
//
// The three pinned invariants (UI-SPEC Dialogs / Color / Spacing):
//   1. pg-dialog.ts owns the shared Confirm/Rename field block: `.field-row`
//      stacks, `input[type="text"]` carries the 44 px control + `--pg-control-border`,
//      `input[aria-invalid="true"]` (source-order after the type rule) switches the
//      border to `--pg-danger`, `.field-hint` is `--pg-text-2` and `.field-error`
//      is `--pg-danger`.
//   2. tokens.ts points the forced-colors chip border at the live `.chip` class
//      (the inner span of `<pg-chip>`), never the dead `.pg-chip` custom-element tag.
//   3. pg-toolbar.ts sets the `.toolbar` inline padding to the 8 px (`sm`) token.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const DIALOG = readFileSync(
  new URL("../src/components/pg-dialog.ts", import.meta.url),
  "utf8",
);
const TOKENS = readFileSync(
  new URL("../src/styles/tokens.ts", import.meta.url),
  "utf8",
);
const TOOLBAR = readFileSync(
  new URL("../src/components/pg-toolbar.ts", import.meta.url),
  "utf8",
);
const BUTTON = readFileSync(
  new URL("../src/components/pg-button.ts", import.meta.url),
  "utf8",
);
const PANEL = readFileSync(new URL("../src/panel.ts", import.meta.url), "utf8");
const MERGE = readFileSync(
  new URL("../src/components/pg-merge-dialog.ts", import.meta.url),
  "utf8",
);
const FIELDS = readFileSync(
  new URL("../src/styles/fields.ts", import.meta.url),
  "utf8",
);
const CAPTURE_TARGET = readFileSync(
  new URL("../src/components/pg-capture-target.ts", import.meta.url),
  "utf8",
);
const CHIP = readFileSync(
  new URL("../src/components/pg-chip.ts", import.meta.url),
  "utf8",
);
const NOTICE = readFileSync(
  new URL("../src/components/pg-notice.ts", import.meta.url),
  "utf8",
);

/** The body of the block opened by `{` after `selector`, found by
 *  brace-counting to the matching `}`. Locating the brace by index (rather than
 *  a flat `[^}]*` regex) is what lets the same helper read a nested
 *  `@media (...)` block. Returns null when the selector or its brace is absent. */
function findRule(source: string, selector: string): string | null {
  const at = source.indexOf(selector);
  if (at < 0) {
    return null;
  }
  const open = source.indexOf("{", at);
  if (open < 0) {
    return null;
  }
  let depth = 0;
  for (let i = open; i < source.length; i += 1) {
    const ch = source[i];
    if (ch === "{") {
      depth += 1;
    } else if (ch === "}") {
      depth -= 1;
      if (depth === 0) {
        return source.slice(open + 1, i);
      }
    }
  }
  return null;
}

/** A rule body that must exist, whitespace-normalised for declaration matching. */
function ruleBody(source: string, selector: string): string {
  const body = findRule(source, selector);
  assert.ok(body !== null, `rule not found in source: ${selector}`);
  return body.replace(/\s+/g, " ").trim();
}

/** True when the (normalised) rule body carries exactly this declaration. */
function hasDecl(body: string, decl: string): boolean {
  return body.includes(decl.replace(/\s+/g, " ").trim());
}

test(".field-row stacks the label, the input and the hint/error slot", () => {
  const body = ruleBody(FIELDS, ".field-row");
  assert.ok(hasDecl(body, "display: flex;"), "`.field-row` must be a flex column");
  assert.ok(hasDecl(body, "flex-direction: column;"));
  assert.ok(hasDecl(body, "gap: 8px;"));
});

test('input[type="text"] is the themed 44 px control', () => {
  const body = ruleBody(FIELDS, 'input[type="text"]');
  assert.ok(hasDecl(body, "min-height: 44px;"));
  assert.ok(hasDecl(body, "padding: 8px 12px;"));
  assert.ok(hasDecl(body, "border: 1px solid var(--pg-control-border);"));
  assert.ok(hasDecl(body, "border-radius: 8px;"));
  assert.ok(hasDecl(body, "background: var(--pg-surface);"));
  assert.ok(hasDecl(body, "color: var(--pg-text);"));
  assert.ok(hasDecl(body, "font: inherit;"));
});

test('input[aria-invalid="true"] switches the border to --pg-danger, source-ordered after input[type="text"]', () => {
  const body = ruleBody(FIELDS, 'input[aria-invalid="true"]');
  assert.ok(hasDecl(body, "border-color: var(--pg-danger);"));
  // The two attribute+type selectors share specificity, so source order decides:
  // the danger rule must come after the base field rule.
  const base = FIELDS.indexOf('input[type="text"]');
  const danger = FIELDS.indexOf('input[aria-invalid="true"]');
  assert.ok(base >= 0 && danger >= 0, "both input rules must be present");
  assert.ok(
    danger > base,
    'input[aria-invalid="true"] must appear AFTER input[type="text"]',
  );
});

test("select and datetime-local carry the same 44 px field shape (S6)", () => {
  // The base field rule's selector lists the select and the datetime-local
  // control beside input[type="text"], so the Capture target select and the
  // window time inputs share the field shape.
  const at = FIELDS.indexOf('input[type="text"]');
  const selector = FIELDS.slice(at, FIELDS.indexOf("{", at));
  assert.ok(selector.includes("select"), "the field rule covers select");
  assert.ok(
    selector.includes('input[type="datetime-local"]'),
    "the field rule covers datetime-local",
  );
  const body = ruleBody(FIELDS, 'input[type="text"]');
  assert.ok(hasDecl(body, "min-height: 44px;"));
});

test(".field-hint is --pg-text-2 and .field-error is --pg-danger", () => {
  assert.ok(
    hasDecl(ruleBody(FIELDS, ".field-hint"), "color: var(--pg-text-2);"),
    ".field-hint must use the secondary text token",
  );
  assert.ok(
    hasDecl(ruleBody(FIELDS, ".field-error"), "color: var(--pg-danger);"),
    ".field-error must use the danger token",
  );
});

test("the shared field block lives in fields.ts and both cards adopt it", () => {
  // The base owns the rules; pg-dialog and pg-capture-target adopt the same
  // fieldStyles so a dialog field and the S6 target field cannot drift apart.
  assert.ok(findRule(FIELDS, ".field-row") !== null);
  assert.ok(findRule(FIELDS, 'input[type="text"]') !== null);
  assert.ok(findRule(FIELDS, 'input[aria-invalid="true"]') !== null);
  assert.ok(DIALOG.includes("fieldStyles"), "pg-dialog adopts fieldStyles");
  assert.ok(
    CAPTURE_TARGET.includes("fieldStyles"),
    "pg-capture-target adopts fieldStyles",
  );
});

test("the toolbar inline padding is the 8 px sm token", () => {
  const body = ruleBody(TOOLBAR, ".toolbar");
  assert.ok(hasDecl(body, "padding: 0 8px;"));
  assert.ok(
    !TOOLBAR.includes("padding: 0 16px"),
    "the toolbar must not keep the 16 px inline padding",
  );
});

test("the forced-colors chip border targets the live .chip class", () => {
  const block = ruleBody(TOKENS, "@media (forced-colors: active)");
  assert.ok(hasDecl(block, "border: 1px solid CanvasText;"));
  assert.ok(
    /(^|[\s,])\.chip($|[\s,{])/.test(block),
    "the forced-colors rule must list the live `.chip` class",
  );
  assert.ok(
    !block.includes(".pg-chip"),
    "the retired dead `.pg-chip` class must not be listed",
  );
  // `button` stays in the selector list.
  assert.ok(/button/.test(block), "the forced-colors rule must keep `button`");
});

test("the outlined/text/icon hover rules never paint a disabled button", () => {
  const at = BUTTON.indexOf(".btn.outlined:hover");
  assert.ok(at >= 0, "the outlined hover rule must exist");
  const list = BUTTON.slice(at, BUTTON.indexOf("{", at));
  for (const selector of [
    ".btn.outlined:hover",
    ".btn.text:hover",
    ".btn.icon:hover",
  ]) {
    assert.ok(
      list.includes(`${selector}:not([aria-disabled="true"])`),
      `${selector} must exclude disabled buttons: it outspecificates .btn[aria-disabled="true"] (review !24)`,
    );
  }
  assert.ok(
    hasDecl(ruleBody(BUTTON, ".btn.outlined:hover"), "background: var(--pg-hover);"),
    "the hover set must keep the hover background",
  );
});

test("self-proof: the extractor is genuinely coupled to the rule it names", () => {
  // A rule moved out of a deliberately mutated copy must fail the assertion, so
  // an accidentally-deleted rule cannot pass silently.
  const mutated = FIELDS.replace(/\.field-hint\s*\{[^}]*\}/, "");
  assert.notEqual(mutated, FIELDS, "the mutation must change the source");
  assert.equal(
    findRule(mutated, ".field-hint"),
    null,
    "the removed .field-hint rule must no longer be found",
  );
  assert.ok(
    findRule(FIELDS, ".field-hint") !== null,
    "the unmutated source still carries .field-hint",
  );
});

test("tokens' :host no longer lays out or paints every component host", () => {
  // `:host {` (with the brace) skips the header comment that also says `:host`.
  const body = ruleBody(TOKENS, ":host {");
  // The shared block is adopted by every component's shadow root: a `--pg-bg`
  // rectangle and `height: 100%` behind each one is a stray painted box and a
  // stretch in definite-height flex rows (review !24).
  assert.ok(
    !hasDecl(body, "background: var(--pg-bg);"),
    "tokens must not paint a background behind every component host (review !24)",
  );
  assert.ok(
    !hasDecl(body, "height: 100%;"),
    "tokens must not stretch every component host (review !24)",
  );
  assert.ok(
    !hasDecl(body, "display: block;"),
    "tokens must not lay out every component host (review !24)",
  );
  // The inherited foundation stays: the colour and the custom properties.
  assert.ok(
    hasDecl(body, "color: var(--pg-text);"),
    "tokens keeps the inherited text colour",
  );
  assert.ok(
    hasDecl(body, "--pg-bg: var(--primary-background-color, var(--pg-fb-bg));"),
    "tokens keeps the --pg-* custom properties",
  );
});

test("the panel root owns the page frame that tokens gave up", () => {
  const body = ruleBody(PANEL, ":host {");
  assert.ok(hasDecl(body, "display: block;"), "the panel root must be a block");
  assert.ok(hasDecl(body, "height: 100%;"), "the panel root must fill its height");
  assert.ok(
    hasDecl(body, "background: var(--pg-bg);"),
    "the panel root must paint --pg-bg (review !24)",
  );
});

// Phase 11 carry-in corrections (UI-SPEC Carry-in corrections 78-93): the
// open 10-UI-REVIEW finding (Label sub-roles at weight 500) and the 4 px gap.
test(".pg-term is the Label-at-500 typography role (carry-in 1)", () => {
  const body = ruleBody(TOKENS, ".pg-term {");
  assert.ok(hasDecl(body, "font-size: 12px;"), ".pg-term is Label size");
  assert.ok(hasDecl(body, "font-weight: 500;"), ".pg-term is weight 500");
  assert.ok(hasDecl(body, "line-height: 1.5;"));
  // The 400-weight role stays for body-level labels.
  assert.ok(
    hasDecl(ruleBody(TOKENS, ".pg-label {"), "font-weight: 400;"),
    ".pg-label keeps its 400 weight",
  );
  // The chips, the runs-table column headers and every dl term use it.
  const CHIP = readFileSync(
    new URL("../src/components/pg-chip.ts", import.meta.url),
    "utf8",
  );
  const RUNS = readFileSync(
    new URL("../src/components/pg-runs-table.ts", import.meta.url),
    "utf8",
  );
  const EVIDENCE = readFileSync(
    new URL("../src/components/pg-evidence.ts", import.meta.url),
    "utf8",
  );
  assert.ok(CHIP.includes("chip pg-term"), "the chip carries .pg-term");
  assert.ok(RUNS.includes("rhead pg-term"), "the runs-table header carries .pg-term");
  assert.ok(
    EVIDENCE.includes('<dt class="pg-term">'),
    "the evidence dl terms carry .pg-term",
  );
});

test("the merge dialog's meta gap is a 4 px multiple (carry-in 2)", () => {
  assert.ok(
    hasDecl(ruleBody(MERGE, ".meta-wrap"), "gap: 4px;"),
    "the meta wrap must use the 4 px scale",
  );
  assert.ok(
    !MERGE.includes("gap: 2px"),
    "the retired 2 px gap must not reappear",
  );
});

// Phase 11 (S1, D-14): the in-panel tab strip geometry.
test("the tab strip is 48 px with 14/500 labels and a 4 px accent bar", () => {
  const TABS = readFileSync(
    new URL("../src/components/pg-tabs.ts", import.meta.url),
    "utf8",
  );
  const strip = ruleBody(TABS, ".strip {");
  assert.ok(hasDecl(strip, "min-height: 48px;"), "the strip is 48 px (S1)");
  assert.ok(hasDecl(strip, "display: flex;"), "the tabs sit in a row (S1)");
  const tab = ruleBody(TABS, ".tab {");
  assert.ok(hasDecl(tab, "font-size: 14px;"), "the tab label is 14 px (S1)");
  assert.ok(
    hasDecl(tab, "font-weight: 500;"),
    "the label weight is 500 in both states (S1)",
  );
  assert.ok(hasDecl(tab, "min-height: 48px;"), "each tab is a 48 px target (S1)");
  assert.ok(
    hasDecl(ruleBody(TABS, ".tab.selected::after"), "height: 4px;"),
    "the selected tab carries a 4 px accent bar (S1)",
  );
  // A label that cannot fit wraps to two lines (no ellipsis), so the strip can
  // grow to 64 px.
  assert.ok(
    !TABS.includes("text-overflow: ellipsis"),
    "tab labels never ellipsize (S1 overflow)",
  );
});

// Phase 21 (S60, D-09): the chip and notice wrap hardening. A long German
// combined chip must wrap inside its own border, and the detail's figures table
// needs the notice's full text width. Both changes are additive: a one-line chip
// stays 24 px and every shipped notice renders unchanged.
test("pg-chip lets its label wrap inside the border without changing a one-line chip", () => {
  const host = ruleBody(CHIP, ":host {");
  assert.ok(hasDecl(host, "min-width: 0;"), "the host must be shrinkable (S60)");
  assert.ok(hasDecl(host, "max-width: 100%;"), "the chip never exceeds the row");

  const chip = ruleBody(CHIP, ".chip {");
  assert.ok(
    hasDecl(chip, "overflow-wrap: anywhere;"),
    "an unbroken name breaks anywhere instead of overflowing",
  );
  assert.ok(hasDecl(chip, "text-align: start;"), "wrapped lines start at the inline start");

  // The shipped geometry is unchanged: a one-line chip is still exactly 24 px.
  assert.ok(hasDecl(chip, "min-height: 24px;"), "the 24 px height is unchanged");
  assert.ok(hasDecl(chip, "padding: 0 8px;"), "the inline padding is unchanged");
  assert.ok(hasDecl(chip, "border: 1px solid transparent;"), "the 1 px border is unchanged");
  assert.ok(!chip.includes("padding-block"), "no vertical padding is added (S60)");
  assert.ok(
    hasDecl(ruleBody(CHIP, ".chip.preview"), "border-style: dashed;"),
    "the preview variant is untouched",
  );
  assert.ok(
    hasDecl(ruleBody(CHIP, ".chip.emphasis"), "border-color: var(--pg-accent);"),
    "the emphasis variant is untouched",
  );
});

test("the forced-colors chip border still targets the live .chip class", () => {
  const block = ruleBody(CHIP, "@media (forced-colors: active)");
  assert.ok(hasDecl(block, "border-color: CanvasText;"));
  assert.ok(
    /(^|[\s,])\.chip($|[\s,{])/.test(block),
    "the forced-colors rule must list the live `.chip` class",
  );
});

test("the chip text keeps the Label-strong line-height the wrapped glyphs rely on", () => {
  // The chip is a `.pg-term` span; S60 wraps it with no vertical padding, so the
  // glyphs stay inside the border only while that role's line-height is 1.5.
  assert.ok(CHIP.includes("chip pg-term"), "the chip carries the .pg-term role");
  assert.ok(
    hasDecl(ruleBody(TOKENS, ".pg-term {"), "line-height: 1.5;"),
    "the Label-strong role keeps line-height 1.5 (S60)",
  );
});

test("pg-notice's text span takes the notice's free width, notice geometry unchanged", () => {
  const span = ruleBody(NOTICE, ".notice > span");
  assert.ok(hasDecl(span, "flex: 1 1 auto;"), "the text span fills the free width");
  assert.ok(hasDecl(span, "min-width: 0;"), "slotted block content may shrink to fit");

  // The shipped notice geometry is untouched, so existing notices look the same.
  const notice = ruleBody(NOTICE, ".notice {");
  assert.ok(hasDecl(notice, "padding: 16px;"), "the notice padding is unchanged");
  assert.ok(hasDecl(notice, "gap: 12px;"), "the icon-to-text gap is unchanged");
  assert.ok(
    hasDecl(notice, "border-inline-start: 4px solid var(--pg-control-border);"),
    "the notice bar is unchanged",
  );
  assert.ok(hasDecl(notice, "border-radius: 8px;"), "the notice radius is unchanged");
});
