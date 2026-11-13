import sys
import zipfile
import re

sys.stdout.reconfigure(encoding='utf-8')

pbix = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix) as z:
    raw = z.read("DataModel")
    # let's look for words like "Month", "Day", "Low", "High", "Active", "Year", "Days"
    # VertiPaq dictionary entries are ASCII or UTF-8 or UTF-16 strings
    # Let's find all printable ASCII strings of length 3-30
    ascii_strings = set(s.decode('ascii', errors='ignore') for s in re.findall(rb'[A-Za-z0-9\-\+\<\>\=\s]{3,30}', raw))
    
    # filter for band-like strings
    band_like = [s.strip() for s in ascii_strings if any(k in s.lower() for k in ["month", "day", "yr", "year", "engage", "ratio", "band", "<", ">", "0-", "1-", "6-", "12-"])]
    print("Potential band values:")
    for b in sorted(band_like)[:40]:
        print("  ", b)
