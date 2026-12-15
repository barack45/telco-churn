# Pull request: Document the clean-directory handover

Branch: `docs/project-onboarding`
Base: `master`

I completed TP01 alone. I was absent from the class and I have no partner for this exercise. The verification, the review question, and the response below are mine. They are not a review written by another student. The handover recorded in `evidence/tp01/handover.md` is a clean-directory run on this machine, not a run by another pair.

## Summary

- Record the clean-directory run: install from `uv.lock`, download the pinned CSV, regenerate the inspection, and pass the tests.
- Record one Windows failure (`uv run pytest` never starts Python) and the command that replaces it (`uv run python -m pytest`).
- State what a teammate still cannot reproduce: a trained model.

## Verification

In an empty directory with no virtual environment and no CSV:

- `uv sync --locked` installed CPython 3.12.16, pandas 3.1.2, and numpy 2.5.5.
- `uv run python scripts/fetch_data.py` kept the file only after SHA-256 `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91`.
- `uv run python scripts/inspect_data.py` reported 7,043 rows, 0 duplicate `customerID` values, and 11 whitespace-only `TotalCharges`.
- `uv run python -m pytest` reported 6 passed.

An earlier recreation on the same machine, after moving `.venv` aside and running `uv sync --locked`, set `data_and_dependency_match` to true in `evidence/tp01/recreation_comparison.json`.

## Review question

`TotalCharges` is text because 11 cells are a single space, and every one of those rows has `tenure` 0. `isna()` does not see them. When TP02 builds the preprocessing pipeline, should those spaces become missing numbers, or should the pipeline keep a separate "not billed yet" signal? I would parse the column as a number, treat the spaces as missing, and add a boolean so the model can still see tenure 0. I would not drop the rows.

## Response

Keep the 11 rows. The spaces are not charges that were lost at random: they are customers with no bill yet. Parsing `TotalCharges` to a number and treating whitespace as missing is the right numeric input. A boolean such as "not yet billed" (or simply leaving `tenure` in the model, since it is already 0 on those rows) preserves the pattern. Dropping the rows would hide new customers. `customerID` and `Churn` still stay out of the features. `Churn` is the label. `customerID` would let a later model memorize people instead of learning a reason they leave.
