"""
Phase 9A Security Hardening Verification Tests.
Covers AUD-01 (/static lock & scoped SHAP), AUD-02 (production JWT secret &
bootstrap guards without wiping existing users), AUD-03 (Phase 1 auth & RBAC),
and canonical model/dataset preservation.
"""
from __future__ import annotations

import hashlib
import logging

import pytest
from fastapi.testclient import TestClient

from app.auth import hash_password, validate_security_configuration
from app.config import CSV_PRIORITIZATION, MODEL_PATH
from app.import_storage import ImportStorage
from app.main import app
from app.users import _USER_DB, User, ensure_default_users_seeded

client = TestClient(app)
EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def _login_headers(username: str, password: str) -> dict:
    res = client.post("/api/auth/login", data={"username": username, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_aud01_static_mount_removed_and_shap_assets_protected():
    """Sensitive datasets, raw parquets, DuckDBs, scripts, and models must NEVER return 200 under /static."""
    blocked_urls = [
        "/static/customer_prioritization.csv",
        "/static/gradient_boosting_initial.pkl",
        "/static/data/raw/invoices.parquet",
        "/static/data/raw/users.parquet",
        "/static/customer_churn.duckdb",
        "/static/train_gradient_boosting.py",
        "/static/shap_feature_importance.png",
        "/static/shap_summary.png",
    ]
    for path in blocked_urls:
        res = client.get(path)
        assert res.status_code == 404, f"Expected 404 on removed {path}, got {res.status_code}"

    # Scoped SHAP asset endpoint requires auth and rejects non-allowlisted paths
    for asset in ("shap_feature_importance.png", "shap_summary.png"):
        unauth = client.get(f"/api/model/shap/{asset}")
        assert unauth.status_code == 401

    admin_hdr = _login_headers("admin", "RetentionAdmin2026!")
    mgr_hdr = _login_headers("retention.manager", "RetentionMgr2026!")

    for hdr in (admin_hdr, mgr_hdr):
        for asset in ("shap_feature_importance.png", "shap_summary.png"):
            ok = client.get(f"/api/model/shap/{asset}", headers=hdr)
            assert ok.status_code == 200
            assert ok.headers["content-type"].startswith("image/png")
            assert len(ok.content) > 10000

    # Non-allowlisted filenames or traversal attempts return 404
    for bad in ("customer_prioritization.csv", "gradient_boosting_initial.pkl", "..%2Fgradient_boosting_initial.pkl"):
        r = client.get(f"/api/model/shap/{bad}", headers=admin_hdr)
        assert r.status_code == 404


def test_aud03_phase1_analytical_endpoints_protected_and_health_public():
    """All Phase 1 analytics endpoints require JWT auth and enforce admin / retention_manager RBAC."""
    # Health checks remain intentionally public
    assert client.get("/health").status_code == 200
    assert client.get("/api/health").status_code == 200

    protected_phase1_routes = [
        "/api/overview/filters",
        "/api/overview/summary",
        "/api/overview/kpis",
        "/api/overview/priority-customers",
        "/api/churn/summary",
        "/api/risk/summary",
        "/api/risk/protocols",
        "/api/risk/methodology",
        "/api/model/performance",
        "/api/model/kpis",
        "/api/model/confusion-matrix",
        "/api/model/features",
    ]

    for route in protected_phase1_routes:
        assert client.get(route).status_code == 401, f"Unauthenticated access allowed on {route}"

    # Admin and retention_manager both retain authorized analytical access
    for uname, pw in (("admin", "RetentionAdmin2026!"), ("retention.manager", "RetentionMgr2026!")):
        hdr = _login_headers(uname, pw)
        for route in protected_phase1_routes:
            r = client.get(route, headers=hdr)
            assert r.status_code == 200, f"Authorized role '{uname}' failed on {route}: {r.status_code}"

    # Unauthorized non-privileged role ('viewer') receives 403 Forbidden
    viewer = User(
        username="phase9a.viewer",
        hashed_password=hash_password("ViewerPass2026!"),
        role="viewer",
        display_name="ReadOnly Viewer",
        email="viewer9a@retentionpilot.local",
        is_active=True,
        user_id="USR-VIEWER",
    )
    _USER_DB["phase9a.viewer"] = viewer
    try:
        v_hdr = _login_headers("phase9a.viewer", "ViewerPass2026!")
        for route in protected_phase1_routes + ["/api/model/shap/shap_feature_importance.png"]:
            r = client.get(route, headers=v_hdr)
            assert r.status_code == 403, f"Expected 403 for viewer on {route}, got {r.status_code}"
    finally:
        _USER_DB.pop("phase9a.viewer", None)


def test_aud02_production_jwt_secret_and_bootstrap_enforcement(monkeypatch, tmp_path, caplog):
    """Production mode must fail without a strong JWT secret and never seed demo passwords."""
    # 1. Missing JWT secret in APP_ENV=production raises RuntimeError at startup
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("RETENTIONPILOT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="RETENTIONPILOT_SECRET_KEY"):
        validate_security_configuration()

    with pytest.raises(RuntimeError, match="RETENTIONPILOT_SECRET_KEY"):
        with TestClient(app):
            pass

    # 2. Weak (<32 char) or dev fallback secret also rejected in production
    monkeypatch.setenv("RETENTIONPILOT_SECRET_KEY", "too-short-secret")
    with pytest.raises(RuntimeError):
        validate_security_configuration()

    monkeypatch.setenv("RETENTIONPILOT_SECRET_KEY", "retentionpilot-dev-secret-change-in-production-2026")
    with pytest.raises(RuntimeError):
        validate_security_configuration()

    # 3. Valid >=32 char production secret passes
    monkeypatch.setenv("RETENTIONPILOT_SECRET_KEY", "prod-9a-ultra-secure-random-signing-secret-2026-xyz!")
    validate_security_configuration()

    # 4. Production bootstrap on empty temporary DB refuses fixed demo passwords & requires strong BOOTSTRAP_ADMIN_PASSWORD
    temp_storage = ImportStorage(tmp_path / "prod_bootstrap.duckdb")
    monkeypatch.setattr("app.users.get_import_storage", lambda: temp_storage)

    monkeypatch.delenv("BOOTSTRAP_ADMIN_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="BOOTSTRAP_ADMIN_PASSWORD"):
        ensure_default_users_seeded()

    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "RetentionAdmin2026!")
    with pytest.raises(RuntimeError, match="demo passwords"):
        ensure_default_users_seeded()

    strong_boot_pw = "ProdBootAdmin#2026UltraStrong!"
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", strong_boot_pw)
    monkeypatch.setenv("BOOTSTRAP_ADMIN_USERNAME", "sec.admin")
    with caplog.at_level(logging.INFO):
        ensure_default_users_seeded()

    assert strong_boot_pw not in caplog.text

    con = temp_storage.connect()
    try:
        rows = con.execute("SELECT username, role FROM app_users").fetchall()
        assert rows == [("sec.admin", "admin")]
    finally:
        con.close()


def test_aud_integrity_model_hash_and_dataset_unchanged():
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
    with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
        assert sum(1 for _ in fh) - 1 == 1918
