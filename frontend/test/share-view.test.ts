// node:test suite for the pure Share rules in lib/share-view.ts (Phase 16;
// D-01, D-09, D-15, D-17, SHARE-01, SHARE-04; UI-SPEC State machine, S32-S40).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import {
  KNOWN_SHARE_REFUSAL_CODES,
  SHARE_POLL_MS,
  buildButton,
  categorySummary,
  downloadReason,
  exportFileName,
  sectionLabelKey,
  shaGroups,
  shareRefusalKey,
  shareViewState,
  shouldPollShare,
  outcomeKey,
  staleReasonKey,
  renewalItems,
  statusRows,
  uploadAttemptVerdict,
  uploadCardState,
  uploadNowState,
  uploadOutcomeMessage,
  uploadRefusalKey,
  KNOWN_UPLOAD_REJECT_CODES,
  type StatusRow,
} from "../src/lib/share-view.ts";
import { formatBytes } from "../src/lib/format.ts";
import type {
  ShareBuild,
  ShareJob,
  ShareRow,
  ShareState,
  ShareUpload,
  ShareUploadConsent,
  ShareUploadStatus,
} from "../src/lib/api.ts";
import { en } from "../src/i18n/en.ts";
import { de } from "../src/i18n/de.ts";

const SHA = "0123456789abcdef".repeat(4);

function build(over: Partial<ShareBuild> = {}): ShareBuild {
  return {
    build_id: SHA,
    total_bytes: 1234,
    sections: [],
    ...over,
  };
}

function state(over: Partial<ShareState> = {}): ShareState {
  return {
    empty: false,
    consent: { window: false },
    limit_bytes: 2_097_152,
    rows: [],
    build: null,
    job: null,
    stale: null,
    // The server's no-consent answer (Phase 17).
    upload: upload(),
    ...over,
  };
}

function upload(over: Partial<ShareUpload> = {}): ShareUpload {
  return {
    endpoint_host: "collect.example.test",
    schema_version: 1,
    consent: null,
    renewal: [],
    status: null,
    preview_uploaded: false,
    job: null,
    ...over,
  };
}

const CONSENT: ShareUploadConsent = {
  given_at_ms: 1_796_817_600_000,
  id8: "a1b2c3d4",
  scope_window: false,
  schedule: false,
};

function row(over: Partial<ShareRow> = {}): ShareRow {
  return {
    kind: "device",
    id: "d1",
    name: "Kettle",
    category: "kettle",
    category_source: "llm",
    n_runs: 4,
    expect: "TOKEN___________",
    ...over,
  };
}

const RUNNING: ShareJob = { state: "running", code: null };
const FAILED: ShareJob = { state: "failed", code: "build_failed" };

// --- shareViewState: empty > building > none > stale > ready ----------------

test("shareViewState gives empty > building > none > stale > ready (UI-SPEC State machine)", () => {
  // empty wins over everything, including a running job and a build.
  assert.equal(shareViewState(state({ empty: true })), "empty");
  assert.equal(
    shareViewState(state({ empty: true, job: RUNNING, build: build() })),
    "empty",
  );
  // a running job reads building, with or without a build behind it.
  assert.equal(shareViewState(state({ job: RUNNING })), "building");
  assert.equal(
    shareViewState(state({ job: RUNNING, build: build(), stale: "consent" })),
    "building",
  );
  // no build reads none (a failed job does not change that).
  assert.equal(shareViewState(state()), "none");
  assert.equal(shareViewState(state({ job: FAILED })), "none");
  // a build with a stale reason reads stale; without one it reads ready.
  assert.equal(shareViewState(state({ build: build(), stale: "data" })), "stale");
  assert.equal(shareViewState(state({ build: build() })), "ready");
  // a failed job over a build leaves the state of that build.
  assert.equal(shareViewState(state({ build: build(), job: FAILED })), "ready");
  assert.equal(
    shareViewState(state({ build: build(), job: FAILED, stale: "category" })),
    "stale",
  );
});

// --- buildButton -------------------------------------------------------------

test("buildButton: Build preview filled in none, Rebuild preview filled in stale and outlined in ready", () => {
  assert.deepEqual(buildButton("none", false, null), {
    key: "share.build.cta",
    variant: "filled",
  });
  assert.deepEqual(buildButton("stale", true, null), {
    key: "share.build.rebuild",
    variant: "filled",
  });
  assert.deepEqual(buildButton("ready", true, null), {
    key: "share.build.rebuild",
    variant: "outlined",
  });
});

