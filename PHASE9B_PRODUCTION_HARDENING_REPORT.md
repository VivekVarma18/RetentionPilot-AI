# RetentionPilot AI — Phase 9B Production Hardening Report

**Completion Date:** 2026-11-26  
**Baseline Commit:** `2efccbe` (Phase 9A)  
**Scope:** Resolves the **five High-priority findings (`AUD-05`–`AUD-09`)** from `FINAL_DEPLOYMENT_READINESS_REPORT.md`. Medium/Low items (`AUD-10`–`AUD-14`) remain isolated for Phase 9C upon review.

---

## 1. High-Priority Findings Remediated (`AUD-05` – `AUD-09`)

### `AUD-05` — CORS Security
- **Root Cause:** `backend/app/main.py` previously included wildcard `"*"` in `CORSMiddleware(allow_origins=...)` alongside `allow_credentials=True`.
- **Implemented Fix:**
  - Added `get_raw_cors_origins()` and `get_cors_allow_origins()` in [config.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/config.py) to parse comma-separated frontend origins from `CORS_ALLOW_ORIGINS`.
  - Removed `"*"` completely: `get_cors_allow_origins()` strips `"*"` in all modes and defaults to `[]` (strictly same-origin reverse proxy) in `APP_ENV=production` when unset, while preserving local development defaults (`localhost:5173`, `127.0.0.1:5173`, `localhost:4173`, `127.0.0.1:4173`, `localhost:3000`, `127.0.0.1:3000`).
  - Updated `validate_security_configuration()` in [auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/auth.py) to raise `RuntimeError` at startup if `"*"` appears in `CORS_ALLOW_ORIGINS` when `APP_ENV=production`.
  - Updated `create_app()` in [main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py) with explicit `allow_methods` and `allow_headers` (`Authorization`, `Content-Type`, `Accept`).

### `AUD-06` — Backend Runtime Dependencies
- **Root Cause:** `backend/requirements.txt` omitted `matplotlib`, `pillow`, and `bcrypt` (needed for Phase 7 PDF export and `bcrypt 5.x` hashing in `auth.py`) and retained unused `passlib[bcrypt]`.
- **Implemented Fix:**
  - Updated [requirements.txt](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/requirements.txt) with `numpy>=1.26.0`, `matplotlib>=3.8.0`, `pillow>=10.0.0`, and `bcrypt>=4.0.0`.
  - Removed unused `passlib[bcrypt]>=1.7.4` after confirming zero imports across `backend/` and `customer_churn_clv/`.
  - Added [requirements-dev.txt](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/requirements-dev.txt) (`-r requirements.txt`, `pytest>=8.0.0`, `httpx>=0.27.0`) so test tooling stays separate from minimal production containers.
- **Dependency Installation Evidence:**
  - Created a clean temporary virtual environment (`Python 3.13.2`), installed purely from `backend/requirements.txt`, and executed `bcrypt` `hash_password`/`verify_password` + `ReportService.export_report_pdf('overview')`:
    - Installed cleanly with `exit 0` (`fastapi-0.165.0`, `uvicorn-0.54.0`, `duckdb-2.0.1`, `scikit-learn-1.9.1`, `shap-0.54.1`, `matplotlib-3.11.2`, `pillow-13.0.0`, `bcrypt-5.0.0`, `python-jose-3.5.0`, `python-multipart-0.0.34`).
    - PDF + auth runtime smoke check output: `FRESH_VENV_OK retentionpilot_overview_report_20261126_0430.pdf 77350` (`%PDF-` verified).

