"""
Isolated DuckDB storage layer for RetentionPilot AI Phase 3: Data Import.
Uses a dedicated DuckDB database (backend/data/imports.duckdb) so canonical
baseline datasets, DuckDB analytics tables, ML models, and SHAP artifacts
are never modified.
"""
import os
import threading
from pathlib import Path
import duckdb

from app.config import get_import_db_path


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
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_runs_batch ON prediction_runs (batch_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_res_run ON prediction_results (run_id)")
                con.execute("CREATE INDEX IF NOT EXISTS idx_pred_res_org ON prediction_results (organization_id)")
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
            finally:
                con.close()


_default_storage: ImportStorage | None = None
_last_env_db_path: str = ""


def get_import_storage() -> ImportStorage:
    global _default_storage, _last_env_db_path
    env_raw = os.environ.get("IMPORT_DB_PATH", "").strip()
    if _default_storage is None or env_raw != _last_env_db_path:
        _last_env_db_path = env_raw
        _default_storage = ImportStorage(get_import_db_path())
    return _default_storage
