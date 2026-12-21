// The mock-`hass` dev page driver (owner clarification "Visual harness").
//
// Reads the query string (theme, lang, tz, narrow, delay, grey), sets the Home
// Assistant theme variables on the document root, and mounts
// `<powerguesser-panel>` with a fake `hass` whose `callWS` answers the current
// scenario's fixtures after `delay` ms (and never, for a held answer). It exposes
// `window.__pgSurfaces`, `window.__pgAudit(cells?)` and `window.__pgRunAll(name)`,
// which runs every scenario of a surface in this one page load and returns one
// `__pgAudit` line per scenario.
import {
  HELD,
  surfaces,
  type CellProbe,
  type ClickSpec,
  type ProbeParam,
} from "./fixtures.ts";
import { measureBackstops } from "./measure.ts";
import {
  allElements,
  nodeText,
  rowCheckReasons,
  runAudit,
  sampleDeepFrame,
  sampleGridLine,
  shareLayoutSnapshot,
  type DeepFrame,
  type GridLineMark,
  type GridLineSample,
  type ShareLayoutSnapshot,
} from "./audit.ts";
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
// Two optional parameters for looking at one state by eye (the audit never sets
// them): `only` runs just the named scenario, so the page ends in its state, and
// `scrollto` scrolls the first element with that tag name to the top afterwards.
const onlyScenario = cfg[7] || params.get("only") || null;
const scrollToTag = cfg[8] || params.get("scrollto") || null;
// `measure` (cfg field 10) adds the numbers behind the Phase 17 backstop statements
// to the report (dev/measure.ts); the audit never sets it.
const measureFlag = cfg[9] === "measure";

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
  callWS: <T,>(msg: Record<string, unknown>): Promise<T> => {
    // The evidence record keeps every message the panel sent (Plan 17-11: the
    // upload audit checks the exact keys and values of each write).
    pgState().calls.push({ ...msg });
    return resolveAnswer(msg) as Promise<T>;
  },
  // The authenticated download answers from the active scenario's
  // `fetchWithAuth` entry (a 200 with a Blob, a 404 {code: not_found}, a 409
  // {code: export_corrupt}); a scenario with no entry gets the typed 404. The
  // requested path is recorded so the audit can check it carries no query.
  fetchWithAuth: (path: string): Promise<Response> => {
    const handler = activeAnswers["fetchWithAuth"];
    pgState().fetches.push(path);
    return new Promise((resolve, reject) => {
      window.setTimeout(() => {
        try {
          resolve(
            typeof handler === "function"
              ? (handler as (p: string) => Response)(path)
              : new Response(JSON.stringify({ code: "not_found" }), {
                  status: 404,
                  headers: { "content-type": "application/json" },
                }),
          );
        } catch (err) {
          reject(err);
        }
      }, delayMs);
    });
  },
};

/** The audit's per-scenario evidence of what the page did (Share surface): the
 *  paths fetched, the blob anchors clicked, the text a clipboard stub received,
 *  the tab selected after each key press and the active scenario's name. */
interface PgState {
  scenario: string;
  fetches: string[];
  downloads: { download: string; href: string }[];
  clipboardText: string | null;
  keyLog: string[];
  /** Every websocket message the panel sent in this scenario, in order. */
  calls: Record<string, unknown>[];
  /** The layout before and after each click of the scenario's steps. */
  presses: { pressed: string | null; before: ShareLayoutSnapshot; after: ShareLayoutSnapshot }[];
  /** One sample per animation frame of a deep-link scenario, and the frame count
   *  when its `routeAfter` was set (Phase 23). */
  frames?: DeepFrame[];
  routeFrame?: number;
  /** The grid-meter line (Phase 23, V11): one sample per animation frame from the
   *  mount, and a mark before the steps, after each press and at the end. */
  lineFrames?: GridLineSample[];
  lineMarks?: GridLineMark[];
}

function pgState(): PgState {
  const holder = window as unknown as { __pgState?: PgState };
  if (holder.__pgState === undefined) {
    holder.__pgState = {
      scenario: "",
      fetches: [],
      downloads: [],
      clipboardText: null,
      keyLog: [],
      calls: [],
      presses: [],
    };
  }
  return holder.__pgState;
}

// A programmatic `a[download]` click (the panel's one blob save) is recorded and
// cancelled, so the headless browser never writes a file while the audit still
// sees the file name and the `blob:` href the panel chose.
document.addEventListener(
  "click",
  (event) => {
    const target = event.target;
    if (target instanceof HTMLAnchorElement && target.hasAttribute("download")) {
      pgState().downloads.push({
        download: target.getAttribute("download") ?? "",
        href: target.href,
      });
      event.preventDefault();
    }
  },
  true,
);

