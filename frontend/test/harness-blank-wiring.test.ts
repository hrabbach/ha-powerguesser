// CLEAN-08: the blank-screenshot rule has to stay wired into BOTH dev harnesses.
//
// `frontend/test/blank-check.test.ts` proves the rule itself (a blank, missing or
// non-JPEG frame throws). Nothing failed if a harness stopped *calling* it: removing
// `assertNotBlank(path)` from `takeShot`, or dropping the call after the stale-banner
// shot in `e2e.mjs`, left the unit suite green while a blank image could again pass as
// evidence. The behavioural proof needs a browser and the HA container (the audit and
// `e2e.mjs links` runs recorded in 25-01-SUMMARY); this file is the cheap, deterministic
// guard that the wiring is there at all, in the same style as the other source-level
// audit checks in `frontend/test/audit.test.ts`.
//
// It fails closed: every `runBrowser(["screenshot", …])` call in either harness has to
// be accounted for — the evidence shot that a harness checks, or the one deliberate
// warm-up frame. A new unaccounted screenshot site fails this test until it is either
// routed through `assertNotBlank` or named here as not evidence.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const AUDIT = readFileSync(new URL("../dev/audit.mjs", import.meta.url), "utf8");
const E2E = readFileSync(new URL("../dev/ha/e2e.mjs", import.meta.url), "utf8");

/** The `--output` expression of every `runBrowser(["screenshot", …])` call, in order. */
function shotOutputs(source: string): string[] {
  const outputs: string[] = [];
  for (const match of source.matchAll(/runBrowser\(\s*\[\s*"screenshot"/g)) {
    const rest = source.slice(match.index, match.index + 400);
    const output = /--output",\s*([\s\S]*?)\s*\]\)/.exec(rest);
    assert.ok(output, `a screenshot call names no --output: ${rest.slice(0, 120)}`);
    outputs.push(output[1].trim());
  }
  return outputs;
}

/** `assert.ok(pattern.test(source), message)` without dumping the whole file on failure. */
function ok(source: string, pattern: RegExp, message: string): void {
  assert.ok(pattern.test(source), message);
}

test("audit.mjs routes its one evidence screenshot through assertNotBlank (CLEAN-08)", () => {
  ok(
    AUDIT,
    /import \{ assertNotBlank \} from "\.\/blank-check\.ts"/,
    "audit.mjs must import the shared rule",
  );

  // The shot helper deletes a left-over file first (it must never pass as this run's
  // evidence), screenshots, then rejects a blank frame.
  const takeShot = /async function takeShot\(combo, path\) \{([\s\S]{0,500}?)\n\}/.exec(AUDIT);
  assert.ok(takeShot, "takeShot is gone: the audit's evidence shot is not identifiable");
  const body = takeShot[1];
  ok(body, /rmSync\(path, \{ force: true \}\)/, "no left-over file is deleted first");
  ok(body, /"screenshot"[\s\S]{0,200}?--output",\s*path/, "takeShot writes no screenshot");
  ok(body, /assertNotBlank\(path\)/, "a blank audit screenshot can pass as evidence");

  // Every screenshot site is accounted for: the evidence shot above, plus the one
  // deliberate warm-up frame of a blank page (not evidence).
  assert.deepEqual(shotOutputs(AUDIT), ['path, "--full-page"', 'resolve(OUT_DIR, "forced-warmup.jpeg")']);
});

test("e2e.mjs routes its stale-banner screenshot through assertNotBlank (CLEAN-08)", () => {
  ok(
    E2E,
    /import \{ assertNotBlank \} from "\.\.\/blank-check\.ts"/,
    "e2e.mjs must import the shared rule",
  );

  ok(
    E2E,
    /rmSync\(STALE_SCREENSHOT, \{ force: true \}\);[\s\S]{0,400}?--output",\s*STALE_SCREENSHOT[\s\S]{0,200}?assertNotBlank\(STALE_SCREENSHOT\)/,
    "the stale-banner screenshot is not checked for blankness",
  );

  assert.deepEqual(shotOutputs(E2E), ['STALE_SCREENSHOT, "--full-page"']);
});
