"""Pins between the privacy documents, the panel strings and the release gate (Phase 17-07).

SHARE-05 (SC1) and the disclosure half of UPL-04 (SC5): a donor reads
``docs/PRIVACY.md`` (authoritative, English) or ``docs/PRIVACY.de.md`` (a convenience
translation) before consenting, and the Share tab shows a short summary of the same
facts from the ``share.priv.*`` translation strings. This file keeps the three from
drifting apart without anyone noticing:

* the key phrases are pinned as exact NFC Unicode strings, in English across the
  document and the en strings, in German across the translation and the de strings;
* the Art. 13 items the summary card leaves out (OQ-1), the controller block and the
  proxy-retention sentence (D-12) are pinned in the documents;
* no document or share string calls the data anonymous;
* the two link URLs in the privacy card resolve to files that ride the GitHub export;
* ``ci/privacy_gate.sh`` refuses a release while a controller fact is a placeholder.

``ts_string_table`` reads a TypeScript string table from Python (no node needed in the
WSL test environment). It is shared with ``tests/ha/test_consent_text_lock.py``: each
wanted value is the double-quoted TS literal after its key, matched with ``re.DOTALL``
(a long value wraps onto the next line in ``en.ts``), decoded with ``json.loads`` (so a
``\\u201C`` escape and the literal character give the same text) and only then
NFC-normalised. A wanted key that is missing, defined twice or whose value is not one
double-quoted literal (a single-quoted or template literal, a concatenation) raises an
assertion that names the key.

Test-literal rule: ``tests/`` is exported and scanned, and only two strings of the private
domain may appear in it (the collection host and the controller mailbox).
"""

from __future__ import annotations

from collections.abc import Iterable
import json
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_PRIVACY_EN = _ROOT / "docs" / "PRIVACY.md"
_PRIVACY_DE = _ROOT / "docs" / "PRIVACY.de.md"
_EN_TS = _ROOT / "frontend" / "src" / "i18n" / "en.ts"
_DE_TS = _ROOT / "frontend" / "src" / "i18n" / "de.ts"
_FACTS_TS = _ROOT / "frontend" / "src" / "lib" / "privacy-facts.ts"
_CARD_TS = _ROOT / "frontend" / "src" / "components" / "pg-share-privacy-card.ts"
_GATE = _ROOT / "ci" / "privacy_gate.sh"
_GITLAB_CI = _ROOT / ".gitlab-ci.yml"

_MAILBOX = "info@rabbit-systems.com"
_PLACEHOLDER = "UNSET-OWNER-VALUE"

_LINK_PREFIX = "https://github.com/hrabbach/ha-powerguesser/blob/main/"
_LINK_EN = _LINK_PREFIX + "docs/PRIVACY.md"
_LINK_DE = _LINK_PREFIX + "docs/PRIVACY.de.md"

# The ten value keys of the data-use summary the phrases are pinned against.
PRIV_KEYS = (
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
)

# One phrase per row, exactly as it appears in the strings (so a reworded string
# fails here, not silently in the document).
PINNED_EN = (
    "24 months",
    "5 days",
    "first 8 characters",
    "by email",
    "note it before you withdraw",
    "Art. 6(1)(a)",
    "The time pattern makes the file easier to link to a household.",
    "local hour of day",
    "logs no IP addresses",
    "never published raw",
    "Models already trained from it are not affected.",
)
PINNED_DE = (
    "24 Monate",
    "5 Tage",
    "ersten 8 Zeichen",
    "per E-Mail",
    "vorher notieren",
    "Art. 6 Abs. 1 lit. a DSGVO",
    "Das Zeitmuster macht die Datei leichter einem Haushalt zuordenbar.",
    "lokale Tagesstunde",
    "protokolliert keine IP-Adressen",
    "nie roh veröffentlicht",
    "Bereits damit trainierte Modelle bleiben davon unberührt.",
)

# What only the documents carry (OQ-1), the transport metadata and the controller
# block. The German forms are the translation's wording, pinned here.
DOC_ONLY_EN = (
    "No data protection officer has been appointed",
    "not transferred outside the European Union",
    "Providing the data is voluntary",
    "no automated decision-making",
    "supervisory authority",
    "User-Agent",
    "PowerGuesser",
    "SHA-256",
    "format version",
    "diurnal",
    _MAILBOX,
)
DOC_ONLY_DE = (
    "Es wurde kein Datenschutzbeauftragter benannt",
    "nicht in Länder außerhalb der Europäischen Union übermittelt",
    "Die Bereitstellung der Daten ist freiwillig",
    "keine automatisierte Entscheidungsfindung",
    "Aufsichtsbehörde",
    "User-Agent",
    "PowerGuesser",
    "SHA-256",
    "Dateiformat",
    "Tagesverlauf",
    _MAILBOX,
    "maßgeblich ist die englische Fassung",
)


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _flat(text: str) -> str:
    """NFC text with every whitespace run (a hard-wrapped line included) as one space."""
    return re.sub(r"\s+", " ", _nfc(text))