test("buildButton while building reads pending and keeps the variant of the state before the press", () => {
  // first build: no build behind it, filled.
  assert.deepEqual(buildButton("building", false, null), {
    key: "share.build.pending",
    variant: "filled",
  });
  // building over ready keeps the outlined variant, over stale the filled one.
  assert.deepEqual(buildButton("building", true, "ready"), {
    key: "share.build.pending",
    variant: "outlined",
  });
  assert.deepEqual(buildButton("building", true, "stale"), {
    key: "share.build.pending",
    variant: "filled",
  });
  // a build behind the job with no remembered state reads as the common ready one.
  assert.deepEqual(buildButton("building", true, null), {
    key: "share.build.pending",
    variant: "outlined",
  });
});

test("buildButton after a failure keeps the label and variant of the state before the attempt", () => {
  // the failure leaves the state of the build; the remembered state wins.
  assert.deepEqual(buildButton("none", false, "none"), {
    key: "share.build.cta",
    variant: "filled",
  });
  assert.deepEqual(buildButton("ready", true, "ready"), {
    key: "share.build.rebuild",
    variant: "outlined",
  });
  assert.deepEqual(buildButton("stale", true, "stale"), {
    key: "share.build.rebuild",
    variant: "filled",
  });
  // the state changed during the attempt: the state before the attempt is shown.
  assert.deepEqual(buildButton("stale", true, "ready"), {
    key: "share.build.rebuild",
    variant: "outlined",
  });
});

test("buildButton returns keys that exist in en and de", () => {
  for (const view of ["none", "stale", "ready", "building"] as const) {
    const { key } = buildButton(view, view !== "none", null);
    assert.ok(key in en && key in de, key);
  }
});

// --- downloadReason ----------------------------------------------------------

test("downloadReason names why Download is disabled, null in ready or while a download runs", () => {
  assert.equal(downloadReason("none", false), "share.dl.reason.none");
  assert.equal(downloadReason("building", false), "share.dl.reason.building");
  assert.equal(downloadReason("stale", false), "share.dl.reason.stale");
  assert.equal(downloadReason("ready", false), null);
  // while a download runs the label reads share.dl.pending and no reason shows.
  assert.equal(downloadReason("ready", true), null);
  assert.equal(downloadReason("none", true), null);
  assert.equal(downloadReason("stale", true), null);
  // empty renders nothing, so it has no reason either.
  assert.equal(downloadReason("empty", false), null);
});

// --- shouldPollShare ---------------------------------------------------------

test("shouldPollShare is true only for a running job while connected and visible", () => {
  assert.equal(SHARE_POLL_MS, 3000);
  assert.equal(shouldPollShare(state({ job: RUNNING }), true, true), true);
  assert.equal(shouldPollShare(state({ job: RUNNING }), false, true), false);
  assert.equal(shouldPollShare(state({ job: RUNNING }), true, false), false);
  assert.equal(shouldPollShare(state({ job: FAILED }), true, true), false);
  assert.equal(shouldPollShare(state(), true, true), false);
  assert.equal(shouldPollShare(null, true, true), false);
  assert.equal(shouldPollShare(undefined, true, true), false);
});

// --- refusal, stale and section keys ----------------------------------------

test("shareRefusalKey maps every known code to its own banner and any other code to share_failed", () => {
  assert.deepEqual(
    [...KNOWN_SHARE_REFUSAL_CODES],
    [
      "already_running",
      "empty_profile",
      "too_large",
      "build_failed",
      "invalid_request",
      "consent_required",
      "upload_busy",
      "stale_build",
      "consent_mismatch",
    ],
  );
  assert.equal(shareRefusalKey("already_running"), "banner.share_already_running");
  assert.equal(shareRefusalKey("too_large"), "banner.share_too_large");
  assert.equal(shareRefusalKey("empty_profile"), "banner.share_empty");
  assert.equal(shareRefusalKey("build_failed"), "banner.share_failed");
  assert.equal(shareRefusalKey("invalid_request"), "banner.share_failed");
  assert.equal(shareRefusalKey("something_new"), "banner.share_failed");
  assert.equal(shareRefusalKey(null), "banner.share_failed");
  assert.equal(shareRefusalKey(undefined), "banner.share_failed");
});

