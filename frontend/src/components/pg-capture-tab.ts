// `pg-capture-tab`: the Capture tab body (UI-SPEC Body layout 123-141, D-14).
//
// Presentational: the root owns the capture-state read and the actions, and
// passes them in. The layout is the S6 target card, the S7 live capture card and
// the S8 live result on the left (360 px), and the S9 residual chart with the
// S10 window selection and the S8 preview result on the right (1 fr) at 840 px
// and wider; a single column below 840 px. Every string comes from the tables
// (D-07). All events (pg-target, pg-start, ... pg-preview, pg-create,
// pg-open-review) bubble through composed, so the root listens without a bridge.
import { LitElement, css, html } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import type {
  CaptureOpen,
  CaptureTargets,
  CaptureTraceAnswer,
  CaptureView,
  PreviewView,
  ResidualAnswer,
} from "../lib/api.ts";
import type { ChosenTarget } from "../lib/capture-view.ts";
import type { Draft } from "../lib/window-select.ts";
import "./pg-capture-target.ts";
import "./pg-live-capture.ts";
import "./pg-capture-result.ts";
import "./pg-residual-chart.ts";

export class PgCaptureTab extends LitElement {
  static properties = {
    lang: { type: String },
    tz: { type: String },
    wide: { type: Boolean },
    targets: { attribute: false },
    targetsLoading: { type: Boolean },
    targetsError: { type: String },
    open: { attribute: false },
    latest: { attribute: false },
    trace: { attribute: false },
    traceLoading: { type: Boolean },
    state: { type: String },
    reasonCode: { type: String },
    maxOpenMin: { type: Number },
    target: { attribute: false },
    name: { type: String },
    targetGone: { type: Boolean },
    pending: { type: String },
    canStart: { type: Boolean },
    errorText: { type: String },
    disabled: { type: Boolean },
    rangeS: { type: Number },
    residual: { attribute: false },
    residualLoading: { type: Boolean },
    residualError: { type: String },
    draft: { attribute: false },
    preview: { attribute: false },
    previewLoading: { type: Boolean },
    previewError: { type: String },
    previewErrorCode: { type: String },
    previewReason: { type: String },
    stale: { type: Boolean },
    creating: { type: Boolean },
    createError: { type: String },
    saved: { attribute: false },
    resnap: { type: Boolean },
    createReady: { type: Boolean },
  };

  declare lang: Lang;
  declare tz: string;
  declare wide: boolean;
  declare targets: CaptureTargets | null;
  declare targetsLoading: boolean;
  declare targetsError: string | null;
  declare open: CaptureOpen | null;
  declare latest: CaptureView | null;
  declare trace: CaptureTraceAnswer | null;
  declare traceLoading: boolean;
  declare state: string | null;
  declare reasonCode: string | null;
  declare maxOpenMin: number;
  declare target: ChosenTarget | null;
  declare name: string;
  declare targetGone: boolean;
  declare pending: "start" | "stop" | null;
  declare canStart: boolean;
  declare errorText: string | null;
  declare disabled: boolean;
  declare rangeS: number;
  declare residual: ResidualAnswer | null;
  declare residualLoading: boolean;
  declare residualError: string | null;
  declare draft: Draft | null;
  declare preview: PreviewView | null;
  declare previewLoading: boolean;
  declare previewError: string | null;
  declare previewErrorCode: string | null;
  declare previewReason: string | null;
  declare stale: boolean;
  declare creating: boolean;
  declare createError: string | null;
  declare saved: { name: string | null } | null;
  declare resnap: boolean;
  declare createReady: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
      }

      /* The left pane is its own 360 px inline-size container, so the cards
         inside it pad at 16 px, not the 24 px a whole-tab host would give. */
      .left {
        container-type: inline-size;
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      @container (min-width: 840px) {
        .panes {
          display: grid;
          grid-template-columns: 360px minmax(0, 1fr);
          gap: 24px;
          align-items: start;
        }
      }

      .right {
        container-type: inline-size;
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .tab-body {
        margin-top: 32px;
      }
    `,
  ];

  protected render() {
    const lang = this.lang ?? "en";
    return html`<div class="panes">
      <div class="left">
        <pg-capture-target
          .lang=${lang}
          .targets=${this.targets}
          .loading=${this.targetsLoading}
          .error=${this.targetsError}
          .target=${this.target}
          .name=${this.name}
          .targetGone=${this.targetGone}
          .disabled=${this.disabled}
        ></pg-capture-target>
        <pg-live-capture
          .lang=${lang}
          .tz=${this.tz}
          .state=${this.state}
          .reasonCode=${this.reasonCode}
          .open=${this.open}
          .maxOpenMin=${this.maxOpenMin}
          .pending=${this.pending}
          .disabled=${this.disabled}
          .canStart=${this.canStart}
          .errorText=${this.errorText}
        ></pg-live-capture>
        <pg-capture-result
          mode="live"
          .lang=${lang}
          .tz=${this.tz}
          .view=${this.latest}
          .trace=${this.trace}
          .traceLoading=${this.traceLoading}
          .wide=${this.wide}
          .disabled=${this.disabled}
        ></pg-capture-result>
      </div>
      <div class="right">
        <pg-residual-chart
          .lang=${lang}
          .tz=${this.tz}
          .rangeS=${this.rangeS}
          .answer=${this.residual}
          .loading=${this.residualLoading}
          .error=${this.residualError}
          .draft=${this.draft}
          .snapped=${this.preview}
          .previewReason=${this.previewReason}
          .previewPending=${this.previewLoading}
          .previewError=${this.previewError}
          .previewErrorCode=${this.previewErrorCode}
        ></pg-residual-chart>
        <pg-capture-result
          mode="preview"
          .lang=${lang}
          .tz=${this.tz}
          .wide=${this.wide}
          .preview=${this.preview}
          .previewLoading=${this.previewLoading}
          .stale=${this.stale}
          .creating=${this.creating}
          .createError=${this.createError}
          .saved=${this.saved}
          .resnap=${this.resnap}
          .createReady=${this.createReady}
        ></pg-capture-result>
      </div>
    </div>`;
  }
}

if (!customElements.get("pg-capture-tab")) {
  customElements.define("pg-capture-tab", PgCaptureTab);
}
