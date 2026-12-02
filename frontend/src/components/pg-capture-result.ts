// `pg-capture-result`: the S8 capture result card, live and preview modes
// (UI-SPEC S8, D-01/D-03).
//
// Live mode: the settled live result in the fixed order (verdict, snapped
// values, trace, similar rows, near twin, earlier runs, teaching line, Delete /
// Reassign). Preview mode: the read-only dry-run of a drawn window (verdict,
// nothing-saved label, stale/resnap chips, snapped values, window echo, preview
// trace with the snapped markers and the chosen-window bracket, similar, near
// twin, Create) and the saved success block with Open Review. A failed,
// cancelled or interrupted capture shows its state word and the failure sentence
// in place of the values and offers only Delete. Emits `pg-delete`, `pg-reassign`,
// `pg-create` and `pg-open-review`.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import type { StringKey } from "../i18n/en.ts";
import {
  formatClockSec,
  formatDuration,
  formatEnergyWh,
  formatStep,
} from "../lib/format.ts";
import { absoluteTicks, previewStepMin } from "../lib/time.ts";
import type { CaptureSimilar, CaptureTraceAnswer, CaptureView, PreviewView } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";
import "./pg-trace-chart.ts";

const TRACE_PAD_S = 300;

interface SnappedSource {
  rise_ms: number | null;
  fall_ms: number | null;
  step_w: number | null;
  dur_s: number | null;
  energy_wh: number | null;
}

