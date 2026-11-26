# RetentionPilot AI — Phase 9A Security Hardening Report

**Completion Date:** 2026-11-26  
**Scope:** Strictly resolves the **four Critical security blockers (`AUD-01`–`AUD-04`)** from `FINAL_DEPLOYMENT_READINESS_REPORT.md`. All High/Medium/Low audit items remain isolated for Phase 9B upon review.

---

## 1. Critical Findings Remediated (`AUD-01` – `AUD-04`)

### `AUD-01` — Unauthenticated `/static` Mount Exposing Datasets, Models & Scripts
- **Root Cause:** `backend/app/main.py` mounted the entire `customer_churn_clv/` directory (`DATA_DIR`) publicly at `/static`, allowing unauthenticated HTTP `GET` downloads of `customer_prioritization.csv`, `gradient_boosting_initial.pkl`, `customer_churn.duckdb`, raw `.parquet` tables, and training scripts.
- **Implemented Fix:**
  - Removed `StaticFiles(directory=str(DATA_DIR))` public `/static` mount from [main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py).
  - Added strictly allowlisted, RBAC-protected visualization endpoint `GET /api/model/shap/{image_name}` (`admin` | `retention_manager`) in [model.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/model.py) serving exclusively `shap_feature_importance.png` and `shap_summary.png`.
  - Updated [model_service.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/services/model_service.py) `shap_images` metadata paths to `/api/model/shap/...`.
  - Updated [ModelPerformance.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/pages/ModelPerformance.jsx) and [api.js](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/services/api.js) (`fetchModelShapImageUrl`) to load SHAP plots using authenticated Bearer requests and clean blob object URLs.
- **Verified Probe Result:** `/static/customer_prioritization.csv`, `/static/gradient_boosting_initial.pkl`, `/static/data/raw/invoices.parquet`, and `/static/shap_feature_importance.png` now return **`HTTP 404`**. Authenticated requests to `/api/model/shap/shap_feature_importance.png` and `/api/model/shap/shap_summary.png` return **`HTTP 200` (`image/png`)**; unauthenticated return **`HTTP 401`**; unauthorized role (`viewer`) returns **`HTTP 403`**; non-allowlisted paths return **`HTTP 404`**.

### `AUD-02` — Hardcoded JWT Secret Fallback & Unsafe Production Account Bootstrap
- **Root Cause:** `backend/app/auth.py` silently fell back to a literal development JWT key even in non-dev environments, and `backend/app/users.py` unconditionally seeded known demo credentials (`admin`, `retention.manager`) with fixed passwords.
- **Implemented Fix:**
  - Added environment helpers `get_app_env()` and `is_production()` in [config.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/config.py).
  - Updated [auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/auth.py) with `get_jwt_secret_key()` and `validate_security_configuration()`, invoked at ASGI startup in [main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py). When `APP_ENV=production`, startup raises `RuntimeError` immediately if `RETENTIONPILOT_SECRET_KEY` is missing, shorter than `32` characters, or matches the dev fallback secret.
  - Updated [users.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/users.py) `ensure_default_users_seeded()`:
    - Never deletes, overwrites, or resets existing users in `app_users`.
    - In `APP_ENV=production`: never creates fixed demo passwords. When `app_users` is empty on first boot, bootstraps a single initial admin exclusively from `BOOTSTRAP_ADMIN_PASSWORD` (rejecting missing passwords, `< 12` chars, or known dev demo passwords) and never logs plaintext passwords, secrets, or hashes.
    - In `development` mode: preserves local seed accounts cleanly so existing local workflows remain uninterrupted.

### `AUD-03` — Unauthenticated Phase 1 Analytical APIs
- **Root Cause:** Endpoints in `overview.py`, `churn.py`, `risk.py`, and `model.py` lacked JWT/role dependencies and returned customer-level records and model insights without authentication.
- **Implemented Fix:**
  - Applied `Depends(require_role("admin", "retention_manager"))` across all endpoints in [overview.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/overview.py), [churn.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/churn.py), [risk.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/risk.py), and [model.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/routers/model.py).
  - Preserved intentionally public health endpoints (`/health`, `/api/health`) and existing Phase 2–8 RBAC protections.
  - Updated Phase 1 regression suites ([test_phase1.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/test_phase1.py), [test_churn.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/test_churn.py), [test_risk.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/test_risk.py), [test_model.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/test_model.py)) to pass authenticated headers while keeping every canonical metric assertion identical.

