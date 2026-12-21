"""A scenario file in, the stacked odds and a summary out."""

import csv
import json

import pytest

from rbd.cli import main
from rbd.scenario import run_scenario


def base(**overrides):
    scenario = {
        "title": "Test couple",
        "start_year": 2030,
        "years": 30,
        "people": [{"label": "A", "sex": "male", "age": 66},
                   {"label": "B", "sex": "female", "age": 64}],
        "start_balance": 1_000_000,
        "spending": 40_000,
        "allocation": {"stocks": 0.8, "bonds": 0.2, "cash": 0.0},
        "returns": {"model": "historical"},
    }
    scenario.update(overrides)
    return scenario


def test_with_nothing_spent_nobody_goes_broke():
    result = run_scenario(base(spending=0))
    assert result.success_rate == 1.0
    assert all(year["broke"] == 0 for year in result.wedges)


def test_a_couple_is_dead_only_when_both_are():
    couple = run_scenario(base())
    alone = run_scenario(base(people=[{"label": "A", "sex": "male", "age": 66}]))
    assert couple.wedges[-1]["dead"] < alone.wedges[-1]["dead"]


def test_more_spending_means_more_broke():
    lean = run_scenario(base(spending=30_000))
    fat = run_scenario(base(spending=70_000))
    assert fat.wedges[-1]["broke"] > lean.wedges[-1]["broke"]


def test_the_worst_year_for_being_alive_and_broke_is_reported():
    result = run_scenario(base(spending=70_000))
    worst = max(result.wedges, key=lambda w: w["broke"])
    assert result.peak_broke == pytest.approx(worst["broke"])
    assert result.peak_broke_year == result.years[result.wedges.index(worst)]


def test_lognormal_returns_are_repeatable_from_the_seed():
    lognormal = {"model": "lognormal", "mean": 0.03, "stdev": 0.12, "paths": 500, "seed": 11}
    a = run_scenario(base(returns=lognormal))
    b = run_scenario(base(returns=lognormal))
    assert a.success_rate == b.success_rate


def test_ages_label_each_year_for_each_person():
    result = run_scenario(base(years=3))
    assert result.age_labels == ["66/64", "67/65", "68/66"]


def test_an_unknown_return_model_is_refused():
    with pytest.raises(ValueError):
        run_scenario(base(returns={"model": "crystal ball"}))


def test_the_command_line_writes_the_chart_the_table_and_the_summary(tmp_path):
    path = tmp_path / "couple.json"
    path.write_text(json.dumps(base(years=5)))
    assert main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "couple.svg").read_text().startswith("<svg")
    rows = list(csv.DictReader(open(tmp_path / "out" / "couple-wedges.csv")))
    assert [int(r["year"]) for r in rows] == [2030, 2031, 2032, 2033, 2034]
    summary = json.loads((tmp_path / "out" / "couple-summary.json").read_text())
    assert summary["success_rate"] == pytest.approx(run_scenario(base(years=5)).success_rate)


def test_a_life_table_path_is_read_relative_to_the_scenario_file(tmp_path):
    rows = ["age,male_qx,female_qx"] + [f"{a},0.5,0.5" for a in range(55, 120)]
    (tmp_path / "table.csv").write_text("\n".join(rows) + "\n")
    path = tmp_path / "relative.json"
    path.write_text(json.dumps(base(years=3, mortality={"csv": "table.csv"})))
    assert main(["run", str(path), "--out-dir", str(tmp_path / "out")]) == 0
    rows = list(csv.DictReader(open(tmp_path / "out" / "relative-wedges.csv")))
    assert float(rows[0]["dead"]) == pytest.approx(0.25, abs=1e-4)


def test_a_plan_that_never_runs_out_says_so_in_the_chart(tmp_path):
    path = tmp_path / "safe.json"
    path.write_text(json.dumps(base(years=5, spending=0)))
    main(["run", str(path), "--out-dir", str(tmp_path)])
    svg = (tmp_path / "safe.svg").read_text()
    assert "no path runs out" in svg
    assert "peaks at" not in svg
