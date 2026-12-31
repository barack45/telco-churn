# Serving image for the numbered Telco churn pipeline.
# Base: python:3.12-slim. uv: 0.13.12. The image copies a local serving bundle;
# it does not download a model and it does not contact MLflow.

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
COPY --from=ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb /uv /uvx /bin/

WORKDIR /app

ARG TELCO_APP_VERSION=v1

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_SYSTEM_CERTS=1 \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    TELCO_SERVING_DIR=/app/artifacts/serving \
    TELCO_APP_VERSION=${TELCO_APP_VERSION} \
    PATH="/app/.venv/bin:$PATH"

# Optional local roots for networks that intercept TLS. The directory always
# exists; extra .crt files are copied only when a build needs them.
COPY certs/ /tmp/extra-certs/
RUN sh -c 'for cert in /tmp/extra-certs/*.crt; do [ -f "$cert" ] && cat "$cert" >> /etc/ssl/certs/ca-certificates.crt; done' \
    && rm -rf /tmp/extra-certs

COPY pyproject.toml uv.lock README.md uv.toml .python-version ./
COPY src ./src
RUN uv sync --locked --no-dev

COPY artifacts/serving/pipeline.joblib artifacts/serving/model_info.json ./artifacts/serving/

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "telco_churn.api:app", "--host", "0.0.0.0", "--port", "8000"]
