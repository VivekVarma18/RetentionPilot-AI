import pandas as pd
from typing import Optional, Dict, Any, List
from app.database import get_db
from app.config import PALETTE, GROUND_TRUTH
from app.schemas.risk import (
    RiskKPISummary,
    RiskDistributionSegment,
    PriorityGroupSegment,
    StackedRiskItem,
    RetentionCustomerRow,
    RetentionActionProtocol,
    MethodologicalNotes,
    CustomerRiskResponse
)

class RiskService:
    @classmethod
    def get_customer_risk_summary(
        cls,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
        priority_group: Optional[str] = None
    ) -> CustomerRiskResponse:
        df = get_db().get_cohort().copy()

        # Dynamic slicer filtering
        if industry and industry.lower() != "all":
            df = df[df["industry"].str.lower() == industry.lower()]
        if plan_tier and plan_tier.lower() != "all":
            df = df[df["plan_tier"].str.lower() == plan_tier.lower()]
        if risk_category and risk_category.lower() != "all":
            df = df[df["risk_category"].str.lower() == risk_category.lower()]
        if value_tier and value_tier.lower() != "all":
            df = df[df["value_tier"].str.lower() == value_tier.lower()]
        if priority_group and priority_group.lower() != "all":
            # Match either short name or full name
            df = df[df["priority_group"].str.lower().str.contains(priority_group.lower().split(" - ")[0])]

        total_customers = int(df.shape[0])

        # Graceful empty response if filters produce 0 accounts
        if total_customers == 0:
            kpis = RiskKPISummary(
                total_customers=0,
                high_risk_customers=0,
                high_risk_pct="0.00%",
                medium_risk_customers=0,
                medium_risk_pct="0.00%",
                low_risk_customers=0,
                low_risk_pct="0.00%",
                average_churn_probability=0.0,
                average_churn_probability_pct="0.00%",
                high_value_customers=0,
                high_value_pct="0.00%",
                priority1_customers=0,
                priority2_customers=0,
                priority3_customers=0
            )
            return CustomerRiskResponse(
                kpis=kpis,
                risk_distribution=[],
                priority_breakdown=[],
                risk_by_value_tier=[],
                risk_by_industry=[],
                risk_by_plan_tier=[],
                customers=[],
                protocols=[],
                methodology=MethodologicalNotes(
                    risk_definition="Model-estimated probabilities categorized into Low (<30%), Medium (30-60%), and High (≥60%).",
                    value_definition="Historical customer value segmented using cohort 75th percentile cutoff ($13,196).",
                    revenue_vs_clv="Historical Paid Revenue captures cumulative past collections and is strictly separated from predicted CLV.",
                    prediction_vs_outcome="Predicted churn probability reflects statistical risk estimates, not confirmed cancellations."
                ),
                active_filters={
                    "industry": industry,
                    "plan_tier": plan_tier,
                    "risk_category": risk_category,
                    "value_tier": value_tier,
                    "priority_group": priority_group
                }
            )

        # 1. KPIs
        high_risk = int((df["risk_category"] == "High").sum())
        med_risk = int((df["risk_category"] == "Medium").sum())
        low_risk = int((df["risk_category"] == "Low").sum())
        avg_prob = float(df["predicted_churn_probability"].mean())
        high_value = int((df["value_tier"] == "High").sum())

        p1_mask = df["priority_group"] == "Priority 1 - High Risk, High Value"
        p2_mask = df["priority_group"] == "Priority 2 - Review"
        p3_mask = df["priority_group"] == "Priority 3 - Standard"

        p1_count = int(p1_mask.sum())
        p2_count = int(p2_mask.sum())
        p3_count = int(p3_mask.sum())

        kpis = RiskKPISummary(
            total_customers=total_customers,
            high_risk_customers=high_risk,
            high_risk_pct=f"{(high_risk / total_customers) * 100:.2f}%",
            medium_risk_customers=med_risk,
            medium_risk_pct=f"{(med_risk / total_customers) * 100:.2f}%",
            low_risk_customers=low_risk,
            low_risk_pct=f"{(low_risk / total_customers) * 100:.2f}%",
            average_churn_probability=round(avg_prob, 4),
            average_churn_probability_pct=f"{avg_prob * 100:.2f}%",
            high_value_customers=high_value,
            high_value_pct=f"{(high_value / total_customers) * 100:.2f}%",
            priority1_customers=p1_count,
            priority2_customers=p2_count,
            priority3_customers=p3_count
        )

        # 2. Risk Distribution (Donut Chart)
        risk_distribution = [
            RiskDistributionSegment(
                name="Low",
                value=low_risk,
                percentage=round((low_risk / total_customers) * 100, 2),
                color=PALETTE["teal"],
                threshold="Probability < 30%"
            ),
            RiskDistributionSegment(
                name="Medium",
                value=med_risk,
                percentage=round((med_risk / total_customers) * 100, 2),
                color=PALETTE["amber"],
                threshold="Probability 30% - 60%"
            ),
            RiskDistributionSegment(
                name="High",
                value=high_risk,
                percentage=round((high_risk / total_customers) * 100, 2),
                color=PALETTE["red"],
                threshold="Probability ≥ 60%"
            )
        ]

        # 3. Priority Breakdown (Horizontal Bar & Metrics)
        p1_rev = float(df[p1_mask]["historical_paid_revenue"].sum()) if p1_count > 0 else 0.0
        p2_rev = float(df[p2_mask]["historical_paid_revenue"].sum()) if p2_count > 0 else 0.0
        p3_rev = float(df[p3_mask]["historical_paid_revenue"].sum()) if p3_count > 0 else 0.0

        p1_avg_p = float(df[p1_mask]["predicted_churn_probability"].mean()) if p1_count > 0 else 0.0
        p2_avg_p = float(df[p2_mask]["predicted_churn_probability"].mean()) if p2_count > 0 else 0.0
        p3_avg_p = float(df[p3_mask]["predicted_churn_probability"].mean()) if p3_count > 0 else 0.0

        def fmt_rev(val):
            return f"${val / 1_000_000:.2f}M" if val >= 1_000_000 else f"${val:,.0f}"

        priority_breakdown = [
            PriorityGroupSegment(
                name="Priority 1",
                full_name="Priority 1 - High Risk, High Value",
                value=p1_count,
                percentage=round((p1_count / total_customers) * 100, 2),
                color=PALETTE["red"],
                revenue=round(p1_rev, 2),
                revenue_formatted=fmt_rev(p1_rev),
                avg_churn_prob_pct=f"{p1_avg_p * 100:.2f}%",
                description="High Churn Risk (≥60%) & High Economic Value (≥$13,196). Top executive priority."
            ),
            PriorityGroupSegment(
                name="Priority 2",
                full_name="Priority 2 - Review",
                value=p2_count,
                percentage=round((p2_count / total_customers) * 100, 2),
                color=PALETTE["amber"],
                revenue=round(p2_rev, 2),
                revenue_formatted=fmt_rev(p2_rev),
                avg_churn_prob_pct=f"{p2_avg_p * 100:.2f}%",
                description="Either High Risk or High Value accounts. Secondary review protocol."
            ),
            PriorityGroupSegment(
                name="Priority 3",
                full_name="Priority 3 - Standard",
                value=p3_count,
                percentage=round((p3_count / total_customers) * 100, 2),
                color=PALETTE["teal"],
                revenue=round(p3_rev, 2),
                revenue_formatted=fmt_rev(p3_rev),
                avg_churn_prob_pct=f"{p3_avg_p * 100:.2f}%",
                description="Lower risk and standard value accounts monitored via standard automation."
            )
        ]

        # 4. Helper to build Stacked Risk Segments
        def build_stacked_items(col_name: str, order: Optional[List[str]] = None, sort_by_high_cnt: bool = True) -> List[StackedRiskItem]:
            items = []
            categories = order if order else sorted(df[col_name].dropna().unique().tolist())
            for cat in categories:
                sub = df[df[col_name] == cat]
                tot = len(sub)
                if tot == 0:
                    continue
                hi = int((sub["risk_category"] == "High").sum())
                med = int((sub["risk_category"] == "Medium").sum())
                lo = int((sub["risk_category"] == "Low").sum())
                display_cat = cat.title() if isinstance(cat, str) and not cat.isupper() else str(cat)
                items.append(StackedRiskItem(
                    category=display_cat,
                    low=lo,
                    medium=med,
                    high=hi,
                    total=tot,
                    high_risk_pct=round((hi / tot) * 100, 2)
                ))
            if sort_by_high_cnt:
                items.sort(key=lambda x: x.high, reverse=True)
            return items

        # 5. Risk by Value Tier (High, Medium, Low)
        risk_by_value_tier = build_stacked_items("value_tier", order=["High", "Medium", "Low"], sort_by_high_cnt=False)

        # 6. Risk by Industry
        risk_by_industry = build_stacked_items("industry", sort_by_high_cnt=True)

        # 7. Risk by Plan Tier
        plan_order = ["business", "team", "starter", "free", "enterprise"]
        risk_by_plan_tier = build_stacked_items("plan_tier", order=plan_order, sort_by_high_cnt=False)

        # 8. Customer Directory List (Fast Vectorized Generation)
        sorted_df = df.sort_values(
            by=["predicted_churn_probability", "historical_paid_revenue"],
            ascending=[False, False]
        )
        records = sorted_df.to_dict(orient="records")

        customer_list: List[RetentionCustomerRow] = [
            RetentionCustomerRow(
                organization_id=int(row["organization_id"]),
                industry=str(row.get("industry", "N/A")).title(),
                plan_tier=str(row.get("plan_tier", "N/A")).title(),
                country=str(row.get("country", "N/A")),
                employee_band=str(row.get("employee_band", "N/A")),
                predicted_churn_probability=round(float(row["predicted_churn_probability"]), 4),
                churn_probability_pct=f"{float(row['predicted_churn_probability']) * 100:.1f}%",
                risk_category=str(row.get("risk_category", "Medium")),
                historical_paid_revenue=round(float(row["historical_paid_revenue"]), 2),
                historical_paid_revenue_formatted=f"${float(row['historical_paid_revenue']):,.0f}",
                value_tier=str(row.get("value_tier", "Medium")),
                priority_group=str(row.get("priority_group", "Priority 3")),
                actual_churn=int(row.get("actual_churn", 0)),
                customer_tenure_days=int(row.get("customer_tenure_days", 0))
            )
            for row in records
        ]

        # 9. Practical Retention Protocols
        protocols = [
            RetentionActionProtocol(
                priority_tier="Priority 1 (Urgent Focus)",
                target_accounts=p1_count,
                revenue_at_stake_formatted=fmt_rev(p1_rev),
                avg_risk_pct=f"{p1_avg_p * 100:.1f}%",
                recommended_action="Assign dedicated Account Directors for high-touch quarterly business reviews, resolve ticket backlog, and offer structured renewal terms."
            ),
            RetentionActionProtocol(
                priority_tier="Priority 2 (Targeted Review)",
                target_accounts=p2_count,
                revenue_at_stake_formatted=fmt_rev(p2_rev),
                avg_risk_pct=f"{p2_avg_p * 100:.1f}%",
                recommended_action="Trigger automated feature adoption re-engagement workflows and Customer Success check-ins based on whether risk or revenue is the dominant trigger."
            ),
            RetentionActionProtocol(
                priority_tier="Priority 3 (Standard Monitoring)",
                target_accounts=p3_count,
                revenue_at_stake_formatted=fmt_rev(p3_rev),
                avg_risk_pct=f"{p3_avg_p * 100:.1f}%",
                recommended_action="Maintain automated product nurture campaigns, self-service documentation, and quarterly NPS pulse checks."
            )
        ]

        # 10. Methodological Disclaimers
        methodology = MethodologicalNotes(
            risk_definition="Risk categories partition the Gradient Boosting model's predicted churn probabilities into Low (<30%), Medium (30% to 60%), and High (≥60%) risk tiers.",
            value_definition="Economic value tiers are established relative to the active cohort: High Value corresponds to accounts meeting or exceeding the 75th percentile cutoff ($13,196).",
            revenue_vs_clv="Historical Paid Revenue captures cumulative audited collections across invoiced history and must not be conflated with forward-looking customer lifetime value.",
            prediction_vs_outcome="Model-derived churn probabilities are statistical risk estimates based on behavioral patterns as of 30-Sep-2025; they do not represent guaranteed outcomes."
        )

        return CustomerRiskResponse(
            kpis=kpis,
            risk_distribution=risk_distribution,
            priority_breakdown=priority_breakdown,
            risk_by_value_tier=risk_by_value_tier,
            risk_by_industry=risk_by_industry,
            risk_by_plan_tier=risk_by_plan_tier,
            customers=customer_list,
            protocols=protocols,
            methodology=methodology,
            active_filters={
                "industry": industry,
                "plan_tier": plan_tier,
                "risk_category": risk_category,
                "value_tier": value_tier,
                "priority_group": priority_group
            }
        )
