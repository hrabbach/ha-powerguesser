"""The consented power window (plan 16-06, SHARE-03 engine half, SC3, OQ2).

With the window enabled the bundle carries the last 28 days, ending at and
including the buffer's latest gross sample, of whole-house gross and residual
power as relative means of at least 5 minutes: whole grid steps (step_s >= 300),
ints, null for a block with fewer than half its steps finite. Flat buffers (one
gross channel, no jitter) let each test say exactly which sample lands in which
block. Disabled, the bundle has no window and the manifest no window section.
"""

import json
from pathlib import Path
import re
from typing import Any
import warnings

import pytest

from custom_components.powerguesser.engine.export import schema
from custom_components.powerguesser.engine.export.bundle import build_bundle, canonical, pack
from tests.engine.export.bundle_fixtures import (
    CANARIES,
    make_job,
    make_window_job,
)

STEPS_PER_DAY = 2880  # 30 s grid


def _built(job: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw, sections, refused = build_bundle(job)
    assert refused is None
    bundle = json.loads(raw)
    assert schema.validate_bundle(bundle) == []
    return bundle, sections


def _mean_blocks(values: list[int], block: int = 10) -> list[int]:
    return [
        round(sum(values[i : i + block]) / block) for i in range(0, len(values), block)
    ]


def test_window_disabled(tmp_path: Path) -> None:
    """Window off: no window in the bundle and no window section; anything but true is off."""
    job = make_job(tmp_path, window=False)

    bundle, sections = _built(job)

    assert bundle["window"] is None
    assert [s["id"] for s in sections] == ["signatures", "traces", "validation"]
    for window_flag in ({"enabled": "yes"}, {"enabled": 1}, {}, None):
        other = {**job, "window": window_flag}
        assert _built(other)[0]["window"] is None


def test_window_28_days(tmp_path: Path) -> None:
    """Over 35 days the window is exactly the last 28, ending at the latest gross sample."""
    n = 35 * STEPS_PER_DAY
    # the final 10 steps hold a level of their own; the very last one is the latest sample
    values = [100 + (i % 7) for i in range(n - 10)] + [5000] * 10
    job = make_window_job(tmp_path, values)

    bundle, sections = _built(job)

    window = bundle["window"]
    assert window["step_s"] == 300
    assert len(window["gross_w"]) == len(window["residual_w"]) == 28 * 288 == 8064
    assert window["gross_w"][-1] == 5000  # the latest sample is inside the window
    tail = values[n - 28 * STEPS_PER_DAY :]
    assert window["gross_w"] == _mean_blocks(tail)
    assert window["residual_w"] == window["gross_w"]  # no plug: residual equals gross
    assert all(isinstance(v, int) and not isinstance(v, bool) for v in window["gross_w"])
    assert sections[-1] == {
        "id": "window",
        "bytes": len(canonical(window)),
        "n": 8064,
    }


def test_window_short_buffer_tail(tmp_path: Path) -> None:
    """A step count that is not a whole number of blocks drops the oldest remainder, never the newest."""
    n = 3 * STEPS_PER_DAY + 3
    values = [9999] * 3 + [100 + (i % 7) for i in range(n - 13)] + [5000] * 10
    job = make_window_job(tmp_path, values)

    window = _built(job)[0]["window"]

    assert len(window["gross_w"]) == 864
    assert window["gross_w"][-1] == 5000  # the last block still ends at the latest sample
    assert 9999 not in window["gross_w"]  # the three oldest steps were dropped
    assert window["gross_w"] == _mean_blocks(values[3:])


def test_window_values(tmp_path: Path) -> None:
    """Half the steps finite carries the rounded mean; fewer than half is null; residual is plug-subtracted."""
    values: list[int | None] = (
        [1000, 1001, 1001, 1002, 1004] + [None] * 5  # exactly half finite: a value
        + [1000, 1000, 1000, 1000] + [None] * 6  # 4 of 10: null
        + [1000 + 10 * j for j in range(10)]  # all finite
        + [None] * 10  # none finite: null
    )
    job = make_window_job(tmp_path, values, plug_w=300)

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)  # an all-NaN block must not warn
        window = _built(job)[0]["window"]

    assert window["gross_w"] == [1002, None, 1045, None]  # 1001.6 rounds up
    assert window["residual_w"] == [702, None, 745, None]  # the plug's 300 W subtracted


