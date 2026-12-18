// The shared settings form kit's card shell and action row (Phase 22; UI-SPEC
// S71, S70).
//
// One place owns the settings card's geometry so the six cards of this phase
// cannot drift apart: the `section.card` shell, the field stack, the action row,
// the trailing slot, the skeleton placeholder and the locked-fieldset look. The
// field row itself lives in `fieldStyles` and the checkbox row in
// `checkRowStyles` (`styles/fields.ts`); the two dialogs of this phase keep using
// `fieldStyles`.
//
// Every spacing value is a multiple of 4 (the Phase 10 scale) apart from the
// three inherited checkbox exceptions, which live in `checkRowStyles`. Colours
// come only from the shared `--pg-*` tokens; no new token and no fallback
// literal is introduced.
import { css } from "lit";

export const settingsCardStyles = css`
  :host {
    display: block;
    container-type: inline-size;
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
  .lead,
  .body,
  .note {
    margin: 0;
  }

  .lead,
  .body {
    margin-top: 8px;
  }

  .body,
  .lead {
    overflow-wrap: anywhere;
  }

  .note {
    margin-top: 4px;
    color: var(--pg-text-2);
  }

  /* The field groups: 24 px between groups, the legend 16 px above its first
     field row (S71). */
  .groups {
    display: flex;
    flex-direction: column;
    gap: 24px;
    margin-top: 16px;
  }

  fieldset {
    border: 0;
    margin: 0;
    padding: 0;
    /* A fieldset defaults to min-width: min-content, which makes it refuse to
       shrink below its widest child: with a 60-character option label the phases
       card's fieldset stayed 617 px wide inside a 256 px card and pushed the page
       into a horizontal scroll at 320 px (S71 "Selects": the control never widens
       the card; matrix 128/146). The explicit 0 lets the fieldset, and with it the
       selects, follow the card. */
    min-inline-size: 0;
  }

  legend {
    padding: 0;
    margin-bottom: 16px;
  }

  .fields {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* Locked fields during a write (S71): the fieldset is disabled, and these
     rules restore the idle look, so a fast save never flashes a greyed form. The
     action buttons stay aria-disabled and focusable, never disabled. */
  fieldset[disabled] input,
  fieldset[disabled] select,
  fieldset[disabled] textarea,
  fieldset[disabled] label {
    color: var(--pg-text);
    background: var(--pg-surface);
    border-color: var(--pg-control-border);
    opacity: 1;
    cursor: not-allowed;
  }

  /* The action row: 24 px below the last field, buttons 8 px apart and wrapping;
     below 600 each is full width and stacked, Save first. */
  .action {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-top: 24px;
  }

  @container (max-width: 599px) {
    .action {
      flex-direction: column;
      align-items: stretch;
    }
  }

  /* The trailing slot: 16 px below the action row, at most one block. */
  .trailing {
    margin-top: 16px;
  }

  .trailing:empty {
    display: none;
  }

  /* A refusal without a field sits in a focusable alert wrapper (S71). */
  .refusal {
    outline: none;
  }

  /* The first-read placeholder: one static 160 px block under aria-busy. */
  .skeleton {
    height: 160px;
    border-radius: 4px;
    background: var(--pg-chip);
  }

  /* The card-level error / not loaded block (S70). */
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
`;
