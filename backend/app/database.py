import hashlib
import pandas as pd
import duckdb
import joblib
import logging
from typing import Optional
from app.config import (
    CSV_PRIORITIZATION,
    CSV_ML,
    DUCKDB_PATH,
    MODEL_PATH,
    SHAP_IMPORTANCE_IMG,
    SHAP_SUMMARY_IMG
)

logger = logging.getLogger("backend.database")

class DataRepository:
    """
    Thread-safe, read-only provider for the customer churn cohort data,
    DuckDB analytical views, and Scikit-Learn Gradient Boosting model.
    """
    _instance: Optional["DataRepository"] = None

    def __init__(self):
        self._df: Optional[pd.DataFrame] = None
        self._ml_df: Optional[pd.DataFrame] = None
        self._enriched_df: Optional[pd.DataFrame] = None
        self._model = None
        self._duckdb_path = str(DUCKDB_PATH)
        self._load_datasets()
        self._load_model()

    @classmethod
    def get_instance(cls) -> "DataRepository":
        if cls._instance is None:
            cls._instance = DataRepository()
        return cls._instance

    def _load_datasets(self):
        """Loads and prepares customer prioritization cohort in read-only memory."""
        if not CSV_PRIORITIZATION.exists():
            raise FileNotFoundError(f"Prioritization dataset missing: {CSV_PRIORITIZATION}")

        logger.info(f"Loading read-only dataset from {CSV_PRIORITIZATION}")
        raw_df = pd.read_csv(CSV_PRIORITIZATION)

        # De-duplicate any suffixed columns on-the-fly without altering the source CSV
        clean_cols = {}
        for c in raw_df.columns:
            if not (c.endswith("_x") or c.endswith("_y")):
                clean_cols[c] = raw_df[c]
        
        self._df = pd.DataFrame(clean_cols)
        
        # Ensure correct types
        self._df["organization_id"] = self._df["organization_id"].astype(int)
        self._df["actual_churn"] = self._df["actual_churn"].astype(int)
        self._df["predicted_churn_probability"] = self._df["predicted_churn_probability"].astype(float)
        self._df["historical_paid_revenue"] = self._df["historical_paid_revenue"].astype(float)
        
        # Clean string categories
        for col in ["risk_category", "value_tier", "priority_group", "industry", "plan_tier", "country", "employee_band"]:
            if col in self._df.columns:
                self._df[col] = self._df[col].astype(str).str.strip()

        # Also load the ML feature matrix for full behavioral inspectability
        if CSV_ML.exists():
            self._ml_df = pd.read_csv(CSV_ML)
            logger.info(f"Loaded ML feature matrix: {self._ml_df.shape}")

        logger.info(f"Loaded customer cohort successfully: {self._df.shape[0]} accounts")

    def _load_model(self):
        """Loads the pre-trained Scikit-Learn Gradient Boosting pipeline."""
        if not MODEL_PATH.exists():
            logger.warning(f"Model file not found at {MODEL_PATH}")
            return

        logger.info(f"Loading trained Gradient Boosting model from {MODEL_PATH}")
        self._model = joblib.load(MODEL_PATH)
        logger.info("Gradient Boosting model loaded successfully into memory.")

    def get_cohort(self) -> pd.DataFrame:
        """Returns a copy of the cleaned in-memory dataframe."""
        return self._df.copy()

    def get_enriched_customers(self) -> pd.DataFrame:
        """
        Returns the canonical 1,918-account prioritization cohort joined read-only
        with DuckDB's customer_churn_features table for full user, engagement,
        subscription, and 90-day billing fields.
        """
        if self._enriched_df is not None:
            return self._enriched_df.copy()

        base = self._df.copy()
        feature_cols = [
            "organization_id", "signed_up_on", "subscription_id", "plan_id",
            "plan_name", "seats", "total_users", "active_users", "deactivated_users",
            "usage_events_30d", "usage_events_60d", "usage_events_90d",
            "last_activity", "days_since_last_activity", "total_invoices_90d",
            "paid_invoice_count_90d", "failed_invoice_count_90d",
            "refunded_invoice_count_90d", "open_invoice_count_90d",
            "paid_revenue_90d", "refunded_amount_90d", "payment_failure_rate_90d",
        ]

        if DUCKDB_PATH.exists():
            try:
                con = self.get_duckdb_connection()
                try:
                    cols_sql = ", ".join(feature_cols)
                    features_df = con.execute(
                        f"SELECT {cols_sql} FROM customer_churn_features"
                    ).df()
                finally:
                    con.close()
                features_df["organization_id"] = features_df["organization_id"].astype(int)
                enriched = pd.merge(base, features_df, on="organization_id", how="left")
                logger.info(f"Enriched customer directory via DuckDB: {enriched.shape[0]} rows")
            except Exception as exc:
                logger.warning(f"Could not enrich from DuckDB ({exc}); using CSV baseline.")
                enriched = base
        else:
            enriched = base

        # Normalize acquisition_channel nulls cleanly without inventing data
        if "acquisition_channel" in enriched.columns:
            enriched["acquisition_channel"] = (
                enriched["acquisition_channel"]
                .where(enriched["acquisition_channel"].notna(), None)
            )

        self._enriched_df = enriched
        return self._enriched_df.copy()

    def get_ml_features(self) -> Optional[pd.DataFrame]:
        return self._ml_df.copy() if self._ml_df is not None else None

    def get_model(self):
        return self._model

    def get_model_sha256(self) -> Optional[str]:
        """Computes SHA-256 digest of the active gradient_boosting_initial.pkl artifact."""
        if not MODEL_PATH.exists():
            return None
        return hashlib.sha256(MODEL_PATH.read_bytes()).hexdigest()

    def get_duckdb_connection(self):
        """Opens a read-only DuckDB connection."""
        return duckdb.connect(self._duckdb_path, read_only=True)

# Global singleton accessor
def get_db() -> DataRepository:
    return DataRepository.get_instance()
