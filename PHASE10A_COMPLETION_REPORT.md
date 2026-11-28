# RetentionPilot AI — Phase 10A Completion Report

**Phase:** 10A — Post-QA Bug Fixes, Database Hygiene & ML Import Template  
**Baseline Commit:** `fbc0c52` (`docs(deploy): package application and finalize submission documentation`)  
**Scope Executed:** Strictly **Phase 10A only** (Phase 10B has not been started)

---

## 1. Executive Summary

Phase 10A resolved all approved functional and UX issues identified in the Post-QA Audit (`QA-01`, `QA-03`, `QA-08`), performed a surgical, backup-verified cleanup of leftover automated test fixtures in the operational DuckDB database (`QA-04`), and implemented a header-only downloadable **25-feature ML CSV import template** matching `gradient_boosting_initial.pkl`'s exact input contract (`feature_names_in_`) without fabricating any customer data or modifying canonical assets.

All strict preservation rules were maintained:
- `customer_churn_clv/gradient_boosting_initial.pkl` untouched (`SHA-256 = f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30`).
- Canonical dataset `customer_churn_clv/customer_prioritization.csv` untouched (`1,918` rows).
- Original SHAP artifacts (`shap_feature_importance.png`, `shap_summary.png`) and baseline metrics untouched.
- No external LLM APIs introduced.

---

## 2. Implemented Fixes & Features

### 2.1 `QA-01` — Cross-Module Imported Risk Tier Normalization (`High Risk` vs `High`)
`prediction_results.risk_category` stores `"High Risk"`, `"Medium Risk"`, and `"Low Risk"`, whereas Customer Value (`ValueService`, `CustomerValue.jsx`, `ValueCustomerDrawer.jsx`) and Reports & Analytics (`ReportService.get_risk_report(source_type="imported")`) expected `"High"`, `"Medium"`, and `"Low"`.

- **`backend/app/services/value_service.py`**:
  - Added `_normalize_risk_tier()` (`L84–L96`) to canonicalize `"High Risk"` / `"Medium Risk"` / `"Low Risk"` -> `"High"` / `"Medium"` / `"Low"`.
  - Applied `_normalize_risk_tier()` inside `_load_source_dataframe("imported")` (`L212`) so imported High-Risk KPI counts, Priority 1 tier classification, segment risk breakdowns, and filters work accurately.
- **`backend/app/services/report_service.py`**:
  - Added `_normalize_risk_tier()` (`L47–L57`).
  - Updated `get_risk_report(source_type="imported")` SQL risk filter (`REPLACE(LOWER(TRIM(pr.risk_category)), ' risk', '') = LOWER(?)`) and normalized returned row risk categories (`L536–L560`).
- **`frontend/src/pages/CustomerValue.jsx`** & **`frontend/src/components/value/ValueCustomerDrawer.jsx`**:
  - Updated `RiskBadge` (`CustomerValue.jsx`, `L76–L85`) and `RiskPill` (`ValueCustomerDrawer.jsx`, `L14–L23`) to style and label both `'High'`/`'High Risk'`, `'Medium'`/`'Medium Risk'`, and `'Low'`/`'Low Risk'` uniformly.

### 2.2 `QA-03` — Auth UI Error Mapping for `HTTP 429` & `HTTP 403`
- **`frontend/src/services/api.js`**:
  - Attached `httpErr.status = res.status` onto thrown `Error` instances in `fetchJson()` (`L52–L63`) so callers can distinguish HTTP error responses from network connectivity failures.
- **`frontend/src/context/AuthContext.jsx`**:
  - Updated `login()` error handling (`L33–L45`) to return `'Invalid username or password.'` on `HTTP 401`, surface the backend `detail` message verbatim for `HTTP 429` (rate-limit cooldown), `HTTP 403` (inactive account), and other `>= 400` HTTP errors, and reserve `'Could not connect to backend. Ensure the FastAPI server is running.'` strictly for actual network failures (`!err?.status`).

### 2.3 `QA-08` — Data Import Size Cap Sync & Customer Risk Error Banner
- **`frontend/src/pages/DataImport.jsx`**:
  - Replaced hardcoded `10 MB` upload check with `maxImportMb` fetched from Admin Settings (`api.getSettings()`) and updated `handleFileCandidate()` plus the upload guideline text (`Maximum size: ${maxImportMb} MB`) to remain synchronized with backend enforcement.
- **`frontend/src/pages/CustomerRisk.jsx`**:
  - Renamed unused `_error` state to `error` (`L113`) and rendered a retryable error alert banner below the filter bar (`L343–L358`) when risk endpoints fail.

### 2.4 Downloadable 25-Feature ML CSV Import Template (No Fabricated Customer Data)
- **`backend/app/services/import_service.py`**:
  - Added `_get_ordered_ml_features()`, `get_ml_template_schema()`, and `build_ml_template_csv()` (`L1133–L1192`), dynamically reading exact column names and numeric/categorical data types from `gradient_boosting_initial.pkl`'s `feature_names_in_`.
  - Produces a strictly **header-only** CSV containing **`26` columns total** (`organization_id` + the **25 exact model features**, `0` fabricated customer rows).
- **`backend/app/routers/imports.py`**:
  - Added authenticated endpoints `GET /api/imports/template` and `GET /api/imports/template/schema` (`L62–L93`, placed before `/{batch_id}`).
