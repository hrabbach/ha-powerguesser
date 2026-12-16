// The mock-`hass` fixtures for the dev harness (owner clarification "Visual harness").
//
// Type-only imports from `../src/lib/api.ts` and no DOM access at import: Node's
// `audit.mjs` imports this module for the registry, the browser `main.ts` uses it
// too. A later plan adds a surface (or a scenario) by editing this registry only.
//
// `answers` maps a websocket `type` to the reply `hass.callWS` resolves with. It
// is a factory (`() => Record<type, reply-or-(msg) => reply>`) so a scenario can
// hold state between calls (e.g. hold only the second `powerguesser/traces`
// request to show the stale state) and so `main.ts` gets fresh closures per run.
// A reply that is the `HELD` marker never resolves: the card stays in the state
// it entered while the probe runs, with no timer.
import type {
  BackfillDay,
  BackfillJob,
  BackfillPreview,
  BackfillRecord,
  BackfillState,
  BelowMin,
  CandidateRow,
  CaptureOpen,
  CaptureStateAnswer,
  CaptureTargets,
  CaptureView,
  CompareAnswer,
  CompareSide,
  CompareTrace,
  DeviceBackfill,
  DeviceDetail,
  DeviceDrift,
  DeviceProposal,
  DeviceRow,
  DeviceValidation,
  DismissedRun,
  HomeAssistant,
  LearningMonth,
  LearningRunProgress,
  LearningRunRecord,
  LearningState,
  MergeOutcome,
  MergeTarget,
  MergeUndo,
  PreviewView,
  ReportView,
  ResidualAnswer,
  RunTrace,
  ShareBuild,
  ShareRow,
  ShareSection,
  ShareState,
  ShareUpload,
  ShareUploadConsent,
  ShareUploadStatus,
  Trace,
  TracesAnswer,
} from "../src/lib/api.ts";
import { SHARE_CATEGORIES } from "../src/lib/api.ts";
import type { StringKey } from "../src/i18n/en.ts";
import { previewKey } from "../src/lib/capture-view.ts";
import { formatBytes, formatWhen } from "../src/lib/format.ts";
import { t, type Lang } from "../src/lib/i18n.ts";
import { PRIVACY_FACTS, privacyFact } from "../src/lib/privacy-facts.ts";
import { exportFileName } from "../src/lib/share-view.ts";
import { session } from "../src/lib/store.ts";

/** A promise that never resolves: keeps a loading state visible while probing. */
export const HELD = Symbol("held");

export interface ClickSpec {
  /** The element's tag name, e.g. `pg-button`, `pg-candidate-row`, `pg-segmented`. */
  tag: string;
  /** An i18n key whose resolved label the element must contain. */
  key?: StringKey;
  /** Parameters that resolve a `key`'s placeholders. A control whose label
   *  carries `{n}` (`occ.section`) or `{min}` cannot be clicked by its bare key
   *  (the harness resolves a key with no arguments, leaving the placeholders
   *  literal), so the values travel here. */
  params?: Record<string, string | number>;
  /** A literal label the element must contain. */
  text?: string;
  /** Which match to click when several share the tag (default 0). */
  index?: number;
  /** A CSS selector inside the matched element's shadow root: that inner element
   *  is clicked instead of the first button (a native checkbox, a select). */
  inner?: string;
  /** With `inner` on a select: the option value to choose, then a `change`
   *  event, as a pointer choice would fire it. */
  value?: string;
  /** A key to press on the matched element (its inner button, or the element).
   *  `Enter`/`Space` on a `<button>` focus and activate it the way a real press
   *  does (`pg-button` carries no key handler of its own, so only a real
   *  activation opens its dialog); every other key is a synthetic keydown then
   *  keyup, so a roving-tab strip moves. The tab selected after the press is
   *  appended to `window.__pgKeyLog`. */
  press?: string;
}

/** A probe parameter: a literal, or a function of the page language for a figure
 *  the language formats (a size, a category label). */
export type ProbeParam = string | number | ((lang: Lang) => string);

/** A UI-SPEC cell probe: an i18n key, or a key with the parameters that resolve
 *  its placeholders (`occ.section` with `{n}`). A bare key is resolved with no
 *  parameters, so a cell that names a parameterised string must carry the
 *  values the DOM renders. */
export type CellProbe =
  | StringKey
  | { key: StringKey; params: Record<string, ProbeParam> };

export interface Scenario {
  name: string;
  /** Fresh answer closures per run. */
  answers: () => Record<string, unknown>;
  /** Clicks after the surface is open (e.g. the Load button). */
  steps?: ClickSpec[];
  /** Runs after `clearResidual` and before the panel mounts (e.g. seed a draft). */
  before?: () => void;
  /** When true the mount runs offline (`hass.connected` false), so the panel's
   *  write controls are `aria-disabled` and stay focusable (UI-SPEC Banners). */
  offline?: boolean;
  /** Extra milliseconds to wait after the steps before the probes run. A write
   *  scenario flips a button's fill (outlined to filled) and `pg-button` fades
   *  its background over 120 ms; the contrast probe must not read a frame in the
   *  middle of that fade, so such a scenario settles first. */
  settle?: number;
  /** UI-SPEC cell ID -> an i18n key (or a key with its placeholder values)
   *  whose text must be visible. */
  cells: Record<string, CellProbe>;
}

export interface Surface {
  /** The clicks that open the surface (a candidate row, then any tab). */
  open: ClickSpec[];
  /** Optional per-surface `[width, height]` pairs. `audit.mjs` uses these when
   *  present and its default `WIDTHS` otherwise; the merge surface declares the
   *  UI-SPEC matrix's 360 / 768 / 1280 px. */
  widths?: [number, number][];
  scenarios: Scenario[];
}

/** The ws client surface the fake hass implements. */
export type FakeHass = HomeAssistant;

const ROW: CandidateRow = {
  signature_id: "sig-trace",
  kind: "switched",
  origin: null,
  name: "Kettle",
  first_label: null,
  status: "validated",
  share_train: 0.05,
  share_val: 0.045,
  examples: null,
  runs: 25,
  gate: null,
  confirmable: true,
  aliases_count: 0,
  overlaps: null,
  similar_dismissed: false,
  plug_session_active: false,
  expect: "0".repeat(16),
  merge_outcome: null,
};

const XSS_NAME = "<img src=x onerror=alert(1)> **bold**";

/** The share surface's build id: 64 hex characters in eight distinct groups, so
 *  the wrapping at group boundaries and an old SHA left on a stale page are both
 *  visible to the probes. */
const SHARE_SHA = [
  "3f9c1a7e",
  "5b2d8460",
  "6a1be4f0",
  "8c9d7253",
  "ab41e6f0",
  "c8d92b7e",
  "5a3164f9",
  "d0c7b2e8",
].join("");

const SHARE_LIMIT_BYTES = 4_000_000;
/** A fixed instant for the upload consent fixtures (2026-12-09T12:00:00Z), so a
 *  rendered time is the same on every run. */
const SHARE_NOW_MS = 1_796_817_600_000;
/** The collection host every upload fixture names, and the Home Assistant time
 *  zone the dev page stamps times in (main.ts's `tz` default). */
const SHARE_HOST = "collect.example.test";
const SHARE_TZ = "Europe/Berlin";

// Plan 17-11: constants of the upload scenarios. They sit here, with the other
// constants, because the surface registry is built at import, before the
// scenario functions below are reached.
const UP_HOST: Record<string, ProbeParam> = { host: SHARE_HOST };

/** The first 8 characters of the preview's build id (the Upload now note). */
const UP_SHA8 = SHARE_SHA.slice(0, 8);
const UP_DAY_MS = 86_400_000;
const UP_NEXT_MS = SHARE_NOW_MS + 6 * UP_DAY_MS;

/** The clicks a user makes on card 6 and on the window checkbox of card 2. */
const UP_TICK: ClickSpec = { tag: "pg-share-upload-card", inner: "input.tick" };
const UP_GIVE: ClickSpec = { tag: "pg-button", key: "share.upload.consent.cta" };
const UP_REGIVE: ClickSpec = { tag: "pg-button", key: "share.upload.reconsent.cta" };
const UP_NOW: ClickSpec = { tag: "pg-button", key: "share.upload.now.cta" };
const UP_WITHDRAW: ClickSpec = { tag: "pg-button", key: "share.upload.withdraw.cta" };
const UP_SCHEDULE: ClickSpec = { tag: "pg-share-upload-card", inner: "input.schedule" };
const UP_WINDOW: ClickSpec = { tag: "pg-share-consent-card", inner: "input[type=checkbox]" };
/** The poll interval is 3 s: a flow that waits for the upload to finish settles
 *  past it, and the toast (5 s) is still up when the probes read it. */
const UP_POLL_SETTLE_MS = 3300;

const BASE_MS = 1_764_000_000_000;
const HOUR = 3_600_000;

/** Plan 20-10: the Training surface's fixed "now" (2026-12-14T09:00:00Z). It
 *  sits with the other constants because the surface registry is built at import,
 *  before the scenario functions below are reached. */
const TRAIN_NOW_MS = Date.UTC(2026, 11, 14, 9, 0, 0);

/** Plan 21-05: the resembled device uuid/name shared by the Resembles fixtures.
 *  They sit here, above the registry, because `resemblesScenarios()` runs at
 *  import (before the builder functions below are reached). */
const RS_UUID = "dev-resembles-0001";
const RS_DEVICE = "Kettle";

/** `count` occurrence starts, newest first, one hour apart. */
function starts(count: number): number[] {
  return Array.from({ length: count }, (_, i) => BASE_MS - i * HOUR);
}

/** A small raw-sample trace (k 1): a 180 s run with a tail. */
function trace(startMs: number, gaps = 0): Trace {
  const w: (number | null)[] = [0, 0, 1800, 2400, 2200, 2100, 2000, 120, 0];
  if (gaps > 0) {
    w.splice(5, 1, null);
  }
  return {
    start_ms: startMs,
    step_ms: 30_000,
    k: 1,
    w,
    gaps,
    min_w: 0,
    max_w: 2400,
  };
}

function run(startMs: number, state: RunTrace["state"], gaps = 0): RunTrace {
  return {
    start_ms: startMs,
    state,
    dur_s: 180,
    trace: state === "ok" ? trace(startMs, gaps) : null,
  };
}

function candidate(occurrenceStarts: number[], evidenceState: string) {
  return {
    candidate: ROW,
    evidence: {
      state: evidenceState,
      data:
        evidenceState === "ready"
          ? {
              n_runs: occurrenceStarts.length,
              n_total: occurrenceStarts.length,
              occurrences: occurrenceStarts.map((start_ms) => ({
                start_ms,
                dur_s: 180,
                step_w: 2000,
                energy_wh: 60,
              })),
              rhythm: null,
              rhythm_min_runs: 5,
            }
          : null,
    },
  };
}

/** The standard answers: a single candidate with `count` runs; traces all ok. */
function standard(count: number, mode: "ok" | "empty" | "aged" | "error" | "mixed") {
  const occ = mode === "empty" ? [] : starts(count);
  let tracesCalls = 0;
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
    },
    "powerguesser/review/candidate": candidate(occ, "ready"),
    "powerguesser/traces": (msg: { starts: number[] }): TracesAnswer | typeof HELD => {
      tracesCalls += 1;
      if (mode === "error") {
        throw { code: "unknown", message: "boom" };
      }
      const requested = msg.starts ?? [];
      if (mode === "aged") {
        return {
          state: "ready",
          traces: requested.map((start) => run(start, "aged")),
        };
      }
      if (mode === "mixed") {
        return {
          state: "ready",
          traces: requested.map((start, i) =>
            i === 0 ? run(start, "aged") : run(start, "ok", i === 1 ? 1 : 0),
          ),
        };
      }
      void tracesCalls;
      return {
        state: "ready",
        traces: requested.map((start) => run(start, "ok")),
      };
    },
  });
}

// --- Plan 11-02: the weekday-by-hour heatmap surface (UI-SPEC S3) ----------

const HA_TZ = "Europe/Berlin";

/** A 7 x 24 count grid; `cells` keys are "weekday:hour" (weekday 0 = Monday). */
function grid(cells: Record<string, number>): number[][] {
  const counts = Array.from({ length: 7 }, () => Array<number>(24).fill(0));
  for (const [key, value] of Object.entries(cells)) {
    const [weekday, hour] = key.split(":").map(Number);
    counts[weekday][hour] = value;
  }
  return counts;
}

/** A candidate-detail answer carrying the given heat block and evidence state. */
function heatCandidate(opts: {
  heat: { tz: string; counts: number[][] } | null;
  nRuns: number;
  state?: "ready" | "pending" | "failed";
}): unknown {
  const state = opts.state ?? "ready";
  return {
    candidate: ROW,
    evidence: {
      state,
      data:
        state === "ready"
          ? {
              n_runs: opts.nRuns,
              n_total: opts.nRuns,
              occurrences: starts(Math.min(opts.nRuns, 3)).map((start_ms) => ({
                start_ms,
                dur_s: 180,
                step_w: 2000,
                energy_wh: 60,
              })),
              rhythm: null,
              rhythm_min_runs: 5,
              heat: opts.heat,
            }
          : null,
    },
  };
}

/** The standard answers with the candidate-detail reply and row name overridden. */
function heatAnswers(
  candidate: unknown,
  name?: string,
): () => Record<string, unknown> {
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [name ? { ...ROW, name } : ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
    },
    "powerguesser/review/candidate": candidate,
    "powerguesser/traces": () => ({ state: "ready", traces: [] }),
  });
}

// Three levels and a three-digit count (100) so clipping shows up in both
// orientations; the counts sum to n_runs (D-09).
const POPULATED = grid({
  "0:0": 100,
  "0:1": 40,
  "0:2": 20,
  "0:3": 10,
  "0:4": 5,
  "0:5": 2,
  "0:6": 1,
  "1:0": 12,
  "1:1": 6,
  "1:2": 3,
  "1:3": 1,
  "2:0": 50,
});
const POPULATED_RUNS = 250;

