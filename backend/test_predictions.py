"""Dedicated test suite for RetentionPilot AI Phase 4: Churn Prediction Center."""
import csv
import hashlib
import io
import json
import os
import sys
from pathlib import Path

import pandas as pd
import pytest
from starlette.testclient import TestClient

sys.path.insert(0, os.path.abspath("backend"))

import app.import_storage as import_storage_mod
from app.auth import create_access_token
from app.config import CSV_ML, CSV_PRIORITIZATION, MODEL_PATH
from app.database import get_db
from app.import_storage import ImportStorage
from app.main import app
from app.services.import_service import MODEL_FEATURES
from app.services.prediction_service import PredictionService, classify_risk, sanitize_csv_cell


@pytest.fixture(autouse=True)
def isolated_import_db(tmp_path: Path):
    test_db = tmp_path / "test_phase4_imports.duckdb"
    prev = import_storage_mod._default_storage
    import_storage_mod._default_storage = ImportStorage(test_db)
    yield import_storage_mod._default_storage
    import_storage_mod._default_storage = prev


def _login_headers(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _import_csv_batch(client: TestClient, headers: dict, filename: str, csv_bytes: bytes) -> str:
    v = client.post(
        "/api/imports/validate",
        files={"file": (filename, csv_bytes, "text/csv")},
        headers=headers,
    )
    assert v.status_code == 200, v.text
    val_id = v.json()["validation_id"]
    c = client.post(
        "/api/imports/confirm",
        json={"validation_id": val_id, "duplicate_policy": "skip"},
        headers=headers,
    )
    assert c.status_code == 200, c.text
    return c.json()["batch_id"]


def _build_compatible_csv_from_ml(n: int = 8, start_org_id: int = 880001):
    ml_df = pd.read_csv(CSV_ML).head(n).copy()
    ml_df.insert(0, "organization_id", [start_org_id + i for i in range(n)])
    ml_df["historical_paid_revenue"] = [5000.0 + i * 2500.0 for i in range(n)]
    cols = ["organization_id"] + MODEL_FEATURES + ["historical_paid_revenue"]
    csv_text = ml_df[cols].to_csv(index=False)
    return csv_text.encode("utf-8"), ml_df


def test_1_auth_and_rbac():
    client = TestClient(app)

    # Unauthenticated -> 401
    assert client.get("/api/predictions/batches").status_code == 401
    assert client.post("/api/predictions/validate/IMP-1").status_code == 401
    assert client.post("/api/predictions/run", json={"batch_id": "IMP-1"}).status_code == 401
    assert client.get("/api/predictions").status_code == 401
    assert client.get("/api/predictions/PRED-1").status_code == 401
    assert client.get("/api/predictions/PRED-1/results").status_code == 401
    assert client.get("/api/predictions/PRED-1/export").status_code == 401

    # retention_manager -> 200
    mgr_headers = _login_headers(client, "retention.manager", "RetentionMgr2026!")
    assert client.get("/api/predictions/batches", headers=mgr_headers).status_code == 200
    assert client.get("/api/predictions", headers=mgr_headers).status_code == 200

    # viewer role -> 403
    from app.users import _USER_DB, User
    _USER_DB["viewer.user"] = User(
        username="viewer.user",
        hashed_password="unused",
        role="viewer",
        display_name="Viewer",
        email="viewer@retentionpilot.local",
    )
    try:
        tok = create_access_token({"sub": "viewer.user", "role": "viewer"})
        vh = {"Authorization": f"Bearer {tok}"}
        assert client.get("/api/predictions/batches", headers=vh).status_code == 403
        assert client.post("/api/predictions/run", json={"batch_id": "IMP-1"}, headers=vh).status_code == 403
    finally:
        _USER_DB.pop("viewer.user", None)


def test_2_to_6_batch_listing_compatibility_and_rejections(isolated_import_db):
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    # A. Compatible 5-row batch
    csv_ok, _ = _build_compatible_csv_from_ml(n=5, start_org_id=881001)
    ok_batch = _import_csv_batch(client, headers, "compat.csv", csv_ok)

    # B. Missing features batch (only 3 cols)
    csv_missing = b"organization_id,industry,plan_tier\n882001,software,business\n"
    missing_batch = _import_csv_batch(client, headers, "missing_feats.csv", csv_missing)

    # C. Null categorical (empty acquisition_channel) batch
    ml_df = pd.read_csv(CSV_ML).head(2).copy()
    ml_df.insert(0, "organization_id", [883001, 883002])
    ml_df.loc[ml_df.index[1], "acquisition_channel"] = ""
    cols = ["organization_id"] + MODEL_FEATURES
    null_cat_batch = _import_csv_batch(client, headers, "null_cat.csv", ml_df[cols].to_csv(index=False).encode("utf-8"))

    # Check batch listing
    bl = client.get("/api/predictions/batches", headers=headers)
    assert bl.status_code == 200
    b_map = {b["batch_id"]: b for b in bl.json()["batches"]}
    assert b_map[ok_batch]["model_ready"] is True
    assert b_map[ok_batch]["prediction_status"] == "Not Run"
    assert b_map[missing_batch]["model_ready"] is False

    # Validate compatible batch
    v_ok = client.post(f"/api/predictions/validate/{ok_batch}", headers=headers)
    assert v_ok.status_code == 200
    assert v_ok.json()["is_compatible"] is True
    assert v_ok.json()["eligible_records"] == 5
    assert v_ok.json()["positive_class"] == 1
    assert v_ok.json()["required_features"] == list(get_db().get_model().feature_names_in_)

    # Validate & reject missing features batch
    v_miss = client.post(f"/api/predictions/validate/{missing_batch}", headers=headers)
    assert v_miss.status_code == 200
    assert v_miss.json()["is_compatible"] is False
    assert len(v_miss.json()["missing_features"]) > 0
    r_miss = client.post("/api/predictions/run", json={"batch_id": missing_batch}, headers=headers)
    assert r_miss.status_code == 400

    # Validate & reject null categorical batch (no silent fabrication)
    v_null = client.post(f"/api/predictions/validate/{null_cat_batch}", headers=headers)
    assert v_null.status_code == 200
    assert v_null.json()["is_compatible"] is False
    assert any(i["issue_type"] == "null_categorical" and i["column"] == "acquisition_channel" for i in v_null.json()["issues"])

    # Directly inject invalid numeric + NaN + inf into stored raw_payload_json of a batch to test pre-inference guard
    bad_batch = _import_csv_batch(client, headers, "corrupt_raw.csv", _build_compatible_csv_from_ml(n=2, start_org_id=884001)[0])
    con = isolated_import_db.connect()
    try:
        rows = con.execute("SELECT import_record_id, raw_payload_json FROM imported_customers WHERE batch_id = ?", [bad_batch]).fetchall()
        p0 = json.loads(rows[0][1])
        p0["seats"] = "not_a_number"
        p0["paid_revenue_90d"] = "inf"
        p1 = json.loads(rows[1][1])
        p1["active_user_ratio"] = "NaN"
        con.execute("UPDATE imported_customers SET raw_payload_json = ? WHERE import_record_id = ?", [json.dumps(p0), rows[0][0]])
        con.execute("UPDATE imported_customers SET raw_payload_json = ? WHERE import_record_id = ?", [json.dumps(p1), rows[1][0]])
    finally:
        con.close()

    v_corrupt = client.post(f"/api/predictions/validate/{bad_batch}", headers=headers)
    assert v_corrupt.status_code == 200
    issue_types = {i["issue_type"] for i in v_corrupt.json()["issues"]}
    assert "invalid_numeric" in issue_types
    assert "non_finite" in issue_types
    assert v_corrupt.json()["is_compatible"] is False
    assert client.post("/api/predictions/run", json={"batch_id": bad_batch}, headers=headers).status_code == 400


def test_7_unseen_categorical_handled_safely_by_pipeline():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    ml_df = pd.read_csv(CSV_ML).head(2).copy()
    ml_df.insert(0, "organization_id", [885001, 885002])
    ml_df.loc[ml_df.index[0], "industry"] = "quantum_aerospace"
    ml_df.loc[ml_df.index[1], "country"] = "ZZ"
    cols = ["organization_id"] + MODEL_FEATURES
    batch_id = _import_csv_batch(client, headers, "unseen_cats.csv", ml_df[cols].to_csv(index=False).encode("utf-8"))

    v = client.post(f"/api/predictions/validate/{batch_id}", headers=headers)
    assert v.status_code == 200
    vd = v.json()
    assert vd["is_compatible"] is True
    assert any(g["column"] == "industry" and "quantum_aerospace" in g["values"] for g in vd["unseen_categories"])

    r = client.post("/api/predictions/run", json={"batch_id": batch_id}, headers=headers)
    assert r.status_code == 200
    assert r.json()["success_count"] == 2


def test_8_to_15_real_model_inference_boundaries_persistence_history_and_export():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    # Exact risk boundary tests (11)
    assert classify_risk(0.0) == "Low Risk"
    assert classify_risk(0.299999) == "Low Risk"
    assert classify_risk(0.30) == "Medium Risk"
    assert classify_risk(0.599999) == "Medium Risk"
    assert classify_risk(0.60) == "High Risk"
    assert classify_risk(1.0) == "High Risk"

    # Real active model inference verification (8, 9, 10)
    csv_bytes, ml_df = _build_compatible_csv_from_ml(n=10, start_org_id=886001)
    batch_id = _import_csv_batch(client, headers, "real_inference_10.csv", csv_bytes)

    model = get_db().get_model()
    feats = list(model.feature_names_in_)
    pos_idx = list(model.classes_).index(1)
    expected_probs = model.predict_proba(ml_df[feats])[:, pos_idx]

    run_resp = client.post("/api/predictions/run", json={"batch_id": batch_id}, headers=headers)
    assert run_resp.status_code == 200, run_resp.text
    run1 = run_resp.json()
    run1_id = run1["run_id"]
    assert run1["success_count"] == 10
    assert run1["model_sha256"] == hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()

    # Verify stored results match real model.predict_proba() exactly
    res_resp = client.get(f"/api/predictions/{run1_id}/results?sort_by=organization_id&sort_order=asc&page_size=25", headers=headers)
    assert res_resp.status_code == 200
    items = res_resp.json()["items"]
    assert len(items) == 10
    for idx, item in enumerate(items):
        p = item["predicted_churn_probability"]
        assert 0.0 <= p <= 1.0
        assert abs(p - float(expected_probs[idx])) < 1e-12
        assert item["risk_category"] == classify_risk(p)

    # Duplicate-run protection (14)
    dup_resp = client.post("/api/predictions/run", json={"batch_id": batch_id}, headers=headers)
    assert dup_resp.status_code == 409

    # Explicit new run preserves historical run (15)
    rerun_resp = client.post("/api/predictions/run", json={"batch_id": batch_id, "allow_rerun": True}, headers=headers)
    assert rerun_resp.status_code == 200
    run2_id = rerun_resp.json()["run_id"]
    assert run2_id != run1_id

    hist = client.get("/api/predictions", headers=headers).json()
    assert hist["total_runs"] == 2
    assert hist["total_predictions"] == 20
    assert {r["run_id"] for r in hist["runs"]} == {run1_id, run2_id}

    # Detail + risk filter + search (13)
    detail = client.get(f"/api/predictions/{run1_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["kpis"]["total_predicted"] == 10
    assert sum(b["count"] for b in detail.json()["probability_distribution"]) == 10

    # Export CSV correctness & formula injection safety (17)
    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    exp = client.get(f"/api/predictions/{run1_id}/export", headers=headers)
    assert exp.status_code == 200
    assert f"predictions_{run1_id}.csv" in exp.headers["content-disposition"]
    parsed_csv = list(csv.DictReader(io.StringIO(exp.text)))
    assert len(parsed_csv) == 10
    assert all(r["prediction_run_id"] == run1_id for r in parsed_csv)
    exported_by_org = {int(r["organization_id"]): float(r["predicted_churn_probability"]) for r in parsed_csv}
    for idx, item in enumerate(items):
        assert abs(exported_by_org[item["organization_id"]] - item["predicted_churn_probability"]) < 1e-12


def test_16_failed_run_rollback(monkeypatch, isolated_import_db):
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    csv_bytes, _ = _build_compatible_csv_from_ml(n=3, start_org_id=887001)
    batch_id = _import_csv_batch(client, headers, "rollback_pred.csv", csv_bytes)

    def _fail(*_args, **_kwargs):
        raise RuntimeError("Simulated mid-run prediction persistence error")

    monkeypatch.setattr(PredictionService, "_insert_prediction_results", staticmethod(_fail))

    resp = client.post("/api/predictions/run", json={"batch_id": batch_id}, headers=headers)
    assert resp.status_code == 500
    assert "rolled back" in resp.json()["detail"].lower()

    hist = client.get("/api/predictions", headers=headers).json()
    assert hist["total_runs"] == 0

    con = isolated_import_db.connect()
    try:
        assert con.execute("SELECT COUNT(*) FROM prediction_results").fetchone()[0] == 0
    finally:
        con.close()


def test_18_and_19_model_hash_and_canonical_cohort_preserved():
    expected_sha256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"
    actual_sha256 = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    assert actual_sha256 == expected_sha256

    canon_df = pd.read_csv(CSV_PRIORITIZATION)
    assert len(canon_df) == 1918
