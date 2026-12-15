// `pg-training-cancel-dialog`: the S55 Cancel confirm (D-04, D-11, D-30).
//
// Extends `PgDialog` like `pg-merge-undo-dialog`: the safe default is the
// outlined `Keep running` (training.cancel.keep), which takes the initial focus,
// so Escape and a backdrop click keep the run (both ignored while the request is
// in flight, in the base). The submit is the one `filled-danger` control of the
// tab, `Cancel run` / `Cancelling…` (training.cancel.cta / training.cancel.pending).
// One body paragraph (training.cancel.body); the title is passed in by the tab.
import { html } from "lit";

import { t } from "../lib/i18n.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgTrainingCancelDialog extends PgDialog {
  /** PgDialog's styles, spread first: a subclass `static styles` replaces the
   *  base's, so Lit does not merge them up the superclass chain (review !38). */
  static styles = [...PgDialog.styles];

  open(): void {
    super.open();
    void this.updateComplete.then(() => this._focusInitial());
  }

  /** The footer cancel is outlined (S55 footer): the noun-bearing "Keep running". */
  protected cancelVariant(): ButtonVariant {
    return "outlined";
  }

  /** The safe default is named explicitly: the "Keep running" cancel button. */
  protected cancelLabelKey(): StringKey {
    return "training.cancel.keep";
  }

  /** The submit is the tab's only filled-danger control (S55, owner decision Q1). */
  protected submitVariant(): ButtonVariant {
    return "filled-danger";
  }

  /** The submit reads training.cancel.cta, training.cancel.pending in flight. */
  protected submitLabel(): string {
    return t(
      this.lang,
      this.pending ? "training.cancel.pending" : "training.cancel.cta",
    );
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
    return html`<p class="pg-body">${t(lang, "training.cancel.body")}</p>`;
  }
}

if (!customElements.get("pg-training-cancel-dialog")) {
  customElements.define("pg-training-cancel-dialog", PgTrainingCancelDialog);
}
