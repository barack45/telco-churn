"""Load a trusted fitted pipeline and score new rows. This module never fits."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd

from telco_churn.evaluation import positive_scores
from telco_churn.parsing import parse_model_frame
from telco_churn.pipeline import feature_columns


def load_pipeline(path: Path):
    """Load a joblib artifact. Call this only for a file you trust."""
    return joblib.load(path)


def score_frame(pipeline, frame: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """Predict from the documented raw columns. customerID is copied, not used."""
    columns = columns or feature_columns(pipeline)
    features = parse_model_frame(frame, columns)
    predicted = pipeline.predict(features)
    scores = positive_scores(pipeline, features)
    result = pd.DataFrame(
        {
            "churn_prediction": [int(value) for value in predicted],
            "churn_score": [float(value) for value in scores],
        }
    )
    if "customerID" in frame.columns:
        result.insert(0, "customerID", frame["customerID"].astype(str).to_numpy())
    return result


def main(argv: list[str] | None = None) -> int:
    """Score a CSV with a saved pipeline. There is no fit call on this path."""
    parser = argparse.ArgumentParser(
        description="Load the selected Telco pipeline and predict churn for a CSV batch."
    )
    parser.add_argument("--model", type=Path, default=Path("models/selected_pipeline.joblib"))
    parser.add_argument("--metadata", type=Path, default=Path("models/training_record.json"))
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    pipeline = load_pipeline(args.model)
    columns = feature_columns(pipeline)
    if args.metadata.is_file():
        record = json.loads(args.metadata.read_text(encoding="utf-8"))
        declared = record["features"]["model_columns"]
        if list(declared) != columns:
            print(
                "Metadata feature list does not match the saved pipeline.",
                flush=True,
            )
            return 1
    batch = pd.read_csv(args.input)
    scored = score_frame(pipeline, batch, columns)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    scored.to_csv(args.output, index=False)
    print(f"Wrote {args.output.as_posix()}")
    print(f"rows={len(scored)}")
    return 0
