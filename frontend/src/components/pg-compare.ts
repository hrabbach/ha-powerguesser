// `pg-compare`: the Comparison view (UI-SPEC S5, D-12, D-13).
//
// Three cards 32 px apart: the header (two A/B side boxes with names, chips and
// an evidence-state line), the median-trace chart (card 2, plan 11-04 Task 2) and
// the Differences and Pattern tables (card 3). Every figure is a text binding;
// a missing value prints `common.na`, never 0 (D-12). The difference is the
// backend's `b - a` and is printed signed (`formatSigned`); when the two sides are
// not comparable (switched vs program) the step Difference reads
// `compare.not_comparable` with `compare.step_note` under the row. Below 540 px of
// the card's own width each measure becomes a block. Names are text bindings only
// (D-06) and every string comes from the tables (D-07).
import { LitElement, css, html, nothing, svg } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  MARGIN,
  bandPath,
  bandSampleT,
  linePath,
  medianSampleT,
  niceMax,
  relativeTickLabel,
  relativeTicks,
  seriesPeak,
  traceSpan,
  yTicks,
  type PixelPoint,
} from "../lib/chart.ts";
import {
  formatClock,
  formatDecimal,
  formatDuration,
  formatEnergyWh,
  formatGap,
  formatSigned,
  formatStep,
  formatWeekdays,
  pyRound,
} from "../lib/format.ts";
import type { StringKey } from "../i18n/en.ts";
import type { CompareDiff, CompareSide, CompareTrace } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";

/** The difference row keys, in the UI-SPEC order (S5 card 3). */
type MetricKey =
  | "step_w"
  | "dur_s"
  | "wh_per_run"
  | "wh_per_day"
  | "runs_per_day"
  | "gap_s";

/** A magnitude formatter for `formatSigned` (the value and its unit). */
type Magnitude = (value: number) => string | null;

