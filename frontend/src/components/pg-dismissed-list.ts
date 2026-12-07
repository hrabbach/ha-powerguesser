// `pg-dismissed-list`: the S21 "Dismissed (N)" disclosure under the runs list.
//
// Rendered only while N >= 1 (no "Dismissed (0)"), collapsed by default, 8 px
// under the runs list and its Show all / runs.more lines. The disclosure is a
// `pg-button variant="text"` carrying a 20 px chevron-down (collapsed) /
// chevron-up (expanded) icon (an icon swap, never a rotation or animation) and
// the label `occ.section`; it carries `aria-expanded` and `aria-controls`.
// Expanded it shows `occ.global_note` once, then a `<ul aria-label=occ.list_label>`
// of rows newest dismissal first, up to five with the existing `runs.show_all` /
// `runs.show_less` toggle. Each row shows when, duration, step, energy (never 0:
// a missing value prints `common.na`), the Source chip for captured runs and the
// owner provenance line (D-04), with a text `pg-button` `occ.restore` that
// dispatches `pg-occurrence-restore {id}` (bubbles, composed) with no confirm,
// also for plug-labelled runs (D-11).
//
// The expanded and Show all flags reset ONLY through `expansionReset` on a
// `targetKey` change, never when the same target's dismissed list is re-read, so
// the state survives a refresh and an action (UI-SPEC S21; Antigravity
// L444@87f53d3). Owner names are text bindings only, bidi-isolated and wrapped
// (D-06, T-13-40).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { expansionReset, provenanceKey } from "../lib/ui-state.ts";
import {
  formatDuration,
  formatEnergyWh,
  formatStep,
  formatWhen,
} from "../lib/format.ts";
import type { DismissedRun } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";

/** Rows shown before `Show all` is offered (matches the runs table). */
export const SHOWN_ROWS = 5;

/** A unique id per instance, so `aria-controls` never collides across tables. */
let _seq = 0;

/** The left-to-right isolate marks: an owner name renders literally but never
 *  reorders the surrounding RTL-safe line (UI-SPEC S21 long text). */
const FSI = "\u2068";
const PDI = "\u2069";

