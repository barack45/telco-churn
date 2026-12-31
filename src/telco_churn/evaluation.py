"""Validation metrics. Average precision uses scores. The other rates use a threshold."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline


def positive_scores(model: Pipeline, features: pd.DataFrame, positive_class: int = 1) -> np.ndarray:
    """Return the score of the positive class.

    Classifiers in this exercise expose predict_proba. The column is chosen
    from classes_, not assumed to be the last column. These scores are not
    treated as calibrated probabilities.
    """
    if not hasattr(model, "predict_proba"):
        raise TypeError(f"{type(model).__name__} has no predict_proba method.")
    probabilities = model.predict_proba(features)
    class_list = [int(label) for label in model.classes_]
    if positive_class not in class_list:
        raise ValueError(f"Positive class {positive_class} is not in classes_ {class_list}.")
    return np.asarray(probabilities[:, class_list.index(positive_class)], dtype=float)


def evaluate_scores(
    y_true: pd.Series | np.ndarray,
    scores: np.ndarray,
    threshold: float,
    positive_class: int = 1,
) -> dict:
    """Score one frozen model. Class metrics use the fixed threshold."""
    y_values = np.asarray(y_true, dtype=int)
    predicted = (scores >= threshold).astype(int)
    matrix = confusion_matrix(y_values, predicted, labels=[0, positive_class])
    return {
        "threshold": threshold,
        "score_api": "predict_proba",
        "positive_class": positive_class,
        "accuracy": float(accuracy_score(y_values, predicted)),
        "precision": float(
            precision_score(y_values, predicted, pos_label=positive_class, zero_division=0)
        ),
        "recall": float(
            recall_score(y_values, predicted, pos_label=positive_class, zero_division=0)
        ),
        "f1": float(f1_score(y_values, predicted, pos_label=positive_class, zero_division=0)),
        "average_precision": float(average_precision_score(y_values, scores)),
        "confusion_matrix": {
            "labels": [0, positive_class],
            "rows": "true class",
            "columns": "predicted class",
            "label_meaning": {
                "0": "Churn=No",
                "1": "Churn=Yes (positive class)",
            },
            "values": [[int(value) for value in row] for row in matrix.tolist()],
        },
    }


def select_learned_model(rows: list[dict], tolerance: float, simplicity_order: list[str]) -> dict:
    """Apply the rule that was written down before the scores were inspected.

    The highest validation average precision wins. Models within `tolerance`
    of that score are treated as tied, and the simplest tied model is kept.
    The majority baseline is reported elsewhere and cannot be selected.
    """
    learned = [row for row in rows if row["learned"]]
    if not learned:
        raise ValueError("No learned model is available to select.")
    best_score = max(float(row["average_precision"]) for row in learned)
    eligible = [row for row in learned if float(row["average_precision"]) >= best_score - tolerance]
    rank = {name: index for index, name in enumerate(simplicity_order)}
    unknown = [row["model"] for row in eligible if row["model"] not in rank]
    if unknown:
        raise ValueError(f"No simplicity rank for {unknown}.")
    eligible.sort(key=lambda row: rank[row["model"]])
    chosen = eligible[0]
    names = [row["model"] for row in eligible]
    return {
        "selected_model": chosen["model"],
        "selection_metric": "average_precision",
        "best_average_precision": best_score,
        "selected_average_precision": float(chosen["average_precision"]),
        "tie_tolerance": tolerance,
        "candidates_within_tolerance": names,
        "test_set_used": False,
        "reason": (
            f"Selected {chosen['model']} on validation average precision. "
            f"The best learned score is {best_score:.6f}. "
            f"Models within {tolerance} of that score are {names}. "
            "The simplest of them is kept. The test set was not used. "
            "This does not say the six-feature model beat the first two-feature "
            "logistic model by algorithm alone: the inputs also changed."
        ),
    }
