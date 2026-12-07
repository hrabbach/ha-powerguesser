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
  BelowMin,
  CandidateRow,
  CaptureOpen,
  CaptureStateAnswer,
  CaptureTargets,
  CaptureView,
  CompareAnswer,
  CompareSide,
  CompareTrace,
  DeviceDetail,
  DeviceDrift,
  DeviceProposal,
  DeviceRow,
  DeviceValidation,
  DismissedRun,
  HomeAssistant,
  MergeOutcome,
  MergeUndo,
  PreviewView,
  ReportView,
  ResidualAnswer,
  RunTrace,
  Trace,
  TracesAnswer,
} from "../src/lib/api.ts";
import type { StringKey } from "../src/i18n/en.ts";
import { previewKey } from "../src/lib/capture-view.ts";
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
}

/** A UI-SPEC cell probe: an i18n key, or a key with the parameters that resolve
 *  its placeholders (`occ.section` with `{n}`). A bare key is resolved with no
 *  parameters, so a cell that names a parameterised string must carry the
 *  values the DOM renders. */
export type CellProbe =
  | StringKey
  | { key: StringKey; params: Record<string, string | number> };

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

const BASE_MS = 1_764_000_000_000;
const HOUR = 3_600_000;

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