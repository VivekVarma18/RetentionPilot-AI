
import pandas as pd
from pathlib import Path

path = Path("customer_prioritization.csv")
df = pd.read_csv(path)

print("DATA QUALITY")
print("Rows:", len(df))
print("Unique organizations:", df["organization_id"].nunique())
print("Missing revenue:", df["historical_paid_revenue"].isna().sum())
print("Missing churn probability:",
      df["predicted_churn_probability"].isna().sum())

print("\nRISK AND VALUE SUMMARY")
print(pd.crosstab(
    df["risk_category"],
    df["value_tier"],
    margins=True
))

print("\nHIGH-RISK, HIGH-VALUE CUSTOMERS")
priority1 = df[
    (df["risk_category"] == "High") &
    (df["value_tier"] == "High")
]

print("Count:", len(priority1))
print("Minimum revenue in group:",
      priority1["historical_paid_revenue"].min())
print("Minimum predicted churn probability:",
      priority1["predicted_churn_probability"].min())
print("Average predicted churn probability:",
      round(priority1["predicted_churn_probability"].mean(), 4))

print("\nProbability range:")
print("Minimum:", round(df["predicted_churn_probability"].min(), 4))
print("Maximum:", round(df["predicted_churn_probability"].max(), 4))
