"""Slow contract tests: the real bundle worker subprocess and the event-loop lag of a whole build.

These tests run the real ``_async_run_stage`` (a real subprocess, a real stdout
``done`` event) with no in-process worker fixture, so a mismatch between the
worker's output contract and what the supervisor and the share manager read
cannot hide, and so the bound below is measured against the real thing
(SHARE-04, SC4, T-16-20).

``test_slow_full_build_loop_lag`` measures the Home Assistant event loop from
outside it. A daemon thread posts ``call_soon_threadsafe(record, sent)`` every
20 ms with a real-clock timestamp; the callback records the real-clock time it
waited. A frozen loop clock or a busy loop therefore cannot fool the probe, and
a pause of the loop of ``p`` seconds shows up as a lag of about ``p``.
"""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import threading
import time
from typing import Any

import pytest

from homeassistant.core import HomeAssistant

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import BUFFER_DIR, EXPORT_DIR
from custom_components.powerguesser.engine.export.schema import validate_bundle
from tests.ha.share_helpers import async_setup_share

# The bound on the longest pause of the event loop during a whole build, collection
# included, and during the Share page's polling (never raised to make a test pass).
MAX_LOOP_LAG_S = 0.25
_PROBE_PERIOD_S = 0.02
_POLL_TICK_S = 0.5
_CANDIDATES = 30
_IDS = itertools.count(1)

_STAGE_KEYS = {
    "stage_dir",
    "sha256",
    "content_sha256",
    "total_bytes",
    "sections",
    "refused",
    "limit_bytes",
}


def _real_clock() -> Any:
    """A clock a frozen test time cannot hold: freezegun's real perf_counter, else the stdlib's."""
    try:
        from freezegun import api as freezegun_api

        real = getattr(freezegun_api, "real_perf_counter", None)
        if callable(real):
            return real
    except ImportError:  # pragma: no cover - freezegun ships with the HA test plugin
        pass
    return time.perf_counter


class LoopLagProbe:
    """Measure how long the event loop leaves a posted callback waiting (a thread, outside the loop)."""

    def __init__(self, loop: asyncio.AbstractEventLoop, clock: Any) -> None:
        self._loop = loop
        self._clock = clock
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="loop-lag-probe", daemon=True)
        self.samples: list[tuple[float, float]] = []  # (sent, received) on the real clock

    def _record(self, sent: float) -> None:
        self.samples.append((sent, self._clock()))

    def _run(self) -> None:
        while not self._stop.is_set():
            sent = self._clock()
            try:
                self._loop.call_soon_threadsafe(self._record, sent)
            except RuntimeError:  # the loop closed under the probe
                return
            time.sleep(_PROBE_PERIOD_S)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def lags(self) -> list[float]:
        return [received - sent for sent, received in self.samples]

    def worst_within(self, spans: list[tuple[float, float]]) -> float:
        """Largest lag of a sample whose wait overlapped one of the real-clock ``spans``."""
        worst = 0.0
        for sent, received in self.samples:
            if any(sent < end and received > start for start, end in spans):
                worst = max(worst, received - sent)
        return worst


async def _send(ws: Any, message: dict[str, Any]) -> dict[str, Any]:
    await ws.send_json({"id": next(_IDS), **message})
    return await ws.receive_json()


