// `pg-merge-undo-dialog`: the S29 Undo merge confirmation (D-16, MRG-07).
//
// Extends `PgDialog` like `pg-capture-delete-dialog`: one body sentence and no
// fields, the footer's safe default is the outlined `mrg.undo.cancel` ("Keep
// merge"), which takes the initial focus so Escape and the first focus keep the
// merge. The filled submit reads `mrg.undo.cta` ("Undo merge") and
// `mrg.undo.pending` ("Undoing…") while the request is in flight. The Plan 14-07
// hooks (`cancelVariant`, `cancelLabelKey`, `submitLabel`) carry the footer; the
// in-flight lock lives in the base (`pg-dialog`).
import { css, html } from "lit";

import { t } from "../lib/i18n.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgMergeUndoDialog extends PgDialog {
  /** The device name in the title is bidi-isolated (UI-SPEC S29 long text). A
   *  subclass `static styles` REPLACES the base's, so the base is spread first:
   *  Lit does not merge them up the superclass chain (review !38). */
  static styles = [
    ...PgDialog.styles,
    css`
      .title {
        unicode-bidi: isolate;
      }
    `,
  ];

  open(): void {
    super.open();
    void this.updateComplete.then(() => this._focusInitial());
  }

  /** The footer cancel is outlined (S29 footer): the noun-bearing "Keep merge". */
  protected cancelVariant(): ButtonVariant {
    return "outlined";
  }

  /** The safe default is named explicitly: the "Keep merge" cancel button. */
  protected cancelLabelKey(): StringKey {
    return "mrg.undo.cancel";
  }

  /** The submit reads mrg.undo.cta, then mrg.undo.pending in flight. */
  protected submitLabel(): string {
    return t(this.lang, this.pending ? "mrg.undo.pending" : "mrg.undo.cta");
  }

  /** Initial focus is the cancel button (the safe default; Escape triggers it). */
  private _focusInitial(): void {
    const cancel = this.renderRoot.querySelector(
      ".footer pg-button",
    ) as HTMLElement | null;
    const inner = cancel?.shadowRoot?.querySelector(
      "button",
    ) as HTMLButtonElement | null;
    inner?.focus();
  }

  protected renderBody() {
    const lang = this.lang ?? "en";
    return html`<p class="pg-body">${t(lang, "mrg.undo.dialog_body")}</p>`;
  }
}

if (!customElements.get("pg-merge-undo-dialog")) {
  customElements.define("pg-merge-undo-dialog", PgMergeUndoDialog);
}
