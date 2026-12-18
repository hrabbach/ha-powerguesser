// `lib/devices-view.ts`: the pure rules behind the Devices tab (UI-SPEC S12/S13,
// D-15, D-16). No DOM, no Lit, no I/O: every rule is a named, exported function
// with the UI-SPEC rule in its doc comment, so a node:test can pin it with fixed
// inputs (like `ui-state.ts` and `heatmap.ts`).
import type { StringKey } from "../i18n/en.ts";
import { t, type Lang } from "./i18n.ts";
import { formatDay, formatWhen } from "./format.ts";
import type {
  DeviceDrift,
  DeviceProposal,
  DeviceRow,
  DeviceVersion,
  ReportView,
} from "./api.ts";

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

/** The refusal reason codes the report names itself (UI-SPEC S14); any other
 *  code reads `report.reason.unknown` with its raw `{code}`. */
const KNOWN_REPORT_REASONS = [
  "no_shadow_set",
  "grid_mismatch",
  "event_types_mismatch",
  "insufficient_data",
] as const;

/** The reason sentence of a refused report (UI-SPEC S14, D-24).
 *
 *  The one wording shared by `pg-validation-report` and the Training validation
 *  card: a known code names itself, the `insufficient_data` sentence taking its
 *  two thresholds (`common.na` when one is missing); any other code reads
 *  `report.reason.unknown` with its raw `{code}` (never as prose, T-20-32). The
 *  behaviour is exactly the report card's former private `_reason`, moved here
 *  so both surfaces compose one sentence (D-24). */
export function reportReasonText(
  lang: Lang,
  code: string | null,
  thresholds: ReportView["thresholds"],
): string {
  const known = (KNOWN_REPORT_REASONS as readonly string[]).includes(code ?? "");
  const key = known
    ? (`report.reason.${code}` as StringKey)
    : "report.reason.unknown";
  const params: Record<string, string | number> = {
    code: code ?? t(lang, "common.na"),
  };
  if (key === "report.reason.insufficient_data") {
    params.min_usable_days = thresholds?.min_usable_days ?? t(lang, "common.na");
    params.min_covered_holdout_days =
      thresholds?.min_covered_holdout_days ?? t(lang, "common.na");
  }
  return t(lang, key, params);
}

// --- Proposal card rules (S15; PROP-01, D-02, D-25) -------------------------

/** The decimals the card shows for a score (UI-SPEC S15: 4). */
const SCORE_DECIMALS = 4;

/** A proposal's score pair as the card reads it (S15). */
export interface DeviceProposalScores {
  active: number | null;
  proposed: number | null;
  change: number | null;
}

function roundTo(value: number, decimals: number): number {
  const factor = 10 ** decimals;
  return Math.round(value * factor) / factor;
}

/** The active/proposed/change triple of a proposal (S15, D-25).
 *
 *  ``change`` is ``proposed - active`` rounded to the 4 decimals the card shows,
 *  so an equal pair reads exactly 0 (rendered unsigned ``0.0000``) and a tiny
 *  float residue never reads as a non-zero change. A missing score makes the
 *  change null (the card prints ``common.na``, never 0); it never treats a
 *  missing value as 0. */
export function proposalScores(
  proposal: Pick<DeviceProposal, "active_S" | "proposed_S">,
): DeviceProposalScores {
  const active = typeof proposal.active_S === "number" ? proposal.active_S : null;
  const proposed =
    typeof proposal.proposed_S === "number" ? proposal.proposed_S : null;
  const change =
    active === null || proposed === null
      ? null
      : roundTo(proposed - active, SCORE_DECIMALS);
  return { active, proposed, change };
}

/** The source chip key of a proposal (S15, D-02).
 *
 *  ``learning`` | ``capture`` | ``merge`` name themselves; any other backend
 *  code (including null) reads ``prop.source.unknown``, which takes the raw code
 *  as its ``{code}`` placeholder. The card, not this helper, passes the code. */
export function proposalSourceKey(code: string | null): StringKey {
  if (code === "learning") return "prop.source.learning";
  if (code === "capture") return "prop.source.capture";
  if (code === "merge") return "prop.source.merge";
  return "prop.source.unknown";
}

