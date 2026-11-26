# RetentionPilot AI — Testing & Verification Guide

All checks below can be executed locally to validate functional, security, build, and data integrity invariants.

---

## 1. Backend Regression & Security Test Suite (66 Tests Across 15 Modules)

```bash
.venv\Scripts\python.exe -m pytest \
  backend/test_phase1.py \
  backend/test_churn.py \
  backend/test_risk.py \
  backend/test_model.py \
  backend/test_auth.py \
  backend/test_customers.py \
  backend/test_imports.py \
  backend/test_predictions.py \
  backend/test_actions.py \
  backend/test_value.py \
  backend/test_reports.py \
  backend/test_admin_settings.py \
  backend/test_security_phase9a.py \
  backend/test_security_phase9b.py \
  backend/test_phase9c.py -v --tb=short
```

Key security suites covered:
- `test_security_phase9a.py`: `/static/*` removal (`404`), allowlisted `/api/model/shap/*`, production `RETENTIONPILOT_SECRET_KEY` & `BOOTSTRAP_ADMIN_PASSWORD`, and Phase 1 RBAC (`401`/`403`/`200`).
- `test_security_phase9b.py`: Comma-separated CORS & `*` rejection, `matplotlib`/`pillow`/`bcrypt` PDF smoke test, `IMPORT_DB_PATH` persistence across restarts, `/docs`/`/redoc`/`/openapi.json` `404` in production, `POST /api/auth/login` `HTTP 429` throttling, security headers & CSP, and JWT expiry/RBAC.
- `test_phase9c.py`: FastAPI `lifespan` startup/shutdown logs, sanitized `500` global exception response without stack traces/DB paths/secrets, and canonical checksum/row preservation.

---

## 2. Frontend Static Analysis & Production Build

```bash
cd frontend
npm run lint     # Oxlint across 32 files (target: 0 warnings, 0 errors)
npm run build    # Vite code-split bundle verification
```

---

## 3. End-to-End Browser Verification (12 Tabs + History Navigation)

1. Start production backend (`HOST=127.0.0.1`, `PORT=8000`, `APP_ENV=production`, `RETENTIONPILOT_SECRET_KEY=...`, `CORS_ALLOW_ORIGINS=http://127.0.0.1:4173,http://localhost:4173`):
   ```bash
   python backend/run_prod.py
   ```
2. Serve built bundle via Vite preview (`frontend/`):
   ```bash
   npm run preview -- --host 127.0.0.1 --port 4173 --strictPort
   ```
3. Verify:
   - Login, all 12 tabs load cleanly with `0` console errors and `0` HTTP `>= 400` failures.
   - Browser Back / Forward switches `?tab=` history accurately without duplicate entries.
   - Direct tab URL (`/?tab=reports`), page refresh, and invalid `?tab=invalid` fallback (`overview`).
   - `/docs`, `/redoc`, and `/openapi.json` return `HTTP 404` on port `8000`.

---

## 4. Docker Validation Commands (For Container Hosts)

```bash
RETENTIONPILOT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" docker compose config
docker build -f backend/Dockerfile -t retentionpilot-backend:local .
```
