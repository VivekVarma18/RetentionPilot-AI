import zipfile
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

with zipfile.ZipFile('Customer_Churn_PowerBI_Original.pbix', 'r') as z:
    pid = 'ff77ad3ca9e230928b5f'
    visual_files = [n for n in z.namelist() if n.startswith(f'Report/definition/pages/{pid}/visuals/') and n.endswith('visual.json')]
    for vf in sorted(visual_files):
        v = json.loads(z.read(vf).decode('utf-8'))
        v_type = v.get('visual', {}).get('visualType')
        pos = v.get('position', {})
        x, y, w, h = pos.get('x'), pos.get('y'), pos.get('width'), pos.get('height')
        title = 'No Title'
        vc = v.get('visual', {}).get('visualContainerObjects', {})
        if 'title' in vc:
            for p in vc['title']:
                if 'properties' in p and 'text' in p['properties']:
                    title = p['properties']['text'].get('expr', {}).get('Literal', {}).get('Value', title)
        projections = v.get('visual', {}).get('query', {}).get('queryState', {})
        projs_str = []
        for k, pval in projections.items():
            projs_str.append(f"{k}: {[p.get('queryRef') for p in pval.get('projections', [])]}")
        print(f"[{v_type:20}] Bounds: ({x:5.0f},{y:5.0f},{w:5.0f},{h:5.0f}) Title: {title:42} | Projs: {' | '.join(projs_str)}")