export const surfaces: Record<string, Surface> = {
  traces: {
    open: [{ tag: "pg-candidate-row", index: 0 }],
    scenarios: [
      {
        name: "default",
        answers: standard(25, "ok"),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.populated": "traces.view_multiples", "S2.overflow": "traces.heading" },
      },
      {
        name: "loading",
        answers: () => ({
          ...standard(25, "ok")(),
          "powerguesser/traces": () => HELD,
        }),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.loading": "common.loading" },
      },
      {
        name: "empty",
        answers: standard(0, "empty"),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.empty": "traces.none" },
      },
      {
        name: "error",
        answers: standard(25, "error"),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.error": "traces.error" },
      },
      {
        name: "one-run",
        answers: standard(1, "ok"),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.zero-one-many": "traces.all.one" },
      },
      {
        name: "aged-and-gap",
        answers: standard(8, "mixed"),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.partial": "traces.gaps" },
      },
      {
        name: "all-aged",
        answers: standard(8, "aged"),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.aged-out": "traces.aged_all" },
      },
      {
        name: "long-text",
        answers: () => {
          const base = standard(24, "ok")();
          base["powerguesser/review/list"] = {
            candidates: [{ ...ROW, name: XSS_NAME + " " + "ä".repeat(64) }],
            total: 1,
            truncated: false,
            orphan_count: 0,
          };
          return base;
        },
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: { "S2.long-text": "traces.heading" },
      },
      {
        name: "stale",
        answers: () => {
          const base = standard(8, "ok")();
          let calls = 0;
          base["powerguesser/traces"] = (msg: { starts: number[] }) => {
            calls += 1;
            if (calls > 1) {
              return HELD;
            }
            return {
              state: "ready",
              traces: (msg.starts ?? []).map((start) => run(start, "ok")),
            };
          };
          return base;
        },
        steps: [
          { tag: "pg-button", key: "traces.load" },
          { tag: "pg-button", key: "nav.refresh" },
        ],
        cells: { "S2.stale": "traces.heading" },
      },
    ],
  },
  heatmap: {
    open: [{ tag: "pg-candidate-row", index: 0 }],
    // The scenarios run in this order and the audit's one screenshot per
    // combination is taken after them all, so the populated table is last: the
    // saved images then document the heatmap itself (the placeholder states are
    // proven by their cell probes).
    scenarios: [
      {
        name: "loading",
        answers: () => ({
          ...heatAnswers(heatCandidate({ heat: null, nRuns: 0 }))(),
          "powerguesser/review/candidate": HELD,
        }),
        cells: { "S3.loading": "common.loading" },
      },
      {
        name: "stale",
        answers: heatAnswers(
          heatCandidate({ heat: null, nRuns: 0, state: "pending" }),
        ),
        cells: { "S3.stale": "evidence.pending" },
      },
      {
        name: "error",
        answers: heatAnswers(
          heatCandidate({ heat: null, nRuns: 0, state: "failed" }),
        ),
        cells: { "S3.error": "evidence.failed" },
      },
      {
        name: "no-heat",
        answers: heatAnswers(heatCandidate({ heat: null, nRuns: 5 })),
        cells: { "S3.partial": "heat.unavailable" },
      },
      {
        name: "other-zone",
        answers: heatAnswers(
          heatCandidate({
            heat: { tz: "UTC", counts: grid({ "0:0": 3 }) },
            nRuns: 3,
          }),
        ),
        cells: { "S3.partial": "heat.unavailable" },
      },
      {
        name: "empty",
        answers: heatAnswers(
          heatCandidate({ heat: { tz: HA_TZ, counts: grid({}) }, nRuns: 0 }),
        ),
        cells: { "S3.empty": "heat.none" },
      },
      {
        name: "one-run",
        answers: heatAnswers(
          heatCandidate({ heat: { tz: HA_TZ, counts: grid({ "0:0": 1 }) }, nRuns: 1 }),
        ),
        cells: { "S3.zero-one-many": "heat.legend" },
      },
      {
        // Row 19: a fall-back day (2026-10-25, weekday 6): the cells still sum
        // to n_runs (D-09) with runs in the repeated hour.
        name: "fall-back",
        answers: heatAnswers(
          heatCandidate({
            heat: { tz: HA_TZ, counts: grid({ "6:2": 4, "6:3": 2, "6:7": 3 }) },
            nRuns: 9,
          }),
        ),
        cells: { "S3.populated": "heat.legend" },
      },
      {
        // Row 19: a spring-forward day (2026-03-29, weekday 6): the cells still
        // sum to n_runs with the skipped hour empty.
        name: "spring-forward",
        answers: heatAnswers(
          heatCandidate({
            heat: { tz: HA_TZ, counts: grid({ "6:1": 2, "6:4": 3, "6:9": 1 }) },
            nRuns: 6,
          }),
        ),
        cells: { "S3.populated": "heat.legend" },
      },
      {
        name: "long-text",
        answers: heatAnswers(
          heatCandidate({ heat: { tz: HA_TZ, counts: POPULATED }, nRuns: POPULATED_RUNS }),
          XSS_NAME + " " + "\u00e4".repeat(64),
        ),
        cells: { "S3.long-text": "heat.heading" },
      },
      {
        name: "default",
        answers: heatAnswers(
          heatCandidate({
            heat: { tz: HA_TZ, counts: POPULATED },
            nRuns: POPULATED_RUNS,
          }),
        ),
        cells: {
          "S3.populated": "heat.legend",
          "S3.overflow": "heat.heading",
        },
      },
    ],
  },
  // --- Plan 11-03: the Devices tab surface (UI-SPEC S1, S12, S13) -------------
  // The `open` step switches to the Devices tab only: in narrow the list shows
  // (no selection), in wide the two-pane layout shows. S13 scenarios add the
  // first-row click as a step so the detail is open at both widths.
  devices: {
    open: [{ tag: "button", key: "tab.devices" }],
    scenarios: [
      {
        name: "list-populated",
        answers: devicesAnswers([
          devRow(),
          devRow({ uuid: "dev-2", name: "Oven", kind: "program" }),
        ]),
        cells: {
          "S12.populated": "dev.note",
          "S12.overflow": "dev.note",
          "S1.long-text": "tab.review",
          "S1.overflow": "tab.devices",
        },
      },
      {
        name: "list-partial",
        answers: devicesAnswers([
          devRow({ name: null, unvalidated: true, via: null, error_pct: null, split_pct: 3.2 }),
        ]),
        cells: { "S12.partial": "dev.row.no_figure" },
      },
      {
        name: "list-empty",
        answers: devicesAnswers([]),
        cells: { "S12.empty": "dev.empty.heading" },
      },
      {
        name: "list-loading",
        answers: () => ({
          ...devicesAnswers([devRow()])(),
          "powerguesser/devices/list": () => HELD,
        }),
        cells: { "S12.loading": "common.loading" },
      },
      {
        name: "list-error",
        answers: () => ({
          ...devicesAnswers([devRow()])(),
          "powerguesser/devices/list": () => {
            throw { code: "unknown", message: "boom" };
          },
        }),
        cells: { "S12.error": "dev.error_heading" },
      },
      {
        name: "list-one",
        answers: devicesAnswers([devRow()]),
        cells: { "S12.zero-one-many": "kind.switched" },
      },
      {
        name: "list-many-long",
        answers: devicesAnswers(
          Array.from({ length: 30 }, (_, i) =>
            devRow({
              uuid: `dev-${i}`,
              name: i === 0 ? "\u00e4".repeat(64) : `Device ${i}`,
              kind: i % 2 ? "program" : "switched",
            }),
          ),
        ),
        cells: { "S12.long-text": "dev.note" },
      },
      {
        name: "list-stale",
        answers: () => {
          const base = devicesAnswers([devRow()])();
          let calls = 0;
          base["powerguesser/devices/list"] = () => {
            calls += 1;
            if (calls > 1) {
              return HELD;
            }
            return { devices: [devRow()], total: 1 };
          };
          return base;
        },
        steps: [{ tag: "pg-button", key: "nav.refresh_tab" }],
        cells: { "S12.stale": "dev.note" },
      },
      {
        name: "detail-populated",
        answers: devicesAnswers(
          [devRow()],
          devDetail(devRow(), {
            drift: devDrift({
              detected: true,
              reason: "match_score_low",
              since_ms: Date.UTC(2026, 10, 24),
              evidence: "sufficient",
            }),
          }),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S13.populated": "dev.val.heading" },
      },
      {
        name: "detail-partial",
        answers: devicesAnswers(
          [devRow()],
          devDetail(devRow(), {
            validation: devValidation({
              nde: null,
              mae_w: null,
              baseline_nde: null,
              n_events: null,
            }),
          }),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S13.partial": "common.na" },
      },
      {
        name: "detail-empty-evidence",
        answers: devicesAnswers(
          [devRow()],
          devDetail(devRow(), { evidence: { state: "none", data: null } }),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S13.empty": "ov.runs" },
      },
      {
        name: "detail-loading",
        answers: () => ({
          ...devicesAnswers([devRow()])(),
          "powerguesser/devices/detail": () => HELD,
        }),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S13.loading": "common.loading" },
      },
      {
        name: "detail-error",
        answers: () => ({
          ...devicesAnswers([devRow()])(),
          "powerguesser/devices/detail": () => {
            throw { code: "unknown", message: "boom" };
          },
        }),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S13.error": "error.retry" },
      },
      {
        name: "detail-aged",
        answers: devicesAnswers(
          [devRow()],
          devDetail(devRow()),
          (msg: { starts?: number[] }) => ({
            state: "ready",
            traces: (msg.starts ?? []).map((start) => run(start, "aged")),
          }),
        ),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "traces.load" },
        ],
        cells: { "S13.aged-out": "traces.aged_all" },
      },
      {
        name: "detail-stale",
        answers: () => {
          const base = devicesAnswers([devRow()], devDetail(devRow()))();
          let calls = 0;
          base["powerguesser/devices/detail"] = () => {
            calls += 1;
            if (calls > 1) {
              throw { code: "conflict", message: "gone" };
            }
            return devDetail(devRow());
          };
          return base;
        },
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "nav.refresh_tab" },
        ],
        cells: { "S13.stale": "banner.conflict" },
      },
      {
        name: "detail-long-text",
        answers: devicesAnswers(
          [devRow({ name: XSS_NAME + " " + "\u00e4".repeat(64) })],
          devDetail(devRow({ name: XSS_NAME + " " + "\u00e4".repeat(64) })),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S13.long-text": "dev.val.heading" },
      },
      {
        name: "report-passed",
        answers: devicesAnswers(
          [devRow()],
          undefined,
          undefined,
          reportOf("passed", {
            measured: 4,
            passed: 2,
            classes_passed: 1,
            sessions_passed: 1,
            classes: [
              {
                class: "switched_1.5_3kw_1_level",
                peers: 3,
                passing: 2,
                median_error_pct: 11.0,
                max_error_pct: 20.0,
                passes: true,
              },
              {
                class: "switched_over_3kw_1_level",
                peers: 1,
                passing: 0,
                median_error_pct: 30.0,
                max_error_pct: 30.0,
                passes: false,
              },
            ],
            sessions: [
              {
                name: "Kettle",
                window_start_ms: Date.UTC(2026, 10, 3),
                window_end_ms: Date.UTC(2026, 10, 18),
                error_pct: 6.0,
                passes: true,
                reason: null,
              },
            ],
          }),
        ),
        cells: {
          "S14.populated": "report.state.passed",
          "S14.stale": "report.heading",
        },
      },
      {
        name: "report-not-passed",
        answers: devicesAnswers(
          [devRow()],
          undefined,
          undefined,
          reportOf("not_passed", { measured: 3, passed: 0 }),
        ),
        cells: {
          "S14.populated": "report.state.not_passed",
          "S14.aged-out": "report.heading",
        },
      },
      {
        name: "report-none",
        answers: devicesAnswers([devRow()], undefined, undefined, reportOf("none")),
        cells: { "S14.empty": "report.none" },
      },
      {
        name: "report-refused",
        answers: devicesAnswers(
          [devRow()],
          undefined,
          undefined,
          reportOf("refused", { reason: "insufficient_data" }),
        ),
        cells: { "S14.partial": "report.state.refused" },
      },
      {
        name: "report-refused-long",
        answers: devicesAnswers(
          [devRow()],
          undefined,
          undefined,
          reportOf("refused", { reason: "event_types_mismatch" }),
        ),
        cells: { "S14.long-text": "report.heading" },
      },
      {
        name: "report-zero-many",
        answers: devicesAnswers(
          [devRow()],
          undefined,
          undefined,
          reportOf("passed", {
            measured: 30,
            passed: 4,
            classes_passed: 2,
            sessions_passed: 1,
            classes: Array.from({ length: 6 }, (_, i) => ({
              class: `class_${i}`,
              peers: 2,
              passing: 1,
              median_error_pct: 10.0,
              max_error_pct: 20.0,
              passes: i < 2,
            })),
            sessions: Array.from({ length: 5 }, (_, i) => ({
              name: `Device ${i}`,
              window_start_ms: Date.UTC(2026, 10, 3),
              window_end_ms: Date.UTC(2026, 10, 18),
              error_pct: 6.0,
              passes: i === 0,
              reason: i === 0 ? null : "insufficient_data",
            })),
          }),
        ),
        steps: [{ tag: "button", key: "report.show" }],
        cells: {
          "S14.zero-one-many": "report.col.class",
          "S14.overflow": "report.col.window",
        },
      },
      {
        name: "report-loading",
        answers: () => ({
          ...devicesAnswers([devRow()])(),
          "powerguesser/devices/report": () => HELD,
        }),
        cells: { "S14.loading": "common.loading" },
      },
      {
        name: "report-error",
        answers: () => ({
          ...devicesAnswers([devRow()])(),
          "powerguesser/devices/report": () => {
            throw { code: "unknown", message: "boom" };
          },
        }),
        cells: { "S14.error": "error.load_body" },
      },
    ],
  },
  // --- Plan 13-03: the S15 Update available card + S16 update chip surface ---
  // The `open` step switches to the Devices tab only; the detail scenarios add
  // the first-row click as a step so the card is open at both widths. The
  // list-chip scenario keeps the list, so the row chip is on screen in narrow.
  proposal: {
    open: [{ tag: "button", key: "tab.devices" }],
    scenarios: [
      {
        name: "list-chip",
        answers: devicesAnswers(
          [devRow({ update_available: true })],
          proposalDetail(),
        ),
        cells: { "S16.chip": "chip.update_available" },
      },
      {
        name: "learning",
        answers: devicesAnswers(
          [devRow({ update_available: true })],
          proposalDetail(),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: {
          "S15.heading": "prop.heading",
          "S15.score": "prop.score",
          "S15.ev": "prop.ev.heading",
          "S15.accept": "prop.accept",
          "S15.discard": "prop.discard",
          "S15.validation": "prop.validation_note",
          "S15.reversible": "prop.reversible",
        },
      },
      {
        name: "capture",
        answers: devicesAnswers(
          [devRow({ update_available: true })],
          proposalDetail({ source: "capture", capture_ids_n: 3 }),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S15.captures": "prop.ev.captures" },
      },
      {
        name: "missing-score",
        answers: devicesAnswers(
          [devRow({ update_available: true })],
          proposalDetail({ active_S: null }),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S15.partial": "common.na" },
      },
      {
        // Unknown source and basis codes render their unknown strings (which
        // carry {code}); the probe pins a placeholder-free line the same card
        // shows, while the render itself is exercised by the scenario.
        name: "unknown-source-basis",
        answers: devicesAnswers(
          [devRow({ update_available: true })],
          proposalDetail({ source: "quantum", basis: "mystery" }),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S15.unknown": "prop.intro" },
      },
      {
        name: "xss-name",
        answers: devicesAnswers(
          [devRow({ name: XSS_NAME, update_available: true })],
          proposalDetail({}, devRow({ name: XSS_NAME, update_available: true })),
        ),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "S15.long-text": "prop.discard_hint" },
      },
    ],
  },
  // --- Plan 13-10: the occurrence-dismissal audit surface (UI-SPEC S17-S22) ---
  // A candidate (or device) detail with the dismissal read model: the Recent
  // runs action column (S17), the tile footer and overlay hint (S18), the Undo
  // toast (S19), the plug-labelled confirm (S20), the Dismissed (N) list with
  // its three owner states (S21), the below-minimum / recompute / excluded notes
  // (S22) and the offline (aria-disabled) controls. `open` selects the first
  // candidate; the device scenarios switch to the Devices tab and click row 0.
  dismissal: {
    open: [{ tag: "pg-candidate-row", index: 0 }],
    scenarios: [
      {
        // The four run kinds in the Recent runs list: a captured plug-labelled
        // run, a detected run the backend marks plug_labelled (D-22), a captured
        // run and plain detected runs.
        name: "populated",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [
              occRow(BASE_MS, { captured: true, detected: false, plug_labelled: true }),
              occRow(BASE_MS - HOUR, { plug_labelled: true }),
              occRow(BASE_MS - 2 * HOUR, { captured: true }),
              occRow(BASE_MS - 3 * HOUR),
              occRow(BASE_MS - 4 * HOUR),
            ],
          }),
        }),
        cells: { "S17.populated": "occ.dismiss" },
      },
      {
        // Dismissing the plug-labelled run opens the S20 confirm dialog (the
        // safe default "Keep run" takes focus; nothing is dismissed by the tap).
        name: "plug-dialog",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [
              occRow(BASE_MS, { captured: true, detected: false, plug_labelled: true }),
              occRow(BASE_MS - HOUR),
            ],
          }),
        }),
        steps: [{ tag: "pg-button", key: "occ.dismiss", index: 0 }],
        cells: { "S20.cancel": "occcfm.cancel", "S20.cta": "occcfm.cta" },
      },
      {
        // Everything dismissed: the runs table and the traces card both say so.
        name: "all-dismissed",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [],
            dismissed: [
              dismissedRow("tomb-1", { kind: "candidate", name: null, state: "here" }),
            ],
          }),
        }),
        cells: {
          "S17.all_dismissed": "runs.all_dismissed",
          "S18.all_dismissed": "traces.all_dismissed",
        },
      },
      {
        // The Dismissed (N) list expanded with the three owner states (here /
        // other / gone) and the global note.
        name: "dismissed-list",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS), occRow(BASE_MS - HOUR)],
            dismissed: [
              dismissedRow("tomb-here", { kind: "candidate", name: null, state: "here" }),
              dismissedRow(
                "tomb-other",
                { kind: "device", name: "Oven", state: "other" },
                { captured: true, start_ms: BASE_MS - HOUR },
              ),
              dismissedRow("tomb-gone", { kind: "candidate", name: null, state: "gone" }, {
                start_ms: BASE_MS - 2 * HOUR,
              }),
            ],
          }),
        }),
        steps: [{ tag: "pg-button", key: "occ.section", params: { n: 3 } }],
        cells: {
          "S21.section": { key: "occ.section", params: { n: 3 } },
          "S21.global_note": "occ.global_note",
          "S21.from_here": "occ.from_here",
          "S21.from_gone": "occ.from_gone",
        },
      },
      {
        // A single "other" owner: the provenance line names it and the row's
        // Restore button is offered.
        name: "dismissed-other",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS)],
            dismissed: [
              dismissedRow("tomb-other", { kind: "device", name: "Oven", state: "other" }, {
                captured: true,
              }),
            ],
          }),
        }),
        steps: [{ tag: "pg-button", key: "occ.section", params: { n: 1 } }],
        cells: {
          "S21.from_other": { key: "occ.from_other", params: { name: iso("Oven") } },
          "S21.restore": "occ.restore",
        },
      },
      {
        // The below-minimum notice and the recompute line with its Check again.
        name: "below-min",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS), occRow(BASE_MS - HOUR)],
            below_min: { n: 2, min: 8 },
            recomputing: true,
          }),
        }),
        cells: {
          "S22.below_min": { key: "occ.below_min.other", params: { n: 2, min: 8 } },
          "S22.recomputing": "evidence.recomputing",
          "S22.check_again": "evidence.pending_action",
        },
      },
      {
        // A one-tap dismissal from a Recent runs row shows the Undo toast.
        name: "dismiss-toast",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS), occRow(BASE_MS - HOUR)],
          }),
          dismiss: { id: "tomb-1", below_min: null },
        }),
        steps: [{ tag: "pg-button", key: "occ.dismiss", index: 0 }],
        cells: { "S19.undo": "occ.undo" },
      },
      {
        // Small-multiple tiles with their footers, an aged-out tile and the
        // dismissed note (two stored runs are hidden).
        name: "tiles",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS), occRow(BASE_MS - HOUR), occRow(BASE_MS - 2 * HOUR)],
            dismissed: [
              dismissedRow("tomb-1", { kind: "candidate", name: null, state: "here" }),
              dismissedRow("tomb-2", { kind: "candidate", name: null, state: "here" }, {
                start_ms: BASE_MS - HOUR,
              }),
            ],
          }),
          traces: (msg: { starts?: number[] }): TracesAnswer => ({
            state: "ready",
            traces: (msg.starts ?? []).map((start, i) =>
              run(start, i === 1 ? "aged" : "ok", i === 2 ? 1 : 0),
            ),
          }),
        }),
        steps: [{ tag: "pg-button", key: "traces.load" }],
        cells: {
          "S18.shown": { key: "traces.shown", params: { shown: 3, total: 3 } },
          "S18.aged": "traces.aged_tile",
          "S18.dismissed_note": {
            key: "traces.dismissed_note.other",
            params: { n: 2 },
          },
        },
      },
      {
        // The overlay view: no per-run control, the hint points at the tiles.
        name: "overlay",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS), occRow(BASE_MS - HOUR), occRow(BASE_MS - 2 * HOUR)],
          }),
          traces: (msg: { starts?: number[] }): TracesAnswer => ({
            state: "ready",
            traces: (msg.starts ?? []).map((start) => run(start, "ok")),
          }),
        }),
        steps: [
          { tag: "pg-button", key: "traces.load" },
          { tag: "button", key: "traces.view_overlay" },
        ],
        cells: { "S18.overlay_hint": "traces.overlay_dismiss_hint" },
      },
      {
        // A validated device with two excluded runs; the report carries three.
        name: "device-validated",
        answers: dismissalAnswers({
          deviceRows: [devRow({ uuid: "dev-1", name: "Kettle", via: "class_holdout" })],
          deviceDetail: devDetail(devRow({ uuid: "dev-1", name: "Kettle", via: "class_holdout" }), {
            validation: devValidation({ excluded_n: 2 }),
            evidence: devEvidence(),
          }),
          report: reportOf("passed", { excluded_total: 3 }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S22.val_excluded": { key: "val.excluded.other", params: { n: 2 } },
          "S14.report_excluded": { key: "val.excluded.other", params: { n: 3 } },
        },
      },
      {
        // An unvalidated device with two excluded runs (the unvalidated branch).
        name: "device-unvalidated",
        answers: dismissalAnswers({
          deviceRows: [
            devRow({
              uuid: "dev-1",
              name: "Dishwasher",
              unvalidated: true,
              via: null,
              error_pct: null,
              split_pct: 3.2,
            }),
          ],
          deviceDetail: devDetail(
            devRow({
              uuid: "dev-1",
              name: "Dishwasher",
              unvalidated: true,
              via: null,
              error_pct: null,
              split_pct: 3.2,
            }),
            { validation: devValidation({ excluded_n: 2 }), evidence: devEvidence() },
          ),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S22.val_excluded_unvalidated": { key: "val.excluded.other", params: { n: 2 } },
        },
      },
      {
        // The XSS fixture name is the other owner's name: it renders literally
        // on the provenance line (no element is parsed from it, row 25).
        name: "xss-owner",
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS)],
            dismissed: [
              dismissedRow("tomb-xss", { kind: "device", name: XSS_NAME, state: "other" }),
            ],
          }),
        }),
        steps: [{ tag: "pg-button", key: "occ.section", params: { n: 1 } }],
        cells: {
          "S21.xss": { key: "occ.from_other", params: { name: iso(XSS_NAME) } },
        },
      },
      {
        // Offline (hass.connected false): the dismissal write controls are
        // aria-disabled, stay focusable and keep their visible labels.
        name: "offline",
        offline: true,
        answers: dismissalAnswers({
          candidate: dismissalCandidate({
            occurrences: [occRow(BASE_MS), occRow(BASE_MS - HOUR)],
            dismissed: [
              dismissedRow("tomb-1", { kind: "candidate", name: null, state: "here" }),
            ],
            recomputing: true,
          }),
        }),
        steps: [{ tag: "pg-button", key: "occ.section", params: { n: 1 } }],
        cells: {
          "S17.offline_dismiss": "occ.dismiss",
          "S21.offline_restore": "occ.restore",
          "S22.offline_check": "evidence.pending_action",
          "S13.offline_banner": "banner.offline",
        },
      },
    ],
  },
  // --- Plan 14-08: the Phase 14 merge surface (UI-SPEC S25-S31, item 45-57) ---
  // `open` is empty (the panel mounts on Review); each scenario then switches to
  // the Devices tab and clicks row 0, or selects the first Review candidate for
  // the S30 outcome states. The surface declares its own three widths (360 / 768
  // / 1280 px), so `audit.mjs` probes 4 themes x 2 languages x 3 widths.
  merge: {
    open: [],
    widths: [
      [360, 740],
      [768, 900],
      [1280, 900],
    ],
    scenarios: [
      {
        name: "s25-device-candidates",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), {
            merge_candidates: [
              {
                signature_id: "sig-2",
                expect: "0".repeat(16),
                name: "Coffee maker",
                share_train: 0.02,
              },
            ],
          }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "mrg.dev.open" },
        ],
        cells: {
          "S25.control": "mrg.dev.open",
          "S25.title": { key: "mrg.dev.title", params: { name: "Kettle" } },
          "S25.body": "mrg.dev.body",
          "S25.cta": "mrg.dev.cta",
        },
      },
      {
        // Item 47: no Add a candidate… control on a program device.
        name: "s25-program-device",
        answers: mergeAnswers({
          deviceRows: [devRow({ kind: "program" })],
          deviceDetail: devDetail(devRow({ kind: "program" })),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: { "S25.program": "kind.program" },
      },
      {
        name: "s27-marker-no-proposal",
        answers: mergeAnswers({
          deviceRows: [devRow({ merge_pending: true })],
          deviceDetail: devDetail(devRow({ merge_pending: true }), {
            pending_merge: { names: ["Kettle", "Toaster"], requested_at_ms: BASE_MS },
          }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S27.heading": "mrg.pend.heading",
          "S27.hint": "mrg.pend.outcome_hint",
        },
      },
      {
        // S27: the row chip on the device list (the list stays visible with no
        // row selected, so the chip is on screen at every width).
        name: "s27-row-chip",
        answers: mergeAnswers({
          deviceRows: [devRow({ merge_pending: true })],
          deviceDetail: devDetail(devRow({ merge_pending: true }), {
            pending_merge: { names: ["Kettle"], requested_at_ms: BASE_MS },
          }),
        }),
        steps: [{ tag: "button", key: "tab.devices" }],
        cells: { "S27.chip": "chip.merge_pending" },
      },
      {
        name: "s28-proposal-notices-off",
        answers: mergeAnswers({
          deviceRows: [devRow({ update_available: true })],
          deviceDetail: mergeProposalDetail({ plug_link_at_risk: false, multimodal: false }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S28.heading": "prop.mrg.heading",
          "S28.intro": "prop.intro_merge",
          "S28.checks": "prop.mrg.checks",
          "S28.basis": { key: "prop.score_note.merge_holdout", params: { days: 7 } },
        },
      },
      {
        name: "s28-proposal-notices-on",
        answers: mergeAnswers({
          deviceRows: [devRow({ update_available: true })],
          deviceDetail: mergeProposalDetail({ plug_link_at_risk: true, multimodal: true }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S28.plug": "prop.mrg.plug_notice",
          "S28.multimodal": "prop.mrg.multimodal_notice",
        },
      },
      {
        name: "s28-proposal-missing-figures",
        answers: mergeAnswers({
          deviceRows: [devRow({ update_available: true })],
          deviceDetail: mergeProposalDetail({
            active_S: null,
            proposed_S: null,
            n_added_runs: null,
            kept_x: null,
            kept_y: null,
          }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: { "S28.na": "common.na" },
      },
      {
        // Six long merged names, the Phase 10 XSS fixture name first; the generic
        // XSS check (item 54) proves it is never parsed as HTML.
        name: "s28-proposal-long-names",
        answers: mergeAnswers({
          deviceRows: [devRow({ update_available: true })],
          deviceDetail: mergeProposalDetail({
            merged_names: [XSS_NAME, "\u00e4".repeat(64), "Toaster", "Washer", "Dryer", "Oven"],
          }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: { "S28.long": "prop.mrg.heading" },
      },
      {
        name: "s28-proposal-unknown-basis",
        answers: mergeAnswers({
          deviceRows: [devRow({ update_available: true })],
          deviceDetail: mergeProposalDetail({ basis: "mystery" }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S28.unknown_basis": {
            key: "prop.score_basis_unknown",
            params: { code: "mystery" },
          },
        },
      },
      {
        name: "s29-applied-undoable",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf() }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S29.heading": "mrg.undo.heading",
          "S29.hint": "mrg.undo.hint",
          "S29.open": "mrg.undo.open",
        },
      },
      {
        // Item 52: the blocked button's aria-describedby resolves to the D-15
        // sentence, character for character (the check in audit.ts).
        name: "s29-applied-blocked",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), {
            merge_undo: mergeUndoOf({ state: "blocked_newer" }),
          }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S29.blocked": "mrg.undo.blocked",
          "S29.blocked_hint": "mrg.undo.hint",
        },
      },
      {
        // Empty merged_names: no list; the body uses mrg.undo.body_nonames.
        name: "s29-applied-nonames",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf({ merged_names: [] }) }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: { "S29.nonames": "mrg.undo.hint" },
      },
      {
        name: "s29-undo-dialog",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf() }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "mrg.undo.open" },
        ],
        cells: {
          "S29.cancel": "mrg.undo.cancel",
          "S29.cta": "mrg.undo.cta",
          "S29.dialog_body": "mrg.undo.dialog_body",
        },
      },
      {
        name: "s29-undo-success",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf() }),
          merge: null,
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "mrg.undo.open" },
          { tag: "pg-button", key: "mrg.undo.cta", index: 1 },
        ],
        cells: { "S29.undone": { key: "toast.mrg_undone", params: { name: "Kettle" } } },
      },
      {
        name: "s29-undo-conflict",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf() }),
          merge: () => {
            throw { code: "conflict", message: "gone" };
          },
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "mrg.undo.open" },
          { tag: "pg-button", key: "mrg.undo.cta", index: 1 },
        ],
        cells: { "S29.stale": "banner.mrg_undo_stale" },
      },
      {
        name: "s29-undo-refused",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf() }),
          merge: () => {
            throw { code: "merge_undo_blocked", message: "newer" };
          },
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "mrg.undo.open" },
          { tag: "pg-button", key: "mrg.undo.cta", index: 1 },
        ],
        cells: { "S29.refused": "banner.mrg_undo_blocked" },
      },
      {
        name: "s29-undo-pending",
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), { merge_undo: mergeUndoOf() }),
          merge: HELD,
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "mrg.undo.open" },
          { tag: "pg-button", key: "mrg.undo.cta", index: 1 },
        ],
        cells: { "S29.pending": "mrg.undo.pending" },
      },
      {
        // S26: the Review candidate's Merge into device… opens the device picker.
        name: "s26-review-picker",
        answers: mergeAnswers({
          deviceRows: [],
          list: {
            candidates: [ROW],
            total: 1,
            truncated: false,
            orphan_count: 0,
            merge_targets: [
              {
                uuid: "dev-9",
                name: "Oven",
                unvalidated: false,
                via: "class_holdout",
                merge_pending: false,
                expect_v: 2,
              },
            ],
            merge_hidden_n: 0,
          },
        }),
        steps: [
          { tag: "pg-candidate-row", index: 0 },
          { tag: "pg-button", key: "action.merge_device" },
        ],
        cells: {
          "S26.body": "mrg.cand.body",
          "S26.field": "mrg.cand.field",
          "S26.none_selected": "mrg.cand.none_selected",
          "S26.cta": "mrg.cand.cta",
        },
      },
      {
        // S27: the Review list's hidden-by-merge note (N = 2).
        name: "s27-hidden-by-merge",
        answers: mergeAnswers({
          deviceRows: [],
          list: {
            candidates: [ROW],
            total: 1,
            truncated: false,
            orphan_count: 0,
            merge_targets: [],
            merge_hidden_n: 2,
          },
        }),
        cells: { "S27.note": { key: "mrg.review_note.other", params: { n: 2 } } },
      },
      {
        // Item 47: a device row with both flags shows only chip.update_available.
        name: "chip-precedence",
        answers: mergeAnswers({
          deviceRows: [devRow({ merge_pending: true, update_available: true })],
          deviceDetail: mergeProposalDetail({}, devRow({ merge_pending: true, update_available: true })),
        }),
        steps: [{ tag: "button", key: "tab.devices" }],
        cells: { "S16.chip": "chip.update_available" },
      },
      {
        // Offline: every merge write control is aria-disabled and focusable.
        name: "offline",
        offline: true,
        answers: mergeAnswers({
          deviceRows: [devRow()],
          deviceDetail: devDetail(devRow(), {
            merge_undo: mergeUndoOf(),
            merge_candidates: [
              {
                signature_id: "sig-2",
                expect: "0".repeat(16),
                name: "Coffee maker",
                share_train: 0.02,
              },
            ],
          }),
        }),
        steps: [
          { tag: "button", key: "tab.devices" },
          { tag: "pg-device-row", index: 0 },
        ],
        cells: {
          "S29.offline_open": "mrg.undo.open",
          "S25.offline_control": "mrg.dev.open",
          "S13.offline_banner": "banner.offline",
        },
      },
      // The nine S30 outcome codes (the insufficient_data row included), the
      // unknown code and a missing-score case. Each opens the first Review
      // candidate; item 54's XSS check covers the name slots.
      ...outcomeScenarios(),
    ],
  },
  // --- Plan 15-05: the Phase 15 back-fill surface (D-08, D-10, D-11) ----------
  // The Back-filled history card and its two dialogs live on the device detail
  // (the Devices tab). `open` only switches to Devices; each scenario then selects
  // row 0 and opens the back-fill or remove dialog. The surface declares its own
  // three widths (360 / 768 / 1280 px), so `audit.mjs` probes 4 themes x 2
  // languages x 3 widths, like the merge surface.
  backfill: {
    open: [{ tag: "button", key: "tab.devices" }],
    widths: [
      [360, 740],
      [768, 900],
      [1280, 900],
    ],
    scenarios: [
      {
        // No job, no preview, no record: only the detail's Back-fill history… button.
        name: "no-backfill",
        answers: backfillAnswers({}),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: { "BKF.open": "bkf.open" },
      },
      {
        // A job runs: the card shows Day i of N, its progress bar and Cancel;
        // Back-fill history… opens the same running job in the dialog.
        name: "running",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({ running: true }),
          state: bkfStateOf({ job: bkfJobOf() }),
          preview: { ok: true, job: bkfJobOf() },
        }),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "bkf.open" },
        ],
        cells: {
          "BKF.run.heading": "bkf.card.heading_job",
          "BKF.run.progress": { key: "bkf.progress.day", params: { i: 12, n: 91 } },
          "BKF.run.cancel": "bkf.job.cancel",
          "BKF.run.body": "bkf.dlg.running_body",
          "BKF.run.close": "bkf.dlg.close",
        },
      },
      {
        // A validated device's ready preview: the card and the dialog summary, no
        // estimate notice and no acknowledgement.
        name: "ready-validated",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({}),
          state: bkfStateOf({ preview: bkfPreviewOf() }),
        }),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "bkf.open" },
        ],
        cells: {
          "BKF.ready.heading": "bkf.card.heading",
          "BKF.ready.review": "bkf.card.review",
          "BKF.ready.total": "bkf.dlg.total",
          "BKF.ready.days": "bkf.dlg.days",
          "BKF.ready.skipped": "bkf.dlg.skipped",
          "BKF.ready.range": "bkf.dlg.range",
          "BKF.ready.coverage": { key: "bkf.dlg.coverage", params: { pct: "90" } },
          "BKF.ready.validation": "bkf.dlg.validation",
          "BKF.ready.replace": "bkf.dlg.replace",
          "BKF.ready.dismissals": "bkf.dlg.dismissals",
          "BKF.ready.write": "bkf.dlg.write",
          "BKF.ready.close": "bkf.dlg.close",
          "BKF.ready.show": { key: "bkf.dlg.days_show", params: { n: 3 } },
        },
      },
      {
        // An unvalidated device: the estimate notice, the acknowledgement, the plug
        // warning with the parent line (the plug name is the XSS fixture), a gap day
        // and a no-data day, with the per-day table expanded.
        name: "ready-unvalidated",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({}),
          state: bkfStateOf({
            preview: bkfPreviewOf({
              unvalidated: true,
              plug_warning: { plugs: [XSS_NAME], parent: true },
            }),
          }),
        }),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "bkf.open" },
          { tag: "pg-button", key: "bkf.dlg.days_show", params: { n: 3 } },
        ],
        cells: {
          "BKF.unval.estimate": "bkf.dlg.estimate",
          "BKF.unval.ack": "bkf.dlg.ack",
          "BKF.unval.plug": { key: "bkf.dlg.plug", params: { plugs: XSS_NAME } },
          "BKF.unval.parent": "bkf.dlg.plug_parent",
          "BKF.unval.hide": "bkf.dlg.days_hide",
          "BKF.unval.col_date": "bkf.dlg.col_date",
          "BKF.unval.col_kwh": "bkf.dlg.col_kwh",
          "BKF.unval.col_coverage": "bkf.dlg.col_coverage",
          "BKF.unval.col_gaps": "bkf.dlg.col_gaps",
          "BKF.unval.gap": { key: "bkf.dlg.gap_hours", params: { n: 4 } },
          "BKF.unval.nogaps": "bkf.dlg.no_gaps",
          "BKF.unval.nodata": "bkf.dlg.no_data",
        },
      },
      {
        // row_count 0: the empty sentence, with Write disabled.
        name: "empty",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({}),
          state: bkfStateOf({
            preview: bkfPreviewOf({ row_count: 0, days_covered: 0, days: [] }),
          }),
        }),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "bkf.open" },
        ],
        cells: {
          "BKF.empty.sentence": "bkf.dlg.empty",
          "BKF.empty.write": "bkf.dlg.write",
        },
      },
      {
        // A written record: the card's range, written date and energy, Run again…
        // and Remove back-filled history….
        name: "written",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({ record: bkfRecordOf() }),
          state: bkfStateOf({ record: bkfRecordOf() }),
        }),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: {
          "BKF.written.heading": "bkf.card.heading",
          "BKF.written.range": "bkf.card.range",
          "BKF.written.written": "bkf.card.written",
          "BKF.written.total": "bkf.card.total",
          "BKF.written.rerun": "bkf.card.rerun",
          "BKF.written.remove": "bkf.card.remove",
        },
      },
      {
        // A stale record: the Stale chip and its note.
        name: "stale",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({ record: bkfRecordOf({ stale: true }) }),
          state: bkfStateOf({ record: bkfRecordOf({ stale: true }) }),
        }),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: {
          "BKF.stale.chip": "bkf.chip.stale",
          "BKF.stale.note": "bkf.card.stale_note",
        },
      },
      {
        // An interrupted write: the Not verified chip and its note.
        name: "writing",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({ record: bkfRecordOf({ status: "writing" }) }),
          state: bkfStateOf({ record: bkfRecordOf({ status: "writing" }) }),
        }),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: {
          "BKF.writing.chip": "bkf.chip.unverified",
          "BKF.writing.note": "bkf.card.unverified_note",
        },
      },
      {
        // A record whose energy sensor vanished: the note, and both actions disabled.
        name: "entity-missing",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({ record: bkfRecordOf({ entity_missing: true }) }),
          state: bkfStateOf({ record: bkfRecordOf({ entity_missing: true }) }),
        }),
        steps: [{ tag: "pg-device-row", index: 0 }],
        cells: {
          "BKF.missing.note": "bkf.card.entity_missing",
        },
      },
      {
        // Remove back-filled history… opens the remove confirmation.
        name: "remove-dialog",
        answers: backfillAnswers({
          deviceDetail: backfillDetail({ record: bkfRecordOf() }),
          state: bkfStateOf({ record: bkfRecordOf() }),
        }),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "bkf.card.remove" },
        ],
        cells: {
          "BKF.rm.title": { key: "bkf.rm.title", params: { name: "Kettle" } },
          "BKF.rm.cancel": "bkf.rm.cancel",
          "BKF.rm.cta": "bkf.rm.cta",
        },
      },
      {
        // A refused preview start (busy): a banner above the detail, no dialog opens.
        name: "refused-busy",
        answers: backfillAnswers({
          state: bkfStateOf({}),
          preview: () => {
            throw { code: "busy", message: "busy" };
          },
        }),
        steps: [
          { tag: "pg-device-row", index: 0 },
          { tag: "pg-button", key: "bkf.open" },
        ],
        cells: { "BKF.refused.busy": "bkf.refused.busy" },
      },
    ],
  },
  // --- Plan 16-11: the Share surface (UI-SPEC S32-S41, matrix items 58-75) ----
  // `open` switches to the Share tab; every scenario then drives the wired panel
  // exactly as 16-10 left it. The surface declares five widths: the 320 px floor
  // (UI-SPEC items 59, 60, 69), the 360 px phone reference, a 640 px layout that
  // stands for a 1280 px window at 200 % browser zoom (Chromium lays the page out
  // at the window's CSS width over the zoom factor, so the viewport is the
  // measurable equivalent), 768 and 1280 px. `audit.mjs` therefore probes 4
  // themes x 2 languages x 5 widths = 40 page loads.
  share: {
    open: [{ tag: "button", key: "tab.share" }],
    widths: [
      [320, 640],
      [360, 740],
      [640, 450],
      [768, 900],
      [1280, 900],
    ],
    scenarios: shareScenarios(),
  },
  // --- Plan 20-10: the Training surface (UI-SPEC S52-S59, matrix items 93-115) --
  // `open` switches to the Training tab. The surface declares five widths: the
  // 320 px floor, the 360 px phone reference, the 640x450 cell (a 1280x900 window
  // at 200 % zoom, also the D-38 band probe), 768 and 1280 px. `audit.mjs`
  // therefore probes 4 themes x 2 languages x 5 widths = 40 page loads.
  training: {
    open: [{ tag: "button", key: "tab.training" }],
    widths: [
      [320, 640],
      [360, 740],
      [640, 450],
      [768, 900],
      [1280, 900],
    ],
    scenarios: trainingScenarios(),
  },
  // --- Plan 21-05: the Resembles surface (UI-SPEC S60-S63, matrix 116-126) -----
  // `open` selects the first Review candidate (the Review tab is the default, as
  // on the traces surface); the detail then shows the S61 block. Five widths: the
  // 320 px floor, the 360 px phone reference, the 640x450 cell (a 1280x900 window
  // at 200 % zoom, OQ15), 768 and 1280 px. `audit.mjs` therefore probes
  // 4 themes x 2 languages x 5 widths = 40 page loads.
  resembles: {
    open: [{ tag: "pg-candidate-row", index: 0 }],
    widths: [
      [320, 640],
      [360, 740],
      [640, 450],
      [768, 900],
      [1280, 900],
    ],
    scenarios: resemblesScenarios(),
  },
  // --- Plan 11-04: the Compare surface (UI-SPEC S4, S5) -----------------------
  // The `open` steps select the first candidate and press Compare with…, so the
  // picker is open. The S4 scenarios stop in the dialog; the S5 scenarios pick a
  // row and press Show comparison. The radio is targeted by its aria-label (the
  // row name), which clickSpec matches.
  compare: {
    open: [
      { tag: "pg-candidate-row", index: 0 },
      { tag: "pg-button", key: "action.compare" },
    ],
    scenarios: [
      {
        name: "s4-loading",
        answers: compareAnswers(),
        steps: [],
        cells: { "S4.loading": "compare.body" },
      },
      {
        name: "s4-empty",
        answers: compareAnswers({ candidates: [ROW], devices: [] }),
        steps: [],
        cells: { "S4.empty": "compare.empty" },
      },
      {
        name: "s4-error",
        answers: compareAnswers({ devicesFail: true }),
        steps: [],
        cells: { "S4.error": "group.candidates" },
      },
      {
        name: "s4-partial",
        answers: compareAnswers({ devicesFail: true }),
        steps: [],
        cells: { "S4.partial": "group.candidates" },
      },
      {
        name: "s4-overflow",
        answers: compareAnswers({
          candidates: [ROW, ...manyCandidates(11)],
        }),
        steps: [],
        cells: { "S4.overflow": "compare.body" },
      },
      {
        name: "s4-zero-one-many",
        answers: compareAnswers({
          candidates: [ROW, makeCandidate("sig-oven", "Oven", "switched")],
        }),
        steps: [],
        cells: { "S4.zero-one-many": "group.candidates" },
      },
      {
        name: "s4-long-text",
        answers: compareAnswers({
          candidates: [
            ROW,
            makeCandidate("sig-long", XSS_NAME + " " + "\u00e4".repeat(64), "switched"),
          ],
        }),
        steps: [],
        cells: { "S4.long-text": "group.candidates" },
      },
      {
        name: "s4-populated",
        answers: compareAnswers(),
        steps: [],
        cells: {
          "S4.populated": "group.devices",
        },
      },
      {
        name: "s5-loading",
        answers: compareAnswers({ compare: HELD }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.loading": "common.loading" },
      },
      {
        name: "s5-error",
        answers: compareAnswers({ compareThrow: true }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.error": "compare.error" },
      },
      {
        name: "s5-partial",
        answers: compareAnswers({
          compare: compareAnswer(
            side("candidate", "sig-kettle", "Kettle"),
            side("candidate", "sig-oven", "Oven", {
              state: "pending",
              n_runs: null,
              step_w: null,
              dur_s: null,
              wh_per_run: null,
              wh_per_day: null,
              runs_per_day: null,
              gap_s: null,
              trace: null,
            }),
          ),
        }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.partial": "common.na" },
      },
      {
        name: "s5-zero-one-many",
        answers: compareAnswers({
          compare: compareAnswer(
            side("candidate", "sig-kettle", "Kettle", {
              n_runs: 1,
              trace: { ...cmpTrace(), n: 1, p10: null, p90: null },
            }),
            side("candidate", "sig-oven", "Oven", {
              n_runs: 1,
              trace: { ...cmpTrace(), n: 1, p10: null, p90: null },
            }),
          ),
        }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.zero-one-many": "compare.no_band" },
      },
      {
        name: "s5-long-text",
        answers: compareAnswers({
          compare: compareAnswer(
            side("candidate", "sig-kettle", XSS_NAME + " " + "\u00e4".repeat(64)),
            side("candidate", "sig-oven", "Oven"),
          ),
        }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.long-text": "compare.diff_heading" },
      },
      {
        name: "s5-overflow",
        answers: compareAnswers({
          compare: compareAnswer(
            side("candidate", "sig-kettle", "Kettle"),
            side("device", "dev-1", "Oven"),
            false,
          ),
        }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.overflow": "compare.diff_heading" },
      },
      {
        name: "s5-aged-out",
        answers: compareAnswers({
          compare: compareAnswer(
            side("candidate", "sig-kettle", "Kettle", {
              n_runs: 12,
              trace: null,
            }),
            side("candidate", "sig-oven", "Oven", { trace: null }),
          ),
        }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.aged-out": "compare.diff_heading" },
      },
      {
        name: "s5-empty",
        answers: compareAnswers({
          compare: compareAnswer(
            side("candidate", "sig-kettle", "Kettle", { state: "none", trace: null }),
            side("candidate", "sig-oven", "Oven", { state: "none", trace: null }),
          ),
        }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: { "S5.empty": "compare.diff_heading" },
      },
      {
        name: "s5-stale",
        answers: compareAnswers({ compareFirstThenHold: true }),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
          { tag: "pg-button", key: "nav.refresh_tab" },
        ],
        cells: { "S5.stale": "compare.diff_heading" },
      },
      {
        name: "s5-populated",
        answers: compareAnswers(),
        steps: [
          { tag: "input", text: "Oven" },
          { tag: "pg-button", key: "compare.cta" },
        ],
        cells: {
          "S5.populated": "compare.band_note",
        },
      },
    ],
  },
  // --- Plan 11-05: the Capture tab surface (UI-SPEC S6, S7, S8 live) ----------
  // The `open` step switches to the Capture tab. The panel reads
  // capture/state (and the latest capture's trace) on that load.
  capture: {
    open: [{ tag: "button", key: "tab.capture" }],
    scenarios: [
      {
        name: "s6-populated",
        answers: captureAnswers({ state: capState({ targets: capTargets() }) }),
        cells: {
          "S6.populated": "cap.target.hint",
          "S6.zero-one-many": "group.candidates",
          "S6.overflow": "cap.target.field",
        },
      },
      {
        name: "s6-empty",
        answers: captureAnswers({
          state: capState({ targets: { candidates: [], devices: [] } }),
        }),
        cells: { "S6.empty": "cap.target.new" },
      },
      {
        name: "s6-loading",
        answers: () => ({
          ...captureAnswers()(),
          "powerguesser/capture/state": () => HELD,
        }),
        cells: { "S6.loading": "common.loading" },
      },
      {
        name: "s6-error",
        answers: () => ({
          ...captureAnswers()(),
          "powerguesser/capture/state": () => {
            throw { code: "unknown", message: "boom" };
          },
        }),
        cells: { "S6.error": "error.retry" },
      },
      {
        name: "s6-partial",
        answers: captureAnswers({
          state: capState({
            targets: { candidates: [{ id: "sig-kettle", name: "Kettle" }], devices: [] },
          }),
        }),
        cells: { "S6.partial": "cap.target.hint" },
      },
      {
        name: "s6-long-text",
        answers: captureAnswers({
          state: capState({
            targets: {
              candidates: [{ id: "sig-long", name: XSS_NAME + " " + "\u00e4".repeat(64) }],
              devices: [],
            },
          }),
        }),
        cells: { "S6.long-text": "cap.target.heading" },
      },
      {
        name: "s7-empty",
        answers: captureAnswers({ state: capState({ open: null }) }),
        cells: { "S7.empty": "cap.live.idle" },
      },
      {
        name: "s7-populated",
        answers: captureAnswers({ state: capState({ open: capOpen() }) }),
        cells: { "S7.populated": "cap.live.state.recording" },
      },
      {
        name: "s7-loading",
        answers: captureAnswers({
          state: capState({ open: capOpen({ state: "resolving" }) }),
        }),
        cells: { "S7.loading": "cap.live.settling" },
      },
      {
        name: "s7-zero-one-many",
        answers: captureAnswers({
          state: capState({ open: capOpen({ state: "recording" }) }),
        }),
        cells: { "S7.zero-one-many": "cap.live.state.recording" },
      },
      {
        name: "s7-error",
        answers: captureAnswers({
          state: capState({
            latest: capView({
              state: "failed",
              reason_code: "no_off_edge",
              verdict: "none",
              rise_ms: null,
              fall_ms: null,
            }),
          }),
        }),
        cells: { "S7.error": "cap.live.failed.no_off_edge" },
      },
      {
        name: "s8-empty",
        answers: captureAnswers({ state: capState({ latest: null }) }),
        cells: { "S8.empty": "cap.live.none" },
      },
      {
        name: "s8-populated",
        answers: captureAnswers({
          state: capState({ latest: capView() }),
          trace: { ok: true, state: "ok", trace: trace(BASE_MS) },
        }),
        cells: {
          "S8.populated": "result.verdict.clean",
          "S8.overflow": "result.heading_settled",
        },
      },
      {
        name: "s8-partial",
        answers: captureAnswers({
          state: capState({
            latest: capView({ step_w: null, energy_wh: null, similar: [] }),
          }),
          trace: { ok: true, state: "ok", trace: trace(BASE_MS) },
        }),
        cells: { "S8.partial": "common.na" },
      },
      {
        name: "s8-aged-out",
        answers: captureAnswers({
          state: capState({ latest: capView() }),
          trace: { ok: true, state: "aged", trace: null },
        }),
        cells: { "S8.aged-out": "traces.aged_tile" },
      },
      {
        name: "s8-zero-one-many",
        answers: captureAnswers({
          state: capState({ latest: capView({ similar: [], earlier: null }) }),
          trace: { ok: true, state: "ok", trace: trace(BASE_MS) },
        }),
        cells: { "S8.zero-one-many": "result.similar_none" },
      },
      {
        name: "s8-long-text",
        answers: captureAnswers({
          state: capState({
            latest: capView({
              target: { kind: "candidate", id: "sig-long", name: XSS_NAME + " " + "\u00e4".repeat(64) },
              similar: [
                { kind: "candidate", name: XSS_NAME + " " + "\u00e4".repeat(64), step_w: 2000, dur_s: 600 },
              ],
              near_twin: true,
              twin: { kind: "device", name: XSS_NAME },
            }),
          }),
          trace: { ok: true, state: "ok", trace: trace(BASE_MS) },
        }),
        cells: { "S8.long-text": "result.heading_settled" },
      },
      {
        name: "s8-failed",
        answers: captureAnswers({
          state: capState({
            latest: capView({
              state: "failed",
              reason_code: "no_edge_pair",
              verdict: "none",
              rise_ms: null,
              fall_ms: null,
            }),
          }),
        }),
        cells: { "S8.failed": "cap.live.failed.no_edge_pair" },
      },
      {
        name: "s11-empty",
        answers: captureAnswers({ state: capState({ latest: capView() }) }),
        steps: [{ tag: "pg-button", key: "result.reassign" }],
        cells: { "S11.empty": "cap.target.new" },
      },
      {
        name: "s11-loading",
        answers: captureAnswers({
          state: capState({ latest: capView() }),
          delete: () => HELD,
        }),
        steps: [
          { tag: "pg-button", key: "result.delete" },
          { tag: "pg-button", key: "capdel.cta", index: 1 },
        ],
        cells: { "S11.loading": "capdel.pending" },
      },
      {
        name: "s11-error",
        answers: captureAnswers({
          state: capState({ latest: capView() }),
          delete: () => {
            throw { code: "invalid_request", message: "boom" };
          },
        }),
        steps: [
          { tag: "pg-button", key: "result.delete" },
          { tag: "pg-button", key: "capdel.cta", index: 1 },
        ],
        cells: { "S11.error": "capdel.body" },
      },
      {
        name: "s11-aged-out",
        answers: captureAnswers({
          state: capState({ latest: capView() }),
          delete: { ok: false, refused: { code: "not_found", details: {} } },
        }),
        steps: [
          { tag: "pg-button", key: "result.delete" },
          { tag: "pg-button", key: "capdel.cta", index: 1 },
        ],
        cells: { "S11.aged-out": "result.heading_settled" },
      },
      // --- Plan 11-06: the residual chart (S9) ---------------------------------
      {
        name: "s9-loading",
        answers: captureAnswers({ residual: () => HELD }),
        cells: { "S9.loading": "common.loading" },
      },
      {
        name: "s9-empty",
        answers: captureAnswers({
          residual: residualAnswer({
            trace: {
              start_ms: BASE_MS - 6 * HOUR,
              step_ms: 30_000,
              k: 1,
              w: Array<number | null>(12).fill(null),
              gaps: 0,
              min_w: null,
              max_w: null,
            },
          }),
        }),
        cells: { "S9.empty": "chart.empty" },
      },
      {
        name: "s9-error",
        answers: captureAnswers({
          residual: () => {
            throw { code: "unknown", message: "boom" };
          },
        }),
        cells: { "S9.error": "chart.error" },
      },
      {
        name: "s9-partial",
        answers: captureAnswers({
          residual: residualAnswer({
            trace: {
              start_ms: BASE_MS - 6 * HOUR,
              step_ms: 30_000,
              k: 1,
              w: [0, 120, 480, null, null, 2400, 1200, 0],
              gaps: 1,
              min_w: 0,
              max_w: 2400,
            },
          }),
        }),
        cells: { "S9.partial": "chart.gap_legend" },
      },
      {
        name: "s9-stale",
        answers: captureAnswers({
          residual: residualAnswer({ newest_ms: BASE_MS - 20 * 60_000 }),
        }),
        cells: { "S9.stale": "win.intro" },
      },
      {
        name: "s9-aged-out",
        answers: captureAnswers({
          residual: residualAnswer({ buffer_start_ms: BASE_MS - 6 * HOUR }),
        }),
        cells: { "S9.aged-out": "win.heading" },
      },
      {
        name: "s9-long-text",
        answers: captureAnswers(),
        steps: [{ tag: "button", text: "7 d" }],
        cells: { "S9.long-text": "win.zoom_hint" },
      },
      {
        name: "s9-populated",
        answers: captureAnswers(),
        cells: { "S9.populated": "chart.residual_name" },
      },
      // Range coverage for the selection check (1 h and 24 h draw / do not draw).
      {
        name: "s9-1h",
        answers: captureAnswers(),
        steps: [{ tag: "button", text: "1 h" }],
        cells: { "S9.populated": "chart.residual_name" },
      },
      {
        name: "s9-24h",
        answers: captureAnswers(),
        steps: [{ tag: "button", text: "24 h" }],
        cells: { "S9.populated": "chart.residual_name" },
      },
      // --- Plan 11-06: the window selection (S10) ------------------------------
      {
        name: "s10-empty",
        answers: captureAnswers(),
        cells: { "S10.empty": "win.status_none" },
      },
      {
        name: "s10-draft-right-edge",
        answers: captureAnswers(),
        before: () => {
          session.draft = {
            start: { ms: BASE_MS - 20 * 60_000, typed: null },
            end: { ms: BASE_MS, typed: null },
          };
        },
        cells: { "S9.populated": "chart.residual_name" },
      },
      {
        name: "s10-draft-dst",
        answers: captureAnswers(),
        before: () => {
          session.draft = {
            start: { ms: BASE_MS - 40 * 60_000, typed: null },
            end: { ms: BASE_MS - 5 * 60_000, typed: "2026-10-25T02:30:00" },
          };
        },
        cells: { "S9.populated": "chart.residual_name" },
      },
      {
        name: "s10-loading",
        answers: captureAnswers({
          residual: (msg: { range_s?: number }) =>
            msg.range_s === 3600 ? HELD : residualAnswer(),
        }),
        before: () => {
          session.draft = {
            start: { ms: BASE_MS - 30 * 60_000, typed: null },
            end: { ms: BASE_MS - 10 * 60_000, typed: null },
          };
        },
        steps: [{ tag: "button", text: "1 h" }],
        cells: { "S10.loading": "win.start" },
      },
      // --- Plan 11-07: the S8 preview card and Create flow (D-01, D-02) -------
      {
        name: "s8-preview",
        answers: captureAnswers(),
        before: () => seedPreview(),
        cells: { "S8.preview": "result.nothing_saved", "S8.preview-trace": "result.on" },
      },
      {
        name: "s8-preview-loading",
        answers: captureAnswers({ preview: () => HELD }),
        before: () => {
          seedPreview();
          session.capture.preview = null;
          session.capture.previewKey = null;
          session.capture.previewLoading = true;
        },
        cells: {
          "S8.loading": "result.heading_preview",
          "S10.preview-pending": "win.preview_pending",
        },
      },
      {
        name: "s8-preview-error",
        answers: captureAnswers(),
        before: () => {
          seedPreview();
          session.capture.createError = "x";
        },
        cells: { "S8.error": "result.create", "S10.error": "win.preview" },
      },
      {
        name: "s8-stale",
        answers: captureAnswers(),
        before: () => seedPreview({}, true),
        cells: { "S8.stale": "result.stale_chip", "S10.stale": "win.start" },
      },
      {
        name: "s8-resnap",
        answers: captureAnswers(),
        before: () => {
          seedPreview();
          session.capture.resnap = true;
        },
        cells: { "S8.resnap": "result.resnap_chip" },
      },
      // --- Plan 11-08: the remaining State Matrix cells -----------------------
      {
        // S6 aged-out: the chosen target is gone from the server's list, so the
        // card reverts to the placeholder with cap.err.target (D-03, S6). The
        // mount read is held so the reconcile that matters runs on the Capture
        // tab's own read (the mount read would clear the target first and the
        // next read would reset the flag before the probe).
        name: "s6-target-gone",
        answers: () => {
          let calls = 0;
          return {
            ...captureAnswers()(),
            "powerguesser/capture/state": () => {
              calls += 1;
              if (calls === 1) {
                return HELD;
              }
              return capState({ targets: capTargets() });
            },
          };
        },
        before: () => {
          session.capture.target = { kind: "candidate", id: "sig-gone", name: "Gone" };
        },
        cells: { "S6.aged-out": "cap.err.target" },
      },
      {
        // S7 stale: the live card re-reads the server's open capture (one the
        // panel did not start) and shows the recording state (S7).
        name: "s7-stale",
        answers: captureAnswers({ state: capState({ open: capOpen() }) }),
        cells: { "S7.stale": "cap.live.state.recording" },
      },
      {
        // S10 aged-out: the server refuses the preview with outside_buffer, so
        // the window selection shows cap.err.outside_buffer (S10, D-07).
        name: "s10-outside-buffer",
        answers: captureAnswers({
          preview: { ok: false, refused: { code: "outside_buffer", details: {} } },
        }),
        before: () => seedPreview(),
        steps: [{ tag: "button", key: "win.preview" }],
        cells: { "S10.aged-out": "cap.err.outside_buffer" },
      },
      {
        // S10 partial: a target is chosen but there is no valid draft yet, so
        // Preview stays disabled with its reason (S10).
        name: "s10-preview-disabled",
        answers: captureAnswers(),
        before: () => {
          session.capture.target = { kind: "candidate", id: "sig-kettle", name: "Kettle" };
          session.draft = null;
        },
        cells: { "S10.partial": "win.status_none" },
      },
    ],
  },
};

// --- Plan 11-04: Compare surface fixture builders ---------------------------

/** A fresh compare median trace (with p10/p90) - a function so the surfaces
 *  object, built above this block, can use it before this line runs. */
function cmpTrace(): CompareTrace {
  return {
    step_ms: 30_000,
    k: 1,
    n: 12,
    median: [0, 500, 1800, 2000, 1900, 100, 0],
    p10: [0, 400, 1500, 1700, 1600, 50, 0],
    p90: [0, 600, 2100, 2300, 2200, 150, 0],
  };
}

function makeCandidate(sig: string, name: string, kind = "switched"): CandidateRow {
  return { ...ROW, signature_id: sig, name, kind };
}

function manyCandidates(count: number): CandidateRow[] {
  return Array.from({ length: count }, (_, i) =>
    makeCandidate(`sig-extra-${i}`, `Device ${i}`, i % 2 ? "program" : "switched"),
  );
}

function side(
  kind: "candidate" | "device",
  id: string,
  name: string,
  overrides: Partial<CompareSide> = {},
): CompareSide {
  return {
    kind,
    id,
    name,
    type: "switched",
    state: "ready",
    n_runs: 12,
    step_w: 2000,
    dur_s: 120,
    wh_per_run: 60,
    wh_per_day: 30,
    runs_per_day: 2,
    gap_s: 86_400,
    tod: { from_min: 390, to_min: 410 },
    weekdays: [4],
    trace: cmpTrace(),
    ...overrides,
  };
}

function compareAnswer(
  a: CompareSide,
  b: CompareSide,
  stepComparable = true,
): CompareAnswer {
  const keys = [
    "step_w",
    "dur_s",
    "wh_per_run",
    "wh_per_day",
    "runs_per_day",
    "gap_s",
  ] as const;
  const diff: Record<string, number | null> = {};
  for (const key of keys) {
    const av = a[key];
    const bv = b[key];
    diff[key] =
      (key === "step_w" && !stepComparable) || av === null || bv === null
        ? null
        : (bv as number) - (av as number);
  }
  return {
    a,
    b,
    diff: diff as unknown as CompareAnswer["diff"],
    step_comparable: stepComparable,
  };
}

interface CompareFixtureOpts {
  candidates?: CandidateRow[];
  devices?: DeviceRow[];
  devicesFail?: boolean;
  compare?: unknown;
  compareThrow?: boolean;
  compareFirstThenHold?: boolean;
}

/** The standard answers for the Compare surface. */
function compareAnswers(opts: CompareFixtureOpts = {}): () => Record<string, unknown> {
  const candidates = opts.candidates ?? [
    makeCandidate("sig-kettle", "Kettle"),
    makeCandidate("sig-oven", "Oven"),
  ];
  const devices = opts.devices ?? [devRow({ uuid: "dev-1", name: "Oven" })];
  return () => {
    let compareCalls = 0;
    const answer =
      opts.compare ??
      (opts.compareFirstThenHold
        ? compareAnswer(side("candidate", "sig-kettle", "Kettle"), side("candidate", "sig-oven", "Oven"))
        : compareAnswer(
            side("candidate", "sig-kettle", "Kettle"),
            side("candidate", "sig-oven", "Oven"),
          ));
    const compare: unknown = opts.compareThrow
      ? () => {
          throw { code: "unknown", message: "boom" };
        }
      : opts.compare === HELD
        ? () => HELD
        : opts.compareFirstThenHold
          ? () => {
              compareCalls += 1;
              return compareCalls > 1 ? HELD : answer;
            }
          : answer;
    return {
      "powerguesser/info": { api_version: 1, bundle_hash: null },
      "powerguesser/review/list": {
        candidates,
        total: candidates.length,
        truncated: false,
        orphan_count: 0,
      },
      "powerguesser/review/candidate": candidate(starts(3), "ready"),
      "powerguesser/devices/list": opts.devicesFail
        ? () => {
            throw { code: "unknown", message: "boom" };
          }
        : { devices, total: devices.length },
      "powerguesser/devices/detail": devDetail(devices[0] ?? devRow()),
      "powerguesser/devices/report": reportOf("passed"),
      "powerguesser/traces": () => ({ state: "ready", traces: [] }),
      "powerguesser/compare": compare,
    };
  };
}

// --- Plan 11-03: Devices-tab fixture builders -------------------------------

function devRow(overrides: Partial<DeviceRow> = {}): DeviceRow {
  return {
    uuid: "dev-1",
    name: "Kettle",
    kind: "switched",
    unvalidated: false,
    via: "class_holdout",
    error_pct: 11.0,
    split_pct: null,
    drift: false,
    update_available: false,
    merge_pending: false,
    ...overrides,
  };
}

function devValidation(
  overrides: Partial<DeviceValidation> = {},
): DeviceValidation {
  return {
    class: "switched_1.5_3kw_1_level",
    peers: 3,
    session_from_ms: null,
    session_to_ms: null,
    nde: 0.25,
    mae_w: 180.0,
    baseline_nde: 0.4,
    n_events: 30,
    holdout_start_ms: Date.UTC(2026, 10, 10),
    holdout_end_ms: Date.UTC(2026, 10, 17),
    train_cutoff_ms: Date.UTC(2026, 10, 10),
    excluded_n: 0,
    ...overrides,
  };
}

function devDrift(overrides: Partial<DeviceDrift> = {}): DeviceDrift {
  return {
    detected: false,
    reason: null,
    since_ms: null,
    evidence: "insufficient",
    ...overrides,
  };
}

/** A ready device-evidence block with three occurrences (for the traces load). */
function devEvidence() {
  const occ = starts(3);
  return {
    state: "ready" as const,
    data: {
      n_runs: occ.length,
      n_total: occ.length,
      occurrences: occ.map((start_ms) => ({
        start_ms,
        dur_s: 180,
        step_w: 2000,
        energy_wh: 60,
      })),
      rhythm: null,
      rhythm_min_runs: 5,
      heat: null,
    },
  };
}

function devDetail(
  row: DeviceRow,
  overrides: Partial<DeviceDetail> = {},
): DeviceDetail {
  return {
    device: row,
    validation: devValidation(),
    drift: devDrift(),
    evidence: devEvidence(),
    proposal: null,
    active_v: null,
    pending_merge: null,
    merge_undo: null,
    merge_candidates: [],
    ...overrides,
  };
}

/** A pending device proposal (PROP-01, S15). */
function proposalOf(overrides: Partial<DeviceProposal> = {}): DeviceProposal {
  return {
    source: "learning",
    proposed_at: "prop-1",
    proposed_at_ms: Date.UTC(2026, 11, 5, 9, 0),
    trained_at_ms: Date.UTC(2026, 11, 4, 9, 0),
    active_S: 0.5,
    proposed_S: 0.53,
    basis: "learning_split_val",
    capture_ids_n: 0,
    added_first_ms: null,
    added_last_ms: null,
    n_already_counted: null,
    kept_x: null,
    kept_y: null,
    fit_cutoff_ms: null,
    holdout_days: null,
    plug_link_at_risk: null,
    multimodal: null,
    merged_names: null,
    n_added_runs: null,
    ...overrides,
  };
}

/** A device detail carrying a pending proposal (S15); the row defaults to one
 *  that signals the update so the S16 chip and the card appear together. */
function proposalDetail(
  overrides: Partial<DeviceProposal> = {},
  row: DeviceRow = devRow({ update_available: true }),
): DeviceDetail {
  return devDetail(row, { proposal: proposalOf(overrides) });
}

/** The standard answers for the Devices surface. */
function devicesAnswers(
  rows: DeviceRow[],
  detail?: unknown,
  traces?: unknown,
  report?: unknown,
): () => Record<string, unknown> {
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
    },
    "powerguesser/review/candidate": candidate(starts(3), "ready"),
    "powerguesser/devices/list": { devices: rows, total: rows.length },
    "powerguesser/devices/detail": detail ?? devDetail(rows[0] ?? devRow()),
    "powerguesser/devices/report": report ?? reportOf("passed"),
    "powerguesser/traces": traces ?? (() => ({ state: "ready", traces: [] })),
  });
}

/** A report view in the given state (UI-SPEC S14). */
function reportOf(
  state: ReportView["state"],
  overrides: Partial<ReportView> = {},
): ReportView {
  if (state === "none") {
    return {
      state: "none",
      generated_ms: null,
      reason: null,
      thresholds: null,
      measured: null,
      passed: null,
      classes: [],
      classes_passed: null,
      sessions: [],
      sessions_passed: null,
      holdout: null,
      train_cutoff_ms: null,
      excluded_total: 0,
      ...overrides,
    };
  }
  return {
    state,
    generated_ms: Date.UTC(2026, 10, 29, 12, 0),
    reason: null,
    thresholds: {
      min_usable_days: 28,
      min_covered_holdout_days: 5,
      min_events_figure: 5,
      min_events_pass: 8,
      max_device_error_pct: 20.0,
      class_min_passing: 2,
      class_max_median_pct: 25.0,
      class_max_peer_pct: 35.0,
    },
    measured: null,
    passed: null,
    classes: [],
    classes_passed: null,
    sessions: [],
    sessions_passed: null,
    holdout: { start_ms: Date.UTC(2026, 10, 10), end_ms: Date.UTC(2026, 10, 17) },
    train_cutoff_ms: Date.UTC(2026, 10, 10),
    excluded_total: 0,
    ...overrides,
  };
}

// --- Plan 14-08: the merge-surface fixture builders --------------------------

/** A merge proposal (S28): source "merge" with the preview fields populated. */
function mergeProposalOf(overrides: Partial<DeviceProposal> = {}): DeviceProposal {
  return proposalOf({
    source: "merge",
    basis: "merge_holdout",
    merged_names: ["Kettle", "Toaster"],
    n_added_runs: 12,
    added_first_ms: Date.UTC(2026, 11, 1, 8, 0),
    added_last_ms: Date.UTC(2026, 11, 3, 20, 0),
    n_already_counted: 3,
    kept_x: 20,
    kept_y: 21,
    fit_cutoff_ms: Date.UTC(2026, 11, 4),
    holdout_days: 7,
    plug_link_at_risk: false,
    multimodal: false,
    ...overrides,
  });
}

/** A device detail carrying a merge proposal (S28). */
function mergeProposalDetail(
  overrides: Partial<DeviceProposal> = {},
  row: DeviceRow = devRow({ update_available: true }),
): DeviceDetail {
  return devDetail(row, { proposal: mergeProposalOf(overrides) });
}

/** The S29 merge_undo block (D-15). */
function mergeUndoOf(overrides: Partial<MergeUndo> = {}): MergeUndo {
  return {
    state: "available",
    merged_names: ["Kettle", "Toaster"],
    accepted_at_ms: Date.UTC(2026, 11, 5, 9, 0),
    expect_v: 4,
    ...overrides,
  };
}

/** A Review candidate carrying an S30 merge outcome (D-02). */
function outcomeCandidate(
  reason: string,
  over: Partial<MergeOutcome> = {},
): unknown {
  const row: CandidateRow = {
    ...ROW,
    merge_outcome: {
      reason,
      at_ms: Date.UTC(2026, 11, 5, 9, 0),
      current_S: 0.5,
      new_S: 0.48,
      target_name: "Oven",
      ...over,
    },
  };
  return { candidate: row, evidence: candidate(starts(3), "ready").evidence };
}

/** The Review list answer whose one candidate carries the same outcome. */
function outcomeList(reason: string, over: Partial<MergeOutcome> = {}): unknown {
  const built = outcomeCandidate(reason, over) as { candidate: CandidateRow };
  return {
    candidates: [built.candidate],
    total: 1,
    truncated: false,
    orphan_count: 0,
    merge_targets: [],
    merge_hidden_n: 0,
  };
}

/** The probe for an outcome code's reason sentence (an unknown code carries it
 *  through `mrg.out.reason.unknown`'s `{code}` placeholder). */
function outcomeReasonProbe(reason: string): CellProbe {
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
  return known.includes(reason)
    ? (`mrg.out.reason.${reason}` as StringKey)
    : { key: "mrg.out.reason.unknown", params: { code: reason } };
}

/** The nine S30 outcome codes (the S30 table, `insufficient_data` included) plus
 *  an unknown code, then a missing-score case. Each opens the first candidate. */
function outcomeScenarios(): Scenario[] {
  const codes = [
    "gate_failed",
    "ab_failed",
    "retention_failed",
    "refit_error",
    "discarded",
    "target_gone",
    "run_dismissed",
    "undone",
    "insufficient_data",
    "unknown_code_xyz",
  ];
  const scenarios: Scenario[] = codes.map((code) => ({
    name: `s30-outcome-${code.replace(/[^a-z0-9]+/gi, "-")}`,
    answers: mergeAnswers({
      deviceRows: [],
      candidate: outcomeCandidate(code),
      list: outcomeList(code),
    }),
    steps: [{ tag: "pg-candidate-row", index: 0 }],
    cells: { [`S30.reason.${code}`]: outcomeReasonProbe(code) },
  }));
  scenarios.push({
    name: "s30-outcome-missing-score",
    answers: mergeAnswers({
      deviceRows: [],
      candidate: outcomeCandidate("retention_failed", { current_S: null, new_S: null }),
      list: outcomeList("retention_failed", { current_S: null, new_S: null }),
    }),
    steps: [{ tag: "pg-candidate-row", index: 0 }],
    cells: { "S30.missing_score": "common.na" },
  });
  return scenarios;
}

/** The standard answers for the merge surface (device + review flows). */
function mergeAnswers(
  opts: {
    deviceRows?: DeviceRow[];
    deviceDetail?: unknown;
    list?: unknown;
    candidate?: unknown;
    traces?: unknown;
    report?: unknown;
    merge?: unknown;
  } = {},
): () => Record<string, unknown> {
  const rows = opts.deviceRows ?? [];
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": opts.list ?? {
      candidates: [ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
      merge_targets: [],
      merge_hidden_n: 0,
    },
    "powerguesser/review/candidate": opts.candidate ?? candidate(starts(3), "ready"),
    "powerguesser/devices/list": { devices: rows, total: rows.length },
    "powerguesser/devices/detail": opts.deviceDetail ?? devDetail(rows[0] ?? devRow()),
    "powerguesser/devices/report": opts.report ?? reportOf("passed"),
    "powerguesser/traces": opts.traces ?? (() => ({ state: "ready", traces: [] })),
    "powerguesser/devices/merge/undo": opts.merge ?? null,
    "powerguesser/devices/merge/start": null,
  });
}

// --- Plan 15-05: the back-fill surface fixture builders ---------------------

/** A running/failed/cancelled back-fill preview job (BKF-01). */
function bkfJobOf(over: Partial<BackfillJob> = {}): BackfillJob {
  return {
    uuid: "dev-1",
    state: "running",
    day: 12,
    days: 91,
    started_at_ms: BASE_MS,
    error: null,
    ...over,
  };
}

/** One day of a preview's per-day table (D-10). A gap day carries no keepable
 *  hour (kwh null) and a skipped-hour count; a normal day keeps a value. */
function bkfDayOf(date: string, over: Partial<BackfillDay> = {}): BackfillDay {
  return {
    date,
    kwh: 1.5,
    coverage_pct: 98,
    skipped_hours: 0,
    gap: false,
    ...over,
  };
}

/** A cached dry-run preview (D-09, D-10). Three days by default: a normal day, a
 *  gap day with no value, and a second normal day, so the per-day table exercises
 *  every cell (a value, "No data", a gap count and "None"). */
function bkfPreviewOf(over: Partial<BackfillPreview> = {}): BackfillPreview {
  return {
    expect: "e".repeat(16),
    range_start_ms: BASE_MS - 3 * 24 * HOUR,
    range_end_ms: BASE_MS,
    total_kwh: 135.5,
    row_count: 3,
    days_covered: 3,
    skipped_hours: 4,
    coverage_min_pct: 90,
    unvalidated: false,
    plug_warning: null,
    replaces_existing: false,
    created_at_ms: BASE_MS,
    days: [
      bkfDayOf("2026-09-01"),
      bkfDayOf("2026-09-02", { kwh: null, gap: true, skipped_hours: 4, coverage_pct: 62 }),
      bkfDayOf("2026-09-03", { kwh: 2.25, coverage_pct: 100 }),
    ],
    ...over,
  };
}

/** A stored back-fill record (D-11, D-19). */
function bkfRecordOf(over: Partial<BackfillRecord> = {}): BackfillRecord {
  return {
    status: "written",
    range_start_ms: BASE_MS - 3 * 24 * HOUR,
    range_end_ms: BASE_MS,
    total_kwh: 135.5,
    row_count: 3,
    written_at: "rec-1",
    written_at_ms: BASE_MS,
    stale: false,
    entity_missing: false,
    ...over,
  };
}

/** The `powerguesser/backfill/state` answer (D-08, D-11). */
function bkfStateOf(over: Partial<BackfillState> = {}): BackfillState {
  return { uuid: "dev-1", job: null, preview: null, record: null, ...over };
}

/** A device detail carrying a back-fill block (D-11). */
function backfillDetail(
  over: { record?: BackfillRecord | null; running?: boolean } = {},
): DeviceDetail {
  return devDetail(devRow(), {
    backfill: { record: over.record ?? null, running: over.running ?? false },
  });
}

/** The standard answers for the back-fill surface (device + review flows and the
 *  back-fill state). `preview` overrides `powerguesser/backfill/preview` (a reply
 *  object, or a function that throws to refuse the start); `state` overrides
 *  `powerguesser/backfill/state`. */
function backfillAnswers(
  opts: {
    deviceRows?: DeviceRow[];
    deviceDetail?: unknown;
    state?: unknown;
    preview?: unknown;
  } = {},
): () => Record<string, unknown> {
  const rows = opts.deviceRows ?? [devRow()];
  const answers: Record<string, unknown> = {
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
    },
    "powerguesser/review/candidate": candidate(starts(3), "ready"),
    "powerguesser/devices/list": { devices: rows, total: rows.length },
    "powerguesser/devices/detail": opts.deviceDetail ?? devDetail(rows[0] ?? devRow()),
    "powerguesser/devices/report": reportOf("passed"),
    "powerguesser/traces": () => ({ state: "ready", traces: [] }),
    "powerguesser/backfill/state": opts.state ?? bkfStateOf({}),
  };
  if (opts.preview !== undefined) {
    answers["powerguesser/backfill/preview"] = opts.preview;
  }
  return () => answers;
}

