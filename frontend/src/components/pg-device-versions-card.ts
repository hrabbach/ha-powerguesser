// `pg-device-versions-card`: the S79 Versions card in the device detail (SET-08,
// D-17, D-22).
//
// Presentational (like `pg-merge-applied-card`): a heading with `tabindex="-1"`
// (the post-rollback focus target), the UI-SPEC lead, then a semantic ARIA table
// of every stored version, newest first, with no cap and no truncation note
// (owner decision D-22). The active row and a rolled-back merge row carry their
// State chip and an `aria-disabled`, focusable `Roll back…` whose `aria-label`
// names the reason; every other row is enabled. The card emits the bubbling,
// composed `pg-rollback-open` `{ v, undoes_merge }` so the panel opens the
// dialog; it never writes itself. All strings come from the tables (D-07) and
// every value is a Lit text binding (T-22-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { versionsView } from "../lib/devices-view.ts";
import type { DeviceVersion } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";

export class PgDeviceVersionsCard extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    // Every stored parameter version, newest first (S79, D-22).
    versions: { attribute: false },
    // The active version number (the row marked Active), or null.
    activeV: { attribute: false },
    // True while an action is in flight (the header action row is disabled).
    disabled: { type: Boolean },
    // Offline: every Roll back… reads aria-disabled (S79 offline).
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare versions: DeviceVersion[] | null;
  declare activeV: number | null;
  declare disabled: boolean;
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

      .lead {
        margin: 8px 0 16px;
        color: var(--pg-text);
      }

      .table {
        display: grid;
        gap: 8px;
      }

      .hrow {
        display: grid;
        grid-template-columns: 0.6fr 1.2fr 1.6fr 1.4fr max-content;
        gap: 8px;
        align-items: center;
        padding-block: 8px;
        color: var(--pg-text-2);
      }

      .rrow {
        display: grid;
        grid-template-columns: 0.6fr 1.2fr 1.6fr 1.4fr max-content;
        gap: 8px;
        align-items: center;
        min-height: 44px;
        padding-block: 8px;
        border-top: 1px solid var(--pg-divider);
      }

      .cell {
        min-width: 0;
        overflow-wrap: anywhere;
      }

      .c-version {
        font-weight: 500;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .c-action {
        justify-self: end;
      }

      /* A zero-height wrap marker, present only in the narrow reflow: the
         labelled values wrap after it. Hidden at full width. */
      .brk {
        display: none;
      }

      .row-head {
        display: none;
      }

      .c-version-num {
        display: inline;
      }

      .note {
        margin: 8px 0 0;
        color: var(--pg-text-2);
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

      @container (max-width: 559px) {
        .hrow {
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

        .table {
          display: block;
        }

        .rrow {
          display: flex;
          flex-wrap: wrap;
          gap: 4px;
          align-items: baseline;
          padding-block: 8px;
        }

        .c-version {
          order: 1;
        }

        .c-version-num {
          display: none;
        }

        .row-head {
          display: inline;
          margin-inline-end: 4px;
          color: var(--pg-text-2);
        }

        .c-state {
          order: 2;
          margin-inline-start: auto;
        }

        .brk {
          display: block;
          order: 3;
          flex-basis: 100%;
          height: 0;
        }

        .c-source {
          order: 4;
          color: var(--pg-text-2);
        }

        .c-source::after {
          content: " \u00b7 ";
          margin-inline: 4px;
        }

        .c-accepted {
          order: 5;
          color: var(--pg-text-2);
        }

        .c-action {
          order: 6;
          flex-basis: 100%;
          justify-self: start;
        }
      }

      @container (max-width: 599px) {
        .c-action pg-button {
          width: 100%;
        }
      }
    `,
  ];

  private _onRollback = (v: number, undoesMerge: boolean): void => {
    this.dispatchEvent(
      new CustomEvent("pg-rollback-open", {
        detail: { v, undoes_merge: undoesMerge },
        bubbles: true,
        composed: true,
      }),
    );
  };

  /** Move focus to the card heading (the post-rollback focus target, S79). */
  focusHeading(): void {
    (this.renderRoot.querySelector("h3.heading") as HTMLElement | null)?.focus();
  }

  protected render() {
    const lang = this.lang ?? "en";
    const view = versionsView(this.versions ?? [], this.activeV, lang, this.tz);
    if (view.rows.length === 0) {
      return nothing;
    }
    const heading = t(lang, "dev.versions.heading");
    return html`<section class="card">
      <h3 class="heading pg-heading" tabindex="-1">${heading}</h3>
      <p class="lead pg-body">${t(lang, "dev.versions.lead")}</p>
      <div class="table" role="table" aria-label=${heading}>
        <div class="hrow pg-term" role="row">
          <span class="cell c-version" role="columnheader"
            >${t(lang, "dev.versions.col.version")}</span
          >
          <span class="cell c-source" role="columnheader"
            >${t(lang, "dev.versions.col.source")}</span
          >
          <span class="cell c-accepted" role="columnheader"
            >${t(lang, "dev.versions.col.accepted")}</span
          >
          <span class="cell c-state" role="columnheader"
            >${t(lang, "dev.versions.col.state")}</span
          >
          <span
            class="cell c-action visually-hidden"
            role="columnheader"
            >${t(lang, "dev.versions.rollback")}</span
          >
        </div>
        ${view.rows.map((row) => {
          const ariaLabel = t(lang, row.ariaKey, { v: row.v });
          const disabled = !row.enabled || this.disabled || this.offline;
          return html`<div class="rrow pg-body" role="row">
            <span class="cell c-version" role="cell">
              <span class="row-head pg-label">${t(lang, "dev.versions.row", { v: row.v })}</span>
              <span class="c-version-num">${row.v}</span>
            </span>
            <span class="cell c-source" role="cell">${t(lang, row.sourceKey)}</span>
            <span class="cell c-accepted" role="cell">${row.acceptedText}</span>
            <span class="brk" aria-hidden="true"></span>
            <span class="cell c-state" role="cell">
              ${row.stateKey
                ? html`<pg-chip .label=${t(lang, row.stateKey)}></pg-chip>`
                : nothing}
            </span>
            <span class="cell c-action">
              <pg-button
                variant="text"
                .label=${t(lang, "dev.versions.rollback")}
                .ariaLabel=${ariaLabel}
                .disabled=${disabled}
                @click=${() => {
                  if (!disabled) {
                    this._onRollback(row.v, row.undoes_merge);
                  }
                }}
              ></pg-button>
            </span>
          </div>`;
        })}
      </div>
      ${view.onlyOne
        ? html`<p class="note pg-label">${t(lang, "dev.versions.only_one")}</p>`
        : nothing}
    </section>`;
  }
}

if (!customElements.get("pg-device-versions-card")) {
  customElements.define("pg-device-versions-card", PgDeviceVersionsCard);
}
