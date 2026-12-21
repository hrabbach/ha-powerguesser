"""A synthetic reference day for the windowed sign self-check (D-29).

``tests/fixtures/reference_day.csv`` held one recorded real day, already public.
D-29 replaces it with this generator: the same five values per row, built at test
time from a fixed seed, so no recorded household data sits in the tree.

Sign convention (the same the self-check uses):

    gross = grid_w + max(solar_w, 0) + battery_w

``grid_w`` is grid import (negative while the roof exports), ``solar_w`` is
generation, and ``battery_w`` is positive while the battery discharges to the
house. ``metered_w`` is the measured plug load, always at least 200 W below
gross, so the day is quiet as configured while negating ``battery_w`` makes the
evening discharge drive gross far below the tolerance and trip ``negative_gross``.
"""

from __future__ import annotations

import numpy as np

STEP_S = 30.0
ROWS = 2880  # one day at 30 s


def _solar_w(hour: float) -> float:
    """A roof curve: zero outside 07:00-18:00, peaking near midday."""
    if hour < 7.0 or hour > 18.0:
        return 0.0
    return 3200.0 * float(np.sin(np.pi * (hour - 7.0) / 11.0))


def _battery_w(hour: float, solar: float) -> float:
    """Charge from the roof at midday, discharge to the house evening and night."""
    if 9.0 <= hour < 16.0:
        return -min(0.55 * solar, 1400.0)  # charging (consuming)
    if 17.0 <= hour < 23.0:
        return 1100.0  # evening discharge
    if hour >= 23.0 or hour < 6.0:
        return 500.0  # overnight discharge
    return 0.0


def _metered_w(t_s: float) -> float:
    """A few rectangular plug loads across the day, always well below gross."""
    hour = t_s / 3600.0
    load = 0.0
    if 6.5 <= hour < 7.0:
        load += 800.0  # kettle
    if 8.0 <= hour < 8.5:
        load += 450.0  # toaster
    if 12.0 <= hour < 13.5:
        load += 900.0  # oven at midday
    if 18.0 <= hour < 19.5:
        load += 600.0  # evening cooking
    if 21.0 <= hour < 22.5:
        load += 300.0  # television
    return load


def reference_day(seed: int = 20261219) -> list[tuple[float, float, float, float, float]]:
    """Return one synthetic day of ``(t_s, grid_w, solar_w, battery_w, metered_w)`` rows."""
    rng = np.random.default_rng(seed)
    rows: list[tuple[float, float, float, float, float]] = []
    for i in range(ROWS):
        t_s = i * STEP_S
        hour = t_s / 3600.0
        base = 120.0 + float(rng.normal(0.0, 15.0))  # always-on base load
        unmetered = 250.0 + float(rng.normal(0.0, 30.0))  # background, not metered
        metered = _metered_w(t_s)
        gross = base + unmetered + metered
        solar = _solar_w(hour)
        battery = _battery_w(hour, solar)
        grid = gross - solar - battery
        rows.append((t_s, grid, solar, battery, metered))
    return rows
