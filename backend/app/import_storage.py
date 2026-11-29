"""
Isolated DuckDB storage layer for RetentionPilot AI Phase 3: Data Import.
Uses a dedicated DuckDB database (backend/data/imports.duckdb) so canonical
baseline datasets, DuckDB analytics tables, ML models, and SHAP artifacts
are never modified.
"""
import json
import logging
import os
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
import duckdb

from app.config import get_import_db_path, get_staged_validation_ttl_hours

logger = logging.getLogger("backend.import_storage")


class ImportStorage:
    """Thread-safe manager for the isolated imports DuckDB database."""

    _lock = threading.RLock()

    def __init__(self, db_path: Path | None = None):
        self.db_path = Path(db_path) if db_path is not None else get_import_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self):
        return duckdb.connect(str(self.db_path))

    def _init_schema(self):
        with self._lock:
            con = self.connect()
            try:
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS staged_validations (
                        validation_id VARCHAR PRIMARY KEY,
                        filename VARCHAR NOT NULL,
                        file_hash VARCHAR NOT NULL,
                        file_size_bytes BIGINT NOT NULL,
                        uploaded_by VARCHAR NOT NULL,
                        created_at TIMESTAMP NOT NULL,
                        total_rows INTEGER NOT NULL,
                        valid_rows INTEGER NOT NULL,
                        invalid_rows INTEGER NOT NULL,
                        duplicate_rows INTEGER NOT NULL,
                        warning_count INTEGER NOT NULL,
                        model_ready BOOLEAN NOT NULL,
                        summary_json VARCHAR NOT NULL,
                        validated_rows_json VARCHAR NOT NULL,
                        consumed BOOLEAN NOT NULL DEFAULT FALSE
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS import_batches (
                        batch_id VARCHAR PRIMARY KEY,
                        validation_id VARCHAR NOT NULL,
                        filename VARCHAR NOT NULL,
                        file_hash VARCHAR NOT NULL,
                        file_size_bytes BIGINT NOT NULL,
                        uploaded_at TIMESTAMP NOT NULL,
                        uploaded_by VARCHAR NOT NULL,
                        total_rows INTEGER NOT NULL,
                        valid_rows INTEGER NOT NULL,
                        imported_rows INTEGER NOT NULL,
                        skipped_rows INTEGER NOT NULL,
                        invalid_rows INTEGER NOT NULL,
                        duplicate_rows INTEGER NOT NULL,
                        warning_count INTEGER NOT NULL,
                        model_ready BOOLEAN NOT NULL,
                        missing_model_features_json VARCHAR NOT NULL,
                        unexpected_columns_json VARCHAR NOT NULL,
                        status VARCHAR NOT NULL,
                        duplicate_policy VARCHAR NOT NULL,
                        summary_json VARCHAR NOT NULL
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS imported_customers (
                        import_record_id VARCHAR PRIMARY KEY,
                        batch_id VARCHAR NOT NULL,
                        organization_id BIGINT NOT NULL,
                        row_number INTEGER NOT NULL,
                        industry VARCHAR,
                        plan_tier VARCHAR,
                        country VARCHAR,
                        employee_band VARCHAR,
                        acquisition_channel VARCHAR,
                        historical_paid_revenue DOUBLE,
                        customer_tenure_days INTEGER,
                        subscription_age_days INTEGER,
                        total_users INTEGER,
                        active_user_ratio DOUBLE,
                        warnings_json VARCHAR NOT NULL,
                        raw_payload_json VARCHAR NOT NULL,
                        imported_at TIMESTAMP NOT NULL
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS prediction_runs (
                        run_id VARCHAR PRIMARY KEY,
                        batch_id VARCHAR NOT NULL,
                        source_type VARCHAR NOT NULL DEFAULT 'imported',
                        model_artifact VARCHAR NOT NULL,
                        model_sha256 VARCHAR NOT NULL,
                        executed_at TIMESTAMP NOT NULL,
                        executed_by VARCHAR NOT NULL,
                        total_eligible INTEGER NOT NULL,
                        success_count INTEGER NOT NULL,
                        failed_count INTEGER NOT NULL,
                        high_risk_count INTEGER NOT NULL,
                        medium_risk_count INTEGER NOT NULL,
                        low_risk_count INTEGER NOT NULL,
                        avg_churn_probability DOUBLE NOT NULL,
                        status VARCHAR NOT NULL,
                        notes VARCHAR
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS prediction_results (
                        prediction_id VARCHAR PRIMARY KEY,
                        run_id VARCHAR NOT NULL,
                        batch_id VARCHAR NOT NULL,
                        source_type VARCHAR NOT NULL DEFAULT 'imported',
                        organization_id BIGINT NOT NULL,
                        predicted_churn_probability DOUBLE NOT NULL,
                        risk_category VARCHAR NOT NULL,
                        predicted_at TIMESTAMP NOT NULL,
                        industry VARCHAR,
                        plan_tier VARCHAR,
                        country VARCHAR,
                        employee_band VARCHAR,
                        customer_tenure_days INTEGER,
                        subscription_age_days INTEGER,
                        historical_paid_revenue DOUBLE,
                        UNIQUE (run_id, organization_id)
                    )
                    """
                )
                # Non-destructive column migration for pre-Phase 10B databases
                con.execute(
                    "ALTER TABLE prediction_runs ADD COLUMN IF NOT EXISTS source_type VARCHAR DEFAULT 'imported'"
                )
                con.execute(
                    "ALTER TABLE prediction_results ADD COLUMN IF NOT EXISTS source_type VARCHAR DEFAULT 'imported'"
                )
                con.execute(
                    "UPDATE prediction_runs SET source_type = 'imported' WHERE source_type IS NULL OR TRIM(source_type) = ''"
                )
                con.execute(
                    "UPDATE prediction_results SET source_type = 'imported' WHERE source_type IS NULL OR TRIM(source_type) = ''"
                )
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_runs_batch ON prediction_runs (batch_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_runs_source ON prediction_runs (source_type)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_res_run ON prediction_results (run_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_res_org ON prediction_results (organization_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_res_source ON prediction_results (source_type)")
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS retention_tasks (
                        task_id VARCHAR PRIMARY KEY,
                        source_type VARCHAR NOT NULL,
                        organization_id BIGINT NOT NULL,
                        batch_id VARCHAR,
                        prediction_run_id VARCHAR,
                        title VARCHAR NOT NULL,
                        description VARCHAR,
                        task_type VARCHAR NOT NULL,
                        priority VARCHAR NOT NULL,
                        status VARCHAR NOT NULL,
                        assigned_to VARCHAR NOT NULL,
                        created_by VARCHAR NOT NULL,
                        due_date DATE NOT NULL,
                        outcome VARCHAR,
                        created_at TIMESTAMP NOT NULL,
                        updated_at TIMESTAMP NOT NULL,
                        completed_at TIMESTAMP
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS customer_interactions (
                        interaction_id VARCHAR PRIMARY KEY,
                        task_id VARCHAR NOT NULL,
                        interaction_type VARCHAR NOT NULL,
                        interaction_date TIMESTAMP NOT NULL,
                        notes VARCHAR NOT NULL,
                        created_by VARCHAR NOT NULL,
                        created_at TIMESTAMP NOT NULL
                    )
                    """
                )
                con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_source_org ON retention_tasks (source_type, organization_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON retention_tasks (status)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON retention_tasks (assigned_to)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON retention_tasks (due_date)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_interactions_task ON customer_interactions (task_id, interaction_date)")
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_users (
                        user_id VARCHAR PRIMARY KEY,
                        username VARCHAR UNIQUE NOT NULL,
                        hashed_password VARCHAR NOT NULL,
                        role VARCHAR NOT NULL,
                        display_name VARCHAR NOT NULL,
                        email VARCHAR UNIQUE NOT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        token_version INTEGER NOT NULL DEFAULT 1,
                        created_at TIMESTAMP NOT NULL,
                        updated_at TIMESTAMP NOT NULL,
                        last_login_at TIMESTAMP
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS app_settings (
                        setting_key VARCHAR PRIMARY KEY,
                        setting_value VARCHAR NOT NULL,
                        category VARCHAR NOT NULL,
                        updated_at TIMESTAMP NOT NULL,
                        updated_by VARCHAR NOT NULL
                    )
                    """
                )
                con.execute(
                    """
                    CREATE TABLE IF NOT EXISTS security_audit_logs (
                        audit_id VARCHAR PRIMARY KEY,
                        actor_username VARCHAR NOT NULL,
                        actor_role VARCHAR NOT NULL,
                        action VARCHAR NOT NULL,
                        target_type VARCHAR NOT NULL,
                        target_id VARCHAR NOT NULL,
                        metadata_json VARCHAR NOT NULL,
                        created_at TIMESTAMP NOT NULL
                    )
                    """
                )
                con.execute("CREATE INDEX IF NOT EXISTS idx_users_role_active ON app_users (role, is_active)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_audit_created ON security_audit_logs (created_at)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_audit_action ON security_audit_logs (action)")

                # Pre-check integrity before enforcing DB-level uniqueness on imported_customers.organization_id
                idx_exists = con.execute(
                    """
                    SELECT 1 FROM duckdb_indexes()
                    WHERE table_name = 'imported_customers' AND index_name = 'uq_imported_customers_org_id'
                    """
                ).fetchone()
                if not idx_exists:
                    null_count = int(
                        con.execute("SELECT COUNT(*) FROM imported_customers WHERE organization_id IS NULL").fetchone()[0]
                    )
                    if null_count > 0:
                        raise RuntimeError(
                            f"Cannot enforce UNIQUE index on imported_customers.organization_id: found {null_count} NULL record(s)."
                        )
                    dup_rows = con.execute(
                        """
                        SELECT organization_id, COUNT(*) AS cnt
                        FROM imported_customers
                        GROUP BY organization_id
                        HAVING COUNT(*) > 1
                        LIMIT 5
                        """
                    ).fetchall()
                    if dup_rows:
                        raise RuntimeError(
                            f"Cannot enforce UNIQUE index on imported_customers.organization_id: existing duplicates found: {dup_rows}"
                        )
                    con.execute(
                        "CREATE UNIQUE INDEX IF NOT EXISTS uq_imported_customers_org_id ON imported_customers (organization_id)"
                    )
            finally:
                con.close()

        # Safe TTL cleanup on storage/database initialization (never touches committed batches/customers/predictions)
        self.cleanup_expired_staged_validations(record_audit=True)

    def has_unique_organization_index(self) -> bool:
        with self._lock:
            con = self.connect()
            try:
                row = con.execute(
                    """
                    SELECT 1 FROM duckdb_indexes()
                    WHERE table_name = 'imported_customers'
                      AND index_name = 'uq_imported_customers_org_id'
                      AND is_unique = TRUE
                    """
                ).fetchone()
                return row is not None
            finally:
                con.close()

    def get_configured_staged_ttl_hours(self) -> float:
        env_raw = os.environ.get("STAGED_VALIDATION_TTL_HOURS", "").strip()
        if env_raw:
            try:
                env_val = float(env_raw)
                if env_val > 0:
                    return env_val
            except ValueError:
                pass
        with self._lock:
            con = self.connect()
            try:
                row = con.execute(
                    "SELECT setting_value FROM app_settings WHERE setting_key = 'staged_validation_ttl_hours'"
                ).fetchone()
                if row and row[0] is not None:
                    val = float(json.loads(row[0]))
                    if val > 0:
                        return get_staged_validation_ttl_hours(val)
            except Exception:
                pass
            finally:
                con.close()
        return get_staged_validation_ttl_hours()

    def cleanup_expired_staged_validations(
        self,
        ttl_hours: float | None = None,
        now: datetime | None = None,
        record_audit: bool = True,
    ) -> dict:
        """
        Safely expires and deletes staged_validations rows older than TTL.
        Strictly preserves import_batches, imported_customers, prediction_runs,
        prediction_results, and recent validation records.
        """
        ttl = float(ttl_hours) if (ttl_hours is not None and ttl_hours > 0) else self.get_configured_staged_ttl_hours()
        if now is None:
            ref_now = datetime.now(timezone.utc).replace(tzinfo=None)
        elif now.tzinfo is not None:
            ref_now = now.astimezone(timezone.utc).replace(tzinfo=None)
        else:
            ref_now = now
        cutoff = ref_now - timedelta(hours=ttl)

        with self._lock:
            con = self.connect()
            try:
                stats_row = con.execute(
                    """
                    SELECT
                        COUNT(*) AS total_expired,
                        COALESCE(SUM(CASE WHEN consumed THEN 1 ELSE 0 END), 0) AS consumed_expired,
                        COALESCE(SUM(CASE WHEN NOT consumed THEN 1 ELSE 0 END), 0) AS unconsumed_expired
                    FROM staged_validations
                    WHERE created_at < ?
                    """,
                    [cutoff],
                ).fetchone()
                total_expired = int(stats_row[0]) if stats_row else 0
                consumed_expired = int(stats_row[1]) if stats_row else 0
                unconsumed_expired = int(stats_row[2]) if stats_row else 0

                if total_expired == 0:
                    return {
                        "deleted_count": 0,
                        "consumed_deleted": 0,
                        "unconsumed_deleted": 0,
                        "ttl_hours": ttl,
                        "cutoff_utc": cutoff.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    }

                con.begin()
                try:
                    con.execute("DELETE FROM staged_validations WHERE created_at < ?", [cutoff])
                    if record_audit:
                        audit_id = f"AUD-{ref_now.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
                        meta = {
                            "deleted_count": total_expired,
                            "consumed_deleted": consumed_expired,
                            "unconsumed_deleted": unconsumed_expired,
                            "ttl_hours": ttl,
                            "cutoff_utc": cutoff.strftime("%Y-%m-%d %H:%M:%S UTC"),
                        }
                        con.execute(
                            """
                            INSERT INTO security_audit_logs (
                                audit_id, actor_username, actor_role, action, target_type, target_id, metadata_json, created_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            [
                                audit_id,
                                "system",
                                "system",
                                "STAGED_VALIDATION_TTL_CLEANUP",
                                "staged_validations",
                                "ttl_cleanup",
                                json.dumps(meta),
                                ref_now,
                            ],
                        )
                    con.commit()
                except Exception:
                    con.rollback()
                    raise

                logger.info(
                    "Staged validation TTL cleanup: removed %d expired row(s) older than %.2fh (cutoff %s)",
                    total_expired,
                    ttl,
                    cutoff.strftime("%Y-%m-%d %H:%M:%S UTC"),
                )
                return {
                    "deleted_count": total_expired,
                    "consumed_deleted": consumed_expired,
                    "unconsumed_deleted": unconsumed_expired,
                    "ttl_hours": ttl,
                    "cutoff_utc": cutoff.strftime("%Y-%m-%d %H:%M:%S UTC"),
                }
            finally:
                con.close()


_default_storage: ImportStorage | None = None
_last_env_db_path: str = os.environ.get("IMPORT_DB_PATH", "").strip()


def get_import_storage() -> ImportStorage:
    global _default_storage, _last_env_db_path
    env_raw = os.environ.get("IMPORT_DB_PATH", "").strip()
    if _default_storage is None or env_raw != _last_env_db_path:
        _last_env_db_path = env_raw
        _default_storage = ImportStorage(get_import_db_path())
    return _default_storage
