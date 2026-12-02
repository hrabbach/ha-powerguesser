// The PowerGuesser panel token block (UI-SPEC Color, Typography, Layout).
//
// This is the shared themed foundation Phase 11 reuses: it declares the panel
// `--pg-*` colours derived from Home Assistant theme variables with light/dark
// fallbacks, the four typography roles, the 2 px accent focus ring and the
// motion policy. No colour literal appears outside this `:host` token block.
import { css } from "lit";

export const tokens = css`
  /* Custom properties and inherited text/focus/motion rules only: the shared
     block is adopted by every component's shadow root, so it must not lay out
     or paint the host (a --pg-bg rectangle and height: 100% behind every
     component). The panel root owns those (review !24). */
  :host {
    color: var(--pg-text);
    font-family: var(
      --ha-font-family-body,
      Roboto,
      "Noto Sans",
      system-ui,
      sans-serif
    );

    /* fallbacks (light); the dark media query below swaps in the dark set */
    --pg-fb-bg: #fafafa;
    --pg-fb-surface: #ffffff;
    --pg-fb-text: #212121;
    --pg-fb-text-2: #727272;
    --pg-fb-divider: rgba(0, 0, 0, 0.12);
    --pg-fb-primary: #03a9f4;
    --pg-fb-error: #db4437;
    --pg-fb-shadow: rgba(0, 0, 0, 0.24);
    --pg-fb-scrim: rgba(0, 0, 0, 0.5);

    --pg-bg: var(--primary-background-color, var(--pg-fb-bg));
    --pg-surface: var(--card-background-color, var(--pg-fb-surface));
    --pg-text: var(--primary-text-color, var(--pg-fb-text));
    --pg-text-2: color-mix(
      in srgb,
      var(--secondary-text-color, var(--pg-fb-text-2)) 75%,
      var(--pg-text)
    );
    --pg-divider: var(--divider-color, var(--pg-fb-divider));
    --pg-accent: color-mix(
      in srgb,
      var(--primary-color, var(--pg-fb-primary)) 55%,
      var(--pg-text)
    );
    --pg-on-accent: var(--pg-surface);
    --pg-danger: color-mix(
      in srgb,
      var(--error-color, var(--pg-fb-error)) 65%,
      var(--pg-text)
    );
    --pg-on-danger: var(--pg-surface);
    --pg-control-border: color-mix(
      in srgb,
      var(--pg-text) 50%,
      var(--pg-surface)
    );
    --pg-chip: color-mix(in srgb, var(--pg-text) 8%, var(--pg-surface));
    --pg-hover: color-mix(in srgb, var(--pg-text) 4%, var(--pg-surface));
    --pg-selected: color-mix(
      in srgb,
      var(--primary-color, var(--pg-fb-primary)) 12%,
      var(--pg-surface)
    );
    --pg-info-bg: color-mix(
      in srgb,
      var(--primary-color, var(--pg-fb-primary)) 16%,
      var(--pg-surface)
    );
    --pg-danger-bg: color-mix(
      in srgb,
      var(--error-color, var(--pg-fb-error)) 12%,
      var(--pg-surface)
    );
    --pg-radius: var(--ha-card-border-radius, 12px);
    --pg-shadow: 0 4px 8px var(--pg-fb-shadow); /* toast only */
    --pg-scrim: var(--pg-fb-scrim); /* dialog backdrop */

    /* Chart and heatmap roles (UI-SPEC Color). Every one is a mix of existing
       tokens, so no new fallback literal is needed. */
    --pg-chart-axis: var(--pg-control-border);
    --pg-chart-label: var(--pg-text-2);
    --pg-chart-grid: color-mix(in srgb, var(--pg-text) 20%, var(--pg-surface));
    --pg-chart-hatch: color-mix(in srgb, var(--pg-text) 55%, var(--pg-surface));
    --pg-chart-a: var(--pg-accent);
    --pg-chart-b: var(--pg-text);
    --pg-chart-band-opacity: 0.16;
    --pg-heat-1: color-mix(in srgb, var(--pg-accent) 14%, var(--pg-surface));
    --pg-heat-2: color-mix(in srgb, var(--pg-accent) 32%, var(--pg-surface));
    --pg-heat-3: var(--pg-accent);
  }

  /* dark fallbacks: primary and error unchanged */
  @media (prefers-color-scheme: dark) {
    :host {
      --pg-fb-bg: #111111;
      --pg-fb-surface: #1c1c1c;
      --pg-fb-text: #e1e1e1;
      --pg-fb-text-2: #9b9b9b;
      --pg-fb-divider: rgba(225, 225, 225, 0.12);
      --pg-fb-shadow: rgba(0, 0, 0, 0.48);
      --pg-fb-scrim: rgba(0, 0, 0, 0.5);
    }
  }

  @media (forced-colors: active) {
    button,
    .chip {
      border: 1px solid CanvasText;
    }
  }

  /* The four typography roles (UI-SPEC Typography). */
  .pg-display {
    font-size: 20px;
    font-weight: 500;
    line-height: 1.2;
  }

  .pg-heading {
    font-size: 16px;
    font-weight: 500;
    line-height: 1.2;
  }

  .pg-body {
    font-size: 14px;
    font-weight: 400;
    line-height: 1.5;
  }

  .pg-label {
    font-size: 12px;
    font-weight: 400;
    line-height: 1.5;
  }

  /* Label at weight 500 (UI-SPEC Typography carry-in): chips, every table
     column header, dl terms and the heatmap row/column headers. */
  .pg-term {
    font-size: 12px;
    font-weight: 500;
    line-height: 1.5;
  }

  :focus-visible {
    outline: 2px solid var(--pg-accent);
    outline-offset: 4px;
  }

  @media (prefers-reduced-motion: reduce) {
    :host,
    :host * {
      transition: none !important;
      animation: none !important;
    }
  }
`;
