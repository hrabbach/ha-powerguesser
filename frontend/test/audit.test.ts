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
