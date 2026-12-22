// Row 21 flash-probe scope guards (UI-SPEC Verification Matrix row 21).
//
// The probe must flag a running animation or transition on chart nodes — the
// SVG trees of the trace, residual and compare charts, the heatmap, the traces
// grid and the window-selection band — and must NOT flag controls with
// legitimate state transitions (the 120 ms pg-button background fade is what
// sent the capture surface's s6-target-gone scenario red non-deterministically).
//
// flashReasons runs on plain objects here: the probe only reads namespaceURI,
// tagName, parentElement, getRootNode() and getAnimations(), so no DOM is
// needed (its shadow jump is duck-typed for exactly this reason).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { evidenceHostOf, flashReasons, textExcept } from "../dev/audit.ts";
import { surfaces } from "../dev/fixtures.ts";
import type {
  DeviceVersion,
  LearningState,
  LlmSettingsState,
  PhaseCheckState,
  PhaseSettingsState,
  SessionsState,
} from "../src/lib/api.ts";

const XHTML = "http://www.w3.org/1999/xhtml";
const SVG = "http://www.w3.org/2000/svg";

interface FakeSpec {
  tag: string;
  ns?: string;
  parent?: Element | null;
  rootHost?: Element | null;
  animations?: number;
}

/** A minimal Element stand-in: only the surface flashReasons reads. */
function fakeEl(spec: FakeSpec): Element {
  const node = {
    tagName: spec.tag,
    namespaceURI: spec.ns ?? XHTML,
    parentElement: spec.parent ?? null,
    getRootNode() {
      return spec.rootHost ? { host: spec.rootHost } : {};
    },
    getAnimations: () => new Array<unknown>(spec.animations ?? 0),
  };
  return node as unknown as Element;
}

test("a button with a running transition is NOT flagged (s6-target-gone)", () => {
  // The regression: the capture target card's pg-button flips aria-disabled
  // mid-probe, its 120 ms background-color transition runs, and the old probe
  // flagged every HTMLElement. Controls are out of scope.
  const host = fakeEl({
    tag: "PG-BUTTON",
    parent: fakeEl({ tag: "PG-CAPTURE-TARGET" }),
  });
  const button = fakeEl({ tag: "BUTTON", rootHost: host, animations: 1 });
  assert.deepEqual(flashReasons([button]), []);
});

test("a chart node with a running animation IS flagged", () => {
  const chart = fakeEl({ tag: "PG-TRACE-CHART" });
  const path = fakeEl({ tag: "path", ns: SVG, rootHost: chart, animations: 1 });
  assert.deepEqual(flashReasons([path]), ["flash: running animation on <path>"]);
});

test("every row-21 chart host is probed", () => {
  for (const tag of [
    "PG-TRACE-CHART",
    "PG-RESIDUAL-CHART",
    "PG-COMPARE",
    "PG-HEATMAP",
    "PG-TRACES",
    "PG-WINDOW-SELECT",
  ]) {
    const svg = fakeEl({
      tag: "rect",
      ns: SVG,
      rootHost: fakeEl({ tag }),
      animations: 1,
    });
    assert.equal(flashReasons([svg]).length, 1, `${tag} must be in the probe scope`);
  }
});

test("the walk crosses nested shadow roots (band SVG inside the residual chart)", () => {
  const residual = fakeEl({ tag: "PG-RESIDUAL-CHART" });
  const windowSelect = fakeEl({ tag: "PG-WINDOW-SELECT", rootHost: residual });
  const band = fakeEl({ tag: "rect", ns: SVG, rootHost: windowSelect, animations: 1 });
  assert.equal(flashReasons([band]).length, 1);
});

test("an SVG outside the chart hosts (an icon) is NOT flagged", () => {
  const icon = fakeEl({
    tag: "svg",
    ns: SVG,
    rootHost: fakeEl({ tag: "PG-ICON" }),
    animations: 1,
  });
  assert.deepEqual(flashReasons([icon]), []);
});

test("an HTML control inside a chart host is NOT flagged", () => {
  // The window-selection arm toggle is a button inside the residual chart's
  // figure: HTML elements stay out of scope even inside a chart tree.
  const toggle = fakeEl({
    tag: "BUTTON",
    rootHost: fakeEl({ tag: "PG-WINDOW-SELECT" }),
    animations: 1,
  });
  assert.deepEqual(flashReasons([toggle]), []);
});

test("a chart node with no running animation is NOT flagged", () => {
  const path = fakeEl({
    tag: "path",
    ns: SVG,
    rootHost: fakeEl({ tag: "PG-RESIDUAL-CHART" }),
    animations: 0,
  });
  assert.deepEqual(flashReasons([path]), []);
});

test("evidenceHostOf walks across the shadow boundary to pg-evidence (D-09)", () => {
  // pg-heatmap lives inside pg-evidence's shadow root, where Element.closest()
  // stops at the ShadowRoot: the n_runs probe was dead until the walk learned
  // the getRootNode().host jump (review !26).
  const evidence = fakeEl({ tag: "PG-EVIDENCE" });
  const heatmap = fakeEl({ tag: "PG-HEATMAP", rootHost: evidence });
  assert.equal(evidenceHostOf(heatmap), evidence);

  // Nested: a cell inside the heatmap's own shadow root still reaches it.
  const cell = fakeEl({ tag: "TD", rootHost: heatmap });
  assert.equal(evidenceHostOf(cell), evidence);

  // A plain-DOM ancestor chain works too.
  const light = fakeEl({ tag: "PG-EVIDENCE" });
  const wrapper = fakeEl({ tag: "DIV", parent: light });
  const nested = fakeEl({ tag: "PG-HEATMAP", parent: wrapper });
  assert.equal(evidenceHostOf(nested), light);

  // No evidence host above: null, and the probe stays silent.
  const orphan = fakeEl({ tag: "PG-HEATMAP", rootHost: fakeEl({ tag: "PG-TRACES" }) });
  assert.equal(evidenceHostOf(orphan), null);
});

// --- Phase 15 plan 15-05: the back-fill surface pins (D-08, D-18) -----------

const AUDIT_SRC = readFileSync(new URL("../dev/audit.ts", import.meta.url), "utf8");

test("the backfill surface is registered at the UI-SPEC widths (D-18)", () => {
  const surface = surfaces.backfill;
  assert.ok(surface, "the backfill surface is registered in fixtures.ts");
  assert.deepEqual(surface.widths, [
    [360, 740],
    [768, 900],
    [1280, 900],
  ]);
});

test("every backfill scenario is registered with its cell probes (D-18)", () => {
  const names = surfaces.backfill.scenarios.map((s) => s.name);
  for (const want of [
    "no-backfill",
    "running",
    "ready-validated",
    "ready-unvalidated",
    "empty",
    "written",
    "stale",
    "writing",
    "entity-missing",
    "remove-dialog",
    "refused-busy",
  ]) {
    assert.ok(names.includes(want), `the backfill surface has the ${want} scenario`);
  }
  for (const scenario of surfaces.backfill.scenarios) {
    assert.ok(
      Object.keys(scenario.cells).length >= 1,
      `${scenario.name} declares at least one cell probe`,
    );
  }
});

test("rowCheckReasons runs the back-fill checks on the backfill surface (D-08)", () => {
  // backfillSurfaceReasons reads the live DOM (allElements), so it cannot run
  // under node:test; the wiring is pinned from source (the merge surface's
  // precedent): the surface gate reaches the exported check.
  assert.match(AUDIT_SRC, /export function backfillSurfaceReasons\(\): string\[\]/);
  assert.match(
    AUDIT_SRC,
    /surface === "backfill"[\s\S]{0,160}backfillSurfaceReasons\(\)/,
  );
});

// --- Phase 16 plan 16-11: the share surface pins (D-17, UI-SPEC items 58-75) --

const FIXTURES_SRC = readFileSync(new URL("../dev/fixtures.ts", import.meta.url), "utf8");

