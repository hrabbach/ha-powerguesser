"""HA tests for ``powerguesser/compare`` (EVID-06; D-12, D-13, T-11-14, T-11-17).

Plan 11-04 Task 1: two candidates or devices side by side. Each side carries the
stored evidence's figures, the difference is ``b - a`` computed by the backend,
and missing evidence is null, never 0. Task 2 adds the aligned median traces.
"""

import copy
from collections.abc import Iterator
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_api
from custom_components.powerguesser.const import (
    DEVICE_STATE_STORE_KEY,
    DEVICES_STORE_KEY,
    LEARNING_STORE_KEY,
    REVIEW_STORE_KEY,
    VALIDATION_STORE_KEY,
)
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec

# The UI-SPEC Verification Matrix item 9 XSS fixture (D-06, T-11-16).
XSS_NAME = "<img src=x onerror=alert(1)> **bold**"

# The stores a compare read must never write (the read-only invariant).
_STORE_KEYS = (
    DEVICES_STORE_KEY,
    DEVICE_STATE_STORE_KEY,
    VALIDATION_STORE_KEY,
    LEARNING_STORE_KEY,
    REVIEW_STORE_KEY,
)


def _next_id() -> Iterator[int]:
    i = 0
    while True:
        i += 1
        yield i


_IDS = _next_id()


def _compare_evidence(
    *,
    step_p50: float = 2000.0,
    dur_p50: float = 120.0,
    wh_per_run: float | None = 60.0,
    wh_per_day: float | None = 30.0,
    runs_per_day: float | None = 2.0,
    gap_median_s: float | None = 86_400.0,
    n_runs: int = 12,
) -> dict[str, Any]:
    """A current-version (ready) evidence dict with profile and rhythm figures."""
    rhythm = {
        "runs_per_day": runs_per_day,
        "runs_per_week": runs_per_day * 7 if runs_per_day is not None else None,
        "active_days": 10,
        "tod": {
            "center_min": 400,
            "lo_min": 390,
            "hi_min": 410,
            "concentration": 0.8,
        },
        "dow_counts": [3, 3, 3, 3, 3, 3, 3],
        "gap_median_s": gap_median_s,
        "gap_p90_s": gap_median_s,
    }
    return {
        "v": EVIDENCE_VERSION,
        "n_runs": n_runs,
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": 1_700_000_000_000,
        "last_ms": 1_700_000_000_000,
        "window": {"observed_days": 10, "n_days": 30},
        "occurrences": [],
        "rhythm": rhythm,
        "heat": None,
        "profile": {
            "step_w": {"p10": step_p50 * 0.8, "p50": step_p50, "p90": step_p50 * 1.2},
            "dur_s": {"p10": dur_p50 * 0.8, "p50": dur_p50, "p90": dur_p50 * 1.2},
            "wh_per_run": wh_per_run,
            "wh_per_day": wh_per_day,
            "phase": None,
            "phase_available": False,
        },
        "hints": [],
    }


async def _setup(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> Any:
    """Seed candidates, set up the entry via the flow and return it."""
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 200)
    seed_candidates(hass_storage, candidates)
    entry = await async_setup_via_flow(hass)
    await hass.async_block_till_done()
    return entry


async def _compare(
    ws: Any,
    a: dict[str, Any],
    b: dict[str, Any],
    msg_id: int | None = None,
) -> dict[str, Any]:
    await ws.send_json(
        {"id": msg_id if msg_id is not None else next(_IDS), "type": "powerguesser/compare", "a": a, "b": b}
    )
    return await ws.receive_json()


def _store_snapshot(hass_storage: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(hass_storage.get(key)) for key in _STORE_KEYS}


def _cand(sig: str, label: str, **evidence: Any) -> dict[str, Any]:
    cand = make_switched_candidate(sig, label)
    cand["evidence"] = _compare_evidence(**evidence)
    return cand


