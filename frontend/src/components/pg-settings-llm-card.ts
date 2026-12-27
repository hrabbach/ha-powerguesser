// `pg-settings-llm-card`: the LLM endpoint card (Phase 22 Plan 22-06; SET-01,
// SET-02; D-09, D-10, D-13, D-15, D-25; UI-SPEC S70, S71, S72).
//
// Self-contained (D-14): the card owns its read, its draft, its held `llm`
// `expect` token, its write and its probe-job poll; the Training tab only mounts
// it, fans a re-read out to it and re-reads `learning/state` when it reports a
// save. It renders codes and numbers only and composes every sentence from the
// string tables.
//
// "Save and test" (D-15) is the only trigger of a write: one explicit press sends
// `settings/llm/save`, the server probes the proposed values in a single-flight
// background job and only a passing probe is stored. There is no "Save without
// testing". Promise: no probe on an input change, blur or page load, and the key
// input's value lives only in the element (read once on Save, cleared at once).
//
// The probe job is polled through the shared `createJobPoller` (`lib/settings-view`)
// every `SETTINGS_POLL_MS` while it runs, only while the card is mounted, the page
// is visible and the connection is up. The saved toast and the failure banner fire
// only on a `running -> ok`/`failed` transition this card observed, so remounting
// the tab after a finished job never replays a stale toast or banner.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { settingsCardStyles } from "../styles/settings.ts";
import { checkRowStyles, fieldStyles } from "../styles/fields.ts";
import { t, type Lang } from "../lib/i18n.ts";
import { formatWhen } from "../lib/format.ts";
import { createFocusRequest, focusStateBlock } from "../lib/focus.ts";
import {
  getLlmSettings,
  grantConsent,
  previewConsent,
  rawCode,
  saveLlmSettings,
  type ConsentBlock,
  type ConsentPreviewState,
  type HomeAssistant,
  type LlmJob,
  type LlmProbe,
  type LlmSettingsState,
} from "../lib/api.ts";
import {
  createJobPoller,
  consentNotice,
  isDirty,
  llmJobRefusalView,
  rebaseOnRead,
  settingsRefusalView,
  type JobPoller,
  type SettingsCard,
  type SettingsRefusalView,
} from "../lib/settings-view.ts";
import "./pg-banner.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-notice.ts";
import type { StringKey } from "../i18n/en.ts";

/** The read state of the card's own read (S70). */
type CardLoadState = "loading" | "ready" | "error" | "not_loaded";

/** The two editable fields; the key is never part of the draft (D-09). */
type LlmDraft = { base_url: string; model: string };

/** Everything the card shows but never edits (S72 status rows, job state and the
 *  S73 consent block, which is a read-only part of the same read). */
type LlmReadOnly = {
  probe: LlmProbe | null;
  job: LlmJob;
  api_key_set: boolean;
  consent: ConsentBlock;
};

const HEADING_ID = "settings-llm-heading";
// The consent block's own heading: the grant's focus target when the button is gone.
const CONSENT_HEADING_ID = "settings-llm-consent-heading";
const FIELD_ID = (field: string): string => `settings-llm-${field}`;
const NOTE_ID = (field: string): string => `settings-llm-note-${field}`;
// The key row's own note slot; the input carries no setting-derived id (D-09), so
// the slot is named for the row, never for the stored key.
const KEY_NOTE_ID = "settings-llm-key-note";
// The key field's label element id. The password input has NO id of its own (S72,
// D-09): it takes its accessible name from this label through `aria-labelledby`,
// so a screen reader announces "API key" for the field. The id is a fixed panel
// constant, never derived from the setting's name.
const KEY_LABEL_ID = "settings-llm-key-label";
const KEY_SELECTOR = "input[data-key]";
const CLEAR_KEY_SELECTOR = "input[data-clear-key]";
const CONSENT_GRANT_SELECTOR = ".consent-action pg-button";
const CONSENT_REFUSAL_SELECTOR = ".consent-refusal";

const EMPTY_JOB: LlmJob = {
  status: "idle",
  code: null,
  started_ms: null,
  finished_ms: null,
};

/** The block's state before the first read (or for a hub without an entry). */
const EMPTY_CONSENT: ConsentBlock = {
  state: "no_endpoint",
  endpoint: null,
  location: null,
  transport: null,
  model: null,
  names: null,
  estimate: null,
};