// --- Plan 16-11: the share surface fixture builders -------------------------
// (SHARE_SHA and SHARE_LIMIT_BYTES sit with the other constants at the top: the
// surface registry below is built at import, before this block is evaluated.)

/** One Categories row (D-12): a device by default. */
function shareRowOf(over: Partial<ShareRow> = {}): ShareRow {
  return {
    kind: "device",
    id: "dev-1",
    name: "Kettle",
    category: "kettle",
    category_source: "llm",
    n_runs: 25,
    expect: "a".repeat(16),
    ...over,
  };
}

/** The standard three rows: a suggested device, a user-set device and a
 *  suggested candidate still `unknown`. */
function shareRows(): ShareRow[] {
  return [
    shareRowOf(),
    shareRowOf({
      id: "dev-2",
      name: "Dishwasher",
      category: "dishwasher",
      category_source: "user",
      n_runs: 12,
      expect: "b".repeat(16),
    }),
    shareRowOf({
      kind: "candidate",
      id: "sig-9",
      name: "Candidate nine",
      category: "unknown",
      n_runs: 7,
      expect: "c".repeat(16),
    }),
  ];
}

/** `count` rows with 64-character names (every other one without a space) and
 *  the categories in CATEGORIES order, the first being `other_resistive`, whose
 *  German label is the longest in the select. */
