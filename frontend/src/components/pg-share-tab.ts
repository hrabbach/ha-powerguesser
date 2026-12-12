// `pg-share-tab`: the Share tab body (Phase 16; SHARE-01..04; D-13, D-15, D-16,
// D-17; UI-SPEC S32 and "Layout and Placement").
//
// Presentational: the root owns the share-state read, the writes, the build and
// the download, and passes them in; this element renders one single column at
// every width (capped at 720 px, aligned to the inline start) and emits
// `pg-share-retry`. The cards, top to bottom: the intro (S32), the Power window
// consent card (S33), the Categories card (S34, omitted with no rows), the
// File preview card (S35-S39) and, below it, the data-use card (Phase 17, S42)
// directly above the upload card (S43). An empty profile renders the
// intro and consent cards and then the empty state block, followed by the upload
// card alone when an upload consent exists (status and withdrawal stay reachable);
// the first read renders only two static
// placeholders; a failed first read, an unloaded entry and a non-admin render
// their Phase 10 state block. A re-read keeps the old content under
// `aria-busy`. Every string comes from the tables (D-07); the intro names the
// time content of the file (hour of day, phase label) without softening it.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import type { ShareState } from "../lib/api.ts";
import { uploadCardState } from "../lib/share-view.ts";
import type { StringKey } from "../i18n/en.ts";
import "./pg-button.ts";
import "./pg-share-consent-card.ts";
import "./pg-share-categories-card.ts";
import "./pg-share-preview-card.ts";
import "./pg-share-upload-card.ts";
import "./pg-share-privacy-card.ts";

/** What the root knows about the share read (the first read decides the page). */
export type ShareLoadState =
  | "loading"
  | "ready"
  | "error"
  | "not_loaded"
  | "forbidden";

/** The six lines of the intro's included list: the five of UI-SPEC S32 plus the
 *  per-signature phase label (OQ3, OQ7), in that order. */
const INCLUDED_KEYS: readonly StringKey[] = [
  "share.included.sig",
  "share.included.traces",
  "share.included.validation",
  "share.included.hour",
  "share.included.phase",
  "share.included.window",
];

export class PgShareTab extends LitElement {
  static properties = {
    lang: { type: String },
    // The Home Assistant time zone the upload status times are stamped in.
    tz: { type: String },
    offline: { type: Boolean },
    loadState: { type: String },
    state: { attribute: false },
    // A re-read (tab show, Refresh, poll) is running: old content stays.
    busy: { type: Boolean },
    consentPending: { type: Boolean },
    categoryPending: { type: Boolean },
    downloadPending: { type: Boolean },
    // An upload consent write is in flight (card 6).
    uploadPending: { type: Boolean },
    // An upload withdrawal write is in flight (card 6).
    uploadRevokePending: { type: Boolean },
    // An Upload profile now write is in flight (card 6, UI-SPEC S45).
    uploadNowPending: { type: Boolean },
    // A weekly-schedule write is in flight (card 6, UI-SPEC S46).
    uploadSchedulePending: { type: Boolean },
    statusLine: { type: String },
  };

