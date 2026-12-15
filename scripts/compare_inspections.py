"""Compare two inspection reports and save the recreation result.

Example, from the repository root:

    uv run python scripts/compare_inspections.py evidence/tp01/inspection_before.json evidence/tp01/inspection_after.json --output evidence/tp01/recreation_comparison.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from telco_churn.dataset import comparison_summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two Telco inspection reports.")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    before = json.loads(args.before.read_text(encoding="utf-8"))
    after = json.loads(args.after.read_text(encoding="utf-8"))
    summary = comparison_summary(before, after)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"data_and_dependency_match={summary['data_and_dependency_match']}")
    print(f"Wrote {args.output.as_posix()}")
    return 0 if summary["data_and_dependency_match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
