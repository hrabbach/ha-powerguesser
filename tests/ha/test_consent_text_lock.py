"""The consent-text lock (Phase 17-07, D-06): a tripwire, not a feature test.

Every stored upload consent carries ``CONSENT_TEXT_VERSION`` and a bump forces
re-consent from every donor. D-06 therefore wants the bump to be a visible decision:
it is required on any change to purpose, recipient, retention, hosting, controller,
field classes (the bundle schema key set) or the removal statement, and a typo fix
keeps the version. This file turns that into a failing test:

* ``tests/fixtures/consent_text_lock.json`` records, per consent-text version, a hash of
  the bundle schema key set (``schema_keys_sha256``), a hash of the consent strings
  (``text_sha256``) and the hashes of reasoned typo fixes (``typo_fixes``);
* the schema hash must equal the current version's recorded one, so a key-set change
  passes only by adding version N+1 and raising ``CONSENT_TEXT_VERSION`` in ``const.py``
  and ``privacy-facts.ts`` together;
* the text hash must equal the recorded one or one recorded typo fix (the owner's
  answer Q6 = A: a typo fix keeps the version only through a logged entry with a reason);
* a recorded hash can never be edited: every committed revision of the lock file, and
  the working copy, must agree with the current file on every version it ever held and
  may only have gained typo fixes and new versions (``check_lock_history``);
* the lock's highest version, the Python constant and the TypeScript constant are equal.

The hashed text is the ten ``share.priv.*`` values plus ``share.upload.tick`` and the two
other strings that carry the D-24 removal statement (``share.upload.withdraw.note`` and
``share.upload.status.id.hint``), in both languages, read with ``ts_string_table`` (the
double-quoted TS literal after the key, ``json.loads``-decoded, then NFC-normalised).
``share.upload.off.body`` is not hashed: it describes the off state and states none of the
D-06 fact classes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

import pytest

from custom_components.powerguesser.const import CONSENT_TEXT_VERSION
from tests.scripts.test_privacy_docs import PRIV_KEYS, ts_string_table

_ROOT = Path(__file__).resolve().parents[2]
_LOCK_PATH = _ROOT / "tests" / "fixtures" / "consent_text_lock.json"
_LOCK_REL = "tests/fixtures/consent_text_lock.json"
_SCHEMA_PATH = _ROOT / "docs" / "bundle-schema-v1.json"
_EN_TS = _ROOT / "frontend" / "src" / "i18n" / "en.ts"
_DE_TS = _ROOT / "frontend" / "src" / "i18n" / "de.ts"
_FACTS_TS = _ROOT / "frontend" / "src" / "lib" / "privacy-facts.ts"

LANGS = ("en", "de")
HASHED_KEYS = (
    "share.priv.controller",
    "share.priv.purpose",
    "share.priv.data",
    "share.priv.recipient",
    "share.priv.country",
    "share.priv.conn",
    "share.priv.retention",
    "share.priv.rights",
    "share.priv.deletion",
    "share.priv.basis",
    "share.upload.tick",
    "share.upload.withdraw.note",
    "share.upload.status.id.hint",
)

_HEX64 = re.compile(r"^[0-9a-f]{64}$")

WHAT_TO_DO = (
    "What to do: for a change to purpose, recipient, retention, hosting, controller, field "
    "classes, the removal statement or the bundle schema key set, add version N+1 to "
    "tests/fixtures/consent_text_lock.json with the new hashes and bump CONSENT_TEXT_VERSION "
    "in custom_components/powerguesser/const.py and frontend/src/lib/privacy-facts.ts "
    "together (every donor is asked for consent again). For a pure typo fix that keeps the "
    "version, append an entry to that version's typo_fixes with the new text_sha256 and a "
    "non-empty reason. Never edit a recorded hash."
)


# --- hashing -------------------------------------------------------------------


def _escape(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def schema_keys(schema: Mapping[str, Any]) -> list[str]:
    """The sorted JSON-pointer paths of every member of every ``properties`` object.

    ``$defs`` is walked like any other key, so a definition's members are
    ``/$defs/<Name>/properties/<member>``. A member that is itself called ``properties``
    is a member, not a nested object. Descriptions, types and ``required`` do not matter.
    """
    found: list[str] = []

    def walk(node: Any, pointer: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                child = f"{pointer}/{_escape(key)}"
                if key == "properties" and isinstance(value, dict):
                    for name, sub in value.items():
                        found.append(f"{child}/{_escape(name)}")
                        walk(sub, f"{child}/{_escape(name)}")
                else:
                    walk(value, child)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{pointer}/{index}")

    walk(schema, "")
    return sorted(found)


def schema_keys_hash(schema: Mapping[str, Any]) -> str:
    return hashlib.sha256("\n".join(schema_keys(schema)).encode("utf-8")).hexdigest()


def text_hash(tables: Mapping[str, Mapping[str, str]]) -> str:
    """SHA-256 of the sorted ``<lang>\\t<key>\\t<value>`` lines over the 13 hashed keys."""
    lines = []
    for lang in LANGS:
        for key in HASHED_KEYS:
            lines.append(f"{lang}\t{key}\t{tables[lang][key]}")
    return hashlib.sha256("\n".join(sorted(lines)).encode("utf-8")).hexdigest()


def current_tables() -> dict[str, dict[str, str]]:
    return {
        "en": ts_string_table(_EN_TS, HASHED_KEYS),
        "de": ts_string_table(_DE_TS, HASHED_KEYS),
    }


def current_schema_hash() -> str:
    return schema_keys_hash(json.loads(_SCHEMA_PATH.read_text(encoding="utf-8")))


def current_text_hash() -> str:
    return text_hash(current_tables())


def ts_consent_text_version() -> int:
    text = _FACTS_TS.read_text(encoding="utf-8")
    match = re.search(r"export\s+const\s+CONSENT_TEXT_VERSION\s*=\s*(\d+)\s*;", text)
    assert match is not None, "privacy-facts.ts has no CONSENT_TEXT_VERSION constant"
    return int(match.group(1))


# --- the lock file ---------------------------------------------------------------


def load_lock() -> dict[str, Any]:
    assert _LOCK_PATH.is_file(), f"{_LOCK_REL} is missing. {WHAT_TO_DO}"
    return json.loads(_LOCK_PATH.read_text(encoding="utf-8"))


def lock_versions(lock: Mapping[str, Any]) -> dict[int, Mapping[str, Any]]:
    versions = lock.get("versions")
    assert isinstance(versions, dict) and versions, f"{_LOCK_REL} has no versions"
    return {int(key): value for key, value in versions.items()}


def check_lock_history(
    revisions: Sequence[Mapping[str, Any]], current: Mapping[str, Any]
) -> list[str]:
    """Errors for every way ``current`` rewrites what an earlier revision recorded.

    Every version a revision held must still be present with the same
    ``schema_keys_sha256`` and ``text_sha256``, and its ``typo_fixes`` must be a prefix of
    the current list (entries compared whole, so a fix can be neither removed nor edited).
    New versions and appended typo fixes are fine. Pure: no git, no files.
    """
    errors: list[str] = []
    now = current.get("versions", {})
    for index, revision in enumerate(revisions):
        for version, recorded in revision.get("versions", {}).items():
            where = f"revision {index} version {version}"
            if version not in now:
                errors.append(f"{where}: the version was removed")
                continue
            kept = now[version]
            for field in ("schema_keys_sha256", "text_sha256"):
                if kept.get(field) != recorded.get(field):
                    errors.append(f"{where}: recorded {field} was edited")
            old_fixes = list(recorded.get("typo_fixes", []))
            new_fixes = list(kept.get("typo_fixes", []))
            if new_fixes[: len(old_fixes)] != old_fixes:
                errors.append(f"{where}: a recorded typo_fixes entry was removed or edited")
    return errors


def committed_lock_revisions() -> tuple[list[dict[str, Any]], str | None]:
    """Every committed revision of the lock file, or ([], reason) when git cannot say."""
    git = shutil.which("git")
    if git is None:
        return [], "git is not installed"
    probe = subprocess.run(
        [git, "rev-parse", "--git-dir"], cwd=_ROOT, capture_output=True, text=True, check=False
    )
    if probe.returncode != 0:
        return [], "not a git checkout (an exported tree has no history)"
    listing = subprocess.run(
        [git, "log", "--format=%H", "--", _LOCK_REL],
        cwd=_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if listing.returncode != 0:
        return [], f"git log failed: {listing.stderr.strip()}"
    revisions: list[dict[str, Any]] = []
    for sha in listing.stdout.split():
        shown = subprocess.run(
            [git, "show", f"{sha}:{_LOCK_REL}"],
            cwd=_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if shown.returncode != 0:
            continue  # the file did not exist in that commit (a deletion)
        revisions.append(json.loads(shown.stdout))
    return revisions, None


# --- the tripwire ----------------------------------------------------------------


def test_versions_agree() -> None:
    """The lock, const.py and privacy-facts.ts name the same version, with none missing."""
    versions = lock_versions(load_lock())
    highest = max(versions)
    assert sorted(versions) == list(range(1, highest + 1)), (
        f"the lock's versions must be contiguous from 1, got {sorted(versions)}"
    )
    assert highest == CONSENT_TEXT_VERSION, (
        f"the lock's highest version is {highest} but const.CONSENT_TEXT_VERSION is "
        f"{CONSENT_TEXT_VERSION}. {WHAT_TO_DO}"
    )
    assert ts_consent_text_version() == CONSENT_TEXT_VERSION, (
        "const.CONSENT_TEXT_VERSION and privacy-facts.ts CONSENT_TEXT_VERSION differ: "
        "they are bumped together or the panel and the server refuse each other"
    )


def test_lock_structure() -> None:
    """Every version carries both hashes as 64 hex digits and a well-formed typo_fixes list."""
    for version, entry in lock_versions(load_lock()).items():
        assert set(entry) == {"schema_keys_sha256", "text_sha256", "typo_fixes"}, version
        assert _HEX64.match(entry["schema_keys_sha256"]), f"version {version}: schema hash"
        assert _HEX64.match(entry["text_sha256"]), f"version {version}: text hash"
        for fix in entry["typo_fixes"]:
            assert set(fix) == {"text_sha256", "reason"}, f"version {version}: typo fix keys"
            assert _HEX64.match(fix["text_sha256"]), f"version {version}: typo fix hash"
            assert isinstance(fix["reason"], str) and fix["reason"].strip(), (
                f"version {version}: every typo fix needs a non-empty reason"
            )


def test_schema_keys_hash_matches_current_version() -> None:
    entry = lock_versions(load_lock())[CONSENT_TEXT_VERSION]
    assert current_schema_hash() == entry["schema_keys_sha256"], (
        "the bundle schema key set (the members of every properties object in "
        f"docs/bundle-schema-v1.json) changed without a consent-text version decision. {WHAT_TO_DO}"
    )


def test_schema_hash_follows_keys_not_descriptions() -> None:
    """Adding a property changes the hash; editing a description or a type does not."""
    schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    base = schema_keys_hash(schema)
    assert base == current_schema_hash()

    added = copy.deepcopy(schema)
    definition = next(iter(added["$defs"].values()))
    definition["properties"]["a_new_field"] = {"type": "string"}
    assert schema_keys_hash(added) != base

    described = copy.deepcopy(schema)
    for node in described["$defs"].values():
        node["description"] = "reworded"
        for member in node.get("properties", {}).values():
            member["description"] = "reworded"
    assert schema_keys_hash(described) == base

    nested = {"properties": {"properties": {"type": "object", "properties": {"x": {}}}}}
    assert schema_keys(nested) == ["/properties/properties", "/properties/properties/properties/x"]


def test_text_hash_matches_current_version() -> None:
    entry = lock_versions(load_lock())[CONSENT_TEXT_VERSION]
    allowed = {entry["text_sha256"], *(fix["text_sha256"] for fix in entry["typo_fixes"])}
    assert current_text_hash() in allowed, (
        "a consent string changed (the ten share.priv.* values, share.upload.tick, "
        f"share.upload.withdraw.note or share.upload.status.id.hint). {WHAT_TO_DO}"
    )


def test_hashed_key_set() -> None:
    """13 keys, both languages: the ten data-use values and the three tick/removal strings."""
    assert len(HASHED_KEYS) == len(set(HASHED_KEYS)) == 13
    assert set(HASHED_KEYS) == {
        *PRIV_KEYS,
        "share.upload.tick",
        "share.upload.withdraw.note",
        "share.upload.status.id.hint",
    }
    tables = current_tables()
    assert set(tables) == set(LANGS)
    for lang in LANGS:
        assert set(tables[lang]) == set(HASHED_KEYS)
        assert all(value.strip() for value in tables[lang].values()), lang


def test_text_hash_is_sensitive_to_every_hashed_string() -> None:
    """A change to any one hashed value, in either language, changes the hash.

    Shown on temp copies of the tables (the source files are never edited). The two
    strings that carry the D-24 removal statement outside share.priv.deletion are named
    explicitly, and the off-state body, which is not hashed, leaves the hash alone.
    """
    tables = current_tables()
    base = text_hash(tables)
    for lang in LANGS:
        for key in HASHED_KEYS:
            changed = copy.deepcopy(tables)
            changed[lang][key] += "!"
            assert text_hash(changed) != base, f"{lang} {key} is not covered by the hash"
    de_changed = copy.deepcopy(tables)
    de_changed["de"]["share.priv.retention"] += " Und mehr."
    assert text_hash(de_changed) != base
    for key in ("share.upload.withdraw.note", "share.upload.status.id.hint"):
        en_changed = copy.deepcopy(tables)
        en_changed["en"][key] += " And more."
        assert text_hash(en_changed) != base, key
    # The off-state body states none of the D-06 fact classes and is not part of the hash.
    assert "share.upload.off.body" not in HASHED_KEYS


# --- history is append only --------------------------------------------------------

_A, _B, _C, _D = ("a" * 64, "b" * 64, "c" * 64, "d" * 64)


def _lock(*versions: tuple[str, str, str, list[dict[str, str]]]) -> dict[str, Any]:
    return {
        "versions": {
            number: {"schema_keys_sha256": schema, "text_sha256": text, "typo_fixes": fixes}
            for number, schema, text, fixes in versions
        }
    }


def test_history_is_append_only() -> None:
    fix = {"text_sha256": _C, "reason": "typo in the German retention sentence"}
    base = _lock(("1", _A, _B, []))
    assert check_lock_history([base], base) == []

    # What is allowed: an appended typo fix, an appended version, both, and growth over time.
    assert check_lock_history([base], _lock(("1", _A, _B, [fix]))) == []
    assert check_lock_history([base], _lock(("1", _A, _B, []), ("2", _C, _D, []))) == []
    with_fix = _lock(("1", _A, _B, [fix]))
    grown = _lock(("1", _A, _B, [fix, {"text_sha256": _D, "reason": "second fix"}]))
    assert check_lock_history([base, with_fix], grown) == []

    # What is not: an edited hash, a removed or edited typo fix, a removed version.
    edited_schema = check_lock_history([base], _lock(("1", _D, _B, [])))
    assert edited_schema and "1" in edited_schema[0] and "schema_keys_sha256" in edited_schema[0]
    edited_text = check_lock_history([base], _lock(("1", _A, _D, [])))
    assert edited_text and "text_sha256" in edited_text[0]
    removed_fix = check_lock_history([with_fix], _lock(("1", _A, _B, [])))
    assert removed_fix and "typo_fixes" in removed_fix[0]
    edited_fix = check_lock_history(
        [with_fix], _lock(("1", _A, _B, [{"text_sha256": _C, "reason": "other reason"}]))
    )
    assert edited_fix and "typo_fixes" in edited_fix[0]
    replaced_fix = check_lock_history(
        [with_fix], _lock(("1", _A, _B, [{"text_sha256": _D, "reason": fix["reason"]}]))
    )
    assert replaced_fix
    two_versions = _lock(("1", _A, _B, []), ("2", _C, _D, []))
    removed_version = check_lock_history([two_versions], _lock(("1", _A, _B, [])))
    assert removed_version and "version 2" in removed_version[0]
    # An old rewrite stays visible: an edit made in an earlier revision is still an error.
    rewritten = check_lock_history([base, _lock(("1", _D, _B, []))], _lock(("1", _D, _B, [])))
    assert rewritten and "revision 0" in rewritten[0]


def test_lock_history_in_git() -> None:
    """Every committed revision of the lock, and the working copy, agree on recorded hashes."""
    revisions, reason = committed_lock_revisions()
    if reason is not None:
        pytest.skip(f"lock history unavailable: {reason}")
    errors = check_lock_history(revisions, load_lock())
    assert errors == [], "; ".join(errors) + f". {WHAT_TO_DO}"
