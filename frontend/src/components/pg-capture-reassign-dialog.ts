// `pg-capture-reassign-dialog`: the Reassign capture dialog (UI-SPEC S11, CAP-05).
//
// The same target select as S6 (including `New device…` and its name field) and
// a `capre.cta` submit; the initial focus is the select. The name is submitted
// exactly as typed (the server is the only judge); a server `name_invalid` shows
// `name.invalid` on the field and stays open. The in-flight lock lives in the base
// (`pg-dialog`).
import { html, nothing } from "lit";

import { t, type Lang } from "../lib/i18n.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { CaptureTargets } from "../lib/api.ts";
import type { ChosenTarget } from "../lib/capture-view.ts";

export class PgCaptureReassignDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    targets: { attribute: false },
    initialTarget: { attribute: false },
    initialName: { type: String },
  };

  declare targets: CaptureTargets | null;
  declare initialTarget: ChosenTarget | null;
  declare initialName: string;

  private _target: ChosenTarget | null = null;
  private _name = "";
  private _serverInvalid = false;

  open(): void {
    this._serverInvalid = false;
    this._target = this.initialTarget ?? null;
    this._name = this.initialName ?? "";
    // The fields above are plain (non-reactive) state: without an explicit
    // request the dialog stays mounted with the previous open's values, so a
    // reopen would show the old target while submitDetail() returns the reset
    // initialTarget (review !26).
    this.requestUpdate();
    super.open();
    void this.updateComplete.then(() => this._focusSelect());
  }

  /** Show the server's `name_invalid` on the field; the dialog stays open. */
  showNameInvalid(): void {
    this._serverInvalid = true;
    this.requestUpdate();
    void this.updateComplete.then(() => this._focusName());
  }

  protected submitDetail(): unknown {
    return { target: this._target, name: this._name };
  }

  private _value(): string {
    const target = this._target;
    if (target === null) {
      return "";
    }
    if (target.kind === "new_device") {
      return "new";
    }
    return `${target.kind}:${target.id}`;
  }

  private _focusSelect(): void {
    const select = this.renderRoot.querySelector("select") as HTMLSelectElement | null;
    select?.focus();
  }

  private _focusName(): void {
    const input = this.renderRoot.querySelector("input") as HTMLInputElement | null;
    input?.focus();
    input?.select();
  }

  private _onSelect = (event: Event): void => {
    const value = (event.target as HTMLSelectElement).value;
    this._serverInvalid = false;
    if (value === "") {
      this._target = null;
    } else if (value === "new") {
      this._target = { kind: "new_device", id: "", name: "" };
    } else {
      const separator = value.indexOf(":");
      const kind = value.slice(0, separator);
      const id = value.slice(separator + 1);
      if (kind === "candidate" || kind === "device") {
        this._target = { kind, id, name: "" };
      }
    }
    this.requestUpdate();
  };

  private _onName = (event: Event): void => {
    this._name = (event.target as HTMLInputElement).value;
    if (this._serverInvalid) {
      this._serverInvalid = false;
    }
    this.requestUpdate();
  };

  private _renderTargets(lang: Lang) {
    const candidates = this.targets?.candidates ?? [];
    const devices = this.targets?.devices ?? [];
    const value = this._value();
    return html`<select
      id="capre-target"
      .value=${value}
      ?disabled=${this.pending}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${value === "" ? "" : nothing}>
        ${t(lang, "cap.target.choose")}
      </option>
      <option value="new">${t(lang, "cap.target.new")}</option>
      ${candidates.length > 0
        ? html`<optgroup label=${t(lang, "group.candidates")}>
            ${candidates.map(
              (option) => html`<option value=${`candidate:${option.id}`}>
                ${option.name ?? t(lang, "candidate.unnamed")}
              </option>`,
            )}
          </optgroup>`
        : nothing}
      ${devices.length > 0
        ? html`<optgroup label=${t(lang, "group.devices")}>
            ${devices.map(
              (option) => html`<option value=${`device:${option.id}`}>
                ${option.name ?? t(lang, "candidate.unnamed")}
              </option>`,
            )}
          </optgroup>`
        : nothing}
    </select>`;
  }

  protected renderBody() {
    const lang = this.lang ?? "en";
    const showName = this._target?.kind === "new_device";
    return html`
      <p class="pg-body">${t(lang, "capre.body")}</p>
      <div class="field-row">
        <label class="pg-term" for="capre-target"
          >${t(lang, "cap.target.field")}</label
        >
        ${this._renderTargets(lang)}
      </div>
      ${showName
        ? html`<div class="field-row">
            <label class="pg-term" for="capre-name"
              >${t(lang, "confirm.field")}</label
            >
            <input
              id="capre-name"
              type="text"
              .value=${this._name}
              ?disabled=${this.pending}
              aria-invalid=${this._serverInvalid ? "true" : nothing}
              aria-describedby="capre-name-slot"
              @input=${this._onName}
            />
            <span
              id="capre-name-slot"
              class="pg-label ${this._serverInvalid ? "field-error" : "field-hint"}"
            >
              ${this._serverInvalid ? t(lang, "name.invalid") : nothing}
            </span>
          </div>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-capture-reassign-dialog")) {
  customElements.define("pg-capture-reassign-dialog", PgCaptureReassignDialog);
}
