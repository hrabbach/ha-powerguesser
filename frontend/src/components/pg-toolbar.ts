// `pg-toolbar`: the 56 px panel header (UI-SPEC Toolbar, E6).
//
// Same background as the page (never HA's blue header) with a 1 px bottom
// divider. The leading 44 x 44 slot carries the sidebar toggle when
// `showMenuToggle(narrow, hass.dockedSidebar)` is true, or the back arrow in the
// narrow detail view; both are `pg-button.icon`. The title is the brand name,
// one line with ellipsis. The trailing refresh icon button emits `pg-refresh`.
// The sidebar toggle fires the HA-recognised `hass-toggle-menu` event (bubbles,
// composed) so the panel host hands it to the HA shell (RESEARCH Spike).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { resolveLanguage, t } from "../lib/i18n.ts";
import { showMenuToggle } from "../lib/ui-state.ts";
import { type HomeAssistant } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-icon.ts";

export class PgToolbar extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    showBack: { type: Boolean },
    // Per-tab toolbar labels (UI-SPEC Toolbar labels per tab): the root passes
    // `nav.refresh_tab`/`nav.back_devices` on the Devices (and Capture) tab and
    // leaves them unset on Review.
    refreshLabel: { type: String },
    backLabel: { type: String },
  };

  declare hass: HomeAssistant;
  declare narrow: boolean;
  declare showBack: boolean;
  declare refreshLabel?: string;
  declare backLabel?: string;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .toolbar {
        box-sizing: border-box;
        height: 56px;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 0 8px;
        background: var(--pg-bg);
        border-bottom: 1px solid var(--pg-divider);
      }

      .leading,
      .trailing {
        flex: 0 0 auto;
        width: 44px;
        display: flex;
        align-items: center;
      }

      .trailing {
        justify-content: flex-end;
      }

      .title {
        flex: 1 1 auto;
        margin: 0;
        min-width: 0;
        font-size: 20px;
        font-weight: 500;
        line-height: 1.2;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
    `,
  ];

  private _onMenu(): void {
    this.dispatchEvent(
      new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }),
    );
  }

  private _onRefresh(): void {
    this.dispatchEvent(
      new CustomEvent("pg-refresh", { bubbles: true, composed: true }),
    );
  }

  private _onBack(): void {
    this.dispatchEvent(
      new CustomEvent("pg-back", { bubbles: true, composed: true }),
    );
  }

  protected render() {
    const lang = resolveLanguage(this.hass?.language);
    const showMenu = showMenuToggle(this.narrow, this.hass?.dockedSidebar);
    return html`
      <header class="toolbar">
        <div class="leading">
          ${this.showBack
            ? html`<pg-button
                variant="icon"
                icon="arrow-left"
                .ariaLabel=${this.backLabel || t(lang, "nav.back")}
                @click=${this._onBack}
              ></pg-button>`
            : showMenu
              ? html`<pg-button
                  variant="icon"
                  icon="menu"
                  .ariaLabel=${t(lang, "nav.menu")}
                  @click=${this._onMenu}
                ></pg-button>`
              : nothing}
        </div>
        <h1 class="title">${t(lang, "app.title")}</h1>
        <div class="trailing">
          <pg-button
            variant="icon"
            icon="refresh"
            .ariaLabel=${this.refreshLabel || t(lang, "nav.refresh")}
            @click=${this._onRefresh}
          ></pg-button>
        </div>
      </header>
    `;
  }
}

if (!customElements.get("pg-toolbar")) {
  customElements.define("pg-toolbar", PgToolbar);
}
