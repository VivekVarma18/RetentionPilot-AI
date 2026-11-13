import sys
import glob
import zipfile
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

for fname in sorted(glob.glob("*.docx")):
    try:
        with zipfile.ZipFile(fname) as z:
            xml_content = z.read("word/document.xml")
            root = ET.fromstring(xml_content)
            paragraphs = []
            for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
                texts = [node.text for node in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t') if node.text]
                if texts:
                    paragraphs.append("".join(texts))
            
            matches = [p for p in paragraphs if any(k.lower() in p.lower() for k in ["subscription age", "engagement band", "customer tenure", "tenure band"])]
            if matches:
                print(f"\n=== {fname} ({len(matches)} matches) ===")
                for m in matches:
                    print("  ", m)
    except Exception as e:
        pass
