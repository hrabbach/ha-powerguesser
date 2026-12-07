// `pg-evidence`: the Evidence card (UI-SPEC Candidate detail / Evidence, E3).
//
// Five sections 24 px apart: Overview, Recent runs, Rhythm, Profile, Hints.
// Every figure goes through the golden-pinned `lib/format.ts` and every time is
// stamped in `hass.config.time_zone`, never the browser's zone. The Rhythm
// section renders exactly what the backend selected (`data.rhythm`,
// `data.rhythm_min_runs`) through the pure `rhythmBlock` rule: it applies no
// run-count, weekday-count or concentration threshold of its own (owner
// decision 2026-11-28; REQUIREMENTS Out of Scope). State handling: pending shows
// the message and a Check again button (one re-read per click, aria-disabled
// while a read is in flight, no polling); failed shows the message only; none
// shows the Overview with every value n/a. Names and text are bound as text
// (D-06) and every string comes from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { rhythmBlock, type RhythmSelection } from "../lib/ui-state.ts";
import {
  formatClock,
  formatDecimal,
  formatDuration,
  formatEnergyWh,
  formatGap,
  formatStep,
  formatWeekdays,
  formatWhen,
} from "../lib/format.ts";
import { type BelowMin, type DismissedRun, type Evidence } from "../lib/api.ts";
import { heatState, type Heat } from "../lib/heatmap.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-heatmap.ts";
import "./pg-runs-table.ts";
import { type Occurrence, type PgRunsTable } from "./pg-runs-table.ts";

/** The evidence payload keys this card reads (the server's structured object). */
interface EvidenceData {
  n_runs?: number;
  n_total?: number;
  n_captured?: number;
  n_captured_unmatched?: number;
  first_ms?: number | null;
  last_ms?: number | null;
  window?: { observed_days?: number; n_days?: number };
  occurrences?: Occurrence[];
  rhythm?:
    | (RhythmSelection & {
        runs_per_day?: number | null;
        runs_per_week?: number | null;
        gap_median_s?: number | null;
      })
    | null;
  rhythm_min_runs?: number;
  // The weekday-by-hour counts in the HA zone, or null/absent on older or
  // zoneless evidence (UI-SPEC S3, D-08..D-10).
  heat?: Heat | null;
  profile?: {
    step_w?: { p50?: number | null } | null;
    dur_s?: { p50?: number | null } | null;
    wh_per_run?: number | null;
    wh_per_day?: number | null;
    phase?: string | null;
  } | null;
  hints?: string[];
  // The dismissal read model (DISM-04); absent when nothing applies.
  dismissed?: DismissedRun[];
  // The D-15 below-minimum flag of the read model (DISM-06).
  below_min?: BelowMin | null;
  // True while the stored figures are being refreshed after a dismissal or
  // restore (Plan 07); absent means false (D-18a).
  recomputing?: boolean;
}

export class PgEvidence extends LitElement {
  static properties = {
    lang: { type: String },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    evidence: { attribute: false },
    checking: { type: Boolean },
    // `"kind:id"` of the open detail, forwarded to the runs table so its
    // `Show all` expands only within one target (UI-SPEC S17/S21).
    targetKey: { type: String },
    // The start_ms whose dismissal is in flight, forwarded to the runs table.
    pendingStart: { type: Number },
    // The tombstone id whose restore is in flight, forwarded to the S21 list.
    pendingRestoreId: { type: String },
    // Offline: forwarded so the Dismiss buttons are aria-disabled.
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare evidence: Evidence | null;
  declare checking: boolean;
  declare targetKey: string;
  declare pendingStart: number | null;
  declare pendingRestoreId: string | null;
  declare offline: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0 0 16px;
      }

      .heading {
        margin: 0;
      }

      .caveat {
        color: var(--pg-text-2);
      }

      .message {
        margin: 0;
        color: var(--pg-text);
      }

      .check {
        margin-top: 8px;
      }

      .sections {
        display: flex;
        flex-direction: column;
        gap: 24px;
      }

      h4 {
        margin: 0 0 8px;
      }

