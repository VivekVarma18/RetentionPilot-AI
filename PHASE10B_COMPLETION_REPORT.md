# RetentionPilot AI — Phase 10B Completion Report

**Phase:** 10B — Canonical Cohort Prediction & Database Hardening  
**Baseline Commit:** `fdfeb82` (`fix(phase10a): resolve QA bugs, clean test DB leftovers, and add ML CSV template`)  
**Implementation Commit:** `ad983dd` (`feat(phase10b): add canonical cohort prediction, unique org index, and staged TTL cleanup`)  
**Scope Executed:** Strictly **Phase 10B only**

---

## 1. Executive Summary

Phase 10B implemented the optional platform hardening and cohort prediction capabilities:

1. **Canonical 1,918-Customer Cohort Prediction:** Added an explicit, source-isolated workflow in Churn Prediction Center to validate and score all **1,918** organizations directly from `customer_churn_features` in `customer_churn.duckdb` using the existing fitted `gradient_boosting_initial.pkl` pipeline (`25` exact `feature_names_in_` inputs), preserving stable `organization_id`s without fabricating feature values or using `customer_prioritization.csv` as model input.
2. **Database-Level Duplicate Protection:** Enforced uniqueness on `imported_customers.organization_id` via `CREATE UNIQUE INDEX uq_imported_customers_org_id`, guarded by non-destructive pre-migration inspection, pre-migration backup (`backend/data/imports.duckdb.bak_phase10b_20261129`), transactional `duckdb.ConstraintException` handling (`HTTP 409 CONFLICT`), and concurrent duplicate-import testing.
3. **Staged Validation TTL:** Implemented configurable staged validation cleanup (`STAGED_VALIDATION_TTL_HOURS` env override / `staged_validation_ttl_hours` setting defaulting to `24` hours), running automatically on database initialization/startup and opportunistically on validation while strictly preserving committed `import_batches`, `imported_customers`, `prediction_runs`, `prediction_results`, and recent validations, and recording cleanup summaries in `security_audit_logs`.
4. **Churn Prediction Center UI Updates:** Added explicit selection and verification for **Canonical Cohort (1,918 organizations)** alongside **Imported Dataset batches**, source badges across analytics and run history, processed/succeeded/failed counters, High/Medium/Low risk breakdown badges, and a repeat-run confirmation step preventing accidental duplicate execution.

---

## 2. Database Migrations & Hygiene

### 2.1 Pre-Migration Backup
Created and checksum-verified before modifying `backend/data/imports.duckdb`:
- **Backup File:** `backend/data/imports.duckdb.bak_phase10b_20261129` (ignored by Git via `backend/data/*.duckdb.bak*`)
- **Size:** `20,459,520` bytes
- **SHA-256:** `5cd9aa3dabf2ab9a4521dfb0c7c3dfd918cb36081e63d5993037dc98ed10da90`

### 2.2 Non-Destructive Schema Migrations (`backend/app/import_storage.py`)
Executed idempotently inside `ImportStorage._init_schema()`:
- **Source Identification Columns & Indexes:**
  - Added `source_type VARCHAR DEFAULT 'imported'` to `prediction_runs` and `prediction_results`, backfilling any existing rows cleanly to `'imported'`.
  - Created indexes `idx_pred_runs_source` and `idx_pred_res_source`.
- **Database-Level Uniqueness Index on `imported_customers.organization_id`:**
  - Verified pre-migration integrity without deleting or overwriting any rows (`8` rows, `0` NULL `organization_id`s, `0` duplicate `organization_id`s).
  - Enforced `CREATE UNIQUE INDEX IF NOT EXISTS uq_imported_customers_org_id ON imported_customers (organization_id)`.
  - If an unmigrated database ever contains existing duplicates or NULL IDs, migration aborts with an explicit `RuntimeError` instead of silently deleting or mutating data.
- **Singleton Storage Env-Sync Fix (`get_import_storage`):**
  - Initialized `_last_env_db_path = os.environ.get("IMPORT_DB_PATH", "").strip()` at module import so isolated test fixtures and env-driven DB paths never collide.

### 2.3 Staged Validation TTL (`cleanup_expired_staged_validations`)
- **Configuration (`backend/app/config.py`, `backend/app/schemas/admin.py`, `backend/app/services/admin_service.py`):**
  - `STAGED_VALIDATION_DEFAULT_TTL_HOURS = 24` (`1..720` via `staged_validation_ttl_hours` setting or `STAGED_VALIDATION_TTL_HOURS` env override).
