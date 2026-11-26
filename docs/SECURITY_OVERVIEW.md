# RetentionPilot AI — Security Overview

RetentionPilot AI incorporates defense-in-depth protections implemented through Phases 1–8 and hardened across Phases 9A–9C.

---

## 1. Authentication, Authorization & Token Lifecycle

- **Password Storage:** Adaptive `bcrypt` via [auth.py](file:///C:/Users/Vivek/Documents/Final_Year_Project/backend/app/auth.py) (`hash_password`, `verify_password`). Plaintext passwords and hashes are never returned in API responses or written to `security_audit_logs`.
- **Production Secret Enforcement (`AUD-02`):** When `APP_ENV=production`, `validate_security_configuration()` prevents startup if `RETENTIONPILOT_SECRET_KEY` is missing, shorter than `32` characters, or matches the development fallback string.
- **Safe First-Boot Admin Bootstrap (`AUD-02`):** In `production`, development demo credentials are never seeded; when `app_users` is empty on first launch, an initial administrator is seeded solely from `BOOTSTRAP_ADMIN_PASSWORD` (`>= 12` chars, non-demo). Existing users in DuckDB are never overwritten or deleted.
- **Session Revocation (`token_version`):** User deactivation, role modifications, password resets, and own password changes atomically increment `token_version` in `app_users`, immediately invalidating previously issued JWTs (`HTTP 401`).
- **RBAC Enforcement (`AUD-03`):** Every analytical, import, prediction, retention, value, report, user, and settings router validates JWT + permitted roles (`admin`, `retention_manager`) via `require_role(...)`; only `/health`, `/api/health`, `/`, and `/api/auth/login` are public.

---

## 2. Network, Endpoint & Transport Hardening

- **No Open Asset Exposure (`AUD-01`):** Public `/static` mounting of `customer_churn_clv/` was removed. SHAP images are served exclusively through authenticated `GET /api/model/shap/{image_name}` (`admin` | `retention_manager`), allowlisted strictly to `shap_feature_importance.png` and `shap_summary.png`.
- **Strict CORS (`AUD-05`):** `CORS_ALLOW_ORIGINS` parses explicit comma-separated frontend origins; `"*"` is disallowed in production alongside `allow_credentials=True` and defaults to `[]` for same-origin reverse proxies.
- **OpenAPI Docs Guard (`AUD-08`):** `/docs`, `/redoc`, and `/openapi.json` are disabled when `APP_ENV=production` unless explicitly overridden via `ENABLE_API_DOCS=true`.
- **Login Rate Limiting & Proxy Trust (`AUD-09`):** `POST /api/auth/login` enforces a per-IP sliding window (`AUTH_LOGIN_RATE_LIMIT=10` per `60`s, returning `HTTP 429` + `Retry-After`). `X-Forwarded-For` / `X-Real-IP` are honored only from loopback peers or when `TRUST_PROXY_HEADERS=true`.
- **Security Headers & Error Sanitization (`AUD-09`, `AUD-11`):** Responses attach `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, strict `Content-Security-Policy`, `Cache-Control: no-store` on `/api/auth/*`, and `Strict-Transport-Security` in production. Unhandled exceptions return a generic error + `error_id` correlation code without stack traces, paths, tokens, or secrets.
- **Input & Export Safety:** CSV uploads enforce `.csv` extension, UTF-8 decoding, and `max_import_file_mb` caps (`413` on overflow); CSV exports neutralize leading `=`, `+`, `-`, `@`, `\t`, `\r` formula characters.

---

## 3. Remaining Security Risk & Recommended Cookie Migration

- **Current Risk (`AUD-09`):** Frontend JWT tokens (`rp_token`) are currently stored in browser `localStorage` ([AuthContext.jsx](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/context/AuthContext.jsx), [api.js](file:///C:/Users/Vivek/Documents/Final_Year_Project/frontend/src/services/api.js)). If an XSS vulnerability were ever introduced in client JS or third-party dependencies, `localStorage` tokens could be read programmatically.
- **Recommended Separate Migration Plan (Out of Phase 9C Scope to Preserve Session Flow):**
  1. Set JWT inside an `HttpOnly; Secure; SameSite=Lax; Path=/` cookie from `POST /api/auth/login` and clear it (`max_age=0`) on `POST /api/auth/logout`.
  2. Update `get_current_user` to read the token from `request.cookies.get("rp_session")` cleanly.
  3. Add CSRF protection on state-changing routes (`POST`, `PUT`, `PATCH`, `DELETE`) via a double-submit `X-CSRF-Token` header / `SameSite=Lax` + strict `Origin` verification.
  4. Configure frontend `fetch(..., { credentials: 'include' })` and remove `localStorage.getItem('rp_token')`.
