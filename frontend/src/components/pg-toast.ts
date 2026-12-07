// `pg-toast`: the single success toast (UI-SPEC Toasts, E8; S19 Undo toast).
//
// One toast at a time: a `role="status" aria-live="polite"` region fixed at the
// bottom, centred on wide and full width minus 32 px (16 px each side) on narrow,
// 16 px above the bottom edge (no safe-area offset; handle_safe_area stays off).
// Surface fill, 1 px divider border, `var(--pg-shadow)`. The text is a Body line
// clamped to 3 lines with an ellipsis; the full result is also visible in the
// list. A text-only toast is exactly the Phase 10 shape (5 s, `tabindex="0"` as
// the focus stop). A toast with an action becomes a wrapping flex row holding
// one `pg-button variant="text" focus="inset"` (the Undo button); the button is
// the focus stop and the container drops its `tabindex="0"`. Instant show and
// hide (no animation); the timer is paused while the toast is hovered or focused
// and resumed only once neither is active. Text only through Lit text bindings
// (D-06, T-10-27).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import "./pg-button.ts";

/** The auto-dismiss delay of a text-only toast (UI-SPEC Toasts: 5 s). */
export const TOAST_MS = 5000;

/** The auto-dismiss delay of a toast with an action (UI-SPEC S19: 10 s). */
export const TOAST_ACTION_MS = 10000;

/** One toast action: a label and its click handler (the Undo button). */
export interface ToastAction {
  label: string;
  onAction: () => void;
}

export class PgToast extends LitElement {
  static styles = [
    tokens,
    css`
      :host {
        position: fixed;
        inset-inline: 0;
        bottom: 16px;
        z-index: 1;
        display: block;
        pointer-events: none;
      }

      .live {
        display: flex;
        justify-content: center;
        padding-inline: 16px;
      }

      .toast {
        box-sizing: border-box;
        width: 100%;
        max-width: 640px;
        padding: 12px 16px;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        box-shadow: var(--pg-shadow);
        color: var(--pg-text);
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
        pointer-events: auto;
      }

      /* With an action the toast is a wrapping flex row (UI-SPEC S19). */
      .toast.action {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-end;
        gap: 8px;
        min-height: 44px;
        padding: 4px 8px 4px 16px;
      }

      /* The Undo button never shrinks; when the row wraps it sits at the inline
         end (S19 wrapping rule, review round 2). */
      .toast.action pg-button {
        flex: 0 0 auto;
      }

      .text {
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }

      .toast.action .text {
        flex: 1 1 200px;
        align-self: center;
      }
    `,
  ];

  private _text: string | null = null;
  private _action: ToastAction | null = null;
  private _timer: ReturnType<typeof setTimeout> | null = null;
  private _remaining = TOAST_MS;
  private _startedAt = 0;
  // Hover and focus pause the timer independently: a toast that is both hovered
  // and focused may only restart once NEITHER is active (review !24).
  private _hovered = false;
  private _focused = false;
  // Bumped by every show() and _dismiss(): the deferred updateComplete callback
  // of show() must not start a timer for a toast that was since dismissed or
  // replaced (review round 3, #9).
  private _generation = 0;

