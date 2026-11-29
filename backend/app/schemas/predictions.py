"""Pydantic schemas for RetentionPilot AI Phase 4 & Phase 10B: Churn Prediction Center."""
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

PredictionSourceType = Literal["imported", "canonical"]


class PredictionBatchItem(BaseModel):
    batch_id: str
    filename: str
    uploaded_at: str
    uploaded_by: str
    total_rows: int
    valid_rows: int
    imported_rows: int
    model_ready: bool
    prediction_status: Literal["Not Run", "Predicted"]
    run_count: int
    latest_run_id: Optional[str] = None
    latest_run_at: Optional[str] = None


class PredictionBatchListResponse(BaseModel):
    batches: List[PredictionBatchItem]
    total_batches: int
    compatible_batches: int


class CompatibilityIssue(BaseModel):
    row_number: Optional[int] = None
    organization_id: Optional[int] = None
    column: str
    issue_type: Literal["missing_column", "missing_value", "invalid_numeric", "non_finite", "null_categorical"]
    message: str


class UnseenCategoryGroup(BaseModel):
    column: str
    values: List[str]


class PredictionCompatibilityResponse(BaseModel):
    batch_id: str
    filename: str
    source_type: PredictionSourceType = "imported"
    source_label: Optional[str] = None
    total_records: int
    eligible_records: int
    incompatible_records: int
    is_compatible: bool

    model_artifact: str
    model_sha256: str
    model_classes: List[int]
    positive_class: int
    required_feature_count: int
    required_features: List[str]

    missing_features: List[str]
    unexpected_columns: List[str]
    unseen_categories: List[UnseenCategoryGroup]
    issues: List[CompatibilityIssue]

    existing_runs_count: int
    latest_run_id: Optional[str] = None
    compatibility_note: str
    priority_note: str


class PredictionRunRequest(BaseModel):
    batch_id: str = Field(..., min_length=4)
    allow_rerun: bool = False
    notes: Optional[str] = Field(None, max_length=500)


class CanonicalRunRequest(BaseModel):
    allow_rerun: bool = False
    notes: Optional[str] = Field(None, max_length=500)


class PredictionRunSummary(BaseModel):
    run_id: str
    batch_id: str
    source_type: PredictionSourceType = "imported"
    source_label: Optional[str] = None
    filename: Optional[str] = None
    model_artifact: str
    model_sha256: str
    executed_at: str
    executed_by: str
    total_eligible: int
    success_count: int
    failed_count: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    avg_churn_probability: float
    avg_churn_probability_pct: str
    status: str
    notes: Optional[str] = None


class BatchPredictionSummary(BaseModel):
    batch_id: str
    source_type: PredictionSourceType = "imported"
    filename: str
    runs_count: int
    latest_run_id: str
    total_predicted: int
    high_risk: int
    medium_risk: int
    low_risk: int
    avg_churn_prob_pct: float


class PredictionHistoryResponse(BaseModel):
    runs: List[PredictionRunSummary]
    total_runs: int
    total_predictions: int
    batch_summary: List[BatchPredictionSummary]


class RiskChartSegment(BaseModel):
    name: str
    value: int
    percentage: float
    color: str
    threshold: str


class ProbabilityBucket(BaseModel):
    bucket: str
    count: int


class PredictionRunKPIs(BaseModel):
    total_predicted: int
    high_risk_customers: int
    high_risk_pct: str
    medium_risk_customers: int
    medium_risk_pct: str
    low_risk_customers: int
    low_risk_pct: str
    average_churn_probability: float
    average_churn_probability_pct: str


class PredictionRunDetailResponse(BaseModel):
    run: PredictionRunSummary
    kpis: PredictionRunKPIs
    risk_distribution: List[RiskChartSegment]
    probability_distribution: List[ProbabilityBucket]
    priority_note: str
    estimate_disclaimer: str


class PredictionResultRow(BaseModel):
    prediction_id: str
    run_id: str
    batch_id: str
    source_type: PredictionSourceType = "imported"
    organization_id: int
    industry: Optional[str] = None
    plan_tier: Optional[str] = None
    country: Optional[str] = None
    employee_band: Optional[str] = None
    customer_tenure_days: Optional[int] = None
    subscription_age_days: Optional[int] = None
    historical_paid_revenue: Optional[float] = None
    historical_paid_revenue_formatted: Optional[str] = None
    predicted_churn_probability: float
    churn_probability_pct: str
    risk_category: str
    predicted_at: str


class PredictionResultsResponse(BaseModel):
    run_id: str
    batch_id: str
    source_type: PredictionSourceType = "imported"
    source_label: Optional[str] = None
    kpis: PredictionRunKPIs
    items: List[PredictionResultRow]
    total: int
    page: int
    page_size: int
    total_pages: int
    active_filters: Dict[str, Optional[str]]
