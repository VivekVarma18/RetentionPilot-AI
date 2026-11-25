"""Pydantic schemas for RetentionPilot AI Phase 5: Retention Action Center."""
from datetime import date, datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

SourceType = Literal["baseline", "imported"]
TaskType = Literal[
    "Follow-up Call",
    "Email Outreach",
    "Renewal Discussion",
    "Payment Issue",
    "Product Engagement",
    "Customer Feedback",
    "Other",
]
TaskPriority = Literal["High", "Medium", "Low"]
TaskStatus = Literal["Pending", "In Progress", "Contacted", "Resolved", "Unsuccessful"]
InteractionType = Literal["Call", "Email", "Meeting", "Other"]


class AssigneeOption(BaseModel):
    username: str
    display_name: str
    role: str
    email: str


class CustomerLookupItem(BaseModel):
    source_type: SourceType
    organization_id: int
    batch_id: Optional[str] = None
    prediction_run_id: Optional[str] = None
    industry: Optional[str] = None
    plan_tier: Optional[str] = None
    historical_paid_revenue: Optional[float] = None
    historical_paid_revenue_formatted: Optional[str] = None
    predicted_churn_probability: Optional[float] = None
    churn_probability_pct: Optional[str] = None
    risk_category: Optional[str] = None
    display_label: str


class CreateTaskRequest(BaseModel):
    source_type: SourceType
    organization_id: int = Field(..., gt=0)
    batch_id: Optional[str] = None
    prediction_run_id: Optional[str] = None
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(None, max_length=2000)
    task_type: TaskType
    priority: TaskPriority
    assigned_to: str = Field(..., min_length=1, max_length=100)
    due_date: date


class UpdateTaskRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=200)
    description: Optional[str] = Field(None, max_length=2000)
    task_type: Optional[TaskType] = None
    priority: Optional[TaskPriority] = None
    due_date: Optional[date] = None


class UpdateTaskStatusRequest(BaseModel):
    status: TaskStatus
    outcome: Optional[str] = Field(None, max_length=1000)


class ReassignTaskRequest(BaseModel):
    assigned_to: str = Field(..., min_length=1, max_length=100)


class CreateInteractionRequest(BaseModel):
    interaction_type: InteractionType
    interaction_date: Optional[datetime] = None
    notes: str = Field(..., min_length=1, max_length=2000)


class CustomerInteractionRow(BaseModel):
    interaction_id: str
    task_id: str
    interaction_type: str
    interaction_date: str
    notes: str
    created_by: str
    created_by_name: str
    created_at: str


class RetentionTaskRow(BaseModel):
    task_id: str
    source_type: SourceType
    organization_id: int
    batch_id: Optional[str] = None
    prediction_run_id: Optional[str] = None
    title: str
    description: Optional[str] = None
    task_type: str
    priority: str
    status: str
    assigned_to: str
    assigned_to_name: str
    created_by: str
    created_by_name: str
    due_date: str
    is_overdue: bool
    outcome: Optional[str] = None
    created_at: str
    updated_at: str
    completed_at: Optional[str] = None
    interaction_count: int = 0
    customer_industry: Optional[str] = None
    customer_plan_tier: Optional[str] = None
    historical_paid_revenue_formatted: Optional[str] = None


class TaskCustomerSnapshot(BaseModel):
    source_type: SourceType
    source_label: str
    organization_id: int
    batch_id: Optional[str] = None
    batch_filename: Optional[str] = None
    industry: Optional[str] = None
    plan_tier: Optional[str] = None
    country: Optional[str] = None
    employee_band: Optional[str] = None
    customer_tenure_days: Optional[int] = None
    subscription_age_days: Optional[int] = None
    historical_paid_revenue: Optional[float] = None
    historical_paid_revenue_formatted: Optional[str] = None
    revenue_note: str


class TaskLinkedPrediction(BaseModel):
    run_id: str
    batch_id: str
    predicted_churn_probability: float
    churn_probability_pct: str
    risk_category: str
    predicted_at: str
    estimate_note: str


class RetentionTaskDetailResponse(BaseModel):
    task: RetentionTaskRow
    customer: TaskCustomerSnapshot
    linked_prediction: Optional[TaskLinkedPrediction] = None
    interactions: List[CustomerInteractionRow]


class TaskListResponse(BaseModel):
    items: List[RetentionTaskRow]
    total: int
    page: int
    page_size: int
    total_pages: int
    active_filters: Dict[str, Optional[str]]


class ActionKPIs(BaseModel):
    total_open_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    contacted_tasks: int
    overdue_tasks: int
    resolved_tasks: int
    unsuccessful_tasks: int
    total_tasks: int


class ChartCountSegment(BaseModel):
    name: str
    value: int
    color: str


class AssigneeWorkloadItem(BaseModel):
    username: str
    display_name: str
    open: int
    overdue: int
    completed: int
    total: int


class ActionDashboardMetricsResponse(BaseModel):
    kpis: ActionKPIs
    status_distribution: List[ChartCountSegment]
    priority_distribution: List[ChartCountSegment]
    workload_by_assignee: List[AssigneeWorkloadItem]
    overdue_distribution: List[ChartCountSegment]
