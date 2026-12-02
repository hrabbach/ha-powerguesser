// `pg-toast`: the single success toast (UI-SPEC Toasts, E8).
//
// One toast at a time: a `role="status" aria-live="polite"` region fixed at the
// bottom, centred on wide and full width minus 32 px (16 px each side) on narrow,
// 16 px above the bottom edge (no safe-area offset; handle_safe_area stays off).
// Surface fill, 1 px divider border, `var(--pg-shadow)`. The text is a Body line
// clamped to 3 lines with an ellipsis; the full result is also visible in the
// list. No action button; instant show and hide (no animation); auto-dismiss
// after 5 s with the timer paused while the toast is hovered or focused and
// resumed only once neither is active. Text only through Lit text bindings
// (D-06, T-10-27).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";

/** The auto-dismiss delay (UI-SPEC Toasts: 5 s). */
export const TOAST_MS = 5000;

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

      .text {
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
    `,
  ];

  private _text: string | null = null;
  private _timer: ReturnType<typeof setTimeout> | null = null;
  private _remaining = TOAST_MS;
  private _startedAt = 0;
  // Hover and focus pause the timer independently: a toast that is both hovered
  // and focused may only restart once NEITHER is active (review !24).
  private _hovered = false;
  private _focused = false;

  /** Show one toast, replacing any current one and (re)starting the 5 s timer.
   *
   *  A replacement toast that appears while the pointer still hovers it (or it
   *  still holds focus) must not start the timer: no new `mouseenter`/`focusin`
   *  fires, so it would auto-dismiss after 5 s with the toast still hovered. The
   *  timer starts only once neither is active; `mouseleave`/`focusout` then
   *  resumes it via `_resume()` (review !24). */
  show(text: string): void {
    this._text = text;
    this._remaining = TOAST_MS;
    if (!this._hovered && !this._focused) {
      this._start();
    }
    this.requestUpdate();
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

  private _dismiss(): void {
    if (this._timer !== null) {
      clearTimeout(this._timer);
      this._timer = null;
    }
    this._remaining = TOAST_MS;
    this._text = null;
    this.requestUpdate();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    if (this._timer !== null) {
      clearTimeout(this._timer);
      this._timer = null;
    }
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
        ${this._text !== null
          ? html`<div class="toast" tabindex="0">
              <span class="text pg-body">${this._text}</span>
            </div>`
          : nothing}
      </div>
    `;
  }
}

if (!customElements.get("pg-toast")) {
  customElements.define("pg-toast", PgToast);
}