function shareLongRows(count: number): ShareRow[] {
  const spaced = "Kitchen oven, upper unit, left of the second window facing the garden";
  const unbroken = "Wasserkocherkueche".repeat(4);
  const order = ["other_resistive", ...SHARE_CATEGORIES.filter((c) => c !== "other_resistive")];
  return Array.from({ length: count }, (_, i) =>
    shareRowOf({
      kind: i % 3 === 2 ? "candidate" : "device",
      id: `long-${i}`,
      name: (i % 2 === 0 ? spaced : unbroken).slice(0, 64),
      category: order[i % order.length],
      category_source: i % 4 === 1 ? "user" : "llm",
      n_runs: 1 + i * 37,
      expect: String(i).padStart(16, "0"),
    }),
  );
}

/** The four sections of a built file; the window row only with the consent. */
function shareSections(withWindow: boolean): ShareSection[] {
  const sections: ShareSection[] = [
    { id: "signatures", bytes: 48_210, counts: { devices: 3, candidates: 4 } },
    { id: "traces", bytes: 312_880, counts: { n: 1_187 } },
    { id: "validation", bytes: 9_440, counts: { n: 6 } },
  ];
  if (withWindow) {
    sections.push({ id: "window", bytes: 41_000, counts: { n: 288 } });
  }
  return sections;
}

