// node:test suite for `lib/panel-route.ts`, the panel's deep-link contract
// (Phase 23, D-09): the parser table, the apply-once rule, and the parity of the
// two sub-paths with the backend's link constants in `const.py`.
//
// The parser is pure, so it is imported and executed. The panel, the Training tab
// and the two cards are LitElements (no DOM under `node --test`), so their wiring is
// pinned against the committed source text, like the other panel tests.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  KNOWN_ROUTE_PATHS,
  nextRoute,
  parseRoute,
} from "../src/lib/panel-route.ts";

const PANEL_SRC = readFileSync(new URL("../src/panel.ts", import.meta.url), "utf8");
const TAB_SRC = readFileSync(
  new URL("../src/components/pg-training-tab.ts", import.meta.url),
  "utf8",
);
const CONST_PY = readFileSync(
  new URL("../../custom_components/powerguesser/const.py", import.meta.url),
  "utf8",
);

/** The slice of `source` from the first line containing `decl` to the next method. */
function block(source: string, decl: string): string {
  const start = source.indexOf(decl);
  assert.notEqual(start, -1, `missing block: ${decl}`);
  const next = source.indexOf("\n  /**", start + decl.length);
  return source.slice(start, next === -1 ? undefined : next);
}

const route = (path: unknown) => ({ prefix: "/powerguesser", path });

test("the two published sub-paths parse to their tab and focus target", () => {
  assert.deepEqual(parseRoute(route("/training/llm")), {
    tab: "training",
    focus: "settings-llm",
  });
  assert.deepEqual(parseRoute(route("/training/budget")), {
    tab: "training",
    focus: "settings-budget",
  });
});

test("a trailing slash is ignored", () => {
  assert.deepEqual(parseRoute(route("/training/llm/")), {
    tab: "training",
    focus: "settings-llm",
  });
  assert.deepEqual(parseRoute(route("/training/budget///")), {
    tab: "training",
    focus: "settings-budget",
  });
});

test("every other path is no target (Review opens)", () => {
  for (const path of [
    "",
    "/",
    "/training",
    "/training/nonsense",
    "/training/llm/x",
    "/TRAINING/LLM",
    "/../config",
    "/constructor",
    "/__proto__",
    "training/llm",
    " /training/llm",
    "/training/llm?x=1",
    "/x".repeat(5000),
    "/".repeat(10000),
    "a".repeat(10000),
  ]) {
    assert.equal(parseRoute(route(path)), null, `path ${JSON.stringify(path.slice(0, 40))}`);
  }
});

test("a route value that is not an object with a string path is no target", () => {
  for (const value of [undefined, null, "", "/training/llm", 5, true, {}, [], { path: 5 }, { path: null }, { path: ["/training/llm"] }]) {
    assert.equal(parseRoute(value), null, `value ${JSON.stringify(value)}`);
  }
});

test("nextRoute applies a path that was not handled yet, with its target", () => {
  const step = nextRoute(null, route("/training/llm"));
  assert.equal(step.apply, true);
  assert.equal(step.handled, "/training/llm");
  assert.deepEqual(step.target, { tab: "training", focus: "settings-llm" });
});

test("nextRoute applies an unknown path once, with a null target (Review)", () => {
  const first = nextRoute(null, route("/nonsense"));
  assert.equal(first.apply, true);
  assert.equal(first.handled, "/nonsense");
  assert.equal(first.target, null);
  const bare = nextRoute("/training/llm", route(""));
  assert.equal(bare.apply, true, "a bare link after a handled link is a new path");
  assert.equal(bare.handled, "");
  assert.equal(bare.target, null);
});

test("nextRoute does not apply a handled path again", () => {
  // A tab chosen by hand must stay when HA hands the same route over again.
  const again = nextRoute("/training/budget", route("/training/budget"));
  assert.equal(again.apply, false);
  assert.equal(again.handled, "/training/budget");
  const slash = nextRoute("/training/budget", route("/training/budget/"));
  assert.equal(slash.apply, false, "a trailing slash is the same path");
  assert.equal(nextRoute("", route("")).apply, false);
});

test("nextRoute leaves handled unchanged for a route without a string path", () => {
  for (const value of [undefined, null, "x", 3, {}, { path: 5 }]) {
    const step = nextRoute("/training/llm", value);
    assert.equal(step.apply, false);
    assert.equal(step.handled, "/training/llm");
  }
  assert.equal(nextRoute(null, undefined).handled, null);
});

test("the parser knows exactly the sub-paths the backend links carry", () => {
  const links = [
    ...CONST_PY.matchAll(
      /^PANEL_LINK_\w+ = f"homeassistant:\/\/\{PANEL_URL_PATH\}(\/training\/\w+)"$/gm,
    ),
  ].map((m) => m[1]);
  assert.equal(links.length, 2, "const.py carries the two panel links");
  for (const path of links) {
    assert.notEqual(parseRoute(route(path)), null, `parseRoute knows ${path}`);
  }
  assert.deepEqual(
    [...links].sort(),
    [...KNOWN_ROUTE_PATHS].sort(),
    "the table holds no other path",
  );
  assert.match(CONST_PY, /^PANEL_URL_PATH = "powerguesser"$/m);
});

