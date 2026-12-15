"""Download the pinned Telco CSV when the local file is missing or different.

Run this from the repository root:

    uv run python scripts/fetch_data.py
"""

from telco_churn.dataset import fetch_main

if __name__ == "__main__":
    raise SystemExit(fetch_main())
