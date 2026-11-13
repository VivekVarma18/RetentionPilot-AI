
import duckdb
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DB_PATH = BASE_DIR / "customer_churn.duckdb"
CSV_PATH = BASE_DIR / "data" / "processed" / "customer_churn_ml.csv"
OUTPUT_PATH = BASE_DIR / "customer_churn_predictions_with_ids.csv"

# Load model input data and predictions
model_data = pd.read_csv(CSV_PATH)
predictions = pd.read_csv(BASE_DIR / "customer_churn_predictions.csv")

# Read the source feature rows from DuckDB
con = duckdb.connect(str(DB_PATH), read_only=True)
features = con.execute("""
    SELECT *
    FROM customer_churn_features
""").fetchdf()
con.close()

# Check row counts first
if not (len(model_data) == len(predictions) == len(features)):
    raise ValueError(
        f"Row count mismatch: CSV={len(model_data)}, "
        f"predictions={len(predictions)}, database={len(features)}. "
        "Cannot map IDs safely."
    )

# Verify the feature values match row-by-row
columns_to_check = [
    c for c in model_data.columns if c != "churn"
]

for col in columns_to_check:
    left = model_data[col].reset_index(drop=True)
    right = features[col].reset_index(drop=True)

    if col in ["industry", "country", "employee_band",
               "acquisition_channel", "plan_tier"]:
        left = left.fillna("<MISSING>").astype(str)
        right = right.fillna("<MISSING>").astype(str)
        matches = left.equals(right)
    else:
        matches = (
            pd.to_numeric(left, errors="coerce")
            .equals(pd.to_numeric(right, errors="coerce"))
        )

    if not matches:
        raise ValueError(
            f"Row order or values differ in column '{col}'. "
            "No customer IDs have been attached."
        )

# Attach IDs only after verification
result = predictions.copy()
result.insert(0, "organization_id", features["organization_id"].values)

if result["organization_id"].duplicated().any():
    raise ValueError("Duplicate organization IDs found.")

result.to_csv(OUTPUT_PATH, index=False)

print("Customer mapping verified successfully!")
print(f"Customers mapped: {len(result)}")
print(f"Unique organizations: {result['organization_id'].nunique()}")
print(f"Output: {OUTPUT_PATH}")
print(result.head().to_string(index=False))
