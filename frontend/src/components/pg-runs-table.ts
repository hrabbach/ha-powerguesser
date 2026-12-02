// `pg-runs-table`: the Evidence card's Recent runs table (UI-SPEC Evidence 2).
//
// A semantic ARIA table (`role` table/row/columnheader/cell) with the columns
// When, Duration, Step, Energy, Source; numbers use tabular figures. Up to five
// rows are shown, `Show all {n}` reveals the rest the server sent (at most 25)
// and `runs.more` closes the block when the true total exceeds the loaded rows.
// Every time is stamped in `hass.config.time_zone`, never the browser's zone.
// The Source cell distinguishes Detected (plain text) from Captured and
// Captured-not-matched (chips). Below 560 px container width each row reflows to
// two lines and nothing scrolls horizontally. Names are text bindings only
// (D-06) and every string comes from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  formatDuration,
  formatEnergyWh,
  formatStep,
  formatWhen,
} from "../lib/format.ts";
import "./pg-button.ts";
import "./pg-chip.ts";

/** One recent run as the server sends it (a detected run, or a captured one). */
export interface Occurrence {
  start_ms?: number | null;
  dur_s?: number | null;
  step_w?: number | null;
  energy_wh?: number | null;
  captured?: boolean;
  detected?: boolean;
}

/** Rows shown before `Show all` is offered (matches the options flow). */
export const SHOWN_ROWS = 5;

export class PgRunsTable extends LitElement {
  static properties = {
    lang: { type: String },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    occurrences: { attribute: false },
    nTotal: { type: Number },
    // `Show all` is per visible candidate: the state is reactive and reset
    // whenever a new candidate's occurrences arrive (review !24).
    _expanded: { state: true },
  };

  declare lang: Lang;
  declare tz: string;
  declare occurrences: Occurrence[];
  declare nTotal: number;

  private _expanded = false;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .heading {
        margin: 0 0 8px;
      }

      .none {
        margin: 0;
        color: var(--pg-text-2);
      }

      .table {
        font-variant-numeric: tabular-nums;
      }

      .rhead,
      .rrow {
        display: grid;
        grid-template-columns: 1.8fr 1fr 1fr 1fr 1.6fr;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .rhead {
        color: var(--pg-text-2);
      }

      .cell {
        min-width: 0;
      }

      .source-text {
        color: var(--pg-text);
      }

      .more {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        margin-top: 8px;
      }

      @container (max-width: 559px) {
        .rhead {
          position: absolute;
          width: 1px;
          height: 1px;
          margin: -1px;
          padding: 0;
          border: 0;
          clip: rect(0 0 0 0);
          clip-path: inset(50%);
          overflow: hidden;
          white-space: nowrap;
        }

        .rrow {
          grid-template-columns: max-content max-content max-content 1fr;
          gap: 4px 8px;
        }

        .rrow .when {
          grid-column: 1 / -1;
          font-weight: 500;
          color: var(--pg-text);
        }

        .rrow .dur::after,
        .rrow .step::after {
          content: " ·";
          color: var(--pg-text-2);
        }

        .rrow .source {
          justify-self: end;
        }
      }
    `,
  ];

  private _source(lang: Lang, occ: Occurrence) {
    if (occ.captured && occ.detected === false) {
      return html`<pg-chip
        .label=${t(lang, "runs.source.captured_unmatched")}
      ></pg-chip>`;
    }
    if (occ.captured) {
      return html`<pg-chip .label=${t(lang, "runs.source.captured")}></pg-chip>`;
    }
    return html`<span class="source-text"
      >${t(lang, "runs.source.detected")}</span
    >`;
  }

  private _onToggle(): void {
    this._expanded = !this._expanded;
  }

  protected willUpdate(changed: Map<PropertyKey, unknown>): void {
    // A different candidate reuses this element: collapse back to the first
    // five rows rather than leaking the previous table's expansion (review !24).
    if (changed.has("occurrences")) {
      this._expanded = false;
    }
  }

  protected render() {
    const lang = this.lang ?? "en";
    const all = this.occurrences ?? [];
    const rows = this._expanded ? all : all.slice(0, SHOWN_ROWS);
    const total = this.nTotal ?? all.length;
    const na = t(lang, "common.na");

    return html`
      <h4 class="heading pg-heading">${t(lang, "runs.heading")}</h4>
      ${all.length === 0
        ? html`<p class="none pg-body">${t(lang, "runs.none")}</p>`
        : html`
            <div class="table" role="table">
              <div class="rhead pg-term" role="row">
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.when")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.duration")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.step")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.energy")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.source")}</span
                >
              </div>
              ${rows.map(
                (occ) => html`
                  <div class="rrow pg-body" role="row">
                    <span class="cell when" role="cell"
                      >${formatWhen(occ.start_ms, this.tz, lang) ?? na}</span
                    >
                    <span class="cell dur" role="cell"
                      >${formatDuration(occ.dur_s) ?? na}</span
                    >
                    <span class="cell step" role="cell"
                      >${formatStep(occ.step_w) ?? na}</span
                    >
                    <span class="cell energy" role="cell"
                      >${formatEnergyWh(lang, occ.energy_wh) ?? na}</span
                    >
                    <span class="cell source" role="cell"
                      >${this._source(lang, occ)}</span
                    >
                  </div>
                `,
              )}
            </div>
            ${all.length > SHOWN_ROWS
              ? html`<pg-button
                  class="toggle"
                  variant="text"
                  .label=${this._expanded
                    ? t(lang, "runs.show_less")
                    : t(lang, "runs.show_all", { n: all.length })}
                  @click=${this._onToggle}
                ></pg-button>`
              : nothing}
            ${total > all.length
              ? html`<p class="more pg-label">
                  ${t(lang, "runs.more", { n: total - all.length })}
                </p>`
              : nothing}
          `}
    `;
  }
}

if (!customElements.get("pg-runs-table")) {
  customElements.define("pg-runs-table", PgRunsTable);
}
