// `pg-device-detail`: the device detail pane (UI-SPEC S13).
//
// Cards 32 px apart, in order: header, Validation, Drift, Power traces, Evidence.
// Read-only: no accept/retrain/retire/run_validation control. The figures come
// from the live device view (the server's `devices/detail`), never the report's
// confirmed_devices snapshot (D-15). A missing number prints `common.na`; the
// name wraps with `overflow-wrap: anywhere`. Names and text are bindings (D-06)
// and every string comes from the tables (D-07).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatDecimal, formatRange, formatWhen } from "../lib/format.ts";
import { validationChip } from "../lib/devices-view.ts";
import {
  type DeviceDrift,
  type DeviceRow,
  type DeviceValidation,
  type Evidence,
} from "../lib/api.ts";
import "./pg-chip.ts";
import "./pg-drift.ts";
import "./pg-evidence.ts";
import "./pg-traces.ts";

export class PgDeviceDetail extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    device: { attribute: false },
    validation: { attribute: false },
    drift: { attribute: false },
    evidence: { attribute: false },
    checking: { type: Boolean },
    disabled: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare device: DeviceRow;
  declare validation: DeviceValidation;
  declare drift: DeviceDrift;
  declare evidence: Evidence | null;
  declare checking: boolean;
  declare disabled: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      .cards {
        display: flex;
        flex-direction: column;
        gap: 32px;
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

      .name {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .figures {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0 0 8px;
      }

      .heading {
        margin: 0;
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

      .split {
        margin: 8px 0 0;
        color: var(--pg-text-2);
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
    `,
  ];

  private _pct(lang: Lang, value: number | null): string {
    const na = t(lang, "common.na");
    const text = formatDecimal(lang, value, 1);
    return text === null ? na : `${text} %`;
  }

  /** Tell the panel an action button was pressed ("compare"). */
  private _emitAction(action: string): void {
    this.dispatchEvent(
      new CustomEvent("pg-action", {
        detail: action,
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _chips(lang: Lang) {
    const out = [html`<pg-chip .label=${t(lang, validationChip(this.device))}></pg-chip>`];
    if (this.device.drift) {
      out.push(html`<pg-chip .label=${t(lang, "dev.chip.drift")}></pg-chip>`);
    }
    out.push(
      html`<pg-chip
        .label=${t(lang, this.device.kind === "program" ? "kind.program" : "kind.switched")}
      ></pg-chip>`,
    );
    return out;
  }

  private _header(lang: Lang) {
    const na = t(lang, "common.na");
    const chips = this._chips(lang);
    const figures = this.device.unvalidated
      ? html`<p class="figures pg-body">${t(lang, "dev.figure.unvalidated")}</p>`
      : html`<p class="figures pg-body">
          ${t(lang, "dev.figure.validated", {
            pct: formatDecimal(lang, this.device.error_pct, 1) ?? na,
          })}
        </p>`;
    return html`
      <section class="card">
        <h2 class="name pg-display">
          ${this.device.name ?? t(lang, "candidate.unnamed")}
        </h2>
        <div class="chips">${chips}</div>
        ${figures}
        <div class="actions">
          <pg-button
            data-action="compare"
            variant="outlined"
            .label=${t(lang, "action.compare")}
            .disabled=${this.disabled}
            @click=${() => this._emitAction("compare")}
          ></pg-button>
        </div>
      </section>
    `;
  }

  private _validatedRow(lang: Lang, label: string, value: string) {
    return html`<div>
      <dt class="pg-term">${label}</dt>
      <dd class="pg-body">${value}</dd>
    </div>`;
  }

  private _validationCard(lang: Lang) {
    const na = t(lang, "common.na");
    if (this.device.unvalidated) {
      return html`
        <section class="card">
          <div class="head">
            <h3 class="heading pg-heading">${t(lang, "dev.val.heading")}</h3>
          </div>
          <h4 class="pg-heading">${t(lang, "dev.val.unvalidated_heading")}</h4>
          <p class="body pg-body">${t(lang, "dev.val.unvalidated_body")}</p>
          ${typeof this.device.split_pct === "number"
            ? html`<p class="split pg-label">
                ${t(lang, "dev.val.split", {
                  pct: formatDecimal(lang, this.device.split_pct, 1) ?? na,
                })}
              </p>`
            : nothing}
        </section>
      `;
    }
    const v = this.validation;
    const basis =
      this.device.via === "plug_session"
        ? t(lang, "dev.val.basis.plug_session", {
            from: formatWhen(v.session_from_ms, this.tz, lang) ?? na,
            to: formatWhen(v.session_to_ms, this.tz, lang) ?? na,
          })
        : t(lang, "dev.val.basis.class_holdout", {
            peers: v.peers ?? na,
            class: v.class ?? na,
          });
    const holdout =
      this.device.via === "class_holdout"
        ? html`
            ${this._validatedRow(lang, t(lang, "dev.val.nde"), formatDecimal(lang, v.nde, 4) ?? na)}
            ${this._validatedRow(lang, t(lang, "dev.val.mae"), formatDecimal(lang, v.mae_w, 1) === null ? na : `${formatDecimal(lang, v.mae_w, 1)} W`)}
            ${this._validatedRow(lang, t(lang, "dev.val.baseline"), formatDecimal(lang, v.baseline_nde, 4) ?? na)}
            ${this._validatedRow(lang, t(lang, "dev.val.events"), v.n_events === null ? na : String(v.n_events))}
            ${this._validatedRow(lang, t(lang, "dev.val.holdout"), formatRange(v.holdout_start_ms, v.holdout_end_ms, this.tz, lang) ?? na)}
            ${this._validatedRow(lang, t(lang, "dev.val.cutoff"), formatWhen(v.train_cutoff_ms, this.tz, lang) ?? na)}
          `
        : nothing;
    return html`
      <section class="card">
        <div class="head">
          <h3 class="heading pg-heading">${t(lang, "dev.val.heading")}</h3>
        </div>
        <dl class="grid">
          ${this._validatedRow(lang, t(lang, "dev.val.error"), this._pct(lang, this.device.error_pct))}
          ${holdout}
        </dl>
        <p class="basis pg-label">${basis}</p>
      </section>
    `;
  }

  protected render() {
    if (!this.device) {
      return nothing;
    }
    const lang = this.lang ?? "en";
    return html`
      <div class="cards">
        ${this._header(lang)}
        ${this._validationCard(lang)}
        <section class="card">
          <pg-drift .lang=${lang} .tz=${this.tz} .drift=${this.drift}></pg-drift>
        </section>
        <section class="card">
          <pg-traces
            .lang=${lang}
            .tz=${this.tz}
            .kind=${"device"}
            .id=${this.device.uuid}
            .evidence=${this.evidence}
            .disabled=${this.disabled}
          ></pg-traces>
        </section>
        <section class="card">
          <pg-evidence
            .lang=${lang}
            .tz=${this.tz}
            .evidence=${this.evidence}
            .checking=${this.checking}
          ></pg-evidence>
        </section>
      </div>
    `;
  }
}

if (!customElements.get("pg-device-detail")) {
  customElements.define("pg-device-detail", PgDeviceDetail);
}
