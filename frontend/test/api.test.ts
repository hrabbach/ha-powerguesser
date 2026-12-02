// node:test suite for the typed API error mapping and the mutation wrappers (D-08, D-10).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  compareTargets,
  confirmCandidate,
  createCapture,
  dismissCandidate,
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
  type CandidateRow,
  type HomeAssistant,
  type MergeSource,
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