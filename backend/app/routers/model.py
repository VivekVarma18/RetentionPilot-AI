from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse

from app.config import SHAP_IMPORTANCE_IMG, SHAP_SUMMARY_IMG
from app.routers.auth import require_role
from app.services.model_service import ModelService
from app.schemas.model import (
    ModelPerformanceResponse,
    PerformanceKPIs,
    ConfusionMatrixData,
    FeatureImportanceItem,
)
from app.users import User

router = APIRouter(prefix="/api/model", tags=["Model Performance & Explainable AI"])

APPROVED_SHAP_ASSETS = {
    "shap_feature_importance.png": SHAP_IMPORTANCE_IMG,
    "shap_summary.png": SHAP_SUMMARY_IMG,
}


@router.get("/performance", response_model=ModelPerformanceResponse)
def get_model_performance(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns verified Model Performance and Explainable AI metrics."""
    return ModelService.get_model_performance()


@router.get("/kpis", response_model=PerformanceKPIs)
def get_model_kpis(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns the 5 core performance KPIs on the held-out test cohort."""
    summary = ModelService.get_model_performance()
    return summary.kpis


@router.get("/confusion-matrix", response_model=ConfusionMatrixData)
def get_confusion_matrix(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns the confusion matrix cell counts on the held-out test cohort."""
    summary = ModelService.get_model_performance()
    return summary.confusion_matrix


@router.get("/features", response_model=List[FeatureImportanceItem])
def get_top_features(
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """Returns ranked influential features with SHAP and tree importance."""
    summary = ModelService.get_model_performance()
    return summary.top_features


@router.get("/shap/{image_name}")
def get_approved_shap_visualization(
    image_name: str,
    _current_user: User = Depends(require_role("admin", "retention_manager")),
):
    """
    Serves strictly allowlisted SHAP explanation PNGs under authentication.
    Prevents arbitrary file or directory traversal over model/data folders.
    """
    asset_path = APPROVED_SHAP_ASSETS.get(image_name)
    if asset_path is None or not asset_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested visualization asset is not available.",
        )
    return FileResponse(path=str(asset_path), media_type="image/png")
