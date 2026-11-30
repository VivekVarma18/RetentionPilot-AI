"""
Phase 9B High-Priority Production Hardening Tests.
Covers AUD-05 (CORS), AUD-06 (PDF & bcrypt runtime deps), AUD-07 (DuckDB IMPORT_DB_PATH
persistence & single-worker guard), AUD-08 (production app /docs & /openapi.json disabled),
AUD-09 (IP login rate limiting, security headers/CSP, JWT expiration & RBAC), and preservation.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import create_access_token, validate_security_configuration
from app.config import (
    CSV_PRIORITIZATION,
    MODEL_PATH,
    PROJECT_ROOT,
    get_cors_allow_origins,
    get_import_db_path,
)
from app.import_storage import ImportStorage
from app.main import app, create_app
from app.schemas.reports import ReportExportRequest
from app.security import extract_client_ip, get_login_rate_limiter
from app.services.report_service import ReportService

EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def _prod_env(monkeypatch, origins: str = "https://app.retentionpilot.ai,https://ops.retentionpilot.ai"):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("RETENTIONPILOT_SECRET_KEY", "prod-9b-ultra-secure-random-signing-secret-2026-xyz!")
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", origins)
    monkeypatch.delenv("WEB_CONCURRENCY", raising=False)
    monkeypatch.delenv("UVICORN_WORKERS", raising=False)


def test_aud05_cors_production_origins_and_wildcard_rejected(monkeypatch):
    # Development preserves local Vite/React origins without wildcard '*'
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("CORS_ALLOW_ORIGINS", raising=False)
    dev_origins = get_cors_allow_origins()
    assert "http://localhost:5173" in dev_origins
    assert "http://127.0.0.1:5173" in dev_origins
    assert "*" not in dev_origins

    # Production rejects '*' alongside credentials
    _prod_env(monkeypatch, origins="https://app.retentionpilot.ai,*")
    assert "*" not in get_cors_allow_origins()
    with pytest.raises(RuntimeError, match="CORS_ALLOW_ORIGINS"):
        validate_security_configuration()

    # Valid comma-separated origins enforced in production CORSMiddleware
    _prod_env(monkeypatch, origins="https://app.retentionpilot.ai/, https://ops.retentionpilot.ai")
    validate_security_configuration()
    prod_app = create_app()
    prod_client = TestClient(prod_app)

    ok_get = prod_client.get("/api/health", headers={"Origin": "https://app.retentionpilot.ai"})
    assert ok_get.status_code == 200
    assert ok_get.headers.get("access-control-allow-origin") == "https://app.retentionpilot.ai"
    assert ok_get.headers.get("access-control-allow-credentials") == "true"

    ok_pre = prod_client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://ops.retentionpilot.ai",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert ok_pre.status_code == 200
    assert ok_pre.headers.get("access-control-allow-origin") == "https://ops.retentionpilot.ai"

    bad_get = prod_client.get("/api/health", headers={"Origin": "https://evil-attacker.example"})
    assert bad_get.status_code == 200
    assert bad_get.headers.get("access-control-allow-origin") is None

    bad_pre = prod_client.options(
        "/api/auth/login",
        headers={
            "Origin": "https://evil-attacker.example",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert bad_pre.headers.get("access-control-allow-origin") is None


def test_aud06_requirements_and_pdf_runtime_dependencies():
    import bcrypt  # noqa: F401
    import matplotlib  # noqa: F401
    import PIL  # noqa: F401

    req_text = (PROJECT_ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "matplotlib" in req_text
    assert "pillow" in req_text
    assert "bcrypt" in req_text
    assert "passlib" not in req_text

    # Direct PDF export sanity check (ensures matplotlib + pillow PDF export works)
    pdf_bytes, filename = ReportService.export_report_pdf(ReportExportRequest(report_type="overview"))
    assert filename.endswith(".pdf")
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000


def test_aud07_duckdb_import_db_path_persistence_and_single_worker(monkeypatch, tmp_path):
    custom_db = tmp_path / "persistent_vol" / "imports.duckdb"
    monkeypatch.setenv("IMPORT_DB_PATH", str(custom_db))
    assert get_import_db_path() == custom_db.resolve()

    # Boot 1: initialize schema & persist an audit record
    storage1 = ImportStorage()
    assert Path(storage1.db_path) == custom_db.resolve()
    con1 = storage1.connect()
    try:
        con1.execute(
            """
            INSERT INTO app_settings (setting_key, setting_value, category, updated_at, updated_by)
            VALUES ('persist_probe', 'volume-ok', 'general', CURRENT_TIMESTAMP, 'test')
            """
        )
    finally:
        con1.close()

    # Boot 2: simulated container restart pointing to same IMPORT_DB_PATH
    storage2 = ImportStorage()
    con2 = storage2.connect()
    try:
        row = con2.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'persist_probe'"
        ).fetchone()
        assert row is not None and row[0] == "volume-ok"
    finally:
        con2.close()

    # Production rejects >1 workers to guard single-writer DuckDB lock
    _prod_env(monkeypatch)
    monkeypatch.setenv("UVICORN_WORKERS", "2")
    with pytest.raises(RuntimeError, match="workers"):
        validate_security_configuration()


def test_aud08_production_disables_api_docs_and_openapi(monkeypatch):
    # Dev keeps docs available
    monkeypatch.setenv("APP_ENV", "development")
    dev_client = TestClient(create_app())
    assert dev_client.get("/docs").status_code == 200
    assert dev_client.get("/openapi.json").status_code == 200

    # Production disables /docs, /redoc, and /openapi.json
    _prod_env(monkeypatch)
    prod_client = TestClient(create_app())
    assert prod_client.get("/api/health").status_code == 200
    assert prod_client.get("/docs").status_code == 404
    assert prod_client.get("/redoc").status_code == 404
    assert prod_client.get("/openapi.json").status_code == 404
    assert prod_client.get("/").json()["docs_url"] is None


def test_aud09_login_rate_limiting_security_headers_and_jwt_controls(monkeypatch):
    _prod_env(monkeypatch, origins="https://app.retentionpilot.ai")
    monkeypatch.setenv("AUTH_LOGIN_RATE_LIMIT", "5")
    monkeypatch.setenv("AUTH_LOGIN_WINDOW_SECONDS", "60")
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")

    get_login_rate_limiter().reset()
    prod_client = TestClient(create_app())

    # 1. Verify security headers on auth and API responses
    health_res = prod_client.get("/api/health")
    assert health_res.status_code == 200
    assert health_res.headers.get("x-content-type-options") == "nosniff"
    assert health_res.headers.get("x-frame-options") == "DENY"
    assert health_res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "default-src 'none'" in health_res.headers.get("content-security-policy", "")
    assert "max-age=31536000" in health_res.headers.get("strict-transport-security", "")

    # 2. First 5 attempts for IP 203.0.113.10 allowed (401 bad pw), 6th returns 429
    ip_a = {"X-Forwarded-For": "203.0.113.10"}
    for idx in range(5):
        r = prod_client.post(
            "/api/auth/login",
            headers=ip_a,
            data={"username": "admin", "password": f"WrongPw{idx}!"},
        )
        assert r.status_code == 401
        assert r.headers.get("cache-control") == "no-store"

    blocked = prod_client.post(
        "/api/auth/login",
        headers=ip_a,
        data={"username": "admin", "password": "RetentionAdmin2026!"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers.get("retry-after", "0")) >= 1

    # 3. Different IP (203.0.113.20) is isolated and legitimate login/logout/RBAC/expiry work
    ip_b = {"X-Forwarded-For": "203.0.113.20"}
    mgr_login = prod_client.post(
        "/api/auth/login",
        headers=ip_b,
        data={"username": "retention.manager", "password": "RetentionMgr2026!"},
    )
    assert mgr_login.status_code == 200
    mgr_token = mgr_login.json()["access_token"]
    mgr_hdr = {"Authorization": f"Bearer {mgr_token}"}
    assert prod_client.get("/api/auth/me", headers=mgr_hdr).status_code == 200
    assert prod_client.get("/api/users", headers=mgr_hdr).status_code == 403  # RBAC enforced
    assert prod_client.post("/api/auth/logout", headers=mgr_hdr).status_code == 200

    # Expired JWT token rejected with 401
    expired_tok = create_access_token(
        {"sub": "retention.manager", "role": "retention_manager", "ver": 1},
        expires_delta=timedelta(seconds=-10),
    )
    assert prod_client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401


def test_aud09_untrusted_proxy_ignores_spoofed_xff(monkeypatch):
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "false")

    class _FakeClient:
        host = "198.51.100.5"

    class _FakeReq:
        client = _FakeClient()
        headers = {"x-forwarded-for": "10.0.0.1"}

    assert extract_client_ip(_FakeReq()) == "198.51.100.5"


def test_render_trusted_proxy_cidr_and_var_data_db_path(monkeypatch):
    # Trusted Render proxy CIDR honors rightmost non-proxy client hop; untrusted direct peer stays blocked
    monkeypatch.setenv("TRUST_PROXY_HEADERS", "true")
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "127.0.0.1,::1,10.0.0.0/8,100.64.0.0/10,172.16.0.0/12")

    class _RenderProxyPeer:
        host = "10.220.4.15"

    class _RenderReq:
        client = _RenderProxyPeer()
        headers = {"x-forwarded-for": "198.51.100.99, 203.0.113.45, 10.220.4.15"}

    assert extract_client_ip(_RenderReq()) == "203.0.113.45"

    class _UntrustedPeer:
        host = "198.51.100.77"

    class _SpoofedReq:
        client = _UntrustedPeer()
        headers = {"x-forwarded-for": "10.0.0.5"}

    assert extract_client_ip(_SpoofedReq()) == "198.51.100.77"

    # IMPORT_DB_PATH resolves cleanly for /var/data/imports.duckdb
    monkeypatch.setenv("IMPORT_DB_PATH", "/var/data/imports.duckdb")
    resolved = get_import_db_path()
    assert resolved.as_posix().endswith("/var/data/imports.duckdb")


def test_phase9b_model_and_canonical_dataset_preserved():
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
    with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
        assert sum(1 for _ in fh) - 1 == 1918
