"""Shared test data.

The repository ships no data, so unit tests run on stand-in tables generated
here: a Gompertz life table and a seeded random return history. Tests that ask
for the `real_data` fixture check facts about the published series. They need
the data fetched first (docs/data.md), and without it they skip and say why.
"""

import csv
import math
import os
import random
from pathlib import Path

import pytest

from rbd.sources import SHILLER_CSV, SSA_PERIOD_CSV

REAL_DATA = Path(os.environ.get("RBD_DATA", Path(__file__).resolve().parents[1] / "data"))


def gompertz(a, b=0.09):
    """Death rates rising exponentially with age, roughly the shape of a real table."""
    return [min(1.0, 1 - math.exp(-a * math.exp(b * age))) for age in range(120)]


@pytest.fixture(scope="session")
def stand_in_data(tmp_path_factory):
    folder = tmp_path_factory.mktemp("stand-in-data")
    with open(folder / SSA_PERIOD_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["age", "male_qx", "female_qx"])
        for age, (male, female) in enumerate(zip(gompertz(5.4e-5), gompertz(3.3e-5))):
            w.writerow([age, f"{male:.6f}", f"{female:.6f}"])
    rng = random.Random(1871)
    with open(folder / SHILLER_CSV, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "real_stock_return", "real_bond_return", "inflation"])
        for year in range(1871, 2023):
            w.writerow([year, f"{rng.gauss(0.066, 0.18):.6f}", f"{rng.gauss(0.025, 0.07):.6f}",
                        f"{rng.gauss(0.02, 0.04):.6f}"])
    return folder


@pytest.fixture(autouse=True)
def _use_stand_in_data(monkeypatch, stand_in_data):
    monkeypatch.setenv("RBD_DATA", str(stand_in_data))


@pytest.fixture
def real_data(monkeypatch):
    missing = [name for name in (SHILLER_CSV, SSA_PERIOD_CSV) if not (REAL_DATA / name).exists()]
    if missing:
        pytest.skip(f"real data not fetched ({', '.join(missing)} not in {REAL_DATA}): "
                    "see docs/data.md")
    monkeypatch.setenv("RBD_DATA", str(REAL_DATA))
    return REAL_DATA


def pytest_collection_modifyitems(items):
    """Mark every test that reads the real data, so `pytest -m data` selects them."""
    for item in items:
        if "real_data" in getattr(item, "fixturenames", ()):
            item.add_marker("data")
