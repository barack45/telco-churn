"""Read the Telco snapshot and describe it without changing any rows.

The original CSV stays untouched. Nothing here imputes values, drops records,
splits the table, or trains a model.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

CUSTOMER_ID_COLUMN = "customerID"
TARGET_COLUMN = "Churn"
UPSTREAM_REPOSITORY = "https://github.com/IBM/telco-customer-churn-on-icp4d"
UPSTREAM_COMMIT = "1fd6fd70906479be1712e64cfc0ea89f58466629"
UPSTREAM_PATH = "data/Telco-Customer-Churn.csv"
UPSTREAM_URL = (
    "https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/"
    f"{UPSTREAM_COMMIT}/{UPSTREAM_PATH}"
)
# SHA-256 of the commit-pinned CSV named above. A matching hash means the
# local bytes are that snapshot, not that every business label is correct.
EXPECTED_SHA256 = "16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91"
DEFAULT_SOURCE = Path("data/raw/telco.csv")
DEFAULT_REPORT = Path("reports/data_overview.json")


def sha256_file(path: Path) -> str:
    """Return the lowercase SHA-256 hex digest of a file's exact bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def whitespace_blank_mask(series: pd.Series) -> pd.Series:
    """Mark empty or whitespace-only cells.

    Pandas missing values stay unmarked. ``isna()`` and this mask answer
    different questions: a string of spaces is blank, and it is not NA.
    """
    as_string = series.astype("string")
    return as_string.str.strip().eq("").fillna(False)


def read_snapshot(source: Path) -> pd.DataFrame:
    """Load the CSV with pandas' default parsing. The file is not modified."""
    return pd.read_csv(source)


def read_raw_text(source: Path) -> pd.DataFrame:
    """Load every field as text, including cells that default parsing calls NA."""
    return pd.read_csv(source, dtype="string", keep_default_na=False)


def _column_counts(frame: pd.DataFrame, counter) -> dict[str, int]:
    return {str(column): int(counter(frame[column])) for column in frame.columns}


def _observations(
    frame: pd.DataFrame,
    missing: dict[str, int],
    whitespace: dict[str, int],
) -> list[str]:
    notes: list[str] = []
    for column in frame.columns:
        name = str(column)
        if whitespace[name] and missing[name] == 0:
            sentence = (
                f"{name} has {whitespace[name]} empty or whitespace-only value(s) "
                f"and was read as {frame[column].dtype}. pandas isna() does not count "
                "those cells, because a blank string is not a missing value."
            )
            if "charge" in name.lower() and not pd.api.types.is_numeric_dtype(frame[column]):
                sentence += " A charge column stays text when any cell is non-numeric."
            notes.append(sentence)
    if "tenure" in frame.columns and "TotalCharges" in frame.columns:
        blank_charges = whitespace_blank_mask(frame["TotalCharges"])
        if int(blank_charges.sum()) and bool((frame.loc[blank_charges, "tenure"] == 0).all()):
            notes.append(
                f"All {int(blank_charges.sum())} whitespace TotalCharges rows have tenure 0. "
                "They are customers with no bill yet, which is different from a charge "
                "that was lost at random."
            )
    if not notes:
        notes.append(
            "On this file, empty or whitespace-only cells and pandas missing values "
            "describe the same rows."
        )
    return notes


