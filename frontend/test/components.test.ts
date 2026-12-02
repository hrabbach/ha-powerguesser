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
  // still holds focus) must not start the 5 s timer: no new mouseenter/focusin
  // fires, so it would auto-dismiss while still paused. The gate waits for
  // mouseleave/focusout to resume via _resume() (review !24).
  const body = block(TOAST, "show(text: string)");
  assert.match(
    body,
    /if \(!this\._hovered && !this\._focused\) \{\s*this\._start\(\);\s*\}/,
    "show() must gate _start() on both pause flags (review !24)",
  );
  assert.match(body, /this\._remaining = TOAST_MS;/, "show() resets the remaining time");
  assert.match(body, /this\.requestUpdate\(\)/, "show() still schedules a render");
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

test("the runs table collapses its expansion when the occurrences change", () => {
  // `_expanded` must be reactive, and the element is reused across selection
  // changes, so an expanded table must not leak to the next candidate (review !24).
  assert.match(
    RUNS_TABLE,
    /_expanded:\s*\{\s*state:\s*true\s*\}/,
    "pg-runs-table must declare _expanded reactive, not a manual requestUpdate (review !24)",
  );
  assert.match(
    RUNS_TABLE,
    /willUpdate\(changed[\s\S]*?changed\.has\("occurrences"\)[\s\S]*?this\._expanded = false;/,
    "willUpdate must reset _expanded when occurrences change (review !24)",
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
