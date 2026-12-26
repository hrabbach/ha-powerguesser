"""Bundle schema v1: the closed spec, the enums and the validator (Phase 16, SHARE-01/02).

The profile bundle is a one-way contract: once Phase 17 uploads it, a change to
any key, enum or precision needs schema v2, receiver changes and re-consent.
``SPEC`` describes every object of v1 (its exact key set and, per key, the
allowed type, enum, nullability and a one-line description) so the same table
drives :func:`validate_bundle` here and the generated schema page later.

Everything in a bundle is an enum, a number or a bool: no free-text string, no
name, no id, no absolute time (D-02, D-10). ``validate_bundle`` returns every
violation as a string and never raises, so a builder bug is reported as a list
and user data can never crash the check.

numpy-free and HA-free: stdlib plus engine imports only
(``tests/engine/test_no_ha_imports.py``).
"""

from collections.abc import Mapping
import math
import re
from typing import Any

from ..learning.prompts import CATEGORIES
from ..validation.classes import BANDS

SCHEMA_VERSION = 1

# At most this many runs per signature: the evidence cap (OCCURRENCES_SENT).
RUNS_PER_SIGNATURE = 25
# The optional power window covers this many days, in steps of whole grid steps
# of at least this many seconds (D-04, implemented in 16-06).
WINDOW_DAYS = 28
WINDOW_MIN_STEP_S = 300

KINDS: tuple[str, ...] = ("device", "candidate")
DETECTORS: tuple[str, ...] = ("switched", "program")
CATEGORY_SOURCES: tuple[str, ...] = ("llm", "user")
EVIDENCE_STATES: tuple[str, ...] = ("ready", "pending", "failed", "none")
PHASES: tuple[str, ...] = ("l1", "l2", "l3")
VALIDATION_STATUSES: tuple[str, ...] = ("ok", "refused")
VALIDATION_REASONS: tuple[str, ...] = (
    "grid_mismatch",
    "event_types_mismatch",
    "insufficient_data",
    "no_shadow_set",
    "other",
)
# The 16 f"{kind}_{band}_{levels}" codes of engine/validation/classes.py.
VALIDATION_CLASSES: tuple[str, ...] = tuple(
    f"{kind}_{band}_{levels}"
    for kind in DETECTORS
    for band in BANDS
    for levels in ("1_level", "multi_level")
)
DEVICE_REASONS: tuple[str, ...] = (
    "events_below_pass_bar",
    "holdout_incomplete",
    "error_above_bar",
    "baseline_not_beaten",
)
# Why a plug-session result carries no figure (status refused).
SESSION_REFUSALS: tuple[str, ...] = ("model_error", "insufficient_data", "other")
SESSION_REASONS: tuple[str, ...] = DEVICE_REASONS + ("model_error", "insufficient_data")
SECTION_IDS: tuple[str, ...] = ("signatures", "traces", "validation", "window")

REF_PATTERN = r"s[0-9]{3,}"


def _int(
    description: str,
    *,
    nullable: bool = False,
    minimum: int | None = None,
    maximum: int | None = None,
) -> dict[str, Any]:
    spec: dict[str, Any] = {"type": "int", "nullable": nullable, "description": description}
    if minimum is not None:
        spec["min"] = minimum
    if maximum is not None:
        spec["max"] = maximum
    return spec


def _num(description: str, *, nullable: bool = False) -> dict[str, Any]:
    return {"type": "number", "nullable": nullable, "description": description}


def _bool(description: str) -> dict[str, Any]:
    return {"type": "bool", "nullable": False, "description": description}


def _enum(values: tuple[str, ...], description: str, *, nullable: bool = False) -> dict[str, Any]:
    return {
        "type": "string",
        "enum": list(values),
        "nullable": nullable,
        "description": description,
    }


def _ref(name: str, description: str, *, nullable: bool = False) -> dict[str, Any]:
    return {"type": "object", "ref": name, "nullable": nullable, "description": description}


