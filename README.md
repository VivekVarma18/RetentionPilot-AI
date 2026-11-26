# RetentionPilot AI — Predict Churn. Understand Risk. Improve Retention.

An AI-powered SaaS **Customer Churn Prediction, Explainable Risk Prioritization, and Customer Value Intelligence Platform** built with **FastAPI**, **React 19**, **DuckDB**, **Scikit-Learn**, and **SHAP** for B2B SaaS retention teams.

---

## 1. Project Introduction & Problem Statement

Customer retention is a primary growth lever for subscription SaaS platforms, yet retention teams rarely fail from a lack of raw product or billing logs—they fail because churn risk is hidden across fragmented usage, invoice failure, tenure, and expansion signals without explainability or operational triage.

**RetentionPilot AI** unifies predictive machine learning inference, SHAP explainability, revenue-aware risk segmentation (`Priority 1–3`), post-snapshot customer lifetime value (CLV) analytics, self-service batch CSV ingestion, retention task workflows, and audited enterprise reporting in one controlled full-stack platform.

---

## 2. Objectives & Major Features

1. **Executive Overview:** Real-time KPI summary across **1,918 SaaS organizations**, **20.13%** historical observed churn rate (`386` churned / `1,532` retained), and **\$19,240,623** historical paid revenue, filtered by industry, plan tier, risk category, and value tier.
2. **Customer Management:** Searchable, sortable, server-paginated customer directory displaying tenure, subscription age, seat/user counts, paid revenue, predicted churn probability, risk category, value tier, priority group, and full drawer profiles.
3. **Data Import Module:** Validated CSV ingestion into an isolated DuckDB schema (`staged_validations`, `import_batches`, `imported_customers`) with pre-commit preview, missing/invalid value checks, duplicate organization policy handling (`skip` / `replace`), and ML feature readiness checks.
4. **Churn Prediction Center:** Genuine real-time inference against compatible imported batches using the preserved `gradient_boosting_initial.pkl` Scikit-Learn pipeline (`63` transformed features), risk classification, run history, filtering, and formula-safe CSV export.
5. **Churn Analysis & Risk Prioritization:** Granular churn driver breakdowns by plan tier, tenure, employee band, engagement, and billing failures alongside the **43** High-Value, High-Risk (`Priority 1`, **\$893,289** revenue at risk) intervention queue.
6. **Retention Action Center:** End-to-end task lifecycle (`Pending`, `In Progress`, `Contacted`, `Resolved`, `Unsuccessful`), customer lookup across baseline & imported cohorts (`source_type` isolated), assignee filtering, overdue tracking, and timestamped interaction logs.
7. **Customer Value & CLV:** Leakage-safe out-of-fold 90-day future revenue estimation + 12-month survival-adjusted scenario projections clearly separated from audited historical paid revenue.
8. **Model Performance & Explainable AI (XAI):** Precision/Recall/ROC-AUC/confusion-matrix diagnostics (`69.01%` accuracy, `62.34%` recall, `34.78%` precision, `69.88%` ROC-AUC) and authenticated SHAP feature importance & summary plots.
9. **Reports & Analytics:** Cross-module reports (`overview`, `churn`, `risk`, `value`, `model`, `retention`, `imports`) with multi-page enterprise PDF export (`matplotlib.PdfPages`) and formula-neutralized CSV export.
10. **Settings, User Management & Audit Logging:** `bcrypt` user directory, RBAC matrix (`admin` vs `retention_manager`), `token_version` session revocation, security policies, and sanitized `security_audit_logs`.

---

