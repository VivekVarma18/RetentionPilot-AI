"""Business logic for RetentionPilot AI Phase 2: Customer Management."""
import math
from typing import Optional, Dict, Any
import pandas as pd

from app.clv_engine import get_clv_engine
from app.database import get_db
from app.schemas.customers import (
    CustomerDirectoryKPIs,
    CustomerDirectoryRow,
    CustomerFilterOptions,
    CustomerListResponse,
    CustomerDetailResponse,
)

# Canonical sort mapping for categorical columns
RISK_RANK = {"Low": 1, "Medium": 2, "High": 3}
VALUE_RANK = {"Low": 1, "Medium": 2, "High": 3}

ALLOWED_SORT_FIELDS = {
    "organization_id",
    "industry",
    "plan_tier",
    "customer_tenure_days",
    "subscription_age_days",
    "total_users",
    "active_user_ratio",
    "usage_events_90d",
    "historical_paid_revenue",
    "predicted_churn_probability",
    "risk_category",
    "value_tier",
    "priority_group",
}


def _safe_int(val: Any) -> Optional[int]:
    if val is None or pd.isna(val):
        return None
    return int(val)


def _safe_float(val: Any) -> Optional[float]:
    if val is None or pd.isna(val):
        return None
    return float(val)


def _safe_str(val: Any) -> Optional[str]:
    if val is None or pd.isna(val):
        return None
    s = str(val).strip()
    return None if s.lower() in ("", "nan", "nat", "none") else s


def _safe_ts(val: Any, date_only: bool = False) -> Optional[str]:
    if val is None or pd.isna(val):
        return None
    try:
        ts = pd.Timestamp(val)
        return ts.strftime("%Y-%m-%d") if date_only else ts.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return _safe_str(val)


