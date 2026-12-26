"""Engine tests for the capture preview fit percentile branch (D-02, CAP-09).

Plan 08-05 Task 1: with fewer than ``MIN_TRAIN_EPISODES`` clean examples the
preview boxes are the D-02 tolerance boxes spanning the examples; from three
clean examples on they are ``compile.fit_state_boxes`` over the examples
(provenance fit ``"percentile"``); a contaminated example never teaches.
"""

import json

import numpy as np
import pytest

from custom_components.powerguesser.engine.capture import preview
from custom_components.powerguesser.engine.learning import compile as compile_mod
from custom_components.powerguesser.engine.learning.evidence import (
    EVIDENCE_VERSION,
    MIN_RHYTHM_RUNS,
)


def _example(
    capture_id: str,
    *,
    rise: float,
    fall: float,
    plateau: float,
    dur: float,
    verdict: str = "clean",
    threshold: float = 120.0,
    grid: float = 30.0,
) -> dict:
    return {
        "capture_id": capture_id,
        "result": {
            "verdict": verdict,
            "step_w": rise,
            "fall_w": fall,
            "plateau_w": plateau,
            "dur_s": dur,
            "threshold_w": threshold,
            "grid_s": grid,
        },
    }


def _three_examples() -> list[dict]:
    return [
        _example("c1", rise=2000.0, fall=-2000.0, plateau=1980.0, dur=180.0),
        _example("c2", rise=2100.0, fall=-2080.0, plateau=2050.0, dur=120.0),
        _example("c3", rise=1950.0, fall=-1960.0, plateau=1940.0, dur=210.0),
    ]


def _expected_state(examples: list[dict]) -> dict:
    """Build the same rows fit_state_boxes sees, from the example result blocks."""
    rises = np.array([e["result"]["step_w"] for e in examples], dtype=np.float64)
    falls = np.array([e["result"]["fall_w"] for e in examples], dtype=np.float64)
    durs = np.array([e["result"]["dur_s"] for e in examples], dtype=np.float64)
    plats = np.array([e["result"]["plateau_w"] for e in examples], dtype=np.float64)
    nan = np.full(len(examples), np.nan, dtype=np.float64)
    table = {
        "rise_w": rises,
        "fall_w": falls,
        "dur_s": durs,
        "plateau_w": plats,
        "l1_share": nan,
        "l2_share": nan,
        "l3_share": nan,
    }
    return compile_mod.fit_state_boxes(
        table, np.arange(len(examples)), 120.0, name="on"
    ).to_dict()


def test_fit_preview_switches_to_percentile_at_three_clean() -> None:
    """1-2 clean examples use tolerance boxes; 3 clean use fit_state_boxes (percentile)."""
    examples = _three_examples()

    for n in (1, 2):
        art = preview.fit_preview("cap_x", "Kettle", examples[:n])
        assert art is not None
        assert art["provenance"]["fit"] == "tolerance"
        state = art["states"][0]
        rise_vals = [e["result"]["step_w"] for e in examples[:n]]
        assert state["rise_w"]["lo"] <= min(rise_vals)
        assert state["rise_w"]["hi"] >= max(rise_vals)

    art = preview.fit_preview("cap_x", "Kettle", examples)
    assert art is not None
    assert art["provenance"]["fit"] == "percentile"
    assert art["states"][0] == _expected_state(examples)

    # A contaminated example is stored but never teaches: the boxes do not move.
    contaminated = _example(
        "c4",
        rise=9000.0,
        fall=-9000.0,
        plateau=9000.0,
        dur=600.0,
        verdict="contaminated",
    )
    art2 = preview.fit_preview("cap_x", "Kettle", [*examples, contaminated])
    assert art2 is not None
    assert art2["provenance"]["fit"] == "percentile"
    assert art2["states"][0] == _expected_state(examples)
    assert art2["scores"]["n_examples"] == 3
    assert "c4" not in art2["provenance"]["capture_ids"]


