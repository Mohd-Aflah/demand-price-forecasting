# Contributing

Bug reports, fixes and new tests are welcome. For a security problem, read [SECURITY.md](SECURITY.md) first.

## Set up

You need Python 3.12 or newer and Node.js 22 or newer.

```bash
pip install -e .[dev]
cd web && npm ci --ignore-scripts && cd ..
```

GitHub installs the exact versions in `requirements.txt` instead:

```bash
pip install --only-binary :all: --require-hashes -r requirements.txt
```

The hashes in that file are for Python 3.13 on 64-bit Linux. On Windows with Python 3.14 this command stops with a hash error, so use the first one there.

## Test

These are the commands of the Tests workflow. All of them must pass.

```bash
python -m ruff check .
python -m ruff format --check .
python -m pytest
cd web
npm run site -- --check
npm test
npm run build
```

- `python -m ruff format .` formats the Python files.
- `python -m pytest -m "not trees"` leaves out the 12 tests that train the real scikit-learn model. The other tests use a stand-in model.
- `npm run site` writes the documentation pages again. Run it after a change to `README.md` or to a file in `docs/`, or the check fails.
- The tests use invented records. They need no download, no key and no network.
- `web/src/stock.cases.json` holds worked examples from `shared_cases()` in `tests/test_decisions.py`. The Python tests and the page's tests both read it.

## Changes

- A fix comes with a test that fails without it.
- The numbers in the README, the documentation and `results/` come from the Measure workflow. Do not change them by hand.
- A change in `demand/` on `main` starts the Measure workflow, which saves the results again.
- Add a line to the Unreleased part of [CHANGELOG.md](CHANGELOG.md).
