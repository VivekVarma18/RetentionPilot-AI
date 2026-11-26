# RetentionPilot AI — API Documentation

All API endpoints are implemented across 13 FastAPI routers under `/api/*` (plus system `/health`, `/api/health`, `/`). In `APP_ENV=production`, interactive OpenAPI docs (`/docs`, `/redoc`, `/openapi.json`) are disabled by default unless `ENABLE_API_DOCS=true`.

---

## 1. Authentication & Role Requirements

- Pass `Authorization: Bearer <jwt>` on all protected routes.
- Allowed roles: `admin`, `retention_manager`.
- Unauthenticated requests return `HTTP 401`; unauthorized roles return `HTTP 403`.

| Endpoint | Method | Access | Purpose |
| :--- | :---: | :--- | :--- |
| `/health`, `/api/health` | `GET` | Public | Backend readiness, cohort size (`1,918`), ground-truth & model checks |
| `/` | `GET` | Public | Service metadata (`docs_url` omitted in production) |
| `/api/auth/login` | `POST` | Public (IP Rate-Limited) | Issue HS256 JWT (`OAuth2PasswordRequestForm`); returns `HTTP 429` above limit |
| `/api/auth/me` | `GET` | Authenticated | Return active user profile |
| `/api/auth/logout` | `POST` | Authenticated | Client-side logout confirmation |

---

## 2. Phase 1 Analytical Endpoints (`admin` | `retention_manager`)

| Endpoint | Method | Purpose |
| :--- | :---: | :--- |
| `/api/overview/filters` | `GET` | Available industries, plan tiers, risk/value filter values |
| `/api/overview/summary` | `GET` | Executive KPIs, revenue/risk distributions, priority preview |
| `/api/overview/kpis` | `GET` | Filtered executive KPI card values |
| `/api/overview/priority-customers` | `GET` | High-Value High-Risk Priority 1 customers (`43` baseline) |
| `/api/churn/summary` | `GET` | Observed churn cohort metrics & segment breakdowns (`20.13%` baseline) |
| `/api/risk/summary` | `GET` | Risk distribution (`449` High Risk), revenue exposure & cohort matrix |
| `/api/risk/protocols` | `GET` | Recommended retention playbook protocols by priority group |
| `/api/risk/methodology` | `GET` | Threshold (`$13,196`) & risk stratification methodology |
| `/api/model/performance` | `GET` | Gradient Boosting config, metrics (`69.01%` acc / `69.88%` ROC-AUC), SHAP paths |
| `/api/model/kpis` | `GET` | Model classification KPIs |
| `/api/model/confusion-matrix` | `GET` | `384`-sample holdout confusion matrix (`TN=217, FP=90, FN=29, TP=48`) |
| `/api/model/features` | `GET` | Ranked feature importance |
| `/api/model/shap/{image_name}` | `GET` | Strictly allowlisted PNG endpoint (`shap_feature_importance.png`, `shap_summary.png`) |

---

## 3. Customer Management, Data Import & Predictions (`admin` | `retention_manager`)

| Endpoint | Method | Purpose |
| :--- | :---: | :--- |
| `/api/customers` | `GET` | Searchable, filterable, sorted, server-paginated 1,918-customer directory |
| `/api/customers/{organization_id}` | `GET` | Enriched organization profile (`customer_prioritization` + DuckDB metrics) |
| `/api/imports/validate` | `POST` | Upload & validate CSV (`max_import_file_mb` cap), returning staged preview |
| `/api/imports/confirm` | `POST` | Commit staged validation (`skip` / `replace` duplicate policy) into DuckDB |
| `/api/imports` | `GET` | List confirmed import batches |
| `/api/imports/{batch_id}` | `GET` | Detailed import batch inspection |
| `/api/predictions/batches` | `GET` | List imported batches with model-compatibility flags |
| `/api/predictions/validate/{batch_id}` | `POST` | Validate stored batch records against `gradient_boosting_initial.pkl` schema |
| `/api/predictions/run` | `POST` | Execute real Scikit-Learn inference on compatible imported batch |
| `/api/predictions` | `GET` | List persisted prediction runs |
| `/api/predictions/{run_id}` | `GET` | Summary metrics for a prediction run |
| `/api/predictions/{run_id}/results` | `GET` | Filtered/paginated per-customer prediction scores |
| `/api/predictions/{run_id}/export` | `GET` | Formula-neutralized CSV export of prediction results |