@pytest.mark.slow
async def test_slow_stage_contract_real_worker(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """The real bundle stage returns exactly the seven stage keys plus stats and a verified file."""
    entry, _seeded = await async_setup_share(hass, hass_storage, energy_manager, std_prefs)
    hub = entry.runtime_data
    share_mgr = hub.share
    rows = review_actions.share_rows(hub, hub.learning.visible_candidates())
    assert len(rows) == 3
    await share_mgr._async_collect(rows, window_enabled=False)
    job_path = share_mgr._job_path()
    assert job_path.is_file()

    outputs = await hub.learning._async_run_stage("bundle", job_path)

    # `stats` is the worker done event's stats block, merged in by the supervisor as
    # {**outputs, "stats": stats}; worker.stage_outputs itself returns the seven keys.
    assert set(outputs) == _STAGE_KEYS | {"stats"}, set(outputs) ^ (_STAGE_KEYS | {"stats"})
    assert isinstance(outputs["stats"], dict) and outputs["stats"]
    assert outputs["refused"] is None
    sha = str(outputs["sha256"])
    gz_path = Path(hass.config.path(BUFFER_DIR, EXPORT_DIR, f"{sha}.json.gz"))
    assert Path(outputs["stage_dir"]) == gz_path.parent
    data = await hass.async_add_executor_job(gz_path.read_bytes)
    assert hashlib.sha256(data).hexdigest() == sha
    assert len(data) == outputs["total_bytes"]
    raw = gzip.decompress(data)
    assert hashlib.sha256(raw).hexdigest() == outputs["content_sha256"]
    bundle = json.loads(raw)
    assert validate_bundle(bundle) == []
    assert len(bundle["signatures"]) == 3
    assert [s["id"] for s in outputs["sections"]][:1] == ["signatures"]


@pytest.mark.slow
async def test_slow_full_build_loop_lag(
    recorder_mock: Any,
    hass: HomeAssistant,
    hass_ws_client: Any,
    hass_storage: dict[str, Any],
    energy_manager: Any,
    std_prefs: dict[str, Any],
) -> None:
    """A whole 30-candidate build, collection included, and the Share polling never pause the loop beyond MAX_LOOP_LAG_S."""
    entry, _seeded = await async_setup_share(
        hass, hass_storage, energy_manager, std_prefs, n_candidates=_CANDIDATES
    )
    hub = entry.runtime_data
    share_mgr = hub.share
    ws_build = await hass_ws_client(hass)
    ws_poll = await hass_ws_client(hass)
    clock = _real_clock()

    # A frozen clock must not pass vacuously: the real clock advances across a real sleep.
    before = clock()
    await hass.async_add_executor_job(time.sleep, 0.05)
    assert clock() - before >= 0.04, "the probe clock does not advance (frozen time)"

    initial = await _send(ws_poll, {"type": "powerguesser/share/state"})
    assert initial["success"] and initial["result"]["ok"] is True, initial
    assert len(initial["result"]["state"]["rows"]) == _CANDIDATES + 1

    probe = LoopLagProbe(hass.loop, clock)
    state_spans: list[tuple[float, float]] = []
    states_seen: list[str | None] = []
    building = True

    async def _read_state() -> None:
        start = clock()
        answer = await _send(ws_poll, {"type": "powerguesser/share/state"})
        state_spans.append((start, clock()))
        assert answer["success"] and answer["result"]["ok"] is True, answer
        job = answer["result"]["state"]["job"]
        states_seen.append(None if job is None else str(job["state"]))
        assert len(answer["result"]["state"]["rows"]) == _CANDIDATES + 1

    async def _poller() -> None:
        # One share/state read per tick during the whole build, ticks compressed to
        # 0.5 s of real time (the panel polls every 3 s, so this is the stricter load).
        while building:
            await _read_state()
            await hass.async_add_executor_job(time.sleep, _POLL_TICK_S)

    probe.start()
    try:
        async with asyncio.timeout(240):
            poller = asyncio.create_task(_poller())
            started = await _send(ws_build, {"type": "powerguesser/share/build"})
            assert started["success"] and started["result"]["ok"] is True, started
            wrapper = share_mgr._wrapper_task
            assert wrapper is not None, "the build wrapper must be running"
            await wrapper
            building = False
            await poller
            await hass.async_block_till_done()
            # The steady-state poll after the build: one read per tick, five ticks.
            for _ in range(5):
                await _read_state()
                await hass.async_add_executor_job(time.sleep, _POLL_TICK_S)
    finally:
        probe.stop()
        building = False

    lags = probe.lags()
    worst = max(lags)
    worst_state = probe.worst_within(state_spans)
    print(
        f"CI loop-lag baseline: worst loop pause overall {worst:.3f} s, "
        f"inside share/state reads {worst_state:.3f} s, "
        f"{len(lags)} samples, {len(state_spans)} share/state reads, "
        f"{_CANDIDATES + 1} rows (bound {MAX_LOOP_LAG_S} s)"
    )

    assert len(lags) >= 10, "the probe recorded too few samples to mean anything"
    assert "running" in states_seen, "no share/state read answered a running job"
    assert worst < MAX_LOOP_LAG_S, f"the loop paused {worst:.3f} s"
    assert worst_state < MAX_LOOP_LAG_S, f"a share/state read paused the loop {worst_state:.3f} s"

    final = await _send(ws_poll, {"type": "powerguesser/share/state"})
    state = final["result"]["state"]
    assert state["job"] is None and state["build"] is not None
    assert state["stale"] is None
    assert len(state["build"]["build_id"]) == 64
