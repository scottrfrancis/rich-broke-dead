"""Command line.

    rbd run scenario.json --out-dir out/     chart, table and summary for a scenario
    rbd data shiller ie_data.xls             convert Shiller's spreadsheet
    rbd data ssa table4c6.html               convert SSA's saved life table page
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .chart import WEDGES, stacked_area_svg
from . import sources
from .scenario import run_scenario


def _write(result, scenario: dict, out_dir: Path, name: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    if result.success_rate == 1.0:
        default = f"{result.n_paths:,} paths: no path runs out"
    else:
        default = (
            f"{result.success_rate * 100:.1f}% of {result.n_paths:,} paths never run out · "
            f"{result.ever_broke_alive * 100:.1f}% run out while someone is alive · "
            f"alive and broke peaks at {result.peak_broke * 100:.1f}% in {result.peak_broke_year}")
    subtitle = scenario.get("subtitle") or default
    caption = "Ages" if len(scenario["people"]) == 1 else "Ages: " + " / ".join(
        p["label"] for p in scenario["people"])
    svg = stacked_area_svg(result.years, result.wedges, title=result.title,
                           x_labels=result.age_labels, subtitle=subtitle,
                           note=scenario.get("note", ""), x_caption=caption)
    (out_dir / f"{name}.svg").write_text(svg)

    with open(out_dir / f"{name}-wedges.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "ages", *WEDGES])
        for year, ages, wedge in zip(result.years, result.age_labels, result.wedges):
            w.writerow([year, ages, *(f"{wedge[k]:.4f}" for k in WEDGES)])

    (out_dir / f"{name}-summary.json").write_text(json.dumps(result.summary(), indent=2) + "\n")


def _convert(args) -> int:
    out_dir = args.out_dir or sources.data_dir()
    if args.source == "shiller":
        records = sources.shiller_annual(sources.read_xls_rows(args.file))
        for r in records:
            for key in sources.SHILLER_FIELDS[1:]:
                r[key] = f"{r[key]:.6f}"
        path = out_dir / sources.SHILLER_CSV
        sources.write_csv(path, sources.SHILLER_FIELDS, records)
        print(f"wrote {path}: {len(records)} years, {records[0]['year']} to {records[-1]['year']}")
    else:
        page = Path(args.file).read_text(encoding="utf-8", errors="replace")
        records = sources.ssa_period_rows(page)
        path = out_dir / sources.SSA_PERIOD_CSV
        sources.write_csv(path, sources.SSA_FIELDS, records)
        year = sources.ssa_period_year(page)
        print(f"wrote {path}: ages {records[0]['age']} to {records[-1]['age']}"
              + (f", the period table for {year}" if year else ""))
    return 0


def _resolve(scenario: dict, folder: Path) -> None:
    """Read CSV paths in a scenario relative to the scenario file."""
    for key in ("mortality", "returns"):
        spec = scenario.get(key) or {}
        if spec.get("csv") and not Path(spec["csv"]).is_absolute():
            spec["csv"] = str(folder / spec["csv"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rbd", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run a scenario file and write its chart, table and summary")
    run.add_argument("scenario", type=Path)
    run.add_argument("--out-dir", type=Path, default=Path("out"))
    data = sub.add_parser("data", help="convert a publisher's file into the CSV the simulator reads")
    data.add_argument("source", choices=("shiller", "ssa"))
    data.add_argument("file", type=Path, help="ie_data.xls for shiller, the saved page for ssa")
    data.add_argument("--out-dir", type=Path, help="default: $RBD_DATA, or data/")
    args = parser.parse_args(argv)

    if args.command == "data":
        return _convert(args)

    scenario = json.loads(args.scenario.read_text())
    _resolve(scenario, args.scenario.parent)
    try:
        result = run_scenario(scenario)
    except sources.MissingData as e:
        print(f"rbd: {e}", file=sys.stderr)
        return 2
    _write(result, scenario, args.out_dir, args.scenario.stem)
    print(f"{args.scenario.stem}: {result.success_rate * 100:.1f}% success, "
          f"{result.ever_broke_alive * 100:.1f}% run out while someone is alive")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
