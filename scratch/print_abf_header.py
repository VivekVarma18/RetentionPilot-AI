import zipfile
import sys

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile('Customer_Churn_PowerBI_Original.pbix') as z:
    raw = z.read('DataModel')
    print("Raw len:", len(raw))
    # print ascii characters only
    s = "".join(chr(b) if 32 <= b < 127 else " " for b in raw[:500])
    print("ASCII view:\n", s)
