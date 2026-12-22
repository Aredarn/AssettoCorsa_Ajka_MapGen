import sys,json,pyproj,numpy as np
from matplotlib.path import Path
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
pts=[tuple(map(float,a.split(","))) for a in sys.argv[1:]]
for fn in ("cache_ajka/ms_buildings_add.json","cache_ajka/ms_buildings_area.json","cache_ajka/osm_area.json","cache_ajka/town_osm.json"):
    try: E=json.load(open(fn,encoding="utf-8"))["elements"]
    except Exception as ex: print(fn,ex); continue
    for e in E:
        t=e.get("tags",{})
        if "building" not in t: continue
        g=[q for q in e.get("geometry") or [] if q]
        if len(g)<3: continue
        x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
        for p in pts:
            if np.hypot(*(P.mean(0)-p))<40 and Path(P).contains_point(p):
                print(fn.split("/")[1], p, e["type"], e["id"], t.get("building"), len(P))
