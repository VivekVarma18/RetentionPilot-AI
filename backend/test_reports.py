"""
Backend test suite for RetentionPilot AI Phase 7: Reports & Analytics.
Covers all 14 verification points from Section 32 of the specification.
"""
from __future__ import annotations

import csv
import hashlib
import io
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.config import MODEL_PATH
from app.import_storage import get_import_storage
from app.main import app

client = TestClient(app)
EXPECTED_CHURN_MODEL_SHA256 = "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def _login(username: str, password: str) -> dict:
    res = client.post("/api/auth/login", data={"username": username, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_1_to_6_all_canonical_reports_and_cross_module_consistency():
    headers = _login("admin", "RetentionAdmin2026!")

    # Auth required
    assert client.get("/api/reports/overview").status_code == 401
    assert client.post("/api/reports/export/pdf", json={"report_type": "overview"}).status_code == 401

    ov = client.get("/api/reports/overview", headers=headers)
    assert ov.status_code == 200
    ov_data = ov.json()
    ov_kpis = {k["label"]: k["value"] for k in ov_data["kpis"]}
    assert ov_kpis["Total Customers"] == "1,918"
    assert ov_kpis["Observed Churn Rate"] == "20.13%"
    assert ov_kpis["Historical Paid Revenue"] == "$19,240,623"

    # Consistency with /api/overview/summary
    src_ov = client.get("/api/overview/summary", headers=headers).json()
    assert ov_kpis["Total Customers"] == f"{src_ov['kpis']['total_customers']:,}"
    assert ov_kpis["Observed Churn Rate"] == src_ov["kpis"]["observed_churn_pct"]

    ch = client.get("/api/reports/churn", headers=headers).json()
    ch_kpis = {k["label"]: k["value"] for k in ch["kpis"]}
    assert ch_kpis["Observed Churned"] == "386"
    assert ch_kpis["Observed Retained"] == "1,532"

    rk = client.get("/api/reports/risk", headers=headers).json()
    rk_kpis = {k["label"]: k["value"] for k in rk["kpis"]}
    assert rk_kpis["High Risk (>=60%)"] == "449"
    assert rk_kpis["High-Value, High-Risk (P1)"] == "43"
    assert len(rk["table_rows"]) == 1918

    val = client.get("/api/reports/value", headers=headers).json()
    val_kpis = {k["label"]: k["value"] for k in val["kpis"]}
    assert val_kpis["Total Historical Revenue"] == "$19,240,623"

    mod = client.get("/api/reports/model", headers=headers).json()
    mod_kpis = {k["label"]: k["value"] for k in mod["kpis"]}
    assert mod_kpis["Accuracy"] == "69.01%"
    assert mod_kpis["Precision (Churned)"] == "34.78%"
    assert mod_kpis["Recall (Churned)"] == "62.34%"
    assert mod_kpis["F1-Score"] == "44.65%"
    assert mod_kpis["ROC-AUC"] == "69.88%"


def test_7_to_9_retention_imports_empty_states_and_filters():
    headers = _login("retention.manager", "RetentionMgr2026!")

    # Empty date filter window returns honest 0 & empty state
    ret_empty = client.get(
        "/api/reports/retention?date_from=2099-01-01&date_to=2099-01-31",
        headers=headers,
    )
    assert ret_empty.status_code == 200
    assert ret_empty.json()["is_empty"] is True
    assert ret_empty.json()["kpis"][0]["value"] == "0"

    # Malformed date rejected cleanly
    bad_date = client.get("/api/reports/retention?date_from=not-a-date", headers=headers)
    assert bad_date.status_code == 400

    # Seed temporary operational task to verify live retention report + cleanup
    task_id = f"TASK-RPT-{uuid.uuid4().hex[:6].upper()}"
    storage = get_import_storage()
    now = datetime.now(timezone.utc)
    due = (now - timedelta(days=2)).date()
    con = storage.connect()
    try:
        con.execute(
            """
            INSERT INTO retention_tasks (
                task_id, source_type, organization_id, batch_id, prediction_run_id,
                title, description, task_type, priority, status, assigned_to, created_by,
                due_date, outcome, created_at, updated_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                task_id, "baseline", 409, None, None,
                "=SUM(1+1) Formula Check Title", "Desc", "Renewal Discussion", "High", "Pending",
                "retention.manager", "admin", due, None, now, now, None,
            ],
        )

        ret_live = client.get("/api/reports/retention", headers=headers).json()
        assert ret_live["is_empty"] is False
        assert any(r["task_id"] == task_id for r in ret_live["table_rows"])

        # CSV export must sanitize formula-injected title!
        exp_csv = client.post(
            "/api/reports/export/csv",
            headers=headers,
            json={"report_type": "retention"},
        )
        assert exp_csv.status_code == 200
        assert "'=SUM(1+1)" in exp_csv.text

        # Imports report accessible & valid
        imp_res = client.get("/api/reports/imports", headers=headers)
        assert imp_res.status_code == 200
    finally:
        con.execute("DELETE FROM retention_tasks WHERE task_id = ?", [task_id])
        con.close()


def test_10_to_14_pdf_and_csv_exports_rbac_and_large_cohort():
    headers = _login("retention.manager", "RetentionMgr2026!")

    # Filtered Risk CSV export matches filtered count exactly (43 Priority 1 rows)
    csv_res = client.post(
        "/api/reports/export/csv",
        headers=headers,
        json={"report_type": "risk", "risk_category": "High", "value_tier": "High"},
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    lines = [row for row in csv.reader(io.StringIO(csv_res.text)) if row]
    # Header row is after 5 metadata lines + 6 KPIs + 1 KPI header
    assert any(r[0] == "Org ID" for r in lines)
    data_start = next(i for i, r in enumerate(lines) if r[0] == "Org ID") + 1
    assert len(lines[data_start:]) == 43

    # Full 1,918-row large Risk CSV export completes cleanly
    large_csv = client.post(
        "/api/reports/export/csv",
        headers=headers,
        json={"report_type": "risk"},
    )
    assert large_csv.status_code == 200
    large_lines = [row for row in csv.reader(io.StringIO(large_csv.text)) if row]
    l_start = next(i for i, r in enumerate(large_lines) if r[0] == "Org ID") + 1
    assert len(large_lines[l_start:]) == 1918

    # Branded multi-page PDF export across reports
    for r_type in ("overview", "churn", "risk", "value", "model", "retention"):
        pdf_res = client.post(
            "/api/reports/export/pdf",
            headers=headers,
            json={"report_type": r_type},
        )
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF-")
        assert len(pdf_res.content) > 5000

    # Unauthorized export denied
    assert client.post("/api/reports/export/csv", json={"report_type": "overview"}).status_code == 401
    assert client.post("/api/reports/export/pdf", json={"report_type": "overview"}).status_code == 401

    # Model untouched
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == EXPECTED_CHURN_MODEL_SHA256
