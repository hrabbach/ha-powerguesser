// node:test suite for the pure panel rules in lib/ui-state.ts (UI-SPEC).
//
// Task 2 pins `showMenuToggle`; Task 3 extends this suite with `listView`,
// `keepSelection` and `initialSelection`, and later plans add theirs.
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  actionOutcome,
  actionsDisabled,
  afterAction,
  afterReloadList,
  bannerStack,
  comparePickRows,
  compareSubmitEnabled,
  detailOutcome,
  dialogMayClose,
  dismissInitialFocus,
  dismissToastKey,
  expansionReset,
  focusAfterRemoval,
  focusAfterRestore,
  initialSelection,
  keepSelection,
  listView,
  mergeOffered,
  mergeSources,
  mergeSubmitEnabled,
  nameHint,
  nextSelection,
  nextTab,
  provenanceKey,
  refreshFailureSurface,
  rhythmBlock,
  showMenuToggle,
  submitLabelKey,
  capdelInitialFocus,
  toastKey,
  type ComparePickRow,
} from "../src/lib/ui-state.ts";
import { type CandidateRow, type MergeCandidate } from "../src/lib/api.ts";

test("nextTab moves and wraps over review, capture, devices, share and training, mirrored in RTL, with Home and End", () => {
  // ArrowRight/ArrowLeft move to the next/previous tab and wrap at both ends
  // (D-13: training is the fifth and last tab).
  assert.equal(nextTab("review", "ArrowRight", false), "capture");
  assert.equal(nextTab("capture", "ArrowRight", false), "devices");
  assert.equal(nextTab("devices", "ArrowRight", false), "share");
  assert.equal(nextTab("share", "ArrowRight", false), "training");
  assert.equal(nextTab("training", "ArrowRight", false), "review");
  assert.equal(nextTab("training", "ArrowLeft", false), "share");
  assert.equal(nextTab("share", "ArrowLeft", false), "devices");
  assert.equal(nextTab("devices", "ArrowLeft", false), "capture");
  assert.equal(nextTab("review", "ArrowLeft", false), "training");
  // Mirrored in RTL (ArrowRight moves visually right, i.e. to the previous tab).
  assert.equal(nextTab("review", "ArrowRight", true), "training");
  assert.equal(nextTab("training", "ArrowRight", true), "share");
  assert.equal(nextTab("share", "ArrowRight", true), "devices");
  assert.equal(nextTab("devices", "ArrowRight", true), "capture");
  assert.equal(nextTab("review", "ArrowLeft", true), "capture");
  assert.equal(nextTab("share", "ArrowLeft", true), "training");
  assert.equal(nextTab("training", "ArrowLeft", true), "review");
  // Home and End jump to the first and last tab (the last tab is now training).
  assert.equal(nextTab("training", "Home", false), "review");
  assert.equal(nextTab("review", "End", false), "training");
  // Any other key keeps the current tab (and never throws).
  assert.equal(nextTab("review", "Enter", false), "review");
  assert.equal(nextTab("training", "Tab", false), "training");
  assert.equal(nextTab("review", " ", false), "review");
});

test("showMenuToggle shows the toggle only on narrow or an always-hidden sidebar", () => {
  assert.equal(showMenuToggle(true, "docked"), true);
  assert.equal(showMenuToggle(false, "always_hidden"), true);
  assert.equal(showMenuToggle(false, "docked"), false);
  assert.equal(showMenuToggle(false, undefined), false);
});

test("listView picks loading, populated, empty and every error state", () => {
  const r1 = { signature_id: "a" };
  assert.equal(listView({ rows: null, loading: true, error: null }).kind, "loading");

  // A refresh keeps the old rows visible under busy.
  const populated = listView({ rows: [r1], loading: true, error: null });
  assert.equal(populated.kind, "populated");
  assert.equal(populated.busy, true);
  assert.deepEqual(populated.rows, [r1]);

  assert.equal(listView({ rows: [], loading: false, error: null }).kind, "empty");
  assert.equal(
    listView({ rows: null, loading: false, error: "unauthorized" }).kind,
    "forbidden",
  );
  assert.equal(
    listView({ rows: null, loading: false, error: "not_loaded" }).kind,
    "not_loaded",
  );
  assert.equal(listView({ rows: null, loading: false, error: "unknown" }).kind, "error");
  // An error while rows are shown keeps the rows (populated).
  assert.equal(
    listView({ rows: [r1], loading: false, error: "unknown" }).kind,
    "populated",
  );
});