function shareBuildOf(over: Partial<ShareBuild> = {}): ShareBuild {
  return {
    build_id: SHARE_SHA,
    total_bytes: 118_472,
    sections: shareSections(false),
    ...over,
  };
}

/** The `powerguesser/share/state` read model (D-15, D-17): rows, consent off, no
 *  build and no job unless the scenario says otherwise. */
function shareStateOf(over: Partial<ShareState> = {}): ShareState {
  return {
    empty: false,
    consent: { window: false },
    limit_bytes: SHARE_LIMIT_BYTES,
    rows: shareRows(),
    build: null,
    job: null,
    stale: null,
    upload: shareUploadOf(),
    ...over,
  };
}

/** The `upload` object of share/state (Phase 17): the server's no-consent answer
 *  (no consent, no renewal, no status, no job) unless the scenario says otherwise. */
function shareUploadOf(over: Partial<ShareUpload> = {}): ShareUpload {
  return {
    endpoint_host: "collect.example.test",
    schema_version: 1,
    consent: null,
    renewal: [],
    status: null,
    preview_uploaded: false,
    job: null,
    ...over,
  };
}

/** A recorded upload consent (state C unless the scenario adds a renewal). */
function shareConsentOf(over: Partial<ShareUploadConsent> = {}): ShareUploadConsent {
  return {
    given_at_ms: SHARE_NOW_MS,
    id8: "a1b2c3d4",
    scope_window: false,
    schedule: false,
    ...over,
  };
}

/** An upload status with every figure missing unless the scenario sets it. */
function shareStatusOf(over: Partial<ShareUploadStatus> = {}): ShareUploadStatus {
  return {
    last_attempt_ms: null,
    last_outcome: null,
    last_code: null,
    last_ok_bytes: null,
    last_ok_sha8: null,
    failures: 0,
    next_at_ms: null,
    ...over,
  };
}

/** The renewal codes in their fixed order (UI-SPEC S43): the four known ones,
 *  then any other in the order it came. */
const SHARE_RENEWAL_ORDER = ["endpoint", "schema", "text", "scope"];

/** What the server's renewal list holds after the power window setting is
 *  `windowNow`: `scope` is added (in the fixed order) when a consent exists and
 *  its scope differs from the new window, and removed when they match. Any other
 *  code stays as it was. */
function shareRenewalFor(upload: ShareUpload, windowNow: boolean): string[] {
  const rest = upload.renewal.filter((code) => code !== "scope");
  const codes =
    upload.consent !== null && upload.consent.scope_window !== windowNow
      ? [...rest, "scope"]
      : rest;
  return [
    ...SHARE_RENEWAL_ORDER.filter((code) => codes.includes(code)),
    ...codes.filter((code) => !SHARE_RENEWAL_ORDER.includes(code)),
  ];
}

interface ShareFixtureOpts {
  /** The state the first read answers (default: rows, no build). */
  state?: ShareState;
  /** How share/state answers: a state, held forever, or a typed error. */
  read?: "ok" | "held" | "error" | "not_loaded" | "forbidden";
  /** The reply of share/build (default: the running job). */
  build?: unknown;
  /** set_consent: written, or the server refuses. */
  consent?: "ok" | "fail";
  /** set_category: written, a conflict, or the server refuses. */
  category?: "ok" | "conflict" | "fail";
  /** upload_consent: recorded, refused `consent_mismatch`, an error, or held (a
   *  write that never answers: the consent in flight). */
  uploadConsent?: "ok" | "mismatch" | "fail" | "held";
  /** upload_revoke: withdrawn (the server's empty upload state), an error, or
   *  held (the withdrawal in flight). */
  uploadRevoke?: "ok" | "fail" | "held";
  /** upload_now: the running job (its outcome lands on the first poll read), or
   *  refused `stale_build`, `consent_required` (`not_allowed`) or `upload_busy`
   *  (`busy`), or an error. `outcome` is what the upload ends with (default ok). */
  uploadNow?: "ok" | "stale" | "not_allowed" | "busy" | "fail";
  uploadOutcome?: "ok" | "deferred" | "failed" | "rejected";
  /** upload_schedule: written, refused `consent_required`, or an error. */
  uploadSchedule?: "ok" | "refused" | "fail";
  /** The download: the file, a pruned build (the state turns stale `expired`) or
   *  a corrupt file. */
  download?: "ok" | "not_found" | "corrupt";
}

/** The standard answers for the share surface. The write answers change the
 *  state the next read serves, as the server does: a consent or category write
 *  makes a built preview stale (`consent` / `category`), a category write flips
 *  the row to `user`, a pruned download turns the preview stale `expired`. The
 *  `fetchWithAuth` entry answers the dev page's fake download. */
function shareAnswers(opts: ShareFixtureOpts = {}): () => Record<string, unknown> {
  return () => {
    let state = opts.state ?? shareStateOf();
    const read = opts.read ?? "ok";
    const base = backfillAnswers({})();
    let uploadReads = 0;
    return {
      ...base,
      "powerguesser/share/state":
        read === "held"
          ? HELD
          : () => {
              if (state.upload.job !== null) {
                uploadReads += 1;
                if (uploadReads >= 2) {
                  // The running upload ends: the status block records its attempt.
                  const outcome = opts.uploadOutcome ?? "ok";
                  const prev = state.upload.status;
                  state = {
                    ...state,
                    upload: {
                      ...state.upload,
                      job: null,
                      preview_uploaded: outcome === "ok",
                      status: {
                        last_attempt_ms: SHARE_NOW_MS + 60_000 * uploadReads,
                        last_outcome:
                          outcome === "rejected" ? "failed" : outcome,
                        last_code:
                          outcome === "rejected"
                            ? "http_413"
                            : outcome === "failed"
                              ? "timeout"
                              : outcome === "deferred"
                                ? "http_503"
                                : null,
                        last_ok_bytes: outcome === "ok" ? 118_472 : (prev?.last_ok_bytes ?? null),
                        last_ok_sha8: outcome === "ok" ? "0123abcd" : (prev?.last_ok_sha8 ?? null),
                        failures: outcome === "failed" || outcome === "rejected" ? (prev?.failures ?? 0) + 1 : 0,
                        next_at_ms: prev?.next_at_ms ?? null,
                      },
                    },
                  };
                }
              }
              if (read === "error") {
                throw { code: "unknown", message: "boom" };
              }
              if (read === "not_loaded") {
                throw { code: "not_loaded", message: "not loaded" };
              }
              if (read === "forbidden") {
                throw { code: "unauthorized", message: "administrators only" };
              }
              return { ok: true, state };
            },
      "powerguesser/share/build": () =>
        opts.build ?? { ok: true, job: { state: "running", code: null } },
      "powerguesser/share/set_consent": (msg: Record<string, unknown>) => {
        if (opts.consent === "fail") {
          throw { code: "unknown", message: "boom" };
        }
        const windowNow = msg.window === true;
        state = {
          ...state,
          consent: { window: windowNow },
          stale: state.build !== null ? "consent" : state.stale,
          // The server's renewal list follows the setting (S49): `scope` joins
          // it when a consent exists and its scope differs from the new window,
          // and leaves it when they match again.
          upload: { ...state.upload, renewal: shareRenewalFor(state.upload, windowNow) },
        };
        return null;
      },
      "powerguesser/share/upload_consent": () => {
        if (opts.uploadConsent === "held") {
          return HELD;
        }
        if (opts.uploadConsent === "mismatch") {
          return { ok: false, refused: { code: "consent_mismatch", details: {} } };
        }
        if (opts.uploadConsent === "fail") {
          throw { code: "unknown", message: "boom" };
        }
        // A consent binds to what is current, so the renewal list empties and the
        // weekly schedule starts off (the server's re-consent).
        const upload = shareUploadOf({
          ...state.upload,
          renewal: [],
          consent: shareConsentOf({ scope_window: state.consent.window }),
        });
        state = { ...state, upload };
        return { ok: true, upload };
      },
      "powerguesser/share/upload_revoke": () => {
        if (opts.uploadRevoke === "held") {
          return HELD;
        }
        if (opts.uploadRevoke === "fail") {
          throw { code: "unknown", message: "boom" };
        }
        // The server's empty answer: no consent, no renewal, no status.
        const upload = shareUploadOf({
          endpoint_host: state.upload.endpoint_host,
          schema_version: state.upload.schema_version,
        });
        state = { ...state, upload };
        return { ok: true, upload };
      },
      "powerguesser/share/upload_now": () => {
        if (opts.uploadNow === "fail") {
          throw { code: "unknown", message: "boom" };
        }
        const refusals = {
          stale: "stale_build",
          not_allowed: "consent_required",
          busy: "upload_busy",
        } as const;
        if (opts.uploadNow !== undefined && opts.uploadNow in refusals) {
          const code = refusals[opts.uploadNow as keyof typeof refusals];
          return { ok: false, refused: { code, details: {} } };
        }
        // The first poll read (3 s later) finds the upload finished.
        uploadReads = 1;
        const job = { state: "running" as const };
        state = { ...state, upload: { ...state.upload, job } };
        return { ok: true, job };
      },
      "powerguesser/share/upload_schedule": (msg: Record<string, unknown>) => {
        if (opts.uploadSchedule === "fail") {
          throw { code: "unknown", message: "boom" };
        }
        if (opts.uploadSchedule === "refused" || state.upload.consent === null) {
          return { ok: false, refused: { code: "consent_required", details: {} } };
        }
        const enabled = msg.enabled === true;
        const prev = state.upload.status;
        const upload = shareUploadOf({
          ...state.upload,
          consent: { ...state.upload.consent, schedule: enabled },
          status: {
            last_attempt_ms: prev?.last_attempt_ms ?? null,
            last_outcome: prev?.last_outcome ?? null,
            last_code: prev?.last_code ?? null,
            last_ok_bytes: prev?.last_ok_bytes ?? null,
            last_ok_sha8: prev?.last_ok_sha8 ?? null,
            failures: prev?.failures ?? 0,
            next_at_ms: enabled ? SHARE_NOW_MS + 6 * 86_400_000 : null,
          },
        });
        state = { ...state, upload };
        return { ok: true, upload };
      },
      "powerguesser/share/set_category": (msg: Record<string, unknown>) => {
        if (opts.category === "conflict") {
          throw { code: "conflict", message: "the row changed" };
        }
        if (opts.category === "fail") {
          throw { code: "unknown", message: "boom" };
        }
        state = {
          ...state,
          rows: state.rows.map((row) =>
            row.kind === msg.kind && row.id === msg.target_id
              ? { ...row, category: String(msg.category), category_source: "user" as const }
              : row,
          ),
          stale: state.build !== null ? "category" : state.stale,
        };
        return null;
      },
      fetchWithAuth: (path: string): Response => {
        const json = { "content-type": "application/json" };
        if (opts.download === "not_found") {
          state = { ...state, stale: "expired" };
          return new Response(JSON.stringify({ code: "not_found" }), {
            status: 404,
            headers: json,
          });
        }
        if (opts.download === "corrupt") {
          return new Response(JSON.stringify({ code: "export_corrupt" }), {
            status: 409,
            headers: json,
          });
        }
        void path;
        return new Response(new Uint8Array([0x1f, 0x8b, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00]), {
          status: 200,
          headers: { "content-type": "application/gzip" },
        });
      },
    };
  };
}

/** A category's label in the page language, for a toast probe. */
function shareCategoryLabel(code: string): (lang: Lang) => string {
  return (lang) => t(lang, `share.category.${code}` as StringKey);
}

/** The size limit as the banner prints it in the page language. */
function shareLimitText(lang: Lang): string {
  return formatBytes(lang, SHARE_LIMIT_BYTES);
}

/** A ready state: a built file and consent as given. */
function shareReady(over: Partial<ShareState> = {}): ShareState {
  return shareStateOf({ build: shareBuildOf(), ...over });
}

/** The cells of a ready file: contents, total, SHA, Download and both notices. */
function shareReadyCells(): Record<string, CellProbe> {
  return {
    "SHR.ready.table": "share.table.heading",
    "SHR.ready.size_note": "share.size_note",
    "SHR.ready.hour": "share.hour_notice",
    "SHR.ready.total": "share.total",
    "SHR.ready.sha": "share.sha",
    "SHR.ready.copy": "share.sha.copy",
    "SHR.ready.rebuild": "share.build.rebuild",
    "SHR.ready.dl": "share.dl.cta",
    "SHR.ready.note": { key: "share.dl.note", params: { file: exportFileName(SHARE_SHA) } },
  };
}

/** The Share scenarios: one per UI-SPEC fixture state, in the Verification
 *  Matrix's order (loading and admin states, none, building, ready, stale,
 *  category and manifest edge cases, refusals, download, copy, the XSS name, the
 *  write flows, offline and the tab strip keys). A function, so the registry
 *  above can call it at import. */
function shareScenarios(): Scenario[] {
  const buildClick: ClickSpec[] = [{ tag: "pg-button", key: "share.build.cta" }];
  const downloadClick: ClickSpec[] = [{ tag: "pg-button", key: "share.dl.cta" }];
  const confirmClick: ClickSpec[] = [{ tag: "pg-button", key: "share.cat.confirm" }];
  const copyClick: ClickSpec[] = [{ tag: "pg-button", key: "share.sha.copy" }];
  const consentClick: ClickSpec[] = [
    { tag: "pg-share-consent-card", inner: "input[type=checkbox]" },
  ];
  const stale = (reason: string): ShareState => shareReady({ stale: reason });
  const unknownRows = (count: number): ShareRow[] =>
    shareRows().map((row, i) => {
      // The first `count` rows are unknown; a stock unknown row beyond them becomes other.
      let category = row.category;
      if (i < count) {
        category = "unknown";
      } else if (row.category === "unknown") {
        category = "other";
      }
      return { ...row, category };
    });
  const xssRows: ShareRow[] = [
    shareRowOf({ name: XSS_NAME, expect: "d".repeat(16) }),
    shareRowOf({
      kind: "candidate",
      id: "sig-x",
      name: XSS_NAME,
      category: "unknown",
      category_source: "user",
      expect: "e".repeat(16),
    }),
  ];
  const refusal = (code: string, details: Record<string, number> = {}) => ({
    ok: false,
    refused: { code, details },
  });

  const scenarios: Scenario[] = [
    {
      // The first read is held: two static placeholders under aria-busy.
      name: "loading",
      answers: shareAnswers({ read: "held" }),
      cells: { "SHR.loading": "common.loading" },
    },
    {
      name: "read-error",
      answers: shareAnswers({ read: "error" }),
      cells: {
        "SHR.err.heading": "share.error.heading",
        "SHR.err.body": "share.error.body",
        "SHR.err.retry": "error.retry",
      },
    },
    {
      name: "not-loaded",
      answers: shareAnswers({ read: "not_loaded" }),
      cells: { "SHR.notloaded": "error.not_loaded" },
    },
    {
      name: "forbidden",
      answers: shareAnswers({ read: "forbidden" }),
      cells: {
        "SHR.forbidden.heading": "forbidden.heading",
        "SHR.forbidden.body": "share.forbidden.body",
      },
    },
    {
      // An empty profile: the intro and consent cards, then the state block.
      name: "empty",
      answers: shareAnswers({ state: shareStateOf({ empty: true, rows: [] }) }),
      cells: {
        "SHR.empty.intro": "share.heading",
        "SHR.empty.consent": "share.consent.heading",
        "SHR.empty.heading": "share.empty.heading",
        "SHR.empty.body": "share.empty.body",
      },
    },
    {
      // Rows, consent off, no build: Download names why it is disabled.
      name: "none",
      answers: shareAnswers({}),
      cells: {
        "SHR.none.intro": "share.intro",
        "SHR.none.never": "share.excluded",
        "SHR.none.consent": "share.consent.label",
        "SHR.none.consent_body": "share.consent.body",
        "SHR.none.cat": "share.cat.heading",
        "SHR.none.summary": { key: "share.cat.summary", params: { auto: 2, user: 1 } },
        "SHR.none.build": "share.build.cta",
        "SHR.none.dl": "share.dl.cta",
        "SHR.none.reason": "share.dl.reason.none",
      },
    },
    {
      name: "building-first",
      answers: shareAnswers({
        state: shareStateOf({ job: { state: "running", code: null } }),
      }),
      cells: {
        "SHR.building.button": "share.build.pending",
        "SHR.building.status": "share.build.status",
        "SHR.building.reason": "share.dl.reason.building",
      },
    },
    {
      // A rebuild over a ready build: the old table and SHA stay, nothing is stale.
      name: "building-over-ready",
      answers: shareAnswers({
        state: shareReady({ job: { state: "running", code: null } }),
      }),
      cells: {
        "SHR.rebuilding.button": "share.build.pending",
        "SHR.rebuilding.status": "share.build.status",
        "SHR.rebuilding.table": "share.table.heading",
        "SHR.rebuilding.copy": "share.sha.copy",
        "SHR.rebuilding.reason": "share.dl.reason.building",
      },
    },
    {
      // Window off: no window row and no window note.
      name: "ready-window-off",
      answers: shareAnswers({ state: shareReady() }),
      cells: shareReadyCells(),
    },
    {
      // Window on, 30 rows with 64-character names and the longest German label.
      name: "ready-window-on",
      answers: shareAnswers({
        state: shareReady({
          consent: { window: true },
          rows: shareLongRows(30),
          build: shareBuildOf({ sections: shareSections(true) }),
        }),
      }),
      cells: {
        ...shareReadyCells(),
        "SHR.window.note": "share.window_note",
        "SHR.window.row": "share.sec.window",
        "SHR.window.other_resistive": "share.category.other_resistive",
      },
    },
    {
      name: "stale-consent",
      answers: shareAnswers({ state: stale("consent") }),
      cells: {
        "SHR.stale.title": "share.stale.title",
        "SHR.stale.reason": "share.stale.consent",
        "SHR.stale.figures": "share.stale.figures",
        "SHR.stale.rebuild": "share.build.rebuild",
        "SHR.stale.dl_reason": "share.dl.reason.stale",
        "SHR.stale.table": "share.table.heading",
      },
    },
    {
      name: "stale-category",
      answers: shareAnswers({ state: stale("category") }),
      cells: {
        "SHR.stale.title": "share.stale.title",
        "SHR.stale.reason": "share.stale.category",
        "SHR.stale.dl_reason": "share.dl.reason.stale",
      },
    },
    {
      name: "stale-data",
      answers: shareAnswers({ state: stale("data") }),
      cells: {
        "SHR.stale.title": "share.stale.title",
        "SHR.stale.reason": "share.stale.data",
        "SHR.stale.dl_reason": "share.dl.reason.stale",
      },
    },
    {
      name: "stale-expired",
      answers: shareAnswers({ state: stale("expired") }),
      cells: {
        "SHR.stale.title": "share.stale.title",
        "SHR.stale.reason": "share.stale.expired",
        "SHR.stale.dl_reason": "share.dl.reason.stale",
      },
    },
    {
      // A code a newer server adds: the generic sentence names it.
      name: "stale-unknown",
      answers: shareAnswers({ state: stale("future_reason") }),
      cells: {
        "SHR.stale.title": "share.stale.title",
        "SHR.stale.reason": { key: "share.stale.unknown", params: { code: "future_reason" } },
        "SHR.stale.dl_reason": "share.dl.reason.stale",
      },
    },
    {
      // No `unknown` category: no notice.
      name: "unknown-0",
      answers: shareAnswers({ state: shareStateOf({ rows: unknownRows(0) }) }),
      cells: { "SHR.unknown0.cat": "share.cat.heading" },
    },
    {
      name: "unknown-1",
      answers: shareAnswers({ state: shareStateOf({ rows: unknownRows(1) }) }),
      cells: { "SHR.unknown1.notice": "share.cat.unknown.one" },
    },
    {
      name: "unknown-3",
      answers: shareAnswers({ state: shareStateOf({ rows: unknownRows(3) }) }),
      cells: {
        "SHR.unknown3.notice": { key: "share.cat.unknown.other", params: { n: 3 } },
      },
    },
    {
      // Suggested and user-set rows side by side: Confirm only on the suggested.
      name: "mixed-sources",
      answers: shareAnswers({}),
      cells: {
        "SHR.mixed.llm": "share.catsrc.llm",
        "SHR.mixed.user": "share.catsrc.user",
        "SHR.mixed.confirm": "share.cat.confirm",
        "SHR.mixed.kind_device": "share.kind.device",
        "SHR.mixed.kind_candidate": "share.kind.candidate",
      },
    },
    {
      // A category code outside the 15 adds one selected, disabled option.
      name: "unrecognised-category",
      answers: shareAnswers({
        state: shareStateOf({
          rows: [shareRowOf({ category: "future_cat" }), ...shareRows().slice(1)],
        }),
      }),
      cells: {
        "SHR.unrecognised": { key: "share.category.unrecognised", params: { code: "future_cat" } },
      },
    },
    {
      // A row with no name and no run count prints the placeholders, never 0.
      name: "missing-name-and-runs",
      answers: shareAnswers({
        state: shareStateOf({
          rows: [shareRowOf({ name: null, n_runs: null }), ...shareRows().slice(1)],
        }),
      }),
      cells: {
        "SHR.noname": "candidate.unnamed",
        "SHR.noruns": "common.na",
      },
    },
    {
      // A manifest with figures missing: n/a, never 0.
      name: "missing-figure",
      answers: shareAnswers({
        state: shareReady({
          build: shareBuildOf({
            total_bytes: null,
            sections: [
              { id: "signatures", bytes: null, counts: {} },
              { id: "traces", bytes: 3_000, counts: {} },
              { id: "validation", bytes: 9_440, counts: { n: 6 } },
              { id: "window", bytes: null, counts: {} },
            ],
          }),
        }),
      }),
      cells: {
        "SHR.figure.na": "common.na",
        "SHR.figure.sig": "share.sec.signatures",
        "SHR.figure.window": "share.window_note",
      },
    },
    {
      // A section id this panel does not know prints the generic label.
      name: "unknown-section",
      answers: shareAnswers({
        state: shareReady({
          build: shareBuildOf({
            sections: [
              ...shareSections(false),
              { id: "future-section", bytes: 1_200, counts: { n: 3 } },
            ],
          }),
        }),
      }),
      cells: {
        "SHR.section.unknown": { key: "share.sec.unknown", params: { id: "future-section" } },
      },
    },
    {
      name: "refusal-already-running",
      answers: shareAnswers({ build: refusal("already_running") }),
      steps: buildClick,
      cells: { "SHR.refusal.running": "banner.share_already_running" },
    },
    {
      name: "refusal-too-large",
      answers: shareAnswers({ build: refusal("too_large", { limit_bytes: SHARE_LIMIT_BYTES }) }),
      steps: buildClick,
      cells: {
        "SHR.refusal.large": {
          key: "banner.share_too_large",
          params: { limit: shareLimitText },
        },
      },
    },
    {
      name: "refusal-empty-profile",
      answers: shareAnswers({ build: refusal("empty_profile") }),
      steps: buildClick,
      cells: { "SHR.refusal.empty": "banner.share_empty" },
    },
    {
      name: "refusal-build-failed",
      answers: shareAnswers({ build: refusal("build_failed") }),
      steps: buildClick,
      cells: {
        "SHR.refusal.failed": { key: "banner.share_failed", params: { code: "build_failed" } },
      },
    },
    {
      // Download 200: one anchor, the file name tied to the SHA, the toast.
      name: "download-ok",
      answers: shareAnswers({ state: shareReady(), download: "ok" }),
      steps: downloadClick,
      cells: {
        "SHR.download.toast": {
          key: "toast.share_downloaded",
          params: { file: exportFileName(SHARE_SHA) },
        },
      },
    },
    {
      // Download 404: the pruned build turns the page stale `expired`.
      name: "download-404",
      answers: shareAnswers({ state: shareReady(), download: "not_found" }),
      steps: downloadClick,
      cells: {
        "SHR.download404.reason": "share.stale.expired",
        "SHR.download404.rebuild": "share.build.rebuild",
      },
    },
    {
      // Download 409: nothing is saved, the corrupt banner shows.
      name: "download-corrupt",
      answers: shareAnswers({ state: shareReady(), download: "corrupt" }),
      steps: downloadClick,
      cells: { "SHR.download409.banner": "banner.share_corrupt" },
    },
    {
      // Copy with a clipboard (a stub that records what it was given).
      name: "copy-clipboard",
      answers: shareAnswers({ state: shareReady() }),
      before: () => {
        Object.defineProperty(navigator, "clipboard", {
          configurable: true,
          value: {
            writeText: (text: string): Promise<void> => {
              // main.ts's evidence record (`__pgState`); the audit compares it
              // with the 64 hex characters of the build id.
              (window as unknown as { __pgState: { clipboardText: string | null } }).__pgState.clipboardText = text;
              return Promise.resolve();
            },
          },
        });
      },
      steps: copyClick,
      cells: { "SHR.copy.toast": "toast.share_sha_copied" },
    },
    {
      // Copy with `navigator.clipboard` undefined (plain http on the LAN): the
      // Range selection fallback. The probe is the card itself; the toast is
      // either outcome, so shareSurfaceReasons asserts the selected text.
      name: "copy-no-clipboard",
      answers: shareAnswers({ state: shareReady() }),
      before: () => {
        Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined });
      },
      steps: copyClick,
      cells: { "SHR.copy.sha": "share.sha" },
    },
    {
      // The Phase 10 XSS name in the rows, both aria-labels and the category toast.
      name: "xss-names",
      answers: shareAnswers({ state: shareReady({ rows: xssRows }) }),
      steps: confirmClick,
      cells: {
        "SHR.xss.toast": {
          key: "toast.share_category",
          params: { name: XSS_NAME, category: shareCategoryLabel("kettle") },
        },
        "SHR.xss.cat": "share.cat.heading",
      },
    },
    {
      // Consent on: one write, the toast, and the stale notice over the build.
      name: "consent-write",
      answers: shareAnswers({ state: shareReady() }),
      steps: consentClick,
      cells: {
        "SHR.consent.toast": "toast.share_consent_on",
        "SHR.consent.stale": "share.stale.consent",
      },
    },
    {
      // A refused write: the box reverts and the action-error banner shows.
      name: "consent-write-fails",
      answers: shareAnswers({ state: shareReady(), consent: "fail" }),
      steps: consentClick,
      cells: {
        "SHR.consent.error": { key: "error.generic", params: { code: "unknown" } },
      },
    },
    {
      // A select change writes at once: the meta flips to Set by you.
      name: "category-select",
      answers: shareAnswers({ state: shareReady() }),
      steps: [{ tag: "pg-share-categories-card", inner: "select", value: "oven" }],
      cells: {
        "SHR.catsel.toast": {
          key: "toast.share_category",
          params: { name: "Kettle", category: shareCategoryLabel("oven") },
        },
        "SHR.catsel.user": "share.catsrc.user",
        "SHR.catsel.stale": "share.stale.category",
      },
    },
    {
      // Confirm accepts the suggestion unchanged and disappears with the write.
      name: "category-confirm",
      answers: shareAnswers({ state: shareReady() }),
      steps: confirmClick,
      cells: {
        "SHR.catconf.toast": {
          key: "toast.share_category",
          params: { name: "Kettle", category: shareCategoryLabel("kettle") },
        },
        "SHR.catconf.stale": "share.stale.category",
      },
    },
    {
      name: "category-conflict",
      answers: shareAnswers({ state: shareReady(), category: "conflict" }),
      steps: confirmClick,
      cells: {
        "SHR.catconflict.banner": "banner.share_conflict",
        "SHR.catconflict.reload": "banner.share_reload",
      },
    },
    {
      // Offline: every write control is aria-disabled or disabled and focusable.
      name: "offline",
      answers: shareAnswers({ state: shareReady() }),
      offline: true,
      cells: {
        "SHR.offline.banner": "banner.offline",
        "SHR.offline.rebuild": "share.build.rebuild",
      },
    },
    {
      // The five-tab strip by keyboard (D-36, D-13): ArrowRight/Home/End/ArrowLeft
      // cycle all five and wrap at both ends; the steps land back on Share so the
      // heading probe holds.
      name: "tab-keys",
      answers: shareAnswers({ state: shareReady() }),
      steps: [
        { tag: "button", key: "tab.share", press: "ArrowRight" },
        { tag: "button", key: "tab.training", press: "ArrowRight" },
        { tag: "button", key: "tab.review", press: "End" },
        { tag: "button", key: "tab.training", press: "Home" },
        { tag: "button", key: "tab.review", press: "ArrowLeft" },
        { tag: "button", key: "tab.training", press: "ArrowLeft" },
      ],
      cells: { "SHR.tabs.share": "share.heading" },
    },
    ...shareUploadScenarios(),
  ];
  // A scenario that clicks changes a button's fill or a tab's state; it settles
  // for 300 ms so no probe reads a frame inside the 120 ms background fade.
  return scenarios.map((scenario) =>
    scenario.steps !== undefined ? { ...scenario, settle: scenario.settle ?? 300 } : scenario,
  );
}

