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

Commit `pyproject.toml`, `uv.lock`, `.python-version`, the package, the scripts, the tests, this README, `references/data_source.md`, `reports/data_overview.json`, `reports/first_model.json`, `reports/model_comparison.json`, `reports/reload_check.json`, `models/selected_pipeline.joblib`, `models/training_record.json`, and `evidence/tp01/`.

Do not commit `.venv/`, `.venv.before-recreation/`, `data/raw/telco.csv`, credentials, or derived tables under `data/interim/` and `data/processed/`.

## Train a model

`Churn = Yes` is the positive class, coded as `1`. `customerID` is kept only to prove the splits do not overlap. It is not a feature. The label is not a feature either.

One command, from the repository root, repeats training:

```sh
uv run python scripts/train.py
```

The settings are in `configs/train.json`. The seed is 42. The split is stratified: 40% is held out, then that half is split into validation and test, which is about 60/20/20. On this snapshot that is 4,225 / 1,409 / 1,409 customers. The same allocation is reused for every candidate. The test customers are stored and are not scored while a model is being chosen.

### First model

The first learned model uses only `tenure` and `MonthlyCharges`, plus a majority-class `DummyClassifier` fitted on the training labels. On validation, always predicting `No` is right on 1,035 of 1,409 rows (accuracy 0.735) and finds 0 of the 374 churners. The two-feature logistic regression reaches accuracy 0.783 and recall 0.409. High accuracy and a failure to find churners can happen together. Details are in `reports/first_model.json`. The confusion matrices use labels `[0, 1]`: rows are the true class, columns are the predicted class, and `1` means `Churn = Yes`.

### Shared pipeline

The comparison uses six raw columns. `src/telco_churn/parsing.py` converts them before the pipeline, at training and at inference:

- `tenure` and `MonthlyCharges` must already be numeric.
- Whitespace-only `TotalCharges` become missing. Any other non-numeric token raises. The original CSV is not edited.

`build_pipeline` returns an unfitted scikit-learn `Pipeline`. It does not read data. One `fit` on the training rows learns:

- numeric branch: median imputation, then standard scaling
- categorical branch: most-frequent imputation, then one-hot encoding

A category that was absent from training is encoded as zeros (`handle_unknown="ignore"`). Prediction still returns a score. That score is not evidence the model understands the new category. A missing required column raises `FeatureSchemaError` instead of guessing.

Validation and new customers reuse the fitted medians, scales, and categories. Fitting those steps on validation data would leak. A pipeline does not prevent that if it is fitted on the wrong rows.

### Comparison and choice

The selection metric was fixed in `configs/train.json` before the scores were read. It is validation average precision of the positive class. Accuracy is reported and is not used to choose, because the majority baseline already scores 0.735 while its positive-class recall is 0. Precision, recall, and F1 use the fixed threshold 0.5. Scores come from `predict_proba` for class `1`. A score of 0.8 is not treated as a calibrated 80% risk.

Every candidate gets a new pipeline and the same six columns. The validation results are in `reports/model_comparison.json`:

| Model | Average precision | Recall at 0.5 | Accuracy |
|---|---:|---:|---:|
| Majority baseline | 0.265 | 0.000 | 0.735 |
| Logistic regression | 0.647 | 0.529 | 0.804 |
| Decision tree, depth 4 | 0.610 | 0.452 | 0.787 |
| Random forest, 100 trees, depth 6 | 0.665 | 0.484 | 0.801 |

The random forest is the only learned model within 0.005 average precision of the best score, so it is saved. Logistic regression is simpler and is not within that band (0.647 versus 0.665). This does not prove that a forest is a better algorithm than the first two-feature logistic model: the feature set changed as well.

### Predict with the saved artifact

The fitted preprocessor and the forest are one file, `models/selected_pipeline.joblib`. The hash, seed, customer allocation, settings, metrics, and library versions are in `models/training_record.json`. Two files with the same name could still contain different models; the record's source hash and scikit-learn version say which artifact this one is.

```sh
uv run python scripts/predict.py --input batch.csv --output predictions.csv
```

`batch.csv` needs the six feature columns and may include `customerID`. It must not be required to include `Churn`. `scripts/predict.py` does not fit. A fresh process reproduced 25 validation scores with a maximum absolute difference of 0 (`reports/reload_check.json`).

Saving the classifier without the imputer and encoder would not be enough. Those steps hold the training medians, the scales, and the category lists.

### What is still out of scope

No classmate has run this training. The TP01 handover was a clean run of the inspection only. The test set has not been used to pick or tune the model. Cross-validation and a separate threshold policy are not part of this run.

## Track the runs with MLflow