/** The score-basis note key of a proposal (S15).
 *
 *  ``learning_split_val`` reads ``prop.score_note`` (the no-regression note);
 *  ``merge_holdout`` reads ``prop.score_note.merge_holdout`` (D-11: the refit was
 *  checked on the same held-out days, ``{days}``); any other basis code reads
 *  ``prop.score_basis_unknown`` (which takes the code). No threshold and no prose
 *  live here. */
export function proposalBasisKey(code: string | null): StringKey {
  if (code === "learning_split_val") return "prop.score_note";
  if (code === "merge_holdout") return "prop.score_note.merge_holdout";
  return "prop.score_basis_unknown";
}

// --- Merge rules (S28, S30; D-11, D-02) ------------------------------------

/** The "Runs added" date range of a merge proposal (UI-SPEC S28 row 1).
 *
 *  Both endpoints are formatted as HA-zone calendar days first, then compared:
 *  two runs hours apart on one local day print that single day, never
 *  "2026-12-01 to 2026-12-01" (review L480@3fab1ca — comparing raw milliseconds
 *  would print a same-day range). A missing last day prints the first alone; a
 *  missing first returns null (the card prints only the run count). */
export function mergeRange(
  lang: Lang,
  firstMs: number | null,
  lastMs: number | null,
  timeZone: string,
): string | null {
  const first = formatDay(firstMs, timeZone);
  if (first === null) {
    return null;
  }
  const last = formatDay(lastMs, timeZone);
  if (last === null || last === first) {
    return first;
  }
  return t(lang, "prop.mrg.range", { first, last });
}

/** The reason-sentence key of a merge outcome (S30, D-02).
 *
 *  The nine known codes name themselves; any other code reads
 *  ``mrg.out.reason.unknown``, which takes the raw code as its ``{code}``. */
const KNOWN_OUTCOME_REASONS = [
  "gate_failed",
  "ab_failed",
  "retention_failed",
  "refit_error",
  "discarded",
  "target_gone",
  "run_dismissed",
  "undone",
  "insufficient_data",
] as const;

export function outcomeReasonKey(reason: string | null): StringKey {
  return (KNOWN_OUTCOME_REASONS as readonly string[]).includes(reason ?? "")
    ? (`mrg.out.reason.${reason}` as StringKey)
    : "mrg.out.reason.unknown";
}

// --- Device versions, rollback and rename rules (S79/S80; SET-08/09, D-17, D-22, D-27) ---

/** The closed set of version ``source`` words the card names (UI-SPEC S79). */
const KNOWN_VERSION_SOURCES = [
  "confirm",
  "proposal",
  "capture",
  "merge",
  "learning",
] as const;

/** One rendered version row of the Versions card (S79, D-17, D-22). */
export interface VersionsRowView {
  v: number;
  sourceKey: StringKey;
  acceptedText: string;
  stateKey: StringKey | null;
  enabled: boolean;
  ariaKey: StringKey;
  undoes_merge: boolean;
}

/** The whole Versions card as the pure view reads it (S79, D-17, D-22). */
export interface VersionsView {
  rows: VersionsRowView[];
  onlyOne: boolean;
}

/** The Versions card's rows (UI-SPEC S79, D-17, D-22).
 *
 *  Every stored version, newest first, with no cap and no truncation flag (owner
 *  decision D-22). ``sourceKey`` maps the closed set, anything else to
 *  ``dev.versions.source.other``; ``acceptedText`` is ``formatWhen`` in the HA
 *  zone, ``common.na`` when the timestamp is missing. The active row and a
 *  rolled-back merge row are disabled with their state chip and their reason
 *  ``ariaKey``; every other row is enabled with ``dev.versions.rollback_aria``
 *  (``{v}``). ``onlyOne`` is true for a single-version device (``dev.versions.only_one``). */
