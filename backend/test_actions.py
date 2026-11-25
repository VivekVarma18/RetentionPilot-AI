"""Dedicated test suite for RetentionPilot AI Phase 5: Retention Action Center."""
import hashlib
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from starlette.testclient import TestClient

sys.path.insert(0, os.path.abspath("backend"))

import app.import_storage as import_storage_mod
from app.auth import create_access_token
from app.config import CSV_ML, CSV_PRIORITIZATION, MODEL_PATH
from app.import_storage import ImportStorage
from app.main import app
from app.services.action_service import ActionService
from app.services.import_service import MODEL_FEATURES


@pytest.fixture(autouse=True)
def isolated_operational_db(tmp_path: Path):
    test_db = tmp_path / "test_phase5_ops.duckdb"
    prev = import_storage_mod._default_storage
    import_storage_mod._default_storage = ImportStorage(test_db)
    yield import_storage_mod._default_storage
    import_storage_mod._default_storage = prev


def _login_headers(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_imported_batch_and_prediction(client: TestClient, headers: dict, org_ids=(409, 770001)):
    ml_df = pd.read_csv(CSV_ML).head(len(org_ids)).copy()
    ml_df.insert(0, "organization_id", list(org_ids))
    ml_df["historical_paid_revenue"] = [99999.0 if oid == 409 else 15000.0 for oid in org_ids]
    cols = ["organization_id"] + MODEL_FEATURES + ["historical_paid_revenue"]
    csv_bytes = ml_df[cols].to_csv(index=False).encode("utf-8")

    v = client.post(
        "/api/imports/validate",
        files={"file": ("phase5_imported.csv", csv_bytes, "text/csv")},
        headers=headers,
    ).json()
    c = client.post(
        "/api/imports/confirm",
        json={"validation_id": v["validation_id"], "duplicate_policy": "skip"},
        headers=headers,
    ).json()
    batch_id = c["batch_id"]

    r = client.post("/api/predictions/run", json={"batch_id": batch_id}, headers=headers).json()
    return batch_id, r["run_id"]


def test_1_to_3_create_baseline_imported_and_same_org_id_isolation():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    # Imported batch intentionally ALSO includes organization_id=409 (colliding ID with baseline)
    batch_id, run_id = _seed_imported_batch_and_prediction(client, headers, org_ids=(409, 770001))

    # 1. Task for baseline org #409 ($16,320 historical revenue in canonical cohort)
    r_base = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 409,
            "title": "Baseline executive renewal check-in",
            "description": "Review ticket backlog and seat adoption.",
            "task_type": "Renewal Discussion",
            "priority": "High",
            "assigned_to": "retention.manager",
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
        },
        headers=headers,
    )
    assert r_base.status_code == 201, r_base.text
    t_base = r_base.json()
    assert t_base["source_type"] == "baseline"
    assert t_base["batch_id"] is None

    # 2. Task for imported org #409 ($99,999 in imported batch)
    r_imp = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 409,
            "batch_id": batch_id,
            "prediction_run_id": run_id,
            "title": "Imported batch onboarding rescue",
            "task_type": "Follow-up Call",
            "priority": "Medium",
            "assigned_to": "admin",
            "due_date": (date.today() + timedelta(days=3)).isoformat(),
        },
        headers=headers,
    )
    assert r_imp.status_code == 201, r_imp.text
    t_imp = r_imp.json()
    assert t_imp["source_type"] == "imported"
    assert t_imp["batch_id"] == batch_id
    assert t_imp["prediction_run_id"] == run_id

    # 3. Verify zero collision between baseline #409 and imported #409
    d_base = client.get(f"/api/actions/tasks/{t_base['task_id']}", headers=headers).json()
    d_imp = client.get(f"/api/actions/tasks/{t_imp['task_id']}", headers=headers).json()
    assert d_base["customer"]["source_type"] == "baseline"
    assert d_base["customer"]["historical_paid_revenue_formatted"] == "$16,320"
    assert d_imp["customer"]["source_type"] == "imported"
    assert d_imp["customer"]["historical_paid_revenue_formatted"] == "$99,999"
    assert d_imp["linked_prediction"]["run_id"] == run_id


def test_4_and_5_invalid_customer_batch_and_run_references_rejected():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")
    batch_id, run_id = _seed_imported_batch_and_prediction(client, headers, org_ids=(771001,))
    other_batch_id, other_run_id = _seed_imported_batch_and_prediction(client, headers, org_ids=(771002,))

    due = (date.today() + timedelta(days=3)).isoformat()

    # Non-existent baseline customer
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 9999999,
            "title": "Missing baseline org",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 404

    # Baseline must not carry batch_id
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 409,
            "batch_id": batch_id,
            "title": "Bad baseline batch",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 400

    # Imported missing batch_id
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 771001,
            "title": "Missing batch",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 400

    # Non-existent batch
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 771001,
            "batch_id": "IMP-DOES-NOT-EXIST",
            "title": "Missing batch id",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 404

    # Organization not in batch
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 771002,
            "batch_id": batch_id,
            "title": "Wrong org for batch",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 404

    # Prediction run belongs to a different batch
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 771001,
            "batch_id": batch_id,
            "prediction_run_id": other_run_id,
            "title": "Mismatched prediction run",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 400

    # Non-existent prediction run
    assert client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 771001,
            "batch_id": batch_id,
            "prediction_run_id": "PRED-MISSING",
            "title": "Missing prediction run",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": due,
        },
        headers=headers,
    ).status_code == 404


