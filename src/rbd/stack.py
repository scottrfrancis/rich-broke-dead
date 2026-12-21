"""Money and lifetimes together: the stacked chart and the measures read from it.

Markets and lifetimes are independent. For one person the chart stacks dead,
broke, then the four balance bands. For a couple it stacks both dead, widowed
with money left, broke (whoever is alive), then the bands for a couple still
together. The top edge of the broke wedge is then the chance of "broke, or
either partner dead".

A survivor can spend less than the couple did. `survivor_lifts` turns that into
the money each widowed household has in hand, year by year, compared with the
couple's path; it only moves widowed households between broke and money left.
Money that ran out before the death stays out.
"""

from __future__ import annotations

from .household import first_death_weights, household_states
from .money import BANDS, band_shares_at, broke_curve

GREEN = ("below_start", "above_start", "above_2x", "above_5x")


def survivor_lifts(spending, factor: float, income_lost=0.0, growth: float = 0.0,
                   years: int | None = None) -> list[list[float]]:
    """lifts[d][i]: extra money in year i for a survivor widowed in year d.

    From the year after the death, spending falls to `factor` of the couple's,
    less any income the survivor loses (a smaller pension or Social Security
    benefit), and the difference grows at `growth` a year.
    """
    n = years or (len(spending) if isinstance(spending, list) else None)
    if n is None:
        raise ValueError("give spending by year, or the number of years")
    spend = spending if isinstance(spending, list) else [float(spending)] * n
    lost = income_lost if isinstance(income_lost, list) else [float(income_lost)] * n
    saving = [(1.0 - factor) * spend[k] - lost[k] for k in range(n)]
    lifts = [[0.0] * n for _ in range(n)]
    for d in range(n):
        total = 0.0
        for i in range(d + 1, n):
            total = total * (1.0 + growth) + saving[i]
            lifts[d][i] = total
    return lifts


def _survivor_broke(money, broke: list[float], lifts) -> list[list[float]]:
    """sb[d][i]: share broke in year i for a household widowed in year d."""
    n = len(broke)
    sb = [[0.0] * n for _ in range(n)]
    for d in range(n):
        high = broke[d]
        sb[d][d] = high
        for i in range(d + 1, n):
            if lifts is None:
                high = broke[i]
            else:
                high = max(high, money.below(i, -lifts[d][i]))
            sb[d][i] = high
    return sb


def household_wedges(money, curves: list[list[float]], lifts=None) -> list[dict[str, float]]:
    """The stacked chart's wedges for each year, adding to one."""
    n = len(money.years)
    broke = broke_curve(money)
    states = household_states(curves)
    if len(curves) == 1:
        out = []
        for i in range(n):
            shares = band_shares_at(money, i, floor=broke[i])
            year = {"dead": states[i]["dead"]}
            year.update({k: states[i]["alive"] * shares[k] for k in BANDS})
            out.append(year)
        return out

    weights = first_death_weights(curves)
    sb = _survivor_broke(money, broke, lifts)
    out = []
    for i in range(n):
        s = states[i]
        shares = band_shares_at(money, i, floor=broke[i])
        widowed = s["only_0"] + s["only_1"]
        widowed_broke = sum(weights[d][i] * sb[d][i] for d in range(i + 1))
        year = {"both_dead": s["none"], "widowed": widowed - widowed_broke,
                "broke": s["both"] * broke[i] + widowed_broke}
        year.update({k: s["both"] * shares[k] for k in GREEN})
        out.append(year)
    return out


def broke_or_dead(wedges: list[dict[str, float]]) -> list[float]:
    """Chance each year of being broke, or of anyone in the household having died."""
    return [1.0 - sum(w[k] for k in GREEN) for w in wedges]


def anyone_dead(curves: list[list[float]]) -> list[float]:
    """Chance each year that at least one person has died."""
    out = []
    for year in zip(*curves):
        alive = 1.0
        for s in year:
            alive *= s
        out.append(1.0 - alive)
    return out


def threshold_years(curve: list[float], years: list[int], thresholds) -> dict:
    """The first year the curve reaches each threshold, or None."""
    return {t: next((y for c, y in zip(curve, years) if c >= t), None) for t in thresholds}


def death_leads_broke(dead: list[float], broke: list[float], years: list[int]) -> dict:
    """Years when running out is likelier than a death, and the year death leads for good."""
    leads = [y for d, b, y in zip(dead, broke, years) if b > d]
    from_ = None
    for k in range(len(years) - 1, -1, -1):
        if dead[k] > broke[k]:
            from_ = years[k]
        else:
            break
    return {"broke_leads_in": leads, "death_leads_from": from_}


def ever_broke_while_alive(money, curves: list[list[float]], lifts=None) -> float:
    """Chance that the money runs out at a time when someone is alive to need it.

    Each year's new failures are weighted by the chance the household is alive
    in the state they fail in: together, or widowed in a given year.
    """
    broke = broke_curve(money)
    n = len(broke)
    states = household_states(curves)
    together = [s["alive"] if len(curves) == 1 else s["both"] for s in states]
    total = sum((broke[i] - (broke[i - 1] if i else 0.0)) * together[i] for i in range(n))
    if len(curves) == 2:
        weights = first_death_weights(curves)
        sb = _survivor_broke(money, broke, lifts)
        for d in range(n):
            before = broke[d - 1] if d else 0.0
            for i in range(d, n):
                total += (sb[d][i] - before) * weights[d][i]
                before = sb[d][i]
    return total