test("staleReasonKey maps consent, category, data and expired, anything else to the unknown sentence", () => {
  assert.equal(staleReasonKey("consent"), "share.stale.consent");
  assert.equal(staleReasonKey("category"), "share.stale.category");
  assert.equal(staleReasonKey("data"), "share.stale.data");
  assert.equal(staleReasonKey("expired"), "share.stale.expired");
  assert.equal(staleReasonKey("brand_new"), "share.stale.unknown");
  assert.equal(staleReasonKey(null), "share.stale.unknown");
  assert.equal(staleReasonKey(undefined), "share.stale.unknown");
});

test("sectionLabelKey maps the four known sections, anything else to the unknown label", () => {
  assert.equal(sectionLabelKey("signatures"), "share.sec.signatures");
  assert.equal(sectionLabelKey("traces"), "share.sec.traces");
  assert.equal(sectionLabelKey("validation"), "share.sec.validation");
  assert.equal(sectionLabelKey("window"), "share.sec.window");
  assert.equal(sectionLabelKey("future"), "share.sec.unknown");
  // a prototype name is not a section.
  assert.equal(sectionLabelKey("constructor"), "share.sec.unknown");
});

// --- sha groups, file name, category summary --------------------------------

test("shaGroups splits 64 hex characters into eight groups of eight", () => {
  const groups = shaGroups(SHA);
  assert.equal(groups.length, 8);
  assert.ok(groups.every((g) => g.length === 8));
  assert.equal(groups.join(""), SHA);
  assert.equal(groups[0], "01234567");
  assert.equal(groups[7], "89abcdef");
  // a malformed id is never regrouped into something that looks like a digest.
  assert.deepEqual(shaGroups("abc"), ["abc"]);
  assert.deepEqual(shaGroups(""), [""]);
});

test("exportFileName is powerguesser-profile-v1-<first 8 hex>.json.gz (D-09)", () => {
  assert.equal(
    exportFileName(SHA),
    "powerguesser-profile-v1-01234567.json.gz",
  );
});

test("categorySummary counts automatic, user-set and unknown rows", () => {
  const rows = [
    row({ id: "a", category: "kettle", category_source: "llm" }),
    row({ id: "b", category: "oven", category_source: "user" }),
    row({ id: "c", category: "unknown", category_source: "llm" }),
    row({ id: "d", category: "unknown", category_source: "user" }),
    row({ id: "e", category: "washer", category_source: "llm" }),
  ];
  assert.deepEqual(categorySummary(rows), { auto: 3, user: 2, unknown: 2 });
  assert.deepEqual(categorySummary([]), { auto: 0, user: 0, unknown: 0 });
});

// --- uploadCardState (Phase 17; UI-SPEC S43) -----------------------------------

test("uploadCardState is the server's state: A off, D empty, B renewal, C on", () => {
  // A: no consent record, whatever else the read model says.
  assert.equal(uploadCardState(state()), "off");
  assert.equal(uploadCardState(state({ empty: true })), "off");
  assert.equal(
    uploadCardState(state({ upload: upload({ renewal: ["endpoint"] }) })),
    "off",
    "a renewal list without a consent is not state B",
  );
  // C: a consent and nothing differs. An empty renewal list is C, never B.
  assert.equal(
    uploadCardState(state({ upload: upload({ consent: CONSENT, renewal: [] }) })),
    "on",
  );
  // B: a consent and a non-empty renewal list.
  assert.equal(
    uploadCardState(
      state({ upload: upload({ consent: CONSENT, renewal: ["scope", "text"] }) }),
    ),
    "renewal",
  );
  // D: an empty profile with a consent (status and withdrawal stay reachable).
  assert.equal(
    uploadCardState(state({ empty: true, upload: upload({ consent: CONSENT }) })),
    "empty",
  );
  assert.equal(
    uploadCardState(
      state({ empty: true, upload: upload({ consent: CONSENT, renewal: ["schema"] }) }),
    ),
    "empty",
    "D wins over B: the empty profile shows status and Withdraw only",
  );
});

// --- statusRows and outcomeKey (Phase 17; UI-SPEC S47) --------------------------

const FULL_STATUS: ShareUploadStatus = {
  last_attempt_ms: 1_796_900_000_000,
  last_outcome: "ok",
  last_code: null,
  last_ok_bytes: 118_472,
  last_ok_sha8: "0123abcd",
  failures: 0,
  next_at_ms: 1_797_500_000_000,
};

