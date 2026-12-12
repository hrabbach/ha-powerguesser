"""Schema v1 freeze (plan 16-06): the published JSON Schema, the key-path golden,
the validator, encoding, determinism and ordering.

``EXPECTED_KEY_PATHS`` is a literal on purpose: a builder change cannot update
it silently, and changing the schema needs a version bump (D-11). Goldens pin the
uncompressed canonical bytes, never a gzip hash (zlib builds differ, SC4).
"""

from collections.abc import Iterator
from copy import deepcopy
import json
from pathlib import Path
import re
import time
from typing import Any

import pytest

from custom_components.powerguesser.engine.export import schema
from custom_components.powerguesser.engine.export.bundle import build_bundle, canonical, pack
from tests.engine.export.bundle_fixtures import (
    DAY_MS,
    END_MS,
    HOUR_MS,
    candidate_target,
    make_job,
)

SCHEMA_FILE = Path(__file__).parents[3] / "docs" / "bundle-schema-v1.json"

# Every key path of a bundle built from make_job with the window disabled: a
# switched candidate and a program device with detected and captured runs, traces
# and a validation report. Dict keys join with ".", a list adds "[]"; a null adds
# the path only. The window section is pinned by EXPECTED_WINDOW_KEY_PATHS below.
EXPECTED_KEY_PATHS: frozenset[str] = frozenset(
    {
        "runs",
        "runs[]",
        "runs[].captured",
        "runs[].dur_s",
        "runs[].energy_wh",
        "runs[].hour",
        "runs[].sig",
        "runs[].step_w",
        "runs[].trace",
        "runs[].trace.k",
        "runs[].trace.step_ms",
        "runs[].trace.w",
        "runs[].trace.w[]",
        "schema_version",
        "signatures",
        "signatures[]",
        "signatures[].category",
        "signatures[].category_source",
        "signatures[].detector",
        "signatures[].evidence",
        "signatures[].hour_hist",
        "signatures[].hour_hist[]",
        "signatures[].kind",
        "signatures[].n_runs",
        "signatures[].phase",
        "signatures[].profile",
        "signatures[].profile.dur_s",
        "signatures[].profile.dur_s.p10",
        "signatures[].profile.dur_s.p50",
        "signatures[].profile.dur_s.p90",
        "signatures[].profile.step_w",
        "signatures[].profile.step_w.p10",
        "signatures[].profile.step_w.p50",
        "signatures[].profile.step_w.p90",
        "signatures[].profile.wh_per_day",
        "signatures[].profile.wh_per_run",
        "signatures[].ref",
        "signatures[].session",
        "signatures[].session.dur_s",
        "signatures[].session.dur_s.hi",
        "signatures[].session.dur_s.lo",
        "signatures[].session.dur_s.p50",
        "signatures[].session.energy_wh",
        "signatures[].session.energy_wh.hi",
        "signatures[].session.energy_wh.lo",
        "signatures[].session.energy_wh.p50",
        "signatures[].session.n_segments",
        "signatures[].session.n_segments.hi",
        "signatures[].session.n_segments.lo",
        "signatures[].session.n_segments.p50",
        "signatures[].session.stages",
        "signatures[].session.stages[]",
        "signatures[].session.stages[].dur_s",
        "signatures[].session.stages[].dur_s.hi",
        "signatures[].session.stages[].dur_s.lo",
        "signatures[].session.stages[].dur_s.p50",
        "signatures[].session.stages[].entry_w",
        "signatures[].session.stages[].entry_w.hi",
        "signatures[].session.stages[].entry_w.lo",
        "signatures[].session.stages[].entry_w.p50",
        "signatures[].session.stages[].level_w",
        "signatures[].session.stages[].level_w.hi",
        "signatures[].session.stages[].level_w.lo",
        "signatures[].session.stages[].level_w.p50",
        "signatures[].session.stages[].optional",
        "signatures[].session.terminal_fall_w",
        "signatures[].session.terminal_fall_w.hi",
        "signatures[].session.terminal_fall_w.lo",
        "signatures[].session.terminal_fall_w.p50",
        "signatures[].states",
        "signatures[].states[]",
        "signatures[].states[].dur_s",
        "signatures[].states[].dur_s.hi",
        "signatures[].states[].dur_s.lo",
        "signatures[].states[].dur_s.p50",
        "signatures[].states[].fall_w",
        "signatures[].states[].fall_w.hi",
        "signatures[].states[].fall_w.lo",
        "signatures[].states[].fall_w.p50",
        "signatures[].states[].phase_share",
        "signatures[].states[].phase_share.l1",
        "signatures[].states[].phase_share.l1.hi",
        "signatures[].states[].phase_share.l1.lo",
        "signatures[].states[].phase_share.l2",
        "signatures[].states[].phase_share.l2.hi",
        "signatures[].states[].phase_share.l2.lo",
        "signatures[].states[].phase_share.l3",
        "signatures[].states[].phase_share.l3.hi",
        "signatures[].states[].phase_share.l3.lo",
        "signatures[].states[].plateau_w",
        "signatures[].states[].plateau_w.hi",
        "signatures[].states[].plateau_w.lo",
        "signatures[].states[].plateau_w.p50",
        "signatures[].states[].rise_w",
        "signatures[].states[].rise_w.hi",
        "signatures[].states[].rise_w.lo",
        "signatures[].states[].rise_w.p50",
        "signatures[].weekday_hist",
        "signatures[].weekday_hist[]",
        "validation",
        "validation.classes",
        "validation.classes[]",
        "validation.classes[].class",
        "validation.classes[].max_error_pct",
        "validation.classes[].median_baseline_nde",
        "validation.classes[].median_error_pct",
        "validation.classes[].median_mae_w",
        "validation.classes[].median_nde",
        "validation.classes[].n_events",
        "validation.classes[].passes",
        "validation.classes[].passing",
        "validation.classes[].peers",
        "validation.devices",
        "validation.devices[]",
        "validation.devices[].baseline_energy_error_pct",
        "validation.devices[].baseline_nde",
        "validation.devices[].bias_pct",
        "validation.devices[].class",
        "validation.devices[].energy_error_pct",
        "validation.devices[].energy_est_wh",
        "validation.devices[].energy_true_wh",
        "validation.devices[].mae_w",
        "validation.devices[].n_events",
        "validation.devices[].nde",
        "validation.devices[].passes",
        "validation.devices[].reasons",
        "validation.devices[].reasons[]",
        "validation.devices[].sig",
        "validation.devices[].usable_holdout_days",
        "validation.reason",
        "validation.sessions",
        "validation.sessions[]",
        "validation.sessions[].energy_error_pct",
        "validation.sessions[].mae_w",
        "validation.sessions[].n_events",
        "validation.sessions[].nde",
        "validation.sessions[].passes",
        "validation.sessions[].reason",
        "validation.sessions[].reasons",
        "validation.sessions[].reasons[]",
        "validation.sessions[].sig",
        "validation.sessions[].status",
        "validation.sessions[].usable_holdout_days",
        "validation.status",
        "window",
    }
)


