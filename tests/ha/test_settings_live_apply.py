"""Live apply and stale refusal for the shared settings write path (Plan 22-04; SET-07).

The shared live-apply invariants every section plan (22-05, 22-06, 22-09) extends
through one module table, ``SECTION_SAVES``:

- a settings save never reloads the integration: with ``async_reload`` and
  ``async_schedule_reload`` patched to raise, the entry stays ``LOADED``, the hub
  object is the same and the update listener runs exactly once;
- a save leaves a learning run held inside an LLM round completely alone (the
  same ``run_task``, still not done, ``running_job`` still ``learning``);
- a save with a stale ``expect`` answers ``conflict`` and writes nothing;
- a save of the stored values answers ok, fires no listener pass and leaves the
  token unchanged;
- two changing saves produce exactly one listener pass each, and replaying the
  first request's token afterwards answers ``conflict`` (order and idempotency).

Card-specific behaviour stays in each section's own test file (the plan's review
concern L117@8bd6713e): this module only holds the invariants all sections share.
"""

from __future__ import annotations

import asyncio
import itertools
from collections.abc import Awaitable, Callable, Mapping
from typing import Any, NamedTuple

import pytest

from homeassistant.components.energy.data import EnergyManager
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.powerguesser import settings
from custom_components.powerguesser.const import (
    CONF_MAX_TOKENS,
    CONF_MONTH_COST_LIMIT,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_SCHEDULE,
    CONF_SCHEDULE_TIME,
    CONF_SCHEDULE_WEEKDAY,
    CONF_SHARE_NAMES,
    CONF_TRUNCATION_GUARD,
    CONF_VALIDATE_AFTER_LEARNING,
    DEFAULT_SCHEDULE,
    DEFAULT_SCHEDULE_TIME,
    DEFAULT_SCHEDULE_WEEKDAY,
)
from custom_components.powerguesser.engine.llm_wire import PROBE_PROMPT
from tests.conftest import (
    async_fill_synth_buffer,
    async_seed_consent,
    async_seed_llm,
    async_set_power,
    async_setup_via_flow,
    load_llm_cassette,
    mock_llm,
)
from tests.fixtures.learning.fake_llm import chat_completion
from tests.fixtures.learning.synth import SynthSpec

_IDS = itertools.count(1)


# The budget section's eight keys (Plan 22-05): the Token and cost limits card's
# own slice, saved and token-guarded independently of the options section.
_BUDGET_KEYS: tuple[str, ...] = (
    CONF_MAX_TOKENS,
    CONF_RUN_INPUT_TOKENS,
    CONF_RUN_OUTPUT_TOKENS,
    CONF_MONTH_INPUT_TOKENS,
    CONF_MONTH_OUTPUT_TOKENS,
    CONF_PRICE_INPUT,
    CONF_PRICE_OUTPUT,
    CONF_MONTH_COST_LIMIT,
)


# ---------------------------------------------------------------------------
# The shared live-apply table (one row per settings section, extended by later
# plans). Each row: the section name, the read command that answers its `expect`
# token, the save command, the section's key inside `expect`, a builder that
# turns a read state into a save message that CHANGES the section, and the
# number of `hub.async_request_rebuild()` calls that save is expected to make.
#
# The rebuild column is 0 for a section whose keys are not part of the phase
# subset. It is NEVER a proxy for "no settings-changed pass":
# `_async_options_updated` (`__init__.py:558-564`) calls
# `updated_entry.runtime_data.async_request_rebuild()` when the phase subset
# changed and then ALSO awaits `supervisor.async_settings_changed()`, with no
# `else` and no `return` between the two. A phase save therefore fires one
# rebuild AND one settings-changed pass, so no row here (or in plan 22-09's
# phases row) may assert `async_settings_changed.call_count == 0` for a phase
# change; the phase row asserts both calls.
# ---------------------------------------------------------------------------


