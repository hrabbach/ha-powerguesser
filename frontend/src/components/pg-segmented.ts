// `pg-segmented`: the two-value switch (UI-SPEC S2, Components).
//
// 44 px segments; the selected one is filled `--pg-selected` with a 1 px accent
// border and a 1 px accent inset ring (2 px effective border) and a 500 label
// weight, so the selected state never relies on colour alone (UI-SPEC Encodings).
// The buttons stay 44 px high and wrap their (German) labels. No transition: a
// tab or segment change must not flash. Emits `pg-change` with the new value.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";

/** One segment: its value and its already-resolved label. */
export interface SegmentOption {
  value: string;
  label: string;
}

export class PgSegmented extends LitElement {
  static properties = {
    options: { attribute: false },
    value: { type: String },
    ariaLabel: { attribute: "aria-label", type: String },
    disabled: { type: Boolean },
    full: { type: Boolean, reflect: true },
  };

  declare options: SegmentOption[];
  declare value: string;
  declare ariaLabel: string;
  declare disabled: boolean;
  /** Full-width equal segments (the narrow range-control layout, S9). */
  declare full: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .group {
        box-sizing: border-box;
        display: inline-flex;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        overflow: hidden;
      }

      button {
        box-sizing: border-box;
        min-height: 44px;
        min-width: 64px;
        padding-inline: 16px;
        border: 0;
        border-inline-start: 1px solid var(--pg-control-border);
        background: transparent;
        color: var(--pg-text);
        font-family: inherit;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        cursor: pointer;
      }

      button:first-child {
        border-inline-start: 0;
      }

      button[aria-pressed="true"] {
        background: var(--pg-selected);
        border: 1px solid var(--pg-accent);
        box-shadow: inset 0 0 0 1px var(--pg-accent);
      }

      button[aria-disabled="true"] {
        color: var(--pg-text-2);
        cursor: not-allowed;
      }

      /* Full mode (S9 narrow): the group fills the row and the segments share
         it equally — 4 equal segments of 73.5 px at 294 px content. Equal grid
         tracks keep the segments pixel-equal whatever their borders are. */
      :host([full]) {
        width: 100%;
      }

      :host([full]) .group {
        display: grid;
        grid-auto-flow: column;
        grid-auto-columns: 1fr;
        width: 100%;
      }

      :host([full]) button {
        min-width: 0;
      }
    `,
  ];

  private _onSelect(value: string): void {
    if (this.disabled || value === this.value) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-change", {
        detail: value,
        bubbles: true,
        composed: true,
      }),
    );
  }

  protected render() {
    return html`<div
      class="group"
      role="group"
      aria-label=${this.ariaLabel || nothing}
    >
      ${(this.options ?? []).map(
        (option) => html`<button
          type="button"
          aria-pressed=${option.value === this.value ? "true" : "false"}
          aria-disabled=${this.disabled ? "true" : nothing}
          @click=${() => this._onSelect(option.value)}
        >
          ${option.label}
        </button>`,
      )}
    </div>`;
  }
}

if (!customElements.get("pg-segmented")) {
  customElements.define("pg-segmented", PgSegmented);
}
