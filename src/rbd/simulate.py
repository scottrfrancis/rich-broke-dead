"""Portfolio paths, balance bands and the rich/broke/dead stack.

All money is in real terms (today's dollars). A path's balance is recorded at
the end of each plan year. Once a path is broke it stays broke: a recovery in
markets does not refill an account that is already empty.
"""

from __future__ import annotations

BANDS = ("broke", "below_start", "above_start", "above_2x", "above_5x")


def yearly_draws(years: int, spending: float, tax_rate: float = 0.0,
                 cash_flows: list[float] | None = None) -> list[float]:
    """What leaves the portfolio each year.

    Spending is grossed up for an average tax rate. cash_flows adds a further
    amount per year: positive is an extra expense, negative is income.
    """
    if cash_flows is not None and len(cash_flows) < years:
        raise ValueError(f"cash_flows covers {len(cash_flows)} years, the plan needs {years}")
    base = spending / (1.0 - tax_rate)
    extra = cash_flows or [0.0] * years
    return [base + extra[i] for i in range(years)]


def balance_path(start: float, draws: list[float], returns: list[float]) -> list[float]:
    """End-of-year balances: withdraw at the start of the year, then grow."""
    balance, out = start, []
    for draw, r in zip(draws, returns):
        if balance < 0:
            out.append(balance)
            continue
        balance -= draw
        if balance >= 0:
            balance *= 1.0 + r
        out.append(balance)
    return out


def _band(balance: float, start: float) -> str:
    if balance < 0:
        return "broke"
    if balance < start:
        return "below_start"
    if balance < 2 * start:
        return "above_start"
    if balance < 5 * start:
        return "above_2x"
    return "above_5x"


def band_shares(paths: list[list[float]], start: float) -> list[dict[str, float]]:
    """For each year, the share of paths in each balance band."""
    n = len(paths)
    years = len(paths[0])
    shares = []
    for i in range(years):
        counts = dict.fromkeys(BANDS, 0)
        for p in paths:
            counts[_band(p[i], start)] += 1
        shares.append({b: counts[b] / n for b in BANDS})
    return shares


def success_rate(paths: list[list[float]]) -> float:
    """Share of paths that never run out."""
    return sum(1 for p in paths if min(p) >= 0) / len(paths)


def stack_with_mortality(shares: list[dict[str, float]],
                         all_dead: list[float]) -> list[dict[str, float]]:
    """Combine balance bands with the chance everyone has died.

    Markets and lifetimes are independent, so the living split their share of
    the chart in the same proportions as the paths.
    """
    stacked = []
    for share, dead in zip(shares, all_dead):
        alive = 1.0 - dead
        year = {"dead": dead}
        year.update({b: alive * share[b] for b in BANDS})
        stacked.append(year)
    return stacked


def ever_broke_while_alive(paths: list[list[float]], someone_alive: list[float]) -> float:
    """Chance of running out of money at a time when someone is still alive to need it.

    For each path, the year it first goes broke is weighted by the chance that
    anyone is alive at the end of that year. Paths that never run out add nothing.
    """
    total = 0.0
    for p in paths:
        for i, balance in enumerate(p):
            if balance < 0:
                total += someone_alive[i]
                break
    return total / len(paths)
