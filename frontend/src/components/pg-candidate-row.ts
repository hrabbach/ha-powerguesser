// `pg-candidate-row`: one candidate row, a full-width button (UI-SPEC Candidate list).
//
// The name (Heading, two-line clamp, `candidate.unnamed` when null), the meta
// line (Label, `--pg-text-2`) and the applicable chips, in order. The selected
// row carries `aria-current="true"`, a 4 px inline-start accent bar and the
// `--pg-selected` fill. Clicking dispatches `pg-select` (bubbles, composed) with
// the signature id. Names are bound as text only (D-06) and every string comes
// from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { formatPercent } from "../lib/format.ts";
import { hintChipLabel, hintView } from "../lib/resembles-view.ts";
import { type CandidateRow } from "../lib/api.ts";
import "./pg-chip.ts";

export class PgCandidateRow extends LitElement {
  static properties = {
    lang: { type: String },
    row: { attribute: false },
    selected: { type: Boolean },
  };

  declare lang: Lang;
  declare row: CandidateRow;
  declare selected: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .row {
        position: relative;
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        gap: 4px;
        width: 100%;
        min-height: 64px;
        padding: 8px 16px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: inherit;
        font-family: inherit;
        text-align: start;
        cursor: pointer;
      }

      .row:hover {
        background: var(--pg-hover);
      }

      .row.selected {
        background: var(--pg-selected);
      }

      .row.selected::before {
        content: "";
        position: absolute;
        inset-block: 0;
        inset-inline-start: 0;
        width: 4px;
        background: var(--pg-accent);
        border-start-start-radius: 8px;
        border-end-start-radius: 8px;
      }

      .row:focus-visible {
        outline-offset: -4px;
      }

      .name {
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 4px;
      }
    `,
  ];

  private _meta(lang: Lang): string {
    const na = t(lang, "common.na");
    const runs = this.row.runs === null ? na : tn(lang, "row.runs", this.row.runs);
    let first: string;
    if (this.row.status === "capture_preview") {
      first =
        this.row.examples === null
          ? na
          : tn(lang, "row.examples", this.row.examples);
    } else {
      first =
        this.row.share_train === null
          ? na
          : t(lang, "row.share", {
              pct: formatPercent(lang, this.row.share_train) ?? na,
            });
    }
    return `${first} · ${runs}`;
  }

  private _chips(lang: Lang) {
    const row = this.row;
    const out = [];
    if (row.status === "preview" || row.status === "capture_preview") {
      out.push(html`<pg-chip preview .label=${t(lang, "chip.preview")}></pg-chip>`);
    }
    if (row.status === "capture_preview") {
      out.push(html`<pg-chip .label=${t(lang, "chip.capture")}></pg-chip>`);
    }
    // The resemblance hint chip (S60, D-07): plain and informational, with no
    // dashed preview border and no emphasis accent. The hint is derived once so
    // the row and (plan 21-04) the detail cannot disagree (S63).
    const hint = hintView(row);
    if (hint.kind !== "none") {
      out.push(html`<pg-chip .label=${hintChipLabel(hint, lang)}></pg-chip>`);
    }
    // The Overlaps chip sits after the hint chip; it is skipped when the
    // combined hint chip already names the same device (D-05, D-07).
    if (hint.showOverlapsChip && row.overlaps !== null) {
      const label = row.overlaps.device
        ? t(lang, "chip.overlaps", { device: row.overlaps.device })
        : t(lang, "chip.overlaps_unknown");
      out.push(html`<pg-chip .label=${label}></pg-chip>`);
    }
    if (row.similar_dismissed) {
      out.push(html`<pg-chip .label=${t(lang, "chip.similar_dismissed")}></pg-chip>`);
    }
    if (row.aliases_count > 0) {
      out.push(
        html`<pg-chip .label=${t(lang, "chip.merged", { n: row.aliases_count })}></pg-chip>`,
      );
    }
    if (row.plug_session_active) {
      out.push(html`<pg-chip .label=${t(lang, "chip.plug_session")}></pg-chip>`);
    }
    // The S30 outcome chip, after every existing chip (D-02).
    if (row.merge_outcome != null) {
      out.push(html`<pg-chip .label=${t(lang, "chip.merge_returned")}></pg-chip>`);
    }
    return out;
  }

  private _onClick(): void {
    this.dispatchEvent(
      new CustomEvent("pg-select", {
        detail: this.row.signature_id,
        bubbles: true,
        composed: true,
      }),
    );
  }

  protected render() {
    if (!this.row) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const chips = this._chips(lang);
    return html`
      <button
        class="row ${this.selected ? "selected" : ""}"
        type="button"
        aria-current=${this.selected ? "true" : nothing}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name ?? t(lang, "candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(lang)}</span>
        ${chips.length ? html`<span class="chips">${chips}</span>` : nothing}
      </button>
    `;
  }
}

if (!customElements.get("pg-candidate-row")) {
  customElements.define("pg-candidate-row", PgCandidateRow);
}
