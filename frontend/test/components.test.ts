// MR !24 review-fix guards for the shared components: the backdrop rectangle
// check, the opener connection check, the banner's explicit button type and the
// Confirm gate normalisation.
//
// Like styles.test.ts and panel.test.ts, these are LitElements and cannot be
// imported under `node --test` (no DOM, no HTMLElement), so each invariant is
// pinned against the committed source text instead.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { tn } from "../src/lib/i18n.ts";

const DIALOG = readFileSync(
  new URL("../src/components/pg-dialog.ts", import.meta.url),
  "utf8",
);
const BANNER = readFileSync(
  new URL("../src/components/pg-banner.ts", import.meta.url),
  "utf8",
);
const CONFIRM = readFileSync(
  new URL("../src/components/pg-confirm-dialog.ts", import.meta.url),
  "utf8",
);
const MERGE = readFileSync(
  new URL("../src/components/pg-merge-dialog.ts", import.meta.url),
  "utf8",
);
const RUNS_TABLE = readFileSync(
  new URL("../src/components/pg-runs-table.ts", import.meta.url),
  "utf8",
);
const TOAST = readFileSync(
  new URL("../src/components/pg-toast.ts", import.meta.url),
  "utf8",
);
const CANDIDATE_DETAIL = readFileSync(
  new URL("../src/components/pg-candidate-detail.ts", import.meta.url),
  "utf8",
);
const CANDIDATE_ROW = readFileSync(
  new URL("../src/components/pg-candidate-row.ts", import.meta.url),
  "utf8",
);
const EVIDENCE = readFileSync(
  new URL("../src/components/pg-evidence.ts", import.meta.url),
  "utf8",
);
const TRACE_CHART = readFileSync(
  new URL("../src/components/pg-trace-chart.ts", import.meta.url),
  "utf8",
);
const COMPARE_DIALOG = readFileSync(
  new URL("../src/components/pg-compare-dialog.ts", import.meta.url),
  "utf8",
);
const COMPARE = readFileSync(
  new URL("../src/components/pg-compare.ts", import.meta.url),
  "utf8",
);
const WINDOW_SELECT = readFileSync(
  new URL("../src/components/pg-window-select.ts", import.meta.url),
  "utf8",
);
const RESIDUAL_CHART = readFileSync(
  new URL("../src/components/pg-residual-chart.ts", import.meta.url),
  "utf8",
);
const CAPTURE_RESULT = readFileSync(
  new URL("../src/components/pg-capture-result.ts", import.meta.url),
  "utf8",
);
const CAPTURE_TARGET = readFileSync(
  new URL("../src/components/pg-capture-target.ts", import.meta.url),
  "utf8",
);
const CAPTURE_REASSIGN = readFileSync(
  new URL("../src/components/pg-capture-reassign-dialog.ts", import.meta.url),
  "utf8",
);
const VALIDATION_REPORT = readFileSync(
  new URL("../src/components/pg-validation-report.ts", import.meta.url),
  "utf8",
);
const DEVICES_TAB = readFileSync(
  new URL("../src/components/pg-devices-tab.ts", import.meta.url),
  "utf8",
);
const EN_TABLE = readFileSync(
  new URL("../src/i18n/en.ts", import.meta.url),
  "utf8",
);
const DE_TABLE = readFileSync(
  new URL("../src/i18n/de.ts", import.meta.url),
  "utf8",
);
const TRACES = readFileSync(
  new URL("../src/components/pg-traces.ts", import.meta.url),
  "utf8",
);
const TABS = readFileSync(
  new URL("../src/components/pg-tabs.ts", import.meta.url),
  "utf8",
);
const PROPOSAL_CARD = readFileSync(
  new URL("../src/components/pg-proposal-card.ts", import.meta.url),
  "utf8",
);
const DEVICE_DETAIL = readFileSync(
  new URL("../src/components/pg-device-detail.ts", import.meta.url),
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
const BUTTON = readFileSync(
  new URL("../src/components/pg-button.ts", import.meta.url),
  "utf8",
);
const DEVICE_ROW = readFileSync(
  new URL("../src/components/pg-device-row.ts", import.meta.url),
  "utf8",
);
const MERGE_PENDING_CARD = readFileSync(
  new URL("../src/components/pg-merge-pending-card.ts", import.meta.url),
  "utf8",
);
const MERGE_DEVICE_DIALOG = readFileSync(
  new URL("../src/components/pg-merge-device-dialog.ts", import.meta.url),
  "utf8",
);
const MERGE_APPLIED_CARD = readFileSync(
  new URL("../src/components/pg-merge-applied-card.ts", import.meta.url),
  "utf8",
);
const MERGE_UNDO_DIALOG = readFileSync(
  new URL("../src/components/pg-merge-undo-dialog.ts", import.meta.url),
  "utf8",
);
const CANDIDATE_LIST = readFileSync(
  new URL("../src/components/pg-candidate-list.ts", import.meta.url),
  "utf8",
);
const OC_CFM = readFileSync(
  new URL("../src/components/pg-occurrence-dismiss-dialog.ts", import.meta.url),
  "utf8",
);
const DISMISSED_LIST = readFileSync(
  new URL("../src/components/pg-dismissed-list.ts", import.meta.url),
  "utf8",
);
const PANEL_SRC = readFileSync(
  new URL("../src/panel.ts", import.meta.url),
  "utf8",
);

/** The source from `decl` up to the next two-space-indented closing brace: the
 *  body of a method or an arrow-function property. */
function block(source: string, decl: string): string {
  const at = source.indexOf(decl);
  assert.ok(at >= 0, `declaration not found: ${decl}`);
  const end = source.indexOf("\n  }", at);
  assert.ok(end >= 0, `closing brace not found for: ${decl}`);
  return source.slice(at, end);
}

test("a backdrop click is only a click OUTSIDE the dialog's box", () => {
  const body = block(DIALOG, "private _onBackdrop");
  // The dialog has 24 px padding; a click on that padding has the dialog as its
  // `event.target` but is inside the box, so the plain target test is not enough.
  assert.match(
    body,
    /getBoundingClientRect\(\)/,
    "the backdrop check must compare against the dialog's rect (review !24)",
  );
  assert.match(body, /event\.clientX/, "the rect test must read the click's X");
  assert.match(body, /event\.clientY/, "the rect test must read the click's Y");
  assert.match(
    body,
    /\binside\b/,
    "a click inside the box (the padding) must not cancel (review !24)",
  );
});

test("_finish never focuses an opener that was removed", () => {
  const body = block(DIALOG, "private _finish()");
  assert.match(
    body,
    /this\._opener\?\.isConnected/,
    "_finish must guard the opener focus with isConnected (review !24)",
  );
});

test('the banner action button is type="button"', () => {
  assert.match(
    BANNER,
    /<button[^>]*class="action"[^>]*type="button"/,
    'the banner action must not default to type=submit (review !24)',
  );
});

test("the Confirm gate is normalised before the gated test", () => {
  const body = block(CONFIRM, "protected renderBody()");
  assert.match(
    body,
    /const gate = this\.gate \?\? null;/,
    "renderBody must normalise an undefined gate to null (review !24)",
  );
  assert.match(
    body,
    /const gated = gate !== null \|\| this\._gateShown;/,
    "gated must be computed from the normalised gate (review !24)",
  );
  assert.ok(
    !/this\.gate !== null/.test(body),
    "an unassigned gate is undefined, which `!== null` misreads as gated (review !24)",
  );
});

test("the merge dialog derives its submit state from the resolved sources", () => {
  // The raw tick count can outlive a list refresh that dropped a ticked id, so
  // submitEnabled, the none_selected helper and the sent sources must all agree
  // on what mergeSources actually resolves (review !24).
  const detail = block(MERGE, "protected submitDetail()");
  assert.match(
    detail,
    /this\._resolvedSources\(\)/,
    "submitDetail must send the resolved sources (review !24)",
  );
  const disabled = block(MERGE, "protected submitDisabled()");
  assert.match(
    disabled,
    /this\._resolvedSources\(\)\.length === 0/,
    "submitDisabled must derive from the resolved sources, not the raw tick count (review !24)",
  );
  const body = block(MERGE, "protected renderBody()");
  assert.match(
    body,
    /this\._resolvedSources\(\)\.length === 0/,
    "the none_selected helper must derive from the resolved sources (review !24)",
  );
  assert.match(
    MERGE,
    /private _resolvedSources\(\): MergeSource\[\] \{[\s\S]*?mergeSources\(this\.rows \?\? \[\], \[\.\.\.this\._ticked\], this\.targetId\)/,
    "_resolvedSources must delegate to mergeSources (review !24)",
  );
});

test("the merge dialog renders a bare n/a for a missing share", () => {
  const body = block(MERGE, "private _meta(");
  // A missing share must render `common.na` alone, never "n/a % of residual
  // energy" with the unit glued to the NA (review !24).
  assert.match(
    body,
    /row\.share_train === null \|\| row\.share_train === undefined/,
    "_meta must return bare n/a for a null/undefined share_train (review !24)",
  );
  assert.match(
    body,
    /return na;/,
    "the missing-share branch must return the bare n/a text (review !24)",
  );
});

test("the runs table is its own inline-size container", () => {
  // The 560px query must resolve against the table's own width, not the panel
  // `.body`, so the two-line reflow tracks the table in the two-pane layout
  // (review !24).
  assert.match(
    RUNS_TABLE,
    /:host\s*\{[^}]*container-type:\s*inline-size;/,
    "pg-runs-table's :host must set container-type: inline-size (review !24)",
  );
});

test("the toast pauses for hover and focus independently", () => {
  // A toast that is both hovered and focused may only restart once neither is
  // active, or focusout restarts the timer while still hovered (review !24).
  assert.match(TOAST, /private _hovered = false;/, "the toast must track hover");
  assert.match(TOAST, /private _focused = false;/, "the toast must track focus");
  assert.match(TOAST, /this\._hovered = true;/, "mouseenter must set _hovered");
  assert.match(TOAST, /this\._hovered = false;/, "mouseleave must clear _hovered");
  assert.match(TOAST, /this\._focused = true;/, "focusin must set _focused");
  assert.match(TOAST, /this\._focused = false;/, "focusout must clear _focused");
  const resume = block(TOAST, "private _resume()");
  assert.match(resume, /!this\._hovered/, "_resume must check _hovered");
  assert.match(resume, /!this\._focused/, "_resume must check _focused");
});

test("show() only starts the timer when the toast is neither hovered nor focused", () => {
  // A replacement toast that appears while the pointer still hovers it (or it
  // still holds focus) must not start the timer: no new mouseenter/focusin
  // fires, so it would auto-dismiss while still paused. The gate waits for
  // mouseleave/focusout to resume via _resume() (review !24).
  const body = block(TOAST, "show(text: string,");
  assert.match(
    body,
    /if \(!this\._hovered && !this\._focused\) \{\s*this\._start\(\);\s*\}/,
    "show() must gate _start() on both pause flags (review !24)",
  );
  assert.match(
    body,
    /this\._remaining = ms \?\? \(action \? TOAST_ACTION_MS : TOAST_MS\);/,
    "show(text, action?, ms?) resets the remaining time from the action/ms",
  );
  assert.match(body, /this\.requestUpdate\(\)/, "show() still schedules a render");
});

test("pg-toast defines both delays and re-derives the focus pause from the shadow root", () => {
  // The action toast keeps 10 s while a text-only toast keeps 5 s (S19).
  assert.match(
    TOAST,
    /export const TOAST_ACTION_MS = 10000;/,
    "pg-toast must export TOAST_ACTION_MS = 10000 (S19)",
  );
  assert.match(
    TOAST,
    /export const TOAST_MS = 5000;/,
    "pg-toast must keep TOAST_MS = 5000",
  );
  // A focused Undo button removed by the replacement may fire no focusout, so
  // show() re-derives the pause from the shadow root before deciding to start
  // (Antigravity L451@87f53d3).
  const body = block(TOAST, "show(text: string,");
  assert.match(
    body,
    /this\.shadowRoot\?\.activeElement/,
    "show() must read shadowRoot.activeElement to re-derive the focus pause",
  );
  assert.match(body, /this\._focused = active !== null;/, "show() must reset _focused");
  // The action row keeps one pg-button and drops the container's tabindex.
  assert.match(TOAST, /variant="text"/, "the action toast uses a text pg-button");
  assert.match(TOAST, /focus="inset"/, "the action button draws the inset focus ring");
});

test("pg-runs-table owns a targetKey and never resets its expansion on a re-read", () => {
  assert.match(
    RUNS_TABLE,
    /_expanded:\s*\{\s*state:\s*true\s*\}/,
    "pg-runs-table must declare _expanded reactive, not a manual requestUpdate (review !24)",
  );
  assert.match(RUNS_TABLE, /targetKey/, "pg-runs-table must declare a targetKey property");
  assert.match(
    RUNS_TABLE,
    /expansionReset\(prev, this\.targetKey\)/,
    "willUpdate must reset _expanded through expansionReset on a targetKey change",
  );
  // A re-read of the SAME target (occurrences change, same targetKey) keeps the
  // expansion, so focus can move to the next row's button after a dismissal
  // (UI-SPEC S17/S21; Antigravity L444@87f53d3).
  assert.ok(
    !/changed\.has\("occurrences"\)/.test(RUNS_TABLE),
    "pg-runs-table must not reset its expansion on an occurrences change (S17/S21)",
  );
});

test("the candidate detail is its own inline-size container", () => {
  // The 600px padding query must resolve against the detail card's own width,
  // not the panel `.body` (>= 840 px), so it fires in the ~400-480 px detail
  // pane of the two-pane layout (review !24).
  assert.match(
    CANDIDATE_DETAIL,
    /:host\s*\{[^}]*container-type:\s*inline-size;/,
    "pg-candidate-detail's :host must set container-type: inline-size (review !24)",
  );
});

test("the evidence card is its own inline-size container", () => {
  // The 600px overview query must resolve against the evidence card's own width
  // so the `dl` goes single-column in the two-pane layout (review !24).
  assert.match(
    EVIDENCE,
    /:host\s*\{[^}]*container-type:\s*inline-size;/,
    "pg-evidence's :host must set container-type: inline-size (review !24)",
  );
});

test("the banner reflects its variant to the host", () => {
  // The danger styling is keyed on :host([variant="danger"]); without reflection
  // a `.variant=${"danger"}` property set would keep the info colours while the
  // icon and role say danger (review !24).
  assert.match(
    BANNER,
    /variant:\s*\{\s*type:\s*String,\s*reflect:\s*true\s*\}/,
    "pg-banner must reflect `variant` for the :host([variant=...]) rules (review !24)",
  );
});

test("the runs table renders a per-row Dismiss button dispatching the event", () => {
  // S17: a text pg-button per row with an inset focus ring, dispatching
  // pg-occurrence-dismiss with the row's start, plug flag and origin.
  assert.match(
    RUNS_TABLE,
    /pg-occurrence-dismiss/,
    "pg-runs-table must dispatch pg-occurrence-dismiss (S17)",
  );
  assert.match(
    RUNS_TABLE,
    /variant="text"[\s\S]*?focus="inset"/,
    "each row's Dismiss button uses variant=text and focus=inset (S17)",
  );
  assert.match(
    RUNS_TABLE,
    /runs\.col\.action/,
    "the action column header uses runs.col.action (S17)",
  );
  // T-13-27: no unsafe sink in the runs table.
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      RUNS_TABLE,
    ),
    "pg-runs-table must use Lit text bindings only (T-13-27)",
  );
});

