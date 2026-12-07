// `pg-merge-pending-card`: the S27 "Merge in progress" card (D-01, D-07).
//
// A standard card in the device detail's proposal slot, rendered while the
// device carries a pending-merge marker and no merge proposal yet. It is a
// state, not a loader: no spinner and no placeholder. Content: the heading, the
// body, the pending candidate names from the marker snapshot (never the live
// Review list) and the outcome hint, then the one "Check again" text button that
// re-reads the device once (no polling) and never moves focus. Every name is a
// text binding, bidi-isolated (D-06, T-14-19).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import "./pg-button.ts";

export class PgMergePendingCard extends LitElement {
  static properties = {
    lang: { type: String },
    // The pending candidate names from the marker snapshot (D-07).
    names: { attribute: false },
    // Offline: Check again stays focusable but reads aria-disabled (S27).
    disabled: { type: Boolean },
  };

  declare lang: Lang;
  declare names: string[];
  declare disabled: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .heading {
        margin: 0;
      }

      .body {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .names {
        list-style: none;
        margin: 8px 0 0;
        padding: 0;
      }

      .names li {
        padding: 4px 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .hint {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        margin-top: 16px;
      }
    `,
  ];

  /** Re-read the device once (the panel owns the read; a re-read never moves
   *  focus, UI-SPEC Selection and focus). */
  private _onCheck = (): void => {
    this.dispatchEvent(
      new CustomEvent("pg-check", { bubbles: true, composed: true }),
    );
  };

  protected render() {
    const lang = this.lang ?? "en";
    const names = this.names ?? [];
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "mrg.pend.heading")}</h3>
      <p class="body pg-body">${t(lang, "mrg.pend.body")}</p>
      ${names.length > 0
        ? html`<ul class="names" aria-label=${t(lang, "mrg.pend.list_label")}>
            ${names.map(
              (name) => html`<li class="pg-body"
                >${name || t(lang, "candidate.unnamed")}</li
              >`,
            )}
          </ul>`
        : nothing}
      <p class="hint pg-label">${t(lang, "mrg.pend.outcome_hint")}</p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${t(lang, "evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${this._onCheck}
        ></pg-button>
      </div>
    </section>`;
  }
}

if (!customElements.get("pg-merge-pending-card")) {
  customElements.define("pg-merge-pending-card", PgMergePendingCard);
}
