// `pg-compare-dialog`: the Compare picker dialog (UI-SPEC S4, D-12).
//
// A `pg-dialog` (native modal) with two radio groups - candidates then devices -
// of the items that can be compared with the one being viewed. Each row is at
// least 44 px: a radio, the name (Body, wraps, bidi-isolated) and a Label meta
// `compare.kind_* · kind.switched|program`. The list scrolls after 8 rows. The
// opener (the item under view) is excluded, so an item is never compared with
// itself (D-12). An optional `preselect` (S62) pre-checks the matching row on
// open, matched by kind and id and ignored when absent from the list; it is
// null for the shipped openers, which then check nothing. The submit is the
// filled `compare.cta`, disabled until a row is
// chosen and hidden entirely when there is nothing else to compare with. Nothing
// is loaded here: the rows come from data already in the panel. A device-load
// failure is the panel's `error.generic` in the inherited alert slot above the
// footer; the candidates stay selectable. Names are text bindings only (D-06).
import { css, html, nothing } from "lit";

import { t, type Lang } from "../lib/i18n.ts";
import {
  comparePickRows,
  compareSubmitEnabled,
  type ComparePickRow,
} from "../lib/ui-state.ts";
import type { StringKey } from "../i18n/en.ts";
import type { Target } from "../lib/api.ts";
import { PgDialog } from "./pg-dialog.ts";

export class PgCompareDialog extends PgDialog {
  static properties = {
    ...PgDialog.properties,
    candidates: { attribute: false },
    devices: { attribute: false },
    opener: { attribute: false },
    preselect: { attribute: false },
  };

  declare candidates: ComparePickRow[];
  declare devices: ComparePickRow[];
  declare opener: Target | null;
  declare preselect: Target | null;

  private static _seq = 0;
  private _choice: Target | null = null;
  private readonly _group = `compare-pick-${(PgCompareDialog._seq += 1)}`;

  open(): void {
    const preselect = this.preselect ?? null;
    this._choice =
      preselect !== null &&
      this._rows().some(
        (row) => row.kind === preselect.kind && row.id === preselect.id,
      )
        ? preselect
        : null;
    // `_choice` is a plain private field and PgDialog.open() requests no render;
    // the panel awaits its own updateComplete before calling open(), so without
    // this the radio would stay unchecked, the submit disabled and focus would
    // land on the wrong row (S62, Antigravity L338-342@1a2e6c69).
    this.requestUpdate();
    super.open();
    void this.updateComplete.then(() => this._focusFirst());
  }

  protected submitDetail(): unknown {
    return { choice: this._choice };
  }

  protected submitLabel(): string {
    return t(this.lang, "compare.cta");
  }

  protected cancelLabelKey(): StringKey {
    return "compare.cancel";
  }

  protected submitDisabled(): boolean {
    return !compareSubmitEnabled(this._choice);
  }

  /** With nothing else to compare with, only the cancel button is shown (S4 empty). */
  protected submitVisible(): boolean {
    return this._rows().length > 0;
  }

  private _rows(): ComparePickRow[] {
    return comparePickRows(
      this.candidates ?? [],
      this.devices ?? [],
      this.opener ?? { kind: "candidate", id: "" },
    );
  }

  private _focusFirst(): void {
    // The pre-checked row (when the hint preselected one) takes focus, else the
    // first row (S62); the submit is never the initial focus. A picked row below
    // the 8-row fold is scrolled into view without re-ordering the list.
    const input =
      this.renderRoot.querySelector<HTMLInputElement>(
        "input[type='radio']:checked",
      ) ??
      this.renderRoot.querySelector<HTMLInputElement>("input[type='radio']");
    input?.focus();
    input?.scrollIntoView({ block: "nearest" });
  }

  private _onPick = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    const [kind, id] = input.value.split("|");
    this._choice = { kind: kind as Target["kind"], id };
    this.requestUpdate();
  };

  private _isChosen(row: ComparePickRow): boolean {
    return this._choice?.kind === row.kind && this._choice.id === row.id;
  }

  private _meta(lang: Lang, row: ComparePickRow): string {
    const kindText = t(
      lang,
      row.kind === "device" ? "compare.kind_device" : "compare.kind_candidate",
    );
    const typeText = t(lang, row.type === "program" ? "kind.program" : "kind.switched");
    return `${kindText} · ${typeText}`;
  }

  private _group_block(
    lang: Lang,
    labelKey: StringKey,
    rows: ComparePickRow[],
  ) {
    if (rows.length === 0) {
      return nothing;
    }
    return html`
      <p class="group-label pg-label">${t(lang, labelKey)}</p>
      ${rows.map(
        (row) => html`<label class="row">
          <input
            type="radio"
            class="pick"
            name=${this._group}
            aria-label=${row.name ?? t(lang, "candidate.unnamed")}
            .value=${`${row.kind}|${row.id}`}
            ?checked=${this._isChosen(row)}
            ?disabled=${this.pending}
            @change=${this._onPick}
          />
          <span class="mark" aria-hidden="true"></span>
          <span class="meta-wrap">
            <span class="name pg-body"
              >${row.name ?? t(lang, "candidate.unnamed")}</span
            >
            <span class="meta pg-label">${this._meta(lang, row)}</span>
          </span>
        </label>`,
      )}
    `;
  }

  static styles = [
    ...PgDialog.styles,
    css`
      .group-label {
        display: block;
        margin: 16px 0 4px;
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
         is the full 44 px (the audit's minimum), while the .mark span draws the
         small radio the UI-SPEC describes, tinted with the accent (the native
         accent-color equivalent). */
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

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `,
  ];

  protected renderBody() {
    const lang = this.lang ?? "en";
    const rows = this._rows();
    if (rows.length === 0) {
      return html`<p class="pg-body">${t(lang, "compare.body")}</p>
        <p class="empty pg-body">${t(lang, "compare.empty")}</p>`;
    }
    return html`
      <p class="pg-body">${t(lang, "compare.body")}</p>
      <div class="list" role="radiogroup" aria-label=${t(lang, "compare.body")}>
        ${this._group_block(
          lang,
          "group.candidates",
          rows.filter((row) => row.kind === "candidate"),
        )}
        ${this._group_block(
          lang,
          "group.devices",
          rows.filter((row) => row.kind === "device"),
        )}
      </div>
    `;
  }
}

if (!customElements.get("pg-compare-dialog")) {
  customElements.define("pg-compare-dialog", PgCompareDialog);
}
