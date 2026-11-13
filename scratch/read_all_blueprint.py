import sys
import zipfile
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile("Power BI dashboard blueprint.docx") as z:
    xml_content = z.read("word/document.xml")
    root = ET.fromstring(xml_content)
    
    for i, p in enumerate(root.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')):
        texts = [node.text for node in p.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t') if node.text]
        if texts:
            print(f"{i}: {''.join(texts)}")
