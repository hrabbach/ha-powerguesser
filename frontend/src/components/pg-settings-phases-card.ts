// `pg-settings-phases-card`: the Phase power card (Phase 22, plan 22-09; SET-04;
// D-10, D-14, D-24; UI-SPEC S70, S71, S77).
//
// Self-contained (D-14): the card owns its own read, its draft, its held
// `phases` `expect` token and its write; the Devices tab only mounts it and its
// own save re-reads the panel (`pg-settings-saved`). It renders codes and plain
// labels only and composes every sentence from the string tables.
//
// Three native `<select>`s (mapped from the server's own sorted power-sensor
// list), the Invert check row and a read-only phase-sum check whose result never
// blocks Save and never touches the Invert box (S77). Each select ends with an
// "Other sensor" option (owner decision D-24) that reveals an entity ID input: a
// typed id travels as that phase's value and the SERVER validates it with the
// same rules as a picked one, so the panel never judges an id itself. A stored id
// missing from the list is kept as one extra option, so a saved value is never
// dropped silently.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { settingsCardStyles } from "../styles/settings.ts";
import { checkRowStyles, fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  checkPhases,
  getPhaseSettings,
  rawCode,
  savePhaseSettings,
  type HomeAssistant,
  type PhaseCheckState,
  type PhaseChoice,
  type PhaseSettingsState,
} from "../lib/api.ts";
import {
  PHASE_OTHER,
  isDirty,
  phaseCheckView,
  phaseOptions,
  rebaseOnRead,
  sensorFieldValue,
  settingsRefusalView,
  type PhaseOption,
  type SettingsCard,
  type SettingsRefusalView,
} from "../lib/settings-view.ts";
import "./pg-banner.ts";
import "./pg-button.ts";
import "./pg-notice.ts";
import type { StringKey } from "../i18n/en.ts";

/** The read state of the card's own read (S70). */
type CardLoadState = "loading" | "ready" | "error" | "not_loaded";

/** One phase select: its option key (also its refusal field) and its label. */
interface PhaseField {
  key: string;
  label: StringKey;
}

const FIELDS: readonly PhaseField[] = [
  { key: "phase_l1", label: "settings.phases.l1" },
  { key: "phase_l2", label: "settings.phases.l2" },
  { key: "phase_l3", label: "settings.phases.l3" },
];

const INVERT_KEY = "invert_phases";

/** The card's draft: one select value and one typed id per phase, plus Invert. */
type PhaseDraft = {
  phase_l1: string;
  phase_l2: string;
  phase_l3: string;
  phase_l1_text: string;
  phase_l2_text: string;
  phase_l3_text: string;
  invert_phases: boolean;
};

const HEADING_ID = "settings-phases-heading";
const SELECT_ID = (key: string): string => `settings-phases-${key}`;
const TEXT_ID = (key: string): string => `settings-phases-${key}-text`;

/** The live phase-sum check's display state (S77). */
interface PhaseCheckDraft {
  result: string | null;
  phase_w: number | null;
  grid_w: number | null;
  error: string | null;
}

const EMPTY_DRAFT: PhaseDraft = {
  phase_l1: "",
  phase_l2: "",
  phase_l3: "",
  phase_l1_text: "",
  phase_l2_text: "",
  phase_l3_text: "",
  invert_phases: false,
};

