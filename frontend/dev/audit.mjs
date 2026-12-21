#!/usr/bin/env node
// The automated mock-page audit (owner clarification "Visual harness"; UI-SPEC
// Verification Matrix rows 15, 16, 20, 21, 25, 28, 29).
//
//     node frontend/dev/audit.mjs <surface>
//
// Starts the dev server, then drives `gsd-browser` (the project's approved
// browser tool; not Playwright) once per theme x language x width. Each page load
// runs every scenario of the surface and returns one `__pgAudit` line per
// scenario. A surface at the default two widths stays under 60 browser calls; a
// surface that declares its own `widths` (the merge surface's three) probes
// 4 themes x 2 languages x its widths. No assertion caps calls. One screenshot
// per page load (and each failing combination) is written to frontend/
// node_modules/.cache/audit/. Exits 1 on any FAIL line, on a surface that is not
// registered, on zero combinations, or when the surface probed fewer cells than
// it declares (with a 9-cell floor).
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

import { surfaces } from "./fixtures.ts";
import { startServer } from "./serve.mjs";
import { assertNotBlank } from "./blank-check.ts";

const here = dirname(fileURLToPath(import.meta.url));
const OUT_DIR = resolve(here, "../node_modules/.cache/audit");
/** Opt-in forced-colours pass (`--forced-colors`): a distinct gsd-browser
 *  session would otherwise reuse a daemon bound to the default browser and
 *  ignore `--cdp-url`. */
const FORCED = process.argv.includes("--forced-colors");
/** An optional `--only=<scenario>`: run just that scenario of the surface (a
 *  developer's one-state look, the page's own `only` parameter). */
const ONLY = (process.argv.find((arg) => arg.startsWith("--only=")) ?? "").slice(7);
const SESSION = FORCED ? "pg11forced" : "pg11";
const THEMES = ["light", "dark", "orange", "purple"];
const LANGS = ["en", "de"];
const WIDTHS = [
  [360, 740],
  [1200, 900],
];
const MIN_CELLS = 9; // global floor: every surface declares at least this many
const MIN_LINES = 32;

/** Opt-in forced-colours pass (`node frontend/dev/audit.mjs <surface>
 *  --forced-colors`, D-09, matrix 118). gsd-browser offers no launch-flag option,
 *  so the pass launches a Chrome with `--force-high-contrast` and drives it
 *  through gsd-browser's `--cdp-url` attach; `matchMedia('(forced-colors:
 *  active)').matches` is then true in the audited page (proven empirically). All
 *  colours collapse to system colours, so one theme (light) per language at 320,
 *  360 and 1280 px is enough. Every existing surface's default run is unchanged. */
let chromeChild = null;
/** The forced-colours browser's throwaway profile (`gsd-fc-*` under tmpdir()),
 *  removed once the browser is killed. */
let chromeProfile = null;
const cdpArgs = [];

/** The Chrome/Chromium binary for the forced-colours pass. */
function resolveChrome() {
  const candidates = [
    process.env.GSD_FORCED_CHROME,
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
  ].filter(Boolean);
  for (const path of candidates) {
    if (existsSync(path)) {
      return path;
    }
  }
  // The Playwright Chromium cache: chromium-<n>/chrome-<platform>/chrome[.exe].
  const roots =
    process.platform === "win32"
      ? [join(process.env.LOCALAPPDATA ?? "", "ms-playwright")]
      : process.platform === "darwin"
        ? [join(process.env.HOME ?? "", "Library/Caches/ms-playwright")]
        : [join(process.env.HOME ?? "", ".cache/ms-playwright")];
  for (const root of roots) {
    if (!existsSync(root)) {
      continue;
    }
    for (const dir of readdirSync(root)) {
      const bin =
        process.platform === "win32"
          ? join(root, dir, "chrome-win64", "chrome.exe")
          : process.platform === "darwin"
            ? join(root, dir, "chrome-mac", "Chromium.app", "Contents", "MacOS", "Chromium")
            : join(root, dir, "chrome-linux", "chrome");
      if (existsSync(bin)) {
        return bin;
      }
    }
  }
  return null;
}