def _list(
    items: dict[str, Any],
    description: str,
    *,
    nullable: bool = False,
    length: int | None = None,
) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "type": "list",
        "items": items,
        "nullable": nullable,
        "description": description,
    }
    if length is not None:
        spec["length"] = length
    return spec


_WATT_ITEM = _int("one watt value, null where the buffer holds no sample", nullable=True)

# The v1 spec. "keys" is the exact key set of each object (no more, no fewer).
SPEC: dict[str, dict[str, Any]] = {
    "Bundle": {
        "description": "The profile bundle: the canonical JSON that is gzipped and shared (schema v1).",
        "keys": {
            "schema_version": {
                **_int("always 1 for this schema", minimum=1),
                "const": SCHEMA_VERSION,
            },
            "signatures": _list(
                _ref("Signature", "one signature"),
                "one entry per Share row: each visible candidate and each confirmed device",
            ),
            "runs": _list(
                _ref("Run", "one run"),
                "up to 25 runs per signature, sorted by value, never by time (D-02)",
            ),
            "validation": _ref(
                "Validation",
                "the latest validation results, or null when there is no report",
                nullable=True,
            ),
            "window": _ref(
                "Window",
                "the optional 28-day power window; null unless the window consent was on at build time",
                nullable=True,
            ),
        },
    },
    "Signature": {
        "description": "One shared signature; carries the structural fingerprint learning matches devices by.",
        "keys": {
            "ref": {
                "type": "string",
                "pattern": REF_PATTERN,
                "nullable": False,
                "description": "'s' plus 3+ digits, assigned by position after sorting targets by (kind, order)",
            },
            "kind": _enum(KINDS, "device (confirmed) or candidate (not yet confirmed)"),
            "detector": _enum(
                DETECTORS,
                "the fingerprint kind: a switched load or a multi-stage program",
            ),
            "category": _enum(
                CATEGORIES, "the appliance category; an unknown input is 'unknown' (D-11)"
            ),
            "category_source": _enum(CATEGORY_SOURCES, "who set the category: the learning LLM or the user"),
            "evidence": _enum(EVIDENCE_STATES, "state of the evidence behind n_runs and the histograms"),
            "n_runs": _int(
                "dismissal-filtered detected run count; captured-only runs are not counted",
                nullable=True,
                minimum=0,
            ),
            "hour_hist": _list(
                _int("runs starting in this local wall-clock hour", minimum=0),
                "24 counts by local hour of the run start; null below 5 runs or when the counts do not sum to n_runs (D-03)",
                nullable=True,
                length=24,
            ),
            "weekday_hist": _list(
                _int("runs starting on this weekday", minimum=0),
                "7 counts by weekday, index 0 = Monday; null under the same rule as hour_hist (D-03)",
                nullable=True,
                length=7,
            ),
            "phase": _enum(PHASES, "the phase carrying the largest median share of the runs", nullable=True),
            "profile": _ref("Profile", "run statistics, or null without evidence", nullable=True),
            "states": _list(
                _ref("State", "one power state"),
                "the fingerprint states; no state name",
            ),
            "session": _ref(
                "Session",
                "program detector only: the compiled session template (stages and terminal fall)",
                nullable=True,
            ),
        },
    },
    "Profile": {
        "description": "Run statistics of a signature (evidence profile).",
        "keys": {
            "step_w": _ref("Pct", "step size in W", nullable=True),
            "dur_s": _ref("Pct", "run duration in s", nullable=True),
            "wh_per_run": _num("median energy per run in Wh", nullable=True),
            "wh_per_day": _num("energy per observed day in Wh", nullable=True),
        },
    },
    "Pct": {
        "description": "10th, 50th and 90th percentile.",
        "keys": {
            "p10": _num("10th percentile"),
            "p50": _num("median"),
            "p90": _num("90th percentile"),
        },
    },
    "Box": {
        "description": "An interval box with its 50th percentile and inclusive bounds.",
        "keys": {
            "lo": _num("lower bound"),
            "p50": _num("50th percentile"),
            "hi": _num("upper bound"),
        },
    },
    "Range": {
        "description": "A share range of one phase.",
        "keys": {
            "lo": _num("lower bound, 2 decimals"),
            "hi": _num("upper bound, 2 decimals"),
        },
    },
    "PhaseShare": {
        "description": (
            "Share of a state's power on each phase, 0..1 fractions at 2 decimals: p5..p95 of the "
            "measured shares (OQ7), from 0.9.0 on widened by a tolerance (0.02, or 4 % of the bound "
            "when larger), rounded outward and clipped to 0..1. A measured share of zero then reads "
            "{lo: 0.0, hi: 0.02}. A range of {lo: 0.0, hi: 0.0} comes only from ranges learned "
            "before 0.9.0 and means no share was measured on that phase or its share is zero; the "
            "two are not distinguishable in v1 (OQ12)."
        ),
        "keys": {
            "l1": _ref("Range", "phase 1 share range"),
            "l2": _ref("Range", "phase 2 share range"),
            "l3": _ref("Range", "phase 3 share range"),
        },
    },
    "State": {
        "description": "One fingerprint state of a signature (no name).",
        "keys": {
            "rise_w": _ref("Box", "power rise at the state's start in W"),
            "fall_w": _ref("Box", "power fall at the state's end in W (negative)"),
            "dur_s": _ref("Box", "state duration in s"),
            "plateau_w": _ref("Box", "plateau power in W"),
            "phase_share": _ref(
                "PhaseShare",
                "per-phase share ranges (OQ7); null without per-phase power or in any other shape",
                nullable=True,
            ),
        },
    },
    "Session": {
        "description": "A program detector's compiled session template.",
        "keys": {
            "energy_wh": _ref("Box", "session energy in Wh"),
            "dur_s": _ref("Box", "session duration in s"),
            "n_segments": _ref("Box", "number of level segments per session"),
            "stages": _list(
                _ref("Stage", "one stage"),
                "the stage template (fingerprint session_stages: level_w and dur_s), or null",
                nullable=True,
            ),
            "terminal_fall_w": _ref(
                "Box",
                "the session's terminal fall box (artefact session.terminal.fall_w), null only when the artefact has none",
                nullable=True,
            ),
        },
    },
    "Stage": {
        "description": "One stage of a program's session template (no exemplars, no stage name).",
        "keys": {
            "level_w": _ref("Box", "stage level in W"),
            "entry_w": _ref("Box", "step into the stage in W"),
            "dur_s": _ref("Box", "stage duration in s"),
            "optional": _bool("true when not every session shows the stage"),
        },
    },
    "Run": {
        "description": "One detected or captured run of a signature.",
        "keys": {
            "sig": {
                "type": "string",
                "pattern": REF_PATTERN,
                "nullable": False,
                "description": "the signature ref this run belongs to",
            },
            "hour": _int(
                "local wall-clock hour of the run start in the install's zone; null when the zone is unusable (D-01)",
                nullable=True,
                minimum=0,
                maximum=23,
            ),
            "dur_s": _num("run duration in s", nullable=True),
            "step_w": _int("step size in W", nullable=True),
            "energy_wh": _num("run energy in Wh", nullable=True),
            "captured": _bool("true for a run recorded from a smart plug capture"),
            "trace": _ref("Trace", "the run's residual power trace, or null", nullable=True),
        },
    },
    "Trace": {
        "description": "A run's residual power, min/max bucketed; offsets are relative to the run start (D-02).",
        "keys": {
            "step_ms": _int("milliseconds per sample step", minimum=1),
            "k": _int("samples per bucket; 1 means raw samples", minimum=1),
            "w": _list(
                _WATT_ITEM,
                "watts in time order; min/max pairs when k > 1; an item is null where a bucket holds no sample",
            ),
        },
    },
    "Validation": {
        "description": "The latest validation report reduced to results and the two baseline figures.",
        "keys": {
            "status": _enum(VALIDATION_STATUSES, "ok, or refused when the validation could not run"),
            "reason": _enum(VALIDATION_REASONS, "why a refused validation did not run", nullable=True),
            "devices": _list(_ref("DeviceResult", "one plug-validated device"), "per-device results"),
            "classes": _list(_ref("ClassResult", "one device class"), "per-class results"),
            "sessions": _list(_ref("SessionResult", "one plug session"), "per plug-session results"),
        },
    },
    "DeviceResult": {
        "description": "A device's validation figures against its plug measurement.",
        "keys": {
            "sig": {
                "type": "string",
                "pattern": REF_PATTERN,
                "nullable": True,
                "description": "the signature ref of this device, or null when it is not in the bundle",
            },
            "class": _enum(VALIDATION_CLASSES, "the derived device class, or null", nullable=True),
            "n_events": _int("events judged", minimum=0),
            "energy_true_wh": _num("measured energy in Wh", nullable=True),
            "energy_est_wh": _num("estimated energy in Wh", nullable=True),
            "energy_error_pct": _num("energy error in percent", nullable=True),
            "nde": _num("normalised disaggregation error, 4 decimals", nullable=True),
            "mae_w": _num("mean absolute error in W", nullable=True),
            "bias_pct": _num("energy bias in percent", nullable=True),
            "baseline_energy_error_pct": _num("naive baseline energy error in percent", nullable=True),
            "baseline_nde": _num("naive baseline nde, 4 decimals", nullable=True),
            "usable_holdout_days": _int("holdout days with usable data", minimum=0),
            "passes": _bool("true when the device clears the pass bar"),
            "reasons": _list(_enum(DEVICE_REASONS, "why the device did not pass"), "failure reasons"),
        },
    },
    "ClassResult": {
        "description": "A device class's validation figures over its peers.",
        "keys": {
            "class": _enum(VALIDATION_CLASSES, "the device class"),
            "peers": _int("devices of the class with a figure", minimum=0),
            "passing": _int("devices of the class that pass", minimum=0),
            "n_events": _int("events judged over all peers", minimum=0),
            "median_error_pct": _num("median energy error in percent", nullable=True),
            "max_error_pct": _num("maximum energy error in percent", nullable=True),
            "median_nde": _num("median nde, 4 decimals", nullable=True),
            "median_mae_w": _num("median mean absolute error in W", nullable=True),
            "median_baseline_nde": _num("median baseline nde, 4 decimals", nullable=True),
            "passes": _bool("true when the class clears the class bar"),
        },
    },
    "SessionResult": {
        "description": "A plug-session validation result.",
        "keys": {
            "sig": {
                "type": "string",
                "pattern": REF_PATTERN,
                "nullable": True,
                "description": "the signature ref of the session's device, or null",
            },
            "status": _enum(VALIDATION_STATUSES, "ok, or refused when the session had no figure"),
            "reason": _enum(SESSION_REFUSALS, "why a refused session has no figure", nullable=True),
            "energy_error_pct": _num("energy error in percent", nullable=True),
            "nde": _num("normalised disaggregation error, 4 decimals", nullable=True),
            "mae_w": _num("mean absolute error in W", nullable=True),
            "n_events": _int("events judged", minimum=0),
            "usable_holdout_days": _int("holdout days with usable data", nullable=True, minimum=0),
            "passes": _bool("true when the session clears the device bar"),
            "reasons": _list(_enum(SESSION_REASONS, "why the session did not pass"), "failure reasons"),
        },
    },
    "Window": {
        "description": "The optional 28-day gross and residual power window (D-04).",
        "keys": {
            "step_s": _int(
                "seconds per step: whole grid steps of at least 300, so it varies with the install's grid "
                "(315 at a 45 s grid); a receiver treats it as data, never as the constant 300",
                minimum=WINDOW_MIN_STEP_S,
            ),
            "gross_w": _list(
                _WATT_ITEM,
                "gross power in W; index i is i * step_s after the window start; an item is null for a gap",
            ),
            "residual_w": _list(
                _WATT_ITEM,
                "unexplained power in W, same indexing and length as gross_w",
            ),
        },
    },
}

