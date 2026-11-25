"""Pydantic schemas for RetentionPilot AI Phase 7: Reports & Analytics."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ReportExportRequest(BaseModel):
    report_type: str = Field(..., pattern="^(overview|churn|risk|value|model|retention|imports)$")
    source_type: str = Field("baseline", pattern="^(baseline|imported)$")
    batch_id: Optional[str] = None
    prediction_run_id: Optional[str] = None
    industry: Optional[str] = None
    plan_tier: Optional[str] = None
    risk_category: Optional[str] = None
    value_tier: Optional[str] = None
    task_status: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None


class ReportMetaInfo(BaseModel):
    report_type: str
    report_title: str
    source_label: str
    reporting_period: str
    generated_at: str
    applied_filters: Dict[str, Optional[str]]
    methodology_note: str


class GenericReportResponse(BaseModel):
    meta: ReportMetaInfo
    kpis: List[Dict[str, Any]]
    charts: Dict[str, Any]
    table_columns: List[Dict[str, str]]
    table_rows: List[Dict[str, Any]]
    filter_options: Dict[str, Any]
    insights: List[str]
    is_empty: bool = False