function rowIds(rows: StatusRow[]): string[] {
  return rows.map((r) => r.id);
}

function rowOf(rows: StatusRow[], id: StatusRow["id"]): StatusRow {
  const found = rows.find((r) => r.id === id);
  assert.ok(found, `row ${id} is present`);
  return found;
}

test("statusRows with no attempt: never, no Last upload, Not scheduled (S47 empty)", () => {
  const rows = statusRows(upload({ consent: CONSENT, status: null }));
  assert.deepEqual(rowIds(rows), ["state", "attempt", "next", "given", "scope", "host", "id"]);
  assert.deepEqual(rowOf(rows, "state").value, {
    kind: "text",
    key: "share.upload.status.state.on",
  });
  assert.deepEqual(rowOf(rows, "attempt").value, {
    kind: "text",
    key: "share.upload.status.never",
  });
  assert.deepEqual(rowOf(rows, "next").value, {
    kind: "text",
    key: "share.upload.status.next.none",
  });
  // A status object with a null attempt time reads the same as no status.
  const noTime = statusRows(
    upload({
      consent: CONSENT,
      status: { ...FULL_STATUS, last_attempt_ms: null, last_ok_bytes: null, last_ok_sha8: null, next_at_ms: null },
    }),
  );
  assert.deepEqual(rowOf(noTime, "attempt").value, {
    kind: "text",
    key: "share.upload.status.never",
  });
  assert.ok(!rowIds(noTime).includes("last"), "no accepted upload, no Last upload row");
});

test("statusRows in the renewal state reads Paused twice (S47, state B)", () => {
  const rows = statusRows(
    upload({ consent: CONSENT, renewal: ["scope"], status: { ...FULL_STATUS } }),
  );
  assert.deepEqual(rowOf(rows, "state").value, {
    kind: "text",
    key: "share.upload.status.state.paused",
  });
  assert.deepEqual(rowOf(rows, "next").value, {
    kind: "text",
    key: "share.upload.status.next.paused",
  });
  // The last outcome stays readable while paused.
  assert.equal(rowOf(rows, "attempt").value.kind, "attempt");
});

test("statusRows populated: nine rows in the S47 order, times, size and short SHA as data", () => {
  const rows = statusRows(
    upload({
      consent: { ...CONSENT, schedule: true },
      status: { ...FULL_STATUS, failures: 2 },
    }),
  );
  assert.deepEqual(rowIds(rows), [
    "state",
    "attempt",
    "last",
    "next",
    "failures",
    "given",
    "scope",
    "host",
    "id",
  ]);
  assert.deepEqual(rowOf(rows, "attempt").value, {
    kind: "attempt",
    ms: 1_796_900_000_000,
    outcome: "share.upload.outcome.ok",
    code: "ok",
  });
  assert.deepEqual(rowOf(rows, "last").value, {
    kind: "last",
    bytes: 118_472,
    sha8: "0123abcd",
  });
  assert.deepEqual(rowOf(rows, "next").value, { kind: "when", ms: 1_797_500_000_000 });
  assert.deepEqual(rowOf(rows, "given").value, { kind: "when", ms: CONSENT.given_at_ms });
  assert.deepEqual(rowOf(rows, "scope").value, {
    kind: "text",
    key: "share.upload.status.scope.off",
  });
  assert.deepEqual(
    rowOf(statusRows(upload({ consent: { ...CONSENT, scope_window: true } })), "scope").value,
    { kind: "text", key: "share.upload.status.scope.on" },
    "the scope row shows the CONSENTED scope",
  );
  assert.deepEqual(rowOf(rows, "host").value, {
    kind: "host",
    host: "collect.example.test",
  });
  assert.deepEqual(rowOf(rows, "id").value, { kind: "id", id8: "a1b2c3d4" });
  // The terms are the UI-SPEC keys, one per row.
  assert.deepEqual(
    rows.map((r) => r.term),
    [
      "share.upload.status.state.term",
      "share.upload.status.attempt.term",
      "share.upload.status.last.term",
      "share.upload.status.next.term",
      "share.upload.status.failures.term",
      "share.upload.status.given.term",
      "share.upload.status.scope.term",
      "share.upload.status.host.term",
      "share.upload.status.id.term",
    ],
  );
});

