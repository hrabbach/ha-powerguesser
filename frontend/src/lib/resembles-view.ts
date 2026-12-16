// `lib/resembles-view.ts`: the pure rules behind the resemblance hint
// (Phase 21; D-05, D-07, S60, S63; MRG-08). No DOM, no Lit, no I/O: the single
// source of the hint logic for the Review row and (plan 21-04) the candidate
// detail, so the two surfaces can never disagree. The panel renders codes and
// numbers only: a present `resembles` object means "show it" — the panel never
// recomputes the distance, the threshold, the gate or eligibility (S63), and it
// never shows a score, a percentage or a "match" figure (MRG-08).
import type { CandidateRow, MergeTarget } from "./api.ts";
import { formatDuration, formatStep } from "./format.ts";
import { t, type Lang } from "./i18n.ts";

/** The hint's three kinds (S60): no hint, a lone Resembles chip, or the lone
 *  combined chip that replaces the Overlaps chip for the same device. */
export type HintKind = "none" | "resembles" | "combined";

/** The derived hint state both surfaces read (S60, S63). */
export interface HintView {
  kind: HintKind;
  /** The resembled device's uuid, or null when there is no hint. */
  uuid: string | null;
  /** The trimmed device name, or null for a placeholder/unknown name. */
  device: string | null;
  /** Whether the row/detail still renders the separate Overlaps chip. */
  showOverlapsChip: boolean;
  /** Whether the Merge-into-device action shows (`switched` + in mergeTargets). */
  canMerge: boolean;
}

/** The four figures-table cells of the detail block (S61), already formatted. */
export interface HintFigures {
  thisStep: string;
  thisDuration: string;
  otherStep: string;
  otherDuration: string;
}

/** A non-empty trimmed name, or null (a placeholder or whitespace falls back to
 *  the `_unknown` strings; Antigravity L319@1a2e6c69). */
function trimmedName(value: string | null | undefined): string | null {
  if (typeof value !== "string") {
    return null;
  }
  const name = value.trim();
  return name.length > 0 ? name : null;
}

/** Derive the hint state for one row (S60, S63).
 *
 *  Devices are compared by uuid only, never by name (D-07); an `overlaps.uuid`
 *  that is null or empty never combines, so the Overlaps chip stays. Both
 *  `row.resembles` and `row.overlaps` may be omitted (an old backend or
 *  fixture), so a missing field reads as null and never throws (L318@1a2e6c69).
 *  `mergeTargets` defaults to an empty list, so a caller that needs only the
 *  chip kind can omit it (plan 21-04 passes it for the Merge button). */
export function hintView(
  row: CandidateRow,
  mergeTargets: MergeTarget[] = [],
): HintView {
  const resembles = row.resembles ?? null;
  const overlaps = row.overlaps ?? null;
  const hasOverlaps = overlaps !== null;

  if (resembles === null) {
    return {
      kind: "none",
      uuid: null,
      device: null,
      showOverlapsChip: hasOverlaps,
      canMerge: false,
    };
  }

  const overlapsUuid =
    overlaps !== null &&
    typeof overlaps.uuid === "string" &&
    overlaps.uuid.length > 0
      ? overlaps.uuid
      : null;
  const combined = overlapsUuid !== null && overlapsUuid === resembles.uuid;
  const canMerge =
    row.kind === "switched" &&
    mergeTargets.some((target) => target.uuid === resembles.uuid);

  return {
    kind: combined ? "combined" : "resembles",
    uuid: resembles.uuid,
    device: trimmedName(resembles.device),
    showOverlapsChip: combined ? false : hasOverlaps,
    canMerge,
  };
}

/** The chip text for a view (S60), composed from one of the four chip keys. The
 *  same string serves the S61 detail title in plan 21-04, so the chip and the
 *  title can never disagree. An unknown name uses the `_unknown` variant and
 *  never prints `{device}`, `null` or `undefined`. */
export function hintChipLabel(view: HintView, lang: Lang): string {
  if (view.kind === "combined") {
    return view.device === null
      ? t(lang, "chip.resembles_overlaps_unknown")
      : t(lang, "chip.resembles_overlaps", { device: view.device });
  }
  return view.device === null
    ? t(lang, "chip.resembles_unknown")
    : t(lang, "chip.resembles", { device: view.device });
}

/** The two text-button labels of the detail block (S61): the Compare and Merge
 *  actions, with the device name or the `_unknown` variant. */
export function hintActionLabels(
  view: HintView,
  lang: Lang,
): { compare: string; merge: string } {
  const name = view.device;
  return {
    compare:
      name === null
        ? t(lang, "resembles.compare_unknown")
        : t(lang, "resembles.compare", { device: name }),
    merge:
      name === null
        ? t(lang, "resembles.merge_unknown")
        : t(lang, "resembles.merge", { device: name }),
  };
}

/** The four figures-table cells (S61): the candidate's and the device's typical
 *  step and duration, each formatted through `format.ts` or `common.na` when the
 *  source is null — never 0, never blank. */
export function hintFigures(row: CandidateRow, lang: Lang): HintFigures {
  const na = t(lang, "common.na");
  const resembles = row.resembles ?? null;
  const thisSide = resembles === null ? null : resembles.this;
  const otherSide = resembles === null ? null : resembles.other;
  return {
    thisStep: formatStep(thisSide?.step_w) ?? na,
    thisDuration: formatDuration(thisSide?.dur_s) ?? na,
    otherStep: formatStep(otherSide?.step_w) ?? na,
    otherDuration: formatDuration(otherSide?.dur_s) ?? na,
  };
}
