from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class ChurnKPISummary(BaseModel):
    total_customers: int
    churned_customers: int
    retained_customers: int
    observed_churn_rate: float
    observed_churn_pct: str
    average_customer_tenure_days: float
    average_customer_tenure_formatted: str

class BreakdownItem(BaseModel):
    category: str
    total: int
    churned: int
    retained: int
    churn_rate: float
    churn_rate_pct: float
    color: Optional[str] = None

class ChurnCustomerRow(BaseModel):
    organization_id: int
    industry: str
    plan_tier: str
    country: str
    employee_band: str
    actual_churn: int
    churn_status: str
    risk_category: str
    predicted_churn_probability: float
    churn_probability_pct: str
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    priority_group: str
    customer_tenure_days: int
    subscription_age_days: int

class ChurnInsights(BaseModel):
    highest_churn_industry: str
    highest_churn_industry_rate: str
    highest_churn_plan: str
    highest_churn_plan_rate: str
    early_tenure_churn_rate: str
    mature_tenure_churn_rate: str
    key_findings: List[str]

class ChurnAnalysisResponse(BaseModel):
    kpis: ChurnKPISummary
    by_industry: List[BreakdownItem]
    by_plan_tier: List[BreakdownItem]
    by_subscription_age: List[BreakdownItem]
    by_employee_band: List[BreakdownItem]
    by_engagement: List[BreakdownItem]
    by_country: List[BreakdownItem]
    customers: List[ChurnCustomerRow]
    insights: ChurnInsights
    active_filters: Dict[str, Optional[str]]
