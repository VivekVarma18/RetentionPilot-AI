import os
from pathlib import Path
from typing import List, Tuple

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

# Isolated Read/Write Storage for Operational State & Phase 3 Data Imports
IMPORT_DATA_DIR = PROJECT_ROOT / "backend" / "data"

def get_import_db_path() -> Path:
    """Returns configured operational DuckDB path, defaulting to backend/data/imports.duckdb."""
    raw = os.environ.get("IMPORT_DB_PATH", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return IMPORT_DATA_DIR / "imports.duckdb"

IMPORT_DB_PATH = get_import_db_path()
MAX_IMPORT_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
STAGED_VALIDATION_DEFAULT_TTL_HOURS = 24


def get_staged_validation_ttl_hours(default_hours: float | None = None) -> float:
    """Returns configured staged validation TTL in hours (env STAGED_VALIDATION_TTL_HOURS overrides default)."""
    raw = os.environ.get("STAGED_VALIDATION_TTL_HOURS", "").strip()
    if raw:
        try:
            val = float(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    if default_hours is not None and default_hours > 0:
        return float(default_hours)
    return float(STAGED_VALIDATION_DEFAULT_TTL_HOURS)

# CORS Origins Configuration (AUD-05)
DEFAULT_DEV_CORS_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

def get_raw_cors_origins() -> List[str]:
    raw = os.environ.get("CORS_ALLOW_ORIGINS", "")
    return [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]

def get_cors_allow_origins() -> List[str]:
    """
    Returns explicitly allowed frontend origins parsed from CORS_ALLOW_ORIGINS.
    - Production: removes wildcard '*', defaults to [] (same-origin reverse proxy only) if unset.
    - Development: uses parsed origins if set (filtering wildcard '*'), otherwise local dev ports.
    """
    parsed = [origin for origin in get_raw_cors_origins() if origin != "*"]
    if is_production():
        return parsed
    if get_raw_cors_origins():
        return parsed
    return list(DEFAULT_DEV_CORS_ORIGINS)

# Auth Login Rate Limit Configuration (AUD-09)
def get_auth_login_rate_limit() -> Tuple[int, int]:
    """Returns (max_attempts, window_seconds) for POST /api/auth/login per IP."""
    try:
        max_attempts = max(1, int(os.environ.get("AUTH_LOGIN_RATE_LIMIT", "10").strip()))
    except ValueError:
        max_attempts = 10
    try:
        window_seconds = max(1, int(os.environ.get("AUTH_LOGIN_WINDOW_SECONDS", "60").strip()))
    except ValueError:
        window_seconds = 60
    return max_attempts, window_seconds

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
