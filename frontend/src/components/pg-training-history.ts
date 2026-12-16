// `pg-training-history`: the S58 run-history table (D-19..D-23; TRAIN-06).
//
// A semantic ARIA table (`role` table/row/columnheader/cell) with the seven
// columns Started, Duration, Trigger, Outcome, Candidates, Tokens, Cost and
// `font-variant-numeric: tabular-nums`. Every time is stamped in the Home
// Assistant zone through `whenCell` (never the browser's). No horizontal scroll,
// no expand state, no sort control and no page-size control: the server sends at
// most the last 20 runs, newest first. Below 560 px container width each row
// reflows to two lines (Started and Outcome, then the labelled values as an
// inline wrapping group) and nothing truncates. Every value is a text binding
// (D-06, T-20-20); every string comes from the tables.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatCount } from "../lib/format.ts";
import {
  costCell,
  durationText,
  outcomeText,
  tokenCell,
  triggerText,
  whenCell,
} from "../lib/training-view.ts";
import type { LearningRunRecord } from "../lib/api.ts";

export class PgTrainingHistory extends LitElement {
  static properties = {
    lang: { type: String },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    runs: { attribute: false },
  };

  declare lang: Lang;
  declare tz: string;
  declare runs: LearningRunRecord[];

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

      .table {
        font-variant-numeric: tabular-nums;
      }

      .hrow,
      .rrow {
        display: grid;
        grid-template-columns: 1.7fr 1fr 1fr 1.3fr 1fr 1.1fr 0.9fr;
        gap: 8px;
        align-items: center;
        overflow-wrap: anywhere;
      }

      .hrow {
        padding-block: 8px;
        color: var(--pg-text-2);
      }

      .rrow {
        min-height: 44px;
        border-bottom: 1px solid var(--pg-divider);
      }

      .cell {
        min-width: 0;
      }

      /* The last three columns and their headers are end-aligned (S58). */
      .c-candidates,
      .c-tokens,
      .c-cost {
        text-align: end;
      }

      .c-started {
        grid-column: 1;
      }

      .c-duration {
        grid-column: 2;
      }

      .c-trigger {
        grid-column: 3;
      }

      .c-outcome {
        grid-column: 4;
      }

      .c-candidates {
        grid-column: 5;
      }

      .c-tokens {
        grid-column: 6;
      }

      .c-cost {
        grid-column: 7;
      }

      /* A zero-height wrap marker, present only in the narrow reflow (where the
         row becomes a wrapping flex line): the labelled values wrap after it.
         Hidden at full width, where the row is a plain 7-column grid. */
      .brk {
        display: none;
      }

      /* The narrow inline labels are hidden until the reflow. */
      .mini {
        display: none;
      }

      .note {
        margin: 8px 0 0;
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

      @container (max-width: 559px) {
        .hrow {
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
          display: flex;
          flex-wrap: wrap;
          align-items: baseline;
          gap: 4px 16px;
          min-height: 44px;
          padding-block: 8px;
        }

        /* DOM order is the header order (S58) so assistive technology reads each
           value against the right column header; the CSS order property places
           them visually: row 1 Started + Outcome (Outcome at the end), row 2 the
           five labelled values as one wrapping group after the zero-height .brk
           marker. */
        .c-started {
          order: 1;
          font-weight: 500;
          color: var(--pg-text);
        }

        .c-outcome {
          order: 2;
          text-align: end;
          margin-inline-start: auto;
        }

        .brk {
          display: block;
          order: 3;
          flex-basis: 100%;
          height: 0;
        }

        .c-duration {
          order: 4;
        }

        .c-trigger {
          order: 5;
        }

        .c-candidates {
          order: 6;
          text-align: start;
        }

        .c-tokens {
          order: 7;
        }

        .c-cost {
          order: 8;
        }

        .mini {
          display: inline;
          /* The label and its value are adjacent inline spans with no whitespace
             between them in the template, so they would run together
             ("Duration5 min"); an inline-end gap keeps them apart in the narrow
             reflow (review OpenCode MEDIUM round 2 L211). */
          margin-inline-end: 4px;
          color: var(--pg-text-2);
        }
      }
    `,
  ];

  private _row(lang: Lang, run: LearningRunRecord) {
    const when = whenCell(run, lang, this.tz);
    const tokens = tokenCell(run, lang);
    const cost = costCell(run, lang);
    const candidates =
      formatCount(lang, run.candidates) ?? t(lang, "common.na");
    // The cells render in the S58 header order (Started, Duration, Trigger,
    // Outcome, Candidates, Tokens, Cost) so the ARIA row reads each value
    // against the right column header. `.brk` is a zero-height wrap marker
    // (narrow reflow only); the visual placement is CSS grid lines / `order`.
    return html`<div class="rrow pg-body" role="row">
      <span
        class="cell c-started"
        role="cell"
        title=${when.title ?? nothing}
        >${when.text}</span
      >
      <span class="cell c-duration" role="cell">
        <span class="mini pg-label" aria-hidden="true"
          >${t(lang, "training.col.duration")}</span
        ><span class="val">${durationText(run, lang)}</span>
      </span>
      <span class="cell c-trigger" role="cell">
        <span class="mini pg-label" aria-hidden="true"
          >${t(lang, "training.col.trigger")}</span
        ><span class="val">${triggerText(run.trigger, lang)}</span>
      </span>
      <span class="cell c-outcome" role="cell">${outcomeText(run.outcome, lang)}</span>
      <span class="brk" aria-hidden="true"></span>
      <span class="cell c-candidates" role="cell">
        <span class="mini pg-label" aria-hidden="true"
          >${t(lang, "training.col.candidates")}</span
        ><span class="val">${candidates}</span>
      </span>
      <span class="cell c-tokens" role="cell" title=${tokens.title ?? nothing}>
        <span class="mini pg-label" aria-hidden="true"
          >${t(lang, "training.col.tokens")}</span
        ><span class="val">${tokens.text}</span>
      </span>
      <span class="cell c-cost" role="cell" title=${cost.title ?? nothing}>
        <span class="mini pg-label" aria-hidden="true"
          >${t(lang, "training.col.cost")}</span
        ><span class="val">${cost.text}</span>
      </span>
    </div>`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const runs = this.runs ?? [];
    const heading = t(lang, "training.history.heading");
    return html`
      <h3 class="heading pg-heading">${heading}</h3>
      <div class="table" role="table" aria-label=${heading}>
        <div class="hrow pg-term" role="row">
          <span class="cell c-started" role="columnheader"
            >${t(lang, "training.col.started")}</span
          >
          <span class="cell c-duration" role="columnheader"
            >${t(lang, "training.col.duration")}</span
          >
          <span class="cell c-trigger" role="columnheader"
            >${t(lang, "training.col.trigger")}</span
          >
          <span class="cell c-outcome" role="columnheader"
            >${t(lang, "training.col.outcome")}</span
          >
          <span class="cell c-candidates" role="columnheader"
            >${t(lang, "training.col.candidates")}</span
          >
          <span class="cell c-tokens" role="columnheader"
            >${t(lang, "training.col.tokens")}</span
          >
          <span
            class="cell c-cost"
            role="columnheader"
            aria-label=${t(lang, "training.col.cost_aria")}
            >${t(lang, "training.col.cost")}</span
          >
        </div>
        ${runs.map((run) => this._row(lang, run))}
      </div>
      <p class="note pg-label">${t(lang, "training.history.note")}</p>
    `;
  }
}

if (!customElements.get("pg-training-history")) {
  customElements.define("pg-training-history", PgTrainingHistory);
}
