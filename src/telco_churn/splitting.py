"""Create one stratified 60/20/20 allocation and keep it for the whole exercise."""

from __future__ import annotations

import pandas as pd
from sklearn.model_selection import train_test_split


def split_snapshot(
    frame: pd.DataFrame,
    target_column: str,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Hold out 40%, then split that half into validation and test.

    Both cuts are stratified on the churn label. The returned frames still
    contain customerID. Callers remove it before fitting.
    """
    train_df, remaining_df = train_test_split(
        frame,
        test_size=0.4,
        stratify=frame[target_column],
        random_state=seed,
    )
    valid_df, test_df = train_test_split(
        remaining_df,
        test_size=0.5,
        stratify=remaining_df[target_column],
        random_state=seed,
    )
    assert_disjoint_ids(
        {"train": train_df, "validation": valid_df, "test": test_df},
        "customerID",
    )
    return train_df, valid_df, test_df


def assert_disjoint_ids(splits: dict[str, pd.DataFrame], id_column: str) -> None:
    """Raise if a customer appears in more than one split."""
    seen: dict[str, str] = {}
    for name, frame in splits.items():
        identifiers = frame[id_column].astype(str)
        if int(identifiers.duplicated().sum()):
            raise ValueError(f"{name} contains duplicate {id_column} values.")
        for identifier in identifiers:
            previous = seen.get(identifier)
            if previous is not None:
                raise ValueError(
                    f"{id_column} {identifier} is in both {previous} and {name}."
                )
            seen[identifier] = name
