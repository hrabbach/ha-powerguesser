// `pg-live-capture`: the S7 live capture card (UI-SPEC S7, PANEL-04, owner Q2/Q3).
//
// It mirrors the SERVER's capture state, not only what this tab started
// (Pitfall 18): a capture opened on the options flow or the hub entities shows
// here too. A state chip names the state; the body, the buttons and the
// Start/Stop pending labels change with it. There is no ticking counter. It
// emits `pg-start`, `pg-stop`, `pg-cancel` and `pg-check`.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatClockSec } from "../lib/format.ts";
import { failedKey } from "../lib/capture-view.ts";
import type { CaptureOpen } from "../lib/api.ts";
import "./pg-button.ts";
import "./pg-chip.ts";

export class PgLiveCapture extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    state: { type: String },
    reasonCode: { type: String },
    open: { attribute: false },
    maxOpenMin: { type: Number },
    pending: { type: String },
    disabled: { type: Boolean },
    canStart: { type: Boolean },
    errorText: { type: String },
  };

  declare lang: Lang;
  declare tz: string;
  declare state: string | null;
  declare reasonCode: string | null;
  declare open: CaptureOpen | null;
  declare maxOpenMin: number;
  declare pending: "start" | "stop" | null;
  declare disabled: boolean;
  declare canStart: boolean;
  declare errorText: string | null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      h3 {
        margin: 0 0 16px;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 16px;
      }

      .body {
        margin: 12px 0 0;
      }

      .alert {
        margin: 12px 0 0;
        color: var(--pg-danger);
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

  private _emit(name: string): void {
    this.dispatchEvent(new CustomEvent(name, { bubbles: true, composed: true }));
  }

  /** The chip's state word key, or null for idle. */
  private _stateLabel(lang: Lang): string | null {
    switch (this.state) {
      case "recording":
        return t(lang, "cap.live.state.recording");
      case "resolving":
        return t(lang, "cap.live.state.resolving");
      case "done":
        return t(lang, "cap.live.state.done");
      case "failed":
        return t(lang, "cap.live.state.failed");
      case "cancelled":
        return t(lang, "cap.live.state.cancelled");
      case "interrupted":
        return t(lang, "cap.live.state.interrupted");
      default:
        return null;
    }
  }

  private _startButton(lang: Lang, label: string) {
    const text = this.pending === "start" ? t(lang, "cap.start_pending") : label;
    return html`<pg-button
      variant="filled"
      .label=${text}
      .disabled=${this.disabled || this.pending !== null || !this.canStart}
      @click=${() => this._emit("pg-start")}
    ></pg-button>`;
  }

  private _renderIdle(lang: Lang) {
    return html`
      <p class="body pg-body">${t(lang, "cap.live.idle")}</p>
      <div class="row">${this._startButton(lang, t(lang, "cap.start"))}</div>
    `;
  }

  private _renderRecording(lang: Lang) {
    const started = formatClockSec(this.open?.started_ms ?? null, this.tz);
    const name = this.open?.target?.name ?? t(lang, "candidate.unnamed");
    const stopText =
      this.pending === "stop" ? t(lang, "cap.stop_pending") : t(lang, "cap.stop");
    return html`
      <p class="body pg-body">
        ${t(lang, "cap.live.recording", {
          time: started ?? t(lang, "common.na"),
          min: this.maxOpenMin,
        })}
      </p>
      <p class="body pg-label">${t(lang, "cap.live.target_for", { name })}</p>
      <div class="row">
        <pg-button
          variant="filled"
          .label=${stopText}
          .disabled=${this.disabled || this.pending !== null}
          @click=${() => this._emit("pg-stop")}
        ></pg-button>
        <pg-button
          variant="text"
          .label=${t(lang, "cap.cancel")}
          .disabled=${this.disabled || this.pending !== null}
          @click=${() => this._emit("pg-cancel")}
        ></pg-button>
      </div>
    `;
  }

  private _renderResolving(lang: Lang) {
    return html`
      <p class="body pg-body">${t(lang, "cap.live.settling")}</p>
      <div class="row">
        <pg-button
          variant="text"
          .label=${t(lang, "evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${() => this._emit("pg-check")}
        ></pg-button>
      </div>
    `;
  }

  private _renderFailed(lang: Lang) {
    const key = failedKey(this.reasonCode);
    const text = t(lang, key, { code: this.reasonCode ?? "unknown" });
    return html`
      <p class="body pg-body">${text}</p>
      <div class="row">${this._startButton(lang, t(lang, "cap.start"))}</div>
    `;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const state = this.state ?? "idle";
    const chip = this._stateLabel(lang);
    let body;
    if (state === "recording") {
      body = this._renderRecording(lang);
    } else if (state === "resolving") {
      body = this._renderResolving(lang);
    } else if (state === "failed" || state === "cancelled" || state === "interrupted") {
      body = this._renderFailed(lang);
    } else {
      body = this._renderIdle(lang);
    }
    return html`<section class="card">
      <h3 class="pg-heading">${t(lang, "cap.live.heading")}</h3>
      ${chip !== null ? html`<pg-chip .label=${chip}></pg-chip>` : nothing}
      ${body}
      ${this.errorText !== null
        ? html`<p class="alert pg-body" role="alert">${this.errorText}</p>`
        : nothing}
      <p class="visually-hidden" role="status"></p>
    </section>`;
  }
}

if (!customElements.get("pg-live-capture")) {
  customElements.define("pg-live-capture", PgLiveCapture);
}
