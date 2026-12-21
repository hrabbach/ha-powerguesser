// node:test suite for the typed API error mapping and the mutation wrappers (D-08, D-10).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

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
import {
  cancelBackfill,
  getBackfillState,
  removeBackfill,
  startBackfillPreview,
  writeBackfill,
} from "../src/lib/api.ts";
import type { Draft } from "../src/lib/window-select.ts";
import * as shareApi from "../src/lib/api.ts";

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

// --- Phase 15 back-fill contract (BKF-01..05) -------------------------------

test("writeBackfill sends exactly the type, uuid, expect and acknowledge_estimate", async () => {
  const { hass, messages } = recordingHass();
  await writeBackfill(hass, "dev-1", TOKEN, true);
  assert.deepEqual(messages[0], {
    type: "powerguesser/backfill/write",
    uuid: "dev-1",
    expect: TOKEN,
    acknowledge_estimate: true,
  });
});

test("removeBackfill sends the type, uuid and the written_at token (D-11)", async () => {
  const { hass, messages } = recordingHass();
  await removeBackfill(hass, "dev-1", "2026-01-01T00:00:00+00:00");
  assert.deepEqual(messages[0], {
    type: "powerguesser/backfill/remove",
    uuid: "dev-1",
    expect: "2026-01-01T00:00:00+00:00",
  });
});

test("getBackfillState, startBackfillPreview and cancelBackfill send only type and uuid", async () => {
  const { hass, messages } = recordingHass();
  await getBackfillState(hass, "dev-1");
  await startBackfillPreview(hass, "dev-1");
  await cancelBackfill(hass, "dev-1");
  assert.deepEqual(messages[0], {
    type: "powerguesser/backfill/state",
    uuid: "dev-1",
  });
  assert.deepEqual(messages[1], {
    type: "powerguesser/backfill/preview",
    uuid: "dev-1",
  });
  assert.deepEqual(messages[2], {
    type: "powerguesser/backfill/cancel",
    uuid: "dev-1",
  });
});
// --- Phase 16 Share contract (SHARE-01, SHARE-04; D-09, D-17) ---------------

const SHARE_ID = "0123456789abcdef".repeat(4);

/** The api.ts source, for the pins that no runtime call can show. */
function apiSource(): string {
  return readFileSync(new URL("../src/lib/api.ts", import.meta.url), "utf8");
}

/** The body of `export interface <name> { ... }` (brace counted). */
function interfaceBlock(source: string, name: string): string {
  const start = source.indexOf(`export interface ${name} {`);
  assert.ok(start >= 0, `${name} is declared`);
  let depth = 0;
  for (let i = source.indexOf("{", start); i < source.length; i += 1) {
    if (source[i] === "{") {
      depth += 1;
    } else if (source[i] === "}") {
      depth -= 1;
      if (depth === 0) {
        return source.slice(start, i + 1);
      }
    }
  }
  return assert.fail(`${name} is not closed`);
}

/** A stub `hass` whose `fetchWithAuth` records its arguments and answers `answer`. */
function fetchingHass(answer: () => Response): {
  hass: HomeAssistant;
  calls: unknown[][];
} {
  const calls: unknown[][] = [];
  const hass = {
    language: "en",
    connected: true,
    config: { time_zone: "UTC" },
    callWS: async <T>(): Promise<T> => null as T,
    fetchWithAuth: async (...args: unknown[]): Promise<Response> => {
      calls.push(args);
      return answer();
    },
  } as unknown as HomeAssistant;
  return { hass, calls };
}

test("SHARE_CATEGORIES equals the prompts.py CATEGORIES tuple, in order", () => {
  const source = readFileSync(
    new URL(
      "../../custom_components/powerguesser/engine/learning/prompts.py",
      import.meta.url,
    ),
    "utf8",
  );
  const block = source.match(/^CATEGORIES:[^=]*=\s*\(([\s\S]*?)\)/m);
  assert.ok(block, "CATEGORIES not found in prompts.py");
  const python = [...block[1].matchAll(/"([a-z_]+)"/g)].map((m) => m[1]);
  assert.equal(python.length, 15);
  assert.deepEqual([...shareApi.SHARE_CATEGORIES], python);
});

test("the Share websocket wrappers send exactly their documented messages", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.getShareState(hass);
  await shareApi.startShareBuild(hass);
  await shareApi.setShareConsent(hass, true);
  await shareApi.setShareCategory(hass, {
    kind: "candidate",
    id: "sig-1",
    category: "kettle",
    expect: TOKEN,
  });
  assert.deepEqual(messages, [
    { type: "powerguesser/share/state" },
    { type: "powerguesser/share/build" },
    { type: "powerguesser/share/set_consent", window: true },
    {
      type: "powerguesser/share/set_category",
      kind: "candidate",
      target_id: "sig-1",
      category: "kettle",
      expect: TOKEN,
    },
  ]);
});

