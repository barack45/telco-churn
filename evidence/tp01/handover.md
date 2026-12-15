# Handover check

No classmate was in the session, so this was not a live pair exchange. The substitute was a clean directory that contained only the project files, with no `.venv` and no `data/raw/telco.csv`. The commands were taken from the README and were not adjusted during the run.

Directory: `C:\Users\bciss\telco-churn-clean-20261215`

```sh
uv sync --locked
uv run python scripts/fetch_data.py
uv run python scripts/inspect_data.py
uv run python -m pytest
```

Result:

- uv created a new environment with CPython 3.12.16 and the locked packages (pandas 3.1.2, numpy 2.5.5).
- `fetch_data.py` wrote `data/raw/telco.csv`. SHA-256 `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91`.
- The inspection printed 7,043 rows, 21 columns, target `{No: 5174, Yes: 1869}`, 0 duplicate customer IDs, and 11 whitespace-only `TotalCharges`.
- `pytest` reported 6 passed.

## Issue and fix

Before that clean run, `uv run pytest` on Windows produced no output. The process it started was `.venv\Scripts\pytest.exe`, and that launcher never started Python. The README now tells a teammate to run `uv run python -m pytest` instead. The clean directory used that revised command, and the tests passed. The instructions did not need a second correction after that run.

## What this does not prove

The clean run reproduces the environment, the pinned CSV, and the inspection. It does not reproduce a trained model. There is still no train/test split, no preprocessing pipeline, no hyperparameters, and no file under `models/`.

GitHub CLI is not logged in on this machine (`gh auth login` has not been run), so the onboarding change is committed locally on `docs/project-onboarding` and the review text is in `evidence/tp01/pull_request.md`. Push the branch and open the pull request after `gh auth login`.