_REF_RE = re.compile(REF_PATTERN)

JSON_SCHEMA_DIALECT = "https://json-schema.org/draft/2020-12/schema"
JSON_SCHEMA_ID = "powerguesser-profile-bundle-v1"
_JSON_TYPES = {
    "int": "integer",
    "number": "number",
    "bool": "boolean",
    "string": "string",
    "list": "array",
}
# What a JSON Schema cannot say; stated in the published schema's description.
_CROSS_REFERENCE_NOTE = (
    " Not expressible in JSON Schema and required of every bundle: signature refs are unique, "
    "every runs[].sig and every validation sig names a signature ref, and window.gross_w and "
    "window.residual_w have equal length."
)


def _json_node(spec: Mapping[str, Any]) -> dict[str, Any]:
    """One spec key as a JSON Schema node (a $ref into $defs for an object)."""
    nullable = bool(spec.get("nullable"))
    kind = spec["type"]
    node: dict[str, Any] = {"description": spec["description"]}
    if kind == "object":
        ref = {"$ref": f"#/$defs/{spec['ref']}"}
        if nullable:
            node["anyOf"] = [ref, {"type": "null"}]
        else:
            node.update(ref)
        return node
    name = _JSON_TYPES[kind]
    node["type"] = [name, "null"] if nullable else name
    if "const" in spec:
        node["const"] = spec["const"]
    if kind == "int":
        if "min" in spec:
            node["minimum"] = spec["min"]
        if "max" in spec:
            node["maximum"] = spec["max"]
    elif kind == "string":
        if "enum" in spec:
            node["enum"] = [*spec["enum"], None] if nullable else list(spec["enum"])
        if "pattern" in spec:
            node["pattern"] = f"^{spec['pattern']}$"
    elif kind == "list":
        node["items"] = _json_node(spec["items"])
        if "length" in spec:
            node["minItems"] = spec["length"]
            node["maxItems"] = spec["length"]
    return node