class SectionSave(NamedTuple):
    """One settings section's row in the shared live-apply table.

    ``build(state, step)`` returns a save message that CHANGES the section; each
    ``step`` must reach a *different* effective state, so two adjacent saves and a
    replay of the first can be told apart (the token hashes effective values, so a
    step that returned to an earlier state would make the replay legal).
    ``same(state)`` returns a save of exactly the state's own effective values.

    ``settle`` waits (if the row needs it) for a save whose write completes
    asynchronously — the LLM probe job — through its own task, never
    ``async_block_till_done`` alone. ``prepare`` registers any endpoint mocks the
    row's save probes and returns the two gate events the run-continues test uses.
    ``adjacent_noop`` is False for a section whose own section token moves on an
    otherwise identical save (the LLM token hashes ``probed_at``, so a re-test
    moves it by design, SET-01 adjacency).
    """

    name: str
    state_type: str
    save_type: str
    section_key: str
    build: Callable[[Mapping[str, Any], int], dict[str, Any]]
    same: Callable[[Mapping[str, Any]], dict[str, Any]]
    rebuilds: int
    settle: Callable[[Any], Awaitable[None]] | None = None
    prepare: Callable[[Any], tuple[asyncio.Event, asyncio.Event]] | None = None
    adjacent_noop: bool = True


def _three_values(state: Mapping[str, Any]) -> dict[str, Any]:
    values = dict(state["values"])
    return {
        CONF_SHARE_NAMES: bool(values.get(CONF_SHARE_NAMES, False)),
        CONF_TRUNCATION_GUARD: bool(values.get(CONF_TRUNCATION_GUARD, True)),
        CONF_VALIDATE_AFTER_LEARNING: bool(
            values.get(CONF_VALIDATE_AFTER_LEARNING, False)
        ),
    }


def _options_save(state: Mapping[str, Any], step: int) -> dict[str, Any]:
    """A save that always CHANGES the section to a state ``step`` has not reached yet.

    The three steps are (names on), (names on, guard off) and (names off, guard on,
    validate on): each has a distinct token, so the two-save and replay invariants
    are exercised against real movement.
    """
    values = _three_values(state)
    if step == 0:
        values[CONF_SHARE_NAMES] = True
    elif step == 1:
        values[CONF_SHARE_NAMES] = True
        values[CONF_TRUNCATION_GUARD] = False
    else:
        values[CONF_SHARE_NAMES] = False
        values[CONF_TRUNCATION_GUARD] = True
        values[CONF_VALIDATE_AFTER_LEARNING] = True
    return {**values, "expect": state["expect"]["options"]}


def _options_save_same(state: Mapping[str, Any]) -> dict[str, Any]:
    """A save of exactly the state's own (effective) values: no change at all."""
    return {**_three_values(state), "expect": state["expect"]["options"]}


def _budget_values(state: Mapping[str, Any]) -> dict[str, Any]:
    values = dict(state["values"])
    return {key: values.get(key) for key in _BUDGET_KEYS}


def _budget_save(state: Mapping[str, Any], step: int) -> dict[str, Any]:
    """A budget save that reaches a different effective state at each step.

    Every step keeps ``max_tokens_per_call`` at or below ``run_output_tokens``, so
    the cross-field rule never fires and the save is a genuine section change.
    """
    values = _budget_values(state)
    values[CONF_MAX_TOKENS] = 40_000
    values[CONF_RUN_OUTPUT_TOKENS] = 300_000
    values[CONF_PRICE_INPUT] = 3.0
    values[CONF_PRICE_OUTPUT] = 15.0
    values[CONF_MONTH_COST_LIMIT] = 25.0
    if step == 0:
        values[CONF_RUN_INPUT_TOKENS] = 300_000
        values[CONF_MONTH_INPUT_TOKENS] = 2_000_000
        values[CONF_MONTH_OUTPUT_TOKENS] = 600_000
    elif step == 1:
        values[CONF_RUN_INPUT_TOKENS] = 310_000
        values[CONF_MONTH_INPUT_TOKENS] = 2_000_000
        values[CONF_MONTH_OUTPUT_TOKENS] = 600_000
    else:
        values[CONF_RUN_INPUT_TOKENS] = 310_000
        values[CONF_MONTH_INPUT_TOKENS] = 2_100_000
        values[CONF_MONTH_OUTPUT_TOKENS] = 600_000
    return {**values, "expect": state["expect"]["budget"]}


