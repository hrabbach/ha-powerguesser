// `pg-candidate-detail`: the detail pane (UI-SPEC Candidate detail, E2).
//
// This task renders the header card only: the name (Display 20/500), the same
// chip set as the row, the key-figures line (Body) and the preview note. The
// actions row arrives in plans 10-07/10-08 and the Evidence card in this plan's
// Task 2 (rendered below the header card, 32 px apart). Names and every string
// are text bindings from the tables (D-06, D-07); the name wraps with
// `overflow-wrap: anywhere; unicode-bidi: isolate` so a hostile or long name
// cannot push out the surrounding text.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatPercent, formatWhen } from "../lib/format.ts";
import { outcomeReasonKey } from "../lib/devices-view.ts";
import { mergeOffered } from "../lib/ui-state.ts";
import { type CandidateRow, type Evidence, type MergeTarget } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";
import "./pg-evidence.ts";
import "./pg-traces.ts";
import type { PgEvidence } from "./pg-evidence.ts";
import type { PgTraces } from "./pg-traces.ts";

export class PgCandidateDetail extends LitElement {
  static properties = {
    lang: { type: String },
    row: { attribute: false },
    evidence: { attribute: false },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    checking: { type: Boolean },
    // The number of visible candidates: Merge is offered only above one (E2).
    visibleCount: { type: Number },
    // The eligible confirmed switched devices for S26 (D-09); empty hides the
    // "Merge into device…" control.
    mergeTargets: { attribute: false },
    // Every action is disabled (and stays focusable) while disconnected or a
    // request is in flight (UI-SPEC Banners Offline; threat T-10-26).
    disabled: { type: Boolean },
    // The start_ms whose dismissal is in flight (UI-SPEC S17 loading).
    pendingStart: { type: Number },
    // The tombstone id whose restore is in flight (UI-SPEC S21 loading).
    pendingRestoreId: { type: String },
    // Offline: the Dismiss buttons are aria-disabled.
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare row: CandidateRow;
  declare evidence: Evidence | null;
  declare tz: string;
  declare checking: boolean;
  declare visibleCount: number;
  declare mergeTargets: MergeTarget[];
  declare disabled: boolean;
  declare pendingStart: number | null;
  declare pendingRestoreId: string | null;
  declare offline: boolean;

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

      .name {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .figures {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      /* The S30 outcome notice: neutral, between the chips and the figures. */
      .outcome {
        margin-top: 8px;
      }

      .outcome-title,
      .outcome-reason,
      .outcome-meta {
        display: block;
        overflow-wrap: anywhere;
      }

      .outcome-title {
        font-weight: 500;
        unicode-bidi: isolate;
      }

      .outcome-reason {
        margin-top: 4px;
      }

      .outcome-meta {
        margin-top: 4px;
        color: var(--pg-text-2);
        font-variant-numeric: tabular-nums;
      }

      .preview-note {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(144px, 1fr));
        gap: 8px;
        margin-top: 16px;
      }

      .actions pg-button {
        min-width: 0;
      }

      /* Confirm spans the full row below 600 px container width (UI-SPEC E2). */
      @container (max-width: 599px) {
        .actions .confirm {
          grid-column: 1 / -1;
        }
      }
    `,
  ];

  /** Re-read the Power traces card in place (the panel's toolbar Refresh, UI-SPEC
   *  S2 Stale). A no-op before the card has loaded anything. */
  refreshTraces(): void {
    const traces = this.renderRoot.querySelector("pg-traces") as {
      refresh?: () => void;
    } | null;
    traces?.refresh?.();
  }

  private _tracesEl(): PgTraces | null {
    return this.renderRoot.querySelector("pg-traces");
  }

  /** Forward tile focus to the Power traces card (UI-SPEC S18 focus). */
  focusTile(startMs: number): void {
    this._tracesEl()?.focusTile(startMs);
  }

  /** Forward the traces heading focus (UI-SPEC S18 focus). */
  focusTracesHeading(): void {
    this._tracesEl()?.focusHeading();
  }

  /** Move focus to the named action button (UI-SPEC Selection and focus):
   *  Rename keeps the selection and returns focus to the Rename button. */
  focusAction(action: string): void {
    const host = this.renderRoot.querySelector(
      `pg-button[data-action="${action}"]`,
    ) as HTMLElement | null;
    if (!host) {
      return;
    }
    const button = host.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement).focus();
  }

  private _evidenceEl(): PgEvidence | null {
    return this.renderRoot.querySelector("pg-evidence");
  }

  /** Forward focus to the runs table through the Evidence card (UI-SPEC S17). */
  focusRun(startMs: number): void {
    this._evidenceEl()?.focusRun(startMs);
  }

  /** Forward focus to the runs heading through the Evidence card (S17). */
  focusHeading(): void {
    this._evidenceEl()?.focusHeading();
  }

  /** Forward focus to a dismissed row's Restore button (UI-SPEC S21). */
  focusRestore(id: string): void {
    this._evidenceEl()?.focusRestore(id);
  }

  /** Forward focus to the dismissed list's disclosure button (UI-SPEC S21). */
  focusDisclosure(): void {
    this._evidenceEl()?.focusDisclosure();
  }

  /** Tell the panel an action button was pressed ("rename", "confirm", ...). */
  private _emitAction(action: string): void {
    this.dispatchEvent(
      new CustomEvent("pg-action", {
        detail: action,
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _chips(lang: Lang) {
    const row = this.row;
    const out = [];
    if (row.status === "preview" || row.status === "capture_preview") {
      out.push(html`<pg-chip preview .label=${t(lang, "chip.preview")}></pg-chip>`);
    }
    if (row.status === "capture_preview") {
      out.push(html`<pg-chip .label=${t(lang, "chip.capture")}></pg-chip>`);
    }
    if (row.overlaps !== null) {
      const label = row.overlaps.device
        ? t(lang, "chip.overlaps", { device: row.overlaps.device })
        : t(lang, "chip.overlaps_unknown");
      out.push(html`<pg-chip .label=${label}></pg-chip>`);
    }
    if (row.similar_dismissed) {
      out.push(html`<pg-chip .label=${t(lang, "chip.similar_dismissed")}></pg-chip>`);
    }
    if (row.aliases_count > 0) {
      out.push(
        html`<pg-chip .label=${t(lang, "chip.merged", { n: row.aliases_count })}></pg-chip>`,
      );
    }
    if (row.plug_session_active) {
      out.push(html`<pg-chip .label=${t(lang, "chip.plug_session")}></pg-chip>`);
    }
    return out;
  }

  /** The key-figures line: validated shares, a preview share, or a capture count. */
  private _figures(lang: Lang): string {
    const na = t(lang, "common.na");
    const row = this.row;
    if (row.status === "capture_preview") {
      return row.examples === null
        ? na
        : tn(lang, "detail.examples", row.examples);
    }
    const train = formatPercent(lang, row.share_train) ?? na;
    if (row.status === "validated") {
      return t(lang, "detail.share_validated", {
        train,
        val: formatPercent(lang, row.share_val) ?? na,
      });
    }
    return t(lang, "detail.share_preview", { train });
  }

  /** The S30 merge outcome notice (D-02), shown between the chips and the key
   *  figures: the title, the reason sentence and the date (plus the scores for
   *  the three scored codes). Every value is a text binding. */
  private _outcome(lang: Lang) {
    const outcome = this.row.merge_outcome;
    if (outcome == null) {
      return nothing;
    }
    const na = t(lang, "common.na");
    const title = outcome.target_name
      ? t(lang, "mrg.out.title", { device: outcome.target_name })
      : t(lang, "mrg.out.title_noname");
    const reason = t(lang, outcomeReasonKey(outcome.reason), {
      code: outcome.reason ?? na,
    });
    const when = formatWhen(outcome.at_ms, this.tz, lang) ?? na;
    // Scores appear only for the three scored codes (S30, D-02).
    const scored =
      outcome.reason === "gate_failed" ||
      outcome.reason === "ab_failed" ||
      outcome.reason === "retention_failed";
    const meta = scored
      ? `${when} \u00B7 ${t(lang, "mrg.out.scores", {
          current: formatDecimal(lang, outcome.current_S, 4) ?? na,
          new: formatDecimal(lang, outcome.new_S, 4) ?? na,
        })}`
      : when;
    return html`<pg-notice class="outcome">
      <span class="outcome-title pg-body">${title}</span>
      <span class="outcome-reason pg-body">${reason}</span>
      <span class="outcome-meta pg-label">${meta}</span>
    </pg-notice>`;
  }

  protected render() {
    if (!this.row) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const chips = this._chips(lang);
    const preview = this.row.status !== "validated";
    return html`
      <div class="cards">
        <section class="card">
          <h2 class="name pg-display">
            ${this.row.name ?? t(lang, "candidate.unnamed")}
          </h2>
          ${chips.length ? html`<div class="chips">${chips}</div>` : nothing}
          ${this._outcome(lang)}
          <p class="figures pg-body">${this._figures(lang)}</p>
          ${preview
            ? html`<p class="preview-note pg-label">
                ${t(lang, "detail.preview_note")}
              </p>`
            : nothing}
          <div class="actions">
            ${this.row.confirmable
              ? html`<pg-button
                  class="confirm"
                  data-action="confirm"
                  variant="filled"
                  .label=${t(lang, "action.confirm")}
                  .disabled=${this.disabled}
                  @click=${() => this._emitAction("confirm")}
                ></pg-button>`
              : nothing}
            <pg-button
              data-action="rename"
              variant="outlined"
              .label=${t(lang, "action.rename")}
              .disabled=${this.disabled}
              @click=${() => this._emitAction("rename")}
            ></pg-button>
            ${mergeOffered(this.visibleCount ?? 0)
              ? html`<pg-button
                  data-action="merge"
                  variant="outlined"
                  .label=${t(lang, "action.merge")}
                  .disabled=${this.disabled}
                  @click=${() => this._emitAction("merge")}
                ></pg-button>`
              : nothing}
            ${this.row.kind === "switched" && (this.mergeTargets ?? []).length > 0
              ? html`<pg-button
                  data-action="merge-device"
                  variant="outlined"
                  .label=${t(lang, "action.merge_device")}
                  .disabled=${this.disabled}
                  @click=${() => this._emitAction("merge-device")}
                ></pg-button>`
              : nothing}
            <pg-button
              data-action="compare"
              variant="outlined"
              .label=${t(lang, "action.compare")}
              .disabled=${this.disabled}
              @click=${() => this._emitAction("compare")}
            ></pg-button>
            <pg-button
              data-action="dismiss"
              variant="outlined"
              .label=${t(lang, "action.dismiss")}
              .disabled=${this.disabled}
              @click=${() => this._emitAction("dismiss")}
            ></pg-button>
          </div>
        </section>
        <section class="card">
          <pg-traces
            .lang=${lang}
            .tz=${this.tz}
            .kind=${"candidate"}
            .id=${this.row.signature_id}
            .evidence=${this.evidence}
            .disabled=${this.disabled}
            .pendingStart=${this.pendingStart}
          ></pg-traces>
        </section>
        <section class="card">
          <pg-evidence
            .lang=${lang}
            .tz=${this.tz}
            .evidence=${this.evidence}
            .checking=${this.checking}
            .targetKey=${"candidate:" + this.row.signature_id}
            .pendingStart=${this.pendingStart}
            .pendingRestoreId=${this.pendingRestoreId}
            .offline=${this.offline}
          ></pg-evidence>
        </section>
      </div>
    `;
  }
}

if (!customElements.get("pg-candidate-detail")) {
  customElements.define("pg-candidate-detail", PgCandidateDetail);
}