test("the S20 dialog is a filled-danger confirm with the safe Keep-run default", () => {
  assert.match(OC_CFM, /extends PgDialog/, "the S20 dialog extends PgDialog");
  assert.match(OC_CFM, /return "filled-danger";/, "the submit is filled-danger (S20)");
  assert.match(
    OC_CFM,
    /return "occcfm\.cancel";/,
    "the cancel label is occcfm.cancel (S20)",
  );
  assert.match(
    OC_CFM,
    /confirm_plug_run: true/,
    "the submit sends confirm_plug_run true (S20)",
  );
  assert.match(
    OC_CFM,
    /"occ\.dismiss_pending"/,
    "the submit shows occ.dismiss_pending while pending (S20)",
  );
  // The cancel button takes the initial focus (the safe default: Keep run).
  assert.match(OC_CFM, /_focusInitial/, "the dialog focuses its cancel on open");
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      OC_CFM,
    ),
    "the S20 dialog must use Lit text bindings only (T-13-27)",
  );
});

test("the panel routes plug_labelled runs and plug_confirm_required to the S20 dialog", () => {
  // The dialog path keys on plug_labelled alone, never on captured (D-22).
  assert.match(
    PANEL_SRC,
    /if \(detail\.plug_labelled\) \{\s*this\._openOccurrenceConfirm\(detail\);/,
    "the handler must open the dialog from the plug_labelled flag alone (D-22)",
  );
  assert.ok(
    !/detail\.captured/.test(PANEL_SRC),
    "the handler must not read `captured` for the dialog choice (D-22)",
  );
  assert.match(
    PANEL_SRC,
    /code === "plug_confirm_required"/,
    "a plug_confirm_required answer must open the dialog (DISM-05)",
  );
  // D-23: the success toast is shown before the detail re-read, so Undo survives
  // a re-read that finds the capture preview gone.
  const show = PANEL_SRC.indexOf("this._showDismissToast(answer, detail);");
  const reread = PANEL_SRC.indexOf("await this._rereadOpenDetail();");
  assert.ok(
    show >= 0 && reread > show,
    "the Undo toast must be shown before the detail re-read (D-23)",
  );
});

test("pg-trace-chart never animates and keeps its strokes crisp", () => {
  // UI-SPEC Chart Contract: no draw-in, no easing, no transition on a data
  // change, and every stroke is vector-effect: non-scaling-stroke.
  assert.ok(
    !/\btransition\s*:/.test(TRACE_CHART),
    "pg-trace-chart must declare no CSS transition (Chart Contract)",
  );
  assert.ok(
    !/\banimation\s*:/.test(TRACE_CHART),
    "pg-trace-chart must declare no CSS animation (Chart Contract)",
  );
  assert.ok(
    !/@keyframes/.test(TRACE_CHART),
    "pg-trace-chart must declare no keyframes (Chart Contract)",
  );
  assert.match(
    TRACE_CHART,
    /vector-effect/,
    "pg-trace-chart strokes must use vector-effect: non-scaling-stroke",
  );
});

test("the absolute-mode x scale starts at the left margin, not at x 0 (review !26)", () => {
  // Every element placed through xOf (series points, x ticks, the window
  // bracket, the rise/fall markers) must sit inside the plot: without the x0
  // offset the whole absolute-mode chart renders PREVIEW_MARGIN.left (44 px)
  // too far left, over the y axis.
  const body = block(TRACE_CHART, "private _absolute()");
  assert.match(
    body,
    /const xOf = \(ms: number\): number => x0 \+ absoluteX\(ms, fromMs, toMs, plot\.w\);/,
    "absolute mode must offset xOf by the left margin (review !26)",
  );
});

test("the compare y axis never prints duplicate labels on low-power peaks (review !26)", () => {
  // niceMax returns 1, 2 or 2.5 for a side peaking <= 2.5 W; Math.round printed
  // the same label on adjacent gridlines ("0, 0, 1, 1, 1" at maxW 1). Labels
  // below 10 W carry one decimal.
  const body = block(COMPARE, "private _chart(");
  assert.match(
    body,
    /formatDecimal\(lang, value, maxW < 10 \? 1 : 0\)/,
    "compare y labels must keep one decimal below 10 W (review !26)",
  );
  assert.ok(
    !/Math\.round\(value\)/.test(body),
    "compare y labels must not Math.round fractional tick values (review !26)",
  );
});

test("the compare picker radio is a 44 px native hit target with the row's aria-label", () => {
  // The audit requires every interactive element to be at least 44 px, while the
  // UI-SPEC draws a small native radio: the input keeps the native semantics and
  // a 44 px box, and the visible mark is drawn beside it (S4).
  assert.match(
    COMPARE_DIALOG,
    /\.pick\s*\{[^}]*inline-size:\s*44px;\s*block-size:\s*44px;/,
    "the picker radio must own a 44 px hit target",
  );
  assert.match(
    COMPARE_DIALOG,
    /aria-label=\$\{row\.name/,
    "the picker radio must carry the row name as its aria-label",
  );
});

test("the compare view prints the signed difference and the not-comparable step", () => {
  // The difference is the backend's b - a, printed signed, and the step row
  // reads compare.not_comparable for a switched/program pair (D-12).
  assert.match(COMPARE, /formatSigned\(/, "the difference must use formatSigned");
  assert.match(
    COMPARE,
    /compare\.not_comparable/,
    "the step row must read compare.not_comparable when not comparable",
  );
  assert.match(
    COMPARE,
    /compare\.step_note/,
    "the step note must sit under the row",
  );
  assert.ok(
    !/\btransition\s*:/.test(COMPARE) && !/@keyframes/.test(COMPARE),
    "pg-compare must never animate (Chart Contract)",
  );
});

test("the reassign dialog re-renders its reset state on every open (review !26)", () => {
  // _target/_name/_serverInvalid are plain non-reactive fields: open() resets
  // them but without requestUpdate() the still-mounted dialog keeps showing
  // the previous open's target while submitDetail() returns the reset one.
  const body = block(CAPTURE_REASSIGN, "open(): void");
  assert.match(
    body,
    /this\._target = this\.initialTarget \?\? null;[\s\S]*?this\.requestUpdate\(\);[\s\S]*?super\.open\(\);/,
    "open() must requestUpdate() after resetting the plain fields (review !26)",
  );
});

test("the capture target select and name input honour the disabled property (review !26)", () => {
  // pg-capture-tab passes disabled while a capture is open or start/stop is in
  // flight; it was never applied, so the target stayed interactive mid-capture.
  assert.match(
    CAPTURE_TARGET,
    /<select\s+id="cap-target"\s+\?disabled=\$\{this\.disabled \|\| this\.loading\}/,
    "the target select must disable while disabled or loading (review !26)",
  );
  assert.match(
    CAPTURE_TARGET,
    /<input\s+id="cap-name"[\s\S]*?\?disabled=\$\{this\.disabled\}/,
    "the new-device name input must disable with the card (review !26)",
  );
});

test("the validation-report retry is its own event, wired to a report reload (review !26)", () => {
  // The report's retry shared the device list's pg-retry, whose panel handler
  // only reloads the list: a failed report could never be retried.
  assert.match(
    VALIDATION_REPORT,
    /new CustomEvent\("pg-report-retry"/,
    "the report retry must emit pg-report-retry (review !26)",
  );
  assert.match(
    DEVICES_TAB,
    /@pg-report-retry=\$\{this\._onReportRetry\}/,
    "pg-devices-tab must route the report retry (review !26)",
  );
});

test("a failing session's reason is translated, never raw snake_case (review !26)", () => {
  // D-07: the report's own _reason() maps codes through report.reason.*; the
  // session rows must do the same through report.session_reason.*.
  const row = block(VALIDATION_REPORT, "private _sessionRow(");
  assert.match(
    row,
    /this\._sessionReason\(lang, row\.reason\)/,
    "the session row must translate its reason (review !26)",
  );
  assert.ok(
    !/\?\s*row\.reason\s*:/.test(row) && !/:\s*row\.reason\s*;/.test(row),
    "the session row must never print the raw reason code (review !26)",
  );
  for (const table of [EN_TABLE, DE_TABLE]) {
    assert.match(table, /"report\.session_reason\.insufficient_data"/);
    assert.match(table, /"report\.session_reason\.model_error"/);
    assert.match(table, /"report\.session_reason\.unknown"/);
  }
});

test("session rows share the class rows' cell styling (review !26)", () => {
  // .sess-row was only matched by the display/columns rule: no gap, padding,
  // divider, centering or wrapping, so its cells touched while .rrow had all.
  assert.match(
    VALIDATION_REPORT,
    /\.rhead,\s*\.rrow,\s*\.sess-head,\s*\.sess-row\s*\{[^}]*gap:\s*8px;[^}]*padding:\s*8px 0;[^}]*border-bottom:\s*1px solid var\(--pg-divider\);[^}]*align-items:\s*center;[^}]*overflow-wrap:\s*anywhere;/,
    ".sess-row must share the gap/padding/divider/alignment rule (review !26)",
  );
});

