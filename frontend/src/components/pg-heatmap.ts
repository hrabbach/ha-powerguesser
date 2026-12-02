// `pg-heatmap`: the Evidence card's weekday-by-hour heatmap (UI-SPEC S3).
//
// A real `<table>` (aria-label `heat.table_label`, `border-collapse: collapse`,
// `table-layout: fixed`) of 7 x 24 run-count cells, the legend below it. The
// orientation is decided in JS from this element's OWN width by a ResizeObserver
// (UI-SPEC S3): at >= 640 px rows are weekdays (28 px) and columns are hours; at
// < 640 px it transposes (rows are hours, 20 px). Every cell carries a `title`
// and an `aria-label` from `heat.cell.one/.other` and a class per level; the
// count is printed in every non-zero cell. Colours are `--pg-*` tokens only and
// the numerals are text bindings (D-06).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatWeekdays } from "../lib/format.ts";
import {
  cellLevel,
  hourBounds,
  legendRanges,
  maxCount,
  orientation,
  type Heat,
  type LegendRange,
} from "../lib/heatmap.ts";

const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6];
const HOURS = Array.from({ length: 24 }, (_, hour) => hour);

export class PgHeatmap extends LitElement {
  static properties = {
    lang: { type: String },
    heat: { attribute: false },
    _cw: { state: true },
  };

  declare lang: Lang;
  declare heat: Heat;

  private _cw = 0;
  private _observer: ResizeObserver | null = null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .visually-hidden {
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

      table {
        border-collapse: collapse;
        table-layout: fixed;
        width: 100%;
        font-variant-numeric: tabular-nums;
      }

      th,
      td {
        box-sizing: border-box;
        padding: 0;
        border: 1px solid var(--pg-chart-grid);
        text-align: center;
        font-weight: 400;
      }

      th {
        height: 24px;
        color: var(--pg-chart-label);
      }

      th.corner-head,
      th.rowhead {
        width: 40px;
        text-align: left;
        padding-left: 4px;
        overflow: hidden;
      }

      table.by-weekday td {
        height: 28px;
      }

      table.by-hour td {
        height: 20px;
      }

      td.l1 {
        background: var(--pg-heat-1);
        color: var(--pg-text);
      }

      td.l2 {
        background: var(--pg-heat-2);
        color: var(--pg-text);
      }

      td.l3 {
        background: var(--pg-heat-3);
        color: var(--pg-on-accent);
        font-weight: 500;
      }

      .legend {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 8px;
        color: var(--pg-text-2);
      }

      .entry {
        display: inline-flex;
        align-items: center;
        gap: 4px;
      }

      .swatch {
        box-sizing: border-box;
        width: 16px;
        height: 16px;
        border: 1px solid var(--pg-chart-grid);
        background: var(--pg-surface);
      }

      .swatch.l1 {
        background: var(--pg-heat-1);
      }

      .swatch.l2 {
        background: var(--pg-heat-2);
      }

      .swatch.l3 {
        background: var(--pg-heat-3);
      }

      @media (forced-colors: active) {
        th,
        td,
        .swatch {
          border: 1px solid CanvasText;
        }
      }
    `,
  ];

  protected firstUpdated(): void {
    this._observe();
  }

  protected updated(changed: Map<PropertyKey, unknown>): void {
    if (changed.has("heat")) {
      this._measure();
    }
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._observer?.disconnect();
    this._observer = null;
  }

  private _observe(): void {
    if (typeof ResizeObserver === "undefined") {
      this._measure();
      return;
    }
    this._observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect?.width ?? this.clientWidth;
      if (width !== this._cw) {
        this._cw = width;
      }
    });
    this._observer.observe(this);
    this._measure();
  }

  private _measure(): void {
    const width = this.clientWidth;
    if (width > 0 && width !== this._cw) {
      this._cw = width;
    }
  }

  private _cell(lang: Lang, weekday: number, hour: number, count: number, max: number) {
    const level = cellLevel(count, max);
    const [from, to] = hourBounds(hour);
    const day = formatWeekdays(lang, [weekday]);
    const key = count === 1 ? "heat.cell.one" : "heat.cell.other";
    const label = t(lang, key, { day, from, to, n: count });
    return html`<td
      class="l${level}"
      title=${label}
      aria-label=${label}
    >
      ${count > 0 ? count : nothing}
    </td>`;
  }

  private _weekdaysTable(lang: Lang, heat: Heat, max: number) {
    return html`
      <table class="by-weekday" aria-label=${t(lang, "heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${t(lang, "heat.corner")}</span>
            </th>
            ${HOURS.map(
              (hour) => html`<th class="pg-term" scope="col">
                ${String(hour).padStart(2, "0")}
              </th>`,
            )}
          </tr>
        </thead>
        <tbody>
          ${WEEKDAYS.map(
            (weekday) => html`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${formatWeekdays(lang, [weekday])}
                </th>
                ${HOURS.map((hour) =>
                  this._cell(lang, weekday, hour, heat.counts[weekday]?.[hour] ?? 0, max),
                )}
              </tr>
            `,
          )}
        </tbody>
      </table>
    `;
  }

  private _hoursTable(lang: Lang, heat: Heat, max: number) {
    return html`
      <table class="by-hour" aria-label=${t(lang, "heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${t(lang, "heat.corner")}</span>
            </th>
            ${WEEKDAYS.map(
              (weekday) => html`<th class="pg-term" scope="col">
                ${formatWeekdays(lang, [weekday])}
              </th>`,
            )}
          </tr>
        </thead>
        <tbody>
          ${HOURS.map(
            (hour) => html`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${String(hour).padStart(2, "0")}
                </th>
                ${WEEKDAYS.map((weekday) =>
                  this._cell(lang, weekday, hour, heat.counts[weekday]?.[hour] ?? 0, max),
                )}
              </tr>
            `,
          )}
        </tbody>
      </table>
    `;
  }

  private _rangeText(range: LegendRange): string {
    return range.from === range.to ? `${range.from}` : `${range.from}\u2013${range.to}`;
  }

  private _legend(lang: Lang, max: number) {
    return html`
      <div class="legend pg-label">
        <span>${t(lang, "heat.legend")}</span>
        ${legendRanges(max).map(
          (range) => html`<span class="entry">
            <span class="swatch l${range.level}" aria-hidden="true"></span>
            <span>${this._rangeText(range)}</span>
          </span>`,
        )}
      </div>
    `;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const heat = this.heat;
    if (!heat || !Array.isArray(heat.counts)) {
      return nothing;
    }
    const max = maxCount(heat);
    const table =
      orientation(this._cw) === "weekdays"
        ? this._weekdaysTable(lang, heat, max)
        : this._hoursTable(lang, heat, max);
    return html`${table}${this._legend(lang, max)}`;
  }
}

if (!customElements.get("pg-heatmap")) {
  customElements.define("pg-heatmap", PgHeatmap);
}
