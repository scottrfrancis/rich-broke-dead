"""Mortality: who is still alive in each year of the plan.

The published SSA life expectancies are the ground truth here. If the table is
read with the wrong column, the wrong sex or an off-by-one age, the computed
life expectancy drifts from the published one and these tests fail.
"""

import csv

import pytest

from rbd.mortality import LifeTable, all_dead_by_year
from rbd.sources import SSA_PERIOD_CSV


def flat_table(q, top_age=119):
    """A synthetic table with the same death rate at every age."""
    rates = [q] * (top_age + 1)
    return LifeTable({"male": rates, "female": rates})


# --- reading the SSA table ---------------------------------------------

@pytest.mark.parametrize("sex, age", [("male", 60), ("female", 60), ("male", 40), ("female", 85)])
def test_life_expectancy_matches_the_published_ssa_figure(real_data, sex, age):
    with open(real_data / SSA_PERIOD_CSV, newline="") as f:
        published = {int(r["age"]): float(r[f"{sex}_ex"]) for r in csv.DictReader(f)}
    table = LifeTable.ssa_period()
    assert table.life_expectancy(sex, age) == pytest.approx(published[age], abs=0.05)


def test_women_outlive_men_at_every_horizon():
    table = LifeTable.ssa_period()
    men = table.survival("male", start_age=60, years=40)
    women = table.survival("female", start_age=60, years=40)
    assert all(w > m for w, m in zip(women, men))


# --- the survival curve ------------------------------------------------

def test_survival_compounds_the_yearly_death_rate():
    curve = flat_table(0.1).survival("male", start_age=60, years=3)
    assert curve == pytest.approx([0.9, 0.81, 0.729])


def test_nobody_survives_past_the_end_of_the_table():
    curve = flat_table(0.01, top_age=100).survival("female", start_age=95, years=10)
    assert curve[-1] == 0.0


def test_unknown_sex_is_refused():
    with pytest.raises(ValueError):
        LifeTable.ssa_period().survival("other", start_age=60, years=5)


# --- a couple ----------------------------------------------------------

def test_a_couple_is_all_dead_only_when_both_are():
    one = [0.9, 0.8]   # chance this person is alive at the end of each year
    two = [0.5, 0.4]
    assert all_dead_by_year([one, two]) == pytest.approx([0.1 * 0.5, 0.2 * 0.6])


def test_a_couple_outlasts_either_partner_alone():
    table = LifeTable.ssa_period()
    him = table.survival("male", start_age=65, years=40)
    her = table.survival("female", start_age=62, years=40)
    both_gone = all_dead_by_year([him, her])
    assert all(b <= min(1 - h, 1 - s) for b, h, s in zip(both_gone, him, her))


# --- a table that starts part way through life ---------------------------

def write_table(tmp_path, first_age, rates):
    path = tmp_path / "cohort.csv"
    rows = ["age,male_qx,female_qx"] + [f"{first_age + i},{q},{q}" for i, q in enumerate(rates)]
    path.write_text("\n".join(rows) + "\n")
    return path


def test_a_table_can_start_at_the_age_the_plan_starts(tmp_path):
    table = LifeTable.from_csv(write_table(tmp_path, 70, [0.1, 0.2, 0.5]))
    assert table.survival("male", start_age=71, years=2) == pytest.approx([0.8, 0.4])


def test_asking_for_an_age_before_the_table_starts_is_refused(tmp_path):
    table = LifeTable.from_csv(write_table(tmp_path, 70, [0.1, 0.2]))
    with pytest.raises(ValueError):
        table.survival("female", start_age=65, years=3)


def test_ages_with_a_gap_are_refused(tmp_path):
    path = tmp_path / "gap.csv"
    path.write_text("age,male_qx,female_qx\n70,0.1,0.1\n72,0.2,0.2\n")
    with pytest.raises(ValueError):
        LifeTable.from_csv(path)
