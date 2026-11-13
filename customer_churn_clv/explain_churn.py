
import pandas as pd
import joblib
import shap
import matplotlib.pyplot as plt

# 1. Load the dataset and trained model
df = pd.read_csv("data/processed/customer_churn_ml.csv")
model = joblib.load("gradient_boosting_initial.pkl")

X = df.drop(columns=["churn"])
y = df["churn"]

# 2. Use the model's fitted preprocessing pipeline
preprocessor = model.named_steps["preprocessor"]
classifier = model.named_steps["classifier"]

X_transformed = preprocessor.transform(X)

# Recover feature names after one-hot encoding
feature_names = preprocessor.get_feature_names_out()

X_transformed = pd.DataFrame(
    X_transformed,
    columns=feature_names,
    index=X.index
)

# 3. Sample customers to make explanations faster
X_sample = X_transformed.sample(
    n=min(300, len(X_transformed)),
    random_state=42
)

# 4. Calculate SHAP values
explainer = shap.TreeExplainer(classifier)
shap_values = explainer.shap_values(X_sample)

# Handle binary-class output if SHAP returns multiple class values
if isinstance(shap_values, list):
    shap_values = shap_values[1]
elif getattr(shap_values, "ndim", 0) == 3:
    shap_values = shap_values[:, :, 1]

# 5. Global feature importance
shap.summary_plot(
    shap_values,
    X_sample,
    plot_type="bar",
    max_display=15,
    show=False
)
plt.tight_layout()
plt.savefig("shap_feature_importance.png", dpi=300, bbox_inches="tight")
plt.show()

# 6. Feature impact summary
shap.summary_plot(
    shap_values,
    X_sample,
    max_display=15,
    show=False
)
plt.tight_layout()
plt.savefig("shap_summary.png", dpi=300, bbox_inches="tight")
plt.show()

# 7. Print the most influential features
importance = pd.DataFrame({
    "feature": feature_names,
    "mean_absolute_shap": abs(shap_values).mean(axis=0)
}).sort_values("mean_absolute_shap", ascending=False)

print("\nTop 15 features influencing model predictions:")
print(importance.head(15).to_string(index=False))

print("\nSaved:")
print("- shap_feature_importance.png")
print("- shap_summary.png")
