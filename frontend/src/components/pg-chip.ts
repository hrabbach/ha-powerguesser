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
    emphasis: { type: Boolean },
  };

  declare label: string;
  declare preview: boolean;
  declare emphasis: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: inline-flex;
        min-width: 0;
        max-width: 100%;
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
        overflow-wrap: anywhere;
        text-align: start;
      }

      .chip.preview {
        border-style: dashed;
        border-color: var(--pg-control-border);
      }

      /* The emphasis variant (S16): the default chip's transparent 1 px border
         turns accent, so the box does not change size. */
      .chip.emphasis {
        border-color: var(--pg-accent);
      }

      /* The tokens.ts forced-colors rule comes first in the cascade and loses to
         this component's later .chip border declaration (and the more specific
         .chip.emphasis), so the CanvasText chip border is reasserted here, after
         the component rules, for the default, preview (still dashed) and
         emphasis chips. */
      @media (forced-colors: active) {
        .chip,
        .chip.preview,
        .chip.emphasis {
          border-color: CanvasText;
        }
      }
    `,
  ];

  protected render() {
    // `preview` and `emphasis` are mutually exclusive: an emphasis chip keeps the
    // accent border and never also emits the dashed preview border, whose rule
    // would otherwise fight it in the cascade (review round 3, #17).
    const preview = this.preview && !this.emphasis ? "preview" : "";
    const emphasis = this.emphasis ? "emphasis" : "";
    return html`
      <span class="chip pg-term ${preview} ${emphasis}">${this.label}</span>
    `;
  }
}

if (!customElements.get("pg-chip")) {
  customElements.define("pg-chip", PgChip);
}
