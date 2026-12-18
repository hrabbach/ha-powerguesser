// The shared settings form kit's pure view model (Phase 22; D-13, D-14;
// UI-SPEC S70, S71).
//
// No Lit and no DOM: everything here is a `node --test` target (D-14). The kit
// owns two rules and nothing else:
//
//   - the refusal mapping: a server code plus an optional field becomes either
//     the stale kind (`conflict`), a field error on that field, or a card-level
//     banner. A code outside the closed set renders `settings.refused.unknown`
//     with the code as a `{code}` parameter (a text binding, never markup);
//   - the re-read rule: a re-read (a `pg-settings-saved` sibling, the toolbar
//     Refresh, a "Reload section") applies form values and the held `expect`
//     token only while the card is pristine. A dirty card keeps its draft and
//     its held token and takes only the read-only parts (UI-SPEC S70).
import { KNOWN_SETTINGS_CODES } from "./api.ts";
import type { ConsentPreviewState, ConsentState, PhaseChoice } from "./api.ts";
import type { StringKey } from "../i18n/en.ts";
import { t, type Lang } from "./i18n.ts";
import { formatCount } from "./format.ts";

/** How a refusal is displayed (UI-SPEC S71 "Refusal display"). */
export type SettingsRefusalKind = "stale" | "field" | "banner";

export interface SettingsRefusalView {
  kind: SettingsRefusalKind;
  /** The option key the error lands on, or null for a card-level banner. */
  field: string | null;
  key: StringKey;
  params: Record<string, string | number>;
}

/** Map one refusal to the display the card renders (UI-SPEC S71).
 *
 *  `conflict` is always the stale kind (its own banner, one Reload action); a
 *  known code with a field lands on that field with its own key; a known code
 *  without a field is a card-level banner; anything else prints
 *  `settings.refused.unknown` with the raw code in the `{code}` slot. */
export function settingsRefusalView(
  code: string,
  field: string | null,
): SettingsRefusalView {
  if (code === "conflict") {
    return { kind: "stale", field: null, key: "settings.stale", params: {} };
  }
  if (KNOWN_SETTINGS_CODES.includes(code)) {
    const key = `settings.refused.${code}` as StringKey;
    if (field !== null && field !== "") {
      return { kind: "field", field, key, params: {} };
    }
    return { kind: "banner", field: null, key, params: {} };
  }
  return {
    kind: "banner",
    field: null,
    key: "settings.refused.unknown",
    params: { code },
  };
}

/** A numeric field's allowed range, already formatted for display (S74). */
export interface RefusalRange {
  min: string;
  max: string;
}

/** The Token and cost limits card's two cross-field codes and their fields (S74).
 *
 *  The brackets in the UI-SPEC's refusal list are the fields these land on, and
 *  the card sends no field for either, so the mapping lives here beside the other
 *  view rules. */
export const BUDGET_CODE_FIELDS: Record<string, string> = {
  cost_limit_needs_prices: "month_cost_limit",
  max_tokens_above_run_cap: "max_tokens_per_call",
};

/** Map one Token and cost limits refusal to its display (S74; D-08, S71).
 *
 *  A cross-field code lands on its own field with its `settings.refused.<code>`
 *  sentence. `value_out_of_range` lands on the refused field and renders
 *  `settings.err.range` with that field's `{min}`/`{max}`, which the card formats
 *  from the server's `limits` (through `formatCount` for counts and the decimal
 *  formatter for prices and the limit) so the range is never hard-coded. Anything
 *  else (a conflict, `invalid_request`, an unknown code) falls through to the
 *  shared :func:`settingsRefusalView`. */
export function budgetRefusalView(
  code: string,
  field: string | null,
  formatRange: (field: string) => RefusalRange | null,
): SettingsRefusalView {
  if (code === "value_out_of_range") {
    const target = field ?? "";
    const range = target === "" ? null : formatRange(target);
    if (range !== null) {
      return {
        kind: "field",
        field: target,
        key: "settings.err.range",
        params: { min: range.min, max: range.max },
      };
    }
  }
  const target =
    field !== null && field !== "" ? field : (BUDGET_CODE_FIELDS[code] ?? null);
  return settingsRefusalView(code, target);
}

