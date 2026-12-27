"""Tests of the corrected-range update stage ``range_refit`` (plan 26-14, DET-07).

The stage is HA-free and re-fits a legacy phase-gated switched device on the
final residual rule through the shared ``refit_device_ranges`` (plan 26-02),
then judges the result with the capture-free D-17 gate
(``_gate_excluding_captures``), each version scored on its own basis (plan
26-05). The result is a proposal the HA side routes through
``devices.async_set_proposal(source="phase_range")``.

The table-level tests use a hand-written episode table; the stage tests build a
real synthetic buffer (``tests.fixtures.learning.synth``) with L1/L2/L3 phase
channels so the shared table builder runs end to end.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest

from custom_components.powerguesser.engine.learning import worker
from custom_components.powerguesser.engine.learning.artefact import SignatureArtefact
from tests.fixtures.detect_traces import switched_artefact
from tests.fixtures.learning.synth import (
    ENTITY_L1,
    ENTITY_L2,
    ENTITY_L3,
    SynthSpec,
    build_buffer,
    utc_day_bounds,
)

THRESHOLD_W = 120.0
_BLOCK_RESIDUAL = {"train": 1000.0, "val": 1000.0}
# The 0.8.0 fixture's legacy three-phase range (whole-step L1 shares near 1).
_LEGACY_RANGE = {"l1": (0.9, 1.0), "l2": (0.0, 0.05), "l3": (0.0, 0.05)}
# Synthetic table shares of 0.5 / 0.3 / 0.2, with a range that accepts them.
_SPLIT_RANGE = {"l1": (0.45, 0.55), "l2": (0.25, 0.35), "l3": (0.15, 0.25)}
_WHOLE = (0.5, 0.3, 0.2)
_FIRST = (0.5, 0.3, 0.2)

_STEP_MS = 30_000


def _legacy(
    *,
    phase_share: dict[str, tuple[float, float]] | None = _SPLIT_RANGE,
    share_basis: str | None = None,
    signature_id: str = "sig-main",
    rise: tuple[float, float, float] = (1900.0, 2000.0, 2100.0),
    grid_s: int = 32,
) -> SignatureArtefact:
    return SignatureArtefact.from_dict(
        switched_artefact(
            signature_id,
            rise=rise,
            fall=(-2100.0, -2000.0, -1900.0),
            dur=(60.0, 120.0, 300.0),
            plateau=(1900.0, 2000.0, 2100.0),
            grid_s=grid_s,
            threshold_w=THRESHOLD_W,
            phase_share=phase_share,
        )
    )


def _with_basis(art: SignatureArtefact, basis: str | None) -> SignatureArtefact:
    data = art.to_dict()
    if basis is not None:
        for state in data["states"]:
            state["share_basis"] = basis
    return SignatureArtefact.from_dict(data)


def _table(
    n_train: int,
    n_val: int = 2,
    *,
    whole: tuple[float, float, float] = _WHOLE,
    first: tuple[float, float, float] = _FIRST,
    rise: float = 2000.0,
    fall: float = -2000.0,
    dur: float = 120.0,
    plateau: float = 2000.0,
) -> dict[str, np.ndarray]:
    """A hand-written episode table: n_train block-0 rows plus n_val block-1 rows."""
    n = n_train + n_val
    blocks = [0] * n_train + [1] * n_val
    table: dict[str, np.ndarray] = {
        "start_i": np.arange(n, dtype=np.int64) * 10,
        "end_i": np.arange(n, dtype=np.int64) * 10 + 4,
        "kind": np.zeros(n, dtype=np.int32),
        "block": np.asarray(blocks, dtype=np.int32),
        "rise_w": np.full(n, rise, dtype=np.float64),
        "fall_w": np.full(n, fall, dtype=np.float64),
        "dur_s": np.full(n, dur, dtype=np.float64),
        "plateau_w": np.full(n, plateau, dtype=np.float64),
        "energy_wh": np.full(n, 100.0, dtype=np.float64),
        "hour": np.zeros(n, dtype=np.int32),
        "dow": np.zeros(n, dtype=np.int32),
    }
    for index, column in enumerate(("l1_share", "l2_share", "l3_share")):
        table[column] = np.full(n, whole[index], dtype=np.float64)
    for index, column in enumerate(
        ("l1_share_first", "l2_share_first", "l3_share_first")
    ):
        table[column] = np.full(n, first[index], dtype=np.float64)
    return table


def _device(
    current: SignatureArtefact,
    table: dict[str, np.ndarray],
    **kwargs: Any,
) -> dict[str, object]:
    return worker.range_refit_device(
        current,
        table,
        THRESHOLD_W,
        block_residual_wh=_BLOCK_RESIDUAL,
        **kwargs,
    )


# --------------------------------------------------------------------------- #
# range_refit_device
# --------------------------------------------------------------------------- #


def test_legacy_device_with_five_phase_rows_gets_a_stamped_proposal() -> None:
    """5+ phase rows: the re-fitted state carries share_basis "whole" and the
    proposal provenance names source "phase_range"."""
    entry = _device(_legacy(), _table(5, 2), device_uuid="dev-a")

    assert entry["reason"] == "gated"
    assert entry["passed"] is True
    assert entry["artefact"] is not None
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.states[0].share_basis == "whole"
    assert art.states[0].phase_share is not None
    assert art.provenance["source"] == "phase_range"
    assert art.provenance["phase_check_dropped"] == []
    assert entry["phase_check_dropped"] == []
    assert entry["artefact"]["proposal_gate"]["passed"] is True
    assert entry["proposed_S"] == entry["active_S"]


def test_four_phase_rows_give_no_update_and_name_the_state() -> None:
    """Below 5 rows the re-fitted state would lose its phase check: no proposal,
    and the entry names the state."""
    entry = _device(_legacy(), _table(4, 2))

    assert entry["reason"] == "phase_check_lost"
    assert entry["artefact"] is None
    assert entry["passed"] is None
    assert entry["phase_check_dropped"] == ["on"]
    assert entry["n_union"] == 4


def test_one_of_two_states_below_five_phase_rows_gives_no_update() -> None:
    """One state keeps its phase check, the other would lose it: no proposal for
    the device, and only the second state is named."""
    data = _legacy().to_dict()
    data["states"][0]["name"] = "a"
    second = switched_artefact(
        "sig-main",
        rise=(3900.0, 4000.0, 4100.0),
        fall=(-4100.0, -4000.0, -3900.0),
        dur=(60.0, 120.0, 300.0),
        plateau=(3900.0, 4000.0, 4100.0),
        grid_s=32,
        threshold_w=THRESHOLD_W,
        phase_share=_SPLIT_RANGE,
    )["states"][0]
    second["name"] = "b"
    data["states"].append(second)
    current = SignatureArtefact.from_dict(data)

    low = _table(5, 0)
    high = _table(4, 0, rise=4000.0, fall=-4000.0, plateau=4000.0)
    high["start_i"] = high["start_i"] + 100
    high["end_i"] = high["end_i"] + 100
    table = {name: np.concatenate([low[name], high[name]]) for name in low}

    entry = _device(current, table)

    assert entry["reason"] == "phase_check_lost"
    assert entry["artefact"] is None
    assert entry["phase_check_dropped"] == ["b"]


def test_device_with_no_legacy_phase_gated_state_gives_no_proposal() -> None:
    """A state without phase_share, or a stamped state already, is not offered."""
    unstamped_no_phase = _device(_legacy(phase_share=None), _table(5, 2))
    assert unstamped_no_phase["reason"] == "no_legacy_phase_state"
    assert unstamped_no_phase["artefact"] is None

    stamped = _device(_with_basis(_legacy(), "whole"), _table(5, 2))
    assert stamped["reason"] == "no_legacy_phase_state"
    assert stamped["artefact"] is None


def test_program_device_gives_no_proposal() -> None:
    data = _legacy().to_dict()
    data["kind"] = "program"
    entry = _device(SignatureArtefact.from_dict(data), _table(5, 2))

    assert entry["reason"] == "not_switched"
    assert entry["artefact"] is None


def test_empty_union_gives_no_proposal() -> None:
    """A legacy state whose boxes claim no row gives no proposal (empty_union)."""
    current = _legacy(rise=(8000.0, 8500.0, 9000.0))
    entry = _device(current, _table(5, 2))

    assert entry["reason"] == "empty_union"
    assert entry["artefact"] is None
    assert entry["n_union"] == 0


def test_buffer_without_phase_shares_gives_no_proposal() -> None:
    """A table whose phase columns hold no finite share never proposes."""
    table = _table(5, 2)
    for column in (
        "l1_share",
        "l2_share",
        "l3_share",
        "l1_share_first",
        "l2_share_first",
        "l3_share_first",
    ):
        table[column] = np.full(len(table["rise_w"]), np.nan, dtype=np.float64)
    entry = _device(_legacy(), table)

    assert entry["reason"] == "no_phase_data"
    assert entry["artefact"] is None


def test_mixed_device_is_offered_and_stamped_states_are_never_read_legacy() -> None:
    """One stamped state and one legacy phase-gated state: the stamped state is
    re-fitted on its whole-step shares, never judged by the legacy read."""
    whole = (0.5, 0.3, 0.2)
    first = (0.1, 0.1, 0.8)
    table = _table(5, 2, whole=whole, first=first)

    # State a: stamped, range accepts the whole-step shares only.
    stamped = SignatureArtefact.from_dict(
        switched_artefact(
            "sig-mixed",
            rise=(1900.0, 2000.0, 2100.0),
            fall=(-2100.0, -2000.0, -1900.0),
            dur=(60.0, 120.0, 300.0),
            plateau=(1900.0, 2000.0, 2100.0),
            grid_s=32,
            threshold_w=THRESHOLD_W,
            phase_share=_SPLIT_RANGE,
        )
    )
    stamped = _with_basis(stamped, "whole")
    # State b: legacy phase-gated on another power level (claims no row).
    b_data = switched_artefact(
        "sig-mixed",
        rise=(3900.0, 4000.0, 4100.0),
        fall=(-4100.0, -4000.0, -3900.0),
        dur=(60.0, 120.0, 300.0),
        plateau=(3900.0, 4000.0, 4100.0),
        grid_s=32,
        threshold_w=THRESHOLD_W,
        phase_share=({"l1": (0.05, 0.15), "l2": (0.05, 0.15), "l3": (0.75, 0.85)}),
    )
    b_state = b_data["states"][0]
    b_state["name"] = "b"
    data = stamped.to_dict()
    data["states"][0]["name"] = "a"
    data["states"].append(b_state)
    mixed = SignatureArtefact.from_dict(data)

    entry = _device(mixed, table)

    assert entry["reason"] == "gated"
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert [st.name for st in art.states] == ["a", "b"]
    a_state = art.states[0]
    assert a_state.share_basis == "whole"
    assert a_state.phase_share is not None
    assert a_state.phase_share["l1"] == (0.48, 0.52)
    # b was fitted from no row and keeps its legacy state unchanged.
    assert art.states[1].share_basis is None
    assert art.states[1].phase_share == (
        {"l1": (0.05, 0.15), "l2": (0.05, 0.15), "l3": (0.75, 0.85)}
    )


# --------------------------------------------------------------------------- #
# DET-13 (D-31): the corrected-range refit re-grids on a measured new grid
# --------------------------------------------------------------------------- #


def test_regrid_range_refit_device_re_stamps_the_measured_grid() -> None:
    """A legacy 30 s device refitted from a 10 s table takes the new grid (DET-13)."""
    current = _legacy(grid_s=30)
    table = _table(5, 2)

    entry = _device(current, table, grid_s=10)

    assert entry["reason"] == "gated", entry
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.extraction["grid_s"] == 10
    assert art.extraction["edge_threshold_w"] == current.extraction["edge_threshold_w"]
    assert "regrid" not in art.provenance
    assert "regrid_reason" not in art.provenance


def test_regrid_range_refit_device_stamps_identically_to_the_shared_refit() -> None:
    """The same table through range_refit_device and refit_device_ranges stamps the same."""
    current = _legacy(grid_s=30)
    table = _table(5, 2)

    entry = _device(current, table, grid_s=10)
    shared, record = worker.refit_device_ranges(
        current, table, THRESHOLD_W, provenance={"source": "phase_range"}, grid_s=10
    )

    assert shared is not None
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.extraction == shared.extraction
    assert art.extraction["grid_s"] == 10
    assert record["states_refitted"] == entry["states_refitted"]


def test_regrid_range_refit_device_keeps_the_old_grid_below_three_rows() -> None:
    """A state that keeps its old boxes (0 rows) keeps the old stamp (D-31 guard)."""
    current = _legacy(grid_s=30)
    second = _legacy(grid_s=30, rise=(3900.0, 4000.0, 4100.0))
    data = current.to_dict()
    second_state = second.to_dict()["states"][0]
    second_state["name"] = "b"
    data["states"].append(second_state)
    current = SignatureArtefact.from_dict(data)

    entry = _device(current, _table(5, 2), grid_s=10)

    assert entry["reason"] == "gated", entry
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.extraction == current.extraction
    assert art.extraction["grid_s"] == 30
    assert art.provenance["regrid"] == "kept_old_grid"
    assert art.provenance["regrid_reason"] == "state_without_rows"


def test_regrid_range_refit_device_with_the_same_grid_keeps_the_extraction() -> None:
    """grid_s equal to the stored grid gives today's extraction with no regrid key."""
    current = _legacy(grid_s=30)

    entry = _device(current, _table(5, 2), grid_s=30)

    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.extraction == current.extraction
    assert "regrid" not in art.provenance


