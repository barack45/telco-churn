"""Saving the whole fitted pipeline keeps its predictions."""

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd

from telco_churn.parsing import parse_model_frame
from telco_churn.pipeline import feature_columns
from telco_churn.prediction import load_pipeline


def test_reload_preserves_predictions(tmp_path, fitted_pipeline, sample_features: pd.DataFrame):
    """joblib round-trip agrees on labels and probabilities without refitting."""
    features = parse_model_frame(sample_features, feature_columns(fitted_pipeline))
    before_labels = fitted_pipeline.predict(features)
    before_probabilities = fitted_pipeline.predict_proba(features)

    artifact = tmp_path / "pipeline.joblib"
    joblib.dump(fitted_pipeline, artifact)
    loaded = load_pipeline(artifact)
    after_labels = loaded.predict(features)
    after_probabilities = loaded.predict_proba(features)

    assert list(before_labels) == list(after_labels)
    np.testing.assert_allclose(before_probabilities, after_probabilities, atol=1e-6)
