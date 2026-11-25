"""API Router for RetentionPilot AI Phase 3: Data Import Module."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.config import MAX_IMPORT_FILE_BYTES
from app.routers.auth import require_role
from app.schemas.imports import (
    ImportBatchDetailResponse,
    ImportBatchSummary,
    ImportConfirmRequest,
    ImportHistoryResponse,
    ImportValidationResponse,
)
from app.services.import_service import ImportService
from app.users import User

router = APIRouter(prefix="/api/imports", tags=["Data Import"])


@router.post("/validate", response_model=ImportValidationResponse)
async def validate_csv_import(
    file: UploadFile = File(..., description="CSV file containing customer organization records (max 10 MB)"),
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Uploads and validates a customer CSV file without mutating the canonical
    1,918-account cohort, DuckDB baseline tables, or active ML model.
    Returns validation metrics, preview rows, schema compatibility, and a staged validation_id.
    """
    # Read slightly beyond 10 MB cap to detect oversized uploads safely without OOM
    content = await file.read(MAX_IMPORT_FILE_BYTES + 1)
    if len(content) > MAX_IMPORT_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds maximum allowed size of 10 MB.",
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


@router.get("/{batch_id}", response_model=ImportBatchDetailResponse)
def get_import_batch_detail(
    batch_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns validation & import summary details and sample records for a batch."""
    return ImportService.get_batch_detail(batch_id)
