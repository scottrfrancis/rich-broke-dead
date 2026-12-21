"""Where the money stands each year, from simulated paths or a planner's percentile table."""

import random

import pytest

from rbd.money import BANDS, PathsMoney, TableMoney, band_edges, band_shares_at, broke_curve


# --- simulated paths ------------------------------------------------------------

def test_paths_report_the_share_below_a_balance():
    money = PathsMoney([[5.0], [-1.0], [20.0], [8.0]], start=10.0)
    assert money.below(0, 0.0) == 0.25
    assert money.below(0, 10.0) == 0.75


def test_band_shares_from_paths_sort_each_balance_into_its_band():
    money = PathsMoney([[-1.0], [5.0], [15.0], [25.0], [60.0]], start=10.0)
    assert band_shares_at(money, 0) == pytest.approx({"broke": 0.2, "below_start": 0.2,
                                                      "above_start": 0.2, "above_2x": 0.2,
                                                      "above_5x": 0.2})


def test_lifting_every_balance_moves_paths_up_the_bands():
    money = PathsMoney([[-1.0], [5.0], [15.0]], start=10.0)
    lifted = band_shares_at(money, 0, lift=6.0)     # balances become 5, 11 and 21
    assert lifted == pytest.approx({"broke": 0.0, "below_start": 1 / 3, "above_start": 1 / 3,
                                    "above_2x": 1 / 3, "above_5x": 0.0})


def test_a_floor_keeps_paths_broke_that_ran_out_earlier():
    money = PathsMoney([[-1.0], [5.0], [15.0]], start=10.0)
    shares = band_shares_at(money, 0, lift=6.0, floor=1 / 3)
    assert shares["broke"] == pytest.approx(1 / 3)
    assert sum(shares.values()) == pytest.approx(1.0)


# --- a percentile table -----------------------------------------------------------

CUTS = [0.10, 0.25, 0.50, 0.75, 0.90]


def test_the_broke_share_is_where_the_percentile_line_crosses_zero():
    money = TableMoney([2050], CUTS, [[-400, 900, 2900, 6000, 10400]], start=4000)
    assert money.below(0, 0.0) == pytest.approx(0.10 + 0.15 * 400 / 1300)


def test_below_the_lowest_cut_the_first_segment_is_extended():
    money = TableMoney([2049], CUTS, [[70, 1400, 3300, 6300, 10500]], start=4000)
    assert money.below(0, 0.0) == pytest.approx(0.10 - 0.15 * 70 / 1330)


def test_shares_stay_between_zero_and_one_far_outside_the_cuts():
    money = TableMoney([2030], CUTS, [[2800, 3300, 3900, 4600, 5300]], start=4000)
    assert money.below(0, -1e9) == 0.0
    assert money.below(0, 1e9) == 1.0


def test_the_broke_curve_never_falls():
    money = TableMoney([2060, 2061], CUTS, [[-100, 900, 2000, 3000, 4000],
                                            [50, 1000, 2000, 3000, 4000]], start=2000)
    curve = broke_curve(money)
    assert curve[1] == curve[0] > 0


def test_a_table_reads_from_csv_with_any_percentile_columns(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text("year,p5,p50,p95,mean\n2030,-10,100,300,120\n2031,-20,90,320,118\n")
    money = TableMoney.from_csv(path)
    assert money.years == [2030, 2031]
    assert money.cuts == [0.05, 0.50, 0.95]
    assert money.start == 100          # the first year's median, when no start is given
    assert money.below(1, 90) == pytest.approx(0.50)


def test_a_table_with_a_gap_in_its_years_is_refused(tmp_path):
    path = tmp_path / "table.csv"
    path.write_text("year,p10,p90\n2030,1,2\n2032,1,2\n")
    with pytest.raises(ValueError, match="year"):
        TableMoney.from_csv(path)


def test_a_fine_table_recovers_the_bands_of_the_paths_it_came_from():
    rng = random.Random(3)
    paths = [[rng.gauss(1000, 600)] for _ in range(20000)]
    exact = PathsMoney(paths, start=800)
    column = sorted(p[0] for p in paths)
    cuts = [k / 20 for k in range(1, 20)]
    table = TableMoney([2030], cuts, [[column[int(c * len(column))] for c in cuts]], start=800)
    for band, share in band_shares_at(exact, 0).items():
        assert band_shares_at(table, 0)[band] == pytest.approx(share, abs=0.01)


def test_bands_are_listed_from_broke_upwards():
    assert BANDS == ("broke", "below_start", "above_start", "above_2x", "above_5x")


def test_a_table_gives_the_year_a_percentile_goes_under_and_stays():
    rows = [[5, 9], [-1, 9], [2, 9], [-3, 9], [-4, 9]]
    money = TableMoney([2030, 2031, 2032, 2033, 2034], [0.10, 0.90], rows, start=5)
    assert money.crossing(0.10) == 2033
    assert money.crossing(0.90) is None
    assert money.crossing(0.25) is None          # no such cut in the table


def test_band_edges_give_the_share_below_each_balance_threshold():
    money = PathsMoney([[-1.0], [5.0], [15.0], [25.0], [60.0]], start=10.0)
    assert band_edges(money, 0) == pytest.approx([0.2, 0.4, 0.6, 0.8])