test("the share surface is registered at the five UI-SPEC widths (D-17)", () => {
  const surface = surfaces.share;
  assert.ok(surface, "the share surface is registered in fixtures.ts");
  // 320 x 640 is the UI-SPEC floor; 640 x 450 is a 1280 x 900 window at 200 %
  // browser zoom (the layout width is the window's CSS width over the zoom).
  assert.deepEqual(surface.widths, [
    [320, 640],
    [360, 740],
    [640, 450],
    [768, 900],
    [1280, 900],
  ]);
  assert.equal(
    FIXTURES_SRC.split("share: {").length - 1,
    1,
    "fixtures.ts defines exactly one share surface",
  );
});

test("every UI-SPEC share fixture state is a scenario with cell probes (D-17)", () => {
  const names = surfaces.share.scenarios.map((s) => s.name);
  for (const want of [
    "loading",
    "read-error",
    "not-loaded",
    "forbidden",
    "empty",
    "none",
    "building-first",
    "building-over-ready",
    "ready-window-off",
    "ready-window-on",
    "stale-consent",
    "stale-category",
    "stale-data",
    "stale-expired",
    "stale-unknown",
    "unknown-0",
    "unknown-1",
    "unknown-3",
    "mixed-sources",
    "unrecognised-category",
    "missing-name-and-runs",
    "missing-figure",
    "unknown-section",
    "refusal-already-running",
    "refusal-too-large",
    "refusal-empty-profile",
    "refusal-build-failed",
    "download-ok",
    "download-404",
    "download-corrupt",
    "copy-clipboard",
    "copy-no-clipboard",
    "xss-names",
    "consent-write",
    "consent-write-fails",
    "category-select",
    "category-confirm",
    "category-conflict",
    "offline",
  ]) {
    assert.ok(names.includes(want), `the share surface has the ${want} scenario`);
  }
  assert.equal(new Set(names).size, names.length, "scenario names are unique");
  for (const scenario of surfaces.share.scenarios) {
    assert.ok(
      Object.keys(scenario.cells).length >= 1,
      `${scenario.name} declares at least one cell probe`,
    );
  }
});

test("rowCheckReasons runs the share checks and the phone layout checks on share (D-17)", () => {
  // shareSurfaceReasons reads the live DOM, so the wiring is pinned from source
  // (the backfillSurfaceReasons precedent): the share gate reaches the exported
  // check, and the share surface joins the phone layout condition so the tab
  // strip height and horizontal scroll checks apply at widths up to 400 px.
  assert.match(AUDIT_SRC, /export function shareSurfaceReasons\(\): string\[\]/);
  assert.match(
    AUDIT_SRC,
    /surface === "share"[\s\S]{0,160}shareSurfaceReasons\(\)/,
  );
  assert.match(
    AUDIT_SRC,
    /surface === "share"[\s\S]{0,200}phoneLayoutReasons\(\)/,
  );
});

// --- Phase 20 plan 20-10: the five-label strip pins (D-36, D-38) --------------

test("phoneLayoutReasons caps the strip at one 48 px row and checks each tab (D-36)", () => {
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function phoneLayoutReasons"));
  assert.match(body, /48\.5/, "the one-row strip cap is 48.5 px (D-36)");
  assert.ok(!body.includes("64.5"), "the old two-line 64.5 px cap is gone (D-36)");
  assert.match(body, /tab label clipped/, "a clipped tab label fails the run (D-36)");
});

test("rowCheckReasons runs the tab strip checks on every strip surface (D-36, D-38)", () => {
  // tabStripReasons reads the live DOM (allElements), so it cannot run under
  // node:test; the wiring is pinned from source: the exported check reaches
  // every surface that also runs phoneLayoutReasons, plus the training surface.
  assert.match(AUDIT_SRC, /export function tabStripReasons\(\): string\[\]/);
  for (const s of ["capture", "compare", "devices", "traces", "share", "training"]) {
    assert.ok(AUDIT_SRC.includes(`surface === "${s}"`), `the strip checks reach ${s}`);
  }
  assert.match(
    AUDIT_SRC,
    /surface === "training"[\s\S]{0,200}phoneLayoutReasons\(\)/,
    "training joins the phone layout condition (D-36)",
  );
  assert.match(
    AUDIT_SRC,
    /surface === "training"[\s\S]{0,200}tabStripReasons\(\)/,
    "training registers the strip check (D-36, D-38)",
  );
});

test("tabStripReasons holds the 648 px breakpoint and the 600-647 px band probe (D-38)", () => {
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function tabStripReasons"));
  assert.match(body, /648/, "the fixed-tab breakpoint is 648 px (D-38)");
  assert.match(body, /595|600/, "the band lower bound (D-38)");
  assert.match(body, /tab band/, "the band-probe reason string (D-38)");
  assert.match(body, /600-647/, "the band-probe range is 600-647 px (D-38)");
});

// --- Phase 20 plan 20-10: the Training surface pins (UI-SPEC S52-S59) ---------

test("the training surface is registered at the five UI-SPEC widths (D-38 band probe)", () => {
  const surface = surfaces.training;
  assert.ok(surface, "the training surface is registered in fixtures.ts");
  // 320 x 640 is the floor; 640 x 450 is a 1280 x 900 window at 200 % zoom and
  // the D-38 band probe.
  assert.deepEqual(surface.widths, [
    [320, 640],
    [360, 740],
    [640, 450],
    [768, 900],
    [1280, 900],
  ]);
  assert.equal(surface.open[0]?.key, "tab.training", "the surface opens the Training tab");
  assert.equal(
    FIXTURES_SRC.split("training: {").length - 1,
    1,
    "fixtures.ts defines exactly one training surface",
  );
});

test("every UI-SPEC training fixture state is a scenario with cell probes", () => {
  const names = surfaces.training.scenarios.map((s) => s.name);
  for (const want of [
    "loading",
    "error",
    "not-loaded",
    "forbidden",
    "offline",
    "idle-weekly",
    "idle-off",
    "idle-near-caps",
    "idle-at-caps",
    "run-prepare",
    "run-ask-1",
    "run-ask-3",
    "run-check",
    "run-save",
    "run-final",
    "run-big",
    "cancelling",
    "armed-cancel",
    "busy-backfill",
    "busy-bundle",
    "busy-validation",
    "busy-refit",
    "busy-rescore",
    "busy-evidence",
    "busy-unknown",
    "refuse-no-endpoint",
    "refuse-no-consent",
    "refuse-insufficient-1",
    "refuse-insufficient-5",
    "refuse-already-running",
    "refuse-cap",
    "refuse-interval-assumed",
    "refuse-unknown",
    "refuse-xss",
    "start-pending",
    "cancel-open",
    "cancel-flight",
    "cancel-error",
    "no-history",
    "one-run",
    "twenty-runs",
    "interrupted-null",
    "history-error",
    "val-none",
    "val-refused",
    "val-not-passed",
    "val-passed",
    "val-failed-kept",
    "val-failed-nokeep",
    "val-failed-nokeptime",
    "val-read-error",
    "val-run-pending",
    "val-run-refused",
    "val-run-error",
  ]) {
    assert.ok(names.includes(want), `the training surface has the ${want} scenario`);
  }
  assert.equal(new Set(names).size, names.length, "scenario names are unique");
  for (const scenario of surfaces.training.scenarios) {
    assert.ok(
      Object.keys(scenario.cells).length >= 1,
      `${scenario.name} declares at least one cell probe`,
    );
  }
});

test("rowCheckReasons runs trainingSurfaceReasons on the training surface (D-36)", () => {
  assert.match(AUDIT_SRC, /export function trainingSurfaceReasons\(\): string\[\]/);
  assert.match(
    AUDIT_SRC,
    /surface === "training"[\s\S]{0,160}trainingSurfaceReasons\(\)/,
    "the training surface reaches the exported check",
  );
});

test("trainingSurfaceReasons measures the card against the layout viewport, not a literal 294 px", () => {
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function trainingSurfaceReasons"));
  assert.match(
    body,
    /document\.documentElement\.clientWidth/,
    "the card width uses the layout viewport",
  );
  assert.ok(!body.includes("294"), "the card width is not a literal 294 px");
});

