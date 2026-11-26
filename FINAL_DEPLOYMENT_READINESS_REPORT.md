# RetentionPilot AI — Final Deployment Readiness Audit Report

**Audit Date:** 2026-11-25  
**Scope:** End-to-end production readiness, security, data/ML integrity, frontend/backend configuration, and final submission audit across Phases 1–8 (`9d3c698`).  
**Mode:** Strictly read-only inspection (no source code, models, datasets, or database records were modified).

---

## Executive Readiness Verdict

**Overall Readiness Assessment: NOT READY FOR PUBLIC CLOUD DEPLOYMENT (LOCAL PORTFOLIO READY — CONDITIONAL PASS AFTER HARDENING)**

The core application across all 8 phases is **functionally complete and stable**:
- `53/53` backend regression tests pass (`pytest`).
- `vite build` succeeds cleanly with `0` build errors (`2,459` modules).
- Headless Chromium verification across all 12 navigation views produces `0` console errors and `0` failed network responses (`>= 400`).
- Canonical dataset (`1,918` rows) and active churn model `gradient_boosting_initial.pkl` (`SHA-256: F7CCB9D37564D92483E138D4D352C976AF125DFD02697224B23F6B6E2E619F30`) remain untouched.

However, **4 Critical blockers** and **5 High-severity findings** prevent safe public internet deployment until remediated (hardcoded localhost API URLs, unauthenticated `/static` exposure of datasets/models/parquets, unauthenticated Phase 1 analytics endpoints, hardcoded fallback JWT secret, wildcard CORS + credentials, auto-seeded default passwords, missing PDF deps in `requirements.txt`, and single-node DuckDB hosting limits).

---

## Findings Summary Matrix

| ID | Category | Finding Title | Severity |
| :--- | :--- | :--- | :--- |
| **AUD-01** | Security | Unauthenticated `/static` mount exposes CSV/Parquet datasets, DuckDB files, and `.pkl` models | **Critical** |
| **AUD-02** | Security | Hardcoded default JWT signing secret fallback in `auth.py` & auto-seeded demo passwords | **Critical** |
| **AUD-03** | Security | Phase 1 analytical routers (`/api/overview`, `/api/churn`, `/api/risk`, `/api/model`) lack JWT auth | **Critical** |
| **AUD-04** | Frontend | Hardcoded `http://127.0.0.1:8000` in `api.js` and `ModelPerformance.jsx` | **Critical** |
| **AUD-05** | Security | Insecure CORS configuration (`allow_origins` contains `"*"` alongside `allow_credentials=True`) | **High** |
| **AUD-06** | Backend | `backend/requirements.txt` omits runtime PDF & bcrypt packages (`matplotlib`, `pillow`, `bcrypt`) | **High** |
| **AUD-07** | Database | DuckDB single-writer locking and relative parquet paths under `customer_churn.duckdb` | **High** |
| **AUD-08** | Backend | Dev entrypoint (`backend/run.py`) uses `reload=True`, localhost binding, and unguarded `/docs` | **High** |
| **AUD-09** | Security | JWT stored in `localStorage` & absence of `/api/auth/login` rate limiting | **High** |
| **AUD-10** | Frontend | Large single JS bundle (`1,096.76 kB`) without route-level code splitting & `react-router-dom` unused | **Medium** |
| **AUD-11** | Backend | Deprecated FastAPI `@app.on_event("startup")` hook and verbose stack risk on unhandled 500s | **Medium** |
| **AUD-12** | Frontend | `oxlint` reports `48` warnings (unused imports, inline `NavContent` component in `Sidebar.jsx`) | **Medium** |
| **AUD-13** | Ops/Sub | Missing `.env.example`, root `README.md`, container/process manifests, and repo screenshot index | **Medium** |
| **AUD-14** | Frontend | Page routing uses `?tab=` URL query param rather than clean history paths; works reliably but non-standard | **Low** |
| **AUD-15** | Runtime | Production Vite build (`0` errors), all 12 tabs (`0` console/network errors), responsive mobile layouts | **Passed** |
| **AUD-16** | Data/ML | Canonical dataset (`1,918` rows), `gradient_boosting_initial.pkl` SHA-256, and isolated `backend/data/` verified | **Passed** |
| **AUD-17** | Security | No hardcoded credentials in UI (`LoginPage.jsx`), bcrypt password hashing, RBAC (`admin`/`retention_manager`), formula-safe CSV export | **Passed** |

