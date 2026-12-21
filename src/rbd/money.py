"""Where the money stands each year: the share of paths below any balance.

Two sources, one interface (a Strategy). PathsMoney reads simulated balance
paths. TableMoney reads a planner's Monte Carlo percentiles by year, such as the
10th, 25th, 50th, 75th and 90th: a straight line between the cuts gives the share
below any balance, and the end segments are extended past the outermost cuts.
Both expose `years`, `start` and `below(i, x)`; the functions at the bottom work
on either.
"""

from __future__ import annotations

import csv
from bisect import bisect_left

BANDS = ("broke", "below_start", "above_start", "above_2x", "above_5x")


class PathsMoney:
    """Simulated end-of-year balances, one list per path."""

    def __init__(self, paths: list[list[float]], start: float, first_year: int = 0):
        self.start = start
        self.years = [first_year + i for i in range(len(paths[0]))]
        self._columns = [sorted(p[i] for p in paths) for i in range(len(paths[0]))]

    def below(self, i: int, x: float) -> float:
        column = self._columns[i]
        return bisect_left(column, x) / len(column)


class TableMoney:
    """Percentile balances by year: values[i][k] is the cuts[k] percentile in years[i]."""

    def __init__(self, years: list[int], cuts: list[float], values: list[list[float]],
                 start: float):
        if sorted(cuts) != list(cuts) or len(cuts) < 2:
            raise ValueError("give at least two percentile cuts, lowest first")
        self.years, self.cuts, self.values, self.start = list(years), list(cuts), values, start

    @classmethod
    def from_csv(cls, path, start: float | None = None) -> "TableMoney":
        """Columns: year, then one column per percentile named p5, p10, p50 and so on.

        Other columns are ignored. Without a start balance, the first year's median is used.
        """
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        names = [n for n in rows[0] if n and n[0] == "p" and n[1:].isdigit()]
        names.sort(key=lambda n: int(n[1:]))
        years = [int(r["year"]) for r in rows]
        if years != list(range(years[0], years[0] + len(years))):
            raise ValueError("the table's years must run one apart without a gap")
        values = [[float(r[n]) for n in names] for r in rows]
        cuts = [int(n[1:]) / 100 for n in names]
        if start is None:
            if 0.5 not in cuts:
                raise ValueError("give a start balance: the table has no p50 column")
            start = values[0][cuts.index(0.5)]
        return cls(years, cuts, values, start)

    def below(self, i: int, x: float) -> float:
        points = list(zip(self.values[i], self.cuts))
        for k in range(len(points) - 1):
            (v0, p0), (v1, p1) = points[k], points[k + 1]
            if x <= v1 or k == len(points) - 2:
                if v1 == v0:
                    share = p1 if x >= v1 else p0
                else:
                    share = p0 + (p1 - p0) * (x - v0) / (v1 - v0)
                return min(1.0, max(0.0, share))
        return 1.0

    def crossing(self, pct: float) -> int | None:
        """The year the pct cut goes below zero and stays there, if the table has that cut."""
        if pct not in self.cuts:
            return None
        k = self.cuts.index(pct)
        series = [row[k] for row in self.values]
        if series[-1] >= 0:
            return None
        i = len(series) - 1
        while i > 0 and series[i - 1] < 0:
            i -= 1
        return self.years[i]


def broke_curve(money) -> list[float]:
    """Share of paths that have run out by each year. Running out is permanent."""
    curve, high = [], 0.0
    for i in range(len(money.years)):
        high = max(high, money.below(i, 0.0))
        curve.append(high)
    return curve


def band_edges(money, i: int, lift: float = 0.0, floor: float = 0.0) -> list[float]:
    """Share of paths below zero, the start, twice it and five times it in year i.

    Read as percentiles, these are the band edges: broke runs from p0 to the first,
    below start from there to the second, and so on. `lift` raises every balance by
    that amount, as when a survivor spends less. `floor` is the least share that is
    broke, for paths that ran out earlier.
    """
    start = money.start
    edges = [money.below(i, t - lift) for t in (0.0, start, 2 * start, 5 * start)]
    edges[0] = max(edges[0], floor)
    for k in range(1, 4):
        edges[k] = max(edges[k], edges[k - 1])
    return edges


def band_shares_at(money, i: int, lift: float = 0.0, floor: float = 0.0) -> dict[str, float]:
    """Share of paths in each balance band in year i (see band_edges for lift and floor)."""
    edges = band_edges(money, i, lift, floor)
    return {"broke": edges[0], "below_start": edges[1] - edges[0],
            "above_start": edges[2] - edges[1], "above_2x": edges[3] - edges[2],
            "above_5x": 1.0 - edges[3]}
