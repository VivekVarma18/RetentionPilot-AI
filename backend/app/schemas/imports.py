"""Pydantic schemas for RetentionPilot AI Phase 3: Data Import."""
from typing import Dict, List, Literal, Optional, Any
from pydantic import BaseModel, Field


class ValidationIssue(BaseModel):
    row_number: Optional[int] = None  # None for file/header-level issues
    organization_id: Optional[str] = None
    column: str
    severity: Literal["error", "warning"]
    message: str


class PreviewRow(BaseModel):
    row_number: int
    organization_id: Optional[str] = None
    status: Literal["valid", "warning", "invalid", "duplicate"]
    cells: Dict[str, str]
    cell_statuses: Dict[str, Literal["ok", "warning", "error"]]
    errors: List[str]
    warnings: List[str]


class ImportValidationResponse(BaseModel):
    validation_id: str
    filename: str
    file_hash: str
    file_size_bytes: int
    uploaded_by: str
    validated_at: str

    total_rows: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    missing_values_count: int
    warning_count: int

    structurally_valid: bool
    can_confirm: bool
    duplicate_file_detected: bool
    previous_batch_id: Optional[str] = None
    existing_canonical_overlap: int
    prior_import_overlap: int

    model_ready: bool
    model_readiness_note: str

    present_columns: List[str]
    missing_required_columns: List[str]
    missing_optional_columns: List[str]
    missing_model_features: List[str]
    unexpected_columns: List[str]

    preview_columns: List[str]
    preview_rows: List[PreviewRow]
    errors: List[ValidationIssue]
    warnings: List[ValidationIssue]


class ImportConfirmRequest(BaseModel):
    validation_id: str = Field(..., min_length=4)
    duplicate_policy: Literal["skip", "fail_on_duplicate"] = "skip"


class ImportBatchSummary(BaseModel):
    batch_id: str
    validation_id: str
    filename: str
    file_hash: str
    file_size_bytes: int
    uploaded_at: str
    uploaded_by: str
    total_rows: int
    valid_rows: int
    imported_rows: int
    skipped_rows: int
    invalid_rows: int
    duplicate_rows: int
    warning_count: int
    model_ready: bool
    status: str
    duplicate_policy: str


class ImportHistoryResponse(BaseModel):
    batches: List[ImportBatchSummary]
    total_batches: int
    total_imported_rows: int


class ImportedCustomerSample(BaseModel):
    import_record_id: str
    organization_id: int
    row_number: int
    industry: Optional[str] = None
    plan_tier: Optional[str] = None
    country: Optional[str] = None
    employee_band: Optional[str] = None
    historical_paid_revenue: Optional[float] = None
    customer_tenure_days: Optional[int] = None
    total_users: Optional[int] = None
    active_user_ratio: Optional[float] = None
    warnings: List[str] = []


class ImportBatchDetailResponse(ImportBatchSummary):
    missing_model_features: List[str]
    unexpected_columns: List[str]
    validation_summary: Dict[str, Any]
    sample_records: List[ImportedCustomerSample]
    isolation_note: str