// --- Plan 17-11: the upload surface fixtures (UI-SPEC Verification Matrix 76-92) --
// Every state the matrix lead paragraph lists, as Share scenarios named `up-*`
// (the planner's names; frontend/test/audit.test.ts pins them as
// UPLOAD_MATRIX_FIXTURES, with the existing `forbidden` and `offline` scenarios).
// A static state is a read model the first read serves; a flow scenario clicks
// through the real panel and reads what the page shows afterwards.

/** One probe of a scenario: an i18n key, or a key with its placeholder values. */
type UpCell = StringKey | [StringKey, Record<string, ProbeParam>];

/** The cell map of one `up-*` scenario: ids are `UP.<scenario>.<index>.<key>`, so
 *  the same key may be probed twice with different values. */
function upCells(name: string, items: UpCell[]): Record<string, CellProbe> {
  const out: Record<string, CellProbe> = {};
  items.forEach((item, index) => {
    const [key, params] = typeof item === "string" ? [item, undefined] : item;
    out[`UP.${name}.${index}.${key}`] = params === undefined ? key : { key, params };
  });
  return out;
}


/** A time in the Home Assistant zone, in the page language. */
function upWhen(ms: number): ProbeParam {
  return (lang) => formatWhen(ms, SHARE_TZ, lang) ?? "";
}

/** The `{when}: {outcome}` text of the Last attempt row. */
function upAttempt(ms: number, outcome: StringKey, code: string): UpCell {
  return [
    "share.upload.status.attempt",
    { when: upWhen(ms), outcome: (lang) => t(lang, outcome, { code }) },
  ];
}

/** The ten values of the data-use card with the placeholders the card passes. */
function upPrivacyCells(host: string): UpCell[] {
  const na: ProbeParam = (lang) => t(lang, "common.na");
  // The card prints the owner-supplied fact or `common.na` for an unset one, so
  // the probe follows the facts: a filled-in owner fact must not fail the probe.
  const fact = (value: string): ProbeParam => privacyFact(value) ?? na;
  return [
    "share.priv.heading",
    "share.priv.lead",
    [
      "share.priv.controller",
      {
        name: fact(PRIVACY_FACTS.controllerName),
        address: fact(PRIVACY_FACTS.controllerAddress),
        mailbox: fact(PRIVACY_FACTS.mailbox),
      },
    ],
    "share.priv.purpose",
    "share.priv.data",
    ["share.priv.recipient", { host }],
    ["share.priv.country", { country: fact(PRIVACY_FACTS.country) }],
    "share.priv.conn",
    "share.priv.retention",
    "share.priv.rights",
    ["share.priv.deletion", { mailbox: fact(PRIVACY_FACTS.mailbox) }],
    "share.priv.basis",
    "share.priv.link",
  ];
}

/** A finished, accepted upload some time ago (the status block's Last upload row). */
function upOk(over: Partial<ShareUploadStatus> = {}): ShareUploadStatus {
  return shareStatusOf({
    last_attempt_ms: SHARE_NOW_MS - 3_600_000,
    last_outcome: "ok",
    last_ok_bytes: 118_472,
    last_ok_sha8: "0123abcd",
    ...over,
  });
}

/** A consent over a built preview: state C, or B with `renewal`, as the scenario
 *  says. `over` changes the rest of the read model (the preview, the window). */
function upState(upload: Partial<ShareUpload> = {}, over: Partial<ShareState> = {}): ShareState {
  return shareReady({
    upload: shareUploadOf({ consent: shareConsentOf(), ...upload }),
    ...over,
  });
}


/** A renewal scenario (state B): the codes the server lists, the current window
 *  setting the scope item follows, and the items the notice must print. */
function upRenewal(
  name: string,
  codes: string[],
  windowNow: boolean,
  items: UpCell[],
): Scenario {
  return {
    name,
    answers: shareAnswers({
      state: upState({ renewal: codes, status: upOk() }, { consent: { window: windowNow } }),
    }),
    cells: upCells(name, [
      "share.upload.renew.title",
      "share.upload.renew.body",
      ...items,
      "share.upload.reconsent.cta",
      "share.upload.status.state.paused",
      "share.upload.status.next.paused",
      "share.upload.withdraw.cta",
    ]),
  };
}

/** A static status scenario in state C: one status, the schedule flag, the rows
 *  the scenario names. */
function upStatus(
  name: string,
  status: ShareUploadStatus | null,
  schedule: boolean,
  items: UpCell[],
  over: Partial<ShareUpload> = {},
): Scenario {
  return {
    name,
    answers: shareAnswers({
      state: upState({ consent: shareConsentOf({ schedule }), status, ...over }),
    }),
    cells: upCells(name, ["share.upload.status.heading", ...items]),
  };
}

function shareUploadScenarios(): Scenario[] {
  const failedAt = SHARE_NOW_MS - 600_000;
  return [
    {
      // State A over a built preview: the data-use card and the consent form.
      name: "up-off-profile",
      answers: shareAnswers({ state: shareReady() }),
      cells: upCells("off-profile", [
        ...upPrivacyCells(SHARE_HOST),
        "share.upload.heading",
        "share.upload.off.body",
        ["share.upload.dest", UP_HOST],
        "share.upload.scope.off",
        "share.upload.tick",
        "share.upload.consent.cta",
        "share.upload.consent.reason",
        "share.consent.upload_note",
      ]),
    },
    {
      // State C, schedule off, no attempt yet: the status block, Upload now with
      // its note, the weekly checkbox and Withdraw.
      name: "up-on",
      answers: shareAnswers({ state: upState() }),
      cells: upCells("on", [
        "share.upload.status.heading",
        "share.upload.status.state.on",
        "share.upload.status.never",
        "share.upload.status.next.none",
        "share.upload.status.scope.off",
        "share.upload.status.id.hint",
        ["share.upload.now.note", { ...UP_HOST, sha: UP_SHA8 }],
        "share.upload.schedule.label",
        "share.upload.schedule.body",
        "share.upload.withdraw.cta",
        "share.upload.withdraw.note",
      ]),
    },
    {
      // State C with the power window on and in the file.
      name: "up-on-window",
      answers: shareAnswers({
        state: upState(
          { consent: shareConsentOf({ scope_window: true }) },
          { consent: { window: true }, build: shareBuildOf({ sections: shareSections(true) }) },
        ),
      }),
      cells: upCells("on-window", [
        "share.upload.status.scope.on",
        "share.window_note",
        "share.sec.window",
        "share.consent.upload_note",
      ]),
    },
    upRenewal("up-renewal-endpoint", ["endpoint"], false, [
      ["share.upload.renew.endpoint", UP_HOST],
    ]),
    upRenewal("up-renewal-schema", ["schema"], false, ["share.upload.renew.schema"]),
    upRenewal("up-renewal-text", ["text"], false, ["share.upload.renew.text"]),
    upRenewal("up-renewal-scope", ["scope"], true, ["share.upload.renew.scope_on"]),
    // All four, listed by the server out of order: the notice prints the fixed order.
    upRenewal("up-renewal-all", ["scope", "text", "schema", "endpoint"], false, [
      ["share.upload.renew.endpoint", UP_HOST],
      "share.upload.renew.schema",
      "share.upload.renew.text",
      "share.upload.renew.scope_off",
    ]),
    upRenewal("up-renewal-unknown", ["future_code"], false, [
      ["share.upload.renew.unknown", { code: "future_code" }],
    ]),
    {
      // State D: an empty profile with a consent keeps status and Withdraw.
      name: "up-empty-consent",
      answers: shareAnswers({
        state: shareStateOf({
          empty: true,
          rows: [],
          upload: shareUploadOf({ consent: shareConsentOf(), status: upOk() }),
        }),
      }),
      cells: upCells("empty-consent", [
        "share.empty.heading",
        "share.upload.heading",
        "share.upload.status.heading",
        "share.upload.now.cta",
        "share.upload.reason.empty",
        "share.upload.withdraw.cta",
      ]),
    },
    {
      // An empty profile without a consent shows no upload card at all.
      name: "up-empty-no-consent",
      answers: shareAnswers({ state: shareStateOf({ empty: true, rows: [] }) }),
      cells: upCells("empty-no-consent", [
        "share.empty.heading",
        "share.consent.heading",
        "share.consent.upload_note",
      ]),
    },
    {
      // Offline with a consent: every card 6 write control is aria-disabled.
      name: "up-offline",
      answers: shareAnswers({ state: upState() }),
      offline: true,
      cells: upCells("offline", [
        "banner.offline",
        "share.upload.now.cta",
        "share.upload.schedule.label",
        "share.upload.withdraw.cta",
      ]),
    },
    {
      // The consent write in flight: the tick and the button are aria-disabled
      // with Saving… under the button.
      name: "up-consent-pending",
      answers: shareAnswers({ state: shareReady(), uploadConsent: "held" }),
      steps: [UP_TICK, UP_GIVE],
      cells: upCells("consent-pending", ["share.upload.saving", "share.upload.consent.cta"]),
    },
    {
      // The withdrawal in flight.
      name: "up-withdraw-pending",
      answers: shareAnswers({ state: upState(), uploadRevoke: "held" }),
      steps: [UP_WITHDRAW],
      cells: upCells("withdraw-pending", ["share.upload.saving", "share.upload.withdraw.cta"]),
    },
    {
      // The server refuses `consent_mismatch`: the banner with Reload, state A stays.
      name: "up-consent-mismatch",
      answers: shareAnswers({ state: shareReady(), uploadConsent: "mismatch" }),
      steps: [UP_TICK, UP_GIVE],
      cells: upCells("consent-mismatch", [
        "banner.upload_consent_mismatch",
        "banner.reload_action",
        "share.upload.consent.cta",
      ]),
    },
    {
      // The Phase 10 XSS name as the host, a hostile sharing ID and a hostile code.
      name: "up-xss",
      answers: shareAnswers({
        state: shareReady({
          upload: shareUploadOf({
            endpoint_host: XSS_NAME,
            consent: shareConsentOf({ id8: "<b>a1</b>" }),
            renewal: ["endpoint"],
            status: shareStatusOf({
              last_attempt_ms: failedAt,
              last_outcome: "failed",
              last_code: XSS_NAME,
              failures: 1,
            }),
          }),
        }),
      }),
      cells: upCells("xss", [
        ["share.priv.recipient", { host: XSS_NAME }],
        ["share.upload.dest", { host: XSS_NAME }],
        ["share.upload.renew.endpoint", { host: XSS_NAME }],
        upAttempt(failedAt, "share.upload.outcome.failed", XSS_NAME),
      ]),
    },
    {
      name: "up-preview-none",
      answers: shareAnswers({
        state: shareStateOf({ upload: shareUploadOf({ consent: shareConsentOf() }) }),
      }),
      cells: upCells("preview-none", ["share.upload.now.cta", "share.dl.reason.none"]),
    },
    {
      name: "up-preview-building",
      answers: shareAnswers({
        state: shareStateOf({
          job: { state: "running", code: null },
          upload: shareUploadOf({ consent: shareConsentOf() }),
        }),
      }),
      cells: upCells("preview-building", ["share.upload.now.cta", "share.dl.reason.building"]),
    },
    {
      // Stale after an upload: card 6's Last upload row still shows its SHA.
      name: "up-preview-stale",
      answers: shareAnswers({
        state: upState({ status: upOk({ last_ok_sha8: UP_SHA8 }) }, { stale: "category" }),
      }),
      cells: upCells("preview-stale", [
        "share.upload.now.cta",
        "share.dl.reason.stale",
        "share.stale.title",
        "share.upload.status.last.term",
      ]),
    },
    {
      // Ready and not uploaded: an older file was uploaded before.
      name: "up-preview-ready",
      answers: shareAnswers({ state: upState({ status: upOk() }) }),
      cells: upCells("preview-ready", [
        ["share.upload.now.note", { ...UP_HOST, sha: UP_SHA8 }],
        "share.upload.status.last.term",
        upAttempt(SHARE_NOW_MS - 3_600_000, "share.upload.outcome.ok", "ok"),
      ]),
    },
    {
      // Ready and already uploaded: Upload now is disabled with the same-file reason.
      name: "up-preview-uploaded",
      answers: shareAnswers({
        state: upState({ preview_uploaded: true, status: upOk({ last_ok_sha8: UP_SHA8 }) }),
      }),
      cells: upCells("preview-uploaded", [
        "share.upload.now.cta",
        "share.upload.reason.same",
        "share.upload.status.last.term",
      ]),
    },
    {
      // An upload running: Uploading…, aria-disabled, the sending line.
      name: "up-in-flight",
      answers: shareAnswers({ state: upState({ job: { state: "running" } }) }),
      cells: upCells("in-flight", ["share.upload.now.pending", ["share.upload.now.status", UP_HOST]]),
    },
    upStatus(
      "up-outcome-failed",
      upOk({ last_attempt_ms: failedAt, last_outcome: "failed", last_code: "timeout", failures: 1 }),
      false,
      [
        upAttempt(failedAt, "share.upload.outcome.failed", "timeout"),
        "share.upload.status.failures.term",
        "share.upload.status.last.term",
      ],
    ),
    upStatus(
      "up-outcome-rejected",
      upOk({ last_attempt_ms: failedAt, last_outcome: "failed", last_code: "http_413", failures: 1 }),
      false,
      [
        upAttempt(failedAt, "share.upload.outcome.failed", "http_413"),
        "share.upload.status.failures.term",
      ],
    ),
    upStatus(
      "up-outcome-deferred-on",
      upOk({
        last_attempt_ms: failedAt,
        last_outcome: "deferred",
        last_code: "http_503",
        next_at_ms: UP_NEXT_MS,
      }),
      true,
      [
        upAttempt(failedAt, "share.upload.outcome.deferred", "http_503"),
        "share.upload.status.next.term",
      ],
    ),
    upStatus(
      "up-outcome-deferred-off",
      upOk({ last_attempt_ms: failedAt, last_outcome: "deferred", last_code: "http_503" }),
      false,
      [upAttempt(failedAt, "share.upload.outcome.deferred_manual", "http_503")],
    ),
    upStatus(
      "up-outcome-skipped",
      upOk({ last_attempt_ms: failedAt, last_outcome: "skipped_unchanged" }),
      true,
      [upAttempt(failedAt, "share.upload.outcome.skipped_unchanged", "skipped_unchanged")],
    ),
    upStatus(
      "up-outcome-unknown",
      upOk({ last_attempt_ms: failedAt, last_outcome: "future_outcome", last_code: "x_42" }),
      false,
      [upAttempt(failedAt, "share.upload.outcome.unknown", "x_42")],
    ),
    upStatus(
      "up-status-no-attempt",
      shareStatusOf(),
      false,
      ["share.upload.status.never", "share.upload.status.next.none"],
    ),
    upStatus(
      "up-status-3-failures",
      upOk({ last_attempt_ms: failedAt, last_outcome: "failed", last_code: "http_500", failures: 3 }),
      true,
      [
        upAttempt(failedAt, "share.upload.outcome.failed", "http_500"),
        "share.upload.status.failures.term",
      ],
    ),
    upStatus(
      // Missing figures: no attempt time, no size; the SHA is known.
      "up-status-missing",
      shareStatusOf({ last_outcome: "ok", last_ok_sha8: "0123abcd" }),
      false,
      ["share.upload.status.never", "share.upload.status.last.term"],
    ),
    {
      // Upload now, accepted: the toast with the size and the host, then the
      // button disabled with the same-file reason.
      name: "up-now-ok",
      answers: shareAnswers({ state: upState(), uploadOutcome: "ok" }),
      steps: [UP_NOW],
      settle: UP_POLL_SETTLE_MS,
      cells: upCells("now-ok", [
        [
          "toast.upload_done",
          { size: (lang) => formatBytes(lang, 118_472), host: SHARE_HOST },
        ],
        "share.upload.reason.same",
        upAttempt(SHARE_NOW_MS + 120_000, "share.upload.outcome.ok", "ok"),
      ]),
    },
    {
      // The upload failed: the focused danger banner with the server's code.
      name: "up-now-failed",
      answers: shareAnswers({ state: upState(), uploadOutcome: "failed" }),
      steps: [UP_NOW],
      settle: UP_POLL_SETTLE_MS,
      cells: upCells("now-failed", [
        ["banner.upload_failed", { code: "timeout" }],
        upAttempt(SHARE_NOW_MS + 120_000, "share.upload.outcome.failed", "timeout"),
      ]),
    },
    {
      // The collection server rejected the file (413).
      name: "up-now-rejected",
      answers: shareAnswers({ state: upState(), uploadOutcome: "rejected" }),
      steps: [UP_NOW],
      settle: UP_POLL_SETTLE_MS,
      cells: upCells("now-rejected", [
        ["banner.upload_rejected", { code: "http_413" }],
        "share.upload.status.failures.term",
      ]),
    },
    {
      // The collection server is busy: a neutral toast, no banner.
      name: "up-now-deferred",
      answers: shareAnswers({ state: upState(), uploadOutcome: "deferred" }),
      steps: [UP_NOW],
      settle: UP_POLL_SETTLE_MS,
      cells: upCells("now-deferred", [
        "toast.upload_deferred",
        upAttempt(SHARE_NOW_MS + 120_000, "share.upload.outcome.deferred_manual", "http_503"),
      ]),
    },
    {
      name: "up-refused-stale",
      answers: shareAnswers({ state: upState(), uploadNow: "stale" }),
      steps: [UP_NOW],
      cells: upCells("refused-stale", ["banner.upload_stale", "share.upload.now.cta"]),
    },
    {
      name: "up-refused-consent",
      answers: shareAnswers({ state: upState(), uploadNow: "not_allowed" }),
      steps: [UP_NOW],
      cells: upCells("refused-consent", ["banner.upload_not_allowed", "share.upload.now.cta"]),
    },
    {
      name: "up-refused-busy",
      answers: shareAnswers({ state: upState(), uploadNow: "busy" }),
      steps: [UP_NOW],
      cells: upCells("refused-busy", ["banner.upload_busy", "share.upload.now.cta"]),
    },
    {
      // The weekly schedule on, with the next planned time.
      name: "up-schedule-on",
      answers: shareAnswers({
        state: upState({
          consent: shareConsentOf({ schedule: true }),
          status: upOk({ next_at_ms: UP_NEXT_MS }),
        }),
      }),
      cells: upCells("schedule-on", [
        "share.upload.schedule.label",
        "share.upload.schedule.body",
        "share.upload.status.next.term",
      ]),
    },
    {
      // One write, then the toast with the next planned time in the HA zone.
      name: "up-schedule-toggle-on",
      answers: shareAnswers({ state: upState() }),
      steps: [UP_SCHEDULE],
      cells: upCells("schedule-toggle-on", [
        ["toast.upload_schedule_on", { when: upWhen(UP_NEXT_MS) }],
        "share.upload.schedule.label",
      ]),
    },
    {
      // Turning it off: Not scheduled, nothing else on the card changes.
      name: "up-schedule-toggle-off",
      answers: shareAnswers({
        state: upState({
          consent: shareConsentOf({ schedule: true }),
          status: upOk({ next_at_ms: UP_NEXT_MS }),
        }),
      }),
      steps: [UP_SCHEDULE],
      cells: upCells("schedule-toggle-off", [
        "toast.upload_schedule_off",
        "share.upload.status.next.none",
      ]),
    },
    {
      // A failed write reverts the box and shows the action-error banner.
      name: "up-schedule-fails",
      answers: shareAnswers({ state: upState(), uploadSchedule: "fail" }),
      steps: [UP_SCHEDULE],
      cells: upCells("schedule-fails", [
        ["error.generic", { code: "unknown" }],
        "share.upload.schedule.label",
      ]),
    },
    {
      // Consent given: state C, the tick cleared, the toast, focus on the heading.
      name: "up-consent-ok",
      answers: shareAnswers({ state: shareReady() }),
      steps: [UP_TICK, UP_GIVE],
      cells: upCells("consent-ok", [
        "toast.upload_consented",
        "share.upload.status.heading",
        "share.upload.withdraw.cta",
        "share.upload.schedule.label",
      ]),
    },
    {
      // Consent again after a renewal: state C, the schedule unchecked.
      name: "up-reconsent",
      answers: shareAnswers({
        state: upState({ renewal: ["text"], status: upOk() }),
      }),
      steps: [UP_TICK, UP_REGIVE],
      cells: upCells("reconsent", [
        "toast.upload_consented",
        "share.upload.status.state.on",
        "share.upload.schedule.label",
      ]),
    },
    {
      // Withdrawn in one press: state A, the toast, focus on the heading.
      name: "up-withdraw-ok",
      answers: shareAnswers({ state: upState({ status: upOk() }) }),
      steps: [UP_WITHDRAW],
      cells: upCells("withdraw-ok", [
        "toast.upload_withdrawn",
        "share.upload.off.body",
        "share.upload.consent.cta",
        "share.consent.upload_note",
      ]),
    },
    {
      // Toggling the power window with a consent: the paused toast, and the next
      // read shows state B with the scope item.
      name: "up-window-pause",
      answers: shareAnswers({ state: upState({ status: upOk() }) }),
      steps: [UP_WINDOW],
      cells: upCells("window-pause", [
        "toast.share_consent_on_paused",
        "share.upload.renew.title",
        "share.upload.renew.scope_on",
        "share.upload.status.state.paused",
      ]),
    },
  ];
}