test("a tile with no known duration draws no fall marker at t=0 (review !26)", () => {
  // run.dur_s and occurrence.dur_s are both nullable; defaulting to 0 placed
  // the dashed fall marker at t=0 on top of the rise.
  const body = block(TRACES, "private _tile(");
  assert.match(
    body,
    /const durS = run\.dur_s \?\? occurrence\?\.dur_s \?\? null;/,
    "the tile must resolve the duration as nullable (review !26)",
  );
  assert.match(
    body,
    /\.fallMs=\$\{durS === null \? null : durS \* 1000\}/,
    "a null duration must pass a null fallMs (review !26)",
  );
  assert.ok(
    !/dur_s \?\? 0/.test(body),
    "the duration must never default to 0 (review !26)",
  );
});

test("a failed more/refresh load retries that kind, never the first page (review !26)", () => {
  // The retry after a failed "more"/"refresh" called _onLoad, which always ran
  // _load("first") and discarded every loaded page.
  const load = block(TRACES, "private async _load(");
  assert.match(
    load,
    /failedKind: kind,/,
    "the catch must remember the failed load kind (review !26)",
  );
  const retry = block(TRACES, "private _onRetry(");
  assert.match(
    retry,
    /_load\(this\._state\.failedKind \?\? "first"\)/,
    "the retry must re-run the failed kind (review !26)",
  );
  const retryButtons = TRACES.match(/@click=\$\{this\._onRetry\}/g) ?? [];
  assert.equal(
    retryButtons.length,
    2,
    "both error states must retry through _onRetry (populated and no-runs)",
  );
});

test("tab keyboard focus waits for the render that applies the new active (review !26)", () => {
  // this.updateComplete only tracks this element's own updates: the parent
  // passes the new active back in a later async re-render, so _focusActive()
  // queried the stale shadow DOM and focused the previously selected button
  // (which then carried tabindex="-1"), breaking roving tabindex.
  const keydown = block(TABS, "private _onKeydown");
  assert.ok(
    !/updateComplete/.test(keydown),
    "the keydown handler must not focus on this element's own updateComplete (review !26)",
  );
  assert.match(
    keydown,
    /_focusActiveOnUpdate = true;/,
    "keyboard navigation must arm the deferred focus (review !26)",
  );
  const updated = block(TABS, "protected updated(");
  assert.match(
    updated,
    /changed\.has\("active"\)[\s\S]*?_focusActive\(\)/,
    "updated() must focus once the new active has rendered (review !26)",
  );
});

