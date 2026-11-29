"""Business logic for RetentionPilot AI Phase 6: Customer Value & CLV."""
from __future__ import annotations

import csv
import io
import json
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from fastapi import HTTPException, status

from app.clv_engine import (
    HIGH_VALUE_THRESHOLD,
    MEDIAN_VALUE_THRESHOLD,
    classify_value_tier_canonical,
    get_clv_engine,
)
from app.database import get_db
from app.import_storage import get_import_storage
from app.schemas.value import (
    CLVMethodologyResponse,
    CustomerValueDetailResponse,
    CustomerValueFilterOptions,
    CustomerValueListResponse,
    CustomerValueRow,
    HistoricalVsClvPoint,
    IndustryRevenueItem,
    RevenueBucket,
    RiskValueMatrixItem,
    ValueDistributionResponse,
    ValueKPIs,
    ValueOverviewResponse,
    ValueSegmentSummary,
    ValueSegmentsResponse,
)

VALUE_TIER_ORDER = ["High", "Medium", "Low"]
RISK_ORDER = ["High", "Medium", "Low"]

VALUE_RULE_TEXT = {
    "High": f"Historical Paid Revenue >= ${HIGH_VALUE_THRESHOLD:,.0f} (75th pct)",
    "Medium": f"${MEDIAN_VALUE_THRESHOLD:,.0f} <= Revenue < ${HIGH_VALUE_THRESHOLD:,.0f}",
    "Low": f"Historical Paid Revenue < ${MEDIAN_VALUE_THRESHOLD:,.0f} (Median)",
}

ALLOWED_SORT_FIELDS = {
    "organization_id": "organization_id",
    "industry": "industry",
    "plan_tier": "plan_tier",
    "customer_tenure_days": "customer_tenure_days",
    "historical_paid_revenue": "historical_paid_revenue",
    "value_tier": "value_tier",
    "predicted_churn_probability": "predicted_churn_probability",
    "risk_category": "risk_category",
    "estimated_future_rev_90d": "estimated_future_rev_90d",
    "projected_clv_12m_scenario": "projected_clv_12m_scenario",
}

TIER_RANK = {"Low": 1, "Medium": 2, "High": 3, "Unavailable": 0}


def _fmt_usd(val: Optional[float]) -> Optional[str]:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    return f"${val:,.0f}"


def _fmt_usd_exact(val: Optional[float]) -> Optional[str]:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    return f"${val:,.2f}"


