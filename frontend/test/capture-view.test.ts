// Unit tests for the pure Capture-tab rules (UI-SPEC S6/S7/S8, PANEL-04).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  createEnabled,
  createOutcome,
  errorKey,
  failedKey,
  previewDisabledReason,
  previewKey,
  previewStale,
  resultOrder,
  shouldPoll,
  startReady,
  type ChosenTarget,
} from "../src/lib/capture-view.ts";
import type { CaptureView, PreviewView } from "../src/lib/api.ts";
import type { Draft } from "../src/lib/window-select.ts";

test("errorKey names each closed-set refusal code, null otherwise", () => {
  assert.equal(errorKey("invalid_name"), "cap.err.name");
  assert.equal(errorKey("target_unknown"), "cap.err.target");
  assert.equal(errorKey("target_ambiguous"), "cap.err.target");
  assert.equal(errorKey("store_full"), "cap.err.store_full");
  assert.equal(errorKey("already_open"), "cap.live.busy_elsewhere");
  // Each window code names its own cap.err.* key.
  assert.equal(errorKey("invalid_window"), "cap.err.invalid_window");
  assert.equal(errorKey("future_end"), "cap.err.future_end");
  assert.equal(errorKey("window_too_long"), "cap.err.window_too_long");
  assert.equal(errorKey("too_short_for_rate"), "cap.err.too_short_for_rate");
  assert.equal(errorKey("interval_too_coarse"), "cap.err.interval_too_coarse");
  assert.equal(errorKey("outside_buffer"), "cap.err.outside_buffer");
  assert.equal(errorKey("across_gap"), "cap.err.across_gap");
  assert.equal(errorKey("ambiguous_local_time"), "cap.err.ambiguous_local_time");
  assert.equal(errorKey("nonexistent_local_time"), "cap.err.nonexistent_local_time");
  // Anything else is null: the caller shows error.generic with the raw code.
  assert.equal(errorKey("busy"), null);
  assert.equal(errorKey("not_found"), null);
  assert.equal(errorKey("invalid_request"), null);
  assert.equal(errorKey(null), null);
  assert.equal(errorKey(undefined), null);
});

test("failedKey names the reason code, generic otherwise", () => {
  assert.equal(failedKey("no_off_edge"), "cap.live.failed.no_off_edge");
  assert.equal(failedKey("no_edge_pair"), "cap.live.failed.no_edge_pair");
  assert.equal(failedKey("timeout"), "cap.live.failed.timeout");
  assert.equal(failedKey("restart"), "cap.live.failed.restart");
  assert.equal(failedKey("metered_or_flat"), "cap.live.failed.metered_or_flat");
  assert.equal(failedKey("settle_error"), "cap.live.failed.generic");
  assert.equal(failedKey(null), "cap.live.failed.generic");
});

test("startReady needs a chosen target and, for a new device, a typed name", () => {
  assert.equal(startReady(null, ""), false);
  assert.equal(
    startReady({ kind: "candidate", id: "sig-1", name: "" }, ""),
    true,
  );
  assert.equal(startReady({ kind: "device", id: "dev-1", name: "" }, ""), true);
  // A new device is chosen but unnamed: Start is not ready yet.
  assert.equal(startReady({ kind: "new_device", id: "", name: "" }, ""), false);
  assert.equal(startReady({ kind: "new_device", id: "", name: "" }, "   "), false);
  assert.equal(startReady({ kind: "new_device", id: "", name: "" }, "Kettle"), true);
});

test("shouldPoll only while resolving, connected and visible", () => {
  assert.equal(shouldPoll("resolving", true, true), true);
  assert.equal(shouldPoll("resolving", false, true), false);
  assert.equal(shouldPoll("resolving", true, false), false);
  assert.equal(shouldPoll("recording", true, true), false);
  assert.equal(shouldPoll("idle", true, true), false);
  assert.equal(shouldPoll(null, true, true), false);
});

test("resultOrder is the fixed S8 live content order", () => {
  assert.deepEqual(resultOrder, [
    "verdict",
    "values",
    "trace",
    "similar",
    "twin",
    "earlier",
    "actions",
  ]);
});

// --- S8 preview / Create flow (D-01, D-02) ----------------------------------

const CANDIDATE: ChosenTarget = { kind: "candidate", id: "sig-1", name: "" };
const NEW_DEVICE: ChosenTarget = { kind: "new_device", id: "", name: "Kettle" };
const DRAG: Draft = {
  start: { ms: 1_700_000_000_000, typed: null },
  end: { ms: 1_700_000_600_000, typed: null },
};

