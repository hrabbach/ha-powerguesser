"""Phase-share parity between learning and the live detector (DET-05, D-10, D-01).

The no-phase snapshot (``test_no_phase_output_unchanged``) was recorded at HEAD
before any engine edit of plan 26-03: on an install without phase data the
detector's output must stay bit-identical across the ring reorder and the
span-aware phase read (DET-05 / D-16).

The remaining tests feed the same rows through the learning path
(``detect_edges_spanned`` -> ``pair_switched`` -> ``compute_features``) and the
live path (``OnlineDetector``) and require identical phase shares for merged,
single and held edges, the legacy first-difference read for unstamped states and
the whole-step read for states stamped ``share_basis: "whole"``.
"""

import copy

import numpy as np
import pytest
from syrupy.extensions.amber import AmberSnapshotExtension

from custom_components.powerguesser.engine.detect.online import (
    DeviceModel,
    OnlineDetector,
)
from custom_components.powerguesser.engine.detect.stream import StreamEdges
from custom_components.powerguesser.engine.intervals import EventType
from custom_components.powerguesser.engine.learning.artefact import (
    SignatureArtefact,
)
from custom_components.powerguesser.engine.learning.episodes import (
    LEGACY_PHASE_READ,
    MERGE_SAMPLES,
    compute_features,
    detect_edges,
    detect_edges_spanned,
    pair_switched,
    phase_shares,
    suppress_alignment_artefacts_spanned,
)
from tests.fixtures.detect_traces import random_series, switched_artefact

GRID_S = 30
THRESHOLD = 120.0
WHOLE_SHARES = {"l1": (0.6, 0.72), "l2": (0.0, 0.05), "l3": (0.28, 0.4)}
FIRST_SHARES = {"l1": (0.9, 1.0), "l2": (0.0, 0.05), "l3": (0.0, 0.05)}


@pytest.fixture
def snapshot(snapshot):
    return snapshot.use_extension(AmberSnapshotExtension)


def _no_phase_models() -> list[DeviceModel]:
    specs = [
        ("kettle", (1900.0, 2000.0, 2100.0), (120.0, 180.0, 300.0)),
        ("heater", (700.0, 800.0, 900.0), (300.0, 600.0, 3600.0)),
    ]
    return [
        DeviceModel.from_artefact(
            sig,
            switched_artefact(
                sig,
                rise=box,
                fall=(-box[2], -box[1], -box[0]),
                dur=dur,
                plateau=box,
            ),
        )
        for sig, box, dur in specs
    ]


def _drive_no_phase(seed: int, n: int = 80) -> list[tuple]:
    """Project device power, energy deltas, ON set and counters per step."""
    r = random_series(seed, n=n)
    det = OnlineDetector(
        _no_phase_models(),
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
        suppress_alignment=True,
    )
    steps = []
    for i in range(len(r)):
        res = det.step(float(i) * GRID_S, float(r[i]))
        steps.append(
            (
                round(res.grid_ts, 3),
                sorted((k, round(v, 3)) for k, v in res.device_w.items()),
                sorted(res.on),
                sorted(res.unknown),
                sorted((k, round(v, 6)) for k, v in res.energy_wh_delta.items()),
                res.unattributed_total,
                res.forced_off,
                res.overlap_refused,
                res.joint_attributed,
                sum(res.unverified_episodes.values()),
                round(res.estimated_w, 3),
            )
        )
    det.flush()
    return steps


def test_no_phase_output_unchanged(snapshot) -> None:
    """No phase data: the detector output is bit-identical to the HEAD snapshot."""
    projection = {f"seed_{seed}": _drive_no_phase(seed) for seed in (11, 23)}
    snapshot.assert_match(projection)


# -- shared function and span helpers ---------------------------------------


def test_phase_shares_unit() -> None:
    """phase_shares: None skips the check; else three shares summing to 1."""
    assert phase_shares(None, (1.0, 2.0, 3.0)) is None
    assert phase_shares((1.0, 2.0, 3.0), None) is None
    assert phase_shares((5.0, 6.0, 7.0), (5.0, 6.0, 7.0)) is None
    shares = phase_shares((0.0, 0.0, 0.0), (2000.0, 0.0, 1000.0))
    assert shares == pytest.approx((2.0 / 3.0, 0.0, 1.0 / 3.0), abs=1e-12)
    assert shares is not None and sum(shares) == pytest.approx(1.0, abs=1e-12)
    # Sign changes are absolute shares.
    assert phase_shares((100.0, 0.0, 50.0), (2100.0, 0.0, 1050.0)) == pytest.approx(
        (2.0 / 3.0, 0.0, 1.0 / 3.0), abs=1e-12
    )
    # NaN readings leave the check skipped (None), as both sides did before.
    assert phase_shares((0.0, 0.0, 0.0), (float("nan"), 1.0, 2.0)) is None


