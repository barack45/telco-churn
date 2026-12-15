"""Behavior checks for snapshot inspection. They do not train a model."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from telco_churn.dataset import (
    EXPECTED_SHA256,
    build_report,
    comparison_summary,
    main,
    sha256_file,
    whitespace_blank_mask,
)

PINNED_SOURCE = Path("data/raw/telco.csv")


def test_whitespace_blank_is_not_the_same_as_missing() -> None:
    charges = pd.Series(["19.70", "  ", "", None])
    assert whitespace_blank_mask(charges).tolist() == [False, True, True, False]
    assert int(charges.isna().sum()) == 1


def test_same_filename_can_have_a_different_hash(tmp_path: Path) -> None:
    first = tmp_path / "telco.csv"
    second = tmp_path / "telco.csv"
    first.write_bytes(b"customerID,Churn\n1,No\n")
    first_hash = sha256_file(first)
    second.write_bytes(b"customerID,Churn\n1,Yes\n")
    assert sha256_file(second) != first_hash


def test_main_writes_a_report_and_keeps_the_source(tmp_path: Path) -> None:
    source = tmp_path / "tiny.csv"
    source.write_text("customerID,TotalCharges,Churn\nA, ,No\nA,10,Yes\n", encoding="utf-8")
    output = tmp_path / "reports" / "overview.json"
    code = main(
        [
            "--source",
            str(source),
            "--output",
            str(output),
            "--expect-sha256",
            sha256_file(source),
        ]
    )
    assert code == 0
    assert source.read_text(encoding="utf-8").count("\n") == 3
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["dataset"]["n_rows"] == 2
    assert report["dataset"]["duplicate_customer_id_count"] == 1
    assert report["dataset"]["whitespace_only_counts"]["TotalCharges"] == 1
    assert report["dataset"]["missing_value_counts"]["TotalCharges"] == 0
    assert report["source"]["sha256"] == sha256_file(source)


def test_main_rejects_a_different_file(tmp_path: Path) -> None:
    source = tmp_path / "telco.csv"
    source.write_text("customerID,Churn\nA,No\n", encoding="utf-8")
    code = main(
        [
            "--source",
            str(source),
            "--output",
            str(tmp_path / "report.json"),
            "--expect-sha256",
            "0" * 64,
        ]
    )
    assert code == 1
    assert not (tmp_path / "report.json").exists()


def test_comparison_ignores_platform_and_requires_the_same_hash() -> None:
    report = {
        "source": {"sha256": "abc", "size_bytes": 3, "matches_pinned_snapshot": True},
        "environment": {
            "python_version": "3.12.16",
            "python": "3.12.16",
            "pandas": "3.1.2",
            "numpy": "2.5.5",
            "telco_churn": "0.1.0",
            "platform": "machine-a",
        },
        "dataset": {"n_rows": 1},
    }
    other = json.loads(json.dumps(report))
    other["environment"]["platform"] = "machine-b"
    summary = comparison_summary(report, other)
    assert summary["data_and_dependency_match"] is True

    changed = json.loads(json.dumps(report))
    changed["dataset"]["n_rows"] = 2
    assert comparison_summary(report, changed)["data_and_dependency_match"] is False


@pytest.mark.skipif(
    not PINNED_SOURCE.is_file(),
    reason="data/raw/telco.csv is downloaded locally and is not committed",
)
def test_pinned_snapshot_matches_the_known_inspection() -> None:
    assert sha256_file(PINNED_SOURCE) == EXPECTED_SHA256
    report = build_report(PINNED_SOURCE)
    dataset = report["dataset"]
    dtypes = {column["name"]: column["dtype"] for column in dataset["columns"]}
    assert dataset["n_rows"] == 7043
    assert dataset["n_columns"] == 21
    assert dataset["duplicate_customer_id_count"] == 0
    assert dataset["target"]["counts"] == {"No": 5174, "Yes": 1869}
    assert dataset["missing_value_counts"]["TotalCharges"] == 0
    assert dataset["whitespace_only_counts"]["TotalCharges"] == 11
    assert dataset["blank_in_raw_text_counts"]["TotalCharges"] == 11
    assert dtypes["TotalCharges"] == "str"
    assert dtypes["MonthlyCharges"] == "float64"
    assert report["source"]["matches_pinned_snapshot"] is True
