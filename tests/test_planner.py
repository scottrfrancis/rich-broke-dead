"""Taking a plan from another planner, and fitting our model to its answer."""

import pytest

from rbd.planner import calibrate_stdev, implied_draws, percentile_crossing
from rbd.scenario import run_scenario
from rbd.simulate import balance_path


# --- a planner's balance path ---------------------------------------------

def test_implied_draws_replay_the_planners_balances_exactly():
    balances = [1_000_000, 1_040_000, 950_000, 990_000, 400_000]
    r = 0.04
    draws = implied_draws(balances, real_return=r)
    replay = balance_path(balances[0], draws, [r] * len(draws))
    assert replay == pytest.approx(balances[1:])


def test_a_balance_that_grows_faster_than_the_return_implies_money_coming_in():
    draws = implied_draws([100.0, 120.0], real_return=0.05)
    assert draws[0] < 0


def test_a_scenario_can_start_from_a_savings_path():
    scenario = {
        "title": "From a planner", "start_year": 2030,
        "people": [{"label": "A", "sex": "female", "age": 64}],
        "savings_path": {"balances": [1_000_000, 1_000_000, 1_000_000], "real_return": 0.03},
        "returns": {"model": "lognormal", "mean": 0.03, "stdev": 0.0001, "paths": 50, "seed": 1},
    }
    result = run_scenario(scenario)
    assert result.years == [2030, 2031]
    assert result.success_rate == 1.0


# --- the tenth percentile ------------------------------------------------

def test_the_crossing_is_where_the_percentile_path_goes_under_and_stays():
    paths = [[5.0, 3.0, -1.0, -2.0]] * 2 + [[9.0, 8.0, 7.0, 6.0]] * 8
    assert percentile_crossing(paths, years=[2050, 2051, 2052, 2053], pct=0.10) == 2052


def test_no_crossing_when_the_percentile_path_stays_positive():
    paths = [[5.0, 3.0, 1.0]] * 10
    assert percentile_crossing(paths, years=[1, 2, 3], pct=0.10) is None


# --- fitting the volatility ----------------------------------------------

def one_person_spending(spending):
    return {
        "title": "calibration", "start_year": 2030, "years": 35,
        "people": [{"label": "A", "sex": "male", "age": 66}],
        "start_balance": 1_000_000, "spending": spending,
        "returns": {"model": "lognormal", "mean": 0.03, "stdev": 0.15, "paths": 2000, "seed": 5},
    }


def test_calibration_recovers_the_volatility_that_produced_a_success_rate():
    scenario = one_person_spending(40_000)
    target = run_scenario(scenario).success_rate
    assert 0.3 < target < 0.95, "the test needs a plan that can fail"
    fitted = calibrate_stdev(scenario, target)
    assert fitted == pytest.approx(0.15, abs=0.006)


def test_calibration_refuses_a_target_it_cannot_reach():
    with pytest.raises(ValueError):
        calibrate_stdev(one_person_spending(0), 0.5)