def _json_object(name: str) -> dict[str, Any]:
    keys = SPEC[name]["keys"]
    return {
        "type": "object",
        "description": SPEC[name]["description"],
        "properties": {key: _json_node(spec) for key, spec in keys.items()},
        "required": list(keys),
        "additionalProperties": False,
    }


def to_json_schema() -> dict[str, Any]:
    """The published JSON Schema (draft 2020-12) of bundle schema v1, generated from SPEC.

    Every object lists all its keys as ``required`` and sets
    ``additionalProperties`` to false, so a bundle can never carry a field the
    schema does not name. There is no second hand-written schema: this is the
    only source of ``docs/bundle-schema-v1.json`` (a golden test pins the file
    to this function's output). The Bundle object is the root; every other
    object lives under ``$defs``.
    """
    root = _json_object("Bundle")
    root["description"] = SPEC["Bundle"]["description"] + _CROSS_REFERENCE_NOTE
    root["$schema"] = JSON_SCHEMA_DIALECT
    root["$id"] = JSON_SCHEMA_ID
    root["title"] = "PowerGuesser profile bundle, schema v1"
    root["$defs"] = {name: _json_object(name) for name in SPEC if name != "Bundle"}
    return root


def _finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _check(value: object, spec: Mapping[str, Any], path: str, errors: list[str]) -> None:
    """Check one value against its spec; append every violation to errors."""
    if value is None:
        if not spec.get("nullable"):
            errors.append(f"{path}: null is not allowed")
        return
    kind = spec["type"]
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: expected an int")
        elif "min" in spec and value < spec["min"]:
            errors.append(f"{path}: {value} is below the minimum {spec['min']}")
        elif "max" in spec and value > spec["max"]:
            errors.append(f"{path}: {value} is above the maximum {spec['max']}")
    elif kind == "number":
        if not _finite_number(value):
            errors.append(f"{path}: expected a finite number")
    elif kind == "bool":
        if not isinstance(value, bool):
            errors.append(f"{path}: expected a bool")
    elif kind == "string":
        if not isinstance(value, str):
            errors.append(f"{path}: expected a string")
        elif "enum" in spec and value not in spec["enum"]:
            errors.append(f"{path}: {value!r} is not one of the allowed values")
        elif "pattern" in spec and re.fullmatch(spec["pattern"], value) is None:
            errors.append(f"{path}: {value!r} does not match the pattern")
    elif kind == "list":
        if not isinstance(value, list):
            errors.append(f"{path}: expected a list")
            return
        if "length" in spec and len(value) != spec["length"]:
            errors.append(f"{path}: expected {spec['length']} items, got {len(value)}")
        for index, item in enumerate(value):
            _check(item, spec["items"], f"{path}[{index}]", errors)
    elif kind == "object":
        _check_object(value, spec["ref"], path, errors)
    else:  # a spec bug, reported rather than raised
        errors.append(f"{path}: unknown spec type {kind!r}")


