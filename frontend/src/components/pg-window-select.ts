// `pg-window-select`: the S10 window-selection layer (UI-SPEC S10, D-04, D-05).
//
// An HTML draw layer exactly over the plot carries the gesture; two HTML
// `role="slider"` handles adjust the band; the SVG holds the draft band and its
// dashed edges. The gate (D-07): the toggle, the draw layer, the crosshair cursor
// and the handles render only when `drawEnabled(range_s)`; at 24 h and 7 d the
// control row holds `win.zoom_hint` instead (moved here from the residual chart,
// so exactly one of the two ever renders). A touch drag must arm the toggle
// first (otherwise the page scrolls); a mouse or pen drags directly. A gesture
// only ever makes a draft: no pointer handler calls the API (SC3, T-11-26). The
// draft lives in `session.draft`; the component emits `pg-draft`, `pg-pan` and
// `pg-arm`.
import { LitElement, css, html, nothing, svg } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { fieldStyles } from "../styles/fields.ts";
import {
  bandGeometry,
  draftFromDrag,
  handleDrag,
  handleKey,
  msToPx,
  panFor,
  spanMs,
  typedEdge,
  type Draft,
  type View,
} from "../lib/window-select.ts";
import { formatClockSec, formatDuration } from "../lib/format.ts";
import { inputValueSec } from "../lib/time.ts";
import { drawEnabled } from "../lib/chart.ts";
import "./pg-button.ts";
import "./pg-icon.ts";