  declare lang: Lang;
  declare tz: string;
  declare offline: boolean;
  declare loadState: ShareLoadState;
  declare state: ShareState | null;
  declare busy: boolean;
  declare consentPending: boolean;
  declare categoryPending: boolean;
  declare downloadPending: boolean;
  declare uploadPending: boolean;
  declare uploadRevokePending: boolean;
  declare uploadNowPending: boolean;
  declare uploadSchedulePending: boolean;
  declare statusLine: "building" | "done" | null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
        max-width: 720px;
      }

      .page {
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

      .intro {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .title,
      .lead,
      .sub-heading,
      .never {
        margin: 0;
      }

      .included {
        margin: 0;
        padding-inline-start: 20px;
        list-style: disc;
      }

      .included li + li {
        margin-top: 4px;
      }

      .included li,
      .never {
        overflow-wrap: anywhere;
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-heading {
        margin: 0;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .skeleton-block {
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .skeleton-intro {
        height: 120px;
      }

      .skeleton-consent {
        height: 64px;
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

  private _onRetry = (): void => {
    this.dispatchEvent(
      new CustomEvent("pg-share-retry", { bubbles: true, composed: true }),
    );
  };

  /** Forward focus to one category row's select (UI-SPEC S34 focus). */
  focusCategorySelect(kind: string, id: string): void {
    const card = this.renderRoot.querySelector("pg-share-categories-card") as {
      focusCategorySelect(kind: string, id: string): void;
    } | null;
    card?.focusCategorySelect(kind, id);
  }

  /** Forward focus to the Build preview button (UI-SPEC focus table). */
  focusBuild(): void {
    const card = this.renderRoot.querySelector("pg-share-preview-card") as {
      focusBuild(): void;
    } | null;
    card?.focusBuild();
  }

  /** Forward focus to the upload card's heading once that card has rendered its
   *  new state (UI-SPEC focus table: after a consent or a withdrawal the pressed
   *  control is gone, so the heading takes focus). The card renders from the
   *  state this tab passes down, so its own update is awaited first. */
  async focusUploadHeading(): Promise<void> {
    const card = this.renderRoot.querySelector("pg-share-upload-card") as {
      updateComplete: Promise<boolean>;
      focusHeading(): void;
    } | null;
    await card?.updateComplete;
    card?.focusHeading();
  }

  private _renderLoading(lang: Lang) {
    return html`<div class="skeleton" aria-busy="true">
      <span class="visually-hidden">${t(lang, "common.loading")}</span>
      <div class="skeleton-block skeleton-intro" aria-hidden="true"></div>
      <div class="skeleton-block skeleton-consent" aria-hidden="true"></div>
    </div>`;
  }

  private _renderError(lang: Lang) {
    return html`<section class="state">
      <h2 class="state-heading pg-heading">${t(lang, "share.error.heading")}</h2>
      <p class="state-body pg-body">${t(lang, "share.error.body")}</p>
      <pg-button
        variant="text"
        .label=${t(lang, "error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`;
  }

  private _renderNotLoaded(lang: Lang) {
    return html`<section class="state">
      <p class="state-body pg-body">${t(lang, "error.not_loaded")}</p>
    </section>`;
  }

  private _renderForbidden(lang: Lang) {
    return html`<section class="state">
      <h2 class="state-heading pg-heading">${t(lang, "forbidden.heading")}</h2>
      <p class="state-body pg-body">${t(lang, "share.forbidden.body")}</p>
    </section>`;
  }

  private _renderIntro(lang: Lang) {
    return html`<section class="card intro">
      <h2 class="title pg-display">${t(lang, "share.heading")}</h2>
      <p class="lead pg-body">${t(lang, "share.intro")}</p>
      <div class="group">
        <h3 class="sub-heading pg-heading">${t(lang, "share.included.heading")}</h3>
        <ul class="included pg-body">
          ${INCLUDED_KEYS.map((key) => html`<li>${t(lang, key)}</li>`)}
        </ul>
      </div>
      <p class="never pg-body">${t(lang, "share.excluded")}</p>
    </section>`;
  }

  private _renderPopulated(lang: Lang, state: ShareState) {
    const busy = this.busy === true || this.loadState === "loading";
    return html`<div class="page" aria-busy=${busy ? "true" : nothing}>
      ${this._renderIntro(lang)}
      <pg-share-consent-card
        .lang=${lang}
        .window=${state.consent?.window === true}
        .pending=${this.consentPending === true}
        .offline=${this.offline === true}
      ></pg-share-consent-card>
      ${state.empty
        ? html`<section class="state">
            <h3 class="state-heading pg-heading">${t(lang, "share.empty.heading")}</h3>
            <p class="state-body pg-body">${t(lang, "share.empty.body")}</p>
          </section>
          ${uploadCardState(state) === "empty"
            ? this._renderUploadCard(lang, state)
            : nothing}`
        : html`${(state.rows ?? []).length > 0
              ? html`<pg-share-categories-card
                  .lang=${lang}
                  .rows=${state.rows}
                  .pending=${this.categoryPending === true}
                  .offline=${this.offline === true}
                ></pg-share-categories-card>`
              : nothing}
            <pg-share-preview-card
              .lang=${lang}
              .state=${state}
              .statusLine=${this.statusLine ?? null}
              .downloadPending=${this.downloadPending === true}
              .offline=${this.offline === true}
            ></pg-share-preview-card>
            <pg-share-privacy-card
              .lang=${lang}
              .state=${state}
            ></pg-share-privacy-card>
            ${this._renderUploadCard(lang, state)}`}
    </div>`;
  }

  /** Card 6, shared by the populated branch and the empty-profile branch so there
   *  is one element template (UI-SPEC S43). */
  private _renderUploadCard(lang: Lang, state: ShareState) {
    return html`<pg-share-upload-card
      .lang=${lang}
      .tz=${this.tz}
      .state=${state}
      .pending=${this.uploadPending === true}
      .revokePending=${this.uploadRevokePending === true}
      .offline=${this.offline === true}
      .nowPending=${this.uploadNowPending === true}
      .schedulePending=${this.uploadSchedulePending === true}
    ></pg-share-upload-card>`;
  }

  protected render() {
    const lang = this.lang ?? "en";
    const loadState = this.loadState ?? "loading";
    const state = this.state ?? null;
    if (loadState === "not_loaded") {
      return this._renderNotLoaded(lang);
    }
    if (loadState === "forbidden") {
      return this._renderForbidden(lang);
    }
    if (state === null) {
      return loadState === "error"
        ? this._renderError(lang)
        : this._renderLoading(lang);
    }
    return this._renderPopulated(lang, state);
  }
}

if (!customElements.get("pg-share-tab")) {
  customElements.define("pg-share-tab", PgShareTab);
}
