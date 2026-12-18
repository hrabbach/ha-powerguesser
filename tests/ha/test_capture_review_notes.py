"""HA tests for the D-07 dismissed-shape note and the D-06 orphan notice (Plan 08-07 Task 2).

A deliberate capture of a dismissed preview's shape stays visible in Review with
a "similar to a candidate you dismissed" label note and a ``similar_dismissed``
capture result; orphaned captures surface in Review as ``orphan_count`` of the
review list and as the ``capture_orphans`` Repairs issue carrying the count, in
the locked D-06 wording.
"""

import copy
import itertools
import json
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from custom_components.powerguesser import review_actions
from custom_components.powerguesser.const import DOMAIN, ISSUE_CAPTURE_ORPHANS
from custom_components.powerguesser.engine.intervals import ProfileSnapshot, gate
from tests.conftest import (
    async_fill_synth_buffer,
    async_set_power,
    async_setup_via_flow,
    make_switched_candidate,
    seed_candidates,
)
from tests.fixtures.learning.synth import SynthSpec

_GRID_S = 30


def _pin_grid(entry: Any) -> None:
    enabled, disabled = gate(float(_GRID_S), False)
    entry.runtime_data.profile_coordinator.async_set_updated_data(
        ProfileSnapshot(
            sources={},
            effective_s=float(_GRID_S),
            assumed=False,
            enabled=enabled,
            disabled=disabled,
        )
    )


def _iso_utc(ms: int) -> str:
    return dt_util.utc_from_timestamp(ms / 1000.0).isoformat()


async def _setup_capture(
    hass: HomeAssistant,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
    *,
    candidates: list[dict[str, Any]] | None = None,
    spec: SynthSpec | None = None,
) -> tuple[Any, Any]:
    if candidates:
        seed_candidates(hass_storage, candidates)
    energy_manager.data = copy.deepcopy(std_prefs)
    async_set_power(hass, "sensor.grid_power", 500)
    async_set_power(hass, "sensor.solar_power", 0)
    async_set_power(hass, "sensor.battery_power", 0)
    async_set_power(hass, "sensor.washer_power", 0)
    entry = await async_setup_via_flow(hass)
    _pin_grid(entry)
    await hass.async_block_till_done()
    data = await async_fill_synth_buffer(hass, entry, spec or SynthSpec(days=3))
    return entry, data


async def _capture_window(
    hass: HomeAssistant,
    *,
    start_ms: int,
    end_ms: int,
    label: str = "run",
    target_type: str = "new_device",
    target: str = "Kettle",
) -> dict[str, Any]:
    return await hass.services.async_call(
        DOMAIN,
        "capture_window",
        {
            "start": _iso_utc(start_ms),
            "end": _iso_utc(end_ms),
            "label": label,
            "target_type": target_type,
            "target": target,
        },
        blocking=True,
        return_response=True,
    )


_IDS = itertools.count(1)


async def _dismiss(entry: Any, sig_id: str) -> None:
    """Dismiss a preview/candidate through the shared review backend."""
    await review_actions.async_dismiss_candidate(entry.runtime_data, sig_id)


async def _review_list(ws: Any) -> dict[str, Any]:
    """The panel's review list: candidates, total and orphan_count."""
    await ws.send_json({"id": next(_IDS), "type": "powerguesser/review/list"})
    answer = await ws.receive_json()
    assert answer["success"], answer
    return answer["result"]


def _orphan_wording() -> str:
    """The description of the capture_orphans Repairs issue, the D-06 wording."""
    strings = json.loads(
        (
            Path(__file__).resolve().parents[2]
            / "custom_components"
            / "powerguesser"
            / "strings.json"
        ).read_text(encoding="utf-8")
    )
    return strings["issues"]["capture_orphans"]["description"]


