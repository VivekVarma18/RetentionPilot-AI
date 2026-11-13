from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class FilterOptionsResponse(BaseModel):
    industries: List[str]
    plan_tiers: List[str]
    risk_categories: List[str]
    value_tiers: List[str]
    countries: List[str]
    employee_bands: List[str]

class KPISummary(BaseModel):
    total_customers: int = Field(..., description="Active cohort count (Ground truth: 1,918)")
    observed_churn_rate: float = Field(..., description="Observed churn rate (Ground truth: 20.13%)")
    observed_churn_pct: str = Field(..., description="Formatted string: 20.13%")
    churned_customers: int = Field(..., description="Actual churn count (Ground truth: 386)")
    retained_customers: int = Field(..., description="Actual retained count (Ground truth: 1,532)")
    high_risk_customers: int = Field(..., description="Model high-risk count (Ground truth: 449)")
    high_risk_pct: str = Field(..., description="Formatted string: 23.41%")
    priority1_customers: int = Field(..., description="High-risk and High-value count (Ground truth: 43)")
    priority1_pct: str = Field(..., description="Formatted string: 2.24%")
    historical_paid_revenue: float = Field(..., description="Total historical revenue (Ground truth: $19,240,623.00)")
    historical_paid_revenue_formatted: str = Field(..., description="Formatted: $19.24M")
    average_churn_probability: float = Field(..., description="Mean predicted probability (Ground truth: 43.81%)")
    average_churn_probability_pct: str = Field(..., description="Formatted: 43.81%")

class ChartSegment(BaseModel):
    name: str
    value: int
    percentage: float
    color: str

class Priority1Customer(BaseModel):
    organization_id: int
    industry: str
    plan_tier: str
    predicted_churn_probability: float
    churn_probability_pct: str
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    value_tier: str
    priority_group: str

class ExecutiveInsights(BaseModel):
    priority1_count: int
    priority1_revenue_at_risk: float
    priority1_revenue_formatted: str
    priority1_revenue_share_pct: float
    priority1_avg_churn_prob: float
    priority1_avg_churn_prob_pct: str
    recommendation: str

class ExecutiveOverviewResponse(BaseModel):
    kpis: KPISummary
    risk_distribution: List[ChartSegment]
    priority_groups: List[ChartSegment]
    churn_status: List[ChartSegment]
    top_priority1_customers: List[Priority1Customer]
    insights: ExecutiveInsights
    active_filters: Dict[str, Optional[str]]
