import sys
import os

# Set stdout encoding for Windows console
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Add parent directory to path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def _auth_headers():
    r = client.post("/api/auth/login", data={"username": "admin", "password": "RetentionAdmin2026!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

def test_risk_summary_ground_truth():
    response = client.get("/api/risk/summary", headers=_auth_headers())
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()

    kpis = data["kpis"]
    print("Testing Risk KPIs...")
    assert kpis["total_customers"] == 1918, f"Expected 1918, got {kpis['total_customers']}"
    assert kpis["high_risk_customers"] == 449, f"Expected 449, got {kpis['high_risk_customers']}"
    assert kpis["medium_risk_customers"] == 962, f"Expected 962, got {kpis['medium_risk_customers']}"
    assert kpis["low_risk_customers"] == 507, f"Expected 507, got {kpis['low_risk_customers']}"
    assert kpis["priority1_customers"] == 43, f"Expected 43, got {kpis['priority1_customers']}"
    assert kpis["priority2_customers"] == 843, f"Expected 843, got {kpis['priority2_customers']}"
    assert kpis["priority3_customers"] == 1032, f"Expected 1032, got {kpis['priority3_customers']}"
    assert kpis["high_value_customers"] == 480, f"Expected 480, got {kpis['high_value_customers']}"
    assert "43.81%" in kpis["average_churn_probability_pct"], f"Expected 43.81%, got {kpis['average_churn_probability_pct']}"

    # Verify Risk Distribution
    risk_dist = {seg["name"]: seg["value"] for seg in data["risk_distribution"]}
    assert risk_dist["High"] == 449
    assert risk_dist["Medium"] == 962
    assert risk_dist["Low"] == 507

    # Verify Priority Breakdown
    p_breakdown = {seg["name"]: seg["value"] for seg in data["priority_breakdown"]}
    assert p_breakdown["Priority 1"] == 43
    assert p_breakdown["Priority 2"] == 843
    assert p_breakdown["Priority 3"] == 1032

    # Verify Risk by Value Tier
    vt_breakdown = {item["category"]: item for item in data["risk_by_value_tier"]}
    assert vt_breakdown["High"]["high"] == 43
    assert vt_breakdown["High"]["medium"] == 224
    assert vt_breakdown["High"]["low"] == 213
    assert vt_breakdown["High"]["total"] == 480

    assert vt_breakdown["Medium"]["high"] == 107
    assert vt_breakdown["Medium"]["medium"] == 264
    assert vt_breakdown["Medium"]["low"] == 108
    assert vt_breakdown["Medium"]["total"] == 479

    assert vt_breakdown["Low"]["high"] == 299
    assert vt_breakdown["Low"]["medium"] == 474
    assert vt_breakdown["Low"]["low"] == 186
    assert vt_breakdown["Low"]["total"] == 959

    # Verify Customer List
    customers = data["customers"]
    assert len(customers) == 1918, f"Expected 1918 customers, got {len(customers)}"
    first = customers[0]
    assert "organization_id" in first
    assert "predicted_churn_probability" in first
    assert "value_tier" in first
    assert "priority_group" in first
    assert first["predicted_churn_probability"] >= customers[-1]["predicted_churn_probability"], "Customers should be sorted descending by risk"

    # Verify Protocols & Methodology
    assert len(data["protocols"]) == 3
    assert "Priority 1" in data["protocols"][0]["priority_tier"]
    assert data["methodology"]["risk_definition"] != ""
    assert data["methodology"]["revenue_vs_clv"] != ""

    print("Ground truth validation passed!")

def test_risk_filtering():
    print("Testing dynamic filtering...")
    hdrs = _auth_headers()
    # Filter by risk_category=High
    res = client.get("/api/risk/summary?risk_category=High", headers=hdrs)
    assert res.status_code == 200
    d = res.json()
    assert d["kpis"]["total_customers"] == 449
    assert d["kpis"]["high_risk_customers"] == 449
    assert d["kpis"]["medium_risk_customers"] == 0
    assert d["kpis"]["low_risk_customers"] == 0

    # Filter by priority_group=Priority 1
    res = client.get("/api/risk/summary?priority_group=Priority 1", headers=hdrs)
    assert res.status_code == 200
    d = res.json()
    assert d["kpis"]["total_customers"] == 43
    assert d["kpis"]["priority1_customers"] == 43

    # Filter by industry=software
    res = client.get("/api/risk/summary?industry=software", headers=hdrs)
    assert res.status_code == 200
    d = res.json()
    assert d["kpis"]["total_customers"] > 0
    for c in d["customers"]:
        assert c["industry"].lower() == "software"

    print("Dynamic filtering passed!")

if __name__ == "__main__":
    test_risk_summary_ground_truth()
    test_risk_filtering()
    print("ALL RISK TESTS PASSED SUCCESSFULLY!")
