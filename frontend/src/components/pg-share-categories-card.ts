// `pg-share-categories-card`: the Share tab's Categories card (Phase 16; SHARE-02;
// D-10, D-11, D-12; UI-SPEC S34).
//
// One row per device or candidate, in the order the server sends (no client
// re-sort). A row shows the name (bidi-isolated, wrapping), a kind chip, the run
// count and the source words ("Suggested automatically" / "Set by you"), a native
// select of the 15 categories in `SHARE_CATEGORIES` order, and a text Confirm
// only on rows whose source is `llm`. A category code outside the 15 adds one
// selected, disabled "Unrecognised ({code})" option so a drifted enum never
// renders blank. While any category write is in flight every select is disabled
// and every Confirm is aria-disabled and reads `share.cat.saving`; the card does
// not dim. Offline the same controls lock. Presentational: the root owns the
// write; this element emits the bubbling, composed `pg-share-category`
// ({kind, id, category, expect, confirm}). Names are text bindings only (T-16-09);
// they are shown on this page and are never part of the file (D-10).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { fieldStyles } from "../styles/fields.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { SHARE_CATEGORIES, type ShareRow } from "../lib/api.ts";
import { categorySummary } from "../lib/share-view.ts";
import type { StringKey } from "../i18n/en.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";

/** True for one of the 15 category codes the panel can label. */
function isKnownCategory(code: string): boolean {
  return (SHARE_CATEGORIES as readonly string[]).includes(code);
}

