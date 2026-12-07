// The mock-`hass` dev page driver (owner clarification "Visual harness").
//
// Reads the query string (theme, lang, tz, narrow, delay, grey), sets the Home
// Assistant theme variables on the document root, and mounts
// `<powerguesser-panel>` with a fake `hass` whose `callWS` answers the current
// scenario's fixtures after `delay` ms (and never, for a held answer). It exposes
// `window.__pgSurfaces`, `window.__pgAudit(cells?)` and `window.__pgRunAll(name)`,
// which runs every scenario of a surface in this one page load and returns one
// `__pgAudit` line per scenario.
import { HELD, surfaces, type CellProbe, type ClickSpec } from "./fixtures.ts";
import { allElements, nodeText, rowCheckReasons, runAudit } from "./audit.ts";
import { clearCapture, clearDevices, clearResidual, clearTraces, session } from "../src/lib/store.ts";
import { t, type Lang } from "../src/lib/i18n.ts";
import type { HomeAssistant } from "../src/lib/api.ts";
import "../src/panel.ts";

interface ThemeVars {
  bg: string;
  surface: string;
  text: string;
  text2: string;
  divider: string;
  primary: string;
  error: string;
}

const THEMES: Record<string, ThemeVars> = {
  light: {
    bg: "#fafafa",
    surface: "#ffffff",
    text: "#212121",
    text2: "#727272",
    divider: "rgba(0, 0, 0, 0.12)",
    primary: "#03a9f4",
    error: "#db4437",
  },
  dark: {
    bg: "#111111",
    surface: "#1c1c1c",
    text: "#e1e1e1",
    text2: "#9b9b9b",
    divider: "rgba(225, 225, 225, 0.12)",
    primary: "#03a9f4",
    error: "#db4437",
  },
  orange: {
    bg: "#fafafa",
    surface: "#ffffff",
    text: "#212121",
    text2: "#727272",
    divider: "rgba(0, 0, 0, 0.12)",
    primary: "#ff9800",
    error: "#db4437",
  },
  purple: {
    bg: "#fafafa",
    surface: "#ffffff",
    text: "#212121",
    text2: "#727272",
    divider: "rgba(0, 0, 0, 0.12)",
    primary: "#9c27b0",
    error: "#db4437",
  },
};

const params = new URLSearchParams(location.search);
// One `cfg` parameter (theme, lang, width, height, narrow, grey) keeps the URL
// free of `&`, which the Windows shell shim would read as a command separator.
const cfg = (params.get("cfg") ?? "").split(",");
const themeName = cfg[0] || params.get("theme") || "light";
const lang: Lang = cfg[1] === "de" || params.get("lang") === "de" ? "de" : "en";
const tz = params.get("tz") ?? "Europe/Berlin";
const delayMs = Number(params.get("delay") ?? 25);
const narrow = cfg[4] === "1" || params.get("narrow") === "1";
const grey = cfg[5] === "1" || params.get("grey") === "1";
const surfaceParam = cfg[6] ?? params.get("surface") ?? "";

function applyTheme(vars: ThemeVars): void {
  const style = document.documentElement.style;
  style.setProperty("--primary-background-color", vars.bg);
  style.setProperty("--card-background-color", vars.surface);
  style.setProperty("--primary-text-color", vars.text);
  style.setProperty("--secondary-text-color", vars.text2);
  style.setProperty("--divider-color", vars.divider);
  style.setProperty("--primary-color", vars.primary);
  style.setProperty("--error-color", vars.error);
  style.setProperty("--ha-font-family-body", "Roboto, system-ui, sans-serif");
  document.documentElement.style.setProperty(
    "color-scheme",
    themeName === "dark" ? "dark" : "light",
  );
  document.documentElement.style.background = vars.bg;
  document.body.style.filter = grey ? "grayscale(1)" : "";
}

applyTheme(THEMES[themeName] ?? THEMES.light);
document.documentElement.lang = lang;

const root = document.getElementById("app");
let activeAnswers: Record<string, unknown> = {};
let activeCells: Record<string, CellProbe> = {};
let scenarioName = "";

