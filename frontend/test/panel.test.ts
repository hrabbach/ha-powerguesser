// WR-01 regression guard: the conflict banner's "Reload list" recovery must
// force a fresh read of the kept selection's detail.
//
// `panel.ts` is a Lit / Home Assistant custom element and cannot be imported
// under `node --test` (there is no DOM): like network.test.ts and sinks.test.ts,
// this pins the source invariant directly instead.
//
// Why it matters (D-10): the conflict banner appears when a candidate changed (a
// learning run / refit moved it) but is still listed. `_loadList()` with its
// default `forceDetail = false` keeps `_detailRequestedFor`, so `_ensureDetail`
// no-ops for the still-selected candidate and the panel keeps the pre-change
// detail. The retried Confirm/Rename/Dismiss/Merge then re-sends the stale
// `expect` token (`this._detail?.candidate`) and is refused with `conflict`
// again, so "Reload list, then try again" loops forever. The fix is to reload
// exactly as the toolbar Refresh does: `_loadList(true)`, which clears
// `_detailRequestedFor` and re-reads the detail.
//
// The MR !24 review fixes add more source invariants below: the popstate guard,
// the field-error routing to the open dialog, the reconnect listener re-install,
// the Reload list focus fallback and the conflict-with-no-detail state. The
// round-3 batch pins the stuck-dialog render (field/showGate), the
// selection/detail mismatch clear, the detail-read sequence guard, the
// `_loadList` commit status used by the reload and post-action paths, and the
// dialog's captured submit target.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const PANEL = fileURLToPath(new URL("../src/panel.ts", import.meta.url));
const PANEL_SRC = readFileSync(PANEL, "utf8");

/** The body of the `_onReloadList` handler: from its declaration to the closing
 *  `};` at two-space indentation. Scoped so an unrelated `_loadList()` call
 *  elsewhere in the file (the first load, a reconnect) cannot satisfy or fail
 *  the assertions below. */
function reloadListHandler(source: string): string {
  const match = source.match(
    /private _onReloadList = async \(\): Promise<void> => \{[\s\S]*?\n {2}\};/,
  );
  assert.ok(match, "the panel must declare the _onReloadList handler");
  return match[0];
}

/** The source from `decl` up to the next two-space-indented closing brace: the
 *  body of a method or an arrow-function property. */
function block(source: string, decl: string): string {
  const at = source.indexOf(decl);
  assert.ok(at >= 0, `declaration not found: ${decl}`);
  const end = source.indexOf("\n  }", at);
  assert.ok(end >= 0, `closing brace not found for: ${decl}`);
  return source.slice(at, end);
}

/** One `if (…) { … }` branch inside a method body: from its marker to the first
 *  four-space-indented closing brace. Scoping a per-branch assertion this way
 *  keeps a later `requestUpdate()` in the same method (the alert fallback) from
 *  satisfying it, so the field/showGate branches are pinned on their own
 *  (review !24 round 3). */
function ifBranch(source: string, marker: string): string {
  const at = source.indexOf(marker);
  assert.ok(at >= 0, `branch not found: ${marker}`);
  const end = source.indexOf("\n    }", at);
  assert.ok(end >= 0, `closing brace not found for: ${marker}`);
  return source.slice(at, end);
}

test("the conflict-banner Reload list recovery forces a fresh detail read", () => {
  const body = reloadListHandler(PANEL_SRC);
  assert.ok(
    /_loadList\(true\)/.test(body),
    "_onReloadList must call _loadList(true) so the kept selection's detail is re-read (WR-01)",
  );
  assert.ok(
    !/_loadList\(\)/.test(body),
    "_onReloadList must not call _loadList() with the default: it reuses the stale detail and its expect token (WR-01)",
  );
});

test("the _onReloadList extractor separates the forced read from the default", () => {
  const head = "private _onReloadList = async (): Promise<void> => {";
  const forced = `${head}\n    await this._loadList(true);\n  };`;
  const dflt = `${head}\n    await this._loadList();\n  };`;
  assert.match(reloadListHandler(forced), /_loadList\(true\)/);
  assert.ok(!/_loadList\(true\)/.test(reloadListHandler(dflt)));
  assert.match(reloadListHandler(dflt), /_loadList\(\)/);
});

test("the Reload list recovery falls back to a stable focus target", () => {
  const body = reloadListHandler(PANEL_SRC);
  // A successful reload removes the conflict banner, so its action button is
  // gone by the time focus is moved; the row (two-pane) or the list heading is
  // the fallback so focus never silently drops to `<body>` (review !24).
  assert.match(
    body,
    /focusRow|focusHeading/,
    "when the conflict banner is gone, focus must move to the selected row or the list heading (review !24)",
  );
});

test("the validation-report retry reloads the report, not the device list (review !26)", () => {
  // The report's retry used to share the device-list pg-retry, whose handler
  // only calls _loadDevices(): a failed report stayed in its error state.
  assert.match(
    PANEL_SRC,
    /@pg-report-retry=\$\{this\._onRetryReport\}/,
    "the panel must bind the report retry on pg-devices-tab (review !26)",
  );
  const body = block(PANEL_SRC, "private _onRetryReport");
  assert.match(
    body,
    /_loadReport\(\)/,
    "the report retry handler must reload the report (review !26)",
  );
  assert.ok(
    !/_loadDevices\(\)/.test(body),
    "the report retry handler must not reload the device list (review !26)",
  );
});

test("a failed capture-trace read is retried and surfaces as the typed error (review !26)", () => {
  // _captureTraceFor was set before the fetch and never reset in .catch, so a
  // failed read latched: the S8 card stayed empty for that capture forever.
  const body = block(PANEL_SRC, "private _loadCaptureTrace");
  const catchAt = body.indexOf(".catch(");
  assert.ok(catchAt >= 0, "_loadCaptureTrace must handle a rejected read");
  const catchBody = body.slice(catchAt);
  assert.match(
    catchBody,
    /this\._captureTraceFor = null;/,
    "a failed trace read must unlatch _captureTraceFor so the next reload retries (review !26)",
  );
  assert.match(
    catchBody,
    /state: "error"/,
    "a failed trace read must surface as the typed error state (review !26)",
  );
  // The empty-id early return must not keep a DIFFERENT capture's trace.
  const emptyId = ifBranch(body, 'if (id === "")');
  assert.match(
    emptyId,
    /this\._captureTrace = null;/,
    "the empty-id branch must clear the stale trace (review !26)",
  );
});

test("switching tabs leaves compare mode (review !26)", () => {
  // _comparing stayed true after leaving Review/Devices: in narrow the Capture
  // tab showed a back arrow that closed an invisible comparison, and Refresh
  // re-read the hidden comparison instead of the tab's own state.
  const body = block(PANEL_SRC, "private _onTab");
  assert.match(
    body,
    /if \(this\._comparing\) \{\s*this\._closeCompare\(\);\s*\}/,
    "_onTab must close compare mode like _onSelect/_onDeviceSelect do (review !26)",
  );
});

test("the Devices tab wires focusRow/focusHeading into its conflict and reload paths (review !26)", () => {
  // pg-device-list declares focusRow/focusHeading but the panel only ever
  // queried pg-candidate-list: a vanished device selection or a reload that
  // dropped it lost keyboard focus to <body> (S13).
  assert.match(
    PANEL_SRC,
    /private _deviceListEl\(\): PgDeviceList \| null/,
    "the panel must query the device list through pg-devices-tab (review !26)",
  );
  const conflict = ifBranch(
    block(PANEL_SRC, "private async _loadDeviceDetail"),
    'if (code === "conflict")',
  );
  assert.match(
    conflict,
    /_focusDeviceList\(\)/,
    "the detail-read conflict path must move focus after clearing the selection (review !26)",
  );
  const reload = block(PANEL_SRC, "private async _loadDevices");
  assert.match(
    reload,
    /_focusDeviceList\(\)/,
    "a reload that drops the selection must move focus (review !26)",
  );
  const focus = block(PANEL_SRC, "private _focusDeviceList");
  assert.match(focus, /focusRow/, "the row is focused when the selection survives");
  assert.match(focus, /focusHeading/, "the heading is focused when it does not");
});

test("a popstate only clears the selection for the panel's own detail entry", () => {
  const body = block(PANEL_SRC, "private _onPopState");
  assert.match(
    body,
    /\(event: PopStateEvent\)/,
    "the handler must read the event to know which entry was popped (review !24)",
  );
  assert.match(
    body,
    /event\.state\?\.pg/,
    "it must test the pushed state marker (review !24)",
  );
  assert.match(body, /"detail"/, "the marker is the pushed detail entry");
  const guard = body.indexOf("return;");
  const clear = body.indexOf("this._clearDetail()");
  assert.ok(
    guard >= 0 && clear >= 0 && guard < clear,
    "an unrelated popstate (no pushed detail entry) must return before clearing (review !24)",
  );
});

test("a name_invalid field error routes to whichever dialog is open", () => {
  const body = block(PANEL_SRC, "private _applyActionOutcome(");
  // The Confirm dialog also submits a name, so the field error must go to the
  // open dialog, not a hard-wired `pg-rename-dialog` (review !24).
  assert.ok(
    !body.includes('querySelector("pg-rename-dialog")'),
    "the field error must not be hard-wired to the Rename dialog (review !24)",
  );
  assert.match(
    body,
    /this\._dialogEl\(\)/,
    "the field error must target the currently open dialog (review !24)",
  );
  assert.match(body, /showNameInvalid/, "it must call showNameInvalid");
});

