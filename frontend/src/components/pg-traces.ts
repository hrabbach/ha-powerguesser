// `pg-traces`: the Power traces card on a candidate or device detail (UI-SPEC S2).
//
// The tracing path: heading, intro and an outlined Load button, then the newest
// 8 runs as small-multiple tiles or one overlay, read from the buffer through the
// learner's residual (D-11). Nothing is fetched until Load is pressed. Every S2
// state is rendered here: not-ready, loading, populated (multiples or overlay),
// loading more, partial (aged tiles among normal ones), all aged, empty, error
// (with the loaded tiles kept), stale (a toolbar Refresh re-reads the shown
// starts in place) and collapsed (Hide keeps the data). State lives in
// `session.traces` keyed by target, so a remount shows the loaded runs again
// without a request.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, tn, type Lang } from "../lib/i18n.ts";
import { formatDuration, formatStep, formatWhen } from "../lib/format.ts";
import { moreCount, nextStarts, niceMax, tracePoints, visibleLoadedStarts } from "../lib/chart.ts";
import { getTraces, session, setTraces, type TracesState } from "../lib/store.ts";
import {
  loadTraces,
  type Evidence,
  type RunTrace,
  type Target,
} from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-segmented.ts";
import "./pg-trace-chart.ts";

/** One evidence occurrence row, as far as the tile caption needs it. */
interface Occurrence {
  start_ms?: number;
  dur_s?: number | null;
  step_w?: number | null;
  // A run that overlaps a plug-labelled capture (D-22), forwarded on a dismissal.
  plug_labelled?: boolean;
}

/** The first page and each Load more page size (D-11). */
const PAGE = 8;

