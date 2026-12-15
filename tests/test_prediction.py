"""Probability rows follow the classifier contract. They are not a quality score."""

from __future__ import annotations

import numpy as np
import pandas as pd

from telco_churn.evaluation import positive_scores
from telco_churn.parsing import parse_model_frame
from telco_churn.pipeline import feature_columns


def test_probabilities_match_batch_size_and_positive_class(
    fitted_pipeline, sample_features: pd.DataFrame
):
    """Each customer gets one finite probability row, and class 1 is looked up."""
    features = parse_model_frame(sample_features, feature_columns(fitted_pipeline))
    probabilities = fitted_pipeline.predict_proba(features)
    class_list = [int(label) for label in fitted_pipeline.classes_]

    assert probabilities.shape == (len(features), len(class_list))
    assert np.isfinite(probabilities).all()
    assert ((probabilities >= 0.0) & (probabilities <= 1.0)).all()
    np.testing.assert_allclose(probabilities.sum(axis=1), 1.0, atol=1e-6)
    assert 1 in class_list
    positive = probabilities[:, class_list.index(1)]
    np.testing.assert_allclose(positive, positive_scores(fitted_pipeline, features))
