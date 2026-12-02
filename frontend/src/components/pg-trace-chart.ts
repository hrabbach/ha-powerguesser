// `pg-trace-chart`: a run's tile SVG, the overlay chart or the absolute preview
// trace (UI-SPEC Chart Contract, S2/S8).
//
// Tile mode draws one run's residual. Overlay mode draws the whole loaded set
// inside axes with relative x ticks. Absolute mode (S8 preview / residual) draws
// one trace on an absolute HA-zone time axis with the snapped rise and fall as
// 2 px solid `--pg-text` lines (captions in the top margin) and an optional
// dashed `4 4` `--pg-accent` window bracket on the top margin line. Every
// coordinate is an SVG presentation attribute and every dynamic SVG child is
// built with the `svg` tagged template, so Lit namespaces it correctly (the
// 11-01 namespace defect fixed here). Each stroke is
// `vector-effect: non-scaling-stroke`; the width comes from a ResizeObserver.
// Nothing is animated: data swaps synchronously.
import { LitElement, css, html, nothing, svg } from "lit";

import { tokens } from "../styles/tokens.ts";
import {
  MARGIN,
  PREVIEW_MARGIN,
  TILE_CHART_H,
  absoluteTracePoints,
  absoluteX,
  gapBands,
  linePath,
  plotSize,
  previewPlotSize,
  relativeTickLabel,
  relativeTicks,
  tracePoints,
  yTicks,
  type PixelPoint,
} from "../lib/chart.ts";
import { formatAxisDay, formatClockSec } from "../lib/format.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import type { RunTrace, Trace } from "../lib/api.ts";

let _uidSeq = 0;

export class PgTraceChart extends LitElement {
  static properties = {
    mode: { type: String },
    trace: { attribute: false },
    traces: { attribute: false },
    spanMs: { type: Number },
    maxW: { type: Number },
    fallMs: { attribute: false },
    ariaLabel: { type: String },
    lang: { type: String },
    height: { type: Number },
    // Absolute mode (S8): the time domain, the wall-clock ticks, the snapped
    // rise/fall markers and the optional chosen-window bracket.
    fromMs: { attribute: false },
    toMs: { attribute: false },
    ticks: { attribute: false },
    riseMs: { attribute: false },
    fallMsAbs: { attribute: false },
    windowFromMs: { attribute: false },
    windowToMs: { attribute: false },
    tz: { type: String },
  };

  declare mode: "tile" | "overlay" | "absolute";
  declare trace: Trace | null;
  declare traces: RunTrace[];
  declare spanMs: number;
  declare maxW: number;
  declare fallMs: number | null;
  declare ariaLabel: string;
  declare lang: Lang;
  declare height: number;
  declare fromMs: number | null;
  declare toMs: number | null;
  declare ticks: number[];
  declare riseMs: number | null;
  declare fallMsAbs: number | null;
  declare windowFromMs: number | null;
  declare windowToMs: number | null;
  declare tz: string;

  private _w = 0;
  private _ro: ResizeObserver | null = null;
  private readonly _uid = `pg-gap-${(_uidSeq += 1)}`;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      figure {
        margin: 0;
        display: block;
      }

      svg {
        display: block;
        width: 100%;
      }

      .topline,
      .gridline {
        stroke: var(--pg-chart-grid);
        stroke-width: 1;
      }

