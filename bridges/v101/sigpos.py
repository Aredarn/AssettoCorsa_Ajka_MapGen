import json,pyproj
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
seen=set()
for r in ("cache_ajka","cache_bakony2","cache_papa","cache_ajka_ext"):
    E=json.load(open(r+"/osm_area.json"))["elements"]
    for e in E:
        t=e.get("tags",{})
        if e["type"]=="node" and (t.get("highway")=="traffic_signals" or t.get("crossing")=="traffic_signals") and e["id"] not in seen:
            seen.add(e["id"]); x,y=tr.transform(e["lon"],e["lat"]); print(r,e["id"],"%.0f,%.0f"%(x-689700,y-5220500),t.get("highway"),t.get("crossing"),t.get("traffic_signals:direction",""))
