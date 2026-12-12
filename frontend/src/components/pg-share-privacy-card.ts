// `pg-share-privacy-card`: the Share tab's data-use card, "How your data is used"
// (Phase 17; SHARE-05; D-01, D-02, D-03, D-12, D-24; UI-SPEC S42).
//
// A static card: the heading, one lead sentence, a `dl` of the ten Art. 13 facts
// in the contract order (controller, purpose, what is sent, recipient, hosting
// country, connection data, retention, rights, removal on request, legal basis)
// and the link to the full privacy document. It is never collapsed, never
// closable and never a disclosure: the time sentences and the removal
// instructions must be read, so every value is in the flow, Body in `--pg-text`
// (never muted, they are consent-relevant). It has no control but the link.
//
// Every sentence is a string-table value (D-07). The four release-time facts
// (controller name, postal address, mailbox, hosting country) come from
// `lib/privacy-facts.ts`, the host from the server's read model; each is a text
// binding, and a fact that is empty or still the owner placeholder prints
// `common.na` instead (never an empty value, never the placeholder). The mailbox
// is text, not a link. The link is two literal static anchors chosen by the page
// language, never a bound `href` (the source scanners allow exactly these two
// URLs, matched whole): `docs/PRIVACY.de.md` for German, `docs/PRIVACY.md`
// otherwise. It opens in a new tab with `noopener noreferrer`.
import { LitElement, css, html } from "lit";

import { tokens } from "../styles/tokens.ts";
import { t, type Lang } from "../lib/i18n.ts";
import type { ShareState } from "../lib/api.ts";
import type { StringKey } from "../i18n/en.ts";
import { PRIVACY_FACTS, privacyFact } from "../lib/privacy-facts.ts";

/** The ten rows of the data-use `dl`, in the S42 order: each the term key and the
 *  value key of one Art. 13 fact. */
const PRIVACY_ROWS: readonly { term: StringKey; value: StringKey }[] = [
  { term: "share.priv.controller.term", value: "share.priv.controller" },
  { term: "share.priv.purpose.term", value: "share.priv.purpose" },
  { term: "share.priv.data.term", value: "share.priv.data" },
  { term: "share.priv.recipient.term", value: "share.priv.recipient" },
  { term: "share.priv.country.term", value: "share.priv.country" },
  { term: "share.priv.conn.term", value: "share.priv.conn" },
  { term: "share.priv.retention.term", value: "share.priv.retention" },
  { term: "share.priv.rights.term", value: "share.priv.rights" },
  { term: "share.priv.deletion.term", value: "share.priv.deletion" },
  { term: "share.priv.basis.term", value: "share.priv.basis" },
];

export class PgSharePrivacyCard extends LitElement {
  static properties = {
    lang: { type: String },
    // The share read model: only the collection server's host is read from it.
    state: { attribute: false },
  };

  declare lang: Lang;
  declare state: ShareState | null;

  static styles = [
    tokens,
    css`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The card's own content box is the second container, so the CW >= 540
         rule below measures the width the content really has. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .heading,
      .lead {
        margin: 0;
      }

      .lead {
        color: var(--pg-text);
        overflow-wrap: anywhere;
      }

      /* Term above value (4 px) with 16 px between entries (the values are
         multi-sentence); two columns from CW 540. Nothing has a fixed height and
         nothing is cut: German values wrap. */
      .facts {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 16px;
        margin: 0;
      }

      .entry {
        min-width: 0;
      }

      .facts dt {
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      .value {
        margin: 4px 0 0;
        min-width: 0;
        color: var(--pg-text);
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      @container content (min-width: 540px) {
        .facts {
          grid-template-columns: minmax(120px, 200px) minmax(0, 1fr);
          column-gap: 16px;
        }

        .entry {
          display: grid;
          grid-template-columns: subgrid;
          grid-column: 1 / -1;
        }

        .value {
          margin: 0;
        }
      }

      /* The privacy link: a standalone block-level line under the list, text
         button geometry (16 px inline padding), 44 px at least, the label wraps
         and the block grows. Never a link inside running text. The words "opens in
         a new tab" in the label are the non-colour cue. */
      .link {
        box-sizing: border-box;
        align-self: flex-start;
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        max-width: 100%;
        padding-inline: 16px;
        border-radius: 8px;
        color: var(--pg-accent);
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        text-decoration: none;
        overflow-wrap: anywhere;
      }

      .link:hover,
      .link:focus-visible {
        text-decoration: underline;
      }

      .link:focus-visible {
        outline: 2px solid var(--pg-accent);
        outline-offset: 4px;
      }

      @media (forced-colors: active) {
        .link {
          text-decoration: underline;
        }
      }
    `,
  ];

  protected render() {
    const lang = this.lang ?? "en";
    const na = t(lang, "common.na");
    const name = privacyFact(PRIVACY_FACTS.controllerName) ?? na;
    const address = privacyFact(PRIVACY_FACTS.controllerAddress) ?? na;
    const mailbox = privacyFact(PRIVACY_FACTS.mailbox) ?? na;
    const country = privacyFact(PRIVACY_FACTS.country) ?? na;
    const host = privacyFact(this.state?.upload.endpoint_host ?? "") ?? na;
    const label = t(lang, "share.priv.link");
    return html`<section class="card"><div class="content">
      <h3 class="heading pg-heading">${t(lang, "share.priv.heading")}</h3>
      <p class="lead pg-body">${t(lang, "share.priv.lead")}</p>
      <dl class="facts">
        ${PRIVACY_ROWS.map(
          (row) => html`<div class="entry">
            <dt class="pg-term">${t(lang, row.term)}</dt>
            <dd class="value pg-body">
              ${t(lang, row.value, {
                name,
                address,
                mailbox,
                country,
                host,
              })}
            </dd>
          </div>`,
        )}
      </dl>
      ${lang.startsWith("de")
        ? html`<a
            class="link"
            href="https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.de.md"
            target="_blank"
            rel="noopener noreferrer"
            >${label}</a
          >`
        : html`<a
            class="link"
            href="https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md"
            target="_blank"
            rel="noopener noreferrer"
            >${label}</a
          >`}
    </div></section>`;
  }
}

if (!customElements.get("pg-share-privacy-card")) {
  customElements.define("pg-share-privacy-card", PgSharePrivacyCard);
}
