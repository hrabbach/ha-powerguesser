// The shared "focus the deepest tabbable control" rule (Phase 22 fix pass;
// UI-SPEC S71 "Stale banner", S78 "Selection and focus").
//
// A `pg-button` / `pg-banner` HOST carries no `tabindex` (`pg-button.ts:58-60`,
// `pg-banner.ts:30-32`), so `host.focus()` is a no-op: the browser refuses the
// call and `document.activeElement` stays where it was. That is the exact defect
// 22-UI-REVIEW measured (`sessions-ended-ok` / `sessions-started-ok` left
// `document.activeElement === BODY`) and the one 11df336e fixed by hand in five
// settings cards. The real control is the `<button>` inside the host's shadow
// root.
//
// This rule resolves the host through `root.querySelector`, drills into its
// shadow root for the inner control, focuses it, and RETURNS the element that
// actually received the focus — so a caller, and a test, can assert the RESULT
// (which element is focused) rather than merely that `focus()` was called. That
// distinction is the root cause behind 11df336e and both session-write blockers:
// a test that pins "focus() was called" passes even when the call is a no-op.
//
// A native `<select>` / `<input>` or a `tabindex="-1"` block has no shadow root,
// so it is focused itself (the empty-running-list fallback of the sessions card
// is the plug `<select>`).

/** A focusable node: `focus()` plus, for a shadow host, its shadow root. */
export interface FocusableElement {
  focus(): void;
  shadowRoot?: { querySelector(selector: string): Element | null } | null;
}

/** The root a selector is resolved against (a `ShadowRoot` or an element). */
export interface FocusRoot {
  querySelector(selector: string): Element | null;
}

/** Focus the deepest control `selector` resolves to and return it.
 *
 *  `innerSelector` defaults to `"button"` — the `pg-button` / `pg-banner` inner
 *  control. When the resolved host has a shadow root but no matching inner
 *  control, the host itself is focused (never silently neither). Returns `null`
 *  when `selector` matches nothing. */
export function focusResolved(
  root: FocusRoot,
  selector: string,
  innerSelector = "button",
): HTMLElement | null {
  const host = root.querySelector(selector);
  if (host === null) {
    return null;
  }
  const inner = host.shadowRoot?.querySelector(innerSelector) ?? host;
  const target = inner as HTMLElement;
  target.focus();
  return target;
}

// --- A focus request that arrives before a card has loaded (Phase 23, D-09) -----
//
// A deep link (or a refusal's next action) can ask a settings card for the focus
// while that card's own first read is still open. The card then has no heading and
// no fields yet, only its loading placeholder, and when the read ends the focused
// placeholder leaves the page and the focus falls to the body. The two cards that
// the links name (the LLM endpoint card and the limits card) share this one rule so
// they cannot drift apart: the request runs at once, as before, and once more after
// the first read has ended, whatever it ended in.

/** The caller of `createFocusRequest`: says whether the first read is still open
 *  and does the focusing for one kind of target. */
export interface FocusRequestOptions {
  /** True while the card still waits for its first read. */
  loading: () => boolean;
  /** Focus the card's target of `kind` (it may be asynchronous). */
  run: (kind: string) => unknown;
}

/** The request object one card owns. */
export interface FocusRequest {
  /** Run `kind` at once; remember it only while the card is loading. A later
   *  request replaces an earlier one. */
  request(kind: string): void;
  /** Call after each end of the card's read (ok, refused, thrown): runs the
   *  remembered kind once more, in whatever state the read ended, and forgets it.
   *  Does nothing while the card is still loading or when nothing is remembered. */
  settled(): void;
  /** Forget a remembered kind (the card is leaving the page). */
  drop(): void;
}

export function createFocusRequest(options: FocusRequestOptions): FocusRequest {
  let remembered: string | null = null;
  return {
    request(kind: string): void {
      remembered = options.loading() ? kind : null;
      void options.run(kind);
    },
    settled(): void {
      if (remembered === null || options.loading()) {
        return;
      }
      const kind = remembered;
      remembered = null;
      void options.run(kind);
    },
    drop(): void {
      remembered = null;
    },
  };
}

/** The selector both cards use for what stands in for their body while the first
 *  read is open (`.skeleton`) or has failed (`.state`). */
export const STATE_BLOCK_SELECTOR = ".state, .skeleton";

/** The part of an element `focusStateBlock` needs. */
interface StateBlockElement {
  scrollIntoView(options?: { block: "start" }): void;
  focus(): void;
  querySelector(selector: string): Element | null;
}

/** Focus a card's state block (error or not-loaded) or, without one, its loading
 *  placeholder, and return the element that took the focus.
 *
 *  Scrolls the block to the start of the viewport. Focuses the block's retry
 *  `pg-button` through `focusResolved` after awaiting that button's own
 *  `updateComplete`, because the inner `<button>` is rendered one step after the
 *  card; a block without a button (the not-loaded state, the placeholder) is
 *  focused itself. Returns `null` when the card shows neither. */
export async function focusStateBlock(root: FocusRoot): Promise<HTMLElement | null> {
  const found = root.querySelector(STATE_BLOCK_SELECTOR) as unknown as StateBlockElement | null;
  if (found === null) {
    return null;
  }
  found.scrollIntoView({ block: "start" });
  const retry = found.querySelector("pg-button") as unknown as {
    updateComplete?: Promise<unknown>;
  } | null;
  if (retry === null) {
    (found as unknown as HTMLElement).focus();
    return found as unknown as HTMLElement;
  }
  await retry.updateComplete;
  return focusResolved(found, "pg-button");
}