export class PgDismissedList extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    dismissed: { attribute: false },
    targetKey: { type: String },
    // The tombstone id whose restore is in flight: its row's button shows the
    // pending label and is aria-disabled (UI-SPEC S21 loading).
    pendingId: { type: String },
    offline: { type: Boolean },
    _expanded: { state: true },
    _showAll: { state: true },
  };

  declare lang: Lang;
  declare tz: string;
  declare dismissed: DismissedRun[];
  declare targetKey: string;
  declare pendingId: string | null;
  declare offline: boolean;

  private _expanded = false;
  private _showAll = false;
  private _regionId = `pg-dismissed-${(_seq += 1)}`;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      /* The 8 px gap under the runs list lives on this inner wrapper, never on
         the host: the host stays in the DOM while render() returns nothing for
         an empty list, and a host margin would show through as stray space
         (review round 3, #5). */
      .stack {
        margin-top: 8px;
      }

      .disclosure {
        justify-self: start;
      }

      .panel[hidden] {
        display: none;
      }

      .panel {
        margin-top: 8px;
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .list {
        margin: 0;
        padding: 0;
        list-style: none;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
      }

      .text {
        flex: 1 1 160px;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .when {
        font-weight: 500;
        color: var(--pg-text);
      }

      .meta,
      .prov {
        color: var(--pg-text-2);
      }

      .meta {
        display: inline-flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
      }

      .prov {
        overflow-wrap: anywhere;
      }

      .restore {
        flex: 0 0 auto;
        margin-inline-start: auto;
      }

      /* Below ~240 px of row width the Restore button wraps beneath the text. */
      @container (max-width: 240px) {
        .restore {
          margin-inline-start: 0;
        }
      }

      .toggle {
        margin-top: 8px;
      }
    `,
  ];

  private _onToggle(): void {
    this._expanded = !this._expanded;
  }

  private _onShowAll(): void {
    this._showAll = !this._showAll;
  }

  private _restore(id: string): void {
    if (this.offline) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-occurrence-restore", {
        detail: { id },
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** Focus the Restore button of the row with tombstone id `id` (S21 focus). */
  focusRestore(id: string): void {
    const hosts = [
      ...this.renderRoot.querySelectorAll("pg-button[data-id]"),
    ] as HTMLElement[];
    const host = hosts.find((el) => el.getAttribute("data-id") === id) ?? null;
    if (!this._expanded) {
      // The list is collapsed: its rows are still in the DOM (the panel is only
      // `hidden`), so the query below matches a hidden subtree and `focus()` on
      // a `display:none` button is ignored — focus would be lost. Detect the
      // collapsed case explicitly and fall back to the disclosure (review round
      // 3, #6).
      this.focusDisclosure();
      return;
    }
    if (host === null) {
      // The target row is not rendered — the row sits past the five-row cut —
      // so the query finds no button and focus would be lost. Fall back to the
      // disclosure (review round 2, #4).
      this.focusDisclosure();
      return;
    }
    const button =
      (host.shadowRoot?.querySelector("button") as HTMLElement | null) ?? host;
    button.focus();
  }

  /** Focus the disclosure button (S21 focus: the removed row was the last). */
  focusDisclosure(): void {
    const host = this.renderRoot.querySelector(
      "pg-button.disclosure",
    ) as HTMLElement | null;
    const button =
      (host?.shadowRoot?.querySelector("button") as HTMLElement | null) ?? host;
    button?.focus();
  }

  protected willUpdate(changed: Map<PropertyKey, unknown>): void {
    // A reused element showing another target collapses; a re-read of the same
    // target keeps both flags (UI-SPEC S21 "state survives a refresh and an
    // action"; Antigravity L444@87f53d3).
    if (changed.has("targetKey")) {
      const prev = changed.get("targetKey") as string | undefined;
      if (expansionReset(prev, this.targetKey)) {
        this._expanded = false;
        this._showAll = false;
      }
    }
  }

  private _provenance(lang: Lang, run: DismissedRun): string {
    const na = t(lang, "common.na");
    const name = run.owner?.name ?? na;
    // A null owner (protocol drift) degrades to the "owner gone" copy instead of
    // dereferencing `owner.state` and throwing during render (review round 3, #7).
    const key = run.owner ? provenanceKey(run.owner) : "occ.from_gone";
    return t(lang, key, { name: `${FSI}${name}${PDI}` });
  }

  private _row(lang: Lang, run: DismissedRun) {
    const na = t(lang, "common.na");
    const when = formatWhen(run.start_ms, this.tz, lang) ?? na;
    const pending = run.id === this.pendingId;
    return html`
      <li class="row">
        <div class="text">
          <span class="when pg-body">${when}</span>
          <span class="meta pg-label">
            <span>${formatDuration(run.dur_s) ?? na}</span>
            <span>·</span>
            <span>${formatStep(run.step_w) ?? na}</span>
            <span>·</span>
            <span>${formatEnergyWh(lang, run.energy_wh) ?? na}</span>
            ${run.captured
              ? html`<pg-chip
                  .label=${t(lang, "runs.source.captured")}
                ></pg-chip>`
              : nothing}
          </span>
          <span class="prov pg-label">${this._provenance(lang, run)}</span>
        </div>
        <pg-button
          class="restore"
          variant="text"
          focus="inset"
          data-id=${run.id}
          .disabled=${this.offline || pending}
          .label=${pending
            ? t(lang, "occ.restore_pending")
            : t(lang, "occ.restore")}
          .ariaLabel=${t(lang, "occ.restore_aria", { when })}
          @click=${() => this._restore(run.id)}
        ></pg-button>
      </li>
    `;
  }

  protected render() {
    const all = this.dismissed ?? [];
    if (all.length === 0) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const n = all.length;
    const rows = this._showAll ? all : all.slice(0, SHOWN_ROWS);
    return html`
      <div class="stack">
        <pg-button
          class="disclosure"
          variant="text"
          data-disclosure
          .icon=${this._expanded ? "chevron-up" : "chevron-down"}
          .label=${t(lang, "occ.section", { n })}
          aria-expanded=${this._expanded ? "true" : "false"}
          aria-controls=${this._regionId}
          @click=${this._onToggle}
        ></pg-button>
        <div class="panel" id=${this._regionId} ?hidden=${!this._expanded}>
          <p class="note pg-label">${t(lang, "occ.global_note")}</p>
          <ul class="list" aria-label=${t(lang, "occ.list_label", { n })}>
            ${rows.map((run) => this._row(lang, run))}
          </ul>
          ${all.length > SHOWN_ROWS
            ? html`<pg-button
                class="toggle"
                variant="text"
                .label=${this._showAll
                  ? t(lang, "runs.show_less")
                  : t(lang, "runs.show_all", { n })}
                @click=${this._onShowAll}
              ></pg-button>`
            : nothing}
        </div>
      </div>
    `;
  }
}

if (!customElements.get("pg-dismissed-list")) {
  customElements.define("pg-dismissed-list", PgDismissedList);
}
