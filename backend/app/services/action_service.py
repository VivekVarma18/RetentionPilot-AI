"""
Service layer for RetentionPilot AI Phase 5: Retention Action Center.
Manages retention tasks and chronological customer interactions inside the isolated
operational DuckDB store (backend/data/imports.duckdb), strictly keyed by
source-aware customer identity (baseline vs. imported + batch_id).
"""
from __future__ import annotations

import math
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd
from fastapi import HTTPException, status

from app.config import PALETTE
from app.database import get_db
from app.import_storage import ImportStorage, get_import_storage
from app.schemas.actions import (
    ActionDashboardMetricsResponse,
    ActionKPIs,
    AssigneeOption,
    AssigneeWorkloadItem,
    ChartCountSegment,
    CreateInteractionRequest,
    CreateTaskRequest,
    CustomerInteractionRow,
    CustomerLookupItem,
    ReassignTaskRequest,
    RetentionTaskDetailResponse,
    RetentionTaskRow,
    TaskCustomerSnapshot,
    TaskLinkedPrediction,
    TaskListResponse,
    UpdateTaskRequest,
    UpdateTaskStatusRequest,
)
from app.users import get_all_users, get_user

TERMINAL_STATUSES: Set[str] = {"Resolved", "Unsuccessful"}
ALL_STATUSES: List[str] = ["Pending", "In Progress", "Contacted", "Resolved", "Unsuccessful"]
ALL_PRIORITIES: List[str] = ["High", "Medium", "Low"]
PRIORITY_RANK: Dict[str, int] = {"High": 3, "Medium": 2, "Low": 1}
STATUS_RANK: Dict[str, int] = {
    "Pending": 1,
    "In Progress": 2,
    "Contacted": 3,
    "Resolved": 4,
    "Unsuccessful": 5,
}

STATUS_COLORS: Dict[str, str] = {
    "Pending": PALETTE["amber"],
    "In Progress": PALETTE["bright_blue"],
    "Contacted": PALETTE["royal_blue"],
    "Resolved": PALETTE["teal"],
    "Unsuccessful": PALETTE["red"],
}

PRIORITY_COLORS: Dict[str, str] = {
    "High": PALETTE["red"],
    "Medium": PALETTE["amber"],
    "Low": PALETTE["teal"],
}


def _display_name_for(username: str) -> str:
    u = get_user(username)
    return u.display_name if u else username


def _parse_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return pd.Timestamp(val).date()


def _is_overdue(task_status: str, due_dt: date, ref_date: Optional[date] = None) -> bool:
    if task_status in TERMINAL_STATUSES:
        return False
    today = ref_date or date.today()
    return due_dt < today


def _fmt_rev(val: Optional[float]) -> Optional[str]:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    return f"${float(val):,.0f}"


