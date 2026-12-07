// `pg-proposal-card`: the S15 Update available card (UI-SPEC S15; PROP-01, D-01, D-02, D-25).
//
// Source-agnostic (D-02): a learning, capture (now) or merge (Phase 14) proposal
// renders the same card. It shows the source chip, the intro, the old-vs-new
// validation-day score and change, what the update is based on, the validation
// note and the two writing controls (Accept update, Discard update). It never
// calls the API itself: the panel listens for `pg-proposal-accept` /
// `pg-proposal-discard` (bubbles, composed). Every value is a text binding (D-06)
// and every string comes from the tables (D-07). It is rendered only while the
// device read model carries a pending proposal.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatSigned, formatWhen } from "../lib/format.ts";
import {
  mergeRange,
  proposalBasisKey,
  proposalScores,
  proposalSourceKey,
} from "../lib/devices-view.ts";
import { type DeviceProposal } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";

/** Which action is in flight, or null (UI-SPEC S15 in-flight state). */
export type ProposalPending = "accept" | "discard" | null;

/** A non-finite score reads as absent (never NaN), so the card prints common.na. */
function finiteOrNull(value: number | null): number | null {
  return value === null || !Number.isFinite(value) ? null : value;
}

export class PgProposalCard extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    proposal: { attribute: false },
    pending: { type: String },
    error: { type: String },
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare proposal: DeviceProposal;
  declare pending: ProposalPending;
  declare error: string | null;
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

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0;
      }

      .heading {
        margin: 0;
      }

      .intro {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .group {
        margin: 16px 0 0;
      }

      .scores {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 8px 0 0;
      }

      .scores > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 540px) {
        .scores {
          grid-template-columns: repeat(3, 1fr);
          gap: 16px;
        }

        .scores > div {
          display: block;
          min-width: 0;
        }

        .scores > div dd {
          margin-top: 4px;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .basis {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .ev {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 8px 0 0;
      }

      .ev > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 600px) {
        .ev {
          grid-template-columns: 1fr 1fr;
        }
      }

      /* The S28 merge preview: a two-column dl at CW >= 600, term above value. */
      .preview {
        display: grid;
        grid-template-columns: 1fr;
        gap: 8px 16px;
        margin: 8px 0 0;
        min-width: 0;
      }

      .preview > div {
        min-width: 0;
      }

      .preview > div dd {
        margin-top: 4px;
      }

      @container (min-width: 600px) {
        .preview {
          grid-template-columns: 1fr 1fr;
        }
      }

      .cutoff-note,
      .mrg-checks {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      /* The two conditional merge notices: 8 px apart, 16 px below the name. */
      .merge-notices {
        display: flex;
        flex-direction: column;
        gap: 8px;
        margin-top: 16px;
      }

      .merge-notices pg-notice {
        margin-top: 0;
      }

      .notice {
        margin-top: 16px;
      }

      .hints {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .hints p {
        margin: 0;
      }

      .hints p + p {
        margin-top: 4px;
      }

      .alert {
        margin: 16px 0 0;
        /* UI-SPEC Color closes the danger list to the plug-confirm submit and
           the stale banners, so this typed error keeps its alert meaning via
           role="alert" and renders in normal text (UI-3). */
        color: var(--pg-text);
      }

      .actions {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(144px, 1fr));
        gap: 8px;
        margin-top: 16px;
      }

      .actions pg-button {
        min-width: 0;
      }

      /* Accept update spans the full row below 600 container width (S15, the
         Phase 10 Confirm rule). */
      @container (max-width: 599px) {
        .actions {
          grid-template-columns: 1fr;
        }
      }
    `,
  ];

  /** Both buttons lock while an action is in flight or the panel is offline. */
  private _disabled(): boolean {
    // `!= null` (not `!== null`): Lit leaves an unset property `undefined`, and
    // `undefined !== null` is true, so a consumer that never sets `.pending`
    // would keep both actions disabled forever (review round 4, #3).
    return this.pending != null || this.offline === true;
  }

  private _emit(name: string): void {
    this.dispatchEvent(new CustomEvent(name, { bubbles: true, composed: true }));
  }

  private _score(lang: Lang, value: number | null): string {
    return formatDecimal(lang, value, 4) ?? t(lang, "common.na");
  }

  private _change(lang: Lang, value: number | null): string {
    return (
      formatSigned(lang, value, (magnitude) => formatDecimal(lang, magnitude, 4)) ??
      t(lang, "common.na")
    );
  }

  private _cell(term: string, value: string) {
    return html`<div>
      <dt class="pg-term">${term}</dt>
      <dd class="pg-heading">${value}</dd>
    </div>`;
  }

  private _head(lang: Lang) {
    const key = proposalSourceKey(this.proposal.source);
    const chip = t(lang, key, { code: this.proposal.source ?? t(lang, "common.na") });
    return html`<div class="head">
      <h3 class="heading pg-heading">${t(lang, "prop.heading")}</h3>
      <pg-chip .label=${chip}></pg-chip>
    </div>`;
  }

  private _scoreGroup(lang: Lang) {
    const raw = proposalScores(this.proposal);
    const active = finiteOrNull(raw.active);
    const proposed = finiteOrNull(raw.proposed);
    const change = finiteOrNull(raw.change);
    const na = t(lang, "common.na");
    const basisKey = proposalBasisKey(this.proposal.basis);
    const basis = t(lang, basisKey, {
      code: this.proposal.basis ?? na,
      // The merge-holdout note names the held-out day count (D-11).
      days: this.proposal.holdout_days ?? na,
    });
    return html`<div class="group">
      <h4 class="heading pg-heading">${t(lang, "prop.score")}</h4>
      <dl class="scores">
        ${this._cell(t(lang, "prop.active"), this._score(lang, active))}
        ${this._cell(t(lang, "prop.proposed"), this._score(lang, proposed))}
        ${this._cell(t(lang, "prop.change"), this._change(lang, change))}
      </dl>
      <p class="basis pg-label">${basis}</p>
    </div>`;
  }

  private _evRow(lang: Lang, label: string, value: string | null) {
    return html`<div>
      <dt class="pg-term">${label}</dt>
      <dd class="pg-body">${value ?? t(lang, "common.na")}</dd>
    </div>`;
  }

  /** The S28 merge preview group: rows 1-4, the cutoff note and the checks line.
   *  A row whose datum is absent is omitted; when none of the four is present the
   *  whole group is omitted (the score group and Based on still render). */
  private _mergePreview(lang: Lang) {
    const proposal = this.proposal;
    const na = t(lang, "common.na");
    const rows = [];
    if (typeof proposal.n_added_runs === "number") {
      const runs = tn(lang, "prop.mrg.runs", proposal.n_added_runs);
      const range = mergeRange(
        lang,
        proposal.added_first_ms,
        proposal.added_last_ms,
        this.tz,
      );
      rows.push(
        this._evRow(
          lang,
          t(lang, "prop.ev.added"),
          range === null ? runs : `${runs} \u00B7 ${range}`,
        ),
      );
    }
    if (typeof proposal.n_already_counted === "number") {
      rows.push(
        this._evRow(
          lang,
          t(lang, "prop.mrg.dup"),
          tn(lang, "prop.mrg.runs", proposal.n_already_counted),
        ),
      );
    }
    if (typeof proposal.kept_x === "number" || typeof proposal.kept_y === "number") {
      const value =
        typeof proposal.kept_x === "number" && typeof proposal.kept_y === "number"
          ? t(lang, "prop.mrg.kept_value", {
              x: proposal.kept_x,
              y: proposal.kept_y,
            })
          : na;
      rows.push(this._evRow(lang, t(lang, "prop.mrg.kept"), value));
    }
    const hasCutoff = typeof proposal.fit_cutoff_ms === "number";
    if (hasCutoff) {
      rows.push(
        this._evRow(
          lang,
          t(lang, "prop.mrg.cutoff"),
          formatWhen(proposal.fit_cutoff_ms, this.tz, lang),
        ),
      );
    }
    if (rows.length === 0) {
      return nothing;
    }
    return html`<div class="group">
      <h4 class="heading pg-heading">${t(lang, "prop.mrg.heading")}</h4>
      <dl class="preview">
        ${rows}
      </dl>
      ${hasCutoff
        ? html`<p class="cutoff-note pg-label">
            ${t(lang, "prop.mrg.cutoff_note", {
              days: proposal.holdout_days ?? na,
            })}
          </p>`
        : nothing}
      <p class="mrg-checks pg-label">${t(lang, "prop.mrg.checks")}</p>
    </div>`;
  }

  /** The two conditional S28 notices, rendered only when their flag is true. */
  private _mergeNotices(lang: Lang) {
    const proposal = this.proposal;
    const notices = [];
    if (proposal.plug_link_at_risk === true) {
      notices.push(
        html`<pg-notice .label=${t(lang, "prop.mrg.plug_notice")}></pg-notice>`,
      );
    }
    if (proposal.multimodal === true) {
      notices.push(
        html`<pg-notice .label=${t(lang, "prop.mrg.multimodal_notice")}></pg-notice>`,
      );
    }
    return notices.length
      ? html`<div class="merge-notices">${notices}</div>`
      : nothing;
  }

  private _evidenceGroup(lang: Lang) {
    const proposal = this.proposal;
    const merge = proposal.source === "merge";
    const rows = [
      this._evRow(
        lang,
        t(lang, "prop.ev.proposed_at"),
        formatWhen(proposal.proposed_at_ms, this.tz, lang),
      ),
    ];
    // A merge drops the cutoff row: the preview group carries "Fitted on data
    // before" instead (S28, review of the 13->14 rendering).
    if (!merge) {
      rows.push(
        this._evRow(
          lang,
          t(lang, "dev.val.cutoff"),
          formatWhen(proposal.trained_at_ms, this.tz, lang),
        ),
      );
    }
    if (proposal.source === "capture") {
      rows.push(
        this._evRow(
          lang,
          t(lang, "prop.ev.captures"),
          typeof proposal.capture_ids_n === "number"
            ? String(proposal.capture_ids_n)
            : null,
        ),
      );
    }
    if (
      merge &&
      Array.isArray(proposal.merged_names) &&
      proposal.merged_names.length > 0
    ) {
      rows.push(
        this._evRow(lang, t(lang, "prop.ev.merged"), proposal.merged_names.join(", ")),
      );
    }
    return html`<div class="group">
      <h4 class="heading pg-heading">${t(lang, "prop.ev.heading")}</h4>
      <dl class="ev">
        ${rows}
      </dl>
    </div>`;
  }

  private _actions(lang: Lang) {
    const disabled = this._disabled();
    const acceptLabel =
      this.pending === "accept"
        ? t(lang, "prop.accept_pending")
        : t(lang, "prop.accept");
    const discardLabel =
      this.pending === "discard"
        ? t(lang, "prop.discard_pending")
        : t(lang, "prop.discard");
    return html`<div class="actions">
      <pg-button
        variant="filled"
        .label=${acceptLabel}
        .disabled=${disabled}
        @click=${() => this._emit("pg-proposal-accept")}
      ></pg-button>
      <pg-button
        variant="outlined"
        .label=${discardLabel}
        .disabled=${disabled}
        @click=${() => this._emit("pg-proposal-discard")}
      ></pg-button>
    </div>`;
  }

  protected render() {
    if (!this.proposal) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const merge = this.proposal.source === "merge";
    return html`
      <section class="card">
        ${this._head(lang)}
        <p class="intro pg-body">
          ${merge ? t(lang, "prop.intro_merge") : t(lang, "prop.intro")}
        </p>
        ${this._scoreGroup(lang)}
        ${merge ? this._mergePreview(lang) : nothing}
        ${merge ? this._mergeNotices(lang) : nothing}
        ${this._evidenceGroup(lang)}
        <pg-notice
          class="notice"
          .label=${t(lang, "prop.validation_note")}
        ></pg-notice>
        <div class="hints pg-label">
          ${merge
            ? html`<p>${t(lang, "prop.mrg.undo_hint")}</p>
                <p>${t(lang, "prop.mrg.discard_hint")}</p>`
            : html`<p>${t(lang, "prop.reversible")}</p>
                <p>${t(lang, "prop.discard_hint")}</p>`}
        </div>
        ${this.error
          ? html`<p class="alert pg-body" role="alert">
              ${t(lang, "error.generic", { code: this.error })}
            </p>`
          : nothing}
        ${this._actions(lang)}
      </section>
    `;
  }
}

if (!customElements.get("pg-proposal-card")) {
  customElements.define("pg-proposal-card", PgProposalCard);
}
