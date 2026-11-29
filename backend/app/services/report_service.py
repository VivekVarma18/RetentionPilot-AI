"""
Business logic and PDF/CSV export engine for RetentionPilot AI Phase 7: Reports & Analytics.
Reuses canonical Overview, Churn, Risk, Model, Value, Import, and Action services directly
without fabricating operational metrics or mixing baseline/imported cohorts invisibly.
"""
from __future__ import annotations

import csv
import io
import json
import textwrap
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch
import pandas as pd
from fastapi import HTTPException, status

from app.clv_engine import classify_value_tier_canonical
from app.database import get_db
from app.import_storage import get_import_storage
from app.schemas.reports import GenericReportResponse, ReportExportRequest, ReportMetaInfo
from app.services.churn_service import ChurnService

OPEN_STATUSES = {"Pending", "In Progress", "Contacted"}
from app.services.model_service import ModelService
from app.services.overview_service import OverviewService
from app.services.risk_service import RiskService
from app.services.value_service import ValueService
from app.users import get_user


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _clean_opt(val: Optional[str]) -> Optional[str]:
    if not val or val.strip().lower() in ("all", "", "none", "null"):
        return None
    return val.strip()


def _normalize_risk_tier(val: Optional[str]) -> Optional[str]:
    """Normalize prediction_results ('High Risk') and baseline ('High') labels to 'High' | 'Medium' | 'Low'."""
    if not val:
        return None
    s = str(val).strip().lower()
    if s in ("high", "high risk"):
        return "High"
    if s in ("medium", "medium risk"):
        return "Medium"
    if s in ("low", "low risk"):
        return "Low"
    return str(val).strip()


def _sanitize_csv(val: Any) -> Any:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{val}"
    return val


def _validate_date_str(val: Optional[str], field_name: str) -> Optional[str]:
    cleaned = _clean_opt(val)
    if not cleaned:
        return None
    try:
        datetime.strptime(cleaned[:10], "%Y-%m-%d")
        return cleaned[:10]
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name} format '{cleaned}'. Expected YYYY-MM-DD.",
        ) from exc


