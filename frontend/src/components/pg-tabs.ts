// `pg-tabs`: the in-panel tab strip (UI-SPEC S1, S52; D-14, D-36, D-38).
//
// A row directly under the toolbar (not sticky): 48 px high, 1 px divider
// bottom border, no inline padding below 600 px container width (tabs fill the
// width edge to edge) and 24 px padding plus the 1200 px content max from
// 600 px. Below 648 px each tab sizes to its label (flex 1 1 auto, 4 px inline
// padding, min-width 44 px), so the five labels of the Training phase sit whole
// on one 48 px row at 320 px and 360 px in en and de (D-36; measured at 14/500:
// en 229.9 px, de 243.2 px, so de needs 283.2 px with the padding and fits the
// 305 px a 320 px viewport leaves). From 648 px a tab is 120 px minimum with
// 16 px inline padding (five 120 px tabs plus the 48 px strip padding need
// 648 px), so the 600-647 px band keeps the flexible phone layout and five tabs
// never scroll sideways at any width (D-38). `.strip` wraps whole tabs onto a
// second row only when a label set can never fit (the fallback; nothing clips,
// ellipsizes or scrolls). Each tab is a `role="tab"` button: 48 px target,
// 14/500 in both states (no layout jump), a 4 px accent bar at the bottom edge
// when selected, roving tabindex with automatic activation (`nextTab`). The
// active tab lives in this element's `active` property; the root answers
// `pg-tab`.
import { LitElement, css, html } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { nextTab, type TabId } from "../lib/ui-state.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgTabs extends LitElement {
  static properties = {
    lang: { type: String },
    // The ordered tab ids, e.g. ["review", "devices"] (plan 11-05 inserts capture).
    ids: { attribute: false },
    active: { type: String },
    rtl: { type: Boolean },
  };

  declare lang: Lang;
  declare ids: string[];
  declare active: string;
  declare rtl: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
        background: var(--pg-bg);
        border-bottom: 1px solid var(--pg-divider);
      }

      .strip {
        box-sizing: border-box;
        display: flex;
        align-items: stretch;
        /* Fallback for a label set that can never fit: whole tabs move to a
           second 48 px row rather than clipping or scrolling (D-36). */
        flex-wrap: wrap;
        min-height: 48px;
        margin: 0 auto;
        max-width: 1200px;
      }

      @container (min-width: 600px) {
        .strip {
          padding: 0 24px;
        }
      }

      .tab {
        position: relative;
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 48px;
        padding: 0 4px;
        flex: 1 1 auto;
        min-width: 44px;
        border: 0;
        background: transparent;
        color: var(--pg-text-2);
        font-family: inherit;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        text-align: center;
        cursor: pointer;
      }

      /* From 648 px every tab renders at its fixed width; the padding is
         restated because the base rule's padding is now the narrow 4 px. Five
         120 px tabs plus the 48 px strip padding need 648 px, so the 600-647 px
         band keeps the flexible phone layout and five tabs never scroll
         sideways (D-38, extends D-36). */
      @container (min-width: 648px) {
        .tab {
          flex: 0 0 auto;
          min-width: 120px;
          padding: 0 16px;
        }
      }

      .tab:hover {
        background: var(--pg-hover);
      }

      .tab.selected {
        color: var(--pg-text);
      }

      .tab.selected::after {
        content: "";
        position: absolute;
        inset-inline: 0;
        bottom: 0;
        height: 4px;
        background: var(--pg-accent);
      }

      .tab:focus-visible {
        outline-offset: -4px;
      }
    `,
  ];

  private _select(id: string): void {
    this.dispatchEvent(
      new CustomEvent("pg-tab", { detail: id, bubbles: true, composed: true }),
    );
  }

  /** Set by keyboard navigation: the focus move waits for the render pass that
   *  applies the new `active`. The parent answers `pg-tab` in a later async
   *  re-render, so this element's own `updateComplete` fires while the shadow
   *  DOM still shows the previously selected button — focusing it would break
   *  the roving tabindex (it then carries tabindex="-1") (review !26). */
  private _focusActiveOnUpdate = false;

  private _onKeydown(event: KeyboardEvent, current: string): void {
    const next = nextTab(current as TabId, event.key, this.rtl === true);
    if (next === current) {
      return;
    }
    event.preventDefault();
    this._focusActiveOnUpdate = true;
    this._select(next);
  }

  protected updated(changed: Map<PropertyKey, unknown>): void {
    // Automatic activation: move focus to the newly active tab once the render
    // with the new `active` has applied, so the roving tabindex advances with
    // the selection (UI-SPEC S1).
    if (this._focusActiveOnUpdate && changed.has("active")) {
      this._focusActiveOnUpdate = false;
      this._focusActive();
    }
  }

  private _focusActive(): void {
    const el = this.renderRoot.querySelector("button.selected");
    (el as HTMLElement | null)?.focus();
  }

  protected render() {
    const lang = this.lang ?? "en";
    const ids = this.ids ?? [];
    return html`<div class="strip" role="tablist" aria-label=${t(lang, "tab.label")}>
      ${ids.map((id) => {
        const selected = id === this.active;
        return html`<button
          id=${`tab-${id}`}
          class="tab ${selected ? "selected" : ""}"
          role="tab"
          type="button"
          aria-selected=${selected ? "true" : "false"}
          aria-controls=${`panel-${id}`}
          tabindex=${selected ? "0" : "-1"}
          @click=${() => this._select(id)}
          @keydown=${(event: KeyboardEvent) => this._onKeydown(event, id)}
        >${t(lang, `tab.${id}` as StringKey)}</button>`;
      })}
    </div>`;
  }
}

if (!customElements.get("pg-tabs")) {
  customElements.define("pg-tabs", PgTabs);
}
