// Source-text guards for the settings cards (Phase 22; D-11, D-12, D-13, D-14;
// UI-SPEC S70, S71, S76, S81).
//
// Like components.test.ts, these are LitElements and cannot be imported under
// `node --test` (no DOM, no HTMLElement), so every invariant is pinned against
// the committed source text. Task 1 pins the card, the Settings area mount and
// the root toast hook; Task 2's state pins follow below the marker.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { en as EN_TABLE } from "../src/i18n/en.ts";

const CARD = readFileSync(
  new URL("../src/components/pg-settings-options-card.ts", import.meta.url),
  "utf8",
);
const TAB = readFileSync(
  new URL("../src/components/pg-training-tab.ts", import.meta.url),
  "utf8",
);
const ROOT = readFileSync(new URL("../src/panel.ts", import.meta.url), "utf8");
const FOCUS_LIB = readFileSync(new URL("../src/lib/focus.ts", import.meta.url), "utf8");
const EN = readFileSync(new URL("../src/i18n/en.ts", import.meta.url), "utf8");
const DE = readFileSync(new URL("../src/i18n/de.ts", import.meta.url), "utf8");

/** A block of `source` starting at the first line matching `start`. */
function block(source: string, start: string): string {
  const index = source.indexOf(start);
  assert.notEqual(index, -1, `missing block: ${start}`);
  return source.slice(index);
}

/** The slice of `source` from `start` (inclusive) to `end` (exclusive). */
function between(source: string, start: string, end: string): string {
  const from = source.indexOf(start);
  assert.notEqual(from, -1, `missing block start: ${start}`);
  const to = source.indexOf(end, from + start.length);
  assert.notEqual(to, -1, `missing block end: ${end}`);
  return source.slice(from, to);
}

test("pg-settings-options-card is defined behind the guard and is self-contained", () => {
  assert.match(
    CARD,
    /customElements\.get\("pg-settings-options-card"\)/,
    "guarded definition",
  );
  assert.match(CARD, /class PgSettingsOptionsCard extends LitElement/);
  // Self-contained (D-14): the card reads its own state on connect and holds its
  // own pending flag; no state lives in the tab or the root.
  assert.match(CARD, /connectedCallback\(\)/);
  assert.match(CARD, /getLearningSettings/);
  assert.match(CARD, /saveOptionsSettings/);
});

test("the card carries the three S76 check rows with their labels and descriptions", () => {
  // One row shape, driven by the three-entry table (each row independent).
  assert.equal((CARD.match(/type="checkbox"/g) ?? []).length, 1, "one row shape");
  for (const field of [
    "share_entity_names",
    "truncation_guard",
    "validate_after_learning",
  ]) {
    assert.ok(CARD.includes(`field: "${field}"`), `the table carries ${field}`);
  }
  for (const key of [
    "settings.options.names",
    "settings.options.names.desc",
    "settings.options.guard",
    "settings.options.guard.desc",
    "settings.options.validate",
    "settings.options.validate.desc",
  ]) {
    assert.ok(CARD.includes(`"${key}"`), `the card renders ${key}`);
  }
  assert.match(CARD, /checkRowStyles/, "the Phase 16 row geometry comes from fields.ts");
});

test("the save is one explicit press and the events carry the S81 names", () => {
  assert.match(CARD, /"settings\.options\.cta"/, "the Save label");
  assert.match(CARD, /variant="outlined"/, "outlined, never a filled control (C2)");
  assert.match(CARD, /"pg-settings-toast"/, "the root toast event");
  assert.match(CARD, /"settings\.toast\.options_saved"/, "the one toast key");
  assert.match(CARD, /"pg-settings-saved"/, "the saved event");
  assert.match(CARD, /section: "options"/, "the saved event names its section");
  // A write is only ever sent by the Save press (D-13): no input or change
  // handler on the form writes.
  assert.ok(
    !/@input=\$\{this\._onSave\}|@change=\$\{this\._onSave\}/.test(CARD),
    "editing never sends a write",
  );
});

