"""Score a CSV with the saved pipeline. This process does not train.

    uv run python scripts/predict.py --input batch.csv --output predictions.csv
"""

from telco_churn.prediction import main

if __name__ == "__main__":
    raise SystemExit(main())
