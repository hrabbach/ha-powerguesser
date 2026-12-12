// Measurements of the five Phase 17 UI Considerations backstop statements
// (17-UI-SPEC "UI Considerations": data-use card, withdraw, renewal notice, upload
// now, status dl). The audit asserts the pass conditions; this module reports the
// numbers behind them for the matrix record. Dev-only: `main.ts` calls it when the
// page URL carries `measure` as the tenth `cfg` field and adds the result to the
// report it posts; the audit never sets it. Read-only: nothing here changes the DOM.
import { allElements } from "./audit.ts";
import { t, type Lang } from "../src/lib/i18n.ts";

type Box = { w: number; h: number };

function box(el: Element | null | undefined): Box | null {
  if (!el) {
    return null;
  }
  const rect = el.getBoundingClientRect();
  return { w: Math.round(rect.width * 10) / 10, h: Math.round(rect.height * 10) / 10 };
}

function host(tag: string): HTMLElement | undefined {
  return allElements().find((el) => el.tagName === tag) as HTMLElement | undefined;
}

/** Whole lines of text in `el`: its height over its computed line height. */
function lines(el: Element | null | undefined): number | null {
  if (!el) {
    return null;
  }
  const style = getComputedStyle(el);
  const lineHeight = Number.parseFloat(style.lineHeight) || Number.parseFloat(style.fontSize) * 1.5;
  return Math.round(el.getBoundingClientRect().height / lineHeight);
}

/** Every `dl` entry of `root` stacks (the value under its term, same start edge)
 *  and nothing in it is clipped; returns the counts and the widest value box. */
function listFacts(root: ParentNode | null | undefined, selector: string) {
  const entries = Array.from(root?.querySelectorAll(selector) ?? []);
  let stacked = 0;
  let clipped = 0;
  let widest = 0;
  let tallest = 0;
  for (const entry of entries) {
    const dt = entry.querySelector("dt");
    const dd = entry.querySelector("dd");
    if (!dt || !dd) {
      continue;
    }
    const a = dt.getBoundingClientRect();
    const b = dd.getBoundingClientRect();
    if (b.top >= a.bottom - 1 && Math.abs(b.left - a.left) <= 1.5) {
      stacked += 1;
    }
    if (dd.scrollWidth > dd.clientWidth + 1 || dt.scrollWidth > dt.clientWidth + 1) {
      clipped += 1;
    }
    widest = Math.max(widest, b.width);
    tallest = Math.max(tallest, b.height);
  }
  return {
    rows: entries.length,
    stacked,
    clipped,
    widestValuePx: Math.round(widest * 10) / 10,
    tallestValuePx: Math.round(tallest * 10) / 10,
  };
}

/** What the five backstop statements measure on the current page. A statement
 *  whose element is not on the page reports null. */
export function measureBackstops(): Record<string, unknown> {
  const privacy = host("PG-SHARE-PRIVACY-CARD");
  const upload = host("PG-SHARE-UPLOAD-CARD");
  const uploadRoot = upload?.shadowRoot ?? null;
  const lang: Lang = document.documentElement.lang === "de" ? "de" : "en";
  const buttonOf = (label: string) =>
    Array.from(uploadRoot?.querySelectorAll("pg-button") ?? []).find(
      (el) => (el as HTMLElement & { label?: string }).label === label,
    ) as HTMLElement | undefined;
  const describe = (el: HTMLElement | undefined) => {
    const inner = el?.shadowRoot?.querySelector("button") ?? null;
    const note = el?.shadowRoot?.querySelector(".description") ?? null;
    return el
      ? {
          button: box(inner),
          noteLines: lines(note),
          noteClipped: note ? note.scrollWidth > note.clientWidth + 1 : null,
          labelLines: lines(inner?.querySelector(".text")),
        }
      : null;
  };
  const notice = uploadRoot?.querySelector("pg-notice") ?? null;
  const noticeInner = notice?.shadowRoot?.querySelector(".notice") ?? null;
  return {
    viewport: { w: window.innerWidth, h: window.innerHeight, dpr: window.devicePixelRatio },
    horizontalScroll: document.documentElement.scrollWidth - window.innerWidth,
    dataUse: privacy
      ? {
          card: box(privacy),
          ...listFacts(privacy.shadowRoot, "dl.facts .entry"),
          link: box(privacy.shadowRoot?.querySelector("a.link")),
        }
      : null,
    statusList: uploadRoot?.querySelector("dl.status")
      ? {
          card: box(upload),
          ...listFacts(uploadRoot, "dl.status .entry"),
          idHintLines: lines(uploadRoot.querySelector(".hint")),
        }
      : null,
    renewal: notice
      ? {
          box: box(notice),
          items: notice.querySelectorAll("li").length,
          icon: noticeInner?.querySelector("pg-icon") ? box(noticeInner.querySelector("pg-icon")) : null,
          barPx: noticeInner ? getComputedStyle(noticeInner).borderInlineStartWidth : null,
          clipped: noticeInner ? noticeInner.scrollWidth > noticeInner.clientWidth + 1 : null,
        }
      : null,
    withdraw: uploadRoot ? describe(buttonOf(t(lang, "share.upload.withdraw.cta"))) : null,
    uploadNow: uploadRoot
      ? describe(buttonOf(t(lang, "share.upload.now.cta")) ?? buttonOf(t(lang, "share.upload.now.pending")))
      : null,
  };
}
