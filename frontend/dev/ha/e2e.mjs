#!/usr/bin/env node
// Dev Home Assistant container harness for the plan 11-08 end-to-end rows
// (UI-SPEC Verification Matrix rows 18, 22 (container part), 23, 24, 26, 27).
//
//     node frontend/dev/ha/e2e.mjs up      # build + start + onboard + seed + start
//     node frontend/dev/ha/e2e.mjs check   # assert over the websocket (exits 1 on any failure)
//     node frontend/dev/ha/e2e.mjs stale   # D-07 row 12: a tab open across a restart with a
//                                          # second bundle hash (asserts the reload banner)
//     node frontend/dev/ha/e2e.mjs down    # remove the container and the config dir
//
// `stale` runs after `up`: it copies the integration into the git-ignored config
// dir, restarts the container on the copy, opens the panel in gsd-browser and
// rebuilds a second bundle hash into the copy while the tab stays open.
//
// Safety (T-11-32): the harness refuses every base URL except
// http://127.0.0.1:8124 and only ever manages the container it named. No Home
// Assistant MCP tool is used. Node built-ins only: fetch, WebSocket, child_process.
import { execFileSync, spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { appendFileSync, existsSync, mkdirSync, rmSync, writeFileSync, readFileSync, cpSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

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
      if (el.shadowRoot) { walk(el.shadowRoot, acc); }
      i = i + 1;
    }
    if (root.textContent) { acc.text = acc.text + ' ' + root.textContent; }
  }
  var acc = { panels: 0, text: '' };
  walk(document.documentElement, acc);
  var modules = [];
  var entries = performance.getEntriesByType('resource');
  var j = 0;
  while (j !== entries.length) {
    if (entries[j].name.indexOf('powerguesser-panel.js') !== -1) { modules.push(entries[j].name); }
    j = j + 1;
  }
  return {
    href: location.href,
    path: location.pathname,
    origin: location.origin,
    marker: window.__pgStaleMarker === undefined ? null : String(window.__pgStaleMarker),
    panels: acc.panels,
    banner: acc.text.indexOf('Reload page') !== -1 && acc.text.indexOf('was updated') !== -1,
    content: acc.panels !== 0 && acc.text.indexOf('Review') !== -1,
    textLen: acc.text.length,
    modules: modules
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

/** The `hassTokens` shape home-assistant-js-websocket stores (interfaces):
 *  the frontend uses it when `hassUrl` equals protocol//host and refreshes only
 *  once `Date.now()` is past `expires`. */
function hassTokensExpr(token) {
  return `(function () {
    var tokens = {
      hassUrl: '${BASE}',
      clientId: '${BASE}/',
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
  const build = spawnSync(
    "node",
    [resolve(REPO, "frontend/build.mjs"), `--outfile=${STALE_BUNDLE}`],
    { cwd: resolve(REPO, "frontend"), encoding: "utf8" },
  );
  if (build.status !== 0) {
    throw new Error(`build B failed (${build.status}): ${build.stderr || build.stdout}`);
  }
  appendFileSync(STALE_BUNDLE, "\n// build B for the stale-bundle check (plan 12-03 Task 2)\n");
  const hashB = fileHash12(STALE_BUNDLE);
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
  await runBrowser(["screenshot", "--json", "--output", STALE_SCREENSHOT, "--full-page"]);
  console.log(`stale: screenshot ${STALE_SCREENSHOT}`);

  const beforeClick = await panelState();
  console.log(
    `stale: module entries before the click (information only, HA imports B by itself): ` +
      `${(beforeClick.modules ?? []).join(", ") || "none"}`,
  );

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
const verb = process.argv[2];
const verbs = { up, check, down, stale };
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
