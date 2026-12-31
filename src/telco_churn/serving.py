"""Load the frozen serving bundle and score one customer.

This module never fits a model and never contacts MLflow. The files must
already exist on disk. Load a joblib artifact only when you trust its origin.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from telco_churn.evaluation import positive_scores
from telco_churn.parsing import parse_model_frame
from telco_churn.pipeline import feature_columns
from telco_churn.prediction import load_pipeline

PIPELINE_FILENAME = "pipeline.joblib"
INFO_FILENAME = "model_info.json"
FEATURE_ORDER = [
    "tenure",
    "MonthlyCharges",
    "TotalCharges",
    "Contract",
    "InternetService",
    "PaymentMethod",
]


@dataclass(frozen=True)
class ServingBundle:
    """A fitted pipeline and the numbered version recorded beside it."""

    pipeline: Any
    model_version: str
    info: dict[str, Any]
    serving_dir: Path


def resolve_serving_dir(explicit: Path | None = None) -> Path:
    """Return the directory that holds the serving files.

    The path does not depend on where training was launched. An explicit
    argument wins, then ``TELCO_SERVING_DIR``, then ``artifacts/serving``
    under the current working directory.
    """
    if explicit is not None:
        return Path(explicit)
    configured = os.environ.get("TELCO_SERVING_DIR")
    if configured:
        return Path(configured)
    return Path.cwd() / "artifacts" / "serving"


def load_serving_bundle(serving_dir: Path | None = None) -> ServingBundle:
    """Load the local pipeline and its version manifest. Fail if either is missing."""
    directory = resolve_serving_dir(serving_dir)
    pipeline_path = directory / PIPELINE_FILENAME
    info_path = directory / INFO_FILENAME
    missing = [path.name for path in (pipeline_path, info_path) if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Serving artifacts are missing in "
            f"{directory.as_posix()}: {', '.join(missing)}. "
            "Export the numbered TP03 pipeline before starting the API."
        )
    info = json.loads(info_path.read_text(encoding="utf-8"))
    version = str(info.get("model_version", "")).strip()
    if not version:
        raise ValueError(f"{info_path.as_posix()} does not record model_version.")
    pipeline = load_pipeline(pipeline_path)
    return ServingBundle(
        pipeline=pipeline,
        model_version=version,
        info=info,
        serving_dir=directory,
    )


def customer_frame(record: dict[str, Any]) -> pd.DataFrame:
    """Build a one-row frame with the TP02 columns and numeric dtypes."""
    frame = pd.DataFrame([{column: record[column] for column in FEATURE_ORDER}])
    return parse_model_frame(frame, FEATURE_ORDER)


def score_customer(pipeline: Any, record: dict[str, Any]) -> float:
    """Return the class-1 probability for one customer. The pipeline is not fitted."""
    features = customer_frame(record)
    expected = feature_columns(pipeline)
    if expected != FEATURE_ORDER:
        raise ValueError(
            "The loaded pipeline does not use the six TP02 features in the documented order."
        )
    scores = positive_scores(pipeline, features, positive_class=1)
    return float(scores[0])
