import sys
import zipfile
import re

sys.stdout.reconfigure(encoding='utf-8')

pbix = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix) as z:
    for name in z.namelist():
        data = z.read(name)
        # Search for Subscription Age Band in any file
        if b"Subscription Age Band" in data:
            print(f"Found in {name} (ASCII)!")
        if "Subscription Age Band".encode('utf-16-le') in data:
            print(f"Found in {name} (UTF-16-LE)!")
        if b"Engagement Band" in data:
            print(f"Found in {name} (ASCII)!")
        if "Engagement Band".encode('utf-16-le') in data:
            print(f"Found in {name} (UTF-16-LE)!")
