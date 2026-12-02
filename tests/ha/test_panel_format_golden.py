"""Golden display-formatting parity between the panel and the options flow (SC2).

``build_golden`` calls the real Python display functions in
``review_actions`` — never a copy — and the single test compares the committed
``tests/fixtures/panel/golden.json`` with ``build_golden()`` serialised the
same way. The frontend half (``frontend/test/format.test.ts``) reads the same
fixture, so any drift between the panel's formatters and the options flow fails
one side or the other.

The fixture lives under ``tests/`` on purpose: the Python half also runs on the
exported public tree, and ``frontend/test/format.test.ts`` reads the same fixture
there too, because the export now carries all of ``frontend/`` (D-04).

Display formatting only. The weekday and time-of-day selection, the minimum-run
rule and the name rule are Python-backend decisions with no frontend copy
(owner decision 2026-11-28; REQUIREMENTS Out of Scope: review logic in the
panel's frontend), so they are not part of this fixture.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from homeassistant.util import dt as dt_util

from custom_components.powerguesser.review_actions import (
    _clock_time,
    _format_occurrence,
    format_duration,
    format_energy_wh,
    format_gap,
)

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "panel" / "golden.json"

DURATION_INPUTS = [0, 59.9, 60, 89, 90, 150, 3570, 3600, 5400, 86399]
ENERGY_INPUTS = [0, 0.5, 1.5, 2.5, 999.4, 999.5, 1000, 1004.9, 1005, 1234.5, 12345]
GAP_INPUTS = [59, 60, 1770, 3540, 3600, 5400, 172799, 172800, 200000]
CLOCK_INPUTS = [0, 59, 60, 400, 719, 720, 1439, 1440, 1500]


def _ms(year: int, month: int, day: int, hour: int, minute: int = 0) -> int:
    """A UTC-millisecond timestamp from a UTC wall-clock instant."""
    return int(
        datetime(year, month, day, hour, minute, tzinfo=timezone.utc).timestamp()
        * 1000
    )


# Europe/Berlin spring-forward (2026-03-29 01:00 UTC) and fall-back
# (2026-10-25 01:00 UTC) nights, plus a UTC and an America/New_York control.
WHEN_CASES = [
    (_ms(2026, 3, 29, 0, 30), "Europe/Berlin"),  # 01:30 CET, before the jump
    (_ms(2026, 3, 29, 1, 30), "Europe/Berlin"),  # 03:30 CEST, after the jump
    (_ms(2026, 3, 29, 23, 30), "Europe/Berlin"),  # 01:30 CEST, next day
    (_ms(2026, 10, 25, 0, 30), "Europe/Berlin"),  # 02:30 CEST, before the fall
    (_ms(2026, 10, 25, 1, 30), "Europe/Berlin"),  # 02:30 CET, after the fall
    (_ms(2026, 6, 15, 12, 0), "UTC"),
    (_ms(2026, 6, 15, 12, 0), "America/New_York"),
]


def _when_stamp(ms: int, tz_name: str) -> str:
    """The ``%a %Y-%m-%d %H:%M`` stamp of ``_format_occurrence`` in ``tz_name``."""
    previous = dt_util.get_default_time_zone()
    try:
        dt_util.set_default_time_zone(ZoneInfo(tz_name))
        bullet = _format_occurrence({"start_ms": ms})
    finally:
        dt_util.set_default_time_zone(previous)
    # The bullet is "- <when>, <duration>, step <step>, <energy>"; the stamp is
    # everything between the leading "- " and the first comma.
    return bullet[len("- ") :].split(",", 1)[0]


def _pair_rows(inputs: list[float], formatter) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = [
        {"in": value, "out": formatter(value)} for value in inputs
    ]
    rows.append({"in": None, "out": formatter(None)})
    return rows


def build_golden() -> dict[str, object]:
    """The golden fixture: one list of cases per formatter."""
    return {
        "clock": [{"in": value, "out": _clock_time(value)} for value in CLOCK_INPUTS],
        "duration": _pair_rows(DURATION_INPUTS, format_duration),
        "energy": _pair_rows(ENERGY_INPUTS, format_energy_wh),
        "gap": _pair_rows(GAP_INPUTS, format_gap),
        "when": [
            {"ms": ms, "tz": tz_name, "out": _when_stamp(ms, tz_name)}
            for ms, tz_name in WHEN_CASES
        ],
    }


def test_golden_fixture_matches_build_golden() -> None:
    expected = (
        json.dumps(build_golden(), sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    )
    committed = FIXTURE.read_text(encoding="utf-8")
    assert committed == expected, (
        "tests/fixtures/panel/golden.json drifted from build_golden(); "
        "regenerate it from the venv"
    )
