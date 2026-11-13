import sys
import zipfile

sys.stdout.reconfigure(encoding='utf-8')

pbix = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix) as z:
    raw = z.read("DataModel")
    
    for kw in [b"subscription_age_days", b"active_user_ratio", b"customer_tenure_days", b"Engagement Band", b"Subscription Age Band"]:
        print(f"\n=== Searching for {kw} ===")
        # search both ascii and utf-16
        for enc, term in [("ascii", kw), ("utf-16", kw.decode('latin1').encode('utf-16-le'))]:
            pos = 0
            while True:
                idx = raw.find(term, pos)
                if idx == -1:
                    break
                print(f"[{enc}] at index {idx}:")
                chunk = raw[max(0, idx-100):min(len(raw), idx+300)]
                # extract printable characters
                printable = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
                print("  ", printable)
                pos = idx + len(term)
