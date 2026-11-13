import sys
import zipfile
import json

sys.stdout.reconfigure(encoding='utf-8')

pbix = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix) as z:
    for vf in [
        "Report/definition/pages/ff77ad3ca9e230928b5f/visuals/97679a1fea8484c21302/visual.json",
        "Report/definition/pages/ff77ad3ca9e230928b5f/visuals/f6d05627ccf3b691e63c/visual.json"
    ]:
        print(f"=== {vf} ===")
        print(z.read(vf).decode('utf-8'))
