// node:test suite for the pure Devices-tab rules in lib/devices-view.ts
// (UI-SPEC S12; D-15, T-11-11).
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  driftView,
  figureKey,
  mergeRange,
  outcomeReasonKey,
  proposalBasisKey,
  proposalScores,
  proposalSourceKey,
  reportBodyKey,
  reportChipKey,
  reportDetailsOffered,
  reportReasonText,
  renameSubmitOutcome,
  rollbackSubmitOutcome,
  validationChip,
  versionsView,
} from "../src/lib/devices-view.ts";
import type { DeviceDrift, DeviceRow, DeviceVersion } from "../src/lib/api.ts";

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
    update_available: false,
    merge_pending: false,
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

test("proposalScores returns the active/proposed pair and the rounded change (S15, D-25)", () => {
  assert.deepEqual(proposalScores({ active_S: 0.81, proposed_S: 0.8178 }), {
    active: 0.81,
    proposed: 0.8178,
    change: 0.0078,
  });
  // Equal scores change by exactly 0 (the card renders it unsigned 0.0000).
  assert.deepEqual(proposalScores({ active_S: 0.5, proposed_S: 0.5 }), {
    active: 0.5,
    proposed: 0.5,
    change: 0,
  });
  // A missing score makes the change null, never 0.
  assert.deepEqual(proposalScores({ active_S: null, proposed_S: 0.8178 }), {
    active: null,
    proposed: 0.8178,
    change: null,
  });
  assert.deepEqual(proposalScores({ active_S: 0.81, proposed_S: null }), {
    active: 0.81,
    proposed: null,
    change: null,
  });
});

test("proposalSourceKey names the three known sources and falls back to unknown", () => {
  assert.equal(proposalSourceKey("learning"), "prop.source.learning");
  assert.equal(proposalSourceKey("capture"), "prop.source.capture");
  assert.equal(proposalSourceKey("merge"), "prop.source.merge");
  assert.equal(proposalSourceKey("weird"), "prop.source.unknown");
  assert.equal(proposalSourceKey(null), "prop.source.unknown");
});

test("proposalBasisKey names the learning-split basis and falls back to unknown", () => {
  assert.equal(proposalBasisKey("learning_split_val"), "prop.score_note");
  assert.equal(proposalBasisKey("weird_basis"), "prop.score_basis_unknown");
  assert.equal(proposalBasisKey(null), "prop.score_basis_unknown");
});

test("proposalBasisKey maps merge_holdout to its note (S28, D-11)", () => {
  assert.equal(proposalBasisKey("merge_holdout"), "prop.score_note.merge_holdout");
});

// --- Phase 14 merge rules (S28, S30) ----------------------------------------

test("mergeRange prints one date for a same-day span, else the range (L480@3fab1ca)", () => {
  const day = Date.UTC(2026, 11, 1);
  // Two runs at 06:00 and 21:00 of one local day: one date, never "to" itself.
  assert.equal(
    mergeRange("en", day + 6 * 3_600_000, day + 21 * 3_600_000, "UTC"),
    "2026-12-01",
  );
  // Two local days: the range.
  assert.equal(
    mergeRange("en", Date.UTC(2026, 11, 1), Date.UTC(2026, 11, 2), "UTC"),
    "2026-12-01 to 2026-12-02",
  );
  // A missing last day prints the first alone.
  assert.equal(mergeRange("en", Date.UTC(2026, 11, 1), null, "UTC"), "2026-12-01");
  // A missing first returns null (the card prints only the run count).
  assert.equal(mergeRange("en", null, Date.UTC(2026, 11, 2), "UTC"), null);
});

test("outcomeReasonKey names the nine known codes and falls back to unknown (S30, D-02)", () => {
  const known = [
    "gate_failed",
    "ab_failed",
    "retention_failed",
    "refit_error",
    "discarded",
    "target_gone",
    "run_dismissed",
    "undone",
    "insufficient_data",
  ];
  for (const code of known) {
    assert.equal(outcomeReasonKey(code), `mrg.out.reason.${code}`);
  }
  assert.equal(outcomeReasonKey("weird_code"), "mrg.out.reason.unknown");
  assert.equal(outcomeReasonKey(null), "mrg.out.reason.unknown");
});

// --- The shared report reason wording (S14/S57, D-24) -----------------------

test("reportReasonText names each known reason exactly as the report card did (D-24)", () => {
  // The report card's former private _reason moved here unchanged; these golden
  // strings are what the card rendered before for the same inputs, so the shared
  // helper (reused by the Training validation card in 20-09) cannot drift.
  assert.equal(
    reportReasonText("en", "no_shadow_set", null),
    "there is no learned data set to validate yet. Run learning first.",
  );
  assert.equal(
    reportReasonText("en", "grid_mismatch", null),
    "the meter's sample interval changed since learning.",
  );
  assert.equal(
    reportReasonText("en", "event_types_mismatch", null),
    "the enabled event types changed since learning.",
  );
  assert.equal(
    reportReasonText("en", "insufficient_data", {
      min_usable_days: 5,
      min_covered_holdout_days: 3,
    }),
    "there is not enough data: at least 5 usable days and 3 covered holdout days are needed.",
  );
});

test("reportReasonText prints common.na for a missing threshold and {code} for an unknown code (D-24)", () => {
  assert.equal(
    reportReasonText("en", "insufficient_data", null),
    "there is not enough data: at least n/a usable days and n/a covered holdout days are needed.",
  );
  // A code the table does not know reaches the output only as its {code}.
  assert.equal(reportReasonText("en", "weird_code", null), "reason code weird_code.");
  assert.equal(reportReasonText("en", null, null), "reason code n/a.");
  // The German wording is its own; thresholds are substituted without a decimal.
  assert.equal(
    reportReasonText("de", "insufficient_data", {
      min_usable_days: 5,
      min_covered_holdout_days: 3,
    }),
    "es sind zu wenig Daten vorhanden: mindestens 5 nutzbare Tage und 3 abgedeckte Prüftage nötig.",
  );
});

