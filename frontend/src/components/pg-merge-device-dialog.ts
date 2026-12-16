// `pg-merge-device-dialog`: the S26 device picker (D-09b, D-10).
//
// A `pg-dialog` (native modal) with one radio group of the confirmed switched
// devices a candidate can be merged into. The rows reuse `pg-compare-dialog`'s
// geometry (44 px hit area, 8 px gap, 1 px dividers, a 352 px / 8-row scroll, an
// 18 px drawn mark) so no new control style exists. An optional `preselect`
// (a device uuid, S62) pre-checks the matching row on open and is ignored when
// absent from the list; the shipped openers pass none, so nothing is checked.
// The submit is the filled `mrg.cand.cta`, disabled until a device is picked and
// hidden entirely when there is none to pick (the S26 empty state). The row meta
// is the validation words (`dev.chip.*` from `unvalidated`/`via`) and, when the
// device already carries a merge, ` · chip.merge_pending`. Names and text are
// text bindings only (D-06, T-14-19).
import { css, html, nothing } from "lit";

import { t, type Lang } from "../lib/i18n.ts";
import type { StringKey } from "../i18n/en.ts";
import type { MergeTarget } from "../lib/api.ts";
import { PgDialog } from "./pg-dialog.ts";
import type { ButtonVariant } from "./pg-button.ts";

export class PgMergeDeviceDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    targets: { attribute: false },
    preselect: { attribute: false },
  };

  declare targets: MergeTarget[];
  declare preselect: string | null;

  private static _seq = 0;
  private _pick: MergeTarget | null = null;
  private readonly _group = `merge-device-${(PgMergeDeviceDialog._seq += 1)}`;

  open(): void {
    this._pick =
      this.preselect != null
        ? ((this.targets ?? []).find(
            (target) => target.uuid === this.preselect,
          ) ?? null)
        : null;
    // `_pick` is a plain private field and PgDialog.open() requests no render;
    // without this the pre-checked radio would not show and the submit would
    // stay disabled (S62, Antigravity L338-342@1a2e6c69).
    this.requestUpdate();
    super.open();
    const empty = (this.targets ?? []).length === 0;
    void this.updateComplete.then(() => {
      if (empty) {
        this._focusCancel();
      } else {
        this._focusFirst();
      }
    });
  }

  /** The S26 overrides (UI-SPEC S26 step 7): the outlined noun-bearing cancel and
   *  the mrg.cand.* submit, hidden when there is no device to pick. */
  protected cancelLabelKey(): StringKey {
    return "mrg.cand.cancel";
  }

  protected cancelVariant(): ButtonVariant {
    return "outlined";
  }

  protected submitLabel(): string {
    return t(this.lang, this.pending ? "mrg.cand.pending" : "mrg.cand.cta");
  }

  protected submitVisible(): boolean {
    return (this.targets ?? []).length > 0;
  }

  protected submitDisabled(): boolean {
    return this._pick === null;
  }

  protected submitDetail(): unknown {
    return { target: this._pick };
  }

  private _focusFirst(): void {
    // The pre-checked row (when the hint preselected one) takes focus, else the
    // first row (S62); a picked row below the 8-row fold is scrolled into view
    // without re-ordering the list.
    const input =
      this.renderRoot.querySelector<HTMLInputElement>(
        "input[type='radio']:checked",
      ) ??
      this.renderRoot.querySelector<HTMLInputElement>("input[type='radio']");
    input?.focus();
    input?.scrollIntoView({ block: "nearest" });
  }

  /** The empty state's initial focus: its cancel button (UI-SPEC S26 empty). */
  private _focusCancel(): void {
    const host = this.renderRoot.querySelector(".footer pg-button") as
      | HTMLElement
      | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  private _onPick = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    this._pick =
      (this.targets ?? []).find((target) => target.uuid === input.value) ?? null;
    this.requestUpdate();
  };

  /** The row meta: the validation words (a missing code prints `common.na`) and,
   *  for a device that already carries a merge, ` · chip.merge_pending` (S26). */
  private _meta(lang: Lang, target: MergeTarget): string {
    const na = t(lang, "common.na");
    const status = target.unvalidated
      ? t(lang, "dev.chip.unvalidated")
      : target.via === "plug_session"
        ? t(lang, "dev.chip.validated_session")
        : target.via === "class_holdout"
          ? t(lang, "dev.chip.validated_class")
          : na;
    return target.merge_pending
      ? `${status} \u00B7 ${t(lang, "chip.merge_pending")}`
      : status;
  }

  static styles = [
    ...PgDialog.styles,
    css`
      .group-label {
        display: block;
        margin: 16px 0 8px;
        color: var(--pg-text);
      }

      .list {
        display: flex;
        flex-direction: column;
        max-height: 352px;
        overflow-y: auto;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
      }

      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

      .row + .row {
        border-top: 1px solid var(--pg-divider);
      }

      /* A native radio keeps its semantics and keyboard behaviour; its hit target
         is the full 44 px, while the .mark span draws the small radio the
         UI-SPEC describes, tinted with the accent (as pg-compare-dialog). */
      .pick {
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        inline-size: 44px;
        block-size: 44px;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }

      .mark {
        flex: 0 0 auto;
        box-sizing: border-box;
        inline-size: 18px;
        block-size: 18px;
        border: 1px solid var(--pg-control-border);
        border-radius: 50%;
        background: var(--pg-surface);
      }

      .pick:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .pick:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .meta-wrap {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }

      .name {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .replace,
      .helper {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  protected renderBody() {
    const lang = this.lang ?? "en";
    const targets = this.targets ?? [];
    if (targets.length === 0) {
      return html`<p class="pg-body">${t(lang, "mrg.cand.body")}</p>
        <p class="empty pg-body">${t(lang, "mrg.cand.none")}</p>`;
    }
    return html`
      <p class="pg-body">${t(lang, "mrg.cand.body")}</p>
      <p class="group-label pg-label" id="merge-device-field">
        ${t(lang, "mrg.cand.field")}
      </p>
      <div class="list" role="radiogroup" aria-labelledby="merge-device-field">
        ${targets.map(
          (target) => html`<label class="row">
            <input
              type="radio"
              class="pick"
              name=${this._group}
              aria-label=${target.name ?? t(lang, "candidate.unnamed")}
              .value=${target.uuid}
              ?checked=${this._pick?.uuid === target.uuid}
              ?disabled=${this.pending}
              @change=${this._onPick}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="meta-wrap">
              <span class="name pg-body"
                >${target.name ?? t(lang, "candidate.unnamed")}</span
              >
              <span class="meta pg-label">${this._meta(lang, target)}</span>
            </span>
          </label>`,
        )}
      </div>
      ${this._pick?.merge_pending
        ? html`<p class="replace pg-label">${t(lang, "mrg.dev.replace_note")}</p>`
        : nothing}
      ${this._pick === null
        ? html`<p class="helper pg-label">${t(lang, "mrg.cand.none_selected")}</p>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-merge-device-dialog")) {
  customElements.define("pg-merge-device-dialog", PgMergeDeviceDialog);
}
