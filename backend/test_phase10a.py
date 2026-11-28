"""
Phase 10A Verification Tests:
- QA-01: Risk category string normalization ('High Risk' -> 'High') across ValueService & ReportService
- Downloadable 25-feature ML CSV template & schema endpoint (zero fabricated rows)
- Model checksum & 1,918-row canonical cohort preservation
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import CSV_PRIORITIZATION, MODEL_PATH
from app.database import get_db
from app.import_storage import ImportStorage
from app.main import app
from app.services.import_service import ImportService
from app.services.report_service import ReportService
from app.services.value_service import ValueService

client = TestClient(app)
EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def _login_headers(username: str = "admin", password: str = "RetentionAdmin2026!") -> dict:
    res = client.post("/api/auth/login", data={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _seed_isolated_high_risk_imported_prediction(store: ImportStorage) -> tuple[str, str]:
    batch_id = "IMP-PHASE10A-001"
    run_id = "PRED-PHASE10A-001"
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    con = store.connect()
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
                batch_id, "VAL-10A", "qa01_test.csv", "hash10a", 123,
                now, "admin", 2, 2, 2, 0, 0, 0, 0, True, "[]", "[]",
                "Completed", "skip", "{}",
            ],
        )
        rows = [
            ("REC-10A-1", 880101, 1, "software", "enterprise", 25000.0, 0.78, "High Risk"),
            ("REC-10A-2", 880102, 2, "retail", "starter", 3000.0, 0.22, "Low Risk"),
        ]
        for rec_id, org_id, row_num, ind, plan, rev, prob, risk_cat in rows:
            payload = {
                "organization_id": org_id,
                "industry": ind,
                "plan_tier": plan,
                "country": "US",
                "employee_band": "51-200",
                "customer_tenure_days": 400,
                "subscription_age_days": 120,
                "historical_paid_revenue": rev,
            }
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
                    rec_id, batch_id, org_id, row_num, ind, plan, "US", "51-200", "organic",
                    rev, 400, 120, 15, 0.85, "[]", json.dumps(payload), now,
                ],
            )
            con.execute(
                """
                INSERT INTO prediction_results (
                    prediction_id, run_id, batch_id, organization_id,
                    predicted_churn_probability, risk_category, predicted_at,
                    industry, plan_tier, country, employee_band,
                    customer_tenure_days, subscription_age_days, historical_paid_revenue
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    f"PRED-{rec_id}", run_id, batch_id, org_id, prob, risk_cat, now,
                    ind, plan, "US", "51-200", 400, 120, rev,
                ],
            )
        con.execute(
            """
            INSERT INTO prediction_runs (
                run_id, batch_id, model_artifact, model_sha256, executed_at, executed_by,
                total_eligible, success_count, failed_count, high_risk_count,
                medium_risk_count, low_risk_count, avg_churn_probability, status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                run_id, batch_id, "gradient_boosting_initial.pkl", EXPECTED_CHURN_MODEL_SHA256,
                now, "admin", 2, 2, 0, 1, 0, 1, 0.50, "Completed", None,
            ],
        )
    finally:
        con.close()
    return batch_id, run_id


def test_qa01_imported_risk_string_normalization_value_and_reports(monkeypatch, tmp_path: Path):
    temp_store = ImportStorage(tmp_path / "qa01_test.duckdb")
    batch_id, run_id = _seed_isolated_high_risk_imported_prediction(temp_store)

    monkeypatch.setattr("app.services.value_service.get_import_storage", lambda: temp_store)
    monkeypatch.setattr("app.services.report_service.get_import_storage", lambda: temp_store)

    # ValueService must normalize "High Risk" -> "High" & compute Priority 1 properly
    ov = ValueService.get_overview(source_type="imported", batch_id=batch_id)
    assert ov.kpis.total_customers == 2
    assert ov.kpis.high_value_customers == 1
    assert ov.kpis.high_value_high_risk_customers == 1
    assert ov.kpis.high_value_high_risk_revenue == 25000.0

    hv_seg = next(s for s in ov.revenue_by_segment if s.value_tier == "High")
    assert hv_seg.high_risk_count == 1

    cust_list = ValueService.list_customers(source_type="imported", batch_id=batch_id, risk_category="High")
    assert cust_list.total == 1
    assert cust_list.items[0].organization_id == 880101
    assert cust_list.items[0].risk_category == "High"
    assert cust_list.items[0].priority_group == "Priority 1 - High Risk, High Value"

    # ReportService imported risk report must count High / Low / Priority 1 and filter cleanly
    rpt_all = ReportService.get_risk_report(source_type="imported", prediction_run_id=run_id)
    k_map = {item["label"]: item["value"] for item in rpt_all.kpis}
    assert k_map["High Risk (>=60%)"] == "1"
    assert k_map["Low Risk (<30%)"] == "1"
    assert k_map["High-Value, High-Risk (P1)"] == "1"

    rpt_high = ReportService.get_risk_report(
        source_type="imported",
        prediction_run_id=run_id,
        risk_category="High",
    )
    assert len(rpt_high.table_rows) == 1
    assert rpt_high.table_rows[0]["organization_id"] == 880101
    assert rpt_high.table_rows[0]["risk_category"] == "High"


def test_ml_import_template_download_and_schema(monkeypatch, tmp_path: Path):
    # Requires authentication
    assert client.get("/api/imports/template").status_code == 401
    assert client.get("/api/imports/template/schema").status_code == 401

    hdr = _login_headers("retention.manager", "RetentionMgr2026!")

    tpl_res = client.get("/api/imports/template", headers=hdr)
    assert tpl_res.status_code == 200
    assert "text/csv" in tpl_res.headers["content-type"]
    assert "retentionpilot_ml_import_template.csv" in tpl_res.headers["content-disposition"]

    rows = list(csv.reader(io.StringIO(tpl_res.text)))
    # Strictly header-only (0 fabricated customer rows)
    assert len(rows) == 1
    header = rows[0]

    model = get_db().get_model()
    expected_features = [str(f) for f in list(model.feature_names_in_)]
    assert len(expected_features) == 25
    assert header == ["organization_id"] + expected_features

    schema_res = client.get("/api/imports/template/schema", headers=hdr)
    assert schema_res.status_code == 200
    schema_data = schema_res.json()
    assert schema_data["ml_feature_count"] == 25
    assert [c["column"] for c in schema_data["columns"]] == header

    # Confirm 1 valid sample row built from exact header passes ImportService as model_ready=True
    sample_values = {
        "organization_id": "990001",
        "industry": "software",
        "country": "US",
        "employee_band": "11-50",
        "acquisition_channel": "organic",
        "customer_tenure_days": "365",
        "plan_tier": "business",
        "seats": "10",
        "subscription_age_days": "180",
        "total_users": "15",
        "active_users": "12",
        "deactivated_users": "3",
        "active_user_ratio": "0.80",
        "usage_events_30d": "45",
        "usage_events_60d": "80",
        "usage_events_90d": "120",
        "days_since_last_activity": "2",
        "total_invoices_90d": "3",
        "paid_invoice_count_90d": "3",
        "failed_invoice_count_90d": "0",
        "refunded_invoice_count_90d": "0",
        "open_invoice_count_90d": "0",
        "paid_revenue_90d": "4500.0",
        "refunded_amount_90d": "0.0",
        "payment_failure_rate_90d": "0.0",
        "has_invoice_90d": "1",
    }
    csv_buf = io.StringIO()
    writer = csv.writer(csv_buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerow([sample_values[col] for col in header])

    iso_store = ImportStorage(tmp_path / "template_validate.duckdb")
    val = ImportService.validate_csv(
        filename="filled_template.csv",
        content_bytes=csv_buf.getvalue().encode("utf-8"),
        uploaded_by="retention.manager",
        storage=iso_store,
    )
    assert val.structurally_valid is True
    assert val.model_ready is True
    assert val.missing_model_features == []


def test_phase10a_canonical_model_and_dataset_preserved():
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
    with open(CSV_PRIORITIZATION, "r", encoding="utf-8") as fh:
        assert sum(1 for _ in fh) - 1 == 1918
