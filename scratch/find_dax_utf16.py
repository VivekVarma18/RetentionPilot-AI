import sys
import zipfile
import re

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile("Customer_Churn_PowerBI_Original.pbix") as z:
    raw = z.read("DataModel")
    
    # search for UTF-16 strings
    for pattern in ["Subscription Age Band", "Engagement Band", "Average Customer Tenure", "SWITCH"]:
        b_pat = pattern.encode('utf-16-le')
        idx = 0
        while True:
            idx = raw.find(b_pat, idx)
            if idx == -1:
                break
            start = max(0, idx - 100)
            end = min(len(raw), idx + 200)
            snippet = raw[start:end]
            try:
                # try decoding utf-16-le
                decoded = snippet.decode('utf-16-le', errors='ignore')
                print(f"[{pattern}] match around {idx}:")
                print("  ", repr(decoded))
            except Exception as e:
                pass
            idx += len(b_pat)
