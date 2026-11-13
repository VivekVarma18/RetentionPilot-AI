import sys
import zipfile
import json

sys.stdout.reconfigure(encoding='utf-8')

pbix_path = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix_path) as z:
    for name in z.namelist():
        if "DataModel" in name or "schema" in name.lower():
            print("Found:", name)

    # Let's inspect DataModel if present
    if "DataModel" in z.namelist():
        raw = z.read("DataModel")
        print(f"DataModel size: {len(raw)} bytes")
        # In PBIR / modern pbix, DataModel can be checked or we can search for measures
        # Let's search for "Subscription Age Band" or "Average Customer Tenure"
        for kw in [b"Subscription Age Band", b"Engagement Band", b"Average Customer Tenure", b"Observed Churn Rate"]:
            idx = raw.find(kw)
            if idx != -1:
                chunk = raw[max(0, idx-50):min(len(raw), idx+150)]
                print(f"Match for {kw}:", chunk[:100])