async def test_capture_of_dismissed_shape_is_visible_with_note(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """Recapturing a dismissed preview's shape stays visible with a note."""
    entry, data = await _setup_capture(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    on_ms, off_ms = data.kettle_runs[-1]

    first = await _capture_window(hass, start_ms=on_ms - 45_000, end_ms=off_ms + 50_000)
    dismissed_id = first["target"]["id"]
    # No dismissed candidate yet: neither note nor similar_dismissed.
    assert first["result"]["similar_dismissed"] is None
    before = next(
        c
        for c in hub.learning.visible_candidates()
        if c["signature_id"] == dismissed_id
    )
    assert "similar to a candidate you dismissed" not in hub.learning.candidate_label(
        before
    )

    await _dismiss(entry, dismissed_id)
    assert hub.learning.review.decisions[dismissed_id]["status"] == "dismissed"

    # Capture the same run again as a new device: the preview matches D's boxes.
    second = await _capture_window(
        hass, start_ms=on_ms - 45_000, end_ms=off_ms + 50_000, target="Kettle again"
    )
    assert second["result"]["similar_dismissed"] == dismissed_id

    visible = hub.learning.visible_candidates()
    assert len(visible) == 1
    label = hub.learning.candidate_label(visible[0])
    assert label.endswith(" — similar to a candidate you dismissed")

    # The panel's candidate view carries the same note as a flag.
    ws = await hass_ws_client(hass)
    await ws.send_json(
        {
            "id": next(_IDS),
            "type": "powerguesser/review/candidate",
            "signature_id": visible[0]["signature_id"],
        }
    )
    answer = await ws.receive_json()
    assert answer["success"], answer
    assert answer["result"]["candidate"]["similar_dismissed"] is True


async def test_review_shows_orphan_notice(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """The review list's orphan_count and the capture_orphans issue carry the D-06 count, else 0."""
    cand = make_switched_candidate("sig-toaster", "Toaster")
    entry, data = await _setup_capture(
        hass, energy_manager, std_prefs, hass_storage, candidates=[cand]
    )
    hub = entry.runtime_data
    on_ms, off_ms = data.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    listed = await _review_list(ws)
    assert listed["orphan_count"] == 0

    first = await _capture_window(hass, start_ms=on_ms - 45_000, end_ms=off_ms + 50_000)
    sig = first["target"]["id"]
    await _capture_window(
        hass,
        start_ms=on_ms - 45_000,
        end_ms=off_ms + 50_000,
        target_type="candidate",
        target="Kettle",
    )
    await _dismiss(entry, sig)
    assert len(hub.captures.orphans()) == 2

    listed = await _review_list(ws)
    assert listed["orphan_count"] == 2
    issue = ir.async_get(hass).issues[(DOMAIN, ISSUE_CAPTURE_ORPHANS)]
    assert issue.translation_placeholders["count"] == "2"
    assert "target no longer exists: reassign or delete" in _orphan_wording()


async def test_review_orphan_only_aborts_with_count(
    hass: HomeAssistant,
    hass_ws_client: Any,
    energy_manager: Any,
    std_prefs: dict[str, Any],
    hass_storage: dict[str, Any],
) -> None:
    """With no candidates but an orphan capture the list is empty and counts the orphan; else it counts none."""
    entry, data = await _setup_capture(hass, energy_manager, std_prefs, hass_storage)
    hub = entry.runtime_data
    on_ms, off_ms = data.kettle_runs[-1]
    ws = await hass_ws_client(hass)

    # No candidates and no captures: the list is empty and counts no orphan.
    listed = await _review_list(ws)
    assert listed["candidates"] == []
    assert listed["orphan_count"] == 0

    first = await _capture_window(hass, start_ms=on_ms - 45_000, end_ms=off_ms + 50_000)
    sig = first["target"]["id"]
    await _dismiss(entry, sig)
    assert hub.learning.visible_candidates() == []
    assert len(hub.captures.orphans()) == 1

    listed = await _review_list(ws)
    assert listed["candidates"] == []
    assert listed["orphan_count"] == 1
    issue = ir.async_get(hass).issues[(DOMAIN, ISSUE_CAPTURE_ORPHANS)]
    assert issue.translation_placeholders["count"] == "1"
    assert "target no longer exists: reassign or delete" in _orphan_wording()
