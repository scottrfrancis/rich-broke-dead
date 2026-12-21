"""Bringing in a plan from another planner, and fitting our model to its answer.

Most planners (Boldin, ProjectionLab, a spreadsheet) can show a deterministic
savings balance for each year at an average return. That path already folds
in everything the planner models: income, spending, taxes, Social Security,
conversions, one-off charges. implied_draws recovers what left the portfolio
each year, so the same cash flows can be run through market paths here. This
is an Adapter: any planner that can give a balance path plugs in.
"""

from __future__ import annotations

import copy
import math


def implied_draws(balances: list[float], real_return: float) -> list[float]:
    """Net amount leaving the portfolio each year, given end-of-year balances.

    balances[0] is the balance before the first plan year. The draw is taken
    at the start of the year and the rest grows at real_return, matching
    balance_path, so replaying the draws at that return gives the balances back.
    """
    return [balances[i] - balances[i + 1] / (1.0 + real_return)
            for i in range(len(balances) - 1)]


def percentile_crossing(paths: list[list[float]], years: list[int],
                        pct: float = 0.10) -> int | None:
    """The year the pct-th percentile balance goes below zero and stays there."""
    n = len(paths)
    k = max(0, math.ceil(pct * n) - 1)
    series = [sorted(p[i] for p in paths)[k] for i in range(len(years))]
    if series[-1] >= 0:
        return None
    i = len(series) - 1
    while i > 0 and series[i - 1] < 0:
        i -= 1
    return years[i]


def calibrate_stdev(scenario: dict, target: float, lo: float = 0.0005, hi: float = 0.6,
                    tolerance: float = 1e-4) -> float:
    """The lognormal stdev at which the scenario's success rate meets the target.

    Keeps the scenario's mean, path count and seed, so every trial uses the
    same random numbers and success falls steadily as the stdev rises.
    """
    from .scenario import run_scenario

    def success(stdev: float) -> float:
        trial = copy.deepcopy(scenario)
        trial["returns"] = dict(trial["returns"], model="lognormal", stdev=stdev)
        return run_scenario(trial).success_rate

    high, low = success(lo), success(hi)
    if not low <= target <= high:
        raise ValueError(
            f"success runs from {high:.3f} to {low:.3f} across stdev {lo}-{hi}; "
            f"{target:.3f} is out of reach")
    while hi - lo > tolerance:
        mid = (lo + hi) / 2
        if success(mid) >= target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
