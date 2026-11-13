
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    GridSearchCV
)
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    fbeta_score,
    roc_auc_score,
    average_precision_score,
    confusion_matrix
)
from sklearn.utils.class_weight import compute_sample_weight
import joblib

# 1. Load data
df = pd.read_csv("data/processed/customer_churn_ml.csv")
X = df.drop(columns=["churn"])
y = df["churn"]

# 2. Identify feature types
categorical_cols = X.select_dtypes(
    include=["object", "category"]
).columns.tolist()

numeric_cols = X.select_dtypes(
    include=["number"]
).columns.tolist()

# 3. Preprocessing
preprocessor = ColumnTransformer(
    transformers=[
        (
            "categorical",
            OneHotEncoder(
                handle_unknown="ignore",
                sparse_output=False
            ),
            categorical_cols
        ),
        ("numeric", "passthrough", numeric_cols)
    ],
    sparse_threshold=0
)

# 4. Split once; test set remains untouched during tuning
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

# 5. Build pipeline
pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("classifier", GradientBoostingClassifier(random_state=42))
])

# 6. Search a smaller, recall-oriented parameter grid
param_grid = {
    "classifier__n_estimators": [100, 200],
    "classifier__learning_rate": [0.03, 0.05],
    "classifier__max_depth": [1, 2, 3],
    "classifier__min_samples_leaf": [5, 10, 20]
}

cv = StratifiedKFold(
    n_splits=5,
    shuffle=True,
    random_state=42
)

search = GridSearchCV(
    pipeline,
    param_grid,
    scoring="recall",
    cv=cv,
    n_jobs=-1,
    verbose=1,
    refit=True
)

print("Starting recall-focused cross-validation...")
search.fit(X_train, y_train)

print("\nBest parameters:")
print(search.best_params_)
print("Best mean CV recall:", round(search.best_score_, 4))

# 7. Compare class-weighted and unweighted fitting
# Refit the selected configuration with balanced sample weights.
weighted_model = search.best_estimator_

sample_weights = compute_sample_weight(
    class_weight="balanced",
    y=y_train
)

weighted_model.fit(
    X_train,
    y_train,
    classifier__sample_weight=sample_weights
)

# 8. Evaluate weighted model on held-out test set
y_prob = weighted_model.predict_proba(X_test)[:, 1]
y_pred = weighted_model.predict(X_test)

print("\n===== RECALL-FOCUSED MODEL RESULTS =====")
print(f"Accuracy:  {accuracy_score(y_test, y_pred):.4f}")
print(f"Precision: {precision_score(y_test, y_pred, zero_division=0):.4f}")
print(f"Recall:    {recall_score(y_test, y_pred, zero_division=0):.4f}")
print(f"F1-score:  {f1_score(y_test, y_pred, zero_division=0):.4f}")
print(f"F2-score:  {fbeta_score(y_test, y_pred, beta=2, zero_division=0):.4f}")
print(f"ROC-AUC:   {roc_auc_score(y_test, y_prob):.4f}")
print(f"PR-AUC:    {average_precision_score(y_test, y_prob):.4f}")

print("\nConfusion matrix:")
print(confusion_matrix(y_test, y_pred))

# 9. Save this experiment separately
joblib.dump(weighted_model, "gradient_boosting_recall_candidate.pkl")
print("\nSaved: gradient_boosting_recall_candidate.pkl")
