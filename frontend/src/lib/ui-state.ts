// Pure panel decision rules (UI-SPEC, D-08): no DOM, no Lit, no I/O.
import type { StringKey } from "../i18n/en.ts";
import type {
  BelowMin,
  CandidateRow,
  DismissedOwner,
  MergeSource,
  TargetKind,
} from "./api.ts";
//
// Every rule that decides *what* the panel renders lives here as a testable
// function, so the views stay thin and a behavioural change is a change to a
// pinned rule. This plan lands `showMenuToggle`; plan 10-05 Task 3 adds
// `listView`, `keepSelection` and `initialSelection`, and later plans add theirs.

/** The panel's tabs, in strip order (D-14). */
export type TabId = "review" | "capture" | "devices" | "share" | "training";

/** The tab strip's keyboard model (UI-SPEC S1).
 *
 *  Roving tabindex with automatic activation: ArrowRight/ArrowLeft move to the
 *  next/previous tab and wrap at both ends, mirrored in RTL (ArrowRight moves
 *  visually right, i.e. to the previous tab); Home/End jump to the first/last
 *  tab. Any other key keeps the current tab. */
export function nextTab(current: TabId, key: string, rtl: boolean): TabId {
  const ids: TabId[] = ["review", "capture", "devices", "share", "training"];
  const last = ids.length - 1;
  if (key === "Home") {
    return ids[0];
  }
  if (key === "End") {
    return ids[last];
  }
  const index = ids.indexOf(current);
  if (key === "ArrowRight") {
    const step = rtl ? -1 : 1;
    return ids[(index + step + ids.length) % ids.length];
  }
  if (key === "ArrowLeft") {
    const step = rtl ? 1 : -1;
    return ids[(index + step + ids.length) % ids.length];
  }
  return current;
}

/** True when the toolbar shows the sidebar toggle (UI-SPEC Toolbar).
 *
 *  The toggle is needed on a narrow (phone) layout and on any layout where Home
 *  Assistant reports the sidebar as `always_hidden` (the Companion app); a docked
 *  or auto sidebar needs no toggle. Both signals are confirmed at the spike on
 *  HA 2026.11.1. */
export function showMenuToggle(
  narrow: boolean | undefined,
  dockedSidebar: string | undefined,
): boolean {
  return narrow === true || dockedSidebar === "always_hidden";
}

/** The list-pane states the panel can be in (UI-SPEC UI Considerations E1). */
export type ListViewKind =
  | "loading"
  | "populated"
  | "empty"
  | "error"
  | "not_loaded"
  | "forbidden";

export interface ListView<T> {
  kind: ListViewKind;
  /** True while a (re)load is in flight; the region carries `aria-busy`. */
  busy: boolean;
  /** The rows to render: the old rows stay visible during a refresh. */
  rows: readonly T[];
}

/** Decide what the list pane shows (UI-SPEC E1).
 *
 *  The rules, in precedence order: a read-only token (the server's
 *  `unauthorized`) means `forbidden`; a missing integration means `not_loaded`;
 *  with no rows yet a load in flight is `loading` and a failed load is `error`;
 *  with rows the pane is `empty` or `populated` and an error does not hide the
 *  rows a refresh is keeping visible. */
export function listView<T>(input: {
  rows: readonly T[] | null;
  loading: boolean;
  error: string | null;
}): ListView<T> {
  const { rows, loading, error } = input;
  if (error === "unauthorized") {
    return { kind: "forbidden", busy: false, rows: rows ?? [] };
  }
  if (error === "not_loaded") {
    return { kind: "not_loaded", busy: false, rows: rows ?? [] };
  }
  if (rows === null) {
    if (loading) {
      return { kind: "loading", busy: true, rows: [] };
    }
    if (error) {
      return { kind: "error", busy: false, rows: [] };
    }
    // Before the first load has started there is nothing to show yet.
    return { kind: "loading", busy: true, rows: [] };
  }
  return {
    kind: rows.length === 0 ? "empty" : "populated",
    busy: loading,
    rows,
  };
}

/** Keep a selection only while its signature_id is still listed. */
export function keepSelection(
  selected: string | null,
  ids: readonly string[],
): string | null {
  return selected !== null && ids.includes(selected) ? selected : null;
}

/** Select the first row on first load, but only in the two-pane layout. */
export function initialSelection(
  ids: readonly string[],
  wide: boolean,
): string | null {
  return wide && ids.length > 0 ? ids[0] : null;
}

