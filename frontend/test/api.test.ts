// node:test suite for the typed API error mapping and the mutation wrappers (D-08, D-10).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  compareTargets,
  confirmCandidate,
  createCapture,
  dismissCandidate,
  dismissOccurrence,
  restoreOccurrence,
  acceptProposal,
  discardProposal,
  cancelCapture,
  captureResidual,
  captureState,
  captureTrace,
  deleteCapture,
  previewCapture,
  reassignCapture,
  startCapture,
  stopCapture,
  errorCode,
  getDevice,
  getReport,
  listDevices,
  loadTraces,
  mergeCandidates,
  rawCode,
  renameCandidate,
  startMerge,
  undoMerge,
  type CandidateRow,
  type HomeAssistant,
  type MergeCandidate,
  type MergeOutcome,
  type MergeSource,
  type MergeTarget,
  type MergeUndo,
  type PendingMerge,
} from "../src/lib/api.ts";
import type { Draft } from "../src/lib/window-select.ts";

/** A stub `hass` whose `callWS` records every message it is handed. */
function recordingHass(): {
  hass: HomeAssistant;
  messages: Record<string, unknown>[];
} {
  const messages: Record<string, unknown>[] = [];
  const hass = {
    language: "en",
    connected: true,
    config: { time_zone: "UTC" },
    callWS: async <T>(msg: Record<string, unknown>): Promise<T> => {
      messages.push(msg);
      return null as T;
    },
  } as unknown as HomeAssistant;
  return { hass, messages };
}

const TOKEN = "ABCDEFGHIJKLMNOP";
const ROW = {
  signature_id: "sig-1",
  expect: TOKEN,
} as unknown as CandidateRow;

const KNOWN = [
  "conflict",
  "name_invalid",
  "preview_needs_runs",
  "invalid_request",
  "not_loaded",
  "unauthorized",
  "plug_confirm_required",
];

test("errorCode maps every known server code to itself (both reject shapes)", () => {
  for (const code of KNOWN) {
    assert.equal(errorCode({ code }), code);
    assert.equal(errorCode({ error: { code } }), code);
    assert.equal(errorCode(Object.assign(new Error("boom"), { code })), code);
  }
});

test("errorCode maps anything else, including a missing code, to unknown", () => {
  assert.equal(errorCode({ code: "weird" }), "unknown");
  assert.equal(errorCode({}), "unknown");
  assert.equal(errorCode(undefined), "unknown");
  assert.equal(errorCode(null), "unknown");
  assert.equal(errorCode(new Error("boom")), "unknown");
  assert.equal(errorCode("nope"), "unknown");
});

test("rawCode returns the server code string or unknown", () => {
  assert.equal(rawCode({ code: "conflict" }), "conflict");
  assert.equal(rawCode({ error: { code: "not_loaded" } }), "not_loaded");
  assert.equal(rawCode({ code: "" }), "unknown");
  assert.equal(rawCode(null), "unknown");
});

test("renameCandidate sends the type, signature_id, expect and the name exactly as typed", async () => {
  const { hass, messages } = recordingHass();
  await renameCandidate(hass, ROW, "  a  ");
  assert.deepEqual(messages[0], {
    type: "powerguesser/review/rename",
    signature_id: "sig-1",
    expect: TOKEN,
    name: "  a  ",
  });
});

test("confirmCandidate sends the type, signature_id, expect, name and override", async () => {
  const { hass, messages } = recordingHass();
  await confirmCandidate(hass, ROW, "Kettle", true);
  assert.deepEqual(messages[0], {
    type: "powerguesser/review/confirm",
    signature_id: "sig-1",
    expect: TOKEN,
    name: "Kettle",
    override: true,
  });
});

test("dismissCandidate sends the type, signature_id and expect", async () => {
  const { hass, messages } = recordingHass();
  await dismissCandidate(hass, ROW);
  assert.deepEqual(messages[0], {
    type: "powerguesser/review/dismiss",
    signature_id: "sig-1",
    expect: TOKEN,
  });
});

