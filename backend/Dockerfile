# RetentionPilot AI — Production Backend Container (AUD-07 / AUD-08)
# Enforces single-worker Uvicorn (workers=1) for DuckDB single-writer safety
# and stores operational state on persistent /data volume (IMPORT_DB_PATH).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    HOST=0.0.0.0 \
    PORT=8000 \
    UVICORN_WORKERS=1 \
    WEB_CONCURRENCY=1 \
    IMPORT_DB_PATH=/data/imports.duckdb

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY customer_churn_clv /app/customer_churn_clv

RUN mkdir -p /data && \
    groupadd --system appgroup && \
    useradd --system --gid appgroup appuser && \
    chown -R appuser:appgroup /app /data

USER appuser

VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/health', timeout=3)" || exit 1

CMD ["python", "backend/run_prod.py"]
