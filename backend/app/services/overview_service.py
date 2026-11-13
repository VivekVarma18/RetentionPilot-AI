import pandas as pd
from typing import Optional, Dict, Any, List
from app.database import get_db
from app.config import PALETTE, GROUND_TRUTH
from app.schemas.dashboard import (
    FilterOptionsResponse,
    KPISummary,
    ChartSegment,
    Priority1Customer,
    ExecutiveInsights,
    ExecutiveOverviewResponse
)

class OverviewService:
    @staticmethod
    def get_filter_options() -> FilterOptionsResponse:
        df = get_db().get_cohort()
        return FilterOptionsResponse(
            industries=sorted([x for x in df["industry"].dropna().unique().tolist() if x]),
            plan_tiers=sorted([x for x in df["plan_tier"].dropna().unique().tolist() if x]),
            risk_categories=["Low", "Medium", "High"],
            value_tiers=["Low", "Medium", "High"],
            countries=sorted([x for x in df["country"].dropna().unique().tolist() if x]),
            employee_bands=sorted([x for x in df["employee_band"].dropna().unique().tolist() if x])
        )

    @staticmethod
    def get_executive_overview(
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None
    ) -> ExecutiveOverviewResponse:
        df = get_db().get_cohort()

        # Apply global filters dynamically
        if industry and industry.lower() != "all":
            df = df[df["industry"].str.lower() == industry.lower()]
        if plan_tier and plan_tier.lower() != "all":
            df = df[df["plan_tier"].str.lower() == plan_tier.lower()]
        if risk_category and risk_category.lower() != "all":
            df = df[df["risk_category"].str.lower() == risk_category.lower()]
        if value_tier and value_tier.lower() != "all":
            df = df[df["value_tier"].str.lower() == value_tier.lower()]

        total_customers = int(df.shape[0])

        # Handle empty filter slice gracefully
        if total_customers == 0:
            kpis = KPISummary(
                total_customers=0,
                observed_churn_rate=0.0,
                observed_churn_pct="0.00%",
                churned_customers=0,
                retained_customers=0,
                high_risk_customers=0,
                high_risk_pct="0.00%",
                priority1_customers=0,
                priority1_pct="0.00%",
                historical_paid_revenue=0.0,
                historical_paid_revenue_formatted="$0.00",
                average_churn_probability=0.0,
                average_churn_probability_pct="0.00%"
            )
            return ExecutiveOverviewResponse(
                kpis=kpis,
                risk_distribution=[],
                priority_groups=[],
                churn_status=[],
                top_priority1_customers=[],
                insights=ExecutiveInsights(
                    priority1_count=0,
                    priority1_revenue_at_risk=0.0,
                    priority1_revenue_formatted="$0.00",
                    priority1_revenue_share_pct=0.0,
                    priority1_avg_churn_prob=0.0,
                    priority1_avg_churn_prob_pct="0.00%",
                    recommendation="No accounts match the selected filter combination."
                ),
                active_filters={
                    "industry": industry,
                    "plan_tier": plan_tier,
                    "risk_category": risk_category,
                    "value_tier": value_tier
                }
            )

        # 1. KPIs
        churned = int((df["actual_churn"] == 1).sum())
        retained = int((df["actual_churn"] == 0).sum())
        churn_rate = churned / total_customers

        high_risk = int((df["risk_category"] == "High").sum())
        high_risk_pct = (high_risk / total_customers) * 100

        p1_mask = df["priority_group"] == "Priority 1 - High Risk, High Value"
        priority1 = int(p1_mask.sum())
        priority1_pct = (priority1 / total_customers) * 100

        total_revenue = float(df["historical_paid_revenue"].sum())
        avg_prob = float(df["predicted_churn_probability"].mean())

        # Formatted strings
        rev_formatted = f"${total_revenue / 1_000_000:.2f}M" if total_revenue >= 1_000_000 else f"${total_revenue:,.0f}"

        kpis = KPISummary(
            total_customers=total_customers,
            observed_churn_rate=round(churn_rate, 4),
            observed_churn_pct=f"{churn_rate * 100:.2f}%",
            churned_customers=churned,
            retained_customers=retained,
            high_risk_customers=high_risk,
            high_risk_pct=f"{high_risk_pct:.2f}%",
            priority1_customers=priority1,
            priority1_pct=f"{priority1_pct:.2f}%",
            historical_paid_revenue=round(total_revenue, 2),
            historical_paid_revenue_formatted=rev_formatted,
            average_churn_probability=round(avg_prob, 4),
            average_churn_probability_pct=f"{avg_prob * 100:.2f}%"
        )

        # 2. Risk Distribution (Donut Chart)
        # Low, Medium, High
        risk_colors = {"Low": PALETTE["teal"], "Medium": PALETTE["amber"], "High": PALETTE["red"]}
        risk_distribution: List[ChartSegment] = []
        for cat in ["Low", "Medium", "High"]:
            cnt = int((df["risk_category"] == cat).sum())
            pct = round((cnt / total_customers) * 100, 2) if total_customers > 0 else 0.0
            risk_distribution.append(ChartSegment(
                name=cat,
                value=cnt,
                percentage=pct,
                color=risk_colors[cat]
            ))

        # 3. Priority Groups (Horizontal Bar Chart)
        prio_order = [
            ("Priority 1 - High Risk, High Value", "Priority 1", PALETTE["red"]),
            ("Priority 2 - Review", "Priority 2", PALETTE["amber"]),
            ("Priority 3 - Standard", "Priority 3", PALETTE["teal"])
        ]
        priority_groups: List[ChartSegment] = []
        for full_name, short_name, color in prio_order:
            cnt = int((df["priority_group"] == full_name).sum())
            pct = round((cnt / total_customers) * 100, 2) if total_customers > 0 else 0.0
            priority_groups.append(ChartSegment(
                name=short_name,
                value=cnt,
                percentage=pct,
                color=color
            ))

        # 4. Observed Churn Status (Column Chart)
        churn_status = [
            ChartSegment(
                name="Retained",
                value=retained,
                percentage=round((retained / total_customers) * 100, 2),
                color=PALETTE["teal"]
            ),
            ChartSegment(
                name="Churned",
                value=churned,
                percentage=round((churned / total_customers) * 100, 2),
                color=PALETTE["red"]
            )
        ]

        # 5. Top Priority 1 Customer Table
        p1_df = df[p1_mask].sort_values(
            by=["predicted_churn_probability", "historical_paid_revenue"],
            ascending=[False, False]
        )

        top_p1: List[Priority1Customer] = []
        for _, row in p1_df.iterrows():
            top_p1.append(Priority1Customer(
                organization_id=int(row["organization_id"]),
                industry=str(row.get("industry", "N/A")).title(),
                plan_tier=str(row.get("plan_tier", "N/A")).title(),
                predicted_churn_probability=round(float(row["predicted_churn_probability"]), 4),
                churn_probability_pct=f"{float(row['predicted_churn_probability']) * 100:.1f}%",
                historical_paid_revenue=round(float(row["historical_paid_revenue"]), 2),
                historical_paid_revenue_formatted=f"${float(row['historical_paid_revenue']):,.0f}",
                value_tier=str(row.get("value_tier", "High")),
                priority_group="Priority 1"
            ))

        # 6. Executive Strategic Insights
        p1_revenue = float(p1_df["historical_paid_revenue"].sum()) if not p1_df.empty else 0.0
        p1_avg_prob = float(p1_df["predicted_churn_probability"].mean()) if not p1_df.empty else 0.0
        p1_rev_share = (p1_revenue / total_revenue * 100) if total_revenue > 0 else 0.0

        insights = ExecutiveInsights(
            priority1_count=priority1,
            priority1_revenue_at_risk=round(p1_revenue, 2),
            priority1_revenue_formatted=f"${p1_revenue:,.0f}",
            priority1_revenue_share_pct=round(p1_rev_share, 2),
            priority1_avg_churn_prob=round(p1_avg_prob, 4),
            priority1_avg_churn_prob_pct=f"{p1_avg_prob * 100:.2f}%",
            recommendation=(
                f"{priority1} accounts are classified as Priority 1 (High Churn Risk & High Economic Value). "
                f"They represent ${p1_revenue:,.0f} in historical revenue ({p1_rev_share:.2f}% of total). "
                "Immediate intervention by dedicated Account Executives is recommended."
            )
        )

        return ExecutiveOverviewResponse(
            kpis=kpis,
            risk_distribution=risk_distribution,
            priority_groups=priority_groups,
            churn_status=churn_status,
            top_priority1_customers=top_p1,
            insights=insights,
            active_filters={
                "industry": industry,
                "plan_tier": plan_tier,
                "risk_category": risk_category,
                "value_tier": value_tier
            }
        )
