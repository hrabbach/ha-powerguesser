// The shared form-field block (UI-SPEC Dialogs / Spacing, S6).
//
// One place owns the label/input/hint/error shape so the action dialogs
// (pg-dialog and its subclasses) and the Capture tab's target select cannot
// drift apart. It was moved here unchanged from pg-dialog (plan 11-05 T1) and
// gains `select`, `input[type="datetime-local"]`, `input[type="time"]` and (plan
// 22-06) `input[type="password"]` in the same shape. Colours come only from the
// shared `--pg-*` tokens.
import { css } from "lit";

export const fieldStyles = css`
  .field-row {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  input[type="text"],
  input[type="password"],
  select,
  input[type="time"],
  input[type="datetime-local"] {
    min-height: 44px;
    padding: 8px 12px;
    border: 1px solid var(--pg-control-border);
    border-radius: 8px;
    background: var(--pg-surface);
    color: var(--pg-text);
    font: inherit;
  }

  select {
    accent-color: var(--pg-accent);
    /* S71 "Selects": a long label clips inside the closed control by the user
       agent's own behaviour and is whole in the opened list, and the control
       NEVER widens the card. Without this cap a 60-character option (the phases
       and sessions lists) sizes the select to its longest option and pushes the
       card into a horizontal scroll at 320 px. */
    max-inline-size: 100%;
    min-inline-size: 0;
  }

  /* After the base rule: equal specificity, so source order makes the danger
     border win on the server's name_invalid. */
  input[aria-invalid="true"],
  select[aria-invalid="true"] {
    border-color: var(--pg-danger);
  }

  .field-hint {
    color: var(--pg-text-2);
  }

  .field-error {
    color: var(--pg-danger);
  }
`;

// The checkbox row (Phase 22; UI-SPEC S71 "Checkbox rows", Color).
//
// Copied byte for byte from `pg-share-consent-card`'s `.row` / `.mark` geometry
// (the Phase 16 row: a 44 px hit area, an 18 px drawn mark, an 8 px gap, a 12 px
// inline padding and the 3 px non-forced check inset), so the settings check
// rows match the shipped ones exactly, plus the forced-colors rule of UI-SPEC
// Color: the mark must stay visible when shadows are dropped — a 4 px `Canvas`
// ring around an 8 px `Highlight` square. The three inherited non-multiples of 4
// (18 px mark, 3 px inset, 12 px row padding) are the shipped exceptions this
// phase copies and declares; the 4 px forced-colors ring is a member of the
// declared stroke set (1, 2, 4 px).
export const checkRowStyles = css`
  .check-row {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 8px 12px;
    cursor: pointer;
  }

  .check-row input {
    position: absolute;
    inset-block-start: 0;
    inset-inline-start: 0;
    inline-size: 44px;
    block-size: 44px;
    margin: 0;
    opacity: 0;
    cursor: pointer;
  }

  .check-row input[aria-disabled="true"],
  .check-row input[aria-disabled="true"] ~ * {
    cursor: not-allowed;
  }

  .mark {
    flex: 0 0 auto;
    box-sizing: border-box;
    inline-size: 18px;
    block-size: 18px;
    border: 1px solid var(--pg-control-border);
    border-radius: 4px;
    background: var(--pg-surface);
  }

  .check-row input:checked ~ .mark {
    border-color: var(--pg-accent);
    background: var(--pg-accent);
    box-shadow: inset 0 0 0 3px var(--pg-surface);
  }

  .check-row input:focus-visible ~ .mark {
    outline: 2px solid var(--pg-accent);
    outline-offset: 2px;
  }

  .check-label {
    min-width: 0;
    overflow-wrap: anywhere;
    color: var(--pg-text);
  }

  /* One check group: the row, then its description 8 px below (S76). */
  .check-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  /* The description wraps under its row, aligned with the label's row start. */
  .check-desc {
    margin: 0;
    padding-inline: 12px;
    color: var(--pg-text-2);
  }

  .check-desc.body-text {
    color: var(--pg-text);
  }

  @media (forced-colors: active) {
    .mark {
      forced-color-adjust: none;
      border-color: CanvasText;
      background: Canvas;
    }

    .check-row input:checked ~ .mark {
      background: Highlight;
      box-shadow: inset 0 0 0 4px Canvas;
    }
  }
`;