def _budget_save_same(state: Mapping[str, Any]) -> dict[str, Any]:
    """A save of exactly the budget state's own effective values."""
    return {**_budget_values(state), "expect": state["expect"]["budget"]}


def _schedule_values(state: Mapping[str, Any]) -> dict[str, Any]:
    values = dict(state["values"])
    return {
        CONF_SCHEDULE: values.get(CONF_SCHEDULE, DEFAULT_SCHEDULE),
        CONF_SCHEDULE_WEEKDAY: values.get(
            CONF_SCHEDULE_WEEKDAY, DEFAULT_SCHEDULE_WEEKDAY
        ),
        CONF_SCHEDULE_TIME: values.get(CONF_SCHEDULE_TIME, DEFAULT_SCHEDULE_TIME),
    }


def _schedule_save(state: Mapping[str, Any], step: int) -> dict[str, Any]:
    """A schedule save that reaches a different effective state at each step."""
    values = _schedule_values(state)
    values[CONF_SCHEDULE] = "weekly"
    if step == 0:
        values[CONF_SCHEDULE_WEEKDAY] = "mon"
        values[CONF_SCHEDULE_TIME] = "04:30"
    elif step == 1:
        values[CONF_SCHEDULE_WEEKDAY] = "tue"
        values[CONF_SCHEDULE_TIME] = "04:30"
    else:
        values[CONF_SCHEDULE_WEEKDAY] = "wed"
        values[CONF_SCHEDULE_TIME] = "05:15"
    return {**values, "expect": state["expect"]["schedule"]}


def _schedule_save_same(state: Mapping[str, Any]) -> dict[str, Any]:
    """A save of exactly the schedule state's own effective values."""
    return {**_schedule_values(state), "expect": state["expect"]["schedule"]}


# --- The LLM endpoint row (Plan 22-06) --------------------------------------

_LLM_DEFAULT_URL = "http://llm.test/v1"


def _llm_save(state: Mapping[str, Any], step: int) -> dict[str, Any]:
    """A Save and test that changes the section's model at each step.

    The base URL stays the state's own (or the seeded default) so the probe and a
    held learning run share one mocked endpoint; only the model (and therefore the
    llm section token) moves between steps. No key is typed.
    """
    return {
        "base_url": state.get("base_url") or _LLM_DEFAULT_URL,
        "model": f"m{step + 1}",
        "expect": state["expect"],
    }


def _llm_save_same(state: Mapping[str, Any]) -> dict[str, Any]:
    """A Save and test of exactly the stored URL and model (which re-probes)."""
    return {
        "base_url": state.get("base_url") or _LLM_DEFAULT_URL,
        "model": state.get("model") or "m1",
        "expect": state["expect"],
    }


def _is_probe_body(data: Any) -> bool:
    """True when the request body is the probe's fixed prompt (never the run)."""
    if not isinstance(data, Mapping):
        return False
    for message in data.get("messages") or []:
        if isinstance(message, Mapping) and message.get("content") == PROBE_PROMPT:
            return True
    return False


