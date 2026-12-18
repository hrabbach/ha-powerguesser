// `pg-dismiss-dialog`: the Dismiss candidate dialog (UI-SPEC Dialogs, E5).
//
// The panel's confirmation step before a dismiss (the dismiss itself is not
// undone by it): one body sentence and no fields, a filled-danger
// `dismiss.cta` submit and the safe-default cancel button `dismiss.cancel`
// ("Keep candidate") that takes the initial focus. Escape triggers the same
// cancel, so Escape keeps the candidate. The backend result is the same
// dismiss the review actions perform (D-14).
import { html } from "lit";

import { t } from "../lib/i18n.ts";
import { dismissInitialFocus } from "../lib/ui-state.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgDismissDialog extends PgDialog {
  open(): void {
    super.open();
    void this.updateComplete.then(() => this._focusInitial());
  }

  protected submitVariant(): ButtonVariant {
    return "filled-danger";
  }

  /** The safe default is named explicitly: the Dismiss dialog's cancel button is
   *  `dismiss.cancel` ("Keep candidate"), the outcome Escape also triggers. */
  protected cancelLabelKey(): StringKey {
    return "dismiss.cancel";
  }

  /** Initial focus is the cancel button (the safe default, `dismissInitialFocus`). */
  private _focusInitial(): void {
    if (dismissInitialFocus !== "cancel") {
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
    return html`<p class="pg-body">${t(lang, "dismiss.body")}</p>`;
  }
}

if (!customElements.get("pg-dismiss-dialog")) {
  customElements.define("pg-dismiss-dialog", PgDismissDialog);
}
