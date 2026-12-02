// `pg-drift`: the device detail's Drift card (UI-SPEC S13, D-16).
//
// Three states distinguished by words, not colour: drift detected (neutral chip
// + the reason by code, and the since-date), no drift with sufficient evidence
// (`drift.none`) and not enough evidence to judge (`drift.insufficient`, never
// "no drift"). The pure `driftView` rule decides which; every string comes from
// the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatDay } from "../lib/format.ts";
import { driftView } from "../lib/devices-view.ts";
import { type DeviceDrift } from "../lib/api.ts";
import "./pg-chip.ts";

export class PgDrift extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    drift: { attribute: false },
  };

  declare lang: Lang;
  declare tz: string;
  declare drift: DeviceDrift;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin: 0 0 8px;
      }

      .heading {
        margin: 0;
      }

      .body {
        margin: 0;
        color: var(--pg-text);
      }

      .since {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  protected render() {
    const lang = this.lang ?? "en";
    const na = t(lang, "common.na");
    const view = driftView(this.drift);
    return html`
      <div class="head">
        <h3 class="heading pg-heading">${t(lang, "drift.heading")}</h3>
        ${view.detected
          ? html`<pg-chip .label=${t(lang, view.chip)}></pg-chip>`
          : nothing}
      </div>
      ${view.detected
        ? html`
            <p class="body pg-body">
              ${view.reasonKey === "drift.reason.unknown"
                ? t(lang, view.reasonKey, { code: view.reasonCode ?? na })
                : t(lang, view.reasonKey)}
            </p>
            ${this.drift.since_ms !== null
              ? html`<p class="since pg-label">
                  ${t(lang, "drift.since", {
                    date: formatDay(this.drift.since_ms, this.tz) ?? na,
                  })}
                </p>`
              : nothing}
          `
        : html`<p class="body pg-body">${t(lang, view.bodyKey)}</p>`}
    `;
  }
}

if (!customElements.get("pg-drift")) {
  customElements.define("pg-drift", PgDrift);
}
