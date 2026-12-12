// `pg-backfill-dialog`: the back-fill preview (Phase 15; D-10, BKF-02).
//
// Extends `PgDialog` like `pg-merge-undo-dialog`. While a job runs it shows the
// running body, the progress bar and a Cancel back-fill button, with the footer
// submit hidden. With a cached preview it shows the summary dl (energy to add,
// days covered, hours skipped, range) first, then the coverage rule, the
// device's validation chip, the estimate notice (unvalidated only), the plug
// notice (and the parent line when present), the dismissals and replace lines,
// the acknowledgement checkbox (unvalidated only), the Show/Hide disclosure and
// the per-day table (a gap day reads "{n} h skipped", a day without any kept
// hour reads No data, never 0). The submit is Write back-filled history, gated
// by writeDisabledReason, and submitDetail carries the acknowledgement boolean.
// No bar chart (D-10); every name and number is a Lit text binding (T-15-16).
import { css, html, nothing } from "lit";

import { t, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatRange, formatWhen } from "../lib/format.ts";
import { validationChip } from "../lib/devices-view.ts";
import { dayLabel, writeDisabledReason } from "../lib/backfill-view.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";
import type {
  BackfillDay,
  BackfillPreview,
  BackfillRecord,
  BackfillState,
  DeviceRow,
} from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";
import "./pg-progress.ts";

