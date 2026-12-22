import json,sys,collections
for r in ("cache_ajka","cache_ajka_ext","cache_bakony2","cache_papa","cache_veszprem"):
    try: E=json.load(open(r+"/osm_area.json"))["elements"]
    except Exception as e: print(r,e); continue
    c=collections.Counter(); v=collections.Counter(); nodes=0
    for e in E:
        t=e.get("tags",{})
        if e["type"]=="way" and t.get("power") in ("line","minor_line","cable"):
            c[t["power"]]+=1; v[(t["power"],t.get("voltage","?"))]+=1; nodes+=len(e.get("geometry") or [])
        if e["type"]=="node" and t.get("power") in ("tower","pole"): c["node_"+t["power"]]+=1
    print(r,dict(c),"vertices",nodes); print("   ",v.most_common(8))
