"""Train the churn candidates from the repository root.

    uv run python scripts/train.py
"""

from telco_churn.training import main

if __name__ == "__main__":
    raise SystemExit(main())