## 3. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19 (`19.3.1`), Vite 8, Tailwind CSS v4, Recharts, Lucide React, Oxlint |
| **Backend API** | Python 3.13, FastAPI (`lifespan`, RBAC `Depends`, global error sanitization), Uvicorn (`workers=1`), Pydantic |
| **Machine Learning & XAI** | Scikit-Learn (`GradientBoostingClassifier`, `GradientBoostingRegressor`, `ColumnTransformer`, `OneHotEncoder`), Pandas, NumPy, Joblib, SHAP |
| **Data & Persistence** | DuckDB (read-only analytical dataset + isolated read-write operational store `imports.duckdb`), Matplotlib / Pillow (enterprise PDF generation) |
| **Security** | HS256 JWT (`python-jose`), `bcrypt`, IP sliding-window login rate limiter, security headers + CSP, same-origin reverse-proxy architecture |

---

## 4. Architecture Overview

- **Read-Only Analytical Core (`customer_churn_clv/`):** Canonical `customer_prioritization.csv` (**1,918** organizations), `gradient_boosting_initial.pkl`, `customer_churn.duckdb`, and SHAP assets loaded read-only at startup and never mutated.
- **Isolated Operational Store (`IMPORT_DB_PATH`, default `backend/data/imports.duckdb`):** Persists 10 operational tables (`staged_validations`, `import_batches`, `imported_customers`, `prediction_runs`, `prediction_results`, `retention_tasks`, `customer_interactions`, `app_users`, `app_settings`, `security_audit_logs`) cleanly separated from canonical cohorts.
- **Lazy-Loaded React SPA (`frontend/`):** Routes split dynamically across all 12 workspace/admin tabs using `?tab=` history synchronization (`popstate`) and env-configured `VITE_API_BASE_URL` for same-origin reverse-proxy or split deployments.

See [docs/SYSTEM_ARCHITECTURE.md](docs/SYSTEM_ARCHITECTURE.md) for diagrams and request flows.

---

## 5. Dataset Details

- **Canonical Cohort Size:** **1,918** B2B SaaS organizations (`customer_churn_clv/customer_prioritization.csv`).
- **Snapshot Date:** 30 September 2025 (features precede or terminate at snapshot cutoff; post-snapshot window `2025-10-01` to `2025-12-31` captures churn outcomes and 90-day future billing).
- **Historical Churn Outcome:** **386** churned (**20.13%**), **1,532** retained (**79.87%**).
- **Historical Paid Revenue:** **\$19,240,623** cumulative audited invoice payments prior to snapshot cutoff.

---

## 6. Gradient Boosting Model Explanation

- **Active Artifact:** `customer_churn_clv/gradient_boosting_initial.pkl` (`SHA-256: f7ccb9d37564d92483e138d4d352c976af125dfd02697224b23f6b6e2e619f30`).
- **Algorithm & Hyperparameters:** Scikit-Learn `GradientBoostingClassifier` (`n_estimators=100`, `learning_rate=0.05`, `max_depth=2`, `random_state=42`) trained with `compute_sample_weight("balanced")` on an 80% / 20% stratified split (`1,534` train / `384` holdout test).
- **Preprocessing Pipeline:** `ColumnTransformer` processing `25` raw features (`16` numeric + `5` categorical encoded via `OneHotEncoder(handle_unknown="ignore")`, expanding cleanly with interaction/derived terms into `63` transformed features).

---

## 7. Model Evaluation Metrics (384 Holdout Test Accounts)

| Metric | Verified Score | Interpretation |
| :--- | :---: | :--- |
| **Accuracy** | **69.01%** | Overall classification correctness on unseen holdout split |
| **Recall (Churned)** | **62.34%** | Captures `48` of `77` churned accounts (`TP=48`, `FN=29`) — prioritized for retention outreach coverage |
| **Precision (Churned)** | **34.78%** | `48` true positives vs `90` false positives (`TN=217`, `FP=90`) reflecting balanced-weight class imbalance sensitivity |
| **F1-Score** | **44.65%** | Harmonic balance of precision and recall |
| **ROC-AUC** | **69.88%** | Ranking discrimination across churn risk thresholds |
| **PR-AUC** | **35.79%** | Precision-Recall area above the `20.05%` holdout base rate |

---