# The window section's key paths, a literal of its own: with the window enabled a
# bundle has exactly EXPECTED_KEY_PATHS plus these (the "window" path itself is
# already in the first set, where it is null).
EXPECTED_WINDOW_KEY_PATHS: frozenset[str] = frozenset(
    {
        "window",
        "window.step_s",
        "window.gross_w",
        "window.gross_w[]",
        "window.residual_w",
        "window.residual_w[]",
    }
)


def _key_paths(value: Any, prefix: str = "") -> set[str]:
    out: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            out.add(path)
            out |= _key_paths(child, path)
    elif isinstance(value, list) and value:
        path = prefix + "[]"
        out.add(path)
        for item in value:
            out |= _key_paths(item, path)
    return out


def _built(tmp_path: Path, **kwargs: Any) -> tuple[dict[str, Any], bytes, list[dict[str, Any]]]:
    raw, sections, refused = build_bundle(make_job(tmp_path, **kwargs))
    assert refused is None
    return json.loads(raw), raw, sections


# -- the published JSON Schema ---------------------------------------------------


def _objects(node: Any) -> Iterator[dict[str, Any]]:
    """Every dict of the schema that describes an object (has "properties")."""
    if isinstance(node, dict):
        if "properties" in node:
            yield node
        for child in node.values():
            yield from _objects(child)
    elif isinstance(node, list):
        for child in node:
            yield from _objects(child)


def _json_types(node: dict[str, Any]) -> list[str]:
    types = node.get("type")
    return [types] if isinstance(types, str) else list(types or [])


def _has_json_type(value: Any, name: str) -> bool:
    if name == "null":
        return value is None
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "string":
        return isinstance(value, str)
    if name == "array":
        return isinstance(value, list)
    if name == "object":
        return isinstance(value, dict)
    return False


