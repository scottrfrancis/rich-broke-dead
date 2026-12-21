# Changelog

## 0.2.0 (2026-12-21)

- Money from a planner's Monte Carlo: a CSV of percentile balances by year (`"money": {"table": ...}`).
- A couple's chart separates both dead from widowed, and the top of the red is "broke, or either
  partner dead".
- Threshold marks and summary fields: the ages at which "broke or dead" passes 25%, 50% and 75%
  (`--thresholds`), and whether running out is ever likelier than a death.
- A survivor setting: after a first death, spending falls to a share of the couple's, less any
  income lost (`--survivor-spending`).
- Gridlines at each quarter; dead is dark grey.
- `<name>-bands.csv`: the percentile at each balance band's edge, year by year, for the money alone.

## 0.1.0 (2026-12-21)

- The rich/broke/dead chart for one person or a couple, as a standalone SVG, with the table
  behind it and a summary.
- Return models: historical cycles from Shiller's data since 1871, and a seeded lognormal
  Monte Carlo.
- Cash flows from a fixed spend, a list of yearly flows, or another planner's savings path.
- Volatility calibration to a target success rate, and the tenth-percentile crossing year.
- The chance of running out while someone is alive.
- Converters for Shiller's spreadsheet and SSA's period life table page, and
  `scripts/fetch-data.sh`. No data ships with the project.
