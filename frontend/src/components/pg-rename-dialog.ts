// `pg-rename-dialog`: the Rename candidate dialog (UI-SPEC Dialogs, E4).
//
// The name is submitted exactly as typed: the server's `normalise_name` is the
// only judge of it (owner decision 2026-11-28; REQUIREMENTS Out of Scope). The
// client check is advisory only — while the trimmed field is empty `nameHint`
// shows `name.invalid` as a neutral Label with no danger colour and no
// `aria-invalid`, and the submit button stays enabled. A server `name_invalid`
// replaces the hint with the danger style on the field until the field is
// edited. No `maxlength` attribute (UTF-16 units would reject valid names).
import { html, nothing } from "lit";

import { t } from "../lib/i18n.ts";
import { nameHint } from "../lib/ui-state.ts";
import { PgDialog } from "./pg-dialog.ts";

export class PgRenameDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    initialName: { attribute: false },
    firstLabel: { type: String },
  };

  declare initialName: string;
  declare firstLabel: string | null;

  private _value = "";
  private _serverInvalid = false;

  open(): void {
    this._serverInvalid = false;
    this._value = this.initialName ?? "";
    super.open();
    void this.updateComplete.then(() => this._focusField());
  }

  /** Show the server's `name_invalid` on the field; the dialog stays open. */
  showNameInvalid(): void {
    this._serverInvalid = true;
    this.requestUpdate();
    void this.updateComplete.then(() => this._focusField());
  }

  protected submitDetail(): unknown {
    return { name: this._value };
  }

  private _focusField(): void {
    const input = this.renderRoot.querySelector("input");
    if (input) {
      input.focus();
      input.select();
    }
  }

  private _onInput = (event: Event): void => {
    this._value = (event.target as HTMLInputElement).value;
    // Editing the field clears the server error; the advisory hint then applies.
    if (this._serverInvalid) {
      this._serverInvalid = false;
    }
    this.requestUpdate();
  };

  private _onKeydown = (event: KeyboardEvent): void => {
    if (event.key === "Enter") {
      event.preventDefault();
      this.submit();
    }
  };

  protected renderBody() {
    const lang = this.lang ?? "en";
    const showError = this._serverInvalid;
    const showHint = !showError && nameHint(this._value);
    return html`
      <div class="field-row">
        <label class="pg-label" for="rename-name"
          >${t(lang, "rename.field")}</label
        >
        <input
          id="rename-name"
          type="text"
          .value=${this._value}
          ?disabled=${this.pending}
          aria-invalid=${showError ? "true" : nothing}
          aria-describedby="rename-name-slot"
          @input=${this._onInput}
          @keydown=${this._onKeydown}
        />
        <span
          id="rename-name-slot"
          class="pg-label ${showError ? "field-error" : "field-hint"}"
        >
          ${showError || showHint ? t(lang, "name.invalid") : nothing}
        </span>
      </div>
      ${this.firstLabel
        ? html`<p class="pg-label first-seen">
            ${t(lang, "rename.first_seen", { label: this.firstLabel })}
          </p>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-rename-dialog")) {
  customElements.define("pg-rename-dialog", PgRenameDialog);
}