class ActionService:
    @staticmethod
    def list_assignees() -> List[AssigneeOption]:
        return [
            AssigneeOption(
                username=u.username,
                display_name=u.display_name,
                role=u.role,
                email=u.email,
            )
            for u in get_all_users()
            if u.is_active
        ]

    @staticmethod
    def lookup_customers(
        source_type: Optional[str] = None,
        q: Optional[str] = None,
        batch_id: Optional[str] = None,
        limit: int = 25,
        storage: Optional[ImportStorage] = None,
    ) -> List[CustomerLookupItem]:
        store = storage or get_import_storage()
        results: List[CustomerLookupItem] = []
        search = (q or "").strip().lstrip("#").lower()

        if source_type in (None, "", "all", "baseline"):
            df = get_db().get_cohort()
            if search:
                mask = (
                    df["organization_id"].astype(str).str.contains(search, regex=False)
                    | df["industry"].str.lower().str.contains(search, regex=False)
                    | df["plan_tier"].str.lower().str.contains(search, regex=False)
                )
                df = df[mask]
            df = df.sort_values(by=["predicted_churn_probability", "organization_id"], ascending=[False, True]).head(limit)
            for _, r in df.iterrows():
                org_id = int(r["organization_id"])
                ind = str(r["industry"]).title()
                plan = str(r["plan_tier"]).title()
                prob = float(r["predicted_churn_probability"])
                rev = float(r["historical_paid_revenue"])
                results.append(
                    CustomerLookupItem(
                        source_type="baseline",
                        organization_id=org_id,
                        batch_id=None,
                        prediction_run_id=None,
                        industry=ind,
                        plan_tier=plan,
                        historical_paid_revenue=rev,
                        historical_paid_revenue_formatted=f"${rev:,.0f}",
                        predicted_churn_probability=round(prob, 4),
                        churn_probability_pct=f"{prob * 100:.1f}%",
                        risk_category=str(r["risk_category"]),
                        display_label=f"Org #{org_id} · {ind} ({plan}) · Baseline Cohort · {prob * 100:.1f}% Risk",
                    )
                )

        if source_type in (None, "", "all", "imported"):
            with store._lock:
                con = store.connect()
                try:
                    imp_rows = con.execute(
                        """
                        SELECT c.organization_id, c.batch_id, c.industry, c.plan_tier, c.historical_paid_revenue
                        FROM imported_customers c
                        ORDER BY c.imported_at DESC, c.organization_id ASC
                        """
                    ).fetchall()
                    pred_rows = con.execute(
                        """
                        SELECT pr.batch_id, pr.organization_id, pr.run_id, pr.predicted_churn_probability, pr.risk_category
                        FROM prediction_results pr
                        INNER JOIN (
                            SELECT batch_id, run_id,
                                   ROW_NUMBER() OVER (PARTITION BY batch_id ORDER BY executed_at DESC) AS rn
                            FROM prediction_runs
                            WHERE status = 'Completed'
                              AND COALESCE(source_type, 'imported') = 'imported'
                        ) latest ON pr.run_id = latest.run_id AND latest.rn = 1
                        """
                    ).fetchall()
                finally:
                    con.close()

            latest_pred: Dict[Tuple[str, int], Tuple[str, float, str]] = {
                (r[0], int(r[1])): (r[2], float(r[3]), str(r[4]))
                for r in pred_rows
            }

            matched_imp = []
            for org_id, b_id, ind, plan, rev in imp_rows:
                if batch_id and b_id != batch_id:
                    continue
                org_i = int(org_id)
                ind_s = str(ind).title() if ind else "Unknown"
                plan_s = str(plan).title() if plan else "Unknown"
                if search and not (
                    search in str(org_i)
                    or search in ind_s.lower()
                    or search in plan_s.lower()
                    or search in b_id.lower()
                ):
                    continue
                pred_info = latest_pred.get((b_id, org_i))
                rev_f = None if rev is None else float(rev)
                matched_imp.append(
                    CustomerLookupItem(
                        source_type="imported",
                        organization_id=org_i,
                        batch_id=b_id,
                        prediction_run_id=pred_info[0] if pred_info else None,
                        industry=ind_s,
                        plan_tier=plan_s,
                        historical_paid_revenue=rev_f,
                        historical_paid_revenue_formatted=_fmt_rev(rev_f),
                        predicted_churn_probability=round(pred_info[1], 4) if pred_info else None,
                        churn_probability_pct=f"{pred_info[1] * 100:.1f}%" if pred_info else None,
                        risk_category=pred_info[2] if pred_info else None,
                        display_label=(
                            f"Org #{org_i} · {ind_s} ({plan_s}) · Imported ({b_id})"
                            + (f" · {pred_info[1] * 100:.1f}% ({pred_info[2]})" if pred_info else "")
                        ),
                    )
                )
                if len(matched_imp) >= limit:
                    break
            results.extend(matched_imp)

        return results[: limit * 2]

    @staticmethod
    def _validate_references_and_assignee(
        req: CreateTaskRequest,
        store: ImportStorage,
    ) -> Tuple[Optional[str], Optional[str]]:
        """
        Validates assignee and source-aware customer/batch/prediction references.
        Returns normalized (batch_id, prediction_run_id).
        """
        assignee = get_user(req.assigned_to.strip())
        if not assignee or not assignee.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assigned user '{req.assigned_to}' is not an active authorized RetentionPilot AI user.",
            )

        clean_batch = req.batch_id.strip() if req.batch_id and req.batch_id.strip() else None
        clean_run = req.prediction_run_id.strip() if req.prediction_run_id and req.prediction_run_id.strip() else None

        if req.source_type == "baseline":
            if clean_batch is not None or clean_run is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Tasks for baseline customers must not include batch_id or prediction_run_id.",
                )
            df = get_db().get_cohort()
            if df[df["organization_id"] == int(req.organization_id)].empty:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Baseline Organization #{req.organization_id} was not found in the canonical 1,918 cohort.",
                )
            return None, None

        # Imported customer verification
        if not clean_batch:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tasks for imported customers require a valid batch_id.",
            )

        with store._lock:
            con = store.connect()
            try:
                batch_row = con.execute(
                    "SELECT batch_id FROM import_batches WHERE batch_id = ?",
                    [clean_batch],
                ).fetchone()
                if not batch_row:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Import batch '{clean_batch}' was not found.",
                    )

                cust_row = con.execute(
                    "SELECT organization_id FROM imported_customers WHERE batch_id = ? AND organization_id = ?",
                    [clean_batch, int(req.organization_id)],
                ).fetchone()
                if not cust_row:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Organization #{req.organization_id} does not exist in import batch '{clean_batch}'.",
                    )

                if clean_run:
                    run_row = con.execute(
                        "SELECT batch_id FROM prediction_runs WHERE run_id = ?",
                        [clean_run],
                    ).fetchone()
                    if not run_row:
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail=f"Prediction run '{clean_run}' was not found.",
                        )
                    if run_row[0] != clean_batch:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Prediction run '{clean_run}' belongs to batch '{run_row[0]}', not '{clean_batch}'.",
                        )
                    pred_row = con.execute(
                        "SELECT prediction_id FROM prediction_results WHERE run_id = ? AND organization_id = ?",
                        [clean_run, int(req.organization_id)],
                    ).fetchone()
                    if not pred_row:
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail=f"Organization #{req.organization_id} has no stored result in prediction run '{clean_run}'.",
                        )
            finally:
                con.close()

        return clean_batch, clean_run

    @classmethod
    def create_task(
        cls,
        req: CreateTaskRequest,
        created_by: str,
        storage: Optional[ImportStorage] = None,
    ) -> RetentionTaskRow:
        store = storage or get_import_storage()
        clean_title = req.title.strip()
        if len(clean_title) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task title cannot be blank.")

        clean_batch, clean_run = cls._validate_references_and_assignee(req, store)

        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
        task_id = f"TASK-{now_dt.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        clean_desc = req.description.strip() if req.description and req.description.strip() else None

        task_payload = {
            "task_id": task_id,
            "source_type": req.source_type,
            "organization_id": int(req.organization_id),
            "batch_id": clean_batch,
            "prediction_run_id": clean_run,
            "title": clean_title,
            "description": clean_desc,
            "task_type": req.task_type,
            "priority": req.priority,
            "status": "Pending",
            "assigned_to": req.assigned_to.strip(),
            "created_by": created_by,
            "due_date": req.due_date,
            "outcome": None,
            "created_at": now_dt,
            "updated_at": now_dt,
            "completed_at": None,
        }

        with store._lock:
            con = store.connect()
            try:
                con.begin()
                try:
                    cls._insert_task_row(con, task_payload)
                    con.commit()
                except Exception as exc:
                    con.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Failed to create retention task (rolled back): {exc}",
                    )
            finally:
                con.close()

        return cls._hydrate_single_task(task_id, store)

    @staticmethod
    def _insert_task_row(con, t: Dict[str, Any]) -> None:
        con.execute(
            """
            INSERT INTO retention_tasks (
                task_id, source_type, organization_id, batch_id, prediction_run_id,
                title, description, task_type, priority, status,
                assigned_to, created_by, due_date, outcome,
                created_at, updated_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                t["task_id"],
                t["source_type"],
                t["organization_id"],
                t["batch_id"],
                t["prediction_run_id"],
                t["title"],
                t["description"],
                t["task_type"],
                t["priority"],
                t["status"],
                t["assigned_to"],
                t["created_by"],
                t["due_date"],
                t["outcome"],
                t["created_at"],
                t["updated_at"],
                t["completed_at"],
            ],
        )

    @classmethod
    def _load_all_hydrated_tasks(
        cls,
        store: ImportStorage,
        as_of_date: Optional[date] = None,
    ) -> List[RetentionTaskRow]:
        with store._lock:
            con = store.connect()
            try:
                rows = con.execute(
                    """
                    SELECT t.task_id, t.source_type, t.organization_id, t.batch_id, t.prediction_run_id,
                           t.title, t.description, t.task_type, t.priority, t.status,
                           t.assigned_to, t.created_by, t.due_date, t.outcome,
                           t.created_at, t.updated_at, t.completed_at,
                           COALESCE(ic.cnt, 0) AS interaction_count
                    FROM retention_tasks t
                    LEFT JOIN (
                        SELECT task_id, COUNT(*) AS cnt
                        FROM customer_interactions
                        GROUP BY task_id
                    ) ic ON t.task_id = ic.task_id
                    ORDER BY t.created_at DESC
                    """
                ).fetchall()

                imp_meta_rows = con.execute(
                    """
                    SELECT batch_id, organization_id, industry, plan_tier, historical_paid_revenue
                    FROM imported_customers
                    """
                ).fetchall()
            finally:
                con.close()

        # Baseline lookup map (strictly separate from imported)
        base_df = get_db().get_cohort()
        base_map: Dict[int, Tuple[str, str, float]] = {
            int(r["organization_id"]): (
                str(r["industry"]).title(),
                str(r["plan_tier"]).title(),
                float(r["historical_paid_revenue"]),
            )
            for _, r in base_df.iterrows()
        }
        imp_map: Dict[Tuple[str, int], Tuple[Optional[str], Optional[str], Optional[float]]] = {
            (str(b), int(o)): (
                str(ind).title() if ind else None,
                str(pl).title() if pl else None,
                None if rev is None else float(rev),
            )
            for b, o, ind, pl, rev in imp_meta_rows
        }

        tasks: List[RetentionTaskRow] = []
        for r in rows:
            (
                t_id, src, org_id, b_id, r_id, title, desc, t_type, prio, st,
                assignee, creator, due_d, outcome, c_at, u_at, comp_at, int_cnt
            ) = r
            org_i = int(org_id)
            due_dt = _parse_date(due_d)
            overdue = _is_overdue(str(st), due_dt, as_of_date)

            if src == "baseline":
                meta = base_map.get(org_i)
                ind_s = meta[0] if meta else None
                plan_s = meta[1] if meta else None
                rev_s = _fmt_rev(meta[2]) if meta else None
            else:
                meta = imp_map.get((str(b_id), org_i))
                ind_s = meta[0] if meta else None
                plan_s = meta[1] if meta else None
                rev_s = _fmt_rev(meta[2]) if meta else None

            tasks.append(
                RetentionTaskRow(
                    task_id=str(t_id),
                    source_type=src,
                    organization_id=org_i,
                    batch_id=b_id,
                    prediction_run_id=r_id,
                    title=str(title),
                    description=desc,
                    task_type=str(t_type),
                    priority=str(prio),
                    status=str(st),
                    assigned_to=str(assignee),
                    assigned_to_name=_display_name_for(str(assignee)),
                    created_by=str(creator),
                    created_by_name=_display_name_for(str(creator)),
                    due_date=due_dt.isoformat(),
                    is_overdue=overdue,
                    outcome=outcome,
                    created_at=pd.Timestamp(c_at).strftime("%Y-%m-%d %H:%M:%S UTC"),
                    updated_at=pd.Timestamp(u_at).strftime("%Y-%m-%d %H:%M:%S UTC"),
                    completed_at=pd.Timestamp(comp_at).strftime("%Y-%m-%d %H:%M:%S UTC") if comp_at else None,
                    interaction_count=int(int_cnt),
                    customer_industry=ind_s,
                    customer_plan_tier=plan_s,
                    historical_paid_revenue_formatted=rev_s,
                )
            )
        return tasks

    @classmethod
    def _hydrate_single_task(
        cls,
        task_id: str,
        store: ImportStorage,
        as_of_date: Optional[date] = None,
    ) -> RetentionTaskRow:
        all_tasks = cls._load_all_hydrated_tasks(store, as_of_date=as_of_date)
        for t in all_tasks:
            if t.task_id == task_id:
                return t
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Retention task '{task_id}' not found.")

    @classmethod
    def list_tasks(
        cls,
        search: Optional[str] = None,
        status_filter: Optional[str] = None,
        priority: Optional[str] = None,
        assigned_to: Optional[str] = None,
        source_type: Optional[str] = None,
        due_filter: Optional[str] = None,
        sort_by: str = "due_date",
        sort_order: str = "asc",
        page: int = 1,
        page_size: int = 20,
        as_of_date: Optional[date] = None,
        storage: Optional[ImportStorage] = None,
    ) -> TaskListResponse:
        store = storage or get_import_storage()
        tasks = cls._load_all_hydrated_tasks(store, as_of_date=as_of_date)
        today = as_of_date or date.today()

        # Combined filters
        if status_filter and status_filter.lower() != "all":
            tasks = [t for t in tasks if t.status.lower() == status_filter.strip().lower()]
        if priority and priority.lower() != "all":
            tasks = [t for t in tasks if t.priority.lower() == priority.strip().lower()]
        if assigned_to and assigned_to.lower() != "all":
            tasks = [t for t in tasks if t.assigned_to.lower() == assigned_to.strip().lower()]
        if source_type and source_type.lower() != "all":
            tasks = [t for t in tasks if t.source_type.lower() == source_type.strip().lower()]
        if due_filter and due_filter.lower() != "all":
            df_l = due_filter.strip().lower()
            if df_l == "overdue":
                tasks = [t for t in tasks if t.is_overdue]
            elif df_l == "due_today":
                tasks = [t for t in tasks if t.status not in TERMINAL_STATUSES and _parse_date(t.due_date) == today]
            elif df_l == "upcoming":
                tasks = [t for t in tasks if t.status not in TERMINAL_STATUSES and _parse_date(t.due_date) >= today]

        q = (search or "").strip().lstrip("#").lower()
        if q:
            tasks = [
                t
                for t in tasks
                if (
                    q in t.task_id.lower()
                    or q in t.title.lower()
                    or (t.description and q in t.description.lower())
                    or q in str(t.organization_id)
                    or (t.customer_industry and q in t.customer_industry.lower())
                    or (t.batch_id and q in t.batch_id.lower())
                )
            ]

        reverse = (sort_order or "asc").lower() == "desc"
        if sort_by == "priority":
            tasks.sort(key=lambda t: (PRIORITY_RANK.get(t.priority, 0), t.due_date), reverse=reverse)
        elif sort_by == "status":
            tasks.sort(key=lambda t: (STATUS_RANK.get(t.status, 0), t.due_date), reverse=reverse)
        elif sort_by == "organization_id":
            tasks.sort(key=lambda t: (t.organization_id, t.created_at), reverse=reverse)
        elif sort_by == "created_at":
            tasks.sort(key=lambda t: (t.created_at, t.task_id), reverse=reverse)
        else:  # default due_date
            tasks.sort(key=lambda t: (t.due_date, t.task_id), reverse=reverse)

        total = len(tasks)
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        safe_page = max(1, page)
        start = (safe_page - 1) * page_size
        page_items = tasks[start : start + page_size]

        return TaskListResponse(
            items=page_items,
            total=total,
            page=safe_page,
            page_size=page_size,
            total_pages=total_pages,
            active_filters={
                "search": search,
                "status": status_filter,
                "priority": priority,
                "assigned_to": assigned_to,
                "source_type": source_type,
                "due_filter": due_filter,
                "sort_by": sort_by,
                "sort_order": sort_order,
            },
        )

    @classmethod
    def get_dashboard_metrics(
        cls,
        as_of_date: Optional[date] = None,
        storage: Optional[ImportStorage] = None,
    ) -> ActionDashboardMetricsResponse:
        store = storage or get_import_storage()
        tasks = cls._load_all_hydrated_tasks(store, as_of_date=as_of_date)

        pending = sum(1 for t in tasks if t.status == "Pending")
        in_progress = sum(1 for t in tasks if t.status == "In Progress")
        contacted = sum(1 for t in tasks if t.status == "Contacted")
        resolved = sum(1 for t in tasks if t.status == "Resolved")
        unsuccessful = sum(1 for t in tasks if t.status == "Unsuccessful")
        open_tasks = pending + in_progress + contacted
        overdue = sum(1 for t in tasks if t.is_overdue)
        on_track_open = open_tasks - overdue
        completed_total = resolved + unsuccessful

        kpis = ActionKPIs(
            total_open_tasks=open_tasks,
            pending_tasks=pending,
            in_progress_tasks=in_progress,
            contacted_tasks=contacted,
            overdue_tasks=overdue,
            resolved_tasks=resolved,
            unsuccessful_tasks=unsuccessful,
            total_tasks=len(tasks),
        )

        status_distribution = [
            ChartCountSegment(name=st, value=sum(1 for t in tasks if t.status == st), color=STATUS_COLORS[st])
            for st in ALL_STATUSES
        ]

        priority_distribution = [
            ChartCountSegment(name=pr, value=sum(1 for t in tasks if t.priority == pr), color=PRIORITY_COLORS[pr])
            for pr in ALL_PRIORITIES
        ]

        workload_list: List[AssigneeWorkloadItem] = []
        for u in cls.list_assignees():
            u_tasks = [t for t in tasks if t.assigned_to == u.username]
            u_open = sum(1 for t in u_tasks if t.status not in TERMINAL_STATUSES)
            u_over = sum(1 for t in u_tasks if t.is_overdue)
            u_comp = sum(1 for t in u_tasks if t.status in TERMINAL_STATUSES)
            workload_list.append(
                AssigneeWorkloadItem(
                    username=u.username,
                    display_name=u.display_name,
                    open=u_open,
                    overdue=u_over,
                    completed=u_comp,
                    total=len(u_tasks),
                )
            )

        overdue_distribution = [
            ChartCountSegment(name="Overdue (Open)", value=overdue, color=PALETTE["red"]),
            ChartCountSegment(name="On Track (Open)", value=on_track_open, color=PALETTE["bright_blue"]),
            ChartCountSegment(name="Completed", value=completed_total, color=PALETTE["teal"]),
        ]

        return ActionDashboardMetricsResponse(
            kpis=kpis,
            status_distribution=status_distribution,
            priority_distribution=priority_distribution,
            workload_by_assignee=workload_list,
            overdue_distribution=overdue_distribution,
        )

    @classmethod
    def get_task_detail(
        cls,
        task_id: str,
        as_of_date: Optional[date] = None,
        storage: Optional[ImportStorage] = None,
    ) -> RetentionTaskDetailResponse:
        store = storage or get_import_storage()
        task = cls._hydrate_single_task(task_id, store, as_of_date=as_of_date)

        # Fetch source-strict customer snapshot (never merge baseline & imported!)
        if task.source_type == "baseline":
            df = get_db().get_enriched_customers()
            match = df[df["organization_id"] == task.organization_id]
            if match.empty:
                raise HTTPException(status_code=404, detail=f"Baseline Organization #{task.organization_id} missing.")
            row = match.iloc[0]
            hist_rev = float(row["historical_paid_revenue"])
            prob = float(row["predicted_churn_probability"])
            customer = TaskCustomerSnapshot(
                source_type="baseline",
                source_label="Canonical Baseline Cohort (1,918 Organizations)",
                organization_id=task.organization_id,
                batch_id=None,
                batch_filename=None,
                industry=str(row["industry"]).title(),
                plan_tier=str(row["plan_tier"]).title(),
                country=str(row["country"]),
                employee_band=str(row["employee_band"]),
                customer_tenure_days=int(row["customer_tenure_days"]),
                subscription_age_days=int(row["subscription_age_days"]),
                historical_paid_revenue=hist_rev,
                historical_paid_revenue_formatted=f"${hist_rev:,.0f}",
                revenue_note=(
                    "Historical Paid Revenue reflects cumulative past collections as of 30-Sep-2025. "
                    "It is NOT predicted Customer Lifetime Value (CLV)."
                ),
            )
            linked_prediction = TaskLinkedPrediction(
                run_id="BASELINE-SNAPSHOT-20250930",
                batch_id="CANONICAL-1918",
                predicted_churn_probability=round(prob, 4),
                churn_probability_pct=f"{prob * 100:.1f}%",
                risk_category=f"{row['risk_category']} Risk",
                predicted_at="2025-09-30 Snapshot",
                estimate_note=(
                    "Statistical churn estimate from active model gradient_boosting_initial.pkl — not a guaranteed cancellation."
                ),
            )
        else:
            with store._lock:
                con = store.connect()
                try:
                    c_row = con.execute(
                        """
                        SELECT c.industry, c.plan_tier, c.country, c.employee_band,
                               c.customer_tenure_days, c.subscription_age_days,
                               c.historical_paid_revenue, b.filename
                        FROM imported_customers c
                        LEFT JOIN import_batches b ON c.batch_id = b.batch_id
                        WHERE c.batch_id = ? AND c.organization_id = ?
                        """,
                        [task.batch_id, task.organization_id],
                    ).fetchone()
                    if not c_row:
                        raise HTTPException(
                            status_code=404,
                            detail=f"Imported Organization #{task.organization_id} missing in batch '{task.batch_id}'.",
                        )

                    p_row = None
                    if task.prediction_run_id:
                        p_row = con.execute(
                            """
                            SELECT run_id, batch_id, predicted_churn_probability, risk_category, predicted_at
                            FROM prediction_results
                            WHERE run_id = ? AND organization_id = ?
                            """,
                            [task.prediction_run_id, task.organization_id],
                        ).fetchone()
                finally:
                    con.close()

            ind, plan, ctry, emp, ten_d, sub_d, hist_rev, fname = c_row
            rev_f = None if hist_rev is None else float(hist_rev)
            customer = TaskCustomerSnapshot(
                source_type="imported",
                source_label=f"Imported Batch ({task.batch_id})",
                organization_id=task.organization_id,
                batch_id=task.batch_id,
                batch_filename=fname,
                industry=str(ind).title() if ind else None,
                plan_tier=str(plan).title() if plan else None,
                country=ctry,
                employee_band=emp,
                customer_tenure_days=None if ten_d is None else int(ten_d),
                subscription_age_days=None if sub_d is None else int(sub_d),
                historical_paid_revenue=rev_f,
                historical_paid_revenue_formatted=_fmt_rev(rev_f),
                revenue_note=(
                    "Historical Paid Revenue (when supplied in CSV) reflects past billed collections only, "
                    "and is NOT predicted Customer Lifetime Value (CLV)."
                ),
            )
            linked_prediction = None
            if p_row:
                prob = float(p_row[2])
                linked_prediction = TaskLinkedPrediction(
                    run_id=str(p_row[0]),
                    batch_id=str(p_row[1]),
                    predicted_churn_probability=prob,
                    churn_probability_pct=f"{prob * 100:.2f}%",
                    risk_category=str(p_row[3]),
                    predicted_at=pd.Timestamp(p_row[4]).strftime("%Y-%m-%d %H:%M:%S UTC"),
                    estimate_note=(
                        "Statistical churn probability from isolated Phase 4 prediction run — not a guaranteed cancellation."
                    ),
                )

        interactions = cls.list_interactions(task_id, storage=store)
        return RetentionTaskDetailResponse(
            task=task,
            customer=customer,
            linked_prediction=linked_prediction,
            interactions=interactions,
        )

    @classmethod
    def update_task(
        cls,
        task_id: str,
        req: UpdateTaskRequest,
        storage: Optional[ImportStorage] = None,
    ) -> RetentionTaskRow:
        store = storage or get_import_storage()
        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)

        with store._lock:
            con = store.connect()
            try:
                row = con.execute(
                    "SELECT title, description, task_type, priority, due_date FROM retention_tasks WHERE task_id = ?",
                    [task_id],
                ).fetchone()
                if not row:
                    raise HTTPException(status_code=404, detail=f"Retention task '{task_id}' not found.")

                new_title = req.title.strip() if req.title is not None else row[0]
                if len(new_title) < 2:
                    raise HTTPException(status_code=400, detail="Task title cannot be blank.")
                new_desc = (req.description.strip() or None) if req.description is not None else row[1]
                new_type = req.task_type or row[2]
                new_prio = req.priority or row[3]
                new_due = req.due_date or row[4]

                con.begin()
                try:
                    con.execute(
                        """
                        UPDATE retention_tasks
                        SET title = ?, description = ?, task_type = ?, priority = ?, due_date = ?, updated_at = ?
                        WHERE task_id = ?
                        """,
                        [new_title, new_desc, new_type, new_prio, new_due, now_dt, task_id],
                    )
                    con.commit()
                except Exception as exc:
                    con.rollback()
                    raise HTTPException(status_code=500, detail=f"Failed to update task: {exc}")
            finally:
                con.close()

        return cls._hydrate_single_task(task_id, store)

    @classmethod
    def update_task_status(
        cls,
        task_id: str,
        req: UpdateTaskStatusRequest,
        storage: Optional[ImportStorage] = None,
    ) -> RetentionTaskRow:
        store = storage or get_import_storage()
        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
        clean_outcome = req.outcome.strip() if req.outcome and req.outcome.strip() else None

        with store._lock:
            con = store.connect()
            try:
                row = con.execute(
                    "SELECT status, outcome FROM retention_tasks WHERE task_id = ?",
                    [task_id],
                ).fetchone()
                if not row:
                    raise HTTPException(status_code=404, detail=f"Retention task '{task_id}' not found.")

                current_status, existing_outcome = str(row[0]), row[1]

                if current_status in TERMINAL_STATUSES and req.status != current_status:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Task '{task_id}' is already in terminal status '{current_status}' and cannot revert.",
                    )

                final_outcome = clean_outcome if clean_outcome is not None else existing_outcome
                if req.status in TERMINAL_STATUSES and not final_outcome:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"A retention outcome is required before setting status to '{req.status}'.",
                    )

                comp_at = now_dt if req.status in TERMINAL_STATUSES else None

                con.begin()
                try:
                    con.execute(
                        """
                        UPDATE retention_tasks
                        SET status = ?, outcome = ?, updated_at = ?, completed_at = ?
                        WHERE task_id = ?
                        """,
                        [req.status, final_outcome, now_dt, comp_at, task_id],
                    )
                    con.commit()
                except Exception as exc:
                    con.rollback()
                    raise HTTPException(status_code=500, detail=f"Status update failed (rolled back): {exc}")
            finally:
                con.close()

        return cls._hydrate_single_task(task_id, store)

    @classmethod
    def reassign_task(
        cls,
        task_id: str,
        req: ReassignTaskRequest,
        storage: Optional[ImportStorage] = None,
    ) -> RetentionTaskRow:
        store = storage or get_import_storage()
        assignee = get_user(req.assigned_to.strip())
        if not assignee or not assignee.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assignee '{req.assigned_to}' is not an active authorized user.",
            )

        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
        with store._lock:
            con = store.connect()
            try:
                exists = con.execute(
                    "SELECT task_id FROM retention_tasks WHERE task_id = ?",
                    [task_id],
                ).fetchone()
                if not exists:
                    raise HTTPException(status_code=404, detail=f"Retention task '{task_id}' not found.")

                con.begin()
                try:
                    con.execute(
                        "UPDATE retention_tasks SET assigned_to = ?, updated_at = ? WHERE task_id = ?",
                        [assignee.username, now_dt, task_id],
                    )
                    con.commit()
                except Exception as exc:
                    con.rollback()
                    raise HTTPException(status_code=500, detail=f"Reassignment failed (rolled back): {exc}")
            finally:
                con.close()

        return cls._hydrate_single_task(task_id, store)

    @classmethod
    def add_interaction(
        cls,
        task_id: str,
        req: CreateInteractionRequest,
        created_by: str,
        storage: Optional[ImportStorage] = None,
    ) -> CustomerInteractionRow:
        store = storage or get_import_storage()
        clean_notes = req.notes.strip()
        if not clean_notes:
            raise HTTPException(status_code=400, detail="Interaction notes cannot be empty.")

        now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
        int_dt = req.interaction_date.replace(tzinfo=None) if req.interaction_date else now_dt
        interaction_id = f"INT-{now_dt.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        with store._lock:
            con = store.connect()
            try:
                exists = con.execute(
                    "SELECT task_id FROM retention_tasks WHERE task_id = ?",
                    [task_id],
                ).fetchone()
                if not exists:
                    raise HTTPException(status_code=404, detail=f"Retention task '{task_id}' not found.")

                con.begin()
                try:
                    cls._insert_interaction_row(
                        con,
                        {
                            "interaction_id": interaction_id,
                            "task_id": task_id,
                            "interaction_type": req.interaction_type,
                            "interaction_date": int_dt,
                            "notes": clean_notes,
                            "created_by": created_by,
                            "created_at": now_dt,
                        },
                    )
                    con.execute(
                        "UPDATE retention_tasks SET updated_at = ? WHERE task_id = ?",
                        [now_dt, task_id],
                    )
                    con.commit()
                except Exception as exc:
                    con.rollback()
                    raise HTTPException(status_code=500, detail=f"Failed to save interaction (rolled back): {exc}")
            finally:
                con.close()

        return CustomerInteractionRow(
            interaction_id=interaction_id,
            task_id=task_id,
            interaction_type=req.interaction_type,
            interaction_date=pd.Timestamp(int_dt).strftime("%Y-%m-%d %H:%M:%S UTC"),
            notes=clean_notes,
            created_by=created_by,
            created_by_name=_display_name_for(created_by),
            created_at=now_dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    @staticmethod
    def _insert_interaction_row(con, payload: Dict[str, Any]) -> None:
        con.execute(
            """
            INSERT INTO customer_interactions (
                interaction_id, task_id, interaction_type,
                interaction_date, notes, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                payload["interaction_id"],
                payload["task_id"],
                payload["interaction_type"],
                payload["interaction_date"],
                payload["notes"],
                payload["created_by"],
                payload["created_at"],
            ],
        )

    @staticmethod
    def list_interactions(
        task_id: str,
        storage: Optional[ImportStorage] = None,
    ) -> List[CustomerInteractionRow]:
        store = storage or get_import_storage()
        with store._lock:
            con = store.connect()
            try:
                exists = con.execute(
                    "SELECT task_id FROM retention_tasks WHERE task_id = ?",
                    [task_id],
                ).fetchone()
                if not exists:
                    raise HTTPException(status_code=404, detail=f"Retention task '{task_id}' not found.")

                rows = con.execute(
                    """
                    SELECT interaction_id, task_id, interaction_type,
                           interaction_date, notes, created_by, created_at
                    FROM customer_interactions
                    WHERE task_id = ?
                    ORDER BY interaction_date ASC, created_at ASC
                    """,
                    [task_id],
                ).fetchall()
            finally:
                con.close()

        return [
            CustomerInteractionRow(
                interaction_id=str(r[0]),
                task_id=str(r[1]),
                interaction_type=str(r[2]),
                interaction_date=pd.Timestamp(r[3]).strftime("%Y-%m-%d %H:%M:%S UTC"),
                notes=str(r[4]),
                created_by=str(r[5]),
                created_by_name=_display_name_for(str(r[5])),
                created_at=pd.Timestamp(r[6]).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )
            for r in rows
        ]