---

## Detailed Audit Findings

### 1. Security Findings

#### [AUD-01] Unauthenticated `/static` Mount Exposes Models, Raw Parquets, CSVs, and Scripts — **Critical**
- **Evidence:** Live unauthenticated HTTP `GET` probe against `127.0.0.1:8000`:
  - `/static/customer_prioritization.csv` -> `HTTP 200` (`352,010` bytes)
  - `/static/gradient_boosting_initial.pkl` -> `HTTP 200` (`90,180` bytes)
  - `/static/data/raw/invoices.parquet` -> `HTTP 200` (`507,549` bytes)
  - `/static/shap_feature_importance.png` -> `HTTP 200` (`198,916` bytes)
- **Affected Files:** `backend/app/main.py` (lines 44–45), `backend/app/config.py` (`DATA_DIR = PROJECT_ROOT / "customer_churn_clv"`).
- **Recommended Fix:** Remove `StaticFiles(directory=str(DATA_DIR))` over the entire `customer_churn_clv` tree. Serve ONLY the two SHAP visualization PNGs from a dedicated read-only folder (e.g., `backend/static/shap/`) or authenticated endpoints (`GET /api/model/shap/{image_name}` protected by `Depends(get_current_user)`).

#### [AUD-02] Hardcoded Dev JWT Secret Fallback & Fixed Auto-Seeded Demo Passwords — **Critical**
- **Evidence:** `backend/app/auth.py` (lines 15–18) defaults `SECRET_KEY` to a literal fallback string when `RETENTIONPILOT_SECRET_KEY` is unset. Additionally, `backend/app/users.py` (`ensure_default_users_seeded`) automatically creates two default accounts with hardcoded initial passwords whenever `app_users` lacks them.
- **Affected Files:** `backend/app/auth.py` (lines 15–18), `backend/app/users.py` (lines 52–96).
- **Recommended Fix:** Require `RETENTIONPILOT_SECRET_KEY` explicitly when `APP_ENV=production` (fail startup if missing or < 32 bytes). Read initial bootstrap admin credentials from environment variables or a one-time CLI seed script so default dev passwords are never active in public deployments.

#### [AUD-03] Phase 1 Analytical Routers Lack Authentication Guards — **Critical**
- **Evidence:** Live unauthenticated HTTP `GET` probe without `Authorization` header returned:
  - `/api/overview/summary` -> `HTTP 200` (`13,075` bytes)
  - `/api/churn/summary` -> `HTTP 200` (`803,882` bytes — includes customer-level rows)
  - `/api/risk/summary` -> `HTTP 200` (`738,572` bytes — includes full customer risk directory rows)
  - `/api/model/performance` -> `HTTP 200` (`8,959` bytes)
  Meanwhile Phases 2–8 routes (`/api/customers`, `/api/imports`, `/api/predictions`, `/api/actions`, `/api/value`, `/api/reports`, `/api/users`) properly return `HTTP 401`.
- **Affected Files:** `backend/app/routers/overview.py`, `backend/app/routers/churn.py`, `backend/app/routers/risk.py`, `backend/app/routers/model.py`.
- **Recommended Fix:** Add `_current_user: User = Depends(require_role("admin", "retention_manager"))` (or `Depends(get_current_user)`) to all Phase 1 analytics endpoints and keep only `/health` / `/api/health` public. Update Phase 1 automated test fixtures cleanly if needed after approval.