def _doc(path: Path) -> str:
    assert path.is_file(), f"{path.relative_to(_ROOT)} does not exist"
    return _flat(path.read_text(encoding="utf-8"))


_LITERAL = r'"(?:\\.|[^"\\])*"'
_ANY_PAIR = re.compile(r'"([A-Za-z0-9_.\-]+)"\s*:\s*(' + _LITERAL + ")", re.DOTALL)


def _decode(key: str, literal: str) -> str:
    try:
        value = json.loads(literal)
    except ValueError as exc:
        raise AssertionError(f"{key}: the value is not a JSON-decodable string literal") from exc
    return _nfc(value)


def ts_string_table(path: Path, keys: Iterable[str] | None = None) -> dict[str, str]:
    """The decoded, NFC-normalised string values of a TypeScript string table.

    With ``keys`` every named key must be defined exactly once with one double-quoted
    literal as its whole value, else an ``AssertionError`` names the key. Without
    ``keys`` every ``"key": "literal"`` pair in the file is returned (comments and
    non-literal values are skipped), for scans such as the no-"anonym" check.
    """
    text = Path(path).read_text(encoding="utf-8")
    if keys is None:
        return {m.group(1): _decode(m.group(1), m.group(2)) for m in _ANY_PAIR.finditer(text)}
    table: dict[str, str] = {}
    for key in keys:
        head = re.compile(r'"' + re.escape(key) + r'"\s*:\s*', re.DOTALL)
        heads = list(head.finditer(text))
        assert heads, f"{key}: not defined in {Path(path).name}"
        assert len(heads) == 1, f"{key}: defined {len(heads)} times in {Path(path).name}"
        match = re.compile(_LITERAL, re.DOTALL).match(text, heads[0].end())
        assert match is not None, (
            f"{key}: the value in {Path(path).name} is not one double-quoted string literal"
        )
        follow = text[match.end() :].lstrip()
        assert follow == "" or follow[0] in ",}", (
            f"{key}: the value in {Path(path).name} is not one double-quoted string literal "
            "(it continues after the closing quote, for example as a concatenation)"
        )
        table[key] = _decode(key, match.group(0))
    return table


# --- ts_string_table -----------------------------------------------------------


def test_ts_string_table_decodes(tmp_path: Path) -> None:
    """Escapes and literal characters decode alike, wrapped values are found, odd literals fail."""
    source = tmp_path / "table.ts"
    source.write_text(
        r"""export const t = {
  "a.escaped": "He said “hi”",
  "a.wrapped":
    "He said “hi”",
  "a.single": 'single quoted',
  "a.concat": "x" + "y",
  "a.decomposed": "é",
  "a.template": `template`,
};
""",
        encoding="utf-8",
    )
    table = ts_string_table(source, ["a.escaped", "a.wrapped", "a.decomposed"])
    assert table["a.escaped"] == table["a.wrapped"] == "He said “hi”"
    assert table["a.decomposed"] == "é", "values are NFC-normalised after decoding"
    for key in ("a.single", "a.concat", "a.template"):
        with pytest.raises(AssertionError, match=re.escape(key)):
            ts_string_table(source, [key])
    with pytest.raises(AssertionError, match=re.escape("a.missing")):
        ts_string_table(source, ["a.missing"])
    everything = ts_string_table(source)
    assert everything["a.escaped"] == "He said “hi”"
    assert "a.single" not in everything


def test_ts_string_table_reads_the_real_tables() -> None:
    """Every pinned key is one double-quoted literal in both languages."""
    for path in (_EN_TS, _DE_TS):
        table = ts_string_table(path, PRIV_KEYS)
        assert all(table[key].strip() for key in PRIV_KEYS), path.name


# --- pinned phrases ------------------------------------------------------------


