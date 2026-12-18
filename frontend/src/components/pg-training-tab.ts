// `pg-training-tab`: the Training tab body (Phase 20; TRAIN-01..06; D-05, D-10,
// D-12..D-19, D-29, D-30, D-37; UI-SPEC S53, S54, S59).
//
// Self-contained (D-14): the root only mounts it and answers its two events
// (`pg-training-toast`, `pg-training-navigate`); this element owns its reads,
// its 3 s poll, its pending flags and its refusal. The page renders by the first
// `learning/state` read (S59); card 1 has the same block structure in every
// state -- heading, lead, a `dl` of exactly four rows, one 44 px action row and
// one trailing slot (S53, D-15). Text bindings only (D-06, T-20-20); every
// string comes from the tables and every rule from `lib/training-view.ts`.
import { LitElement, css, html, nothing } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import {
  activeJob,
  blockedReasonKey,
  busyKey,
  cancelToastKey,
  cardRows,
  costCell,
  createReadSequence,
  createTrainingPoller,
  durationText,
  lastRunNoteKey,
  outcomeText,
  refusalView,
  tokenCell,
  trainingCardState,
  validationCardView,
  whenCell,
  type CardRow,
  type CardState,
  type RefusalView,
  type TrainingPoller,
} from "../lib/training-view.ts";
import {
  cancelLearning,
  getLearningHistory,
  getLearningState,
  getReport,
  rawCode,
  runValidation,
  startLearning,
  type HomeAssistant,
  type LearningCancelAnswer,
  type LearningRunRecord,
  type LearningState,
  type ReportView,
} from "../lib/api.ts";
import { formatCount } from "../lib/format.ts";
import "./pg-banner.ts";
import "./pg-button.ts";
import "./pg-chip.ts";
import "./pg-settings-budget-card.ts";
import "./pg-settings-llm-card.ts";
import "./pg-settings-options-card.ts";
import "./pg-settings-schedule-card.ts";
import "./pg-training-cancel-dialog.ts";
import "./pg-training-history.ts";
import type { PgTrainingCancelDialog } from "./pg-training-cancel-dialog.ts";
import type { PgSettingsBudgetCard } from "./pg-settings-budget-card.ts";
import type { PgSettingsLlmCard } from "./pg-settings-llm-card.ts";
import type { PgSettingsOptionsCard } from "./pg-settings-options-card.ts";
import type { PgSettingsScheduleCard } from "./pg-settings-schedule-card.ts";
import type { StringKey } from "../i18n/en.ts";

/** The page states (S59): the first `learning/state` read decides. */
export type TrainingLoadState =
  | "loading"
  | "ready"
  | "error"
  | "not_loaded"
  | "forbidden";

/** The settings card each in-panel navigation target names (S81, Plan 22-05).
 *
 *  Plan 22-08 adds a second target that names the LLM card: the endpoint one
 *  focuses its Base URL field, the grant one its grant control. */
const SETTINGS_CARD_TAGS: Record<string, string> = {
  "settings-budget": "pg-settings-budget-card",
  "settings-llm": "pg-settings-llm-card",
  "settings-consent": "pg-settings-llm-card",
};

export class PgTrainingTab extends LitElement {
  static properties = {
    hass: { attribute: false },
    lang: { type: String },
    tz: { type: String },
    offline: { type: Boolean },
  };

  declare hass: HomeAssistant;
  declare lang: Lang;
  declare tz: string;
  declare offline: boolean;

  private _loadState: TrainingLoadState = "loading";
  // A settings card a deep link asked to focus before the first read finished
  // (D-09): kept until the state, history and report have landed, because the cards
  // above the settings area grow until then and would move the focused field.
  private _pendingFocus: string | null = null;
  private _firstReadDone = false;
  private _state: LearningState | null = null;
  // A latest-wins guard over the tab's state reads: a Refresh or the first read
  // that resolves after a newer write (Start, Run validation, Cancel) or poll has
  // applied its state must not overwrite it (review OpenCode MEDIUM L734, round 2
  // L354).
  private _readSeq = createReadSequence();
  private _history: LearningRunRecord[] | null = null;
  private _historyError = false;
  private _busy = false;
  private _startPending = false;
  private _refusal: RefusalView | null = null;
  private _cancelPending = false;
  private _cancelError: string | null = null;
  private _selfCancelled = false;
  private _poller: TrainingPoller | null = null;
  // The newest finished-run id seen while a learning run was in flight: the
  // baseline for the run-completion toast. It is a snapshot taken only while the
  // run is active (the history cannot yet hold its finished row), so a Refresh or
  // a history retry that lands that row before the poller sees `running_job`
  // clear cannot move the baseline and silently drop the toast (review OpenCode
  // MEDIUM L421).
  private _activeBaselineId: string | null = null;
  // Card 3 (S57, D-24..D-26): the latest validation report, its read error, the
  // Run-validation press flag, the inline run error and whether this tab started
  // the validation whose end the poller reports (the success-toast gate).
  private _report: ReportView | null = null;
  private _reportError = false;
  private _runValidationPending = false;
  private _validationError: string | null = null;
  private _validationStartedHere = false;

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

