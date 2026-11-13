import sys
import zipfile
import json

sys.stdout.reconfigure(encoding='utf-8')

pbix_path = "Customer_Churn_PowerBI_Original.pbix"
p_id = "ff77ad3ca9e230928b5f"

with zipfile.ZipFile(pbix_path) as z:
    p_data = json.loads(z.read(f"Report/definition/pages/{p_id}/page.json").decode('utf-8'))
    print(f"Page Name: {p_data.get('displayName')}")
    
    prefix = f"Report/definition/pages/{p_id}/visuals/"
    vis_files = [n for n in z.namelist() if n.startswith(prefix) and n.endswith("visual.json")]
    
    for vf in vis_files:
        v_data = json.loads(z.read(vf).decode('utf-8'))
        v_id = vf.split('/')[-2]
        vis = v_data.get("visual", {})
        v_type = vis.get("visualType")
        
        # Read title or query
        query = vis.get("query", {})
        projections = query.get("queryState", {})
        
        # Check objects (formatting, titles)
        objects = vis.get("objects", {})
        title_text = None
        if "title" in objects:
            title_obj = objects["title"]
            for prop in title_obj:
                expr = prop.get("properties", {}).get("text", {}).get("expr", {})
                if "Literal" in expr:
                    title_text = expr["Literal"].get("Value")
        
        # Print info
        print(f"\n--- Visual [{v_id}] Type: {v_type} | Title: {title_text} ---")
        
        # Look for projections/fields
        for proj_key, proj_val in projections.items():
            fields = []
            for item in proj_val.get("projections", []):
                field_expr = item.get("queryRef", "")
                fields.append(field_expr)
            if fields:
                print(f"    {proj_key}: {', '.join(fields)}")
                
        # Also check vc config if any
        if not title_text:
            vc_config_str = vis.get("visualContainerConfig")
            if vc_config_str:
                vc_config = json.loads(vc_config_str)
                # check title in vc_config
                t = vc_config.get("singleVisual", {}).get("vcObjects", {}).get("title", [])
                for prop in t:
                    v = prop.get("properties", {}).get("text", {}).get("expr", {}).get("Literal", {}).get("Value")
                    if v:
                        print(f"    VC Title: {v}")
