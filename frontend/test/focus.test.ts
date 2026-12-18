// node:test suite for `lib/focus.ts`, the shared "focus the deepest tabbable
// control" rule (Phase 22 fix pass; UI-SPEC S71, S78).
//
// These assert the RESULT — which element ends up focused — not that `focus()`
// was called. That distinction is the root cause behind 11df336e and the two
// session-write blockers from 22-UI-REVIEW: every earlier test pinned a focus
// CALL as a source pattern, so a call that was a browser no-op (focusing a
// `pg-button` HOST, or a control inside a disabled fieldset) still passed.
import { test } from "node:test";
import assert from "node:assert/strict";

import {
  STATE_BLOCK_SELECTOR,
  createFocusRequest,
  focusResolved,
  focusStateBlock,
} from "../src/lib/focus.ts";

interface FakeNode {
  focusCount: number;
  focus(): void;
  shadowRoot?: { querySelector(selector: string): FakeNode | null } | null;
}

function fakeNode(inner: FakeNode | null | undefined = undefined): FakeNode {
  const node: FakeNode = {
    focusCount: 0,
    focus() {
      node.focusCount += 1;
    },
  };
  if (inner !== undefined) {
    node.shadowRoot = {
      querySelector: (selector: string) =>
        selector === "button" ? (inner ?? null) : null,
    };
  }
  return node;
}

/** A `FocusRoot` that resolves exactly one selector to `host`. */
function rootFor(selector: string, host: FakeNode | null) {
  return {
    querySelector: (query: string): Element | null =>
      query === selector ? (host as unknown as Element) : null,
  };
}

test("focusResolved focuses the inner <button>, never the untabbable host", () => {
  // The exact shape of `pg-button` / `pg-banner`: the host has no tabindex, so
  // `host.focus()` is a no-op and `document.activeElement` stays on <body>. The
  // resolved element must be the inner control.
  const inner = fakeNode();
  const host = fakeNode(inner);
  const focused = focusResolved(rootFor("pg-button.x", host), "pg-button.x");
  assert.equal(focused, inner as unknown as HTMLElement, "the inner button is the RESULT");
  assert.equal(inner.focusCount, 1, "the inner button received the focus");
  assert.equal(host.focusCount, 0, "the host was NOT focused (that call is a no-op)");
});

test("focusResolved focuses a native control with no shadow root directly", () => {
  // The sessions card's empty-list fallback is the plug `<select>`: no shadow
  // root, so the resolved element is the select itself.
  const select = fakeNode();
  const focused = focusResolved(rootFor("#plug", select), "#plug");
  assert.equal(focused, select as unknown as HTMLElement);
  assert.equal(select.focusCount, 1);
});

test("focusResolved falls back to the host when its shadow root has no inner control", () => {
  const host = fakeNode(null);
  const focused = focusResolved(rootFor("pg-thing", host), "pg-thing");
  assert.equal(focused, host as unknown as HTMLElement);
  assert.equal(host.focusCount, 1, "the host is focused rather than nothing");
});

test("focusResolved returns null and focuses nothing when the selector misses", () => {
  const focused = focusResolved(rootFor("pg-button.x", fakeNode()), "pg-button.other");
  assert.equal(focused, null);
});

test("focusResolved drills through a custom inner selector (the banner action)", () => {
  const action = fakeNode();
  const host: FakeNode = {
    focusCount: 0,
    focus() {
      host.focusCount += 1;
    },
    shadowRoot: {
      querySelector: (selector: string) =>
        selector === "button.action" ? action : null,
    },
  };
  const focused = focusResolved(rootFor(".stale pg-banner", host), ".stale pg-banner", "button.action");
  assert.equal(focused, action as unknown as HTMLElement);
  assert.equal(action.focusCount, 1);
  assert.equal(host.focusCount, 0);
});

// Phase 23 (D-09): a focus request that arrives before a card has loaded, and a
// card without its fields. Both cards use these two functions, so the rule cannot
// drift apart between them.

/** A card whose first read the test controls. */
function fakeCard(initial: "loading" | "ready" | "error" | "not_loaded") {
  const card = {
    state: initial,
    runs: [] as string[],
  };
  const focus = createFocusRequest({
    loading: () => card.state === "loading",
    run: (kind: string) => {
      card.runs.push(`${kind}@${card.state}`);
    },
  });
  return { card, focus };
}

test("a request while loading runs at once and once more after settled()", () => {
  const { card, focus } = fakeCard("loading");
  focus.request("base_url");
  assert.deepEqual(card.runs, ["base_url@loading"], "the placeholder is focused at once");
  card.state = "ready";
  focus.settled();
  assert.deepEqual(card.runs, ["base_url@loading", "base_url@ready"], "then the field");
});

