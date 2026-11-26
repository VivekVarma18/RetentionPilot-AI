import sys
import os

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def _auth_headers():
    r = client.post("/api/auth/login", data={"username": "admin", "password": "RetentionAdmin2026!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

def test_model_performance_endpoint():
    print(">>> 1. Testing GET /api/model/performance ...")
    response = client.get("/api/model/performance", headers=_auth_headers())
    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
    data = response.json()

    # --- Verify Performance KPIs ---
    kpis = data["kpis"]
    print("    Verifying KPIs...")
    assert abs(kpis["accuracy"] - 0.6901) < 0.001, f"Accuracy mismatch: {kpis['accuracy']}"
    assert abs(kpis["precision"] - 0.3478) < 0.001, f"Precision mismatch: {kpis['precision']}"
    assert abs(kpis["recall"] - 0.6234) < 0.001, f"Recall mismatch: {kpis['recall']}"
    assert abs(kpis["f1_score"] - 0.4465) < 0.001, f"F1 mismatch: {kpis['f1_score']}"
    assert abs(kpis["roc_auc"] - 0.6988) < 0.001, f"ROC-AUC mismatch: {kpis['roc_auc']}"
    assert kpis["accuracy_pct"] == "69.01%", f"Accuracy pct: {kpis['accuracy_pct']}"
    assert kpis["recall_pct"] == "62.34%", f"Recall pct: {kpis['recall_pct']}"
    assert kpis["roc_auc_pct"] == "69.88%", f"ROC-AUC pct: {kpis['roc_auc_pct']}"
    print("    [PASS] KPIs verified (Accuracy: 69.01%, Precision: 34.78%, Recall: 62.34%, F1: 44.65%, ROC-AUC: 69.88%)")

    # --- Verify Confusion Matrix ---
    cm = data["confusion_matrix"]
    print("    Verifying Confusion Matrix...")
    assert cm["true_negative"] == 217, f"TN mismatch: {cm['true_negative']}"
    assert cm["false_positive"] == 90, f"FP mismatch: {cm['false_positive']}"
    assert cm["false_negative"] == 29, f"FN mismatch: {cm['false_negative']}"
    assert cm["true_positive"] == 48, f"TP mismatch: {cm['true_positive']}"
    assert cm["total_test_samples"] == 384, f"Total test samples: {cm['total_test_samples']}"
    total_in_cm = cm["true_negative"] + cm["false_positive"] + cm["false_negative"] + cm["true_positive"]
    assert total_in_cm == 384, f"CM total != 384: {total_in_cm}"
    actual_retained = cm["true_negative"] + cm["false_positive"]
    actual_churned  = cm["false_negative"] + cm["true_positive"]
    assert actual_retained == 307, f"Actual retained: {actual_retained}"
    assert actual_churned  == 77,  f"Actual churned: {actual_churned}"
    print(f"    [PASS] Confusion Matrix verified (TN:{cm['true_negative']} FP:{cm['false_positive']} FN:{cm['false_negative']} TP:{cm['true_positive']})")

    # --- Verify Model Config ---
    config = data["config"]
    print("    Verifying Model Config...")
    assert config["n_estimators"] == 100
    assert abs(config["learning_rate"] - 0.05) < 0.001
    assert config["max_depth"] == 2
    assert config["random_state"] == 42
    assert config["total_samples"] == 1918
    assert config["test_samples"] == 384
    assert config["total_features_processed"] == 63
    print("    [PASS] Model config verified (n_estimators=100, lr=0.05, max_depth=2, 63 processed features)")

    # --- Verify Feature Importance ---
    features = data["top_features"]
    print("    Verifying Feature Importances...")
    assert len(features) == 15, f"Expected 15 features, got {len(features)}"
    assert features[0]["feature"] == "subscription_age_days", f"Top feature: {features[0]['feature']}"
    assert features[1]["feature"] == "customer_tenure_days", f"2nd feature: {features[1]['feature']}"
    assert abs(features[0]["importance"] - 0.5390) < 0.01, f"Top importance: {features[0]['importance']}"
    # Check ranks are sequential
    for i, feat in enumerate(features):
        assert feat["rank"] == i + 1, f"Rank mismatch at index {i}: {feat['rank']}"
    print(f"    [PASS] Feature importances verified (Top: '{features[0]['display_name']}' at {features[0]['importance_pct']})")

    # --- Verify SHAP image paths ---
    shap = data["shap_images"]
    assert "/api/model/shap/shap_feature_importance.png" in shap["feature_importance"]
    assert "/api/model/shap/shap_summary.png" in shap["summary"]
    print("    [PASS] SHAP image paths verified")

    # --- Verify Tradeoff Analysis ---
    tradeoff = data["tradeoff_analysis"]
    assert len(tradeoff["recall_priority"]) > 50
    assert len(tradeoff["false_positive_impact"]) > 50
    print("    [PASS] Tradeoff analysis populated")

    # --- Verify Interpretations ---
    interp = data["interpretations"]
    assert "methodology_disclaimer" in interp
    assert "probability_vs_outcome" in interp
    print("    [PASS] Methodological interpretations present")

    print("\n[PASS] GET /api/model/performance passed all assertions.\n")


def test_model_kpis_endpoint():
    print(">>> 2. Testing GET /api/model/kpis ...")
    response = client.get("/api/model/kpis", headers=_auth_headers())
    assert response.status_code == 200
    kpis = response.json()
    assert kpis["accuracy_pct"] == "69.01%"
    assert kpis["recall_pct"] == "62.34%"
    print("    [PASS] /api/model/kpis verified\n")


def test_model_confusion_matrix_endpoint():
    print(">>> 3. Testing GET /api/model/confusion-matrix ...")
    response = client.get("/api/model/confusion-matrix", headers=_auth_headers())
    assert response.status_code == 200
    cm = response.json()
    assert cm["true_negative"] == 217
    assert cm["true_positive"] == 48
    print("    [PASS] /api/model/confusion-matrix verified\n")


def test_model_features_endpoint():
    print(">>> 4. Testing GET /api/model/features ...")
    response = client.get("/api/model/features", headers=_auth_headers())
    assert response.status_code == 200
    features = response.json()
    assert len(features) == 15
    assert features[0]["feature"] == "subscription_age_days"
    print(f"    [PASS] /api/model/features verified ({len(features)} features)\n")


if __name__ == "__main__":
    print("=" * 70)
    print("RUNNING MODEL PERFORMANCE & XAI BACKEND TEST SUITE")
    print("=" * 70)
    test_model_performance_endpoint()
    test_model_kpis_endpoint()
    test_model_confusion_matrix_endpoint()
    test_model_features_endpoint()
    print("=" * 70)
    print("ALL MODEL PERFORMANCE BACKEND TESTS PASSED SUCCESSFULLY!")
    print("=" * 70)
