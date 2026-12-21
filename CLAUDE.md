# rich-broke-dead

A small Python library and command line that draws the rich/broke/dead chart for one person or a
couple. The repository is public on GitHub, so everything in it is written as public material.

## Rules for this repo

- **No personal data, ever.** Scenario files with real people's ages, balances, cash flows or
  health live with the caller, outside this repo.
  Examples and tests use invented figures only. `private/` is gitignored for scratch.
- **No data in the repo.** Publishers' data is fetched into the gitignored `data/` folder
  (`docs/data.md`, `scripts/fetch-data.sh`). Test fixtures copy a publisher's layout with
  invented numbers.
- Standard library only at runtime. Reading Shiller's `.xls` needs the optional `xlrd`. pytest
  for tests; tests that read the real data ask for the `real_data` fixture and skip without it.
- Test first: a failing test, the least code, then refactor. `docs/validation.md` records the
  external checks the regression pins rest on.
- Work on feature branches; never commit `main`.
- Name patterns in use: return models are a Strategy (`HistoricalCycles`, `Lognormal`), and
  `rbd.planner` is an Adapter for another planner's savings path. Each converter in
  `rbd.sources` pairs a pure parser with a thin reader for the file format.

## Layout

| Path | What |
|---|---|
| `src/rbd/mortality.py` | Life tables, survival curves, a couple's chance that both have died |
| `src/rbd/markets.py` | Shiller history and the return models |
| `src/rbd/simulate.py` | Balance paths and the success rate |
| `src/rbd/money.py` | Where the money stands each year, from paths or a percentile table (a Strategy) |
| `src/rbd/household.py` | Who is alive: one person, or a couple's four states |
| `src/rbd/stack.py` | Money and lifetimes together: the wedges, the survivor correction, the measures |
| `src/rbd/planner.py` | Planner savings paths, the tenth-percentile crossing, volatility calibration |
| `src/rbd/scenario.py`, `cli.py` | Scenario file in; chart, table and summary out |
| `src/rbd/chart.py` | The SVG |
| `src/rbd/sources.py` | The data folder, and converters for the publishers' files |
| `scripts/fetch-data.sh` | Fetches and converts the public data into `data/` |

## Commands

```bash
conda activate rich-broke-dead
scripts/fetch-data.sh                # once, then save SSA's page as it explains
python -m pytest -q -rs
rbd run examples/engaging-data-default.json --out-dir out
```
