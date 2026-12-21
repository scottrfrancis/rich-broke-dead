"""Return models: the market paths a portfolio is run through.

Two interchangeable models (Strategy): replaying history year by year, and
drawing independent lognormal years. Both produce real (after-inflation)
portfolio returns, net of fees.
"""

import math
import statistics

import pytest

from rbd.markets import Allocation, HistoricalCycles, Lognormal, YearReturns, load_shiller


def history(n, stock=0.10, bond=0.02, start=1900):
    return [YearReturns(start + i, stock + i / 100, bond, 0.03) for i in range(n)]


# --- the data ----------------------------------------------------------

def test_shiller_history_runs_without_gaps_from_1871(real_data):
    years = [y.year for y in load_shiller()]
    assert years[0] == 1871
    assert years == list(range(1871, 1871 + len(years)))


def test_shiller_history_holds_the_2008_crash(real_data):
    """January 2008 to January 2009: the S&P lost over a third in real terms."""
    by_year = {y.year: y for y in load_shiller()}
    assert by_year[2008].stock < -0.30


# --- allocation --------------------------------------------------------

def test_an_allocation_that_does_not_add_to_one_is_refused():
    with pytest.raises(ValueError):
        Allocation(stocks=0.8, bonds=0.18, cash=0.0)


def test_portfolio_return_weights_each_asset_and_takes_the_fee():
    alloc = Allocation(stocks=0.75, bonds=0.25, cash=0.0)
    year = YearReturns(2000, stock=0.20, bond=0.04, inflation=0.03)
    assert alloc.real_return(year, fees=0.005) == pytest.approx(0.75 * 0.20 + 0.25 * 0.04 - 0.005)


def test_cash_holds_its_real_value():
    alloc = Allocation(stocks=0.0, bonds=0.0, cash=1.0)
    assert alloc.real_return(YearReturns(2000, 0.2, 0.04, 0.03), fees=0.0) == 0.0


# --- replaying history -------------------------------------------------

def test_history_gives_one_path_per_possible_start_year():
    model = HistoricalCycles(history(10), Allocation(1.0, 0.0, 0.0))
    paths = model.paths(years=4)
    assert [p.label for p in paths] == ["1900", "1901", "1902", "1903", "1904", "1905", "1906"]


def test_each_historical_path_is_consecutive_years():
    model = HistoricalCycles(history(10), Allocation(1.0, 0.0, 0.0))
    third = model.paths(years=4)[2]
    assert third.returns == pytest.approx([0.12, 0.13, 0.14, 0.15])


def test_history_shorter_than_the_plan_is_refused():
    with pytest.raises(ValueError):
        HistoricalCycles(history(5), Allocation(1.0, 0.0, 0.0)).paths(years=6)


# --- drawing at random -------------------------------------------------

def test_lognormal_years_have_the_requested_mean_and_spread():
    model = Lognormal(mean=0.04, stdev=0.12, n_paths=400, seed=7)
    draws = [r for p in model.paths(years=50) for r in p.returns]
    assert statistics.fmean(draws) == pytest.approx(0.04, abs=0.003)
    assert statistics.stdev(draws) == pytest.approx(0.12, abs=0.003)


def test_lognormal_never_loses_more_than_everything():
    model = Lognormal(mean=0.0, stdev=0.6, n_paths=200, seed=1)
    assert min(r for p in model.paths(years=30) for r in p.returns) > -1.0


def test_lognormal_is_repeatable_from_its_seed():
    a = Lognormal(mean=0.04, stdev=0.12, n_paths=5, seed=3).paths(years=3)
    b = Lognormal(mean=0.04, stdev=0.12, n_paths=5, seed=3).paths(years=3)
    assert [p.returns for p in a] == [p.returns for p in b]
