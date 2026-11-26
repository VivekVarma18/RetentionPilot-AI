# RetentionPilot AI — Final Project Submission & Deployment Checklist

Use this checklist to prepare RetentionPilot AI for both **B.Tech Final-Year Academic Submission / Demo** and **Hardened Deployment**.

---

## 1. Documentation Deliverables

- [x] **Phase 1–5 Individual Reports**: Archived in Antigravity conversation artifacts (`phase2`..`phase5` reports).
- [x] **Phase 6–8 Consolidated Report**: Generated (`phase6_8_completion_report.md` in artifact directory).
- [x] **Deployment Readiness Audit & Env Guide**: Present at repo root (`FINAL_DEPLOYMENT_READINESS_REPORT.md`, `DEPLOYMENT_ENVIRONMENT_VARIABLES.md`).
- [ ] **Root `README.md`**: Create concise project overview covering architecture, dataset stats (`1,918` accounts), CLV methodology (`90d GBR + 12M survival`), local setup commands, test commands, and security notes *(missing from repo root)*.
- [ ] **`.env.example`**: Add sanitized environment variable template at repo root / `backend/` *(missing)*.
- [ ] **Final Project Report / IEEE Paper Alignment**: Ensure figures (`62.34%` recall, `0.6988` ROC-AUC, `0.5779` CLV 90d holdout `R²`, `1,918` cohort, `$19,240,623` revenue) match [Customer_Churn_CLV_SaaS_Project_Review_Document.docx](file:///C:/Users/Vivek/Documents/Final_Year_Project/Customer_Churn_CLV_SaaS_Project_Review_Document.docx).

---

## 2. Diagrams & Visual Architecture Assets

- [ ] **System Architecture Diagram**: Export clean diagram showing `React 19 SPA -> FastAPI (Auth/RBAC + Routers) -> Read-Only Analytics (customer_prioritization.csv, gradient_boosting_initial.pkl) + Isolated Operational DuckDB (imports.duckdb)` *(not yet saved as standalone PNG/SVG in repo)*.
- [ ] **Operational Database ER Diagram**: Diagram showing `staged_validations`, `import_batches`, `imported_customers`, `prediction_runs`, `prediction_results`, `retention_tasks`, `customer_interactions`, `app_users`, `app_settings`, `security_audit_logs` *(text schema exists; visual ER diagram recommended for thesis appendix)*.
- [ ] **ML & CLV Dual-Pipeline Flowchart**: Diagram contrasting pre-snapshot `gradient_boosting_initial.pkl` churn classifier (read-only) vs. leakage-safe 90d CLV `future_rev_90d_gbr.pkl` + 12M survival scenario *(recommended for viva defense)*.
- [x] **SHAP Explainability Assets**: Verified present in `customer_churn_clv/shap_feature_importance.png` and `shap_summary.png`.
- [x] **Power BI Comparison Assets**: Original & Redesigned `.pbix` dashboards present at repo root.

---

## 3. UI Screenshots & Demonstration Materials

- [x] **All Phase 1–8 Screenshots Captured & Inspected** (currently saved under artifact directory `phase6_screenshots/`, `phase7_screenshots/`, `phase8_screenshots/`, and `page4_review_screenshots/`).
- [ ] **Repository Screenshot Gallery**: Copy key clean screenshots (Phases 1–8 desktop + mobile + PDF preview) into `docs/screenshots/` for offline thesis & GitHub browsing.
- [ ] **Sample CSV Import Demo File**: Prepare a sanitized 10–25 row sample CSV (`docs/sample_import_cohort.csv`) compatible with the 25 churn + 2 CLV features for live viva/jury upload demo.
- [ ] **5-Minute Live Demo Script & Video Backup**: Prepare walk-through covering Login -> Executive Overview -> Customer Management -> CSV Import -> Churn Prediction -> Retention Action Center -> Customer Value & CLV -> Reports PDF Export -> User Management & Audit Log.

---

## 4. Pre-Deployment Security & Packaging Tasks (Pending Approval)

- [ ] **AUD-01**: Lock down `/static` so raw datasets, parquets, DuckDBs, and `.pkl` artifacts cannot be fetched without auth.
- [ ] **AUD-02**: Enforce production `RETENTIONPILOT_SECRET_KEY` and remove fixed default demo credential fallback in production mode.
- [ ] **AUD-03**: Add JWT / RBAC dependencies to Phase 1 endpoints (`/api/overview/*`, `/api/churn/*`, `/api/risk/*`, `/api/model/*`).
- [ ] **AUD-04**: Wire `VITE_API_BASE_URL` in `frontend/src/services/api.js` and `ModelPerformance.jsx`.
- [ ] **AUD-05**: Restrict `CORSMiddleware` `allow_origins` via env var (remove `"*"`).
- [ ] **AUD-06**: Add `matplotlib`, `pillow`, and `bcrypt` explicitly to `backend/requirements.txt`.
- [ ] **AUD-07 & AUD-08**: Add `Dockerfile` / `docker-compose.yml` + Nginx reverse proxy config (`--workers 1`, persistent volume mount for `backend/data`, `/docs` disabled in prod).
- [ ] **Clean Temporary Test Artifacts**: Remove any temporary screenshot `backend/data/imports.duckdb*` and unused root `scratch/` logs before final archive/tag.

---

## 5. Final Verification Sign-Off (Latest Audit Snapshot)

| Check | Status | Verified Result |
| :--- | :---: | :--- |
| Backend Regression Suite (`12` test modules) | **PASS** | `53 passed, 0 failed` (`64.01s`) |
| Frontend Production Build (`vite build`) | **PASS** | `2,459` modules transformed, `0` errors (`1.25s`) |
| Frontend Linter (`oxlint`) | **WARN** | `0` errors, `48` non-blocking warnings |
| Runtime Console / Network Probe (`12` tabs) | **PASS** | `0` JS errors, `0` HTTP `>=400` responses |
| Active Churn Model Integrity | **PASS** | `SHA-256: F7CCB9D37564D92483E138D4D352C976AF125DFD02697224B23F6B6E2E619F30` |
| Canonical Cohort Row Count | **PASS** | `1,918` organizations (`customer_prioritization.csv`) |
| Public Cloud Deployment Approval | **BLOCKED** | Awaiting remediation of `AUD-01`..`AUD-09` |
