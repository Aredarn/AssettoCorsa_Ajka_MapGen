"""ospoles.py: read only. OSM power poles / line nodes between a dual road's carriageways"""
import sys, os, json, numpy as np
sys.path[:0] = ['.']
import dual as D
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
for d in ("cache_veszprem", "cache_bakony2", "cache_ajka"):
    for f in sorted(os.listdir(d)):
        if not (f.startswith("osm") and f.endswith(".json")): continue
        P = []
        try: E = json.load(open(os.path.join(d, f), encoding="utf-8"))["elements"]
        except Exception: continue
        for e in E:
            t = e.get("tags") or {}
            if t.get("power") in ("line", "minor_line"):
                P += [(q["lon"], q["lat"], e["id"], t["power"]) for q in e.get("geometry") or [] if q]
        if not P: continue
        x, y = tr.transform([p[0] for p in P], [p[1] for p in P]); XY = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
        a, sep = D.across(XY); m = a < sep / 2
        print(d, f, len(P), "line nodes, in a median:", [(P[i][2], P[i][3], XY[i].round().tolist()) for i in np.nonzero(m)[0]])