async def test_compare_differences_b_minus_a(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Each side equals the stored evidence; diff is b - a for all six figures (D-12)."""
    a = _cand(
        "sig-a",
        "Kettle",
        step_p50=2000.0,
        dur_p50=120.0,
        wh_per_run=60.0,
        wh_per_day=30.0,
        runs_per_day=2.0,
        gap_median_s=86_400.0,
    )
    b = _cand(
        "sig-b",
        "Oven",
        step_p50=1500.0,
        dur_p50=300.0,
        wh_per_run=100.0,
        wh_per_day=50.0,
        runs_per_day=3.0,
        gap_median_s=43_200.0,
    )
    await _setup(hass, hass_storage, energy_manager, std_prefs, [a, b])
    ws = await hass_ws_client(hass)

    answer = await _compare(
        ws, {"kind": "candidate", "id": "sig-a"}, {"kind": "candidate", "id": "sig-b"}
    )
    assert answer["success"], answer
    result = answer["result"]
    side_a, side_b = result["a"], result["b"]
    assert side_a["name"] == "Kettle" and side_b["name"] == "Oven"
    assert side_a["state"] == "ready" and side_b["state"] == "ready"
    assert side_a["type"] == "switched" and side_b["type"] == "switched"
    assert result["step_comparable"] is True

    assert side_a["step_w"] == 2000.0 and side_a["dur_s"] == 120.0
    assert side_a["wh_per_run"] == 60.0 and side_a["wh_per_day"] == 30.0
    assert side_a["runs_per_day"] == 2.0 and side_a["gap_s"] == 86_400.0
    assert side_a["n_runs"] == 12

    assert result["diff"] == {
        "step_w": -500.0,
        "dur_s": 180.0,
        "wh_per_run": 40.0,
        "wh_per_day": 20.0,
        "runs_per_day": 1.0,
        "gap_s": -43_200.0,
    }


async def test_compare_step_not_comparable(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Switched against program: step_comparable false, diff.step_w null, others numbers (D-12)."""
    switched = _cand("sig-sw", "Kettle", step_p50=2000.0, dur_p50=120.0)
    program = make_switched_candidate("sig-pg", "Dishwasher", kind="program")
    program["evidence"] = _compare_evidence(
        step_p50=800.0,
        dur_p50=1800.0,
        wh_per_run=100.0,
        wh_per_day=50.0,
        runs_per_day=3.0,
        gap_median_s=43_200.0,
    )
    await _setup(hass, hass_storage, energy_manager, std_prefs, [switched, program])
    ws = await hass_ws_client(hass)

    answer = await _compare(
        ws, {"kind": "candidate", "id": "sig-sw"}, {"kind": "candidate", "id": "sig-pg"}
    )
    assert answer["success"], answer
    result = answer["result"]
    assert result["step_comparable"] is False
    assert result["a"]["type"] == "switched" and result["b"]["type"] == "program"
    assert result["diff"]["step_w"] is None
    # The other five differences still compute.
    assert result["diff"]["dur_s"] == 1680.0
    assert result["diff"]["wh_per_run"] == 40.0
    assert result["diff"]["wh_per_day"] == 20.0
    assert result["diff"]["runs_per_day"] == 1.0
    assert result["diff"]["gap_s"] == -43_200.0


async def test_compare_missing_side_is_null_never_zero(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A side without evidence shows its state and null figures and every diff is null (D-12)."""
    ready = _cand("sig-ready", "Kettle")
    pending = make_switched_candidate("sig-pending", "Oven")  # no stored evidence
    await _setup(hass, hass_storage, energy_manager, std_prefs, [ready, pending])
    ws = await hass_ws_client(hass)

    answer = await _compare(
        ws,
        {"kind": "candidate", "id": "sig-ready"},
        {"kind": "candidate", "id": "sig-pending"},
    )
    assert answer["success"], answer
    result = answer["result"]
    side_b = result["b"]
    assert side_b["name"] == "Oven"
    assert side_b["state"] == "pending"
    for key in (
        "step_w",
        "dur_s",
        "wh_per_run",
        "wh_per_day",
        "runs_per_day",
        "gap_s",
    ):
        assert side_b[key] is None, key
    assert side_b["n_runs"] is None
    # Every difference is null, never 0.
    assert set(result["diff"].values()) == {None}
    # The other side is unchanged.
    assert result["a"]["state"] == "ready"
    assert result["a"]["step_w"] == 2000.0


async def test_compare_self_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An item compared with itself answers invalid_request (D-12)."""
    await _setup(
        hass, hass_storage, energy_manager, std_prefs, [_cand("sig-a", "Kettle")]
    )
    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws, {"kind": "candidate", "id": "sig-a"}, {"kind": "candidate", "id": "sig-a"}
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_request"


async def test_compare_unknown_side_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unknown side answers a typed conflict, never a lookup error (T-11-17)."""
    await _setup(
        hass, hass_storage, energy_manager, std_prefs, [_cand("sig-a", "Kettle")]
    )
    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws,
        {"kind": "candidate", "id": "sig-a"},
        {"kind": "candidate", "id": "sig-missing"},
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "conflict"


async def test_compare_candidate_against_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A candidate and a confirmed device compare; the device resolves at read time (D-12)."""
    kettle = _cand("sig-kettle", "Kettle", step_p50=2000.0, dur_p50=120.0)
    oven = _cand("sig-oven", "Oven", step_p50=1500.0, dur_p50=300.0)
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [kettle, oven])
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    await hass.async_block_till_done()
    dev_uuid = entry.runtime_data.devices.device_for_signature("sig-kettle")
    assert dev_uuid is not None

    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws, {"kind": "device", "id": dev_uuid}, {"kind": "candidate", "id": "sig-oven"}
    )
    assert answer["success"], answer
    result = answer["result"]
    assert result["a"]["kind"] == "device" and result["a"]["name"] == "Kettle"
    assert result["a"]["state"] == "ready"
    assert result["b"]["kind"] == "candidate" and result["b"]["name"] == "Oven"
    assert result["diff"]["step_w"] == -500.0


