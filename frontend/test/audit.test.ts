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

import { evidenceHostOf, flashReasons } from "../dev/audit.ts";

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