test("keepSelection keeps a selection only while it is listed", () => {
  assert.equal(keepSelection("b", ["a", "b"]), "b");
  assert.equal(keepSelection("x", ["a"]), null);
  assert.equal(keepSelection(null, ["a"]), null);
});

test("initialSelection selects the first row only in the two-pane layout", () => {
  assert.equal(initialSelection(["a", "b"], true), "a");
  assert.equal(initialSelection(["a"], false), null);
  assert.equal(initialSelection([], true), null);
});

test("detailOutcome maps conflict to the banner and every other code to error.generic", () => {
  assert.deepEqual(detailOutcome("conflict"), { banner: "conflict" });
  assert.deepEqual(detailOutcome("unknown"), {
    error: { key: "error.generic", code: "unknown" },
  });
  assert.deepEqual(detailOutcome("not_loaded"), {
    error: { key: "error.generic", code: "not_loaded" },
  });
});

test("afterReloadList keeps a still-listed selection, else selects first (wide) or returns to the list (narrow)", () => {
  assert.deepEqual(afterReloadList("b", ["a", "b"], true), {
    select: "b",
    backToList: false,
  });
  assert.deepEqual(afterReloadList("x", ["a", "b"], true), {
    select: "a",
    backToList: false,
  });
  assert.deepEqual(afterReloadList("x", ["a"], false), {
    select: null,
    backToList: true,
  });
  assert.deepEqual(afterReloadList("x", [], true), {
    select: null,
    backToList: false,
  });
});

test("actionOutcome closes and refetches on success, and maps every refusal", () => {
  assert.deepEqual(actionOutcome(null), { close: true, refetch: true });
  assert.deepEqual(actionOutcome("conflict"), { close: true, banner: "conflict" });
  assert.deepEqual(actionOutcome("name_invalid"), {
    close: false,
    field: "name.invalid",
  });
  assert.deepEqual(actionOutcome("preview_needs_runs"), {
    close: false,
    showGate: true,
  });
  assert.deepEqual(actionOutcome("not_loaded"), {
    close: false,
    alert: "error.not_loaded",
  });
  // A mid-dialog loss of admin (`unauthorized`) shows the forbidden copy, not
  // the generic "(unauthorized)" text (review !24).
  assert.deepEqual(actionOutcome("unauthorized"), {
    close: false,
    alert: "forbidden.heading",
  });
  assert.deepEqual(actionOutcome("invalid_request"), {
    close: false,
    alert: "error.generic",
    code: "invalid_request",
  });
  assert.deepEqual(actionOutcome("unknown"), {
    close: false,
    alert: "error.generic",
    code: "unknown",
  });
});

test("dialogMayClose is false for Escape and backdrop while a request is pending", () => {
  assert.equal(dialogMayClose(true, "escape"), false);
  assert.equal(dialogMayClose(true, "backdrop"), false);
  assert.equal(dialogMayClose(false, "escape"), true);
  assert.equal(dialogMayClose(false, "backdrop"), true);
});

test("submitLabelKey switches every dialog to its *.pending text while pending", () => {
  assert.equal(submitLabelKey("rename", false), "rename.cta");
  assert.equal(submitLabelKey("rename", true), "rename.pending");
  assert.equal(submitLabelKey("confirm", true), "confirm.pending");
  assert.equal(submitLabelKey("merge", true), "merge.pending");
  assert.equal(submitLabelKey("dismiss", true), "dismiss.pending");
});

test("nameHint is true only when the trimmed value is empty (advisory)", () => {
  assert.equal(nameHint(""), true);
  assert.equal(nameHint(" \t "), true);
  assert.equal(nameHint("Kettle"), false);
  // Length is the server's decision: a 65-code-point value is not a hint.
  assert.equal(nameHint("a".repeat(65)), false);
});

test("rhythmBlock branches only on a null rhythm, a null tod and empty weekdays", () => {
  assert.deepEqual(rhythmBlock(null), { tooFew: true });
  assert.deepEqual(rhythmBlock(undefined), { tooFew: true });

  // Small figures are never "too few": only a null rhythm is (owner decision).
  assert.deepEqual(
    rhythmBlock({
      tod: null,
      weekdays: [],
    }),
    { tooFew: false, tod: "rhythm.tod_none", weekdays: "rhythm.weekdays_flat" },
  );

  assert.deepEqual(
    rhythmBlock({ tod: { from_min: 390, to_min: 410 }, weekdays: [4, 0] }),
    { tooFew: false, tod: "rhythm.tod_range", weekdays: "rhythm.weekdays_top" },
  );
});