def inspect_dataframe(frame: pd.DataFrame, raw_text: pd.DataFrame) -> dict[str, Any]:
    """Summarise dimensions, the target, identifiers, blanks, and dtypes."""
    missing_columns = [
        name for name in (CUSTOMER_ID_COLUMN, TARGET_COLUMN) if name not in frame.columns
    ]
    if missing_columns:
        joined = ", ".join(missing_columns)
        raise ValueError(f"Snapshot is missing required column(s): {joined}")

    n_rows, n_columns = frame.shape
    missing = _column_counts(frame, lambda series: series.isna().sum())
    whitespace = _column_counts(frame, lambda series: whitespace_blank_mask(series).sum())
    raw_blanks = _column_counts(raw_text, lambda series: series.str.strip().eq("").sum())
    target_counts = frame[TARGET_COLUMN].value_counts(dropna=False)
    counts = {str(label): int(count) for label, count in target_counts.items()}
    proportions = {
        label: round(count / n_rows, 6) if n_rows else 0.0 for label, count in counts.items()
    }
    majority_label = max(counts, key=counts.get) if counts else None
    return {
        "n_rows": int(n_rows),
        "n_columns": int(n_columns),
        "columns": [
            {"name": str(name), "dtype": str(dtype)} for name, dtype in frame.dtypes.items()
        ],
        "target": {
            "column": TARGET_COLUMN,
            "counts": counts,
            "proportions": proportions,
            "majority_class": majority_label,
            "majority_proportion": proportions.get(majority_label) if majority_label else None,
        },
        "duplicate_customer_id_count": int(frame[CUSTOMER_ID_COLUMN].duplicated().sum()),
        "duplicate_customer_id_definition": (
            "Number of rows whose customerID already appeared on an earlier row. "
            "Zero means every customerID is unique."
        ),
        "n_unique_customer_ids": int(frame[CUSTOMER_ID_COLUMN].nunique(dropna=False)),
        "missing_value_counts": missing,
        "whitespace_only_counts": whitespace,
        "blank_in_raw_text_counts": raw_blanks,
        "check_definitions": {
            "missing_value_counts": "pandas isna() after the default read_csv.",
            "whitespace_only_counts": (
                "astype('string'), strip, then equals empty, on the default read. "
                "Missing values are not counted."
            ),
            "blank_in_raw_text_counts": (
                "Empty or whitespace-only cells when every field is kept as text "
                "and default NA conversion is disabled."
            ),
        },
        "observations": _observations(frame, missing, whitespace),
    }


def environment_info() -> dict[str, str]:
    """Record the interpreter and library versions needed to read the report."""
    return {
        "python_version": platform.python_version(),
        "python": sys.version,
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "pandas": importlib.metadata.version("pandas"),
        "numpy": importlib.metadata.version("numpy"),
        "telco_churn": importlib.metadata.version("telco-churn"),
    }


def _relative_path(source: Path) -> str | None:
    try:
        return source.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return None


def build_report(source: Path) -> dict[str, Any]:
    """Build the machine-readable inspection report for one CSV."""
    source = source.resolve()
    frame = read_snapshot(source)
    raw_text = read_raw_text(source)
    digest = sha256_file(source)
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inspection_command": "uv run python scripts/inspect_data.py",
        "source": {
            "relative_path": _relative_path(source),
            "filename": source.name,
            "size_bytes": source.stat().st_size,
            "sha256": digest,
            "matches_pinned_snapshot": digest == EXPECTED_SHA256,
            "upstream_repository": UPSTREAM_REPOSITORY,
            "upstream_commit": UPSTREAM_COMMIT,
            "upstream_path": UPSTREAM_PATH,
            "upstream_url": UPSTREAM_URL,
            "pinned_sha256": EXPECTED_SHA256,
        },
        "environment": environment_info(),
        "dataset": inspect_dataframe(frame, raw_text),
    }


