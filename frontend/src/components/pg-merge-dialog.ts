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
import type { StringKey } from "../i18n/en.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";

/** The four fields both a Review candidate row and a device's `merge_candidates`
 *  entry carry, so this one dialog renders either kind (review L502@3fab1ca). */
export type MergeDialogRow = Pick<
  CandidateRow,
  "signature_id" | "expect" | "name" | "share_train"
>;

export class PgMergeDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    rows: { attribute: false },
    targetId: { type: String },
    // "candidate" (the existing candidate-to-candidate dialog) or "device"
    // (S25: merge candidates into a confirmed device).
    targetKind: { type: String },
    // S25: the device already carries a pending merge, so show mrg.dev.replace_note.
    replaceNote: { type: Boolean },
  };

  declare rows: MergeDialogRow[];
  declare targetId: string;
  declare targetKind: "candidate" | "device";
  declare replaceNote: boolean;

  private _ticked = new Set<string>();

  open(): void {
    this._ticked = new Set();
    super.open();
    const empty = (this.rows ?? []).length === 0;
    void this.updateComplete.then(() => {
      if (empty) {
        this._focusCancel();
      } else {
        this._focusFirst();
      }
    });
  }

  /** The S25 device mode overrides its footer and copy (UI-SPEC S25 step 6);
   *  the candidate mode keeps the shipped E4 dialog unchanged. */
  protected cancelLabelKey(): StringKey {
    return this.targetKind === "device" ? "mrg.dev.cancel" : "merge.cancel";
  }

  protected cancelVariant(): ButtonVariant {
    return this.targetKind === "device" ? "outlined" : "text";
  }

  protected submitLabel(): string {
    if (this.targetKind === "device") {
      return t(this.lang, this.pending ? "mrg.dev.pending" : "mrg.dev.cta");
    }
    return super.submitLabel();
  }

  /** With no eligible candidate the S25 list, field label and submit are hidden
   *  (only the cancel remains); the candidate dialog keeps the base default. */
  protected submitVisible(): boolean {
    if (this.targetKind === "device") {
      return (this.rows ?? []).length > 0;
    }
    return super.submitVisible();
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

  /** The S25 empty state's initial focus: its cancel button (UI-SPEC S25 empty). */
  private _focusCancel(): void {
    const host = this.renderRoot.querySelector(".footer pg-button") as
      | HTMLElement
      | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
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

  private _meta(lang: Lang, row: MergeDialogRow): string {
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
        position: relative;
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

      /* A native checkbox keeps its semantics and keyboard behaviour; its hit
         target is the full 44 px row, while the .mark span draws the small box
         the row shows (the pg-compare-dialog / pg-merge-device-dialog pattern,
         UI-SPEC item 46). The label wraps both, so the whole row remains
         clickable. */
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

      /* S25: the replace note (a Label line, 8 px above the field) and the
         empty-state body that stands in for the list, field and submit. */
      .replace {
        margin: 8px 0;
        color: var(--pg-text-2);
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  protected renderBody() {
    const lang = this.lang ?? "en";
    const device = this.targetKind === "device";
    const lines = this.rows ?? [];
    const empty = device && lines.length === 0;
    const bodyKey: StringKey = device ? "mrg.dev.body" : "merge.body";
    const fieldKey: StringKey = device ? "mrg.dev.field" : "merge.field";
    const none = this._resolvedSources().length === 0;
    return html`
      <p class="pg-body">${t(lang, bodyKey)}</p>
      ${device && this.replaceNote
        ? html`<p class="replace pg-label">${t(lang, "mrg.dev.replace_note")}</p>`
        : nothing}
      ${empty
        ? html`<p class="empty pg-body">${t(lang, "mrg.dev.none")}</p>`
        : html`
            <p class="group-label pg-label" id="merge-field">
              ${t(lang, fieldKey)}
            </p>
            <div class="list" role="group" aria-labelledby="merge-field">
              ${lines.map(
                (row) => html`<label class="row">
                  <input
                    type="checkbox"
                    .value=${row.signature_id}
                    ?checked=${this._ticked.has(row.signature_id)}
                    ?disabled=${this.pending}
                    @change=${this._onTick}
                  />
                  <span class="mark" aria-hidden="true"></span>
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
          `}
    `;
  }
}

if (!customElements.get("pg-merge-dialog")) {
  customElements.define("pg-merge-dialog", PgMergeDialog);
}
