// `pg-chip`: the informational status chip (UI-SPEC Components, Candidate list).
//
// 24 px high, `--pg-chip` fill and `--pg-text` text; the `preview` variant adds
// the dashed 1 px `--pg-control-border` border. Chips are informational, never
// interactive. The text is bound as text (D-06), never as markup.
import { LitElement, css, html } from "lit";

import { tokens } from "../styles/tokens.ts";

export class PgChip extends LitElement {
  static properties = {
    label: { type: String },
    preview: { type: Boolean },
  };

  declare label: string;
  declare preview: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: inline-flex;
      }

      .chip {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        min-height: 24px;
        padding: 0 8px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text);
      }

      .chip.preview {
        border-style: dashed;
        border-color: var(--pg-control-border);
      }
    `,
  ];

  protected render() {
    return html`
      <span class="chip pg-term ${this.preview ? "preview" : ""}">${this.label}</span>
    `;
  }
}

if (!customElements.get("pg-chip")) {
  customElements.define("pg-chip", PgChip);
}
