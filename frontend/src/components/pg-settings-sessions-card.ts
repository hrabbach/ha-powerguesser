// `pg-settings-sessions-card`: the Plug sessions card (Phase 22, plan 22-10;
// SET-05; D-10, D-23, D-24; UI-SPEC S70, S71, S78).
//
// Self-contained (D-14): the card owns its own read, its draft and its write; the
// Devices tab only mounts it and its own save re-reads the card from the answer.
// It renders codes and plain labels only and composes every sentence from the
// string tables. There is NO `expect` token (owner decision D-23): a session
// start and end are guarded by the server's review lock and their typed refusals,
// so the card has no stale banner and the End control has no confirm dialog.
//
// The start form's plug select is the server's bounded, sorted power-sensor list
// (the plan 22-09 list, `settings.choices.truncated` note when cut) and ends with
// an "Other sensor" option (owner decision D-24) whose entity ID input is sent as
// the plug and validated by the SERVER with the same rules as a picked one, so the
// panel never judges an id itself.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { settingsCardStyles } from "../styles/settings.ts";
import { fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatWhen } from "../lib/format.ts";
import { focusResolved } from "../lib/focus.ts";
import {
  endSession,
  getSessions,
  rawCode,
  startSession,
  type HomeAssistant,
  type PhaseChoice,
  type SessionTarget,
  type SessionsState,
} from "../lib/api.ts";
import {
  PHASE_OTHER,
  endReasonKey,
  phaseOptions,
  sensorFieldValue,
  settingsRefusalView,
  type PhaseOption,
  type SettingsRefusalView,
} from "../lib/settings-view.ts";
import "./pg-banner.ts";
import "./pg-button.ts";
import "./pg-notice.ts";
import type { StringKey } from "../i18n/en.ts";

/** The read state of the card's own read (S70). */
type CardLoadState = "loading" | "ready" | "error" | "not_loaded";

/** The card's start-form draft: the plug choice + typed id, the target and the
 *  planned end (a naive datetime-local string sent as typed). */
interface SessionDraft {
  plug: string;
  plug_text: string;
  target: string;
  end: string;
}

const EMPTY_DRAFT: SessionDraft = { plug: "", plug_text: "", target: "", end: "" };

const HEADING_ID = "settings-sessions-heading";
const PLUG_SELECT_ID = "settings-sessions-plug";
const PLUG_TEXT_ID = "settings-sessions-plug-text";
const TARGET_SELECT_ID = "settings-sessions-target";
const END_INPUT_ID = "settings-sessions-end";