def _llm_prepare(aioclient_mock: Any) -> tuple[asyncio.Event, asyncio.Event]:
    """Register the shared endpoint's body-routing responder (review L158).

    The probe's fixed prompt gets the json_schema_ok cassette while a learning
    run's later rounds are held on the blocker — routed by request-body content,
    never by call order, so neither request can satisfy or starve the other.
    """
    reached = asyncio.Event()
    release = asyncio.Event()
    learning_calls = 0

    async def _responder(data: Any) -> dict[str, Any]:
        nonlocal learning_calls
        if _is_probe_body(data):
            return load_llm_cassette("probe", "json_schema_ok")
        learning_calls += 1
        if learning_calls > 1:
            reached.set()
            await release.wait()
        reply = chat_completion(_PROPOSAL)
        reply["usage"] = None
        return {"status": 200, "json": reply}

    mock_llm(aioclient_mock, _LLM_DEFAULT_URL, _responder)
    return reached, release


async def _llm_settle(hub: Any) -> None:
    """Wait for the probe job through its own task handle, never block_till_done."""
    await hub.settings.async_wait_idle(timeout=10)


# --- The phases row (Plan 22-09) --------------------------------------------

# The three steps reach different phase subsets, so each has a distinct section
# token (the token hashes the raw ids) and each save moves the phase subset, which
# is what makes the update listener rebuild the hub's channels once.
_PHASE_STEPS: tuple[dict[str, Any], ...] = (
    {"l1": "sensor.l1_power", "l2": None, "l3": None, "invert": False},
    {
        "l1": "sensor.l1_power",
        "l2": "sensor.l2_power",
        "l3": None,
        "invert": False,
    },
    {
        "l1": "sensor.l1_power",
        "l2": "sensor.l2_power",
        "l3": "sensor.l3_power",
        "invert": True,
    },
)


def _phases_save(state: Mapping[str, Any], step: int) -> dict[str, Any]:
    """A phases save that reaches a different phase subset at each step."""
    return {**_PHASE_STEPS[step], "expect": state["expect"]}


def _phases_save_same(state: Mapping[str, Any]) -> dict[str, Any]:
    """A save of exactly the state's own saved mapping (no change at all)."""
    return {
        "l1": state["l1"],
        "l2": state["l2"],
        "l3": state["l3"],
        "invert": state["invert"],
        "expect": state["expect"],
    }


SECTION_SAVES: tuple[SectionSave, ...] = (
    SectionSave(
        name="options",
        state_type="powerguesser/settings/learning/state",
        save_type="powerguesser/settings/options/save",
        section_key="options",
        build=_options_save,
        same=_options_save_same,
        rebuilds=0,
    ),
    SectionSave(
        name="budget",
        state_type="powerguesser/settings/learning/state",
        save_type="powerguesser/settings/budget/save",
        section_key="budget",
        build=_budget_save,
        same=_budget_save_same,
        rebuilds=0,
    ),
    SectionSave(
        name="schedule",
        state_type="powerguesser/settings/learning/state",
        save_type="powerguesser/settings/schedule/save",
        section_key="schedule",
        build=_schedule_save,
        same=_schedule_save_same,
        rebuilds=0,
    ),
    # The LLM endpoint (Plan 22-06): the save starts a probe job, so the row
    # settles through hub.settings.async_wait_idle; its token hashes probed_at, so
    # an otherwise-identical save moves it (adjacent_noop False, SET-01 adjacency).
    SectionSave(
        name="llm",
        state_type="powerguesser/settings/llm/state",
        save_type="powerguesser/settings/llm/save",
        section_key="llm",
        build=_llm_save,
        same=_llm_save_same,
        rebuilds=0,
        settle=_llm_settle,
        prepare=_llm_prepare,
        adjacent_noop=False,
    ),
    # The Phase power card (Plan 22-09): its save changes the phase subset, so the
    # update listener calls ``hub.async_request_rebuild()`` ONCE and then ALSO
    # awaits ``supervisor.async_settings_changed()`` ONCE (``__init__.py:558-564``
    # has no ``else`` and no ``return`` between the two). ``rebuilds=1`` is asserted
    # by the shared invariants, and the phases row never asserts
    # ``async_settings_changed.call_count == 0``.
    SectionSave(
        name="phases",
        state_type="powerguesser/settings/phases/state",
        save_type="powerguesser/settings/phases/save",
        section_key="phases",
        build=_phases_save,
        same=_phases_save_same,
        rebuilds=1,
    ),
)


