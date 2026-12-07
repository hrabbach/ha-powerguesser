// `pg-occurrence-dismiss-dialog`: the S20 plug-labelled capture confirm dialog
// (DISM-05, D-10).
//
// Opened only for a run the read model marks `plug_labelled` (D-22): an explicit
// confirmation before dismissing measured ground truth. No fields; a filled-danger
// `occcfm.cta` submit and the safe-default cancel button `occcfm.cancel`
// ("Keep run") that takes the initial focus, so Escape and the first focus keep
// the run. The in-flight lock and the width/padding/max-height contract live in
// the base (`pg-dialog`): while a request is in flight the controls are disabled,
// Escape and the backdrop are ignored, and the submit label is `occ.dismiss_pending`.
import { html } from "lit";

import { t } from "../lib/i18n.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgOccurrenceDismissDialog extends PgDialog {
  open(): void {
    super.open();
    void this.updateComplete.then(() => this._focusInitial());
  }

  protected submitVariant(): ButtonVariant {
    return "filled-danger";
  }

  /** The safe default is named explicitly: the "Keep run" cancel button. */
  protected cancelLabelKey(): StringKey {
    return "occcfm.cancel";
  }

  /** The submit label is the dialog's own key set, not `<kind>.cta` (S20). */
  protected submitLabel(): string {
    return t(this.lang, this.pending ? "occ.dismiss_pending" : "occcfm.cta");
  }

  /** The submit acknowledges the plug-labelled gate (DISM-05). */
  protected submitDetail(): unknown {
    return { confirm_plug_run: true };
  }

  /** Initial focus is the cancel button (the safe default, "Keep run"). */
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
    return html`<p class="pg-body">${t(lang, "occcfm.body")}</p>`;
  }
}

if (!customElements.get("pg-occurrence-dismiss-dialog")) {
  customElements.define("pg-occurrence-dismiss-dialog", PgOccurrenceDismissDialog);
}