#### [AUD-05] Wildcard `*` Origin Combined with `allow_credentials=True` in CORS — **High**
- **Evidence:** `backend/app/main.py` lines 29–41 configure `allow_origins=["http://localhost:5173", ..., "*"]` alongside `allow_credentials=True`.
- **Affected Files:** `backend/app/main.py` (lines 29–41).
- **Recommended Fix:** Parse `CORS_ALLOW_ORIGINS` from environment variables (explicit frontend origin(s) only, removing `"*"` in production).

#### [AUD-09] `localStorage` JWT Storage & Missing Auth Rate Limiting — **High**
- **Evidence:** `frontend/src/context/AuthContext.jsx` stores `rp_token` in `localStorage` (vulnerable to XSS exfiltration if a script injection ever occurred), and `POST /api/auth/login` (`backend/app/routers/auth.py`) has no rate limiter / brute-force throttle.
- **Affected Files:** `frontend/src/context/AuthContext.jsx`, `frontend/src/services/api.js`, `backend/app/routers/auth.py`.
- **Recommended Fix:** Add reverse-proxy / FastAPI IP-based rate limiting on `/api/auth/login` (e.g., 5–10 attempts/minute) and strict CSP headers; optionally migrate tokens to `HttpOnly; Secure; SameSite=Lax` cookies for internet-facing multi-tenant deployments.

#### [AUD-17] Verified Security Controls — **Passed**
- **Evidence:**
  - `frontend/src/pages/LoginPage.jsx` contains zero hardcoded credentials or auto-fill demo buttons.
  - `backend/app/auth.py` uses adaptive `bcrypt` (`bcrypt 5.0.0`), HS256 signed JWT, and `token_version` server-side invalidation on password reset/change, role updates, and deactivation.
  - Phases 2–8 RBAC (`require_role("admin")` vs `require_role("admin", "retention_manager")`), last-active-admin & self-lockout protection verified across `53/53` backend tests.
  - CSV exports in Phase 4, Phase 6 (`value_service.py`), and Phase 7 (`report_service.py`) apply formula-injection neutralization (`=`, `+`, `-`, `@`, `\t`, `\r`).
  - Phase 3 CSV import enforces strict `.csv` extension, UTF-8 decoding, configurable `1–10 MB` cap, and never executes file content.
  - `security_audit_logs` strips sensitive keys (`password`, `token`, `secret`, `hash`, `credential`).

---

### 2. Frontend Findings

#### [AUD-04] Hardcoded Localhost API URL (`http://127.0.0.1:8000`) — **Critical**
- **Evidence:** `frontend/src/services/api.js:1` defines `const API_BASE_URL = 'http://127.0.0.1:8000';` and `frontend/src/pages/ModelPerformance.jsx:451,483` hardcode `http://127.0.0.1:8000/static/...`. Neither checks `import.meta.env.VITE_API_BASE_URL` or relative reverse-proxy paths.
- **Affected Files:** `frontend/src/services/api.js`, `frontend/src/pages/ModelPerformance.jsx`.
- **Recommended Fix:** Replace literal URLs with `const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';` (allowing relative same-origin `/api/...` when proxied behind Nginx/Caddy or explicit domain via Vite build env var) and update SHAP image URLs cleanly.

#### [AUD-10] Large Single JS Bundle & Unused `react-router-dom` Dependency — **Medium**
- **Evidence:** `npm run build` reports `dist/assets/index-dTVG-37o.js 1,096.76 kB | gzip: 271.29 kB` and warns about chunks > 500 kB. `react-router-dom` (`^7.18.5`) is listed in `frontend/package.json` while `App.jsx` switches views via query parameter state (`?tab=...`).
- **Affected Files:** `frontend/vite.config.js`, `frontend/package.json`, `frontend/src/App.jsx`.
- **Recommended Fix:** Lazy-load secondary/heavy pages (`Reports`, `CustomerValue`, `ModelPerformance`, `UserManagement`) via `React.lazy` + `Suspense` or configure `build.rollupOptions.output.manualChunks` (separating `recharts` & `lucide-react` vendor chunks). Optionally remove unused `react-router-dom` or migrate tabs to `<BrowserRouter>` routes cleanly.