test("the panel applies the route in willUpdate, before the render, once hass is set", () => {
  const will = block(PANEL_SRC, "protected willUpdate(");
  assert.match(will, /this\._applyRoute\(\)/, "willUpdate applies the route");
  assert.ok(
    will.lastIndexOf("this._applyRoute()") > will.indexOf("this._wasConnected = connected"),
    "the route is applied at the end of willUpdate",
  );
  assert.match(will, /if \(this\.hass\) \{\s*this\._applyRoute\(\);/, "only once hass is set");
  assert.match(PANEL_SRC, /private _routeHandled: string \| null = null;/);
});

test("the route method stores the handled path first and never touches the history", () => {
  const body = block(PANEL_SRC, "private _applyRoute(");
  assert.match(body, /nextRoute\(this\._routeHandled, this\.route\)/);
  assert.ok(
    body.indexOf("this._routeHandled = step.handled") < body.indexOf("this._onTab("),
    "the handled path is stored before the tab changes",
  );
  assert.ok(
    !/history\.(back|pushState|replaceState)\(/.test(body),
    "the route method never calls history.back, pushState or replaceState",
  );
  assert.match(body, /focusSettingsTarget\(/, "the focus goes through the Training tab");
  assert.ok(
    !/["'`]\/[A-Za-z0-9._-]+\/[A-Za-z0-9._-]/.test(body),
    "the method holds no contiguous quoted absolute path (the parser owns them)",
  );
});

test("an open narrow detail is closed before the tab changes, without popping", () => {
  const body = block(PANEL_SRC, "private _applyRoute(");
  const narrow = body.slice(body.indexOf("if (!this._wide)"));
  const flag = narrow.indexOf("this._pushedHistory = false");
  const leave = narrow.indexOf("this._leaveNarrowDetail()");
  const tab = body.indexOf("this._onTab(");
  assert.ok(flag >= 0 && leave >= 0 && tab >= 0, "flag, leave and tab call all present");
  assert.ok(flag < leave, "the pushed flag is cleared first, so the leave only clears");
  assert.ok(body.indexOf("if (!this._wide)") < tab, "both come before the _onTab call");
  assert.ok(
    body.indexOf("this._leaveNarrowDetail()") < tab,
    "the detail is left before the tab changes",
  );
  assert.match(body, /this\._closeCompare\(\)/, "an open comparison is closed too");
  // The leave helper still empties both selections after its early return for a
  // pushed entry (the clear-only path the route relies on).
  const leaveBody = block(PANEL_SRC, "private _leaveNarrowDetail(): void {");
  assert.ok(
    leaveBody.indexOf("history.back()") < leaveBody.indexOf("this._selected = null"),
    "the pushed entry returns early, the clear-only path follows",
  );
  assert.match(leaveBody, /this\._devSelected = null/);
});

test("the Training tab keeps the focus target until its first read has finished", () => {
  assert.match(TAB_SRC, /focusSettingsTarget\(target: string\): void/, "public method");
  const focus = block(TAB_SRC, "focusSettingsTarget(target: string): void");
  assert.match(focus, /this\._pendingFocus = target/, "the target is kept");
  assert.match(focus, /this\._focusSettings\(target\)/, "a settled page focuses at once");
  assert.match(TAB_SRC, /private _pendingFocus: string \| null = null;/);
  const failed = block(TAB_SRC, "private _readFailed(");
  assert.match(failed, /this\._pendingFocus = null/, "a failed first read drops it");
  const disconnected = block(TAB_SRC, "disconnectedCallback(): void {");
  assert.match(disconnected, /this\._pendingFocus = null/, "disconnect drops it");
  const read = block(TAB_SRC, "private async _read(");
  assert.match(read, /await this\._readReport\(\);[\s\S]*this\._flushPendingFocus\(\)/);
});

test("the route table carries no absolute-looking path literal (the export leak scan)", () => {
  // ci/export_github.sh refuses a committed bundle that holds a quoted string like
  // "/training/llm" (it reads as an absolute path). The table keeps the paths
  // without their leading slash and adds it at load time, so the bundle has none.
  const source = readFileSync(new URL("../src/lib/panel-route.ts", import.meta.url), "utf8");
  const code = source.replace(/\/\/.*$/gm, "");
  assert.doesNotMatch(code, /["'`]\/[A-Za-z0-9._-]+\/[A-Za-z0-9._-]/, "no slash-first path literal");
  assert.deepEqual(
    [...KNOWN_ROUTE_PATHS].sort(),
    ["/training/budget", "/training/llm"],
    "the keys still carry the leading slash",
  );
});
