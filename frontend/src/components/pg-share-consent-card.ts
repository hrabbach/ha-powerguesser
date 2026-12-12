// `pg-share-consent-card`: the Share tab's Power window card (Phase 16; SHARE-03;
// D-04, D-14; UI-SPEC S33).
//
// One native checkbox, unchecked unless the server value is true, labelled
// `share.consent.label` and described by `share.consent.body` (consent-relevant,
// so Body in `--pg-text`, never a muted helper). The row is the pg-merge-dialog
// pattern: a 44 x 44 hit area, an 18 px drawn mark, a row of at least 44 px that
// grows with its text. While a write is in flight the checkbox is `aria-disabled`
// (focusable, never removed from the tab order) and `share.consent.saving` shows
// under the row; offline it is `aria-disabled` too. Presentational: the root
// owns the write and re-reads the share state; this element emits the bubbling,
// composed `pg-share-consent` ({window}). After every render while unlocked the
// native checked state is set back to the server value, so a failed write
// reverts the box once the root's re-read has lifted the lock (while a write is
// pending or offline the box keeps the user's choice). Every string comes from
// the tables (D-07). The card always renders the S49 upload note (changing this
// setting pauses an upload consent) and takes no upload state, so giving or
// withdrawing the upload consent never changes this card's height.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import "./pg-notice.ts";

export class PgShareConsentCard extends LitElement {
  static properties = {
    lang: { type: String },
    // The server value of consent.window; anything but true reads unchecked.
    window: { type: Boolean },
    // A consent write is in flight.
    pending: { type: Boolean },
    // Offline: the checkbox stays focusable but reads aria-disabled.
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare window: boolean;
  declare pending: boolean;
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

      .content {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .heading,
      .body,
      .saving {
        margin: 0;
      }

      .body {
        color: var(--pg-text);
      }

      .saving {
        color: var(--pg-text-2);
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      /* The pg-merge-dialog row geometry, unchanged: a native checkbox keeps its
         semantics and keyboard behaviour, its hit target is the 44 px box at the
         row's start, and the .mark span draws the 18 px box the row shows. The
         label wraps the whole row, so the full row stays clickable. */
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

      /* The upload note (UI-SPEC S49): 16 px under the body (the group's 8 px
         gap plus 8 px), wraps and grows, no fixed height. */
      pg-notice.upload-note {
        margin-block-start: 8px;
      }
    `,
  ];

  /** A write in flight or no connection: the box swallows the toggle and stays
   *  in the tab order (UI-SPEC S33, the disabled-but-focusable rule). */
  private _locked(): boolean {
    return this.pending === true || this.offline === true;
  }

  private _onClick = (event: Event): void => {
    if (this._locked()) {
      event.preventDefault();
    }
  };

  private _onChange = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    if (this._locked()) {
      input.checked = this.window === true;
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-share-consent", {
        detail: { window: input.checked },
        bubbles: true,
        composed: true,
      }),
    );
  };

  /** Show the server value after every render while unlocked: Lit only rewrites
   *  `checked` when the bound value changes, so a write the server refused would
   *  otherwise leave the box on the user's choice (UI-SPEC S33 error: the box
   *  reverts once the root's re-read has lifted the lock; while a write is
   *  pending or offline the box keeps the user's choice). */
  protected updated(): void {
    const input = this.renderRoot.querySelector<HTMLInputElement>(
      "input[type='checkbox']",
    );
    if (input !== null && !this._locked()) {
      input.checked = this.window === true;
    }
  }

  protected render() {
    const lang = this.lang ?? "en";
    return html`<section class="card"><div class="content">
      <h3 class="heading pg-heading">${t(lang, "share.consent.heading")}</h3>
      <div class="group">
        <label class="row">
          <input
            type="checkbox"
            .checked=${this.window === true}
            aria-disabled=${this._locked() ? "true" : nothing}
            aria-describedby="consent-body"
            @click=${this._onClick}
            @change=${this._onChange}
          />
          <span class="mark" aria-hidden="true"></span>
          <span class="label pg-body">${t(lang, "share.consent.label")}</span>
        </label>
        <p class="body pg-body" id="consent-body">${t(lang, "share.consent.body")}</p>
        <pg-notice class="upload-note" .label=${t(lang, "share.consent.upload_note")}></pg-notice>
        ${this.pending
          ? html`<p class="saving pg-label">${t(lang, "share.consent.saving")}</p>`
          : nothing}
      </div>
    </div></section>`;
  }
}

if (!customElements.get("pg-share-consent-card")) {
  customElements.define("pg-share-consent-card", PgShareConsentCard);
}