@pytest.mark.parametrize(
    ("grid_s", "step_s"),
    [(30, 300), (45, 315), (60, 300), (70, 350), (301, 301), (600, 600)],
)
def test_window_grid_steps(tmp_path: Path, grid_s: int, step_s: int) -> None:
    """step_s is whole grid steps of at least 300 s, so it varies with the grid."""
    block = step_s // grid_s
    values = [500] * (3 * block + 1)  # one step too many: the oldest one is dropped
    job = make_window_job(tmp_path, values, grid_s=grid_s)

    window = _built(job)[0]["window"]

    n_blocks = len(values) // block  # 3, or 4 when a block is a single step
    assert window["step_s"] == step_s >= 300
    assert window["step_s"] % grid_s == 0
    assert window["gross_w"] == [500] * n_blocks
    assert window["residual_w"] == [500] * n_blocks


def test_window_short_buffer(tmp_path: Path) -> None:
    """A 3-day buffer gives 3 days; a buffer without gross samples gives empty series and count 0."""
    three_days = make_window_job(tmp_path / "three", [400] * (3 * STEPS_PER_DAY))
    window = _built(three_days)[0]["window"]
    assert len(window["gross_w"]) == 3 * 288

    empty = make_window_job(tmp_path / "empty", [])
    bundle, sections = _built(empty)
    assert bundle["window"] == {"step_s": 300, "gross_w": [], "residual_w": []}
    assert sections[-1] == {"id": "window", "bytes": len(canonical(bundle["window"])), "n": 0}


def test_window_no_components(tmp_path: Path) -> None:
    """Only gross and residual: no phase, plug, session, solar, grid or battery series."""
    job = make_job(tmp_path, window=True)

    bundle, _sections = _built(job)
    raw = canonical(bundle)

    assert set(bundle["window"]) == {"step_s", "gross_w", "residual_w"}
    assert 0 < len(bundle["window"]["gross_w"]) <= 28 * 288
    for word in (b"solar", b"grid", b"battery", b"plug"):
        assert word not in raw, word


def test_window_changes_sha(tmp_path: Path) -> None:
    """Enabling the window changes the SHA-256 and adds a window section counting its steps."""
    off = make_job(tmp_path, window=False)
    on = {**off, "window": {"enabled": True}}

    raw_off, sections_off, _r = build_bundle(off)
    raw_on, sections_on, _r = build_bundle(on)

    assert pack(raw_off)[1] != pack(raw_on)[1]
    assert [s["id"] for s in sections_off] == ["signatures", "traces", "validation"]
    assert [s["id"] for s in sections_on] == ["signatures", "traces", "validation", "window"]
    window = json.loads(raw_on)["window"]
    assert sections_on[-1]["n"] == len(window["gross_w"])
    # the rest of the bundle is untouched by the window
    assert {k: v for k, v in json.loads(raw_on).items() if k != "window"} == {
        k: v for k, v in json.loads(raw_off).items() if k != "window"
    }


def test_window_leak_free(tmp_path: Path) -> None:
    """With the window on, the canary scan still finds nothing: no date, no epoch, no zone."""
    job = make_job(tmp_path, window=True, canaries=True)

    raw, _sections, refused = build_bundle(job)

    assert refused is None
    text = raw.decode("ascii")
    assert json.loads(raw)["window"]["gross_w"]
    for canary in CANARIES:
        assert str(canary) not in text, canary
    assert re.search(r"\d{4}-\d{2}-\d{2}", text) is None
    assert re.search(r"\d{13}", text) is None
    assert "http" not in text and "@" not in text
