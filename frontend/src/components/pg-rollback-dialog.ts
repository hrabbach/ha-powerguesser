// `pg-rollback-dialog`: the S79 roll-back confirmation (SET-08, D-17).
//
// Extends `PgDialog` exactly like `pg-merge-undo-dialog`: the safe default is the
// outlined `dev.rollback.keep` ("Keep current version"), which takes the initial
// focus so Escape and the first focus keep the version. The filled submit reads
// `dev.rollback.cta` ("Roll back") and `dev.rollback.pending` ("Rolling back…")
// while the request is in flight. The body names the target version and, only
// when the row's `undoes_merge` is true, the extra `dev.rollback.merge_note`
// paragraph. The in-flight lock lives in the base (`pg-dialog`): Escape and a
// backdrop click are ignored while a rollback is in flight (UI-SPEC E9 loading).
import { css, html, nothing } from "lit";

import { t } from "../lib/i18n.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

export class PgRollbackDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    // The version being restored (the `{v}` of title and body), or null.
    targetV: { attribute: false },
    // Whether rolling back also undoes an accepted merge (shows the merge note).
    undoesMerge: { attribute: false },
  };

  declare targetV: number | null;
  declare undoesMerge: boolean;

  /** The title is bidi-isolated (UI-SPEC S79 long text); a subclass
   *  `static styles` REPLACES the base's, so the base is spread first. */
  static styles = [
    ...PgDialog.styles,
    css`
      .title {
        unicode-bidi: isolate;
      }

      .merge-note {
        margin: 8px 0 0;
        color: var(--pg-text);
      }
    `,
  ];

  open(): void {
    super.open();
    void this.updateComplete.then(() => this._focusInitial());
  }

  /** The footer cancel is outlined (S79 footer): the noun-bearing "Keep current version". */
  protected cancelVariant(): ButtonVariant {
    return "outlined";
  }

  /** The safe default is named explicitly: the "Keep current version" cancel button. */
  protected cancelLabelKey(): StringKey {
    return "dev.rollback.keep";
  }

  /** The submit reads dev.rollback.cta, then dev.rollback.pending in flight. */
  protected submitLabel(): string {
    return t(this.lang, this.pending ? "dev.rollback.pending" : "dev.rollback.cta");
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
    const v = this.targetV ?? 0;
    return html`
      <p class="pg-body">${t(lang, "dev.rollback.body", { v })}</p>
      ${this.undoesMerge
        ? html`<p class="merge-note pg-body">${t(lang, "dev.rollback.merge_note")}</p>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-rollback-dialog")) {
  customElements.define("pg-rollback-dialog", PgRollbackDialog);
}
