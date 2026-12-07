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

test("history.pushState stays the only pushed entry", () => {
  const matches = PANEL_SRC.match(/history\.pushState\(/g) ?? [];
  assert.equal(
    matches.length,
    1,
    "the { pg: detail } entry must stay the only pushed history entry (D-14)",
  );
  assert.match(
    block(PANEL_SRC, "private _pushDetailHistory()"),
    /history\.pushState\(/,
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

