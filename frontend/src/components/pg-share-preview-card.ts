// `pg-share-preview-card`: the Share tab's File preview card (Phase 16; SHARE-04;
// D-01, D-04, D-05, D-08, D-09, D-15, D-16; UI-SPEC S35-S39 and State machine).
//
// One card holding, top to bottom: the heading and body (a), the build action
// with its status line (b), the contents table with its size note (c), the hour
// and window notices (d), the compressed total with the SHA-256 and Copy (e),
// the stale notice that replaces (e) (f), and the Download action (g). Every
// state comes from the pure rules of `lib/share-view.ts` (`shareViewState`,
// `buildButton`, `downloadReason`); this element decides nothing the server did
// not say. Presentational: the root owns the read, the build, the download and
// the toasts, and answers the bubbling, composed events `pg-share-build`,
// `pg-share-download` and `pg-share-copied` ({ok}). The Copy SHA-256 logic lives
// here (clipboard first, then a Range selection plus the legacy copy command,
// else the value is left selected and `ok: false` is emitted) because it needs
// the SHA element. Names and numbers are text bindings only (T-16-09); the hour
// and window notices carry no dismiss control (T-16-41).
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang, type PluralBase } from "../lib/i18n.ts";
import { formatBytes } from "../lib/format.ts";
import {
  buildButton,
  downloadReason,
  exportFileName,
  shaGroups,
  shareViewState,
  sectionLabelKey,
  staleReasonKey,
  type SettledShareView,
} from "../lib/share-view.ts";
import type { ShareBuild, ShareSection, ShareState } from "../lib/api.ts";
import type { StringKey } from "../i18n/en.ts";
import "./pg-button.ts";
import "./pg-notice.ts";

/** A finite number, as a type guard: a missing figure is never printed as 0. */
function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** `{n} runs` through the plural family with grouped digits (UI-SPEC S36: large
 *  counts print grouped digits, a comma in English and a period in German). */
function pluralCount(lang: Lang, base: PluralBase, n: number): string {
  const category = new Intl.PluralRules(lang).select(n);
  const key = `${base}.${category === "one" ? "one" : "other"}` as StringKey;
  return t(lang, key, { n: new Intl.NumberFormat(lang).format(n) });
}

export class PgSharePreviewCard extends LitElement {
  static properties = {
    lang: { type: String },
    // The share read model, or null before the first read.
    state: { attribute: false },
    // "building" while a build is pressed or running, "done" once it finished,
    // null with no build and no job.
    statusLine: { type: String },
    // A download is in flight: the label reads Preparing download…
    downloadPending: { type: Boolean },
    // Offline: every control stays focusable but reads aria-disabled.
    offline: { type: Boolean },
  };

  declare lang: Lang;
  declare state: ShareState | null;
  declare statusLine: "building" | "done" | null;
  declare downloadPending: boolean;
  declare offline: boolean;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The card's own content box is the second container, so the CW >= 540
         rules below measure the width the content really has (host width minus
         the padding), as the UI-SPEC layout table does. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .heading,
      .sub-heading,
      .body,
      .note,
      .status,
      .size-note {
        margin: 0;
      }

      .size-note,
      .note,
      .status {
        color: var(--pg-text-2);
      }

      /* Build row: the button auto width and left-aligned, the status line
         beside it from 600 px card width and under it below. */
      .build-row {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
      }

      @container card (min-width: 600px) {
        .build-row {
          flex-direction: row;
          align-items: center;
        }
      }

      .action {
        display: block;
        width: fit-content;
        max-width: 100%;
      }

      /* Full width below 600 px card width. pg-button's host is a block but its
         inner button shrink-wraps, so the host becomes a column flex box and the
         inner button stretches with it. */
      @container card (max-width: 599px) {
        .action {
          display: flex;
          flex-direction: column;
          width: 100%;
        }
      }

