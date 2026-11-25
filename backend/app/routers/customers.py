"""API Router for RetentionPilot AI Phase 2: Customer Management."""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.routers.auth import require_role
from app.users import User
from app.services.customer_service import CustomerService
from app.schemas.customers import CustomerListResponse, CustomerDetailResponse

router = APIRouter(prefix="/api/customers", tags=["Customer Management"])


@router.get("", response_model=CustomerListResponse)
@router.get("/", response_model=CustomerListResponse, include_in_schema=False)
def list_customers(
    industry: Optional[str] = Query(None, description="Filter by customer industry"),
    plan_tier: Optional[str] = Query(None, description="Filter by subscription plan tier"),
    risk_category: Optional[str] = Query(None, description="Filter by risk category (Low, Medium, High)"),
    value_tier: Optional[str] = Query(None, description="Filter by value tier (Low, Medium, High)"),
    priority_group: Optional[str] = Query(None, description="Filter by priority group (Priority 1/2/3)"),
    search: Optional[str] = Query(None, description="Search by organization ID, industry, plan, country, or segment"),
    sort_by: str = Query("organization_id", description="Sort column"),
    sort_order: str = Query("asc", description="Sort direction: asc or desc"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(25, ge=1, le=100, description="Records per page"),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Returns paginated, searchable, filterable, and sortable list of the 1,918
    canonical SaaS customer organizations with dynamically computed KPIs.
    Accessible to Admin and Retention Manager roles.
    """
    return CustomerService.list_customers(
        industry=industry,
        plan_tier=plan_tier,
        risk_category=risk_category,
        value_tier=value_tier,
        priority_group=priority_group,
        search=search,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/{organization_id}", response_model=CustomerDetailResponse)
def get_customer_profile(
    organization_id: int,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Returns the complete profile for a single SaaS customer organization
    from the canonical prioritization dataset and DuckDB feature store.
    """
    detail = CustomerService.get_customer_detail(organization_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Organization ID {organization_id} was not found in the 1,918-account cohort.",
        )
    return detail
