from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class RiskKPISummary(BaseModel):
    total_customers: int
    high_risk_customers: int
    high_risk_pct: str
    medium_risk_customers: int
    medium_risk_pct: str
    low_risk_customers: int
    low_risk_pct: str
    average_churn_probability: float
    average_churn_probability_pct: str
    high_value_customers: int
    high_value_pct: str
    priority1_customers: int
    priority2_customers: int
    priority3_customers: int

class RiskDistributionSegment(BaseModel):
    name: str
    value: int
    percentage: float
    color: str
    threshold: str

class PriorityGroupSegment(BaseModel):
    name: str
    full_name: str
    value: int
    percentage: float
    color: str
    revenue: float
    revenue_formatted: str
    avg_churn_prob_pct: str
    description: str

class StackedRiskItem(BaseModel):
    category: str
    low: int
    medium: int
    high: int
    total: int
    high_risk_pct: float

class RetentionCustomerRow(BaseModel):
    organization_id: int
    industry: str
    plan_tier: str
    country: str
    employee_band: str
    predicted_churn_probability: float
    churn_probability_pct: str
    risk_category: str
    historical_paid_revenue: float
    historical_paid_revenue_formatted: str
    value_tier: str
    priority_group: str
    actual_churn: int
    customer_tenure_days: int

class RetentionActionProtocol(BaseModel):
    priority_tier: str
    target_accounts: int
    revenue_at_stake_formatted: str
    avg_risk_pct: str
    recommended_action: str

class MethodologicalNotes(BaseModel):
    risk_definition: str
    value_definition: str
    revenue_vs_clv: str
    prediction_vs_outcome: str

class CustomerRiskResponse(BaseModel):
    kpis: RiskKPISummary
    risk_distribution: List[RiskDistributionSegment]
    priority_breakdown: List[PriorityGroupSegment]
    risk_by_value_tier: List[StackedRiskItem]
    risk_by_industry: List[StackedRiskItem]
    risk_by_plan_tier: List[StackedRiskItem]
    customers: List[RetentionCustomerRow]
    protocols: List[RetentionActionProtocol]
    methodology: MethodologicalNotes
    active_filters: Dict[str, Optional[str]]