export class PgWindowSelect extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    rangeS: { type: Number },
    wide: { type: Boolean },
    viewFrom: { type: Number },
    viewTo: { type: Number },
    bufferStartMs: { type: Number },
    draft: { attribute: false },
    swapping: { type: Boolean },
    disabled: { type: Boolean },
    previewReason: { type: String },
    previewPending: { type: Boolean },
    previewError: { type: String },
    previewErrorCode: { type: String },
    _armed: { state: true },
  };

  declare lang: Lang;
  declare tz: string;
  declare rangeS: number;
  declare wide: boolean;
  declare viewFrom: number;
  declare viewTo: number;
  declare bufferStartMs: number | null;
  declare draft: Draft | null;
  declare swapping: boolean;
  declare disabled: boolean;
  declare previewReason: string | null;
  declare previewPending: boolean;
  declare previewError: string | null;
  declare previewErrorCode: string | null;
  declare _armed: boolean;

  private _plotW = 1;
  private _plotH = 1;
  private _ro: ResizeObserver | null = null;
  private _downX = 0;
  private _downY = 0;
  private _dragging = false;
  private _dragToX = 0;
  private _raf: number | null = null;
  private _dragStartX = 0;
  private _handleWhich: "start" | "end" | null = null;
  private _handleGrabDx = 0;
  private _handleStartDraft: Draft | null = null;

  static styles = [
    tokens,
    fieldStyles,
    css`
      :host {
        display: block;
      }

      .overlay {
        position: absolute;
        left: 44px;
        right: 12px;
        top: 12px;
        user-select: none;
      }

      .overlay.wide {
        height: 188px;
      }

      .overlay.short {
        height: 148px;
      }

      .overlay[hidden] {
        display: none;
      }

      .band-svg,
      .draw-layer {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
      }

      .draw-layer {
        touch-action: pan-y pinch-zoom;
        cursor: crosshair;
      }

      .draw-layer[data-armed="true"] {
        touch-action: none;
      }

      .band-fill {
        fill: var(--pg-accent);
        fill-opacity: var(--pg-chart-band-opacity);
      }

      .band-edge {
        stroke: var(--pg-accent);
        stroke-width: 2;
        stroke-dasharray: 4 4;
      }

      .armed-outline {
        fill: none;
        stroke: var(--pg-accent);
        stroke-width: 2;
        stroke-dasharray: 8 4;
      }

      .handle {
        position: absolute;
        top: 0;
        height: 100%;
        width: 44px;
        padding: 0;
        border: 0;
        background: transparent;
        cursor: ew-resize;
        touch-action: none;
      }

      .handle.start {
        left: calc(var(--pg-hs-x, 0px) - 44px);
      }

      .handle.end {
        left: var(--pg-he-x, 0px);
      }

      .handle .grip {
        position: absolute;
        top: 50%;
        transform: translateY(-50%);
        width: 16px;
        height: 32px;
        border: 2px solid var(--pg-accent);
        border-radius: 8px;
        background: var(--pg-surface);
      }

      .handle.start .grip {
        right: 0;
      }

      .handle.end .grip {
        left: 0;
      }

      .handle .grip::before,
      .handle .grip::after {
        content: "";
        position: absolute;
        top: 8px;
        bottom: 8px;
        width: 1px;
        background: var(--pg-accent);
      }

      .handle .grip::before {
        left: 4px;
      }

      .handle .grip::after {
        right: 4px;
      }

      .controls {
        display: flex;
        flex-direction: column;
        gap: 8px;
        margin-top: 8px;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
      }

      .arm {
        box-sizing: border-box;
        min-height: 44px;
        padding-inline: 16px;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        font: inherit;
        cursor: pointer;
      }

      .arm[aria-pressed="true"] {
        background: var(--pg-selected);
        border: 1px solid var(--pg-accent);
        box-shadow: inset 0 0 0 1px var(--pg-accent);
      }

      .preview {
        box-sizing: border-box;
        min-height: 44px;
        padding-inline: 16px;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
      }

      .preview:hover:not([aria-disabled="true"]) {
        background: var(--pg-hover);
      }

      .preview[aria-disabled="true"] {
        color: var(--pg-text-2);
        cursor: default;
      }

      .alert {
        margin: 0;
        color: var(--pg-danger);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }

      .inputs {
        display: grid;
        grid-template-columns: 1fr;
        gap: 12px;
      }

      @container (min-width: 540px) {
        .inputs {
          grid-template-columns: 1fr 1fr;
        }
      }

      .status {
        margin: 0;
        color: var(--pg-text-2);
      }

      .wrap {
        overflow-wrap: anywhere;
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    if (typeof ResizeObserver !== "undefined") {
      this._ro = new ResizeObserver(() => this._measure());
    }
    this.addEventListener("keydown", this._onKeyDown);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this._ro?.disconnect();
    this._ro = null;
    this.removeEventListener("keydown", this._onKeyDown);
    if (this._raf !== null) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
  }

  protected updated(): void {
    const overlay = this.renderRoot.querySelector(".overlay");
    if (overlay && this._ro) {
      this._ro.observe(overlay);
    }
    this._measure();
    this._paintBand();
  }

  private _measure(): void {
    const overlay = this.renderRoot.querySelector(".overlay") as HTMLElement | null;
    if (overlay) {
      const rect = overlay.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        this._plotW = rect.width;
        this._plotH = rect.height;
      }
    }
  }

  protected willUpdate(changed: Map<PropertyKey, unknown>): void {
    // A switch to 24 h / 7 d disarms (D-07); arming persists otherwise.
    if (changed.has("rangeS") && !this._drawEnabled) {
      this._armed = false;
    }
  }

  private get _drawEnabled(): boolean {
    return drawEnabled(this.rangeS);
  }

  private get _view(): View {
    return { from: this.viewFrom, to: this.viewTo };
  }

  private _emit(name: string, detail: unknown): void {
    this.dispatchEvent(new CustomEvent(name, { detail, bubbles: true, composed: true }));
  }

  /** Write the band's x/width and the handle offsets imperatively (S9: during a
   *  drag only these change; the series path is not re-rendered). */
  private _paintBand(): void {
    const overlay = this.renderRoot.querySelector(".overlay") as HTMLElement | null;
    if (overlay === null || !this._drawEnabled) {
      return;
    }
    if (this._dragging) {
      // The in-progress drag band is painted by _paintDrag.
      return;
    }
    const rect = overlay.querySelector(".band-fill") as SVGRectElement | null;
    const startEdge = overlay.querySelector(".band-edge.start") as SVGLineElement | null;
    const endEdge = overlay.querySelector(".band-edge.end") as SVGLineElement | null;
    if (rect === null || startEdge === null || endEdge === null) {
      return;
    }
    // A null draft (or an edge without an instant) gives null geometry: the band,
    // both dashed edges and the handle offsets then reset to zero, so a cleared
    // selection leaves no highlight on the residual chart (G-2).
    const g = bandGeometry(this.draft, this._plotW, this._view);
    const sx = g ? g.startX : 0;
    const ex = g ? g.endX : 0;
    rect.setAttribute("x", String(g ? g.x : 0));
    rect.setAttribute("width", String(g ? g.w : 0));
    startEdge.setAttribute("x1", String(sx));
    startEdge.setAttribute("x2", String(sx));
    endEdge.setAttribute("x1", String(ex));
    endEdge.setAttribute("x2", String(ex));
    overlay.style.setProperty("--pg-hs-x", `${sx}px`);
    overlay.style.setProperty("--pg-he-x", `${ex}px`);
  }

  private _paintDrag(x0: number, x1: number): void {
    const overlay = this.renderRoot.querySelector(".overlay") as HTMLElement | null;
    if (overlay === null) {
      return;
    }
    const open = Math.max(0, Math.min(this._plotW, x0));
    const close = Math.max(0, Math.min(this._plotW, x1));
    const x = Math.min(open, close);
    const w = Math.abs(close - open);
    const rect = overlay.querySelector(".band-fill") as SVGRectElement | null;
    const sEdge = overlay.querySelector(".band-edge.start") as SVGLineElement | null;
    const eEdge = overlay.querySelector(".band-edge.end") as SVGLineElement | null;
    rect?.setAttribute("x", String(x));
    rect?.setAttribute("width", String(w));
    sEdge?.setAttribute("x1", String(open));
    sEdge?.setAttribute("x2", String(open));
    eEdge?.setAttribute("x1", String(close));
    eEdge?.setAttribute("x2", String(close));
  }

  private _onToggleArm = (): void => {
    this._armed = !this._armed;
    this._emit("pg-arm", this._armed);
  };

  private _onDrawPointerDown = (event: PointerEvent): void => {
    if (this.disabled) {
      return;
    }
    if (event.pointerType === "touch" && !this._armed) {
      // Disarmed touch: the page scrolls; the layer ignores the gesture.
      return;
    }
    const layer = event.currentTarget as HTMLElement;
    layer.setPointerCapture(event.pointerId);
    const rect = layer.getBoundingClientRect();
    this._dragging = true;
    this._downX = event.clientX - rect.left;
    this._downY = event.clientY - rect.top;
    this._dragStartX = this._downX;
    this._dragToX = this._downX;
  };

  private _onDrawPointerMove = (event: PointerEvent): void => {
    if (!this._dragging) {
      return;
    }
    const layer = event.currentTarget as HTMLElement;
    const rect = layer.getBoundingClientRect();
    this._dragToX = event.clientX - rect.left;
    if (this._raf === null) {
      this._raf = requestAnimationFrame(() => {
        this._raf = null;
        this._paintDrag(this._dragStartX, this._dragToX);
      });
    }
  };

  private _finishDrag = (event: PointerEvent, cancelled: boolean): void => {
    if (!this._dragging) {
      return;
    }
    this._dragging = false;
    const layer = event.currentTarget as HTMLElement;
    try {
      layer.releasePointerCapture(event.pointerId);
    } catch {
      /* already released */
    }
    if (this._raf !== null) {
      cancelAnimationFrame(this._raf);
      this._raf = null;
    }
    if (cancelled) {
      // pointercancel: the browser took the gesture (a scroll); discard it and
      // restore the previous draft (UI-SPEC S10 Pointer handling).
      this.requestUpdate();
      return;
    }
    if (event.pointerType !== "touch") {
      // A mouse click that is not a drag leaves the draft as it was.
    }
    const draft = draftFromDrag(this._dragStartX, this._dragToX, this._plotW, this._view);
    if (draft === null) {
      // A tap: at 1 h / 6 h with no draft it is too short (polite status).
      if (this.draft === null) {
        this._tooShort = true;
      }
      this.requestUpdate();
      return;
    }
    this._tooShort = false;
    // A finished draft disarms (UI-SPEC S10).
    this._armed = false;
    this._emit("pg-draft", draft);
  };

  private _tooShort = false;

  private _onDrawPointerUp = (event: PointerEvent): void => {
    this._finishDrag(event, false);
  };

  private _onDrawPointerCancel = (event: PointerEvent): void => {
    this._finishDrag(event, true);
  };

  private _onHandleKey = (which: "start" | "end", event: KeyboardEvent): void => {
    if (this.draft === null) {
      return;
    }
    const next = handleKey(
      event.key,
      event.shiftKey,
      which,
      this.draft,
      this._view,
    );
    if (next !== this.draft) {
      event.preventDefault();
      this._emit("pg-draft", next);
    }
  };

  /** Start a handle drag (Pointer Events, S10). A rendered 44 px handle is its
   *  own explicit grab control carrying `touch-action: none`, so a pointer, pen
   *  OR touch drag on it moves that edge without the whole-plot arm toggle
   *  (the toggle stays scoped to the draw layer). No emit on pointerdown: a tap
   *  on a handle changes nothing. The default focus behaviour is kept, so the
   *  button still focuses for the keyboard path. */
  private _onHandlePointerDown = (which: "start" | "end", event: PointerEvent): void => {
    if (this.disabled || this.draft === null) {
      return;
    }
    const edgeMs = which === "start" ? this.draft.start.ms : this.draft.end.ms;
    if (edgeMs === null) {
      return;
    }
    const overlay = this.renderRoot.querySelector(".overlay") as HTMLElement | null;
    if (overlay === null) {
      return;
    }
    const rect = overlay.getBoundingClientRect();
    // The edge follows the pointer without jumping to the grab point.
    this._handleGrabDx =
      event.clientX - rect.left - msToPx(edgeMs, this._plotW, this._view);
    (event.currentTarget as HTMLElement).setPointerCapture(event.pointerId);
    this._handleWhich = which;
    this._handleStartDraft = this.draft;
  };

  private _onHandlePointerMove = (event: PointerEvent): void => {
    if (this._handleWhich === null || this.draft === null) {
      return;
    }
    const overlay = this.renderRoot.querySelector(".overlay") as HTMLElement | null;
    if (overlay === null) {
      return;
    }
    const rect = overlay.getBoundingClientRect();
    const pointerX = event.clientX - rect.left;
    const next = handleDrag(
      this.draft,
      this._handleWhich,
      pointerX - this._handleGrabDx,
      this._plotW,
      this._view,
    );
    // Only a changed edge emits; a sub-30 s move changes no ms, so nothing is
    // emitted until a grid boundary is crossed (the keyboard's 30 s precision).
    if (next.start.ms !== this.draft.start.ms || next.end.ms !== this.draft.end.ms) {
      this._emit("pg-draft", next);
    }
  };

  private _onHandlePointerUp = (event: PointerEvent): void => {
    if (this._handleWhich === null) {
      return;
    }
    try {
      (event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId);
    } catch {
      /* already released */
    }
    this._handleWhich = null;
    this._handleStartDraft = null;
  };

  private _onHandlePointerCancel = (event: PointerEvent): void => {
    if (this._handleWhich === null) {
      return;
    }
    try {
      (event.currentTarget as HTMLElement).releasePointerCapture(event.pointerId);
    } catch {
      /* already released */
    }
    const restore = this._handleStartDraft;
    this._handleWhich = null;
    this._handleStartDraft = null;
    if (restore !== null) {
      // The OS took the gesture: restore the draft captured at pointerdown (S10).
      this._emit("pg-draft", restore);
    }
  };

  private _onInputChange = (which: "start" | "end", event: Event): void => {
    const base: Draft =
      this.draft ?? { start: { ms: null, typed: null }, end: { ms: null, typed: null } };
    const value = (event.target as HTMLInputElement).value;
    const edge = typedEdge(value, this.tz);
    // A change moves only its own edge; the other edge and input are untouched.
    const next: Draft =
      which === "start"
        ? { start: edge, end: base.end }
        : { start: base.start, end: edge };
    // A typed time outside the visible range pans the chart (same range).
    const pan = panFor(next, this._view);
    if (pan !== null) {
      this._emit("pg-pan", pan);
    }
    this._emit("pg-draft", next);
  };

  private _onClear = (): void => {
    this._tooShort = false;
    this._emit("pg-draft", null);
  };

  /** Which inputs a refused preview marks `aria-invalid` (UI-SPEC S10 error):
   *  an ambiguous/nonexistent local time marks the typed edge alone (start or
   *  end — a dragged edge cannot carry a bad typed time), any other window
   *  refusal marks both. */
  private get _invalidEdges(): { start: boolean; end: boolean } {
    const code = this.previewErrorCode;
    if (code === null) {
      return { start: false, end: false };
    }
    if (code === "ambiguous_local_time" || code === "nonexistent_local_time") {
      const startTyped = (this.draft?.start.typed ?? null) !== null;
      const endTyped = (this.draft?.end.typed ?? null) !== null;
      if (startTyped !== endTyped) {
        // Exactly one edge was typed: it alone can carry the ambiguous or
        // nonexistent local time, so it alone is marked (review !26).
        return { start: startTyped, end: endTyped };
      }
    }
    return { start: true, end: true };
  }

  /** The Preview press (S10): the ONLY handler that emits `pg-preview`. */
  private _onPreview = (): void => {
    if (this.previewReason !== null || this.previewPending || this.disabled) {
      return;
    }
    this._emit("pg-preview", undefined);
  };

  private _onKeyDown = (event: KeyboardEvent): void => {
    if (event.key === "Escape" && this._armed) {
      this._armed = false;
      event.stopPropagation();
    }
  };

  private _overlay() {
    const draft = this.draft;
    const startMs = draft?.start.ms ?? null;
    const endMs = draft?.end.ms ?? null;
    const sd = startMs === null ? null : msToPx(startMs, this._plotW, this._view);
    const ed = endMs === null ? null : msToPx(endMs, this._plotW, this._view);
    const hidden = this.swapping;
    return html`<div
      class="overlay ${this.wide ? "wide" : "short"}"
      ?hidden=${hidden}
      aria-hidden=${hidden ? "true" : nothing}
    >
      <svg class="band-svg" preserveAspectRatio="none" aria-hidden="true">
        <rect class="band-fill" x="0" y="0" width="0" height="100%"></rect>
        <line class="band-edge start" x1="0" y1="0" x2="0" y2="100%"></line>
        <line class="band-edge end" x1="0" y1="0" x2="0" y2="100%"></line>
        ${this._armed
          ? svg`<rect class="armed-outline" x="0" y="0" width="100%" height="100%"></rect>`
          : nothing}
      </svg>
      <div
        class="draw-layer"
        data-armed=${this._armed ? "true" : "false"}
        aria-hidden=${sd === null && ed === null ? "true" : nothing}
        @pointerdown=${this._onDrawPointerDown}
        @pointermove=${this._onDrawPointerMove}
        @pointerup=${this._onDrawPointerUp}
        @pointercancel=${this._onDrawPointerCancel}
      ></div>
      ${sd !== null
        ? html`<button
            class="handle start"
            type="button"
            role="slider"
            tabindex="0"
            aria-label=${t(this.lang ?? "en", "win.handle_start")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${startMs ?? this.viewFrom}
            aria-valuetext=${formatClockSec(startMs, this.tz) ?? ""}
            @keydown=${(e: KeyboardEvent) => this._onHandleKey("start", e)}
            @pointerdown=${(e: PointerEvent) => this._onHandlePointerDown("start", e)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`
        : nothing}
      ${ed !== null
        ? html`<button
            class="handle end"
            type="button"
            role="slider"
            tabindex="0"
            aria-label=${t(this.lang ?? "en", "win.handle_end")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${endMs ?? this.viewTo}
            aria-valuetext=${formatClockSec(endMs, this.tz) ?? ""}
            @keydown=${(e: KeyboardEvent) => this._onHandleKey("end", e)}
            @pointerdown=${(e: PointerEvent) => this._onHandlePointerDown("end", e)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`
        : nothing}
    </div>`;
  }

  private _status(lang: Lang) {
    const draft = this.draft;
    const span = draft === null ? null : spanMs(draft);
    if (draft === null || span === null) {
      if (this._tooShort) {
        return html`<p class="status pg-label" role="status">
          ${t(lang, "win.too_short_drag")}
        </p>`;
      }
      return html`<p class="status pg-label" role="status">
        ${t(lang, "win.status_none")}
      </p>`;
    }
    const from = formatClockSec(draft.start.ms, this.tz) ?? "";
    const to = formatClockSec(draft.end.ms, this.tz) ?? "";
    const duration = formatDuration(span === null ? null : span / 1000) ?? "";
    return html`<p class="status pg-label wrap" role="status">
        ${t(lang, "win.status_set", { from, to, duration })}
      </p>
      <p class="pg-label">${t(lang, "win.span", { duration })}</p>`;
  }

  private _inputs(lang: Lang) {
    const draft = this.draft;
    const startVal =
      draft === null
        ? ""
        : (draft.start.typed ?? inputValueSec(draft.start.ms, this.tz) ?? "");
    const endVal =
      draft === null
        ? ""
        : (draft.end.typed ?? inputValueSec(draft.end.ms, this.tz) ?? "");
    const invalid = this._invalidEdges;
    return html`<div class="inputs">
      <label class="field-row">
        <span class="pg-label">${t(lang, "win.start")}</span>
        <input
          type="datetime-local"
          step="30"
          .value=${startVal}
          ?disabled=${this.disabled}
          aria-invalid=${invalid.start ? "true" : nothing}
          @change=${(e: Event) => this._onInputChange("start", e)}
        />
      </label>
      <label class="field-row">
        <span class="pg-label">${t(lang, "win.end")}</span>
        <input
          type="datetime-local"
          step="30"
          .value=${endVal}
          ?disabled=${this.disabled}
          aria-invalid=${invalid.end ? "true" : nothing}
          @change=${(e: Event) => this._onInputChange("end", e)}
        />
      </label>
    </div>
    <p class="field-hint pg-label">${t(lang, "win.tz", { tz: this.tz })}</p>`;
  }

  private _actions(lang: Lang) {
    const reason = this.previewReason;
    return html`${this.previewError !== null
        ? html`<p class="alert pg-body" role="alert">${this.previewError}</p>`
        : nothing}
      <div class="row">
        <button
          class="preview"
          type="button"
          aria-disabled=${reason !== null ? "true" : "false"}
          aria-describedby=${reason !== null ? "pg-preview-reason" : nothing}
          @click=${this._onPreview}
        >
          ${this.previewPending ? t(lang, "win.preview_pending") : t(lang, "win.preview")}
        </button>
        ${reason !== null
          ? html`<span class="visually-hidden" id="pg-preview-reason">${reason}</span>`
          : nothing}
      </div>`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    if (!this._drawEnabled) {
      return html`<div class="controls">
        <p class="pg-body">${t(lang, "win.zoom_hint")}</p>
      </div>`;
    }
    return html`${this._overlay()}
      <div class="controls">
      <div class="row">
        <button
          class="arm"
          type="button"
          aria-pressed=${this._armed ? "true" : "false"}
          @click=${this._onToggleArm}
        >
          ${this._armed ? t(lang, "win.disarm") : t(lang, "win.arm")}
        </button>
        <pg-button
          variant="text"
          .label=${t(lang, "win.clear")}
          .disabled=${this.disabled || this.draft === null}
          @click=${this._onClear}
        ></pg-button>
      </div>
      ${this._armed
        ? html`<p class="pg-label">${t(lang, "win.armed_hint")}</p>`
        : nothing}
      ${this._status(lang)} ${this._inputs(lang)} ${this._actions(lang)}
    </div>`;
  }
}

if (!customElements.get("pg-window-select")) {
  customElements.define("pg-window-select", PgWindowSelect);
}
