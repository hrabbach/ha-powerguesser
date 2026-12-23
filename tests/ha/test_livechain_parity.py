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
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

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
from custom_components.powerguesser.hub import parse_watts
from custom_components.powerguesser.engine.reader import open_readonly
from custom_components.powerguesser.engine.settle import SettleAligner
from custom_components.powerguesser.engine.validation import livechain
from custom_components.powerguesser.engine.validation.livechain import (
    LiveChain,
    compile_model_set,
)

from tests.conftest import (
    async_confirm_candidate,
    async_flush_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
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