def test_fit_preview_drops_corrupt_clean_examples() -> None:
    """A corrupt clean record is dropped, never crashes or NaN-poisons the fit (WR-02)."""
    good = _three_examples()

    # Tolerance branch: a missing step_w raised KeyError before the guard.
    missing = _example("bad-missing", rise=0.0, fall=0.0, plateau=0.0, dur=0.0)
    del missing["result"]["step_w"]
    art = preview.fit_preview("cap_x", "Kettle", [good[0], missing])
    assert art is not None
    assert art["provenance"]["fit"] == "tolerance"
    assert art["provenance"]["capture_ids"] == ["c1"]

    # A non-numeric value raised TypeError/ValueError before the guard.
    non_numeric = _example("bad-str", rise=0.0, fall=-2000.0, plateau=1980.0, dur=180.0)
    non_numeric["result"]["step_w"] = "abc"
    art = preview.fit_preview("cap_x", "Kettle", [good[0], non_numeric])
    assert art is not None
    assert art["provenance"]["capture_ids"] == ["c1"]

    # Percentile branch: one NaN row turned the whole state's boxes NaN before
    # the guard; the corrupt example is dropped and the boxes match the clean set.
    nan_row = _example("bad-nan", rise=float("nan"), fall=-2000.0, plateau=1980.0, dur=180.0)
    art = preview.fit_preview("cap_x", "Kettle", [*good, nan_row])
    assert art is not None
    assert art["provenance"]["fit"] == "percentile"
    assert art["states"][0] == _expected_state(good)
    assert art["scores"]["n_examples"] == 3
    assert "bad-nan" not in art["provenance"]["capture_ids"]

    # No usable clean example remains -> None, never a raise.
    assert preview.fit_preview("cap_x", "Kettle", [missing, nan_row]) is None


# ---------------------------------------------------------------------------
# D-27: the preview takes phase shares only from whole-step captures
# ---------------------------------------------------------------------------

_PHASES = ("l1", "l2", "l3")
# Two clearly different common shares, so a range fitted from the wrong group
# cannot pass for the right one, whatever the phase margin is.
_WHOLE_SHARES = (0.7, 0.2, 0.1)
_OLD_SHARES = (0.1, 0.2, 0.7)


def _with_shares(
    example: dict, shares: tuple[float, float, float], *, basis: str | None
) -> dict:
    """The example with a features block holding the three shares.

    Captures stored before 0.9.0 carry no ``share_basis`` key at all.
    """
    features = {f"{ph}_share": share for ph, share in zip(_PHASES, shares)}
    if basis is not None:
        features["share_basis"] = basis
    return {**example, "features": features}


def _five_examples(prefix: str) -> list[dict]:
    return [
        _example(
            f"{prefix}{i}",
            rise=2000.0 + 10.0 * i,
            fall=-2000.0 - 10.0 * i,
            plateau=1980.0 + 10.0 * i,
            dur=150.0 + 10.0 * i,
        )
        for i in range(5)
    ]


def _preview_state(examples: list[dict]) -> dict:
    art = preview.fit_preview("cap_x", "Kettle", examples)
    assert art is not None
    return art["states"][0]


def test_preview_ignores_shares_of_captures_without_a_basis() -> None:
    """Five pre-0.9.0 captures give no phase range; their other boxes still fit."""
    bare = _five_examples("o")
    old = [_with_shares(e, _OLD_SHARES, basis=None) for e in bare]

    state = _preview_state(old)

    assert state["phase_share"] is None
    assert "share_basis" not in state
    unshared = _preview_state(bare)
    for box in ("rise_w", "fall_w", "dur_s", "plateau_w"):
        assert state[box] == unshared[box]


def test_preview_whole_captures_still_give_a_phase_range() -> None:
    """Five whole-step captures give a stamped range holding their common share."""
    whole = [
        _with_shares(e, _WHOLE_SHARES, basis="whole") for e in _five_examples("w")
    ]

    state = _preview_state(whole)

    assert state["share_basis"] == "whole"
    for ph, share in zip(_PHASES, _WHOLE_SHARES):
        lo, hi = state["phase_share"][ph]
        assert lo <= share <= hi


def test_preview_mixed_captures_fit_phase_range_from_whole_ones_only() -> None:
    """Old captures never move the range nor count towards the 5-run minimum."""
    whole = [
        _with_shares(e, _WHOLE_SHARES, basis="whole") for e in _five_examples("w")
    ]
    old = [_with_shares(e, _OLD_SHARES, basis=None) for e in _five_examples("o")]
    expected = _preview_state(whole)["phase_share"]
    interleaved = [e for pair in zip(old, whole) for e in pair]

    for mixed in ([*whole, *old], interleaved):
        state = _preview_state(mixed)
        assert state["share_basis"] == "whole"
        assert state["phase_share"] == expected

    # Four whole-step captures are one short, however many old ones join them.
    short = _preview_state([*whole[:4], *old])
    assert short["phase_share"] is None
    assert "share_basis" not in short


