# Telco Churn

Predict whether a telecom customer will leave, using the IBM Telco customer churn snapshot. This repository is the reproducible project around that question. It does not train a model yet. It gives a teammate one way to install the environment, obtain the original CSV, and regenerate an inspection report.

The business question is: given one row per customer (services, contract, and charges), which customers are marked `Churn = Yes`? The table is a snapshot. It has no event dates and it is not a randomized retention experiment.

## What another engineer can reproduce

From a clean checkout they can reproduce:

- the Python version and the locked packages (`uv.lock`)
- the original CSV bytes, checked by SHA-256
- the inspection statistics in `reports/data_overview.json`

They cannot yet reproduce a trained model. There is no split, no preprocessing pipeline, no hyperparameters, and no saved model. Those belong in the later training work described at the end of this file.

## Setup

Install [uv](https://docs.astral.sh/uv/) and Git. This project pins Python 3.12 in `.python-version` (the run recorded below used CPython 3.12.16). uv downloads that interpreter if it is not already present. Do not copy a `.venv` folder from another machine.

From the repository root:

```sh
uv sync --locked
uv run python scripts/fetch_data.py
uv run python scripts/inspect_data.py
uv run python -m pytest
```

`uv sync --locked` installs exactly the versions in `uv.lock`. It fails if the lock does not match `pyproject.toml`, instead of silently choosing new packages.

On Windows, `uv run pytest` can sit there with no output: it starts `.venv\Scripts\pytest.exe`, and that launcher sometimes never starts Python. Run the tests as `uv run python -m pytest` instead. That is the command used in the clean-directory check.

Check that the project package and pandas come from this environment:

```sh
uv run python -c "import telco_churn, pandas; print(telco_churn.__file__); print(pandas.__version__)"
```

On this machine that prints a path under `src/telco_churn/` and pandas `3.1.2`.

`uv.toml` sets `system-certs = true` so uv can use the operating-system certificate store. That matters on networks that intercept HTTPS. It is harmless on networks that do not.

If `fetch_data.py` cannot reach GitHub, download the URL in [references/data_source.md](references/data_source.md) yourself and save it as `data/raw/telco.csv`. Then run the inspection. The script rejects the file when the SHA-256 does not match.

## Source data

The original file lives at `data/raw/telco.csv` and is not committed. Git ignores `data/raw/*` except `data/raw/.gitkeep`.

| Item | Value |
|---|---|
| Upstream | [IBM/telco-customer-churn-on-icp4d](https://github.com/IBM/telco-customer-churn-on-icp4d) at commit `1fd6fd70906479be1712e64cfc0ea89f58466629` |
| Upstream file | `data/Telco-Customer-Churn.csv` |
| Local file | `data/raw/telco.csv` |
| SHA-256 | `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91` |
| Size | 970,457 bytes |

Field roles, and why the hash is not a proof of business correctness, are in [references/data_source.md](references/data_source.md). Do not open the CSV in a spreadsheet and save it: that can change the bytes and the hash.

## Inspection

One command, from the repository root, rewrites the report:

```sh
uv run python scripts/inspect_data.py
```

`scripts/inspect_data.py` only calls `telco_churn.dataset`. The same function is available as `uv run inspect-telco` after a sync. The report is `reports/data_overview.json`.

The program does not drop rows, fill values, split the table, or fit a model.

| Report field | Meaning |
|---|---|
| `source.sha256` | Hash of the file that was read |
| `source.matches_pinned_snapshot` | Whether that hash is the pinned IBM file |
| `environment` | Python, pandas, numpy, and package versions for this run |
| `dataset.n_rows`, `dataset.n_columns`, `dataset.columns` | Shape and pandas dtypes |
| `dataset.target` | `Churn` counts and proportions, including the majority class |
| `dataset.duplicate_customer_id_count` | Extra rows whose `customerID` already appeared earlier |
| `dataset.missing_value_counts` | `isna()` after the default `read_csv` |
| `dataset.whitespace_only_counts` | Empty or whitespace-only cells on that same frame. Missing values are not included |
| `dataset.blank_in_raw_text_counts` | The same blank check with NA conversion turned off |
| `dataset.observations` | Short notes when those checks disagree |

### Result of the pinned snapshot

Re-run the command rather than editing these numbers. They match `reports/data_overview.json` from the recorded run (Python 3.12.16, pandas 3.1.2, numpy 2.5.5).

- 7,043 rows, 21 columns, 0 duplicate `customerID` values
- `Churn`: 5,174 `No` (0.734630) and 1,869 `Yes` (0.265370)
- `isna()` is 0 in every column
- `TotalCharges` is text (`str`). 11 cells are a single space, and those 11 rows have `tenure` 0

A charge column is read as text when any cell is not numeric. Here the non-numeric cells are spaces, so `isna()` and the whitespace check do not count the same cells.

## Recreate the environment

The first inspection is kept at `evidence/tp01/inspection_before.json`. After the environment is rebuilt from the lockfile, `evidence/tp01/inspection_after.json` and `evidence/tp01/recreation_comparison.json` record the second run.

Close anything still using `.venv` (a running Python, a notebook kernel, or a terminal whose current directory is inside `.venv`). Then, from the repository root:

```sh
mv .venv .venv.before-recreation
uv sync --locked
uv run python scripts/inspect_data.py
```

On PowerShell, replace the move with `Rename-Item .venv .venv.before-recreation`.

Compare the two reports:

```sh
uv run python scripts/compare_inspections.py evidence/tp01/inspection_before.json evidence/tp01/inspection_after.json --output evidence/tp01/recreation_comparison.json
```

The comparison requires the same source hash, the same table statistics, and the same Python, pandas, and numpy versions. `generated_at` and `platform` may differ. A lockfile does not freeze the hardware, the operating system, or a future training run.

Delete `.venv.before-recreation` after the comparison matches. It is gitignored either way.

## Layout

Option B from the course brief: `uv init --package` in this directory, with Python 3.12, an installable package named `telco_churn`, and dependencies declared in `pyproject.toml`. Cookiecutter Data Science was not used. There is no generator version to record.

| Path | Role |
|---|---|
| `pyproject.toml` | Package name, Python requirement, and dependency ranges |
| `uv.lock` | Exact package selection. Commit this |
| `.python-version` | Asks uv for Python 3.12 |
| `.venv/` | Local install created by uv. Do not copy or commit it |
| `data/raw/telco.csv` | Original, unmodified snapshot. Not in Git |
| `src/telco_churn/dataset.py` | Importable inspection code |
| `scripts/inspect_data.py` | Thin terminal entry point |
| `reports/data_overview.json` | Generated inspection report. Small, and tracked |
| `references/data_source.md` | URL, hash, and field roles |
| `evidence/tp01/` | Recreation comparison and handover notes. Tracked |
| `tests/test_inspection.py` | Checks blanks, the hash, and the pinned snapshot |
| `data/interim/`, `data/processed/` | Later derived tables. Not created yet. Gitignored when they appear |
| `configs/` | Later hyperparameters, for example `configs/train.json` |
| `src/telco_churn/pipeline.py`, `training.py`, `prediction.py` | Later training code, inside the package |
| `models/` | Later fitted pipelines (joblib) and their metadata. Gitignored |
| `notebooks/` | Optional exploration. Not the runnable workflow |
| `reports/figures/` | Later plots. Gitignored |

Five placement choices:

1. The CSV stays in `data/raw/` and out of Git. It is an input, not a generated file and not source code. The hash in `references/data_source.md` is how a teammate knows they have the same bytes.
2. Inspection logic lives in `src/telco_churn/dataset.py` so tests, the script, and later training can import it. `scripts/inspect_data.py` only parses arguments and calls that module.
3. `reports/data_overview.json` is an output. Printing to the terminal would disappear with the session; the JSON file can be diffed and handed over.
4. A fitted model will go in `models/`. The code that builds the pipeline will stay in `src/telco_churn/`. A joblib file is a result. It is not the program that produced it.
5. Notebooks, if added later, stay in `notebooks/`. A notebook is easy to run out of order. Shared behavior belongs in the importable package.

`pyproject.toml`, `uv.lock`, and `.venv/` are three different things. The toml file says which ranges are acceptable (`pandas>=3.1.2`, Python `>=3.12`). The lock file records the exact versions chosen for those ranges (pandas 3.1.2, numpy 2.5.5, pytest 9.2.0). The `.venv` directory is the local copy of those packages. Delete it and `uv sync --locked` builds another one. Only the toml and the lock are shared.

## Design notes

These are the decisions a reviewer will ask about.

**Same name, different data.** Yes. `telco.csv` on two laptops can differ. The SHA-256 is the identity we check. A matching hash means the bytes match the pinned snapshot. It does not mean the churn label matches the company's current definition, or that every column is a valid model input.

**Target and customer ID.** `Churn` is the label. If it is left in the feature matrix, the model sees the answer. `customerID` identifies a row. It does not describe behavior, and a model can memorize it. Both stay out of the ordinary inputs when training starts.

**Why save a report.** The terminal scrollback is not an artifact. The JSON file records the source hash and the library versions next to the statistics, so a later run can be compared without asking the person who ran it.

**Majority-class baseline.** Always predicting `No` would be correct on about 73.5% of rows. That is a useful naive baseline because the classes are uneven. It is not a useful retention policy: it never flags a customer who leaves. Accuracy alone will flatter that baseline. A later comparison needs a metric that cares about the `Yes` class, with this baseline reported beside it.

**What a commit identifies.** A commit names one snapshot of the tracked files, plus its message, author, and parent commits. Edits still sitting in the working tree, and anything Git is ignoring (the virtual environment, the raw CSV), are not in that commit.

**Pull request.** A useful description says what changed, why, how it was verified, and what the reviewer should question. The draft for the onboarding change is `evidence/tp01/pull_request.md`.

## Git policy

Commit `pyproject.toml`, `uv.lock`, `.python-version`, the package, the scripts, the tests, this README, `references/data_source.md`, `reports/data_overview.json`, and `evidence/tp01/`.

Do not commit `.venv/`, `.venv.before-recreation/`, `data/raw/telco.csv`, credentials, or future files under `models/`, `data/interim/`, and `data/processed/`.

## What comes next

Training configuration will go in `configs/`. Unfitted preprocessing and the classifier will go in the importable package. Saved pipelines will go in `models/`. This inspection stays the check that the input file is still the pinned snapshot before that training runs.

## Handover

The setup commands were run in an empty directory, with no virtual environment and no CSV. The notes are in [evidence/tp01/handover.md](evidence/tp01/handover.md).

That run used `uv run python -m pytest` because, on Windows, `uv run pytest` can hang before Python starts. The empty directory downloaded the pinned CSV, reproduced the inspection counts, and passed the 6 tests. A trained model is still not reproducible: there is no split, no pipeline, and no saved model.

The review question and the response are in [evidence/tp01/pull_request.md](evidence/tp01/pull_request.md). I completed this exercise alone, so that note is my own verification and answer, not a classmate's review. The pull request is `docs/project-onboarding` into `master`.
