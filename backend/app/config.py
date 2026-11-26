import os
from pathlib import Path

# Runtime environment ("development" | "staging" | "production")
def get_app_env() -> str:
    return os.environ.get("APP_ENV", "development").strip().lower()

def is_production() -> bool:
    return get_app_env() == "production"

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BASE_DIR

# Paths to existing customer_churn_clv assets (Read-Only)
DATA_DIR = PROJECT_ROOT / "customer_churn_clv"
CSV_PRIORITIZATION = DATA_DIR / "customer_prioritization.csv"
CSV_ML = DATA_DIR / "data" / "processed" / "customer_churn_ml.csv"
DUCKDB_PATH = DATA_DIR / "customer_churn.duckdb"
MODEL_PATH = DATA_DIR / "gradient_boosting_initial.pkl"
SHAP_IMPORTANCE_IMG = DATA_DIR / "shap_feature_importance.png"
SHAP_SUMMARY_IMG = DATA_DIR / "shap_summary.png"

# Isolated Read/Write Storage for Phase 3 Data Imports (completely separate from canonical cohort)
IMPORT_DATA_DIR = PROJECT_ROOT / "backend" / "data"
IMPORT_DB_PATH = IMPORT_DATA_DIR / "imports.duckdb"
MAX_IMPORT_FILE_BYTES = 10 * 1024 * 1024  # 10 MB

# Benchmark Ground-Truth Constants (Verified from cohort)
GROUND_TRUTH = {
    "total_customers": 1918,
    "churned_customers": 386,
    "retained_customers": 1532,
    "observed_churn_rate": 0.201251,
    "high_risk_customers": 449,
    "priority1_customers": 43,
    "historical_paid_revenue": 19240623.0,
    "average_churn_probability": 0.438101,
    "priority1_revenue": 893289.0,
    "priority1_avg_churn_prob": 0.669046
}

# Approved Enterprise Palette
PALETTE = {
    "navy": "#0F172A",
    "royal_blue": "#1E3A8A",
    "bright_blue": "#3B82F6",
    "teal": "#10B981",
    "amber": "#F59E0B",
    "red": "#EF4444",
    "background": "#F8FAFC",
    "card_bg": "#FFFFFF",
    "border": "#E2E8F0",
    "text_muted": "#64748B"
}
