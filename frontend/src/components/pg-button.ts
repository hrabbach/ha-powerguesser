// `pg-button`: the shared button (UI-SPEC Buttons).
//
// Variants: `filled` and `filled-danger` (accent/danger fill), `outlined`
// (transparent, control border), `text` (accent label) and `icon` (44 x 44, a
// 24 px pg-icon). All buttons are at least 44 px high, radius 8 px, 16 px inline
// padding and wrap their label (German). A disabled button keeps
// `aria-disabled="true"` and stays focusable; the click is swallowed so the
// pending state cannot act. The label dispatches nothing: the host listens for
// click (or its own event on the wrapping element).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { type IconName } from "./pg-icon.ts";
import "./pg-icon.ts";

export type ButtonVariant = "filled" | "filled-danger" | "outlined" | "text" | "icon";

export class PgButton extends LitElement {
  static properties = {
    variant: { type: String },
    label: { type: String },
    ariaLabel: { attribute: "aria-label", type: String },
    icon: { type: String },
    disabled: { type: Boolean },
    type: { type: String },
  };

  declare variant: ButtonVariant;
  declare label: string;
  declare ariaLabel: string;
  declare icon: IconName;
  declare disabled: boolean;
  declare type: string;

  static styles = [
    tokens,
    css`
      :host {
        display: inline-block;
      }

      .btn {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        min-height: 44px;
        padding-inline: 16px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        font-family: inherit;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        text-align: center;
        cursor: pointer;
        transition: background-color 120ms;
      }

      .text {
        white-space: normal;
      }

      .btn pg-icon {
        width: 20px;
        height: 20px;
        flex: 0 0 auto;
      }

      .btn.filled {
        background: var(--pg-accent);
        color: var(--pg-on-accent);
      }

      .btn.filled-danger {
        background: var(--pg-danger);
        color: var(--pg-on-danger);
      }

      .btn.outlined {
        border-color: var(--pg-control-border);
        color: var(--pg-text);
      }

      .btn.text {
        color: var(--pg-accent);
      }

      .btn.icon {
        width: 44px;
        padding-inline: 0;
        color: var(--pg-text);
      }

      .btn.icon pg-icon {
        width: 24px;
        height: 24px;
      }

      /* The disabled fill beats these on specificity, so exclude it here too, as
         the filled rules below already do (review !24). */
      .btn.outlined:hover:not([aria-disabled="true"]),
      .btn.text:hover:not([aria-disabled="true"]),
      .btn.icon:hover:not([aria-disabled="true"]) {
        background: var(--pg-hover);
      }

      .btn.filled:hover:not([aria-disabled="true"]) {
        background: color-mix(in srgb, var(--pg-text) 8%, var(--pg-accent));
      }

      .btn.filled-danger:hover:not([aria-disabled="true"]) {
        background: color-mix(in srgb, var(--pg-text) 8%, var(--pg-danger));
      }

      .btn[aria-disabled="true"] {
        background: var(--pg-chip);
        color: var(--pg-text-2);
        border-color: transparent;
        cursor: not-allowed;
      }

      @media (prefers-reduced-motion: reduce) {
        .btn {
          transition: none;
        }
      }
    `,
  ];

  private _onClick(event: Event): void {
    if (this.disabled) {
      event.stopImmediatePropagation();
      event.preventDefault();
    }
  }

  protected render() {
    const variant = this.variant ?? "text";
    return html`
      <button
        class="btn ${variant}"
        type=${this.type ?? "button"}
        aria-label=${this.ariaLabel || nothing}
        aria-disabled=${this.disabled ? "true" : nothing}
        @click=${this._onClick}
      >
        ${this.icon ? html`<pg-icon icon=${this.icon}></pg-icon>` : nothing}
        ${this.label ? html`<span class="text">${this.label}</span>` : nothing}
        <slot></slot>
      </button>
    `;
  }
}

if (!customElements.get("pg-button")) {
  customElements.define("pg-button", PgButton);
}
