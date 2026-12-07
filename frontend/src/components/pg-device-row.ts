// `pg-device-row`: one confirmed-device row, a full-width button (UI-SPEC S12).
//
// The name (Heading, two-line clamp, `candidate.unnamed` when null), the meta
// line (Label, `--pg-text-2`: the validated energy error, or `dev.row.no_figure`)
// and exactly one validation chip plus the drift and kind chips, in order
// (D-15). The selected row carries `aria-current="true"`, a 4 px inline-start
// accent bar and the `--pg-selected` fill. Clicking dispatches `pg-select`
// (bubbles, composed) with the device uuid. Names are text bindings only (D-06)
// and every string comes from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatDecimal } from "../lib/format.ts";
import { figureKey, validationChip } from "../lib/devices-view.ts";
import { type DeviceRow } from "../lib/api.ts";
import "./pg-chip.ts";

export class PgDeviceRow extends LitElement {
  static properties = {
    lang: { type: String },
    row: { attribute: false },
    selected: { type: Boolean },
  };

  declare lang: Lang;
  declare row: DeviceRow;
  declare selected: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .row {
        position: relative;
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        gap: 4px;
        width: 100%;
        min-height: 64px;
        padding: 8px 16px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: inherit;
        font-family: inherit;
        text-align: start;
        cursor: pointer;
      }

      .row:hover {
        background: var(--pg-hover);
      }

      .row.selected {
        background: var(--pg-selected);
      }

      .row.selected::before {
        content: "";
        position: absolute;
        inset-block: 0;
        inset-inline-start: 0;
        width: 4px;
        background: var(--pg-accent);
        border-start-start-radius: 8px;
        border-end-start-radius: 8px;
      }

      .row:focus-visible {
        outline-offset: -4px;
      }

      .name {
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 4px;
      }
    `,
  ];

  private _meta(lang: Lang): string {
    const key = figureKey(this.row);
    if (key === "dev.row.error") {
      const pct = formatDecimal(lang, this.row.error_pct, 1) ?? t(lang, "common.na");
      return t(lang, "dev.row.error", { pct });
    }
    return t(lang, "dev.row.no_figure");
  }

  private _chips(lang: Lang) {
    const out = [html`<pg-chip .label=${t(lang, validationChip(this.row))}></pg-chip>`];
    // The S27 merge chip sits right after the update chip and never together
    // with it: while a merge proposal is pending the action belongs to the user,
    // so only chip.update_available is shown (UI-SPEC S27 chip precedence).
    if (this.row.merge_pending && !this.row.update_available) {
      out.unshift(
        html`<pg-chip .label=${t(lang, "chip.merge_pending")}></pg-chip>`,
      );
    }
    // The S16 update chip is the first chip of the row, only while a proposal
    // is pending (D-01); the list order itself is untouched.
    if (this.row.update_available) {
      out.unshift(
        html`<pg-chip
          emphasis
          .label=${t(lang, "chip.update_available")}
        ></pg-chip>`,
      );
    }
    if (this.row.drift) {
      out.push(html`<pg-chip .label=${t(lang, "dev.chip.drift")}></pg-chip>`);
    }
    out.push(
      html`<pg-chip
        .label=${t(lang, this.row.kind === "program" ? "kind.program" : "kind.switched")}
      ></pg-chip>`,
    );
    return out;
  }

  private _onClick(): void {
    this.dispatchEvent(
      new CustomEvent("pg-select", {
        detail: this.row.uuid,
        bubbles: true,
        composed: true,
      }),
    );
  }

  protected render() {
    if (!this.row) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    return html`
      <button
        class="row ${this.selected ? "selected" : ""}"
        type="button"
        aria-current=${this.selected ? "true" : nothing}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name ?? t(lang, "candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(lang)}</span>
        <span class="chips">${this._chips(lang)}</span>
      </button>
    `;
  }
}

if (!customElements.get("pg-device-row")) {
  customElements.define("pg-device-row", PgDeviceRow);
}