#### [AUD-12] Linter Warnings in `oxlint` (`npm run lint`) — **Medium**
- **Evidence:** `npm run lint` exited cleanly (`0 errors`), reporting `48 warnings` across `31` files (e.g., unused Lucide imports in `Header.jsx`, `CustomerProfileDrawer.jsx`, `CustomerRisk.jsx`; `NavContent` defined inside `Sidebar` render; `set-state-in-effect` warnings).
- **Affected Files:** `frontend/src/components/layout/Sidebar.jsx`, `frontend/src/components/layout/Header.jsx`, `frontend/src/components/customers/CustomerProfileDrawer.jsx`, `frontend/src/pages/CustomerRisk.jsx`.
- **Recommended Fix:** Extract `NavContent` outside `Sidebar`, prune unused imports, and tidy effect warnings cleanly without altering UI behavior.

#### [AUD-14] Query-Parameter Tab Navigation (`?tab=`) — **Low**
- **Evidence:** `frontend/src/App.jsx` updates `window.history.pushState` using `?tab=<id>`, which avoids SPA fallback 404 issues on subpaths (`/reports`, `/value`) cleanly in static hosting without rewrite rules, though browser Back/Forward `popstate` listeners are not attached.
- **Recommended Fix:** Optional `popstate` listener in `App.jsx` so browser Back/Forward buttons update `activeTab`.

#### [AUD-15] Runtime & Production Build Verification — **Passed**
- **Evidence:** `npm run build` succeeds in `1.25s` (`2,459` modules, `0` errors). Headless Chromium CDP audit visiting all 12 tabs (`overview`, `customers`, `import`, `predict`, `churn`, `retention`, `actions`, `value`, `model`, `reports`, `users`, `settings`) recorded **0 runtime exceptions**, **0 console errors**, and **0 HTTP >=400 failures**. Desktop (`1440px`) and mobile (`390px`) layouts previously verified across all phase screenshots without horizontal clipping.

---

### 3. Backend Findings

#### [AUD-06] Missing Runtime Dependencies in `backend/requirements.txt` — **High**
- **Evidence:** `backend/requirements.txt` has only 11 packages (`fastapi`, `uvicorn`, `pydantic`, `pandas`, `scikit-learn`, `duckdb`, `joblib`, `shap`, `python-jose[cryptography]`, `passlib[bcrypt]`, `python-multipart`). It omits **`matplotlib`**, **`pillow`** (required by `ReportService.export_report_pdf()` in Phase 7), and **`bcrypt`** (used directly by `auth.py` since `passlib` fails with `bcrypt 5.x`).
- **Affected Files:** `backend/requirements.txt`.
- **Recommended Fix:** Add `matplotlib>=3.8.0`, `pillow>=10.0.0`, `bcrypt>=4.0.0` (and remove unused `passlib[bcrypt]` or split dev/test dependencies into `requirements-dev.txt`). Test clean `pip install -r requirements.txt` inside a fresh virtual environment before deploy.

#### [AUD-08] Development Server Settings (`run.py`) & Unprotected API Docs — **High**
- **Evidence:** `backend/run.py` starts Uvicorn with `host="127.0.0.1"` and `reload=True`. `backend/app/main.py` leaves `/docs` (`HTTP 200`), `/redoc`, and `/openapi.json` (`154,616` bytes) publicly exposed.
- **Affected Files:** `backend/run.py`, `backend/app/main.py`.
- **Recommended Fix:** Use a dedicated production command (`uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` behind reverse proxy) without `--reload`, and disable `/docs`, `/redoc`, `/openapi.json` via `APP_ENV=production`.

#### [AUD-11] FastAPI `on_event("startup")` Deprecation & Error Hygiene — **Medium**
- **Evidence:** `backend/app/main.py:59` uses `@app.on_event("startup")` (generates `DeprecationWarning` in FastAPI logs/tests). Global unhandled exception handler is not explicitly customized to guarantee sanitized 500 JSON responses without framework leakage.
- **Affected Files:** `backend/app/main.py`.
- **Recommended Fix:** Migrate `@app.on_event("startup")` to FastAPI `lifespan` async context manager and add a sanitized global exception handler.

