import sys,json,pyproj,numpy as np; sys.path[:0]=['.']
from matplotlib.path import Path
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
pts=[tuple(map(float,a.split(","))) for a in sys.argv[1:]]
for e in E:
    t=e.get("tags",{})
    if "building" not in t and "building:part" not in t: continue
    g=[q for q in e.get("geometry") or [] if q]
    if len(g)<3: continue
    x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
    for p in pts:
        if np.hypot(*(P.mean(0)-p))<40 and Path(P).contains_point(p, radius=-3):
            print(p, e["type"], e["id"], t.get("building"), t.get("building:part"), t.get("building:levels"), t.get("name"), "area %.0f"%(0.5*abs(np.dot(P[:,0],np.roll(P[:,1],1))-np.dot(P[:,1],np.roll(P[:,0],1)))))
