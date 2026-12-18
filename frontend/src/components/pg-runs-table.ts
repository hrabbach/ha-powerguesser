// `pg-runs-table`: the Evidence card's Recent runs table (UI-SPEC Evidence 2, S17).
//
// A semantic ARIA table (`role` table/row/columnheader/cell) with the columns
// When, Duration, Step, Energy, Source and a per-row Dismiss action; numbers use
// tabular figures. Up to five rows are shown, `Show all {n}` reveals the rest the
// server sent (at most 25) and `runs.more` closes the block when the true total
// exceeds the loaded rows. Every time is stamped in `hass.config.time_zone`,
// never the browser's zone. The Source cell distinguishes Detected (plain text)
// from Captured and Captured-not-matched (chips). Each row carries a
// `pg-button variant="text" focus="inset"` (label `occ.dismiss`, aria-label
// `occ.dismiss_aria`, the pending label while its start is pending) that
// dispatches `pg-occurrence-dismiss` with `{start_ms, plug_labelled, when_ms,
// origin: "row"}`; the panel owns the request, the confirm dialog and the toast.
// Below 560 px container width each row reflows to two lines with the button in
// line 1 column 4 and nothing scrolls horizontally. Names are text bindings only
// (D-06) and every string comes from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { expansionReset } from "../lib/ui-state.ts";
import {
  formatDuration,
  formatEnergyWh,
  formatStep,
  formatWhen,
} from "../lib/format.ts";
import type { BelowMin, DismissedRun } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-dismissed-list.ts";
import "./pg-notice.ts";

/** One recent run as the server sends it (a detected run, or a captured one).
 *
 *  ``plug_labelled`` marks a run that overlaps a plug-labelled capture (D-22):
 *  the panel opens the S20 confirm dialog for it before any dismissal. */
export interface Occurrence {
  start_ms?: number | null;
  dur_s?: number | null;
  step_w?: number | null;
  energy_wh?: number | null;
  captured?: boolean;
  detected?: boolean;
  plug_labelled?: boolean;
}

/** Rows shown before `Show all` is offered (five, as the capture list has always shown). */
export const SHOWN_ROWS = 5;

export class PgRunsTable extends LitElement {
  static properties = {
    lang: { type: String },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    occurrences: { attribute: false },
    nTotal: { type: Number },
    // `"kind:id"` of the open detail: a reused element showing another target
    // collapses its `Show all`, while a re-read of the same target keeps it.
    targetKey: { type: String },
    // The list length the dismissed read model reports (DISM-04); with an empty
    // stored list and a non-empty dismissed list the table shows `runs.all_dismissed`.
    dismissedCount: { type: Number },
    // The dismissed rows the S21 list renders (DISM-04), newest dismissal first.
    dismissed: { attribute: false },
    // The tombstone id whose restore is in flight (the S21 row's pending label).
    pendingRestoreId: { type: String },
    // The D-15 below-minimum flag of the read model (DISM-06): a neutral notice
    // at the end of Recent runs, never a control gate.
    belowMin: { attribute: false },
    // The start_ms whose dismissal is in flight: its button shows the pending
    // label and is aria-disabled (UI-SPEC S17 loading).
    pendingStart: { type: Number },
    // Offline: every Dismiss button is aria-disabled (and stays focusable).
    offline: { type: Boolean },
    _expanded: { state: true },
  };

  declare lang: Lang;
  declare tz: string;
  declare occurrences: Occurrence[];
  declare nTotal: number;
  declare targetKey: string;
  declare dismissedCount: number;
  declare dismissed: DismissedRun[];
  declare pendingRestoreId: string | null;
  declare belowMin: BelowMin | null;
  declare pendingStart: number | null;
  declare offline: boolean;

  private _expanded = false;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .heading {
        margin: 0 0 8px;
      }

      .none {
        margin: 0;
        color: var(--pg-text-2);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }

      .table {
        font-variant-numeric: tabular-nums;
      }

