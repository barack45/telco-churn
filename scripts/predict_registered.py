"""Load the registered candidate pipeline and score a CSV.

This process does not train. Start the MLflow server first.

    uv run python scripts/predict_registered.py --input batch.csv --output predictions.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import mlflow
import mlflow.sklearn
import pandas as pd

from telco_churn.parsing import parse_model_frame
from telco_churn.pipeline import feature_columns
from telco_churn.tracking import ALIAS, REGISTERED_NAME, TRACKING_URI

MODEL_URI = f"models:/{REGISTERED_NAME}@{ALIAS}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Predict with models:/telco-churn@candidate.")
    parser.add_argument("--tracking-uri", default=TRACKING_URI)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    mlflow.set_tracking_uri(args.tracking_uri)
    pipeline = mlflow.sklearn.load_model(MODEL_URI)
    batch = pd.read_csv(args.input)
    features = parse_model_frame(batch, feature_columns(pipeline))
    predicted = pipeline.predict(features)
    scores = pipeline.predict_proba(features)
    class_list = [int(label) for label in pipeline.classes_]
    positive_column = class_list.index(1)
    result = pd.DataFrame(
        {
            "churn_prediction": [int(value) for value in predicted],
            "churn_score": [float(value) for value in scores[:, positive_column]],
        }
    )
    if "customerID" in batch.columns:
        result.insert(0, "customerID", batch["customerID"].astype(str).to_numpy())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)
    print(f"Loaded {MODEL_URI}")
    print(f"Wrote {args.output.as_posix()}")
    print(f"rows={len(result)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
