import sys
import zipfile
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile("Power BI dashboard blueprint.docx") as z:
    xml_content = z.read("word/document.xml")
    root = ET.fromstring(xml_content)
    
    # namespaces
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    
    paragraphs = []
    for p in root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'):
        texts = [node.text for node in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t') if node.text]
        if texts:
            paragraphs.append("".join(texts))

capture = False
for p in paragraphs:
    if "Page 2" in p or "Churn Analysis" in p:
        capture = True
    elif "Page 3" in p and capture:
        print("\n--- NEXT PAGE ---")
        print(p)
        break
    if capture:
        print(p)
