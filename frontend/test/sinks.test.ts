// D-06 unsafe-sink guard over frontend/src (T-10-09).
//
// A stored-XSS injection through a candidate name (or any other hostile text)
// rendered in the Home Assistant origin with an admin token is the highest
// frontend threat this phase carries. The durable defence is that the panel
// binds data only through Lit text bindings; this lint fails CI the moment a
// source file reaches for an unsafe directive, a DOM HTML sink, the
// eval-family, or a data-driven `href`/`src`/`style` binding.
//
// The scanner is a function over text, so the planted strings in the test run
// through exactly the same code as the real files. The behavioural backstops
// are the XSS round trips (plans 10-05, 10-07) and UI-SPEC Verification
// Matrix 9.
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

const UNSAFE_PATTERNS: { name: string; re: RegExp }[] = [
  {
    name: "unsafe Lit directive",
    re: /(?<![\w$])(unsafeHTML|unsafeSVG|unsafeCSS|unsafeStatic)\b/g,
  },
  { name: "lit/static-html module", re: /lit\/static-html/g },
  { name: "innerHTML", re: /(?<![\w$])innerHTML\b/g },
  { name: "outerHTML", re: /(?<![\w$])outerHTML\b/g },
  { name: "insertAdjacentHTML", re: /(?<![\w$])insertAdjacentHTML\b/g },
  { name: "document.write", re: /(?<![\w$])document\s*\.\s*write\b/g },
  { name: "eval", re: /(?<![\w$])eval\s*\(/g },
  { name: "new Function", re: /(?<![\w$])new\s+Function\b/g },
];

// An `href` / `src` / `style` attribute whose value contains a template
// interpolation, in unquoted (`href=${url}`), quoted (`src="${url}"`) and
// partly literal (`style="left: ${x}px"`) form.
const ATTRIBUTE_BINDING =
  /(?<![-\w$.])(href|src|style)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/g;

function lineAt(text: string, index: number): number {
  let line = 1;
  for (let i = 0; i < index; i += 1) {
    if (text.charCodeAt(i) === 10) {
      line += 1;
    }
  }
  return line;
}

/** Every banned construct in `text`, with its 1-based line. */
function scanText(text: string): Hit[] {
  const hits: Hit[] = [];
  for (const { name, re } of UNSAFE_PATTERNS) {
    for (const match of text.matchAll(re)) {
      hits.push({ line: lineAt(text, match.index ?? 0), pattern: name });
    }
  }
  for (const match of text.matchAll(ATTRIBUTE_BINDING)) {
    if (match[2].includes("${")) {
      hits.push({
        line: lineAt(text, match.index ?? 0),
        pattern: "data-driven attribute binding",
      });
    }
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
  return `${relative(SRC_DIR, file)}:${hit.line}: ${hit.pattern}`;
}

test("the scanner flags every banned sink pattern", () => {
  const planted: [string, string][] = [
    ['import { unsafeHTML } from "lit/directives/unsafe-html.js";', "unsafe Lit directive"],
    ['import { unsafeSVG } from "lit/directives/unsafe-svg.js";', "unsafe Lit directive"],
    ['const css = unsafeCSS("a{b:c}");', "unsafe Lit directive"],
    ['const tag = unsafeStatic("div");', "unsafe Lit directive"],
    ['import "lit/static-html.js";', "lit/static-html module"],
    ["this._el.innerHTML = value;", "innerHTML"],
    ["this._el.outerHTML = value;", "outerHTML"],
    ["this._el.insertAdjacentHTML('beforeend', value);", "insertAdjacentHTML"],
    ["document.write('<b>');", "document.write"],
    ["eval('1 + 1');", "eval"],
    ["const f = new Function('return 1');", "new Function"],
    ["html`<a href=${url}>x</a>`;", "data-driven attribute binding"],
    ["html`<img src='${url}'>`;", "data-driven attribute binding"],
    ["html`<div style=\"left: ${x}px\">x</div>`;", "data-driven attribute binding"],
  ];
  for (const [sample, pattern] of planted) {
    const hits = scanText(sample);
    assert.ok(
      hits.some((hit) => hit.pattern === pattern),
      `expected "${pattern}" to be detected in: ${sample}`,
    );
  }
});

test("the scanner leaves clean markup and text alone", () => {
  const clean = [
    'html`<a href="https://example.test/page">link</a>`;',
    "html`<a href=\"#\" @click=${this._onAction}>link</a>`;",
    "html`<span class=\"name\">${this.name}</span>`;",
    "const label = 'this mentions innerHTMLlike in a word';",
    "const other = myinnerHTML;",
    ".action { background: var(--pg-hover); }",
  ];
  for (const sample of clean) {
    assert.deepEqual(scanText(sample), [], `unexpected hit in: ${sample}`);
  }
});

test("frontend/src uses no unsafe sink", () => {
  const files = listTsFiles(SRC_DIR);
  assert.ok(files.length > 0, "the scanner must read at least one file");
  assert.ok(
    files.some((file) => relative(SRC_DIR, file) === "panel.ts"),
    "the scanned set must contain src/panel.ts",
  );

  const violations = files.flatMap((file) =>
    scanText(readFileSync(file, "utf8")).map((hit) => describe(file, hit)),
  );
  assert.deepEqual(violations, [], `unsafe sinks found:\n${violations.join("\n")}`);
});
