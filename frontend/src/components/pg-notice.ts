// `pg-notice`: the neutral informational note (UI-SPEC S8 pg-notice).
//
// `role="note"`, a 4 px inline-start bar `--pg-control-border`, a 20 px
// `information-outline` icon, Body text, `--pg-chip` fill, 16 px padding and an
// 8 px radius. Never accent or danger: it informs, it never blocks (09 D-11).
import { LitElement, css, html } from "lit";

import { tokens } from "../styles/tokens.ts";
import "./pg-icon.ts";

export class PgNotice extends LitElement {
  static properties = {
    label: { type: String },
  };

  declare label: string;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .notice {
        box-sizing: border-box;
        display: flex;
        align-items: flex-start;
        gap: 12px;
        padding: 16px;
        border-inline-start: 4px solid var(--pg-control-border);
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text);
      }

      /* The text span takes the notice's free width so slotted block content
         (the S61 figures table) can use it; single-line notices look the same. */
      .notice > span {
        flex: 1 1 auto;
        min-width: 0;
      }

      pg-icon {
        flex: 0 0 auto;
        width: 20px;
        height: 20px;
      }
    `,
  ];

  protected render() {
    // `label` is the single-line default; slotted light-DOM children let a
    // caller render a multi-line notice (the S30 outcome) with its own type
    // roles. A caller that sets only `label` renders exactly as before.
    return html`<div class="notice" role="note">
      <pg-icon icon="information-outline"></pg-icon>
      <span class="pg-body">${this.label}<slot></slot></span>
    </div>`;
  }
}

if (!customElements.get("pg-notice")) {
  customElements.define("pg-notice", PgNotice);
}