export class PgCaptureResult extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    mode: { type: String },
    view: { attribute: false },
    trace: { attribute: false },
    traceLoading: { type: Boolean },
    wide: { type: Boolean },
    disabled: { type: Boolean },
    preview: { attribute: false },
    previewLoading: { type: Boolean },
    stale: { type: Boolean },
    creating: { type: Boolean },
    createError: { type: String },
    saved: { attribute: false },
    resnap: { type: Boolean },
    createReady: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare mode: string;
  declare view: CaptureView | null;
  declare trace: CaptureTraceAnswer | null;
  declare traceLoading: boolean;
  declare wide: boolean;
  declare disabled: boolean;
  declare preview: PreviewView | null;
  declare previewLoading: boolean;
  declare stale: boolean;
  declare creating: boolean;
  declare createError: string | null;
  declare saved: { name: string | null } | null;
  declare resnap: boolean;
  declare createReady: boolean;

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
        margin: 0 0 16px;
      }

      h3:focus,
      p.status:focus {
        outline: none;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
      }

      .body {
        margin: 12px 0 0;
      }

      ul.flags {
        margin: 8px 0 0;
        padding-inline-start: 20px;
        color: var(--pg-text-2);
      }

      dl.values {
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 4px 16px;
        margin: 16px 0 0;
      }

      @container (max-width: 539px) {
        dl.values {
          grid-template-columns: 1fr;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
      }

      .trace-box {
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 108px;
        margin-top: 16px;
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text-2);
      }

      .ph {
        border-radius: 8px;
        background: var(--pg-chip);
      }

      .ph.verdict {
        height: 24px;
        width: 40%;
      }

      .ph.dl {
        height: 96px;
        margin-top: 16px;
      }

      .ph.chart {
        height: 160px;
        margin-top: 16px;
      }

      .similar-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 8px;
      }

      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }

      .alert {
        display: block;
        margin: 12px 0 0;
        color: var(--pg-danger);
      }

      .wrap {
        overflow-wrap: anywhere;
      }
    `,
  ];

  private _emit(name: string): void {
    this.dispatchEvent(new CustomEvent(name, { bubbles: true, composed: true }));
  }

  private get _failed(): boolean {
    const state = this.view?.state;
    return state === "failed" || state === "cancelled" || state === "interrupted";
  }

  private _stateWord(lang: Lang): string | null {
    switch (this.view?.state) {
      case "failed":
        return t(lang, "cap.live.state.failed");
      case "cancelled":
        return t(lang, "cap.live.state.cancelled");
      case "interrupted":
        return t(lang, "cap.live.state.interrupted");
      default:
        return null;
    }
  }

  /** The verdict sentence for a verdict/reason pair (S8 item 2). */
  private _sentence(lang: Lang, verdict: string, reasonCode: string | null): string {
    if (verdict === "none") {
      if (reasonCode === "no_off_edge") {
        return t(lang, "cap.live.failed.no_off_edge");
      }
      if (reasonCode === "no_edge_pair") {
        return t(lang, "cap.live.failed.no_edge_pair");
      }
    }
    return t(lang, `result.verdict_text.${verdict}` as StringKey);
  }

  private _renderTraceBox(lang: Lang) {
    if (this._failed || this.view?.rise_ms === null || this.view === null) {
      return nothing;
    }
    if (this.traceLoading) {
      return html`<div class="trace-box" aria-busy="true">
        <span class="pg-body">${t(lang, "common.loading")}</span>
      </div>`;
    }
    const answer = this.trace;
    if (answer === null || !answer.ok || answer.state !== "ok" || answer.trace === null) {
      const key =
        answer !== null && answer.ok && answer.state === "aged"
          ? "traces.aged_tile"
          : answer !== null && answer.ok && answer.state === "error"
            ? "chart.error"
            : "chart.empty";
      return html`<div class="trace-box">
        <span class="pg-body">${t(lang, key)}</span>
      </div>`;
    }
    const rise = this.view.rise_ms;
    const fall = this.view.fall_ms;
    const fromMs = rise !== null ? rise - TRACE_PAD_S * 1000 : null;
    const toMs =
      fall !== null ? fall + TRACE_PAD_S * 1000 : answer.trace.start_ms + answer.trace.step_ms;
    if (fromMs === null || toMs === null || toMs <= fromMs) {
      return html`<div class="trace-box">
        <span class="pg-body">${t(lang, "chart.empty")}</span>
      </div>`;
    }
    const plotPx = this.wide ? 662 : 238;
    const ticks = absoluteTicks(fromMs, toMs, this.tz, previewStepMin(plotPx, toMs - fromMs));
    return html`<pg-trace-chart
      mode="absolute"
      .trace=${answer.trace}
      .fromMs=${fromMs}
      .toMs=${toMs}
      .ticks=${ticks}
      .riseMs=${rise}
      .fallMsAbs=${fall}
      .maxW=${Math.max(answer.trace.max_w ?? 1, 1)}
      .tz=${this.tz}
      .lang=${lang}
      .ariaLabel=${t(lang, "result.heading_settled")}
    ></pg-trace-chart>`;
  }

  /** The S8 preview trace: the snapped markers plus the chosen-window bracket. */
  private _renderPreviewTrace(lang: Lang) {
    const preview = this.preview;
    const trace = preview?.trace ?? null;
    if (preview === null || trace === null || preview.rise_ms === null || preview.fall_ms === null) {
      return nothing;
    }
    const rise = preview.rise_ms;
    const fall = preview.fall_ms;
    const fromMs = rise - TRACE_PAD_S * 1000;
    const toMs = fall + TRACE_PAD_S * 1000;
    const plotPx = this.wide ? 662 : 238;
    const ticks = absoluteTicks(fromMs, toMs, this.tz, previewStepMin(plotPx, toMs - fromMs));
    return html`<pg-trace-chart
      mode="absolute"
      .trace=${trace}
      .fromMs=${fromMs}
      .toMs=${toMs}
      .ticks=${ticks}
      .riseMs=${rise}
      .fallMsAbs=${fall}
      .windowFromMs=${preview.window_start_ms}
      .windowToMs=${preview.window_end_ms}
      .maxW=${Math.max(trace.max_w ?? 1, 1)}
      .tz=${this.tz}
      .lang=${lang}
      .height=${this.wide ? 160 : 144}
      .ariaLabel=${t(lang, "result.heading_preview")}
    ></pg-trace-chart>`;
  }

  private _renderValues(lang: Lang, source: SnappedSource) {
    const na = t(lang, "common.na");
    const on = formatClockSec(source.rise_ms, this.tz) ?? na;
    const off = formatClockSec(source.fall_ms, this.tz) ?? na;
    const step = formatStep(source.step_w) ?? na;
    const duration = formatDuration(source.dur_s) ?? na;
    const energy = formatEnergyWh(lang, source.energy_wh) ?? na;
    return html`<dl class="values pg-body">
      <dt class="pg-term">${t(lang, "result.on")}</dt>
      <dd>${on}</dd>
      <dt class="pg-term">${t(lang, "result.off")}</dt>
      <dd>${off}</dd>
      <dt class="pg-term">${t(lang, "runs.col.step")}</dt>
      <dd>${step}</dd>
      <dt class="pg-term">${t(lang, "runs.col.duration")}</dt>
      <dd>${duration}</dd>
      <dt class="pg-term">${t(lang, "runs.col.energy")}</dt>
      <dd>${energy}</dd>
    </dl>`;
  }

  private _renderSimilar(lang: Lang, rows: CaptureSimilar[]) {
    return html`<h4 class="pg-heading">${t(lang, "result.similar_heading")}</h4>
      ${rows.length === 0
        ? html`<p class="body pg-body">${t(lang, "result.similar_none")}</p>`
        : rows.map(
            (row) => html`<div class="similar-row">
              <span class="pg-body wrap">${row.name ?? t(lang, "candidate.unnamed")}</span>
              <pg-chip
                .label=${row.kind === "device"
                  ? t(lang, "compare.kind_device")
                  : t(lang, "compare.kind_candidate")}
              ></pg-chip>
              <span class="pg-label"
                >${formatStep(row.step_w) ?? t(lang, "common.na")} ·
                ${formatDuration(row.dur_s) ?? t(lang, "common.na")}</span
              >
            </div>`,
          )}`;
  }

  private _renderTwin(
    lang: Lang,
    nearTwin: boolean,
    twin: { kind: string; name: string | null } | null | undefined,
  ) {
    if (!nearTwin || twin === null || twin === undefined) {
      return nothing;
    }
    const name = twin.name ?? t(lang, "candidate.unnamed");
    return html`<div class="body">
      <pg-chip .label=${t(lang, "result.twin")}></pg-chip>
      <pg-notice .label=${t(lang, "result.twin_text", { name })}></pg-notice>
    </div>`;
  }

  private _renderEarlier(lang: Lang) {
    const earlier = this.view?.earlier;
    if (earlier === null || earlier === undefined || earlier.n === null) {
      return html`<p class="body pg-label">${t(lang, "result.earlier_unavailable")}</p>`;
    }
    const days = earlier.days ?? 0;
    const key = earlier.n === 1 ? "result.earlier.one" : "result.earlier.other";
    return html`<p class="body pg-label">
      ${t(lang, key, { n: earlier.n, days })}
    </p>`;
  }

  private _renderTeaching(lang: Lang) {
    const attached = this.view?.attached_as;
    if (attached === "target_gone") {
      return html`<p class="body pg-label">${t(lang, "result.target_gone")}</p>`;
    }
    const key = attached === "not_teaching" ? "result.teaching_no" : "result.teaching_yes";
    return html`<p class="body pg-label">${t(lang, key)}</p>`;
  }

  private _renderActions(lang: Lang) {
    return html`<div class="actions">
      ${this._failed
        ? nothing
        : html`<pg-button
            variant="outlined"
            .label=${t(lang, "result.reassign")}
            .disabled=${this.disabled}
            @click=${() => this._emit("pg-reassign")}
          ></pg-button>`}
      <pg-button
        variant="outlined"
        .label=${t(lang, "result.delete")}
        .disabled=${this.disabled}
        @click=${() => this._emit("pg-delete")}
      ></pg-button>
    </div>`;
  }

  private _renderLive(lang: Lang) {
    const view = this.view;
    if (view === null) {
      return html`<section class="card">
        <h3 class="pg-heading">${t(lang, "result.heading_settled")}</h3>
        <p class="body pg-body">${t(lang, "cap.live.none")}</p>
      </section>`;
    }
    const stateWord = this._stateWord(lang);
    const chip = stateWord ?? t(lang, `result.verdict.${view.verdict ?? "none"}` as StringKey);
    const flags = view.flags;
    return html`<section class="card">
      <h3 class="pg-heading">${t(lang, "result.heading_settled")}</h3>
      <div class="row"><pg-chip .label=${chip}></pg-chip></div>
      <p class="body pg-body">${this._sentence(lang, view.verdict ?? "none", view.reason_code)}</p>
      ${!this._failed && flags.length > 0
        ? html`<ul class="flags pg-label">
            ${flags.map(
              (flag) => html`<li>${t(lang, `result.flag.${flag}` as StringKey)}</li>`,
            )}
          </ul>`
        : nothing}
      ${this._failed
        ? nothing
        : html`
            ${this._renderValues(lang, view)} ${this._renderTraceBox(lang)}
            ${this._renderSimilar(lang, view.similar)} ${this._renderTwin(lang, view.near_twin, view.twin)}
            ${this._renderEarlier(lang)} ${this._renderTeaching(lang)}
          `}
      ${this._renderActions(lang)}
    </section>`;
  }

  private _renderPreviewLoading(lang: Lang) {
    return html`<section class="card" aria-busy="true">
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${t(lang, "result.heading_preview")}
      </h3>
      <div class="ph verdict"></div>
      <div class="ph dl"></div>
      <div class="ph chart"></div>
    </section>`;
  }

  private _renderSaved(lang: Lang) {
    const name = this.saved?.name ?? t(lang, "candidate.unnamed");
    return html`<section class="card" id="pg-saved" tabindex="-1">
      <h3 class="pg-heading">${t(lang, "result.heading_preview")}</h3>
      <p class="body pg-body" role="status" id="pg-saved-msg">
        ${t(lang, "result.created", { name })}
      </p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${t(lang, "result.open_review")}
          @click=${() => this._emit("pg-open-review")}
        ></pg-button>
      </div>
    </section>`;
  }

  private _renderPreview(lang: Lang) {
    if (this.saved !== null) {
      return this._renderSaved(lang);
    }
    const preview = this.preview;
    if (preview === null) {
      // S8 Empty (preview): the card is simply not rendered until a preview exists.
      return this.previewLoading ? this._renderPreviewLoading(lang) : nothing;
    }
    const verdict = preview.verdict ?? "none";
    const busy = this.previewLoading || this.creating;
    const showWindow =
      preview.window_start_ms !== null && preview.window_end_ms !== null;
    return html`<section class="card" aria-busy=${busy ? "true" : nothing}>
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${t(lang, "result.heading_preview")}
      </h3>
      <div class="row">
        <pg-chip .label=${t(lang, `result.verdict.${verdict}` as StringKey)}></pg-chip>
        <span class="pg-label">${t(lang, "result.nothing_saved")}</span>
        ${this.stale
          ? html`<pg-chip .label=${t(lang, "result.stale_chip")}></pg-chip>`
          : nothing}
        ${this.resnap
          ? html`<pg-chip .label=${t(lang, "result.resnap_chip")}></pg-chip>`
          : nothing}
      </div>
      ${this.resnap
        ? html`<p class="body pg-body status" role="status" id="pg-resnap" tabindex="-1">
            ${t(lang, "result.resnap")}
          </p>`
        : nothing}
      <p class="body pg-body">${this._sentence(lang, verdict, preview.reason_code)}</p>
      ${preview.flags.length > 0
        ? html`<ul class="flags pg-label">
            ${preview.flags.map(
              (flag) => html`<li>${t(lang, `result.flag.${flag}` as StringKey)}</li>`,
            )}
          </ul>`
        : nothing}
      ${this._renderValues(lang, preview)}
      ${showWindow
        ? html`<p class="body pg-label">
            ${t(lang, "result.window_echo", {
              from: formatClockSec(preview.window_start_ms, this.tz) ?? "",
              to: formatClockSec(preview.window_end_ms, this.tz) ?? "",
            })}
          </p>`
        : nothing}
      ${this._renderPreviewTrace(lang)}
      ${this._renderSimilar(lang, preview.similar)}
      ${this._renderTwin(lang, preview.near_twin, preview.twin)}
      ${this.createError !== null
        ? html`<p class="alert pg-body" role="alert">${this.createError}</p>`
        : nothing}
      ${verdict === "none"
        ? html`<p class="body pg-label">${t(lang, "result.create_none_hint")}</p>`
        : html`<div class="actions">
            <pg-button
              variant="filled"
              .label=${t(lang, this.creating ? "result.create_pending" : "result.create")}
              .disabled=${!this.createReady}
              @click=${() => this._emit("pg-create")}
            ></pg-button>
          </div>`}
    </section>`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    if (this.mode === "preview") {
      return this._renderPreview(lang);
    }
    return this._renderLive(lang);
  }
}

if (!customElements.get("pg-capture-result")) {
  customElements.define("pg-capture-result", PgCaptureResult);
}