def _json_errors(value: Any, node: dict[str, Any], root: dict[str, Any], path: str = "$") -> list[str]:
    """A tiny checker for the JSON Schema subset to_json_schema emits.

    No package is installed for this (T-16-SC): $ref into $defs, anyOf, type,
    enum, const, pattern, minimum, maximum, items, minItems, maxItems,
    properties, required and additionalProperties false.
    """
    if "$ref" in node:
        return _json_errors(value, root["$defs"][node["$ref"].rsplit("/", 1)[1]], root, path)
    if "anyOf" in node:
        branches = [_json_errors(value, branch, root, path) for branch in node["anyOf"]]
        return [] if any(not errs for errs in branches) else [f"{path}: matches no anyOf branch"]
    errors: list[str] = []
    types = _json_types(node)
    if types and not any(_has_json_type(value, name) for name in types):
        return [f"{path}: type is not one of {types}"]
    if "const" in node and value != node["const"]:
        errors.append(f"{path}: not the constant")
    if "enum" in node and value not in node["enum"]:
        errors.append(f"{path}: not in the enum")
    if isinstance(value, bool):
        return errors
    if isinstance(value, (int, float)):
        if "minimum" in node and value < node["minimum"]:
            errors.append(f"{path}: below the minimum")
        if "maximum" in node and value > node["maximum"]:
            errors.append(f"{path}: above the maximum")
    elif isinstance(value, str):
        if "pattern" in node and re.search(node["pattern"], value) is None:
            errors.append(f"{path}: does not match the pattern")
    elif isinstance(value, list):
        if "minItems" in node and len(value) < node["minItems"]:
            errors.append(f"{path}: too few items")
        if "maxItems" in node and len(value) > node["maxItems"]:
            errors.append(f"{path}: too many items")
        for index, item in enumerate(value):
            if "items" in node:
                errors += _json_errors(item, node["items"], root, f"{path}[{index}]")
    elif isinstance(value, dict):
        props = node.get("properties", {})
        for key in node.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}: missing")
        for key, child in value.items():
            if key in props:
                errors += _json_errors(child, props[key], root, f"{path}.{key}")
            elif node.get("additionalProperties") is False:
                errors.append(f"{path}.{key}: unknown key")
    return errors


def test_json_schema_golden() -> None:
    """docs/bundle-schema-v1.json is exactly to_json_schema(); every object is closed."""
    doc = schema.to_json_schema()
    expected = json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    # a Windows checkout may carry CRLF (core.autocrlf); the committed bytes are LF
    on_disk = SCHEMA_FILE.read_bytes().replace(b"\r\n", b"\n")
    assert on_disk == expected.encode("utf-8")

    assert doc["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert doc["$id"] == "powerguesser-profile-bundle-v1"
    assert doc["title"] and doc["description"]
    assert set(doc["$defs"]) == set(schema.SPEC) - {"Bundle"}

    objects = list(_objects(doc))
    assert len(objects) == len(schema.SPEC)
    for node in objects:
        assert node["type"] == "object"
        assert node["additionalProperties"] is False
        assert len(node["required"]) == len(node["properties"])
        assert set(node["required"]) == set(node["properties"])
        assert all(prop.get("description") for prop in node["properties"].values())
    for name, definition in schema.SPEC.items():
        node = doc if name == "Bundle" else doc["$defs"][name]
        assert list(node["properties"]) == list(definition["keys"])
    # OQ12: the ambiguous {0.0, 0.0} phase_share range is published as ambiguous
    assert "not distinguishable in v1" in doc["$defs"]["PhaseShare"]["description"]
    # the window step is data, never the constant 300
    step = doc["$defs"]["Window"]["properties"]["step_s"]
    assert step["minimum"] == 300 and "data" in step["description"]
    assert doc["properties"]["schema_version"]["const"] == 1


def test_bundle_matches_published_json_schema(tmp_path: Path) -> None:
    """A built bundle validates against the file; the schema rejects what the validator rejects."""
    doc = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    bundle, _raw, _sections = _built(tmp_path)
    assert _json_errors(bundle, doc, doc) == []

    for mutate in (
        lambda b: b.__setitem__("extra", 1),
        lambda b: b.pop("runs"),
        lambda b: b["signatures"][0].__setitem__("category", "spaceship"),
        lambda b: b["runs"][0].__setitem__("hour", 24),
        lambda b: b["signatures"][0].__setitem__("hour_hist", b["signatures"][0]["hour_hist"][:23]),
        lambda b: b["signatures"][0]["states"][0]["rise_w"].__setitem__("extra", 1),
        lambda b: b.__setitem__("schema_version", 2),
    ):
        broken = deepcopy(bundle)
        mutate(broken)
        assert _json_errors(broken, doc, doc) != []
        assert schema.validate_bundle(broken) != []


# -- the key-path golden ------------------------------------------------------------


def test_key_paths_golden(tmp_path: Path) -> None:
    """The bundle's key-path set equals the literal golden: nothing added, nothing dropped."""
    bundle, _raw, _sections = _built(tmp_path)
    paths = _key_paths(bundle)
    assert paths == EXPECTED_KEY_PATHS, (
        f"added {sorted(paths - EXPECTED_KEY_PATHS)}, dropped {sorted(EXPECTED_KEY_PATHS - paths)}"
    )


def test_key_paths_golden_window(tmp_path: Path) -> None:
    """With the window enabled the key paths are the golden plus the window's own."""
    bundle, _raw, _sections = _built(tmp_path, window=True)
    paths = _key_paths(bundle)
    expected = EXPECTED_KEY_PATHS | EXPECTED_WINDOW_KEY_PATHS
    assert paths == expected, (
        f"added {sorted(paths - expected)}, dropped {sorted(expected - paths)}"
    )
    assert {p for p in paths if p.startswith("window")} == EXPECTED_WINDOW_KEY_PATHS


# -- validator ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "mutate", "needle"),
    [
        ("extra key", lambda b: b.__setitem__("extra", 1), "unknown key"),
        ("missing key", lambda b: b.pop("runs"), "missing key"),
        (
            "category outside CATEGORIES",
            lambda b: b["signatures"][0].__setitem__("category", "spaceship"),
            "not one of",
        ),
        ("hour 24", lambda b: b["runs"][0].__setitem__("hour", 24), "above the maximum"),
        (
            "23-item hour_hist",
            lambda b: b["signatures"][0].__setitem__(
                "hour_hist", b["signatures"][0]["hour_hist"][:23]
            ),
            "expected 24 items",
        ),
        ("run.sig names no ref", lambda b: b["runs"][0].__setitem__("sig", "s099"), "names no signature"),
        (
            "unequal window series",
            lambda b: b.__setitem__(
                "window", {"step_s": 300, "gross_w": [1, 2], "residual_w": [1]}
            ),
            "differ in length",
        ),
        (
            "window step below 300",
            lambda b: b.__setitem__(
                "window", {"step_s": 60, "gross_w": [1], "residual_w": [1]}
            ),
            "below the minimum",
        ),
        (
            "a free-text string where an enum belongs",
            lambda b: b["signatures"][0].__setitem__("kind", "Kitchen Kettle"),
            "not one of",
        ),
    ],
)
def test_validator_rejects(
    tmp_path: Path, name: str, mutate: Any, needle: str
) -> None:
    """Each break produces a violation; the built bundle produces none."""
    bundle, _raw, _sections = _built(tmp_path)
    assert schema.validate_bundle(bundle) == []
    mutate(bundle)
    errors = schema.validate_bundle(bundle)
    assert errors, name
    assert any(needle in error for error in errors), (name, errors)