/** A probe's parameters, with the language-formatted ones resolved. */
function resolveParams(
  params: Record<string, ProbeParam>,
): Record<string, string | number> {
  const out: Record<string, string | number> = {};
  for (const [name, value] of Object.entries(params)) {
    out[name] = typeof value === "function" ? value(lang) : value;
  }
  return out;
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

async function mountPanel(route?: unknown): Promise<void> {
  if (root === null) {
    return;
  }
  root.replaceChildren();
  const panel = document.createElement("powerguesser-panel") as HTMLElement & {
    hass?: HomeAssistant;
    narrow?: boolean;
    route?: unknown;
  };
  panel.hass = hass;
  panel.narrow = narrow;
  if (route !== undefined) {
    // A deep link opened cold: Home Assistant sets `route` on creation (Phase 23).
    panel.route = route;
  }
  root.appendChild(panel);
  await delay(delayMs + 60);
}

/** Record one sample per animation frame from here until `stopFrames` (Phase 23's
 *  deep-link scenarios: the selected tab and the focused element's top edge). */
let frameLoop = 0;
let framesOn = false;
function startFrames(): void {
  const state = pgState();
  state.frames = [];
  state.routeFrame = undefined;
  framesOn = true;
  const tick = (): void => {
    if (!framesOn) {
      return;
    }
    state.frames?.push(sampleDeepFrame());
    frameLoop = window.requestAnimationFrame(tick);
  };
  frameLoop = window.requestAnimationFrame(tick);
}
function stopFrames(): void {
  framesOn = false;
  window.cancelAnimationFrame(frameLoop);
}

/** The grid-meter line's own frame series (Phase 23 plan 02, V11): one sample per
 *  animation frame from the mount, so a line that appears late is seen. */
let lineLoop = 0;
let lineTimer = 0;
let lineOn = false;
function startLineFrames(): void {
  const state = pgState();
  state.lineFrames = [];
  state.lineMarks = [];
  lineOn = true;
  const tick = (): void => {
    if (!lineOn) {
      return;
    }
    state.lineFrames?.push(sampleGridLine());
    lineLoop = window.requestAnimationFrame(tick);
  };
  lineLoop = window.requestAnimationFrame(tick);
  // A headless browser under load hands out few animation frames, so a timer takes
  // a sample every 8 ms as well: the first populated state is seen either way.
  lineTimer = window.setInterval(() => {
    state.lineFrames?.push(sampleGridLine());
  }, 8);
}
function stopLineFrames(): void {
  lineOn = false;
  window.cancelAnimationFrame(lineLoop);
  window.clearInterval(lineTimer);
}
function markLine(when: string): void {
  pgState().lineMarks?.push({ when, sample: sampleGridLine() });
}

/** Clear the deep-link frame recorders' state before a scenario runs. A helper
 *  (not an inline assignment) so TypeScript does not narrow `state.frames` to
 *  `undefined` for the rest of `__pgRunAll`'s loop body. */
function resetFrameState(): void {
  const state = pgState();
  state.frames = undefined;
  state.routeFrame = undefined;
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

/** Whether a `press` key is a native button activation key. Enter and Space
 *  activate a `<button>` through the browser's own key handling; the synthetic
 *  keydown/keyup pair a `ClickSpec` can dispatch never does. */
function isButtonActivationKey(el: HTMLElement, key: string): boolean {
  return (
    el.tagName.toLowerCase() === "button" &&
    (key === "Enter" || key === " " || key === "Space")
  );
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
  if (spec.inner !== undefined) {
    // A control the default pick cannot reach (a native checkbox or select).
    const inner = target.shadowRoot?.querySelector(spec.inner) as HTMLElement | null | undefined;
    if (!inner) {
      throw new Error(`inner target not found: <${spec.tag}> ${spec.inner}`);
    }
    if (spec.value !== undefined) {
      (inner as HTMLSelectElement).value = spec.value;
      inner.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    } else if (spec.type !== undefined) {
      // A typed value: the element gets the text, then the `input` and the
      // `change` a person's typing and leaving the field fire (plan 22-11).
      (inner as HTMLInputElement).value = spec.type;
      inner.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
      inner.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
    } else {
      inner.click();
    }
  } else if (spec.press !== undefined) {
    const key = spec.press;
    const el = clickable(target);
    if (isButtonActivationKey(el, key)) {
      // A native <button> activates on Enter/Space through the browser's own key
      // handling, which untrusted `dispatchEvent` key events never trigger (pg-tabs
      // carries its own @keydown handler; pg-button relies on the native button).
      // Focus and activate it the way a real press does, so the keyboard-opened
      // Compare dialog really opens (matrix 122).
      el.focus();
      el.click();
    } else {
      for (const type of ["keydown", "keyup"]) {
        el.dispatchEvent(
          new KeyboardEvent(type, { key, bubbles: true, composed: true, cancelable: true }),
        );
      }
    }
  } else {
    clickable(target).click();
  }
  await delay(delayMs + 60);
  if (spec.press !== undefined) {
    // Which tab the strip selected after the key (roving tabindex, UI-SPEC 60).
    const selected = allElements().find(
      (el) => el.getAttribute("role") === "tab" && el.getAttribute("aria-selected") === "true",
    );
    pgState().keyLog.push((selected?.id ?? "").replace(/^tab-/, ""));
  }
}

/** The card 6 control a step presses, by the name `shareLayoutSnapshot` uses. */
function pressedKey(spec: ClickSpec): string | null {
  if (spec.inner === "input.tick") {
    return "tick";
  }
  if (spec.inner === "input.schedule") {
    return "schedule";
  }
  if (spec.tag === "pg-button") {
    if (spec.key === "share.upload.now.cta") {
      return "now";
    }
    if (spec.key === "share.upload.withdraw.cta") {
      return "withdraw";
    }
    if (spec.key === "share.upload.consent.cta" || spec.key === "share.upload.reconsent.cta") {
      return "give";
    }
  }
  return null;
}

/** A scenario step: the click, with the Share layout recorded just before and
 *  after it, so the audit can tell what moved at the press. */
async function pressStep(spec: ClickSpec): Promise<void> {
  const before = shareLayoutSnapshot();
  await clickSpec(spec);
  pgState().presses.push({ pressed: pressedKey(spec), before, after: shareLayoutSnapshot() });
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
      typeof spec === "string"
        ? t(lang, spec)
        : t(lang, spec.key, resolveParams(spec.params));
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
    if (onlyScenario !== null && scenario.name !== onlyScenario) {
      continue;
    }
    activeAnswers = scenario.answers();
    activeCells = scenario.cells;
    scenarioName = scenario.name;
    // A fresh evidence record per scenario; a clipboard stub of an earlier
    // scenario is removed so the platform's own `navigator.clipboard` is back.
    const state = pgState();
    state.scenario = scenario.name;
    state.fetches = [];
    state.downloads = [];
    state.clipboardText = null;
    state.keyLog = [];
    state.calls = [];
    state.presses = [];
    state.lineFrames = undefined;
    state.lineMarks = undefined;
    resetFrameState();
    Reflect.deleteProperty(navigator, "clipboard");
    // An offline scenario mounts with hass.connected false, so the panel's write
    // controls render aria-disabled (UI-SPEC Banners Offline).
    hass.connected = scenario.offline !== true;
    clearTraces();
    clearDevices();
    clearCapture();
    clearResidual();
    scenario.before?.();
    const deep = scenario.route !== undefined || scenario.routeAfter !== undefined;
    const line = scenario.gridLine === true;
    // A throw anywhere in the scenario body (a mount or a step) must not leak the
    // recorders into the next scenario of the same headless browser, so the whole
    // body from the first recorder start runs in try/finally and the finally stops
    // both frame recorders (both stops are idempotent).
    try {
      if (deep) {
        startFrames();
      }
      if (line) {
        startLineFrames();
      }
      await mountPanel(scenario.route);
      for (const click of surface.open) {
        await clickSpec(click);
      }
      await delay(delayMs + 60);
      if (line) {
        markLine("before the steps");
      }
      for (const click of scenario.steps ?? []) {
        await pressStep(click);
        if (line) {
          markLine(`after ${pressedKey(click) ?? click.key ?? click.tag}`);
        }
      }
      if (scenario.routeAfter !== undefined) {
        // A route arriving while the panel is open: HA forwards the changed `route`.
        const panel = document.querySelector("powerguesser-panel") as
          | (HTMLElement & { route?: unknown })
          | null;
        // One sample taken here, not left to an animation frame: the state just
        // before the route is what "exactly one change" is counted from, and a frame
        // that the browser dropped must not hide it.
        state.frames?.push(sampleDeepFrame());
        state.routeFrame = state.frames?.length ?? 0;
        if (panel !== null) {
          panel.route = scenario.routeAfter;
        }
      }
      await delay(delayMs + 120 + (scenario.settle ?? 0));
      if (line) {
        stopLineFrames();
        markLine("the end");
      }
      if (deep) {
        stopFrames();
        // The state the probes read is the last sample.
        state.frames?.push(sampleDeepFrame());
      }
      lines.push(window.__pgAudit());
    } finally {
      stopLineFrames();
      stopFrames();
    }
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
        body: JSON.stringify({
        surface: surfaceParam,
        lines,
        measure: measureFlag ? measureBackstops() : undefined,
      }),
      });
    } catch {
      /* the driver falls back to the node-side timeout */
    }
    if (scrollToTag !== null) {
      allElements()
        .find((el) => el.tagName === scrollToTag.toUpperCase())
        ?.scrollIntoView({ block: "start" });
    }
    document.title = "pg-audit-done";
  })();
}
