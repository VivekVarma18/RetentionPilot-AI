import os
import sys
sys.path.insert(0, os.path.abspath('backend'))
import json
import urllib.request
import urllib.parse
from app.services.overview_service import OverviewService

def test_page1_data_integrity():
    print("=" * 70)
    print("RUNNING PAGE 1 COMPREHENSIVE DATA & LOGIC VERIFICATION")
    print("=" * 70)

    # 1. Test Unfiltered Ground Truth
    overview = OverviewService.get_executive_overview()
    kpis = overview.kpis
    insights = overview.insights
    p1_custs = overview.top_priority1_customers

    print(">>> 1. Verifying 6 Standardized KPIs...")
    assert kpis.total_customers == 1918, f"Expected 1918, got {kpis.total_customers}"
    assert kpis.churned_customers == 386, f"Expected 386, got {kpis.churned_customers}"
    assert kpis.retained_customers == 1532, f"Expected 1532, got {kpis.retained_customers}"
    assert kpis.observed_churn_pct == "20.13%", f"Expected 20.13%, got {kpis.observed_churn_pct}"
    assert kpis.high_risk_customers == 449, f"Expected 449, got {kpis.high_risk_customers}"
    assert kpis.priority1_customers == 43, f"Expected 43, got {kpis.priority1_customers}"
    assert kpis.historical_paid_revenue == 19240623.0, f"Expected 19240623, got {kpis.historical_paid_revenue}"
    assert kpis.average_churn_probability_pct == "43.81%", f"Expected 43.81%, got {kpis.average_churn_probability_pct}"
    print("   [PASS] All 6 KPIs match ground truth exactly.")

    print(">>> 2. Verifying 3 Analytical Charts...")
    risk_dict = {s.name: s.value for s in overview.risk_distribution}
    assert risk_dict == {"Low": 507, "Medium": 962, "High": 449}, f"Unexpected risk dict: {risk_dict}"
    print("   [PASS] Risk Distribution: Low=507, Medium=962, High=449")

    prio_dict = {s.name: s.value for s in overview.priority_groups}
    assert prio_dict == {"Priority 1": 43, "Priority 2": 843, "Priority 3": 1032}, f"Unexpected prio dict: {prio_dict}"
    print("   [PASS] Priority Groups: P1=43, P2=843, P3=1,032")

    churn_dict = {s.name: s.value for s in overview.churn_status}
    assert churn_dict == {"Retained": 1532, "Churned": 386}, f"Unexpected churn dict: {churn_dict}"
    print("   [PASS] Observed Churn: Retained=1,532, Churned=386")

    print(">>> 3. Verifying Priority 1 Customer Directory...")
    assert len(p1_custs) == 43, f"Expected 43 Priority 1 customers, got {len(p1_custs)}"
    top_cust = p1_custs[0]
    assert top_cust.organization_id == 409, f"Expected top customer 409, got {top_cust.organization_id}"
    assert top_cust.churn_probability_pct == "86.0%", f"Expected 86.0%, got {top_cust.churn_probability_pct}"
    assert top_cust.historical_paid_revenue == 16320.0, f"Expected 16320, got {top_cust.historical_paid_revenue}"
    assert top_cust.industry == "Retail", f"Expected Retail, got {top_cust.industry}"
    assert top_cust.plan_tier == "Business", f"Expected Business, got {top_cust.plan_tier}"
    print(f"   [PASS] Top customer verified: #{top_cust.organization_id} ({top_cust.industry}, {top_cust.plan_tier}) - {top_cust.churn_probability_pct} - ${top_cust.historical_paid_revenue:,.0f}")

    print(">>> 4. Verifying Executive Strategic Insights...")
    assert insights.priority1_count == 43
    assert insights.priority1_revenue_at_risk == 893289.0
    assert insights.priority1_revenue_formatted == "$893,289"
    assert insights.priority1_revenue_share_pct == 4.64
    assert insights.priority1_avg_churn_prob_pct == "66.90%"
    print(f"   [PASS] Insights verified: 43 accounts, $893,289 revenue at risk ({insights.priority1_revenue_share_pct}%), 66.90% avg churn prob")

    print(">>> 5. Testing Slicers / Dynamic Filter Combinations...")
    # Slicer A: Industry = retail
    retail_view = OverviewService.get_executive_overview(industry="retail")
    assert retail_view.kpis.total_customers == 258
    assert retail_view.kpis.churned_customers == 48
    print(f"   [PASS] Slicer Industry=retail: {retail_view.kpis.total_customers} accounts, {retail_view.kpis.churned_customers} churned")

    # Slicer B: Risk Category = High
    high_risk_view = OverviewService.get_executive_overview(risk_category="High")
    assert high_risk_view.kpis.total_customers == 449
    assert high_risk_view.kpis.priority1_customers == 43
    print(f"   [PASS] Slicer Risk=High: {high_risk_view.kpis.total_customers} accounts, P1={high_risk_view.kpis.priority1_customers}")

    # Slicer C: Edge Case - Impossible combination (industry='nonexistent')
    empty_view = OverviewService.get_executive_overview(industry="nonexistent")
    assert empty_view.kpis.total_customers == 0
    assert empty_view.kpis.historical_paid_revenue_formatted == "$0.00"
    assert len(empty_view.top_priority1_customers) == 0
    print(f"   [PASS] Edge case empty slice handled gracefully: total={empty_view.kpis.total_customers}, revenue={empty_view.kpis.historical_paid_revenue_formatted}")

    print("=" * 70)
    print("ALL PAGE 1 DATA & LOGIC TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    test_page1_data_integrity()