---

### 4. Database & ML Integrity Findings

#### [AUD-07] DuckDB Single-Node Concurrency & Ephemeral PaaS Filesystem Risk — **High**
- **Evidence:**
  1. Operational state (`staged_validations`, `import_batches`, `imported_customers`, `prediction_runs`, `prediction_results`, `retention_tasks`, `customer_interactions`, `app_users`, `app_settings`, `security_audit_logs`) persists in local file `backend/data/imports.duckdb` (`8.66 MB`). DuckDB allows only **one read-write process at a time**; launching `--workers 2+` will cause file lock failures.
  2. `.gitignore` excludes `backend/data/*.duckdb*`. Deploying on stateless/ephemeral containers (e.g., Render free tier, Cloud Run, Heroku) without a persistent volume will wipe created users, import batches, predictions, and tasks on container restart.
  3. `customer_churn.duckdb` views (`customer_historical_value`, `customer_value_as_of_snapshot`) reference relative path `'data/raw/*.parquet'`, which fails unless CWD is `customer_churn_clv/` (note `DataRepository` gracefully uses `customer_prioritization.csv` + `customer_churn_features`, while `clv_engine.py` explicitly passes absolute `.as_posix()` paths to `read_parquet()`).
- **Affected Files:** `backend/app/import_storage.py`, `backend/app/config.py`, `backend/app/database.py`, `backend/data/imports.duckdb`.
- **Recommended Fix:** Run backend strictly with `--workers 1` backed by a persistent disk mount (`DATA_DIR` / `IMPORT_DB_PATH` pointing to mounted persistent storage) for single-node VM / Docker volume hosting; migrate operational tables to managed PostgreSQL if multi-worker horizontal scaling is required.

#### [AUD-16] Canonical Dataset, Active Model & CLV Artifacts — **Passed**
- **Evidence:**
  - `customer_churn_clv/customer_prioritization.csv`: `1,918` rows verified intact.
  - `customer_churn_clv/gradient_boosting_initial.pkl`: SHA-256 `F7CCB9D37564D92483E138D4D352C976AF125DFD02697224B23F6B6E2E619F30` verified identical to post-Phase 5 baseline.
  - Isolated CLV artifacts (`backend/data/clv/future_rev_90d_gbr.pkl`, `clv_validation_metrics.json`, `baseline_oof_90d_predictions.csv`) exist, load cleanly, and are committed cleanly in Git without modifying any canonical model or dataset.

---

### 5. Recommended Deployment Architecture

Because RetentionPilot AI relies on **in-process Scikit-Learn inference** + **read-only analytical DuckDB** + **single-writer operational DuckDB (`imports.duckdb`)**, the cleanest, lowest-risk production topology is:

