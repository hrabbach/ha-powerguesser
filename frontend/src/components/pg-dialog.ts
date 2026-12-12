// `pg-dialog`: the native `<dialog>` base for the panel's action dialogs (UI-SPEC Dialogs).
//
// One place owns the modal contract so every dialog behaves the same: the
// width/padding/radius/surface/divider/scrim tokens, the in-flight lock
// (`dialogMayClose`), the cancel + submit footer (the submit label from
// `submitLabelKey`) and the focus return to the element that opened the dialog.
// A subclass supplies its body (`renderBody`) and its submit payload
// (`submitDetail`). No open/close animation. The dialog element stays mounted
// and is shown imperatively with `showModal()`, so a Home Assistant re-render
// never discards the dialog or its field state (RESEARCH Pitfall 8).
import { LitElement, css, html, nothing, type TemplateResult } from "lit";

import { tokens } from "../styles/tokens.ts";
import { fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  dialogMayClose,
  submitLabelKey,
  type DialogKind,
} from "../lib/ui-state.ts";
import type { StringKey } from "../i18n/en.ts";
import "./pg-button.ts";
import type { ButtonVariant } from "./pg-button.ts";

/** The deepest focused element, following shadow roots (the real opener button). */
function deepestActive(): HTMLElement | null {
  let active = document.activeElement as HTMLElement | null;
  while (active?.shadowRoot?.activeElement) {
    active = active.shadowRoot.activeElement as HTMLElement;
  }
  return active;
}

export abstract class PgDialog extends LitElement {
  static properties = {
    lang: { type: String },
    dialogKind: { type: String },
    heading: { type: String },
    pending: { type: Boolean },
    errorText: { type: String },
  };

  declare lang: Lang;
  declare dialogKind: DialogKind;
  declare heading: string;
  declare pending: boolean;
  declare errorText: string | null;

  private _opener: HTMLElement | null = null;

  static styles = [
    tokens,
    fieldStyles,
    css`
      dialog {
        box-sizing: border-box;
        width: min(480px, calc(100vw - 32px));
        max-height: calc(100dvh - 32px);
        overflow: auto;
        margin: auto;
        padding: 24px;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        color: var(--pg-text);
      }

      dialog::backdrop {
        background: var(--pg-scrim);
      }

      .title {
        margin: 0 0 16px;
      }

      .alert {
        margin: 0 0 16px;
        color: var(--pg-danger);
      }

      .footer {
        display: flex;
        justify-content: flex-end;
        gap: 8px;
        margin-top: 24px;
      }

      @media (max-width: 479px) {
        .footer {
          flex-direction: column;
        }

        .footer pg-button {
          flex: 1 1 auto;
        }
      }
    `,
  ];

  /** The dialog's body (fields, warnings), without the alert or the footer. */
  protected abstract renderBody(): TemplateResult;

  /** The payload of the `pg-submit` event, e.g. `{ name, override }`. */
  protected submitDetail(): unknown {
    return null;
  }

  /** The submit button's variant. The Dismiss dialog overrides this with
   *  `filled-danger` (UI-SPEC Buttons: the dismiss submit is the one danger
   *  action); every other dialog keeps the filled accent. */
  protected submitVariant(): ButtonVariant {
    return "filled";
  }

  /** The cancel button's variant. Defaults to `text` (every Phase 10-13 footer);
   *  a dialog that owns a noun-bearing cancel overrides it with `outlined`
   *  (UI-SPEC S25 step 6 / S26 step 7). */
  protected cancelVariant(): ButtonVariant {
    return "text";
  }

  /** A dialog's own rule for keeping the submit disabled (UI-SPEC E4 zero-one-many:
   *  the Merge picker's submit stays disabled until one candidate is ticked).
   *  Defaults to false; the base adds the in-flight `pending` lock on top. */
  protected submitDisabled(): boolean {
    return false;
  }

  /** Whether the submit button is shown at all. Defaults to true; the Compare
   *  picker hides it when there is nothing to pick (S4 empty: only the cancel
   *  button). */
  protected submitVisible(): boolean {
    return true;
  }

