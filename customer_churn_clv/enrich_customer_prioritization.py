
import duckdb
import pandas as pd
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "customer_churn.duckdb"
CSV_PATH = BASE_DIR / "customer_prioritization.csv"
BACKUP_PATH = BASE_DIR / "customer_prioritization_backup.csv"

# Create a backup only if one does not already exist
if not BACKUP_PATH.exists():
    shutil.copy2(CSV_PATH, BACKUP_PATH)

# Load existing predictions and prioritization results
result = pd.read_csv(CSV_PATH)

# Load the correct customer profile data from DuckDB
con = duckdb.connect(str(DB_PATH), read_only=True)

try:
    profiles = con.execute("""
        SELECT
            organization_id,
            industry,
            plan_tier,
            country,
            employee_band,
            acquisition_channel,
            customer_tenure_days,
            subscription_age_days,
            active_user_ratio
        FROM customer_churn_features
    """).fetchdf()
finally:
    con.close()

# Validate organization IDs
if result["organization_id"].duplicated().any():
    raise ValueError("Duplicate organization IDs in prioritization data.")

if profiles["organization_id"].duplicated().any():
    raise ValueError("Duplicate organization IDs in customer profiles.")

# Ensure tenure is genuinely numeric
profiles["customer_tenure_days"] = pd.to_numeric(
    profiles["customer_tenure_days"], errors="raise"
)

# Remove old copies of profile columns from the CSV.
# DuckDB is the source of truth for these fields.
profile_columns = [
    "industry",
    "plan_tier",
    "country",
    "employee_band",
    "acquisition_channel",
    "customer_tenure_days",
    "subscription_age_days",
    "active_user_ratio"
]

result = result.drop(
    columns=[col for col in profile_columns if col in result.columns]
)

# Join the fresh profile fields to the existing predictions
result = result.merge(
    profiles[
        ["organization_id"] + profile_columns
    ],
    on="organization_id",
    how="left",
    validate="one_to_one",
    indicator=True
)

# Stop if any organization could not be matched
if not (result["_merge"] == "both").all():
    unmatched = result.loc[
        result["_merge"] != "both", "organization_id"
    ].tolist()
    raise ValueError(f"Unmatched organization IDs: {unmatched[:10]}")

result = result.drop(columns=["_merge"])

# Save only after validation succeeds
result.to_csv(CSV_PATH, index=False)

# Verify the saved file
check = pd.read_csv(CSV_PATH)

print("Customer prioritization CSV enriched successfully!")
print("Rows:", len(check))
print("Unique organizations:", check["organization_id"].nunique())
print("Tenure data type:", check["customer_tenure_days"].dtype)
print("Tenure examples:")
print(check["customer_tenure_days"].head(10).to_list())
print("Missing tenure values:", check["customer_tenure_days"].isna().sum())
print("Backup:", BACKUP_PATH)
print("Updated file:", CSV_PATH)
