// `pg-settings-schedule-card`: the Schedule card (Phase 22; SET-03; D-08, D-10,
// D-13, D-14; UI-SPEC S70, S71, S75).
//
// Self-contained (D-14): the card owns its read, its draft, its held `schedule`
// `expect` token and its write; the Training tab only mounts it, fans a re-read
// out to it and re-reads `learning/state` when it reports a save (so card 1's
// "Next scheduled run" follows immediately).
//
// Three fields, never hidden: the mode (`off` / `weekly`), the weekday (seven
// options, localized long names through `Intl`, Monday first, sending the
// `mon..sun` codes) and a native time input shown and sent as `HH:MM` (the client
// appends `:00`, so the stored value is the `HH:MM:SS` the schedule tracker
// reads). Weekday and time are always shown and always editable, so switching the
// mode never shifts the layout: `off` is a value, not a state that hides fields.
//
// On ok the card re-bases from the answer, shows one toast through the root and
// dispatches the bubbling `pg-settings-saved`; a refusal lands on its field
// (`settings.err.time` for the time, `settings.err.choice` for the weekday or the
// mode) through `scheduleRefusalView`.
import { LitElement, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { settingsCardStyles } from "../styles/settings.ts";
import { fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  getLearningSettings,
  rawCode,
  saveScheduleSettings,
  type HomeAssistant,
  type LearningSettingsState,
  type ScheduleSettingsValues,
} from "../lib/api.ts";
import {
  isDirty,
  rebaseOnRead,
  scheduleRefusalView,
  type SettingsCard,
  type SettingsRefusalView,
} from "../lib/settings-view.ts";
import "./pg-banner.ts";
import "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

/** The read state of the card's own read (S70). */
type CardLoadState = "loading" | "ready" | "error" | "not_loaded";

/** The seven weekday codes, Monday first (the order the card lists them in). */
const WEEKDAY_CODES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;

const MODES = ["off", "weekly"] as const;

const HEADING_ID = "settings-schedule-heading";
const MODE_ID = "settings-schedule-mode";
const WEEKDAY_ID = "settings-schedule-weekday";
const TIME_ID = "settings-schedule-time";

/** The stored time as the `HH:MM` a `<input type="time">` shows (D-10). */
function toClockValue(stored: unknown): string {
  const text = typeof stored === "string" ? stored : "";
  const match = /^\d{1,2}:\d{2}/.exec(text);
  return match === null ? "" : match[0].padStart(5, "0");
}

/** The localized long name of weekday `index` (0 = Monday), in `lang`. */
function weekdayName(lang: Lang, index: number): string {
  // 2024-01-01 is a Monday, so Date.UTC(2024, 0, 1 + index) is that weekday; UTC
  // keeps the name stable whatever the host's zone is.
  return new Intl.DateTimeFormat(lang, {
    weekday: "long",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(2024, 0, 1 + index)));
}

export class PgSettingsScheduleCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    offline: { type: Boolean },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare offline: boolean;

  private _loadState: CardLoadState = "loading";
  private _card: SettingsCard<ScheduleSettingsValues, Record<string, never>> = {
    values: { schedule: "off", schedule_weekday: "sun", schedule_time: "" },
    token: "",
    draft: { schedule: "off", schedule_weekday: "sun", schedule_time: "" },
    readOnly: {},
  };
  private _pending = false;
  private _refusal: SettingsRefusalView | null = null;

  static styles = [tokens, settingsCardStyles, fieldStyles];

  connectedCallback(): void {
    super.connectedCallback();
    void this.refresh();
  }

  private _lang(): Lang {
    return this.lang ?? "en";
  }

  private _tz(): string {
    return this.hass?.config?.time_zone ?? "UTC";
  }

  private _locked(): boolean {
    return this._pending === true || this.offline === true;
  }

  private _dirty(): boolean {
    return isDirty(
      this._card.draft as Record<string, unknown>,
      this._card.values as Record<string, unknown>,
    );
  }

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
      const values = this._draftFrom(result.state.values);
      const read = { values, token: result.state.expect.schedule, readOnly: {} };
      this._card =
        options.force === true
          ? { values, token: read.token, draft: { ...values }, readOnly: {} }
          : rebaseOnRead(this._card, read);
      this._loadState = "ready";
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

  private _draftFrom(values: LearningSettingsState["values"]): ScheduleSettingsValues {
    return {
      schedule: typeof values.schedule === "string" ? values.schedule : "off",
      schedule_weekday:
        typeof values.schedule_weekday === "string" ? values.schedule_weekday : "sun",
      schedule_time: toClockValue(values.schedule_time),
    };
  }

  private _onRetry = (): void => {
    this._loadState = "loading";
    this.requestUpdate();
    void this.refresh();
  };

  private _onField = (field: keyof ScheduleSettingsValues, event: Event): void => {
    const control = event.target as HTMLInputElement | HTMLSelectElement;
    this._card = {
      ...this._card,
      draft: { ...this._card.draft, [field]: control.value },
    };
    // Editing that field clears its own refusal (S71); nothing is sent.
    if (this._refusal?.kind === "field" && this._refusal.field === field) {
      this._refusal = null;
    }
    this.requestUpdate();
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
    this._pending = true;
    this._refusal = null;
    this.requestUpdate();
    try {
      const draft = this._card.draft;
      const result = await saveScheduleSettings(
        this.hass,
        {
          schedule: draft.schedule,
          schedule_weekday: draft.schedule_weekday,
          // The input shows HH:MM; the stored shape is HH:MM:SS.
          schedule_time: `${draft.schedule_time}:00`,
        },
        this._card.token,
      );
      if (result.ok) {
        this._applyAnswer(result.state);
        this._toast("settings.toast.schedule_saved");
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

  private _applyAnswer(state: LearningSettingsState): void {
    const values = this._draftFrom(state.values);
    this._card = {
      values,
      token: state.expect.schedule,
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
    const view = scheduleRefusalView(code, field);
    this._refusal = view;
    this.requestUpdate();
    if (view.kind === "field" && view.field !== null) {
      void this._focus(`[data-field="${view.field}"]`);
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
        detail: { section: "schedule" },
        bubbles: true,
        composed: true,
      }),
    );
  }

  /** The note under one field: its error while refused, else its hint (S71). */
  private _note(lang: Lang, field: string, hint: string): { text: string; error: boolean } {
    if (this._refusal?.kind === "field" && this._refusal.field === field) {
      return {
        text: t(lang, this._refusal.key, this._refusal.params),
        error: true,
      };
    }
    return { text: hint, error: false };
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
      <pg-button
        variant="text"
        .label=${t(lang, "error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`;
  }

  private _renderMode(lang: Lang) {
    const note = this._note(lang, "schedule", "");
    const invalid = this._refusal?.kind === "field" && this._refusal.field === "schedule";
    return html`<div class="field-row">
      <label class="pg-label" for=${MODE_ID}>${t(lang, "settings.schedule.mode")}</label>
      <select
        id=${MODE_ID}
        data-field="schedule"
        aria-invalid=${invalid ? "true" : nothing}
        @change=${(event: Event) => this._onField("schedule", event)}
      >
        ${MODES.map(
          (mode) => html`<option
            value=${mode}
            ?selected=${this._card.draft.schedule === mode}
          >
            ${t(lang, mode === "off" ? "settings.schedule.off" : "settings.schedule.weekly")}
          </option>`,
        )}
      </select>
      ${note.error
        ? html`<p class="field-error pg-label">${note.text}</p>`
        : nothing}
    </div>`;
  }

  private _renderWeekday(lang: Lang) {
    const note = this._note(lang, "schedule_weekday", t(lang, "settings.schedule.when_hint"));
    const invalid =
      this._refusal?.kind === "field" && this._refusal.field === "schedule_weekday";
    return html`<div class="field-row">
      <label class="pg-label" for=${WEEKDAY_ID}>${t(lang, "settings.schedule.weekday")}</label>
      <select
        id=${WEEKDAY_ID}
        data-field="schedule_weekday"
        aria-describedby="settings-schedule-weekday-note"
        aria-invalid=${invalid ? "true" : nothing}
        @change=${(event: Event) => this._onField("schedule_weekday", event)}
      >
        ${WEEKDAY_CODES.map(
          (code, index) => html`<option
            value=${code}
            ?selected=${this._card.draft.schedule_weekday === code}
          >
            ${weekdayName(lang, index)}
          </option>`,
        )}
      </select>
      <p
        class=${note.error ? "field-error pg-label" : "field-hint pg-label"}
        id="settings-schedule-weekday-note"
      >
        ${note.text}
      </p>
    </div>`;
  }

  private _renderTime(lang: Lang) {
    const hint = t(lang, "settings.schedule.tz_hint", { tz: this._tz() });
    const note = this._note(lang, "schedule_time", hint);
    const invalid = this._refusal?.kind === "field" && this._refusal.field === "schedule_time";
    return html`<div class="field-row">
      <label class="pg-label" for=${TIME_ID}>${t(lang, "settings.schedule.time")}</label>
      <input
        type="time"
        id=${TIME_ID}
        data-field="schedule_time"
        autocomplete="off"
        .value=${this._card.draft.schedule_time}
        aria-describedby="settings-schedule-time-note"
        aria-invalid=${invalid ? "true" : nothing}
        @input=${(event: Event) => this._onField("schedule_time", event)}
      />
      <p
        class=${note.error ? "field-error pg-label" : "field-hint pg-label"}
        id="settings-schedule-time-note"
      >
        ${note.text}
      </p>
    </div>`;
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
        ${t(lang, "settings.schedule.heading")}
      </h3>
      <p class="lead pg-body">${t(lang, "settings.schedule.lead")}</p>
      <fieldset ?disabled=${this._pending === true}>
        <div class="fields">
          ${this._renderMode(lang)} ${this._renderWeekday(lang)} ${this._renderTime(lang)}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending === true
            ? t(lang, "settings.save.pending")
            : t(lang, "settings.schedule.cta")}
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

if (!customElements.get("pg-settings-schedule-card")) {
  customElements.define("pg-settings-schedule-card", PgSettingsScheduleCard);
}
