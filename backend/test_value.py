"""
Backend test suite for RetentionPilot AI Phase 6: Customer Value & CLV.
Covers all 12 verification criteria from Section 31 of the specification.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.config import CSV_PRIORITIZATION, MODEL_PATH
from app.import_storage import get_import_storage
from app.main import app

client = TestClient(app)

EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def _login(username: str, password: str) -> dict:
    res = client.post("/api/auth/login", data={"username": username, "password": password})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _seed_imported_value_batch(org_ids: list[int], with_full_clv_fields: bool) -> str:
    storage = get_import_storage()
    batch_id = f"TEST-VAL-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc)
    con = storage.connect()
    try:
        con.execute(
            """
            INSERT INTO import_batches (
                batch_id, validation_id, filename, file_hash, file_size_bytes,
                uploaded_at, uploaded_by, total_rows, valid_rows, imported_rows,
                skipped_rows, invalid_rows, duplicate_rows, warning_count,
                model_ready, missing_model_features_json, unexpected_columns_json,
                status, duplicate_policy, summary_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                batch_id, f"VAL-{batch_id}", "value_test.csv", f"hash-{batch_id}", 512,
                now, "admin", len(org_ids), len(org_ids), len(org_ids),
                0, 0, 0, 0, bool(with_full_clv_fields), "[]", "[]",
                "completed", "skip", "{}",
            ],
        )
        for idx, org_id in enumerate(org_ids):
            payload = {
                "organization_id": org_id,
                "industry": "Finance",
                "plan_tier": "Enterprise",
                "country": "United States",
                "employee_band": "201-500",
                "acquisition_channel": "direct",
                "historical_paid_revenue": 25000.0 if idx == 0 else 4000.0,
                "customer_tenure_days": 400,
                "subscription_age_days": 300,
            }
            if with_full_clv_fields:
                payload.update({
                    "seats": 20,
                    "total_users": 18,
                    "active_users": 15,
                    "deactivated_users": 3,
                    "active_user_ratio": 0.8333,
                    "usage_events_30d": 450,
                    "usage_events_60d": 900,
                    "usage_events_90d": 1350,
                    "days_since_last_activity": 2,
                    "total_invoices_90d": 3,
                    "paid_invoice_count_90d": 3,
                    "failed_invoice_count_90d": 0,
                    "refunded_invoice_count_90d": 0,
                    "open_invoice_count_90d": 0,
                    "paid_revenue_90d": 3600.0,
                    "refunded_amount_90d": 0.0,
                    "payment_failure_rate_90d": 0.0,
                    "has_invoice_90d": 1,
                    "paid_invoice_count": 12,
                })
            con.execute(
                """
                INSERT INTO imported_customers (
                    import_record_id, batch_id, organization_id, row_number,
                    industry, plan_tier, country, employee_band, acquisition_channel,
                    historical_paid_revenue, customer_tenure_days, subscription_age_days,
                    total_users, active_user_ratio, warnings_json, raw_payload_json, imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    f"REC-{batch_id}-{org_id}", batch_id, org_id, idx + 1,
                    "Finance", "Enterprise", "United States", "201-500", "direct",
                    payload["historical_paid_revenue"], 400, 300,
                    18, 0.8333, "[]", json.dumps(payload), now,
                ],
            )
    finally:
        con.close()
    return batch_id


def _cleanup_batch(batch_id: str):
    storage = get_import_storage()
    con = storage.connect()
    try:
        con.execute("DELETE FROM imported_customers WHERE batch_id = ?", [batch_id])
        con.execute("DELETE FROM import_batches WHERE batch_id = ?", [batch_id])
    finally:
        con.close()


def test_1_to_3_canonical_totals_thresholds_and_segments():
    headers = _login("admin", "RetentionAdmin2026!")

    # Auth required checks
    assert client.get("/api/value/overview").status_code == 401
    assert client.get("/api/value/customers").status_code == 401

    res = client.get("/api/value/overview", headers=headers)
    assert res.status_code == 200
    data = res.json()
    kpis = data["kpis"]

    assert kpis["total_customers"] == 1918
    assert kpis["total_historical_revenue"] == 19240623.0
    assert kpis["avg_historical_revenue"] == 10031.61
    assert kpis["median_historical_revenue"] == 5610.0
    assert kpis["high_value_threshold"] == 13196.0
    assert kpis["high_value_customers"] == 480
    assert kpis["medium_value_customers"] == 479
    assert kpis["low_value_customers"] == 959
    assert kpis["high_value_high_risk_customers"] == 43
    assert kpis["clv_available_count"] == 1918
    assert kpis["total_estimated_clv_90d"] > 0

    seg_res = client.get("/api/value/segments", headers=headers)
    assert seg_res.status_code == 200
    seg_map = {s["value_tier"]: s for s in seg_res.json()["segments"]}
    assert seg_map["High"]["customer_count"] == 480
    assert seg_map["Medium"]["customer_count"] == 479
    assert seg_map["Low"]["customer_count"] == 959
    assert round(seg_map["High"]["historical_revenue"] + seg_map["Medium"]["historical_revenue"] + seg_map["Low"]["historical_revenue"], 2) == 19240623.0


def test_4_to_6_clv_methodology_leakage_safety_and_non_fabrication():
    headers = _login("retention.manager", "RetentionMgr2026!")

    meth_res = client.get("/api/value/methodology", headers=headers)
    assert meth_res.status_code == 200
    meth = meth_res.json()

    assert meth["snapshot_cutoff"] == "2025-09-30"
    assert "2025-10-01" in meth["post_snapshot_target_window"]
    assert "actual_churn" in " ".join(meth["leakage_safeguards"])
    assert "predicted_churn_probability" not in meth["numeric_features"]
    assert "actual_churn" not in meth["numeric_features"]

    # Held-out validation must beat simple baselines cleanly
    holdout = meth["holdout_validation"]
    assert holdout["test_size"] == 384
    assert holdout["r2"] > holdout["mean_baseline"]["r2"]
    assert holdout["r2"] > holdout["persistence_baseline"]["r2"]
    assert holdout["mae"] < holdout["mean_baseline"]["mae"]
    assert "scenario projection" in meth["scenario_12m_assumption"].lower()

    # Imported batch WITHOUT required billing features must NOT fabricate CLV
    incomplete_batch = _seed_imported_value_batch([880001], with_full_clv_fields=False)
    try:
        ov_res = client.get(
            f"/api/value/overview?source_type=imported&batch_id={incomplete_batch}",
            headers=headers,
        )
        assert ov_res.status_code == 200
        kpis = ov_res.json()["kpis"]
        assert kpis["total_customers"] == 1
        assert kpis["total_historical_revenue"] == 25000.0
        assert kpis["clv_available_count"] == 0
        assert kpis["avg_estimated_clv_90d"] is None
        assert kpis["total_estimated_clv_90d"] is None

        det_res = client.get(
            f"/api/value/customers/880001?source_type=imported&batch_id={incomplete_batch}",
            headers=headers,
        )
        assert det_res.status_code == 200
        det = det_res.json()
        assert det["estimated_future_rev_90d"] is None
        assert det["clv_source"] == "Unavailable"
    finally:
        _cleanup_batch(incomplete_batch)


def test_7_to_10_filtering_customer_integration_source_isolation_and_export():
    headers = _login("admin", "RetentionAdmin2026!")

    # Combined filters match segment + customer level
    list_res = client.get(
        "/api/value/customers?value_tier=High&risk_category=High&page=1&page_size=50",
        headers=headers,
    )
    assert list_res.status_code == 200
    payload = list_res.json()
    assert payload["total"] == 43
    assert payload["kpis"]["high_value_high_risk_customers"] == 43

    sum_item_rev = round(sum(i["historical_paid_revenue"] for i in payload["items"]), 2)
    assert sum_item_rev == payload["kpis"]["total_historical_revenue"]

    # Check customer detail in BOTH /api/value/customers/{id} AND Phase 2 /api/customers/{id}
    first_org_id = payload["items"][0]["organization_id"]
    val_det = client.get(f"/api/value/customers/{first_org_id}", headers=headers)
    cust_det = client.get(f"/api/customers/{first_org_id}", headers=headers)
    assert val_det.status_code == 200 and cust_det.status_code == 200
    assert val_det.json()["estimated_future_rev_90d"] == cust_det.json()["estimated_future_rev_90d"]
    assert val_det.json()["projected_clv_12m_scenario"] == cust_det.json()["projected_clv_12m_scenario"]

    # Imported source collision test with baseline org_id=409
    imported_batch = _seed_imported_value_batch([409], with_full_clv_fields=True)
    try:
        base_409 = client.get("/api/value/customers/409?source_type=baseline", headers=headers).json()
        imp_409 = client.get(
            f"/api/value/customers/409?source_type=imported&batch_id={imported_batch}",
            headers=headers,
        ).json()
        assert base_409["source_type"] == "baseline"
        assert imp_409["source_type"] == "imported"
        assert imp_409["historical_paid_revenue"] == 25000.0
        assert base_409["historical_paid_revenue"] != imp_409["historical_paid_revenue"]
        assert imp_409["estimated_future_rev_90d"] is not None
    finally:
        _cleanup_batch(imported_batch)

    # Filtered CSV export integrity
    exp_res = client.get("/api/value/export?value_tier=High&risk_category=High", headers=headers)
    assert exp_res.status_code == 200
    assert "text/csv" in exp_res.headers["content-type"]
    rows = list(csv.DictReader(io.StringIO(exp_res.text)))
    assert len(rows) == 43
    assert all(r["value_tier"] == "High" and r["risk_category"] == "High" for r in rows)


def test_11_and_12_model_checksum_and_canonical_dataset_untouched():
    actual_sha = hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()
    assert actual_sha == EXPECTED_CHURN_MODEL_SHA256

    with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
        row_count = sum(1 for _ in fh) - 1
    assert row_count == 1918