test("mergeOffered is false for a single visible candidate", () => {
  assert.equal(mergeOffered(0), false);
  assert.equal(mergeOffered(1), false);
  assert.equal(mergeOffered(2), true);
});

test("mergeSubmitEnabled needs at least one ticked candidate", () => {
  assert.equal(mergeSubmitEnabled([]), false);
  assert.equal(mergeSubmitEnabled(["b"]), true);
  assert.equal(mergeSubmitEnabled(["b", "c"]), true);
});

test("mergeSources sends the ticked rows in list order and drops the target", () => {
  const rows = [
    { signature_id: "a", expect: "ta" },
    { signature_id: "b", expect: "tb" },
    { signature_id: "c", expect: "tc" },
  ] as unknown as CandidateRow[];
  // Ticked out of list order: the sources still follow the list order.
  assert.deepEqual(mergeSources(rows, ["c", "b"], "a"), [
    { signature_id: "b", expect: "tb" },
    { signature_id: "c", expect: "tc" },
  ]);
  // A ticked id equal to the target is dropped.
  assert.deepEqual(mergeSources(rows, ["a", "b"], "a"), [
    { signature_id: "b", expect: "tb" },
  ]);
  assert.deepEqual(mergeSources(rows, [], "a"), []);
});

test("mergeSources accepts MergeCandidate rows as well as CandidateRow rows (S25)", () => {
  // The S25 device dialog feeds the same helper its merge_candidates: both row
  // kinds carry signature_id and expect, so the widened parameter must take a
  // MergeCandidate[] without a cast (review L502@3fab1ca).
  const rows: MergeCandidate[] = [
    { signature_id: "b", expect: "tb", name: "B", share_train: 0.4 },
    { signature_id: "c", expect: "tc", name: null, share_train: null },
  ];
  assert.deepEqual(mergeSources(rows, ["c", "b"], "a"), [
    { signature_id: "b", expect: "tb" },
    { signature_id: "c", expect: "tc" },
  ]);
});

test("comparePickRows drops the opener and keeps candidates then devices in order", () => {
  const candidates: ComparePickRow[] = [
    { kind: "candidate", id: "k", name: "Kettle", type: "switched" },
    { kind: "candidate", id: "o", name: "Oven", type: "switched" },
  ];
  const devices: ComparePickRow[] = [
    { kind: "device", id: "d1", name: "Toaster", type: "switched" },
  ];
  // The opener (Kettle) is excluded; candidates come before devices.
  assert.deepEqual(
    comparePickRows(candidates, devices, { kind: "candidate", id: "k" }),
    [
      { kind: "candidate", id: "o", name: "Oven", type: "switched" },
      { kind: "device", id: "d1", name: "Toaster", type: "switched" },
    ],
  );
  // A device opener excludes only that device.
  assert.deepEqual(
    comparePickRows(candidates, devices, { kind: "device", id: "d1" }),
    candidates,
  );
  // Nothing else exists: an empty list.
  assert.deepEqual(
    comparePickRows([candidates[0]], [], { kind: "candidate", id: "k" }),
    [],
  );
});

test("compareSubmitEnabled needs a chosen row", () => {
  assert.equal(compareSubmitEnabled(null), false);
  assert.equal(compareSubmitEnabled({ kind: "candidate", id: "o" }), true);
  assert.equal(compareSubmitEnabled({ kind: "device", id: "d1" }), true);
});

test("dismissInitialFocus is the cancel button (the safe default)", () => {
  assert.equal(dismissInitialFocus, "cancel");
});

test("bannerStack orders reload-required, offline, conflict, action error, each at most once", () => {
  assert.deepEqual(
    bannerStack({
      reloadRequired: true,
      offline: true,
      conflict: true,
      actionError: true,
    }),
    ["reload_required", "offline", "conflict", "action_error"],
  );
  assert.deepEqual(
    bannerStack({
      reloadRequired: false,
      offline: true,
      conflict: true,
      actionError: false,
    }),
    ["offline", "conflict"],
  );
  assert.deepEqual(
    bannerStack({
      reloadRequired: false,
      offline: false,
      conflict: false,
      actionError: false,
    }),
    [],
  );
});

test("actionsDisabled is true while disconnected or pending", () => {
  assert.equal(actionsDisabled({ connected: false, pending: false }), true);
  assert.equal(actionsDisabled({ connected: true, pending: true }), true);
  assert.equal(actionsDisabled({ connected: true, pending: false }), false);
  assert.equal(actionsDisabled({ connected: false, pending: true }), true);
});

