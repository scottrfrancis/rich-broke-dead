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

- **A couple.** The chart separates both dead from widowed, read from each person's own table,
  and a survivor can spend less than the couple did.
- **Any cash flows.** It can take a fixed spend, a list of yearly flows, or a planner's savings
  path. That path carries Social Security, taxes, one-off costs and anything else the planner
  models.
- **Three sources for the money.**
  - Historical cycles replay every run of years since 1871.
  - A lognormal Monte Carlo can be fitted to another planner's chance of success.
  - A planner's own Monte Carlo, as a table of percentile balances by year. Boldin's Monte
    Carlo explorer, for one, shows the 10th, 25th, 50th, 75th and 90th percentiles of projected
    savings, which make such a table.
- **More measures.** The chance of running out while someone is still alive, in place of the
  bare success rate, and the ages at which "broke, or a death" passes 25%, 50% and 75%.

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
rbd run examples/couple-from-a-table.json --out-dir out --survivor-spending 0.7
```

Each run writes four files next to each other: `<name>.svg` (the chart), `<name>-wedges.csv`
(every wedge for every year, the table behind the chart), `<name>-bands.csv` (the percentile at
each balance band's edge, money alone) and `<name>-summary.json`.

For a couple the chart stacks both dead, then widowed with money left, then broke (whoever is
alive), then the balance bands for a couple still together. The top edge of the red is the
chance of "broke, or either partner dead", and a dot marks where it passes each threshold.

![Example: an invented couple, from a planner's percentile table](docs/img/couple.svg)

| Option | Effect |
|---|---|
| `--survivor-spending 0.7` | After a first death, the survivor spends 70% of what the couple did |
| `--thresholds 0.25,0.5,0.75` | The shares at which to report and mark "broke or dead" (these are the default) |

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
| `money` | In place of all the money keys: `{"table": "percentiles.csv", "success_rate", "paths"}`, a planner's Monte Carlo in the [percentile table](#a-planners-percentile-table) format. The years come from the table; `start_balance` sets the bands, and defaults to the first year's median. Give the planner's own success rate and path count where it reports them |
| `survivor` | Optional: `{"spending_factor", "spending", "income_lost", "growth"}`. From the year after a first death the survivor spends `spending_factor` of `spending` (one amount, or one per year; defaults to the scenario's spending), less `income_lost` a year, such as the smaller Social Security benefit. The difference grows at `growth` |
| `thresholds` | Shares at which "broke or dead" is reported and marked. Default `[0.25, 0.5, 0.75]` |
| `allocation`, `fees` | `{"stocks", "bonds", "cash"}` weights adding to 1, rebalanced yearly; fees as a fraction |
| `returns` | `{"model": "historical"}` for Shiller's history, optionally with `"csv"` naming a file of the same form, or `{"model": "lognormal", "mean", "stdev", "paths", "seed"}`. Real returns |
| `mortality` | `{"table": "ssa-period"}` for SSA's period table, or `{"csv": "path"}` with columns `age,male_qx,female_qx` starting at any age |

All money is in real terms, today's dollars. A relative `csv` path is read from the scenario
file's folder.

### A planner's percentile table

One row per year, in order and without a gap, with a `year` column and one column per
percentile:

```csv
year,p10,p25,p50,p75,p90
2030,1327653,1405576,1497922,1600696,1695385
2031,1253110,1367584,1498506,1648308,1797690
```

- Name each column `p` and a whole-number percentile: `p5`, `p10`, `p50`, `p95`. Two or more
  are needed; more, and especially lower ones, place the broke share more closely.
- Each value is savings at the end of that year, in today's dollars.
- Keep negative values where the planner gives them. A planner that lets savings fall below zero
  as debt builds shows how far under each percentile is, and the broke share is read between
  them. A planner that stops at zero only shows that at least that share has run out.
- Other columns, such as an average-assumptions line, are ignored.
- The first row is the plan's first year. A `start_year` in the scenario must match it.

[`examples/couple-percentiles.csv`](examples/couple-percentiles.csv) is a full example. Its
2063 row, with a starting balance of $1.5M, reads like this:

| | p10 | p25 | p50 | p75 | p90 |
|---|---:|---:|---:|---:|---:|
| 2063 | −$5,129 | $509,088 | $1,375,297 | $2,817,375 | $4,577,169 |

$0 falls just above p10, at p10.1. The start, $1.5M, falls a little past p50, at p52.2. Twice the
start, $3M, falls between p75 and p90, at p76.6. Five times the start, $7.5M, lies beyond p90, so
the top segment is extended, and it passes p100 before reaching it. So in 2063 the money alone
divides as broke p0–p10.1, below the start p10.1–p52.2, above it p52.2–p76.6 and above twice it
p76.6–p100, and none is above five times it. `<name>-bands.csv` gives these edges for every year;
an edge beyond the outermost cut is an extended line.
Boldin's Monte Carlo explorer shows the 10th, 25th, 50th, 75th and 90th percentiles of
projected savings for each year, which fill such a table.

## How it works

Each market path is run with the year's withdrawal taken first and the rest grown at that
year's real return. A path that goes below zero stays broke. For each year the paths are sorted
into five bands: broke, below the starting balance, above it, above twice it and above five
times it. The chance that everyone has died comes from the life tables, with lifetimes treated as
independent, and the living share the rest of the chart in the same proportions as the paths.

A percentile table is read with a straight line between its cuts. The share of paths below
any balance comes from that line, and the end segments are extended past the outermost cuts.
The broke share is where the line crosses $0, so a planner that lets balances go negative
gives a sharper reading than one that stops them at $0. Running out is treated as permanent.

A survivor's lower spending is a coarse correction. Each year after a first death, the money
saved is added to every balance in that widowed state and grows at `growth`. Households that
had already run out stay broke.

The summary reports:

- the success rate;
- the year the tenth-percentile path goes under and stays there;
- the year with the largest alive-and-broke wedge;
- the chance of running out while someone is alive. Each year's new failures are weighted by
  the chance that the household is alive, together or widowed, when they happen;
- the year and ages at which "broke, or a death" first reaches each threshold;
- whether running out is ever likelier than a death, and the year from which a death leads.

`rbd.planner.calibrate_stdev` finds the lognormal volatility that reproduces a target success
rate, so the Monte Carlo can stand in for a planner whose own simulation is hidden.

## Limits

- Cash flows are fixed per year. Taxes and spending that would change on a bad path are not
  modelled. The survivor setting is a coarse correction, not a second simulation.
- A planner's table carries the planner's own assumptions, including the lifetimes it was run
  with. Below its lowest cut, the broke share is an extension of a straight line.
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
