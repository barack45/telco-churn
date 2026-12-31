"""Focused checks for the split, the pipeline, and inference."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from sklearn.exceptions import NotFittedError
from sklearn.linear_model import LogisticRegression
from sklearn.utils.validation import check_is_fitted

from telco_churn.parsing import FeatureSchemaError, parse_model_frame
from telco_churn.pipeline import build_pipeline, numeric_imputer_statistics
from telco_churn.splitting import assert_disjoint_ids, split_snapshot

FEATURES = [
    "tenure",
    "MonthlyCharges",
    "TotalCharges",
    "Contract",
    "InternetService",
    "PaymentMethod",
]
ROOT = Path(__file__).resolve().parents[1]


def _frame(total_charges: list, contracts: list[str] | None = None) -> pd.DataFrame:
    n_rows = len(total_charges)
    contracts = contracts or ["Month-to-month"] * n_rows
    return pd.DataFrame(
        {
            "customerID": [f"C{index}" for index in range(n_rows)],
            "tenure": list(range(n_rows)),
            "MonthlyCharges": [20.0 + index for index in range(n_rows)],
            "TotalCharges": total_charges,
            "Contract": contracts,
            "InternetService": [
                "DSL" if index % 2 == 0 else "Fiber optic" for index in range(n_rows)
            ],
            "PaymentMethod": ["Mailed check"] * n_rows,
            "Churn": ["No" if index % 2 == 0 else "Yes" for index in range(n_rows)],
        }
    )


def test_splits_do_not_share_customer_ids() -> None:
    frame = _frame([float(index) for index in range(40)])
    train_df, valid_df, test_df = split_snapshot(frame, "Churn", seed=42)
    assert_disjoint_ids(
        {"train": train_df, "validation": valid_df, "test": test_df},
        "customerID",
    )
    assert len(train_df) + len(valid_df) + len(test_df) == len(frame)
    assert abs(len(train_df) / len(frame) - 0.6) < 0.1


def test_blank_total_charges_are_missing_and_other_text_is_rejected() -> None:
    blank = _frame([" ", "10.5"])
    parsed = parse_model_frame(blank, FEATURES)
    assert pd.isna(parsed["TotalCharges"].iloc[0])
    assert parsed["TotalCharges"].iloc[1] == pytest.approx(10.5)

    malformed = _frame(["12.5abc", "10.5"])
    with pytest.raises(ValueError, match="non-numeric"):
        parse_model_frame(malformed, FEATURES)


def test_missing_required_feature_fails_visibly() -> None:
    frame = _frame(["10.5"]).drop(columns=["Contract"])
    with pytest.raises(FeatureSchemaError, match="Contract"):
        parse_model_frame(frame, FEATURES)


def test_imputer_learns_the_training_median_and_predict_does_not_change_it() -> None:
    train = _frame([1.0, 3.0, None, 5.0])
    y = [0, 1, 0, 1]
    pipeline = build_pipeline(
        LogisticRegression(max_iter=200),
        ["tenure", "MonthlyCharges", "TotalCharges"],
        ["Contract", "InternetService", "PaymentMethod"],
    )
    with pytest.raises(NotFittedError):
        check_is_fitted(pipeline)
    features = parse_model_frame(train, FEATURES)
    pipeline.fit(features, y)
    learned = numeric_imputer_statistics(pipeline)
    training_median = float(features["TotalCharges"].median())
    full_median = float(pd.concat([features["TotalCharges"], pd.Series([100.0, 100.0])]).median())
    assert learned[2] == pytest.approx(training_median)
    assert learned[2] != pytest.approx(full_median)

    before = learned.copy()
    known = features.iloc[[0]].copy()
    pipeline.predict(known)
    assert numeric_imputer_statistics(pipeline) == pytest.approx(before)

    missing_charge = known.copy()
    missing_charge["TotalCharges"] = " "
    parsed_missing = parse_model_frame(missing_charge, FEATURES)
    assert pd.isna(parsed_missing["TotalCharges"].iloc[0])
    assert len(pipeline.predict(parsed_missing)) == 1

    unseen = known.copy()
    unseen["Contract"] = "Lifetime"
    assert len(pipeline.predict(unseen)) == 1


def test_fresh_process_reload_matches_without_labels(tmp_path: Path) -> None:
    train = _frame([10.0, 20.0, 30.0, 40.0, None, 60.0])
    y = [0, 1, 0, 1, 0, 1]
    pipeline = build_pipeline(
        LogisticRegression(max_iter=200),
        ["tenure", "MonthlyCharges", "TotalCharges"],
        ["Contract", "InternetService", "PaymentMethod"],
    )
    pipeline.fit(parse_model_frame(train, FEATURES), y)
    model_path = tmp_path / "pipeline.joblib"
    import joblib

    joblib.dump(pipeline, model_path)
    batch_path = tmp_path / "batch.csv"
    output_path = tmp_path / "predictions.csv"
    batch = train.drop(columns=["Churn"])
    batch.to_csv(batch_path, index=False)

    from telco_churn.prediction import score_frame

    original = score_frame(pipeline, batch, FEATURES)
    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "predict.py"),
            "--model",
            str(model_path),
            "--input",
            str(batch_path),
            "--output",
            str(output_path),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    loaded = pd.read_csv(output_path)
    assert original["churn_prediction"].tolist() == loaded["churn_prediction"].tolist()
    assert (original["churn_score"] - loaded["churn_score"]).abs().max() <= 1e-6
    assert "fit(" not in (ROOT / "scripts" / "predict.py").read_text(encoding="utf-8")


def test_registered_inference_script_does_not_train() -> None:
    source = (ROOT / "scripts" / "predict_registered.py").read_text(encoding="utf-8")
    assert ".fit(" not in source
