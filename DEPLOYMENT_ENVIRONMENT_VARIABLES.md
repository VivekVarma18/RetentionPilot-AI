# RetentionPilot AI — Deployment Environment Variables Reference

> **Security Notice:** This document lists variable **names, defaults, formats, and purposes only**. Never commit `.env` files, real passwords, API keys, or signing secrets into version control.

---

## 1. Backend Environment Variables (FastAPI / Uvicorn)

| Variable Name | Required in Production | Default (Local Dev) | Format / Example | Description |
| :--- | :---: | :--- | :--- | :--- |
| `APP_ENV` | **Yes** | `development` | `production` \| `staging` \| `development` | Controls production strictness: disables Swagger `/docs`/`/redoc`/`/openapi.json` and rejects fallback dev secrets when set to `production`. |
| `RETENTIONPILOT_SECRET_KEY` | **Yes** | Built-in dev fallback *(unsafe for prod)* | Random >= 32-byte hex/URL-safe string (e.g., generated via `python -c "import secrets; print(secrets.token_urlsafe(48))"`) | Secret key used to sign and verify HS256 JWT access tokens in `backend/app/auth.py`. Must be rotated if exposed. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `480` *(overridden by Admin Settings UI `session_expire_minutes`)* | Integer (`15`–`1440`) | Fallback JWT expiration duration in minutes if operational settings table has not been initialized yet. |
| `CORS_ALLOW_ORIGINS` | **Yes** *(split origin)* | `http://localhost:5173,http://127.0.0.1:5173` *(dev)* / `[]` *(prod)* | Comma-separated HTTPS origins (e.g., `https://retentionpilot-ui.onrender.com`) | Explicit allowed frontend origins for FastAPI `CORSMiddleware` (variable name is strictly `CORS_ALLOW_ORIGINS`). Never use `*` in production. |
| `PORT` | Render sets dynamically | `8000` | Integer (`10000` on Render / `8000` local) | Listening port for Uvicorn (`backend/run_prod.py`). |
| `HOST` | No | `0.0.0.0` (`run_prod.py`) | `0.0.0.0` (cloud/Docker) \| `127.0.0.1` (local Nginx proxy) | Bind address for Uvicorn ASGI server. |
| `TRUST_PROXY_HEADERS` | **Yes** *(behind Render)* | `false` | `true` \| `false` | Enables proxy header inspection only when paired with `FORWARDED_ALLOW_IPS`. Do not set blindly when directly internet-exposed. |
| `FORWARDED_ALLOW_IPS` | **Yes** *(with proxy)* | `127.0.0.1` | `127.0.0.1,::1,10.0.0.0/8,100.64.0.0/10,172.16.0.0/12` | Trusted reverse-proxy IPs/CIDRs permitted to supply client `X-Forwarded-For` / `X-Forwarded-Proto`. |
| `IMPORT_DB_PATH` *(optional override)* | No | `backend/data/imports.duckdb` | `/tmp/imports.duckdb` *(Render free ephemeral)* or `/var/data/imports.duckdb` *(if volume mounted)* | Location of operational DuckDB file (`app_users`, settings, imports, predictions, tasks, audit logs). **Ephemeral on Render Free tier.** |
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