// --- Plan 13-10: the dismissal-surface fixture builders ---------------------

/** The bidi isolate marks `pg-dismissed-list` wraps an owner name in. A cell
 *  probe that reproduces the provenance line must carry them, exactly as the
 *  element renders them (UI-SPEC S21 long text). */
function iso(name: string): string {
  return `\u2068${name}\u2069`;
}

/** One Recent-runs occurrence row (S17) with the dismissal-relevant fields. */
function occRow(
  startMs: number,
  over: {
    captured?: boolean;
    detected?: boolean;
    plug_labelled?: boolean;
    dur_s?: number | null;
    step_w?: number | null;
    energy_wh?: number | null;
  } = {},
): Record<string, unknown> {
  return {
    start_ms: startMs,
    dur_s: over.dur_s ?? 180,
    step_w: over.step_w ?? 2000,
    energy_wh: over.energy_wh ?? 60,
    captured: over.captured ?? false,
    detected: over.detected ?? true,
    plug_labelled: over.plug_labelled ?? false,
  };
}

/** One dismissed run row (DISM-04) for the S21 list. */
function dismissedRow(
  id: string,
  owner: DismissedRun["owner"],
  over: Partial<DismissedRun> = {},
): DismissedRun {
  return {
    id,
    start_ms: BASE_MS - 2 * HOUR,
    dur_s: 180,
    step_w: 2000,
    energy_wh: 60,
    captured: false,
    owner,
    dismissed_at: "2026-12-06T09:00:00Z",
    ...over,
  };
}

/** A candidate-detail answer carrying a ready dismissal read model (DISM-04..06).
 *
 *  `dismissed` is omitted entirely when empty, so a target with no dismissals
 *  reads exactly like an older payload (the field is optional). */
function dismissalCandidate(
  opts: {
    occurrences?: unknown[];
    dismissed?: DismissedRun[];
    below_min?: BelowMin | null;
    recomputing?: boolean;
    nTotal?: number;
    name?: string;
  } = {},
): unknown {
  const occurrences = opts.occurrences ?? [];
  return {
    candidate: opts.name !== undefined ? { ...ROW, name: opts.name } : ROW,
    evidence: {
      state: "ready",
      data: {
        n_runs: occurrences.length,
        n_total: opts.nTotal ?? occurrences.length,
        occurrences,
        rhythm: null,
        rhythm_min_runs: 5,
        ...(opts.dismissed && opts.dismissed.length ? { dismissed: opts.dismissed } : {}),
        ...(opts.below_min ? { below_min: opts.below_min } : {}),
        ...(opts.recomputing ? { recomputing: true } : {}),
      },
    },
  };
}

/** The standard answers for the dismissal surface: a candidate or device
 *  detail plus the occurrence dismiss/restore writes the panel makes. */
function dismissalAnswers(
  opts: {
    candidate?: unknown;
    deviceRows?: DeviceRow[];
    deviceDetail?: unknown;
    report?: unknown;
    traces?: unknown;
    dismiss?: unknown;
    restore?: unknown;
  } = {},
): () => Record<string, unknown> {
  const rows = opts.deviceRows ?? [];
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
    },
    "powerguesser/review/candidate": opts.candidate ?? dismissalCandidate(),
    "powerguesser/devices/list": { devices: rows, total: rows.length },
    "powerguesser/devices/detail": opts.deviceDetail ?? devDetail(rows[0] ?? devRow()),
    "powerguesser/devices/report": opts.report ?? reportOf("passed"),
    "powerguesser/traces": opts.traces ?? (() => ({ state: "ready", traces: [] })),
    "powerguesser/occurrence/dismiss": opts.dismiss ?? { id: "tomb-1", below_min: null },
    "powerguesser/occurrence/restore": opts.restore ?? null,
  });
}

/** The surfaces the harness knows (used by audit.mjs to reject an unknown name). */
export function surfaceNames(): string[] {
  return Object.keys(surfaces);
}

// --- Plan 11-05: Capture tab fixture builders --------------------------------

function capTargets(
  overrides: Partial<CaptureTargets> = {},
): CaptureTargets {
  return {
    candidates: [{ id: "sig-kettle", name: "Kettle" }],
    devices: [{ id: "dev-1", name: "Oven" }],
    ...overrides,
  };
}

function capOpen(overrides: Partial<CaptureOpen> = {}): CaptureOpen {
  return {
    capture_id: "cap-1",
    state: "recording",
    started_ms: BASE_MS,
    target: { kind: "candidate", id: "sig-kettle", name: "Kettle" },
    ...overrides,
  };
}

function capView(overrides: Partial<CaptureView> = {}): CaptureView {
  return {
    capture_id: "cap-1",
    mode: "live",
    state: "done",
    reason_code: null,
    verdict: "clean",
    flags: [],
    rise_ms: BASE_MS,
    fall_ms: BASE_MS + 600_000,
    step_w: 2000,
    dur_s: 600,
    energy_wh: 300,
    window_start_ms: BASE_MS,
    window_end_ms: BASE_MS + 600_000,
    target: { kind: "candidate", id: "sig-kettle", name: "Kettle" },
    target_state: "ok",
    attached_as: "candidate_example",
    similar: [],
    near_twin: false,
    twin: null,
    earlier: { n: 3, days: 21 },
    ...overrides,
  };
}

/** A capture/state answer with the given open/latest/targets. */
function capState(overrides: Partial<CaptureStateAnswer> = {}): CaptureStateAnswer {
  return {
    open: null,
    latest: null,
    max_open_min: 60,
    targets: capTargets(),
    ...overrides,
  };
}

interface CaptureFixtureOpts {
  state?: CaptureStateAnswer;
  trace?: unknown;
  reassign?: unknown;
  delete?: unknown;
  residual?: unknown;
  preview?: unknown;
  create?: unknown;
}

/** The standard answers for the Capture surface. */
function captureAnswers(opts: CaptureFixtureOpts = {}): () => Record<string, unknown> {
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [ROW],
      total: 1,
      truncated: false,
      orphan_count: 0,
    },
    "powerguesser/review/candidate": candidate(starts(3), "ready"),
    "powerguesser/devices/list": { devices: [], total: 0 },
    "powerguesser/devices/detail": devDetail(devRow()),
    "powerguesser/devices/report": reportOf("passed"),
    "powerguesser/traces": () => ({ state: "ready", traces: [] }),
    "powerguesser/capture/state": opts.state ?? capState(),
    "powerguesser/capture/trace": opts.trace ?? { ok: true, state: "ok", trace: trace(BASE_MS) },
    "powerguesser/capture/residual": opts.residual ?? residualAnswer(),
    "powerguesser/capture/delete": opts.delete ?? { ok: true, deleted: true },
    "powerguesser/capture/reassign": opts.reassign ?? { ok: true },
    "powerguesser/capture/preview": opts.preview ?? { ok: true, preview: previewView() },
    "powerguesser/capture/create": opts.create ?? { ok: true, capture: capView() },
  });
}

/** A capture-preview answer (S8 preview) with sensible defaults. */
function previewView(overrides: Partial<PreviewView> = {}): PreviewView {
  return {
    verdict: "clean",
    flags: [],
    reason_code: null,
    rise_ms: BASE_MS,
    fall_ms: BASE_MS + 600_000,
    step_w: 2000,
    dur_s: 600,
    energy_wh: 300,
    window_start_ms: BASE_MS - 20 * 60_000,
    window_end_ms: BASE_MS,
    trace: {
      start_ms: BASE_MS - 900_000,
      step_ms: 30_000,
      k: 1,
      w: residualW(),
      gaps: 0,
      min_w: 0,
      max_w: 2600,
    },
    similar: [],
    near_twin: false,
    twin: null,
    ...overrides,
  };
}

/** Seed a chosen target and a drawn draft, plus (optionally) a shown preview.
 *  `stale` keeps the preview while the current key no longer matches it. */
function seedPreview(overrides: Partial<PreviewView> = {}, stale = false): void {
  const target = { kind: "candidate" as const, id: "sig-kettle", name: "" };
  const draft = {
    start: { ms: BASE_MS - 20 * 60_000, typed: null },
    end: { ms: BASE_MS, typed: null },
  };
  session.capture.target = target;
  session.draft = draft;
  session.capture.preview = previewView(overrides);
  session.capture.previewKey = stale ? "stale~key" : previewKey(draft, target);
}

// --- Plan 11-06: the residual chart surface (UI-SPEC S9) --------------------

/** The standard residual shape (a function so the surfaces object, built above
 *  this block, can use it before this line runs). */
function residualW(): (number | null)[] {
  return [0, 120, 480, 1800, 2400, 2600, 2400, 1200, 0, 0, 80, 0];
}

/** The residual chart answer: a 6 h view ending at BASE_MS. */
function residualAnswer(overrides: Partial<ResidualAnswer> = {}): ResidualAnswer {
  const end = BASE_MS;
  const start = end - 6 * HOUR;
  return {
    state: "ok",
    start_ms: start,
    end_ms: end,
    grid_s: 30,
    trace: {
      start_ms: start,
      step_ms: 30_000,
      k: 1,
      w: residualW(),
      gaps: 0,
      min_w: 0,
      max_w: 2600,
    },
    buffer_start_ms: start - 40 * 24 * HOUR,
    newest_ms: end,
    loaded_at_ms: end,
    ...overrides,
  };
}

// --- Plan 20-10: the Training surface fixture builders (UI-SPEC S52-S59) ------
// A fixed "now" (2026-12-14T09:00:00Z) so every time reads the same; the tab
// stamps times through `formatWhen` in the HA zone (main.ts's default Europe/Berlin).

/** The month-to-date token block (D-07, D-29). */
function trainMonth(over: Partial<LearningMonth> = {}): LearningMonth {
  return { in_tokens: 120_000, in_cap: 600_000, out_tokens: 40_000, out_cap: 600_000, ...over };
}

/** A `learning/state` read model (D-29, D-37): idle, weekly schedule on, the
 *  validation block present (S57). */
function trainState(over: Partial<LearningState> = {}): LearningState {
  return {
    running_job: null,
    cancelling: false,
    run: null,
    month: trainMonth(),
    schedule: { on: true, next_ms: TRAIN_NOW_MS + 86_400_000 },
    validation: { last_failure: null },
    ...over,
  };
}

/** A running run's progress block (the five stage codes). */
function trainRun(over: Partial<LearningRunProgress> = {}): LearningRunProgress {
  return {
    stage: "prepare",
    round: null,
    started_ms: TRAIN_NOW_MS - 120_000,
    elapsed_s: 132,
    in_tokens: 12_000,
    out_tokens: 3_400,
    in_cap: 256_000,
    out_cap: 128_000,
    ...over,
  };
}

/** The state a successful Start returns. */
function trainRunningState(over: Partial<LearningState> = {}): LearningState {
  return trainState({ running_job: "learning", run: trainRun(), ...over });
}

/** One history record (D-19..D-23): a finished panel run that succeeded. */
function trainRecord(over: Partial<LearningRunRecord> = {}): LearningRunRecord {
  return {
    id: "run-1",
    started_ms: TRAIN_NOW_MS - 3_600_000,
    ended_ms: TRAIN_NOW_MS - 3_540_000,
    trigger: "panel",
    outcome: "success",
    candidates: 3,
    in_tokens: 12_340,
    out_tokens: 4_200,
    estimated: false,
    cost: 0.42,
    ...over,
  };
}

/** Twenty mixed runs (S58): the five outcomes plus an unknown one, the four
 *  triggers plus an unknown one, an estimated run, a no-end run (null tokens,
 *  null candidates, null cost) and a 7-digit token figure with a 4-decimal cost
 *  (the S58 backstops). */
function trainingMixedRuns(): LearningRunRecord[] {
  const triggers = ["schedule", "button", "service", "panel", "bogus"];
  const outcomes = ["success", "failed", "capped", "cancelled", "interrupted", "bogus"];
  const runs: LearningRunRecord[] = [];
  for (let i = 0; i < 20; i += 1) {
    const started = TRAIN_NOW_MS - (i + 1) * 3_600_000;
    runs.push(
      trainRecord({
        id: `run-${i + 1}`,
        started_ms: started,
        ended_ms: i === 5 ? null : started + 1_800_000,
        trigger: triggers[i % triggers.length],
        outcome: outcomes[i % outcomes.length],
        candidates: i === 7 ? null : (i * 2) % 9,
        in_tokens: i === 5 ? null : i === 0 ? 1_234_567 : 10_000 + i,
        out_tokens: i === 5 ? null : i === 0 ? 2_345_678 : 2_000 + i,
        estimated: i === 2,
        cost: i === 3 ? null : i === 0 ? 12.3456 : 0.42 + i,
      }),
    );
  }
  return runs;
}

interface TrainingFixtureOpts {
  /** The `learning/state` read mode. */
  read?: "ok" | "held" | "error" | "not_loaded" | "forbidden";
  /** The `learning/history` read mode. */
  history?: "ok" | "held" | "error";
  /** The `devices/report` answer, or a held / error read. */
  report?: ReportView | "held" | "error";
  /** The `learning/start` answer: ok, held, a thrown error, or a typed refusal. */
  start?: "ok" | "held" | "error" | { code: string; days_remaining?: number };
  /** The state a successful Start returns (defaults to a running state). */
  startState?: LearningState;
  /** The `learning/cancel` answer. */
  cancel?: "held" | "error" | { cancelled: boolean; requested: boolean; state?: LearningState };
  /** The `validation/run` answer: ok, held, error, or a typed refusal code. */
  runValidation?: "ok" | "held" | "error" | string;
  /** The state a successful Run validation returns (defaults to a validation job). */
  validationState?: LearningState;
}

/** Scenario-driven answers for the Training surface: the learning reads and
 *  writes plus `devices/report`, from the active scenario. `state` is the first
 *  read; `runs` the history rows. A later read after a write returns the write's
 *  own state, so a running view and its ending read are consistent. */
function trainingAnswers(
  state: LearningState,
  runs: LearningRunRecord[] | null = [],
  opts: TrainingFixtureOpts = {},
): () => Record<string, unknown> {
  return () => {
    const base = backfillAnswers({})();
    let current = state;
    const read = opts.read ?? "ok";
    const history = opts.history ?? "ok";
    const report = opts.report ?? reportOf("none");
    const start = opts.start ?? "ok";
    const cancel = opts.cancel ?? { cancelled: true, requested: false };
    const runValidation = opts.runValidation ?? "ok";
    return {
      ...base,
      "powerguesser/learning/state":
        read === "held"
          ? HELD
          : () => {
              if (read === "error") {
                throw { code: "unknown", message: "boom" };
              }
              if (read === "not_loaded") {
                throw { code: "not_loaded", message: "not loaded" };
              }
              if (read === "forbidden") {
                throw { code: "unauthorized", message: "administrators only" };
              }
              return { ok: true, state: current };
            },
      "powerguesser/learning/history":
        history === "held"
          ? HELD
          : () => {
              if (history === "error") {
                throw { code: "unknown", message: "boom" };
              }
              return { ok: true, runs: runs ?? [] };
            },
      "powerguesser/devices/report": () => {
        if (report === "held") {
          return HELD;
        }
        if (report === "error") {
          throw { code: "unknown", message: "boom" };
        }
        return report;
      },
      "powerguesser/learning/start": () => {
        if (start === "held") {
          return HELD;
        }
        if (start === "error") {
          throw { code: "unknown", message: "boom" };
        }
        if (start === "ok") {
          const next = opts.startState ?? trainRunningState();
          current = next;
          return { ok: true, state: next };
        }
        return {
          ok: false,
          refused: {
            code: start.code,
            details:
              start.days_remaining === undefined
                ? {}
                : { days_remaining: start.days_remaining },
          },
        };
      },
      "powerguesser/learning/cancel": () => {
        if (cancel === "held") {
          return HELD;
        }
        if (cancel === "error") {
          throw { code: "unknown", message: "boom" };
        }
        // A later `learning/state` read must show the post-cancel state, not the
        // stale pre-cancel one: assign the answer's own state to `current` like
        // Start and Run validation do (review OpenCode MEDIUM).
        const next = cancel.state ?? trainState({ cancelling: true });
        current = next;
        return {
          ok: true,
          cancelled: cancel.cancelled,
          requested: cancel.requested,
          state: next,
        };
      },
      "powerguesser/validation/run": () => {
        if (runValidation === "held") {
          return HELD;
        }
        if (runValidation === "error") {
          throw { code: "unknown", message: "boom" };
        }
        if (runValidation === "ok") {
          const next = opts.validationState ?? trainState({ running_job: "validation" });
          current = next;
          return { ok: true, state: next };
        }
        return { ok: false, refused: { code: runValidation, details: {} } };
      },
    };
  };
}

/** The Training scenarios: one per UI-SPEC fixture state, in the Verification
 *  Matrix's order (the page states, the card-1 states, the busy holders, the
 *  refusals, the Start in flight, the Cancel dialog, the history, the validation
 *  card and the XSS slot). A function, so the registry above calls it at import. */
