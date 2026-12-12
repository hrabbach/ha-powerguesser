// `lib/privacy-facts.ts`: the release-time facts the data-use text prints and the
// consent-text version the panel echoes (Phase 17; D-03, D-06; UI-SPEC "Data the
// panel needs" and S42). Pure constants and one helper: no DOM, no I/O.
//
// `CONSENT_TEXT_VERSION` is the panel half of D-06: it travels with every
// `powerguesser/share/upload_consent` write, and the server refuses a mismatch
// with its own `CONSENT_TEXT_VERSION` (`consent_mismatch`), so a panel served
// from a stale cache can never record a consent against text the user did not
// see. It equals the Python constant in `const.py`; a test (17-07) pins the
// equality, and it is bumped in both places (and in both languages' texts)
// whenever the consent text changes in substance.
//
// The controller facts are the owner's to supply before the 0.6.0 tag (D-03). The
// mailbox is decided (17-CONTEXT OQ-7 amendment); name, postal address and
// hosting country stay `UNSET_FACT` until then, and the tag-only release gate
// (17-07) fails a release while any value is still the placeholder. The two
// privacy-document URLs are deliberately NOT constants here: they are literal
// anchors in the privacy card, so the source scanners can allow-list them exactly.

/** The consent-text version this panel shows. Equal to the Python constant. */
export const CONSENT_TEXT_VERSION = 1;

/** The placeholder an owner-supplied fact carries until the owner fills it in. */
export const UNSET_FACT = "UNSET-OWNER-VALUE";

/** The controller facts the data-use card prints (D-03). */
export const PRIVACY_FACTS = {
  controllerName: "rabbIT systems UG (haftungsbeschränkt)",
  controllerAddress: "Untere Benrather Straße 25, 42697 Solingen, Deutschland",
  mailbox: "info@rabbit-systems.com",
  country: "Germany (OVH)",
} as const;

/** A fact as a printable value, or null for an empty or unset one so the card
 *  prints `common.na` instead of a placeholder or nothing. */
export function privacyFact(value: string): string | null {
  return value === "" || value === UNSET_FACT ? null : value;
}