## 8. Explainable AI (SHAP)

- Global TreeSHAP feature importance (`shap_feature_importance.png`) and beeswarm feature-impact plots (`shap_summary.png`) highlight key predictive drivers (`subscription_age_days`, `seats`, `active_user_ratio`, `days_since_last_activity`, billing failure rates, and plan tier).
- In production, SHAP plots are served **exclusively through authenticated RBAC endpoint `GET /api/model/shap/{image_name}`** (`admin` | `retention_manager`) — never via open static file directories.
- **Methodological Integrity:** **SHAP explains model associations, not causation.** Feature attributions reflect statistical patterns learned by the ensemble, not guaranteed causal triggers in customer behavior.

---

## 9. Customer Risk Prioritization

Accounts are stratified jointly along **Predicted Churn Probability** (`High >= 0.60`, `Medium 0.35–0.5999`, `Low < 0.35`) and **Historical Value Tier** (using canonical revenue threshold **\$13,196** for High Value and **\$5,610** median cutoff):
- **Priority 1 (Critical Intervention — High Risk & High Value):** **43** organizations (**\$893,289** historical paid revenue, **66.90%** average churn probability).
- **High-Risk Segment (`>= 60%`):** **449** organizations prioritized for structured retention workflows.

---

## 10. Customer Value & CLV Methodology

- **Strict Historical vs. Predictive Separation:** **Historical paid revenue (\$19,240,623) must not be presented as predicted CLV.** It measures audited historical payments prior to `2025-09-30`.
- **90-Day ML Revenue Model (`backend/data/clv/future_rev_90d_gbr.pkl`):** Leakage-safe `GradientBoostingRegressor` trained strictly on pre-snapshot (`<= 2025-09-30`) features (excluding `actual_churn` and `predicted_churn_probability`), generating 5-fold out-of-fold estimates (`OOF R² = 0.6441`, `OOF MAE = $1,004.45`) against observed post-snapshot Q4 revenue (`$3,792,924` across `1,040` paying orgs).
- **12-Month Expected CLV (`projected_clv_12m_scenario`):** Computed deterministically via 4-quarter retention survival adjustment (`Est_90d_Future_Rev * sum_{q=0..3}(1 - p_churn)^q`). **The 12-month CLV result is a scenario projection, not a supervised multiyear prediction**, because longitudinal invoices end at `2025-12-31`.

---

## 11. Installation & Setup

```bash
# 1. Backend Python 3.13 virtual environment
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
# Optional test dependencies:
pip install -r backend/requirements-dev.txt

# 2. Frontend dependencies
cd frontend
npm install
cd ..

# 3. Environment template (customize with your own non-default secrets in production)
cp .env.example .env
```

---

## 12. Local Development Instructions

```bash
# Terminal 1 — FastAPI Backend (development mode with auto-reload & /docs)
.venv\Scripts\python.exe backend/run.py
# Backend listens on http://127.0.0.1:8000 (/docs and /api/health enabled)

# Terminal 2 — React Vite Dev Server (proxies /api -> http://127.0.0.1:8000)
cd frontend
npm run dev
# Frontend opens at http://localhost:5173
```

Local development seed accounts (dev mode only, never active when `APP_ENV=production`):
- Admin: `admin` / `RetentionAdmin2026!`
- Retention Manager: `retention.manager` / `RetentionMgr2026!`

---

## 13. Docker Deployment Instructions

`backend/Dockerfile` and `docker-compose.yml` package the production ASGI runtime (`backend/run_prod.py`, `--workers 1`, non-root `appuser`, persistent `retentionpilot_data:/data` DuckDB volume):

```bash
export RETENTIONPILOT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export BOOTSTRAP_ADMIN_PASSWORD="YourStrongInitialAdminPassword123!"
export CORS_ALLOW_ORIGINS=""   # empty when frontend + /api share same origin behind Nginx/Caddy

docker compose up -d --build
```