function trainingScenarios(): Scenario[] {
  const startClick: ClickSpec[] = [{ tag: "pg-button", key: "training.start.cta" }];
  const cancelOpen: ClickSpec[] = [{ tag: "pg-button", key: "training.cancel.cta" }];
  // The dialog's submit shares the card Cancel's label, so it is the second match.
  const cancelSubmit: ClickSpec[] = [
    { tag: "pg-button", key: "training.cancel.cta" },
    { tag: "pg-button", key: "training.cancel.cta", index: 1 },
  ];
  const runValidationClick: ClickSpec[] = [
    { tag: "pg-button", key: "training.validation.run" },
  ];
  const failure = { code: "http_500", at_ms: TRAIN_NOW_MS - 60_000 };
  const withValidation = (over: Partial<LearningState> = {}) => trainState(over);
  const running = trainState({ running_job: "learning", run: trainRun() });
  const bigMonth = trainMonth({
    in_tokens: 1_234_567,
    in_cap: 6_000_000,
    out_tokens: 2_345_678,
    out_cap: 6_000_000,
  });

  // Card 1 running: each stage word (round 1 and 3 for the ask stage).
  const stageScenarios: Scenario[] = (
    [
      ["run-prepare", "prepare", null, "training.stage.prepare"],
      ["run-ask-1", "ask", 1, null],
      ["run-ask-3", "ask", 3, null],
      ["run-check", "check", null, "training.stage.check"],
      ["run-save", "save", null, "training.stage.save"],
      ["run-final", "final", null, "training.stage.final"],
    ] as [string, string, number | null, StringKey | null][]
  ).map(([name, stage, round, key]) => ({
    name,
    answers: trainingAnswers(
      trainState({ running_job: "learning", run: trainRun({ stage, round }) }),
    ),
    cells: {
      "TR.stage":
        key !== null
          ? key
          : { key: "training.stage.ask" as StringKey, params: { n: round as number } },
    },
  }));

  // The refusals (S54): each code plus an unknown one, days_remaining 1 and 5.
  const refusalScenarios: Scenario[] = (
    [
      ["refuse-no-endpoint", "no_endpoint", undefined, "training.refused.no_endpoint"],
      ["refuse-no-consent", "no_consent", undefined, "training.refused.no_consent"],
      ["refuse-insufficient-1", "insufficient_data", 1, null],
      ["refuse-insufficient-5", "insufficient_data", 5, null],
      ["refuse-already-running", "already_running", undefined, "training.refused.already_running"],
      ["refuse-cap", "cap_reached", undefined, "training.refused.cap_reached"],
      ["refuse-unknown", "mystery", undefined, null],
      ["refuse-xss", XSS_NAME, undefined, null],
    ] as [string, string, number | undefined, StringKey | null][]
  ).map(([name, code, days, key]) => {
    let cells: Record<string, CellProbe>;
    if (key !== null) {
      cells = { "TR.refused": key };
    } else if (code === "insufficient_data") {
      cells = {
        "TR.refused": {
          key: (days === 1
            ? "training.refused.insufficient_data.one"
            : "training.refused.insufficient_data.other") as StringKey,
          params: { n: days as number },
        },
      };
    } else {
      cells = {
        "TR.refused": { key: "training.refused.unknown" as StringKey, params: { code } },
      };
    }
    return {
      name,
      answers: trainingAnswers(trainState(), [], {
        start: days === undefined ? { code } : { code, days_remaining: days },
      }),
      steps: startClick,
      cells,
    };
  });

  const scenarios: Scenario[] = [
    // The page states (S59).
    {
      name: "loading",
      answers: trainingAnswers(trainState(), [], { read: "held" }),
      cells: { "TR.loading": "common.loading" },
    },
    {
      name: "error",
      answers: trainingAnswers(trainState(), [], { read: "error" }),
      cells: { "TR.err": "training.error.heading" },
    },
    {
      name: "not-loaded",
      answers: trainingAnswers(trainState(), [], { read: "not_loaded" }),
      cells: { "TR.nl": "error.not_loaded" },
    },
    {
      name: "forbidden",
      answers: trainingAnswers(trainState(), [], { read: "forbidden" }),
      cells: { "TR.fb": "training.forbidden.body" },
    },
    {
      name: "offline",
      answers: trainingAnswers(trainState()),
      offline: true,
      cells: { "TR.offline.idle": "training.status.idle" },
    },
    // Card 1 idle (S53).
    {
      name: "idle-weekly",
      answers: trainingAnswers(trainState()),
      cells: { "TR.idle": "training.status.idle", "TR.next.on": "training.row.next" },
    },
    {
      name: "idle-off",
      answers: trainingAnswers(trainState({ schedule: { on: false, next_ms: null } })),
      cells: { "TR.next.off": "training.next.off" },
    },
    {
      name: "idle-near-caps",
      answers: trainingAnswers(trainState({ month: bigMonth })),
      cells: { "TR.idle.near": "training.status.idle" },
    },
    {
      name: "idle-at-caps",
      answers: trainingAnswers(
        trainState({ month: trainMonth({ in_tokens: 600_000, out_tokens: 600_000 }) }),
      ),
      cells: { "TR.idle.at": "training.status.idle" },
    },
    ...stageScenarios,
    {
      name: "run-big",
      answers: trainingAnswers(
        trainState({
          running_job: "learning",
          run: trainRun({ in_tokens: 1_234_567, out_tokens: 2_345_678, in_cap: 6_000_000, out_cap: 6_000_000 }),
        }),
      ),
      cells: { "TR.big": "training.stage.prepare" },
    },
    // Cancelling (S53): a real cancel and the D-37 armed cancel.
    {
      name: "cancelling",
      answers: trainingAnswers(trainState({ running_job: "learning", cancelling: true, run: trainRun() })),
      cells: { "TR.cancelling": "training.status.cancelling" },
    },
    {
      name: "armed-cancel",
      answers: trainingAnswers(trainState({ cancelling: true })),
      cells: { "TR.armed": "training.status.cancelling" },
    },
    // The busy slot (D-18): every holder plus an unknown one.
    ...(
      [
        ["busy-backfill", "backfill", "training.busy.backfill"],
        ["busy-bundle", "bundle", "training.busy.bundle"],
        ["busy-validation", "validation", "training.busy.validation"],
        ["busy-refit", "refit", "training.busy.refit"],
        ["busy-rescore", "rescore", "training.busy.rescore"],
        ["busy-evidence", "evidence", "training.busy.evidence"],
        ["busy-unknown", "mystery", "training.busy.unknown"],
      ] as [string, string, StringKey][]
    ).map(([name, job, key]) => ({
      name,
      answers: trainingAnswers(trainState({ running_job: job })),
      cells: { "TR.busy": key },
    })),
    ...refusalScenarios,
    // The Start in flight (S53).
    {
      name: "start-pending",
      answers: trainingAnswers(trainState(), [], { start: "held" }),
      steps: startClick,
      cells: { "TR.start.pending": "training.start.pending" },
    },
    // The Cancel dialog (S55): open, in flight and with an error.
    {
      name: "cancel-open",
      answers: trainingAnswers(running),
      steps: cancelOpen,
      cells: { "TR.cancel.title": "training.cancel.title" },
    },
    {
      name: "cancel-flight",
      answers: trainingAnswers(running, [], { cancel: "held" }),
      steps: cancelSubmit,
      cells: { "TR.cancel.pending": "training.cancel.pending" },
    },
    {
      name: "cancel-error",
      answers: trainingAnswers(running, [], { cancel: "error" }),
      steps: cancelSubmit,
      cells: {
        "TR.cancel.error": { key: "training.cancel.error" as StringKey, params: { code: "unknown" } },
      },
    },
    // The last-run card and the history (S56, S58).
    {
      name: "no-history",
      answers: trainingAnswers(trainState(), []),
      cells: { "TR.last.empty": "training.last.empty" },
    },
    {
      name: "one-run",
      answers: trainingAnswers(trainState(), [trainRecord()]),
      cells: { "TR.last.heading": "training.last.heading" },
    },
    {
      name: "twenty-runs",
      answers: trainingAnswers(trainState(), trainingMixedRuns()),
      cells: { "TR.history.heading": "training.history.heading" },
    },
    {
      name: "interrupted-null",
      answers: trainingAnswers(trainState(), [
        trainRecord({ ended_ms: null, in_tokens: null, out_tokens: null, candidates: null, cost: null }),
      ]),
      cells: { "TR.na": "common.na" },
    },
    {
      name: "history-error",
      answers: trainingAnswers(trainState(), [], { history: "error" }),
      cells: { "TR.history.error": "training.history.error" },
    },
    // The validation card (S57): each report state and the failures.
    {
      name: "val-none",
      answers: trainingAnswers(withValidation(), [], { report: reportOf("none") }),
      cells: { "TR.val.none": "training.validation.none" },
    },
    {
      name: "val-refused",
      answers: trainingAnswers(withValidation(), [], {
        report: reportOf("refused", { reason: "no_shadow_set" }),
      }),
      cells: { "TR.val.chip": "report.state.refused" },
    },
    {
      name: "val-not-passed",
      answers: trainingAnswers(withValidation(), [], {
        report: reportOf("not_passed", { measured: 3 }),
      }),
      cells: { "TR.val.chip": "report.state.not_passed" },
    },
    {
      name: "val-passed",
      answers: trainingAnswers(withValidation(), [], {
        report: reportOf("passed", { measured: 12, passed: 10 }),
      }),
      cells: { "TR.val.chip": "report.state.passed" },
    },
    {
      name: "val-failed-kept",
      answers: trainingAnswers(withValidation({ validation: { last_failure: failure } }), [], {
        report: reportOf("passed", { measured: 12, passed: 10 }),
      }),
      cells: { "TR.val.chip": "training.validation.chip.failed" },
    },
    {
      name: "val-failed-nokeep",
      answers: trainingAnswers(withValidation({ validation: { last_failure: failure } }), [], {
        report: reportOf("none"),
      }),
      cells: {
        "TR.val.fail": {
          key: "training.validation.failed_nokeep" as StringKey,
          params: { code: failure.code },
        },
      },
    },
    {
      name: "val-failed-nokeptime",
      answers: trainingAnswers(withValidation({ validation: { last_failure: failure } }), [], {
        report: reportOf("passed", { generated_ms: null, measured: 12, passed: 10 }),
      }),
      cells: { "TR.val.chip": "training.validation.chip.failed" },
    },
    {
      name: "val-read-error",
      answers: trainingAnswers(withValidation(), [], { report: "error" }),
      cells: { "TR.val.readerr": "training.validation.read_error" },
    },
    {
      name: "val-run-pending",
      answers: trainingAnswers(withValidation(), [], { runValidation: "held" }),
      steps: runValidationClick,
      cells: { "TR.val.pending": "training.validation.pending" },
    },
    {
      name: "val-run-refused",
      answers: trainingAnswers(withValidation(), [], { runValidation: "already_running" }),
      steps: runValidationClick,
      cells: { "TR.val.refused": "training.refused.already_running" },
    },
    {
      name: "val-run-error",
      answers: trainingAnswers(withValidation(), [], { runValidation: "error" }),
      steps: runValidationClick,
      cells: {
        "TR.val.err": { key: "error.generic" as StringKey, params: { code: "unknown" } },
      },
    },
  ];
  // A scenario that clicks settles for 300 ms so no probe reads a frame inside a
  // control's 120 ms background fade.
  return scenarios.map((scenario) =>
    scenario.steps !== undefined ? { ...scenario, settle: scenario.settle ?? 300 } : scenario,
  );
}

// --- Plan 21-05: the Resembles surface (UI-SPEC S60-S63, matrix 116-126) -------
// One Review candidate per scenario; the surface `open` selects the first row so
// the detail shows its S61 block. Each scenario carries its own `answers()` so
// both hint dialogs can open from the shipped data (`session.devices` comes from
// `devices/list`, the Merge button's visibility from `review/list.merge_targets`).

/** A resemblance hint object, with optional overrides. */
function rsHints(over: {
  uuid?: string;
  device?: string | null;
  this?: { step_w: number | null; dur_s: number | null };
  other?: { step_w: number | null; dur_s: number | null };
} = {}): NonNullable<CandidateRow["resembles"]> {
  return {
    uuid: over.uuid ?? RS_UUID,
    device: over.device === undefined ? RS_DEVICE : over.device,
    this: over.this ?? { step_w: 850, dur_s: 720 },
    other: over.other ?? { step_w: 900, dur_s: 780 },
  };
}

/** A switched Review row carrying a resemblance hint, with optional overrides. */
function resemblesRow(over: Partial<CandidateRow> = {}): CandidateRow {
  return {
    ...ROW,
    name: "Kettle",
    kind: "switched",
    overlaps: null,
    resembles: rsHints(),
    ...over,
  };
}

/** The S26 merge target for the hinted device. */
function resemblesTarget(uuid = RS_UUID, name: string | null = RS_DEVICE): MergeTarget {
  return {
    uuid,
    name,
    unvalidated: false,
    via: "class_holdout",
    merge_pending: false,
    expect_v: 1,
  };
}

/** The standard `resembles` answers: the hinted row, its device in the picker
 *  list, and the merge target that turns the Merge button on. */
function resemblesAnswers(opts: {
  row?: CandidateRow;
  mergeTargets?: MergeTarget[];
  devices?: DeviceRow[];
} = {}): () => Record<string, unknown> {
  const row = opts.row ?? resemblesRow();
  const mergeTargets = opts.mergeTargets ?? [resemblesTarget()];
  const devices = opts.devices ?? [devRow({ uuid: RS_UUID, name: RS_DEVICE })];
  return () => ({
    "powerguesser/info": { api_version: 1, bundle_hash: null },
    "powerguesser/review/list": {
      candidates: [row],
      total: 1,
      truncated: false,
      orphan_count: 0,
      merge_targets: mergeTargets,
      merge_hidden_n: 0,
    },
    "powerguesser/review/candidate": { candidate: row, evidence: devEvidence() },
    "powerguesser/devices/list": { devices, total: devices.length },
    // The detail answers for the requested uuid, so a below-fold scenario that
    // asks for the hinted device is consistent with it being last in `devices`
    // (IN-05); a request with no matching row falls back to the first.
    "powerguesser/devices/detail": (msg: Record<string, unknown>) =>
      devDetail(devices.find((row) => row.uuid === String(msg.uuid ?? "")) ?? devices[0] ?? devRow()),
    "powerguesser/devices/report": reportOf("passed"),
    "powerguesser/traces": () => ({ state: "ready", traces: [] }),
  });
}

/** The nine cell probes of a hinted cell (the row chip, the detail chip, the
 *  title, the table, the note and the two buttons). The chip and button keys
 *  differ per scenario (a known name, an unknown name, or the combined wording). */
function rsCells(opts: {
  chip: StringKey;
  chipParams?: Record<string, ProbeParam>;
  compare: StringKey;
  compareParams?: Record<string, ProbeParam>;
  merge?: { key: StringKey; params?: Record<string, ProbeParam> };
}): Record<string, CellProbe> {
  const chip: CellProbe = opts.chipParams
    ? { key: opts.chip, params: opts.chipParams }
    : opts.chip;
  const cells: Record<string, CellProbe> = {
    "S60.row-chip": chip,
    "S60.detail-chip": chip,
    "S61.title": chip,
    "S61.col-this": "resembles.col_this",
    "S61.row-step": "profile.step",
    "S61.row-duration": "profile.duration",
    "S61.note": "resembles.note",
    "S61.compare": opts.compareParams
      ? { key: opts.compare, params: opts.compareParams }
      : opts.compare,
  };
  if (opts.merge) {
    cells["S61.merge"] = opts.merge.params
      ? { key: opts.merge.key, params: opts.merge.params }
      : opts.merge.key;
  }
  return cells;
}

/** The known-name cell probes (the base hinted state, with the Merge button). */
function rsKnownCells(merge = true): Record<string, CellProbe> {
  return rsCells({
    chip: "chip.resembles",
    chipParams: { device: RS_DEVICE },
    compare: "resembles.compare",
    compareParams: { device: RS_DEVICE },
    merge: merge ? { key: "resembles.merge", params: { device: RS_DEVICE } } : undefined,
  });
}

/** The Resembles scenarios (a function, so the registry above calls it at
 *  import). Covers every UI-SPEC fixture state and matrix item 116-126; each
 *  scenario declares at least one cell, and the union across them is the nine
 *  `rsCells` probes (audit.mjs MIN_CELLS = 9). */
function resemblesScenarios(): Scenario[] {
  const OTHER_UUID = "dev-other-0002";
  const LONG_NAME = "x".repeat(40);
  /** The wait a dialog scenario that pre-checks a row needs before the probes:
   *  the submit flips from its `aria-disabled` fill to the filled accent, and
   *  `pg-button` fades that fill over 120 ms (the `Scenario.settle` rule the
   *  write scenarios follow). Without it the contrast probe can read a frame
   *  mid-fade and report the filled submit as `contrast 1.00`. */
  const DIALOG_SETTLE = 400;
  const compareClick: ClickSpec[] = [
    { tag: "pg-button", key: "resembles.compare", params: { device: RS_DEVICE } },
  ];
  const mergeClick: ClickSpec[] = [
    { tag: "pg-button", key: "resembles.merge", params: { device: RS_DEVICE } },
  ];
  const keyboardCompare: ClickSpec[] = [
    { tag: "pg-button", key: "resembles.compare", params: { device: RS_DEVICE }, press: "Enter" },
  ];
  // The shipped "Merge into device." button: with the hinted device absent from
  // merge_targets the hint's Merge button is not rendered (canMerge is false), so
  // the shipped opener is the one to prove "nothing preselected" (matrix 122).
  const shippedMergeClick: ClickSpec[] = [{ tag: "pg-button", key: "action.merge_device" }];
  const otherDevices = (n: number, withTarget: boolean): DeviceRow[] => {
    const list = Array.from({ length: n }, (_, i) =>
      devRow({ uuid: `dev-other-${i}`, name: `Device ${i}` }),
    );
    return withTarget ? [devRow({ uuid: RS_UUID, name: RS_DEVICE }), ...list] : list;
  };
  const otherTargets = (n: number, withTarget: boolean): MergeTarget[] => {
    const list = Array.from({ length: n }, (_, i) => resemblesTarget(`dev-other-${i}`, `Device ${i}`));
    return withTarget ? [resemblesTarget(), ...list] : list;
  };

  return [
    // --- A lone Resembles chip, no overlaps (S60) -----------------------------
    {
      name: "hint-resembles",
      answers: resemblesAnswers(),
      cells: rsKnownCells(),
    },
    // A second Overlaps device: two chips, Resembles first.
    {
      name: "hint-two-devices",
      answers: resemblesAnswers({
        row: resemblesRow({
          overlaps: { device: "Oven", uuid: OTHER_UUID },
        }),
      }),
      cells: rsKnownCells(),
    },
    // The same device in overlaps and resembles: one combined chip.
    {
      name: "hint-combined",
      answers: resemblesAnswers({
        row: resemblesRow({ overlaps: { device: RS_DEVICE, uuid: RS_UUID } }),
      }),
      cells: rsCells({
        chip: "chip.resembles_overlaps",
        chipParams: { device: RS_DEVICE },
        compare: "resembles.compare",
        compareParams: { device: RS_DEVICE },
        merge: { key: "resembles.merge", params: { device: RS_DEVICE } },
      }),
    },
    // An overlaps with a null uuid never combines: two chips.
    {
      name: "hint-overlaps-null-uuid",
      answers: resemblesAnswers({
        row: resemblesRow({ overlaps: { device: "Oven", uuid: null } }),
      }),
      cells: rsKnownCells(),
    },
    // An unknown device name: the `_unknown` chip and button keys.
    {
      name: "hint-unknown",
      answers: resemblesAnswers({ row: resemblesRow({ resembles: rsHints({ device: null }) }) }),
      cells: rsCells({
        chip: "chip.resembles_unknown",
        compare: "resembles.compare_unknown",
        merge: { key: "resembles.merge_unknown" },
      }),
    },
    // An unknown name combined with the same device.
    {
      name: "hint-unknown-combined",
      answers: resemblesAnswers({
        row: resemblesRow({
          resembles: rsHints({ device: null }),
          overlaps: { device: null, uuid: RS_UUID },
        }),
      }),
      cells: rsCells({
        chip: "chip.resembles_overlaps_unknown",
        compare: "resembles.compare_unknown",
        merge: { key: "resembles.merge_unknown" },
      }),
    },
    // An unknown name next to a different overlaps device.
    {
      name: "hint-unknown-two",
      answers: resemblesAnswers({
        row: resemblesRow({
          resembles: rsHints({ device: null }),
          overlaps: { device: null, uuid: OTHER_UUID },
        }),
      }),
      cells: rsCells({
        chip: "chip.resembles_unknown",
        compare: "resembles.compare_unknown",
        merge: { key: "resembles.merge_unknown" },
      }),
    },
    // A 40-character unbroken name breaks anywhere (S60, matrix 117).
    {
      name: "hint-long-name",
      answers: resemblesAnswers({
        row: resemblesRow({ resembles: rsHints({ device: LONG_NAME }) }),
      }),
      cells: rsCells({
        chip: "chip.resembles",
        chipParams: { device: LONG_NAME },
        compare: "resembles.compare",
        compareParams: { device: LONG_NAME },
        merge: { key: "resembles.merge", params: { device: LONG_NAME } },
      }),
    },
    // The Phase 10 XSS name in resembles.device renders as text (T-21-14).
    {
      name: "hint-xss-name",
      answers: resemblesAnswers({
        row: resemblesRow({ resembles: rsHints({ device: XSS_NAME }) }),
      }),
      cells: rsCells({
        chip: "chip.resembles",
        chipParams: { device: XSS_NAME },
        compare: "resembles.compare",
        compareParams: { device: XSS_NAME },
      }),
    },
    // Null figures on both sides print common.na (S61).
    {
      name: "hint-null-figures",
      answers: resemblesAnswers({
        row: resemblesRow({
          resembles: rsHints({
            this: { step_w: null, dur_s: null },
            other: { step_w: null, dur_s: null },
          }),
        }),
      }),
      cells: { ...rsKnownCells(), "S61.na": "common.na" },
    },
    // A 4-digit step and a 1 h 25 min duration (matrix 120).
    {
      name: "hint-figures-large",
      answers: resemblesAnswers({
        row: resemblesRow({
          resembles: rsHints({
            this: { step_w: 1200, dur_s: 5100 },
            other: { step_w: 1100, dur_s: 60 },
          }),
        }),
      }),
      cells: rsKnownCells(),
    },
    // A merge_targets list without the hinted uuid hides the Merge button.
    {
      name: "hint-no-merge",
      answers: resemblesAnswers({
        mergeTargets: [resemblesTarget(OTHER_UUID, "Oven")],
      }),
      cells: rsKnownCells(false),
    },
    // A row with a merge_outcome and a hint keeps both (S30 + S61). Named so it
    // does not read as a `hint-merge-*` dialog scenario: every `hint-compare-*` /
    // `hint-merge-*` scenario opens its dialog from the hint, so audit.ts fails a
    // shut dialog for them (matrix 122).
    {
      name: "hint-with-outcome",
      answers: resemblesAnswers({
        row: resemblesRow({
          merge_outcome: {
            reason: "dismissed",
            at_ms: Date.UTC(2026, 11, 14, 9, 0),
            current_S: 0.5,
            new_S: 0.53,
            target_name: "Kettle",
          },
        }),
      }),
      cells: rsKnownCells(),
    },
    // A switched row with no hint: nothing renders (E2 empty).
    {
      name: "nohint-switched",
      answers: resemblesAnswers({
        row: { ...ROW, name: "Kettle", kind: "switched", overlaps: null, resembles: null },
        mergeTargets: [],
      }),
      cells: { "S61.none": "action.compare" },
    },
    // A program row with no hint.
    {
      name: "nohint-program",
      answers: resemblesAnswers({
        row: { ...ROW, name: "Kettle", kind: "program", overlaps: null, resembles: null },
        mergeTargets: [],
      }),
      cells: { "S61.none": "action.compare" },
    },
    // --- The two dialogs opened from the hint (S62, matrix 122) --------------
    // The scenarios that pre-check a row settle past the submit's fill fade
    // (DIALOG_SETTLE above).
    // Compare, the device at the top of the list.
    {
      name: "hint-compare-top",
      answers: resemblesAnswers({ devices: otherDevices(3, true) }),
      steps: compareClick,
      settle: DIALOG_SETTLE,
      cells: { "S62.compare.cta": "compare.cta" },
    },
    // Compare, the device below the 8-row fold.
    {
      name: "hint-compare-below-fold",
      answers: resemblesAnswers({ devices: [...otherDevices(11, false), devRow({ uuid: RS_UUID, name: RS_DEVICE })] }),
      steps: compareClick,
      settle: DIALOG_SETTLE,
      cells: { "S62.compare.cta": "compare.cta" },
    },
    // Compare, the device absent from the list: nothing preselected, so the
    // submit never leaves its disabled fill and no settle is needed.
    {
      name: "hint-compare-absent",
      answers: resemblesAnswers({ devices: otherDevices(3, false) }),
      steps: compareClick,
      cells: { "S62.compare.cta": "compare.cta" },
    },
    // Merge-into-device, the device at the top of the list.
    {
      name: "hint-merge-top",
      answers: resemblesAnswers({ mergeTargets: otherTargets(3, true) }),
      steps: mergeClick,
      settle: DIALOG_SETTLE,
      cells: { "S62.merge.cta": "mrg.cand.cta" },
    },
    // Merge-into-device, the device below the 8-row fold.
    {
      name: "hint-merge-below-fold",
      answers: resemblesAnswers({ mergeTargets: [...otherTargets(11, false), resemblesTarget()] }),
      steps: mergeClick,
      settle: DIALOG_SETTLE,
      cells: { "S62.merge.cta": "mrg.cand.cta" },
    },
    // The shipped "Merge into device." with the hinted device absent from the
    // list: the hint's Merge button is gone and the picker opens unchecked.
    {
      name: "hint-merge-shipped",
      answers: resemblesAnswers({ mergeTargets: otherTargets(3, false) }),
      steps: shippedMergeClick,
      cells: { "S62.merge.cta": "mrg.cand.cta" },
    },
    // The Compare dialog opened by keyboard (Enter on the hint button).
    {
      name: "hint-compare-keyboard",
      answers: resemblesAnswers({ devices: otherDevices(3, true) }),
      steps: keyboardCompare,
      settle: DIALOG_SETTLE,
      cells: { "S62.compare.cta": "compare.cta" },
    },
  ];
}