export class PgSettingsSessionsCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    // The HA time zone from `hass.config.time_zone` (UI-SPEC Data rules).
    tz: { type: String },
    offline: { type: Boolean },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare tz: string;
  declare offline: boolean;

  private _loadState: CardLoadState = "loading";
  private _state: SessionsState | null = null;
  private _draft: SessionDraft = { ...EMPTY_DRAFT };
  private _pending = false;
  /** The id of the session whose End write is in flight, or null. */
  private _ending: string | null = null;
  private _refusal: SettingsRefusalView | null = null;

  static styles = [
    tokens,
    settingsCardStyles,
    fieldStyles,
    css`
      .heading {
        scroll-margin-top: 16px;
      }

      .block {
        margin-top: 24px;
      }

      .subheading {
        margin: 0;
        font-weight: 500;
      }

      .rows {
        margin-top: 8px;
      }

      .row {
        display: flex;
        align-items: center;
        gap: 16px;
        min-height: 44px;
        padding-block: 8px;
        border-bottom: 1px solid var(--pg-divider);
      }

      .row-text {
        min-width: 0;
        flex: 1 1 auto;
      }

      .row-title {
        margin: 0;
        font-weight: 500;
        /* A plug or target label is server-derived text: it wraps anywhere and
           never widens the row (S78 E7 long-text, the S61 binding rule). */
        overflow-wrap: anywhere;
      }

      .row-meta {
        margin: 4px 0 0;
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      /* Below 560 the row's action drops under the text, full width (S78
         "Long text / German": "below 560 the row buttons drop under the text
         full width", the S58 list pattern). The column's stretch cross-axis makes
         the pg-button host full width, whose inner control is 100 %. */
      @container (max-width: 559px) {
        .row {
          flex-direction: column;
          align-items: stretch;
        }
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .fields {
        margin-top: 16px;
      }

      .list-notes {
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

  /** The plug the start form would send (`null` when nothing usable is chosen). */
  private _plugValue(): string | null {
    return sensorFieldValue(this._draft.plug, this._draft.plug_text);
  }

  /** Whether both selects have a value (Other counts only with a non-empty id). */
  private _canStart(): boolean {
    return this._plugValue() !== null && this._draft.target !== "";
  }

  async refresh(): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      const result = await getSessions(this.hass);
      if (!result.ok) {
        this._fail(result.refused.code);
        this.requestUpdate();
        return;
      }
      this._state = result.state;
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

  private _onRetry = (): void => {
    this._loadState = "loading";
    this.requestUpdate();
    void this.refresh();
  };

  private _onPlugSelect(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this._draft = { ...this._draft, plug: value };
    if (this._refusal?.kind === "field" && this._refusal.field === "plug") {
      this._refusal = null;
    }
    this.requestUpdate();
  }

  private _onPlugText(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this._draft = { ...this._draft, plug_text: value };
    if (this._refusal?.kind === "field" && this._refusal.field === "plug") {
      this._refusal = null;
    }
    this.requestUpdate();
  }

  private _onTarget(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this._draft = { ...this._draft, target: value };
    if (this._refusal?.kind === "field" && this._refusal.field === "target") {
      this._refusal = null;
    }
    this.requestUpdate();
  }

  private _onEndInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this._draft = { ...this._draft, end: value };
    if (this._refusal?.kind === "field" && this._refusal.field === "end") {
      this._refusal = null;
    }
    this.requestUpdate();
  }

  private _onStart = async (): Promise<void> => {
    if (
      this._pending ||
      this.offline === true ||
      this.hass === undefined ||
      this._loadState !== "ready" ||
      !this._canStart()
    ) {
      return;
    }
    const plug = this._plugValue();
    if (plug === null) {
      return;
    }
    this._pending = true;
    this._refusal = null;
    this.requestUpdate();
    try {
      const result = await startSession(this.hass, {
        plug,
        target: this._draft.target,
        end: this._draft.end === "" ? null : this._draft.end,
      });
      if (result.ok) {
        this._state = result.state;
        // The form resets and the focus STAYS on the Start button (S78). The
        // button is outside the fieldset and `pg-button` renders `aria-disabled`,
        // never the native `disabled`, so it keeps the focus the click gave it;
        // moving it here (the old `_focus("#settings-sessions-plug")`) pointed at
        // a `<select>` still inside the disabled fieldset — a no-op that dropped
        // focus to `<body>` (22-UI-REVIEW sibling S2).
        this._draft = { ...EMPTY_DRAFT };
        this._toast("settings.toast.session_started");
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

  private _onEnd = async (sessionId: string): Promise<void> => {
    if (
      this._ending !== null ||
      this.offline === true ||
      this.hass === undefined ||
      this._loadState !== "ready"
    ) {
      return;
    }
    this._ending = sessionId;
    this._refusal = null;
    this.requestUpdate();
    try {
      const result = await endSession(this.hass, sessionId);
      if (result.ok) {
        this._state = result.state;
        this._toast("settings.toast.session_ended");
        // Focus the next row's control, or the first start field when none is
        // left. `focusResolved` drills into the `pg-button` host for its inner
        // `<button>` (a host focus is a no-op — 22-UI-REVIEW sibling S1); the
        // plug `<select>` fallback is focused directly (no shadow root).
        const nextSelector =
          this._state.active.length > 0
            ? ".row[data-session] pg-button"
            : `#${PLUG_SELECT_ID}`;
        void this._focus(nextSelector);
      } else if (result.refused.code === "target_gone") {
        // The session was already ended elsewhere (owner decision D-25): re-read
        // both lists, so the row leaves, and show the notice, focused.
        await this.refresh();
        this._refusal = {
          kind: "banner",
          field: null,
          key: "settings.sessions.end_gone",
          params: {},
        };
        void this._focus(".refusal");
      } else {
        this._showRefusal(result.refused.code, result.refused.field);
      }
    } catch (err) {
      this._showRefusal(rawCode(err), null);
    } finally {
      this._ending = null;
      this.requestUpdate();
    }
  };

  private _onReload = (): void => {
    this._refusal = null;
    this.requestUpdate();
    void this.refresh().then(() => {
      void this._focus("#" + HEADING_ID);
    });
  };

  private _showRefusal(code: string, field: string | null): void {
    const view = settingsRefusalView(code, field);
    this._refusal = view;
    this.requestUpdate();
    if (view.kind === "field" && view.field !== null) {
      const selector =
        view.field === "plug" && this._draft.plug === PHASE_OTHER
          ? `#${PLUG_TEXT_ID}`
          : view.field === "plug"
            ? `#${PLUG_SELECT_ID}`
            : view.field === "target"
              ? `#${TARGET_SELECT_ID}`
              : `#${END_INPUT_ID}`;
      void this._focus(selector);
      return;
    }
    if (view.kind === "banner") {
      void this._focus(".refusal");
    }
  }

  private async _focus(selector: string): Promise<HTMLElement | null> {
    await this.updateComplete;
    return focusResolved(this.renderRoot, selector);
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

  private _when(ms: number | null): string {
    return formatWhen(ms, this.tz, this._lang()) ?? t(this._lang(), "common.na");
  }

  private _plugOptions(): PhaseOption[] {
    return phaseOptions((this._state?.plugs ?? []) as PhaseChoice[], null);
  }

  private _plugOptionLabel(lang: Lang, option: PhaseOption): string {
    if (option.kind === "none") {
      return t(lang, "settings.sessions.pick");
    }
    if (option.kind === "listed") {
      return option.label ?? option.value;
    }
    return t(lang, "settings.choices.other");
  }

  private _targetOptions(): { candidates: SessionTarget[]; devices: SessionTarget[] } {
    const targets: SessionTarget[] = this._state?.targets ?? [];
    return {
      candidates: targets.filter((target) => target.kind === "candidate"),
      devices: targets.filter((target) => target.kind === "device"),
    };
  }

  private _fieldError(key: string): boolean {
    return this._refusal?.kind === "field" && this._refusal.field === key;
  }

  private _renderRefusalText(lang: Lang): string | null {
    const refusal = this._refusal;
    if (refusal === null || refusal.kind !== "field" || refusal.field === null) {
      return null;
    }
    return t(lang, refusal.key, refusal.params);
  }

  private _renderRunning(lang: Lang) {
    const rows = this._state?.active ?? [];
    return html`<section class="block">
      <h4 class="subheading pg-body">${t(lang, "settings.sessions.active.heading")}</h4>
      ${rows.length === 0
        ? html`<p class="empty pg-body">${t(lang, "settings.sessions.active.empty")}</p>`
        : html`<div class="rows">
            ${rows.map(
              (row) => html`<div class="row" data-session=${row.id}>
                <div class="row-text">
                  <p class="row-title pg-body">
                    ${row.target_label ?? t(lang, "settings.sessions.target_gone")}
                  </p>
                  <p class="row-meta pg-label">
                    ${row.plug_label ?? ""} ·
                    ${t(lang, "settings.sessions.started", {
                      when: this._when(row.started_ms),
                    })}${row.planned_end_ms !== null
                      ? html` · ${t(lang, "settings.sessions.ends", {
                          when: this._when(row.planned_end_ms),
                        })}`
                      : nothing}
                  </p>
                </div>
                <pg-button
                  variant="outlined"
                  .label=${this._ending === row.id
                    ? t(lang, "settings.sessions.end.pending")
                    : t(lang, "settings.sessions.end")}
                  .ariaLabel=${t(lang, "settings.sessions.end_aria", {
                    target: row.target_label ?? t(lang, "settings.sessions.target_gone"),
                  })}
                  .disabled=${this._ending !== null || this.offline === true}
                  @click=${() => this._onEnd(row.id)}
                ></pg-button>
              </div>`,
            )}
          </div>`}
    </section>`;
  }

  private _renderHistory(lang: Lang) {
    const rows = this._state?.history ?? [];
    return html`<section class="block">
      <h4 class="subheading pg-body">${t(lang, "settings.sessions.history.heading")}</h4>
      ${rows.length === 0
        ? html`<p class="empty pg-body">${t(lang, "settings.sessions.history.empty")}</p>`
        : html`<div class="rows">
            ${rows.map(
              (row) => html`<div class="row" data-history=${row.id}>
                <div class="row-text">
                  <p class="row-title pg-body">
                    ${row.target_label ?? t(lang, "settings.sessions.target_gone")}
                  </p>
                  <p class="row-meta pg-label">
                    ${row.plug_label ?? ""} ·
                    ${t(lang, "settings.sessions.range", {
                      start: this._when(row.started_ms),
                      end: this._when(row.ended_ms),
                    })} ·
                    ${t(lang, endReasonKey(row.end_reason))}
                  </p>
                </div>
              </div>`,
            )}
            ${this._state?.history_truncated
              ? html`<p class="field-hint pg-label">${t(lang, "settings.sessions.truncated")}</p>`
              : nothing}
          </div>`}
    </section>`;
  }

  private _renderStart(lang: Lang) {
    const targets = this._targetOptions();
    const plugChoice = this._draft.plug;
    const plugError = this._fieldError("plug");
    const plugErrorText = plugError ? this._renderRefusalText(lang) : null;
    const targetError = this._fieldError("target");
    const endError = this._fieldError("end");
    return html`<section class="block">
      <h4 class="subheading pg-body">${t(lang, "settings.sessions.start.heading")}</h4>
      <fieldset ?disabled=${this._pending === true}>
        <div class="fields">
          <div class="field-row">
            <label class="pg-label" for=${PLUG_SELECT_ID}>${t(lang, "settings.sessions.plug")}</label>
            <select
              id=${PLUG_SELECT_ID}
              data-field="plug"
              aria-invalid=${plugError ? "true" : nothing}
              @change=${this._onPlugSelect}
            >
              ${this._plugOptions().map(
                (option) => html`<option
                  value=${option.value}
                  ?disabled=${option.kind === "none"}
                  ?selected=${option.value === plugChoice}
                >
                  ${this._plugOptionLabel(lang, option)}
                </option>`,
              )}
            </select>
            <div class="list-notes">
              ${this._state?.plugs_truncated
                ? html`<p class="field-hint pg-label">${t(lang, "settings.choices.truncated")}</p>`
                : nothing}
            </div>
            ${plugChoice === PHASE_OTHER
              ? html`<div class="field-row entity-input">
                  <label class="pg-label" for=${PLUG_TEXT_ID}>${t(lang, "settings.choices.entity_id")}</label>
                  <input
                    type="text"
                    id=${PLUG_TEXT_ID}
                    data-field="plug"
                    autocomplete="off"
                    autocapitalize="off"
                    spellcheck="false"
                    aria-invalid=${plugError ? "true" : nothing}
                    .value=${this._draft.plug_text}
                    @input=${this._onPlugText}
                  />
                  <p class="field-hint pg-label">${t(lang, "settings.choices.entity_id.hint")}</p>
                </div>`
              : nothing}
            ${plugErrorText !== null
              ? html`<p class="field-error-block pg-label">${plugErrorText}</p>`
              : nothing}
          </div>

          <div class="field-row">
            <label class="pg-label" for=${TARGET_SELECT_ID}>${t(lang, "settings.sessions.target")}</label>
            <select
              id=${TARGET_SELECT_ID}
              data-field="target"
              aria-invalid=${targetError ? "true" : nothing}
              @change=${this._onTarget}
            >
              <option value="" disabled ?selected=${this._draft.target === ""}>
                ${t(lang, "settings.sessions.pick")}
              </option>
              <optgroup label=${t(lang, "settings.sessions.group.candidates")}>
                ${targets.candidates.map(
                  (target) => html`<option
                    value=${target.value}
                    ?selected=${target.value === this._draft.target}
                  >
                    ${target.label ?? target.value}
                  </option>`,
                )}
              </optgroup>
              <optgroup label=${t(lang, "settings.sessions.group.devices")}>
                ${targets.devices.map(
                  (target) => html`<option
                    value=${target.value}
                    ?selected=${target.value === this._draft.target}
                  >
                    ${target.label ?? target.value}
                  </option>`,
                )}
              </optgroup>
            </select>
            ${targetError
              ? html`<p class="field-error-block pg-label">${this._renderRefusalText(lang)}</p>`
              : nothing}
          </div>

          <div class="field-row">
            <label class="pg-label" for=${END_INPUT_ID}>${t(lang, "settings.sessions.end_at")}</label>
            <input
              type="datetime-local"
              id=${END_INPUT_ID}
              data-field="end"
              autocomplete="off"
              aria-invalid=${endError ? "true" : nothing}
              .value=${this._draft.end}
              @input=${this._onEndInput}
            />
            <p class="field-hint pg-label">
              ${t(lang, "settings.sessions.end.hint", { tz: this.tz })}
            </p>
            ${endError
              ? html`<p class="field-error-block pg-label">${this._renderRefusalText(lang)}</p>`
              : nothing}
          </div>
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending === true
            ? t(lang, "settings.sessions.cta.pending")
            : t(lang, "settings.sessions.cta")}
          .description=${this._canStart()
            ? ""
            : t(lang, "settings.sessions.reason_pick")}
          .disabled=${this._locked() || !this._canStart()}
          @click=${this._onStart}
        ></pg-button>
      </div>
    </section>`;
  }

  private _renderTrailing(lang: Lang) {
    const view = this._refusal;
    if (view === null || view.kind === "field") {
      return nothing;
    }
    // Sessions carry no expect token (D-23), so there is no stale banner: an
    // unexpected conflict still prints through the shared banner as a fallback.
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
    return html`<section class="card" aria-busy=${this._pending === true ? "true" : nothing}>
      <h3 class="heading pg-heading" id=${HEADING_ID} tabindex="-1">
        ${t(lang, "settings.sessions.heading")}
      </h3>
      <p class="lead pg-body">${t(lang, "settings.sessions.lead")}</p>
      ${this._renderRunning(lang)} ${this._renderStart(lang)} ${this._renderHistory(lang)}
      <div class="trailing">${this._renderTrailing(lang)}</div>
    </section>`;
  }
}

if (!customElements.get("pg-settings-sessions-card")) {
  customElements.define("pg-settings-sessions-card", PgSettingsSessionsCard);
}