test("statusRows shows Failed attempts in a row only from 1, as a plain count", () => {
  const base = { consent: CONSENT } as const;
  assert.ok(
    !rowIds(statusRows(upload({ ...base, status: { ...FULL_STATUS, failures: 0 } }))).includes("failures"),
    "0 failures: no row",
  );
  for (const n of [1, 3]) {
    const rows = statusRows(upload({ ...base, status: { ...FULL_STATUS, failures: n } }));
    assert.deepEqual(rowOf(rows, "failures").value, { kind: "count", n });
  }
  // A deferral is not a failure: the server keeps failures at 0 and the row stays out.
  const deferred = statusRows(
    upload({ ...base, status: { ...FULL_STATUS, last_outcome: "deferred", failures: 0 } }),
  );
  assert.ok(!rowIds(deferred).includes("failures"));
});

test("statusRows keeps a missing size or time as data for common.na, never 0", () => {
  const rows = statusRows(
    upload({
      consent: CONSENT,
      status: { ...FULL_STATUS, last_ok_bytes: null },
    }),
  );
  assert.deepEqual(rowOf(rows, "last").value, { kind: "last", bytes: null, sha8: "0123abcd" });
  const noSha = statusRows(
    upload({ consent: CONSENT, status: { ...FULL_STATUS, last_ok_sha8: null } }),
  );
  assert.deepEqual(rowOf(noSha, "last").value, { kind: "last", bytes: 118_472, sha8: null });
  const noHost = statusRows(upload({ consent: CONSENT, endpoint_host: null }));
  assert.deepEqual(rowOf(noHost, "host").value, { kind: "host", host: null });
  // No consent, no consent-derived rows.
  const bare = statusRows(upload({ consent: null }));
  assert.deepEqual(rowIds(bare), ["state", "attempt", "next", "host"]);
});

test("statusRows takes the unknown outcome's code from the server, else the outcome itself", () => {
  const unknown = statusRows(
    upload({ consent: CONSENT, status: { ...FULL_STATUS, last_outcome: "weird", last_code: null } }),
  );
  assert.deepEqual(rowOf(unknown, "attempt").value, {
    kind: "attempt",
    ms: 1_796_900_000_000,
    outcome: "share.upload.outcome.unknown",
    code: "weird",
  });
  const failed = statusRows(
    upload({ consent: CONSENT, status: { ...FULL_STATUS, last_outcome: "failed", last_code: "http_503" } }),
  );
  assert.deepEqual(rowOf(failed, "attempt").value, {
    kind: "attempt",
    ms: 1_796_900_000_000,
    outcome: "share.upload.outcome.failed",
    code: "http_503",
  });
  const missing = statusRows(
    upload({ consent: CONSENT, status: { ...FULL_STATUS, last_outcome: null, last_code: null } }),
  );
  assert.deepEqual(rowOf(missing, "attempt").value, {
    kind: "attempt",
    ms: 1_796_900_000_000,
    outcome: "share.upload.outcome.unknown",
    code: "unknown",
  });
});

test("outcomeKey maps each outcome to its word; deferred follows the schedule flag", () => {
  assert.equal(outcomeKey("ok", false), "share.upload.outcome.ok");
  assert.equal(outcomeKey("skipped_unchanged", true), "share.upload.outcome.skipped_unchanged");
  assert.equal(outcomeKey("failed", false), "share.upload.outcome.failed");
  assert.equal(outcomeKey("deferred", true), "share.upload.outcome.deferred");
  assert.equal(outcomeKey("deferred", false), "share.upload.outcome.deferred_manual");
  assert.equal(outcomeKey("weird", true), "share.upload.outcome.unknown");
  assert.equal(outcomeKey(null, false), "share.upload.outcome.unknown");
  assert.equal(outcomeKey(undefined, false), "share.upload.outcome.unknown");
  // The words differ between the two deferred variants in both languages.
  assert.notEqual(en["share.upload.outcome.deferred"], en["share.upload.outcome.deferred_manual"]);
  assert.notEqual(de["share.upload.outcome.deferred"], de["share.upload.outcome.deferred_manual"]);
});

// --- renewalItems (Phase 17; UI-SPEC S43 state B, D-07) -----------------------------