def test_6_to_15_workflow_filters_pagination_interactions_overdue_and_metrics():
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")
    batch_id, run_id = _seed_imported_batch_and_prediction(client, headers, org_ids=(772001,))

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    next_week = (date.today() + timedelta(days=7)).isoformat()

    # Create 4 tasks covering overdue, on-track, resolved past-due (must NOT count overdue!), unsuccessful
    t1 = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 409,
            "title": "Past due open call",
            "task_type": "Follow-up Call",
            "priority": "High",
            "assigned_to": "retention.manager",
            "due_date": yesterday,
        },
        headers=headers,
    ).json()
    assert t1["is_overdue"] is True

    t2 = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 1877,
            "title": "Payment failure outreach",
            "task_type": "Payment Issue",
            "priority": "Medium",
            "assigned_to": "admin",
            "due_date": next_week,
        },
        headers=headers,
    ).json()
    assert t2["is_overdue"] is False

    t3 = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 772001,
            "batch_id": batch_id,
            "prediction_run_id": run_id,
            "title": "Past due resolved renewal",
            "task_type": "Renewal Discussion",
            "priority": "High",
            "assigned_to": "retention.manager",
            "due_date": yesterday,
        },
        headers=headers,
    ).json()

    t4 = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 2680,
            "title": "Cancellation debrief",
            "task_type": "Customer Feedback",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": yesterday,
        },
        headers=headers,
    ).json()

    # 8 & 9. Status transitions + outcome requirement
    assert client.patch(
        f"/api/actions/tasks/{t2['task_id']}/status",
        json={"status": "In Progress"},
        headers=headers,
    ).status_code == 200
    assert client.patch(
        f"/api/actions/tasks/{t2['task_id']}/status",
        json={"status": "Contacted"},
        headers=headers,
    ).status_code == 200

    # Terminal status without outcome -> 400
    assert client.patch(
        f"/api/actions/tasks/{t3['task_id']}/status",
        json={"status": "Resolved"},
        headers=headers,
    ).status_code == 400
    assert client.patch(
        f"/api/actions/tasks/{t4['task_id']}/status",
        json={"status": "Unsuccessful", "outcome": "   "},
        headers=headers,
    ).status_code == 400

    # Terminal status with outcome -> 200 AND excluded from overdue!
    res_t3 = client.patch(
        f"/api/actions/tasks/{t3['task_id']}/status",
        json={"status": "Resolved", "outcome": "Customer signed 12-month renewal."},
        headers=headers,
    )
    assert res_t3.status_code == 200
    assert res_t3.json()["is_overdue"] is False

    res_t4 = client.patch(
        f"/api/actions/tasks/{t4['task_id']}/status",
        json={"status": "Unsuccessful", "outcome": "Organization consolidated onto competitor."},
        headers=headers,
    )
    assert res_t4.status_code == 200
    assert res_t4.json()["is_overdue"] is False

    # Terminal task cannot revert status -> 409
    assert client.patch(
        f"/api/actions/tasks/{t3['task_id']}/status",
        json={"status": "Pending"},
        headers=headers,
    ).status_code == 409

    # 10. Reassignment
    re_resp = client.patch(
        f"/api/actions/tasks/{t1['task_id']}/assign",
        json={"assigned_to": "admin"},
        headers=headers,
    )
    assert re_resp.status_code == 200
    assert re_resp.json()["assigned_to"] == "admin"
    assert client.patch(
        f"/api/actions/tasks/{t1['task_id']}/assign",
        json={"assigned_to": "nonexistent.user"},
        headers=headers,
    ).status_code == 400

    # 11 & 12. Interactions appended chronologically & preserved
    i1 = client.post(
        f"/api/actions/tasks/{t1['task_id']}/interactions",
        json={
            "interaction_type": "Call",
            "interaction_date": "2026-11-24T09:00:00",
            "notes": "Initial discovery call completed.",
        },
        headers=headers,
    )
    assert i1.status_code == 201
    i2 = client.post(
        f"/api/actions/tasks/{t1['task_id']}/interactions",
        json={
            "interaction_type": "Email",
            "interaction_date": "2026-11-25T10:30:00",
            "notes": "Sent tailored adoption plan.",
        },
        headers=headers,
    )
    assert i2.status_code == 201
    ints = client.get(f"/api/actions/tasks/{t1['task_id']}/interactions", headers=headers).json()
    assert len(ints) == 2
    assert ints[0]["notes"] == "Initial discovery call completed."
    assert ints[1]["notes"] == "Sent tailored adoption plan."

    # 6 & 7. Pagination & combined filters
    p1 = client.get("/api/actions/tasks?page=1&page_size=2", headers=headers).json()
    p2 = client.get("/api/actions/tasks?page=2&page_size=2", headers=headers).json()
    assert p1["total"] == 4
    assert p1["total_pages"] == 2
    ids_p1 = {x["task_id"] for x in p1["items"]}
    ids_p2 = {x["task_id"] for x in p2["items"]}
    assert len(ids_p1 | ids_p2) == 4 and len(ids_p1 & ids_p2) == 0

    overdue_filtered = client.get("/api/actions/tasks?due_filter=overdue&priority=High", headers=headers).json()
    assert overdue_filtered["total"] == 1
    assert overdue_filtered["items"][0]["task_id"] == t1["task_id"]

    # 15. Dashboard KPIs & charts match actual records
    metrics = client.get("/api/actions/metrics", headers=headers).json()
    k = metrics["kpis"]
    assert k["total_tasks"] == 4
    assert k["total_open_tasks"] == 2  # t1 (Pending), t2 (Contacted)
    assert k["pending_tasks"] == 1
    assert k["in_progress_tasks"] == 0
    assert k["contacted_tasks"] == 1
    assert k["overdue_tasks"] == 1     # ONLY t1; t3 & t4 are terminal so excluded!
    assert k["resolved_tasks"] == 1
    assert k["unsuccessful_tasks"] == 1


