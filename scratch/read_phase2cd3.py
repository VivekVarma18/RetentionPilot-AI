import sys
import zipfile
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

for fname in ["Phase 2C.docx", "Phase 2D.docx", "Phase 3.docx"]:
    try:
        with zipfile.ZipFile(fname) as z:
            xml_content = z.read("word/document.xml")
            root = ET.fromstring(xml_content)
            print(f"\n==================== {fname} ====================")
            for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
                texts = [node.text for node in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t') if node.text]
                if texts:
                    t = "".join(texts).strip()
                    if any(w in t.lower() for w in ["churn", "band", "subscription", "engagement", "rate", "tenure"]):
                        print("  ", t)
    except Exception as e:
        print(f"Error {fname}: {e}")
