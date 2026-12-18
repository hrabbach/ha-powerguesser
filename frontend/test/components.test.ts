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
const VERSIONS_CARD = readFileSync(
  new URL("../src/components/pg-device-versions-card.ts", import.meta.url),
  "utf8",
);
const ROLLBACK_DIALOG = readFileSync(
  new URL("../src/components/pg-rollback-dialog.ts", import.meta.url),
  "utf8",
);
const PROGRESS = readFileSync(
  new URL("../src/components/pg-progress.ts", import.meta.url),
  "utf8",
);
const BACKFILL_CARD = readFileSync(
  new URL("../src/components/pg-backfill-card.ts", import.meta.url),
  "utf8",
);
const BACKFILL_DIALOG = readFileSync(
  new URL("../src/components/pg-backfill-dialog.ts", import.meta.url),
  "utf8",
);
const BACKFILL_REMOVE = readFileSync(
  new URL("../src/components/pg-backfill-remove-dialog.ts", import.meta.url),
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
const SHARE_PREVIEW = readFileSync(
  new URL("../src/components/pg-share-preview-card.ts", import.meta.url),
  "utf8",
);
const SHARE_CONSENT = readFileSync(
  new URL("../src/components/pg-share-consent-card.ts", import.meta.url),
  "utf8",
);
const SHARE_CATEGORIES_CARD = readFileSync(
  new URL("../src/components/pg-share-categories-card.ts", import.meta.url),
  "utf8",
);
const SHARE_TAB = readFileSync(
  new URL("../src/components/pg-share-tab.ts", import.meta.url),
  "utf8",
);
const SHARE_UPLOAD = readFileSync(
  new URL("../src/components/pg-share-upload-card.ts", import.meta.url),
  "utf8",
);
const SHARE_PRIVACY = readFileSync(
  new URL("../src/components/pg-share-privacy-card.ts", import.meta.url),
  "utf8",
);
const TRAINING_TAB = readFileSync(
  new URL("../src/components/pg-training-tab.ts", import.meta.url),
  "utf8",
);
const TRAINING_HISTORY = readFileSync(
  new URL("../src/components/pg-training-history.ts", import.meta.url),
  "utf8",
);
const TRAINING_CANCEL_DIALOG = readFileSync(
  new URL("../src/components/pg-training-cancel-dialog.ts", import.meta.url),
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

test("the report card composes its refused reason through the shared reportReasonText (D-24)", () => {
  assert.match(
    VALIDATION_REPORT,
    /import\s*\{[^}]*reportReasonText[^}]*\}\s*from\s*"\.\.\/lib\/devices-view\.ts"/,
    "the report card imports the shared reason helper from devices-view.ts",
  );
  assert.match(
    VALIDATION_REPORT,
    /reportReasonText\(lang, report\.reason, report\.thresholds\)/,
    "the refused body composes through the shared helper",
  );
  assert.ok(
    !/private _reason\b/.test(VALIDATION_REPORT),
    "the private _reason is gone: one wording for the card and the Devices report (D-24)",
  );
  assert.ok(
    !/report\.reason\.unknown/.test(VALIDATION_REPORT),
    "the reason-code table lives in devices-view.ts only (one wording, D-24)",
  );
});

