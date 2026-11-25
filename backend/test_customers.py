"""Dedicated test suite for RetentionPilot AI Phase 2: Customer Management."""
import os
import sys

sys.path.insert(0, os.path.abspath("backend"))

import pandas as pd
from starlette.testclient import TestClient
from app.main import app


def _get_auth_headers(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed for {username}: {resp.text}"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_customers_requires_auth():
    client = TestClient(app)
    resp = client.get("/api/customers")
    assert resp.status_code == 401
    resp_detail = client.get("/api/customers/409")
    assert resp_detail.status_code == 401


def test_customers_cohort_count_and_kpis():
    client = TestClient(app)
    headers = _get_auth_headers(client, "admin", "RetentionAdmin2026!")

    resp = client.get("/api/customers", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["total"] == 1918
    assert data["kpis"]["total_customers"] == 1918
    assert data["kpis"]["high_risk_customers"] == 449
    assert data["kpis"]["priority1_customers"] == 43
    assert data["kpis"]["average_churn_probability_pct"] == "43.81%"
    assert abs(data["kpis"]["historical_paid_revenue"] - 19240623.0) < 1.0
    assert len(data["items"]) == 25  # default page_size


def test_customers_accessible_by_retention_manager():
    client = TestClient(app)
    headers = _get_auth_headers(client, "retention.manager", "RetentionMgr2026!")

    resp = client.get("/api/customers?page_size=10", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 1918
    assert len(resp.json()["items"]) == 10


def test_customers_search():
    client = TestClient(app)
    headers = _get_auth_headers(client, "admin", "RetentionAdmin2026!")

    # Search by Organization ID (with and without #)
    resp = client.get("/api/customers?search=409", headers=headers)
    assert resp.status_code == 200
    ids = [r["organization_id"] for r in resp.json()["items"]]
    assert 409 in ids

    resp_hash = client.get("/api/customers?search=%231877", headers=headers)
    assert resp_hash.status_code == 200
    assert any(r["organization_id"] == 1877 for r in resp_hash.json()["items"])

    # Search by industry/country text
    resp_media = client.get("/api/customers?search=media", headers=headers)
    assert resp_media.status_code == 200
    assert resp_media.json()["total"] == 158


def test_customers_combined_filters():
    client = TestClient(app)
    headers = _get_auth_headers(client, "admin", "RetentionAdmin2026!")

    # Priority 1 must match 43 accounts
    resp_p1 = client.get("/api/customers?priority_group=Priority%201", headers=headers)
    assert resp_p1.status_code == 200
    assert resp_p1.json()["total"] == 43

    # Combine all 5 filters together
    resp_combo = client.get(
        "/api/customers?industry=retail&plan_tier=business&risk_category=High&value_tier=High&priority_group=Priority%201",
        headers=headers,
    )
    assert resp_combo.status_code == 200
    combo_data = resp_combo.json()
    assert combo_data["total"] > 0
    for item in combo_data["items"]:
        assert item["industry"].lower() == "retail"
        assert item["plan_tier"].lower() == "business"
        assert item["risk_category"] == "High"
        assert item["value_tier"] == "High"
        assert item["priority_group"].startswith("Priority 1")

    # Conflicting filter combination -> graceful empty slice (Low risk + Priority 1 is impossible)
    resp_empty = client.get(
        "/api/customers?risk_category=Low&priority_group=Priority%201",
        headers=headers,
    )
    assert resp_empty.status_code == 200
    assert resp_empty.json()["total"] == 0
    assert resp_empty.json()["items"] == []


def test_customers_sorting():
    client = TestClient(app)
    headers = _get_auth_headers(client, "admin", "RetentionAdmin2026!")

    # Descending predicted churn probability
    resp_prob = client.get(
        "/api/customers?sort_by=predicted_churn_probability&sort_order=desc&page_size=10",
        headers=headers,
    )
    assert resp_prob.status_code == 200
    probs = [r["predicted_churn_probability"] for r in resp_prob.json()["items"]]
    assert probs == sorted(probs, reverse=True)
    assert probs[0] >= 0.90

    # Descending historical paid revenue
    resp_rev = client.get(
        "/api/customers?sort_by=historical_paid_revenue&sort_order=desc&page_size=10",
        headers=headers,
    )
    assert resp_rev.status_code == 200
    revs = [r["historical_paid_revenue"] for r in resp_rev.json()["items"]]
    assert revs == sorted(revs, reverse=True)
    assert revs[0] > 13196


def test_customers_pagination_no_duplicates_or_omissions():
    client = TestClient(app)
    headers = _get_auth_headers(client, "admin", "RetentionAdmin2026!")

    collected_ids = []
    page = 1
    while True:
        resp = client.get(
            f"/api/customers?sort_by=predicted_churn_probability&sort_order=desc&page={page}&page_size=100",
            headers=headers,
        )
        assert resp.status_code == 200
        payload = resp.json()
        batch_ids = [row["organization_id"] for row in payload["items"]]
        collected_ids.extend(batch_ids)
        if page >= payload["total_pages"]:
            break
        page += 1

    assert len(collected_ids) == 1918
    assert len(set(collected_ids)) == 1918


def test_customer_profile_matches_source_data():
    client = TestClient(app)
    headers = _get_auth_headers(client, "admin", "RetentionAdmin2026!")

    # Verify against canonical CSV
    csv_df = pd.read_csv("customer_churn_clv/customer_prioritization.csv")
    row_409 = csv_df[csv_df["organization_id"] == 409].iloc[0]

    resp = client.get("/api/customers/409", headers=headers)
    assert resp.status_code == 200
    profile = resp.json()

    assert profile["organization_id"] == 409
    assert profile["industry"].lower() == str(row_409["industry"]).lower()
    assert profile["plan_tier"].lower() == str(row_409["plan_tier"]).lower()
    assert profile["customer_tenure_days"] == int(row_409["customer_tenure_days"])
    assert profile["subscription_age_days"] == int(row_409["subscription_age_days"])
    assert profile["historical_paid_revenue"] == float(row_409["historical_paid_revenue"])
    assert profile["historical_paid_revenue_formatted"] == "$16,320"
    assert profile["churn_probability_pct"] == "86.0%"
    assert profile["risk_category"] == "High"
    assert profile["value_tier"] == "High"
    assert profile["priority_group"] == "Priority 1 - High Risk, High Value"
    assert profile["total_users"] is not None and profile["total_users"] > 0

    # Transparency & non-fabrication notes
    assert "clv" in profile["revenue_vs_clv_note"].lower()
    assert "historical paid revenue" in profile["revenue_vs_clv_note"].lower()
    assert "not precomputed" in profile["shap_availability_note"].lower()
    assert "not represent a guaranteed cancellation" in profile["prediction_note"].lower()

    # Non-existent ID returns 404
    resp_404 = client.get("/api/customers/9999999", headers=headers)
    assert resp_404.status_code == 404
