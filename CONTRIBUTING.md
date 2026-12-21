# Contributing

Issues and pull requests are welcome.

## Setup

```bash
pip install -e ".[dev,data]"        # or: conda env create -f environment.yml
python -m pytest -q -rs
```

The unit tests run on stand-in tables generated in `tests/conftest.py`, so they need no data.
Tests that check facts about the published series skip until the data is fetched. To run them:

```bash
scripts/fetch-data.sh               # then save SSA's page as it explains
python -m pytest -m data
```

## Rules for changes

- Write the test first and watch it fail, then write the code that passes it.
- The simulator uses only the Python standard library at run time. Reading a publisher's file
  may need an optional extra, as Shiller's spreadsheet needs `xlrd`.
- No data in the repository. Add a converter and a reference in `docs/data.md`, and keep test
  fixtures to the publisher's layout filled with invented numbers.
- No real people. Examples and tests use invented ages, balances and cash flows.
- Commit messages and pull request titles follow
  [Conventional Commits](https://www.conventionalcommits.org/): `feat(scope): summary`.

CI runs the tests on Python 3.11, 3.12 and 3.13, and `shellcheck` on `scripts/`.
