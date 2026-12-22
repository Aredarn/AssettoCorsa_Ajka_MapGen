import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
for e in E:
    t=e.get("tags",{}); g=[q for q in (e.get("geometry") or []) if q]
    if e["type"]!="way" or not g: continue
    x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
    if ((P[:,0]>4560)&(P[:,0]<4900)&(P[:,1]>-1400)&(P[:,1]<-1100)).any() and not t.get("highway") and not t.get("power")=="line":
        L=np.hypot(*np.diff(P,axis=0).T).sum()
        print(e["id"],len(P),P.min(0).round(),P.max(0).round(),"len %.0f"%L,t)