test("trainingSurfaceReasons checks the host/visible-button geometry, not just the 44 px size (UI-REVIEW #1)", () => {
  // The phantom tap zone was invisible to matrix 95 (which measured the host,
  // not the visible control). The check now compares the pg-button host rect
  // against its inner .btn rect for both Training action controls.
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function trainingSurfaceReasons"));
  assert.match(
    body,
    /\.training-start[\s\S]{0,80}\.training-validation-run/,
    "both Training action controls are measured",
  );
  assert.match(
    body,
    /shadowRoot\?\.querySelector\("\.btn"\)/,
    "the visible .btn inside the host is measured",
  );
  assert.match(body, /phantom tap zone/, "a host/button width mismatch fails the run");
});

test("trainingSurfaceReasons fails an offline busy reason on the write controls (UI-REVIEW #2)", () => {
  // Matrix 110 checked only aria-disabled; offline must also keep the contract's
  // description line (no busy sentence for a job that does not exist).
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function trainingSurfaceReasons"));
  assert.match(
    body,
    /offline, \$\{selector\} shows the busy reason/,
    "an offline control showing the busy reason fails the run",
  );
});

test("trainingSurfaceReasons fails a history cell order that differs from the header order (UI-REVIEW #3)", () => {
  // Matrix 104 counted 7 headers and 7 cells but never their order.
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function trainingSurfaceReasons"));
  assert.match(body, /history cell order/, "a cell/header order mismatch fails the run");
  assert.match(body, /header order/, "the reason names the header order it compares against");
});

test("a cancel fixture answers the next state and the following state read returns it (review OpenCode MEDIUM)", () => {
  // The cancel handler answers a post-cancel state; the following
  // `learning/state` read must return that state, not the stale pre-cancel one,
  // or the scenario keeps showing the run after the dialog has closed.
  const scenario = surfaces.training.scenarios.find((s) => s.name === "cancel-open");
  assert.ok(scenario, "the cancel-open scenario exists");
  const handlers = scenario.answers();
  const cancel = handlers["powerguesser/learning/cancel"] as () => {
    ok: boolean;
    cancelled: boolean;
    requested: boolean;
    state: LearningState;
  };
  const read = handlers["powerguesser/learning/state"] as () => {
    ok: boolean;
    state: LearningState;
  };
  const answer = cancel();
  assert.equal(answer.ok, true, "the cancel answer is ok");
  const after = read();
  assert.equal(after.ok, true, "the state read is ok");
  assert.deepEqual(after.state, answer.state, "the read returns the cancel's own state");
  assert.equal(after.state.running_job, null, "the run is gone after the cancel");
  assert.equal(after.state.cancelling, true, "and the answered cancel state is shown");
});

test("the share fixtures keep the download answers inside the scenario (D-09)", () => {
  // The dev page's fetchWithAuth answers from the active scenario: a 200 with a
  // Blob, a 404 {code: not_found} and a 409 {code: export_corrupt}.
  const MAIN_SRC = readFileSync(new URL("../dev/main.ts", import.meta.url), "utf8");
  assert.match(MAIN_SRC, /fetchWithAuth[\s\S]{0,400}activeAnswers/);
  assert.match(FIXTURES_SRC, /export_corrupt/);
  assert.match(FIXTURES_SRC, /not_found/);
});

// --- Phase 17 plan 17-11: the upload surface pins (UI-SPEC matrix 76-92) ------

/** The fixture states of the UI-SPEC Verification Matrix lead paragraph, by the
 *  scenario names `frontend/dev/fixtures.ts` gives them (two of them are the
 *  Phase 16 scenarios `forbidden` and `offline`). A fixture dropped from the
 *  registry fails here instead of silently shrinking the matrix (review 8d880fc). */
const UPLOAD_MATRIX_FIXTURES = [
  // upload off with a non-empty profile; consent on; consent on with the window on
  "up-off-profile",
  "up-on",
  "up-on-window",
  // renewal needed: each code alone, all four together, an unknown code
  "up-renewal-endpoint",
  "up-renewal-schema",
  "up-renewal-text",
  "up-renewal-scope",
  "up-renewal-all",
  "up-renewal-unknown",
  // an empty profile with and without a consent; forbidden; offline
  "up-empty-consent",
  "up-empty-no-consent",
  "forbidden",
  "offline",
  "up-offline",
  // a consent write in flight; a withdraw in flight; consent_mismatch
  "up-consent-pending",
  "up-withdraw-pending",
  "up-consent-mismatch",
  // the Phase 10 XSS name in the host slot and a hostile sharing ID
  "up-xss",
  // consent on with the preview: none, building, stale, ready-not-uploaded, ready-uploaded
  "up-preview-none",
  "up-preview-building",
  "up-preview-stale",
  "up-preview-ready",
  "up-preview-uploaded",
  // an upload in flight
  "up-in-flight",
  // each upload outcome: ok, failed, rejected, deferred (schedule on and off),
  // skipped_unchanged, an unknown code, stale_build, consent_required, upload_busy
  "up-now-ok",
  "up-now-failed",
  "up-now-rejected",
  "up-now-deferred",
  "up-outcome-failed",
  "up-outcome-rejected",
  "up-outcome-deferred-on",
  "up-outcome-deferred-off",
  "up-outcome-skipped",
  "up-outcome-unknown",
  "up-refused-stale",
  "up-refused-consent",
  "up-refused-busy",
  // the schedule on and off, and the writes that turn it
  "up-schedule-on",
  "up-schedule-toggle-on",
  "up-schedule-toggle-off",
  "up-schedule-fails",
  // a status with no attempt, with 1 and with 3 failures, and with missing figures
  "up-status-no-attempt",
  "up-status-3-failures",
  "up-status-missing",
  // the consent, re-consent, withdrawal and window flows
  "up-consent-ok",
  "up-reconsent",
  "up-withdraw-ok",
  "up-window-pause",
] as const;

test("test_upload_matrix_fixtures_exist: the share surface has every UI-SPEC upload fixture (review 8d880fc)", () => {
  const names = surfaces.share.scenarios.map((s) => s.name);
  for (const want of UPLOAD_MATRIX_FIXTURES) {
    assert.ok(names.includes(want), `the share surface has the ${want} scenario`);
  }
  assert.equal(new Set(names).size, names.length, "scenario names are unique");
  for (const scenario of surfaces.share.scenarios.filter((s) => s.name.startsWith("up-"))) {
    assert.ok(
      Object.keys(scenario.cells).length >= 1,
      `${scenario.name} declares at least one cell probe`,
    );
  }
});

test("rowCheckReasons runs the upload checks on the share surface (matrix 76-92)", () => {
  // uploadSurfaceReasons reads the live DOM, so the wiring is pinned from source.
  assert.match(AUDIT_SRC, /export function uploadSurfaceReasons\(\): string\[\]/);
  assert.match(
    AUDIT_SRC,
    /surface === "share"[\s\S]{0,260}uploadSurfaceReasons\(\)/,
  );
});

test("the share audit measures both new cards in the width, mark and offline probes (review 8d880fc)", () => {
  // The card-width list names the data-use and upload cards.
  assert.match(AUDIT_SRC, /"PG-SHARE-PRIVACY-CARD",\s*"PG-SHARE-UPLOAD-CARD",\s*\]\.flatMap/);
  // The 3:1 mark probe also walks card 6's checkboxes (the tick and the schedule).
  assert.match(
    AUDIT_SRC,
    /hostOf\("PG-SHARE-UPLOAD-CARD"\)[\s\S]{0,200}input\[type=checkbox\][\s\S]{0,700}< 3\.0 - 0\.01/,
  );
  // The offline scenarios require every card 6 write control to be aria-disabled.
  assert.match(AUDIT_SRC, /scenario === "offline" \|\| scenario === "up-offline"/);
  assert.match(AUDIT_SRC, /input\.tick, input\.schedule/);
});

