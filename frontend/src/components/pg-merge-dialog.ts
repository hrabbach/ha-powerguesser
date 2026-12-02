// `pg-merge-dialog`: the Merge candidate dialog (UI-SPEC Dialogs, E4).
//
// A checkbox list of the other visible candidates (the panel passes the rows,
// the target excluded), each row the candidate's name plus its `row.share` meta
// (`common.na` when missing), at least 44 px high and scrolling after 8 rows.
// The first checkbox takes the initial focus; the submit is filled `merge.cta`
// and stays disabled until at least one ticked row still resolves to a source in
// the current list, with `merge.none_selected` shown while none do (so a ticked
// id a refresh removed never leaves the submit enabled with nothing to send).
// On submit the dialog sends the target row's `expect` and `mergeSources(...)`;
// the server re-resolves the target and every source and refuses the whole
// action on any miss (D-10).
import { css, html, nothing } from "lit";

import { t, type Lang } from "../lib/i18n.ts";
import { formatPercent } from "../lib/format.ts";
import { type CandidateRow, type MergeSource } from "../lib/api.ts";
import { mergeSources } from "../lib/ui-state.ts";
import { PgDialog } from "./pg-dialog.ts";

export class PgMergeDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    rows: { attribute: false },
    targetId: { type: String },
  };

  declare rows: CandidateRow[];
  declare targetId: string;

  private _ticked = new Set<string>();

  open(): void {
    this._ticked = new Set();
    super.open();
    void this.updateComplete.then(() => this._focusFirst());
  }

  protected submitDetail(): unknown {
    return {
      sources: this._resolvedSources(),
    };
  }

  protected submitDisabled(): boolean {
    return this._resolvedSources().length === 0;
  }

  /** The sources the submit would actually send: the ticked rows that the
   *  current `rows` still carry, in list order, never the target. Deriving the
   *  enabled state and the helper from this keeps them in step with what
   *  `mergeSources` sends after a list refresh dropped a ticked id (review !24). */
  private _resolvedSources(): MergeSource[] {
    return mergeSources(this.rows ?? [], [...this._ticked], this.targetId);
  }

  private _focusFirst(): void {
    const input = this.renderRoot.querySelector<HTMLInputElement>(
      "input[type='checkbox']",
    );
    input?.focus();
  }

  private _onTick = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    const id = input.value;
    if (input.checked) {
      this._ticked.add(id);
    } else {
      this._ticked.delete(id);
    }
    this.requestUpdate();
  };

  private _meta(lang: Lang, row: CandidateRow): string {
    const na = t(lang, "common.na");
    if (row.share_train === null || row.share_train === undefined) {
      return na;
    }
    const pct = formatPercent(lang, row.share_train) ?? na;
    return t(lang, "row.share", { pct });
  }

  static styles = [
    ...PgDialog.styles,
    css`
      .group-label {
        display: block;
        margin: 16px 0 8px;
        color: var(--pg-text);
      }

      .list {
        display: flex;
        flex-direction: column;
        max-height: 352px;
        overflow-y: auto;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
      }

      .row {
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

      .row + .row {
        border-top: 1px solid var(--pg-divider);
      }

      .row input {
        flex: 0 0 auto;
      }

      .meta-wrap {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }

      .name {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .helper {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  protected renderBody() {
    const lang = this.lang ?? "en";
    const rows = this.rows ?? [];
    const none = this._resolvedSources().length === 0;
    return html`
      <p class="pg-body">${t(lang, "merge.body")}</p>
      <p class="group-label pg-label" id="merge-field">
        ${t(lang, "merge.field")}
      </p>
      <div class="list" role="group" aria-labelledby="merge-field">
        ${rows.map(
          (row) => html`<label class="row">
            <input
              type="checkbox"
              .value=${row.signature_id}
              ?checked=${this._ticked.has(row.signature_id)}
              ?disabled=${this.pending}
              @change=${this._onTick}
            />
            <span class="meta-wrap">
              <span class="name pg-body"
                >${row.name ?? t(lang, "candidate.unnamed")}</span
              >
              <span class="meta pg-label">${this._meta(lang, row)}</span>
            </span>
          </label>`,
        )}
      </div>
      ${none
        ? html`<p class="helper pg-label">${t(lang, "merge.none_selected")}</p>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-merge-dialog")) {
  customElements.define("pg-merge-dialog", PgMergeDialog);
}
