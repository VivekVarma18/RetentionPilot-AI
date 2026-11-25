"""Pydantic schemas for RetentionPilot AI Phase 2: Customer Management."""
from pydantic import BaseModel
from typing import List, Optional, Dict


class CustomerDirectoryKPIs(BaseModel):
    total_customers: int
    high_risk_customers: int
    high_risk_pct: str
    priority1_customers: int
    priority1_pct: str
    average_churn_probability: float
    average_churn_probability_pct: str
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str


class CustomerDirectoryRow(BaseModel):
    organization_id: int
    industry: str
    plan_tier: str
    plan_name: Optional[str] = None
    country: str
    employee_band: str
    customer_tenure_days: int
    subscription_age_days: int
    total_users: Optional[int] = None
    active_users: Optional[int] = None
    active_user_ratio: float
    active_user_ratio_pct: str
    usage_events_30d: Optional[int] = None
    usage_events_90d: Optional[int] = None
    days_since_last_activity: Optional[int] = None
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    paid_invoice_count: int
    predicted_churn_probability: float
    churn_probability_pct: str
    risk_category: str
    value_tier: str
    priority_group: str
    actual_churn: int


class CustomerFilterOptions(BaseModel):
    industries: List[str]
    plan_tiers: List[str]
    risk_categories: List[str]
    value_tiers: List[str]
    priority_groups: List[str]


class CustomerListResponse(BaseModel):
    kpis: CustomerDirectoryKPIs
    items: List[CustomerDirectoryRow]
    total: int
    page: int
    page_size: int
    total_pages: int
    filter_options: CustomerFilterOptions
    active_filters: Dict[str, Optional[str]]


class CustomerDetailResponse(BaseModel):
    # Identity & Firmographics
    organization_id: int
    industry: str
    country: str
    employee_band: str
    acquisition_channel: Optional[str] = None
    signed_up_on: Optional[str] = None

    # Subscription & Lifecycle
    subscription_id: Optional[int] = None
    plan_id: Optional[int] = None
    plan_name: Optional[str] = None
    plan_tier: str
    seats: Optional[int] = None
    customer_tenure_days: int
    subscription_age_days: int

    # Users & Engagement
    total_users: Optional[int] = None
    active_users: Optional[int] = None
    deactivated_users: Optional[int] = None
    active_user_ratio: float
    active_user_ratio_pct: str
    usage_events_30d: Optional[int] = None
    usage_events_60d: Optional[int] = None
    usage_events_90d: Optional[int] = None
    last_activity: Optional[str] = None
    days_since_last_activity: Optional[int] = None

    # Historical Billing & Economic Value
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    paid_invoice_count: int
    value_tier: str
    value_cutoff_note: str
    total_invoices_90d: Optional[int] = None
    paid_invoice_count_90d: Optional[int] = None
    failed_invoice_count_90d: Optional[int] = None
    refunded_invoice_count_90d: Optional[int] = None
    open_invoice_count_90d: Optional[int] = None
    paid_revenue_90d: Optional[float] = None
    paid_revenue_90d_formatted: Optional[str] = None
    refunded_amount_90d: Optional[float] = None
    refunded_amount_90d_formatted: Optional[str] = None
    payment_failure_rate_90d: Optional[float] = None
    payment_failure_rate_90d_pct: Optional[str] = None

    # Model Risk & Prioritization
    predicted_churn_probability: float
    churn_probability_pct: str
    risk_category: str
    priority_group: str
    actual_churn: int
    observed_status: str

    # Validated Future Value & Scenario CLV (Phase 6)
    estimated_future_rev_90d: Optional[float] = None
    estimated_future_rev_90d_formatted: Optional[str] = None
    projected_clv_12m_scenario: Optional[float] = None
    projected_clv_12m_scenario_formatted: Optional[str] = None
    revenue_at_risk_12m: Optional[float] = None
    clv_methodology_label: Optional[str] = None

    # Transparency & Governance Notes
    revenue_vs_clv_note: str
    shap_availability_note: str
    prediction_note: str