// --- Device versions card (S79; SET-08, D-17, D-22) -------------------------

function version(overrides: Partial<DeviceVersion>): DeviceVersion {
  return {
    v: 1,
    source: "confirm",
    accepted_at_ms: 1_700_000_000_000,
    active: false,
    merge: null,
    undoes_merge: false,
    ...overrides,
  };
}

test("versionsView turns a payload into newest-first rows with the active row disabled", () => {
  const view = versionsView(
    [
      version({ v: 1, source: "confirm", accepted_at_ms: 1_700_000_000_000 }),
      version({ v: 2, source: "proposal", active: true }),
    ],
    2,
    "en",
    "UTC",
  );
  assert.equal(view.rows.length, 2);
  assert.deepEqual(
    view.rows.map((r) => r.v),
    [2, 1],
  );
  // The active row: disabled, with the Active chip and the reason aria key.
  assert.equal(view.rows[0].enabled, false);
  assert.equal(view.rows[0].stateKey, "dev.versions.state.active");
  assert.equal(view.rows[0].ariaKey, "dev.versions.rollback_aria_active");
  // The enabled row names its source and its rollback target.
  assert.equal(view.rows[1].enabled, true);
  assert.equal(view.rows[1].sourceKey, "dev.versions.source.confirm");
  assert.equal(view.rows[1].ariaKey, "dev.versions.rollback_aria");
  assert.equal(view.onlyOne, false);
});

test("versionsView maps an unknown source, a missing time and stays newest first (S79 partial)", () => {
  const view = versionsView(
    [
      version({ v: 3, source: "learning", active: true }),
      version({ v: 1, source: "bogus_source", accepted_at_ms: null }),
      version({ v: 2, source: "merge", merge: { rolled_back: true } }),
    ],
    3,
    "en",
    "UTC",
  );
  // Any input order still lists newest first.
  assert.deepEqual(
    view.rows.map((r) => r.v),
    [3, 2, 1],
  );
  const [active, mergeUndone, other] = view.rows;
  assert.equal(active.stateKey, "dev.versions.state.active");
  assert.equal(mergeUndone.enabled, false);
  assert.equal(mergeUndone.stateKey, "dev.versions.state.merge_undone");
  assert.equal(mergeUndone.ariaKey, "dev.versions.rollback_aria_merge_undone");
  assert.equal(other.sourceKey, "dev.versions.source.other");
  assert.equal(other.acceptedText, "n/a");
});

test("versionsView flags a single-version device and disables its only row (S79 empty)", () => {
  const view = versionsView([version({ v: 1, active: true })], 1, "en", "UTC");
  assert.equal(view.onlyOne, true);
  assert.equal(view.rows.length, 1);
  assert.equal(view.rows[0].enabled, false);
  assert.equal(view.rows[0].stateKey, "dev.versions.state.active");
});

test("rollbackSubmitOutcome closes, focuses and toasts per code (S79, E9 error)", () => {
  const ok = rollbackSubmitOutcome({ ok: true });
  assert.equal(ok.closeDialog, true);
  assert.equal(ok.focus, "versions-heading");
  assert.equal(ok.toastKey, "dev.toast.rolled_back");
  assert.equal(ok.alertKey, null);

  const conflict = rollbackSubmitOutcome({ ok: false, code: "conflict" });
  assert.equal(conflict.closeDialog, true);
  assert.equal(conflict.focus, "versions-stale");
  assert.equal(conflict.toastKey, null);
  assert.equal(conflict.alertKey, null);

  const other = rollbackSubmitOutcome({ ok: false, code: "invalid_request" });
  assert.equal(other.closeDialog, false);
  assert.equal(other.focus, null);
  assert.equal(other.alertKey, "error.generic");
  assert.equal(other.code, "invalid_request");

  // A network error reaches the reducer as its "unknown" code: stay open too.
  const network = rollbackSubmitOutcome({ ok: false, code: "unknown" });
  assert.equal(network.closeDialog, false);
  assert.equal(network.alertKey, "error.generic");
});

test("renameSubmitOutcome closes on ok, keeps the field open on name_invalid and banners on conflict (S80, D-27)", () => {
  const ok = renameSubmitOutcome({ ok: true });
  assert.equal(ok.closeDialog, true);
  assert.equal(ok.fieldError, false);
  assert.equal(ok.focus, "rename-open");
  assert.equal(ok.toastKey, "dev.toast.renamed");
  assert.equal(ok.banner, false);

  const invalid = renameSubmitOutcome({ ok: false, code: "name_invalid" });
  assert.equal(invalid.closeDialog, false);
  assert.equal(invalid.fieldError, true);
  assert.equal(invalid.banner, false);
  assert.equal(invalid.alertKey, null);

  const conflict = renameSubmitOutcome({ ok: false, code: "conflict" });
  assert.equal(conflict.closeDialog, true);
  assert.equal(conflict.fieldError, false);
  assert.equal(conflict.banner, true);
  assert.equal(conflict.focus, "rename-stale");
  assert.equal(conflict.alertKey, null);

  const other = renameSubmitOutcome({ ok: false, code: "invalid_request" });
  assert.equal(other.closeDialog, false);
  assert.equal(other.alertKey, "error.generic");
  assert.equal(other.code, "invalid_request");
});