### `AUD-04` — Hardcoded `http://127.0.0.1:8000` Frontend URLs
- **Root Cause:** `frontend/src/services/api.js` and `frontend/src/pages/ModelPerformance.jsx` hardcoded `http://127.0.0.1:8000`.
- **Implemented Fix:**
  - Configured `API_BASE_URL` in [api.js](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/services/api.js) using `import.meta.env.VITE_API_BASE_URL` with safe `buildApiUrl()` resolving against `window.location.origin` when `VITE_API_BASE_URL` is empty (`""`) for reverse-proxy deployments.
  - Configured `/api` proxy rules for both `server` and `preview` in [vite.config.js](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/vite.config.js) so local dev (`npm run dev`) and production preview (`npm run preview`) work out-of-the-box without hardcoded localhost URLs in client bundles.
  - Removed hardcoded `:8000` URL references from [ModelPerformance.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/pages/ModelPerformance.jsx) and [App.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/App.jsx).

---

## 2. Files Changed

- **Backend**:
  - `backend/app/config.py`, `backend/app/auth.py`, `backend/app/users.py`, `backend/app/main.py`
  - `backend/app/routers/overview.py`, `backend/app/routers/churn.py`, `backend/app/routers/risk.py`, `backend/app/routers/model.py`
  - `backend/app/services/model_service.py`
  - `backend/test_phase1.py`, `backend/test_churn.py`, `backend/test_risk.py`, `backend/test_model.py`, `backend/test_security_phase9a.py` *(new)*
- **Frontend**:
  - `frontend/vite.config.js`, `frontend/src/services/api.js`, `frontend/src/pages/ModelPerformance.jsx`, `frontend/src/App.jsx`
- **Documentation**:
  - `PHASE9A_SECURITY_HARDENING_REPORT.md` *(this report)*

---

## 3. Verification Results

| Verification Check | Observed Result |
| :--- | :--- |
| **Security & Backend Regression Suite (`pytest` across all 13 modules)** | **57 passed, 0 failed** (`3` deprecation warnings) in `78.66s`, including all 4 tests in `backend/test_security_phase9a.py` |
| **Frontend Production Build (`npm run build`)** | **2,459 modules transformed, 0 errors** (`built in 1.62s`); verified **0** occurrences of `127.0.0.1:8000` in `frontend/src/**` |
| **Runtime Probe Across All 12 Navigation Tabs (`vite preview` same-origin proxy)** | **0 console errors**, **0 failed HTTP requests (`>= 400`)** across all 12 tabs (`overview` through `settings`) |
| **Static Mount Exposure Check** | `/static/customer_prioritization.csv`, `/static/gradient_boosting_initial.pkl`, `/static/data/raw/invoices.parquet`, `/static/shap_feature_importance.png` all return **HTTP 404** |
| **Phase 1 Endpoint Auth Check** | All 12 Phase 1 analytics routes + `/api/model/shap/*` return **HTTP 401** unauthenticated, **HTTP 403** for disallowed `viewer` role, and **HTTP 200** for `admin` & `retention_manager`; `/api/health` & `/health` remain **HTTP 200** |
| **Production Startup Guard (`APP_ENV=production`)** | Startup raises `RuntimeError` cleanly when `RETENTIONPILOT_SECRET_KEY` is missing, `< 32` chars, or matches dev fallback; empty DB bootstrap rejects missing or demo `BOOTSTRAP_ADMIN_PASSWORD` |
| **Active Churn Model Checksum (`gradient_boosting_initial.pkl`)** | `SHA-256: F7CCB9D37564D92483E138D4D352C976AF125DFD02697224B23F6B6E2E619F30` (**unchanged**) |
| **Canonical Dataset Integrity (`customer_prioritization.csv`)** | **1,918** organizations (**unchanged**) |

---

## 4. Remaining Unresolved Findings (Deferred to Phase 9B Upon Approval)

Only High, Medium, and Low audit findings from `FINAL_DEPLOYMENT_READINESS_REPORT.md` remain intentionally deferred:
- **High:** `AUD-05` (restrict CORS `allow_origins` to env-configured explicit origins, remove `"*"`), `AUD-06` (update `backend/requirements.txt` with `matplotlib`, `pillow`, `bcrypt`), `AUD-07` (document single-worker `--workers 1` DuckDB persistent volume / PostgreSQL scaling boundary), `AUD-08` (production ASGI runner disabling `--reload` & `/docs`), `AUD-09` (login rate limiting & token cookie/CSP hardening).
- **Medium / Low:** `AUD-10` (frontend bundle code splitting), `AUD-11` (`lifespan` startup migration & sanitized 500 handler), `AUD-12` (`oxlint` warning cleanup), `AUD-13` (root `README.md`, `.env.example`, `Dockerfile` / `docker-compose.yml`, repo diagrams/screenshots), `AUD-14` (`popstate` listener for `?tab=` history).