/** The four "what is sent" items, in the UI-SPEC S73 order. */
const CONSENT_SENT_KEYS: StringKey[] = [
  "settings.consent.sent.1",
  "settings.consent.sent.2",
  "settings.consent.sent.3",
  "settings.consent.sent.4",
];

export class PgSettingsLlmCard extends LitElement {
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
  // read has ended, so the focus lands on the field (or the retry button) and not
  // on a placeholder that is about to leave the page (D-09; shared with the limits card).
  private _focusRequest = createFocusRequest({
    loading: () => this._loadState === "loading",
    run: (kind) => this._runFocus(kind),
  });
  private _card: SettingsCard<LlmDraft, LlmReadOnly> = {
    values: { base_url: "", model: "" },
    token: "",
    draft: { base_url: "", model: "" },
    readOnly: {
      probe: null,
      job: EMPTY_JOB,
      api_key_set: false,
      consent: EMPTY_CONSENT,
    },
  };
  private _pending = false;
  private _refusal: SettingsRefusalView | null = null;
  // A typed key is dirtiness even though it never enters the draft (S71).
  private _keyDirty = false;
  // The Remove-key checkbox (S72 field 4): a checkbox state, never the key itself.
  private _clearKeyChecked = false;
  // Whether a key had been typed when the current/last save went out: the failure
  // banner adds settings.llm.retype_key only when that is true (S72 step 4).
  private _typedKeyOnSave = false;
  private _retypeKey = false;
  // The consent block's own in-flight flag and its one block-level refusal (the
  // `endpoint_changed` banner, S73); any other error uses the card's refusal slot.
  private _consentPending = false;
  private _consentRefusal: SettingsRefusalView | null = null;
  // The read-only consent preview of the draft Base URL (S71/S73, plan 22-08): a
  // latest-wins sequence number keeps a slower older read from overwriting it.
  private _preview: ConsentPreviewState | null = null;
  private _previewSeq = 0;
  // The observed job transition: true once this card saw (or started) the job
  // running, so an ok/failed read fires the toast/banner only on that transition.
  private _observedRunning = false;
  private _handledFinishedMs: number | null = null;
  private _poller: JobPoller | null = null;
  private _polling = false;

