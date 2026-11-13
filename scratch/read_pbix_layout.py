import sys
import zipfile
import json

sys.stdout.reconfigure(encoding='utf-8')

pbix_path = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix_path) as z:
    for name in z.namelist():
        if "Layout" in name:
            raw = z.read(name)
            # Layout is typically UTF-16 LE
            try:
                layout_str = raw.decode('utf-16-le')
            except Exception:
                layout_str = raw.decode('utf-8', errors='ignore')
            layout = json.loads(layout_str)
            print("Layout found! Sections (pages):")
            for section in layout.get("sections", []):
                print(f"Section Name: {section.get('name')}, Display: {section.get('displayName')}")
                for vc in section.get("visualContainers", []):
                    config = json.loads(vc.get("config", "{}"))
                    title = config.get("singleVisual", {}).get("visualType", "unknown")
                    # try to find title or visual details
                    print(f"   Visual: {title}")