/** How the detail view reacts to a failed `review/candidate` read (UI-SPEC E2).
 *
 *  A typed `conflict` (the candidate vanished or changed, D-10) is the danger
 *  conflict banner; every other failure is the generic error with its raw code,
 *  so the panel never invents a reason the server did not send. */
export type DetailOutcome =
  | { banner: "conflict" }
  | { error: { key: "error.generic"; code: string } };

/** Map a `review/candidate` read failure to the banner or error it shows. */
export function detailOutcome(code: string): DetailOutcome {
  if (code === "conflict") {
    return { banner: "conflict" };
  }
  return { error: { key: "error.generic", code } };
}

/** What the detail does after `Reload list` refetches the candidate list.
 *
 *  Keep the selection only while the same signature_id is still present;
 *  otherwise select the first row in the two-pane layout, and in the single-pane
 *  layout return to the list (`backToList`, `select` null). An empty wide list
 *  has nothing to select and does not send the user back to a list that is not
 *  there. */
export function afterReloadList(
  selected: string | null,
  ids: readonly string[],
  wide: boolean,
): { select: string | null; backToList: boolean } {
  if (selected !== null && ids.includes(selected)) {
    return { select: selected, backToList: false };
  }
  if (!wide) {
    return { select: null, backToList: true };
  }
  return { select: ids.length > 0 ? ids[0] : null, backToList: false };
}

/** How the panel reacts to the typed result of a dialog action (UI-SPEC E4).
 *
 *  `null` is success: close the dialog and refetch the list from the server.
 *  `conflict` closes the dialog and shows the conflict banner; every other code
 *  keeps the dialog open with the mapped message, so a refused action never
 *  produces a half-applied dialog. `invalid_request` and any unknown code share
 *  the generic text, carrying the raw code for the `({code})` placeholder. */
export type ActionOutcome =
  | { close: true; refetch: true }
  | { close: true; banner: "conflict" }
  | { close: false; field: "name.invalid" }
  | { close: false; showGate: true }
  | { close: false; alert: "error.not_loaded" }
  | { close: false; alert: "forbidden.heading" }
  | { close: false; alert: "error.generic"; code: string };

/** Map the typed result of an action to what the dialog and panel do next. */
export function actionOutcome(code: string | null): ActionOutcome {
  if (code === null) {
    return { close: true, refetch: true };
  }
  switch (code) {
    case "conflict":
      return { close: true, banner: "conflict" };
    case "name_invalid":
      return { close: false, field: "name.invalid" };
    case "preview_needs_runs":
      return { close: false, showGate: true };
    case "not_loaded":
      return { close: false, alert: "error.not_loaded" };
    // `unauthorized` is a known ErrorCode: an action can fail with it when the
    // session loses admin mid-dialog. It shows the forbidden copy rather than
    // the generic "…({code})" text, which would print a bare `(unauthorized)`
    // and invite a retry that can only fail again (review !24).
    case "unauthorized":
      return { close: false, alert: "forbidden.heading" };
    default:
      return { close: false, alert: "error.generic", code };
  }
}

/** The dialogs whose submit label switches while a request is in flight. */
export type DialogKind =
  | "confirm"
  | "rename"
  | "merge"
  | "dismiss"
  | "capdel"
  | "capre"
  // The S29 undo dialog overrides both its cancel and its submit label, so this
  // kind's `${kind}.cancel` / `${kind}.cta` fallbacks are never resolved.
  | "mrgundo"
  // Phase 15: the back-fill preview dialog ("bkf") and the remove-history confirm
  // ("bkfrm"). Both override cancelLabelKey and submitLabel, so their
  // `${kind}.*` fallbacks are never resolved either.
  | "bkf"
  | "bkfrm"
  // Phase 20: the Training cancel confirm dialog. The dialog overrides both its
  // cancel and submit labels, so its `${kind}.*` fallbacks are never resolved
  // (like `mrgundo`).
  | "trcancel"
  // Phase 22: the device roll-back confirm dialog. It overrides both its cancel
  // and its submit label, so its `${kind}.*` fallbacks are never resolved either.
  | "rbk";

/** The submit label key of a dialog: its `*.cta` text, or `*.pending` while a
 *  request is in flight (UI-SPEC Dialogs, "submit label switches to its
 *  `*.pending` text"). */
export function submitLabelKey(dialog: DialogKind, pending: boolean): StringKey {
  return `${dialog}.${pending ? "pending" : "cta"}` as StringKey;
}

