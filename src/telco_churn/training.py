"""Train the first model, compare candidates, and save the selected pipeline.

The test split is stored and then left unused. Candidate choice uses validation
average precision only.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from telco_churn.dataset import EXPECTED_SHA256, read_snapshot, sha256_file
from telco_churn.evaluation import evaluate_scores, positive_scores, select_learned_model
from telco_churn.parsing import encode_target, parse_model_frame
from telco_churn.pipeline import build_pipeline, feature_columns
from telco_churn.prediction import score_frame
from telco_churn.splitting import split_snapshot

DEFAULT_CONFIG = Path("configs/train.json")
DEFAULT_SOURCE = Path("data/raw/telco.csv")


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")


def _round_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    rounded = dict(metrics)
    for key in ("accuracy", "precision", "recall", "f1", "average_precision"):
        rounded[key] = round(float(metrics[key]), 6)
    return rounded


def _fit_and_score(model, x_train, y_train, x_valid, y_valid, threshold: float) -> dict[str, Any]:
    started = time.perf_counter()
    model.fit(x_train, y_train)
    elapsed = time.perf_counter() - started
    scores = positive_scores(model, x_valid)
    metrics = evaluate_scores(y_valid, scores, threshold)
    metrics["fit_seconds"] = round(elapsed, 6)
    return metrics


def _candidate_estimators(seed: int) -> list[tuple[str, Any, bool]]:
    """Name, estimator, and whether the candidate is a learned model.

    The order is not the selection rule. Selection is average precision, with
    the simplicity order stored in the config.
    """
    return [
        ("majority_baseline", DummyClassifier(strategy="most_frequent"), False),
        ("logistic_regression", LogisticRegression(max_iter=1000, random_state=seed), True),
        (
            "decision_tree",
            DecisionTreeClassifier(max_depth=4, random_state=seed),
            True,
        ),
        (
            "random_forest",
            RandomForestClassifier(
                n_estimators=100,
                max_depth=6,
                random_state=seed,
                n_jobs=1,
            ),
            True,
        ),
    ]


def _split_counts(frame: pd.DataFrame, target_column: str) -> dict[str, Any]:
    counts = frame[target_column].value_counts()
    return {
        "n_rows": int(len(frame)),
        "churn_yes": int(counts.get("Yes", 0)),
        "churn_no": int(counts.get("No", 0)),
    }


def _reload_check(
    pipeline,
    batch: pd.DataFrame,
    model_path: Path,
    metadata_path: Path,
    work_dir: Path,
) -> dict[str, Any]:
    """Score the same rows in this process and in a new Python process."""
    original = score_frame(pipeline, batch)
    input_path = work_dir / "reload_batch.csv"
    loaded_path = work_dir / "reload_loaded_predictions.csv"
    input_path.parent.mkdir(parents=True, exist_ok=True)
    batch.to_csv(input_path, index=False)
    command = [
        sys.executable,
        str(Path("scripts") / "predict.py"),
        "--model",
        str(model_path),
        "--metadata",
        str(metadata_path),
        "--input",
        str(input_path),
        "--output",
        str(loaded_path),
    ]
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
    loaded = pd.read_csv(loaded_path)
    class_equal = original["churn_prediction"].tolist() == loaded["churn_prediction"].tolist()
    score_gap = float((original["churn_score"] - loaded["churn_score"]).abs().max())
    return {
        "fresh_process": True,
        "fit_called_in_fresh_process": False,
        "n_rows": int(len(original)),
        "class_predictions_equal": class_equal,
        "max_absolute_score_difference": score_gap,
        "tolerance": 1e-6,
        "within_tolerance": class_equal and score_gap <= 1e-6,
    }


def run_training(
    source: Path,
    config_path: Path,
    model_dir: Path,
    report_dir: Path,
) -> dict[str, Any]:
    """Run the full TP02 workflow from the pinned CSV and the fixed config."""
    config = load_config(config_path)
    digest = sha256_file(source)
    if digest != EXPECTED_SHA256:
        raise ValueError(f"Refusing to train. SHA-256 is {digest}, expected {EXPECTED_SHA256}.")

    frame = read_snapshot(source)
    seed = int(config["seed"])
    target_column = config["target_column"]
    id_column = config["id_column"]
    threshold = float(config["threshold"])
    numeric_features = list(config["numeric_features"])
    categorical_features = list(config["categorical_features"])
    model_features = numeric_features + categorical_features
    first_features = list(config["first_features"])

    train_df, valid_df, test_df = split_snapshot(frame, target_column, seed)
    y_train = encode_target(train_df[target_column])
    y_valid = encode_target(valid_df[target_column])

    first_train = parse_model_frame(train_df, first_features)
    first_valid = parse_model_frame(valid_df, first_features)
    logistic = LogisticRegression(max_iter=1000, random_state=seed)
    baseline = DummyClassifier(strategy="most_frequent")
    first_report = {
        "features": first_features,
        "positive_class": 1,
        "positive_label": "Yes",
        "threshold": threshold,
        "baseline_fitted_on": "training labels only",
        "validation_only": True,
        "logistic_regression": _round_metrics(
            _fit_and_score(logistic, first_train, y_train, first_valid, y_valid, threshold)
        ),
        "majority_baseline": _round_metrics(
            _fit_and_score(baseline, first_train, y_train, first_valid, y_valid, threshold)
        ),
    }
    first_report["reading"] = (
        "The majority baseline predicts the training majority class for every "
        "validation customer. High accuracy can sit next to a positive-class "
        "recall of 0. Only validation rows were scored."
    )
    _write_json(report_dir / "first_model.json", first_report)

    x_train = parse_model_frame(train_df, model_features)
    x_valid = parse_model_frame(valid_df, model_features)
    rows = []
    fitted: dict[str, Any] = {}
    for name, estimator, learned in _candidate_estimators(seed):
        candidate = build_pipeline(estimator, numeric_features, categorical_features)
        metrics = _fit_and_score(candidate, x_train, y_train, x_valid, y_valid, threshold)
        rows.append(
            {
                "model": name,
                "learned": learned,
                "parameters": {
                    key: value
                    for key, value in estimator.get_params().items()
                    if value != "deprecated"
                },
                **_round_metrics(metrics),
            }
        )
        fitted[name] = candidate

    selection = select_learned_model(
        rows,
        tolerance=float(config["selection"]["tie_tolerance"]),
        simplicity_order=list(config["selection"]["simplicity_order"]),
    )
    selected_name = selection["selected_model"]
    selected = fitted[selected_name]
    if feature_columns(selected) != model_features:
        raise RuntimeError("The saved pipeline does not list the six model columns.")

    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "selected_pipeline.joblib"
    metadata_path = model_dir / "training_record.json"
    joblib.dump(selected, model_path)

    record: dict[str, Any] = {
        "source_sha256": digest,
        "config_path": config_path.as_posix(),
        "seed": seed,
        "positive_class": {"label": "Yes", "code": 1},
        "threshold": threshold,
        "test_set_used_for_selection": False,
        "splits": {
            "train": _split_counts(train_df, target_column),
            "validation": _split_counts(valid_df, target_column),
            "test": _split_counts(test_df, target_column),
        },
        "customer_ids": {
            "train": train_df[id_column].astype(str).tolist(),
            "validation": valid_df[id_column].astype(str).tolist(),
            "test": test_df[id_column].astype(str).tolist(),
        },
        "features": {
            "identifier_not_used_as_input": id_column,
            "target_not_used_as_input": target_column,
            "first_model": first_features,
            "model_columns": model_features,
            "numeric": numeric_features,
            "categorical": categorical_features,
        },
        "preprocessing": config["preprocessing"],
        "selection_rule": config["selection"],
        "selection": selection,
        "comparison": rows,
        "first_model": first_report,
        "artifact": model_path.as_posix(),
        "environment": {
            "python_version": platform.python_version(),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "pandas": importlib.metadata.version("pandas"),
            "numpy": importlib.metadata.version("numpy"),
            "scikit_learn": importlib.metadata.version("scikit-learn"),
            "joblib": importlib.metadata.version("joblib"),
        },
    }
    _write_json(metadata_path, record)
    _write_json(
        report_dir / "model_comparison.json",
        {
            "selection_metric": "average_precision",
            "tie_tolerance": config["selection"]["tie_tolerance"],
            "test_set_used": False,
            "rows": rows,
            "selection": selection,
        },
    )

    reload_report = _reload_check(
        selected,
        valid_df.head(25),
        model_path,
        metadata_path,
        report_dir,
    )
    _write_json(report_dir / "reload_check.json", reload_report)
    if not reload_report["within_tolerance"]:
        raise RuntimeError(f"Reloaded predictions differ from the original pipeline: {reload_report}")
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train and compare Telco churn pipelines.")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--model-dir", type=Path, default=Path("models"))
    parser.add_argument("--report-dir", type=Path, default=Path("reports"))
    args = parser.parse_args(argv)
    if not args.source.is_file():
        print(
            f"Source CSV not found: {args.source}. Run uv run python scripts/fetch_data.py.",
            file=sys.stderr,
        )
        return 1
    try:
        record = run_training(args.source, args.config, args.model_dir, args.report_dir)
    except (OSError, ValueError, RuntimeError) as exc:
        print(exc, file=sys.stderr)
        return 1
    chosen = record["selection"]["selected_model"]
    score = record["selection"]["selected_average_precision"]
    print(f"Selected {chosen} with validation average precision {score:.6f}.")
    print("Wrote models/selected_pipeline.joblib")
    print("Wrote reports/model_comparison.json")
    return 0
