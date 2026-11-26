"""
Phase 9C Final Verification Tests (AUD-11):
Verifies FastAPI lifespan initialization & shutdown logging and sanitized global
exception handling in production (no stack traces, paths, secrets, or tokens leaked).
"""
from __future__ import annotations

import hashlib
import logging

from fastapi.testclient import TestClient

from app.config import CSV_PRIORITIZATION, MODEL_PATH
from app.main import create_app

EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def test_aud11_lifespan_startup_shutdown_and_sanitized_exception_handler(monkeypatch, caplog):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("RETENTIONPILOT_SECRET_KEY", "prod-9c-ultra-secure-random-signing-secret-2026-xyz!")
    monkeypatch.delenv("CORS_ALLOW_ORIGINS", raising=False)
    monkeypatch.delenv("ENABLE_API_DOCS", raising=False)

    prod_app = create_app()

    @prod_app.get("/api/_test-internal-error")
    def _boom():
        raise RuntimeError(
            "Sensitive failure: /app/backend/data/imports.duckdb token=Bearer secret123"
        )

    with caplog.at_level(logging.INFO):
        with TestClient(prod_app, raise_server_exceptions=False) as client:
            assert client.get("/api/health").status_code == 200
            err_res = client.get("/api/_test-internal-error")
            assert err_res.status_code == 500
            payload = err_res.json()
            assert "error_id" in payload
            assert "An unexpected internal server error occurred" in payload["detail"]

            # Never expose stack traces, DB paths, tokens, or raw exception details
            body_text = err_res.text
            for forbidden in ("RuntimeError", "Traceback", "imports.duckdb", "secret123", "Sensitive failure"):
                assert forbidden not in body_text

            # Security headers still attached on error responses
            assert err_res.headers.get("x-content-type-options") == "nosniff"
            assert err_res.headers.get("x-frame-options") == "DENY"

    # Server-side logs captured detailed exception & startup/shutdown messages cleanly
    assert "Initializing Read-Only Data Repository & Model Pipeline" in caplog.text
    assert "Shutting down RetentionPilot AI API cleanly" in caplog.text
    assert "Unhandled internal exception" in caplog.text
    assert "Sensitive failure" in caplog.text


def test_phase9c_model_and_canonical_dataset_preserved():
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
    with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
        assert sum(1 for _ in fh) - 1 == 1918
