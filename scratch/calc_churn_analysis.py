import pandas as pd
import numpy as np
import sys

sys.stdout.reconfigure(encoding='utf-8')

df = pd.read_csv('customer_churn_clv/customer_prioritization.csv')

print(f"Total rows: {len(df)}")
print(f"Churned: {(df['actual_churn'] == 1).sum()}, Retained: {(df['actual_churn'] == 0).sum()}")
print(f"Observed Churn Rate: {df['actual_churn'].mean():.4%}")
print(f"Customer Tenure Days: Mean={df['customer_tenure_days'].mean():.1f}, Median={df['customer_tenure_days'].median():.1f}, Min={df['customer_tenure_days'].min()}, Max={df['customer_tenure_days'].max()}")
print(f"Subscription Age Days: Mean={df['subscription_age_days'].mean():.1f}, Median={df['subscription_age_days'].median():.1f}")
print(f"Active User Ratio: Mean={df['active_user_ratio'].mean():.4f}, Median={df['active_user_ratio'].median():.4f}")

for col in ["industry", "plan_tier", "employee_band", "country"]:
    print(f"\n=== Churn by {col.upper()} ===")
    grp = df.groupby(col).agg(
        total=('actual_churn', 'count'),
        churned=('actual_churn', 'sum'),
        churn_rate=('actual_churn', 'mean')
    ).reset_index()
    grp['churn_rate_pct'] = (grp['churn_rate'] * 100).round(2)
    grp = grp.sort_values(by='churn_rate', ascending=False)
    print(grp.to_string(index=False))
