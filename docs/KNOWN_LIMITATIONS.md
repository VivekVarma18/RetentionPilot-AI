# RetentionPilot AI — Known Limitations & Scope Boundaries

1. **Single-Process Operational DuckDB (`--workers 1`):**
   - DuckDB supports only a single read-write process against `IMPORT_DB_PATH` (`backend/data/imports.duckdb` or `/data/imports.duckdb`). Launching multiple Uvicorn workers fails startup checks (`AUD-07`). High-concurrency horizontal scaling requires migrating operational tables to PostgreSQL.
2. **Client-Side `localStorage` JWT Storage (`rp_token`):**
   - Preserved intentionally for current SPA compatibility. Future hardening for strict multi-tenant exposure should migrate JWT delivery to `HttpOnly; Secure; SameSite=Lax` cookies with CSRF token checks.
3. **In-Memory IP Login Rate Limiter:**
   - The `SlidingWindowRateLimiter` protects `POST /api/auth/login` cleanly within the single backend process; rate counters reset if the process restarts. Combine with Nginx `limit_req_zone` at the reverse-proxy edge.
4. **CLV Observation Window Boundary (`2025-12-31`):**
   - Observed billing data ends 90 days post-snapshot (`2025-12-31`). Consequently, `est_future_revenue_90d` uses 5-fold out-of-fold ML regression (`future_rev_90d_gbr.pkl`), while 12-month Expected CLV (`projected_clv_12m_scenario`) is a survival-adjusted deterministic scenario rather than a multi-year supervised model.
5. **Association vs. Causation in SHAP Explainability:**
   - TreeSHAP feature attributions reflect statistical associations inside `gradient_boosting_initial.pkl`, not causal proof.
6. **Analytical DuckDB Relative Parquet Views:**
   - Two legacy analytical views inside read-only `customer_churn.duckdb` reference relative `'data/raw/*.parquet'`. Runtime services avoid relying on those relative views by reading `customer_prioritization.csv`, `customer_churn_features`, and explicit `.as_posix()` Parquet paths in `clv_engine.py`.
7. **Docker Verification Host Constraint:**
   - Docker Desktop / CLI is not installed in the Windows development environment, so `docker build` and `docker compose up` could not be executed locally; container manifests were reviewed statically and runtime behavior was verified via live `python backend/run_prod.py` and clean `venv` installation.
