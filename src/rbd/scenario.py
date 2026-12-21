"""Scenario runner: a plain dict (read from JSON) in, the stacked odds out.

A scenario names the people, the starting balance, what leaves the portfolio
each year, the asset mix, a return model and a life table. Money is in real
terms (today's dollars) throughout.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .markets import Allocation, HistoricalCycles, Lognormal, load_shiller
from .mortality import LifeTable, all_dead_by_year
from .planner import implied_draws, percentile_crossing
from .simulate import (
    band_shares, balance_path, ever_broke_while_alive, stack_with_mortality, success_rate,
    yearly_draws,
)


@dataclass
class Result:
    title: str
    years: list[int]
    age_labels: list[str]
    wedges: list[dict[str, float]]
    success_rate: float
    n_paths: int
    peak_broke: float
    peak_broke_year: int
    p10_crossing: int | None = None
    ever_broke_alive: float = 0.0
    describe: dict = field(default_factory=dict)

    def summary(self) -> dict:
        last = self.wedges[-1]
        return {
            "title": self.title,
            "first_year": self.years[0],
            "last_year": self.years[-1],
            "paths": self.n_paths,
            "success_rate": self.success_rate,
            "peak_alive_and_broke": self.peak_broke,
            "peak_alive_and_broke_year": self.peak_broke_year,
            "p10_crossing_year": self.p10_crossing,
            "ever_broke_while_someone_alive": self.ever_broke_alive,
            "last_year_wedges": last,
            **self.describe,
        }


def _return_model(scenario: dict):
    spec = scenario.get("returns", {"model": "historical"})
    model = spec.get("model")
    if model == "historical":
        alloc = Allocation(**scenario["allocation"])
        return HistoricalCycles(load_shiller(spec.get("csv")), alloc,
                                fees=scenario.get("fees", 0.0))
    if model == "lognormal":
        return Lognormal(spec["mean"], spec["stdev"], n_paths=spec.get("paths", 10_000),
                         seed=spec.get("seed"))
    raise ValueError(f"unknown return model {model!r}: use 'historical' or 'lognormal'")


def _life_table(scenario: dict) -> LifeTable:
    spec = scenario.get("mortality", {"table": "ssa-period"})
    if spec.get("table") == "ssa-period":
        return LifeTable.ssa_period()
    if "csv" in spec:
        return LifeTable.from_csv(spec["csv"])
    raise ValueError(f"unknown life table {spec!r}")


def _flows(scenario: dict) -> tuple[int, float, list[float] | None]:
    """Plan length, starting balance and extra cash flows, from either form of input."""
    path = scenario.get("savings_path")
    if path is None:
        return scenario["years"], scenario["start_balance"], scenario.get("cash_flows")
    balances = path["balances"]
    n = len(balances) - 1
    if scenario.get("years", n) != n:
        raise ValueError(f"savings_path covers {n} years, the scenario says {scenario['years']}")
    return n, balances[0], implied_draws(balances, path["real_return"])


def run_scenario(scenario: dict) -> Result:
    n, start, cash_flows = _flows(scenario)
    years = [scenario["start_year"] + i for i in range(n)]
    people = scenario["people"]

    draws = yearly_draws(n, scenario.get("spending", 0.0), scenario.get("tax_rate", 0.0),
                         cash_flows)
    paths = [balance_path(start, draws, p.returns) for p in _return_model(scenario).paths(n)]

    table = _life_table(scenario)
    curves = [table.survival(p["sex"], p["age"], n) for p in people]
    all_dead = all_dead_by_year(curves)
    wedges = stack_with_mortality(band_shares(paths, start), all_dead)

    peak_i = max(range(n), key=lambda i: wedges[i]["broke"])
    labels = ["/".join(str(p["age"] + i) for p in people) for i in range(n)]
    return Result(
        title=scenario.get("title", ""),
        years=years,
        age_labels=labels,
        wedges=wedges,
        success_rate=success_rate(paths),
        n_paths=len(paths),
        peak_broke=wedges[peak_i]["broke"],
        peak_broke_year=years[peak_i],
        p10_crossing=percentile_crossing(paths, years, 0.10),
        ever_broke_alive=ever_broke_while_alive(paths, [1.0 - d for d in all_dead]),
        describe={"people": [f"{p['label']} ({p['sex']}, {p['age']})" for p in people]},
    )
