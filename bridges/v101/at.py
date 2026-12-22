"""at.py <osm json> x,y: read only. Closed ways / relations of land use round a point"""
import json, sys, numpy as np
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True); q = [float(v) for v in sys.argv[2].split(",")]
def inside(P):
    x, y = P.T; x2, y2 = np.roll(x, -1), np.roll(y, -1); m = (y > q[1]) != (y2 > q[1])
    return (q[0] < (x2 - x)[m] * (q[1] - y[m]) / (y2 - y)[m] + x[m]).sum() % 2 == 1
for e in json.load(open(sys.argv[1], encoding="utf-8"))["elements"]:
    t = e.get("tags", {})
    if not (t.get("landuse") or t.get("natural") or t.get("man_made")): continue
    rings = [e["geometry"]] if e.get("geometry") else [m["geometry"] for m in e.get("members", []) if m.get("geometry")]
    for g in rings:
        g = [p for p in g if p]
        if len(g) < 4: continue
        x, y = tr.transform([p["lon"] for p in g], [p["lat"] for p in g])
        if inside(np.c_[np.array(x) - 689700, np.array(y) - 5220500]): print(e["type"], e["id"], t)
