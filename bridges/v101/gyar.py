import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
def xy(g): x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); return np.c_[np.array(x)-689700,np.array(y)-5220500]
gy=[e for e in E if e["type"]=="way" and "Gyár" in e.get("tags",{}).get("name","")]
for e in gy: P=xy(e["geometry"]); print("way",e["id"],e["tags"].get("name"),e["tags"].get("highway"),P[0].round(),P[-1].round())
pp=[e for e in E if any(k in str(e.get("tags",{})) for k in ("Hőerőmű","power\": \"plant","Erőmű","erőmű"))]
for e in pp:
    g=e.get("geometry") or ([e] if "lat" in e else [])
    if g: P=xy([q for q in g if q]); print(e["type"],e["id"],{k:v for k,v in e["tags"].items() if k in ("name","power","landuse","man_made","building","operator")},P.mean(0).round())
xs=[e for e in E if e["type"]=="node" and e.get("tags",{}).get("railway") in ("level_crossing","crossing")]
for e in gy:
    P=xy(e["geometry"])
    for c in xs:
        q=xy([c])[0]
        if np.hypot(*(P-q).T).min()<15: print("crossing",c["id"],q.round(),c["tags"])
