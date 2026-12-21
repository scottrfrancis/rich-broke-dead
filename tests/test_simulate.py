"""Running a portfolio through market paths, and stacking the result with mortality."""

import pytest

from rbd.markets import Allocation, HistoricalCycles, Path, load_shiller
from rbd.simulate import (
    BANDS, balance_path, band_shares, success_rate, stack_with_mortality, yearly_draws,
)


# --- one path ------------------------------------------------------------

def test_with_no_growth_the_money_lasts_exactly_balance_over_spending():
    balances = balance_path(100.0, draws=[25.0] * 6, returns=[0.0] * 6)
    assert balances[:4] == [75.0, 50.0, 25.0, 0.0]
    assert balances[4] < 0


def test_the_withdrawal_comes_out_before_the_year_grows():
    assert balance_path(100.0, draws=[50.0], returns=[0.10]) == [pytest.approx(55.0)]


def test_broke_is_permanent_even_if_markets_recover():
    balances = balance_path(100.0, draws=[150.0, 0.0, 0.0], returns=[0.0, 5.0, 5.0])
    assert all(b < 0 for b in balances)


def test_income_above_spending_adds_to_the_balance():
    assert balance_path(100.0, draws=[-10.0], returns=[0.0]) == [110.0]


# --- the draw each year --------------------------------------------------

def test_spending_is_grossed_up_for_the_average_tax_rate():
    assert yearly_draws(years=2, spending=100_000, tax_rate=0.20) == pytest.approx([125_000, 125_000])


def test_extra_cash_flows_add_to_the_draw():
    draws = yearly_draws(years=3, spending=40_000, cash_flows=[0, -10_000, 5_000])
    assert draws == [40_000, 30_000, 45_000]


def test_cash_flows_must_cover_the_plan():
    with pytest.raises(ValueError):
        yearly_draws(years=3, spending=0, cash_flows=[1, 2])


# --- many paths ----------------------------------------------------------

def test_each_year_sorts_every_path_into_exactly_one_band():
    start = 100.0
    paths = [[-1.0], [50.0], [100.0], [250.0], [600.0]]
    shares = band_shares(paths, start)
    assert shares[0] == {"broke": 0.2, "below_start": 0.2, "above_start": 0.2,
                         "above_2x": 0.2, "above_5x": 0.2}


def test_bands_are_listed_from_broke_upwards():
    assert BANDS == ("broke", "below_start", "above_start", "above_2x", "above_5x")


def test_success_means_never_running_out():
    paths = [[50.0, 10.0], [50.0, -5.0], [20.0, 30.0], [-1.0, -1.0]]
    assert success_rate(paths) == 0.5


# --- stacking with mortality ----------------------------------------------

def test_the_dead_take_their_share_first_and_the_living_split_the_rest():
    shares = [{"broke": 0.5, "below_start": 0.5, "above_start": 0.0,
               "above_2x": 0.0, "above_5x": 0.0}]
    wedges = stack_with_mortality(shares, all_dead=[0.2])
    assert wedges[0]["dead"] == 0.2
    assert wedges[0]["broke"] == pytest.approx(0.4)
    assert wedges[0]["below_start"] == pytest.approx(0.4)


def test_the_wedges_fill_the_whole_chart_every_year():
    shares = [{"broke": 0.1, "below_start": 0.3, "above_start": 0.3,
               "above_2x": 0.2, "above_5x": 0.1}] * 3
    for year in stack_with_mortality(shares, all_dead=[0.0, 0.5, 0.9]):
        assert sum(year.values()) == pytest.approx(1.0)


# --- the oracle: engaging-data.com's default chart -------------------------

def test_the_engaging_data_default_reads_81_6_percent_on_our_data(real_data):
    """A regression pin, measured 2026-12-20, not an external oracle.

    engaging-data's calculator opens on a 40-year-old with $1,000,000,
    spending $40,000 a year for 50 years, 80/18/2, 0.3% fees, no tax, and
    reads 78% (77.7%: 23 failures in 103 cycles). Our mechanics run on their
    data reproduce their failure count year by year. The gap to our 81.6% is
    their spending timing (-1.9 points), their bond and dividend series
    (-1.8) and their dropping the last cycle (-0.2). See docs/validation.md.

    Measured on Shiller's data through 2022 (the September 2023 copy at Yale), so
    a newer copy is cut back to those years. Shiller revises recent figures now
    and then, which could move this by a path.
    """
    history = [year for year in load_shiller() if year.year <= 2022]
    model = HistoricalCycles(history, Allocation(0.80, 0.18, 0.02), fees=0.003)
    paths = [balance_path(1_000_000, yearly_draws(50, 40_000), p.returns)
             for p in model.paths(years=50)]
    assert len(paths) == 103
    assert success_rate(paths) == pytest.approx(0.816, abs=0.005)


# --- the chance of ever running out while someone is alive ---------------

def test_running_out_counts_only_if_someone_is_alive_when_it_happens():
    from rbd.simulate import ever_broke_while_alive
    paths = [[1.0, -1.0, -1.0], [1.0, 1.0, -1.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]]
    someone_alive = [0.9, 0.5, 0.2]
    assert ever_broke_while_alive(paths, someone_alive) == pytest.approx((0.5 + 0.2) / 4)


def test_a_plan_that_never_runs_out_is_never_broke_while_alive():
    from rbd.simulate import ever_broke_while_alive
    assert ever_broke_while_alive([[1.0, 2.0]], [1.0, 1.0]) == 0.0
