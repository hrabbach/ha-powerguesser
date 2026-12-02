// node:test suite for the pure Devices-tab rules in lib/devices-view.ts
// (UI-SPEC S12; D-15, T-11-11).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  driftView,
  figureKey,
  reportBodyKey,
  reportChipKey,
  reportDetailsOffered,
  validationChip,
} from "../src/lib/devices-view.ts";
import type { DeviceDrift, DeviceRow } from "../src/lib/api.ts";

function drift(overrides: Partial<DeviceDrift>): DeviceDrift {
  return {
    detected: false,
    reason: null,
    since_ms: null,
    evidence: "insufficient",
    ...overrides,
  };
}

function row(overrides: Partial<DeviceRow>): DeviceRow {
  return {
    uuid: "u",
    name: "Kettle",
    kind: "switched",
    unvalidated: true,
    via: null,
    error_pct: null,
    split_pct: null,
    drift: false,
    ...overrides,
  };
}

test("validationChip is exactly one chip: session, peer plugs or unvalidated", () => {
  assert.equal(
    validationChip(row({ unvalidated: false, via: "plug_session" })),
    "dev.chip.validated_session",
  );
  assert.equal(
    validationChip(row({ unvalidated: false, via: "class_holdout" })),
    "dev.chip.validated_class",
  );
  assert.equal(
    validationChip(row({ unvalidated: true, via: null })),
    "dev.chip.unvalidated",
  );
  // A validated device with no basis never shows a bare figure: it reads unvalidated.
  assert.equal(
    validationChip(row({ unvalidated: false, via: null })),
    "dev.chip.unvalidated",
  );
});

test("figureKey shows the error only for a validated device with a number", () => {
  assert.equal(
    figureKey(row({ unvalidated: false, error_pct: 11 })),
    "dev.row.error",
  );
  assert.equal(
    figureKey(row({ unvalidated: false, error_pct: null })),
    "dev.row.no_figure",
  );
  // A learning-split figure under an unvalidated device is never the error line.
  assert.equal(
    figureKey(row({ unvalidated: true, error_pct: null, split_pct: 3.2 })),
    "dev.row.no_figure",
  );
  // A stray error_pct on an unvalidated row is ignored.
  assert.equal(
    figureKey(row({ unvalidated: true, error_pct: 5 })),
    "dev.row.no_figure",
  );
});

test("driftView names a known reason, falls back to unknown, and never says no drift without evidence", () => {
  assert.deepEqual(
    driftView(drift({ detected: true, reason: "match_score_low", evidence: "sufficient" })),
    {
      detected: true,
      chip: "dev.chip.drift",
      reasonKey: "drift.reason.match_score_low",
      reasonCode: "match_score_low",
    },
  );
  assert.deepEqual(
    driftView(drift({ detected: true, reason: "edges_refused" })),
    {
      detected: true,
      chip: "dev.chip.drift",
      reasonKey: "drift.reason.edges_refused",
      reasonCode: "edges_refused",
    },
  );
  assert.deepEqual(
    driftView(drift({ detected: true, reason: "validation_error_rising" })),
    {
      detected: true,
      chip: "dev.chip.drift",
      reasonKey: "drift.reason.validation_error_rising",
      reasonCode: "validation_error_rising",
    },
  );
  // An unknown reason code keeps its code for the {code} placeholder.
  assert.deepEqual(driftView(drift({ detected: true, reason: "weird_code" })), {
    detected: true,
    chip: "dev.chip.drift",
    reasonKey: "drift.reason.unknown",
    reasonCode: "weird_code",
  });
  // Not detected: sufficient evidence reads none, insufficient never "no drift".
  assert.deepEqual(driftView(drift({ detected: false, evidence: "sufficient" })), {
    detected: false,
    bodyKey: "drift.none",
  });
  assert.deepEqual(driftView(drift({ detected: false, evidence: "insufficient" })), {
    detected: false,
    bodyKey: "drift.insufficient",
  });
});

test("the report state maps to its chip, body and details rule (UI-SPEC S14)", () => {
  for (const state of ["none", "refused", "not_passed", "passed"] as const) {
    assert.equal(reportChipKey(state), `report.state.${state}`);
    assert.equal(reportBodyKey(state), `report.${state}`);
  }
  // The details are offered for every state but none (S14: not for none).
  assert.equal(reportDetailsOffered("none"), false);
  assert.equal(reportDetailsOffered("refused"), true);
  assert.equal(reportDetailsOffered("not_passed"), true);
  assert.equal(reportDetailsOffered("passed"), true);
});