def _check_object(value: object, name: str, path: str, errors: list[str]) -> None:
    keys = SPEC[name]["keys"]
    if not isinstance(value, dict):
        errors.append(f"{path}: expected an object")
        return
    for key in value:
        if key not in keys:
            errors.append(f"{path}.{key}: unknown key")
    for key, spec in keys.items():
        if key not in value:
            errors.append(f"{path}.{key}: missing key")
        else:
            _check(value[key], spec, f"{path}.{key}", errors)


def validate_bundle(obj: object) -> list[str]:
    """Return every violation of schema v1 in ``obj`` (empty list = valid).

    Checks the exact key set of every object, types, enums, nullability, list
    lengths (hour_hist 24, weekday_hist 7), the ref pattern, that every run
    names an existing signature ref and that the window series are equal in
    length. Never raises, whatever ``obj`` is.
    """
    errors: list[str] = []
    try:
        _check_object(obj, "Bundle", "bundle", errors)
        if isinstance(obj, dict):
            if obj.get("schema_version") != SCHEMA_VERSION:
                errors.append(
                    f"bundle.schema_version: expected {SCHEMA_VERSION}, got {obj.get('schema_version')!r}"
                )
            _check_cross_references(obj, errors)
    except Exception as exc:  # noqa: BLE001 - a validator must never raise
        errors.append(f"bundle: validator failed ({type(exc).__name__})")
    return errors


