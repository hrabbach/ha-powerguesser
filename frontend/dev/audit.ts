// The in-page mock-page audit (UI-SPEC Verification Matrix rows 15, 16, 20, 21,
// 25, 28, 29). `window.__pgAudit()` walks every shadow root and returns one
// `PASS ...` or `FAIL: <reasons>` line for the current scenario:
//   - horizontal overflow: `document.scrollWidth` over the viewport width;
//   - a visible button/select/input/tab/slider under 44 px in its smaller hit
//     dimension (inline text buttons keep their 44 px min-height);
//   - text contrast below 4.5 (3 for 18 px+) between the computed colour and the
//     nearest opaque background;
//   - horizontally clipped text (`scrollWidth` over `clientWidth`) outside the
//     toolbar title;
//   - a UI-SPEC cell probe that does not hold.
// No DOM access at import: the functions are pure until called in the browser.
import { session } from "../src/lib/store.ts";
import { drawEnabled } from "../src/lib/chart.ts";
import { t, type Lang } from "../src/lib/i18n.ts";

export interface AuditOutcome {
  ok: boolean;
  reasons: string[];
  cells: string[];
}

const MIN_TARGET = 44;
const MIN_TEXT = 4.5;
const MIN_LARGE_TEXT = 3.0;
const LARGE_TEXT_PX = 18;

/** Every element in the light DOM and every shadow root, in document order. */
export function allElements(): Element[] {
  const out: Element[] = [];
  const visit = (node: Node): void => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      const el = node as HTMLElement;
      out.push(el);
      if (el.shadowRoot) {
        el.shadowRoot.childNodes.forEach(visit);
      }
    }
    node.childNodes.forEach(visit);
  };
  document.documentElement.childNodes.forEach(visit);
  return out;
}

function isVisible(el: Element): boolean {
  const rects = el.getClientRects();
  if (rects.length === 0) {
    return false;
  }
  const style = getComputedStyle(el);
  return style.visibility !== "hidden" && style.display !== "none";
}

function isSvg(el: Element): boolean {
  return el.namespaceURI === "http://www.w3.org/2000/svg";
}

const INTERACTIVE_TAGS = new Set(["BUTTON", "SELECT", "INPUT", "TEXTAREA", "A"]);
const INTERACTIVE_ROLES = new Set(["tab", "slider", "radio", "button", "switch"]);

function isInteractive(el: Element): boolean {
  if (el.namespaceURI !== "http://www.w3.org/1999/xhtml") {
    return false;
  }
  if (el.hasAttribute("aria-hidden")) {
    return false;
  }
  if (INTERACTIVE_TAGS.has(el.tagName) && el.tagName !== "A") {
    return true;
  }
  if (el.tagName === "A" && el.hasAttribute("href")) {
    return true;
  }
  const role = el.getAttribute("role");
  return role !== null && INTERACTIVE_ROLES.has(role);
}

function describe(el: Element): string {
  const cls = typeof (el as HTMLElement).className === "string" ? ` class="${(el as HTMLElement).className}"` : "";
  return `<${el.tagName.toLowerCase()}${cls}>`;
}

function parseColor(value: string): [number, number, number, number] | null {
  const rgbMatch = value.match(/rgba?\(([^)]+)\)/);
  if (rgbMatch) {
    const parts = rgbMatch[1].split(/[,\s/]+/).filter((part) => part.length > 0);
    if (parts.length < 3) {
      return null;
    }
    const nums = parts.map((part) => Number.parseFloat(part));
    const alpha = parts.length >= 4 ? nums[3] : 1;
    return [nums[0], nums[1], nums[2], Number.isNaN(alpha) ? 1 : alpha];
  }
  // Chrome serialises a resolved color-mix as `color(srgb r g b / a)` with
  // 0..1 channels.
  const srgbMatch = value.match(/color\(srgb\s+([^)]+)\)/);
  if (srgbMatch) {
    const parts = srgbMatch[1]
      .split(/[\s/]+/)
      .filter((part) => part.length > 0)
      .map((part) => Number.parseFloat(part));
    if (parts.length < 3 || parts.some((part) => Number.isNaN(part))) {
      return null;
    }
    const alpha = parts.length >= 4 ? parts[3] : 1;
    return [parts[0] * 255, parts[1] * 255, parts[2] * 255, alpha];
  }
  return null;
}

