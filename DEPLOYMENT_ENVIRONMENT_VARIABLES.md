# RetentionPilot AI — Deployment Environment Variables Reference

> **Security Notice:** This document lists variable **names, defaults, formats, and purposes only**. Never commit `.env` files, real passwords, API keys, or signing secrets into version control.

---

## 1. Backend Environment Variables (FastAPI / Uvicorn)

| Variable Name | Required in Production | Default (Local Dev) | Format / Example | Description |
| :--- | :---: | :--- | :--- | :--- |
| `APP_ENV` | **Yes** | `development` | `production` \| `staging` \| `development` | Controls production strictness: disables Swagger `/docs`/`/redoc`/`/openapi.json` and rejects fallback dev secrets when set to `production`. |
| `RETENTIONPILOT_SECRET_KEY` | **Yes** | Built-in dev fallback *(unsafe for prod)* | Random >= 32-byte hex/URL-safe string (e.g., generated via `python -c "import secrets; print(secrets.token_urlsafe(48))"`) | Secret key used to sign and verify HS256 JWT access tokens in `backend/app/auth.py`. Must be rotated if exposed. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `480` *(overridden by Admin Settings UI `session_expire_minutes`)* | Integer (`15`–`1440`) | Fallback JWT expiration duration in minutes if operational settings table has not been initialized yet. |
| `CORS_ALLOW_ORIGINS` *(recommended addition)* | **Yes** | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated origins (e.g., `https://app.example.com`) | Explicit allowed frontend origins for FastAPI `CORSMiddleware`. Never use `*` together with `allow_credentials=True` in production. |
| `PORT` | No | `8000` | Integer (`8000`) | Listening port for the Uvicorn ASGI server behind Nginx/Caddy reverse proxy. |
| `HOST` | No | `127.0.0.1` | `0.0.0.0` (Docker) \| `127.0.0.1` (reverse-proxied localhost) | Bind address for Uvicorn. Keep `127.0.0.1` if Nginx runs on the same host. |
| `IMPORT_DB_PATH` *(optional override)* | No | `backend/data/imports.duckdb` | Absolute filesystem path on persistent volume | Location of the isolated operational DuckDB file storing users, settings, audit logs, imports, prediction runs, and retention tasks. Must reside on persistent storage. |
| `BOOTSTRAP_ADMIN_PASSWORD` *(recommended addition)* | First boot only | Dev seed *(unsafe for prod)* | Strong password string | Initial password injected only when seeding the first `admin` user into an empty `app_users` table; should be cleared after bootstrap. |
| `BOOTSTRAP_MANAGER_PASSWORD` *(optional)* | No | Dev seed *(unsafe for prod)* | Strong password string | Initial password for optional manager seed account, or omit in production and create managers via Admin User Management UI. |
| `ENABLE_API_DOCS` *(optional)* | No | `true` in dev, `false` in prod | `true` \| `false` | Toggles FastAPI `/docs`, `/redoc`, and `/openapi.json` visibility. Keep `false` in public deployments. |

---

## 2. Frontend Build Environment Variables (Vite / React)

> **Important:** Vite embeds `VITE_*` variables into static JavaScript at **build time** (`npm run build`), never put secrets or credentials in `VITE_*` variables.

| Variable Name | Required in Production | Default | Format / Example | Description |
| :--- | :---: | :--- | :--- | :--- |
| `VITE_API_BASE_URL` *(recommended addition)* | **Yes** | `""` (same-origin) or `http://127.0.0.1:8000` in dev | `""` (when Nginx serves SPA + `/api` on one domain) or `https://api.example.com` | Base origin for `fetchJson()` requests in `frontend/src/services/api.js` and SHAP visual assets in `ModelPerformance.jsx`. |

---

## 3. Infrastructure & Reverse Proxy Notes

- Always terminate HTTPS (`TLS 1.2+`) at the reverse proxy (`Nginx` / `Caddy` / managed Load Balancer) before forwarding requests to `uvicorn --workers 1`.
- Forward standard headers (`Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`) cleanly so proxy rate limits apply to client IPs rather than loopback.
- Ensure persistent volume backups cover `backend/data/imports.duckdb` and `backend/data/clv/` artifacts.