class CustomerService:
    @staticmethod
    def _build_filter_options(full_df: pd.DataFrame) -> CustomerFilterOptions:
        return CustomerFilterOptions(
            industries=sorted([x for x in full_df["industry"].dropna().unique().tolist() if x]),
            plan_tiers=sorted([x for x in full_df["plan_tier"].dropna().unique().tolist() if x]),
            risk_categories=["High", "Medium", "Low"],
            value_tiers=["High", "Medium", "Low"],
            priority_groups=[
                "Priority 1 - High Risk, High Value",
                "Priority 2 - Review",
                "Priority 3 - Standard",
            ],
        )

    @classmethod
    def list_customers(
        cls,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
        priority_group: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: str = "organization_id",
        sort_order: str = "asc",
        page: int = 1,
        page_size: int = 25,
    ) -> CustomerListResponse:
        full_df = get_db().get_enriched_customers()
        filter_options = cls._build_filter_options(full_df)
        df = full_df.copy()

        # Combined filters (AND logic)
        if industry and industry.lower() != "all":
            df = df[df["industry"].str.lower() == industry.strip().lower()]
        if plan_tier and plan_tier.lower() != "all":
            df = df[df["plan_tier"].str.lower() == plan_tier.strip().lower()]
        if risk_category and risk_category.lower() != "all":
            df = df[df["risk_category"].str.lower() == risk_category.strip().lower()]
        if value_tier and value_tier.lower() != "all":
            df = df[df["value_tier"].str.lower() == value_tier.strip().lower()]
        if priority_group and priority_group.lower() != "all":
            prefix = priority_group.strip().lower().split(" - ")[0]
            df = df[df["priority_group"].str.lower().str.startswith(prefix)]

        # Text & Organization ID search
        clean_search = (search or "").strip()
        if clean_search:
            q = clean_search.lstrip("#").lower()
            search_cols = [
                "industry", "plan_tier", "plan_name", "country",
                "employee_band", "acquisition_channel",
                "risk_category", "value_tier", "priority_group",
            ]
            mask = df["organization_id"].astype(str).str.contains(q, regex=False)
            for col in search_cols:
                if col in df.columns:
                    mask = mask | df[col].fillna("").astype(str).str.lower().str.contains(q, regex=False)
            df = df[mask]

        total = int(df.shape[0])

        # Compute KPIs over the active slice from canonical records
        if total == 0:
            kpis = CustomerDirectoryKPIs(
                total_customers=0,
                high_risk_customers=0,
                high_risk_pct="0.00%",
                priority1_customers=0,
                priority1_pct="0.00%",
                average_churn_probability=0.0,
                average_churn_probability_pct="0.00%",
                historical_paid_revenue=0.0,
                historical_paid_revenue_formatted="$0",
            )
            return CustomerListResponse(
                kpis=kpis,
                items=[],
                total=0,
                page=1,
                page_size=page_size,
                total_pages=0,
                filter_options=filter_options,
                active_filters={
                    "industry": industry,
                    "plan_tier": plan_tier,
                    "risk_category": risk_category,
                    "value_tier": value_tier,
                    "priority_group": priority_group,
                    "search": search,
                    "sort_by": sort_by,
                    "sort_order": sort_order,
                },
            )

        high_risk = int((df["risk_category"] == "High").sum())
        p1_count = int((df["priority_group"] == "Priority 1 - High Risk, High Value").sum())
        avg_prob = float(df["predicted_churn_probability"].mean())
        total_rev = float(df["historical_paid_revenue"].sum())

        kpis = CustomerDirectoryKPIs(
            total_customers=total,
            high_risk_customers=high_risk,
            high_risk_pct=f"{(high_risk / total) * 100:.2f}%",
            priority1_customers=p1_count,
            priority1_pct=f"{(p1_count / total) * 100:.2f}%",
            average_churn_probability=round(avg_prob, 4),
            average_churn_probability_pct=f"{avg_prob * 100:.2f}%",
            historical_paid_revenue=round(total_rev, 2),
            historical_paid_revenue_formatted=(
                f"${total_rev / 1_000_000:.2f}M" if total_rev >= 1_000_000 else f"${total_rev:,.0f}"
            ),
        )

        # Deterministic sorting with organization_id tie-breaker (guarantees consistent pagination)
        field = sort_by if sort_by in ALLOWED_SORT_FIELDS else "organization_id"
        ascending = (sort_order or "asc").lower() != "desc"

        if field == "risk_category":
            df = df.assign(_sort_key=df["risk_category"].map(RISK_RANK).fillna(0))
            df = df.sort_values(by=["_sort_key", "organization_id"], ascending=[ascending, True]).drop(columns=["_sort_key"])
        elif field == "value_tier":
            df = df.assign(_sort_key=df["value_tier"].map(VALUE_RANK).fillna(0))
            df = df.sort_values(by=["_sort_key", "organization_id"], ascending=[ascending, True]).drop(columns=["_sort_key"])
        elif field == "organization_id":
            df = df.sort_values(by=["organization_id"], ascending=[ascending])
        else:
            df = df.sort_values(
                by=[field, "organization_id"],
                ascending=[ascending, True],
                na_position="last",
            )

        # Pagination
        total_pages = math.ceil(total / page_size)
        safe_page = max(1, page)
        start = (safe_page - 1) * page_size
        end = start + page_size
        page_df = df.iloc[start:end]

        items = [
            CustomerDirectoryRow(
                organization_id=int(row["organization_id"]),
                industry=str(row["industry"]).title(),
                plan_tier=str(row["plan_tier"]).title(),
                plan_name=_safe_str(row.get("plan_name")),
                country=str(row["country"]),
                employee_band=str(row["employee_band"]),
                customer_tenure_days=int(row["customer_tenure_days"]),
                subscription_age_days=int(row["subscription_age_days"]),
                total_users=_safe_int(row.get("total_users")),
                active_users=_safe_int(row.get("active_users")),
                active_user_ratio=round(float(row["active_user_ratio"]), 4),
                active_user_ratio_pct=f"{float(row['active_user_ratio']) * 100:.1f}%",
                usage_events_30d=_safe_int(row.get("usage_events_30d")),
                usage_events_90d=_safe_int(row.get("usage_events_90d")),
                days_since_last_activity=_safe_int(row.get("days_since_last_activity")),
                historical_paid_revenue=float(row["historical_paid_revenue"]),
                historical_paid_revenue_formatted=f"${float(row['historical_paid_revenue']):,.0f}",
                paid_invoice_count=int(row["paid_invoice_count"]),
                predicted_churn_probability=round(float(row["predicted_churn_probability"]), 4),
                churn_probability_pct=f"{float(row['predicted_churn_probability']) * 100:.1f}%",
                risk_category=str(row["risk_category"]),
                value_tier=str(row["value_tier"]),
                priority_group=str(row["priority_group"]),
                actual_churn=int(row["actual_churn"]),
            )
            for _, row in page_df.iterrows()
        ]

        return CustomerListResponse(
            kpis=kpis,
            items=items,
            total=total,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
            filter_options=filter_options,
            active_filters={
                "industry": industry,
                "plan_tier": plan_tier,
                "risk_category": risk_category,
                "value_tier": value_tier,
                "priority_group": priority_group,
                "search": search,
                "sort_by": field,
                "sort_order": "asc" if ascending else "desc",
            },
        )

    @staticmethod
    def get_customer_detail(organization_id: int) -> Optional[CustomerDetailResponse]:
        df = get_db().get_enriched_customers()
        match = df[df["organization_id"] == int(organization_id)]
        if match.empty:
            return None

        row = match.iloc[0]
        paid_rev_90d = _safe_float(row.get("paid_revenue_90d"))
        refunded_90d = _safe_float(row.get("refunded_amount_90d"))
        fail_rate_90d = _safe_float(row.get("payment_failure_rate_90d"))
        actual_churn = int(row["actual_churn"])

        # Enrich with Phase 6 leakage-safe 90d ML estimate & 12M survival scenario
        clv_df = get_clv_engine().get_baseline_clv_frame()
        clv_match = clv_df[clv_df["organization_id"] == int(organization_id)]
        est_90d = float(clv_match.iloc[0]["estimated_future_rev_90d"]) if not clv_match.empty else None
        clv_12m = float(clv_match.iloc[0]["projected_clv_12m_scenario"]) if not clv_match.empty else None
        risk_12m = float(clv_match.iloc[0]["revenue_at_risk_12m"]) if not clv_match.empty else None

        return CustomerDetailResponse(
            organization_id=int(row["organization_id"]),
            industry=str(row["industry"]).title(),
            country=str(row["country"]),
            employee_band=str(row["employee_band"]),
            acquisition_channel=_safe_str(row.get("acquisition_channel")),
            signed_up_on=_safe_ts(row.get("signed_up_on"), date_only=True),

            subscription_id=_safe_int(row.get("subscription_id")),
            plan_id=_safe_int(row.get("plan_id")),
            plan_name=_safe_str(row.get("plan_name")),
            plan_tier=str(row["plan_tier"]).title(),
            seats=_safe_int(row.get("seats")),
            customer_tenure_days=int(row["customer_tenure_days"]),
            subscription_age_days=int(row["subscription_age_days"]),

            total_users=_safe_int(row.get("total_users")),
            active_users=_safe_int(row.get("active_users")),
            deactivated_users=_safe_int(row.get("deactivated_users")),
            active_user_ratio=round(float(row["active_user_ratio"]), 4),
            active_user_ratio_pct=f"{float(row['active_user_ratio']) * 100:.1f}%",
            usage_events_30d=_safe_int(row.get("usage_events_30d")),
            usage_events_60d=_safe_int(row.get("usage_events_60d")),
            usage_events_90d=_safe_int(row.get("usage_events_90d")),
            last_activity=_safe_ts(row.get("last_activity"), date_only=False),
            days_since_last_activity=_safe_int(row.get("days_since_last_activity")),

            historical_paid_revenue=float(row["historical_paid_revenue"]),
            historical_paid_revenue_formatted=f"${float(row['historical_paid_revenue']):,.0f}",
            paid_invoice_count=int(row["paid_invoice_count"]),
            value_tier=str(row["value_tier"]),
            value_cutoff_note=(
                "Economic Value Tiers segment the 1,918-account cohort using the verified 75th-percentile "
                "historical paid revenue cutoff ($13,196) for High Value."
            ),
            total_invoices_90d=_safe_int(row.get("total_invoices_90d")),
            paid_invoice_count_90d=_safe_int(row.get("paid_invoice_count_90d")),
            failed_invoice_count_90d=_safe_int(row.get("failed_invoice_count_90d")),
            refunded_invoice_count_90d=_safe_int(row.get("refunded_invoice_count_90d")),
            open_invoice_count_90d=_safe_int(row.get("open_invoice_count_90d")),
            paid_revenue_90d=paid_rev_90d,
            paid_revenue_90d_formatted=f"${paid_rev_90d:,.0f}" if paid_rev_90d is not None else None,
            refunded_amount_90d=refunded_90d,
            refunded_amount_90d_formatted=f"${refunded_90d:,.0f}" if refunded_90d is not None else None,
            payment_failure_rate_90d=round(fail_rate_90d, 4) if fail_rate_90d is not None else None,
            payment_failure_rate_90d_pct=f"{fail_rate_90d * 100:.1f}%" if fail_rate_90d is not None else None,

            predicted_churn_probability=round(float(row["predicted_churn_probability"]), 4),
            churn_probability_pct=f"{float(row['predicted_churn_probability']) * 100:.1f}%",
            risk_category=str(row["risk_category"]),
            priority_group=str(row["priority_group"]),
            actual_churn=actual_churn,
            observed_status="Churned" if actual_churn == 1 else "Retained",

            estimated_future_rev_90d=est_90d,
            estimated_future_rev_90d_formatted=f"${est_90d:,.2f}" if est_90d is not None else None,
            projected_clv_12m_scenario=clv_12m,
            projected_clv_12m_scenario_formatted=f"${clv_12m:,.2f}" if clv_12m is not None else None,
            revenue_at_risk_12m=risk_12m,
            clv_methodology_label="Validated 90d ML Regression (OOF) + 12M Survival Scenario",
            revenue_vs_clv_note=(
                "Historical Paid Revenue reflects cumulative past billed collections as of 30-Sep-2025. "
                "Estimated 90d Future Revenue comes from a leakage-safe Gradient Boosting Regressor validated "
                "on post-snapshot Q4 2025 invoices, while 12M Expected CLV is a survival-adjusted scenario "
                "projection (not guaranteed future revenue)."
            ),
            shap_availability_note=(
                "Individual account-level SHAP attributions are not precomputed in the project artifacts. "
                "Global feature attributions from the 300-account SHAP TreeExplainer sample are available "
                "in Model Performance & XAI."
            ),
            prediction_note=(
                "Predicted churn probability is a statistical risk estimate produced by gradient_boosting_initial.pkl "
                "using the 30-Sep-2025 feature snapshot; it does not represent a guaranteed cancellation."
            ),
        )