@pytest.mark.parametrize("phrase", PINNED_EN)
def test_pinned_phrases_en(phrase: str) -> None:
    """Each English phrase is in the authoritative document and in a panel string."""
    assert _nfc(phrase) in _doc(_PRIVACY_EN), f"docs/PRIVACY.md lacks: {phrase}"
    values = ts_string_table(_EN_TS, PRIV_KEYS)
    assert any(_nfc(phrase) in value for value in values.values()), (
        f"no en share.priv.* value carries: {phrase}"
    )


@pytest.mark.parametrize("phrase", PINNED_DE)
def test_pinned_phrases_de(phrase: str) -> None:
    """Each German phrase is in the translation and in a German panel string."""
    assert _nfc(phrase) in _doc(_PRIVACY_DE), f"docs/PRIVACY.de.md lacks: {phrase}"
    values = ts_string_table(_DE_TS, PRIV_KEYS)
    assert any(_nfc(phrase) in value for value in values.values()), (
        f"no de share.priv.* value carries: {phrase}"
    )


def test_proxy_retention_sentences_sit_together() -> None:
    """D-12 / SC5: both statements, side by side, word for word as the card says them."""
    for path, ts in ((_PRIVACY_EN, _EN_TS), (_PRIVACY_DE, _DE_TS)):
        conn = ts_string_table(ts, ["share.priv.conn"])["share.priv.conn"]
        assert _flat(conn) in _doc(path), f"{path.name} lacks the share.priv.conn text as one passage"


def test_removal_statement_matches_the_card() -> None:
    """D-24: the removal-on-request passage is the card's text, with the mailbox filled in."""
    for path, ts in ((_PRIVACY_EN, _EN_TS), (_PRIVACY_DE, _DE_TS)):
        deletion = ts_string_table(ts, ["share.priv.deletion"])["share.priv.deletion"]
        assert _flat(deletion.replace("{mailbox}", _MAILBOX)) in _doc(path), (
            f"{path.name} lacks the share.priv.deletion text as one passage"
        )


def test_doc_only_items_en() -> None:
    document = _doc(_PRIVACY_EN)
    for phrase in DOC_ONLY_EN:
        assert _nfc(phrase) in document, f"docs/PRIVACY.md lacks: {phrase}"


def test_doc_only_items_de() -> None:
    document = _doc(_PRIVACY_DE)
    for phrase in DOC_ONLY_DE:
        assert _nfc(phrase) in document, f"docs/PRIVACY.de.md lacks: {phrase}"


def test_german_document_says_it_is_a_convenience_copy() -> None:
    document = _doc(_PRIVACY_DE)
    assert "Übersetzung" in document
    assert "maßgeblich ist die englische Fassung" in document
    assert "PRIVACY.md" in document, "the German document must point at the authoritative English one"


def test_documents_have_the_same_structure() -> None:
    """Same number and order of sections, so a section cannot exist in one language only."""
    counts = []
    for path in (_PRIVACY_EN, _PRIVACY_DE):
        assert path.is_file(), f"{path.name} does not exist"
        headings = re.findall(r"^## .+$", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        counts.append(len(headings))
    assert counts[0] == counts[1] >= 9, counts


# --- wording that must never appear --------------------------------------------


def test_no_anonym() -> None:
    """No document and no share string calls the shared data anonymous or anonymised."""
    for path in (_PRIVACY_EN, _PRIVACY_DE):
        assert "anonym" not in _doc(path).lower(), f"{path.name} says anonym"
    for ts in (_EN_TS, _DE_TS):
        for key, value in ts_string_table(ts).items():
            if key.startswith("share."):
                assert "anonym" not in value.lower(), f"{ts.name} {key} says anonym"


def test_mailbox_is_not_a_placeholder() -> None:
    """The role mailbox is a decided fact: no line holding it holds a placeholder."""
    for path in (_PRIVACY_EN, _PRIVACY_DE):
        lines = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if _MAILBOX in line
        ]
        assert lines, f"{path.name} never names the controller mailbox"
        for line in lines:
            assert _PLACEHOLDER not in line, f"{path.name}: a mailbox line holds a placeholder"


def test_controller_block_is_complete() -> None:
    """D-03: name, postal address, mailbox and hosting country are all present (filled or marked)."""
    for path in (_PRIVACY_EN, _PRIVACY_DE):
        text = path.read_text(encoding="utf-8")
        assert _MAILBOX in text
        assert text.count(_PLACEHOLDER) in (0, 3), (
            f"{path.name}: the owner facts are name, postal address and hosting country: "
            "three placeholders until filled, none after"
        )


# --- links and export ----------------------------------------------------------