test("renewalItems maps each code alone to its item key with its params (S43)", () => {
  assert.deepEqual(renewalItems(upload({ endpoint_host: "collect.example.test", renewal: ["endpoint"] }), true), [
    { key: "share.upload.renew.endpoint", params: { host: "collect.example.test" } },
  ]);
  assert.deepEqual(renewalItems(upload({ renewal: ["schema"] }), true), [
    { key: "share.upload.renew.schema", params: {} },
  ]);
  assert.deepEqual(renewalItems(upload({ renewal: ["text"] }), false), [
    { key: "share.upload.renew.text", params: {} },
  ]);
  assert.deepEqual(renewalItems(upload({ renewal: ["scope"] }), true), [
    { key: "share.upload.renew.scope_on", params: {} },
  ]);
  assert.deepEqual(renewalItems(upload({ renewal: ["scope"] }), false), [
    { key: "share.upload.renew.scope_off", params: {} },
  ]);
});

test("renewalItems renders all four in the fixed order whatever the server order (P13 populated)", () => {
  const items = renewalItems(
    upload({ endpoint_host: "h.example.test", renewal: ["scope", "text", "schema", "endpoint"] }),
    false,
  );
  assert.deepEqual(
    items.map((i) => i.key),
    [
      "share.upload.renew.endpoint",
      "share.upload.renew.schema",
      "share.upload.renew.text",
      "share.upload.renew.scope_off",
    ],
  );
});

test("renewalItems keeps an unknown code in place with {code}, after the known ones, in server order (P13 partial)", () => {
  const items = renewalItems(upload({ renewal: ["zebra", "text", "alpha", "text"] }), true);
  assert.deepEqual(items, [
    { key: "share.upload.renew.text", params: {} },
    { key: "share.upload.renew.unknown", params: { code: "zebra" } },
    { key: "share.upload.renew.unknown", params: { code: "alpha" } },
  ]);
  assert.equal(
    renewalItems(upload({ renewal: ["mystery"] }), true).length,
    1,
    "an unknown code alone is never dropped",
  );
});

test("renewalItems: an empty list is empty (not state B), a missing host stays empty for the view's common.na (P13 empty, partial)", () => {
  assert.deepEqual(renewalItems(upload({ renewal: [] }), true), []);
  assert.deepEqual(renewalItems(upload({ endpoint_host: null, renewal: ["endpoint"] }), true), [
    { key: "share.upload.renew.endpoint", params: { host: "" } },
  ]);
});

// --- uploadNowState (Phase 17; UI-SPEC S45) ------------------------------------

/** A consented, non-empty profile with a ready preview that was not uploaded yet. */
function readyOn(over: Partial<ShareState> = {}): ShareState {
  return state({
    build: build(),
    upload: upload({ consent: CONSENT }),
    ...over,
  });
}

function nowOf(s: ShareState, connected = true) {
  return uploadNowState(s, shareViewState(s), connected);
}

test("uploadNowState: absent in state A (no consent) and in state B (renewal)", () => {
  assert.equal(nowOf(state({ build: build() })).rendered, false);
  assert.equal(
    nowOf(
      readyOn({ upload: upload({ consent: CONSENT, renewal: ["endpoint"] }) }),
    ).rendered,
    false,
    "an absent control cannot be pressed past the pause (D-07)",
  );
});

test("uploadNowState: ready and not yet uploaded is enabled with the note and no reason (S45)", () => {
  assert.deepEqual(nowOf(readyOn()), {
    rendered: true,
    enabled: true,
    reasonKey: null,
    noteKey: "share.upload.now.note",
    pending: false,
  });
});

test("uploadNowState: the disabled reason is the first match of empty, none, building, stale, same (S45)", () => {
  const consented = upload({ consent: CONSENT });
  const empty = nowOf(
    state({ empty: true, build: build(), job: RUNNING, stale: "data", upload: consented }),
  );
  assert.equal(empty.rendered, true);
  assert.equal(empty.enabled, false);
  assert.equal(empty.reasonKey, "share.upload.reason.empty", "state D wins over every other reason");
  assert.equal(empty.noteKey, null);

  const none = nowOf(state({ upload: consented }));
  assert.equal(none.enabled, false);
  assert.equal(none.reasonKey, "share.dl.reason.none");

  const building = nowOf(state({ build: build(), job: RUNNING, stale: "data", upload: consented }));
  assert.equal(building.reasonKey, "share.dl.reason.building", "building beats stale");

  const stale = nowOf(
    state({
      build: build(),
      stale: "data",
      upload: upload({ consent: CONSENT, preview_uploaded: true }),
    }),
  );
  assert.equal(stale.reasonKey, "share.dl.reason.stale", "stale beats already uploaded");

  const same = nowOf(readyOn({ upload: upload({ consent: CONSENT, preview_uploaded: true }) }));
  assert.equal(same.enabled, false);
  assert.equal(same.reasonKey, "share.upload.reason.same");
  assert.equal(same.noteKey, null);
});