/** Map one Schedule refusal to its display (S75; D-08, S71).
 *
 *  `value_out_of_range` on the time renders `settings.err.time`; on the weekday,
 *  the mode or a missing field it renders `settings.err.choice`, and it always
 *  lands on that field. Everything else falls through to the shared view. */
export function scheduleRefusalView(
  code: string,
  field: string | null,
): SettingsRefusalView {
  if (code === "value_out_of_range") {
    const target = field ?? "schedule_time";
    const key: StringKey =
      target === "schedule_time" ? "settings.err.time" : "settings.err.choice";
    return { kind: "field", field: target, key, params: {} };
  }
  return settingsRefusalView(code, field);
}

/** Map one LLM probe-job failure to its display (S72 step 4/4a; D-25, plan 22-06).
 *
 *  The job's ``conflict`` code is the LLM card's own stale banner: the stale kind
 *  with the text key ``settings.llm.job_conflict`` and ``Reload section`` as its
 *  only action (owner decision D-25). Every other job code
 *  (``invalid_auth`` | ``cannot_connect`` | ``model_unusable``) is the shared
 *  danger banner ``settings.refused.<code>``. */
export function llmJobRefusalView(code: string): SettingsRefusalView {
  if (code === "conflict") {
    return { kind: "stale", field: null, key: "settings.llm.job_conflict", params: {} };
  }
  return settingsRefusalView(code, null);
}

/** Whether a consent-coupled edit should show the "consent will be asked again"
 *  notice (S71/S73/S76, SET-06, plan 22-08 Task 3).
 *
 *  True only while consent is currently GRANTED and the read-only preview of the
 *  edited endpoint or names setting says ``needs_consent``. A model-only edit fires
 *  no preview at all (``preview`` null) and a toggle back to the consented value
 *  answers ``needs_consent: false``, so neither shows a notice — and with consent
 *  not granted the block's own state is the message, so a notice about asking
 *  AGAIN would be wrong. The preview is read-only: it sends no request, accepts no
 *  token and never delays or blocks a Save press. */
export function consentNotice(
  currentState: ConsentState,
  preview: ConsentPreviewState | null | undefined,
): boolean {
  if (currentState !== "granted") {
    return false;
  }
  return preview?.needs_consent === true;
}

/** True when the draft differs from the last loaded values (UI-SPEC S71).
 *
 *  Shallow by design: every settings section is a flat mapping of scalars, and a
 *  missing key on either side counts as a difference. */
export function isDirty<T extends Record<string, unknown>>(
  draft: T,
  loaded: T,
): boolean {
  const keys = new Set([...Object.keys(draft), ...Object.keys(loaded)]);
  for (const key of keys) {
    if (draft[key] !== loaded[key]) {
      return true;
    }
  }
  return false;
}

/** A card's state: the loaded values, its held token, the draft and the rest. */
export interface SettingsCard<TValues, TReadOnly> {
  /** The last values loaded from the server (what `Discard changes` resets to). */
  values: TValues;
  /** The `expect` token the card holds; sent with the next save. */
  token: string;
  /** What the form currently shows. */
  draft: TValues;
  /** Everything the card shows but never edits (status rows, chips, job state). */
  readOnly: TReadOnly;
}

/** Apply one re-read to a card (UI-SPEC S70 "Refresh and sibling rule").
 *
 *  A pristine card takes the read's values and token (and its read-only parts); a
 *  dirty card keeps its draft and its held token and takes only the read-only
 *  parts, so a re-read can never defeat the stale guard. */