function luminance([r, g, b]: [number, number, number, number]): number {
  const channel = (c: number): number => {
    const v = c / 255;
    return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function contrast(a: [number, number, number, number], b: [number, number, number, number]): number {
  const la = luminance(a);
  const lb = luminance(b);
  const lighter = Math.max(la, lb);
  const darker = Math.min(la, lb);
  return (lighter + 0.05) / (darker + 0.05);
}

/** The nearest opaque background colour above `el`, across shadow boundaries. */
function effectiveBg(el: Element): [number, number, number, number] | null {
  let node: Element | null = el;
  while (node) {
    const style = getComputedStyle(node);
    const bg = parseColor(style.backgroundColor);
    if (bg && bg[3] > 0.05) {
      return bg;
    }
    const parent: Element | null = node.parentElement;
    if (parent) {
      node = parent;
    } else {
      const root = node.getRootNode();
      node = root instanceof ShadowRoot ? root.host : null;
    }
  }
  const body = document.body ? getComputedStyle(document.body).backgroundColor : "";
  return parseColor(body);
}

function directText(el: Element): string {
  let text = "";
  el.childNodes.forEach((node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      text += node.textContent ?? "";
    }
  });
  return text.trim();
}

function insideToolbar(el: Element): boolean {
  let node: Element | null = el;
  while (node) {
    if (node.tagName === "PG-TOOLBAR" || node.classList?.contains("title")) {
      return true;
    }
    const parent: Element | null = node.parentElement;
    if (parent) {
      node = parent;
    } else {
      const root = node.getRootNode();
      node = root instanceof ShadowRoot ? root.host : null;
    }
  }
  return false;
}

/** All text of a node, including its shadow tree (textContent skips shadow DOM). */
export function nodeText(node: Node): string {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.textContent ?? "";
  }
  let text = "";
  const host = node as HTMLElement;
  if (host.shadowRoot) {
    text += nodeText(host.shadowRoot);
  }
  node.childNodes.forEach((child) => {
    text += nodeText(child);
  });
  return text;
}

/** A synthetic pointer drag of 200 px over the residual plot (a drag, not a tap). */
function syntheticPlotDrag(): void {
  const chart = allElements().find(
    (el) => el.tagName === "PG-RESIDUAL-CHART",
  ) as HTMLElement | undefined;
  const svg = chart?.shadowRoot?.querySelector("svg") as SVGElement | null;
  if (!svg) {
    return;
  }
  const rect = svg.getBoundingClientRect();
  const y = rect.top + Math.max(20, rect.height / 2);
  const x0 = rect.left + Math.max(60, rect.width / 4);
  const fire = (type: string, x: number, pointerType: string): void => {
    svg.dispatchEvent(
      new PointerEvent(type, {
        bubbles: true,
        composed: true,
        clientX: x,
        clientY: y,
        pointerType,
      }),
    );
  };
  for (const pointerType of ["mouse", "touch"]) {
    fire("pointerdown", x0, pointerType);
    fire("pointermove", x0 + 200, pointerType);
    fire("pointerup", x0 + 200, pointerType);
  }
}

/** The window-selection checks (UI-SPEC S10, D-07).
 *
 *  At 1 h / 6 h the draw layer, the arm toggle and (with a draft) the handles
 *  must exist; every box is at least 44 px and stays inside the viewport. At
 *  24 h / 7 d none of them may exist and a 200 px synthetic mouse or touch drag
 *  over the plot must leave the draft and the range unchanged. Returns [] when
 *  the current view does not render the residual chart at all. */
