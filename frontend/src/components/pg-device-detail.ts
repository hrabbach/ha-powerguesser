// `pg-device-detail`: the device detail pane (UI-SPEC S13).
//
// Cards 32 px apart, in order: header, the proposal card (when an update is
// available), the pending-merge or Last-merge card, the Back-filled history card
// (when a back-fill exists), Validation, Drift, Power traces, Evidence. The
// writing controls are `Accept update` and `Discard update` on the proposal card
// (UI-SPEC S15, item 41), `Add a candidate…` and `Undo merge…` for merges, and
// `Back-fill history…` with the back-fill card's `Run again…` / `Remove
// back-filled history…` / `Cancel back-fill`; the rest is read-only (no
// accept/retrain/retire/run_validation control). The figures come
// from the live device view (the server's `devices/detail`), never the report's
// confirmed_devices snapshot (D-15). A missing number prints `common.na`; the
// name wraps with `overflow-wrap: anywhere`. Names and text are bindings (D-06)
// and every string comes from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatRange, formatWhen } from "../lib/format.ts";
import { validationChip } from "../lib/devices-view.ts";
import { backfillCardState } from "../lib/backfill-view.ts";
import {
  type BackfillState,
  type DeviceBackfill,
  type DeviceDrift,
  type DeviceProposal,
  type DeviceRow,
  type DeviceValidation,
  type DeviceVersion,
  type Evidence,
  type MergeUndo,
  type PendingMerge,
} from "../lib/api.ts";
import "./pg-backfill-card.ts";
import "./pg-chip.ts";
import "./pg-device-versions-card.ts";
import "./pg-drift.ts";
import "./pg-evidence.ts";
import "./pg-merge-applied-card.ts";
import "./pg-merge-pending-card.ts";
import "./pg-proposal-card.ts";
import type { ProposalPending } from "./pg-proposal-card.ts";
import "./pg-traces.ts";
import type { PgDeviceVersionsCard } from "./pg-device-versions-card.ts";
import type { PgEvidence } from "./pg-evidence.ts";
import type { PgTraces } from "./pg-traces.ts";