/** Whether a dialog may close on `escape` or a backdrop click (UI-SPEC E4 loading).
 *
 *  While a request is in flight both are ignored, so Escape and a backdrop click
 *  can never abandon a half-applied dialog. */
export function dialogMayClose(
  pending: boolean,
  trigger: "escape" | "backdrop",
): boolean {
  return !pending;
}

/** The advisory empty-name hint: true only when the trimmed value is empty.
 *
 *  It holds no length, character or normalisation rule (owner decision
 *  2026-11-28): the server's `normalise_name` is the only judge of a name, and
 *  the hint never blocks, alters or rejects a submit. A 65-code-point value is
 *  the server's decision, so it is not a hint. */
export function nameHint(raw: string): boolean {
  return raw.trim().length === 0;
}

/** The backend's rhythm selection (the five keys `rhythm_view` sends). */
export interface RhythmSelection {
  tod: { from_min: number; to_min: number } | null;
  weekdays: number[];
}

/** Which rhythm texts the Evidence card prints (UI-SPEC Evidence, Data rules).
 *
 *  It branches only on a null rhythm, a null `tod` and an empty `weekdays`
 *  list: the figures are the server's selection and the panel applies no
 *  run-count, weekday-count or concentration threshold of its own (owner
 *  decision 2026-11-28; REQUIREMENTS Out of Scope: review logic in the panel's
 *  frontend). */
export type RhythmBlock =
  | { tooFew: true }
  | { tooFew: false; tod: StringKey; weekdays: StringKey };

/** Map the server's rhythm selection to the Evidence card's rhythm texts. */
export function rhythmBlock(
  rhythm: RhythmSelection | null | undefined,
): RhythmBlock {
  if (rhythm === null || rhythm === undefined) {
    return { tooFew: true };
  }
  return {
    tooFew: false,
    tod:
      rhythm.tod === null || rhythm.tod === undefined
        ? "rhythm.tod_none"
        : "rhythm.tod_range",
    weekdays:
      rhythm.weekdays.length === 0
        ? "rhythm.weekdays_flat"
        : "rhythm.weekdays_top",
  };
}

/** Whether the Merge action is offered at all (UI-SPEC E2).
 *
 *  A merge needs a second candidate to pull in, so Merge is omitted while a
 *  single candidate is visible. */
export function mergeOffered(visibleCount: number): boolean {
  return visibleCount > 1;
}

/** Whether the merge dialog's submit is enabled: at least one candidate ticked
 *  (UI-SPEC E4 zero-one-many: "needs at least 1 tick"). */
export function mergeSubmitEnabled(tickedIds: readonly string[]): boolean {
  return tickedIds.length > 0;
}

/** The merge sources to send: the ticked rows only, in list order, never the
 *  target. The server re-resolves the target and every source (D-10). */
export function mergeSources(
  rows: readonly Pick<CandidateRow, "signature_id" | "expect">[],
  tickedIds: readonly string[],
  targetId: string,
): MergeSource[] {
  const ticked = new Set(tickedIds);
  return rows
    .filter(
      (row) => ticked.has(row.signature_id) && row.signature_id !== targetId,
    )
    .map((row) => ({ signature_id: row.signature_id, expect: row.expect }));
}

/** One row of the Compare picker (S4): where to point and how to label it.
 *
 *  ``kind`` is the target kind (candidate/device); ``type`` the artefact kind
 *  (switched/program), so the row's meta can read ``compare.kind_* · kind.*``. */
export interface ComparePickRow {
  kind: TargetKind;
  id: string;
  name: string | null;
  type: "switched" | "program";
}

/** The Compare picker's rows: candidates then devices, in server order, with the
 *  opener dropped (a compare of an item with itself is impossible; D-12). */
export function comparePickRows(
  candidates: readonly ComparePickRow[],
  devices: readonly ComparePickRow[],
  opener: { kind: TargetKind; id: string },
): ComparePickRow[] {
  return [...candidates, ...devices].filter(
    (row) => !(row.kind === opener.kind && row.id === opener.id),
  );
}

/** Whether the Compare picker's submit is enabled: a row must be chosen (S4). */
export function compareSubmitEnabled(
  choice: { kind: TargetKind; id: string } | null,
): boolean {
  return choice !== null;
}

/** The Dismiss dialog's initial focus (UI-SPEC Dialogs, E5): its cancel button,
 *  the "Keep candidate" safe default. Escape triggers the same cancel. */