      .rhead,
      .rrow {
        display: grid;
        grid-template-columns: 1.8fr 1fr 1fr 1fr 1.6fr max-content;
        gap: 8px;
        padding-block: 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .rhead {
        padding-block: 8px;
        color: var(--pg-text-2);
      }

      .rrow {
        min-height: 44px;
      }

      .cell {
        min-width: 0;
      }

      .source-text {
        color: var(--pg-text);
      }

      /* The German "Lauf verwerfen" wraps to two lines before it truncates
         (UI-SPEC S17); the button label keeps its own box. */
      .action {
        justify-self: end;
      }

      /* S17: the Action column has no visible header. The cell must stay in the
         grid flow so the header reserves the same sixth column as the body rows:
         a position:absolute (visually-hidden) cell collapses the column and
         shifts every label (review round 2, #2). The spacer reproduces the
         dismiss button's box (same label, font and inline padding) but stays
         invisible, so the header column tracks the button's width; the
         visually-hidden runs.col.action text still names the column for AT. */
      .action-head {
        justify-self: end;
      }

      .action-spacer {
        visibility: hidden;
        display: inline-block;
        padding-inline: 16px;
        border: 1px solid transparent;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
      }

      .more {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        margin-top: 8px;
      }

      .below-min {
        margin-top: 8px;
      }

      @container (max-width: 559px) {
        .rhead {
          position: absolute;
          width: 1px;
          height: 1px;
          margin: -1px;
          padding: 0;
          border: 0;
          clip: rect(0 0 0 0);
          clip-path: inset(50%);
          overflow: hidden;
          white-space: nowrap;
        }

        .rrow {
          grid-template-columns: max-content max-content max-content 1fr;
          gap: 4px 8px;
          min-height: 44px;
          padding-block: 4px;
        }

        .rrow .when {
          grid-column: 1 / 4;
          font-weight: 500;
          color: var(--pg-text);
        }

        .rrow .action {
          grid-column: 4;
          grid-row: 1;
          justify-self: end;
        }

        .rrow .dur::after,
        .rrow .step::after {
          content: " ·";
          color: var(--pg-text-2);
        }

        .rrow .source {
          justify-self: end;
        }
      }
    `,
  ];

  private _source(lang: Lang, occ: Occurrence) {
    if (occ.captured && occ.detected === false) {
      return html`<pg-chip
        .label=${t(lang, "runs.source.captured_unmatched")}
      ></pg-chip>`;
    }
    if (occ.captured) {
      return html`<pg-chip .label=${t(lang, "runs.source.captured")}></pg-chip>`;
    }
    return html`<span class="source-text"
      >${t(lang, "runs.source.detected")}</span
    >`;
  }

  private _onToggle(): void {
    this._expanded = !this._expanded;
  }

  private _dismiss(occ: Occurrence): void {
    if (this.offline || occ.start_ms === null || occ.start_ms === undefined) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-occurrence-dismiss", {
        detail: {
          start_ms: occ.start_ms,
          plug_labelled: occ.plug_labelled === true,
          when_ms: occ.start_ms,
          origin: "row",
        },
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** Focus the Dismiss button of the row with `startMs` (UI-SPEC S17 focus). */
  focusRun(startMs: number): void {
    const host = this.renderRoot.querySelector(
      `pg-button[data-start="${startMs}"]`,
    ) as HTMLElement | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  /** Focus the runs heading (`tabindex="-1"`, UI-SPEC S17 focus). */
  focusHeading(): void {
    const heading = this.renderRoot.querySelector("h4.heading") as HTMLElement | null;
    heading?.focus();
  }

  /** Forward focus to the dismissed list's Restore button (S21 focus). */
  focusRestore(id: string): void {
    const list = this.renderRoot.querySelector("pg-dismissed-list") as {
      focusRestore(id: string): void;
    } | null;
    list?.focusRestore(id);
  }

  /** Forward focus to the dismissed list's disclosure button (S21 focus). */
  focusDisclosure(): void {
    const list = this.renderRoot.querySelector("pg-dismissed-list") as {
      focusDisclosure(): void;
    } | null;
    list?.focusDisclosure();
  }

  protected willUpdate(changed: Map<PropertyKey, unknown>): void {
    // A reused element showing another target collapses back to the first five
    // rows (review !24); a re-read of the same target keeps the expansion so
    // focus can move to the next row's button after a dismissal (UI-SPEC S17,
    // S21 "state survives a refresh and an action").
    if (changed.has("targetKey")) {
      const prev = changed.get("targetKey") as string | undefined;
      if (expansionReset(prev, this.targetKey)) {
        this._expanded = false;
      }
    }
  }

  protected render() {
    const lang = this.lang ?? "en";
    const all = this.occurrences ?? [];
    const rows = this._expanded ? all : all.slice(0, SHOWN_ROWS);
    const total = this.nTotal ?? all.length;
    const na = t(lang, "common.na");
    const dismissed = this.dismissedCount ?? 0;
    // The empty-state key is computed first so the template holds one conditional,
    // never a nested ternary (project checklist; review round 2, #10).
    const emptyKey = dismissed > 0 ? "runs.all_dismissed" : "runs.none";

    return html`
      <h4 class="heading pg-heading" tabindex="-1">
        ${t(lang, "runs.heading")}
      </h4>
      ${all.length === 0
        ? html`<p class="none pg-body">${t(lang, emptyKey)}</p>`
        : html`
            <div class="table" role="table">
              <div class="rhead pg-term" role="row">
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.when")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.duration")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.step")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.energy")}</span
                >
                <span class="cell" role="columnheader"
                  >${t(lang, "runs.col.source")}</span
                >
                <span class="cell action-head" role="columnheader">
                  <span class="visually-hidden">${t(lang, "runs.col.action")}</span>
                  <span class="action-spacer" aria-hidden="true"
                    >${t(lang, "occ.dismiss")}</span
                  >
                </span>
              </div>
              ${rows.map((occ) => {
                const start = occ.start_ms ?? null;
                const pending = start !== null && start === this.pendingStart;
                const when = formatWhen(start, this.tz, lang) ?? na;
                return html`
                  <div class="rrow pg-body" role="row">
                    <span class="cell when" role="cell">${when}</span>
                    <span class="cell dur" role="cell"
                      >${formatDuration(occ.dur_s) ?? na}</span
                    >
                    <span class="cell step" role="cell"
                      >${formatStep(occ.step_w) ?? na}</span
                    >
                    <span class="cell energy" role="cell"
                      >${formatEnergyWh(lang, occ.energy_wh) ?? na}</span
                    >
                    <span class="cell source" role="cell"
                      >${this._source(lang, occ)}</span
                    >
                    <span class="cell action" role="cell">
                      <pg-button
                        variant="text"
                        focus="inset"
                        data-start=${start ?? nothing}
                        .label=${pending
                          ? t(lang, "occ.dismiss_pending")
                          : t(lang, "occ.dismiss")}
                        .ariaLabel=${t(lang, "occ.dismiss_aria", { when })}
                        .disabled=${this.offline || pending || start === null}
                        @click=${() => this._dismiss(occ)}
                      ></pg-button>
                    </span>
                  </div>
                `;
              })}
            </div>
            ${all.length > SHOWN_ROWS
              ? html`<pg-button
                  class="toggle"
                  variant="text"
                  .label=${this._expanded
                    ? t(lang, "runs.show_less")
                    : t(lang, "runs.show_all", { n: all.length })}
                  @click=${this._onToggle}
                ></pg-button>`
              : nothing}
            ${total > all.length
              ? html`<p class="more pg-label">
                  ${t(lang, "runs.more", { n: total - all.length })}
                </p>`
              : nothing}
          `}
      <pg-dismissed-list
        .lang=${lang}
        .tz=${this.tz}
        .dismissed=${this.dismissed ?? []}
        .targetKey=${this.targetKey}
        .pendingId=${this.pendingRestoreId}
        .offline=${this.offline}
      ></pg-dismissed-list>
      ${this.belowMin
        ? html`<pg-notice
            class="below-min"
            .label=${tn(lang, "occ.below_min", this.belowMin.n, {
              min: this.belowMin.min,
            })}
          ></pg-notice>`
        : nothing}
    `;
  }
}

if (!customElements.get("pg-runs-table")) {
  customElements.define("pg-runs-table", PgRunsTable);
}
