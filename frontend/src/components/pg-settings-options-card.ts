// `pg-settings-options-card`: the Learning options card (Phase 22; SET-03,
// SET-06; D-13, D-14, D-16; UI-SPEC S70, S71, S76).
//
// Self-contained (D-14): the card owns its read, its draft, its held `expect`
// token and its write; the Training tab only mounts it, fans a re-read out to it
// and re-reads `learning/state` when it reports a save. It renders codes and
// booleans only and composes every sentence from the string tables.
//
// Three independent check rows in the Phase 16 geometry (`checkRowStyles`). One
// explicit Save press is the only trigger of a write (D-13): editing, toggling,
// tabbing or blurring a row sends nothing. On ok the card re-bases its values and
// token **from the answer**, shows exactly one toast through the root
// (`pg-settings-toast`) and dispatches the bubbling composed `pg-settings-saved`;
// focus stays on the Save button.
//
// The S70/S71 states: a first read shows the 160 px placeholder under `aria-busy`
// with the hidden `common.loading`; a failed read shows `settings.error.heading`
// with `error.load_body` and the `error.retry` text button; a re-read leaves the
// content in place; while a write is in flight the `<fieldset>` is disabled (and
// the shared styles restore the idle look) and Save is `aria-disabled` and
// focusable with its pending label. A re-read applies values and token only to a
// pristine card (`rebaseOnRead`); a dirty card keeps its draft and its held token
// and takes only the read-only parts. A `conflict` shows the persistent danger
// banner `settings.stale` whose only action is `settings.stale.action`
// ("Reload section"), with no overwrite control anywhere.
import { LitElement, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { settingsCardStyles } from "../styles/settings.ts";
import { checkRowStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  getLearningSettings,
  getLlmSettings,
  previewConsent,
  rawCode,
  saveOptionsSettings,
  type ConsentPreviewState,
  type ConsentState,
  type HomeAssistant,
  type LearningSettingsState,
  type OptionsSettingsValues,
} from "../lib/api.ts";
import {
  consentNotice,
  isDirty,
  rebaseOnRead,
  settingsRefusalView,
  type SettingsCard,
  type SettingsRefusalView,
} from "../lib/settings-view.ts";
import "./pg-button.ts";
import "./pg-banner.ts";
import "./pg-notice.ts";
import type { StringKey } from "../i18n/en.ts";

/** The read state of the card's own read (S70). */
type CardLoadState = "loading" | "ready" | "error" | "not_loaded";

/** The three S76 rows: the option key, the label key, the description key and
 *  whether the description is consent-relevant (Body, never a muted note). */
const ROWS = [
  {
    field: "share_entity_names",
    label: "settings.options.names",
    desc: "settings.options.names.desc",
    consent: true,
  },
  {
    field: "truncation_guard",
    label: "settings.options.guard",
    desc: "settings.options.guard.desc",
    consent: false,
  },
  {
    field: "validate_after_learning",
    label: "settings.options.validate",
    desc: "settings.options.validate.desc",
    consent: false,
  },
] as const;

/** The three keys' defaults, so a never-loaded card still pre-checks a defined
 *  state (UI-SPEC E5 empty: each checkbox state is always defined). */
const DEFAULTS: OptionsSettingsValues = {
  share_entity_names: false,
  truncation_guard: true,
  validate_after_learning: false,
};

const HEADING_ID = "settings-options-heading";

export class PgSettingsOptionsCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    offline: { type: Boolean },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare offline: boolean;

  private _loadState: CardLoadState = "loading";
  private _card: SettingsCard<OptionsSettingsValues, Record<string, never>> = {
    values: { ...DEFAULTS },
    token: "",
    draft: { ...DEFAULTS },
    readOnly: {},
  };
  private _pending = false;
  private _refusal: SettingsRefusalView | null = null;
  // The consent-coupled notice (S76, plan 22-08): the read-only preview of the
  // toggled names value, the currently stored consent state (learned from the LLM
  // card's memory-only read model, which is the only place it is published) and a
  // latest-wins sequence number for the preview.
  private _preview: ConsentPreviewState | null = null;
  private _previewSeq = 0;
  private _consentState: ConsentState | null = null;

  static styles = [tokens, settingsCardStyles, checkRowStyles];

  connectedCallback(): void {
    super.connectedCallback();
    void this.refresh();
  }

  private _lang(): Lang {
    return this.lang ?? "en";
  }

  /** A write in flight: the fieldset is locked and the action is `aria-disabled`. */
  private _locked(): boolean {
    return this._pending === true || this.offline === true;
  }

  private _dirty(): boolean {
    return isDirty(
      this._card.draft as Record<string, unknown>,
      this._card.values as Record<string, unknown>,
    );
  }

  /** The card's own read (S70). A pristine card takes the read's values and
   *  token; a dirty card keeps its draft and its held token (the pristine rule
   *  lives in `rebaseOnRead`). `force` is the "Reload section" path: it takes the
   *  server's values and token whatever the draft says. */
  async refresh(options: { force?: boolean } = {}): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      const result = await getLearningSettings(this.hass);
      if (!result.ok) {
        this._fail(result.refused.code);
        this.requestUpdate();
        return;
      }
      const read = {
        values: { ...result.state.values },
        token: result.state.expect.options,
        readOnly: {},
      };
      this._card =
        options.force === true
          ? {
              values: read.values,
              token: read.token,
              draft: { ...read.values },
              readOnly: {},
            }
          : rebaseOnRead(this._card, read);
      this._loadState = "ready";
    } catch (err) {
      this._fail(rawCode(err));
    }
    await this._readConsentState();
    this.requestUpdate();
  }

  /** Learn the stored consent state from the LLM card's read model (S76, plan 22-08).
   *
   *  The state is published nowhere else, and the read is memory-only on the server
   *  (no Store, no write). A failed read keeps the last known state rather than
   *  guessing a notice.
   */
  private async _readConsentState(): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      const result = await getLlmSettings(this.hass);
      if (result.ok) {
        this._consentState = result.state.consent.state;
      }
    } catch {
      // Keep the last known state; the notice simply stays as it was.
    }
  }

  /** A failed read only replaces the page while nothing is shown yet: with a
   *  card already on screen a failed poll or re-read keeps it (S70). */
  private _fail(code: string): void {
    if (this._loadState !== "ready") {
      this._loadState = code === "not_loaded" ? "not_loaded" : "error";
    }
  }

  private _onRetry = (): void => {
    this._loadState = "loading";
    this.requestUpdate();
    void this.refresh();
  };

  private _onToggle = (field: string, event: Event): void => {
    const input = event.target as HTMLInputElement;
    this._card = {
      ...this._card,
      draft: { ...this._card.draft, [field]: input.checked },
    };
    // Editing that field clears its own refusal (S71); nothing is sent.
    if (this._refusal?.kind === "field" && this._refusal.field === field) {
      this._refusal = null;
    }
    // The names row alone is consent-coupled (S76): its toggle asks the read-only
    // preview whether saving would ask for consent again.
    if (field === "share_entity_names") {
      void this._previewNames(input.checked);
    }
    this.requestUpdate();
  };

  /** Ask the read-only consent preview for a toggled names value (S76, plan 22-08).
   *  Latest read wins; the preview never delays or blocks a Save. */
  private async _previewNames(checked: boolean): Promise<void> {
    const seq = (this._previewSeq += 1);
    try {
      const result = await previewConsent(this.hass, { share_names: checked });
      if (seq !== this._previewSeq) {
        return;
      }
      this._preview = result.ok ? result.state : null;
    } catch {
      if (seq !== this._previewSeq) {
        return;
      }
      this._preview = null;
    }
    this.requestUpdate();
  }

  /** True when this field's draft differs from the stored value. */
  private _draftChanged(field: keyof OptionsSettingsValues): boolean {
    return this._card.draft[field] !== this._card.values[field];
  }

  private _onSave = async (): Promise<void> => {
    if (
      this._pending ||
      this.offline === true ||
      this.hass === undefined ||
      this._loadState !== "ready"
    ) {
      return;
    }
    this._pending = true;
    this._refusal = null;
    this.requestUpdate();
    try {
      const result = await saveOptionsSettings(
        this.hass,
        {
          share_entity_names: this._card.draft.share_entity_names === true,
          truncation_guard: this._card.draft.truncation_guard === true,
          validate_after_learning:
            this._card.draft.validate_after_learning === true,
        },
        this._card.token,
      );
      if (result.ok) {
        this._applyAnswer(result.state);
        this._toast("settings.toast.options_saved");
        this._saved();
      } else {
        this._showRefusal(result.refused.code, result.refused.field);
      }
    } catch (err) {
      this._showRefusal(rawCode(err), null);
    } finally {
      this._pending = false;
      this.requestUpdate();
    }
  };

  /** Re-base the card from a save answer (D-13): the server's values and token,
   *  never a second read. */
  private _applyAnswer(state: LearningSettingsState): void {
    const values = { ...state.values };
    this._card = {
      values,
      token: state.expect.options,
      draft: { ...values },
      readOnly: {},
    };
    // The saved names value is the new baseline: the preview is stale (S76) and the
    // stored consent may have changed with the save.
    this._preview = null;
    void this._readConsentState();
  }

  private _onDiscard = (): void => {
    this._card = { ...this._card, draft: { ...this._card.values } };
    this._refusal = null;
    this.requestUpdate();
    void this._focus("#" + HEADING_ID);
  };

  /** The stale banner's only action (D-14): re-read, replace values and token,
   *  clear every refusal and focus the card heading. */
  private _onReload = (): void => {
    this._refusal = null;
    this.requestUpdate();
    void this.refresh({ force: true }).then(() => {
      void this._focus("#" + HEADING_ID);
    });
  };

  private _showRefusal(code: string, field: string | null): void {
    const view = settingsRefusalView(code, field);
    this._refusal = view;
    this.requestUpdate();
    if (view.kind === "field" && view.field !== null) {
      void this._focus(`input[data-field="${view.field}"]`);
      return;
    }
    if (view.kind === "stale") {
      // The stale banner's only action is Reload section; focus it (S71, D-14).
      void this._focusStaleAction();
      return;
    }
    if (view.kind === "banner") {
      void this._focus(".refusal");
    }
  }

  /** Focus the stale banner's one action (`Reload section`). `pg-banner`'s host
   *  has no `tabindex`, so the action button inside its shadow root is the focus
   *  target (S71 "Stale banner"). */
  private async _focusStaleAction(): Promise<void> {
    await this.updateComplete;
    const banner = this.renderRoot.querySelector<HTMLElement>(".stale pg-banner");
    const action =
      banner?.shadowRoot?.querySelector<HTMLElement>("button.action") ?? banner;
    action?.focus();
  }

  private async _focus(selector: string): Promise<void> {
    await this.updateComplete;
    this.renderRoot.querySelector<HTMLElement>(selector)?.focus();
  }

  /** One text toast through the root (never a second toast, never an inline
   *  "Saved" line). */
  private _toast(key: StringKey, params?: Record<string, string | number>): void {
    this.dispatchEvent(
      new CustomEvent("pg-settings-toast", {
        detail: { key, params },
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** Tell the tab a section was saved, so it re-reads the shared read model. */
  private _saved(): void {
    this.dispatchEvent(
      new CustomEvent("pg-settings-saved", {
        detail: { section: "options" },
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** The field's own refusal, in its note slot (S71). One refusal line only. */
  private _renderFieldError(lang: Lang, field: string) {
    if (this._refusal?.kind !== "field" || this._refusal.field !== field) {
      return nothing;
    }
    return html`<p class="field-error pg-label" role="alert">
      ${t(lang, this._refusal.key, this._refusal.params)}
    </p>`;
  }

  /** The consent-coupled notice under the names row (S76, plan 22-08). It is shown
   *  only while the names value really differs from the stored one (a toggle back
   *  clears it) AND the shared `consentNotice` rule holds for the preview. */
  private _renderConsentAgain(lang: Lang) {
    if (!this._draftChanged("share_entity_names")) {
      return nothing;
    }
    if (this._consentState === null) {
      return nothing;
    }
    if (!consentNotice(this._consentState, this._preview)) {
      return nothing;
    }
    return html`<pg-notice
      class="consent-again"
      .label=${t(lang, "settings.options.consent_again")}
    ></pg-notice>`;
  }

  private _renderRow(lang: Lang, row: (typeof ROWS)[number]) {
    const descClass = row.consent
      ? "check-desc pg-body body-text"
      : "check-desc pg-label";
    const describedBy = `opt-desc-${row.field}`;
    const invalid = this._refusal?.kind === "field" && this._refusal.field === row.field;
    return html`<div class="check-group">
      <label class="check-row">
        <input
          type="checkbox"
          data-field=${row.field}
          .checked=${this._card.draft[row.field] === true}
          aria-describedby=${describedBy}
          aria-invalid=${invalid ? "true" : nothing}
          @change=${(event: Event) => this._onToggle(row.field, event)}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="check-label pg-body">${t(lang, row.label)}</span>
      </label>
      <p class=${descClass} id=${describedBy}>${t(lang, row.desc)}</p>
      ${row.consent ? this._renderConsentAgain(lang) : nothing}
      ${this._renderFieldError(lang, row.field)}
    </div>`;
  }

  /** The trailing slot: the stale banner, a no-field refusal wrapper, or empty. */
  private _renderTrailing(lang: Lang) {
    const view = this._refusal;
    if (view === null || view.kind === "field") {
      return nothing;
    }
    if (view.kind === "stale") {
      return html`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${t(lang, view.key, view.params)}
          .actionLabel=${t(lang, "settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`;
    }
    return html`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner
        variant="danger"
        .text=${t(lang, view.key, view.params)}
      ></pg-banner>
    </div>`;
  }

  private _renderLoading(lang: Lang) {
    return html`<section class="card" aria-busy="true">
      <span class="visually-hidden">${t(lang, "common.loading")}</span>
      <div class="skeleton" aria-hidden="true"></div>
    </section>`;
  }

  private _renderNotLoaded(lang: Lang) {
    return html`<section class="card state">
      <p class="state-body pg-body">${t(lang, "error.not_loaded")}</p>
    </section>`;
  }

  private _renderError(lang: Lang) {
    return html`<section class="card state">
      <h3 class="state-heading pg-heading">
        ${t(lang, "settings.error.heading")}
      </h3>
      <p class="state-body pg-body">${t(lang, "error.load_body")}</p>
      <pg-button
        variant="text"
        .label=${t(lang, "error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`;
  }

  protected render() {
    const lang = this._lang();
    if (this._loadState === "loading") {
      return this._renderLoading(lang);
    }
    if (this._loadState === "not_loaded") {
      return this._renderNotLoaded(lang);
    }
    if (this._loadState === "error") {
      return this._renderError(lang);
    }
    return html`<section
      class="card"
      aria-busy=${this._pending === true ? "true" : nothing}
    >
      <h3 class="heading pg-heading" id=${HEADING_ID} tabindex="-1">
        ${t(lang, "settings.options.heading")}
      </h3>
      <fieldset ?disabled=${this._pending === true}>
        <div class="fields">
          ${ROWS.map((row) => this._renderRow(lang, row))}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending === true
            ? t(lang, "settings.save.pending")
            : t(lang, "settings.options.cta")}
          .disabled=${this._locked()}
          @click=${this._onSave}
        ></pg-button>
        ${this._dirty() && this._loadState === "ready"
          ? html`<pg-button
              variant="text"
              .label=${t(lang, "settings.discard")}
              .disabled=${this._locked()}
              @click=${this._onDiscard}
            ></pg-button>`
          : nothing}
      </div>
      <div class="trailing">${this._renderTrailing(lang)}</div>
    </section>`;
  }
}

if (!customElements.get("pg-settings-options-card")) {
  customElements.define("pg-settings-options-card", PgSettingsOptionsCard);
}