export class PgDeviceDetail extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    device: { attribute: false },
    validation: { attribute: false },
    drift: { attribute: false },
    evidence: { attribute: false },
    checking: { type: Boolean },
    disabled: { type: Boolean },
    proposal: { attribute: false },
    proposalPending: { type: String },
    proposalError: { type: String },
    offline: { type: Boolean },
    // The pending-merge marker, or null (D-07, S27).
    pendingMerge: { attribute: false },
    // The undoable or blocked merge, or null (D-15, S29).
    mergeUndo: { attribute: false },
    // The start_ms whose dismissal is in flight (UI-SPEC S17 loading).
    pendingStart: { type: Number },
    // The tombstone id whose restore is in flight (UI-SPEC S21 loading).
    pendingRestoreId: { type: String },
    // The device's back-fill block, or null (D-11).
    backfill: { attribute: false },
    // The device's back-fill state read, or null (D-08).
    backfillState: { attribute: false },
    // "cancel" while a back-fill cancel is in flight (D-08).
    backfillPending: { type: String },
    // Every stored parameter version, newest first (S79, D-22), read `?? []`.
    versions: { attribute: false },
    // The active version number (the row the card marks Active), or null.
    activeV: { attribute: false },
    // The token of the device's current name (D-27), or null; the Rename… header
    // action is disabled while it is absent (a device without a config subentry).
    nameExpect: { attribute: false },
  };

  declare lang: Lang;
  declare tz: string;
  declare device: DeviceRow;
  declare validation: DeviceValidation;
  declare drift: DeviceDrift;
  declare evidence: Evidence | null;
  declare checking: boolean;
  declare disabled: boolean;
  declare proposal: DeviceProposal | null;
  declare proposalPending: ProposalPending;
  declare proposalError: string | null;
  declare offline: boolean;
  declare pendingMerge: PendingMerge | null;
  declare mergeUndo: MergeUndo | null;
  declare pendingStart: number | null;
  declare pendingRestoreId: string | null;
  declare backfill: DeviceBackfill | null;
  declare backfillState: BackfillState | null;
  declare backfillPending: string | null;
  declare versions: DeviceVersion[] | null;
  declare activeV: number | null;
  declare nameExpect: string | null;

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
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .basis {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .split {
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
    `,
  ];

  private _pct(lang: Lang, value: number | null): string {
    const na = t(lang, "common.na");
    const text = formatDecimal(lang, value, 1);
    return text === null ? na : `${text} %`;
  }

  /** Tell the panel an action button was pressed ("compare"). */
  private _emitAction(action: string): void {
    this.dispatchEvent(
      new CustomEvent("pg-action", {
        detail: action,
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** Tell the panel to open the S25 "Add a candidate…" dialog for this device. */
  private _emitMergeOpen(): void {
    this.dispatchEvent(
      new CustomEvent("pg-merge-open", { bubbles: true, composed: true }),
    );
  }

  /** Tell the panel to open the back-fill preview dialog for this device (D-07). */
  private _emitBackfillOpen(): void {
    this.dispatchEvent(
      new CustomEvent("pg-backfill-open", { bubbles: true, composed: true }),
    );
  }

  /** Tell the panel to open the S80 device rename dialog for this device (D-27). */
  private _emitRenameOpen(): void {
    this.dispatchEvent(
      new CustomEvent("pg-device-rename-open", { bubbles: true, composed: true }),
    );
  }

  private _chips(lang: Lang) {
    const out = [html`<pg-chip .label=${t(lang, validationChip(this.device))}></pg-chip>`];
    if (this.device.drift) {
      out.push(html`<pg-chip .label=${t(lang, "dev.chip.drift")}></pg-chip>`);
    }
    out.push(
      html`<pg-chip
        .label=${t(lang, this.device.kind === "program" ? "kind.program" : "kind.switched")}
      ></pg-chip>`,
    );
    return out;
  }

  private _header(lang: Lang) {
    const na = t(lang, "common.na");
    const chips = this._chips(lang);
    const figures = this.device.unvalidated
      ? html`<p class="figures pg-body">${t(lang, "dev.figure.unvalidated")}</p>`
      : html`<p class="figures pg-body">
          ${t(lang, "dev.figure.validated", {
            pct: formatDecimal(lang, this.device.error_pct, 1) ?? na,
          })}
        </p>`;
    return html`
      <section class="card">
        <h2 class="name pg-display" tabindex="-1">
          ${this.device.name ?? t(lang, "candidate.unnamed")}
        </h2>
        <div class="chips">${chips}</div>
        ${figures}
        <div class="actions">
          <pg-button
            data-action="compare"
            variant="outlined"
            .label=${t(lang, "action.compare")}
            .disabled=${this.disabled}
            @click=${() => this._emitAction("compare")}
          ></pg-button>
          ${this.device.kind === "program"
            ? nothing
            : html`<pg-button
                data-action="merge-device"
                variant="outlined"
                .label=${t(lang, "mrg.dev.open")}
                .disabled=${this.disabled}
                @click=${() => this._emitMergeOpen()}
              ></pg-button>`}
          <pg-button
            data-action="backfill"
            variant="outlined"
            .label=${t(lang, "bkf.open")}
            .disabled=${this.disabled || this.offline}
            @click=${() => this._emitBackfillOpen()}
          ></pg-button>
          <pg-button
            data-action="rename-device"
            variant="outlined"
            .label=${t(lang, "dev.rename.open")}
            .disabled=${this.disabled || this.offline || !this.nameExpect}
            @click=${() => this._emitRenameOpen()}
          ></pg-button>
        </div>
      </section>
    `;
  }

  private _validatedRow(lang: Lang, label: string, value: string) {
    return html`<div>
      <dt class="pg-term">${label}</dt>
      <dd class="pg-body">${value}</dd>
    </div>`;
  }

  /** The excluded-runs line, shared by both Validation card branches (S22;
   *  de-duplicated from the two branches in review round 2, #12). */
  private _excludedLine(lang: Lang, n: number) {
    return n >= 1
      ? html`<p class="excluded pg-label">${tn(lang, "val.excluded", n)}</p>`
      : nothing;
  }

  private _validationCard(lang: Lang) {
    const na = t(lang, "common.na");
    if (this.device.unvalidated) {
      return html`
        <section class="card">
          <div class="head">
            <h3 class="heading pg-heading">${t(lang, "dev.val.heading")}</h3>
          </div>
          <h4 class="pg-heading">${t(lang, "dev.val.unvalidated_heading")}</h4>
          <p class="body pg-body">${t(lang, "dev.val.unvalidated_body")}</p>
          ${typeof this.device.split_pct === "number"
            ? html`<p class="split pg-label">
                ${t(lang, "dev.val.split", {
                  pct: formatDecimal(lang, this.device.split_pct, 1) ?? na,
                })}
              </p>`
            : nothing}
          ${this._excludedLine(lang, this.validation.excluded_n)}
        </section>
      `;
    }
    const v = this.validation;
    const basis =
      this.device.via === "plug_session"
        ? t(lang, "dev.val.basis.plug_session", {
            from: formatWhen(v.session_from_ms, this.tz, lang) ?? na,
            to: formatWhen(v.session_to_ms, this.tz, lang) ?? na,
          })
        : t(lang, "dev.val.basis.class_holdout", {
            peers: v.peers ?? na,
            class: v.class ?? na,
          });
    const holdout =
      this.device.via === "class_holdout"
        ? html`
            ${this._validatedRow(lang, t(lang, "dev.val.nde"), formatDecimal(lang, v.nde, 4) ?? na)}
            ${this._validatedRow(lang, t(lang, "dev.val.mae"), formatDecimal(lang, v.mae_w, 1) === null ? na : `${formatDecimal(lang, v.mae_w, 1)} W`)}
            ${this._validatedRow(lang, t(lang, "dev.val.baseline"), formatDecimal(lang, v.baseline_nde, 4) ?? na)}
            ${this._validatedRow(lang, t(lang, "dev.val.events"), v.n_events === null ? na : String(v.n_events))}
            ${this._validatedRow(lang, t(lang, "dev.val.holdout"), formatRange(v.holdout_start_ms, v.holdout_end_ms, this.tz, lang) ?? na)}
            ${this._validatedRow(lang, t(lang, "dev.val.cutoff"), formatWhen(v.train_cutoff_ms, this.tz, lang) ?? na)}
          `
        : nothing;
    return html`
      <section class="card">
        <div class="head">
          <h3 class="heading pg-heading">${t(lang, "dev.val.heading")}</h3>
        </div>
        <dl class="grid">
          ${this._validatedRow(lang, t(lang, "dev.val.error"), this._pct(lang, this.device.error_pct))}
          ${holdout}
        </dl>
        <p class="basis pg-label">${basis}</p>
        ${this._excludedLine(lang, v.excluded_n)}
      </section>
    `;
  }

  /** Move focus to the device-name heading (UI-SPEC Selection and focus: an
   *  Accept or Discard succeeds and the focus lands on the device name). */
  focusName(): void {
    const name = this.renderRoot.querySelector("h2.name") as HTMLElement | null;
    name?.focus();
  }

  /** Move focus to the S25 "Add a candidate…" button (UI-SPEC Selection and
   *  focus: a started merge returns focus to the button that opened it). */
  focusMergeOpen(): void {
    const host = this.renderRoot.querySelector(
      'pg-button[data-action="merge-device"]',
    ) as HTMLElement | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  /** Move focus to the `Back-fill history…` button (D-07 focus management). */
  focusBackfillOpen(): void {
    const host = this.renderRoot.querySelector(
      'pg-button[data-action="backfill"]',
    ) as HTMLElement | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  /** Move focus to the back-fill card's first action (D-11 focus management). */
  focusBackfillCard(): void {
    const card = this.renderRoot.querySelector(
      "pg-backfill-card",
    ) as HTMLElement | null;
    const button = card?.shadowRoot?.querySelector("pg-button") as
      | HTMLElement
      | null;
    const inner = button?.shadowRoot?.querySelector("button") ?? button;
    (inner as HTMLElement | null)?.focus();
  }

  /** Move focus to the Versions card heading (S79: a rollback succeeded and the
   *  pressed row's meaning changed, so the focus returns to the card heading). */
  focusVersionsHeading(): void {
    const card = this.renderRoot.querySelector(
      "pg-device-versions-card",
    ) as PgDeviceVersionsCard | null;
    card?.focusHeading();
  }

  /** Move focus to the `Rename…` header button (S80: a rename succeeded). */
  focusRenameOpen(): void {
    const host = this.renderRoot.querySelector(
      'pg-button[data-action="rename-device"]',
    ) as HTMLElement | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  private _evidenceEl(): PgEvidence | null {
    return this.renderRoot.querySelector("pg-evidence");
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

  protected render() {
    if (!this.device) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    return html`
      <div class="cards">
        ${this._header(lang)}
        ${this.proposal
          ? html`<pg-proposal-card
              .lang=${lang}
              .tz=${this.tz}
              .proposal=${this.proposal}
              .pending=${this.proposalPending}
              .error=${this.proposalError}
              .offline=${this.offline}
            ></pg-proposal-card>`
          : this.pendingMerge
            ? html`<pg-merge-pending-card
                .lang=${lang}
                .names=${this.pendingMerge.names}
                .disabled=${this.offline}
              ></pg-merge-pending-card>`
            : nothing}
        ${this.mergeUndo
          ? html`<pg-merge-applied-card
              .lang=${lang}
              .tz=${this.tz}
              .undo=${this.mergeUndo}
              .offline=${this.offline}
            ></pg-merge-applied-card>`
          : nothing}
        ${backfillCardState(this.backfill, this.backfillState) !== "none"
          ? html`<pg-backfill-card
              .lang=${lang}
              .tz=${this.tz}
              .block=${this.backfill}
              .state=${this.backfillState}
              .pending=${this.backfillPending}
              .offline=${this.offline}
            ></pg-backfill-card>`
          : nothing}
        ${this._validationCard(lang)}
        <section class="card">
          <pg-drift .lang=${lang} .tz=${this.tz} .drift=${this.drift}></pg-drift>
        </section>
        <pg-device-versions-card
          .lang=${lang}
          .tz=${this.tz}
          .versions=${this.versions ?? []}
          .activeV=${this.activeV}
          .disabled=${this.disabled}
          .offline=${this.offline}
        ></pg-device-versions-card>
        <section class="card">
          <pg-traces
            .lang=${lang}
            .tz=${this.tz}
            .kind=${"device"}
            .id=${this.device.uuid}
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
            .targetKey=${"device:" + this.device.uuid}
            .pendingStart=${this.pendingStart}
            .pendingRestoreId=${this.pendingRestoreId}
            .offline=${this.offline}
          ></pg-evidence>
        </section>
      </div>
    `;
  }
}

if (!customElements.get("pg-device-detail")) {
  customElements.define("pg-device-detail", PgDeviceDetail);
}
