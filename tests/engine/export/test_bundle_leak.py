"""The canary leak scan over the uncompressed canonical bytes (plan 16-06, SHARE-02, SC2).

A bundle built from a job seeded with a canary in every field it must ignore
contains none of them, and no ISO date, no "http", no "@" and no 13-digit number.
The classes are the ones the Share page's ``share.excluded`` line names; a parity
test reads that copy, so a class added to one and not the other fails.
"""

from copy import deepcopy
import json
from pathlib import Path
import re

import pytest

from custom_components.powerguesser.engine.export import schema
from custom_components.powerguesser.engine.export.bundle import build_bundle
from tests.engine.export.bundle_fixtures import (
    CANARIES,
    CANARY_CLASSES,
    EXCLUDED_CLASSES,
    make_job,
    seed_canaries,
)

EN_STRINGS = Path(__file__).parents[3] / "frontend" / "src" / "i18n" / "en.ts"

# How share.excluded words each class (UI-SPEC matrix item 67).
COPY_LABELS: dict[str, str] = {
    "entity_ids": "entity IDs",
    "names": "names",
    "location": "location",
    "time_zone": "time zone",
    "dates": "dates",
    "series": "solar, grid or battery series",
}


def _canary_bytes(tmp_path: Path) -> bytes:
    raw, _sections, refused = build_bundle(make_job(tmp_path, canaries=True))
    assert refused is None
    return raw


def test_canaries_absent(tmp_path: Path) -> None:
    """No canary, no absolute-time shape and no URL or address shape reaches the bytes."""
    raw = _canary_bytes(tmp_path)
    text = raw.decode("ascii")  # plain ASCII: a name or an umlaut cannot pass

    for canary in CANARIES:
        assert str(canary) not in text, canary
    assert "http" not in text
    assert "@" not in text
    assert "T00:" not in text
    assert re.search(r"\d{4}-\d{2}-\d{2}", text) is None
    assert re.search(r"\d{13}", text) is None
    for word in ("solar", "grid", "battery", "canary", "Berlin"):
        assert word not in text, word

    bundle = json.loads(raw)
    assert schema.validate_bundle(bundle) == []
    # the seeded job really reached the builder: runs exist, including the sentinel start
    assert len(bundle["runs"]) == 15
    assert all(run["hour"] is None or 0 <= run["hour"] < 24 for run in bundle["runs"])


def test_ignored_fields_change_nothing(tmp_path: Path) -> None:
    """Seeding every ignored field leaves the bytes identical: nothing is copied through."""
    base = make_job(tmp_path)
    seeded = seed_canaries(base)
    # the zone and the sentinel start are real inputs; undo exactly those two
    seeded["tz_name"] = base["tz_name"]
    assert seeded["targets"][0]["evidence"]["occurrences"].pop()["start_ms"] == 1700000000123

    assert build_bundle(seeded)[0] == build_bundle(base)[0]


def test_share_basis_stamp_stays_out_of_the_bundle(tmp_path: Path) -> None:
    """D-08: a stamped artefact's bundle is byte-identical to the unstamped one's.

    ``share_basis`` is a local-only stamp (bundle schema v1 is closed); it must
    never appear in the bundle bytes.
    """
    base = make_job(tmp_path)
    stamped = deepcopy(base)
    for target in stamped["targets"]:
        for each in target["states"]:
            each["share_basis"] = "whole"
    assert any(
        each.get("share_basis") == "whole"
        for target in stamped["targets"]
        for each in target["states"]
    )

    raw_base, _sections, refused_base = build_bundle(base)
    raw_stamped, _sections2, refused_stamped = build_bundle(stamped)

    assert refused_base is None and refused_stamped is None
    assert raw_stamped == raw_base
    assert b"share_basis" not in raw_stamped


def test_excluded_classes_have_canaries() -> None:
    """The canary classes are exactly the classes the Share page's never-line names."""
    assert tuple(CANARY_CLASSES) == EXCLUDED_CLASSES
    assert set(COPY_LABELS) == set(EXCLUDED_CLASSES)
    copy = re.search(r'"share\.excluded":\s*"([^"]+)"', EN_STRINGS.read_text(encoding="utf-8"))
    assert copy is not None, "share.excluded is missing from the panel strings"
    rest = copy.group(1)
    for label in COPY_LABELS.values():
        assert label in rest, f"the copy no longer names {label!r}"
        rest = rest.replace(label, "")
    # nothing else: a class added to the copy without a canary leaves words behind
    assert re.sub(r"Never in the file:|and your|[,.\s]", "", rest) == "", rest


def test_regrid_provenance_and_extraction_stay_out_of_the_bundle(tmp_path: Path) -> None:
    """D-08: a re-gridded or kept_old_grid artefact bundles byte-identically.

    ``provenance.regrid``/``regrid_reason`` and the extraction grid are local
    bookkeeping; the closed bundle schema v1 neither carries them nor changes
    when they are present.
    """
    base = make_job(tmp_path)
    regridded = deepcopy(base)
    kept = deepcopy(base)
    for target in regridded["targets"]:
        target["extraction"] = {"grid_s": 10, "edge_threshold_w": 120.0}
        target["provenance"] = {"source": "union", "aliases": []}
    for target in kept["targets"]:
        target["provenance"] = {
            "source": "phase_range",
            "regrid": "kept_old_grid",
            "regrid_reason": "state_without_rows",
        }

    raw_base, _sections, refused_base = build_bundle(base)
    raw_regridded, _sections2, refused_regridded = build_bundle(regridded)
    raw_kept, _sections3, refused_kept = build_bundle(kept)

    assert refused_base is None and refused_regridded is None and refused_kept is None
    assert raw_regridded == raw_base
    assert raw_kept == raw_base
    assert b"regrid" not in raw_regridded
    assert b"regrid" not in raw_kept


@pytest.mark.parametrize("klass", EXCLUDED_CLASSES)
def test_excluded_class_canaries_absent(tmp_path: Path, klass: str) -> None:
    """One assertion per class: its canaries are in the job and not in the bytes."""
    assert CANARY_CLASSES[klass], klass
    job = make_job(tmp_path, canaries=True)
    planted = json.dumps(job)
    raw, _sections, _refused = build_bundle(job)
    text = raw.decode("ascii")
    for canary in CANARY_CLASSES[klass]:
        assert str(canary) in planted, f"{klass}: {canary} was never planted"
        assert str(canary) not in text, f"{klass}: {canary} leaked"
