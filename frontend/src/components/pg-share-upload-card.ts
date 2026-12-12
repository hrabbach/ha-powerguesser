// `pg-share-upload-card`: the Share tab's "Upload to the PowerGuesser project"
// card (Phase 17; UPL-01, UPL-03; D-04, D-07, D-11, D-24; UI-SPEC S43, S44, S47,
// S48).
//
// One card whose content is the server's state, never the panel's guess
// (`uploadCardState` over the read model): no consent shows the consent form
// (state A: the data-flow lines, the occupants tick and `Give consent`); a
// consent whose bound facts changed (state B, `upload.renewal` non-empty) shows
// the neutral renewal notice with one item per changed code, the form with
// `Give consent again`, the paused status block and `Withdraw consent`; a
// current consent shows the status block and `Withdraw consent` (state C), and so
// does an empty profile with a consent (state D, no form). `Withdraw consent` is
// one press and one `pg-share-upload-revoke`, never a dialog (D-04). Upload
// profile now and the schedule are not part of this card yet and are never shown
// in state B. The occupants tick is local state only: unchecked by default,
// never stored or remembered across a reload, cleared as soon as the form is not
// shown (after a consent, after a withdrawal). While the tick is unset `Give
// consent` is `aria-disabled` and focusable with its visible reason under it; in
// flight both the tick and the button are `aria-disabled` and `share.upload.saving`
// shows under the button. The 8-character sharing ID is the only part of the ID
// the panel ever holds (D-11); it renders in monospace with the removal hint
// directly under it (D-24). Presentational: the root owns the write, re-reads the
// share state and answers the bubbling, composed `pg-share-upload-consent`
// (no detail: the root reads the facts it rendered). Every string comes from the
// tables (D-07); the host and the ID are text bindings only (T-17-06).
import { LitElement, css, html, nothing, type PropertyValues } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import type { ShareState, ShareUpload } from "../lib/api.ts";
import { formatBytes, formatWhen } from "../lib/format.ts";
import {
  renewalItems,
  shareViewState,
  statusRows,
  uploadCardState,
  uploadNowState,
  type StatusRow,
} from "../lib/share-view.ts";
import "./pg-button.ts";
import "./pg-notice.ts";

export class PgShareUploadCard extends LitElement {
  static properties = {
    lang: { type: String },
    // The share read model (its `upload` object decides the card's state).
    state: { attribute: false },
    // An upload consent write is in flight.
    pending: { type: Boolean },
    // A withdrawal (revoke) write is in flight (UI-SPEC S48).
    revokePending: { type: Boolean },
    // An Upload profile now write (the press until the server answers) is in
    // flight (UI-SPEC S45); the running upload job itself comes from the state.
    nowPending: { type: Boolean },
    // A weekly-schedule write is in flight (UI-SPEC S46).
    schedulePending: { type: Boolean },
    // Offline: every control stays focusable but reads aria-disabled.
    offline: { type: Boolean },
    // The Home Assistant time zone the status times are stamped in (S47).
    tz: { type: String },
    // The occupants tick: local panel state, never stored (UI-SPEC S44).
    _tick: { state: true },
  };

  declare lang: Lang;
  declare tz: string;
  declare state: ShareState | null;
  declare pending: boolean;
  declare revokePending: boolean;
  declare nowPending: boolean;
  declare schedulePending: boolean;
  declare offline: boolean;
  declare _tick: boolean;

  constructor() {
    super();
    this._tick = false;
  }

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The card's own content box is the second container, so the CW >= 540
         rules below measure the width the content really has. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .heading,
      .sub-heading,
      .body,
      .dest,
      .scope {
        margin: 0;
      }