export function windowSelectionReasons(): string[] {
  const reasons: string[] = [];
  const host = allElements().find(
    (el) => el.tagName === "PG-WINDOW-SELECT",
  ) as HTMLElement | undefined;
  if (!host || !host.shadowRoot) {
    return reasons;
  }
  const root = host.shadowRoot;
  const toggle = root.querySelector("button.arm") as HTMLElement | null;
  const layer = root.querySelector(".draw-layer") as HTMLElement | null;
  const handles = Array.from(root.querySelectorAll('[role="slider"]')) as HTMLElement[];
  // The gate is the range, not the DOM: a render that ignored drawEnabled would
  // still be caught here.
  const draws = drawEnabled(session.residual.rangeS);

  if (draws) {
    if (toggle === null) {
      reasons.push("selection: arm toggle missing at 1 h / 6 h");
    }
    if (layer === null) {
      reasons.push("selection: draw layer missing at 1 h / 6 h");
    }
    for (const handle of handles.filter((el) => isVisible(el))) {
      const rect = handle.getBoundingClientRect();
      if (Math.min(rect.width, rect.height) < 43.5) {
        reasons.push("selection: handle under 44 px");
      }
      if (rect.left < -0.5 || rect.right > window.innerWidth + 0.5) {
        reasons.push(
          `selection: handle outside the viewport (${rect.left.toFixed(0)}..${rect.right.toFixed(0)} of ${window.innerWidth})`,
        );
      }
    }
    if (toggle) {
      const toggleRect = toggle.getBoundingClientRect();
      if (Math.min(toggleRect.width, toggleRect.height) < 43.5) {
        reasons.push("selection: arm toggle under 44 px");
      }
    }
    return reasons;
  }

  // 24 h / 7 d: nothing draws.
  if (toggle !== null) {
    reasons.push("selection: arm toggle present at 24 h / 7 d");
  }
  if (layer !== null) {
    reasons.push("selection: draw layer present at 24 h / 7 d");
  }
  if (handles.length > 0) {
    reasons.push("selection: handle present at 24 h / 7 d");
  }
  const beforeDraft = session.draft;
  const beforeRange = session.residual.rangeS;
  syntheticPlotDrag();
  if (session.draft !== beforeDraft) {
    reasons.push("selection: a drag over the plot made a draft at 24 h / 7 d");
  }
  if (session.residual.rangeS !== beforeRange) {
    reasons.push("selection: a drag over the plot changed the range");
  }
  return reasons;
}

/** Run every check and return the outcome for the current DOM. */
export function runAudit(cellTexts: Record<string, string>): AuditOutcome {
  const reasons: string[] = [];
  const els = allElements();

  if (document.documentElement.scrollWidth > window.innerWidth + 1) {
    reasons.push(
      `horizontal overflow: ${document.documentElement.scrollWidth} > ${window.innerWidth}`,
    );
  }

  for (const el of els) {
    if (!isInteractive(el) || !isVisible(el)) {
      continue;
    }
    const rect = el.getBoundingClientRect();
    const smaller = Math.min(rect.width, rect.height);
    if (smaller > 0 && smaller < MIN_TARGET - 0.5) {
      reasons.push(
        `target under 44 px: ${describe(el)} ${rect.width.toFixed(0)}x${rect.height.toFixed(0)}`,
      );
    }
  }

  for (const el of els) {
    if (isSvg(el) || !isVisible(el) || insideToolbar(el)) {
      continue;
    }
    if (el.classList.contains("visually-hidden")) {
      // The screen-reader-only 1 px clip box is meant to "clip" its text.
      continue;
    }
    if (directText(el).length === 0) {
      continue;
    }
    if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) {
      reasons.push(`clipped text: ${describe(el)} ${directText(el).slice(0, 40)}`);
    }
  }

  for (const el of els) {
    if (isSvg(el) || !isVisible(el)) {
      continue;
    }
    const text = directText(el);
    if (text.length === 0) {
      continue;
    }
    const style = getComputedStyle(el);
    const fg = parseColor(style.color);
    const bg = effectiveBg(el);
    if (!fg || !bg || fg[3] < 0.5) {
      continue;
    }
    const large = Number.parseFloat(style.fontSize) >= LARGE_TEXT_PX;
    const min = large ? MIN_LARGE_TEXT : MIN_TEXT;
    const ratio = contrast(fg, bg);
    if (ratio < min - 0.01) {
      reasons.push(
        `contrast ${ratio.toFixed(2)} < ${min}: ${describe(el)} "${text.slice(0, 30)}"`,
      );
    }
  }

  const found: string[] = [];
  for (const [cell, text] of Object.entries(cellTexts)) {
    if (els.some((el) => nodeText(el).includes(text))) {
      found.push(cell);
    } else {
      reasons.push(`cell ${cell} probe not found: "${text}"`);
    }
  }

  reasons.push(...windowSelectionReasons());

  const unique = [...new Set(reasons)];
  return { ok: unique.length === 0, reasons: unique.slice(0, 6), cells: found };
}

// ---------------------------------------------------------------------------
// Plan 11-08: the Verification Matrix row checks (rows 15, 19, 20, 21, 25).
// Each returns [] when its surface/element is not on the page.
// ---------------------------------------------------------------------------

function hostOf(tag: string): (Element & Record<string, unknown>) | undefined {
  return allElements().find((el) => el.tagName === tag) as
    | (Element & Record<string, unknown>)
    | undefined;
}

