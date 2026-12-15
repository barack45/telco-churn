# Telco customer churn snapshot

This project inspects one customer snapshot. It is not a dated event history and it is not a randomized retention experiment. Each row is one customer at the moment IBM published the table.

## Where the bytes come from

| Item | Value |
|---|---|
| Upstream repository | https://github.com/IBM/telco-customer-churn-on-icp4d |
| Commit | `1fd6fd70906479be1712e64cfc0ea89f58466629` |
| Path in that commit | `data/Telco-Customer-Churn.csv` |
| Download URL | https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/1fd6fd70906479be1712e64cfc0ea89f58466629/data/Telco-Customer-Churn.csv |
| Local path | `data/raw/telco.csv` |
| Local filename | `telco.csv` (the upstream filename is longer; the hash identifies the bytes) |
| Size | 970,457 bytes |
| SHA-256 | `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91` |

The CSV is not in Git. Two files can share the name `telco.csv` and still contain different bytes. Obtain this one with:

```sh
uv run python scripts/fetch_data.py
```

The script downloads the URL above and keeps the file only when the SHA-256 matches. If the download already has that hash, the script leaves it unchanged.

A matching hash proves the local file is byte-for-byte the pinned snapshot. It does not prove that IBM's labels are the right business definition of churn, or that the columns are safe model inputs.

Do not open the file in Excel and save it again. A spreadsheet save can change separators, quoting, or line endings, and the hash will no longer match.

## How to read the columns

The inspection report lists every field and its pandas dtype. The roles below are the ones later training must respect.

| Role | Columns | Why it matters |
|---|---|---|
| Customer identifier | `customerID` | Identifies a person. It is not a reason they leave. Using it as a feature memorizes IDs. |
| Target | `Churn` (`Yes` / `No`) | The label to predict. It must not be passed in as an ordinary input. |
| Numeric candidates | `tenure`, `MonthlyCharges`, `TotalCharges` | Possible inputs after `TotalCharges` is handled as text. |
| Categorical candidates | `Contract`, `InternetService`, `PaymentMethod`, and the other service fields | Possible inputs. Levels such as `No internet service` are informative categories, not numbers. |

`SeniorCitizen` arrives as an integer 0/1. The remaining service, contract, billing, and demographic fields arrive as text.

## What the inspection found in this snapshot

These figures come from `reports/data_overview.json`. Re-run the inspection rather than editing them by hand.

- 7,043 rows and 21 columns. `customerID` has 7,043 distinct values and 0 duplicate rows.
- `Churn`: 5,174 `No` (proportion 0.734630) and 1,869 `Yes` (proportion 0.265370).
- Default `isna()` finds no missing values in any column.
- `TotalCharges` is read as text. 11 cells contain a single space. All 11 of those rows have `tenure` 0.
- `MonthlyCharges` is numeric. The blank charges are why a column that looks like money can still be a string: one non-numeric token blocks a numeric dtype.

Those 11 rows are kept. Cleaning, imputation, and the train/test split are out of scope for this inspection.
