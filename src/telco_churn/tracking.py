"""Send TP02 training records to a local MLflow server.

This module does not choose the model. The selection rule stays in TP02.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import mlflow
import mlflow.sklearn
import pandas as pd
from mlflow import MlflowClient

TRACKING_URI = "http://127.0.0.1:5000"
EXPERIMENT_NAME = "telco-churn-tp03"
REGISTERED_NAME = "telco-churn"
ALIAS = "candidate"


def configure_tracking(uri: str = TRACKING_URI, experiment: str = EXPERIMENT_NAME) -> None:
    """Point the client at the local server and create the experiment if needed."""
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(experiment)


def code_identity() -> dict[str, Any]:
    """Return the current commit and any uncommitted paths."""
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        check=False,
        capture_output=True,
        text=True,
    )
    dirty = status.stdout.strip()
    return {
        "git_commit": commit.stdout.strip() if commit.returncode == 0 else "unknown",
        "git_dirty": bool(dirty),
        "git_status": dirty,
    }


def allocation_fingerprint(identifiers: list[str]) -> str:
    """Hash the ordered customer IDs so two splits of the same CSV can be told apart."""
    payload = "\n".join(identifiers).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _plain_params(estimator) -> dict[str, str | int | float | bool]:
    params: dict[str, str | int | float | bool] = {}
    for key, value in estimator.get_params().items():
        if isinstance(value, (str, int, float, bool)) and value != "deprecated":
            params[key] = value
    return params


def log_candidate(
    *,
    run_name: str,
    model_name: str,
    estimator,
    pipeline,
    x_train: pd.DataFrame,
    y_train: pd.Series,
    x_valid: pd.DataFrame,
    y_valid: pd.Series,
    train_df: pd.DataFrame,
    valid_df: pd.DataFrame,
    threshold: float,
    seed: int,
    data_sha256: str,
    identity: dict[str, Any],
    split_fingerprints: dict[str, str],
    fit_and_score,
    round_metrics,
) -> dict[str, Any]:
    """Fit one candidate inside a run and record how that result was produced."""
    with mlflow.start_run(run_name=run_name) as run:
        hyperparameters = _plain_params(estimator)
        mlflow.log_params(
            {
                "model_type": model_name,
                "random_state": seed,
                "split_seed": seed,
                "threshold": threshold,
                "numeric_imputation": "median",
                "numeric_scaling": "standard",
                "categorical_imputation": "most_frequent",
                "categorical_encoding": "one_hot",
                "unknown_category": "ignore",
                **{
                    key: value
                    for key, value in hyperparameters.items()
                    if key not in {"random_state"}
                },
            }
        )
        mlflow.set_tags(
            {
                "git_commit": identity["git_commit"],
                "git_dirty": str(identity["git_dirty"]).lower(),
                "data_sha256": data_sha256,
            }
        )
        mlflow.log_input(
            mlflow.data.from_pandas(train_df, name="telco_train", targets="Churn"),
            context="training",
        )
        mlflow.log_input(
            mlflow.data.from_pandas(valid_df, name="telco_validation", targets="Churn"),
            context="validation",
        )
        metrics = fit_and_score(pipeline, x_train, y_train, x_valid, y_valid, threshold)
        rounded = round_metrics(metrics)
        mlflow.log_metrics(
            {
                "val_average_precision": rounded["average_precision"],
                "val_precision": rounded["precision"],
                "val_recall": rounded["recall"],
                "val_f1": rounded["f1"],
            }
        )
        matrix_path = Path("reports") / "tp03" / f"{run_name}-confusion.json"
        matrix_path.parent.mkdir(parents=True, exist_ok=True)
        matrix_path.write_text(
            json.dumps(rounded["confusion_matrix"], indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        mlflow.log_artifact(str(matrix_path))
        provenance = {
            "model_type": model_name,
            "parameters": hyperparameters,
            "threshold": threshold,
            "positive_class": {"label": "Yes", "code": 1},
            "feature_columns": list(x_train.columns),
            "customer_id_excluded": True,
            "target_excluded_from_features": True,
            "data_sha256": data_sha256,
            "git_commit": identity["git_commit"],
            "git_dirty": identity["git_dirty"],
            "git_status": identity["git_status"],
            "split_customer_id_sha256": split_fingerprints,
            "score_api": "predict_proba column for class 1",
            "class_metrics_threshold": threshold,
            "selection_metric": "average_precision",
            "test_set_used": False,
        }
        mlflow.log_dict(provenance, "provenance.json")
        model_info = mlflow.sklearn.log_model(
            sk_model=pipeline,
            name="churn_pipeline",
            input_example=x_train.head(3),
            serialization_format="cloudpickle",
        )
        row = {
            "model": model_name,
            "run_name": run_name,
            "run_id": run.info.run_id,
            "model_uri": model_info.model_uri,
            "learned": model_name != "majority_baseline",
            "parameters": hyperparameters,
            **rounded,
        }
        return {
            "row": row,
            "pipeline": pipeline,
            "run_id": run.info.run_id,
            "model_uri": model_info.model_uri,
        }


def register_selected(model_uri: str) -> dict[str, str]:
    """Register the already logged pipeline and point the candidate alias at it."""
    registered = mlflow.register_model(model_uri, REGISTERED_NAME)
    client = MlflowClient()
    client.set_registered_model_alias(REGISTERED_NAME, ALIAS, registered.version)
    return {
        "registered_name": REGISTERED_NAME,
        "version": str(registered.version),
        "alias": ALIAS,
        "model_uri": model_uri,
        "alias_uri": f"models:/{REGISTERED_NAME}@{ALIAS}",
    }