      .body,
      .dest,
      .scope {
        color: var(--pg-text);
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      .heading:focus-visible {
        outline: 2px solid var(--pg-accent);
        outline-offset: 4px;
      }

      /* The pg-merge-dialog row geometry, unchanged (UI-SPEC S44): a native
         checkbox keeps its semantics and keyboard behaviour, its hit target is
         the 44 px box at the row's start, and the .mark span draws the 18 px box.
         The label wraps the whole row, so the full row stays clickable. */
      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

      .row input {
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        inline-size: 44px;
        block-size: 44px;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }

      .row input[aria-disabled="true"],
      .row input[aria-disabled="true"] ~ * {
        cursor: not-allowed;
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

      .row input:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .row input:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .label {
        min-width: 0;
        overflow-wrap: anywhere;
        color: var(--pg-text);
      }

      /* Auto width and left-aligned; full width below 600 px card width
         (pg-button's host is a block, its inner button shrink-wraps, so the host
         becomes a column flex box and the inner button stretches with it). */
      .action {
        display: block;
        width: fit-content;
        max-width: 100%;
      }

      @container card (max-width: 599px) {
        .action {
          display: flex;
          flex-direction: column;
          width: 100%;
        }
      }

      /* Status block (S47): term above value (4 px) with 8 px between entries,
         two columns from CW 540. Server-provided values wrap anywhere. */
      .status {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 8px;
        margin: 0;
      }

      .entry {
        min-width: 0;
      }

      .status dt {
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      .status dd {
        margin: 4px 0 0;
        min-width: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      @container content (min-width: 540px) {
        .status {
          grid-template-columns: minmax(120px, 200px) minmax(0, 1fr);
          column-gap: 16px;
        }

        .entry {
          display: grid;
          grid-template-columns: subgrid;
          grid-column: 1 / -1;
        }

        .status dd {
          margin: 0;
        }
      }

      /* The one declared non-HA font (UI-SPEC Typography): the 8-character
         sharing ID, Body size and weight, selectable in one gesture. */
      .mono {
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
        font-variant-numeric: tabular-nums;
        user-select: all;
      }

      .hint {
        display: block;
        margin-block-start: 4px;
        color: var(--pg-text-2);
      }

      /* The renewal notice (S43 state B): title and body as two blocks, then one
         item per changed code, 4 px apart. Items wrap anywhere; nothing is cut
         and nothing has a fixed height. */
      .renew-title,
      .renew-body {
        display: block;
        overflow-wrap: anywhere;
      }

      .renew-title {
        font-weight: 500;
      }

      .renew-list {
        display: block;
        margin: 8px 0 0;
        padding-inline-start: 20px;
        list-style: disc;
      }

      .renew-list li {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      .renew-list li + li {
        margin-top: 4px;
      }

      /* Withdraw consent: the button, its permanent note (the pg-button
         description, 4 px under it) and, in flight, Saving… 4 px below that. */
      .withdraw {
        gap: 4px;
      }

      .saving {
        margin: 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  /** A write in flight (a consent or a withdrawal) or no connection: the tick and
   *  every button swallow the press and stay in the tab order (UI-SPEC S44, S48,
   *  the disabled-but-focusable rule). One lock for the whole card, so a second
   *  write can never start beside the first. */
  private _locked(): boolean {
    return this.pending === true || this.revokePending === true || this.offline === true || this.nowPending === true || this.schedulePending === true;
  }

  /** Whether the consent form is shown: no consent record, or a renewal. */
  private _formShown(): boolean {
    const state = this.state;
    if (!state) {
      return false;
    }
    const view = uploadCardState(state);
    return view === "off" || view === "renewal";
  }

  /** The tick is cleared as soon as the form is not shown (a consent flipped the
   *  card to its on state; after a withdrawal the form returns unticked). */
  protected willUpdate(changed: PropertyValues): void {
    if (changed.has("state") && !this._formShown()) {
      this._tick = false;
    }
  }

  private _onTickClick = (event: Event): void => {
    if (this._locked()) {
      event.preventDefault();
    }
  };

  private _onTickChange = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    if (this._locked()) {
      input.checked = this._tick;
      return;
    }
    this._tick = input.checked;
  };

  private _onConsent = (): void => {
    if (this._locked() || this._tick !== true) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-share-upload-consent", {
        bubbles: true,
        composed: true,
      }),
    );
  };

  /** The weekly checkbox (UI-SPEC S46): a locked click is swallowed. */
  private _onScheduleClick = (event: Event): void => {
    if (this._locked()) {
      event.preventDefault();
    }
  };

  /** One change, one event carrying the toggled value; the root owns the write
   *  and the box then shows the server's value. A locked change keeps the server
   *  value and sends nothing. */
  private _onScheduleChange = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    if (this._locked()) {
      input.checked = this.state?.upload.consent?.schedule === true;
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-share-upload-schedule", {
        detail: { enabled: input.checked },
        bubbles: true,
        composed: true,
      }),
    );
  };

  /** Upload profile now (UI-SPEC S45, UPL-01): one press, one event, no detail.
   *  The root reads the build id the preview shows and owns the write. A locked
   *  press, or one the S45 rule disables (empty, no build, building, stale, the
   *  same file already uploaded, an upload in flight), does nothing. */
  private _onNow = (): void => {
    if (this._locked()) {
      return;
    }
    const state = this.state;
    if (!state) {
      return;
    }
    if (!uploadNowState(state, shareViewState(state), this.offline !== true).enabled) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-share-upload-now", {
        bubbles: true,
        composed: true,
      }),
    );
  };

  /** Withdraw consent (UI-SPEC S48, D-04): one press, one event, no dialog. The
   *  root owns the write; a locked press does nothing. */
  private _onRevoke = (): void => {
    if (this._locked()) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-share-upload-revoke", {
        bubbles: true,
        composed: true,
      }),
    );
  };

  /** Forward focus to the card heading (UI-SPEC focus table): after a consent
   *  or a withdrawal the pressed control is gone, so the heading takes focus and
   *  the new state is announced. */
  focusHeading(): void {
    (this.renderRoot.querySelector("h3") as HTMLElement | null)?.focus();
  }

  /** Show the local tick and the server's schedule value after every render
   *  while unlocked: while a write is pending or offline a box keeps the user's
   *  choice. Each box is addressed by its own class, so the tick's local value is
   *  never written into the schedule box. After a failed schedule write the box
   *  therefore reverts to what the server holds (UI-SPEC S46 step 4). */
  protected updated(): void {
    if (this._locked()) {
      return;
    }
    const tick = this.renderRoot.querySelector<HTMLInputElement>("input.tick");
    if (tick !== null) {
      tick.checked = this._tick === true;
    }
    const schedule = this.renderRoot.querySelector<HTMLInputElement>("input.schedule");
    if (schedule !== null) {
      schedule.checked = this.state?.upload.consent?.schedule === true;
    }
  }

  /** The consent form (UI-SPEC S44): the data-flow line, the scope line from the
   *  CURRENT power window setting, the occupants tick and the outlined button. */
  private _renderForm(lang: Lang, state: ShareState, renewal: boolean) {
    const host = state.upload.endpoint_host ?? t(lang, "common.na");
    const locked = this._locked();
    const ticked = this._tick === true;
    const description = this.pending
      ? t(lang, "share.upload.saving")
      : ticked
        ? ""
        : t(lang, "share.upload.consent.reason");
    return html`<div class="group">
      <p class="dest pg-body">${t(lang, "share.upload.dest", { host })}</p>
      <p class="scope pg-body">
        ${t(
          lang,
          state.consent?.window === true
            ? "share.upload.scope.on"
            : "share.upload.scope.off",
        )}
      </p>
      <label class="row">
        <input
          class="tick"
          type="checkbox"
          .checked=${ticked}
          aria-disabled=${locked ? "true" : nothing}
          @click=${this._onTickClick}
          @change=${this._onTickChange}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="label pg-body">${t(lang, "share.upload.tick")}</span>
      </label>
      <pg-button
        class="action"
        variant="outlined"
        .label=${t(
          lang,
          renewal ? "share.upload.reconsent.cta" : "share.upload.consent.cta",
        )}
        .description=${description}
        .disabled=${locked || !ticked}
        @click=${this._onConsent}
      ></pg-button>
    </div>`;
  }

  /** One status value as text (UI-SPEC S47). A missing time or figure prints
   *  `common.na`, never 0; times are stamped in the Home Assistant zone the root
   *  passes in, never the browser's. Every value is a text binding. */
  private _renderValue(lang: Lang, row: StatusRow) {
    const na = t(lang, "common.na");
    switch (row.value.kind) {
      case "text":
        return t(lang, row.value.key);
      case "when":
        return formatWhen(row.value.ms, this.tz, lang) ?? na;
      case "attempt": {
        const when = formatWhen(row.value.ms, this.tz, lang) ?? na;
        const outcome = t(lang, row.value.outcome, { code: row.value.code });
        return t(lang, "share.upload.status.attempt", { when, outcome });
      }
      case "last":
        return html`${formatBytes(lang, row.value.bytes)} ·
          <span class="mono">${row.value.sha8 ?? t(lang, "common.na")}</span>`;
      case "count":
        return String(row.value.n);
      case "host":
        return row.value.host ?? na;
      case "id":
        return html`<span class="mono">${row.value.id8}</span>
          <span class="hint pg-label">${t(lang, "share.upload.status.id.hint")}</span>`;
    }
  }

  /** The status block (UI-SPEC S47): the heading and one `dl` row per
   *  `statusRows` entry, in the contract's order with its omission rules. It is
   *  not a live region: manual outcomes are announced by the toast and banners. */
  private _renderStatus(lang: Lang, upload: ShareUpload) {
    return html`<div class="group">
      <h4 class="sub-heading pg-heading">${t(lang, "share.upload.status.heading")}</h4>
      <dl class="status">
        ${statusRows(upload).map(
          (row) => html`<div class="entry">
            <dt class="pg-term">${t(lang, row.term)}</dt>
            <dd class="pg-body">${this._renderValue(lang, row)}</dd>
          </div>`,
        )}
      </dl>
    </div>`;
  }

  /** One renewal item's placeholders as text: a missing host prints `common.na`,
   *  never an empty value (UI-SPEC S43 partial). */
  private _itemParams(lang: Lang, params: Record<string, string>): Record<string, string> {
    return params.host === ""
      ? { ...params, host: t(lang, "common.na") }
      : params;
  }

  /** The renewal notice (UI-SPEC S43 state B, D-07): neutral, no dismiss control.
   *  It takes the place of the off-state body. The state is the server's
   *  (`upload.renewal`); an empty list renders no notice. The scope item follows
   *  the CURRENT power window setting. Every code and the host are text
   *  bindings. */
  private _renderRenewal(lang: Lang, state: ShareState) {
    const items = renewalItems(state.upload, state.consent?.window === true);
    if (items.length === 0) {
      return nothing;
    }
    return html`<pg-notice
      ><span class="renew-title">${t(lang, "share.upload.renew.title")}</span
      ><span class="renew-body">${t(lang, "share.upload.renew.body")}</span
      ><ul class="renew-list">
        ${items.map(
          (item) =>
            html`<li>${t(lang, item.key, this._itemParams(lang, item.params))}</li>`,
        )}
      </ul></pg-notice
    >`;
  }

  /** Upload profile now (UI-SPEC S45): the outlined button in states C and D,
   *  absent in A and B. `uploadNowState` decides everything; the one line under
   *  the button (its description) is the disabled reason, the enabled note
   *  (`{host}`, the first 8 characters of the build id) or, in flight, the
   *  sending line. The button is never hidden while rendered: a disabled one is
   *  `aria-disabled`, focusable and carries its reason. It stays mounted through
   *  the upload, so focus stays on it. Host and SHA are text bindings. */
  private _renderNow(lang: Lang, state: ShareState) {
    const now = uploadNowState(state, shareViewState(state), this.offline !== true);
    if (!now.rendered) {
      return nothing;
    }
    const pending = now.pending || this.nowPending === true;
    const host = state.upload.endpoint_host ?? t(lang, "common.na");
    const sha =
      state.build !== null ? state.build.build_id.slice(0, 8) : t(lang, "common.na");
    const description = pending
      ? t(lang, "share.upload.now.status", { host })
      : now.noteKey !== null
        ? t(lang, now.noteKey, { host, sha })
        : now.reasonKey !== null
          ? t(lang, now.reasonKey)
          : "";
    return html`<div class="group">
      <pg-button
        class="action"
        variant="outlined"
        .label=${t(lang, pending ? "share.upload.now.pending" : "share.upload.now.cta")}
        .description=${description}
        .disabled=${this._locked() || !now.enabled || pending}
        @click=${this._onNow}
      ></pg-button>
    </div>`;
  }

  /** The weekly schedule (UI-SPEC S46, UPL-02): state C only. One checkbox that is
   *  also the off switch, unchecked by default (the server's `consent.schedule`,
   *  false after every consent), with the body that says exactly what the backend
   *  does under it in `--pg-text` (consent-relevant, never muted), linked by
   *  `aria-describedby`. 44 px row (the occupants tick's geometry), the label and
   *  the long body wrap and the row grows. While the write runs, or offline, the
   *  box is `aria-disabled` and focusable, Saving… under the body. */
  private _renderSchedule(lang: Lang, state: ShareState) {
    return html`<div class="group">
      <label class="row">
        <input
          class="schedule"
          type="checkbox"
          aria-describedby="schedule-body"
          .checked=${state.upload.consent?.schedule === true}
          aria-disabled=${this._locked() ? "true" : nothing}
          @click=${this._onScheduleClick}
          @change=${this._onScheduleChange}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="label pg-body">${t(lang, "share.upload.schedule.label")}</span>
      </label>
      <p class="body pg-body" id="schedule-body">${t(lang, "share.upload.schedule.body")}</p>
      ${this.schedulePending
        ? html`<p class="saving pg-label">${t(lang, "share.upload.saving")}</p>`
        : nothing}
    </div>`;
  }

  /** Withdraw consent (UI-SPEC S48): the outlined button, as large and as easy to
   *  reach as Give consent, with its permanent note as the description. In flight
   *  it is aria-disabled with Saving… under it. */
  private _renderWithdraw(lang: Lang) {
    return html`<div class="group withdraw">
      <pg-button
        class="action"
        variant="outlined"
        .label=${t(lang, "share.upload.withdraw.cta")}
        .description=${t(lang, "share.upload.withdraw.note")}
        .disabled=${this._locked()}
        @click=${this._onRevoke}
      ></pg-button>
      ${this.revokePending
        ? html`<p class="saving pg-label">${t(lang, "share.upload.saving")}</p>`
        : nothing}
    </div>`;
  }

  protected render() {
    const state = this.state;
    if (!state) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const view = uploadCardState(state);
    return html`<section class="card"><div class="content">
      <h3 class="heading pg-heading" tabindex="-1">${t(lang, "share.upload.heading")}</h3>
      ${view === "off"
        ? html`<p class="body pg-body">${t(lang, "share.upload.off.body")}</p>
            ${this._renderForm(lang, state, false)}`
        : nothing}
      ${view === "renewal"
        ? html`${this._renderRenewal(lang, state)}
            ${this._renderForm(lang, state, true)}`
        : nothing}
      ${view === "off" ? nothing : this._renderStatus(lang, state.upload)}
      ${this._renderNow(lang, state)}
      ${view === "on" || view === "empty" ? this._renderSchedule(lang, state) : nothing}
      ${view === "off" ? nothing : this._renderWithdraw(lang)}
    </div></section>`;
  }
}

if (!customElements.get("pg-share-upload-card")) {
  customElements.define("pg-share-upload-card", PgShareUploadCard);
}
