import zipfile
import sys

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile("Customer_Churn_PowerBI_Original.pbix") as z:
    raw = z.read("DataModel")
    
    # decode utf-16-le ignoring errors
    text = raw.decode('utf-16-le', errors='ignore')
    
    for kw in ["Subscription", "Engagement", "Tenure", "Band", "SWITCH", "IF", "Rate"]:
        pos = 0
        while True:
            idx = text.find(kw, pos)
            if idx == -1:
                break
            start = max(0, idx - 40)
            end = min(len(text), idx + 120)
            print(f"[{kw}] at {idx}: {repr(text[start:end])}")
            pos = idx + len(kw)
            if pos > idx + 2000: # limit matches
                break