class ReportService:
    @staticmethod
    def _get_filter_catalog() -> Dict[str, Any]:
        opts = OverviewService.get_filter_options()
        storage = get_import_storage()
        con = storage.connect()
        try:
            batches = con.execute(
                """
                SELECT batch_id, filename, imported_rows, uploaded_at
                FROM import_batches
                ORDER BY uploaded_at DESC
                """
            ).fetchall()
            runs = con.execute(
                """
                SELECT run_id, batch_id, executed_at, success_count
                FROM prediction_runs
                WHERE COALESCE(source_type, 'imported') = 'imported'
                ORDER BY executed_at DESC
                """
            ).fetchall()
        finally:
            con.close()

        return {
            "industries": opts.industries,
            "plan_tiers": opts.plan_tiers,
            "risk_categories": ["High", "Medium", "Low"],
            "value_tiers": ["High", "Medium", "Low"],
            "task_statuses": ["Pending", "In Progress", "Contacted", "Resolved", "Unsuccessful"],
            "batches": [
                {"batch_id": b[0], "filename": b[1], "imported_rows": int(b[2]), "uploaded_at": str(b[3])[:16]}
                for b in batches
            ],
            "prediction_runs": [
                {"run_id": r[0], "batch_id": r[1], "executed_at": str(r[2])[:16], "success_count": int(r[3])}
                for r in runs
            ],
        }

    @staticmethod
    def _retention_counts(date_from: Optional[str] = None, date_to: Optional[str] = None, task_status: Optional[str] = None) -> Dict[str, Any]:
        storage = get_import_storage()
        con = storage.connect()
        try:
            where_clauses: List[str] = []
            params: List[Any] = []
            if date_from:
                where_clauses.append("CAST(created_at AS DATE) >= CAST(? AS DATE)")
                params.append(date_from)
            if date_to:
                where_clauses.append("CAST(created_at AS DATE) <= CAST(? AS DATE)")
                params.append(date_to)
            if task_status:
                where_clauses.append("status = ?")
                params.append(task_status)

            where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            tasks = con.execute(
                f"""
                SELECT
                    task_id, source_type, organization_id, batch_id, prediction_run_id,
                    title, task_type, priority, status, assigned_to, due_date, outcome,
                    created_at, updated_at, completed_at
                FROM retention_tasks
                {where_sql}
                ORDER BY due_date ASC, created_at DESC
                """,
                params,
            ).fetchall()

            inter_clauses: List[str] = []
            inter_params: List[Any] = []
            if date_from:
                inter_clauses.append("CAST(i.interaction_date AS DATE) >= CAST(? AS DATE)")
                inter_params.append(date_from)
            if date_to:
                inter_clauses.append("CAST(i.interaction_date AS DATE) <= CAST(? AS DATE)")
                inter_params.append(date_to)
            inter_sql = f"WHERE {' AND '.join(inter_clauses)}" if inter_clauses else ""
            interactions_total = int(
                con.execute(f"SELECT COUNT(*) FROM customer_interactions i {inter_sql}", inter_params).fetchone()[0]
            )
            recent_interactions = con.execute(
                f"""
                SELECT i.interaction_id, i.task_id, i.interaction_type, i.interaction_date, i.notes, i.created_by
                FROM customer_interactions i
                {inter_sql}
                ORDER BY i.interaction_date DESC
                LIMIT 15
                """,
                inter_params,
            ).fetchall()
        finally:
            con.close()

        today = datetime.now(timezone.utc).date()
        status_counts = {"Pending": 0, "In Progress": 0, "Contacted": 0, "Resolved": 0, "Unsuccessful": 0}
        priority_counts = {"High": 0, "Medium": 0, "Low": 0}
        assignee_map: Dict[str, Dict[str, Any]] = {}
        overdue = 0
        task_rows: List[Dict[str, Any]] = []

        for r in tasks:
            (
                t_id, s_type, org_id, b_id, r_id, title, t_type, prio, st,
                assigned_to, due_dt, outcome, created_at, updated_at, completed_at
            ) = r
            is_overdue = st in OPEN_STATUSES and due_dt < today
            if is_overdue:
                overdue += 1
            if st in status_counts:
                status_counts[st] += 1
            if prio in priority_counts:
                priority_counts[prio] += 1

            u = get_user(assigned_to)
            assignee_name = u.display_name if u else assigned_to
            bucket = assignee_map.setdefault(
                assignee_name,
                {"assignee": assignee_name, "total": 0, "open": 0, "resolved": 0, "unsuccessful": 0, "overdue": 0},
            )
            bucket["total"] += 1
            if st in OPEN_STATUSES:
                bucket["open"] += 1
            elif st == "Resolved":
                bucket["resolved"] += 1
            elif st == "Unsuccessful":
                bucket["unsuccessful"] += 1
            if is_overdue:
                bucket["overdue"] += 1

            task_rows.append(
                {
                    "task_id": t_id,
                    "source_type": s_type,
                    "organization_id": int(org_id),
                    "title": title,
                    "task_type": t_type,
                    "priority": prio,
                    "status": st,
                    "assignee": assignee_name,
                    "due_date": str(due_dt),
                    "overdue": "Yes" if is_overdue else "No",
                    "outcome": outcome or "—",
                    "created_at": str(created_at)[:16],
                }
            )

        return {
            "total": len(tasks),
            "open": status_counts["Pending"] + status_counts["In Progress"] + status_counts["Contacted"],
            "overdue": overdue,
            "resolved": status_counts["Resolved"],
            "unsuccessful": status_counts["Unsuccessful"],
            "interactions_total": interactions_total,
            "by_status": [{"label": k, "value": v} for k, v in status_counts.items()],
            "by_priority": [{"label": k, "value": v} for k, v in priority_counts.items()],
            "by_assignee": sorted(assignee_map.values(), key=lambda x: x["total"], reverse=True),
            "rows": task_rows,
            "recent_interactions": [
                {
                    "interaction_id": x[0],
                    "task_id": x[1],
                    "interaction_type": x[2],
                    "interaction_date": str(x[3])[:16],
                    "notes": x[4],
                    "created_by": x[5],
                }
                for x in recent_interactions
            ],
        }

    # ── 1. Executive Summary Report ───────────────────────────────────────────
    @classmethod
    def get_overview_report(
        cls,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> GenericReportResponse:
        ind = _clean_opt(industry)
        plan = _clean_opt(plan_tier)
        risk = _clean_opt(risk_category)
        val = _clean_opt(value_tier)
        d_from = _validate_date_str(date_from, "date_from")
        d_to = _validate_date_str(date_to, "date_to")

        exec_ov = OverviewService.get_executive_overview(ind, plan, risk, val)
        val_ov = ValueService.get_overview("baseline", None, ind, plan, risk, val)
        ret = cls._retention_counts(d_from, d_to, None)

        period_str = f"Snapshot: 2025-09-30 (Ops window: {d_from or 'All'} to {d_to or 'Present'})"
        kpis = [
            {"label": "Total Customers", "value": f"{exec_ov.kpis.total_customers:,}", "sub": "Canonical Baseline Cohort"},
            {"label": "Observed Churn Rate", "value": exec_ov.kpis.observed_churn_pct, "sub": f"{exec_ov.kpis.churned_customers} churned / {exec_ov.kpis.retained_customers} retained"},
            {"label": "Avg Predicted Churn Prob", "value": exec_ov.kpis.average_churn_probability_pct, "sub": "Gradient Boosting estimate (non-causal)"},
            {"label": "Historical Paid Revenue", "value": val_ov.kpis.total_historical_revenue_formatted, "sub": "Verified past collections (<= 30-Sep-2025)"},
            {"label": "Est. 90d Future CLV (ML)", "value": val_ov.kpis.total_estimated_clv_90d_formatted or "N/A", "sub": f"Avg {val_ov.kpis.avg_estimated_clv_90d_formatted or '—'} (Leakage-safe OOF)"},
            {"label": "Retention Tasks (Open / Overdue / Resolved)", "value": f"{ret['total']} ({ret['overdue']} overdue)", "sub": f"{ret['resolved']} resolved · {ret['unsuccessful']} unsuccessful"},
        ]

        cols = [
            {"key": "organization_id", "label": "Org ID"},
            {"key": "industry", "label": "Industry"},
            {"key": "plan_tier", "label": "Plan"},
            {"key": "risk_category", "label": "Risk"},
            {"key": "value_tier", "label": "Value Tier"},
            {"key": "predicted_churn_probability", "label": "Churn Prob"},
            {"key": "historical_paid_revenue", "label": "Historical Revenue ($)"},
        ]
        rows = [
            {
                "organization_id": c.organization_id,
                "industry": c.industry,
                "plan_tier": c.plan_tier,
                "risk_category": "High",
                "value_tier": "High",
                "predicted_churn_probability": c.churn_probability_pct,
                "historical_paid_revenue": round(c.historical_paid_revenue, 2),
            }
            for c in exec_ov.top_priority1_customers
        ]

        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="overview",
                report_title="Executive Summary Report",
                source_label="Canonical Baseline Cohort (1,918 Accounts) + Live Operational Tasks",
                reporting_period=period_str,
                generated_at=_now_iso(),
                applied_filters={
                    "industry": ind,
                    "plan_tier": plan,
                    "risk_category": risk,
                    "value_tier": val,
                    "date_from": d_from,
                    "date_to": d_to,
                },
                methodology_note=(
                    "Observed churn reflects verified 2025-09-30 snapshot outcomes; predicted churn probability reflects "
                    "statistical model risk. Historical Paid Revenue is distinct from 90-day ML Future Revenue estimates."
                ),
            ),
            kpis=kpis,
            charts={
                "risk_distribution": [s.model_dump() for s in exec_ov.risk_distribution],
                "value_segments": [s.model_dump() for s in val_ov.revenue_by_segment],
                "priority_groups": [s.model_dump() for s in exec_ov.priority_groups],
                "retention_summary": ret["by_status"],
            },
            table_columns=cols,
            table_rows=rows,
            filter_options=cls._get_filter_catalog(),
            insights=[
                exec_ov.insights.recommendation,
                f"High Value accounts ({val_ov.kpis.high_value_customers}) contribute ${sum(s.historical_revenue for s in val_ov.revenue_by_segment if s.value_tier == 'High'):,.0f} in verified historical revenue.",
                f"Operational Action Center holds {ret['total']} logged tasks ({ret['overdue']} overdue, {ret['resolved']} successfully resolved).",
            ],
            is_empty=exec_ov.kpis.total_customers == 0,
        )

    # ── 2. Customer Churn Report ──────────────────────────────────────────────
    @classmethod
    def get_churn_report(
        cls,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
    ) -> GenericReportResponse:
        ind = _clean_opt(industry)
        plan = _clean_opt(plan_tier)
        risk = _clean_opt(risk_category)

        ch = ChurnService.get_churn_analysis(ind, plan, None, risk)
        mod = ModelService.get_model_performance()

        kpis = [
            {"label": "Evaluated Accounts", "value": f"{ch.kpis.total_customers:,}", "sub": "Canonical baseline cohort"},
            {"label": "Observed Churned", "value": f"{ch.kpis.churned_customers:,}", "sub": f"Observed rate: {ch.kpis.observed_churn_pct}"},
            {"label": "Observed Retained", "value": f"{ch.kpis.retained_customers:,}", "sub": "Retained through snapshot"},
            {"label": "Average Tenure", "value": ch.kpis.average_customer_tenure_formatted, "sub": "Mean lifecycle age"},
        ]

        cols = [
            {"key": "segment_type", "label": "Dimension"},
            {"key": "label", "label": "Segment"},
            {"key": "total", "label": "Accounts"},
            {"key": "churned", "label": "Churned"},
            {"key": "retained", "label": "Retained"},
            {"key": "churn_rate", "label": "Observed Churn Rate"},
        ]
        rows: List[Dict[str, Any]] = []
        for item in ch.by_industry:
            rows.append({"segment_type": "Industry", "label": item.category, "total": item.total, "churned": item.churned, "retained": item.retained, "churn_rate": f"{item.churn_rate_pct:.2f}%"})
        for item in ch.by_plan_tier:
            rows.append({"segment_type": "Plan Tier", "label": item.category, "total": item.total, "churned": item.churned, "retained": item.retained, "churn_rate": f"{item.churn_rate_pct:.2f}%"})
        for item in ch.by_engagement:
            rows.append({"segment_type": "Engagement", "label": item.category, "total": item.total, "churned": item.churned, "retained": item.retained, "churn_rate": f"{item.churn_rate_pct:.2f}%"})

        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="churn",
                report_title="Customer Churn Report",
                source_label="Canonical Baseline Cohort (Actual Observed Churn Outcomes)",
                reporting_period="Snapshot: 2025-09-30",
                generated_at=_now_iso(),
                applied_filters={"industry": ind, "plan_tier": plan, "risk_category": risk},
                methodology_note=(
                    "Feature importances and SHAP associations summarize predictive statistical patterns in historical observations; "
                    "they indicate statistical association and do not constitute proof of causal mechanisms."
                ),
            ),
            kpis=kpis,
            charts={
                "by_industry": [b.model_dump() for b in ch.by_industry],
                "by_plan_tier": [b.model_dump() for b in ch.by_plan_tier],
                "by_engagement": [b.model_dump() for b in ch.by_engagement],
                "by_subscription_age": [b.model_dump() for b in ch.by_subscription_age],
                "top_model_features": [
                    {"feature": f.display_name, "importance_pct": round(f.importance * 100, 2), "direction": f.direction_of_impact}
                    for f in mod.top_features[:8]
                ],
            },
            table_columns=cols,
            table_rows=rows,
            filter_options=cls._get_filter_catalog(),
            insights=ch.insights.key_findings,
            is_empty=ch.kpis.total_customers == 0,
        )

    # ── 3. Customer Risk Report ───────────────────────────────────────────────
    @classmethod
    def get_risk_report(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        prediction_run_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
    ) -> GenericReportResponse:
        src = (source_type or "baseline").strip().lower()
        b_id = _clean_opt(batch_id)
        r_id = _clean_opt(prediction_run_id)
        ind = _clean_opt(industry)
        plan = _clean_opt(plan_tier)
        risk = _clean_opt(risk_category)
        val = _clean_opt(value_tier)

        if src == "baseline":
            rk = RiskService.get_customer_risk_summary(ind, plan, risk, val, None)
            df = get_db().get_cohort().copy()
            if ind:
                df = df[df["industry"].str.lower() == ind.lower()]
            if plan:
                df = df[df["plan_tier"].str.lower() == plan.lower()]
            if risk:
                df = df[df["risk_category"].str.lower() == risk.lower()]
            if val:
                df = df[df["value_tier"].str.lower() == val.lower()]

            bins = [("0-20%", 0.0, 0.2), ("20-30%", 0.2, 0.3), ("30-60%", 0.3, 0.6), ("60-80%", 0.6, 0.8), ("80-100%", 0.8, 1.01)]
            hist = [
                {
                    "bucket": lbl,
                    "count": int(((df["predicted_churn_probability"] >= lo) & (df["predicted_churn_probability"] < hi)).sum()),
                }
                for lbl, lo, hi in bins
            ]
            kpis = [
                {"label": "Scored Accounts", "value": f"{rk.kpis.total_customers:,}", "sub": "Canonical cohort"},
                {"label": "High Risk (>=60%)", "value": f"{rk.kpis.high_risk_customers:,}", "sub": rk.kpis.high_risk_pct},
                {"label": "Medium Risk (30-60%)", "value": f"{rk.kpis.medium_risk_customers:,}", "sub": rk.kpis.medium_risk_pct},
                {"label": "Low Risk (<30%)", "value": f"{rk.kpis.low_risk_customers:,}", "sub": rk.kpis.low_risk_pct},
                {"label": "High-Value, High-Risk (P1)", "value": f"{rk.kpis.priority1_customers:,}", "sub": "Immediate retention priority"},
                {"label": "Avg Churn Probability", "value": rk.kpis.average_churn_probability_pct, "sub": "Model-estimated risk"},
            ]
            cols = [
                {"key": "organization_id", "label": "Org ID"},
                {"key": "industry", "label": "Industry"},
                {"key": "plan_tier", "label": "Plan"},
                {"key": "predicted_churn_probability", "label": "Churn Prob"},
                {"key": "risk_category", "label": "Risk Tier"},
                {"key": "value_tier", "label": "Value Tier"},
                {"key": "historical_paid_revenue", "label": "Historical Rev ($)"},
                {"key": "priority_group", "label": "Priority"},
            ]
            sorted_df = df.sort_values(
                ["predicted_churn_probability", "historical_paid_revenue"],
                ascending=[False, False],
            )
            rows = [
                {
                    "organization_id": int(r["organization_id"]),
                    "industry": str(r["industry"]).title(),
                    "plan_tier": str(r["plan_tier"]).title(),
                    "predicted_churn_probability": f"{float(r['predicted_churn_probability']) * 100:.2f}%",
                    "risk_category": str(r["risk_category"]),
                    "value_tier": str(r["value_tier"]),
                    "historical_paid_revenue": round(float(r["historical_paid_revenue"]), 2),
                    "priority_group": str(r["priority_group"]),
                }
                for _, r in sorted_df.iterrows()
            ]
            return GenericReportResponse(
                meta=ReportMetaInfo(
                    report_type="risk",
                    report_title="Customer Risk Report",
                    source_label="Canonical Baseline Cohort",
                    reporting_period="Snapshot: 2025-09-30",
                    generated_at=_now_iso(),
                    applied_filters={"source_type": "baseline", "industry": ind, "plan_tier": plan, "risk_category": risk, "value_tier": val},
                    methodology_note=rk.methodology.prediction_vs_outcome,
                ),
                kpis=kpis,
                charts={
                    "risk_distribution": [d.model_dump() for d in rk.risk_distribution],
                    "probability_histogram": hist,
                },
                table_columns=cols,
                table_rows=rows,
                filter_options=cls._get_filter_catalog(),
                insights=[
                    f"High-Risk accounts: {rk.kpis.high_risk_customers} ({rk.kpis.high_risk_pct}); Priority 1 (High Value + High Risk): {rk.kpis.priority1_customers}.",
                    "Threshold rules preserved: High Risk >= 60%, Medium 30%–60%, Low < 30%.",
                ],
                is_empty=rk.kpis.total_customers == 0,
            )

        # Imported prediction runs (strictly separated from baseline and canonical prediction runs)
        storage = get_import_storage()
        con = storage.connect()
        try:
            clauses = ["COALESCE(pr.source_type, 'imported') = 'imported'"]
            params: List[Any] = []
            if r_id:
                clauses.append("pr.run_id = ?")
                params.append(r_id)
            elif b_id:
                clauses.append("pr.batch_id = ?")
                params.append(b_id)
            if ind:
                clauses.append("LOWER(pr.industry) = LOWER(?)")
                params.append(ind)
            if plan:
                clauses.append("LOWER(pr.plan_tier) = LOWER(?)")
                params.append(plan)
            if risk:
                norm_r = _normalize_risk_tier(risk) or risk
                clauses.append("REPLACE(LOWER(TRIM(pr.risk_category)), ' risk', '') = LOWER(?)")
                params.append(norm_r)

            raw_rows = con.execute(
                f"""
                SELECT pr.run_id, pr.batch_id, pr.organization_id, pr.industry, pr.plan_tier,
                       pr.predicted_churn_probability, pr.risk_category, pr.historical_paid_revenue, pr.predicted_at
                FROM prediction_results pr
                WHERE {' AND '.join(clauses)}
                ORDER BY pr.predicted_churn_probability DESC, pr.organization_id ASC
                """,
                params,
            ).fetchall()
        finally:
            con.close()

        filtered = []
        for x in raw_rows:
            vt = classify_value_tier_canonical(x[7]) or "Unavailable"
            if val and vt.lower() != val.lower():
                continue
            rc_norm = _normalize_risk_tier(x[6]) or str(x[6])
            filtered.append((x[0], x[1], x[2], x[3], x[4], x[5], rc_norm, x[7], x[8], vt))

        total = len(filtered)
        hr = sum(1 for x in filtered if x[6] == "High")
        mr = sum(1 for x in filtered if x[6] == "Medium")
        lr = sum(1 for x in filtered if x[6] == "Low")
        p1 = sum(1 for x in filtered if x[6] == "High" and x[9] == "High")
        avg_p = (sum(x[5] for x in filtered) / total * 100.0) if total else 0.0

        kpis = [
            {"label": "Scored Imported Accounts", "value": f"{total:,}", "sub": f"Run/Batch isolated ({r_id or b_id or 'All runs'})"},
            {"label": "High Risk (>=60%)", "value": f"{hr:,}", "sub": f"{(hr/total*100):.1f}%" if total else "0.0%"},
            {"label": "Medium Risk (30-60%)", "value": f"{mr:,}", "sub": f"{(mr/total*100):.1f}%" if total else "0.0%"},
            {"label": "Low Risk (<30%)", "value": f"{lr:,}", "sub": f"{(lr/total*100):.1f}%" if total else "0.0%"},
            {"label": "High-Value, High-Risk (P1)", "value": f"{p1:,}", "sub": "Canonical >=$13,196 cutoff"},
            {"label": "Avg Churn Probability", "value": f"{avg_p:.2f}%", "sub": "gradient_boosting_initial.pkl inference"},
        ]
        cols = [
            {"key": "organization_id", "label": "Org ID"},
            {"key": "batch_id", "label": "Batch ID"},
            {"key": "industry", "label": "Industry"},
            {"key": "plan_tier", "label": "Plan"},
            {"key": "predicted_churn_probability", "label": "Churn Prob"},
            {"key": "risk_category", "label": "Risk Tier"},
            {"key": "value_tier", "label": "Value Tier"},
            {"key": "historical_paid_revenue", "label": "Historical Rev ($)"},
        ]
        rows = [
            {
                "organization_id": int(x[2]),
                "batch_id": x[1],
                "industry": x[3] or "—",
                "plan_tier": x[4] or "—",
                "predicted_churn_probability": f"{x[5]*100:.2f}%",
                "risk_category": x[6],
                "value_tier": x[9],
                "historical_paid_revenue": round(float(x[7]), 2) if x[7] is not None else None,
            }
            for x in filtered
        ]

        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="risk",
                report_title="Customer Risk Report (Imported Prediction Runs)",
                source_label=f"Imported Batch Predictions ({r_id or b_id or 'All Imported Runs'})",
                reporting_period="Imported Inference Runs",
                generated_at=_now_iso(),
                applied_filters={"source_type": "imported", "batch_id": b_id, "prediction_run_id": r_id, "industry": ind, "plan_tier": plan, "risk_category": risk, "value_tier": val},
                methodology_note="Predictions generated by gradient_boosting_initial.pkl over validated imported records; kept isolated from the 1,918 baseline cohort.",
            ),
            kpis=kpis,
            charts={
                "risk_distribution": [
                    {"name": "High Risk", "value": hr},
                    {"name": "Medium Risk", "value": mr},
                    {"name": "Low Risk", "value": lr},
                ],
                "probability_histogram": [
                    {"bucket": "0-30%", "count": lr},
                    {"bucket": "30-60%", "count": mr},
                    {"bucket": "60-100%", "count": hr},
                ],
            },
            table_columns=cols,
            table_rows=rows,
            filter_options=cls._get_filter_catalog(),
            insights=[f"{total} imported prediction record(s) found matching active filters." if total else "No imported prediction records match active filters."],
            is_empty=total == 0,
        )

    # ── 4. Customer Value Report ──────────────────────────────────────────────
    @classmethod
    def get_value_report(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
    ) -> GenericReportResponse:
        src = (source_type or "baseline").strip().lower()
        b_id = _clean_opt(batch_id)
        ind = _clean_opt(industry)
        plan = _clean_opt(plan_tier)
        risk = _clean_opt(risk_category)
        val = _clean_opt(value_tier)

        ov = ValueService.get_overview(src, b_id, ind, plan, risk, val)
        k = ov.kpis

        kpis = [
            {"label": "Total Historical Revenue", "value": k.total_historical_revenue_formatted, "sub": f"{k.total_customers:,} accounts"},
            {"label": "Avg Historical Revenue", "value": k.avg_historical_revenue_formatted, "sub": f"Median {k.median_historical_revenue_formatted}"},
            {"label": "High-Value Accounts (>= $13,196)", "value": f"{k.high_value_customers:,}", "sub": f"{k.high_value_high_risk_customers} High-Risk Priority 1"},
            {"label": "Est. 90d Future Revenue (ML)", "value": k.total_estimated_clv_90d_formatted or "Unavailable", "sub": f"Avg {k.avg_estimated_clv_90d_formatted or '—'}"},
            {"label": "12M Survival CLV Scenario", "value": k.total_projected_clv_12m_scenario_formatted or "Unavailable", "sub": "Non-ML survival scenario"},
        ]
        cols = [
            {"key": "industry", "label": "Industry"},
            {"key": "customer_count", "label": "Accounts"},
            {"key": "high_value_count", "label": "High-Value Orgs"},
            {"key": "historical_revenue", "label": "Historical Revenue ($)"},
            {"key": "avg_historical_revenue", "label": "Avg Historical ($)"},
            {"key": "estimated_clv_90d_total", "label": "Est. 90d CLV ($)"},
        ]
        rows = [item.model_dump() for item in ov.revenue_by_industry]

        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="value",
                report_title="Customer Value & CLV Report",
                source_label="Canonical Baseline Cohort" if src == "baseline" else f"Imported Batch ({b_id or 'All'})",
                reporting_period="Snapshot: 2025-09-30 (+ 90d Q4 validation)" if src == "baseline" else "Imported Cohort",
                generated_at=_now_iso(),
                applied_filters={"source_type": src, "batch_id": b_id, "industry": ind, "plan_tier": plan, "risk_category": risk, "value_tier": val},
                methodology_note=k.clv_availability_note,
            ),
            kpis=kpis,
            charts={
                "revenue_by_segment": [s.model_dump() for s in ov.revenue_by_segment],
                "revenue_by_industry": [i.model_dump() for i in ov.revenue_by_industry],
                "historical_vs_clv": [c.model_dump() for c in ov.historical_vs_clv_comparison],
            },
            table_columns=cols,
            table_rows=rows,
            filter_options=cls._get_filter_catalog(),
            insights=[
                f"Total verified historical paid revenue: {k.total_historical_revenue_formatted} (High Value cutoff $13,196).",
                k.clv_availability_note,
            ],
            is_empty=k.total_customers == 0,
        )

    # ── 5. Prediction Performance Report ──────────────────────────────────────
    @classmethod
    def get_model_report(cls) -> GenericReportResponse:
        m = ModelService.get_model_performance()
        kpis = [
            {"label": "Accuracy", "value": m.kpis.accuracy_pct, "sub": f"Holdout n={m.confusion_matrix.total_test_samples}"},
            {"label": "Precision (Churned)", "value": m.kpis.precision_pct, "sub": "Positive predictive value"},
            {"label": "Recall (Churned)", "value": m.kpis.recall_pct, "sub": "Balanced class weighting"},
            {"label": "F1-Score", "value": m.kpis.f1_score_pct, "sub": "Harmonic mean P/R"},
            {"label": "ROC-AUC", "value": m.kpis.roc_auc_pct, "sub": f"PR-AUC: {m.kpis.pr_auc_pct}"},
        ]
        cols = [
            {"key": "rank", "label": "Rank"},
            {"key": "display_name", "label": "Feature"},
            {"key": "category", "label": "Category"},
            {"key": "importance_pct", "label": "Importance"},
            {"key": "direction_of_impact", "label": "Observed Association (Non-Causal)"},
        ]
        rows = [
            {
                "rank": f.rank,
                "display_name": f.display_name,
                "category": f.category,
                "importance_pct": f.importance_pct,
                "direction_of_impact": f.direction_of_impact,
            }
            for f in m.top_features
        ]
        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="model",
                report_title="Prediction Performance & XAI Report",
                source_label=f"Evaluation Dataset: 20% Stratified Holdout (n={m.config.test_samples} of {m.config.total_samples} Canonical Accounts)",
                reporting_period="Baseline Evaluation Benchmark",
                generated_at=_now_iso(),
                applied_filters={},
                methodology_note=(
                    "Preserves original approved evaluation metrics of gradient_boosting_initial.pkl "
                    "(n_estimators=100, learning_rate=0.05, max_depth=2, random_state=42). "
                    "SHAP attributions reflect statistical feature association, not causality."
                ),
            ),
            kpis=kpis,
            charts={
                "confusion_matrix": m.confusion_matrix.model_dump(),
                "top_features": [{"feature": f.display_name, "importance_pct": round(f.importance * 100, 2)} for f in m.top_features[:10]],
                "shap_images": m.shap_images,
                "config": m.config.model_dump(),
            },
            table_columns=cols,
            table_rows=rows,
            filter_options=cls._get_filter_catalog(),
            insights=[
                f"Active churn classifier achieves {m.kpis.recall_pct} churn recall and {m.kpis.roc_auc_pct} ROC-AUC on held-out test accounts (n=384).",
                f"Confusion Matrix (n=384): TN={m.confusion_matrix.true_negative}, FP={m.confusion_matrix.false_positive}, FN={m.confusion_matrix.false_negative}, TP={m.confusion_matrix.true_positive}.",
            ],
            is_empty=False,
        )

    # ── 6. Retention Activity Report ──────────────────────────────────────────
    @classmethod
    def get_retention_report(
        cls,
        task_status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> GenericReportResponse:
        st = _clean_opt(task_status)
        d_from = _validate_date_str(date_from, "date_from")
        d_to = _validate_date_str(date_to, "date_to")

        ret = cls._retention_counts(d_from, d_to, st)
        total = ret["total"]
        closed = ret["resolved"] + ret["unsuccessful"]
        res_rate = f"{(ret['resolved'] / closed * 100):.1f}%" if closed > 0 else "N/A (0 closed)"

        kpis = [
            {"label": "Total Retention Tasks", "value": f"{total:,}", "sub": f"{ret['open']} active open"},
            {"label": "Overdue Tasks", "value": f"{ret['overdue']:,}", "sub": "Open past due date"},
            {"label": "Successfully Resolved", "value": f"{ret['resolved']:,}", "sub": f"Closure success: {res_rate}"},
            {"label": "Unsuccessful Outcomes", "value": f"{ret['unsuccessful']:,}", "sub": "Documented churn/declined"},
            {"label": "Logged Interactions", "value": f"{ret['interactions_total']:,}", "sub": "Calls, emails & meetings"},
        ]
        cols = [
            {"key": "task_id", "label": "Task ID"},
            {"key": "organization_id", "label": "Org ID"},
            {"key": "source_type", "label": "Source"},
            {"key": "title", "label": "Title"},
            {"key": "priority", "label": "Priority"},
            {"key": "status", "label": "Status"},
            {"key": "assignee", "label": "Assignee"},
            {"key": "due_date", "label": "Due Date"},
            {"key": "overdue", "label": "Overdue"},
            {"key": "outcome", "label": "Outcome"},
        ]

        insights = (
            ["No operational retention tasks exist for the selected window/status."]
            if total == 0
            else [
                f"{ret['resolved']} task(s) successfully resolved out of {closed} completed task(s).",
                f"{ret['overdue']} open task(s) are currently past due date and require immediate follow-up.",
            ]
        )

        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="retention",
                report_title="Retention Activity Report",
                source_label="Isolated Operational Storage (retention_tasks & customer_interactions)",
                reporting_period=f"{d_from or 'All dates'} to {d_to or 'Present'}",
                generated_at=_now_iso(),
                applied_filters={"task_status": st, "date_from": d_from, "date_to": d_to},
                methodology_note="All counts derive directly from live operational records; empty operational tables honestly report 0.",
            ),
            kpis=kpis,
            charts={
                "by_status": ret["by_status"],
                "by_priority": ret["by_priority"],
                "by_assignee": ret["by_assignee"],
                "recent_interactions": ret["recent_interactions"],
            },
            table_columns=cols,
            table_rows=ret["rows"],
            filter_options=cls._get_filter_catalog(),
            insights=insights,
            is_empty=total == 0,
        )

    # ── 7. Data Import Report ─────────────────────────────────────────────────
    @classmethod
    def get_imports_report(
        cls,
        batch_id: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> GenericReportResponse:
        b_id = _clean_opt(batch_id)
        d_from = _validate_date_str(date_from, "date_from")
        d_to = _validate_date_str(date_to, "date_to")

        storage = get_import_storage()
        con = storage.connect()
        try:
            clauses: List[str] = []
            params: List[Any] = []
            if b_id:
                clauses.append("b.batch_id = ?")
                params.append(b_id)
            if d_from:
                clauses.append("CAST(b.uploaded_at AS DATE) >= CAST(? AS DATE)")
                params.append(d_from)
            if d_to:
                clauses.append("CAST(b.uploaded_at AS DATE) <= CAST(? AS DATE)")
                params.append(d_to)
            where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

            batches = con.execute(
                f"""
                SELECT
                    b.batch_id, b.filename, b.uploaded_at, b.uploaded_by,
                    b.total_rows, b.valid_rows, b.imported_rows, b.invalid_rows, b.duplicate_rows,
                    b.model_ready, b.status,
                    COUNT(pr.run_id) AS run_count,
                    COALESCE(MAX(pr.high_risk_count), 0) AS latest_high_risk
                FROM import_batches b
                LEFT JOIN prediction_runs pr ON b.batch_id = pr.batch_id
                {where_sql}
                GROUP BY b.batch_id, b.filename, b.uploaded_at, b.uploaded_by,
                         b.total_rows, b.valid_rows, b.imported_rows, b.invalid_rows,
                         b.duplicate_rows, b.model_ready, b.status
                ORDER BY b.uploaded_at DESC
                """,
                params,
            ).fetchall()
        finally:
            con.close()

        tot_batches = len(batches)
        tot_imported = sum(int(x[6]) for x in batches)
        tot_valid = sum(int(x[5]) for x in batches)
        tot_invalid = sum(int(x[7]) for x in batches)
        ready_batches = sum(1 for x in batches if bool(x[9]))
        tot_runs = sum(int(x[11]) for x in batches)

        kpis = [
            {"label": "Total Import Batches", "value": f"{tot_batches:,}", "sub": f"{ready_batches} model-ready"},
            {"label": "Imported Customers", "value": f"{tot_imported:,}", "sub": f"{tot_valid:,} valid rows"},
            {"label": "Rejected / Invalid Rows", "value": f"{tot_invalid:,}", "sub": "Validation guardrails"},
            {"label": "Linked Prediction Runs", "value": f"{tot_runs:,}", "sub": "Churn inference executions"},
        ]
        cols = [
            {"key": "batch_id", "label": "Batch ID"},
            {"key": "filename", "label": "Filename"},
            {"key": "uploaded_at", "label": "Uploaded At"},
            {"key": "uploaded_by", "label": "Uploaded By"},
            {"key": "imported_rows", "label": "Imported"},
            {"key": "invalid_rows", "label": "Invalid"},
            {"key": "model_ready", "label": "Model Ready"},
            {"key": "run_count", "label": "Pred Runs"},
            {"key": "status", "label": "Status"},
        ]
        rows = [
            {
                "batch_id": b[0],
                "filename": b[1],
                "uploaded_at": str(b[2])[:16],
                "uploaded_by": b[3],
                "imported_rows": int(b[6]),
                "invalid_rows": int(b[7]),
                "model_ready": "Ready" if bool(b[9]) else "Incomplete",
                "run_count": int(b[11]),
                "status": b[10],
            }
            for b in batches
        ]

        return GenericReportResponse(
            meta=ReportMetaInfo(
                report_type="imports",
                report_title="Data Import & Pipeline Audit Report",
                source_label="Isolated Import Storage (import_batches & prediction_runs)",
                reporting_period=f"{d_from or 'All dates'} to {d_to or 'Present'}",
                generated_at=_now_iso(),
                applied_filters={"batch_id": b_id, "date_from": d_from, "date_to": d_to},
                methodology_note="Tracks staged/confirmed CSV imports strictly isolated from the canonical 1,918-account analytics dataset.",
            ),
            kpis=kpis,
            charts={
                "by_batch": [
                    {"batch_id": b[0], "imported": int(b[6]), "invalid": int(b[7]), "runs": int(b[11])}
                    for b in batches[:10]
                ],
                "readiness": [
                    {"label": "Model Ready", "value": ready_batches},
                    {"label": "Not Ready", "value": tot_batches - ready_batches},
                ],
            },
            table_columns=cols,
            table_rows=rows,
            filter_options=cls._get_filter_catalog(),
            insights=[
                "No CSV import batches recorded in the selected date window."
                if tot_batches == 0
                else f"{tot_batches} import batch(es) processed totaling {tot_imported:,} imported customers across {tot_runs} prediction run(s)."
            ],
            is_empty=tot_batches == 0,
        )

    @classmethod
    def build_report(cls, req: ReportExportRequest) -> GenericReportResponse:
        if req.report_type == "overview":
            return cls.get_overview_report(req.industry, req.plan_tier, req.risk_category, req.value_tier, req.date_from, req.date_to)
        if req.report_type == "churn":
            return cls.get_churn_report(req.industry, req.plan_tier, req.risk_category)
        if req.report_type == "risk":
            return cls.get_risk_report(req.source_type, req.batch_id, req.prediction_run_id, req.industry, req.plan_tier, req.risk_category, req.value_tier)
        if req.report_type == "value":
            return cls.get_value_report(req.source_type, req.batch_id, req.industry, req.plan_tier, req.risk_category, req.value_tier)
        if req.report_type == "model":
            return cls.get_model_report()
        if req.report_type == "retention":
            return cls.get_retention_report(req.task_status, req.date_from, req.date_to)
        if req.report_type == "imports":
            return cls.get_imports_report(req.batch_id, req.date_from, req.date_to)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported report_type")

    # ── Safe CSV Export ───────────────────────────────────────────────────────
    @classmethod
    def export_report_csv(cls, req: ReportExportRequest) -> Tuple[str, str]:
        report = cls.build_report(req)
        buf = io.StringIO()
        writer = csv.writer(buf)

        # Metadata preamble & section rows
        writer.writerow(["RetentionPilot AI Report", report.meta.report_title])
        writer.writerow(["Generated At", report.meta.generated_at])
        writer.writerow(["Source", _sanitize_csv(report.meta.source_label)])
        writer.writerow(["Reporting Period", _sanitize_csv(report.meta.reporting_period)])
        writer.writerow(["Applied Filters", json.dumps({k: v for k, v in report.meta.applied_filters.items() if v})])
        writer.writerow([])

        writer.writerow(["KPI Summary", "Value", "Detail"])
        for k in report.kpis:
            writer.writerow([_sanitize_csv(k["label"]), _sanitize_csv(k["value"]), _sanitize_csv(k.get("sub", ""))])
        writer.writerow([])

        headers = [c["label"] for c in report.table_columns]
        keys = [c["key"] for c in report.table_columns]
        writer.writerow(headers)
        for row in report.table_rows:
            writer.writerow([_sanitize_csv(row.get(k, "")) for k in keys])

        filename = f"retentionpilot_{req.report_type}_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.csv"
        return buf.getvalue(), filename

    # ── Enterprise PDF Export (Multi-Page Matplotlib PdfPages) ────────────────
    @classmethod
    def export_report_pdf(cls, req: ReportExportRequest) -> Tuple[bytes, str]:
        report = cls.build_report(req)
        pdf_buf = io.BytesIO()

        active_f = {k: v for k, v in report.meta.applied_filters.items() if v}
        filters_text = ", ".join(f"{k}={v}" for k, v in active_f.items()) if active_f else "None (Full Scope)"

        # Extract chart series safely from the active report
        chart_labels: List[str] = []
        chart_vals: List[float] = []
        chart_title = "Key Distribution Summary"
        charts = report.charts or {}
        if "risk_distribution" in charts and charts["risk_distribution"]:
            chart_title = "Risk / Segment Distribution"
            chart_labels = [str(x.get("name", "")) for x in charts["risk_distribution"]]
            chart_vals = [float(x.get("value", 0)) for x in charts["risk_distribution"]]
        elif "by_industry" in charts and charts["by_industry"]:
            chart_title = "Observed Churn Rate by Industry (%)"
            chart_labels = [str(x.get("category", x.get("label", ""))) for x in charts["by_industry"]]
            chart_vals = [float(x.get("churn_rate_pct", 0)) for x in charts["by_industry"]]
        elif "revenue_by_industry" in charts and charts["revenue_by_industry"]:
            chart_title = "Historical Paid Revenue by Industry ($)"
            chart_labels = [str(x.get("industry", "")) for x in charts["revenue_by_industry"]]
            chart_vals = [float(x.get("historical_revenue", 0)) for x in charts["revenue_by_industry"]]
        elif "top_features" in charts and charts["top_features"]:
            chart_title = "Top Churn Feature Importances (%)"
            chart_labels = [str(x.get("feature", ""))[:24] for x in charts["top_features"][:8]]
            chart_vals = [float(x.get("importance_pct", 0)) for x in charts["top_features"][:8]]
        elif "by_status" in charts and charts["by_status"]:
            chart_title = "Retention Tasks by Status"
            chart_labels = [str(x.get("label", "")) for x in charts["by_status"]]
            chart_vals = [float(x.get("value", 0)) for x in charts["by_status"]]
        elif "by_batch" in charts and charts["by_batch"]:
            chart_title = "Imported Customers by Batch"
            chart_labels = [str(x.get("batch_id", "")) for x in charts["by_batch"]]
            chart_vals = [float(x.get("imported", 0)) for x in charts["by_batch"]]

        max_rows_per_page = 28
        table_chunks = [
            report.table_rows[i : i + max_rows_per_page]
            for i in range(0, min(len(report.table_rows), 140), max_rows_per_page)
        ] or [[]]
        total_pages = 1 + len(table_chunks)

        with PdfPages(pdf_buf) as pdf:
            # ── Page 1: Cover Header, KPI Summary, Visual Chart, Methodology ──
            fig = plt.figure(figsize=(8.5, 11.0), facecolor="#FFFFFF")
            ax_bg = fig.add_axes([0, 0, 1, 1])
            ax_bg.axis("off")

            # Navy top header block
            ax_bg.add_patch(FancyBboxPatch((0.0, 0.88), 1.0, 0.12, boxstyle="square,pad=0", facecolor="#0F172A", edgecolor="none"))
            ax_bg.text(0.05, 0.955, "RETENTIONPILOT AI  ·  ENTERPRISE ANALYTICS REPORT", color="#93C5FD", fontsize=9, fontweight="bold")
            ax_bg.text(0.05, 0.922, report.meta.report_title, color="#FFFFFF", fontsize=17, fontweight="bold")
            ax_bg.text(0.05, 0.896, f"Generated: {report.meta.generated_at}   |   Source: {report.meta.source_label}", color="#CBD5E1", fontsize=8.5)

            # Filter & period ribbon
            ax_bg.add_patch(FancyBboxPatch((0.05, 0.825), 0.90, 0.042, boxstyle="round,pad=0.005", facecolor="#F1F5F9", edgecolor="#E2E8F0", linewidth=0.8))
            ax_bg.text(0.065, 0.848, f"Reporting Period: {report.meta.reporting_period}", color="#0F172A", fontsize=8.5, fontweight="bold")
            ax_bg.text(0.065, 0.832, f"Applied Filters: {textwrap.shorten(filters_text, width=105, placeholder='...')}", color="#475569", fontsize=8)

            # KPI Summary Cards (2 rows x 3 cols)
            ax_bg.text(0.05, 0.798, "KPI SUMMARY", color="#1E3A8A", fontsize=9.5, fontweight="bold")
            for idx, k in enumerate(report.kpis[:6]):
                col_i = idx % 3
                row_i = idx // 3
                x0 = 0.05 + col_i * 0.305
                y0 = 0.705 - row_i * 0.095
                ax_bg.add_patch(FancyBboxPatch((x0, y0), 0.285, 0.08, boxstyle="round,pad=0.004", facecolor="#F8FAFC", edgecolor="#CBD5E1", linewidth=0.8))
                ax_bg.text(x0 + 0.012, y0 + 0.058, str(k["label"])[:32], color="#64748B", fontsize=7.5, fontweight="bold")
                ax_bg.text(x0 + 0.012, y0 + 0.030, str(k["value"])[:22], color="#0F172A", fontsize=11.5, fontweight="bold")
                ax_bg.text(x0 + 0.012, y0 + 0.010, textwrap.shorten(str(k.get("sub", "")), width=36, placeholder="..."), color="#475569", fontsize=7)

            # Embedded summary bar chart
            if chart_labels and any(v > 0 for v in chart_vals):
                ax_chart = fig.add_axes([0.24, 0.30, 0.68, 0.22])
                y_pos = range(len(chart_labels))
                ax_chart.barh(list(y_pos), chart_vals, color="#1E3A8A", height=0.55)
                ax_chart.set_yticks(list(y_pos))
                ax_chart.set_yticklabels(chart_labels, fontsize=8, color="#334155")
                ax_chart.invert_yaxis()
                ax_chart.set_title(chart_title, fontsize=10, fontweight="bold", color="#0F172A", loc="left", pad=8)
                ax_chart.grid(axis="x", linestyle="--", alpha=0.4, color="#CBD5E1")
                ax_chart.spines["top"].set_visible(False)
                ax_chart.spines["right"].set_visible(False)
            else:
                ax_bg.add_patch(FancyBboxPatch((0.05, 0.36), 0.90, 0.16, boxstyle="round,pad=0.005", facecolor="#F8FAFC", edgecolor="#E2E8F0"))
                ax_bg.text(0.50, 0.44, "No non-zero series data recorded for the selected filters.", ha="center", color="#64748B", fontsize=9.5)

            # Insights & Methodology Notes
            ax_bg.text(0.05, 0.265, "KEY FINDINGS & METHODOLOGY NOTES", color="#1E3A8A", fontsize=9.5, fontweight="bold")
            y_txt = 0.242
            for line in report.insights[:3]:
                for wrapped in textwrap.wrap(f"- {line}", width=102):
                    ax_bg.text(0.05, y_txt, wrapped, color="#1E293B", fontsize=8)
                    y_txt -= 0.017
            for wrapped in textwrap.wrap(f"Methodology: {report.meta.methodology_note}", width=102):
                ax_bg.text(0.05, y_txt - 0.008, wrapped, color="#475569", fontsize=7.8, style="italic")
                y_txt -= 0.016

            # Footer
            ax_bg.plot([0.05, 0.95], [0.055, 0.055], color="#E2E8F0", linewidth=0.8)
            ax_bg.text(0.05, 0.036, "RetentionPilot AI  ·  Predict Churn. Understand Risk. Improve Retention.", color="#64748B", fontsize=8)
            ax_bg.text(0.95, 0.036, f"Page 1 of {total_pages}", ha="right", color="#64748B", fontsize=8, fontweight="bold")

            pdf.savefig(fig)
            plt.close(fig)

            # ── Page 2+: Structured Data Table ──────────────────────────────
            col_labels = [c["label"] for c in report.table_columns[:8]]
            col_keys = [c["key"] for c in report.table_columns[:8]]

            for p_idx, chunk in enumerate(table_chunks, start=2):
                fig_t = plt.figure(figsize=(8.5, 11.0), facecolor="#FFFFFF")
                ax_t = fig_t.add_axes([0, 0, 1, 1])
                ax_t.axis("off")

                ax_t.text(0.05, 0.945, f"{report.meta.report_title} — Detailed Records", color="#0F172A", fontsize=13, fontweight="bold")
                ax_t.text(0.05, 0.922, f"Showing {len(chunk)} rows (Total matching: {len(report.table_rows):,})", color="#64748B", fontsize=8.5)

                if chunk and col_keys:
                    cell_text = [
                        [textwrap.shorten(str(r.get(k, "—") if r.get(k) is not None else "—"), width=22, placeholder="..") for k in col_keys]
                        for r in chunk
                    ]
                    ax_tbl = fig_t.add_axes([0.05, 0.10, 0.90, 0.79])
                    ax_tbl.axis("off")
                    tbl = ax_tbl.table(
                        cellText=cell_text,
                        colLabels=col_labels,
                        loc="upper center",
                        cellLoc="left",
                    )
                    tbl.auto_set_font_size(False)
                    tbl.set_fontsize(7.5)
                    tbl.scale(1, 1.45)
                    for (row_i, _col_i), cell in tbl.get_celld().items():
                        cell.set_edgecolor("#E2E8F0")
                        if row_i == 0:
                            cell.set_facecolor("#0F172A")
                            cell.set_text_props(color="#FFFFFF", fontweight="bold")
                        elif row_i % 2 == 1:
                            cell.set_facecolor("#F8FAFC")
                        else:
                            cell.set_facecolor("#FFFFFF")
                else:
                    ax_t.text(0.50, 0.55, "No detail records available for the selected filters.", ha="center", color="#64748B", fontsize=10)

                ax_t.plot([0.05, 0.95], [0.055, 0.055], color="#E2E8F0", linewidth=0.8)
                ax_t.text(0.05, 0.036, "RetentionPilot AI  ·  Predict Churn. Understand Risk. Improve Retention.", color="#64748B", fontsize=8)
                ax_t.text(0.95, 0.036, f"Page {p_idx} of {total_pages}", ha="right", color="#64748B", fontsize=8, fontweight="bold")

                pdf.savefig(fig_t)
                plt.close(fig_t)

        filename = f"retentionpilot_{req.report_type}_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}.pdf"
        return pdf_buf.getvalue(), filename