export class PgShareCategoriesCard extends LitElement {
  static properties = {
    lang: { type: String },
    // The share read model's rows, in server order; an empty list renders nothing.
    rows: { attribute: false },
    // A category write is in flight: every select and Confirm locks.
    pending: { type: Boolean },
    // Offline: the same controls lock (a native select is disabled, not aria-disabled).
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare rows: ShareRow[];
  declare pending: boolean;
  declare offline: boolean;

  static styles = [
    tokens,
    fieldStyles,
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

      /* The content box is the second container, so the CW >= 540 grid measures
         the width the rows really have. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .heading,
      .body,
      .summary {
        margin: 0;
      }

      .summary {
        color: var(--pg-text-2);
      }

      .list {
        margin: 0;
        padding: 0;
        list-style: none;
      }

      .item {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding-block: 16px;
        border-bottom: 1px solid var(--pg-divider);
      }

      .item:first-child {
        padding-block-start: 0;
      }

      .item:last-child {
        padding-block-end: 0;
        border-bottom: 0;
      }

      .name-block {
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .name-line {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
      }

      .name {
        min-width: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        margin: 0;
        color: var(--pg-text-2);
        font-variant-numeric: tabular-nums;
        overflow-wrap: anywhere;
      }

      select {
        box-sizing: border-box;
        inline-size: 100%;
        min-width: 0;
      }

      .confirm {
        display: flex;
        flex-direction: column;
        width: 100%;
      }

      /* From CW 540 the list is one three-column grid (the name block, the
         select, 176 px being 4 x 44, and Confirm) whose rows sit on a subgrid,
         so the selects line up whether or not a row carries Confirm; below it
         each row stacks, the controls full width, 8 px apart. */
      @container content (min-width: 540px) {
        .list {
          display: grid;
          grid-template-columns: minmax(0, 1fr) minmax(176px, 240px) auto;
          column-gap: 16px;
        }

        .item {
          display: grid;
          grid-template-columns: subgrid;
          grid-column: 1 / -1;
          align-items: center;
        }

        .confirm {
          display: block;
          width: auto;
        }
      }
    `,
  ];

  private _locked(): boolean {
    return this.pending === true || this.offline === true;
  }

  private _name(lang: Lang, row: ShareRow): string {
    return row.name ?? t(lang, "candidate.unnamed");
  }

  private _categoryLabel(lang: Lang, code: string): string {
    return isKnownCategory(code)
      ? t(lang, `share.category.${code}` as StringKey)
      : t(lang, "share.category.unrecognised", { code });
  }

  private _emit(row: ShareRow, category: string, confirm: boolean): void {
    this.dispatchEvent(
      new CustomEvent("pg-share-category", {
        detail: {
          kind: row.kind,
          id: row.id,
          category,
          expect: row.expect,
          confirm,
        },
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _onSelect(row: ShareRow, event: Event): void {
    const select = event.target as HTMLSelectElement;
    if (this._locked() || select.value === row.category) {
      select.value = row.category;
      return;
    }
    this._emit(row, select.value, false);
  }

  private _onConfirm(row: ShareRow): void {
    if (this._locked()) {
      return;
    }
    this._emit(row, row.category, true);
  }

  private _select(kind: string, id: string): HTMLSelectElement | null {
    const selects = Array.from(
      this.renderRoot.querySelectorAll<HTMLSelectElement>("select"),
    );
    return (
      selects.find(
        (select) => select.dataset.kind === kind && select.dataset.id === id,
      ) ?? null
    );
  }

  /** Focus the select of one row once the render that follows a write has
   *  applied: a disabled select drops focus, and Confirm disappears after a
   *  success, so the root asks for the row's select (UI-SPEC S34 focus). */
  focusCategorySelect(kind: string, id: string): void {
    void this.updateComplete.then(() => {
      this._select(kind, id)?.focus();
    });
  }

  /** Show every row's server category after each render while unlocked. A
   *  pending write (or offline) keeps the select on the user's choice, as the
   *  consent card does; the revert runs once the post-write re-read replaced
   *  `rows` or the lock lifted after a failure. The option `selected`
   *  attributes only change with the bound value, so a write the server refused
   *  would otherwise leave the select on the user's choice. */
  protected updated(): void {
    if (this._locked()) {
      return;
    }
    const rows = this.rows ?? [];
    for (const row of rows) {
      const select = this._select(row.kind, row.id);
      if (select !== null && select.value !== row.category) {
        select.value = row.category;
      }
    }
  }

  private _row(lang: Lang, row: ShareRow) {
    const name = this._name(lang, row);
    const known = isKnownCategory(row.category);
    const locked = this._locked();
    const runs =
      row.n_runs === null || row.n_runs === undefined
        ? t(lang, "common.na")
        : tn(lang, "row.runs", row.n_runs);
    const source = t(
      lang,
      row.category_source === "user" ? "share.catsrc.user" : "share.catsrc.llm",
    );
    return html`<li class="item">
      <div class="name-block">
        <div class="name-line">
          <span class="name pg-body">${name}</span>
          <pg-chip
            .label=${t(
              lang,
              row.kind === "candidate" ? "share.kind.candidate" : "share.kind.device",
            )}
          ></pg-chip>
        </div>
        <p class="meta pg-label">${runs} · ${source}</p>
      </div>
      <select
        aria-label=${t(lang, "share.cat.select_aria", { name })}
        data-kind=${row.kind}
        data-id=${row.id}
        ?disabled=${locked}
        @change=${(event: Event) => this._onSelect(row, event)}
      >
        ${known
          ? nothing
          : html`<option value=${row.category} selected disabled>${this._categoryLabel(lang, row.category)}</option>`}
        ${SHARE_CATEGORIES.map(
          (code) => html`<option value=${code} ?selected=${row.category === code}>${t(lang, `share.category.${code}` as StringKey)}</option>`,
        )}
      </select>
      ${row.category_source === "llm"
        ? html`<pg-button
            class="confirm"
            variant="text"
            .label=${t(lang, this.pending ? "share.cat.saving" : "share.cat.confirm")}
            .ariaLabel=${t(lang, "share.cat.confirm_aria", {
              category: this._categoryLabel(lang, row.category),
              name,
            })}
            .disabled=${locked}
            @click=${() => this._onConfirm(row)}
          ></pg-button>`
        : nothing}
    </li>`;
  }

  protected render() {
    const rows = this.rows ?? [];
    if (rows.length === 0) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const summary = categorySummary(rows);
    return html`<section class="card"><div class="content">
      <h3 class="heading pg-heading">${t(lang, "share.cat.heading")}</h3>
      <p class="body pg-body">${t(lang, "share.cat.body")}</p>
      <p class="summary pg-label">${t(lang, "share.cat.summary", { auto: summary.auto, user: summary.user })}</p>
      ${summary.unknown > 0
        ? html`<pg-notice .label=${tn(lang, "share.cat.unknown", summary.unknown)}></pg-notice>`
        : nothing}
      <ul class="list">
        ${rows.map((row) => this._row(lang, row))}
      </ul>
    </div></section>`;
  }
}

if (!customElements.get("pg-share-categories-card")) {
  customElements.define("pg-share-categories-card", PgShareCategoriesCard);
}
