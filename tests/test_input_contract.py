"""The prediction boundary keeps the documented input contract."""

from __future__ import annotations

import pandas as pd
import pytest

from telco_churn.parsing import FeatureSchemaError
from telco_churn.prediction import score_frame


def test_missing_required_feature_is_rejected(fitted_pipeline, sample_features: pd.DataFrame):
    """A batch without Contract is rejected before a prediction is invented."""
    broken = sample_features.drop(columns=["Contract"])

    with pytest.raises(FeatureSchemaError, match="Missing required feature"):
        score_frame(fitted_pipeline, broken)


def test_missing_charge_and_unknown_category_still_score(
    fitted_pipeline, sample_features: pd.DataFrame
):
    """A missing TotalCharges and a new contract stay predictable.

    The new contract must be absent from the fixture. A successful score does
    not mean that score is accurate for a category the model never saw.
    """
    batch = sample_features.copy()
    assert "Lifetime" not in set(sample_features["Contract"])
    batch.loc[0, "Contract"] = "Lifetime"
    batch.loc[0, "TotalCharges"] = float("nan")

    scored = score_frame(fitted_pipeline, batch)

    assert len(scored) == len(batch)
    assert set(scored["churn_prediction"]).issubset({0, 1})
    assert scored["churn_score"].between(0.0, 1.0).all()
