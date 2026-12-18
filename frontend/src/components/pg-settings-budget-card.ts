// `pg-settings-budget-card`: the Token and cost limits card (Phase 22; SET-03;
// D-08, D-10, D-13, D-14; UI-SPEC S70, S71, S74).
//
// Self-contained (D-14): the card owns its read, its draft, its held `budget`
// `expect` token and its write; the Training tab only mounts it, fans a re-read
// out to it and re-reads `learning/state` when it reports a save. It renders codes
// and numbers only and composes every sentence from the string tables.
//
// Three `fieldset` groups (per call/run, per month, prices and the cost limit)
// whose eight fields are `type="text"` with an `inputmode` — never a native number
// control, so no scroll wheel or spinner can change a cap, and no `min`, `max`,
// `step` or `pattern` attribute: the server is the only judge of a range (S71,
// D-10). Each field's one note slot carries the allowed range from the server's
// own `limits` (`settings.range`), replaced by the error sentence when that field
// is refused.
//
// The only client-side refusal is a syntax check: unparseable text blocks Save
// with `settings.err.number` on that field and focus on it. A blank optional price
// or limit is legal and travels as `null` (the server pops the key); a blank
// required cap travels as `null` too and the server refuses it
// `value_out_of_range`. On ok the card re-bases from the answer, shows one toast
// through the root and dispatches the bubbling `pg-settings-saved`.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { settingsCardStyles } from "../styles/settings.ts";
import { fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { createFocusRequest, focusStateBlock } from "../lib/focus.ts";
import {
  getLearningSettings,
  rawCode,
  saveBudgetSettings,
  type BudgetSettingsValues,
  type HomeAssistant,
  type LearningLimits,
  type LearningSettingsState,
} from "../lib/api.ts";
import {
  budgetRefusalView,
  isDirty,
  rebaseOnRead,
  type RefusalRange,
  type SettingsCard,
  type SettingsRefusalView,
} from "../lib/settings-view.ts";
import {
  formatCount,
  formatInputNumber,
  parseInputNumber,
} from "../lib/format.ts";
import "./pg-banner.ts";
import "./pg-button.ts";
import type { StringKey } from "../i18n/en.ts";

/** The read state of the card's own read (S70). */
type CardLoadState = "loading" | "ready" | "error" | "not_loaded";

/** One numeric field: its option key, its label key and whether it is a decimal. */
interface BudgetField {
  field: string;
  label: StringKey;
  decimal: boolean;
}

/** One S74 fieldset group: its legend key and its fields, in tab order. */
interface BudgetGroup {
  legend: StringKey;
  fields: readonly BudgetField[];
}

const GROUPS: readonly BudgetGroup[] = [
  {
    legend: "settings.budget.group.run",
    fields: [
      { field: "max_tokens_per_call", label: "settings.budget.max_call", decimal: false },
      { field: "run_input_tokens", label: "settings.budget.run_in", decimal: false },
      { field: "run_output_tokens", label: "settings.budget.run_out", decimal: false },
    ],
  },
  {
    legend: "settings.budget.group.month",
    fields: [
      { field: "month_input_tokens", label: "settings.budget.month_in", decimal: false },
      { field: "month_output_tokens", label: "settings.budget.month_out", decimal: false },
    ],
  },
  {
    legend: "settings.budget.group.price",
    fields: [
      { field: "price_input_per_1m", label: "settings.budget.price_in", decimal: true },
      { field: "price_output_per_1m", label: "settings.budget.price_out", decimal: true },
      { field: "month_cost_limit", label: "settings.budget.limit", decimal: true },
    ],
  },
];

const ALL_FIELDS: readonly BudgetField[] = GROUPS.flatMap((group) => group.fields);

/** The draft is the raw text of each field, so a refused field keeps what was typed. */
type BudgetDraft = Record<string, string>;

const HEADING_ID = "settings-budget-heading";
const FIELD_ID = (field: string): string => `settings-budget-${field}`;
const NOTE_ID = (field: string): string => `settings-budget-note-${field}`;

export class PgSettingsBudgetCard extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    offline: { type: Boolean },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare offline: boolean;

  private _loadState: CardLoadState = "loading";
  // A focus request that arrives while the first read is open runs again once that
  // read has ended (D-09; shared with the LLM endpoint card through lib/focus.ts).
  private _focusRequest = createFocusRequest({
    loading: () => this._loadState === "loading",
    run: (kind) => this._runFocus(kind),
  });
  private _card: SettingsCard<BudgetDraft, Record<string, never>> = {
    values: {},
    token: "",
    draft: {},
    readOnly: {},
  };
  private _limits: LearningLimits = {};
  private _pending = false;
  private _refusal: SettingsRefusalView | null = null;

  static styles = [
    tokens,
    settingsCardStyles,
    fieldStyles,
    css`
      .field-row input[type="text"] {
        max-width: 240px;
      }

      /* An in-panel navigation (S81) puts the heading at the top of the viewport,
         leaving 16 px of the previous card visible. No smooth behaviour: the scroll
         is instant, so it is instant under reduced motion too. */
      .heading {
        scroll-margin-top: 16px;
      }
    `,
  ];

  /** Focus this card from an in-panel navigation (S81; Plan 22-05, A-9).
   *
   *  Scrolls the heading to the top of the viewport (`block: "start"`) and focuses
   *  it. While the card is still loading the focus goes to its placeholder at once
   *  and, once the first read has ended, to the heading (D-09); when the read failed
   *  it ends on the Try again button, or on the state block, which carries
   *  `tabindex="-1"` (`lib/focus.ts`, one rule for both cards). */
  focusTarget(kind: string): void {
    this._focusRequest.request(kind);
  }

  private async _runFocus(_kind: string): Promise<void> {
    await this.updateComplete;
    const heading = this.renderRoot.querySelector<HTMLElement>(`#${HEADING_ID}`);
    if (heading !== null) {
      heading.scrollIntoView({ block: "start" });
      heading.focus();
      return;
    }
    await focusStateBlock(this.renderRoot);
  }

  connectedCallback(): void {
    super.connectedCallback();
    void this.refresh();
  }

  disconnectedCallback(): void {
    this._focusRequest.drop();
    super.disconnectedCallback();
  }

  private _lang(): Lang {
    return this.lang ?? "en";
  }

  /** A write in flight or a dead connection: the fieldset locks and Save is
   *  `aria-disabled` and focusable (S71). */
  private _locked(): boolean {
    return this._pending === true || this.offline === true;
  }

  private _dirty(): boolean {
    return isDirty(this._card.draft, this._card.values);
  }

  /** The card's own read (S70): a pristine card takes the read's values and token,
   *  a dirty card keeps its draft and its held token (`rebaseOnRead`). `force` is
   *  the "Reload section" path: it takes the server's values and token whatever the
   *  draft says. */
  async refresh(options: { force?: boolean } = {}): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      const result = await getLearningSettings(this.hass);
      if (!result.ok) {
        this._fail(result.refused.code);
        this.requestUpdate();
        this._focusRequest.settled();
        return;
      }
      this._limits = result.state.limits ?? {};
      const values = this._draftFrom(result.state.values);
      const read = { values, token: result.state.expect.budget, readOnly: {} };
      this._card =
        options.force === true
          ? { values, token: read.token, draft: { ...values }, readOnly: {} }
          : rebaseOnRead(this._card, read);
      this._loadState = "ready";
    } catch (err) {
      this._fail(rawCode(err));
    }
    this.requestUpdate();
    this._focusRequest.settled();
  }

  /** A failed read only replaces the page while nothing is shown yet (S70). */
  private _fail(code: string): void {
    if (this._loadState !== "ready") {
      this._loadState = code === "not_loaded" ? "not_loaded" : "error";
    }
  }

  /** The eight fields' text, rendered for the input (locale mark, no grouping). */
  private _draftFrom(values: LearningSettingsState["values"]): BudgetDraft {
    const lang = this._lang();
    const out: BudgetDraft = {};
    for (const field of ALL_FIELDS) {
      const raw = values[field.field];
      const n =
        typeof raw === "number"
          ? raw
          : raw === null || raw === undefined
            ? null
            : Number(raw);
      out[field.field] = formatInputNumber(lang, n);
    }
    return out;
  }

  /** One bound of a field's range, formatted for its kind (counts group through
   *  `formatCount`; prices and the limit use the locale decimal and no grouping). */
  private _rangeText(field: BudgetField, n: number): string {
    return field.decimal
      ? formatInputNumber(this._lang(), n)
      : (formatCount(this._lang(), n) ?? String(n));
  }

  /** The allowed range of one field from the server's limits, or null. */
  private _rangeFor(fieldKey: string): RefusalRange | null {
    const limit = this._limits[fieldKey];
    const field = ALL_FIELDS.find((entry) => entry.field === fieldKey);
    if (limit === undefined || field === undefined) {
      return null;
    }
    return {
      min: this._rangeText(field, limit.min),
      max: this._rangeText(field, limit.max),
    };
  }

  /** The field's hint: the server's range plus the words for an optional price or
   *  limit (S74). */
  private _hint(lang: Lang, field: BudgetField): string {
    const range = this._rangeFor(field.field);
    const text =
      range === null
        ? ""
        : t(lang, "settings.range", { min: range.min, max: range.max });
    const extra =
      field.field === "month_cost_limit"
        ? t(lang, "settings.budget.limit.hint")
        : field.decimal
          ? t(lang, "settings.budget.price.hint")
          : "";
    return extra === "" ? text : `${text} ${extra}`;
  }

  private _onRetry = (): void => {
    this._loadState = "loading";
    this.requestUpdate();
    void this.refresh();
  };

  private _onInput = (field: string, event: Event): void => {
    const input = event.target as HTMLInputElement;
    this._card = { ...this._card, draft: { ...this._card.draft, [field]: input.value } };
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
    const payload: Record<string, number | null> = {};
    let invalid: string | null = null;
    for (const field of ALL_FIELDS) {
      const parsed = parseInputNumber(this._card.draft[field.field] ?? "");
      if (typeof parsed === "number" && Number.isNaN(parsed)) {
        invalid = invalid ?? field.field;
        continue;
      }
      // `null` is a blank field: unset for an optional price or limit, refused by
      // the server for a required cap. Everything else is sent as typed.
      payload[field.field] = parsed;
    }
    if (invalid !== null) {
      // The only client-side refusal, and a syntax check — never a range rule.
      this._refusal = {
        kind: "field",
        field: invalid,
        key: "settings.err.number",
        params: {},
      };
      this.requestUpdate();
      void this._focus(`input[data-field="${invalid}"]`);
      return;
    }
    this._pending = true;
    this._refusal = null;
    this.requestUpdate();
    try {
      const result = await saveBudgetSettings(
        this.hass,
        payload as unknown as BudgetSettingsValues,
        this._card.token,
      );
      if (result.ok) {
        this._applyAnswer(result.state);
        this._toast("settings.toast.budget_saved");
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

  /** Re-base the card from a save answer: the server's values and token, never a
   *  second read (D-13). */
  private _applyAnswer(state: LearningSettingsState): void {
    this._limits = state.limits ?? this._limits;
    const values = this._draftFrom(state.values);
    this._card = {
      values,
      token: state.expect.budget,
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
    const view = budgetRefusalView(code, field, (name) => this._rangeFor(name));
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

  /** Tell the tab this section was saved, so it re-reads the shared read model. */
  private _saved(): void {
    this.dispatchEvent(
      new CustomEvent("pg-settings-saved", {
        detail: { section: "budget" },
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _noteText(lang: Lang, field: BudgetField): { text: string; error: boolean } {
    if (this._refusal?.kind === "field" && this._refusal.field === field.field) {
      return {
        text: t(lang, this._refusal.key, this._refusal.params),
        error: true,
      };
    }
    return { text: this._hint(lang, field), error: false };
  }

  private _renderField(lang: Lang, field: BudgetField) {
    const invalid =
      this._refusal?.kind === "field" && this._refusal.field === field.field;
    const note = this._noteText(lang, field);
    const inputmode = field.decimal ? "decimal" : "numeric";
    return html`<div class="field-row">
      <label class="pg-label" for=${FIELD_ID(field.field)}>${t(lang, field.label)}</label>
      <input
        type="text"
        id=${FIELD_ID(field.field)}
        data-field=${field.field}
        inputmode=${inputmode}
        autocomplete="off"
        .value=${this._card.draft[field.field] ?? ""}
        aria-describedby=${NOTE_ID(field.field)}
        aria-invalid=${invalid ? "true" : nothing}
        @input=${(event: Event) => this._onInput(field.field, event)}
      />
      <p class=${note.error ? "field-error pg-label" : "field-hint pg-label"} id=${NOTE_ID(field.field)}>
        ${note.text}
      </p>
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
      <pg-banner variant="danger" .text=${t(lang, view.key, view.params)}></pg-banner>
    </div>`;
  }

  private _renderLoading(lang: Lang) {
    return html`<section class="card" aria-busy="true">
      <span class="visually-hidden">${t(lang, "common.loading")}</span>
      <div class="skeleton" aria-hidden="true" tabindex="-1"></div>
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
        ${t(lang, "settings.budget.heading")}
      </h3>
      <p class="lead pg-body">${t(lang, "settings.budget.lead")}</p>
      <fieldset ?disabled=${this._pending === true}>
        <div class="groups">
          ${GROUPS.map(
            (group) => html`<fieldset>
              <legend class="pg-body">${t(lang, group.legend)}</legend>
              <div class="fields">
                ${group.fields.map((field) => this._renderField(lang, field))}
              </div>
            </fieldset>`,
          )}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending === true
            ? t(lang, "settings.save.pending")
            : t(lang, "settings.budget.cta")}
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

if (!customElements.get("pg-settings-budget-card")) {
  customElements.define("pg-settings-budget-card", PgSettingsBudgetCard);
}
