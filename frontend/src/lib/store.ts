// Module-level panel session state that survives tab switches and a remount.
//
// The panel root sets `session.hass` in `willUpdate`, so a card component never
// needs a `hass` prop of its own. `session.traces` keeps each traces card's
// loaded runs keyed by target (`kind:id`), so switching tabs or remounting a card
// shows the already-loaded traces again without a new request (D-11, UI-SPEC S2).
import type {
  DeviceRow,
  HomeAssistant,
  PreviewView,
  ResidualAnswer,
  RunTrace,
} from "./api.ts";
import type { ChosenTarget } from "./capture-view.ts";
import { RESIDUAL_DEFAULT_RANGE, type ResidualRange } from "./chart.ts";
import type { Draft } from "./window-select.ts";

/** The load lifecycle of one traces card. */
export type TracesStatus = "idle" | "loading" | "loading_more" | "ready" | "error";

/** One traces card's session state (loaded runs and the last load status). */
export interface TracesState {
  status: TracesStatus;
  /** The occurrence starts the last request asked for, newest first. */
  starts: number[];
  /** Loaded runs keyed by their `start_ms`. */
  runs: Map<number, RunTrace>;
  /** The small-multiples / overlay switch (S2 populated; default multiples). */
  view: "multiples" | "overlay";
  /** True after `traces.hide`: the loaded runs are kept but the card reads Initial. */
  collapsed: boolean;
  /** The load kind that failed, so the error retry re-runs exactly it (a
   *  failed "more"/"refresh" must not reset the card to the first page). */
  failedKind: "first" | "more" | "refresh" | null;
}

/** The Devices tab's list state (PANEL-05, D-15): kept in the session so a tab
 *  switch or a remount re-shows the rows without a request. */
export interface DevicesState {
  rows: DeviceRow[] | null;
  loading: boolean;
  error: string | null;
}

/** The residual chart's session state (S9): the chosen range, the view's end ms
 *  (null is the newest page) and the last answer. Kept in the session so a tab
 *  switch or a remount re-shows the same view without a new request (D-07). */
export interface ResidualState {
  rangeS: ResidualRange;
  endMs: number | null;
  answer: ResidualAnswer | null;
}

/** The Capture tab's session state (S6/S7/S8): the chosen target, its typed
 *  name, and the drawn-window preview with its request state, so a tab switch or
 *  a remount keeps them (D-01). */
export interface CaptureSessionState {
  target: ChosenTarget | null;
  newName: string;
  /** The shown preview (S8 preview mode), or null before one exists. */
  preview: PreviewView | null;
  /** The request key of the shown preview (S8 stale), or null. */
  previewKey: string | null;
  /** The preview request is in flight (S8 loading, S10 pending). */
  previewLoading: boolean;
  /** A preview/save refusal text, shown above the Preview button (S8 error). */
  previewError: string | null;
  /** A Create request is in flight (S8 create_pending). */
  creating: boolean;
  /** A Create refusal text, shown above the Create button (S8 error). */
  createError: string | null;
  /** A saved capture and its name (S8 success block), or null. */
  saved: { name: string | null } | null;
  /** The last create re-snapped and the preview was replaced (S8 resnap). */
  resnap: boolean;
}

/** The panel session: the live `hass`, one traces state per target, the
 *  Devices tab's list state and the residual chart's view. */
export const session: {
  hass: HomeAssistant | null;
  traces: Map<string, TracesState>;
  devices: DevicesState;
  capture: CaptureSessionState;
  residual: ResidualState;
  draft: Draft | null;
} = {
  hass: null,
  traces: new Map(),
  devices: { rows: null, loading: false, error: null },
  capture: {
    target: null,
    newName: "",
    preview: null,
    previewKey: null,
    previewLoading: false,
    previewError: null,
    creating: false,
    createError: null,
    saved: null,
    resnap: false,
  },
  residual: { rangeS: RESIDUAL_DEFAULT_RANGE, endMs: null, answer: null },
  draft: null,
};

/** Reset the Capture tab's session state (a fresh dev-harness scenario). */
export function clearCapture(): void {
  session.capture = {
    target: null,
    newName: "",
    preview: null,
    previewKey: null,
    previewLoading: false,
    previewError: null,
    creating: false,
    createError: null,
    saved: null,
    resnap: false,
  };
  session.draft = null;
}

/** Reset the residual chart's session state (a fresh dev-harness scenario). */
export function clearResidual(): void {
  session.residual = { rangeS: RESIDUAL_DEFAULT_RANGE, endMs: null, answer: null };
  session.draft = null;
}

/** The `session.traces` key of a target. */
export function tracesKey(kind: string, id: string): string {
  return `${kind}:${id}`;
}

/** A fresh traces state for a target that has not loaded yet. */
export function emptyTracesState(): TracesState {
  return {
    status: "idle",
    starts: [],
    runs: new Map(),
    view: "multiples",
    collapsed: false,
    failedKind: null,
  };
}

/** The stored traces state of a target, or a fresh one (not stored). */
export function getTraces(kind: string, id: string): TracesState {
  return session.traces.get(tracesKey(kind, id)) ?? emptyTracesState();
}

/** Replace the stored traces state of a target. */
export function setTraces(kind: string, id: string, state: TracesState): void {
  session.traces.set(tracesKey(kind, id), state);
}

/** Drop every stored traces state (a reload or a list refresh). */
export function clearTraces(): void {
  session.traces.clear();
}

/** Drop the Devices tab's list state (a fresh dev-harness scenario, or a reload). */
export function clearDevices(): void {
  session.devices = { rows: null, loading: false, error: null };
}
