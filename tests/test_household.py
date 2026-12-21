"""Who is alive: both, one, or neither, and when the first death comes."""

import pytest

from rbd.household import first_death_weights, household_states


def test_one_person_is_alive_or_dead():
    states = household_states([[0.9, 0.5]])
    assert states == [{"alive": 0.9, "dead": pytest.approx(0.1)},
                      {"alive": 0.5, "dead": pytest.approx(0.5)}]


def test_a_couple_splits_into_four_states_that_add_to_one():
    a, b = [0.9, 0.6], [0.8, 0.5]
    year = household_states([a, b])[1]
    assert year["both"] == pytest.approx(0.6 * 0.5)
    assert year["only_0"] == pytest.approx(0.6 * 0.5)      # the first person alone
    assert year["only_1"] == pytest.approx(0.4 * 0.5)      # the second person alone
    assert year["none"] == pytest.approx(0.4 * 0.5)
    assert sum(year.values()) == pytest.approx(1.0)


def test_the_survivor_weights_add_up_to_the_widowed_share():
    a, b = [0.9, 0.7, 0.4], [0.95, 0.8, 0.6]
    weights = first_death_weights([a, b])
    states = household_states([a, b])
    for i in range(3):
        widowed = sum(weights[d][i] for d in range(i + 1))
        assert widowed == pytest.approx(states[i]["only_0"] + states[i]["only_1"])


def test_a_first_death_in_a_year_counts_only_from_that_year_on():
    weights = first_death_weights([[0.5, 0.5], [1.0, 1.0]])
    assert weights[1][0] == 0.0          # nobody can be widowed by a death that has not happened
    assert weights[0][0] == pytest.approx(0.5)
    assert weights[1][1] == 0.0          # the first person had no further chance of dying in year 1


def test_a_single_person_has_no_survivor():
    assert first_death_weights([[0.9, 0.8]]) == [[0.0, 0.0], [0.0, 0.0]]
