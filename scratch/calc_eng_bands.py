import pandas as pd
import sys

sys.stdout.reconfigure(encoding='utf-8')

df = pd.read_csv('customer_churn_clv/customer_prioritization.csv')

def eng_band(ratio):
    if ratio >= 0.8: return 'High (>=80%)'
    elif ratio >= 0.5: return 'Medium (50-80%)'
    else: return 'Low (<50%)'

df['eng_band'] = df['active_user_ratio'].apply(eng_band)
g2 = df.groupby('eng_band').agg(total=('actual_churn','count'), churned=('actual_churn','sum'), churn_rate=('actual_churn','mean')).reset_index()
g2['churn_rate_pct'] = (g2['churn_rate']*100).round(2)
print('\nEngagement Bands:')
print(g2.sort_values(by='churn_rate', ascending=False).to_string(index=False))
