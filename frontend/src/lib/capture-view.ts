// Pure Capture-tab decision rules (UI-SPEC S6/S7/S8, PANEL-04): no DOM, no Lit.
//
// Every rule that decides *what* the Capture tab renders lives here as a
// testable function, so the components stay thin. Type-only imports from the
// i18n tables and the api types; there is no I/O here.
import type { StringKey } from "../i18n/en.ts";
import type {
  CaptureTargetKind,
  CaptureView,
  CreateAnswer,
  PreviewView,
} from "./api.ts";
import { errorCode, rawCode } from "./api.ts";
import type { Draft } from "./window-select.ts";

/** The label of a chosen capture target (S6). */
export interface ChosenTarget {
  kind: CaptureTargetKind;
  /** The candidate signature id or the device uuid; "" for a new device. */
  id: string;
  /** The typed new-device name; "" for an existing target. */
  name: string;
}

/** The `cap.err.*` / `cap.live.*` key for a refusal code, or null (S6/S7 error).
 *
 *  ``null`` means the caller shows ``error.generic`` with the raw ``{code}``.
 *  Each window code names its own ``cap.err.*``; ``already_open`` is the S7
 *  ``cap.live.busy_elsewhere``; ``target_unknown``/``target_ambiguous`` share
 *  ``cap.err.target``; anything outside the closed set is null. */
export function errorKey(code: string | null | undefined): StringKey | null {
  switch (code) {
    case "invalid_name":
      return "cap.err.name";
    case "target_unknown":
    case "target_ambiguous":
      return "cap.err.target";
    case "store_full":
      return "cap.err.store_full";
    case "already_open":
      return "cap.live.busy_elsewhere";
    case "invalid_window":
      return "cap.err.invalid_window";
    case "future_end":
      return "cap.err.future_end";
    case "window_too_long":
      return "cap.err.window_too_long";
    case "too_short_for_rate":
      return "cap.err.too_short_for_rate";
    case "interval_too_coarse":
      return "cap.err.interval_too_coarse";
    case "outside_buffer":
      return "cap.err.outside_buffer";
    case "across_gap":
      return "cap.err.across_gap";
    case "ambiguous_local_time":
      return "cap.err.ambiguous_local_time";
    case "nonexistent_local_time":
      return "cap.err.nonexistent_local_time";
    default:
      return null;
  }
}

/** The ``cap.live.failed.*`` key for a settled-failure reason code (S7, owner).
 *
 *  ``metered_or_flat`` has its own key (owner clarification); any other code
 *  reads the generic sentence with the code as its ``{code}``. */
export function failedKey(reasonCode: string | null | undefined): StringKey {
  switch (reasonCode) {
    case "no_off_edge":
      return "cap.live.failed.no_off_edge";
    case "no_edge_pair":
      return "cap.live.failed.no_edge_pair";
    case "timeout":
      return "cap.live.failed.timeout";
    case "restart":
      return "cap.live.failed.restart";
    case "metered_or_flat":
      return "cap.live.failed.metered_or_flat";
    default:
      return "cap.live.failed.generic";
  }
}

/** Whether Start may be pressed (S6/S7): a target must be chosen, and a new
 *  device needs a non-empty typed name (D-01: the name is required at Start). */
export function startReady(
  target: ChosenTarget | null,
  newName: string,
): boolean {
  if (target === null) {
    return false;
  }
  if (target.kind === "new_device") {
    return newName.trim().length > 0;
  }
  return true;
}

/** Whether the panel re-reads capture/state on a 10 s timer (S7 resolving).
 *
 *  Only while the server state is ``resolving``, the connection is up and the
 *  tab is visible; a resolved or idle state and a hidden tab stop the timer. */
export function shouldPoll(
  state: string | null | undefined,
  connected: boolean,
  visible: boolean,
): boolean {
  return state === "resolving" && connected && visible;
}

/** The fixed content order of the S8 result card (UI-SPEC S8). */
export const resultOrder = [
  "verdict",
  "values",
  "trace",
  "similar",
  "twin",
  "earlier",
  "actions",
] as const;

/** One section key of the S8 result card. */
export type ResultSection = (typeof resultOrder)[number];