async def test_compare_device_against_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Two confirmed devices compare (D-12)."""
    kettle = _cand("sig-kettle", "Kettle", step_p50=2000.0)
    oven = _cand("sig-oven", "Oven", step_p50=1500.0)
    entry = await _setup(hass, hass_storage, energy_manager, std_prefs, [kettle, oven])
    await async_confirm_candidate(hass, entry, "sig-kettle", "Kettle")
    await async_confirm_candidate(hass, entry, "sig-oven", "Oven")
    await hass.async_block_till_done()
    devices = entry.runtime_data.devices
    kettle_uuid = devices.device_for_signature("sig-kettle")
    oven_uuid = devices.device_for_signature("sig-oven")

    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws, {"kind": "device", "id": kettle_uuid}, {"kind": "device", "id": oven_uuid}
    )
    assert answer["success"], answer
    result = answer["result"]
    assert result["a"]["kind"] == "device" and result["b"]["kind"] == "device"
    assert result["diff"]["step_w"] == -500.0


async def test_compare_xss_name_round_trips(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The XSS fixture round-trips as the exact plain string on a compare side (D-06)."""
    await _setup(
        hass,
        hass_storage,
        energy_manager,
        std_prefs,
        [_cand("sig-xss", XSS_NAME), _cand("sig-other", "Oven")],
    )
    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws,
        {"kind": "candidate", "id": "sig-xss"},
        {"kind": "candidate", "id": "sig-other"},
    )
    assert answer["success"], answer
    assert answer["result"]["a"]["name"] == XSS_NAME


