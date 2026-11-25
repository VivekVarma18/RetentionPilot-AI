"""API Router for RetentionPilot AI Phase 6: Customer Value & CLV."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.routers.auth import require_role
from app.schemas.value import (
    CLVMethodologyResponse,
    CustomerValueDetailResponse,
    CustomerValueListResponse,
    ValueDistributionResponse,
    ValueOverviewResponse,
    ValueSegmentsResponse,
)
from app.services.value_service import ValueService
from app.users import User

router = APIRouter(prefix="/api/value", tags=["Customer Value & CLV"])


@router.get("/overview", response_model=ValueOverviewResponse)
def get_value_overview(
    source_type: str = Query("baseline", description="baseline | imported"),
    batch_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns canonical Customer Value & CLV overview KPIs and charts."""
    return ValueService.get_overview(
        source_type=source_type,
        batch_id=batch_id,
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
    )


@router.get("/segments", response_model=ValueSegmentsResponse)
def get_value_segments(
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns value tier breakdown preserving canonical thresholds ($13,196 High Value)."""
    return ValueService.get_segments(
        source_type=source_type,
        batch_id=batch_id,
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
    )


@router.get("/distribution", response_model=ValueDistributionResponse)
def get_value_distribution(
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns historical revenue histogram buckets and industry revenue breakdown."""
    return ValueService.get_distribution(
        source_type=source_type,
        batch_id=batch_id,
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
    )


@router.get("/methodology", response_model=CLVMethodologyResponse)
def get_clv_methodology(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns documented CLV validation metrics, baselines, assumptions, and limitations."""
    return ValueService.get_methodology()


@router.get("/export")
def export_value_customers(
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Exports filtered Customer Value & CLV table safely to UTF-8 CSV."""
    csv_text, filename = ValueService.export_customers_csv(
        source_type=source_type,
        batch_id=batch_id,
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
        search=search,
    )
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/customers", response_model=CustomerValueListResponse)
def list_value_customers(
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    sort_by: str = Query("historical_paid_revenue"),
    sort_order: str = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Server-side filtered, sorted, paginated Customer Value & CLV directory."""
    return ValueService.list_customers(
        source_type=source_type,
        batch_id=batch_id,
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/customers/{organization_id}", response_model=CustomerValueDetailResponse)
def get_customer_value_detail(
    organization_id: int,
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns full customer-level Historical Revenue vs Estimated CLV & methodology profile."""
    return ValueService.get_customer_detail(
        organization_id=organization_id,
        source_type=source_type,
        batch_id=batch_id,
    )
