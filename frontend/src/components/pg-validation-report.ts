// `pg-validation-report`: the Validation report card (UI-SPEC S14, D-17).
//
// Full width at the top of the Devices tab. A summary is always visible (state
// chip, the run time, one body line). The four states are distinguished by
// words: no report, refused (with its reason), ok but nothing passed, ok with
// passes. A text button reveals the details (classes, plug sessions, pass bars,
// holdout window, cutoff). The card never triggers a run and has no other
// control. Every figure comes from the stored report; every string from the
// tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatRange, formatWhen } from "../lib/format.ts";
import { reportBodyKey, reportChipKey, reportDetailsOffered } from "../lib/devices-view.ts";
import { type ReportClass, type ReportSession, type ReportView } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";

/** The eight pass-bar keys, in the UI-SPEC table order. */
const THRESHOLD_KEYS = [
  "max_device_error_pct",
  "min_events_pass",
  "min_events_figure",
  "min_usable_days",
  "min_covered_holdout_days",
  "class_min_passing",
  "class_max_median_pct",
  "class_max_peer_pct",
] as const;

export class PgValidationReport extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    report: { attribute: false },
    loading: { type: Boolean },
    error: { type: String },
    _expanded: { state: true },
  };

  declare lang: Lang;
  declare tz: string;
  declare report: ReportView | null;
  declare loading: boolean;
  declare error: string | null;

  private _expanded = false;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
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

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0 0 8px;
      }

      .heading {
        margin: 0;
      }

      .run-at {
        color: var(--pg-text-2);
      }

      /* The excluded-from-learning line (S22): Label --pg-text-2, matching the
         device-detail copy (review round 2, #20). */
      .excluded {
        color: var(--pg-text-2);
      }

      .chip-row {
        margin: 0 0 8px;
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

      .chip-block {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .body {
        margin: 0;
        color: var(--pg-text);
      }

      .counts {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        min-height: 44px;
        margin-top: 8px;
        padding: 0 16px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--pg-accent);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
        transition: background-color 120ms;
      }

      .toggle:hover {
        background: var(--pg-hover);
      }

      @media (prefers-reduced-motion: reduce) {
        .toggle {
          transition: none;
        }
      }

      .details {
        display: flex;
        flex-direction: column;
        gap: 24px;
        margin-top: 16px;
      }

      h4 {
        margin: 0 0 8px;
      }

      .table {
        font-variant-numeric: tabular-nums;
      }

      .rhead,
      .rrow,
      .sess-head,
      .sess-row {
        display: grid;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .rhead,
      .rrow {
        grid-template-columns: 1.4fr 0.8fr 0.8fr 1fr 1fr 1fr;
      }

      .sess-head,
      .sess-row {
        grid-template-columns: 1.4fr 1.4fr 1fr 1fr;
      }

      .rhead,
      .sess-head {
        color: var(--pg-text-2);
      }

      .cell {
        min-width: 0;
      }

      @container (max-width: 539px) {
        .rhead,
        .sess-head {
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

        .rrow,
        .sess-row {
          grid-template-columns: 1fr 1fr;
          gap: 4px 8px;
        }

        .first {
          grid-column: 1 / -1;
          font-weight: 500;
          color: var(--pg-text);
        }
      }

      .none {
        margin: 0;
        color: var(--pg-text-2);
      }

      dl.pairs {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 0;
      }

      @container (min-width: 600px) {
        dl.pairs {
          grid-template-columns: 1fr 1fr;
        }
      }

      dl.pairs > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }
    `,
  ];

  private _onToggle(): void {
    this._expanded = !this._expanded;
  }

  private _onRetry(): void {
    // A report retry is its own event: the device-list retry shares the
    // pg-retry name and only reloads the list, which left a failed report in
    // its error state (review !26).
    this.dispatchEvent(
      new CustomEvent("pg-report-retry", { bubbles: true, composed: true }),
    );
  }

  willUpdate(changed: Map<PropertyKey, unknown>): void {
    // A different report (or a reload) collapses the details (UI-SPEC S14).
    if (changed.has("report")) {
      this._expanded = false;
    }
  }

  private _na(lang: Lang): string {
    return t(lang, "common.na");
  }

  private _pct(lang: Lang, value: number | null): string {
    const text = formatDecimal(lang, value, 1);
    return text === null ? this._na(lang) : `${text} %`;
  }

  private _reason(lang: Lang, code: string | null, thresholds: ReportView["thresholds"]) {
    const known = [
      "no_shadow_set",
      "grid_mismatch",
      "event_types_mismatch",
      "insufficient_data",
    ];
    const key = known.includes(code ?? "")
      ? `report.reason.${code}`
      : "report.reason.unknown";
    const params: Record<string, string | number> = { code: code ?? this._na(lang) };
    if (key === "report.reason.insufficient_data") {
      params.min_usable_days = thresholds?.min_usable_days ?? this._na(lang);
      params.min_covered_holdout_days =
        thresholds?.min_covered_holdout_days ?? this._na(lang);
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return t(lang, key as any, params);
  }

  private _body(lang: Lang, report: ReportView) {
    if (report.state === "none") {
      return html`<p class="body pg-body">${t(lang, "report.none")}</p>`;
    }
    if (report.state === "refused") {
      return html`<p class="body pg-body">
        ${t(lang, "report.refused", {
          reason: this._reason(lang, report.reason, report.thresholds),
        })}
      </p>`;
    }
    if (report.state === "not_passed") {
      return html`<p class="body pg-body">
        ${t(lang, "report.not_passed", { n: report.measured ?? this._na(lang) })}
      </p>`;
    }
    return html`
      <p class="body pg-body">
        ${t(lang, "report.passed", {
          n: report.measured ?? this._na(lang),
          p: report.passed ?? this._na(lang),
        })}
      </p>
      <p class="counts pg-label">
        ${t(lang, "report.classes_passed", {
          p: report.classes_passed ?? 0,
          n: report.classes.length,
        })}
        ·
        ${t(lang, "report.sessions_passed", {
          p: report.sessions_passed ?? 0,
          n: report.sessions.length,
        })}
      </p>
    `;
  }

  private _classRow(lang: Lang, row: ReportClass) {
    const na = this._na(lang);
    return html`<div class="rrow pg-body" role="row">
      <span class="cell first" role="cell">${row.class || na}</span>
      <span class="cell" role="cell">${row.peers ?? na}</span>
      <span class="cell" role="cell">${row.passing ?? na}</span>
      <span class="cell" role="cell">${this._pct(lang, row.median_error_pct)}</span>
      <span class="cell" role="cell">${this._pct(lang, row.max_error_pct)}</span>
      <span class="cell" role="cell"
        >${t(lang, row.passes ? "report.result.pass" : "report.result.fail")}</span
      >
    </div>`;
  }

  private _classes(lang: Lang, report: ReportView) {
    if (report.classes.length === 0) {
      return html`<p class="none pg-body">${t(lang, "report.classes_none")}</p>`;
    }
    return html`
      <div class="table" role="table">
        <div class="rhead pg-term" role="row">
          <span class="cell" role="columnheader">${t(lang, "report.col.class")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.peers")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.passing")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.median")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.max")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.result")}</span>
        </div>
        ${report.classes.map((row) => this._classRow(lang, row))}
      </div>
    `;
  }

  /** A failing session's reason is a machine code (`insufficient_data`,
   *  `model_error`): translate it like `_reason()` does (D-07), never print the
   *  raw snake_case code (review !26). */
  private _sessionReason(lang: Lang, code: string): string {
    const known = ["insufficient_data", "model_error"];
    const key = known.includes(code)
      ? `report.session_reason.${code}`
      : "report.session_reason.unknown";
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return t(lang, key as any, { code });
  }

  private _sessionRow(lang: Lang, row: ReportSession) {
    const na = this._na(lang);
    const result = row.passes
      ? t(lang, "report.result.pass")
      : row.reason
        ? this._sessionReason(lang, row.reason)
        : t(lang, "report.result.fail");
    return html`<div class="sess-row pg-body" role="row">
      <span class="cell first" role="cell">${row.name ?? na}</span>
      <span class="cell" role="cell"
        >${formatRange(row.window_start_ms, row.window_end_ms, this.tz, lang) ?? na}</span
      >
      <span class="cell" role="cell">${this._pct(lang, row.error_pct)}</span>
      <span class="cell" role="cell">${result}</span>
    </div>`;
  }

  private _sessions(lang: Lang, report: ReportView) {
    if (report.sessions.length === 0) {
      return html`<p class="none pg-body">${t(lang, "report.sessions_none")}</p>`;
    }
    return html`
      <div class="table" role="table">
        <div class="sess-head rhead pg-term" role="row">
          <span class="cell" role="columnheader">${t(lang, "report.col.device")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.window")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.error")}</span>
          <span class="cell" role="columnheader">${t(lang, "report.col.result")}</span>
        </div>
        ${report.sessions.map((row) => this._sessionRow(lang, row))}
      </div>
    `;
  }

  private _thresholds(lang: Lang, report: ReportView) {
    const na = this._na(lang);
    const values = report.thresholds ?? {};
    return html`<dl class="pairs">
      ${THRESHOLD_KEYS.map((key) => {
        const value = values[key];
        const text =
          value === undefined || value === null
            ? na
            : key.includes("_pct")
              ? this._pct(lang, value)
              : `${value}`;
        return html`<div>
          <dt class="pg-term">${t(lang, `report.th.${key}` as never)}</dt>
          <dd class="pg-body">${text}</dd>
        </div>`;
      })}
    </dl>`;
  }

  private _details(lang: Lang, report: ReportView) {
    const na = this._na(lang);
    if (report.state === "refused") {
      return html`
        <div class="details">
          <section>
            <h4 class="pg-heading">${t(lang, "report.thresholds")}</h4>
            ${this._thresholds(lang, report)}
          </section>
          ${report.holdout
            ? html`<section>
                <h4 class="pg-heading">${t(lang, "report.holdout")}</h4>
                <p class="pg-body">
                  ${formatRange(
                    report.holdout.start_ms,
                    report.holdout.end_ms,
                    this.tz,
                    lang,
                  ) ?? na}
                </p>
              </section>`
            : nothing}
          ${report.train_cutoff_ms !== null
            ? html`<section>
                <h4 class="pg-heading">${t(lang, "report.cutoff")}</h4>
                <p class="pg-body">
                  ${formatWhen(report.train_cutoff_ms, this.tz, lang) ?? na}
                </p>
              </section>`
            : nothing}
        </div>
      `;
    }
    return html`
      <div class="details">
        <section>
          <h4 class="pg-heading">${t(lang, "report.classes")}</h4>
          ${this._classes(lang, report)}
        </section>
        <section>
          <h4 class="pg-heading">${t(lang, "report.sessions")}</h4>
          ${this._sessions(lang, report)}
        </section>
        <section>
          <h4 class="pg-heading">${t(lang, "report.thresholds")}</h4>
          ${this._thresholds(lang, report)}
        </section>
        <section>
          <h4 class="pg-heading">${t(lang, "report.holdout")}</h4>
          <p class="pg-body">
            ${report.holdout
              ? formatRange(
                  report.holdout.start_ms,
                  report.holdout.end_ms,
                  this.tz,
                  lang,
                )
              : na}
          </p>
        </section>
        <section>
          <h4 class="pg-heading">${t(lang, "report.cutoff")}</h4>
          <p class="pg-body">
            ${report.train_cutoff_ms !== null
              ? (formatWhen(report.train_cutoff_ms, this.tz, lang) ?? na)
              : na}
          </p>
        </section>
      </div>
    `;
  }

  protected render() {
    const lang = this.lang ?? "en";
    let inner;
    if (this.error !== null) {
      inner = html`
        <p class="body pg-body">${t(lang, "error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${t(lang, "error.retry")}
          @click=${this._onRetry}
        ></pg-button>
      `;
    } else if (this.loading && this.report === null) {
      inner = html`
        <div aria-busy="true">
          <span class="visually-hidden">${t(lang, "common.loading")}</span>
          <div class="chip-block" aria-hidden="true"></div>
        </div>
      `;
    } else if (this.report !== null) {
      const report = this.report;
      const offered = reportDetailsOffered(report.state);
      inner = html`
        <div class="chip-row">
          <pg-chip .label=${t(lang, reportChipKey(report.state))}></pg-chip>
        </div>
        ${report.generated_ms !== null
          ? html`<p class="run-at pg-label">
              ${t(lang, "report.run_at", {
                when: formatWhen(report.generated_ms, this.tz, lang) ?? this._na(lang),
              })}
            </p>`
          : nothing}
        ${this._body(lang, report)}
        ${report.excluded_total >= 1
          ? html`<p class="excluded pg-label">
              ${tn(lang, "val.excluded", report.excluded_total)}
            </p>`
          : nothing}
        ${offered
          ? html`<button
              class="toggle"
              type="button"
              aria-expanded=${this._expanded ? "true" : "false"}
              aria-controls="report-details"
              @click=${this._onToggle}
            >
              ${t(lang, this._expanded ? "report.hide" : "report.show")}
            </button>`
          : nothing}
        ${offered && this._expanded
          ? html`<div id="report-details" aria-busy=${this.loading ? "true" : nothing}>
              ${this._details(lang, report)}
            </div>`
          : nothing}
      `;
    } else {
      inner = html`<p class="body pg-body">${t(lang, "report.none")}</p>`;
    }
    return html`
      <section class="card" aria-busy=${this.loading ? "true" : nothing}>
        <h3 class="heading pg-heading">${t(lang, "report.heading")}</h3>
        ${inner}
      </section>
    `;
  }
}

if (!customElements.get("pg-validation-report")) {
  customElements.define("pg-validation-report", PgValidationReport);
}
