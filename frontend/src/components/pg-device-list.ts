// `pg-device-list`: the confirmed-device list pane (UI-SPEC S12).
//
// The heading with the count (`dev.heading_count`), the read-only note
// (`dev.note`) and the rows in server order (never re-sorted or filtered). The
// rows live in a `<ul>` of `<li>`, each holding a `pg-device-row` button;
// clicking a row re-emits `pg-select` (bubbles, composed) with the device uuid
// for the panel root.
import { LitElement, css, html } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { type DeviceRow } from "../lib/api.ts";
import "./pg-device-row.ts";

export class PgDeviceList extends LitElement {
  static properties = {
    lang: { type: String },
    rows: { attribute: false },
    total: { type: Number },
    selected: { type: String },
  };

  declare lang: Lang;
  declare rows: DeviceRow[];
  declare total: number;
  declare selected: string | null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .heading {
        margin: 0 0 4px;
        color: var(--pg-text);
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .rows {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
    `,
  ];

  /** Move focus to the row with `uuid`, if it is rendered (UI-SPEC S13 stale). */
  focusRow(uuid: string): void {
    const rows = Array.from(
      this.renderRoot.querySelectorAll("pg-device-row"),
    ) as (HTMLElement & { row?: { uuid: string } })[];
    const target = rows.find((el) => el.row?.uuid === uuid);
    if (!target) {
      return;
    }
    const button = target.shadowRoot?.querySelector("button") ?? target;
    (button as HTMLElement).focus();
  }

  /** Move focus to the list heading (used when the list is now empty). */
  focusHeading(): void {
    this.renderRoot.querySelector<HTMLElement>(".heading")?.focus();
  }

  private _onSelect(event: Event): void {
    event.stopPropagation();
    this.dispatchEvent(
      new CustomEvent("pg-select", {
        detail: (event as CustomEvent<string>).detail,
        bubbles: true,
        composed: true,
      }),
    );
  }

  protected render() {
    const lang = this.lang ?? "en";
    const rows = this.rows ?? [];
    return html`
      <h2 class="heading pg-heading" tabindex="-1">
        ${t(lang, "dev.heading_count", { n: this.total ?? rows.length })}
      </h2>
      <p class="note pg-label">${t(lang, "dev.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${rows.map(
          (row) => html`<li>
            <pg-device-row
              .lang=${lang}
              .row=${row}
              .selected=${row.uuid === this.selected}
            ></pg-device-row>
          </li>`,
        )}
      </ul>
    `;
  }
}

if (!customElements.get("pg-device-list")) {
  customElements.define("pg-device-list", PgDeviceList);
}
