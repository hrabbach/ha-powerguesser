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
import type { ShareState } from "../src/lib/api.ts";
import type { StringKey } from "../src/i18n/en.ts";
import { formatBytes, formatWhen } from "../src/lib/format.ts";
import { CONSENT_TEXT_VERSION, PRIVACY_FACTS, privacyFact } from "../src/lib/privacy-facts.ts";
import {
  downloadReason,
  renewalItems,
  shareViewState,
  statusRows,
  uploadCardState,
  uploadNowState,
} from "../src/lib/share-view.ts";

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

/** True when `el` sits inside a screen-reader-only box: an ancestor (across shadow
 *  boundaries) that is at most 1 px wide and 1 px high and clips its overflow, the
 *  pattern `.visually-hidden` and the narrow Share table header use. Its text is
 *  meant to be clipped, so the clipped-text probe skips it. */
function insideScreenReaderOnly(el: Element): boolean {
  let node: Element | null = el;
  while (node) {
    const rect = node.getBoundingClientRect();
    const style = getComputedStyle(node);
    if (
      rect.width <= 1.5 &&
      rect.height <= 1.5 &&
      (style.overflow === "hidden" || style.clipPath !== "none")
    ) {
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
      // So is every cell inside one (the Share contents table keeps its header
      // row for assistive technology below CW 540 and hides it this way).
      if (insideScreenReaderOnly(el)) {
        continue;
      }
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
  // The tab strip: one 48 px row of whole labels, every tab at least 44 px wide
  // with no clipped label (D-36).
  const tabs = allElements().filter((el) => el.getAttribute("role") === "tab");
  if (tabs.length > 0) {
    const strip = tabs[0].parentElement;
    if (strip) {
      const h = strip.getBoundingClientRect().height;
      if (h > 48.5) {
        reasons.push(`phone: tab strip ${h.toFixed(0)} px tall (> 48)`);
      }
    }
    for (const tab of tabs) {
      if (tab.getBoundingClientRect().width < 44) {
        reasons.push(`phone: tab ${tab.getBoundingClientRect().width.toFixed(0)} px wide (< 44)`);
      }
      const el = tab as HTMLElement;
      if (el.scrollWidth > el.clientWidth + 1) {
        reasons.push(`phone: tab label clipped (${el.scrollWidth} > ${el.clientWidth})`);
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

/** The tab strip's layout at every audited width (D-36, D-38): no tab overflows
 *  the strip, the strip never scrolls, and every tab's minimum width tracks the
 *  pg-tabs host (44 px flexible below 648 px, 120 px fixed from 648 px). In the
 *  600-647 px band (the 640x450 band-probe cell) the host must land inside the
 *  band and use the flexible layout, so the probe cannot silently stop covering
 *  D-38. If a fix ever moves the 640 cell's host outside the band, add a
 *  viewport whose host lands inside it to the surface rather than weakening this
 *  reason. */
export function tabStripReasons(): string[] {
  const reasons: string[] = [];
  const tabs = allElements().filter((el) => el.getAttribute("role") === "tab");
  if (tabs.length === 0) {
    return reasons;
  }
  const strip = tabs[0].parentElement;
  if (!strip) {
    return reasons;
  }
  const stripRect = strip.getBoundingClientRect();
  const padEnd = Number.parseFloat(getComputedStyle(strip).paddingInlineEnd) || 0;
  const contentRight = stripRect.right - padEnd;
  for (const tab of tabs) {
    const rect = tab.getBoundingClientRect();
    if (rect.right > contentRight + 1) {
      reasons.push(
        `tabstrip: tab "${nodeText(tab).trim()}" overflows the strip (${rect.right.toFixed(0)} > ${contentRight.toFixed(0)})`,
      );
    }
  }
  if (strip.scrollWidth > strip.clientWidth) {
    reasons.push(`tabstrip: strip scrolls (${strip.scrollWidth} > ${strip.clientWidth})`);
  }
  // The layout matches the pg-tabs host width: 44 px flexible below 648 px,
  // 120 px fixed from 648 px (D-38).
  const host = tabStripHost(strip);
  const hostW = host ? host.getBoundingClientRect().width : Number.NaN;
  if (Number.isFinite(hostW)) {
    const wantMin = hostW >= 648 ? 120 : 44;
    for (const tab of tabs) {
      const minW = Number.parseFloat(getComputedStyle(tab).minWidth);
      if (Number.isFinite(minW) && Math.abs(minW - wantMin) > 1) {
        reasons.push(
          `tabstrip: tab min-width ${minW} px != ${wantMin} px at host ${hostW.toFixed(0)}`,
        );
      }
    }
  }
  // The D-38 band probe: a viewport between 600 and 700 px (the 640x450 cell)
  // must land the host inside 600-647 px with the flexible, non-overflowing
  // layout.
  if (window.innerWidth >= 600 && window.innerWidth <= 700) {
    const hostClient = host ? host.clientWidth : Number.NaN;
    if (!(hostClient >= 600 && hostClient <= 647)) {
      reasons.push(
        `tab band: host ${Number.isFinite(hostClient) ? hostClient : "?"} px outside 600-647`,
      );
    } else {
      for (const tab of tabs) {
        const minW = Number.parseFloat(getComputedStyle(tab).minWidth);
        if (Number.isFinite(minW) && Math.abs(minW - 44) > 1) {
          reasons.push(`tab band: tab min-width ${minW} px is not the flexible 44 px`);
        }
      }
    }
  }
  return reasons;
}

/** The `pg-tabs` host above a strip, across the shadow boundary. */
function tabStripHost(strip: Element): Element | null {
  let node: Element | null = strip;
  while (node) {
    if (node.tagName === "PG-TABS") {
      return node;
    }
    const parent: Element | null = node.parentElement;
    node =
      parent ??
      ((node.getRootNode() as Partial<ShadowRoot>).host as Element | undefined) ??
      null;
  }
  return null;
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

/** The nearest opaque background colour strictly *behind* `el` (its ancestors,
 *  across shadow boundaries), so a control's own surface is skipped and the card
 *  or dialog it sits on is measured instead. A `.track` inside its component's
 *  shadow root has no `parentElement` (its parent node is the ShadowRoot), so the
 *  walk steps to the host before measuring: starting at `el.parentElement` would
 *  fall straight through to `document.body`. */
function backgroundBehind(el: Element): [number, number, number, number] | null {
  /** The next ancestor, crossing a shadow boundary to the host when needed. */
  const above = (node: Element | null): Element | null => {
    if (node === null) {
      return null;
    }
    const parent: Element | null = node.parentElement;
    if (parent) {
      return parent;
    }
    const root = node.getRootNode() as Partial<ShadowRoot> | null;
    return root && root.host ? (root.host as Element) : null;
  };
  // Skip the element's own surface (the fill's track), then take the first opaque
  // ancestor: the card or dialog the progress bar sits on.
  let node = above(el);
  while (node) {
    const bg = parseColor(getComputedStyle(node).backgroundColor);
    if (bg && bg[3] > 0.05) {
      return bg;
    }
    node = above(node);
  }
  const body = document.body ? getComputedStyle(document.body).backgroundColor : "";
  return parseColor(body);
}

/** The Phase 15 back-fill surface checks (D-08, D-10, D-11). Each returns []
 *  when its element is not on the page, so the other surfaces are unaffected.
 *
 *  - the progressbar carries aria-valuemin and aria-valuetext; the determinate
 *    pair must agree (a bar with aria-valuemax reads aria-valuenow, and a bar
 *    that reads aria-valuenow carries its aria-valuemax — the "Starting…" state
 *    legitimately omits both);
 *  - its fill measures >= 3:1 against the track's background and the
 *    card/dialog surface, while the track's border measures >= 3:1 against that
 *    surface;
 *  - every per-day header cell carries scope="col";
 *  - the acknowledgement checkbox has an accessible name;
 *  - a per-day row's Gaps cell has text;
 *  - neither the dialog nor the card overflows horizontally. */
export function backfillSurfaceReasons(): string[] {
  const reasons: string[] = [];
  const els = allElements();

  for (const host of els) {
    if (host.tagName !== "PG-PROGRESS" || !host.shadowRoot) {
      continue;
    }
    const bar = host.shadowRoot.querySelector(
      '[role="progressbar"]',
    ) as HTMLElement | null;
    if (bar === null) {
      reasons.push("backfill: the progress bar is not a progressbar");
      continue;
    }
    for (const attr of ["aria-valuemin", "aria-valuetext"]) {
      if (!bar.hasAttribute(attr)) {
        reasons.push(`backfill: the progressbar is missing ${attr}`);
      }
    }
    // pg-progress binds aria-valuemax from job.days and aria-valuenow from
    // job.day, and both are null before the first day ("Starting…"), so the two
    // arrive together: a determinate bar (one with a max) must also read a now,
    // and a bar that reads a now must carry its max (review !38).
    const hasMax = bar.hasAttribute("aria-valuemax");
    const hasNow = bar.hasAttribute("aria-valuenow");
    if (hasMax && !hasNow) {
      reasons.push("backfill: the determinate progressbar is missing aria-valuenow");
    } else if (hasNow && !hasMax) {
      reasons.push("backfill: the progressbar is missing aria-valuemax");
    }
    const surface = backgroundBehind(bar);
    const fill = bar.querySelector(".fill") as HTMLElement | null;
    if (fill) {
      const fillColor = parseColor(getComputedStyle(fill).backgroundColor);
      const trackColor = parseColor(getComputedStyle(bar).backgroundColor);
      if (fillColor && trackColor) {
        const ratio = contrast(fillColor, trackColor);
        if (ratio < 3.0 - 0.01) {
          reasons.push(`backfill: progress fill vs track ${ratio.toFixed(2)} < 3`);
        }
      }
      if (fillColor && surface) {
        const ratio = contrast(fillColor, surface);
        if (ratio < 3.0 - 0.01) {
          reasons.push(`backfill: progress fill vs surface ${ratio.toFixed(2)} < 3`);
        }
      }
    }
    const border = parseColor(getComputedStyle(bar).borderTopColor);
    if (border && surface) {
      const ratio = contrast(border, surface);
      if (ratio < 3.0 - 0.01) {
        reasons.push(
          `backfill: progress track border vs surface ${ratio.toFixed(2)} < 3`,
        );
      }
    }
  }

  for (const host of els) {
    if (host.tagName !== "PG-BACKFILL-DIALOG" || !host.shadowRoot) {
      continue;
    }
    const root = host.shadowRoot;
    const table = root.querySelector("table");
    if (table) {
      for (const th of Array.from(table.querySelectorAll("th"))) {
        if (th.getAttribute("scope") !== "col") {
          reasons.push('backfill: a per-day header cell lacks scope="col"');
        }
      }
      for (const row of Array.from(table.querySelectorAll("tbody tr"))) {
        const cells = row.querySelectorAll("td");
        const gaps = cells[cells.length - 1] as HTMLElement | undefined;
        if (gaps && (gaps.textContent ?? "").trim() === "") {
          reasons.push("backfill: a per-day row's Gaps cell has no text");
        }
      }
    }
    const ack = root.querySelector(
      'input[type="checkbox"]',
    ) as HTMLInputElement | null;
    if (ack) {
      const label = ack.closest("label");
      const name = (ack.getAttribute("aria-label") ?? label?.textContent ?? "").trim();
      if (name === "") {
        reasons.push("backfill: the acknowledgement checkbox has no accessible name");
      }
    }
    const dialog = root.querySelector("dialog") as HTMLElement | null;
    if (dialog && dialog.scrollWidth > dialog.clientWidth + 1) {
      reasons.push("backfill: the dialog overflows horizontally");
    }
  }

  for (const host of els) {
    if (host.tagName !== "PG-BACKFILL-CARD" || !host.shadowRoot) {
      continue;
    }
    const card = host.shadowRoot.querySelector(".card") as HTMLElement | null;
    if (card && card.scrollWidth > card.clientWidth + 1) {
      reasons.push("backfill: the card overflows horizontally");
    }
  }

  return reasons;
}

/** The evidence record `main.ts` keeps per scenario (paths fetched, blob anchors
 *  clicked, the text a clipboard stub received, the tab after each key press). */
interface PgAuditState {
  scenario: string;
  fetches: string[];
  downloads: { download: string; href: string }[];
  clipboardText: string | null;
  keyLog: string[];
  /** Every websocket message the panel sent in this scenario, in order. */
  calls: Record<string, unknown>[];
  /** The layout before and after each click of the scenario's steps. */
  presses: { pressed: string | null; before: ShareLayoutSnapshot; after: ShareLayoutSnapshot }[];
}

function auditState(): PgAuditState | null {
  const holder = window as unknown as { __pgState?: PgAuditState };
  return holder.__pgState ?? null;
}

/** The focused element, descending through shadow roots. */
function deepActiveElement(): Element | null {
  let active: Element | null = document.activeElement;
  for (;;) {
    const inner: Element | null | undefined = (active as HTMLElement | null)?.shadowRoot?.activeElement;
    if (!inner) {
      return active;
    }
    active = inner;
  }
}

/** The shadow host of `el`'s root, or null in the light DOM. */
function hostAbove(el: Element): Element | null {
  const root = el.getRootNode() as Partial<ShadowRoot> | null;
  return root && root.host ? (root.host as Element) : null;
}

/** The width a closed native select has for its label: its box less the field
 *  padding and the platform arrow. */
const SELECT_ARROW_PX = 24;

/** The Phase 16 Share surface checks (UI-SPEC items 58-70, 73-75; D-13..D-17,
 *  T-16-42, T-16-43). Reads the live DOM like the other surface checks and
 *  returns [] when the Share tab is not on the page.
 *
 *  - every interactive element is at least 44 x 44 px (both sides);
 *  - at 360 / 320 px the card content measures the viewport less the 66 px of
 *    body padding, card padding and borders (294 at 360 px), nothing scrolls
 *    sideways, and from 600 px the page column is capped at 720 px and starts
 *    where the tab strip starts;
 *  - the five-tab strip shows five tabs, every label inside the viewport, no
 *    forced mid-word break, the selected bar visible;
 *  - no element of the SHA group, and no old SHA, is on the page while the
 *    preview is stale; the SHA is 64 characters in eight groups with no
 *    whitespace, none of them overflowing or breaking;
 *  - Download is aria-disabled with an aria-describedby target whose text is the
 *    visible reason in none, building and stale, exactly as the pure rule says;
 *  - the hour notice exists whenever a contents table does, the window note only
 *    with the window row, and neither has a dismiss control;
 *  - no text reads "anonym" (the file is not anonymous);
 *  - the checkbox mark, the select border and the muted pairs hold 3:1;
 *  - per scenario: the download anchor, the fetched path, the clipboard text, the
 *    selected text of the no-clipboard fallback, the focus after each write, the
 *    offline lock and the tab-strip key sequence. */
export function shareSurfaceReasons(): string[] {
  const reasons: string[] = [];
  const tab = hostOf("PG-SHARE-TAB");
  if (!tab || !tab.shadowRoot) {
    return reasons;
  }
  const lang: Lang = document.documentElement.lang === "de" ? "de" : "en";
  const els = allElements();
  const record = auditState();
  const scenario = record?.scenario ?? "";
  const tabRoot = tab.shadowRoot;

  // Every interactive element: 44 x 44 px on both sides (UI-SPEC item 59).
  for (const el of els) {
    if (!isInteractive(el) || !isVisible(el)) {
      continue;
    }
    const rect = el.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0 && (rect.width < 43.5 || rect.height < 43.5)) {
      reasons.push(
        `share: control under 44 x 44 px: ${describe(el)} ${rect.width.toFixed(0)}x${rect.height.toFixed(0)}`,
      );
    }
  }

  // Layout: card content, column cap, alignment, no sideways scroll (item 69).
  const viewport = document.documentElement.clientWidth;
  const cards = [
    ...Array.from(tabRoot.querySelectorAll(".card")),
    ...[
      "PG-SHARE-CONSENT-CARD",
      "PG-SHARE-CATEGORIES-CARD",
      "PG-SHARE-PREVIEW-CARD",
      "PG-SHARE-PRIVACY-CARD",
      "PG-SHARE-UPLOAD-CARD",
    ].flatMap(
      (name) => {
        const host = hostOf(name);
        const card = host?.shadowRoot?.querySelector(".card");
        return card ? [card] : [];
      },
    ),
  ] as HTMLElement[];
  if (window.innerWidth <= 400) {
    const contents = (): number[] =>
      cards.map((card) => {
        const style = getComputedStyle(card);
        return (
          card.clientWidth -
          Number.parseFloat(style.paddingLeft) -
          Number.parseFloat(style.paddingRight)
        );
      });
    // As rendered: the headless browser keeps a classic 15 px scrollbar, so the
    // layout viewport is narrower than the window and the cards measure the
    // layout viewport less the 66 px of body padding, card padding and borders.
    for (const content of contents()) {
      const want = viewport - 66;
      if (Math.abs(content - want) > 1.01) {
        reasons.push(
          `share: card content ${content.toFixed(1)} px, wanted ${want} px at a ${viewport} px viewport`,
        );
      }
    }
    // Phone reference (UI-SPEC Layout and Placement): with an overlay scrollbar
    // the 360 px window is a 360 px layout and the card content measures 294 px
    // (254 px at 320 px). The scrollbar is hidden for this one measurement.
    const root = document.documentElement;
    const before = root.style.scrollbarWidth;
    root.style.scrollbarWidth = "none";
    const overlay = contents();
    const overlayViewport = root.clientWidth;
    root.style.scrollbarWidth = before;
    for (const content of overlay) {
      const want = window.innerWidth - 66;
      if (overlayViewport !== window.innerWidth || Math.abs(content - want) > 1.01) {
        reasons.push(
          `share: phone reference: card content ${content.toFixed(1)} px of a ${overlayViewport} px layout, wanted ${want} px`,
        );
      }
    }
  }
  const tabRect = tab.getBoundingClientRect();
  const pane = tab.parentElement;
  if (pane) {
    const paneStyle = getComputedStyle(pane);
    const available =
      pane.clientWidth - Number.parseFloat(paneStyle.paddingLeft) - Number.parseFloat(paneStyle.paddingRight);
    const want = Math.min(720, available);
    if (Math.abs(tabRect.width - want) > 1.01) {
      reasons.push(`share: page column ${tabRect.width.toFixed(1)} px, wanted ${want.toFixed(1)} px (cap 720)`);
    }
  }
  const strip = els.filter((el) => el.getAttribute("role") === "tab");
  if (window.innerWidth >= 600 && strip.length > 0) {
    const first = strip[0].getBoundingClientRect().left;
    if (Math.abs(tabRect.left - first) > 1.5) {
      reasons.push(
        `share: page column starts at ${tabRect.left.toFixed(1)} px, the first tab at ${first.toFixed(1)} px`,
      );
    }
  }
  if (tab.scrollWidth > tab.clientWidth + 1) {
    reasons.push(`share: the page scrolls sideways (${tab.scrollWidth} > ${tab.clientWidth})`);
  }

  // The five-tab strip (item 60; D-13/D-36 added the fifth Training tab).
  if (strip.length !== 5) {
    reasons.push(`share: the tab strip has ${strip.length} tabs, wanted 5`);
  }
  for (const el of strip) {
    const rect = el.getBoundingClientRect();
    if (rect.left < -0.5 || rect.right > window.innerWidth + 0.5) {
      reasons.push(`share: tab "${nodeText(el).trim()}" outside the viewport`);
    }
    if (rect.height < 47.5) {
      reasons.push(`share: tab "${nodeText(el).trim()}" ${rect.height.toFixed(0)} px high (< 48)`);
    }
    const style = getComputedStyle(el);
    if (style.wordBreak === "break-all" || style.overflowWrap === "anywhere" || style.overflowWrap === "break-word") {
      reasons.push(`share: tab "${nodeText(el).trim()}" may break mid-word (${style.overflowWrap}/${style.wordBreak})`);
    }
  }
  const selectedTab = strip.find((el) => el.getAttribute("aria-selected") === "true");
  if (selectedTab) {
    const bar = getComputedStyle(selectedTab, "::after");
    if (bar.content === "none" || Number.parseFloat(bar.height) < 3.5 || !(parseColor(bar.backgroundColor)?.[3] ?? 0)) {
      reasons.push("share: the selected tab shows no accent bar");
    }
  }

  // The intro lists six items and the never-line (S32).
  const intro = tabRoot.querySelector(".intro");
  if (intro) {
    if (intro.querySelectorAll(".included li").length !== 6) {
      reasons.push("share: the intro does not list six items");
    }
    if (!nodeText(intro).includes(t(lang, "share.excluded"))) {
      reasons.push("share: the intro lacks the never-line");
    }
  }

  // No text calls the file anonymous (T-16-43).
  const labels = els
    .flatMap((el) => [el.getAttribute("aria-label") ?? "", el.getAttribute("title") ?? ""])
    .join(" ");
  if (/anonym/i.test(nodeText(document.documentElement)) || /anonym/i.test(labels)) {
    reasons.push('share: a text calls the file "anonymous"');
  }

  // The consent and category controls: 3:1 marks and borders (item 58).
  const consent = hostOf("PG-SHARE-CONSENT-CARD");
  const mark = consent?.shadowRoot?.querySelector(".mark") as HTMLElement | null | undefined;
  const box = consent?.shadowRoot?.querySelector("input[type=checkbox]") as HTMLInputElement | null | undefined;
  if (mark && box) {
    const surface = backgroundBehind(mark);
    const ink = parseColor(
      getComputedStyle(mark)[box.checked ? "backgroundColor" : "borderTopColor"],
    );
    if (surface && ink && contrast(ink, surface) < 3.0 - 0.01) {
      reasons.push(`share: checkbox mark ${contrast(ink, surface).toFixed(2)} < 3`);
    }
  }
  const uploadCard = hostOf("PG-SHARE-UPLOAD-CARD");
  for (const input of Array.from(
    uploadCard?.shadowRoot?.querySelectorAll("input[type=checkbox]") ?? [],
  ) as HTMLInputElement[]) {
    const uploadMark = input.nextElementSibling as HTMLElement | null;
    if (!uploadMark) {
      continue;
    }
    const surface = backgroundBehind(uploadMark);
    const ink = parseColor(
      getComputedStyle(uploadMark)[input.checked ? "backgroundColor" : "borderTopColor"],
    );
    if (surface && ink && contrast(ink, surface) < 3.0 - 0.01) {
      reasons.push(`share: upload checkbox mark (${input.className}) ${contrast(ink, surface).toFixed(2)} < 3`);
    }
  }
  const categories = hostOf("PG-SHARE-CATEGORIES-CARD");
  const selects = Array.from(categories?.shadowRoot?.querySelectorAll("select") ?? []);
  for (const select of selects) {
    const surface = backgroundBehind(select);
    const border = parseColor(getComputedStyle(select).borderTopColor);
    if (surface && border && contrast(border, surface) < 3.0 - 0.01) {
      reasons.push(`share: select border ${contrast(border, surface).toFixed(2)} < 3`);
    }
    // The closed select shows its whole selected label (the German "Sonstige
    // ohmsche Last" at the narrowest width): measured, as a native select
    // clips with no overflow signal.
    const label = select.selectedOptions[0]?.textContent ?? "";
    const style = getComputedStyle(select);
    const canvas = document.createElement("canvas").getContext("2d");
    if (canvas && label) {
      canvas.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
      const room =
        select.clientWidth -
        Number.parseFloat(style.paddingLeft) -
        Number.parseFloat(style.paddingRight) -
        SELECT_ARROW_PX;
      if (canvas.measureText(label).width > room + 0.5) {
        reasons.push(
          `share: select label "${label}" needs ${canvas.measureText(label).width.toFixed(0)} px of ${room.toFixed(0)} px`,
        );
      }
    }
  }
  if (categories) {
    // The unknown notice matches the rows (0, 1 and 3 `unknown` rows).
    const rows = (categories as Element & { rows?: { category: string }[] }).rows ?? [];
    const unknown = rows.filter((row) => row.category === "unknown").length;
    const notices = categories.shadowRoot?.querySelectorAll("pg-notice").length ?? 0;
    if (notices !== (unknown > 0 ? 1 : 0)) {
      reasons.push(`share: ${notices} unknown notice(s) for ${unknown} unknown row(s)`);
    }
    // A name never reaches an attribute as markup: the select's label carries it
    // as one literal string (the XSS name).
    for (const select of selects) {
      const aria = select.getAttribute("aria-label") ?? "";
      const row = rows.find(
        (r) => (r as { id?: string }).id === select.dataset.id,
      ) as { name?: string | null } | undefined;
      if (row?.name && !aria.includes(row.name)) {
        reasons.push(`share: select aria-label lacks the literal name "${row.name.slice(0, 20)}"`);
      }
    }
  }

  // The preview card: SHA, stale, Download, notices (items 63, 67).
  const preview = hostOf("PG-SHARE-PREVIEW-CARD") as
    | (Element & {
        state?: ShareState | null;
        statusLine?: string | null;
        downloadPending?: boolean;
        offline?: boolean;
      })
    | undefined;
  const state = preview?.state ?? null;
  const previewRoot = preview?.shadowRoot ?? null;
  if (preview && previewRoot && state) {
    const view = shareViewState(state);
    const build = state.build;
    const stale = build !== null && state.stale !== null;
    const building = view === "building" || preview.statusLine === "building";
    const sha = build?.build_id ?? "";
    const shaEl = previewRoot.querySelector(".sha") as HTMLElement | null;
    const copy = Array.from(previewRoot.querySelectorAll("pg-button")).some((el) =>
      nodeText(el).includes(t(lang, "share.sha.copy")),
    );
    if (stale || build === null) {
      if (shaEl || previewRoot.querySelector(".sha-group") || copy) {
        reasons.push("share: an element of the SHA group is on the page while the preview is stale or absent");
      }
      if (build !== null) {
        const page = textExcept(document.documentElement, "PG-SHARE-UPLOAD-CARD");
        if (page.includes(sha) || page.includes(sha.slice(0, 8))) {
          reasons.push("share: the old SHA is still visible on a stale page");
        }
      }
    } else if (build !== null) {
      if (!shaEl) {
        reasons.push("share: the SHA is missing on a current preview");
      } else {
        const text = shaEl.textContent ?? "";
        const groups = Array.from(shaEl.querySelectorAll(".sha-group")) as HTMLElement[];
        if (/\s/.test(text) || text !== sha || text.length !== 64) {
          reasons.push(`share: the SHA text is not the 64 characters without whitespace (${text.length})`);
        }
        if (groups.length !== 8) {
          reasons.push(`share: the SHA has ${groups.length} groups, wanted 8`);
        }
        const host = shaEl.getBoundingClientRect();
        for (const group of groups) {
          const rect = group.getBoundingClientRect();
          if (rect.right > host.right + 1 || rect.left < host.left - 1 || rect.height > 24.5) {
            reasons.push(`share: a SHA group overflows or breaks (${rect.width.toFixed(0)}x${rect.height.toFixed(0)})`);
          }
          if (group.scrollWidth > group.clientWidth + 1) {
            reasons.push("share: a SHA group is clipped");
          }
        }
      }
      if (!copy) {
        reasons.push("share: Copy SHA-256 is missing on a current preview");
      }
    }

    // Download: aria-disabled and the visible reason are the one pure rule.
    const download = previewRoot.querySelector(".download pg-button") as HTMLElement | null;
    const inner = download?.shadowRoot?.querySelector("button") ?? null;
    if (!download || !inner) {
      if (view !== "empty") {
        reasons.push("share: the Download button is missing");
      }
    } else {
      const pending = preview.downloadPending === true;
      const canDownload = preview.offline !== true && !building && !pending && view === "ready";
      if ((inner.getAttribute("aria-disabled") === "true") !== !canDownload) {
        reasons.push(`share: Download aria-disabled ${inner.getAttribute("aria-disabled")} but can-download is ${canDownload}`);
      }
      const rule = downloadReason(building ? "building" : view, pending);
      const wantText = rule === null ? null : t(lang, rule);
      const describedBy = inner.getAttribute("aria-describedby");
      const target = describedBy ? download.shadowRoot?.getElementById(describedBy) ?? null : null;
      if (wantText === null) {
        if (describedBy !== null || target !== null) {
          reasons.push("share: Download carries a reason where the rule has none");
        }
      } else if (target === null) {
        reasons.push("share: Download's aria-describedby does not resolve");
      } else if ((target.textContent ?? "") !== wantText || !isVisible(target)) {
        reasons.push(`share: Download reason "${target.textContent}" is not the visible "${wantText}"`);
      }
    }

    // The hour notice with every table, the window note with the window row.
    const table = previewRoot.querySelector(".table");
    const notices = Array.from(previewRoot.querySelectorAll("pg-notice")) as (HTMLElement & { label?: string })[];
    const hour = notices.filter((el) => el.label === t(lang, "share.hour_notice")).length;
    const windowNote = notices.filter((el) => el.label === t(lang, "share.window_note")).length;
    const hasWindow = (build?.sections ?? []).some((section) => section.id === "window");
    if (table && hour !== 1) {
      reasons.push(`share: ${hour} hour notices beside a contents table, wanted 1`);
    }
    if (!table && hour !== 0) {
      reasons.push("share: an hour notice without a contents table");
    }
    if (table && windowNote !== (hasWindow ? 1 : 0)) {
      reasons.push(`share: ${windowNote} window notice(s) with the window row ${hasWindow ? "present" : "absent"}`);
    }
    for (const notice of notices) {
      const dismiss = notice.shadowRoot?.querySelector("button, [role=button]") ?? notice.querySelector("button, [role=button]");
      if (dismiss) {
        reasons.push("share: a time-content notice has a dismiss control");
      }
    }
  }

  // Scenario evidence (the download, the clipboard, focus, offline, the keys).
  const active = deepActiveElement();
  const shaOf = (preview?.state?.build?.build_id ?? "") as string;
  if (scenario === "loading") {
    const skeleton = tabRoot.querySelector(".skeleton");
    if (skeleton?.getAttribute("aria-busy") !== "true" || skeleton.querySelectorAll(".skeleton-block").length !== 2) {
      reasons.push("share: the first read shows two placeholders under aria-busy");
    }
  }
  if (scenario === "download-ok" && record) {
    const want = `/api/powerguesser/export/${shaOf}`;
    if (record.fetches.length !== 1 || record.fetches[0] !== want) {
      reasons.push(`share: the download fetched ${JSON.stringify(record.fetches)}, wanted [${want}]`);
    }
    const saved = record.downloads;
    if (
      saved.length !== 1 ||
      saved[0].download !== `powerguesser-profile-v1-${shaOf.slice(0, 8)}.json.gz` ||
      !saved[0].href.startsWith("blob:")
    ) {
      reasons.push(`share: the saved file is ${JSON.stringify(saved)}`);
    }
  }
  if ((scenario === "download-404" || scenario === "download-corrupt") && record && record.downloads.length !== 0) {
    reasons.push("share: a refused download still saved a file");
  }
  if (scenario === "download-404") {
    const host = active ? hostAbove(active) : null;
    if (!host || host.tagName !== "PG-BUTTON" || !host.classList.contains("build")) {
      reasons.push("share: after a pruned download the focus is not on Rebuild preview");
    }
  }
  if (scenario === "copy-clipboard" && record && (record.clipboardText !== shaOf || shaOf.length !== 64)) {
    reasons.push(`share: the clipboard received ${JSON.stringify(record.clipboardText)}, wanted the 64 characters`);
  }
  if (scenario === "copy-no-clipboard" && preview) {
    if (navigator.clipboard !== undefined) {
      reasons.push("share: the no-clipboard scenario still has navigator.clipboard");
    }
    const withSelection = preview.shadowRoot as (ShadowRoot & { getSelection?: () => Selection | null }) | null;
    const own = withSelection?.getSelection?.()?.toString() ?? "";
    const selected = own !== "" ? own : (window.getSelection()?.toString() ?? "");
    if (selected !== shaOf || shaOf.length !== 64) {
      reasons.push(`share: the fallback selection is ${JSON.stringify(selected)}, wanted the 64 characters`);
    }
    const page = nodeText(document.documentElement);
    if (!page.includes(t(lang, "toast.share_sha_copied")) && !page.includes(t(lang, "toast.share_sha_copy_failed"))) {
      reasons.push("share: neither copy toast shows after Copy SHA-256");
    }
  }
  if (scenario === "consent-write" || scenario === "consent-write-fails") {
    const checked = box?.checked ?? null;
    if (checked !== (scenario === "consent-write")) {
      reasons.push(`share: the consent box reads ${checked} after the ${scenario} flow`);
    }
    if (box?.getAttribute("aria-disabled") === "true") {
      reasons.push("share: the consent box is still locked after the write");
    }
  }
  if (scenario === "category-select" || scenario === "category-confirm" || scenario === "xss-names") {
    const confirms = categories?.shadowRoot?.querySelectorAll("pg-button.confirm").length ?? 0;
    const want = scenario === "xss-names" ? 0 : 1;
    if (confirms !== want) {
      reasons.push(`share: ${confirms} Confirm button(s) after the write, wanted ${want}`);
    }
    if (!(active instanceof HTMLSelectElement) || active.dataset.id !== "dev-1") {
      reasons.push("share: after a category write the focus is not on that row's select");
    }
  }
  if (scenario === "category-conflict") {
    const host = active ? hostAbove(active) : null;
    if (!host || host.tagName !== "PG-BANNER") {
      reasons.push("share: after a conflict the focus is not on the banner's Reload");
    }
  }
  if (scenario === "offline" || scenario === "up-offline") {
    for (const control of Array.from(
      uploadCard?.shadowRoot?.querySelectorAll("input.tick, input.schedule") ?? [],
    )) {
      if (control.getAttribute("aria-disabled") !== "true") {
        reasons.push(`share: offline, the card 6 ${control.className} box is not aria-disabled`);
      }
    }
    for (const button of Array.from(uploadCard?.shadowRoot?.querySelectorAll("pg-button") ?? [])) {
      if (button.shadowRoot?.querySelector("button")?.getAttribute("aria-disabled") !== "true") {
        reasons.push(`share: offline, card 6 "${nodeText(button).trim().slice(0, 24)}" is not aria-disabled`);
      }
    }
  }
  if (scenario === "offline") {
    if (box && box.getAttribute("aria-disabled") !== "true") {
      reasons.push("share: offline, the consent box is not aria-disabled");
    }
    for (const select of selects) {
      if (!select.disabled) {
        reasons.push("share: offline, a category select is not disabled");
      }
    }
    const buttons = [
      ...Array.from(categories?.shadowRoot?.querySelectorAll("pg-button") ?? []),
      ...Array.from(previewRoot?.querySelectorAll("pg-button") ?? []),
    ];
    for (const button of buttons) {
      const innerButton = button.shadowRoot?.querySelector("button");
      if (innerButton?.getAttribute("aria-disabled") !== "true") {
        reasons.push(`share: offline, "${nodeText(button).trim().slice(0, 24)}" is not aria-disabled`);
      }
    }
  }
  if (scenario === "tab-keys" && record) {
    const want = ["training", "review", "training", "review", "training", "share"];
    if (JSON.stringify(record.keyLog) !== JSON.stringify(want)) {
      reasons.push(`share: the tab key sequence selected ${JSON.stringify(record.keyLog)}, wanted ${JSON.stringify(want)}`);
    }
  }
  return reasons;
}

/** All text of a node as `nodeText` reads it (the shadow trees included), with
 *  every element whose tag name is `tag` skipped. The stale-SHA check reads the
 *  page this way so card 6's Last upload row, which shows the first 8 characters
 *  of the last accepted file by design (UI-SPEC S47), is not mistaken for a stale
 *  preview's SHA; the preview card, the toasts, the banners and the intro stay
 *  checked (review 8d880fc). */
export function textExcept(node: Node, tag: string): string {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.textContent ?? "";
  }
  if (node.nodeType === Node.ELEMENT_NODE && (node as Element).tagName === tag) {
    return "";
  }
  let text = "";
  const host = node as HTMLElement;
  if (host.shadowRoot) {
    text += textExcept(host.shadowRoot, tag);
  }
  node.childNodes.forEach((child) => {
    text += textExcept(child, tag);
  });
  return text;
}

/** Whitespace collapsed and the ends trimmed: how the upload checks compare text. */
function flat(text: string | null | undefined): string {
  return (text ?? "").replace(/\s+/g, " ").trim();
}

/** The ten rows of the data-use card, in the S42 order (term key, value key). */
const PRIVACY_ROW_KEYS: readonly (readonly [StringKey, StringKey])[] = [
  ["share.priv.controller.term", "share.priv.controller"],
  ["share.priv.purpose.term", "share.priv.purpose"],
  ["share.priv.data.term", "share.priv.data"],
  ["share.priv.recipient.term", "share.priv.recipient"],
  ["share.priv.country.term", "share.priv.country"],
  ["share.priv.conn.term", "share.priv.conn"],
  ["share.priv.retention.term", "share.priv.retention"],
  ["share.priv.rights.term", "share.priv.rights"],
  ["share.priv.deletion.term", "share.priv.deletion"],
  ["share.priv.basis.term", "share.priv.basis"],
];

/** The two scenarios that end with the occupants tick set (the form stays). */
const TICKED_SCENARIOS = new Set(["up-consent-pending", "up-consent-mismatch"]);

/** What the layout snapshot holds: the [left, top] of each card above card 6 and
 *  of card 6's controls, relative to the Share tab, so a banner or a scroll above
 *  the tab moves nothing in it. */
export interface ShareLayoutSnapshot {
  cards: Record<string, [number, number]>;
  controls: Record<string, [number, number]>;
}

type UploadHost = Element & {
  state?: ShareState | null;
  tz?: string;
  offline?: boolean;
  pending?: boolean;
  revokePending?: boolean;
  nowPending?: boolean;
  schedulePending?: boolean;
};

/** Where the cards above card 6 and card 6's controls sit now (see
 *  `ShareLayoutSnapshot`). Empty maps when the Share tab is not on the page. */
export function shareLayoutSnapshot(): ShareLayoutSnapshot {
  const out: ShareLayoutSnapshot = { cards: {}, controls: {} };
  const tab = hostOf("PG-SHARE-TAB");
  if (!tab || !tab.shadowRoot) {
    return out;
  }
  const origin = tab.getBoundingClientRect();
  const at = (el: Element | null | undefined): [number, number] | null => {
    if (!el) {
      return null;
    }
    const rect = el.getBoundingClientRect();
    return [rect.left - origin.left, rect.top - origin.top];
  };
  const cards: [string, Element | null | undefined][] = [
    ["intro", tab.shadowRoot.querySelector(".intro")],
    ["consent", hostOf("PG-SHARE-CONSENT-CARD")],
    ["categories", hostOf("PG-SHARE-CATEGORIES-CARD")],
    ["preview", hostOf("PG-SHARE-PREVIEW-CARD")],
    ["privacy", hostOf("PG-SHARE-PRIVACY-CARD")],
  ];
  for (const [name, el] of cards) {
    const place = at(el);
    if (place) {
      out.cards[name] = place;
    }
  }
  const upload = hostOf("PG-SHARE-UPLOAD-CARD");
  const root = upload?.shadowRoot;
  if (root) {
    const row = (selector: string): Element | null =>
      root.querySelector(selector)?.closest(".row") ?? null;
    const button = (key: StringKey): Element | null => {
      const lang: Lang = document.documentElement.lang === "de" ? "de" : "en";
      return (
        Array.from(root.querySelectorAll("pg-button")).find(
          (el) => (el as Element & { label?: string }).label === t(lang, key),
        ) ?? null
      );
    };
    const controls: [string, Element | null][] = [
      ["tick", row("input.tick")],
      ["schedule", row("input.schedule")],
      ["now", button("share.upload.now.cta") ?? button("share.upload.now.pending")],
      ["withdraw", button("share.upload.withdraw.cta")],
      ["give", button("share.upload.consent.cta") ?? button("share.upload.reconsent.cta")],
    ];
    for (const [name, el] of controls) {
      const place = at(el);
      if (place) {
        out.controls[name] = place;
      }
    }
  }
  return out;
}

/** The Phase 17 upload-surface checks (UI-SPEC Verification Matrix 76-92; D-01,
 *  D-04, D-07, D-24, T-17-33, T-17-34). Reads the live DOM like the other surface
 *  checks and returns [] when the Share tab is not on the page. The generic probes
 *  (44 px targets, clipped text, text contrast, horizontal overflow) already run on
 *  every element of both new cards; this adds what only these cards know:
 *
 *  - the data-use card: ten rows in the S42 order whose values equal their strings,
 *    never collapsible, the one external link with its three attributes;
 *  - card 6 in its server-decided state (A, B, C or D): which controls exist and
 *    which do not, the renewal items in the fixed order, the status rows in the
 *    S47 order with every value, the sharing ID as 8 characters with its hint, no
 *    full ID anywhere, the tick unchecked on a fresh fixture, Give consent and
 *    Upload profile now aria-disabled with their visible reasons, the weekly
 *    checkbox only in state C;
 *  - the Power window card: its upload note is always there and its height never
 *    changes between upload states;
 *  - phone widths: every card 6 button is full width and 44 px high, the status
 *    and data-use lists stack; wide: both cards stay inside the 720 px column;
 *  - the network: no request leaves this origin and none goes to the collection
 *    host; no animation, no dimming on the three cards;
 *  - per scenario, from the evidence record: each write the panel sent (its exact
 *    keys and values), the focus after each outcome, and that the pressed control
 *    and every card above card 6 stayed in place. */
export function uploadSurfaceReasons(): string[] {
  const reasons: string[] = [];
  const tab = hostOf("PG-SHARE-TAB") as UploadHost | undefined;
  if (!tab || !tab.shadowRoot) {
    return reasons;
  }
  const lang: Lang = document.documentElement.lang === "de" ? "de" : "en";
  const na = t(lang, "common.na");
  const els = allElements();
  const record = auditState();
  const scenario = record?.scenario ?? "";
  const state = tab.state ?? null;
  const narrow = window.innerWidth <= 400;
  const hostTz = new URLSearchParams(location.search).get("tz") ?? "Europe/Berlin";

  // Card 2: the Power window note is present in every state, and the card keeps its
  // height whatever the upload state is (S49). The height is compared between the
  // scenarios of this page load at the same card width (a classic scrollbar changes
  // the width, and the wrapping with it).
  const consentCard = hostOf("PG-SHARE-CONSENT-CARD") as UploadHost | undefined;
  if (consentCard?.shadowRoot) {
    const note = consentCard.shadowRoot.querySelector("pg-notice.upload-note") as
      | (HTMLElement & { label?: string })
      | null;
    if (!note || note.label !== t(lang, "share.consent.upload_note") || !isVisible(note)) {
      reasons.push("upload: the Power window note is missing or not visible on card 2");
    }
    if (!consentCard.shadowRoot.querySelector(".saving")) {
      const rect = consentCard.getBoundingClientRect();
      const holder = window as unknown as {
        __pgCard2?: Record<string, { height: number; scenario: string }>;
      };
      holder.__pgCard2 = holder.__pgCard2 ?? {};
      const key = `${lang}:${window.innerWidth}:${rect.width.toFixed(0)}`;
      const seen = holder.__pgCard2[key];
      if (seen === undefined) {
        holder.__pgCard2[key] = { height: rect.height, scenario };
      } else if (Math.abs(seen.height - rect.height) > 0.6) {
        reasons.push(
          `upload: card 2 is ${rect.height.toFixed(1)} px high here and ${seen.height.toFixed(1)} px in ${seen.scenario}`,
        );
      }
    }
  }

  // Card 5: the data-use card (matrix 76, 80, 87).
  const privacy = hostOf("PG-SHARE-PRIVACY-CARD") as UploadHost | undefined;
  const external = els.filter(
    (el) => el.tagName === "A" && /^https?:/i.test(el.getAttribute("href") ?? ""),
  );
  if (external.length > (privacy ? 1 : 0)) {
    reasons.push(`upload: ${external.length} external anchors on the page, wanted ${privacy ? 1 : 0}`);
  }
  if (privacy?.shadowRoot) {
    const root = privacy.shadowRoot;
    const params = {
      name: privacyFact(PRIVACY_FACTS.controllerName) ?? na,
      address: privacyFact(PRIVACY_FACTS.controllerAddress) ?? na,
      mailbox: privacyFact(PRIVACY_FACTS.mailbox) ?? na,
      country: privacyFact(PRIVACY_FACTS.country) ?? na,
      host: privacyFact(state?.upload.endpoint_host ?? "") ?? na,
    };
    if (flat(root.querySelector("h3")?.textContent) !== flat(t(lang, "share.priv.heading"))) {
      reasons.push("upload: the data-use heading is not share.priv.heading");
    }
    const rows = Array.from(root.querySelectorAll("dl.facts .entry"));
    if (rows.length !== PRIVACY_ROW_KEYS.length) {
      reasons.push(`upload: the data-use card has ${rows.length} rows, wanted 10`);
    }
    PRIVACY_ROW_KEYS.forEach(([termKey, valueKey], index) => {
      const row = rows[index];
      if (!row) {
        return;
      }
      if (flat(row.querySelector("dt")?.textContent) !== flat(t(lang, termKey))) {
        reasons.push(`upload: data-use row ${index + 1} term is not ${termKey}`);
      }
      if (flat(row.querySelector("dd")?.textContent) !== flat(t(lang, valueKey, params))) {
        reasons.push(`upload: data-use row ${index + 1} value is not ${valueKey}`);
      }
      if (narrow) {
        const dt = row.querySelector("dt")?.getBoundingClientRect();
        const dd = row.querySelector("dd")?.getBoundingClientRect();
        if (dt && dd && (dd.top < dt.bottom - 1 || Math.abs(dd.left - dt.left) > 1.5)) {
          reasons.push(`upload: data-use row ${index + 1} does not stack at ${window.innerWidth} px`);
        }
      }
    });
    if (root.querySelector("button, details, summary, [aria-expanded], [role=button]")) {
      reasons.push("upload: the data-use card has a control (it is never collapsed or dismissed)");
    }
    const links = Array.from(root.querySelectorAll("a"));
    const link = links[0];
    if (links.length !== 1 || !link) {
      reasons.push(`upload: the data-use card has ${links.length} anchors, wanted 1`);
    } else {
      const wantDoc = lang === "de" ? "/docs/PRIVACY.de.md" : "/docs/PRIVACY.md";
      const href = link.getAttribute("href") ?? "";
      const rel = (link.getAttribute("rel") ?? "").split(/\s+/);
      if (!href.startsWith("https://") || !href.endsWith(wantDoc)) {
        reasons.push(`upload: the privacy link points at ${href}, wanted ...${wantDoc}`);
      }
      if (link.getAttribute("target") !== "_blank" || !rel.includes("noopener") || !rel.includes("noreferrer")) {
        reasons.push("upload: the privacy link lacks target _blank or rel noopener noreferrer");
      }
      if (flat(link.textContent) !== flat(t(lang, "share.priv.link"))) {
        reasons.push("upload: the privacy link label is not share.priv.link");
      }
      if (external.length === 1 && external[0] !== link) {
        reasons.push("upload: the one external anchor is not the privacy link");
      }
    }
  }

  // Card 6: its state decides everything (matrix 78-82, 87-91).
  const upload = hostOf("PG-SHARE-UPLOAD-CARD") as UploadHost | undefined;
  if (state === null && (privacy || upload)) {
    // The first read, a read error, an unloaded entry and a non-admin show their
    // Phase 10 block alone (matrix 88: forbidden shows no upload card).
    reasons.push("upload: a data-use or upload card renders without a share read model");
  }
  if (state !== null) {
    const view = uploadCardState(state);
    const wantCard = !state.empty || view === "empty";
    if (wantCard !== (upload !== undefined)) {
      reasons.push(`upload: card 6 ${upload ? "renders" : "is missing"} in state ${view}`);
    }
  }
  const page = nodeText(document.documentElement);
  if (/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i.test(page)) {
    reasons.push("upload: a full sharing ID (a UUID) is in the DOM");
  }
  if (state !== null && upload?.shadowRoot) {
    const root = upload.shadowRoot;
    const view = uploadCardState(state);
    const consent = state.upload.consent;
    const connected = tab.offline !== true;
    const locked =
      upload.pending === true ||
      upload.revokePending === true ||
      upload.nowPending === true ||
      upload.schedulePending === true ||
      upload.offline === true;
    const host = state.upload.endpoint_host ?? na;
    const buttons = Array.from(root.querySelectorAll("pg-button")) as (HTMLElement & {
      label?: string;
    })[];
    const byLabel = (key: StringKey): (HTMLElement & { label?: string }) | undefined =>
      buttons.find((el) => el.label === t(lang, key));
    const innerOf = (el: HTMLElement | undefined): HTMLButtonElement | null =>
      (el?.shadowRoot?.querySelector("button") as HTMLButtonElement | null | undefined) ?? null;
    /** The visible description line a pg-button points its aria-describedby at. */
    const describedText = (el: HTMLElement | undefined): string | null => {
      const inner = innerOf(el);
      const id = inner?.getAttribute("aria-describedby");
      if (!el || !id) {
        return null;
      }
      const target = el.shadowRoot?.getElementById(id) ?? null;
      return target !== null && isVisible(target) ? flat(target.textContent) : "";
    };

    if (flat(root.querySelector("h3")?.textContent) !== flat(t(lang, "share.upload.heading"))) {
      reasons.push("upload: the card heading is not share.upload.heading");
    }
    const tick = root.querySelector("input.tick") as HTMLInputElement | null;
    const schedule = root.querySelector("input.schedule") as HTMLInputElement | null;
    const notice = root.querySelector("pg-notice") as HTMLElement | null;
    const status = root.querySelector("dl.status") as HTMLElement | null;
    const wantForm = view === "off" || view === "renewal";
    const give = byLabel(view === "renewal" ? "share.upload.reconsent.cta" : "share.upload.consent.cta");
    const withdraw = byLabel("share.upload.withdraw.cta");
    const now = uploadNowState(state, shareViewState(state), connected);
    const nowButton = byLabel("share.upload.now.cta") ?? byLabel("share.upload.now.pending");

    // Which controls exist in which state (S43 table).
    if ((tick !== null) !== wantForm) {
      reasons.push(`upload: the occupants tick is ${tick ? "shown" : "absent"} in state ${view}`);
    }
    if ((give !== undefined) !== wantForm) {
      reasons.push(`upload: Give consent is ${give ? "shown" : "absent"} in state ${view}`);
    }
    if ((view === "renewal") !== (notice !== null)) {
      reasons.push(`upload: the renewal notice is ${notice ? "shown" : "absent"} in state ${view}`);
    }
    if ((view !== "off") !== (status !== null)) {
      reasons.push(`upload: the status block is ${status ? "shown" : "absent"} in state ${view}`);
    }
    if (now.rendered !== (nowButton !== undefined)) {
      reasons.push(`upload: Upload profile now is ${nowButton ? "shown" : "absent"} in state ${view}`);
    }
    if ((view === "on" || view === "empty") !== (schedule !== null)) {
      reasons.push(`upload: the weekly checkbox is ${schedule ? "shown" : "absent"} in state ${view}`);
    }
    if ((view !== "off") !== (withdraw !== undefined)) {
      reasons.push(`upload: Withdraw consent is ${withdraw ? "shown" : "absent"} in state ${view}`);
    }
    if (view === "off" && flat(root.textContent).includes(flat(t(lang, "share.upload.status.id.term")))) {
      reasons.push("upload: the sharing ID row is on the card with no consent");
    }

    // The renewal notice (S43 B): the fixed order, nothing dismissible.
    if (view === "renewal" && notice) {
      const items = renewalItems(state.upload, state.consent?.window === true).map((item) =>
        flat(
          t(
            lang,
            item.key,
            item.params.host === "" ? { ...item.params, host: na } : item.params,
          ),
        ),
      );
      const shown = Array.from(notice.querySelectorAll("li")).map((li) => flat(li.textContent));
      if (JSON.stringify(shown) !== JSON.stringify(items)) {
        reasons.push(`upload: renewal items ${JSON.stringify(shown)}, wanted ${JSON.stringify(items)}`);
      }
      if (flat(notice.querySelector(".renew-title")?.textContent) !== flat(t(lang, "share.upload.renew.title"))) {
        reasons.push("upload: the renewal title is not share.upload.renew.title");
      }
      if (notice.querySelector("button, [role=button]") || notice.shadowRoot?.querySelector("button, [role=button]")) {
        reasons.push("upload: the renewal notice has a dismiss control");
      }
    }

    // The occupants tick and Give consent (S44, matrix 79).
    if (tick) {
      const wantChecked = TICKED_SCENARIOS.has(scenario);
      if (tick.checked !== wantChecked) {
        reasons.push(`upload: the occupants tick reads ${tick.checked} in ${scenario || "this fixture"}, wanted ${wantChecked}`);
      }
      if (flat(tick.closest(".row")?.textContent) !== flat(t(lang, "share.upload.tick"))) {
        reasons.push("upload: the tick label is not share.upload.tick");
      }
      if (upload.pending === true && tick.getAttribute("aria-disabled") !== "true") {
        reasons.push("upload: the tick is not aria-disabled while the consent writes");
      }
    }
    if (give) {
      const inner = innerOf(give);
      const wantDisabled = locked || tick?.checked !== true;
      if (!inner || (inner.getAttribute("aria-disabled") === "true") !== wantDisabled) {
        reasons.push(`upload: Give consent aria-disabled ${inner?.getAttribute("aria-disabled")}, wanted ${wantDisabled}`);
      }
      if (inner?.hasAttribute("disabled")) {
        reasons.push("upload: Give consent carries the disabled attribute (it must stay focusable)");
      }
      const wantLine =
        upload.pending === true
          ? t(lang, "share.upload.saving")
          : tick?.checked === true
            ? ""
            : t(lang, "share.upload.consent.reason");
      const line = describedText(give);
      if (wantLine === "" ? line !== null : line !== flat(wantLine)) {
        reasons.push(`upload: the line under Give consent is ${JSON.stringify(line)}, wanted ${JSON.stringify(wantLine)}`);
      }
    }

    // The status block (S47, matrix 91).
    if (status && consent !== null) {
      const entries = Array.from(status.querySelectorAll(".entry"));
      const rows = statusRows(state.upload);
      if (entries.length !== rows.length) {
        reasons.push(`upload: the status block has ${entries.length} rows, wanted ${rows.length}`);
      }
      if (flat(root.querySelector(".sub-heading")?.textContent) !== flat(t(lang, "share.upload.status.heading"))) {
        reasons.push("upload: the status heading is not share.upload.status.heading");
      }
      const tz = upload.tz ?? "";
      if (tz !== hostTz) {
        reasons.push(`upload: the card stamps times in ${JSON.stringify(tz)}, the Home Assistant zone is ${hostTz}`);
      }
      rows.forEach((row, index) => {
        const entry = entries[index];
        if (!entry) {
          return;
        }
        const dd = entry.querySelector("dd");
        const text = flat(dd?.textContent);
        if (flat(entry.querySelector("dt")?.textContent) !== flat(t(lang, row.term))) {
          reasons.push(`upload: status row ${index + 1} term is not ${row.term}`);
        }
        let want = "";
        switch (row.value.kind) {
          case "text":
            want = t(lang, row.value.key);
            break;
          case "when":
            want = formatWhen(row.value.ms, hostTz, lang) ?? na;
            break;
          case "attempt":
            want = t(lang, "share.upload.status.attempt", {
              when: formatWhen(row.value.ms, hostTz, lang) ?? na,
              outcome: t(lang, row.value.outcome, { code: row.value.code }),
            });
            break;
          case "last":
            want = `${formatBytes(lang, row.value.bytes)} · ${row.value.sha8 ?? na}`;
            break;
          case "count":
            want = String(row.value.n);
            break;
          case "host":
            want = row.value.host ?? na;
            break;
          case "id":
            want = `${row.value.id8} ${t(lang, "share.upload.status.id.hint")}`;
            break;
        }
        if (text !== flat(want)) {
          reasons.push(`upload: status row ${row.id} reads ${JSON.stringify(text)}, wanted ${JSON.stringify(flat(want))}`);
        }
        if (/^0( |$)/.test(text)) {
          reasons.push(`upload: status row ${row.id} prints a bare 0 (${JSON.stringify(text)}), wanted ${na}`);
        }
        if (row.value.kind === "id" || row.value.kind === "last") {
          const mono = dd?.querySelector(".mono");
          const wantMono = row.value.kind === "id" ? row.value.id8 : (row.value.sha8 ?? na);
          if (!mono || mono.textContent !== wantMono) {
            reasons.push(`upload: the ${row.id} figure is not monospace text ${JSON.stringify(wantMono)}`);
          } else if (mono && getComputedStyle(mono).fontFamily.toLowerCase().includes("roboto")) {
            reasons.push(`upload: the ${row.id} figure is not in the monospace face`);
          }
        }
        if (row.value.kind === "id") {
          const mono = dd?.querySelector(".mono");
          const hint = mono?.nextElementSibling;
          if (!hint || !hint.classList.contains("hint") || flat(hint.textContent) !== flat(t(lang, "share.upload.status.id.hint"))) {
            reasons.push("upload: the ID hint is not directly under the sharing ID");
          } else {
            const idRect = mono.getBoundingClientRect();
            const hintRect = hint.getBoundingClientRect();
            if (hintRect.top < idRect.bottom - 1) {
              reasons.push("upload: the ID hint is not below the sharing ID");
            }
          }
        }
      });
      if (narrow) {
        entries.forEach((entry, index) => {
          const dt = entry.querySelector("dt")?.getBoundingClientRect();
          const dd = entry.querySelector("dd")?.getBoundingClientRect();
          if (dt && dd && (dd.top < dt.bottom - 1 || Math.abs(dd.left - dt.left) > 1.5)) {
            reasons.push(`upload: status row ${index + 1} does not stack at ${window.innerWidth} px`);
          }
        });
      }
    }

    // Upload profile now (S45, matrix 89): aria-disabled and its visible line.
    if (nowButton) {
      const inner = innerOf(nowButton);
      const pending = now.pending || upload.nowPending === true;
      const wantLabel = pending ? "share.upload.now.pending" : "share.upload.now.cta";
      if (nowButton.label !== t(lang, wantLabel)) {
        reasons.push(`upload: the Upload now label is ${JSON.stringify(nowButton.label)}, wanted ${wantLabel}`);
      }
      const wantDisabled = locked || !now.enabled || pending;
      if (!inner || (inner.getAttribute("aria-disabled") === "true") !== wantDisabled) {
        reasons.push(`upload: Upload now aria-disabled ${inner?.getAttribute("aria-disabled")}, wanted ${wantDisabled}`);
      }
      if (inner?.hasAttribute("disabled")) {
        reasons.push("upload: Upload now carries the disabled attribute (it must stay focusable)");
      }
      const sha = state.build !== null ? state.build.build_id.slice(0, 8) : na;
      const wantLine = pending
        ? t(lang, "share.upload.now.status", { host })
        : now.noteKey !== null
          ? t(lang, now.noteKey, { host, sha })
          : now.reasonKey !== null
            ? t(lang, now.reasonKey)
            : "";
      const line = describedText(nowButton);
      if (wantLine === "" ? line !== null : line !== flat(wantLine)) {
        reasons.push(`upload: the line under Upload now is ${JSON.stringify(line)}, wanted ${JSON.stringify(flat(wantLine))}`);
      }
    }

    // The weekly checkbox (S46, matrix 90).
    if (schedule && consent) {
      if (!locked && schedule.checked !== (consent.schedule === true)) {
        reasons.push(`upload: the weekly box reads ${schedule.checked}, the server holds ${consent.schedule}`);
      }
      const body = root.querySelector("#schedule-body");
      if (flat(body?.textContent) !== flat(t(lang, "share.upload.schedule.body"))) {
        reasons.push("upload: the weekly body is not share.upload.schedule.body");
      }
      if (schedule.getAttribute("aria-describedby") !== "schedule-body") {
        reasons.push("upload: the weekly box does not point at its body");
      }
      if (flat(schedule.closest(".row")?.textContent) !== flat(t(lang, "share.upload.schedule.label"))) {
        reasons.push("upload: the weekly label is not share.upload.schedule.label");
      }
      if (body && getComputedStyle(body).color !== getComputedStyle(root.querySelector(".label") ?? body).color) {
        reasons.push("upload: the weekly body is not in the text colour of the label");
      }
    }

    // Withdraw (S48): its permanent note is its visible description.
    if (withdraw && !locked && describedText(withdraw) !== flat(t(lang, "share.upload.withdraw.note"))) {
      reasons.push("upload: the line under Withdraw consent is not share.upload.withdraw.note");
    }

    // Rows are 44 px; at phone widths every button is full width and 44 px high.
    for (const row of Array.from(root.querySelectorAll(".row")) as HTMLElement[]) {
      if (row.getBoundingClientRect().height < 43.5) {
        reasons.push(`upload: a checkbox row is ${row.getBoundingClientRect().height.toFixed(0)} px high (< 44)`);
      }
    }
    if (narrow) {
      const content = root.querySelector(".content") as HTMLElement | null;
      for (const el of buttons) {
        const inner = innerOf(el);
        const rect = inner?.getBoundingClientRect();
        if (rect && content) {
          if (rect.width < content.clientWidth - 1.5) {
            reasons.push(`upload: "${el.label}" is ${rect.width.toFixed(0)} px wide, the card content ${content.clientWidth} px`);
          }
          if (rect.height < 43.5) {
            reasons.push(`upload: "${el.label}" is ${rect.height.toFixed(0)} px high (< 44)`);
          }
        }
      }
    }
  }

  // Both cards stay inside the 720 px column.
  for (const card of [privacy, upload]) {
    if (card && card.getBoundingClientRect().width > 720.5) {
      reasons.push(`upload: ${card.tagName.toLowerCase()} is ${card.getBoundingClientRect().width.toFixed(0)} px wide (cap 720)`);
    }
  }

  // The network (matrix 84): same-origin only, nothing to the collection host.
  for (const entry of performance.getEntriesByType("resource")) {
    try {
      const url = new URL(entry.name, location.href);
      if (/^https?:$/.test(url.protocol) && url.origin !== location.origin) {
        reasons.push(`upload: a request left this origin: ${url.origin}`);
      }
      if (url.host === "collect.example.test") {
        reasons.push("upload: a request went to the collection host");
      }
    } catch {
      /* not a URL */
    }
  }
  for (const path of record?.fetches ?? []) {
    if (!path.startsWith("/api/")) {
      reasons.push(`upload: the panel fetched ${path}, wanted a same-origin /api/ path`);
    }
  }

  // No animation and no dimming on the three cards (matrix 85).
  for (const host of [consentCard, privacy, upload]) {
    if (!host) {
      continue;
    }
    if (getComputedStyle(host).opacity !== "1") {
      reasons.push(`upload: ${host.tagName.toLowerCase()} is dimmed (opacity ${getComputedStyle(host).opacity})`);
    }
    for (const el of Array.from(host.shadowRoot?.querySelectorAll("*") ?? [])) {
      if (el.tagName === "BUTTON" || el.tagName === "PG-BUTTON") {
        continue;
      }
      const running = el.getAnimations ? el.getAnimations({ subtree: false }) : [];
      if (running.length > 0) {
        reasons.push(`upload: running animation on <${el.tagName.toLowerCase()}> in ${host.tagName.toLowerCase()}`);
      }
    }
  }
  const pageEl = tab.shadowRoot.querySelector(".page") as HTMLElement | null;
  if (pageEl && getComputedStyle(pageEl).opacity !== "1") {
    reasons.push("upload: the share page is dimmed");
  }

  // Scenario evidence: what each write carried, where the focus went, what moved.
  if (scenario.startsWith("up-") && record) {
    const calls = record.calls ?? [];
    const sent = (type: string): Record<string, unknown>[] =>
      calls.filter((call) => call.type === `powerguesser/share/${type}`);
    const keys = (call: Record<string, unknown>): string =>
      Object.keys(call).sort().join(",");
    const active = deepActiveElement();
    const activeHost = active ? hostAbove(active) : null;
    const headingFocused =
      active?.tagName === "H3" && activeHost?.tagName === "PG-SHARE-UPLOAD-CARD";
    const bannerFocused = active?.classList?.contains("upload-banner") === true;
    const banners = els.filter(
      (el) => el.tagName === "PG-BANNER" && el.classList.contains("upload-banner"),
    );
    const upCalls = calls.filter((call) => String(call.type).startsWith("powerguesser/share/upload_"));
    // No dialog opens for any upload action (D-04: one press, no confirmation).
    if (els.some((el) => el.tagName === "DIALOG" && (el as HTMLDialogElement).open)) {
      reasons.push("upload: a dialog is open (consent, withdrawal and upload never open one)");
    }
    // The panel sends an upload command only when a control is pressed (matrix 84).
    if ((record.presses ?? []).length === 0 && upCalls.length > 0) {
      reasons.push(`upload: ${upCalls.length} upload command(s) sent with no press in ${scenario}`);
    }
    const expectCalls = (type: string, wantKeys: string, count = 1): Record<string, unknown> | null => {
      const found = sent(type);
      if (found.length !== count) {
        reasons.push(`upload: ${found.length} ${type} write(s) in ${scenario}, wanted ${count}`);
        return null;
      }
      if (found[0] && keys(found[0]) !== wantKeys) {
        reasons.push(`upload: the ${type} write carried ${keys(found[0])}, wanted ${wantKeys}`);
      }
      return found[0] ?? null;
    };
    if (["up-consent-ok", "up-reconsent", "up-consent-pending", "up-consent-mismatch"].includes(scenario)) {
      const write = expectCalls("upload_consent", "consent_text_version,host,occupants,schema_version,type");
      if (write) {
        if (write.occupants !== true) {
          reasons.push("upload: the consent write does not carry occupants true");
        }
        if (write.consent_text_version !== CONSENT_TEXT_VERSION) {
          reasons.push(`upload: the consent write carries text version ${String(write.consent_text_version)}, wanted ${CONSENT_TEXT_VERSION}`);
        }
        if (write.schema_version !== state?.upload.schema_version) {
          reasons.push("upload: the consent write does not carry the schema version of the read model");
        }
        if (write.host !== (state?.upload.endpoint_host ?? null)) {
          reasons.push("upload: the consent write does not carry the host the card showed");
        }
      }
    }
    if (scenario === "up-consent-ok" || scenario === "up-reconsent") {
      if (state !== null && uploadCardState(state) !== "on") {
        reasons.push(`upload: card 6 is in state ${uploadCardState(state)} after the consent, wanted on`);
      }
      if (!headingFocused) {
        reasons.push("upload: after the consent the focus is not on the card 6 heading");
      }
      if (state?.upload.consent?.schedule === true) {
        reasons.push("upload: the weekly schedule is on right after the consent");
      }
    }
    if (scenario === "up-consent-mismatch") {
      const banner = banners[0] as (HTMLElement & { text?: string; actionLabel?: string }) | undefined;
      if (!banner || banner.text !== t(lang, "banner.upload_consent_mismatch") || banner.actionLabel !== t(lang, "banner.reload_action")) {
        reasons.push("upload: the consent_mismatch banner or its reload action is missing");
      }
      if (!bannerFocused) {
        reasons.push("upload: the consent_mismatch banner does not hold the focus");
      }
      if (state !== null && uploadCardState(state) !== "off") {
        reasons.push("upload: the card left state A after a refused consent");
      }
    }
    if (scenario === "up-withdraw-ok" || scenario === "up-withdraw-pending") {
      expectCalls("upload_revoke", "type");
    }
    if (scenario === "up-withdraw-ok") {
      if (state !== null && uploadCardState(state) !== "off") {
        reasons.push("upload: card 6 did not flip to state A after the withdrawal");
      }
      if (!headingFocused) {
        reasons.push("upload: after the withdrawal the focus is not on the card 6 heading");
      }
      if (page.includes("a1b2c3d4") || upCalls.length !== 1) {
        reasons.push("upload: the sharing ID is still on the page, or a request followed the withdrawal");
      }
    }
    if (scenario.startsWith("up-now-") || scenario.startsWith("up-refused-")) {
      const write = expectCalls("upload_now", "build_id,type");
      if (write && write.build_id !== state?.build?.build_id) {
        reasons.push("upload: the Upload now write does not carry the build id the preview shows");
      }
    }
    if (["up-now-failed", "up-now-rejected", "up-refused-stale", "up-refused-consent", "up-refused-busy"].includes(scenario)) {
      if (banners.length !== 1 || !bannerFocused) {
        reasons.push(`upload: ${banners.length} upload banner(s), focus ${bannerFocused ? "on" : "not on"} the banner`);
      }
    }
    if (scenario === "up-now-ok" || scenario === "up-now-deferred") {
      if (banners.length !== 0) {
        reasons.push("upload: an upload banner shows for a result that earns only a toast");
      }
    }
    if (scenario === "up-now-ok" && state?.upload.preview_uploaded !== true) {
      reasons.push("upload: after an ok upload the preview is not marked uploaded");
    }
    if (scenario === "up-schedule-toggle-on" || scenario === "up-schedule-toggle-off") {
      const write = expectCalls("upload_schedule", "enabled,type");
      if (write && write.enabled !== (scenario === "up-schedule-toggle-on")) {
        reasons.push("upload: the schedule write carries the wrong value");
      }
    }
    if (scenario === "up-schedule-fails") {
      const box = upload?.shadowRoot?.querySelector("input.schedule") as HTMLInputElement | null | undefined;
      if (!box || box.checked !== false) {
        reasons.push("upload: a failed schedule write did not revert the checkbox");
      }
    }
    if (scenario === "up-window-pause") {
      const write = expectCalls("set_consent", "type,window");
      if (write && write.window !== true) {
        reasons.push("upload: the window write does not carry true");
      }
      if (state !== null && uploadCardState(state) !== "renewal") {
        reasons.push("upload: the next read after the window write is not state B");
      }
    }
    // Nothing above card 6 moves, and the pressed control stays put (S43 accepted
    // shifts); the window toggle's own Phase 16 stale notice is excluded.
    if (scenario !== "up-window-pause") {
      for (const press of record.presses ?? []) {
        for (const [name, before] of Object.entries(press.before.cards)) {
          const after = press.after.cards[name];
          if (after && (Math.abs(after[0] - before[0]) > 0.6 || Math.abs(after[1] - before[1]) > 0.6)) {
            reasons.push(`upload: the ${name} card moved by ${(after[0] - before[0]).toFixed(1)}, ${(after[1] - before[1]).toFixed(1)} px at a press`);
          }
        }
        const pressed = press.pressed;
        const was = pressed ? press.before.controls[pressed] : undefined;
        const is = pressed ? press.after.controls[pressed] : undefined;
        if (was && is && (Math.abs(is[0] - was[0]) > 0.6 || Math.abs(is[1] - was[1]) > 0.6)) {
          reasons.push(`upload: the pressed ${pressed} control moved by ${(is[0] - was[0]).toFixed(1)}, ${(is[1] - was[1]).toFixed(1)} px`);
        }
      }
    }
  }
  return reasons;
}

/** True when `node` sits inside `ancestor`, across shadow boundaries. */
function isWithin(node: Element, ancestor: Element): boolean {
  let el: Element | null = node;
  while (el) {
    if (el === ancestor) {
      return true;
    }
    const parent: Element | null = el.parentElement;
    el =
      parent ??
      ((el.getRootNode() as Partial<ShadowRoot>).host as Element | undefined) ??
      null;
  }
  return false;
}

/** The `role="alert"` elements inside `ancestor`, across shadow boundaries. */
function alertsUnder(ancestor: Element): number {
  return allElements().filter(
    (el) => el.getAttribute("role") === "alert" && isWithin(el, ancestor),
  ).length;
}

/** True when a `pg-button` host's inner `<button>` is `aria-disabled`. */
function buttonDisabled(host: Element): boolean {
  return (
    host.shadowRoot?.querySelector("button")?.getAttribute("aria-disabled") ===
    "true"
  );
}

/** Card 2's top at 1280 px, compared across the idle and running scenarios of
 *  one page load so a layout jump between them fails (matrix 96). Reset at every
 *  other width. */
let trainingCard2Top: number | null = null;

/** The Training tab's checks (UI-SPEC S52-S59, matrix 93-115). Returns [] when
 *  the Training tab is not on the page, so the other surfaces are unaffected.
 *  The reason function is scenario-agnostic: it inspects the DOM the scenario
 *  left behind. */
export function trainingSurfaceReasons(): string[] {
  const reasons: string[] = [];
  const tab = hostOf("PG-TRAINING-TAB");
  if (!tab || !tab.shadowRoot) {
    return reasons;
  }
  const lang: Lang = document.documentElement.lang === "de" ? "de" : "en";
  const root = tab.shadowRoot;

  // The first read decides the page: skeleton, one state block, or the cards (S59).
  const skeleton = root.querySelector(".skeleton") as HTMLElement | null;
  if (skeleton) {
    const c1 = root.querySelector(".skeleton-card1") as HTMLElement | null;
    const c2 = root.querySelector(".skeleton-card2") as HTMLElement | null;
    if (!c1 || Math.abs(c1.getBoundingClientRect().height - 232) > 1.5) {
      reasons.push(
        `training: card 1 placeholder ${c1 ? c1.getBoundingClientRect().height.toFixed(0) : "missing"} px, wanted 232`,
      );
    }
    if (!c2 || Math.abs(c2.getBoundingClientRect().height - 96) > 1.5) {
      reasons.push(
        `training: card 2 placeholder ${c2 ? c2.getBoundingClientRect().height.toFixed(0) : "missing"} px, wanted 96`,
      );
    }
    if (skeleton.getAttribute("aria-busy") !== "true") {
      reasons.push("training: the first-read skeleton is not aria-busy");
    }
    return reasons;
  }
  const page = root.querySelector(".page");
  if (!page) {
    // error / not loaded / forbidden: no more checks.
    return reasons;
  }

  // No rendered text carries a literal placeholder, "undefined", a percentage, a
  // time remaining, an internal stage name or a currency symbol (matrix 97, 114).
  const text = nodeText(tab);
  if (text.includes("{")) {
    reasons.push("training: a rendered string still carries an unresolved {placeholder}");
  }
  if (/\bundefined\b/.test(text)) {
    reasons.push('training: the rendered text contains "undefined"');
  }
  if (text.includes("%")) {
    reasons.push("training: a rendered string contains a percentage");
  }
  if (/\bremaining\b|\bleft\b/.test(text)) {
    reasons.push("training: a rendered string names a time remaining");
  }
  if (/\b(extract|compile_score|shadow|refit)\b/.test(text)) {
    reasons.push("training: an internal stage name reached the UI");
  }
  if (/[$€£¥]/.test(text)) {
    reasons.push("training: a rendered string carries a currency symbol");
  }

  const cards = Array.from(root.querySelectorAll(".card")) as HTMLElement[];

  // Card 1 (S53, D-15): exactly four dl rows, one action button, and the row-1
  // value is the tab's only polite live region.
  const card1 = cards[0];
  if (card1) {
    const rows = card1.querySelectorAll(".rows .row").length;
    if (rows !== 4) {
      reasons.push(`training: card 1 has ${rows} dl rows, wanted 4`);
    }
    const actions = card1.querySelectorAll(".action > pg-button").length;
    if (actions !== 1) {
      reasons.push(`training: card 1 has ${actions} action buttons, wanted 1`);
    }
  }
  const liveEls = Array.from(root.querySelectorAll("[aria-live]"));
  if (liveEls.length !== 1) {
    reasons.push(
      `training: ${liveEls.length} aria-live element(s) on the tab, wanted 1`,
    );
  }

  // The trailing slot (S54, D-18): Cancel is absent while a busy banner shows,
  // and the refusal wrapper carries no role of its own and exactly one alert.
  const busy = Array.from(root.querySelectorAll("pg-banner")).find(
    (el) => el.getAttribute("variant") === "info",
  );
  if (busy && root.querySelector(".training-cancel")) {
    reasons.push("training: the Cancel control is present while a busy banner shows");
  }
  const refusal = root.querySelector(".trailing.refusal") as HTMLElement | null;
  if (refusal) {
    if (refusal.hasAttribute("role")) {
      reasons.push("training: the refusal wrapper carries a role attribute");
    }
    const alerts = alertsUnder(refusal);
    if (alerts !== 1) {
      reasons.push(`training: the refusal block holds ${alerts} role=alert elements, wanted 1`);
    }
  }

  // The Cancel dialog (S55): the tab's only filled-danger control, and Keep
  // running takes focus when it is open. `pg-button` takes `variant` as a
  // property, so the check reads the inner button's class; the dialog's footer
  // buttons live in its own shadow root.
  const dialog = root.querySelector("pg-training-cancel-dialog") as HTMLElement | null;
  const dangerIn = (scope: ParentNode): Element[] =>
    Array.from(scope.querySelectorAll("pg-button")).filter(
      (el) => el.shadowRoot?.querySelector("button.filled-danger") !== null,
    );
  const dangerBtns = [
    ...dangerIn(root),
    ...(dialog?.shadowRoot ? dangerIn(dialog.shadowRoot) : []),
  ];
  if (dangerBtns.length !== 1) {
    reasons.push(`training: ${dangerBtns.length} filled-danger controls, wanted 1`);
  }
  const dlg = dialog?.shadowRoot?.querySelector("dialog");
  if (dlg?.open) {
    const keep = t(lang, "training.cancel.keep");
    const cancel = dialog?.shadowRoot?.querySelector(".footer pg-button") as HTMLElement | null;
    const cancelLabel = cancel ? nodeText(cancel).trim() : "";
    if (cancelLabel !== keep) {
      reasons.push(
        `training: the dialog's first footer button reads "${cancelLabel}", wanted the safe default "${keep}"`,
      );
    }
    const active = deepActiveElement();
    const activeLabel = active ? nodeText(active).trim() : "";
    if (activeLabel !== keep) {
      reasons.push(
        `training: the open dialog's focus is on "${activeLabel}", wanted the safe default "${keep}"`,
      );
    }
  }

  // The history table (S58, D-19): the ARIA roles, seven columns, no sideways
  // scroll, the header hidden below 560 px, and the estimated ~ title.
  const history = hostOf("PG-TRAINING-HISTORY");
  const h = history?.shadowRoot;
  if (history && h) {
    if (h.querySelectorAll('[role="table"]').length !== 1) {
      reasons.push("training: the history has no single role=table");
    }
    const headers = h.querySelectorAll('[role="columnheader"]');
    if (headers.length !== 7) {
      reasons.push(`training: the history header has ${headers.length} columns, wanted 7`);
    }
    // Matrix 104 upgrade (UI-REVIEW #3): the DOM cell order must match the
    // columnheader order, not just the counts — a mismatch silently breaks the
    // table's ARIA association for assistive technology.
    const colKey = (el: Element): string =>
      Array.from(el.classList).find((cls) => cls.startsWith("c-")) ?? "";
    const headerOrder = Array.from(
      h.querySelectorAll('.hrow [role="columnheader"]'),
    ).map(colKey);
    const firstRow = h.querySelector(".rrow");
    if (firstRow && headerOrder.length > 0) {
      const cellOrder = Array.from(firstRow.querySelectorAll('[role="cell"]')).map(
        colKey,
      );
      if (cellOrder.join(",") !== headerOrder.join(",")) {
        reasons.push(
          `training: history cell order [${cellOrder.join(",")}] != header order [${headerOrder.join(",")}] (UI-REVIEW #3)`,
        );
      }
    }
    for (const row of Array.from(h.querySelectorAll(".rrow"))) {
      const cells = row.querySelectorAll('[role="cell"]').length;
      if (cells !== 7) {
        reasons.push(`training: a history row has ${cells} cells, wanted 7`);
      }
      const rect = row.getBoundingClientRect();
      if (rect.height > 0 && rect.height < 43.5) {
        reasons.push(
          `training: a history row is ${rect.height.toFixed(0)} px tall (< 44)`,
        );
      }
    }
    const table = h.querySelector(".table") as HTMLElement | null;
    if (table && table.scrollWidth > table.clientWidth + 1) {
      reasons.push(
        `training: the history table scrolls sideways (${table.scrollWidth} > ${table.clientWidth})`,
      );
    }
    const cw = history.getBoundingClientRect().width;
    const hrow = h.querySelector(".hrow") as HTMLElement | null;
    if (cw > 0 && cw < 560 && hrow && hrow.getBoundingClientRect().width > 1.5) {
      reasons.push(`training: the history header is visible at ${cw.toFixed(0)} px container width`);
    }
    for (const cell of Array.from(h.querySelectorAll(".c-tokens, .c-cost"))) {
      const value = (cell.querySelector(".val")?.textContent ?? "").trim();
      if (!value.startsWith("~")) {
        continue;
      }
      const title = (cell.getAttribute("title") ?? "").toLowerCase();
      if (!title.includes("estimat") && !title.includes("geschätz")) {
        reasons.push(`training: an estimated cell has no estimated title ("${value}")`);
      }
    }
  }

  // Offline (matrix 110): the write controls are aria-disabled (matrix 110) and
  // the description line is UNCHANGED — offline must never show the busy
  // sentence "Wait until the other job has finished." (UI-REVIEW #2).
  const offline = nodeText(document.documentElement).includes(t(lang, "banner.offline"));
  if (offline) {
    const busyReason = t(lang, "training.reason.busy");
    for (const selector of [".training-start", ".training-validation-run"]) {
      const btn = root.querySelector(selector);
      if (btn && !buttonDisabled(btn)) {
        reasons.push(`training: offline, ${selector} is not aria-disabled`);
      }
      if (btn && nodeText(btn).includes(busyReason)) {
        reasons.push(
          `training: offline, ${selector} shows the busy reason "${busyReason}" (the description must be unchanged)`,
        );
      }
    }
  }

  // Geometry (UI-REVIEW fix #1): the pg-button host's hit box must equal the
  // visible button, so no phantom tap zone sits beside an activated control on
  // a phone. Below 600 px the action row stretches the host (flex: 1 1 auto);
  // the visible .btn must fill it so a click on the row's trailing edge does
  // nothing. This replaces the proxy size check with the real geometry.
  for (const selector of [".training-start", ".training-validation-run"]) {
    const host = root.querySelector(selector) as HTMLElement | null;
    const btn = host?.shadowRoot?.querySelector(".btn") as HTMLElement | null;
    if (!host || !btn) {
      continue;
    }
    const hostRect = host.getBoundingClientRect();
    const btnRect = btn.getBoundingClientRect();
    if (hostRect.width > 1.5 && Math.abs(hostRect.width - btnRect.width) > 1.5) {
      reasons.push(
        `training: ${selector} host ${hostRect.width.toFixed(0)} px but its visible button is ${btnRect.width.toFixed(0)} px (phantom tap zone)`,
      );
    }
  }

  // Narrow widths (matrix 112): the card content measures the layout viewport
  // less the 66 px of body + card padding and borders, as shareSurfaceReasons
  // measures it (the 15 px headless scrollbar included).
  if (window.innerWidth <= 400 && cards.length > 0) {
    const layout = document.documentElement.clientWidth;
    const want = layout - 66;
    for (const card of cards) {
      const style = getComputedStyle(card);
      const content =
        card.clientWidth -
        Number.parseFloat(style.paddingLeft) -
        Number.parseFloat(style.paddingRight);
      if (Math.abs(content - want) > 1.01) {
        reasons.push(
          `training: card content ${content.toFixed(1)} px, wanted ${want} px at a ${layout} px viewport`,
        );
      }
    }
  }

  // Card 2 does not move between the idle and running states at 1280 px (matrix
  // 96). Only scenarios where card 1's trailing slot is empty and no root
  // offline banner shows are compared: the trailing slot (refusal, busy banner)
  // and the offline banner are accepted shifts, not a layout jump.
  const card2 = cards[1];
  const comparable = refusal === null && busy === undefined && !offline;
  if (card2 && window.innerWidth >= 1200 && comparable) {
    // Document-relative: a focus() on a lower control (the refusal block or the
    // validation error) can scroll the page, and a viewport-relative top would
    // read that scroll as a layout jump.
    const top = card2.getBoundingClientRect().top + window.scrollY;
    if (trainingCard2Top !== null && Math.abs(top - trainingCard2Top) > 1.5) {
      reasons.push(
        `training: card 2's top moved from ${trainingCard2Top.toFixed(1)} to ${top.toFixed(1)} px across states`,
      );
    }
    trainingCard2Top = top;
  } else if (window.innerWidth < 1200) {
    trainingCard2Top = null;
  }

  return reasons;
}

/** The chip labels under a scope (a shadow root, a host's shadow root or a
 *  container in the current root), trimmed (a `pg-chip` renders its label as
 *  text). */
function chipTexts(scope: ParentNode | null | undefined): string[] {
  if (!scope) {
    return [];
  }
  return Array.from(scope.querySelectorAll("pg-chip")).map((chip) => nodeText(chip).trim());
}

/** True after `node` in document order (across the shadow boundary). */
function afterNode(earlier: Element, later: Element): boolean {
  const pos = earlier.compareDocumentPosition(later);
  return (pos & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
}

/** The read commands the Review surface may send; any recorded call outside this
 *  set while a hint is on screen fails matrix 121/123. Inverting the rule (an
 *  allowlist of reads rather than an enumeration of writes) means a write type
 *  the panel gains later cannot slip past the check unnoticed. The shipped Start
 *  merge is the only write, and only from the picker's submit, so it is never
 *  recorded on that surface. */
const RESEMBLES_READ_TYPES = new Set([
  "powerguesser/info",
  "powerguesser/review/list",
  "powerguesser/review/candidate",
  "powerguesser/devices/list",
  "powerguesser/devices/detail",
  "powerguesser/devices/report",
  "powerguesser/traces",
  "powerguesser/compare",
  "powerguesser/capture/state",
  "powerguesser/capture/residual",
]);

/** The panel's recorded messages (the state `main.ts` exposes on
 *  `window.__pgState`), or null when that record is missing. The call log is the
 *  evidence of the no-write rule, so an absent record is a failure, never an
 *  empty pass (matrix 121/123). */
function resemblesCallLog(): Record<string, unknown>[] | null {
  return auditState()?.calls ?? null;
}

/** The accent colour from a hint text button's visible `.btn` (matrix 119). */
function resemblesAccent(value: Element | null | undefined): string | null {
  const btn = value?.shadowRoot?.querySelector(".btn");
  return btn ? getComputedStyle(btn).color : null;
}

/** The S60-S63 resemblance-hint checks (UI-SPEC S60-S63, matrix 116-126).
 *  Scenario-agnostic: it inspects the DOM the scenario left behind and reads the
 *  audit state for the scenario name (the no-hint cells skip the block). Returns
 *  [] when the Review detail is not on the page, so other surfaces are
 *  unaffected. */
export function resemblesSurfaceReasons(): string[] {
  const reasons: string[] = [];
  const detail = hostOf("PG-CANDIDATE-DETAIL");
  const root = detail?.shadowRoot;
  if (!detail || !root) {
    return reasons;
  }
  const record = auditState();
  const scenario = record?.scenario ?? "";
  const block = root.querySelector(".resembles") as Element | null;
  const forced = window.matchMedia("(forced-colors: active)").matches;

  // --- 121/123: pressing a hint button sends no write. The rule is stated as an
  // allowlist of the reads the Review surface may send (RESEMBLES_READ_TYPES), so
  // any recorded call outside it — a write, or a read the surface gained without
  // updating the list — fails. A missing call log fails too: an unavailable
  // record must never read as "nothing was sent".
  const callLog = resemblesCallLog();
  if (callLog === null) {
    reasons.push("resembles: the audit state carries no call log (matrix 121/123)");
  } else {
    for (const call of callLog) {
      const type = String(call.type ?? "");
      if (!RESEMBLES_READ_TYPES.has(type)) {
        reasons.push(
          `resembles: the Review surface sent "${type}", not a declared read (matrix 121/123)`,
        );
      }
    }
  }

  // The no-hint cells: a row without a `resembles` must render no block.
  if (scenario.startsWith("nohint")) {
    if (block) {
      reasons.push("resembles: a hint block rendered for a row with no hint");
    }
    return reasons;
  }

  if (!block) {
    reasons.push("resembles: the S61 hint block is missing from the detail");
    return reasons;
  }

  // The block sits after the detail's `.actions` row (D-08, matrix 120).
  const actions = root.querySelector(".actions") as Element | null;
  if (!actions) {
    reasons.push("resembles: the detail has no .actions row");
  } else if (!afterNode(actions, block)) {
    reasons.push("resembles: the hint block is not rendered after the actions row");
  }

  // --- 116: chip order and the hint chip's border. ---------------------------
  // The S61 title is present and equals a detail chip (S63: chip and title agree).
  const title = block.querySelector(".resembles-title") as Element | null;
  const titleText = title ? nodeText(title).trim() : "";
  const detailChips = root.querySelector(".chips") as Element | null;
  const detailLabels = chipTexts(detailChips);
  const row = hostOf("PG-CANDIDATE-ROW");
  const rowLabels = chipTexts(row?.shadowRoot);
  // The row renders one chip the detail does not: its S30 merge-outcome chip,
  // always last (the detail shows the same outcome as a notice instead). Allow
  // the row exactly that one extra trailing chip before comparing the lists.
  const detailRow = detail.row as { merge_outcome?: unknown } | undefined;
  const rowComparable = detailRow?.merge_outcome != null ? rowLabels.slice(0, -1) : rowLabels;
  if (titleText.length === 0) {
    reasons.push("resembles: the S61 title is empty");
  } else if (!detailChips) {
    // A missing container is a regression that drops the hint chip from the
    // detail, never a pass (matrix 116).
    reasons.push("resembles: the detail has no .chips container (matrix 116)");
  } else if (!detailLabels.includes(titleText)) {
    reasons.push(`resembles: the detail title "${titleText}" matches no detail chip`);
  } else if (detailLabels.indexOf(titleText, detailLabels.indexOf(titleText) + 1) >= 0) {
    reasons.push(`resembles: the detail renders the hint chip "${titleText}" twice (matrix 116)`);
  }
  if (row && titleText && !rowLabels.includes(titleText)) {
    reasons.push(`resembles: the detail title "${titleText}" matches no row chip`);
  }
  // The detail renders the same chip set as the row, in the same order and the
  // same count (S60, S63): the hint chip immediately before the Overlaps chip,
  // and the combined chip replacing it. The ordered comparison catches a
  // reordered, duplicated or extra chip that the `.includes` test above passes
  // (matrix 116/117).
  if (
    detailChips &&
    rowComparable.length > 0 &&
    (detailLabels.length !== rowComparable.length ||
      detailLabels.some((label, i) => label !== rowComparable[i]))
  ) {
    reasons.push(
      `resembles: the detail chips [${detailLabels.join(" · ")}] are not the row chips ` +
        `[${rowComparable.join(" · ")}] in order (matrix 116)`,
    );
  }

  // Every chip: at least 24 px high (one line), no overflow and no ellipsis
  // (matrix 116, 117). The hint chip carries no accent and no dashed border.
  for (const chip of allElements().filter((el) => el.tagName === "PG-CHIP")) {
    const inner = chip.shadowRoot?.querySelector(".chip") as HTMLElement | null;
    if (!inner) {
      continue;
    }
    const style = getComputedStyle(inner);
    const rect = inner.getBoundingClientRect();
    if (rect.height > 0 && rect.height < 23.5) {
      reasons.push(`resembles: chip under 24 px (${rect.height.toFixed(1)} px)`);
    }
    if (inner.scrollWidth > inner.clientWidth + 1 && inner.clientWidth > 0) {
      reasons.push(`resembles: chip overflows its border (${inner.scrollWidth} > ${inner.clientWidth})`);
    }
    const clamp = (style as unknown as Record<string, string>).webkitLineClamp ?? "none";
    if (style.textOverflow === "ellipsis" || (clamp !== "" && clamp !== "none")) {
      reasons.push("resembles: a chip truncates or clamps its text");
    }
    if (!forced && nodeText(chip).trim() === titleText) {
      // The hint chip itself: transparent 1 px border, no accent, no dash.
      if (style.borderTopStyle !== "solid" || style.borderInlineStartStyle === "dashed") {
        reasons.push(`resembles: the hint chip border is ${style.borderTopStyle} (matrix 116)`);
      }
      const bc = parseColor(style.borderTopColor);
      if (bc && bc[3] > 0.05) {
        reasons.push(`resembles: the hint chip border is not transparent (${style.borderTopColor})`);
      }
    }
    // --- 118: under forced colours the chip border is CanvasText. ------------
    if (forced) {
      const canvasText = probeSystemColor("CanvasText");
      const bc = parseColor(style.borderTopColor);
      if (canvasText && bc && Math.abs(contrast(bc, canvasText)) > 1.01) {
        reasons.push(`resembles: forced-colors chip border ${style.borderTopColor} is not CanvasText`);
      }
    }
  }

  // --- 119: no element with accent text sits on the --pg-chip fill. ---------
  const actionsEl = block.querySelector(".resembles-actions") as Element | null;
  const accent = resemblesAccent(
    actionsEl?.querySelector("pg-button") ?? null,
  );
  const chipFillEl = (block.querySelector("pg-notice")?.shadowRoot?.querySelector(".notice") ??
    root.querySelector(".chips pg-chip")?.shadowRoot?.querySelector(".chip")) as Element | null;
  const chipFill = chipFillEl ? parseColor(getComputedStyle(chipFillEl).backgroundColor) : null;
  if (!forced && accent !== null && chipFill !== null) {
    for (const el of allElements()) {
      if (isSvg(el) || !isVisible(el) || directText(el).length === 0) {
        continue;
      }
      if (getComputedStyle(el).color !== accent) {
        continue;
      }
      const bg = effectiveBg(el);
      if (bg && Math.abs(contrast(bg, chipFill)) <= 1.01 && bg[3] > 0.5) {
        reasons.push(
          `resembles: accent text sits on the --pg-chip fill: ${describe(el)} "` +
            `${directText(el).slice(0, 30)}" (matrix 119)`,
        );
      }
    }
  }

  // --- 120: the figures table is a real table with the shipped semantics. ----
  const table = block.querySelector("table.resembles-table") as HTMLTableElement | null;
  if (!table) {
    reasons.push("resembles: the S61 figures table is missing");
  } else {
    if (table.getAttribute("role") !== "table") {
      reasons.push("resembles: the figures table has no role=table");
    }
    if (!(table.getAttribute("aria-label") ?? "").trim()) {
      reasons.push("resembles: the figures table has no aria-label");
    }
    const colHeaders = table.querySelectorAll('thead th[scope="col"]');
    const rowHeaders = table.querySelectorAll('tbody th[scope="row"]');
    const valueCells = table.querySelectorAll("tbody td.value");
    if (colHeaders.length !== 3) {
      reasons.push(`resembles: the table has ${colHeaders.length} column headers (want 3)`);
    }
    if (rowHeaders.length !== 2) {
      reasons.push(`resembles: the table has ${rowHeaders.length} row headers (want 2)`);
    }
    if (valueCells.length !== 4) {
      reasons.push(`resembles: the table has ${valueCells.length} value cells (want 4)`);
    }
  }

  // --- 121: the hint buttons are text-variant, 44 px, and Confirm stays the
  // only filled action in the detail. ----------------------------------------
  const hintButtons = Array.from(
    block.querySelectorAll(".resembles-actions pg-button"),
  ) as Element[];
  if (hintButtons.length === 0) {
    reasons.push("resembles: the hint block has no action buttons");
  }
  for (const host of hintButtons) {
    if (host.getAttribute("variant") !== "text") {
      reasons.push(`resembles: a hint button is not variant=text (matrix 121)`);
    }
    const inner = (host.shadowRoot?.querySelector("button") ?? host) as Element;
    const rect = inner.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0 && (rect.width < 43.5 || rect.height < 43.5)) {
      reasons.push(
        `resembles: hint button ${rect.width.toFixed(0)}x${rect.height.toFixed(0)} under 44 x 44 px`,
      );
    }
  }
  const filled = Array.from(root.querySelectorAll("pg-button")).filter(
    (el) => el.getAttribute("variant") === "filled",
  );
  if (filled.length !== 1 || !filled[0]?.classList.contains("confirm")) {
    reasons.push(`resembles: the pane has ${filled.length} filled buttons (want only Confirm)`);
  }

  // --- 124: no banned word, percent, brace, null or undefined in the block. --
  const blockText = nodeText(block);
  for (const bad of [
    "%",
    "{",
    "duplicate",
    "same device",
    "Duplikat",
    "gleiches Gerät",
    "identisch",
    "derselbe",
    "null",
    "undefined",
  ]) {
    if (blockText.toLowerCase().includes(bad.toLowerCase())) {
      reasons.push(`resembles: the hint text carries the banned "${bad}" (matrix 124)`);
    }
  }

  // --- 120/126: the block stays inside the header card and never overflows. --
  const card = root.querySelector("section.card") as Element | null;
  if (card) {
    const cardRect = card.getBoundingClientRect();
    const blockRect = block.getBoundingClientRect();
    if (blockRect.right > cardRect.right + 1 || blockRect.left < cardRect.left - 1) {
      reasons.push("resembles: the hint block overflows its header card (matrix 126)");
    }
  }

  // --- 122: the dialogs opened from the hint preselect the device. -----------
  resemblesDialogReasons(reasons, scenario);

  // --- 118: the forced-colors pass also covers the action row. ---------------
  if (forced && hintButtons.length > 0) {
    for (const host of hintButtons) {
      const inner = (host.shadowRoot?.querySelector("button") ?? host) as Element;
      const style = getComputedStyle(inner);
      const bc = parseColor(style.borderTopColor);
      const canvasText = probeSystemColor("CanvasText");
      if (canvasText && bc && Math.abs(contrast(bc, canvasText)) > 1.01) {
        reasons.push(`resembles: forced-colors hint button border is not CanvasText`);
      }
    }
  }

  return reasons;
}

/** A `CanvasText` colour read through a throwaway probe (matrix 118). */
function probeSystemColor(name: string): [number, number, number, number] | null {
  const probe = document.createElement("span");
  probe.style.color = name;
  probe.style.position = "absolute";
  document.body.appendChild(probe);
  const value = getComputedStyle(probe).color;
  probe.remove();
  return parseColor(value);
}

/** Matrix 122: the Compare and Merge-into-device dialogs opened from the hint.
 *  The device is pre-checked and focused, the submit is enabled but never
 *  focused, and an absent preselect leaves the dialog unchecked. */
function resemblesDialogReasons(reasons: string[], scenario: string): void {
  const expectChecked = !(scenario.endsWith("-absent") || scenario.endsWith("-shipped"));
  const isOpen = (host: Element | undefined): boolean =>
    Boolean((host?.shadowRoot?.querySelector("dialog") as HTMLDialogElement | null)?.open);
  // The device the hint names: the dialog must pre-check exactly this row, not
  // whichever row happens to be first (matrix 122).
  const detailRow = hostOf("PG-CANDIDATE-DETAIL")?.row as
    | { resembles?: { uuid?: unknown } | null }
    | undefined;
  const hintUuid = typeof detailRow?.resembles?.uuid === "string" ? detailRow.resembles.uuid : null;

  // A scenario whose steps open a dialog from the hint must end with that dialog
  // open: a shut dialog is a matrix 122 failure, never a silent skip. The `cta`
  // cell probes would still match pg-dialog's kept-mounted, hidden submit label,
  // so without this the matrix could pass on a closed dialog.
  const compareHost = hostOf("PG-COMPARE-DIALOG");
  if (scenario.startsWith("hint-compare")) {
    if (!compareHost || !isOpen(compareHost)) {
      reasons.push("resembles: the Compare dialog did not open (matrix 122)");
      return;
    }
    const radios = Array.from(
      compareHost.shadowRoot?.querySelectorAll<HTMLInputElement>('input[type="radio"]') ?? [],
    );
    const checked = radios.filter((r) => r.checked);
    if (expectChecked && checked.length !== 1) {
      reasons.push(`resembles: the Compare picker has ${checked.length} checked radios (want 1)`);
    }
    if (!expectChecked && checked.length !== 0) {
      reasons.push(`resembles: an absent preselect still checked a Compare radio (matrix 122)`);
    }
    const active = deepActiveElement();
    if (expectChecked && checked[0] && active !== checked[0]) {
      reasons.push("resembles: the pre-checked Compare radio is not the focused element");
    }
    if (expectChecked && checked[0] && hintUuid !== null && checked[0].value !== `device|${hintUuid}`) {
      reasons.push(
        `resembles: the Compare picker pre-checked "${checked[0].value}", not the hinted device (matrix 122)`,
      );
    }
    const submit = compareHost.shadowRoot?.querySelector(".footer pg-button");
    if (submit && deepActiveElement() === submit.shadowRoot?.querySelector("button")) {
      reasons.push("resembles: the Compare submit is the initial focus (matrix 122)");
    }
    // Matrix 122: a dialog opened by keyboard shows the shipped :focus-visible
    // ring on its preselected radio (the `.mark` sibling draws the outline).
    if (scenario.endsWith("-keyboard") && expectChecked && checked[0]) {
      if (!checked[0].matches(":focus-visible")) {
        reasons.push("resembles: the keyboard-opened Compare radio has no :focus-visible ring");
      }
      const mark = checked[0].parentElement?.querySelector(".mark") as Element | null;
      if (mark && getComputedStyle(mark).outlineStyle === "none") {
        reasons.push("resembles: the keyboard-opened Compare .mark shows no outline");
      }
    }
  }

  const mergeHost = hostOf("PG-MERGE-DEVICE-DIALOG");
  if (scenario.startsWith("hint-merge")) {
    if (!mergeHost || !isOpen(mergeHost)) {
      reasons.push("resembles: the Merge dialog did not open (matrix 122)");
      return;
    }
    const radios = Array.from(
      mergeHost.shadowRoot?.querySelectorAll<HTMLInputElement>('input[type="radio"]') ?? [],
    );
    const checked = radios.filter((r) => r.checked);
    if (expectChecked && checked.length !== 1) {
      reasons.push(`resembles: the Merge picker has ${checked.length} checked radios (want 1)`);
    }
    if (!expectChecked && checked.length !== 0) {
      reasons.push(`resembles: an absent preselect still checked a Merge radio (matrix 122)`);
    }
    const active = deepActiveElement();
    if (expectChecked && checked[0] && active !== checked[0]) {
      reasons.push("resembles: the pre-checked Merge radio is not the focused element");
    }
    if (expectChecked && checked[0] && hintUuid !== null && checked[0].value !== hintUuid) {
      reasons.push(
        `resembles: the Merge picker pre-checked "${checked[0].value}", not the hinted device (matrix 122)`,
      );
    }
    const submit = mergeHost.shadowRoot?.querySelector(".footer pg-button");
    if (submit && deepActiveElement() === submit.shadowRoot?.querySelector("button")) {
      reasons.push("resembles: the Merge submit is the initial focus (matrix 122)");
    }
  }
}

/** The row checks that apply to a surface, run per scenario (plan 11-08). */
export function rowCheckReasons(surface: string): string[] {
  const reasons: string[] = [];
  reasons.push(...chartContrastReasons());
  reasons.push(...flashReasons());
  if (surface === "heatmap") {
    reasons.push(...heatmapReasons());
  }
  if (
    surface === "capture" ||
    surface === "compare" ||
    surface === "devices" ||
    surface === "traces" ||
    surface === "share" ||
    surface === "training" ||
    surface === "resembles"
  ) {
    reasons.push(...phoneLayoutReasons());
  }
  if (
    surface === "capture" ||
    surface === "compare" ||
    surface === "devices" ||
    surface === "traces" ||
    surface === "share" ||
    surface === "training" ||
    surface === "resembles"
  ) {
    reasons.push(...tabStripReasons());
  }
  if (surface === "training") {
    reasons.push(...trainingSurfaceReasons());
  }
  if (surface === "resembles") {
    reasons.push(...resemblesSurfaceReasons());
  }
  if (surface === "merge") {
    reasons.push(...mergeSurfaceReasons());
  }
  if (surface === "backfill") {
    reasons.push(...backfillSurfaceReasons());
  }
  if (surface === "share") {
    reasons.push(...shareSurfaceReasons());
    reasons.push(...uploadSurfaceReasons());
  }
  reasons.push(...xssReasons());
  return reasons;
}