test("an ambiguous/nonexistent local time marks only the typed window edge (review !26)", () => {
  // The heuristic checked only draft.start.typed: a typed valid start with a
  // typed bad end flagged the start, and a dragged start with a typed bad end
  // flagged both. Exactly one typed edge marks that edge alone.
  const body = block(WINDOW_SELECT, "private get _invalidEdges()");
  assert.match(
    body,
    /const endTyped = \(this\.draft\?\.end\.typed \?\? null\) !== null;/,
    "the end edge's typed state must be checked too (review !26)",
  );
  assert.match(
    body,
    /if \(startTyped !== endTyped\) \{[\s\S]*?return \{ start: startTyped, end: endTyped \};/,
    "exactly one typed edge marks that edge alone (review !26)",
  );
});

test("the compare chart draws A solid and B dashed 8 4 with a unique band pattern id", () => {
  // UI-SPEC S5: A is a solid 2 px accent line, B an 8 4 dashed text line; the B
  // band is a hatched pattern whose id is unique per chart (a fixed id would
  // collide across two mounts).
  assert.match(
    COMPARE,
    /\.line-b\s*\{[^}]*stroke-dasharray:\s*8 4;/,
    "the B median line must be dashed 8 4",
  );
  assert.match(
    COMPARE,
    /\.band-b\s*\{[^}]*stroke-dasharray:\s*4 4;/,
    "the B band outline must be dashed 4 4",
  );
  assert.match(
    COMPARE,
    /pg-band-\$\{\(PgCompare\._bandSeq \+= 1\)\}/,
    "the band pattern id must be unique per chart",
  );
});

test("the window-select layer sets touch-action by mode and only between gestures", () => {
  // Disarmed touch is pan-y pinch-zoom; the armed rule is none (UI-SPEC S10,
  // Pitfall 6).
  assert.match(
    WINDOW_SELECT,
    /\.draw-layer\s*\{[^}]*touch-action:\s*pan-y pinch-zoom;/,
    "the disarmed draw layer must scroll the page",
  );
  assert.match(
    WINDOW_SELECT,
    /\.draw-layer\[data-armed="true"\]\s*\{\s*touch-action:\s*none;/,
    "the armed draw layer must own the gesture",
  );
});

test("the window-select takes a pointer capture and restores the draft on pointercancel", () => {
  assert.match(
    WINDOW_SELECT,
    /setPointerCapture\(/,
    "pointerdown must capture the pointer",
  );
  assert.match(
    WINDOW_SELECT,
    /@pointercancel=\$\{this\._onDrawPointerCancel\}/,
    "a pointercancel listener must discard the in-progress drag",
  );
  // pointercancel restores the previous draft (cancelled=true) rather than
  // committing a new one.
  assert.match(
    WINDOW_SELECT,
    /_onDrawPointerCancel = \(event: PointerEvent\): void => \{\s*this\._finishDrag\(event, true\);/,
    "pointercancel must finish the drag as cancelled",
  );
});

test("the window-select never calls the API module (SC3, T-11-26)", () => {
  assert.ok(
    !/from "\.\.\/lib\/api\.ts"/.test(WINDOW_SELECT),
    "a pointer handler must never reach the api module",
  );
  assert.ok(
    !/\bcallWS\b/.test(WINDOW_SELECT),
    "the gesture makes a draft only; nothing is sent to the server",
  );
});

test("the window-select gates the toggle, layer and handles on drawEnabled", () => {
  assert.match(
    WINDOW_SELECT,
    /win\.zoom_hint/,
    "the 24 h / 7 d branch must hold win.zoom_hint",
  );
  assert.match(
    WINDOW_SELECT,
    /_drawEnabled/,
    "the draw branch must be behind drawEnabled(range_s)",
  );
  // The overlay (draw layer + handles) only renders when the range draws.
  assert.match(WINDOW_SELECT, /\.draw-layer/, "the draw layer exists in the draw branch");
  assert.match(WINDOW_SELECT, /\.handle\.start/, "the start handle exists");
  assert.match(WINDOW_SELECT, /\.handle\.end/, "the end handle exists");
});

test("the window-select handle boxes are 44 px wide", () => {
  assert.match(
    WINDOW_SELECT,
    /\.handle\s*\{[^}]*width:\s*44px;/,
    "a handle's hit box must be 44 px wide",
  );
});

test("the residual chart figure never sets overflow hidden (Pitfall 10)", () => {
  assert.match(RESIDUAL_CHART, /position:\s*relative;/, "the figure is the overlay's containing block");
  assert.ok(
    !/overflow:\s*hidden/.test(RESIDUAL_CHART),
    "an overflow hidden ancestor would clip the end handle's 44 px box",
  );
});

test("the window-select previews only from the Preview button (S10, D-01)", () => {
  // Exactly ONE pg-preview emit exists, inside _onPreview, wired to the button's
  // click; a pointer handler must never preview (each preview is an executor job).
  const emits = WINDOW_SELECT.match(/_emit\("pg-preview"/g) ?? [];
  assert.equal(emits.length, 1, "exactly one pg-preview emitter");
  assert.match(
    WINDOW_SELECT,
    /class="preview"[\s\S]*?@click=\$\{this\._onPreview\}/,
    "the Preview button's click calls _onPreview",
  );
  const body = block(WINDOW_SELECT, "private _onPreview = (): void => {");
  assert.match(body, /this\._emit\("pg-preview"/, "_onPreview is the only emitter");
  assert.match(
    WINDOW_SELECT,
    /aria-disabled=\$\{reason !== null \? "true" : "false"\}/,
    "the Preview button is aria-disabled with the reason",
  );
  assert.match(
    WINDOW_SELECT,
    /aria-describedby=\$\{reason !== null \? "pg-preview-reason" : nothing\}/,
    "the disabled reason is the button's aria-describedby",
  );
  assert.match(
    WINDOW_SELECT,
    /aria-invalid=\$\{invalid\.start \? "true" : nothing\}/,
    "a refused preview marks the offending input aria-invalid",
  );
});

test("the window-select handles drag their own edge by pointer, pen and touch (G-1)", () => {
  assert.match(WINDOW_SELECT, /_onHandlePointerDown/, "a handle captures a pointerdown");
  assert.match(WINDOW_SELECT, /_onHandlePointerMove/, "a handle moves under the pointer");
  assert.match(WINDOW_SELECT, /_onHandlePointerUp/, "a handle releases the pointer");
  assert.match(WINDOW_SELECT, /_onHandlePointerCancel/, "a pointercancel restores the draft");
  // Both handle buttons wire the down and move handlers in the overlay template.
  const downWired = WINDOW_SELECT.match(/_onHandlePointerDown\("(?:start|end)", e\)/g) ?? [];
  assert.ok(downWired.length >= 2, "both handles wire _onHandlePointerDown");
  const moveWired = WINDOW_SELECT.match(/@pointermove=\$\{this\._onHandlePointerMove\}/g) ?? [];
  assert.ok(moveWired.length >= 2, "both handles wire _onHandlePointerMove");
});

test("a window-select handle owns a touch drag (touch-action: none on the 44 px handle)", () => {
  assert.match(
    WINDOW_SELECT,
    /\.handle\s*\{[^}]*touch-action:\s*none;/,
    "the 44 px handle owns a touch drag started on it",
  );
  // The full-plot draw layer keeps its unarmed scroll behaviour (S10 mode table).
  assert.match(
    WINDOW_SELECT,
    /\.draw-layer\s*\{[^}]*touch-action:\s*pan-y pinch-zoom;/,
    "the disarmed draw layer still scrolls the page",
  );
  assert.match(
    WINDOW_SELECT,
    /\.draw-layer\[data-armed="true"\]\s*\{\s*touch-action:\s*none;/,
    "the armed draw layer still owns the gesture",
  );
});

test("a handle move makes a draft only and never reaches the API (SC3, T-11-26)", () => {
  const move = block(WINDOW_SELECT, "private _onHandlePointerMove");
  assert.match(move, /this\._emit\("pg-draft", next\)/, "a handle move emits pg-draft");
  assert.ok(
    !/pg-preview|pg-create|\bcallWS\b|\.\.\/lib\/api\.ts/.test(move),
    "a handle move never previews, creates or calls the API",
  );
  assert.ok(
    !/from "\.\.\/lib\/api\.ts"/.test(WINDOW_SELECT),
    "the component still imports no api module",
  );
  assert.ok(!/\bcallWS\b/.test(WINDOW_SELECT), "nothing is sent to the server");
});

test("the window-select resets the band to zero when the draft is null (G-2)", () => {
  const paint = block(WINDOW_SELECT, "private _paintBand");
  assert.match(paint, /bandGeometry\(this\.draft/, "the band is derived from bandGeometry");
  // A null draft must reset the rect and edges, not skip the paint.
  assert.ok(
    !/draft === null[\s\S]{0,120}?return;/.test(paint),
    "a null draft must reset the band, not skip the paint",
  );
  assert.match(paint, /g \? g\.x : 0/, "a null geometry writes x=0");
  assert.match(paint, /g \? g\.w : 0/, "a null geometry writes width=0");
});

test("the window-select keeps the keyboard slider path (a11y retention)", () => {
  assert.match(WINDOW_SELECT, /role="slider"/, "the handles stay sliders");
  assert.match(WINDOW_SELECT, /_onHandleKey/, "the keyboard handler is retained");
  assert.match(WINDOW_SELECT, /aria-valuemin=/, "the slider range is retained");
  assert.match(WINDOW_SELECT, /aria-valuetext=/, "the slider value text is retained");
});

test("the capture result creates only from its Create button (D-02)", () => {
  // The create emit is the Create button's click handler only; no pointer handler
  // and no draft edit ever sends a create.
  assert.match(
    CAPTURE_RESULT,
    /@click=\$\{\(\) => this\._emit\("pg-create"\)\}/,
    "the Create button's click emits pg-create",
  );
  const creates = CAPTURE_RESULT.match(/_emit\("pg-create"/g) ?? [];
  assert.equal(creates.length, 1, "exactly one pg-create emitter");
  assert.match(CAPTURE_RESULT, /result\.resnap/, "the S8 resnap text renders");
  assert.match(CAPTURE_RESULT, /result\.resnap_chip/, "the S8 resnap chip renders");
  assert.match(
    CAPTURE_RESULT,
    /id="pg-preview-heading"/,
    "the preview heading is the focus target",
  );
  assert.match(
    CAPTURE_RESULT,
    /_emit\("pg-open-review"\)/,
    "Open Review is emitted",
  );
  assert.match(CAPTURE_RESULT, /result\.create_none_hint/, "verdict none shows the hint");
});

test("the proposal card binds text only, emits its own actions and never calls the API (PROP-01, T-13-06)", () => {
  // The card renders only through Lit text bindings; the sinks scanner also
  // covers the file, but the plan pins it here beside the component it guards.
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      PROPOSAL_CARD,
    ),
    "pg-proposal-card must render through text bindings only",
  );
  // The card is presentational: the panel owns the request, so the component
  // never reaches the API module.
  assert.ok(
    !/\bcallWS\b/.test(PROPOSAL_CARD) &&
      !/\b(acceptProposal|discardProposal)\b/.test(PROPOSAL_CARD),
    "pg-proposal-card must never call the API itself",
  );
  // Both events cross the shadow boundary up to the panel.
  assert.match(
    PROPOSAL_CARD,
    /new CustomEvent\(name, \{ bubbles: true, composed: true \}\)/,
    "the card's events must bubble and compose",
  );
  assert.equal(
    (PROPOSAL_CARD.match(/_emit\("pg-proposal-accept"\)/g) ?? []).length,
    1,
    "exactly one pg-proposal-accept emitter",
  );
  assert.equal(
    (PROPOSAL_CARD.match(/_emit\("pg-proposal-discard"\)/g) ?? []).length,
    1,
    "exactly one pg-proposal-discard emitter",
  );
  // The detail renders the card only while a proposal is pending (no empty slot).
  assert.match(
    DEVICE_DETAIL,
    /this\.proposal\s*\?\s*html`<pg-proposal-card/,
    "pg-device-detail must render the card only while a proposal is pending",
  );
});

test("the emphasis chip only recolours its border and reasserts CanvasText (S16, UI-SPEC item 40)", () => {
  const emphasis = CHIP.match(/\.chip\.emphasis \{([^}]*)\}/)?.[1] ?? "";
  assert.match(emphasis, /border-color: var\(--pg-accent\);/);
  // The emphasis variant must not change the chip's box: no width/height/padding
  // or border-width change (the default border is already 1 px transparent).
  assert.ok(
    !/(width|height|padding|border-width|border-style)/.test(emphasis),
    "the emphasis variant must not change the chip's box (UI-SPEC S16)",
  );
  // The component's own trailing forced-colors block reasserts the CanvasText
  // border for the default, preview and emphasis chips (the tokens.ts rule loses
  // the cascade to the later .chip border declaration).
  assert.match(
    CHIP,
    /@media \(forced-colors: active\) \{\s*\.chip,\s*\.chip\.preview,\s*\.chip\.emphasis \{\s*border-color: CanvasText;/,
    "pg-chip must reassert the CanvasText chip border in forced-colors",
  );
});

test('pg-button focus="inset" targets the inner button\'s focus ring (S16, UI-SPEC item 30)', () => {
  assert.match(
    BUTTON,
    /:host\(\[focus="inset"\]\) \.btn:focus-visible \{\s*outline-offset: -4px;/,
    "the inset focus ring must move inside the inner button",
  );
  // `focus` is a plain reflected attribute on the focusMode property: a reactive
  // property literally named `focus` would shadow HTMLElement.focus().
  assert.match(
    BUTTON,
    /focusMode: \{ type: String, attribute: "focus", reflect: true \}/,
    "the focus attribute must reflect onto focusMode, never a `focus` property",
  );
});

test("the device row prepends the update chip only while update_available (S16)", () => {
  const body = block(DEVICE_ROW, "private _chips(");
  assert.match(
    body,
    /if \(this\.row\.update_available\) \{[\s\S]*?out\.unshift\(/,
    "the update chip must be unshifted to the front only while update_available",
  );
  assert.match(
    body,
    /t\(lang, "chip\.update_available"\)/,
    "the update chip label must be chip.update_available",
  );
});

test("pg-dismissed-list is the S21 disclosure: N=0 renders nothing, chevron swap, aria", () => {
  // Shown only when N >= 1: no "Dismissed (0)".
  assert.match(
    DISMISSED_LIST,
    /if \(all\.length === 0\) \{\s*return nothing;/,
    "pg-dismissed-list must render nothing for an empty list (S21)",
  );
  // The disclosure is a pg-button variant=text with aria-expanded and aria-controls.
  assert.match(
    DISMISSED_LIST,
    /variant="text"/,
    "the disclosure is a pg-button variant=text (S21)",
  );
  assert.match(DISMISSED_LIST, /aria-expanded=/, "the disclosure carries aria-expanded (S21)");
  assert.match(DISMISSED_LIST, /aria-controls=/, "the disclosure carries aria-controls (S21)");
  // The chevron swaps; no rotation, no animation.
  assert.match(
    DISMISSED_LIST,
    /\.icon=\$\{this\._expanded \? "chevron-up" : "chevron-down"\}/,
    "the disclosure swaps chevron-down/up (S21)",
  );
  assert.ok(
    !/\btransition\s*:/.test(DISMISSED_LIST) && !/@keyframes/.test(DISMISSED_LIST),
    "the disclosure must not rotate or animate the chevron (S21)",
  );
  // occ.global_note renders once.
  assert.equal(
    (DISMISSED_LIST.match(/t\(lang, "occ\.global_note"\)/g) ?? []).length,
    1,
    "occ.global_note must render exactly once (S21)",
  );
  assert.match(DISMISSED_LIST, /occ\.list_label/, "the list carries occ.list_label (S21)");
});

test("pg-dismissed-list dispatches pg-occurrence-restore and never resets on a re-read", () => {
  // Restore dispatches pg-occurrence-restore {id} (bubbles, composed), no confirm.
  assert.match(
    DISMISSED_LIST,
    /new CustomEvent\("pg-occurrence-restore", \{\s*detail: \{ id \},\s*bubbles: true,\s*composed: true,/,
    "Restore must dispatch pg-occurrence-restore {id} that bubbles and composes (S21)",
  );
  assert.match(
    DISMISSED_LIST,
    /variant="text"[\s\S]*?focus="inset"/,
    "the Restore button is variant=text with an inset focus ring (S21)",
  );
  assert.match(
    DISMISSED_LIST,
    /occ\.restore_pending/,
    "the pressed Restore shows occ.restore_pending (S21 loading)",
  );
  // Expanded + Show all reset only on a targetKey change, never on a dismissed change.
  assert.match(
    DISMISSED_LIST,
    /expansionReset\(prev, this\.targetKey\)[\s\S]*?this\._expanded = false;[\s\S]*?this\._showAll = false;/,
    "willUpdate resets expanded and Show all through expansionReset on targetKey (S21)",
  );
  assert.ok(
    !/changed\.has\("dismissed"\)/.test(DISMISSED_LIST),
    "the list must not reset its state on a dismissed change (S21)",
  );
  // T-13-40: text bindings only.
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      DISMISSED_LIST,
    ),
    "pg-dismissed-list must use Lit text bindings only (T-13-40)",
  );
});

test("pg-runs-table hosts the dismissed list after the runs block", () => {
  assert.match(
    RUNS_TABLE,
    /<pg-dismissed-list/,
    "pg-runs-table must render pg-dismissed-list (S21)",
  );
  const more = RUNS_TABLE.indexOf('class="more pg-label"');
  const list = RUNS_TABLE.indexOf("<pg-dismissed-list");
  assert.ok(
    more >= 0 && list > more,
    "the dismissed list must sit after the runs.more line (S21)",
  );
  assert.match(
    RUNS_TABLE,
    /\.pendingId=\$\{this\.pendingRestoreId\}/,
    "pg-runs-table forwards pendingRestoreId to the dismissed list (S21 loading)",
  );
});

test("the panel restores a dismissed run and moves focus per focusAfterRestore (S21)", () => {
  assert.match(
    PANEL_SRC,
    /pg-occurrence-restore/,
    "the panel handles pg-occurrence-restore (S21)",
  );
  assert.match(
    PANEL_SRC,
    /focusAfterRestore\(/,
    "the panel moves focus through focusAfterRestore (S21)",
  );
  assert.match(
    PANEL_SRC,
    /this\._onOccurrenceFailure\(rawCode\(err\)\)/,
    "a refused Restore reuses the occurrence failure path (banner.occ_stale on conflict)",
  );
});

test("pg-runs-table shows the below-minimum notice after the dismissed list (S22)", () => {
  // A neutral pg-notice, only while the read model sets below_min.
  assert.match(RUNS_TABLE, /pg-notice/, "pg-runs-table must render a pg-notice (S22)");
  assert.match(
    RUNS_TABLE,
    /\$\{this\.belowMin\s*\n\s*\?/,
    "the notice must render only while below_min is set (S22)",
  );
  // It sits after the dismissed list (the last element of Recent runs).
  const list = RUNS_TABLE.indexOf("<pg-dismissed-list");
  const notice = RUNS_TABLE.indexOf("<pg-notice");
  assert.ok(
    list >= 0 && notice > list,
    "the notice must be the last element of the Recent runs section (S22)",
  );
  // n and min come from the read model through the plural rule; the panel holds
  // no threshold.
  assert.match(
    RUNS_TABLE,
    /tn\(lang, "occ\.below_min"/,
    "the notice text comes from the read model via tn (S22)",
  );
  // The notice never disables a control.
  const block = RUNS_TABLE.slice(notice, RUNS_TABLE.indexOf("</pg-notice>"));
  assert.ok(!/disabled/.test(block), "the notice must never disable a control (S22)");
});

test("the below-minimum plural rule picks .one for 1 and .other for 7 (S22)", () => {
  assert.equal(
    tn("en", "occ.below_min", 1, { min: 8 }),
    "Too few runs remain after this dismissal: 1, fewer than the 8 needed for dependable results. Restore runs or wait for more.",
  );
  assert.equal(
    tn("en", "occ.below_min", 7, { min: 8 }),
    "Too few runs remain after this dismissal: 7, fewer than the 8 needed for dependable results. Restore runs or wait for more.",
  );
  // n = 0 (the last remaining run was dismissed) must read correctly, not
  // contradict itself (review round 4, #6): the same .other form serves 0.
  assert.equal(
    tn("en", "occ.below_min", 0, { min: 8 }),
    "Too few runs remain after this dismissal: 0, fewer than the 8 needed for dependable results. Restore runs or wait for more.",
  );
  assert.equal(
    tn("de", "occ.below_min", 1, { min: 8 }),
    "Zu wenige Läufe bleiben nach diesem Verwerfen: 1, weniger als die 8 für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.",
  );
  assert.equal(
    tn("de", "occ.below_min", 7, { min: 8 }),
    "Zu wenige Läufe bleiben nach diesem Verwerfen: 7, weniger als die 8 für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.",
  );
});

test("the traces card dismisses from a tile footer with plug_labelled and origin tile (S18)", () => {
  const tile = block(TRACES, "private _tile(");
  // The footer button sits inside the figure after the figcaption.
  const cap = tile.indexOf("<figcaption");
  const footer = tile.indexOf('class="footer"');
  assert.ok(
    cap >= 0 && footer > cap,
    "the footer must sit inside the figure after the figcaption (S18)",
  );
  assert.match(
    tile,
    /variant="text"[\s\S]*?focus="inset"/,
    "the footer is a variant=text button with an inset focus ring (S18)",
  );
  assert.match(tile, /occ\.dismiss/, "the footer label is occ.dismiss (S18)");
  assert.match(
    tile,
    /data-tile=\$\{run\.start_ms\}/,
    "the footer carries the tile's start (S18)",
  );
  // Tiles and the 8 placeholders are 222 px; the old 174 px is gone.
  assert.match(TRACES, /height: 222px/, "the placeholders are 222 px (S18)");
  assert.ok(!/height: 174px/.test(TRACES), "the old 174 px is gone (S18)");
  // Footers align at any caption length via margin-top: auto.
  assert.match(
    TRACES,
    /\.tile \.footer \{[\s\S]*?margin-top: auto;/,
    "the footer is pushed to the tile bottom via margin-top: auto (S18)",
  );
  // The dispatch matches the row contract, with origin "tile" and plug_labelled.
  const dispatch = block(TRACES, "private _dismiss(");
  assert.match(
    dispatch,
    /new CustomEvent\("pg-occurrence-dismiss", \{\s*detail: \{\s*start_ms: run\.start_ms,\s*plug_labelled: occurrence\?\.plug_labelled === true,\s*when_ms: run\.start_ms,\s*origin: "tile",/,
    "the tile dispatches pg-occurrence-dismiss with origin tile and plug_labelled (S18)",
  );
  assert.match(
    tile,
    /@click=\$\{\(\) => this\._dismiss\(run, occurrence\)\}/,
    "the footer click dispatches the tile's dismissal (S18)",
  );
  const plug = TRACES.match(/plug_labelled/g) ?? [];
  assert.ok(
    plug.length >= 2,
    "plug_labelled is on the Occurrence interface and the dispatch (>= 2) (S18)",
  );
  // T-13-30: text bindings only.
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      TRACES,
    ),
    "pg-traces must use Lit text bindings only (T-13-30)",
  );
});

test("a dismissed tile leaves in place and the counts follow the server's total (S18)", () => {
  // Only the loaded starts still in the current starts are drawn; the cache keeps
  // a dismissed run so Undo/Restore restores the tile without a fetch.
  assert.match(
    TRACES,
    /visibleLoadedStarts\(state\.starts, this\._starts\(\)\)/,
    "the tiles filter the loaded starts by the evidence's current starts (S18)",
  );
  assert.match(
    TRACES,
    /moreCount\(total, runs\.length\)/,
    "more counts the visible loaded runs against the server's reduced total (S18)",
  );
});

test("the overlay view has no per-run control and shows the dismiss hint (S18)", () => {
  const overlayStart = TRACES.indexOf('mode="overlay"');
  assert.ok(overlayStart >= 0, "the overlay chart exists (S18)");
  const overlay = TRACES.slice(
    overlayStart,
    TRACES.indexOf("</pg-trace-chart>", overlayStart),
  );
  assert.ok(
    !/data-tile/.test(overlay),
    "the overlay draws no per-run control (S18)",
  );
  assert.match(
    TRACES,
    /traces\.overlay_dismiss_hint/,
    "the overlay shows traces.overlay_dismiss_hint under the legend (S18)",
  );
});

test("the dismissed note is guarded by N >= 1 and the empty branch prefers all_dismissed (S18)", () => {
  assert.match(
    TRACES,
    /this\._dismissedCount\(\) > 0[\s\S]*?traces\.dismissed_note/,
    "the dismissed note renders only for N >= 1 (S18)",
  );
  assert.match(
    TRACES,
    /if \(dismissed > 0\) \{[\s\S]*?traces\.all_dismissed/,
    "an all-dismissed target shows traces.all_dismissed and the note (S18)",
  );
});

test("the panel picks the tile focus target from origin and nothing else (S18)", () => {
  const originUses = PANEL_SRC.match(/detail\.origin/g) ?? [];
  assert.equal(
    originUses.length,
    2,
    "origin is read only at the two dismissal call sites (S18)",
  );
  assert.match(
    PANEL_SRC,
    /private _focusOccurrenceAfterRemoval\([\s\S]*?origin === "tile"/,
    "the origin branch lives in the focus helper, so the request path is shared (S18)",
  );
  assert.match(PANEL_SRC, /focusTile\(/, "the panel focuses the next tile's button (S18)");
  assert.match(
    PANEL_SRC,
    /focusTracesHeading\(/,
    "the panel falls back to the traces heading (S18)",
  );
});

test("pg-evidence shows the recompute line between Recent runs and Rhythm (S22 item 3)", () => {
  assert.match(
    EVIDENCE,
    /evidence\.recomputing/,
    "the recompute line uses evidence.recomputing (S22)",
  );
  // Only while the payload carries the flag.
  assert.match(
    EVIDENCE,
    /data\.recomputing === true[\s\S]*?evidence\.recomputing/,
    "the line renders only while recomputing is true (S22)",
  );
  // It sits between the Recent runs section and Rhythm.
  const runs = EVIDENCE.indexOf("<pg-runs-table");
  const line = EVIDENCE.indexOf("evidence.recomputing");
  const rhythm = EVIDENCE.indexOf('t(lang, "rhythm.heading")');
  assert.ok(
    runs >= 0 && line > runs && line < rhythm,
    "the line sits between Recent runs and Rhythm (S22)",
  );
  // The inline button re-reads once through the existing check path.
  assert.match(
    EVIDENCE,
    /evidence\.recomputing[\s\S]*?@click=\$\{this\._onCheck\}/,
    "the line's button re-reads once (no polling) (S22)",
  );
  // The old sections stay visible and undimmed.
  assert.ok(!/opacity/.test(EVIDENCE), "the old sections are never dimmed (S22)");
});

test("the D-18a recompute copy is the revised wording (S22 item 3)", () => {
  assert.match(
    EN_TABLE,
    /already left out of the runs, counts and heatmap/,
    "the en copy states the read-time filter has already applied (D-18a)",
  );
  assert.match(
    EN_TABLE,
    /only after that refresh/,
    "the en copy states that some figures update after the refresh (D-18a)",
  );
});

test("the device Validation card shows the shared val.excluded line in both branches (S22 item 1)", () => {
  const card = block(DEVICE_DETAIL, "private _validationCard(");
  // The markup is de-duplicated into one helper called by both branches
  // (review round 2, #12).
  const calls = card.match(/_excludedLine\(/g) ?? [];
  assert.ok(
    calls.length >= 2,
    "both the unvalidated and the validated branch call the shared excluded helper (S22)",
  );
  const helper = block(DEVICE_DETAIL, "private _excludedLine(");
  assert.match(
    helper,
    /n >= 1[\s\S]*?val\.excluded/,
    "the helper renders only when n >= 1 (S22)",
  );
});

test("the Validation report shows val.excluded once for every state (S22 item 1)", () => {
  assert.match(
    VALIDATION_REPORT,
    /report\.excluded_total >= 1/,
    "the line renders only when excluded_total >= 1 (S22)",
  );
  // The line is outside _body's four returns, so none/refused/not_passed/passed
  // all carry it from the report's excluded_total.
  const body = block(VALIDATION_REPORT, "private _body(");
  assert.ok(
    !/val\.excluded/.test(body),
    "the excluded line must sit outside _body's returns (S22)",
  );
  const bodyEnd = VALIDATION_REPORT.indexOf("private _body(") + body.length;
  assert.ok(
    VALIDATION_REPORT.indexOf("val.excluded") > bodyEnd,
    "the excluded line follows the _body output (S22)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      VALIDATION_REPORT,
    ),
    "pg-validation-report must use Lit text bindings only (T-13-30)",
  );
});

test("the val.excluded plural rule picks .one for 1 and .other for 3 (S22 item 1)", () => {
  assert.equal(
    tn("en", "val.excluded", 1),
    "1 run excluded from learning. Validation figures are not affected.",
  );
  assert.equal(
    tn("en", "val.excluded", 3),
    "3 runs excluded from learning. Validation figures are not affected.",
  );
  assert.equal(
    tn("de", "val.excluded", 1),
    "1 Lauf vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.",
  );
  assert.equal(
    tn("de", "val.excluded", 3),
    "3 Läufe vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.",
  );
});

// ---------------------------------------------------------------------------
// MR !33 review round 2 (occurrence dismissal / proposal surface tech debt)
// ---------------------------------------------------------------------------

test("a toast action fires once and the focus pause is re-derived after the render (review round 2)", () => {
  // #15: the action hides the toast so the Undo button cannot fire twice.
  const action = block(TOAST, "private _onAction = (): void => {");
  assert.match(
    action,
    /this\._dismiss\(\)/,
    "the toast action must dismiss the toast (review round 2, #15)",
  );
  assert.match(
    action,
    /action\?\.onAction\(\)/,
    "the toast action must still invoke its handler (review round 2, #15)",
  );
  // #1: show() re-derives _focused from the shadow root AFTER Lit swaps the DOM.
  const body = block(TOAST, "show(text: string,");
  assert.match(
    body,
    /void this\.updateComplete\.then\(/,
    "show() must re-derive the focus pause after updateComplete (review round 2, #1)",
  );
  assert.match(
    body,
    /this\._focused = active !== null;/,
    "show() must reset _focused from the post-render activeElement (review round 2, #1)",
  );
});

test("the action toast keeps the Undo button on the inline end (review round 2, #8)", () => {
  assert.match(
    TOAST,
    /\.toast\.action \{[\s\S]*?justify-content: flex-end;/,
    "the action row aligns to the inline end (S19)",
  );
  assert.match(
    TOAST,
    /\.toast\.action pg-button \{[\s\S]*?flex: 0 0 auto;/,
    "the Undo button never shrinks (S19)",
  );
});

test("the Action header stays in the grid flow so the columns align (review round 2, #2)", () => {
  assert.ok(
    !/class="cell visually-hidden"/.test(RUNS_TABLE),
    "the Action header cell must not be position:absolute: it collapses the last column (#2)",
  );
  assert.match(
    RUNS_TABLE,
    /class="cell action-head"/,
    "the header cell keeps grid flow via .action-head (#2)",
  );
  assert.match(
    RUNS_TABLE,
    /runs\.col\.action/,
    "the header still names the column for AT (S17)",
  );
  assert.match(
    RUNS_TABLE,
    /\.action-spacer \{[\s\S]*?visibility: hidden;/,
    "the in-flow spacer is visibility:hidden (#2)",
  );
});

test("the runs table empty state and row data avoid a nested ternary and a literal null (review round 2, #10/#11)", () => {
  assert.match(
    RUNS_TABLE,
    /const emptyKey = dismissed > 0 \? "runs\.all_dismissed" : "runs\.none";/,
    "the empty-state key is computed first, with no nested ternary (#10)",
  );
  assert.match(
    RUNS_TABLE,
    /t\(lang, emptyKey\)/,
    "one conditional renders the empty-state key (#10)",
  );
  assert.match(
    RUNS_TABLE,
    /data-start=\$\{start \?\? nothing\}/,
    "a null start renders nothing, never the literal 'null' (#11)",
  );
  assert.match(
    RUNS_TABLE,
    /<span class="cell when" role="cell">\$\{when\}<\/span>/,
    "the When cell reuses the formatted local, not a second formatWhen (#11)",
  );
});

test("focusRestore falls back to the disclosure when the row is not rendered (review round 2, #4)", () => {
  const body = block(DISMISSED_LIST, "focusRestore(id: string): void {");
  assert.match(
    body,
    /if \(host === null\) \{[\s\S]*?this\.focusDisclosure\(\);/,
    "a missing row falls back to the disclosure, never losing focus (#4)",
  );
  assert.match(
    body,
    /host\.shadowRoot\?\.querySelector\("button"\)/,
    "an existing row still focuses its Restore button",
  );
});

test("the validation report styles the excluded line in --pg-text-2 (review round 2, #20)", () => {
  assert.match(
    VALIDATION_REPORT,
    /\.excluded \{\s*color: var\(--pg-text-2\);/,
    "the excluded paragraph uses --pg-text-2 (S22; review round 2, #20)",
  );
});

test("the traces card distinguishes all-loaded-dismissed from empty (review round 2, #18; round 3, #10)", () => {
  // Round 3, #10: with stored runs left and only the loaded tiles dismissed,
  // `all_dismissed` is factually wrong; that state gets the neutral
  // traces.no_loaded_runs copy instead.
  assert.match(
    TRACES,
    /if \(runs\.length === 0\) \{[\s\S]*?if \(dismissed > 0\) \{[\s\S]*?traces\.no_loaded_runs/,
    "only-loaded-tiles-dismissed shows traces.no_loaded_runs (#10)",
  );
  // all_dismissed is kept only for the truly-empty stored list (all.length === 0).
  assert.match(
    TRACES,
    /if \(all\.length === 0\) \{[\s\S]*?if \(dismissed > 0\) \{[\s\S]*?traces\.all_dismissed/,
    "traces.all_dismissed is kept only for all.length === 0 && dismissed > 0 (#10)",
  );
});

// ---------------------------------------------------------------------------
// MR !33 review round 3 (occurrence dismissal / proposal surface tech debt)
// ---------------------------------------------------------------------------

test("the dismissed-list spacing sits on an inner wrapper, not the host (round 3, #5)", () => {
  const host = DISMISSED_LIST.match(/:host \{([^}]*)\}/)?.[1] ?? "";
  assert.ok(
    !/margin-top/.test(host),
    "the host must not reserve a margin while render() returns nothing (#5)",
  );
  assert.match(
    DISMISSED_LIST,
    /\.stack \{[\s\S]*?margin-top: 8px;/,
    "the 8 px gap lives on the rendered .stack wrapper (#5)",
  );
  assert.match(
    DISMISSED_LIST,
    /if \(all\.length === 0\) \{\s*return nothing;/,
    "an empty list still renders nothing (#5)",
  );
});

test("focusRestore detects the collapsed case explicitly (round 3, #6)", () => {
  const body = block(DISMISSED_LIST, "focusRestore(id: string): void {");
  assert.match(
    body,
    /if \(!this\._expanded\) \{[\s\S]*?this\.focusDisclosure\(\);/,
    "a collapsed list (hidden rows still in the DOM) falls back to the disclosure (#6)",
  );
});

test("provenanceKey is guarded against a null owner (round 3, #7)", () => {
  assert.match(
    DISMISSED_LIST,
    /run\.owner \? provenanceKey\(run\.owner\) : "occ\.from_gone"/,
    "a null owner degrades to the owner-gone copy instead of throwing (#7)",
  );
});

test("a run with no start renders a disabled Dismiss button (round 3, #8)", () => {
  assert.match(
    RUNS_TABLE,
    /\.disabled=\$\{this\.offline \|\| pending \|\| start === null\}/,
    "a null start disables Dismiss so the click is not a silent no-op (#8)",
  );
});

test("show() guards its deferred timer against a stale toast (round 3, #9)", () => {
  const body = block(TOAST, "show(text: string,");
  assert.match(
    body,
    /const generation = \+\+this\._generation;/,
    "show() stamps a generation before the deferred callback (#9)",
  );
  assert.match(
    body,
    /if \(generation !== this\._generation\) \{\s*return;/,
    "the callback bails when a later show()/dismiss bumped the generation (#9)",
  );
  assert.match(TOAST, /private _generation = 0;/);
  const dismiss = block(TOAST, "private _dismiss(): void {");
  assert.match(
    dismiss,
    /this\._generation \+= 1;/,
    "_dismiss() invalidates an in-flight show() callback (#9)",
  );
});

test("the German reversible hint does not quote a non-existent menu entry (round 3, #11)", () => {
  assert.ok(
    !/Frühere Parameterversion wiederherstellen/.test(DE_TABLE),
    "the hint must not name a German options entry that does not exist (#11)",
  );
  assert.match(
    DE_TABLE,
    /Restore an earlier parameter version/,
    "the hint names the real (English-only) options entry (#11)",
  );
});

test("the proposal submit re-checks the selected device after the await (round 3, #12)", () => {
  const body = block(PANEL_SRC, "private async _submitProposal(");
  assert.match(
    body,
    /if \(this\._devSelected !== uuid\) \{\s*return;/,
    "a device switch mid-flight must not unlock/overwrite the new selection (#12)",
  );
});

test("the occurrence paths re-check the target after the await (round 3, #13)", () => {
  assert.match(
    PANEL_SRC,
    /private _sameOccurrenceTarget\(target: Target \| null\): boolean \{/,
    "the shared same-target guard exists (#13)",
  );
  for (const decl of [
    "private async _dismissOccurrence(",
    "private async _submitOccurrenceConfirm(",
    "private async _restoreOccurrence(",
    "private async _restoreFromList(",
  ]) {
    const body = block(PANEL_SRC, decl);
    assert.match(
      body,
      /if \(!this\._sameOccurrenceTarget\(target\)\) \{\s*return;/,
      `${decl} must re-check the target after the await (#13)`,
    );
  }
});

test("the chip never combines preview and emphasis (round 3, #17)", () => {
  assert.match(
    CHIP,
    /const preview = this\.preview && !this\.emphasis \? "preview" : "";/,
    "preview is emitted only when not emphasis (#17)",
  );
});

test("the proposal card's _cell drops the unused lang parameter (round 3, #15)", () => {
  assert.match(
    PROPOSAL_CARD,
    /private _cell\(term: string, value: string\) \{/,
    "_cell no longer takes an unused lang (#15)",
  );
  assert.ok(
    !/this\._cell\(lang,/.test(PROPOSAL_CARD),
    "_cell call sites no longer pass lang (#15)",
  );
});

// --- Phase 14: the merge preview and the merge outcome (S28, S30) -----------

test("the merge proposal card renders the S28 preview, notices and merge copy (MRG-04, D-11)", () => {
  assert.match(PROPOSAL_CARD, /t\(lang, "prop\.intro_merge"\)/, "the merge intro renders");
  assert.match(PROPOSAL_CARD, /t\(lang, "prop\.mrg\.heading"\)/, "the preview heading renders");
  // Rows 1-4 render in the order of the UI-SPEC table.
  const rows = ['"prop.ev.added"', '"prop.mrg.dup"', '"prop.mrg.kept"', '"prop.mrg.cutoff"']
    .map((key) => PROPOSAL_CARD.indexOf(key));
  assert.ok(rows.every((at) => at >= 0), "every preview row term renders");
  assert.deepEqual([...rows].sort((a, b) => a - b), rows, "rows render in order 1-4");
  // The merge basis note is chosen through proposalBasisKey (merge_holdout).
  assert.match(PROPOSAL_CARD, /proposalBasisKey\(this\.proposal\.basis\)/);
  assert.match(PROPOSAL_CARD, /t\(lang, "prop\.mrg\.checks"\)/, "the checks line renders");
  // Each conditional notice renders only when its own flag is true.
  assert.match(
    PROPOSAL_CARD,
    /proposal\.plug_link_at_risk === true[\s\S]*?prop\.mrg\.plug_notice/,
    "the plug notice is gated on plug_link_at_risk",
  );
  assert.match(
    PROPOSAL_CARD,
    /proposal\.multimodal === true[\s\S]*?prop\.mrg\.multimodal_notice/,
    "the multimodal notice is gated on multimodal",
  );
  // The merge hints replace the learning/capture hints for a merge.
  assert.match(PROPOSAL_CARD, /t\(lang, "prop\.mrg\.undo_hint"\)/);
  assert.match(PROPOSAL_CARD, /t\(lang, "prop\.mrg\.discard_hint"\)/);
});

test("the merge preview omits its whole group when no row has a datum (S28 empty)", () => {
  const body = block(PROPOSAL_CARD, "private _mergePreview(");
  assert.match(
    body,
    /if \(rows\.length === 0\) \{\s*return nothing;/,
    "no preview datum omits the whole group (heading, dl, checks)",
  );
});

test("a merge proposal's Based on drops the cutoff and runs-added rows (S28)", () => {
  const body = block(PROPOSAL_CARD, "private _evidenceGroup(");
  assert.match(
    body,
    /if \(!merge\) \{[\s\S]*?dev\.val\.cutoff/,
    "the trained-up-to row renders only for a non-merge source",
  );
  assert.ok(
    !/prop\.ev\.added/.test(body),
    "the runs-added row is replaced by the preview group, never in Based on",
  );
});

test("a merge proposal uses the merge toasts and reads the source before the request (S28)", () => {
  assert.match(PANEL_SRC, /"toast\.mrg_accepted"/, "the merge accept toast key is used");
  assert.match(PANEL_SRC, /"toast\.mrg_discarded"/, "the merge discard toast key is used");
  const body = block(PANEL_SRC, "private async _submitProposal(");
  const captureAt = body.indexOf("const source = proposal.source;");
  const awaitAt = body.indexOf("await acceptProposal");
  assert.ok(captureAt >= 0, "_submitProposal reads proposal.source into a local");
  assert.ok(
    awaitAt >= 0 && captureAt < awaitAt,
    "the source local is captured before the first await (L481@3fab1ca)",
  );
  assert.match(
    body,
    /this\._showProposalToast\(kind, detail\.device\.name, source\)/,
    "the captured local is passed to _showProposalToast",
  );
});

test("a returned candidate row shows chip.merge_returned after every existing chip (S30)", () => {
  const body = block(CANDIDATE_ROW, "private _chips(");
  assert.match(
    body,
    /row\.merge_outcome != null[\s\S]*?t\(lang, "chip\.merge_returned"\)/,
    "the chip renders when merge_outcome is present",
  );
  const plug = body.indexOf('"chip.plug_session"');
  const merge = body.indexOf('"chip.merge_returned"');
  assert.ok(plug >= 0 && merge > plug, "the chip is pushed after the existing chips");
});

test("the candidate detail shows the S30 outcome notice between chips and figures (D-02)", () => {
  const chipsAt = CANDIDATE_DETAIL.indexOf('class="chips"');
  const outcomeAt = CANDIDATE_DETAIL.indexOf("${this._outcome(lang)}");
  const figuresAt = CANDIDATE_DETAIL.indexOf('class="figures pg-body"');
  assert.ok(chipsAt >= 0 && outcomeAt > chipsAt, "the notice follows the chips");
  assert.ok(figuresAt > outcomeAt, "the notice precedes the key figures");
  const body = block(CANDIDATE_DETAIL, "private _outcome(");
  assert.match(body, /t\(lang, "mrg\.out\.title", \{ device: outcome\.target_name \}\)/);
  assert.match(body, /t\(lang, "mrg\.out\.title_noname"\)/);
  assert.match(body, /outcomeReasonKey\(outcome\.reason\)/, "the reason key maps the code");
  assert.match(
    body,
    /outcome\.reason === "gate_failed" \|\|\s*outcome\.reason === "ab_failed" \|\|\s*outcome\.reason === "retention_failed"/,
    "scores render only for the three scored codes",
  );
  assert.match(body, /t\(lang, "mrg\.out\.scores"/);
  assert.match(body, /formatDecimal\(lang, outcome\.current_S, 4\)/);
  assert.match(body, /formatDecimal\(lang, outcome\.new_S, 4\)/);
});

test("pg-notice renders its label then a slot for multi-line notices (S30)", () => {
  assert.match(
    NOTICE,
    /<span class="pg-body">\$\{this\.label\}<slot><\/slot><\/span>/,
    "pg-notice keeps the label default and slots light-DOM content",
  );
});

// --- Phase 14 (S25/S26): the dialog cancel hook and the device merge dialog ---

test("PgDialog's cancel variant comes from a hook that defaults to text (S25, S26)", () => {
  assert.match(
    DIALOG,
    /protected cancelVariant\(\): ButtonVariant \{\s*return "text";\s*\}/,
    "PgDialog must expose cancelVariant() defaulting to text (review L506@3fab1ca)",
  );
  assert.match(
    DIALOG,
    /variant=\$\{this\.cancelVariant\(\)\}/,
    "the footer cancel's variant must come from the hook (review L506@3fab1ca)",
  );
  assert.ok(
    !/variant="text"/.test(DIALOG),
    "the footer must not hard-code the text cancel variant (review L506@3fab1ca)",
  );
});

test("no shipped Phase 10-13 dialog overrides cancelVariant (S25, S26)", () => {
  const dialogPaths = [
    "pg-confirm-dialog.ts",
    "pg-rename-dialog.ts",
    "pg-dismiss-dialog.ts",
    "pg-capture-delete-dialog.ts",
    "pg-capture-reassign-dialog.ts",
    "pg-compare-dialog.ts",
    "pg-occurrence-dismiss-dialog.ts",
  ];
  for (const file of dialogPaths) {
    const src = readFileSync(
      new URL(`../src/components/${file}`, import.meta.url),
      "utf8",
    );
    assert.ok(
      !src.includes("cancelVariant"),
      `${file} must keep the base cancel variant (the hook default covers it)`,
    );
  }
});

test("the merge dialog's device mode uses the mrg.dev.* family and hides an empty submit (S25)", () => {
  // The rows are typed to the four fields both row kinds carry, so Review's
  // candidate rows and the device's merge_candidates both fit (review L502@3fab1ca).
  assert.match(
    MERGE,
    /export type MergeDialogRow = Pick<\s*CandidateRow,\s*"signature_id" \| "expect" \| "name" \| "share_train"\s*>/,
    "rows are typed to the four shared fields (review L502@3fab1ca)",
  );
  assert.match(MERGE, /declare rows: MergeDialogRow\[\];/, "rows is a MergeDialogRow list");
  assert.match(MERGE, /targetKind/, "the dialog declares a targetKind property");
  assert.match(MERGE, /replaceNote/, "the dialog declares a replaceNote flag");
  // The device-mode overrides carry the S25 strings.
  assert.match(MERGE, /"mrg\.dev\.cancel"/, "the device cancel label is mrg.dev.cancel (S25 step 6)");
  assert.match(MERGE, /"mrg\.dev\.cta"/, "the device submit label is mrg.dev.cta (S25 step 6)");
  assert.match(MERGE, /"mrg\.dev\.pending"/, "the device submit shows mrg.dev.pending in flight (S25)");
  assert.match(MERGE, /"mrg\.dev\.body"/, "the device body renders (S25 step 2)");
  assert.match(MERGE, /"mrg\.dev\.field"/, "the device field label renders (S25 step 4)");
  assert.match(MERGE, /t\(lang, "mrg\.dev\.none"\)/, "the device empty state renders mrg.dev.none (S25)");
  assert.match(MERGE, /t\(lang, "mrg\.dev\.replace_note"\)/, "the replace note renders (S25 step 3)");
  const variant = block(MERGE, "protected cancelVariant()");
  assert.match(
    variant,
    /return this\.targetKind === "device" \? "outlined" : "text";/,
    "the device cancel is outlined, the candidate cancel text (S25 step 6)",
  );
  // The empty list hides the submit and focuses the cancel.
  assert.match(MERGE, /private _focusCancel\(\)/, "the dialog can focus its cancel");
  const open = block(MERGE, "open(): void");
  assert.match(open, /_focusCancel|_focusFirst/, "open() routes focus by the list emptiness (S25)");
  assert.match(open, /this\._ticked = new Set\(\)/, "open() resets the ticks");
  // _meta still reads share_train for both row kinds.
  const meta = block(MERGE, "private _meta(");
  assert.match(meta, /row\.share_train/, "_meta reads share_train for both row kinds (review L502@3fab1ca)");
  // No unsafe sink in the re-targeted dialog (T-14-19).
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(MERGE),
    "pg-merge-dialog must use Lit text bindings only (T-14-19)",
  );
});

// --- Phase 14 (S25, S27): the device entry, the pending card and the row chip --

test("pg-merge-pending-card is the S27 card with a Check again re-read (S27, D-01)", () => {
  assert.match(
    MERGE_PENDING_CARD,
    /t\(lang, "mrg\.pend\.heading"\)/,
    "the card heading is mrg.pend.heading (S27)",
  );
  assert.match(MERGE_PENDING_CARD, /t\(lang, "mrg\.pend\.body"\)/, "the body renders (S27)");
  assert.match(MERGE_PENDING_CARD, /mrg\.pend\.list_label/, "the name list is labelled (S27)");
  assert.match(
    MERGE_PENDING_CARD,
    /t\(lang, "mrg\.pend\.outcome_hint"\)/,
    "the outcome hint renders (S27)",
  );
  assert.match(
    MERGE_PENDING_CARD,
    /t\(lang, "evidence\.pending_action"\)/,
    "Check again is the evidence.pending_action text button (S27)",
  );
  assert.match(
    MERGE_PENDING_CARD,
    /new CustomEvent\("pg-check", \{ bubbles: true, composed: true \}\)/,
    "Check again emits the existing re-read event and never moves focus (S27)",
  );
  // An empty names list omits the <ul> and the card keeps its body.
  assert.match(MERGE_PENDING_CARD, /names\.length > 0/, "an empty names list omits the ul (S27)");
  // A missing name prints candidate.unnamed.
  assert.match(
    MERGE_PENDING_CARD,
    /t\(lang, "candidate\.unnamed"\)/,
    "a missing name prints candidate.unnamed (S27 partial)",
  );
  // No spinner and no placeholder: the card is a state, not a loader.
  assert.ok(
    !/@keyframes|\banimation\s*:|\.skeleton|\.spinner\b/.test(MERGE_PENDING_CARD),
    "the pending card has no placeholder of its own (S27 loading)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      MERGE_PENDING_CARD,
    ),
    "the card must use Lit text bindings only (T-14-19)",
  );
});

test("the device detail adds the Add a candidate… control after Compare (S25, D-09a)", () => {
  assert.match(DEVICE_DETAIL, /t\(lang, "mrg\.dev\.open"\)/, "the control label renders (S25)");
  assert.match(
    DEVICE_DETAIL,
    /new CustomEvent\("pg-merge-open", \{ bubbles: true, composed: true \}\)/,
    "the control fires pg-merge-open for the panel (S25)",
  );
  // Omitted on a program device (D-10): the control is gated on the device kind.
  assert.match(
    DEVICE_DETAIL,
    /this\.device\.kind === "program"[\s\S]*?t\(lang, "mrg\.dev\.open"\)/,
    "the control is omitted on a program device (D-10)",
  );
  // Compare must precede the new control.
  const compareAt = DEVICE_DETAIL.indexOf('t(lang, "action.compare")');
  const mergeAt = DEVICE_DETAIL.indexOf('t(lang, "mrg.dev.open")');
  assert.ok(compareAt >= 0 && mergeAt > compareAt, "Add a candidate… follows Compare (S25)");
});

test("the device detail renders the pending card in the proposal slot before Validation (S27)", () => {
  assert.match(DEVICE_DETAIL, /pg-merge-pending-card/, "the detail renders the pending card (S27)");
  assert.match(DEVICE_DETAIL, /pendingMerge/, "the pending card reads the pending-merge marker");
  const cardAt = DEVICE_DETAIL.indexOf("pg-merge-pending-card");
  const valAt = DEVICE_DETAIL.indexOf("this._validationCard(lang)");
  assert.ok(
    cardAt >= 0 && valAt > cardAt,
    "the pending card sits in the proposal slot, before Validation (S27)",
  );
});

test("the device row shows chip.merge_pending second, never with chip.update_available (S27)", () => {
  const body = block(DEVICE_ROW, "private _chips(");
  assert.match(
    body,
    /if \(this\.row\.merge_pending && !this\.row\.update_available\)/,
    "the merge chip is suppressed while an update is available (review L178@3fab1ca)",
  );
  assert.match(body, /t\(lang, "chip\.merge_pending"\)/, "the chip label is chip.merge_pending");
  // The update chip keeps its unshift so it stays first; the merge chip is added
  // before the validation chip so it lands right after the update chip.
  assert.match(body, /out\.unshift\(/, "the update chip keeps its unshift");
});

test("the panel opens the device merge dialog and calls startMerge with the guard tokens (S25)", () => {
  assert.match(PANEL_SRC, /_onMergeDeviceOpen/, "the device merge open handler exists (S25)");
  assert.match(PANEL_SRC, /@pg-merge-open=\$\{this\._onMergeDeviceOpen\}/, "the panel binds pg-merge-open");
  assert.match(PANEL_SRC, /startMerge\(this\.hass/, "the submit calls startMerge (MRG-04, D-09)");
  assert.match(PANEL_SRC, /"toast\.mrg_started"/, "success shows toast.mrg_started (S25)");
  assert.match(PANEL_SRC, /"banner\.mrg_start_stale"/, "a conflict shows banner.mrg_start_stale (S25)");
  // The device dialog is opened in device mode with the replace flag.
  assert.match(
    PANEL_SRC,
    /targetKind=\$\{"device"\}/,
    "the device merge dialog is opened in device mode (S25)",
  );
});

// --- Phase 14 (S26, S27): the Review device picker, the button and the note --

test("pg-merge-device-dialog is the S26 single-select device picker (S26, D-09b)", () => {
  assert.match(MERGE_DEVICE_DIALOG, /extends PgDialog/, "the picker extends PgDialog");
  assert.match(MERGE_DEVICE_DIALOG, /t\(lang, "mrg\.cand\.body"\)/, "the body renders (S26 step 2)");
  assert.match(
    MERGE_DEVICE_DIALOG,
    /t\(lang, "mrg\.cand\.field"\)/,
    "the field label renders (S26 step 3)",
  );
  assert.match(MERGE_DEVICE_DIALOG, /role="radiogroup"/, "the list is a radiogroup (S26 step 4)");
  assert.match(
    MERGE_DEVICE_DIALOG,
    /t\(lang, "mrg\.cand\.none_selected"\)/,
    "the none-selected helper renders (S26 step 6)",
  );
  assert.match(MERGE_DEVICE_DIALOG, /t\(lang, "mrg\.cand\.none"\)/, "the empty state renders (S26)");
  assert.match(
    MERGE_DEVICE_DIALOG,
    /t\(lang, "mrg\.dev\.replace_note"\)/,
    "the replace note renders (S26 step 5)",
  );
  assert.match(MERGE_DEVICE_DIALOG, /"mrg\.cand\.cancel"/, "the cancel label is mrg.cand.cancel");
  assert.match(MERGE_DEVICE_DIALOG, /"mrg\.cand\.cta"/, "the submit label is mrg.cand.cta");
  assert.match(MERGE_DEVICE_DIALOG, /"mrg\.cand\.pending"/, "the pending label renders (S26)");
  assert.match(
    MERGE_DEVICE_DIALOG,
    /protected cancelVariant\(\): ButtonVariant \{\s*return "outlined";\s*\}/,
    "the picker's cancel is outlined (S26 step 7)",
  );
  // Nothing is preselected and the empty state focuses the cancel.
  const open = block(MERGE_DEVICE_DIALOG, "open(): void");
  assert.match(open, /this\._pick = null/, "open() clears the pick (nothing preselected)");
  assert.match(open, /_focusCancel/, "the empty state focuses the cancel");
  // The row meta carries the validation words and the merge-pending suffix.
  const meta = block(MERGE_DEVICE_DIALOG, "private _meta(");
  assert.match(meta, /dev\.chip\.unvalidated/, "the meta names the unvalidated state");
  assert.match(meta, /dev\.chip\.validated_session/, "the meta names the plug-session state");
  assert.match(meta, /dev\.chip\.validated_class/, "the meta names the class state");
  assert.match(meta, /chip\.merge_pending/, "the meta appends the merge-pending chip");
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      MERGE_DEVICE_DIALOG,
    ),
    "the picker must use Lit text bindings only (T-14-19)",
  );
});

test("the candidate detail offers Merge into device… after Merge candidates… (S26)", () => {
  assert.match(
    CANDIDATE_DETAIL,
    /t\(lang, "action\.merge_device"\)/,
    "the device-merge button renders (S26)",
  );
  assert.match(CANDIDATE_DETAIL, /mergeTargets/, "the button reads merge_targets");
  const mergeAt = CANDIDATE_DETAIL.indexOf('t(lang, "action.merge")');
  const deviceAt = CANDIDATE_DETAIL.indexOf('t(lang, "action.merge_device")');
  assert.ok(
    mergeAt >= 0 && deviceAt > mergeAt,
    "the device button follows Merge candidates… (S26)",
  );
  // Gated on a switched candidate with a non-empty target list (D-10).
  assert.match(
    CANDIDATE_DETAIL,
    /this\.row\.kind === "switched"[\s\S]*?mergeTargets[\s\S]*?action\.merge_device/,
    "the device button is gated on a switched candidate with targets",
  );
});

test("the candidate list shows the hidden-by-merge note below the last row (S27)", () => {
  assert.match(CANDIDATE_LIST, /mrg\.review_note/, "the note base key renders (S27)");
  assert.match(
    CANDIDATE_LIST,
    /tn\(lang, "mrg\.review_note"/,
    "the note is plural-aware (.one/.other)",
  );
  assert.match(CANDIDATE_LIST, /mergeHidden/, "the note is gated on merge_hidden_n");
  const ulClose = CANDIDATE_LIST.indexOf("</ul>");
  const noteAt = CANDIDATE_LIST.indexOf("mrg.review_note");
  assert.ok(ulClose >= 0 && noteAt > ulClose, "the note sits below the last candidate row");
});

// --- Phase 14 (S29): the Last merge card, the undo dialog and the panel write ---

test("pg-button renders an optional accessible description inside its own shadow root (item 52)", () => {
  assert.match(BUTTON, /description: \{ type: String \}/, "pg-button declares a description property");
  assert.match(BUTTON, /declare description: string;/, "description is typed as a string");
  // An empty description is absent: no element, no attribute.
  assert.match(
    BUTTON,
    /private _hasDescription\(\): boolean \{\s*return this\.description !== undefined && this\.description !== "";\s*\}/,
    "an unset or empty description is treated as absent",
  );
  // The IDREF and its target share one id inside the one shadow root (review L532@3fab1ca).
  assert.match(BUTTON, /const descId = "pg-button-description"/, "the description id is a constant");
  assert.match(
    BUTTON,
    /aria-describedby=\$\{this\._hasDescription\(\) \? descId : nothing\}/,
    "the inner button points aria-describedby at descId only when a description is set",
  );
  assert.match(
    BUTTON,
    /<p class="description pg-label" id=\$\{descId\}>/,
    "the visible Label line carries the same id the button references",
  );
  // Neither the attribute nor the line is rendered without a description.
  assert.ok(
    !/aria-describedby="pg-button-description"/.test(BUTTON),
    "the reference must never be a bare string (it is gated on _hasDescription)",
  );
  assert.match(
    BUTTON,
    /this\._hasDescription\(\)\s*\n?\s*\? html`<p class="description pg-label" id=\$\{descId\}>/,
    "the description line renders only with a description",
  );
});

test("pg-merge-undo-dialog is the S29 confirm with the safe Keep merge cancel (S29, D-16)", () => {
  assert.match(MERGE_UNDO_DIALOG, /extends PgDialog/, "the undo dialog extends PgDialog");
  assert.match(
    MERGE_UNDO_DIALOG,
    /t\(lang, "mrg\.undo\.dialog_body"\)/,
    "the body renders mrg.undo.dialog_body (S29)",
  );
  assert.match(
    MERGE_UNDO_DIALOG,
    /protected cancelVariant\(\): ButtonVariant \{\s*return "outlined";\s*\}/,
    "the cancel is outlined (S29 footer)",
  );
  assert.match(
    MERGE_UNDO_DIALOG,
    /protected cancelLabelKey\(\): StringKey \{\s*return "mrg\.undo\.cancel";\s*\}/,
    "the cancel is Keep merge / mrg.undo.cancel (S29 footer)",
  );
  assert.match(
    MERGE_UNDO_DIALOG,
    /t\(this\.lang, this\.pending \? "mrg\.undo\.pending" : "mrg\.undo\.cta"\)/,
    "the submit reads mrg.undo.cta, mrg.undo.pending in flight (S29 footer)",
  );
  assert.match(MERGE_UNDO_DIALOG, /_focusInitial/, "open() takes the initial focus");
  assert.match(
    MERGE_UNDO_DIALOG,
    /querySelector\(\s*"\.footer pg-button",?\s*\)/,
    "the initial focus is the footer cancel (the safe default)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      MERGE_UNDO_DIALOG,
    ),
    "the undo dialog must use Lit text bindings only (T-14-21)",
  );
});

test("pg-merge-applied-card is the S29 Last merge card with the refused state (S29, D-15)", () => {
  assert.match(MERGE_APPLIED_CARD, /t\(lang, "mrg\.undo\.heading"\)/, "the heading is mrg.undo.heading (S29)");
  assert.match(MERGE_APPLIED_CARD, /"mrg\.undo\.body"/, "the body key renders (S29)");
  assert.match(MERGE_APPLIED_CARD, /"mrg\.undo\.body_nonames"/, "the no-names body renders (S29 empty)");
  assert.match(MERGE_APPLIED_CARD, /t\(lang, "mrg\.undo\.list_label"\)/, "the name list is labelled (S29)");
  assert.match(MERGE_APPLIED_CARD, /t\(lang, "mrg\.undo\.hint"\)/, "the hint renders (S29)");
  assert.match(MERGE_APPLIED_CARD, /t\(lang, "mrg\.undo\.open"\)/, "the Undo merge… button renders (S29)");
  assert.match(MERGE_APPLIED_CARD, /t\(lang, "candidate\.unnamed"\)/, "a missing name prints candidate.unnamed (S29 partial)");
  assert.match(MERGE_APPLIED_CARD, /formatWhen\(/, "the accepted date uses formatWhen (S29)");
  assert.match(MERGE_APPLIED_CARD, /"common\.na"/, "a missing date prints common.na (S29 partial)");
  // The blocked state names the D-15 refusal as the button's visible description.
  assert.match(MERGE_APPLIED_CARD, /blocked_newer/, "the blocked state is named (D-15)");
  assert.match(
    MERGE_APPLIED_CARD,
    /\.description=\$\{[^}]*"mrg\.undo\.blocked"/,
    "the blocked state sets the D-15 refusal as the button description (item 52)",
  );
  // An empty names list omits the <ul> and uses body_nonames.
  assert.match(MERGE_APPLIED_CARD, /names\.length > 0/, "an empty names list omits the ul (S29 empty)");
  // The card emits its open event for the panel, guarded to the undoable state.
  assert.match(
    MERGE_APPLIED_CARD,
    /new CustomEvent\("pg-merge-undo-open", \{ bubbles: true, composed: true \}\)/,
    "the card emits pg-merge-undo-open (S29)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      MERGE_APPLIED_CARD,
    ),
    "the card must use Lit text bindings only (T-14-21)",
  );
});

test("the panel undoes a merge through undoMerge and reports refusals (S29, MRG-07)", () => {
  assert.match(PANEL_SRC, /_onMergeUndoOpen/, "the undo open handler exists (S29)");
  assert.match(
    PANEL_SRC,
    /@pg-merge-undo-open=\$\{this\._onMergeUndoOpen\}/,
    "the panel binds pg-merge-undo-open",
  );
  assert.match(PANEL_SRC, /undoMerge\(this\.hass/, "confirm calls undoMerge (MRG-07, D-15)");
  assert.match(PANEL_SRC, /"toast\.mrg_undone"/, "success shows toast.mrg_undone (S29)");
  assert.match(PANEL_SRC, /"banner\.mrg_undo_stale"/, "conflict shows banner.mrg_undo_stale (S29)");
  assert.match(
    PANEL_SRC,
    /"banner\.mrg_undo_blocked"/,
    "merge_undo_blocked shows banner.mrg_undo_blocked (S29)",
  );
  assert.match(PANEL_SRC, /pg-merge-undo-dialog/, "the panel renders the undo dialog (S29)");
});

test("the device detail renders the Last merge card before Validation (S29)", () => {
  assert.match(DEVICE_DETAIL, /pg-merge-applied-card/, "the detail renders the applied card (S29)");
  assert.match(DEVICE_DETAIL, /mergeUndo/, "the card reads merge_undo (S29)");
  const cardAt = DEVICE_DETAIL.indexOf("pg-merge-applied-card");
  const valAt = DEVICE_DETAIL.indexOf("this._validationCard(lang)");
  assert.ok(cardAt >= 0 && valAt > cardAt, "the applied card sits before Validation (S29)");
});

test("pg-devices-tab forwards the merge-undo state to the detail (S29)", () => {
  assert.match(
    DEVICES_TAB,
    /\.mergeUndo=\$\{this\.detail\.merge_undo\}/,
    "the tab passes merge_undo through (S29)",
  );
});