  static styles = [
    tokens,
    settingsCardStyles,
    fieldStyles,
    checkRowStyles,
    css`
      .status {
        margin-block: 16px;
      }

      .status dl {
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 4px 12px;
        margin: 0;
      }

      .status dt {
        color: var(--pg-text-2);
      }

      .status dd {
        margin: 0;
        overflow-wrap: anywhere;
      }

      .mismatch {
        margin-top: 8px;
      }

      .testing {
        margin-top: 8px;
        color: var(--pg-text-2);
      }

      .heading {
        scroll-margin-top: 16px;
      }

      /* The API key label line: the chip sits 8 px after the label (S72). */
      .key-label-row {
        display: flex;
        align-items: center;
        gap: 8px;
      }

      /* The consent block (S73): 24 px margin and padding above a 1 px hairline. */
      .consent-block {
        margin-top: 24px;
        padding-top: 24px;
        border-top: 1px solid var(--pg-divider);
      }

      .consent-block h4 {
        margin: 0;
        scroll-margin-top: 16px;
      }

      .consent-chip {
        margin: 8px 0 0;
      }

      .consent-body,
      .consent-note {
        margin: 8px 0 0;
      }

      .consent-facts {
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 4px 12px;
        margin: 8px 0 0;
      }

      .consent-facts dt {
        color: var(--pg-text-2);
      }

      .consent-facts dd {
        margin: 0;
        overflow-wrap: anywhere;
      }

      .consent-sent {
        margin: 8px 0 0;
        padding-inline-start: 20px;
      }

      .consent-sent li {
        margin-top: 4px;
      }

      .consent-action {
        margin-top: 16px;
      }

      .consent-refusal {
        margin-top: 8px;
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    document.addEventListener("visibilitychange", this._onVisibility);
    void this.refresh();
  }

  disconnectedCallback(): void {
    document.removeEventListener("visibilitychange", this._onVisibility);
    this._stopPoll();
    this._focusRequest.drop();
    // The key field's value lives only in the element; unmounting drops it (S71).
    this._clearKey();
    super.disconnectedCallback();
  }

  /** Becoming offline clears the key field (S71 "Offline"). */
  protected updated(changed: Map<PropertyKey, unknown>): void {
    if (changed.has("offline") && this.offline === true) {
      this._clearKey();
    }
  }

  /** Focus this card from an in-panel navigation (S81, plan 22-06 Task 3).
   *
   *  Scrolls the heading to the top of the viewport (`block: "start"`) and, for
   *  the `no_endpoint` target (`kind === "base_url"`), focuses the Base URL field;
   *  for the `no_consent` target (`kind === "grant"`, plan 22-08) it focuses the
   *  Grant consent button — or, when that button is absent (consent already granted
   *  or no endpoint saved), the consent block's heading. An `aria-disabled` button
   *  still takes the focus, so its reason is read. While the card is still loading
   *  the focus goes to its placeholder at once and, once the first read has ended,
   *  to the field (D-09); when the read failed it ends on the Try again button, or
   *  on the state block when there is none (`lib/focus.ts`, one rule for both cards). */
  focusTarget(kind: string): void {
    this._focusRequest.request(kind);
  }

  private async _runFocus(kind: string): Promise<void> {
    await this.updateComplete;
    const heading = this.renderRoot.querySelector<HTMLElement>(`#${HEADING_ID}`);
    if (heading === null) {
      await focusStateBlock(this.renderRoot);
      return;
    }
    if (kind === "base_url") {
      heading.scrollIntoView({ block: "start" });
      const input = this.renderRoot.querySelector<HTMLElement>(
        `#${FIELD_ID("base_url")}`,
      );
      (input ?? heading).focus();
      return;
    }
    if (kind === "grant") {
      const button = this.renderRoot.querySelector<HTMLElement>(
        CONSENT_GRANT_SELECTOR,
      ) as (HTMLElement & { updateComplete?: Promise<unknown> }) | null;
      // The inner <button> is rendered one step after the host.
      await button?.updateComplete;
      const inner =
        button?.shadowRoot?.querySelector<HTMLButtonElement>("button") ?? null;
      if (inner !== null) {
        inner.scrollIntoView({ block: "start" });
        inner.focus();
        return;
      }
      const consentHeading = this.renderRoot.querySelector<HTMLElement>(
        `#${CONSENT_HEADING_ID}`,
      );
      (consentHeading ?? heading).scrollIntoView({ block: "start" });
      (consentHeading ?? heading).focus();
      return;
    }
    heading.scrollIntoView({ block: "start" });
    heading.focus();
  }

  private _lang(): Lang {
    return this.lang ?? "en";
  }

  private _locked(): boolean {
    return this._pending === true || this._jobRunning() || this.offline === true;
  }

  /** True while a probe job runs: the fieldset locks and the button reads Testing… (S72). */
  private _jobRunning(): boolean {
    return this._card.readOnly.job.status === "running";
  }

  private _dirty(): boolean {
    return (
      this._keyDirty ||
      this._clearKeyChecked ||
      isDirty(
        this._card.draft as Record<string, unknown>,
        this._card.values as Record<string, unknown>,
      )
    );
  }

  /** The Remove-endpoint state (S72): a blank Base URL with an endpoint saved. */
  private _isRemoveState(): boolean {
    return this._card.draft.base_url.trim() === "" && this._card.values.base_url !== "";
  }

  private _keyEl(): HTMLInputElement | null {
    return this.renderRoot.querySelector<HTMLInputElement>(KEY_SELECTOR);
  }

  private _clearKeyEl(): HTMLInputElement | null {
    return this.renderRoot.querySelector<HTMLInputElement>(CLEAR_KEY_SELECTOR);
  }

  /** Empty the key input and untick Remove-key (S71 API key rules).
   *
   *  The key's value lives only in the element, and clearing is the one rule that
   *  applies on every exit path: the Save and test press, Discard changes, a stale
   *  refusal, becoming offline and unmount. */
  private _clearKey(): void {
    const el = this._keyEl();
    if (el !== null) {
      el.value = "";
    }
    const clearEl = this._clearKeyEl();
    if (clearEl !== null) {
      clearEl.checked = false;
    }
    this._clearKeyChecked = false;
    this._keyDirty = false;
  }

  private _onVisibility = (): void => {
    this._poller?.visibilityChanged();
  };