- **`frontend/src/services/api.js`** & **`frontend/src/pages/DataImport.jsx`**:
  - Added `getImportTemplateSchema()` and `downloadImportTemplateCsv()` client methods, a **Download 25-Feature ML Template** button, and an expandable **Expected Schema (`26 columns total`)** guide displaying each column's exact name, requirement, and data type (`integer`/`number`/`string`).

---

## 3. `QA-04` — Operational DuckDB Backup & Surgical Fixture Cleanup

1. **Git Ignore Safety (`.gitignore` `L13`):** Added `backend/data/*.duckdb.bak*` so backup snapshots are excluded from Git tracking.
2. **Pre-Cleanup Backup Created:**
   - File: `backend/data/imports.duckdb.bak_20261128`
   - Size: `19,410,944` bytes
   - SHA-256: `aa41351685ba34289202d533527736f18366111e396d9f74923b196fd3798cfd`
3. **Surgical Cleanup Results (unreferenced `2026-11-26` pytest rows removed; all QA/user records preserved):**

| DuckDB Table | Before Cleanup | After Cleanup | Preserved / Removed Summary |
| :--- | :---: | :---: | :--- |
| `staged_validations` | 39 | 17 | Removed unreferenced pytest validations |
| `import_batches` | 16 | 3 | Preserved `IMP-20261126-C8CBA7`, `IMP-20261126-F592BB`, `IMP-20261127-F32BF7` |
| `imported_customers` | 65 | 8 | Preserved only customers in the 3 retained batches |
| `prediction_runs` | 10 | 2 | Preserved QA runs `PRED-20261127-0FA33D`, `PRED-20261127-9B0839` |
| `prediction_results` | 32 | 3 | Preserved only predictions linked to the 2 QA runs |
| `retention_tasks` | 8 | 1 | Preserved QA task `TASK-20261128-1F2A6A` |
| `customer_interactions` | 2 | 0 | Removed only interactions linked to deleted test tasks |
| `app_users` | 3 | 3 | Intact: `USR-0001` (`admin`), `USR-0002` (`retention.manager`), `USR-0003` (`vk18`) |
| `app_settings` | 10 | 10 | Intact |
| `security_audit_logs` | 11 | 11 | Intact |

---

## 4. Verification & Test Results

All checks executed against the final Phase 10A workspace state:

1. **Full Backend Automated Test Suite (`pytest backend -q` against isolated temp `IMPORT_DB_PATH`):**
   - Result: **`69 passed, 0 failed, 1 warning`** in **`69.26s`** (including new `backend/test_phase10a.py` tests covering `QA-01` imported risk normalization in `ValueService` & `ReportService`, `GET /api/imports/template` 26-column header-only validation & schema types, and regression checks).
   - Operational QA database `backend/data/imports.duckdb` remained untouched during test execution.
2. **Frontend Lint (`npm run lint` / `oxlint`):**
   - Result: **`Found 0 warnings and 0 errors`** across **32 files** (104 rules).
3. **Frontend Production Build (`npm run build` / Vite `v8.3.7`):**
   - Result: **Succeeded with 0 errors**, **`2,461 modules transformed`**, built in **`1.09s`**.
4. **Live Headless Chrome UI & Production ASGI Probe (`probe_10a.mjs` against isolated `backend/run_prod.py` + production `frontend/dist`):**
   - `AUTH_STATUSES`: `[401, 401, 401, 429, 429]` (`AUTH_LOGIN_RATE_LIMIT=3`)
   - `QA-03`: Rendered `"Too many login attempts from this IP. Please retry in 57 seconds."` (`qa03RateLimitShown: true`, `qa03NotMisleading: true`).
   - `DataImport`: Rendered **Download 25-Feature ML Template** (`hasTemplateBtn: true`), **Expected Schema (`26 columns total`)** (`has26Schema: true`), live `GET /api/imports/template` returned `HTTP 200` with `26` columns (`tplDownload: { status: 200, cols: 26 }`), and cleaned history (`DI01_valid_structural.csv` present, synthetic `batch_25.csv` absent: `hasCleanHistoryCount: true`).
   - `CustomerValue` (Imported tab), `CustomerRisk`, and `Reports`: Loaded cleanly (`valueImportedOk: true`, `riskOk: true`, `reportsOk: true`), with **`consoleErrors: []`** and **`unexpectedHttpFailures: []`**.

---

## 5. Changed & Added Files (Phase 10A)

- `.gitignore`
- `backend/app/routers/imports.py`
- `backend/app/services/import_service.py`
- `backend/app/services/report_service.py`
- `backend/app/services/value_service.py`
- `backend/test_phase10a.py`
- `frontend/src/components/value/ValueCustomerDrawer.jsx`
- `frontend/src/context/AuthContext.jsx`
- `frontend/src/pages/CustomerRisk.jsx`
- `frontend/src/pages/CustomerValue.jsx`
- `frontend/src/pages/DataImport.jsx`
- `frontend/src/services/api.js`
- `PHASE10A_COMPLETION_REPORT.md`

---

## 6. Remaining Items Deferred to Phase 10B / Future Milestones

- **Phase 10B Candidate Enhancements:** Optional canonical 1,918-cohort baseline scoring / export path in Churn Prediction Center (`QA-05`), DuckDB unique index hardening & re-import/upsert policy (`QA-06`), and `staged_validations` TTL pruning (`QA-09`).
- **Deferred Architecture / Infra:** `HttpOnly` cookie + CSRF migration (`QA-02`) and Docker container runtime verification (`QA-07`).
