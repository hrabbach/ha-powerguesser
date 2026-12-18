// `pg-devices-tab`: the Devices tab body (UI-SPEC S12/S13, D-14, D-15).
//
// Presentational: the root owns the device list read, the detail read and the
// selection, and passes them in. This element renders the list states
// (`listView`), the two-pane layout (>= 840 px: the sticky list pane left, the
// detail right) and the device detail. It emits `pg-select` (a row clicked,
// device uuid), `pg-retry` (list retry), `pg-report-retry` (validation-report
// retry) and `pg-check` (detail retry). Every string comes from the tables
// (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { listView, type ListView } from "../lib/ui-state.ts";
import {
  type BackfillState,
  type CompareView,
  type DeviceDetail,
  type DeviceRow,
  type HomeAssistant,
  type MergeUndo,
  type ReportView,
} from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-compare.ts";
import "./pg-device-detail.ts";
import "./pg-device-list.ts";
import "./pg-settings-phases-card.ts";
import "./pg-settings-sessions-card.ts";
import "./pg-validation-report.ts";

export class PgDevicesTab extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    wide: { type: Boolean },
    rows: { attribute: false },
    loading: { type: Boolean },
    error: { type: String },
    selected: { type: String },
    detail: { attribute: false },
    detailLoading: { type: Boolean },
    detailError: { type: String },
    report: { attribute: false },
    reportLoading: { type: Boolean },
    reportError: { type: String },
    compare: { attribute: false },
    checking: { type: Boolean },
    disabled: { type: Boolean },
    proposalPending: { type: String },
    proposalError: { type: String },
    offline: { type: Boolean },
    // The undoable or blocked merge forwarded to the detail (D-15, S29).
    mergeUndo: { attribute: false },
    // The device's back-fill read state, or null (Phase 15; D-08). The detail is
    // rendered only here, so every back-fill property passes through this tab.
    backfillState: { attribute: false },
    // The in-flight back-fill action ("cancel" while a cancel runs), or null.
    backfillPending: { attribute: false },
    // The start_ms whose occurrence dismissal is in flight (UI-SPEC S17).
    pendingStart: { type: Number },
    // The tombstone id whose occurrence restore is in flight (UI-SPEC S21).
    pendingRestoreId: { type: String },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare tz: string;
  declare wide: boolean;
  declare rows: DeviceRow[] | null;
  declare loading: boolean;
  declare error: string | null;
  declare selected: string | null;
  declare detail: DeviceDetail | null;
  declare detailLoading: boolean;
  declare detailError: string | null;
  declare report: ReportView | null;
  declare reportLoading: boolean;
  declare reportError: string | null;
  declare compare: CompareView | null;
  declare checking: boolean;
  declare disabled: boolean;
  declare proposalPending: "accept" | "discard" | null;
  declare proposalError: string | null;
  declare offline: boolean;
  declare mergeUndo: MergeUndo | null;
  declare backfillState: BackfillState | null;
  declare backfillPending: string | null;
  declare pendingStart: number | null;
  declare pendingRestoreId: string | null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .two-pane {
        display: grid;
        grid-template-columns: 360px minmax(0, 1fr);
        gap: 24px;
        align-items: start;
      }

      .tab-body {
        margin-top: 32px;
      }

      /* The Settings area (S77, S70): 32 px below the block above it, whose own
         16 px gap puts the h2 16 px above the first card. UI-SPEC "Layout and
         Placement" and matrix 127 pin the 32 px for BOTH tabs; the Training tab
         gets it from the page gap, this tab from this margin. */
      .settings-area {
        display: flex;
        flex-direction: column;
        gap: 16px;
        margin-top: 32px;
      }

      .settings-heading {
        margin: 0;
      }

      .list-pane {
        position: sticky;
        top: 24px;
        max-height: calc(100dvh - 56px - 48px - 48px);
        overflow-y: auto;
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .skeleton-row {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-placeholder {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-error {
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

  private _onRetry(): void {
    this.dispatchEvent(
      new CustomEvent("pg-retry", { bubbles: true, composed: true }),
    );
  }

  private _onReportRetry = (event: Event): void => {
    // The report's retry is not the list retry: stop the shared pg-retry
    // pattern from swallowing it and re-emit it under its own name so the
    // panel reloads the report (review !26).
    event.stopPropagation();
    this.dispatchEvent(
      new CustomEvent("pg-report-retry", { bubbles: true, composed: true }),
    );
  };

  private _onCheck(): void {
    this.dispatchEvent(
      new CustomEvent("pg-check", { bubbles: true, composed: true }),
    );
  }

  /** Move focus to the validation report card's heading (the Training tab's
   *  `devices-report` navigation, S57/S59, D-24). The report card is rendered at
   *  the top of this tab, so its heading exists as soon as this tab has rendered;
   *  its own render is awaited first, then the card's `focusHeading` focuses the
   *  `tabindex="-1"` heading (20-08). */
  focusReportHeading(): void {
    void this.updateComplete.then(async () => {
      const card = this.renderRoot.querySelector("pg-validation-report") as
        | (HTMLElement & {
            updateComplete: Promise<unknown>;
            focusHeading(): void;
          })
        | null;
      if (card === null) {
        return;
      }
      await card.updateComplete;
      card.focusHeading();
    });
  }

  /** Re-read both Devices-tab settings cards in place (S70 "Refresh and sibling
   *  rule"; 22-UI-REVIEW Top 3 #3). The toolbar Refresh used to reload only the
   *  list, the report and the detail, so `settings/phases/state` and
   *  `sessions/state` were never requested on this tab and both cards went stale;
   *  this mirrors `pg-training-tab.refresh()`. Each card applies the pristine
   *  rule itself (`rebaseOnRead`): a pristine card re-bases from the read, a dirty
   *  one keeps its draft and its held `expect` token. */
  refresh(): void {
    this._refreshSettingsCards();
  }

  /** A Devices-tab settings card saved its section (S70): fan a re-read out to
   *  every mounted card, exactly as the Training tab does. */
  private _onSettingsSaved = (): void => {
    this._refreshSettingsCards();
  };

  /** Every mounted Devices-tab settings card re-reads its own state. */
  private _refreshSettingsCards(): void {
    this.renderRoot
      .querySelectorAll<HTMLElement & { refresh: () => Promise<void> }>(
        "pg-settings-phases-card, pg-settings-sessions-card",
      )
      .forEach((card) => {
        void card.refresh();
      });
  }

  private _renderList(lang: Lang, view: ListView<DeviceRow>) {
    return html`<div class="list-pane" aria-busy=${view.busy ? "true" : nothing}>
      ${view.busy
        ? html`<span class="visually-hidden">${t(lang, "common.loading")}</span>`
        : nothing}
      <pg-device-list
        .lang=${lang}
        .rows=${view.rows}
        .total=${view.rows.length}
        .selected=${this.selected}
      ></pg-device-list>
    </div>`;
  }

  private _renderLoading(lang: Lang) {
    return html`
      <section class="state" aria-busy="true">
        <span class="visually-hidden">${t(lang, "common.loading")}</span>
        <div class="skeleton" aria-hidden="true">
          ${[0, 1, 2, 3].map(() => html`<div class="skeleton-row"></div>`)}
        </div>
      </section>
    `;
  }

  private _renderError(lang: Lang) {
    return html`
      <section class="state">
        <h2 class="pg-heading">${t(lang, "dev.error_heading")}</h2>
        <p class="state-body pg-body">${t(lang, "error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${t(lang, "error.retry")}
          @click=${this._onRetry}
        ></pg-button>
      </section>
    `;
  }

  private _renderNotLoaded(lang: Lang) {
    return html`
      <section class="state">
        <p class="state-body pg-body">${t(lang, "error.not_loaded")}</p>
      </section>
    `;
  }

  private _renderForbidden(lang: Lang) {
    return html`
      <section class="state">
        <h2 class="pg-heading">${t(lang, "forbidden.heading")}</h2>
        <p class="state-body pg-body">${t(lang, "forbidden.body")}</p>
      </section>
    `;
  }

  private _renderEmpty(lang: Lang) {
    return html`
      <section class="state">
        <h2 class="pg-heading">${t(lang, "dev.empty.heading")}</h2>
        <p class="state-body pg-body">${t(lang, "dev.empty.body")}</p>
      </section>
    `;
  }

  /** The detail pane: the loaded detail, its loading placeholder, its error block
   *  or the select-a-device message (UI-SPEC S13 states). */
  private _renderDetail(lang: Lang) {
    if (this.detail !== null && this.detail.device.uuid === this.selected) {
      return html`<pg-device-detail
        .lang=${lang}
        .tz=${this.tz}
        .device=${this.detail.device}
        .validation=${this.detail.validation}
        .drift=${this.detail.drift}
        .evidence=${this.detail.evidence}
        .checking=${this.checking}
        .disabled=${this.disabled}
        .proposal=${this.detail.proposal}
        .proposalPending=${this.proposalPending}
        .proposalError=${this.proposalError}
        .offline=${this.offline}
        .pendingMerge=${this.detail.pending_merge}
        .mergeUndo=${this.detail.merge_undo}
        .versions=${this.detail.versions ?? []}
        .activeV=${this.detail.active_v}
        .nameExpect=${this.detail.name_expect ?? null}
        .backfill=${this.detail.backfill ?? { record: null, running: false }}
        .backfillState=${this.backfillState}
        .backfillPending=${this.backfillPending}
        .pendingStart=${this.pendingStart}
        .pendingRestoreId=${this.pendingRestoreId}
      ></pg-device-detail>`;
    }
    if (this.detailLoading) {
      return html`
        <div aria-busy="true">
          <span class="visually-hidden">${t(lang, "common.loading")}</span>
          <div class="detail-placeholder" aria-hidden="true"></div>
        </div>
      `;
    }
    if (this.detailError !== null) {
      return html`
        <div class="detail-error">
          <p class="pg-body">${t(lang, "error.generic", { code: this.detailError })}</p>
          <pg-button
            variant="text"
            .label=${t(lang, "error.retry")}
            @click=${this._onCheck}
          ></pg-button>
        </div>
      `;
    }
    return html`<p class="pg-body">${t(lang, "dev.detail_empty")}</p>`;
  }

  private _renderPopulated(lang: Lang, view: ListView<DeviceRow>) {
    const pane =
      this.compare !== null
        ? this._renderCompare(lang)
        : this._renderDetail(lang);
    if (this.wide) {
      return html`
        ${this._renderList(lang, view)}
        <section class="detail-pane">${pane}</section>
      `;
    }
    // Single pane: the detail or the comparison is the page while a row is selected.
    if (this.compare !== null || this.selected !== null) {
      return html`<section class="detail-pane">${pane}</section>`;
    }
    return this._renderList(lang, view);
  }

  /** The Comparison view (S5) the panel shows in this tab's detail pane. */
  private _renderCompare(lang: Lang) {
    const view = this.compare;
    if (view === null) {
      return nothing;
    }
    return html`<pg-compare
      .lang=${lang}
      .tz=${this.tz}
      .a=${view.a}
      .b=${view.b}
      .diff=${view.diff}
      .stepComparable=${view.stepComparable}
      .loading=${view.loading}
      .error=${view.error}
      .disabled=${this.disabled}
    ></pg-compare>`;
  }

  /** The Devices-tab Settings area (S77, D-11, plan 22-09): the h2 and the Phase
   *  power card, rendered BELOW the list/detail `.tab-body`.
   *
   *  It renders only when the list view is neither forbidden nor not loaded AND
   *  (the layout is two-pane OR nothing is selected and no comparison is open),
   *  so the area never leaks below a single-pane device detail or comparison page
   *  (D-11, addresses review concern L532@8bd6713e). The card reads its own state
   *  on connect and its own save re-reads the panel through `pg-settings-saved`. */
  private _renderSettingsArea(lang: Lang) {
    return html`<section class="settings-area">
      <h2 class="settings-heading pg-display">${t(lang, "settings.heading")}</h2>
      <pg-settings-phases-card
        .hass=${this.hass}
        .lang=${lang}
        .offline=${this.offline === true}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-phases-card>
      <pg-settings-sessions-card
        .hass=${this.hass}
        .lang=${lang}
        .tz=${this.tz}
        .offline=${this.offline === true}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-sessions-card>
    </section>`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const view = listView<DeviceRow>({
      rows: this.rows,
      loading: this.loading,
      error: this.error,
    });
    let body;
    switch (view.kind) {
      case "loading":
        body = this._renderLoading(lang);
        break;
      case "error":
        body = this._renderError(lang);
        break;
      case "not_loaded":
        body = this._renderNotLoaded(lang);
        break;
      case "forbidden":
        body = this._renderForbidden(lang);
        break;
      case "empty":
        body = this._renderEmpty(lang);
        break;
      default:
        body = this._renderPopulated(lang, view);
        break;
    }
    const settingsVisible =
      view.kind !== "forbidden" &&
      view.kind !== "not_loaded" &&
      (this.wide || (this.selected === null && this.compare === null));
    return html`
      <pg-validation-report
        .lang=${lang}
        .tz=${this.tz}
        .report=${this.report}
        .loading=${this.reportLoading}
        .error=${this.reportError}
        @pg-report-retry=${this._onReportRetry}
      ></pg-validation-report>
      <div class="tab-body ${view.kind === "populated" && this.wide ? "two-pane" : ""}">
        ${body}
      </div>
      ${settingsVisible ? this._renderSettingsArea(lang) : nothing}
    `;
  }
}

if (!customElements.get("pg-devices-tab")) {
  customElements.define("pg-devices-tab", PgDevicesTab);
}
