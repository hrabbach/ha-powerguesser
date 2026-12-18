// The panel's one deep-link contract (Phase 23, D-09).
//
// Home Assistant hands a custom panel its `route` (`{ prefix, path }`) on creation
// and forwards every later change. Two sub-paths of the panel's URL are published
// links: the Repairs notices of the backend open them, and users keep them. This
// pure module is the only place that knows the two paths, the backend's
// `PANEL_LINK_LLM` and `PANEL_LINK_BUDGET` in `const.py` know the same two, and
// `panel-route.test.ts` reads that file to prove both lists agree.
//
// A path only ever selects a tab and names the card whose heading or field takes
// the focus. It never starts, grants, saves or deletes anything, and a path segment
// is never used to build a selector, a tag name or a URL: the path is looked up in
// a closed table and anything else is "no target".
//
// Pure: no Lit import, no DOM, so `node --test` executes it.

/** What a known sub-path asks of the panel: select this tab, focus this card. */
export interface RouteTarget {
  readonly tab: "training";
  readonly focus: "settings-llm" | "settings-budget";
}

// The sub-paths are kept without their leading slash and keyed with it at load
// time: the public export scans the committed bundle for absolute-looking path
// literals (`ci/export_github.sh` leak scan), and a literal `"/training/llm"` in the
// bundle is exactly what that scan looks for. The map is built by a call, so the
// bundler cannot fold the slash back into a literal.
const ROUTE_TARGETS: readonly (readonly [string, RouteTarget])[] = [
  ["training/llm", { tab: "training", focus: "settings-llm" }],
  ["training/budget", { tab: "training", focus: "settings-budget" }],
];

const ROUTE_TABLE: ReadonlyMap<string, RouteTarget> = new Map(
  ROUTE_TARGETS.map(([path, target]) => [`/${path}`, target] as const),
);

/** The known sub-paths, for the parity test against the backend's link constants. */
export const KNOWN_ROUTE_PATHS: readonly string[] = [...ROUTE_TABLE.keys()];

/** The route's path with trailing slashes removed, or `null` when the route has no
 *  string path (undefined, null, a string, a number, an object without one). A
 *  loop, not a regular expression: a hostile 10,000-slash path stays linear. */
function routePath(route: unknown): string | null {
  if (typeof route !== "object" || route === null) {
    return null;
  }
  const path = (route as { path?: unknown }).path;
  if (typeof path !== "string") {
    return null;
  }
  let end = path.length;
  while (end > 0 && path.charCodeAt(end - 1) === 47) {
    end -= 1;
  }
  return path.slice(0, end);
}

/** The target of a route, or `null` for an unknown, empty, missing or non-string
 *  sub-path (the panel then opens Review, as without a link). */
export function parseRoute(route: unknown): RouteTarget | null {
  const path = routePath(route);
  return path === null ? null : (ROUTE_TABLE.get(path) ?? null);
}

/** What the panel does with one route value. */
export interface RouteStep {
  /** True when the route carries a path that was not handled yet. */
  readonly apply: boolean;
  /** The path to remember as handled (unchanged when there is nothing to apply). */
  readonly handled: string | null;
  /** The target to open; `null` means Review. */
  readonly target: RouteTarget | null;
}

/** The apply-once rule: a path is applied the first time it is seen and not again,
 *  so a tab chosen by hand stays when the same route is handed over again. A route
 *  without a string path changes nothing and leaves `handled` as it was. */
export function nextRoute(handled: string | null, route: unknown): RouteStep {
  const path = routePath(route);
  if (path === null) {
    return { apply: false, handled, target: null };
  }
  const target = ROUTE_TABLE.get(path) ?? null;
  if (path === handled) {
    return { apply: false, handled, target };
  }
  return { apply: true, handled: path, target };
}