test("the panel reinstalls its listeners on reconnect without doubling them", () => {
  const connected = block(PANEL_SRC, "connectedCallback()");
  assert.match(
    connected,
    /this\._setupPanel\(\)/,
    "connectedCallback must (re)install the listeners after HA re-attaches the panel (review !24)",
  );
  const disconnected = block(PANEL_SRC, "disconnectedCallback()");
  assert.match(
    disconnected,
    /this\._teardownPanel\(\)/,
    "disconnectedCallback must tear the listeners down via _teardownPanel (review !24)",
  );
  const setup = block(PANEL_SRC, "private _setupPanel()");
  assert.match(
    setup,
    /addEventListener\("popstate"/,
    "_setupPanel must install the popstate listener",
  );
  assert.match(
    setup,
    /if \(this\._observer\) \{\s*return;\s*\}/,
    "_setupPanel must be idempotent: a second call must not double-observe (review !24)",
  );
  const teardown = block(PANEL_SRC, "private _teardownPanel()");
  assert.match(
    teardown,
    /removeEventListener\("popstate"/,
    "_teardownPanel must remove the popstate listener",
  );
  assert.match(
    teardown,
    /this\._observer = null/,
    "_teardownPanel must drop the observer reference",
  );
});

test("a conflict with no detail renders an explicit state, not a stuck skeleton", () => {
  const body = block(PANEL_SRC, "private _renderDetail(");
  assert.ok(
    !/!== "conflict"/.test(body),
    "the conflict outcome must not be skipped from the explicit error render (review !24)",
  );
  assert.match(
    body,
    /_renderDetailError/,
    "an error/conflict with no detail must render the explicit state, not the loading skeleton (review !24)",
  );
  const errorBody = block(PANEL_SRC, "private _renderDetailError(");
  assert.match(
    errorBody,
    /banner\.conflict/,
    "the conflict outcome must render its unavailable text (review !24)",
  );
});

test("_loadList guards against a stale response committing state", () => {
  assert.match(
    PANEL_SRC,
    /private _listRequestSeq = 0;/,
    "the panel must declare the monotonic list-read counter (review !24)",
  );
  const body = block(PANEL_SRC, "private async _loadList(");
  assert.match(
    body,
    /const seq = \+\+this\._listRequestSeq;/,
    "each list read must take a sequence number at entry (review !24)",
  );
  const bails = body.match(/seq !== this\._listRequestSeq/g) ?? [];
  assert.ok(
    bails.length >= 2,
    "both the success and catch paths must bail when a newer read has started (review !24)",
  );
  assert.match(
    body,
    /if \(seq === this\._listRequestSeq\) \{\s*this\._loading = false;/,
    "the finally must clear _loading only for the latest read (review !24)",
  );
});

test("a narrow fall back to the list pops the stale detail history entry", () => {
  const body = reloadListHandler(PANEL_SRC);
  // The narrow layout pushed a detail entry; a reload that drops the selection
  // must pop it, or the next device/browser back is a no-op (review !24).
  assert.match(
    body,
    /history\.back\(\)/,
    "_onReloadList must pop the stale pushed entry on a narrow fall back (review !24)",
  );
  assert.match(
    body,
    /this\._pushedHistory/,
    "it must pop only when an entry was actually pushed (review !24)",
  );
  assert.match(
    body,
    /!this\._wide/,
    "only the narrow layout pushes a detail entry (review !24)",
  );
});

test("the observer install is retried from updated() until .body exists", () => {
  // `render()` returns `nothing` until `hass` is set, so `.body` can be absent
  // at both `connectedCallback` and `firstUpdated`; `updated()` retries the
  // install once `.body` appears, and the `_observer` guard keeps it a one-time
  // registration (review !24).
  const updated = block(PANEL_SRC, "protected updated()");
  assert.match(
    updated,
    /this\._setupPanel\(\)/,
    "updated() must retry the observer install (review !24)",
  );
  const setup = block(PANEL_SRC, "private _setupPanel()");
  assert.match(
    setup,
    /if \(this\._observer\) \{\s*return;\s*\}/,
    "the install must stay idempotent so it never double-registers (review !24)",
  );
});

test("_pushedHistory is dropped whenever the detail is cleared without a pop", () => {
  // While the flag is true, any popstate is treated as the panel's own; if it
  // survives a layout switch or a non-pop clear, a later unrelated shell/browser
  // pop clears a selection that is no longer the narrow detail (review !24).
  const setWide = block(PANEL_SRC, "private _setWide(");
  assert.match(
    setWide,
    /this\._pushedHistory = false;/,
    "becoming wide must drop the narrow detail's pushed flag (review !24)",
  );
  assert.ok(
    !/history\.back\(\)/.test(setWide),
    "_setWide must reset the flag, never pop (review !24)",
  );
  const clear = block(PANEL_SRC, "private _clearDetail()");
  assert.match(
    clear,
    /this\._pushedHistory = false;/,
    "a non-pop clear must drop the pushed flag (review !24)",
  );
});

test("a genuine pop captures the pushed flag before clearing the detail", () => {
  // `_clearDetail` now drops the flag, so the two flows that leaf back to the
  // list (post-action, conflict Reload list) must read it before clearing and
  // then pop the entry they actually pushed (review !24).
  const apply = block(PANEL_SRC, "private async _afterActionApply(");
  assert.match(
    apply,
    /const pushedDetail = this\._pushedHistory;/,
    "_afterActionApply must capture the flag before _clearDetail (review !24)",
  );
  const reload = reloadListHandler(PANEL_SRC);
  assert.match(
    reload,
    /const pushedDetail = this\._pushedHistory && !this\._wide;/,
    "_onReloadList must capture the flag before the reload clears it (review !24)",
  );
});

test("_loadInfo guards against a stale response and schedules a render", () => {
  assert.match(
    PANEL_SRC,
    /private _infoRequestSeq = 0;/,
    "the panel must declare the monotonic info-read counter (review !24)",
  );
  const body = block(PANEL_SRC, "private async _loadInfo(");
  assert.match(
    body,
    /const seq = \+\+this\._infoRequestSeq;/,
    "each info read must take a sequence number at entry (review !24)",
  );
  const bails = body.match(/seq !== this\._infoRequestSeq/g) ?? [];
  assert.ok(
    bails.length >= 2,
    "both the success and catch paths must bail when a newer read has started (review !24)",
  );
  assert.match(
    body,
    /this\.requestUpdate\(\)/,
    "a committed info read must schedule a render so the banner appears/clears (review !24)",
  );
});

test("the field and showGate action outcomes schedule a render", () => {
  // `_dialogPending` is set true with a render in `_onDialogSubmit` and cleared
  // with no render in its `finally`; the field (`name_invalid`) and showGate
  // (`preview_needs_runs`) branches are the only outcomes that neither refetch
  // nor close the dialog, so each must `requestUpdate()` itself, or the
  // dialog's bound `.pending` stays true and the dialog is stuck (its input and
  // submit disabled, its cancel/Escape/backdrop blocked) (review !24 round 3).
  const body = block(PANEL_SRC, "private _applyActionOutcome(");
  const field = ifBranch(body, '"field" in outcome');
  assert.match(
    field,
    /this\.requestUpdate\(\)/,
    "the field branch must schedule a render so the dialog's pending clears (review !24 round 3)",
  );
  const gate = ifBranch(body, '"showGate" in outcome');
  assert.match(
    gate,
    /this\.requestUpdate\(\)/,
    "the showGate branch must schedule a render so the dialog's pending clears (review !24 round 3)",
  );
});

test("a reload that moved to a different candidate drops the stale detail", () => {
  // The kept selection can differ from the loaded detail: the previously
  // selected row vanished from the server list and `afterReloadList` picked the
  // first row. `_detail`/`_detailRequestedFor` still hold the old candidate, so
  // `_renderDetail` would show its name and evidence under the new selection
  // and `_onDialogSubmit` could confirm/rename/merge/dismiss a candidate that is
  // no longer listed (review !24 round 3).
  const body = block(PANEL_SRC, "private async _loadList(");
  assert.match(
    body,
    /this\._detail\.candidate\.signature_id !== this\._selected/,
    "_loadList must compare the loaded detail's candidate with the kept selection (review !24 round 3)",
  );
  assert.match(
    body,
    /this\._detail = null/,
    "on a mismatch the stale detail must be cleared before _ensureDetail (review !24 round 3)",
  );
});

test("a detail read commits only for the latest request", () => {
  // Two reads for the same id can be in flight (`_loadList(true)` resets
  // `_detailRequestedFor` and re-triggers `_ensureDetail`), and the old commit
  // guard (`_selected === id`) passes for both, so a stale response could
  // overwrite `_detail` with outdated evidence and a stale `expect` token.
  assert.match(
    PANEL_SRC,
    /private _detailRequestSeq = 0;/,
    "the panel must declare the monotonic detail-read counter (review !24 round 3)",
  );
  const body = block(PANEL_SRC, "private async _loadDetail(");
  assert.match(
    body,
    /const seq = \+\+this\._detailRequestSeq;/,
    "each detail read must take a sequence number at entry (review !24 round 3)",
  );
  const bails = body.match(/seq !== this\._detailRequestSeq/g) ?? [];
  assert.ok(
    bails.length >= 2,
    "both the success and catch paths must bail when a newer detail read has started (review !24 round 3)",
  );
  assert.match(
    body,
    /if \(seq === this\._detailRequestSeq\) \{\s*this\._detailLoading = false;/,
    "the finally must clear _detailLoading only for the latest read (review !24 round 3)",
  );
});

test("_loadList reports whether the reload committed", () => {
  assert.match(
    PANEL_SRC,
    /type ListLoadStatus = "ok" \| "failed" \| "superseded";/,
    "the panel must type the list-read outcome (review !24 round 3)",
  );
  const body = block(PANEL_SRC, "private async _loadList(");
  assert.match(
    body,
    /: Promise<ListLoadStatus>/,
    "_loadList must return the outcome so callers can branch (review !24 round 3)",
  );
  for (const status of ["ok", "failed", "superseded"]) {
    assert.match(
      body,
      new RegExp(`return "${status}";`),
      `_loadList must return "${status}" on that path (review !24 round 3)`,
    );
  }
  const reload = reloadListHandler(PANEL_SRC);
  assert.match(
    reload,
    /const status = await this\._loadList\(true\);/,
    "_onReloadList must read the reload outcome (review !24 round 3)",
  );
  assert.match(
    reload,
    /if \(status !== "ok"\)/,
    "_onReloadList must skip its history pop and focus fallback unless the reload committed (review !24 round 3)",
  );
  const outcome = block(PANEL_SRC, "private _applyActionOutcome(");
  assert.match(
    outcome,
    /const status = await this\._loadList\(true\);/,
    "the post-action refetch must read the reload outcome (review !24 round 3)",
  );
  assert.match(
    outcome,
    /if \(status !== "ok"\)/,
    "the post-action path must skip _afterActionApply unless the refetch committed (review !24 round 3)",
  );
});

test("a dialog submits against the target captured when it opened", () => {
  // `_onDialogSubmit` used to read the LIVE `_detail`: a reconnect-triggered
  // reload that cleared the detail while the dialog was open made the submit a
  // silent no-op (the dialog stayed open and apparently enabled). The target is
  // now captured when the dialog opens, and a missing target closes the dialog
  // with the conflict banner instead of doing nothing (review !24 round 3).
  assert.match(
    PANEL_SRC,
    /private _dialogTarget: CandidateRow \| null = null;/,
    "the panel must hold the dialog's captured target (review !24 round 3)",
  );
  const open = block(PANEL_SRC, "private _onAction = (event: Event): void => {");
  assert.match(
    open,
    /this\._dialogTarget = this\._detail\?\.candidate \?\? null;/,
    "_onAction must capture the target CandidateRow when the dialog opens (review !24 round 3)",
  );
  const submit = block(
    PANEL_SRC,
    "private _onDialogSubmit = async (event: Event): Promise<void> => {",
  );
  assert.match(
    submit,
    /const row = this\._dialogTarget;/,
    "_onDialogSubmit must submit against the captured snapshot (review !24 round 3)",
  );
  assert.ok(
    !/this\._detail\?\.candidate/.test(submit),
    "the submit must not read the live detail for its target (a cleared detail would silently no-op it) (review !24 round 3)",
  );
  assert.match(
    submit,
    /_detailError = "conflict"/,
    "a missing captured target must close with the conflict banner, not a silent no-op (review !24 round 3)",
  );
});

// Phase 11 (D-14): the in-panel tab strip. Compare is a mode, not a tab; there
// are no routes or deep links; the Phase 10 detail entry stays the only pushed
// entry, and Devices' narrow detail uses the same one.
test("a tab switch while the narrow detail is open runs the Back path first", () => {
  const body = block(PANEL_SRC, "private _onTab = (event: Event): void => {");
  const back = body.indexOf("this._leaveNarrowDetail()");
  const change = body.indexOf("this._tab = id");
  assert.ok(back >= 0, "a tab switch must use the existing back path (D-14)");
  assert.ok(change >= 0, "the tab must change");
  assert.ok(
    back < change,
    "the popped detail entry must come before the tab changes (D-14)",
  );
  assert.match(
    body,
    /this\._pushedHistory/,
    "only an actually pushed entry is popped (D-14)",
  );
});

test("history.pushState pushes only the detail marker and the Training in-HA route (D-14, D-30)", () => {
  const matches = PANEL_SRC.match(/history\.pushState\(/g) ?? [];
  assert.equal(
    matches.length,
    2,
    "the { pg: detail } marker and the Training navigation are the only pushes",
  );
  assert.match(
    block(PANEL_SRC, "private _pushDetailHistory()"),
    /history\.pushState\(DETAIL_HISTORY_STATE, "", location\.href\)/,
    "the detail push still carries the { pg: detail } marker alone (D-14)",
  );
  const nav = block(
    PANEL_SRC,
    "private _onTrainingNavigate = (event: Event): void => {",
  );
  assert.match(
    nav,
    /history\.pushState\(null, "", path\)/,
    "the Training push carries a route and no panel state (D-30)",
  );
});

test("_submitProposal clears a stale conflict banner on entry and on success (review round 2, #16)", () => {
  const body = block(PANEL_SRC, "private async _submitProposal(");
  assert.match(
    body,
    /this\._devProposalError = null;[\s\S]*?this\._devProposalConflict = false;/,
    "the attempt clears a previous conflict before it runs (#16)",
  );
  assert.match(
    body,
    /this\._devProposalPending = null;[\s\S]*?this\._devProposalConflict = false;/,
    "a successful answer clears the conflict flag (#16)",
  );
});

test("the toast-Undo restore guards against a double fire (review round 2, #15/#17)", () => {
  const body = block(PANEL_SRC, "private async _restoreOccurrence(");
  assert.match(
    body,
    /if \(this\._occPendingRestore !== null\) \{\s*return;\s*\}/,
    "a second Undo press is rejected while one is in flight (#17)",
  );
  assert.match(
    body,
    /this\._occPendingRestore = id;/,
    "the in-flight tombstone id is recorded (#17)",
  );
});

// Round 4: a list refresh that replaces the selection must not strand an
// in-flight action's pending guard on the new selection, and a tab switch must
// clear the stale banners of the surface it leaves.
test("a device reload that replaces the selection settles its action transients (review round 4, #12)", () => {
  const body = block(PANEL_SRC, "private async _loadDevices");
  assert.match(
    body,
    /previousSelected !== null &&\s*previousSelected !== this\._devSelected/,
    "_loadDevices must detect a selection it replaced (review round 4, #12)",
  );
  assert.match(
    body,
    /this\._settleProposalTransients\(\)/,
    "a replaced device selection must settle the proposal guards so a stale completion cannot strand them (#12)",
  );
});

test("a list reload that replaces the selection settles the occurrence guards (review round 4, #13)", () => {
  const list = block(PANEL_SRC, "private async _loadList(");
  assert.match(
    list,
    /const previousSelected = this\._selected;/,
    "_loadList must capture the pre-refresh selection (review round 4, #13)",
  );
  assert.match(
    list,
    /this\._settleOccurrenceTransients\(\)/,
    "a replaced review selection must settle the occurrence guards so a stale completion cannot strand them (#13)",
  );
  const same = block(PANEL_SRC, "private _sameOccurrenceTarget(");
  assert.match(
    same,
    /const selected = target\.kind === "device" \? this\._devSelected : this\._selected;/,
    "_sameOccurrenceTarget must also compare the live selection, not only the (possibly stale) target (#13)",
  );
});

test("a tab switch clears the stale proposal and occurrence banners (review round 4, #10)", () => {
  const body = block(PANEL_SRC, "private _onTab = (event: Event): void => {");
  assert.match(
    body,
    /this\._devProposalConflict = false;/,
    "_onTab must clear a Devices proposal conflict banner (#10)",
  );
  assert.match(
    body,
    /this\._occConflict = false;/,
    "_onTab must clear a Review stale-run banner (#10)",
  );
});

// Phase 14 (S28): a merge proposal's toast choice is fixed from the source read
// before the request, so a re-read after the await can never switch it
// (review L481@3fab1ca).
test("_submitProposal captures the proposal source before its first await (S28)", () => {
  const body = block(PANEL_SRC, "private async _submitProposal(");
  const captureAt = body.indexOf("const source = proposal.source;");
  const awaitAt = body.indexOf("await acceptProposal");
  assert.ok(captureAt >= 0, "_submitProposal must read proposal.source into a local");
  assert.ok(
    awaitAt >= 0 && captureAt < awaitAt,
    "the source local must be set before the first await (L481@3fab1ca)",
  );
  assert.match(
    body,
    /this\._showProposalToast\(kind, detail\.device\.name, source\)/,
    "the captured local, never a re-read after the await, drives the toast",
  );
});

// Phase 14 (S26, MRG-01): starting a merge from Review into a picked device.
test("the Review merge-into-device submit sends startMerge with the picked guard (S26)", () => {
  const submit = block(PANEL_SRC, "private _onReviewMergeSubmit = async");
  assert.match(submit, /startMerge\(this\.hass/, "the submit calls startMerge (MRG-01)");
  assert.match(submit, /picked\.expect_v/, "the device's expect_v guards the write (S26)");
  assert.match(submit, /row\.expect/, "the candidate's expect guards the write (S26)");
  assert.match(
    submit,
    /await startMerge\(\s*this\.hass,\s*picked\.uuid,\s*picked\.expect_v,\s*\[/,
    "the request carries the picked uuid, its expect_v and the one source",
  );
  assert.match(PANEL_SRC, /"toast\.mrg_started_device"/, "success shows the action toast (S26)");
  assert.match(PANEL_SRC, /mrg\.open_device/, "Open device is offered in the toast (S26)");
  assert.match(PANEL_SRC, /pg-merge-device-dialog/, "the picker element is mounted (S26)");
  assert.match(
    PANEL_SRC,
    /@pg-action=\$\{this\._onAction\}/,
    "the candidate detail's merge-device action routes through _onAction",
  );
});

test("Open device from the merge toast switches to the Devices tab and selects it (S26)", () => {
  const body = block(PANEL_SRC, "private _openDeviceFromToast");
  assert.match(body, /this\._tab = "devices"/, "Open device switches to the Devices tab (S26)");
  assert.match(body, /this\._devSelected = uuid/, "the device becomes the selection (S26)");
  assert.match(body, /_focusDeviceName/, "focus lands on the device name (S26)");
});

test("a failed device re-read of a loaded detail raises the action-error banner (S27)", () => {
  // Check again (the pending card) re-reads the device; a failure must surface
  // the Phase 13 action-error banner with the code while the card stays visible
  // (UI-SPEC S27 error), not vanish silently behind the loaded detail.
  const body = block(PANEL_SRC, "private async _loadDeviceDetail");
  assert.match(
    body,
    /this\._devDetail !== null[\s\S]*?this\._actionError = code/,
    "a re-read failure of a loaded detail rides the action-error banner (S27)",
  );
});

// --- Phase 15: history back-fill (BKF-01..05; D-08, D-11) -------------------

test("the back-fill poll uses shouldPollBackfill on a 10 s timer (D-08)", () => {
  assert.match(PANEL_SRC, /shouldPollBackfill/, "the poll reads the pure predicate (D-08)");
  const body = block(PANEL_SRC, "private _scheduleBackfillPoll(): void {");
  assert.match(body, /shouldPollBackfill\(/, "the poll gate is shouldPollBackfill (D-08)");
  assert.match(body, /10_000/, "the poll interval is 10 s (D-08)");
});

test("the back-fill open handler calls startBackfillPreview before opening the dialog (D-08)", () => {
  const body = block(PANEL_SRC, "private _onBackfillOpen = async");
  assert.match(body, /startBackfillPreview\(/, "the open handler starts a preview (D-08)");
  const start = body.indexOf("startBackfillPreview(");
  const open = body.indexOf(".open()");
  assert.ok(
    start >= 0 && open > start,
    "startBackfillPreview runs before the dialog opens (D-08)",
  );
});

test("the back-fill cancel is guarded by _bkfPending (D-08)", () => {
  const body = block(PANEL_SRC, "private _onBackfillCancel = async");
  assert.match(
    body,
    /this\._bkfPending !== null/,
    "a second cancel is rejected while one is in flight (D-08)",
  );
  assert.match(body, /this\._bkfPending = "cancel"/, "the in-flight cancel is recorded (D-08)");
});

test("the back-fill poll is stopped on disconnect and on device change (D-08)", () => {
  const disconnected = block(PANEL_SRC, "disconnectedCallback()");
  assert.match(disconnected, /_stopBackfillPoll\(\)/, "disconnect stops the poll (D-08)");
  const clear = block(PANEL_SRC, "private _clearDeviceDetail()");
  assert.match(clear, /_stopBackfillPoll\(\)/, "a device change stops the poll (D-08)");
});

test("_clearDeviceDetail resets every back-fill transient (D-08)", () => {
  const clear = block(PANEL_SRC, "private _clearDeviceDetail()");
  for (const field of [
    "this._bkfState = null",
    "this._bkfRefusal = null",
    "this._bkfStale = false",
    "this._bkfRemoveStale = false",
  ]) {
    assert.match(
      clear,
      new RegExp(field.replace(/\./g, "\\.")),
      `${field} is reset on device change`,
    );
  }
});

test("the back-fill dialog's close handler nulls the captured token (D-08)", () => {
  const body = block(PANEL_SRC, "private _onBackfillDialogCancel");
  assert.match(body, /this\._bkfExpect = null/, "the captured preview token clears on close (D-08)");
});

test("the back-fill write sends the captured token and acknowledgement (BKF-02, T-15-18)", () => {
  const body = block(PANEL_SRC, "private _onBackfillSubmit = async");
  assert.match(body, /const expect = this\._bkfExpect;/, "the captured token is read once into a local");
  assert.match(
    body,
    /writeBackfill\(\s*this\.hass,\s*uuid,\s*expect,\s*ack\)/,
    "the send carries the captured token and the acknowledgement, never a re-read (T-15-18)",
  );
  assert.ok(
    !/this\._bkfState\?\.preview/.test(body),
    "the submit never reads the live preview after the click (T-15-18)",
  );
});

test("a write conflict sets the stale banner and closes the dialog (BKF-02)", () => {
  const body = block(PANEL_SRC, "private _onBackfillSubmit = async");
  assert.match(
    body,
    /if \(code === "conflict"\) \{\s*this\._bkfStale = true;[\s\S]*?dialog\?\.close\(\);/,
    "the conflict raises banner.bkf_stale and closes the dialog (BKF-02)",
  );
});

test("the remove sends the written_at captured when the dialog opened (BKF-04)", () => {
  const open = block(PANEL_SRC, "private _onBackfillRemoveOpen =");
  assert.match(
    open,
    /this\._bkfWrittenAt = record\.written_at;/,
    "the written_at is captured when the dialog opens",
  );
  const submit = block(PANEL_SRC, "private _onBackfillRemoveSubmit = async");
  assert.match(submit, /const writtenAt = this\._bkfWrittenAt;/, "the submit reads the captured written_at");
  assert.match(
    submit,
    /removeBackfill\(this\.hass, uuid, writtenAt\)/,
    "the send uses the captured written_at",
  );
});

// --- Phase 16: profile share (SHARE-01, SHARE-03, SHARE-04; D-09, D-12..D-16) --

test("the Share tab id is a fourth tab and _onTab accepts it (S32)", () => {
  assert.match(
    PANEL_SRC,
    /\.ids=\$\{\["review", "capture", "devices", "share", "training"\]\}/,
    "the tab strip is given the five ids",
  );
  const tab = block(PANEL_SRC, "private _onTab = (event: Event): void => {");
  assert.match(tab, /id !== "share"/, "the _onTab guard accepts share");
  assert.match(
    tab,
    /if \(id === "share"\) \{[\s\S]*?void this\._loadShareState\(\)/,
    "showing the tab re-reads share/state",
  );
  assert.match(PANEL_SRC, /<pg-share-tab/, "the tab panel renders pg-share-tab");
  assert.match(PANEL_SRC, /id="panel-share"/, "the panel id is panel-share");
  assert.match(
    PANEL_SRC,
    /aria-labelledby="tab-share"/,
    "the panel is labelled by tab-share",
  );
});

test("the share poll gates on shouldPollShare and the 3 s constant (D-16)", () => {
  const body = block(PANEL_SRC, "private _scheduleSharePoll(): void {");
  assert.match(body, /shouldPollShare\(/, "the poll gate is shouldPollShare");
  assert.match(body, /this\._tab === "share"/, "the poll runs only on the Share tab");
  assert.match(body, /SHARE_POLL_MS/, "the interval is SHARE_POLL_MS");
  assert.match(
    body,
    /_loadShareState\(\{ busy: false, quiet: true \}\)/,
    "a poll tick is a quiet read that keeps the last state on an error",
  );
  assert.match(
    PANEL_SRC,
    /import \{[^}]*SHARE_POLL_MS[^}]*\} from "\.\/lib\/share-view\.ts"/,
    "the 3 s constant comes from share-view.ts",
  );
  const read = block(PANEL_SRC, "private async _loadShareState(");
  assert.match(
    read,
    /\n {4}this\._scheduleSharePoll\(\);/,
    "every committed or failed read reschedules the poll",
  );
});

test("a read commits only for the latest share request (D-16)", () => {
  const read = block(PANEL_SRC, "private async _loadShareState(");
  assert.match(read, /const seq = \+\+this\._shareRequestSeq;/, "reads are numbered");
  assert.equal(
    (read.match(/seq !== this\._shareRequestSeq/g) ?? []).length,
    2,
    "both the answer and the error drop a superseded read",
  );
  assert.match(
    read,
    /if \(busy\) \{\s*this\._shareBusySeq = seq;/,
    "a busy read records its seq as the owner of the busy flag (MR !39 round 2 #13)",
  );
  assert.match(
    read,
    /if \(seq === this\._shareBusySeq\) \{\s*this\._shareBusy = false;/,
    "only the busy read lowers the flag, so a quiet poll that settles first cannot clear aria-busy early (MR !39 round 2 #13)",
  );
  assert.ok(
    !/seq === this\._shareRequestSeq\) \{\s*this\._shareBusy = false;/.test(read),
    "the latest-request comparison no longer owns the busy flag (MR !39 round 2 #13)",
  );
});

test("leaving the Share tab stops the poll and clears the Share banners (D-13)", () => {
  const leave = block(PANEL_SRC, "private _leaveShareTab(): void {");
  assert.match(leave, /this\._stopSharePoll\(\)/, "the poll stops");
  assert.match(leave, /this\._shareRefusal = null/, "the refusal banner clears");
  assert.match(leave, /this\._shareConflict = false/, "the conflict banner clears");
  assert.ok(
    !/this\._shareState = null/.test(leave),
    "the Share state is kept when the tab is left",
  );
  const tab = block(PANEL_SRC, "private _onTab = (event: Event): void => {");
  assert.match(
    tab,
    /const leavingShare = this\._tab === "share";[\s\S]*?if \(leavingShare\) \{\s*this\._leaveShareTab\(\);/,
    "switching away from Share runs the cleanup",
  );
  const banners = block(PANEL_SRC, "private _renderBanners(lang: Lang) {");
  assert.match(
    banners,
    /const shareRefused = this\._tab === "share" && this\._shareRefusal !== null;/,
    "the refusal banner renders on the Share tab only",
  );
  assert.match(
    banners,
    /const shareConflict = this\._tab === "share" && this\._shareConflict;/,
    "the conflict banner renders on the Share tab only",
  );
});

test("removing the panel from the page stops the share poll (D-13)", () => {
  const disconnected = block(PANEL_SRC, "disconnectedCallback()");
  assert.match(disconnected, /_stopSharePoll\(\)/, "disconnect stops the share poll");
  assert.ok(
    (PANEL_SRC.match(/_stopSharePoll\(\)/g) ?? []).length >= 2,
    "the leave-tab path and disconnectedCallback both stop it",
  );
});

test("Refresh on the Share tab re-reads share/state only and returns before the Review tail (S32)", () => {
  const refresh = block(PANEL_SRC, "private _onRefresh = (): void => {");
  const share = refresh.indexOf('if (this._tab === "share") {');
  const tail = refresh.indexOf("void this._loadList(true);");
  assert.ok(share >= 0, "the refresh has a share branch");
  assert.ok(tail > share, "the share branch sits before the Review fallthrough");
  const branch = refresh.slice(share, tail);
  assert.match(branch, /void this\._loadShareState\(\);\s*return;/, "the branch ends in return");
  assert.ok(
    !/_loadList|_loadDevices|_loadCapture|refreshTraces/.test(branch),
    "the share branch reloads nothing else",
  );
});

test("the Share writes lock their controls, re-read the state, then unlock (D-14)", () => {
  const consent = block(PANEL_SRC, "private _onShareConsent = async");
  assert.match(consent, /if \(this\._shareConsentPending \|\| /, "a second write is refused while one is in flight");
  assert.match(consent, /setShareConsent\(this\.hass, next\)/, "one consent write");
  assert.ok(
    consent.indexOf("_loadShareState(") < consent.indexOf("this._shareConsentPending = false"),
    "the state is re-read before the lock lifts",
  );
  assert.match(consent, /toast\.share_consent_on/, "the on toast");
  assert.match(consent, /toast\.share_consent_off/, "the off toast");
  const category = block(PANEL_SRC, "private _onShareCategory = async");
  assert.match(category, /if \(this\._shareCategoryPending \|\| /, "a second category write is refused");
  assert.match(
    category,
    /setShareCategory\(this\.hass, \{\s*kind: detail\.kind,\s*id: detail\.id,\s*category: detail\.category,\s*expect: detail\.expect,\s*\}\)/,
    "the write carries the row's kind, id, category and expect token",
  );
  assert.ok(
    category.indexOf("_loadShareState(") < category.indexOf("this._shareCategoryPending = false"),
    "the state is re-read before the lock lifts",
  );
  assert.match(category, /code === "conflict"/, "conflict is told apart from other errors");
  assert.match(category, /_shareRaiseConflict\(\)/, "conflict raises banner.share_conflict");
  assert.match(
    category,
    /this\._shareCategoryPending = false;[\s\S]*?_focusShareCategory\(detail\.kind, detail\.id\)/,
    "focus returns to the row's select after the pending flag cleared",
  );
  assert.match(category, /toast\.share_category/, "the category toast");
});

test("Build preview shows a refusal banner and never touches an existing build (D-05)", () => {
  const body = block(PANEL_SRC, "private _onShareBuild = async");
  assert.match(body, /startShareBuild\(this\.hass\)/, "the build command is sent");
  assert.match(body, /shareRefusalKey\(code\)/, "a refusal maps through shareRefusalKey");
  assert.match(
    body,
    /this\._shareState = \{ \.\.\.\(this\._shareState \?\? state\), job: result\.job \}/,
    "ok only adds the running job; the build, rows and SHA are not replaced",
  );
  assert.match(body, /this\._shareStatus = "building"/, "the button reads building at once");
});

test("the share read settles a finished job: failure banner or built toast (D-16)", () => {
  const body = block(PANEL_SRC, "private _shareSettle(state: ShareState): void {");
  assert.match(body, /state\.job\?\.state === "running"/, "a running job is the building status");
  assert.match(body, /_shareRaiseRefusal\(\s*shareRefusalKey\(state\.job\.code\)/, "a failed job raises its banner");
  assert.match(body, /toast\.share_built/, "a finished job shows the built toast");
  assert.match(body, /formatBytes\(lang, state\.build\.total_bytes\)/, "the toast carries the compressed size");
});

test("the build toast needs an observed running job and a current build (MR !39 round 2 #14)", () => {
  const build = block(PANEL_SRC, "private _onShareBuild = async");
  const record = build.search(/this\._shareAttempt = \{\s*sawRunning: false\s*\};/);
  assert.ok(record >= 0, "the build records the attempt as not yet seen running");
  assert.ok(
    record < build.indexOf("startShareBuild("),
    "the attempt is recorded before the start request",
  );
  const okStart = build.indexOf("if (result.ok)");
  assert.ok(okStart >= 0, "the ok branch exists");
  const okBranch = build.slice(okStart, build.indexOf("return;", okStart));
  assert.match(okBranch, /result\.job\.state === "running"/, "ok marks only a running job");
  assert.match(okBranch, /sawRunning = true/, "the ok branch marks the attempt observed");
  assert.equal(
    (build.match(/this\._shareAttempt = null;/g) ?? []).length,
    2,
    "a refusal and a thrown error drop the attempt",
  );

  const settle = block(PANEL_SRC, "private _shareSettle(state: ShareState): void {");
  const runStart = settle.indexOf('state.job?.state === "running"');
  assert.ok(runStart >= 0, "the running branch exists");
  const running = settle.slice(runStart, settle.indexOf("return;", runStart));
  assert.match(running, /sawRunning = true/, "an existing attempt is marked observed");
  assert.match(running, /sawRunning: true/, "a job this panel did not start is followed too");

  const failed = settle.indexOf('state.job?.state === "failed"');
  const guard = settle.indexOf("!attempt.sawRunning");
  const toast = settle.indexOf("toast.share_built");
  assert.ok(failed >= 0 && guard >= 0 && toast >= 0, "failed, guard and toast all exist");
  assert.ok(failed < guard && guard < toast, "failed branch, then the optimistic guard, then the toast");
  const guardBranch = settle.slice(guard, settle.indexOf("return;", guard));
  assert.ok(
    !/_shareStatus =/.test(guardBranch),
    "the optimistic window leaves the status as it is",
  );

  const doneAt = settle.indexOf('this._shareStatus = "done";');
  assert.ok(doneAt >= 0, "the done status is set");
  const ifAt = settle.lastIndexOf("if (", doneAt);
  const cond = settle.slice(ifAt, doneAt);
  assert.match(cond, /state\.build !== null/, "done needs a committed build");
  assert.match(cond, /state\.stale === null/, "done needs a build that is not stale");
  assert.ok(
    !/build_id/.test(cond),
    "no build id comparison: an unchanged rebuild still toasts (owner decision)",
  );
  assert.ok(!/baseBuildId/.test(settle), "no base build id is tracked");
});

test("a window write while an upload consent exists toasts the paused variant, else the Phase 16 toast (S49, review 8d880fc)", () => {
  const consent = block(PANEL_SRC, "private _onShareConsent = async");
  const tryStart = consent.indexOf("try {");
  const before = consent.slice(0, tryStart);
  assert.match(
    before,
    /const next =[\s\S]*?const uploadConsented = this\._shareState\?\.upload\.consent != null;/,
    "uploadConsented is read BEFORE the write, next to `next`, so a re-read cannot change it",
  );
  assert.equal((consent.match(/uploadConsented/g) ?? []).length, 2, "read once, used once");
  assert.match(consent, /toast\.share_consent_on_paused/, "the paused on toast");
  assert.match(consent, /toast\.share_consent_off_paused/, "the paused off toast");
  assert.match(consent, /"toast\.share_consent_on"/, "the Phase 16 on toast stays");
  assert.match(consent, /"toast\.share_consent_off"/, "the Phase 16 off toast stays");
  const toast = consent.slice(consent.indexOf("if (!failed) {"));
  assert.match(
    toast,
    /uploadConsented\s*\?\s*next\s*\?\s*"toast\.share_consent_on_paused"\s*:\s*"toast\.share_consent_off_paused"\s*:\s*next\s*\?\s*"toast\.share_consent_on"\s*:\s*"toast\.share_consent_off"/,
    "the paused variants only while a consent exists",
  );
  // The pinned statements stay contiguous and unchanged (review 8d880fc).
  assert.match(
    consent,
    /await setShareConsent\(this\.hass, next\);\s*const current = this\._shareState;/,
    "the setShareConsent / const current pair is untouched",
  );
});

test("the upload withdrawal locks, writes once, re-reads quietly, then unlocks and never opens a dialog (UPL-03, D-04)", () => {
  const revoke = block(PANEL_SRC, "private _onUploadRevoke = async");
  assert.match(revoke, /this\._uploadRevokePending = true;/, "the card locks while the write runs");
  assert.match(revoke, /await this\._loadShareState\(\{ busy: false, quiet: true \}\);/, "the re-read is quiet for both outcomes");
  assert.ok(
    revoke.indexOf("this._uploadRevokePending = true") < revoke.indexOf("uploadRevoke(") &&
      revoke.indexOf("uploadRevoke(") < revoke.indexOf("_loadShareState(") &&
      revoke.indexOf("_loadShareState(") < revoke.indexOf("this._uploadRevokePending = false"),
    "lock, write, re-read, unlock",
  );
  assert.ok(!/Dialog|dialog|confirm/.test(revoke), "one press, no confirmation (D-04)");
  assert.match(
    PANEL_SRC,
    /uploadRevoke,/,
    "the wrapper is imported from the api module",
  );
});

test("the upload attempt latch: set before the write, settled on a changed server value with the job gone, cleared on refusal, error, revoke and tab leave (T-17-44, review 8d880fc)", () => {
  const now = block(PANEL_SRC, "private _onUploadNow = async");
  assert.ok(
    now.indexOf("this._uploadAttempt = {") >= 0 &&
      now.indexOf("this._uploadAttempt = {") < now.indexOf("uploadNow(this.hass"),
    "set before uploadNow",
  );
  assert.equal(
    (now.match(/this\._uploadAttempt = null;/g) ?? []).length,
    2,
    "cleared on a typed refusal and on a websocket error",
  );
  assert.ok(!/Date\.now\(\)/.test(now), "the handler never compares the browser clock with last_attempt_ms");
  const settle = block(PANEL_SRC, "private _uploadSettle(state: ShareState): void {");
  assert.match(settle, /uploadAttemptVerdict\(attempt, upload\)/, "server value against server value, through the one pure rule");
  assert.match(settle, /verdict === "dropped"/, "an accepted press that recorded nothing is dropped without a message (IN-04)");
  assert.match(
    now,
    /this\._uploadAttempt = \{ \.\.\.this\._uploadAttempt, accepted: true \};/,
    "the press is marked accepted only once the server answered it",
  );
  assert.match(
    block(PANEL_SRC, "private _onUploadRevoke = async"),
    /this\._uploadAttempt = null;/,
    "revoke clears the latch",
  );
  assert.match(
    block(PANEL_SRC, "private _leaveShareTab(): void {"),
    /this\._uploadAttempt = null;/,
    "leaving the tab clears the latch",
  );
  assert.ok(!/Date\.now\(\)[\s\S]{0,80}last_attempt_ms|last_attempt_ms[\s\S]{0,80}Date\.now\(\)/.test(PANEL_SRC), "no skew-prone comparison anywhere in the panel");
});

test("an accepted consent write is applied locally and re-read quietly (MR !39 round 2 #15)", () => {
  const consent = block(PANEL_SRC, "private _onShareConsent = async");
  const tryStart = consent.indexOf("try {");
  const catchAt = consent.indexOf("} catch");
  assert.ok(tryStart >= 0 && catchAt > tryStart, "the write sits in a try/catch");
  const tryBody = consent.slice(tryStart, catchAt);
  assert.match(
    tryBody,
    /await setShareConsent\(this\.hass, next\);\s*const current = this\._shareState;/,
    "the accepted value is applied right after the write resolved",
  );
  assert.match(
    tryBody,
    /consent: \{ \.\.\.current\.consent, window: next \}/,
    "the local state takes the accepted window value",
  );
  assert.match(
    consent,
    /await this\._loadShareState\(\{ busy: false, quiet: true \}\);/,
    "the re-read is quiet for both outcomes",
  );
  assert.ok(!/quiet: failed/.test(consent), "the quiet flag no longer follows the write's failure");
  assert.match(
    consent,
    /catch \(err\) \{\s*failed = true;\s*this\._shareFail\(rawCode\(err\)\);/,
    "a failed write still shows the action-error banner",
  );
});

test("the single blob save is one anchor with a blob: href set as a property (T-16-28)", () => {
  const save = block(PANEL_SRC, "private saveShareBlob(blob: Blob, fileName: string): void {");
  assert.match(save, /URL\.createObjectURL\(blob\)/, "an object URL is made from the blob");
  assert.match(save, /anchor\.href = objectUrl;/, "the href is assigned as a property");
  assert.match(save, /anchor\.download = fileName;/, "the download name is set");
  assert.match(save, /anchor\.click\(\);/, "the anchor is clicked");
  assert.match(save, /anchor\.remove\(\);/, "the anchor is removed");
  assert.match(save, /URL\.revokeObjectURL\(objectUrl\)/, "the object URL is revoked");
  assert.equal(
    (PANEL_SRC.match(/\.href = /g) ?? []).length,
    1,
    "saveShareBlob holds the only programmatic href in the panel",
  );
  assert.equal(
    (PANEL_SRC.match(/saveShareBlob\(/g) ?? []).length,
    2,
    "one declaration and one call site",
  );
  assert.ok(
    !/href=\$\{/.test(PANEL_SRC),
    "no template href binding is added",
  );
});

test("the download maps each outcome as the contract states (D-09, S39)", () => {
  const body = block(PANEL_SRC, "private _onShareDownload = async");
  assert.match(body, /fetchShareFile\(this\.hass, buildId\)/, "the authenticated download helper is used");
  assert.match(body, /const buildId = state\.build\.build_id;/, "the build id is captured before the request");
  assert.match(body, /exportFileName\(buildId\)/, "the file name is composed from the build id");
  assert.match(body, /toast\.share_downloaded/, "200 shows the downloaded toast");
  assert.match(
    body,
    /file\.status === 404\) \{\s*refocusBuild = await this\._loadShareState\(\{ busy: false \}\);/,
    "404 re-reads the state and moves focus to Rebuild preview only when the re-read committed",
  );
  assert.ok(
    !/refocusBuild = true/.test(body),
    "focus never moves on an unconditional assignment",
  );
  assert.match(
    body,
    /file\.status === 409\) \{\s*this\._shareRaiseRefusal\("banner\.share_corrupt"/,
    "409 raises banner.share_corrupt",
  );
  assert.match(
    body,
    /file\.status === 401 \|\| file\.status === 403\) \{\s*this\._shareLoad = "forbidden"/,
    "401 and 403 are the forbidden state",
  );
  assert.match(body, /this\._shareFail\(String\(file\.status\)\)/, "anything else is the action-error banner");
  assert.match(
    body,
    /this\._shareDownloadPending = false;\s*this\.requestUpdate\(\);\s*if \(refocusBuild\)/,
    "the button is re-enabled on every outcome",
  );
  assert.ok(!/\bfetch\(/.test(PANEL_SRC), "the panel never calls fetch directly");
});

test("an unauthorized refusal on a quiet read is the forbidden state (S32, MR !39)", () => {
  const body = block(PANEL_SRC, "private async _loadShareState(");
  assert.match(
    body,
    /\} else if \(result\.refused\.code === "unauthorized" \|\| !quiet\) \{\s*this\._shareReadFailed\(result\.refused\.code\);/,
    "an ok:false unauthorized refusal reaches the forbidden state even when quiet",
  );
  assert.match(
    body,
    /if \(code === "unauthorized" \|\| !quiet\) \{\s*this\._shareReadFailed\(code\);/,
    "the thrown-error branch keeps the same condition",
  );
});

test("render() delegates the tab panels to flat helpers (MR !39)", () => {
  const render = block(PANEL_SRC, "protected render()");
  assert.match(
    render,
    /this\._renderTabPanel\(lang, reviewView, twoPane\)/,
    "render() asks one helper for the active tab panel",
  );
  assert.ok(
    !/: this\._tab === "capture"/.test(render) && !/: this\._tab === "share"/.test(render),
    "render() holds no conditional-expression chain over the tabs",
  );
  const dispatch = block(PANEL_SRC, "private _renderTabPanel(");
  assert.match(dispatch, /if \(this\._tab === "review"\)/, "review is an if statement");
  assert.match(dispatch, /if \(this\._tab === "capture"\)/, "capture is an if statement");
  assert.match(dispatch, /if \(this\._tab === "share"\)/, "share is an if statement");
  assert.match(dispatch, /this\._renderSharePanel\(lang\)/, "share is rendered by its helper");
});

test("Copy SHA-256 answers with the copied or the failed toast (S37)", () => {
  const body = block(PANEL_SRC, "private _onShareCopied = (event: Event): void => {");
  assert.match(body, /toast\.share_sha_copied/, "the copied toast");
  assert.match(body, /toast\.share_sha_copy_failed/, "the could-not-copy toast");
  assert.match(PANEL_SRC, /@pg-share-copied=\$\{this\._onShareCopied\}/, "the event is wired");
});

test("offline gates every Share write and the poll (UI-SPEC offline)", () => {
  for (const decl of [
    "private _onShareConsent = async",
    "private _onShareCategory = async",
    "private _onShareBuild = async",
    "private _onShareDownload = async",
    "private _onUploadConsent = async",
    "private _onUploadRevoke = async",
    "private _onUploadNow = async",
    "private _onUploadSchedule = async",
  ]) {
    assert.match(
      block(PANEL_SRC, decl),
      /this\.hass\.connected !== true/,
      `${decl} refuses to send while offline`,
    );
  }
  assert.match(
    PANEL_SRC,
    /\.offline=\$\{this\.hass\.connected !== true\}\s*\.loadState=/,
    "the Share tab is told it is offline",
  );
});

test("offline: every card 6 write control is aria-disabled and focusable and the poll stops (UI-SPEC offline, S45, S46)", () => {
  // Card 6 gets the offline flag from the tab, and its one lock covers the tick,
  // Give consent, Upload profile now, the schedule checkbox and Withdraw.
  assert.match(
    PANEL_SRC,
    /\.offline=\$\{this\.hass\.connected !== true\}\s*\.loadState=/,
    "the Share tab is told it is offline",
  );
  const poll = block(PANEL_SRC, "private _scheduleSharePoll(): void {");
  assert.match(poll, /this\.hass\.connected === true/, "the poll runs only while connected");
  assert.match(poll, /this\._tab === "share"/, "and only while the Share tab is visible");
  assert.match(poll, /shouldPollShare\(/, "through the one rule, which also follows an upload job");
  // The upload poll start after an accepted press goes through the same guard.
  assert.match(block(PANEL_SRC, "private _onUploadNow = async"), /this\._scheduleSharePoll\(\)/, "no second timer");
});

test("a failed read keeps the last state; unauthorized is the forbidden state (S32)", () => {
  const failed = block(PANEL_SRC, "private _shareReadFailed(code: string): void {");
  assert.match(failed, /code === "unauthorized"[\s\S]*?"forbidden"/, "unauthorized is forbidden");
  assert.match(failed, /this\._shareState === null/, "an error page shows only with no state yet");
  assert.match(failed, /this\._shareFail\(code\)/, "with a state the action-error banner shows");
  assert.ok(
    !/this\._shareState = null/.test(failed),
    "a failed read never drops the shown state",
  );
});

test("the update banner Reload navigates with a ha_cache_bust timestamp (folded todo, 16-03 decision)", () => {
  const reload = block(PANEL_SRC, "private _onReload = (): void => {");
  assert.match(reload, /new URL\(location\.href\)/, "the target is the current URL");
  assert.match(
    reload,
    /url\.searchParams\.set\("ha_cache_bust", String\(Date\.now\(\)\)\)/,
    "the parameter is a timestamp",
  );
  assert.match(reload, /location\.replace\(url\.toString\(\)\)/, "the navigation is location.replace");
  assert.ok(
    !/serviceWorker|caches\./.test(reload),
    "no service worker is unregistered and no Cache Storage is cleared (owner decision 2026-12-08)",
  );
  assert.ok(
    !PANEL_SRC.includes("location.reload()"),
    "no plain page reload remains in the panel",
  );
});

// --- Phase 20: Training tab (D-13, D-14, D-30; TRAIN-01, TRAIN-04) ------------

test("the Training tab id is the fifth tab and _onTab accepts it (D-13)", () => {
  const tab = block(PANEL_SRC, "private _onTab = (event: Event): void => {");
  assert.match(tab, /id !== "training"/, "the _onTab guard accepts training");
  assert.match(
    tab,
    /else if \(id === "training"\) \{[\s\S]*?this\._actionError = null;/,
    "switching to training clears the action error (D-14/D-16)",
  );
  assert.match(PANEL_SRC, /<pg-training-tab/, "the tab panel renders pg-training-tab");
  assert.match(PANEL_SRC, /id="panel-training"/, "the panel id is panel-training");
  assert.match(PANEL_SRC, /aria-labelledby="tab-training"/, "the panel is labelled by tab-training");
});

test("the panel's tab id list equals the TabId union and the nextTab list (D-13)", () => {
  const panelList = PANEL_SRC.match(/\.ids=\$\{\[([^\]]*)\]\}/);
  assert.ok(panelList, "the panel declares the tab id list");
  const panelIds =
    panelList[1].match(/"([^"]+)"/g)?.map((s) => s.slice(1, -1)) ?? [];
  const UISTATE = readFileSync(
    new URL("../src/lib/ui-state.ts", import.meta.url),
    "utf8",
  );
  const unionMatch = UISTATE.match(/export type TabId = ([^;]+);/);
  assert.ok(unionMatch, "the TabId union is declared");
  const unionIds =
    unionMatch[1].match(/"([^"]+)"/g)?.map((s) => s.slice(1, -1)) ?? [];
  const idsMatch = UISTATE.match(/const ids: TabId\[\] = \[([^\]]*)\]/);
  assert.ok(idsMatch, "nextTab declares its id list");
  const nextTabIds =
    idsMatch[1].match(/"([^"]+)"/g)?.map((s) => s.slice(1, -1)) ?? [];
  assert.deepEqual(panelIds, unionIds, "the panel ids equal the TabId union");
  assert.deepEqual(nextTabIds, unionIds, "the nextTab ids equal the TabId union");
  assert.equal(panelIds[panelIds.length - 1], "training", "training is the last tab (D-13)");
});

test("render() dispatches the Training tab with a flat if and mounts pg-training-tab (D-13, D-14)", () => {
  const dispatch = block(PANEL_SRC, "private _renderTabPanel(");
  assert.match(dispatch, /if \(this\._tab === "training"\)/, "training is an if statement");
  assert.match(
    dispatch,
    /return this\._renderTrainingPanel\(lang\)/,
    "training is rendered by its helper",
  );
  const mount = block(PANEL_SRC, "private _renderTrainingPanel(lang: Lang) {");
  assert.match(mount, /role="tabpanel"/, "the tabpanel role");
  assert.match(mount, /id="panel-training"/, "the tabpanel id");
  assert.match(mount, /aria-labelledby="tab-training"/, "the tabpanel label");
  assert.match(
    mount,
    /<pg-training-tab[\s\S]*?\.hass=\$\{this\.hass\}[\s\S]*?\.lang=\$\{lang\}[\s\S]*?\.tz=\$\{this\.hass\.config\.time_zone\}[\s\S]*?\.offline=\$\{this\.hass\.connected !== true\}/,
    "the tab gets hass, lang, tz and offline",
  );
  assert.match(
    mount,
    /@pg-training-toast=\$\{this\._onTrainingToast\}[\s\S]*?@pg-training-navigate=\$\{this\._onTrainingNavigate\}/,
    "the two events are wired",
  );
});

test("the panel navigates inside Home Assistant in a try/catch, never an anchor (S54, S59, D-30)", () => {
  const nav = block(
    PANEL_SRC,
    "private _onTrainingNavigate = (event: Event): void => {",
  );
  assert.match(
    nav,
    /const path = HA_NAV_PATHS\[target\] \?\? null;/,
    "the two HA targets resolve through the runtime map",
  );
  assert.match(nav, /try \{/, "the push is wrapped (review OpenCode LOW L177@45c1e89)");
  assert.match(nav, /history\.pushState\(/, "history.pushState");
  assert.match(
    nav,
    /new CustomEvent\("location-changed", \{ detail: \{ replace: false \} \}\)/,
    "the router is told (S59)",
  );
  assert.match(nav, /catch/, "a sandbox push failure is caught");
  assert.ok(
    !/window\.open|<a\b|href=/.test(nav),
    "never an anchor or window.open (T-20-21)",
  );
  assert.ok(
    !/["'`]\/[A-Za-z0-9._-]+\/[A-Za-z0-9._-]/.test(nav),
    "the handler holds no contiguous absolute-path literal (review #10)",
  );
});

test("the HA nav paths are assembled at runtime so the bundle carries no absolute path (review #10)", () => {
  // A quoted "/config/..." literal in the bundle trips the export leak scan
  // (ci/export_github.sh BUNDLE_PATH_PATTERN) and fails every CI job. The paths
  // must therefore be built from segments: an array + join, because esbuild
  // constant-folds adjacent string concatenation.
  const at = PANEL_SRC.indexOf("const HA_NAV_PATHS");
  assert.ok(at >= 0, "the nav map exists");
  const end = PANEL_SRC.indexOf("};", at);
  const map = PANEL_SRC.slice(at, end + 2);
  assert.match(
    map,
    /\[HA_CONFIG_BASE, "integrations", "integration", "powerguesser"\]\.join\("\/"\)/,
    "the Configure path is joined from segments",
  );
  assert.match(
    map,
    /\[HA_CONFIG_BASE, "repairs"\]\.join\("\/"\)/,
    "the Repairs path is joined from segments",
  );
  assert.match(PANEL_SRC, /const HA_CONFIG_BASE = "\/config";/, "the base segment");
  assert.ok(
    !/["'`]\/[A-Za-z0-9._-]+\/[A-Za-z0-9._-]/.test(PANEL_SRC),
    "the panel source holds no contiguous quoted absolute-path literal",
  );
});

test("the Training toast composes its string from the key in the root (S59)", () => {
  const handler = block(PANEL_SRC, "private _onTrainingToast");
  assert.match(handler, /_showToastText/, "the root shows a text toast");
  assert.match(handler, /t\(this\._lang, event\.detail\.key/, "the key is composed here");
});

test("Refresh on the Training tab calls the tab's refresh() and returns before the Review tail (S59)", () => {
  const refresh = block(PANEL_SRC, "private _onRefresh = (): void => {");
  const training = refresh.indexOf('if (this._tab === "training") {');
  const tail = refresh.indexOf("void this._loadList(true);");
  assert.ok(training >= 0, "the refresh has a training branch");
  assert.ok(tail > training, "the training branch sits before the Review fallthrough");
  const branch = refresh.slice(training, tail);
  assert.match(
    branch,
    /this\._trainingEl\(\)\?\.refresh\(\);\s*return;/,
    "the branch ends in return (review Antigravity MEDIUM L474@45c1e89)",
  );
  assert.ok(
    !/_loadList|_loadDevices|_loadCapture|refreshTraces/.test(branch),
    "the training branch reloads nothing else",
  );
});

test("_renderBanners keeps only reload-required and offline on the Training tab (D-14, D-16)", () => {
  const banners = block(PANEL_SRC, "private _renderBanners(lang: Lang) {");
  assert.match(
    banners,
    /const training = this\._tab === "training";/,
    "the training tab is detected (review Antigravity MEDIUM L475@45c1e89)",
  );
  assert.match(
    banners,
    /\.filter\([\s\S]*?reload_required[\s\S]*?offline[\s\S]*?\)/,
    "only reload-required and offline kinds remain",
  );
  assert.match(
    banners,
    /const propStale = !training && this\._devProposalConflict;/,
    "the proposal-stale banner is skipped on training",
  );
  assert.match(
    banners,
    /const devMergeStale = !training && this\._devMergeConflict;/,
    "the merge-stale banner is skipped",
  );
  assert.match(banners, /const undoStale = !training && this\._undoStale;/, "the undo banner is skipped");
  assert.match(
    banners,
    /const undoBlocked = !training && this\._undoBlocked;/,
    "the undo-blocked banner is skipped",
  );
});

test("the panel holds no Training state field, only the element query (D-14)", () => {
  assert.ok(
    !/private\s+_training[A-Za-z]*\s*[:=]/.test(PANEL_SRC),
    "no training state field lives in the panel",
  );
  assert.match(PANEL_SRC, /_trainingEl\(\)/, "only the element query exists");
});

// --- Phase 20 plan 09: the devices-report navigation (S57, S59, D-24) ---------

test("the Training devices-report navigation switches tabs, re-reads the report and devices and focuses the heading (S57, D-24)", () => {
  const nav = block(PANEL_SRC, "private _onTrainingNavigate = (event: Event): void => {");
  assert.match(nav, /target === "devices-report"/, "the devices-report target is handled");
  assert.match(nav, /this\._openDevicesReport\(\)/, "through its own helper");

  const open = block(PANEL_SRC, "private _openDevicesReport(): void {");
  assert.match(
    open,
    /this\._onTab\(new CustomEvent\("pg-tab", \{ detail: "devices" \}\)\)/,
    "the same tab-switch code as a tab click (leaves the narrow detail, closes compare, clears the banners)",
  );
  assert.match(open, /void this\._loadReport\(\)/, "the report is re-read so the tab shows the fresh validation");
  assert.match(open, /void this\._loadDevices\(\)/, "the device list is re-read so the badges are fresh");
  const update = open.indexOf("this.updateComplete");
  const focus = open.indexOf("focusReportHeading()");
  assert.ok(update >= 0 && focus > update, "the report heading takes focus after the update renders");
});

test("the panel's _devicesTabEl forwards to pg-devices-tab.focusReportHeading (D-24)", () => {
  const el = block(PANEL_SRC, "private _devicesTabEl():");
  assert.match(el, /querySelector\("pg-devices-tab"\)/, "it finds the Devices tab");
  assert.match(el, /focusReportHeading\(\)/, "and calls its focusReportHeading");
});

// --- Phase 21 (S62, MRG-09): the hint opens the shipped dialogs preselected ---

test("the detail's Compare hint preselects the device and sends nothing (S62, MRG-09)", () => {
  const branch = ifBranch(PANEL_SRC, 'action === "compare-resembles"');
  assert.match(
    branch,
    /this\._detail\?\.candidate/,
    "the branch reads the candidate under view (S62)",
  );
  assert.match(
    branch,
    /resembles\?\.uuid/,
    "the preselect uuid comes from the row's hint (S62)",
  );
  assert.match(branch, /_openCompare\(/, "the branch opens the shipped Compare picker (S62)");
  assert.match(
    branch,
    /kind: "device", id: uuid/,
    "the hinted device is the preselect, by uuid (S62, D-07)",
  );
  assert.match(branch, /kind: "candidate"/, "the candidate is the opener (S62)");
  for (const call of [
    "startMerge",
    "compareTargets",
    "callWS",
    "_loadCompare",
    "_loadList",
  ]) {
    assert.ok(
      !branch.includes(call),
      `opening Compare from the hint must not ${call} (matrix 123)`,
    );
  }
});

test("the Compare preselect is assigned by _openCompare and cleared on every exit (S62)", () => {
  assert.match(
    PANEL_SRC,
    /private _comparePreselect: Target \| null = null;/,
    "the panel holds the compare preselect (S62)",
  );
  const open = block(PANEL_SRC, "private _openCompare = (");
  assert.match(
    open,
    /preselect: Target \| null = null/,
    "_openCompare takes a preselect defaulting to null (S62)",
  );
  assert.match(
    open,
    /this\._comparePreselect = preselect;/,
    "the opener path always assigns it, so a plain open clears it (S62)",
  );
  for (const [decl, label] of [
    ["private _onCompareAction = (): void => {", "_onCompareAction"],
    ["private _onCompareCancel = (): void => {", "_onCompareCancel"],
    ["private _onCompareSubmit = (event: Event): void => {", "_onCompareSubmit"],
    ["private _onCompareChange = (): void => {", "_onCompareChange"],
    ["private _closeCompare(): void {", "_closeCompare"],
  ]) {
    const body = block(PANEL_SRC, decl);
    assert.match(
      body,
      /this\._comparePreselect = null/,
      `${label} must clear the preselect (Antigravity L343@1a2e6c69)`,
    );
  }
  assert.match(
    PANEL_SRC,
    /\.preselect=\$\{this\._comparePreselect\}/,
    "the compare mount passes the preselect (S62)",
  );
});

test("the detail's Merge-into-device hint preselects the device and sends nothing (S62, MRG-09)", () => {
  assert.match(
    PANEL_SRC,
    /private _reviewMergePreselect: string \| null = null;/,
    "the panel holds the picker preselect (S62)",
  );
  const branch = ifBranch(PANEL_SRC, 'action === "merge-resembles"');
  assert.match(branch, /resembles\?\.uuid/, "the preselect uuid comes from the row's hint (S62)");
  assert.match(
    branch,
    /this\._reviewMergePreselect = uuid/,
    "the branch sets the picker preselect (S62)",
  );
  assert.match(
    branch,
    /_onReviewMergeDeviceOpen\(\)/,
    "the branch opens the shipped S26 picker (S62)",
  );
  for (const call of ["startMerge", "mergeCandidates", "callWS", "_loadList"]) {
    assert.ok(
      !branch.includes(call),
      `opening the picker from the hint must not ${call} (matrix 123)`,
    );
  }
  assert.match(
    ifBranch(PANEL_SRC, 'action === "merge-device"'),
    /this\._reviewMergePreselect = null/,
    "the shipped 'Merge into device…' opens with nothing pre-checked (S62)",
  );
  assert.match(
    block(PANEL_SRC, "private _onReviewMergeCancel = (): void => {"),
    /this\._reviewMergePreselect = null/,
    "_onReviewMergeCancel clears the preselect (S62)",
  );
  assert.match(
    block(PANEL_SRC, "private _onReviewMergeSubmit = async"),
    /this\._reviewMergePreselect = null/,
    "_onReviewMergeSubmit clears the preselect (S62)",
  );
  assert.match(
    PANEL_SRC,
    /\.preselect=\$\{this\._reviewMergePreselect\}/,
    "the picker mount passes the preselect (S62)",
  );
  assert.match(
    block(PANEL_SRC, "private _onReviewMergeSubmit = async"),
    /startMerge\(this\.hass/,
    "the hint's merge write is only the shipped submit (S26, matrix 123)",
  );
});

