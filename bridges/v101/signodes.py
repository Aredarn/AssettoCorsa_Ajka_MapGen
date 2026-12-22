import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
for reg in ("cache_ajka","cache_ajka_ext","cache_bakony2","cache_papa"):
    E=json.load(open(reg+"/osm_area.json"))["elements"]
    P=[]
    for e in E:
        t=e.get("tags",{})
        if e["type"]=="node" and t.get("highway")=="traffic_signals":
            x,y=tr.transform(e["lon"],e["lat"]); P.append((x-689700,y-5220500,t.get("traffic_signals:direction",""),t.get("crossing","")))
    print(reg,[(round(a),round(b),c,d) for a,b,c,d in P])