The same four candidates can be recorded on a local MLflow server. The server is not the training program. It only stores the records and shows them in a browser.

In one terminal, from the repository root:

```sh
uv run mlflow server --host 127.0.0.1 --port 5000 --backend-store-uri sqlite:///mlflow.db --artifacts-destination ./mlartifacts
```

Open http://127.0.0.1:5000. In a second terminal:

```sh
uv run python scripts/train.py --mlflow
```

The experiment name is `telco-churn-tp03`. Each candidate is its own run. A run stores the settings, the validation metrics, the Git commit, the CSV hash, the confusion matrix, and the fitted pipeline. `mlflow.db` holds those records. `mlartifacts/` holds the model files. Neither is committed. Receiving only the database is not enough to load the pipeline: the artifact files are also required, plus this project and the same library versions. The original CSV is identified by its SHA-256 and must be obtained separately. Two different customer allocations of that same CSV are distinguished by the SHA-256 of each split's customer IDs, stored in `provenance.json`.

The chosen pipeline is registered as `telco-churn`. The alias `candidate` points at the selected version. Load it without training:

```sh
uv run python scripts/predict_registered.py --input batch.csv --output predictions.csv
```

The alias is a movable name, not a copy of the model. A Python process that has already loaded the model keeps that object if the alias later moves. Another load is required to see the new version. A classmate on another machine cannot use the local run ID or `http://127.0.0.1:5000` alone. They need the database, the artifact files, this code, and the CSV. The evidence for the recorded runs is in `reports/tp03_summary.md`.

## Check behavior before sharing a change

These checks protect the preprocessing and prediction contract. They do not choose a better model. Install the development tools, then run the commands from the repository root:

```sh
uv sync --locked
uv run python -m pytest -q
uv run ruff check src tests scripts
uv run ruff format --check src tests scripts
uv run python -m pytest -q --cov=telco_churn --cov-report=term-missing
uv run pre-commit install
uv run pre-commit run --all-files
```

On Windows, `uv run python -m pytest` is the reliable form. `uv run pytest` can hang before Python starts.

`pytest` checks behavior: a missing feature is rejected, a missing charge and an unknown category still score, probability rows follow the class contract, and a saved pipeline predicts the same values after reload. The new tests use sixteen invented customers and do not read the Telco CSV or start MLflow.

`ruff check` looks for unused imports, broken imports, and a small set of style errors. `ruff format --check` looks for layout only. Coverage lists lines the tests executed. An executed line is not proof that the result was correct. sklearn, pandas, and MLflow stay outside this coverage measurement.

`pre-commit install` is local. A classmate who clones the repository still has to run it. The hooks run Ruff and trailing-whitespace checks. They do not train a model and they do not start MLflow. They can be skipped on a machine, so they do not replace a check that runs on the server. The notes are in [reports/tp04_summary.md](reports/tp04_summary.md).

## Run the same checks on GitHub

`.github/workflows/ci.yml` repeats the lint, format, and test checks on a pull request or a push to `master`. The runner uses Python 3.12 and `uv sync --locked`. It does not need the Telco CSV or a MLflow server. The tests use the synthetic fixtures from TP04.

The same workflow also runs `pip-audit` on the installed environment, including development tools. A separate job downloads Gitleaks 8.30.1, checks the published SHA-256, and scans the checked-out files with matches redacted. That scan looks at the current files. It does not prove that earlier commits are free of a secret.

`.github/dependabot.yml` asks for weekly update proposals for the uv lockfile and the workflow actions. Dependabot evaluates that file after it is on `master`. An update pull request is reviewed by reading the version change and waiting for these checks. It is not merged automatically.

A pre-commit hook can be skipped on a laptop. The GitHub check runs on the pull request itself, from a clean checkout, so a teammate can see the same result. The evidence is in [reports/tp05_summary.md](reports/tp05_summary.md).

## Serve the selected model

A classmate can run the numbered TP03 pipeline without the notebook and without the MLflow server. The service loads a local joblib bundle once at startup. It does not fit a model and it does not resolve the `candidate` alias.

Prerequisites: uv, the locked environment, and either a local export of the serving bundle or Docker. The serving files are not committed.

Start the TP03 tracking server, then export the numbered version:

```sh
uv run python scripts/export_serving.py
```

That command resolves `candidate` to version `1`, loads `models:/telco-churn/1`, and writes `artifacts/serving/pipeline.joblib` and `artifacts/serving/model_info.json`. The source run is `c885795e958248c9acee167d1f087bbf`. Class `1` is at index `1` in `classes_`.

Run the API from the repository root:

```sh
uv run --locked uvicorn telco_churn.api:app --host 127.0.0.1 --port 8000
```

