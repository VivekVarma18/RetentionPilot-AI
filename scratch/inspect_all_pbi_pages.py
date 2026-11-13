import sys
import zipfile
import json

sys.stdout.reconfigure(encoding='utf-8')

pbix_path = "Customer_Churn_PowerBI_Original.pbix"
with zipfile.ZipFile(pbix_path) as z:
    pages_json = json.loads(z.read("Report/definition/pages/pages.json").decode('utf-8'))
    print("Page order in pages.json:")
    for p_id in pages_json.get("pageOrder", []):
        p_data = json.loads(z.read(f"Report/definition/pages/{p_id}/page.json").decode('utf-8'))
        print(f"\n==========================================")
        print(f"Page ID: {p_id} | Name: {p_data.get('displayName')}")
        print(f"==========================================")
        
        # list visuals in this page
        prefix = f"Report/definition/pages/{p_id}/visuals/"
        vis_files = [n for n in z.namelist() if n.startswith(prefix) and n.endswith("visual.json")]
        for vf in vis_files:
            v_data = json.loads(z.read(vf).decode('utf-8'))
            vis = v_data.get("visual", {})
            v_type = vis.get("visualType")
            # find title if any
            title = None
            try:
                vc = vis.get("visualContainerConfig", {})
                title = vc.get("singleVisual", {}).get("visualType")
            except Exception:
                pass
            print(f"  - Visual Type: {v_type} (file: {vf.split('/')[-2]})")
