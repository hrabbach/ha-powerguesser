// The leftover-tab version rule (D-09, RESEARCH Pattern 5, Pitfall 2).
//
// A bundle cannot contain its own content hash, so the reload decision combines
// two signals: the compiled `API_VERSION` (a plain integer) and the loaded
// bundle hash read from the `?v=` of the URL the module was actually served
// from (`import.meta.url`), compared with what `powerguesser/info` reports.
//
// `API_VERSION` must equal `panel_api.API_VERSION`; `test/version.test.ts`
// pins the equality and asserts the line form it parses, so a reworded Python
// constant cannot silently switch the drift guard off.
export const API_VERSION = 1;

/** The `powerguesser/info` answer (bundle_hash is null when unreadable). */
export interface ServerInfo {
  api_version: number;
  bundle_hash: string | null;
}

/** What the executing bundle knows about itself. */
export interface LoadedVersion {
  apiVersion: number;
  bundleHash: string | null;
}

/** The `?v=` query parameter of a module URL, or null when there is none.
 *
 *  `new URL(...).searchParams` reads the query only and drops any URL fragment,
 *  so `…/panel.js?v=abc#frag` reads `abc` rather than the `abc#frag` that manual
 *  slicing kept (which would make `reloadRequired` banner forever). The module's
 *  own URL is the base so a root-relative path still resolves; an absolute
 *  `import.meta.url` (the real input) is unaffected, so the query never changes
 *  (review !24). An unparseable URL returns null. */
export function hashFromModuleUrl(url: string): string | null {
  try {
    return new URL(url, import.meta.url).searchParams.get("v");
  } catch {
    return null;
  }
}

/** True when this open panel is older than the running server.
 *
 *  An `api_version` mismatch always wins. A hash is only compared when both
 *  sides have one: a null on either side means there is no hash to compare
 *  (a null server hash is the unreadable-bundle answer of plan 10-01, where a
 *  reload would not help). */
export function reloadRequired(server: ServerInfo, loaded: LoadedVersion): boolean {
  if (server.api_version !== loaded.apiVersion) {
    return true;
  }
  if (loaded.bundleHash && server.bundle_hash) {
    return loaded.bundleHash !== server.bundle_hash;
  }
  return false;
}