test("uploadNowState: a running upload job is pending, disabled, with the status line (S45 in flight)", () => {
  const running = nowOf(
    readyOn({ upload: upload({ consent: CONSENT, job: { state: "running" } }) }),
  );
  assert.deepEqual(running, {
    rendered: true,
    enabled: false,
    reasonKey: null,
    noteKey: "share.upload.now.status",
    pending: true,
  });
  // A scheduled upload shows the same in-flight state, whatever the preview says.
  const scheduled = nowOf(
    state({
      stale: "data",
      build: build(),
      upload: upload({ consent: CONSENT, job: { state: "running" } }),
    }),
  );
  assert.equal(scheduled.pending, true);
  assert.equal(scheduled.noteKey, "share.upload.now.status");
});

test("uploadNowState: offline disables the button and leaves the line unchanged (S45)", () => {
  const offline = nowOf(readyOn(), false);
  assert.equal(offline.rendered, true);
  assert.equal(offline.enabled, false);
  assert.equal(offline.noteKey, "share.upload.now.note", "the offline banner explains; the line stays");
  assert.equal(offline.reasonKey, null);
  assert.equal(
    nowOf(readyOn({ upload: upload({ consent: CONSENT, preview_uploaded: true }) }), false).reasonKey,
    "share.upload.reason.same",
  );
});

// --- shouldPollShare, upload job (Phase 17; UI-SPEC S45 flow) -------------------

test("shouldPollShare also polls while an upload job runs, connected and visible", () => {
  const uploading = state({ upload: upload({ consent: CONSENT, job: { state: "running" } }) });
  assert.equal(shouldPollShare(uploading, true, true), true);
  assert.equal(shouldPollShare(uploading, false, true), false, "offline stops the poll");
  assert.equal(shouldPollShare(uploading, true, false), false, "a hidden tab stops the poll");
  assert.equal(shouldPollShare(state({ upload: upload({ consent: CONSENT, job: null }) }), true, true), false);
  assert.equal(
    shouldPollShare(state({ job: RUNNING, upload: upload({ job: { state: "running" } }) }), true, true),
    true,
    "either job keeps it on",
  );
});

// --- uploadOutcomeMessage and uploadRefusalKey (Phase 17; UI-SPEC S45, S50) ------

function status(over: Partial<ShareUploadStatus> = {}): ShareUploadStatus {
  return { ...FULL_STATUS, ...over };
}

test("uploadOutcomeMessage: ok is the done toast with the formatted size and the host", () => {
  assert.deepEqual(
    uploadOutcomeMessage(status({ last_outcome: "ok", last_ok_bytes: 118_472 }), "collect.example.test", "en"),
    {
      kind: "toast",
      key: "toast.upload_done",
      params: { size: formatBytes("en", 118_472), host: "collect.example.test" },
    },
  );
  const noHost = uploadOutcomeMessage(status({ last_outcome: "ok" }), null, "en");
  assert.equal(noHost?.params.host, "n/a", "a missing host prints common.na, never an empty value");
});

test("uploadOutcomeMessage: deferred is the neutral toast, never a banner (Q4)", () => {
  assert.deepEqual(uploadOutcomeMessage(status({ last_outcome: "deferred", last_code: "http_503" }), "h", "en"), {
    kind: "toast",
    key: "toast.upload_deferred",
    params: {},
  });
});

