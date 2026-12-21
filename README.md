# rich-broke-dead

[![tests](https://github.com/scottrfrancis/rich-broke-dead/actions/workflows/tests.yml/badge.svg)](https://github.com/scottrfrancis/rich-broke-dead/actions/workflows/tests.yml)

Year by year through retirement, the chance that you are dead, alive with your money gone, or
alive with money left, sorted into four balance bands. It works for one person or a couple, and
it can take its cash flows from another planner.

![Example: a 40-year-old man with $1M spending $40k a year](docs/img/example.svg)

The idea and the chart come from two earlier tools. Engaging Data's
[Rich, Broke or Dead?](https://engaging-data.com/will-money-last-retire-early/) calculator draws
this chart for one person spending a fixed amount. maizeman's
[dead_broke](https://github.com/maizeman/dead_broke) graphs came first. This project adds:

- **A couple.** "Dead" means both are dead, read from each person's own table.
- **Any cash flows.** It can take a fixed spend, a list of yearly flows, or a planner's savings
  path. That path carries Social Security, taxes, one-off costs and anything else the planner
  models.
- **Two return models.**
  - Historical cycles replay every run of years since 1871.
  - A lognormal Monte Carlo can be fitted to another planner's chance of success.
- **One more measure.** The chance of running out while someone is still alive, in place of
  the bare success rate.

It is a model for exploring odds, not financial advice.

## Install

Python 3.11 or later. The simulator uses only the standard library. The `data` extra adds
`xlrd`, which reads Shiller's spreadsheet.

```bash
git clone https://github.com/scottrfrancis/rich-broke-dead.git
cd rich-broke-dead
pip install -e ".[data]"
```

With conda: `conda env create -f environment.yml && conda activate rich-broke-dead`.

## Get the data

The repository holds no data. Fetch it from the publishers:

```bash
scripts/fetch-data.sh
```

The script downloads and converts Robert Shiller's market history. SSA's site refuses scripted
downloads, so it tells you which page to save from your browser; run it again once the page is
saved. [docs/data.md](docs/data.md) covers each source, what is derived from it and its terms.

A scenario reads only what it uses. A lognormal scenario with its own life table needs nothing
fetched.

## Run

```bash
rbd run examples/engaging-data-default.json --out-dir out
rbd run examples/couple-monte-carlo.json --out-dir out
```

Each run writes three files next to each other: `<name>.svg` (the chart), `<name>-wedges.csv`
(every wedge for every year, the table behind the chart) and `<name>-summary.json`.

![Example: an invented couple drawing on a Monte Carlo](docs/img/couple.svg)

## The scenario file

| Key | Meaning |
|---|---|
| `title`, `note`, `subtitle` | Text on the chart. The subtitle defaults to the headline figures |
| `start_year` | First plan year |
| `people` | One or two of `{"label", "sex": "male"/"female", "age"}`, age in the first plan year |
| `start_balance`, `years` | The portfolio at the start, and the plan length |
| `spending`, `tax_rate` | A fixed real spend, grossed up by an average tax rate |
| `cash_flows` | Optional extra amount per year: positive is spent, negative is income |
| `savings_path` | In place of the three above: `{"balances": [...], "real_return": r}`, a planner's end-of-year balances at its average return. The first is the starting balance |
| `allocation`, `fees` | `{"stocks", "bonds", "cash"}` weights adding to 1, rebalanced yearly; fees as a fraction |
| `returns` | `{"model": "historical"}` for Shiller's history, optionally with `"csv"` naming a file of the same form, or `{"model": "lognormal", "mean", "stdev", "paths", "seed"}`. Real returns |
| `mortality` | `{"table": "ssa-period"}` for SSA's period table, or `{"csv": "path"}` with columns `age,male_qx,female_qx` starting at any age |

All money is in real terms, today's dollars. A relative `csv` path is read from the scenario
file's folder.

## How it works

Each market path is run with the year's withdrawal taken first and the rest grown at that
year's real return. A path that goes below zero stays broke. For each year the paths are sorted
into five bands: broke, below the starting balance, above it, above twice it and above five
times it. The chance that everyone has died comes from the life tables, with lifetimes treated as
independent, and the living share the rest of the chart in the same proportions as the paths.

The summary reports:

- the success rate;
- the year the tenth-percentile path goes under and stays there;
- the year with the largest alive-and-broke wedge;
- the chance of running out while someone is alive. For each path, the year it first goes broke
  is weighted by the chance that anyone is alive then.

`rbd.planner.calibrate_stdev` finds the lognormal volatility that reproduces a target success
rate, so the Monte Carlo can stand in for a planner whose own simulation is hidden.

## Limits

- Cash flows are fixed per year. Taxes and spending that would change on a bad path are not
  modelled, and neither is the spending change at a first death.
- Lifetimes are independent. The widowhood effect is not modelled, and neither is health.
- Historical cycles overlap, so neighbouring cycles share most of their years.
- Cash is taken to hold its real value.

## Documentation

- [Data](docs/data.md): where the data comes from, how to fetch and convert it, and its terms.
- [Validation](docs/validation.md): the engine against engaging-data's calculator and SSA's
  published life expectancies.
- [Contributing](CONTRIBUTING.md): setup, tests and the rules for changes.
- [Changelog](CHANGELOG.md): what each version contains.

## Licence

The code is MIT licensed: see [LICENSE](LICENSE). The data it reads belongs to its publishers.
It is not part of this repository and not covered by that licence: see [docs/data.md](docs/data.md).