test("the stale-SHA check skips only card 6's subtree (review 8d880fc)", () => {
  assert.match(
    AUDIT_SRC,
    /textExcept\(document\.documentElement, "PG-SHARE-UPLOAD-CARD"\)[\s\S]{0,200}the old SHA is still visible/,
  );
  // The check no longer reads the whole page text.
  assert.ok(
    !/const page = nodeText\(document\.documentElement\);\s*if \(page\.includes\(sha\)/.test(AUDIT_SRC),
    "the stale-SHA check does not read the page text with the upload card included",
  );
});

/** A minimal DOM node stand-in: only what `nodeText` / `textExcept` read. */
interface FakeNode {
  nodeType: number;
  tagName?: string;
  textContent?: string;
  childNodes: FakeNode[] & { forEach(cb: (n: FakeNode) => void): void };
  shadowRoot?: FakeNode | null;
}

function fakeText(text: string): FakeNode {
  return { nodeType: 3, textContent: text, childNodes: [] as unknown as FakeNode["childNodes"] };
}

function fakeNode(tag: string, children: FakeNode[], shadow: FakeNode | null = null): FakeNode {
  return {
    nodeType: 1,
    tagName: tag,
    childNodes: children as unknown as FakeNode["childNodes"],
    shadowRoot: shadow,
  };
}

test("textExcept reads the page text without the skipped card's subtree (review 8d880fc)", () => {
  const holder = globalThis as unknown as { Node?: { TEXT_NODE: number; ELEMENT_NODE: number } };
  const before = holder.Node;
  holder.Node = { TEXT_NODE: 3, ELEMENT_NODE: 1 };
  try {
    const upload = fakeNode(
      "PG-SHARE-UPLOAD-CARD",
      [],
      fakeNode("#shadow", [fakeText("Last upload 0123abcd")]),
    );
    const preview = fakeNode("PG-SHARE-PREVIEW-CARD", [], fakeNode("#shadow", [fakeText("SHA 0123abcd")]));
    const page = fakeNode("HTML", [fakeText("intro "), preview, upload]);
    const skipped = textExcept(page as unknown as Node, "PG-SHARE-UPLOAD-CARD");
    assert.ok(!skipped.includes("Last upload"), "card 6's text is skipped");
    assert.ok(skipped.includes("SHA 0123abcd"), "the preview card is still read");
    assert.ok(skipped.includes("intro"), "the rest of the page is still read");
    const all = textExcept(page as unknown as Node, "NO-SUCH-CARD");
    assert.ok(all.includes("Last upload 0123abcd"), "with no skipped tag everything is read");
  } finally {
    holder.Node = before;
  }
});

// --- Phase 21 plan 21-05: the Resembles surface pins (UI-SPEC S60-S63, --------
// matrix 116-126) ------------------------------------------------------------

test("the resembles surface is registered at the five UI-SPEC widths (OQ15)", () => {
  const surface = surfaces.resembles;
  assert.ok(surface, "the resembles surface is registered in fixtures.ts");
  // 320 x 640 is the floor; 640 x 450 is a 1280 x 900 window at 200 % zoom (OQ15).
  assert.deepEqual(surface.widths, [
    [320, 640],
    [360, 740],
    [640, 450],
    [768, 900],
    [1280, 900],
  ]);
  assert.equal(surface.open[0]?.tag, "pg-candidate-row", "the surface opens a candidate row");
  assert.equal(
    FIXTURES_SRC.split("\n  resembles: {").length - 1,
    1,
    "fixtures.ts defines exactly one resembles surface",
  );
});

test("the resembles surface declares at least nine distinct cells across its scenarios (MIN_CELLS)", () => {
  const surface = surfaces.resembles;
  assert.ok(surface, "the resembles surface is registered");
  assert.ok(surface.scenarios.length >= 1, "the resembles surface has scenarios");
  const union = new Set<string>();
  for (const scenario of surface.scenarios) {
    assert.ok(
      Object.keys(scenario.cells).length >= 1,
      `${scenario.name} declares at least one cell probe`,
    );
    Object.keys(scenario.cells).forEach((cell) => union.add(cell));
  }
  assert.ok(union.size >= 9, `the surface declares ${union.size} distinct cells (>= 9)`);
  const names = surface.scenarios.map((s) => s.name);
  assert.equal(new Set(names).size, names.length, "scenario names are unique");
});

test("every UI-SPEC resembles fixture state is a scenario", () => {
  const names = surfaces.resembles.scenarios.map((s) => s.name);
  for (const want of [
    "hint-resembles",
    "hint-two-devices",
    "hint-combined",
    "hint-overlaps-null-uuid",
    "hint-unknown",
    "hint-unknown-combined",
    "hint-unknown-two",
    "hint-long-name",
    "hint-xss-name",
    "hint-null-figures",
    "hint-figures-large",
    "hint-no-merge",
    "hint-with-outcome",
    "nohint-switched",
    "nohint-program",
    "hint-compare-top",
    "hint-compare-below-fold",
    "hint-compare-absent",
    "hint-merge-top",
    "hint-merge-below-fold",
    "hint-merge-shipped",
    "hint-compare-keyboard",
  ]) {
    assert.ok(names.includes(want), `the resembles surface has the ${want} scenario`);
  }
});

test("rowCheckReasons runs resemblesSurfaceReasons, the phone and the strip checks", () => {
  // resemblesSurfaceReasons reads the live DOM, so the wiring is pinned from
  // source (the backfillSurfaceReasons precedent): the surface gate reaches the
  // exported check, and the resembles surface joins the phone layout and tab
  // strip conditions.
  assert.match(AUDIT_SRC, /export function resemblesSurfaceReasons\(\): string\[\]/);
  assert.match(
    AUDIT_SRC,
    /surface === "resembles"[\s\S]{0,160}resemblesSurfaceReasons\(\)/,
  );
  assert.match(
    AUDIT_SRC,
    /surface === "resembles"[\s\S]{0,200}phoneLayoutReasons\(\)/,
  );
  assert.match(
    AUDIT_SRC,
    /surface === "resembles"[\s\S]{0,200}tabStripReasons\(\)/,
  );
});

const AUDIT_MJS_SRC = readFileSync(new URL("../dev/audit.mjs", import.meta.url), "utf8");

test("audit.mjs carries the opt-in forced-colours pass (D-09, matrix 118)", () => {
  // The forced pass launches a high-contrast Chrome and attaches gsd-browser
  // through --cdp-url, then proves the media query in the audited page.
  assert.match(AUDIT_MJS_SRC, /--forced-colors/);
  assert.match(AUDIT_MJS_SRC, /--force-high-contrast/);
  assert.match(AUDIT_MJS_SRC, /--cdp-url/);
  assert.match(AUDIT_MJS_SRC, /matchMedia\('\(forced-colors:active\)'\)\.matches/);
  // The probe is acted on, not narrated: a pass whose emulation did not take
  // must fail rather than silently skip matrix 118.
  assert.match(
    AUDIT_MJS_SRC,
    /probe !== true[\s\S]{0,240}forced-colors: the emulation is not active/,
  );
});

test("the forced-colours browser binds its own port and fails fast (WR-01)", () => {
  // A hardcoded 9222 can attach to an unrelated Chrome that already holds the
  // port; the port is read back from DevToolsActivePort in the fresh profile.
  assert.match(AUDIT_MJS_SRC, /--remote-debugging-port=0/, "Chrome chooses the port");
  assert.match(AUDIT_MJS_SRC, /DevToolsActivePort/, "the chosen port is read from the profile");
  assert.ok(!/remote-debugging-port=9222/.test(AUDIT_MJS_SRC), "no fixed debug port remains");
  // A child that errors or exits before the endpoint answers fails the pass
  // instead of waiting out the poll.
  assert.match(AUDIT_MJS_SRC, /chromeChild\.once\("error"/, "a spawn error is handled");
  assert.match(AUDIT_MJS_SRC, /chromeChild\.once\("exit"/, "an early exit is handled");
  assert.match(AUDIT_MJS_SRC, /startupFailure[\s\S]{0,200}forced-colors: \$\{startupFailure\}/);
});

test("the forced-colours pass removes its throwaway Chrome profile (IN-01)", () => {
  // Every --forced-colors run creates a gsd-fc-* user-data-dir; it is removed in
  // the finally block once the browser is killed, so runs stop filling tmpdir().
  assert.match(AUDIT_MJS_SRC, /chromeProfile = profile/, "the profile path is tracked");
  assert.match(
    AUDIT_MJS_SRC,
    /rmSync\(chromeProfile, \{ recursive: true, force: true/,
    "the profile is removed in the finally block",
  );
});

test("the extra forced-colours screenshots are gated on the resembles surface (IN-02)", () => {
  // The three states (row/detail + both dialogs) are resembles scenarios: on
  // another surface `onlyScenario` matches nothing and the script would write a
  // screenshot of the unopened surface.
  assert.match(
    AUDIT_MJS_SRC,
    /if \(FORCED && surface === "resembles"\)/,
    "the by-eye screenshots run only for the resembles surface",
  );
});

test("resemblesSurfaceReasons asserts the forced-colours CanvasText borders (matrix 118)", () => {
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function resemblesSurfaceReasons"));
  assert.match(body, /forced-colors/);
  assert.match(body, /CanvasText/);
  assert.match(body, /matchMedia/);
});

test("resemblesSurfaceReasons fails any call outside the Review read allowlist (matrix 121/123)", () => {
  // The rule is inverted: an allowlist of the reads the Review surface may send,
  // so a write type the panel gains later cannot slip past the check unnoticed.
  const start = AUDIT_SRC.indexOf("const RESEMBLES_READ_TYPES");
  assert.ok(start >= 0, "the read allowlist constant exists");
  const block = AUDIT_SRC.slice(start, start + 900);
  for (const type of [
    "powerguesser/info",
    "powerguesser/review/list",
    "powerguesser/review/candidate",
    "powerguesser/devices/list",
    "powerguesser/devices/detail",
    "powerguesser/devices/report",
    "powerguesser/traces",
    "powerguesser/compare",
    "powerguesser/capture/state",
    "powerguesser/capture/residual",
  ]) {
    assert.ok(block.includes(`"${type}"`), `the allowlist names ${type}`);
  }
  // No write command is enumerated any more, and the loop fails a call missing
  // from the set rather than matching a known write.
  assert.ok(!block.includes("review/confirm"), "no write type is enumerated");
  assert.match(AUDIT_SRC, /!RESEMBLES_READ_TYPES\.has\(type\)/);
});

test("the matrix 121/123 no-write check fails when the call log is unavailable (IN-03)", () => {
  // An absent `window.__pgState` record must fail the check, not default to an
  // empty (and therefore clean) call log.
  assert.match(AUDIT_SRC, /function resemblesCallLog\(\): Record<string, unknown>\[\] \| null/);
  assert.match(AUDIT_SRC, /callLog === null[\s\S]{0,120}no call log/);
});

test("resemblesSurfaceReasons carries no dead lang binding (IN-04)", () => {
  const body = AUDIT_SRC.slice(
    AUDIT_SRC.indexOf("export function resemblesSurfaceReasons"),
    AUDIT_SRC.indexOf("function probeSystemColor"),
  );
  assert.ok(!/\blang\b/.test(body), "the unused lang binding is gone");
});

test("the resembles fixtures answer devices/detail for the requested uuid (IN-05)", () => {
  // A below-fold scenario hints the device that is last in `devices`, so a
  // `devices[0]` reply would describe the wrong one.
  assert.match(FIXTURES_SRC, /"powerguesser\/devices\/detail": \(msg/);
  assert.match(FIXTURES_SRC, /devices\.find\(\(row\) => row\.uuid === String\(msg\.uuid \?\? ""\)\)/);
});

test("every preselected hint dialog scenario settles past the submit's fill fade", () => {
  // The dialog's submit flips from its disabled fill to the filled accent, and
  // pg-button fades that over 120 ms: without a settle the contrast probe reads
  // a frame mid-fade and fails the scenario on `contrast 1.00`.
  for (const name of [
    "hint-compare-top",
    "hint-compare-below-fold",
    "hint-compare-keyboard",
    "hint-merge-top",
    "hint-merge-below-fold",
  ]) {
    const scenario = surfaces.resembles.scenarios.find((s) => s.name === name);
    assert.ok(scenario, `the ${name} scenario exists`);
    assert.ok(
      (scenario.settle ?? 0) >= 240,
      `${name} settles past the 120 ms fill fade (got ${String(scenario.settle)})`,
    );
  }
  // The unpreselected openers never flip the fill, so they need no settle.
  for (const name of ["hint-compare-absent", "hint-merge-shipped"]) {
    const scenario = surfaces.resembles.scenarios.find((s) => s.name === name);
    assert.equal(scenario?.settle, undefined, `${name} needs no settle`);
  }
});

test("resemblesSurfaceReasons compares the detail chip sequence with the row (WR-02)", () => {
  const body = AUDIT_SRC.slice(
    AUDIT_SRC.indexOf("export function resemblesSurfaceReasons"),
    AUDIT_SRC.indexOf("function probeSystemColor"),
  );
  // A missing `.chips` container is a failure, never a silent pass.
  assert.match(body, /!detailChips[\s\S]{0,260}no \.chips container/);
  // The ordered label lists are compared (count and order), so a reordered,
  // duplicated or extra chip cannot pass an `.includes` test.
  assert.match(body, /detailLabels\.some\(\(label, i\) => label !== rowComparable\[i\]\)/);
  assert.match(body, /the detail renders the hint chip[\s\S]{0,60}twice/);
});

test("resemblesDialogReasons checks which device the picker pre-checked (WR-03)", () => {
  const body = AUDIT_SRC.slice(
    AUDIT_SRC.indexOf("function resemblesDialogReasons"),
    AUDIT_SRC.indexOf("function rowCheckReasons"),
  );
  // The Compare radio values are `kind|id`; the Merge values are the target uuid.
  assert.match(body, /checked\[0\]\.value !== `device\|\$\{hintUuid\}`/);
  assert.match(body, /checked\[0\]\.value !== hintUuid/);
  assert.match(body, /the Compare picker pre-checked/);
  assert.match(body, /the Merge picker pre-checked/);
});

test("resemblesDialogReasons fails a dialog that never opened (matrix 122)", () => {
  // A hint dialog scenario that leaves the dialog shut must fail, not skip: the
  // compare/merge `cta` cell probes would otherwise still match pg-dialog's
  // kept-mounted hidden markup (CI review CR-01).
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("function resemblesDialogReasons"));
  assert.match(
    body,
    /scenario\.startsWith\("hint-compare"\)[\s\S]{0,160}!isOpen\(compareHost\)[\s\S]{0,120}the Compare dialog did not open/,
    "a closed Compare dialog is a failure",
  );
  assert.match(
    body,
    /scenario\.startsWith\("hint-merge"\)[\s\S]{0,160}!isOpen\(mergeHost\)[\s\S]{0,120}the Merge dialog did not open/,
    "a closed Merge dialog is a failure",
  );
  // The dialog-scenario naming convention holds: no non-dialog scenario reads as
  // one (the pre-CR-01 `hint-merge-outcome` did, and would now fail every run).
  const names = surfaces.resembles.scenarios.map((s) => s.name);
  assert.ok(!names.includes("hint-merge-outcome"), "the outcome scenario no longer collides");
});

test("the harness activates a button for Enter/Space instead of only dispatching keys (CR-02)", () => {
  // A synthetic keydown/keyup never activates a native <button> (unlike pg-tabs,
  // which has its own @keydown handler), so `press: "Enter"` on a pg-button must
  // focus and click it — otherwise the keyboard-opened Compare dialog stays shut.
  const main = readFileSync(new URL("../dev/main.ts", import.meta.url), "utf8");
  const spec = main.slice(main.indexOf("async function clickSpec"));
  assert.match(spec, /isButtonActivationKey\(/, "the press path asks what the key activates");
  assert.match(spec, /el\.focus\(\);\s*\n\s*el\.click\(\);/, "Enter/Space focus then activate the button");
  assert.match(
    main,
    /el\.tagName\.toLowerCase\(\) === "button"[\s\S]{0,200}key === "Enter"/,
    "a button plus Enter is the activation case",
  );
  const keyboard = surfaces.resembles.scenarios.find((s) => s.name === "hint-compare-keyboard");
  assert.ok(keyboard?.steps?.some((step) => step.press === "Enter"), "the keyboard scenario presses Enter");
});

// --- Phase 22 plan 22-11: the Settings surfaces (UI-SPEC S70-S81, matrix ------
// 127-147) -------------------------------------------------------------------

const SETTINGS_WIDTHS = [
  [320, 640],
  [360, 740],
  [640, 450],
  [768, 900],
  [1280, 900],
];

test("the three settings surfaces are registered at the five UI-SPEC widths (matrix 146)", () => {
  for (const [name, openTag] of [
    ["settings", "button"],
    ["settings-devices", "button"],
    ["versions", "pg-device-row"],
  ] as [string, string][]) {
    const surface = surfaces[name];
    assert.ok(surface, `the ${name} surface is registered in fixtures.ts`);
    assert.deepEqual(surface.widths, SETTINGS_WIDTHS, `${name} declares the five UI-SPEC widths`);
    assert.ok(
      surface.open.some((step) => step.tag === openTag),
      `${name} opens through <${openTag}>`,
    );
  }
  assert.equal(
    FIXTURES_SRC.split("\n  settings: {").length - 1,
    1,
    "fixtures.ts defines exactly one settings surface",
  );
  assert.equal(
    FIXTURES_SRC.split('\n  "settings-devices": {').length - 1,
    1,
    "fixtures.ts defines exactly one settings-devices surface",
  );
  assert.equal(
    FIXTURES_SRC.split("\n  versions: {").length - 1,
    1,
    "fixtures.ts defines exactly one versions surface",
  );
});

test("every settings surface declares at least nine distinct cells (MIN_CELLS)", () => {
  for (const name of ["settings", "settings-devices", "versions"]) {
    const surface = surfaces[name];
    assert.ok(surface, `the ${name} surface is registered`);
    assert.ok(surface.scenarios.length >= 1, `the ${name} surface has scenarios`);
    const union = new Set<string>();
    for (const scenario of surface.scenarios) {
      assert.ok(
        Object.keys(scenario.cells).length >= 1,
        `${name}/${scenario.name} declares at least one cell probe`,
      );
      Object.keys(scenario.cells).forEach((cell) => union.add(cell));
    }
    // Task 1's tracer is the `settings` surface; task 2 brings all three to the
    // nine-cell floor.
    assert.ok(union.size >= 9, `${name} declares ${union.size} distinct cells (>= 9)`);
    const names = surface.scenarios.map((s) => s.name);
    assert.equal(new Set(names).size, names.length, `${name} scenario names are unique`);
  }
});

test("the settings tracer scenario carries the S70, S72, S73 and S74-S76 cells", () => {
  const scenario = surfaces.settings.scenarios.find((s) => s.name === "populated");
  assert.ok(scenario, "the settings surface has its populated tracer scenario");
  for (const cell of [
    "S70.heading",
    "S72.heading",
    "S72.cta",
    "S72.key.chip",
    "S73.heading",
    "S73.chip",
    "S73.grant",
    "S74.heading",
    "S75.heading",
    "S76.heading",
  ]) {
    assert.ok(cell in scenario.cells, `the tracer declares the ${cell} probe`);
  }
});

test("audit.ts exports settingsSurfaceReasons and rowCheckReasons runs it (matrix 127, 128)", async () => {
  const audit = await import("../dev/audit.ts");
  assert.equal(typeof audit.settingsSurfaceReasons, "function");
  assert.match(
    AUDIT_SRC,
    /export function settingsSurfaceReasons/,
    "audit.ts exports settingsSurfaceReasons",
  );
  assert.match(
    AUDIT_SRC,
    /surface === "settings-devices"[\s\S]{0,80}settingsSurfaceReasons\(\)/,
    "rowCheckReasons runs the settings reasons for the settings-devices surface",
  );
  assert.match(
    AUDIT_SRC,
    /surface === "settings" \|\|[\s\S]{0,80}surface === "settings-devices"/,
    "rowCheckReasons lists all three settings surfaces",
  );
});

test("the settings fixture types mirror the read models of lib/api.ts", () => {
  // A compile-time pin with a runtime witness: the builders must accept every
  // field of the read models the cards consume.
  const llm: Partial<LlmSettingsState> = {
    base_url: "https://llm.example.test:11434/v1",
    model: "test-model",
    llm_api_key_set: true,
    probe: { probed_at_ms: 1, model_returned: "test-model", model_mismatch: false },
    job: { status: "running", code: null, started_ms: 1, finished_ms: null },
    consent: {
      state: "needed",
      endpoint: "https://llm.example.test:11434",
      location: "remote",
      transport: "https",
      model: "test-model",
      names: true,
      estimate: { bytes: 1, tokens: 2 },
    },
  };
  const phases: Partial<PhaseSettingsState> = {
    l1: "sensor.power_0",
    l2: null,
    l3: null,
    invert: true,
    choices: [{ id: "sensor.power_0", label: "Power 0" }],
    truncated: true,
    expect: "ph-1",
  };
  const check: Partial<PhaseCheckState> = { result: "ok", phase_w: 1, grid_w: 2 };
  const sessions: Partial<SessionsState> = {
    active: [
      {
        id: "s-1",
        plug: "sensor.power_0",
        plug_label: "Plug 0",
        target_label: null,
        started_ms: 1,
        planned_end_ms: null,
      },
    ],
    history: [
      {
        id: "s-0",
        plug_label: "Plug 0",
        target_label: "Kettle",
        started_ms: 1,
        ended_ms: 2,
        end_reason: "plug_metered",
      },
    ],
    history_truncated: true,
    targets: [
      { value: "candidate_sig-trace", label: "Kettle", kind: "candidate" },
      { value: "device_dev-1", label: "Oven", kind: "device" },
    ],
    plugs: [{ id: "sensor.power_0", label: "Power 0" }],
    plugs_truncated: true,
  };
  const version: Partial<DeviceVersion> = {
    v: 3,
    source: "merge",
    accepted_at_ms: null,
    active: true,
    merge: { rolled_back: false },
    undoes_merge: true,
  };
  assert.equal(Object.keys(llm).length, 6);
  assert.equal(Object.keys(phases).length, 7);
  assert.equal(Object.keys(check).length, 3);
  assert.equal(Object.keys(sessions).length, 6);
  assert.equal(Object.keys(version).length, 6);
});

test("every UI-SPEC settings fixture state is a scenario (matrix 127-147)", () => {
  const want = {
    settings: [
      "populated",
      "cards-loading",
      "cards-error",
      "cards-not-loaded",
      "llm-no-endpoint",
      "llm-key-set",
      "llm-no-key",
      "llm-untested",
      "llm-model-mismatch",
      "llm-testing",
      "llm-probe-failed-invalid-auth",
      "llm-probe-failed-cannot-connect",
      "llm-probe-failed-model-unusable",
      "llm-job-conflict",
      "llm-refused-invalid-url",
      "llm-refused-model-required",
      "llm-refused-already-running",
      "llm-refused-unknown-code",
      "llm-dirty",
      "llm-discarded",
      "llm-remove-endpoint",
      "llm-long-text",
      "consent-granted",
      "consent-needed-with-estimate",
      "consent-local-http-no-names",
      "consent-endpoint-changed",
      "consent-granted-ok",
      "consent-long-origin",
      "budget-blank-optionals",
      "budget-large-numbers",
      "budget-refused-range",
      "budget-refused-cross-field",
      "budget-refused-max-above-run-cap",
      "budget-saved",
      "schedule-off",
      "schedule-weekly",
      "schedule-refused-time",
      "options-consent-notice",
      "options-saved",
      "options-names-desc",
      "training-refuse-no-endpoint",
      "training-refuse-no-consent",
      "training-refuse-cap-reached",
      "training-refuse-long-text",
      "key-sentinel-after-save",
      "key-sentinel-after-discard",
      "key-sentinel-offline",
      "key-sentinel-unmounted",
      "xss-every-binding",
      "offline",
    ],
    "settings-devices": [
      "populated",
      "cards-loading",
      "cards-error",
      "phases-one",
      "phases-three",
      "phases-stored-not-in-list",
      "phases-truncated-300",
      "phases-other-sensor",
      "phases-other-sensor-empty-blocks",
      "phases-other-sensor-not-power",
      "check-ok",
      "check-inverted",
      "check-mismatch",
      "check-skipped",
      "check-in-flight",
      "check-error",
      "phases-refused-duplicate",
      "phases-refused-self-reference",
      "phases-refused-is-source",
      "phases-stale",
      "phases-clear-notice",
      "sessions-one-running",
      "sessions-ten-running",
      "sessions-twenty-history",
      "sessions-history-truncated",
      "sessions-target-gone",
      "sessions-long-plug",
      "sessions-start-refused-plug-in-session",
      "sessions-start-refused-target-gone",
      "sessions-start-refused-end-past",
      "sessions-start-refused-plug-is-source",
      "sessions-start-refused-self-reference",
      "sessions-start-typed-plug-not-power",
      "sessions-end-target-gone",
      "sessions-ended-ok",
      "sessions-started-ok",
      "sessions-plugs-truncated",
      "devices-empty-list",
      "devices-forbidden",
      "offline",
      "xss-every-binding",
    ],
    versions: [
      "one-version",
      "three-versions",
      "twenty-versions",
      "sixty-versions",
      "versions-missing-time",
      "versions-long-text",
      "rename-without-name-expect",
      "rename-open",
      "rename-name-invalid",
      "rename-conflict-stale",
      "rename-ok",
      "rename-generic-error",
      "rollback-open",
      "rollback-merge-note",
      "rollback-conflict",
      "rollback-generic-error",
      "rollback-ok",
      "both-conflicts-one-detail",
      "stale-reload-keeps-selection",
      "offline",
    ],
  } as const;
  for (const [surface, names] of Object.entries(want)) {
    const have = surfaces[surface].scenarios.map((s) => s.name);
    for (const name of names) {
      assert.ok(have.includes(name), `${surface} is missing the "${name}" scenario (matrix 127-147)`);
    }
  }
});

test("audit.ts exports versionsSurfaceReasons and the behaviour reasons (matrix 129-147)", async () => {
  const audit = await import("../dev/audit.ts");
  assert.equal(typeof audit.versionsSurfaceReasons, "function");
  assert.equal(typeof audit.settingsBehaviourReasons, "function");
  assert.match(AUDIT_SRC, /export function versionsSurfaceReasons\(\): string\[\]/);
  assert.match(AUDIT_SRC, /export function settingsBehaviourReasons\(\): string\[\]/);
  for (const matrix of ["129", "131", "132", "133", "136", "137", "138", "139", "140", "141", "147"]) {
    assert.ok(
      new RegExp(`matrix ${matrix}`, "i").test(AUDIT_SRC),
      `audit.ts names matrix ${matrix} in its settings reasons`,
    );
  }
  assert.match(
    AUDIT_SRC,
    /surface === "versions"[\s\S]{0,80}versionsSurfaceReasons\(\)/,
    "rowCheckReasons runs the versions reasons for the versions surface",
  );
});

test("the settings audit reads the RESOLVED focus and name (22-REVIEW-FIX, matrix 132/141)", () => {
  // Matrix 141: the End focus is asserted from the ACTIVE ELEMENT, not the call —
  // the gap that let both session-write blockers through.
  assert.match(
    AUDIT_SRC,
    /scenario === "sessions-ended-ok"[\s\S]{0,500}deepActiveElement\(\)/,
    "matrix 141 asserts the resolved active element after the End write",
  );
  assert.match(
    AUDIT_SRC,
    /focus is on <body> after the End session write \(matrix 141\)/,
    "matrix 141 fails when the focus is destroyed",
  );
  // Matrix 132: the password field's accessible NAME, resolved from its label,
  // not merely that a label element exists.
  assert.match(
    AUDIT_SRC,
    /aria-labelledby[\s\S]{0,300}no accessible name \(matrix 132\)/,
    "matrix 132 resolves the key input's accessible name",
  );
});

test("the forced-colours pass covers the three new surfaces (matrix 130)", () => {
  const mjs = readFileSync(new URL("../dev/audit.mjs", import.meta.url), "utf8");
  for (const surface of ["settings", "settings-devices", "versions"]) {
    assert.ok(
      mjs.includes(`surface === "${surface}"`),
      `audit.mjs extends the forced-colours pass to ${surface}`,
    );
  }
  for (const shot of [
    "llm-card",
    "consent-block",
    "phases-card",
    "sessions-card",
    "versions-card",
    "rollback-dialog",
    "rename-dialog",
  ]) {
    assert.ok(mjs.includes(`["${shot}"`), `audit.mjs screenshots the ${shot} state`);
  }
});

// --- Phase 23 plan 01: the deep-link surface (D-09, D-19) ----------------------

const DEEP_SCENARIOS = [
  "deep-llm-cold",
  "deep-llm-no-endpoint",
  "deep-llm-slow-state",
  "deep-budget-cold",
  "deep-llm-while-open",
  "deep-budget-while-open",
  "deep-llm-card-error",
  "deep-budget-card-error",
  "deep-hand-tab",
  "deep-unknown",
  "deep-llm-from-detail",
  "deep-unknown-from-detail",
];

test("the deep-link surface is registered with an empty open list and the five widths", () => {
  const surface = surfaces["deep-link"];
  assert.ok(surface, "the deep-link surface is registered in fixtures.ts");
  assert.deepEqual(surface.open, [], "each scenario sets its own route");
  assert.deepEqual(surface.widths, SETTINGS_WIDTHS, "the five matrix widths");
  assert.equal(
    FIXTURES_SRC.split('\n  "deep-link": {').length - 1,
    1,
    "fixtures.ts defines exactly one deep-link surface",
  );
});

test("the deep-link surface carries the twelve scenarios and at least nine distinct cells", () => {
  const surface = surfaces["deep-link"];
  assert.deepEqual(
    surface.scenarios.map((s) => s.name),
    DEEP_SCENARIOS,
    "the scenarios named in the plan, each once",
  );
  const union = new Set<string>();
  for (const scenario of surface.scenarios) {
    assert.ok(Object.keys(scenario.cells).length >= 1, `${scenario.name} declares a cell`);
    Object.keys(scenario.cells).forEach((cell) => union.add(cell));
  }
  assert.ok(union.size >= 9, `deep-link declares ${union.size} distinct cells (>= 9)`);
});

test("every scenario sets a route before the mount or after its steps", () => {
  for (const scenario of surfaces["deep-link"].scenarios) {
    assert.ok(
      scenario.route !== undefined || scenario.routeAfter !== undefined,
      `${scenario.name} sets a route`,
    );
  }
  const byName = new Map(surfaces["deep-link"].scenarios.map((s) => [s.name, s]));
  for (const name of ["deep-llm-while-open", "deep-budget-while-open"]) {
    assert.deepEqual(
      byName.get(name)?.steps,
      [{ tag: "button", key: "tab.devices" }],
      `${name} starts from the Devices tab`,
    );
  }
  const hand = byName.get("deep-hand-tab");
  assert.ok(hand?.route !== undefined && hand.routeAfter !== undefined);
  assert.notEqual(hand.routeAfter, hand.route, "a new route object");
  assert.deepEqual(hand.routeAfter, hand.route, "with the same path");
  for (const name of ["deep-llm-from-detail", "deep-unknown-from-detail"]) {
    assert.deepEqual(
      byName.get(name)?.steps,
      [{ tag: "pg-candidate-row", index: 0 }],
      `${name} opens a Review candidate first`,
    );
  }
});

test("rowCheckReasons runs deepLinkReasons and the three shared reasons for deep-link only", async () => {
  const audit = await import("../dev/audit.ts");
  assert.equal(typeof audit.deepLinkReasons, "function");
  assert.match(AUDIT_SRC, /export function deepLinkReasons/);
  const body = AUDIT_SRC.slice(AUDIT_SRC.indexOf("export function rowCheckReasons"));
  const start = body.indexOf('surface === "deep-link"');
  const branch = body
    .slice(start, body.indexOf("\n  }\n", start))
    .replace(/\/\/.*$/gm, "");
  for (const reason of [
    "deepLinkReasons()",
    "settingsSurfaceReasons()",
    "phoneLayoutReasons()",
    "tabStripReasons()",
  ]) {
    assert.ok(branch.includes(reason), `the deep-link branch runs ${reason}`);
  }
  assert.ok(
    !branch.includes("settingsBehaviourReasons"),
    "the save and consent steps of the two settings surfaces are not run here",
  );
});

test("main.ts sets the route and records one sample per animation frame", () => {
  const main = readFileSync(new URL("../dev/main.ts", import.meta.url), "utf8");
  assert.match(main, /panel\.route = route/, "the route is set before the panel is mounted");
  assert.match(main, /panel\.route = scenario\.routeAfter/, "routeAfter is set on the mounted panel");
  assert.match(main, /requestAnimationFrame\(tick\)/, "one sample per animation frame");
  assert.match(main, /sampleDeepFrame\(\)/, "the sample is the tab and the focused element's top edge");
  assert.match(main, /state\.routeFrame = /, "the frame count at routeAfter is recorded");
});

test("every scenario the surface registers has an expectation in deepLinkReasons", () => {
  for (const name of DEEP_SCENARIOS) {
    assert.ok(
      AUDIT_SRC.includes(`"${name}": {`),
      `audit.ts holds the V1 to V5 expectation of ${name}`,
    );
  }
  for (const code of ["V1", "V2", "V3", "V4", "V5"]) {
    assert.ok(AUDIT_SRC.includes(`fail("${code}"`), `deepLinkReasons reports ${code}`);
  }
});

// --- Phase 23 plan 02: the grid-meter line passes the visual matrix (D-14, D-19) --

const GRID_SCENARIOS = [
  "phases-grid-sensors",
  "phases-grid-sensors-none",
  "phases-grid-sensors-long",
  "phases-grid-sensors-xss",
];

test("the settings-devices surface carries the four grid-meter scenarios, each with the frame series", () => {
  const byName = new Map(surfaces["settings-devices"].scenarios.map((s) => [s.name, s]));
  for (const name of GRID_SCENARIOS) {
    const scenario = byName.get(name);
    assert.ok(scenario, `settings-devices has the ${name} scenario`);
    assert.equal(scenario.gridLine, true, `${name} records the line's frame series`);
    assert.ok(Object.keys(scenario.cells).length >= 1, `${name} declares a cell probe`);
  }
  // The scenarios that save and re-read carry both presses, so V11 can compare the box.
  for (const name of ["phases-grid-sensors", "phases-grid-sensors-none"]) {
    const keys = (byName.get(name)?.steps ?? []).map((s) => s.key);
    assert.deepEqual(keys, ["settings.phases.cta", "nav.refresh_tab"], `${name}: Save phases, then a re-read`);
  }
  const rows = (name: string): { id: string; label: string }[] => {
    const answers = byName.get(name)?.answers() ?? {};
    const state = (answers["powerguesser/settings/phases/state"] as () => { state: PhaseSettingsState })()
      .state;
    return state.grid_device_sensors;
  };
  assert.equal(rows("phases-grid-sensors").length, 3, "three sensors");
  assert.equal(rows("phases-grid-sensors-none").length, 0, "none found");
  const long = rows("phases-grid-sensors-long");
  assert.equal(long.length, 8, "eight sensors");
  for (const row of long) {
    assert.equal(row.id.length, 60, "an unbroken 60-character id");
    assert.ok(!/\s/.test(row.id) && row.label === row.id, "no break opportunity in the label");
  }
  assert.ok(
    rows("phases-grid-sensors-xss").some((row) => row.label.includes("<img")),
    "a hostile friendly name",
  );
});

test("rowCheckReasons runs gridSensorLineReasons for the settings-devices surface", async () => {
  const audit = await import("../dev/audit.ts");
  assert.equal(typeof audit.gridSensorLineReasons, "function");
  assert.equal(typeof audit.gridLineSeriesReasons, "function");
  assert.match(AUDIT_SRC, /export function gridSensorLineReasons\(\): string\[\]/);
  assert.match(
    AUDIT_SRC,
    /surface === "settings-devices"\)\s*\{[^}]*?reasons\.push\(\.\.\.gridSensorLineReasons\(\)\)/,
    "rowCheckReasons runs it for settings-devices only",
  );
  for (const code of ["V8", "V9", "V10", "V11"]) {
    assert.ok(AUDIT_SRC.includes(`"${code}"`), `gridSensorLineReasons reports ${code}`);
  }
});

test("main.ts records one line sample per animation frame and a mark at every step", () => {
  const main = readFileSync(new URL("../dev/main.ts", import.meta.url), "utf8");
  assert.match(main, /scenario\.gridLine === true/, "only the scenarios that ask for it");
  assert.match(main, /sampleGridLine\(\)/, "the sample is the line's box and text");
  assert.match(main, /state\.lineMarks/, "a mark before the steps, after each press and at the end");
  assert.match(main, /state\.lineFrames/, "the frame series from the mount");
});

test("gridLineSeriesReasons: a line there from the first populated frame and a stable box pass", async () => {
  const { gridLineSeriesReasons } = await import("../dev/audit.ts");
  const frame = (over: Record<string, unknown> = {}) => ({
    ready: true,
    present: true,
    text: "x",
    top: 10,
    left: 16,
    width: 256,
    height: 36,
    ...over,
  });
  const loading = frame({ ready: false, present: false });
  const mark = (when: string, over: Record<string, unknown> = {}) => ({ when, sample: frame(over) });
  assert.deepEqual(
    gridLineSeriesReasons([loading, loading, frame(), frame(), frame()], [mark("before"), mark("end")]),
    [],
  );
  // The line appears one frame after the card is populated.
  assert.match(
    gridLineSeriesReasons([loading, frame({ present: false }), frame()], [mark("before"), mark("end")]).join("|"),
    /V11.*missing in 1 of 2/,
  );
  // The card never reaches its populated form, in a frame or at a mark.
  assert.match(
    gridLineSeriesReasons([loading, loading], [mark("before", { ready: false, present: false })]).join("|"),
    /V11.*never/,
  );
  // Few frames, but a mark with the populated card: no verdict on the frames alone.
  assert.deepEqual(gridLineSeriesReasons([loading], [mark("before"), mark("the end")]), []);
  // The box moves after a press.
  for (const over of [{ top: 12 }, { height: 54 }, { width: 240 }, { left: 20 }]) {
    assert.match(
      gridLineSeriesReasons([frame()], [mark("before"), mark("after Save phases", over)]).join("|"),
      /V11.*after Save phases/,
      `a move of ${JSON.stringify(over)} is reported`,
    );
  }
  // A sub-half-pixel difference is rounding, not a move.
  assert.deepEqual(
    gridLineSeriesReasons([frame()], [mark("before"), mark("end", { top: 10.3, height: 36.4 })]),
    [],
  );
});

test("gridLineSeriesReasons: a not-present first mark is not the geometry reference", async () => {
  const { gridLineSeriesReasons } = await import("../dev/audit.ts");
  const frame = (over: Record<string, unknown> = {}) => ({
    ready: true,
    present: true,
    text: "x",
    top: 10,
    left: 16,
    width: 256,
    height: 36,
    ...over,
  });
  const mark = (when: string, over: Record<string, unknown> = {}) => ({ when, sample: frame(over) });
  // The first mark is taken while the card is still loading (an empty box); the
  // first present mark is the geometry reference and two equal present marks
  // after it pass. Reading the loading mark as the reference would raise a false
  // V11 shift of the real 10 px box.
  assert.deepEqual(
    gridLineSeriesReasons(
      [frame(), frame()],
      [mark("before", { present: false, top: 0, left: 0, width: 0, height: 0 }), mark("a"), mark("b")],
    ),
    [],
  );
  // A present line that moves 1 px after the reference is still reported.
  assert.match(
    gridLineSeriesReasons(
      [frame(), frame()],
      [mark("before", { present: false, top: 0, left: 0, width: 0, height: 0 }), mark("a"), mark("b", { top: 11 })],
    ).join("|"),
    /V11.*at "b"/,
  );
});