# --------------------------------------------------------------------------- #
# range_refit stage over a synthetic buffer
# --------------------------------------------------------------------------- #

_END_MS = int(datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
_DAYS = 3
_DAY_BOUNDS = utc_day_bounds(_END_MS, _DAYS)


@pytest.fixture(scope="module")
def phase_buffer(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("range_refit_synth")
    path = root / "buf_phase.sqlite"
    spec = SynthSpec(
        days=_DAYS,
        interval_s=(30.0, 30.0),
        phases=True,
        kettle_per_day=(3, 3),
    )
    data = build_buffer(path, spec, _END_MS)
    return SimpleNamespace(path=path, data=data, root=root)


def _job(
    stage_dir: Path,
    buf: SimpleNamespace,
    *,
    phase_channels: bool = True,
    devices: list[dict[str, Any]] | None = None,
    tombstones: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    first_dt = datetime.fromtimestamp(_DAY_BOUNDS[0] / 1000.0, tz=timezone.utc)
    if devices is None:
        devices = [
            {
                "device_uuid": "dev-a",
                "signature_id": "sig-main",
                "current": _legacy(phase_share=_LEGACY_RANGE).to_dict(),
            }
        ]
    channels: dict[str, int] = {}
    if phase_channels:
        channels = {
            "l1": int(buf.data.channel_ids[ENTITY_L1]),
            "l2": int(buf.data.channel_ids[ENTITY_L2]),
            "l3": int(buf.data.channel_ids[ENTITY_L3]),
        }
    job: dict[str, Any] = {
        "buffer_path": str(buf.path),
        "stage_dir": str(stage_dir),
        "grid_s": 30,
        "day_bounds_ms": list(_DAY_BOUNDS),
        "first_weekday": first_dt.weekday(),
        "holdout_calendar_days": 0,
        "train_fraction": 0.7,
        "enabled_event_types": ["step", "cycle_shape", "continuous"],
        "metered_channels": [],
        "phase_channels": channels,
        "validated": False,
        "devices": devices,
    }
    if tombstones:
        job["tombstones"] = tombstones
    return job


def _read_result(stage_dir: Path) -> dict[str, Any]:
    import json

    return json.loads((stage_dir / "range_refit.json").read_text(encoding="utf-8"))


def test_stage_registration_and_outputs() -> None:
    """range_refit sits right after capture_refit, before validate; the last
    two stages stay backfill and bundle."""
    stages = worker.STAGES
    assert stages.index("range_refit") == stages.index("capture_refit") + 1
    assert stages.index("range_refit") < stages.index("validate")
    assert stages[-2:] == ("backfill", "bundle")
    assert "range_refit" in worker.STAGES
    out = worker.stage_outputs(
        "range_refit",
        {"stage_dir": "s", "result": "s/range_refit.json", "n_devices": 2},
    )
    assert out == {
        "stage_dir": "s",
        "result": "s/range_refit.json",
        "n_devices": 2,
    }
    assert worker.run_stage("range_refit", _job_stub())["n_devices"] == 0


def _job_stub() -> dict[str, Any]:
    # An empty device list needs no buffer: the stage returns an empty result.
    import tempfile

    return {"stage_dir": tempfile.mkdtemp(prefix="range_refit_empty"), "devices": []}


def test_stage_offers_a_gated_stamped_proposal(
    phase_buffer: SimpleNamespace, tmp_path: Path
) -> None:
    stage_dir = tmp_path / "stage"
    result = worker.range_refit(_job(stage_dir, phase_buffer))

    assert result["n_devices"] == 1
    assert result["result"] == str(stage_dir / "range_refit.json")
    payload = _read_result(stage_dir)
    entry = payload["devices"][0]
    assert entry["device_uuid"] == "dev-a"
    assert entry["reason"] == "gated", entry
    assert entry["passed"] is True
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.states[0].share_basis == "whole"
    assert art.states[0].phase_share is not None
    assert art.provenance["source"] == "phase_range"
    assert art.provenance["phase_check_dropped"] == []
    assert entry["artefact"]["proposal_gate"]["basis"]


def test_stage_regrid_uses_the_table_grid_only_when_the_job_says_measured(
    phase_buffer: SimpleNamespace, tmp_path: Path
) -> None:
    """DET-13: range_refit passes the table's grid only for grid_measured True."""
    measured = _job(tmp_path / "measured", phase_buffer)
    measured["grid_measured"] = True
    worker.range_refit(measured)
    entry = _read_result(tmp_path / "measured")["devices"][0]
    assert entry["reason"] == "gated", entry
    art = SignatureArtefact.from_dict(entry["artefact"])
    assert art.extraction["grid_s"] == 30
    assert "regrid" not in art.provenance

    for label, flag in (("absent", None), ("false", False)):
        job = _job(tmp_path / label, phase_buffer)
        if flag is not None:
            job["grid_measured"] = flag
        worker.range_refit(job)
        entry = _read_result(tmp_path / label)["devices"][0]
        art = SignatureArtefact.from_dict(entry["artefact"])
        assert art.extraction["grid_s"] == 32
        assert "regrid" not in art.provenance


def test_stage_without_phase_channels_gives_no_proposal_and_succeeds(
    phase_buffer: SimpleNamespace, tmp_path: Path
) -> None:
    stage_dir = tmp_path / "stage"
    result = worker.range_refit(_job(stage_dir, phase_buffer, phase_channels=False))

    assert result["n_devices"] == 1
    entry = _read_result(stage_dir)["devices"][0]
    assert entry["reason"] == "no_phase_data"
    assert entry["artefact"] is None


def test_stage_processes_devices_in_uuid_order_and_is_deterministic(
    phase_buffer: SimpleNamespace, tmp_path: Path
) -> None:
    devices = [
        {
            "device_uuid": "dev-b",
            "signature_id": "sig-b",
            "current": _legacy(phase_share=_LEGACY_RANGE, signature_id="sig-b").to_dict(),
        },
        {
            "device_uuid": "dev-a",
            "signature_id": "sig-a",
            "current": _legacy(phase_share=_LEGACY_RANGE, signature_id="sig-a").to_dict(),
        },
    ]
    job = _job(tmp_path / "first", phase_buffer, devices=devices)
    worker.range_refit(job)
    first_bytes = (tmp_path / "first" / "range_refit.json").read_bytes()
    order = [d["device_uuid"] for d in _read_result(tmp_path / "first")["devices"]]
    assert order == ["dev-a", "dev-b"]

    job2 = _job(tmp_path / "second", phase_buffer, devices=list(reversed(devices)))
    worker.range_refit(job2)
    second_bytes = (tmp_path / "second" / "range_refit.json").read_bytes()
    assert second_bytes == first_bytes


def test_stage_dismissed_runs_never_enter_the_union(
    phase_buffer: SimpleNamespace, tmp_path: Path
) -> None:
    base_dir = tmp_path / "base"
    worker.range_refit(_job(base_dir, phase_buffer))
    base_union = _read_result(base_dir)["devices"][0]["n_union"]
    assert base_union > 0

    run_start, run_end = phase_buffer.data.kettle_runs[0]
    tombstone = {
        "id": "dismissed-run",
        "start_ms": int(run_start),
        "dur_s": float(run_end - run_start) / 1000.0,
        "step_ms": _STEP_MS,
    }
    dismissed_dir = tmp_path / "dismissed"
    worker.range_refit(
        _job(dismissed_dir, phase_buffer, tombstones=[tombstone])
    )
    dismissed_entry = _read_result(dismissed_dir)["devices"][0]
    assert dismissed_entry["reason"] == "gated"
    assert dismissed_entry["n_union"] == base_union - 1


def test_one_failing_device_does_not_stop_the_stage(
    phase_buffer: SimpleNamespace, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A device that raises yields an error entry for that device only (WR-01);
    the entry names the exception's type, never its message."""
    devices = [
        {
            "device_uuid": uuid,
            "signature_id": f"sig-{uuid}",
            "current": _legacy(
                phase_share=_LEGACY_RANGE, signature_id=f"sig-{uuid}"
            ).to_dict(),
        }
        for uuid in ("dev-a", "dev-b")
    ]
    real = worker.range_refit_device

    def _first_one_raises(*args: Any, **kwargs: Any) -> dict[str, object]:
        if kwargs["device_uuid"] == "dev-a":
            raise KeyError("value that must not reach the result")
        return real(*args, **kwargs)

    monkeypatch.setattr(worker, "range_refit_device", _first_one_raises)
    stage_dir = tmp_path / "stage"

    result = worker.range_refit(_job(stage_dir, phase_buffer, devices=devices))

    assert result["n_devices"] == 2
    failed, kept = _read_result(stage_dir)["devices"]
    assert failed == {
        "device_uuid": "dev-a",
        "signature_id": "sig-dev-a",
        "reason": "error",
        "error": "KeyError",
        "passed": False,
        "proposed_S": None,
        "active_S": None,
        "basis": None,
        "artefact": None,
        "n_union": 0,
        "states_refitted": 0,
        "phase_check_dropped": [],
    }
    assert kept["device_uuid"] == "dev-b"
    assert kept["reason"] == "gated", kept
    assert kept["artefact"] is not None