- **Lifecycle & Safety:**
  - Deletes **only** rows in `staged_validations` strictly older than TTL (`created_at < cutoff`), while preserving recent validations (`created_at >= cutoff`) and never deleting committed `import_batches`, `imported_customers`, `prediction_runs`, or `prediction_results`.
  - Executes on storage/database startup (`ImportStorage._init_schema()`) and opportunistically during `ImportService.validate_csv()`.
  - `ImportService.confirm_import()` also rejects expired unconsumed sessions cleanly with `HTTP 410 GONE`.
  - Records cleanup activity in structured application logs and `security_audit_logs` (`action = 'STAGED_VALIDATION_TTL_CLEANUP'`).

### 2.4 Live Operational Database State After Phase 10B Migration
Verified directly on `backend/data/imports.duckdb`:
- `has_unique_organization_index()`: `True`
- `staged_validations`: `0` (17 stale Nov 26–27 staged entries purged automatically at startup)
- `import_batches`: `3` (all genuine batches preserved)
- `imported_customers`: `8` (all imported customers preserved)
- `prediction_runs`: `2` (both QA runs preserved)
- `prediction_results`: `3` (all stored predictions preserved)
- `retention_tasks`: `1` (`TASK-20261128-1F2A6A` preserved)
- `app_users`: `3` (`admin`, `retention.manager`, `vk18` preserved)
- `app_settings`: `10`
- `security_audit_logs`: `12` (11 existing logs + 1 automatic `STAGED_VALIDATION_TTL_CLEANUP` record)

---

## 3. API & Service Changes

### 3.1 Prediction Endpoints & Services
- **`POST /api/predictions/canonical/validate`** (`backend/app/routers/predictions.py`, `PredictionService.validate_canonical_cohort()`):
  - Queries `customer_churn_features` in read-only `customer_churn.duckdb` (`ORDER BY organization_id ASC`).
  - Verifies exact count (`1,918` unique non-null `organization_id`s), exact presence of all `25` model features from `gradient_boosting_initial.pkl`'s `feature_names_in_`, finite/valid numerics (`0` missing/NaN/Inf), and non-nullable categoricals (`industry`, `country`, `employee_band`, `plan_tier`).
  - Handles the `328` upstream SQL `NULL` entries in `acquisition_channel` cleanly without fabricating synthetic strings (`OneHotEncoder(handle_unknown='ignore')` produces exact cohort predictions).
- **`POST /api/predictions/canonical/run`** (`CanonicalRunRequest` with `allow_rerun` & `notes`, `PredictionService.run_canonical_prediction()`):
  - Scores all `1,918` canonical organizations from `customer_churn_features` (`model.predict_proba`) and atomically persists the run and all `1,918` result rows (`batch_id = 'CANONICAL-COHORT-1918'`, `source_type = 'canonical'`) via `con.executemany()` inside a DuckDB transaction.
  - Prevents accidental duplicate execution by returning `HTTP 409 CONFLICT` when `existing_runs_count > 0` unless `allow_rerun=true` is explicitly supplied, preserving immutable run history.
  - Yields exact cohort counts: **`total_eligible=1,918`**, **`success_count=1,918`**, **`failed_count=0`**, **`high_risk_count=449`**, **`medium_risk_count=962`**, **`low_risk_count=507`**, **`avg_churn_probability=43.81%`**.
- **Schemas & Existing Endpoints (`backend/app/schemas/predictions.py`, `backend/app/services/prediction_service.py`):**
  - Added `source_type` (`"imported"` | `"canonical"`) and `source_label` to `PredictionCompatibilityResponse`, `PredictionRunSummary`, `BatchPredictionSummary`, `PredictionResultRow`, and `PredictionResultsResponse`.
  - Added `source_type` column to run CSV exports (`/api/predictions/{run_id}/export`).
- **Cross-Module Isolation (`value_service.py`, `report_service.py`, `action_service.py`):**
  - Filtered imported queries (`COALESCE(source_type, 'imported') = 'imported'`) so canonical predictions stored in `prediction_runs` / `prediction_results` never mix with external imported CSV analytics or reports.
- **Import Concurrency Error Handling (`backend/app/services/import_service.py`):**
  - Added explicit `except duckdb.ConstraintException` rollback handler in `confirm_import()` returning `HTTP 409 CONFLICT` cleanly.

---

## 4. Frontend Changes

- **`frontend/src/services/api.js`:**
  - Added `validateCanonicalCohort()` (`POST /api/predictions/canonical/validate`) and `runCanonicalPrediction(allowRerun, notes)` (`POST /api/predictions/canonical/run`).
