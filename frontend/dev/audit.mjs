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
import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { surfaces } from "./fixtures.ts";
import { startServer } from "./serve.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const OUT_DIR = resolve(here, "../node_modules/.cache/audit");
const SESSION = "pg11";
const THEMES = ["light", "dark", "orange", "purple"];
const LANGS = ["en", "de"];
const WIDTHS = [
  [360, 740],
  [1200, 900],
];
const MIN_CELLS = 9; // global floor: every surface declares at least this many
const MIN_LINES = 32;

/** Run one gsd-browser command, resolving once its stdout parses as JSON.
 *
 * The CLI may keep a daemon alive after printing, so the child is killed as soon
 * as a complete JSON value has been read (or on exit). */
function runBrowser(args, timeout = 120_000) {
  return new Promise((resolvePromise, rejectPromise) => {
    const child = spawn(
      "gsd-browser",
      [...args, "--session", SESSION, "--no-narration-delay"],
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
// every other surface keeps the default two.
const surfaceWidths = surfaces[surface].widths ?? WIDTHS;

let failures = 0;
let lines = 0;
let combinations = 0;
const cells = new Set();

try {
  for (const theme of THEMES) {
    for (const lang of LANGS) {
      for (const [width, height] of surfaceWidths) {
        combinations += 1;
        const combo = `${theme}/${lang}/${width}`;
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
        const url = `${server.url}/?cfg=${cfg}`;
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
        await runBrowser([
          "screenshot",
          "--json",
          "--output",
          resolve(OUT_DIR, `${surface}-${theme}-${lang}-${width}.jpeg`),
          "--full-page",
        ]);
      }
    }
  }
} finally {
  await server.close();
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
