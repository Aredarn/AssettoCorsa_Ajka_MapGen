import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
for e in E:
    t=e.get("tags",{})
    if e["type"]!="way" or not (t.get("highway") or t.get("barrier") or t.get("landuse") or t.get("amenity")): continue
    g=[q for q in e.get("geometry") or [] if q]
    x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
    d=np.hypot(P[:,0]-4775,P[:,1]+1258).min()
    if d<60: print(e["id"],round(d),t, P.round(0).tolist()[:6])
