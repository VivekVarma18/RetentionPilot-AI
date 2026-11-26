# RetentionPilot AI — Database Design

RetentionPilot AI strictly separates **read-only analytical datasets** from **read-write operational state** so user workflows, CSV imports, predictions, tasks, and account updates never mutate the canonical cohort.

---

## 1. Read-Only Analytical Core (`customer_churn_clv/`)

| Asset | Role | Protection |
| :--- | :--- | :--- |
| `customer_prioritization.csv` | Canonical cohort (**1,918** organizations, probabilities, revenue, risk/value tiers, priority groups) | Read-only |
| `data/processed/customer_churn_ml.csv` | Preprocessed feature matrix for ML verification | Read-only |
| `customer_churn.duckdb` | Analytical DuckDB (`customer_churn_features`, `customer_churn_ml`, `customer_historical_value`, `customer_value_as_of_snapshot`) | Opened `read_only=True` |
| `gradient_boosting_initial.pkl` | Frozen Scikit-Learn pipeline (`SHA-256: f7ccb9d3...9f30`) | Read-only |

---

## 2. Isolated Operational Store (`IMPORT_DB_PATH`, default `backend/data/imports.duckdb`)

Configured via `get_import_db_path()` in [config.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/config.py) and managed thread-safely under `ImportStorage._lock` in [import_storage.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/import_storage.py).

```mermaid
erDiagram
    staged_validations ||--o{ import_batches : "promotes to"
    import_batches ||--o{ imported_customers : "contains"
    import_batches ||--o{ prediction_runs : "scored by"
    prediction_runs ||--o{ prediction_results : "produces"
    retention_tasks ||--o{ customer_interactions : "logs"
    app_users ||--o{ security_audit_logs : "audited in"
```

### Operational Tables (10 Tables)

1. **`staged_validations`**: Pre-confirmation CSV validation state (`validation_id`, `filename`, `file_hash`, `file_size_bytes`, `uploaded_by`, `created_at`, `total_rows`, `valid_rows`, `invalid_rows`, `duplicate_rows`, `warning_count`, `model_ready`, `summary_json`, `validated_rows_json`, `consumed`).
2. **`import_batches`**: Confirmed CSV batches (`batch_id`, `validation_id`, `filename`, `file_hash`, `file_size_bytes`, `uploaded_at`, `uploaded_by`, `total_rows`, `valid_rows`, `imported_rows`, `skipped_rows`, `invalid_rows`, `duplicate_rows`, `warning_count`, `model_ready`, `missing_model_features_json`, `unexpected_columns_json`, `status`, `duplicate_policy`, `summary_json`).
3. **`imported_customers`**: Individual normalized organization records per batch (`import_record_id`, `batch_id`, `organization_id`, `row_number`, demographic/usage/revenue columns, `warnings_json`, `raw_payload_json`, `imported_at`).
4. **`prediction_runs`**: Audit trail of batch ML scoring runs (`run_id`, `batch_id`, `model_artifact`, `model_sha256`, `executed_at`, `executed_by`, `total_eligible`, `success_count`, `failed_count`, `high_risk_count`, `medium_risk_count`, `low_risk_count`, `avg_churn_probability`, `status`, `notes`).
5. **`prediction_results`**: Individual organization churn probability & risk outputs (`prediction_id`, `run_id`, `batch_id`, `organization_id`, `predicted_churn_probability`, `risk_category`, `predicted_at`, summary attributes).
6. **`retention_tasks`**: Intervention workflows (`task_id`, `source_type` `'baseline'|'imported'`, `organization_id`, `batch_id`, `prediction_run_id`, `title`, `description`, `task_type`, `priority`, `status`, `assigned_to`, `created_by`, `due_date`, `outcome`, `created_at`, `updated_at`, `completed_at`).
7. **`customer_interactions`**: Timestamped interaction notes (`interaction_id`, `task_id`, `interaction_type`, `interaction_date`, `notes`, `created_by`, `created_at`).
8. **`app_users`**: Account credentials & revocation versions (`user_id`, `username`, `hashed_password`, `role`, `display_name`, `email`, `is_active`, `token_version`, `created_at`, `updated_at`, `last_login_at`).
9. **`app_settings`**: Application configuration & security policy (`setting_key`, `setting_value`, `category`, `updated_at`, `updated_by`).
10. **`security_audit_logs`**: Non-secret administrative event trail (`audit_id`, `actor_username`, `actor_role`, `action`, `target_type`, `target_id`, `metadata_json`, `created_at`).

---

## 3. Single-Writer Concurrency & PostgreSQL Migration Path

- **Constraint:** DuckDB allows only **one read-write OS process** on a database file. Production deployments **must** run Uvicorn with `workers=1` (`WEB_CONCURRENCY=1`, `UVICORN_WORKERS=1`, enforced by `validate_security_configuration()`), mounted to persistent storage (`retentionpilot_data:/data` in `docker-compose.yml`).
- **When to Migrate to Managed PostgreSQL:** When vertical single-process concurrency is insufficient, zero-downtime multi-replica blue/green rollouts must share live writes, or horizontal auto-scaling is required. Read-only analytical Parquet/DuckDB queries can remain fast local analytics while operational tables move to PostgreSQL cleanly.