test("uploadConsent sends exactly the five documented keys, with a null host sent as null (UPL-01, D-07)", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.uploadConsent(hass, {
    consent_text_version: 1,
    schema_version: 1,
    host: "collect.example.test",
  });
  // A null host (an invalid server-side override) typechecks and is sent as null,
  // so the server refuses it as consent_mismatch itself.
  await shareApi.uploadConsent(hass, {
    consent_text_version: 1,
    schema_version: 1,
    host: null,
  });
  assert.deepEqual(messages, [
    {
      type: "powerguesser/share/upload_consent",
      occupants: true,
      consent_text_version: 1,
      schema_version: 1,
      host: "collect.example.test",
    },
    {
      type: "powerguesser/share/upload_consent",
      occupants: true,
      consent_text_version: 1,
      schema_version: 1,
      host: null,
    },
  ]);
  for (const message of messages) {
    assert.deepEqual(
      Object.keys(message).sort(),
      ["consent_text_version", "host", "occupants", "schema_version", "type"],
      "no key beyond the five; never the reserved id key",
    );
  }
});

test("uploadConsent answers a typed refusal as a value, not a rejection (like startShareBuild)", async () => {
  const refused = {
    ok: false,
    refused: { code: "consent_mismatch", details: {} },
  };
  const hass = {
    language: "en",
    connected: true,
    config: { time_zone: "UTC" },
    callWS: async <T>(): Promise<T> => refused as T,
  } as unknown as HomeAssistant;
  const result = await shareApi.uploadConsent(hass, {
    consent_text_version: 1,
    schema_version: 1,
    host: null,
  });
  assert.deepEqual(result, refused);
  assert.equal(result.ok, false);
  assert.ok(
    apiSource().includes("host: string | null;"),
    "the host fact is string | null (an invalid override has no host)",
  );
});

test("uploadRevoke sends only the type key and answers a typed refusal as a value (UPL-03, D-04)", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.uploadRevoke(hass);
  assert.deepEqual(messages, [{ type: "powerguesser/share/upload_revoke" }]);
  assert.deepEqual(
    Object.keys(messages[0]!),
    ["type"],
    "the revoke carries no fact: nothing to echo, nothing to mismatch",
  );
  const refused = {
    ok: false,
    refused: { code: "invalid_request", details: {} },
  };
  const refusing = {
    language: "en",
    connected: true,
    config: { time_zone: "UTC" },
    callWS: async <T>(): Promise<T> => refused as T,
  } as unknown as HomeAssistant;
  const result = await shareApi.uploadRevoke(refusing);
  assert.deepEqual(result, refused);
  assert.equal(result.ok, false);
});

test("uploadNow sends exactly {type, build_id}, never a key named id, and answers a typed refusal as a value (UPL-01, T-17-28)", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.uploadNow(hass, SHARE_ID);
  assert.deepEqual(messages, [
    { type: "powerguesser/share/upload_now", build_id: SHARE_ID },
  ]);
  assert.deepEqual(
    Object.keys(messages[0]!).sort(),
    ["build_id", "type"],
    "the shown build id is the only fact; `id` is the reserved websocket message id",
  );
  const refused = {
    ok: false,
    refused: { code: "stale_build", details: {} },
  };
  const refusing = {
    language: "en",
    connected: true,
    config: { time_zone: "UTC" },
    callWS: async <T>(): Promise<T> => refused as T,
  } as unknown as HomeAssistant;
  const result = await shareApi.uploadNow(refusing, SHARE_ID);
  assert.deepEqual(result, refused);
  assert.equal(result.ok, false);
});

test("uploadSchedule sends exactly {type, enabled} as a boolean and answers a typed refusal as a value (UPL-02)", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.uploadSchedule(hass, true);
  await shareApi.uploadSchedule(hass, false);
  assert.deepEqual(messages, [
    { type: "powerguesser/share/upload_schedule", enabled: true },
    { type: "powerguesser/share/upload_schedule", enabled: false },
  ]);
  for (const message of messages) {
    assert.deepEqual(Object.keys(message).sort(), ["enabled", "type"]);
  }
  const refused = {
    ok: false,
    refused: { code: "consent_required", details: {} },
  };
  const refusing = {
    language: "en",
    connected: true,
    config: { time_zone: "UTC" },
    callWS: async <T>(): Promise<T> => refused as T,
  } as unknown as HomeAssistant;
  const result = await shareApi.uploadSchedule(refusing, true);
  assert.deepEqual(result, refused);
});

