"""Thin command that inspects the Telco snapshot.

Run this from the repository root:

    uv run python scripts/inspect_data.py
"""

from telco_churn.dataset import main

if __name__ == "__main__":
    raise SystemExit(main())
