// `pg-icon`: a single 24-viewBox inline SVG path (UI-SPEC Icon library).
//
// Paths are the Pictogrammers MDI source values, rendered with `fill:
// currentColor` so they follow the panel tokens. The element defines itself
// only once (`customElements.get` guard, D-09).
import { LitElement, css, html, nothing } from "lit";

/** MDI path data this phase needs, copied from the MDI source (24 viewBox). */
export const ICONS = {
  "information-outline":
    "M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z",
  "alert-circle-outline":
    "M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  "arrow-left":
    "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  refresh:
    "M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z",
  "chevron-left":
    "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z",
  "chevron-right":
    "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  "chevron-down": "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  "chevron-up": "M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z",
} as const;

export type IconName = keyof typeof ICONS;

export class PgIcon extends LitElement {
  static properties = {
    icon: { type: String },
  };

  declare icon: IconName;

  static styles = css`
    :host {
      display: inline-flex;
      width: 24px;
      height: 24px;
      color: currentColor;
    }

    svg {
      width: 100%;
      height: 100%;
      fill: currentColor;
    }
  `;

  protected render() {
    const path = this.icon ? ICONS[this.icon] : undefined;
    if (!path) {
      return nothing;
    }
    return html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d=${path}></path></svg>`;
  }
}

if (!customElements.get("pg-icon")) {
  customElements.define("pg-icon", PgIcon);
}
