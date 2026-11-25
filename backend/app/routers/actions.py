"""API Router for RetentionPilot AI Phase 5: Retention Action Center."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status

from app.routers.auth import require_role
from app.schemas.actions import (
    ActionDashboardMetricsResponse,
    AssigneeOption,
    CreateInteractionRequest,
    CreateTaskRequest,
    CustomerInteractionRow,
    CustomerLookupItem,
    ReassignTaskRequest,
    RetentionTaskDetailResponse,
    RetentionTaskRow,
    TaskListResponse,
    UpdateTaskRequest,
    UpdateTaskStatusRequest,
)
from app.services.action_service import ActionService
from app.users import User

router = APIRouter(prefix="/api/actions", tags=["Retention Action Center"])


@router.get("/assignees", response_model=List[AssigneeOption])
def get_eligible_assignees(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Lists active authorized RetentionPilot AI users eligible for task assignment."""
    return ActionService.list_assignees()


@router.get("/customers/lookup", response_model=List[CustomerLookupItem])
def lookup_action_customers(
    source_type: Optional[str] = Query(None, description="baseline | imported | all"),
    q: Optional[str] = Query(None, description="Search org ID, industry, plan, or batch"),
    batch_id: Optional[str] = Query(None, description="Restrict imported lookup to batch_id"),
    limit: int = Query(25, ge=1, le=50),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Source-aware lookup of baseline and imported customers for task creation."""
    return ActionService.lookup_customers(
        source_type=source_type,
        q=q,
        batch_id=batch_id,
        limit=limit,
    )


@router.get("/metrics", response_model=ActionDashboardMetricsResponse)
def get_action_dashboard_metrics(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns live task KPIs and chart breakdowns derived from operational task records."""
    return ActionService.get_dashboard_metrics()


@router.get("/tasks", response_model=TaskListResponse)
def list_retention_tasks(
    search: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = Query(None),
    assigned_to: Optional[str] = Query(None),
    source_type: Optional[str] = Query(None),
    due_filter: Optional[str] = Query(None),
    sort_by: str = Query("due_date"),
    sort_order: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Lists retention tasks with server-side search, combined filters, sorting, and pagination."""
    return ActionService.list_tasks(
        search=search,
        status_filter=status_filter,
        priority=priority,
        assigned_to=assigned_to,
        source_type=source_type,
        due_filter=due_filter,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.post("/tasks", response_model=RetentionTaskRow, status_code=status.HTTP_201_CREATED)
def create_retention_task(
    payload: CreateTaskRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Creates a retention task linked to a verified baseline or imported customer."""
    return ActionService.create_task(req=payload, created_by=current_user.username)


@router.get("/tasks/{task_id}", response_model=RetentionTaskDetailResponse)
def get_retention_task_detail(
    task_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns full task details, source-strict customer snapshot, linked prediction, and interactions."""
    return ActionService.get_task_detail(task_id)


@router.patch("/tasks/{task_id}", response_model=RetentionTaskRow)
def update_retention_task(
    task_id: str,
    payload: UpdateTaskRequest,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Updates task metadata (title, description, type, priority, due date)."""
    return ActionService.update_task(task_id=task_id, req=payload)


@router.patch("/tasks/{task_id}/status", response_model=RetentionTaskRow)
def update_retention_task_status(
    task_id: str,
    payload: UpdateTaskStatusRequest,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Updates task status with required outcome validation for Resolved/Unsuccessful."""
    return ActionService.update_task_status(task_id=task_id, req=payload)


@router.patch("/tasks/{task_id}/assign", response_model=RetentionTaskRow)
def reassign_retention_task(
    task_id: str,
    payload: ReassignTaskRequest,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Reassigns a retention task to another active authorized user."""
    return ActionService.reassign_task(task_id=task_id, req=payload)


@router.post(
    "/tasks/{task_id}/interactions",
    response_model=CustomerInteractionRow,
    status_code=status.HTTP_201_CREATED,
)
def add_task_interaction(
    task_id: str,
    payload: CreateInteractionRequest,
    current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Appends a customer interaction record to a retention task (preserves history)."""
    return ActionService.add_interaction(
        task_id=task_id,
        req=payload,
        created_by=current_user.username,
    )


@router.get("/tasks/{task_id}/interactions", response_model=List[CustomerInteractionRow])
def list_task_interactions(
    task_id: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Lists chronological customer interactions recorded for a retention task."""
    return ActionService.list_interactions(task_id=task_id)
