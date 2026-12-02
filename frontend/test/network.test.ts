// SC4 no-external-network guard over frontend/src and the committed bundle.
//
// The panel must talk only to Home Assistant over the websocket (T-10-10): no
// fetch, no XHR, no beacon, no WebSocket, no dynamic import, no CSS @import and
// no URL outside the W3C namespace identifiers a Lit SVG template carries. The
// scan covers both the source and the committed `powerguesser-panel.js`, so a
// hand-edited or stale bundle cannot smuggle a call out.
//
// The scanner is a function over text, so the planted strings in the test run
// through exactly the same code as the real files, and a planted banned pattern
// that the scanner failed to match turns the suite red (review L117@bb5ab4c).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";

interface Hit {
  line: number;
  pattern: string;
}

const SRC_DIR = fileURLToPath(new URL("../src", import.meta.url));
const BUNDLE = fileURLToPath(
  new URL(
    "../../custom_components/powerguesser/panel/powerguesser-panel.js",
    import.meta.url,
  ),
);

// W3C namespace identifiers a Lit SVG/HTML template may legitimately contain.
// Nothing else may be added; never widen this to a host pattern.
const ALLOWLIST = [
  "http://www.w3.org/2000/svg",
  "http://www.w3.org/1999/xhtml",
  "http://www.w3.org/1998/Math/MathML",
  "http://www.w3.org/1999/xlink",
];

const NETWORK_PATTERNS: { name: string; re: RegExp }[] = [
  { name: "fetch", re: /(?<![\w$])fetch\s*\(/g },
  { name: "XMLHttpRequest", re: /(?<![\w$])XMLHttpRequest\b/g },
  { name: "sendBeacon", re: /(?<![\w$])sendBeacon\b/g },
  { name: "new WebSocket", re: /(?<![\w$])new\s+WebSocket\b/g },
  { name: "dynamic import", re: /(?<![\w$])import\s*\(/g },
  { name: "CSS @import", re: /@import\b/g },
  { name: "CSS url(http", re: /url\(\s*['"]?https?:/g },
];

const URL_RE = /https?:\/\/[^\s"'`)]+/g;

function lineAt(text: string, index: number): number {
  let line = 1;
  for (let i = 0; i < index; i += 1) {
    if (text.charCodeAt(i) === 10) {
      line += 1;
    }
  }
  return line;
}

/** Every banned network construct in `text`, with its 1-based line. */
function scanText(text: string): Hit[] {
  const hits: Hit[] = [];
  for (const { name, re } of NETWORK_PATTERNS) {
    for (const match of text.matchAll(re)) {
      hits.push({ line: lineAt(text, match.index ?? 0), pattern: name });
    }
  }
  for (const match of text.matchAll(URL_RE)) {
    const url = match[0];
    if (ALLOWLIST.some((ns) => url === ns || url.startsWith(ns))) {
      continue;
    }
    hits.push({
      line: lineAt(text, match.index ?? 0),
      pattern: `external URL (${url})`,
    });
  }
  return hits.sort((a, b) => a.line - b.line);
}

function listTsFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...listTsFiles(full));
    } else if (entry.isFile() && entry.name.endsWith(".ts")) {
      out.push(full);
    }
  }
  return out;
}

function describe(file: string, hit: Hit): string {
  return `${file}:${hit.line}: ${hit.pattern}`;
}

test("the scanner flags every banned network pattern", () => {
  const planted: [string, string][] = [
    ['const r = await fetch("/api");', "fetch"],
    ["const x = new XMLHttpRequest();", "XMLHttpRequest"],
    ['navigator.sendBeacon("/api", body);', "sendBeacon"],
    ['const ws = new WebSocket("wss://example.test");', "new WebSocket"],
    ['const m = await import("./late.js");', "dynamic import"],
    ['@import url("theme.css");', "CSS @import"],
    ["background: url(http://example.test/a.png);", "CSS url(http"],
    ['const u = "http://example.test/x";', "external URL"],
    ['const u = "https://example.test/x";', "external URL"],
  ];
  for (const [sample, pattern] of planted) {
    const hits = scanText(sample);
    assert.ok(
      hits.some((hit) => hit.pattern.startsWith(pattern)),
      `expected "${pattern}" to be detected in: ${sample}`,
    );
  }
});

test("an allowlisted namespace alone is not flagged", () => {
  for (const ns of ALLOWLIST) {
    assert.deepEqual(
      scanText(`const namespace = "${ns}";`),
      [],
      `allowlisted namespace ${ns} must not be flagged`,
    );
  }
});

test("the panel source and the committed bundle make no external call", () => {
  const files = listTsFiles(SRC_DIR);
  assert.ok(files.length > 0, "the scanner must read at least one source file");
  assert.ok(
    files.some((file) => relative(SRC_DIR, file) === "panel.ts"),
    "the scanned set must contain src/panel.ts",
  );

  const bundleSource = readFileSync(BUNDLE, "utf8");
  assert.ok(bundleSource.length > 0, "the committed bundle must be non-empty");

  const violations = [
    ...files.flatMap((file) =>
      scanText(readFileSync(file, "utf8")).map((hit) => describe(file, hit)),
    ),
    ...scanText(bundleSource).map((hit) => describe(BUNDLE, hit)),
  ];
  assert.deepEqual(
    violations,
    [],
    `external network surface found:\n${violations.join("\n")}`,
  );
});
