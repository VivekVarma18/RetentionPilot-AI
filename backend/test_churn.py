import sys
import os
sys.path.insert(0, os.path.abspath("backend"))

from fastapi.testclient import TestClient
from app.main import app

def test_churn_api():
    client = TestClient(app)
    login = client.post("/api/auth/login", data={"username": "admin", "password": "RetentionAdmin2026!"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    print("=" * 70)
    print("RUNNING CHURN ANALYSIS BACKEND TEST SUITE")
    print("=" * 70)

    # 1. Test GET /api/churn/summary
    response = client.get("/api/churn/summary", headers=headers)
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    data = response.json()

    kpis = data["kpis"]
    print(">>> 1. Verifying Churn KPIs...")
    assert kpis["total_customers"] == 1918
    assert kpis["churned_customers"] == 386
    assert kpis["retained_customers"] == 1532
    assert kpis["observed_churn_pct"] == "20.13%"
    assert kpis["average_customer_tenure_days"] == 515.4
    assert kpis["average_customer_tenure_formatted"] == "515 days"
    print(f"   [PASS] Churned: {kpis['churned_customers']}, Retained: {kpis['retained_customers']}, Rate: {kpis['observed_churn_pct']}, Avg Tenure: {kpis['average_customer_tenure_formatted']}")

    print(">>> 2. Verifying Industry Breakdown...")
    ind_map = {item["category"].lower(): item for item in data["by_industry"]}
    assert "media" in ind_map
    assert ind_map["media"]["churn_rate_pct"] == 31.01
    assert ind_map["media"]["churned"] == 49
    assert ind_map["media"]["total"] == 158
    assert ind_map["finance"]["churn_rate_pct"] == 16.06
    print("   [PASS] Industry breakdown matches exact ground truth (Media: 31.01%, Finance: 16.06%).")

    print(">>> 3. Verifying Plan Tier Breakdown...")
    plan_map = {item["category"].lower(): item for item in data["by_plan_tier"]}
    assert plan_map["team"]["churn_rate_pct"] == 22.43
    assert plan_map["free"]["churn_rate_pct"] == 21.74
    assert plan_map["enterprise"]["churn_rate_pct"] == 17.37
    print("   [PASS] Plan tier breakdown verified (Team: 22.43%, Enterprise: 17.37%).")

    print(">>> 4. Verifying Subscription Age Bands...")
    sub_map = {item["category"]: item for item in data["by_subscription_age"]}
    assert sub_map["< 3 Months"]["churn_rate_pct"] == 38.05
    assert sub_map["< 3 Months"]["churned"] == 207
    assert sub_map["12+ Months"]["churn_rate_pct"] == 7.92
    assert sub_map["12+ Months"]["churned"] == 35
    print("   [PASS] Subscription age bands verified (<3mo: 38.05%, >12mo: 7.92%).")

    print(">>> 5. Verifying Customer Engagement Bands...")
    eng_map = {item["category"]: item for item in data["by_engagement"]}
    assert "Medium (50-80%)" in eng_map
    assert eng_map["Low (<50%)"]["churn_rate_pct"] == 31.48
    assert eng_map["Low (<50%)"]["churned"] == 85
    assert eng_map["Medium (50-80%)"]["churn_rate_pct"] == 12.98
    assert eng_map["Medium (50-80%)"]["churned"] == 17
    assert eng_map["High (≥80%)"]["churn_rate_pct"] == 18.72
    assert eng_map["High (≥80%)"]["churned"] == 284
    total_eng = sum(item["total"] for item in data["by_engagement"])
    assert total_eng == 1918
    print("   [PASS] Engagement bands verified (Low: 31.48%, Medium: 12.98%, High: 18.72%, Total=1,918).")

    print(">>> 5b. Verifying Company Size Mutual Exclusivity...")
    emp_map = {item["category"]: item for item in data["by_employee_band"]}
    total_emp = sum(item["total"] for item in data["by_employee_band"])
    assert total_emp == 1918
    assert emp_map["1000+"]["total"] == 93
    assert emp_map["201-1000"]["total"] == 272
    assert emp_map["51-200"]["total"] == 444
    assert emp_map["11-50"]["total"] == 581
    assert emp_map["1-10"]["total"] == 528
    print("   [PASS] Company size bands verified mutually exclusive (Total=1,918, 1000+: 93, 201-1000: 272).")

    print(">>> 6. Verifying Investigation List...")
    customers = data["customers"]
    assert len(customers) == 1918
    # top customers should be churned (actual_churn == 1)
    assert customers[0]["actual_churn"] == 1
    assert customers[0]["churn_status"] == "Churned"
    print(f"   [PASS] Customer investigation table: {len(customers)} accounts loaded, sorted by churn status.")

    print(">>> 7. Testing Dynamic Slicing (industry=media, plan_tier=team)...")
    res_filtered = client.get("/api/churn/summary?industry=media&plan_tier=team", headers=headers)
    assert res_filtered.status_code == 200
    filt_data = res_filtered.json()
    assert filt_data["kpis"]["total_customers"] == 44
    assert filt_data["kpis"]["churned_customers"] == 15
    print(f"   [PASS] Dynamic slice verified: Media + Team has {filt_data['kpis']['total_customers']} accounts, {filt_data['kpis']['churned_customers']} churned ({filt_data['kpis']['observed_churn_pct']}).")

    print("=" * 70)
    print("ALL CHURN ANALYSIS BACKEND TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    test_churn_api()