`GET /health` returns the loaded version. `POST /predict` accepts the six TP02 fields in `examples/customer.json` and returns the class-1 probability. `TotalCharges` may be JSON `null`. A missing field returns HTTP 422.

Build and run the image from the repository root, after the export:

```sh
docker build -t telco-churn-api:v1 .
docker run --rm --name telco-tp06 -p 127.0.0.1:8001:8000 telco-churn-api:v1
```

The image uses `python:3.12-slim` and uv `0.13.12`, both pinned by digest. Inside the container, Uvicorn binds to `0.0.0.0:8000` so Docker can forward traffic to the process. The published port is limited to host loopback `127.0.0.1:8001`. The model is copied into the image. The container does not mount the host model directory and does not need MLflow.

If `uv sync` fails during the image build with `UnknownIssuer`, the network is intercepting TLS. Export the local trusted roots to `certs/extra-ca.crt` and rebuild. That file stays off Git. Certificate verification remains enabled.

The recorded probabilities and image ID are in [reports/tp06_summary.md](reports/tp06_summary.md).

## Run the API on a local Kubernetes cluster

TP07 keeps the TP06 model and adds a local kind cluster named `telco-lab`. The image tags `telco-churn-api:v1` and `telco-churn-api:v2` are application releases. Both contain model version `1`. `/health` also returns `app_version`, which is `v1` or `v2`.

Build the two releases from the repository root, after exporting the serving bundle:

```sh
docker build -t telco-churn-api:v1 --build-arg TELCO_APP_VERSION=v1 .
docker build -t telco-churn-api:v2 --build-arg TELCO_APP_VERSION=v2 .
kind load docker-image telco-churn-api:v1 telco-churn-api:v2 --name telco-lab
```

The manifests are `deploy/deployment.yaml` and `deploy/service.yaml`. They omit the namespace so TP08 can reuse them. The Deployment asks for one replica, uses `imagePullPolicy: IfNotPresent`, and checks readiness with `GET /health`. The Service is ClusterIP on port 80 and forwards to the container port named `http`.

On this Windows machine, Ubuntu is not installed and Norton Web/Mail Shield replaces the kind API certificate. Host `kubectl` therefore fails TLS verification. The same `kubectl` commands succeed inside the kind node, which does not go through that interceptor. Keep the cluster for TP08.

The recorded node, image IDs, Pod replacement, and rollback are in [reports/tp07_summary.md](reports/tp07_summary.md).

## Observe the API with logs, Prometheus, and Grafana

TP08 keeps the TP07 cluster, the `telco-churn-api:v1` image, `deploy/deployment.yaml`, `deploy/service.yaml`, and `examples/customer.json`. A lab observer sits in front of the API. It forwards `POST /predict`, writes a JSON access log with a request ID, and exposes Prometheus metrics. Grafana reads those metrics.

The official `TP08_Observability_Starter.zip` was not available on this machine or on Moodle. `tp08-observability-starter/` reconstructs that lab contract from the TP08 brief.

On this Windows machine, host `kubectl port-forward` cannot complete TLS because Norton replaces the cluster certificate. Recreate the kind cluster with the extra port mappings, then load the v1 image:

```sh
kind create cluster --name telco-lab --config tp08-observability-starter/kind-config.yaml
kind load docker-image telco-churn-api:v1 --name telco-lab
```

Apply the API and the monitoring stack in namespace `telco-tp08-obs`. Host traffic uses `http://127.0.0.1:8004`. Grafana uses `http://127.0.0.1:3000`. Cluster commands on this machine use `docker exec telco-lab-control-plane kubectl`.

```sh
uv run python tp08-observability-starter/traffic.py baseline --sample examples/customer.json
uv run python tp08-observability-starter/traffic.py mixed --sample examples/customer.json
uv run python tp08-observability-starter/traffic.py slow --sample examples/customer.json
```

The mixed phase omits `Contract` on every fourth request. The slow phase adds 400 ms inside the observer. The recorded charts, request IDs, and diagnosis are in [reports/tp08_observability.md](reports/tp08_observability.md).

## Handover

The setup commands were run in an empty directory, with no virtual environment and no CSV. The notes are in [evidence/tp01/handover.md](evidence/tp01/handover.md).

That run used `uv run python -m pytest` because, on Windows, `uv run pytest` can hang before Python starts. The empty directory downloaded the pinned CSV, reproduced the inspection counts, and passed the 6 tests. Training had not been added yet. The command and the saved pipeline are in the section above.

The review question and the response are in [evidence/tp01/pull_request.md](evidence/tp01/pull_request.md). I completed this exercise alone, so that note is my own verification and answer, not a classmate's review. The pull request is `docs/project-onboarding` into `master`.
