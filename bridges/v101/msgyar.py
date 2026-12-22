import json,numpy as np,pyproj
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
for f in ("ms_buildings_area.json","ms_buildings_add.json","ms_buildings_near.json"):
    J=json.load(open("cache_ajka/"+f)); L=J if isinstance(J,list) else J.get("buildings") or J.get("features") or list(J.values())[0]
    print(f,type(J).__name__,len(L), str(L[0])[:200])
