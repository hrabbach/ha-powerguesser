// `pg-merge-applied-card`: the S29 "Last merge" card (D-15, D-16; MRG-07).
//
// A standard card in the device detail's proposal slot, rendered while the read
// model carries `merge_undo` (the active version is a merge, or a newer version
// sits on top of one). Content: the heading, the body with the accepted date
// (`mrg.undo.body` with the merged-name list, or `mrg.undo.body_nonames` when
// there are no names), the hint, and the one outlined "Undo merge…" button. In
// the `blocked_newer` state (or with a missing `expect_v`, or offline) the button
// is `aria-disabled` and focusable and carries the exact D-15 refusal as its
// visible description, so `aria-describedby` resolves inside pg-button's own
// shadow root (UI-SPEC item 52). The card emits `pg-merge-undo-open` only when
// the merge is undoable; the panel re-checks the state, the guard token and the
// connection (review L532@3fab1ca). Names and text are bindings (T-14-21).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatWhen } from "../lib/format.ts";
import type { MergeUndo } from "../lib/api.ts";
import "./pg-button.ts";

export class PgMergeAppliedCard extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    // The undoable or blocked merge, or null (D-15, S29).
    undo: { attribute: false },
    // Offline: Undo merge… stays focusable but reads aria-disabled (S29).
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare undo: MergeUndo | null;
  declare offline: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .heading {
        margin: 0;
      }

      .body {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .names {
        list-style: none;
        margin: 8px 0 0;
        padding: 0;
      }

      .names li {
        padding: 4px 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .hint {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        margin-top: 16px;
      }

      /* Undo merge… is auto width and left-aligned; it is full width below 600
         container width (S29 long text), like Accept on the proposal card. */
      .actions pg-button {
        display: block;
        width: fit-content;
        max-width: 100%;
      }

      @container (max-width: 599px) {
        .actions pg-button {
          width: 100%;
        }
      }
    `,
  ];

  /** The merge can be undone: state available, a numeric guard token and a live
   *  connection. The card only emits its open event in this state. */
  private _undoable(): boolean {
    return (
      this.undo !== null &&
      this.undo.state === "available" &&
      typeof this.undo.expect_v === "number" &&
      !this.offline
    );
  }

  private _onOpen = (): void => {
    if (!this._undoable()) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-merge-undo-open", { bubbles: true, composed: true }),
    );
  };

  protected render() {
    const undo = this.undo;
    if (undo === null) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const na = t(lang, "common.na");
    const names = undo.merged_names ?? [];
    const when = formatWhen(undo.accepted_at_ms, this.tz, lang) ?? na;
    const bodyKey = names.length > 0 ? "mrg.undo.body" : "mrg.undo.body_nonames";
    const blocked = undo.state === "blocked_newer";
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "mrg.undo.heading")}</h3>
      <p class="body pg-body">${t(lang, bodyKey, { when })}</p>
      ${names.length > 0
        ? html`<ul class="names" aria-label=${t(lang, "mrg.undo.list_label")}>
            ${names.map(
              (name) => html`<li class="pg-body"
                >${name || t(lang, "candidate.unnamed")}</li
              >`,
            )}
          </ul>`
        : nothing}
      <p class="hint pg-label">${t(lang, "mrg.undo.hint")}</p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${t(lang, "mrg.undo.open")}
          .disabled=${!this._undoable()}
          .description=${blocked ? t(lang, "mrg.undo.blocked") : ""}
          @click=${this._onOpen}
        ></pg-button>
      </div>
    </section>`;
  }
}

if (!customElements.get("pg-merge-applied-card")) {
  customElements.define("pg-merge-applied-card", PgMergeAppliedCard);
}