test("refreshFailureSurface is the list error with no rows and the action-error banner with rows", () => {
  assert.equal(refreshFailureSurface(false), "list_error");
  assert.equal(refreshFailureSurface(true), "action_error_banner");
});

test("toastKey maps each action to its toast key", () => {
  assert.equal(toastKey("confirm"), "toast.confirmed");
  assert.equal(toastKey("rename"), "toast.renamed");
  assert.equal(toastKey("merge"), "toast.merged");
  assert.equal(toastKey("dismiss"), "toast.dismissed");
});

test("DialogKind accepts the Training cancel kind, keeping the label tables exhaustive (D-30, D-37)", () => {
  // The trcancel dialog overrides both footer labels in its own hooks, so the
  // `${kind}.*` fallbacks are never resolved; they only keep the union whole.
  assert.equal(submitLabelKey("trcancel", false), "trcancel.cta");
  assert.equal(submitLabelKey("trcancel", true), "trcancel.pending");
  assert.equal(toastKey("trcancel"), "training.toast.cancelled");
});

test("nextSelection picks the same index, the previous when last, null when empty", () => {
  // Same index: "b" was index 1, "c" is now index 1.
  assert.equal(nextSelection(["a", "b", "c"], "b", ["a", "c"]), "c");
  // Was last: take the previous.
  assert.equal(nextSelection(["a", "b", "c"], "c", ["a", "b"]), "b");
  // The list is now empty.
  assert.equal(nextSelection(["a"], "a", []), null);
  // A refetch raced the action: the candidate is still listed.
  assert.equal(nextSelection(["a", "b", "c"], "b", ["a", "b", "c"]), "b");
  // An unknown removed id falls back to the first row.
  assert.equal(nextSelection(["a", "b"], "x", ["a", "b"]), "a");
});

test("nextSelection clamps an index past the end instead of collapsing though rows remain", () => {
  // Other rows were removed concurrently, so the removed id's index now sits
  // past the end: the last remaining row is selected, never null while the list
  // is non-empty (review !24).
  assert.equal(nextSelection(["a", "b", "c", "d"], "c", ["a"]), "a");
  assert.equal(nextSelection(["a", "b", "c", "d"], "d", ["a", "b"]), "b");
  // Still null only when the list is genuinely empty.
  assert.equal(nextSelection(["a", "b"], "b", []), null);
});

test("afterAction keeps Rename and moves Confirm, Dismiss and Merge per the layout", () => {
  // Rename keeps the selection and returns focus to the Rename button.
  assert.deepEqual(
    afterAction("rename", {
      previousIds: ["a", "b"],
      removedId: "a",
      currentIds: ["a", "b"],
      wide: true,
    }),
    { select: "a", backToList: false, focus: "rename" },
  );
  assert.deepEqual(
    afterAction("rename", {
      previousIds: ["a", "b"],
      removedId: "a",
      currentIds: ["a", "b"],
      wide: false,
    }),
    { select: "a", backToList: false, focus: "rename" },
  );
  // Dismiss wide: select the next row and focus it.
  assert.deepEqual(
    afterAction("dismiss", {
      previousIds: ["a", "b"],
      removedId: "a",
      currentIds: ["b"],
      wide: true,
    }),
    { select: "b", backToList: false, focus: "row" },
  );
  // Dismiss narrow: back to the list, focus the next row.
  assert.deepEqual(
    afterAction("dismiss", {
      previousIds: ["a", "b"],
      removedId: "a",
      currentIds: ["b"],
      wide: false,
    }),
    { select: "b", backToList: true, focus: "row" },
  );
  // A removal that empties the list: nothing to select, focus the heading.
  assert.deepEqual(
    afterAction("confirm", {
      previousIds: ["a"],
      removedId: "a",
      currentIds: [],
      wide: true,
    }),
    { select: null, backToList: false, focus: "heading" },
  );
  assert.deepEqual(
    afterAction("merge", {
      previousIds: ["a", "b", "c"],
      removedId: "a",
      currentIds: ["a"],
      wide: true,
    }),
    { select: "a", backToList: false, focus: "row" },
  );
});

