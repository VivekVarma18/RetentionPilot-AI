"""Pydantic schemas for RetentionPilot AI Phase 6: Customer Value & CLV."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ValueKPIs(BaseModel):
    source_type: str
    batch_id: Optional[str] = None
    total_customers: int
    total_historical_revenue: float
    total_historical_revenue_formatted: str
    avg_historical_revenue: float
    avg_historical_revenue_formatted: str
    median_historical_revenue: float
    median_historical_revenue_formatted: str
    high_value_customers: int
    medium_value_customers: int
    low_value_customers: int
    high_value_threshold: float
    median_value_threshold: float
    high_value_high_risk_customers: int
    high_value_high_risk_revenue: float
    clv_available_count: int
    avg_estimated_clv_90d: Optional[float] = None
    avg_estimated_clv_90d_formatted: Optional[str] = None
    total_estimated_clv_90d: Optional[float] = None
    total_estimated_clv_90d_formatted: Optional[str] = None
    avg_projected_clv_12m_scenario: Optional[float] = None
    avg_projected_clv_12m_scenario_formatted: Optional[str] = None
    total_projected_clv_12m_scenario: Optional[float] = None
    total_projected_clv_12m_scenario_formatted: Optional[str] = None
    total_revenue_at_risk_12m: Optional[float] = None
    clv_availability_note: str


class ValueSegmentSummary(BaseModel):
    value_tier: str
    customer_count: int
    customer_share_pct: float
    historical_revenue: float
    historical_revenue_share_pct: float
    avg_historical_revenue: float
    estimated_clv_90d_total: Optional[float] = None
    avg_estimated_clv_90d: Optional[float] = None
    projected_clv_12m_total: Optional[float] = None
    high_risk_count: int
    threshold_rule: str


class RevenueBucket(BaseModel):
    bucket: str
    customer_count: int
    historical_revenue: float
    avg_churn_probability_pct: Optional[float] = None


class IndustryRevenueItem(BaseModel):
    industry: str
    customer_count: int
    historical_revenue: float
    avg_historical_revenue: float
    estimated_clv_90d_total: Optional[float] = None
    high_value_count: int


class RiskValueMatrixItem(BaseModel):
    value_tier: str
    risk_category: str
    customer_count: int
    historical_revenue: float
    estimated_clv_90d_total: Optional[float] = None


class HistoricalVsClvPoint(BaseModel):
    segment_label: str
    customer_count: int
    avg_historical_revenue: float
    avg_estimated_clv_90d: Optional[float] = None
    avg_projected_clv_12m: Optional[float] = None


class ValueOverviewResponse(BaseModel):
    kpis: ValueKPIs
    revenue_by_segment: List[ValueSegmentSummary]
    revenue_distribution: List[RevenueBucket]
    revenue_by_industry: List[IndustryRevenueItem]
    value_vs_risk_matrix: List[RiskValueMatrixItem]
    historical_vs_clv_comparison: List[HistoricalVsClvPoint]
    methodology_summary: Dict[str, Any]
    active_filters: Dict[str, Optional[str]]


class ValueSegmentsResponse(BaseModel):
    source_type: str
    batch_id: Optional[str] = None
    high_value_threshold: float
    median_value_threshold: float
    segments: List[ValueSegmentSummary]
    value_vs_risk_matrix: List[RiskValueMatrixItem]


class ValueDistributionResponse(BaseModel):
    source_type: str
    batch_id: Optional[str] = None
    revenue_distribution: List[RevenueBucket]
    revenue_by_industry: List[IndustryRevenueItem]


class CustomerValueRow(BaseModel):
    source_type: str
    batch_id: Optional[str] = None
    organization_id: int
    industry: str
    plan_tier: str
    customer_tenure_days: Optional[int] = None
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    value_tier: str
    predicted_churn_probability: Optional[float] = None
    churn_probability_pct: Optional[str] = None
    risk_category: Optional[str] = None
    priority_group: Optional[str] = None
    estimated_future_rev_90d: Optional[float] = None
    estimated_future_rev_90d_formatted: Optional[str] = None
    projected_clv_12m_scenario: Optional[float] = None
    projected_clv_12m_scenario_formatted: Optional[str] = None
    clv_source: str


class CustomerValueFilterOptions(BaseModel):
    industries: List[str]
    plan_tiers: List[str]
    risk_categories: List[str]
    value_tiers: List[str]
    imported_batches: List[Dict[str, Any]]


class CustomerValueListResponse(BaseModel):
    kpis: ValueKPIs
    items: List[CustomerValueRow]
    total: int
    page: int
    page_size: int
    total_pages: int
    filter_options: CustomerValueFilterOptions
    active_filters: Dict[str, Optional[str]]


class CustomerValueDetailResponse(BaseModel):
    source_type: str
    batch_id: Optional[str] = None
    organization_id: int
    industry: str
    plan_tier: str
    plan_name: Optional[str] = None
    country: Optional[str] = None
    employee_band: Optional[str] = None
    customer_tenure_days: Optional[int] = None
    subscription_age_days: Optional[int] = None
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    paid_invoice_count: Optional[int] = None
    paid_revenue_90d: Optional[float] = None
    value_tier: str
    predicted_churn_probability: Optional[float] = None
    churn_probability_pct: Optional[str] = None
    risk_category: Optional[str] = None
    priority_group: Optional[str] = None
    estimated_future_rev_90d: Optional[float] = None
    estimated_future_rev_90d_formatted: Optional[str] = None
    projected_clv_12m_scenario: Optional[float] = None
    projected_clv_12m_scenario_formatted: Optional[str] = None
    revenue_at_risk_12m: Optional[float] = None
    clv_source: str
    clv_status_note: str
    historical_vs_clv_distinction: str


class CLVMethodologyResponse(BaseModel):
    methodology_version: str
    model_artifact: str
    canonical_churn_model_sha256: str
    snapshot_cutoff: str
    post_snapshot_target_window: str
    target_variable: str
    observed_post_snapshot_total_usd: float
    observed_post_snapshot_paying_orgs: int
    feature_count: int
    categorical_features: List[str]
    numeric_features: List[str]
    leakage_safeguards: List[str]
    holdout_validation: Dict[str, Any]
    cross_validation: Dict[str, Any]
    top_revenue_predictors: List[Dict[str, Any]]
    scenario_12m_assumption: str
    additional_data_required_for_full_clv: List[str]