# ---------------------------------------------------------------------------
# EVID-05: capture_evidence for a preview's own runs
# ---------------------------------------------------------------------------


def _pair_example(
    capture_id: str,
    rise_ms: int,
    *,
    step_w: float = 2000.0,
    fall_w: float = -2000.0,
    plateau_w: float = 1980.0,
    dur_s: float = 180.0,
    energy_wh: float = 99.0,
    grid_s: float = 30.0,
    hour: int = 7,
    dow: int = 0,
) -> dict:
    return {
        "capture_id": capture_id,
        "result": {
            "verdict": "clean",
            "rise_ms": rise_ms,
            "fall_ms": rise_ms + int(dur_s * 1000),
            "step_w": step_w,
            "fall_w": fall_w,
            "plateau_w": plateau_w,
            "dur_s": dur_s,
            "energy_wh": energy_wh,
            "grid_s": grid_s,
            "threshold_w": 120.0,
        },
        "features": {
            "rise_w": step_w,
            "fall_w": fall_w,
            "dur_s": dur_s,
            "plateau_w": plateau_w,
            "energy_wh": energy_wh,
            "hour": hour,
            "dow": dow,
            "l1_share": None,
            "l2_share": None,
            "l3_share": None,
        },
    }


def test_capture_evidence_shape() -> None:
    """Three captured runs give a v2 capture-sourced block, newest first, all captured."""
    base = 1_700_000_000_000
    examples = [
        _pair_example("c1", base),
        _pair_example("c2", base + 30_000),
        _pair_example("c3", base + 90_000),
    ]
    ev = preview.capture_evidence(
        examples, tz_name="UTC", now_iso="2026-11-24T10:00:00+00:00"
    )
    assert ev is not None
    assert ev["v"] == EVIDENCE_VERSION
    assert ev["source"] == "capture"
    assert ev["n_runs"] == 3
    starts = [occ["start_ms"] for occ in ev["occurrences"]]
    assert starts == sorted(starts, reverse=True)
    assert all(occ["captured"] is True for occ in ev["occurrences"])
    assert all(occ["detected"] is True for occ in ev["occurrences"])
    # Rhythm is suppressed below MIN_RHYTHM_RUNS (5).
    assert ev["rhythm"] is None
    assert MIN_RHYTHM_RUNS == 5
    assert ev["n_captured"] == 3
    assert ev["profile"]["step_w"]["p50"] == pytest.approx(2000.0, abs=1.0)
    # Plan 11-02 (D-08): the capture block carries heat in the given zone.
    assert ev["heat"] is not None and ev["heat"]["tz"] == "UTC"
    assert sum(sum(row) for row in ev["heat"]["counts"]) == ev["n_runs"] == 3
    assert json.loads(json.dumps(ev)) == ev

    # No example with a pair -> None.
    no_pair = [{"capture_id": "n", "result": {"verdict": "none", "rise_ms": None}}]
    assert preview.capture_evidence(no_pair, tz_name="UTC", now_iso="x") is None


def test_capture_evidence_unknown_zone_keeps_utc_rhythm_without_heat() -> None:
    """An unknown zone gives heat None but keeps the UTC-midnight rhythm bounds."""
    base = 1_700_000_000_000
    examples = [_pair_example("c1", base), _pair_example("c2", base + 86_400_000)]
    good = preview.capture_evidence(
        examples, tz_name="Europe/Berlin", now_iso="2026-11-24T10:00:00+00:00"
    )
    bad = preview.capture_evidence(
        examples, tz_name="No/Such_Zone", now_iso="2026-11-24T10:00:00+00:00"
    )
    assert good is not None and bad is not None
    assert good["heat"] is not None and good["heat"]["tz"] == "Europe/Berlin"
    assert bad["heat"] is None
    # _local_midnights falls back to UTC for an unknown zone, exactly as before.
    utc = preview.capture_evidence(
        examples, tz_name="UTC", now_iso="2026-11-24T10:00:00+00:00"
    )
    assert utc is not None
    assert bad["window"] == utc["window"]
