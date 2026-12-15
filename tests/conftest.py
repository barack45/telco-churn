"""Small invented customers for behavior tests.

These fixtures are not the Telco snapshot and not a saved production model.
Tests fit a modest pipeline here so they stay offline and finish in seconds.
"""

from __future__ import annotations

import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression

from telco_churn.pipeline import build_pipeline

NUMERIC_FEATURES = ["tenure", "MonthlyCharges", "TotalCharges"]
CATEGORICAL_FEATURES = ["Contract", "InternetService", "PaymentMethod"]
FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES


@pytest.fixture
def sample_features() -> pd.DataFrame:
    """Sixteen customers, with every training category represented."""
    contracts = ["Month-to-month", "One year", "Two year"]
    internet = ["DSL", "Fiber optic", "No"]
    payments = [
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    ]
    rows = []
    for index in range(16):
        tenure = float(index + 1)
        monthly = 25.0 + index * 4.5
        rows.append(
            {
                "tenure": tenure,
                "MonthlyCharges": monthly,
                "TotalCharges": monthly * tenure,
                "Contract": contracts[index % len(contracts)],
                "InternetService": internet[index % len(internet)],
                "PaymentMethod": payments[index % len(payments)],
            }
        )
    return pd.DataFrame(rows)


@pytest.fixture
def fitted_pipeline(sample_features: pd.DataFrame):
    """Fit the real preprocessing pipeline on the synthetic frame only."""
    target = (sample_features["Contract"] == "Month-to-month").astype(int)
    if target.nunique() < 2:
        raise RuntimeError("The synthetic target must contain both classes.")
    pipeline = build_pipeline(
        LogisticRegression(max_iter=200, random_state=42),
        NUMERIC_FEATURES,
        CATEGORICAL_FEATURES,
    )
    return pipeline.fit(sample_features, target)