export class PgCompare extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    a: { attribute: false },
    b: { attribute: false },
    diff: { attribute: false },
    stepComparable: { type: Boolean },
    loading: { type: Boolean },
    error: { type: String },
    disabled: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare a: CompareSide | null;
  declare b: CompareSide | null;
  declare diff: CompareDiff | null;
  declare stepComparable: boolean;
  declare loading: boolean;
  declare error: string | null;
  declare disabled: boolean;

  private _chartWidth = 0;
  private _ro: ResizeObserver | null = null;
  private _observed: Element | null = null;
  private readonly _bandPatternId = `pg-band-${(PgCompare._bandSeq += 1)}`;
  private static _bandSeq = 0;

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
    this._observed = null;
  }

  protected updated(): void {
    // The chart figure only exists once the comparison has loaded, so the
    // observer is (re)attached here whenever a figure first appears.
    const figure = this.renderRoot.querySelector("figure.chart");
    if (figure && this._ro && figure !== this._observed) {
      this._ro.disconnect();
      this._ro.observe(figure);
      this._observed = figure;
    }
    this._measure();
  }

  private _measure(): void {
    const figure = this.renderRoot.querySelector("figure.chart");
    const width = figure ? Math.round(figure.getBoundingClientRect().width) : 0;
    if (width !== this._chartWidth) {
      this._chartWidth = width;
      this.requestUpdate();
    }
  }

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .cards {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .heading {
        margin: 0 0 16px;
      }

      .sides {
        display: grid;
        grid-template-columns: 1fr;
        gap: 16px;
      }

      @container (min-width: 540px) {
        .sides {
          grid-template-columns: 1fr 1fr;
        }
      }

      .side {
        display: flex;
        flex-direction: column;
        gap: 8px;
        min-width: 0;
      }

      .side-head {
        display: flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
      }

      .badge {
        flex: 0 0 auto;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        height: 24px;
        box-sizing: border-box;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text);
      }

      .side-name {
        margin: 0;
        min-width: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }

      .state-line {
        margin: 0;
        color: var(--pg-text-2);
      }

      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .m-row,
      .p-row {
        display: grid;
        grid-template-columns: 1.6fr 1fr 1fr 1fr;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .p-row {
        grid-template-columns: 1.6fr 1fr 1fr;
      }

      .thead,
      .phead {
        color: var(--pg-text-2);
      }

      .num {
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .tag {
        display: none;
        font-weight: 500;
      }

      @container (max-width: 539px) {
        .thead {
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

        .m-row,
        .p-row {
          grid-template-columns: 1fr;
          gap: 2px;
          padding: 12px 0;
        }

        .tag {
          display: inline;
          margin-inline-end: 8px;
        }

        .m-name {
          margin-bottom: 4px;
        }
      }

      .pattern-heading {
        margin: 24px 0 8px;
      }

      .step-note {
        margin: 0;
        color: var(--pg-text-2);
      }

      .block-chart {
        height: 200px;
        border-radius: 8px;
        background: var(--pg-chip);
      }

      .legend {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .band-legend {
        margin-top: 4px;
      }

      .legend-item {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
        overflow-wrap: anywhere;
      }

      .legend-note {
        color: var(--pg-text-2);
      }

      .swatch {
        display: block;
        flex: 0 0 auto;
      }

      .sample-a {
        stroke: var(--pg-chart-a);
        stroke-width: 2;
      }

      .sample-b {
        stroke: var(--pg-text);
        stroke-width: 2;
        stroke-dasharray: 8 4;
      }

      .band-swatch {
        display: inline-block;
        width: 16px;
        height: 16px;
        box-sizing: border-box;
      }

      .band-swatch-a {
        background: var(--pg-chart-a);
        opacity: var(--pg-chart-band-opacity);
      }

      .band-swatch-b {
        border: 1px dashed var(--pg-chart-hatch);
        background-image: repeating-linear-gradient(
          45deg,
          var(--pg-chart-hatch) 0,
          var(--pg-chart-hatch) 1px,
          transparent 1px,
          transparent 5px
        );
      }

      figure.chart {
        margin: 0;
        display: block;
      }

      figure.chart svg {
        display: block;
        width: 100%;
        /* The y unit sits 4 px above the plot top, slightly above the viewBox. */
        overflow: visible;
      }

      .gridline {
        stroke: var(--pg-chart-grid);
        stroke-width: 1;
      }

      .axis,
      .tick {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .hatch-line {
        stroke: var(--pg-chart-hatch);
        stroke-width: 1;
      }

      .band-a {
        fill: var(--pg-chart-a);
        fill-opacity: var(--pg-chart-band-opacity);
        stroke: none;
      }

      .band-b {
        stroke: var(--pg-chart-hatch);
        stroke-width: 1;
        stroke-dasharray: 4 4;
      }

      .line-a {
        fill: none;
        stroke: var(--pg-chart-a);
        stroke-width: 2;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      .line-b {
        fill: none;
        stroke: var(--pg-text);
        stroke-width: 2;
        stroke-dasharray: 8 4;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      figure.chart text {
        fill: var(--pg-chart-label);
        font-size: 12px;
      }

      figcaption {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin-top: 4px;
      }

      .axis-caption,
      .aligned {
        color: var(--pg-chart-label);
      }

      @media (forced-colors: active) {
        .band-a,
        .band-b {
          display: none;
        }

        .line-a {
          stroke: Highlight;
        }

        .line-b {
          stroke: CanvasText;
        }
      }

      .chip-rows {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .chip-row {
        height: 24px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .error-block {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        color: var(--pg-text);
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
    `,
  ];

  private _emit(name: string): void {
    this.dispatchEvent(
      new CustomEvent(name, { bubbles: true, composed: true }),
    );
  }

  private _name(side: CompareSide | null): string {
    const lang = this.lang ?? "en";
    return side?.name ?? t(lang, "candidate.unnamed");
  }

  private _stateKey(side: CompareSide | null): StringKey | null {
    if (side === null) {
      return null;
    }
    if (side.state === "none") {
      return "compare.state_none";
    }
    if (side.state === "pending") {
      return "compare.state_pending";
    }
    if (side.state === "failed") {
      return "compare.state_failed";
    }
    return null;
  }

  private _sideBox(lang: Lang, letter: "A" | "B", side: CompareSide | null) {
    const name = this._name(side);
    const stateKey = this._stateKey(side);
    return html`
      <div class="side">
        <div class="side-head">
          <span class="badge pg-label" aria-hidden="true">${letter}</span>
          <h4 class="side-name pg-heading">${name}</h4>
        </div>
        <div class="chips">
          <pg-chip
            .label=${t(lang, side?.kind === "device" ? "compare.kind_device" : "compare.kind_candidate")}
          ></pg-chip>
          <pg-chip
            .label=${t(lang, side?.type === "program" ? "kind.program" : "kind.switched")}
          ></pg-chip>
        </div>
        ${stateKey
          ? html`<p class="state-line pg-body">
              ${t(lang, stateKey, { name })}
              ${side?.state === "pending"
                ? html`<pg-button
                    variant="text"
                    .label=${t(lang, "evidence.pending_action")}
                    .disabled=${this.disabled}
                    @click=${() => this._emit("pg-reread")}
                  ></pg-button>`
                : nothing}
            </p>`
          : nothing}
      </div>
    `;
  }

  private _headerCard(lang: Lang) {
    return html`
      <section class="card">
        <h3 class="heading pg-heading">${t(lang, "compare.heading")}</h3>
        <div class="sides">
          ${this._sideBox(lang, "A", this.a)}
          ${this._sideBox(lang, "B", this.b)}
        </div>
        <div class="actions">
          <pg-button
            variant="outlined"
            .label=${t(lang, "compare.change")}
            .disabled=${this.disabled}
            @click=${() => this._emit("pg-change")}
          ></pg-button>
          <pg-button
            variant="text"
            .label=${t(lang, "compare.close")}
            @click=${() => this._emit("pg-close")}
          ></pg-button>
        </div>
      </section>
    `;
  }

  /** The magnitude formatter of a difference cell (`formatSigned` input). */
  private _magnitude(lang: Lang, key: MetricKey): Magnitude {
    if (key === "step_w") {
      return (v) => `${pyRound(v)} W`;
    }
    if (key === "dur_s") {
      return (v) => formatDuration(v);
    }
    if (key === "wh_per_run" || key === "wh_per_day") {
      return (v) => formatEnergyWh(lang, v);
    }
    if (key === "gap_s") {
      return (v) => formatGap(v);
    }
    return (v) => formatDecimal(lang, v, 1);
  }

  private _sideValue(lang: Lang, key: MetricKey, side: CompareSide | null): string {
    const na = t(lang, "common.na");
    if (side === null) {
      return na;
    }
    const value = side[key];
    if (value === null || value === undefined) {
      return na;
    }
    if (key === "step_w") {
      return formatStep(value) ?? na;
    }
    if (key === "dur_s") {
      return formatDuration(value) ?? na;
    }
    if (key === "wh_per_run" || key === "wh_per_day") {
      return formatEnergyWh(lang, value) ?? na;
    }
    if (key === "gap_s") {
      return formatGap(value) ?? na;
    }
    return formatDecimal(lang, value, 1) ?? na;
  }

  private _diffValue(lang: Lang, key: MetricKey): string {
    const na = t(lang, "common.na");
    if (key === "step_w" && !this.stepComparable) {
      return t(lang, "compare.not_comparable");
    }
    const value = this.diff ? this.diff[key] : null;
    if (value === null || value === undefined) {
      return na;
    }
    return formatSigned(lang, value, this._magnitude(lang, key)) ?? na;
  }

  private _metrics(): { key: MetricKey; label: StringKey }[] {
    return [
      { key: "step_w", label: "profile.step" },
      { key: "dur_s", label: "profile.duration" },
      { key: "wh_per_run", label: "profile.per_run" },
      { key: "wh_per_day", label: "profile.per_day" },
      { key: "runs_per_day", label: "compare.runs_per_day" },
      { key: "gap_s", label: "rhythm.gap" },
    ];
  }

  private _pattern(lang: Lang, side: CompareSide | null): { tod: string; weekdays: string } {
    const na = t(lang, "common.na");
    if (side === null) {
      return { tod: na, weekdays: na };
    }
    const tod =
      side.tod === null
        ? na
        : `${formatClock(side.tod.from_min) ?? na}–${formatClock(side.tod.to_min) ?? na}`;
    const weekdays =
      side.weekdays.length === 0 ? na : formatWeekdays(lang, side.weekdays);
    return { tod, weekdays };
  }

  private _diffCard(lang: Lang) {
    return html`
      <section class="card">
        <h3 class="heading pg-heading">${t(lang, "compare.diff_heading")}</h3>
        <p class="note pg-label">${t(lang, "compare.diff_note")}</p>
        <div role="table">
          <div class="m-row thead pg-term" role="row">
            <span role="columnheader">${t(lang, "compare.col_metric")}</span>
            <span role="columnheader">A</span>
            <span role="columnheader">B</span>
            <span role="columnheader">${t(lang, "compare.col_diff")}</span>
          </div>
          ${this._metrics().map((metric) => {
            const rows = html`
              <div class="m-row" role="row">
                <span class="m-name pg-term" role="rowheader"
                  >${t(lang, metric.label)}</span
                >
                <span class="m-a num pg-body" role="cell"
                  ><span class="tag" aria-hidden="true">A</span
                  >${this._sideValue(lang, metric.key, this.a)}</span
                >
                <span class="m-b num pg-body" role="cell"
                  ><span class="tag" aria-hidden="true">B</span
                  >${this._sideValue(lang, metric.key, this.b)}</span
                >
                <span class="m-diff num pg-body" role="cell"
                  ><span class="tag" aria-hidden="true"
                    >${t(lang, "compare.col_diff")}</span
                  >${this._diffValue(lang, metric.key)}</span
                >
              </div>
            `;
            if (metric.key === "step_w" && !this.stepComparable) {
              return html`${rows}
                <p class="step-note pg-label">
                  ${t(lang, "compare.step_note")}
                </p>`;
            }
            return rows;
          })}
        </div>
        <h4 class="pattern-heading pg-heading">
          ${t(lang, "compare.pattern_heading")}
        </h4>
        <div role="table">
          <div class="p-row phead pg-term" role="row">
            <span role="columnheader">${t(lang, "compare.col_metric")}</span>
            <span role="columnheader">A</span>
            <span role="columnheader">B</span>
          </div>
          ${this._patternRow(lang, "rhythm.tod", "tod")}
          ${this._patternRow(lang, "rhythm.weekdays", "weekdays")}
        </div>
      </section>
    `;
  }

  private _patternRow(
    lang: Lang,
    labelKey: StringKey,
    field: "tod" | "weekdays",
  ) {
    return html`
      <div class="p-row" role="row">
        <span class="m-name pg-term" role="rowheader">${t(lang, labelKey)}</span>
        <span class="num pg-body" role="cell"
          ><span class="tag" aria-hidden="true">A</span
          >${this._pattern(lang, this.a)[field]}</span
        >
        <span class="num pg-body" role="cell"
          ><span class="tag" aria-hidden="true">B</span
          >${this._pattern(lang, this.b)[field]}</span
        >
      </div>
    `;
  }

  /** The number of runs each side's median draws over, from the trace. */
  private _hasBand(trace: CompareTrace | null): boolean {
    return trace !== null && trace.p10 !== null && trace.p90 !== null;
  }

  private _lineSample(letter: "A" | "B") {
    return html`<svg
      class="swatch"
      width="24"
      height="8"
      aria-hidden="true"
      focusable="false"
    >
      <line
        x1="0"
        y1="4"
        x2="24"
        y2="4"
        class=${letter === "A" ? "sample-a" : "sample-b"}
        vector-effect="non-scaling-stroke"
      ></line>
    </svg>`;
  }

  private _legendLine(
    lang: Lang,
    letter: "A" | "B",
    side: CompareSide | null,
    trace: CompareTrace | null,
  ) {
    const name = this._name(side);
    let key: StringKey;
    let params: Record<string, string | number>;
    if (trace === null) {
      key = "compare.no_trace";
      params = {};
    } else if (trace.n <= 1) {
      key = "compare.legend.one";
      params = { side: letter, name };
    } else {
      key = "compare.legend.other";
      params = { side: letter, name, n: trace.n };
    }
    return html`<span class="legend-item pg-label">
      ${this._lineSample(letter)} ${t(lang, key, params)}
      ${trace !== null && trace.p10 === null
        ? html`<span class="legend-note">${t(lang, "compare.no_band")}</span>`
        : nothing}
    </span>`;
  }

  private _legend(lang: Lang) {
    const aTrace = this.a?.trace ?? null;
    const bTrace = this.b?.trace ?? null;
    const anyBand = this._hasBand(aTrace) || this._hasBand(bTrace);
    return html`
      <div class="legend" role="list">
        ${this._legendLine(lang, "A", this.a, aTrace)}
        ${this._legendLine(lang, "B", this.b, bTrace)}
      </div>
      ${anyBand
        ? html`<div class="legend band-legend" role="list">
            <span class="legend-item pg-label">
              <span class="band-swatch band-swatch-a" aria-hidden="true"></span>
              ${t(lang, "compare.band_note")}
            </span>
            <span class="legend-item pg-label">
              <span
                class="band-swatch band-swatch-b"
                aria-hidden="true"
              ></span>
            </span>
          </div>`
        : nothing}
    `;
  }

  private _medianPath(
    trace: CompareTrace,
    xOf: (t: number) => number,
    yOf: (v: number) => number,
  ): string {
    const points: PixelPoint[] = trace.median.map((value, j) =>
      value === null
        ? null
        : { x: xOf(medianSampleT(trace, j)), y: yOf(value) },
    );
    return linePath(points);
  }

  private _bandD(trace: CompareTrace, xOf: (t: number) => number, yOf: (v: number) => number): string {
    return bandPath(
      trace.p10 ?? [],
      trace.p90 ?? [],
      (i) => xOf(bandSampleT(trace, i)),
      yOf,
    );
  }

  private _chart(lang: Lang) {
    const aTrace = this.a?.trace ?? null;
    const bTrace = this.b?.trace ?? null;
    const w = Math.max(1, this._chartWidth);
    const outerH = w >= 540 ? 240 : 200;
    const plotW = Math.max(1, w - MARGIN.left - MARGIN.right);
    const plotH = outerH - MARGIN.top - MARGIN.bottom;
    const x0 = MARGIN.left;
    const y0 = MARGIN.top;
    const aSpan = aTrace ? traceSpan(aTrace) : 0;
    const bSpan = bTrace ? traceSpan(bTrace) : 0;
    const spanMs = niceMax(Math.max(aSpan, bSpan, 1) * 1.1);
    const peak = Math.max(
      seriesPeak(aTrace?.p90 ?? aTrace?.median ?? null) ?? 0,
      seriesPeak(bTrace?.p90 ?? bTrace?.median ?? null) ?? 0,
      1,
    );
    const maxW = niceMax(peak);
    const intervals = w >= 540 ? 4 : 3;
    const xOf = (t: number): number => x0 + (t / spanMs) * plotW;
    const yOf = (v: number): number =>
      y0 + plotH - Math.min(1, Math.max(0, v / maxW)) * plotH;
    const yValues = yTicks(maxW, intervals);
    const xPlan = relativeTicks(spanMs, plotW);
    return html`
      <figure class="chart">
        <svg
          width=${w}
          height=${outerH}
          viewBox="0 0 ${w} ${outerH}"
          role="img"
          aria-label=${t(lang, "compare.chart_label", {
            a: this._name(this.a),
            b: this._name(this.b),
          })}
        >
          <defs>
            <pattern
              id=${this._bandPatternId}
              width="8"
              height="8"
              patternUnits="userSpaceOnUse"
              patternTransform="rotate(45)"
            >
              <line
                x1="0"
                y1="0"
                x2="0"
                y2="8"
                class="hatch-line"
                vector-effect="non-scaling-stroke"
              ></line>
            </pattern>
          </defs>
          ${yValues.map(
            (value) => svg`<line
              class="gridline"
              x1=${x0}
              y1=${yOf(value)}
              x2=${x0 + plotW}
              y2=${yOf(value)}
              vector-effect="non-scaling-stroke"
            ></line>`,
          )}
          ${aTrace && this._hasBand(aTrace)
            ? svg`<path class="band-a" d=${this._bandD(aTrace, xOf, yOf)}></path>`
            : nothing}
          ${bTrace && this._hasBand(bTrace)
            ? svg`<path
                class="band-b"
                fill=${`url(#${this._bandPatternId})`}
                d=${this._bandD(bTrace, xOf, yOf)}
              ></path>`
            : nothing}
          ${aTrace
            ? svg`<path
                class="line-a"
                d=${this._medianPath(aTrace, xOf, yOf)}
                vector-effect="non-scaling-stroke"
              ></path>`
            : nothing}
          ${bTrace
            ? svg`<path
                class="line-b"
                d=${this._medianPath(bTrace, xOf, yOf)}
                vector-effect="non-scaling-stroke"
              ></path>`
            : nothing}
          <line class="axis" x1=${x0} y1=${y0} x2=${x0} y2=${y0 + plotH} vector-effect="non-scaling-stroke"></line>
          <line class="axis" x1=${x0} y1=${y0 + plotH} x2=${x0 + plotW} y2=${y0 + plotH} vector-effect="non-scaling-stroke"></line>
          <text x=${x0 - 8} y=${y0 - 6} text-anchor="end">${t(lang, "chart.unit")}</text>
          ${yValues.map(
            (value) => svg`<text x=${x0 - 8} y=${yOf(value) + 4} text-anchor="end"
              >${formatDecimal(lang, value, maxW < 10 ? 1 : 0)}</text
            >`,
          )}
          ${xPlan.ticks.map(
            (offset) => svg`<g>
              <line
                class="tick"
                x1=${xOf(offset)}
                y1=${y0 + plotH}
                x2=${xOf(offset)}
                y2=${y0 + plotH + 4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${xOf(offset)} y=${y0 + plotH + 16} text-anchor="middle"
                >${relativeTickLabel(offset, xPlan.unit, lang)}</text
              >
            </g>`,
          )}
        </svg>
        <figcaption>
          <span class="axis-caption pg-label">${t(lang, "traces.axis_x")}</span>
          <span class="aligned pg-label">${t(lang, "compare.aligned")}</span>
        </figcaption>
      </figure>
    `;
  }

  /** Card 2: the median-trace chart with p10-p90 bands (D-13). */
  private _chartCard(lang: Lang) {
    if (this.loading) {
      return html`<section class="card">
        <h3 class="heading pg-heading">${t(lang, "compare.trace_heading")}</h3>
        <div class="block-chart" aria-hidden="true"></div>
      </section>`;
    }
    return html`
      <section class="card">
        <h3 class="heading pg-heading">${t(lang, "compare.trace_heading")}</h3>
        ${this._legend(lang)} ${this._chart(lang)}
      </section>
    `;
  }

  private _loadingCard3(lang: Lang) {
    return html`<section class="card" aria-hidden="true">
      <h3 class="heading pg-heading">${t(lang, "compare.diff_heading")}</h3>
      <div class="chip-rows">
        ${[0, 1, 2, 3].map(() => html`<div class="chip-row"></div>`)}
      </div>
    </section>`;
  }

  private _errorCard(lang: Lang) {
    return html`<section class="card">
      <div class="error-block">
        <p class="pg-body">${t(lang, "compare.error")}</p>
        <pg-button
          variant="text"
          .label=${t(lang, "error.retry")}
          .disabled=${this.disabled}
          @click=${() => this._emit("pg-reread")}
        ></pg-button>
      </div>
    </section>`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    return html`
      <div class="cards" aria-busy=${this.loading ? "true" : nothing}>
        ${this.loading
          ? html`<span class="visually-hidden">${t(lang, "common.loading")}</span>`
          : nothing}
        ${this._headerCard(lang)}
        ${this.error !== null
          ? this._errorCard(lang)
          : html`${this._chartCard(lang)}
              ${this.loading ? this._loadingCard3(lang) : this._diffCard(lang)}`}
      </div>
    `;
  }
}

if (!customElements.get("pg-compare")) {
  customElements.define("pg-compare", PgCompare);
}
