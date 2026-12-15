"""Turn raw snapshot columns into the documented model inputs.

Parsing is stateless. It does not learn a median, a mode, or an encoder.
The same function runs before training and before inference. The original CSV
is never written.
"""

from __future__ import annotations

import pandas as pd

POSITIVE_LABEL = "Yes"
NEGATIVE_LABEL = "No"


class FeatureSchemaError(ValueError):
    """A prediction batch does not contain a required column."""


def encode_target(series: pd.Series) -> pd.Series:
    """Map Churn labels to 0 and 1. Yes is the positive class."""
    mapping = {NEGATIVE_LABEL: 0, POSITIVE_LABEL: 1}
    labels = set(series.dropna().astype(str).unique())
    unknown = sorted(labels - set(mapping))
    if unknown or bool(series.isna().any()):
        raise ValueError(
            "Churn must contain only Yes and No. "
            f"Unexpected values: {unknown or ['<missing>']}"
        )
    return series.map(mapping).astype(int)


def parse_model_frame(frame: pd.DataFrame, feature_columns: list[str]) -> pd.DataFrame:
    """Return a copy with the model columns in the documented types.

    Whitespace-only TotalCharges become missing. Any other non-numeric token
    in a numeric column raises, so malformed text is not silently imputed.
    """
    missing = [column for column in feature_columns if column not in frame.columns]
    if missing:
        raise FeatureSchemaError(
            "Missing required feature(s): " + ", ".join(missing) + "."
        )
    parsed = frame.loc[:, list(feature_columns)].copy()
    for column in feature_columns:
        if column in {"tenure", "MonthlyCharges", "TotalCharges"}:
            parsed[column] = _parse_numeric(
                parsed[column],
                column,
                blank_is_missing=(column == "TotalCharges"),
            )
    return parsed


def _parse_numeric(series: pd.Series, column: str, blank_is_missing: bool) -> pd.Series:
    as_string = series.astype("string")
    if blank_is_missing:
        blank = as_string.str.strip().eq("").fillna(False)
        as_string = as_string.mask(blank, pd.NA)
    try:
        values = pd.to_numeric(as_string, errors="raise")
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{column} contains a non-numeric value that is not blank. "
            "Whitespace-only TotalCharges become missing. Other text is rejected."
        ) from exc
    # sklearn's imputer expects numpy NaN, not pandas' pd.NA.
    return values.astype("float64")
