// `pg-progress`: the determinate back-fill progress bar (Phase 15; D-08).
//
// A pg-label text line above an 8 px track (var(--pg-chip) fill under a 1 px
// var(--pg-control-border) border) and an accent fill whose width is the job's
// fraction. The bar is a `role="progressbar"` with aria-valuemin 0, aria-valuemax
// n, aria-valuenow i and aria-valuetext "Day i of N" ("Starting…" before the
// first day, which omits aria-valuenow). The measured contrasts (Track fill vs
// fill) hold at least 4.31:1 across the four audit palettes (audit plan 15-05).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { progressFraction, progressText } from "../lib/backfill-view.ts";
import type { BackfillJob } from "../lib/api.ts";

export class PgProgress extends LitElement {
  static properties = {
    lang: { type: String },
    job: { attribute: false },
  };

  declare lang: Lang;
  declare job: BackfillJob | null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .label {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .track {
        box-sizing: border-box;
        width: 100%;
        height: 8px;
        border: 1px solid var(--pg-control-border);
        border-radius: 4px;
        overflow: hidden;
        background: var(--pg-chip);
      }

      .fill {
        height: 100%;
        width: var(--pg-fill, 0%);
        background: var(--pg-accent);
      }
    `,
  ];

  /** Set the fill fraction imperatively (a data-driven `style` binding is banned
   *  by the sink scanner, D-06; the element.style.setProperty pattern matches
   *  pg-window-select). */
  protected updated(): void {
    const track = this.renderRoot.querySelector<HTMLElement>(".track");
    if (track === null) {
      return;
    }
    const fraction = this.job === null ? null : progressFraction(this.job);
    const pct = fraction === null ? 0 : fraction * 100;
    track.style.setProperty("--pg-fill", `${pct}%`);
  }

  protected render() {
    const job = this.job;
    if (job === null) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const { key, params } = progressText(job);
    const text = t(lang, key, params);
    return html`
      <p class="label pg-label">${text}</p>
      <div
        class="track"
        role="progressbar"
        aria-valuemin="0"
        aria-valuemax=${job.days ?? nothing}
        aria-valuenow=${job.day ?? nothing}
        aria-valuetext=${text}
      >
        <div class="fill"></div>
      </div>
    `;
  }
}

if (!customElements.get("pg-progress")) {
  customElements.define("pg-progress", PgProgress);
}