---

## 4. Retention Actions, Customer Value & Reports (`admin` | `retention_manager`)

| Endpoint | Method | Purpose |
| :--- | :---: | :--- |
| `/api/actions/assignees` | `GET` | Active application users eligible for task assignment |
| `/api/actions/customers/lookup` | `GET` | Source-isolated lookup (`baseline` or `imported`) |
| `/api/actions/metrics` | `GET` | Task backlog, overdue, resolution & priority counts |
| `/api/actions/tasks` | `GET`, `POST` | List/filter paginated tasks or create a new retention task |
| `/api/actions/tasks/{task_id}` | `GET`, `PATCH` | Fetch full task + linked customer + interactions, or update details |
| `/api/actions/tasks/{task_id}/status` | `PATCH` | Transition status (`Pending`, `In Progress`, `Contacted`, `Resolved`, `Unsuccessful`) |
| `/api/actions/tasks/{task_id}/assign` | `PATCH` | Reassign task owner |
| `/api/actions/tasks/{task_id}/interactions` | `GET`, `POST` | List or append timestamped interaction logs |
| `/api/value/overview` | `GET` | Historical paid revenue vs ML 90-day estimate & 12-month survival KPIs |
| `/api/value/segments` | `GET` | Revenue & CLV breakdown by value/plan/risk segments |
| `/api/value/distribution` | `GET` | Value distribution histogram bins |
| `/api/value/customers` | `GET` | Paginated customer value & CLV directory (`baseline` or `imported`) |
| `/api/value/customers/{organization_id}` | `GET` | Organization CLV breakdown |
| `/api/value/methodology` | `GET` | Out-of-fold validation (`R²=0.6441`) & survival scenario assumptions |
| `/api/value/export` | `GET` | Formula-safe CSV export of customer value directory |
| `/api/reports/{report_type}` | `GET` | Generate structured report (`overview`, `churn`, `risk`, `value`, `model`, `retention`, `imports`) |
| `/api/reports/export/csv` | `POST` | Export filtered report as formula-safe CSV |
| `/api/reports/export/pdf` | `POST` | Export multi-page branded Matplotlib PDF report |

---

## 5. Administration, Settings & Audit Logs

| Endpoint | Method | Access | Purpose |
| :--- | :---: | :--- | :--- |
| `/api/users` | `GET`, `POST` | `admin` | List users or create user (`bcrypt`-hashed password) |
| `/api/users/roles/matrix` | `GET` | Authenticated | View role capabilities matrix |
| `/api/users/{user_id}` | `GET`, `PATCH` | `admin` | Inspect or edit user details/role (revokes prior JWTs via `token_version`) |
| `/api/users/{user_id}/status` | `PATCH` | `admin` | Activate/deactivate account (guards against last-admin lockout) |
| `/api/users/{user_id}/reset-password` | `POST` | `admin` | Admin password reset + `token_version` increment |
| `/api/settings` | `GET` | Authenticated | Read operational & security policy settings |
| `/api/settings` | `PUT` | `admin` | Update settings (`session_expire_minutes`, `min_password_length`, `max_import_file_mb`, etc.) |
| `/api/settings/profile` | `PATCH` | Authenticated | Update own display name & email |
| `/api/settings/profile/password` | `POST` | Authenticated | Change own password + issue refreshed JWT (`token_version` bumped) |
| `/api/settings/audit-logs` | `GET` | `admin` | Paginated security audit log (secret/password keys sanitized) |
