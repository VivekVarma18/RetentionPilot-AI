
import duckdb
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "customer_churn.duckdb"
PREDICTIONS_PATH = BASE_DIR / "customer_churn_predictions_with_ids.csv"
OUTPUT_PATH = BASE_DIR / "customer_prioritization.csv"

# Load verified predictions
predictions = pd.read_csv(PREDICTIONS_PATH)

# Load historical customer value from DuckDB
con = duckdb.connect(str(DB_PATH), read_only=True)
values = con.execute("""
    SELECT
        organization_id,
        historical_paid_revenue,
        paid_invoice_count
    FROM customer_value_as_of_snapshot
""").fetchdf()
con.close()

# Validate customer IDs
if predictions["organization_id"].duplicated().any():
    raise ValueError("Duplicate IDs in prediction file.")

if values["organization_id"].duplicated().any():
    raise ValueError("Duplicate IDs in customer-value view.")

# Join using customer IDs, never row position
result = predictions.merge(
    values,
    on="organization_id",
    how="left",
    validate="one_to_one",
    indicator=True
)

if not (result["_merge"] == "both").all():
    raise ValueError("Some predicted customers have no matching value record.")

result = result.drop(columns=["_merge"])

# Define value tiers relative to the prediction cohort
median_value = result["historical_paid_revenue"].median()
high_value_cutoff = result["historical_paid_revenue"].quantile(0.75)

def value_tier(revenue):
    if revenue >= high_value_cutoff and revenue > 0:
        return "High"
    elif revenue >= median_value:
        return "Medium"
    return "Low"

result["value_tier"] = result["historical_paid_revenue"].apply(value_tier)

# Combine churn risk and historical value
def priority_group(row):
    if row["risk_category"] == "High" and row["value_tier"] == "High":
        return "Priority 1 - High Risk, High Value"
    elif row["risk_category"] == "High" or row["value_tier"] == "High":
        return "Priority 2 - Review"
    return "Priority 3 - Standard"

result["priority_group"] = result.apply(priority_group, axis=1)

# Put the most urgent customers first
result = result.sort_values(
    ["priority_group", "predicted_churn_probability",
     "historical_paid_revenue"],
    ascending=[True, False, False]
)

result.to_csv(OUTPUT_PATH, index=False)

print("Customer prioritization dataset created!")
print("Customers:", len(result))
print("Matched customer IDs:", result["organization_id"].nunique())
print("Median historical paid revenue:", round(median_value, 2))
print("High-value cutoff (75th percentile):", round(high_value_cutoff, 2))

print("\nPriority group counts:")
print(result["priority_group"].value_counts().to_string())

print("\nTop 10 customers:")
print(result[[
    "organization_id",
    "predicted_churn_probability",
    "risk_category",
    "historical_paid_revenue",
    "value_tier",
    "priority_group"
]].head(10).to_string(index=False))

print("\nSaved to:", OUTPUT_PATH)
