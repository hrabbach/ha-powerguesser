// `pg-backfill-card`: the device detail's Back-filled history card (Phase 15;
// D-11). Rendered by pg-device-detail only when backfillCardState(...) is not
// none, so it covers every back-fill state: a running job (heading, progress bar
// and Cancel back-fill, plus the record lines when a record exists), a ready
// preview (the ready sentence and Review back-fill…), a failed or cancelled job
// (its sentence and Try again), and a written or writing record (the range, the
// written date, the energy added, the Stale / Not verified chip with its note,
// and Run again… / Remove back-filled history…). With entity_missing both action
// buttons are disabled and carry the note as their visible description. Every
// action is a bubbling, composed event the panel owns; nothing fires while
// offline. Names and numbers are text bindings (T-15-16).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatRange, formatWhen } from "../lib/format.ts";
import { backfillCardState, type BackfillCardState } from "../lib/backfill-view.ts";
import type { StringKey } from "../i18n/en.ts";
import type { BackfillRecord, BackfillState, DeviceBackfill } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";
import "./pg-progress.ts";

export class PgBackfillCard extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    // The detail's back-fill block, or null (D-11).
    block: { attribute: false },
    // The device's back-fill state, or null (D-08).
    state: { attribute: false },
    // "cancel" while a cancel is in flight, so the button reads Cancelling… (D-08).
    pending: { type: String },
    // Offline: every action stays focusable but reads aria-disabled.
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare block: DeviceBackfill | null;
  declare state: BackfillState | null;
  declare pending: string | null;
  declare offline: boolean;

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

      .heading {
        margin: 0;
      }

      .body {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .progress {
        margin-top: 8px;
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 8px 0 0;
      }

      .grid > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 600px) {
        .grid {
          grid-template-columns: 1fr 1fr;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      pg-notice {
        margin-top: 8px;
      }

      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }

      /* Actions are auto width and left-aligned; full width below 600 px. */
      .actions pg-button {
        max-width: 100%;
      }

      @container (max-width: 599px) {
        .actions {
          flex-direction: column;
        }

        .actions pg-button {
          width: 100%;
        }
      }
    `,
  ];

  private _card(): BackfillCardState {
    return backfillCardState(this.block, this.state);
  }

  private _record(): BackfillRecord | null {
    return this.state?.record ?? this.block?.record ?? null;
  }

  private _emit(name: string): void {
    if (this.offline) {
      return;
    }
    this.dispatchEvent(new CustomEvent(name, { bubbles: true, composed: true }));
  }

  private _onCancel = (): void => this._emit("pg-backfill-cancel");
  private _onReview = (): void => this._emit("pg-backfill-review");
  private _onRetry = (): void => this._emit("pg-backfill-retry");
  private _onRerun = (): void => this._emit("pg-backfill-rerun");
  private _onRemoveOpen = (): void => this._emit("pg-backfill-remove-open");

  private _row(lang: Lang, term: StringKey, value: string) {
    return html`<div>
      <dt class="pg-term">${t(lang, term)}</dt>
      <dd class="pg-body">${value}</dd>
    </div>`;
  }

  private _recordRows(lang: Lang, record: BackfillRecord) {
    const na = t(lang, "common.na");
    return html`<dl class="grid">
      ${this._row(
        lang,
        "bkf.card.range",
        formatRange(record.range_start_ms, record.range_end_ms, this.tz, lang) ?? na,
      )}
      ${this._row(
        lang,
        "bkf.card.written",
        formatWhen(record.written_at_ms, this.tz, lang) ?? na,
      )}
      ${this._row(
        lang,
        "bkf.card.total",
        t(lang, "bkf.kwh", { kwh: formatDecimal(lang, record.total_kwh, 2) ?? na }),
      )}
    </dl>`;
  }

  private _running(lang: Lang) {
    const job = this.state?.job ?? null;
    const record = this._record();
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "bkf.card.heading_job")}</h3>
      ${job
        ? html`<pg-progress
            class="progress"
            .lang=${lang}
            .job=${job}
          ></pg-progress>`
        : nothing}
      ${record ? this._recordRows(lang, record) : nothing}
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${t(
            lang,
            this.pending === "cancel" ? "bkf.job.cancelling" : "bkf.job.cancel",
          )}
          .disabled=${this.offline || this.pending === "cancel"}
          @click=${this._onCancel}
        ></pg-button>
      </div>
    </section>`;
  }

  private _ready(lang: Lang) {
    const na = t(lang, "common.na");
    const preview = this.state?.preview ?? null;
    const kwh = preview
      ? formatDecimal(lang, preview.total_kwh, 2) ?? na
      : na;
    const days = preview ? preview.days_covered : 0;
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "bkf.card.heading")}</h3>
      <p class="body pg-body">
        ${t(lang, "bkf.card.ready", { kwh, days })}
      </p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${t(lang, "bkf.card.review")}
          .disabled=${this.offline}
          @click=${this._onReview}
        ></pg-button>
      </div>
    </section>`;
  }

  private _terminal(lang: Lang, card: "failed" | "cancelled") {
    const key: StringKey =
      card === "failed" ? "bkf.card.failed" : "bkf.card.cancelled";
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "bkf.card.heading")}</h3>
      <p class="body pg-body">${t(lang, key)}</p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${t(lang, "bkf.card.retry")}
          .disabled=${this.offline}
          @click=${this._onRetry}
        ></pg-button>
      </div>
    </section>`;
  }

  private _recordCard(lang: Lang, card: "written" | "writing") {
    const record = this._record();
    if (record === null) {
      return nothing;
    }
    const missing = record.entity_missing;
    const note = missing ? t(lang, "bkf.card.entity_missing") : "";
    const writing = card === "writing";
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "bkf.card.heading")}</h3>
      <div class="chips">
        ${writing
          ? html`<pg-chip .label=${t(lang, "bkf.chip.unverified")}></pg-chip>`
          : record.stale
            ? html`<pg-chip .label=${t(lang, "bkf.chip.stale")}></pg-chip>`
            : nothing}
      </div>
      ${this._recordRows(lang, record)}
      ${writing
        ? html`<pg-notice
            .label=${t(lang, "bkf.card.unverified_note")}
          ></pg-notice>`
        : record.stale
          ? html`<pg-notice .label=${t(lang, "bkf.card.stale_note")}></pg-notice>`
          : nothing}
      ${missing
        ? html`<pg-notice .label=${t(lang, "bkf.card.entity_missing")}></pg-notice>`
        : nothing}
      <div class="actions">
        ${writing
          ? nothing
          : html`<pg-button
              variant="outlined"
              .label=${t(lang, "bkf.card.rerun")}
              .disabled=${this.offline || missing}
              .description=${note}
              @click=${this._onRerun}
            ></pg-button>`}
        <pg-button
          variant="outlined"
          .label=${t(lang, "bkf.card.remove")}
          .disabled=${this.offline || missing}
          .description=${note}
          @click=${this._onRemoveOpen}
        ></pg-button>
      </div>
    </section>`;
  }

  protected render() {
    const card = this._card();
    if (card === "none") {
      return nothing;
    }
    const lang = this.lang ?? "en";
    if (card === "running") {
      return this._running(lang);
    }
    if (card === "ready") {
      return this._ready(lang);
    }
    if (card === "failed" || card === "cancelled") {
      return this._terminal(lang, card);
    }
    return this._recordCard(lang, card);
  }
}

if (!customElements.get("pg-backfill-card")) {
  customElements.define("pg-backfill-card", PgBackfillCard);
}