def _sanitize_csv_cell(val: Any) -> Any:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return ""
    if isinstance(val, str) and val and val[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{val}"
    return val


def _normalize_risk_tier(val: Any) -> Optional[str]:
    """Normalizes both 'High Risk'/'High', 'Medium Risk'/'Medium', and 'Low Risk'/'Low' to canonical risk tier."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    s = str(val).strip().lower()
    if s in ("high", "high risk"):
        return "High"
    if s in ("medium", "medium risk"):
        return "Medium"
    if s in ("low", "low risk"):
        return "Low"
    return str(val).strip() or None


class ValueService:
    @staticmethod
    def _load_source_dataframe(
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
    ) -> pd.DataFrame:
        src = (source_type or "baseline").strip().lower()
        if src not in ("baseline", "imported"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid source_type. Allowed values: 'baseline' or 'imported'.",
            )

        engine = get_clv_engine()

        if src == "baseline":
            enriched = get_db().get_enriched_customers().copy()
            clv_df = engine.get_baseline_clv_frame()
            merged = enriched.merge(
                clv_df[
                    [
                        "organization_id",
                        "estimated_future_rev_90d",
                        "projected_clv_12m_scenario",
                        "revenue_at_risk_12m",
                    ]
                ],
                on="organization_id",
                how="left",
                validate="one_to_one",
            )
            merged["source_type"] = "baseline"
            merged["batch_id"] = None
            merged["industry"] = merged["industry"].fillna("Unknown").astype(str).str.strip().str.title()
            merged["plan_tier"] = merged["plan_tier"].fillna("Unknown").astype(str).str.strip().str.title()
            merged["clv_source"] = "Validated 90d ML (OOF) + 12M Survival Scenario"
            merged["clv_status_note"] = (
                "90-day future revenue predicted by 5-fold out-of-fold leakage-safe Gradient Boosting Regression "
                "(trained strictly on <=30-Sep-2025 snapshots against Q4 2025 invoices). "
                "12M CLV is a survival-adjusted scenario projection."
            )
            return merged

        # Imported batches stored cleanly in isolated imports.duckdb
        storage = get_import_storage()
        con = storage.connect()
        try:
            params: List[Any] = []
            where = "WHERE ic.historical_paid_revenue IS NOT NULL"
            if batch_id and batch_id.strip() and batch_id.strip().lower() != "all":
                where += " AND ic.batch_id = ?"
                params.append(batch_id.strip())

            rows = con.execute(
                f"""
                WITH latest_pred AS (
                    SELECT
                        pr.batch_id,
                        pr.organization_id,
                        pr.predicted_churn_probability,
                        pr.risk_category,
                        ROW_NUMBER() OVER (
                            PARTITION BY pr.batch_id, pr.organization_id
                            ORDER BY pr.predicted_at DESC
                        ) AS rn
                    FROM prediction_results pr
                    WHERE COALESCE(pr.source_type, 'imported') = 'imported'
                )
                SELECT
                    ic.batch_id,
                    ic.organization_id,
                    ic.industry,
                    ic.plan_tier,
                    ic.country,
                    ic.employee_band,
                    ic.customer_tenure_days,
                    ic.subscription_age_days,
                    ic.historical_paid_revenue,
                    ic.raw_payload_json,
                    lp.predicted_churn_probability,
                    lp.risk_category
                FROM imported_customers ic
                LEFT JOIN latest_pred lp
                    ON ic.batch_id = lp.batch_id
                   AND ic.organization_id = lp.organization_id
                   AND lp.rn = 1
                {where}
                ORDER BY ic.imported_at DESC, ic.organization_id ASC
                """,
                params,
            ).fetchall()
        finally:
            con.close()

        records: List[Dict[str, Any]] = []
        for r in rows:
            (
                b_id,
                org_id,
                ind,
                plan,
                country,
                emp,
                tenure,
                sub_age,
                hist_rev,
                raw_json,
                prob,
                risk_cat,
            ) = r
            payload = json.loads(raw_json) if raw_json else {}
            hist_float = float(hist_rev) if hist_rev is not None else 0.0
            v_tier = classify_value_tier_canonical(hist_float) or "Low"

            p_churn = float(prob) if prob is not None else None
            r_cat = _normalize_risk_tier(risk_cat)
            if r_cat == "High" and v_tier == "High":
                prio = "Priority 1 - High Risk, High Value"
            elif r_cat == "High" or v_tier == "High":
                prio = "Priority 2 - Review"
            elif r_cat is not None:
                prio = "Priority 3 - Standard"
            else:
                prio = None

            scored = engine.score_imported_row(payload, p_churn)

            paid_cnt = payload.get("paid_invoice_count")
            try:
                paid_cnt_int = int(float(paid_cnt)) if paid_cnt is not None and str(paid_cnt).strip() != "" else None
            except (TypeError, ValueError):
                paid_cnt_int = None

            paid_rev_90d = payload.get("paid_revenue_90d")
            try:
                paid_rev_90d_f = float(paid_rev_90d) if paid_rev_90d is not None and str(paid_rev_90d).strip() != "" else None
            except (TypeError, ValueError):
                paid_rev_90d_f = None

            records.append(
                {
                    "source_type": "imported",
                    "batch_id": b_id,
                    "organization_id": int(org_id),
                    "industry": str(ind or "Unknown").strip().title(),
                    "plan_tier": str(plan or "Unknown").strip().title(),
                    "plan_name": payload.get("plan_name"),
                    "country": country,
                    "employee_band": emp,
                    "customer_tenure_days": int(tenure) if tenure is not None else None,
                    "subscription_age_days": int(sub_age) if sub_age is not None else None,
                    "historical_paid_revenue": hist_float,
                    "paid_invoice_count": paid_cnt_int,
                    "paid_revenue_90d": paid_rev_90d_f,
                    "value_tier": v_tier,
                    "predicted_churn_probability": p_churn,
                    "risk_category": r_cat,
                    "priority_group": prio,
                    "estimated_future_rev_90d": scored["estimated_future_rev_90d"],
                    "projected_clv_12m_scenario": scored["projected_clv_12m_scenario"],
                    "revenue_at_risk_12m": scored["revenue_at_risk_12m"],
                    "clv_source": scored["clv_source"],
                    "clv_status_note": scored["clv_status_note"],
                }
            )

        if not records:
            cols = [
                "source_type", "batch_id", "organization_id", "industry", "plan_tier", "plan_name",
                "country", "employee_band", "customer_tenure_days", "subscription_age_days",
                "historical_paid_revenue", "paid_invoice_count", "paid_revenue_90d", "value_tier",
                "predicted_churn_probability", "risk_category", "priority_group",
                "estimated_future_rev_90d", "projected_clv_12m_scenario", "revenue_at_risk_12m",
                "clv_source", "clv_status_note",
            ]
            return pd.DataFrame(columns=cols)
        return pd.DataFrame(records)

    @staticmethod
    def _apply_filters(
        df: pd.DataFrame,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
        search: Optional[str] = None,
    ) -> pd.DataFrame:
        out = df.copy()
        if out.empty:
            return out
        if industry and industry.lower() != "all":
            out = out[out["industry"].str.lower() == industry.strip().lower()]
        if plan_tier and plan_tier.lower() != "all":
            out = out[out["plan_tier"].str.lower() == plan_tier.strip().lower()]
        if risk_category and risk_category.lower() != "all":
            out = out[out["risk_category"].fillna("").str.lower() == risk_category.strip().lower()]
        if value_tier and value_tier.lower() != "all":
            out = out[out["value_tier"].str.lower() == value_tier.strip().lower()]
        if search and search.strip():
            q = search.strip().lower().lstrip("#")
            mask = (
                out["organization_id"].astype(str).str.contains(q, regex=False)
                | out["industry"].astype(str).str.lower().str.contains(q, regex=False)
                | out["plan_tier"].astype(str).str.lower().str.contains(q, regex=False)
                | out["value_tier"].astype(str).str.lower().str.contains(q, regex=False)
                | out["risk_category"].fillna("").astype(str).str.lower().str.contains(q, regex=False)
            )
            out = out[mask]
        return out

    @staticmethod
    def _compute_kpis(df: pd.DataFrame, source_type: str, batch_id: Optional[str]) -> ValueKPIs:
        total = int(len(df))
        if total == 0:
            return ValueKPIs(
                source_type=source_type,
                batch_id=batch_id,
                total_customers=0,
                total_historical_revenue=0.0,
                total_historical_revenue_formatted="$0",
                avg_historical_revenue=0.0,
                avg_historical_revenue_formatted="$0.00",
                median_historical_revenue=0.0,
                median_historical_revenue_formatted="$0",
                high_value_customers=0,
                medium_value_customers=0,
                low_value_customers=0,
                high_value_threshold=HIGH_VALUE_THRESHOLD,
                median_value_threshold=MEDIAN_VALUE_THRESHOLD,
                high_value_high_risk_customers=0,
                high_value_high_risk_revenue=0.0,
                clv_available_count=0,
                clv_availability_note="No matching customer records in selected source/filter slice.",
            )

        total_rev = float(df["historical_paid_revenue"].sum())
        avg_rev = float(df["historical_paid_revenue"].mean())
        med_rev = float(df["historical_paid_revenue"].median())
        hv_cnt = int((df["value_tier"] == "High").sum())
        mv_cnt = int((df["value_tier"] == "Medium").sum())
        lv_cnt = int((df["value_tier"] == "Low").sum())

        hvr_mask = (df["value_tier"] == "High") & (df["risk_category"] == "High")
        hvr_cnt = int(hvr_mask.sum())
        hvr_rev = float(df.loc[hvr_mask, "historical_paid_revenue"].sum())

        clv_90_valid = df["estimated_future_rev_90d"].dropna()
        clv_12_valid = df["projected_clv_12m_scenario"].dropna()
        risk_12_valid = df["revenue_at_risk_12m"].dropna()

        clv_count = int(len(clv_90_valid))
        avg_90 = round(float(clv_90_valid.mean()), 2) if clv_count > 0 else None
        tot_90 = round(float(clv_90_valid.sum()), 2) if clv_count > 0 else None
        avg_12 = round(float(clv_12_valid.mean()), 2) if len(clv_12_valid) > 0 else None
        tot_12 = round(float(clv_12_valid.sum()), 2) if len(clv_12_valid) > 0 else None
        tot_risk_12 = round(float(risk_12_valid.sum()), 2) if len(risk_12_valid) > 0 else None

        if clv_count == total:
            note = (
                "Validated 90-day future revenue estimates (leakage-safe GBR) and 12M survival scenarios "
                "are available for all accounts in this view."
            )
        elif clv_count > 0:
            note = (
                f"Validated 90-day future revenue available for {clv_count} of {total} accounts "
                "(remaining rows lack required revenue or billing features)."
            )
        else:
            note = (
                "Estimated Future CLV unavailable for this slice because required billing/feature columns "
                "(including paid_invoice_count and model inputs) are missing."
            )

        return ValueKPIs(
            source_type=source_type,
            batch_id=batch_id,
            total_customers=total,
            total_historical_revenue=round(total_rev, 2),
            total_historical_revenue_formatted=f"${total_rev:,.0f}",
            avg_historical_revenue=round(avg_rev, 2),
            avg_historical_revenue_formatted=f"${avg_rev:,.2f}",
            median_historical_revenue=round(med_rev, 2),
            median_historical_revenue_formatted=f"${med_rev:,.0f}",
            high_value_customers=hv_cnt,
            medium_value_customers=mv_cnt,
            low_value_customers=lv_cnt,
            high_value_threshold=HIGH_VALUE_THRESHOLD,
            median_value_threshold=MEDIAN_VALUE_THRESHOLD,
            high_value_high_risk_customers=hvr_cnt,
            high_value_high_risk_revenue=round(hvr_rev, 2),
            clv_available_count=clv_count,
            avg_estimated_clv_90d=avg_90,
            avg_estimated_clv_90d_formatted=_fmt_usd_exact(avg_90),
            total_estimated_clv_90d=tot_90,
            total_estimated_clv_90d_formatted=_fmt_usd(tot_90),
            avg_projected_clv_12m_scenario=avg_12,
            avg_projected_clv_12m_scenario_formatted=_fmt_usd_exact(avg_12),
            total_projected_clv_12m_scenario=tot_12,
            total_projected_clv_12m_scenario_formatted=_fmt_usd(tot_12),
            total_revenue_at_risk_12m=tot_risk_12,
            clv_availability_note=note,
        )

    @staticmethod
    def _build_segments(df: pd.DataFrame) -> List[ValueSegmentSummary]:
        total = max(len(df), 1)
        total_rev = float(df["historical_paid_revenue"].sum()) if not df.empty else 0.0
        out: List[ValueSegmentSummary] = []
        for tier in VALUE_TIER_ORDER:
            sub = df[df["value_tier"] == tier] if not df.empty else df
            cnt = int(len(sub))
            rev = float(sub["historical_paid_revenue"].sum()) if cnt > 0 else 0.0
            clv90 = sub["estimated_future_rev_90d"].dropna() if cnt > 0 else pd.Series(dtype=float)
            clv12 = sub["projected_clv_12m_scenario"].dropna() if cnt > 0 else pd.Series(dtype=float)
            hr_cnt = int((sub["risk_category"] == "High").sum()) if cnt > 0 else 0
            out.append(
                ValueSegmentSummary(
                    value_tier=tier,
                    customer_count=cnt,
                    customer_share_pct=round((cnt / total) * 100.0, 2) if not df.empty else 0.0,
                    historical_revenue=round(rev, 2),
                    historical_revenue_share_pct=round((rev / total_rev) * 100.0, 2) if total_rev > 0 else 0.0,
                    avg_historical_revenue=round(rev / cnt, 2) if cnt > 0 else 0.0,
                    estimated_clv_90d_total=round(float(clv90.sum()), 2) if len(clv90) > 0 else None,
                    avg_estimated_clv_90d=round(float(clv90.mean()), 2) if len(clv90) > 0 else None,
                    projected_clv_12m_total=round(float(clv12.sum()), 2) if len(clv12) > 0 else None,
                    high_risk_count=hr_cnt,
                    threshold_rule=VALUE_RULE_TEXT[tier],
                )
            )
        return out

    @staticmethod
    def _build_distribution(df: pd.DataFrame) -> List[RevenueBucket]:
        if df.empty:
            return []
        bins = [
            ("$0 (Free / Unbilled)", lambda s: s == 0),
            ("$1 - $2,000", lambda s: (s > 0) & (s <= 2000)),
            ("$2,001 - $5,609", lambda s: (s > 2000) & (s < MEDIAN_VALUE_THRESHOLD)),
            ("$5,610 - $13,195", lambda s: (s >= MEDIAN_VALUE_THRESHOLD) & (s < HIGH_VALUE_THRESHOLD)),
            ("$13,196 - $30,000", lambda s: (s >= HIGH_VALUE_THRESHOLD) & (s <= 30000)),
            ("$30,001+", lambda s: s > 30000),
        ]
        rev_s = df["historical_paid_revenue"]
        out: List[RevenueBucket] = []
        for label, pred in bins:
            sub = df[pred(rev_s)]
            probs = sub["predicted_churn_probability"].dropna() if not sub.empty else pd.Series(dtype=float)
            out.append(
                RevenueBucket(
                    bucket=label,
                    customer_count=int(len(sub)),
                    historical_revenue=round(float(sub["historical_paid_revenue"].sum()), 2) if not sub.empty else 0.0,
                    avg_churn_probability_pct=round(float(probs.mean() * 100.0), 2) if len(probs) > 0 else None,
                )
            )
        return out

    @staticmethod
    def _build_industry_revenue(df: pd.DataFrame) -> List[IndustryRevenueItem]:
        if df.empty:
            return []
        items: List[IndustryRevenueItem] = []
        for ind, grp in df.groupby("industry", sort=True):
            cnt = int(len(grp))
            rev = float(grp["historical_paid_revenue"].sum())
            clv90 = grp["estimated_future_rev_90d"].dropna()
            hv_cnt = int((grp["value_tier"] == "High").sum())
            items.append(
                IndustryRevenueItem(
                    industry=str(ind),
                    customer_count=cnt,
                    historical_revenue=round(rev, 2),
                    avg_historical_revenue=round(rev / cnt, 2) if cnt > 0 else 0.0,
                    estimated_clv_90d_total=round(float(clv90.sum()), 2) if len(clv90) > 0 else None,
                    high_value_count=hv_cnt,
                )
            )
        items.sort(key=lambda x: x.historical_revenue, reverse=True)
        return items

    @staticmethod
    def _build_risk_value_matrix(df: pd.DataFrame) -> List[RiskValueMatrixItem]:
        if df.empty:
            return []
        items: List[RiskValueMatrixItem] = []
        for vt in VALUE_TIER_ORDER:
            for rc in RISK_ORDER:
                sub = df[(df["value_tier"] == vt) & (df["risk_category"] == rc)]
                clv90 = sub["estimated_future_rev_90d"].dropna() if not sub.empty else pd.Series(dtype=float)
                items.append(
                    RiskValueMatrixItem(
                        value_tier=vt,
                        risk_category=rc,
                        customer_count=int(len(sub)),
                        historical_revenue=round(float(sub["historical_paid_revenue"].sum()), 2) if not sub.empty else 0.0,
                        estimated_clv_90d_total=round(float(clv90.sum()), 2) if len(clv90) > 0 else None,
                    )
                )
        return items

    @staticmethod
    def _build_historical_vs_clv(df: pd.DataFrame) -> List[HistoricalVsClvPoint]:
        if df.empty:
            return []
        out: List[HistoricalVsClvPoint] = []
        for vt in VALUE_TIER_ORDER:
            sub = df[df["value_tier"] == vt]
            if sub.empty:
                continue
            clv90 = sub["estimated_future_rev_90d"].dropna()
            clv12 = sub["projected_clv_12m_scenario"].dropna()
            out.append(
                HistoricalVsClvPoint(
                    segment_label=f"{vt} Value",
                    customer_count=int(len(sub)),
                    avg_historical_revenue=round(float(sub["historical_paid_revenue"].mean()), 2),
                    avg_estimated_clv_90d=round(float(clv90.mean()), 2) if len(clv90) > 0 else None,
                    avg_projected_clv_12m=round(float(clv12.mean()), 2) if len(clv12) > 0 else None,
                )
            )
        return out

    @classmethod
    def get_overview(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
    ) -> ValueOverviewResponse:
        full_df = cls._load_source_dataframe(source_type, batch_id)
        df = cls._apply_filters(full_df, industry, plan_tier, risk_category, value_tier)
        engine = get_clv_engine()
        meta = engine.get_metadata()

        return ValueOverviewResponse(
            kpis=cls._compute_kpis(df, source_type, batch_id),
            revenue_by_segment=cls._build_segments(df),
            revenue_distribution=cls._build_distribution(df),
            revenue_by_industry=cls._build_industry_revenue(df),
            value_vs_risk_matrix=cls._build_risk_value_matrix(df),
            historical_vs_clv_comparison=cls._build_historical_vs_clv(df),
            methodology_summary={
                "methodology_version": meta.get("methodology_version"),
                "snapshot_cutoff": meta.get("snapshot_cutoff"),
                "post_snapshot_target_window": meta.get("post_snapshot_target_window"),
                "holdout_validation": meta.get("holdout_validation"),
                "cross_validation": meta.get("cross_validation"),
                "scenario_12m_assumption": meta.get("scenario_12m_assumption"),
            },
            active_filters={
                "source_type": source_type,
                "batch_id": batch_id,
                "industry": industry,
                "plan_tier": plan_tier,
                "risk_category": risk_category,
                "value_tier": value_tier,
            },
        )

    @classmethod
    def get_segments(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
    ) -> ValueSegmentsResponse:
        full_df = cls._load_source_dataframe(source_type, batch_id)
        df = cls._apply_filters(full_df, industry, plan_tier, risk_category, None)
        return ValueSegmentsResponse(
            source_type=source_type,
            batch_id=batch_id,
            high_value_threshold=HIGH_VALUE_THRESHOLD,
            median_value_threshold=MEDIAN_VALUE_THRESHOLD,
            segments=cls._build_segments(df),
            value_vs_risk_matrix=cls._build_risk_value_matrix(df),
        )

    @classmethod
    def get_distribution(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
    ) -> ValueDistributionResponse:
        full_df = cls._load_source_dataframe(source_type, batch_id)
        df = cls._apply_filters(full_df, industry, plan_tier, risk_category, value_tier)
        return ValueDistributionResponse(
            source_type=source_type,
            batch_id=batch_id,
            revenue_distribution=cls._build_distribution(df),
            revenue_by_industry=cls._build_industry_revenue(df),
        )

    @staticmethod
    def _get_imported_batch_options() -> List[Dict[str, Any]]:
        storage = get_import_storage()
        con = storage.connect()
        try:
            rows = con.execute(
                """
                SELECT batch_id, filename, uploaded_at, imported_rows
                FROM import_batches
                WHERE status IN ('completed', 'partial') AND imported_rows > 0
                ORDER BY uploaded_at DESC
                """
            ).fetchall()
            return [
                {
                    "batch_id": r[0],
                    "filename": r[1],
                    "uploaded_at": str(r[2]),
                    "imported_rows": int(r[3]),
                }
                for r in rows
            ]
        finally:
            con.close()

    @classmethod
    def list_customers(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: str = "historical_paid_revenue",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 25,
    ) -> CustomerValueListResponse:
        full_df = cls._load_source_dataframe(source_type, batch_id)
        filter_opts = CustomerValueFilterOptions(
            industries=sorted([x for x in full_df["industry"].dropna().unique().tolist() if x]) if not full_df.empty else [],
            plan_tiers=sorted([x for x in full_df["plan_tier"].dropna().unique().tolist() if x]) if not full_df.empty else [],
            risk_categories=RISK_ORDER,
            value_tiers=VALUE_TIER_ORDER,
            imported_batches=cls._get_imported_batch_options(),
        )

        df = cls._apply_filters(full_df, industry, plan_tier, risk_category, value_tier, search)
        kpis = cls._compute_kpis(df, source_type, batch_id)

        field = sort_by if sort_by in ALLOWED_SORT_FIELDS else "historical_paid_revenue"
        ascending = sort_order.lower() == "asc"

        if not df.empty:
            if field in ("value_tier", "risk_category"):
                df = df.copy()
                df["_sort_rank"] = df[field].fillna("Unavailable").map(TIER_RANK).fillna(0)
                df = df.sort_values(
                    ["_sort_rank", "historical_paid_revenue", "organization_id"],
                    ascending=[ascending, False, True],
                    kind="mergesort",
                ).drop(columns=["_sort_rank"])
            else:
                df = df.sort_values(
                    [field, "organization_id"],
                    ascending=[ascending, True],
                    na_position="last",
                    kind="mergesort",
                )

        total = int(len(df))
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        safe_page = min(max(1, page), total_pages)
        start = (safe_page - 1) * page_size
        page_df = df.iloc[start : start + page_size]

        items: List[CustomerValueRow] = []
        for _, row in page_df.iterrows():
            prob = row.get("predicted_churn_probability")
            prob_f = float(prob) if prob is not None and not pd.isna(prob) else None
            est90 = row.get("estimated_future_rev_90d")
            est90_f = float(est90) if est90 is not None and not pd.isna(est90) else None
            clv12 = row.get("projected_clv_12m_scenario")
            clv12_f = float(clv12) if clv12 is not None and not pd.isna(clv12) else None
            tenure = row.get("customer_tenure_days")
            tenure_i = int(tenure) if tenure is not None and not pd.isna(tenure) else None

            items.append(
                CustomerValueRow(
                    source_type=str(row["source_type"]),
                    batch_id=row.get("batch_id") if pd.notna(row.get("batch_id")) else None,
                    organization_id=int(row["organization_id"]),
                    industry=str(row["industry"]),
                    plan_tier=str(row["plan_tier"]),
                    customer_tenure_days=tenure_i,
                    historical_paid_revenue=float(row["historical_paid_revenue"]),
                    historical_paid_revenue_formatted=_fmt_usd(float(row["historical_paid_revenue"])) or "$0",
                    value_tier=str(row["value_tier"]),
                    predicted_churn_probability=round(prob_f, 4) if prob_f is not None else None,
                    churn_probability_pct=f"{prob_f * 100:.1f}%" if prob_f is not None else None,
                    risk_category=str(row["risk_category"]) if pd.notna(row.get("risk_category")) else None,
                    priority_group=str(row["priority_group"]) if pd.notna(row.get("priority_group")) else None,
                    estimated_future_rev_90d=round(est90_f, 2) if est90_f is not None else None,
                    estimated_future_rev_90d_formatted=_fmt_usd(est90_f),
                    projected_clv_12m_scenario=round(clv12_f, 2) if clv12_f is not None else None,
                    projected_clv_12m_scenario_formatted=_fmt_usd(clv12_f),
                    clv_source=str(row["clv_source"]),
                )
            )

        return CustomerValueListResponse(
            kpis=kpis,
            items=items,
            total=total,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
            filter_options=filter_opts,
            active_filters={
                "source_type": source_type,
                "batch_id": batch_id,
                "industry": industry,
                "plan_tier": plan_tier,
                "risk_category": risk_category,
                "value_tier": value_tier,
                "search": search,
                "sort_by": field,
                "sort_order": "asc" if ascending else "desc",
            },
        )

    @classmethod
    def get_customer_detail(
        cls,
        organization_id: int,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
    ) -> CustomerValueDetailResponse:
        df = cls._load_source_dataframe(source_type, batch_id)
        match = df[df["organization_id"] == int(organization_id)]
        if match.empty:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Organization #{organization_id} not found in {source_type} value records.",
            )
        row = match.iloc[0]
        prob = row.get("predicted_churn_probability")
        prob_f = float(prob) if prob is not None and not pd.isna(prob) else None
        est90 = row.get("estimated_future_rev_90d")
        est90_f = float(est90) if est90 is not None and not pd.isna(est90) else None
        clv12 = row.get("projected_clv_12m_scenario")
        clv12_f = float(clv12) if clv12 is not None and not pd.isna(clv12) else None
        risk12 = row.get("revenue_at_risk_12m")
        risk12_f = float(risk12) if risk12 is not None and not pd.isna(risk12) else None

        hist_rev = float(row["historical_paid_revenue"])
        return CustomerValueDetailResponse(
            source_type=str(row["source_type"]),
            batch_id=row.get("batch_id") if pd.notna(row.get("batch_id")) else None,
            organization_id=int(row["organization_id"]),
            industry=str(row["industry"]),
            plan_tier=str(row["plan_tier"]),
            plan_name=str(row["plan_name"]) if pd.notna(row.get("plan_name")) else None,
            country=str(row["country"]) if pd.notna(row.get("country")) else None,
            employee_band=str(row["employee_band"]) if pd.notna(row.get("employee_band")) else None,
            customer_tenure_days=int(row["customer_tenure_days"]) if pd.notna(row.get("customer_tenure_days")) else None,
            subscription_age_days=int(row["subscription_age_days"]) if pd.notna(row.get("subscription_age_days")) else None,
            historical_paid_revenue=hist_rev,
            historical_paid_revenue_formatted=_fmt_usd(hist_rev) or "$0",
            paid_invoice_count=int(row["paid_invoice_count"]) if pd.notna(row.get("paid_invoice_count")) else None,
            paid_revenue_90d=float(row["paid_revenue_90d"]) if pd.notna(row.get("paid_revenue_90d")) else None,
            value_tier=str(row["value_tier"]),
            predicted_churn_probability=round(prob_f, 4) if prob_f is not None else None,
            churn_probability_pct=f"{prob_f * 100:.1f}%" if prob_f is not None else None,
            risk_category=str(row["risk_category"]) if pd.notna(row.get("risk_category")) else None,
            priority_group=str(row["priority_group"]) if pd.notna(row.get("priority_group")) else None,
            estimated_future_rev_90d=round(est90_f, 2) if est90_f is not None else None,
            estimated_future_rev_90d_formatted=_fmt_usd_exact(est90_f),
            projected_clv_12m_scenario=round(clv12_f, 2) if clv12_f is not None else None,
            projected_clv_12m_scenario_formatted=_fmt_usd_exact(clv12_f),
            revenue_at_risk_12m=round(risk12_f, 2) if risk12_f is not None else None,
            clv_source=str(row["clv_source"]),
            clv_status_note=str(row["clv_status_note"]),
            historical_vs_clv_distinction=(
                "Historical Paid Revenue measures verified past collections up to the 30-Sep-2025 snapshot. "
                "Estimated 90d Future Revenue is a leakage-safe ML regression forecast validated on Q4 2025 invoices, "
                "while 12M Expected CLV is a non-ML survival-adjusted scenario projection (not guaranteed future revenue)."
            ),
        )

    @staticmethod
    def get_methodology() -> CLVMethodologyResponse:
        meta = get_clv_engine().get_metadata()
        return CLVMethodologyResponse(**meta)

    @classmethod
    def export_customers_csv(
        cls,
        source_type: str = "baseline",
        batch_id: Optional[str] = None,
        industry: Optional[str] = None,
        plan_tier: Optional[str] = None,
        risk_category: Optional[str] = None,
        value_tier: Optional[str] = None,
        search: Optional[str] = None,
    ) -> Tuple[str, str]:
        full_df = cls._load_source_dataframe(source_type, batch_id)
        df = cls._apply_filters(full_df, industry, plan_tier, risk_category, value_tier, search)
        df = df.sort_values(["historical_paid_revenue", "organization_id"], ascending=[False, True])

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "source_type",
            "batch_id",
            "organization_id",
            "industry",
            "plan_tier",
            "customer_tenure_days",
            "historical_paid_revenue_usd",
            "value_tier",
            "predicted_churn_probability",
            "risk_category",
            "estimated_future_rev_90d_usd",
            "projected_clv_12m_scenario_usd",
            "clv_source",
        ])

        for _, row in df.iterrows():
            prob = row.get("predicted_churn_probability")
            est90 = row.get("estimated_future_rev_90d")
            clv12 = row.get("projected_clv_12m_scenario")
            writer.writerow([
                _sanitize_csv_cell(row["source_type"]),
                _sanitize_csv_cell(row.get("batch_id") if pd.notna(row.get("batch_id")) else ""),
                int(row["organization_id"]),
                _sanitize_csv_cell(row["industry"]),
                _sanitize_csv_cell(row["plan_tier"]),
                int(row["customer_tenure_days"]) if pd.notna(row.get("customer_tenure_days")) else "",
                round(float(row["historical_paid_revenue"]), 2),
                _sanitize_csv_cell(row["value_tier"]),
                round(float(prob), 4) if prob is not None and not pd.isna(prob) else "",
                _sanitize_csv_cell(row.get("risk_category") if pd.notna(row.get("risk_category")) else ""),
                round(float(est90), 2) if est90 is not None and not pd.isna(est90) else "",
                round(float(clv12), 2) if clv12 is not None and not pd.isna(clv12) else "",
                _sanitize_csv_cell(row["clv_source"]),
            ])

        suffix = batch_id if (source_type == "imported" and batch_id) else source_type
        filename = f"customer_value_{suffix}.csv"
        return buf.getvalue(), filename