function resolveAnswer(msg: Record<string, unknown>): Promise<unknown> {
  const type = String(msg.type ?? "");
  if (!(type in activeAnswers)) {
    return Promise.reject({ code: "unknown", message: `no fixture for ${type}` });
  }
  const answer = activeAnswers[type];
  if (answer === HELD) {
    return new Promise(() => {});
  }
  return new Promise((resolve, reject) => {
    window.setTimeout(() => {
      try {
        const value = typeof answer === "function" ? (answer as (m: unknown) => unknown)(msg) : answer;
        if (value === HELD) {
          return;
        }
        resolve(value);
      } catch (err) {
        reject(err);
      }
    }, delayMs);
  });
}

const hass: HomeAssistant = {
  language: lang,
  connected: true,
  config: { time_zone: tz },
  callWS: <T,>(msg: Record<string, unknown>): Promise<T> =>
    resolveAnswer(msg) as Promise<T>,
};

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

async function mountPanel(): Promise<void> {
  if (root === null) {
    return;
  }
  root.replaceChildren();
  const panel = document.createElement("powerguesser-panel") as HTMLElement & {
    hass?: HomeAssistant;
    narrow?: boolean;
  };
  panel.hass = hass;
  panel.narrow = narrow;
  root.appendChild(panel);
  await delay(delayMs + 60);
}

function clickable(el: Element): HTMLElement {
  if (el.shadowRoot) {
    const inner = el.shadowRoot.querySelector("button, a, [role=button], [role=radio]");
    if (inner) {
      return inner as HTMLElement;
    }
  }
  return el as HTMLElement;
}

async function clickSpec(spec: ClickSpec): Promise<void> {
  const label =
    spec.key !== undefined ? t(lang, spec.key, spec.params) : spec.text;
  const ariaOf = (el: Element): string => {
    const own = el.getAttribute("aria-label") ?? "";
    const inner =
      (el as HTMLElement).shadowRoot
        ?.querySelector("[aria-label]")
        ?.getAttribute("aria-label") ?? "";
    return `${own} ${inner}`;
  };
  const candidates = allElements().filter((el) => {
    if (el.tagName.toLowerCase() !== spec.tag.toLowerCase()) {
      return false;
    }
    if (label !== undefined && !nodeText(el).includes(label) && !ariaOf(el).includes(label)) {
      return false;
    }
    return true;
  });
  const target = candidates[spec.index ?? 0];
  if (!target) {
    throw new Error(`click target not found: <${spec.tag}> ${label ?? ""}`);
  }
  clickable(target).click();
  await delay(delayMs + 60);
}

declare global {
  interface Window {
    __pgSurfaces: typeof surfaces;
    __pgAudit: (cells?: Record<string, CellProbe>) => string;
    __pgRunAll: (surfaceName: string) => Promise<string[]>;
    __pgSession: () => { draft: unknown; rangeS: number; scrollY: number };
    __pgTouchSwipe: (dy: number) => Record<string, unknown>;
  }
}

window.__pgSurfaces = surfaces;

window.__pgSession = () => ({
  draft: session.draft,
  rangeS: session.residual.rangeS,
  scrollY: window.scrollY,
});

/** An unarmed vertical touch swipe over the draw layer (the S10 touch check).
 *
 *  Finds the first `.draw-layer` across shadow roots, dispatches a touch
 *  start/move/end swipe of `dy` px and returns the layer's computed
 *  `touch-action`, the draft (must stay null when disarmed) and the scroll
 *  position. Synthetic touch events do not scroll natively, so the page's own
 *  scroll is measured separately with the browser's scroll command. */