test("uploadOutcomeMessage: a rejection is banner.upload_rejected, every other failure banner.upload_failed (S45, S50)", () => {
  for (const code of ["http_400", "http_413", "http_415", "http_422"]) {
    assert.deepEqual(uploadOutcomeMessage(status({ last_outcome: "failed", last_code: code }), "h", "en"), {
      kind: "banner",
      key: "banner.upload_rejected",
      params: { code },
    });
  }
  for (const code of ["timeout", "connect", "tls", "http_500", "http_403", "weird"]) {
    assert.deepEqual(uploadOutcomeMessage(status({ last_outcome: "failed", last_code: code }), "h", "en"), {
      kind: "banner",
      key: "banner.upload_failed",
      params: { code },
    });
  }
  assert.deepEqual(KNOWN_UPLOAD_REJECT_CODES, ["http_400", "http_413", "http_415", "http_422"]);
  assert.equal(
    uploadOutcomeMessage(status({ last_outcome: "failed", last_code: null }), "h", "en")?.params.code,
    "unknown",
    "a failure with no code still names one",
  );
});

test("uploadOutcomeMessage: skipped_unchanged says nothing, an unknown outcome is never hidden (P18 partial)", () => {
  assert.equal(uploadOutcomeMessage(status({ last_outcome: "skipped_unchanged" }), "h", "en"), null);
  assert.deepEqual(uploadOutcomeMessage(status({ last_outcome: "mystery", last_code: null }), "h", "en"), {
    kind: "banner",
    key: "banner.upload_failed",
    params: { code: "mystery" },
  });
  assert.equal(
    uploadOutcomeMessage(status({ last_outcome: null, last_code: null }), "h", "en")?.key,
    "banner.upload_failed",
  );
});

test("uploadRefusalKey maps the refusal codes and falls back to the failed banner (S50)", () => {
  assert.equal(uploadRefusalKey("stale_build"), "banner.upload_stale");
  assert.equal(uploadRefusalKey("consent_required"), "banner.upload_not_allowed");
  assert.equal(uploadRefusalKey("upload_busy"), "banner.upload_busy");
  assert.equal(uploadRefusalKey("consent_mismatch"), "banner.upload_consent_mismatch");
  assert.equal(uploadRefusalKey("invalid_request"), "banner.upload_failed");
  assert.equal(uploadRefusalKey("never_heard_of_it"), "banner.upload_failed");
  assert.equal(uploadRefusalKey(null), "banner.upload_failed");
  assert.equal(uploadRefusalKey(undefined), "banner.upload_failed");
});

// --- source pins: the pure file stays pure -----------------------------------

test("share-view.ts has no DOM, Lit or I/O imports and no anonymity claim", () => {
  const source = readFileSync(
    new URL("../src/lib/share-view.ts", import.meta.url),
    "utf8",
  );
  assert.ok(!/from\s+["']lit/.test(source), "no Lit import");
  assert.ok(
    !/\bdocument\s*\.|\bwindow\s*\.|\bfetch\s*\(|\bnavigator\b/.test(source),
    "no DOM or I/O",
  );
  assert.ok(!/anonym/i.test(source), "no anonymity wording");
});

// --- uploadAttemptVerdict (Phase 17 review IN-04) -----------------------------

test("uploadAttemptVerdict: waits while a job runs or the press is not yet answered", () => {
  const running = upload({ job: { state: "running" }, status: status({ last_attempt_ms: 5 }) });
  assert.equal(uploadAttemptVerdict({ prevAttemptMs: 1, accepted: true }, running), "wait");
  const idle = upload({ status: status({ last_attempt_ms: 1 }) });
  assert.equal(
    uploadAttemptVerdict({ prevAttemptMs: 1, accepted: false }, idle),
    "wait",
    "a read that may predate the answer must not clear the latch",
  );
});

test("uploadAttemptVerdict: a changed last_attempt_ms with the job gone settles the press", () => {
  const moved = upload({ status: status({ last_attempt_ms: 2 }) });
  assert.equal(uploadAttemptVerdict({ prevAttemptMs: 1, accepted: true }, moved), "settled");
  assert.equal(uploadAttemptVerdict({ prevAttemptMs: null, accepted: true }, moved), "settled");
});

test("uploadAttemptVerdict: an accepted press that recorded nothing is dropped (IN-04)", () => {
  const same = upload({ status: status({ last_attempt_ms: 1 }) });
  assert.equal(uploadAttemptVerdict({ prevAttemptMs: 1, accepted: true }, same), "dropped");
  const never = upload({ status: status({ last_attempt_ms: null }) });
  assert.equal(uploadAttemptVerdict({ prevAttemptMs: null, accepted: true }, never), "dropped");
  assert.equal(uploadAttemptVerdict({ prevAttemptMs: null, accepted: true }, upload()), "dropped", "consent gone: no status");
});