test("the report card heading is a programmatic focus target (D-24; wired by 20-09)", () => {
  assert.match(
    VALIDATION_REPORT,
    /<h3 class="heading pg-heading" tabindex="-1">/,
    "the report heading takes focus",
  );
  assert.match(
    VALIDATION_REPORT,
    /focusHeading\(\): void \{\s*\(this\.renderRoot\.querySelector\("h3"\)/,
    "focusHeading focuses the h3",
  );
});

test("the validation strings and the reworded report.none are in both languages (D-27)", () => {
  const keys = [
    "training.validation.heading",
    "training.validation.lead",
    "training.validation.none",
    "training.validation.run",
    "training.validation.pending",
    "training.validation.open",
    "training.validation.chip.failed",
    "training.validation.failed",
    "training.validation.failed_nokeep",
    "training.validation.read_error",
    "training.toast.validation_done",
  ];
  for (const table of [EN_TABLE, DE_TABLE]) {
    for (const key of keys) {
      assert.match(
        table,
        new RegExp(`"${key.replace(/\./g, "\\.")}"`),
        `both tables carry ${key}`,
      );
    }
  }
  // The reworded Devices report line names the new Run validation control.
  assert.match(
    EN_TABLE,
    /No validation report yet\. Start one from the Training tab, or run the run_validation action in Home Assistant\./,
  );
  assert.match(
    DE_TABLE,
    /Noch kein Validierungsbericht\. Einen im Tab „Training“ starten oder die Aktion run_validation in Home Assistant ausführen\./,
  );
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

test("pg-button's visible .btn fills its host so the host hit geometry equals the button (Phase 20 UI-REVIEW #1)", () => {
  // BLOCKER: below 600 px container width the action row stretches the pg-button
  // *host* while the visible .btn stayed auto-width, leaving a phantom tap zone
  // that starts a data-sending run. The visible control must fill the host.
  assert.match(
    BUTTON,
    /\.btn\s*\{[^}]*width:\s*100%;/,
    "the .btn must fill its host (width: 100%; box-sizing: border-box)",
  );
  // The icon variant keeps its 44 px box: .btn.icon must win on specificity.
  assert.match(
    BUTTON,
    /\.btn\.icon\s*\{[^}]*width:\s*44px;/,
    "the icon variant keeps its explicit 44 px width",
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

test("the reversible hint names the panel's own roll back control, in both languages (D-14, 23-02)", () => {
  assert.ok(
    !/Restore an earlier parameter version|Geräteoptionen|device options/.test(
      `${DE_TABLE}\n${EN_TABLE}`,
    ),
    "no panel string sends a user to the options",
  );
  assert.match(
    DE_TABLE,
    /Wiederherstellen mit „Zurückrollen…“ bei den Parameterversionen des Geräts/,
    "the German hint names the panel's roll back control",
  );
  assert.match(
    EN_TABLE,
    /Restore it with \\u201cRoll back\\u2026\\u201d in the device's parameter versions/,
    "the English hint names the panel's roll back control",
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
  // The pick resets on every open: to the optional preselect (S62), else nothing,
  // and the empty state focuses the cancel.
  const open = block(MERGE_DEVICE_DIALOG, "open(): void");
  assert.match(
    open,
    /this\._pick =[\s\S]*?:\s*null;/,
    "open() resets the pick to the preselect, or nothing when none is passed (S62)",
  );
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

// --- Phase 15: history back-fill (BKF-01..05; D-08, D-10, D-11) -------------

test("pg-progress is a determinate progressbar over the chip track (D-08)", () => {
  assert.match(PROGRESS, /role="progressbar"/, "the bar is a progressbar (D-08)");
  assert.match(PROGRESS, /aria-valuemin="0"/, "valuemin is 0");
  assert.match(PROGRESS, /aria-valuemax=/, "valuemax is bound");
  assert.match(PROGRESS, /aria-valuenow=/, "valuenow is bound (omitted before the first day)");
  assert.match(PROGRESS, /aria-valuetext=/, "valuetext names the day");
  assert.match(PROGRESS, /var\(--pg-chip\)/, "the track background is --pg-chip");
  assert.match(
    PROGRESS,
    /var\(--pg-control-border\)/,
    "the track border is 1 px var(--pg-control-border)",
  );
  assert.match(PROGRESS, /var\(--pg-accent\)/, "the fill is var(--pg-accent)");
  assert.match(PROGRESS, /progressFraction|progressText/, "the bar reads the pure helpers");
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      PROGRESS,
    ),
    "pg-progress must use Lit text bindings only (T-15-16)",
  );
});

test("pg-backfill-card renders nothing in none and emits its own state events (D-11)", () => {
  assert.match(
    BACKFILL_CARD,
    /backfillCardState\(this\.block, this\.state\)/,
    "the card derives its state through the pure rule",
  );
  assert.match(
    BACKFILL_CARD,
    /if \(card === "none"\) \{\s*return nothing;/,
    "none renders nothing (no empty card slot)",
  );
  for (const ev of [
    "pg-backfill-cancel",
    "pg-backfill-review",
    "pg-backfill-retry",
    "pg-backfill-rerun",
    "pg-backfill-remove-open",
  ]) {
    assert.ok(BACKFILL_CARD.includes(ev), `the card emits ${ev}`);
  }
  assert.match(
    BACKFILL_CARD,
    /new CustomEvent\(name, \{ bubbles: true, composed: true \}\)/,
    "the card's events bubble and compose",
  );
  assert.match(BACKFILL_CARD, /if \(this\.offline\) \{\s*return;/, "nothing fires while offline");
  assert.match(BACKFILL_CARD, /t\(lang, "bkf\.chip\.stale"\)/, "the Stale chip renders");
  assert.match(BACKFILL_CARD, /t\(lang, "bkf\.chip\.unverified"\)/, "the Not verified chip renders");
  assert.match(BACKFILL_CARD, /bkf\.card\.entity_missing/, "the entity note renders");
  assert.match(
    BACKFILL_CARD,
    /\.disabled=\$\{this\.offline \|\| missing\}/,
    "both actions disable with entity_missing",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      BACKFILL_CARD,
    ),
    "pg-backfill-card must use Lit text bindings only (T-15-16)",
  );
});

test("pg-backfill-dialog extends PgDialog with the decided footer hooks (D-10)", () => {
  assert.match(BACKFILL_DIALOG, /extends PgDialog/, "the preview dialog extends PgDialog");
  assert.match(
    BACKFILL_DIALOG,
    /protected cancelVariant\(\): ButtonVariant \{\s*return "outlined";\s*\}/,
    "the cancel is outlined",
  );
  assert.match(
    BACKFILL_DIALOG,
    /protected cancelLabelKey\(\): StringKey \{\s*return "bkf\.dlg\.close";\s*\}/,
    "the cancel is Close / bkf.dlg.close",
  );
  assert.match(BACKFILL_DIALOG, /"bkf\.dlg\.write"/, "the submit is bkf.dlg.write");
  assert.match(BACKFILL_DIALOG, /"bkf\.dlg\.writing"/, "the submit shows bkf.dlg.writing in flight");
  assert.match(BACKFILL_DIALOG, /bkf\.dlg\.running_body/, "the running body renders");
  assert.match(
    BACKFILL_DIALOG,
    /writeDisabledReason\(preview, this\._ack\)/,
    "the submit follows writeDisabledReason",
  );
  assert.match(
    BACKFILL_DIALOG,
    /return \{ acknowledge: this\._ack \};/,
    "submitDetail carries the acknowledgement boolean",
  );
  assert.match(BACKFILL_DIALOG, /validationChip\(this\.device\)/, "the validation chip is the device's");
  assert.match(BACKFILL_DIALOG, /preview\.unvalidated/, "the estimate notice and ack are unvalidated-only");
  assert.match(BACKFILL_DIALOG, /preview\.plug_warning/, "the plug notice is gated on the warning");
  assert.match(BACKFILL_DIALOG, /bkf\.dlg\.gap_hours/, "a gap day reads {n} h skipped");
  assert.match(BACKFILL_DIALOG, /bkf\.dlg\.no_data/, "a day without any kept hour reads No data");
  assert.match(BACKFILL_DIALOG, /scope="col"/, "the per-day table headers carry scope");
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      BACKFILL_DIALOG,
    ),
    "pg-backfill-dialog must use Lit text bindings only (T-15-16)",
  );
});

test("pg-backfill-remove-dialog is the filled-danger confirm with the safe default (D-11)", () => {
  assert.match(BACKFILL_REMOVE, /extends PgDialog/, "the remove dialog extends PgDialog");
  assert.match(
    BACKFILL_REMOVE,
    /protected submitVariant\(\): ButtonVariant \{\s*return "filled-danger";\s*\}/,
    "the submit is filled-danger",
  );
  assert.match(
    BACKFILL_REMOVE,
    /protected cancelLabelKey\(\): StringKey \{\s*return "bkf\.rm\.cancel";\s*\}/,
    "the cancel is Keep history / bkf.rm.cancel",
  );
  assert.match(BACKFILL_REMOVE, /"bkf\.rm\.cta"/, "the submit is bkf.rm.cta");
  assert.match(BACKFILL_REMOVE, /"bkf\.rm\.pending"/, "the submit shows bkf.rm.pending in flight");
  assert.match(BACKFILL_REMOVE, /bkf\.rm\.body/, "the body renders");
  assert.match(BACKFILL_REMOVE, /_focusInitial/, "the dialog focuses its cancel on open");
  assert.match(
    BACKFILL_REMOVE,
    /querySelector\(\s*"\.footer pg-button",?\s*\)/,
    "the initial focus is the footer cancel (the safe default)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      BACKFILL_REMOVE,
    ),
    "pg-backfill-remove-dialog must use Lit text bindings only (T-15-16)",
  );
});

test("pg-device-detail offers Back-fill history… after Compare for every kind (D-07)", () => {
  assert.match(DEVICE_DETAIL, /data-action="backfill"/, "the back-fill button exists (D-07)");
  assert.match(DEVICE_DETAIL, /t\(lang, "bkf\.open"\)/, "the button label is bkf.open");
  assert.match(
    DEVICE_DETAIL,
    /new CustomEvent\("pg-backfill-open", \{ bubbles: true, composed: true \}\)/,
    "the button emits pg-backfill-open (D-07)",
  );
  assert.match(
    DEVICE_DETAIL,
    /\.disabled=\$\{this\.disabled \|\| this\.offline\}/,
    "disabled while the pane is disabled or offline (D-07)",
  );
  // Order: Compare, then Add a candidate…, then Back-fill history….
  const compareAt = DEVICE_DETAIL.indexOf('t(lang, "action.compare")');
  const mergeAt = DEVICE_DETAIL.indexOf('t(lang, "mrg.dev.open")');
  const backfillAt = DEVICE_DETAIL.indexOf('data-action="backfill"');
  assert.ok(
    compareAt >= 0 && mergeAt > compareAt && backfillAt > mergeAt,
    "the order is Compare, Add a candidate…, Back-fill history… (D-07)",
  );
  // The button is not behind the program-only merge gate (programs allowed too).
  const mergeClick = DEVICE_DETAIL.indexOf("@click=${() => this._emitMergeOpen()}");
  const between = DEVICE_DETAIL.slice(mergeClick, backfillAt);
  assert.ok(
    mergeClick >= 0 && !between.includes('kind === "program"'),
    "the back-fill button is not gated on a non-program kind (D-07)",
  );
  assert.match(DEVICE_DETAIL, /focusBackfillOpen/, "the open-button focus helper exists (D-07)");
  assert.match(DEVICE_DETAIL, /focusBackfillCard/, "the card focus helper exists (D-11)");
});

test("pg-device-detail renders the back-fill card between the merge cards and Validation (D-11)", () => {
  assert.match(
    DEVICE_DETAIL,
    /backfillCardState\(this\.backfill, this\.backfillState\)/,
    "the slot derives from the pure rule",
  );
  assert.match(DEVICE_DETAIL, /<pg-backfill-card/, "the detail renders the card");
  const mergeUndoAt = DEVICE_DETAIL.indexOf("pg-merge-applied-card");
  const cardAt = DEVICE_DETAIL.indexOf("<pg-backfill-card");
  const valAt = DEVICE_DETAIL.indexOf("this._validationCard(lang)");
  assert.ok(
    mergeUndoAt >= 0 && cardAt > mergeUndoAt && valAt > cardAt,
    "the card sits after the merge cards and before Validation (D-11)",
  );
  assert.match(DEVICE_DETAIL, /\.block=\$\{this\.backfill\}/, "the card reads the back-fill block");
  assert.match(DEVICE_DETAIL, /backfillPending/, "the detail declares a backfillPending property");
});

// Plan 15-05: the device detail is rendered only inside pg-devices-tab, so the
// tab must forward the back-fill properties or the card never renders (D-11).
test("pg-devices-tab forwards the back-fill state, block and pending to the detail (D-11)", () => {
  assert.match(
    DEVICES_TAB,
    /backfillState: \{ attribute: false \}/,
    "the tab declares backfillState",
  );
  assert.match(
    DEVICES_TAB,
    /backfillPending: \{ attribute: false \}/,
    "the tab declares backfillPending",
  );
  assert.match(
    DEVICES_TAB,
    /\.backfill=\$\{this\.detail\.backfill \?\? \{ record: null, running: false \}\}/,
    "the tab forwards the detail's back-fill block with the null fallback",
  );
  assert.match(
    DEVICES_TAB,
    /\.backfillState=\$\{this\.backfillState\}/,
    "the tab forwards the back-fill state",
  );
  assert.match(
    DEVICES_TAB,
    /\.backfillPending=\$\{this\.backfillPending\}/,
    "the tab forwards the pending flag",
  );
});


// Plan 16-05 (Phase 16, SHARE-04; D-01, D-09, D-15, D-16; UI-SPEC S35-S39): the
// File preview card. Source-text pins: the element cannot be imported under
// node --test (no DOM), the rendering is gated by 16-11's live-DOM matrix.
test("pg-share-preview-card derives every state through the pure rules (D-15)", () => {
  assert.match(SHARE_PREVIEW, /customElements\.get\("pg-share-preview-card"\)/, "guarded definition");
  assert.match(SHARE_PREVIEW, /shareViewState\(state\)/, "the view state comes from shareViewState");
  assert.match(SHARE_PREVIEW, /buildButton\(/, "the build button comes from buildButton");
  assert.match(SHARE_PREVIEW, /downloadReason\(/, "the Download reason comes from downloadReason");
  assert.match(
    SHARE_PREVIEW,
    /buildButton\("building", build !== null, this\._settled\(state\)\)/,
    "building keeps the fill of the settled state before the press (S35)",
  );
  assert.match(
    SHARE_PREVIEW,
    /if \(view === "empty"\) \{\s*return nothing;/,
    "an empty profile renders no preview card (S32)",
  );
  assert.match(
    SHARE_PREVIEW,
    /build !== null && !stale \? this\._shaBlock\(lang, state, build\) : nothing/,
    "the SHA group renders only with a build that is not stale (S38)",
  );
  assert.match(
    SHARE_PREVIEW,
    /build !== null && stale \? this\._staleNotice\(lang, state\) : nothing/,
    "the stale notice takes the SHA group's place (S38)",
  );
  assert.match(
    SHARE_PREVIEW,
    /aria-describedby=\$\{stale \? "stale-notice" : nothing\}/,
    "the table points at the stale notice while stale (S38)",
  );
  assert.match(SHARE_PREVIEW, /id="stale-notice"/, "the stale notice carries the id the table references");
  assert.match(
    SHARE_PREVIEW,
    /\.stale-fig \.cnt,\s*\.stale-fig \.size \{\s*color: var\(--pg-text-2\);/,
    "stale figures render in --pg-text-2",
  );
  assert.match(
    SHARE_PREVIEW,
    /const canDownload =\s*!this\.offline &&\s*!building &&\s*!this\.downloadPending &&\s*view === "ready";/,
    "Download is enabled only in ready, online, with no build and no download running",
  );
  assert.match(
    SHARE_PREVIEW,
    /t\(lang, this\.downloadPending \? "share\.dl\.pending" : "share\.dl\.cta"\)/,
    "the Download label reads Preparing download… while a download runs",
  );
  assert.match(SHARE_PREVIEW, /exportFileName\(build\.build_id\)/, "the download note names the file");
  assert.match(SHARE_PREVIEW, /role="status"/, "the status line is a status region");
  for (const ev of ["pg-share-build", "pg-share-download", "pg-share-copied"]) {
    assert.ok(SHARE_PREVIEW.includes(ev), `the card emits ${ev}`);
  }
  assert.match(
    SHARE_PREVIEW,
    /new CustomEvent\(name, \{ detail, bubbles: true, composed: true \}\)/,
    "the events bubble and compose",
  );
  assert.match(SHARE_PREVIEW, /focusBuild\(\): void/, "the root can focus the build button");
});

test("pg-share-preview-card table rows come from the manifest with na for a missing figure (S36)", () => {
  assert.match(SHARE_PREVIEW, /sections\.map\(/, "rows follow the manifest order the server sends");
  assert.match(
    SHARE_PREVIEW,
    /key === "share\.sec\.unknown"\s*\? t\(lang, key, \{ id: section\.id \}\)/,
    "an unknown section id prints share.sec.unknown with its id",
  );
  assert.match(SHARE_PREVIEW, /formatBytes\(lang, section\.bytes\)/, "sizes use formatBytes (common.na when missing)");
  for (const base of [
    "share.count.devices",
    "share.count.candidates",
    "share.count.runs",
    "share.count.results",
    "share.count.values",
  ]) {
    assert.ok(SHARE_PREVIEW.includes(`"${base}"`), `${base} plural family is used`);
  }
  assert.match(SHARE_PREVIEW, /new Intl\.NumberFormat\(lang\)\.format\(n\)/, "large counts use grouped digits");
  assert.match(SHARE_PREVIEW, /Number\.isFinite\(value\)/, "a missing figure is never counted as 0");
  for (const role of ["table", "row", "columnheader", "cell"]) {
    assert.ok(SHARE_PREVIEW.includes(`role="${role}"`), `explicit role ${role}`);
  }
  assert.match(SHARE_PREVIEW, /grid-template-columns: minmax\(0, 1fr\) auto auto;/, "three columns from CW 540");
  assert.match(SHARE_PREVIEW, /@container content \(max-width: 539px\)/, "below CW 540 each row is a block");
  assert.match(SHARE_PREVIEW, /min-width: 0;/, "the table keeps min-width 0");
  assert.match(SHARE_PREVIEW, /t\(lang, "share\.size_note"\)/, "the size note sits under the table");
});

test("pg-share-preview-card never softens the time-content notices (D-01, T-16-41)", () => {
  assert.match(
    SHARE_PREVIEW,
    /<pg-notice \.label=\$\{t\(lang, "share\.hour_notice"\)\}><\/pg-notice>/,
    "the hour notice is a plain pg-notice",
  );
  assert.match(
    SHARE_PREVIEW,
    /\$\{hasWindow\s*\? html`<pg-notice \.label=\$\{t\(lang, "share\.window_note"\)\}><\/pg-notice>`\s*: nothing\}/,
    "the window note renders only when the built manifest has the window section",
  );
  const notices = SHARE_PREVIEW.slice(
    SHARE_PREVIEW.indexOf('<div class="notices">'),
    SHARE_PREVIEW.indexOf("</div>`}", SHARE_PREVIEW.indexOf('<div class="notices">')),
  );
  assert.ok(notices.includes("share.hour_notice"), "the notices block was located");
  assert.ok(
    !/@click|<details|aria-expanded|@keydown|hidden|<pg-button/.test(notices),
    "the notices carry no dismiss, collapse or toggle control",
  );
});

test("pg-share-preview-card SHA is monospace, eight groups with no whitespace, copied through a Range (S37)", () => {
  assert.match(
    SHARE_PREVIEW,
    /font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;/,
    "the SHA uses the declared monospace stack",
  );
  assert.match(SHARE_PREVIEW, /font-size: 14px;\s*font-weight: 400;/, "Body size and weight, no new size");
  assert.match(SHARE_PREVIEW, /user-select: all;/, "one tap selects the whole value");
  assert.match(SHARE_PREVIEW, /font-variant-numeric: tabular-nums;/, "tabular figures");
  assert.match(
    SHARE_PREVIEW,
    /<dd class="sha">\$\{shaGroups\(build\.build_id\)\.map\(\(group\) => html`<span class="sha-group">\$\{group\}<\/span>`\)\}<\/dd>/,
    "the eight group spans sit directly in the value with no whitespace between them",
  );
  assert.match(
    SHARE_PREVIEW,
    /\.sha-group \{\s*display: inline-block;\s*margin-inline-end: 8px;/,
    "groups are inline blocks so the value wraps at group boundaries",
  );
  const copy = block(SHARE_PREVIEW, "private _copyBySelection()");
  assert.match(copy, /document\.createRange\(\)/, "the fallback builds a Range");
  assert.match(copy, /range\.selectNodeContents\(el\)/, "the Range covers the SHA element");
  assert.match(copy, /selection\.removeAllRanges\(\)/, "the old selection is cleared");
  assert.match(copy, /selection\.addRange\(range\)/, "the Range is applied");
  assert.match(copy, /document\.execCommand\("copy"\)/, "the legacy copy command runs after the selection");
  assert.ok(
    !SHARE_PREVIEW.includes("select" + "AllChildren"),
    "the select-all-children helper is not used (shadow-tree behaviour, review L398)",
  );
  const onCopy = block(SHARE_PREVIEW, "private _onCopy = async");
  assert.match(onCopy, /clipboard\.writeText\(sha\)/, "the raw 64 characters go to the clipboard");
  assert.match(onCopy, /if \(!ok\) \{\s*ok = this\._copyBySelection\(\);/, "the selection fallback follows a missing or rejected clipboard");
  assert.match(onCopy, /this\._emit\("pg-share-copied", \{ ok \}\)/, "the outcome is emitted for the toast");
});

test("pg-share-preview-card renders names and numbers as text bindings only (T-16-09, T-16-11)", () => {
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(SHARE_PREVIEW),
    "pg-share-preview-card must use Lit text bindings only",
  );
  assert.ok(
    !/(?<![-\w$.])(href|src|style)\s*=\s*("[^"]*\$\{|\$\{)/.test(SHARE_PREVIEW),
    "no data-driven href, src or style attribute binding",
  );
  assert.ok(
    !/\banonym/i.test(SHARE_PREVIEW),
    "the preview never calls the file anonymous",
  );
});

// Plan 16-05, Task 2: the consent card, the categories card, the page host and
// the four-tab strip sizing.
const NO_UNSAFE_SINK =
  /(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/;
const DATA_DRIVEN_ATTRIBUTE = /(?<![-\w$.])(href|src|style)\s*=\s*("[^"]*\$\{|\$\{)/;

/** The body of the CSS block opened by the first `{` after `marker`, by brace
 *  counting (so a nested at-rule reads whole). */
function cssBlock(source: string, marker: RegExp): string {
  const match = marker.exec(source);
  assert.ok(match !== null, `css block not found: ${marker}`);
  const open = source.indexOf("{", match.index);
  let depth = 0;
  for (let i = open; i < source.length; i += 1) {
    if (source[i] === "{") {
      depth += 1;
    } else if (source[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        return source.slice(open + 1, i).replace(/\s+/g, " ").trim();
      }
    }
  }
  assert.fail(`css block not closed: ${marker}`);
}

test("pg-share-consent-card is one native checkbox, off unless the server says on (SHARE-03, D-14)", () => {
  assert.match(SHARE_CONSENT, /customElements\.get\("pg-share-consent-card"\)/, "guarded definition");
  assert.match(SHARE_CONSENT, /type="checkbox"/, "a native checkbox");
  assert.equal((SHARE_CONSENT.match(/type="checkbox"/g) ?? []).length, 1, "exactly one checkbox");
  assert.match(SHARE_CONSENT, /\.checked=\$\{this\.window === true\}/, "unchecked unless the server value is true");
  assert.match(SHARE_CONSENT, /aria-describedby="consent-body"/, "the body describes the checkbox");
  assert.match(SHARE_CONSENT, /id="consent-body"/, "the described body exists");
  assert.match(SHARE_CONSENT, /t\(lang, "share\.consent\.label"\)/, "the one-line scope text is the label");
  assert.match(SHARE_CONSENT, /t\(lang, "share\.consent\.body"\)/, "the body is rendered");
  assert.match(SHARE_CONSENT, /t\(lang, "share\.consent\.heading"\)/, "the heading is rendered");
  assert.match(
    SHARE_CONSENT,
    /aria-disabled=\$\{this\._locked\(\) \? "true" : nothing\}/,
    "in flight and offline the box is aria-disabled, not disabled (it stays focusable)",
  );
  assert.ok(!/\?disabled=|\.disabled=/.test(SHARE_CONSENT), "the checkbox is never natively disabled");
  assert.match(
    SHARE_CONSENT,
    /this\.pending\s*\? html`<p class="saving pg-label">\$\{t\(lang, "share\.consent\.saving"\)\}<\/p>`/,
    "share.consent.saving shows only while a write runs",
  );
  assert.match(
    SHARE_CONSENT,
    /new CustomEvent\("pg-share-consent", \{\s*detail: \{ window: input\.checked \},\s*bubbles: true,\s*composed: true,/,
    "the toggle emits pg-share-consent with the new value",
  );
  assert.match(SHARE_CONSENT, /if \(this\._locked\(\)\) \{\s*event\.preventDefault\(\);/, "a locked row swallows the toggle");
  assert.match(
    block(SHARE_CONSENT, "protected updated()"),
    /input\.checked = this\.window === true;/,
    "the box shows the server value after every render (a refused write reverts)",
  );
  assert.ok(!/confirm/i.test(SHARE_CONSENT.replace(/\/\/.*$/gm, "")), "no confirm dialog (reversible, sends nothing)");
});

test("pg-share-consent-card row keeps the pg-merge-dialog geometry (S33)", () => {
  const row = cssBlock(SHARE_CONSENT, /\.row \{/);
  assert.match(row, /min-height: 44px;/, "the row is at least 44 px and grows");
  assert.match(row, /padding: 8px 12px;/, "the shipped row padding");
  assert.ok(!/(?<![-\w])height:/.test(row), "the row has no fixed height");
  const input = cssBlock(SHARE_CONSENT, /\.row input \{/);
  assert.match(input, /inline-size: 44px;/, "44 px hit area (inline)");
  assert.match(input, /block-size: 44px;/, "44 px hit area (block)");
  const mark = cssBlock(SHARE_CONSENT, /\.mark \{/);
  assert.match(mark, /inline-size: 18px;/, "18 px mark");
  assert.match(mark, /border-radius: 4px;/, "4 px radius");
  assert.match(SHARE_CONSENT, /overflow-wrap: anywhere;/, "the label wraps, never truncates");
  assert.ok(!NO_UNSAFE_SINK.test(SHARE_CONSENT), "text bindings only");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(SHARE_CONSENT), "no data-driven href, src or style");
});

test("pg-share-categories-card lists the server rows with a CATEGORIES-ordered select (D-12, S34)", () => {
  const C = SHARE_CATEGORIES_CARD;
  assert.match(C, /customElements\.get\("pg-share-categories-card"\)/, "guarded definition");
  assert.match(C, /import \{ SHARE_CATEGORIES, type ShareRow \} from "\.\.\/lib\/api\.ts";/, "the options come from SHARE_CATEGORIES");
  assert.match(
    C,
    /\$\{SHARE_CATEGORIES\.map\(\s*\(code\) => html`<option value=\$\{code\} \?selected=\$\{row\.category === code\}>\$\{t\(lang, `share\.category\.\$\{code\}` as StringKey\)\}<\/option>`/,
    "one option per SHARE_CATEGORIES code, in order, labelled share.category.<code>",
  );
  assert.match(
    C,
    /<option value=\$\{row\.category\} selected disabled>/,
    "an out-of-enum code adds one selected, disabled option",
  );
  assert.match(C, /"share\.category\.unrecognised", \{ code \}/, "the extra option reads share.category.unrecognised with the code");
  assert.match(C, /\$\{rows\.map\(\(row\) => this\._row\(lang, row\)\)\}/, "rows render in the order the server sends");
  assert.ok(!/\.sort\(|\.reverse\(/.test(C), "no client re-sort");
  assert.match(C, /if \(rows\.length === 0\) \{\s*return nothing;/, "no rows, no card");
  assert.match(C, /row\.category_source === "llm"\s*\? html`<pg-button/, "Confirm only on llm rows");
  assert.equal((C.match(/share\.cat\.confirm"/g) ?? []).length, 1, "one Confirm label site");
  assert.match(C, /t\(lang, this\.pending \? "share\.cat\.saving" : "share\.cat\.confirm"\)/, "Confirm reads Saving… while a write runs");
  assert.match(C, /\.ariaLabel=\$\{t\(lang, "share\.cat\.confirm_aria", \{/, "Confirm carries the full aria-label");
  assert.match(C, /aria-label=\$\{t\(lang, "share\.cat\.select_aria", \{ name \}\)\}/, "the select carries share.cat.select_aria");
  assert.match(C, /\?disabled=\$\{locked\}/, "every select locks while a write runs or offline");
  assert.match(C, /\.disabled=\$\{locked\}/, "Confirm is aria-disabled while a write runs or offline");
  assert.match(C, /return this\.pending === true \|\| this\.offline === true;/, "the lock is pending or offline");
  assert.match(C, /row\.name \?\? t\(lang, "candidate\.unnamed"\)/, "a missing name prints candidate.unnamed");
  assert.match(C, /t\(lang, "common\.na"\)/, "a missing n_runs prints common.na");
  assert.match(C, /tn\(lang, "row\.runs", row\.n_runs\)/, "the run count reads row.runs.one / .other");
  assert.match(C, /tn\(lang, "share\.cat\.unknown", summary\.unknown\)/, "the unknown notice switches .one / .other");
  assert.match(C, /categorySummary\(rows\)/, "the summary counts come from the pure rule");
  assert.match(
    C,
    /detail: \{\s*kind: row\.kind,\s*id: row\.id,\s*category,\s*expect: row\.expect,\s*confirm,\s*\}/,
    "the event carries kind, id, category, expect and confirm",
  );
  assert.ok(C.includes("pg-share-category"), "the card emits pg-share-category");
  assert.match(C, /this\._emit\(row, row\.category, true\)/, "Confirm writes the shown category with confirm true");
  assert.match(C, /this\._emit\(row, select\.value, false\)/, "a changed select writes at once with confirm false");
  assert.match(C, /focusCategorySelect\(kind: string, id: string\): void/, "the root can focus a row's select");
});

test("pg-share-categories-card keeps the user's choice while locked (MR !39 round 2 #10)", () => {
  const updated = block(SHARE_CATEGORIES_CARD, "protected updated()");
  assert.match(
    updated,
    /protected updated\(\): void \{\s*if \(this\._locked\(\)\) \{\s*return;\s*\}/,
    "a pending write keeps the user's choice; the revert runs once unlocked (MR !39 round 2 #10)",
  );
  assert.ok(
    updated.indexOf("select.value = row.category;") > updated.indexOf("return;"),
    "the revert to the server category sits after the locked early return",
  );
});

test("pg-share-categories-card layout: three-column grid from CW 540, stacked and wrapping below (S34)", () => {
  const C = SHARE_CATEGORIES_CARD;
  assert.match(
    C,
    /grid-template-columns: minmax\(0, 1fr\) minmax\(176px, 240px\) auto;/,
    "name, select (176 px is 4 x 44) and Confirm",
  );
  assert.match(C, /@container content \(min-width: 540px\)/, "the wide threshold is CW 540 on the content box");
  assert.match(C, /column-gap: 16px;/, "16 px column gap");
  assert.match(C, /grid-template-columns: subgrid;/, "rows share the columns so the selects line up");
  assert.match(C, /overflow-wrap: anywhere;/, "names wrap");
  assert.match(C, /unicode-bidi: isolate;/, "names are bidi-isolated");
  assert.match(C, /padding-block: 16px;/, "16 px padding block per row");
  assert.match(C, /border-bottom: 1px solid var\(--pg-divider\);/, "1 px divider between rows");
  assert.ok(!/overflow-y|overflow: auto|max-height/.test(C), "no inner scroll");
  assert.match(C, /\.\.\/styles\/fields\.ts/, "the select uses the shared field styles");
  assert.ok(!NO_UNSAFE_SINK.test(C), "text bindings only (T-16-09)");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(C), "no data-driven href, src or style (T-16-11)");
});

test("pg-share-tab renders the cards in the UI-SPEC order inside a 720 px single column (D-13, S32)", () => {
  const T = SHARE_TAB;
  assert.match(T, /customElements\.get\("pg-share-tab"\)/, "guarded definition");
  assert.match(T, /max-width: 720px;/, "the page column is capped at 720 px");
  assert.match(T, /container-type: inline-size;/, "the host measures its own width");
  const intro = T.indexOf("this._renderIntro(lang)}");
  const consent = T.indexOf("<pg-share-consent-card");
  const categories = T.indexOf("<pg-share-categories-card");
  const preview = T.indexOf("<pg-share-preview-card");
  assert.ok(intro > 0 && intro < consent && consent < categories && categories < preview, "intro, consent, categories, preview");
  assert.match(T, /<h2 class="title pg-display">\$\{t\(lang, "share\.heading"\)\}<\/h2>/, "share.heading is the page h2 in the display role");
  const order = [
    "share.included.sig",
    "share.included.traces",
    "share.included.validation",
    "share.included.hour",
    "share.included.phase",
    "share.included.window",
  ].map((key) => T.indexOf(`"${key}"`));
  assert.ok(order.every((at, i) => at > 0 && (i === 0 || at > order[i - 1])), "the six included lines in order, the hour and phase lines named");
  assert.match(T, /t\(lang, "share\.intro"\)/, "the intro sentence");
  assert.match(T, /t\(lang, "share\.included\.heading"\)/, "the included heading");
  assert.match(T, /t\(lang, "share\.excluded"\)/, "the never-line");
  assert.match(T, /list-style: disc;/, "a plain disc list");
  assert.match(T, /\.included li \+ li \{\s*margin-top: 4px;/, "4 px between items");
  assert.match(T, /gap: 32px;/, "cards are 32 px apart");
  assert.match(T, /state\.empty\s*\? html`<section class="state">/, "empty replaces the categories and preview cards");
  assert.match(T, /\(state\.rows \?\? \[\]\)\.length > 0/, "no categories card without rows");
  assert.match(T, /\.window=\$\{state\.consent\?\.window === true\}/, "the consent card reflects the server value");
});

test("pg-share-tab state blocks, placeholders and busy rule (S32)", () => {
  const T = SHARE_TAB;
  assert.match(T, /height: 120px;/, "the intro placeholder is 120 px");
  assert.match(T, /height: 64px;/, "the consent placeholder is 64 px");
  assert.match(T, /background: var\(--pg-chip\);/, "static --pg-chip placeholders");
  assert.ok(!/animation|transition|@keyframes/.test(T), "no shimmer, no animation");
  assert.match(T, /class="skeleton" aria-busy="true"/, "the first read is aria-busy");
  assert.match(T, /t\(lang, "common\.loading"\)/, "the hidden loading text");
  assert.match(T, /"share\.error\.heading"/, "the error heading");
  assert.match(T, /"share\.error\.body"/, "the error body");
  assert.match(T, /"error\.retry"/, "Try again");
  assert.match(T, /new CustomEvent\("pg-share-retry", \{ bubbles: true, composed: true \}\)/, "Try again emits pg-share-retry");
  assert.match(T, /"error\.not_loaded"/, "the not-loaded block");
  assert.match(T, /"forbidden\.heading"/, "the forbidden heading");
  assert.match(T, /"share\.forbidden\.body"/, "the forbidden body");
  assert.match(T, /"share\.empty\.heading"/, "the empty heading");
  assert.match(T, /"share\.empty\.body"/, "the empty body");
  assert.match(T, /padding: 48px 0;/, "state blocks are 48 px padded");
  assert.match(T, /aria-busy=\$\{busy \? "true" : nothing\}/, "a re-read keeps the old content under aria-busy");
  assert.match(T, /focusBuild\(\): void/, "focus forwarding to the build button");
  assert.match(T, /focusCategorySelect\(kind: string, id: string\): void/, "focus forwarding to a category select");
  assert.ok(!NO_UNSAFE_SINK.test(T), "text bindings only");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(T), "no data-driven href, src or style");
});

test("pg-share-upload-card: the occupants tick is unchecked by default, local only and cleared when the form goes (UPL-01, S44)", () => {
  const U = SHARE_UPLOAD;
  assert.match(U, /customElements\.get\("pg-share-upload-card"\)/, "guarded definition");
  assert.match(U, /_tick: \{ state: true \}/, "the tick is a private reactive field, not a property the root sets");
  assert.match(U, /this\._tick = false;\s*\}/, "unchecked by default");
  assert.equal((U.match(/type="checkbox"/g) ?? []).length, 2, "two checkboxes: the occupants tick (in the form) and the weekly schedule (states C and D)");
  assert.match(
    block(U, "private _renderForm(lang: Lang, state: ShareState, renewal: boolean) {"),
    /type="checkbox"/,
    "the occupants tick lives in the consent form",
  );
  assert.match(U, /\.checked=\$\{ticked\}/, "the box shows the local tick, never a server value");
  assert.match(U, /t\(lang, "share\.upload\.tick"\)/, "the label is D-04's declaration");
  assert.ok(!/localStorage|sessionStorage|indexedDB|document\.cookie/.test(U), "never stored or remembered");
  // Cleared as soon as the form is not shown: after a consent (state C) and a
  // withdrawal (the form returns unticked).
  assert.match(
    block(U, "protected willUpdate(changed: PropertyValues): void {"),
    /if \(changed\.has\("state"\) && !this\._formShown\(\)\) \{\s*this\._tick = false;/,
    "the tick resets once the card leaves the consent form",
  );
  assert.match(
    block(U, "private _formShown(): boolean {"),
    /view === "off" \|\| view === "renewal"/,
    "the form is shown in states A and B only",
  );
  assert.match(
    block(U, "private _onTickChange = (event: Event): void => {"),
    /if \(this\._locked\(\)\) \{\s*input\.checked = this\._tick;\s*return;\s*\}\s*this\._tick = input\.checked;/,
    "a locked tick keeps the user's choice, an unlocked one stores it locally",
  );
  assert.match(
    block(U, "protected updated(): void {"),
    /tick\.checked = this\._tick === true;/,
    "the box shows the local tick after every unlocked render",
  );
});

test("pg-share-upload-card: Give consent is aria-disabled with its reason until ticked, and fires once (S44)", () => {
  const U = SHARE_UPLOAD;
  assert.match(U, /variant="outlined"/, "outlined, never filled (UI-SPEC Focal Points)");
  assert.ok(!/variant="filled/.test(U), "this card adds no filled control");
  assert.match(U, /\.disabled=\$\{locked \|\| !ticked\}/, "disabled while locked or until the tick is set");
  assert.match(
    U,
    /this\.pending\s*\? t\(lang, "share\.upload\.saving"\)\s*: ticked\s*\? ""\s*: t\(lang, "share\.upload\.consent\.reason"\)/,
    "the line under the button: Saving in flight, nothing once ticked, the reason until then",
  );
  assert.match(
    U,
    /renewal \? "share\.upload\.reconsent\.cta" : "share\.upload\.consent\.cta"/,
    "Give consent, or Give consent again in the renewal state",
  );
  assert.match(
    U,
    /aria-disabled=\$\{locked \? "true" : nothing\}/,
    "the tick is aria-disabled in flight and offline, not disabled",
  );
  assert.ok(!/\?disabled=|\.disabled=\$\{locked\}/.test(U), "the tick is never natively disabled");
  const consent = block(U, "private _onConsent = (): void => {");
  assert.match(consent, /if \(this\._locked\(\) \|\| this\._tick !== true\) \{\s*return;/, "an unticked or locked press does nothing");
  assert.equal(
    (U.match(/new CustomEvent\("pg-share-upload-consent"/g) ?? []).length,
    1,
    "one event, emitted from one place",
  );
  assert.match(
    consent,
    /new CustomEvent\("pg-share-upload-consent", \{\s*bubbles: true,\s*composed: true,\s*\}\)/,
    "bubbling, composed, no detail: the root reads the facts it rendered",
  );
  // The data-flow lines: the host and the CURRENT power window setting.
  assert.match(U, /t\(lang, "share\.upload\.dest", \{ host \}\)/, "the host is a text-bound placeholder");
  assert.match(U, /state\.consent\?\.window === true\s*\? "share\.upload\.scope\.on"\s*: "share\.upload\.scope\.off"/, "the scope line follows the current window setting");
  assert.match(U, /t\(lang, "share\.upload\.off\.body"\)/, "state A's body");
});

test("pg-share-upload-card: heading takes focus, status shows the 8-character ID with its hint (D-11, D-24, S47)", () => {
  const U = SHARE_UPLOAD;
  assert.match(U, /<h3 class="heading pg-heading" tabindex="-1">/, "the card heading is a programmatic focus target");
  assert.match(U, /focusHeading\(\): void \{\s*\(this\.renderRoot\.querySelector\("h3"\)/, "focusHeading focuses the h3");
  assert.match(U, /id8/, "only the 8-character ID is rendered");
  assert.ok(!/donor_id|sharing_id/.test(U), "the full sharing ID never reaches the card");
  assert.match(U, /user-select: all;/, "selectable in one gesture");
  assert.match(U, /ui-monospace, SFMono-Regular, Menlo, Consolas, monospace/, "the declared monospace exception");
  assert.match(U, /\.hint \{\s*display: block;\s*margin-block-start: 4px;/, "the hint sits 4 px under the ID");
  assert.match(U, /overflow-wrap: anywhere;/, "server values wrap, never truncate");
  assert.match(U, /unicode-bidi: isolate;/, "values are bidi-isolated");
  assert.ok(!/animation|transition|@keyframes/.test(U), "no animation");
  assert.ok(!NO_UNSAFE_SINK.test(U), "text bindings only (T-17-06)");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(U), "no data-driven href, src or style");
});

test("pg-share-upload-card status block renders the S47 rows from statusRows, not a live region (UPL-03)", () => {
  const U = SHARE_UPLOAD;
  assert.match(U, /import \{[^}]*statusRows[^}]*\} from "\.\.\/lib\/share-view\.ts";/, "the rows come from the pure rule");
  assert.match(U, /statusRows\(upload\)/, "one rule decides the rows and their omissions");
  assert.match(U, /<h4 class="sub-heading pg-heading">\$\{t\(lang, "share\.upload\.status\.heading"\)\}<\/h4>/, "the Status heading");
  assert.match(U, /<dt class="pg-term">\$\{t\(lang, row\.term\)\}<\/dt>/, "terms are Label-strong .pg-term");
  assert.match(U, /\.status \{[^}]*gap: 8px;/s, "8 px between rows");
  assert.match(U, /\.status dd \{[^}]*margin: 4px 0 0;/s, "term above value, 4 px, below CW 540");
  assert.match(U, /@container content \(min-width: 540px\)/, "two columns from CW 540");
  assert.match(U, /grid-template-columns: minmax\(120px, 200px\) minmax\(0, 1fr\);/, "the UI-SPEC column geometry");
  assert.match(U, /font-variant-numeric: tabular-nums;/, "counts, sizes and times use tabular figures");
  assert.ok(!/aria-live|role="status"|role="alert"/.test(U), "the status block is not a live region (S47)");
  // Values: times in the HA zone, sizes through formatBytes, a missing figure is common.na.
  assert.match(U, /formatWhen\(row\.value\.ms, this\.tz, lang\)/, "times through formatWhen in the Home Assistant zone");
  assert.match(U, /formatBytes\(lang, row\.value\.bytes\)/, "sizes through formatBytes");
  assert.match(U, /\?\? t\(lang, "common\.na"\)/, "a missing time or figure prints common.na, never 0");
  assert.match(U, /case "attempt":/, "the attempt row composes {when}: {outcome}");
  assert.match(U, /t\(lang, "share\.upload\.status\.attempt", \{ when, outcome \}\)/, "share.upload.status.attempt with its two placeholders");
  assert.match(U, /t\(lang, row\.value\.outcome, \{ code: row\.value\.code \}\)/, "the outcome word carries the server's code as a text binding");
  assert.match(U, /class="mono">\$\{row\.value\.sha8 \?\? t\(lang, "common\.na"\)\}/, "the short SHA is monospace");
  assert.match(U, /new Intl\.NumberFormat\(lang\)|String\(row\.value\.n\)/, "the failure count is plain digits");
  assert.match(U, /declare tz: string;/, "the HA time zone is a property the tab passes down");
  assert.match(U, /tz: \{ type: String \}/, "tz is a declared property");
});

test("pg-share-upload-card status: the full sharing ID never appears and the hint sits under the ID (D-11, D-24)", () => {
  const U = SHARE_UPLOAD;
  assert.match(U, /case "id":/, "the ID row is its own value kind");
  assert.match(U, /class="mono">\$\{row\.value\.id8\}<\/span>/, "id8 renders in monospace");
  assert.ok(!/donor_id|sharing_id/.test(U), "no full ID field is read");
  const id = U.indexOf("row.value.id8");
  const hint = U.indexOf('"share.upload.status.id.hint"');
  assert.ok(id > 0 && hint > id, "the removal hint directly follows the ID");
  assert.match(U, /\.hint \{\s*display: block;\s*margin-block-start: 4px;\s*color: var\(--pg-text-2\);/, "the hint is a Label line 4 px under the ID in the secondary text colour");
  assert.match(U, /unicode-bidi: isolate;/, "a hostile host or ID is bidi-isolated");
  assert.ok(!NO_UNSAFE_SINK.test(U), "a hostile host or ID renders literally: text bindings only");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(U), "no data-driven href, src or style");
});

test("pg-share-tab passes the Home Assistant time zone to the upload card (S47)", () => {
  assert.match(SHARE_TAB, /tz: \{ type: String \}/, "the tab declares the zone");
  assert.match(SHARE_TAB, /<pg-share-upload-card[\s\S]*?\.tz=\$\{this\.tz\}/, "and passes it to card 6");
  assert.match(PANEL_SRC, /\.tz=\$\{this\.hass\.config\.time_zone\}\s*\n\s*\.busy=\$\{this\._shareBusy\}/, "the panel passes hass.config.time_zone, not the browser's");
});

test("pg-share-tab renders card 6 below the file preview and forwards focus to its heading (S43)", () => {
  const T = SHARE_TAB;
  assert.match(T, /import "\.\/pg-share-upload-card\.ts";/, "the card is imported");
  const preview = T.indexOf("<pg-share-preview-card");
  const upload = T.indexOf("<pg-share-upload-card");
  assert.ok(preview > 0 && upload > preview, "card 6 sits below the File preview card");
  assert.match(T, /<pg-share-upload-card[\s\S]*?\.state=\$\{state\}[\s\S]*?\.pending=\$\{this\.uploadPending === true\}[\s\S]*?\.offline=\$\{this\.offline === true\}/, "the card reads the server state, the write flag and the offline flag");
  const focus = block(T, "async focusUploadHeading(): Promise<void> {");
  assert.match(focus, /await card\?\.updateComplete;\s*card\?\.focusHeading\(\);/, "the tab awaits the card's own render before it focuses the heading");
  assert.match(T, /focusBuild\(\): void/, "focusBuild forwarding is unchanged");
});

test("pg-share-tab intro text is the reworded share.intro (matrix 80)", () => {
  assert.match(SHARE_TAB, /t\(lang, "share\.intro"\)/, "the intro sentence is the table string");
  assert.ok(!/Nothing is sent anywhere/.test(SHARE_TAB), "no stale claim inline");
});

test("panel: a consent echoes the panel's facts, passes the host unchanged and focuses the heading after three renders (T-17-08)", () => {
  const consent = block(PANEL_SRC, "private _onUploadConsent = async (): Promise<void> => {");
  assert.match(consent, /consent_text_version: CONSENT_TEXT_VERSION,/, "the panel's own consent-text version");
  assert.match(consent, /schema_version: current\.upload\.schema_version,/, "the schema version from the read model");
  assert.match(consent, /host: current\.upload\.endpoint_host,/, "the host from the read model, unchanged even when null");
  assert.match(consent, /result\.refused\.code === "consent_mismatch"/, "a mismatch is told apart");
  assert.match(consent, /this\._uploadRaiseBanner\("banner\.upload_consent_mismatch", \{\}, true\)/, "the mismatch banner carries the reload action");
  assert.match(consent, /this\._shareFail\(result\.refused\.code\);/, "another refusal is the action-error banner with its code");
  assert.match(consent, /this\._shareFail\(rawCode\(err\)\);/, "an error is the action-error banner with its code");
  assert.match(consent, /t\(this\._lang, "toast\.upload_consented"\)/, "the consent toast");
  assert.match(consent, /void this\._focusUploadHeading\(\);/, "focus moves to the card heading");
  assert.match(consent, /this\._uploadBanner = null;/, "every write clears the earlier upload banner");
  const focus = block(PANEL_SRC, "private async _focusUploadHeading(): Promise<void> {");
  assert.match(
    focus,
    /await this\.updateComplete;\s*const tab = this\._shareTabEl\(\);\s*await tab\?\.updateComplete;\s*await tab\?\.focusUploadHeading\(\);/,
    "panel render, tab render, then the tab forwards to the card (the _focusShareBuild shape)",
  );
  assert.match(PANEL_SRC, /@pg-share-upload-consent=\$\{this\._onUploadConsent\}/, "the event is wired");
  assert.match(
    block(PANEL_SRC, "private _leaveShareTab(): void {"),
    /this\._uploadBanner = null;/,
    "leaving the Share tab clears the upload banner",
  );
  assert.match(
    block(PANEL_SRC, "private _renderBanners(lang: Lang) {"),
    /const uploadBanner = this\._tab === "share" && this\._uploadBanner !== null;/,
    "the upload banner renders on the Share tab only",
  );
});

test("pg-share-upload-card: Withdraw consent is outlined, in B, C and D only, with its permanent note, one press and no dialog (UPL-03, D-04, S48)", () => {
  const U = SHARE_UPLOAD;
  const withdraw = block(U, "private _renderWithdraw(lang: Lang) {");
  assert.match(withdraw, /variant="outlined"/, "outlined, the same variant as Give consent");
  assert.ok(!/variant="filled/.test(withdraw), "never filled, never danger");
  assert.match(withdraw, /t\(lang, "share\.upload\.withdraw\.cta"\)/, "the label");
  assert.match(
    withdraw,
    /\.description=\$\{t\(lang, "share\.upload\.withdraw\.note"\)\}/,
    "the note is the permanent description: it tells the donor to note the ID before the press",
  );
  assert.match(withdraw, /\.disabled=\$\{this\._locked\(\)\}/, "aria-disabled and focusable while a write is in flight or offline");
  assert.match(
    withdraw,
    /this\.revokePending\s*\? html`<p class="saving pg-label">\$\{t\(lang, "share\.upload\.saving"\)\}<\/p>`\s*: nothing/,
    "Saving… under the button while the revoke runs",
  );
  assert.match(
    U,
    /\$\{view === "off" \? nothing : this\._renderWithdraw\(lang\)\}/,
    "rendered in B, C and D, absent in A",
  );
  assert.ok(
    U.indexOf("this._renderStatus(lang, state.upload)") < U.indexOf("this._renderWithdraw(lang)}"),
    "below everything else in the card",
  );
  assert.match(
    U,
    /revokePending: \{ type: Boolean \}/,
    "a separate in-flight flag for the revoke",
  );
  assert.match(
    block(U, "private _locked(): boolean {"),
    /this\.pending === true \|\| this\.revokePending === true \|\| this\.offline === true/,
    "one lock for every control of the card",
  );
  const press = block(U, "private _onRevoke = (): void => {");
  assert.match(press, /if \(this\._locked\(\)\) \{\s*return;\s*\}/, "a locked press does nothing");
  assert.match(
    press,
    /new CustomEvent\("pg-share-upload-revoke", \{\s*bubbles: true,\s*composed: true,\s*\}\)/,
    "bubbling, composed, no detail",
  );
  assert.equal(
    (U.match(/new CustomEvent\("pg-share-upload-revoke"/g) ?? []).length,
    1,
    "one event, emitted from one place: one press, one write",
  );
  assert.ok(!/pg-confirm-dialog|pg-dialog|<dialog|confirm\(/.test(U), "no confirmation dialog of any kind (D-04)");
  assert.match(U, /\.\/pg-button\.ts/, "reuses pg-button");
});

test("pg-share-upload-card: state B shows the neutral renewal notice, the form, the paused status and Withdraw, and no Upload now or schedule (D-07, S43, T-17-17)", () => {
  const U = SHARE_UPLOAD;
  assert.match(U, /import "\.\/pg-notice\.ts";/, "reuses pg-notice");
  const renewal = block(U, "private _renderRenewal(lang: Lang, state: ShareState) {");
  assert.match(
    renewal,
    /renewalItems\(state\.upload, state\.consent\?\.window === true\)/,
    "the items come from the pure rule, the scope item from the CURRENT power window",
  );
  assert.match(renewal, /if \(items\.length === 0\) \{\s*return nothing;\s*\}/, "an empty list renders no notice at all");
  assert.match(renewal, /<pg-notice/, "one neutral pg-notice (information icon, no dismiss control)");
  assert.match(renewal, /t\(lang, "share\.upload\.renew\.title"\)/, "line 1: the title");
  assert.match(renewal, /t\(lang, "share\.upload\.renew\.body"\)/, "line 2: the body");
  assert.match(renewal, /<ul class="renew-list">/, "a list, one item per changed code");
  assert.match(renewal, /items\.map\(/, "one li per item");
  assert.match(renewal, /t\(lang, item\.key, this\._itemParams\(lang, item\.params\)\)/, "every value is a text binding");
  assert.match(
    block(U, "private _itemParams(lang: Lang, params: Record<string, string>): Record<string, string> {"),
    /params\.host === ""\s*\? \{ \.\.\.params, host: t\(lang, "common\.na"\) \}\s*: params/,
    "a missing host prints common.na, never an empty value",
  );
  assert.ok(!/<pg-button|@click|dismiss/i.test(renewal), "no dismiss control, no button: it informs");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(renewal), "text bindings only");
  // The notice takes the place of the off-state body: it renders before the form
  // and only in the renewal state.
  assert.match(
    U,
    /\$\{view === "renewal"\s*\? html`\$\{this\._renderRenewal\(lang, state\)\}\s*\$\{this\._renderForm\(lang, state, true\)\}`\s*: nothing\}/,
    "state B: notice, then the form with Give consent again",
  );
  assert.match(U, /t\(lang, "share\.upload\.off\.body"\)/, "the off body stays state A's");
  // Upload now and the schedule are absent in B (an absent control cannot be pressed past the pause).
  assert.ok(!/share\.upload\.now\./.test(renewal), "no Upload profile now text in the renewal notice");
  assert.match(
    U,
    /\$\{view === "renewal"\s*\? html`\$\{this\._renderRenewal\(lang, state\)\}\s*\$\{this\._renderForm\(lang, state, true\)\}`\s*: nothing\}/,
    "state B renders the notice and the form only, never the controls of state C",
  );
  assert.match(
    block(U, "private _renderNow(lang: Lang, state: ShareState) {"),
    /if \(!now\.rendered\) \{\s*return nothing;\s*\}/,
    "uploadNowState says rendered: false in A and B, so the button is absent",
  );
  assert.ok(!/share\.upload\.schedule\./.test(renewal), "no schedule text in the renewal notice");
  assert.ok(
    !/renew-placeholder|now-slot|upload-slot/i.test(U),
    "no placeholder element for the controls 17-09 adds",
  );
  const css = cssBlock(U, /\.renew-list \{/);
  assert.match(css, /padding-inline-start: 20px;/, "list indent 20 px");
  assert.match(U, /\.renew-list li \+ li \{\s*margin-top: 4px;/, "4 px between items");
  assert.match(U, /\.renew-title \{[^}]*font-weight: 500;/, "the title is Body 14/500");
  assert.match(U, /overflow-wrap: anywhere;/, "items wrap, no truncation");
  assert.ok(!/text-overflow|height: \d+px;/.test(css), "no truncation, no fixed height");
});

test("pg-share-upload-card: state D shows status, the weekly checkbox and Withdraw, with no form (S43, IN-03)", () => {
  const U = SHARE_UPLOAD;
  assert.match(
    block(U, "private _formShown(): boolean {"),
    /view === "off" \|\| view === "renewal"/,
    "no consent form in C or D",
  );
  assert.match(U, /\$\{view === "off" \? nothing : this\._renderStatus\(lang, state\.upload\)\}/, "status in B, C and D");
  assert.match(U, /\$\{view === "off" \? nothing : this\._renderWithdraw\(lang\)\}/, "Withdraw in B, C and D");
  assert.equal(
    (U.match(/view === "empty"/g) ?? []).length,
    1,
    "state D has exactly one branch of its own: the weekly checkbox, so the schedule can be switched off while the profile is empty",
  );
});

test("pg-share-tab: an empty profile with an upload consent renders card 6 alone, never card 5; without a consent neither (S43, layout)", () => {
  const T = SHARE_TAB;
  assert.match(T, /state\.empty\s*\? html`<section class="state">/, "the inline empty ternary stays (review 8d880fc)");
  assert.ok(!/private _renderEmpty|private _renderPopulatedBody/.test(T), "the ternary was not moved into a helper");
  const empty = T.indexOf('state.empty\n        ? html`<section class="state">');
  const populated = T.indexOf(": html`${(state.rows ?? []).length > 0");
  assert.ok(empty > 0 && populated > empty, "the empty branch precedes the populated branch");
  const emptyBranch = T.slice(empty, populated);
  assert.match(
    emptyBranch,
    /<\/section>\s*\$\{uploadCardState\(state\) === "empty"\s*\? this\._renderUploadCard\(lang, state\)\s*: nothing\}/,
    "card 6 follows the empty block inside the same branch, only for state D",
  );
  assert.ok(!/pg-share-privacy-card/.test(emptyBranch), "no data-use card in the empty state");
  assert.match(T, /uploadCardState/, "the tab uses the one state rule");
  assert.match(
    block(T, "private _renderUploadCard(lang: Lang, state: ShareState) {"),
    /<pg-share-upload-card[\s\S]*?\.state=\$\{state\}[\s\S]*?\.pending=\$\{this\.uploadPending === true\}[\s\S]*?\.revokePending=\$\{this\.uploadRevokePending === true\}[\s\S]*?\.offline=\$\{this\.offline === true\}/,
    "one card element template, shared by the populated and the empty branch",
  );
});

test("pg-share-consent-card: the Power window card always renders the upload note and takes no upload state (S49, review 8d880fc)", () => {
  const C = SHARE_CONSENT;
  assert.match(C, /import "\.\/pg-notice\.ts";/, "reuses pg-notice");
  const render = block(C, "protected render() {");
  assert.match(
    render,
    /\n {8}<pg-notice class="upload-note" \.label=\$\{t\(lang, "share\.consent\.upload_note"\)\}><\/pg-notice>\n/,
    "a bare child of the group in render(), on its own line, not inside any ${...} conditional",
  );
  const noteAt = render.indexOf("share.consent.upload_note");
  const bodyAt = render.indexOf('id="consent-body"');
  const savingAt = render.indexOf("share.consent.saving");
  assert.ok(bodyAt > 0 && noteAt > bodyAt && savingAt > noteAt, "below the body, above the saving line");
  // No upload-state property: the card's content cannot depend on the consent.
  const props = C.slice(C.indexOf("static properties = {"), C.indexOf("static styles"));
  assert.ok(!/upload/i.test(props), "the card declares no upload-state property");
  assert.ok(!/state\./.test(render), "render reads no read-model state, only its four properties");
  assert.ok(!/upload/i.test(render.replace(/share\.consent\.upload_note/g, "").replace(/class="upload-note"/g, "")), "nothing in render depends on an upload value");
  assert.match(C, /pg-notice\.upload-note \{\s*margin-block-start: 8px;/, "16 px from the body: the group's 8 px gap plus 8 px");
  assert.ok(!/confirm/i.test(C.replace(/\/\/.*$/gm, "")), "no confirm outside // line comments (the existing no-dialog check)");
  assert.ok(!/anonym/i.test(C), "no anonymity wording");
});

const PRIVACY_ROWS = [
  "controller",
  "purpose",
  "data",
  "recipient",
  "country",
  "conn",
  "retention",
  "rights",
  "deletion",
  "basis",
] as const;

test("pg-share-privacy-card: ten rows in the S42 order, each value its share.priv.* string, never collapsed (SHARE-05, D-01, D-02, D-12, D-24)", () => {
  const P = SHARE_PRIVACY;
  assert.match(P, /customElements\.get\("pg-share-privacy-card"\)/, "guarded definition");
  assert.match(P, /lang: \{ type: String \}/, "property lang");
  assert.match(P, /state: \{ attribute: false \}/, "property state");
  assert.match(P, /<h3 class="heading pg-heading">\$\{t\(lang, "share\.priv\.heading"\)\}<\/h3>/, "the card heading");
  assert.match(P, /t\(lang, "share\.priv\.lead"\)/, "the lead");
  // One term key and one value key per row, in the contract order: controller,
  // purpose, data, recipient, hosting country, connection data, retention, rights,
  // removal on request, legal basis.
  const termAt = PRIVACY_ROWS.map((id) => P.indexOf(`"share.priv.${id}.term"`));
  assert.ok(
    termAt.every((at, i) => at > 0 && (i === 0 || at > termAt[i - 1]!)),
    "the ten terms exist, in the S42 order",
  );
  for (const id of PRIVACY_ROWS) {
    assert.equal(
      (P.match(new RegExp(`"share\\.priv\\.${id}"`, "g")) ?? []).length,
      1,
      `share.priv.${id}: one value site`,
    );
  }
  assert.equal((P.match(/<dt class="pg-term">/g) ?? []).length, 1, "one dt template, mapped over the rows");
  assert.match(P, /<dd class="value pg-body">/, "each value is Body");
  assert.match(P, /PRIVACY_ROWS\.map\(|ROWS\.map\(/, "the ten rows are one list mapped to dt/dd pairs");
  // Never collapsed, dismissible or a disclosure; no controls but the link.
  assert.ok(!/<button|<pg-button|<details|<summary|dismiss|aria-expanded|<dialog|@click/i.test(P), "static: no button, no details, no dismiss control");
  // Values are consent-relevant: Body in --pg-text, never muted.
  assert.match(cssBlock(P, /\.value \{/), /color: var\(--pg-text\);/, "values in --pg-text");
  assert.ok(!/--pg-text-2/.test(cssBlock(P, /\.value \{/)), "values are never muted");
  // Long German text wraps; no fixed heights; the dl stacks below CW 540.
  assert.match(cssBlock(P, /\.value \{/), /overflow-wrap: anywhere;/, "values wrap anywhere");
  assert.match(P, /@container content \(min-width: 540px\)/, "two columns from CW 540");
  assert.match(P, /grid-template-columns: minmax\(120px, 200px\) minmax\(0, 1fr\);/, "the S42 column geometry");
  assert.match(cssBlock(P, /\.facts \{/), /gap: 16px;/, "16 px between entries (values are multi-sentence)");
  assert.ok(!/(?<!min-)height: \d+px;|text-overflow/.test(P), "no fixed heights, no truncation");
  assert.ok(!NO_UNSAFE_SINK.test(P), "text bindings only");
  assert.ok(!/anonym/i.test(P), "no anonymity wording");
});

test("pg-share-privacy-card: facts come from privacyFact, an empty or unset one prints common.na, the mailbox is text (D-03, SHARE-05)", () => {
  const P = SHARE_PRIVACY;
  assert.match(P, /from "\.\.\/lib\/privacy-facts\.ts"/, "the facts come from privacy-facts.ts");
  for (const fact of ["controllerName", "controllerAddress", "mailbox", "country"]) {
    assert.match(P, new RegExp(`privacyFact\\(PRIVACY_FACTS\\.${fact}\\)`), `${fact} through privacyFact`);
  }
  assert.match(P, /state\?\.upload\.endpoint_host/, "the host comes from the server read model");
  assert.match(P, /\?\? na/, "a fact that is empty or unset falls back to common.na");
  assert.match(P, /const na = t\(lang, "common\.na"\);/, "the fallback is the table string");
  assert.ok(!/UNSET-OWNER-VALUE|UNSET_FACT/.test(P), "the placeholder itself is never rendered or compared here");
  assert.ok(!/mailto:/.test(P), "the mailbox is text, not a link");
  assert.match(
    P,
    /name,\s*address,\s*mailbox,\s*country,\s*host/,
    "{name}, {address}, {mailbox}, {country} and {host} are filled as text bindings",
  );
});

test("pg-share-privacy-card: the link is a literal static anchor chosen by language, in its own 44 px block (OQ-7, S42, T-17-35)", () => {
  const P = SHARE_PRIVACY;
  const DE = "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.de.md";
  const EN = "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md";
  assert.equal((P.match(/<a\s/g) ?? []).length, 2, "two literal anchor branches, nothing else");
  assert.equal((P.match(new RegExp(`href="${DE.replace(/\./g, "\\.")}"`, "g")) ?? []).length, 1, "the German document, once");
  assert.equal((P.match(new RegExp(`href="${EN.replace(/\./g, "\\.")}"`, "g")) ?? []).length, 1, "the English document, once");
  assert.equal((P.match(/https?:\/\//g) ?? []).length, 2, "no other URL in the source");
  assert.match(P, /lang\.startsWith\("de"\)/, "the language picks the branch");
  assert.equal((P.match(/target="_blank"/g) ?? []).length, 2, "opens in a new tab");
  assert.equal((P.match(/rel="noopener noreferrer"/g) ?? []).length, 2, "noopener noreferrer");
  assert.equal((P.match(/const label = t\(lang, "share\.priv\.link"\);/g) ?? []).length, 1, "the label is the table string, with its non-colour cue");
  assert.equal((P.match(/>\$\{label\}<\/a\s*>/g) ?? []).length, 2, "both anchors carry that label");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(P), "never a bound href");
  assert.ok(!/\.href\s*=|setAttribute\(\s*["\x27]href/.test(P), "never assigned programmatically");
  const link = cssBlock(P, /\.link \{/);
  assert.match(link, /min-height: 44px;/, "a 44 px minimum block");
  assert.match(link, /display: inline-flex;/, "inline-flex");
  assert.match(link, /align-items: center;/, "centred label");
  assert.match(link, /padding-inline: 16px;/, "text button geometry");
  assert.match(link, /color: var\(--pg-accent\);/, "accent label");
  assert.match(link, /overflow-wrap: anywhere;/, "the German label wraps, the block grows");
  assert.match(P, /\.link:hover,\s*\.link:focus-visible \{\s*text-decoration: underline;/, "underline on hover and focus");
  assert.match(P, /@media \(forced-colors: active\)\s*\{\s*\.link \{\s*text-decoration: underline;/, "an underline in forced colours");
  assert.match(P, /\.link:focus-visible \{[^}]*outline: 2px solid var\(--pg-accent\);[^}]*outline-offset: 4px;/, "the 2 px focus ring");
});

test("pg-share-tab: the data-use card sits directly above the upload card, never in the empty state (SHARE-05, S42)", () => {
  const T = SHARE_TAB;
  assert.match(T, /import "\.\/pg-share-privacy-card\.ts";/, "the card is imported");
  assert.match(
    T,
    /<pg-share-privacy-card\s+\.lang=\$\{lang\}\s+\.state=\$\{state\}\s*><\/pg-share-privacy-card>\s*\$\{this\._renderUploadCard\(lang, state\)\}`\}/,
    "card 5 directly above card 6 in the populated branch",
  );
  const empty = T.indexOf(`state.empty\n        ? html\`<section class="state">`);
  const populated = T.indexOf(": html`${(state.rows ?? []).length > 0");
  assert.ok(empty > 0 && populated > empty && !T.slice(empty, populated).includes("pg-share-privacy-card"), "no data-use card in the empty branch");
});

test("pg-share-tab passes the revoke flag to the upload card (UPL-03, S48)", () => {
  assert.match(SHARE_TAB, /uploadRevokePending: \{ type: Boolean \}/, "the tab declares the flag");
  assert.match(
    SHARE_TAB,
    /<pg-share-upload-card[\s\S]*?\.revokePending=\$\{this\.uploadRevokePending === true\}/,
    "and passes it to card 6",
  );
});

test("panel: Withdraw consent is one write, applies the answer, re-reads, toasts and focuses the heading (UPL-03, D-04, S48)", () => {
  const revoke = block(PANEL_SRC, "private _onUploadRevoke = async (): Promise<void> => {");
  assert.match(revoke, /await uploadRevoke\(this\.hass\)/, "one revoke write, no confirmation step before it");
  assert.equal((revoke.match(/uploadRevoke\(/g) ?? []).length, 1, "one write per press");
  assert.match(
    revoke,
    /if \(\s*this\._uploadConsentPending \|\|\s*this\._uploadRevokePending \|\|\s*this\.hass\.connected !== true \|\|\s*current === null\s*\) \{\s*return;/,
    "a second write is refused while one is in flight, and while offline",
  );
  assert.match(revoke, /this\._shareClearFailures\(\);\s*this\._uploadBanner = null;/, "earlier banners are cleared");
  assert.match(
    revoke,
    /this\._shareState = \{ \.\.\.\(this\._shareState \?\? current\), upload: result\.upload \};/,
    "an accepted answer is applied at once, so the card shows its off state even if the re-read fails",
  );
  assert.match(revoke, /this\._shareFail\(result\.refused\.code\);/, "a typed refusal shows error.generic with its code");
  assert.match(revoke, /this\._shareFail\(rawCode\(err\)\);/, "an error shows error.generic with its code");
  assert.ok(
    revoke.indexOf("_loadShareState(") < revoke.indexOf("this._uploadRevokePending = false"),
    "the state is re-read (consent still shown after an error) before the lock lifts",
  );
  assert.match(revoke, /t\(this\._lang, "toast\.upload_withdrawn"\)/, "the withdrawn toast");
  assert.match(revoke, /void this\._focusUploadHeading\(\);/, "focus moves to the card heading");
  assert.match(
    revoke,
    /if \(ok\) \{\s*this\._showToastText\(t\(this\._lang, "toast\.upload_withdrawn"\)\);\s*void this\._focusUploadHeading\(\);/,
    "toast and focus only on success",
  );
  assert.match(PANEL_SRC, /@pg-share-upload-revoke=\$\{this\._onUploadRevoke\}/, "the event is wired");
  assert.match(PANEL_SRC, /\.uploadRevokePending=\$\{this\._uploadRevokePending\}/, "the flag is passed down");
  assert.ok(
    !/id8|sharing/i.test(revoke.replace(/\/\/.*$/gm, "")),
    "the handler never keeps or shows the ID: it is gone with the consent",
  );
  assert.match(
    block(PANEL_SRC, "private _onUploadConsent = async (): Promise<void> => {"),
    /this\._uploadRevokePending \|\|/,
    "a consent is refused while a withdrawal is in flight",
  );
});

test("pg-share-upload-card: Upload profile now follows uploadNowState, outlined, one press, one event, no detail (UPL-01, S45, T-17-28)", () => {
  const U = SHARE_UPLOAD;
  const now = block(U, "private _renderNow(lang: Lang, state: ShareState) {");
  assert.match(
    now,
    /uploadNowState\(state, shareViewState\(state\), this\.offline !== true\)/,
    "the one S45 precedence rule decides everything: state, preview, connection",
  );
  assert.match(now, /variant="outlined"/, "no filled control is added by this phase");
  assert.ok(!/variant="filled/.test(now), "never filled, never danger");
  assert.match(
    now,
    /t\(lang, pending \? "share\.upload\.now\.pending" : "share\.upload\.now\.cta"\)/,
    "the label reads Uploading… while in flight",
  );
  assert.match(
    now,
    /\.description=\$\{description\}/,
    "the reason, the note or the in-flight line sits under the button as its description",
  );
  assert.match(now, /\.disabled=\$\{this\._locked\(\) \|\| !now\.enabled \|\| pending\}/, "aria-disabled and focusable, never hidden");
  assert.match(now, /host/, "the host is a text-bound placeholder");
  assert.match(now, /build_id\.slice\(0, 8\)/, "the note names the first 8 characters of the build id");
  assert.match(
    U,
    /\$\{this\._renderNow\(lang, state\)\}/,
    "rendered in the card between the status block and Withdraw",
  );
  assert.ok(
    U.indexOf("this._renderStatus(lang, state.upload)") < U.indexOf("this._renderNow(lang, state)}") &&
      U.indexOf("this._renderNow(lang, state)}") < U.indexOf("this._renderWithdraw(lang)}"),
    "order: status, Upload profile now, (schedule,) Withdraw consent",
  );
  const press = block(U, "private _onNow = (): void => {");
  assert.match(press, /if \(this\._locked\(\)\) \{\s*return;\s*\}/, "a locked press does nothing");
  assert.match(
    press,
    /uploadNowState\(state, shareViewState\(state\), this\.offline !== true\)\.enabled/,
    "a press the rule disables does nothing either",
  );
  assert.match(
    press,
    /new CustomEvent\("pg-share-upload-now", \{\s*bubbles: true,\s*composed: true,\s*\}\)/,
    "bubbling, composed, no detail: the root reads the shown build id",
  );
  assert.equal(
    (U.match(/new CustomEvent\("pg-share-upload-now"/g) ?? []).length,
    1,
    "one event, one place: one press, one write",
  );
  assert.match(U, /nowPending: \{ type: Boolean \}/, "a separate in-flight flag for the write");
  assert.match(
    block(U, "private _locked(): boolean {"),
    /this\.nowPending === true/,
    "a write in flight locks the whole card",
  );
  assert.ok(!/fetch\(|XMLHttpRequest|sendBeacon|WebSocket/.test(U), "the card makes no request of its own");
});

test("pg-share-upload-card: the weekly checkbox is state C only, shows the server value, describes itself with the body and emits one event (UPL-02, S46)", () => {
  const U = SHARE_UPLOAD;
  const schedule = block(U, "private _renderSchedule(lang: Lang, state: ShareState) {");
  assert.match(schedule, /type="checkbox"/, "a native checkbox");
  assert.match(
    schedule,
    /state\.upload\.consent\?\.schedule === true/,
    "the box shows the server's value: unchecked after a consent and a re-consent",
  );
  assert.match(schedule, /aria-describedby="schedule-body"/, "the body describes the checkbox");
  assert.match(schedule, /id="schedule-body"/, "the described element exists");
  assert.match(schedule, /t\(lang, "share\.upload\.schedule\.label"\)/, "the label");
  assert.match(
    schedule,
    /<p class="body pg-body" id="schedule-body">\$\{t\(lang, "share\.upload\.schedule\.body"\)\}<\/p>/,
    "the body is Body text in --pg-text (the .body class), never muted",
  );
  assert.match(
    schedule,
    /this\.schedulePending\s*\? html`<p class="saving pg-label">\$\{t\(lang, "share\.upload\.saving"\)\}<\/p>`\s*: nothing/,
    "Saving… under the body while the write runs",
  );
  assert.match(schedule, /aria-disabled=\$\{this\._locked\(\) \? "true" : nothing\}/, "aria-disabled and focusable while locked or offline");
  assert.match(
    U,
    /\$\{view === "on" \|\| view === "empty" \? this\._renderSchedule\(lang, state\) : nothing\}/,
    "states C and D (a consent-relevant switch stays reachable): not A or B",
  );
  assert.ok(
    U.indexOf("this._renderNow(lang, state)}") < U.indexOf("this._renderSchedule(lang, state) : nothing}") &&
      U.indexOf("this._renderSchedule(lang, state) : nothing}") < U.indexOf("this._renderWithdraw(lang)}"),
    "order: Upload profile now, the schedule row, Withdraw consent",
  );
  const change = block(U, "private _onScheduleChange = (event: Event): void => {");
  assert.match(
    change,
    /if \(this\._locked\(\)\) \{\s*input\.checked = this\.state\?\.upload\.consent\?\.schedule === true;\s*return;\s*\}/,
    "a locked press keeps the server value",
  );
  assert.match(
    change,
    /new CustomEvent\("pg-share-upload-schedule", \{\s*detail: \{ enabled: input\.checked \},\s*bubbles: true,\s*composed: true,\s*\}\)/,
    "one event with the toggled value",
  );
  assert.equal(
    (U.match(/new CustomEvent\("pg-share-upload-schedule"/g) ?? []).length,
    1,
    "one event, one place: one change, one write",
  );
  assert.match(
    block(U, "private _onScheduleClick = (event: Event): void => {"),
    /if \(this\._locked\(\)\) \{\s*event\.preventDefault\(\);/,
    "a locked click is swallowed",
  );
  assert.match(U, /schedulePending: \{ type: Boolean \}/, "a separate in-flight flag for the write");
  assert.match(
    block(U, "private _locked(): boolean {"),
    /this\.schedulePending === true/,
    "a schedule write locks the whole card",
  );
  // The occupants tick and the schedule box are told apart: the tick sync must
  // never write the tick's local value into the schedule box.
  const updated = block(U, "protected updated(): void {");
  assert.match(updated, /input\.tick/, "the tick is addressed by its own class");
  assert.match(updated, /input\.schedule/, "the schedule box is synced to the server value, by its own class");
  assert.match(
    updated,
    /schedule\.checked = this\.state\?\.upload\.consent\?\.schedule === true;/,
    "after an unlocked render the box shows the server value (a failed write reverts)",
  );
  assert.ok(!/localStorage|sessionStorage|indexedDB/.test(U), "never stored");
});

test("panel: the weekly checkbox is one write, applies the answer, re-reads, toasts the next time or the off note and reports a failure (UPL-02, S46)", () => {
  const sched = block(PANEL_SRC, "private _onUploadSchedule = async (event: Event): Promise<void> => {");
  assert.match(
    sched,
    /if \(\s*this\._uploadSchedulePending \|\|[\s\S]*?this\.hass\.connected !== true \|\|\s*current === null\s*\) \{\s*return;/,
    "refused while a write is in flight and while offline",
  );
  assert.match(
    sched,
    /\(event as CustomEvent<\{ enabled\?: boolean \}>\)\.detail\?\.enabled === true/,
    "the toggled value comes from the event",
  );
  assert.equal((sched.match(/uploadSchedule\(/g) ?? []).length, 1, "one write per change");
  assert.match(sched, /this\._uploadSchedulePending = true;/, "the checkbox locks while it runs");
  assert.match(
    sched,
    /this\._shareState = \{ \.\.\.\(this\._shareState \?\? current\), upload: result\.upload \};/,
    "an accepted answer is applied at once",
  );
  assert.match(sched, /this\._shareFail\(result\.refused\.code\);/, "a typed refusal shows error.generic with its code");
  assert.match(sched, /this\._shareFail\(rawCode\(err\)\);/, "an error shows error.generic with its code");
  assert.ok(
    sched.indexOf("this._uploadSchedulePending = true") < sched.indexOf("uploadSchedule(") &&
      sched.indexOf("uploadSchedule(") < sched.indexOf("_loadShareState(") &&
      sched.indexOf("_loadShareState(") < sched.indexOf("this._uploadSchedulePending = false"),
    "lock, write, re-read, unlock",
  );
  assert.match(sched, /toast\.upload_schedule_on/, "the on toast");
  assert.match(sched, /toast\.upload_schedule_off/, "the off toast");
  assert.match(
    sched,
    /formatWhen\(\s*this\._shareState\?\.upload\.status\?\.next_at_ms,\s*this\.hass\.config\.time_zone,\s*lang,\s*\)/,
    "{when} is the server's next time in the Home Assistant zone",
  );
  assert.match(sched, /common\.na/, "a missing time prints common.na, never an empty value");
  assert.match(
    sched,
    /if \(ok\) \{[\s\S]*?toast\.upload_schedule_on/,
    "the toast only follows an accepted write",
  );
  assert.ok(!/Dialog|dialog|confirm/.test(sched), "one action each way, no second confirmation");
  assert.ok(!/focus\(/.test(sched), "focus stays on the checkbox: nothing moves it");
  assert.match(PANEL_SRC, /@pg-share-upload-schedule=\$\{this\._onUploadSchedule\}/, "the event is wired");
  assert.match(PANEL_SRC, /\.uploadSchedulePending=\$\{this\._uploadSchedulePending\}/, "the flag is passed down");
  assert.match(
    block(PANEL_SRC, "private _onUploadNow = async"),
    /this\._uploadSchedulePending/,
    "Upload now is refused while a schedule write runs (the card is locked too)",
  );
});

test("pg-share-tab: Upload now's in-flight flag reaches card 6 and the event is not re-emitted (S45)", () => {
  const T = SHARE_TAB;
  assert.match(T, /uploadNowPending: \{ type: Boolean \}/, "property");
  assert.match(
    block(T, "private _renderUploadCard(lang: Lang, state: ShareState) {"),
    /\.nowPending=\$\{this\.uploadNowPending === true\}/,
    "passed down",
  );
});

test("panel: Upload profile now sends exactly the shown build, latches the attempt on server values and never compares the browser clock (UPL-01, T-17-28, T-17-44, review 8d880fc)", () => {
  const now = block(PANEL_SRC, "private _onUploadNow = async (): Promise<void> => {");
  assert.match(
    now,
    /if \(\s*this\._uploadNowPending \|\|[\s\S]*?this\.hass\.connected !== true \|\|\s*current === null \|\|\s*current\.build === null\s*\) \{\s*return;/,
    "refused while a write is in flight, while offline and with no shown build",
  );
  assert.match(now, /const buildId = current\.build\.build_id;/, "the build id the user saw is captured before the write");
  assert.match(now, /await uploadNow\(this\.hass, buildId\)/, "one write carrying exactly that build id");
  assert.equal((now.match(/uploadNow\(/g) ?? []).length, 1, "one write per press");
  assert.match(
    now,
    /this\._uploadAttempt = \{\s*prevAttemptMs: current\.upload\.status\?\.last_attempt_ms \?\? null,\s*accepted: false,\s*\};/,
    "the latch records the server's own last attempt time",
  );
  assert.ok(
    now.indexOf("this._uploadAttempt = {") < now.indexOf("await uploadNow("),
    "the latch is set before the write",
  );
  assert.match(now, /this\._uploadBanner = null;/, "an earlier banner is cleared by the next press");
  assert.match(
    now,
    /\} else \{\s*this\._uploadAttempt = null;[\s\S]*?uploadRefusalKey\(code\)/,
    "a typed refusal clears the latch and maps its code through uploadRefusalKey",
  );
  assert.match(
    now,
    /\} catch \(err\) \{\s*this\._uploadAttempt = null;\s*this\._shareFail\(rawCode\(err\)\);/,
    "a websocket error clears the latch and shows error.generic",
  );
  assert.match(now, /this\._scheduleSharePoll\(\)/, "an accepted press starts the 3 s poll");
  assert.ok(!/Date\.now\(\)/.test(now), "no browser clock in the handler");
  assert.ok(!/last_attempt_ms\s*[<>]/.test(PANEL_SRC), "no ordering comparison of the server's attempt time with anything");
  assert.match(PANEL_SRC, /@pg-share-upload-now=\$\{this\._onUploadNow\}/, "the event is wired");
  assert.match(PANEL_SRC, /\.uploadNowPending=\$\{this\._uploadNowPending\}/, "the flag is passed down");
  assert.match(
    PANEL_SRC,
    /private _uploadAttempt: UploadAttempt \| null = null;/,
    "the latch field: in memory only",
  );
});

test("panel: the upload latch settles once on a committed read, shows the toast or the focused banner and clears (T-17-44)", () => {
  const read = block(PANEL_SRC, "private async _loadShareState(");
  assert.match(
    read,
    /this\._shareSettle\(result\.state\);\s*this\._uploadSettle\(result\.state\);/,
    "settled inside the committed branch only",
  );
  const settle = block(PANEL_SRC, "private _uploadSettle(state: ShareState): void {");
  assert.match(settle, /if \(attempt === null\) \{\s*return;\s*\}/, "no latch, no panel output (a scheduled outcome stays silent)");
  assert.match(settle, /uploadAttemptVerdict\(attempt, upload\)/, "a running job is not an outcome and settling needs a changed server value, both decided by the one pure rule");
  assert.match(settle, /verdict === "wait"/, "a waiting verdict keeps the latch");
  assert.ok(
    settle.indexOf("this._uploadAttempt = null") < settle.indexOf("uploadOutcomeMessage("),
    "the latch is cleared before the outcome is shown, so it shows once",
  );
  assert.match(settle, /uploadOutcomeMessage\(status, upload\.endpoint_host, this\._lang\)/, "one mapping function");
  assert.match(settle, /this\._showToastText\(t\(this\._lang, message\.key, message\.params\)\)/, "a toast for ok and deferred");
  assert.match(settle, /this\._uploadRaiseBanner\(message\.key, message\.params, false\)/, "a focused danger banner for a failure");
  assert.ok(!/Date\.now\(\)/.test(settle), "no browser clock");
  const revoke = block(PANEL_SRC, "private _onUploadRevoke = async");
  assert.match(
    revoke,
    /this\._shareClearFailures\(\);\s*this\._uploadBanner = null;\s*this\._uploadAttempt = null;/,
    "withdrawing clears the latch next to the banner",
  );
  const leave = block(PANEL_SRC, "private _leaveShareTab(): void {");
  assert.match(leave, /this\._uploadBanner = null;\s*this\._uploadAttempt = null;/, "leaving the tab clears the latch with the banner");
});

test("pg-tabs holds five whole labels on one 48 px row and never overflows (D-36, D-38)", () => {
  const base = cssBlock(TABS, /\.tab \{/);
  assert.match(base, /padding: 0 4px;/, "the narrow base padding is 4 px (D-36)");
  assert.match(base, /flex: 1 1 auto;/, "tabs size to their label and share the rest");
  assert.match(base, /min-width: 44px;/, "every tab keeps a 44 px minimum width (D-36)");
  assert.ok(!/flex: 1 1 0;/.test(base), "the equal-width rule is gone");
  assert.match(
    cssBlock(TABS, /\.strip \{/),
    /flex-wrap: wrap;/,
    "the strip wraps whole tabs as the fallback for a label set that can never fit (D-36)",
  );
  // D-38: the fixed-tab breakpoint moves to 648 px so the 600-647 px band uses
  // the flexible layout; no 600 px block holds the fixed tab rule any more.
  const wide = cssBlock(TABS, /@container \(min-width: 648px\) \{\s*\.tab \{/);
  assert.match(wide, /flex: 0 0 auto;/, "from 648 px a tab is its own width (D-38)");
  assert.match(wide, /min-width: 120px;/, "from 648 px a tab is 120 px minimum (D-38)");
  assert.match(wide, /padding: 0 16px;/, "from 648 px the 16 px padding is restated");
  assert.ok(
    !/@container \(min-width: 600px\) \{\s*\.tab \{/.test(TABS),
    "no 600 px block holds the fixed tab rule any more (D-38)",
  );
  assert.equal(
    (TABS.match(/padding: 0 16px;/g) ?? []).length,
    1,
    "the desktop padding exists once, in the 648 px rule",
  );
  assert.match(TABS, /five labels/, "the header comment names the five labels (D-36)");
  assert.match(TABS, /D-38/, "the header comment names the 648 px decision (D-38)");
  assert.ok(!TABS.includes("text-overflow: ellipsis"), "no ellipsis");
});

// --- Phase 20: the Training tab element (D-05, D-14, D-16, D-18; TRAIN-01..04) --

test("pg-training-tab is the self-contained Training tab with a guarded definition (D-14, S53, S59)", () => {
  assert.match(TRAINING_TAB, /customElements\.get\("pg-training-tab"\)/, "guarded definition");
  assert.match(TRAINING_TAB, /display: block;/, "a block host");
  assert.match(TRAINING_TAB, /container-type: inline-size;/, "the host measures its own width");
  assert.match(TRAINING_TAB, /max-width: 720px;/, "the 720 px single column");
  assert.match(TRAINING_TAB, /height: 232px;/, "the card 1 placeholder is 232 px (S59)");
  assert.match(TRAINING_TAB, /height: 96px;/, "the card 2 placeholder is 96 px (S59)");
  assert.match(TRAINING_TAB, /t\(lang, "common\.loading"\)/, "the hidden loading text");
  assert.match(TRAINING_TAB, /aria-busy="true"/, "the first read is aria-busy");
  assert.match(TRAINING_TAB, /t\(lang, "training\.error\.heading"\)/, "the error heading (S59)");
  assert.match(TRAINING_TAB, /"error\.not_loaded"/, "the not-loaded block");
  assert.match(TRAINING_TAB, /"forbidden\.heading"/, "the forbidden heading");
  assert.match(TRAINING_TAB, /"training\.forbidden\.body"/, "the forbidden body");
  assert.ok(!NO_UNSAFE_SINK.test(TRAINING_TAB), "text bindings only (T-20-20)");
  assert.ok(
    !/(?<![\w$])(innerHTML|unsafeHTML|unsafeSVG|window\.open)\b/.test(TRAINING_TAB) &&
      !/href=/.test(TRAINING_TAB),
    "no unsafe sink, no anchor and no window.open (T-20-20/T-20-21)",
  );
});

test("pg-training-tab renders the four rows from the view model with one polite live region (S53, D-15)", () => {
  assert.equal((TRAINING_TAB.match(/aria-live=/g) ?? []).length, 1, "exactly one live region");
  assert.match(TRAINING_TAB, /aria-live="polite"/, "the live region is polite");
  assert.match(TRAINING_TAB, /cardRows\(state, lang, this\.tz\)/, "the rows come from the view model");
  assert.match(TRAINING_TAB, /trainingCardState\(state\)/, "the card state comes from the view model");
  assert.match(TRAINING_TAB, /class="training-start"/, "Start has its own template class");
  assert.match(TRAINING_TAB, /_renderStart\(lang, state\)/, "Start is rendered by its own helper (S53)");
  assert.match(TRAINING_TAB, /"training\.start\.pending"/, "the pending label (S53 loading)");
});

test("pg-training-tab's refusal wrapper focuses with no role and wraps a danger banner (S54, D-16)", () => {
  const refusal = TRAINING_TAB.slice(
    TRAINING_TAB.indexOf("private _renderRefusal("),
    TRAINING_TAB.indexOf("private _onRefusalAction"),
  );
  assert.ok(refusal.length > 0, "the refusal template is present");
  assert.match(refusal, /tabindex="-1"/, "the wrapper is focusable");
  assert.ok(
    !/\brole=/.test(refusal),
    "the wrapper carries no role (the danger banner holds the inner alert; review Antigravity LOW L476@45c1e89)",
  );
  assert.match(refusal, /variant="danger"/, "the refusal banner is danger");
  assert.match(refusal, /refusal\.text/, "the sentence is a text binding");
});

test("pg-training-tab's busy banner is info with no action (S54, D-18)", () => {
  const trailing = block(
    TRAINING_TAB,
    "private _renderTrailing(lang: Lang, state: LearningState) {",
  );
  assert.match(trailing, /variant="info"/, "the busy banner is info");
  assert.match(trailing, /busyKey\(state\)/, "the text key comes from the view model");
  assert.ok(!/actionLabel/.test(trailing), "the busy banner carries no action");
});

test("pg-training-tab stops its poll on disconnect and listens for visibility (S53 poll, D-05)", () => {
  const connected = block(TRAINING_TAB, "connectedCallback()");
  assert.match(
    connected,
    /document\.addEventListener\("visibilitychange"/,
    "the visibilitychange listener is added",
  );
  assert.match(connected, /this\._poller = this\._createPoller\(\)/, "the poller is created on connect");
  const disconnected = block(TRAINING_TAB, "disconnectedCallback()");
  assert.match(disconnected, /_poller\?\.stop\(\)/, "the poller is stopped on disconnect");
  assert.match(
    disconnected,
    /document\.removeEventListener\("visibilitychange"/,
    "the listener is removed on disconnect",
  );
  assert.match(TRAINING_TAB, /createTrainingPoller\(/, "the injected-clock factory from the view model");
});

test("pg-training-tab has no hass-change branch; only offline resumes a read (review L175@45c1e89)", () => {
  assert.ok(!/changed\.has\("hass"\)/.test(TRAINING_TAB), "no hass-change branch");
  assert.match(
    TRAINING_TAB,
    /changed\.has\("offline"\)/,
    "only the offline change is observed",
  );
});

test("pg-training-tab sends Start with the hass only, never a payload or consent (T-20-23, D-12)", () => {
  assert.match(TRAINING_TAB, /startLearning\(this\.hass\)/, "startLearning sends this.hass only");
  // Plan 22-08: the tab routes the no-consent refusal to the in-panel grant block,
  // so exactly one nav-target literal names it. Strip that literal and the guard
  // still holds: nothing else in the tab mentions consent, renders a grant control
  // or carries a consent value (T-20-23).
  const withoutTarget = TRAINING_TAB.split("settings-consent").join("settings-grant");
  assert.ok(!/consent/iu.test(withoutTarget), "no consent control or value in the tab");
});

test("pg-training-cancel-dialog is the S55 confirm with the safe Keep running default (S55, D-30)", () => {
  assert.match(TRAINING_CANCEL_DIALOG, /extends PgDialog/, "extends PgDialog");
  assert.match(TRAINING_CANCEL_DIALOG, /\.\.\.PgDialog\.styles/, "spreads the base styles");
  assert.match(
    TRAINING_CANCEL_DIALOG,
    /protected cancelVariant\(\): ButtonVariant \{\s*return "outlined";\s*\}/,
    "the cancel is outlined (the safe default; S55 footer)",
  );
  assert.match(
    TRAINING_CANCEL_DIALOG,
    /protected cancelLabelKey\(\): StringKey \{\s*return "training\.cancel\.keep";\s*\}/,
    "the cancel is Keep running (S55 footer)",
  );
  assert.match(
    TRAINING_CANCEL_DIALOG,
    /protected submitVariant\(\): ButtonVariant \{\s*return "filled-danger";\s*\}/,
    "the submit is filled-danger (owner decision Q1)",
  );
  assert.match(
    TRAINING_CANCEL_DIALOG,
    /t\(\s*this\.lang,\s*this\.pending \? "training\.cancel\.pending" : "training\.cancel\.cta",?\s*\)/,
    "the submit reads training.cancel.cta, training.cancel.pending in flight",
  );
  assert.match(TRAINING_CANCEL_DIALOG, /_focusInitial/, "open() takes the initial focus");
  assert.match(
    TRAINING_CANCEL_DIALOG,
    /querySelector\(\s*"\.footer pg-button",?\s*\)/,
    "the initial focus is the footer cancel (the safe default)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      TRAINING_CANCEL_DIALOG,
    ),
    "text bindings only (T-20-20)",
  );
});

test("pg-training-tab renders Cancel from its own template only in the running and cancelling states (S53, D-18)", () => {
  const action = block(
    TRAINING_TAB,
    "private _renderAction(lang: Lang, state: LearningState, view: CardState) {",
  );
  assert.match(
    action,
    /if \(view === "running" \|\| view === "cancelling"\) \{[\s\S]*?this\._renderCancel\(lang, view\)/,
    "Cancel shows only for a running/cancelling learning run",
  );
  assert.match(action, /this\._renderStart\(lang, state\)/, "Start otherwise");
  const cancel = block(
    TRAINING_TAB,
    "private _renderCancel(lang: Lang, view: CardState) {",
  );
  assert.match(cancel, /class="training-cancel"/, "the Cancel template has its own class");
  assert.match(cancel, /variant="outlined"/, "Cancel is outlined, never danger (D-18)");
  assert.match(cancel, /"training\.cancel\.pending"/, "the cancelling label");
  assert.match(cancel, /this\._onCancelOpen/, "Cancel opens the confirm dialog");
});

test("pg-training-tab's cancel answer applies the state, awaits the render, then closes and focuses (S55, D-37)", () => {
  const answer = block(
    TRAINING_TAB,
    "private async _cancelAnswer(answer: LearningCancelAnswer): Promise<void> {",
  );
  assert.match(
    answer,
    /this\._poller\?\.update\(answer\.state\)/,
    "the answer's state goes to the poller (D-37)",
  );
  // The submit arms _selfCancelled; the answer only clears it once no job is
  // active (the poller update handed the end to _onEnded, which consumed it).
  // Re-arming it here would leave a later, genuine run end swallowed (review
  // OpenCode MEDIUM L634).
  assert.match(
    answer,
    /if \(activeJob\(answer\.state\) === null\) \{\s*this\._selfCancelled = false;\s*\}/,
    "the flag is cleared once the answered state shows no active job",
  );
  assert.ok(
    !/this\._selfCancelled = answer\.cancelled \|\| answer\.requested;/.test(answer),
    "the answer never re-arms the self-cancel flag",
  );
  assert.match(answer, /cancelToastKey\(answer\)/, "the toast key comes from cancelToastKey");
  assert.match(answer, /"training\.cancel\.error"|cancelToastKey/, "the cancel path is complete");
  const awaited = answer.indexOf("await this.updateComplete");
  const closed = answer.indexOf(".close()");
  const focused = answer.indexOf("this._focusHeading()");
  assert.ok(awaited >= 0, "the answer awaits the re-render");
  assert.ok(closed > awaited, "the dialog closes after the re-render (review Antigravity HIGH L473@45c1e89)");
  assert.ok(focused > closed, "the heading takes focus after the close");
  assert.match(TRAINING_TAB, /cancelLearning\(this\.hass\)/, "one cancel write");
  assert.match(
    block(TRAINING_TAB, "private _cancelFailed(code: string): void {"),
    /"training\.cancel\.error"/,
    "a failure stays in the dialog",
  );
  assert.match(
    block(TRAINING_TAB, "private _renderCancelDialog(lang: Lang) {"),
    /@pg-submit=\$\{this\._onCancelSubmit\}/,
    "the dialog submit is wired",
  );
});

test("pg-training-tab arms the self-cancel at submit and clears it on failure (review OpenCode MEDIUM L634)", () => {
  // The backend clears running_job before it answers, so a concurrent 3 s poll
  // can report the end before _cancelAnswer runs. The submit must mark the cancel
  // as self-initiated up front, or that poll raises run_ended right before the
  // cancel toast; a failed write must clear the flag again.
  const submit = block(
    TRAINING_TAB,
    "private _onCancelSubmit = async (): Promise<void> => {",
  );
  const arm = submit.indexOf("this._selfCancelled = true;");
  const write = submit.indexOf("await cancelLearning(this.hass)");
  assert.ok(arm >= 0, "the submit arms the self-cancel flag");
  assert.ok(write > arm, "before the cancel write is awaited");

  const failed = block(TRAINING_TAB, "private _cancelFailed(code: string): void {");
  assert.match(failed, /this\._selfCancelled = false;/, "a failed cancel clears the flag");
  assert.match(
    failed,
    /"training\.cancel\.error"/,
    "and still shows the error in the dialog",
  );
});

test("pg-training-tab's last-run card uses the view-model notes and reads the history (S56, P23)", () => {
  assert.match(
    TRAINING_TAB,
    /lastRunNoteKey\(run\.outcome\)/,
    "the outcome note key comes from the view model",
  );
  assert.match(TRAINING_TAB, /"training\.last\.empty"/, "the empty sentence (P23 empty)");
  assert.match(TRAINING_TAB, /"training\.history\.error"/, "the history error line");
  assert.match(TRAINING_TAB, /whenCell\(run, lang, this\.tz\)/, "the started value is the HA zone");
  assert.match(TRAINING_TAB, /tokenCell\(run, lang\)\.text/, "the tokens value");
  assert.match(TRAINING_TAB, /costCell\(run, lang\)\.text/, "the cost value");
  assert.match(TRAINING_TAB, /<pg-training-history/, "card 4 renders the table");
  assert.match(
    block(TRAINING_TAB, "private _renderHistoryCard(lang: Lang) {"),
    /runs\.length === 0[\s\S]*?return nothing;/,
    "an empty history omits card 4 (S58 empty)",
  );
});

test("pg-training-tab's onEnded toasts only a new learning record it did not cancel (TRAIN-03, D-05, D-37)", () => {
  const ended = block(
    TRAINING_TAB,
    "private async _onEnded(job: string): Promise<void> {",
  );
  assert.match(
    ended,
    /if \(job !== "learning"\) \{[\s\S]*?return;/,
    "only the learning job is announced",
  );
  const read = ended.indexOf("await getLearningHistory(this.hass)");
  const newest = ended.indexOf("result.runs[0]");
  assert.ok(read >= 0, "the history is re-read once");
  assert.ok(newest > read, "the new record is read after the awaited re-read");
  assert.match(ended, /newId !== beforeId/, "compared with the id known before the run ended");
  assert.match(ended, /selfCancelled/, "a self-cancel skips the toast");
  assert.match(ended, /"training\.toast\.run_ended"/, "the run-ended toast");
  assert.match(ended, /outcomeText\(/, "the outcome word of the new record");
});

test("pg-training-tab's run-ended baseline is captured on entry into the run (review OpenCode MEDIUM L421, round 2 L323)", () => {
  // The completion toast compares against a snapshot taken on ENTRY into the
  // learning job and kept until `_onEnded` consumes it, never against the mutable
  // history cache: the backend writes the finished history row before its finally
  // clears `running_job`, so a history refresh landing in that window followed by a
  // still-active state must not move the baseline onto the just-finished run id.
  const apply = block(TRAINING_TAB, "private _applyState(state: LearningState): void {");
  assert.match(
    apply,
    /const wasActive = this\._state !== null && activeJob\(this\._state\) === "learning";/,
    "the previous job state is read before the new state is stored",
  );
  assert.match(
    apply,
    /if \(!wasActive && activeJob\(state\) === "learning"\)/,
    "the baseline is snapshotted only on the transition into an active learning run",
  );
  assert.match(
    apply,
    /this\._activeBaselineId = this\._history\?\.\[0\]\?\.id \?\? null;/,
    "the entry snapshot is the newest known finished id",
  );

  const ended = block(
    TRAINING_TAB,
    "private async _onEnded(job: string): Promise<void> {",
  );
  assert.match(ended, /const beforeId = this\._activeBaselineId;/, "the active baseline");
  assert.ok(
    !/this\._history\?\.\[0\]\?\.id/.test(ended),
    "the mutable history cache is not the baseline",
  );
});

test("pg-training-history is the S58 ARIA table with the seven columns and the reflow (S58, D-19..D-23)", () => {
  assert.match(TRAINING_HISTORY, /customElements\.get\("pg-training-history"\)/, "guarded definition");
  assert.match(TRAINING_HISTORY, /role="table"/, "the table role");
  assert.match(TRAINING_HISTORY, /role="row"/, "the row role");
  assert.match(TRAINING_HISTORY, /role="columnheader"/, "the column-header role");
  assert.match(TRAINING_HISTORY, /role="cell"/, "the cell role");
  assert.match(TRAINING_HISTORY, /font-variant-numeric: tabular-nums;/, "tabular figures");
  assert.match(TRAINING_HISTORY, /@container \(max-width: 559px\)/, "the 560 px container reflow");
  assert.match(TRAINING_HISTORY, /aria-hidden="true"/, "the mini-labels are aria-hidden");
  assert.match(TRAINING_HISTORY, /t\(lang, "training\.history\.note"\)/, "the footnote");
  assert.match(TRAINING_HISTORY, /whenCell\(run, lang, this\.tz\)/, "every time uses the HA zone");
  assert.match(TRAINING_HISTORY, /tz: \{ type: String \}/, "the tz property");
  assert.ok(
    !/overflow-x|_expanded|sortable|pagination|Show all/.test(TRAINING_HISTORY),
    "no horizontal scroll, no expand, no sort, no pagination",
  );
  const header = TRAINING_HISTORY.slice(
    TRAINING_HISTORY.indexOf('class="hrow'),
    TRAINING_HISTORY.indexOf("${runs.map"),
  );
  const order = [
    "training.col.started",
    "training.col.duration",
    "training.col.trigger",
    "training.col.outcome",
    "training.col.candidates",
    "training.col.tokens",
    "training.col.cost",
  ].map((key) => header.indexOf(`"${key}"`));
  assert.ok(
    order.every((at, i) => at > 0 && (i === 0 || at > order[i - 1])),
    "the seven headers in the S58 order",
  );
  assert.ok(!NO_UNSAFE_SINK.test(TRAINING_HISTORY), "text bindings only (T-20-20)");
  assert.ok(!DATA_DRIVEN_ATTRIBUTE.test(TRAINING_HISTORY), "no data-driven href, src or style");
});

test("pg-training-history renders its row cells in the columnheader order (UI-REVIEW #3)", () => {
  // DOM cell order must match the header order (Outcome 4th, before Candidates),
  // or a screen reader reads the Candidates value against the Outcome header.
  const row = block(
    TRAINING_HISTORY,
    "private _row(lang: Lang, run: LearningRunRecord) {",
  );
  const order = [
    "c-started",
    "c-duration",
    "c-trigger",
    "c-outcome",
    "c-candidates",
    "c-tokens",
    "c-cost",
  ].map((cls) => row.indexOf(cls));
  assert.ok(
    order.every((at, i) => at > 0 && (i === 0 || at > order[i - 1])),
    "the seven DOM cells must appear in the S58 header order (Outcome before Candidates)",
  );
  // The narrow visual grouping is preserved by a zero-height wrap marker plus
  // `order`, never by putting Outcome back after the candidates.
  assert.match(row, /class="brk" aria-hidden="true"/, "a zero-height wrap marker separates the two narrow lines");
  assert.ok(
    !/class="line2"/.test(TRAINING_HISTORY),
    "the old role=presentation line2 wrapper is gone",
  );
  const narrow = TRAINING_HISTORY.slice(
    TRAINING_HISTORY.indexOf("@container (max-width: 559px)"),
  );
  assert.match(narrow, /\.brk\s*\{[^}]*flex-basis:\s*100%;/, "the marker spans a full narrow line");
  assert.match(narrow, /\.c-outcome\s*\{[^}]*order:\s*2;/, "Outcome is the second narrow flex item");
  // The label and its value are adjacent inline spans with no whitespace between
  // them, so without an inline-end gap the narrow reflow renders "Duration5 min",
  // "TriggerPanel" and "Cost0.00" (review OpenCode MEDIUM round 2 L211).
  assert.match(
    narrow,
    /\.mini\s*\{[^}]*margin-inline-end:\s*4px;/,
    "the narrow mini-label keeps an inline-end gap from its value",
  );
});

// --- Phase 20 plan 09: the Validation card and the Devices-report navigation (S57, D-24..D-26) --

test("pg-training-tab card 3 is the S57 validation card, gated on the validation block (S57, D-24, TRAIN-08)", () => {
  assert.match(
    TRAINING_TAB,
    /import \{[\s\S]*?getReport[\s\S]*?\} from "\.\.\/lib\/api\.ts";/,
    "the tab imports the report read",
  );
  assert.match(
    TRAINING_TAB,
    /import \{[\s\S]*?runValidation[\s\S]*?\} from "\.\.\/lib\/api\.ts";/,
    "the tab imports the typed run (TRAIN-08)",
  );
  const card = block(
    TRAINING_TAB,
    "private _renderValidationCard(lang: Lang, state: LearningState) {",
  );
  assert.match(card, /state\.validation/, "the card is gated on the validation block");
  assert.match(card, /return nothing;/, "an absent validation block omits the card, never hides it");
  assert.match(card, /validationCardView\(/, "the body is built by the shared view model (D-24)");
  assert.match(card, /"training\.validation\.heading"/, "the card heading");
  assert.match(card, /"training\.validation\.lead"/, "the card lead");
  assert.match(card, /variant="text"/, "Open the full report is a text button");
  assert.match(card, /this\._renderValidationRun\(/, "Run validation is the outlined control rendered below");
  assert.match(card, /"training\.validation\.open"/, "the Open label");
  assert.match(card, /"training\.validation\.read_error"/, "the report-read error sentence (S57 report read failed)");
  assert.match(card, /"error\.retry"/, "the report-read Try again");
  assert.ok(!NO_UNSAFE_SINK.test(card), "text bindings only (T-20-27)");
});

test("pg-training-tab renders card 3 between the last-run card and the history (D-15)", () => {
  const populated = block(
    TRAINING_TAB,
    "private _renderPopulated(lang: Lang, state: LearningState) {",
  );
  const last = populated.indexOf("this._renderLastRunCard(lang)");
  const validation = populated.indexOf("this._renderValidationCard(lang, state)");
  const history = populated.indexOf("this._renderHistoryCard(lang)");
  assert.ok(
    last > 0 && validation > last && history > validation,
    "card 3 sits between cards 2 and 4 (D-15)",
  );
});

test("pg-training-tab's Open the full report dispatches the devices-report navigation (S57, D-24)", () => {
  const open = block(TRAINING_TAB, "private _onOpenReport = (): void => {");
  assert.match(open, /new CustomEvent\("pg-training-navigate"/, "it raises the navigate event");
  assert.match(open, /detail: "devices-report"/, "with the devices-report target");
  assert.match(open, /bubbles: true/, "bubbling");
  assert.match(open, /composed: true/, "composed");
  assert.ok(!/window\.open|<a\b|href=/.test(open), "never an anchor or window.open (T-20-21)");
});

test("pg-training-tab's Run validation sends one write and maps its outcome (S57 run, D-25, D-26)", () => {
  const run = block(
    TRAINING_TAB,
    "private _onRunValidation = async (): Promise<void> => {",
  );
  assert.match(run, /runValidation\(this\.hass\)/, "one typed write");
  assert.ok(!/consent/iu.test(run), "no consent value is sent (D-26)");
  assert.match(run, /result\.refused\.code === "already_running"/, "the already_running race is its own branch");
  assert.match(run, /this\._showRefusal\(/, "already_running uses the shared S54 block");
  assert.match(run, /this\._validationStartedHere = true;/, "a successful start arms the toast gate");
  assert.match(run, /this\._poller\?\.update\(result\.state\)/, "the answer's state drives the busy banner and the poll");
  assert.match(run, /this\._validationError = null;/, "the next press clears the inline error");
  assert.ok(
    !/getLearningHistory|_readHistory/.test(run),
    "a validation run never enters the learning history (D-26)",
  );
  const err = block(TRAINING_TAB, "private _renderValidationError(lang: Lang) {");
  assert.match(err, /variant="danger"/, "the run error is a danger banner");
  assert.match(err, /tabindex="-1"/, "inside a focusable wrapper");
  assert.match(err, /"error\.generic"/, "with error.generic and the code");
  const button = block(TRAINING_TAB, "private _renderValidationRun(lang: Lang, state: LearningState) {");
  assert.match(button, /variant="outlined"/, "the button is outlined");
  assert.match(button, /"training\.validation\.pending"/, "the in-flight label");
  assert.match(
    button,
    /\.description=\$\{this\._busyReason\(lang, state\)\}/,
    "the reason comes from blockedReasonKey, never the busy sentence while offline",
  );
  assert.match(button, /@click=\$\{this\._onRunValidation\}/, "the press is wired");
});

test("pg-training-tab's blocked reason is the busy sentence only for a held slot, empty offline (UI-REVIEW #2, S53/S57)", () => {
  // The offline disabled reason must stay unchanged: both controls derive the
  // description from _busyReason -> blockedReasonKey, never a bare busy key
  // while offline (a user must not be told to wait for a job that does not
  // exist). The offline banner explains instead.
  const start = block(TRAINING_TAB, "private _renderStart(lang: Lang, state: LearningState) {");
  assert.match(
    start,
    /\.description=\$\{this\._busyReason\(lang, state\)\}/,
    "Start's description comes from _busyReason",
  );
  assert.ok(
    !/description=\$\{blocked/.test(start),
    "Start must not print the busy key whenever it is merely blocked",
  );
  const helper = block(
    TRAINING_TAB,
    "private _busyReason(lang: Lang, state: LearningState): string {",
  );
  assert.match(
    helper,
    /blockedReasonKey\(state, this\.offline === true\)/,
    "the reason rule is owned by the pure blockedReasonKey(state, offline)",
  );
});

test("pg-training-tab toasts validation_done only for a run it started that did not fail (consensus 7, D-25)", () => {
  const ended = block(TRAINING_TAB, "private async _onValidationEnded(): Promise<void> {");
  assert.match(ended, /this\._validationStartedHere/, "gated on the started-here flag");
  assert.match(ended, /this\._validationStartedHere = false;/, "the flag is consumed once");
  assert.match(ended, /validation\?\.last_failure/, "the state read that saw the end carries the failure");
  assert.match(ended, /await this\._readReport\(\)/, "the report is re-read once when the job ends");
  assert.match(ended, /startedHere && !failed/, "the success toast needs a started-here, non-failed run");
  assert.match(ended, /"training\.toast\.validation_done"/, "the success toast key");
  const onEnded = block(TRAINING_TAB, "private async _onEnded(job: string): Promise<void> {");
  assert.match(onEnded, /if \(job === "validation"\)/, "the validation branch is dispatched first");
  assert.match(onEnded, /this\._onValidationEnded\(\)/, "to the validation ended handler");
});

test("pg-training-tab reads the validation report on connect, Refresh and a validation end (S57, D-25)", () => {
  const read = block(TRAINING_TAB, "private async _read(options: { busy: boolean }): Promise<void> {");
  assert.match(read, /await this\._readReport\(\)/, "the first read and Refresh re-read the report");
  const report = block(TRAINING_TAB, "private async _readReport(): Promise<void> {");
  assert.match(report, /getReport\(this\.hass\)/, "through getReport");
  assert.match(report, /this\._reportError = true;/, "a failed read records the error state");
  assert.match(TRAINING_TAB, /activeJob\(state\) !== null/, "Run validation is blocked while any job holds the slot");
  assert.match(TRAINING_TAB, /this\.offline === true \|\|/, "and while offline");
});

test("pg-training-tab's _read drops a superseded read by a monotonic sequence (review OpenCode MEDIUM L734)", () => {
  const read = block(TRAINING_TAB, "private async _read(options: { busy: boolean }): Promise<void> {");
  assert.match(read, /const mySeq = this\._readSeq\.start\(\);/, "a monotonic read sequence");
  const guard = read.indexOf("if (!this._readSeq.isCurrent(mySeq))");
  const apply = read.indexOf("this._applyState(result.state)");
  const failed = read.indexOf("this._readFailed(rawCode(err))");
  assert.ok(guard >= 0, "the freshness guard is present");
  assert.ok(apply > guard, "the older state is applied only after the guard");
  assert.ok(failed > guard, "a superseded read's error paints nothing either");
  assert.match(TRAINING_TAB, /private _readSeq = createReadSequence\(\);/, "the counter is a field");
});

test("pg-training-tab's authoritative write/poll state supersedes an in-flight Refresh (review OpenCode MEDIUM round 2 L354)", () => {
  // A Refresh started before Start / Run validation / Cancel or a poll can resolve
  // afterward and overwrite the newer state (restoring the idle Start button while
  // a run is active). Every authoritative apply advances the same read sequence, so
  // that older full read drops out.
  const apply = block(
    TRAINING_TAB,
    "private _applyAuthoritativeState(state: LearningState): void {",
  );
  assert.match(apply, /this\._readSeq\.supersede\(\);/, "the sequence is advanced");
  assert.match(apply, /this\._applyState\(state\);/, "then the newer state is applied");

  // The poller's state read and the three write handlers all go through it.
  assert.match(
    TRAINING_TAB,
    /onState: \(state\) => this\._applyAuthoritativeState\(state\)/,
    "the poller's applied state supersedes",
  );
  const start = block(TRAINING_TAB, "private _onStart = async (): Promise<void> => {");
  assert.match(
    start,
    /this\._applyAuthoritativeState\(result\.state\)/,
    "Start's answer supersedes an in-flight Refresh",
  );
  const runValidation = block(
    TRAINING_TAB,
    "private _onRunValidation = async (): Promise<void> => {",
  );
  assert.match(
    runValidation,
    /this\._applyAuthoritativeState\(result\.state\)/,
    "Run validation's answer supersedes an in-flight Refresh",
  );
  const cancelAnswer = block(
    TRAINING_TAB,
    "private async _cancelAnswer(answer: LearningCancelAnswer): Promise<void> {",
  );
  assert.match(
    cancelAnswer,
    /this\._applyAuthoritativeState\(answer\.state\)/,
    "the Cancel answer supersedes an in-flight Refresh",
  );
});

test("pg-devices-tab's focusReportHeading forwards to the report card's heading (D-24)", () => {
  const f = block(DEVICES_TAB, "focusReportHeading(): void {");
  assert.match(f, /pg-validation-report/, "it finds the report card");
  assert.match(f, /focusHeading\(\)/, "and forwards to its focusHeading (20-08)");
});

// --- Phase 21 (S60/S61/S62): the resemblance hint in the candidate detail ---

test("the candidate detail derives one hintView and gates its chip line on it (S60, S63)", () => {
  assert.match(
    CANDIDATE_DETAIL,
    /import \{[\s\S]*?hintChipLabel[\s\S]*?hintView[\s\S]*?\} from "\.\.\/lib\/resembles-view\.ts";/,
    "the detail reads the shared view model, like the row (S63)",
  );
  assert.match(
    CANDIDATE_DETAIL,
    /const hint = hintView\(this\.row, this\.mergeTargets \?\? \[\]\);/,
    "the detail derives hintView once per render (21-03 key link)",
  );
  const chips = block(CANDIDATE_DETAIL, "private _chips(");
  const hintAt = chips.indexOf("hintChipLabel(hint, lang)");
  const overlapsAt = chips.indexOf('"chip.overlaps"');
  assert.ok(
    hintAt >= 0 && overlapsAt > hintAt,
    "the hint chip is pushed before the Overlaps chip (S60)",
  );
  assert.match(
    chips,
    /hint\.showOverlapsChip && row\.overlaps !== null/,
    "the Overlaps chip is gated so the combined chip replaces both (D-05)",
  );
});

test("the candidate detail renders the S61 compare block after the actions row (S61, D-16 b)", () => {
  const actionsAt = CANDIDATE_DETAIL.indexOf('class="actions"');
  const blockAt = CANDIDATE_DETAIL.indexOf("${this._resemblesBlock(lang, hint)}");
  assert.ok(
    actionsAt >= 0 && blockAt > actionsAt,
    "the block renders after the actions row (S61)",
  );
  const body = block(CANDIDATE_DETAIL, "private _resemblesBlock(");
  assert.match(body, /kind === "none"/, "no hint renders no block (E2 empty)");
  assert.match(body, /<div class="resembles">/, "the S61 block is div.resembles");
  assert.match(
    body,
    /<pg-notice class="resembles-notice">/,
    "the block holds the neutral notice (D-08)",
  );
  assert.match(
    body,
    /hintChipLabel\(hint, lang\)/,
    "the notice title is the same string as the chip (S63)",
  );
  assert.match(
    body,
    /<div class="resembles-actions">/,
    "the buttons sit directly below the notice, on the card surface (D-16 b)",
  );
  assert.match(body, /data-action="resembles-compare"/, "Compare is a hint action (S61)");
  assert.match(body, /variant="text"/, "the hint buttons are text, never filled (MRG-09)");
  assert.match(
    body,
    /\.disabled=\$\{this\.disabled\}/,
    "the hint buttons honour the shared disabled state (S61)",
  );
  assert.match(
    body,
    /_emitAction\("compare-resembles"\)/,
    "Compare emits compare-resembles (S62)",
  );
});

test("the compare dialog takes an optional preselect checked only when the list carries it (S62)", () => {
  assert.match(
    COMPARE_DIALOG,
    /preselect: \{ attribute: false \}/,
    "preselect is a non-attribute property like opener (S62)",
  );
  assert.match(
    COMPARE_DIALOG,
    /declare preselect: Target \| null;/,
    "preselect is typed Target | null (S62)",
  );
  const open = block(COMPARE_DIALOG, "open(): void {");
  const assignAt = open.indexOf("this._choice =");
  const updateAt = open.indexOf("this.requestUpdate()");
  const focusAt = open.indexOf("_focusFirst()");
  assert.ok(assignAt >= 0, "open() assigns _choice from the preselect (S62)");
  assert.ok(
    updateAt > assignAt,
    "open() requests a render after assigning the plain field (Antigravity L338@1a2e6c69)",
  );
  assert.ok(focusAt > updateAt, "the focus step follows the render request (S62)");
  assert.match(open, /_rows\(\)\.some\(/, "the preselect is checked against the rows (MRG-09)");
  assert.match(
    open,
    /row\.kind === preselect\.kind && row\.id === preselect\.id/,
    "the device is matched by kind and id, never by name (D-07)",
  );
  const focus = block(COMPARE_DIALOG, "private _focusFirst()");
  assert.match(focus, /input\[type='radio'\]:checked/, "focus prefers the pre-checked radio (S62)");
  assert.match(
    focus,
    /scrollIntoView\(\{ block: "nearest" \}\)/,
    "the picked row is scrolled into view (S62)",
  );
  assert.ok(!/pg-button/.test(focus), "the submit is never the initial focus (S62)");
  assert.ok(
    !/\.sort\(/.test(COMPARE_DIALOG),
    "the preselect never re-orders or pins the list (MRG-09 ordering)",
  );
  assert.ok(
    !/Nothing is pre-selected/.test(COMPARE_DIALOG),
    "the stale 'Nothing is pre-selected' comment is gone (OpenCode L124@1a2e6c69)",
  );
  assert.match(
    COMPARE_DIALOG,
    /optional `preselect`/,
    "the header names the optional preselect (OpenCode L124@1a2e6c69)",
  );
});

test("the S61 figures table renders both devices' figures with explicit roles and the note (MRG-08)", () => {
  const body = block(CANDIDATE_DETAIL, "private _resemblesBlock(");
  assert.match(body, /<table\b/, "the block holds a real table (S61)");
  assert.match(body, /role="table"/, "the table carries its explicit role (S61 reflow)");
  assert.match(
    body,
    /aria-label=\$\{t\(lang, "resembles\.table_label", \{ device: deviceName \}\)\}/,
    "the table's aria-label is resembles.table_label (S61)",
  );
  assert.match(body, /t\(lang, "resembles\.col_this"\)/, "the this-column header reuses resembles.col_this (S61)");
  assert.match(
    body,
    /t\(lang, "resembles\.col_device_unknown"\)/,
    "the unknown device header reuses resembles.col_device_unknown (E2 partial)",
  );
  assert.match(
    body,
    /t\(lang, "resembles\.device_generic"\)/,
    "the table label uses resembles.device_generic for a null name (E2 partial)",
  );
  assert.match(body, /t\(lang, "profile\.step"\)/, "the step row reuses profile.step (C3)");
  assert.match(body, /t\(lang, "profile\.duration"\)/, "the duration row reuses profile.duration (C3)");
  assert.match(body, /hintFigures\(this\.row, lang\)/, "the cells come from hintFigures (21-03)");
  for (const role of ["rowgroup", "row", "columnheader", "rowheader", "cell"]) {
    assert.match(body, new RegExp(`role="${role}"`), `every table element carries role=${role} (S61 reflow)`);
  }
  assert.match(body, /scope="col"/, "the column headers carry scope=col");
  assert.match(body, /scope="row"/, "the row headers carry scope=row");
  assert.match(body, /aria-hidden="true"/, "the narrow mini-labels are aria-hidden (S61)");
  assert.match(body, /t\(lang, "resembles\.note"\)/, "the note states MRG-09 (S61)");
});

test("the S61 block CSS matches the contract (S61, D-09)", () => {
  const resembles = cssBlock(CANDIDATE_DETAIL, /\.resembles\s*\{/);
  assert.match(resembles, /margin-top:\s*16px/, ".resembles is 16 px below the actions row (S61)");
  assert.match(
    CANDIDATE_DETAIL,
    /\.resembles-actions \{\s*display:\s*flex;[\s\S]*?gap:\s*8px;[\s\S]*?margin-top:\s*8px;/,
    "the buttons sit 8 px below the notice and 8 px apart (S61)",
  );
  const table = cssBlock(CANDIDATE_DETAIL, /\.resembles-table\s*\{/);
  assert.match(table, /border-collapse:\s*collapse/, "the table collapses its borders (S61)");
  assert.match(table, /width:\s*100%/, "the table fills the notice text width (S61)");
  assert.match(table, /tabular-nums/, "the table uses tabular-nums (S61)");
  const value = cssBlock(CANDIDATE_DETAIL, /\.resembles-table \.value\s*\{/);
  assert.match(value, /text-align:\s*end/, "value cells are end-aligned (S61)");
  assert.match(value, /white-space:\s*nowrap/, "value cells never wrap (S61)");
  const narrow = cssBlock(CANDIDATE_DETAIL, /@container \(max-width:\s*539px\)/);
  assert.match(
    narrow,
    /\.resembles-table[\s\S]*display:\s*block/,
    "the table reflows to blocks below 540 container width (S61)",
  );
  assert.match(
    narrow,
    /thead[\s\S]*clip-path:\s*inset\(50%\)/,
    "the header row is visually hidden but kept for assistive technology (S61)",
  );
  assert.match(narrow, /\.mini[\s\S]*display:\s*inline/, "the mini-labels show in the narrow reflow (S61)");
  const stack = cssBlock(CANDIDATE_DETAIL, /@container \(max-width:\s*599px\)/);
  assert.match(
    stack,
    /\.resembles-actions[\s\S]*flex-direction:\s*column/,
    "the buttons stack full width below 600 container width (S61)",
  );
  const fc = cssBlock(CANDIDATE_DETAIL, /@media \(forced-colors: active\)/);
  assert.match(fc, /CanvasText/, "forced colours reasserts the table hairlines to CanvasText (S61)");
});

test("the hint block shows Merge only when canMerge, keeping Confirm the only filled action (S61, MRG-09)", () => {
  const body = block(CANDIDATE_DETAIL, "private _resemblesBlock(");
  assert.match(body, /data-action="resembles-merge"/, "the Merge button is a hint action (S61)");
  assert.match(body, /_emitAction\("merge-resembles"\)/, "Merge emits merge-resembles (S62)");
  assert.match(body, /hint\.canMerge/, "the Merge button is gated on canMerge (S61)");
  assert.ok(!/variant="filled"/.test(body), "the hint block never holds a filled button (MRG-09)");
  assert.ok(!/danger/.test(body), "the hint block never holds a danger control (S61)");
  const confirmAt = CANDIDATE_DETAIL.indexOf('data-action="confirm"');
  const renameAt = CANDIDATE_DETAIL.indexOf('data-action="rename"');
  assert.ok(confirmAt >= 0 && renameAt > confirmAt, "Confirm stays the first action button (S61)");
});

test("the merge-into-device picker takes an optional preselect by uuid (S62)", () => {
  assert.match(
    MERGE_DEVICE_DIALOG,
    /preselect: \{ attribute: false \}/,
    "preselect is a non-attribute property (S62)",
  );
  assert.match(
    MERGE_DEVICE_DIALOG,
    /declare preselect: string \| null;/,
    "preselect is a uuid string | null (S62)",
  );
  const open = block(MERGE_DEVICE_DIALOG, "open(): void {");
  const assignAt = open.indexOf("this._pick =");
  const updateAt = open.indexOf("this.requestUpdate()");
  assert.ok(assignAt >= 0, "open() assigns _pick (S62)");
  assert.ok(
    updateAt > assignAt,
    "open() requests a render after assigning the plain field (Antigravity L338@1a2e6c69)",
  );
  assert.match(open, /\.find\([\s\S]*?uuid === this\.preselect/, "the pick matches by uuid (MRG-09)");
  const focus = block(MERGE_DEVICE_DIALOG, "private _focusFirst()");
  assert.match(focus, /input\[type='radio'\]:checked/, "focus prefers the pre-checked radio (S62)");
  assert.match(
    focus,
    /scrollIntoView\(\{ block: "nearest" \}\)/,
    "the picked row is scrolled into view (S62)",
  );
  assert.match(
    MERGE_DEVICE_DIALOG,
    /this\._pick === null[\s\S]*?t\(lang, "mrg\.cand\.none_selected"\)/,
    "the none_selected hint hides once a pick exists (S62)",
  );
  assert.ok(
    !/Nothing is pre-selected/.test(MERGE_DEVICE_DIALOG),
    "the stale 'Nothing is pre-selected' comment is gone (OpenCode L124@1a2e6c69)",
  );
  assert.match(
    MERGE_DEVICE_DIALOG,
    /optional `preselect`/,
    "the header names the optional preselect (OpenCode L124@1a2e6c69)",
  );
});

test("the candidate detail moves focus to its heading when a read removes a focused hint button (S63, E5)", () => {
  const willUpdate = block(CANDIDATE_DETAIL, "protected willUpdate()");
  assert.match(
    willUpdate,
    /activeElement/,
    "willUpdate reads the focused element before the DOM changes (Antigravity L344@1a2e6c69)",
  );
  assert.match(willUpdate, /data-action/, "the check reads the hint button's data-action");
  assert.match(willUpdate, /resembles-/, "the check is for a hint button (Antigravity L344@1a2e6c69)");
  const updated = block(CANDIDATE_DETAIL, "protected updated()");
  assert.ok(
    !/activeElement/.test(updated),
    "updated() must not read activeElement (the node is already detached; Antigravity L344@1a2e6c69)",
  );
  assert.match(updated, /kind === "none"/, "focus moves only when the hint is gone (E5 empty)");
  assert.match(updated, /querySelector\("h2"\)/, "focus lands on the detail heading (S63)");
  // WR-05: the Merge button can be removed on its own (the hinted device drops
  // out of mergeTargets while the hint stays), so focus recovery also covers it.
  assert.match(willUpdate, /_focusedHintAction/, "willUpdate records which hint button had focus");
  assert.match(
    updated,
    /focusedAction === "resembles-merge" && !hint\.canMerge/,
    "a removed Merge button recovers focus too (WR-05)",
  );
  assert.match(
    updated,
    /this\.row \? hintView\(this\.row, this\.mergeTargets \?\? \[\]\) : null/,
    "a cleared row is guarded, not dereferenced (WR-04, WR-05)",
  );
  assert.match(
    CANDIDATE_DETAIL,
    /<h2 class="name pg-display" tabindex="-1">/,
    "the heading is focusable programmatically (S63)",
  );
});

// --- Phase 22: device versions, roll back, rename (S79/S80; SET-08/09) ------

test("pg-rollback-dialog is the S79 confirm with the safe Keep current version default (S79)", () => {
  assert.match(
    ROLLBACK_DIALOG,
    /if \(!customElements\.get\("pg-rollback-dialog"\)\)/,
    "the rollback dialog carries the customElements guard",
  );
  assert.match(ROLLBACK_DIALOG, /extends PgDialog/, "the rollback dialog extends PgDialog");
  assert.match(
    ROLLBACK_DIALOG,
    /protected cancelVariant\(\): ButtonVariant \{\s*return "outlined";\s*\}/,
    "the cancel is outlined (S79 footer)",
  );
  assert.match(
    ROLLBACK_DIALOG,
    /protected cancelLabelKey\(\): StringKey \{\s*return "dev\.rollback\.keep";\s*\}/,
    "the cancel is Keep current version (S79 footer)",
  );
  assert.match(
    ROLLBACK_DIALOG,
    /t\(this\.lang, this\.pending \? "dev\.rollback\.pending" : "dev\.rollback\.cta"\)/,
    "the submit reads dev.rollback.cta, dev.rollback.pending in flight (S79)",
  );
  assert.match(ROLLBACK_DIALOG, /"dev\.rollback\.body"/, "the body names the version (S79)");
  assert.match(
    ROLLBACK_DIALOG,
    /querySelector\(\s*"\.footer pg-button",?\s*\)/,
    "the initial focus is the footer cancel (the safe default)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      ROLLBACK_DIALOG,
    ),
    "the rollback dialog must use Lit text bindings only (T-22-07)",
  );
});

test("pg-device-versions-card is the S79 ARIA table that emits pg-rollback-open (S79, D-22)", () => {
  assert.match(
    VERSIONS_CARD,
    /if \(!customElements\.get\("pg-device-versions-card"\)\)/,
    "the versions card carries the customElements guard",
  );
  assert.match(VERSIONS_CARD, /versionsView\(/, "the card reads the pure versionsView (D-22)");
  assert.match(VERSIONS_CARD, /role="table"/, "the versions list is a semantic table (S79)");
  assert.match(VERSIONS_CARD, /role="columnheader"/, "the table carries columnheaders (S79)");
  assert.match(VERSIONS_CARD, /"dev\.versions\.heading"/, "the heading key renders (S79)");
  assert.match(VERSIONS_CARD, /"dev\.versions\.lead"/, "the lead key renders (S79)");
  assert.match(VERSIONS_CARD, /"dev\.versions\.rollback"/, "the Roll back… label renders (S79)");
  assert.match(VERSIONS_CARD, /"dev\.versions\.only_one"/, "the only-one sentence renders (S79)");
  assert.match(VERSIONS_CARD, /focusHeading/, "the card exposes its heading focus (S79)");
  assert.match(
    VERSIONS_CARD,
    /new CustomEvent\("pg-rollback-open", \{\s*detail: \{ v, undoes_merge: undoesMerge \},/,
    "the card emits pg-rollback-open with { v, undoes_merge } (S79)",
  );
  assert.ok(
    !/(?<![\w$])(innerHTML|outerHTML|insertAdjacentHTML|unsafeHTML|unsafeSVG)\b/.test(
      VERSIONS_CARD,
    ),
    "the versions card must use Lit text bindings only (T-22-07)",
  );
});

test("the device detail mounts the Versions card after Drift (S79)", () => {
  assert.match(DEVICE_DETAIL, /pg-device-versions-card/, "the detail renders the card (S79)");
  assert.match(DEVICE_DETAIL, /focusVersionsHeading/, "the detail forwards the heading focus (S79)");
  const driftAt = DEVICE_DETAIL.indexOf("<pg-drift");
  const cardAt = DEVICE_DETAIL.indexOf("<pg-device-versions-card");
  assert.ok(cardAt > driftAt, "the versions card sits after Drift (S79)");
});

test("the panel rolls a device back through rollbackDevice (S79, SET-08)", () => {
  assert.match(PANEL_SRC, /_onRollbackOpen/, "the rollback open handler exists (S79)");
  assert.match(
    PANEL_SRC,
    /@pg-rollback-open=\$\{this\._onRollbackOpen\}/,
    "the panel binds pg-rollback-open (S79)",
  );
  assert.match(PANEL_SRC, /rollbackDevice\(this\.hass/, "submit calls rollbackDevice (S79)");
  assert.match(
    PANEL_SRC,
    /rollbackSubmitOutcome\(result\)/,
    "the rollback submission uses the pure rollbackSubmitOutcome reducer (S79)",
  );
  assert.match(PANEL_SRC, /pg-rollback-dialog/, "the panel renders the rollback dialog (S79)");
});

test("the roll-back dialog shows the merge note only for an undoes_merge row (S79 partial)", () => {
  assert.match(
    ROLLBACK_DIALOG,
    /"dev\.rollback\.merge_note"/,
    "the merge note key renders (S79)",
  );
  assert.match(
    ROLLBACK_DIALOG,
    /this\.undoesMerge\s*\?[\s\S]*merge-note/,
    "the merge note appears only when undoesMerge is true (S79 partial)",
  );
});

test("the Versions card names its disabled rows and flags a single version (S79)", () => {
  assert.match(VERSIONS_CARD, /ariaLabel=\$\{ariaLabel\}/, "each row sets its reason aria-label (S79)");
  assert.match(VERSIONS_CARD, /row\.ariaKey/, "the aria key comes from the pure view (S79)");
  assert.match(VERSIONS_CARD, /row\.stateKey/, "the state key comes from the pure view (S79)");
  assert.match(VERSIONS_CARD, /pg-chip/, "the state chip renders (S79)");
  // Offline and in-flight both disable every row's button.
  assert.match(VERSIONS_CARD, /this\.disabled \|\| this\.offline/, "offline/in-flight disables all rows (S79)");
});

test("the panel shows the S79 stale banner with the reload action (S79, D-17)", () => {
  assert.match(PANEL_SRC, /"dev\.versions\.stale"/, "the stale-versions banner text renders (S79)");
  assert.match(PANEL_SRC, /class="dev-versions-stale"/, "the banner carries its own class (S79)");
  assert.match(
    PANEL_SRC,
    /_renderVersionsStale[\s\S]*?"banner\.prop_stale_action"/,
    "the stale banner uses the shipped Reload device action (S79)",
  );
  assert.match(PANEL_SRC, /_focusRollbackBanner/, "the stale banner's action is focused (S79 conflict)");
});

test("the device detail adds the S80 Rename… header action, disabled without name_expect (S80, D-18, D-27)", () => {
  assert.match(DEVICE_DETAIL, /data-action="rename-device"/, "the fourth header action exists (S80)");
  assert.match(DEVICE_DETAIL, /"dev\.rename\.open"/, "the button is Rename… (S80)");
  assert.match(
    DEVICE_DETAIL,
    /this\.disabled \|\| this\.offline \|\| !this\.nameExpect/,
    "Rename… is disabled while offline, in flight or without name_expect (S80)",
  );
  assert.match(DEVICE_DETAIL, /nameExpect: \{ attribute: false \}/, "the detail carries name_expect (D-27)");
  assert.match(
    DEVICE_DETAIL,
    /new CustomEvent\("pg-device-rename-open", \{ bubbles: true, composed: true \}\)/,
    "the button emits pg-device-rename-open (S80)",
  );
  assert.match(DEVICE_DETAIL, /focusRenameOpen/, "the detail exposes the Rename… focus (S80)");
});

test("the panel renames a device through renameDevice with its own dialog (S80, D-27)", () => {
  assert.match(PANEL_SRC, /_onDeviceRenameOpen/, "the rename open handler exists (S80)");
  assert.match(
    PANEL_SRC,
    /@pg-device-rename-open=\$\{this\._onDeviceRenameOpen\}/,
    "the panel binds pg-device-rename-open (S80)",
  );
  assert.match(PANEL_SRC, /renameDevice\(this\.hass/, "submit calls renameDevice (SET-09)");
  assert.match(
    PANEL_SRC,
    /renameSubmitOutcome\(result\)/,
    "the rename submission uses the pure renameSubmitOutcome reducer (S80)",
  );
  assert.match(PANEL_SRC, /class="device-rename"/, "the panel renders a second pg-rename-dialog (S80)");
  assert.match(PANEL_SRC, /"dev\.rename\.title"/, "the device dialog heading is dev.rename.title (S80)");
  assert.match(PANEL_SRC, /"dev\.rename\.stale"/, "conflict shows the dev.rename.stale banner (D-27)");
  assert.match(PANEL_SRC, /class="dev-rename-stale"/, "the stale banner carries its own class (S80)");
  assert.match(PANEL_SRC, /_focusRenameBanner/, "the stale banner's action is focused (S80 conflict)");
  // The candidate dialog lookup stays class-qualified, so it still finds the
  // candidate instance beside the device one (review L100@8bd6713e).
  assert.match(
    PANEL_SRC,
    /querySelector\("pg-rename-dialog:not\(\.device-rename\)"\)/,
    "the candidate rename lookup excludes the device dialog (S80)",
  );
  // The two dialogs own their own submit listeners (no shared tag-wide dispatch).
  assert.match(
    PANEL_SRC,
    /class="device-rename"[\s\S]*?@pg-submit=\$\{this\._onDeviceRenameSubmit\}/,
    "the device dialog binds only its own submit handler (review L100@8bd6713e)",
  );
});