1. **Single-Node Docker / Cloud VM Architecture (Recommended for B.Tech Demo & Single-Team Production)**:
   - **Reverse Proxy & TLS (`Nginx` or `Caddy`)**: Terminates HTTPS (`Let's Encrypt` auto-TLS), adds security headers (`CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `HSTS`), rate-limits `/api/auth/login`, serves built static React SPA (`frontend/dist`), and proxies `/api/*` to Uvicorn (`127.0.0.1:8000`). Using **same-origin reverse proxying** eliminates cross-origin CORS exposure completely!
   - **Backend Service (`Uvicorn`, `--workers 1 --threads`)**: Runs FastAPI inside Python 3.13 venv with persistent Docker/VM volume mounted for `backend/data/` so `imports.duckdb` survives redeploys. Note: `DuckDB` + `ThreadPool` inside a single process (`ImportStorage._lock`) safely handles concurrent requests within 1 worker process.
   - **Frontend Static Bundle (`frontend/dist`)**: Built with `VITE_API_BASE_URL=""` (same-origin `/api`) or `https://api.<domain>` if hosted separately on Vercel/Netlify.

2. **Alternative Split Hosting (Frontend on Vercel/Netlify + Backend on Render/Railway/Fly.io)**:
   - Viable ONLY with a **persistent disk volume** attached to the backend instance at `backend/data/`, `--workers 1`, explicit `CORS_ALLOW_ORIGINS=https://<frontend-domain>`, and `VITE_API_BASE_URL=https://<backend-domain>`.

---

### 6. Final Submission & Documentation Gaps ([AUD-13] — **Medium**)

- **Missing Repository Files**: No root `README.md` (setup, architecture, credentials disclaimer, API/test instructions), no `.env.example`, no `Dockerfile` / `docker-compose.yml` for reproducible evaluation runs.
- **Unorganized Temporary / Scratch Files**: Root `scratch/` folder holds ~35 ad-hoc scripts & logs (`test_page1_e2e.py`, `pbix_edit_temp/`, etc.) and `pahse docs/` typoed folder contains draft `.docx` files; `backend/data/imports.duckdb` (`8.66 MB`) currently sits locally from Phase 8 runtime capture (gitignored).
- **Screenshots Location**: Phases 2–8 screenshots currently reside inside the IDE artifact directory (`C:\Users\Vivek\.gemini\antigravity\brain\1434d863-00b4-42d1-81c1-92d91887846e\`) rather than a committed `docs/screenshots/` repository folder for GitHub viewers & examiners.

---

## Critical Blockers Before Public Deployment

1. **AUD-01**: Remove unauthenticated `/static` exposure of `customer_churn_clv/` (raw parquet invoices/users, `.duckdb`, `.pkl`).
2. **AUD-02**: Fail fast if `RETENTIONPILOT_SECRET_KEY` is missing in production; externalize initial admin bootstrap credentials.
3. **AUD-03**: Enforce JWT / role authentication on Phase 1 analytical routers (`overview`, `churn`, `risk`, `model`).
4. **AUD-04**: Replace hardcoded `http://127.0.0.1:8000` in `api.js` and `ModelPerformance.jsx` with `import.meta.env.VITE_API_BASE_URL`.

*(Alongside High items AUD-05 CORS restriction, AUD-06 `requirements.txt` completeness, AUD-07 persistent volume + `--workers 1`, AUD-08 disabling `/docs` & `--reload`, and AUD-09 login throttling.)*

---

## Exact Next Steps in Execution Order (Upon Your Approval)

1. **Harden Backend Config & Security**:
   - Update `backend/app/auth.py` (enforce `RETENTIONPILOT_SECRET_KEY` in `production`), `backend/app/main.py` (env-driven `CORS_ALLOW_ORIGINS`, conditional `/docs` disable in production, `lifespan` handler, replace raw `DATA_DIR` `/static` mount with authenticated/scoped SHAP image serving only), and add `Depends(require_role("admin", "retention_manager"))` to Phase 1 routers (`overview`, `churn`, `risk`, `model`).
2. **Update Dependencies & Env Config**:
   - Update `backend/requirements.txt` with `matplotlib`, `pillow`, `bcrypt`, pin cleanly, and create `.env.example` (no secrets).
3. **Externalize Frontend API Origin & Bundle Split**:
   - Update `frontend/src/services/api.js` and `frontend/src/pages/ModelPerformance.jsx` to use `import.meta.env.VITE_API_BASE_URL`, extract `NavContent` in `Sidebar.jsx`, add lazy route splitting in `App.jsx`, and verify clean `npm run lint` + `npm run build`.
4. **Add Production Runbook, Docker / Reverse Proxy Templates & Clean Docs**:
   - Add root `README.md`, `Dockerfile` + `docker-compose.yml` (with persistent `backend/data` volume and Nginx reverse proxy template).
   - Organize representative screenshots under `docs/screenshots/` and document architecture/ER diagrams for project submission.
5. **Re-Run Full Verification**:
   - Run full backend `pytest` (including new security tests for `/static` lock & Phase 1 auth), clean `vite build`, verify `gradient_boosting_initial.pkl` SHA-256 and `1,918` canonical rows, and commit final hardening cleanly.