export const dismissInitialFocus = "cancel" as const;

/** The banner types the panel stacks (UI-SPEC Banners, E7 overflow). */
export type BannerKind =
  | "reload_required"
  | "offline"
  | "conflict"
  | "action_error";

/** The banner flags the panel holds at once. */
export interface BannerFlags {
  reloadRequired: boolean;
  offline: boolean;
  conflict: boolean;
  actionError: boolean;
}

/** The banner order, top to bottom: reload-required, offline, conflict,
 *  action error (UI-SPEC Banners; E7: at most one of each type, 4 maximum,
 *  stacked 8 px apart). */
export function bannerStack(flags: BannerFlags): BannerKind[] {
  const out: BannerKind[] = [];
  if (flags.reloadRequired) out.push("reload_required");
  if (flags.offline) out.push("offline");
  if (flags.conflict) out.push("conflict");
  if (flags.actionError) out.push("action_error");
  return out;
}

/** Every action control is disabled while the connection is down or a request
 *  is in flight (UI-SPEC Banners Offline; threat T-10-26: an action sent while
 *  disconnected would race a reconnect). The control stays focusable. */
export function actionsDisabled(input: {
  connected: boolean;
  pending: boolean;
}): boolean {
  return !input.connected || input.pending;
}

/** Which surface a refresh or Check again failure uses (UI-SPEC E6 error): with
 *  no list yet the plan 10-05 list error state; with a list already shown the
 *  action-error banner, so the rows stay visible. */
export function refreshFailureSurface(hasRows: boolean): "list_error" | "action_error_banner" {
  return hasRows ? "action_error_banner" : "list_error";
}

/** The toast key of a completed action (UI-SPEC Copywriting toast.*). */
export function toastKey(action: DialogKind): StringKey {
  switch (action) {
    case "confirm":
      return "toast.confirmed";
    case "rename":
      return "toast.renamed";
    case "merge":
      return "toast.merged";
    case "dismiss":
      return "toast.dismissed";
    case "capdel":
      return "toast.capture_deleted";
    case "capre":
      return "toast.capture_reassigned";
    case "mrgundo":
      // The S29 undo's completion toast (S29 success); its dialog footer labels
      // come from the dialog's own hooks, not from `submitLabelKey`.
      return "toast.mrg_undone";
    case "bkf":
      // The Phase 15 preview dialog's completion toast (the write landed).
      return "toast.bkf_written";
    case "bkfrm":
      // The Phase 15 remove-history confirm's completion toast.
      return "toast.bkf_removed";
    case "trcancel":
      // The Training cancel dialog's toast is composed by the tab from
      // `cancelToastKey` (D-37); this kind never reaches `toastKey`, and the
      // cancelled wording is the closest completion toast.
      return "training.toast.cancelled";
    case "rbk":
      // The roll-back dialog's completion toast is raised by the panel with its
      // `{v}` placeholder; this kind never reaches `toastKey`, and the rolled-back
      // wording is the closest completion toast.
      return "dev.toast.rolled_back";
  }
}

/** The Delete capture dialog's initial focus (S11): its "Keep capture" cancel
 *  button, the safe default. Escape triggers the same cancel. */
export const capdelInitialFocus = "cancel" as const;

/** The row to select after a removal (UI-SPEC Selection and focus after an action).
 *
 *  The next row at the same index, the previous one when the removed row was
 *  last, `null` when the list is now empty. A still-present removed id (a
 *  refetch raced the action) keeps the current selection; an unknown id falls
 *  back to the first row. */
export function nextSelection(
  previousIds: readonly string[],
  removedId: string,
  currentIds: readonly string[],
): string | null {
  if (currentIds.length === 0) {
    return null;
  }
  // A refetch raced the action: the candidate is still listed, keep it.
  if (currentIds.includes(removedId)) {
    return removedId;
  }
  const index = previousIds.indexOf(removedId);
  if (index < 0) {
    // An unknown removed id falls back to the first row.
    return currentIds[0];
  }
  // The next row at the same index; past the end (other rows were removed
  // concurrently) the last remaining row, so a non-empty list never collapses
  // to no selection (review !24).
  const clamped = Math.min(index, currentIds.length - 1);
  return currentIds[index] ?? currentIds[clamped] ?? null;
}