export function rebaseOnRead<TValues, TReadOnly>(
  card: SettingsCard<TValues, TReadOnly>,
  read: { values: TValues; token: string; readOnly: TReadOnly },
): SettingsCard<TValues, TReadOnly> {
  if (isDirty(card.draft as Record<string, unknown>, card.values as Record<string, unknown>)) {
    return {
      values: card.values,
      token: card.token,
      draft: card.draft,
      readOnly: read.readOnly,
    };
  }
  return {
    values: read.values,
    token: read.token,
    draft: read.values,
    readOnly: read.readOnly,
  };
}

// --- The background-job poller (S72 step 2, plan 22-06) ----------------------

/** How often the LLM card re-reads `settings/llm/state` while a probe runs
 *  (UI-SPEC S72 "Poll rule": a second, independent 3 s poll). */
export const SETTINGS_POLL_MS = 3000;

/** The injected dependencies of the job poller, so a fake clock and a stub read
 *  can drive it under `node --test`. */
export interface JobPollerOptions<T> {
  read: () => Promise<T>;
  /** True while the job the read describes still holds (the poll continues). */
  isRunning: (state: T) => boolean;
  setTimeout: (fn: () => void, ms: number) => number;
  clearTimeout: (id: number) => void;
  visible: () => boolean;
  connected: () => boolean;
  onState: (state: T) => void;
}

/** The poller's handle (UI-SPEC S72 "Poll rule"). */
export interface JobPoller {
  start(): void;
  stop(): void;
  visibilityChanged(): void;
}

/** A framework-free `SETTINGS_POLL_MS` poller with injected timers.
 *
 *  It reads every `SETTINGS_POLL_MS` only while the job is running, the page is
 *  visible and the connection is up; it reads at once when `start` is called or
 *  the page becomes visible again; a read that shows the job no longer running is
 *  the final one and the poll stops (S72 "one final read at the end"); a failed
 *  read keeps polling. A slower older read never overwrites a newer one
 *  (latest-read-wins by sequence number). */
export function createJobPoller<T>(options: JobPollerOptions<T>): JobPoller {
  const {
    read,
    isRunning,
    setTimeout: setTimer,
    clearTimeout: clearTimer,
    visible,
    connected,
    onState,
  } = options;
  let timer: number | null = null;
  let seq = 0;
  let stopped = false;

  function clear(): void {
    if (timer !== null) {
      clearTimer(timer);
      timer = null;
    }
  }

  function scheduleIfRunning(): void {
    clear();
    if (stopped || !connected() || !visible()) {
      return;
    }
    timer = setTimer(() => {
      void tick();
    }, SETTINGS_POLL_MS);
  }

  async function tick(): Promise<void> {
    clear();
    const mySeq = (seq += 1);
    let state: T;
    try {
      state = await read();
    } catch {
      if (mySeq === seq) {
        scheduleIfRunning();
      }
      return;
    }
    if (mySeq !== seq) {
      return;
    }
    onState(state);
    if (isRunning(state)) {
      scheduleIfRunning();
    } else {
      clear();
    }
  }

  return {
    start(): void {
      stopped = false;
      if (!connected() || !visible()) {
        clear();
        return;
      }
      void tick();
    },
    stop(): void {
      stopped = true;
      seq += 1;
      clear();
    },
    visibilityChanged(): void {
      if (stopped) {
        return;
      }
      if (visible() && connected()) {
        if (timer === null) {
          void tick();
        }
        return;
      }
      // Becoming hidden or disconnected: cancel the pending read so nothing is
      // read while hidden (S72 "no poll while hidden").
      clear();
    },
  };
}

// --- The Phase power card's pure rules (S77, plan 22-09; D-24) ---------------

/** The sentinel value of a phase select's "Other sensor" option (D-24, S77).
 *
 *  Distinct from every entity id and from the empty string (the "Not mapped"
 *  option), so the card can tell a typed id apart from a picked one. */
export const PHASE_OTHER = "\u0000other";

/** One options entry of a phase select (D-24, S77). */
export interface PhaseOption {
  /** The option's value: "" (Not mapped), an entity id, or :data:`PHASE_OTHER`. */
  value: string;
  kind: "none" | "listed" | "not_in_list" | "other";
  /** For a listed option: the server's label (a plain text binding). */
  label?: string;
  /** For a not-in-list option: the stored id the label's `{id}` names. */
  id?: string;
}