See [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) for reverse-proxy HTTPS (`Nginx` / `Caddy`) templates and frontend static build (`npm run build`) instructions. *(Note: Docker CLI is not installed in the local authoring environment; `backend/Dockerfile` and `docker-compose.yml` were verified statically alongside direct live `backend/run_prod.py` execution.)*

---

## 14. Authentication & Roles

- **Authentication:** HS256 JWT tokens (`POST /api/auth/login`), adaptive `bcrypt` password hashing, IP sliding-window rate limiting (`10 req / 60s` returning `HTTP 429`), and per-user `token_version` server-side invalidation on password reset/change, role updates, and deactivation.
- **Role-Based Access Control (RBAC):**
  - `admin`: Full access across all analytical, import, prediction, action, CLV, report, user-management, settings, and security audit endpoints.
  - `retention_manager`: Full analytical, import, prediction, retention workflow, CLV, report, and self-profile access; denied user directory CRUD (`403`), settings mutation (`403`), and security audit logs (`403`).

---

## 15. Testing Instructions

```bash
# Backend full regression & security suite (66 tests across 15 modules)
.venv\Scripts\python.exe -m pytest backend/test_phase1.py backend/test_churn.py backend/test_risk.py backend/test_model.py backend/test_auth.py backend/test_customers.py backend/test_imports.py backend/test_predictions.py backend/test_actions.py backend/test_value.py backend/test_reports.py backend/test_admin_settings.py backend/test_security_phase9a.py backend/test_security_phase9b.py backend/test_phase9c.py -v

# Frontend lint & production bundle build
cd frontend
npm run lint
npm run build
```

See [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) for full command coverage.

---

## 16. Application Screenshots

Genuine screenshots of all 12 application views are cataloged under [`docs/screenshots/`](docs/screenshots/):

| View | Preview | View | Preview |
| :--- | :--- | :--- | :--- |
| **Login** | ![Login](docs/screenshots/01_login.png) | **Risk & Retention** | ![Risk](docs/screenshots/07_risk_and_retention.png) |
| **Executive Overview** | ![Overview](docs/screenshots/02_executive_overview.png) | **Retention Action Center** | ![Actions](docs/screenshots/08_retention_action_center.png) |
| **Customer Management** | ![Customers](docs/screenshots/03_customer_management.png) | **Customer Value & CLV** | ![Value](docs/screenshots/09_customer_value_clv.png) |
| **Data Import** | ![Import](docs/screenshots/04_data_import.png) | **Model Performance & XAI** | ![Model](docs/screenshots/10_model_performance_xai.png) |
| **Churn Prediction Center** | ![Predict](docs/screenshots/05_churn_prediction_center.png) | **Reports & Analytics** | ![Reports](docs/screenshots/11_reports_and_analytics.png) |
| **Churn Analysis** | ![Churn](docs/screenshots/06_churn_analysis.png) | **Settings & Users** | ![Settings](docs/screenshots/12_settings_and_users.png) |

---

## 17. Limitations & Future Enhancements

- **Single-Node Operational DuckDB:** Operational write tables permit one Uvicorn worker (`workers=1`). Horizontal multi-replica scaling requires migrating operational tables to managed PostgreSQL.
- **`localStorage` JWT Storage (`rp_token`):** Intentionally preserved to avoid breaking existing client flows; multi-tenant internet deployments should migrate to `HttpOnly; Secure; SameSite=Lax` cookies with CSRF protection.
- **Longitudinal CLV Window:** Observed billing invoices span through `2025-12-31`; 12-month CLV remains a survival-adjusted scenario until 12–36 months of longitudinal renewal invoices are collected.

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for the complete operational and methodological scope.

---

## Supporting Technical Documentation

- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [Security Overview](docs/SECURITY_OVERVIEW.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Testing Guide](docs/TESTING_GUIDE.md)
- [Known Limitations](docs/KNOWN_LIMITATIONS.md)
