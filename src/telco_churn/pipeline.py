"""Build an unfitted preprocessing-plus-classifier pipeline.

`build_pipeline` does not read a file and does not call fit. Fitting changes
the returned object; each candidate needs its own call.
"""

from __future__ import annotations

from sklearn.base import ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def build_pipeline(
    classifier: ClassifierMixin,
    numeric_features: list[str],
    categorical_features: list[str],
) -> Pipeline:
    """Return a new unfitted pipeline for the six documented features.

    Numeric columns: training-fold median, then standard scaling.
    Categorical columns: training-fold most frequent value, then one-hot
    encoding. A category absent from training becomes an all-zero row for
    that variable. That keeps prediction from crashing. It does not make the
    score reliable for a category the model has never seen.
    """
    numeric = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )
    preprocessor = ColumnTransformer(
        [
            ("num", numeric, list(numeric_features)),
            ("cat", categorical, list(categorical_features)),
        ],
        remainder="drop",
    )
    return Pipeline(
        [
            ("preprocessor", preprocessor),
            ("classifier", classifier),
        ]
    )


def feature_columns(pipeline: Pipeline) -> list[str]:
    """List the raw columns the pipeline expects, in transformer order."""
    columns: list[str] = []
    for _name, _transformer, raw_columns in pipeline.named_steps["preprocessor"].transformers:
        columns.extend(str(column) for column in raw_columns)
    return columns


def numeric_imputer_statistics(pipeline: Pipeline):
    """Return the medians learned by the numeric branch."""
    numeric = pipeline.named_steps["preprocessor"].named_transformers_["num"]
    return numeric.named_steps["imputer"].statistics_.copy()
