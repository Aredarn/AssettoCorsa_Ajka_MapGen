import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
def xy(g): g=[q for q in g if q]; x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); return np.c_[np.array(x)-689700,np.array(y)-5220500]
C=np.array([4600.,-1200.])
for e in E:
    t=e.get("tags",{})
    g=e.get("geometry") or ([e] if "lat" in e else [])
    if not g: continue
    P=xy(g); d=np.hypot(*(P-C).T).min()
    if d<600 and (t.get("railway") in ("level_crossing","rail","buffer_stop") or "industrial" in str(t) or t.get("man_made") or t.get("power") in ("generator","plant","substation","transformer") or t.get("highway") in ("service","residential")):
        nm=t.get("name","")
        if e["type"]=="node": print("node",e["id"],P[0].round(),{k:v for k,v in t.items()})
        else: print("way",e["id"],len(P),P.mean(0).round(),P.min(0).round(),P.max(0).round(),{k:v for k,v in t.items() if k in ("building","landuse","name","railway","service","power","highway","man_made","height","building:levels")})