// --- S8 preview / Create flow (D-01, D-02) ----------------------------------

/** A stable key of a preview request: the draft edges plus the chosen target.
 *
 *  A drag/handle edge contributes its instant; a typed edge contributes its
 *  text, so two distinct typed wall times never collide. The target contributes
 *  its kind and, for a new device, the typed name, else its id. */
export function previewKey(
  draft: Draft | null,
  target: ChosenTarget | null,
): string {
  const start =
    draft === null ? "none" : `${draft.start.ms ?? "?"}>${draft.start.typed ?? ""}`;
  const end =
    draft === null ? "none" : `${draft.end.ms ?? "?"}>${draft.end.typed ?? ""}`;
  const tgt =
    target === null
      ? "none"
      : target.kind === "new_device"
        ? `new:${target.name}`
        : `${target.kind}:${target.id}`;
  return `${start}~${end}~${tgt}`;
}

/** True when a preview is on screen but its request key no longer matches the
 *  current draft/target (S8 stale: Preview again before creating). */
export function previewStale(
  shownKey: string | null,
  currentKey: string,
): boolean {
  return shownKey !== null && shownKey !== currentKey;
}

/** The reason Preview is disabled, or null when it may run (S10 Partial).
 *
 *  A target must be chosen, both edges must resolve to an instant, and the panel
 *  must be online; the reason is the button's `aria-describedby` text. */
export function previewDisabledReason(
  target: ChosenTarget | null,
  draft: Draft | null,
  connected: boolean,
): StringKey | null {
  if (!connected) {
    return "banner.offline";
  }
  if (target === null) {
    return "cap.target.hint";
  }
  if (draft === null || draft.start.ms === null || draft.end.ms === null) {
    return "win.status_none";
  }
  return null;
}

/** Whether Create may be pressed (S8 preview actions).
 *
 *  Offered for every verdict except none; blocked while stale, in flight,
 *  offline, un-targeted or (a new device) unnamed. */
export function createEnabled(
  verdict: string | null,
  stale: boolean,
  pending: boolean,
  connected: boolean,
  target: ChosenTarget | null,
  name: string,
): boolean {
  if (!connected || pending || stale) {
    return false;
  }
  if (verdict === null || verdict === "none") {
    return false;
  }
  if (target === null) {
    return false;
  }
  if (target.kind === "new_device" && name.trim().length === 0) {
    return false;
  }
  return true;
}

/** The result of a Create attempt (S8 Create flow). */
export type CreateOutcome =
  | { kind: "saved"; capture: CaptureView }
  | { kind: "resnap"; preview: PreviewView }
  | { kind: "conflict" }
  | { kind: "error"; key: StringKey; params: Record<string, string | number> };

/** Map a createCapture answer, or a thrown call, to what the card renders.
 *
 *  ``ok`` -> saved; a ``resnap`` refusal carrying a preview -> resnap (accept the
 *  new preview and press again); another refusal -> its ``cap.err.*`` key, else
 *  ``error.generic`` with the code; a rejected call -> ``error.generic``, or the
 *  Phase 10 conflict banner on a ``conflict`` code. */
export function createOutcome(
  answer: CreateAnswer | null,
  error?: unknown,
): CreateOutcome {
  // `error != null` (not `!== undefined`): the panel's create flow initialises
  // its error slot to null, and a null must mean "no error" so the answer is
  // read (a saved capture or a resnap), never misreported as an unknown failure.
  if (error !== undefined && error !== null) {
    return errorCode(error) === "conflict"
      ? { kind: "conflict" }
      : { kind: "error", key: "error.generic", params: { code: rawCode(error) } };
  }
  if (answer === null) {
    return { kind: "error", key: "error.generic", params: { code: "unknown" } };
  }
  if (answer.ok) {
    return { kind: "saved", capture: answer.capture };
  }
  const refused = answer.refused;
  if (refused.code === "resnap" && answer.preview) {
    return { kind: "resnap", preview: answer.preview };
  }
  const key = errorKey(refused.code);
  return key !== null
    ? { kind: "error", key, params: refused.details }
    : { kind: "error", key: "error.generic", params: { code: refused.code } };
}
