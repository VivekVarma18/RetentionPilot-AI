import sys
import os
import json

# Add backend directory to sys.path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from fastapi.testclient import TestClient
from app.main import app
from app.config import GROUND_TRUTH

client = TestClient(app)

def _auth_headers():
    r = client.post("/api/auth/login", data={"username": "admin", "password": "RetentionAdmin2026!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

def test_health():
    print(">>> 1. Testing GET /api/health ...")
    resp = client.get("/api/health")
    assert resp.status_code == 200, f"Health check failed: {resp.status_code}"
    data = resp.json()
    print("Health response:", json.dumps(data, indent=2))
    assert data["status"] == "healthy"
    assert data["cohort_size"] == 1918
    assert data["ground_truth_aligned"] is True
    assert data["model_loaded"] is True
    print("   [PASS] Health check verified.")

def test_filter_options():
    print("\n>>> 2. Testing GET /api/overview/filters ...")
    resp = client.get("/api/overview/filters", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    print(f"Filter options: {len(data['industries'])} industries, {len(data['plan_tiers'])} plan tiers, {len(data['risk_categories'])} risk categories, {len(data['value_tiers'])} value tiers")
    print("   Industries:", data["industries"][:5], "...")
    print("   Plan tiers:", data["plan_tiers"])
    print("   Risk categories:", data["risk_categories"])
    print("   Value tiers:", data["value_tiers"])
    assert "retail" in [x.lower() for x in data["industries"]]
    assert "business" in [x.lower() for x in data["plan_tiers"]]
    print("   [PASS] Filter options verified.")

def test_executive_kpis():
    print("\n>>> 3. Testing GET /api/overview/kpis against Ground Truth ...")
    resp = client.get("/api/overview/kpis", headers=_auth_headers())
    assert resp.status_code == 200
    kpis = resp.json()
    print("Executive KPIs:")
    print(json.dumps(kpis, indent=2))

    # Strict ground truth checks
    print("\n--- Verifying Exact Ground Truth Rules ---")
    assert kpis["total_customers"] == 1918, f"Expected 1918, got {kpis['total_customers']}"
    print(f"   [OK] Total customers = {kpis['total_customers']} (Expected: 1,918)")

    assert kpis["churned_customers"] == 386, f"Expected 386, got {kpis['churned_customers']}"
    print(f"   [OK] Churned customers = {kpis['churned_customers']} (Expected: 386)")

    assert kpis["retained_customers"] == 1532, f"Expected 1532, got {kpis['retained_customers']}"
    print(f"   [OK] Retained customers = {kpis['retained_customers']} (Expected: 1,532)")

    assert kpis["observed_churn_pct"] == "20.13%", f"Expected 20.13%, got {kpis['observed_churn_pct']}"
    print(f"   [OK] Observed churn rate = {kpis['observed_churn_pct']} (Expected: 20.13%)")

    assert kpis["high_risk_customers"] == 449, f"Expected 449, got {kpis['high_risk_customers']}"
    print(f"   [OK] High-risk customers = {kpis['high_risk_customers']} (Expected: 449)")

    assert kpis["priority1_customers"] == 43, f"Expected 43, got {kpis['priority1_customers']}"
    print(f"   [OK] Priority 1 customers = {kpis['priority1_customers']} (Expected: 43)")

    assert abs(kpis["historical_paid_revenue"] - 19240623.0) < 1.0, f"Revenue mismatch: {kpis['historical_paid_revenue']}"
    print(f"   [OK] Historical paid revenue = ${kpis['historical_paid_revenue']:,.2f} ({kpis['historical_paid_revenue_formatted']}) (Expected: $19,240,623)")

    assert kpis["average_churn_probability_pct"] == "43.81%", f"Expected 43.81%, got {kpis['average_churn_probability_pct']}"
    print(f"   [OK] Average churn probability = {kpis['average_churn_probability_pct']} (Expected: 43.81%)")

def test_executive_summary_charts_and_p1():
    print("\n>>> 4. Testing GET /api/overview/summary ...")
    resp = client.get("/api/overview/summary", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()

    print("\nRisk Distribution:")
    for r in data["risk_distribution"]:
        print(f"   - {r['name']:6}: {r['value']:4} accounts ({r['percentage']}%) | color: {r['color']}")
    # Check Low=507, Medium=962, High=449
    risk_dict = {r["name"]: r["value"] for r in data["risk_distribution"]}
    assert risk_dict["Low"] == 507
    assert risk_dict["Medium"] == 962
    assert risk_dict["High"] == 449
    print("   [PASS] Risk distribution matches exact ground truth (Low: 507, Med: 962, High: 449)")

    print("\nPriority Groups:")
    for p in data["priority_groups"]:
        print(f"   - {p['name']:10}: {p['value']:4} accounts ({p['percentage']}%) | color: {p['color']}")
    prio_dict = {p["name"]: p["value"] for p in data["priority_groups"]}
    assert prio_dict["Priority 1"] == 43
    assert prio_dict["Priority 2"] == 843
    assert prio_dict["Priority 3"] == 1032
    print("   [PASS] Priority groups match exact ground truth (P1: 43, P2: 843, P3: 1,032)")

    print("\nObserved Churn Status:")
    for c in data["churn_status"]:
        print(f"   - {c['name']:10}: {c['value']:4} accounts ({c['percentage']}%) | color: {c['color']}")
    churn_dict = {c["name"]: c["value"] for c in data["churn_status"]}
    assert churn_dict["Retained"] == 1532
    assert churn_dict["Churned"] == 386
    print("   [PASS] Churn status matches exact ground truth (Retained: 1,532, Churned: 386)")

    print(f"\nTop Priority 1 Action List: {len(data['top_priority1_customers'])} accounts returned")
    top3 = data["top_priority1_customers"][:3]
    for c in top3:
        print(f"   Customer {c['organization_id']}: {c['industry']} ({c['plan_tier']}) - Churn Prob: {c['churn_probability_pct']} - Revenue: {c['historical_paid_revenue_formatted']}")
    assert data["top_priority1_customers"][0]["organization_id"] == 409
    assert data["top_priority1_customers"][0]["churn_probability_pct"] == "86.0%"
    print("   [PASS] Top P1 customer verified: ID 409 (86.0% churn probability, $16,320 revenue)")

    print("\nExecutive Insights Callout:")
    ins = data["insights"]
    print(f"   Priority 1 Count: {ins['priority1_count']}")
    print(f"   Revenue at Risk:  {ins['priority1_revenue_formatted']} ({ins['priority1_revenue_share_pct']}% of total)")
    print(f"   Avg Churn Prob:   {ins['priority1_avg_churn_prob_pct']}")
    print(f"   Recommendation:   {ins['recommendation']}")
    assert ins["priority1_count"] == 43
    assert abs(ins["priority1_revenue_at_risk"] - 893289.0) < 1.0
    assert ins["priority1_avg_churn_prob_pct"] == "66.90%"
    print("   [PASS] Insights verified: 43 accounts, $893,289 revenue at risk, 66.90% avg churn probability.")

def test_filtered_slice():
    print("\n>>> 5. Testing Dynamic Filtering: GET /api/overview/summary?industry=retail&plan_tier=business ...")
    resp = client.get("/api/overview/summary?industry=retail&plan_tier=business", headers=_auth_headers())
    assert resp.status_code == 200
    data = resp.json()
    k = data["kpis"]
    print(f"Filtered slice (retail + business): Total={k['total_customers']}, Churned={k['churned_customers']} ({k['observed_churn_pct']}), P1={k['priority1_customers']}, Revenue={k['historical_paid_revenue_formatted']}")
    assert k["total_customers"] > 0
    assert k["total_customers"] < 1918
    print("   [PASS] Dynamic filtering verified.")

if __name__ == "__main__":
    print("=================================================================")
    print("RUNNING PHASE 1 FASTAPI BACKEND TEST SUITE")
    print("=================================================================")
    test_health()
    test_filter_options()
    test_executive_kpis()
    test_executive_summary_charts_and_p1()
    test_filtered_slice()
    print("\n=================================================================")
    print("ALL PHASE 1 BACKEND TESTS PASSED SUCCESSFULLY!")
    print("=================================================================")
