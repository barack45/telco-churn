"""The serving API scores one customer from a local bundle. It does not train."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pytest
from fastapi.testclient import TestClient

from telco_churn.api import create_app
from telco_churn.serving import score_customer

CUSTOMER = {
    "tenure": 12,
    "MonthlyCharges": 69.9,
    "TotalCharges": 820.0,
    "Contract": "Month-to-month",
    "InternetService": "Fiber optic",
    "PaymentMethod": "Electronic check",
}


@pytest.fixture
def serving_dir(tmp_path: Path, fitted_pipeline) -> Path:
    joblib.dump(fitted_pipeline, tmp_path / "pipeline.joblib")
    (tmp_path / "model_info.json").write_text(
        json.dumps({"model_version": "synthetic-1"}) + "\n",
        encoding="utf-8",
    )
    return tmp_path


def test_health_and_predict_match_the_direct_pipeline(serving_dir: Path, fitted_pipeline):
    expected = score_customer(fitted_pipeline, CUSTOMER)
    with TestClient(create_app(serving_dir)) as client:
        health = client.get("/health")
        prediction = client.post("/predict", json=CUSTOMER)

    assert health.status_code == 200
    assert health.json() == {
        "status": "ok",
        "model_version": "synthetic-1",
        "app_version": "v1",
    }
    assert prediction.status_code == 200
    body = prediction.json()
    assert body["model_version"] == "synthetic-1"
    assert 0.0 <= body["churn_probability"] <= 1.0
    assert abs(body["churn_probability"] - expected) <= 1e-6


def test_missing_contract_returns_422(serving_dir: Path):
    broken = dict(CUSTOMER)
    del broken["Contract"]
    with TestClient(create_app(serving_dir)) as client:
        response = client.post("/predict", json=broken)

    assert response.status_code == 422
    assert response.json()["detail"]


def test_null_total_charges_still_scores(serving_dir: Path, fitted_pipeline):
    record = dict(CUSTOMER)
    record["TotalCharges"] = None
    expected = score_customer(fitted_pipeline, record)
    with TestClient(create_app(serving_dir)) as client:
        response = client.post("/predict", json=record)

    assert response.status_code == 200
    assert abs(response.json()["churn_probability"] - expected) <= 1e-6


def test_missing_artifact_fails_startup(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="Serving artifacts are missing"):
        with TestClient(create_app(tmp_path)):
            pass