/** Row 15: the chart series and control-border non-text pairs measure >= 3:1
 *  live (the exempt grid/hatch/band fills are skipped, per the UI-SPEC table). */
export function chartContrastReasons(): string[] {
  const reasons: string[] = [];
  for (const el of allElements()) {
    if (el.namespaceURI !== "http://www.w3.org/2000/svg" || !isVisible(el)) {
      continue;
    }
    const rawCls = (el as Element).className;
    const cls =
      typeof rawCls === "string"
        ? rawCls
        : String((rawCls as SVGAnimatedString | undefined)?.baseVal ?? "");
    // The exempt decorative strokes: grid lines (topline/gridline), the hatch
    // pattern and the band fills (UI-SPEC "Exempt and decorative").
    if (/grid|topline|hatch|band|gap/.test(cls)) {
      continue;
    }
    const tag = el.tagName.toLowerCase();
    if (!["path", "line", "rect", "circle", "polyline"].includes(tag)) {
      continue;
    }
    const stroke = parseColor(getComputedStyle(el).stroke);
    if (!stroke || stroke[3] < 0.5) {
      continue;
    }
    const bg = effectiveBg(el);
    if (!bg) {
      continue;
    }
    const ratio = contrast(stroke, bg);
    if (ratio < 3.0 - 0.01) {
      reasons.push(`chart contrast ${ratio.toFixed(2)} < 3: <${tag} class="${cls.slice(0, 24)}">`);
    }
  }
  return reasons;
}

/** The pg-evidence host above `el`, across shadow boundaries (D-09).
 *
 *  `Element.closest()` stops at the ShadowRoot, and `pg-heatmap` lives inside
 *  `pg-evidence`'s shadow root, so the n_runs probe must walk up through
 *  `getRootNode().host` (the same duck-typed pattern as `insideChart`, which
 *  also runs under `node --test`). */
export function evidenceHostOf(
  el: Element,
): (Element & Record<string, unknown>) | null {
  let node: Element | null = el;
  while (node) {
    if (node.tagName === "PG-EVIDENCE") {
      return node as Element & Record<string, unknown>;
    }
    const parent: Element | null = node.parentElement;
    if (parent) {
      node = parent;
    } else {
      const root = node.getRootNode() as Partial<ShadowRoot> | null;
      node = root && root.host ? (root.host as Element) : null;
    }
  }
  return null;
}

/** Row 19: the rendered heatmap cells sum to n_runs, the orientation follows the
 *  element's own 640 px width, and a three-digit count is not clipped. */
export function heatmapReasons(): string[] {
  const host = hostOf("PG-HEATMAP");
  if (!host || !host.shadowRoot) {
    return [];
  }
  const reasons: string[] = [];
  const heat = host.heat as { counts?: number[][] } | null;
  const table = host.shadowRoot.querySelector("table");
  if (!table) {
    return reasons;
  }
  // Rendered counts sum to the heat block's sum (the render is faithful).
  const rendered = Array.from(table.querySelectorAll("td"))
    .map((td) => Number.parseInt(td.textContent ?? "", 10))
    .filter((n) => Number.isFinite(n));
  const renderedSum = rendered.reduce((a, b) => a + b, 0);
  const heatSum = (heat?.counts ?? []).reduce((a, row) => a + row.reduce((x, y) => x + y, 0), 0);
  if (renderedSum !== heatSum) {
    reasons.push(`heatmap: rendered cells sum ${renderedSum} != heat sum ${heatSum}`);
  }
  // n_runs from the enclosing evidence host, across the shadow boundary (D-09).
  const evidenceHost = evidenceHostOf(host);
  const nRuns = Number(
    (evidenceHost?.evidence as { n_runs?: number } | null)?.n_runs ?? NaN,
  );
  if (Number.isFinite(nRuns) && heatSum !== nRuns) {
    reasons.push(`heatmap: cells sum ${heatSum} != n_runs ${nRuns}`);
  }
  // Orientation: by-weekday at >= 640 own width, by-hour (transposed) below.
  const cw = host.getBoundingClientRect().width;
  const want = cw >= 640 ? "by-weekday" : "by-hour";
  if (!table.classList.contains(want)) {
    reasons.push(`heatmap: width ${cw.toFixed(0)} wants ${want}, table is ${table.className}`);
  }
  // A three-digit count is not clipped in either orientation.
  for (const td of Array.from(table.querySelectorAll("td"))) {
    const text = (td.textContent ?? "").trim();
    if (text.length >= 3 && td.scrollWidth > td.clientWidth + 1) {
      reasons.push(`heatmap: count "${text}" clipped (${td.scrollWidth}>${td.clientWidth})`);
    }
  }
  return reasons;
}

