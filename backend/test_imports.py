"""Dedicated test suite for RetentionPilot AI Phase 3: Data Import Module."""
import hashlib
import os
import sys
from pathlib import Path

import pytest
from starlette.testclient import TestClient

sys.path.insert(0, os.path.abspath("backend"))

import app.import_storage as import_storage_mod
from app.auth import create_access_token
from app.config import CSV_PRIORITIZATION, MODEL_PATH
from app.import_storage import ImportStorage
from app.main import app
from app.services.import_service import MODEL_FEATURES, ImportService


@pytest.fixture(autouse=True)
def isolated_import_db(tmp_path: Path):
    """Ensure every test uses a clean, isolated temporary DuckDB import store."""
    test_db = tmp_path / "test_imports.duckdb"
    prev_storage = import_storage_mod._default_storage
    import_storage_mod._default_storage = ImportStorage(test_db)
    yield import_storage_mod._default_storage
    import_storage_mod._default_storage = prev_storage


def _login_headers(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_model_ready_csv() -> bytes:
    headers = ["organization_id"] + MODEL_FEATURES + ["historical_paid_revenue"]
    row1 = [
        "90001", "software", "US", "11-50", "organic", "business",
        "420", "12", "180", "20", "18", "2", "0.90", "40", "75", "110",
        "1", "3", "3", "0", "0", "0", "4500.0", "0.0", "0.0", "1", "14500.0",
    ]
    row2 = [
        "90002", "retail", "DE", "51-200", "partner", "team",
        "190", "5", "95", "8", "6", "2", "0.75", "12", "22", "35",
        "4", "2", "2", "0", "0", "0", "2100.0", "0.0", "0.0", "1", "6200.0",
    ]
    return ("\n".join([",".join(headers), ",".join(row1), ",".join(row2)]) + "\n").encode("utf-8")


def test_1_valid_csv_upload_and_model_readiness():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = _make_model_ready_csv()
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("valid_model_ready.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total_rows"] == 2
    assert data["valid_rows"] == 2
    assert data["invalid_rows"] == 0
    assert data["duplicate_rows"] == 0
    assert data["structurally_valid"] is True
    assert data["can_confirm"] is True
    assert data["model_ready"] is True
    assert data["missing_model_features"] == []


def test_2_invalid_file_extension_rejected():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    resp = client.post(
        "/api/imports/validate",
        files={"file": ("customers.xlsx", b"fake binary", "application/octet-stream")},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "only .csv" in resp.json()["detail"].lower()


def test_3_oversized_file_rejected():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    oversized = b"organization_id\n" + (b"99999\n" * (2 * 1024 * 1024))  # > 10 MB
    assert len(oversized) > 10 * 1024 * 1024
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("huge.csv", oversized, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 413
    assert "10 mb" in resp.json()["detail"].lower()


def test_4_missing_required_columns():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = b"industry,plan_tier,historical_paid_revenue\nsoftware,business,15000\n"
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("no_org_id.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["structurally_valid"] is False
    assert data["can_confirm"] is False
    assert "organization_id" in data["missing_required_columns"]
    assert any(e["column"] == "organization_id" for e in data["errors"])


def test_5_missing_organization_ids():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = b"organization_id,industry,plan_tier\n91001,software,business\n,retail,team\n"
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("missing_id_row.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_rows"] == 2
    assert data["valid_rows"] == 1
    assert data["invalid_rows"] == 1
    assert data["preview_rows"][1]["status"] == "invalid"
    assert data["preview_rows"][1]["cell_statuses"]["organization_id"] == "error"


def test_6_duplicate_ids_within_upload():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = (
        b"organization_id,industry,plan_tier\n"
        b"92001,software,business\n"
        b"92001,retail,team\n"
        b"92002,finance,enterprise\n"
    )
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("dup_rows.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_rows"] == 3
    assert data["duplicate_rows"] == 1
    assert data["invalid_rows"] == 1
    assert data["valid_rows"] == 2
    assert data["preview_rows"][1]["status"] == "duplicate"


def test_7_invalid_numeric_values():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = (
        b"organization_id,customer_tenure_days,historical_paid_revenue,active_user_ratio\n"
        b"93001,300,12000,0.85\n"
        b"93002,not_an_int,-50,1.4\n"
    )
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("bad_nums.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["valid_rows"] == 1
    assert data["invalid_rows"] == 1
    bad_row = data["preview_rows"][1]
    assert bad_row["status"] == "invalid"
    assert bad_row["cell_statuses"]["customer_tenure_days"] == "error"
    assert bad_row["cell_statuses"]["historical_paid_revenue"] == "error"
    assert bad_row["cell_statuses"]["active_user_ratio"] == "error"


def test_8_and_9_optional_missing_values_and_unexpected_columns():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = (
        b"organization_id,industry,plan_tier,historical_paid_revenue,custom_crm_tag\n"
        b"94001,,business,18500,vip\n"
        b"94002,software,,9500,trial\n"
    )
    resp = client.post(
        "/api/imports/validate",
        files={"file": ("optional_and_extra.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["structurally_valid"] is True
    assert data["valid_rows"] == 2
    assert data["invalid_rows"] == 0
    assert data["missing_values_count"] == 2
    assert data["warning_count"] > 0
    assert "custom_crm_tag" in data["unexpected_columns"]
    # Missing model features -> structurally valid, NOT model ready
    assert data["model_ready"] is False
    assert len(data["missing_model_features"]) > 0
    assert data["preview_rows"][0]["status"] == "warning"


def test_10_and_11_preview_and_confirm_preserves_canonical_and_model():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    model_hash_before = _file_hash(MODEL_PATH)
    csv_hash_before = _file_hash(CSV_PRIORITIZATION)

    # Preview with 25 rows verifies preview cap = 20
    rows = ["organization_id,industry,plan_tier,historical_paid_revenue"]
    for i in range(25):
        rows.append(f"{95000 + i},software,business,{10000 + i * 100}")
    csv_bytes = ("\n".join(rows) + "\n").encode("utf-8")

    val_resp = client.post(
        "/api/imports/validate",
        files={"file": ("batch_25.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert val_resp.status_code == 200
    val = val_resp.json()
    assert val["total_rows"] == 25
    assert len(val["preview_rows"]) == 20
    assert val["can_confirm"] is True

    # Confirm import
    conf_resp = client.post(
        "/api/imports/confirm",
        json={"validation_id": val["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    )
    assert conf_resp.status_code == 200, conf_resp.text
    batch = conf_resp.json()
    assert batch["imported_rows"] == 25
    assert batch["invalid_rows"] == 0
    assert batch["batch_id"].startswith("IMP-")

    # Canonical cohort and model untouched!
    assert _file_hash(MODEL_PATH) == model_hash_before
    assert _file_hash(CSV_PRIORITIZATION) == csv_hash_before
    cust_resp = client.get("/api/customers?page_size=10", headers=headers)
    assert cust_resp.status_code == 200
    assert cust_resp.json()["total"] == 1918


def test_12_failed_import_rollback(monkeypatch):
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = b"organization_id,industry,plan_tier\n96001,software,business\n96002,retail,team\n"
    val_resp = client.post(
        "/api/imports/validate",
        files={"file": ("rollback_test.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    val_id = val_resp.json()["validation_id"]

    def _boom(*_args, **_kwargs):
        raise RuntimeError("Simulated mid-batch storage failure")

    monkeypatch.setattr(ImportService, "_insert_batch_rows", staticmethod(_boom))

    conf_resp = client.post(
        "/api/imports/confirm",
        json={"validation_id": val_id, "duplicate_policy": "skip"},
        headers=headers,
    )
    assert conf_resp.status_code == 500
    assert "rolled back" in conf_resp.json()["detail"].lower()

    # Verify 0 partial records and 0 batch rows exist
    hist_resp = client.get("/api/imports", headers=headers)
    assert hist_resp.status_code == 200
    assert hist_resp.json()["total_batches"] == 0
    assert hist_resp.json()["total_imported_rows"] == 0

    con = import_storage_mod.get_import_storage().connect()
    try:
        cnt = con.execute("SELECT COUNT(*) FROM imported_customers").fetchone()[0]
        assert cnt == 0
    finally:
        con.close()


def test_13_and_14_duplicate_batch_handling_and_history():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes = b"organization_id,industry,plan_tier,historical_paid_revenue\n97001,software,business,15000\n97002,media,team,8000\n"
    v1 = client.post(
        "/api/imports/validate",
        files={"file": ("first_batch.csv", csv_bytes, "text/csv")},
        headers=headers,
    ).json()
    c1 = client.post(
        "/api/imports/confirm",
        json={"validation_id": v1["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    )
    assert c1.status_code == 200
    batch_id = c1.json()["batch_id"]

    # Re-confirming same validation_id -> 409
    c_repeat = client.post(
        "/api/imports/confirm",
        json={"validation_id": v1["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    )
    assert c_repeat.status_code == 409

    # Re-uploading identical CSV -> duplicate_file_detected=True, confirm -> 409
    v2 = client.post(
        "/api/imports/validate",
        files={"file": ("first_batch_copy.csv", csv_bytes, "text/csv")},
        headers=headers,
    ).json()
    assert v2["duplicate_file_detected"] is True
    assert v2["can_confirm"] is False
    c2 = client.post(
        "/api/imports/confirm",
        json={"validation_id": v2["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    )
    assert c2.status_code == 409

    # New CSV containing overlapping org ID 97001 + new org ID 97003
    csv_overlap = b"organization_id,industry,plan_tier,historical_paid_revenue\n97001,software,business,15000\n97003,finance,enterprise,25000\n"
    v3 = client.post(
        "/api/imports/validate",
        files={"file": ("overlap.csv", csv_overlap, "text/csv")},
        headers=headers,
    ).json()
    assert v3["prior_import_overlap"] == 1

    # fail_on_duplicate rejects
    c3_fail = client.post(
        "/api/imports/confirm",
        json={"validation_id": v3["validation_id"], "duplicate_policy": "fail_on_duplicate"},
        headers=headers,
    )
    assert c3_fail.status_code == 409

    # skip policy imports only new 97003 and skips 97001
    c3_skip = client.post(
        "/api/imports/confirm",
        json={"validation_id": v3["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    )
    assert c3_skip.status_code == 200
    assert c3_skip.json()["imported_rows"] == 1
    assert c3_skip.json()["skipped_rows"] == 1

    # History & batch detail endpoints
    hist = client.get("/api/imports", headers=headers).json()
    assert hist["total_batches"] == 2
    assert hist["total_imported_rows"] == 3

    detail = client.get(f"/api/imports/{batch_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["batch_id"] == batch_id
    assert len(detail.json()["sample_records"]) == 2

    missing_detail = client.get("/api/imports/IMP-NONEXISTENT", headers=headers)
    assert missing_detail.status_code == 404


def test_15_and_16_unauthorized_and_role_based_access():
    client = TestClient(app)

    # 15. Unauthenticated requests -> 401
    assert client.get("/api/imports").status_code == 401
    assert client.get("/api/imports/IMP-123").status_code == 401
    assert client.post("/api/imports/confirm", json={"validation_id": "VAL-123"}).status_code == 401
    assert client.post(
        "/api/imports/validate",
        files={"file": ("a.csv", b"organization_id\n1\n", "text/csv")},
    ).status_code == 401

    # 16a. Retention manager IS authorized
    mgr_headers = _login_headers(client, "retention.manager", "RetentionMgr2026!")
    assert client.get("/api/imports", headers=mgr_headers).status_code == 200

    # 16b. Unauthorized role (even if valid user in another role) -> 403
    from app.users import _USER_DB, User
    _USER_DB["readonly.viewer"] = User(
        username="readonly.viewer",
        hashed_password="unused",
        role="viewer",
        display_name="Readonly Viewer",
        email="viewer@retentionpilot.local",
    )
    try:
        viewer_token = create_access_token({"sub": "readonly.viewer", "role": "viewer"})
        viewer_headers = {"Authorization": f"Bearer {viewer_token}"}
        assert client.get("/api/imports", headers=viewer_headers).status_code == 403
        assert client.post(
            "/api/imports/validate",
            files={"file": ("a.csv", b"organization_id\n1\n", "text/csv")},
            headers=viewer_headers,
        ).status_code == 403
    finally:
        _USER_DB.pop("readonly.viewer", None)
