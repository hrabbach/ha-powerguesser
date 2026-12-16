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
import {
  hintActionLabels,
  hintChipLabel,
  hintFigures,
  hintView,
  type HintView,
} from "../lib/resembles-view.ts";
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

  // Whether the element that held focus when the last update began was one of
  // the hint buttons, so a read that removed the hint can move focus to the
  // heading instead of dropping it to `<body>` (S63, E5 empty; Antigravity
  // L344@1a2e6c69).
  private _hintButtonHadFocus = false;

  /** The `data-action` of the hint button that held focus when the last update
   *  began, so updated() can tell a removed Merge button from a removed hint
   *  (S63, E5; the Merge button hides on its own when the hinted device drops
   *  out of `mergeTargets`). */
  private _focusedHintAction: string | null = null;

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

        /* The S61 hint buttons stack full width below 600 px container width. */
        .resembles-actions {
          flex-direction: column;
        }

        .resembles-actions pg-button {
          width: 100%;
        }
      }

      /* The S61 resemblance block: 16 px below the actions row, neutral. */
      .resembles {
        margin-top: 16px;
      }

      .resembles-title {
        display: block;
        font-weight: 500;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      /* The S61 figures table: a real table, tabular figures, end-aligned values. */
      .resembles-table {
        width: 100%;
        margin-top: 8px;
        table-layout: auto;
        border-collapse: collapse;
        font-variant-numeric: tabular-nums;
      }

      .resembles-table th,
      .resembles-table td {
        padding-block: 8px;
        padding-inline-start: 16px;
        text-align: start;
      }

      .resembles-table th:first-child,
      .resembles-table td:first-child {
        padding-inline-start: 0;
      }

      .resembles-table thead th {
        color: var(--pg-text-2);
        border-bottom: 1px solid var(--pg-divider);
      }

      .resembles-table tbody tr {
        border-bottom: 1px solid var(--pg-divider);
      }

      .resembles-table tbody tr:last-child {
        border-bottom: none;
      }

      .resembles-table .row-head {
        color: var(--pg-text-2);
      }

      .resembles-table .value {
        text-align: end;
        white-space: nowrap;
      }

      .resembles-table .fig {
        white-space: nowrap;
      }

      /* The mini-labels carry the column header text on each value line in the
         narrow reflow; hidden while the table holds its columns (S61). */
      .resembles-table .mini {
        display: none;
      }

      .resembles-note {
        display: block;
        margin-top: 8px;
        color: var(--pg-text-2);
      }

      .resembles-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .resembles-actions pg-button {
        min-width: 0;
      }

      /* Below 540 px container width the 3-column table cannot hold its longest
         content in the notice text width: restyle the same table as stacked
         blocks, keep the thead for assistive technology and show the aria-hidden
         mini-labels on each value line (S61). */
      @container (max-width: 539px) {
        .resembles-table,
        .resembles-table thead,
        .resembles-table tbody,
        .resembles-table tr,
        .resembles-table th,
        .resembles-table td {
          display: block;
        }

        .resembles-table thead {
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

        .resembles-table tbody tr {
          margin-top: 8px;
          border-bottom: none;
        }

        .resembles-table tbody tr:first-child {
          margin-top: 0;
        }

        .resembles-table .value {
          display: flex;
          flex-wrap: wrap;
          column-gap: 8px;
          margin-top: 4px;
          padding-inline-start: 0;
          text-align: start;
          white-space: normal;
        }

        .resembles-table .mini {
          display: inline;
          color: var(--pg-text-2);
        }
      }

      /* The table keeps its row hairlines under forced colours (S61). */
      @media (forced-colors: active) {
        .resembles-table thead th,
        .resembles-table tbody tr {
          border-color: CanvasText;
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

  private _chips(lang: Lang, hint: HintView) {
    const row = this.row;
    const out = [];
    if (row.status === "preview" || row.status === "capture_preview") {
      out.push(html`<pg-chip preview .label=${t(lang, "chip.preview")}></pg-chip>`);
    }
    if (row.status === "capture_preview") {
      out.push(html`<pg-chip .label=${t(lang, "chip.capture")}></pg-chip>`);
    }
    // The resemblance hint chip sits immediately before Overlaps, from the same
    // view model as the row; the S61 block below repeats the string as its title
    // so the chip and the title can never disagree (S60, S63).
    if (hint.kind !== "none") {
      out.push(html`<pg-chip .label=${hintChipLabel(hint, lang)}></pg-chip>`);
    }
    if (hint.showOverlapsChip && row.overlaps !== null) {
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

  /** The S61 resemblance block: a neutral notice whose title is the same string
   *  as the row chip, holding the two devices' figures table and the note, with
   *  the text buttons below it on the card surface (D-08 as amended by D-16 b/c;
   *  MRG-08, MRG-09). Rendered only with a hint (E2 empty); the numbers and
   *  labels are text bindings and the block never holds a filled control. */
  private _resemblesBlock(lang: Lang, hint: HintView) {
    if (hint.kind === "none") {
      return nothing;
    }
    const actions = hintActionLabels(hint, lang);
    const figures = hintFigures(this.row, lang);
    const colThis = t(lang, "resembles.col_this");
    const colDevice = hint.device ?? t(lang, "resembles.col_device_unknown");
    const deviceName = hint.device ?? t(lang, "resembles.device_generic");
    return html`<div class="resembles">
      <pg-notice class="resembles-notice">
        <span class="resembles-title pg-body">${hintChipLabel(hint, lang)}</span>
        <table
          class="resembles-table"
          role="table"
          aria-label=${t(lang, "resembles.table_label", { device: deviceName })}
        >
          <thead role="rowgroup">
            <tr role="row">
              <th role="columnheader" scope="col"></th>
              <th role="columnheader" scope="col" class="pg-term">${colThis}</th>
              <th role="columnheader" scope="col" class="pg-term">
                ${colDevice}
              </th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            <tr role="row">
              <th role="rowheader" scope="row" class="row-head pg-term">
                ${t(lang, "profile.step")}
              </th>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${colThis}</span>
                <span class="fig pg-body">${figures.thisStep}</span>
              </td>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${colDevice}</span>
                <span class="fig pg-body">${figures.otherStep}</span>
              </td>
            </tr>
            <tr role="row">
              <th role="rowheader" scope="row" class="row-head pg-term">
                ${t(lang, "profile.duration")}
              </th>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${colThis}</span>
                <span class="fig pg-body">${figures.thisDuration}</span>
              </td>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${colDevice}</span>
                <span class="fig pg-body">${figures.otherDuration}</span>
              </td>
            </tr>
          </tbody>
        </table>
        <span class="resembles-note pg-label">${t(lang, "resembles.note")}</span>
      </pg-notice>
      <div class="resembles-actions">
        <pg-button
          data-action="resembles-compare"
          variant="text"
          .label=${actions.compare}
          .disabled=${this.disabled}
          @click=${() => this._emitAction("compare-resembles")}
        ></pg-button>
        ${hint.canMerge
          ? html`<pg-button
              data-action="resembles-merge"
              variant="text"
              .label=${actions.merge}
              .disabled=${this.disabled}
              @click=${() => this._emitAction("merge-resembles")}
            ></pg-button>`
          : nothing}
      </div>
    </div>`;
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

  /** Before the DOM changes, record whether one of the hint buttons had focus
   *  (and which one), so updated() can recover the focus if that button is gone
   *  (S63, E5). */
  protected willUpdate(): void {
    const active = (this.renderRoot as ShadowRoot).activeElement as
      | HTMLElement
      | null;
    const action = active?.getAttribute("data-action") ?? "";
    this._hintButtonHadFocus = action.startsWith("resembles-");
    this._focusedHintAction = this._hintButtonHadFocus ? action : null;
  }

  /** Move focus to the heading when a read removed the hint button that had
   *  focus — the whole hint, or just the Merge button it was on — so focus never
   *  silently drops to `<body>` (S63, E5 empty). Reading `activeElement` here
   *  would see a detached node, hence the willUpdate flags (Antigravity
   *  L344@1a2e6c69). A cleared `row` renders nothing, so the heading lookup is a
   *  no-op rather than a `hintView` dereference of it. */
  protected updated(): void {
    if (!this._hintButtonHadFocus) {
      return;
    }
    const hint = this.row ? hintView(this.row, this.mergeTargets ?? []) : null;
    const focusedAction = this._focusedHintAction;
    this._hintButtonHadFocus = false;
    this._focusedHintAction = null;
    if (
      !hint ||
      hint.kind === "none" ||
      (focusedAction === "resembles-merge" && !hint.canMerge)
    ) {
      const heading = this.renderRoot.querySelector("h2") as HTMLElement | null;
      heading?.focus();
    }
  }

  protected render() {
    if (!this.row) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const hint = hintView(this.row, this.mergeTargets ?? []);
    const chips = this._chips(lang, hint);
    const preview = this.row.status !== "validated";
    return html`
      <div class="cards">
        <section class="card">
          <h2 class="name pg-display" tabindex="-1">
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
          ${this._resemblesBlock(lang, hint)}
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