def _check_cross_references(obj: Mapping[str, Any], errors: list[str]) -> None:
    refs: set[str] = set()
    signatures = obj.get("signatures")
    if isinstance(signatures, list):
        for index, sig in enumerate(signatures):
            ref = sig.get("ref") if isinstance(sig, dict) else None
            if isinstance(ref, str) and _REF_RE.fullmatch(ref):
                if ref in refs:
                    errors.append(f"bundle.signatures[{index}].ref: duplicate {ref!r}")
                refs.add(ref)
    runs = obj.get("runs")
    if isinstance(runs, list):
        for index, run in enumerate(runs):
            sig = run.get("sig") if isinstance(run, dict) else None
            if isinstance(sig, str) and sig not in refs:
                errors.append(f"bundle.runs[{index}].sig: {sig!r} names no signature")
    validation = obj.get("validation")
    if isinstance(validation, dict):
        for section in ("devices", "sessions"):
            items = validation.get(section)
            if not isinstance(items, list):
                continue
            for index, item in enumerate(items):
                sig = item.get("sig") if isinstance(item, dict) else None
                if isinstance(sig, str) and sig not in refs:
                    errors.append(
                        f"bundle.validation.{section}[{index}].sig: {sig!r} names no signature"
                    )
    window = obj.get("window")
    if isinstance(window, dict):
        gross, residual = window.get("gross_w"), window.get("residual_w")
        if isinstance(gross, list) and isinstance(residual, list) and len(gross) != len(residual):
            errors.append("bundle.window: gross_w and residual_w differ in length")