def test_links_resolve() -> None:
    """The two literal URLs in the privacy card name files that exist in the repository."""
    frontend = _ROOT / "frontend"
    if not frontend.is_dir():
        pytest.skip("no frontend/ in this tree")
    assert _CARD_TS.is_file(), "frontend/src/components/pg-share-privacy-card.ts is missing"
    text = _CARD_TS.read_text(encoding="utf-8")
    found = set(re.findall(re.escape(_LINK_PREFIX) + r"docs/[A-Za-z0-9_.\-]+", text))
    assert found == {_LINK_EN, _LINK_DE}, f"privacy card links: {sorted(found)}"
    for url in found:
        target = _ROOT / url.removeprefix(_LINK_PREFIX)
        assert target.is_file(), f"{url} does not resolve to {target.relative_to(_ROOT)}"


# --- the tag-only release gate -----------------------------------------------------

_SH = shutil.which("sh")
_FACTS_REL = "frontend/src/lib/privacy-facts.ts"
_DOC_EN_REL = "docs/PRIVACY.md"
_DOC_DE_REL = "docs/PRIVACY.de.md"
_GATE_FILES = (_FACTS_REL, _DOC_EN_REL, _DOC_DE_REL)
_FILLED = "Example Value"


def _require_gate() -> None:
    """The gate script is private (not exported): skip cleanly in the public tree."""
    if _SH is None:
        pytest.skip("needs a POSIX sh (WSL/Linux test environment)")
    if not _GATE.is_file():
        pytest.skip("ci/privacy_gate.sh is not part of this tree (the public export)")


def _gate_tree(tmp_path: Path) -> Path:
    """A copy of the three gated files with every owner fact filled in.

    The facts file keeps its ``UNSET_FACT`` declaration (the sentinel the panel compares
    against), so a passing run also proves the gate is satisfiable once the owner has
    filled the values.
    """
    tree = tmp_path / "tree"
    for rel in _GATE_FILES:
        text = (_ROOT / rel).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")
        if rel == _FACTS_REL:
            text = re.sub(r":\s*UNSET_FACT\b", f': "{_FILLED}"', text)
        else:
            text = text.replace(_PLACEHOLDER, _FILLED)
        dest = tree / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8", newline="\n")
    return tree


