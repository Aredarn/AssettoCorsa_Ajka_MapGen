"""crossers.py <osm json> <way id> ...: read only. What crosses each given way (roads, rails, water, paths), with tags."""
import json, sys
import numpy as np
from pyproj import Transformer
sys.path[:0] = ['.', 'bridges']
from bridges_auto import _segx
tr = Transformer.from_crs(4326, 32633, always_xy=True)
E = [e for e in json.load(open(sys.argv[1], encoding="utf-8"))["elements"] if e.get("type") == "way" and e.get("geometry")]
def loc(e):
    g = [p for p in e["geometry"] if p]
    x, y = tr.transform([p["lon"] for p in g], [p["lat"] for p in g])
    return np.c_[np.array(x) - 689700, np.array(y) - 5220500]
byid = {e["id"]: e for e in E}
for a in sys.argv[2:]:
    e = byid[int(a)]; P = loc(e); lo, hi = P.min(0) - 200, P.max(0) + 200
    print("==", a, e["tags"].get("name", ""), e["tags"].get("ref", ""))
    for f in E:
        t = f.get("tags", {})
        if f["id"] == e["id"] or not (t.get("highway") or t.get("railway") or t.get("waterway")):
            continue
        Q = loc(f)
        if (Q.max(0) < lo).any() or (Q.min(0) > hi).any():
            continue
        x = _segx(P, Q)
        near = min(np.hypot(*(Q - p).T).min() for p in P[[0, -1]])
        if x or near < 2.0:
            print("   %s %-12s %s %s layer=%s bridge=%s tunnel=%s %s" % (f["id"], t.get("highway") or t.get("railway") or t.get("waterway"),
                  t.get("ref", ""), t.get("name", ""), t.get("layer", ""), t.get("bridge", ""), t.get("tunnel", ""), "CROSSES" if x else "joins"))