def _token(state: Mapping[str, Any], row: SectionSave) -> str:
    """The section's expect token: a per-section mapping, or the LLM string."""
    expect = state["expect"]
    if isinstance(expect, Mapping):
        return str(expect[row.section_key])
    return str(expect)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _set_std_powers(hass: HomeAssistant) -> None:
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 1200)
    async_set_power(hass, "sensor.battery_power", -300)
    async_set_power(hass, "sensor.washer_power", 200)
    # Three unmetered phase sensors for the phases row (Plan 22-09): they are
    # neither a source nor a PowerGuesser sensor, so they map cleanly.
    async_set_power(hass, "sensor.l1_power", 500)
    async_set_power(hass, "sensor.l2_power", 500)
    async_set_power(hass, "sensor.l3_power", 500)


async def _setup(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    return await async_setup_via_flow(hass)


async def _setup_ready(
    hass: HomeAssistant,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> Any:
    """A ready entry: prefs, a 22-day synth buffer, an LLM endpoint and consent."""
    energy_manager.data = std_prefs
    _set_std_powers(hass)
    entry = await async_setup_via_flow(hass)
    await async_fill_synth_buffer(hass, entry, spec=SynthSpec(days=22, oven=True))
    await async_seed_llm(hass, entry)
    await async_seed_consent(hass, host="llm.test", names=False)
    return entry


def _forbid_reload(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make any reload of the entry an immediate failure (D-07)."""

    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("a settings save must never reload the integration")

    monkeypatch.setattr(hass.config_entries, "async_reload", _boom)
    monkeypatch.setattr(hass.config_entries, "async_schedule_reload", _boom)


def _spy_settings_changed(hub: Any, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Count the update listener's settings-changed passes."""
    calls: list[int] = [0]
    original = hub.learning.async_settings_changed

    async def _spy() -> None:
        calls[0] += 1
        await original()

    monkeypatch.setattr(hub.learning, "async_settings_changed", _spy)
    return calls


def _spy_rebuild(hub: Any, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Count the update listener's hub rebuilds (the phase-subset branch)."""
    calls: list[int] = [0]
    original = hub.async_request_rebuild

    def _spy() -> None:
        calls[0] += 1
        original()

    monkeypatch.setattr(hub, "async_request_rebuild", _spy)
    return calls


async def _read_state(ws: Any, row: SectionSave) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": row.state_type})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]["state"]


async def _send_save(
    ws: Any, row: SectionSave, fields: Mapping[str, Any]
) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), "type": row.save_type, **fields})
    return await ws.receive_json()


def _round2_gate(aioclient_mock: Any) -> tuple[asyncio.Event, asyncio.Event]:
    """A responder whose first round proposes and whose second round waits on a gate.

    Returns ``(reached, release)``: ``reached`` is set once the run is held inside
    its second LLM round (nothing else can move it), and setting ``release`` lets
    that round answer a valid proposal so the run can finish normally.
    """
    reached = asyncio.Event()
    release = asyncio.Event()
    calls = 0

    async def _responder(request_data: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        if calls > 1:
            reached.set()
            await release.wait()
        reply = chat_completion(
            _PROPOSAL
        )
        reply["usage"] = None
        return {"status": 200, "json": reply}

    mock_llm(aioclient_mock, "http://llm.test/v1", _responder)
    return reached, release


_PROPOSAL = (
    '{"analysis": "t", "schema_version": 1, "devices": ['
    '{"ref": "d1", "label": "Device d1", "category": "unknown",'
    ' "tracker_kind": "switched", "member_clusters": ["c01"],'
    ' "states": [{"name": "on", "cluster_ref": "c01", "role": "main"}],'
    ' "phase_hint": "single", "confidence": "medium", "rationale": "d1",'
    ' "ambiguous_with": [], "reference_plug": ""}],'
    ' "rejected_clusters": [], "merge_suggestions": []}'
)


# ---------------------------------------------------------------------------
# The invariants
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("row", SECTION_SAVES, ids=lambda r: r.name)
async def test_a_save_never_reloads_and_listens_once(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
    row: SectionSave,
) -> None:
    """One save: no reload, the same hub, exactly one settings-changed pass."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    _forbid_reload(hass, monkeypatch)
    calls = _spy_settings_changed(hub, monkeypatch)
    rebuilds = _spy_rebuild(hub, monkeypatch)

    if row.prepare is not None:
        row.prepare(aioclient_mock)

    state = await _read_state(ws, row)
    answer = await _send_save(ws, row, row.build(state, 0))
    if row.settle is not None:
        await row.settle(hub)
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"]["ok"] is True
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is hub
    assert calls[0] == 1
    # The phases row rebuilds the hub's channels once; every other section's keys
    # are outside the phase subset, so its save rebuilds nothing.
    assert rebuilds[0] == row.rebuilds


@pytest.mark.parametrize("row", SECTION_SAVES, ids=lambda r: r.name)
async def test_a_save_leaves_a_run_held_in_an_llm_round_alone(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    inprocess_worker: Any,
    monkeypatch: pytest.MonkeyPatch,
    row: SectionSave,
) -> None:
    """A save mid-round: same run_task, same hub, one pass, and the run can finish."""
    entry = await _setup_ready(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    supervisor = hub.learning
    ws = await hass_ws_client(hass)
    _forbid_reload(hass, monkeypatch)
    calls = _spy_settings_changed(hub, monkeypatch)

    reached, release = (
        row.prepare(aioclient_mock) if row.prepare is not None else _round2_gate(aioclient_mock)
    )
    await supervisor.async_request_run("panel")
    run_task = supervisor.run_task
    assert run_task is not None
    await reached.wait()
    assert supervisor.coordinator.data["running_job"] == "learning"

    # Install the rebuild spy only once the run is held, so the run's own start
    # writes cannot be counted (they do not move the phase subset anyway).
    rebuilds = _spy_rebuild(hub, monkeypatch)

    state = await _read_state(ws, row)
    answer = await _send_save(ws, row, row.build(state, 0))
    if row.settle is not None:
        await row.settle(hub)
    await hass.async_block_till_done()

    assert answer["result"]["ok"] is True
    assert calls[0] == 1
    assert rebuilds[0] == row.rebuilds
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is hub
    assert supervisor.run_task is run_task
    assert run_task.done() is False
    assert supervisor.coordinator.data["running_job"] == "learning"

    # Releasing the gate lets the held round answer and the run finish.
    release.set()
    await asyncio.wait_for(run_task, timeout=30)
    await hass.async_block_till_done()
    assert supervisor.run_task is None


@pytest.mark.parametrize("row", SECTION_SAVES, ids=lambda r: r.name)
async def test_a_stale_expect_is_refused_and_writes_nothing(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    row: SectionSave,
) -> None:
    """A token that no longer matches answers conflict, field null, nothing written."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)
    state = await _read_state(ws, row)
    before = dict(entry.options)

    fields = row.build(state, 0)
    fields["expect"] = "0" * settings.SECTION_TOKEN_LEN
    answer = await _send_save(ws, row, fields)
    await hass.async_block_till_done()

    assert answer["success"], answer
    assert answer["result"] == {
        "ok": False,
        "refused": {"code": "conflict", "field": None},
    }
    assert dict(entry.options) == before


@pytest.mark.parametrize("row", SECTION_SAVES, ids=lambda r: r.name)
async def test_a_save_of_the_stored_values_fires_no_listener_and_keeps_the_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
    row: SectionSave,
) -> None:
    """Once the section is stored, saving those same values fires nothing.

    The first save stores the section (one pass); the adjacent, identical save
    must answer ok, fire no listener pass and leave both the token and the stored
    options exactly as they were (SET-07 adjacency and empty). The LLM row is the
    documented exception (``adjacent_noop`` False): its token hashes ``probed_at``,
    so an identical Save and test re-probes and moves it (SET-01 adjacency).
    """
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    calls = _spy_settings_changed(hub, monkeypatch)
    rebuilds = _spy_rebuild(hub, monkeypatch)

    if row.prepare is not None:
        row.prepare(aioclient_mock)

    fresh = await _read_state(ws, row)
    first = await _send_save(ws, row, row.build(fresh, 0))
    if row.settle is not None:
        await row.settle(hub)
    await hass.async_block_till_done()
    assert first["result"]["ok"] is True
    assert calls[0] == 1
    assert rebuilds[0] == row.rebuilds

    state = await _read_state(ws, row)
    before_token = _token(state, row)
    before_options = dict(entry.options)

    answer = await _send_save(ws, row, row.same(state))
    if row.settle is not None:
        await row.settle(hub)
    await hass.async_block_till_done()

    assert answer["result"]["ok"] is True
    if not row.adjacent_noop:
        # The LLM section: a re-test stores the fresh probed_at, moving the token
        # and firing exactly one more pass, exactly as the options flow does.
        assert calls[0] == 2
        after = await _read_state(ws, row)
        assert _token(after, row) != before_token
        assert dict(entry.options) == before_options
        return
    assert calls[0] == 1  # unchanged: the identical save fired no listener pass
    # A save of the stored values fires no listener pass, so it rebuilds nothing
    # either — the phases row included.
    assert rebuilds[0] == row.rebuilds
    assert dict(entry.options) == before_options
    after = await _read_state(ws, row)
    assert _token(after, row) == before_token


@pytest.mark.parametrize("row", SECTION_SAVES, ids=lambda r: r.name)
async def test_two_saves_pass_twice_and_a_replay_is_refused(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
    aioclient_mock: Any,
    monkeypatch: pytest.MonkeyPatch,
    row: SectionSave,
) -> None:
    """One pass per save (awaited one after another); the first request's token replays as conflict."""
    entry = await _setup(hass, energy_manager, std_prefs)
    hub = entry.runtime_data
    ws = await hass_ws_client(hass)
    calls = _spy_settings_changed(hub, monkeypatch)

    if row.prepare is not None:
        row.prepare(aioclient_mock)

    state = await _read_state(ws, row)
    first = row.build(state, 0)

    answer1 = await _send_save(ws, row, first)
    if row.settle is not None:
        await row.settle(hub)
    await hass.async_block_till_done()
    assert answer1["result"]["ok"] is True
    assert calls[0] == 1

    answer2 = await _send_save(ws, row, row.build(await _read_state(ws, row), 1))
    if row.settle is not None:
        await row.settle(hub)
    await hass.async_block_till_done()
    assert answer2["result"]["ok"] is True
    assert calls[0] == 2

    # Replaying the first request, with the token it used, is now stale.
    replay = await _send_save(ws, row, first)
    await hass.async_block_till_done()
    assert replay["result"] == {
        "ok": False,
        "refused": {"code": "conflict", "field": None},
    }


async def test_a_panel_save_of_the_default_values_keeps_the_token(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: EnergyManager,
    std_prefs: dict[str, Any],
) -> None:
    """Saving the effective defaults writes the three keys explicitly; the token hashes effective values."""
    entry = await _setup(hass, energy_manager, std_prefs)
    ws = await hass_ws_client(hass)

    before = await _read_state(ws, SECTION_SAVES[0])
    token = before["expect"]["options"]
    assert dict(entry.options) == {}

    answer = await _send_save(ws, SECTION_SAVES[0], SECTION_SAVES[0].same(before))
    await hass.async_block_till_done()
    assert answer["result"]["ok"] is True, answer

    after = await _read_state(ws, SECTION_SAVES[0])
    assert after["expect"]["options"] == token
    assert after["values"] == before["values"]
