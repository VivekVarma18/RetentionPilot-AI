# RetentionPilot AI — System Architecture

## 1. High-Level Topology

```mermaid
flowchart LR
    Browser["React 19 SPA (Code-Split Vite Bundle)"] -->|HTTPS / Same-Origin Proxy /api/*| Proxy["Nginx / Caddy Reverse Proxy (TLS + Headers)"]
    Proxy -->|HTTP 127.0.0.1:8000| API["FastAPI ASGI Server (uvicorn workers=1, lifespan)"]
    API -->|JWT + RBAC + Rate Limit| Routers["13 API Routers (/api/*)"]
    Routers -->|Read-Only Startup Load| Canonical["customer_churn_clv/ (1,918 CSV + .pkl + DuckDB Views)"]
    Routers -->|Read/Write Persistence| OpsDB["Operational DuckDB (IMPORT_DB_PATH /data/imports.duckdb)"]
    Routers -->|Out-of-Fold & Live 90d Reg| CLV["backend/data/clv/ (future_rev_90d_gbr.pkl)"]
```

---

## 2. Backend Architecture (`backend/app/`)

- **Application Factory & Lifecycle ([main.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/main.py)):**
  - `create_app()` builds FastAPI with conditional `/docs`, `/redoc`, and `/openapi.json` (disabled by default in `APP_ENV=production`), strict CORS origins (`get_cors_allow_origins()`), security headers middleware (`build_security_headers()`), FastAPI `lifespan` startup/shutdown context, and a sanitized global `Exception` handler.
- **Configuration ([config.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/config.py)):**
  - Centralizes read-only canonical paths (`CSV_PRIORITIZATION`, `MODEL_PATH`, `SHAP_IMPORTANCE_IMG`, `SHAP_SUMMARY_IMG`), dynamic `IMPORT_DB_PATH`, `APP_ENV`, `CORS_ALLOW_ORIGINS`, and `AUTH_LOGIN_RATE_LIMIT`.
- **Authentication & Runtime Security ([auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/auth.py), [security.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/security.py), [users.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/users.py)):**
  - Startup `validate_security_configuration()` rejects missing/short/demo JWT secrets, wildcard `*` CORS origins, and multi-worker `WEB_CONCURRENCY > 1` or `UVICORN_WORKERS > 1` in production.
  - Per-IP sliding-window throttling protects `POST /api/auth/login`.
- **Analytical & Operational Separation ([database.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/database.py), [import_storage.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/import_storage.py), [clv_engine.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/clv_engine.py)):**
  - Canonical cohort data (**1,918** accounts) and `gradient_boosting_initial.pkl` remain strictly read-only.
  - All Phase 3–8 mutable state writes exclusively to isolated `IMPORT_DB_PATH` under `ImportStorage._lock`.

---

## 3. Frontend Architecture (`frontend/src/`)

- **Shell & Routing ([App.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/App.jsx), [Sidebar.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/components/layout/Sidebar.jsx), [Header.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/components/layout/Header.jsx)):**
  - Lazy-loads all 12 workspace/admin pages (`React.lazy` + `<Suspense>`) and synchronizes `?tab=` via `history.pushState`, `history.replaceState`, and `window.addEventListener('popstate', ...)`.
- **Bundle Splitting ([vite.config.js](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/vite.config.js)):**
  - Separates `vendor-react`, `vendor-charts` (Recharts / D3), `vendor-icons` (Lucide), and individual route chunks (`20.81 kB`–`49.83 kB`), reducing entry script `index.js` from `1,097.54 kB` to `30.54 kB`.
- **API Client ([api.js](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/services/api.js)):**
  - Uses `import.meta.env.VITE_API_BASE_URL` cleanly with `buildApiUrl()` resolving relative `/api/*` paths for reverse-proxy deployments and fetching SHAP plots via Bearer-authenticated blobs.
