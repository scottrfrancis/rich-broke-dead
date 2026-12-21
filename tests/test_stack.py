"""Money and lifetimes together: the stacked chart and the measures read from it."""

import pytest

from rbd.household import first_death_weights, household_states
from rbd.money import PathsMoney, broke_curve
from rbd.stack import (
    broke_or_dead, death_leads_broke, ever_broke_while_alive, household_wedges, survivor_lifts,
    threshold_years,
)

# Four paths over three years: one runs out in year 1 and stays out.
PATHS = [[5.0, -1.0, -1.0], [15.0, 12.0, 30.0], [25.0, 18.0, 9.0], [60.0, 40.0, 55.0]]
MONEY = PathsMoney(PATHS, start=10.0)
HIM, HER = [0.9, 0.7, 0.5], [0.95, 0.85, 0.7]


def test_one_person_stacks_dead_then_broke_then_the_balance_bands():
    wedges = household_wedges(MONEY, [HIM])
    assert list(wedges[1]) == ["dead", "broke", "below_start", "above_start", "above_2x",
                               "above_5x"]
    assert wedges[1]["dead"] == pytest.approx(0.3)
    assert wedges[1]["broke"] == pytest.approx(0.7 * 0.25)
    assert all(sum(w.values()) == pytest.approx(1.0) for w in wedges)


def test_a_couple_stacks_both_dead_then_widowed_then_broke_then_the_bands():
    wedges = household_wedges(MONEY, [HIM, HER])
    states = household_states([HIM, HER])[1]
    assert list(wedges[1])[:3] == ["both_dead", "widowed", "broke"]
    assert wedges[1]["both_dead"] == pytest.approx(states["none"])
    widowed = states["only_0"] + states["only_1"]
    assert wedges[1]["widowed"] == pytest.approx(widowed * 0.75)      # widowed, money left
    assert wedges[1]["broke"] == pytest.approx((states["both"] + widowed) * 0.25)
    assert all(sum(w.values()) == pytest.approx(1.0) for w in wedges)


def test_without_a_survivor_setting_a_couple_reads_like_the_old_single_stack():
    """The green bands and broke match 'everyone alive or not' with markets independent."""
    wedges = household_wedges(MONEY, [HIM, HER])
    states = household_states([HIM, HER])
    for i, w in enumerate(wedges):
        someone = 1 - states[i]["none"]
        assert w["widowed"] + w["broke"] + sum(w[b] for b in ("below_start", "above_start",
                                                             "above_2x", "above_5x")) == \
            pytest.approx(someone)
        assert w["broke"] == pytest.approx(someone * broke_curve(MONEY)[i])


def test_lower_survivor_spending_moves_widowed_households_out_of_broke():
    plain = household_wedges(MONEY, [HIM, HER])
    lifts = survivor_lifts(spending=[10.0, 10.0, 10.0], factor=0.0)   # survivor spends nothing
    helped = household_wedges(MONEY, [HIM, HER], lifts=lifts)
    assert helped[2]["broke"] < plain[2]["broke"]
    assert helped[2]["widowed"] > plain[2]["widowed"]
    assert helped[2]["both_dead"] == plain[2]["both_dead"]


def test_a_survivor_cannot_recover_money_that_ran_out_before_the_death():
    lifts = survivor_lifts(spending=[1000.0] * 3, factor=0.0)
    helped = household_wedges(MONEY, [HIM, HER], lifts=lifts)
    states = household_states([HIM, HER])
    weights = first_death_weights([HIM, HER])
    # One path runs out in year 1. Widowed in year 0, the lift arrives in time and saves it.
    # Widowed in year 1 or 2, the money had already gone, so it stays gone.
    expected = (states[2]["both"] + weights[1][2] + weights[2][2]) * 0.25
    assert helped[2]["broke"] == pytest.approx(expected)


def test_survivor_lifts_accumulate_from_the_year_after_the_death():
    lifts = survivor_lifts(spending=[100.0, 100.0, 100.0], factor=0.7, growth=0.1)
    assert lifts[0][0] == 0.0
    assert lifts[0][1] == pytest.approx(30.0)
    assert lifts[0][2] == pytest.approx(30.0 * 1.1 + 30.0)
    assert lifts[1][2] == pytest.approx(30.0)
    assert lifts[2][1] == 0.0


def test_income_the_survivor_loses_offsets_the_spending_saved():
    lifts = survivor_lifts(spending=[100.0, 100.0], factor=0.7, income_lost=40.0)
    assert lifts[0][1] == pytest.approx(-10.0)


def test_broke_or_dead_is_one_minus_both_alive_with_money_left():
    wedges = household_wedges(MONEY, [HIM, HER], lifts=survivor_lifts([10.0] * 3, factor=0.5))
    states = household_states([HIM, HER])
    curve = broke_or_dead(wedges)
    for i in range(3):
        assert curve[i] == pytest.approx(1 - states[i]["both"] * (1 - broke_curve(MONEY)[i]))


def test_thresholds_report_the_first_year_the_curve_reaches_them():
    assert threshold_years([0.1, 0.3, 0.6, 0.8], [2030, 2031, 2032, 2033], (0.25, 0.5, 0.9)) == \
        {0.25: 2031, 0.5: 2032, 0.9: None}


def test_death_leads_broke_when_a_death_is_likelier_in_every_year():
    assert death_leads_broke(dead=[0.1, 0.3], broke=[0.0, 0.2], years=[2030, 2031]) == \
        {"broke_leads_in": [], "death_leads_from": 2030}
    assert death_leads_broke(dead=[0.0, 0.3], broke=[0.1, 0.2], years=[2030, 2031]) == \
        {"broke_leads_in": [2030], "death_leads_from": 2031}


def test_ever_broke_while_alive_counts_each_failure_once_while_someone_lives():
    someone = [1 - s["none"] for s in household_states([HIM, HER])]
    expected = 0.25 * someone[1]          # the one failure happens in year 1
    assert ever_broke_while_alive(MONEY, [HIM, HER]) == pytest.approx(expected)


def test_one_person_running_out_counts_only_if_alive_when_it_happens():
    money = PathsMoney([[1.0, -1.0, -1.0], [1.0, 1.0, -1.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]],
                       start=1.0)
    assert ever_broke_while_alive(money, [[0.9, 0.5, 0.2]]) == pytest.approx((0.5 + 0.2) / 4)


def test_a_plan_that_never_runs_out_is_never_broke_while_alive():
    assert ever_broke_while_alive(PathsMoney([[1.0, 2.0]], start=1.0), [[1.0, 1.0]]) == 0.0
