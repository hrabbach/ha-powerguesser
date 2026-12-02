// `lib/devices-view.ts`: the pure rules behind the Devices tab (UI-SPEC S12/S13,
// D-15, D-16). No DOM, no Lit, no I/O: every rule is a named, exported function
// with the UI-SPEC rule in its doc comment, so a node:test can pin it with fixed
// inputs (like `ui-state.ts` and `heatmap.ts`).
import type { StringKey } from "../i18n/en.ts";
import type { DeviceDrift, DeviceRow, ReportView } from "./api.ts";

/** The one validation chip of a device row (UI-SPEC S12).
 *
 *  Exactly one is shown: a validated device reads its basis (session / peer
 *  plugs), everything else reads Unvalidated. The rule branches only on the
 *  server's ``unvalidated``/``via``; it never invents a figure (D-15). */
export function validationChip(row: DeviceRow): StringKey {
  if (row.unvalidated) {
    return "dev.chip.unvalidated";
  }
  if (row.via === "plug_session") {
    return "dev.chip.validated_session";
  }
  if (row.via === "class_holdout") {
    return "dev.chip.validated_class";
  }
  return "dev.chip.unvalidated";
}

/** The meta figure key of a device row (UI-SPEC S12): the validated energy error
 *  only while the device is validated and a number exists, else the no-figure
 *  line. A learning-split figure under an unvalidated device is never this. */
export function figureKey(row: DeviceRow): StringKey {
  return row.unvalidated === false && typeof row.error_pct === "number"
    ? "dev.row.error"
    : "dev.row.no_figure";
}

/** The drift reason codes the panel names (UI-SPEC S13); anything else is unknown. */
const KNOWN_DRIFT_REASONS = [
  "match_score_low",
  "edges_refused",
  "validation_error_rising",
] as const;

/** How the Drift card reads a device's drift state (UI-SPEC S13, D-16).
 *
 *  Detected: the neutral chip plus the reason (a known code names itself, any
 *  other shows `drift.reason.unknown` with `{code}`). Not detected: the words
 *  depend on the evidence — sufficient reads `drift.none`, insufficient reads
 *  `drift.insufficient` (never "no drift"). */
export type DriftView =
  | {
      detected: true;
      chip: "dev.chip.drift";
      reasonKey: StringKey;
      reasonCode: string | null;
    }
  | { detected: false; bodyKey: "drift.none" | "drift.insufficient" };

export function driftView(drift: DeviceDrift): DriftView {
  if (drift.detected) {
    const known = (KNOWN_DRIFT_REASONS as readonly string[]).includes(
      drift.reason ?? "",
    );
    return {
      detected: true,
      chip: "dev.chip.drift",
      reasonKey: known
        ? (`drift.reason.${drift.reason}` as StringKey)
        : "drift.reason.unknown",
      reasonCode: drift.reason,
    };
  }
  return {
    detected: false,
    bodyKey: drift.evidence === "sufficient" ? "drift.none" : "drift.insufficient",
  };
}

/** The summary chip key of a report state (UI-SPEC S14). */
export function reportChipKey(state: ReportView["state"]): StringKey {
  return `report.state.${state}` as StringKey;
}

/** The body line key of a report state (UI-SPEC S14). */
export function reportBodyKey(state: ReportView["state"]): StringKey {
  return `report.${state}` as StringKey;
}

/** Whether the report offers its expandable details (UI-SPEC S14: never for none). */
export function reportDetailsOffered(state: ReportView["state"]): boolean {
  return state !== "none";
}
