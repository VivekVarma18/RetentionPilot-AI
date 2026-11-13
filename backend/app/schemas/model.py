from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class ModelConfig(BaseModel):
    algorithm: str
    library: str
    n_estimators: int
    learning_rate: float
    max_depth: int
    random_state: int
    class_weight: str
    train_split_pct: str
    test_split_pct: str
    total_samples: int
    train_samples: int
    test_samples: int
    total_features_raw: int
    total_features_processed: int
    categorical_features: List[str]
    numeric_features: List[str]

class PerformanceKPIs(BaseModel):
    accuracy: float
    accuracy_pct: str
    precision: float
    precision_pct: str
    recall: float
    recall_pct: str
    f1_score: float
    f1_score_pct: str
    roc_auc: float
    roc_auc_pct: str
    pr_auc: float
    pr_auc_pct: str

class ConfusionMatrixData(BaseModel):
    true_negative: int
    false_positive: int
    false_negative: int
    true_positive: int
    total_test_samples: int
    actual_retained: int
    actual_churned: int
    predicted_retained: int
    predicted_churned: int
    test_churn_rate_pct: str

class FeatureImportanceItem(BaseModel):
    rank: int
    feature: str
    display_name: str
    importance: float
    importance_pct: str
    category: str
    direction_of_impact: str
    business_meaning: str

class TradeoffAnalysis(BaseModel):
    recall_priority: str
    false_positive_impact: str
    false_negative_impact: str
    optimal_operational_strategy: str

class ModelPerformanceResponse(BaseModel):
    config: ModelConfig
    kpis: PerformanceKPIs
    confusion_matrix: ConfusionMatrixData
    top_features: List[FeatureImportanceItem]
    tradeoff_analysis: TradeoffAnalysis
    shap_images: Dict[str, str]
    interpretations: Dict[str, str]