test("fetchShareFile composes the path from segments and passes the path alone (D-09, T-16-10)", async () => {
  const source = apiSource();
  // The path is composed from fixed segments plus the build id (RESEARCH Pattern 9);
  // the whole literal never appears in the source.
  assert.ok(
    source.includes('"api", "powerguesser", "export"'),
    "the export path is composed from segments",
  );
  assert.ok(
    !source.includes("/api/powerguesser/export"),
    "no literal export path in api.ts",
  );
  const { hass, calls } = fetchingHass(
    () => new Response(new Blob([new Uint8Array([31, 139])]), { status: 200 }),
  );
  await shareApi.fetchShareFile(hass, SHARE_ID);
  // Exactly one argument: the path. No query string, no token, no init.
  assert.deepEqual(calls, [[`/api/powerguesser/export/${SHARE_ID}`]]);
});

test("fetchShareFile refuses a build id that is not 64 lowercase hex without a request (MR !39 round 2 #11)", async () => {
  const bad = [
    "",
    SHARE_ID.toUpperCase(),
    SHARE_ID.slice(1),
    SHARE_ID + "0",
    `../${SHARE_ID.slice(3)}`,
    `${SHARE_ID.slice(0, 62)}/x`,
    `${SHARE_ID}?a=1`,
  ];
  for (const id of bad) {
    const { hass, calls } = fetchingHass(
      () => new Response(new Blob([new Uint8Array([1])]), { status: 200 }),
    );
    const result = await shareApi.fetchShareFile(hass, id);
    assert.deepEqual(result, { status: 404, blob: null, code: "not_found" }, id);
    assert.deepEqual(calls, [], `no request for ${id}`);
  }
});

test("fetchShareFile returns the blob on 200 and no code", async () => {
  const bytes = new Uint8Array([31, 139, 8, 0]);
  const { hass } = fetchingHass(
    () => new Response(new Blob([bytes]), { status: 200 }),
  );
  const result = await shareApi.fetchShareFile(hass, SHARE_ID);
  assert.equal(result.status, 200);
  assert.equal(result.code, null);
  assert.ok(result.blob instanceof Blob);
  assert.equal(result.blob?.size, 4);
});

test("fetchShareFile returns the parsed code on 404 and 409, never a blob", async () => {
  for (const [status, code] of [
    [404, "not_found"],
    [409, "export_corrupt"],
  ] as const) {
    const { hass } = fetchingHass(
      () =>
        new Response(JSON.stringify({ code }), {
          status,
          headers: { "content-type": "application/json" },
        }),
    );
    const result = await shareApi.fetchShareFile(hass, SHARE_ID);
    assert.deepEqual(result, { status, blob: null, code });
  }
});

test("fetchShareFile resolves a plain-text or HTML error body to code null and never rejects", async () => {
  for (const [status, body] of [
    [404, "Not Found"],
    [409, "<html><body>conflict</body></html>"],
    [404, ""],
    [404, JSON.stringify({ code: 7 })],
    [404, JSON.stringify(["not_found"])],
  ] as const) {
    const { hass } = fetchingHass(() => new Response(body, { status }));
    const result = await shareApi.fetchShareFile(hass, SHARE_ID);
    assert.deepEqual(result, { status, blob: null, code: null });
  }
  // 401 (not admin) and 500 carry a status, no blob and no code.
  for (const status of [401, 500]) {
    const { hass } = fetchingHass(
      () => new Response(JSON.stringify({ code: "x" }), { status }),
    );
    const result = await shareApi.fetchShareFile(hass, SHARE_ID);
    assert.deepEqual(result, { status, blob: null, code: null });
  }
});

