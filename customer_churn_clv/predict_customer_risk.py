
import pandas as pd
import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_PATH = BASE_DIR / "data" / "processed" / "customer_churn_ml.csv"
FEATURES_PATH = BASE_DIR / "data" / "processed" / "customer_churn_features.csv"
MODEL_PATH = BASE_DIR / "gradient_boosting_initial.pkl"
OUTPUT_PATH = BASE_DIR / "customer_churn_predictions.csv"

# Load the model input data and customer features
df = pd.read_csv(DATA_PATH)
features = pd.read_csv(FEATURES_PATH)

# Verify that rows align before attaching customer identifiers
if len(df) != len(features):
    raise ValueError("Row counts differ. Customer IDs cannot be attached safely.")

# Load model and generate predictions
model = joblib.load(MODEL_PATH)
X = df.drop(columns=["churn"])

predictions = model.predict_proba(X)[:, 1]

# Add identifiers and prediction outputs
if "organization_id" not in features.columns:
    raise ValueError(
        "organization_id is missing from customer_churn_features.csv"
    )

result = pd.DataFrame({
    "organization_id": features["organization_id"],
    "actual_churn": df["churn"],
    "predicted_churn_probability": predictions
})

result["risk_category"] = pd.cut(
    result["predicted_churn_probability"],
    bins=[-0.001, 0.30, 0.60, 1.00],
    labels=["Low", "Medium", "High"]
)

result.to_csv(OUTPUT_PATH, index=False)

print("Customer risk predictions saved successfully!")
print(f"Customers scored: {len(result)}")
print("\nRisk category counts:")
print(result["risk_category"].value_counts().sort_index())
print(f"\nSaved to: {OUTPUT_PATH}")