- **`frontend/src/pages/ChurnPrediction.jsx`:**
  - Added a dedicated **Canonical Cohort (`CANONICAL-COHORT-1918` · 1,918 organizations)** card above the Imported Dataset batches table, with `SourceBadge` pills (`Canonical Cohort (1,918)` vs `Imported Dataset`).
  - Added repeat-run inline confirmation bar (**Confirm Repeat Prediction Run** → **Confirm New Run** / **Cancel**) when a batch or canonical cohort already has a completed run, preventing accidental duplicate runs.
  - Enhanced Section 2 Analytics header & KPIs to display dataset source badge, total processed, succeeded, and failed counts alongside High/Medium/Low risk distributions.
  - Updated Section 3 `Task` button to route canonical cohort rows as `source_type: 'baseline'` so Retention Action Center validation handles them cleanly.
  - Enhanced Section 4 Prediction Run History table with **Dataset Source**, **Processed / Succeeded / Failed**, and **Risk Dist (H / M / L)** columns.
- **`frontend/src/components/predictions/PredictionCustomerDrawer.jsx`:**
  - Displayed dataset source metadata cleanly and mapped `Create Retention Task` for canonical rows to `source_type: 'baseline'`.

---

## 5. Verification Results

All checks executed against the final Phase 10B codebase:

1. **Full Backend Test Suite (`pytest backend -v` against isolated temp `IMPORT_DB_PATH`):**
   - Result: **`75 passed, 0 failed, 1 warning`** in **`80.17s`** (`0` skipped).
   - Dedicated Phase 10B suite (`backend/test_phase10b.py`) covered all 12 required scenarios: canonical 25-feature compatibility & 1,918 record count, full-cohort prediction completion (`1,918` succeeded, `0` failed), persistence with stable `organization_id`s & exact CSV export, risk counts (`449` High / `962` Medium / `507` Low), prediction history source isolation vs `ValueService`/`ReportService`, accidental repeat-run `409` guard & `allow_rerun=true`, DB-level `UNIQUE` index rejection (`ConstraintException`) + safe migration guard on corrupt DBs, multi-threaded concurrent duplicate import tests (`fail_on_duplicate` & `skip`), staged validation TTL boundary preservation/restart cleanup/`410 Gone`/audit logging, legacy pre-10B data migration preservation, and model/dataset integrity.
   - All Phase 1–10A regression suites passed cleanly.
2. **Frontend Lint (`npm run lint` / `oxlint`):**
   - Result: **`Found 0 warnings and 0 errors`** across **32 files** (104 rules).
3. **Frontend Production Build (`npm run build` / Vite `v8.3.7`):**
   - Result: **Succeeded with 0 errors**, **`2,461 modules transformed`**, built in **`1.70s`**.
4. **Live Headless Chrome UI Probe (`probe_10b.mjs` against isolated `backend/run_prod.py` + `frontend/dist`):**
   - Result (`exit 0`): `loginStatus: 200`, `canonicalValidated: true`, `has1918Scored: true` (`1,918`, `449`, `962`, `507`, `43.81%`), `hasConfirmGuard: true`, `hasBothSourcesInHistory: true`, `consoleErrors: []`, `unexpectedHttpFailures: []`.

---

## 6. Model Checksum & Dataset Preservation Verification

Verified directly after all Phase 10B changes and test runs:
- **Active Churn Model (`customer_churn_clv/gradient_boosting_initial.pkl`):**  
  `SHA-256 = f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30` (unchanged)
- **Canonical Prioritization Dataset (`customer_churn_clv/customer_prioritization.csv`):**  
  **`1,918` data rows** (unchanged)
- **SHAP Artifacts:**  
  `customer_churn_clv/shap_feature_importance.png` (`198,916` bytes) & `customer_churn_clv/shap_summary.png` (`299,869` bytes) preserved intact.
- **Canonical Baseline Metrics & Feature Values:** Unchanged; zero synthetic feature values fabricated; no external LLM APIs introduced.

---

## 7. Remaining Limitations

1. **Docker Runtime Not Executed Locally:** Container runtime (`docker build` / `docker compose up`) was not executed on this Windows authoring host because Docker CLI/Desktop is unavailable locally; production ASGI (`backend/run_prod.py`) and built static frontend (`frontend/dist`) were verified directly instead.
2. **DuckDB Single-Writer Constraint:** Operational `backend/data/imports.duckdb` operates under `--workers 1`; multi-worker horizontal scaling requires migrating the 10 operational tables to PostgreSQL.
3. **Deferred Security Item (`QA-02`):** `rp_token` remains in `localStorage` until an `HttpOnly` cookie + CSRF phase is scheduled for multi-tenant public internet hosting.
4. **Canonical Cohort TTL Setting UI:** `staged_validation_ttl_hours` is configurable via `STAGED_VALIDATION_TTL_HOURS` env var and `/api/settings` API, while the Settings page UI form retains its existing Phase 8 field layout unchanged.
