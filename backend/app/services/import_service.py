"""
Service layer for RetentionPilot AI Phase 3: Data Import.
Handles safe CSV parsing, schema & model-compatibility validation,
preview generation, duplicate prevention, transactional DuckDB batch
imports, and import audit history.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import pandas as pd
from fastapi import HTTPException, status

from app.config import MAX_IMPORT_FILE_BYTES
from app.database import get_db
from app.import_storage import ImportStorage, get_import_storage
from app.schemas.imports import (
    ImportBatchDetailResponse,
    ImportBatchSummary,
    ImportConfirmRequest,
    ImportHistoryResponse,
    ImportValidationResponse,
    ImportedCustomerSample,
    PreviewRow,
    ValidationIssue,
)

# ── Canonical Schema Definitions ──────────────────────────────────────────────
REQUIRED_COLUMNS: List[str] = ["organization_id"]

MODEL_CATEGORICAL_FEATURES: List[str] = [
    "industry",
    "country",
    "employee_band",
    "acquisition_channel",
    "plan_tier",
]

MODEL_NUMERIC_FEATURES: List[str] = [
    "customer_tenure_days",
    "seats",
    "subscription_age_days",
    "total_users",
    "active_users",
    "deactivated_users",
    "active_user_ratio",
    "usage_events_30d",
    "usage_events_60d",
    "usage_events_90d",
    "days_since_last_activity",
    "total_invoices_90d",
    "paid_invoice_count_90d",
    "failed_invoice_count_90d",
    "refunded_invoice_count_90d",
    "open_invoice_count_90d",
    "paid_revenue_90d",
    "refunded_amount_90d",
    "payment_failure_rate_90d",
    "has_invoice_90d",
]

MODEL_FEATURES: List[str] = MODEL_CATEGORICAL_FEATURES + MODEL_NUMERIC_FEATURES

NON_NEGATIVE_INT_COLS: Set[str] = {
    "customer_tenure_days",
    "subscription_age_days",
    "seats",
    "total_users",
    "active_users",
    "deactivated_users",
    "usage_events_30d",
    "usage_events_60d",
    "usage_events_90d",
    "days_since_last_activity",
    "paid_invoice_count",
    "total_invoices_90d",
    "paid_invoice_count_90d",
    "failed_invoice_count_90d",
    "refunded_invoice_count_90d",
    "open_invoice_count_90d",
    "subscription_id",
    "plan_id",
}

BINARY_FLAG_COLS: Set[str] = {"has_invoice_90d"}

NON_NEGATIVE_FLOAT_COLS: Set[str] = {
    "historical_paid_revenue",
    "paid_revenue_90d",
    "refunded_amount_90d",
}

RATIO_COLS: Set[str] = {
    "active_user_ratio",
    "payment_failure_rate_90d",
}

CATEGORICAL_KNOWN_VALUES: Dict[str, Set[str]] = {
    "industry": {
        "software", "retail", "finance", "education", "healthcare",
        "manufacturing", "logistics", "media", "nonprofit", "government",
    },
    "plan_tier": {"free", "starter", "team", "business", "enterprise"},
    "employee_band": {"1-10", "11-50", "51-200", "201-1000", "1000+"},
}

RECOMMENDED_OPTIONAL_COLUMNS: List[str] = [
    "industry",
    "plan_tier",
    "country",
    "employee_band",
    "customer_tenure_days",
    "subscription_age_days",
    "total_users",
    "active_user_ratio",
    "historical_paid_revenue",
]

KNOWN_EXTRA_COLUMNS: Set[str] = {
    "plan_name",
    "signed_up_on",
    "last_activity",
    "paid_invoice_count",
    "historical_paid_revenue",
    "subscription_id",
    "plan_id",
    "actual_churn",
    "predicted_churn_probability",
    "risk_category",
    "value_tier",
    "priority_group",
    "churn",
}

ALL_KNOWN_COLUMNS: Set[str] = (
    set(REQUIRED_COLUMNS)
    | set(MODEL_FEATURES)
    | KNOWN_EXTRA_COLUMNS
)

MAX_PREVIEW_ROWS = 20
MAX_ISSUES_RETURNED = 100


def _parse_strict_int(raw: str) -> Optional[int]:
    """Parse strict integer string (no decimals, booleans, or non-digits)."""
    s = raw.strip()
    if not s:
        return None
    if "." in s or s.lower() in ("true", "false", "nan", "inf", "-inf"):
        raise ValueError("Not a valid integer")
    return int(s)


def _parse_strict_float(raw: str) -> Optional[float]:
    s = raw.strip()
    if not s:
        return None
    val = float(s)
    if math.isnan(val) or math.isinf(val):
        raise ValueError("Non-finite numeric value")
    return val


def _sanitize_filename(filename: Optional[str]) -> str:
    if not filename:
        return "uploaded.csv"
    return Path(filename).name.strip() or "uploaded.csv"


class ImportService:
    @classmethod
    def validate_csv(
        cls,
        filename: Optional[str],
        content_bytes: bytes,
        uploaded_by: str,
        storage: Optional[ImportStorage] = None,
    ) -> ImportValidationResponse:
        store = storage or get_import_storage()
        clean_name = _sanitize_filename(filename)

        # Opportunistically clean up expired staged validation records
        store.cleanup_expired_staged_validations(record_audit=True)

        # 1. File extension check
        if not clean_name.lower().endswith(".csv"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file format. Only .csv files are accepted.",
            )

        # 2. Size check (non-empty and <= configured max MB cap)
        from app.services.admin_service import AdminService
        max_bytes = min(MAX_IMPORT_FILE_BYTES, AdminService.get_max_import_bytes())
        max_mb = max_bytes // (1024 * 1024)
        file_size = len(content_bytes)
        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded CSV file is empty.",
            )
        if file_size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File exceeds maximum allowed size of {max_mb} MB ({file_size:,} bytes received).",
            )

        # 3. Safe UTF-8 decoding & CSV parsing
        try:
            text = content_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file must be valid UTF-8 encoded text.",
            )

        try:
            df = pd.read_csv(
                io.StringIO(text),
                dtype=str,
                keep_default_na=False,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Malformed CSV structure: {exc}",
            )

        # Normalize whitespace around column headers without mutating raw data
        df.columns = [str(c).strip() for c in df.columns]
        if len(df.columns) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV contains no header columns.",
            )

        present_columns = list(df.columns)
        present_set = set(present_columns)

        missing_required = [c for c in REQUIRED_COLUMNS if c not in present_set]
        missing_optional = [c for c in RECOMMENDED_OPTIONAL_COLUMNS if c not in present_set]
        missing_model_features = [c for c in MODEL_FEATURES if c not in present_set]
        unexpected_columns = [c for c in present_columns if c not in ALL_KNOWN_COLUMNS]

        file_hash = hashlib.sha256(content_bytes).hexdigest()

        # Check duplicate batch by SHA-256 hash & prior org IDs
        with store._lock:
            con = store.connect()
            try:
                dup_batch = con.execute(
                    """
                    SELECT batch_id FROM import_batches
                    WHERE file_hash = ? AND status != 'Failed'
                    ORDER BY uploaded_at DESC LIMIT 1
                    """,
                    [file_hash],
                ).fetchone()
                prior_org_rows = con.execute(
                    "SELECT DISTINCT organization_id FROM imported_customers"
                ).fetchall()
            finally:
                con.close()

        duplicate_file_detected = dup_batch is not None
        previous_batch_id = dup_batch[0] if dup_batch else None
        prior_import_ids = {int(r[0]) for r in prior_org_rows}

        # Read-only check against canonical 1,918-account cohort
        canonical_ids = set(get_db().get_cohort()["organization_id"].astype(int).tolist())

        errors: List[ValidationIssue] = []
        warnings: List[ValidationIssue] = []

        # File-level issues
        if missing_required:
            for col in missing_required:
                errors.append(
                    ValidationIssue(
                        row_number=None,
                        column=col,
                        severity="error",
                        message=f"Required column '{col}' is missing from CSV header.",
                    )
                )

        if unexpected_columns:
            warnings.append(
                ValidationIssue(
                    row_number=None,
                    column=", ".join(unexpected_columns),
                    severity="warning",
                    message=(
                        f"Unexpected column(s) detected ({', '.join(unexpected_columns)}). "
                        "They are preserved in raw batch metadata but excluded from ML alignment."
                    ),
                )
            )

        if missing_optional:
            warnings.append(
                ValidationIssue(
                    row_number=None,
                    column=", ".join(missing_optional),
                    severity="warning",
                    message=f"Optional customer field(s) not present in CSV: {', '.join(missing_optional)}.",
                )
            )

        if missing_model_features:
            warnings.append(
                ValidationIssue(
                    row_number=None,
                    column="model_schema",
                    severity="warning",
                    message=(
                        f"Missing {len(missing_model_features)} of 25 ML model feature(s) required by "
                        "gradient_boosting_initial.pkl. Structurally valid rows can be imported, "
                        "but batch is NOT model-scoring ready."
                    ),
                )
            )

        if duplicate_file_detected:
            warnings.append(
                ValidationIssue(
                    row_number=None,
                    column="file_hash",
                    severity="warning",
                    message=(
                        f"Duplicate file detected: identical CSV content was already imported "
                        f"in batch {previous_batch_id}. Confirming again will be blocked."
                    ),
                )
            )

        total_rows = int(len(df))
        if total_rows == 0:
            errors.append(
                ValidationIssue(
                    row_number=None,
                    column="file",
                    severity="error",
                    message="CSV header is present, but the file contains 0 customer rows.",
                )
            )

        seen_org_ids: Set[int] = set()
        valid_rows = 0
        invalid_rows = 0
        duplicate_rows = 0
        missing_values_count = 0
        existing_canonical_overlap = 0
        prior_import_overlap = 0
        missing_numeric_model_values_in_valid = False

        preview_cols = cls._select_preview_columns(present_columns)
        preview_rows: List[PreviewRow] = []
        validated_records: List[Dict[str, Any]] = []

        has_org_id_col = "organization_id" in present_set

        for idx, raw_series in df.iterrows():
            row_num = int(idx) + 1
            row_dict = {col: str(raw_series[col]).strip() for col in present_columns}
            row_errors: List[str] = []
            row_warnings: List[str] = []
            cell_statuses: Dict[str, str] = {c: "ok" for c in preview_cols}

            parsed_org_id: Optional[int] = None
            raw_org_str = row_dict.get("organization_id", "") if has_org_id_col else ""
            is_duplicate = False

            # A. Validate required organization_id
            if not has_org_id_col:
                row_errors.append("Missing required 'organization_id' column.")
            elif not raw_org_str:
                missing_values_count += 1
                row_errors.append("Missing required organization_id.")
                if "organization_id" in cell_statuses:
                    cell_statuses["organization_id"] = "error"
                errors.append(
                    ValidationIssue(
                        row_number=row_num,
                        organization_id=None,
                        column="organization_id",
                        severity="error",
                        message="Missing required organization_id value.",
                    )
                )
            else:
                try:
                    parsed_id = _parse_strict_int(raw_org_str)
                    if parsed_id is None or parsed_id <= 0:
                        raise ValueError("Must be a positive integer")
                    parsed_org_id = parsed_id
                except ValueError:
                    row_errors.append(f"Invalid organization_id '{raw_org_str}': must be a positive integer.")
                    if "organization_id" in cell_statuses:
                        cell_statuses["organization_id"] = "error"
                    errors.append(
                        ValidationIssue(
                            row_number=row_num,
                            organization_id=raw_org_str,
                            column="organization_id",
                            severity="error",
                            message=f"Invalid organization_id '{raw_org_str}' (expected positive integer).",
                        )
                    )

            # Check within-file duplicates & baseline/prior overlap
            if parsed_org_id is not None:
                if parsed_org_id in seen_org_ids:
                    is_duplicate = True
                    msg = f"Duplicate organization_id #{parsed_org_id} within uploaded CSV."
                    row_errors.append(msg)
                    if "organization_id" in cell_statuses:
                        cell_statuses["organization_id"] = "error"
                    errors.append(
                        ValidationIssue(
                            row_number=row_num,
                            organization_id=str(parsed_org_id),
                            column="organization_id",
                            severity="error",
                            message=msg,
                        )
                    )
                else:
                    seen_org_ids.add(parsed_org_id)
                    if parsed_org_id in canonical_ids:
                        existing_canonical_overlap += 1
                        w_msg = f"Organization #{parsed_org_id} exists in canonical 1,918 cohort (baseline will not be modified)."
                        row_warnings.append(w_msg)
                        if "organization_id" in cell_statuses and cell_statuses["organization_id"] == "ok":
                            cell_statuses["organization_id"] = "warning"
                        warnings.append(
                            ValidationIssue(
                                row_number=row_num,
                                organization_id=str(parsed_org_id),
                                column="organization_id",
                                severity="warning",
                                message=w_msg,
                            )
                        )
                    if parsed_org_id in prior_import_ids:
                        prior_import_overlap += 1
                        w_msg = f"Organization #{parsed_org_id} was already imported in a prior batch."
                        row_warnings.append(w_msg)
                        if "organization_id" in cell_statuses and cell_statuses["organization_id"] == "ok":
                            cell_statuses["organization_id"] = "warning"
                        warnings.append(
                            ValidationIssue(
                                row_number=row_num,
                                organization_id=str(parsed_org_id),
                                column="organization_id",
                                severity="warning",
                                message=w_msg,
                            )
                        )

            # B. Validate optional / typed fields present in CSV
            parsed_typed: Dict[str, Any] = {}
            row_missing_numeric_ml = False

            for col in present_columns:
                if col == "organization_id":
                    continue
                val_str = row_dict[col]

                if val_str == "":
                    missing_values_count += 1
                    if col in MODEL_NUMERIC_FEATURES:
                        row_missing_numeric_ml = True
                    if col in ALL_KNOWN_COLUMNS:
                        w_msg = f"Missing optional value for '{col}'."
                        row_warnings.append(w_msg)
                        if col in cell_statuses and cell_statuses[col] == "ok":
                            cell_statuses[col] = "warning"
                        if len(warnings) < MAX_ISSUES_RETURNED:
                            warnings.append(
                                ValidationIssue(
                                    row_number=row_num,
                                    organization_id=str(parsed_org_id) if parsed_org_id else raw_org_str or None,
                                    column=col,
                                    severity="warning",
                                    message=w_msg,
                                )
                            )
                    parsed_typed[col] = None
                    continue

                # Non-empty typed validation
                if col in NON_NEGATIVE_INT_COLS:
                    try:
                        iv = _parse_strict_int(val_str)
                        if iv is None or iv < 0:
                            raise ValueError("Must be >= 0")
                        parsed_typed[col] = iv
                    except ValueError:
                        e_msg = f"Invalid integer in '{col}': '{val_str}' (expected non-negative integer)."
                        row_errors.append(e_msg)
                        if col in cell_statuses:
                            cell_statuses[col] = "error"
                        if len(errors) < MAX_ISSUES_RETURNED:
                            errors.append(
                                ValidationIssue(
                                    row_number=row_num,
                                    organization_id=str(parsed_org_id) if parsed_org_id else raw_org_str or None,
                                    column=col,
                                    severity="error",
                                    message=e_msg,
                                )
                            )
                elif col in BINARY_FLAG_COLS:
                    try:
                        bv = _parse_strict_int(val_str)
                        if bv not in (0, 1):
                            raise ValueError("Must be 0 or 1")
                        parsed_typed[col] = bv
                    except ValueError:
                        e_msg = f"Invalid binary flag in '{col}': '{val_str}' (expected 0 or 1)."
                        row_errors.append(e_msg)
                        if col in cell_statuses:
                            cell_statuses[col] = "error"
                        if len(errors) < MAX_ISSUES_RETURNED:
                            errors.append(
                                ValidationIssue(
                                    row_number=row_num,
                                    organization_id=str(parsed_org_id) if parsed_org_id else raw_org_str or None,
                                    column=col,
                                    severity="error",
                                    message=e_msg,
                                )
                            )
                elif col in NON_NEGATIVE_FLOAT_COLS:
                    try:
                        fv = _parse_strict_float(val_str)
                        if fv is None or fv < 0.0:
                            raise ValueError("Must be >= 0")
                        parsed_typed[col] = fv
                    except ValueError:
                        e_msg = f"Invalid numeric amount in '{col}': '{val_str}' (expected non-negative number)."
                        row_errors.append(e_msg)
                        if col in cell_statuses:
                            cell_statuses[col] = "error"
                        if len(errors) < MAX_ISSUES_RETURNED:
                            errors.append(
                                ValidationIssue(
                                    row_number=row_num,
                                    organization_id=str(parsed_org_id) if parsed_org_id else raw_org_str or None,
                                    column=col,
                                    severity="error",
                                    message=e_msg,
                                )
                            )
                elif col in RATIO_COLS:
                    try:
                        rv = _parse_strict_float(val_str)
                        if rv is None or rv < 0.0 or rv > 1.0:
                            raise ValueError("Must be between 0.0 and 1.0")
                        parsed_typed[col] = rv
                    except ValueError:
                        e_msg = f"Invalid ratio in '{col}': '{val_str}' (expected number in [0.0, 1.0])."
                        row_errors.append(e_msg)
                        if col in cell_statuses:
                            cell_statuses[col] = "error"
                        if len(errors) < MAX_ISSUES_RETURNED:
                            errors.append(
                                ValidationIssue(
                                    row_number=row_num,
                                    organization_id=str(parsed_org_id) if parsed_org_id else raw_org_str or None,
                                    column=col,
                                    severity="error",
                                    message=e_msg,
                                )
                            )
                elif col in CATEGORICAL_KNOWN_VALUES:
                    norm_cat = val_str.lower()
                    allowed = CATEGORICAL_KNOWN_VALUES[col]
                    if norm_cat not in allowed:
                        w_msg = f"Unrecognized category '{val_str}' in '{col}'."
                        row_warnings.append(w_msg)
                        if col in cell_statuses and cell_statuses[col] == "ok":
                            cell_statuses[col] = "warning"
                        if len(warnings) < MAX_ISSUES_RETURNED:
                            warnings.append(
                                ValidationIssue(
                                    row_number=row_num,
                                    organization_id=str(parsed_org_id) if parsed_org_id else raw_org_str or None,
                                    column=col,
                                    severity="warning",
                                    message=w_msg,
                                )
                            )
                    parsed_typed[col] = val_str
                else:
                    parsed_typed[col] = val_str

            # Determine row outcome
            if is_duplicate:
                duplicate_rows += 1
                invalid_rows += 1
                row_status = "duplicate"
            elif row_errors:
                invalid_rows += 1
                row_status = "invalid"
            else:
                valid_rows += 1
                row_status = "warning" if row_warnings else "valid"
                if row_missing_numeric_ml:
                    missing_numeric_model_values_in_valid = True
                validated_records.append(
                    {
                        "organization_id": parsed_org_id,
                        "row_number": row_num,
                        "industry": cls._norm_str(parsed_typed.get("industry")),
                        "plan_tier": cls._norm_str(parsed_typed.get("plan_tier")),
                        "country": cls._norm_str(parsed_typed.get("country"), upper=True),
                        "employee_band": cls._norm_str(parsed_typed.get("employee_band")),
                        "acquisition_channel": cls._norm_str(parsed_typed.get("acquisition_channel")),
                        "historical_paid_revenue": parsed_typed.get("historical_paid_revenue"),
                        "customer_tenure_days": parsed_typed.get("customer_tenure_days"),
                        "subscription_age_days": parsed_typed.get("subscription_age_days"),
                        "total_users": parsed_typed.get("total_users"),
                        "active_user_ratio": parsed_typed.get("active_user_ratio"),
                        "warnings": row_warnings,
                        "raw_payload": row_dict,
                    }
                )

            if len(preview_rows) < MAX_PREVIEW_ROWS:
                preview_rows.append(
                    PreviewRow(
                        row_number=row_num,
                        organization_id=str(parsed_org_id) if parsed_org_id is not None else (raw_org_str or None),
                        status=row_status,
                        cells={c: row_dict.get(c, "") for c in preview_cols},
                        cell_statuses=cell_statuses,
                        errors=row_errors,
                        warnings=row_warnings,
                    )
                )

        structurally_valid = len(missing_required) == 0 and valid_rows > 0
        model_ready = (
            structurally_valid
            and len(missing_model_features) == 0
            and not missing_numeric_model_values_in_valid
        )

        if model_ready:
            model_note = (
                "Schema & numeric features align with all 25 inputs of gradient_boosting_initial.pkl. "
                "Per Phase 3 scope, model predictions are NOT executed during import."
            )
        elif structurally_valid and len(missing_model_features) == 0:
            model_note = (
                "All 25 model column names exist, but some valid rows contain missing numeric feature values "
                "(the active pipeline uses numeric passthrough without imputation). "
                "Records remain valid for general import, not model scoring."
            )
        elif structurally_valid:
            model_note = (
                f"Structurally valid customer CSV for import, but NOT compatible with gradient_boosting_initial.pkl "
                f"scoring ({len(missing_model_features)} of 25 model features missing)."
            )
        else:
            model_note = "File cannot be imported until required structure errors are resolved."

        validation_id = f"VAL-{uuid.uuid4().hex[:12].upper()}"
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.strftime("%Y-%m-%d %H:%M:%S UTC")

        summary_snapshot = {
            "total_rows": total_rows,
            "valid_rows": valid_rows,
            "invalid_rows": invalid_rows,
            "duplicate_rows": duplicate_rows,
            "missing_values_count": missing_values_count,
            "warning_count": len(warnings),
            "existing_canonical_overlap": existing_canonical_overlap,
            "prior_import_overlap": prior_import_overlap,
            "missing_model_features": missing_model_features,
            "unexpected_columns": unexpected_columns,
            "model_ready": model_ready,
            "model_readiness_note": model_note,
        }

        # Persist staged validation inside isolated imports DuckDB
        with store._lock:
            con = store.connect()
            try:
                con.execute(
                    """
                    INSERT INTO staged_validations (
                        validation_id, filename, file_hash, file_size_bytes,
                        uploaded_by, created_at, total_rows, valid_rows,
                        invalid_rows, duplicate_rows, warning_count, model_ready,
                        summary_json, validated_rows_json, consumed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, FALSE)
                    """,
                    [
                        validation_id,
                        clean_name,
                        file_hash,
                        file_size,
                        uploaded_by,
                        now_dt.replace(tzinfo=None),
                        total_rows,
                        valid_rows,
                        invalid_rows,
                        duplicate_rows,
                        len(warnings),
                        model_ready,
                        json.dumps(summary_snapshot),
                        json.dumps(validated_records),
                    ],
                )
            finally:
                con.close()

        return ImportValidationResponse(
            validation_id=validation_id,
            filename=clean_name,
            file_hash=file_hash,
            file_size_bytes=file_size,
            uploaded_by=uploaded_by,
            validated_at=now_iso,
            total_rows=total_rows,
            valid_rows=valid_rows,
            invalid_rows=invalid_rows,
            duplicate_rows=duplicate_rows,
            missing_values_count=missing_values_count,
            warning_count=len(warnings),
            structurally_valid=structurally_valid,
            can_confirm=structurally_valid and not duplicate_file_detected,
            duplicate_file_detected=duplicate_file_detected,
            previous_batch_id=previous_batch_id,
            existing_canonical_overlap=existing_canonical_overlap,
            prior_import_overlap=prior_import_overlap,
            model_ready=model_ready,
            model_readiness_note=model_note,
            present_columns=present_columns,
            missing_required_columns=missing_required,
            missing_optional_columns=missing_optional,
            missing_model_features=missing_model_features,
            unexpected_columns=unexpected_columns,
            preview_columns=preview_cols,
            preview_rows=preview_rows,
            errors=errors[:MAX_ISSUES_RETURNED],
            warnings=warnings[:MAX_ISSUES_RETURNED],
        )

    @classmethod
    def confirm_import(
        cls,
        req: ImportConfirmRequest,
        confirmed_by: str,
        storage: Optional[ImportStorage] = None,
    ) -> ImportBatchSummary:
        store = storage or get_import_storage()

        ttl_hours = store.get_configured_staged_ttl_hours()
        cutoff_dt = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=ttl_hours)

        with store._lock:
            con = store.connect()
            try:
                staged = con.execute(
                    """
                    SELECT validation_id, filename, file_hash, file_size_bytes,
                           total_rows, valid_rows, invalid_rows, duplicate_rows,
                           warning_count, model_ready, summary_json, validated_rows_json,
                           consumed, created_at
                    FROM staged_validations
                    WHERE validation_id = ?
                    """,
                    [req.validation_id],
                ).fetchone()

                if not staged:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Validation session '{req.validation_id}' not found. Please upload and validate your CSV first.",
                    )

                (
                    val_id, filename, file_hash, file_size_bytes,
                    total_rows, valid_rows, invalid_rows, duplicate_rows,
                    warning_count, model_ready, summary_json, rows_json,
                    consumed, created_at_dt
                ) = staged

                if consumed:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Validation '{val_id}' was already confirmed. Re-confirming is blocked to prevent duplicate imports.",
                    )

                if created_at_dt is not None and pd.Timestamp(created_at_dt).to_pydatetime().replace(tzinfo=None) < cutoff_dt:
                    con.execute("DELETE FROM staged_validations WHERE validation_id = ?", [val_id])
                    raise HTTPException(
                        status_code=status.HTTP_410_GONE,
                        detail=f"Validation session '{val_id}' expired after {ttl_hours:g}h TTL. Please re-upload and validate your CSV.",
                    )

                dup_batch = con.execute(
                    """
                    SELECT batch_id FROM import_batches
                    WHERE file_hash = ? AND status != 'Failed'
                    LIMIT 1
                    """,
                    [file_hash],
                ).fetchone()
                if dup_batch:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Accidental double-import prevented: this exact CSV file was already imported in batch '{dup_batch[0]}'.",
                    )

                if valid_rows <= 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Cannot confirm import because 0 valid rows remain after validation.",
                    )

                validated_records: List[Dict[str, Any]] = json.loads(rows_json)
                summary_data: Dict[str, Any] = json.loads(summary_json)

                existing_imported_ids = {
                    int(r[0])
                    for r in con.execute("SELECT DISTINCT organization_id FROM imported_customers").fetchall()
                }

                records_to_insert: List[Dict[str, Any]] = []
                skipped_rows = 0

                for rec in validated_records:
                    org_id = int(rec["organization_id"])
                    if org_id in existing_imported_ids:
                        if req.duplicate_policy == "fail_on_duplicate":
                            raise HTTPException(
                                status_code=status.HTTP_409_CONFLICT,
                                detail=(
                                    f"Duplicate policy 'fail_on_duplicate' rejected batch: "
                                    f"organization_id #{org_id} already exists in imported_customers."
                                ),
                            )
                        skipped_rows += 1
                        continue
                    records_to_insert.append(rec)

                imported_rows = len(records_to_insert)
                if imported_rows == 0 and skipped_rows > 0:
                    batch_status = "Completed (All Skipped)"
                elif invalid_rows > 0 or warning_count > 0 or skipped_rows > 0:
                    batch_status = "Completed with Warnings"
                else:
                    batch_status = "Completed"

                batch_id = f"IMP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
                now_dt = datetime.now(timezone.utc).replace(tzinfo=None)

                # Transactional commit: batch metadata + customer records + staged flag
                con.begin()
                try:
                    con.execute(
                        """
                        INSERT INTO import_batches (
                            batch_id, validation_id, filename, file_hash, file_size_bytes,
                            uploaded_at, uploaded_by, total_rows, valid_rows, imported_rows,
                            skipped_rows, invalid_rows, duplicate_rows, warning_count,
                            model_ready, missing_model_features_json, unexpected_columns_json,
                            status, duplicate_policy, summary_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            batch_id,
                            val_id,
                            filename,
                            file_hash,
                            file_size_bytes,
                            now_dt,
                            confirmed_by,
                            total_rows,
                            valid_rows,
                            imported_rows,
                            skipped_rows,
                            invalid_rows,
                            duplicate_rows,
                            warning_count,
                            model_ready,
                            json.dumps(summary_data.get("missing_model_features", [])),
                            json.dumps(summary_data.get("unexpected_columns", [])),
                            batch_status,
                            req.duplicate_policy,
                            summary_json,
                        ],
                    )

                    cls._insert_batch_rows(con, batch_id, records_to_insert, now_dt)

                    con.execute(
                        "UPDATE staged_validations SET consumed = TRUE WHERE validation_id = ?",
                        [val_id],
                    )
                    con.commit()
                except duckdb.ConstraintException as exc:
                    con.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Database uniqueness constraint prevented duplicate organization_id import: {exc}",
                    )
                except Exception as exc:
                    con.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Import transaction failed and was rolled back cleanly: {exc}",
                    )

                return ImportBatchSummary(
                    batch_id=batch_id,
                    validation_id=val_id,
                    filename=filename,
                    file_hash=file_hash,
                    file_size_bytes=file_size_bytes,
                    uploaded_at=now_dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    uploaded_by=confirmed_by,
                    total_rows=total_rows,
                    valid_rows=valid_rows,
                    imported_rows=imported_rows,
                    skipped_rows=skipped_rows,
                    invalid_rows=invalid_rows,
                    duplicate_rows=duplicate_rows,
                    warning_count=warning_count,
                    model_ready=model_ready,
                    status=batch_status,
                    duplicate_policy=req.duplicate_policy,
                )
            finally:
                con.close()

    @staticmethod
    def _insert_batch_rows(
        con,
        batch_id: str,
        records: List[Dict[str, Any]],
        imported_at: datetime,
    ) -> None:
        """Inserts validated records within an active DuckDB transaction."""
        for rec in records:
            con.execute(
                """
                INSERT INTO imported_customers (
                    import_record_id, batch_id, organization_id, row_number,
                    industry, plan_tier, country, employee_band, acquisition_channel,
                    historical_paid_revenue, customer_tenure_days, subscription_age_days,
                    total_users, active_user_ratio, warnings_json, raw_payload_json,
                    imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    str(uuid.uuid4()),
                    batch_id,
                    int(rec["organization_id"]),
                    int(rec["row_number"]),
                    rec.get("industry"),
                    rec.get("plan_tier"),
                    rec.get("country"),
                    rec.get("employee_band"),
                    rec.get("acquisition_channel"),
                    rec.get("historical_paid_revenue"),
                    rec.get("customer_tenure_days"),
                    rec.get("subscription_age_days"),
                    rec.get("total_users"),
                    rec.get("active_user_ratio"),
                    json.dumps(rec.get("warnings", [])),
                    json.dumps(rec.get("raw_payload", {})),
                    imported_at,
                ],
            )

    @classmethod
    def list_history(cls, storage: Optional[ImportStorage] = None) -> ImportHistoryResponse:
        store = storage or get_import_storage()
        with store._lock:
            con = store.connect()
            try:
                rows = con.execute(
                    """
                    SELECT
                        batch_id, validation_id, filename, file_hash, file_size_bytes,
                        uploaded_at, uploaded_by, total_rows, valid_rows, imported_rows,
                        skipped_rows, invalid_rows, duplicate_rows, warning_count,
                        model_ready, status, duplicate_policy
                    FROM import_batches
                    ORDER BY uploaded_at DESC
                    """
                ).fetchall()
            finally:
                con.close()

        batches = [
            ImportBatchSummary(
                batch_id=r[0],
                validation_id=r[1],
                filename=r[2],
                file_hash=r[3],
                file_size_bytes=int(r[4]),
                uploaded_at=pd.Timestamp(r[5]).strftime("%Y-%m-%d %H:%M:%S UTC"),
                uploaded_by=r[6],
                total_rows=int(r[7]),
                valid_rows=int(r[8]),
                imported_rows=int(r[9]),
                skipped_rows=int(r[10]),
                invalid_rows=int(r[11]),
                duplicate_rows=int(r[12]),
                warning_count=int(r[13]),
                model_ready=bool(r[14]),
                status=r[15],
                duplicate_policy=r[16],
            )
            for r in rows
        ]

        return ImportHistoryResponse(
            batches=batches,
            total_batches=len(batches),
            total_imported_rows=sum(b.imported_rows for b in batches),
        )

    @classmethod
    def get_batch_detail(
        cls,
        batch_id: str,
        storage: Optional[ImportStorage] = None,
    ) -> ImportBatchDetailResponse:
        store = storage or get_import_storage()
        with store._lock:
            con = store.connect()
            try:
                row = con.execute(
                    """
                    SELECT
                        batch_id, validation_id, filename, file_hash, file_size_bytes,
                        uploaded_at, uploaded_by, total_rows, valid_rows, imported_rows,
                        skipped_rows, invalid_rows, duplicate_rows, warning_count,
                        model_ready, status, duplicate_policy,
                        missing_model_features_json, unexpected_columns_json, summary_json
                    FROM import_batches
                    WHERE batch_id = ?
                    """,
                    [batch_id],
                ).fetchone()

                if not row:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Import batch '{batch_id}' not found.",
                    )

                sample_rows = con.execute(
                    """
                    SELECT
                        import_record_id, organization_id, row_number,
                        industry, plan_tier, country, employee_band,
                        historical_paid_revenue, customer_tenure_days,
                        total_users, active_user_ratio, warnings_json
                    FROM imported_customers
                    WHERE batch_id = ?
                    ORDER BY row_number ASC
                    LIMIT 25
                    """,
                    [batch_id],
                ).fetchall()
            finally:
                con.close()

        samples = [
            ImportedCustomerSample(
                import_record_id=s[0],
                organization_id=int(s[1]),
                row_number=int(s[2]),
                industry=s[3],
                plan_tier=s[4],
                country=s[5],
                employee_band=s[6],
                historical_paid_revenue=s[7],
                customer_tenure_days=s[8],
                total_users=s[9],
                active_user_ratio=s[10],
                warnings=json.loads(s[11] or "[]"),
            )
            for s in sample_rows
        ]

        return ImportBatchDetailResponse(
            batch_id=row[0],
            validation_id=row[1],
            filename=row[2],
            file_hash=row[3],
            file_size_bytes=int(row[4]),
            uploaded_at=pd.Timestamp(row[5]).strftime("%Y-%m-%d %H:%M:%S UTC"),
            uploaded_by=row[6],
            total_rows=int(row[7]),
            valid_rows=int(row[8]),
            imported_rows=int(row[9]),
            skipped_rows=int(row[10]),
            invalid_rows=int(row[11]),
            duplicate_rows=int(row[12]),
            warning_count=int(row[13]),
            model_ready=bool(row[14]),
            status=row[15],
            duplicate_policy=row[16],
            missing_model_features=json.loads(row[17] or "[]"),
            unexpected_columns=json.loads(row[18] or "[]"),
            validation_summary=json.loads(row[19] or "{}"),
            sample_records=samples,
            isolation_note=(
                "Imported records are stored exclusively in backend/data/imports.duckdb "
                "(imported_customers & import_batches). The canonical 1,918-account cohort "
                "and baseline analytics tables remain untouched."
            ),
        )

    @staticmethod
    def _select_preview_columns(present_columns: List[str]) -> List[str]:
        preferred = [
            "organization_id",
            "industry",
            "plan_tier",
            "country",
            "employee_band",
            "customer_tenure_days",
            "subscription_age_days",
            "total_users",
            "active_user_ratio",
            "historical_paid_revenue",
        ]
        selected = [c for c in preferred if c in present_columns]
        for c in present_columns:
            if c not in selected and len(selected) < 12:
                selected.append(c)
        return selected

    @staticmethod
    def _get_ordered_ml_features() -> List[str]:
        """Returns exact 25 model features in fitted pipeline input order without altering model."""
        model = get_db().get_model()
        if model is not None and hasattr(model, "feature_names_in_"):
            return [str(f) for f in list(model.feature_names_in_)]
        return list(MODEL_FEATURES)

    @classmethod
    def get_ml_template_schema(cls) -> List[Dict[str, Any]]:
        """Returns column specification and data types for the exact 25-feature ML import contract."""
        features = cls._get_ordered_ml_features()
        specs: List[Dict[str, Any]] = [
            {
                "column": "organization_id",
                "role": "required_identifier",
                "data_type": "integer (> 0)",
                "required_for_ml": False,
                "constraints": "Unique positive integer organization identifier",
            }
        ]
        for col in features:
            if col in MODEL_CATEGORICAL_FEATURES:
                known = sorted(CATEGORICAL_KNOWN_VALUES.get(col, set()))
                dtype = "string (categorical)"
                constraint = f"Non-empty category ({', '.join(known)})" if known else "Non-empty category string"
            elif col in BINARY_FLAG_COLS:
                dtype = "integer (0 or 1)"
                constraint = "Binary flag: 0 or 1"
            elif col in RATIO_COLS:
                dtype = "float (0.0 to 1.0)"
                constraint = "Finite decimal ratio between 0.0 and 1.0"
            elif col in NON_NEGATIVE_FLOAT_COLS:
                dtype = "float (>= 0.0)"
                constraint = "Finite non-negative numeric amount"
            else:
                dtype = "integer (>= 0)"
                constraint = "Non-negative integer count/days"
            specs.append(
                {
                    "column": col,
                    "role": "ml_feature",
                    "data_type": dtype,
                    "required_for_ml": True,
                    "constraints": constraint,
                }
            )
        return specs

    @classmethod
    def build_ml_template_csv(cls) -> Tuple[str, str]:
        """Generates a header-only UTF-8 CSV template matching organization_id + exact 25 ML features (zero fabricated rows)."""
        cols = ["organization_id"] + cls._get_ordered_ml_features()
        import csv as _csv

        buf = io.StringIO()
        writer = _csv.writer(buf, lineterminator="\n")
        writer.writerow(cols)
        return buf.getvalue(), "retentionpilot_ml_import_template.csv"

    @staticmethod
    def _norm_str(val: Any, upper: bool = False) -> Optional[str]:
        if val is None:
            return None
        s = str(val).strip()
        if not s:
            return None
        return s.upper() if upper else s
