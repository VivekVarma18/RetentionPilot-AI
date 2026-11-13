
import duckdb
import joblib
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "customer_churn.duckdb"
MODEL_PATH = BASE_DIR / "gradient_boosting_initial.pkl"
OUTPUT_PATH = BASE_DIR / "customer_churn_predictions_with_ids.csv"

# These are the exact input columns used by the trained model
feature_columns = [
    "industry", "country", "employee_band", "acquisition_channel",
    "customer_tenure_days", "plan_tier", "seats",
    "subscription_age_days", "total_users", "active_users",
    "deactivated_users", "active_user_ratio", "usage_events_30d",
    "usage_events_60d", "usage_events_90d",
    "days_since_last_activity", "total_invoices_90d",
    "paid_invoice_count_90d", "failed_invoice_count_90d",
    "refunded_invoice_count_90d", "open_invoice_count_90d",
    "paid_revenue_90d", "refunded_amount_90d",
    "payment_failure_rate_90d", "has_invoice_90d"
]

# Read IDs and features together from the persistent database
con = duckdb.connect(str(DB_PATH), read_only=True)
df = con.execute("""
    SELECT *
    FROM customer_churn_features
""").fetchdf()
con.close()

required_columns = ["organization_id", "churn"] + feature_columns
missing = [c for c in required_columns if c not in df.columns]

if missing:
    raise ValueError(f"Missing required database columns: {missing}")

if df["organization_id"].duplicated().any():
    raise ValueError("Duplicate organization IDs found.")

# Use exactly the model's feature columns, excluding the target
X = df[feature_columns].copy()

# Load the selected trained model
model = joblib.load(MODEL_PATH)
probabilities = model.predict_proba(X)[:, 1]

# Keep customer IDs connected to their own predictions
result = pd.DataFrame({
    "organization_id": df["organization_id"],
    "actual_churn": df["churn"],
    "predicted_churn_probability": probabilities
})

result["risk_category"] = pd.cut(
    result["predicted_churn_probability"],
    bins=[-0.001, 0.30, 0.60, 1.00],
    labels=["Low", "Medium", "High"]
)

result.to_csv(OUTPUT_PATH, index=False)

print("Predictions generated with verified customer IDs!")
print("Customers:", len(result))
print("Unique organizations:", result["organization_id"].nunique())
print("\nRisk categories:")
print(result["risk_category"].value_counts().sort_index())
print("\nFirst five rows:")
print(result.head().to_string(index=False))
print("\nSaved to:", OUTPUT_PATH)