test("the root hooks the settings toast onto the Training tab", () => {
  assert.match(
    ROOT,
    /@pg-settings-toast=\$\{this\._onSettingsToast\}/,
    "the tab's settings toast reaches the root",
  );
  assert.match(ROOT, /_onSettingsToast/, "the root composes it");
  const handler = block(ROOT, "_onSettingsToast");
  assert.match(handler, /_showToastText\(t\(/, "one text toast, composed from the key");
});

test("the Training tab mounts the Settings area only once learning/state has been read", () => {
  assert.match(TAB, /pg-settings-options-card/, "the card is mounted");
  assert.match(TAB, /"settings\.heading"/, "the Settings h2");
  const populated = block(TAB, "_renderPopulated");
  assert.match(populated, /pg-settings-options-card/, "mounted in the populated page");
  assert.match(populated, /settings\.heading/, "below card 4");
  assert.match(TAB, /@pg-settings-saved=\$\{this\._onSettingsSaved\}/, "the tab listens for a section save");
});

test("every shared settings string ships in en and de", () => {
  const keys = [
    "settings.heading",
    "settings.error.heading",
    "settings.discard",
    "settings.save.pending",
    "settings.stale",
    "settings.stale.action",
    "settings.refused.invalid_request",
    "settings.refused.unknown",
    "settings.options.heading",
    "settings.options.cta",
    "settings.toast.options_saved",
  ];
  for (const key of keys) {
    assert.ok(EN.includes(`"${key}"`), `en carries ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de carries ${key}`);
  }
});

test("no new settings string carries a percent or a URL literal", () => {
  const match = EN.match(/"settings\.[\w.]*":\s*"([^"]*)"/g) ?? [];
  for (const row of match) {
    assert.ok(!row.includes("%"), `percent in ${row}`);
    assert.ok(!row.includes("://"), `URL literal in ${row}`);
  }
});

// --- Task 2: the S70/S71 card states ---

const SETTINGS_STYLES = readFileSync(
  new URL("../src/styles/settings.ts", import.meta.url),
  "utf8",
);
const SETTINGS_VIEW = readFileSync(
  new URL("../src/lib/settings-view.ts", import.meta.url),
  "utf8",
);

test("the first read shows the 160 px placeholder under aria-busy", () => {
  assert.match(
    SETTINGS_STYLES,
    /\.skeleton\s*\{[^}]*height:\s*160px/,
    "the one 160 px block",
  );
  assert.match(CARD, /aria-busy="true"/, "busy while the first read is in flight");
  assert.match(CARD, /common\.loading/, "the visually hidden loading text");
});

test("a failed read shows the settings error block, and not loaded its sentence", () => {
  assert.match(CARD, /"settings\.error\.heading"/, "the card error heading");
  assert.match(CARD, /"error\.load_body"/, "the shared load-body sentence");
  assert.match(CARD, /"error\.retry"/, "the Try again text button");
  assert.match(CARD, /"error\.not_loaded"/, "the not-loaded sentence");
});

test("the locked fieldset restores the idle look while a write is in flight", () => {
  assert.match(
    CARD,
    /<fieldset \?disabled=\$\{/,
    "the fieldset is disabled while a write is in flight",
  );
  assert.match(SETTINGS_STYLES, /fieldset\[disabled\]/, "the locked-field rules exist");
  for (const rule of [
    "color: var(--pg-text)",
    "background: var(--pg-surface)",
    "border-color: var(--pg-control-border)",
    "opacity: 1",
    "cursor: not-allowed",
  ]) {
    assert.ok(
      SETTINGS_STYLES.includes(rule),
      `the locked fieldset look restores ${rule}`,
    );
  }
});

test("no control in the card is natively disabled (aria-disabled only)", () => {
  assert.ok(!CARD.includes("<button"), "buttons come from pg-button");
  // The only `disabled` usages are the fieldset's own (which the shared styles
  // un-grey, so a check row stays editable-looking while locked) and pg-button's
  // `.disabled` property, which renders aria-disabled="true" and keeps focus.
  // A real HTML ` disabled` attribute would be whitespace-prefixed.
  const code = CARD.replace(/\/\/.*$/gm, "");
  assert.ok(!/\sdisabled[\s=>]/.test(code), "no native disabled attribute");
});

test("editing or toggling a row sends no write (D-13)", () => {
  const toggle = between(CARD, "private _onToggle", "private _onSave");
  assert.ok(
    !toggle.includes("saveOptionsSettings"),
    "the toggle only updates the draft",
  );
  assert.match(
    CARD,
    /@change=\$\{\(event: Event\) => this\._onToggle\(row\.field, event\)\}/,
    "the row's change handler is the draft update",
  );
});

test("refusals render through settingsRefusalView, conflict as the stale banner", () => {
  assert.match(CARD, /settingsRefusalView/, "the mapping lives in settings-view.ts");
  assert.match(
    SETTINGS_VIEW,
    /"settings\.stale"/,
    "the stale banner text lives in the shared view model",
  );
  assert.match(CARD, /"settings\.stale\.action"/, "its one action");
  assert.match(CARD, /variant="danger"/, "a danger banner");
  assert.match(CARD, /role="alert"/, "the no-field refusal wrapper announces");
  assert.match(CARD, /tabindex="-1"/, "and is focusable");
  assert.ok(
    !/overwrite/i.test(CARD.replace(/\/\/.*$/gm, "")),
    "there is no overwrite control anywhere in the card",
  );
});

test("the card is dirty-aware, offers Discard and re-reads through rebaseOnRead", () => {
  assert.match(CARD, /isDirty/, "the dirty check");
  assert.match(CARD, /rebaseOnRead/, "the pristine rule on every re-read");
  assert.match(CARD, /"settings\.discard"/, "the Discard changes text button");
  assert.match(CARD, /async refresh\(/, "a public refresh for the tab's fan-out");
});

test("the tab fans a re-read out to every mounted settings card", () => {
  const toolbarRefresh = between(TAB, "refresh(): void", "private _onSettingsSaved");
  assert.match(
    toolbarRefresh,
    /_refreshSettingsCards\(\)/,
    "the toolbar Refresh re-reads the cards",
  );
  const saved = between(
    TAB,
    "private _onSettingsSaved",
    "private _refreshSettingsCards",
  );
  assert.match(saved, /_refreshSettingsCards\(\)/, "a section save re-reads the cards");
  const fanOut = between(TAB, "private _refreshSettingsCards", "private _onRetry");
  assert.match(fanOut, /pg-settings-options-card/, "the fan-out finds the cards");
  assert.match(fanOut, /\.refresh\(\)/, "and calls their public refresh");
});

// --- Task 1 (Plan 22-05): the Token and cost limits card ---

const BUDGET = readFileSync(
  new URL("../src/components/pg-settings-budget-card.ts", import.meta.url),
  "utf8",
);

test("pg-settings-budget-card is defined behind the guard and is self-contained", () => {
  assert.match(
    BUDGET,
    /customElements\.get\("pg-settings-budget-card"\)/,
    "guarded definition",
  );
  assert.match(BUDGET, /class PgSettingsBudgetCard extends LitElement/);
  assert.match(BUDGET, /connectedCallback\(\)/, "it reads its own state on connect");
  assert.match(BUDGET, /getLearningSettings/);
  assert.match(BUDGET, /saveBudgetSettings/);
});

test("the budget card carries the three S74 groups in order with their eight fields", () => {
  for (const key of [
    "settings.budget.group.run",
    "settings.budget.group.month",
    "settings.budget.group.price",
  ]) {
    assert.ok(BUDGET.includes(`"${key}"`), `the card renders ${key}`);
  }
  for (const field of [
    "max_tokens_per_call",
    "run_input_tokens",
    "run_output_tokens",
    "month_input_tokens",
    "month_output_tokens",
    "price_input_per_1m",
    "price_output_per_1m",
    "month_cost_limit",
  ]) {
    assert.ok(BUDGET.includes(`"${field}"`), `the card edits ${field}`);
  }
  const run = BUDGET.indexOf("settings.budget.group.run");
  const month = BUDGET.indexOf("settings.budget.group.month");
  const price = BUDGET.indexOf("settings.budget.group.price");
  assert.ok(run < month && month < price, "the groups read run, month, price");
  assert.ok(BUDGET.includes("<legend"), "each group carries a legend");
  assert.equal((BUDGET.match(/<fieldset/g) ?? []).length >= 1, true, "groups are fieldsets");
});

test("the budget card uses text inputs with inputmode and marks the section dirty-aware", () => {
  assert.match(BUDGET, /type="text"/, "a text input, never a number spinner");
  assert.match(BUDGET, /inputmode=/, "the numeric or decimal keypad hint");
  assert.match(BUDGET, /autocomplete="off"/);
  assert.match(BUDGET, /isDirty/, "the dirty check");
  assert.match(BUDGET, /rebaseOnRead/, "the pristine rule on every re-read");
  assert.match(BUDGET, /"settings\.discard"/, "the Discard changes text button");
  assert.match(BUDGET, /async refresh\(/, "a public refresh for the tab's fan-out");
  const code = BUDGET.replace(/\/\/.*$/gm, "");
  assert.ok(!/\bplaceholder=/.test(code), "no placeholder attribute anywhere");
  assert.ok(/max-inline-size|max-width/.test(code), "the inputs are width-capped");
});

test("the budget card's Save is one explicit press with the S74 cta, toast and section", () => {
  assert.match(BUDGET, /"settings\.budget\.cta"/, "the Save label");
  assert.match(BUDGET, /variant="outlined"/, "outlined, never a filled control");
  assert.match(BUDGET, /"settings\.toast\.budget_saved"/, "the one toast key");
  assert.match(BUDGET, /"pg-settings-saved"/, "the saved event");
  assert.match(BUDGET, /section: "budget"/, "the saved event names its section");
  assert.ok(
    !/@input=\$\{this\._onSave\}|@change=\$\{this\._onSave\}/.test(BUDGET),
    "editing never sends a write",
  );
});

test("the budget card refuses NaN locally with settings.err.number and formats from limits", () => {
  assert.match(BUDGET, /parseInputNumber/, "the shared parser");
  assert.match(BUDGET, /"settings\.err\.number"/, "the one client-side refusal");
  assert.match(BUDGET, /formatInputNumber/, "a stored number is rendered for the field");
  assert.match(BUDGET, /"settings\.range"/, "the range hint comes from the server limits");
  assert.match(BUDGET, /limits/, "the card reads the limits slice");
  assert.match(BUDGET, /budgetRefusalView/, "the refusal mapping lives in settings-view.ts");
});

test("the budget card is mounted in the Settings area before the options card", () => {
  assert.match(TAB, /pg-settings-budget-card/, "the card is mounted");
  const area = block(TAB, "_renderSettingsArea");
  const budgetAt = area.indexOf("pg-settings-budget-card");
  const optionsAt = area.indexOf("pg-settings-options-card");
  assert.ok(
    budgetAt !== -1 && optionsAt !== -1 && budgetAt < optionsAt,
    "the limits card sits before the options card",
  );
  assert.match(
    block(TAB, "private _refreshSettingsCards"),
    /pg-settings-budget-card/,
    "the fan-out reaches the limits card",
  );
});

test("every new budget and shared string ships in en and de", () => {
  const keys = [
    "settings.budget.heading",
    "settings.budget.lead",
    "settings.budget.group.run",
    "settings.budget.group.month",
    "settings.budget.group.price",
    "settings.budget.max_call",
    "settings.budget.run_in",
    "settings.budget.run_out",
    "settings.budget.month_in",
    "settings.budget.month_out",
    "settings.budget.price_in",
    "settings.budget.price_out",
    "settings.budget.limit",
    "settings.budget.price.hint",
    "settings.budget.limit.hint",
    "settings.budget.cta",
    "settings.toast.budget_saved",
    "settings.err.number",
    "settings.err.range",
    "settings.range",
    "settings.refused.cost_limit_needs_prices",
    "settings.refused.max_tokens_above_run_cap",
    "settings.refused.value_out_of_range",
  ];
  for (const key of keys) {
    assert.ok(EN.includes(`"${key}"`), `en carries ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de carries ${key}`);
  }
});

// --- Task 2 (Plan 22-05): the Schedule card ---

const SCHEDULE = readFileSync(
  new URL("../src/components/pg-settings-schedule-card.ts", import.meta.url),
  "utf8",
);
const FIELDS = readFileSync(
  new URL("../src/styles/fields.ts", import.meta.url),
  "utf8",
);

test("pg-settings-schedule-card is defined behind the guard and is self-contained", () => {
  assert.match(
    SCHEDULE,
    /customElements\.get\("pg-settings-schedule-card"\)/,
    "guarded definition",
  );
  assert.match(SCHEDULE, /class PgSettingsScheduleCard extends LitElement/);
  assert.match(SCHEDULE, /connectedCallback\(\)/);
  assert.match(SCHEDULE, /getLearningSettings/);
  assert.match(SCHEDULE, /saveScheduleSettings/);
});

test("the schedule card carries the mode and weekday selects and the time input", () => {
  assert.match(SCHEDULE, /"settings\.schedule\.off"/, "the off option");
  assert.match(SCHEDULE, /"settings\.schedule\.weekly"/, "the weekly option");
  assert.match(SCHEDULE, /"settings\.schedule\.mode"/, "the mode label");
  assert.match(SCHEDULE, /"settings\.schedule\.weekday"/, "the weekday label");
  assert.match(SCHEDULE, /"settings\.schedule\.time"/, "the time label");
  // Weekday names come from Intl with Monday first and the mon..sun codes.
  assert.match(SCHEDULE, /weekday: "long"/, "localized long weekday names");
  for (const code of ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]) {
    assert.ok(SCHEDULE.includes(`"${code}"`), `the weekday codes carry ${code}`);
  }
  assert.match(SCHEDULE, /type="time"/, "a native time input");
  assert.match(FIELDS, /input\[type="time"\]/, "the time input shares the field shape");
});

test("the schedule card always shows the weekday and time and sends HH:MM:SS", () => {
  const render = block(SCHEDULE, "protected render()");
  assert.ok(
    !/schedule\s*===\s*"weekly"\s*\?/.test(render),
    "weekday and time are never conditionally rendered",
  );
  assert.match(SCHEDULE, /:00/, "the client appends the seconds");
  assert.match(SCHEDULE, /"settings\.schedule\.when_hint"/, "the weekday hint");
  assert.match(SCHEDULE, /"settings\.schedule\.tz_hint"/, "the time hint names the zone");
  assert.match(SCHEDULE, /time_zone/, "the HA time zone comes from hass.config");
});

test("the schedule card's Save is one explicit press with the S75 cta, toast and section", () => {
  assert.match(SCHEDULE, /"settings\.schedule\.cta"/, "the Save label");
  assert.match(SCHEDULE, /variant="outlined"/, "outlined, never a filled control");
  assert.match(SCHEDULE, /"settings\.toast\.schedule_saved"/, "the one toast key");
  assert.match(SCHEDULE, /"pg-settings-saved"/, "the saved event");
  assert.match(SCHEDULE, /section: "schedule"/, "the saved event names its section");
  assert.match(SCHEDULE, /scheduleRefusalView/, "the refusal mapping lives in settings-view.ts");
  assert.ok(
    !/@input=\$\{this\._onSave\}|@change=\$\{this\._onSave\}/.test(SCHEDULE),
    "editing never sends a write",
  );
});

test("the schedule card is mounted after the limits card and reached by the fan-out", () => {
  assert.match(TAB, /pg-settings-schedule-card/, "the card is mounted");
  const area = block(TAB, "_renderSettingsArea");
  const budgetAt = area.indexOf("pg-settings-budget-card");
  const scheduleAt = area.indexOf("pg-settings-schedule-card");
  const optionsAt = area.indexOf("pg-settings-options-card");
  assert.ok(
    budgetAt !== -1 && scheduleAt !== -1 && optionsAt !== -1,
    "all three cards are mounted",
  );
  assert.ok(budgetAt < scheduleAt && scheduleAt < optionsAt, "limits, schedule, options");
  assert.match(
    block(TAB, "private _refreshSettingsCards"),
    /pg-settings-schedule-card/,
    "the fan-out reaches the schedule card",
  );
});

test("every new schedule string ships in en and de", () => {
  const keys = [
    "settings.schedule.heading",
    "settings.schedule.lead",
    "settings.schedule.mode",
    "settings.schedule.off",
    "settings.schedule.weekly",
    "settings.schedule.weekday",
    "settings.schedule.time",
    "settings.schedule.when_hint",
    "settings.schedule.tz_hint",
    "settings.schedule.cta",
    "settings.toast.schedule_saved",
    "settings.err.time",
    "settings.err.choice",
  ];
  for (const key of keys) {
    assert.ok(EN.includes(`"${key}"`), `en carries ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de carries ${key}`);
  }
});

// --- Task 3 (Plan 22-05): cap_reached lands on the limits card in the panel ---

const TRAINING_VIEW = readFileSync(
  new URL("../src/lib/training-view.ts", import.meta.url),
  "utf8",
);

test("the Training tab handles a settings-* refusal target itself, never by navigating", () => {
  const action = block(TAB, "private _onRefusalAction");
  assert.match(action, /_focusSettings/, "the in-tab branch calls the helper");
  assert.match(
    action,
    /startsWith\("settings-"\)/,
    "every settings-* target is caught inside the tab",
  );
  const branch = between(action, 'startsWith("settings-")', "this.dispatchEvent");
  assert.match(branch, /return/, "the settings branch never dispatches pg-training-navigate");
  assert.match(action, /pg-training-navigate/, "devices-report and the HA targets still dispatch");
  assert.match(
    between(action, "this.dispatchEvent", "detail:"),
    /pg-training-navigate/,
    "the dispatch survives for the other targets",
  );
});

test("the tab's settings focus helper finds the card and calls its focusTarget", () => {
  const focus = block(TAB, "private _focusSettings");
  assert.match(focus, /querySelector\(tag\)/, "the card is looked up by its tag");
  assert.match(focus, /focusTarget\?\.\("heading"\)/, "the card's public focusTarget is called");
  assert.match(
    TAB,
    /"settings-budget": "pg-settings-budget-card"/,
    "the budget navigation target maps to the limits card",
  );
  assert.match(
    TRAINING_VIEW,
    /"settings-budget"/,
    "the navigation target type carries the budget target",
  );
  assert.match(TRAINING_VIEW, /target: "settings-budget"/, "cap_reached points at the card");
});

test("the limits card scrolls its heading into view and focuses it, with a loading fallback", () => {
  const cardFocus = block(BUDGET, "private async _runFocus(");
  assert.match(
    cardFocus,
    /scrollIntoView\(\{ block: "start" \}\)/,
    "the heading is scrolled with block start (instant, so reduced motion is instant)",
  );
  assert.match(cardFocus, /heading\.focus\(\)/, "the heading takes the focus");
  // The loading/errored fallback is the shared rule in lib/focus.ts (D-09): the
  // block's retry button, the block itself or the placeholder takes the focus.
  assert.match(cardFocus, /focusStateBlock\(this\.renderRoot\)/, "the shared fallback is used");
  assert.match(FOCUS_LIB, /\.state, \.skeleton/, "the loading/errored fallback is found");
  assert.match(FOCUS_LIB, /focusResolved\(found, "pg-button"\)/, "the retry button takes the focus");
  assert.match(FOCUS_LIB, /\.focus\(\);\s*return found/, "the block itself takes it without one");
  assert.match(BUDGET, /scroll-margin-top: 16px/, "the heading keeps a 16 px scroll margin");
});

test("both linked cards share one focus request and one state-block rule (D-09)", () => {
  for (const [src, name] of [
    [LLM_CARD, "llm"],
    [BUDGET, "budget"],
  ] as const) {
    assert.match(src, /createFocusRequest\(\{/, `${name}: the shared request object`);
    assert.match(src, /focusStateBlock\(this\.renderRoot\)/, `${name}: the shared state-block rule`);
    assert.ok(
      !src.includes(".state, .skeleton"),
      `${name}: holds no query for the state block of its own`,
    );
    assert.match(src, /focusTarget\(kind: string\): void \{\s*this\._focusRequest\.request\(kind\);/);
    const refresh = between(src, "async refresh(", "\n  private ");
    assert.equal(
      (refresh.match(/this\._focusRequest\.settled\(\)/g) ?? []).length,
      2,
      `${name}: refresh() settles on the ok/thrown end and on the refused end`,
    );
    const disconnected = block(src, "disconnectedCallback(): void {");
    assert.match(
      disconnected.slice(0, 400),
      /this\._focusRequest\.drop\(\)/,
      `${name}: disconnectedCallback drops a kept request`,
    );
  }
  assert.match(
    block(LLM_CARD, "private async _runFocus("),
    /await button\?\.updateComplete;[\s\S]*shadowRoot\?\.querySelector<HTMLButtonElement>\("button"\)/,
    "the grant button's own update completes before its inner button is looked up",
  );
});

test("the retargeted cap_reached copy points at the limits card and ships in en and de", () => {
  for (const [table, name] of [
    [EN, "en"],
    [DE, "de"],
  ] as const) {
    assert.ok(table.includes(`"training.action.budget"`), `${name} carries the label`);
  }
  assert.match(TAB, /pg-banner/, "the refusal still renders through the banner");
  // The refusal block keeps its place: the navigation never clears it.
  const focus = block(TAB, "private _focusSettings");
  assert.ok(!focus.includes("this._refusal = null"), "the refusal is not cleared");
});

// --- The LLM endpoint card (S72, plan 22-06) ---------------------------------

const LLM_CARD = readFileSync(
  new URL("../src/components/pg-settings-llm-card.ts", import.meta.url),
  "utf8",
);

test("pg-settings-llm-card is defined behind the guard and is self-contained", () => {
  assert.match(LLM_CARD, /customElements\.get\("pg-settings-llm-card"\)/);
  assert.match(LLM_CARD, /class PgSettingsLlmCard extends LitElement/);
  assert.match(LLM_CARD, /connectedCallback\(\)/);
  assert.match(LLM_CARD, /getLlmSettings/);
  assert.match(LLM_CARD, /saveLlmSettings/);
});

test("the LLM card carries the S72 fields and the Save and test control", () => {
  assert.match(LLM_CARD, /settings\.llm\.base_url/);
  assert.match(LLM_CARD, /settings\.llm\.model"/);
  assert.match(LLM_CARD, /inputmode=\$\{url \? "url" : "text"\}/);
  assert.match(LLM_CARD, /settings\.llm\.cta/);
  assert.match(LLM_CARD, /settings\.llm\.pending/);
  assert.match(LLM_CARD, /settings\.llm\.testing/);
});

test("the key input carries no setting-derived name or id and never mirrors its value", () => {
  const keyRow = between(LLM_CARD, "private _renderKeyField", "private _renderStatus");
  const input = keyRow.slice(keyRow.indexOf("<input"), keyRow.indexOf("/>") + 2);
  assert.ok(input.length > 2, "the key input element is inside the key field row");
  // The input carries no id/name a password manager keys on, and its value lives
  // only in the element (never a mirrored Lit property).
  assert.ok(!/\bid=/.test(input), "no id on the key input");
  assert.ok(!/\bname=/.test(input), "no name on the key input");
  assert.ok(!/\.value=/.test(input), "no .value binding on the key input");
});

test("the API key field follows the D-09 attribute rules and the S72 chip and hint", () => {
  assert.match(LLM_CARD, /type="password"/);
  assert.match(LLM_CARD, /autocomplete="new-password"/);
  assert.match(LLM_CARD, /autocapitalize="off"/);
  assert.match(LLM_CARD, /spellcheck="false"/);
  assert.match(LLM_CARD, /data-lpignore/);
  assert.match(LLM_CARD, /data-1p-ignore/);
  // The chip is the server's own set/not-set boolean, and Base URL and Model stop
  // a password manager reading the saved endpoint as a user name.
  assert.match(LLM_CARD, /settings\.llm\.key\.set/);
  assert.match(LLM_CARD, /settings\.llm\.key\.not_set/);
  assert.match(LLM_CARD, /settings\.llm\.key\.hint/);
  assert.match(LLM_CARD, /llm_api_key_set/);
  // Both shared text fields (Base URL and Model) route through one renderer that
  // carries autocomplete="off", so a password manager never reads them as a user
  // name (S71).
  const textField = between(LLM_CARD, "private _renderTextField", "private _renderKeyField");
  assert.match(textField, /autocomplete="off"/, "Base URL and Model carry autocomplete=off");
  assert.match(LLM_CARD, /_renderTextField\(lang, "base_url"/);
  assert.match(LLM_CARD, /_renderTextField\(lang, "model"/);
  for (const key of [
    "settings.llm.key.set",
    "settings.llm.key.not_set",
    "settings.llm.key.hint",
    "settings.stale_key",
  ]) {
    assert.ok(EN.includes(`"${key}"`), `en ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de ${key}`);
  }
});

test("the key field is cleared on every exit path and never mirrored or echoed", () => {
  const clearCalls = LLM_CARD.match(/_clearKey\(\)/g) ?? [];
  assert.ok(
    clearCalls.length >= 4,
    `_clearKey() on every exit path (found ${clearCalls.length})`,
  );
  // A stale refusal clears the key and says so (S71).
  const stale = block(LLM_CARD, "private _showRefusalView");
  assert.match(stale, /_clearKey\(\)/, "a stale refusal clears the key");
  assert.match(LLM_CARD, /settings\.stale_key/, "the stale banner says the key was cleared");
  // Unmount and becoming offline clear it too.
  assert.ok(
    /disconnectedCallback\(\)[\s\S]{0,500}?_clearKey\(\)/.test(LLM_CARD),
    "unmount clears the key",
  );
  assert.ok(
    /offline === true\) \{\s*this\._clearKey\(\)/.test(LLM_CARD),
    "becoming offline clears the key",
  );
  // The key is read once, at send time, and passed straight to the service.
  const save = block(LLM_CARD, "private _onSave");
  assert.match(save, /const key = this\._keyEl\(\)\?\.value/);
  assert.match(save, /token: key/);
  // No browser storage, no page URL, no console output — and no key in an event
  // detail. (Plan 22-08: the consent block reads the ENDPOINT's location — local
  // or remote — from the read model, so the guard pins the page-location surfaces
  // the key must never reach rather than the bare word.)
  for (const word of ["localStorage", "sessionStorage", "history", "console"]) {
    assert.ok(!LLM_CARD.includes(word), `the card never references ${word}`);
  }
  assert.ok(
    !/window\.location|document\.location|\blocation\.(href|pathname|search|hash|assign|replace|reload|origin)\b/.test(
      LLM_CARD,
    ),
    "the card never reads or writes the page location",
  );
  for (const name of ["pg-settings-toast", "pg-settings-saved"]) {
    const at = LLM_CARD.indexOf(name);
    assert.notEqual(at, -1, `${name} is dispatched`);
    const around = LLM_CARD.slice(at, at + 240);
    assert.ok(!/token|_keyEl|\.value/.test(around), `${name} carries no key`);
  }
});

test("the LLM card polls through createJobPoller while the job runs", () => {
  assert.match(LLM_CARD, /createJobPoller/);
  assert.match(LLM_CARD, /isRunning: \(state\) => state\.job\.status === "running"/);
  assert.match(LLM_CARD, /visibilitychange/);
});

test("the LLM card is mounted first in the Settings area (LLM, limits, schedule, options)", () => {
  const area = block(TAB, "private _renderSettingsArea");
  const llm = area.indexOf("pg-settings-llm-card");
  const budget = area.indexOf("pg-settings-budget-card");
  const schedule = area.indexOf("pg-settings-schedule-card");
  const options = area.indexOf("pg-settings-options-card");
  assert.ok(
    llm >= 0 && llm < budget && budget < schedule && schedule < options,
    "order LLM, limits, schedule, options",
  );
});

test("the LLM card strings ship in both languages", () => {
  for (const key of [
    "settings.llm.heading",
    "settings.llm.cta",
    "settings.llm.testing",
    "settings.llm.model_mismatch",
    "settings.toast.llm_saved",
  ]) {
    assert.ok(EN.includes(`"${key}"`), `en ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de ${key}`);
  }
});

test("the LLM card carries the remove-endpoint state and the failure-banner copy", () => {
  assert.match(LLM_CARD, /settings\.llm\.remove_notice/);
  assert.match(LLM_CARD, /settings\.llm\.cta_remove/);
  assert.match(LLM_CARD, /settings\.llm\.pending_remove/);
  assert.match(LLM_CARD, /settings\.llm\.retype_key/);
  assert.match(LLM_CARD, /pg-notice/);
  // The three probe-failure codes ship in both languages (the banner maps each
  // to settings.refused.<code>).
  for (const key of [
    "settings.refused.invalid_auth",
    "settings.refused.cannot_connect",
    "settings.refused.model_unusable",
    "settings.refused.invalid_url",
    "settings.refused.model_required",
    "settings.refused.already_running",
  ]) {
    assert.ok(EN.includes(`"${key}"`), `en ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de ${key}`);
  }
});

// --- The LLM job lifecycle on the card (S72 step 4/4a, plan 22-06 Task 3) ----

test("the LLM card shows the job-conflict stale banner and focuses its only action", () => {
  assert.match(LLM_CARD, /llmJobRefusalView/);
  const show = block(LLM_CARD, "private _showRefusalView");
  assert.match(show, /\.stale pg-banner/, "the stale banner's action takes the focus");
  assert.match(LLM_CARD, /settings\.llm\.job_conflict|llmJobRefusalView\(/);
});

test("the LLM card adds settings.llm.retype_key only when a key had been typed", () => {
  assert.match(LLM_CARD, /this\._typedKeyOnSave = key !== ""/, "the typed key is captured");
  assert.match(LLM_CARD, /this\._retypeKey = this\._typedKeyOnSave/, "retype only when typed");
  assert.match(LLM_CARD, /settings\.llm\.retype_key/);
});

test("the LLM card fires the toast and banner only on an observed running -> ok/failed transition", () => {
  const handle = block(LLM_CARD, "private _handleState");
  assert.match(handle, /_observedRunning/, "tracks whether this card saw it run");
  assert.match(handle, /job\.finished_ms/, "a finished job is not replayed");
  assert.match(handle, /job\.status === "ok" \? "ok" : "failed"/, "the ended code is derived");
});

test("the LLM navigation target maps to the LLM card and focuses its Base URL field", () => {
  assert.match(TAB, /"settings-llm": "pg-settings-llm-card"/);
  const focus = block(TAB, "private _focusSettings");
  assert.match(focus, /focusTarget\?\.\("base_url"\)/, "the Base URL field takes the focus");
  assert.match(TRAINING_VIEW, /target: "settings-llm"/, "no_endpoint points at the card");
  assert.ok(EN.includes(`"training.action.llm"`), "en label");
  assert.ok(DE.includes(`"training.action.llm"`), "de label");
  assert.ok(!EN.includes(`"training.action.configure"`), "the Configure label is gone (en)");
  assert.ok(!DE.includes(`"training.action.configure"`), "the Configure label is gone (de)");
});

test("the job-conflict copy ships in both languages", () => {
  for (const [table, name] of [
    [EN, "en"],
    [DE, "de"],
  ] as const) {
    assert.ok(table.includes(`"settings.llm.job_conflict"`), `${name} conflict copy`);
  }
});

// --- The write-only key (Task 1) and the Remove-key checkbox (Task 2) ---------

test("the Remove-key checkbox follows the server's key state and ships as clear_key", () => {
  assert.match(LLM_CARD, /settings\.llm\.clear_key/);
  assert.match(LLM_CARD, /settings\.llm\.clear_key\.hint/);
  // The Phase 16 check-row geometry, not a second checkbox shape.
  assert.match(LLM_CARD, /checkRowStyles/);
  // Rendered only while the server says a key is stored (S72 field 4).
  const clearRow = block(LLM_CARD, "private _renderKeyClearRow");
  assert.match(clearRow, /api_key_set !== true/);
  assert.match(clearRow, /return nothing/);
  // Its value is read BEFORE the field is cleared and sent as clear_key.
  const save = block(LLM_CARD, "private _onSave");
  const readAt = save.indexOf("const clearKey = this._clearKeyChecked");
  assert.ok(readAt >= 0, "the tick is captured before the press");
  assert.ok(save.indexOf("this._clearKey()") > readAt, "the clear comes after the read");
  assert.match(save, /clear_key: clearKey/);
  // Ticking it is dirtiness (S71), and clearing unticks it.
  assert.match(block(LLM_CARD, "private _dirty("), /this\._clearKeyChecked/);
  assert.match(block(LLM_CARD, "private _clearKey("), /this\._clearKeyChecked = false/);
  for (const key of ["settings.llm.clear_key", "settings.llm.clear_key.hint"]) {
    assert.ok(EN.includes(`"${key}"`), `en ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de ${key}`);
  }
});

// --- The consent block (S73; plan 22-08 Task 1) -------------------------------

test("the LLM card carries the S73 consent block: heading, three states and the disclosure", () => {
  const render = block(LLM_CARD, "_renderConsent");
  assert.match(render, /settings\.consent\.heading/, "the block heading");
  assert.match(render, /settings\.consent\.none/, "the no_endpoint state");
  assert.match(render, /settings\.consent\.chip\.needed/, "the needed chip");
  assert.match(render, /settings\.consent\.chip\.granted/, "the granted chip");
  assert.match(render, /settings\.consent\.lead/, "the needed lead");
  assert.match(render, /settings\.consent\.granted/, "the granted sentence");
  for (const row of [
    "settings.consent.row.endpoint",
    "settings.consent.row.location",
    "settings.consent.row.transport",
    "settings.consent.row.model",
    "settings.consent.row.names",
    "settings.consent.row.size",
  ]) {
    assert.ok(LLM_CARD.includes(`"${row}"`), `the facts dl renders ${row}`);
  }
  for (const key of [
    "settings.consent.sent.1",
    "settings.consent.sent.2",
    "settings.consent.sent.3",
    "settings.consent.sent.4",
    "settings.consent.not_sent",
    "settings.consent.masked",
    "settings.consent.provider",
    "settings.consent.ask_again",
  ]) {
    assert.ok(LLM_CARD.includes(`"${key}"`), `the disclosure carries ${key}`);
  }
  assert.match(LLM_CARD, /settings\.consent\.grant/, "the Grant consent button");
  assert.match(LLM_CARD, /settings\.consent\.pending/, "the in-flight label");
});

test("the grant sends exactly the saved endpoint and names the block shows (never the draft)", () => {
  assert.match(LLM_CARD, /grantConsent\(/, "the grant command is called");
  const grant = block(LLM_CARD, "private _onGrantConsent");
  assert.match(grant, /readOnly\.consent/, "the saved consent block is the source");
  assert.match(grant, /\.endpoint/, "the displayed origin is echoed");
  assert.match(grant, /\.names/, "the displayed names flag is echoed");
  assert.ok(
    !/draft\.base_url|draft\.consent/.test(grant),
    "the draft endpoint is never sent",
  );
});

test("the consent block is a read-only part of the card and reads the saved state", () => {
  const apply = block(LLM_CARD, "private _applyState");
  assert.match(apply, /consent: state\.consent/, "the block comes from the read model");
  const draft = between(LLM_CARD, "type LlmDraft", ";");
  assert.ok(
    !/consent/.test(draft),
    "the block is never part of the draft (the grant sends the saved state)",
  );
  assert.match(LLM_CARD, /type LlmReadOnly/, "the read-only parts carry it");
});

test("the no_consent refusal's settings-consent target focuses the grant control", () => {
  assert.match(TAB, /"settings-consent": "pg-settings-llm-card"/, "the target maps to the LLM card");
  const focus = block(TAB, "private _focusSettings");
  assert.match(focus, /focusTarget\?\.\("grant"\)/, "the grant control takes the focus");
  assert.match(TRAINING_VIEW, /target: "settings-consent"/, "no_consent points at the block");
  assert.match(TRAINING_VIEW, /actionLabel: "training\.action\.consent"/, "its label");
  assert.ok(!TRAINING_VIEW.includes(`"ha-repairs"`), "the in-HA Repairs target is gone");
});

test("the consent block strings ship in en and de", () => {
  for (const key of [
    "settings.consent.heading",
    "settings.consent.none",
    "settings.consent.chip.needed",
    "settings.consent.chip.granted",
    "settings.consent.lead",
    "settings.consent.granted",
    "settings.consent.row.endpoint",
    "settings.consent.row.location",
    "settings.consent.local",
    "settings.consent.remote",
    "settings.consent.row.transport",
    "settings.consent.https",
    "settings.consent.http",
    "settings.consent.row.model",
    "settings.consent.row.names",
    "settings.consent.names_in",
    "settings.consent.names_out",
    "settings.consent.row.size",
    "settings.consent.size",
    "settings.consent.sent.1",
    "settings.consent.sent.2",
    "settings.consent.sent.3",
    "settings.consent.sent.4",
    "settings.consent.not_sent",
    "settings.consent.masked",
    "settings.consent.provider",
    "settings.consent.ask_again",
    "settings.consent.grant",
    "settings.consent.pending",
    "settings.consent.dirty_reason",
    "settings.consent.refused.endpoint_changed",
    "settings.toast.consent_granted",
    "training.action.consent",
  ]) {
    assert.ok(EN.includes(`"${key}"`), `en ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de ${key}`);
  }
  assert.ok(!EN.includes(`"training.action.repairs"`), "the Repairs action label is gone (en)");
  assert.ok(!DE.includes(`"training.action.repairs"`), "the Repairs action label is gone (de)");
});

// --- The grant control's states (S73; plan 22-08 Task 2) ---------------------

test("the grant control is aria-disabled and focusable with the dirty reason", () => {
  const disabled = block(LLM_CARD, "private _consentDisabled(");
  assert.match(disabled, /this\._consentPending === true/, "in flight disables it");
  assert.match(disabled, /this\.offline === true/, "offline disables it");
  assert.match(disabled, /this\._dirty\(\)/, "a dirty card disables it");
  // aria-disabled plus a visible description, never a native disabled attribute.
  const render = block(LLM_CARD, "_renderConsent");
  assert.match(render, /\.disabled=\$\{this\._consentDisabled\(\)\}/, "aria-disabled");
  assert.match(render, /\.description=\$\{this\._consentDescription\(lang\)\}/, "description");
  assert.match(
    block(LLM_CARD, "private _consentDescription"),
    /settings\.consent\.dirty_reason/,
    "the dirty reason is the description",
  );
});

test("the llm fieldset stays unlocked while the grant is in flight", () => {
  // The grant is not a settings save: only a save press or a running probe locks
  // the fieldset, so _consentPending must never appear in that expression.
  const fieldset = LLM_CARD.slice(
    LLM_CARD.indexOf("fieldset ?disabled="),
    LLM_CARD.indexOf("fieldset ?disabled=") + 120,
  );
  assert.ok(
    !fieldset.includes("_consentPending"),
    "the grant never locks the endpoint fieldset (S73)",
  );
  assert.match(fieldset, /this\._pending === true \|\| this\._jobRunning\(\)/);
});

test("the grant's ok path shows the toast and focuses the block heading", () => {
  const grant = block(LLM_CARD, "private _onGrantConsent");
  assert.match(grant, /grantConsent\(this\.hass/, "the grant command is called");
  assert.match(grant, /settings\.toast\.consent_granted/, "the granted toast");
  assert.match(grant, /_applyState\(result\.state, false\)/, "the block re-bases from the answer");
  assert.match(grant, /CONSENT_HEADING_ID/, "the block heading takes the focus");
});

test("the grant's endpoint_changed path shows the block banner, re-reads and focuses it", () => {
  const grant = block(LLM_CARD, "private _onGrantConsent");
  assert.match(grant, /result\.refused\.code === "endpoint_changed"/, "the drift branch");
  assert.match(grant, /settings\.consent\.refused\.endpoint_changed/, "the block's own banner key");
  assert.match(grant, /await this\.refresh\(\)/, "the facts are re-read (S73)");
  assert.match(grant, /CONSENT_REFUSAL_SELECTOR/, "the banner takes the focus");
  // Any other refusal uses the card's own display, never the block banner.
  assert.match(grant, /this\._showRefusal\(result\.refused\.code, result\.refused\.field\)/);
  const refusal = block(LLM_CARD, "private _renderConsentRefusal");
  assert.match(refusal, /pg-banner/, "the block banner renders through pg-banner");
  assert.match(refusal, /variant="danger"/, "it is the danger variant");
});

// --- The consent-coupled notices (S71/S73/S76; plan 22-08 Task 3) -----------

test("settings-view owns the consent notice rule and both cards use it", () => {
  assert.match(SETTINGS_VIEW, /export function consentNotice/, "the shared pure rule");
  assert.match(LLM_CARD, /consentNotice\(/, "the LLM card asks the shared rule");
  assert.match(CARD, /consentNotice\(/, "the options card asks the shared rule");
});

test("the LLM card fires the preview on the Base URL change event, latest wins", () => {
  assert.match(LLM_CARD, /previewConsent\(/, "the read-only preview command is used");
  assert.match(LLM_CARD, /@change=\$\{\(event: Event\) => this\._onFieldChange\(field, event\)\}/);
  const change = block(LLM_CARD, "private _onFieldChange");
  assert.match(change, /field !== "base_url"/, "only the Base URL fires it");
  const preview = block(LLM_CARD, "private async _previewOrigin");
  assert.match(preview, /_previewSeq/, "a sequence number guards the latest read");
  assert.match(preview, /seq !== this\._previewSeq/, "a slower older read is dropped");
  // The notice is a neutral pg-notice under field 1, only after a real edit.
  assert.match(LLM_CARD, /settings\.llm\.consent_again_origin/);
  assert.match(
    block(LLM_CARD, "private _consentAgainNotice"),
    /draftUrl === savedUrl/,
    "an untouched (or reverted) address shows nothing",
  );
});

test("the options card fires the preview on the names toggle and shows its own notice", () => {
  assert.match(CARD, /previewConsent\(/, "the preview command is called");
  const toggle = block(CARD, "private _onToggle");
  assert.match(toggle, /share_entity_names|consentRow|row\.consent/, "only the names row asks");
  assert.match(CARD, /settings\.options\.consent_again/, "the row's own notice key");
  assert.match(CARD, /pg-notice/, "a neutral notice");
  // The notice sits under the names row and is cleared by a toggle back.
  const notice = block(CARD, "_renderConsentAgain");
  assert.match(notice, /consentNotice\(/, "the shared rule decides");
  assert.match(notice, /draftChanged|draft\[/, "the live draft decides, not a stale flag");
});

test("the blank-address remove notice names the consent-bound configuration too", () => {
  for (const [table, name] of [
    [EN, "en"],
    [DE, "de"],
  ] as const) {
    const match = table.match(/"settings\.llm\.remove_notice":\s*\n?\s*"([^"]*)"/);
    assert.ok(match, `${name} carries the remove notice`);
    const text = match[1];
    assert.ok(/consent|Zustimmung/i.test(text), `${name} names the consent it drops: ${text}`);
    assert.ok(/api key|API-Schlüssel/i.test(text), `${name} names the stored key: ${text}`);
  }
});

test("a names save re-reads the LLM card, so its consent block is never stale (RESEARCH P11)", () => {
  // The options card's names toggle reaches the LLM card's consent block through the
  // tab's one pg-settings-saved fan-out: the block is a read-only part and always
  // updates, so the chip and the facts cannot go stale.
  const fanOut = between(TAB, "private _refreshSettingsCards", "private _onRetry");
  assert.match(fanOut, /pg-settings-llm-card/, "the LLM card is in the fan-out selector");
  assert.match(fanOut, /\.refresh\(\)/, "its public refresh runs");
});

// --- The Phase power card and the Devices-tab Settings area (Plan 22-09, S77) --

const PHASES = readFileSync(
  new URL("../src/components/pg-settings-phases-card.ts", import.meta.url),
  "utf8",
);
const DEVICES = readFileSync(
  new URL("../src/components/pg-devices-tab.ts", import.meta.url),
  "utf8",
);

test("pg-settings-phases-card is defined behind the guard and is self-contained", () => {
  assert.match(
    PHASES,
    /customElements\.get\("pg-settings-phases-card"\)/,
    "guarded definition",
  );
  assert.match(PHASES, /class PgSettingsPhasesCard extends LitElement/);
  assert.match(PHASES, /connectedCallback\(\)/, "it reads its own state on connect");
  assert.match(PHASES, /getPhaseSettings/);
  assert.match(PHASES, /savePhaseSettings/);
  assert.match(PHASES, /checkPhases/, "the read-only check is its own request");
});

test("the phases card carries the three phase selects, the list hint and the truncation note", () => {
  for (const key of [
    "settings.phases.heading",
    "settings.phases.lead",
    "settings.phases.l1",
    "settings.phases.l2",
    "settings.phases.l3",
    "settings.phases.none",
    "settings.phases.not_in_list",
    "settings.phases.list_hint",
    "settings.choices.truncated",
  ]) {
    assert.ok(PHASES.includes(`"${key}"`), `the card renders ${key}`);
  }
  const renderCode = PHASES.replace(/\/\/.*$/gm, "");
  assert.equal(
    (renderCode.match(/<select/g) ?? []).length,
    1,
    "one select shape, driven by the three-entry field table",
  );
  for (const field of ["phase_l1", "phase_l2", "phase_l3"]) {
    assert.ok(PHASES.includes(`"${field}"`), `the field table carries ${field}`);
  }
  assert.match(PHASES, /phaseOptions/, "the option list comes from settings-view.ts");
});

test("the phases card names the power sensors on the grid meter's device as one read-only line (D-14)", () => {
  const code = PHASES.replace(/\/\/.*$/gm, "");
  const block = between(code, 'class="list-notes"', "</div>");
  for (const key of ["settings.phases.grid_sensors", "settings.phases.grid_sensors_none"]) {
    assert.ok(block.includes(`"${key}"`), `${key} sits inside .list-notes`);
  }
  assert.ok(
    block.indexOf("settings.phases.list_hint") < block.indexOf("settings.phases.grid_sensors"),
    "the grid-meter line follows the list hint",
  );
  assert.ok(
    block.indexOf("settings.choices.truncated") < block.indexOf("settings.phases.grid_sensors"),
    "and it is the last line of the block",
  );
  assert.match(
    code,
    /grid_device_sensors/,
    "the card keeps the server's rows beside the choices",
  );
  assert.match(
    block,
    /\.map\(\(row\) => row\.label\)\s*\.join\(", "\)/,
    "the labels are joined with a comma in server order",
  );
  assert.match(block, /<p class="field-hint pg-label">/, "the existing hint element");
  assert.doesNotMatch(
    block,
    /<(button|input|select|a|pg-button|pg-chip|pg-icon|svg)\b|@click|\.innerHTML|unsafeHTML/,
    "no control, link, icon or raw markup: a text binding only",
  );
  assert.match(
    PHASES,
    /\.list-notes \.field-hint\s*\{\s*overflow-wrap:\s*anywhere;\s*\}/,
    "a long entity id wraps inside the card",
  );
});

test("the phases card shows an entity ID input for Other sensor with the S71 geometry", () => {
  for (const key of [
    "settings.choices.other",
    "settings.choices.entity_id",
    "settings.choices.entity_id.hint",
    "settings.err.entity_id",
  ]) {
    assert.ok(PHASES.includes(`"${key}"`), `the card renders ${key}`);
  }
  assert.match(PHASES, /PHASE_OTHER/, "the Other sentinel comes from settings-view.ts");
  assert.match(PHASES, /sensorFieldValue/, "the trimmed typed text is the value");
  assert.match(PHASES, /type="text"/, "a text input, never a number control");
  assert.match(PHASES, /autocomplete="off"/);
  assert.match(PHASES, /autocapitalize="off"/);
  assert.match(PHASES, /spellcheck="false"/);
  const code = PHASES.replace(/\/\/.*$/gm, "");
  assert.ok(!/\bplaceholder=/.test(code), "no placeholder anywhere");
  assert.ok(!/\bpattern=/.test(code), "no pattern attribute");
  assert.ok(!/\bmaxlength=/.test(code), "no length attribute");
  assert.match(code, /fieldStyles/, "the S71 input geometry is the shared field shape");
});

test("the phases card's Invert row is explicit and the check never touches it", () => {
  assert.match(PHASES, /checkRowStyles/, "the Phase 16 row geometry comes from fields.ts");
  assert.match(PHASES, /"settings\.phases\.invert"/, "the Invert label");
  assert.match(PHASES, /"settings\.phases\.invert\.desc"/, "its description");
  assert.match(PHASES, /type="checkbox"/, "a real checkbox");
  assert.ok(
    !/_onInvert[\s\S]{0,400}_requestCheck\(\)/.test(PHASES),
    "toggling Invert never requests a check",
  );
  assert.ok(
    !/_requestCheck[\s\S]{0,400}invert_phases\s*=/.test(PHASES),
    "a check never changes the Invert box",
  );
});

test("the phases card renders the check notice with its title, keys and Check again", () => {
  assert.match(PHASES, /pg-notice/, "the neutral notice");
  assert.match(PHASES, /"settings\.phases\.check\.title"/);
  assert.match(PHASES, /"settings\.phases\.check\.again"/, "the Check again text button");
  assert.match(PHASES, /phaseCheckView/, "the six states come from settings-view.ts");
  assert.match(PHASES, /_requestCheck\(\);/, "the select change requests a fresh reading");
  assert.ok(
    !/@input=\$\{this\._onSave\}|@change=\$\{this\._onSave\}/.test(PHASES),
    "editing never sends a write",
  );
});

test("the phases card shows the clear notice only with a saved mapping and all selects unmapped", () => {
  assert.match(PHASES, /"settings\.phases\.clear_notice"/);
  assert.match(PHASES, /_draftEmpty\(\)\s*&&\s*this\._savedMapping\(\)/, "the exact condition");
});

test("the phases card's Save is one explicit press with the S77 cta, toast and section", () => {
  assert.match(PHASES, /"settings\.phases\.cta"/, "the Save label");
  assert.match(PHASES, /variant="outlined"/, "outlined, never a filled control");
  assert.match(PHASES, /"settings\.toast\.phases_saved"/, "the one toast key");
  assert.match(PHASES, /"pg-settings-saved"/, "the saved event");
  assert.match(PHASES, /section: "phases"/, "the saved event names its section");
  assert.match(PHASES, /settingsRefusalView/, "the refusal mapping lives in settings-view.ts");
});

test("the Devices tab shows the Settings area below the list and never under a single-pane detail", () => {
  assert.match(DEVICES, /pg-settings-phases-card/, "the card is mounted");
  assert.match(DEVICES, /"settings\.heading"/, "the Settings h2");
  const render = block(DEVICES, "protected render()");
  // The exact render condition (D-11): not forbidden, not not_loaded, and either
  // two-pane or nothing selected and no comparison open.
  assert.match(
    DEVICES,
    /view\.kind !== "forbidden" &&\s*\n\s*view\.kind !== "not_loaded" &&\s*\n\s*\(this\.wide \|\| \(this\.selected === null && this\.compare === null\)\)/,
    "the exact visibility condition",
  );
  // The area renders BELOW `.tab-body`.
  const bodyAt = render.indexOf('class="tab-body');
  const areaCallAt = render.indexOf("_renderSettingsArea");
  assert.ok(
    bodyAt !== -1 && areaCallAt !== -1 && bodyAt < areaCallAt,
    "the area renders below the list/detail",
  );
  assert.match(DEVICES, /_renderSettingsArea/, "the area is its own render");
});

test("the devices tab's settings toast reaches the root, and hass is passed in", () => {
  assert.match(
    ROOT,
    /<pg-devices-tab[\s\S]*?\.hass=\$\{this\.hass\}[\s\S]*?@pg-settings-toast=\$\{this\._onSettingsToast\}/,
    "the devices tab gets hass and its toast reaches the root",
  );
});

test("every new phases string ships in en and de", () => {
  const keys = [
    "settings.phases.heading",
    "settings.phases.lead",
    "settings.phases.l1",
    "settings.phases.l2",
    "settings.phases.l3",
    "settings.phases.none",
    "settings.phases.not_in_list",
    "settings.phases.list_hint",
    "settings.phases.invert",
    "settings.phases.invert.desc",
    "settings.phases.check.title",
    "settings.phases.check.ok",
    "settings.phases.check.inverted",
    "settings.phases.check.mismatch",
    "settings.phases.check.skipped",
    "settings.phases.check.checking",
    "settings.phases.check.error",
    "settings.phases.check.again",
    "settings.phases.clear_notice",
    "settings.phases.cta",
    "settings.toast.phases_saved",
    "settings.choices.truncated",
    "settings.choices.other",
    "settings.choices.entity_id",
    "settings.choices.entity_id.hint",
    "settings.err.entity_id",
    "settings.refused.not_power_sensor",
    "settings.refused.duplicate_phase",
    "settings.refused.phase_self_reference",
    "settings.refused.phase_is_source",
  ];
  for (const key of keys) {
    assert.ok(EN.includes(`"${key}"`), `en carries ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de carries ${key}`);
  }
});

// --- The Plug sessions card (S78, plan 22-10; SET-05, D-23, D-24) ------------

const SESSIONS = readFileSync(
  new URL("../src/components/pg-settings-sessions-card.ts", import.meta.url),
  "utf8",
);

test("pg-settings-sessions-card is defined behind the guard and is self-contained", () => {
  assert.match(
    SESSIONS,
    /customElements\.get\("pg-settings-sessions-card"\)/,
    "guarded definition",
  );
  assert.match(SESSIONS, /class PgSettingsSessionsCard extends LitElement/);
  assert.match(SESSIONS, /connectedCallback\(\)/, "it reads its own state on connect");
  assert.match(SESSIONS, /getSessions/);
  assert.match(SESSIONS, /startSession/);
  const code = SESSIONS.replace(/\/\/.*$/gm, "");
  assert.ok(!/expect\b/.test(code), "sessions carry no expect token (D-23)");
});

test("the sessions card carries the running block and the start form", () => {
  for (const key of [
    "settings.sessions.heading",
    "settings.sessions.lead",
    "settings.sessions.active.heading",
    "settings.sessions.active.empty",
    "settings.sessions.started",
    "settings.sessions.ends",
    "settings.sessions.target_gone",
    "settings.sessions.start.heading",
    "settings.sessions.plug",
    "settings.sessions.target",
    "settings.sessions.group.candidates",
    "settings.sessions.group.devices",
    "settings.sessions.pick",
    "settings.sessions.end_at",
    "settings.sessions.end.hint",
    "settings.sessions.cta",
    "settings.sessions.cta.pending",
    "settings.sessions.reason_pick",
    "settings.toast.session_started",
  ]) {
    assert.ok(SESSIONS.includes(`"${key}"`), `the card renders ${key}`);
  }
  assert.match(SESSIONS, /type="datetime-local"/, "the planned-end input");
});

test("the sessions card's target select has the two optgroups and the plug select ends with Other", () => {
  const code = SESSIONS.replace(/\/\/.*$/gm, "");
  assert.equal((code.match(/<optgroup/g) ?? []).length, 2, "two optgroups");
  assert.match(SESSIONS, /"settings\.sessions\.group\.candidates"/);
  assert.match(SESSIONS, /"settings\.sessions\.group\.devices"/);
  assert.match(SESSIONS, /PHASE_OTHER/, "the Other sentinel comes from settings-view.ts");
  assert.match(SESSIONS, /sensorFieldValue/, "the trimmed typed text is the value");
  assert.match(SESSIONS, /"settings\.choices\.other"/, "the Other option");
  assert.match(SESSIONS, /"settings\.choices\.entity_id"/, "its entity ID input");
  assert.match(SESSIONS, /"settings\.choices\.entity_id\.hint"/);
  assert.match(SESSIONS, /"settings\.choices\.truncated"/, "the truncation note");
  assert.match(SESSIONS, /type="text"/, "a text input, never a number control");
});

test("the devices tab mounts the sessions card after the phases card", () => {
  assert.match(DEVICES, /pg-settings-sessions-card/, "the card is mounted");
  const phasesAt = DEVICES.indexOf("pg-settings-phases-card");
  const sessionsAt = DEVICES.indexOf("pg-settings-sessions-card");
  assert.ok(
    phasesAt !== -1 && sessionsAt !== -1 && phasesAt < sessionsAt,
    "the sessions card follows the phases card",
  );
  assert.match(DEVICES, /pg-settings-sessions-card[\s\S]*?\.tz=\$\{this\.tz\}/, "it gets the HA time zone");
});

test("every new sessions string ships in en and de", () => {
  const keys = [
    "settings.sessions.heading",
    "settings.sessions.lead",
    "settings.sessions.active.heading",
    "settings.sessions.active.empty",
    "settings.sessions.started",
    "settings.sessions.ends",
    "settings.sessions.target_gone",
    "settings.sessions.start.heading",
    "settings.sessions.plug",
    "settings.sessions.target",
    "settings.sessions.group.candidates",
    "settings.sessions.group.devices",
    "settings.sessions.pick",
    "settings.sessions.end_at",
    "settings.sessions.end.hint",
    "settings.sessions.cta",
    "settings.sessions.cta.pending",
    "settings.sessions.reason_pick",
    "settings.toast.session_started",
    "settings.refused.plug_self_reference",
    "settings.refused.plug_is_source",
    "settings.refused.plug_in_session",
    "settings.refused.target_gone",
    "settings.refused.end_date_past",
  ];
  for (const key of keys) {
    assert.ok(EN.includes(`"${key}"`), `en carries ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de carries ${key}`);
  }
});

test("the sessions card's running rows carry an End session control with no dialog", () => {
  assert.match(SESSIONS, /endSession/);
  assert.match(SESSIONS, /"settings\.sessions\.end"/, "the End label");
  assert.match(SESSIONS, /"settings\.sessions\.end\.pending"/, "the in-flight label");
  assert.match(SESSIONS, /"settings\.sessions\.end_aria"/, "the row aria-label");
  assert.match(SESSIONS, /"settings\.toast\.session_ended"/, "the success toast");
  assert.ok(!/pg-dialog/.test(SESSIONS), "no confirm dialog (D-23)");
});

test("the sessions card's earlier block shows the range, the reason words and the truncation note", () => {
  for (const key of [
    "settings.sessions.history.heading",
    "settings.sessions.history.empty",
    "settings.sessions.range",
    "settings.sessions.truncated",
  ]) {
    assert.ok(SESSIONS.includes(`"${key}"`), `the card renders ${key}`);
  }
  assert.match(SESSIONS, /endReasonKey/, "the reason words come from settings-view.ts");
  assert.match(SESSIONS, /"common\.na"/, "a null end time prints common.na");
});

test("an End session answered target_gone re-reads and shows settings.sessions.end_gone", () => {
  assert.match(SESSIONS, /"settings\.sessions\.end_gone"/);
  assert.match(
    SESSIONS,
    /refused\.code === "target_gone"[\s\S]{0,220}refresh\(\)/,
    "a target_gone end re-reads both lists",
  );
});

test("not_power_sensor lands on the plug input while Other is shown, else the select", () => {
  assert.match(
    SESSIONS,
    /view\.field === "plug"[\s\S]{0,100}PHASE_OTHER/,
    "the plug refusal on the entity ID input while Other is chosen",
  );
  assert.match(SESSIONS, /PLUG_TEXT_ID/, "the entity ID input id");
});

test("every remaining sessions string ships in en and de", () => {
  const keys = [
    "settings.sessions.end",
    "settings.sessions.end.pending",
    "settings.sessions.end_aria",
    "settings.sessions.history.heading",
    "settings.sessions.history.empty",
    "settings.sessions.range",
    "settings.sessions.truncated",
    "settings.sessions.reason.user",
    "settings.sessions.reason.end_date",
    "settings.sessions.reason.plug_metered",
    "settings.sessions.reason.other",
    "settings.sessions.end_gone",
    "settings.toast.session_ended",
  ];
  for (const key of keys) {
    assert.ok(EN.includes(`"${key}"`), `en carries ${key}`);
    assert.ok(DE.includes(`"${key}"`), `de carries ${key}`);
  }
});

// --- 22-REVIEW-FIX: the effect assertions the earlier suite lacked (A, B, C) ---
//
// Every earlier focus test pinned a focus CALL as a source pattern, which is the
// root cause behind 11df336e and both session-write blockers. The tests below pin
// the RESOLVED target (focusResolved drils into the pg-button host), the computed
// accessible name of the key input, and the Devices-tab re-read fan-out.

test("A: the sessions card resolves the End focus into the next row's inner button", () => {
  assert.match(SESSIONS, /import \{ focusResolved \} from "\.\.\/lib\/focus\.ts"/);
  const focus = block(SESSIONS, "private async _focus(");
  assert.match(focus, /return focusResolved\(this\.renderRoot, selector\)/);
  assert.ok(
    !SESSIONS.includes("renderRoot.querySelector<HTMLElement>(selector)?.focus()"),
    "no bare host focus remains",
  );
  const end = between(SESSIONS, "private _onEnd = async", "private _onReload");
  assert.match(end, /"\.row\[data-session\] pg-button"/, "the next row's button is the target");
  assert.match(end, /`#\$\{PLUG_SELECT_ID\}`/, "the empty-list fallback is the plug select");
});

test("A: a successful Start moves no focus (S78: it stays on the button)", () => {
  const start = between(SESSIONS, "private _onStart = async", "private _onEnd");
  const code = start.replace(/\/\/.*$/gm, "");
  assert.ok(
    !/_focus\(/.test(code),
    "the ok path no longer focuses the plug select inside the disabled fieldset",
  );
  assert.match(start, /this\._draft = \{ \.\.\.EMPTY_DRAFT \}/, "the form still resets");
  assert.match(SESSIONS, /settings\.toast\.session_started/, "the toast still fires");
});

test("A (S3): a focusTarget loading fallback lands on a focusable placeholder", () => {
  for (const [src, name] of [
    [LLM_CARD, "llm"],
    [BUDGET, "budget"],
  ] as const) {
    assert.match(
      src,
      /<div class="skeleton" aria-hidden="true" tabindex="-1"><\/div>/,
      `${name}: the loading placeholder takes focus (tabindex -1), so focusTarget's fallback is not a no-op`,
    );
    assert.match(
      FOCUS_LIB,
      /STATE_BLOCK_SELECTOR = "\.state, \.skeleton"/,
      `${name}: the fallback selector is unchanged (now in lib/focus.ts)`,
    );
  }
});

test("B: the API key input's computed accessible name is its label text", () => {
  const keyRow = between(LLM_CARD, "private _renderKeyField", "private _renderStatus");
  const labelId = LLM_CARD.match(/const KEY_LABEL_ID = "([^"]+)"/)?.[1];
  assert.ok(labelId !== undefined, "KEY_LABEL_ID is a fixed panel constant");
  // The label carries the id and holds exactly the `settings.llm.key` text; the
  // input references it, so the browser computes the name from that label.
  assert.match(
    keyRow,
    /<label class="pg-label" id=\$\{KEY_LABEL_ID\}>\$\{t\(lang, "settings\.llm\.key"\)\}<\/label>/,
    "the label carries the id and the label text",
  );
  assert.match(keyRow, /aria-labelledby=\$\{KEY_LABEL_ID\}/, "the input is named by that label");
  const input = keyRow.slice(keyRow.indexOf("<input"), keyRow.indexOf("/>") + 2);
  assert.ok(!/\bid=/.test(input), "the input has no id of its own (D-09)");
  // The name the browser resolves is the referenced label's text — API key.
  assert.equal(EN_TABLE["settings.llm.key"], "API key", "the resolved accessible name is API key");
  assert.ok(
    !/placeholder=/.test(input),
    "no placeholder echoes anything on the key field",
  );
});

test("C: the Devices tab re-reads both cards on a refresh and on a sibling save", () => {
  assert.match(
    DEVICES,
    /refresh\(\): void \{\s*this\._refreshSettingsCards\(\);/,
    "the Devices tab exposes refresh()",
  );
  const fan = block(DEVICES, "private _refreshSettingsCards");
  assert.match(
    fan,
    /"pg-settings-phases-card, pg-settings-sessions-card"/,
    "the fan-out names BOTH Devices-tab cards",
  );
  assert.match(fan, /card\.refresh\(\)/, "each card is re-read");
  assert.match(
    DEVICES,
    /@pg-settings-saved=\$\{this\._onSettingsSaved\}/,
    "the cards listen for a sibling save",
  );
  assert.match(
    DEVICES,
    /private _onSettingsSaved = \(\): void => \{\s*this\._refreshSettingsCards\(\);/,
    "a sibling save fans the re-read out",
  );
});

test("C: the toolbar Refresh on the Devices tab calls the tab's refresh", () => {
  const refresh = block(ROOT, "private _onRefresh =");
  const devicesBranch = between(refresh, 'this._tab === "devices"', 'this._tab === "capture"');
  assert.match(
    devicesBranch,
    /this\._devicesTabEl\(\)\?\.refresh\(\)/,
    "the devices branch fans a re-read to the settings cards",
  );
  const tabEl = block(ROOT, "private _devicesTabEl()");
  assert.match(tabEl, /refresh\(\): void;/, "the tab element type carries refresh()");
});



