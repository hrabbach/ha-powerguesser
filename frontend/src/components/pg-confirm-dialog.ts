// `pg-confirm-dialog`: the Confirm device dialog (UI-SPEC Dialogs, E4).
//
// Shows `confirm.body`, the preview warning when the candidate is a preview or
// a capture preview, and the capture-gate warning with a `Confirm anyway`
// checkbox when the row carries a gate. The name field behaves exactly like the
// Rename dialog's (submitted as typed, advisory empty-name hint, server-driven
// inline `name.invalid`). A server `preview_needs_runs` re-shows the gate
// warning and the checkbox; ticking it sends `override` true.
import { css, html, nothing } from "lit";

import { t, tn } from "../lib/i18n.ts";
import { nameHint } from "../lib/ui-state.ts";
import { type CandidateStatus } from "../lib/api.ts";
import { PgDialog } from "./pg-dialog.ts";

export class PgConfirmDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    initialName: { attribute: false },
    status: { type: String },
    gate: { attribute: false },
  };

  declare initialName: string;
  declare status: CandidateStatus;
  declare gate: { n: number; required: number } | null;

  private _value = "";
  private _override = false;
  private _serverInvalid = false;
  private _gateShown = false;

  open(): void {
    this._serverInvalid = false;
    this._override = false;
    this._gateShown = false;
    this._value = this.initialName ?? "";
    super.open();
    void this.updateComplete.then(() => this._focusField());
  }

  /** The server's `name_invalid`: show it on the field, keep the dialog open. */
  showNameInvalid(): void {
    this._serverInvalid = true;
    this.requestUpdate();
    void this.updateComplete.then(() => this._focusField());
  }

  /** The server's `preview_needs_runs`: re-show the gate warning and checkbox. */
  showGate(): void {
    this._gateShown = true;
    this.requestUpdate();
  }

  protected submitDetail(): unknown {
    return { name: this._value, override: this._override };
  }

  private _focusField(): void {
    const input = this.renderRoot.querySelector<HTMLInputElement>(
      "input[type='text']",
    );
    if (input) {
      input.focus();
      input.select();
    }
  }

  private _onInput = (event: Event): void => {
    this._value = (event.target as HTMLInputElement).value;
    if (this._serverInvalid) {
      this._serverInvalid = false;
    }
    this.requestUpdate();
  };

  private _onOverride = (event: Event): void => {
    this._override = (event.target as HTMLInputElement).checked;
  };

  private _onKeydown = (event: KeyboardEvent): void => {
    if (event.key === "Enter") {
      event.preventDefault();
      this.submit();
    }
  };

  static styles = [
    ...PgDialog.styles,
    css`
      .warning {
        margin: 8px 0 16px;
        color: var(--pg-text);
      }

      .anyway-row {
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        margin-bottom: 8px;
        cursor: pointer;
      }
    `,
  ];

  protected renderBody() {
    const lang = this.lang ?? "en";
    const preview =
      this.status === "preview" || this.status === "capture_preview";
    // `gate` is set through a property binding and is undefined (not null) until
    // assigned, so normalise it before the gated test (review !24).
    const gate = this.gate ?? null;
    const gated = gate !== null || this._gateShown;
    const showError = this._serverInvalid;
    const showHint = !showError && nameHint(this._value);
    return html`
      <p class="pg-body">${t(lang, "confirm.body")}</p>
      ${gate
        ? html`<p class="warning pg-body">
            ${t(lang, "confirm.warn_gate", {
              runs: tn(lang, "runs_captured", gate.n),
              required: gate.required,
            })}
          </p>`
        : preview
          ? html`<p class="warning pg-body">${t(lang, "confirm.warn_preview")}</p>`
          : nothing}
      <div class="field-row">
        <label class="pg-label" for="confirm-name"
          >${t(lang, "confirm.field")}</label
        >
        <input
          id="confirm-name"
          type="text"
          .value=${this._value}
          ?disabled=${this.pending}
          aria-invalid=${showError ? "true" : nothing}
          aria-describedby="confirm-name-slot"
          @input=${this._onInput}
          @keydown=${this._onKeydown}
        />
        <span
          id="confirm-name-slot"
          class="pg-label ${showError ? "field-error" : "field-hint"}"
        >
          ${showError || showHint ? t(lang, "name.invalid") : nothing}
        </span>
      </div>
      ${gated
        ? html`<label class="anyway-row">
            <input
              type="checkbox"
              .checked=${this._override}
              ?disabled=${this.pending}
              @change=${this._onOverride}
            />
            <span class="pg-body">${t(lang, "confirm.anyway")}</span>
          </label>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-confirm-dialog")) {
  customElements.define("pg-confirm-dialog", PgConfirmDialog);
}