      .grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 0;
      }

      .grid > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 600px) {
        .grid {
          grid-template-columns: 1fr 1fr;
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

      .hints {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }

      .heat-caption {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .heat-none {
        margin: 0;
        color: var(--pg-text);
      }

      .heat-unavailable {
        margin: 0;
        color: var(--pg-text-2);
      }

      /* The S22 item 3 recompute line: a neutral Label line between Recent runs
         and Rhythm, never dimming the sections below (Phase 10 rule). */
      .recompute {
        margin: 0;
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }
    `,
  ];

  private get _data(): EvidenceData | null {
    const ev = this.evidence;
    if (ev && ev.state === "ready" && ev.data) {
      return ev.data as EvidenceData;
    }
    return null;
  }

  private _onCheck(): void {
    if (this.checking) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-check", { bubbles: true, composed: true }),
    );
  }

  private _runsTable(): PgRunsTable | null {
    return this.renderRoot.querySelector("pg-runs-table");
  }

  /** Forward focus to the runs table (UI-SPEC S17: the next row's button). */
  focusRun(startMs: number): void {
    this._runsTable()?.focusRun(startMs);
  }

  /** Forward focus to the runs heading (UI-SPEC S17: no row left). */
  focusHeading(): void {
    this._runsTable()?.focusHeading();
  }

  /** Forward focus to a dismissed row's Restore button (UI-SPEC S21). */
  focusRestore(id: string): void {
    this._runsTable()?.focusRestore(id);
  }

  /** Forward focus to the dismissed list's disclosure button (UI-SPEC S21). */
  focusDisclosure(): void {
    this._runsTable()?.focusDisclosure();
  }

  private _overview(lang: Lang, data: EvidenceData | null) {
    const na = t(lang, "common.na");
    const nCaptured = data?.n_captured ?? 0;
    const observed = data?.window?.observed_days;
    const days = data?.window?.n_days;
    return html`
      <dl class="grid">
        <div>
          <dt class="pg-term">${t(lang, "ov.runs")}</dt>
          <dd class="pg-body">${data?.n_runs ?? na}</dd>
        </div>
        ${nCaptured > 0
          ? html`<div>
              <dt class="pg-term">${t(lang, "ov.captured")}</dt>
              <dd class="pg-body">${nCaptured}</dd>
            </div>`
          : nothing}
        <div>
          <dt class="pg-term">${t(lang, "ov.first")}</dt>
          <dd class="pg-body">
            ${formatWhen(data?.first_ms, this.tz, lang) ?? na}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "ov.last")}</dt>
          <dd class="pg-body">${formatWhen(data?.last_ms, this.tz, lang) ?? na}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "ov.observed")}</dt>
          <dd class="pg-body">
            ${observed === undefined || days === undefined
              ? na
              : t(lang, "ov.observed_value", { observed, days })}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "ov.tz")}</dt>
          <dd class="pg-body">${data ? this.tz : na}</dd>
        </div>
      </dl>
    `;
  }

  private _rhythm(lang: Lang, data: EvidenceData) {
    const na = t(lang, "common.na");
    const block = rhythmBlock(data.rhythm ?? null);
    if (block.tooFew) {
      return html`<p class="pg-body">
        ${t(lang, "rhythm.too_few", {
          n: data.n_runs ?? 0,
          min: data.rhythm_min_runs ?? 0,
        })}
      </p>`;
    }
    const ry = data.rhythm;
    const tod =
      block.tod === "rhythm.tod_range" && ry?.tod
        ? t(lang, "rhythm.tod_range", {
            from: formatClock(ry.tod.from_min) ?? na,
            to: formatClock(ry.tod.to_min) ?? na,
          })
        : t(lang, block.tod);
    const weekdays =
      block.weekdays === "rhythm.weekdays_top"
        ? t(lang, "rhythm.weekdays_top", {
            days: formatWeekdays(lang, ry?.weekdays ?? []),
          })
        : t(lang, block.weekdays);
    const basis = t(lang, "rhythm.basis", {
      n: data.n_runs ?? 0,
      d: data.window?.observed_days ?? 0,
    });
    return html`
      <dl class="grid">
        <div>
          <dt class="pg-term">${t(lang, "rhythm.freq")}</dt>
          <dd class="pg-body">
            ${t(lang, "rhythm.freq_value", {
              perDay: formatDecimal(lang, ry?.runs_per_day, 1) ?? na,
              perWeek: formatDecimal(lang, ry?.runs_per_week, 1) ?? na,
            })}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "rhythm.tod")}</dt>
          <dd class="pg-body">${tod}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "rhythm.weekdays")}</dt>
          <dd class="pg-body">${weekdays}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "rhythm.gap")}</dt>
          <dd class="pg-body">${formatGap(ry?.gap_median_s) ?? na}</dd>
        </div>
      </dl>
      <p class="basis pg-label">${basis}</p>
    `;
  }

  private _heat(lang: Lang, data: EvidenceData) {
    const nRuns = data.n_runs ?? 0;
    const heat = data.heat ?? null;
    const state = heatState(heat, nRuns, this.tz);
    if (state === "unavailable") {
      return html`<p class="heat-unavailable pg-body">
        ${t(lang, "heat.unavailable")}
      </p>`;
    }
    if (state === "none") {
      return html`<p class="heat-none pg-body">${t(lang, "heat.none")}</p>`;
    }
    return html`
      <p class="heat-caption pg-label">
        ${tn(lang, "heat.caption", nRuns, { tz: this.tz })}
      </p>
      <pg-heatmap .lang=${lang} .heat=${heat}></pg-heatmap>
    `;
  }

  private _profile(lang: Lang, data: EvidenceData) {
    const na = t(lang, "common.na");
    const p = data.profile;
    const phase = p?.phase;
    const phaseText = phase
      ? `L${String(phase).slice(-1).toUpperCase()}`
      : na;
    return html`
      <dl class="grid">
        <div>
          <dt class="pg-term">${t(lang, "profile.step")}</dt>
          <dd class="pg-body">${formatStep(p?.step_w?.p50) ?? na}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "profile.duration")}</dt>
          <dd class="pg-body">${formatDuration(p?.dur_s?.p50) ?? na}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "profile.per_run")}</dt>
          <dd class="pg-body">${formatEnergyWh(lang, p?.wh_per_run) ?? na}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "profile.per_day")}</dt>
          <dd class="pg-body">${formatEnergyWh(lang, p?.wh_per_day) ?? na}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "profile.phase")}</dt>
          <dd class="pg-body">${phaseText}</dd>
        </div>
      </dl>
    `;
  }

  private _hintLabel(lang: Lang, code: string, n: number, d: number): string {
    switch (code) {
      case "few_runs":
        return t(lang, "hint.few_runs", { n });
      case "wide_step_spread":
        return t(lang, "hint.wide_step_spread");
      case "short_coverage":
        return t(lang, "hint.short_coverage", { d });
      default:
        return t(lang, "hint.unknown", { code });
    }
  }

  private _hints(lang: Lang, data: EvidenceData) {
    const hints = data.hints ?? [];
    if (hints.length === 0) {
      return html`<p class="pg-body">${t(lang, "hints.none")}</p>`;
    }
    const nRuns = data.n_runs ?? 0;
    const observed = data.window?.observed_days ?? 0;
    return html`
      <div class="hints">
        ${hints.map(
          (code) => html`<pg-chip
            .label=${this._hintLabel(lang, code, nRuns, observed)}
          ></pg-chip>`,
        )}
      </div>
    `;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const state = this.evidence?.state ?? "none";
    const data = this._data;

    let body;
    if (state === "pending") {
      body = html`
        <p class="message pg-body">${t(lang, "evidence.pending")}</p>
        <pg-button
          class="check"
          variant="text"
          .label=${t(lang, "evidence.pending_action")}
          .disabled=${this.checking || this.offline}
          @click=${this._onCheck}
        ></pg-button>
      `;
    } else if (state === "failed") {
      body = html`<p class="message pg-body">${t(lang, "evidence.failed")}</p>`;
    } else if (state === "ready" && data) {
      body = html`
        <div class="sections">
          <section>${this._overview(lang, data)}</section>
          <section>
            <pg-runs-table
              .lang=${lang}
              .tz=${this.tz}
              .occurrences=${data.occurrences ?? []}
              .nTotal=${data.n_total ?? (data.occurrences?.length ?? 0)}
              .targetKey=${this.targetKey}
              .dismissedCount=${data.dismissed?.length ?? 0}
              .dismissed=${data.dismissed ?? []}
              .belowMin=${data.below_min ?? null}
              .pendingRestoreId=${this.pendingRestoreId}
              .pendingStart=${this.pendingStart}
              .offline=${this.offline}
            ></pg-runs-table>
          </section>
          ${data.recomputing === true
            ? html`<p class="recompute pg-label">
                ${t(lang, "evidence.recomputing")}
                <pg-button
                  variant="text"
                  focus="inset"
                  .label=${t(lang, "evidence.pending_action")}
                  .disabled=${this.checking || this.offline}
                  @click=${this._onCheck}
                ></pg-button>
              </p>`
            : nothing}
          <section>
            <h4 class="pg-heading">${t(lang, "rhythm.heading")}</h4>
            ${this._rhythm(lang, data)}
          </section>
          <section>
            <h4 class="pg-heading">${t(lang, "heat.heading")}</h4>
            ${this._heat(lang, data)}
          </section>
          <section>
            <h4 class="pg-heading">${t(lang, "profile.heading")}</h4>
            ${this._profile(lang, data)}
          </section>
          <section>
            <h4 class="pg-heading">${t(lang, "hints.heading")}</h4>
            ${this._hints(lang, data)}
          </section>
        </div>
      `;
    } else {
      // state none (a device with no active artefact): every value n/a.
      body = this._overview(lang, null);
    }

    return html`
      <div class="head">
        <h3 class="heading pg-heading">${t(lang, "evidence.heading")}</h3>
        <span class="caveat pg-label">${t(lang, "evidence.caveat")}</span>
      </div>
      ${body}
    `;
  }
}

if (!customElements.get("pg-evidence")) {
  customElements.define("pg-evidence", PgEvidence);
}
