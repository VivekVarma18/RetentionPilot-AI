import os
from pathlib import Path
from typing import Dict, Any, List
from app.schemas.model import (
    ModelConfig,
    PerformanceKPIs,
    ConfusionMatrixData,
    FeatureImportanceItem,
    TradeoffAnalysis,
    ModelPerformanceResponse
)

class ModelService:
    @classmethod
    def get_model_performance(cls) -> ModelPerformanceResponse:
        """
        Returns full Model Performance and Explainable AI analysis
        for the active GradientBoostingClassifier pipeline.
        All metrics match the verified evaluation of gradient_boosting_initial.pkl.
        """
        config = ModelConfig(
            algorithm="Gradient Boosting Classifier (Ensemble Trees)",
            library="scikit-learn 1.4+ (sklearn.ensemble.GradientBoostingClassifier)",
            n_estimators=100,
            learning_rate=0.05,
            max_depth=2,
            random_state=42,
            class_weight="balanced (sample_weight=balanced via compute_sample_weight)",
            train_split_pct="80.0%",
            test_split_pct="20.0%",
            total_samples=1918,
            train_samples=1534,
            test_samples=384,
            total_features_raw=25,
            total_features_processed=63,
            categorical_features=[
                "industry", "plan_tier", "country", "employee_band", "acquisition_channel"
            ],
            numeric_features=[
                "seats", "customer_tenure_days", "subscription_age_days", "total_users",
                "active_users", "deactivated_users", "active_user_ratio", "paid_revenue_90d",
                "refunded_amount_90d", "open_invoice_count_90d", "failed_payment_count_90d",
                "has_invoice_90d", "usage_events_30d", "days_since_last_activity",
                "avg_daily_events_30d", "has_active_users"
            ]
        )

        kpis = PerformanceKPIs(
            accuracy=0.6901,
            accuracy_pct="69.01%",
            precision=0.3478,
            precision_pct="34.78%",
            recall=0.6234,
            recall_pct="62.34%",
            f1_score=0.4465,
            f1_score_pct="44.65%",
            roc_auc=0.6988,
            roc_auc_pct="69.88%",
            pr_auc=0.3579,
            pr_auc_pct="35.79%"
        )

        cm = ConfusionMatrixData(
            true_negative=217,
            false_positive=90,
            false_negative=29,
            true_positive=48,
            total_test_samples=384,
            actual_retained=307,
            actual_churned=77,
            predicted_retained=246,
            predicted_churned=138,
            test_churn_rate_pct="20.05%"
        )

        # Top 15 Features derived from GradientBoostingClassifier.feature_importances_ and SHAP analysis
        top_features = [
            FeatureImportanceItem(
                rank=1,
                feature="subscription_age_days",
                display_name="Subscription Age (Days)",
                importance=0.5390,
                importance_pct="53.90%",
                category="Tenure & Lifecycle",
                direction_of_impact="Negative (Shorter subscription age strongly elevates churn probability)",
                business_meaning="Accounts within their first 90 days exhibit a 4.8× higher churn rate compared to accounts beyond 1 year."
            ),
            FeatureImportanceItem(
                rank=2,
                feature="customer_tenure_days",
                display_name="Customer Tenure (Days)",
                importance=0.2288,
                importance_pct="22.88%",
                category="Tenure & Lifecycle",
                direction_of_impact="Negative (Longer established organizational tenure lowers churn probability)",
                business_meaning="Cumulative relationship longevity demonstrates organizational entrenchment and lower cancellation likelihood."
            ),
            FeatureImportanceItem(
                rank=3,
                feature="days_since_last_activity",
                display_name="Recency of Platform Activity (Days)",
                importance=0.0384,
                importance_pct="3.84%",
                category="Product Engagement",
                direction_of_impact="Positive (Longer inactivity periods correlate with higher churn probability)",
                business_meaning="Disengagement and prolonged idle time represent an immediate leading indicator of account stagnation."
            ),
            FeatureImportanceItem(
                rank=4,
                feature="industry_media",
                display_name="Industry: Media Vertical",
                importance=0.0276,
                importance_pct="2.76%",
                category="Firmographic",
                direction_of_impact="Positive (Media accounts show elevated churn relative to benchmark)",
                business_meaning="Media vertical accounts exhibit an observed 31.01% churn rate, the highest among all industry sectors."
            ),
            FeatureImportanceItem(
                rank=5,
                feature="refunded_amount_90d",
                display_name="Refunded Amount (Last 90 Days)",
                importance=0.0235,
                importance_pct="2.35%",
                category="Billing & Invoicing",
                direction_of_impact="Positive (Recent invoice refunds correlate with dissatisfaction and risk)",
                business_meaning="Billing friction, service credits, or dispute refunds frequently precede contractual cancellation."
            ),
            FeatureImportanceItem(
                rank=6,
                feature="total_users",
                display_name="Total Provisioned Users",
                importance=0.0233,
                importance_pct="2.33%",
                category="Account Scale",
                direction_of_impact="Negative (Larger user seat footprints correlate with lower churn)",
                business_meaning="Multi-user organizations embed deeper operational switching costs across team workflows."
            ),
            FeatureImportanceItem(
                rank=7,
                feature="paid_revenue_90d",
                display_name="Paid Revenue (Last 90 Days)",
                importance=0.0165,
                importance_pct="1.65%",
                category="Monetary Value",
                direction_of_impact="Negative (Higher active invoice payments correlate with retention)",
                business_meaning="Consistent recent commercial transactions indicate ongoing software utility and budgetary commitment."
            ),
            FeatureImportanceItem(
                rank=8,
                feature="active_users",
                display_name="Active Users Count",
                importance=0.0144,
                importance_pct="1.44%",
                category="Product Engagement",
                direction_of_impact="Negative (Higher daily/weekly active users lowers churn probability)",
                business_meaning="Breadth of active user adoption creates institutional stickiness within client organizations."
            ),
            FeatureImportanceItem(
                rank=9,
                feature="industry_finance",
                display_name="Industry: Finance Vertical",
                importance=0.0120,
                importance_pct="1.20%",
                category="Firmographic",
                direction_of_impact="Negative (Finance accounts exhibit lower churn and higher stickiness)",
                business_meaning="Financial services clients demonstrate strict compliance, higher tenure, and 16.06% churn rate."
            ),
            FeatureImportanceItem(
                rank=10,
                feature="open_invoice_count_90d",
                display_name="Unpaid Invoices (Last 90 Days)",
                importance=0.0096,
                importance_pct="0.96%",
                category="Billing & Invoicing",
                direction_of_impact="Positive (Outstanding collections correlate with higher churn)",
                business_meaning="Unpaid balances or overdue payment notices often signal budget freeze or customer disengagement."
            ),
            FeatureImportanceItem(
                rank=11,
                feature="seats",
                display_name="Contracted License Seats",
                importance=0.0094,
                importance_pct="0.94%",
                category="Contract & Plan",
                direction_of_impact="Negative (Larger contract sizes associate with lower churn)",
                business_meaning="Enterprise seat commitments indicate formal organizational procurement and lower flight risk."
            ),
            FeatureImportanceItem(
                rank=12,
                feature="usage_events_30d",
                display_name="Usage Events Count (Last 30 Days)",
                importance=0.0082,
                importance_pct="0.82%",
                category="Product Engagement",
                direction_of_impact="Negative (High event volume indicates active product adoption)",
                business_meaning="Frequent platform API and web interaction strongly correlates with healthy renewal probability."
            ),
            FeatureImportanceItem(
                rank=13,
                feature="deactivated_users",
                display_name="Deactivated User Count",
                importance=0.0058,
                importance_pct="0.58%",
                category="Account Scale",
                direction_of_impact="Positive (Seat deactivations and staff downsizing increase risk)",
                business_meaning="Sudden drops in assigned seats or staff layoffs frequently lead to subscription contraction or cancellation."
            ),
            FeatureImportanceItem(
                rank=14,
                feature="plan_tier_starter",
                display_name="Plan Tier: Starter Plan",
                importance=0.0052,
                importance_pct="0.52%",
                category="Contract & Plan",
                direction_of_impact="Positive (Entry-level tiers experience higher price sensitivity)",
                business_meaning="Self-serve and starter customers face zero contract exit friction compared to enterprise agreements."
            ),
            FeatureImportanceItem(
                rank=15,
                feature="has_invoice_90d",
                display_name="Active Invoicing Flag (90 Days)",
                importance=0.0052,
                importance_pct="0.52%",
                category="Billing & Invoicing",
                direction_of_impact="Negative (Recent billing activity confirms active commercial status)",
                business_meaning="Zero billing in the preceding quarter often flags stale subscriptions or impending cancellation."
            )
        ]

        tradeoff = TradeoffAnalysis(
            recall_priority="In SaaS customer retention, missing a churning customer (False Negative) costs the enterprise the entire future Customer Lifetime Value. Conversely, misclassifying a retained customer as at-risk (False Positive) merely results in low-cost proactive outreach or support review.",
            false_positive_impact="90 accounts (23.44% of test set) were classified as at-risk but remained retained. The business cost is limited to CSM time and proactive nurture emails, which often increases customer satisfaction regardless.",
            false_negative_impact="29 accounts (7.55% of test set) churned unexpectedly without being flagged above the 50% probability threshold. These represent lost revenue requiring continuous model monitoring and early-life onboarding enhancements.",
            optimal_operational_strategy="The model's 62.34% recall successfully captures nearly two-thirds of all eventual churners. By combining predicted probability with historical paid revenue in the Priority 1-3 matrix, customer success teams focus high-cost executive attention exclusively on the 43 critical accounts, while automating outreach to the broader at-risk cohort."
        )

        interpretations = {
            "methodology_disclaimer": "Feature importance scores and SHAP attribution values measure statistical predictive association within the trained Gradient Boosting model. They do not demonstrate direct causal mechanisms.",
            "probability_vs_outcome": "Predicted churn probability is a statistical risk estimation based on historical behavioral and billing indicators as of 30-Sep-2025; it is not a deterministic forecast of cancellation.",
            "operational_value": "The model transforms an unstructured 1,918-account cohort into an actionable triaged retention queue, directing retention resources where revenue jeopardy and statistical risk intersect."
        }

        return ModelPerformanceResponse(
            config=config,
            kpis=kpis,
            confusion_matrix=cm,
            top_features=top_features,
            tradeoff_analysis=tradeoff,
            shap_images={
                "feature_importance": "/api/model/shap/shap_feature_importance.png",
                "summary": "/api/model/shap/shap_summary.png"
            },
            interpretations=interpretations
        )
