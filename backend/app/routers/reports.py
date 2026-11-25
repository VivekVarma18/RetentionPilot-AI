"""API Router for RetentionPilot AI Phase 7: Reports & Analytics."""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response, StreamingResponse

from app.routers.auth import require_role
from app.schemas.reports import GenericReportResponse, ReportExportRequest
from app.services.report_service import ReportService
from app.users import User

router = APIRouter(prefix="/api/reports", tags=["Reports & Analytics"])


@router.get("/overview", response_model=GenericReportResponse)
def get_overview_report(
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_overview_report(industry, plan_tier, risk_category, value_tier, date_from, date_to)


@router.get("/churn", response_model=GenericReportResponse)
def get_churn_report(
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_churn_report(industry, plan_tier, risk_category)


@router.get("/risk", response_model=GenericReportResponse)
def get_risk_report(
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    prediction_run_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_risk_report(source_type, batch_id, prediction_run_id, industry, plan_tier, risk_category, value_tier)


@router.get("/value", response_model=GenericReportResponse)
def get_value_report(
    source_type: str = Query("baseline"),
    batch_id: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    plan_tier: Optional[str] = Query(None),
    risk_category: Optional[str] = Query(None),
    value_tier: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_value_report(source_type, batch_id, industry, plan_tier, risk_category, value_tier)


@router.get("/model", response_model=GenericReportResponse)
def get_model_report(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_model_report()


@router.get("/retention", response_model=GenericReportResponse)
def get_retention_report(
    task_status: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_retention_report(task_status, date_from, date_to)


@router.get("/imports", response_model=GenericReportResponse)
def get_imports_report(
    batch_id: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    return ReportService.get_imports_report(batch_id, date_from, date_to)


@router.post("/export/csv")
def export_report_csv(
    payload: ReportExportRequest,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    csv_text, filename = ReportService.export_report_csv(payload)
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/export/pdf")
def export_report_pdf(
    payload: ReportExportRequest,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    pdf_bytes, filename = ReportService.export_report_pdf(payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