  /** The cancel button's string key, defaulting to the dialog's own `<kind>.cancel`.
   *  A dialog may override it to name its safe default explicitly (the Dismiss
   *  dialog returns `dismiss.cancel`, its "Keep candidate"). */
  protected cancelLabelKey(): StringKey {
    return `${this.dialogKind}.cancel` as StringKey;
  }

  private get _dialogEl(): HTMLDialogElement | null {
    return this.renderRoot.querySelector("dialog");
  }

  /** Whether the native dialog is currently shown. A handler that also runs with
   *  the dialog closed (the device card's Cancel back-fill) can route a failure
   *  to a toast instead of the in-dialog alert (review !38). */
  get isOpen(): boolean {
    return this._dialogEl?.open ?? false;
  }

  /** Show the modal; the element that currently has focus becomes the opener. */
  open(): void {
    this._opener = deepestActive();
    const dialog = this._dialogEl;
    if (dialog && !dialog.open) {
      dialog.showModal();
    }
  }

  /** Close the dialog and return focus to its opener. */
  close(): void {
    this._finish();
  }

  /** Dispatch the submit event unless a request is already in flight. */
  protected submit(): void {
    if (this.pending) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-submit", {
        detail: this.submitDetail(),
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _finish(): void {
    const dialog = this._dialogEl;
    if (dialog?.open) {
      dialog.close();
    }
    // The opener can be removed by a list refresh while the dialog is open:
    // never move focus to a detached node (review !24).
    if (this._opener?.isConnected) {
      this._opener.focus();
    }
  }

  private _cancel(): void {
    this.dispatchEvent(
      new CustomEvent("pg-cancel", { bubbles: true, composed: true }),
    );
    this._finish();
  }

  /** Escape: the native cancel event, ignored while a request is in flight. */
  private _onCancel = (event: Event): void => {
    if (!dialogMayClose(this.pending, "escape")) {
      event.preventDefault();
      return;
    }
    this._cancel();
  };

  /** A click on the dialog element itself but outside its box is a backdrop
   *  click. The dialog has 24 px padding, so a click on that padding has the
   *  dialog as its target yet is inside the box and must not cancel and discard
   *  the typed text (review !24). */
  private _onBackdrop = (event: MouseEvent): void => {
    const dialog = this._dialogEl;
    if (dialog === null || event.target !== dialog) {
      return;
    }
    const rect = dialog.getBoundingClientRect();
    const inside =
      event.clientX >= rect.left &&
      event.clientX <= rect.right &&
      event.clientY >= rect.top &&
      event.clientY <= rect.bottom;
    if (inside) {
      return;
    }
    if (!dialogMayClose(this.pending, "backdrop")) {
      return;
    }
    this._cancel();
  };

  private _cancelLabel(): string {
    return t(this.lang, this.cancelLabelKey());
  }

  /** The submit button's label. Defaults to the dialog's own `<kind>.cta` /
   *  `<kind>.pending`; the Compare picker overrides it (it has no `<kind>.pending`). */
  protected submitLabel(): string {
    return t(this.lang, submitLabelKey(this.dialogKind, this.pending));
  }

  protected render() {
    return html`
      <dialog @cancel=${this._onCancel} @click=${this._onBackdrop}>
        <h2 class="title pg-heading">${this.heading}</h2>
        ${this.renderBody()}
        ${this.errorText
          ? html`<p class="alert pg-body" role="alert">${this.errorText}</p>`
          : nothing}
        <div class="footer">
          <pg-button
            variant=${this.cancelVariant()}
            .label=${this._cancelLabel()}
            .disabled=${this.pending}
            @click=${() => this._cancel()}
          ></pg-button>
          ${this.submitVisible()
            ? html`<pg-button
                variant=${this.submitVariant()}
                .label=${this.submitLabel()}
                .disabled=${this.pending || this.submitDisabled()}
                @click=${() => this.submit()}
              ></pg-button>`
            : nothing}
        </div>
      </dialog>
    `;
  }
}
