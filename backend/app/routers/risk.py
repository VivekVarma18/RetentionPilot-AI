from fastapi import APIRouter, Query
from typing import Optional
from app.services.risk_service import RiskService
from app.schemas.risk import CustomerRiskResponse, RetentionActionProtocol, MethodologicalNotes
from typing import List

router = APIRouter(prefix="/api/risk", tags=["Customer Risk & Retention"])

@router.get("/summary", response_model=CustomerRiskResponse)
def get_customer_risk_summary(
    industry: Optional[str] = Query(None, description="Filter by customer industry"),
    plan_tier: Optional[str] = Query(None, description="Filter by subscription tier"),
    risk_category: Optional[str] = Query(None, description="Filter by risk category (Low, Medium, High)"),
    value_tier: Optional[str] = Query(None, description="Filter by historical value tier (Low, Medium, High)"),
    priority_group: Optional[str] = Query(None, description="Filter by retention priority group")
):
    """
    Returns full Customer Risk & Retention analytical data including:
    - Executive risk KPIs (Total, High/Med/Low risk counts, Avg Probability, High Value)
    - Risk Distribution (Donut)
    - Priority Group Breakdown (Horizontal bar + revenue context)
    - 2D Cross-tabulations (Risk by Value Tier, Industry, Plan Tier)
    - Full vectorized customer directory with pagination/search support
    - Actionable retention protocols and methodology disclaimers
    """
    return RiskService.get_customer_risk_summary(
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
        priority_group=priority_group
    )

@router.get("/protocols", response_model=List[RetentionActionProtocol])
def get_retention_protocols():
    """Returns strategic retention action guidance by priority group."""
    summary = RiskService.get_customer_risk_summary()
    return summary.protocols

@router.get("/methodology", response_model=MethodologicalNotes)
def get_risk_methodology():
    """Returns definitions, thresholds, and methodological disclaimers."""
    summary = RiskService.get_customer_risk_summary()
    return summary.methodology