# -- encoding -------------------------------------------------------------------


def _check_strings(value: Any, node: dict[str, Any], path: str) -> None:
    """Every string is an enum member of its SPEC key or a bundle-local ref."""
    if value is None:
        return
    kind = node["type"]
    if kind == "string":
        assert isinstance(value, str), path
        if "enum" in node:
            assert value in node["enum"], (path, value)
        else:
            assert "pattern" in node, f"{path}: a string key that is neither enum nor ref"
            assert re.fullmatch(node["pattern"], value), (path, value)
    elif kind == "list":
        for item in value:
            _check_strings(item, node["items"], path + "[]")
    elif kind == "object":
        keys = schema.SPEC[node["ref"]]["keys"]
        for key, child in value.items():
            assert key in keys, f"{path}.{key}: a key outside the spec"
            _check_strings(child, keys[key], f"{path}.{key}")
    else:
        assert not isinstance(value, str), f"{path}: a string where none belongs"


def test_encoding_ascii_enums(tmp_path: Path) -> None:
    """E4: no free text can pass, the file is plain ASCII and section sizes are real."""
    bundle, raw, sections = _built(tmp_path)
    raw.decode("ascii")
    _check_strings(bundle, {"type": "object", "ref": "Bundle"}, "bundle")
    values = {
        "signatures": bundle["signatures"],
        "traces": bundle["runs"],
        "validation": bundle["validation"],
        "window": bundle["window"],
    }
    assert [s["id"] for s in sections] == ["signatures", "traces", "validation"]
    for section in sections:
        assert section["bytes"] == len(canonical(values[section["id"]]))


# -- determinism ----------------------------------------------------------------


