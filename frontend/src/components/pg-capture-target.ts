// `pg-capture-target`: the S6 capture target card (UI-SPEC S6, PANEL-04, owner Q6).
//
// A native `<select>` with a disabled placeholder, a `New device…` option and
// the candidate/device groups (an empty group is omitted), a Label hint, and a
// name field only while `New device…` is chosen. The chosen target and the
// typed name live in the session (the root passes them in and stores the
// changes), so they survive a tab switch and a panel remount (PITFALLS 22). The
// component never sends a display name as a label: an existing target carries
// its id. It emits `pg-target` (`{target}` where target is a ChosenTarget or
// null), `pg-name` (`{name}`) and `pg-retry`.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import type { CaptureTargets } from "../lib/api.ts";
import type { ChosenTarget } from "../lib/capture-view.ts";
import "./pg-button.ts";

export class PgCaptureTarget extends LitElement {
  static properties = {
    lang: { type: String },
    targets: { attribute: false },
    loading: { type: Boolean },
    error: { type: String },
    target: { attribute: false },
    name: { type: String },
    disabled: { type: Boolean },
    targetGone: { type: Boolean },
  };

  declare lang: Lang;
  declare targets: CaptureTargets | null;
  declare loading: boolean;
  declare error: string | null;
  declare target: ChosenTarget | null;
  declare name: string;
  declare disabled: boolean;
  declare targetGone: boolean;

  static styles = [
    tokens,
    fieldStyles,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      h3 {
        margin: 0 0 16px;
      }

      label {
        display: block;
        margin-bottom: 8px;
        color: var(--pg-text);
      }

      select {
        width: 100%;
        box-sizing: border-box;
      }

      .hint {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .name-row {
        margin-top: 16px;
      }

      .alert {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        margin: 0 0 12px;
        color: var(--pg-danger);
      }
    `,
  ];

  /** The select's value for the current choice. */
  private _value(): string {
    const target = this.target;
    if (target === null) {
      return "";
    }
    if (target.kind === "new_device") {
      return "new";
    }
    return `${target.kind}:${target.id}`;
  }

  private _emit(detail: { target?: ChosenTarget | null; name?: string }): void {
    this.dispatchEvent(
      new CustomEvent("pg-target", { detail, bubbles: true, composed: true }),
    );
  }

  private _onSelect(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value === "") {
      this._emit({ target: null });
      return;
    }
    if (value === "new") {
      this._emit({ target: { kind: "new_device", id: "", name: "" } });
      return;
    }
    const separator = value.indexOf(":");
    const kind = value.slice(0, separator);
    const id = value.slice(separator + 1);
    if (kind === "candidate" || kind === "device") {
      this._emit({ target: { kind, id, name: "" } });
    }
  }

  private _onName(event: Event): void {
    this._emit({ name: (event.target as HTMLInputElement).value });
  }

  private _onRetry(): void {
    this.dispatchEvent(
      new CustomEvent("pg-retry", { bubbles: true, composed: true }),
    );
  }

  private _renderTargets(lang: Lang) {
    const targets = this.targets;
    const candidates = targets?.candidates ?? [];
    const devices = targets?.devices ?? [];
    const value = this._value();
    return html`<select
      id="cap-target"
      ?disabled=${this.disabled || this.loading}
      aria-invalid=${this.targetGone ? "true" : nothing}
      .value=${value}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${value === "" ? "" : nothing}>
        ${this.loading ? t(lang, "common.loading") : t(lang, "cap.target.choose")}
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

  protected render() {
    const lang = this.lang ?? "en";
    const showName = this.target?.kind === "new_device";
    return html`<section class="card">
      <h3 class="pg-heading">${t(lang, "cap.target.heading")}</h3>
      ${this.error !== null
        ? html`<div class="alert" role="alert">
            <span class="pg-body"
              >${t(lang, "error.generic", { code: this.error })}</span
            >
            <pg-button
              variant="text"
              .label=${t(lang, "error.retry")}
              @click=${this._onRetry}
            ></pg-button>
          </div>`
        : nothing}
      <label class="pg-term" for="cap-target">${t(lang, "cap.target.field")}</label>
      ${this._renderTargets(lang)}
      ${this.targetGone
        ? html`<p class="field-error pg-label" role="alert">
            ${t(lang, "cap.err.target")}
          </p>`
        : nothing}
      <p class="hint pg-label">${t(lang, "cap.target.hint")}</p>
      ${showName
        ? html`<div class="field-row name-row">
            <label class="pg-term" for="cap-name"
              >${t(lang, "confirm.field")}</label
            >
            <input
              id="cap-name"
              type="text"
              .value=${this.name}
              ?disabled=${this.disabled}
              @input=${this._onName}
            />
          </div>`
        : nothing}
    </section>`;
  }
}

if (!customElements.get("pg-capture-target")) {
  customElements.define("pg-capture-target", PgCaptureTarget);
}
