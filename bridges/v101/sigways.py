import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
for c in ((4825,-265),(3531,3210)):
    print("==",c)
    for e in E:
        t=e.get("tags",{})
        if e["type"]!="way" or "highway" not in t: continue
        g=[q for q in e.get("geometry") or [] if q]
        x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
        d=np.hypot(P[:,0]-c[0],P[:,1]-c[1]).min()
        if d<25 and t["highway"] not in ("footway","cycleway","path","crossing"): print(round(d),t.get("highway"),t.get("ref"),t.get("name"),t.get("lanes"),t.get("oneway"))
