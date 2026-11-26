from fastapi import APIRouter, Depends, Query
from typing import Optional
from app.routers.auth import require_role
from app.services.churn_service import ChurnService
from app.schemas.churn import ChurnAnalysisResponse
from app.users import User

router = APIRouter(prefix="/api/churn", tags=["Churn Analysis"])


@router.get("/summary", response_model=ChurnAnalysisResponse)
def get_churn_summary(
    industry: Optional[str] = Query(None, description="Filter by Industry"),
    plan_tier: Optional[str] = Query(None, description="Filter by Plan Tier"),
    employee_band: Optional[str] = Query(None, description="Filter by Employee Band"),
    risk_category: Optional[str] = Query(None, description="Filter by Risk Category"),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Get Page 2: Churn Analysis summary, KPIs, segment breakdowns, and investigation list.
    """
    return ChurnService.get_churn_analysis(
        industry=industry,
        plan_tier=plan_tier,
        employee_band=employee_band,
        risk_category=risk_category,
    )