test("mergeCandidates sends the target's signature_id/expect and every source", async () => {
  const { hass, messages } = recordingHass();
  const sources: MergeSource[] = [
    { signature_id: "sig-2", expect: "SOURCE_TOKEN_TWO" },
    { signature_id: "sig-3", expect: "SOURCE_THREE_TOK" },
  ];
  await mergeCandidates(hass, ROW, sources);
  assert.deepEqual(messages[0], {
    type: "powerguesser/review/merge",
    signature_id: "sig-1",
    expect: TOKEN,
    sources: [
      { signature_id: "sig-2", expect: "SOURCE_TOKEN_TWO" },
      { signature_id: "sig-3", expect: "SOURCE_THREE_TOK" },
    ],
  });
});

test("loadTraces sends the type, target and the starts", async () => {
  const { hass, messages } = recordingHass();
  await loadTraces(hass, { kind: "candidate", id: "sig-1" }, [10, 20, 30]);
  assert.deepEqual(messages[0], {
    type: "powerguesser/traces",
    target: { kind: "candidate", id: "sig-1" },
    starts: [10, 20, 30],
  });
});

test("listDevices sends the devices/list type (PANEL-05)", async () => {
  const { hass, messages } = recordingHass();
  await listDevices(hass);
  assert.deepEqual(messages[0], { type: "powerguesser/devices/list" });
});

test("getDevice sends the devices/detail type and the uuid (PANEL-05)", async () => {
  const { hass, messages } = recordingHass();
  await getDevice(hass, "dev-1");
  assert.deepEqual(messages[0], {
    type: "powerguesser/devices/detail",
    uuid: "dev-1",
  });
});

test("acceptProposal sends exactly the type, uuid and expect (PROP-01, D-03)", async () => {
  const { hass, messages } = recordingHass();
  await acceptProposal(hass, "dev-1", "2026-11-19T00:00:00+00:00");
  assert.deepEqual(messages[0], {
    type: "powerguesser/devices/proposal/accept",
    uuid: "dev-1",
    expect: "2026-11-19T00:00:00+00:00",
  });
});

test("discardProposal sends exactly the type, uuid and expect (PROP-01, D-03)", async () => {
  const { hass, messages } = recordingHass();
  await discardProposal(hass, "dev-2", "2026-11-20T00:00:00+00:00");
  assert.deepEqual(messages[0], {
    type: "powerguesser/devices/proposal/discard",
    uuid: "dev-2",
    expect: "2026-11-20T00:00:00+00:00",
  });
});

test("getReport sends the devices/report type (PANEL-05)", async () => {
  const { hass, messages } = recordingHass();
  await getReport(hass);
  assert.deepEqual(messages[0], { type: "powerguesser/devices/report" });
});

test("compareTargets sends the type and the two targets (D-12)", async () => {
  const { hass, messages } = recordingHass();
  await compareTargets(
    hass,
    { kind: "candidate", id: "sig-1" },
    { kind: "device", id: "dev-1" },
  );
  assert.deepEqual(messages[0], {
    type: "powerguesser/compare",
    a: { kind: "candidate", id: "sig-1" },
    b: { kind: "device", id: "dev-1" },
  });
});