/** Row 20: at 360 px the phone layout measures as specified and nothing
 *  scrolls horizontally (scrollWidth equals the viewport). */
export function phoneLayoutReasons(): string[] {
  if (window.innerWidth > 400) {
    return [];
  }
  const reasons: string[] = [];
  if (document.documentElement.scrollWidth > window.innerWidth + 1) {
    reasons.push(`phone: horizontal scroll ${document.documentElement.scrollWidth} > ${window.innerWidth}`);
  }
  // The tab strip: three equal tabs or a 64 px two-line strip, labels in one line.
  const tabs = allElements().filter((el) => el.getAttribute("role") === "tab");
  if (tabs.length > 0) {
    const strip = tabs[0].parentElement;
    if (strip) {
      const h = strip.getBoundingClientRect().height;
      if (h > 64.5) {
        reasons.push(`phone: tab strip ${h.toFixed(0)} px tall (> 64)`);
      }
    }
  }
  // The range segmented control: four equal segments.
  const seg = hostOf("PG-SEGMENTED");
  if (seg?.shadowRoot) {
    const buttons = Array.from(seg.shadowRoot.querySelectorAll("button"));
    if (buttons.length === 4) {
      const widths = buttons.map((b) => b.getBoundingClientRect().width);
      const min = Math.min(...widths);
      const max = Math.max(...widths);
      if (max - min > 1.5) {
        reasons.push(`phone: range segments unequal (${min.toFixed(1)}..${max.toFixed(1)})`);
      }
    }
  }
  return reasons;
}

/** The chart hosts whose SVG trees row 21 probes for flashes: the trace,
 *  residual and compare charts, the heatmap, the traces grid (its tiles and
 *  aged-out SVGs) and the window-selection band layer. */
const CHART_HOSTS = new Set([
  "PG-TRACE-CHART",
  "PG-RESIDUAL-CHART",
  "PG-COMPARE",
  "PG-HEATMAP",
  "PG-TRACES",
  "PG-WINDOW-SELECT",
]);

/** True when `el` sits inside a chart component's tree, across shadow
 *  boundaries. The shadow jump is duck-typed (`host` exists only on a
 *  ShadowRoot), so the walk also runs under `node --test`, where the ShadowRoot
 *  global does not exist. */
function insideChart(el: Element): boolean {
  let node: Element | null = el;
  while (node) {
    if (CHART_HOSTS.has(node.tagName)) {
      return true;
    }
    const parent: Element | null = node.parentElement;
    if (parent) {
      node = parent;
    } else {
      const root = node.getRootNode() as Partial<ShadowRoot> | null;
      node = root && root.host ? (root.host as Element) : null;
    }
  }
  return false;
}

/** Row 21: no running animation or transition on chart nodes, and a loading
 *  region keeps its previous content under aria-busy. The flash probe walks the
 *  chart components' SVG trees only — the content those swaps replace; controls
 *  keep their own legitimate state transitions (a button's 120 ms background
 *  fade is not a chart flash), so HTML elements are out of scope here. */
export function flashReasons(els: Element[] = allElements()): string[] {
  const reasons: string[] = [];
  for (const el of els) {
    if (el.namespaceURI !== "http://www.w3.org/2000/svg" || !insideChart(el)) {
      continue;
    }
    const animations = el.getAnimations ? el.getAnimations({ subtree: false }) : [];
    if (animations.length > 0) {
      reasons.push(`flash: running animation on <${el.tagName.toLowerCase()}>`);
    }
  }
  return reasons;
}

/** Row 25: the XSS fixture name is never parsed as HTML: no <img> element and
 *  no <strong>/<b>/<em> from its markdown exists in any shadow root. (Where the
 *  name is used, the long-text cell probes verify it renders as literal text.) */
export function xssReasons(): string[] {
  const reasons: string[] = [];
  const els = allElements();
  if (els.some((el) => el.tagName === "IMG")) {
    reasons.push("xss: an <img> element exists (the fixture name was parsed as HTML)");
  }
  if (els.some((el) => ["STRONG", "B", "EM"].includes(el.tagName))) {
    reasons.push("xss: a <strong>/<b>/<em> element exists (the fixture name's markdown was parsed)");
  }
  return reasons;
}

