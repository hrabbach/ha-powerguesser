"""Parity: the replay mirror against the real hub (plan 25-02, Task 2).

The same scripted states are driven through the real hub (``hass``,
``freezer``, the confirmed device runtime) and through
``engine.validation.livechain.LiveChain``. Device power must be equal exactly
and cumulative energy equal to floating-point noise at every 10 s tick.

**A difference is a fault of the mirror.** Fix ``livechain.py``, never the hub,
the devices module or the expectation.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
import math
from typing import Any

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed_exact

from custom_components.powerguesser.const import (
    BUFFER_DIR,
    BUFFER_FILE,
    CONF_INVERT_PHASES,
    CONF_PHASE_L1,
    CONF_PHASE_L2,
    CONF_PHASE_L3,
    PROFILE_STORE_KEY,
)
from custom_components.powerguesser.devices import DeviceRuntime
from custom_components.powerguesser.hub import PowerGuesserHub, parse_watts
from custom_components.powerguesser.engine.detect.stream import GridResampler
from custom_components.powerguesser.engine.reader import open_readonly
from custom_components.powerguesser.engine.settle import SettleAligner
from custom_components.powerguesser.engine.validation import livechain
from custom_components.powerguesser.engine.validation.livechain import (
    LiveChain,
    compile_model_set,
)

from tests.conftest import (
    async_advance,
    async_confirm_candidate,
    async_flush_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    record_publishes,
    seed_candidates,
    seed_profiles,
)
from tests.ha.test_device_detection import _pin_grid, _tick
from tests.ha.test_program_devices import _program_candidate

GRID_S = 30
TICK_S = 10
ENTITY_GRID = "sensor.grid_power"
ENTITY_SOLAR = "sensor.solar_power"
ENTITY_BATTERY = "sensor.battery_power"
ENTITY_PLUG = "sensor.washer_power"
PHASE_IDS = ("sensor.l1_power", "sensor.l2_power", "sensor.l3_power")
BASE_GRID = 500.0
BASE_SOLAR = 300.0
BASE_BATTERY = -100.0
RUN_W = 2000.0
PLUG_W = 1200.0
PHASE_RUN_W = 2500.0
RUN_ONE = (3, 4, 5)
RUN_TWO = (22, 23, 24)
SOLAR_OUT = (7, 8)
PLUG_ON = (23, 24)
CYCLES = 30


def _aligned_move(freezer: Any) -> None:
    """Move the freezer onto the next epoch multiple of the detector grid."""
    now = dt_util.utcnow().timestamp()
    freezer.move_to(dt_util.utc_from_timestamp(math.ceil(now / GRID_S) * GRID_S))


def _now() -> float:
    return dt_util.utcnow().timestamp()


class _Parity:
    """Drives one state to both sides and compares at every tick."""

    def __init__(
        self, hass: HomeAssistant, freezer: Any, entry: ConfigEntry, chain: LiveChain
    ) -> None:
        self.hass = hass
        self.freezer = freezer
        self.entry = entry
        self.chain = chain
        self.devices = entry.runtime_data.devices
        self.previous: dict[str, Any] = {}
        self.ticks = 0
        self.compared = 0
        self.live_power_seen: dict[str, float] = {}
        self.mirror_power_seen: dict[str, float] = {}
        self.live_unknown_seen: set[str] = set()
        self.mirror_unknown_seen: set[str] = set()

    async def set(self, entity_id: str, value: Any) -> None:
        """One state write, mirrored to the chain as one buffered row."""
        async_set_power(self.hass, entity_id, value)
        await self.hass.async_block_till_done()
        w = parse_watts(self.hass.states.get(entity_id))
        before = self.previous.get(entity_id, livechain.NO_PREVIOUS)
        self.chain.on_row(_now(), entity_id, w, livechain.row_is_re_report(before, w))
        self.previous[entity_id] = w

    async def tick(self) -> None:
        """One 10 s tick on both sides, then the comparison."""
        await _tick(self.hass, self.freezer, TICK_S)
        self.chain.on_tick(_now())
        self.ticks += 1
        self._compare()

    def _compare(self) -> None:
        if not self.chain.steps or self.devices._detector is None:
            return
        live_power = dict(self.devices._device_w)
        live_energy = dict(self.devices._energy_wh)
        mirror_power = dict(self.chain.steps[-1].result.device_w)
        mirror_energy: dict[str, float] = {}
        for step in self.chain.steps:
            for key, delta in step.result.energy_wh_delta.items():
                if delta > 0.0:
                    mirror_energy[key] = mirror_energy.get(key, 0.0) + delta
        keys = sorted(
            set(live_power) | set(mirror_power) | set(live_energy) | set(mirror_energy)
        )
        for key in keys:
            assert live_power.get(key, 0.0) == mirror_power.get(key, 0.0), (
                f"device power of {key} differs at tick {self.ticks}"
            )
            assert live_energy.get(key, 0.0) == pytest.approx(
                mirror_energy.get(key, 0.0), abs=1e-6
            ), f"energy of {key} differs at tick {self.ticks}"
            self.live_power_seen[key] = max(
                self.live_power_seen.get(key, 0.0), live_power.get(key, 0.0)
            )
            self.mirror_power_seen[key] = max(
                self.mirror_power_seen.get(key, 0.0), mirror_power.get(key, 0.0)
            )
        self.live_unknown_seen |= self.live_unknown
        self.mirror_unknown_seen |= self.mirror_unknown
        self.compared += 1

    @property
    def live_unknown(self) -> set[str]:
        detector = self.devices._detector
        return set() if detector is None else set(detector.unknown)

    @property
    def mirror_unknown(self) -> set[str]:
        return set() if not self.chain.steps else set(self.chain.steps[-1].result.unknown)


def _build_chain(entry: ConfigEntry, *, phases: bool, invert: bool) -> LiveChain:
    """The mirror of the live hub at this moment, seeded as the hub seeds it."""
    hub = entry.runtime_data
    devices = hub.devices
    grid_s, _enabled, suppress = devices._profile_settings()
    model_set = compile_model_set(devices._devices, grid_s)
    assert model_set.models, "the parity test confirmed no model"
    chain = LiveChain(
        hub.model,
        schedule=[(None, model_set)],
        plug_ids=hub.model.metered_entity_ids,
        phase_ids=PHASE_IDS if phases else (),
        phase_invert=bool(invert),
        grid_s=grid_s,
        suppress_alignment=suppress,
    )
    # hub.py:529-544: the rebuild seeds every metered entity from its state and
    # hands every gross entity's held state to the aligner; the phase entities
    # are read from their states at every publish (hub.py:773-792).
    for eid in hub.model.metered_entity_ids:
        chain.seed_plug(eid, parse_watts(hub.hass.states.get(eid)))
    for eid in chain.phase_ids:
        chain.seed_phase(eid, parse_watts(hub.hass.states.get(eid)))
    for eid in hub.model.gross_entity_ids:
        state = hub.hass.states.get(eid)
        ts = state.last_reported_timestamp if state is not None else _now()
        chain.seed_gross(eid, parse_watts(state), ts)
    # hub.py:451-464: the rebuild restores each profiler (median, p90, mode)
    # from the profile store; the mirror seeds the same three fields.
    for eid, entry_data in getattr(hub, "_stored_profiles", {}).items():
        if isinstance(entry_data, dict):
            chain.seed_profile(
                eid,
                entry_data.get("median_s"),
                entry_data.get("p90_s"),
                entry_data.get("mode"),
            )
    return chain


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    candidates: Sequence[dict[str, Any]],
    *,
    phases: bool,
    invert: bool,
) -> ConfigEntry:
    """Set up the entry, pin the grid, confirm the candidates and map phases."""
    seed_candidates(hass_storage, list(candidates))
    energy_manager.data = std_prefs
    async_set_power(hass, ENTITY_GRID, BASE_GRID)
    async_set_power(hass, ENTITY_SOLAR, BASE_SOLAR)
    async_set_power(hass, ENTITY_BATTERY, BASE_BATTERY)
    async_set_power(hass, ENTITY_PLUG, 0)
    for eid in PHASE_IDS:
        async_set_power(hass, eid, 0)
    _aligned_move(freezer)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    for candidate in candidates:
        await async_confirm_candidate(
            hass, entry, str(candidate["signature_id"]), str(candidate["label"])
        )
    if phases:
        options = dict(entry.options)
        options[CONF_PHASE_L1] = PHASE_IDS[0]
        options[CONF_PHASE_L2] = PHASE_IDS[1]
        options[CONF_PHASE_L3] = PHASE_IDS[2]
        if invert:
            options[CONF_INVERT_PHASES] = True
        hass.config_entries.async_update_entry(entry, options=options)
        await hass.async_block_till_done()
    return entry


async def _drive_cycles(driver: _Parity, *, phases: bool) -> None:
    """Thirty 30 s cycles: three sources on one rhythm, a plug on its own beat."""
    for cycle in range(CYCLES):
        run = cycle in RUN_ONE or cycle in RUN_TWO
        for slot in range(3):
            if slot == 0:
                await driver.set(ENTITY_GRID, BASE_GRID + (RUN_W if run else 0.0))
                if phases:
                    # Only L3 carries the run, so the artefact's L3 share box
                    # (0.9 to 1.0) is met exactly.
                    await driver.set(PHASE_IDS[0], 0.0)
                    await driver.set(PHASE_IDS[1], 0.0)
                    await driver.set(PHASE_IDS[2], PHASE_RUN_W if run else 0.0)
            elif slot == 1:
                await driver.set(
                    ENTITY_SOLAR,
                    "unavailable" if cycle in SOLAR_OUT else BASE_SOLAR,
                )
                await driver.set(ENTITY_PLUG, PLUG_W if cycle in PLUG_ON else 0.0)
            else:
                await driver.set(ENTITY_BATTERY, BASE_BATTERY)
            await driver.tick()


@pytest.mark.parametrize(
    ("phases", "invert"),
    [(False, False), (True, False), (True, True)],
    ids=["no-phases", "phases", "phases-inverted"],
)
async def test_the_mirror_matches_the_hub_at_every_tick(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    phases: bool,
    invert: bool,
) -> None:
    """Device power and energy are equal at every 10 s tick (D-21)."""
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    if phases:
        candidate["states"][0]["phase_share"] = {"l3": [0.9, 1.0]}
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=phases,
        invert=invert,
    )
    chain = _build_chain(entry, phases=phases, invert=invert)
    driver = _Parity(hass, freezer, entry, chain)
    await _drive_cycles(driver, phases=phases)

    assert driver.ticks == CYCLES * 3
    assert driver.compared > 20, "too few ticks were comparable"
    assert driver.chain.steps, "the mirror drained no grid point"
    assert any(value > 0.0 for value in driver.mirror_power_seen.values()), (
        "the mirror never showed device power: the scripted run was not detected "
        f"(mirror={driver.mirror_power_seen} live={driver.live_power_seen} "
        f"steps={len(driver.chain.steps)} unknown={sorted(driver.live_unknown)} "
        f"residual={[round(step.value, 1) for step in driver.chain.steps][:36]} "
        f"phases={[step.phases for step in driver.chain.steps][:36]})"
    )
    assert driver.mirror_power_seen == driver.live_power_seen


@pytest.mark.parametrize("median_s", [30.0, 0.0055], ids=["real", "dropped"])
async def test_a_restored_profile_keeps_the_mirror_in_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    median_s: float,
) -> None:
    """A profile the hub restores from the store is mirrored (hub.py:451-464).

    Both sides drop a stored median of milliseconds and keep its mode (issue #1).
    """
    hass_storage[PROFILE_STORE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                ENTITY_GRID: {
                    "median_s": median_s,
                    "p90_s": 31.0,
                    "mode": "re_reporting",
                },
            }
        },
    }
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    assert ENTITY_GRID in hub._stored_profiles, "the hub did not load the profile store"

    chain = _build_chain(entry, phases=False, invert=False)
    assert chain.profilers[ENTITY_GRID].median_s == hub.profilers[ENTITY_GRID].median_s
    assert chain.profilers[ENTITY_GRID].mode == hub.profilers[ENTITY_GRID].mode
    driver = _Parity(hass, freezer, entry, chain)
    await _drive_cycles(driver, phases=False)

    assert chain.profilers[ENTITY_GRID].mode == hub.profilers[ENTITY_GRID].mode
    assert (
        chain.profilers[ENTITY_GRID].stale_after_s()
        == hub.profilers[ENTITY_GRID].stale_after_s()
    )
    assert driver.mirror_power_seen == driver.live_power_seen


@pytest.mark.parametrize(
    ("polls", "cleared"),
    [
        pytest.param((501.0, 502.0, 503.0, 504.0), True, id="cleared"),
        pytest.param((510.0, 510.0, 510.0, 510.0), False, id="confirmed"),
    ],
)
async def test_the_mirror_follows_the_hub_through_the_trial_of_a_stored_class(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    polls: tuple[float, ...],
    cleared: bool,
) -> None:
    """The same rows give the same class on both sides (D-24 as amended, issue #1).

    The grid's stored re_reporting class is on trial: three unchanged polls confirm
    it, otherwise a silence longer than its 75 s timeout that ends in a new value
    clears it. The battery writes three times per change and stays on_change.
    """
    hass_storage[PROFILE_STORE_KEY] = {
        "version": 1,
        "minor_version": 1,
        "key": PROFILE_STORE_KEY,
        "data": {
            "sources": {
                ENTITY_GRID: {"median_s": 30.0, "p90_s": 31.0, "mode": "re_reporting"},
            }
        },
    }
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    driver = _Parity(hass, freezer, entry, chain)
    tracked = (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY, ENTITY_PLUG)

    def same_class() -> None:
        for eid in tracked:
            assert chain.modes[eid].re_reporting == hub.modes[eid].re_reporting, (
                f"{eid} differs at tick {driver.ticks}"
            )

    async def battery_change(value: float) -> None:
        for _ in range(3):
            await driver.set(ENTITY_BATTERY, value)
            freezer.tick(timedelta(milliseconds=5))

    for index, w in enumerate(polls):
        await driver.set(ENTITY_GRID, w)
        if index % 2 == 0:
            await battery_change(BASE_BATTERY - 10.0 * (index + 1))
        same_class()
        for _ in range(3):
            await driver.tick()
            same_class()
    assert hub.modes[ENTITY_GRID].re_reporting is True

    # 90 s of silence, then a new value of both sources.
    for _ in range(6):
        await driver.tick()
        same_class()
    await driver.set(ENTITY_GRID, 900.0)
    await battery_change(BASE_BATTERY - 100.0)
    same_class()
    for _ in range(3):
        await driver.tick()
        same_class()

    assert hub.modes[ENTITY_GRID].re_reporting is not cleared
    assert hub.modes[ENTITY_BATTERY].re_reporting is False
    assert driver.mirror_power_seen == driver.live_power_seen


async def test_the_mirror_matches_the_hub_for_a_preview_program_device(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A preview-marked program device next to a switched one stays in parity."""
    program = _program_candidate(
        "sig-dishwasher", "Dishwasher", [(3000.0, 4), (500.0, 3)]
    )
    program["scores"]["validated"] = False  # the confirm marks the record preview
    switched = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [program, switched],
        phases=False,
        invert=False,
    )
    previewed = [
        uuid
        for uuid, rec in entry.runtime_data.devices._devices.items()
        if rec.get("preview")
    ]
    assert previewed, "the program record carries no preview marker"

    chain = _build_chain(entry, phases=False, invert=False)
    driver = _Parity(hass, freezer, entry, chain)

    async def step(level: float) -> None:
        """One detector grid step: write the sources, then three 10 s ticks."""
        await driver.set(ENTITY_GRID, BASE_GRID + level)
        await driver.set(ENTITY_SOLAR, BASE_SOLAR)
        await driver.set(ENTITY_BATTERY, BASE_BATTERY)
        await driver.set(ENTITY_PLUG, 0.0)
        for _ in range(3):
            await driver.tick()

    # Settle the interval profiler at the target cadence, as a live install does.
    for _ in range(21):
        await step(0.0)
    # One sample per program sample, ending with base-load samples (the trailing
    # samples carry the matched terminal fall): a switched run, a recognised
    # program run, then a run whose second stage diverges out of its box.
    sequence = (
        [2000.0] * 4
        + [0.0] * 4
        + [3000.0, 3000.0, 3000.0, 3000.0, 500.0, 500.0, 500.0, 0.0, 0.0, 0.0]
        + [3000.0] * 5
        + [3000.0] * 4
        + [0.0] * 3
    )
    for level in sequence:
        await step(level)

    assert driver.compared > 5
    assert driver.live_unknown_seen == driver.mirror_unknown_seen
    assert driver.mirror_unknown_seen, (
        "the diverging run never reached the unknown state "
        f"(powers={driver.mirror_power_seen})"
    )
    assert any(value > 0.0 for value in driver.mirror_power_seen.values()), (
        f"no device ever showed power (powers={driver.mirror_power_seen})"
    )


# 0.8.2, GitHub issue #1 follow-up (debug session interval-stale-reporting-srcs):
# 30 s cycles of the solar by day (21 deltas publish its median, so its timeout is
# 75 s), silent at 0 W by night (eight timeouts) and back in the morning.
DAY_CYCLES = 22
NIGHT_CYCLES = 20
MORNING_CYCLES = 3


def _alignment(aligner: SettleAligner, now: float) -> tuple[Any, ...]:
    """What decides gross availability and publication at one tick."""
    status = aligner.status(now)
    return (
        status.blocking,
        status.stale_sources,
        status.on_change_sources,
        status.solar_unavailable,
        None if status.emit_ts is None else round(status.emit_ts * 1000),
    )


def _buffer_rows(path: str, from_ms: int) -> list[tuple[int, str, float | None]]:
    """The buffered rows from ``from_ms`` on, as scripts/replay_score.py reads them."""
    conn = open_readonly(path)
    try:
        entity_of = {
            int(ch): str(eid)
            for ch, eid in conn.execute("SELECT id, entity_id FROM channels")
        }
        rows: list[tuple[int, str, float | None]] = []
        for ts, ch, w in conn.execute(
            "SELECT ts, ch, w FROM samples WHERE ts >= ? ORDER BY ts, ch", (from_ms,)
        ):
            eid = entity_of.get(int(ch))
            if eid is not None:
                rows.append((int(ts), eid, None if w is None else float(w)))
        return rows
    finally:
        conn.close()


def _replay_at_ticks(
    chain: LiveChain,
    rows: Sequence[tuple[int, str, float | None]],
    tick_times: Sequence[float],
) -> list[tuple[Any, ...]]:
    """Replay buffered rows through the mirror, ticking at the hub's own tick times.

    The rows are inferred as re-reports exactly as ``livechain.replay_rows`` does;
    a row stamped at a tick's time was written after that tick.
    """
    previous: dict[str, Any] = {}
    statuses: list[tuple[Any, ...]] = []
    index = 0
    for now in tick_times:
        now_ms = round(now * 1000)
        while index < len(rows) and rows[index][0] < now_ms:
            ts_ms, eid, w = rows[index]
            before = previous.get(eid, livechain.NO_PREVIOUS)
            previous[eid] = w
            chain.on_row(ts_ms / 1000.0, eid, w, livechain.row_is_re_report(before, w))
            index += 1
        chain.on_tick(now)
        statuses.append(_alignment(chain.aligner, now))
    assert index == len(rows), "rows after the last tick were not replayed"
    return statuses


async def test_a_buffer_replay_matches_the_hub_through_a_silent_solar_night(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A solar silent at 0 W all night is held by the hub and by a replay of the buffer.

    P1 D-20 as amended on 2026-12-21: the hub holds a re-reporting solar that is
    silent at 0 W like an on-change source, so gross power stays available all
    night. The replay tools do not see the live writes, they replay the buffer
    (scripts/replay_score.py), so this case drives the hub alone, then replays the
    rows the buffer writer stored through the mirror at the hub's own tick times and
    compares the alignment status at every tick. A stale marker the writer adds for
    the held solar is read by the mirror as an unavailable solar that times out one
    timeout later, where the hub keeps gross power available.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    tick_times: list[float] = []
    live: list[tuple[Any, ...]] = []

    async def write(entity_id: str, value: float) -> None:
        async_set_power(hass, entity_id, value)
        await hass.async_block_till_done()

    async def tick() -> None:
        await _tick(hass, freezer, TICK_S)
        tick_times.append(_now())
        live.append(_alignment(hub.aligner, tick_times[-1]))

    async def cycle(solar_w: float | None) -> None:
        """A tick before each write: grid, solar (None: silent), battery.

        The first values differ from the seeded states, so the first row of each
        source is a change on both sides.
        """
        await tick()
        await write(ENTITY_GRID, BASE_GRID + 10.0)
        await tick()
        if solar_w is not None:
            await write(ENTITY_SOLAR, solar_w)
        await tick()
        await write(ENTITY_BATTERY, BASE_BATTERY - 10.0)

    for _ in range(DAY_CYCLES):
        await cycle(BASE_SOLAR + 10.0)
    assert hub.modes[ENTITY_SOLAR].re_reporting is True
    assert hub.profilers[ENTITY_SOLAR].stale_after_s() == pytest.approx(75.0)
    await cycle(0.0)
    night_from = len(live)
    for _ in range(NIGHT_CYCLES):
        await cycle(None)
    night = live[night_from:]
    for _ in range(MORNING_CYCLES):
        await cycle(BASE_SOLAR + 20.0)
    await tick()

    # The hub holds the silent solar: gross power is never blocked at night.
    assert all(status[0] == () for status in night)
    assert all(status[1] == () for status in night)
    assert any(status[2] == (ENTITY_SOLAR,) for status in night)

    await async_flush_buffer(hass, entry)
    rows = await hass.async_add_executor_job(
        _buffer_rows, hass.config.path(BUFFER_DIR, BUFFER_FILE), round(tick_times[0] * 1000)
    )
    assert rows, "the buffer holds no row of the drive"
    mirror = _replay_at_ticks(chain, rows, tick_times)

    assert chain.modes[ENTITY_SOLAR].re_reporting is True
    for index, (hub_status, mirror_status) in enumerate(zip(live, mirror, strict=True)):
        assert mirror_status == hub_status, (
            f"tick {index} (night from {night_from}): hub {hub_status} "
            f"mirror {mirror_status}"
        )


async def test_a_buffer_replay_matches_the_hub_through_a_night_with_an_unavailable_solar(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A solar source unavailable all night is held by the hub and by a replay.

    P1 D-20, GitHub issue #8: the buffer holds one row without a value for the loss
    and no stale marker, and both sides count the source as 0 W until it writes again.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    tick_times: list[float] = []
    live: list[tuple[Any, ...]] = []

    async def write(entity_id: str, value: float | str) -> None:
        async_set_power(hass, entity_id, value)
        await hass.async_block_till_done()

    async def tick() -> None:
        await _tick(hass, freezer, TICK_S)
        tick_times.append(_now())
        live.append(_alignment(hub.aligner, tick_times[-1]))

    async def cycle(solar: float | str | None) -> None:
        """A tick before each write: grid, solar (None: no write), battery."""
        await tick()
        await write(ENTITY_GRID, BASE_GRID + 10.0)
        await tick()
        if solar is not None:
            await write(ENTITY_SOLAR, solar)
        await tick()
        await write(ENTITY_BATTERY, BASE_BATTERY - 10.0)

    for _ in range(DAY_CYCLES):
        await cycle(BASE_SOLAR + 10.0)
    assert hub.modes[ENTITY_SOLAR].re_reporting is True
    assert hub.profilers[ENTITY_SOLAR].stale_after_s() == pytest.approx(75.0)
    await cycle("unavailable")
    night_from = len(live)
    for _ in range(NIGHT_CYCLES):
        await cycle(None)
    night = live[night_from:]
    for _ in range(MORNING_CYCLES):
        await cycle(BASE_SOLAR + 20.0)
    await tick()

    blocked = sum(1 for status in night if status[0] != ())
    assert blocked == 0, f"the hub blocks at {blocked} of {len(night)} night ticks"
    assert all(status[1] == () for status in night)
    assert all(status[3] == (ENTITY_SOLAR,) for status in night)
    assert any(status[2] == (ENTITY_SOLAR,) for status in night)

    await async_flush_buffer(hass, entry)
    rows = await hass.async_add_executor_job(
        _buffer_rows, hass.config.path(BUFFER_DIR, BUFFER_FILE), round(tick_times[0] * 1000)
    )
    assert [w for _, eid, w in rows if eid == ENTITY_SOLAR and w is None] == [None]
    mirror = _replay_at_ticks(chain, rows, tick_times)

    for index, (hub_status, mirror_status) in enumerate(zip(live, mirror, strict=True)):
        assert mirror_status == hub_status, (
            f"tick {index} (night from {night_from}): hub {hub_status} "
            f"mirror {mirror_status}"
        )


# 0.8.2b3, GitHub issue #1 on 0.8.2b2 (debug session unmeasured-rereport-stale): ten
# minutes of a grid re-reporting every 10 s next to a battery that a startup burst
# classed re_reporting and that then writes nothing.
SILENT_BATTERY_TICKS = 60


async def test_a_buffer_replay_matches_the_hub_for_a_battery_with_no_measured_interval(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A battery classed by a startup burst, then silent, is held by both sides.

    P2 D-15 as amended by F1 on 2026-12-21: a re-reporting source with no published
    median is held like an on-change source instead of timing out, so gross power
    stays available. The hub is driven alone, then the rows the buffer writer stored
    are replayed through the mirror at the hub's own tick times. A stale marker the
    writer added for the held battery would be read by the mirror as an unavailable
    battery that blocks gross power where the hub keeps it available.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    tick_times: list[float] = []
    live: list[tuple[Any, ...]] = []

    async def write(entity_id: str, value: float) -> None:
        async_set_power(hass, entity_id, value)
        await hass.async_block_till_done()

    async def tick(seconds: int = TICK_S) -> None:
        await _tick(hass, freezer, seconds)
        tick_times.append(_now())
        live.append(_alignment(hub.aligner, tick_times[-1]))

    await tick()
    # The first values differ from the seeded states, so the first row of each source
    # is a change on both sides. The battery then writes its 0 W three more times,
    # 2 s apart: classed re_reporting with no median.
    await write(ENTITY_GRID, BASE_GRID + 10.0)
    await write(ENTITY_SOLAR, BASE_SOLAR + 10.0)
    await write(ENTITY_BATTERY, 0.0)
    for _ in range(3):
        freezer.tick(timedelta(seconds=2))
        await write(ENTITY_BATTERY, 0.0)
    assert hub.modes[ENTITY_BATTERY].re_reporting is True
    assert hub.profilers[ENTITY_BATTERY].median_s is None
    await tick(TICK_S - 6)
    for _ in range(SILENT_BATTERY_TICKS):
        await write(ENTITY_GRID, BASE_GRID + 10.0)
        await tick()

    # The hub holds the silent battery: gross power is never blocked.
    assert all(status[0] == () for status in live)
    assert all(status[1] == () for status in live)
    assert live[-1][2] == (ENTITY_BATTERY, ENTITY_SOLAR)

    await async_flush_buffer(hass, entry)
    rows = await hass.async_add_executor_job(
        _buffer_rows, hass.config.path(BUFFER_DIR, BUFFER_FILE), round(tick_times[0] * 1000)
    )
    assert rows, "the buffer holds no row of the drive"
    mirror = _replay_at_ticks(chain, rows, tick_times)

    assert chain.modes[ENTITY_BATTERY].re_reporting is True
    for index, (hub_status, mirror_status) in enumerate(zip(live, mirror, strict=True)):
        assert mirror_status == hub_status, (
            f"tick {index}: hub {hub_status} mirror {mirror_status}"
        )


# 0.8.2, GitHub issue #5 (debug session tail-gap-timeout): every source re-reports every
# 10 s, the grid with a rare long gap. D-15 as amended on 2026-12-22 splits the settle
# wait from the stale timeout: past its 10 s settle wait (its p90) the late grid is held
# and gross follows the solar and the battery; a 24 s gap sets its timeout to
# 1.2 x 24 s, which covers a later 28 s gap (2.5 x 10 s did not).
TAIL_REGULAR_PERIODS = 22
# Seconds after a period's tick at which the grid writes; None: the grid is silent.
TAIL_LEARN = (None, 7.0)
TAIL_GAP = (None, None, 1.0)


async def test_a_buffer_replay_matches_the_hub_for_a_meter_with_a_tail_of_long_gaps(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A late grid is held, not timed out, by the hub and by a replay of the buffer.

    The hub is driven alone, then the rows the buffer writer stored are replayed through
    the mirror at the hub's own tick times and the alignment is compared at every tick:
    the same settle wait and the same timeout on both sides, and no stale marker.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    tick_times: list[float] = []
    live: list[tuple[Any, ...]] = []

    async def write(entity_id: str, value: float) -> None:
        async_set_power(hass, entity_id, value)
        await hass.async_block_till_done()

    async def tick(seconds: float = TICK_S) -> None:
        await _tick(hass, freezer, seconds)
        tick_times.append(_now())
        live.append(_alignment(hub.aligner, tick_times[-1]))

    async def period(grid_at: float | None) -> None:
        """One 10 s period after a tick: solar and battery 0.5 s in, the grid at grid_at.

        The first values differ from the seeded states, so the first row of each source
        is a change on both sides.
        """
        freezer.tick(timedelta(seconds=0.5))
        await write(ENTITY_SOLAR, BASE_SOLAR + 10.0)
        await write(ENTITY_BATTERY, BASE_BATTERY - 10.0)
        if grid_at is None:
            await tick(TICK_S - 0.5)
            return
        freezer.tick(timedelta(seconds=grid_at - 0.5))
        await write(ENTITY_GRID, BASE_GRID + 10.0)
        await tick(TICK_S - grid_at)

    await tick()
    for _ in range(TAIL_REGULAR_PERIODS):
        await period(3.0)
    for grid_at in TAIL_LEARN:
        await period(grid_at)
    for _ in range(4):
        await period(3.0)
    grid = hub.profilers[ENTITY_GRID]
    before_gap = (grid.median_s, grid.p90_s, grid.stale_after_s())
    gap_from = len(live)
    for grid_at in TAIL_GAP:
        await period(grid_at)
    gap = live[gap_from - 1 : len(live)]
    for _ in range(5):
        await period(3.0)

    # The hub never times the grid out, and publishes gross while the grid is late.
    assert all(status[0] == () for status in live)
    assert all(status[1] == () for status in live)
    assert gap[-1][4] - gap[0][4] >= 17_000, f"gross was held back: {gap}"
    # Before the gap: settle wait = p90 = 10 s, timeout 1.2 x 24 s; after it 1.2 x 28 s.
    assert before_gap == pytest.approx((10.0, 10.0, 1.2 * 24.0))
    assert grid.settle_wait_s() == pytest.approx(grid.p90_s)
    assert grid.stale_after_s() == pytest.approx(1.2 * 28.0)

    await async_flush_buffer(hass, entry)
    rows = await hass.async_add_executor_job(
        _buffer_rows, hass.config.path(BUFFER_DIR, BUFFER_FILE), round(tick_times[0] * 1000)
    )
    assert rows, "the buffer holds no row of the drive"
    assert [row for row in rows if row[1] == ENTITY_GRID and row[2] is None] == []
    mirror = _replay_at_ticks(chain, rows, tick_times)

    mirrored = chain.profilers[ENTITY_GRID]
    assert mirrored.settle_wait_s() == pytest.approx(grid.settle_wait_s(), abs=1e-3)
    assert mirrored.stale_after_s() == pytest.approx(grid.stale_after_s(), abs=1e-3)
    for index, (hub_status, mirror_status) in enumerate(zip(live, mirror, strict=True)):
        assert mirror_status == hub_status, (
            f"tick {index} (gap from {gap_from}): hub {hub_status} mirror {mirror_status}"
        )


async def test_a_plug_change_between_two_gross_publishes_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """The builder's "emit" rule (today's live rule) mirrors a mid-interval plug change.

    DET-08, D-03: the plug changes after a gross publish and before the next one;
    both the hub and the mirror read the plug at the gross emit time, so device
    power and energy stay equal exactly at every tick.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    chain = _build_chain(entry, phases=False, invert=False)
    driver = _Parity(hass, freezer, entry, chain)

    for cycle in range(CYCLES):
        run = cycle in RUN_ONE or cycle in RUN_TWO
        await driver.set(ENTITY_GRID, BASE_GRID + (RUN_W if run else 0.0))
        await driver.tick()
        # Gray: solar and battery re-report on the next slot; the plug changes
        # between the two gross publishes.
        await driver.set(ENTITY_SOLAR, BASE_SOLAR)
        await driver.tick()
        await driver.set(ENTITY_PLUG, PLUG_W if cycle in PLUG_ON else 0.0)
        await driver.set(ENTITY_BATTERY, BASE_BATTERY)
        await driver.tick()

    assert driver.compared > 20
    assert driver.mirror_power_seen == driver.live_power_seen
    # The mid-interval plug value reaches the detector residual: 700 + 2000 - 1200.
    assert any(
        abs(step.value - (BASE_GRID + BASE_SOLAR + BASE_BATTERY + RUN_W - PLUG_W))
        < 1e-6
        for step in driver.chain.steps
    )


async def test_a_null_plug_row_counts_zero_watts_immediately_on_the_hub_and_the_mirror(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """26-07 regression fix: the live emit rule holds no metered value.

    The plug reports a finite value and then goes unavailable. compute_snapshot
    counted a None metered value as 0 W at once; the hub's residual builder and
    the mirror's now do the same, so the residual is the full gross power again
    on both sides (the 300 s hold stays with the learning grid rule).
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    assert hub._residual_builder.hold_s == 0.0
    chain = _build_chain(entry, phases=False, invert=False)
    assert chain.builder.hold_s == 0.0
    driver = _Parity(hass, freezer, entry, chain)
    gross = BASE_GRID + BASE_SOLAR + BASE_BATTERY

    # Four cycles without the plug: started just after a grid step, every value lands
    # one step later, and the last two values below must be past the drop-out anyway.
    for cycle in range(7):
        await driver.set(ENTITY_GRID, BASE_GRID)
        await driver.tick()
        await driver.set(ENTITY_SOLAR, BASE_SOLAR)
        await driver.tick()
        await driver.set(
            ENTITY_PLUG, PLUG_W if cycle < 3 else "unavailable"
        )
        await driver.set(ENTITY_BATTERY, BASE_BATTERY)
        await driver.tick()

    assert driver.compared > 0
    assert driver.mirror_power_seen == driver.live_power_seen
    values = [step.value for step in driver.chain.steps]
    # While the plug reported 1200 W it is subtracted.
    assert any(abs(value - (gross - PLUG_W)) < 1e-6 for value in values), values
    # After the NULL row the residual is the gross again: 0 W, not the held 1200 W.
    assert any(abs(value - gross) < 1e-6 for value in values), values
    assert not any(abs(value - (gross - PLUG_W)) < 1e-6 for value in values[-2:])


async def test_the_meter_write_stream_reaches_the_hub_and_the_mirror_seam(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: Any,
) -> None:
    """R3 live seam, hub side (read-only): every write reaches the buffer.

    A gross meter written unchanged in several clusters per poll fires Home
    Assistant's ``state_reported`` event once per write; the hub's
    ``_on_state_reported`` receives each one and the buffer stores one row per
    write with its timestamp. Replaying the buffered rows through the mirror
    feeds ``ResidualBuilder.on_meter`` the same write stream, which is what the
    hub will feed in plan 26-09 from ``_on_state_changed`` and
    ``_on_state_reported``. The hub is not changed by plan 26-07.
    """
    reported_calls: list[tuple[str, int]] = []
    original_reported = PowerGuesserHub._on_state_reported

    @callback
    def spy_reported(self: Any, event: Any) -> None:
        last_reported = event.data.get("last_reported")
        if last_reported is not None:
            reported_calls.append(
                (str(event.data["entity_id"]), round(last_reported.timestamp() * 1000))
            )
        return original_reported(self, event)

    monkeypatch.setattr(PowerGuesserHub, "_on_state_reported", spy_reported)
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    await _tick(hass, freezer, TICK_S)
    reported_calls.clear()

    value = BASE_GRID + 55.0
    all_writes: list[tuple[int, float]] = []
    unchanged_writes: list[tuple[int, float]] = []
    for poll in range(3):
        for cluster in range(3):
            for _write in range(2):
                async_set_power(hass, ENTITY_GRID, value)
                await hass.async_block_till_done()
                state = hass.states.get(ENTITY_GRID)
                assert state is not None
                ts_ms = round(state.last_reported_timestamp * 1000)
                all_writes.append((ts_ms, float(value)))
                if len(all_writes) > 1:
                    unchanged_writes.append((ts_ms, float(value)))
                freezer.tick(timedelta(milliseconds=50))
            freezer.tick(timedelta(seconds=2))
        freezer.tick(timedelta(seconds=4))

    # Every unchanged write reached the hub handler once, with its timestamp.
    assert reported_calls == [
        (ENTITY_GRID, ts_ms) for ts_ms, _w in unchanged_writes
    ]
    assert len(unchanged_writes) == len(all_writes) - 1

    await async_flush_buffer(hass, entry)
    first_ms = all_writes[0][0]
    rows = await hass.async_add_executor_job(
        _buffer_rows,
        hass.config.path(BUFFER_DIR, BUFFER_FILE),
        first_ms,
    )
    grid_rows = [(ts, w) for ts, eid, w in rows if eid == ENTITY_GRID]
    assert grid_rows == [(ts, w) for ts, w in all_writes]

    # The mirror's on_meter stream equals the write stream the buffer stored.
    chain = _build_chain(entry, phases=False, invert=False)
    fed: list[tuple[str, int, float | None]] = []
    original_on_meter = chain.builder.on_meter

    def spy_on_meter(
        ts: float, entity_id: str, w: float | None, reported: bool = False
    ) -> None:
        fed.append((str(entity_id), round(float(ts) * 1000), w))
        return original_on_meter(ts, entity_id, w, reported)

    monkeypatch.setattr(chain.builder, "on_meter", spy_on_meter)
    fed.clear()
    tick_at = all_writes[-1][0] / 1000.0 + 5.0
    _replay_at_ticks(chain, rows, [tick_at])
    mirror_grid = [
        (eid, ts_ms, w) for eid, ts_ms, w in fed if eid == ENTITY_GRID
    ]
    assert mirror_grid == [
        (ENTITY_GRID, ts_ms, w) for ts_ms, w in all_writes
    ]


# 0.8.3, GitHub issue #1 on 0.8.2 (debug session on-change-settle-stall): F2 (P1 D-20
# as amended on 2026-12-22) holds a re-reporting battery that is silent at 0 W at its
# timeout like a solar; the buffer writes no stale marker for it (D1 parity).


async def test_a_buffer_replay_matches_the_hub_through_a_silent_battery_night(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A battery silent at 0 W all night is held by the hub and by a replay of the buffer.

    The battery re-reports in 30 s cycles by day (its timeout is 75 s), then writes 0 W
    and nothing more while the solar and the grid go on. The hub holds it at 0 W, so
    gross power stays available; the buffer writer adds no stale marker, so the mirror
    replaying the buffer holds it the same way at every tick.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    tick_times: list[float] = []
    live: list[tuple[Any, ...]] = []

    async def write(entity_id: str, value: float) -> None:
        async_set_power(hass, entity_id, value)
        await hass.async_block_till_done()

    async def tick() -> None:
        await _tick(hass, freezer, TICK_S)
        tick_times.append(_now())
        live.append(_alignment(hub.aligner, tick_times[-1]))

    async def cycle(battery_w: float | None) -> None:
        """A tick before each write: grid, solar, battery (None: silent)."""
        await tick()
        await write(ENTITY_GRID, BASE_GRID + 10.0)
        await tick()
        await write(ENTITY_SOLAR, BASE_SOLAR + 10.0)
        await tick()
        if battery_w is not None:
            await write(ENTITY_BATTERY, battery_w)

    for _ in range(DAY_CYCLES):
        await cycle(BASE_BATTERY - 10.0)
    assert hub.modes[ENTITY_BATTERY].re_reporting is True
    assert hub.profilers[ENTITY_BATTERY].stale_after_s() == pytest.approx(75.0)
    await cycle(0.0)
    night_from = len(live)
    for _ in range(NIGHT_CYCLES):
        await cycle(None)
    night = live[night_from:]
    for _ in range(MORNING_CYCLES):
        await cycle(BASE_BATTERY - 20.0)
    await tick()

    # The hub holds the silent battery: gross power is never blocked at night.
    assert all(status[0] == () for status in night)
    assert all(status[1] == () for status in night)
    assert any(status[2] == (ENTITY_BATTERY,) for status in night)

    await async_flush_buffer(hass, entry)
    rows = await hass.async_add_executor_job(
        _buffer_rows, hass.config.path(BUFFER_DIR, BUFFER_FILE), round(tick_times[0] * 1000)
    )
    assert rows, "the buffer holds no row of the drive"
    assert [row for row in rows if row[1] == ENTITY_BATTERY and row[2] is None] == []
    mirror = _replay_at_ticks(chain, rows, tick_times)

    assert chain.modes[ENTITY_BATTERY].re_reporting is True
    for index, (hub_status, mirror_status) in enumerate(zip(live, mirror, strict=True)):
        assert mirror_status == hub_status, (
            f"tick {index} (night from {night_from}): hub {hub_status} "
            f"mirror {mirror_status}"
        )


# The grid's 10 s polls in 20 minutes.
IDLE_POLLS = 120


async def test_a_buffer_replay_matches_the_hub_beside_a_battery_idling_at_2_w(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
) -> None:
    """A battery resting at 2 W does not take gross power away (26.2 D-12, D-08).

    The battery re-reports in 30 s cycles by day (its timeout is 75 s), then writes
    2 W and nothing more for 20 minutes while the grid writes every 10 s. The hub
    holds it at 2 W, so gross power is available at every tick; the buffer writer
    adds no stale marker, so the mirror replaying the buffer agrees at every tick.
    """
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    tick_times: list[float] = []
    live: list[tuple[Any, ...]] = []
    gross: list[str] = []

    async def write(entity_id: str, value: float) -> None:
        async_set_power(hass, entity_id, value)
        await hass.async_block_till_done()

    async def tick() -> None:
        await _tick(hass, freezer, TICK_S)
        tick_times.append(_now())
        live.append(_alignment(hub.aligner, tick_times[-1]))
        gross.append(hass.states.get("sensor.powerguesser_gross_power").state)

    for _ in range(DAY_CYCLES):
        await tick()
        await write(ENTITY_GRID, BASE_GRID + 10.0)
        await tick()
        await write(ENTITY_SOLAR, BASE_SOLAR + 10.0)
        await tick()
        await write(ENTITY_BATTERY, BASE_BATTERY - 10.0)
    assert hub.modes[ENTITY_BATTERY].re_reporting is True
    assert hub.profilers[ENTITY_BATTERY].stale_after_s() == pytest.approx(75.0)
    idle_from = len(live)
    await write(ENTITY_BATTERY, 2.0)
    for n in range(IDLE_POLLS):
        await tick()
        await write(ENTITY_GRID, BASE_GRID + 10.0 + n % 2)
        if n % 3 == 0:
            await write(ENTITY_SOLAR, BASE_SOLAR + 10.0)
    await tick()

    idle = live[idle_from:]
    assert all(status[0] == () for status in idle)
    assert all(status[1] == () for status in idle)
    assert any(status[2] == (ENTITY_BATTERY,) for status in idle)
    assert "unavailable" not in gross[idle_from:]

    await async_flush_buffer(hass, entry)
    rows = await hass.async_add_executor_job(
        _buffer_rows, hass.config.path(BUFFER_DIR, BUFFER_FILE), round(tick_times[0] * 1000)
    )
    assert rows, "the buffer holds no row of the drive"
    assert [row for row in rows if row[1] == ENTITY_BATTERY and row[2] is None] == []
    mirror = _replay_at_ticks(chain, rows, tick_times)

    for index, (hub_status, mirror_status) in enumerate(zip(live, mirror, strict=True)):
        assert mirror_status == hub_status, (
            f"tick {index} (idle from {idle_from}): hub {hub_status} "
            f"mirror {mirror_status}"
        )


async def test_compile_model_set_matches_the_live_compile(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """The same keys, the same threshold and the same two fault sets."""
    energy_manager.data = std_prefs
    runtime = object.__new__(DeviceRuntime)
    runtime._devices = {
        "confirmed": _record(_artefact(GRID_S)),
        "preview": _record(_artefact(GRID_S), preview=True),
        "unconfirmed": _record(_artefact(GRID_S), status="candidate"),
        "other-grid": _record(_artefact(31)),
        "corrupt": _record(_corrupt_artefact()),
        "no-artefact": _record(None),
    }
    live_models, live_mismatched, live_errors, live_threshold = runtime._compile_models(
        GRID_S
    )
    mirror = compile_model_set(runtime._devices, GRID_S)

    assert {model.key for model in mirror.models} == {model.key for model in live_models}
    assert {model.key for model in live_models} == {"confirmed", "preview"}
    assert set(mirror.mismatched) == set(live_mismatched) == {"other-grid"}
    assert set(mirror.errors) == set(live_errors) == {"corrupt", "no-artefact"}
    assert mirror.threshold_w == live_threshold


def _artefact(grid_s: int) -> dict:
    from tests.fixtures.detect_traces import switched_artefact

    return switched_artefact("sig", grid_s=grid_s)


def _corrupt_artefact() -> dict:
    art = _artefact(GRID_S)
    art["states"][0]["rise_w"] = {"lo": 3000.0, "p50": 2000.0, "hi": 1000.0}
    return art


def _record(
    artefact: dict | None, *, status: str = "confirmed", preview: bool = False
) -> dict:
    versions: list[dict[str, Any]] = []
    if artefact is not None:
        versions.append({"v": 1, "artefact": artefact})
    return {"status": status, "preview": preview, "active_v": 1, "versions": versions}


# -- 26.2 D-08: the publish after the quiet time -------------------------------


def _record_mirror(
    chain: LiveChain, monkeypatch: pytest.MonkeyPatch
) -> list[tuple[int, int, bool, float]]:
    """Every publish of the mirror: when, its time stamp, available, gross."""
    seen: list[tuple[int, int, bool, float]] = []
    original = chain.publish

    def _publish(ts: float) -> None:
        status = chain.aligner.status(ts)
        seen.append(
            (
                round(ts * 1000),
                round(status.emit_ts * 1000),
                not status.blocking,
                sum(status.values.values()),
            )
        )
        original(ts)

    monkeypatch.setattr(chain, "publish", _publish)
    return seen


async def test_a_tick_just_after_a_deadline_publishes_the_settled_value_first(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The tick takes a silent source as failed only after the due publish.

    The battery writes at 0 s and times out at 75 s. The grid writes a new value at
    74.7 s, due at 75.2 s; the tick runs at 75.3 s, before the timer.
    """
    seed_profiles(
        hass_storage,
        {
            ENTITY_GRID: (10.0, 10.2, "re_reporting"),
            ENTITY_BATTERY: (30.0, 31.0, "re_reporting"),
        },
    )
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    mirror = _record_mirror(chain, monkeypatch)
    live = record_publishes(hub)
    driver = _Parity(hass, freezer, entry, chain)

    await driver.set(ENTITY_BATTERY, BASE_BATTERY - 10.0)
    await driver.set(ENTITY_GRID, BASE_GRID + 10.0)
    for _ in range(7):
        await driver.tick()
        await driver.set(ENTITY_GRID, BASE_GRID + 10.0)
    await async_advance(hass, freezer, 4.0)
    chain.release_due(_now())
    live.clear()
    mirror.clear()

    freezer.tick(timedelta(seconds=0.7))
    async_set_power(hass, ENTITY_GRID, BASE_GRID + 60.0)
    chain.on_row(_now(), ENTITY_GRID, BASE_GRID + 60.0)
    written_ms = round(_now() * 1000)
    assert live == [], "published at the write, without the quiet time"

    freezer.tick(timedelta(seconds=0.6))
    hub._on_tick(dt_util.utcnow())
    chain.on_tick(_now())

    gross = BASE_GRID + 60.0 + BASE_SOLAR + BASE_BATTERY - 10.0
    assert [(round(s.ts * 1000), s.available) for s in live] == [
        (written_ms, True),
        (written_ms, False),
    ]
    assert live[0].gross_w == gross
    assert [(row[1], row[2]) for row in mirror] == [
        (written_ms, True),
        (written_ms, False),
    ]
    assert mirror[0][3] == gross

    await async_advance(hass, freezer, 3.0)
    chain.release_due(_now())
    assert len(live) == 2 and len(mirror) == 2


@pytest.mark.parametrize("way_in", ["timer", "write", "tick"])
async def test_a_late_settle_timer_publishes_as_of_its_deadline(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
    way_in: str,
) -> None:
    """A late publish shows the source ages of its deadline, as the mirror does.

    The set is due 0.5 s after the two writes; the hub gets to it 3 s after them,
    by the timer, by a further write or by the tick.
    """
    seed_profiles(
        hass_storage,
        {
            ENTITY_GRID: (10.0, 10.2, "re_reporting"),
            ENTITY_BATTERY: (30.0, 31.0, "re_reporting"),
        },
    )
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    hub = entry.runtime_data
    chain = _build_chain(entry, phases=False, invert=False)
    ages: list[dict[str, float]] = []
    original = chain.publish

    def _publish(ts: float) -> None:
        ages.append(dict(chain.aligner.status(ts).source_age_s))
        original(ts)

    monkeypatch.setattr(chain, "publish", _publish)
    live = record_publishes(hub)
    driver = _Parity(hass, freezer, entry, chain)

    await driver.set(ENTITY_BATTERY, BASE_BATTERY - 10.0)
    await driver.set(ENTITY_GRID, BASE_GRID + 10.0)
    await driver.tick()
    await async_advance(hass, freezer, 4.0)
    chain.release_due(_now())
    live.clear()
    ages.clear()

    for entity_id, value in (
        (ENTITY_BATTERY, BASE_BATTERY - 20.0),
        (ENTITY_GRID, BASE_GRID + 60.0),
    ):
        async_set_power(hass, entity_id, value)
        chain.on_row(_now(), entity_id, value)
    assert live == [] and ages == [], "published at the write, without the quiet time"

    if way_in == "timer":
        await async_advance(hass, freezer, 3.0)
        chain.release_due(_now())
    elif way_in == "write":
        freezer.tick(timedelta(seconds=3.0))
        async_set_power(hass, ENTITY_GRID, BASE_GRID + 90.0)
        chain.on_row(_now(), ENTITY_GRID, BASE_GRID + 90.0)
    else:
        freezer.tick(timedelta(seconds=3.0))
        hub._on_tick(dt_util.utcnow())
        chain.on_tick(_now())

    assert live and ages, "the due set was not published"
    assert live[0].source_age_s == ages[0]
    assert live[0].source_age_s[ENTITY_GRID] == 0.5


async def test_a_write_with_an_older_time_stamp_is_published_next(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The one exception to parity (26.2 D-08), pinned on both sides.

    A write that carries a time stamp older than the last deadline: the hub has
    published already and puts it into the next publish; a replay sorts by time
    stamp and puts it into the publish its time stamp belongs to.
    """
    seed_profiles(hass_storage, {ENTITY_GRID: (10.0, 10.2, "on_change")})
    candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
    entry = await _setup(
        hass,
        energy_manager,
        std_prefs,
        hass_storage,
        freezer,
        [candidate],
        phases=False,
        invert=False,
    )
    chain = _build_chain(entry, phases=False, invert=False)
    mirror = _record_mirror(chain, monkeypatch)
    live = record_publishes(entry.runtime_data)
    old_gross = BASE_GRID + 100.0 + BASE_SOLAR + BASE_BATTERY
    new_battery = BASE_BATTERY + 50.0
    new_gross = old_gross + 50.0

    freezer.tick(timedelta(seconds=10))
    start = _now()
    async_set_power(hass, ENTITY_GRID, BASE_GRID + 100.0)
    await async_advance(hass, freezer, 0.7)
    assert [s.gross_w for s in live] == [old_gross]

    attributes = dict(hass.states.get(ENTITY_BATTERY).attributes)
    hass.states.async_set(
        ENTITY_BATTERY, str(new_battery), attributes, timestamp=start + 0.4
    )
    await async_advance(hass, freezer, 11.0)
    assert [s.gross_w for s in live] == [old_gross, new_gross]

    livechain.replay_rows(
        chain,
        [(start, ENTITY_GRID, BASE_GRID + 100.0), (start + 0.4, ENTITY_BATTERY, new_battery)],
    )
    assert [(row[0], row[3]) for row in mirror if row[0] >= round(start * 1000)] == [
        (round((start + 0.9) * 1000), new_gross)
    ]


# The hub drives alone on its own 10 s ticks; its buffer is then replayed through
# the mirror at the same tick times. The device runs from poll 9 to poll 17.
QUIET_POLLS = 30
QUIET_RUN = range(9, 18)


class _QuietDrive:
    """What the hub showed at every tick and every row its detector got."""

    def __init__(self, hass: HomeAssistant, freezer: Any, monkeypatch: Any) -> None:
        """Wrap the hub's tick and the resampler before the setup."""
        self.hass = hass
        self.freezer = freezer
        self.ticks: list[float] = []
        self.live: list[tuple[Any, ...]] = []
        self.pushed: list[tuple[Any, int, float | None, tuple | None]] = []
        original_tick = PowerGuesserHub._on_tick
        original_push = GridResampler.push
        drive = self

        @callback
        def _on_tick(hub: Any, now: Any) -> None:
            original_tick(hub, now)
            drive.ticks.append(_now())
            drive.live.append(
                (
                    _alignment(hub.aligner, drive.ticks[-1]),
                    dict(hub.devices._device_w),
                    dict(hub.devices._energy_wh),
                )
            )

        def _push(
            resampler: Any, ts: float, value: float | None, phases: tuple | None = None
        ) -> None:
            drive.pushed.append((resampler, round(ts * 1000), value, phases))
            original_push(resampler, ts, value, phases)

        monkeypatch.setattr(PowerGuesserHub, "_on_tick", _on_tick)
        monkeypatch.setattr(GridResampler, "push", _push)

    async def setup(
        self,
        energy_manager: EnergyManager,
        std_prefs: dict[str, Any],
        hass_storage: dict[str, Any],
        profiles: dict[str, tuple[float, float, str]],
        monkeypatch: Any,
    ) -> None:
        """Set up hub and mirror with one confirmed switched device."""
        seed_profiles(hass_storage, profiles)
        candidate = make_switched_candidate("sig-washer", "Washer", rise_w=RUN_W)
        self.entry = await _setup(
            self.hass,
            energy_manager,
            std_prefs,
            hass_storage,
            self.freezer,
            [candidate],
            phases=False,
            invert=False,
        )
        self.hub = self.entry.runtime_data
        self.resampler = self.hub.devices._resampler
        # Keep the pinned 30 s grid: the model was learned on it.
        monkeypatch.setattr(self.hub, "_republish_profiles", lambda: None)
        self.chain = _build_chain(self.entry, phases=False, invert=False)
        self.publishes = record_publishes(self.hub)
        self.ticks.clear()
        self.live.clear()
        await self.at(_now() + 10.001)
        assert len(self.ticks) == 1

    async def at(self, when: float) -> None:
        """Move to a moment and fire the timers due by then."""
        self.freezer.move_to(dt_util.utc_from_timestamp(when))
        async_fire_time_changed_exact(self.hass, dt_util.utcnow())
        await self.hass.async_block_till_done()

    def write(self, when: float, entity_id: str, value: Any) -> None:
        """One state write at a moment, without running the loop."""
        self.freezer.move_to(dt_util.utc_from_timestamp(when))
        async_set_power(self.hass, entity_id, value)

    async def compare(self, from_ts: float) -> list[tuple[int, float | None, Any]]:
        """Replay the buffer and compare from ``from_ts`` on; return the rows."""
        await async_flush_buffer(self.hass, self.entry)
        rows = await self.hass.async_add_executor_job(
            _buffer_rows,
            self.hass.config.path(BUFFER_DIR, BUFFER_FILE),
            round(self.ticks[0] * 1000),
        )
        assert rows, "the buffer holds no row of the drive"
        previous: dict[str, Any] = {}
        energy: dict[str, float] = {}
        index = seen_steps = compared = 0
        for tick, now in enumerate(self.ticks):
            while index < len(rows) and rows[index][0] < round(now * 1000):
                ts_ms, eid, w = rows[index]
                before = previous.get(eid, livechain.NO_PREVIOUS)
                previous[eid] = w
                self.chain.on_row(
                    ts_ms / 1000.0, eid, w, livechain.row_is_re_report(before, w)
                )
                index += 1
            self.chain.on_tick(now)
            for step in self.chain.steps[seen_steps:]:
                for key, delta in step.result.energy_wh_delta.items():
                    if delta > 0.0:
                        energy[key] = energy.get(key, 0.0) + delta
            seen_steps = len(self.chain.steps)
            if now < from_ts:
                continue
            alignment, live_power, live_energy = self.live[tick]
            assert _alignment(self.chain.aligner, now) == alignment, f"tick {tick}"
            power = (
                dict(self.chain.steps[-1].result.device_w) if self.chain.steps else {}
            )
            for key in set(power) | set(live_power):
                assert live_power.get(key, 0.0) == power.get(key, 0.0), f"tick {tick}"
            for key in set(energy) | set(live_energy):
                assert live_energy.get(key, 0.0) == pytest.approx(
                    energy.get(key, 0.0), abs=1e-6
                ), f"tick {tick}"
            compared += 1
        assert compared > QUIET_POLLS - 5
        assert any(value > 0.0 for value in energy.values()), "the run was not detected"
        assert self.hub.devices._resampler is self.resampler

        from_ms = round(from_ts * 1000)

        def _rows_of(resampler: Any) -> list[tuple[int, float | None, Any]]:
            return [
                (ts, value, phases)
                for owner, ts, value, phases in self.pushed
                if owner is resampler and ts >= from_ms
            ]

        hub_rows = _rows_of(self.resampler)
        assert _rows_of(self.chain.resampler) == hub_rows
        assert len(hub_rows) > QUIET_POLLS
        grid_times = [s.grid_ts for s in self.chain.steps if s.grid_ts >= from_ts]
        assert {b - a for a, b in zip(grid_times, grid_times[1:])} == {float(GRID_S)}
        assert not any(math.isnan(s.value) for s in self.chain.steps if s.grid_ts >= from_ts)
        return hub_rows


REGULAR_SOURCES = {
    eid: (10.0, 10.5, "re_reporting")
    for eid in (ENTITY_GRID, ENTITY_SOLAR, ENTITY_BATTERY)
}


async def test_a_tick_inside_the_quiet_time_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every poll ends 0.3 s before the hub's tick: the tick is made up after it."""
    drive = _QuietDrive(hass, freezer, monkeypatch)
    await drive.setup(
        energy_manager, std_prefs, hass_storage, REGULAR_SOURCES, monkeypatch
    )
    stamps: list[tuple[int, int, float]] = []
    from_ts = 0.0

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 1:
            from_ts = tick - 1.0
        grid = BASE_GRID + 10.0 + (RUN_W if poll in QUIET_RUN else 0.0)
        drive.write(tick - 0.31, ENTITY_GRID, grid)
        drive.write(tick - 0.305, ENTITY_SOLAR, BASE_SOLAR + 10.0)
        drive.write(tick - 0.3, ENTITY_BATTERY, BASE_BATTERY - 10.0)
        await drive.at(tick + 0.001)
        await drive.at(tick + 0.21)
        stamps.append(
            (
                round((tick - 0.3) * 1000),
                round((tick + 0.2) * 1000),
                grid + BASE_SOLAR + BASE_BATTERY,
            )
        )
    await drive.at(drive.ticks[-1] + 10.001)

    rows = await drive.compare(from_ts)
    # Each postponed tick is the row just published, stamped with the deadline.
    for emit_ms, deadline_ms, value in stamps[1:]:
        at = rows.index((emit_ms, value, None))
        assert rows[at + 1] == (deadline_ms, value, None)


async def test_a_meter_that_changes_every_poll_beside_a_battery_that_rewrites_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The battery writes its old value and 5 ms later the new one; no value mixes polls."""
    drive = _QuietDrive(hass, freezer, monkeypatch)
    await drive.setup(
        energy_manager,
        std_prefs,
        hass_storage,
        {ENTITY_GRID: (10.0, 10.2, "on_change")},
        monkeypatch,
    )
    grid = BASE_GRID
    battery = BASE_BATTERY
    allowed: set[float] = set()
    from_ts = 0.0
    silent = 0

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 1:
            from_ts = tick - 6.0
            drive.publishes.clear()
        drive.write(tick - 5.0, ENTITY_BATTERY, battery)
        battery = BASE_BATTERY - 1.0 - poll
        drive.write(tick - 4.995, ENTITY_BATTERY, battery)
        if poll % 7 == 5:
            silent += 1
        else:
            grid = BASE_GRID + 10.0 * (poll + 1) + (RUN_W if poll in QUIET_RUN else 0.0)
            drive.write(tick - 4.99, ENTITY_GRID, grid)
        allowed.add(grid + BASE_SOLAR + battery)
        await drive.at(tick - 4.2)
        await drive.at(tick + 0.001)

    assert silent == 4
    published = [s.gross_w for s in drive.publishes]
    assert len(published) >= QUIET_POLLS - 1
    assert set(published) <= allowed, sorted(set(published) - allowed)
    await drive.compare(from_ts)


async def test_a_plug_write_between_stamp_and_publish_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In every third poll the plug writes 0.2 s after the sources (26.2 D-16)."""
    drive = _QuietDrive(hass, freezer, monkeypatch)
    await drive.setup(
        energy_manager, std_prefs, hass_storage, REGULAR_SOURCES, monkeypatch
    )
    values = iter(
        [100, 200, "unavailable", 300, 150, 250, "unavailable", 120, 180, 220]
    )
    plug_writes: list[tuple[int, float]] = [(0, 0.0)]
    from_ts = 0.0

    def plug_at(ts: float) -> float:
        return [w for when, w in plug_writes if when <= round(ts * 1000)][-1]

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 1:
            from_ts = tick - 6.0
            drive.publishes.clear()
        grid = BASE_GRID + 10.0 + (RUN_W if poll in QUIET_RUN else 0.0)
        drive.write(tick - 5.0, ENTITY_GRID, grid)
        drive.write(tick - 4.995, ENTITY_SOLAR, BASE_SOLAR + 10.0)
        drive.write(tick - 4.99, ENTITY_BATTERY, BASE_BATTERY - 10.0)
        if poll % 3 == 0:
            value = next(values)
            drive.write(tick - 4.79, ENTITY_PLUG, value)
            plug_writes.append(
                (
                    round((tick - 4.79) * 1000),
                    0.0 if value == "unavailable" else float(value),
                )
            )
        await drive.at(tick - 4.4)
        remainder = hass.states.get("sensor.powerguesser_remainder_power")
        assert float(remainder.state) == drive.hub.coordinator.data.remainder_w
        await drive.at(tick + 0.001)

    residuals: dict[int, float] = {}
    for snapshot in drive.publishes:
        plug = plug_at(snapshot.ts)
        assert snapshot.metered_w == plug
        assert snapshot.signed_residual_w == snapshot.gross_w - plug
        assert snapshot.remainder_w == max(
            0.0, snapshot.signed_residual_w - snapshot.estimated_w
        )
        residuals[round(snapshot.ts * 1000)] = snapshot.signed_residual_w
    assert len(residuals) >= QUIET_POLLS - 1

    rows = await drive.compare(from_ts)
    pushed = {(ts, value) for ts, value, _phases in rows}
    assert set(residuals.items()) <= pushed
    assert {value for _ts, value in pushed} <= set(residuals.values())
    print(f"rows compared: {len(rows)}")


# 26.2 D-19: the grid is written only on change and its restored p90 gives it the
# 45 s limit. Poll 9 switches the device on; the grid then holds its value.
LONG_WAIT_SOURCES = {
    ENTITY_GRID: (10.0, 44.5, "on_change"),
    ENTITY_SOLAR: (10.0, 10.5, "re_reporting"),
    ENTITY_BATTERY: (10.0, 10.5, "re_reporting"),
}
SILENT_POLLS = range(10, 14)
# Device power (W) and energy (Wh) at every tick from poll 1 on, as the hub gave
# them before D-19.
LONG_WAIT_DEVICE = (
    [(0, 0.0)] * 13
    + [(2000, 33.333)] * 3
    + [(2000, 50.0)] * 3
    + [(712, 50.0)] * 3
    + [(0, 50.0)] * 8
)


async def test_ticks_during_a_wait_for_the_meter_give_no_row_a_later_stamp(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Four ticks fall into one wait; hub and mirror give the detector the same rows.

    Solar and battery write at every poll, the meter 2 s later. In the silent polls
    they wait for the meter until 45 s after its last write and are published with
    the stamp of the newest of them, which is older than the last tick.
    """
    drive = _QuietDrive(hass, freezer, monkeypatch)
    await drive.setup(
        energy_manager, std_prefs, hass_storage, LONG_WAIT_SOURCES, monkeypatch
    )
    from_ts = 0.0
    before_wait = 0

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 1:
            from_ts = tick - 6.0
        drive.write(tick - 5.0, ENTITY_SOLAR, BASE_SOLAR + 10.0 + poll % 2)
        drive.write(tick - 4.995, ENTITY_BATTERY, BASE_BATTERY - 10.0)
        if poll not in SILENT_POLLS:
            run = RUN_W if poll in QUIET_RUN else 0.0
            drive.write(tick - 3.0, ENTITY_GRID, BASE_GRID + 10.0 + poll % 2 + run)
        await drive.at(tick - 2.0)
        await drive.at(tick + 0.001)
        if poll == SILENT_POLLS[0] - 1:
            before_wait = round(drive.ticks[-1] * 1000)
    await drive.at(drive.ticks[-1] + 10.001)

    rows = await drive.compare(from_ts)
    device = [
        (round(sum(power.values())), round(sum(energy.values()), 3))
        for (_alignment_, power, energy), now in zip(drive.live, drive.ticks)
        if now >= from_ts
    ]
    assert device == LONG_WAIT_DEVICE
    stamps = [row[0] for row in rows]
    assert stamps == sorted(stamps)
    # The tick before the wait, then the four ticks of the wait with its stamp.
    assert stamps.count(before_wait) == 1 + len(SILENT_POLLS)


# D-03 as amended on 2026-12-26: three polling loops of their own. The sources sum up
# to 700 W, with the device to 2700 W, so a mixed reading shows as another value.
OWN_LOOPS = {
    ENTITY_GRID: (10.0, 10.5, "on_change"),
    ENTITY_SOLAR: (10.0, 10.5, "re_reporting"),
    ENTITY_BATTERY: (10.0, 10.5, "on_change"),
}
LOAD_W = BASE_GRID + BASE_SOLAR + BASE_BATTERY


def _own_loop_reading(poll: int) -> dict[str, float]:
    """The values of one poll; solar and battery change every time."""
    solar = BASE_SOLAR + 100.0 * (3 * poll % 5) + 10.0
    run = RUN_W if poll in QUIET_RUN else 0.0
    return {
        ENTITY_GRID: BASE_GRID + poll % 2 + run,
        ENTITY_SOLAR: solar,
        ENTITY_BATTERY: LOAD_W - BASE_GRID - poll % 2 - solar,
    }


async def test_a_wait_for_the_battery_across_a_tick_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The battery writes last, 1.5 s after the hub's tick; grid and solar take turns.

    Every value shown and every row the detector gets is one of a whole reading, and
    the tick in the wait stamps no row later than the publish that follows (D-19).
    """
    drive = _QuietDrive(hass, freezer, monkeypatch)
    await drive.setup(energy_manager, std_prefs, hass_storage, OWN_LOOPS, monkeypatch)
    from_ts = 0.0

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 2:
            from_ts = tick
            drive.publishes.clear()
        values = _own_loop_reading(poll)
        first, second = (
            (ENTITY_GRID, ENTITY_SOLAR) if poll % 3 else (ENTITY_SOLAR, ENTITY_GRID)
        )
        drive.write(tick - 2.0, first, values[first])
        drive.write(tick - 0.8, second, values[second])
        await drive.at(tick + 0.001)
        # How old the seeded values are at the first poll depends on the clock.
        assert drive.hub.aligner.awaits_meter or poll == 0
        await drive.at(tick + 1.49)
        drive.write(tick + 1.5, ENTITY_BATTERY, values[ENTITY_BATTERY])
        await drive.at(tick + 2.1)
    await drive.at(drive.ticks[-1] + 10.001)

    whole = {LOAD_W, LOAD_W + RUN_W}
    assert {s.gross_w for s in drive.publishes} == whole
    stamped = {round(s.ts * 1000) for s in drive.publishes if s.ts > from_ts}
    assert len(stamped) == QUIET_POLLS - 2
    rows = await drive.compare(from_ts + 3.0)
    assert {value for _ts, value, _phases in rows} == whole
    stamps = [row[0] for row in rows]
    assert stamps == sorted(stamps)
    assert round(sum(drive.live[-1][2].values()), 3) == 50.0


async def test_a_late_battery_value_published_once_more_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A battery with no measured interval writes 1.5 s after solar, the plug between.

    Each reading is published without it and put right 0.5 s after its write, until
    20 gaps have measured it; then it is waited for. The plugs belong to the time
    stamp of each publish (D-16). The detector gets both rows, its grid only the
    right values, and the device's energy is counted once.
    """
    drive = _QuietDrive(hass, freezer, monkeypatch)
    unmeasured = {eid: p for eid, p in OWN_LOOPS.items() if eid != ENTITY_BATTERY}
    await drive.setup(energy_manager, std_prefs, hass_storage, unmeasured, monkeypatch)
    from_ts = 0.0
    corrected = []
    plug = 0.0
    right: set[float] = set()

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 1:
            from_ts = tick - 7.0
        values = _own_loop_reading(poll)
        drive.publishes.clear()
        drive.write(tick - 6.0, ENTITY_GRID, values[ENTITY_GRID])
        drive.write(tick - 5.5, ENTITY_SOLAR, values[ENTITY_SOLAR])
        await drive.at(tick - 4.9)
        # The same value at every grid point, which is three polls apart.
        before, plug = plug, 40.0 * (poll % 3)
        drive.write(tick - 4.6, ENTITY_PLUG, plug)
        drive.write(tick - 4.0, ENTITY_BATTERY, values[ENTITY_BATTERY])
        await drive.at(tick - 3.4)
        shown = [
            (round(s.ts - tick, 3), s.gross_w, s.metered_w) for s in drive.publishes
        ]
        gross = LOAD_W + (RUN_W if poll in QUIET_RUN else 0.0)
        right.add(gross - plug)
        await drive.at(tick + 0.001)
        if poll == 0:
            # How old the seeded values are here depends on the clock.
            continue
        assert shown[-1] == (-4.0, gross, plug), f"poll {poll}"
        assert len(shown) <= 2, f"poll {poll}: {shown}"
        if len(shown) == 2:
            assert (shown[0][0], shown[0][2]) == (-5.5, before)
            assert shown[0][1] != gross
            corrected.append(poll)

    # The battery's write in poll 20 ends its 20th gap.
    assert corrected == list(range(1, 21))
    rows = await drive.compare(from_ts)
    stamps = [row[0] for row in rows]
    assert stamps == sorted(stamps)
    seen = {s.value for s in drive.chain.steps if s.grid_ts >= from_ts + 30.0}
    assert seen <= right
    assert not {value for _ts, value, _phases in rows} <= right
    assert round(sum(drive.live[-1][2].values()), 3) == 50.0


async def test_a_late_battery_value_beside_a_fast_solar_keeps_parity(
    recorder_mock: Any,
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    freezer: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Solar writes every 2.5 s, once between the publish and the late battery value.

    Until 20 gaps have measured the battery its value is published once more.
    """
    drive = _QuietDrive(hass, freezer, monkeypatch)
    sources = {
        ENTITY_GRID: OWN_LOOPS[ENTITY_GRID],
        ENTITY_SOLAR: (2.5, 2.7, "re_reporting"),
    }
    await drive.setup(energy_manager, std_prefs, hass_storage, sources, monkeypatch)
    from_ts = 0.0

    for poll in range(QUIET_POLLS):
        tick = drive.ticks[-1] + 10.0
        if poll == 1:
            from_ts = tick - 7.0
        values = _own_loop_reading(poll)
        drive.publishes.clear()
        drive.write(tick - 8.0, ENTITY_SOLAR, _own_loop_reading(poll - 1)[ENTITY_SOLAR])
        drive.write(tick - 6.0, ENTITY_GRID, values[ENTITY_GRID])
        drive.write(tick - 5.5, ENTITY_SOLAR, values[ENTITY_SOLAR])
        await drive.at(tick - 4.9)
        drive.write(tick - 3.0, ENTITY_SOLAR, values[ENTITY_SOLAR])
        drive.write(tick - 2.0, ENTITY_BATTERY, values[ENTITY_BATTERY])
        await drive.at(tick - 1.4)
        shown = [(round(s.ts - tick, 3), s.gross_w) for s in drive.publishes]
        drive.write(tick - 0.5, ENTITY_SOLAR, values[ENTITY_SOLAR])
        await drive.at(tick + 0.001)
        if poll == 0:
            # How old the seeded values are here depends on the clock.
            continue
        gross = LOAD_W + (RUN_W if poll in QUIET_RUN else 0.0)
        assert shown[-1] == (-2.0, gross), f"poll {poll}: {shown}"
        assert len(shown) == (2 if poll <= 20 else 1), f"poll {poll}: {shown}"

    rows = await drive.compare(from_ts)
    stamps = [row[0] for row in rows]
    assert stamps == sorted(stamps)
