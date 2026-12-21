"""Life tables and survival curves.

A life table gives q(x): the chance that someone alive at exact age x dies
before reaching x + 1. Everything else is built from it.

Survival curves are indexed by plan year: element i is the chance the person
is still alive at the end of plan year i, given they were alive at its start.
"""

from __future__ import annotations

import csv

from .sources import SSA_PERIOD_CSV, require

SEXES = ("male", "female")


class LifeTable:
    """Death rates by sex and single year of age."""

    def __init__(self, qx_by_sex: dict[str, list[float]], first_age: int = 0):
        for sex in SEXES:
            if sex not in qx_by_sex:
                raise ValueError(f"life table has no rates for {sex!r}")
        self._qx = {sex: list(qx_by_sex[sex]) for sex in SEXES}
        self.first_age = first_age

    @classmethod
    def from_csv(cls, path) -> "LifeTable":
        """Read a table with columns age, male_qx, female_qx (others ignored).

        Ages must run without gaps but may start at any age, so a cohort table
        can begin where the plan does.
        """
        with open(path, newline="") as f:
            rows = sorted(csv.DictReader(f), key=lambda r: int(r["age"]))
        ages = [int(r["age"]) for r in rows]
        if ages != list(range(ages[0], ages[0] + len(ages))):
            raise ValueError("life table ages must run one year apart without gaps")
        return cls({
            "male": [float(r["male_qx"]) for r in rows],
            "female": [float(r["female_qx"]) for r in rows],
        }, first_age=ages[0])

    @classmethod
    def ssa_period(cls) -> "LifeTable":
        """SSA's latest period life table, from the data folder (docs/data.md)."""
        return cls.from_csv(require(SSA_PERIOD_CSV))

    def qx(self, sex: str, age: int) -> float:
        """Chance of dying within the year at this age. Past the table, certain death."""
        rates = self._rates(sex)
        if age < self.first_age:
            raise ValueError(f"this table starts at age {self.first_age}, not {age}")
        i = age - self.first_age
        return rates[i] if i < len(rates) else 1.0

    def survival(self, sex: str, start_age: int, years: int) -> list[float]:
        self._rates(sex)
        alive, curve = 1.0, []
        for i in range(years):
            alive *= 1.0 - self.qx(sex, start_age + i)
            curve.append(alive)
        return curve

    def life_expectancy(self, sex: str, age: int) -> float:
        """Complete expectation of life: curtate years plus half a year."""
        horizon = len(self._rates(sex)) + self.first_age - age + 1
        return sum(self.survival(sex, age, horizon)) + 0.5

    def _rates(self, sex: str) -> list[float]:
        if sex not in self._qx:
            raise ValueError(f"sex must be one of {SEXES}, not {sex!r}")
        return self._qx[sex]


def all_dead_by_year(survival_curves: list[list[float]]) -> list[float]:
    """Chance that everyone is dead by the end of each year.

    Lifetimes are treated as independent, so this is the product of each
    person's chance of having died.
    """
    years = len(survival_curves[0])
    result = []
    for i in range(years):
        p = 1.0
        for curve in survival_curves:
            p *= 1.0 - curve[i]
        result.append(p)
    return result