export function versionsView(
  versions: readonly DeviceVersion[],
  activeV: number | null,
  lang: Lang,
  tz: string,
): VersionsView {
  const rows = [...(versions ?? [])]
    .sort((a, b) => b.v - a.v)
    .map((version): VersionsRowView => {
      const sourceKey = (
        (KNOWN_VERSION_SOURCES as readonly string[]).includes(version.source)
          ? `dev.versions.source.${version.source}`
          : "dev.versions.source.other"
      ) as StringKey;
      const acceptedText =
        formatWhen(version.accepted_at_ms, tz, lang) ?? t(lang, "common.na");
      const active = activeV !== null && version.v === activeV;
      const mergeUndone = version.merge !== null && version.merge.rolled_back;
      const stateKey: StringKey | null = active
        ? "dev.versions.state.active"
        : mergeUndone
          ? "dev.versions.state.merge_undone"
          : null;
      const ariaKey: StringKey = active
        ? "dev.versions.rollback_aria_active"
        : mergeUndone
          ? "dev.versions.rollback_aria_merge_undone"
          : "dev.versions.rollback_aria";
      return {
        v: version.v,
        sourceKey,
        acceptedText,
        stateKey,
        enabled: !active && !mergeUndone,
        ariaKey,
        undoes_merge: version.undoes_merge,
      };
    });
  return { rows, onlyOne: rows.length === 1 };
}

/** The outcome of one device write, as the pure reducers read it (S79, S80). */
export type SubmitResult = { ok: true } | { ok: false; code: string };

/** Focus targets a device write may hand back to the panel (S79, S80). */
export type SubmitFocus =
  | "versions-heading"
  | "versions-stale"
  | "rename-open"
  | "rename-stale"
  | null;

/** The pure transition of one rollback submit (UI-SPEC S79, D-17).
 *
 *  ``ok``: close the dialog, focus the Versions card heading and toast
 *  ``dev.toast.rolled_back``. ``conflict``: close, focus the card's
 *  ``dev.versions.stale`` Reload action and never overwrite. Any other code or a
 *  network error (``unknown``): keep the dialog open, re-enable both buttons and
 *  show ``error.generic`` with the code. */
export interface RollbackOutcome {
  closeDialog: boolean;
  focus: SubmitFocus;
  toastKey: StringKey | null;
  alertKey: "error.generic" | null;
  code: string | null;
}

export function rollbackSubmitOutcome(result: SubmitResult): RollbackOutcome {
  if (result.ok) {
    return {
      closeDialog: true,
      focus: "versions-heading",
      toastKey: "dev.toast.rolled_back",
      alertKey: null,
      code: null,
    };
  }
  if (result.code === "conflict") {
    return {
      closeDialog: true,
      focus: "versions-stale",
      toastKey: null,
      alertKey: null,
      code: "conflict",
    };
  }
  return {
    closeDialog: false,
    focus: null,
    toastKey: null,
    alertKey: "error.generic",
    code: result.code,
  };
}

/** The pure transition of one device rename submit (UI-SPEC S80, D-27).
 *
 *  ``ok``: close, toast ``dev.toast.renamed`` and focus the ``Rename…`` button.
 *  ``name_invalid``: keep the dialog open with the field error (``showNameInvalid``).
 *  ``conflict``: close, show the ``dev.rename.stale`` banner with its Reload
 *  action focused and no overwrite (D-14, D-27). Any other code or a network
 *  error keeps the dialog open with the ``error.generic`` alert. */
export interface RenameOutcome {
  closeDialog: boolean;
  fieldError: boolean;
  focus: SubmitFocus;
  toastKey: StringKey | null;
  banner: boolean;
  alertKey: "error.generic" | null;
  code: string | null;
}

export function renameSubmitOutcome(result: SubmitResult): RenameOutcome {
  if (result.ok) {
    return {
      closeDialog: true,
      fieldError: false,
      focus: "rename-open",
      toastKey: "dev.toast.renamed",
      banner: false,
      alertKey: null,
      code: null,
    };
  }
  if (result.code === "name_invalid") {
    return {
      closeDialog: false,
      fieldError: true,
      focus: null,
      toastKey: null,
      banner: false,
      alertKey: null,
      code: "name_invalid",
    };
  }
  if (result.code === "conflict") {
    return {
      closeDialog: true,
      fieldError: false,
      focus: "rename-stale",
      toastKey: null,
      banner: true,
      alertKey: null,
      code: "conflict",
    };
  }
  return {
    closeDialog: false,
    fieldError: false,
    focus: null,
    toastKey: null,
    banner: false,
    alertKey: "error.generic",
    code: result.code,
  };
}
