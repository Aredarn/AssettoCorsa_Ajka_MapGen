"""around.py <osm json> x,y r: read only. Ways of the road network round a point with their ends (local m) and tags"""
import json, sys, numpy as np
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True); q = [float(v) for v in sys.argv[2].split(",")]; R = float(sys.argv[3])
for e in json.load(open(sys.argv[1], encoding="utf-8"))["elements"]:
    t = e.get("tags", {})
    if e.get("type") != "way" or not t.get("highway"): continue
    g = [p for p in e.get("geometry") or [] if p]
    if len(g) < 2: continue
    x, y = tr.transform([p["lon"] for p in g], [p["lat"] for p in g]); P = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
    if np.hypot(*(P - q).T).min() > R: continue
    L = np.hypot(*np.diff(P, axis=0).T).sum()
    print(e["id"], t["highway"], t.get("ref", ""), "bridge" if t.get("bridge") else "", "oneway" if t.get("oneway") == "yes" else "", "lanes", t.get("lanes"), "L %.0f" % L, P[0].round().tolist(), "->", P[-1].round().tolist())
