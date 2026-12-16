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

// The two privacy-document links of the data-use card (Phase 17, S42, OQ-7), the
// ONLY external URLs the panel may carry. Unlike ALLOWLIST above (a prefix match
// for namespace identifiers) every entry here is matched by strict equality of
// the whole URL as the scanner extracts it: a longer URL, a different path, a
// query string or a different host is a hit even when it starts with one of
// these. Both appear as literal static anchors in pg-share-privacy-card.ts.
const EXACT_URLS = [
  "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md",
  "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.de.md",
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
    if (EXACT_URLS.some((exact) => url === exact)) {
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

test("the exact-match list holds exactly the two privacy-document URLs and each passes alone (S42, OQ-7)", () => {
  assert.deepEqual(EXACT_URLS, [
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.de.md",
  ]);
  for (const url of EXACT_URLS) {
    assert.deepEqual(scanText(`const u = "${url}";`), [], `${url} is allowed whole`);
    assert.deepEqual(scanText(`<a href="${url}" target="_blank">x</a>`), [], "as a literal anchor too");
  }
  assert.ok(
    !ALLOWLIST.some((ns) => ns.includes("github.com")),
    "the prefix-matched namespace list never gains a host",
  );
});

test("a near-miss of an allowed document URL and any other https URL are still hits (T-17-35)", () => {
  const nearMisses = [
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md.x",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.mdx",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md/",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md?x=1",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.de.md#top",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.fr.md",
    "https://github.com/hrabbach/ha-powerguesser/blob/main/docs/OTHER.md",
    "https://github.com/hrabbach/ha-powerguesser",
    "http://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md",
    "https://example.test/PRIVACY.md",
    "https://collect.example.test/api/v1/upload",
  ];
  for (const url of nearMisses) {
    const hits = scanText(`const u = "${url}";`);
    assert.ok(
      hits.some((hit) => hit.pattern.startsWith("external URL")),
      `expected ${url} to be a hit`,
    );
  }
});

test("the privacy-document anchors are the only external URLs in the source and the bundle carries both (S42)", () => {
  const found: string[] = [];
  for (const file of listTsFiles(SRC_DIR)) {
    const text = readFileSync(file, "utf8");
    const name = relative(SRC_DIR, file).split("\\").join("/");
    for (const match of text.matchAll(URL_RE)) {
      if (EXACT_URLS.some((exact) => match[0] === exact)) {
        found.push(`${name} ${match[0]}`);
      }
    }
  }
  assert.deepEqual(
    found.sort(),
    EXACT_URLS.map((url) => `components/pg-share-privacy-card.ts ${url}`).sort(),
    "both URLs live in pg-share-privacy-card.ts alone, once each",
  );
  const bundle = readFileSync(BUNDLE, "utf8");
  for (const url of EXACT_URLS) {
    assert.ok(bundle.includes(url), `the committed bundle carries ${url}`);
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

// --- Phase 20 (review #10): the export leak scan's absolute-path rule --------
//
// ci/export_github.sh refuses the GitHub export when the committed panel bundle
// holds an absolute-looking path: BUNDLE_PATH_PATTERN matches a quoted,
// whitespace-, `//`- or `*`-delimited `/word/word`. A hardcoded HA route literal
// such as a quoted /config/... must therefore never reach the bundle (the paths
// are assembled at runtime in panel.ts). tests/scripts/test_export_github.py
// runs the real scan in CI; this is the local regression guard.
const BUNDLE_ABS_PATH_RE = /(?:^|["'`\s]|\/\/|\*)\/[A-Za-z0-9._-]+\/[A-Za-z0-9._-]/g;

/** Every absolute-path hit of the export rule in `text`. */
function absolutePathHits(text: string): string[] {
  return [...text.matchAll(BUNDLE_ABS_PATH_RE)].map((match) => match[0]);
}

test("the export rule flags a quoted HA route and spares a relative path (review #10)", () => {
  // The rule matches the minimal `/word/word` window, exactly as `grep -aE` does
  // in the export (which is why its ERROR line never prints the matched text).
  const route = absolutePathHits('const p = "/config/repairs";');
  assert.equal(route.length, 1, "a quoted /config/route is one hit");
  assert.ok(route[0].startsWith('"/config/'), route[0]);

  const deep = absolutePathHits(
    'const p = "/config/integrations/integration/powerguesser";',
  );
  assert.equal(deep.length, 1, "a longer quoted route is one hit");
  assert.ok(deep[0].startsWith('"/config/'), deep[0]);

  assert.deepEqual(
    absolutePathHits('const p = "config/repairs";'),
    [],
    "a relative path is spared",
  );
  assert.deepEqual(
    absolutePathHits('const p = [B, "repairs"].join("/");'),
    [],
    "a joined path is spared",
  );
});

test("the committed panel bundle holds no absolute path the export refuses (review #10)", () => {
  const bundle = readFileSync(BUNDLE, "utf8");
  assert.ok(bundle.length > 0, "the committed bundle must be non-empty");
  const hits = [...new Set(absolutePathHits(bundle))];
  assert.deepEqual(
    hits,
    [],
    `the export would refuse the bundle for these absolute paths:\n${hits.join("\n")}`,
  );
});