/** Build one phase select's option list (D-24, S77).
 *
 *  "Not mapped" is always first; then the server's own sorted choice list; then,
 *  when the stored id is not in that list, ONE extra option labelled
 *  `settings.phases.not_in_list` so a saved value is never dropped silently; then
 *  the `settings.choices.other` option last (owner decision D-24: no sensor is
 *  unreachable). A stored id that IS in the list is not duplicated. */
export function phaseOptions(
  choices: readonly PhaseChoice[],
  storedId: string | null,
): PhaseOption[] {
  const options: PhaseOption[] = [{ value: "", kind: "none" }];
  for (const choice of choices) {
    options.push({ value: choice.id, kind: "listed", label: choice.label });
  }
  if (storedId !== null && storedId !== "" && !choices.some((c) => c.id === storedId)) {
    options.push({ value: storedId, kind: "not_in_list", id: storedId });
  }
  options.push({ value: PHASE_OTHER, kind: "other" });
  return options;
}

/** The value one phase select sends for its current selection (D-24, S77).
 *
 *  `Other sensor` sends the TRIMMED typed text (`null` when the input is empty,
 *  which the card blocks Save on with `settings.err.entity_id`); a picked id (or a
 *  not-in-list stored id) sends itself; "Not mapped" sends `null`. The panel never
 *  checks the id itself — the server validates it. */
export function sensorFieldValue(choice: string, typed: string): string | null {
  if (choice === PHASE_OTHER) {
    const trimmed = typed.trim();
    return trimmed === "" ? null : trimmed;
  }
  return choice === "" ? null : choice;
}

/** A phase-sum check input: the result (or null while in flight), the two watt
 *  figures and a failed request's code (S77). */
export interface PhaseCheckInput {
  result: string | null;
  phase_w: number | null;
  grid_w: number | null;
  error: string | null;
}

/** The notice one phase-sum check shows: the text key and its params (S77).
 *
 *  A failed request wins (`settings.phases.check.error` with `{code}`), then a
 *  check in flight (`settings.phases.check.checking`), then the four result keys —
 *  `ok`/`inverted`/`mismatch` carry the two watt figures (`formatCount`, and
 *  `common.na` for a `null`), `skipped` carries none. It never blocks Save and
 *  never changes the Invert box: this rule only picks the text. */
export function phaseCheckView(lang: Lang, input: PhaseCheckInput): {
  key: StringKey;
  params: Record<string, string>;
} {
  if (input.error !== null) {
    return { key: "settings.phases.check.error", params: { code: input.error } };
  }
  if (input.result === null) {
    return { key: "settings.phases.check.checking", params: {} };
  }
  if (
    input.result === "ok" ||
    input.result === "inverted" ||
    input.result === "mismatch"
  ) {
    const na = t(lang, "common.na");
    return {
      key: `settings.phases.check.${input.result}` as StringKey,
      params: {
        phase: formatCount(lang, input.phase_w) ?? na,
        grid: formatCount(lang, input.grid_w) ?? na,
      },
    };
  }
  return { key: "settings.phases.check.skipped", params: {} };
}

// --- The Plug sessions card's pure rules (S78, plan 22-10; D-23, D-25) -------

/** The end-reason word of one earlier session (S78, D-25).
 *
 *  The closed set the server stores is `user` | `end_date` | `plug_metered`
 *  (`review_store.SESSION_END_*`); any other (or a missing) value prints the
 *  neutral `settings.sessions.reason.other`, so an unknown reason never shows a
 *  raw code. */
export function endReasonKey(reason: string | null | undefined): StringKey {
  if (reason === "user" || reason === "end_date" || reason === "plug_metered") {
    return `settings.sessions.reason.${reason}` as StringKey;
  }
  return "settings.sessions.reason.other";
}