def _run_gate(tree: Path, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    script = tmp_path / "privacy_gate.sh"
    script.write_bytes(_GATE.read_bytes().replace(b"\r\n", b"\n"))
    return subprocess.run(
        [_SH, str(script)], cwd=tree, capture_output=True, text=True, check=False
    )


def test_gate_passes_when_filled(tmp_path: Path) -> None:
    _require_gate()
    tree = _gate_tree(tmp_path)
    facts = (tree / _FACTS_REL).read_text(encoding="utf-8")
    assert f'UNSET_FACT = "{_PLACEHOLDER}"' in facts, "the sentinel declaration must survive"
    assert _MAILBOX in facts
    assert _MAILBOX in (tree / _DOC_EN_REL).read_text(encoding="utf-8")
    proc = _run_gate(tree, tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "privacy_gate OK" in proc.stdout


_PLANTS = {
    _DOC_EN_REL: "Name: UNSET-OWNER-VALUE secret-marker-xyz\n",
    _DOC_DE_REL: "Name: UNSET-OWNER-VALUE secret-marker-xyz\n",
    f"{_FACTS_REL} (literal)": 'export const planted = { country: "UNSET-OWNER-VALUE" }; // secret-marker-xyz\n',
    f"{_FACTS_REL} (identifier)": "export const planted = { controllerName: UNSET_FACT }; // secret-marker-xyz\n",
}


@pytest.mark.parametrize("plant", sorted(_PLANTS))
def test_gate_refuses_placeholders(tmp_path: Path, plant: str) -> None:
    """A placeholder in any gated file stops the release; the line is never printed."""
    _require_gate()
    tree = _gate_tree(tmp_path)
    rel = plant.split(" ")[0]
    target = tree / rel
    target.write_text(
        target.read_text(encoding="utf-8") + "\n" + _PLANTS[plant], encoding="utf-8", newline="\n"
    )
    proc = _run_gate(tree, tmp_path)
    assert proc.returncode != 0, "a placeholder must fail the gate"
    assert rel in proc.stderr
    assert "owner placeholder" in proc.stderr
    assert "secret-marker" not in proc.stderr + proc.stdout, "the matched line must not be printed"
    assert _PLACEHOLDER not in proc.stderr + proc.stdout
    assert "privacy_gate OK" not in proc.stdout


_EMPTY_PLANTS = {
    f"{_DOC_EN_REL} (name)": "- Name:   \n",
    f"{_DOC_EN_REL} (address)": "- Postal address:\n",
    f"{_DOC_EN_REL} (hosted)": "Hosted in: (European Union).\n",
    f"{_DOC_DE_REL} (name)": "- Name:\n",
    f"{_DOC_DE_REL} (address)": "- Postanschrift:  \n",
    f"{_DOC_DE_REL} (hosted)": "Gehostet in: (Europäische Union).\n",
    f"{_FACTS_REL} (double)": 'export const planted = { controllerName: "" }; // secret-marker-xyz\n',
    f"{_FACTS_REL} (single)": "export const planted = { country: '' }; // secret-marker-xyz\n",
}


@pytest.mark.parametrize("plant", sorted(_EMPTY_PLANTS))
def test_gate_refuses_empty_facts(tmp_path: Path, plant: str) -> None:
    """An empty controller fact stops the release just like a placeholder (review IN-06)."""
    _require_gate()
    tree = _gate_tree(tmp_path)
    rel = plant.split(" ")[0]
    target = tree / rel
    target.write_text(
        target.read_text(encoding="utf-8") + "\n" + _EMPTY_PLANTS[plant],
        encoding="utf-8",
        newline="\n",
    )
    proc = _run_gate(tree, tmp_path)
    assert proc.returncode != 0, "an empty fact must fail the gate"
    assert rel in proc.stderr
    assert "empty fact" in proc.stderr
    assert "secret-marker" not in proc.stderr + proc.stdout, "the matched line must not be printed"
    assert "privacy_gate OK" not in proc.stdout


def test_gate_fails_on_the_committed_tree(tmp_path: Path) -> None:
    """The committed tree still holds the owner placeholders, so the gate refuses it."""
    _require_gate()
    if _PLACEHOLDER not in _PRIVACY_EN.read_text(encoding="utf-8"):
        pytest.skip("the owner facts are filled in")
    proc = _run_gate(_ROOT, tmp_path)
    assert proc.returncode != 0
    assert "privacy_gate OK" not in proc.stdout


@pytest.mark.parametrize("rel", _GATE_FILES)
def test_gate_refuses_missing_doc(tmp_path: Path, rel: str) -> None:
    _require_gate()
    tree = _gate_tree(tmp_path)
    (tree / rel).unlink()
    proc = _run_gate(tree, tmp_path)
    assert proc.returncode != 0
    assert rel in proc.stderr
    assert "missing document" in proc.stderr


def test_gate_ignores_comments_and_the_declaration(tmp_path: Path) -> None:
    """A comment naming the placeholder is not a placeholder; only a held value is."""
    _require_gate()
    tree = _gate_tree(tmp_path)
    facts = tree / _FACTS_REL
    facts.write_text(
        facts.read_text(encoding="utf-8")
        + f"// the owner replaces {_PLACEHOLDER} before the tag: controllerName: UNSET_FACT\n",
        encoding="utf-8",
        newline="\n",
    )
    assert _run_gate(tree, tmp_path).returncode == 0


def test_gate_is_tag_only() -> None:
    """Only the tag pipeline's release-check job runs the gate, after release_check.sh."""
    if not _GITLAB_CI.is_file():
        pytest.skip(".gitlab-ci.yml is not part of this tree (the public export)")
    yaml = pytest.importorskip("yaml")
    config = yaml.safe_load(_GITLAB_CI.read_text(encoding="utf-8"))

    def lines(script: object) -> list[str]:
        if isinstance(script, str):
            return [script]
        if isinstance(script, list):
            return [line for item in script for line in lines(item)]
        return []

    runners = [
        name
        for name, job in config.items()
        if isinstance(job, dict)
        and any("privacy_gate" in line for key in ("script", "before_script", "after_script") for line in lines(job.get(key)))
    ]
    assert runners == ["release-check"], f"jobs that run the privacy gate: {runners}"
    script = lines(config["release-check"]["script"])
    gate = next(i for i, line in enumerate(script) if "sh ci/privacy_gate.sh" in line)
    check = next(i for i, line in enumerate(script) if "ci/release_check.sh" in line)
    assert gate > check, "the privacy gate runs after release_check.sh"
    rules = config["release-check"]["rules"]
    assert all("$CI_COMMIT_TAG" in rule["if"] for rule in rules), "release-check is tag-only"