test("the same holds when the first read ended in the error or not-loaded state", () => {
  for (const ended of ["error", "not_loaded"] as const) {
    const { card, focus } = fakeCard("loading");
    focus.request("heading");
    card.state = ended;
    focus.settled();
    assert.deepEqual(card.runs, ["heading@loading", `heading@${ended}`], ended);
  }
});

test("settled() while still loading runs nothing and keeps the request", () => {
  const { card, focus } = fakeCard("loading");
  focus.request("heading");
  focus.settled();
  assert.deepEqual(card.runs, ["heading@loading"], "nothing ran for the settle");
  card.state = "ready";
  focus.settled();
  assert.equal(card.runs.length, 2, "the kept request still runs once the read ended");
});

test("a second settled() runs nothing: a Try again press does not bring the link back", () => {
  const { card, focus } = fakeCard("loading");
  focus.request("heading");
  card.state = "error";
  focus.settled();
  card.state = "loading";
  card.state = "error";
  focus.settled();
  assert.equal(card.runs.length, 2, "the request ran once after the first read only");
});

test("a request on a loaded card runs once and is not remembered", () => {
  const { card, focus } = fakeCard("ready");
  focus.request("base_url");
  focus.settled();
  assert.deepEqual(card.runs, ["base_url@ready"]);
});

test("after drop() nothing runs, and the last of two requests wins", () => {
  const dropped = fakeCard("loading");
  dropped.focus.request("heading");
  dropped.focus.drop();
  dropped.card.state = "ready";
  dropped.focus.settled();
  assert.deepEqual(dropped.card.runs, ["heading@loading"], "drop() forgot the request");

  const two = fakeCard("loading");
  two.focus.request("base_url");
  two.focus.request("grant");
  two.card.state = "ready";
  two.focus.settled();
  assert.deepEqual(
    two.card.runs,
    ["base_url@loading", "grant@loading", "grant@ready"],
    "only the last request is repeated",
  );
});

/** A state block, a placeholder or neither, behind the one selector both cards use. */
interface FakeBlock {
  focusCount: number;
  scrolled: number;
  focus(): void;
  scrollIntoView(options?: unknown): void;
  querySelector(selector: string): unknown;
}

function fakeBlock(button: unknown | null): FakeBlock {
  const block: FakeBlock = {
    focusCount: 0,
    scrolled: 0,
    focus() {
      block.focusCount += 1;
    },
    scrollIntoView() {
      block.scrolled += 1;
    },
    querySelector: (selector: string) => (selector === "pg-button" ? button : null),
  };
  return block;
}

function blockRoot(found: FakeBlock | null) {
  return {
    querySelector: (selector: string): Element | null =>
      selector === STATE_BLOCK_SELECTOR ? (found as unknown as Element) : null,
  };
}

test("focusStateBlock focuses the retry button inside the state block", async () => {
  const inner = fakeNode();
  const button = { ...fakeNode(inner), updateComplete: Promise.resolve(true) };
  const state = fakeBlock(button);
  const result = await focusStateBlock(blockRoot(state));
  assert.equal(result, inner as unknown as HTMLElement, "the inner button is the RESULT");
  assert.equal(inner.focusCount, 1);
  assert.equal(state.focusCount, 0, "the block itself is not focused when a button exists");
  assert.equal(state.scrolled, 1, "the block is scrolled to the start");
});

test("focusStateBlock waits for a button that renders one step after the card", async () => {
  // The inner <button> of a pg-button exists only after its own updateComplete.
  const inner = fakeNode();
  const host = fakeNode();
  const button = {
    ...host,
    shadowRoot: null as FakeNode["shadowRoot"],
    updateComplete: new Promise<boolean>((resolve) => {
      setTimeout(() => {
        button.shadowRoot = { querySelector: (s: string) => (s === "button" ? inner : null) };
        resolve(true);
      }, 5);
    }),
  };
  const result = await focusStateBlock(blockRoot(fakeBlock(button)));
  assert.equal(result, inner as unknown as HTMLElement, "the late inner button is found");
  assert.equal(inner.focusCount, 1);
});

test("focusStateBlock focuses the block itself when it has no button", async () => {
  const state = fakeBlock(null);
  const result = await focusStateBlock(blockRoot(state));
  assert.equal(result, state as unknown as HTMLElement);
  assert.equal(state.focusCount, 1);
});

test("focusStateBlock focuses the loading placeholder when that is all there is", async () => {
  const placeholder = fakeBlock(null);
  const result = await focusStateBlock(blockRoot(placeholder));
  assert.equal(result, placeholder as unknown as HTMLElement);
  assert.equal(placeholder.scrolled, 1);
});

test("focusStateBlock returns null with neither a block nor a placeholder", async () => {
  assert.equal(await focusStateBlock(blockRoot(null)), null);
});
