"""Portfolio paths: what leaves the portfolio each year, and the balances it leaves.

All money is in real terms (today's dollars). A path's balance is recorded at
the end of each plan year. Once a path is broke it stays broke: a recovery in
markets does not refill an account that is already empty.
"""

from __future__ import annotations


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


def success_rate(paths: list[list[float]]) -> float:
    """Share of paths that never run out."""
    return sum(1 for p in paths if min(p) >= 0) / len(paths)