async def test_compare_writes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The compare read writes no store (read-only, D-12)."""
    await _setup(
        hass, hass_storage, energy_manager, std_prefs, [_cand("sig-a", "Kettle")]
    )
    ws = await hass_ws_client(hass)
    before = _store_snapshot(hass_storage)
    answer = await _compare(
        ws,
        {"kind": "candidate", "id": "sig-a"},
        {"kind": "candidate", "id": "missing"},
    )
    assert answer["success"] is False
    assert _store_snapshot(hass_storage) == before


# --- Plan 11-04 Task 2: aligned median traces (D-13) ------------------------

GRID_S = 30


def _pin_grid(entry: Any) -> None:
    """Publish a 30 s profile snapshot so the trace read uses a 30 s grid."""
    from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate

    enabled, disabled = gate(float(GRID_S), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(GRID_S),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


async def _setup_buffer(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    candidates: list[dict[str, Any]],
) -> tuple[Any, Any]:
    """Set up an entry with a 3-day synthetic buffer, seeded candidates and a pinned grid."""
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    seed_candidates(hass_storage, candidates, True)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    data = await async_fill_synth_buffer(hass, entry, SynthSpec(days=3))
    return entry, data


def _evidence_with_starts(starts: list[int], **figures: Any) -> dict[str, Any]:
    """Ready evidence whose occurrences are the given real run starts."""
    evidence = _compare_evidence(**figures)
    evidence["n_runs"] = len(starts)
    evidence["occurrences"] = [
        {"start_ms": int(start), "dur_s": 180.0} for start in starts
    ]
    return evidence


async def test_compare_traces_aligned_at_rise(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both sides draw a median trace read in ONE executor job, n = the runs with samples (D-13)."""
    a = make_switched_candidate("sig-a", "Kettle")
    b = make_switched_candidate("sig-b", "Oven")
    entry, data = await _setup_buffer(
        hass, hass_storage, energy_manager, std_prefs, [a, b]
    )
    starts = [int(data.kettle_runs[i][0]) for i in range(3)]
    hub = entry.runtime_data
    next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")[
        "evidence"
    ] = _evidence_with_starts(starts, step_p50=2000.0, dur_p50=120.0)
    next(c for c in hub.learning.candidates if c["signature_id"] == "sig-b")[
        "evidence"
    ] = _evidence_with_starts(starts, step_p50=1500.0, dur_p50=300.0)

    calls: list[int] = []
    real_job = panel_api._compare_traces_job

    def _spy(*args: Any) -> Any:
        calls.append(1)
        return real_job(*args)

    monkeypatch.setattr(panel_api, "_compare_traces_job", _spy)

    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws, {"kind": "candidate", "id": "sig-a"}, {"kind": "candidate", "id": "sig-b"}
    )
    assert answer["success"], answer
    result = answer["result"]
    for side in (result["a"], result["b"]):
        trace = side["trace"]
        assert trace is not None, side
        assert trace["step_ms"] == GRID_S * 1000
        assert trace["n"] == len(starts)
        # The first aligned sample is the rise (t = 0): it is a value, not a gap.
        assert trace["median"], side
        assert trace["median"][0] is not None
    # One executor job read both sides (one build_context_job).
    assert calls == [1]


async def test_compare_aged_side_keeps_figures(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An aged side has a null trace while its stored evidence figures remain (D-13)."""
    a_old = make_switched_candidate("sig-a", "Kettle")
    b = make_switched_candidate("sig-b", "Oven")
    entry, data = await _setup_buffer(
        hass, hass_storage, energy_manager, std_prefs, [a_old, b]
    )
    fresh = [int(data.kettle_runs[0][0])]
    old = 1_600_000_000_000  # long before the 3-day buffer
    hub = entry.runtime_data
    next(c for c in hub.learning.candidates if c["signature_id"] == "sig-a")[
        "evidence"
    ] = _evidence_with_starts([old], step_p50=2000.0, dur_p50=120.0)
    next(c for c in hub.learning.candidates if c["signature_id"] == "sig-b")[
        "evidence"
    ] = _evidence_with_starts(fresh, step_p50=1500.0, dur_p50=300.0)

    ws = await hass_ws_client(hass)
    answer = await _compare(
        ws, {"kind": "candidate", "id": "sig-a"}, {"kind": "candidate", "id": "sig-b"}
    )
    assert answer["success"], answer
    result = answer["result"]
    # The aged side: no trace, but its stored figures remain.
    assert result["a"]["trace"] is None
    assert result["a"]["state"] == "ready"
    assert result["a"]["step_w"] == 2000.0
    assert result["a"]["n_runs"] == 1
    # The fresh side still draws.
    assert result["b"]["trace"] is not None
    assert result["b"]["trace"]["n"] == 1
