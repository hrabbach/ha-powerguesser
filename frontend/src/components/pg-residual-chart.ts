// `pg-residual-chart`: the S9 residual power chart (UI-SPEC S9, D-07).
//
// The unexplained power over one of four ranges with earlier/later paging over
// the 90-day buffer. The series is a neutral line (`--pg-chart-b`: accent in this
// chart means interaction); a gap breaks the line and fills the plot with the dot
// pattern; the x axis is an absolute HA-zone wall-clock tick plan. At 24 h and
// 7 d drawing is off (`drawEnabled`): the plot cursor is `zoom-in` and a tap
// zooms to a 6 h view centred there. Every dynamic SVG child is built with the
// `svg` tagged template (the 11-01 namespace lesson). Nothing is animated.
import { LitElement, css, html, nothing, svg } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  RESIDUAL_MARGIN,
  absoluteTracePoints,
  absoluteX,
  dayLineMask,
  drawEnabled,
  earlierEnabled,
  gapBands,
  isTap,
  laterEnabled,
  linePath,
  residualPlotSize,
  residualTicks,
  yDomain,
  yTicks,
  zoomEnd,
  type PixelPoint,
} from "../lib/chart.ts";
import { formatAxisDay, formatClockSec, formatRange, formatWhen } from "../lib/format.ts";
import type { ResidualAnswer } from "../lib/api.ts";
import type { Draft } from "../lib/window-select.ts";
import "./pg-segmented.ts";
import "./pg-icon.ts";
import "./pg-notice.ts";
import "./pg-button.ts";
import "./pg-window-select.ts";

const RANGE_LABELS: { value: string; label: string }[] = [
  { value: "3600", label: "1 h" },
  { value: "21600", label: "6 h" },
  { value: "86400", label: "24 h" },
  { value: "604800", label: "7 d" },
];
const STALE_MS = 10 * 60_000;

let _uidSeq = 0;

