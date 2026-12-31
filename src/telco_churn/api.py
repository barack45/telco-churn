"""Serve the frozen Telco churn pipeline over HTTP.

The process loads local files once at startup. It does not fit a model and
it does not contact MLflow.
"""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field

from telco_churn.serving import load_serving_bundle, resolve_serving_dir, score_customer

logger = logging.getLogger(__name__)


class CustomerRequest(BaseModel):
    """One customer. The six TP02 fields are required. TotalCharges may be null."""

    model_config = ConfigDict(extra="forbid")

    tenure: int = Field(ge=0)
    MonthlyCharges: float = Field(ge=0)
    TotalCharges: float | None = Field(ge=0)
    Contract: str
    InternetService: str
    PaymentMethod: str


class HealthResponse(BaseModel):
    status: str
    model_version: str
    app_version: str


class PredictResponse(BaseModel):
    churn_probability: float
    model_version: str


def create_app(serving_dir: Path | None = None) -> FastAPI:
    """Build the API. The serving directory is resolved when the process starts."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        directory = resolve_serving_dir(serving_dir)
        try:
            bundle = load_serving_bundle(directory)
        except Exception:
            logger.exception("Could not load serving artifacts from %s", directory.as_posix())
            raise
        app.state.bundle = bundle
        logger.info(
            "Loaded model version %s from %s",
            bundle.model_version,
            directory.as_posix(),
        )
        yield

    app = FastAPI(title="Telco churn API", lifespan=lifespan)

    @app.get("/health", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        bundle = request.app.state.bundle
        return HealthResponse(
            status="ok",
            model_version=bundle.model_version,
            app_version=os.environ.get("TELCO_APP_VERSION", "v1"),
        )

    @app.post("/predict", response_model=PredictResponse)
    def predict(payload: CustomerRequest, request: Request) -> PredictResponse:
        bundle = request.app.state.bundle
        probability = score_customer(bundle.pipeline, payload.model_dump())
        return PredictResponse(
            churn_probability=probability,
            model_version=bundle.model_version,
        )

    return app


app = create_app()
