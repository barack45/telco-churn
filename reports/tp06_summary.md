# TP06 — FastAPI and Docker serving

The served model is the TP03 forest registered as `telco-churn` version `1`. The `candidate` alias was resolved to that numbered version before export. The source run is `c885795e958248c9acee167d1f087bbf`. The logged model URI is `models:/m-09d1e1aa1bc54ea8a3314be35e565f4c`.

The serving bundle was produced with:

```sh
uv run python scripts/export_serving.py
```

That script loads `models:/telco-churn/1` from `http://127.0.0.1:5000` and writes `artifacts/serving/pipeline.joblib` and `artifacts/serving/model_info.json`. Those binaries stay out of Git. The API and the image read only the local files. They do not contact MLflow and they do not fit a model.

`classes_` is `[0, 1]`. Class `1` is at index `1`. The reference score uses that index.

## Request

The same synthetic customer was used for the direct pipeline, the local API, and the container:

```json
{
  "tenure": 12,
  "MonthlyCharges": 69.9,
  "TotalCharges": 820.0,
  "Contract": "Month-to-month",
  "InternetService": "Fiber optic",
  "PaymentMethod": "Electronic check"
}
```

## Consistency

Tolerance: absolute difference at most `1e-6`.

| Source | Model version | Class-1 probability |
|---|---|---:|
| Direct fitted pipeline | 1 | 0.5628028290651239 |
| Local API `POST /predict` | 1 | 0.5628028290651239 |
| Container API `POST /predict` | 1 | 0.5628028290651239 |

The three values are identical. The absolute difference is 0.

Local and container `GET /health` both returned `{"status":"ok","model_version":"1"}`.

A copy of the request without `Contract` returned HTTP 422 and `Field required` for `body.Contract`, both locally and in the container.

A healthy process or an HTTP 200 response only shows that something answered. The version in the response, the numbered export, and the agreement with the direct pipeline are what show that the packaged model is the selected one.

## Image

| Item | Value |
|---|---|
| Dockerfile | `Dockerfile` |
| Ignore file | `.dockerignore` |
| Base image | `python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76` |
| uv image | `ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb` |
| Python in the image | 3.12.16 |
| Tag | `telco-churn-api:v1` |
| Local image ID | `sha256:df4105b855f9073b940acf88b3c2c863e6682f9bc7e08a81bb8425f081864b1f` |

```sh
docker build -t telco-churn-api:v1 .
docker run --rm --name telco-tp06 -p 127.0.0.1:8001:8000 telco-churn-api:v1
```

The container had no bind mounts. `pipeline.joblib` and `model_info.json` were present under `/app/artifacts/serving`. After the MLflow server on port 5000 was stopped, the container still returned version `1` and the same probability.

Uvicorn binds to `0.0.0.0` inside the container so the process accepts connections forwarded by Docker. Publishing `127.0.0.1:8001:8000` keeps that port on the host loopback.

The first image build failed with `UnknownIssuer` because this network intercepts TLS and the Linux image does not see the Windows certificate store. The rebuild trusted a local CA bundle that is not committed. Certificate verification stayed enabled.

## Checks kept from TP05

Local `ruff check`, `ruff format --check`, and `pytest` passed after the serving code was added: 20 tests passed. The new API tests use the synthetic fixture pipeline. They do not need the Telco CSV, the serving joblib, or MLflow. The GitHub workflow is unchanged and still does not start MLflow.

## Solo work

I completed this exercise alone. The handover is my own verification, not a classmate's review.