test("ShareJob.code is a required nullable member and ShareSection.counts is inline", () => {
  const source = apiSource();
  const job = interfaceBlock(source, "ShareJob");
  assert.ok(/\bcode:\s*string \| null;/.test(job), "ShareJob.code: string | null");
  assert.ok(!/\bcode\?\s*:/.test(job), "ShareJob.code is not optional");
  const section = interfaceBlock(source, "ShareSection");
  assert.ok(/\bcounts:\s*\{/.test(section), "ShareSection.counts is an inline type");
  assert.ok(
    !/export interface Share\w*Counts\b/.test(source),
    "no separate exported counts interface",
  );
  // The HomeAssistant interface requires fetchWithAuth (HA frontend src/types.ts).
  assert.ok(
    /fetchWithAuth\(\s*path: string,\s*init\?: Record<string, unknown>\s*\): Promise<Response>/.test(
      interfaceBlock(source, "HomeAssistant"),
    ),
    "HomeAssistant.fetchWithAuth is a required member",
  );
});

// --- Phase 20 Training contract (TRAIN-01; D-10, D-12, D-37) ----------------

test("the learning wrappers send exactly {type} (D-12: Start carries no consent)", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.getLearningState(hass);
  await shareApi.startLearning(hass);
  await shareApi.cancelLearning(hass);
  await shareApi.getLearningHistory(hass);
  assert.deepEqual(messages, [
    { type: "powerguesser/learning/state" },
    { type: "powerguesser/learning/start" },
    { type: "powerguesser/learning/cancel" },
    { type: "powerguesser/learning/history" },
  ]);
  for (const message of messages) {
    assert.deepEqual(
      Object.keys(message),
      ["type"],
      "a learning command carries only its type; Start never sends a consent value",
    );
  }
});

test("KNOWN_LEARN_REFUSAL_CODES is the closed seven-code set (D-10)", () => {
  // A Python test (tests/ha/test_learning_panel_api.py) pins this array to
  // panel_api.LEARN_CODES, so server and panel cannot drift.
  assert.deepEqual([...shareApi.KNOWN_LEARN_REFUSAL_CODES], [
    "no_endpoint",
    "no_consent",
    "insufficient_data",
    "interval_assumed",
    "already_running",
    "cap_reached",
    "invalid_request",
  ]);
});

test("LearningRunRecord types its nullable fields and the cancel answer carries requested (D-37)", () => {
  const source = apiSource();
  const record = interfaceBlock(source, "LearningRunRecord");
  for (const field of [
    "ended_ms",
    "candidates",
    "in_tokens",
    "out_tokens",
    "cost",
  ]) {
    assert.ok(
      new RegExp(`\\b${field}:\\s*number \\| null;`).test(record),
      `LearningRunRecord.${field} must be number | null`,
    );
  }
  const answer = interfaceBlock(source, "LearningCancelAnswer");
  assert.ok(/\bcancelled:\s*boolean;/.test(answer), "cancelled: boolean");
  assert.ok(/\brequested:\s*boolean;/.test(answer), "requested: boolean");
  assert.ok(/\bstate:\s*LearningState;/.test(answer), "state: LearningState");
});

test("LearningRunProgress types started_ms, in_cap and out_cap as nullable (review OpenCode IN-03)", () => {
  // panel_views.py serialises `null` for the run's start stamp when it is
  // missing and for the caps while the run caps are unset, so the panel's type
  // must admit null rather than lie with a bare `number` (which would hide a
  // missing figure as `0` at the call site).
  const progress = interfaceBlock(apiSource(), "LearningRunProgress");
  for (const field of ["started_ms", "in_cap", "out_cap"]) {
    assert.ok(
      new RegExp(`\\b${field}:\\s*number \\| null;`).test(progress),
      `LearningRunProgress.${field} must be number | null`,
    );
  }
  // The figures the server always sends stay non-nullable.
  for (const field of ["elapsed_s", "in_tokens", "out_tokens"]) {
    assert.ok(
      new RegExp(`\\b${field}:\\s*number;`).test(progress),
      `LearningRunProgress.${field} stays number`,
    );
  }
});

test("runValidation sends exactly {type} for the validation job (TRAIN-08, D-25)", async () => {
  const { hass, messages } = recordingHass();
  await shareApi.runValidation(hass);
  assert.deepEqual(messages, [{ type: "powerguesser/validation/run" }]);
  assert.deepEqual(
    Object.keys(messages[0]!),
    ["type"],
    "the validation command carries only its type",
  );
});

test("LearningState carries the optional schedule and validation blocks (TRAIN-07/08)", () => {
  const source = apiSource();
  const state = interfaceBlock(source, "LearningState");
  assert.match(
    state,
    /\bschedule\?:\s*LearningSchedule;/,
    "an optional schedule block (absent on an older server)",
  );
  assert.match(
    state,
    /\bvalidation\?:\s*LearningValidation;/,
    "an optional validation block (absent on an older server)",
  );
  const schedule = interfaceBlock(source, "LearningSchedule");
  assert.match(schedule, /\bon:\s*boolean;/, "on: boolean");
  assert.match(schedule, /\bnext_ms:\s*number \| null;/, "next_ms: number | null");
  const validation = interfaceBlock(source, "LearningValidation");
  assert.match(
    validation,
    /\blast_failure:\s*\{ code: string; at_ms: number \} \| null;/,
    "last_failure: the closed-code failure or null",
  );
});