/** Launch the high-contrast Chrome and point every gsd-browser call at it.
 *
 *  The debugging port is Chrome's own choice (`--remote-debugging-port=0`, read
 *  back from `DevToolsActivePort` in the fresh profile): a fixed 9222 could
 *  attach to an unrelated browser that already holds it, while the new Chrome
 *  fails to bind and the harness drives the wrong one (WR-01). A child that
 *  errors or exits before the endpoint answers fails the run at once instead of
 *  waiting out the whole poll. */
async function startForcedBrowser() {
  const chrome = resolveChrome();
  if (chrome === null) {
    throw new Error("forced-colors: no Chrome/Chromium found (set GSD_FORCED_CHROME)");
  }
  const profile = join(tmpdir(), `gsd-fc-${Date.now()}`);
  chromeProfile = profile;
  mkdirSync(profile, { recursive: true });
  chromeChild = spawn(
    chrome,
    [
      "--headless=new",
      "--remote-debugging-port=0",
      "--force-high-contrast",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-gpu",
      `--user-data-dir=${profile}`,
      "about:blank",
    ],
    { stdio: "ignore" },
  );
  let startupFailure = null;
  chromeChild.once("error", (err) => {
    startupFailure = `Chrome failed to start: ${err.message}`;
  });
  chromeChild.once("exit", (code, signal) => {
    startupFailure = `Chrome exited before it was ready (code ${code}, signal ${signal})`;
  });
  const portFile = join(profile, "DevToolsActivePort");
  for (let i = 0; i < 60; i += 1) {
    if (startupFailure !== null) {
      throw new Error(`forced-colors: ${startupFailure}`);
    }
    if (existsSync(portFile)) {
      const port = Number(readFileSync(portFile, "utf8").split("\n")[0]);
      if (Number.isInteger(port) && port > 0) {
        try {
          const res = await fetch(`http://127.0.0.1:${port}/json/version`);
          if (res.ok) {
            cdpArgs.push("--cdp-url", `http://127.0.0.1:${port}`);
            return;
          }
        } catch {
          /* not up yet */
        }
      }
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error("forced-colors: the CDP endpoint never answered");
}

/** Run one gsd-browser command, resolving once its stdout parses as JSON.
 *
 * The CLI may keep a daemon alive after printing, so the child is killed as soon
 * as a complete JSON value has been read (or on exit). */
function runBrowser(args, timeout = 120_000) {
  return new Promise((resolvePromise, rejectPromise) => {
    const child = spawn(
      "gsd-browser",
      [...args, "--session", SESSION, "--no-narration-delay", ...cdpArgs],
      { shell: process.platform === "win32" },
    );
    let stdout = "";
    let stderr = "";
    let settled = false;
    const finish = (fn, value) => {
      if (settled) {
        return;
      }
      settled = true;
      clearTimeout(timer);
      try {
        child.kill("SIGKILL");
      } catch {
        /* already gone */
      }
      fn(value);
    };
    const tryParse = () => {
      const text = stdout.trim();
      if (!text) {
        return;
      }
      try {
        finish(resolvePromise, JSON.parse(text));
      } catch {
        /* not complete yet */
      }
    };
    const timer = setTimeout(
      () => finish(rejectPromise, new Error(`timeout: gsd-browser ${args.join(" ")}`)),
      timeout,
    );
    child.stdout.on("data", (chunk) => {
      stdout += chunk.toString();
      tryParse();
    });
    child.stderr.on("data", (chunk) => {
      stderr += chunk.toString();
    });
    child.on("error", (err) => finish(rejectPromise, err));
    child.on("exit", () => {
      const text = stdout.trim();
      if (text) {
        try {
          finish(resolvePromise, JSON.parse(text));
        } catch {
          finish(resolvePromise, { raw: text });
        }
        return;
      }
      finish(
        rejectPromise,
        new Error(`gsd-browser ${args.join(" ")}: ${stderr.trim().slice(0, 400) || "no output"}`),
      );
    });
  });
}

/** Take one evidence screenshot: delete any older file of the same name first
 *  (a left-over shot must never pass as this run's evidence), take the
 *  full-page screenshot, then reject a blank image with assertNotBlank. A throw
 *  is one failure — the run carries on and exits 1 — and the FAIL line names the
 *  combination and the file. */
async function takeShot(combo, path) {
  rmSync(path, { force: true });
  await runBrowser(["screenshot", "--json", "--output", path, "--full-page"]);
  try {
    assertNotBlank(path);
  } catch (err) {
    failures += 1;
    // eslint-disable-next-line no-console
    console.log(`${combo} FAIL: ${err instanceof Error ? err.message : String(err)}`);
  }
}

const surface = process.argv[2];
if (surface === undefined || !(surface in surfaces)) {
  // eslint-disable-next-line no-console
  console.error(
    `audit: unknown surface "${surface ?? ""}" (known: ${Object.keys(surfaces).join(", ")})`,
  );
  process.exit(1);
}

mkdirSync(OUT_DIR, { recursive: true });
const server = await startServer();

// The surface must probe EVERY cell it declares (a scenario that silently drops
// a cell probe is a regression), never fewer than the global floor.
const declaredCells = new Set(
  surfaces[surface].scenarios.flatMap((scenario) => Object.keys(scenario.cells)),
).size;
const minCells = Math.max(MIN_CELLS, declaredCells);
// A surface may declare its own widths (the merge surface's 360 / 768 / 1280 px);
// every other surface keeps the default two. The forced-colours pass collapses
// every theme to system colours, so it runs one theme (light) at 320, 360 and
// 1280 px per language, whatever the surface declares.
const surfaceWidths = FORCED
  ? [
      [320, 640],
      [360, 740],
      [1280, 900],
    ]
  : (surfaces[surface].widths ?? WIDTHS);
const themes = FORCED ? ["light"] : THEMES;

let failures = 0;
let lines = 0;
let combinations = 0;
const cells = new Set();

/** One extra forced-colours page load ending in the named scenario, with a
 *  screenshot (matrix 130's by-eye review). */
async function forcedShot(surfaceName, name, width, height, only) {
  const cfg = [
    "light",
    "en",
    String(width),
    String(height),
    width < 840 ? "1" : "0",
    "0",
    surfaceName,
    only,
  ].join(",");
  const index = server.reports.length;
  await runBrowser(["set-viewport", "--width", String(width), "--height", String(height)]);
  await runBrowser(["navigate", `${server.url}/?cfg=${cfg}`]);
  const report = await server.nextReport(index);
  const combo = `forced/${surfaceName}/${name}`;
  if (report.error) {
    failures += 1;
    // eslint-disable-next-line no-console
    console.log(`${combo} FAIL: ${report.error}`);
  }
  const reportLines = Array.isArray(report.lines) ? report.lines : [];
  if (reportLines.length === 0) {
    // The page load named one scenario (`only`) and matched none, so it reported
    // no line: fail instead of writing a blank screenshot as evidence.
    failures += 1;
    // eslint-disable-next-line no-console
    console.log(`${combo} FAIL: the page load named only="${only}" but reported no scenario line`);
  }
  for (const line of reportLines) {
    // A FAIL in a by-eye state is a real defect: count it.
    if (!String(line).startsWith("PASS")) {
      failures += 1;
      // eslint-disable-next-line no-console
      console.log(`${combo} ${line}`);
    }
  }
  await takeShot(combo, resolve(OUT_DIR, `forced-${surfaceName}-${name}.jpeg`));
  // eslint-disable-next-line no-console
  console.log(`forced-colors screenshot: forced-${surfaceName}-${name}.jpeg`);
}

try {
  if (FORCED) {
    await startForcedBrowser();
    // Prove the emulation rather than assume it (the plan's owner rule): if the
    // emulation did not take, every `forced`-gated check (matrix 118 and the
    // hint-button border pass) would be skipped and the pass would still exit 0.
    // Fail loudly instead of narrating the media query.
    const probe = await runBrowser(["eval", "matchMedia('(forced-colors:active)').matches"]);
    if (probe !== true) {
      throw new Error(
        `forced-colors: the emulation is not active (matchMedia = ${JSON.stringify(probe)})`,
      );
    }
  }
  if (FORCED) {
    // A just-launched Chrome gives its first document no focus (`document.hasFocus()`
    // is false), and an unfocused document draws no focus ring, so a surface that
    // checks the ring (deep-link, V4) failed on its first page load only. One
    // throwaway screenshot of a blank page focuses the window before the first
    // real page load; nothing is measured on it.
    await runBrowser(["navigate", "about:blank"]);
    await runBrowser(["screenshot", "--json", "--output", resolve(OUT_DIR, "forced-warmup.jpeg")]);
  }
  for (const theme of themes) {
    for (const lang of LANGS) {
      for (const [width, height] of surfaceWidths) {
        combinations += 1;
        const combo = FORCED ? `forced/${lang}/${width}` : `${theme}/${lang}/${width}`;
        // One `cfg` parameter keeps the URL free of `&` (a cmd.exe separator on
        // the Windows shell shim gsd-browser is launched through). The last field
        // is the surface the page runs and posts back.
        const cfg = [
          theme,
          lang,
          String(width),
          String(height),
          width < 840 ? "1" : "0",
          "0",
          surface,
        ].join(",");
        const url = `${server.url}/?cfg=${cfg}${ONLY === "" ? "" : `&only=${ONLY}`}`;
        const index = server.reports.length;
        await runBrowser(["set-viewport", "--width", String(width), "--height", String(height)]);
        await runBrowser(["navigate", url]);
        const report = await server.nextReport(index);
        if (report.error) {
          failures += 1;
          // eslint-disable-next-line no-console
          console.log(`${combo} FAIL: ${report.error}`);
        }
        const scenarioLines = Array.isArray(report.lines)
          ? report.lines
          : [String(report.error ?? report.lines)];
        if (ONLY !== "" && scenarioLines.length === 0) {
          // A `--only=<scenario>` page load that reported no line matched no
          // scenario: fail rather than accept a blank screenshot as evidence.
          failures += 1;
          // eslint-disable-next-line no-console
          console.log(`${combo} FAIL: only="${ONLY}" matched no scenario (no lines reported)`);
        }
        for (const line of scenarioLines) {
          lines += 1;
          if (line.startsWith("PASS")) {
            const match = line.match(/cells=([^ ]*)/);
            if (match && match[1]) {
              match[1]
                .split(",")
                .filter((cell) => cell.length > 0)
                .forEach((cell) => cells.add(cell));
            }
            // eslint-disable-next-line no-console
            console.log(`PASS ${combo} ${line.slice(5)}`);
          } else {
            failures += 1;
            // eslint-disable-next-line no-console
            console.log(`${combo} ${line}`);
          }
        }
        await takeShot(
          combo,
          resolve(OUT_DIR, `${FORCED ? "forced-" : ""}${surface}-${theme}-${lang}-${width}.jpeg`),
        );
      }
    }
  }
  if (FORCED && surface === "settings") {
    // Matrix 130: the owner reviews the LLM card and the consent block by eye,
    // each as its own page load ending in `only` (the audit never sets `only`).
    // The phases and sessions cards are shot on the settings-devices surface
    // below (their scenarios live there), so they are not repeated here.
    const shots = [
      ["llm-card", 1280, 900, "llm-key-set"],
      ["llm-populated", 360, 740, "populated"],
      ["consent-block", 360, 740, "consent-needed-with-estimate"],
      ["options-card", 360, 740, "options-names-desc"],
    ];
    for (const [name, width, height, only] of shots) {
      await forcedShot(surface, name, width, height, only);
    }
  }
  if (FORCED && surface === "settings-devices") {
    for (const [name, width, height, only] of [
      ["phases-card", 1280, 900, "phases-truncated-300"],
      ["sessions-card", 1280, 900, "sessions-ten-running"],
      // Phone-width shots of the two cards the settings list no longer repeats:
      // the phases and sessions scenarios live on this surface.
      ["phases-narrow", 360, 740, "phases-truncated-300"],
      ["sessions-narrow", 360, 740, "sessions-ten-running"],
      ["phases-other", 360, 740, "phases-other-sensor"],
    ]) {
      await forcedShot(surface, name, width, height, only);
    }
  }
  if (FORCED && surface === "versions") {
    for (const [name, width, height, only] of [
      ["versions-card", 1280, 900, "twenty-versions"],
      ["versions-narrow", 360, 740, "twenty-versions"],
      ["rollback-dialog", 1280, 900, "rollback-merge-note"],
      ["rename-dialog", 1280, 900, "rename-open"],
    ]) {
      await forcedShot(surface, name, width, height, only);
    }
  }
  if (FORCED && surface === "resembles") {
    // The plan asks for the row + detail block and both dialogs by eye: one extra
    // page load per view, ending in that single state (`only`). The three states
    // are declared by the resembles surface, so another surface's forced pass
    // skips them rather than writing screenshots of what `onlyScenario` never
    // matched (IN-02).
    const shots = [
      ["row-detail", 360, 740, "hint-resembles"],
      ["compare-dialog", 1280, 900, "hint-compare-top"],
      ["merge-dialog", 1280, 900, "hint-merge-top"],
    ];
    for (const [name, width, height, only] of shots) {
      const cfg = [
        "light",
        "en",
        String(width),
        String(height),
        width < 840 ? "1" : "0",
        "0",
        surface,
        only,
      ].join(",");
      const combo = `forced/${surface}/${name}`;
      const index = server.reports.length;
      await runBrowser(["set-viewport", "--width", String(width), "--height", String(height)]);
      await runBrowser(["navigate", `${server.url}/?cfg=${cfg}`]);
      const report = await server.nextReport(index);
      if (report.error) {
        failures += 1;
        // eslint-disable-next-line no-console
        console.log(`${combo} FAIL: ${report.error}`);
      }
      const reportLines = Array.isArray(report.lines) ? report.lines : [];
      if (reportLines.length === 0) {
        // A page load that named one scenario and matched none reported no line:
        // fail instead of writing a blank screenshot (it would otherwise pass).
        failures += 1;
        // eslint-disable-next-line no-console
        console.log(`${combo} FAIL: the page load named only="${only}" but reported no scenario line`);
      }
      for (const line of reportLines) {
        if (!String(line).startsWith("PASS")) {
          failures += 1;
          // eslint-disable-next-line no-console
          console.log(`${combo} ${line}`);
        }
      }
      await takeShot(combo, resolve(OUT_DIR, `forced-${surface}-${name}.jpeg`));
      // eslint-disable-next-line no-console
      console.log(`forced-colors screenshot: forced-${surface}-${name}.jpeg`);
    }
  }
} finally {
  await server.close();
  if (chromeChild !== null) {
    try {
      chromeChild.kill("SIGKILL");
    } catch {
      /* already gone */
    }
  }
  if (chromeProfile !== null) {
    // The throwaway browser profile is a full Chrome user-data-dir: leaving one
    // behind on every forced-colours run fills tmpdir(). Windows may hold a file
    // handle for a moment after the kill, so retry and never fail the verdict on
    // a leftover directory.
    try {
      rmSync(chromeProfile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    } catch {
      /* the browser may still hold a handle; a leftover profile is not fatal */
    }
  }
}

// eslint-disable-next-line no-console
console.log(
  `summary: ${combinations} combinations, ${lines} scenario lines, ` +
    `${cells.size} distinct cells, ${failures} failures`,
);

const failed =
  failures > 0 || combinations === 0 || cells.size < minCells || lines < MIN_LINES;
// The gsd-browser CLI children inherit this process's stdio pipes and can
// outlive the verdict, so the event loop may never drain on its own: exit
// explicitly once the summary has flushed (the write callback fires after the
// pipe/file write completes, so the verdict is never truncated).
process.stdout.write("", () => process.exit(failed ? 1 : 0));