      /* Contents table: one grid, rows on a subgrid so the Entries and Size
         columns line up; below CW 540 each row is a two-line block. */
      .table {
        display: grid;
        grid-template-columns: minmax(0, 1fr) auto auto;
        column-gap: 16px;
        min-width: 0;
        font-variant-numeric: tabular-nums;
      }

      .thead,
      .trow {
        display: grid;
        grid-template-columns: subgrid;
        grid-column: 1 / -1;
        padding-block: 8px;
        border-bottom: 1px solid var(--pg-divider);
        overflow-wrap: anywhere;
      }

      .thead {
        color: var(--pg-text-2);
      }

      .cell {
        min-width: 0;
      }

      .sec {
        color: var(--pg-text);
      }

      .size {
        text-align: end;
      }

      .stale-fig .cnt,
      .stale-fig .size {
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

      @container content (max-width: 539px) {
        .table {
          display: block;
        }

        .thead {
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

        .trow {
          display: block;
          padding-block: 8px;
        }

        .trow .sec {
          display: block;
          margin-bottom: 8px;
          font-weight: 500;
        }

        .trow .cnt,
        .trow .size {
          display: inline;
          font-size: 12px;
          color: var(--pg-text-2);
        }

        .trow .cnt::after {
          content: " · ";
          white-space: pre;
        }
      }

      .notices {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .stale-title,
      .stale-line {
        display: block;
      }

      .stale-title {
        font-weight: 500;
      }

      /* Total and SHA-256: term above value (4 px), 8 px between entries, two
         columns from CW 540. */
      .totals {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 8px;
        margin: 0;
      }

      @container content (min-width: 540px) {
        .totals {
          grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
          column-gap: 16px;
        }
      }

      .totals dt {
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      .totals dd {
        margin: 4px 0 0;
        overflow-wrap: anywhere;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      /* The one declared non-HA font: the SHA-256 (UI-SPEC Typography). Body
         size and weight, eight groups of eight that wrap at the group
         boundaries (inline-block gives each group a break opportunity without a
         whitespace character, so selection and copy stay 64 characters). */
      .sha {
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
        user-select: all;
      }

      .sha-group {
        display: inline-block;
        margin-inline-end: 8px;
      }

      .sha-block {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
      }

      .download {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
      }
    `,
  ];

  private _emit(name: string, detail?: unknown): void {
    this.dispatchEvent(
      new CustomEvent(name, { detail, bubbles: true, composed: true }),
    );
  }

  /** The state the build was in before a press: the fill of the building button
   *  stays the one of that state (UI-SPEC S35, the variant does not repaint). */
  private _settled(state: ShareState): SettledShareView {
    if (state.build === null) {
      return "none";
    }
    return state.stale === null ? "ready" : "stale";
  }

  private _onBuild = (): void => {
    if (this.offline || this._building()) {
      return;
    }
    this._emit("pg-share-build");
  };

  private _onDownload = (): void => {
    if (this.offline || this.downloadPending || this._building()) {
      return;
    }
    const state = this.state;
    if (
      !state ||
      state.build === null ||
      shareViewState(state) !== "ready"
    ) {
      return;
    }
    this._emit("pg-share-download");
  };

  private _building(): boolean {
    const state = this.state;
    if (!state) {
      return false;
    }
    return shareViewState(state) === "building" || this.statusLine === "building";
  }

  /** Focus the Build button (UI-SPEC focus table: the same button after a
   *  build, `Rebuild preview` after a pruned download). */
  focusBuild(): void {
    const host = this.renderRoot.querySelector(
      "pg-button.build",
    ) as HTMLElement | null;
    const button = host?.shadowRoot?.querySelector("button") ?? host;
    (button as HTMLElement | null)?.focus();
  }

  /** Copy the SHA-256: the clipboard first; when it is unavailable (plain http
   *  on the LAN) or rejects, select the value and use the legacy copy command;
   *  else leave it selected and report failure (UI-SPEC S37). */
  private _onCopy = async (): Promise<void> => {
    const sha = this.state?.build?.build_id;
    if (this.offline || !sha) {
      return;
    }
    let ok = false;
    const clipboard = typeof navigator === "undefined" ? undefined : navigator.clipboard;
    if (clipboard && typeof clipboard.writeText === "function") {
      try {
        await clipboard.writeText(sha);
        ok = true;
      } catch {
        ok = false;
      }
    }
    if (!ok) {
      ok = this._copyBySelection();
    }
    this._emit("pg-share-copied", { ok });
  };

  /** Select the SHA text with a Range over the value element (a Range, not the
   *  select-all-children helper, whose behaviour inside a shadow tree is the
   *  review's concern) and run the legacy copy command. The text stays selected
   *  either way, so a failed copy can be finished by hand. */
  private _copyBySelection(): boolean {
    const el = this.renderRoot.querySelector(".sha");
    if (!el) {
      return false;
    }
    const selection = window.getSelection();
    if (!selection) {
      return false;
    }
    const range = document.createRange();
    range.selectNodeContents(el);
    selection.removeAllRanges();
    selection.addRange(range);
    try {
      return document.execCommand("copy");
    } catch {
      return false;
    }
  }

  /** The Entries cell of one section: plural count strings, `common.na` for a
   *  missing figure (never 0, UI-SPEC S36 partial). */
  private _count(lang: Lang, section: ShareSection): string {
    const na = t(lang, "common.na");
    const counts = section.counts ?? {};
    switch (section.id) {
      case "signatures": {
        const parts: string[] = [];
        if (isCount(counts.devices)) {
          parts.push(pluralCount(lang, "share.count.devices", counts.devices));
        }
        if (isCount(counts.candidates)) {
          parts.push(
            pluralCount(lang, "share.count.candidates", counts.candidates),
          );
        }
        return parts.length > 0 ? parts.join(", ") : na;
      }
      case "traces":
        return isCount(counts.n)
          ? pluralCount(lang, "share.count.runs", counts.n)
          : na;
      case "validation":
        return isCount(counts.n)
          ? pluralCount(lang, "share.count.results", counts.n)
          : na;
      case "window":
        return isCount(counts.n)
          ? pluralCount(lang, "share.count.values", counts.n)
          : na;
      default:
        return isCount(counts.n)
          ? new Intl.NumberFormat(lang).format(counts.n)
          : na;
    }
  }

  private _label(lang: Lang, section: ShareSection): string {
    const key = sectionLabelKey(section.id);
    return key === "share.sec.unknown"
      ? t(lang, key, { id: section.id })
      : t(lang, key);
  }

  private _table(lang: Lang, build: ShareBuild, stale: boolean) {
    const sections = build.sections ?? [];
    return html`<div class="group">
      <h4 class="sub-heading pg-heading">${t(lang, "share.table.heading")}</h4>
      <div
        class="table ${stale ? "stale-fig" : ""}"
        role="table"
        aria-describedby=${stale ? "stale-notice" : nothing}
      >
        <div class="thead pg-term" role="row">
          <span class="cell" role="columnheader">${t(lang, "share.col.section")}</span>
          <span class="cell" role="columnheader">${t(lang, "share.col.count")}</span>
          <span class="cell size" role="columnheader">${t(lang, "share.col.size")}</span>
        </div>
        ${sections.map(
          (section) => html`<div class="trow pg-body" role="row">
            <span class="cell sec" role="cell">${this._label(lang, section)}</span>
            <span class="cell cnt" role="cell">${this._count(lang, section)}</span>
            <span class="cell size" role="cell">${formatBytes(lang, section.bytes)}</span>
          </div>`,
        )}
      </div>
      <p class="size-note pg-label">${t(lang, "share.size_note")}</p>
    </div>`;
  }

  private _shaBlock(lang: Lang, state: ShareState, build: ShareBuild) {
    const total = t(lang, "share.total_value", {
      size: formatBytes(lang, build.total_bytes),
      limit: formatBytes(lang, state.limit_bytes),
    });
    return html`<div class="sha-block">
      <dl class="totals">
        <div>
          <dt class="pg-term">${t(lang, "share.total")}</dt>
          <dd class="pg-body">${total}</dd>
        </div>
        <div>
          <dt class="pg-term">${t(lang, "share.sha")}</dt>
          <dd class="sha">${shaGroups(build.build_id).map((group) => html`<span class="sha-group">${group}</span>`)}</dd>
        </div>
      </dl>
      <pg-button
        variant="text"
        .label=${t(lang, "share.sha.copy")}
        .disabled=${this.offline === true}
        @click=${this._onCopy}
      ></pg-button>
    </div>`;
  }

  /** The stale notice (S38): line 1 the title, line 2 the reason sentence and,
   *  because it only renders with a build and so with a table, the figures
   *  sentence. It takes the SHA group's place. */
  private _staleNotice(lang: Lang, state: ShareState) {
    const reason = t(lang, staleReasonKey(state.stale), {
      code: state.stale ?? "",
    });
    const line = `${reason} ${t(lang, "share.stale.figures")}`;
    return html`<pg-notice id="stale-notice"
      ><span class="stale-title">${t(lang, "share.stale.title")}</span
      ><span class="stale-line">${line}</span></pg-notice
    >`;
  }

  protected render() {
    const state = this.state;
    if (!state) {
      return nothing;
    }
    const view = shareViewState(state);
    if (view === "empty") {
      return nothing;
    }
    const lang = this.lang ?? "en";
    const building = this._building();
    const build = state.build;
    const stale = build !== null && state.stale !== null;
    const hasWindow = (build?.sections ?? []).some(
      (section) => section.id === "window",
    );
    const button = building
      ? buildButton("building", build !== null, this._settled(state))
      : buildButton(view, build !== null, null);
    let statusKey: StringKey | null = null;
    if (building) {
      statusKey = "share.build.status";
    } else if (this.statusLine === "done") {
      statusKey = "share.build.done";
    }
    const settledView = building ? "building" : view;
    const reason = downloadReason(settledView, this.downloadPending === true);
    const canDownload =
      !this.offline &&
      !building &&
      !this.downloadPending &&
      view === "ready";

    return html`<section class="card"><div class="content">
      <div class="group">
        <h3 class="heading pg-heading">${t(lang, "share.preview.heading")}</h3>
        <p class="body pg-body">${t(lang, "share.preview.body")}</p>
      </div>
      <div class="build-row">
        <pg-button
          class="action build"
          variant=${button.variant}
          .label=${t(lang, button.key)}
          .disabled=${this.offline === true || building}
          @click=${this._onBuild}
        ></pg-button>
        ${statusKey === null
          ? nothing
          : html`<p class="status pg-label" role="status">${t(lang, statusKey)}</p>`}
      </div>
      ${build === null ? nothing : this._table(lang, build, stale)}
      ${build === null
        ? nothing
        : html`<div class="notices">
            <pg-notice .label=${t(lang, "share.hour_notice")}></pg-notice>
            ${hasWindow
              ? html`<pg-notice .label=${t(lang, "share.window_note")}></pg-notice>`
              : nothing}
          </div>`}
      ${build !== null && !stale ? this._shaBlock(lang, state, build) : nothing}
      ${build !== null && stale ? this._staleNotice(lang, state) : nothing}
      <div class="download">
        <pg-button
          class="action"
          variant="filled"
          .label=${t(lang, this.downloadPending ? "share.dl.pending" : "share.dl.cta")}
          .description=${reason === null ? "" : t(lang, reason)}
          .disabled=${!canDownload}
          @click=${this._onDownload}
        ></pg-button>
        ${view === "ready" && build !== null
          ? html`<p class="note pg-label">${t(lang, "share.dl.note", { file: exportFileName(build.build_id) })}</p>`
          : nothing}
      </div>
    </div></section>`;
  }
}

if (!customElements.get("pg-share-preview-card")) {
  customElements.define("pg-share-preview-card", PgSharePreviewCard);
}
