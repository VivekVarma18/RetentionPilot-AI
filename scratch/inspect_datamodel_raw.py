import zipfile
import sys

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile("Customer_Churn_PowerBI_Original.pbix") as z:
    raw = z.read("DataModel")
    print(f"DataModel length: {len(raw)}")
    print(f"Header bytes: {raw[:32]}")
    
    # Check if raw starts with PK (zip inside zip)
    if raw[:2] == b"PK":
        print("DataModel is a ZIP archive!")
        import io
        with zipfile.ZipFile(io.BytesIO(raw)) as z2:
            print("Internal files in DataModel:", z2.namelist())