def test_deterministic(tmp_path: Path) -> None:
    """Same profile and settings, same bytes and SHA-256; a changed category changes it."""
    job = make_job(tmp_path)
    raw_a, _s, _r = build_bundle(job)
    raw_b, _s, _r = build_bundle(deepcopy(job))
    assert raw_a == raw_b
    gz_a, sha_a, content_a = pack(raw_a)
    gz_b, sha_b, content_b = pack(raw_b)
    assert (gz_a, sha_a, content_a) == (gz_b, sha_b, content_b)

    changed = deepcopy(job)
    changed["targets"][0]["category"] = "oven"
    raw_c, _s, _r = build_bundle(changed)
    assert raw_c != raw_a
    assert pack(raw_c)[1] != sha_a
    assert pack(raw_c)[2] != content_a


def test_deterministic_across_wall_clocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D-06/SC4: the trace clip comes from the buffer, never the wall clock.

    One 180 s run ends about 20 s before the buffer's last sample, so its tail
    reaches past it. Two builds under very different clocks give the same bytes
    and the same SHA-256, and the run's trace is read (not null).
    """
    job = make_job(tmp_path, targets=[candidate_target([END_MS - 200_000])])
    built: list[bytes] = []
    for offset_s in (5, 7200):
        monkeypatch.setattr(time, "time", lambda offset_s=offset_s: END_MS / 1000 + offset_s)
        raw, _sections, refused = build_bundle(deepcopy(job))
        assert refused is None
        built.append(raw)
    assert built[0] == built[1]
    assert pack(built[0])[1] == pack(built[1])[1]
    runs = json.loads(built[0])["runs"]
    assert runs and runs[0]["trace"] is not None


# -- ordering -------------------------------------------------------------------


def test_ordering_permutation(tmp_path: Path) -> None:
    """E5: reordering targets or a target's occurrences never changes the bundle."""
    job = make_job(tmp_path)
    raw, _s, _r = build_bundle(job)

    reversed_job = deepcopy(job)
    reversed_job["targets"].reverse()
    for target in reversed_job["targets"]:
        target["evidence"]["occurrences"].reverse()
    assert reversed_job["targets"][0]["order"] != job["targets"][0]["order"]
    assert build_bundle(reversed_job)[0] == raw

    rotated = deepcopy(job)
    for target in rotated["targets"]:
        occurrences = target["evidence"]["occurrences"]
        target["evidence"]["occurrences"] = occurrences[2:] + occurrences[:2]
    assert build_bundle(rotated)[0] == raw


def test_refs_follow_kind_and_order_and_runs_follow_value(tmp_path: Path) -> None:
    """Refs are assigned by (kind, order); a signature's runs are sorted by value, not time."""
    inside = END_MS - 2 * DAY_MS
    late, early = inside + 5 * HOUR_MS, inside + HOUR_MS
    first = candidate_target([late, early], order="a" * 16)
    first["category"] = "kettle"
    second = candidate_target([late + 60_000], order="b" * 16)
    second["category"] = "oven"
    # one start hour, three durations written out of order: sorted by value
    for occ, dur in zip(first["evidence"]["occurrences"], (300.0, 100.0), strict=True):
        occ["dur_s"] = dur
        occ["start_ms"] = late
    first["evidence"]["occurrences"].append({**first["evidence"]["occurrences"][0], "dur_s": 200.0})
    job = make_job(tmp_path, targets=[second, first])

    raw, _s, _r = build_bundle(job)
    bundle = json.loads(raw)

    assert [(s["ref"], s["category"]) for s in bundle["signatures"]] == [
        ("s001", "kettle"),
        ("s002", "oven"),
    ]
    assert [r["dur_s"] for r in bundle["runs"] if r["sig"] == "s001"] == [100.0, 200.0, 300.0]
    assert [r["sig"] for r in bundle["runs"]] == sorted(r["sig"] for r in bundle["runs"])


def test_adjacent_identical(tmp_path: Path) -> None:
    """E2: identical content is never merged: two signatures, two identical runs."""
    start = END_MS - 2 * DAY_MS + HOUR_MS
    twin_a = candidate_target([start, start], order="a" * 16)
    twin_b = candidate_target([start, start], order="b" * 16)
    job = make_job(tmp_path, targets=[twin_a, twin_b])

    bundle = json.loads(build_bundle(job)[0])

    first, second = bundle["signatures"]
    assert (first["ref"], second["ref"]) == ("s001", "s002")
    assert {k: v for k, v in first.items() if k != "ref"} == {
        k: v for k, v in second.items() if k != "ref"
    }
    runs_a = [r for r in bundle["runs"] if r["sig"] == "s001"]
    runs_b = [r for r in bundle["runs"] if r["sig"] == "s002"]
    assert len(runs_a) == len(runs_b) == 2
    assert runs_a[0] == runs_a[1]
    assert schema.validate_bundle(bundle) == []
