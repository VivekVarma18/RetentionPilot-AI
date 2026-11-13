import sys
import zipfile
import re

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile("Customer_Churn_PowerBI_Original.pbix") as z:
    raw = z.read("DataModel")
    
    # Let's search for text strings in raw DataModel
    # DataModel in PBI is an XBI / VertiPaq database or TMSL / ABF
    # We can decode strings using regex or find ASCII / UTF-16
    strings = re.findall(rb'[\x20-\x7E]{5,}', raw)
    
    for s in strings:
        st = s.decode('latin1', errors='ignore')
        if any(w in st for w in ["Subscription Age Band", "Engagement Band", "Average Customer Tenure", "SWITCH", "IF(", "CALCULATE"]):
            print(st)