test("afterAction routes Rename through the same raced-removal guard as the others", () => {
  // Rename also refetches on success, so if the refetch raced it and dropped the
  // candidate, Rename must degrade like Confirm/Dismiss/Merge (the next row, or
  // the list in the single-pane layout) rather than return a selection for a row
  // that is gone and focus a Rename button that no longer exists (review !24).
  assert.deepEqual(
    afterAction("rename", {
      previousIds: ["a", "b", "c"],
      removedId: "b",
      currentIds: ["a", "c"],
      wide: true,
    }),
    { select: "c", backToList: false, focus: "row" },
  );
  assert.deepEqual(
    afterAction("rename", {
      previousIds: ["a", "b"],
      removedId: "b",
      currentIds: ["a"],
      wide: false,
    }),
    { select: "a", backToList: true, focus: "row" },
  );
  // A raced removal that empties the list focuses the heading, not a gone button.
  assert.deepEqual(
    afterAction("rename", {
      previousIds: ["a"],
      removedId: "a",
      currentIds: [],
      wide: true,
    }),
    { select: null, backToList: false, focus: "heading" },
  );
});

test("capdel/capre submit labels, toasts and the Delete initial focus", () => {
  assert.equal(submitLabelKey("capdel", true), "capdel.pending");
  assert.equal(submitLabelKey("capre", false), "capre.cta");
  assert.equal(toastKey("capdel"), "toast.capture_deleted");
  assert.equal(toastKey("capre"), "toast.capture_reassigned");
  // The Delete dialog's initial focus is its "Keep capture" cancel button.
  assert.equal(capdelInitialFocus, "cancel");
});

test("focusAfterRemoval picks the next row, the previous, or the heading", () => {
  // Removing a middle row focuses the next row's button.
  assert.deepEqual(focusAfterRemoval(["a", "b", "c"], "b"), {
    kind: "item",
    key: "c",
  });
  // Removing the last row focuses the previous one.
  assert.deepEqual(focusAfterRemoval(["a", "b", "c"], "c"), {
    kind: "item",
    key: "b",
  });
  // Removing the only row (or a key not in the list) focuses the heading.
  assert.deepEqual(focusAfterRemoval(["a"], "a"), { kind: "heading" });
  assert.deepEqual(focusAfterRemoval([], "a"), { kind: "heading" });
  assert.deepEqual(focusAfterRemoval(["a", "b"], "z"), { kind: "heading" });
});

test("dismissToastKey switches to the low variant only while below_min is set", () => {
  assert.equal(dismissToastKey(null), "toast.occ_dismissed");
  assert.equal(dismissToastKey(undefined), "toast.occ_dismissed");
  assert.equal(dismissToastKey({ n: 7, min: 8 }), "toast.occ_dismissed_low");
});

test("expansionReset is true only when the target key changes", () => {
  assert.equal(expansionReset("candidate:a", "candidate:a"), false);
  assert.equal(expansionReset("candidate:a", "candidate:b"), true);
  assert.equal(expansionReset(undefined, "device:x"), true);
  assert.equal(expansionReset("device:x", undefined), true);
  assert.equal(expansionReset(undefined, undefined), false);
});

test("provenanceKey maps the owner state to its occ.from_* key (D-04)", () => {
  assert.equal(provenanceKey({ kind: "candidate", name: null, state: "here" }), "occ.from_here");
  assert.equal(
    provenanceKey({ kind: "device", name: "Oven", state: "other" }),
    "occ.from_other",
  );
  assert.equal(
    provenanceKey({ kind: "candidate", name: null, state: "gone" }),
    "occ.from_gone",
  );
});

test("provenanceKey falls back to occ.from_gone for an unknown state (review round 2, #19)", () => {
  // The wire value is not validated: a future state must not fall off the switch
  // as `undefined` (t() would throw on it during render).
  const owner = { kind: "candidate", name: null, state: "surprise" } as unknown as Parameters<
    typeof provenanceKey
  >[0];
  assert.equal(provenanceKey(owner), "occ.from_gone");
});

test("focusAfterRestore picks the next Restore, then the disclosure, then the heading (S21)", () => {
  // The next row at the same index.
  assert.deepEqual(focusAfterRestore(["a", "b", "c"], "b", true), {
    kind: "item",
    key: "c",
  });
  // Removing the last row: the section remains, so the disclosure takes focus.
  assert.deepEqual(focusAfterRestore(["a", "b", "c"], "c", true), {
    kind: "disclosure",
  });
  // Removing the only row (N becomes 0): the section disappears, heading.
  assert.deepEqual(focusAfterRestore(["a"], "a", false), { kind: "heading" });
  // An unknown removed id falls back to the disclosure/heading, never an item.
  assert.deepEqual(focusAfterRestore(["a"], "z", true), { kind: "disclosure" });
  assert.deepEqual(focusAfterRestore(["a"], "z", false), { kind: "heading" });
});