test("the capture wrappers send only their own fields (PANEL-04, T-11-19)", async () => {
  const { hass, messages } = recordingHass();
  await captureState(hass);
  await startCapture(hass, "candidate", "sig-1");
  await stopCapture(hass, "cap-1");
  await cancelCapture(hass, "cap-1");
  await captureTrace(hass, "cap-1");
  await deleteCapture(hass, "cap-1");
  await reassignCapture(hass, "cap-1", "new_device", "Kettle");
  assert.deepEqual(messages[0], { type: "powerguesser/capture/state" });
  assert.deepEqual(messages[1], {
    type: "powerguesser/capture/start",
    target_type: "candidate",
    target: "sig-1",
  });
  assert.deepEqual(messages[2], {
    type: "powerguesser/capture/stop",
    capture_id: "cap-1",
  });
  assert.deepEqual(messages[3], {
    type: "powerguesser/capture/cancel",
    capture_id: "cap-1",
  });
  assert.deepEqual(messages[4], {
    type: "powerguesser/capture/trace",
    capture_id: "cap-1",
  });
  assert.deepEqual(messages[5], {
    type: "powerguesser/capture/delete",
    capture_id: "cap-1",
  });
  assert.deepEqual(messages[6], {
    type: "powerguesser/capture/reassign",
    capture_id: "cap-1",
    target_type: "new_device",
    target: "Kettle",
  });
});

test("captureResidual sends the range and only an end_ms when given (S9)", async () => {
  const { hass, messages } = recordingHass();
  await captureResidual(hass, 3600);
  await captureResidual(hass, 21600, 1_700_000_000_000);
  assert.deepEqual(messages[0], {
    type: "powerguesser/capture/residual",
    range_s: 3600,
  });
  assert.deepEqual(messages[1], {
    type: "powerguesser/capture/residual",
    range_s: 21600,
    end_ms: 1_700_000_000_000,
  });
});

test("previewCapture sends the edges through sendValue and the target (S8 preview)", async () => {
  const { hass, messages } = recordingHass();
  const onMs = Date.UTC(2026, 10, 21, 20, 0, 0);
  const offMs = Date.UTC(2026, 10, 21, 20, 10, 0);
  const drag: Draft = {
    start: { ms: onMs, typed: null },
    end: { ms: offMs, typed: null },
  };
  await previewCapture(hass, drag, "new_device", "Kettle");
  assert.deepEqual(messages[0], {
    type: "powerguesser/capture/preview",
    start: new Date(onMs).toISOString(),
    end: new Date(offMs).toISOString(),
    target_type: "new_device",
    target: "Kettle",
  });
  // A typed edge travels as its naive text (F9), so the DST refusal still fires.
  const typed: Draft = {
    start: { ms: 0, typed: "2026-10-25T02:30:00" },
    end: { ms: null, typed: "" },
  };
  await previewCapture(hass, typed, "candidate", "sig-1");
  assert.deepEqual(messages[1], {
    type: "powerguesser/capture/preview",
    start: "2026-10-25T02:30:00",
    end: "",
    target_type: "candidate",
    target: "sig-1",
  });
});

test("createCapture carries the previewed rise and fall ms (D-02)", async () => {
  const { hass, messages } = recordingHass();
  const onMs = Date.UTC(2026, 10, 21, 20, 0, 0);
  const offMs = Date.UTC(2026, 10, 21, 20, 10, 0);
  const draft: Draft = {
    start: { ms: onMs, typed: null },
    end: { ms: offMs, typed: null },
  };
  await createCapture(hass, draft, "device", "dev-1", {
    rise_ms: 1_700_000_000_000,
    fall_ms: 1_700_000_600_000,
  });
  assert.deepEqual(messages[0], {
    type: "powerguesser/capture/create",
    start: new Date(onMs).toISOString(),
    end: new Date(offMs).toISOString(),
    target_type: "device",
    target: "dev-1",
    expect_rise_ms: 1_700_000_000_000,
    expect_fall_ms: 1_700_000_600_000,
  });
  // A verdict-none preview carries null expects.
  await createCapture(hass, draft, "new_device", "Kettle", {
    rise_ms: null,
    fall_ms: null,
  });
  assert.deepEqual(messages[1], {
    type: "powerguesser/capture/create",
    start: new Date(onMs).toISOString(),
    end: new Date(offMs).toISOString(),
    target_type: "new_device",
    target: "Kettle",
    expect_rise_ms: null,
    expect_fall_ms: null,
  });
});

