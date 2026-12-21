// `pg-banner`: the info / danger banner (UI-SPEC Banners, Layout).
//
// Layout per the UI-SPEC: a 4 px inline-start bar, a 20 px icon, Body text and
// an optional text button, 16 px padding, 8 px radius, flex-wrap so the button
// drops below the text when space is short. The text is either a server code
// composed by the caller, or a formatted string; the element only renders what
// it is handed (D-06: text bindings only). The button dispatches a `pg-action`
// event (bubbles, composed) so the host can react.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import "./pg-icon.ts";

export type BannerVariant = "info" | "danger";

export class PgBanner extends LitElement {
  static properties = {
    variant: { type: String, reflect: true },
    text: { type: String },
    actionLabel: { type: String },
  };

  declare variant: BannerVariant;
  declare text: string;
  declare actionLabel: string;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .banner {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 16px;
        border-radius: 8px;
        background: var(--pg-info-bg);
        border-inline-start: 4px solid var(--pg-accent);
        color: var(--pg-text);
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
      }

      :host([variant="danger"]) .banner {
        background: var(--pg-danger-bg);
        border-inline-start-color: var(--pg-danger);
      }

      .banner pg-icon {
        width: 20px;
        height: 20px;
        flex: 0 0 auto;
        color: var(--pg-accent);
      }

      :host([variant="danger"]) .banner pg-icon {
        color: var(--pg-danger);
      }

      /* With a bare "1 1 auto" a text wider than the rest of the row became its own
         flex line and left the icon alone above it. The max-width caps the text's
         wrap size at the row minus the icon and one gap (20 + 8 px), so a long text
         wraps inside the row beside the icon; a short text and the action button
         wrap exactly as before (the button still drops below when it does not fit). */
      .text {
        flex: 1 1 auto;
        min-width: 0;
        max-width: calc(100% - 28px);
      }

      .action {
        min-height: 44px;
        padding: 0 16px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--pg-accent);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
        transition: background-color 120ms;
      }

      /* The danger banner's action carries the danger colour (like its icon), so
         it meets the UI-SPEC "danger on danger-bg" minimum (4.5) under every HA
         primary; accent-on-danger-bg does not (4.28 at #ff9800). */
      :host([variant="danger"]) .action {
        color: var(--pg-danger);
      }

      .action:hover {
        background: var(--pg-hover);
      }

      @media (prefers-reduced-motion: reduce) {
        .action {
          transition: none;
        }
      }
    `,
  ];

  private _onAction(): void {
    this.dispatchEvent(
      new CustomEvent("pg-action", { bubbles: true, composed: true }),
    );
  }

  protected render() {
    const danger = this.variant === "danger";
    return html`
      <div class="banner" role=${danger ? "alert" : "status"}>
        <pg-icon
          icon=${danger ? "alert-circle-outline" : "information-outline"}
        ></pg-icon>
        <span class="text">${this.text}</span>
        ${this.actionLabel
          ? html`<button class="action" type="button" @click=${this._onAction}>
              ${this.actionLabel}
            </button>`
          : nothing}
      </div>
    `;
  }
}

if (!customElements.get("pg-banner")) {
  customElements.define("pg-banner", PgBanner);
}
