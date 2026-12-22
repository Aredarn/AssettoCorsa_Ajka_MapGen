import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
for fn in ("ms_buildings_area.json","ms_buildings_add.json","ms_buildings_near.json"):
    E=json.load(open("cache_ajka/"+fn))["elements"]
    for e in E:
        g=[q for q in (e.get("geometry") or []) if q]
        if not g: continue
        x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
        c=P.mean(0)
        if 4550<c[0]<5000 and -1500<c[1]<-1050:
            A=0.5*abs(np.dot(P[:-1,0],P[1:,1])-np.dot(P[1:,0],P[:-1,1]))
            print(fn,e["id"],c.round(),"area %.0f"%A,P.min(0).round(),P.max(0).round(),e.get("tags"))
