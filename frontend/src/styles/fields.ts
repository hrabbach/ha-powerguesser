// The shared form-field block (UI-SPEC Dialogs / Spacing, S6).
//
// One place owns the label/input/hint/error shape so the action dialogs
// (pg-dialog and its subclasses) and the Capture tab's target select cannot
// drift apart. It was moved here unchanged from pg-dialog (plan 11-05 T1) and
// gains `select` and `input[type="datetime-local"]` in the same shape. Colours
// come only from the shared `--pg-*` tokens.
import { css } from "lit";

export const fieldStyles = css`
  .field-row {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  input[type="text"],
  select,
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
