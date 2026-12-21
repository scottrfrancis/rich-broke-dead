"""The public data the simulator reads, and the converters that prepare it.

The repository ships no data. Fetch the files from their publishers (docs/data.md,
scripts/fetch-data.sh), then convert them with `rbd data shiller` and
`rbd data ssa` into CSVs in the data folder: `$RBD_DATA`, or `data/` under the
current directory.

Each converter is split in two: a pure function from rows or page text to
records, and a thin reader for the file format. The pure halves are what the
tests exercise.
"""

from __future__ import annotations

import csv
import os
import re
from html.parser import HTMLParser
from pathlib import Path

SHILLER_CSV = "shiller-annual-real-returns.csv"
SSA_PERIOD_CSV = "ssa-period-life-table.csv"

SHILLER_FIELDS = ("year", "real_stock_return", "real_bond_return", "inflation")
SSA_FIELDS = ("age", "male_qx", "male_lx", "male_ex", "female_qx", "female_lx", "female_ex")

# Shiller's headings are split over several rows; these are the joined forms.
_SHILLER_HEADINGS = {
    "cpi": "Consumer Price Index CPI",
    "stock": "Real Total Return Price",
    "bond": "Real Total Bond Returns",
}


class MissingData(FileNotFoundError):
    """A data file the simulator needs has not been fetched yet."""


def data_dir() -> Path:
    return Path(os.environ.get("RBD_DATA", "data"))


def require(name: str) -> Path:
    path = data_dir() / name
    if not path.exists():
        raise MissingData(
            f"{path} not found. The public data is not shipped with rich-broke-dead: fetch and "
            "convert it as docs/data.md describes (scripts/fetch-data.sh does most of it), or set "
            "RBD_DATA to the folder that holds it.")
    return path


def write_csv(path: Path, fields, records) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fields), lineterminator="\n")
        w.writeheader()
        w.writerows(records)


# --- Shiller --------------------------------------------------------------------

def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def shiller_annual(rows: list[list]) -> list[dict]:
    """Annual real returns from the rows of Shiller's monthly sheet.

    For each year Y with a January row in Y and Y+1: the real total return on
    stocks and on bonds, and CPI inflation, January to January. Columns are found
    by their headings, so a reordered or widened sheet still reads correctly.
    """
    first = next((i for i, row in enumerate(rows) if row and (_number(row[0]) or 0) >= 1800), None)
    if first is None:
        raise ValueError("no monthly rows found: is this the Data sheet of Shiller's ie_data.xls?")
    width = max(len(row) for row in rows[:first])
    headings = [" ".join(" ".join(str(row[c]).split()) for row in rows[:first]
                         if c < len(row) and str(row[c]).strip())
                for c in range(width)]
    columns = {}
    for key, heading in _SHILLER_HEADINGS.items():
        found = [c for c, text in enumerate(headings) if heading in text]
        if len(found) != 1:
            raise ValueError(f"expected one column headed {heading!r} in Shiller's sheet, "
                             f"found {len(found)}")
        columns[key] = found[0]

    january = {}
    for row in rows[first:]:
        date = _number(row[0])
        if date is None:
            continue
        year = int(date)
        if round((date - year) * 100) != 1:
            continue
        values = {key: _number(row[c]) if c < len(row) else None for key, c in columns.items()}
        if None not in values.values():
            january[year] = values

    return [
        {"year": year,
         "real_stock_return": january[year + 1]["stock"] / january[year]["stock"] - 1,
         "real_bond_return": january[year + 1]["bond"] / january[year]["bond"] - 1,
         "inflation": january[year + 1]["cpi"] / january[year]["cpi"] - 1}
        for year in sorted(january) if year + 1 in january
    ]


def read_xls_rows(path) -> list[list]:
    """The rows of the Data sheet of Shiller's ie_data.xls. Needs xlrd."""
    try:
        import xlrd
    except ImportError as e:
        raise ImportError("reading Shiller's .xls needs xlrd: pip install "
                          "'rich-broke-dead[data]'") from e
    sheet = xlrd.open_workbook(str(path)).sheet_by_name("Data")
    return [sheet.row_values(r) for r in range(sheet.nrows)]


# --- SSA ------------------------------------------------------------------------

class _TableCells(HTMLParser):
    """Collects the text of every <td> cell, row by row."""

    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag == "td" and self.rows:
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "td" and self._cell is not None:
            self.rows[-1].append("".join(self._cell).strip())
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def ssa_period_rows(page: str) -> list[dict]:
    """The rows of SSA's period life table page (table4c6.html), commas removed."""
    parser = _TableCells()
    parser.feed(page)
    records = []
    for cells in parser.rows:
        values = [c.replace(",", "").replace("\xa0", "").strip() for c in cells]
        if len(values) == len(SSA_FIELDS) and all(_number(v) is not None for v in values):
            records.append(dict(zip(SSA_FIELDS, values)))
    if not records:
        raise ValueError("no life table rows found: is this the saved page of "
                         "https://www.ssa.gov/oact/STATS/table4c6.html, or an error page?")
    ages = [int(r["age"]) for r in records]
    if ages != list(range(ages[0], ages[0] + len(ages))):
        raise ValueError("the table's ages are not consecutive")
    return records


def ssa_period_year(page: str) -> int | None:
    match = re.search(r"period life expectancy at a given age for (\d{4})", page)
    return int(match.group(1)) if match else None
