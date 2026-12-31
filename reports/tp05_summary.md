# TP05 — GitHub Actions and DevSecOps

The default branch is `master`. The workflow is `.github/workflows/ci.yml`. It runs on a pull request targeting `master` and on a push to `master`. The runner is `ubuntu-latest`. Python is 3.12, the version in `.python-version`. The jobs have read-only `contents` permission. The workflow does not use `pull_request_target`.

The local TP04 checks passed before the workflow was written: Ruff lint, Ruff format, and 16 tests. A pre-commit hook can be skipped on a laptop. The GitHub check runs from a clean checkout of the pull request, so a teammate sees the same result without trusting the author's machine.

## Reproducible CI

Successful quality and secret jobs, with the audit job failing for the reason below:

https://github.com/barack45/telco-churn/actions/runs/52943113561

Pull request: https://github.com/barack45/telco-churn/pull/5

| Item | Value |
|---|---|
| Event | `pull_request` |
| Workflow | Telco CI |
| Runner | `ubuntu-latest` |
| Job | `quality` |
| Step | `Pytest` |

The quality job collected the suite: 15 passed and 1 skipped. The skipped test is `test_pinned_snapshot_matches_the_known_inspection`, because `data/raw/telco.csv` is not committed. The TP04 behavior tests ran. The runner did not need the CSV or MLflow.

`ruff format --check` reports files that differ from the formatter. It does not rewrite them, so a badly formatted pull request stays red until the author formats and pushes again.

## Regression

On `tp05/regression-unknown-category`, `OneHotEncoder(handle_unknown="ignore")` was changed to `"error"`. Ruff still passed. The unknown-category test failed because a batch containing `Lifetime` was rejected.

Failed run: https://github.com/barack45/telco-churn/actions/runs/52943275850

The quality log shows `FAILED tests/test_input_contract.py::test_missing_charge_and_unknown_category_still_score` with `ValueError: Found unknown categories ['Lifetime']`. A second test failed for the same reason. Result: 2 failed, 13 passed, 1 skipped.

The encoder was restored to `ignore` and pushed on the same branch. The quality job then passed: 15 passed, 1 skipped.

Repaired run: https://github.com/barack45/telco-churn/actions/runs/52943384645

Pull request, left in the fixed state: https://github.com/barack45/telco-churn/pull/6

A red check is visible on the pull request. Blocking the merge also requires a repository rule that marks the check as required.

## Dependency audit

`pip-audit` 2.10.1 audits the installed environment, including development tools. It does not scan every platform wheel in the lockfile, and it does not scan operating-system packages. The local package `telco-churn` is skipped because it is not on PyPI.

The audit ran and found one advisory:

| Package | Installed version | Advisory | Fixed version |
|---|---|---|---|
| pillow | 13.0.0 | CVE-2026-137940 | none published |

The advisory describes an integer overflow in Pillow's ImageMath divide and modulo. PyPI's latest release on 31 December 2026 is still 13.0.0. A maintainer has said the fix is planned for 13.1.0 on 2 January 2027. No compatible fixed release is available today, so the lockfile was left unchanged and the audit job stays red. The next action is to upgrade to 13.1.0 when it is published, review the lockfile diff, and rerun the tests and the audit. The finding was not ignored.

This project uses Pillow through MLflow. It does not call ImageMath on uploaded TIFF files. That lowers the exposure. It does not remove the advisory.

## Secret scan

Gitleaks 8.30.1 was installed from the official release. The Linux archive checksum `551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb` was checked before the scan. The job runs `gitleaks dir --redact --exit-code 1 .` on the checkout, before any virtual environment is created. The secrets job passed on the runs above.

The scan covers the current files. It does not prove that Git history is clean. Removing a real credential from the latest snapshot is not enough: the credential must be revoked or rotated, and older commits may still contain it.

Local demonstration, outside the repository: a temporary directory received a file containing a synthetic marker of the form `TP05_DEMO_` plus 12 uppercase letters or digits. A rule file extending the default rules reported `tp05-demo-marker`, with the match redacted, and the command exited 1. After the file was removed, the same scan found no leak and exited 0. The fixture and the rule file were not committed. The CI scan keeps the default rules.

A local scan of the working directory also reported matches, all inside `.venv` and `.venv.before-recreation`. Those directories are not in the Git checkout, which is why the Actions scan passed.

## Dependabot

Configuration: `.github/dependabot.yml`. It requests weekly version updates for the `uv` ecosystem and for `github-actions`, both at the repository root. These are version-update pull requests. Dependabot alerts and security updates are a separate setting.

The file is on the pull request branch. Dependabot evaluates version updates after the file is on `master`. No Dependabot pull request appeared during this exercise.

To review one: read the release notes, read the diff, check the old and new versions, and wait for the quality, audit, and secret jobs. Merge only if those checks are understood. Do not auto-merge.