### `AUD-07` — DuckDB Production Persistence & Single-Worker Enforcement
- **Root Cause:** `IMPORT_DB_PATH` was fixed to `backend/data/imports.duckdb`, risking data loss on container redeploys unless mounted explicitly, and multi-worker Uvicorn processes conflict with DuckDB's single-writer file lock.
- **Implemented Fix & Configuration:**
  - Added `get_import_db_path()` in [config.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/config.py) reading `IMPORT_DB_PATH` dynamically with backward-compatible default `backend/data/imports.duckdb`.
  - Updated [import_storage.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/import_storage.py) `ImportStorage` and `get_import_storage()` to honor `IMPORT_DB_PATH` changes cleanly without disturbing existing operational records or isolated test DB fixtures.
  - Added `validate_security_configuration()` guard in [auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/auth.py) rejecting `WEB_CONCURRENCY > 1` or `UVICORN_WORKERS > 1` in `production`.
  - Created [backend/Dockerfile](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/Dockerfile), [docker-compose.yml](file:///C:/Users/Vivek/Documents/Final_Year_Project/docker-compose.yml), and [.dockerignore](file:///C:/Users/Vivek/Documents/Final_Year_Project/.dockerignore) mounting named persistent Docker volume `retentionpilot_data:/data` with `IMPORT_DB_PATH=/data/imports.duckdb` and single worker (`UVICORN_WORKERS=1`, `WEB_CONCURRENCY=1`).
- **Single-Node Limitation & PostgreSQL Migration Criteria:**
  - DuckDB permits **only one read-write OS process** on `imports.duckdb` (`ImportStorage._lock` synchronizes threads within 1 worker process). All single-node VM / Docker deployments **must** run `--workers 1` backed by persistent storage (`retentionpilot_data:/data`).
  - Migrating `app_users`, `app_settings`, `security_audit_logs`, `retention_tasks`, `customer_interactions`, `import_batches`, `imported_customers`, `prediction_runs`, and `prediction_results` from DuckDB to managed **PostgreSQL** becomes necessary when: (1) horizontal multi-worker/multi-replica autoscaling is required for high API concurrency, (2) zero-downtime rolling blue-green deployments must share live operational writes simultaneously, or (3) high-frequency concurrent writes across multiple application nodes exceed single-process throughput.

### `AUD-08` — Production ASGI Startup & API Docs Guard
- **Root Cause:** `backend/run.py` used `reload=True`, localhost bind, and FastAPI left `/docs`, `/redoc`, and `/openapi.json` accessible regardless of `APP_ENV`.
- **Implemented Fix:**
  - Refactored [main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py) into `create_app()` setting `docs_url=None`, `redoc_url=None`, and `openapi_url=None` whenever `APP_ENV=production` (and `docs_url: None` on `GET /`), while keeping `backend/run.py` untouched for local development.
  - Created dedicated production ASGI entrypoint [backend/run_prod.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/run_prod.py), which sets `APP_ENV=production`, `workers=1`, `reload=False`, calls Phase 9A `validate_security_configuration()` before binding, and configures proxy-header forwarding cleanly.

### `AUD-09` — Login Rate Limiting & Security Headers
- **Root Cause:** `POST /api/auth/login` had no IP rate limiting, and API responses lacked defensive HTTP security headers and Content-Security-Policy (CSP).
- **Implemented Fix:**
  - Created [security.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/security.py) with thread-safe `SlidingWindowRateLimiter` (default `10` attempts / `60` seconds per IP via `AUTH_LOGIN_RATE_LIMIT` and `AUTH_LOGIN_WINDOW_SECONDS`), proxy-safe `extract_client_ip()` (honoring `X-Forwarded-For` / `X-Real-IP` only when `TRUST_PROXY_HEADERS=true` or peer is loopback), and `build_security_headers()`.
  - Integrated IP rate limiting into `POST /api/auth/login` in [routers/auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/auth.py), returning `HTTP 429 Too Many Requests` with `Retry-After` when exceeded.
  - Added HTTP security headers middleware in [main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py) setting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `X-XSS-Protection: 0`, `Content-Security-Policy` (`default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'` on API/production routes), `Cache-Control: no-store` on `/api/auth/*`, and `Strict-Transport-Security: max-age=31536000; includeSubDomains` when `APP_ENV=production`.
  - Preserved `localStorage` (`rp_token`) frontend token handling without breaking Phase 1–8 authentication flows.

---

## 2. Files Changed

- **Backend Application:**
  - [config.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/config.py)
  - [auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/auth.py)
  - [security.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/security.py) *(new)*
  - [import_storage.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/import_storage.py)
  - [routers/auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/auth.py)
  - [main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py)
  - [run_prod.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/run_prod.py) *(new)*
- **Dependencies & Container Config:**
  - [requirements.txt](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/requirements.txt)
  - [requirements-dev.txt](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/requirements-dev.txt) *(new)*
  - [Dockerfile](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/Dockerfile) *(new)*
  - [docker-compose.yml](file:///C:/Users/Vivek/Documents/Final_Year_Project/docker-compose.yml) *(new)*
  - [.dockerignore](file:///C:/Users/Vivek/Documents/Final_Year_Project/.dockerignore) *(new)*
- **Tests & Documentation:**
  - [conftest.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/conftest.py) *(new)*
  - [test_security_phase9b.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/test_security_phase9b.py) *(new)*
  - [PHASE9B_PRODUCTION_HARDENING_REPORT.md](file:///C:/Users/Vivek/Documents/Final_Year_Project/PHASE9B_PRODUCTION_HARDENING_REPORT.md) *(this report)*

---

## 3. Verification Results

| Verification Check | Observed Result |
| :--- | :--- |
| **Full Backend Regression & Security Suite (`pytest` across 14 modules)** | **64 passed, 0 failed** (`11` deprecation warnings) in `71.31s`, including all 7 tests in `backend/test_security_phase9b.py` and all 4 tests in `backend/test_security_phase9a.py` |
| **CORS Allowed & Rejected Origin Checks (`AUD-05`)** | Comma-separated origins allowed with credentials (`Access-Control-Allow-Origin` echoed); untrusted origins receive no `Access-Control-Allow-Origin`; `*` in `APP_ENV=production` raises `RuntimeError` |
| **Fresh Virtual Environment Dependency Install & PDF Export (`AUD-06`)** | Clean `python -m venv` + `pip install -r backend/requirements.txt` succeeded (`exit 0`); `bcrypt` auth & PDF export (`retentionpilot_overview_report_20261126_0430.pdf`, `77,350` bytes) succeeded |
| **DuckDB `IMPORT_DB_PATH` Persistence & Worker Check (`AUD-07`)** | Records persisted across simulated `ImportStorage` restart via `IMPORT_DB_PATH`; `UVICORN_WORKERS=2` in `production` raised `RuntimeError`; existing operational DB intact (`app_users`: 2, `import_batches`: 15, `prediction_runs`: 8, `retention_tasks`: 7) |
| **Live Production Startup & Docs Disablement (`AUD-08`)** | `backend/run_prod.py` failed fast without `RETENTIONPILOT_SECRET_KEY`; with strong key, `/api/health` returned `HTTP 200` while `/docs`, `/redoc`, and `/openapi.json` all returned `HTTP 404` |
| **Login Rate Limit, Security Headers, JWT Expiry & RBAC (`AUD-09`)** | Exhausting IP login attempts returned `HTTP 429` + `Retry-After` while separate client IP remained unaffected; verified `nosniff`, `DENY`, strict `CSP`, `Cache-Control: no-store`, `HSTS`, valid login/logout, expired JWT `401`, and `retention_manager` `403` on `/api/users` |
| **Frontend Production Build (`npm run build`)** | **2,459 modules transformed, 0 errors** (`built in 1.27s`) |
| **All 12 Navigation Tabs (`vite preview` proxied to live `run_prod.py`)** | All 12 tabs (`overview`, `customers`, `import`, `predict`, `churn`, `retention`, `actions`, `value`, `model`, `reports`, `users`, `settings`) rendered (`hasRoot: true`) with **0 console errors** and **0 HTTP failures (`>= 400`)** |
| **Canonical Churn Model (`gradient_boosting_initial.pkl`)** | `SHA-256: f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30` (**unchanged**) |
| **Canonical Dataset (`customer_prioritization.csv`)** | **1,918** organizations (**unchanged**) |

---

## 4. Production Startup & DuckDB Persistence Instructions

### Option A — Docker Compose (Recommended Single-Node Deployment)
1. Set required runtime environment variables (never commit `.env`):
   - `RETENTIONPILOT_SECRET_KEY` (`>= 32` random characters)
   - `BOOTSTRAP_ADMIN_PASSWORD` (strong `>= 12`-char password on first boot only when `app_users` is empty)
   - `CORS_ALLOW_ORIGINS` (e.g., `https://app.example.com`, or leave empty when serving same-origin via reverse proxy)
2. Start container with named persistent volume `retentionpilot_data:/data`:
   ```bash
   docker compose up -d --build
   ```
   DuckDB operational state persists at `/data/imports.duckdb` (`IMPORT_DB_PATH`) across container restarts and rebuilds with `UVICORN_WORKERS=1`.

### Option B — Direct Production ASGI (`backend/run_prod.py` or Uvicorn)
```bash
export APP_ENV=production
export RETENTIONPILOT_SECRET_KEY="<32+-char-random-secret>"
export IMPORT_DB_PATH="/var/lib/retentionpilot/imports.duckdb"
export CORS_ALLOW_ORIGINS="https://app.example.com"
python backend/run_prod.py
# Or equivalently behind Nginx/Caddy:
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers
```
Local development remains unchanged (`python backend/run.py` with `reload=True` and `/docs` enabled).

---

## 5. Remaining Risks & Limitations (Deferred)

1. **`localStorage` JWT Storage (`rp_token` in `AuthContext.jsx` / `api.js` — Deferred intentionally):**
   - **Risk:** Bearer tokens stored in browser `localStorage` can be read by injected JavaScript if a cross-site scripting (XSS) vulnerability were ever introduced.
   - **Recommended Future Migration:** Issue the JWT via an `HttpOnly; Secure; SameSite=Lax` cookie set by `POST /api/auth/login`, clear it in `POST /api/auth/logout`, read the cookie cleanly alongside `Authorization` in `get_current_user`, enforce CSRF origin/double-submit token protection on mutating routes, and update `fetch` calls to use `credentials: 'include'` without `localStorage`.
2. **In-Memory Single-Process Login Rate Limiter:**
   - Resets on backend process restart (acceptable for single-worker DuckDB deployments; complement with Nginx `limit_req_zone` at TLS termination).
3. **Phase 9C Audit Backlog (`AUD-10`–`AUD-14`):**
   - Frontend bundle code-splitting (`1,097.54 kB`), `@app.on_event("startup")` deprecation -> FastAPI `lifespan` + sanitized global `500` handler, `oxlint` warnings cleanup, submission README/`.env.example`/screenshot organization, and `?tab=` `popstate` history listener remain deferred pending Phase 9C approval.