  private _ensurePoller(): void {
    if (this._poller !== null) {
      return;
    }
    this._poller = createJobPoller<LlmSettingsState>({
      read: () => getLlmSettings(this.hass).then((r) => {
        if (!r.ok) {
          throw new Error("refused");
        }
        return r.state;
      }),
      isRunning: (state) => state.job.status === "running",
      setTimeout: (fn, ms) => window.setTimeout(fn, ms),
      clearTimeout: (id) => window.clearTimeout(id),
      visible: () => document.visibilityState === "visible",
      connected: () => this.hass?.connected === true,
      onState: (state) => this._handleState(state, false),
    });
  }

  private _startPoll(): void {
    if (this._polling) {
      return;
    }
    this._polling = true;
    this._ensurePoller();
    this._poller?.start();
  }

  private _stopPoll(): void {
    if (!this._polling) {
      return;
    }
    this._polling = false;
    this._poller?.stop();
  }

  /** The card's own read (S70). A pristine card takes the read's values and token;
   *  a dirty card keeps its draft and its held token. `force` is the "Reload
   *  section" path (and the post-ok re-base): the server's values and token. */
  async refresh(options: { force?: boolean } = {}): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      const result = await getLlmSettings(this.hass);
      if (!result.ok) {
        this._fail(result.refused.code);
        this.requestUpdate();
        this._focusRequest.settled();
        return;
      }
      this._loadState = "ready";
      this._handleState(result.state, options.force === true);
    } catch (err) {
      this._fail(rawCode(err));
    }
    this.requestUpdate();
    this._focusRequest.settled();
  }

  /** Apply one read and act on a job transition this card observed (S72). */
  private _handleState(state: LlmSettingsState, force: boolean): void {
    const job = state.job;
    let ended: "ok" | "failed" | null = null;
    if (job.status === "running") {
      this._observedRunning = true;
    } else if (job.status === "ok" || job.status === "failed") {
      if (this._observedRunning && job.finished_ms !== this._handledFinishedMs) {
        this._handledFinishedMs = job.finished_ms;
        this._observedRunning = false;
        ended = job.status === "ok" ? "ok" : "failed";
      }
    }
    this._applyState(state, force || ended === "ok");
    if (ended === "ok") {
      this._toast("settings.toast.llm_saved");
      this._saved();
    } else if (ended === "failed") {
      this._retypeKey = this._typedKeyOnSave;
      this._showRefusalView(llmJobRefusalView(job.code ?? "cannot_connect"));
    }
    if (job.status === "running") {
      this._startPoll();
    } else {
      this._stopPoll();
    }
    this.requestUpdate();
  }

  private _applyState(state: LlmSettingsState, force: boolean): void {
    const read = {
      values: { base_url: state.base_url ?? "", model: state.model ?? "" },
      token: state.expect,
      readOnly: {
        probe: state.probe,
        job: state.job,
        api_key_set: state.llm_api_key_set,
        consent: state.consent,
      },
    };
    this._card =
      force === true
        ? {
            values: read.values,
            token: read.token,
            draft: { ...read.values },
            readOnly: read.readOnly,
          }
        : rebaseOnRead(this._card, read);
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

  private _onInput = (field: string, event: Event): void => {
    const input = event.target as HTMLInputElement;
    this._card = { ...this._card, draft: { ...this._card.draft, [field]: input.value } };
    if (this._refusal?.kind === "field" && this._refusal.field === field) {
      this._refusal = null;
    }
    this.requestUpdate();
  };

  private _onKeyInput = (event: Event): void => {
    const input = event.target as HTMLInputElement;
    this._keyDirty = input.value !== "";
    this.requestUpdate();
  };

  /** A field's `change` event (S71: the consent preview fires on the Base URL
   *  change only). Nothing else is sent on an edit; no write happens here. */
  private _onFieldChange = (field: string, event: Event): void => {
    if (field !== "base_url") {
      return;
    }
    const input = event.target as HTMLInputElement;
    void this._previewOrigin(input.value);
  };

  /** Ask the read-only consent preview for a draft Base URL (S71/S73).
   *
   *  Latest read wins: a slower older answer never overwrites a newer one. The
   *  preview sends no request to the endpoint and never delays or blocks a Save. */
  private async _previewOrigin(baseUrl: string): Promise<void> {
    const seq = (this._previewSeq += 1);
    try {
      const result = await previewConsent(this.hass, { base_url: baseUrl });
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

  /** Whether the "consent will be asked again" notice belongs under the Base URL
   *  (S71/S73): only while the draft address really differs from the saved one and
   *  the shared `consentNotice` rule holds for the preview. */
  private _consentAgainNotice(): boolean {
    const draftUrl = this._card.draft.base_url.trim();
    const savedUrl = this._card.values.base_url.trim();
    if (draftUrl === savedUrl) {
      return false;
    }
    return consentNotice(this._card.readOnly.consent.state, this._preview);
  }

  private _onClearKeyToggle = (event: Event): void => {
    this._clearKeyChecked = (event.target as HTMLInputElement).checked;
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
    // Read the key from the element (it never lives in a property) and the
    // Remove-key tick, then clear the field at once: nothing is saved unless the
    // probe passes (D-09, D-15).
    const key = this._keyEl()?.value ?? "";
    const clearKey = this._clearKeyChecked;
    this._typedKeyOnSave = key !== "";
    this._retypeKey = false;
    this._clearKey();
    const wasRemove = this._isRemoveState();
    this._pending = true;
    this._refusal = null;
    this.requestUpdate();
    try {
      const result = await saveLlmSettings(
        this.hass,
        {
          base_url: this._card.draft.base_url,
          model: this._card.draft.model,
          token: key,
          clear_key: clearKey,
        },
        this._card.token,
      );
      if (result.ok) {
        if (wasRemove) {
          // The remove is a synchronous guarded write: re-base from the answer
          // and show the removed toast, not the "saved and tested" one.
          this._applyState(result.state, true);
          this._stopPoll();
          this._toast("settings.toast.llm_removed");
          this._saved();
        } else {
          // The answer arrives with the job running; the toast/saved event and the
          // value re-base wait for the observed ok transition (S72 step 3).
          this._observedRunning = true;
          this._handleState(result.state, false);
        }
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

  private _onDiscard = (): void => {
    this._card = { ...this._card, draft: { ...this._card.values } };
    this._clearKey();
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
    this._showRefusalView(settingsRefusalView(code, field));
  }

  private _showRefusalView(view: SettingsRefusalView): void {
    this._refusal = view;
    this.requestUpdate();
    if (view.kind === "field" && view.field !== null) {
      void this._focus(`input[data-field="${view.field}"]`);
      return;
    }
    if (view.kind === "stale") {
      // A conflict clears the key field and says so (S71 "Stale banner").
      this._clearKey();
      // The stale banner's only action is Reload section; focus it (S71, D-25).
      void this._focusStaleAction();
      return;
    }
    if (view.kind === "banner") {
      void this._focus(".refusal");
    }
  }

  private async _focus(selector: string): Promise<void> {
    await this.updateComplete;
    this.renderRoot.querySelector<HTMLElement>(selector)?.focus();
  }

  /** Focus the stale banner's one action (`Reload section`).
   *
   *  `pg-banner`'s host carries no `tabindex`, so focusing the host is a no-op and
   *  focus would stay on the page body; the action button lives in the banner's
   *  shadow root, so it is reached through it (S71 "Stale banner": focus the
   *  banner action). The host is the fallback if the banner has no action. */
  private async _focusStaleAction(): Promise<void> {
    await this.updateComplete;
    const banner = this.renderRoot.querySelector<HTMLElement>(".stale pg-banner");
    const action =
      banner?.shadowRoot?.querySelector<HTMLElement>("button.action") ?? banner;
    action?.focus();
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
        detail: { section: "llm" },
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _note(lang: Lang, field: string, hint: StringKey): { text: string; error: boolean } {
    if (this._refusal?.kind === "field" && this._refusal.field === field) {
      return { text: t(lang, this._refusal.key, this._refusal.params), error: true };
    }
    return { text: t(lang, hint), error: false };
  }

  private _renderTextField(lang: Lang, field: string, label: StringKey, hint: StringKey) {
    const invalid = this._refusal?.kind === "field" && this._refusal.field === field;
    const note = this._note(lang, field, hint);
    const url = field === "base_url";
    return html`<div class="field-row">
      <label class="pg-label" for=${FIELD_ID(field)}>${t(lang, label)}</label>
      <input
        type="text"
        id=${FIELD_ID(field)}
        data-field=${field}
        inputmode=${url ? "url" : "text"}
        autocomplete="off"
        autocapitalize="off"
        autocorrect="off"
        spellcheck="false"
        .value=${this._card.draft[field as keyof LlmDraft] ?? ""}
        aria-describedby=${NOTE_ID(field)}
        aria-invalid=${invalid ? "true" : nothing}
        @input=${(event: Event) => this._onInput(field, event)}
        @change=${(event: Event) => this._onFieldChange(field, event)}
      />
      <p class=${note.error ? "field-error pg-label" : "field-hint pg-label"} id=${NOTE_ID(field)}>
        ${note.text}
      </p>
      ${url && this._consentAgainNotice()
        ? html`<pg-notice
            class="consent-again"
            .label=${t(lang, "settings.llm.consent_again_origin")}
          ></pg-notice>`
        : nothing}
    </div>`;
  }

  private _renderKeyField(lang: Lang) {
    // The chip sits on the label line, 8 px after the label, and carries only the
    // server's llm_api_key_set boolean — never a length, a suffix or a hash (S72,
    // D-09). The input carries no name and no setting-derived id, and its value
    // lives only in the element. It takes its accessible name from the label
    // through `aria-labelledby` (22-UI-REVIEW Top 3 #2): 24 fields were on the
    // Settings card and this one — the field a user must type a secret into — was
    // the only one the browser reported as `(no label) [password]`. Pointing at the
    // label element itself (not the whole `.key-label-row`) keeps the chip's
    // set/not-set text out of the computed name.
    const set = this._card.readOnly.api_key_set === true;
    const chip: StringKey = set ? "settings.llm.key.set" : "settings.llm.key.not_set";
    return html`<div class="field-row">
      <span class="key-label-row">
        <label class="pg-label" id=${KEY_LABEL_ID}>${t(lang, "settings.llm.key")}</label>
        <pg-chip .label=${t(lang, chip)}></pg-chip>
      </span>
      <input
        type="password"
        data-key
        autocomplete="new-password"
        autocapitalize="off"
        autocorrect="off"
        spellcheck="false"
        data-lpignore="true"
        data-1p-ignore
        aria-labelledby=${KEY_LABEL_ID}
        aria-describedby=${KEY_NOTE_ID}
        @input=${this._onKeyInput}
      />
      <p class="field-hint pg-label" id=${KEY_NOTE_ID}>${t(lang, "settings.llm.key.hint")}</p>
    </div>`;
  }

  private _renderStatus(lang: Lang, readOnly: LlmReadOnly) {
    const tz = this.hass?.config?.time_zone ?? "UTC";
    const endpoint = this._card.values.base_url;
    const tested =
      readOnly.probe?.probed_at_ms != null
        ? formatWhen(readOnly.probe.probed_at_ms, tz, lang) ?? t(lang, "common.na")
        : t(lang, "settings.llm.untested");
    return html`<div class="status">
      <dl>
        <dt class="pg-term">${t(lang, "settings.llm.row.endpoint")}</dt>
        <dd class="pg-body">${endpoint === "" ? t(lang, "settings.llm.none") : endpoint}</dd>
        <dt class="pg-term">${t(lang, "settings.llm.row.tested")}</dt>
        <dd class="pg-body">${tested}</dd>
      </dl>
      ${readOnly.probe?.model_mismatch === true
        ? html`<p class="mismatch pg-body">
            ${t(lang, "settings.llm.model_mismatch", {
              model: readOnly.probe.model_returned ?? t(lang, "common.na"),
            })}
          </p>`
        : nothing}
    </div>`;
  }

  private _renderKeyClearRow(lang: Lang) {
    // S72 field 4: rendered ONLY while a key is stored, with the hint that a key
    // typed above still wins (D-09, D-10). The tick is a checkbox state, never the
    // key itself, and the server's llm_api_key_set decides whether the row exists.
    if (this._card.readOnly.api_key_set !== true) {
      return nothing;
    }
    return html`<div class="check-group">
      <label class="check-row">
        <input
          type="checkbox"
          data-clear-key
          .checked=${this._clearKeyChecked}
          aria-describedby="settings-llm-clear-key-hint"
          @change=${this._onClearKeyToggle}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="check-label pg-body">${t(lang, "settings.llm.clear_key")}</span>
      </label>
      <p class="check-desc pg-label" id="settings-llm-clear-key-hint">
        ${t(lang, "settings.llm.clear_key.hint")}
      </p>
    </div>`;
  }

  // --- The consent block (S73; plan 22-08, SET-06) ---------------------------

  /** True while the grant control must not act: the card is dirty (the grant would
   *  not match the saved endpoint the block shows) or the connection is down. The
   *  control stays focusable (`aria-disabled`), so its reason is read. */
  private _consentDisabled(): boolean {
    return (
      this._consentPending === true ||
      this.offline === true ||
      this._dirty()
    );
  }

  /** The grant control's visible description: the dirty reason only while the card
   *  is dirty (offline is explained by the root banner, S73). */
  private _consentDescription(lang: Lang): string {
    return this._dirty() ? t(lang, "settings.consent.dirty_reason") : "";
  }

  private _renderConsentChip(lang: Lang, key: StringKey) {
    return html`<p class="consent-chip">
      <pg-chip .label=${t(lang, key)}></pg-chip>
    </p>`;
  }

  private _renderConsentFacts(lang: Lang, block: ConsentBlock) {
    const place =
      block.location === "local"
        ? t(lang, "settings.consent.local")
        : t(lang, "settings.consent.remote");
    const transport =
      block.transport === "https"
        ? t(lang, "settings.consent.https")
        : t(lang, "settings.consent.http");
    const names = block.names === true
      ? t(lang, "settings.consent.names_in")
      : t(lang, "settings.consent.names_out");
    return html`<dl class="consent-facts">
      <dt class="pg-term">${t(lang, "settings.consent.row.endpoint")}</dt>
      <dd class="pg-body">${block.endpoint ?? t(lang, "common.na")}</dd>
      <dt class="pg-term">${t(lang, "settings.consent.row.location")}</dt>
      <dd class="pg-body">${place}</dd>
      <dt class="pg-term">${t(lang, "settings.consent.row.transport")}</dt>
      <dd class="pg-body">${transport}</dd>
      <dt class="pg-term">${t(lang, "settings.consent.row.model")}</dt>
      <dd class="pg-body">${block.model ? block.model : t(lang, "common.na")}</dd>
      <dt class="pg-term">${t(lang, "settings.consent.row.names")}</dt>
      <dd class="pg-body">${names}</dd>
      ${block.estimate === null
        ? nothing
        : html`<dt class="pg-term">${t(lang, "settings.consent.row.size")}</dt>
            <dd class="pg-body">
              ${t(lang, "settings.consent.size", {
                bytes: block.estimate.bytes,
                tokens: block.estimate.tokens,
              })}
            </dd>`}
    </dl>`;
  }

  /** The S73 consent block, below the action row and the trailing slot. It shows
   *  the SAVED endpoint and names setting, never the draft, so what an admin reads
   *  is exactly what a grant sends. */
  private _renderConsent(lang: Lang) {
    const block = this._card.readOnly.consent ?? EMPTY_CONSENT;
    const heading = html`<h4 class="consent-heading pg-heading" id=${CONSENT_HEADING_ID} tabindex="-1">
      ${t(lang, "settings.consent.heading")}
    </h4>`;
    const body = block.state === "no_endpoint"
      ? html`<p class="consent-body pg-body">${t(lang, "settings.consent.none")}</p>`
      : block.state === "granted"
        ? html`${this._renderConsentChip(lang, "settings.consent.chip.granted")}
            <p class="consent-body pg-body">${t(lang, "settings.consent.granted")}</p>
            ${this._renderConsentFacts(lang, block)}`
        : html`${this._renderConsentChip(lang, "settings.consent.chip.needed")}
            <p class="consent-body pg-body">${t(lang, "settings.consent.lead")}</p>
            ${this._renderConsentFacts(lang, block)}
            <ul class="consent-sent">
              ${CONSENT_SENT_KEYS.map(
                (key) => html`<li class="pg-body">${t(lang, key)}</li>`,
              )}
            </ul>
            <p class="consent-body pg-body">${t(lang, "settings.consent.not_sent")}</p>
            <p class="consent-body pg-body">${t(lang, "settings.consent.masked")}</p>
            <p class="consent-body pg-body">${t(lang, "settings.consent.provider")}</p>
            <p class="consent-note pg-label">${t(lang, "settings.consent.ask_again")}</p>
            <div class="consent-action">
              <pg-button
                variant="outlined"
                .label=${this._consentPending === true
                  ? t(lang, "settings.consent.pending")
                  : t(lang, "settings.consent.grant")}
                .disabled=${this._consentDisabled()}
                .description=${this._consentDescription(lang)}
                @click=${this._onGrantConsent}
              ></pg-button>
            </div>`;
    return html`<div class="consent-block">
      ${heading}
      ${body}
      ${this._renderConsentRefusal(lang)}
    </div>`;
  }

  private _renderConsentRefusal(lang: Lang) {
    const view = this._consentRefusal;
    if (view === null) {
      return nothing;
    }
    return html`<div class="consent-refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${t(lang, view.key, view.params)}></pg-banner>
    </div>`;
  }

  /** Grant consent for exactly the endpoint origin and names flag the block shows.
   *
   *  The grant is not a settings save: the llm fieldset stays unlocked. On ok the
   *  block re-bases from the answer (it now reads `granted`) and the block heading
   *  takes the focus; on `endpoint_changed` the block shows its own danger banner,
   *  re-reads the facts and focuses the banner; any other error uses the card's
   *  refusal display. */
  private _onGrantConsent = async (): Promise<void> => {
    if (
      this._consentDisabled() ||
      this.hass === undefined ||
      this._loadState !== "ready"
    ) {
      return;
    }
    const block = this._card.readOnly.consent;
    if (block === null || block.endpoint === null || block.names === null) {
      return;
    }
    this._consentPending = true;
    this._consentRefusal = null;
    this.requestUpdate();
    try {
      const result = await grantConsent(this.hass, block.endpoint, block.names);
      if (result.ok) {
        this._applyState(result.state, false);
        this._toast("settings.toast.consent_granted");
        await this.updateComplete;
        this.renderRoot
          .querySelector<HTMLElement>(`#${CONSENT_HEADING_ID}`)
          ?.focus();
      } else if (result.refused.code === "endpoint_changed") {
        this._consentRefusal = {
          kind: "banner",
          field: null,
          key: "settings.consent.refused.endpoint_changed",
          params: {},
        };
        // Re-read so the facts show the settings that now apply (S73).
        await this.refresh();
        await this.updateComplete;
        this.renderRoot
          .querySelector<HTMLElement>(CONSENT_REFUSAL_SELECTOR)
          ?.focus();
      } else {
        this._showRefusal(result.refused.code, result.refused.field);
      }
    } catch (err) {
      this._showRefusal(rawCode(err), null);
    } finally {
      this._consentPending = false;
      this.requestUpdate();
    }
  };

  private _renderTrailing(lang: Lang) {
    const view = this._refusal;
    if (view === null || view.kind === "field") {
      if (this._card.readOnly.job.status === "running") {
        return html`<p class="testing pg-body" role="status" aria-live="polite">
          ${t(lang, "settings.llm.testing")}
        </p>`;
      }
      return nothing;
    }
    if (view.kind === "stale") {
      // The LLM card's stale banner adds the key sentence: the field is already
      // cleared (S71 "Stale banner", D-09).
      return html`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${`${t(lang, view.key, view.params)} ${t(lang, "settings.stale_key")}`}
          .actionLabel=${t(lang, "settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`;
    }
    // A probe failure explains itself; when a key had been typed the banner adds
    // the sentence saying why the key field is now empty (S72 step 4).
    const text = this._retypeKey
      ? `${t(lang, view.key, view.params)} ${t(lang, "settings.llm.retype_key")}`
      : t(lang, view.key, view.params);
    return html`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${text}></pg-banner>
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
        ${t(lang, "settings.llm.heading")}
      </h3>
      <p class="lead pg-body">${t(lang, "settings.llm.lead")}</p>
      ${this._renderStatus(lang, this._card.readOnly)}
      <fieldset ?disabled=${this._pending === true || this._jobRunning()}>
        <div class="fields">
          ${this._renderTextField(lang, "base_url", "settings.llm.base_url", "settings.llm.base_url.hint")}
          ${this._isRemoveState()
            ? html`<pg-notice
                class="remove-notice"
                .label=${t(lang, "settings.llm.remove_notice")}
              ></pg-notice>`
            : nothing}
          ${this._renderTextField(lang, "model", "settings.llm.model", "settings.llm.model.hint")}
          ${this._renderKeyField(lang)}
          ${this._renderKeyClearRow(lang)}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending === true || this._jobRunning()
            ? t(
                lang,
                this._isRemoveState()
                  ? "settings.llm.pending_remove"
                  : "settings.llm.pending",
              )
            : t(
                lang,
                this._isRemoveState()
                  ? "settings.llm.cta_remove"
                  : "settings.llm.cta",
              )}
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
      ${this._renderConsent(lang)}
    </section>`;
  }
}

if (!customElements.get("pg-settings-llm-card")) {
  customElements.define("pg-settings-llm-card", PgSettingsLlmCard);
}