def write_report(report: dict[str, Any], destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return destination


def download_pinned_source(destination: Path) -> Path:
    """Save the commit-pinned CSV, or keep a file that already has its hash."""
    if not destination.is_absolute():
        destination = Path.cwd() / destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and sha256_file(destination) == EXPECTED_SHA256:
        return destination

    partial = destination.with_name(destination.name + ".partial")
    request = urllib.request.Request(UPSTREAM_URL, headers={"User-Agent": "telco-churn-fetch"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            partial.write_bytes(response.read())
        digest = sha256_file(partial)
        if digest != EXPECTED_SHA256:
            raise ValueError(
                f"Refusing to keep the download. SHA-256 was {digest}, expected {EXPECTED_SHA256}."
            )
        partial.replace(destination)
    except Exception:
        partial.unlink(missing_ok=True)
        raise
    return destination


def comparison_summary(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Compare the parts of two reports that a recreated environment should repeat.

    Timestamps and the operating-system string are kept for context. They are
    not required to match on another machine.
    """

    def comparable(report: dict[str, Any]) -> dict[str, Any]:
        environment = report["environment"]
        return {
            "source": {
                "sha256": report["source"]["sha256"],
                "size_bytes": report["source"]["size_bytes"],
                "matches_pinned_snapshot": report["source"]["matches_pinned_snapshot"],
            },
            "environment": {
                "python_version": environment["python_version"],
                "python": environment["python"],
                "pandas": environment["pandas"],
                "numpy": environment["numpy"],
                "telco_churn": environment["telco_churn"],
            },
            "dataset": report["dataset"],
        }

    before_key = comparable(before)
    after_key = comparable(after)
    notes = []
    if before_key == after_key:
        notes.append(
            "Source hash, table statistics, Python version, and pandas/numpy "
            "selections match after the environment was recreated from uv.lock."
        )
    else:
        notes.append(
            "A compared field differs. The lockfile was not enough to repeat "
            "the inspection; inspect both reports before continuing."
        )
    if before.get("generated_at") != after.get("generated_at"):
        notes.append("generated_at is run-specific and is not part of the comparison.")
    before_platform = before["environment"].get("platform")
    after_platform = after["environment"].get("platform")
    if before_platform == after_platform:
        notes.append(
            "platform matches because both runs used the same machine. "
            "Another computer can differ here while the data and package versions stay the same."
        )
    else:
        notes.append(
            "platform differs. That does not by itself mean the snapshot or the lock changed."
        )
    return {
        "data_and_dependency_match": before_key == after_key,
        "compared_before": before_key,
        "compared_after": after_key,
        "not_required_to_match": {
            "before_platform": before_platform,
            "after_platform": after_platform,
        },
        "notes": notes,
    }


def _resolve_from_cwd(path: Path) -> Path:
    path = path.expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path


def main(argv: list[str] | None = None) -> int:
    """Inspect the snapshot and write ``reports/data_overview.json`` by default."""
    parser = argparse.ArgumentParser(
        description="Inspect the Telco churn snapshot and write a JSON report."
    )
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    parser.add_argument(
        "--expect-sha256",
        default=EXPECTED_SHA256,
        help="Required SHA-256 of the source bytes. Pass an empty string to skip the check.",
    )
    args = parser.parse_args(argv)
    source = _resolve_from_cwd(args.source)
    output = _resolve_from_cwd(args.output)
    if not source.is_file():
        print(
            f"Source CSV not found: {source}. Run `uv run python scripts/fetch_data.py` "
            "from the repository root, or see references/data_source.md.",
            file=sys.stderr,
        )
        return 1
    if output.resolve() == source.resolve():
        print("Refusing to overwrite the source CSV with the report.", file=sys.stderr)
        return 1

    digest = sha256_file(source)
    expected = args.expect_sha256.strip().lower()
    if expected and digest != expected:
        print(
            f"SHA-256 mismatch for {source.name}:\n  actual   {digest}\n  expected {expected}",
            file=sys.stderr,
        )
        return 1

    report = build_report(source)
    write_report(report, output)
    dataset = report["dataset"]
    print(f"Wrote {output.as_posix()}")
    print(f"rows={dataset['n_rows']} columns={dataset['n_columns']}")
    print(f"sha256={digest}")
    print(f"target={dataset['target']['counts']}")
    print(f"duplicate_customer_id_count={dataset['duplicate_customer_id_count']}")
    blank_columns = {
        name: count for name, count in dataset["whitespace_only_counts"].items() if count
    }
    print(f"whitespace_only={blank_columns or 0}")
    return 0


def fetch_main(argv: list[str] | None = None) -> int:
    """Download the pinned CSV into ``data/raw/telco.csv`` when needed."""
    parser = argparse.ArgumentParser(
        description="Download the commit-pinned Telco CSV and verify its SHA-256."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_SOURCE)
    args = parser.parse_args(argv)
    try:
        path = download_pinned_source(args.output)
    except (OSError, urllib.error.URLError, ValueError) as exc:
        print(exc, file=sys.stderr)
        print(
            "If Python cannot reach GitHub, download the URL in references/data_source.md "
            "to data/raw/telco.csv and run the inspection. The hash check still applies.",
            file=sys.stderr,
        )
        return 1
    print(f"Source ready: {path.resolve().as_posix()}")
    print(f"sha256={sha256_file(path)}")
    return 0
