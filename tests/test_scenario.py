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
    assert couple.wedges[-1]["both_dead"] < alone.wedges[-1]["dead"]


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
    assert float(rows[0]["both_dead"]) == pytest.approx(0.25, abs=1e-4)


def test_a_plan_that_never_runs_out_says_so_in_the_chart(tmp_path):
    path = tmp_path / "safe.json"
    path.write_text(json.dumps(base(years=5, spending=0)))
    main(["run", str(path), "--out-dir", str(tmp_path)])
    svg = (tmp_path / "safe.svg").read_text()
    assert "no path runs out" in svg
    assert "peaks at" not in svg


# --- a planner's percentile table ---------------------------------------------

def write_table(tmp_path, rows):
    path = tmp_path / "table.csv"
    lines = ["year,p10,p25,p50,p75,p90"] + [",".join(str(v) for v in r) for r in rows]
    path.write_text("\n".join(lines) + "\n")
    return path


TABLE_ROWS = [(2030, 800, 900, 1000, 1100, 1200), (2031, 300, 700, 1000, 1300, 1600),
              (2032, -200, 400, 1000, 1500, 2000)]


def table_scenario(path, **overrides):
    scenario = {"title": "From a planner", "people": base()["people"],
                "money": {"table": str(path), "success_rate": 0.83, "paths": 1000}}
    scenario.update(overrides)
    return scenario


def test_a_table_scenario_takes_its_years_and_money_from_the_table(tmp_path):
    result = run_scenario(table_scenario(write_table(tmp_path, TABLE_ROWS)))
    assert result.years == [2030, 2031, 2032]
    assert result.success_rate == 0.83
    assert result.n_paths == 1000
    assert result.wedges[2]["broke"] > 0
    assert list(result.wedges[0])[:3] == ["both_dead", "widowed", "broke"]


def test_a_table_and_a_start_year_must_agree(tmp_path):
    with pytest.raises(ValueError, match="start_year"):
        run_scenario(table_scenario(write_table(tmp_path, TABLE_ROWS), start_year=2031))


def test_a_lower_survivor_spend_moves_widowed_households_out_of_broke():
    plain = run_scenario(base(spending=70_000))
    helped = run_scenario(base(spending=70_000, survivor={"spending_factor": 0.5}))
    assert helped.wedges[-1]["broke"] < plain.wedges[-1]["broke"]
    assert helped.wedges[-1]["both_dead"] == plain.wedges[-1]["both_dead"]


def test_a_survivor_setting_without_any_spending_to_cut_is_refused(tmp_path):
    with pytest.raises(ValueError, match="spending"):
        run_scenario(table_scenario(write_table(tmp_path, TABLE_ROWS),
                                    survivor={"spending_factor": 0.7}))


def test_the_summary_gives_the_years_and_ages_broke_or_a_death_passes_each_threshold():
    result = run_scenario(base(spending=70_000))
    summary = result.summary()
    passes = summary["broke_or_dead_thresholds"]
    assert list(passes) == ["25%", "50%", "75%"]
    for label, hit in passes.items():
        if hit is None:
            continue
        i = result.years.index(hit["year"])
        assert result.broke_or_dead[i] >= int(label[:-1]) / 100
        assert hit["ages"] == result.age_labels[i]
        if i:
            assert result.broke_or_dead[i - 1] < int(label[:-1]) / 100


def test_the_summary_says_whether_running_out_ever_outpaces_a_death():
    summary = run_scenario(base(spending=70_000)).summary()
    assert set(summary["death_vs_broke"]) == {"broke_leads_in", "death_leads_from"}


def test_the_command_line_can_override_the_survivor_spend(tmp_path):
    path = tmp_path / "couple.json"
    path.write_text(json.dumps(base(years=5, spending=70_000,
                                    survivor={"spending_factor": 0.9})))
    assert main(["run", str(path), "--out-dir", str(tmp_path), "--survivor-spending", "0.6"]) == 0
    summary = json.loads((tmp_path / "couple-summary.json").read_text())
    assert summary["survivor"]["spending_factor"] == 0.6


def test_the_command_line_takes_its_own_thresholds(tmp_path):
    path = tmp_path / "couple.json"
    path.write_text(json.dumps(base(years=5)))
    assert main(["run", str(path), "--out-dir", str(tmp_path), "--thresholds", "0.1,0.9"]) == 0
    summary = json.loads((tmp_path / "couple-summary.json").read_text())
    assert list(summary["broke_or_dead_thresholds"]) == ["10%", "90%"]


def test_the_wedge_table_carries_broke_or_dead_for_each_year(tmp_path):
    path = tmp_path / "couple.json"
    path.write_text(json.dumps(base(years=5)))
    main(["run", str(path), "--out-dir", str(tmp_path)])
    rows = list(csv.DictReader(open(tmp_path / "couple-wedges.csv")))
    assert {"both_dead", "widowed", "broke", "broke_or_dead", "money_run_out",
            "anyone_dead"} <= set(rows[0])


def test_the_command_line_writes_the_percentile_at_each_band_edge(tmp_path):
    path = tmp_path / "couple.json"
    path.write_text(json.dumps(base(years=5, spending=70_000)))
    main(["run", str(path), "--out-dir", str(tmp_path)])
    rows = list(csv.DictReader(open(tmp_path / "couple-bands.csv")))
    assert list(rows[0]) == ["year", "p_at_zero", "p_at_start", "p_at_2x", "p_at_5x"]
    for row in rows:
        edges = [float(row[k]) for k in ("p_at_zero", "p_at_start", "p_at_2x", "p_at_5x")]
        assert edges == sorted(edges) and 0 <= edges[0] and edges[-1] <= 100


def test_band_edges_from_a_table_fall_where_its_cuts_say(tmp_path):
    folder = tmp_path / "run"
    folder.mkdir()
    table = write_table(folder, TABLE_ROWS)
    path = folder / "planner.json"
    path.write_text(json.dumps(table_scenario(table.name)))
    main(["run", str(path), "--out-dir", str(folder)])
    rows = {r["year"]: r for r in csv.DictReader(open(folder / "planner-bands.csv"))}
    assert float(rows["2032"]["p_at_zero"]) == pytest.approx(15.0)    # -200 at p10, 400 at p25
    assert float(rows["2032"]["p_at_start"]) == pytest.approx(50.0)   # the start is 1000, the p50
