"""API Router for RetentionPilot AI Phase 3: Data Import Module."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response

from app.config import MAX_IMPORT_FILE_BYTES
from app.routers.auth import require_role
from app.schemas.imports import (
    ImportBatchDetailResponse,
    ImportBatchSummary,
    ImportConfirmRequest,
    ImportHistoryResponse,
    ImportValidationResponse,
)
from app.services.admin_service import AdminService
from app.services.import_service import ImportService
from app.users import User

router = APIRouter(prefix="/api/imports", tags=["Data Import"])


@router.post("/validate", response_model=ImportValidationResponse)
async def validate_csv_import(
    file: UploadFile = File(..., description="CSV file containing customer organization records"),
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Uploads and validates a customer CSV file without mutating the canonical
    1,918-account cohort, DuckDB baseline tables, or active ML model.
    Returns validation metrics, preview rows, schema compatibility, and a staged validation_id.
    """
    max_bytes = min(MAX_IMPORT_FILE_BYTES, AdminService.get_max_import_bytes())
    max_mb = max_bytes // (1024 * 1024)
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB.",
        )

    return ImportService.validate_csv(
        filename=file.filename,
        content_bytes=content,
        uploaded_by=current_user.username,
    )


@router.post("/confirm", response_model=ImportBatchSummary)
def confirm_csv_import(
    payload: ImportConfirmRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Transactionally commits valid staged CSV records into the isolated
    imports.duckdb storage area. Prevents accidental double-imports.
    """
    return ImportService.confirm_import(
        req=payload,
        confirmed_by=current_user.username,
    )


@router.get("", response_model=ImportHistoryResponse)
@router.get("/", response_model=ImportHistoryResponse, include_in_schema=False)
def list_import_history(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Lists all committed import batches and aggregate import audit totals."""
    return ImportService.list_history()


@router.get("/template")
def download_ml_import_template(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Downloads a header-only CSV template containing organization_id + the exact 25 ML features."""
    csv_text, filename = ImportService.build_ml_template_csv()
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/template/schema")
def get_ml_import_template_schema(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns expected column names and strict data types for ML-compatible CSV imports."""
    cols = ImportService.get_ml_template_schema()
    return {
        "filename": "retentionpilot_ml_import_template.csv",
        "required_identifier": "organization_id",
        "ml_feature_count": sum(1 for c in cols if c["required_for_ml"]),
        "columns": cols,
    }


@router.get("/{batch_id}", response_model=ImportBatchDetailResponse)
def get_import_batch_detail(
    batch_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns validation & import summary details and sample records for a batch."""
    return ImportService.get_batch_detail(batch_id)