      .heading,
      .lead {
        margin: 0;
      }

      .lead {
        margin-top: 8px;
      }

      .body {
        margin: 8px 0 0;
        overflow-wrap: anywhere;
      }

      /* Card 3 (S57): the chip and the Report-from text on one wrapping line. */
      .chip-row {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 16px 0 0;
      }

      .run-at {
        color: var(--pg-text-2);
      }

      .rows {
        margin: 16px 0 0;
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .row {
        display: grid;
        grid-template-columns: minmax(120px, 200px) minmax(0, 1fr);
        column-gap: 16px;
      }

      @container (max-width: 539px) {
        .row {
          grid-template-columns: minmax(0, 1fr);
          row-gap: 4px;
        }
      }

      .term,
      .value {
        margin: 0;
        overflow-wrap: anywhere;
      }

      .action {
        margin-top: 16px;
        display: flex;
      }

      @container (max-width: 599px) {
        .action pg-button {
          flex: 1 1 auto;
        }
      }

      .trailing {
        margin-top: 16px;
      }

      .trailing:empty {
        display: none;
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

      .skeleton-card1 {
        height: 232px;
      }

      .skeleton-card2 {
        height: 96px;
      }

      /* The Settings area (S70): 32 px below card 4 comes from the page gap; the
         area's own 16 px gap puts the h2 16 px above the first card. */
      .settings-area {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .settings-heading {
        margin: 0;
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

  private _lang(): Lang {
    return this.lang ?? "en";
  }

  connectedCallback(): void {
    super.connectedCallback();
    document.addEventListener("visibilitychange", this._onVisibilityChange);
    this._poller = this._createPoller();
    void this._read({ busy: false });
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    document.removeEventListener("visibilitychange", this._onVisibilityChange);
    this._poller?.stop();
    this._poller = null;
    // Dropping is right here, unlike in the cards: nothing was focused yet, so no
    // focus is lost, and a re-attached tab reads and asks again.
    this._pendingFocus = null;
  }

  /** Observe only the offline flag: a change from offline true to false reads
   *  once to resume. The new `hass` object Home Assistant assigns on every state
   *  push has no branch here, so it never triggers a read or restarts the poll
   *  (review OpenCode MEDIUM L175@45c1e89). */
  protected updated(changed: Map<PropertyKey, unknown>): void {
    if (changed.has("offline")) {
      const was = changed.get("offline") as boolean | undefined;
      if (was === true && this.offline !== true) {
        this._poller?.visibilityChanged();
      }
    }
  }

  private _onVisibilityChange = (): void => {
    this._poller?.visibilityChanged();
  };

  private _createPoller(): TrainingPoller {
    return createTrainingPoller({
      read: () => this._readState(),
      setTimeout: (fn, ms) => window.setTimeout(fn, ms),
      clearTimeout: (id) => window.clearTimeout(id),
      visible: () => document.visibilityState === "visible",
      connected: () => this.hass?.connected === true,
      onState: (state) => this._applyAuthoritativeState(state),
      onEnded: (job) => {
        void this._onEnded(job);
      },
    });
  }

  /** One `learning/state` read for the poller; a refusal or a thrown error
   *  rejects so the poller keeps the last state (S53 poll). */
  private async _readState(): Promise<LearningState> {
    const result = await getLearningState(this.hass);
    if (!result.ok) {
      throw new Error(result.refused.code);
    }
    return result.state;
  }

  private _applyState(state: LearningState): void {
    // The completion baseline is snapshotted only on ENTRY into the learning job
    // (the transition to active) and preserved until `_onEnded` consumes it. The
    // backend writes the finished history row in `_finish_attempt()` before its
    // `finally` clears `running_job`, so history refreshed in that window followed
    // by a still-active state would otherwise move the baseline onto the
    // just-finished run id and make `_onEnded` drop the completion toast (review
    // OpenCode MEDIUM L421, round 2 L323).
    const wasActive = this._state !== null && activeJob(this._state) === "learning";
    this._state = state;
    this._loadState = "ready";
    if (!wasActive && activeJob(state) === "learning") {
      this._activeBaselineId = this._history?.[0]?.id ?? null;
    }
    this.requestUpdate();
  }

  /** Apply a state a write handler or the poller produced. It is authoritative:
   *  advancing the read sequence drops every in-flight full read, so an older
   *  Refresh that resolves later cannot overwrite it — restoring e.g. the idle
   *  Start button while a run is active (review OpenCode MEDIUM L734, round 2
   *  L354). */
  private _applyAuthoritativeState(state: LearningState): void {
    this._readSeq.supersede();
    this._applyState(state);
  }

  /** The first read and every Refresh: the state decides the page, the history
   *  fills card 2. Under `busy` the old content stays (S59). */
  private async _read(options: { busy: boolean }): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    const mySeq = this._readSeq.start();
    if (options.busy) {
      this._busy = true;
      this.requestUpdate();
    }
    try {
      const result = await getLearningState(this.hass);
      if (!this._readSeq.isCurrent(mySeq)) {
        // Superseded by a newer read or a write handler: its older state must
        // not overwrite the newer one (review OpenCode MEDIUM L734).
        return;
      }
      if (!result.ok) {
        this._readFailed(result.refused.code);
        return;
      }
      this._applyState(result.state);
      this._poller?.update(result.state);
    } catch (err) {
      if (!this._readSeq.isCurrent(mySeq)) {
        return;
      }
      this._readFailed(rawCode(err));
      return;
    } finally {
      // Only the newest read owns the busy flag: a superseded read leaves it for
      // its successor, so aria-busy never clears while that successor is still
      // in flight (every overlapping `_read()` here is a busy one; the poller and
      // the tabs read through `_readState`, not this method).
      if (options.busy && this._readSeq.isCurrent(mySeq)) {
        this._busy = false;
      }
    }
    await this._readHistory();
    await this._readReport();
    this.requestUpdate();
    this._firstReadDone = true;
    this._flushPendingFocus();
  }

  /** Focus a settings card a deep link named (D-09).
   *
   *  With the populated page shown and the first read complete it focuses at once.
   *  Otherwise the target is kept and runs once at the end of that first read; a
   *  failed first read drops it (the error page has its own retry). */
  focusSettingsTarget(target: string): void {
    if (this._loadState === "ready" && this._firstReadDone) {
      this._focusSettings(target);
      return;
    }
    this._pendingFocus = target;
  }

  private _flushPendingFocus(): void {
    const target = this._pendingFocus;
    this._pendingFocus = null;
    if (target !== null && this._loadState === "ready") {
      this._focusSettings(target);
    }
  }

  private _readFailed(code: string): void {
    this._pendingFocus = null;
    if (code === "unauthorized") {
      this._loadState = "forbidden";
      this.requestUpdate();
      return;
    }
    if (this._state === null) {
      this._loadState = code === "not_loaded" ? "not_loaded" : "error";
      // The failed first read must paint its state block (S59 error/not-loaded):
      // `_loadState` is a plain field, so without this update the page stays on
      // the loading skeleton.
      this.requestUpdate();
    }
    // With a state already shown a failed poll or Refresh keeps it and raises
    // nothing (S53 poll).
  }

  private async _readHistory(): Promise<boolean> {
    try {
      const result = await getLearningHistory(this.hass);
      if (result.ok) {
        this._history = result.runs;
        this._historyError = false;
        return true;
      }
      this._historyError = true;
      return false;
    } catch {
      this._historyError = true;
      return false;
    }
  }

  /** Read the latest validation report for card 3 (S57). A failed read records
   *  the error state so the card shows `training.validation.read_error` with
   *  Try again; it never blanks the page (S57 report read failed). */
  private async _readReport(): Promise<void> {
    if (this.hass === undefined) {
      return;
    }
    try {
      this._report = await getReport(this.hass);
      this._reportError = false;
    } catch {
      this._reportError = true;
    }
  }

  /** Re-read state and history in place under aria-busy (S59 Refresh) and fan
   *  the same re-read out to every mounted settings card (S70): each card applies
   *  the pristine rule itself. */
  refresh(): void {
    void this._read({ busy: true });
    this._refreshSettingsCards();
  }

  /** A settings card saved its section (S70): re-read the shared read model, so
   *  card 1's "Next scheduled run" follows a settings save, and fan a re-read out
   *  to every mounted settings card (a pristine sibling re-bases, a dirty one
   *  keeps its draft and its held token). */
  private _onSettingsSaved = (): void => {
    void this._read({ busy: false });
    this._refreshSettingsCards();
  };

  /** Every mounted settings card reads its own state when mounted; a section
   *  save and the toolbar Refresh re-read them all in place. */
  private _refreshSettingsCards(): void {
    this.renderRoot
      .querySelectorAll<
        | PgSettingsOptionsCard
        | PgSettingsBudgetCard
        | PgSettingsScheduleCard
        | PgSettingsLlmCard
      >(
        "pg-settings-options-card, pg-settings-budget-card, pg-settings-schedule-card, pg-settings-llm-card",
      )
      .forEach((card) => {
        void card.refresh();
      });
  }

  private _onRetry = (): void => {
    this.refresh();
  };

  /** A run or job ended (called once by the poller on an activeJob change).
   *
   *  An ended `validation` job is handed to `_onValidationEnded` (the S57 card).
   *  Only an ended `learning` job is announced here as a run: for rescore, refit,
   *  evidence, back-fill and bundle the state read already cleared the busy
   *  banner and no toast is raised. A learning run's outcome is not in
   *  `learning/state`, so the history is re-read once and the new record is
   *  compared with the newest id known before the run ended; the toast is raised
   *  only when the re-read succeeded, a new record landed and this tab did not
   *  cancel the run itself (review Antigravity HIGH L468@45c1e89; D-37). */
  private async _onEnded(job: string): Promise<void> {
    if (job === "validation") {
      await this._onValidationEnded();
      return;
    }
    if (job !== "learning") {
      return;
    }
    // The baseline is the id snapshotted while the run was active, never the
    // mutable history cache: a Refresh or history retry that populated the
    // finished run before this handler ran would otherwise make beforeId ===
    // newId and silently drop the completion toast (review OpenCode MEDIUM L421).
    const beforeId = this._activeBaselineId;
    const selfCancelled = this._selfCancelled;
    this._selfCancelled = false;
    let ok = false;
    let newId: string | null = null;
    let newOutcome: string | null = null;
    try {
      const result = await getLearningHistory(this.hass);
      if (result.ok) {
        this._history = result.runs;
        this._historyError = false;
        ok = true;
        newId = result.runs[0]?.id ?? null;
        newOutcome = result.runs[0]?.outcome ?? null;
      } else {
        this._historyError = true;
      }
    } catch {
      this._historyError = true;
    }
    this.requestUpdate();
    if (!ok || selfCancelled) {
      return;
    }
    if (newId !== null && newId !== beforeId) {
      this._toast("training.toast.run_ended", {
        outcome: outcomeText(newOutcome, this._lang()),
      });
    }
  }

  /** A validation job ended (S57, D-25/D-26; review consensus 7). The report is
   *  re-read once so the card shows the fresh outcome in place. The success toast
   *  is raised only when this tab started the run (the flag set by a successful
   *  Run validation) and the state read that saw the end carries no
   *  `validation.last_failure`; a failed run shows the failure on the card and no
   *  success toast, and a validation started elsewhere (the after-learning chain
   *  or the service) only re-reads the report silently. `getReport` resolves with
   *  the kept report even after a failed run, so its success says nothing. */
  private async _onValidationEnded(): Promise<void> {
    const startedHere = this._validationStartedHere;
    this._validationStartedHere = false;
    const failed = (this._state?.validation?.last_failure ?? null) !== null;
    await this._readReport();
    this.requestUpdate();
    if (startedHere && !failed) {
      this._toast("training.toast.validation_done");
    }
  }

  /** Raise a text toast through the root (S59). */
  private _toast(key: StringKey, params?: Record<string, string | number>): void {
    this.dispatchEvent(
      new CustomEvent("pg-training-toast", {
        detail: { key, params },
        bubbles: true,
        composed: true,
      }),
    );
  }

  private _startBlocked(state: LearningState): boolean {
    return (
      this.offline === true ||
      (state.running_job !== null && state.running_job !== undefined)
    );
  }

  private _onStart = async (): Promise<void> => {
    if (this._startPending || this.hass === undefined) {
      return;
    }
    const state = this._state;
    if (state !== null && this._startBlocked(state)) {
      return;
    }
    // The next press clears any earlier refusal (S54).
    this._refusal = null;
    this._startPending = true;
    this.requestUpdate();
    try {
      const result = await startLearning(this.hass);
      if (result.ok) {
        this._applyAuthoritativeState(result.state);
        this._poller?.update(result.state);
        this._focusHeading();
      } else {
        this._showRefusal(
          refusalView(
            result.refused.code,
            result.refused.details?.days_remaining ?? null,
            this._lang(),
          ),
        );
      }
    } catch (err) {
      this._showRefusal({
        text: t(this._lang(), "error.generic", { code: rawCode(err) }),
        actionLabel: null,
        target: null,
      });
    } finally {
      this._startPending = false;
      this.requestUpdate();
    }
  };

  /** Run validation is unavailable while the connection is down or any job holds
   *  the shared slot (S57 run; D-25). The learning run itself is a slot holder. */
  private _validationBlocked(state: LearningState): boolean {
    return this.offline === true || activeJob(state) !== null;
  }

  /** Start a validation run from the card (S57 run; D-25, D-26): one write with no
   *  payload; a refused `already_running` uses the shared S54 block, any other
   *  error an inline danger banner under the button, focused and cleared by the
   *  next press. The run has no tokens and no Cancel and never enters the history
   *  (D-26); focus stays on the button. */
  private _onRunValidation = async (): Promise<void> => {
    if (this._runValidationPending || this.hass === undefined) {
      return;
    }
    const state = this._state;
    if (state !== null && this._validationBlocked(state)) {
      return;
    }
    this._validationError = null;
    this._runValidationPending = true;
    this.requestUpdate();
    try {
      const result = await runValidation(this.hass);
      if (result.ok) {
        this._validationStartedHere = true;
        this._applyAuthoritativeState(result.state);
        this._poller?.update(result.state);
      } else if (result.refused.code === "already_running") {
        this._showRefusal(
          refusalView(result.refused.code, null, this._lang()),
        );
      } else {
        this._showValidationError(result.refused.code);
      }
    } catch (err) {
      this._showValidationError(rawCode(err));
    } finally {
      this._runValidationPending = false;
      this.requestUpdate();
    }
  };

  private _showValidationError(code: string): void {
    this._validationError = code;
    this.requestUpdate();
    void this.updateComplete.then(() => {
      (this.renderRoot.querySelector(".validation-error") as HTMLElement | null)
        ?.focus();
    });
  }

  private _onReportRetry = (): void => {
    void this._readReport().then(() => this.requestUpdate());
  };

  private _onOpenReport = (): void => {
    this.dispatchEvent(
      new CustomEvent("pg-training-navigate", {
        detail: "devices-report",
        bubbles: true,
        composed: true,
      }),
    );
  };

  private _showRefusal(view: RefusalView): void {
    this._refusal = view;
    this.requestUpdate();
    void this.updateComplete.then(() => {
      (this.renderRoot.querySelector(".trailing.refusal") as HTMLElement | null)
        ?.focus();
    });
  }

  private _focusHeading(): void {
    void this.updateComplete.then(() => {
      (this.renderRoot.querySelector("h2.heading") as HTMLElement | null)?.focus();
    });
  }

  private _cancelDialogEl(): PgTrainingCancelDialog | null {
    return this.renderRoot.querySelector(
      "pg-training-cancel-dialog",
    ) as PgTrainingCancelDialog | null;
  }

  private _onCancelOpen = (): void => {
    if (this.hass === undefined) {
      return;
    }
    this._cancelError = null;
    this._cancelDialogEl()?.open();
  };

  private _onHistoryRetry = (): void => {
    void this._readHistory().then(() => this.requestUpdate());
  };

  /** Submit the Cancel confirm (S55): one write; the dialog stays open until the
   *  answer, which arrives once the slot is free (D-04) or at once as requested
   *  for an armed cancel on a still-pending start (D-37). */
  private _onCancelSubmit = async (): Promise<void> => {
    if (this._cancelPending || this.hass === undefined) {
      return;
    }
    this._cancelPending = true;
    this._cancelError = null;
    // Mark the cancel as self-initiated before the write: the backend clears
    // `running_job` before it sends the `learning/cancel` answer, so a concurrent
    // 3 s poll's `_onEnded` can otherwise read `_selfCancelled === false` and
    // raise "The run ended" right before this answer's own cancel toast (review
    // OpenCode MEDIUM L634). `_cancelFailed` clears it again on a failed write.
    this._selfCancelled = true;
    this.requestUpdate();
    try {
      const result = await cancelLearning(this.hass);
      if (result.ok) {
        void this._cancelAnswer(result);
        return;
      }
      this._cancelFailed(result.refused.code);
    } catch (err) {
      this._cancelFailed(rawCode(err));
    }
  };

  /** Apply a `learning/cancel` answer (S55, D-37): the toast is chosen by
   *  `cancelToastKey`; the answer's state goes to the poller (which stops when no
   *  job is active and keeps polling while an armed cancel waits for its start);
   *  focus moves to the card 1 heading. */
  private async _cancelAnswer(answer: LearningCancelAnswer): Promise<void> {
    this._applyAuthoritativeState(answer.state);
    // The submit armed `_selfCancelled` so a concurrent poll's end is not
    // announced as a plain run end (review OpenCode MEDIUM L634). The poller
    // update below hands that end to `_onEnded`, which consumes the flag; it is
    // only still needed when the run is an armed cancel that has not ended yet
    // (`activeJob` still set, D-37). Clearing it otherwise keeps a later, genuine
    // run end from being swallowed.
    this._poller?.update(answer.state);
    if (activeJob(answer.state) === null) {
      this._selfCancelled = false;
    }
    // The card re-renders before the dialog closes, so the Cancel run opener is
    // gone or disabled and PgDialog's focus return cannot land on a detaching
    // node (review Antigravity HIGH L473@45c1e89); the heading takes the focus
    // after the close.
    await this.updateComplete;
    this._cancelDialogEl()?.close();
    this._cancelPending = false;
    this._focusHeading();
    this._toast(cancelToastKey(answer));
    await this._readHistory();
    this.requestUpdate();
  }

  private _cancelFailed(code: string): void {
    // A failed cancel never cancels the run, so the self-cancel flag the submit
    // armed must not survive to swallow a later genuine run end (review OpenCode
    // MEDIUM L634).
    this._selfCancelled = false;
    this._cancelError = t(this._lang(), "training.cancel.error", { code });
    this._cancelPending = false;
    this.requestUpdate();
  }

  private _renderLoading(lang: Lang) {
    return html`<div class="skeleton" aria-busy="true">
      <span class="visually-hidden">${t(lang, "common.loading")}</span>
      <div class="skeleton-block skeleton-card1" aria-hidden="true"></div>
      <div class="skeleton-block skeleton-card2" aria-hidden="true"></div>
    </div>`;
  }

  private _renderError(lang: Lang) {
    return html`<section class="state">
      <h2 class="state-heading pg-heading">${t(lang, "training.error.heading")}</h2>
      <p class="state-body pg-body">${t(lang, "error.load_body")}</p>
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
      <p class="state-body pg-body">${t(lang, "training.forbidden.body")}</p>
    </section>`;
  }

  private _renderRows(lang: Lang, rows: CardRow[]) {
    return html`<dl class="rows">
      ${rows.map((row, index) =>
        index === 0
          ? html`<div class="row row-stage">
              <dt class="term pg-term">${t(lang, row.term)}</dt>
              <dd class="value pg-heading" aria-live="polite">${row.value}</dd>
            </div>`
          : html`<div class="row">
              <dt class="term pg-term">${t(lang, row.term)}</dt>
              <dd class="value pg-body">${row.value}</dd>
            </div>`,
      )}
    </dl>`;
  }

  /** The card 2 `dl` (S56, D-15): the same geometry as card 1, but only the
   *  reader lives here, so no live region (only card 1's row 1 announces). */
  private _renderSummaryRows(lang: Lang, rows: CardRow[]) {
    return html`<dl class="rows">
      ${rows.map(
        (row, index) => html`<div class="row">
          <dt class="term pg-term">${t(lang, row.term)}</dt>
          <dd class="value ${index === 0 ? "pg-heading" : "pg-body"}">
            ${row.value}
          </dd>
        </div>`,
      )}
    </dl>`;
  }

  /** The visible description under a blocked Start / Run-validation control
   *  (S53 "Busy" / "Idle, offline", S57): the busy sentence only while another
   *  job holds the slot, empty while offline where the offline banner explains.
   *  Rule owned by `blockedReasonKey` (review: offline must never read busy). */
  private _busyReason(lang: Lang, state: LearningState): string {
    const key = blockedReasonKey(state, this.offline === true);
    return key === null ? "" : t(lang, key);
  }

  private _renderStart(lang: Lang, state: LearningState) {
    const pending = this._startPending === true;
    const blocked = this._startBlocked(state);
    return html`<pg-button
      class="training-start"
      variant="filled"
      .label=${t(lang, pending ? "training.start.pending" : "training.start.cta")}
      .disabled=${pending || blocked}
      .description=${this._busyReason(lang, state)}
      @click=${this._onStart}
    ></pg-button>`;
  }

  private _renderAction(lang: Lang, state: LearningState, view: CardState) {
    if (view === "running" || view === "cancelling") {
      // Cancel is offered only for a learning run (D-18); it is a separate keyed
      // template, so after a press the old control is gone from the DOM (S53).
      return this._renderCancel(lang, view);
    }
    return this._renderStart(lang, state);
  }

  /** The Cancel control (S53, S55): outlined (a destructive control must not be
   *  the most prominent one), its own template, class training-cancel. It opens
   *  the confirm dialog; disabled-styled while cancelling or offline. */
  private _renderCancel(lang: Lang, view: CardState) {
    const pending = view === "cancelling";
    return html`<pg-button
      class="training-cancel"
      variant="outlined"
      .label=${t(lang, pending ? "training.cancel.pending" : "training.cancel.cta")}
      .disabled=${pending || this.offline === true}
      @click=${this._onCancelOpen}
    ></pg-button>`;
  }

  private _renderRefusal(lang: Lang, refusal: RefusalView) {
    return html`<div
      class="trailing refusal"
      tabindex="-1"
      @pg-action=${this._onRefusalAction}
    >
      <pg-banner
        variant="danger"
        .text=${refusal.text}
        .actionLabel=${refusal.actionLabel === null
          ? ""
          : t(lang, refusal.actionLabel)}
      ></pg-banner>
    </div>`;
  }

  /** The settings card an in-panel navigation target belongs to (S81, Plan 22-05).
   *
   *  The cards are this tab's children, so a `settings-*` refusal's next action
   *  scrolls to and focuses the card here rather than navigating away. The LLM
   *  card's endpoint target (`settings-llm`) lands on its Base URL field and its
   *  grant target (`settings-consent`) on the grant control in the card's block
   *  (S81, plans 22-06 and 22-08); every other card focuses its heading. */
  private _focusSettings(target: string): void {
    const tag = SETTINGS_CARD_TAGS[target];
    if (tag === undefined) {
      return;
    }
    void this.updateComplete.then(() => {
      const card = this.renderRoot.querySelector(tag) as
        | { focusTarget?: (kind: string) => void }
        | null;
      if (target === "settings-llm") {
        card?.focusTarget?.("base_url");
        return;
      }
      if (target === "settings-consent") {
        card?.focusTarget?.("grant");
        return;
      }
      card?.focusTarget?.("heading");
    });
  }

  private _onRefusalAction = (): void => {
    const refusal = this._refusal;
    if (refusal === null || refusal.target === null) {
      return;
    }
    if (refusal.target.startsWith("settings-")) {
      // An in-panel target: the refusal block keeps its place and is not cleared.
      this._focusSettings(refusal.target);
      return;
    }
    this.dispatchEvent(
      new CustomEvent("pg-training-navigate", {
        detail: refusal.target,
        bubbles: true,
        composed: true,
      }),
    );
  };

  private _renderTrailing(lang: Lang, state: LearningState) {
    const busy = busyKey(state);
    if (busy !== null) {
      return html`<div class="trailing">
        <pg-banner variant="info" .text=${t(lang, busy)}></pg-banner>
      </div>`;
    }
    return this._refusal === null
      ? nothing
      : this._renderRefusal(lang, this._refusal);
  }

  private _renderStartCard(lang: Lang, state: LearningState) {
    const view = trainingCardState(state);
    return html`<section class="card">
      <h2 class="heading pg-display" tabindex="-1">${t(lang, "training.heading")}</h2>
      <p class="lead pg-body">${t(lang, "training.lead")}</p>
      ${this._renderRows(lang, cardRows(state, lang, this.tz))}
      <div class="action">${this._renderAction(lang, state, view)}</div>
      ${this._renderTrailing(lang, state)}
    </section>`;
  }

  private _renderPopulated(lang: Lang, state: LearningState) {
    return html`<div
      class="page"
      aria-busy=${this._busy === true ? "true" : nothing}
    >
      ${this._renderStartCard(lang, state)}
      ${this._renderLastRunCard(lang)}
      ${this._renderValidationCard(lang, state)}
      ${this._renderHistoryCard(lang)}
      ${this._renderSettingsArea(lang)}
      ${this._renderCancelDialog(lang)}
    </div>`;
  }

  /** The Settings area (S70, D-11, D-12): the h2 and the cards, in card order.
   *
   *  It renders only inside the populated page, i.e. once the first
   *  `learning/state` read has landed (S70). The area sits 32 px below card 4
   *  (the page gap) and its own 16 px gap puts the h2 16 px above the first card.
   *  Each card reads its own state on connect and its own save fan-out reaches the
   *  read model through `_onSettingsSaved`. */
  private _renderSettingsArea(lang: Lang) {
    return html`<section class="settings-area">
      <h2 class="settings-heading pg-display">${t(lang, "settings.heading")}</h2>
      <pg-settings-llm-card
        .hass=${this.hass}
        .lang=${lang}
        .offline=${this.offline === true}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-llm-card>
      <pg-settings-budget-card
        .hass=${this.hass}
        .lang=${lang}
        .offline=${this.offline === true}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-budget-card>
      <pg-settings-schedule-card
        .hass=${this.hass}
        .lang=${lang}
        .offline=${this.offline === true}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-schedule-card>
      <pg-settings-options-card
        .hass=${this.hass}
        .lang=${lang}
        .offline=${this.offline === true}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-options-card>
    </section>`;
  }

  /** Card 2 (S56): the newest finished run promoted, its empty sentence, or the
   *  history error with Try again (a history-only re-read). */
  private _renderLastRunCard(lang: Lang) {
    const runs = this._history;
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "training.last.heading")}</h3>
      ${this._renderLastRunBody(lang, runs)}
    </section>`;
  }

  private _renderLastRunBody(lang: Lang, runs: LearningRunRecord[] | null) {
    if (runs === null || runs.length === 0) {
      return this._historyError
        ? html`<p class="body pg-body">${t(lang, "training.history.error")}</p>
            <pg-button
              variant="text"
              .label=${t(lang, "error.retry")}
              @click=${this._onHistoryRetry}
            ></pg-button>`
        : html`<p class="body pg-body">${t(lang, "training.last.empty")}</p>`;
    }
    const run = runs[0];
    const rows: CardRow[] = [
      { term: "training.col.outcome", value: outcomeText(run.outcome, lang) },
      { term: "training.col.started", value: whenCell(run, lang, this.tz).text },
      { term: "training.col.duration", value: durationText(run, lang) },
      {
        term: "training.last.candidates",
        value: formatCount(lang, run.candidates) ?? t(lang, "common.na"),
      },
      { term: "training.col.tokens", value: tokenCell(run, lang).text },
      { term: "training.col.cost", value: costCell(run, lang).text },
    ];
    const note = lastRunNoteKey(run.outcome);
    return html`${this._renderSummaryRows(lang, rows)}
      ${note === null
        ? nothing
        : html`<p class="body pg-body">${t(lang, note)}</p>`}`;
  }

  /** Card 4 (S58): the run-history table, rendered only when at least one run
   *  exists (an empty history leaves the empty sentence to card 2). */
  private _renderHistoryCard(lang: Lang) {
    const runs = this._history;
    if (runs === null || runs.length === 0) {
      return nothing;
    }
    return html`<section class="card">
      <pg-training-history
        .lang=${lang}
        .tz=${this.tz}
        .runs=${runs}
      ></pg-training-history>
    </section>`;
  }

  /** Card 3 (S57, D-24..D-26): the validation card. Rendered only when the state
   *  read model carries the validation block (omitted, never hidden, otherwise).
   *  It shows the outcome chip, the Report-from line, one body line composed by
   *  `validationCardView` (the shared `reportChipKey`/`reportBodyKey` wording),
   *  the Open-the-full-report text button and the outlined Run-validation control;
   *  a failed report read shows `training.validation.read_error` with Try again. */
  private _renderValidationCard(lang: Lang, state: LearningState) {
    const validation = state.validation;
    if (validation === undefined || validation === null) {
      return nothing;
    }
    const view = validationCardView(
      lang,
      this.tz,
      this._report,
      validation.last_failure ?? null,
    );
    return html`<section class="card">
      <h3 class="heading pg-heading">${t(lang, "training.validation.heading")}</h3>
      <p class="lead pg-body">${t(lang, "training.validation.lead")}</p>
      ${this._reportError
        ? html`<p class="body pg-body">${t(lang, "training.validation.read_error")}</p>
            <div class="action">
              <pg-button
                variant="text"
                .label=${t(lang, "error.retry")}
                @click=${this._onReportRetry}
              ></pg-button>
            </div>`
        : html`<div class="chip-row">
              <pg-chip .label=${view.chipText}></pg-chip>
              ${view.reportWhen === null
                ? nothing
                : html`<span class="run-at pg-label">${view.reportWhen}</span>`}
            </div>
            <p class="body pg-body">${view.bodyText}</p>`}
      ${!this._reportError && view.showOpen
        ? html`<div class="action">
            <pg-button
              class="training-validation-open"
              variant="text"
              .label=${t(lang, "training.validation.open")}
              @click=${this._onOpenReport}
            ></pg-button>
          </div>`
        : nothing}
      <div class="action">${this._renderValidationRun(lang, state)}</div>
      ${this._renderValidationError(lang)}
    </section>`;
  }

  /** The S57 Run-validation control: outlined (a second filled control would break
   *  the focal rule), aria-disabled with the pending label in flight and with
   *  `training.reason.busy` whenever any job holds the slot; it stays focusable.
   *  The description comes from `blockedReasonKey`, so offline shows no busy
   *  sentence (S57 / S53 "Idle, offline"). */
  private _renderValidationRun(lang: Lang, state: LearningState) {
    const pending = this._runValidationPending === true;
    const blocked = this._validationBlocked(state);
    return html`<pg-button
      class="training-validation-run"
      variant="outlined"
      .label=${t(lang, pending ? "training.validation.pending" : "training.validation.run")}
      .disabled=${pending || blocked}
      .description=${this._busyReason(lang, state)}
      @click=${this._onRunValidation}
    ></pg-button>`;
  }

  /** The inline danger banner for a failed Run-validation write (S57 step 5):
   *  `error.generic` with the `{code}`, inside a `tabindex="-1"` wrapper that
   *  takes focus; cleared by the next press. */
  private _renderValidationError(lang: Lang) {
    if (this._validationError === null) {
      return nothing;
    }
    return html`<div class="action validation-error" tabindex="-1">
      <pg-banner
        variant="danger"
        .text=${t(lang, "error.generic", { code: this._validationError })}
      ></pg-banner>
    </div>`;
  }

  /** The S55 Cancel confirm, mounted while the tab is populated: the Cancel
   *  control opens it imperatively (like the panel's dialogs). */
  private _renderCancelDialog(lang: Lang) {
    return html`<pg-training-cancel-dialog
      .lang=${lang}
      .dialogKind=${"trcancel"}
      .heading=${t(lang, "training.cancel.title")}
      .pending=${this._cancelPending === true}
      .errorText=${this._cancelError}
      @pg-submit=${this._onCancelSubmit}
    ></pg-training-cancel-dialog>`;
  }

  protected render() {
    const lang = this._lang();
    const loadState = this._loadState;
    if (loadState === "not_loaded") {
      return this._renderNotLoaded(lang);
    }
    if (loadState === "forbidden") {
      return this._renderForbidden(lang);
    }
    if (this._state === null) {
      return loadState === "error"
        ? this._renderError(lang)
        : this._renderLoading(lang);
    }
    return this._renderPopulated(lang, this._state);
  }
}

if (!customElements.get("pg-training-tab")) {
  customElements.define("pg-training-tab", PgTrainingTab);
}