test("dismissOccurrence sends exactly the target, start and confirm flag (DISM-01)", async () => {
  const { hass, messages } = recordingHass();
  await dismissOccurrence(hass, { kind: "candidate", id: "sig" }, 123, false);
  assert.deepEqual(messages[0], {
    type: "powerguesser/occurrence/dismiss",
    target_kind: "candidate",
    target_id: "sig",
    start_ms: 123,
    confirm_plug_run: false,
  });
  await dismissOccurrence(hass, { kind: "device", id: "dev-1" }, 456, true);
  assert.deepEqual(messages[1], {
    type: "powerguesser/occurrence/dismiss",
    target_kind: "device",
    target_id: "dev-1",
    start_ms: 456,
    confirm_plug_run: true,
  });
});

test("restoreOccurrence sends the tombstone id, never the protocol id (DISM-04)", async () => {
  const { hass, messages } = recordingHass();
  await restoreOccurrence(hass, "abc");
  assert.deepEqual(messages[0], {
    type: "powerguesser/occurrence/restore",
    tombstone_id: "abc",
  });
  assert.ok(
    !("id" in (messages[0] as Record<string, unknown>)),
    "the restore field must be tombstone_id, not id (Plan 04 rename)",
  );
});

// --- Phase 14 merge contract (MRG-04, MRG-05, MRG-07) -----------------------

/** A typed fixture of each of the five merge interfaces (Plan 14-05). These
 *  compile under `tsc` and pin the named field set the parity test reads from
 *  api.ts; MergeCandidate carries `share_train`, not `share` (review
 *  L479/L502@3fab1ca). */
const MERGE_CANDIDATE: MergeCandidate = {
  signature_id: "sig-2",
  expect: "CAND_TOKEN________",
  name: "Kettle",
  share_train: 0.42,
};
const MERGE_TARGET: MergeTarget = {
  uuid: "dev-1",
  name: "Oven",
  unvalidated: false,
  via: "class_holdout",
  merge_pending: false,
  expect_v: 3,
};
const MERGE_OUTCOME: MergeOutcome = {
  reason: "gate_failed",
  at_ms: 1_700_000_000_000,
  current_S: 0.81,
  new_S: 0.79,
  target_name: "Oven",
};
const PENDING_MERGE: PendingMerge = { names: ["Kettle"], requested_at_ms: 1 };
const MERGE_UNDO: MergeUndo = {
  state: "available",
  merged_names: ["Kettle"],
  accepted_at_ms: 2,
  expect_v: 3,
};

test("the five merge interfaces compile with their named fields (MRG-04)", () => {
  assert.equal(MERGE_CANDIDATE.share_train, 0.42);
  assert.equal(MERGE_TARGET.expect_v, 3);
  assert.equal(MERGE_OUTCOME.reason, "gate_failed");
  assert.equal(PENDING_MERGE.names.length, 1);
  assert.equal(MERGE_UNDO.state, "available");
});

test("startMerge sends the type, uuid, expect_v and every source (MRG-04, D-09)", async () => {
  const { hass, messages } = recordingHass();
  const sources: MergeSource[] = [
    { signature_id: "sig-2", expect: "CAND_TOKEN________" },
    { signature_id: "sig-3", expect: "CAND_THREE_TOKEN__" },
  ];
  await startMerge(hass, "dev-1", 3, sources);
  assert.deepEqual(messages[0], {
    type: "powerguesser/devices/merge/start",
    uuid: "dev-1",
    expect_v: 3,
    sources: [
      { signature_id: "sig-2", expect: "CAND_TOKEN________" },
      { signature_id: "sig-3", expect: "CAND_THREE_TOKEN__" },
    ],
  });
});

test("undoMerge sends exactly the type, uuid and expect_v (MRG-07, D-15)", async () => {
  const { hass, messages } = recordingHass();
  await undoMerge(hass, "dev-1", 4);
  assert.deepEqual(messages[0], {
    type: "powerguesser/devices/merge/undo",
    uuid: "dev-1",
    expect_v: 4,
  });
});