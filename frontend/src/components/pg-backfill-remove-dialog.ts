// `pg-backfill-remove-dialog`: the Remove back-filled history confirmation
// (Phase 15; D-11, BKF-04).
//
// Extends `PgDialog` like `pg-merge-undo-dialog`: one body sentence naming the
// range and the kWh, the footer's safe default is the outlined `bkf.rm.cancel`
// ("Keep history"), which takes the initial focus so Escape and the first focus
// keep the history. The filled-danger submit reads `bkf.rm.cta` ("Remove history")
// and `bkf.rm.pending` ("Removing…") while the request is in flight. The decline
// is only a UI convenience; the server guards the removal with the record's
// `written_at` token (D-11).
import { css, html } from "lit";

import { t } from "../lib/i18n.ts";
import { formatDecimal, formatWhen } from "../lib/format.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";
import type { BackfillRecord } from "../lib/api.ts";

export class PgBackfillRemoveDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    tz: { type: String },
    record: { attribute: false },
  };

  declare tz: string;
  declare record: BackfillRecord | null;

  /** The device name in the title is bidi-isolated (long text). A subclass
   *  `static styles` REPLACES the base's, so the base must be spread first —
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

  /** The footer cancel is outlined: the noun-bearing "Keep history". */
  protected cancelVariant(): ButtonVariant {
    return "outlined";
  }

  /** The safe default is named explicitly: the "Keep history" cancel button. */
  protected cancelLabelKey(): StringKey {
    return "bkf.rm.cancel";
  }

  /** The submit is the one danger action (remove). */
  protected submitVariant(): ButtonVariant {
    return "filled-danger";
  }

  protected submitLabel(): string {
    return t(this.lang, this.pending ? "bkf.rm.pending" : "bkf.rm.cta");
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
    const na = t(lang, "common.na");
    const record = this.record;
    const kwh = record ? formatDecimal(lang, record.total_kwh, 2) ?? na : na;
    const from = record
      ? formatWhen(record.range_start_ms, this.tz, lang) ?? na
      : na;
    const to = record
      ? formatWhen(record.range_end_ms, this.tz, lang) ?? na
      : na;
    return html`<p class="pg-body">
      ${t(lang, "bkf.rm.body", { kwh, from, to })}
    </p>`;
  }
}

if (!customElements.get("pg-backfill-remove-dialog")) {
  customElements.define("pg-backfill-remove-dialog", PgBackfillRemoveDialog);
}