window.__pgTouchSwipe = (dy: number): Record<string, unknown> => {
  const walk = (node: Node): HTMLElement | null => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      const el = node as HTMLElement;
      if (el.classList?.contains("draw-layer")) {
        return el;
      }
      if (el.shadowRoot) {
        const found = walk(el.shadowRoot);
        if (found) {
          return found;
        }
      }
    }
    for (const child of Array.from(node.childNodes)) {
      const found = walk(child);
      if (found) {
        return found;
      }
    }
    return null;
  };
  const host = document.querySelector("powerguesser-panel");
  const layer = host ? walk(host) : null;
  const before = window.scrollY;
  if (!layer) {
    return { error: "no draw layer", draft: session.draft, scrollYBefore: before };
  }
  const rect = layer.getBoundingClientRect();
  const x = rect.left + rect.width / 2;
  const y = rect.top + Math.min(40, rect.height / 2);
  const makeTouch = (clientY: number): Touch =>
    new Touch({
      identifier: 1,
      target: layer,
      clientX: x,
      clientY,
      pageX: x,
      pageY: clientY,
    });
  const dispatch = (type: string, arr: Touch[]): void => {
    layer.dispatchEvent(
      new TouchEvent(type, {
        bubbles: true,
        cancelable: true,
        composed: true,
        touches: arr,
        targetTouches: arr,
        changedTouches: [makeTouch(y)],
      }),
    );
  };
  dispatch("touchstart", [makeTouch(y)]);
  dispatch("touchmove", [makeTouch(y - dy)]);
  dispatch("touchend", []);
  return {
    touchAction: getComputedStyle(layer).touchAction,
    draft: session.draft,
    scrollYBefore: before,
    scrollYAfter: window.scrollY,
    scrollHeight: document.documentElement.scrollHeight,
    innerHeight: window.innerHeight,
  };
};

window.__pgAudit = (cells?: Record<string, CellProbe>): string => {
  // The registry holds i18n keys, or a key with the values that resolve its
  // placeholders; resolve them to the text that must be visible.
  const resolved: Record<string, string> = {};
  for (const [cell, spec] of Object.entries(cells ?? activeCells)) {
    resolved[cell] =
      typeof spec === "string" ? t(lang, spec) : t(lang, spec.key, spec.params);
  }
  const outcome = runAudit(resolved);
  // The plan 11-08 row checks (UI-SPEC Verification Matrix rows 15, 19, 20, 21, 25).
  const rowReasons = rowCheckReasons(surfaceParam);
  const reasons = [...outcome.reasons, ...rowReasons];
  const ok = outcome.ok && rowReasons.length === 0;
  return ok
    ? `PASS ${scenarioName} cells=${outcome.cells.join(",")}`
    : `FAIL: ${scenarioName} ${reasons.join(" | ")}`;
};

window.__pgRunAll = async (surfaceName: string): Promise<string[]> => {
  const surface = surfaces[surfaceName];
  if (!surface) {
    throw new Error(`unknown surface: ${surfaceName}`);
  }
  const lines: string[] = [];
  for (const scenario of surface.scenarios) {
    activeAnswers = scenario.answers();
    activeCells = scenario.cells;
    scenarioName = scenario.name;
    // An offline scenario mounts with hass.connected false, so the panel's write
    // controls render aria-disabled (UI-SPEC Banners Offline).
    hass.connected = scenario.offline !== true;
    clearTraces();
    clearDevices();
    clearCapture();
    clearResidual();
    scenario.before?.();
    await mountPanel();
    for (const click of surface.open) {
      await clickSpec(click);
    }
    await delay(delayMs + 60);
    for (const click of scenario.steps ?? []) {
      await clickSpec(click);
    }
    await delay(delayMs + 120);
    lines.push(window.__pgAudit());
  }
  return lines;
};

// A page load driven by the audit starts the whole surface itself and posts the
// result to /report, so the driver needs no `eval` that awaits a promise.
if (surfaceParam && surfaceParam in surfaces) {
  void (async () => {
    let lines: string[];
    try {
      lines = await window.__pgRunAll(surfaceParam);
    } catch (err) {
      lines = [`FAIL: harness ${err instanceof Error ? err.message : String(err)}`];
    }
    try {
      await fetch("/report", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ surface: surfaceParam, lines }),
      });
    } catch {
      /* the driver falls back to the node-side timeout */
    }
    document.title = "pg-audit-done";
  })();
}
