// `pg-capture-delete-dialog`: the Delete capture dialog (UI-SPEC S11, CAP-05).
//
// An explicit confirmation before a delete (T-11-21, the prohibitions): one body
// sentence and no fields, a filled-danger `capdel.cta` submit and the safe-default
// cancel button `capdel.cancel` ("Keep capture") that takes the initial focus, so
// Escape and the first focus keep the capture. The in-flight lock lives in the
// base (`pg-dialog`).
import { html } from "lit";

import { t } from "../lib/i18n.ts";
import { capdelInitialFocus } from "../lib/ui-state.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgCaptureDeleteDialog extends PgDialog {
  open(): void {
    super.open();
    void this.updateComplete.then(() => this._focusInitial());
  }

  protected submitVariant(): ButtonVariant {
    return "filled-danger";
  }

  /** The safe default is named explicitly: the "Keep capture" cancel button. */
  protected cancelLabelKey(): StringKey {
    return "capdel.cancel";
  }

  /** Initial focus is the cancel button (the safe default, `capdelInitialFocus`). */
  private _focusInitial(): void {
    if (capdelInitialFocus !== "cancel") {
      return;
    }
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
    return html`<p class="pg-body">${t(lang, "capdel.body")}</p>`;
  }
}

if (!customElements.get("pg-capture-delete-dialog")) {
  customElements.define("pg-capture-delete-dialog", PgCaptureDeleteDialog);
}
