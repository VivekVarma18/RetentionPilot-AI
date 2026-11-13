from fastapi import APIRouter
from app.services.model_service import ModelService
from app.schemas.model import (
    ModelPerformanceResponse,
    PerformanceKPIs,
    ConfusionMatrixData,
    FeatureImportanceItem
)
from typing import List

router = APIRouter(prefix="/api/model", tags=["Model Performance & Explainable AI"])

@router.get("/performance", response_model=ModelPerformanceResponse)
def get_model_performance():
    """
    Returns full Model Performance and Explainable AI analytical data including:
    - Model architecture & configuration
    - 5 Core Performance KPIs (Accuracy, Precision, Recall, F1, ROC-AUC)
    - Confusion Matrix counts (TN, FP, FN, TP)
    - Top 15 influential features with business meanings & direction of impact
    - Strategic False Positive vs False Negative tradeoff analysis
    - Static SHAP importance & summary visual asset links
    - Rigorous methodological disclaimers
    """
    return ModelService.get_model_performance()

@router.get("/kpis", response_model=PerformanceKPIs)
def get_model_kpis():
    """Returns the 5 core performance KPIs on the held-out test cohort."""
    summary = ModelService.get_model_performance()
    return summary.kpis

@router.get("/confusion-matrix", response_model=ConfusionMatrixData)
def get_confusion_matrix():
    """Returns the confusion matrix cell counts on the held-out test cohort."""
    summary = ModelService.get_model_performance()
    return summary.confusion_matrix

@router.get("/features", response_model=List[FeatureImportanceItem])
def get_top_features():
    """Returns ranked influential features with SHAP and tree importance."""
    summary = ModelService.get_model_performance()
    return summary.top_features
