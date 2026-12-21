"""Return models: the market paths a portfolio is run through.

Every model produces Paths of real (after-inflation) annual portfolio returns,
net of fees, so the simulation never needs to know which model made them.
That is the Strategy pattern: HistoricalCycles and Lognormal are swappable.
"""

from __future__ import annotations

import csv
import math
import random
from dataclasses import dataclass

from .sources import SHILLER_CSV, require


@dataclass(frozen=True)
class YearReturns:
    """One calendar year of real returns, January to January."""
    year: int
    stock: float
    bond: float
    inflation: float


@dataclass(frozen=True)
class Allocation:
    """Target weights, rebalanced every year."""
    stocks: float
    bonds: float
    cash: float

    def __post_init__(self):
        if abs(self.stocks + self.bonds + self.cash - 1.0) > 1e-9:
            raise ValueError(
                f"allocation must add to 1, not {self.stocks + self.bonds + self.cash}")

    def real_return(self, year: YearReturns, fees: float = 0.0) -> float:
        """Real portfolio return for the year. Cash is taken to hold its real value."""
        return self.stocks * year.stock + self.bonds * year.bond - fees


@dataclass(frozen=True)
class Path:
    """One possible future: a label and a real return for each plan year."""
    label: str
    returns: list[float]


def load_shiller(path=None) -> list[YearReturns]:
    """Annual real returns derived from Robert Shiller's data (docs/data.md).

    Reads the data folder unless given a path to a CSV of the same form.
    """
    with open(path or require(SHILLER_CSV), newline="") as f:
        return [
            YearReturns(int(r["year"]), float(r["real_stock_return"]),
                        float(r["real_bond_return"]), float(r["inflation"]))
            for r in csv.DictReader(f)
        ]


class HistoricalCycles:
    """Replay every run of consecutive historical years long enough for the plan."""

    def __init__(self, history: list[YearReturns], allocation: Allocation, fees: float = 0.0):
        self.history = history
        self.allocation = allocation
        self.fees = fees

    def paths(self, years: int) -> list[Path]:
        n = len(self.history) - years + 1
        if n < 1:
            raise ValueError(
                f"{len(self.history)} years of history cannot cover a {years}-year plan")
        yearly = [self.allocation.real_return(y, self.fees) for y in self.history]
        return [Path(str(self.history[i].year), yearly[i:i + years]) for i in range(n)]


class Lognormal:
    """Independent years, each a lognormal draw with the given arithmetic mean and stdev.

    The mean and stdev are of the real portfolio return, net of fees.
    """

    def __init__(self, mean: float, stdev: float, n_paths: int = 10_000, seed: int | None = None):
        self.mean, self.stdev = mean, stdev
        self.n_paths, self.seed = n_paths, seed
        self._sigma = math.sqrt(math.log(1.0 + (stdev / (1.0 + mean)) ** 2))
        self._mu = math.log(1.0 + mean) - self._sigma ** 2 / 2

    def paths(self, years: int) -> list[Path]:
        rng = random.Random(self.seed)
        return [
            Path(f"draw {k + 1}",
                 [math.exp(rng.gauss(self._mu, self._sigma)) - 1.0 for _ in range(years)])
            for k in range(self.n_paths)
        ]
