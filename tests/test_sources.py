"""Turning the publishers' files into the CSVs the simulator reads.

The fixtures copy the layout of the real files with invented numbers, so no
published data lives in this repository.
"""

import csv

import pytest

from rbd.cli import main
from rbd.sources import (
    SHILLER_CSV, SSA_PERIOD_CSV, MissingData, require, shiller_annual, ssa_period_rows,
    ssa_period_year,
)


# --- Shiller's spreadsheet -------------------------------------------------

HEADER = [
    ["Stock Market Data", "", "", ""],
    ["", "Consumer", "Real", "Real"],
    ["", "Price Index", "Total", "Total Bond"],
    ["Date", "CPI", "Return Price", "Returns"],
]
MONTHS = [
    [2000.01, 100.0, 1000.0, 50.0],
    [2000.02, 101.0, 990.0, 50.5],
    [2000.1, 102.0, 1500.0, 70.0],  # October, which the sheet writes as .1
    [2001.01, 103.0, 1100.0, 52.0],
    [2002.01, 106.09, 1045.0, 54.6],
    ["", "Sept price", "", ""],
]


def shiller_sheet(order=(0, 1, 2, 3)):
    return [[row[i] for i in order] for row in HEADER + MONTHS]


def test_shiller_returns_run_january_to_january():
    years = shiller_annual(shiller_sheet())
    assert [y["year"] for y in years] == [2000, 2001]
    assert years[0]["real_stock_return"] == pytest.approx(0.10)
    assert years[0]["real_bond_return"] == pytest.approx(0.04)
    assert years[0]["inflation"] == pytest.approx(0.03)
    assert years[1]["real_stock_return"] == pytest.approx(-0.05)


def test_shiller_columns_are_found_by_their_headings():
    assert shiller_annual(shiller_sheet(order=(0, 3, 1, 2))) == shiller_annual(shiller_sheet())


def test_a_missing_shiller_column_is_named():
    sheet = [row[:3] for row in shiller_sheet()]
    with pytest.raises(ValueError, match="Real Total Bond Returns"):
        shiller_annual(sheet)


# --- SSA's life table page ---------------------------------------------------

def ssa_page(ages=(0, 1, 2), year=2031):
    rows = "".join(
        f'<tr><td align="center"> {age}</td><td> 0.00{age + 1}000</td><td> 99,{900 - age}</td>'
        f"<td> {70 - age}.50</td><td> 0.00{age + 1}500</td><td> 100,000</td><td> {75 - age}.25</td></tr>"
        for age in ages)
    return (
        '<html><body><table class="t">'
        '<tr class="bg-black-10"><th rowspan="2">Exact<br> age</th><th colspan="3">Male</th>'
        '<th colspan="3">Female</th></tr>'
        '<tr class="bg-black-10"><th>Death <br>probability <a href="#fn1"><sup>a</sup></a></th>'
        "<th>Number of<br> lives</th><th>Life<br> expectancy</th><th>Death<br> probability</th>"
        "<th>Number of<br> lives</th><th>Life<br> expectancy</th></tr>"
        f"{rows}"
        '<tr><td class="ta-l" colspan="7">&nbsp;<small>Probability of dying within one year.'
        f"</small><p><small>&nbsp;Note: The period life expectancy at a given age for {year} is "
        "the average remaining number of years.</small></p></td></tr>"
        "</table></body></html>")


def test_ssa_rows_come_from_the_seven_column_rows():
    rows = ssa_period_rows(ssa_page())
    assert [r["age"] for r in rows] == ["0", "1", "2"]
    assert rows[1] == {"age": "1", "male_qx": "0.002000", "male_lx": "99899", "male_ex": "69.50",
                       "female_qx": "0.002500", "female_lx": "100000", "female_ex": "74.25"}


def test_the_ssa_page_names_its_year():
    assert ssa_period_year(ssa_page(year=2031)) == 2031


def test_a_page_with_no_table_is_refused():
    denied = "<html><body><h1>Access Denied</h1></body></html>"
    with pytest.raises(ValueError, match="no life table rows"):
        ssa_period_rows(denied)


def test_a_gap_in_the_ages_is_refused():
    with pytest.raises(ValueError, match="age"):
        ssa_period_rows(ssa_page(ages=(0, 2)))


# --- where the data lives ----------------------------------------------------

def test_missing_data_says_how_to_fetch_it(monkeypatch, tmp_path):
    monkeypatch.setenv("RBD_DATA", str(tmp_path))
    with pytest.raises(MissingData, match="docs/data.md"):
        require(SHILLER_CSV)


def test_the_command_line_converts_a_saved_ssa_page(tmp_path):
    page = tmp_path / "table4c6.html"
    page.write_text(ssa_page())
    assert main(["data", "ssa", str(page), "--out-dir", str(tmp_path)]) == 0
    rows = list(csv.DictReader(open(tmp_path / SSA_PERIOD_CSV)))
    assert [r["age"] for r in rows] == ["0", "1", "2"]
    assert rows[0]["male_lx"] == "99900"


def test_the_command_line_converts_shillers_sheet(tmp_path, monkeypatch):
    monkeypatch.setattr("rbd.sources.read_xls_rows", lambda path: shiller_sheet())
    assert main(["data", "shiller", "ie_data.xls", "--out-dir", str(tmp_path)]) == 0
    rows = list(csv.DictReader(open(tmp_path / SHILLER_CSV)))
    assert rows[0] == {"year": "2000", "real_stock_return": "0.100000",
                       "real_bond_return": "0.040000", "inflation": "0.030000"}


def test_running_without_data_explains_instead_of_crashing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RBD_DATA", str(tmp_path / "empty"))
    scenario = tmp_path / "s.json"
    scenario.write_text('{"title": "t", "start_year": 2030, "years": 3, '
                        '"people": [{"label": "A", "sex": "male", "age": 66}], '
                        '"start_balance": 1000, "spending": 10, '
                        '"allocation": {"stocks": 1, "bonds": 0, "cash": 0}}')
    assert main(["run", str(scenario), "--out-dir", str(tmp_path / "out")]) == 2
    assert "docs/data.md" in capsys.readouterr().err