export class PgTraces extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    kind: { type: String },
    id: { type: String },
    evidence: { attribute: false },
    disabled: { type: Boolean },
    // The start_ms whose dismissal is in flight: that tile's footer shows the
    // pending label (UI-SPEC S18 loading).
    pendingStart: { type: Number },
  };

  declare lang: Lang;
  declare tz: string;
  declare kind: string;
  declare id: string;
  declare evidence: Evidence | null;
  declare disabled: boolean;
  declare pendingStart: number | null;

  /** The request sequence: a stale answer never overwrites a newer one. */
  private _seq = 0;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      h3 {
        margin: 0;
      }

      .intro,
      .note,
      .shown,
      .scale {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .view {
        margin-top: 16px;
      }

      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(136px, 1fr));
        gap: 16px;
        margin-top: 16px;
      }

      .tile {
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        margin: 0;
        padding: 8px;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
        background: var(--pg-surface);
      }

      .tile .cap {
        display: flex;
        flex-direction: column;
        gap: 0;
        min-height: 56px;
        margin: 4px 0;
        color: var(--pg-text);
      }

      .tile .cap .meta,
      .tile .cap .gaps {
        color: var(--pg-text-2);
      }

      /* The footer button is full width and sits at the bottom of the tile, so
         every footer in a grid row aligns at any caption length (UI-SPEC S18).
         A grid host stretches its (shadow) button to the tile width. */
      .tile .footer {
        display: grid;
        width: 100%;
        margin-top: auto;
      }

      .placeholder {
        box-sizing: border-box;
        height: 222px;
        border-radius: 8px;
        background: var(--pg-chip);
      }

      .aged {
        display: block;
        width: 100%;
        height: 96px;
      }

      .actions {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 16px;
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
    `,
  ];

  private _occurrences(): Occurrence[] {
    const data = this.evidence?.data;
    const list = data?.occurrences;
    return Array.isArray(list) ? (list as Occurrence[]) : [];
  }

  private _starts(): number[] {
    const out: number[] = [];
    for (const occurrence of this._occurrences()) {
      if (typeof occurrence.start_ms === "number") {
        out.push(occurrence.start_ms);
      }
    }
    return out;
  }

  /** How many stored runs the read model hides (DISM-04); 0 when none apply. */
  private _dismissedCount(): number {
    const list = this.evidence?.data?.dismissed;
    return Array.isArray(list) ? list.length : 0;
  }

  private _ready(): boolean {
    return (
      this.evidence !== null &&
      this.evidence !== undefined &&
      this.evidence.state === "ready" &&
      this.evidence.data !== null
    );
  }

  private get _state(): TracesState {
    return getTraces(this.kind ?? "candidate", this.id ?? "");
  }

  /** Re-read the shown starts in place (the toolbar Refresh path). */
  refresh(): void {
    const state = this._state;
    if (state.starts.length === 0 || state.collapsed) {
      return;
    }
    void this._load("refresh");
  }

  private _onLoad(): void {
    if (this.disabled) {
      return;
    }
    const state = this._state;
    if (state.collapsed && state.runs.size > 0) {
      // Pressing Load after a Hide shows the loaded runs again, no request.
      setTraces(this.kind ?? "candidate", this.id ?? "", {
        ...state,
        collapsed: false,
      });
      this.requestUpdate();
      return;
    }
    if (state.status === "loading" || state.status === "loading_more") {
      return;
    }
    void this._load("first");
  }

  private _onMore(): void {
    if (this.disabled || this._state.status === "loading_more") {
      return;
    }
    void this._load("more");
  }

  private _onHide(): void {
    setTraces(this.kind ?? "candidate", this.id ?? "", {
      ...this._state,
      collapsed: true,
    });
    this.requestUpdate();
  }

  private _onView(event: Event): void {
    const detail = (event as CustomEvent<string>).detail;
    setTraces(this.kind ?? "candidate", this.id ?? "", {
      ...this._state,
      view: detail === "overlay" ? "overlay" : "multiples",
    });
    this.requestUpdate();
  }

  private async _load(kind: "first" | "more" | "refresh"): Promise<void> {
    const hass = session.hass;
    const targetKind = this.kind ?? "candidate";
    const id = this.id ?? "";
    if (hass === null || !id) {
      return;
    }
    const state = this._state;
    const all = this._starts();
    let page: number[];
    if (kind === "first") {
      page = all.slice(0, PAGE);
    } else if (kind === "more") {
      page = nextStarts(all, visibleLoadedStarts(state.starts, all).length);
    } else {
      page = [...state.starts];
    }
    if (page.length === 0) {
      return;
    }
    const seq = ++this._seq;
    if (kind === "more") {
      setTraces(targetKind, id, { ...state, status: "loading_more", failedKind: null });
    } else if (kind === "refresh") {
      // Keep the loaded runs visible; only the busy flag rises.
      setTraces(targetKind, id, { ...state, status: "loading", failedKind: null });
    } else {
      setTraces(targetKind, id, {
        status: "loading",
        starts: page,
        runs: new Map(),
        view: state.view,
        collapsed: false,
        failedKind: null,
      });
    }
    this.requestUpdate();
    try {
      const answer = await loadTraces(
        hass,
        { kind: targetKind as Target["kind"], id },
        page,
      );
      if (seq !== this._seq) {
        return;
      }
      const current = this._state;
      const keep = kind === "more" || kind === "refresh";
      const runs = keep ? new Map(current.runs) : new Map<number, RunTrace>();
      for (const run of answer.traces) {
        runs.set(run.start_ms, run);
      }
      const starts = kind === "more" ? [...current.starts, ...page] : page;
      setTraces(targetKind, id, {
        status: "ready",
        starts,
        runs,
        view: current.view,
        collapsed: false,
        failedKind: null,
      });
    } catch {
      if (seq !== this._seq) {
        return;
      }
      // Remember the failed kind: the retry re-runs exactly it, so a failed
      // "more"/"refresh" never discards the loaded pages (review !26).
      setTraces(targetKind, id, {
        ...this._state,
        status: "error",
        failedKind: kind,
      });
    }
    this.requestUpdate();
  }

  /** The error state's retry: re-run the load that failed, keeping the loaded
   *  tiles (a plain Load would reset the card to the first page). */
  private _onRetry(): void {
    if (this.disabled) {
      return;
    }
    void this._load(this._state.failedKind ?? "first");
  }

  private _domain(runs: RunTrace[]): { spanMs: number; maxW: number } {
    let maxT = 0;
    let maxW = 0;
    for (const run of runs) {
      if (!run.trace) {
        continue;
      }
      const points = tracePoints(run.trace);
      if (points.length > 0) {
        maxT = Math.max(maxT, points[points.length - 1].t);
      }
      if (run.trace.max_w !== null) {
        maxW = Math.max(maxW, run.trace.max_w);
      }
    }
    return { spanMs: niceMax(maxT), maxW: niceMax(maxW) };
  }

  private _orderedRuns(state: TracesState): RunTrace[] {
    // Only the loaded starts still in the evidence's current starts: a dismissed
    // run leaves the cache entry (kept for Undo/Restore) but not the tiles (S18).
    return visibleLoadedStarts(state.starts, this._starts())
      .map((start) => state.runs.get(start))
      .filter((run): run is RunTrace => run !== undefined);
  }

  private _caption(lang: Lang, run: RunTrace, occurrence: Occurrence | undefined) {
    const when = formatWhen(run.start_ms, this.tz, lang) ?? t(lang, "common.na");
    const duration =
      formatDuration(run.dur_s ?? occurrence?.dur_s ?? null) ?? t(lang, "common.na");
    const step = formatStep(occurrence?.step_w ?? null) ?? t(lang, "common.na");
    return { when, duration, step };
  }

  private _tile(
    lang: Lang,
    run: RunTrace,
    occurrence: Occurrence | undefined,
    domain: { spanMs: number; maxW: number },
  ) {
    const { when, duration, step } = this._caption(lang, run, occurrence);
    const peak = run.trace?.max_w ?? null;
    const ariaLabel = t(lang, "traces.tile_label", {
      when,
      duration,
      step,
      peak: `${peak ?? t(lang, "common.na")} W`,
    });
    const ok = run.state === "ok" && run.trace !== null;
    const hasGap = run.trace !== null && run.trace.gaps > 0;
    // A run with no known duration has no fall marker: defaulting to 0 drew it
    // at t=0 on top of the rise (review !26).
    const durS = run.dur_s ?? occurrence?.dur_s ?? null;
    const pending = run.start_ms === this.pendingStart;
    return html`
      <figure class="tile">
        ${ok && run.trace
          ? html`<pg-trace-chart
              .trace=${run.trace}
              .spanMs=${domain.spanMs}
              .maxW=${domain.maxW}
              .fallMs=${durS === null ? null : durS * 1000}
              .ariaLabel=${ariaLabel}
            ></pg-trace-chart>`
          : html`<svg class="aged" width="100%" height="96" role="img" aria-label=${ariaLabel}>
              <rect
                x="1"
                y="1"
                width="98%"
                height="94"
                fill="none"
                stroke="var(--pg-control-border)"
                stroke-width="1"
                stroke-dasharray="4 4"
              ></rect>
            </svg>`}
        <figcaption class="cap pg-label">
          <span class="when">${when}</span>
          <span class="meta">${duration} · ${step}</span>
          ${hasGap ? html`<span class="gaps">${t(lang, "traces.gaps")}</span>` : nothing}
          ${ok ? nothing : html`<span class="gaps">${t(lang, "traces.aged_tile")}</span>`}
        </figcaption>
        <pg-button
          class="footer"
          variant="text"
          focus="inset"
          data-tile=${run.start_ms}
          .label=${pending
            ? t(lang, "occ.dismiss_pending")
            : t(lang, "occ.dismiss")}
          .ariaLabel=${t(lang, "occ.dismiss_aria", { when })}
          .disabled=${this.disabled === true || pending}
          @click=${() => this._dismiss(run, occurrence)}
        ></pg-button>
      </figure>
    `;
  }

  /** One-tap dismissal of a run from its tile: the panel owns the request (S18). */
  private _dismiss(run: RunTrace, occurrence: Occurrence | undefined): void {
    if (this.disabled === true) {
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-occurrence-dismiss", {
        detail: {
          start_ms: run.start_ms,
          plug_labelled: occurrence?.plug_labelled === true,
          when_ms: run.start_ms,
          origin: "tile",
        },
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** Focus the footer button of the tile with `startMs` (UI-SPEC S18 focus). */
  focusTile(startMs: number): void {
    const host = this.renderRoot.querySelector(
      `pg-button[data-tile="${startMs}"]`,
    ) as HTMLElement | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  /** Focus the traces heading (`tabindex="-1"`, UI-SPEC S18 focus). */
  focusHeading(): void {
    const heading = this.renderRoot.querySelector("h3") as HTMLElement | null;
    heading?.focus();
  }

  private _header(lang: Lang) {
    return html`
      <h3 class="pg-heading" tabindex="-1">${t(lang, "traces.heading")}</h3>
      <p class="intro pg-body">${t(lang, "traces.intro")}</p>
    `;
  }

  private _loadButton(lang: Lang, disabled: boolean) {
    return html`<pg-button
      variant="outlined"
      .label=${t(lang, "traces.load")}
      .disabled=${disabled}
      @click=${this._onLoad}
    ></pg-button>`;
  }

  private _initial(lang: Lang, disabled: boolean) {
    return html`${this._header(lang)}
      <div class="actions">${this._loadButton(lang, disabled)}</div>`;
  }

  private _placeholders() {
    const items = Array.from(
      { length: PAGE },
      () => html`<div class="placeholder" aria-hidden="true"></div>`,
    );
    return html`<div class="grid" aria-busy="true">
      <span class="visually-hidden">${t(this.lang ?? "en", "common.loading")}</span>
      ${items}
    </div>`;
  }

  private _populated(
    lang: Lang,
    state: TracesState,
    runs: RunTrace[],
    occurrences: Occurrence[],
    total: number,
  ) {
    const ready = runs.filter((run) => run.state === "ok" && run.trace !== null);
    const allAged = runs.length > 0 && ready.length === 0;
    const domain = this._domain(ready);
    const busy = state.status === "loading" || state.status === "loading_more";
    const shownLine = t(lang, "traces.shown", {
      shown: runs.length,
      total,
    });
    const more = moreCount(total, runs.length);

    if (allAged) {
      return html`${this._header(lang)}
        <p class="note pg-body">${t(lang, "traces.aged_all")}</p>
        <div class="actions">
          <pg-button
            variant="text"
            .label=${t(lang, "traces.hide")}
            .disabled=${this.disabled === true}
            @click=${this._onHide}
          ></pg-button>
        </div>`;
    }

    const byStart = new Map<number, Occurrence>();
    for (const occurrence of occurrences) {
      if (typeof occurrence.start_ms === "number") {
        byStart.set(occurrence.start_ms, occurrence);
      }
    }

    const segments = [
      { value: "multiples", label: t(lang, "traces.view_multiples") },
      { value: "overlay", label: t(lang, "traces.view_overlay") },
    ];
    const overlayLabel = t(lang, "traces.overlay_label", {
      n: ready.length,
      peak: domain.maxW,
    });
    const scale = t(lang, "traces.scale", {
      x: formatDuration(domain.spanMs / 1000) ?? t(lang, "common.na"),
      y: domain.maxW,
    });

    // Oldest first so the newest run sits on top of the overlay.
    const oldestFirst = [...ready].reverse();

    return html`${this._header(lang)}
      ${state.status === "error"
        ? html`<p class="note pg-body">${t(lang, "traces.error")}</p>
            <pg-button
              variant="text"
              .label=${t(lang, "error.retry")}
              .disabled=${this.disabled === true}
              @click=${this._onRetry}
            ></pg-button>`
        : nothing}
      <div class="view" aria-busy=${busy ? "true" : nothing}>
        <pg-segmented
          .options=${segments}
          .value=${state.view}
          .ariaLabel=${t(lang, "traces.heading")}
          .disabled=${this.disabled === true}
          @pg-change=${this._onView}
        ></pg-segmented>
      </div>
      <p class="shown pg-label">${shownLine}</p>
      ${state.view === "multiples"
        ? html`<p class="scale pg-label">${scale}</p>
            <div class="grid">
              ${runs.map((run) => this._tile(lang, run, byStart.get(run.start_ms), domain))}
            </div>`
        : html`<div class="grid">
            <pg-trace-chart
              mode="overlay"
              .traces=${oldestFirst}
              .spanMs=${domain.spanMs}
              .maxW=${domain.maxW}
              .lang=${lang}
              .ariaLabel=${overlayLabel}
            ></pg-trace-chart>
          </div>
          <p class="note pg-label">${t(lang, "traces.overlay_dismiss_hint")}</p>`}
      <div class="actions">
        ${more > 0
          ? html`<pg-button
              variant="outlined"
              .label=${state.status === "loading_more"
                ? t(lang, "traces.loading_more")
                : tn(lang, "traces.more", more)}
              .disabled=${this.disabled === true || state.status === "loading_more"}
              @click=${this._onMore}
            ></pg-button>`
          : html`<span class="note pg-label">${tn(lang, "traces.all", total)}</span>`}
        <pg-button
          variant="text"
          .label=${t(lang, "traces.hide")}
          .disabled=${this.disabled === true}
          @click=${this._onHide}
        ></pg-button>
      </div>
      ${this._dismissedCount() > 0
        ? html`<p class="note pg-label">
            ${tn(lang, "traces.dismissed_note", this._dismissedCount())}
          </p>`
        : nothing}`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const disabled = this.disabled === true;

    if (!this._ready()) {
      return html`${this._header(lang)}
        <div class="actions">${this._loadButton(lang, true)}</div>
        <p class="note pg-label">${t(lang, "traces.need_evidence")}</p>`;
    }

    const occurrences = this._occurrences();
    const all = this._starts();
    const dismissed = this._dismissedCount();
    if (all.length === 0) {
      // Everything dismissed (nothing stored left, a non-empty dismissed list):
      // traces.all_dismissed replaces the grid and the dismissed note remains
      // (UI-SPEC S18 empty/all-dismissed). A truly empty target shows traces.none.
      if (dismissed > 0) {
        return html`${this._header(lang)}
          <div class="actions">${this._loadButton(lang, true)}</div>
          <p class="note pg-body">${t(lang, "traces.all_dismissed")}</p>
          <p class="note pg-label">
            ${tn(lang, "traces.dismissed_note", dismissed)}
          </p>`;
      }
      return html`${this._header(lang)}
        <div class="actions">${this._loadButton(lang, true)}</div>
        <p class="note pg-body">${t(lang, "traces.none")}</p>`;
    }

    const state = this._state;
    const runs = this._orderedRuns(state);

    if (state.status === "idle" || (state.collapsed && state.runs.size > 0)) {
      return this._initial(lang, disabled);
    }

    if (state.status === "loading" && runs.length === 0) {
      return html`${this._header(lang)}${this._placeholders()}`;
    }

    if (state.status === "error" && runs.length === 0) {
      return html`${this._header(lang)}
        <p class="note pg-body">${t(lang, "traces.error")}</p>
        <pg-button
          variant="text"
          .label=${t(lang, "error.retry")}
          .disabled=${disabled}
          @click=${this._onRetry}
        ></pg-button>`;
    }

    if (runs.length === 0) {
      // Every LOADED tile was dismissed, but stored runs remain (`all.length > 0`,
      // so the block above did not fire). This is neither the truly-empty
      // `traces.none` state nor `traces.all_dismissed` (which is factual only when
      // every stored run is dismissed, `all.length === 0 && dismissed > 0`): show
      // the neutral "no loaded runs left" copy with the dismissed note; the Load
      // button re-reads the current runs (review round 3, #10).
      if (dismissed > 0) {
        return html`${this._header(lang)}
          <div class="actions">${this._loadButton(lang, disabled)}</div>
          <p class="note pg-body">${t(lang, "traces.no_loaded_runs")}</p>
          <p class="note pg-label">
            ${tn(lang, "traces.dismissed_note", dismissed)}
          </p>`;
      }
      return html`${this._header(lang)}
        <div class="actions">${this._loadButton(lang, disabled)}</div>
        <p class="note pg-body">${t(lang, "traces.none")}</p>`;
    }

    return this._populated(lang, state, runs, occurrences, all.length);
  }
}

if (!customElements.get("pg-traces")) {
  customElements.define("pg-traces", PgTraces);
}