      .axis {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .tick {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .series {
        fill: none;
        stroke: var(--pg-chart-a);
        stroke-width: 1.5;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      .series.b {
        stroke: var(--pg-chart-b);
      }

      .fall {
        stroke: var(--pg-text-2);
        stroke-width: 1;
        stroke-dasharray: 4 4;
      }

      .marker {
        stroke: var(--pg-text);
        stroke-width: 2;
      }

      .bracket {
        stroke: var(--pg-accent);
        stroke-width: 2;
        stroke-dasharray: 4 4;
      }

      text {
        fill: var(--pg-chart-label);
        font-size: 12px;
        font-weight: 400;
      }

      text.marker-caption {
        fill: var(--pg-text);
        font-weight: 500;
      }

      .unit,
      .axis-caption,
      .legend {
        margin: 0;
        color: var(--pg-chart-label);
      }

      .axis-caption,
      .legend {
        margin-top: 4px;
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
    // The `<figure>` only appears once a chart is drawn (a load finishes), so the
    // observer is (re)attached here too (the 11-04 observer lesson).
    this._observe();
    this._measure();
  }

  private _observe(): void {
    const figure = this.renderRoot.querySelector("figure");
    if (figure && this._ro) {
      this._ro.observe(figure);
    }
  }

  private _measure(): void {
    const figure = this.renderRoot.querySelector("figure");
    const width = figure ? Math.round(figure.getBoundingClientRect().width) : 0;
    if (width !== this._w) {
      this._w = width;
      this.requestUpdate();
    }
  }

  private _seriesPath(trace: Trace, xOf: (t: number) => number, yOf: (v: number) => number) {
    const points: PixelPoint[] = tracePoints(trace).map((p) =>
      p.w === null ? null : { x: xOf(p.t), y: yOf(p.w) },
    );
    return linePath(points);
  }

  private _tile() {
    const w = Math.max(1, this._w);
    const h = this.height ?? TILE_CHART_H;
    const spanMs = this.spanMs > 0 ? this.spanMs : 1;
    const maxW = this.maxW > 0 ? this.maxW : 1;
    const top = 1;
    const bottom = h - 1;
    const xOf = (t: number): number => (t / spanMs) * w;
    const yOf = (v: number): number =>
      bottom - Math.min(1, Math.max(0, v / maxW)) * (bottom - top);
    const path = this.trace ? this._seriesPath(this.trace, xOf, yOf) : "";
    const fallX =
      this.fallMs === null || this.fallMs === undefined ? null : xOf(this.fallMs);
    return html`
      <figure>
        <svg
          width=${w}
          height=${h}
          viewBox="0 0 ${w} ${h}"
          role="img"
          aria-label=${this.ariaLabel || nothing}
        >
          ${svg`<line class="topline" x1="0" y1=${top} x2=${w} y2=${top} vector-effect="non-scaling-stroke"></line>`}
          ${svg`<line class="baseline axis" x1="0" y1=${bottom} x2=${w} y2=${bottom} vector-effect="non-scaling-stroke"></line>`}
          ${path
            ? svg`<path class="series" d=${path} vector-effect="non-scaling-stroke"></path>`
            : nothing}
          ${fallX !== null
            ? svg`<line class="fall" x1=${fallX} y1=${bottom} x2=${fallX} y2=${bottom - 8} vector-effect="non-scaling-stroke"></line>`
            : nothing}
        </svg>
      </figure>
    `;
  }

  private _overlay() {
    const lang = this.lang ?? "en";
    const w = Math.max(1, this._w);
    const plot = plotSize("overlay", w);
    const outerH = w >= 540 ? 200 : 176;
    const x0 = MARGIN.left;
    const y0 = MARGIN.top;
    const spanMs = this.spanMs > 0 ? this.spanMs : 1;
    const maxW = this.maxW > 0 ? this.maxW : 1;
    const intervals = w >= 540 ? 4 : 3;
    const xOf = (t: number): number => x0 + (t / spanMs) * plot.w;
    const yOf = (v: number): number =>
      y0 + plot.h - Math.min(1, Math.max(0, v / maxW)) * plot.h;

    const yValues = yTicks(maxW, intervals);
    const xPlan = relativeTicks(spanMs, plot.w);

    const runs = (this.traces ?? []).filter((run) => run.trace !== null);
    let anyGap = false;
    const bandRects: { x: number; w: number }[] = [];
    for (const run of runs) {
      if (!run.trace) {
        continue;
      }
      if (run.trace.gaps > 0) {
        anyGap = true;
      }
      for (const band of gapBands(tracePoints(run.trace), spanMs, plot.w)) {
        bandRects.push({ x: x0 + band.x, w: band.w });
      }
    }

    return html`
      <figure>
        <svg
          width=${w}
          height=${outerH}
          viewBox="0 0 ${w} ${outerH}"
          role="img"
          aria-label=${this.ariaLabel || nothing}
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
          ${bandRects.map(
            (band) => svg`<rect
              x=${band.x}
              y=${y0}
              width=${band.w}
              height=${plot.h}
              fill=${`url(#${this._uid})`}
            ></rect>`,
          )}
          ${runs.map((run) =>
            run.trace
              ? svg`<path
                  class="series"
                  d=${this._seriesPath(run.trace, xOf, yOf)}
                  vector-effect="non-scaling-stroke"
                ></path>`
              : nothing,
          )}
          ${svg`<line class="axis" x1=${x0} y1=${y0} x2=${x0} y2=${y0 + plot.h} vector-effect="non-scaling-stroke"></line>`}
          ${svg`<line class="axis" x1=${x0} y1=${y0 + plot.h} x2=${x0 + plot.w} y2=${y0 + plot.h} vector-effect="non-scaling-stroke"></line>`}
          ${svg`<text x=${x0 - 8} y=${y0 - 2} text-anchor="end">${t(lang, "chart.unit")}</text>`}
          ${yValues.map(
            (value) => svg`<text x=${x0 - 8} y=${yOf(value) + 4} text-anchor="end"
              >${Math.round(value)}</text
            >`,
          )}
          ${xPlan.ticks.map(
            (offset) => svg`<g>
              <line
                class="tick"
                x1=${xOf(offset)}
                y1=${y0 + plot.h}
                x2=${xOf(offset)}
                y2=${y0 + plot.h + 4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${xOf(offset)} y=${y0 + plot.h + 16} text-anchor="middle"
                >${relativeTickLabel(offset, xPlan.unit, lang)}</text
              >
            </g>`,
          )}
        </svg>
        <p class="axis-caption pg-label">${t(lang, "traces.axis_x")}</p>
        <p class="legend pg-label">
          ${tn(lang, "row.runs", runs.length)}${anyGap
            ? html` · ${t(lang, "chart.gap_legend")}`
            : nothing}
        </p>
      </figure>
    `;
  }

  private _absolute() {
    const lang = this.lang ?? "en";
    const tz = this.tz ?? "UTC";
    const w = Math.max(1, this._w);
    const plot = previewPlotSize(w);
    const outerH = w >= 540 ? 160 : 144;
    const x0 = PREVIEW_MARGIN.left;
    const y0 = PREVIEW_MARGIN.top;
    const fromMs = this.fromMs ?? 0;
    const toMs = this.toMs ?? 0;
    const maxW = this.maxW > 0 ? this.maxW : 1;
    const intervals = 2; // three y labels on the preview figure (UI-SPEC S8).
    const xOf = (ms: number): number => x0 + absoluteX(ms, fromMs, toMs, plot.w);
    const yOf = (v: number): number =>
      y0 + plot.h - Math.min(1, Math.max(0, v / maxW)) * plot.h;
    const yValues = yTicks(maxW, intervals);
    const points: PixelPoint[] = this.trace
      ? absoluteTracePoints(this.trace).map((p) =>
          p.w === null ? null : { x: xOf(p.t), y: yOf(p.w) },
        )
      : [];
    const path = linePath(points);
    const bracketTop = y0 - 12;
    const xFrom =
      this.windowFromMs === null || this.windowFromMs === undefined
        ? null
        : xOf(this.windowFromMs);
    const xTo =
      this.windowToMs === null || this.windowToMs === undefined
        ? null
        : xOf(this.windowToMs);
    const riseX = this.riseMs === null || this.riseMs === undefined ? null : xOf(this.riseMs);
    const fallX =
      this.fallMsAbs === null || this.fallMsAbs === undefined ? null : xOf(this.fallMsAbs);

    return html`
      <figure>
        <svg
          width=${w}
          height=${outerH}
          viewBox="0 0 ${w} ${outerH}"
          role="img"
          aria-label=${this.ariaLabel || nothing}
        >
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
          ${path
            ? svg`<path class="series" d=${path} vector-effect="non-scaling-stroke"></path>`
            : nothing}
          ${svg`<line class="axis" x1=${x0} y1=${y0 + plot.h} x2=${x0 + plot.w} y2=${y0 + plot.h} vector-effect="non-scaling-stroke"></line>`}
          ${yValues.map(
            (value) => svg`<text x=${x0 - 8} y=${yOf(value) + 4} text-anchor="end"
              >${Math.round(value)}</text
            >`,
          )}
          ${(this.ticks ?? []).map((tick) => {
            const x = xOf(tick);
            const day = formatAxisDay(tick, tz, lang);
            return svg`<g>
              <line
                class="tick"
                x1=${x}
                y1=${y0 + plot.h}
                x2=${x}
                y2=${y0 + plot.h + 4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${x} y=${y0 + plot.h + 16} text-anchor="middle">
                ${formatClockSec(tick, tz)?.slice(0, 5) ?? ""}
              </text>
              ${day
                ? svg`<text x=${x} y=${y0 + plot.h + 28} text-anchor="middle">${day}</text>`
                : nothing}
            </g>`;
          })}
          ${bracketTop !== null && xFrom !== null && xTo !== null
            ? svg`<line class="bracket" x1=${xFrom} y1=${bracketTop} x2=${xTo} y2=${bracketTop} vector-effect="non-scaling-stroke"></line>`
            : nothing}
          ${riseX !== null
            ? svg`<g>
                <line class="marker" x1=${riseX} y1=${y0} x2=${riseX} y2=${y0 + plot.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${riseX + 8} y=${y0 - 6}>${t(lang, "result.on")}</text>
              </g>`
            : nothing}
          ${fallX !== null
            ? svg`<g>
                <line class="marker" x1=${fallX} y1=${y0} x2=${fallX} y2=${y0 + plot.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${fallX + 8} y=${y0 - 20}>${t(lang, "result.off")}</text>
              </g>`
            : nothing}
        </svg>
      </figure>
    `;
  }

  protected render() {
    if (this.mode === "overlay") {
      return this._overlay();
    }
    if (this.mode === "absolute") {
      return this._absolute();
    }
    return this._tile();
  }
}

if (!customElements.get("pg-trace-chart")) {
  customElements.define("pg-trace-chart", PgTraceChart);
}