  /** Show one toast, replacing any current one and (re)starting its timer.
   *
   *  A replacement toast that appears while the pointer still hovers it (or it
   *  still holds focus) must not start the timer: no new `mouseenter`/`focusin`
   *  fires, so it would auto-dismiss while still hovered (review !24). The timer
   *  starts only once neither is active; `mouseleave`/`focusout` resumes it.
   *
   *  The focus pause is re-derived from the shadow root *after* Lit swaps the DOM
   *  (`updateComplete`): a focused Undo button removed by the replacement may fire
   *  no `focusout`, which would otherwise leave the pause stuck for this and every
   *  later toast. Reading `activeElement` before the swap would still see the old
   *  button. The panel also moves focus to the runs heading before showing
   *  `toast.occ_restored`, so no toast's shadow root still holds the active element
   *  by then. */
  show(text: string, action?: ToastAction, ms?: number): void {
    this._text = text;
    this._action = action ?? null;
    this._remaining = ms ?? (action ? TOAST_ACTION_MS : TOAST_MS);
    this.requestUpdate();
    // Re-derive the focus pause *after* Lit swaps the DOM (review round 2): the
    // replaced toast's focused Undo button is removed and may fire no `focusout`,
    // so reading `activeElement` before the swap can leave `_focused` stuck true
    // and the timer paused for this and every later toast. Resume the timer from
    // the post-render state instead.
    const generation = ++this._generation;
    void this.updateComplete.then(() => {
      // A later show() or a _dismiss() bumped the generation: this callback is
      // stale and must not start a timer for a toast that is gone or replaced
      // (review round 3, #9).
      if (generation !== this._generation) {
        return;
      }
      const active = this.shadowRoot?.activeElement ?? null;
      this._focused = active !== null;
      if (!this._hovered && !this._focused) {
        this._start();
      }
    });
  }

  private _start(): void {
    if (this._timer !== null) {
      clearTimeout(this._timer);
    }
    this._startedAt = Date.now();
    this._timer = setTimeout(() => this._dismiss(), this._remaining);
  }

  private _pause(): void {
    if (this._timer === null) {
      return;
    }
    clearTimeout(this._timer);
    this._timer = null;
    this._remaining = Math.max(0, this._remaining - (Date.now() - this._startedAt));
  }

  private _resume(): void {
    if (
      this._text !== null &&
      this._timer === null &&
      !this._hovered &&
      !this._focused
    ) {
      this._start();
    }
  }

  private _onMouseEnter = (): void => {
    this._hovered = true;
    this._pause();
  };

  private _onMouseLeave = (): void => {
    this._hovered = false;
    this._resume();
  };

  private _onFocusIn = (): void => {
    this._focused = true;
    this._pause();
  };

  private _onFocusOut = (): void => {
    this._focused = false;
    this._resume();
  };

  private _onAction = (): void => {
    const action = this._action;
    // A toast action fires once: hide the toast as soon as it is used, so the
    // Undo button cannot be pressed a second time (the panel's own in-flight
    // guard is the second line of defence; review round 2, #15).
    this._dismiss();
    action?.onAction();
  };

  private _dismiss(): void {
    // Invalidate any in-flight show() updateComplete callback (review round 3, #9).
    this._generation += 1;
    if (this._timer !== null) {
      clearTimeout(this._timer);
      this._timer = null;
    }
    this._remaining = TOAST_MS;
    this._text = null;
    this._action = null;
    this.requestUpdate();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    if (this._timer !== null) {
      clearTimeout(this._timer);
      this._timer = null;
    }
  }

  /** The toast body: the action row, the plain text toast, or nothing.
   *
   *  A single early-return helper keeps `render` free of nested ternaries
   *  (project checklist; review round 2, #21). */
  private _content() {
    if (this._text === null) {
      return nothing;
    }
    if (this._action !== null) {
      return html`<div class="toast action">
        <span class="text pg-body">${this._text}</span>
        <pg-button
          variant="text"
          focus="inset"
          .label=${this._action.label}
          @click=${this._onAction}
        ></pg-button>
      </div>`;
    }
    return html`<div class="toast" tabindex="0">
      <span class="text pg-body">${this._text}</span>
    </div>`;
  }

  protected render() {
    return html`
      <div
        class="live"
        role="status"
        aria-live="polite"
        @mouseenter=${this._onMouseEnter}
        @mouseleave=${this._onMouseLeave}
        @focusin=${this._onFocusIn}
        @focusout=${this._onFocusOut}
      >
        ${this._content()}
      </div>
    `;
  }
}

if (!customElements.get("pg-toast")) {
  customElements.define("pg-toast", PgToast);
}