test("previewKey binds the draft edges and the target", () => {
  assert.equal(previewKey(null, null), "none~none~none");
  // Same instant but a typed edge is a different request than a dragged one.
  const typed: Draft = {
    start: { ms: 1_700_000_000_000, typed: "2026-10-25T02:30:00" },
    end: { ms: 1_700_000_600_000, typed: null },
  };
  assert.notEqual(previewKey(DRAG, CANDIDATE), previewKey(typed, CANDIDATE));
  // A target change is a different request.
  assert.notEqual(previewKey(DRAG, CANDIDATE), previewKey(DRAG, NEW_DEVICE));
  // An unchanged request has an equal key.
  assert.equal(previewKey(DRAG, CANDIDATE), previewKey({ ...DRAG }, CANDIDATE));
  // A new-device target keys on the typed name, an existing one on its id.
  assert.notEqual(
    previewKey(DRAG, NEW_DEVICE),
    previewKey(DRAG, { kind: "new_device", id: "", name: "Toaster" }),
  );
});

test("previewStale is false with no shown preview and true on any key change", () => {
  assert.equal(previewStale(null, "k"), false);
  assert.equal(previewStale("k", "k"), false);
  assert.equal(previewStale("k", "k2"), true);
});

test("previewDisabledReason needs a target, both edges and a connection", () => {
  assert.equal(previewDisabledReason(null, DRAG, true), "cap.target.hint");
  assert.equal(previewDisabledReason(CANDIDATE, null, true), "win.status_none");
  assert.equal(
    previewDisabledReason(
      CANDIDATE,
      { start: { ms: null, typed: "x" }, end: { ms: 1, typed: null } },
      true,
    ),
    "win.status_none",
  );
  assert.equal(previewDisabledReason(CANDIDATE, DRAG, false), "banner.offline");
  assert.equal(previewDisabledReason(CANDIDATE, DRAG, true), null);
});

test("createEnabled is true for every verdict except none", () => {
  assert.equal(createEnabled("clean", false, false, true, CANDIDATE, ""), true);
  assert.equal(createEnabled("contaminated", false, false, true, CANDIDATE, ""), true);
  assert.equal(createEnabled("ambiguous", false, false, true, CANDIDATE, ""), true);
  assert.equal(createEnabled("none", false, false, true, CANDIDATE, ""), false);
  assert.equal(createEnabled(null, false, false, true, CANDIDATE, ""), false);
  // Stale, pending and offline each block it.
  assert.equal(createEnabled("clean", true, false, true, CANDIDATE, ""), false);
  assert.equal(createEnabled("clean", false, true, true, CANDIDATE, ""), false);
  assert.equal(createEnabled("clean", false, false, false, CANDIDATE, ""), false);
  // No target, or an unnamed new device, blocks it too.
  assert.equal(createEnabled("clean", false, false, true, null, ""), false);
  assert.equal(createEnabled("clean", false, false, true, NEW_DEVICE, "   "), false);
  assert.equal(createEnabled("clean", false, false, true, NEW_DEVICE, "Kettle"), true);
});

test("createOutcome maps saved, resnap, refused and a rejected call", () => {
  const capture = { capture_id: "cap-1" } as unknown as CaptureView;
  const preview = { verdict: "clean" } as unknown as PreviewView;

  assert.deepEqual(createOutcome({ ok: true, capture }), { kind: "saved", capture });
  // A resnap refusal carries the fresh preview to accept.
  assert.deepEqual(
    createOutcome({ ok: false, refused: { code: "resnap", details: {} }, preview }),
    { kind: "resnap", preview },
  );
  // Another refusal names its cap.err.* key with numeric details.
  assert.deepEqual(
    createOutcome({ ok: false, refused: { code: "window_too_long", details: { max_hours: 6 } } }),
    { kind: "error", key: "cap.err.window_too_long", params: { max_hours: 6 } },
  );
  // An unmapped refusal falls back to error.generic with the code.
  assert.deepEqual(
    createOutcome({ ok: false, refused: { code: "busy", details: {} } }),
    { kind: "error", key: "error.generic", params: { code: "busy" } },
  );
  // A rejected call is conflict on a conflict code, else error.generic.
  assert.deepEqual(createOutcome(null, { code: "conflict" }), { kind: "conflict" });
  assert.deepEqual(createOutcome(null, new Error("boom")), {
    kind: "error",
    key: "error.generic",
    params: { code: "unknown" },
  });
  assert.deepEqual(createOutcome(null), {
    kind: "error",
    key: "error.generic",
    params: { code: "unknown" },
  });
  // A resnap refusal without a preview is not a resnap outcome.
  assert.deepEqual(createOutcome({ ok: false, refused: { code: "resnap", details: {} } }), {
    kind: "error",
    key: "error.generic",
    params: { code: "resnap" },
  });
  // A null error slot (the panel initialises `error = null`) means "no error":
  // the answer is read, so a saved capture or a resnap is never misreported as
  // an unknown failure (the row-23 live-container find).
  assert.deepEqual(createOutcome({ ok: true, capture }, null), { kind: "saved", capture });
  assert.deepEqual(
    createOutcome({ ok: false, refused: { code: "resnap", details: {} }, preview }, null),
    { kind: "resnap", preview },
  );
});