export class PgBackfillDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    tz: { type: String },
    state: { attribute: false },
    device: { attribute: false },
    _ack: { state: true },
    _expanded: { state: true },
  };

  declare tz: string;
  declare state: BackfillState | null;
  declare device: DeviceRow | null;

  private _ack = false;
  private _expanded = false;

  /** A fresh open starts with the acknowledgement unticked and the table hidden. */
  open(): void {
    this._ack = false;
    this._expanded = false;
    super.open();
  }

  protected cancelVariant(): ButtonVariant {
    return "outlined";
  }

  protected cancelLabelKey(): StringKey {
    return "bkf.dlg.close";
  }

  protected submitLabel(): string {
    return t(this.lang, this.pending ? "bkf.dlg.writing" : "bkf.dlg.write");
  }

  /** The submit only exists while a preview is on screen and no job runs: a
   *  running job's cached preview can still sit on `state.preview` (a state read
   *  may return a running job plus a stale cached preview), so a live job always
   *  hides the footer submit (review !38). */
  protected submitVisible(): boolean {
    if (this.state?.job?.state === "running") {
      return false;
    }
    return (this.state?.preview ?? null) !== null;
  }

  protected submitDisabled(): boolean {
    const preview = this.state?.preview ?? null;
    if (preview === null) {
      return true;
    }
    return writeDisabledReason(preview, this._ack) !== null;
  }

  protected submitDetail(): unknown {
    return { acknowledge: this._ack };
  }

  private _onCancelJob = (): void => {
    this.dispatchEvent(
      new CustomEvent("pg-backfill-cancel", { bubbles: true, composed: true }),
    );
  };

  private _onToggleDays = (): void => {
    this._expanded = !this._expanded;
  };

  private _onAck = (event: Event): void => {
    this._ack = (event.target as HTMLInputElement).checked;
    this.requestUpdate();
  };

  static styles = [
    ...PgDialog.styles,
    css`
      .grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 0;
      }

      .grid > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      .grid + .grid {
        margin-top: 8px;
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

      .progress {
        margin-top: 16px;
      }

      .actions {
        margin-top: 16px;
      }

      .coverage,
      .dismissals,
      .replace,
      .parent {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      pg-notice {
        margin-top: 8px;
      }

      .ack {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        margin-top: 8px;
        cursor: pointer;
      }

      /* A native checkbox keeps its semantics and keyboard behaviour; its hit
         target is 44 px (UI-SPEC item 46, the pg-merge-dialog pattern), while the
         .mark span draws the small box the row shows. The label wraps both, so
         the whole row stays clickable. */
      .ack input {
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        inline-size: 44px;
        block-size: 44px;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }

      .mark {
        flex: 0 0 auto;
        box-sizing: border-box;
        inline-size: 18px;
        block-size: 18px;
        border: 1px solid var(--pg-control-border);
        border-radius: 4px;
        background: var(--pg-surface);
      }

      .ack input:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .ack input:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        margin-top: 16px;
      }

      .days {
        width: 100%;
        table-layout: fixed;
        border-collapse: collapse;
        margin-top: 8px;
      }

      .days th,
      .days td {
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        text-align: start;
        overflow-wrap: anywhere;
      }

      .days .num {
        text-align: end;
        font-variant-numeric: tabular-nums;
      }
    `,
  ];

  private _row(lang: Lang, term: StringKey, value: string) {
    return html`<div>
      <dt class="pg-term">${t(lang, term)}</dt>
      <dd class="pg-body">${value}</dd>
    </div>`;
  }

  private _validationChip(lang: Lang) {
    if (this.device === null) {
      return nothing;
    }
    return html`<pg-chip
      .label=${t(lang, validationChip(this.device))}
    ></pg-chip>`;
  }

  private _daysTable(lang: Lang, days: BackfillDay[]) {
    const na = t(lang, "common.na");
    return html`<table class="days">
      <thead>
        <tr>
          <th class="pg-term" scope="col">${t(lang, "bkf.dlg.col_date")}</th>
          <th class="pg-term num" scope="col">${t(lang, "bkf.dlg.col_kwh")}</th>
          <th class="pg-term num" scope="col">
            ${t(lang, "bkf.dlg.col_coverage")}
          </th>
          <th class="pg-term" scope="col">${t(lang, "bkf.dlg.col_gaps")}</th>
        </tr>
      </thead>
      <tbody>
        ${days.map((day) => {
          const kwh =
            day.kwh === null
              ? t(lang, "bkf.dlg.no_data")
              : formatDecimal(lang, day.kwh, 2) ?? t(lang, "bkf.dlg.no_data");
          const coverage = `${
            formatDecimal(lang, day.coverage_pct, 0) ?? na
          } %`;
          const gaps = day.gap
            ? t(lang, "bkf.dlg.gap_hours", { n: day.skipped_hours })
            : t(lang, "bkf.dlg.no_gaps");
          return html`<tr>
            <td class="pg-body">${dayLabel(day.date, lang)}</td>
            <td class="pg-body num">${kwh}</td>
            <td class="pg-body num">${coverage}</td>
            <td class="pg-body">${gaps}</td>
          </tr>`;
        })}
      </tbody>
    </table>`;
  }

  private _previewBody(lang: Lang, preview: BackfillPreview) {
    const na = t(lang, "common.na");
    const record: BackfillRecord | null = this.state?.record ?? null;
    const kwh = formatDecimal(lang, preview.total_kwh, 2) ?? na;
    return html`
      <dl class="grid">
        ${this._row(lang, "bkf.dlg.total", t(lang, "bkf.kwh", { kwh }))}
        ${this._row(lang, "bkf.dlg.days", String(preview.days_covered))}
        ${this._row(lang, "bkf.dlg.skipped", String(preview.skipped_hours))}
        ${this._row(
          lang,
          "bkf.dlg.range",
          formatRange(
            preview.range_start_ms,
            preview.range_end_ms,
            this.tz,
            lang,
          ) ?? na,
        )}
      </dl>
      <p class="coverage pg-body">
        ${t(lang, "bkf.dlg.coverage", {
          pct: formatDecimal(lang, preview.coverage_min_pct, 0) ?? na,
        })}
      </p>
      <dl class="grid">
        <div>
          <dt class="pg-term">${t(lang, "bkf.dlg.validation")}</dt>
          <dd class="pg-body">${this._validationChip(lang)}</dd>
        </div>
      </dl>
      ${preview.unvalidated
        ? html`<pg-notice .label=${t(lang, "bkf.dlg.estimate")}></pg-notice>`
        : nothing}
      ${preview.plug_warning
        ? html`
            <pg-notice
              .label=${t(lang, "bkf.dlg.plug", {
                plugs: preview.plug_warning.plugs.join(", "),
              })}
            ></pg-notice>
            ${preview.plug_warning.parent
              ? html`<p class="parent pg-label">
                  ${t(lang, "bkf.dlg.plug_parent")}
                </p>`
              : nothing}
          `
        : nothing}
      <p class="dismissals pg-label">${t(lang, "bkf.dlg.dismissals")}</p>
      <p class="replace pg-label">${t(lang, "bkf.dlg.replace")}</p>
      ${preview.replaces_existing
        ? html`<p class="replace pg-label">
            ${t(lang, "bkf.dlg.replace_existing", {
              when: formatWhen(record?.written_at_ms, this.tz, lang) ?? na,
            })}
          </p>`
        : nothing}
      ${preview.unvalidated
        ? html`<label class="ack">
            <input
              type="checkbox"
              .checked=${this._ack}
              ?disabled=${this.pending}
              @change=${this._onAck}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="pg-body">${t(lang, "bkf.dlg.ack")}</span>
          </label>`
        : nothing}
      ${preview.row_count === 0
        ? html`<p class="empty pg-body">${t(lang, "bkf.dlg.empty")}</p>`
        : nothing}
      <pg-button
        class="toggle"
        variant="text"
        .ariaExpandedState=${this._expanded ? "true" : "false"}
        .label=${this._expanded
          ? t(lang, "bkf.dlg.days_hide")
          : t(lang, "bkf.dlg.days_show", { n: preview.days.length })}
        @click=${this._onToggleDays}
      ></pg-button>
      ${this._expanded ? this._daysTable(lang, preview.days) : nothing}
    `;
  }

  protected renderBody() {
    const lang = this.lang ?? "en";
    const job = this.state?.job ?? null;
    if (job !== null && job.state === "running") {
      return html`
        <p class="pg-body">${t(lang, "bkf.dlg.running_body")}</p>
        <pg-progress
          class="progress"
          .lang=${lang}
          .job=${job}
        ></pg-progress>
        <div class="actions">
          <pg-button
            variant="outlined"
            .label=${t(
              lang,
              this.pending ? "bkf.job.cancelling" : "bkf.job.cancel",
            )}
            .disabled=${this.pending}
            @click=${this._onCancelJob}
          ></pg-button>
        </div>
      `;
    }
    const preview = this.state?.preview ?? null;
    if (preview === null) {
      const key: StringKey =
        job?.state === "cancelled" ? "bkf.card.cancelled" : "bkf.card.failed";
      return html`<p class="pg-body">${t(lang, key)}</p>`;
    }
    return this._previewBody(lang, preview);
  }
}

if (!customElements.get("pg-backfill-dialog")) {
  customElements.define("pg-backfill-dialog", PgBackfillDialog);
}
