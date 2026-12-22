import json,pyproj,numpy as np
from matplotlib.path import Path
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
def xy(g): g=[q for q in g if q]; x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); return np.c_[np.array(x)-689700,np.array(y)-5220500]
pl=[e for e in E if e["id"]==320532053][0]; P=xy(pl["geometry"]); print("plant polygon",len(P),P.min(0).round(),P.max(0).round(),"area %.0f m2"%(0.5*abs(np.dot(P[:-1,0],P[1:,1])-np.dot(P[1:,0],P[:-1,1]))))
pth=Path(P)
for e in E:
    g=e.get("geometry") or ([e] if "lat" in e else [])
    if not g or e["id"]==320532053: continue
    Q=xy(g)
    if pth.contains_points(Q).mean()>0.5:
        t=e.get("tags",{}); 
        if t: print(e["type"],e["id"],len(Q),Q.mean(0).round(),{k:v for k,v in t.items() if k not in ("source",)})
