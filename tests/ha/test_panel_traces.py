"""HA tests for ``powerguesser/traces`` (PANEL-02, D-11).

Plan 11-01 Task 1: a candidate's known occurrence is read through the learner's
own ``_load_job_residual`` and bucketed with min/max buckets; an unknown start is
dropped before any read; an unknown target answers conflict; the schema bounds are
enforced; evidence that is not ready answers an empty trace list.
"""

import copy
from typing import Any

import numpy as np
import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import panel_api
from custom_components.powerguesser.engine.learning.evidence import EVIDENCE_VERSION
from custom_components.powerguesser.engine.learning.worker import _load_job_residual
from custom_components.powerguesser.engine.trace import (
    TILE_BUCKETS,
    minmax_buckets,
    run_window,
)
from tests.conftest import (
    async_confirm_candidate,
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec

GRID_S = 30
BIG_NOW = 10_000_000_000_000
DUR_S = 180.0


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


def _evidence(starts: list[int]) -> dict[str, Any]:
    """A current-version (ready) evidence dict with the given occurrence starts."""
    return {
        "v": EVIDENCE_VERSION,
        "n_runs": len(starts),
        "n_captured": 0,
        "n_captured_unmatched": 0,
        "first_ms": min(starts),
        "last_ms": max(starts),
        "window": {"observed_days": 3, "n_days": 3},
        "occurrences": [
            {
                "start_ms": start,
                "dur_s": DUR_S,
                "step_w": 2000.0,
                "energy_wh": 60.0,
            }
            for start in starts
        ],
        "rhythm": None,
        "profile": None,
        "hints": [],
    }


async def _setup(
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


def _expected_buckets(entry: Any, start: int, dur_s: float) -> tuple[int, list[Any]]:
    """Compute the trace the server should return for ``start`` (executor only)."""
    context = entry.runtime_data.learning.build_context_job()
    grid_s = int(context.get("grid_s", 30) or 30)
    step_ms = grid_s * 1000
    _w_start, w_end = run_window(start, dur_s, step_ms, BIG_NOW)
    series, _window = _load_job_residual({**context, "day_bounds_ms": [start, w_end]})
    return minmax_buckets(series.residual, TILE_BUCKETS)


async def _traces(
    ws: Any, target: dict[str, Any], starts: list[int], msg_id: int = 1
) -> dict[str, Any]:
    await ws.send_json(
        {
            "id": msg_id,
            "type": "powerguesser/traces",
            "target": target,
            "starts": starts,
        }
    )
    return await ws.receive_json()


async def test_traces_ready_run_matches_learner_residual(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A known start returns the min/max buckets over the learner's own residual."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    entry, data = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand]
    )
    start = int(data.kettle_runs[0][0])
    # Seed the occurrence after setup (the candidate's evidence is read at request time).
    hub = entry.runtime_data
    seeded = next(
        c for c in hub.learning.candidates if c["signature_id"] == "sig-trace"
    )
    seeded["evidence"] = _evidence([start])

    expected_k, expected_w = await hass.async_add_executor_job(
        _expected_buckets, entry, start, DUR_S
    )

    ws = await hass_ws_client(hass)
    answer = await _traces(
        ws, {"kind": "candidate", "id": "sig-trace"}, [start]
    )
    assert answer["success"], answer
    result = answer["result"]
    assert result["state"] == "ready"
    assert len(result["traces"]) == 1
    run = result["traces"][0]
    assert run["state"] == "ok"
    assert run["dur_s"] == DUR_S
    trace = run["trace"]
    assert trace["start_ms"] == start
    assert trace["k"] == expected_k
    assert trace["w"] == expected_w


async def test_traces_unknown_start_is_never_read(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A start that is not an occurrence of the target is dropped before any read."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    entry, data = await _setup(
        hass, hass_storage, energy_manager, std_prefs, [cand]
    )
    known = int(data.kettle_runs[0][0])
    unknown = known + 12_345_678
    hub = entry.runtime_data
    seeded = next(
        c for c in hub.learning.candidates if c["signature_id"] == "sig-trace"
    )
    seeded["evidence"] = _evidence([known])

    calls: list[int] = []
    real_read_trace = panel_api.read_trace

    def _spy(
        context: Any, start_ms: int, end_ms: int, max_buckets: int = TILE_BUCKETS
    ) -> Any:
        calls.append(int(start_ms))
        return real_read_trace(context, start_ms, end_ms, max_buckets)

    monkeypatch.setattr(panel_api, "read_trace", _spy)

    ws = await hass_ws_client(hass)
    only_unknown = await _traces(
        ws, {"kind": "candidate", "id": "sig-trace"}, [unknown], 1
    )
    assert only_unknown["success"], only_unknown
    assert only_unknown["result"]["state"] == "ready"
    assert only_unknown["result"]["traces"] == []
    assert calls == []

    both = await _traces(
        ws, {"kind": "candidate", "id": "sig-trace"}, [known, unknown], 2
    )
    assert both["success"], both
    assert [run["start_ms"] for run in both["result"]["traces"]] == [known]
    assert calls == [known]


async def test_traces_unknown_target_conflict(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """An unknown candidate and an unconfirmed device both answer conflict."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])

    ws = await hass_ws_client(hass)
    missing = await _traces(
        ws, {"kind": "candidate", "id": "sig-missing"}, [1_700_000_000_000], 1
    )
    assert missing["success"] is False, missing
    assert missing["error"]["code"] == "conflict"

    device = await _traces(
        ws, {"kind": "device", "id": "no-such-uuid"}, [1_700_000_000_000], 2
    )
    assert device["success"] is False, device
    assert device["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "starts",
    [
        [],
        [1] * 9,
        [-1],
    ],
    ids=["empty", "nine_starts", "negative"],
)
async def test_traces_schema_bounds(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    starts: list[int],
) -> None:
    """A bad start list is refused as invalid_format before the handler runs."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])

    ws = await hass_ws_client(hass)
    answer = await _traces(
        ws, {"kind": "candidate", "id": "sig-trace"}, starts
    )
    assert answer["success"] is False, answer
    assert answer["error"]["code"] == "invalid_format"


async def test_traces_not_ready_is_empty(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A candidate without ready evidence answers its state and no traces."""
    cand = make_switched_candidate("sig-novid", "No evidence", train_share=0.05)
    await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])

    ws = await hass_ws_client(hass)
    answer = await _traces(
        ws, {"kind": "candidate", "id": "sig-novid"}, [1_700_000_000_000]
    )
    assert answer["success"], answer
    assert answer["result"]["state"] == "pending"
    assert answer["result"]["traces"] == []


def _first_grid_ms(data: Any) -> int:
    """The earliest buffered grid sample in the synthetic buffer."""
    return int(min(ts for ts, _ in data.rows["sensor.grid_power"]))


async def _seed_occurrence(entry: Any, start: int) -> None:
    """Give the seeded candidate ready evidence with one occurrence at ``start``."""
    seeded = next(
        c
        for c in entry.runtime_data.learning.candidates
        if c["signature_id"] == "sig-trace"
    )
    seeded["evidence"] = _evidence([start])


async def test_traces_aged_run(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A run whose window ends before the first gross sample is aged with no trace."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    entry, data = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    aged_start = _first_grid_ms(data) - 400 * 86_400_000
    await _seed_occurrence(entry, aged_start)

    ws = await hass_ws_client(hass)
    answer = await _traces(ws, {"kind": "candidate", "id": "sig-trace"}, [aged_start])
    assert answer["success"], answer
    assert answer["result"]["state"] == "ready"
    run = answer["result"]["traces"][0]
    assert run["state"] == "aged"
    assert run["trace"] is None


async def test_traces_partial_run_sends_what_exists(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A run that straddles the first gross sample is ok with leading nulls and a gap."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    entry, data = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    start = _first_grid_ms(data) - 60_000
    await _seed_occurrence(entry, start)

    ws = await hass_ws_client(hass)
    answer = await _traces(ws, {"kind": "candidate", "id": "sig-trace"}, [start])
    assert answer["success"], answer
    run = answer["result"]["traces"][0]
    assert run["state"] == "ok"
    trace = run["trace"]
    assert trace is not None
    assert trace["w"][0] is None
    assert trace["gaps"] >= 1
    assert any(value is not None for value in trace["w"])


async def test_traces_gap_is_null(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A NULL gross row inside a run produces a gap in the trace."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    entry, data = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    start = int(data.kettle_runs[0][0])
    await _seed_occurrence(entry, start)

    def _insert_null() -> None:
        db = entry.runtime_data.writer.db
        grid_ch = next(
            ch
            for ch, entity_id, _role, _kind in db.channel_rows()
            if entity_id == "sensor.grid_power"
        )
        db.write_batch([(start + 90_000, grid_ch, None)])

    await hass.async_add_executor_job(_insert_null)

    ws = await hass_ws_client(hass)
    answer = await _traces(ws, {"kind": "candidate", "id": "sig-trace"}, [start])
    assert answer["success"], answer
    run = answer["result"]["traces"][0]
    assert run["state"] == "ok"
    assert run["trace"]["gaps"] >= 1


async def test_traces_device_target(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """A confirmed device target answers with the same trace as the candidate."""
    cand = make_switched_candidate("sig-trace", "Trace load", train_share=0.05)
    entry, data = await _setup(hass, hass_storage, energy_manager, std_prefs, [cand])
    start = int(data.kettle_runs[0][0])
    await _seed_occurrence(entry, start)
    await async_confirm_candidate(hass, entry, "sig-trace", "Trace load")

    hub = entry.runtime_data
    uuid = hub.devices.device_for_signature("sig-trace")
    assert uuid is not None

    ws = await hass_ws_client(hass)
    expected_k, expected_w = await hass.async_add_executor_job(
        _expected_buckets, entry, start, DUR_S
    )
    device_answer = await _traces(ws, {"kind": "device", "id": uuid}, [start], 2)
    assert device_answer["success"], device_answer
    assert device_answer["result"]["state"] == "ready"
    trace = device_answer["result"]["traces"][0]["trace"]
    assert trace["start_ms"] == start
    assert trace["k"] == expected_k
    assert trace["w"] == expected_w
