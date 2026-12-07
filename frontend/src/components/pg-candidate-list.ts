// `pg-candidate-list`: the candidate list pane (UI-SPEC Candidate list, E1).
//
// The heading with the count, the caveat note, the rows in server order (never
// re-sorted or filtered) and the truncation line when the server cut the list.
// The rows live in a `<ul>` of `<li>`, each holding a `pg-candidate-row` button;
// clicking a row re-emits `pg-select` (bubbles, composed) with the signature id
// for the panel host.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { type CandidateRow } from "../lib/api.ts";
import "./pg-candidate-row.ts";

export class PgCandidateList extends LitElement {
  static properties = {
    lang: { type: String },
    rows: { attribute: false },
    total: { type: Number },
    truncated: { type: Boolean },
    selected: { type: String },
    // How many candidates are hidden by a pending merge (S27); >= 1 shows the note.
    mergeHidden: { type: Number },
  };

  declare lang: Lang;
  declare rows: CandidateRow[];
  declare total: number;
  declare truncated: boolean;
  declare selected: string | null;
  declare mergeHidden: number;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .heading {
        margin: 0 0 4px;
        color: var(--pg-text);
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .rows {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .truncated {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .hidden-note {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  /** Move focus to the row with `signatureId`, if it is rendered (UI-SPEC
   *  Selection and focus after an action). */
  focusRow(signatureId: string): void {
    const rows = Array.from(
      this.renderRoot.querySelectorAll("pg-candidate-row"),
    ) as (HTMLElement & { row?: { signature_id: string } })[];
    const target = rows.find((el) => el.row?.signature_id === signatureId);
    if (!target) {
      return;
    }
    const button = target.shadowRoot?.querySelector("button") ?? target;
    (button as HTMLElement).focus();
  }

  /** Move focus to the list heading (used when the list is now empty). */
  focusHeading(): void {
    this.renderRoot.querySelector<HTMLElement>(".heading")?.focus();
  }

  private _onSelect(event: Event): void {
    // Catch the row's event inside the shadow and re-emit from the host, so the
    // panel listens in one place and a select is delivered exactly once.
    event.stopPropagation();
    this.dispatchEvent(
      new CustomEvent("pg-select", {
        detail: (event as CustomEvent<string>).detail,
        bubbles: true,
        composed: true,
      }),
    );
  }

  protected render() {
    const lang = this.lang ?? "en";
    const rows = this.rows ?? [];
    return html`
      <h2 class="heading pg-heading" tabindex="-1">
        ${t(lang, "list.heading_count", { n: this.total ?? rows.length })}
      </h2>
      <p class="note pg-label">${t(lang, "list.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${rows.map(
          (row) => html`<li>
            <pg-candidate-row
              .lang=${lang}
              .row=${row}
              .selected=${row.signature_id === this.selected}
            ></pg-candidate-row>
          </li>`,
        )}
      </ul>
      ${this.mergeHidden >= 1
        ? html`<p class="hidden-note pg-label">
            ${tn(lang, "mrg.review_note", this.mergeHidden)}
          </p>`
        : nothing}
      ${this.truncated
        ? html`<p class="truncated pg-label">
            ${t(lang, "list.truncated", { shown: rows.length, total: this.total })}
          </p>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-candidate-list")) {
  customElements.define("pg-candidate-list", PgCandidateList);
}