/** Where selection and focus land after an action (UI-SPEC Selection and focus).
 *
 *  Rename keeps the selection, updates the name in place and returns focus to
 *  the Rename button. Confirm, Dismiss and Merge refetch the list, then select
 *  the returned row (or nothing when the list is empty) and move focus to that
 *  row, or to the list heading when empty. The single-pane layout returns to
 *  the list (`backToList`). Rename also refetches on success, so it goes through
 *  the same `nextSelection` guard: a refetch that raced the rename and dropped
 *  the candidate degrades exactly like the other actions (the next row, or the
 *  list in the single-pane layout) instead of returning a selection for a row
 *  that is gone and focus to a Rename button that no longer exists
 *  (review !24). */
export interface AfterAction {
  select: string | null;
  backToList: boolean;
  focus: "rename" | "row" | "heading";
}

export function afterAction(
  action: DialogKind,
  input: {
    previousIds: readonly string[];
    removedId: string;
    currentIds: readonly string[];
    wide: boolean;
  },
): AfterAction {
  const select = nextSelection(
    input.previousIds,
    input.removedId,
    input.currentIds,
  );
  // The normal rename case: the renamed candidate is still listed, so keep it
  // and return focus to its Rename button.
  if (action === "rename" && select === input.removedId) {
    return { select, backToList: false, focus: "rename" };
  }
  if (!input.wide) {
    return { select, backToList: true, focus: select === null ? "heading" : "row" };
  }
  return {
    select,
    backToList: false,
    focus: select === null ? "heading" : "row",
  };
}

/** Where focus lands after a run row (or tile) is removed (UI-SPEC S17/S18).
 *
 *  The next row's Dismiss button at the same index, the previous one when the
 *  removed row was last, and the runs heading (`tabindex="-1"`) when no row is
 *  left (or the removed key is not in the list). */
export type FocusTarget =
  | { kind: "item"; key: string }
  | { kind: "heading" };

export function focusAfterRemoval(
  keys: readonly string[],
  removedKey: string,
): FocusTarget {
  const index = keys.indexOf(removedKey);
  if (index < 0 || keys.length <= 1) {
    return { kind: "heading" };
  }
  const next = keys[index + 1] ?? keys[index - 1];
  return next === undefined ? { kind: "heading" } : { kind: "item", key: next };
}

/** The dismissal toast key (UI-SPEC S19): the below-minimum variant while the
 *  D-15 flag is set, else the plain dismissed sentence. */
export function dismissToastKey(belowMin: BelowMin | null | undefined): StringKey {
  return belowMin ? "toast.occ_dismissed_low" : "toast.occ_dismissed";
}

/** Whether a `Show all` expansion must be reset (review !24, UI-SPEC S17/S21).
 *
 *  True only when the target key (`"kind:id"` of the open detail) changed: a
 *  reused element showing another target collapses, while a re-read of the same
 *  target's occurrences keeps the expansion. */
export function expansionReset(
  prevKey: string | null | undefined,
  nextKey: string | null | undefined,
): boolean {
  return (prevKey ?? null) !== (nextKey ?? null);
}

/** The provenance line key of a dismissed run's owner (D-04, UI-SPEC S21).
 *
 *  `here` is the target being viewed, `other` another candidate or device
 *  (rendered with `{name}`), `gone` an owner that no longer exists. The panel
 *  never resolves owners itself: the read model sends the state. */
export function provenanceKey(owner: DismissedOwner): StringKey {
  switch (owner.state) {
    case "here":
      return "occ.from_here";
    case "other":
      return "occ.from_other";
    case "gone":
      return "occ.from_gone";
    default:
      // A future/unknown owner state from the websocket must not fall off the
      // switch as `undefined` (t() would throw on it during render); fall back to
      // the "owner gone" copy (review round 2, #19).
      return "occ.from_gone";
  }
}

/** Where focus lands after a run is restored from the dismissed list (S21).
 *
 *  The next Restore button at the same index (the removed row was not the last
 *  one), the disclosure button when the removed row was the last but the
 *  section remains, and the runs heading when the section disappears (N -> 0). */
export type RestoreFocusTarget =
  | { kind: "item"; key: string }
  | { kind: "disclosure" }
  | { kind: "heading" };

export function focusAfterRestore(
  ids: readonly string[],
  removedId: string,
  disclosureAvailable: boolean,
): RestoreFocusTarget {
  const index = ids.indexOf(removedId);
  const next = index >= 0 ? ids[index + 1] : undefined;
  if (next !== undefined && next !== removedId) {
    return { kind: "item", key: next };
  }
  return disclosureAvailable ? { kind: "disclosure" } : { kind: "heading" };
}

