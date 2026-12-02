// The leftover-tab version rule and the API_VERSION drift guard (D-09, SC5).
//
// Reads `panel_api.py` relative to this file: first asserts the exact line form
// of the Python constant (so a reworded constant cannot silently switch the
// guard off), then pins the TS `API_VERSION` to it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { API_VERSION, hashFromModuleUrl, reloadRequired } from "../src/lib/version.ts";

const panelApiSource = readFileSync(
  new URL("../../custom_components/powerguesser/panel_api.py", import.meta.url),
  "utf8",
);

test("panel_api.py carries exactly one well-formed API_VERSION line", () => {
  const lineForm = /^API_VERSION = (\d+)$/;
  const matches = panelApiSource
    .split(/\r?\n/)
    .map((line) => line.match(lineForm))
    .filter((m): m is RegExpMatchArray => m !== null);
  assert.equal(
    matches.length,
    1,
    'expected exactly one line of the form "API_VERSION = <integer>" in panel_api.py',
  );
});

test("the compiled API_VERSION equals panel_api.API_VERSION", () => {
  const line = /^API_VERSION = (\d+)$/m.exec(panelApiSource);
  assert.ok(line, "panel_api.py must carry a line of the form API_VERSION = <integer>");
  assert.equal(API_VERSION, Number(line[1]));
});

test("hashFromModuleUrl reads the ?v= parameter", () => {
  assert.equal(
    hashFromModuleUrl("/powerguesser_static/powerguesser-panel.js?v=0123456789ab"),
    "0123456789ab",
  );
  assert.equal(
    hashFromModuleUrl("http://ha.local/powerguesser_static/powerguesser-panel.js?v=deadbeef"),
    "deadbeef",
  );
  assert.equal(hashFromModuleUrl("/powerguesser_static/powerguesser-panel.js"), null);
  assert.equal(hashFromModuleUrl("/powerguesser_static/powerguesser-panel.js?x=1"), null);
});

test("hashFromModuleUrl drops a URL fragment so reloadRequired cannot banner forever", () => {
  // Manual query slicing kept the fragment (`abc#frag`), which never equals the
  // server hash, so the reload banner showed permanently; `searchParams` reads
  // only the query (review !24).
  assert.equal(
    hashFromModuleUrl("/powerguesser_static/powerguesser-panel.js?v=abc#frag"),
    "abc",
  );
  assert.equal(
    hashFromModuleUrl(
      "http://ha.local/powerguesser_static/powerguesser-panel.js?v=deadbeef#section",
    ),
    "deadbeef",
  );
  // A fragment with no query carries no hash.
  assert.equal(
    hashFromModuleUrl("/powerguesser_static/powerguesser-panel.js#frag"),
    null,
  );
  // An unparseable URL returns null instead of throwing.
  assert.equal(hashFromModuleUrl("http://[bad"), null);
});

test("reloadRequired covers equal, differing and null hashes", () => {
  const server = (api_version: number, bundle_hash: string | null) => ({
    api_version,
    bundle_hash,
  });

  // api_version mismatch always wins.
  assert.equal(
    reloadRequired(server(2, "aaaa"), { apiVersion: 1, bundleHash: "aaaa" }),
    true,
  );
  assert.equal(
    reloadRequired(server(2, null), { apiVersion: 1, bundleHash: null }),
    true,
  );
  assert.equal(
    reloadRequired(server(2, null), { apiVersion: 1, bundleHash: "aaaa" }),
    true,
  );

  // Equal api_version: a hash is only compared when both sides have one.
  assert.equal(
    reloadRequired(server(1, "aaaa"), { apiVersion: 1, bundleHash: "aaaa" }),
    false,
  );
  assert.equal(
    reloadRequired(server(1, "bbbb"), { apiVersion: 1, bundleHash: "aaaa" }),
    true,
  );
  assert.equal(
    reloadRequired(server(1, "aaaa"), { apiVersion: 1, bundleHash: null }),
    false,
  );
  assert.equal(
    reloadRequired(server(1, null), { apiVersion: 1, bundleHash: "aaaa" }),
    false,
  );
  assert.equal(
    reloadRequired(server(1, null), { apiVersion: 1, bundleHash: null }),
    false,
  );
});