export class PgResidualChart extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    rangeS: { type: Number },
    answer: { attribute: false },
    loading: { type: Boolean },
    error: { type: String },
    draft: { attribute: false },
    snapped: { attribute: false },
    previewReason: { type: String },
    previewPending: { type: Boolean },
    previewError: { type: String },
    previewErrorCode: { type: String },
  };

  declare lang: Lang;
  declare tz: string;
  declare rangeS: number;
  declare answer: ResidualAnswer | null;
  declare loading: boolean;
  declare error: string | null;
  declare draft: Draft | null;
  declare snapped: { rise_ms: number | null; fall_ms: number | null } | null;
  declare previewReason: string | null;
  declare previewPending: boolean;
  declare previewError: string | null;
  declare previewErrorCode: string | null;

  private _w = 0;
  private _ro: ResizeObserver | null = null;
  private readonly _uid = `pg-resi-gap-${(_uidSeq += 1)}`;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      h3 {
        margin: 0 0 8px;
      }

      .intro {
        margin: 0 0 16px;
        color: var(--pg-text-2);
      }

      .controls {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
        margin-bottom: 12px;
      }

      .pager {
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }

      .page-button {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 44px;
        height: 44px;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        cursor: pointer;
      }

      .page-button[aria-disabled="true"] {
        color: var(--pg-text-2);
        cursor: not-allowed;
      }

      .readout {
        min-width: 8ch;
        text-align: center;
        color: var(--pg-text);
      }

      figure {
        margin: 0;
        display: block;
        position: relative;
      }

      figure svg {
        display: block;
        width: 100%;
        /* The y unit sits 4 px above the plot top, slightly above the viewBox. */
        overflow: visible;
      }

      .plot.zoom {
        cursor: zoom-in;
      }

      .gridline {
        stroke: var(--pg-chart-grid);
        stroke-width: 1;
      }

      .axis {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .series {
        fill: none;
        stroke: var(--pg-chart-b);
        stroke-width: 1.5;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      .snapped {
        stroke: var(--pg-text);
        stroke-width: 2;
      }

      text {
        fill: var(--pg-chart-label);
        font-size: 12px;
        font-weight: 400;
      }

      .chart-box {
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text-2);
      }

      .chart-box.tall {
        height: 240px;
      }

      .chart-box.short {
        height: 200px;
      }

      .legend {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin: 8px 0 0;
        color: var(--pg-chart-label);
      }

      .legend .item {
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }

      .legend .line-sample,
      .legend .draft-sample {
        display: block;
        flex: 0 0 auto;
        width: 24px;
        height: 8px;
      }

      .legend .gap-sample {
        width: 16px;
        height: 16px;
        box-sizing: border-box;
        border: 1px solid var(--pg-chart-axis);
        background-image: radial-gradient(var(--pg-chart-hatch) 1px, transparent 1px);
        background-size: 4px 4px;
      }

      .footer {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .retry {
        margin-top: 8px;
      }

      .wrap {
        overflow-wrap: anywhere;
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    if (typeof ResizeObserver !== "undefined") {
      this._ro = new ResizeObserver(() => this._measure());
    }
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._ro?.disconnect();
    this._ro = null;
  }

  protected firstUpdated(): void {
    this._observe();
    this._measure();
  }

  protected updated(): void {
    this._observe();
    this._measure();
  }

  private _observe(): void {
    if (this._ro) {
      this._ro.observe(this);
    }
  }

  private _measure(): void {
    // The host is a full-width block of the card, so its width is the card's
    // content width in every state (loading box, error, empty and figure all
    // share it) — the narrow/wide decision never depends on the chart existing.
    const width = Math.round(this.getBoundingClientRect().width);
    if (width !== this._w) {
      this._w = width;
      this.requestUpdate();
    }
  }

  /** Narrow content (< 540 px): the range control goes full width (S9). */
  private get _narrow(): boolean {
    return this._w > 0 && this._w < 540;
  }

  private _emit(name: string, detail: unknown): void {
    this.dispatchEvent(new CustomEvent(name, { detail, bubbles: true, composed: true }));
  }

  private get _hasData(): boolean {
    const trace = this.answer?.trace;
    if (trace === null || trace === undefined) {
      return false;
    }
    return trace.w.some((value) => value !== null);
  }

  private _onSegment = (event: Event): void => {
    const value = Number((event as CustomEvent<string>).detail);
    if (Number.isFinite(value) && value !== this.rangeS) {
      this._emit("pg-range", value);
    }
  };

  private _onEarlier = (): void => {
    const answer = this.answer;
    if (answer === null) {
      return;
    }
    this._emit("pg-page", answer.start_ms);
  };

  private _onLater = (): void => {
    const answer = this.answer;
    if (answer === null) {
      return;
    }
    this._emit("pg-page", answer.end_ms + this.rangeS * 1000);
  };

  private _onRetry = (): void => {
    this._emit("pg-residual-retry", null);
  };

  /** A tap on the plot at 24 h / 7 d zooms to a 6 h view centred there (D-07). */
  private _onPlotPointerUp = (event: PointerEvent): void => {
    if (drawEnabled(this.rangeS)) {
      return;
    }
    const answer = this.answer;
    if (answer === null) {
      return;
    }
    const dx = event.clientX - this._downX;
    const dy = event.clientY - this._downY;
    if (!isTap(dx, dy)) {
      return;
    }
    const plot = residualPlotSize(this._w);
    const rect = (event.currentTarget as SVGElement).getBoundingClientRect();
    const px = event.clientX - rect.left - RESIDUAL_MARGIN.left;
    const frac = plot.w > 0 ? Math.min(1, Math.max(0, px / plot.w)) : 0;
    const tappedMs = answer.start_ms + frac * (answer.end_ms - answer.start_ms);
    const end = zoomEnd(
      tappedMs,
      answer.buffer_start_ms,
      Math.max(answer.end_ms, Date.now()),
    );
    this._emit("pg-zoom", end);
  };

  private _downX = 0;
  private _downY = 0;

  private _onPlotPointerDown = (event: PointerEvent): void => {
    this._downX = event.clientX;
    this._downY = event.clientY;
  };

  private _yOfFactory(lo: number, hi: number, plotH: number): (w: number) => number {
    const y0 = RESIDUAL_MARGIN.top;
    return (w: number): number =>
      y0 + plotH - ((w - lo) / (hi - lo)) * plotH;
  }

  private _chart() {
    const lang = this.lang ?? "en";
    const tz = this.tz ?? "UTC";
    const answer = this.answer;
    if (answer === null) {
      return nothing;
    }
    const trace = answer.trace;
    if (trace === null) {
      return nothing;
    }
    const w = Math.max(1, this._w);
    const plot = residualPlotSize(w);
    const outerH = w >= 540 ? 240 : 200;
    const x0 = RESIDUAL_MARGIN.left;
    const y0 = RESIDUAL_MARGIN.top;
    const from = answer.start_ms;
    const to = answer.end_ms;
    const span = Math.max(1, to - from);
    const domain = yDomain(trace.min_w ?? 0, trace.max_w ?? 1);
    const intervals = w >= 540 ? 4 : 3;
    const xOf = (ms: number): number => x0 + absoluteX(ms, from, to, plot.w);
    const yOf = this._yOfFactory(domain.lo, domain.hi, plot.h);

    const absPoints = absoluteTracePoints(trace);
    const points: PixelPoint[] = absPoints.map((p) =>
      p.w === null ? null : { x: xOf(p.t), y: yOf(p.w) },
    );
    const path = linePath(points);
    const rel = absPoints.map((p) => ({ t: p.t - from, w: p.w }));
    const bands = gapBands(rel, span, plot.w);
    const yValues = yTicks(domain.hi, intervals, domain.lo);
    const ticks = residualTicks(to, this.rangeS, plot.w, tz);
    const dayMask = dayLineMask(ticks, tz, span, plot.w);
    const isDayRange = this.rangeS === 604800;
    const zoomable = !drawEnabled(this.rangeS);

    return html`
      <figure>
        <svg
          width=${w}
          height=${outerH}
          viewBox="0 0 ${w} ${outerH}"
          role="img"
          aria-label=${this._ariaLabel(lang)}
          class=${zoomable ? "plot zoom" : "plot"}
          @pointerdown=${this._onPlotPointerDown}
          @pointerup=${this._onPlotPointerUp}
        >
          <defs>
            <pattern id=${this._uid} width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.5" fill="var(--pg-chart-hatch)"></circle>
            </pattern>
          </defs>
          ${yValues.map(
            (value) => svg`<line
              class="gridline"
              x1=${x0}
              y1=${yOf(value)}
              x2=${x0 + plot.w}
              y2=${yOf(value)}
              vector-effect="non-scaling-stroke"
            ></line>`,
          )}
          ${bands.map(
            (band) => svg`<rect
              x=${x0 + band.x}
              y=${y0}
              width=${band.w}
              height=${plot.h}
              fill=${`url(#${this._uid})`}
            ></rect>`,
          )}
          ${path
            ? svg`<path class="series" d=${path} vector-effect="non-scaling-stroke"></path>`
            : nothing}
          ${this._snappedLines(from, to, xOf, y0, plot.h)}
          ${svg`<line class="axis" x1=${x0} y1=${yOf(0)} x2=${x0 + plot.w} y2=${yOf(0)} vector-effect="non-scaling-stroke"></line>`}
          ${svg`<line class="axis" x1=${x0} y1=${y0} x2=${x0} y2=${y0 + plot.h} vector-effect="non-scaling-stroke"></line>`}
          ${svg`<text x=${x0 - 8} y=${y0 - 6} text-anchor="end">${t(lang, "chart.unit")}</text>`}
          ${yValues.map(
            (value) => svg`<text x=${x0 - 8} y=${yOf(value) + 4} text-anchor="end"
              >${Math.round(value)}</text
            >`,
          )}
          ${ticks.map((tick, i) => {
            const x = xOf(tick);
            const day = dayMask[i] ? formatAxisDay(tick, tz, lang) : null;
            const label = isDayRange
              ? (day ?? "")
              : (formatClockSec(tick, tz)?.slice(0, 5) ?? "");
            return svg`<g>
              <line
                class="tick"
                x1=${x}
                y1=${yOf(0)}
                x2=${x}
                y2=${yOf(0) + 4}
                stroke="var(--pg-chart-axis)"
                stroke-width="1"
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${x} y=${y0 + plot.h + 16} text-anchor="middle">${label}</text>
              ${!isDayRange && day
                ? svg`<text x=${x} y=${y0 + plot.h + 28} text-anchor="middle">${day}</text>`
                : nothing}
            </g>`;
          })}
        </svg>
        <pg-window-select
          .lang=${lang}
          .tz=${tz}
          .rangeS=${this.rangeS}
          .wide=${w >= 540}
          .viewFrom=${from}
          .viewTo=${to}
          .bufferStartMs=${answer.buffer_start_ms}
          .draft=${this.draft}
          .swapping=${this.loading}
          .previewReason=${this.previewReason}
          .previewPending=${this.previewPending}
          .previewError=${this.previewError}
          .previewErrorCode=${this.previewErrorCode}
        ></pg-window-select>
      </figure>
    `;
  }

  private _ariaLabel(lang: Lang): string {
    const answer = this.answer;
    if (answer === null) {
      return "";
    }
    const from = formatClockSec(answer.start_ms, this.tz) ?? "";
    const to = formatClockSec(answer.end_ms, this.tz) ?? "";
    const min = answer.trace?.min_w ?? 0;
    const max = answer.trace?.max_w ?? 0;
    let label = t(lang, "chart.residual_summary", {
      from,
      to,
      min: Math.round(min),
      max: Math.round(max),
    });
    const gaps = answer.trace?.gaps ?? 0;
    if (gaps === 1) {
      label += " " + t(lang, "chart.residual_gaps.one");
    } else if (gaps > 1) {
      label += " " + t(lang, "chart.residual_gaps.other", { n: gaps });
    }
    return label;
  }

  private _legend(lang: Lang) {
    const gaps = this.answer?.trace?.gaps ?? 0;
    return html`<div class="legend pg-label">
      <span class="item"
        ><svg
          class="line-sample"
          width="24"
          height="8"
          viewBox="0 0 24 8"
          aria-hidden="true"
          focusable="false"
        >
          <line
            x1="0"
            y1="4"
            x2="24"
            y2="4"
            stroke="var(--pg-chart-b)"
            stroke-width="2"
            vector-effect="non-scaling-stroke"
          ></line>
        </svg>${t(lang, "chart.residual_name")}</span
      >
      ${gaps > 0
        ? html`<span class="item"
            ><span class="gap-sample"></span>${t(lang, "chart.gap_legend")}</span
          >`
        : nothing}
      ${this.draft !== null
        ? html`<span class="item"
            ><svg
              class="draft-sample"
              width="24"
              height="8"
              viewBox="0 0 24 8"
              aria-hidden="true"
              focusable="false"
            >
              <rect
                x="1"
                y="1"
                width="22"
                height="6"
                fill="var(--pg-accent)"
                fill-opacity="var(--pg-chart-band-opacity)"
                stroke="var(--pg-accent)"
                stroke-width="2"
                stroke-dasharray="4 4"
              ></rect>
            </svg>${t(lang, "win.legend_draft")}</span
          >`
        : nothing}
    </div>`;
  }

  private _footer(lang: Lang) {
    const answer = this.answer;
    if (answer === null) {
      return nothing;
    }
    const loaded = formatClockSec(answer.loaded_at_ms, this.tz);
    return html`<p class="footer pg-label">
      ${t(lang, "chart.loaded_at", { time: loaded ?? "" })} ·
      ${t(lang, "win.tz", { tz: this.tz })}
    </p>`;
  }

  private _controls(lang: Lang) {
    const answer = this.answer;
    const now = Date.now();
    const canEarlier =
      answer !== null && earlierEnabled(answer.start_ms, answer.buffer_start_ms);
    const canLater = answer !== null && laterEnabled(answer.end_ms, now);
    const readout =
      answer !== null ? (formatRange(answer.start_ms, answer.end_ms, this.tz, lang) ?? "") : "";
    const atBufferStart =
      answer !== null &&
      answer.buffer_start_ms !== null &&
      !earlierEnabled(answer.start_ms, answer.buffer_start_ms);
    return html`
      <div class="controls">
        <pg-segmented
          .options=${RANGE_LABELS}
          .value=${String(this.rangeS)}
          .ariaLabel=${t(lang, "win.range_label")}
          ?full=${this._narrow}
          @pg-change=${this._onSegment}
        ></pg-segmented>
        <div class="pager">
          <button
            class="page-button"
            type="button"
            aria-label=${t(lang, "win.earlier")}
            aria-disabled=${canEarlier ? nothing : "true"}
            ?disabled=${!canEarlier}
            @click=${this._onEarlier}
          >
            <pg-icon icon="chevron-left"></pg-icon>
          </button>
          <span class="readout pg-label wrap">${readout}</span>
          <button
            class="page-button"
            type="button"
            aria-label=${t(lang, "win.later")}
            aria-disabled=${canLater ? nothing : "true"}
            ?disabled=${!canLater}
            @click=${this._onLater}
          >
            <pg-icon icon="chevron-right"></pg-icon>
          </button>
        </div>
      </div>
      ${atBufferStart
        ? html`<p class="pg-label" role="status">
            ${t(lang, "win.buffer_start", {
              when: formatWhen(answer.buffer_start_ms, this.tz, lang) ?? "",
            })}
          </p>`
        : nothing}
    `;
  }

  private _staleNotice(lang: Lang) {
    const answer = this.answer;
    if (
      answer === null ||
      answer.newest_ms === null ||
      answer.loaded_at_ms - answer.newest_ms <= STALE_MS
    ) {
      return nothing;
    }
    return html`<pg-notice
      .label=${t(lang, "chart.stale_buffer", {
        when: formatWhen(answer.newest_ms, this.tz, lang) ?? "",
      })}
    ></pg-notice>`;
  }

  /** The preview's snapped rise/fall as solid `--pg-text` lines beside the dashed
   *  draft (S8 preview: the snapped markers appear on the residual chart). */
  private _snappedLines(
    from: number,
    to: number,
    xOf: (ms: number) => number,
    y0: number,
    h: number,
  ): unknown {
    const snapped = this.snapped;
    if (snapped === null) {
      return nothing;
    }
    const xs: number[] = [];
    for (const ms of [snapped.rise_ms, snapped.fall_ms]) {
      if (ms !== null && ms >= from && ms <= to) {
        xs.push(xOf(ms));
      }
    }
    if (xs.length === 0) {
      return nothing;
    }
    return xs.map(
      (x) =>
        svg`<line
          class="snapped"
          x1=${x}
          y1=${y0}
          x2=${x}
          y2=${y0 + h}
          vector-effect="non-scaling-stroke"
        ></line>`,
    );
  }

  protected render() {
    const lang = this.lang ?? "en";
    const firstLoad = this.answer === null && this.loading;
    const boxClass = `chart-box ${this._w >= 540 ? "tall" : "short"}`;
    return html`<section class="card">
      <h3 class="pg-heading">${t(lang, "win.heading")}</h3>
      <p class="intro pg-body">${t(lang, "win.intro")}</p>
      ${this._controls(lang)} ${this._staleNotice(lang)}
      <div aria-busy=${this.loading ? "true" : nothing}>
        ${firstLoad
          ? html`<div class=${boxClass}>
              <span class="pg-label">${t(lang, "common.loading")}</span>
            </div>`
          : this.error !== null
            ? html`<div class=${boxClass}>
                <span class="pg-body">${t(lang, "chart.error")}</span>
              </div>
              <pg-button
                class="retry"
                variant="outlined"
                .label=${t(lang, "error.retry")}
                @click=${this._onRetry}
              ></pg-button>`
            : !this._hasData
              ? html`<div class=${boxClass}>
                  <span class="pg-body">${t(lang, "chart.empty")}</span>
                </div>`
              : html`${this._chart()} ${this._legend(lang)}`}
      </div>
      ${this.loading && this.answer !== null
        ? html`<p class="pg-label" role="status">
            ${t(lang, "win.loading_range", {
              range: RANGE_LABELS.find((r) => Number(r.value) === this.rangeS)?.label ?? "",
            })}
          </p>`
        : nothing}
      ${this._footer(lang)}
    </section>`;
  }
}

if (!customElements.get("pg-residual-chart")) {
  customElements.define("pg-residual-chart", PgResidualChart);
}