def test_edges_carry_span_and_merge_samples_is_used() -> None:
    """Merged edges carry span MERGE_SAMPLES; single edges span 1; detection unchanged."""
    assert MERGE_SAMPLES == 2
    r = np.array([250.0, 1150.0, 2250.0, 2250.0], dtype=np.float64)
    idx, delta, span = detect_edges_spanned(r, THRESHOLD)
    assert idx.tolist() == [0]
    assert delta.tolist() == [2000.0]
    assert span.tolist() == [MERGE_SAMPLES]
    idx2, delta2 = detect_edges(r, THRESHOLD)
    assert idx2.tolist() == idx.tolist() and delta2.tolist() == delta.tolist()

    single = np.array([250.0, 2250.0, 2250.0], dtype=np.float64)
    idx_s, delta_s, span_s = detect_edges_spanned(single, THRESHOLD)
    assert idx_s.tolist() == [0] and delta_s.tolist() == [2000.0]
    assert span_s.tolist() == [1]

    stream = StreamEdges(THRESHOLD, suppress_alignment=True)
    out = []
    for v in r:
        out.extend(stream.push(float(v)))
    out.extend(stream.flush())
    assert [(e.index, e.delta_w, e.span) for e in out] == [(0, 2000.0, MERGE_SAMPLES)]

    stream_single = StreamEdges(THRESHOLD, suppress_alignment=True)
    out_single = []
    for v in single:
        out_single.extend(stream_single.push(float(v)))
    out_single.extend(stream_single.flush())
    assert [(e.index, e.delta_w, e.span) for e in out_single] == [(0, 2000.0, 1)]


# -- parity: learning and live read the same shared function ----------------


def _stamped_artefact(
    sig_id: str,
    *,
    share_basis: str | None,
    phase_share=None,
    rise=(1900.0, 2000.0, 2100.0),
    fall=(-2100.0, -2000.0, -1900.0),
    dur=(300.0, 600.0, 900.0),
    plateau=(1900.0, 2000.0, 2100.0),
) -> dict:
    arte = switched_artefact(
        sig_id,
        rise=rise,
        fall=fall,
        dur=dur,
        plateau=plateau,
        phase_share=phase_share,
    )
    if share_basis is not None:
        arte["states"][0]["share_basis"] = share_basis
    return arte


def _merged_staggered_trace():
    """Merged rise at index 10 (+900, +1100); L3 starts one reading later."""
    n = 40
    base = 250.0
    r = np.full(n, base, dtype=np.float64)
    r[11] = base + 900.0
    r[12:30] = base + 2000.0
    l1 = np.full(n, 100.0, dtype=np.float64)
    l2 = np.zeros(n, dtype=np.float64)
    l3 = np.full(n, 50.0, dtype=np.float64)
    l1[11:] = 2100.0
    l3[12:] = 1050.0
    return r, {"l1": l1, "l2": l2, "l3": l3}


def _single_edge_trace():
    """Single-diff rise at index 10 (+2000); both phases jump on the same reading."""
    n = 40
    base = 250.0
    r = np.full(n, base, dtype=np.float64)
    r[11:25] = base + 2000.0
    l1 = np.full(n, 100.0, dtype=np.float64)
    l2 = np.zeros(n, dtype=np.float64)
    l3 = np.full(n, 50.0, dtype=np.float64)
    l1[11:] = 2100.0
    l3[11:] = 1050.0
    return r, {"l1": l1, "l2": l2, "l3": l3}


def _learn_table(r, phases, *, threshold=THRESHOLD):
    idx, delta, span = detect_edges_spanned(r, threshold)
    idx, delta, span = suppress_alignment_artefacts_spanned(
        idx, delta, span, enabled_event_types=[EventType.STEP]
    )
    table = pair_switched(r, idx, delta, float(GRID_S), spans=span)
    feat = compute_features(
        table,
        t0_ms=0,
        step_ms=GRID_S * 1000,
        day_bounds_ms=[0, 86_400_000],
        first_weekday=0,
        phases=phases,
    )
    return idx, delta, span, feat


