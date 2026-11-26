from fastapi import APIRouter, Depends, Query
from typing import Optional, List
from app.routers.auth import require_role
from app.services.overview_service import OverviewService
from app.schemas.dashboard import (
    FilterOptionsResponse,
    ExecutiveOverviewResponse,
    KPISummary,
    Priority1Customer,
)
from app.users import User

router = APIRouter(prefix="/api/overview", tags=["Executive Overview"])


@router.get("/filters", response_model=FilterOptionsResponse)
def get_filter_options(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns available unique dropdown options for global slicers."""
    return OverviewService.get_filter_options()


@router.get("/summary", response_model=ExecutiveOverviewResponse)
def get_executive_summary(
    industry: Optional[str] = Query(None, description="Filter by industry"),
    plan_tier: Optional[str] = Query(None, description="Filter by subscription plan tier"),
    risk_category: Optional[str] = Query(None, description="Filter by model risk category (Low, Medium, High)"),
    value_tier: Optional[str] = Query(None, description="Filter by historical value tier (Low, Medium, High)"),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Returns the complete aggregated Executive Overview dataset including KPIs,
    Risk Distribution, Priority Groups, Churn Status, Top P1 accounts, and Insights.
    Supports dynamic multi-dimensional slicing.
    """
    return OverviewService.get_executive_overview(
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
    )


@router.get("/kpis", response_model=KPISummary)
def get_kpis_only(
    industry: Optional[str] = None,
    plan_tier: Optional[str] = None,
    risk_category: Optional[str] = None,
    value_tier: Optional[str] = None,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns the 6 core executive KPI cards only."""
    overview = OverviewService.get_executive_overview(
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
    )
    return overview.kpis


@router.get("/priority-customers", response_model=List[Priority1Customer])
def get_priority1_customers(
    industry: Optional[str] = None,
    plan_tier: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns the Priority 1 (High Risk, High Value) retention action list."""
    overview = OverviewService.get_executive_overview(
        industry=industry,
        plan_tier=plan_tier,
    )
    return overview.top_priority1_customers[:limit]
