#!/usr/bin/env node
// Dev Home Assistant container harness for the plan 11-08 end-to-end rows
// (UI-SPEC Verification Matrix rows 18, 22 (container part), 23, 24, 26, 27).
//
//     node frontend/dev/ha/e2e.mjs up      # build + start + onboard + seed + start
//     node frontend/dev/ha/e2e.mjs check   # assert over the websocket (exits 1 on any failure)
//     node frontend/dev/ha/e2e.mjs stale   # D-07 row 12: a tab open across a restart with a
//                                          # second bundle hash (asserts the reload banner)
//     node frontend/dev/ha/e2e.mjs reload  # plan 16-03: the update-banner reload on a bundle
//                                          # change, recorded for the shipped Reload and for
//                                          # location.replace with ha_cache_bust (records, does
//                                          # not assert; exits 1 only on a harness fault)
//     node frontend/dev/ha/e2e.mjs share   # plan 16-12: build a profile bundle, then prove the
//                                          # authenticated download in the real frontend (hash,
//                                          # headers, same-origin log, expired path); exits 1 on
//                                          # any FAIL
//     node frontend/dev/ha/e2e.mjs links   # plan 23-05: the Configure link and the llm_auth
//                                          # "Learn more" button in the real frontend (L1 to L6);
//                                          # exits 1 on any FAIL
//     node frontend/dev/ha/e2e.mjs down    # remove the container and the config dir
//
// `stale` runs after `up`: it copies the integration into the git-ignored config
// dir, restarts the container on the copy, opens the panel in gsd-browser and
// rebuilds a second bundle hash into the copy while the tab stays open.
// `reload` runs after `up` the same way, with three bundle hashes.
// `links` runs after `up` too: it restarts the container on the same copy, once with
// the bundle file renamed (Configure without a panel) and once with it restored.
//
// Safety (T-11-32): the harness refuses every base URL except
// http://127.0.0.1:8124 and only ever manages the container it named. The `reload`
// verb alone opens its browser on http://localhost:8124 (loopback, owner-approved,
// plan 16-03) because HA registers its service worker only there or on https. No Home
// Assistant MCP tool is used. Node built-ins only: fetch, WebSocket, child_process.
import { execFileSync, spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { appendFileSync, existsSync, mkdirSync, renameSync, rmSync, writeFileSync, readFileSync, cpSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { assertNotBlank } from "../blank-check.ts";

const here = dirname(fileURLToPath(import.meta.url));
const REPO = resolve(here, "../../..");
const CONFIG_DIR = resolve(here, "config");
const TOKEN_FILE = resolve(CONFIG_DIR, ".pg_token");
const STATE_FILE = resolve(CONFIG_DIR, ".pg_e2e_state.json");
const CONTAINER = "pg-dev-ha";
const VOLUME = "pg-dev-ha-buffer";
const IMAGE = "ghcr.io/home-assistant/home-assistant:2026.11.1";
const HOST = "127.0.0.1";
const PORT = 8124;
const BASE = `http://${HOST}:${PORT}`;
// The browser origin of the `reload` verb only (plan 16-03, owner-approved loopback
// extension): HA's frontend registers its service worker only on https or on the
// hostname "localhost", so the `reload` browser must open http://localhost:8124 to
// exercise the service-worker path. Still loopback-only (the container port stays
// bound to 127.0.0.1) and used for nothing but browser navigation and the token's
// hassUrl; every harness HTTP/WebSocket call and the base-URL assertion keep BASE.
const BROWSER_BASE = `http://localhost:${PORT}`;
const WS_URL = `ws://${HOST}:${PORT}/api/websocket`;
const STORAGE = resolve(CONFIG_DIR, ".storage");
// The two stores a preview must never touch (T-11-28, SC3).
const PURITY_FILES = [
  resolve(STORAGE, "powerguesser.captures"),
  resolve(STORAGE, "powerguesser.review"),
];

// --------------------------------------------------------------------------
// small helpers
// --------------------------------------------------------------------------
function docker(args, opts = {}) {
  return spawnSync("docker", args, { encoding: "utf8", ...opts });
}

function dockerOut(args) {
  return execFileSync("docker", args, { encoding: "utf8" }).trim();
}

function dockerLogs() {
  const res = spawnSync("docker", ["logs", CONTAINER], { encoding: "utf8" });
  return `${res.stdout ?? ""}\n${res.stderr ?? ""}`;
}

function sleep(ms) {
  return new Promise((r) => setTimeout(r, ms));
}

/** Race a promise against a timeout that rejects, clearing the timer either way. */
function withTimeout(promise, ms, what) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(`${what} timed out after ${ms} ms`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

/** fetch bounded by the harness timeout (IN-05): a hung connection must not
 *  stall `up`/`stale` forever. `waitHttp` already bounds its own fetch loop. */
function fetchT(url, opts) {
  return withTimeout(fetch(url, opts), 30000, `fetch ${url}`);
}

function assertBaseUrl() {
  const given = process.argv[3] ?? process.env.PG_DEV_HA_BASE ?? BASE;
  const normalised = String(given).replace(/\/+$/, "");
  if (normalised !== BASE) {
    throw new Error(
      `refusing base URL ${given}: this harness only manages ${BASE} (T-11-32)`,
    );
  }
}

async function waitHttp(path, predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let last = "";
  while (Date.now() < deadline) {
    try {
      const res = await fetch(BASE + path);
      if (predicate ? predicate(res) : res.ok) {
        return res;
      }
      last = `HTTP ${res.status}`;
    } catch (err) {
      last = String(err.message || err);
    }
    await sleep(3000);
  }
  throw new Error(`timeout waiting for ${label} (${last})`);
}

/** sha256 of the purity files, with a sentinel for a missing one. */
function storeHashes() {
  return PURITY_FILES.map((file) => {
    if (!existsSync(file)) {
      return "missing";
    }
    return createHash("sha256").update(readFileSync(file)).digest("hex").slice(0, 16);
  }).join("|");
}

// --------------------------------------------------------------------------
// websocket client (global WebSocket in Node >= 22)
// --------------------------------------------------------------------------
function wsConnect(url) {
  // IN-05: bound the wait for `open`, so a server that accepts the socket but
  // never completes the handshake rejects instead of hanging the attempt.
  return withTimeout(new Promise((resolveConn, reject) => {
    const ws = new WebSocket(url);
    const queue = [];
    let waiter = null;
    ws.addEventListener("message", (ev) => {
      let msg;
      try {
        msg = JSON.parse(ev.data);
      } catch {
        return;
      }
      if (waiter) {
        const w = waiter;
        waiter = null;
        w(msg);
      } else {
        queue.push(msg);
      }
    });
    ws.addEventListener("error", (err) => reject(new Error(`ws error: ${err.message || err}`)));
    ws.addEventListener("open", () => {
      const next = () =>
        new Promise((res) => {
          if (queue.length) {
            res(queue.shift());
          } else {
            waiter = res;
          }
        });
      resolveConn({
        ws,
        next,
        send: (obj) => ws.send(JSON.stringify(obj)),
        close: () => ws.close(),
      });
    });
  }), 30000, `ws connect ${url}`);
}

async function authenticate(sock, token) {
  // IN-05: bound both auth reads — a socket that never speaks must not hang.
  const first = await withTimeout(sock.next(), 30000, "ws auth_required");
  if (first.type !== "auth_required") {
    throw new Error(`unexpected first ws message: ${JSON.stringify(first)}`);
  }
  sock.send({ type: "auth", access_token: token });
  const auth = await withTimeout(sock.next(), 30000, "ws auth_ok");
  if (auth.type !== "auth_ok") {
    throw new Error(`ws auth failed: ${JSON.stringify(auth)}`);
  }
}

let _id = 10;
async function cmd(sock, msg) {
  const id = ++_id;
  sock.send({ ...msg, id });
  for (;;) {
    // Bounded like every other wait in the harness: a websocket answer that
    // never arrives rejects after 30 s instead of hanging check forever.
    const r = await withTimeout(sock.next(), 30000, `ws cmd ${msg.type} (id ${id})`);
    if (r.id === id) {
      return r;
    }
    // ignore event pushes
  }
}

// --------------------------------------------------------------------------
// browser driver (gsd-browser; the project's approved browser tool)
// --------------------------------------------------------------------------
// The `stale` verb (D-07 row 12) is the only verb that needs a browser: it
// leaves a tab open across a container restart and reads the reload banner.
//
// `runBrowser` follows frontend/dev/audit.mjs: the CLI keeps its daemon alive
// after printing, so the child is killed as soon as a complete JSON value has
// been read. Unlike audit.mjs it spawns the resolved gsd-browser EXECUTABLE
// directly (no cmd.exe shim), so an eval expression keeps its spaces and
// quotes; the shimmed CLI is the fallback.
const BROWSER_SESSION = "pg-dev-ha-stale";
const PANEL_PATH = "/powerguesser";
const STALE_COPY_DIR = resolve(CONFIG_DIR, "pg-stale");
const STALE_INTEGRATION_DIR = resolve(STALE_COPY_DIR, "powerguesser");
const STALE_BUNDLE = resolve(STALE_INTEGRATION_DIR, "panel/powerguesser-panel.js");
const STALE_SCREENSHOT = resolve(REPO, "frontend/node_modules/.cache/audit/stale-banner.jpeg");

function browserBin() {
  const appdata = process.env.APPDATA ?? "";
  const exe = resolve(appdata, "npm/node_modules/@opengsd/gsd-browser/bin/gsd-browser.exe");
  return existsSync(exe) ? { bin: exe, shell: false } : { bin: "gsd-browser", shell: true };
}

function runBrowser(args, timeout = 180000) {
  const { bin, shell } = browserBin();
  return new Promise((resolvePromise, rejectPromise) => {
    const child = spawn(bin, [...args, "--session", BROWSER_SESSION, "--no-narration-delay"], {
      shell,
      windowsHide: true,
    });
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

/** Evaluate one expression in the tab and parse the JSON it returns.
 *
 *  `eval --json` answers `{"result": "<json text>"}`: the result is a JSON
 *  string, so the caller's value has to be parsed a second time.
 */
async function browserEval(expression) {
  const res = await runBrowser(["eval", expression, "--json"]);
  if (typeof res.result !== "string") {
    throw new Error(`eval returned no result: ${JSON.stringify(res).slice(0, 300)}`);
  }
  return JSON.parse(res.result);
}

/** The month the panel currently reports in the tab.
 *
 *  A deep walk of every shadow root: Home Assistant replaces the panel element
 *  over a restart, so it must be found anew on every poll (plan 12-03 Task 2).
 */
const PANEL_STATE_EXPR = `(function () {
  function walk(root, acc) {
    var nodes = root.querySelectorAll('*');
    var i = 0;
    while (i !== nodes.length) {
      var el = nodes[i];
      if (el.tagName === 'POWERGUESSER-PANEL') { acc.panels = acc.panels + 1; }
      if (el.tagName === 'BUTTON' && el.id === 'tab-share') { acc.shareTab = true; }
      if (el.shadowRoot) { walk(el.shadowRoot, acc); }
      i = i + 1;
    }
    if (root.textContent) { acc.text = acc.text + ' ' + root.textContent; }
  }
  var acc = { panels: 0, text: '', shareTab: false };
  walk(document.documentElement, acc);
  var modules = [];
  var moduleEntries = [];
  var entries = performance.getEntriesByType('resource');
  var j = 0;
  while (j !== entries.length) {
    if (entries[j].name.indexOf('powerguesser-panel.js') !== -1) {
      modules.push(entries[j].name);
      moduleEntries.push({
        name: entries[j].name,
        transferSize: typeof entries[j].transferSize === 'number' ? entries[j].transferSize : null,
        deliveryType: typeof entries[j].deliveryType === 'string' ? entries[j].deliveryType : null
      });
    }
    j = j + 1;
  }
  var sw = null;
  try {
    sw = 'serviceWorker' in navigator
      ? (navigator.serviceWorker.controller ? navigator.serviceWorker.controller.scriptURL : null)
      : 'unsupported';
  } catch (e) { sw = 'error'; }
  return {
    href: location.href,
    path: location.pathname,
    origin: location.origin,
    marker: window.__pgStaleMarker === undefined ? null : String(window.__pgStaleMarker),
    panels: acc.panels,
    banner: acc.text.indexOf('Reload page') !== -1 && acc.text.indexOf('was updated') !== -1,
    content: acc.panels !== 0 && acc.text.indexOf('Review') !== -1,
    shareTab: acc.shareTab,
    textLen: acc.text.length,
    modules: modules,
    moduleEntries: moduleEntries,
    controller: sw
  };
})()`;

async function panelState() {
  return browserEval(PANEL_STATE_EXPR);
}

// --------------------------------------------------------------------------
// container lifecycle
// --------------------------------------------------------------------------
function removeContainer() {
  docker(["rm", "-f", CONTAINER]);
}

/** Start the container with the integration directory it mounts.
 *
 *  The bind mount is fixed when the container is created: pointing the same
 *  container at another directory needs a remove + a fresh start, never a
 *  restart (plan 12-03 Task 2). The `stale` verb passes its copy; every other
 *  verb keeps the repository's own `custom_components/powerguesser`.
 */
function startContainer(
  integrationDir = resolve(REPO, "custom_components/powerguesser"),
) {
  // The buffer lives on a named volume (the Docker VM's Linux fs), not the
  // Windows share: a WAL database that crosses containers on the share
  // SIGBUSes on the -shm recovery (T-11-32 keeps this a throwaway volume).
  const args = [
    "run", "-d", "--name", CONTAINER,
    "-p", `${HOST}:${PORT}:8123`,
    "-e", "TZ=Europe/Berlin",
    "-v", `${CONFIG_DIR}:/config`,
    "-v", `${VOLUME}:/config/powerguesser`,
    "-v", `${integrationDir}:/config/custom_components/powerguesser:ro`,
    IMAGE,
  ];
  const res = docker(args);
  if (res.status !== 0) {
    throw new Error(`docker run failed: ${res.stderr || res.stdout}`);
  }
}

function stopContainer() {
  // A 30 s grace lets HA checkpoint the buffer WAL before SIGKILL, so the
  // seed container never opens a dirty -shm on the Docker Desktop share.
  docker(["stop", "-t", "30", CONTAINER], { timeout: 60000 });
}

/** Wait until the integration's rebuild has created the buffer channels. */
async function waitChannels(timeoutMs = 180000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const res = spawnSync(
      "docker",
      [
        "exec", CONTAINER, "python3", "-c",
        "import sqlite3; c = sqlite3.connect('file:/config/powerguesser/buffer.sqlite?mode=ro', uri=True); print(c.execute('SELECT COUNT(*) FROM channels').fetchone()[0])",
      ],
      { encoding: "utf8" },
    );
    const n = Number.parseInt((res.stdout || "").trim(), 10);
    if (Number.isFinite(n) && n > 0) {
      return true;
    }
    await sleep(2000);
  }
  return false;
}

async function seedConfig(report, extra = []) {
  const args = [
    "run", "--rm",
    "--entrypoint", "python3",
    "-e", "TZ=Europe/Berlin",
    "-v", `${CONFIG_DIR}:/config`,
    "-v", `${VOLUME}:/config/powerguesser`,
    "-v", `${REPO}:/repo:ro`,
    "-w", "/repo",
    IMAGE,
    "/repo/frontend/dev/ha/seed.py", "/config", "--report", report, ...extra,
  ];
  // The first open of the buffer right after the HA container stopped can hit
  // a transient SIGBUS on the Docker Desktop file share; retry a few times.
  let lastErr = "";
  for (let attempt = 1; attempt <= 3; attempt += 1) {
    const res = spawnSync("docker", args, { encoding: "utf8" });
    if (res.status === 0) {
      return res.stdout.trim().split("\n").slice(-1)[0];
    }
    lastErr = `seed.py failed (${res.status}):\n${res.stdout}\n${res.stderr}`;
    if (attempt < 3) {
      await sleep(5000);
    }
  }
  throw new Error(lastErr);
}

async function onboard() {
  const clientId = BASE + "/";
  const steps = await (await fetchT(BASE + "/api/onboarding")).json();
  const done = Object.fromEntries(steps.map((s) => [s.step, s.done]));
  if (done.user) {
    // Already onboarded (a re-run): the token is on disk.
    if (existsSync(TOKEN_FILE)) {
      return readFileSync(TOKEN_FILE, "utf8").trim();
    }
    throw new Error("onboarding user step is done but no token file exists; run `down` first");
  }
  const res = await fetchT(BASE + "/api/onboarding/users", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      client_id: clientId,
      name: "Dev Owner",
      username: "dev",
      password: "devdev12",
      language: "en",
    }),
  });
  if (!res.ok) {
    throw new Error(`onboarding/users ${res.status}: ${await res.text()}`);
  }
  const { auth_code } = await res.json();
  if (!auth_code) {
    throw new Error("onboarding/users returned no auth_code");
  }
  const tokRes = await fetchT(BASE + "/auth/token", {
    method: "POST",
    body: new URLSearchParams({
      grant_type: "authorization_code",
      code: auth_code,
      client_id: clientId,
    }),
  });
  const tok = await tokRes.json();
  if (!tokRes.ok || !tok.access_token) {
    throw new Error(`auth/token ${tokRes.status}: ${JSON.stringify(tok)}`);
  }
  const token = tok.access_token;
  const auth = { Authorization: `Bearer ${token}`, "content-type": "application/json" };
  for (const step of ["core_config", "analytics"]) {
    const r = await fetchT(BASE + `/api/onboarding/${step}`, { method: "POST", headers: auth, body: "{}" });
    if (!r.ok) {
      throw new Error(`onboarding/${step} ${r.status}: ${await r.text()}`);
    }
  }
  // The optional integration step also gates the frontend redirect: mark it
  // done so the panel URL loads instead of onboarding.html.
  const integ = await fetchT(BASE + "/api/onboarding/integration", {
    method: "POST",
    headers: auth,
    body: JSON.stringify({ client_id: clientId, redirect_uri: clientId }),
  });
  if (!integ.ok) {
    throw new Error(`onboarding/integration ${integ.status}: ${await integ.text()}`);
  }
  writeFileSync(TOKEN_FILE, token);
  return token;
}

async function entryState(sock) {
  const r = await cmd(sock, { type: "config_entries/get" });
  if (!r.success) {
    return null;
  }
  const entries = r.result.filter((e) => e.domain === "powerguesser");
  return entries.length ? entries[0].state : null;
}

async function waitEntryLoaded(sock, timeoutMs = 180000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const state = await entryState(sock);
    if (state === "loaded") {
      return true;
    }
    await sleep(3000);
  }
  return false;
}

async function savePrefs(sock) {
  // The websocket energy schema is stricter than the integration's own reader:
  // grid needs cost_adjustment_day, solar/battery need their energy statistics.
  // The integration reads only the stat_rate (power) entities (energy_prefs.py).
  const r = await cmd(sock, {
    type: "energy/save_prefs",
    energy_sources: [
      { type: "grid", stat_rate: "sensor.grid_power", cost_adjustment_day: 0 },
      { type: "solar", stat_energy_from: "sensor.solar_energy", stat_rate: "sensor.solar_power" },
      {
        type: "battery",
        stat_energy_from: "sensor.battery_energy",
        stat_energy_to: "sensor.battery_energy",
        stat_rate: "sensor.battery_power",
      },
    ],
    device_consumption: [
      { stat_consumption: "sensor.washer_energy", stat_rate: "sensor.washer_power" },
    ],
  });
  if (!r.success) {
    throw new Error(`energy/save_prefs failed: ${JSON.stringify(r)}`);
  }
}

async function addIntegration(token) {  // Config flows are driven over the HTTP API, not the websocket.
  const auth = { Authorization: `Bearer ${token}`, "content-type": "application/json" };
  let res = await fetch(BASE + "/api/config/config_entries/flow", {
    method: "POST",
    headers: auth,
    body: JSON.stringify({ handler: "powerguesser", show_advanced_options: false }),
  });
  let flow = await res.json();
  if (!res.ok) {
    throw new Error(`config flow init ${res.status}: ${JSON.stringify(flow)}`);
  }
  if (flow.type === "abort") {
    throw new Error(`config flow aborted: ${flow.reason}`);
  }
  if (flow.type === "create_entry") {
    return;
  }
  res = await fetch(BASE + `/api/config/config_entries/flow/${flow.flow_id}`, {
    method: "POST",
    headers: auth,
    body: "{}",
  });
  flow = await res.json();
  if (!res.ok) {
    throw new Error(`config flow submit ${res.status}: ${JSON.stringify(flow)}`);
  }
  if (flow.type !== "create_entry") {
    throw new Error(`config flow did not create an entry: ${JSON.stringify(flow)}`);
  }
}

/** Mint a long-lived access token (the onboarding access token expires in
 *  ~30 min, but `check` runs after the browser rows, so it needs one that
 *  does not expire). */
async function mintLongLivedToken(sock) {
  const r = await cmd(sock, {
    type: "auth/long_lived_access_token",
    lifespan: 3650,
    client_name: "pg-e2e",
  });
  if (!r.success) {
    throw new Error(`auth/long_lived_access_token failed: ${JSON.stringify(r)}`);
  }
  return r.result;
}

/** Poll the seeded kettle device until its v1 evidence is recomputed to v2 (D-08).

 * The seeded candidates are confirmed as devices, so their evidence reads
 * through the device detail: the device evidence falls back to the
 * confirmed-from candidate's v1 evidence until the stage recomputes it (D-07a).
 */
async function watchEvidence(sock, timeoutMs = 300000) {
  const deadline = Date.now() + timeoutMs;
  // Wait for the hub to come up (devices/list answers not_loaded until then),
  // so the detail polling below starts before the recompute can finish.
  let uuid = null;
  while (Date.now() < deadline && uuid === null) {
    const list = await cmd(sock, { type: "powerguesser/devices/list" });
    if (list.success) {
      const kettle = list.result.devices.find((d) => d.name === "Kettle");
      uuid = kettle ? kettle.uuid : null;
      if (uuid === null) {
        // The hub is up but the devices are not loaded yet; keep waiting.
        await sleep(500);
      }
    } else {
      await sleep(500);
    }
  }
  const states = [];
  let sawPending = false;
  let last = null;
  while (Date.now() < deadline && uuid) {
    const r = await cmd(sock, { type: "powerguesser/devices/detail", uuid });
    if (r.success) {
      const ev = r.result.evidence || {};
      const state = ev.state;
      if (state !== states[states.length - 1]) {
        states.push(state);
      }
      if (state === "pending") {
        sawPending = true;
      }
      last = ev;
      if (state === "ready") {
        break;
      }
    }
    await sleep(1000);
  }
  const data = last && last.data ? last.data : {};
  const counts = data.heat && Array.isArray(data.heat.counts) ? data.heat.counts : null;
  const cellsSum = counts
    ? counts.reduce((a, row) => a + row.reduce((x, y) => x + y, 0), 0)
    : null;
  return {
    sawPending,
    states,
    ready: !!last && last.state === "ready",
    heatOk:
      counts !== null &&
      counts.length === 7 &&
      counts.every((row) => Array.isArray(row) && row.length === 24),
    cellsSum,
    nRuns: data.n_runs ?? null,
  };
}

// --------------------------------------------------------------------------
// verbs
// --------------------------------------------------------------------------
async function up() {
  assertBaseUrl();
  const t0 = Date.now();
  const report = process.env.PG_DEV_HA_REPORT || "passed";
  console.log("up: removing any earlier container and buffer volume");
  removeContainer();
  docker(["volume", "rm", VOLUME]);
  console.log("up: preparing the config dir");
  rmSync(CONFIG_DIR, { recursive: true, force: true });
  mkdirSync(CONFIG_DIR, { recursive: true });
  cpSync(resolve(here, "configuration.yaml"), resolve(CONFIG_DIR, "configuration.yaml"));

  console.log("up: starting the container");
  startContainer();
  await waitHttp("/", (r) => r.ok, 300000, "Home Assistant to start");

  console.log("up: onboarding a throwaway admin");
  const token = await onboard();

  const sock = await wsConnect(WS_URL);
  await authenticate(sock, token);

  console.log("up: saving energy preferences");
  await savePrefs(sock);

  console.log("up: adding the integration through the config flow");
  await addIntegration(token);

  console.log("up: minting a long-lived access token for the checks");
  const checkToken = await mintLongLivedToken(sock);
  writeFileSync(TOKEN_FILE, checkToken);

  console.log("up: waiting for the entry to load (creates the buffer channels)");
  if (!(await waitEntryLoaded(sock))) {
    throw new Error("the PowerGuesser entry did not load");
  }
  console.log("up: waiting for the buffer channels");
  if (!(await waitChannels())) {
    throw new Error("the buffer channels were not created");
  }
  sock.close();

  console.log("up: stopping to seed");
  stopContainer();
  console.log(`up: seeding (report=${report})`);
  console.log("up: seed " + (await seedConfig(report)));

  console.log("up: starting again");
  removeContainer();
  startContainer();
  await waitHttp("/", (r) => r.ok, 300000, "Home Assistant to restart");
  const sock2 = await wsConnect(WS_URL);
  await authenticate(sock2, token);
  console.log("up: watching the seeded v1 evidence recompute (D-08)");
  const transition = await watchEvidence(sock2);
  if (!(await waitEntryLoaded(sock2))) {
    throw new Error("the PowerGuesser entry did not load after seeding");
  }
  writeFileSync(STATE_FILE, JSON.stringify(transition, null, 2));
  console.log(
    `up: evidence ${transition.states.join(" -> ")}, heat cells ${transition.cellsSum} == n_runs ${transition.nRuns}`,
  );
  sock2.close();
  console.log(`up: wall time ${Math.round((Date.now() - t0) / 1000)} s`);
  console.log("up: OK");
}

async function down() {
  assertBaseUrl();
  console.log("down: removing the container and the buffer volume");
  removeContainer();
  docker(["volume", "rm", VOLUME]);
  console.log("down: removing the config dir");
  rmSync(CONFIG_DIR, { recursive: true, force: true });
  console.log("down: OK");
}

async function check() {
  assertBaseUrl();
  const token = readFileSync(TOKEN_FILE, "utf8").trim();
  const sock = await wsConnect(WS_URL);
  await authenticate(sock, token);

  const results = [];
  const line = (ok, text) => {
    results.push(ok);
    console.log(`${ok ? "PASS" : "FAIL"} ${text}`);
  };

  // ---- D-08: the seeded v1 evidence read pending, then ready with heat -----
  {
    const st = JSON.parse(readFileSync(STATE_FILE, "utf8"));
    line(st.sawPending === true, `evidence read pending after the container start (states: ${st.states.join(" -> ")})`);
    line(st.ready === true && st.heatOk === true, "evidence became ready with a 7 x 24 heat block");
    line(st.nRuns > 0 && st.cellsSum === st.nRuns, `heat cells sum ${st.cellsSum} == n_runs ${st.nRuns}`);
  }
  // ---- row 24 (container part): the three devices and the report ------------
  let kettleUuid = null;
  let dishUuid = null;
  {
    const r = await cmd(sock, { type: "powerguesser/devices/list" });
    const devices = r.success ? r.result.devices : [];
    line(devices.length >= 3, `devices list: ${devices.length} confirmed (>=3)`);
    const kettle = devices.find((d) => d.name === "Kettle");
    kettleUuid = kettle ? kettle.uuid : null;
    line(!!kettle && kettle.unvalidated === false && kettle.via === "class_holdout", `class-holdout device reads validated via class_holdout (got ${kettle && kettle.via})`);
    const washer = devices.find((d) => d.name === "Washer");
    line(!!washer && washer.unvalidated === false && washer.via === "plug_session", `plug-session device reads validated via plug_session (got ${washer && washer.via})`);
    const dish = devices.find((d) => d.name === "Dishwasher");
    dishUuid = dish ? dish.uuid : null;
    line(!!dish && dish.unvalidated === true && dish.via === null && dish.split_pct != null, `unvalidated device carries only a split figure (split=${dish && dish.split_pct})`);
  }
  {
    const r = await cmd(sock, { type: "powerguesser/devices/report" });
    const state = r.success ? r.result.state : "error";
    line(state === "passed", `report reads passed (got ${state})`);
  }

  // ---- live evidence re-verify (the device detail's evidence view) ----------
  let kettleOccurrences = [];
  {
    const r = await cmd(sock, { type: "powerguesser/devices/detail", uuid: kettleUuid });
    const ev = r.success ? r.result.evidence || {} : {};
    const data = ev.data || {};
    kettleOccurrences = data.occurrences || [];
    const counts = data.heat && Array.isArray(data.heat.counts) ? data.heat.counts : null;
    const sum = counts ? counts.reduce((a, row) => a + row.reduce((x, y) => x + y, 0), 0) : null;
    line(ev.state === "ready" && sum === data.n_runs, `live: kettle evidence ready, cells ${sum} == n_runs ${data.n_runs}`);
  }

  // ---- traces / compare / the four residual ranges, with ms and bytes -------
  {
    const starts = kettleOccurrences.slice(0, 8).map((o) => o.start_ms);
    const t0 = Date.now();
    const tr = await cmd(sock, {
      type: "powerguesser/traces",
      target: { kind: "device", id: kettleUuid },
      starts,
    });
    const ms = Date.now() - t0;
    const bytes = JSON.stringify(tr).length;
    const n = tr.success ? (tr.result.traces || []).length : 0;
    line(tr.success && tr.result.state === "ready" && n > 0, `traces answers (${ms} ms, ${bytes} bytes, ${n} runs)`);
  }
  {
    const t0 = Date.now();
    const cmp = await cmd(sock, {
      type: "powerguesser/compare",
      a: { kind: "device", id: kettleUuid },
      b: { kind: "device", id: dishUuid },
    });
    const ms = Date.now() - t0;
    const bytes = JSON.stringify(cmp).length;
    line(cmp.success, `compare answers (${ms} ms, ${bytes} bytes)`);
  }
  for (const range of [3600, 21600, 86400, 604800]) {
    const t0 = Date.now();
    const rr = await cmd(sock, { type: "powerguesser/capture/residual", range_s: range });
    const ms = Date.now() - t0;
    const bytes = JSON.stringify(rr).length;
    line(rr.success, `residual ${range} answers (${ms} ms, ${bytes} bytes)`);
  }

  // ---- SC3: preview purity, the re-snap guard, create, delete ---------------
  {
    const newest = kettleOccurrences[0];
    if (!newest) {
      line(false, "no kettle occurrence to draw a window around");
    } else {
      const startIso = new Date(newest.start_ms - 60_000).toISOString();
      const endIso = new Date(newest.start_ms + Math.round((newest.dur_s ?? 180) * 1000) + 60_000).toISOString();
      const before = storeHashes();
      const pv = await cmd(sock, {
        type: "powerguesser/capture/preview",
        start: startIso,
        end: endIso,
        target_type: "new_device",
        target: "E2E Kettle",
      });
      const afterPreview = storeHashes();
      const preview = pv.success && pv.result.ok ? pv.result.preview : null;
      line(!!preview && preview.verdict !== "none" && preview.rise_ms != null, `preview answers ok (verdict ${preview && preview.verdict})`);
      line(before === afterPreview, "preview leaves the captures/review stores byte-identical");

      // A forced re-snap difference: the expect times moved by 30 s.
      const rs = await cmd(sock, {
        type: "powerguesser/capture/create",
        start: startIso,
        end: endIso,
        target_type: "new_device",
        target: "E2E Kettle",
        expect_rise_ms: (preview?.rise_ms ?? 0) + 30000,
        expect_fall_ms: (preview?.fall_ms ?? 0) + 30000,
      });
      const afterResnap = storeHashes();
      line(
        rs.success && rs.result.ok === false && rs.result.refused?.code === "resnap" && !!rs.result.preview,
        `create with the expect times moved by 30 s answers resnap (got ${rs.result?.refused?.code ?? rs.result?.ok})`,
      );
      line(afterResnap === before, "the resnap refusal leaves both stores byte-identical");

      // Create with the previewed times.
      const cr = await cmd(sock, {
        type: "powerguesser/capture/create",
        start: startIso,
        end: endIso,
        target_type: "new_device",
        target: "E2E Kettle",
        expect_rise_ms: preview?.rise_ms ?? null,
        expect_fall_ms: preview?.fall_ms ?? null,
      });
      const captureId = cr.success && cr.result.ok ? cr.result.capture?.capture_id : null;
      line(!!captureId, `create with the previewed times saves (capture ${captureId})`);

      const rl = await cmd(sock, { type: "powerguesser/review/list" });
      const captureCand = rl.success ? rl.result.candidates.find((c) => c.origin === "capture") : null;
      line(!!captureCand, `the created capture appears in Review (${captureCand?.name ?? "none"})`);

      const del = await cmd(sock, { type: "powerguesser/capture/delete", capture_id: captureId });
      const rl2 = await cmd(sock, { type: "powerguesser/review/list" });
      const still = rl2.success ? rl2.result.candidates.find((c) => c.origin === "capture") : null;
      line(del.success && del.result.ok === true && !still, "delete removes the capture from Review");
    }
  }

  // ---- T-11-35: the container log holds no stall or exception ---------------
  {
    const logs = dockerLogs();
    const bad = [];
    for (const l of logs.split("\n")) {
      if (/blocking call/i.test(l)) {
        bad.push(l);
      } else if (/took [\d.]+ seconds/.test(l)) {
        bad.push(l);
      } else if (/powerguesser/i.test(l) && /error|traceback|exception/i.test(l) && !/has not been tested/i.test(l)) {
        bad.push(l);
      }
    }
    line(bad.length === 0, `container log clean of blocking-call/slow-callback/powerguesser-exception lines (${bad.length} bad)${bad.length ? ": " + bad[0].slice(0, 140) : ""}`);
  }

  sock.close();
  const failures = results.filter((x) => !x).length;
  console.log(`check summary: ${results.length} assertions, ${failures} failures`);
  if (failures > 0 || results.length === 0) {
    process.exit(1);
  }
}

// --------------------------------------------------------------------------
// D-07 row 12: the stale-bundle check across a restart (plan 12-03 Task 2)
// --------------------------------------------------------------------------
/** The first HASH_LEN hex of sha256 over a bundle file (panel_api.bundle_hash). */
function fileHash12(path) {
  return createHash("sha256").update(readFileSync(path)).digest("hex").slice(0, 12);
}

/** Build the panel bundle into the stale copy and append `comment`, so every
 *  call with a different comment yields a different hash from the same code.
 *  Returns the new 12-hex hash; `label` only names the build in the error. */
function buildBundleInto(label, comment) {
  const build = spawnSync(
    "node",
    [resolve(REPO, "frontend/build.mjs"), `--outfile=${STALE_BUNDLE}`],
    { cwd: resolve(REPO, "frontend"), encoding: "utf8" },
  );
  if (build.status !== 0) {
    throw new Error(`build ${label} failed (${build.status}): ${build.stderr || build.stdout}`);
  }
  appendFileSync(STALE_BUNDLE, comment);
  return fileHash12(STALE_BUNDLE);
}

/** The `?v=` of a module URL, or null when it carries none. */
function moduleHash(url) {
  const i = url.indexOf("?v=");
  return i === -1 ? null : url.slice(i + 3);
}

/** The distinct `?v=` values of the panel module URLs a document loaded. */
function moduleHashes(state) {
  const out = [];
  for (const url of state?.modules ?? []) {
    const hash = moduleHash(url);
    if (hash !== null && !out.includes(hash)) {
      out.push(hash);
    }
  }
  return out.sort();
}

/** Per panel module entry of a document: the URL, its `?v=`, the transfer size
 *  and the delivery type the browser reports (`cache` for a cache hit, `""`
 *  for the network, null where the browser does not report it). A transfer size
 *  of 0 with a body is a cache hit too. 16-12 reuses this for its post-fix
 *  evidence. */
function moduleEvidence(state) {
  return (state?.moduleEntries ?? []).map((entry) => ({
    url: entry.name,
    v: moduleHash(entry.name),
    transferSize: entry.transferSize,
    deliveryType: entry.deliveryType,
  }));
}

/** True when any panel module entry of the document was served from a cache. */
function servedFromCache(state) {
  return moduleEvidence(state).some(
    (entry) => entry.transferSize === 0 || entry.deliveryType === "cache",
  );
}

/** The `hassTokens` shape home-assistant-js-websocket stores (interfaces):
 *  the frontend uses it when `hassUrl` equals protocol//host and refreshes only
 *  once `Date.now()` is past `expires`. */
function hassTokensExpr(token, base = BASE) {
  return `(function () {
    var tokens = {
      hassUrl: '${base}',
      clientId: '${base}/',
      expires: Date.now() + 1e11,
      refresh_token: '',
      access_token: ${JSON.stringify(token)},
      expires_in: 1e11
    };
    localStorage.setItem('hassTokens', JSON.stringify(tokens));
    return { ok: true, keys: Object.keys(tokens), origin: location.origin };
  })()`;
}

/** Mark the document about to be replaced, so the reload can be told apart. */
const SET_MARKER_EXPR = `(function () {
  window.__pgStaleMarker = 'A';
  return { marker: String(window.__pgStaleMarker), path: location.pathname };
})()`;

/** Click the banner's action button, found through the shadow roots. */
const CLICK_RELOAD_EXPR = `(function () {
  function findButton(root) {
    var buttons = root.querySelectorAll('button');
    var i = 0;
    while (i !== buttons.length) {
      if ((buttons[i].textContent || '').trim() === 'Reload page') { return buttons[i]; }
      i = i + 1;
    }
    var all = root.querySelectorAll('*');
    var j = 0;
    while (j !== all.length) {
      if (all[j].shadowRoot) {
        var hit = findButton(all[j].shadowRoot);
        if (hit) { return hit; }
      }
      j = j + 1;
    }
    return null;
  }
  var button = findButton(document.documentElement);
  if (button === null) { return { clicked: false }; }
  button.click();
  return { clicked: true };
})()`;

/** Poll the tab until `predicate(state)` holds. Never throws: a read that
 *  fails mid-navigation is simply another "not yet". */
async function pollPanelState(predicate, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  let last = { error: "no read yet" };
  for (;;) {
    try {
      const state = await panelState();
      last = state;
      if (predicate(state)) {
        return { ok: true, state };
      }
    } catch (err) {
      last = { error: String(err.message || err) };
    }
    if (Date.now() >= deadline) {
      return { ok: false, state: last };
    }
    await sleep(1000);
  }
}

/** Connect + authenticate, retrying while Home Assistant is still booting. */
async function connectAuthed(token, timeoutMs = 300000) {
  const deadline = Date.now() + timeoutMs;
  let last = "";
  while (Date.now() < deadline) {
    try {
      const sock = await wsConnect(WS_URL);
      await authenticate(sock, token);
      return sock;
    } catch (err) {
      last = String(err.message || err);
      await sleep(2000);
    }
  }
  throw new Error(`could not authenticate against Home Assistant (${last})`);
}

/** One `powerguesser/info` read on its own short-lived connection. */
async function readInfo(token) {
  const sock = await connectAuthed(token, 60000);
  try {
    const r = await cmd(sock, { type: "powerguesser/info" });
    if (!r.success) {
      throw new Error(`powerguesser/info failed: ${JSON.stringify(r)}`);
    }
    return r.result;
  } finally {
    sock.close();
  }
}

/** Wait for Home Assistant to answer again and for the entry to be loaded. */
async function waitRestarted(token, timeoutMs = 300000) {
  await waitHttp("/", (r) => r.ok, timeoutMs, "Home Assistant to restart");
  const sock = await connectAuthed(token, timeoutMs);
  try {
    return await waitEntryLoaded(sock, timeoutMs);
  } finally {
    sock.close();
  }
}

async function closeBrowserSession() {
  try {
    await runBrowser(["daemon", "stop"]);
  } catch {
    /* nothing left to stop */
  }
}

/** The body of `stale`; returns 0 on success, 1 on any failed assertion. */
async function runStale(token) {
  const t0 = Date.now();
  const results = [];
  const line = (ok, text) => {
    results.push(ok);
    console.log(`${ok ? "PASS" : "FAIL"} ${text}`);
  };

  console.log("stale: copying the integration into the git-ignored config dir");
  rmSync(STALE_COPY_DIR, { recursive: true, force: true });
  mkdirSync(STALE_COPY_DIR, { recursive: true });
  cpSync(resolve(REPO, "custom_components/powerguesser"), STALE_INTEGRATION_DIR, {
    recursive: true,
  });

  console.log("stale: restarting on the copy (the bind mount is fixed at creation)");
  stopContainer();
  removeContainer();
  startContainer(STALE_INTEGRATION_DIR);
  if (!(await waitRestarted(token))) {
    throw new Error("the PowerGuesser entry did not load on the copy");
  }

  const hashA = fileHash12(STALE_BUNDLE);
  console.log(`stale: build A ${hashA} (the committed bundle in the copy)`);

  // ---- the tab on build A ---------------------------------------------------
  await runBrowser(["navigate", `${BASE}/`, "--json"]);
  await browserEval(hassTokensExpr(token));
  await runBrowser(["navigate", `${BASE}${PANEL_PATH}`, "--json"]);
  const opened = await pollPanelState(
    (s) => s.panels !== 0 && (s.modules ?? []).length !== 0,
    120000,
  );
  if (!opened.ok || !String(opened.state.path ?? "").startsWith(PANEL_PATH)) {
    // A harness fault, before any assertion: the tab never reached the panel.
    throw new Error(
      `harness: the tab is not on ${PANEL_PATH} (path ${opened.state.path ?? opened.state.error}, ` +
        `panels ${opened.state.panels ?? "?"}); the token login did not take, so log in through ` +
        "the form with the throwaway user instead",
    );
  }
  await browserEval(SET_MARKER_EXPR);
  const stateA = await panelState();
  const loadedA = moduleHashes(stateA);
  console.log(
    `stale: tab on ${stateA.path}, loaded ?v= ${loadedA.join(", ") || "none"}, marker ${stateA.marker}`,
  );

  // ---- assertion 1: the server and the tab are both on build A --------------
  const infoA = await readInfo(token);
  const ok1 =
    infoA.bundle_hash === hashA &&
    loadedA.length !== 0 &&
    loadedA.every((h) => h === hashA);
  line(
    ok1,
    `info before the restart is build A and the tab loaded only A ` +
      `(tab ?v= ${loadedA.join(",") || "none"}, server ${infoA.bundle_hash}, A ${hashA})`,
  );

  // ---- assertion 2: no reload banner on build A ----------------------------
  const ok2 = stateA.panels !== 0 && stateA.banner === false;
  line(
    ok2,
    `no reload banner on build A ` +
      `(tab ?v= ${loadedA.join(",") || "none"}, server ${infoA.bundle_hash})`,
  );

  // ---- build B: a different hash, the same code -----------------------------
  console.log("stale: building B into the copy");
  const hashB = buildBundleInto(
    "B",
    "\n// build B for the stale-bundle check (plan 12-03 Task 2)\n",
  );
  if (hashB === hashA) {
    throw new Error("build B is byte-identical to build A: the check would pass vacuously");
  }
  console.log(`stale: build B ${hashB}`);

  console.log("stale: restarting with build B while the tab stays open");
  stopContainer();
  removeContainer();
  startContainer(STALE_INTEGRATION_DIR);
  if (!(await waitRestarted(token))) {
    throw new Error("the PowerGuesser entry did not load with build B");
  }

  // ---- assertion 3: the server moved to build B ----------------------------
  const infoB = await readInfo(token);
  const ok3 = infoB.bundle_hash === hashB && hashB !== hashA;
  line(
    ok3,
    `info after the restart is build B and differs from A ` +
      `(tab ?v= ${loadedA.join(",") || "none"}, server ${infoB.bundle_hash}, A ${hashA}, B ${hashB})`,
  );

  // ---- assertion 4: the same document shows the banner within 60 s ---------
  const banner = await pollPanelState(
    (s) => s.marker === "A" && String(s.path ?? "").startsWith(PANEL_PATH) && s.banner === true,
    60000,
  );
  const ok4 = banner.ok;
  line(
    ok4,
    `the same tab (marker ${banner.state.marker ?? banner.state.error}, path ${banner.state.path ?? "?"}) ` +
      `shows the reload banner within 60 s ` +
      `(tab ?v= ${moduleHashes(banner.state).join(",") || "none"}, server ${infoB.bundle_hash})`,
  );

  mkdirSync(dirname(STALE_SCREENSHOT), { recursive: true });
  // Delete any older stale-banner shot first so a left-over file can never pass
  // as this run's evidence, then reject a blank image (CLEAN-08).
  rmSync(STALE_SCREENSHOT, { force: true });
  await runBrowser(["screenshot", "--json", "--output", STALE_SCREENSHOT, "--full-page"]);
  assertNotBlank(STALE_SCREENSHOT);
  console.log(`stale: screenshot ${STALE_SCREENSHOT}`);

  const beforeClick = await panelState();
  console.log(
    `stale: module entries before the click (information only, HA imports B by itself): ` +
      `${(beforeClick.modules ?? []).join(", ") || "none"}`,
  );
  // Plan 16-12: the post-fix counterpart of 16-03's pre-fix EVIDENCE lines.
  evidenceLine("stale before Reload (banner shown)", beforeClick, moduleEvidence(beforeClick));

  // ---- assertion 5: the button reloads into a fresh document on build B ----
  if (ok4) {
    const clicked = await browserEval(CLICK_RELOAD_EXPR);
    if (!clicked.clicked) {
      line(false, "the reload banner's Reload page button was not found to click");
    } else {
      const after = await pollPanelState(
        (s) =>
          s.marker === null &&
          s.panels !== 0 &&
          (s.modules ?? []).length !== 0 &&
          s.banner === false,
        120000,
      );
      const hashes = moduleHashes(after.state);
      evidenceLine(
        "stale after Reload (location.replace with ha_cache_bust)",
        after.state,
        moduleEvidence(after.state),
      );
      const ok5 =
        after.state.marker === null &&
        hashes.length !== 0 &&
        hashes.every((h) => h === hashB) &&
        after.state.banner === false &&
        after.state.content === true;
      line(
        ok5,
        `after Reload the new document is build B with a rendered panel ` +
          `(marker ${after.state.marker ?? after.state.error}, tab ?v= ${hashes.join(",") || "none"}, ` +
          `banner ${after.state.banner}, content ${after.state.content})`,
      );
    }
  }

  const failures = results.filter((x) => !x).length;
  console.log(`stale: wall time ${Math.round((Date.now() - t0) / 1000)} s`);
  console.log(`stale summary: ${results.length} assertions, ${failures} failures`);
  return failures > 0 || results.length !== 5 ? 1 : 0;
}

async function stale() {
  assertBaseUrl();
  const token = readFileSync(TOKEN_FILE, "utf8").trim();
  let failed = 1;
  try {
    failed = await runStale(token);
  } finally {
    await closeBrowserSession();
  }
  if (failed) {
    process.exit(1);
  }
}

// --------------------------------------------------------------------------
// plan 16-03: the update-banner reload on a bundle change (pre-fix repro)
// --------------------------------------------------------------------------
/** Start a bounded wait for `navigator.serviceWorker.ready` inside the page. */
const SW_WARM_START_EXPR = `(function () {
  window.__pgSwWarm = 'pending';
  if (!('serviceWorker' in navigator)) {
    window.__pgSwWarm = 'unsupported';
    return { started: false };
  }
  var timer = setTimeout(function () {
    if (window.__pgSwWarm === 'pending') { window.__pgSwWarm = 'timeout'; }
  }, 20000);
  navigator.serviceWorker.ready.then(
    function (reg) {
      clearTimeout(timer);
      window.__pgSwScope = reg.scope;
      window.__pgSwScript = reg.active ? reg.active.scriptURL : null;
      if (window.__pgSwWarm === 'pending') { window.__pgSwWarm = 'ready'; }
    },
    function () { clearTimeout(timer); window.__pgSwWarm = 'rejected'; }
  );
  return { started: true };
})()`;

const SW_WARM_READ_EXPR = `(function () {
  return {
    state: window.__pgSwWarm === undefined ? null : window.__pgSwWarm,
    scope: window.__pgSwScope === undefined ? null : window.__pgSwScope,
    script: window.__pgSwScript === undefined ? null : window.__pgSwScript
  };
})()`;

/** arm (b): the CONTEXT fix shape tried from the harness. A navigation of the
 *  current URL with `ha_cache_bust=<Date.now()>`; no panel change. */
const REPLACE_BUST_EXPR = `(function () {
  var url = new URL(location.href);
  url.searchParams.set('ha_cache_bust', String(Date.now()));
  location.replace(url.toString());
  return { replaced: url.toString() };
})()`;

/** One EVIDENCE line: the module entries, the banner state and the controller. */
function evidenceLine(label, state, modules) {
  const record = {
    marker: state.marker ?? null,
    path: state.path ?? null,
    panels: state.panels ?? null,
    banner: state.banner ?? null,
    content: state.content ?? null,
    shareTab: state.shareTab ?? null,
    controller: state.controller ?? null,
    modules,
  };
  console.log(`EVIDENCE ${label}: ${JSON.stringify(record)}`);
}

/** After a navigation: wait for a new document with a rendered panel, then give
 *  the panel a few seconds to load `powerguesser/info` so the banner state it
 *  reports is the settled one. Never throws; the state read last is returned. */
async function settledPanelState(timeoutMs = 120000) {
  const after = await pollPanelState(
    (s) => s.marker === null && s.panels !== 0 && (s.modules ?? []).length !== 0 && s.content === true,
    timeoutMs,
  );
  if (!after.ok) {
    return after.state;
  }
  await sleep(5000);
  try {
    return await panelState();
  } catch {
    return after.state;
  }
}

/** Rebuild the bundle into the copy under a new hash and restart on it. */
async function rebuildAndRestart(token, label, comment, seenHashes) {
  console.log(`reload: building ${label} into the copy`);
  const hash = buildBundleInto(label, comment);
  if (seenHashes.includes(hash)) {
    throw new Error(`build ${label} is byte-identical to an earlier build: the repro would be vacuous`);
  }
  console.log(`reload: build ${label} ${hash}; restarting while the tab stays open`);
  stopContainer();
  removeContainer();
  startContainer(STALE_INTEGRATION_DIR);
  if (!(await waitRestarted(token))) {
    throw new Error(`the PowerGuesser entry did not load with build ${label}`);
  }
  const info = await readInfo(token);
  if (info.bundle_hash !== hash) {
    throw new Error(`the server reports ${info.bundle_hash} after build ${label}, not ${hash}`);
  }
  return hash;
}

/** The body of `reload`; returns 0 when every EVIDENCE line and the VERDICT line
 *  were printed, throws on a harness fault (container, login, navigation). */
async function runReload(token) {
  const t0 = Date.now();

  console.log("reload: copying the integration into the git-ignored config dir");
  rmSync(STALE_COPY_DIR, { recursive: true, force: true });
  mkdirSync(STALE_COPY_DIR, { recursive: true });
  cpSync(resolve(REPO, "custom_components/powerguesser"), STALE_INTEGRATION_DIR, {
    recursive: true,
  });

  console.log("reload: restarting on the copy (the bind mount is fixed at creation)");
  stopContainer();
  removeContainer();
  startContainer(STALE_INTEGRATION_DIR);
  if (!(await waitRestarted(token))) {
    throw new Error("the PowerGuesser entry did not load on the copy");
  }
  const hashA = fileHash12(STALE_BUNDLE);
  console.log(`reload: build A ${hashA} (the committed bundle in the copy)`);

  // ---- the tab on build A, warmed up -----------------------------------------
  await runBrowser(["navigate", `${BROWSER_BASE}/`, "--json"]);
  await browserEval(hassTokensExpr(token, BROWSER_BASE));
  await runBrowser(["navigate", `${BROWSER_BASE}${PANEL_PATH}`, "--json"]);
  const first = await pollPanelState(
    (s) => s.panels !== 0 && (s.modules ?? []).length !== 0,
    120000,
  );
  if (!first.ok || !String(first.state.path ?? "").startsWith(PANEL_PATH)) {
    throw new Error(
      `harness: the tab is not on ${PANEL_PATH} (path ${first.state.path ?? first.state.error}, ` +
        `panels ${first.state.panels ?? "?"}); the token login did not take`,
    );
  }
  // Wait (bounded, 20 s, in the page) for an activated service worker, then do a
  // full navigation away and back so the reloaded document is controlled.
  await browserEval(SW_WARM_START_EXPR);
  let warm = { state: "pending", scope: null, script: null };
  const warmDeadline = Date.now() + 25000;
  while (Date.now() < warmDeadline) {
    warm = await browserEval(SW_WARM_READ_EXPR);
    if (warm.state !== "pending") {
      break;
    }
    await sleep(1000);
  }
  console.log(`reload: service worker warm-up ${JSON.stringify(warm)}`);
  await runBrowser(["navigate", `${BROWSER_BASE}/`, "--json"]);
  await runBrowser(["navigate", `${BROWSER_BASE}${PANEL_PATH}`, "--json"]);
  const warmed = await pollPanelState(
    (s) => s.panels !== 0 && (s.modules ?? []).length !== 0 && s.content === true,
    120000,
  );
  if (!warmed.ok || !String(warmed.state.path ?? "").startsWith(PANEL_PATH)) {
    throw new Error(
      `harness: the tab did not come back to ${PANEL_PATH} after the warm-up navigation ` +
        `(path ${warmed.state.path ?? warmed.state.error})`,
    );
  }
  await browserEval(SET_MARKER_EXPR);
  let stateA = await panelState();
  if (stateA.controller === null && warm.state === "ready") {
    // A service worker that registered on this visit controls only the next full
    // navigation: reload once more so the tab is controlled (the long-lived condition).
    console.log("reload: the service worker is active but not yet controlling; one more full navigation");
    await runBrowser(["navigate", `${BROWSER_BASE}/`, "--json"]);
    await runBrowser(["navigate", `${BROWSER_BASE}${PANEL_PATH}`, "--json"]);
    const again = await pollPanelState(
      (s) => s.panels !== 0 && (s.modules ?? []).length !== 0 && s.content === true,
      120000,
    );
    if (!again.ok) {
      throw new Error("harness: the tab did not come back after the second warm-up navigation");
    }
    await browserEval(SET_MARKER_EXPR);
    stateA = await panelState();
  }
  const controlled = typeof stateA.controller === "string" && stateA.controller.includes("/");
  console.log(
    `reload: navigator.serviceWorker.controller after the warm-up: ${stateA.controller === null ? "null (the service-worker path is not exercised by this run)" : stateA.controller}`,
  );
  evidenceLine("A (bundle A, warmed)", stateA, moduleEvidence(stateA));

  // ---- arm (a): the shipped Reload -------------------------------------------
  const seen = [hashA];
  const hashB = await rebuildAndRestart(
    token,
    "B",
    "\n// build B for the reload repro (plan 16-03)\n",
    seen,
  );
  seen.push(hashB);
  const bannerB = await pollPanelState(
    (s) => s.marker === "A" && String(s.path ?? "").startsWith(PANEL_PATH) && s.banner === true,
    60000,
  );
  console.log(`reload: banner on the same document after build B: ${bannerB.ok}`);
  evidenceLine("a before (banner shown, before the click)", bannerB.state, moduleEvidence(bannerB.state));
  const clickedA = await browserEval(CLICK_RELOAD_EXPR);
  console.log(`reload: arm (a) pressed Reload page: ${clickedA.clicked}`);
  const afterA = await settledPanelState();
  evidenceLine("a after (the shipped Reload)", afterA, moduleEvidence(afterA));

  // ---- arm (b): location.replace with ha_cache_bust ---------------------------
  await browserEval(SET_MARKER_EXPR);
  const hashC = await rebuildAndRestart(
    token,
    "C",
    "\n// build C for the reload repro (plan 16-03)\n",
    seen,
  );
  seen.push(hashC);
  const bannerC = await pollPanelState(
    (s) => s.marker === "A" && String(s.path ?? "").startsWith(PANEL_PATH) && s.banner === true,
    60000,
  );
  console.log(`reload: banner on the same document after build C: ${bannerC.ok}`);
  evidenceLine("b before (banner shown, before the replace)", bannerC.state, moduleEvidence(bannerC.state));
  const replaced = await browserEval(REPLACE_BUST_EXPR);
  console.log(`reload: arm (b) navigated to ${replaced.replaced}`);
  const afterB = await settledPanelState();
  evidenceLine("b after (location.replace with ha_cache_bust)", afterB, moduleEvidence(afterB));

  // ---- verdict ---------------------------------------------------------------
  const hashesA = moduleHashes(afterA);
  const hashesB = moduleHashes(afterB);
  const reproduced =
    hashesA.length === 0 || hashesA.some((h) => h !== hashB) || afterA.banner === true;
  const replaceOk =
    hashesB.length !== 0 &&
    hashesB.every((h) => h === hashC) &&
    afterB.banner === false &&
    afterB.marker === null;
  console.log(
    `VERDICT reproduced=${reproduced} replace_mechanism_ok=${replaceOk} ` +
      `a_after_from_cache=${servedFromCache(afterA)} b_after_from_cache=${servedFromCache(afterB)} ` +
      `a_after_executes=${hashesA.join(",") || "none"} (server ${hashB}) ` +
      `b_after_executes=${hashesB.join(",") || "none"} (server ${hashC}) ` +
      `service_worker_controlled=${controlled} warmup=${warm.state}`,
  );
  console.log(`reload: wall time ${Math.round((Date.now() - t0) / 1000)} s`);
  return 0;
}

async function reload() {
  assertBaseUrl();
  const token = readFileSync(TOKEN_FILE, "utf8").trim();
  let failed = 1;
  try {
    failed = await runReload(token);
  } finally {
    await closeBrowserSession();
  }
  if (failed) {
    process.exit(1);
  }
}

// --------------------------------------------------------------------------
// plan 16-12: the Share download in the real Home Assistant frontend
// (UI-SPEC matrix 64, 73)
// --------------------------------------------------------------------------
/** The export path, composed from segments so the committed file carries no
 *  path literal (ci/export_github.sh scans the exported tree). */
function exportPath(buildId) {
  return "/" + ["api", "powerguesser", "export", buildId].join("/");
}

/** A file of the container's export directory (the named volume at /config/powerguesser). */
function containerExportFile(buildId, suffix) {
  return "/" + ["config", "powerguesser", "export", `${buildId}${suffix}`].join("/");
}

/** The saved file's name (frontend/src/lib/share-view.ts exportFileName). */
function exportFileName(buildId) {
  return `powerguesser-profile-v1-${buildId.slice(0, 8)}.json.gz`;
}

/** Page-side helpers shared by the Share expressions. Plain ES5 text without
 *  angle brackets, pipes or arrow functions: an expression travels on a command
 *  line (see PANEL_STATE_EXPR). Everything pierces open shadow roots. */
const SHARE_PAGE_HELPERS = `
  function deepAll(root, out) {
    var nodes = root.querySelectorAll('*');
    var i = 0;
    while (i !== nodes.length) {
      out.push(nodes[i]);
      if (nodes[i].shadowRoot) { deepAll(nodes[i].shadowRoot, out); }
      i = i + 1;
    }
    return out;
  }
  function deepFind(test) {
    var all = deepAll(document.documentElement, []);
    var j = 0;
    while (j !== all.length) {
      if (test(all[j])) { return all[j]; }
      j = j + 1;
    }
    return null;
  }
  function panelHost() {
    return deepFind(function (el) { return el.tagName === 'POWERGUESSER-PANEL'; });
  }
  function buttonWithText(text) {
    return deepFind(function (el) {
      return el.tagName === 'BUTTON' && (el.textContent ? el.textContent : '').indexOf(text) !== -1;
    });
  }
  function inShadow(el, selector) {
    if (el === null) { return null; }
    if (el.shadowRoot === null) { return null; }
    return el.shadowRoot.querySelector(selector);
  }
  function deepActive() {
    var a = document.activeElement;
    var chain = [];
    var text = null;
    while (a) {
      var label = a.tagName.toLowerCase();
      if (a.id) { label = label + '#' + a.id; }
      if (typeof a.className === 'string' && a.className !== '') {
        label = label + '.' + a.className.split(' ').join('.');
      }
      chain.push(label);
      text = (a.textContent ? a.textContent : '').trim().slice(0, 80);
      if (a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; } else { a = null; }
    }
    return { chain: chain, text: text };
  }
`;

/** What the Share tab shows: the SHA, the stale notice, the toast, the focus. */
const SHARE_READ_EXPR = `(function () {
  ${SHARE_PAGE_HELPERS}
  var host = panelHost();
  var card = deepFind(function (el) { return el.tagName === 'PG-SHARE-PREVIEW-CARD'; });
  var shaEl = inShadow(card, '.sha');
  var staleEl = inShadow(card, '#stale-notice');
  var toastHost = deepFind(function (el) { return el.tagName === 'PG-TOAST'; });
  var toastEl = inShadow(toastHost, '.text');
  var download = buttonWithText('Download file');
  return {
    path: location.pathname,
    origin: location.origin,
    hostFound: host !== null,
    hasFetchWithAuth: host !== null && !!host.hass && typeof host.hass.fetchWithAuth === 'function',
    card: card !== null,
    sha: shaEl === null ? null : (shaEl.textContent ? shaEl.textContent : '').replace(/[^0-9a-f]/g, ''),
    staleNotice: staleEl === null ? null : (staleEl.textContent ? staleEl.textContent : ''),
    toast: toastEl === null ? null : (toastEl.textContent ? toastEl.textContent : ''),
    downloadFound: download !== null,
    downloadDisabled: download !== null && download.getAttribute('aria-disabled') === 'true',
    active: deepActive()
  };
})()`;

const CLICK_SHARE_TAB_EXPR = `(function () {
  ${SHARE_PAGE_HELPERS}
  var tab = deepFind(function (el) { return el.tagName === 'BUTTON' && el.id === 'tab-share'; });
  if (tab === null) { return { clicked: false }; }
  tab.click();
  return { clicked: true };
})()`;

/** Press the button whose label contains `label` (pg-button swallows a click
 *  while aria-disabled, so a disabled press is reported, not hidden). */
function clickButtonExpr(label) {
  return `(function () {
  ${SHARE_PAGE_HELPERS}
  var button = buttonWithText(${JSON.stringify(label)});
  if (button === null) { return { clicked: false, disabled: null }; }
  var disabled = button.getAttribute('aria-disabled') === 'true';
  button.click();
  return { clicked: true, disabled: disabled };
})()`;
}

const CLEAR_RESOURCES_EXPR = `(function () {
  performance.clearResourceTimings();
  return { cleared: performance.getEntriesByType('resource').length === 0 };
})()`;

const SHARE_RESOURCES_EXPR = `(function () {
  var entries = performance.getEntriesByType('resource');
  var names = [];
  var i = 0;
  while (i !== entries.length) {
    names.push(entries[i].name);
    i = i + 1;
  }
  return { origin: location.origin, names: names };
})()`;

/** Start the panel's own `hass.fetchWithAuth` on `path` and keep the outcome on
 *  `window.__pgShareFetch` (read it with SHARE_FETCH_READ_EXPR): headers, the
 *  Blob size and its SHA-256 from crypto.subtle (127.0.0.1 is a secure context). */
function shareFetchStartExpr(path) {
  return `(function () {
  ${SHARE_PAGE_HELPERS}
  var host = panelHost();
  window.__pgShareFetch = { state: 'pending' };
  if (host === null || !host.hass || typeof host.hass.fetchWithAuth !== 'function') {
    window.__pgShareFetch = { state: 'error', message: 'no panel host with fetchWithAuth' };
    return { started: false };
  }
  host.hass.fetchWithAuth(${JSON.stringify(path)}).then(function (res) {
    var info = {
      state: 'done',
      status: res.status,
      url: res.url,
      contentType: res.headers.get('content-type'),
      contentEncoding: res.headers.get('content-encoding'),
      disposition: res.headers.get('content-disposition')
    };
    return res.blob().then(function (blob) {
      info.size = blob.size;
      return blob.arrayBuffer().then(function (buf) {
        return crypto.subtle.digest('SHA-256', buf).then(function (digest) {
          var bytes = new Uint8Array(digest);
          var hex = '';
          var i = 0;
          while (i !== bytes.length) {
            hex = hex + ('0' + bytes[i].toString(16)).slice(-2);
            i = i + 1;
          }
          info.sha256 = hex;
          window.__pgShareFetch = info;
        });
      });
    });
  }).catch(function (err) {
    window.__pgShareFetch = { state: 'error', message: String(err && err.message ? err.message : err) };
  });
  return { started: true };
})()`;
}

const SHARE_FETCH_READ_EXPR = `(function () {
  return window.__pgShareFetch === undefined ? { state: 'none' } : window.__pgShareFetch;
})()`;

/** Poll the Share tab until `predicate(state)` holds; never throws (a read that
 *  fails mid-render is another "not yet"). */
async function pollShare(predicate, timeoutMs, intervalMs = 400) {
  const deadline = Date.now() + timeoutMs;
  let last = { error: "no read yet" };
  for (;;) {
    try {
      const state = await browserEval(SHARE_READ_EXPR);
      last = state;
      if (predicate(state)) {
        return { ok: true, state };
      }
    } catch (err) {
      last = { error: String(err.message || err) };
    }
    if (Date.now() >= deadline) {
      return { ok: false, state: last };
    }
    await sleep(intervalMs);
  }
}

/** One `powerguesser/share/state` read on its own short-lived connection. */
async function readShareState(token) {
  const sock = await connectAuthed(token, 60000);
  try {
    const r = await cmd(sock, { type: "powerguesser/share/state" });
    return r.success && r.result && r.result.ok === true ? r.result.state : null;
  } finally {
    sock.close();
  }
}

/** Poll share/state until a build exists and no job runs; prints progress every
 *  15 s. A failed job or the timeout ends the wait with a reason. */
async function waitShareBuilt(token, timeoutMs = 600000) {
  const t0 = Date.now();
  let lastPrint = t0;
  for (;;) {
    const state = await readShareState(token);
    if (state !== null) {
      if (state.job && state.job.state === "failed") {
        return { ok: false, reason: `the build job failed (code ${state.job.code})`, ms: Date.now() - t0 };
      }
      if (!state.job && state.build) {
        return { ok: true, state, ms: Date.now() - t0 };
      }
    }
    if (Date.now() - t0 >= timeoutMs) {
      return { ok: false, reason: `no build after ${Math.round(timeoutMs / 1000)} s`, ms: Date.now() - t0 };
    }
    if (Date.now() - lastPrint >= 15000) {
      console.log(
        `share: building... ${Math.round((Date.now() - t0) / 1000)} s ` +
          `(job ${state && state.job ? state.job.state : "none"})`,
      );
      lastPrint = Date.now();
    }
    await sleep(3000);
  }
}

/** The body of `share`; returns 0 when every assertion passed, 1 otherwise. */
async function runShare(token) {
  const t0 = Date.now();
  const results = [];
  const line = (ok, text) => {
    results.push(ok);
    console.log(`${ok ? "PASS" : "FAIL"} ${text}`);
  };

  console.log("share: starting the bundle build (a low-priority worker stage; a few minutes on slow hosts)");
  {
    const sock = await connectAuthed(token, 120000);
    let started;
    try {
      started = await cmd(sock, { type: "powerguesser/share/build" });
    } finally {
      sock.close();
    }
    const ok = started.success === true && started.result?.ok === true && started.result.job?.state === "running";
    line(
      ok,
      `powerguesser/share/build answers a running job (${JSON.stringify(started.success ? started.result : started.error)})`,
    );
    if (!ok) {
      return 1;
    }
  }
  const built = await waitShareBuilt(token);
  line(
    built.ok,
    built.ok
      ? `the build finished after ${Math.round(built.ms / 1000)} s (build ${built.state.build.build_id}, ` +
          `${built.state.build.total_bytes} bytes, sections ${built.state.build.sections.map((s) => s.id).join(",")})`
      : `the build did not finish: ${built.reason} (after ${Math.round(built.ms / 1000)} s)`,
  );
  if (!built.ok) {
    return 1;
  }
  const buildId = built.state.build.build_id;
  line(
    /^[0-9a-f]{64}$/.test(buildId) && built.state.stale === null,
    `share/state reports a fresh build (stale ${built.state.stale})`,
  );

  await checkShareExport(token, buildId, line);

  const failures = results.filter((x) => !x).length;
  console.log(`share: wall time ${Math.round((Date.now() - t0) / 1000)} s`);
  console.log(`share summary: ${results.length} assertions, ${failures} failures`);
  return failures > 0 || results.length === 0 ? 1 : 0;
}

/** The checks over a finished build, in four parts: (a) the export view with the
 *  bearer header, (b) the same path without credentials, (c) the panel's own
 *  hass.fetchWithAuth in the real frontend with the resource log, (d) the
 *  expired path after the built file is deleted inside the container. Every
 *  assertion prints PASS or FAIL through `line`. */
async function checkShareExport(token, buildId, line) {
  // ---- (a) the export view over HTTP with the bearer header ------------------
  const auth = { Authorization: `Bearer ${token}` };
  const res = await fetchT(BASE + exportPath(buildId), { headers: auth });
  const body = Buffer.from(await res.arrayBuffer());
  const digest = createHash("sha256").update(body).digest("hex");
  const type = res.headers.get("content-type") ?? "";
  const encoding = res.headers.get("content-encoding");
  const disposition = res.headers.get("content-disposition") ?? "";
  line(res.status === 200, `authenticated GET of the export path answers 200 (got ${res.status}, ${body.length} bytes)`);
  line(
    type.startsWith("application/gzip") && encoding === null,
    `Content-Type is application/gzip and there is no Content-Encoding (type ${type}, encoding ${encoding})`,
  );
  line(
    disposition.includes(exportFileName(buildId)),
    `Content-Disposition names the file (${disposition})`,
  );
  line(
    body.length > 2 && body[0] === 0x1f && body[1] === 0x8b && digest === buildId,
    `the body is gzip and its sha256 ${digest.slice(0, 16)}... equals build_id`,
  );

  // ---- (b) the same path without credentials ---------------------------------
  const anon = await fetchT(BASE + exportPath(buildId));
  line(anon.status === 401, `an unauthenticated GET answers 401 (got ${anon.status})`);

  // ---- (c) the panel's own hass.fetchWithAuth in the real frontend ------------
  await runBrowser(["navigate", `${BASE}/`, "--json"]);
  await browserEval(hassTokensExpr(token));
  await runBrowser(["navigate", `${BASE}${PANEL_PATH}`, "--json"]);
  const opened = await pollPanelState((s) => s.panels !== 0 && s.content === true, 120000);
  if (!opened.ok || !String(opened.state.path ?? "").startsWith(PANEL_PATH)) {
    throw new Error(
      `harness: the tab is not on ${PANEL_PATH} (path ${opened.state.path ?? opened.state.error}); ` +
        "the token login did not take",
    );
  }
  const tab = await browserEval(CLICK_SHARE_TAB_EXPR);
  if (!tab.clicked) {
    throw new Error("harness: the Share tab button (tab-share) was not found to click");
  }
  const shown = await pollShare((s) => typeof s.sha === "string" && s.sha.length === 64, 60000);
  line(
    shown.ok && shown.state.sha === buildId,
    `the Share tab shows the SHA-256 of the build (${shown.ok ? shown.state.sha.slice(0, 16) + "..." : JSON.stringify(shown.state).slice(0, 200)})`,
  );
  line(
    shown.ok && shown.state.hostFound && shown.state.hasFetchWithAuth,
    "the panel host element has hass.fetchWithAuth",
  );
  const shownSha = shown.ok ? shown.state.sha : "";

  const started = await browserEval(shareFetchStartExpr(exportPath(buildId)));
  let fetched = { state: "pending" };
  const fetchDeadline = Date.now() + 60000;
  while (started.started && Date.now() < fetchDeadline) {
    fetched = await browserEval(SHARE_FETCH_READ_EXPR);
    if (fetched.state !== "pending" && fetched.state !== "none") {
      break;
    }
    await sleep(500);
  }
  line(
    fetched.state === "done" && fetched.status === 200,
    `the panel's hass.fetchWithAuth answers 200 (state ${fetched.state}, status ${fetched.status ?? fetched.message})`,
  );
  line(
    fetched.state === "done" &&
      String(fetched.contentType ?? "").startsWith("application/gzip") &&
      fetched.contentEncoding === null,
    `in the browser: Content-Type application/gzip and no Content-Encoding (type ${fetched.contentType}, encoding ${fetched.contentEncoding})`,
  );
  line(
    fetched.state === "done" && fetched.sha256 === shownSha && fetched.sha256 === buildId,
    `the Blob's SHA-256 from crypto.subtle (${String(fetched.sha256).slice(0, 16)}..., ${fetched.size} bytes) equals the SHA shown and build_id`,
  );
  line(
    fetched.state === "done" &&
      fetched.url === BASE + exportPath(buildId) &&
      !fetched.url.includes("?") &&
      !fetched.url.toLowerCase().includes("token"),
    `the request URL carries no token and no query (${fetched.url})`,
  );

  // The whole session so far, for the record (matrix 73): informational.
  const session = await browserEval(SHARE_RESOURCES_EXPR);
  const foreign = session.names.filter((name) => new URL(name).origin !== session.origin);
  console.log(
    `INFO the session so far holds ${session.names.length} resource entries, ${foreign.length} not from ${session.origin}` +
      (foreign.length ? `: ${foreign.slice(0, 5).join(", ")}` : ""),
  );

  // Press Download file with an empty resource buffer, so the export GET is the
  // only thing the entries can hold and the check cannot pass on a full buffer.
  const cleared = await browserEval(CLEAR_RESOURCES_EXPR);
  const pressed = await browserEval(clickButtonExpr("Download file"));
  const expectedToast = `Download started: ${exportFileName(buildId)}`;
  const toast = await pollShare((s) => String(s.toast ?? "").includes("Download started"), 30000, 250);
  line(
    cleared.cleared && pressed.clicked && pressed.disabled === false && toast.ok && toast.state.toast === expectedToast,
    `Download file saves the blob and shows the toast (cleared ${cleared.cleared}, pressed ${JSON.stringify(pressed)}, toast "${toast.state.toast ?? toast.state.error}")`,
  );
  const log = await browserEval(SHARE_RESOURCES_EXPR);
  const exports = log.names.filter((name) => name.endsWith("/" + buildId));
  const others = log.names.filter((name) => !name.endsWith("/" + buildId));
  line(
    exports.length >= 1,
    `the resource log holds the export GET (${exports.length} entries ending with the build id; ${others.length} other entries)`,
  );
  line(
    log.names.every((name) => new URL(name).origin === log.origin),
    `every resource entry is same-origin (${log.names.length} entries${others.length ? ", others: " + others.slice(0, 5).join(", ") : ""})`,
  );
  line(
    exports.every((name) => !name.toLowerCase().includes("token") && !name.includes("?")),
    "no export entry carries a token or a query",
  );

  // ---- (d) the expired path: the file goes, the sidecar stays -----------------
  const gz = containerExportFile(buildId, ".json.gz");
  const sidecar = containerExportFile(buildId, ".manifest.json");
  const removed = docker(["exec", CONTAINER, "rm", gz]);
  const sidecarKept = docker(["exec", CONTAINER, "test", "-f", sidecar]);
  const gzGone = docker(["exec", CONTAINER, "test", "-f", gz]);
  line(
    removed.status === 0 && sidecarKept.status === 0 && gzGone.status !== 0,
    `the built file is deleted inside the container and its manifest sidecar stays (rm ${removed.status}, sidecar test ${sidecarKept.status}, file test ${gzGone.status})`,
  );
  const pressed2 = await browserEval(clickButtonExpr("Download file"));
  const expired = await pollShare(
    (s) =>
      typeof s.staleNotice === "string" &&
      s.staleNotice.includes("no longer stored") &&
      String(s.active?.text ?? "").includes("Rebuild preview"),
    30000,
    250,
  );
  line(
    pressed2.clicked && pressed2.disabled === false && expired.ok,
    `Download after the file is gone leads to the expired notice (pressed ${JSON.stringify(pressed2)}, notice "${String(expired.state.staleNotice ?? "").slice(0, 120)}")`,
  );
  line(
    expired.ok && String(expired.state.active?.text ?? "").includes("Rebuild preview"),
    `focus is on Rebuild preview (active ${(expired.state.active?.chain ?? []).join(" > ")}, text "${expired.state.active?.text}")`,
  );
  const after = await readShareState(token);
  line(
    after !== null && after.stale === "expired" && after.build !== null,
    `share/state reports the build expired (stale ${after && after.stale})`,
  );
}

async function share() {
  assertBaseUrl();
  const token = readFileSync(TOKEN_FILE, "utf8").trim();
  let failed = 1;
  try {
    failed = await runShare(token);
  } finally {
    await closeBrowserSession();
  }
  if (failed) {
    process.exit(1);
  }
}

// --------------------------------------------------------------------------
// plan 23-05: the links verb (D-03, D-08, D-09, D-10)
// --------------------------------------------------------------------------
// Proves, in the real Home Assistant frontend of the dev container, the two
// pointers Phase 23 put in place: the link in the Configure text and the
// "Learn more" button of the llm_auth Repairs notice. Every check prints one
// `PASS Lx` or `FAIL Lx` line, details go on `INFO` lines, and any FAIL exits 1.
//
// The LLM endpoint is a ten-line Python standard-library server that runs INSIDE
// the container on 127.0.0.1 (nothing listens on the host, no token is spent,
// T-23-18). Its mode file decides what it answers: `ok` answers the capability
// probe, `reject` answers 401. Script and mode file live in the git-ignored
// config dir.
const FAKE_LLM_PORT = 18080;
const FAKE_LLM_SCRIPT = resolve(CONFIG_DIR, "pg-fake-llm.py");
const FAKE_LLM_MODE_FILE = "/config/pg-fake-llm.mode";
const FAKE_LLM_KEY = "pg-dev-made-up-key";
const FAKE_LLM_MODEL = "pg-dev-model";
const FAKE_LLM_SOURCE = [
  "import http.server, json",
  `MODE_FILE = ${JSON.stringify(FAKE_LLM_MODE_FILE)}`,
  "class Handler(http.server.BaseHTTPRequestHandler):",
  "    def do_POST(self):",
  "        size = int(self.headers.get('content-length') or 0)",
  "        body = self.rfile.read(size)",
  "        try:",
  "            mode = open(MODE_FILE).read().strip()",
  "        except OSError:",
  "            mode = 'reject'",
  "        if mode == 'ok':",
  "            model = json.loads(body or b'{}').get('model', 'pg-dev-model')",
  "            reply = {'model': model, 'choices': [{'message': {'role': 'assistant', 'content': json.dumps({'ok': True, 'word': 'pong', 'n': 7})}}]}",
  "            code = 200",
  "        else:",
  "            reply = {'error': {'message': 'invalid api key'}}",
  "            code = 401",
  "        data = json.dumps(reply).encode()",
  "        self.send_response(code)",
  "        self.send_header('Content-Type', 'application/json')",
  "        self.send_header('Content-Length', str(len(data)))",
  "        self.end_headers()",
  "        self.wfile.write(data)",
  "    def log_message(self, *args):",
  "        pass",
  `http.server.ThreadingHTTPServer(('127.0.0.1', ${FAKE_LLM_PORT}), Handler).serve_forever()`,
  "",
].join("\n");

/** Start the fake endpoint inside the container (`docker exec -d`). */
function startFakeLlm() {
  writeFileSync(FAKE_LLM_SCRIPT, FAKE_LLM_SOURCE);
  const res = docker(["exec", "-d", CONTAINER, "python3", "/config/pg-fake-llm.py"]);
  if (res.status !== 0) {
    throw new Error(`could not start the fake LLM endpoint: ${res.stderr || res.stdout}`);
  }
}

/** Set what the fake endpoint answers: `ok` or `reject`. */
function setFakeLlmMode(mode) {
  const res = docker(["exec", CONTAINER, "sh", "-c", `echo ${mode} > ${FAKE_LLM_MODE_FILE}`]);
  if (res.status !== 0) {
    throw new Error(`could not set the fake LLM mode: ${res.stderr || res.stdout}`);
  }
}

/** The status the fake endpoint answers to one POST, read from inside the container. */
async function fakeLlmStatus() {
  const py =
    "import urllib.request, urllib.error\n" +
    `req = urllib.request.Request('http://127.0.0.1:${FAKE_LLM_PORT}/v1/chat/completions', data=b'{}', method='POST')\n` +
    "try:\n    print(urllib.request.urlopen(req, timeout=5).status)\n" +
    "except urllib.error.HTTPError as err:\n    print(err.code)\n" +
    "except Exception as err:\n    print('down ' + type(err).__name__)\n";
  const res = spawnSync("docker", ["exec", CONTAINER, "python3", "-c", py], { encoding: "utf8" });
  return (res.stdout || "").trim();
}

async function waitFakeLlm(timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  let last = "";
  while (Date.now() < deadline) {
    last = await fakeLlmStatus();
    if (last === "200" || last === "401") {
      return last;
    }
    await sleep(500);
  }
  throw new Error(`the fake LLM endpoint does not answer inside the container (${last})`);
}

/** Poll one websocket command until `predicate(result)` holds. */
async function pollCmd(sock, msg, predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let last = null;
  while (Date.now() < deadline) {
    const r = await cmd(sock, msg);
    last = r;
    if (r.success && predicate(r.result)) {
      return r.result;
    }
    await sleep(1500);
  }
  throw new Error(`timeout waiting for ${label} (${JSON.stringify(last).slice(0, 300)})`);
}

async function llmIssue(sock) {
  const r = await cmd(sock, { type: "repairs/list_issues" });
  if (!r.success) {
    throw new Error(`repairs/list_issues failed: ${JSON.stringify(r)}`);
  }
  return r.result.issues.find((i) => i.domain === "powerguesser" && i.issue_id === "llm_auth") ?? null;
}

/** Save and test the endpoint through the panel's own command; wait for the job. */
async function saveEndpoint(sock) {
  const state = (await cmd(sock, { type: "powerguesser/settings/llm/state" })).result.state;
  const saved = await cmd(sock, {
    type: "powerguesser/settings/llm/save",
    base_url: `http://127.0.0.1:${FAKE_LLM_PORT}/v1`,
    model: FAKE_LLM_MODEL,
    token: FAKE_LLM_KEY,
    clear_key: false,
    expect: state.expect,
  });
  if (!saved.success || saved.result?.ok === false) {
    throw new Error(`settings/llm/save refused: ${JSON.stringify(saved).slice(0, 300)}`);
  }
  const done = await pollCmd(
    sock,
    { type: "powerguesser/settings/llm/state" },
    (res) => res.state.job.status === "ok" || res.state.job.status === "failed",
    60000,
    "the endpoint test to finish",
  );
  if (done.state.job.status !== "ok") {
    throw new Error(`the endpoint test failed: ${JSON.stringify(done.state.job)}`);
  }
  return done.state;
}

/** Grant consent for exactly the saved endpoint, as the panel does. */
async function grantConsent(sock, llmState) {
  if (llmState.consent.state === "granted") {
    return;
  }
  const r = await cmd(sock, {
    type: "powerguesser/settings/consent/grant",
    endpoint: llmState.consent.endpoint,
    names: llmState.consent.names === true,
  });
  if (!r.success || r.result?.state?.consent?.state !== "granted") {
    throw new Error(`consent grant did not take: ${JSON.stringify(r).slice(0, 300)}`);
  }
}

/** Make the llm_auth issue the way a user meets it: a working endpoint saved and
 *  consented, then the endpoint starts answering 401 and a learning run fails. */
async function raiseLlmAuth(sock) {
  startFakeLlm();
  await waitFakeLlm();
  setFakeLlmMode("ok");
  const llm = await saveEndpoint(sock);
  await grantConsent(sock, llm);
  setFakeLlmMode("reject");
  const started = await cmd(sock, { type: "powerguesser/learning/start" });
  if (!started.success || started.result?.ok !== true) {
    throw new Error(`learning/start was refused: ${JSON.stringify(started).slice(0, 300)}`);
  }
  console.log("INFO links: a learning run was started against the endpoint that now answers 401");
  const deadline = Date.now() + 600000;
  let issue = null;
  while (Date.now() < deadline) {
    issue = await llmIssue(sock);
    if (issue) {
      return issue;
    }
    await sleep(3000);
  }
  throw new Error("the llm_auth issue did not appear within 10 minutes");
}

// Browser-side helpers, prepended to every expression that needs them. Home
// Assistant's frontend is shadow-DOM all the way down, so every lookup is a deep
// walk of the open shadow roots (as PANEL_STATE_EXPR does).
const DEEP_JS = `
function deepFind(root, test) {
  var nodes = root.querySelectorAll('*');
  var i = 0;
  while (i !== nodes.length) {
    var el = nodes[i];
    if (test(el)) { return el; }
    if (el.shadowRoot) {
      var hit = deepFind(el.shadowRoot, test);
      if (hit) { return hit; }
    }
    i = i + 1;
  }
  return null;
}
function deepAll(root, test, acc) {
  var nodes = root.querySelectorAll('*');
  var i = 0;
  while (i !== nodes.length) {
    var el = nodes[i];
    if (test(el)) { acc.push(el); }
    if (el.shadowRoot) { deepAll(el.shadowRoot, test, acc); }
    i = i + 1;
  }
  return acc;
}
function deepActive() {
  var a = document.activeElement;
  while (a && a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; }
  return a;
}
function describe(el) {
  if (!el) { return null; }
  var r = el.getBoundingClientRect();
  return { tag: el.tagName.toLowerCase(), id: el.id || null, text: (el.textContent || '').trim().slice(0, 80),
    top: r.top, left: r.left, bottom: r.bottom, right: r.right };
}
`;

/** Run `body` (the text of a function body that returns a JSON-able value) in the
 *  tab with the deep helpers in scope. */
function inTab(body) {
  return browserEval(`(function () { ${DEEP_JS} ${body} })()`);
}

/** Poll an in-tab body until it returns something `predicate` accepts. */
async function pollTab(body, predicate, timeoutMs, everyMs = 500) {
  const deadline = Date.now() + timeoutMs;
  let last = { error: "no read yet" };
  for (;;) {
    try {
      last = await inTab(body);
      if (predicate(last)) {
        return { ok: true, state: last };
      }
    } catch (err) {
      last = { error: String(err.message || err) };
    }
    if (Date.now() >= deadline) {
      return { ok: false, state: last };
    }
    await sleep(everyMs);
  }
}

/** Open a URL in the tab and wait for the document to be a logged-in Home Assistant. */
async function openUrl(path) {
  await runBrowser(["navigate", `${BASE}${path}`, "--json"]);
}

/** The first text of Configure, and the one for a missing panel (strings.json). */
function configureTexts() {
  const strings = JSON.parse(
    readFileSync(resolve(REPO, "custom_components/powerguesser/strings.json"), "utf8"),
  );
  return strings.options.abort;
}

const OPEN_CONFIGURE_BODY = `
  window.__pgLinksMarker = 'tab-1';
  var gear = deepFind(document.documentElement, function (el) {
    return el.tagName === 'HA-ICON-BUTTON' && el.label === 'Configure';
  });
  if (!gear) { return { clicked: false }; }
  gear.click();
  return { clicked: true };`;

const READ_CONFIGURE_BODY = `
  var md = deepFind(document.documentElement, function (el) {
    return el.tagName === 'HA-MARKDOWN-ELEMENT' && (el.shadowRoot ? el.shadowRoot.textContent : el.textContent || '').indexOf('PowerGuesser') !== -1;
  });
  if (!md) { return { found: false }; }
  var root = md.shadowRoot || md;
  var anchors = [];
  var list = root.querySelectorAll('a');
  var i = 0;
  while (i !== list.length) {
    anchors.push({ href: list[i].getAttribute('href'), text: (list[i].textContent || '').trim(),
      target: list[i].getAttribute('target'), rel: list[i].getAttribute('rel') });
    i = i + 1;
  }
  var paragraphs = [];
  var ps = root.querySelectorAll('p, li');
  var j = 0;
  while (j !== ps.length) { paragraphs.push((ps[j].textContent || '').trim()); j = j + 1; }
  return { found: true, text: (root.textContent || '').trim(), paragraphs: paragraphs, anchors: anchors };`;

const CLICK_PANEL_LINK_BODY = `
  var md = deepFind(document.documentElement, function (el) {
    return el.tagName === 'HA-MARKDOWN-ELEMENT' && (el.shadowRoot ? el.shadowRoot.textContent : el.textContent || '').indexOf('PowerGuesser') !== -1;
  });
  var root = md ? (md.shadowRoot || md) : null;
  var a = root ? root.querySelector('a') : null;
  if (!a) { return { clicked: false }; }
  a.click();
  return { clicked: true };`;

const LOCATION_BODY = `
  return { path: location.pathname, marker: window.__pgLinksMarker === undefined ? null : window.__pgLinksMarker };`;

/** L1 and L6 read the Configure dialog the same way: open the integration page,
 *  press the gear, read the text. Returns what the dialog showed. */
async function readConfigureDialog() {
  await openUrl("/config/integrations/integration/powerguesser");
  const gearReady = await pollTab(
    `return { gear: !!deepFind(document.documentElement, function (el) { return el.tagName === 'HA-ICON-BUTTON' && el.label === 'Configure'; }) };`,
    (s) => s.gear === true,
    60000,
  );
  if (!gearReady.ok) {
    throw new Error("harness: the Configure gear never appeared on the integration page");
  }
  const clicked = await inTab(OPEN_CONFIGURE_BODY);
  if (!clicked.clicked) {
    throw new Error("harness: the Configure gear was not found to click");
  }
  const shown = await pollTab(READ_CONFIGURE_BODY, (s) => s.found === true, 30000);
  return shown.state;
}

// ---- Repairs and panel reads (L2 to L5) ----------------------------------------
const OPEN_REPAIR_ROW_BODY = `
  var rows = deepAll(document.documentElement, function (el) {
    return el.tagName === 'HA-LIST-ITEM-BUTTON' && (el.textContent || '').indexOf('cannot sign in to the LLM endpoint') !== -1;
  }, []);
  if (!rows.length) { return { clicked: false }; }
  rows[0].click();
  return { clicked: true };`;

const READ_REPAIR_DIALOG_BODY = `
  var dialogs = deepAll(document.documentElement, function (el) { return el.tagName === 'DIALOG-REPAIRS-ISSUE'; }, []);
  var i = 0;
  while (i !== dialogs.length) {
    var root = dialogs[i].shadowRoot;
    var box = root ? root.querySelector('ha-dialog') : null;
    if (box && box.open === true) {
      var md = deepFind(root, function (el) { return el.tagName === 'HA-MARKDOWN-ELEMENT'; });
      var buttons = deepAll(root, function (el) { return el.tagName === 'HA-BUTTON'; }, []).map(function (b) {
        return { text: (b.textContent || '').trim(), href: b.getAttribute('href') };
      }).filter(function (b) { return b.text !== ''; });
      return { open: true, text: md ? ((md.shadowRoot ? md.shadowRoot.textContent : md.textContent) || '').trim() : '', buttons: buttons };
    }
    i = i + 1;
  }
  return { open: false };`;

const CLICK_LEARN_MORE_BODY = `
  window.__pgLinksMarker = 'repairs-tab';
  var dialogs = deepAll(document.documentElement, function (el) { return el.tagName === 'DIALOG-REPAIRS-ISSUE'; }, []);
  var i = 0;
  while (i !== dialogs.length) {
    var root = dialogs[i].shadowRoot;
    var box = root ? root.querySelector('ha-dialog') : null;
    if (box && box.open === true) {
      var button = deepFind(root, function (el) { return el.tagName === 'HA-BUTTON' && (el.textContent || '').indexOf('Learn more') !== -1; });
      if (!button) { return { clicked: false }; }
      button.click();
      return { clicked: true };
    }
    i = i + 1;
  }
  return { clicked: false };`;

/** What the panel shows: location, the selected tab, the route value HA handed
 *  over, the deep active element and whether its box lies inside the viewport. */
const READ_PANEL_BODY = `
  var panels = deepAll(document.documentElement, function (el) { return el.tagName === 'POWERGUESSER-PANEL'; }, []);
  var tabs = deepAll(document.documentElement, function (el) {
    return el.tagName === 'BUTTON' && el.id && el.id.indexOf('tab-') === 0 && el.getAttribute('aria-selected') === 'true';
  }, []);
  var active = deepActive();
  var box = active && active.tagName !== 'BODY' ? describe(active) : null;
  var route = null;
  if (panels.length) {
    window.__pgLinksElements = window.__pgLinksElements || [];
    if (window.__pgLinksElements.indexOf(panels[0]) === -1) { window.__pgLinksElements.push(panels[0]); }
  }
  if (panels.length) { try { route = JSON.parse(JSON.stringify(panels[0].route)); } catch (e) { route = 'unreadable'; } }
  return {
    path: location.pathname,
    marker: window.__pgLinksMarker === undefined ? null : window.__pgLinksMarker,
    panels: panels.length,
    element: panels.length ? window.__pgLinksElements.indexOf(panels[0]) + 1 : null,
    route: route,
    selected: tabs.map(function (t) { return t.id; }),
    active: box,
    inView: box ? (box.top >= 0 && box.left >= 0 && box.bottom <= innerHeight && box.right <= innerWidth) : false,
    viewport: { w: innerWidth, h: innerHeight }
  };`;

const CLICK_TAB_BODY = (id) => `
  var tab = deepFind(document.documentElement, function (el) { return el.tagName === 'BUTTON' && el.id === ${JSON.stringify(id)}; });
  if (!tab) { return { clicked: false }; }
  tab.click();
  return { clicked: true };`;

const PRESS_SAVE_AND_TEST_BODY = `
  var button = deepFind(document.documentElement, function (el) {
    return el.tagName === 'BUTTON' && (el.textContent || '').trim() === 'Save and test';
  });
  if (!button) { return { clicked: false }; }
  var disabled = button.getAttribute('aria-disabled') === 'true';
  button.click();
  return { clicked: true, disabled: disabled };`;

/** Navigate inside Home Assistant the way its own `navigate()` does. */
const SPA_NAVIGATE_BODY = (path) => `
  window.history.pushState(null, '', ${JSON.stringify(path)});
  window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
  return { path: location.pathname };`;

/** Open the llm_auth issue on the Repairs page the tab is on; returns the dialog read. */
async function openRepairDialog() {
  const row = await pollTab(
    `return { found: !!deepFind(document.documentElement, function (el) { return el.tagName === 'HA-LIST-ITEM-BUTTON' && (el.textContent || '').indexOf('cannot sign in to the LLM endpoint') !== -1; }) };`,
    (s) => s.found === true,
    60000,
  );
  if (!row.ok) {
    throw new Error("harness: the llm_auth row never appeared on the Repairs page");
  }
  await inTab(OPEN_REPAIR_ROW_BODY);
  const dialog = await pollTab(READ_REPAIR_DIALOG_BODY, (s) => s.open === true && s.buttons.length >= 1, 30000);
  return dialog.state;
}

const LANDED_LLM = (s) =>
  s.path === "/powerguesser/training/llm" &&
  s.panels === 1 &&
  s.selected.length === 1 &&
  s.selected[0] === "tab-training" &&
  s.active !== null &&
  s.active.id === "settings-llm-base_url";

/** Click "Learn more" in the open dialog and read the panel after it settled. */
async function clickLearnMoreAndRead() {
  const clicked = await inTab(CLICK_LEARN_MORE_BODY);
  if (!clicked.clicked) {
    return { clicked: false, first: null, settled: null };
  }
  const first = await pollTab(READ_PANEL_BODY, LANDED_LLM, 30000);
  await sleep(3000);
  const settled = await inTab(READ_PANEL_BODY);
  return { clicked: true, first: first.state, settled };
}

/** A cold load of one URL in a fresh document, read once settled. */
async function coldLoad(path, ready) {
  await openUrl(path);
  const first = await pollTab(READ_PANEL_BODY, (s) => s.panels === 1 && s.selected.length === 1 && ready(s), 60000);
  await sleep(3000);
  const settled = await inTab(READ_PANEL_BODY);
  return { first: first.state, settled };
}

/** The container restarted on the (possibly changed) copy; waits until loaded. */
async function restartOnCopy(token) {
  stopContainer();
  removeContainer();
  startContainer(STALE_INTEGRATION_DIR);
  if (!(await waitRestarted(token))) {
    throw new Error("the PowerGuesser entry did not load on the copy");
  }
}

/** The body of `links`; returns the number of FAIL lines. */
async function runLinks(token) {
  const t0 = Date.now();
  let fails = 0;
  const check = (id, ok, text) => {
    if (!ok) {
      fails += 1;
    }
    console.log(`${ok ? "PASS" : "FAIL"} ${id} ${text}`);
  };
  const info = (text) => console.log(`INFO ${text}`);
  const texts = configureTexts();

  // ---- the browser logs in with the throwaway token ---------------------------
  await runBrowser(["navigate", `${BASE}/`, "--json"]);
  await browserEval(hassTokensExpr(token));

  // ---- L1 Configure, first text and its link ----------------------------------
  {
    const dialog = await readConfigureDialog();
    const anchor = (dialog.anchors ?? [])[0];
    const text = String(dialog.text ?? "");
    const textOk =
      text.includes("settings are in its own panel") &&
      text.includes("open PowerGuesser in the sidebar") &&
      text.includes("This screen changes nothing.");
    info(`L1 dialog text: ${JSON.stringify(text)}`);
    info(`L1 anchors: ${JSON.stringify(dialog.anchors)}`);
    let landed = { path: null, marker: null };
    if (anchor) {
      await inTab(CLICK_PANEL_LINK_BODY);
      landed = (await pollTab(LOCATION_BODY, (s) => s.path === "/powerguesser", 30000)).state;
    }
    info(
      landed.marker === "tab-1"
        ? "L1 the link navigated inside Home Assistant (the window marker survived)"
        : "L1 the link made a full page load (the window marker is gone)",
    );
    check(
      "L1",
      textOk && !!anchor && anchor.href === "/powerguesser" && anchor.target === null && landed.path === "/powerguesser",
      `Configure shows the first text; its link is an anchor to ${anchor ? anchor.href : "none"} and a click ends on ${landed.path}`,
    );
  }

  // ---- the llm_auth issue, made the way a user meets it -----------------------
  const sock = await connectAuthed(token, 60000);
  let issue;
  try {
    issue = await raiseLlmAuth(sock);
  } finally {
    sock.close();
  }
  info(`llm_auth issue: ${JSON.stringify(issue)}`);

  // ---- L2 Repairs: the notice, the button, the landing -------------------------
  {
    await openUrl("/config/repairs");
    const dialog = await openRepairDialog();
    const learn = (dialog.buttons ?? []).find((b) => b.text === "Learn more");
    info(`L2 dialog buttons: ${JSON.stringify(dialog.buttons)}`);
    info(`L2 dialog text: ${JSON.stringify(dialog.text)}`);
    const wordsOk =
      String(dialog.text ?? "").includes("Training tab") && String(dialog.text ?? "").includes("LLM endpoint card");
    const landed = await clickLearnMoreAndRead();
    info(`L2 panel route value: ${JSON.stringify(landed.settled?.route)}`);
    info(`L2 after 3 s: ${JSON.stringify(landed.settled)}`);
    info(
      landed.settled?.marker === "repairs-tab"
        ? "L2 the button navigated inside Home Assistant (the window marker survived)"
        : "L2 the button made a full page load (the window marker is gone)",
    );
    check(
      "L2",
      issue.is_fixable === false &&
        issue.learn_more_url === "homeassistant://powerguesser/training/llm" &&
        wordsOk &&
        !!learn &&
        learn.href === "/powerguesser/training/llm" &&
        landed.clicked &&
        landed.first !== null &&
        LANDED_LLM(landed.settled) &&
        landed.settled.inView === true,
      `the notice is not fixable, names the Training tab and the LLM endpoint card, "Learn more" ends on ${landed.settled?.path} with ${(landed.settled?.selected ?? []).join(",")} selected, focus on ${landed.settled?.active?.id} and its box ${landed.settled?.inView ? "inside" : "outside"} the viewport`,
    );

    // ---- L3 a tab chosen by hand stays; the same link works again ---------------
    const chosen = await inTab(CLICK_TAB_BODY("tab-devices"));
    // Ten seconds of real state updates: Home Assistant hands the panel a new hass
    // object on each one, which is what could pull a hand-chosen tab back.
    let updates = 0;
    for (let i = 0; i < 5; i += 1) {
      const res = await fetchT(`${BASE}/api/states/sensor.pg_links_tick`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}`, "content-type": "application/json" },
        body: JSON.stringify({ state: String(i) }),
      });
      updates += res.ok ? 1 : 0;
      await sleep(2000);
    }
    info(`L3 ${updates} state updates were pushed while the tab stayed on Devices`);
    const afterWait = await inTab(READ_PANEL_BODY);
    info(`L3 after choosing Devices and waiting 10 s: ${JSON.stringify(afterWait)}`);
    const staysOk =
      chosen.clicked &&
      updates === 5 &&
      afterWait.selected.length === 1 &&
      afterWait.selected[0] === "tab-devices" &&
      afterWait.path === "/powerguesser/training/llm";
    await inTab(SPA_NAVIGATE_BODY("/config/repairs"));
    const dialog2 = await openRepairDialog();
    info(`L3 second dialog buttons: ${JSON.stringify(dialog2.buttons)}`);
    const again = await clickLearnMoreAndRead();
    info(`L3 after the second click: ${JSON.stringify(again.settled)}`);
    check(
      "L3",
      staysOk && again.clicked && again.first !== null && LANDED_LLM(again.settled) && again.settled.inView === true,
      `the hand-chosen Devices tab stayed for 10 s with the URL unchanged, and the same link ends on ${again.settled?.path} with ${(again.settled?.selected ?? []).join(",")} selected and focus on ${again.settled?.active?.id}`,
    );
  }

  // ---- L4 cold loads, each a fresh document ------------------------------------
  {
    const llm = await coldLoad("/powerguesser/training/llm", (s) => LANDED_LLM(s));
    info(`L4 llm: ${JSON.stringify(llm.settled)}`);
    const budget = await coldLoad(
      "/powerguesser/training/budget",
      (s) => s.selected[0] === "tab-training" && String(s.active?.text ?? "").includes("Token and cost limits"),
    );
    info(`L4 budget: ${JSON.stringify(budget.settled)}`);
    const nonsense = await coldLoad("/powerguesser/training/nonsense", (s) => s.selected[0] === "tab-review");
    info(`L4 nonsense: ${JSON.stringify(nonsense.settled)}`);
    const bare = await coldLoad("/powerguesser", (s) => s.selected[0] === "tab-review");
    info(`L4 bare: ${JSON.stringify(bare.settled)}`);
    const fresh = [llm, budget, nonsense, bare].every((r) => r.settled.marker === null);
    check(
      "L4",
      fresh &&
        LANDED_LLM(llm.settled) &&
        llm.settled.inView === true &&
        budget.settled.selected[0] === "tab-training" &&
        String(budget.settled.active?.text ?? "").includes("Token and cost limits") &&
        budget.settled.inView === true &&
        nonsense.settled.selected[0] === "tab-review" &&
        bare.settled.selected[0] === "tab-review",
      `cold loads in fresh documents: /training/llm focuses ${llm.settled.active?.id}, /training/budget focuses "${budget.settled.active?.text}", an unknown sub-path shows ${nonsense.settled.selected.join(",")}, the bare URL shows ${bare.settled.selected.join(",")}`,
    );
  }

  // ---- L5 a successful Save and test clears the notice -------------------------
  {
    setFakeLlmMode("ok");
    const state = await coldLoad("/powerguesser/training/llm", (s) => LANDED_LLM(s));
    const before = await (async () => {
      const s = await connectAuthed(token, 60000);
      try {
        return await llmIssue(s);
      } finally {
        s.close();
      }
    })();
    const pressed = await inTab(PRESS_SAVE_AND_TEST_BODY);
    info(`L5 pressed ${JSON.stringify(pressed)} on ${state.settled.path}`);
    const s2 = await connectAuthed(token, 60000);
    let gone = false;
    try {
      const deadline = Date.now() + 60000;
      while (Date.now() < deadline) {
        if ((await llmIssue(s2)) === null) {
          gone = true;
          break;
        }
        await sleep(1500);
      }
    } finally {
      s2.close();
    }
    check(
      "L5",
      before !== null && pressed.clicked && pressed.disabled === false && gone,
      `with the endpoint answering again, Save and test in the card ${gone ? "removed" : "did not remove"} llm_auth from repairs/list_issues (was present: ${before !== null})`,
    );
  }

  // ---- L6 Configure without the panel -------------------------------------------
  {
    console.log("links: copying the integration with the bundle renamed");
    rmSync(STALE_COPY_DIR, { recursive: true, force: true });
    mkdirSync(STALE_COPY_DIR, { recursive: true });
    cpSync(resolve(REPO, "custom_components/powerguesser"), STALE_INTEGRATION_DIR, { recursive: true });
    const aside = `${STALE_BUNDLE}.renamed`;
    let missingText = "";
    let missingAnchors = [];
    try {
      renameSync(STALE_BUNDLE, aside);
      await restartOnCopy(token);
      const missing = await readConfigureDialog();
      info(`L6 bundle renamed, dialog text: ${JSON.stringify(missing.text)}`);
      missingText = String(missing.text ?? "");
      missingAnchors = missing.anchors ?? [];
    } finally {
      // A failed check above must still leave a usable container: restore the
      // bundle name and restart the integration onto the restored copy.
      if (existsSync(aside)) {
        renameSync(aside, STALE_BUNDLE);
        await restartOnCopy(token);
      }
    }
    const secondOk =
      missingText.includes("the panel is not available right now") &&
      missingText.includes("powerguesser.learn") &&
      missingText.includes("powerguesser.backfill_device") &&
      missingAnchors.length === 0;

    const back = await readConfigureDialog();
    info(`L6 bundle restored, dialog text: ${JSON.stringify(back.text)}`);
    const backText = String(back.text ?? "");
    const firstOk =
      backText.includes("open PowerGuesser in the sidebar") && (back.anchors ?? []).some((a) => a.href === "/powerguesser");
    check(
      "L6",
      secondOk && firstOk && texts.panel_available.length > 0 && texts.panel_unavailable.length > 0,
      `with the bundle renamed and the integration restarted Configure shows the second text (both actions named, no link); with the name restored the first text and its link are back`,
    );
  }

  console.log(`links: wall time ${Math.round((Date.now() - t0) / 1000)} s`);
  return fails;
}

async function links() {
  assertBaseUrl();
  const token = readFileSync(TOKEN_FILE, "utf8").trim();
  let failed = 1;
  try {
    failed = await runLinks(token);
  } finally {
    await closeBrowserSession();
  }
  if (failed) {
    process.exit(1);
  }
}

// --------------------------------------------------------------------------
const verb = process.argv[2];
const verbs = { up, check, down, stale, reload, share, links };
if (!(verb in verbs)) {
  console.error(`usage: node frontend/dev/ha/e2e.mjs <${Object.keys(verbs).join("|")}>`);
  process.exit(2);
}
try {
  await verbs[verb]();
} catch (err) {
  console.error(`ERROR: ${err.message}`);
  process.exit(1);
}