def _drive_phases(det: OnlineDetector, r, phases, *, upto: int | None = None):
    l1, l2, l3 = phases["l1"], phases["l2"], phases["l3"]
    end = len(r) if upto is None else upto
    return [
        det.step(
            float(i) * GRID_S,
            float(r[i]),
            (float(l1[i]), float(l2[i]), float(l3[i])),
        )
        for i in range(end)
    ]


def test_merged_edge_third_phase_one_reading_later_parity() -> None:
    """Learning and a stamped live state read identical whole-step shares."""
    r, phases = _merged_staggered_trace()
    idx, _delta, span, feat = _learn_table(r, phases)
    assert 10 in idx.tolist()
    assert int(feat["rise_span"][0]) == 2
    assert int(feat["start_i"][0]) == 10
    whole = (
        float(feat["l1_share"][0]),
        float(feat["l2_share"][0]),
        float(feat["l3_share"][0]),
    )
    first = (
        float(feat["l1_share_first"][0]),
        float(feat["l2_share_first"][0]),
        float(feat["l3_share_first"][0]),
    )
    assert whole == pytest.approx((2.0 / 3.0, 0.0, 1.0 / 3.0), abs=1e-9)
    assert first == pytest.approx((1.0, 0.0, 0.0), abs=1e-9)

    # Live whole-step state: same shares at edge.index + edge.span.
    stamp_whole = _stamped_artefact(
        "dev", share_basis="whole", phase_share=WHOLE_SHARES
    )
    det = OnlineDetector(
        [DeviceModel.from_artefact("dev", stamp_whole)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    results = _drive_phases(det, r, phases, upto=14)
    assert any("dev" in res.on for res in results)
    rt = det._runtimes["dev"]
    assert rt.rise_shares_whole == pytest.approx(whole, abs=1e-9)
    assert rt.rise_shares == pytest.approx(first, abs=1e-9)
    for i in range(14, len(r)):
        det.step(float(i) * GRID_S, float(r[i]), (phases["l1"][i], phases["l2"][i], phases["l3"][i]))
    det.flush()
    eps = det.drain_episodes().get("dev", [])
    assert len(eps) == 1
    assert eps[0].start_i == 10 and eps[0].end_i == 29

    # The same state whose range holds only the first-diff shares is refused:
    # the whole-step read is genuinely the reading used.
    only_first = _stamped_artefact(
        "first", share_basis="whole", phase_share=FIRST_SHARES
    )
    det_first = OnlineDetector(
        [DeviceModel.from_artefact("first", only_first)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    results_first = _drive_phases(det_first, r, phases)
    assert all("first" not in res.on for res in results_first)


def test_single_edge_shares_equal_first_difference() -> None:
    """A single-sample edge reads the same shares whole-step and first-diff."""
    r, phases = _single_edge_trace()
    idx, _delta, span, feat = _learn_table(r, phases)
    assert int(span[idx.tolist().index(10)]) == 1
    assert int(feat["rise_span"][0]) == 1
    whole = [float(feat[k][0]) for k in ("l1_share", "l2_share", "l3_share")]
    first = [float(feat[k][0]) for k in ("l1_share_first", "l2_share_first", "l3_share_first")]
    assert whole == pytest.approx([2.0 / 3.0, 0.0, 1.0 / 3.0], abs=1e-9)
    assert first == whole

    stamp_whole = _stamped_artefact("dev", share_basis="whole", phase_share=WHOLE_SHARES)
    det = OnlineDetector(
        [DeviceModel.from_artefact("dev", stamp_whole)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    results = _drive_phases(det, r, phases, upto=14)
    assert any("dev" in res.on for res in results)
    rt = det._runtimes["dev"]
    assert rt.rise_shares_whole == pytest.approx(tuple(whole), abs=1e-9)
    assert rt.rise_shares == pytest.approx(tuple(whole), abs=1e-9)
    for i in range(14, len(r)):
        det.step(float(i) * GRID_S, float(r[i]), (phases["l1"][i], phases["l2"][i], phases["l3"][i]))
    det.flush()
    eps = det.drain_episodes().get("dev", [])
    assert len(eps) == 1
    assert eps[0].start_i == 10 and eps[0].end_i == 24


def test_unstamped_state_keeps_first_difference_read() -> None:
    """Unstamped states keep the 0.8.0 first-difference read; 'either' relaxes it."""
    r, phases = _merged_staggered_trace()

    legacy_first = _stamped_artefact(
        "legacy", share_basis=None, phase_share=FIRST_SHARES
    )
    det = OnlineDetector(
        [DeviceModel.from_artefact("legacy", legacy_first)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    results = _drive_phases(det, r, phases)
    assert any("legacy" in res.on for res in results)
    det.flush()
    assert len(det.drain_episodes().get("legacy", [])) == 1

    legacy_whole = _stamped_artefact(
        "legacy", share_basis=None, phase_share=WHOLE_SHARES
    )
    # An explicit "first" reading refuses the whole-only range (the 0.8.0 read).
    det_first = OnlineDetector(
        [DeviceModel.from_artefact("legacy", legacy_whole)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
        legacy_phase_read="first",
    )
    results_first = _drive_phases(det_first, r, phases)
    assert all("legacy" not in res.on for res in results_first)

    # D-02 option (c): accept either reading for an unstamped state.
    det_either = OnlineDetector(
        [DeviceModel.from_artefact("legacy", legacy_whole)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
        legacy_phase_read="either",
    )
    results_either = _drive_phases(det_either, r, phases)
    assert any("legacy" in res.on for res in results_either)
    det_either.flush()
    assert len(det_either.drain_episodes().get("legacy", [])) == 1

    # D-02 chose (c): the shipped default is "either", so a default detector
    # now reads the whole-only range too.
    assert LEGACY_PHASE_READ == "either"
    det_default = OnlineDetector(
        [DeviceModel.from_artefact("legacy", legacy_whole)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    assert det_default._legacy_phase_read == "either"
    results_default = _drive_phases(det_default, r, phases)
    assert any("legacy" in res.on for res in results_default)

    # Validation rejects anything besides the two readings.
    det_bad = OnlineDetector(
        [DeviceModel.from_artefact("legacy", legacy_first)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    assert det_bad._legacy_phase_read == LEGACY_PHASE_READ
    with pytest.raises(ValueError):
        OnlineDetector(
            [DeviceModel.from_artefact("legacy", legacy_first)],
            grid_s=GRID_S,
            threshold_w=THRESHOLD,
            legacy_phase_read="third",
        )


def test_shipped_legacy_phase_read_is_either() -> None:
    """D-02: the shipped legacy reading is 'either' (all four conditions held)."""
    assert LEGACY_PHASE_READ == "either"
    arte = _stamped_artefact("legacy", share_basis=None, phase_share=WHOLE_SHARES)
    det = OnlineDetector(
        [DeviceModel.from_artefact("legacy", arte)],
        grid_s=GRID_S,
        threshold_w=THRESHOLD,
    )
    assert det._legacy_phase_read == "either"


def test_state_share_basis_serialization_and_corrupt_value() -> None:
    """share_basis is omitted when None (legacy byte-identical); only 'whole' is whole-step."""
    arte = switched_artefact("legacy", phase_share=FIRST_SHARES)
    legacy = SignatureArtefact.from_dict(arte)
    assert legacy.states[0].share_basis is None
    assert "share_basis" not in legacy.states[0].to_dict()
    assert legacy.to_dict() == arte

    stamped_d = copy.deepcopy(arte)
    stamped_d["states"][0]["share_basis"] = "whole"
    stamped = SignatureArtefact.from_dict(stamped_d)
    assert stamped.states[0].share_basis == "whole"
    assert stamped.states[0].to_dict()["share_basis"] == "whole"
    assert stamped.fingerprint() == legacy.fingerprint()

    corrupt_d = copy.deepcopy(arte)
    corrupt_d["states"][0]["share_basis"] = "something-else"
    corrupt = DeviceModel.from_artefact("legacy", corrupt_d)
    assert corrupt.states[0].whole_step is False
    whole_model = DeviceModel.from_artefact("legacy", stamped_d)
    assert whole_model.states[0].whole_step is True

    # Unknown keys in a stored state are ignored by from_dict (T-26-06).
    extra_d = copy.deepcopy(stamped_d)
    extra_d["states"][0]["unknown_key"] = 123
    extra = SignatureArtefact.from_dict(extra_d)
    assert extra.states[0].share_basis == "whole"


# -- ring coverage: every emitted edge finds its pre and post entry ---------


def _held_merge_trace() -> np.ndarray:
    """An edge held by alignment suppression, then a merged span-2 edge.

    Samples: high flat base 2250 W, a -2000 W edge at index 5 (emitted and
    held), a +60 diff at index 6 (>= min_split, < threshold, opposite sign so
    the -2000 edge is not merged with it and the held edge stays open), then
    +1100 at index 7 merges with the +60 diff into a positive span-2 edge at
    index 6 while the edge at 5 is still held (stream.py merge branch followed
    by ``_probe(nxt_idx, 0.0)``).
    """
    n = 30
    r = np.full(n, 2250.0, dtype=np.float64)
    r[6] = 250.0
    r[7] = 310.0
    r[8:] = 1410.0
    return r


def _held_merge_hits(r: np.ndarray, threshold: float = THRESHOLD):
    """Returns (push_index, edge) for span-2 edges emitted while one was held."""
    stream = StreamEdges(threshold, True)
    hits = []
    for i, v in enumerate(r):
        held_before = stream._held is not None
        out = stream.push(float(v))
        for edge in out:
            if edge.span == 2 and held_before:
                hits.append((i, edge))
    for edge in stream.flush():
        if edge.span == 2:
            hits.append((len(r), edge))
    return hits


def _phase_triplet(r: np.ndarray) -> dict[str, np.ndarray]:
    base = np.where(np.isfinite(r), r, 0.0)
    return {"l1": base.copy(), "l2": 0.3 * base, "l3": 0.2 * base}


def _instrument_ring(det: OnlineDetector):
    original = det._ring_at
    seen = {"ok": set(), "missing": []}

    def wrapped(index: int):
        entry = original(index)
        if entry is None:
            seen["missing"].append(index)
        else:
            seen["ok"].add(index)
        return entry

    det._ring_at = wrapped
    return seen


def test_held_span_2_edge_ring_entries_present() -> None:
    """A held edge then a merged span-2 edge: pre and index+span ring entries exist."""
    r = _held_merge_trace()
    hits = _held_merge_hits(r)
    assert hits, "trace must emit a span-2 edge while an edge is held"
    merged_index = hits[0][1].index
    assert hits[0][1].span == 2

    phases = _phase_triplet(r)
    model = DeviceModel.from_artefact(
        "dev",
        _stamped_artefact(
            "dev",
            share_basis="whole",
            phase_share={"l1": (0.0, 1.0)},
            rise=(1000.0, 1160.0, 1300.0),
            fall=(-1300.0, -1160.0, -1000.0),
            plateau=(1000.0, 1160.0, 1300.0),
        ),
    )
    det = OnlineDetector([model], grid_s=GRID_S, threshold_w=THRESHOLD)
    seen = _instrument_ring(det)
    _drive_phases(det, r, phases)
    det.flush()
    assert seen["missing"] == []
    assert merged_index in seen["ok"]
    assert merged_index + 2 in seen["ok"]


def test_random_traces_never_read_missing_ring_entry() -> None:
    """Randomized traces (merged, single, held edges) always find both ring entries."""
    traces = [random_series(seed, n=200) for seed in range(20)]
    held_trace = _held_merge_trace()
    traces.append(held_trace)
    # The generator's seed space really reaches the held-edge + merged span-2 case.
    assert _held_merge_hits(held_trace)

    for r in traces:
        phases = _phase_triplet(r)
        whole = DeviceModel.from_artefact(
            "whole",
            _stamped_artefact(
                "whole",
                share_basis="whole",
                phase_share={"l1": (0.0, 1.0), "l2": (0.0, 1.0), "l3": (0.0, 1.0)},
                rise=(1000.0, 2000.0, 3000.0),
                fall=(-3000.0, -2000.0, -1000.0),
                dur=(60.0, 120.0, 300.0),
                plateau=(1000.0, 2000.0, 3000.0),
            ),
        )
        legacy = DeviceModel.from_artefact(
            "legacy",
            switched_artefact(
                "legacy",
                phase_share={"l1": (0.0, 1.0), "l2": (0.0, 1.0), "l3": (0.0, 1.0)},
                rise=(1000.0, 2000.0, 3000.0),
                fall=(-3000.0, -2000.0, -1000.0),
                dur=(60.0, 120.0, 300.0),
                plateau=(1000.0, 2000.0, 3000.0),
            ),
        )
        det = OnlineDetector([whole, legacy], grid_s=GRID_S, threshold_w=THRESHOLD)
        seen = _instrument_ring(det)
        _drive_phases(det, r, phases)
        det.flush()
        assert seen["missing"] == []
