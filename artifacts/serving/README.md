# Serving bundle

These files are produced locally. They are not committed.

1. Start the TP03 MLflow server.
2. From the repository root, run `uv run python scripts/export_serving.py`.
3. Confirm that `pipeline.joblib`, `model_info.json`, and `reference_prediction.json` appear in this directory.

The export resolves the `candidate` alias to a numbered version, then loads `models:/telco-churn/<version>`. The API and the Docker image read only these local files.
