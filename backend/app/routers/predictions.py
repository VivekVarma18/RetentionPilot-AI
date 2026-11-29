"""API Router for RetentionPilot AI Phase 4: Churn Prediction Center."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.routers.auth import require_role
from app.schemas.predictions import (
    CanonicalRunRequest,
    PredictionBatchListResponse,
    PredictionCompatibilityResponse,
    PredictionHistoryResponse,
    PredictionResultsResponse,
    PredictionRunDetailResponse,
    PredictionRunRequest,
    PredictionRunSummary,
)
from app.services.prediction_service import PredictionService
from app.users import User

router = APIRouter(prefix="/api/predictions", tags=["Churn Prediction Center"])


@router.get("/batches", response_model=PredictionBatchListResponse)
def list_import_batches_for_prediction(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Lists Phase 3 import batches with model readiness and prediction status."""
    return PredictionService.list_batches()


@router.post("/validate/{batch_id}", response_model=PredictionCompatibilityResponse)
def validate_batch_for_prediction(
    batch_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Independently verifies stored records in a Phase 3 import batch against
    gradient_boosting_initial.pkl's exact 25-feature contract before inference.
    """
    return PredictionService.validate_batch(batch_id)


@router.post("/run", response_model=PredictionRunSummary)
def execute_batch_prediction(
    payload: PredictionRunRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Executes batch churn probability scoring using the existing fitted
    gradient_boosting_initial.pkl pipeline and persists results in imports.duckdb.
    """
    return PredictionService.run_prediction(
        req=payload,
        executed_by=current_user.username,
    )


@router.post("/canonical/validate", response_model=PredictionCompatibilityResponse)
def validate_canonical_cohort_for_prediction(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Independently verifies all 1,918 organizations in customer_churn_features
    (customer_churn.duckdb) against gradient_boosting_initial.pkl's 25-feature contract.
    """
    return PredictionService.validate_canonical_cohort()


@router.post("/canonical/run", response_model=PredictionRunSummary)
def execute_canonical_cohort_prediction(
    payload: CanonicalRunRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Executes full-cohort (1,918 organizations) churn probability scoring from
    customer_churn_features using gradient_boosting_initial.pkl, persisting results
    in imports.duckdb with source_type='canonical'.
    """
    return PredictionService.run_canonical_prediction(
        req=payload,
        executed_by=current_user.username,
    )


@router.get("", response_model=PredictionHistoryResponse)
@router.get("/", response_model=PredictionHistoryResponse, include_in_schema=False)
def list_prediction_history(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns historical prediction runs and aggregate batch prediction summaries."""
    return PredictionService.list_runs()


@router.get("/{run_id}", response_model=PredictionRunDetailResponse)
def get_prediction_run_detail(
    run_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns summary KPIs and chart distributions for a specific prediction run."""
    return PredictionService.get_run_detail(run_id)


@router.get("/{run_id}/results", response_model=PredictionResultsResponse)
def get_prediction_run_results(
    run_id: str,
    search: Optional[str] = Query(None, description="Search by organization ID, industry, plan, or country"),
    risk_category: Optional[str] = Query(None, description="Filter by High Risk, Medium Risk, or Low Risk"),
    sort_by: str = Query("predicted_churn_probability", description="Sort field"),
    sort_order: str = Query("desc", description="asc or desc"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(25, ge=1, le=100, description="Records per page"),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns paginated, searchable, filterable, and sortable results for a prediction run."""
    return PredictionService.get_run_results(
        run_id=run_id,
        search=search,
        risk_category=risk_category,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get("/{run_id}/export")
def export_prediction_run_csv(
    run_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Downloads a formula-injection-safe UTF-8 CSV export for a single prediction run."""
    csv_content, filename = PredictionService.export_run_csv(run_id)
    return Response(
        content=csv_content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