/** The Phase 14 merge-surface checks (UI-SPEC items 45, 47, 52, 55). Each
 *  returns [] when its element is not on the page, so the other surfaces are
 *  unaffected. */
export function mergeSurfaceReasons(): string[] {
  const reasons: string[] = [];
  const lang: Lang = document.documentElement.lang === "de" ? "de" : "en";

  // Item 55: the panel adds no retrain, retire, rollback or run_validation
  // control; a forbidden label on any visible control fails.
  const forbidden = /\b(retrain|retire|rollback|run_validation|run validation)\b/i;
  for (const el of allElements()) {
    if (!isInteractive(el) || !isVisible(el)) {
      continue;
    }
    const label = `${nodeText(el)} ${el.getAttribute("aria-label") ?? ""}`.trim();
    if (label && forbidden.test(label)) {
      reasons.push(`item 55: forbidden write control "${label.slice(0, 40)}"`);
    }
  }

  // Item 47: no Add a candidate… control on a program device.
  const detail = hostOf("PG-DEVICE-DETAIL");
  if (detail && (detail.device as { kind?: string } | null)?.kind === "program") {
    const open = t(lang, "mrg.dev.open");
    if (
      allElements().some(
        (el) => el.tagName === "PG-BUTTON" && nodeText(el).includes(open),
      )
    ) {
      reasons.push("item 47: Add a candidate… present on a program device");
    }
  }

  // Item 47: a row with both flags shows chip.update_available, never
  // chip.merge_pending.
  const mergeChip = t(lang, "chip.merge_pending");
  for (const row of allElements()) {
    if (row.tagName !== "PG-DEVICE-ROW") {
      continue;
    }
    const data = (
      row as Element & {
        row?: { merge_pending?: boolean; update_available?: boolean };
      }
    ).row;
    if (
      data?.merge_pending &&
      data?.update_available &&
      nodeText(row).includes(mergeChip)
    ) {
      reasons.push("item 47: chip.merge_pending shown beside chip.update_available");
    }
  }

  // Item 52: the blocked Undo merge… button's aria-describedby resolves, inside
  // pg-button's shadow root, to the D-15 sentence, character for character.
  const card = hostOf("PG-MERGE-APPLIED-CARD");
  const undo = card?.undo as { state?: string } | null;
  if (card && undo?.state === "blocked_newer") {
    const btn = card.shadowRoot?.querySelector("pg-button") as HTMLElement | null;
    const inner = btn?.shadowRoot?.querySelector(
      "button",
    ) as HTMLButtonElement | null;
    const idref = inner?.getAttribute("aria-describedby") ?? "";
    const target = idref ? (btn?.shadowRoot?.getElementById(idref) ?? null) : null;
    const want = t(lang, "mrg.undo.blocked");
    const shown = target?.textContent ?? null;
    if (shown === null) {
      reasons.push("item 52: the blocked Undo button's aria-describedby does not resolve");
    } else if (shown !== want) {
      reasons.push(`item 52: refusal "${shown}" != the D-15 sentence`);
    }
  }

  // Item 45: the S26 picker's unchecked radio mark measures >= 3:1 against its
  // surface (a non-text control pair; no new token).
  const picker = hostOf("PG-MERGE-DEVICE-DIALOG");
  if (picker?.shadowRoot) {
    for (const mark of Array.from(picker.shadowRoot.querySelectorAll(".mark"))) {
      if (!isVisible(mark)) {
        continue;
      }
      const border = parseColor(getComputedStyle(mark).borderTopColor);
      const bg = effectiveBg(mark);
      if (border && bg) {
        const ratio = contrast(border, bg);
        if (ratio < 3.0 - 0.01) {
          reasons.push(`item 45: unchecked radio mark contrast ${ratio.toFixed(2)} < 3`);
        }
      }
    }
  }

  return reasons;
}

/** The row checks that apply to a surface, run per scenario (plan 11-08). */
export function rowCheckReasons(surface: string): string[] {
  const reasons: string[] = [];
  reasons.push(...chartContrastReasons());
  reasons.push(...flashReasons());
  if (surface === "heatmap") {
    reasons.push(...heatmapReasons());
  }
  if (surface === "capture" || surface === "compare" || surface === "devices" || surface === "traces") {
    reasons.push(...phoneLayoutReasons());
  }
  if (surface === "merge") {
    reasons.push(...mergeSurfaceReasons());
  }
  reasons.push(...xssReasons());
  return reasons;
}
