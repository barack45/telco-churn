# TP04 — Tests, Ruff, and pre-commit

The checks protect the existing prediction contract. They do not try to raise the validation score. The synthetic tests use 16 invented customers, fit a logistic pipeline in the test process, and do not read the Telco CSV, download data, or start MLflow.

## Tests and the defects they can catch

| Test | Defect it can catch |
|---|---|
| `test_missing_required_feature_is_rejected` | A batch without `Contract` is scored anyway, or the error no longer names the missing feature. |
| `test_missing_charge_and_unknown_category_still_score` | A missing `TotalCharges` or a category absent from training (`Lifetime`) crashes prediction, contrary to median imputation and `handle_unknown="ignore"`. |
| `test_probabilities_match_batch_size_and_positive_class` | A probability row is dropped, a value leaves `[0, 1]`, a row no longer sums to 1, or the positive score is taken from the wrong `classes_` column. Class `1` is `Churn=Yes`. |
| `test_reload_preserves_predictions` | Saving and loading the fitted pipeline changes labels or probabilities. The file is created under pytest's `tmp_path` and loaded with `load_pipeline`. |

A successful score for `Lifetime` does not prove that the score is accurate. That category was absent from the fixture, so the encoder emits zeros. The model has no evidence about that contract.

`uv run python -m pytest -q` passed: 16 tests.

## Regression

`OneHotEncoder(handle_unknown="ignore")` was temporarily changed to `"error"` in `src/telco_churn/pipeline.py`. The unknown-category test then failed in `score_frame` with:

`ValueError: Found unknown categories ['Lifetime'] in column 0 during transform`

The full traceback is in `reports/tp04/regression_failure.txt`. The encoder was restored to `ignore`. The same test, and then the whole suite, passed again. The final code does not keep the defect.

## Ruff

Ruff 0.17.7. Rules under `[tool.ruff.lint]`: `E4`, `E7`, `E9`, `F`, and `I`. The formatter is separate.

`uv run ruff check src tests scripts` and `uv run ruff format --check src tests scripts` pass after the reviewed fixes: one unused import in `scripts/compare_inspections.py`, import order in the new test, and formatting of long lines. No source directory was excluded to get a green result.

## Coverage

`uv run python -m pytest -q --cov=telco_churn --cov-report=term-missing` reported **41%** (541 statements, 319 missed). An executed line only says that line ran. A test can run a line and still assert the wrong thing, or assert nothing. sklearn, pandas, and MLflow are outside this measurement.

`select_learned_model` in `src/telco_churn/evaluation.py` (the tie band and the simplicity order) is uncovered. A useful test would pass two learned rows within 0.005 average precision and assert that the simpler model in `simplicity_order` is kept, then a third row further than 0.005 and assert that it is not eligible. That is the rule that selected the forest. It is proposed here and not required for this suite.

`training.py` and `tracking.py` are also uncovered because these tests do not launch the full experiment or the MLflow server.

## pre-commit

`.pre-commit-config.yaml` pins `ruff-pre-commit` at `v0.17.7`, the same Ruff version as the command line, and `pre-commit-hooks` at `v6.0.0`. Hooks are limited to `src/`, `tests/`, and `scripts/` for Ruff, plus the README and `pyproject.toml` for whitespace. They do not train a model.

`uv run pre-commit run --all-files` passed after the hook environments were installed. `pre-commit install` is local: a classmate must run it after cloning.

A trailing double space was added to a docstring in `tests/conftest.py` and the file was staged. The commit was refused. `ruff-format` reported `files were modified by this hook` and reformatted that one file. The log is `reports/tp04/precommit_blocked.txt`. The cleaned file was staged and the commit was retried without `--no-verify`.

## What the checks do not prove

Passing tests can still leave a useless model: the threshold can be wrong, the validation split can be lucky, and these fixtures are not the Telco population. Coverage is not correctness. A Quality Gate is a separate policy on analysis results. Passing it would not prove the model is useful, fair, or secure. SonarQube Community Build was not run; it is optional for this TP. Analysis finishing and a gate passing are different outcomes, and this local server is not reachable from a GitHub-hosted runner.