export class PgSettingsPhasesCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    offline: { type: Boolean },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare offline: boolean;

  private _loadState: CardLoadState = "loading";
  private _card: SettingsCard<PhaseDraft, Record<string, never>> = {
    values: { ...EMPTY_DRAFT },
    token: "",
    draft: { ...EMPTY_DRAFT },
    readOnly: {},
  };
  private _choices: PhaseChoice[] = [];
  private _gridSensors: PhaseChoice[] = [];
  private _truncated = false;
  private _pending = false;
  private _refusal: SettingsRefusalView | null = null;
  private _check: PhaseCheckDraft = {
    result: null,
    phase_w: null,
    grid_w: null,
    error: null,
  };
  private _checking = false;
  private _checkSeq = 0;

  static styles = [
    tokens,
    settingsCardStyles,
    fieldStyles,
    checkRowStyles,
    css`
      .heading {
        scroll-margin-top: 16px;
      }

      .fields {
        margin-top: 16px;
      }

      .list-notes {
        margin-top: 8px;
      }

      .list-notes .field-hint {
        overflow-wrap: anywhere;
      }

      .invert-row {
        margin-top: 24px;
      }

      .check-notice {
        margin-top: 16px;
      }

      .clear-notice {
        margin-top: 16px;
      }

      .check-title {
        font-weight: 500;
      }

      .check-body {
        margin: 4px 0 0;
      }

      .check-action {
        margin-top: 8px;
      }

      .entity-input {
        margin-top: 8px;
      }

      .field-error-block {
        margin: 0;
        color: var(--pg-danger);
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    void this.refresh();
  }

  private _lang(): Lang {
    return this.lang ?? "en";
  }

  private _locked(): boolean {
    return this._pending === true || this.offline === true;
  }

  private _dirty(): boolean {
    return isDirty(
      this._card.draft as unknown as Record<string, unknown>,
      this._card.values as unknown as Record<string, unknown>,
    );
  }

  /** Whether the loaded state carries any saved mapping (for the clear notice). */
  private _savedMapping(): boolean {
    return (
      this._card.values.phase_l1 !== "" ||
      this._card.values.phase_l2 !== "" ||
      this._card.values.phase_l3 !== ""
    );
  }

  /** Whether the draft maps nothing (all three selects on Not mapped). */
  private _draftEmpty(): boolean {
    return FIELDS.every(
      (field) => this._resolved(field.key) === null,
    );
  }

  /** One phase select's current saved/draft VALUE (the id or null). */
  private _resolved(key: string): string | null {
    return sensorFieldValue(
      this._card.draft[key as keyof PhaseDraft] as string,
      this._card.draft[`${key}_text` as keyof PhaseDraft] as string,
    );
  }

  private _draftFrom(state: PhaseSettingsState): PhaseDraft {
    return {
      phase_l1: state.l1 ?? "",
      phase_l2: state.l2 ?? "",
      phase_l3: state.l3 ?? "",
      phase_l1_text: "",
      phase_l2_text: "",
      phase_l3_text: "",
      invert_phases: state.invert === true,
    };
  }

  async refresh(options: { force?: boolean } = {}): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      const result = await getPhaseSettings(this.hass);
      if (!result.ok) {
        this._fail(result.refused.code);
        this.requestUpdate();
        return;
      }
      this._choices = result.state.choices ?? [];
      this._gridSensors = result.state.grid_device_sensors ?? [];
      this._truncated = result.state.truncated === true;
      const values = this._draftFrom(result.state);
      const read = { values, token: result.state.expect, readOnly: {} };
      this._card =
        options.force === true
          ? { values, token: read.token, draft: { ...values }, readOnly: {} }
          : rebaseOnRead(this._card, read);
      this._loadState = "ready";
      if (!this._dirty() && this._savedMapping()) {
        // Once on load with a saved mapping (S77); a fresh reading at once.
        this._requestCheck();
      }
    } catch (err) {
      this._fail(rawCode(err));
    }
    this.requestUpdate();
  }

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

  private _onSelect(key: string, event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this._card = {
      ...this._card,
      draft: { ...this._card.draft, [key]: value },
    };
    if (this._refusal?.kind === "field" && this._refusal.field === key) {
      this._refusal = null;
    }
    this.requestUpdate();
    this._requestCheck();
  }

  private _onTextInput(key: string, event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this._card = {
      ...this._card,
      draft: { ...this._card.draft, [`${key}_text`]: value },
    };
    if (this._refusal?.kind === "field" && this._refusal.field === key) {
      this._refusal = null;
    }
    this.requestUpdate();
  }

  private _onInvert(event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this._card = {
      ...this._card,
      draft: { ...this._card.draft, invert_phases: checked },
    };
    if (this._refusal?.kind === "field" && this._refusal.field === INVERT_KEY) {
      this._refusal = null;
    }
    this.requestUpdate();
    // Never requests a check and never changes itself: the admin's explicit value
    // is what is saved (S77, C4).
  }

  /** Request the read-only phase-sum check for the CURRENT draft (latest wins). */
  private _requestCheck(): void {
    if (this.hass === undefined) {
      return;
    }
    const seq = (this._checkSeq += 1);
    this._checking = true;
    this._check = { ...this._check, error: null };
    this.requestUpdate();
    void checkPhases(this.hass, {
      l1: this._resolved("phase_l1"),
      l2: this._resolved("phase_l2"),
      l3: this._resolved("phase_l3"),
    })
      .then((result) => {
        if (seq !== this._checkSeq) {
          return;
        }
        if (result.ok) {
          this._check = this._checkFrom(result.state);
        } else {
          this._check = {
            result: null,
            phase_w: null,
            grid_w: null,
            error: result.refused.code,
          };
        }
      })
      .catch((err) => {
        if (seq !== this._checkSeq) {
          return;
        }
        this._check = {
          result: null,
          phase_w: null,
          grid_w: null,
          error: rawCode(err),
        };
      })
      .finally(() => {
        if (seq === this._checkSeq) {
          this._checking = false;
          this.requestUpdate();
        }
      });
  }

  private _checkFrom(state: PhaseCheckState): PhaseCheckDraft {
    return {
      result: state.result,
      phase_w: state.phase_w,
      grid_w: state.grid_w,
      error: null,
    };
  }

  private _onCheckAgain = (): void => {
    this._requestCheck();
  };

  private _onSave = async (): Promise<void> => {
    if (
      this._pending ||
      this.offline === true ||
      this.hass === undefined ||
      this._loadState !== "ready"
    ) {
      return;
    }
    // The one client-side rule: an empty "Other sensor" input is a required
    // input, never a rule about the id itself (S77, D-24).
    for (const field of FIELDS) {
      if (
        this._card.draft[field.key as keyof PhaseDraft] === PHASE_OTHER &&
        (this._card.draft[`${field.key}_text` as keyof PhaseDraft] as string).trim() === ""
      ) {
        this._refusal = {
          kind: "field",
          field: field.key,
          key: "settings.err.entity_id",
          params: {},
        };
        this.requestUpdate();
        void this._focus(`#${TEXT_ID(field.key)}`);
        return;
      }
    }
    this._pending = true;
    this._refusal = null;
    this.requestUpdate();
    try {
      const result = await savePhaseSettings(
        this.hass,
        {
          l1: this._resolved("phase_l1"),
          l2: this._resolved("phase_l2"),
          l3: this._resolved("phase_l3"),
          invert: this._card.draft.invert_phases === true,
        },
        this._card.token,
      );
      if (result.ok) {
        this._applyAnswer(result.state);
        this._toast("settings.toast.phases_saved");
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

  private _applyAnswer(state: PhaseSettingsState): void {
    this._choices = state.choices ?? this._choices;
    this._truncated = state.truncated === true;
    const values = this._draftFrom(state);
    this._card = {
      values,
      token: state.expect,
      draft: { ...values },
      readOnly: {},
    };
  }

  private _onDiscard = (): void => {
    this._card = { ...this._card, draft: { ...this._card.values } };
    this._refusal = null;
    this.requestUpdate();
    void this._focus("#" + HEADING_ID);
  };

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
      const showsInput =
        this._card.draft[view.field as keyof PhaseDraft] === PHASE_OTHER;
      const selector = showsInput ? `#${TEXT_ID(view.field)}` : `#${SELECT_ID(view.field)}`;
      void this._focus(selector);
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

  private _toast(key: StringKey, params?: Record<string, string | number>): void {
    this.dispatchEvent(
      new CustomEvent("pg-settings-toast", {
        detail: { key, params },
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _saved(): void {
    this.dispatchEvent(
      new CustomEvent("pg-settings-saved", {
        detail: { section: "phases" },
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _optionLabel(lang: Lang, option: PhaseOption): string {
    if (option.kind === "none") {
      return t(lang, "settings.phases.none");
    }
    if (option.kind === "listed") {
      return option.label ?? option.value;
    }
    if (option.kind === "not_in_list") {
      return t(lang, "settings.phases.not_in_list", { id: option.id ?? option.value });
    }
    return t(lang, "settings.choices.other");
  }

  private _optionsFor(field: PhaseField): PhaseOption[] {
    return phaseOptions(this._choices, this._card.values[field.key as keyof PhaseDraft] as string);
  }

  private _fieldError(key: string): boolean {
    return this._refusal?.kind === "field" && this._refusal.field === key;
  }

  private _renderField(lang: Lang, field: PhaseField) {
    const choice = this._card.draft[field.key as keyof PhaseDraft] as string;
    const refusal = this._refusal;
    const invalid =
      refusal?.kind === "field" && refusal.field === field.key;
    const errorText =
      invalid && refusal !== null
        ? t(lang, refusal.key, refusal.params)
        : null;
    return html`<div class="field-row">
      <label class="pg-label" for=${SELECT_ID(field.key)}>${t(lang, field.label)}</label>
      <select
        id=${SELECT_ID(field.key)}
        data-field=${field.key}
        aria-invalid=${invalid ? "true" : nothing}
        @change=${(event: Event) => this._onSelect(field.key, event)}
      >
        ${this._optionsFor(field).map(
          (option) => html`<option value=${option.value} ?selected=${option.value === choice}>
            ${this._optionLabel(lang, option)}
          </option>`,
        )}
      </select>
      ${choice === PHASE_OTHER
        ? html`<div class="field-row entity-input">
            <label class="pg-label" for=${TEXT_ID(field.key)}>${t(lang, "settings.choices.entity_id")}</label>
            <input
              type="text"
              id=${TEXT_ID(field.key)}
              data-field=${field.key}
              autocomplete="off"
              autocapitalize="off"
              spellcheck="false"
              aria-invalid=${invalid ? "true" : nothing}
              .value=${this._card.draft[`${field.key}_text` as keyof PhaseDraft] as string}
              @input=${(event: Event) => this._onTextInput(field.key, event)}
              @change=${() => this._requestCheck()}
            />
            <p class="field-hint pg-label">${t(lang, "settings.choices.entity_id.hint")}</p>
          </div>`
        : nothing}
      ${errorText !== null
        ? html`<p class="field-error-block pg-label">${errorText}</p>`
        : nothing}
    </div>`;
  }

  private _renderCheckNotice(lang: Lang) {
    const input = this._draftEmpty()
      ? { result: "skipped", phase_w: null, grid_w: null, error: null }
      : {
          result: this._checking ? null : this._check.result,
          phase_w: this._check.phase_w,
          grid_w: this._check.grid_w,
          error: this._checking ? null : this._check.error,
        };
    const view = phaseCheckView(lang, input);
    return html`<pg-notice class="check-notice">
      <div class="check-title pg-body">${t(lang, "settings.phases.check.title")}</div>
      <p class="check-body pg-body">${t(lang, view.key, view.params)}</p>
      <div class="check-action">
        <pg-button
          variant="text"
          .label=${t(lang, "settings.phases.check.again")}
          @click=${this._onCheckAgain}
        ></pg-button>
      </div>
    </pg-notice>`;
  }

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
      <pg-banner variant="danger" .text=${t(lang, view.key, view.params)}></pg-banner>
    </div>`;
  }

  private _renderLoading(lang: Lang) {
    return html`<section class="card" aria-busy="true">
      <span class="visually-hidden">${t(lang, "common.loading")}</span>
      <div class="skeleton" aria-hidden="true"></div>
    </section>`;
  }

  private _renderNotLoaded(lang: Lang) {
    return html`<section class="card state" tabindex="-1">
      <p class="state-body pg-body">${t(lang, "error.not_loaded")}</p>
    </section>`;
  }

  private _renderError(lang: Lang) {
    return html`<section class="card state" tabindex="-1">
      <h3 class="state-heading pg-heading">${t(lang, "settings.error.heading")}</h3>
      <p class="state-body pg-body">${t(lang, "error.load_body")}</p>
      <pg-button variant="text" .label=${t(lang, "error.retry")} @click=${this._onRetry}></pg-button>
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
    const invertInvalid = this._fieldError(INVERT_KEY);
    return html`<section
      class="card"
      aria-busy=${this._pending === true ? "true" : nothing}
    >
      <h3 class="heading pg-heading" id=${HEADING_ID} tabindex="-1">
        ${t(lang, "settings.phases.heading")}
      </h3>
      <p class="lead pg-body">${t(lang, "settings.phases.lead")}</p>
      <fieldset ?disabled=${this._pending === true}>
        <div class="fields">
          ${FIELDS.map((field) => this._renderField(lang, field))}
          <div class="list-notes">
            <p class="field-hint pg-label">${t(lang, "settings.phases.list_hint")}</p>
            ${this._truncated
              ? html`<p class="field-hint pg-label">${t(lang, "settings.choices.truncated")}</p>`
              : nothing}
            <p class="field-hint pg-label">${this._gridSensors.length === 0
              ? t(lang, "settings.phases.grid_sensors_none")
              : t(lang, "settings.phases.grid_sensors", {
                  sensors: this._gridSensors.map((row) => row.label).join(", "),
                })}</p>
          </div>
        </div>
        <div class="check-group invert-row">
          <label class="check-row">
            <input
              type="checkbox"
              data-field=${INVERT_KEY}
              .checked=${this._card.draft.invert_phases === true}
              aria-invalid=${invertInvalid ? "true" : nothing}
              @change=${this._onInvert}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="check-label pg-body">${t(lang, "settings.phases.invert")}</span>
          </label>
          <p class="check-desc pg-label">${t(lang, "settings.phases.invert.desc")}</p>
        </div>
        ${this._draftEmpty() && this._savedMapping()
          ? html`<pg-notice class="clear-notice" .label=${t(lang, "settings.phases.clear_notice")}></pg-notice>`
          : nothing}
        ${this._renderCheckNotice(lang)}
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending === true
            ? t(lang, "settings.save.pending")
            : t(lang, "settings.phases.cta")}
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

if (!customElements.get("pg-settings-phases-card")) {
  customElements.define("pg-settings-phases-card", PgSettingsPhasesCard);
}
