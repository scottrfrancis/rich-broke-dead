"""Scenario runner: a plain dict (read from JSON) in, the stacked odds out.

The money comes from one of two places. With "money": {"table": csv}, it is a
planner's Monte Carlo percentiles by year (rbd.money.TableMoney). Otherwise rbd
simulates it from the starting balance, what leaves the portfolio each year,
the asset mix and a return model. Either way a life table says who is alive,
and an optional "survivor" setting lowers spending after a first death. Money is
in real terms (today's dollars) throughout.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .markets import Allocation, HistoricalCycles, Lognormal, load_shiller
from .money import PathsMoney, TableMoney, band_edges, broke_curve
from .mortality import LifeTable
from .planner import implied_draws, percentile_crossing
from .simulate import balance_path, success_rate, yearly_draws
from .stack import (
    anyone_dead, broke_or_dead, death_leads_broke, ever_broke_while_alive, household_wedges,
    survivor_lifts, threshold_years,
)

DEFAULT_THRESHOLDS = (0.25, 0.50, 0.75)


@dataclass
class Result:
    title: str
    years: list[int]
    age_labels: list[str]
    wedges: list[dict[str, float]]
    success_rate: float
    n_paths: int | None
    peak_broke: float
    peak_broke_year: int
    couple: bool = False
    p10_crossing: int | None = None
    ever_broke_alive: float = 0.0
    broke_or_dead: list[float] = field(default_factory=list)
    money_run_out: list[float] = field(default_factory=list)
    anyone_dead: list[float] = field(default_factory=list)
    band_edges: list[list[float]] = field(default_factory=list)
    thresholds: dict = field(default_factory=dict)
    death_vs_broke: dict = field(default_factory=dict)
    survivor: dict | None = None
    describe: dict = field(default_factory=dict)

    def _ages(self, year: int | None) -> str | None:
        return None if year is None else self.age_labels[self.years.index(year)]

    def summary(self) -> dict:
        passes = {f"{t:.0%}": (None if y is None else {"year": y, "ages": self._ages(y)})
                  for t, y in self.thresholds.items()}
        leads_from = self.death_vs_broke.get("death_leads_from")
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
            "broke_or_dead_thresholds": passes,
            "death_vs_broke": {
                "broke_leads_in": self.death_vs_broke.get("broke_leads_in", []),
                "death_leads_from": (None if leads_from is None else
                                     {"year": leads_from, "ages": self._ages(leads_from)}),
            },
            "survivor": self.survivor,
            "last_year_wedges": self.wedges[-1],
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


def _table_money(scenario: dict) -> TableMoney:
    money = TableMoney.from_csv(scenario["money"]["table"], start=scenario.get("start_balance"))
    if "start_year" in scenario and scenario["start_year"] != money.years[0]:
        raise ValueError(f"start_year {scenario['start_year']} does not match the table, "
                         f"which starts in {money.years[0]}")
    return money


def _simulated_paths(scenario: dict) -> tuple[list[list[float]], float]:
    n, start, cash_flows = _flows(scenario)
    draws = yearly_draws(n, scenario.get("spending", 0.0), scenario.get("tax_rate", 0.0),
                         cash_flows)
    return [balance_path(start, draws, p.returns) for p in _return_model(scenario).paths(n)], start


def _growth(scenario: dict) -> float:
    if "savings_path" in scenario:
        return scenario["savings_path"]["real_return"]
    returns = scenario.get("returns", {})
    return returns.get("mean", 0.0) if returns.get("model") == "lognormal" else 0.0


def _survivor(scenario: dict, n: int):
    """The lifts a survivor's lower spending gives, and the settings that made them."""
    spec = scenario.get("survivor")
    if not spec:
        return None, None
    spending = spec.get("spending")
    if spending is None:
        if "spending" not in scenario:
            raise ValueError("a survivor setting needs the household's spending to cut: "
                             "give survivor.spending, one amount or one per year")
        spending = scenario["spending"] / (1.0 - scenario.get("tax_rate", 0.0))
    settings = {"spending_factor": spec.get("spending_factor", 1.0), "spending": spending,
                "income_lost": spec.get("income_lost", 0.0),
                "growth": spec.get("growth", _growth(scenario))}
    lifts = survivor_lifts(settings["spending"], settings["spending_factor"],
                           settings["income_lost"], settings["growth"], years=n)
    return lifts, settings


def run_scenario(scenario: dict) -> Result:
    people = scenario["people"]
    if "money" in scenario:
        money, paths = _table_money(scenario), None
    else:
        paths, start = _simulated_paths(scenario)
        money = PathsMoney(paths, start, first_year=scenario["start_year"])
    years = money.years
    n = len(years)

    table = _life_table(scenario)
    curves = [table.survival(p["sex"], p["age"], n) for p in people]
    lifts, survivor = _survivor(scenario, n)
    wedges = household_wedges(money, curves, lifts)
    run_out = broke_curve(money)
    dead = anyone_dead(curves)
    curve = broke_or_dead(wedges)

    if paths is not None:
        success, n_paths, p10 = success_rate(paths), len(paths), percentile_crossing(paths, years)
    else:
        spec = scenario["money"]
        success, n_paths = spec.get("success_rate", 1.0 - run_out[-1]), spec.get("paths")
        p10 = money.crossing(0.10)

    peak_i = max(range(n), key=lambda i: wedges[i]["broke"])
    labels = ["/".join(str(p["age"] + i) for p in people) for i in range(n)]
    return Result(
        title=scenario.get("title", ""),
        years=years,
        age_labels=labels,
        wedges=wedges,
        success_rate=success,
        n_paths=n_paths,
        peak_broke=wedges[peak_i]["broke"],
        peak_broke_year=years[peak_i],
        couple=len(people) == 2,
        p10_crossing=p10,
        ever_broke_alive=ever_broke_while_alive(money, curves, lifts),
        broke_or_dead=curve,
        money_run_out=run_out,
        anyone_dead=dead,
        band_edges=[band_edges(money, i, floor=run_out[i]) for i in range(n)],
        thresholds=threshold_years(curve, years, scenario.get("thresholds", DEFAULT_THRESHOLDS)),
        death_vs_broke=death_leads_broke(dead, run_out, years),
        survivor=survivor,
        describe={"people": [f"{p['label']} ({p['sex']}, {p['age']})" for p in people]},
    )
