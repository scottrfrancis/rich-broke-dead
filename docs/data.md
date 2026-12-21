# Data

rich-broke-dead ships no data. It reads two CSV files from a data folder, which is `$RBD_DATA`
if set and `data/` under the current directory otherwise. You build both from the publishers'
own files:

| File | Built from | How |
|---|---|---|
| `shiller-annual-real-returns.csv` | Robert Shiller's `ie_data.xls` | `scripts/fetch-data.sh`, or `rbd data shiller ie_data.xls` |
| `ssa-period-life-table.csv` | SSA's period life table page | save the page from a browser, then `rbd data ssa table4c6.html` |

```bash
pip install -e ".[data]"      # xlrd, to read Shiller's .xls
scripts/fetch-data.sh         # downloads and converts Shiller's data, then explains the SSA step
```

`scripts/fetch-data.sh --dry-run` prints the address it would download from and where the files
would go, without fetching anything.

## Robert Shiller's stock market data

Shiller maintains *U.S. Stock Markets 1871–Present and CAPE Ratio* at https://shillerdata.com/.
An older copy stays at http://www.econ.yale.edu/~shiller/data/ie_data.xls. That copy was last
saved in September 2023, so its last full January-to-January year is 2022. The fetch script
follows the `ie_data.xls` link on shillerdata.com and falls back to the Yale copy.

`rbd data shiller` reads the `Data` sheet, finds its columns by their headings, and writes one row
per year Y from the January rows:

- `real_stock_return` = Real Total Return Price, January Y+1 / January Y − 1 (dividends
  reinvested);
- `real_bond_return` = Real Total Bond Returns, January Y+1 / January Y − 1;
- `inflation` = Consumer Price Index, January Y+1 / January Y − 1.

Shiller offers the data as a free download and states no licence. His site carries a disclaimer
that the user takes the whole risk of any use and that no warranty is given (checked
2026-12-21). Credit for the series goes to Robert J. Shiller. He draws on Standard & Poor's, on
Cowles and associates (*Common Stock Indexes*, 1939) for dividends and earnings before 1926, and
on Warren and Pearson (*Gold and Prices*, 1935) for prices before the CPI-U begins in 1913.

The regression figure in `docs/validation.md` was measured on the Yale copy. Its test cuts a newer
copy back to 1871–2022, so extra years leave it unchanged. Shiller sometimes revises recent figures,
and a revision could still move it.

## SSA's period life table

The Social Security Administration publishes the period life table used in its latest Trustees
Report at https://www.ssa.gov/oact/STATS/table4c6.html. In the 2026 report that is the table for
2023. It is a US government work in the public domain.

ssa.gov answers scripted requests with 403 Forbidden, so open the page in a browser, save it (HTML
only) and convert the saved file. `rbd data ssa` keeps the rows that hold seven numbers: an age,
then the death probability, survivors out of 100,000 and life expectancy, first for men and then
for women. It checks that the ages run without a gap and prints the year the page names.

A period table applies one year's death rates to a whole lifetime. For people alive today it
understates how long they will live, because death rates keep falling.

## SSA's projected death probabilities (optional)

SSA also publishes death probabilities projected by calendar year and age, at
https://www.ssa.gov/OACT/Downloadables/CY/index.html (files named
`DeathProbsE_M_Alt2_TR2026` and similar). They come under intermediate (Alternative II),
shorter-lived (I) and longer-lived (III) assumptions. Reading along one birth year, age *a* in
year *birth + a*, gives a cohort table. For people alive today a cohort table runs longer than
the period table.

rich-broke-dead has no converter for these files yet. Build a CSV with the columns
`age,male_qx,female_qx`, starting at any age, and name it in the scenario:
`"mortality": {"csv": "my-cohort-table.csv"}`. A relative path is read from the scenario file's
folder.

## Engaging Data's series (validation only)

`docs/validation.md` compares this engine with engaging-data.com's calculator. That comparison
uses the annual series built into the calculator's page script: the stock price change plus the
January dividend yield, the January ten-year Treasury yield, and CPI, 1871 to 2023. They were read
in a browser for the comparison and are not stored here.
