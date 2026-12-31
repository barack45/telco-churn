"""Export the numbered TP03 pipeline for local and container serving.

Start the MLflow tracking server first. This script resolves the candidate
alias to a numbered version, loads that version, and writes the serving
bundle. It does not fit a model.

    uv run python scripts/export_serving.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
from mlflow import MlflowClient

from telco_churn.serving import FEATURE_ORDER, score_customer
from telco_churn.tracking import ALIAS, REGISTERED_NAME, TRACKING_URI

DEFAULT_OUTPUT = Path("artifacts/serving")
DEFAULT_EXAMPLE = Path("examples/customer.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export the numbered registered pipeline for serving."
    )
    parser.add_argument("--tracking-uri", default=TRACKING_URI)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--example", type=Path, default=DEFAULT_EXAMPLE)
    args = parser.parse_args(argv)

    mlflow.set_tracking_uri(args.tracking_uri)
    client = MlflowClient()
    aliased = client.get_model_version_by_alias(REGISTERED_NAME, ALIAS)
    version = str(aliased.version)
    numbered_uri = f"models:/{REGISTERED_NAME}/{version}"
    numbered = client.get_model_version(REGISTERED_NAME, version)
    if numbered.run_id != aliased.run_id:
        raise RuntimeError("The candidate alias and the numbered version point at different runs.")

    pipeline = mlflow.sklearn.load_model(numbered_uri)
    class_list = [int(label) for label in pipeline.classes_]
    if 1 not in class_list:
        raise RuntimeError(f"Positive class 1 is not in classes_ {class_list}.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    pipeline_path = args.output_dir / "pipeline.joblib"
    joblib.dump(pipeline, pipeline_path)

    info = {
        "registered_model_name": REGISTERED_NAME,
        "model_version": version,
        "source_run_id": numbered.run_id,
        "logged_model_uri": numbered.source,
        "numbered_model_uri": numbered_uri,
        "alias_resolved": ALIAS,
        "positive_class": 1,
        "positive_class_index": class_list.index(1),
        "classes": class_list,
        "feature_columns": FEATURE_ORDER,
    }
    info_path = args.output_dir / "model_info.json"
    info_path.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {pipeline_path.as_posix()}")
    print(f"Wrote {info_path.as_posix()}")
    print(f"model_version={version}")
    print(f"source_run_id={numbered.run_id}")
    print(f"positive_class_index={class_list.index(1)}")

    if args.example.is_file():
        record = json.loads(args.example.read_text(encoding="utf-8"))
        probability = score_customer(pipeline, record)
        reference = {
            "example": args.example.as_posix(),
            "model_version": version,
            "source_run_id": numbered.run_id,
            "positive_class": 1,
            "positive_class_index": class_list.index(1),
            "churn_probability": probability,
            "customer": record,
        }
        reference_path = args.output_dir / "reference_prediction.json"
        reference_path.write_text(json.dumps(reference, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {reference_path.as_posix()}")
        print(f"reference_churn_probability={probability:.12f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