def test_16_to_19_auth_rbac_prediction_and_baseline_immutability():
    client = TestClient(app)

    # 16. Unauthenticated -> 401
    assert client.get("/api/actions/tasks").status_code == 401
    assert client.get("/api/actions/metrics").status_code == 401
    assert client.get("/api/actions/assignees").status_code == 401

    # Unauthorized role -> 403
    from app.users import _USER_DB, User
    _USER_DB["viewer.only"] = User(
        username="viewer.only",
        hashed_password="unused",
        role="viewer",
        display_name="Viewer",
        email="v@retentionpilot.local",
    )
    try:
        tok = create_access_token({"sub": "viewer.only", "role": "viewer"})
        vh = {"Authorization": f"Bearer {tok}"}
        assert client.get("/api/actions/tasks", headers=vh).status_code == 403
        assert client.get("/api/actions/metrics", headers=vh).status_code == 403
    finally:
        _USER_DB.pop("viewer.only", None)

    # 17. Retention Manager login & access
    mgr_headers = _login_headers(client, "retention.manager", "RetentionMgr2026!")
    assert client.get("/api/actions/assignees", headers=mgr_headers).status_code == 200

    # 18. Prediction results remain unchanged after task & interaction operations
    batch_id, run_id = _seed_imported_batch_and_prediction(client, mgr_headers, org_ids=(773001, 773002))
    before_pred = client.get(f"/api/predictions/{run_id}/results", headers=mgr_headers).json()["items"]

    t = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "imported",
            "organization_id": 773001,
            "batch_id": batch_id,
            "prediction_run_id": run_id,
            "title": "Follow up predicted churn risk",
            "task_type": "Follow-up Call",
            "priority": "High",
            "assigned_to": "retention.manager",
            "due_date": (date.today() + timedelta(days=2)).isoformat(),
        },
        headers=mgr_headers,
    ).json()
    client.patch(
        f"/api/actions/tasks/{t['task_id']}/status",
        json={"status": "Resolved", "outcome": "Retained after proactive onboarding"},
        headers=mgr_headers,
    )
    after_pred = client.get(f"/api/predictions/{run_id}/results", headers=mgr_headers).json()["items"]
    assert before_pred == after_pred

    # 19. Canonical cohort remains 1,918 and active model SHA-256 unchanged
    assert len(pd.read_csv(CSV_PRIORITIZATION)) == 1918
    assert hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest() == "f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30"


def test_20_transaction_rollback_on_failure(monkeypatch):
    client = TestClient(app)
    headers = _login_headers(client, "admin", "RetentionAdmin2026!")

    def _boom_task(*_args, **_kwargs):
        raise RuntimeError("Simulated DB error on task insert")

    monkeypatch.setattr(ActionService, "_insert_task_row", staticmethod(_boom_task))
    resp = client.post(
        "/api/actions/tasks",
        json={
            "source_type": "baseline",
            "organization_id": 409,
            "title": "Should roll back",
            "task_type": "Other",
            "priority": "Low",
            "assigned_to": "admin",
            "due_date": (date.today() + timedelta(days=2)).isoformat(),
        },
        headers=headers,
    )
    assert resp.status_code == 500
    assert "rolled back" in resp.json()["detail"].lower()
    assert client.get("/api/actions/tasks", headers=headers).json()["total"] == 0
